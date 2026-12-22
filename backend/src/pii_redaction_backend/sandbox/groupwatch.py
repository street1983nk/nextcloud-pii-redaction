"""Watch the process group of a running child and kill it early when it grows (L-02-01, T-02-05).

Why no RLIMIT_NPROC: the kernel counts that limit for the real uid over the
whole host, and Findling, Audio & Video Search and this app all run as uid
10001 (see the docstring of sandbox/jail.py and sandbox/profiles.py), so a
limit meant for one child would make children of the other apps fail at
random. No profile sets it and none ever will.

Why the wall clock alone is not enough: the group kill of workers/child.py
comes when the wall clock of the profile is up, and that is 60 s (render,
precheck, sanitize), 120 s (soffice, ocr) or 3600 s (detect, 1800 s until plan 02-28) in
sandbox/profiles.py. A taken over child that forks without end holds the pid
and memory budget of uid 10001 for that whole window; measured in run
46288391893 (SHA 794f015): 1000 forked children, a group of 1001 processes and
20149 ms to the end. The watcher cuts that window to the poll interval.

Why a loss of sight leads to the kill: a watcher that sees nothing is no
watcher. group_size answers a SightLost where /proc cannot be listed or the
entry of the group leader cannot be read, and the watch treats that like a
group over the limit, as resources/memory_guard.py treats a headroom it cannot read
(fail safe: "a headroom that cannot be read admits nothing"). The honest count
0 is not a loss of sight: the leader is gone, and the kernel says that in two
ways and no third, ENOENT and ESRCH (LEADER_GONE). Every other error at the
entry of the leader stays a loss of sight. The line of a loss of sight names
where the sight was lost and at which error (lost_at, exc_type, errno), so the
next one does not have to be guessed like the three of quick 261222-owa.

What the watcher does not do, each one a limit and not an effect:

- LIMIT: Grenze 1. A fork and exit chain, where every child ends at once,
  keeps the group small and is never seen. Against it work RLIMIT_CPU (the
  wall clock plus CPU_MARGIN_S) and the wall clock with its group kill;
  measured as l_02_01_churn_* in tests/test_container_groupwatch.py.
- LIMIT: Grenze 2. A child that exhausts memory or file descriptors between
  two counts reaches that anyway; the window is POLL_S plus the time of one
  count.
- LIMIT: Grenze 3. Without seccomp a descendant can leave the group with
  setsid() and is then not counted at all (AR-02-02); with seccomp both
  setsid() and setpgid() are refused with EPERM (quick 261129-rgg, run
  48768717475).
"""

import asyncio
import contextlib
import logging
import os
import signal
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

LOGGER: Final = logging.getLogger(__name__)

PROC: Final = Path("/proc")

# The fields of /proc/<pid>/stat behind the closing bracket of the command are
# state (3), ppid (4) and pgrp (5), so the group stands at index 2. The command
# itself may hold brackets and spaces, which is why the split starts behind the
# last bracket and never at the first space.
PGRP_INDEX: Final = 2

# GROUP_LIMIT: how many processes one child and its descendants may be.
# Only soffice starts further processes at all (oosplash and soffice.bin);
# render, precheck, sanitize, placeholder, ocr and detect are a single process
# each. The measured flood of run 46288391893 reached 1001 processes in one
# group. The value stays at least eight times over the normal need measured per
# profile in tests/test_container_groupwatch.py (l_02_01_group_peak_*), so a
# normal job can never reach it. Measured 2026-12-12 on both architectures in
# run 48994039492 on cfd34d90 (l_02_01_group_peak_*): detect, render, precheck,
# sanitize and ocr peak at 1 process, soffice at 5 (real corpus file
# product/sh-1.docx, oosplash plus soffice.bin and their helpers), so 64 is
# 12 times the highest normal need against the required factor of 8. The ocr
# value comes from a one-process probe until Tesseract is in the image
# (L-02-13).
# https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/48994039492
GROUP_LIMIT: Final = 64

# POLL_S: how often the group is counted. The cost of one count is measured as
# l_02_01_count_cost in run 48994039492 on cfd34d90 (2026-12-12): with a flood
# group of 1001 processes one count takes 3.052 ms on amd64 and 3.557 ms on
# arm64 (worst 4.448 ms and 4.214 ms), which is 1.221 and 1.423 percent of one
# core at this quarter-second cadence; a small group costs 0.433 and 0.445 ms.
# The gate of 25 ms per count in the test is deliberately coarse. The kill
# comes at most POLL_S plus the time of one count after the limit was passed.
# One known limit of the cadence (Grenze 1 of the sampling, see AR-02-01): a
# group that sits on its peak for only 150 to 200 ms is not reliably seen by a
# 250 ms cadence; at_peak differed between architectures (3 vs 4) in run
# 48971066288 before the threshold was moved off that window.
POLL_S: Final = 0.25

# LEADER_GONE: the two errors with which the kernel says that the group leader
# is no longer there, and no error besides them. Read off fs/proc/base.c
# (v6.8, v6.12 and v7.0, the same text; the three red runs of quick
# 261222-owa were on 7.0.0):
# - ENOENT, FileNotFoundError: the entry is opened after the leader was
#   collected. proc_pid_lookup and proc_pident_lookup start with
#   "ERR_PTR(-ENOENT)" and leave with it where they find no task.
# - ESRCH, ProcessLookupError: the entry was opened while the leader was
#   there and is read after the leader was collected. proc_single_show, the
#   read of stat: "task = get_pid_task(pid, PIDTYPE_PID); if (!task) return
#   -ESRCH;". proc_pid_permission gives the same answer to an open that walks
#   through /proc/<pid> in that moment.
# A leader that has ended and is not yet collected (a zombie) answers neither:
# its task stays attached to its pid until release_task (kernel/exit.c,
# __unhash_process detaches PIDTYPE_PID), so its entry is read like that of a
# living process. EACCES and EPERM (hidepid), EIO, EMFILE, ENFILE and
# ENOMEM say nothing about the leader; they are the loss of sight.
LEADER_GONE: Final = (FileNotFoundError, ProcessLookupError)

# Where a count can lose its sight: at the entry of the group leader, or at the
# listing of /proc itself.
AT_LEADER: Final = "leader"
AT_LISTING: Final = "listing"

# What the watch gives back when it stepped in; None means it never did.
OVER_LIMIT: Final = "over_limit"
NOT_OBSERVABLE: Final = "not_observable"
WATCH_FAILED: Final = "watch_failed"


@dataclass(frozen=True, slots=True)
class SightLost:
    """A count that could not be taken: where the sight was lost, and at which error.

    at is AT_LEADER or AT_LISTING, exc_type the name of the class of the error
    and errno its number, None where the error carries none. Nothing else of
    the error is kept: its text names a path, and a log line never carries one
    (logs.py).
    """

    at: str
    exc_type: str
    errno: int | None


def _lost(at: str, error: OSError) -> SightLost:
    number = error.errno
    return SightLost(at, type(error).__name__, number if isinstance(number, int) else None)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="ascii", errors="replace")


def _kill_group(pgid: int) -> None:
    """SIGKILL to the whole group; it may already be gone."""
    if sys.platform == "win32":
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(pgid, signal.SIGKILL)


def group_size(
    pgid: int, *, limit: int, proc: Path = PROC, read: Callable[[Path], str] = _read_text
) -> int | SightLost:
    """How many processes are in the group pgid, at most limit + 1; a SightLost once the sight is lost.

    A SightLost is the loss of sight, and it names its place and its error:
    /proc cannot be listed (AT_LISTING), or the entry of the group leader
    answers with an error that does not say "gone" (AT_LEADER). A leader that
    is gone (LEADER_GONE: ENOENT at the open, ESRCH at the read) is the count
    0, because the child has ended. ESRCH was missing here until quick
    261222-owa: a child that the server collected between the open and the
    read of its entry was taken for a loss of sight, its group was killed and
    its job failed although the child had ended with 0 (sandbox runs
    50503541045, 50609170253 and 51004526138).

    Why 0, and no further count, where the leader is gone and descendants of
    its group may still live: the leader is a child of this server, so its
    entry only disappears once the server itself has collected it, and from
    that moment run_child holds the exit status. What run_child does next is
    its finally block: it cancels this watch and calls reap_group, which kills
    and collects whatever is left of the group, on every way out. The pgid
    stays good for that kill as long as one member lives, because the kernel
    frees a pid only once no task uses it in any role (__change_pid in
    kernel/pid.c). A further count could not end the rest any sooner: the kill
    of the watch runs on the same event loop as that finally block. So 0 here
    says "the child has ended and the reaper has the group", not "the group is
    empty".

    The count stops as soon as limit + 1 members are found, so a flood of a
    thousand processes costs no more than a group of sixty five. An entry that
    vanishes between the listing and the reading is skipped; so is one whose
    stat line carries no group field. The uid of an entry is not read: a
    process of a foreign uid cannot lead our group, and leaving it out keeps
    this function testable against a made tree.
    """
    if sys.platform == "win32":
        # No product child runs here; nothing is read and nothing is counted.
        return 0
    try:
        read(proc / str(pgid) / "stat")
    except LEADER_GONE:
        return 0
    except OSError as error:
        return _lost(AT_LEADER, error)
    try:
        entries = list(proc.iterdir())
    except OSError as error:
        return _lost(AT_LISTING, error)
    count = 0
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            fields = read(entry / "stat").rpartition(")")[2].split()
            group = int(fields[PGRP_INDEX])
        except (OSError, IndexError, ValueError):
            continue
        if group != pgid:
            continue
        count += 1
        if count > limit:
            return count
    return count


async def watch(
    pgid: int,
    *,
    profile: str,
    limit: int = GROUP_LIMIT,
    poll_s: float = POLL_S,
    size: Callable[..., int | SightLost | None] = group_size,
    kill: Callable[[int], None] | None = None,
) -> str | None:
    """Count the group of pgid until something is wrong, then kill it once and name what it was.

    The first count comes at once, the next ones every poll_s. Each count runs
    in a worker thread, so the event loop of the server keeps answering while
    /proc is read. The word it gives back says what the watch did:

    - over_limit: the group grew past limit,
    - not_observable: the count was lost (see the module docstring); the line
      names the place and the error of a SightLost. A count that answers
      anything else that is no number (None from an injected count) is a loss
      of sight as well, with a line that names no error,
    - watch_failed: the count itself raised.

    It gives None back only where it never ran into any of the three, which is
    the normal case: run_child cancels it when the child is done. A
    cancellation is passed on, never turned into watch_failed.
    """
    killer = _kill_group if kill is None else kill
    while True:
        try:
            counted = await asyncio.to_thread(size, pgid, limit=limit)
        except asyncio.CancelledError:
            raise
        # A watch that dies quietly is worse than any error it could hide here.
        except Exception:
            killer(pgid)
            LOGGER.error("child group watch failed", extra={"child": profile, "group_limit": limit})
            return WATCH_FAILED
        if isinstance(counted, SightLost):
            killer(pgid)
            LOGGER.error(
                "child group not observable",
                extra={
                    "child": profile,
                    "group_limit": limit,
                    "lost_at": counted.at,
                    "exc_type": counted.exc_type,
                    "errno": counted.errno,
                },
            )
            return NOT_OBSERVABLE
        if not isinstance(counted, int):
            killer(pgid)
            LOGGER.error("child group not observable", extra={"child": profile, "group_limit": limit})
            return NOT_OBSERVABLE
        if counted > limit:
            killer(pgid)
            LOGGER.warning(
                "child group over the limit",
                extra={"child": profile, "group_size": counted, "group_limit": limit},
            )
            return OVER_LIMIT
        await asyncio.sleep(poll_s)
