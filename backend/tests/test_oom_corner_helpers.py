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


# -- the pure parts of test_container_oom_corner.py, on every machine -----------------------------


def test_the_corner_target_is_the_line_of_the_runner() -> None:
    from pii_redaction_backend.runner import runner
    from pii_redaction_backend.sandbox.profiles import profile_for
    from tests.test_container_oom_corner import BELOW_TARGET_CPU_S, CORNER_TARGET_CPU_S

    # Read from the runner, not from the module: the corner case aims exactly at the line it draws.
    line = profile_for("soffice").cpu_s - runner._CPU_SLACK_S
    assert line == CORNER_TARGET_CPU_S
    assert line - BELOW_TARGET_CPU_S > 100


@pytest.mark.parametrize(("cores", "expected"), [(None, 1), (1, 1), (2, 2), (4, 4), (12, 4)])
def test_probe_workers_follow_the_cores_up_to_four(cores: int | None, expected: int) -> None:
    from tests.test_container_oom_corner import probe_workers

    assert probe_workers(cores) == expected


def test_the_corner_line_keeps_order_and_one_token_per_value() -> None:
    from tests.test_container_oom_corner import corner_line

    line = corner_line("below_exit", {"state": "render_failed", "cpu_s": None, "target_reached": True, "end": "a b"})
    assert line == "OOM-CORNER case=below_exit state=render_failed cpu_s=- target_reached=ja end=a_b"
    assert corner_line("x", {"target_reached": False}) == "OOM-CORNER case=x target_reached=nein"


@pytest.mark.parametrize(
    ("end", "expected"),
    [
        ("exit=-9 signal=9", (-9, 9)),
        ("exit=1 signal=None", (1, None)),
        ("exit=134 signal=None", (134, None)),
        ("timeout", (None, None)),
        ("pdf", (None, None)),
        (None, (None, None)),
    ],
)
def test_end_numbers_read_the_end_word(end: str | None, expected: tuple[int | None, int | None]) -> None:
    from tests.test_container_oom_corner import end_numbers

    assert end_numbers(end) == expected


def test_the_end_word_of_a_real_child_failed_reads_back() -> None:
    """Positive control against the producer of the word, not against a copy of its format."""
    from pii_redaction_backend.workers import child
    from tests.test_container_corpus import soffice_end
    from tests.test_container_oom_corner import end_numbers

    assert end_numbers(soffice_end(child.ChildFailed(-9))) == (-9, 9)
    assert end_numbers(soffice_end(child.ChildFailed(1))) == (1, None)


def test_a_case_is_merged_and_the_others_stay() -> None:
    from tests.test_container_oom_corner import merged_measurement

    first = merged_measurement(None, "below_exit", {"state": "render_failed"})
    both = merged_measurement(first, "corner_sigkill", {"state": "render_timeout"})
    assert both == {"below_exit": {"state": "render_failed"}, "corner_sigkill": {"state": "render_timeout"}}
    assert merged_measurement("broken", "a", {"x": 1}) == {"a": {"x": 1}}
    # The input is not changed in place.
    assert first == {"below_exit": {"state": "render_failed"}}


def test_every_case_names_what_it_does_not_prove() -> None:
    from tests import test_container_oom_corner as corner

    assert corner.NOT_PROVEN_PROBE == "reachability of the corner with real libreoffice"
    assert corner.NOT_PROVEN_REAL == "classification of the reason, only reachability"
    assert corner.SUBSTITUTE_PROBE == "self sigkill, no kernel oom"
    assert set(corner.JOBS) == {
        *(case for case, *_ in corner.PROBE_CASES),
        *(f"soffice_real_{cap}" for cap, _ in corner.REAL_CAPS),
    }
    assert len(set(corner.JOBS.values())) == len(corner.JOBS)


def test_the_heavy_docx_passes_the_zip_and_pixel_checks(tmp_path: Path) -> None:
    """The document of case 4 at full size, through the product's own checks: no refusal before soffice."""
    from pii_redaction_backend.intake import imagecheck, limits, zipcheck
    from tests.test_container_oom_corner import CORNER_IMAGES, CORNER_SIDE, TEXT_PAGES, corner_docx, gradient_png

    pictures = [gradient_png(CORNER_SIDE, variant) for variant in range(CORNER_IMAGES)]
    path = corner_docx(tmp_path / "heavy.docx", TEXT_PAGES, pictures)
    zipped = zipcheck.check_zip(path)
    images = imagecheck.check_images(path)
    assert images.images == CORNER_IMAGES
    assert images.pixels == CORNER_IMAGES * CORNER_SIDE * CORNER_SIDE
    assert images.pixels <= limits.MAX_PACKAGE_PIXELS
    assert CORNER_SIDE * CORNER_SIDE <= limits.MAX_IMAGE_PIXELS
    assert f"word/media/i{CORNER_IMAGES}.png" in zipped.names
    assert TEXT_PAGES + CORNER_IMAGES == limits.MAX_PAGES
    # Four different pictures: LibreOffice cannot decode one and reuse it for the other three.
    assert len(set(pictures)) == CORNER_IMAGES
    assert path.stat().st_size <= limits.ZIP_MAX_TOTAL_BYTES
