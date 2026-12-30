"""The child process runner: no secret in the environment, a time limit, the whole group killed.

Every child starts through the jail, which needs Linux (rlimits, prctl), so
the behavioural tests run on Linux only (python.yml on Ubuntu); the
environment, argument and profile rules are checked everywhere.
"""

import asyncio
import errno
import functools
import json
import logging
import os
import sys
import time
import types
from pathlib import Path
from typing import Any

import pytest

from pii_redaction_backend.sandbox import groupwatch
from pii_redaction_backend.workers import child

SECRETS = {
    "APP_SECRET": "test-secret-not-real",
    "APP_ID": "pii_redaction_backend",
    "NEXTCLOUD_URL": "http://nextcloud.invalid",
    "AA_VERSION": "33.0.0",
    "APP_PERSISTENT_STORAGE": "/nc_app_pii_redaction_backend_data",
}


def test_the_safe_environment_carries_no_appapi_variable() -> None:
    assert not set(SECRETS) & set(child.SAFE_ENV)
    assert child.SAFE_ENV["PATH"] == "/usr/bin:/bin"


def test_extra_values_pass_only_through_the_allowlist() -> None:
    env = child.child_env({"TESSDATA_PREFIX": "/usr/share/tesseract-ocr/5/tessdata"})
    assert env["TESSDATA_PREFIX"] == "/usr/share/tesseract-ocr/5/tessdata"
    with pytest.raises(ValueError, match="not allowed"):
        child.child_env({"APP_SECRET": "x"})


def test_one_malloc_arena_per_child() -> None:
    assert child.SAFE_ENV["MALLOC_ARENA_MAX"] == "1"


WORKERS = "pii_redaction_backend.workers"
LEAK_CHILDREN = "pii_redaction_backend.leakcheck.children"
# Written out, name by name (plan 05-01): the six children of phases 1 to 3 at the paths they
# always had, and the nine of the leak checker. Their modules come with later plans of phase 5.
CHILD_PATHS = {
    "render": f"{WORKERS}.render",
    "placeholder": f"{WORKERS}.placeholder",
    "precheck": f"{WORKERS}.precheck",
    "sanitize": f"{WORKERS}.sanitize",
    "index": f"{WORKERS}.index",
    "index_ocr": f"{WORKERS}.index_ocr",
    "check_request": f"{WORKERS}.check_request",
    "leak_extract_pypdf": f"{LEAK_CHILDREN}.extract_pypdf",
    "leak_extract_pdfminer": f"{LEAK_CHILDREN}.extract_pdfminer",
    "leak_extract_pdfium": f"{LEAK_CHILDREN}.extract_pdfium",
    "leak_scan_raw": f"{LEAK_CHILDREN}.scan_raw",
    "leak_render": f"{LEAK_CHILDREN}.render_page",
    "leak_extract_images": f"{LEAK_CHILDREN}.extract_images",
    "leak_read_export": f"{LEAK_CHILDREN}.read_export",
    "leak_judge": f"{LEAK_CHILDREN}.judge",
}


def test_the_python_children_are_a_closed_list() -> None:
    assert dict(child.PYTHON_CHILDREN) == CHILD_PATHS


def test_the_table_of_the_children_cannot_be_changed_at_run_time() -> None:
    with pytest.raises(TypeError):
        child.PYTHON_CHILDREN["index"] = "os"  # type: ignore[index]


def path_problems(table: dict[str, str]) -> list[str]:
    """What no entry may be: a module outside the two child packages, or a path that two names share."""
    found = [name for name, path in table.items() if path.rpartition(".")[0] not in {WORKERS, LEAK_CHILDREN}]
    paths = list(table.values())
    return found + [name for name, path in table.items() if paths.count(path) > 1]


def test_every_child_lies_in_a_child_package_and_no_two_names_share_a_module() -> None:
    assert path_problems(dict(child.PYTHON_CHILDREN)) == []
    # Self test: a foreign module and a shared path are both named.
    falsified = {"good": f"{WORKERS}.good", "foreign": "os.path", "one": f"{WORKERS}.same", "two": f"{WORKERS}.same"}
    assert path_problems(falsified) == ["foreign", "one", "two"]


def test_of_the_new_children_only_check_request_belongs_to_the_producer_side() -> None:
    # It reads the position index; the leak checker proper stays out of workers/ (LEAK-01).
    old = {"render", "placeholder", "precheck", "sanitize", "index", "index_ocr"}
    in_workers = {name for name, path in child.PYTHON_CHILDREN.items() if path.startswith(f"{WORKERS}.")}
    assert in_workers - old == {"check_request"}
    assert {name for name in child.PYTHON_CHILDREN if name.startswith("leak_")} == set(CHILD_PATHS) - in_workers


@pytest.mark.parametrize("name", sorted(CHILD_PATHS))
def test_a_child_starts_isolated_with_the_module_of_the_table(name: str) -> None:
    # The argument list only: python_child imports nothing, so the module need not exist yet.
    assert child.python_child(name, "a") == [sys.executable, "-I", "-m", CHILD_PATHS[name], "a"]


@pytest.mark.parametrize("name", ["", "judge", "extract_pypdf", "leak_unknown", CHILD_PATHS["leak_judge"], "os.system"])
def test_a_name_outside_the_table_starts_nothing(name: str) -> None:
    with pytest.raises(ValueError, match="unknown child"):
        child.python_child(name, "a")


class _Started(Exception):
    """Raised by the fake process start so nothing really runs."""


def _record_start(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, ...]]:
    started: list[tuple[str, ...]] = []

    async def fake_exec(*args: str, **_kwargs: object) -> None:
        started.append(args)
        raise _Started

    monkeypatch.setattr(child.asyncio, "create_subprocess_exec", fake_exec)
    return started


async def test_every_child_starts_through_the_jail_of_its_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started = _record_start(monkeypatch)
    with pytest.raises(_Started):
        await child.run_child(["/bin/true"], profile="precheck", cwd=tmp_path, read=("/in",), write=("/out",))
    (argv,) = started
    assert list(argv[:5]) == [sys.executable, "-I", "-m", "pii_redaction_backend.sandbox.jail", "precheck"]
    assert list(argv[5:]) == ["--read", "/in", "--write", "/out", "--", "/bin/true"]


async def test_the_session_of_a_child_is_made_before_the_jail_starts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # start_new_session: setsid() runs in the forked child before the jail
    # program is executed, so the seccomp filter that refuses setsid and setpgid
    # (quick 261129-rgg) is loaded after it. No preexec_fn and no process_group.
    seen: list[dict[str, object]] = []

    async def fake_exec(*_args: str, **kwargs: object) -> None:
        seen.append(kwargs)
        raise _Started

    monkeypatch.setattr(child.asyncio, "create_subprocess_exec", fake_exec)
    with pytest.raises(_Started):
        await child.run_child(["/bin/true"], profile="detect", cwd=tmp_path)
    (kwargs,) = seen
    assert kwargs["start_new_session"] is True
    assert "preexec_fn" not in kwargs
    assert "process_group" not in kwargs


async def test_an_unknown_profile_starts_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    started = _record_start(monkeypatch)
    with pytest.raises(ValueError, match="unknown sandbox profile"):
        await child.run_child(["/bin/true"], profile="none", cwd=tmp_path)
    assert started == []


async def test_a_child_without_a_profile_starts_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    started = _record_start(monkeypatch)
    run: Any = child.run_child
    with pytest.raises(TypeError):
        await run(["/bin/true"], cwd=tmp_path)
    assert started == []


def test_a_python_child_runs_isolated() -> None:
    args = child.python_child("render", "a", "b")
    assert args[:4] == [sys.executable, "-I", "-m", "pii_redaction_backend.workers.render"]
    assert args[4:] == ["a", "b"]
    with pytest.raises(ValueError, match="unknown child"):
        child.python_child("os.system")


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_the_child_sees_none_of_the_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SECRETS.items():
        monkeypatch.setenv(key, value)
    out = tmp_path / "env.json"
    script = f"import json, os; open({str(out)!r}, 'w').write(json.dumps(dict(os.environ)))"

    await child.run_child([sys.executable, "-I", "-c", script], **_jailed(tmp_path), timeout_s=20)

    seen = json.loads(out.read_text(encoding="utf-8"))
    assert not set(SECRETS) & set(seen), "APP_SECRET or NEXTCLOUD_URL reached the child"


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_a_hanging_child_and_its_grandchild_are_killed(tmp_path: Path) -> None:
    pid_file = tmp_path / "grandchild.pid"
    script = (
        "import subprocess, sys, time; "
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
        f"open({str(pid_file)!r}, 'w').write(str(p.pid)); time.sleep(60)"
    )

    with pytest.raises(child.ChildTimeout):
        await child.run_child([sys.executable, "-I", "-c", script], **_jailed(tmp_path), timeout_s=2)

    grandchild = int(pid_file.read_text(encoding="utf-8"))
    assert _gone_within(grandchild, seconds=5), "the grandchild survived the group kill"


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_a_failing_child_reports_only_its_exit_code(tmp_path: Path) -> None:
    script = "import sys; print('secret document text'); sys.exit(3)"

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child([sys.executable, "-I", "-c", script], **_jailed(tmp_path), timeout_s=20)

    assert failure.value.exit_code == 3
    assert "secret" not in str(failure.value)


def _jailed(tmp_path: Path) -> dict[str, Any]:
    """Profile and paths for a test child: the interpreter and tmp_path, nothing else."""
    return {
        "profile": "render",
        "cwd": tmp_path,
        "read": (sys.base_prefix, sys.prefix, str(tmp_path)),
        "write": (str(tmp_path),),
    }


def _gone_within(pid: int, *, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not _alive(pid):
            return True
        time.sleep(0.1)
    return not _alive(pid)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie still answers kill 0; its state in /proc says it is gone.
    stat = Path(f"/proc/{pid}/stat")
    return not (stat.is_file() and stat.read_text(encoding="utf-8").split()[2] == "Z")


# -- the diagnosis of a failed child (plan 02-08) ----------------------------------------


def test_the_tail_drops_paths_quotes_urls_and_foreign_bytes() -> None:
    raw = (
        "Error: source file could not be loaded\n"
        "Warning: failed to open /nc_app_pii_redaction_backend_data/work/7/Bescheid Meier.docx here\n"
        "javaldx: 'Frau Erika Mustermann' not found and \"Aktenzeichen 12\" either\n"
        "file:///tmp/lo-7/user/registrymodifications.xcu broken\n"
        "Gr\u00fc\u00dfe aus ~/home\n"
    ).encode()
    tail = child.diagnostic_tail(raw)
    assert "Error: source file could not be loaded" in tail
    for leak in ("nc_app", "Bescheid", "Meier", "Erika", "Mustermann", "Aktenzeichen", "lo-7", "registry", "home"):
        assert leak not in tail, leak
    assert "<path>" in tail
    assert "<q>" in tail
    assert tail.isascii()


def test_positive_control_plain_diagnostic_words_stay() -> None:
    assert child.diagnostic_tail(b"Fatal exception: Signal 6\n\n") == "Fatal exception: Signal 6"


def test_the_tail_keeps_the_last_lines_and_cuts_long_ones() -> None:
    raw = "".join(f"line {n} " + "x" * 400 + "\n" for n in range(20)).encode()
    lines = child.diagnostic_tail(raw).split(" | ")
    assert len(lines) == child.TAIL_LINES
    assert lines[0].startswith("line 15 ")
    assert all(len(line) <= child.TAIL_LINE_CHARS for line in lines)


def test_a_signal_is_reported_apart_from_the_exit_code() -> None:
    killed = child.ChildFailed(-9)
    assert (killed.exit_code, killed.signal, killed.stderr_tail) == (-9, 9, "")
    failed = child.ChildFailed(77, "Fatal exception")
    assert (failed.exit_code, failed.signal, failed.stderr_tail) == (77, None, "Fatal exception")
    assert "Fatal" not in str(failed)


def test_the_cpu_seconds_are_a_keyword_that_defaults_to_none() -> None:
    # Quick 261128-st4: the positional signature stays, cpu_s is new and optional.
    failed = child.ChildFailed(137, "tail")
    assert (failed.exit_code, failed.signal, failed.stderr_tail) == (137, None, "tail")
    assert getattr(failed, "cpu_s", "missing") is None
    measured = child.ChildFailed(-9, cpu_s=124.0)
    assert (measured.signal, measured.cpu_s) == (9, 124.0)
    assert "124" not in str(measured)


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_a_failed_child_carries_the_cpu_seconds_it_burnt(tmp_path: Path) -> None:
    script = tmp_path / "burn.py"
    lines = ["import sys, time", "start = time.process_time()", "while time.process_time() - start < 1.0:"]
    script.write_text("\n".join([*lines, "    pass", "sys.exit(3)", ""]), encoding="utf-8")

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child([sys.executable, "-I", str(script)], **_jailed(tmp_path), timeout_s=30)

    assert failure.value.exit_code == 3
    assert failure.value.cpu_s is not None
    assert failure.value.cpu_s >= 0.5


# -- IN-01 of quick 261128-st4: cpu seconds only for a child that ran alone (quick 261128-v47) ----


class _FakeProcess:
    """A process that ends with its exit code (1 unless the caller names one) once its event is set."""

    def __init__(self, pid: int, release: asyncio.Event, exit_code: int = 1) -> None:
        self.pid = pid
        self.stderr = None
        self.exit_code = exit_code
        self._release = release

    async def wait(self) -> int:
        await self._release.wait()
        return self.exit_code


class _FakeStarts:
    """Fakes for run_child: start number n hands out a process released by release[n] and sets
    started[n]; the cpu counter of the children grows by 1.5 s per reading."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, count: int) -> None:
        self.started = [asyncio.Event() for _ in range(count)]
        self.release = [asyncio.Event() for _ in range(count)]
        self._next = 0
        readings = iter(range(1, 1000))
        monkeypatch.setattr(child, "jail_argv", lambda _profile, args, **_paths: args)
        monkeypatch.setattr(child.asyncio, "create_subprocess_exec", self._exec)
        monkeypatch.setattr(child, "reap_group", lambda _pid: None)
        monkeypatch.setattr(child, "_children_cpu_s", lambda: 1.5 * next(readings))
        # The pid of a fake process is no child of ours: a real count would read
        # the /proc entry of a stranger and a real kill would hit its group.
        monkeypatch.setattr(child.groupwatch, "watch", _never_watch)

    async def _exec(self, *_args: str, **_kwargs: object) -> _FakeProcess:
        number, self._next = self._next, self._next + 1
        self.started[number].set()
        return _FakeProcess(4000 + number, self.release[number])


async def _never_watch(pgid: int, *, profile: str) -> str | None:
    """A watch that counts nothing and waits to be cancelled, for a child that does not exist."""
    del pgid, profile
    await asyncio.sleep(3600)
    return None


async def _failure(run: asyncio.Future[None]) -> child.ChildFailed:
    with pytest.raises(child.ChildFailed) as failure:
        await run
    return failure.value


async def test_overlapping_children_report_no_cpu_seconds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeStarts(monkeypatch, 2)
    first = asyncio.ensure_future(child.run_child(["a"], profile="render", cwd=tmp_path))
    second = asyncio.ensure_future(child.run_child(["b"], profile="render", cwd=tmp_path))
    for started in fake.started:
        await started.wait()
    for release in fake.release:
        release.set()
    failures = [await _failure(first), await _failure(second)]
    assert [(failure.exit_code, failure.cpu_s) for failure in failures] == [(1, None), (1, None)]


async def test_children_one_after_the_other_carry_their_cpu_delta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _FakeStarts(monkeypatch, 2)
    for number, name in enumerate(("a", "b")):
        run = asyncio.ensure_future(child.run_child([name], profile="render", cwd=tmp_path))
        await fake.started[number].wait()
        fake.release[number].set()
        failure = await _failure(run)
        assert (failure.exit_code, failure.cpu_s) == (1, 1.5)


TMP = "/tmp"  # noqa: S108 - the soffice profile root under test, nothing is written there
JOB = f"{TMP}/lo-1"
SOFFICE_ENV_VALUES = {
    "TMPDIR": f"{JOB}/tmp",  # noqa: S108 - inside the profile under test
}
# Opened in 7e3c909 without proof, closed again (owner rule: open only what is proven).
CLOSED_AGAIN = ("HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR")


def test_the_soffice_variables_are_exactly_tmpdir() -> None:
    assert set(SOFFICE_ENV_VALUES) == child.SOFFICE_ENV
    assert {"TESSDATA_PREFIX", "SAL_USE_VCLPLUGIN"} == child.EXTRA_ALLOWED


def test_soffice_gets_its_variables_inside_its_job_profile() -> None:
    env = child.child_env(SOFFICE_ENV_VALUES, profile="soffice")
    for key, value in SOFFICE_ENV_VALUES.items():
        assert env[key] == value
    # The profile folder itself is allowed, too.
    assert child.child_env({"TMPDIR": JOB}, profile="soffice")["TMPDIR"] == JOB
    # HOME stays the throwaway of SAFE_ENV.
    assert env["HOME"] == TMP


@pytest.mark.parametrize("key", CLOSED_AGAIN)
def test_negative_soffice_gets_no_home_or_xdg_even_inside_its_profile(key: str) -> None:
    with pytest.raises(ValueError, match="not allowed"):
        child.child_env({key: f"{JOB}/home"}, profile="soffice")


@pytest.mark.parametrize("profile", [None, "render", "precheck", "sanitize", "ocr", "detect"])
@pytest.mark.parametrize("key", sorted(SOFFICE_ENV_VALUES))
def test_negative_no_other_child_gets_a_soffice_variable(profile: str | None, key: str) -> None:
    with pytest.raises(ValueError, match="not allowed"):
        child.child_env({key: SOFFICE_ENV_VALUES[key]}, profile=profile)


@pytest.mark.parametrize(
    "value",
    [
        "/",
        TMP,
        f"{TMP}/lo-",
        f"{TMP}/lo-x",
        f"{TMP}/lo-1/../exapp.sock",
        f"{TMP}/lo-1/..",
        f"{TMP}/lo-1/.cache",
        f"{TMP}/lo-1/",
        f"{TMP}/lo-1//home",
        f"{TMP}/lo-12abc",
        "tmp/lo-1/home",
        f"{TMP}/lo-1/home\n",
        "/nc_app_pii_redaction_backend_data/work/1",
        f"{TMP}/other/lo-1",
    ],
)
@pytest.mark.parametrize("key", sorted(SOFFICE_ENV_VALUES))
def test_negative_a_soffice_value_outside_the_job_profile_is_refused(key: str, value: str) -> None:
    with pytest.raises(ValueError, match="inside the soffice job profile"):
        child.child_env({key: value}, profile="soffice")


def test_positive_control_other_children_keep_home_tmp() -> None:
    assert child.child_env(profile="render")["HOME"] == TMP
    assert "TMPDIR" not in child.child_env(profile="render")
    with pytest.raises(ValueError, match="not allowed"):
        child.child_env({"APP_SECRET": "x"}, profile="soffice")


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_a_diagnosed_child_hands_back_its_cleaned_stderr(tmp_path: Path) -> None:
    # \\n: the child script needs the two characters backslash and n inside its
    # string literals, a real line break there is a SyntaxError (exit 1).
    script = (
        "import sys; sys.stderr.write(\"Error: cannot open '/data/Bescheid Meier.docx'\\n\"); "
        "sys.stderr.write('Fatal error at /secret/path\\n'); sys.exit(77)"
    )

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child([sys.executable, "-I", "-c", script], **_jailed(tmp_path), timeout_s=20, diagnose=True)

    assert failure.value.exit_code == 77
    assert failure.value.stderr_tail == "Error: cannot open <q> | Fatal error at <path>"


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_without_diagnose_nothing_of_stderr_comes_back(tmp_path: Path) -> None:
    script = "import sys; sys.stderr.write('Fatal error\\n'); sys.exit(77)"

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child([sys.executable, "-I", "-c", script], **_jailed(tmp_path), timeout_s=20)

    # 77 proves the script ran to its end; a broken script would end with 1.
    assert failure.value.exit_code == 77
    assert failure.value.stderr_tail == ""


def test_the_soffice_tail_keeps_twelve_lines() -> None:
    raw = "".join(f"Fontconfig warning {n}\n" for n in range(30)).encode()
    lines = child.diagnostic_tail(raw, child.SOFFICE_TAIL_LINES).split(" | ")
    assert len(lines) == child.SOFFICE_TAIL_LINES == 12
    assert lines[-1] == "Fontconfig warning 29"
    # The default stays five lines for every other child.
    assert len(child.diagnostic_tail(raw).split(" | ")) == child.TAIL_LINES == 5


# -- the thread environment per child (plan 02-16) ----------------------------------------------


def test_detect_gets_a_thread_count_and_no_omp_limit() -> None:
    env = child.child_env(profile="detect", threads=2)
    assert "OMP_THREAD_LIMIT" not in env
    assert env["OMP_NUM_THREADS"] == "2"
    # Everything else is SAFE_ENV unchanged.
    assert {key: value for key, value in env.items() if key != "OMP_NUM_THREADS"} == {
        key: value for key, value in child.SAFE_ENV.items() if key != "OMP_THREAD_LIMIT"
    }
    assert child.child_env(profile="detect", threads=1)["OMP_NUM_THREADS"] == "1"


def test_detect_reads_the_count_in_the_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[int] = []

    def fake() -> int:
        seen.append(1)
        return 2

    monkeypatch.setattr(child.hardware, "worker_threads", fake)
    assert child.child_env(profile="detect")["OMP_NUM_THREADS"] == "2"
    assert seen == [1]


@pytest.mark.parametrize("count", [0, -1, 3, 64])
def test_detect_refuses_a_count_outside_one_to_the_cap(count: int) -> None:
    with pytest.raises(ValueError, match="threads"):
        child.child_env(profile="detect", threads=count)


@pytest.mark.parametrize("profile", ["render", "placeholder", "precheck", "sanitize", "soffice", "ocr", None])
def test_every_other_child_keeps_one_openmp_thread_and_no_count(profile: str | None) -> None:
    env = child.child_env(profile=profile)
    assert env["OMP_THREAD_LIMIT"] == "1"
    assert "OMP_NUM_THREADS" not in env
    with pytest.raises(ValueError, match="only the detect child"):
        child.child_env(profile=profile, threads=1)


@pytest.mark.parametrize("profile", ["detect", "ocr", "render", None])
def test_no_caller_hands_a_thread_variable_through_extra(profile: str | None) -> None:
    for key in ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT"):
        with pytest.raises(ValueError, match="not allowed"):
            child.child_env({key: "8"}, profile=profile)


# -- the group watcher of a running child (plan 02-26, L-02-01) ---------------------------

# The count is injected in every test here: no real fork flood, no real /proc,
# no real killpg. The fake process ends only when the injected kill releases
# it, so "the watcher ended the child" is what the test measures, not a race.
WATCH_PID = 4711
WATCH_LIMIT = 8


class _WatchedStart:
    """One fake child whose group count the test dictates; the kill is what ends it."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, size: Any, *, exit_code: int = -9) -> None:
        self.release = asyncio.Event()
        self.killed: list[int] = []
        self.reaped: list[int] = []
        self.exit_code = exit_code
        watch = functools.partial(groupwatch.watch, limit=WATCH_LIMIT, poll_s=0.01, size=size, kill=self._kill)
        monkeypatch.setattr(child, "jail_argv", lambda _profile, args, **_paths: args)
        monkeypatch.setattr(child.asyncio, "create_subprocess_exec", self._exec)
        monkeypatch.setattr(child, "reap_group", self.reaped.append)
        monkeypatch.setattr(child.groupwatch, "watch", watch)

    def _kill(self, pgid: int) -> None:
        self.killed.append(pgid)
        self.release.set()

    async def _exec(self, *_args: str, **_kwargs: object) -> _FakeProcess:
        return _FakeProcess(WATCH_PID, self.release, exit_code=self.exit_code)


def _over_limit(pgid: int, *, limit: int) -> int:
    del pgid
    return limit + 1


def _not_observable(pgid: int, *, limit: int) -> int | None:
    del pgid, limit
    return None


def _broken_count(pgid: int, *, limit: int) -> int | None:
    del pgid, limit
    msg = "the count broke"
    raise RuntimeError(msg)


@pytest.mark.parametrize(
    ("size", "reason"),
    [
        (_over_limit, groupwatch.OVER_LIMIT),
        (_not_observable, groupwatch.NOT_OBSERVABLE),
        (_broken_count, groupwatch.WATCH_FAILED),
    ],
)
async def test_the_watcher_ends_a_child_and_its_group(
    size: Any, reason: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _WatchedStart(monkeypatch, size)

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child(["a"], profile="render", cwd=tmp_path)

    assert (failure.value.exit_code, failure.value.signal) == (-9, 9), reason
    assert fake.killed == [WATCH_PID], "the group of the child was killed once"
    # Nothing of the group is left: reap_group ran for its pgid, as on every way out.
    assert fake.reaped == [WATCH_PID]


async def test_a_child_that_won_the_race_against_the_kill_is_still_a_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The child was already done when the kill arrived: exit 0 from a watched
    # run must never pass as a success.
    fake = _WatchedStart(monkeypatch, _over_limit, exit_code=0)

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child(["a"], profile="render", cwd=tmp_path)

    assert (failure.value.exit_code, failure.value.signal) == (-9, 9)
    assert fake.killed == [WATCH_PID]


# The read at which a control lets its child end where the watch never stepped in.
LATE_END = 20


class _LeaderEntry:
    """A reader for the entry of the group leader: every read raises what the test names.

    The child of these tests has ended in the kernel already, with the exit
    code the test names; what the tests decide is when the server learns of it.
    With ends_at the server learns of it at that read (1 is the first), so
    after the watch had its chance to judge the count before. Without it the
    child is released by the kill of the watcher alone, as everywhere in this
    section. That keeps the order of the two events out of the hands of the
    event loop: a count that is still in flight when run_child cancels the
    watch is dropped, by design, and a test that left that order open would
    measure the loop and not the count.
    """

    def __init__(self, error: OSError, *, ends_at: int | None = None) -> None:
        self.error = error
        self.ends_at = ends_at
        self.loop = asyncio.get_running_loop()
        self.read_pids: list[int] = []
        self.end: asyncio.Event | None = None

    def __call__(self, path: Path) -> str:
        assert self.end is not None, "the reader was called before the child existed"
        self.read_pids.append(int(path.parent.name))
        if len(self.read_pids) == self.ends_at:
            # The count runs in a worker thread of to_thread.
            self.loop.call_soon_threadsafe(self.end.set)
        raise self.error


def _never_asked(pid: int) -> None:
    msg = f"the count asked the kernel about {pid}, and this test did not say what it answers"
    raise AssertionError(msg)


def _kernel_says_gone(pid: int) -> None:
    del pid
    raise OSError(errno.ESRCH, os.strerror(errno.ESRCH))


def _kernel_says_there(pid: int) -> None:
    del pid


def _counted_by_the_product(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    read: _LeaderEntry,
    *,
    exit_code: int,
    probe: Any = _never_asked,
) -> _WatchedStart:
    """A fake child whose group is counted by the real group_size, through the reader of the test.

    probe is what the kernel answers where the count asks it whether the
    leader is there (quick 261222-q5o); the fake child has no process behind
    its pid, so the machine must never be asked.
    """
    # /proc is a Linux thing; the platform of the test machine must not decide the count.
    monkeypatch.setattr(groupwatch, "sys", types.SimpleNamespace(platform="linux"))
    monkeypatch.setattr(groupwatch, "_probe", probe)
    size = functools.partial(groupwatch.group_size, proc=tmp_path, read=read)
    fake = _WatchedStart(monkeypatch, size, exit_code=exit_code)
    read.end = fake.release
    return fake


async def test_a_child_that_ended_while_its_group_was_counted_keeps_its_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A child that ended with 0 between the open and the read of its entry is a success (quick 261222-owa).

    Sandbox run 50503541045 (arm64) shows the defect in one traceback: a
    precheck child ended with 0, the watch answered not_observable, and
    run_child raised ChildFailed(-9) in its branch "watched is not None". The
    read of the entry of a collected leader answers ESRCH, and that is the
    child being done, not the watcher being blind. Here the server learns of
    the end at the second read, so the watch has judged the first count by
    then: a watch that takes ESRCH for a loss of sight kills at the first.
    """
    read = _LeaderEntry(OSError(errno.ESRCH, os.strerror(errno.ESRCH)), ends_at=2)
    fake = _counted_by_the_product(monkeypatch, tmp_path, read, exit_code=0)

    with caplog.at_level(logging.DEBUG):
        await child.run_child(["a"], profile="precheck", cwd=tmp_path)

    assert len(read.read_pids) >= 2, "the watch never counted a second time: nothing was measured"
    assert set(read.read_pids) == {WATCH_PID}
    assert fake.killed == [], "the watcher killed the group of a child that had ended on its own"
    assert fake.reaped == [WATCH_PID]
    assert [record.message for record in caplog.records] == []


@pytest.mark.parametrize("number", [errno.EACCES, errno.EPERM, errno.EIO, errno.EMFILE])
async def test_counter_control_a_child_whose_group_is_really_out_of_sight_is_a_failure_even_with_exit_0(
    number: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The same child and the same exit code, with an error that does not say
    # "gone": the watcher saw nothing and stepped in, so the run is never a
    # success, exit 0 or not. The server would learn of the end at the
    # twentieth read only, and the watch has to step in at the first; a watch
    # that takes this error for "gone" counts on, the child ends with 0 and the
    # control fails at once instead of waiting for the wall clock (measured
    # with the mutation PermissionError in LEADER_GONE, which hung this test
    # in its first form).
    read = _LeaderEntry(OSError(number, os.strerror(number)), ends_at=LATE_END)
    fake = _counted_by_the_product(monkeypatch, tmp_path, read, exit_code=0)

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child(["a"], profile="precheck", cwd=tmp_path)

    assert (failure.value.exit_code, failure.value.signal) == (-9, 9)
    assert read.read_pids == [WATCH_PID], "the watch counted again after it had lost its sight"
    assert fake.killed == [WATCH_PID]
    assert fake.reaped == [WATCH_PID]


async def test_a_child_whose_entry_is_missing_while_it_lives_is_ended_by_the_watcher(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No entry for a child the kernel knows: the watcher is blind, and a blind watcher ends the child.

    Before quick 261222-q5o the missing entry alone was "gone", so the watch
    counted 0 at every poll and the child ran unwatched to its end; here it
    would end with 0 at the twentieth count, as a success nobody had watched.
    """
    read = _LeaderEntry(OSError(errno.ENOENT, os.strerror(errno.ENOENT)), ends_at=LATE_END)
    fake = _counted_by_the_product(monkeypatch, tmp_path, read, exit_code=0, probe=_kernel_says_there)

    with pytest.raises(child.ChildFailed) as failure:
        await child.run_child(["a"], profile="detect", cwd=tmp_path)

    assert (failure.value.exit_code, failure.value.signal) == (-9, 9)
    assert read.read_pids == [WATCH_PID], "the watch counted again after it had lost its sight"
    assert fake.killed == [WATCH_PID]
    assert fake.reaped == [WATCH_PID]


async def test_positive_control_a_child_that_ended_and_whose_entry_is_gone_keeps_its_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # The other half, and the guard against the race of quick 261222-owa coming
    # back: the entry is missing because the child was collected, the kernel
    # says so too, and the run is the success it was.
    read = _LeaderEntry(OSError(errno.ENOENT, os.strerror(errno.ENOENT)), ends_at=2)
    fake = _counted_by_the_product(monkeypatch, tmp_path, read, exit_code=0, probe=_kernel_says_gone)

    with caplog.at_level(logging.DEBUG):
        await child.run_child(["a"], profile="precheck", cwd=tmp_path)

    assert len(read.read_pids) >= 2
    assert fake.killed == []
    assert fake.reaped == [WATCH_PID]
    assert [record.message for record in caplog.records] == []


async def test_positive_control_a_short_child_under_the_limit_ends_with_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    counted: list[int] = []
    fake: _WatchedStart

    def size(pgid: int, *, limit: int) -> int:
        del limit
        counted.append(pgid)
        # The child ends only once the watcher has counted it: the control is
        # worthless if the watcher never ran.
        fake.release.set()
        return 1

    fake = _WatchedStart(monkeypatch, size, exit_code=0)

    with caplog.at_level(logging.DEBUG):
        await child.run_child(["a"], profile="render", cwd=tmp_path)

    assert counted == [WATCH_PID], "the watcher counted the group of the child"
    assert fake.killed == []
    assert fake.reaped == [WATCH_PID]
    assert [record.message for record in caplog.records] == []


def test_the_kill_of_the_group_swallows_a_signal_the_kernel_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    """killpg may answer EPERM; on the timeout way that error would replace ChildTimeout (quick 261223-kxs).

    The same best-effort rule as in groupwatch._kill_group and reap_group: the kill may
    fail, the word about the child may not, and the reaper behind it kills again anyway.
    """
    import signal as signals

    sent: list[int] = []

    def killpg(pgid: int, sig: int) -> None:
        del sig
        sent.append(pgid)
        raise PermissionError(errno.EPERM, os.strerror(errno.EPERM))

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(os, "killpg", killpg, raising=False)
    monkeypatch.setattr(signals, "SIGKILL", 9, raising=False)

    child._kill_group(4711)

    assert sent == [4711]
