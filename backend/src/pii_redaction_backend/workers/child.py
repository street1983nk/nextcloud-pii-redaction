"""Run work on foreign files in a child process that holds no secret.

Rendering, conversion and the placeholder PDF touch user documents with C
code (MuPDF, LibreOffice). They never run in the server process; each runs as
a child with:

- an empty environment plus a fixed allowlist: no APP_SECRET, APP_ID,
  NEXTCLOUD_URL, AA_VERSION or APP_PERSISTENT_STORAGE reaches it,
- its own process group (start_new_session), so a time limit kills the child
  and everything it started, not just the first process,
- stdin and stdout on DEVNULL; stderr on DEVNULL as well, unless the caller
  asks for a diagnosis (LibreOffice, plan 02-08). Then the last bytes of
  stderr are kept in memory and, only when the child failed, cut down by
  diagnostic_tail() to a few lines without paths, quoted text or anything
  outside printable ASCII, and handed to the log through ChildFailed.

Every child starts through the jail (sandbox/jail.py): the profile of its
kind sets rlimits, NO_NEW_PRIVS, Landlock and seccomp before the real program
runs. After every child, whatever the outcome, sandbox/reaper.py kills and
collects the rest of its group, so no grandchild and no zombie stays behind.

Beside every child runs the watcher of sandbox/groupwatch.py: it counts the
process group of the child and kills it as soon as the group passes
GROUP_LIMIT, so a fork flood ends in seconds instead of at the wall clock
(plan 02-26, L-02-01). Where the watcher stepped in, this runner never reports
a success: the child normally dies of SIGKILL and ChildFailed(-9) carries that
on, and in the race where the child was already done it raises ChildFailed(-9)
all the same. The runner maps that to render_failed as it does any other
failed child.

Only the exit code (with the signal of a killed child), that diagnosis and
the files in the work folder come back.
"""

import asyncio
import contextlib
import os
import re
import signal
import sys
import types
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from pii_redaction_backend.resources import hardware
from pii_redaction_backend.sandbox import groupwatch
from pii_redaction_backend.sandbox.jail import jail_argv
from pii_redaction_backend.sandbox.profiles import profile_for
from pii_redaction_backend.sandbox.reaper import reap_group

SAFE_ENV: Final[dict[str, str]] = {
    "PATH": "/usr/bin:/bin",
    "HOME": "/tmp",  # noqa: S108 - the child's home is a throwaway, its profile lives below the job folder
    "LANG": "C.UTF-8",
    # One OpenMP thread for every child but detect (child_env). Tesseract
    # (ocr) is the OpenMP user it is meant for: one thread per page call is
    # its documented setting and keeps a page from taking every core
    # (research ARCHITECTURE.md). soffice, render, placeholder, precheck and
    # sanitize have no known OpenMP user; there it caps nothing and stays, so
    # their environment does not change (plan 02-16).
    "OMP_THREAD_LIMIT": "1",
    # One malloc arena per process (Pitfall 8); mallopt in the jail would not
    # survive execv, the environment does.
    "MALLOC_ARENA_MAX": "1",
}

# The only extra variables a caller may hand to any child.
EXTRA_ALLOWED: Final = frozenset({"TESSDATA_PREFIX", "SAL_USE_VCLPLUGIN"})

# Variables only the soffice child may get, and only with a folder inside its
# job profile as value (plan 02-08, 02-16): TMPDIR for its temporary files.
# HOME and the XDG folders stay closed: sandbox run of 7e3c909 showed soffice
# fails under Landlock with and without them alike, so nothing proves they are
# needed (owner rule: open only what is proven). Every other child keeps
# HOME=/tmp from SAFE_ENV and gets none of them.
SOFFICE_ENV: Final = frozenset({"TMPDIR"})
# The job profile of soffice is /tmp/lo-<job id> (workers/soffice.py,
# PROFILE_ROOT); a value is that folder or a plain folder below it: no dots,
# so no "..", no hidden name, nothing outside.
SOFFICE_PROFILE_VALUE: Final = re.compile(r"/tmp/lo-[0-9]+(?:/[A-Za-z0-9_-]+)*")  # noqa: S108 - a pattern, no file

# The torch child: its environment carries a thread count instead of OMP_THREAD_LIMIT (child_env).
DETECT_PROFILE: Final = "detect"

# The diagnosis of a failed child: how much stderr is kept while it runs, and
# how much of it may reach the log. soffice prints several harmless warnings
# (fontconfig, dconf) before the line that matters, so its tail is longer.
STDERR_KEEP_BYTES: Final = 8192
TAIL_LINES: Final = 5
SOFFICE_TAIL_LINES: Final = 12
TAIL_LINE_CHARS: Final = 160
_QUOTED: Final = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"|`[^`\n]*`")
# A path or URL runs to the end of its line: a file name may hold spaces.
_URL: Final = re.compile(r"\b[a-z][a-z0-9.+-]*:/.*$", re.IGNORECASE)
_PATH: Final = re.compile(r"(?<![\w.~-])[/~].*$")
_NOT_PRINTABLE: Final = re.compile(r"[^\x20-\x7e]")


# The Python children: the name a caller uses and the full path of its module;
# anything else is refused. The table holds paths and not names of workers/,
# because the children of the leak checker lie outside of workers/: that package
# carries the document model and PyMuPDF, which the checker must never load
# (LEAK-01, plan 05-01). check_request stays in workers/ all the same: it reads the
# position index to write the check request, so it belongs to the producer side.
# Every leak_ child and check_request has a sandbox profile of its own, held by
# tests/test_jail_profiles.py. Tesseract and LibreOffice are no Python children: the
# server starts them for the checker with the existing profiles ocr and soffice.
PYTHON_CHILDREN: Final[Mapping[str, str]] = types.MappingProxyType(
    {
        "render": "pii_redaction_backend.workers.render",
        "placeholder": "pii_redaction_backend.workers.placeholder",
        "precheck": "pii_redaction_backend.workers.precheck",
        "sanitize": "pii_redaction_backend.workers.sanitize",
        "index": "pii_redaction_backend.workers.index",
        "index_ocr": "pii_redaction_backend.workers.index_ocr",
        "check_request": "pii_redaction_backend.workers.check_request",
        "leak_extract_pypdf": "pii_redaction_backend.leakcheck.children.extract_pypdf",
        "leak_extract_pdfminer": "pii_redaction_backend.leakcheck.children.extract_pdfminer",
        "leak_extract_pdfium": "pii_redaction_backend.leakcheck.children.extract_pdfium",
        "leak_scan_raw": "pii_redaction_backend.leakcheck.children.scan_raw",
        "leak_render": "pii_redaction_backend.leakcheck.children.render_page",
        "leak_extract_images": "pii_redaction_backend.leakcheck.children.extract_images",
        "leak_read_export": "pii_redaction_backend.leakcheck.children.read_export",
        "leak_judge": "pii_redaction_backend.leakcheck.children.judge",
    }
)

# What asyncio reports for a child killed by SIGKILL (minus the signal number),
# and what a child reports that only won the race against the group kill of the
# watcher (plan 02-26). Written out: signal.SIGKILL does not exist on Windows.
KILLED_CODE: Final = -9


class ChildTimeout(Exception):
    """The child ran past its time limit; its whole process group was killed."""


class ChildFailed(Exception):
    """The child ended with a non-zero exit code: the code, the signal that killed it, the cleaned stderr tail."""

    def __init__(self, exit_code: int, stderr_tail: str = "", cpu_s: float | None = None) -> None:
        super().__init__(f"child exited with code {exit_code}")
        self.exit_code = exit_code
        # asyncio reports a child killed by a signal as minus the signal number.
        self.signal = -exit_code if exit_code < 0 else None
        self.stderr_tail = stderr_tail
        # CPU seconds the child and its descendants used (quick 261128-st4), None
        # where they are not measured (Windows, or a caller that does not know).
        self.cpu_s = cpu_s


def diagnostic_tail(raw: bytes, lines_kept: int = TAIL_LINES) -> str:
    """The last lines of stderr, safe for the log: no path, no quoted text, printable ASCII, short.

    A path can name a user file, a quoted string can quote the document, so
    both are replaced before anything is kept; a path takes the rest of its
    line with it. Lines are cut after the replacement, so a cut never leaves
    half a path behind.
    """
    text = raw.decode("utf-8", errors="replace")
    lines = []
    for line in text.splitlines():
        line = _QUOTED.sub("<q>", line)
        line = _URL.sub("<path>", line)
        line = _PATH.sub("<path>", line)
        line = _NOT_PRINTABLE.sub("?", line).strip()
        if line:
            lines.append(line[:TAIL_LINE_CHARS])
    return " | ".join(lines[-lines_kept:])


async def _keep_tail(stream: asyncio.StreamReader | None, kept: bytearray) -> None:
    """Read the stream to its end and keep only its last STDERR_KEEP_BYTES."""
    if stream is None:
        return
    while chunk := await stream.read(STDERR_KEEP_BYTES):
        kept += chunk
        del kept[: max(0, len(kept) - STDERR_KEEP_BYTES)]


def child_env(
    extra: dict[str, str] | None = None, *, profile: str | None = None, threads: int | None = None
) -> dict[str, str]:
    """SAFE_ENV plus allowlisted extras; any other key or value is a programming error.

    The SOFFICE_ENV keys pass only for the soffice profile and only with a
    value inside its job profile (SOFFICE_PROFILE_VALUE).

    detect gets no OMP_THREAD_LIMIT and instead hardware.THREADS_ENV with its
    thread count: threads, or else hardware.worker_threads() read here in the
    parent, since the jailed child cannot read cpu.max. With OMP_THREAD_LIMIT=1
    torch still planned with every core and detect never finished on arm64
    (sandbox run 44221141543, deferred-items 02-16). No caller can set the
    variable through extra, and no other profile takes a thread count.
    """
    env = dict(SAFE_ENV)
    if profile == DETECT_PROFILE:
        count = hardware.worker_threads() if threads is None else threads
        if not 1 <= count <= hardware.WORKER_THREADS_CAP:
            msg = f"the detect child takes 1 to {hardware.WORKER_THREADS_CAP} threads"
            raise ValueError(msg)
        del env["OMP_THREAD_LIMIT"]
        env[hardware.THREADS_ENV] = str(count)
    elif threads is not None:
        msg = "only the detect child takes a thread count"
        raise ValueError(msg)
    for key, value in (extra or {}).items():
        if key in SOFFICE_ENV and profile == "soffice":
            if not SOFFICE_PROFILE_VALUE.fullmatch(value):
                msg = f"environment variable {key} must name a folder inside the soffice job profile"
                raise ValueError(msg)
        elif key not in EXTRA_ALLOWED:
            msg = f"environment variable {key} is not allowed for a child"
            raise ValueError(msg)
        env[key] = value
    return env


def python_child(name: str, *args: str) -> list[str]:
    """The argument list of a Python child of this package, isolated with -I."""
    module = PYTHON_CHILDREN.get(name)
    if module is None:
        msg = f"unknown child {name}"
        raise ValueError(msg)
    return [sys.executable, "-I", "-m", module, *args]


async def run_child(
    args: list[str],
    *,
    profile: str,
    cwd: Path,
    read: tuple[str, ...] = (),
    write: tuple[str, ...] = (),
    timeout_s: float | None = None,
    extra_env: dict[str, str] | None = None,
    diagnose: bool = False,
    tail_lines: int = TAIL_LINES,
) -> None:
    """Run one child in the jail of its profile to its end, or kill its group at the time limit.

    The time limit is the wall clock of the profile unless the caller names one.
    The group is killed and collected on every way out, success included. With
    diagnose, a failure carries the cleaned tail of stderr (diagnostic_tail),
    at most tail_lines lines.

    ChildFailed.cpu_s is the RUSAGE_CHILDREN delta over this run, so it is
    given only for a child that ran alone: when another run_child was live at
    any time during this one, both report cpu_s None (quick 261128-v47, IN-01),
    and render_timeout never rests on a mixed measurement. It is None on
    Windows as well. The runner's Semaphore(1) keeps overlaps from happening.
    """
    run = _Run()
    if _LIVE:
        run.overlapped = True
        for other in _LIVE:
            other.overlapped = True
    _LIVE.append(run)
    try:
        await _run_child(run, args, profile, cwd, read, write, timeout_s, extra_env, diagnose, tail_lines)
    finally:
        _LIVE.remove(run)


class _Run:
    """One live run_child; overlapped once another one was live at the same time."""

    __slots__ = ("overlapped",)

    def __init__(self) -> None:
        self.overlapped = False


# The run_child calls in progress, in this process (IN-01 of quick 261128-st4).
_LIVE: Final[list[_Run]] = []


async def _run_child(
    run: _Run,
    args: list[str],
    profile: str,
    cwd: Path,
    read: tuple[str, ...],
    write: tuple[str, ...],
    timeout_s: float | None,
    extra_env: dict[str, str] | None,
    diagnose: bool,
    tail_lines: int,
) -> None:
    limit = profile_for(profile).wall_s if timeout_s is None else timeout_s
    cpu_before = _children_cpu_s()
    process = await asyncio.create_subprocess_exec(
        *jail_argv(profile, args, read=read, write=write),
        cwd=cwd,
        env=child_env(extra_env, profile=profile),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE if diagnose else asyncio.subprocess.DEVNULL,
        start_new_session=True,
    )
    kept = bytearray()
    reader = asyncio.ensure_future(_keep_tail(process.stderr, kept))
    # The child leads its own group (start_new_session), so its pid is the pgid.
    watcher = asyncio.ensure_future(groupwatch.watch(process.pid, profile=profile))
    watched: str | None = None
    try:
        try:
            code = await asyncio.wait_for(process.wait(), timeout=limit)
        except TimeoutError:
            _kill_group(process.pid)
            await process.wait()
            raise ChildTimeout from None
        except asyncio.CancelledError:
            _kill_group(process.pid)
            await process.wait()
            raise
    finally:
        # Its answer is picked up where it already has one, so an intervention
        # of the watcher is never lost quietly.
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            watched = await watcher
        reap_group(process.pid)
        # The group is gone, so the pipe is closed; the wait is only a guard.
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(asyncio.shield(reader), timeout=2)
        reader.cancel()
    if code != 0:
        cpu_after = _children_cpu_s()
        # A lone child and the server is subreaper, so the delta after reap_group
        # holds the child and every descendant reaped with it; an overlapped run
        # would mix in the other child, so it reports nothing.
        cpu_s = None if cpu_before is None or cpu_after is None or run.overlapped else round(cpu_after - cpu_before, 1)
        raise ChildFailed(code, diagnostic_tail(bytes(kept), tail_lines) if diagnose else "", cpu_s=cpu_s)
    if watched is not None:
        # groupwatch stepped in: it killed the group and the child still ended
        # with 0, so the child was done before the kill arrived. An
        # intervention of the watcher is never reported as a success.
        raise ChildFailed(KILLED_CODE)


def _children_cpu_s() -> float | None:
    """User plus system CPU seconds of all reaped children so far; None on Windows."""
    if sys.platform == "win32":
        return None
    import resource

    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def _kill_group(pid: int) -> None:
    """SIGKILL to the whole group the child leads, best effort: it may be gone or refuse the signal.

    An EPERM of killpg that left this function on the timeout way would replace the honest
    ChildTimeout; reap_group in the finally block kills the same group again anyway (quick
    261223-kxs, the rule of groupwatch._kill_group).
    """
    if sys.platform == "win32":
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def peak_child_rss_kb() -> int:
    """The highest resident set of any finished child so far, in KiB (Linux ru_maxrss unit)."""
    if sys.platform == "win32":
        return 0
    import resource

    return int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
