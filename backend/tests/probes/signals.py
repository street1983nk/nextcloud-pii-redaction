"""Test-only probe for AR-02-03 (quick 261129-ocx): may a child in a jail signal a process outside it?

    python -I signals.py <out.json> <label>=<pid>:<signal> ...

Standard library only, no import of the package: the probe stands for a parser
that was taken over. It sends each signal to its pid, in the order given, and
writes only words:

    self     kill(own pid, 0): "ok" or the errno name (positive control: the call works here)
    targets  label -> "ok" | errno name ("EPERM", "ESRCH", ...)

Only signal 0 (asks, delivers nothing) and 15 are taken, and 15 never for pid
1: the server is PID 1 in the container. The test sends 15 only to a decoy it
started itself (tests/test_container_ar_risks.py, signal_args). The answer is
written as <out.json>.tmp and renamed. Exit 2 on wrong arguments (and on
Windows, where os.kill ends a process for any number), otherwise 0.
"""

import errno
import json
import os
import sys

SIGNALS = frozenset({0, 15})


def parse(argv: list[str]) -> tuple[str, list[tuple[str, int, int]]] | None:
    """The answer path and (label, pid, signal) per target, or None for anything else."""
    if len(argv) < 2 or not argv[0].startswith("/"):
        return None
    targets: list[tuple[str, int, int]] = []
    for item in argv[1:]:
        label, equal, rest = item.partition("=")
        pid_text, colon, signal_text = rest.partition(":")
        if not (label and equal and colon) or label in {target[0] for target in targets}:
            return None
        if not (pid_text.isdigit() and pid_text.isascii() and signal_text.isdigit() and signal_text.isascii()):
            return None
        pid, number = int(pid_text), int(signal_text)
        if pid <= 0 or number not in SIGNALS or (number != 0 and pid == 1):
            return None
        targets.append((label, pid, number))
    return argv[0], targets


def _word(pid: int, number: int) -> str:
    try:
        os.kill(pid, number)
    except OSError as exc:
        return errno.errorcode.get(exc.errno or 0, f"errno {exc.errno}")
    return "ok"


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or sys.platform == "win32":
        return 2
    out, targets = parsed
    answer = {"self": _word(os.getpid(), 0), "targets": {label: _word(pid, number) for label, pid, number in targets}}
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
