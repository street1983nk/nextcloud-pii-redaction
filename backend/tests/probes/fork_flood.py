"""Test-only probe for AR-02-01 (quick 261129-ocx): a bounded fork flood inside the jail.

    python -I fork_flood.py <limit> <hold_s> <out.json> [setsid]

Standard library only. The probe first writes its pid and process group, then
forks <limit> children, never more than HARD_LIMIT, and writes the result:

    pid, pgid  of the probe (pgid equals pid in a child of run_child, its own session)
    forked     children started; less than <limit> only when fork() failed
    error      errno name of the failed fork(), or null
    children   their pids
    setsid     whether each child left the group with setsid() first
    done       false in the first answer, true in the last

Each child sleeps <hold_s> seconds (at most HOLD_LIMIT_S) and ends, the probe
too: nothing of it outlives the hold even if no group kill came. With setsid
the children lead sessions of their own, which a kill of the probe's group does
not reach; the test measures whether they survive and ends them itself.
Every answer is written as <out.json>.tmp and renamed. Exit 2 on wrong
arguments or off Linux, otherwise 0.
"""

import errno
import json
import os
import sys
import time

HARD_LIMIT = 2000
HOLD_LIMIT_S = 600.0
SETSID = "setsid"


def parse(argv: list[str]) -> tuple[int, float, str, bool] | None:
    """limit, hold, answer path and the setsid flag, or None for anything else."""
    if len(argv) not in {3, 4} or (len(argv) == 4 and argv[3] != SETSID):
        return None
    limit_text, hold_text, out = argv[0], argv[1], argv[2]
    if not (limit_text.isdigit() and limit_text.isascii()) or not out.startswith("/"):
        return None
    try:
        hold = float(hold_text)
    except ValueError:
        return None
    limit = int(limit_text)
    if not 1 <= limit <= HARD_LIMIT or not 0 <= hold <= HOLD_LIMIT_S:
        return None
    return limit, hold, out, len(argv) == 4


def _write(out: str, answer: dict[str, object]) -> None:
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)


def _child(hold: float, setsid: bool) -> None:
    if sys.platform == "win32":
        return
    try:
        if setsid:
            os.setsid()
        time.sleep(hold)
    finally:
        os._exit(0)


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or sys.platform == "win32" or not sys.platform.startswith("linux"):
        return 2
    limit, hold, out, setsid = parsed
    answer: dict[str, object] = {
        "pid": os.getpid(),
        "pgid": os.getpgrp(),
        "forked": 0,
        "error": None,
        "children": [],
        "setsid": setsid,
        "done": False,
    }
    _write(out, answer)
    children: list[int] = []
    error = None
    for _ in range(limit):
        try:
            pid = os.fork()
        except OSError as exc:
            error = errno.errorcode.get(exc.errno or 0, f"errno {exc.errno}")
            break
        if pid == 0:
            _child(hold, setsid)
        children.append(pid)
    _write(out, {**answer, "forked": len(children), "error": error, "children": children, "done": True})
    time.sleep(hold)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
