"""The seccomp network block: probe, rule list, fail closed, and on Linux the real effect."""

import errno
import subprocess
import sys
from pathlib import Path

import pytest

from pii_redaction_backend.sandbox import seccomp
from pii_redaction_backend.sandbox.seccomp import (
    AF_INET,
    AF_INET6,
    AF_NETLINK,
    AF_PACKET,
    ARG_MASK_32,
    CMD_MASK,
    DENIED_PIDFD_SYSCALLS,
    DENIED_SYSCALLS,
    F_SETOWN,
    F_SETOWN_EX,
    LIMIT_SYSCALLS,
    OPTIONAL_SYSCALLS,
    OWNER_SYSCALLS,
    PID_CEILING_FALLBACK,
    SCMP_ACT_ALLOW,
    SCMP_CMP_EQ,
    SCMP_CMP_GT,
    SCMP_CMP_LT,
    SCMP_CMP_MASKED_EQ,
    SCMP_CMP_NE,
    SEND_SYSCALLS,
    SIGNAL_SYSCALLS,
    available,
    errno_action,
    install_network_denylist,
    pid_ceiling,
)

LINUX_ONLY = [pytest.mark.linux, pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")]
CONTEXT = 0xC0FFEE
# Spelled out here, not taken from the module: the two calls that leave the
# process group of the job (quick 261129-rgg). Both exist under these names on
# amd64 and arm64; setpgrp is no system call on either (glibc maps it to
# setpgid(0, 0)), so it cannot be a rule of its own.
GROUP_CALLS = ("setsid", "setpgid")

# The reference lists of L-02-03, spelled out here and never read from the
# module, so a change on one side shows up (test_the_reference_lists_...).
# Why each name is on its list:
#   kill, tkill, tgkill, rt_sigqueueinfo, rt_tgsigqueueinfo
#       every call whose first argument is a pid, a tid or a tgid. tkill takes
#       the thread id of any process, so a window that only knows kill would be
#       walked around through it; the thread ids live in the same number space.
#   pidfd_send_signal, pidfd_open, pidfd_getfd
#       their first argument is a file descriptor, which tells a filter nothing
#       about the target, so they are refused altogether.
#   prlimit64
#       sets the limits of another process of the same uid; a low RLIMIT_CPU
#       ends it with SIGXCPU or SIGKILL, without any signal call.
#   fcntl (and fcntl64 where an architecture has it)
#       F_SETOWN and F_SETOWN_EX point the SIGIO delivery of an own descriptor
#       at a foreign process, whose default action is the end of the process.
REFERENCE_SIGNALS = ("kill", "tkill", "tgkill", "rt_sigqueueinfo", "rt_tgsigqueueinfo")
REFERENCE_PIDFD = ("pidfd_send_signal", "pidfd_open", "pidfd_getfd")
REFERENCE_LIMITS = ("prlimit64",)
REFERENCE_OWNERS = ("fcntl",)
REFERENCE_OPTIONAL = ("fcntl64",)
WINDOW_CALLS = (*REFERENCE_SIGNALS, *REFERENCE_PIDFD, *REFERENCE_LIMITS, *REFERENCE_OWNERS, *REFERENCE_OPTIONAL)
# The ways to address a datagram without connect() (L-02-19, plan 02-40), spelled
# out here as well: sendto with a destination, sendmsg and sendmmsg.
REFERENCE_SENDS = ("sendmsg", "sendmmsg")
ADDRESSED = "sendto"
ALL_CALLS = ("socket", "connect", *DENIED_SYSCALLS, *GROUP_CALLS, *WINDOW_CALLS, ADDRESSED, *REFERENCE_SENDS)
NUMBERS = {name: index + 100 for index, name in enumerate(ALL_CALLS)}
# The two edges of the window in every rule check: numbers of this test.
WINDOW_PGID = 4242
WINDOW_CEILING = 99_999
# What libseccomp answers for a name the architecture does not have: a negative
# pseudo number (__PNR_fcntl64), not -1 (see seccomp._resolve_optional).
PSEUDO_NUMBER = -10101


class FakeSeccomp:
    """libseccomp stand-in that records every call."""

    def __init__(
        self,
        *,
        init: int = CONTEXT,
        fail_rule: int | None = None,
        load: int = 0,
        unknown: str = "",
        pseudo: str = "",
    ) -> None:
        self.init_result = init
        self.fail_rule = fail_rule
        self.load_result = load
        self.unknown = unknown
        self.pseudo = pseudo
        self.rules: list[tuple[int, int, int, list[tuple[int, int, int]]]] = []
        # The same rules with datum_b, which only a masked comparison uses.
        self.detail: list[tuple[int, int, int, list[tuple[int, int, int, int]]]] = []
        self.calls: list[str] = []

    def seccomp_init(self, action: int) -> int:
        self.calls.append(f"init:{action:#x}")
        return self.init_result

    def seccomp_release(self, context: int) -> None:
        self.calls.append(f"release:{context:#x}")

    def seccomp_syscall_resolve_name(self, name: bytes) -> int:
        text = name.decode()
        if text == self.unknown:
            return -1
        if text == self.pseudo:
            return PSEUDO_NUMBER
        return NUMBERS[text]

    def seccomp_rule_add_exact_array(self, context: int, action: int, number: int, count: int, conditions) -> int:
        assert context == CONTEXT
        compared = [(conditions[i].arg, conditions[i].op, conditions[i].datum_a) for i in range(count)]
        wide = [
            (conditions[i].arg, conditions[i].op, conditions[i].datum_a, conditions[i].datum_b) for i in range(count)
        ]
        self.rules.append((action, number, count, compared))
        self.detail.append((action, number, count, wide))
        if self.fail_rule is not None and len(self.rules) == self.fail_rule:
            return -errno.EFAULT
        return 0

    def seccomp_load(self, context: int) -> int:
        self.calls.append(f"load:{context:#x}")
        return self.load_result


def test_there_is_no_filter_off_linux_and_no_exception() -> None:
    if sys.platform.startswith("linux"):
        pytest.skip("this is the probe off Linux")
    assert available() is False


def test_a_context_that_cannot_be_created_means_unavailable() -> None:
    assert available(FakeSeccomp(init=0)) is False


def test_a_working_library_means_available_and_the_probe_releases() -> None:
    fake = FakeSeccomp()
    assert available(fake) is True
    assert fake.calls == [f"init:{SCMP_ACT_ALLOW:#x}", f"release:{CONTEXT:#x}"]


def test_the_denylist_refuses_four_socket_domains_and_ten_calls() -> None:
    fake = FakeSeccomp()
    install_network_denylist(fake)
    refuse = errno_action(errno.EACCES)
    socket_rules = [rule for rule in fake.detail if rule[1] == NUMBERS["socket"]]
    # Masked (L-02-19): the kernel reads the family as int, so the comparison
    # looks at the low 32 bits only; datum_a is the mask, datum_b the family.
    assert socket_rules == [
        (refuse, NUMBERS["socket"], 1, [(0, SCMP_CMP_MASKED_EQ, ARG_MASK_32, domain)])
        for domain in (AF_INET, AF_INET6, AF_PACKET, AF_NETLINK)
    ]
    group = {NUMBERS[name] for name in (*GROUP_CALLS, *WINDOW_CALLS, ADDRESSED, *REFERENCE_SENDS)}
    plain = [rule for rule in fake.rules if rule[1] != NUMBERS["socket"] and rule[1] not in group]
    assert plain == [(refuse, NUMBERS[name], 0, []) for name in DENIED_SYSCALLS]
    assert fake.calls[-2:] == [f"load:{CONTEXT:#x}", f"release:{CONTEXT:#x}"]


@pytest.mark.parametrize("deny_connect", [False, True])
def test_the_filter_refuses_leaving_the_process_group_with_eperm(deny_connect: bool) -> None:
    # AR-02-01, run 46288391893: a jailed child that called setsid() outlived
    # the group kill (escaped=3 of 3 on amd64 and arm64). Refused in every
    # filter, without any argument condition, with or without deny_connect.
    fake = FakeSeccomp()
    install_network_denylist(fake, deny_connect=deny_connect)
    refuse = errno_action(errno.EPERM)
    for name in GROUP_CALLS:
        assert [rule for rule in fake.rules if rule[1] == NUMBERS[name]] == [(refuse, NUMBERS[name], 0, [])], name
    assert fake.calls[-2:] == [f"load:{CONTEXT:#x}", f"release:{CONTEXT:#x}"]


def test_negative_the_group_calls_are_not_refused_with_eacces() -> None:
    fake = FakeSeccomp()
    install_network_denylist(fake)
    group = {NUMBERS[name] for name in GROUP_CALLS}
    assert all(rule[0] == errno_action(errno.EPERM) for rule in fake.rules if rule[1] in group)
    assert errno_action(errno.EPERM) != errno_action(errno.EACCES)


def test_a_failing_group_rule_raises_and_loads_nothing() -> None:
    fake = FakeSeccomp(fail_rule=4 + len(DENIED_SYSCALLS) + 1)
    with pytest.raises(OSError, match="Bad address"):
        install_network_denylist(fake)
    assert fake.rules[-1][1] in {NUMBERS[name] for name in GROUP_CALLS}
    assert not any(call.startswith("load") for call in fake.calls)


def test_without_deny_connect_connect_is_not_touched() -> None:
    fake = FakeSeccomp()
    install_network_denylist(fake)
    assert all(rule[1] != NUMBERS["connect"] for rule in fake.rules)


def test_deny_connect_refuses_connect_for_every_family() -> None:
    fake = FakeSeccomp()
    install_network_denylist(fake, deny_connect=True)
    refuse = errno_action(errno.EACCES)
    connect_rules = [rule for rule in fake.rules if rule[1] == NUMBERS["connect"]]
    # No argument condition: every address family, AF_UNIX included.
    assert connect_rules == [(refuse, NUMBERS["connect"], 0, [])]
    # The rest of the denylist stays as it is, and the filter is loaded once.
    others = [rule for rule in fake.rules if rule[1] != NUMBERS["connect"]]
    plain = FakeSeccomp()
    install_network_denylist(plain)
    assert others == plain.rules
    assert fake.calls[-2:] == [f"load:{CONTEXT:#x}", f"release:{CONTEXT:#x}"]


def test_a_failing_connect_rule_raises_and_loads_nothing() -> None:
    fake = FakeSeccomp(fail_rule=4 + len(DENIED_SYSCALLS) + 1)
    with pytest.raises(OSError, match="Bad address"):
        install_network_denylist(fake, deny_connect=True)
    assert fake.rules[-1][1] == NUMBERS["connect"]
    assert not any(call.startswith("load") for call in fake.calls)


def test_unix_sockets_stay_open() -> None:
    fake = FakeSeccomp()
    install_network_denylist(fake)
    socket_rules = [rule for rule in fake.detail if rule[1] == NUMBERS["socket"]]
    # The family is datum_b of the masked comparison.
    domains = {condition[3] for rule in socket_rules for condition in rule[3]}
    assert 1 not in domains  # AF_UNIX
    assert domains == {2, 10, 16, 17}


def test_the_action_is_errno_eacces() -> None:
    assert errno_action(errno.EACCES) == 0x0005000D


@pytest.mark.parametrize("fail_rule", [1, 4, 5, 14])
def test_a_rule_that_fails_after_a_good_probe_raises_and_releases(fail_rule: int) -> None:
    fake = FakeSeccomp(fail_rule=fail_rule)
    with pytest.raises(OSError, match="Bad address") as caught:
        install_network_denylist(fake)
    assert caught.value.errno == errno.EFAULT
    assert fake.calls[-1] == f"release:{CONTEXT:#x}"
    assert not any(call.startswith("load") for call in fake.calls)


def test_a_load_that_fails_raises() -> None:
    fake = FakeSeccomp(load=-errno.EACCES)
    with pytest.raises(OSError, match="Permission denied") as caught:
        install_network_denylist(fake)
    assert caught.value.errno == errno.EACCES
    assert fake.calls[-1] == f"release:{CONTEXT:#x}"


def test_an_unknown_system_call_raises() -> None:
    with pytest.raises(OSError, match="unknown to libseccomp"):
        install_network_denylist(FakeSeccomp(unknown="bpf"))


def test_a_failed_init_raises_when_the_filter_is_required() -> None:
    with pytest.raises(OSError, match="seccomp_init failed"):
        install_network_denylist(FakeSeccomp(init=0))


def test_a_missing_library_raises_when_the_filter_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seccomp, "_load", lambda: None)
    with pytest.raises(OSError, match="libseccomp not available"):
        install_network_denylist()


CHILD = """
import errno, socket, sys
from pii_redaction_backend.sandbox import seccomp

before = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
before.close()
print("inet-before-ok")
seccomp.install_network_denylist()
for family in (socket.AF_INET, socket.AF_INET6):
    try:
        socket.socket(family, socket.SOCK_STREAM)
    except PermissionError as error:
        assert error.errno == errno.EACCES
        print(f"denied-{int(family)}")
unix = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
unix.close()
print("unix-ok")
"""


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_filter_blocks_inet_and_keeps_unix(tmp_path: Path) -> None:
    if not available():
        pytest.skip("libseccomp not available on this host")
    script = tmp_path / "child.py"
    script.write_text(CHILD, encoding="utf-8")
    result = subprocess.run(  # noqa: S603 - fixed interpreter, script written by this test
        [sys.executable, "-I", str(script)], capture_output=True, text=True, timeout=60, check=False
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["inet-before-ok", "denied-2", "denied-10", "unix-ok"]


CONNECT_CHILD = """
import errno, socket, sys
from pii_redaction_backend.sandbox import seccomp

path = sys.argv[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
server.listen(1)
before = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
before.connect(path)
before.close()
print("unix-connect-before-ok")
seccomp.install_network_denylist(deny_connect=True)
probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
try:
    probe.connect(path)
except PermissionError as error:
    assert error.errno == errno.EACCES
    print("unix-connect-denied")
own = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
own.bind(path + "-own")
own.listen(1)
print("unix-bind-ok")
"""


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_filter_with_deny_connect_refuses_unix_connect_and_keeps_bind(tmp_path: Path) -> None:
    if not available():
        pytest.skip("libseccomp not available on this host")
    script = tmp_path / "child.py"
    script.write_text(CONNECT_CHILD, encoding="utf-8")
    result = subprocess.run(  # noqa: S603 - fixed interpreter, script written by this test
        [sys.executable, "-I", str(script), str(tmp_path / "s")],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["unix-connect-before-ok", "unix-connect-denied", "unix-bind-ok"]


GROUP_CHILD = """
import errno, os
from pii_redaction_backend.sandbox import seccomp


def attempt(call):
    pid = os.fork()
    if pid == 0:
        try:
            call()
        except OSError as error:
            os._exit(error.errno or 255)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    code = os.waitstatus_to_exitcode(status)
    return "ok" if code == 0 else errno.errorcode.get(code, str(code))


def own_group():
    os.setpgid(0, 0)


print("before", attempt(os.setsid), attempt(own_group))
seccomp.install_network_denylist()
print("after", attempt(os.setsid), attempt(own_group))
"""


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_filter_keeps_a_child_in_its_group(tmp_path: Path) -> None:
    if not available():
        pytest.skip("libseccomp not available on this host")
    script = tmp_path / "child.py"
    script.write_text(GROUP_CHILD, encoding="utf-8")
    # Its own session, as run_child starts every child: the forked children are
    # no group leaders, so before the filter both calls succeed (positive control).
    result = subprocess.run(  # noqa: S603 - fixed interpreter, script written by this test
        [sys.executable, "-I", str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        start_new_session=True,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["before", "ok", "ok", "after", "EPERM", "EPERM"]


# -- the signal window of L-02-03: rules, reference lists, pid ceiling -------------------------


def _windowed(pseudo: str = "") -> FakeSeccomp:
    """A fake with the filter loaded, both edges of the window injected as numbers of this test."""
    fake = FakeSeccomp(pseudo=pseudo)
    install_network_denylist(fake, pgid=WINDOW_PGID, ceiling=WINDOW_CEILING)
    return fake


def test_the_reference_lists_of_every_refused_group_hold() -> None:
    """Driftwächter, kein Vollständigkeitsbeweis: die vier Listen gegen eine feste Referenz.

    Every name of the four lists carries its reason in the comment above the
    reference lists. The test fails as soon as one side holds one name more or
    less than the other, so a later change cannot pass unnoticed. It is a drift
    guard and no proof of completeness: which ways a kernel offers to end a
    foreign process is not enumerated here (RESIDUAL: no exhaustive enumeration
    in sandbox/seccomp.py), only what was read and measured is refused.
    """
    assert SIGNAL_SYSCALLS == REFERENCE_SIGNALS
    assert DENIED_PIDFD_SYSCALLS == REFERENCE_PIDFD
    assert LIMIT_SYSCALLS == REFERENCE_LIMITS
    assert OWNER_SYSCALLS == REFERENCE_OWNERS
    assert OPTIONAL_SYSCALLS == REFERENCE_OPTIONAL


@pytest.mark.parametrize("name", REFERENCE_SIGNALS)
def test_every_signal_call_gets_exactly_the_two_window_rules(name: str) -> None:
    fake = _windowed()
    stay = errno_action(errno.EPERM)
    number = NUMBERS[name]
    # Below the own process group (server, frpc) and above the pid ceiling,
    # where the sign extended negative pid values of kill(-1) and kill(-N) lie.
    assert [rule for rule in fake.rules if rule[1] == number] == [
        (stay, number, 1, [(0, SCMP_CMP_LT, WINDOW_PGID)]),
        (stay, number, 1, [(0, SCMP_CMP_GT, WINDOW_CEILING)]),
    ]


def test_the_pidfd_calls_are_refused_without_any_condition() -> None:
    fake = _windowed()
    stay = errno_action(errno.EPERM)
    for name in REFERENCE_PIDFD:
        number = NUMBERS[name]
        assert [rule for rule in fake.rules if rule[1] == number] == [(stay, number, 0, [])], name


def test_prlimit_is_refused_for_every_pid_but_zero() -> None:
    """One rule, not the window of the signal calls, and why (deviation of plan 02-27, Task 1).

    libseccomp takes each argument of a rule at most once: a rule with the two
    conditions "argument 0 below the pgid" and "argument 0 not 0" answers
    EINVAL (measured on 13.12.2026 against libseccomp 2.5.4 in a container, the
    filter then loads nothing at all). The exception for the own limits has to
    be the single value 0, so every other pid is refused, the own pid included.
    That is stricter than the window of the signal calls and fail closed: no
    child of this app reads or sets the limits of another process, while
    setrlimit and getrlimit of the own process run through prlimit64 with pid 0,
    as the cap probe as_cap.py of plan 02-28 does in front of soffice.
    """
    fake = _windowed()
    stay = errno_action(errno.EPERM)
    number = NUMBERS["prlimit64"]
    rules = [rule for rule in fake.rules if rule[1] == number]
    assert rules == [(stay, number, 1, [(0, SCMP_CMP_NE, 0)])]
    # No rule refuses pid 0 itself, and no rule carries two conditions.
    assert not any(condition[1] == SCMP_CMP_EQ and condition[2] == 0 for rule in rules for condition in rule[3])
    assert all(rule[2] == 1 for rule in rules)


def test_the_owner_commands_are_refused_with_a_masked_comparison() -> None:
    fake = _windowed()
    stay = errno_action(errno.EPERM)
    assert CMD_MASK == 0xFFFFFFFF
    for name in (*REFERENCE_OWNERS, *REFERENCE_OPTIONAL):
        number = NUMBERS[name]
        assert [rule for rule in fake.detail if rule[1] == number] == [
            (stay, number, 1, [(1, SCMP_CMP_MASKED_EQ, CMD_MASK, F_SETOWN)]),
            (stay, number, 1, [(1, SCMP_CMP_MASKED_EQ, CMD_MASK, F_SETOWN_EX)]),
        ], name


def test_negative_no_owner_rule_compares_the_command_with_eq() -> None:
    """An EQ rule on the fcntl command counts as a failure here, not as a matter of taste.

    seccomp compares the whole 64 bit register while the kernel reads the fcntl
    command as unsigned int, so syscall(SYS_fcntl, fd, 8 | (1 << 32), pid) would
    miss an EQ rule on 8 and still run as F_SETOWN. That very call is measured
    in test_the_real_filter_refuses_the_owner_commands_with_upper_bits_set.
    """
    fake = _windowed()
    numbers = {NUMBERS[name] for name in (*REFERENCE_OWNERS, *REFERENCE_OPTIONAL)}
    operators = {condition[1] for rule in fake.rules if rule[1] in numbers for condition in rule[3]}
    assert operators == {SCMP_CMP_MASKED_EQ}
    assert SCMP_CMP_EQ not in operators


@pytest.mark.parametrize("pgid", [0, -1])
def test_without_a_window_the_filter_stays_the_one_of_before(pgid: int) -> None:
    fake = FakeSeccomp()
    install_network_denylist(fake, pgid=pgid, ceiling=WINDOW_CEILING)
    window = {NUMBERS[name] for name in WINDOW_CALLS}
    # Not one signal call, pidfd call, limit or owner command is touched.
    assert all(rule[1] not in window for rule in fake.rules)
    # The send rules of L-02-19 belong to the network part and hold without a window, too.
    assert len(fake.rules) == 4 + len(DENIED_SYSCALLS) + len(GROUP_CALLS) + 1 + len(REFERENCE_SENDS)
    assert fake.calls[-2:] == [f"load:{CONTEXT:#x}", f"release:{CONTEXT:#x}"]


def test_a_failing_window_rule_raises_and_loads_nothing() -> None:
    # The first rule of the window, after four socket domains, ten calls and two group calls.
    first = 4 + len(DENIED_SYSCALLS) + len(GROUP_CALLS) + 1
    fake = FakeSeccomp(fail_rule=first)
    with pytest.raises(OSError, match="Bad address"):
        install_network_denylist(fake, pgid=WINDOW_PGID, ceiling=WINDOW_CEILING)
    assert fake.rules[-1][1] == NUMBERS[REFERENCE_SIGNALS[0]]
    assert not any(call.startswith("load") for call in fake.calls)


def test_an_unknown_signal_name_raises_and_loads_nothing() -> None:
    # Fail closed as everywhere else: only OPTIONAL_SYSCALLS may be missing.
    fake = FakeSeccomp(unknown="tkill")
    with pytest.raises(OSError, match="unknown to libseccomp"):
        install_network_denylist(fake, pgid=WINDOW_PGID, ceiling=WINDOW_CEILING)
    assert not any(call.startswith("load") for call in fake.calls)


def test_an_optional_name_this_architecture_lacks_gets_no_rule_and_raises_nothing() -> None:
    """fcntl64 is the only tolerantly resolved name, and a pseudo number gives no rule.

    It is the only one because it is a system call of 32 bit architectures
    alone: on amd64 and arm64 libseccomp answers its name with a negative
    pseudo number (__PNR_fcntl64), and such a number in seccomp_rule_add would
    let every child end with exit 71. Every other name stays fail closed
    through _resolve, which raises (test_an_unknown_signal_name...).
    """
    fake = _windowed(pseudo="fcntl64")
    assert all(rule[1] != PSEUDO_NUMBER for rule in fake.rules)
    assert all(rule[1] >= 0 for rule in fake.rules)
    # fcntl itself keeps its two commands, so the missing name costs nothing.
    assert len([rule for rule in fake.rules if rule[1] == NUMBERS["fcntl"]]) == 2
    assert fake.calls[-2:] == [f"load:{CONTEXT:#x}", f"release:{CONTEXT:#x}"]


def test_only_a_name_of_the_optional_list_is_resolved_tolerantly() -> None:
    with pytest.raises(ValueError, match="no optional system call"):
        seccomp._resolve_optional(FakeSeccomp(), "kill")


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("4194304", 4194304),
        ("32768", 32768),
        ("  65536\n", 65536),
        ("0", PID_CEILING_FALLBACK),
        ("-7", PID_CEILING_FALLBACK),
        ("abc", PID_CEILING_FALLBACK),
        ("", PID_CEILING_FALLBACK),
        # Above the fallback: capped, so the upper edge never leaves the pid space.
        ("8388608", PID_CEILING_FALLBACK),
    ],
)
def test_pid_ceiling_reads_a_number_and_never_leaves_its_bounds(tmp_path: Path, content: str, expected: int) -> None:
    path = tmp_path / "pid_max"
    path.write_text(content, encoding="ascii")
    assert pid_ceiling(str(path)) == expected


def test_pid_ceiling_of_a_missing_file_is_the_fallback(tmp_path: Path) -> None:
    assert pid_ceiling(str(tmp_path / "absent")) == PID_CEILING_FALLBACK


def test_pid_ceiling_of_an_undecodable_file_is_the_fallback(tmp_path: Path) -> None:
    path = tmp_path / "pid_max"
    path.write_bytes(b"\xff\xfe4096")
    assert pid_ceiling(str(path)) == PID_CEILING_FALLBACK


@pytest.mark.parametrize("name", [*REFERENCE_SIGNALS, *REFERENCE_PIDFD, *REFERENCE_LIMITS, *REFERENCE_OWNERS])
@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_libseccomp_knows_every_name_of_the_window(name: str) -> None:
    # A name this libseccomp does not have would let every child end with exit
    # 71, so every name but the optional one is resolved here, tkill and
    # prlimit64 included.
    lib = seccomp._load()
    if lib is None:
        pytest.skip("libseccomp not available on this host")
    assert seccomp._resolve(lib, name) >= 0


# The real filter in a forked child: the words before and after it, so what the
# filter changed is visible instead of asserted. The parent of this process is
# the stand-in for the server and frpc: it is a process of the same uid that
# existed before this group, so its pid lies below the own pgid, exactly where
# the server (PID 1) and frpc lie in the container. PID 1 is measured as well,
# but only after the filter: whether a plain user may ask PID 1 at all depends
# on the host, while EPERM from the filter does not.
WINDOW_CHILD = """
import ctypes, errno, fcntl, os, resource, threading
from pii_redaction_backend.sandbox import seccomp

NUMBERS = {
    "x86_64": {"tkill": 200, "tgkill": 234, "pidfd_open": 434, "fcntl": 72},
    "aarch64": {"tkill": 130, "tgkill": 131, "pidfd_open": 434, "fcntl": 25},
}[os.uname().machine]
LIBC = ctypes.CDLL(None, use_errno=True)
LIBC.syscall.restype = ctypes.c_long
ME = os.getpid()
TID = threading.get_native_id()
PGID = os.getpgrp()
PARENT = os.getppid()
UPPER = 8 | (1 << 32)
READ_FD, WRITE_FD = os.pipe()


def raw(name, *args):
    ctypes.set_errno(0)
    code = LIBC.syscall(ctypes.c_long(NUMBERS[name]), *(ctypes.c_long(value) for value in args))
    if code < 0:
        raise OSError(ctypes.get_errno(), "raw call")
    if code > 0:
        os.close(code)


CALLS = (
    ("self_kill", lambda: os.kill(ME, 0)),
    ("self_tgkill", lambda: raw("tgkill", ME, TID, 0)),
    ("parent_kill", lambda: os.kill(PARENT, 0)),
    ("parent_tkill", lambda: raw("tkill", PARENT, 0)),
    ("server_kill", lambda: os.kill(1, 0)),
    ("server_tkill", lambda: raw("tkill", 1, 0)),
    ("everyone", lambda: os.kill(-1, 0)),
    ("own_group", lambda: os.kill(-PGID, 0)),
    ("pidfd_open", lambda: raw("pidfd_open", ME, 0)),
    ("prlimit_parent", lambda: resource.prlimit(PARENT, resource.RLIMIT_CPU)),
    ("prlimit_own_pid", lambda: resource.prlimit(ME, resource.RLIMIT_CPU)),
    ("prlimit_self", lambda: resource.prlimit(0, resource.RLIMIT_CPU)),
    ("setown_parent", lambda: fcntl.fcntl(READ_FD, fcntl.F_SETOWN, PARENT)),
    ("setown_upper", lambda: raw("fcntl", READ_FD, UPPER, PARENT)),
    ("getown", lambda: fcntl.fcntl(READ_FD, fcntl.F_GETOWN)),
)


def attempt(call):
    pid = os.fork()
    if pid == 0:
        try:
            call()
        except OSError as error:
            os._exit(error.errno or 255)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    code = os.waitstatus_to_exitcode(status)
    return "ok" if code == 0 else errno.errorcode.get(code, str(code))


def words(stage):
    return " ".join([stage] + [f"{name}={attempt(call)}" for name, call in CALLS])


print(f"numbers pid={ME} pgid={PGID} parent={PARENT}")
print(words("before"))
seccomp.install_network_denylist()
print(words("after"))
"""

REFUSED_AFTER = (
    "parent_kill",
    "parent_tkill",
    "server_kill",
    "server_tkill",
    "everyone",
    "own_group",
    "pidfd_open",
    "prlimit_parent",
    # Stricter than the window on purpose: only pid 0 asks the own limits
    # (see test_prlimit_is_refused_for_every_pid_but_zero).
    "prlimit_own_pid",
    "setown_parent",
    "setown_upper",
)
ALLOWED_AFTER = ("self_kill", "self_tgkill", "prlimit_self", "getown")


def _stage(line: str) -> dict[str, str]:
    """The key=value tokens of one printed stage line, without the stage word."""
    fields: dict[str, str] = {}
    for token in line.split()[1:]:
        key, _, value = token.partition("=")
        fields[key] = value
    return fields


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_filter_closes_the_signal_window_and_keeps_the_own_calls(tmp_path: Path) -> None:
    if not available():
        pytest.skip("libseccomp not available on this host")
    script = tmp_path / "child.py"
    script.write_text(WINDOW_CHILD, encoding="utf-8")
    # Its own session, as run_child starts every child: the child leads its
    # group, so its pgid is its pid and the window has the edge the jail has.
    result = subprocess.run(  # noqa: S603 - fixed interpreter, script written by this test
        [sys.executable, "-I", str(script)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        start_new_session=True,
    )
    assert result.returncode == 0, result.stderr
    numbers, before_line, after_line = result.stdout.splitlines()
    told = _stage(numbers)
    before, after = _stage(before_line), _stage(after_line)
    report = f"{numbers}\n{before_line}\n{after_line}"
    # The precondition of the measurement, not an assumption: the stand-in for
    # the server really lies below the window.
    assert int(told["parent"]) < int(told["pgid"]), report
    assert told["pid"] == told["pgid"], report
    # Negative control: without the filter every way works, PID 1 excepted,
    # where the host decides whether a plain user may ask it at all.
    assert {name: before[name] for name in (*ALLOWED_AFTER, *REFUSED_AFTER) if not name.startswith("server")} == {
        name: "ok" for name in (*ALLOWED_AFTER, *REFUSED_AFTER) if not name.startswith("server")
    }, report
    assert before["server_kill"] in {"ok", "EPERM"}, report
    assert before["server_tkill"] in {"ok", "EPERM"}, report
    # With the filter: every way out answers EPERM, every own way still works.
    assert {name: after[name] for name in REFUSED_AFTER} == dict.fromkeys(REFUSED_AFTER, "EPERM"), report
    assert {name: after[name] for name in ALLOWED_AFTER} == dict.fromkeys(ALLOWED_AFTER, "ok"), report


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_filter_refuses_the_owner_commands_with_upper_bits_set(tmp_path: Path) -> None:
    """The masked comparison, measured: 8 | (1 << 32) reaches the kernel as F_SETOWN.

    The same run as the window test, read for the one call an EQ rule on 8
    would have let through. Without the filter it answers ok, so the kernel
    really takes the low int of the register as the command.
    """
    if not available():
        pytest.skip("libseccomp not available on this host")
    script = tmp_path / "child.py"
    script.write_text(WINDOW_CHILD, encoding="utf-8")
    result = subprocess.run(  # noqa: S603 - fixed interpreter, script written by this test
        [sys.executable, "-I", str(script)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        start_new_session=True,
    )
    assert result.returncode == 0, result.stderr
    _, before_line, after_line = result.stdout.splitlines()
    assert _stage(before_line)["setown_upper"] == "ok", result.stdout
    assert _stage(after_line)["setown_upper"] == "EPERM", result.stdout


# -- L-02-19: the masked family comparison and the addressed send ways (plan 02-40) --------------


def test_the_reference_list_of_the_send_ways_holds() -> None:
    """Drift guard: the two calls refused without condition and the one refused with a destination."""
    assert SEND_SYSCALLS == REFERENCE_SENDS
    assert seccomp.ADDRESSED_SEND == ADDRESSED


@pytest.mark.parametrize(("pgid", "deny_connect"), [(WINDOW_PGID, False), (WINDOW_PGID, True), (0, False)])
def test_sendto_is_refused_only_with_a_destination(pgid: int, deny_connect: bool) -> None:
    """Argument 4 of sendto is the destination; 0 means none, so the call reaches nobody new.

    In every profile and with or without the signal window: the send rules
    belong to the network part of the filter.
    """
    fake = FakeSeccomp()
    install_network_denylist(fake, deny_connect=deny_connect, pgid=pgid, ceiling=WINDOW_CEILING)
    refuse = errno_action(errno.EACCES)
    number = NUMBERS[ADDRESSED]
    assert [rule for rule in fake.detail if rule[1] == number] == [(refuse, number, 1, [(4, SCMP_CMP_NE, 0, 0)])]


@pytest.mark.parametrize("name", REFERENCE_SENDS)
def test_sendmsg_and_sendmmsg_are_refused_without_any_condition(name: str) -> None:
    # The destination stands in struct msghdr behind a pointer, a filter cannot read it.
    fake = _windowed()
    refuse = errno_action(errno.EACCES)
    number = NUMBERS[name]
    assert [rule for rule in fake.rules if rule[1] == number] == [(refuse, number, 0, [])]


def test_a_failing_send_rule_raises_and_loads_nothing() -> None:
    # The send rules come last; the rule before the two unconditional ones is sendto.
    total = len(_windowed().rules)
    fake = FakeSeccomp(fail_rule=total - len(REFERENCE_SENDS))
    with pytest.raises(OSError, match="Bad address"):
        install_network_denylist(fake, pgid=WINDOW_PGID, ceiling=WINDOW_CEILING)
    assert fake.rules[-1][1] == NUMBERS[ADDRESSED]
    assert not any(call.startswith("load") for call in fake.calls)


@pytest.mark.parametrize("name", [ADDRESSED, *REFERENCE_SENDS])
def test_an_unknown_send_name_raises_and_loads_nothing(name: str) -> None:
    # Fail closed through _resolve: a send way that cannot be refused stops the child.
    fake = FakeSeccomp(unknown=name)
    with pytest.raises(OSError, match="unknown to libseccomp"):
        install_network_denylist(fake, pgid=WINDOW_PGID, ceiling=WINDOW_CEILING)
    assert not any(call.startswith("load") for call in fake.calls)


def test_negative_no_family_rule_compares_with_eq() -> None:
    """An EQ rule on the family is the finding of L-02-19, so it counts as a failure here."""
    fake = _windowed()
    operators = {condition[1] for rule in fake.detail if rule[1] == NUMBERS["socket"] for condition in rule[3]}
    assert operators == {SCMP_CMP_MASKED_EQ}
    assert SCMP_CMP_EQ not in operators


# The classification of every argument comparison of the filter: per system call
# and argument either "masked" (a masked comparison on the low 32 bits) or
# "fail_closed" (a pairing that refuses a value with upper bits set whenever it
# refuses its low part). A comparison missing here fails the audit.
MASKED_OR_FAIL_CLOSED: dict[tuple[str, int], tuple[str, str]] = {
    ("socket", 0): ("masked", "family read as int by the kernel"),
    ("fcntl", 1): ("masked", "command read as unsigned int by the kernel (02-27)"),
    ("fcntl64", 1): ("masked", "command read as unsigned int by the kernel (02-27)"),
    **{
        (name, 0): ("fail_closed", "upper bits lie above the pid ceiling, the GT rule refuses them")
        for name in REFERENCE_SIGNALS
    },
    ("prlimit64", 0): ("fail_closed", "a value with upper bits is not 0, the NE 0 rule refuses it"),
    ("sendto", 4): ("fail_closed", "a pointer with upper bits is not 0, the NE 0 rule refuses it"),
}
UPPER = 1 << 32
LOW_MASK = 0xFFFFFFFF
# What an upper half can hold: one bit, and every bit (a sign extended negative int).
UPPER_HALVES = (UPPER, LOW_MASK << 32)
_OPERATORS = {
    SCMP_CMP_NE: lambda value, a, _b: value != a,
    SCMP_CMP_LT: lambda value, a, _b: value < a,
    SCMP_CMP_EQ: lambda value, a, _b: value == a,
    SCMP_CMP_GT: lambda value, a, _b: value > a,
    SCMP_CMP_MASKED_EQ: lambda value, a, b: value & a == b,
}


def _refused(conditions: list[list[tuple[int, int, int, int]]], value: int) -> bool:
    """Whether one of the rules (each a list of conditions on the same argument) matches value."""
    return any(all(_OPERATORS[op](value, a, b) for _, op, a, b in rule) for rule in conditions)


def upper_bit_escapes(conditions: list[list[tuple[int, int, int, int]]]) -> list[int]:
    """Values with upper bits set that pass although their low 32 bits are refused.

    The samples are the edges of every datum of the rules: what a comparison
    can tell apart lies at its own numbers.
    """
    lows: set[int] = {0, 1, 2, 8, 15, LOW_MASK}
    for rule in conditions:
        for _, _, a, b in rule:
            lows |= {value & LOW_MASK for value in (a - 1, a, a + 1, b) if value >= 0}
    return sorted(
        low | half
        for low in lows
        for half in UPPER_HALVES
        if _refused(conditions, low) and not _refused(conditions, low | half)
    )


def masked_or_fail_closed_rows(fake: FakeSeccomp) -> list[dict[str, object]]:
    """One row per (system call, argument) with conditions: its class, the reason, and the verdict."""
    names = {number: name for name, number in NUMBERS.items()}
    grouped: dict[tuple[str, int], list[list[tuple[int, int, int, int]]]] = {}
    for _, number, count, conditions in fake.detail:
        if count == 0:
            continue
        for argument in sorted({condition[0] for condition in conditions}):
            grouped.setdefault((names[number], argument), []).append(conditions)
    rows: list[dict[str, object]] = []
    for (name, argument), conditions in sorted(grouped.items()):
        kind, reason = MASKED_OR_FAIL_CLOSED.get((name, argument), ("unclassified", "-"))
        masked = all(op == SCMP_CMP_MASKED_EQ and a == ARG_MASK_32 for rule in conditions for _, op, a, _ in rule)
        escapes = upper_bit_escapes(conditions)
        holds = kind in {"masked", "fail_closed"} and not escapes and (kind != "masked" or masked)
        rows.append(
            {"call": name, "arg": argument, "class": kind, "reason": reason, "escapes": len(escapes), "holds": holds}
        )
    return rows


def test_every_argument_comparison_is_masked_or_fail_closed() -> None:
    """The cross check of L-02-19 in a form that can fail, over every rule of the filter.

    Today's comparisons and their class: the family of socket is masked (this
    plan); the fcntl commands are masked (02-27); the pid comparisons of kill,
    tkill, tgkill, rt_sigqueueinfo and rt_tgsigqueueinfo are fail closed,
    because a value with upper bits set lies above the pid ceiling and the GT
    rule refuses it; prlimit64 is fail closed through NE 0, and so is argument
    4 of sendto, because a pointer with upper bits set is not 0 either. The
    verdict is computed, not stated: for every sampled low value the rules
    refuse, the same value with upper bits set must be refused as well. A
    comparison that is in no class, or a class that does not hold, fails.
    """
    rows = masked_or_fail_closed_rows(_windowed())
    report = "\n".join(str(row) for row in rows)
    assert {(str(row["call"]), int(str(row["arg"]))) for row in rows} == set(MASKED_OR_FAIL_CLOSED), report
    assert all(row["holds"] for row in rows), report


def test_negative_the_audit_catches_an_eq_on_the_family_and_an_unclassified_rule() -> None:
    """The audit is not blind: the comparison of before plan 02-40 fails it, and so does a new rule."""
    # The shipped rule before the fix: EQ 2 on the whole register.
    assert upper_bit_escapes([[(0, SCMP_CMP_EQ, AF_INET, 0)]]) == [AF_INET | UPPER, AF_INET | (LOW_MASK << 32)]
    # The masked form of the same rule lets nothing through.
    assert upper_bit_escapes([[(0, SCMP_CMP_MASKED_EQ, ARG_MASK_32, AF_INET)]]) == []
    # A rule nobody classified fails the audit even where it has no escape.
    fake = _windowed()
    fake.detail.append((errno_action(errno.EACCES), NUMBERS["connect"], 1, [(0, SCMP_CMP_NE, 0, 0)]))
    rows = masked_or_fail_closed_rows(fake)
    unclassified = [row for row in rows if row["call"] == "connect"]
    assert unclassified == [
        {"call": "connect", "arg": 0, "class": "unclassified", "reason": "-", "escapes": 0, "holds": False}
    ]


# A child that walks the socket and send calls as raw syscalls, once before and
# once after the filter (deny_connect as every product profile has it). Written
# without the probe of the container measurement: the counter check takes its
# own way to the same calls. The IPv4 sender, the receiver and the Unix pair are
# made before the filter, so the send calls after it act on real sockets.
NET_CHILD = """
import ctypes, errno, os, socket, struct

from pii_redaction_backend.sandbox import seccomp

NUMBERS = {
    "x86_64": {"socket": 41, "sendto": 44, "sendmsg": 46, "sendmmsg": 307, "socketpair": 53},
    "aarch64": {"socket": 198, "sendto": 206, "sendmsg": 211, "sendmmsg": 269, "socketpair": 199},
}[os.uname().machine]
LIBC = ctypes.CDLL(None, use_errno=True)
LIBC.syscall.restype = ctypes.c_long
UPPER = 1 << 32
DGRAM, STREAM = 2, 1


class IoVec(ctypes.Structure):
    _fields_ = (("base", ctypes.c_void_p), ("length", ctypes.c_size_t))


class MsgHdr(ctypes.Structure):
    _fields_ = (
        ("name", ctypes.c_void_p),
        ("namelen", ctypes.c_uint32),
        ("iov", ctypes.POINTER(IoVec)),
        ("iovlen", ctypes.c_size_t),
        ("control", ctypes.c_void_p),
        ("controllen", ctypes.c_size_t),
        ("flags", ctypes.c_int),
    )


class MMsgHdr(ctypes.Structure):
    _fields_ = (("hdr", MsgHdr), ("length", ctypes.c_uint))


RECEIVER = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
RECEIVER.bind(("127.0.0.1", 0))
SENDER = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
NEAR, FAR = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
port = RECEIVER.getsockname()[1]
ADDRESS = ctypes.create_string_buffer(
    struct.pack("=H", socket.AF_INET) + struct.pack("!H", port) + socket.inet_aton("127.0.0.1") + bytes(8), 16
)
DATA = ctypes.create_string_buffer(b"n" * 16, 16)
VECTOR = IoVec(ctypes.addressof(DATA), 16)
DATA_AT, ADDRESS_AT = ctypes.addressof(DATA), ctypes.addressof(ADDRESS)


def header(named):
    built = MsgHdr()
    built.name = ctypes.addressof(ADDRESS) if named else None
    built.namelen = 16 if named else 0
    built.iov = ctypes.pointer(VECTOR)
    built.iovlen = 1
    return built


NAMED, UNNAMED = header(True), header(False)
MANY = (MMsgHdr * 1)()
MANY[0].hdr = header(True)
PAIR = (ctypes.c_int * 2)(-1, -1)


def raw(name, *args):
    ctypes.set_errno(0)
    code = LIBC.syscall(ctypes.c_long(NUMBERS[name]), *(ctypes.c_long(value) for value in args))
    if code < 0:
        raise OSError(ctypes.get_errno(), "raw call")
    if name == "socket":
        os.close(code)


CALLS = (
    ("inet", lambda: raw("socket", 2, DGRAM, 0)),
    ("inet_upper", lambda: raw("socket", 2 | UPPER, DGRAM, 0)),
    ("netlink_upper", lambda: raw("socket", 16 | UPPER, DGRAM, 0)),
    ("unix", lambda: raw("socket", 1, DGRAM, 0)),
    ("unix_upper", lambda: raw("socket", 1 | UPPER, DGRAM, 0)),
    ("family_3", lambda: raw("socket", 3, DGRAM, 0)),
    ("unix_pair", lambda: raw("socketpair", 1, STREAM, 0, ctypes.addressof(PAIR))),
    ("sendto_address", lambda: raw("sendto", SENDER.fileno(), DATA_AT, 16, 0, ADDRESS_AT, 16)),
    ("sendto_no_address_inet", lambda: raw("sendto", SENDER.fileno(), DATA_AT, 16, 0, 0, 0)),
    ("sendto_no_address_pair", lambda: raw("sendto", NEAR.fileno(), DATA_AT, 16, 0, 0, 0)),
    ("sendmsg_address", lambda: raw("sendmsg", SENDER.fileno(), ctypes.addressof(NAMED), 0)),
    ("sendmsg_pair", lambda: raw("sendmsg", NEAR.fileno(), ctypes.addressof(UNNAMED), 0)),
    ("sendmmsg_address", lambda: raw("sendmmsg", SENDER.fileno(), ctypes.addressof(MANY), 1, 0)),
)


def attempt(call):
    pid = os.fork()
    if pid == 0:
        try:
            call()
        except OSError as error:
            os._exit(error.errno or 255)
        os._exit(0)
    _, status = os.waitpid(pid, 0)
    code = os.waitstatus_to_exitcode(status)
    return "ok" if code == 0 else errno.errorcode.get(code, str(code))


def words(stage):
    return " ".join([stage] + [f"{name}={attempt(call)}" for name, call in CALLS])


print(words("before"))
seccomp.install_network_denylist(deny_connect=True)
print(words("after"))
"""

NET_REFUSED_AFTER = (
    "inet",
    "inet_upper",
    "netlink_upper",
    "sendto_address",
    "sendmsg_address",
    "sendmsg_pair",
    "sendmmsg_address",
)
NET_ALLOWED_AFTER = ("unix", "unix_upper", "unix_pair", "sendto_no_address_pair")


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="needs Linux")
def test_the_real_filter_refuses_the_families_with_upper_bits_and_the_addressed_sends(tmp_path: Path) -> None:
    """socket with and without upper bits, the three addressed ways, and what stays for AF_UNIX.

    Negative control in the same run: before the filter every call answers ok,
    so the kernel really hands out a socket for 2 | (1 << 32) and really sends
    the datagrams. sendto without an address on the unconnected IPv4 socket
    answers EDESTADDRREQ in both stages: the kernel, not the filter, decides it.

    Family 3 tells the two orders of mask and value apart (measured 15.12.2026
    in a local container of the image, amd64): the swapped order (mask 2, value
    0xFFFFFFFF) still refuses 2, 10 and 16 and passes every other check here,
    which fits libseccomp comparing against value & mask (an inference, not
    read in its source), but it refuses 3 as well, whose bit 1 is set. With the
    order of the product the kernel answers family 3 itself, after the filter
    as before it.
    """
    if not available():
        pytest.skip("libseccomp not available on this host")
    script = tmp_path / "child.py"
    script.write_text(NET_CHILD, encoding="utf-8")
    result = subprocess.run(  # noqa: S603 - fixed interpreter, script written by this test
        [sys.executable, "-I", str(script)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        start_new_session=True,
    )
    assert result.returncode == 0, result.stderr
    before_line, after_line = result.stdout.splitlines()
    before, after = _stage(before_line), _stage(after_line)
    report = f"{before_line}\n{after_line}"
    assert {name: before[name] for name in (*NET_REFUSED_AFTER, *NET_ALLOWED_AFTER)} == dict.fromkeys(
        (*NET_REFUSED_AFTER, *NET_ALLOWED_AFTER), "ok"
    ), report
    assert {name: after[name] for name in NET_REFUSED_AFTER} == dict.fromkeys(NET_REFUSED_AFTER, "EACCES"), report
    assert {name: after[name] for name in NET_ALLOWED_AFTER} == dict.fromkeys(NET_ALLOWED_AFTER, "ok"), report
    assert before["sendto_no_address_inet"] == after["sendto_no_address_inet"] == "EDESTADDRREQ", report
    assert after["family_3"] == before["family_3"] != "EACCES", report
