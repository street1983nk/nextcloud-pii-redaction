"""A seccomp filter that takes the network away from a child (D-02-05, T-02-04).

The filter goes through libseccomp (ctypes, no hand written BPF): the library
resolves the system call numbers for amd64 and arm64 itself, and a foreign
architecture (x32, i386 on amd64) gets its default action for a bad
architecture, which kills the process.

Default action ALLOW; ERRNO(EACCES) for socket() in the IPv4, IPv6, packet and
netlink domains (compared masked, see L-02-19 below), for the addressed send
ways (sendto with a destination, sendmsg, sendmmsg) and for ten calls a parser never needs but an attacker would
(reading other processes, io_uring, BPF, kernel keys). AF_UNIX stays open,
LibreOffice talks to itself through a Unix socket. ERRNO(EPERM) for setsid()
and setpgid() in every filter, so no child leaves the process group that the
group kill of run_child ends (AR-02-01, quick 261129-rgg).

A profile may also refuse connect() itself with EACCES, for every address
family (deny_connect). LibreOffice gets this (owner decision 17.11., secure-phase
finding SOCKET-CONNECT): without it soffice could reach any Unix socket it can
see, the HaRP socket of the server included. soffice still converts, because it
binds its own single-instance pipe and only tries connect() to find an earlier
instance (sandbox run of 11fb9f9: no-landlock,seccomp,deny-connect converts on
amd64 and arm64). render, precheck and sanitize followed (owner 17.11., sandbox
run of df2d2e5: their work runs with deny_connect on both architectures), detect
and ocr on 28.11. (owner; detect after sandbox run 46123496042 of 4fd4b05, ocr
before its first real run, see sandbox/profiles.py). No profile keeps connect().

available() is the probe: no Linux, no libseccomp or a context that cannot be
created means "unavailable", reported as False, never raised. Once the probe
said yes, every non-zero return of libseccomp raises OSError: a filter that
was meant to load and did not must stop the child (fail closed).

Signals out of the jail (L-02-03, AR-02-03, threats T-02-05, T-02-63 to
T-02-66). seccomp sees the argument registers, not the group a target belongs
to, so "only my own group" cannot be said in a filter. What can be said is a
number window, because the jail builds its filter in its own process shortly
before the execv and knows its own process group there: run_child starts the
jail with start_new_session, so the jail leads its group and its pgid equals
its pid. The window from the own pgid up to the pid ceiling stays allowed,
everything below and above it answers EPERM. Below it lies what existed before
the jail, the server (PID 1) and frpc included; above it lie the negative pid
values, because the kernel sees the sign extended register as a very large
number, so kill(-1) to everyone and kill(-N) to a foreign group are refused by
the upper edge. Thread ids live in the same number space as pids, so the same
window carries tkill and tgkill (SIGNAL_SYSCALLS). pidfd_send_signal cannot be
decided this way, its first argument is a file descriptor; it is refused
altogether, together with pidfd_open and pidfd_getfd (DENIED_PIDFD_SYSCALLS).
Two ways to end a foreign process need no signal call at all and carry the same
window: prlimit64 sets the limits of another process of the same uid, which
then ends at SIGXCPU or SIGKILL (LIMIT_SYSCALLS; there every pid but 0 is
refused, because libseccomp takes each argument of a rule only once and the
exception for the own limits has to be the one value 0), and fcntl with
F_SETOWN or F_SETOWN_EX points the SIGIO
delivery of an own descriptor at a foreign process, whose default action is the
end of the process (OWNER_SYSCALLS).

Landlock from ABI 6 on is the promise, this filter is the backstop for kernels
below it: with ABI 8 the signal scope of Landlock already answers every real
signal call with EPERM (36 of 36 measurements, run 46288391893). What the
filter does not reach is named here, not explained away:

RESIDUAL: pid wrap - after a pid wrap a foreign pid can lie inside the window.
RESIDUAL: descendant below pgid - a descendant whose pid is below the own pgid
loses its own signals; that is fail closed, the wanted direction.
RESIDUAL: kill(0) refused - the collective call to the own group is refused as
well, its register holds 0 and 0 lies below every pgid.
RESIDUAL: no exhaustive enumeration - refused is what was read and measured
(signal calls, pidfd, prlimit64, fcntl owner); further ways a kernel may offer
to end a process are not enumerated, and the reference list test of
test_seccomp.py is a drift guard, not a proof of completeness.

A socket and an addressed datagram out of the jail (L-02-19, AR-02-19, threats
T-02-67 to T-02-69). A finding of the shipped filter, older than the gap round
that found it (it stands since plan 02-04): socket() was refused per family
with an equality on the whole 64 bit register, while the kernel reads the
family as int, so a raw syscall with upper bits set (2 | (1 << 32)) missed the
rule and still got an IPv4 socket; and sendto, sendmsg and sendmmsg were on no
list, while a UDP socket needs no connect(), an address in the call is enough,
and Landlock covers TCP only. The network proof runs with --network none, where
neither showed; in operation the container has a network. Both measured before
this fix in the container (run 49590870030 of fe88d9b). Now the family is
compared masked (the low 32 bits, ARG_MASK_32), sendto is refused whenever its
destination argument is not 0, and sendmsg and sendmmsg are refused without a
condition (SEND_SYSCALLS), all with EACCES. amd64 and arm64 have no send system
call of their own: glibc maps send() to sendto with destination 0, which stays
allowed, because without a destination a datagram reaches only a peer the
socket is connected to, and connect() is refused in every profile.

RESIDUAL: write on an inherited socket - write() and sendto without a
destination on a socket descriptor a child inherited would still send; no
filter can refuse write, children write files. No child inherits a socket
today: run_child hands over stdin and stdout as DEVNULL and stderr as DEVNULL
or PIPE, and subprocess closes every other descriptor.
RESIDUAL: AF_UNIX sendmsg denied - the lock costs children sendmsg on AF_UNIX
as well, so no child can pass descriptors; measured in l_02_19_unix_send_before
and l_02_19_unix_send_after.
"""

import ctypes
import errno
import os
import sys
from pathlib import Path
from typing import Any, Final

SCMP_ACT_ALLOW: Final = 0x7FFF0000
_SCMP_ACT_ERRNO: Final = 0x00050000
# The operators of enum scmp_compare in seccomp.h, in the order of that
# enumeration: NE 1, LT 2, LE 3, EQ 4, GE 5, GT 6, MASKED_EQ 7. The equality
# operator 4 carries the order, and the real filter tests of test_seccomp.py
# are the proof: a wrong number would let a call through instead of refusing it.
# No rule compares with the equality operator any more (L-02-19): it looks at
# the whole 64 bit register, where the kernel reads many arguments as int.
SCMP_CMP_NE: Final = 1
SCMP_CMP_LT: Final = 2
SCMP_CMP_EQ: Final = 4
SCMP_CMP_GT: Final = 6
SCMP_CMP_MASKED_EQ: Final = 7
# What seccomp_syscall_resolve_name answers for a name it does not know.
_NR_SCMP_ERROR: Final = -1

AF_INET: Final = 2
AF_INET6: Final = 10
AF_NETLINK: Final = 16
AF_PACKET: Final = 17

# socket() is refused for these domains; AF_UNIX (1) is deliberately absent.
DENIED_DOMAINS: Final[tuple[int, ...]] = (AF_INET, AF_INET6, AF_PACKET, AF_NETLINK)
# The mask of every comparison on an argument the kernel reads as a 32 bit
# number: datum_a of a masked comparison is the mask, datum_b the value.
ARG_MASK_32: Final = 0xFFFFFFFF

# Refused with EACCES without any argument condition: the destination of
# sendmsg and sendmmsg stands in struct msghdr behind a pointer and cannot be
# read in a filter, so the call itself is refused (L-02-19).
SEND_SYSCALLS: Final[tuple[str, ...]] = ("sendmsg", "sendmmsg")
# Refused with EACCES when argument 4, the destination, is not 0. Only the
# addressed form can name a target; without one sendto is send on a connected
# socket, and connecting is refused in every profile.
ADDRESSED_SEND: Final = "sendto"
ADDRESS_ARG: Final = 4

# Refused without any argument condition.
DENIED_SYSCALLS: Final[tuple[str, ...]] = (
    "ptrace",
    "process_vm_readv",
    "process_vm_writev",
    "io_uring_setup",
    "bpf",
    "perf_event_open",
    "userfaultfd",
    "keyctl",
    "add_key",
    "request_key",
)

# Refused with EPERM without any argument condition, in every filter: the two
# calls that take a process out of the process group of its job. A child that
# called setsid() outlived the group kill of run_child (AR-02-01, run
# 46288391893: escaped=3 of 3 in detect and soffice, amd64 and arm64; quick
# 261129-rgg). The group itself is made before the filter exists: run_child
# starts the jail with start_new_session, so setsid() runs in the forked child
# before the jail program is executed; the jail has no session call of its own.
# Both names are system calls on amd64 and arm64. setpgrp is none on either
# (glibc maps it to setpgid(0, 0)), getpgrp only reads.
DENIED_GROUP_SYSCALLS: Final[tuple[str, ...]] = ("setsid", "setpgid")

# Refused with EPERM outside the number window: every call whose first argument
# is a pid, a tid or a tgid. tkill belongs here because it takes the thread id
# of any process and would walk around a window that only knows kill; the name
# appears nowhere else in this app. A pid register with upper bits set needs no
# mask: the kernel would read the low int, the filter sees a number above the
# ceiling and refuses it already.
SIGNAL_SYSCALLS: Final[tuple[str, ...]] = ("kill", "tkill", "tgkill", "rt_sigqueueinfo", "rt_tgsigqueueinfo")

# Refused with EPERM without any argument condition: the first argument of
# pidfd_send_signal is a file descriptor, so no filter sees the target, and no
# parser of this app opens a pidfd of its own.
DENIED_PIDFD_SYSCALLS: Final[tuple[str, ...]] = ("pidfd_send_signal", "pidfd_open", "pidfd_getfd")

# Refused with EPERM for every pid but 0: prlimit64 sets the limits of another
# process of the same uid, and a low RLIMIT_CPU ends it with SIGXCPU or
# SIGKILL, which Landlock does not cover even at ABI 8. pid 0 stays allowed,
# because setrlimit and getrlimit of the own process run through prlimit64 with
# pid 0; see the rule in _add_signal_window for why the exception is that one
# value and not the whole window.
LIMIT_SYSCALLS: Final[tuple[str, ...]] = ("prlimit64",)

# Refused with EPERM for two commands: fcntl(fd, F_SETOWN, pid) and F_SETOWN_EX
# point the SIGIO delivery of an own descriptor at a foreign process, whose
# default action is the end of the process. The target of F_SETOWN_EX is a
# pointer to a struct and not readable in a filter, so the command itself is
# refused and not its target.
OWNER_SYSCALLS: Final[tuple[str, ...]] = ("fcntl",)
# fcntl64 is a system call of 32 bit architectures only; for amd64 and arm64
# libseccomp answers its name with a negative pseudo number. It is the one name
# that may be missing, resolved through _resolve_optional; every other name of
# every list stays fail closed through _resolve.
OPTIONAL_SYSCALLS: Final[tuple[str, ...]] = ("fcntl64",)
F_SETOWN: Final = 8
F_SETOWN_EX: Final = 15
# The kernel reads the fcntl command as unsigned int while seccomp compares the
# whole 64 bit register: a raw syscall with upper bits set (8 | (1 << 32)) would
# miss an EQ rule and still run as F_SETOWN, so the comparison is masked.
CMD_MASK: Final = ARG_MASK_32

PID_CEILING_FILE: Final = "/proc/sys/kernel/pid_max"
# 2 ** 22, the highest value the kernel accepts for pid_max.
PID_CEILING_FALLBACK: Final = 4194304


class ScmpArgCmp(ctypes.Structure):
    """struct scmp_arg_cmp of seccomp.h."""

    _fields_ = (
        ("arg", ctypes.c_uint),
        ("op", ctypes.c_int),
        ("datum_a", ctypes.c_uint64),
        ("datum_b", ctypes.c_uint64),
    )


def errno_action(code: int) -> int:
    """SCMP_ACT_ERRNO(code): the call fails with this errno instead of running."""
    return _SCMP_ACT_ERRNO | (code & 0xFFFF)


def pid_ceiling(path: str = PID_CEILING_FILE) -> int:
    """The highest pid this kernel hands out, or PID_CEILING_FALLBACK; never raises.

    The pattern of resources/hardware.py: the path is injectable and unusable
    input never stops a child. An unreadable file, a garbled content or a value
    below 1 gives the fallback, and a larger value is capped by it, so the upper
    edge of the signal window never moves above what a pid can be.
    """
    try:
        raw = Path(path).read_text(encoding="ascii").strip()
    except (OSError, ValueError):
        return PID_CEILING_FALLBACK
    try:
        value = int(raw)
    except ValueError:
        return PID_CEILING_FALLBACK
    if value < 1:
        return PID_CEILING_FALLBACK
    return min(value, PID_CEILING_FALLBACK)


def _load() -> Any:
    """libseccomp with typed entry points, or None off Linux or without the library."""
    if not sys.platform.startswith("linux"):
        return None
    try:
        lib = ctypes.CDLL("libseccomp.so.2", use_errno=True)
    except OSError:
        return None
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_init.argtypes = (ctypes.c_uint32,)
    lib.seccomp_release.restype = None
    lib.seccomp_release.argtypes = (ctypes.c_void_p,)
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_syscall_resolve_name.argtypes = (ctypes.c_char_p,)
    lib.seccomp_rule_add_exact_array.restype = ctypes.c_int
    lib.seccomp_rule_add_exact_array.argtypes = (
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
        ctypes.POINTER(ScmpArgCmp),
    )
    lib.seccomp_load.restype = ctypes.c_int
    lib.seccomp_load.argtypes = (ctypes.c_void_p,)
    return lib


def available(lib: Any = None) -> bool:
    """Whether a filter can be built here; never raises."""
    if lib is None:
        lib = _load()
    if lib is None:
        return False
    try:
        context = lib.seccomp_init(SCMP_ACT_ALLOW)
    except OSError:
        return False
    if not context:
        return False
    lib.seccomp_release(context)
    return True


def _check(code: int) -> None:
    if code != 0:
        number = -code if code < 0 else errno.EINVAL
        raise OSError(number, os.strerror(number))


def _resolve(lib: Any, name: str) -> int:
    number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
    if number == _NR_SCMP_ERROR:
        raise OSError(errno.ENOSYS, f"system call {name} unknown to libseccomp")
    return number


def _resolve_optional(lib: Any, name: str) -> int | None:
    """The number of a name of OPTIONAL_SYSCALLS, or None where this architecture has none.

    libseccomp answers a name its architecture does not know with a negative
    pseudo number (__PNR_fcntl64 on amd64 and arm64), not with _NR_SCMP_ERROR
    alone, and handing such a number to seccomp_rule_add would let every child
    die with exit 71. Every negative answer therefore means "no rule here".
    """
    if name not in OPTIONAL_SYSCALLS:
        msg = f"{name} is no optional system call"
        raise ValueError(msg)
    number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
    return None if number < 0 else number


def _own_pgid() -> int:
    """The process group of this process, or 0 where there is none (Windows): 0 means no window."""
    if sys.platform == "win32":
        return 0
    return os.getpgrp()


def _add_signal_window(lib: Any, context: Any, stay: int, pgid: int, ceiling: int | None) -> None:
    """The rules of the signal window, the pidfd, limit and owner rules; nothing at all below pgid 1."""
    if pgid < 1:
        return
    top = pid_ceiling() if ceiling is None else ceiling
    for name in SIGNAL_SYSCALLS:
        number = _resolve(lib, name)
        below = (ScmpArgCmp * 1)(ScmpArgCmp(0, SCMP_CMP_LT, pgid, 0))
        above = (ScmpArgCmp * 1)(ScmpArgCmp(0, SCMP_CMP_GT, top, 0))
        _check(lib.seccomp_rule_add_exact_array(context, stay, number, 1, below))
        _check(lib.seccomp_rule_add_exact_array(context, stay, number, 1, above))
    for name in DENIED_PIDFD_SYSCALLS:
        _check(lib.seccomp_rule_add_exact_array(context, stay, _resolve(lib, name), 0, None))
    for name in LIMIT_SYSCALLS:
        # One condition, and every pid but 0 refused: libseccomp takes each
        # argument of a rule at most once, so "below the window and not 0" is
        # not one rule (two conditions on argument 0 answer EINVAL, measured
        # 13.12.2026 against libseccomp 2.5.4). Refusing every pid but 0 is the
        # stricter form of the same intent and the one this app can carry: no
        # child of it reads or sets the limits of another process, while
        # setrlimit and getrlimit of the own process run through prlimit64 with
        # pid 0 (as_cap.py of plan 02-28 does exactly that). The own pid is
        # refused with it, which is fail closed and measured, not assumed.
        foreign = (ScmpArgCmp * 1)(ScmpArgCmp(0, SCMP_CMP_NE, 0, 0))
        _check(lib.seccomp_rule_add_exact_array(context, stay, _resolve(lib, name), 1, foreign))
    for name in (*OWNER_SYSCALLS, *OPTIONAL_SYSCALLS):
        number = _resolve_optional(lib, name) if name in OPTIONAL_SYSCALLS else _resolve(lib, name)
        if number is None:
            continue
        for command in (F_SETOWN, F_SETOWN_EX):
            condition = (ScmpArgCmp * 1)(ScmpArgCmp(1, SCMP_CMP_MASKED_EQ, CMD_MASK, command))
            _check(lib.seccomp_rule_add_exact_array(context, stay, number, 1, condition))


def _add_send_rules(lib: Any, context: Any, refuse: int) -> None:
    """sendto with a destination, sendmsg and sendmmsg: EACCES, every name resolved fail closed."""
    addressed = (ScmpArgCmp * 1)(ScmpArgCmp(ADDRESS_ARG, SCMP_CMP_NE, 0, 0))
    _check(lib.seccomp_rule_add_exact_array(context, refuse, _resolve(lib, ADDRESSED_SEND), 1, addressed))
    for name in SEND_SYSCALLS:
        _check(lib.seccomp_rule_add_exact_array(context, refuse, _resolve(lib, name), 0, None))


def install_network_denylist(
    lib: Any = None, *, deny_connect: bool = False, pgid: int | None = None, ceiling: int | None = None
) -> None:
    """Load the filter into this process; it holds for every later exec. Raises on any failure.

    deny_connect adds connect() -> EACCES without any argument condition, so
    every address family (Unix, IPv4, IPv6, ...) is refused. setsid() and
    setpgid() are refused with EPERM always, whatever the profile.

    pgid and ceiling are the two edges of the signal window; None means the own
    process group (_own_pgid()) and pid_ceiling(). A pgid below 1 leaves the
    filter the one of before this window, without the signal, pidfd, limit and
    owner rules. In the product that cannot happen, the jail leads its own
    group, and the case is reachable only through an injected number.
    """
    if lib is None:
        lib = _load()
    if lib is None:
        raise OSError(errno.ENOSYS, "libseccomp not available")
    context = lib.seccomp_init(SCMP_ACT_ALLOW)
    if not context:
        raise OSError(errno.ENOMEM, "seccomp_init failed")
    try:
        refuse = errno_action(errno.EACCES)
        socket_nr = _resolve(lib, "socket")
        for domain in DENIED_DOMAINS:
            # Masked: the kernel reads the family as int (L-02-19).
            condition = (ScmpArgCmp * 1)(ScmpArgCmp(0, SCMP_CMP_MASKED_EQ, ARG_MASK_32, domain))
            _check(lib.seccomp_rule_add_exact_array(context, refuse, socket_nr, 1, condition))
        for name in DENIED_SYSCALLS:
            _check(lib.seccomp_rule_add_exact_array(context, refuse, _resolve(lib, name), 0, None))
        if deny_connect:
            _check(lib.seccomp_rule_add_exact_array(context, refuse, _resolve(lib, "connect"), 0, None))
        stay = errno_action(errno.EPERM)
        for name in DENIED_GROUP_SYSCALLS:
            _check(lib.seccomp_rule_add_exact_array(context, stay, _resolve(lib, name), 0, None))
        _add_signal_window(lib, context, stay, _own_pgid() if pgid is None else pgid, ceiling)
        _add_send_rules(lib, context, refuse)
        _check(lib.seccomp_load(context))
    finally:
        lib.seccomp_release(context)
