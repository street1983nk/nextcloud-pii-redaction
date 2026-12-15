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
    BOUNDARY_FACTOR,
    FLOOD,
    FLOOD_CEILING_MIB,
    FLOOD_HARD_LIMIT_MIB,
    GRID_MIB,
    METER,
    OOM_ADJ_PROBE,
    SURVIVED,
    WINDOW_KILL,
    boundary_cap_mib,
    cap_mib_over,
    comm_of_path,
    event_growth,
    extract_ms,
    flood_target_mib,
    guard_answer,
    killed_word,
    ladder_caps_mib,
    measured,
    memory_current_bytes,
    meter_word,
    oom_value,
    projected_s,
    proposal_mib,
    round_up_mib,
    rung_runs,
    sampled_interpreter,
    settled,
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


def _oom_adj() -> ModuleType:
    return _load(OOM_ADJ_PROBE, "oom_adj_probe")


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


# -- the rung at the VmPeak itself (plan 02-41) -----------------------------------------------------


def test_the_boundary_rung_is_the_factor_one() -> None:
    assert BOUNDARY_FACTOR == 1.0


@pytest.mark.parametrize(
    ("vmpeak_kb", "expected"),
    [
        # The arm64 VmPeak of run 49241106942: 6380.765625 MiB, so 6381 and not the grid step 6400.
        (6533904, 6381),
        # The amd64 VmPeak of the same run: 5543.87 MiB.
        (5676924, 5544),
        (1024, 1),
        (1025, 2),
    ],
)
def test_the_boundary_cap_is_the_vmpeak_in_whole_mib_off_the_grid(vmpeak_kb: int, expected: int) -> None:
    assert boundary_cap_mib(vmpeak_kb) == expected
    # Never below the peak itself, and less than one MiB above it.
    assert 0 <= expected * 1024 - vmpeak_kb < 1024


@pytest.mark.parametrize("vmpeak_kb", [0, -1])
def test_a_boundary_cap_needs_a_measured_peak(vmpeak_kb: int) -> None:
    with pytest.raises(ValueError, match="needs a measured VmPeak"):
        boundary_cap_mib(vmpeak_kb)


def test_the_boundary_rung_runs_under_the_cap_of_the_profile() -> None:
    product_cap = 9728 * MIB
    assert rung_runs(boundary_cap_mib(6_533_904), product_cap)
    assert rung_runs(boundary_cap_mib(5_676_924), product_cap)
    # A peak at the cap itself still runs; one kB above it does not.
    assert rung_runs(boundary_cap_mib(9728 * 1024), product_cap)
    assert not rung_runs(boundary_cap_mib(9728 * 1024 + 1), product_cap)


# -- oom readings (plan 02-41) -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1000\n", 1000),
        ("0", 0),
        ("-500", -500),
        ("-1000\n", -1000),
        ("", None),
        ("x", None),
        ("-", None),
        ("12a", None),
        # Not ASCII digits: str.isdigit alone would take them.
        ("\u0661\u0662", None),
    ],
)
def test_an_oom_reading_is_a_whole_number_or_nothing(text: str, expected: int | None) -> None:
    assert oom_value(text) == expected


# -- the settle wait after a flood (run 49468163245) ---------------------------------------------


def test_the_cgroup_is_settled_only_under_half_its_limit() -> None:
    limit = 1024 * MIB
    assert settled(100 * MIB, limit)
    assert settled(512 * MIB - 1, limit)
    assert not settled(512 * MIB, limit)
    assert not settled(1000 * MIB, limit)


def test_a_missing_reading_is_never_settled() -> None:
    assert not settled(None, 1024 * MIB)
    assert not settled(100 * MIB, None)
    assert not settled(100 * MIB, 0)


def test_memory_current_is_read_as_bytes_or_nothing(tmp_path: Path) -> None:
    assert memory_current_bytes(tmp_path) is None
    (tmp_path / "memory.current").write_text("123456\n", encoding="ascii")
    assert memory_current_bytes(tmp_path) == 123456
    (tmp_path / "memory.current").write_text("max\n", encoding="ascii")
    assert memory_current_bytes(tmp_path) is None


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


# -- the oom_adj probe (plan 02-41) --------------------------------------------------------------


def test_the_oom_adj_probe_takes_nothing_from_the_package() -> None:
    source = OOM_ADJ_PROBE.read_text(encoding="utf-8")
    assert "pii_redaction_backend" not in source
    assert source.count("oom_score_adj") >= 2


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["/app/out.json"],
        # The value to lower to is no longer optional.
        ["/app/out.json", "1"],
        ["/app/out.json", "1", "0", "500", "extra"],
        # A relative answer path: the probe only writes absolute ones.
        ["out.json", "1", "0"],
        ["/app/out.json", "noseconds", "0"],
        ["/app/out.json", "-1", "0"],
        ["/app/out.json", "11", "0"],
        ["/app/out.json", "1", "-1001"],
        ["/app/out.json", "1", "1001"],
        ["/app/out.json", "1", "--1"],
        ["/app/out.json", "1", "null"],
        ["/app/out.json", "1", "0", "-5"],
        ["/app/out.json", "1", "0", "1001"],
        ["/app/out.json", "1", "0", "fuenfhundert"],
    ],
)
def test_the_oom_adj_probe_refuses_every_wrong_argument_list(argv: list[str]) -> None:
    assert _oom_adj().parse(argv) is None


def test_the_oom_adj_probe_takes_a_whole_argument_list() -> None:
    probe = _oom_adj()
    assert probe.parse(["/app/oom.json", "2.0", "0"]) == ("/app/oom.json", 2.0, 0, None)
    assert probe.parse(["/app/oom.json", "2.0", "0", "500"]) == ("/app/oom.json", 2.0, 0, 500)
    # Below the minimum on purpose: the unjailed counter check of variant A.
    assert probe.parse(["/app/oom.json", "2.0", "-1", "500"]) == ("/app/oom.json", 2.0, -1, 500)
    assert probe.parse(["/app/oom.json", "2.0", "-1000"]) == ("/app/oom.json", 2.0, -1000, None)


# -- the flood meter (plan 02-41, owner 15.12.2026, variant B) ------------------------------------


def _meter() -> ModuleType:
    return _load(METER, "flood_meter_probe")


def test_the_meter_takes_nothing_from_the_package_and_sits_one_under_the_child() -> None:
    source = METER.read_text(encoding="utf-8")
    assert "pii_redaction_backend" not in source
    assert _meter().METER_ADJ == 999


def test_the_word_of_the_meter_names_its_end() -> None:
    assert meter_word(0, True) == SURVIVED
    assert meter_word(-9, False) == WINDOW_KILL
    assert meter_word(-9, True) == WINDOW_KILL
    # Exit 0 without a done reading is no survival, and any other code is named by itself.
    assert meter_word(0, False) == "meter_exit:0"
    assert meter_word(2, False) == "meter_exit:2"
    assert meter_word(None, False) == "meter_exit:None"


def test_the_meter_reads_peaks_and_the_address_space_from_proc_text() -> None:
    meter = _meter()
    status = "Name:\tpython3.13\nVmPeak:\t  936204 kB\nVmHWM:\t  897736 kB\nThreads:\t1\n"
    assert meter.status_values(status) == {"VmPeak": 936204, "VmHWM": 897736}
    limits = "Limit Soft Limit Hard Limit Units\nMax address space 10200547328 10200547328 bytes\n"
    assert meter.address_space(limits) == "10200547328"
    assert meter.address_space("Max open files 64 64 files\n") == "-"


def test_the_meter_headroom_is_the_limit_minus_anon(tmp_path: Path) -> None:
    meter = _meter()
    assert meter.headroom(tmp_path) is None
    (tmp_path / "memory.max").write_text("1073741824\n", encoding="ascii")
    (tmp_path / "memory.stat").write_text("anon 100000000\nfile 5\n", encoding="ascii")
    assert meter.headroom(tmp_path) == 1073741824 - 100000000
    (tmp_path / "memory.max").write_text("max\n", encoding="ascii")
    assert meter.headroom(tmp_path) is None


@pytest.mark.parametrize(
    ("code", "timed_out", "expected"),
    [(0, False, ("ok", 0, None)), (-9, False, ("signal:9", -9, 9)), (3, False, ("exit:3", 3, None))],
)
def test_the_meter_names_the_end_of_the_child(code: int, timed_out: bool, expected: tuple[object, ...]) -> None:
    assert _meter()._end_word(code, timed_out) == expected
    assert _meter()._end_word(None, True) == ("timeout", None, None)


def test_the_meter_refuses_a_wrong_argument_list(tmp_path: Path) -> None:
    meter = _meter()
    spec = tmp_path / "spec.json"
    assert meter.parse([]) is None
    assert meter.parse([str(spec), "/app/out.json"]) is None  # no spec file
    spec.write_text(json.dumps({"argv": []}), encoding="utf-8")
    assert meter.parse([str(spec), "/app/out.json"]) is None  # keys missing
    full = dict.fromkeys(meter.SPEC_KEYS, 1)
    spec.write_text(json.dumps(full), encoding="utf-8")
    assert meter.parse([str(spec), "relative.json"]) is None
    assert meter.parse([str(spec), "/app/out.json"]) == (full, "/app/out.json")
