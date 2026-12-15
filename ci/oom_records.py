"""The OOM records of the runner kernel for the memory capped container sbx-mem (plan 02-41).

usage: sudo dmesg -T | python3 -I oom_records.py <container id>

Owner 15.12.2026, "Eine Flut + Kernel-Tabelle": the flood test runs one flood
per run, and that the kernel takes the child is held by the kernel's own
records instead of by repeats. For every memcg OOM record of sbx-mem (its
oom-kill line names the container id in oom_memcg: docker-<id>.scope under the
systemd driver of the runner, /docker/<id> under cgroupfs) the script reads the task
table the kernel prints and the "Killed process" line that follows, and says:

    OOM-RECORD victim=<pid> name=<comm> adj=<oom_score_adj> child_alive=<yes|no> meter_alive=<yes|no>
        word=<child|meter|no_child|other>
    OOM-RECORDS sbx_mem=<n> child=<n> meter=<n> no_child=<n> other=<n>

word=child: the victim carried oom_score_adj 1000. word=no_child: the victim
did not, and no task with 1000 that was still alive stood in the table; a task
with 1000 whose pid an earlier "Killed process" line already named is dying,
not alive (run 49474961060: pytest was taken in the same second as the fifth
child, in the gap between the death of a child and the next allocation of
pytest). word=other: the victim did not carry 1000 although a living child
with 1000 stood in the table; the kernel then passed over the child, which is
the finding this script exists for.

Owner 15.12.2026, "Variante B: Messprozess 999": the flood is started by a
meter at oom_score_adj 999, so the ladder of victims is child (1000) > meter
(999) > everything else. word=meter: the victim carried 999 and no living task
with 1000 stood in the table, the named end of a meter killed in the gap after
the child. A victim lower on the ladder than a living task with 1000 or 999 is
other: a meter taken while a child lived, or a task without either value taken
while a child or a meter lived.

Exit 0 when at least one record names the child and none is other, 1
otherwise, 2 for a wrong argument list. Standard library only: it runs with
the python3 of the runner.
"""

import re
import sys

CHILD_ADJ = 1000
METER_ADJ = 999
LADDER = (CHILD_ADJ, METER_ADJ)
RECORD_START = "invoked oom-killer"
# "[  92562] 10001 92562   234051   224658  1863680        0          1000 python3.13": the last
# number before the name is oom_score_adj, however many columns a kernel prints before it.
TASK_ROW = re.compile(r"\] \[ *(?P<pid>\d+)\](?: +\d+)+ +(?P<adj>-?\d+) +(?P<name>\S+)\s*$")
KILLED = re.compile(r"Killed process (?P<pid>\d+) \((?P<name>[^)]*)\).*oom_score_adj:(?P<adj>-?\d+)")
ID = re.compile(r"[0-9a-f]{12,64}")


def judge(text: str, container_id: str) -> list[dict[str, object]]:
    """One entry per OOM record of the container, in the order of the log."""
    marker = container_id
    records: list[dict[str, object]] = []
    table: dict[int, int] = {}
    in_container = False
    killed: set[int] = set()
    for line in text.splitlines():
        if RECORD_START in line:
            table = {}
            in_container = False
            continue
        row = TASK_ROW.search(line)
        if row:
            table[int(row["pid"])] = int(row["adj"])
            continue
        if "oom-kill:" in line:
            in_container = marker in line
            continue
        victim = KILLED.search(line)
        if victim is None:
            continue
        pid, adj = int(victim["pid"]), int(victim["adj"])
        if in_container:
            living = {value for task, value in table.items() if value in LADDER and task not in killed and task != pid}
            if adj == CHILD_ADJ:
                word = "child"
            elif any(value > adj for value in living):
                word = "other"
            elif adj == METER_ADJ:
                word = "meter"
            else:
                word = "no_child"
            records.append(
                {
                    "victim": pid,
                    "name": victim["name"],
                    "adj": adj,
                    "child_alive": CHILD_ADJ in living,
                    "meter_alive": METER_ADJ in living,
                    "word": word,
                }
            )
        killed.add(pid)
        in_container = False
    return records


def verdict(records: list[dict[str, object]]) -> int:
    """0 when the child was taken at least once and the kernel never passed over a living child."""
    words = [record["word"] for record in records]
    return 0 if "child" in words and "other" not in words else 1


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not ID.fullmatch(argv[0]):
        return 2
    records = judge(sys.stdin.read(), argv[0])
    for record in records:
        child_alive = "yes" if record["child_alive"] else "no"
        meter_alive = "yes" if record["meter_alive"] else "no"
        print(
            f"OOM-RECORD victim={record['victim']} name={record['name']} adj={record['adj']} "
            f"child_alive={child_alive} meter_alive={meter_alive} word={record['word']}"
        )
    words = ("child", "meter", "no_child", "other")
    counts = {word: sum(record["word"] == word for record in records) for word in words}
    print(
        f"OOM-RECORDS sbx_mem={len(records)} child={counts['child']} meter={counts['meter']} "
        f"no_child={counts['no_child']} other={counts['other']}"
    )
    return verdict(records)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
