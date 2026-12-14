"""The parts of the L-02-12 memory measurement (plan 02-28) that run without the container.

The probe (tests/probes/mem_flood.py) and the pure helpers of
test_container_detect_memory.py are checked here on every machine, each rule
with a case that makes it fire: a flood target under the cgroup limit would
leave oom_kill at 0 and look like a flood that found no victim, a ladder rung
rounded down would measure a cap the owner never gets offered, and a comm that
matches more than the child would turn three processes into one peak.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

from pii_redaction_backend.resources import memory_guard
from tests.proc_sample import COMM_MAX
from tests.test_container_detect_memory import (
    ALIAS_NAMES,
    FLOOD,
    FLOOD_CEILING_MIB,
    FLOOD_HARD_LIMIT_MIB,
    GRID_MIB,
    HeadroomWatch,
    cap_mib_over,
    comm_of_path,
    event_growth,
    extract_ms,
    flood_target_mib,
    guard_answer,
    killed_word,
    ladder_caps_mib,
    measured,
    projected_s,
    proposal_mib,
    round_up_mib,
    rung_runs,
    sampled_interpreter,
    trace_marks,
    work_word,
)

LINUX_ONLY = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the flood probe runs on Linux only")
MIB = 1024 * 1024


def _load(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _flood() -> ModuleType:
    return _load(FLOOD, "mem_flood_probe")


# -- the measured line -----------------------------------------------------------------------


def test_every_measured_line_names_the_gap_and_the_key() -> None:
    line = measured("l_02_12_flood", {"total_mib": 1536, "killed": "child", "probe_done": None})
    assert line == "AR-MEASURE ar=L-02-12 key=l_02_12_flood total_mib=1536 killed=child probe_done=-"


# -- the target of the flood -------------------------------------------------------------------


def test_the_flood_target_is_one_and_a_half_times_the_cgroup_limit() -> None:
    # 1024 MiB of sbx-mem: over the limit, which is where the kernel acts.
    assert flood_target_mib(1024) == 1536
    assert flood_target_mib(1024) > 1024


def test_the_flood_target_stops_at_the_ceiling_of_this_test() -> None:
    # One and a half times 4096 would be 6144; the ceiling of the test wins.
    assert flood_target_mib(4096) == FLOOD_CEILING_MIB


def test_the_flood_target_stops_at_the_hard_limit_of_the_probe() -> None:
    # With the ceiling lifted out of the way, the hard limit of the probe binds.
    assert flood_target_mib(100_000, ceiling_mib=100_000) == FLOOD_HARD_LIMIT_MIB


def test_a_flood_without_a_readable_limit_is_refused() -> None:
    with pytest.raises(ValueError, match="readable cgroup limit"):
        flood_target_mib(0)


def test_the_probe_and_the_test_name_the_same_hard_limit() -> None:
    assert _flood().HARD_LIMIT == FLOOD_HARD_LIMIT_MIB


# -- the grid, the ladder and the proposal -------------------------------------------------------


@pytest.mark.parametrize(
    ("value_mib", "expected"),
    [(1, GRID_MIB), (256, 256), (257, 512), (2300, 2304)],
)
def test_a_cap_is_rounded_up_to_the_grid(value_mib: int, expected: int) -> None:
    assert round_up_mib(value_mib) == expected


def test_a_cap_is_never_rounded_down_or_off_a_zero() -> None:
    with pytest.raises(ValueError, match="positive value"):
        round_up_mib(0)
    with pytest.raises(ValueError, match="positive grid"):
        round_up_mib(512, 0)


def test_a_cap_over_a_vmpeak_needs_a_measured_peak() -> None:
    with pytest.raises(ValueError, match="measured VmPeak"):
        cap_mib_over(0, 1.5)


def test_the_ladder_has_three_rungs_over_the_measured_peak() -> None:
    # 1 048 576 kB is exactly 1024 MiB: 1280, 1536 and 2048 MiB.
    assert ladder_caps_mib(1024 * 1024) == (1280, 1536, 2048)
    # Every rung is a multiple of the grid and above the peak itself.
    for cap in ladder_caps_mib(2_788_120):
        assert cap % GRID_MIB == 0
        assert cap > 2_788_120 // 1024


def test_a_rung_over_the_cap_of_the_profile_does_not_run() -> None:
    # The probe may lower the hard limit the jail set, never raise it (EPERM).
    product_cap = 9728 * 1024 * 1024
    assert rung_runs(8448, product_cap)
    assert rung_runs(9728, product_cap)  # equal is lowering by nothing, allowed
    assert not rung_runs(9984, product_cap)
    assert not rung_runs(12800, product_cap)
    assert rung_runs(12800, None)  # no cap in the profile: every rung runs


def test_the_proposal_takes_the_highest_peak_of_both_architectures() -> None:
    assert proposal_mib({"x86_64": 1024 * 1024, "aarch64": 2 * 1024 * 1024}) == 3072
    # The order of the architectures must not change the answer.
    assert proposal_mib({"aarch64": 2 * 1024 * 1024, "x86_64": 1024 * 1024}) == 3072


def test_a_proposal_without_a_single_peak_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one measured VmPeak"):
        proposal_mib({"x86_64": 0})


# -- the counters of memory.events ----------------------------------------------------------------


def test_the_growth_of_a_counter_is_the_difference() -> None:
    assert event_growth({"oom": 0, "oom_kill": 0}, {"oom": 1, "oom_kill": 2}, "oom_kill") == 2
    assert event_growth({"oom_kill": 7}, {"oom_kill": 7}, "oom_kill") == 0


def test_a_missing_reading_is_no_growth_of_zero() -> None:
    # cgroup v1 answers None, and None must never read as "nothing happened".
    assert event_growth(None, {"oom_kill": 3}, "oom_kill") is None
    assert event_growth({"oom_kill": 3}, None, "oom_kill") is None
    assert event_growth({"oom": 1}, {"oom": 1}, "oom_kill") is None


# -- who was killed ---------------------------------------------------------------------------------


def test_a_child_that_died_in_a_cgroup_whose_oom_kill_grew_is_the_child() -> None:
    assert killed_word(child_failed=True, oom_kill_growth=1, heartbeat_ok=True) == "child"


def test_a_server_that_stops_answering_outranks_everything_else() -> None:
    assert killed_word(child_failed=True, oom_kill_growth=1, heartbeat_ok=False) == "server"
    assert killed_word(child_failed=False, oom_kill_growth=0, heartbeat_ok=False) == "server"


def test_without_a_kill_the_word_is_none() -> None:
    assert killed_word(child_failed=True, oom_kill_growth=0, heartbeat_ok=True) == "none"
    assert killed_word(child_failed=False, oom_kill_growth=1, heartbeat_ok=True) == "none"
    # An unreadable counter is not a kill either.
    assert killed_word(child_failed=True, oom_kill_growth=None, heartbeat_ok=True) == "none"


# -- the name the sampler reads --------------------------------------------------------------------


def test_the_sampled_interpreter_is_the_same_one_under_another_name() -> None:
    found = sampled_interpreter("/app/.venv/bin/python", exists=lambda path: path.endswith("python3.13"))
    assert found == "/app/.venv/bin/python3.13"
    assert comm_of_path(found) == "python3.13"


def test_the_sampled_interpreter_never_takes_the_name_the_server_already_has() -> None:
    # Started as python3 itself: that name is no longer unique, the next one is.
    found = sampled_interpreter("/app/.venv/bin/python3", exists=lambda _path: True)
    assert found == "/app/.venv/bin/python3.13"


def test_without_a_second_name_the_sampler_gets_nothing() -> None:
    assert sampled_interpreter("/app/.venv/bin/python", exists=lambda _path: False) is None
    # The plain name belongs to the server (PID 1) and to pytest: never a candidate.
    assert "python" not in ALIAS_NAMES


def test_a_comm_is_cut_where_the_kernel_cuts_it() -> None:
    assert comm_of_path("/opt/a-very-long-interpreter-name") == "a-very-long-int"
    assert len(comm_of_path("/opt/a-very-long-interpreter-name")) == COMM_MAX


# -- the trace of the detect work -------------------------------------------------------------------

TRACE = "\n".join(
    [
        "MARK t=0.0s step=start torch=nein rss=-",
        "Thread 0x0000ffff (most recent call first):",
        "MARK t=6.1s step=spacy_loaded torch=nein rss=-",
        "EXTRACT ms=137",
        "MARK t=12.2s step=done torch=ja rss=-",
    ]
)


def test_the_marks_of_a_trace_are_read_in_order() -> None:
    assert trace_marks(TRACE) == ["start", "spacy_loaded", "done"]
    assert trace_marks("") == []


def test_the_last_extract_line_wins() -> None:
    assert extract_ms(TRACE) == 137
    assert extract_ms(f"{TRACE}\nEXTRACT ms=240") == 240
    assert extract_ms("EXTRACT ms=-") is None
    assert extract_ms("") is None


def test_the_word_of_a_run_names_the_step_it_raised_in() -> None:
    raised = TRACE.replace("step=done", "step=raised:MemoryError")
    assert work_word("exit:1", trace_marks(raised)) == "raised:MemoryError"
    assert work_word("ok", trace_marks(TRACE)) == "done"
    # An exit code without a done mark stays the end word, never "done".
    assert work_word("signal:9", ["start"]) == "signal:9"
    assert work_word("timeout", []) == "timeout"
    assert work_word("ok", ["start"]) == "ok"


# -- the projection and the RAM guard ------------------------------------------------------------------


def test_the_projection_of_the_wall_clock_is_marked_as_one() -> None:
    assert projected_s(300) == (2400, 3300)
    assert projected_s(1) == (8, 11)


def test_the_guard_answer_is_the_need_of_the_kind_plus_the_reserve() -> None:
    need = memory_guard.NEED["soffice"] + memory_guard.RESERVE
    assert guard_answer(need, "soffice")
    assert not guard_answer(need - 1, "soffice")
    # An unreadable headroom admits nothing (fail safe of memory_guard).
    assert not guard_answer(None, "render")
    # The finding behind l_02_12_guard: NEED has no entry for detect at all.
    assert "detect" not in memory_guard.NEED


# -- the watcher of the headroom --------------------------------------------------------------------


def test_a_headroom_that_cannot_be_read_is_not_a_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    watch = HeadroomWatch()
    monkeypatch.setattr(memory_guard, "headroom_bytes", lambda: None)
    watch.sample()
    assert (watch.samples, watch.lowest, watch.highest) == (0, None, None)


def test_the_watcher_keeps_the_lowest_and_the_highest_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    readings = iter([900, 100, 400])
    monkeypatch.setattr(memory_guard, "headroom_bytes", lambda: next(readings))
    watch = HeadroomWatch()
    for _ in range(3):
        watch.sample()
    assert (watch.samples, watch.lowest, watch.highest) == (3, 100, 900)


# -- the probe itself ----------------------------------------------------------------------------------


def test_the_probe_takes_nothing_from_the_package() -> None:
    source = FLOOD.read_text(encoding="utf-8")
    assert "pii_redaction_backend" not in source
    assert source.count("HARD_LIMIT") >= 2


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["64", "16", "/app/out.json"],
        ["64", "16", "/app/out.json", "1", "extra"],
        ["0", "16", "/app/out.json", "1"],
        ["64", "0", "/app/out.json", "1"],
        # A step above the limit is a typo, not a flood.
        ["16", "64", "/app/out.json", "1"],
        # Over the hard limit of the probe.
        ["9000", "64", "/app/out.json", "1"],
        # A relative answer path: the probe only writes absolute ones.
        ["64", "16", "out.json", "1"],
        ["64", "16", "/app/out.json", "noseconds"],
        ["64", "16", "/app/out.json", "-1"],
        ["64", "16", "/app/out.json", "121"],
        ["sechzig", "16", "/app/out.json", "1"],
    ],
)
def test_the_probe_refuses_every_wrong_argument_list(argv: list[str]) -> None:
    assert _flood().parse(argv) is None


def test_the_probe_takes_a_whole_argument_list() -> None:
    assert _flood().parse(["1536", "64", "/app/flood.json", "10.0"]) == (1536, 64, "/app/flood.json", 10.0)


@LINUX_ONLY
def test_the_probe_really_takes_the_memory_and_answers_every_step(tmp_path: Path) -> None:
    """Positive control of the probe: without this a flood that took nothing would look the same."""
    out = tmp_path / "flood.json"
    done = subprocess.run(  # noqa: S603 - a fixed probe of this repository with fixed arguments
        [sys.executable, "-I", str(FLOOD), "8", "4", str(out), "0"],
        check=False,
        capture_output=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr[-500:]
    answer = json.loads(out.read_text(encoding="utf-8"))
    assert answer["done"] is True
    assert answer["error"] is None
    assert answer["total_mib"] == 8
    assert answer["steps"] == 2
    assert answer["pid"] > 0


@LINUX_ONLY
def test_the_probe_answers_off_a_wrong_argument_list_with_exit_2(tmp_path: Path) -> None:
    done = subprocess.run(  # noqa: S603 - a fixed probe of this repository with fixed arguments
        [sys.executable, "-I", str(FLOOD), "8", "4", str(tmp_path / "flood.json")],
        check=False,
        capture_output=True,
        timeout=60,
    )
    assert done.returncode == 2


def test_the_probe_touches_every_page_it_takes() -> None:
    """The write per page is what makes VmRSS grow; a calloc alone would only grow the address space."""
    source = FLOOD.read_text(encoding="utf-8")
    assert "PAGE_BYTES" in source
    assert "block[offset] = 1" in source
