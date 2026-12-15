"""The probe of plan 02-38 (tests/probes/burn_cpu_oom.py), checked without the container.

The argument rules and the cap of the workers are pure and run on every
machine. Everything that forks or reads RUSAGE_CHILDREN runs only on Linux,
where the container measurement runs as well; on Windows os.fork and
resource are missing. The positive control is the one that matters: a probe
whose children never ran at the same time would give a CPU delta no larger
than its wall time, and then the corner measurement in the container would
only show one core, whatever reason the runner gave.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Final

import pytest

PROBE: Final = Path(__file__).with_name("probes") / "burn_cpu_oom.py"
LINUX_ONLY = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="os.fork and RUSAGE_CHILDREN of Linux")

# Two children and two CPU seconds: enough that two busy cores show clearly
# above the wall time, small enough that the test never hangs on a slow machine.
CONTROL_WORKERS: Final = 2
CONTROL_TARGET_CPU_S: Final = 2.0
# A probe that has to finish well inside the budget of the test runner.
SHORT_TARGET_CPU_S: Final = 0.5
RUN_TIMEOUT_S: Final = 60.0
WRONG_ARGUMENTS: Final = 2
# Signal 9 by number: the signal module of Windows has no SIGKILL, and pyright checks there.
SIGKILL: Final = 9
COMPARISON_EXIT: Final = 1


def _probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("burn_cpu_oom_probe", PROBE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(out: Path, workers: int, target: float, end: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603 - test probe, fixed arguments
        [sys.executable, "-I", str(PROBE), str(out), str(workers), str(target), end],
        check=False,
        timeout=RUN_TIMEOUT_S,
        capture_output=True,
    )


# -- arguments and the cap, on every machine ---------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["out.json", "2", "5"],
        ["out.json", "2", "5", "exit", "more"],
        ["", "2", "5", "exit"],
        ["out.json", "0", "5", "exit"],
        ["out.json", "-1", "5", "exit"],
        ["out.json", "two", "5", "exit"],
        ["out.json", "٢", "5", "exit"],
        ["out.json", "2", "0", "exit"],
        ["out.json", "2", "-5", "exit"],
        ["out.json", "2", "nan", "exit"],
        ["out.json", "2", "five", "exit"],
        ["out.json", "2", "201", "exit"],
        ["out.json", "2", "5", "sigterm"],
        ["out.json", "2", "5", "SIGKILL"],
    ],
)
def test_wrong_or_implausible_arguments_are_refused(argv: list[str]) -> None:
    assert _probe().parse(argv) is None


def test_plausible_arguments_are_taken_as_given() -> None:
    probe = _probe()
    assert probe.parse(["out.json", "4", "124", "sigkill"]) == ("out.json", 4, 124.0, "sigkill")
    assert probe.parse(["out.json", "1", "0.5", "exit"]) == ("out.json", 1, 0.5, "exit")
    # Positive control of the upper bound: the largest target still counts.
    assert probe.parse(["out.json", "1", str(probe.MAX_TARGET_CPU_S), "exit"]) is not None


@pytest.mark.parametrize(
    ("asked", "available", "expected"),
    [(1, 8, 1), (3, 8, 3), (8, 8, 4), (16, 2, 2), (4, 1, 1), (2, 4, 2)],
)
def test_the_workers_are_capped_by_the_cores_and_by_four(asked: int, available: int, expected: int) -> None:
    assert _probe().capped_workers(asked, available) == expected


def test_the_budget_stays_below_the_soffice_wall_and_the_cap_at_four() -> None:
    from pii_redaction_backend.sandbox.profiles import profile_for

    probe = _probe()
    soffice = profile_for("soffice")
    assert soffice.wall_s > probe.WALL_BUDGET_S
    assert soffice.cpu_s < probe.MAX_TARGET_CPU_S
    assert probe.MAX_WORKERS == 4


def test_the_probe_knows_nothing_of_the_package() -> None:
    assert "pii_redaction_backend" not in PROBE.read_text(encoding="utf-8")


def test_wrong_arguments_write_nothing(tmp_path: Path) -> None:
    out = tmp_path / "answer.json"
    done = _run(out, 0, 1.0, "exit")
    assert done.returncode == WRONG_ARGUMENTS
    assert not out.exists()
    assert not Path(f"{out}.tmp").exists()


# -- forking, Linux only -------------------------------------------------------------------------


@LINUX_ONLY
def test_positive_control_two_children_give_more_cpu_than_wall(tmp_path: Path) -> None:
    out = tmp_path / "answer.json"
    probe = _probe()
    if probe.cores() < CONTROL_WORKERS:
        pytest.skip("one core: no two children can run at the same time")
    done = _run(out, CONTROL_WORKERS, CONTROL_TARGET_CPU_S, "exit")
    answer = json.loads(out.read_text(encoding="utf-8"))
    assert done.returncode == COMPARISON_EXIT, done.stderr
    assert answer["phase"] == "done"
    assert answer["workers"] == CONTROL_WORKERS
    assert answer["target_reached"] is True
    assert answer["cpu_s"] >= CONTROL_TARGET_CPU_S
    # The proof that more than one core counted: the delta is larger than the wall time.
    assert answer["cpu_s"] > answer["elapsed_s"], answer
    assert answer["children"] >= CONTROL_WORKERS


@LINUX_ONLY
def test_sigkill_arrives_as_signal_9_and_exit_as_1(tmp_path: Path) -> None:
    killed = _run(tmp_path / "killed.json", 1, SHORT_TARGET_CPU_S, "sigkill")
    ended = _run(tmp_path / "ended.json", 1, SHORT_TARGET_CPU_S, "exit")
    # subprocess reports a child killed by a signal as minus the signal number, as asyncio does.
    assert killed.returncode == -SIGKILL
    assert ended.returncode == COMPARISON_EXIT
    # Both wrote their answer before the end, so the measurement can read how far they came.
    for name in ("killed.json", "ended.json"):
        answer = json.loads((tmp_path / name).read_text(encoding="utf-8"))
        assert answer["phase"] == "done"
        assert answer["target_reached"] is True
    assert json.loads((tmp_path / "killed.json").read_text(encoding="utf-8"))["end"] == "sigkill"


@LINUX_ONLY
def test_the_group_stands_in_the_file_before_the_first_fork(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """In process: the first fork reads the file and finds the group already written."""
    if sys.platform == "win32":
        pytest.skip("no process groups")
    import os

    probe = _probe()
    out = tmp_path / "answer.json"
    seen: list[dict[str, object]] = []

    def no_fork() -> int:
        seen.append(json.loads(out.read_text(encoding="utf-8")))
        msg = "stop after the first fork"
        raise RuntimeError(msg)

    monkeypatch.setattr(probe, "_fork", no_fork)
    with pytest.raises(RuntimeError, match="first fork"):
        probe.main([str(out), "1", "1", "exit"])
    assert seen == [{"pgid": os.getpgid(0), "phase": "started"}]
