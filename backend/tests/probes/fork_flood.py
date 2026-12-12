"""Test-only probe for AR-02-01 (quick 261129-ocx): a bounded fork flood inside the jail.

    python -I fork_flood.py <limit> <hold_s> <out.json> [setsid|churn]

Standard library only. The probe first writes its pid and process group, then
forks <limit> children, never more than HARD_LIMIT, and writes the result:

    pid, pgid  of the probe (pgid equals pid in a child of run_child, its own session)
    forked     children started; less than <limit> only when fork() failed
    error      errno name of the failed fork(), or null
    children   their pids
    setsid     whether each child tried to leave the group with setsid() first
    setsid_errno, setpgid_errno
               with setsid only, else null: what setsid() and setpgid(0, 0) gave
               in a check child forked before the flood, "ok" or the errno name
               (the jail refuses both with EPERM since quick 261129-rgg)
    churn      whether the fork and exit chain ran instead of the flood
    rounds     with churn only: the fork rounds it finished
    done       false in the first answer, true in the last

Each child sleeps <hold_s> seconds (at most HOLD_LIMIT_S) and ends, the probe
too: nothing of it outlives the hold even if no group kill came. With setsid
each child tries setsid() first: where it works the child leads a session of
its own, which a kill of the probe's group does not reach; where it is refused
the child sleeps on in the group, so the group kill is what ends it. The test
measures whether any survives and ends them itself.

churn is the counter measurement of the group watcher (plan 02-26, L-02-01):
every forked child ends at once, the probe collects it and forks the next, so
the group never holds more than the probe and one child and the watcher of
sandbox/groupwatch.py has nothing to see. It keeps going in rounds of <limit>
forks until <hold_s> is over or CHURN_ROUNDS rounds are done, and writes its
count after every round, so the numbers are there even when the wall clock or
RLIMIT_CPU ends the probe mid round. That is the limit of the watcher, written
down and measured instead of explained away.
Every answer is written as <out.json>.tmp and renamed. Exit 2 on wrong
arguments or off Linux, otherwise 0.
"""

import contextlib
import errno
import json
import os
import sys
import time

HARD_LIMIT = 2000
HOLD_LIMIT_S = 600.0
SETSID = "setsid"
CHURN = "churn"
MODES = (SETSID, CHURN)
# Bounded like everything else here; with a hold of seconds the time ends it first.
CHURN_ROUNDS = 2000


def parse(argv: list[str]) -> tuple[int, float, str, bool, bool] | None:
    """limit, hold, answer path and the two mode flags (setsid, churn), or None for anything else."""
    if len(argv) not in {3, 4} or (len(argv) == 4 and argv[3] not in MODES):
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
    mode = argv[3] if len(argv) == 4 else ""
    return limit, hold, out, mode == SETSID, mode == CHURN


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
            # Refused: the child stays in the group and sleeps like a plain one.
            with contextlib.suppress(OSError):
                os.setsid()
        time.sleep(hold)
    finally:
        os._exit(0)


def _check(call: str) -> str:
    """What the call gives in a forked child that is no group leader: "ok" or the errno name."""
    if sys.platform == "win32":
        return "unsupported"
    pid = os.fork()
    if pid == 0:
        code = 0
        try:
            if call == SETSID:
                os.setsid()
            else:
                os.setpgid(0, 0)
        except OSError as exc:
            code = exc.errno or 255
        os._exit(code)
    _, status = os.waitpid(pid, 0)
    code = os.waitstatus_to_exitcode(status)
    return "ok" if code == 0 else errno.errorcode.get(code, f"errno {code}")


def _churn(limit: int, hold: float, out: str, answer: dict[str, object]) -> None:
    """Fork children that end at once and collect each one, so the group stays small."""
    if sys.platform == "win32":
        return
    deadline = time.monotonic() + hold
    forked = 0
    rounds = 0
    error = None
    while time.monotonic() < deadline and rounds < CHURN_ROUNDS and error is None:
        for _ in range(limit):
            try:
                pid = os.fork()
            except OSError as exc:
                error = errno.errorcode.get(exc.errno or 0, f"errno {exc.errno}")
                break
            if pid == 0:
                os._exit(0)
            forked += 1
            # Collected at once: a zombie would stay in the group and count.
            with contextlib.suppress(ChildProcessError):
                os.waitpid(pid, 0)
        rounds += 1
        # After every round, so the numbers survive a kill mid round.
        _write(out, {**answer, "forked": forked, "rounds": rounds, "error": error, "done": False})
    _write(out, {**answer, "forked": forked, "rounds": rounds, "error": error, "done": True})


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or sys.platform == "win32" or not sys.platform.startswith("linux"):
        return 2
    limit, hold, out, setsid, churn = parsed
    answer: dict[str, object] = {
        "pid": os.getpid(),
        "pgid": os.getpgrp(),
        "forked": 0,
        "error": None,
        "children": [],
        "setsid": setsid,
        "setsid_errno": None,
        "setpgid_errno": None,
        "churn": churn,
        "rounds": 0,
        "done": False,
    }
    _write(out, answer)
    if churn:
        _churn(limit, hold, out, answer)
        return 0
    if setsid:
        answer = {**answer, "setsid_errno": _check(SETSID), "setpgid_errno": _check("setpgid")}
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
