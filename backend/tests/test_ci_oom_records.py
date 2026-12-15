"""ci/oom_records.py: the kernel's own victims of sbx-mem as the gate of the flood (plan 02-41, owner 15.12.2026).

The records below are the shape the kernel prints (dmesg -T), with the table
rows and the "Killed process" line copied from the local measurement A of
raw/02-41-diagnose.txt (WSL2 6.6) and, for the gap after the death of a
child, the order the runner showed in run 49474961060 (five kills of the
child, then pytest at oom_score_adj 0). Each rule has a case that makes it
fire.
"""

import io
from types import ModuleType

import pytest

from tests.conftest import ci_module

ID = "e7e9bd428a97b7c04dba736dab321f253936adf6287c77bef38dd1cfddcfd3f4"
OTHER_ID = "7043dde6e11736ea6f76799415ca984c855c43623de2d9cd060d7ac6311d8a05"
STAMP = "[Tue Dec 15 04:56:02 2026]"
HEADER = f"{STAMP} [  pid  ]   uid  tgid total_vm      rss pgtables_bytes swapents oom_score_adj name"


def orc() -> ModuleType:
    return ci_module("oom_records")


def _row(pid: int, adj: int, name: str) -> str:
    return f"{STAMP} [  {pid}] 10001 {pid}    40638    13944   229376        0          {adj:>4} {name}"


def record(rows: list[tuple[int, int, str]], victim: tuple[int, int, str], container: str = ID) -> str:
    """One memcg OOM record as the kernel prints it."""
    pid, adj, name = victim
    lines = [
        f"{STAMP} python3.13 invoked oom-killer: gfp_mask=0xcc0(GFP_KERNEL), order=0, oom_score_adj=1000",
        f"{STAMP} Memory cgroup stats for /system.slice/docker-{container}.scope:",
        f"{STAMP} anon 1006632960",
        HEADER,
        *(_row(*row) for row in rows),
        (
            f"{STAMP} oom-kill:constraint=CONSTRAINT_MEMCG,nodemask=(null),cpuset=docker-{container}.scope,"
            f"mems_allowed=0,oom_memcg=/system.slice/docker-{container}.scope,"
            f"task_memcg=/system.slice/docker-{container}.scope,task={name},pid={pid},uid=10001"
        ),
        (
            f"{STAMP} Memory cgroup out of memory: Killed process {pid} ({name}) total-vm:936204kB, "
            f"anon-rss:896584kB, file-rss:2048kB, shmem-rss:0kB, UID:10001 pgtables:1820kB oom_score_adj:{adj}"
        ),
    ]
    return "\n".join(lines)


SERVER = (92349, 0, "python")
FRPC = (92365, 0, "frpc")
PYTEST = (92530, 0, "python")


def _child(pid: int) -> tuple[int, int, str]:
    return (pid, 1000, "python3.13")


def test_the_measured_local_record_takes_the_child() -> None:
    text = record([SERVER, FRPC, PYTEST, _child(92562)], _child(92562))
    records = orc().judge(text, ID)
    assert records == [
        {
            "victim": 92562,
            "name": "python3.13",
            "adj": 1000,
            "child_alive": False,
            "meter_alive": False,
            "word": "child",
        }
    ]
    assert orc().verdict(records) == 0


def test_pytest_taken_while_a_living_child_stood_in_the_table_is_other() -> None:
    text = record([SERVER, FRPC, PYTEST, _child(92562)], PYTEST)
    records = orc().judge(text, ID)
    assert [entry["word"] for entry in records] == ["other"]
    assert orc().verdict(records) == 1


def test_pytest_taken_right_after_the_child_died_is_named_not_failed() -> None:
    # Run 49474961060: the dying child may still stand in the table of the
    # next record, but an earlier "Killed process" line already named it.
    child = _child(92579)
    text = "\n".join(
        [
            record([SERVER, FRPC, PYTEST, child], child),
            record([SERVER, FRPC, PYTEST, child], PYTEST),
        ]
    )
    records = orc().judge(text, ID)
    assert [entry["word"] for entry in records] == ["child", "no_child"]
    assert orc().verdict(records) == 0


def test_without_any_kill_of_the_child_the_gate_fails() -> None:
    text = record([SERVER, FRPC, PYTEST], PYTEST)
    records = orc().judge(text, ID)
    assert [entry["word"] for entry in records] == ["no_child"]
    assert orc().verdict(records) == 1
    assert orc().verdict([]) == 1


def test_records_of_another_container_do_not_count() -> None:
    text = "\n".join(
        [
            record([SERVER, PYTEST, _child(93134)], PYTEST, container=OTHER_ID),
            record([SERVER, PYTEST, _child(92562)], _child(92562)),
        ]
    )
    records = orc().judge(text, ID)
    assert [entry["victim"] for entry in records] == [92562]
    assert orc().verdict(records) == 0


def test_the_summary_line_counts_every_word(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    child = _child(92579)
    text = "\n".join([record([SERVER, PYTEST, child], child), record([SERVER, PYTEST, child], PYTEST)])
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    assert orc().main([ID]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[-1] == "OOM-RECORDS sbx_mem=2 child=1 meter=0 no_child=1 other=0"
    assert out[0] == "OOM-RECORD victim=92579 name=python3.13 adj=1000 child_alive=no meter_alive=no word=child"


@pytest.mark.parametrize("argv", [[], ["sbx-mem"], [ID, "extra"], ["XYZ" * 10]])
def test_a_wrong_argument_list_is_exit_2(argv: list[str]) -> None:
    assert orc().main(argv) == 2


def test_a_cgroupfs_path_names_the_container_as_well() -> None:
    # Measurement A of raw/02-41-diagnose.txt ran under cgroupfs: oom_memcg=/docker/<id>.
    text = record([SERVER, PYTEST, _child(92562)], _child(92562)).replace(
        f"/system.slice/docker-{ID}.scope", f"/docker/{ID}"
    )
    assert [entry["word"] for entry in orc().judge(text, ID)] == ["child"]


def test_a_task_table_with_more_columns_still_yields_the_adj() -> None:
    # The last number before the name is oom_score_adj, whatever a kernel prints before it.
    wide = f"{STAMP} [  92562] 10001 92562 234051 224658 0 0 1863680 0 1000 python3.13"
    text = record([SERVER, PYTEST], PYTEST).replace(HEADER, f"{HEADER}\n{wide}")
    assert [entry["word"] for entry in orc().judge(text, ID)] == ["other"]


# -- variant B: the meter at 999 (owner 15.12.2026) ---------------------------------------------------

METER = (92600, 999, "python")


def test_the_meter_taken_after_the_child_is_the_named_end() -> None:
    child = _child(92579)
    text = "\n".join(
        [
            record([SERVER, FRPC, PYTEST, METER, child], child),
            record([SERVER, FRPC, PYTEST, METER, child], METER),
        ]
    )
    records = orc().judge(text, ID)
    assert [entry["word"] for entry in records] == ["child", "meter"]
    assert orc().verdict(records) == 0


def test_the_meter_taken_while_the_child_lived_is_other() -> None:
    text = record([SERVER, PYTEST, METER, _child(92579)], METER)
    assert [entry["word"] for entry in orc().judge(text, ID)] == ["other"]


def test_pytest_taken_while_the_meter_lived_is_other() -> None:
    child = _child(92579)
    text = "\n".join([record([SERVER, PYTEST, METER, child], child), record([SERVER, PYTEST, METER, child], PYTEST)])
    records = orc().judge(text, ID)
    assert [entry["word"] for entry in records] == ["child", "other"]
    assert records[1]["meter_alive"] is True
    assert orc().verdict(records) == 1


def test_pytest_taken_after_child_and_meter_died_is_no_child() -> None:
    child = _child(92579)
    rows = [SERVER, PYTEST, METER, child]
    text = "\n".join([record(rows, child), record(rows, METER), record(rows, PYTEST)])
    assert [entry["word"] for entry in orc().judge(text, ID)] == ["child", "meter", "no_child"]
