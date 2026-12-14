"""Test-only probe for L-02-12 (plan 02-28): a bounded memory flood inside the jail.

    python -I mem_flood.py <limit_mib> <step_mib> <out.json> <hold_s>

Standard library only, never part of the product. The probe writes its pid and
process group first, then takes <step_mib> mebibytes at a time until <limit_mib>
is reached, and writes after every step:

    pid, pgid  of the probe (pgid equals pid in a child of run_child, its own session)
    step_mib   the step it asks for
    limit_mib  what it was told to reach
    total_mib  what it holds now
    steps      how many steps went through
    error      MemoryError when the allocation was refused, else null
    done       false in every answer but the last

Why every page is touched: a fresh bytearray of 64 MiB is one calloc, and glibc
answers a request of that size with an mmap of zero pages the kernel has not
handed out yet. Without a write per page only the address space would grow,
VmRSS would stay where it was and the cgroup would never come near its limit,
so the flood would measure nothing. One byte per page (PAGE_BYTES) is enough:
the kernel hands out a whole page on the first write to it.

The two ends of a flood are told apart by the caller, not here. Under a small
RLIMIT_AS the allocation is refused and the probe answers error=MemoryError and
done=true with exit 0; over the cgroup limit the kernel ends a process of the
cgroup, and then the last answer on disk is simply the one before the kill. The
probe never raises out of the allocation: an exception would end the child with
a traceback and the two ends would look alike.

HARD_LIMIT caps the request at 8192 MiB and HOLD_LIMIT_S the hold at 120 s, so
a wrong number in a test cannot ask for an unbounded flood. After the last step
the probe holds <hold_s> seconds, so the parent can still read /proc of it.
Every answer is written as <out.json>.tmp and renamed. Exit 2 on wrong
arguments or off Linux, otherwise 0.
"""

import json
import os
import sys
import time

# The ceiling of one run, in MiB: a test may ask for less, never for more.
HARD_LIMIT = 8192
HOLD_LIMIT_S = 120.0
# One byte per page is enough to make the kernel hand the page out.
PAGE_BYTES = 4096
MIB = 1024 * 1024


def parse(argv: list[str]) -> tuple[int, int, str, float] | None:
    """limit in MiB, step in MiB, the answer path and the hold, or None for anything else."""
    if len(argv) != 4:
        return None
    limit_text, step_text, out, hold_text = argv
    if not (limit_text.isdigit() and limit_text.isascii()):
        return None
    if not (step_text.isdigit() and step_text.isascii()):
        return None
    if not out.startswith("/"):
        return None
    try:
        hold = float(hold_text)
    except ValueError:
        return None
    limit, step = int(limit_text), int(step_text)
    if not 1 <= limit <= HARD_LIMIT or not 1 <= step <= limit:
        return None
    if not 0 <= hold <= HOLD_LIMIT_S:
        return None
    return limit, step, out, hold


def _write(out: str, answer: dict[str, object]) -> None:
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)


def _touch(block: bytearray) -> None:
    """One write per page, so the kernel really hands the pages out."""
    for offset in range(0, len(block), PAGE_BYTES):
        block[offset] = 1


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or sys.platform == "win32" or not sys.platform.startswith("linux"):
        return 2
    limit, step, out, hold = parsed
    answer: dict[str, object] = {
        "pid": os.getpid(),
        "pgid": os.getpgrp(),
        "step_mib": step,
        "limit_mib": limit,
        "total_mib": 0,
        "steps": 0,
        "error": None,
        "done": False,
    }
    _write(out, answer)
    held: list[bytearray] = []
    total = 0
    steps = 0
    error = None
    while total < limit:
        want = min(step, limit - total)
        try:
            block = bytearray(want * MIB)
            _touch(block)
        except MemoryError:
            # Never raised on: the caller tells a refused allocation from a kill
            # by this word, and a traceback would make both look the same.
            error = "MemoryError"
            break
        held.append(block)
        total += want
        steps += 1
        _write(out, {**answer, "total_mib": total, "steps": steps, "error": None, "done": False})
    _write(out, {**answer, "total_mib": total, "steps": steps, "error": error, "done": True})
    time.sleep(hold)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
