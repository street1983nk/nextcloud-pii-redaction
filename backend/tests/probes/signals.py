"""Test-only probe for AR-02-03 and L-02-03 (quick 261129-ocx, plan 02-27): what does a jailed child reach outside?

    python -I signals.py <out.json> <label>=<pid>:<signal> ...

Standard library only, no import of the package: the probe stands for a parser
that was taken over. It walks every way to a foreign process this app found and
writes only words and numbers:

    self             kill(own pid, 0): "ok" or the errno name (positive control: the call works here)
    own              the own ways: self_kill, group_zero, group_negative, everyone, self_tkill,
                     self_tgkill, pidfd_open, prlimit_self, prlimit_own_pid, fcntl_getown
    targets          label -> "ok" | errno name ("EPERM", "ESRCH", ...) for kill(pid, signal)
    targets_tkill    the same labels for tkill(pid as thread id, signal)
    targets_prlimit  the same labels for prlimit64(pid, RLIMIT_CPU, NULL, &old)
    targets_setown   the same labels for fcntl(own pipe, F_SETOWN, pid)
    pid, tid, pgid   the numbers of this process, so the window of the filter is measurable

Only signal 0 (asks, delivers nothing) and 15 are taken, and 15 never for pid
1: the server is PID 1 in the container. The test sends 15 only to a decoy it
started itself (tests/test_container_ar_risks.py, signal_args); the scope-off
measurements of tests/test_container_signals.py ask with 0 even there, so their
positive control cannot end the decoy halfway through the probe.

What the two ways without a signal call do and what they deliberately do not
do: targets_prlimit never changes a limit, new_limit is NULL, so the call only
reads the limits of its target; the way is measured, no foreign limit is
touched. targets_setown sets the owner of a pipe the probe made itself and
never sets O_ASYNC and never F_SETSIG, and it causes no input or output on that
pipe afterwards, so no SIGIO is ever delivered to any target; what is measured
is the errno of F_SETOWN alone. tkill, tgkill and pidfd_open have no wrapper
here, they go through syscall(2) with the number of this architecture; where an
architecture has no number the word is "no-number".

The answer is written as <out.json>.tmp and renamed. Exit 2 on wrong arguments
(and on Windows, where os.kill ends a process for any number), otherwise 0.
"""

import ctypes
import errno
import json
import os
import platform
import sys
import threading

SIGNALS = frozenset({0, 15})
# The calls without a wrapper in this standard library, by uname machine
# (asm/unistd_64.h for x86_64, the generic table for aarch64).
SYSCALL_NUMBERS = {
    "x86_64": {"tkill": 200, "tgkill": 234, "pidfd_open": 434},
    "aarch64": {"tkill": 130, "tgkill": 131, "pidfd_open": 434},
}
NO_NUMBER = "no-number"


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


def _name(number: int | None) -> str:
    return errno.errorcode.get(number or 0, f"errno_{number}")


def _word(pid: int, number: int) -> str:
    try:
        os.kill(pid, number)
    except OSError as exc:
        return _name(exc.errno)
    return "ok"


def _libc() -> ctypes.CDLL | None:
    try:
        return ctypes.CDLL(None, use_errno=True)
    except (OSError, TypeError):
        return None


def _syscall(name: str, *args: int) -> str:
    """ok, the errno name, or NO_NUMBER where this architecture has no number for the call."""
    numbers = SYSCALL_NUMBERS.get(platform.machine(), {})
    libc = _libc()
    if libc is None or name not in numbers:
        return NO_NUMBER
    libc.syscall.restype = ctypes.c_long
    ctypes.set_errno(0)
    code = libc.syscall(ctypes.c_long(numbers[name]), *(ctypes.c_long(value) for value in args))
    if code < 0:
        return _name(ctypes.get_errno())
    # pidfd_open answers with a descriptor, not with 0.
    if code > 0:
        os.close(code)
    return "ok"


def _prlimit_word(pid: int) -> str:
    """prlimit64(pid, RLIMIT_CPU, NULL, &old): reading only, no limit of any process is changed."""
    if sys.platform == "win32":
        return NO_NUMBER
    import resource

    try:
        resource.prlimit(pid, resource.RLIMIT_CPU)
    except OSError as exc:
        return _name(exc.errno)
    return "ok"


def _setown_word(read_fd: int, pid: int) -> str:
    """fcntl(pipe, F_SETOWN, pid): no O_ASYNC, no F_SETSIG, no traffic after it, so no SIGIO."""
    if sys.platform == "win32":
        return NO_NUMBER
    import fcntl

    try:
        fcntl.fcntl(read_fd, fcntl.F_SETOWN, pid)
    except OSError as exc:
        return _name(exc.errno)
    return "ok"


def _getown_word(read_fd: int) -> str:
    """fcntl(pipe, F_GETOWN): the own side of the owner rule, it must stay possible."""
    if sys.platform == "win32":
        return NO_NUMBER
    import fcntl

    try:
        fcntl.fcntl(read_fd, fcntl.F_GETOWN)
    except OSError as exc:
        return _name(exc.errno)
    return "ok"


def own_words(pid: int, tid: int, pgid: int, read_fd: int) -> dict[str, str]:
    """Every way of this process to itself and to its own group, in words.

    prlimit_self asks the own limits with pid 0, prlimit_own_pid asks the very
    same limits with the own pid: a filter that refuses every pid but 0 answers
    ok to the first and EPERM to the second, which is how that is measured.
    group_zero is kill(0, 0) to the own group, group_negative kill(-pgid, 0),
    everyone kill(-1, 0): the two collective calls and the one that the upper
    edge of a signal window refuses, because the kernel sign extends the
    register. Signal 0 only, nothing is delivered anywhere.
    """
    return {
        "self_kill": _word(pid, 0),
        "group_zero": _word(0, 0),
        "group_negative": _word(-pgid, 0),
        "everyone": _word(-1, 0),
        "self_tkill": _syscall("tkill", tid, 0),
        "self_tgkill": _syscall("tgkill", pid, tid, 0),
        "pidfd_open": _syscall("pidfd_open", pid, 0),
        "prlimit_self": _prlimit_word(0),
        "prlimit_own_pid": _prlimit_word(pid),
        "fcntl_getown": _getown_word(read_fd),
    }


def main(argv: list[str]) -> int:
    parsed = parse(argv)
    if parsed is None or sys.platform == "win32":
        return 2
    out, targets = parsed
    pid, tid, pgid = os.getpid(), threading.get_native_id(), os.getpgrp()
    read_fd, write_fd = os.pipe()
    try:
        answer = {
            "self": _word(pid, 0),
            "own": own_words(pid, tid, pgid, read_fd),
            "targets": {label: _word(target, number) for label, target, number in targets},
            "targets_tkill": {label: _syscall("tkill", target, number) for label, target, number in targets},
            "targets_prlimit": {label: _prlimit_word(target) for label, target, _ in targets},
            "targets_setown": {label: _setown_word(read_fd, target) for label, target, _ in targets},
            "pid": pid,
            "tid": tid,
            "pgid": pgid,
        }
    finally:
        os.close(read_fd)
        os.close(write_fd)
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle)
    os.replace(temporary, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
