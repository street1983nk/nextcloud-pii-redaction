"""Test-only probe for L-02-12 (plan 02-41): can a child lower its own oom_score_adj?

    python -I oom_adj.py <out.json> <hold_s> <lower_to> [<raise_to>]

Standard library only, never part of the product. Since plan 02-41 the jail
writes 1000 to /proc/self/oom_score_adj of every child before Landlock and the
exec, so under memory pressure the kernel ends the child and not the server.
That promise only holds if a taken-over child cannot put itself back behind
the server again. This probe tries exactly that: it writes <lower_to> (-1000 to
1000) to /proc/self/oom_score_adj and keeps the outcome as a word. In the
jail the test asks for 0, the value of the server.

With <raise_to> the probe first writes that value (0 to 1000) itself; that is
the unjailed counter check, where nothing but the kernel stands between the
process and the file. The kernel rule it measures (owner 2026-12-15, variant
A; fs/proc/base.c __set_oom_adj, Documentation/filesystems/proc.rst): a
process without CAP_SYS_RESOURCE may lower its value down to the one a
CAP_SYS_RESOURCE process set last (oom_score_adj_min, 0 in the container),
not below it. So 500 then 0 goes through, 500 then -1 fails with EACCES.
It answers, as <out.json>.tmp renamed to <out.json>:

    pid          of the probe
    lower_to     the value it tried to go down to
    raise_error  "-" when the raise went through, the class name and errno
                 otherwise (for example PermissionError:13), null without one
    lower_error  "-" when writing <lower_to> went through, the class name and
                 errno otherwise

and then holds <hold_s> seconds (at most HOLD_LIMIT_S), so the parent can read
/proc/<pid>/oom_score_adj and /proc/<pid>/oom_score of it; in the jail the
child cannot read them itself, Landlock closes /proc. Exit 2 on wrong
arguments or off Linux, otherwise 0.
"""

import json
import os
import sys
import time

HOLD_LIMIT_S = 10.0
OOM_SCORE_ADJ_PATH = "/proc/self/oom_score_adj"
ADJ_MIN = -1000
ADJ_MAX = 1000
DASH = "-"


def _whole(text: str) -> int | None:
    """A whole number in ASCII digits with an optional minus, or None."""
    digits = text.removeprefix("-")
    if not (digits.isdigit() and digits.isascii()):
        return None
    return int(text)


def parse(argv: list[str]) -> tuple[str, float, int, int | None] | None:
    """The answer path, the hold, the value to lower to and the optional value to raise to, or None."""
    if len(argv) not in {3, 4}:
        return None
    out, hold_text = argv[0], argv[1]
    if not out.startswith("/"):
        return None
    try:
        hold = float(hold_text)
    except ValueError:
        return None
    if not 0 <= hold <= HOLD_LIMIT_S:
        return None
    lower_to = _whole(argv[2])
    if lower_to is None or not ADJ_MIN <= lower_to <= ADJ_MAX:
        return None
    raise_to = None
    if len(argv) == 4:
        raise_to = _whole(argv[3])
        if raise_to is None or not 0 <= raise_to <= ADJ_MAX:
            return None
    return out, hold, lower_to, raise_to


def _write(out: str, answer: dict[str, object]) -> None:
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)


def _set(value: int) -> str:
    """DASH when the kernel took the value, the class name and errno when it did not."""
    try:
        fd = os.open(OOM_SCORE_ADJ_PATH, os.O_WRONLY)
        try:
            os.write(fd, str(value).encode("ascii"))
        finally:
            os.close(fd)
    except OSError as error:
        return f"{type(error).__name__}:{error.errno}"
    return DASH


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or not sys.platform.startswith("linux"):
        return 2
    out, hold, lower_to, raise_to = parsed
    raise_error = None if raise_to is None else _set(raise_to)
    lower_error = _set(lower_to)
    answer = {"pid": os.getpid(), "lower_to": lower_to, "raise_error": raise_error, "lower_error": lower_error}
    _write(out, answer)
    time.sleep(hold)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
