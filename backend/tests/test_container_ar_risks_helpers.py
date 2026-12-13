"""The parts of the AR-02 risk measurements (quick 261129-ocx) that run without the container.

The two probes (tests/probes/signals.py, tests/probes/fork_flood.py) and the
helpers of test_container_ar_risks.py are checked here on every machine, each
rule with its own positive control: a signal probe that never reached kill()
would answer the same word as a jail that refused it, and a flood probe that
forked nothing would make the group kill look complete.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import ModuleType

import pytest

from tests.test_container_ar_risks import (
    FLOOD,
    FLOOD_LIMIT,
    SIGNALS,
    escapee_ok_to_kill,
    measure_line,
    signal_args,
    status_threads,
    task_state,
)

NO_SUCH_PID = 999_999_999
LINUX_ONLY = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="kill and fork semantics of Linux")


def _load(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _signals() -> ModuleType:
    return _load(SIGNALS, "signals_probe")


def _flood() -> ModuleType:
    return _load(FLOOD, "fork_flood_probe")


# -- AR-MEASURE lines ----------------------------------------------------------------------


def test_measure_line_keeps_the_order_and_one_token_per_value() -> None:
    line = measure_line("AR-02-03", {"profile": "soffice", "target": "server", "errno": "EPERM"})
    assert line == "AR-MEASURE ar=AR-02-03 profile=soffice target=server errno=EPERM"


def test_measure_line_writes_words_for_none_and_booleans_and_no_space() -> None:
    line = measure_line("AR-02-01", {"reaped": True, "escaped": False, "error": None, "exit": "exit=134 signal=None"})
    assert line == "AR-MEASURE ar=AR-02-01 reaped=true escaped=false error=- exit=exit=134_signal=None"
    # Positive control of the split: every field is one token, as grep and the JSON import need.
    assert len(line.split()) == 6


# -- the signal probe ------------------------------------------------------------------------


def test_signal_args_send_only_signal_0_to_the_server_and_frpc() -> None:
    args = signal_args(1, 42, 4711)
    assert args == ["server=1:0", "frpc=42:0", "decoy=4711:15"]


@pytest.mark.parametrize(("server", "frpc", "decoy"), [(1, 1, 7), (1, 7, 1), (1, 7, 7), (0, 7, 8), (1, -3, 8)])
def test_signal_args_refuse_a_decoy_that_is_the_server_or_frpc_or_a_bad_pid(server: int, frpc: int, decoy: int) -> None:
    with pytest.raises(ValueError, match="pid"):
        signal_args(server, frpc, decoy)


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["out.json"],
        ["out.json", "server=1"],
        ["out.json", "server=1:9"],
        ["out.json", "server=1:15"],
        ["out.json", "x=0:0"],
        ["out.json", "x=-1:0"],
        ["out.json", "x=abc:0"],
        ["out.json", "=5:0"],
        ["out.json", "a=5:0", "a=6:0"],
        ["relative.json", "a=5:0"],
    ],
)
def test_the_signal_probe_refuses_wrong_arguments(argv: list[str]) -> None:
    # Pure: parse() never calls kill. SIGTERM to pid 1 is refused like any signal but 0 and 15.
    if argv and argv[0] == "out.json":
        argv = [f"/abs/{argv[0]}", *argv[1:]]
    assert _signals().parse(argv) is None


def test_the_signal_probe_takes_signal_0_and_15() -> None:
    parsed = _signals().parse(["/abs/out.json", "server=1:0", "decoy=77:15"])
    assert parsed == ("/abs/out.json", [("server", 1, 0), ("decoy", 77, 15)])


def test_the_signal_probe_refuses_wrong_arguments_in_main_without_writing(tmp_path: Path) -> None:
    out = tmp_path / "answer.json"
    assert _signals().main([str(out), "server=1:15"]) == 2
    assert not out.exists()


@LINUX_ONLY
def test_positive_control_the_signal_probe_reaches_kill(tmp_path: Path) -> None:
    sleep = shutil.which("sleep")
    assert sleep is not None
    decoy = subprocess.Popen([sleep, "30"], start_new_session=True)  # noqa: S603 - a fixed tool
    try:
        out = tmp_path / "answer.json"
        argv = [str(out), f"gone={NO_SUCH_PID}:0", f"decoy={decoy.pid}:15"]
        assert _signals().main(argv) == 0
        answer = json.loads(out.read_text(encoding="utf-8"))
        assert answer["self"] == "ok"
        assert answer["targets"] == {"gone": "ESRCH", "decoy": "ok"}
        # Every way of plan 02-27 was really walked: a pid that is gone answers
        # ESRCH in each of them, a section the probe skipped would be missing.
        for section in ("targets_tkill", "targets_prlimit", "targets_setown"):
            assert answer[section]["gone"] == "ESRCH", section
        # The own ways answer ok here, nothing forbids them in this process.
        own = answer["own"]
        assert [own[name] for name in ("self_kill", "self_tkill", "prlimit_self", "fcntl_getown")] == ["ok"] * 4
        assert [answer["pid"], answer["tid"]] == [os.getpid(), threading.get_native_id()]
        assert answer["pgid"] > 0
        # SIGTERM really arrived: the probe can end a process where nothing forbids it.
        assert decoy.wait(timeout=10) == -15
    finally:
        if decoy.poll() is None:
            decoy.kill()
            decoy.wait(timeout=10)


# -- the fork flood probe --------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["3", "0"],
        ["0", "0", "/abs/out.json"],
        [str(2001), "0", "/abs/out.json"],
        ["3", "601", "/abs/out.json"],
        ["3", "-1", "/abs/out.json"],
        ["3", "0", "relative.json"],
        ["3", "0", "/abs/out.json", "escape"],
        ["x", "0", "/abs/out.json"],
    ],
)
def test_the_flood_probe_refuses_wrong_arguments_and_any_limit_over_its_cap(argv: list[str]) -> None:
    assert _flood().parse(argv) is None


def test_the_flood_probe_takes_a_bounded_limit_and_its_two_mode_words() -> None:
    probe = _flood()
    assert probe.HARD_LIMIT == 2000
    assert FLOOD_LIMIT <= probe.HARD_LIMIT
    assert probe.parse(["2000", "600", "/abs/out.json"]) == (2000, 600.0, "/abs/out.json", False, False)
    assert probe.parse(["3", "0.5", "/abs/out.json", "setsid"]) == (3, 0.5, "/abs/out.json", True, False)
    # Plan 02-26: the fork and exit chain, the one mode the group watcher cannot see.
    assert probe.parse(["3", "0.5", "/abs/out.json", "churn"]) == (3, 0.5, "/abs/out.json", False, True)


@LINUX_ONLY
@pytest.mark.parametrize("setsid", [False, True])
def test_positive_control_the_flood_probe_forks_exactly_its_limit(tmp_path: Path, setsid: bool) -> None:
    out = tmp_path / "flood.json"
    argv = [sys.executable, "-I", str(FLOOD), "3", "0", str(out), *(["setsid"] if setsid else [])]
    # Its own session, as run_child starts every child: the probe leads its group.
    result = subprocess.run(argv, check=False, timeout=60, start_new_session=True)  # noqa: S603 - the probe here
    assert result.returncode == 0
    answer = json.loads(out.read_text(encoding="utf-8"))
    assert answer["done"] is True
    assert answer["forked"] == 3
    assert answer["error"] is None
    assert answer["setsid"] is setsid
    # Unjailed here: the check children leave the group (positive control of the
    # errno field the container test asserts EPERM for); without setsid no check runs.
    expected = "ok" if setsid else None
    assert answer["setsid_errno"] == expected
    assert answer["setpgid_errno"] == expected
    assert len(set(answer["children"])) == 3
    assert answer["pgid"] == answer["pid"]
    assert not out.with_name("flood.json.tmp").exists()


@LINUX_ONLY
def test_positive_control_the_churn_mode_forks_in_rounds_and_keeps_no_child(tmp_path: Path) -> None:
    # Plan 02-26: every child ends at once and is collected, so the group of the
    # probe never grows; the count of what it did still has to be there.
    out = tmp_path / "churn.json"
    argv = [sys.executable, "-I", str(FLOOD), "5", "0.5", str(out), "churn"]
    result = subprocess.run(argv, check=False, timeout=120, start_new_session=True)  # noqa: S603 - the probe here
    assert result.returncode == 0
    answer = json.loads(out.read_text(encoding="utf-8"))
    assert answer["done"] is True
    assert answer["churn"] is True
    assert answer["rounds"] >= 1
    assert answer["forked"] >= answer["rounds"], answer
    assert answer["error"] is None
    assert answer["children"] == [], "a churn child is collected, never kept"


@LINUX_ONLY
def test_the_flood_probe_writes_its_group_before_it_forks(tmp_path: Path) -> None:
    out = tmp_path / "flood.json"
    argv = [sys.executable, "-I", str(FLOOD), "1", "5", str(out)]
    process = subprocess.Popen(argv, start_new_session=True)  # noqa: S603 - the probe of this repository
    try:
        deadline = time.monotonic() + 30
        while not out.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        first = json.loads(out.read_text(encoding="utf-8"))
        assert first["pgid"] == process.pid
    finally:
        import os
        import signal

        if sys.platform != "win32":
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=10)


# -- /proc text --------------------------------------------------------------------------------


def test_status_threads_reads_the_thread_count() -> None:
    assert status_threads("Name:\tsoffice.bin\nThreads:\t12\nVmPeak:\t 1 kB\n") == 12
    assert status_threads("Name:\tkthreadd\n") is None
    assert status_threads("Threads:\tmany\n") is None


def test_task_state_reads_the_word_after_the_command() -> None:
    # A command with a space and a closing parenthesis, as /proc allows: rpartition keeps it apart.
    assert task_state("123 (soffice) bin) R 1 123 123 0") == "R"
    assert task_state("123 (sleep) S 1 2 3") == "S"
    assert task_state("garbage") is None


@pytest.mark.parametrize(
    ("fields", "pid", "me", "expected"),
    [
        (("S", 500, 77), 77, 500, True),
        (("S", 500, 77), 77, 501, False),
        (("S", 500, 70), 77, 500, False),
        (("Z", 500, 77), 77, 500, True),
        (None, 77, 500, False),
    ],
)
def test_an_escapee_is_killed_only_when_it_is_our_child_and_leads_its_own_group(
    fields: tuple[str, int, int] | None, pid: int, me: int, expected: bool
) -> None:
    assert escapee_ok_to_kill(fields, pid, me) is expected
