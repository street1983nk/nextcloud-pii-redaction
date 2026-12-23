"""The watcher of a child's process group: counting, loss of sight, and the kill it triggers (plan 02-26, L-02-01).

Every count here runs against a made /proc tree below tmp_path and an injected
reader, so the cases that matter (an unreadable entry, an entry that vanishes
between the listing and the reading, a command name with brackets) are
deterministic and run on every machine, Windows included. ``sys.platform`` is
set to ``linux`` by the autouse fixture for the same reason: the real platform
of the test machine must not decide what is measured. One test sets it to
``win32`` on purpose and proves that nothing is read there at all.

Each finding has its positive control: an unreadable group leader is a loss of
sight (a SightLost that names its place and its error), a group leader that is
gone is the honest count 0; a count over the limit kills the group, a count
under it leaves the child alone.
"""

import asyncio
import contextlib
import errno
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import types
from collections.abc import Callable, Generator, Mapping
from pathlib import Path
from typing import Any, cast

import pytest

from pii_redaction_backend import logs
from pii_redaction_backend.sandbox import groupwatch
from pii_redaction_backend.workers import child
from tests import conftest
from tests import test_container_groupwatch as gw_container
from tests.test_container_groupwatch import WatchLog

# The question to the kernel as the module ships it; the fixture below replaces it for every test.
_REAL_PROBE = groupwatch._probe

LEADER = 100
# Three members of the group of LEADER, five processes of other groups.
GROUP = {100: 100, 101: 100, 102: 100}
FOREIGN = {200: 200, 201: 200, 202: 202, 203: 1, 204: 1}
# The tail of str.rpartition(")"): what stands behind the command name.
TAIL = 2
# How many counts the positive control waits for: one at once and two ticks.
COUNTS_WANTED = 3
# How long a watch that has to answer at its first count may take before the test is red.
ANSWER_S = 10.0


def _platform(name: str) -> types.SimpleNamespace:
    """Only what groupwatch reads of sys; the real module must stay as it is, because
    pytest's own fixtures read sys.platform too (tmp_path calls os.getuid off Windows)."""
    return types.SimpleNamespace(platform=name)


def _gone(pid: int) -> None:
    """What the kernel answers to signal 0 for a process that is not there: ESRCH."""
    del pid
    raise _os_error(errno.ESRCH)


class _Alive:
    """The kernel's answer for a process that is there: no error. Every question is recorded."""

    def __init__(self) -> None:
        self.asked: list[int] = []

    def __call__(self, pid: int) -> None:
        self.asked.append(pid)


class _Asked:
    """A recorded answer of the kernel that raises what the test names (ESRCH unless it says otherwise)."""

    def __init__(self, number: int = errno.ESRCH) -> None:
        self.number = number
        self.asked: list[int] = []

    def __call__(self, pid: int) -> None:
        self.asked.append(pid)
        raise _os_error(self.number)


@pytest.fixture(autouse=True)
def on_linux(monkeypatch: pytest.MonkeyPatch) -> None:
    """/proc is a Linux thing; the platform of the test machine must not decide the count.

    Neither must its kernel: a made tree has no process behind its pids, so
    the question "is this process there" (quick 261222-q5o) is answered by the
    test and never by the machine. Without a word of the test the answer is
    "gone"; on Windows the real call would not even be a question (signal 0
    there is CTRL_C_EVENT).
    """
    monkeypatch.setattr(groupwatch, "sys", _platform("linux"))
    monkeypatch.setattr(groupwatch, "_probe", _gone)


def _stat(pid: int, pgrp: int, comm: str = "python3") -> str:
    """A /proc/<pid>/stat line in the real shape: pid, comm in brackets, state, ppid, pgrp, more."""
    return f"{pid} ({comm}) S 1 {pgrp} {pgrp} 0 -1 4194560 1234 0 0 0 1 2 0 0 20 0 1 0 99 1000 0\n"


def _tree(root: Path, members: Mapping[int, int], comm: str = "python3") -> Path:
    """A made /proc: one folder with a stat file per pid, plus an entry that is no pid."""
    for pid, pgrp in members.items():
        folder = root / str(pid)
        folder.mkdir()
        (folder / "stat").write_text(_stat(pid, pgrp, comm), encoding="ascii")
    (root / "uptime").write_text("1234.5 1234.5\n", encoding="ascii")
    return root


def _reader(reads: list[str], *, fails: Mapping[str, type[OSError] | OSError] | None = None) -> Callable[[Path], str]:
    """A reader that records every path it opened and raises where the caller asked for it."""

    def read(path: Path) -> str:
        reads.append(path.parent.name)
        error = (fails or {}).get(path.parent.name)
        if error is not None:
            raise error
        return path.read_text(encoding="ascii")

    return read


# -- counting the group ------------------------------------------------------------------


def test_the_group_is_counted_and_a_foreign_process_is_not(tmp_path: Path) -> None:
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})

    assert groupwatch.group_size(LEADER, limit=64, proc=proc) == len(GROUP)


def test_the_count_stops_at_the_limit_and_reads_no_further(tmp_path: Path) -> None:
    # Every process in the tree belongs to the group, so the early stop is
    # deterministic whatever order the listing has.
    members = {LEADER + number: LEADER for number in range(6)}
    proc = _tree(tmp_path, members)
    reads: list[str] = []

    counted = groupwatch.group_size(LEADER, limit=2, proc=proc, read=_reader(reads))

    assert counted == 3, "the answer over the limit is limit + 1"
    # The leader is read once before the listing, then three members are enough.
    assert len(reads) <= 4, reads


def test_positive_control_without_a_limit_in_the_way_every_member_is_read(tmp_path: Path) -> None:
    members = {LEADER + number: LEADER for number in range(6)}
    proc = _tree(tmp_path, members)
    reads: list[str] = []

    counted = groupwatch.group_size(LEADER, limit=64, proc=proc, read=_reader(reads))

    assert counted == len(members)
    assert len(reads) == len(members) + 1, reads


def test_an_unreadable_group_leader_is_a_loss_of_sight(tmp_path: Path) -> None:
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): PermissionError})

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    # The class was raised without a number, so the answer names none.
    assert lost == groupwatch.SightLost(groupwatch.AT_LEADER, "PermissionError", None)


def test_positive_control_a_group_leader_that_is_gone_counts_zero(tmp_path: Path) -> None:
    # The child ended: that is an honest 0 and never a loss of sight.
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): FileNotFoundError})

    assert groupwatch.group_size(LEADER, limit=64, proc=proc, read=read) == 0


def _os_error(number: int) -> OSError:
    """The error the kernel hands back for this errno, in the class Python picks for it."""
    return OSError(number, os.strerror(number))


def test_a_group_leader_that_vanishes_between_open_and_read_counts_zero(tmp_path: Path) -> None:
    # The race of quick 261222-owa. The entry of the leader was opened while
    # the leader was still there, and the read came after the server had
    # collected it. The kernel answers that read with ESRCH (fs/proc/base.c,
    # proc_single_show: "task = get_pid_task(pid, PIDTYPE_PID); if (!task)
    # return -ESRCH;"), and Python raises errno 3 as ProcessLookupError: an
    # OSError that is no FileNotFoundError, and still nothing but "the child
    # has ended".
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    gone = _os_error(errno.ESRCH)
    assert isinstance(gone, ProcessLookupError), "errno 3 is no ProcessLookupError here: this measures another error"
    assert not isinstance(gone, FileNotFoundError)
    read = _reader([], fails={str(LEADER): gone})

    assert groupwatch.group_size(LEADER, limit=64, proc=proc, read=read) == 0


def test_only_the_two_errors_of_a_leader_that_is_gone_count_zero(tmp_path: Path) -> None:
    """Every errno this platform knows, at the entry of the leader: two mean "gone", every other one is a loss of sight.

    ENOENT is the open of an entry that is no longer there, ESRCH the read of
    an entry whose task was collected in between. EACCES and EPERM (hidepid),
    EIO, EMFILE, ENFILE and ENOMEM are among the rest: there the leader may
    well be alive and the watcher simply does not see it. The control runs
    over the whole table instead of a hand picked list, so a fix that widens
    "gone" by one class too many fails here whatever class it is.
    """
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    answers: dict[int, int | groupwatch.SightLost] = {}
    for number in sorted(errno.errorcode):
        read = _reader([], fails={str(LEADER): _os_error(number)})
        answers[number] = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    gone = {errno.errorcode[number] for number, counted in answers.items() if counted == 0}
    lost = {errno.errorcode[number] for number, counted in answers.items() if isinstance(counted, groupwatch.SightLost)}
    assert gone == {"ENOENT", "ESRCH"}
    assert {"EACCES", "EPERM", "EIO", "EMFILE", "ENFILE", "ENOMEM"} <= lost
    assert len(gone) + len(lost) == len(answers), "an answer that is neither 0 nor a loss of sight"
    # And every loss of sight names the very error it was: the place, the class
    # Python picked for that number, and the number.
    for number, counted in answers.items():
        if errno.errorcode[number] in lost:
            named = groupwatch.SightLost(groupwatch.AT_LEADER, type(_os_error(number)).__name__, number)
            assert counted == named, errno.errorcode[number]


def test_an_error_without_a_number_at_the_group_leader_is_a_loss_of_sight(tmp_path: Path) -> None:
    # Whatever cannot be named as "gone" is not gone: a bare OSError carries no errno at all.
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): OSError("no number")})

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    assert lost == groupwatch.SightLost(groupwatch.AT_LEADER, "OSError", None)


# -- an entry that is not there says "gone" only where the kernel says so as well (quick 261222-q5o)
#
# ENOENT at the entry of the leader comes from the lookup of a path, and a
# path can be missing for more than one reason: the leader was collected, or
# /proc is not mounted, shows another pid namespace, or hides the entry
# (hidepid=invisible or ptraceable for a leader the server may not inspect).
# In every case but the first the leader may be alive, and a watch that takes
# the missing path for "gone" counts 0 at every poll: it sees nothing and says
# all is well.

HIDDEN = "hidden"
PROBE = "probe"


def test_a_missing_entry_is_a_loss_of_sight_while_the_kernel_says_the_leader_is_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _os_error(errno.ENOENT)})
    alive = _Alive()
    monkeypatch.setattr(groupwatch, "_probe", alive)

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    assert lost == groupwatch.SightLost(HIDDEN, "FileNotFoundError", errno.ENOENT)
    assert alive.asked == [LEADER], "the kernel is asked once, about the leader"


@pytest.mark.parametrize("made", [False, True], ids=["no_proc_at_all", "a_folder_that_shows_nothing"])
def test_a_proc_that_is_not_there_is_a_loss_of_sight_and_never_a_quiet_zero(
    made: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The two shapes of a /proc that is not one: the path is missing, or it is a folder without entries.

    The reader is the real one here, so the error is the one the system
    raises for a path that is not there, not one the test made up.
    """
    proc = tmp_path / "not-proc"
    if made:
        proc.mkdir()
    alive = _Alive()
    monkeypatch.setattr(groupwatch, "_probe", alive)

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc)

    assert lost == groupwatch.SightLost(HIDDEN, "FileNotFoundError", errno.ENOENT)
    assert alive.asked == [LEADER]


def test_positive_control_a_missing_entry_is_the_count_zero_where_the_kernel_says_gone_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The child that really ended: the path is missing AND the kernel knows no
    # such process. That stays the honest 0, or the race of quick 261222-owa
    # is back in another coat.
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _os_error(errno.ENOENT)})
    gone = _Asked()
    monkeypatch.setattr(groupwatch, "_probe", gone)

    assert groupwatch.group_size(LEADER, limit=64, proc=proc, read=read) == 0
    assert gone.asked == [LEADER], "the 0 was given without asking the kernel"


@pytest.mark.parametrize("number", [errno.EPERM, errno.EINVAL, errno.EIO])
def test_a_question_to_the_kernel_that_fails_is_a_loss_of_sight_of_its_own(
    number: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Anything but "no such process" leaves the question open, and an open question is no "gone".
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _os_error(errno.ENOENT)})
    asked = _Asked(number)
    monkeypatch.setattr(groupwatch, "_probe", asked)

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    assert lost == groupwatch.SightLost(PROBE, type(_os_error(number)).__name__, number)
    assert asked.asked == [LEADER]


def test_esrch_at_the_read_needs_no_second_word_of_the_kernel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # ESRCH is what procfs itself says about a task it knew (proc_single_show);
    # no missing mount and no hidepid can raise it. The 0 stands on its own.
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _os_error(errno.ESRCH)})
    alive = _Alive()
    monkeypatch.setattr(groupwatch, "_probe", alive)

    assert groupwatch.group_size(LEADER, limit=64, proc=proc, read=read) == 0
    assert alive.asked == []


def test_a_count_of_a_leader_that_answers_asks_the_kernel_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The cost of a normal count is what it was: the question is asked on the
    # way of a missing entry only (l_02_01_count_cost measures the normal way).
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    alive = _Alive()
    monkeypatch.setattr(groupwatch, "_probe", alive)
    reads: list[str] = []

    assert groupwatch.group_size(LEADER, limit=64, proc=proc, read=_reader(reads)) == len(GROUP)
    assert alive.asked == []
    assert len(reads) == len(GROUP) + len(FOREIGN) + 1, "one read of the leader and one per entry, as before"


def test_with_a_leader_the_kernel_calls_alive_only_esrch_still_counts_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole errno table once more, with a kernel that says the leader is there.

    The table above runs with a kernel that says "gone", so ENOENT and ESRCH
    both count 0 there. Here ENOENT has lost its second witness and must drop
    out of "gone"; nothing else may change.
    """
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    monkeypatch.setattr(groupwatch, "_probe", _Alive())
    answers: dict[int, int | groupwatch.SightLost] = {}
    for number in sorted(errno.errorcode):
        read = _reader([], fails={str(LEADER): _os_error(number)})
        answers[number] = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    gone = {errno.errorcode[number] for number, counted in answers.items() if counted == 0}
    assert gone == {"ESRCH"}
    assert answers[errno.ENOENT] == groupwatch.SightLost(HIDDEN, "FileNotFoundError", errno.ENOENT)
    assert all(
        isinstance(counted, groupwatch.SightLost) for number, counted in answers.items() if number != errno.ESRCH
    )


def test_the_answer_of_the_kernel_can_be_handed_in_like_the_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # probe= is the same kind of seam as read= and proc=; where it is given, the module's own is not asked.
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _os_error(errno.ENOENT)})
    module_wide = _Asked()
    monkeypatch.setattr(groupwatch, "_probe", module_wide)
    alive = _Alive()

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read, probe=alive)

    assert lost == groupwatch.SightLost(groupwatch.AT_HIDDEN, "FileNotFoundError", errno.ENOENT)
    assert (alive.asked, module_wide.asked) == ([LEADER], [])
    assert (groupwatch.AT_HIDDEN, groupwatch.AT_PROBE) == (HIDDEN, PROBE)


def test_the_question_to_the_kernel_is_signal_zero_to_the_pid_itself(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[int, int]] = []
    monkeypatch.setattr(groupwatch, "_POSIX", True)
    monkeypatch.setattr(groupwatch.os, "kill", lambda pid, sig: sent.append((pid, sig)))

    _REAL_PROBE(4711)

    # The pid and not the group (no minus sign): the leader is asked for, not its descendants.
    assert sent == [(4711, 0)]


@pytest.mark.parametrize("number", [errno.ESRCH, errno.EPERM])
def test_the_question_hands_on_what_the_kernel_answers(number: int, monkeypatch: pytest.MonkeyPatch) -> None:
    def kill(pid: int, sig: int) -> None:
        del pid, sig
        raise _os_error(number)

    monkeypatch.setattr(groupwatch, "_POSIX", True)
    monkeypatch.setattr(groupwatch.os, "kill", kill)

    with pytest.raises(type(_os_error(number))) as raised:
        _REAL_PROBE(4711)

    assert raised.value.errno == number


def test_where_signal_zero_is_no_question_nothing_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    # Windows: os.kill(pid, 0) would send CTRL_C_EVENT. No product child runs there, so "gone" is the answer.
    def kill(pid: int, sig: int) -> None:
        pytest.fail(f"signal {sig} was sent to {pid} on a system where it is no question")

    monkeypatch.setattr(groupwatch, "_POSIX", False)
    monkeypatch.setattr(groupwatch.os, "kill", kill)

    with pytest.raises(ProcessLookupError):
        _REAL_PROBE(4711)


def test_the_switch_for_the_question_is_read_off_the_real_system() -> None:
    # Not off groupwatch.sys, which the fixture of this module replaces.
    assert (os.name == "posix") is groupwatch._POSIX


@pytest.mark.linux
def test_the_real_kernel_knows_a_living_process_a_zombie_and_no_collected_one() -> None:
    """The question itself, asked of the kernel of this machine (python.yml runs it on Linux).

    A living process and a zombie are there; a collected child is not. That is
    what the fix rests on, and it needs no container to be measured.
    """
    if sys.platform == "win32":
        pytest.fail("this measurement needs the Linux kernel")
    true = shutil.which("true")
    assert true is not None
    _REAL_PROBE(os.getpid())
    short = subprocess.Popen([true])  # noqa: S603 - a fixed tool without an argument
    try:
        # Ended and not collected: WNOWAIT leaves the zombie where it is.
        os.waitid(os.P_PID, short.pid, os.WEXITED | os.WNOWAIT)
        _REAL_PROBE(short.pid)
    finally:
        short.wait(timeout=ANSWER_S)

    with pytest.raises(ProcessLookupError):
        _REAL_PROBE(short.pid)


def test_a_listing_that_cannot_be_read_is_a_loss_of_sight(tmp_path: Path) -> None:
    # The leader answers, the listing does not: /proc itself is not there.
    read = _reader([])
    gone = tmp_path / "no-proc"

    def leader_only(path: Path) -> str:
        return _stat(LEADER, LEADER) if path.parent.name == str(LEADER) else read(path)

    lost = groupwatch.group_size(LEADER, limit=64, proc=gone, read=leader_only)

    # The place is the listing and not the leader: the two are told apart.
    assert lost == groupwatch.SightLost(groupwatch.AT_LISTING, "FileNotFoundError", errno.ENOENT)


def test_an_entry_that_vanishes_between_the_listing_and_the_reading_is_skipped(tmp_path: Path) -> None:
    proc = _tree(tmp_path, GROUP)
    read = _reader([], fails={"102": FileNotFoundError})

    assert groupwatch.group_size(LEADER, limit=64, proc=proc, read=read) == len(GROUP) - 1


def test_an_entry_the_count_may_not_read_is_a_loss_of_sight_and_never_a_smaller_group(tmp_path: Path) -> None:
    """hidepid answers EPERM or EACCES at the stat of an entry, and a skipped entry is an uncounted member.

    A descendant that made itself undumpable (prctl, no privilege needed) is hidden from
    its own uid under hidepid, so a count that skips what it may not read would watch a
    flood of such children and see a group of one. Only a vanished entry is skippable:
    there the kernel itself says that nothing is left to count.
    """
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    denied = _os_error(errno.EPERM)
    read = _reader([], fails={"102": denied})

    lost = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    assert lost == groupwatch.SightLost(groupwatch.AT_ENTRY, "PermissionError", errno.EPERM)


def test_every_errno_at_a_member_entry_either_skips_or_loses_the_sight(tmp_path: Path) -> None:
    """The whole errno table at a member entry: the two words of a vanished one skip, a refusal is a loss.

    ENOENT and ESRCH are the race of an entry that ended between the listing and the
    reading (the listing itself proved /proc readable a moment before). EPERM and EACCES
    are a process that is there and may not be read: hidepid=noaccess for a foreign uid,
    ptrace_may_access for an undumpable one of our own. Every other error says nothing
    about the member, and a member nobody can count is a count nobody may trust.
    """
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    answers: dict[int, int | groupwatch.SightLost] = {}
    for number in sorted(errno.errorcode):
        read = _reader([], fails={"102": _os_error(number)})
        answers[number] = groupwatch.group_size(LEADER, limit=64, proc=proc, read=read)

    skipped = {errno.errorcode[number] for number, counted in answers.items() if counted == len(GROUP) - 1}
    lost = {errno.errorcode[number] for number, counted in answers.items() if isinstance(counted, groupwatch.SightLost)}
    assert {"EPERM", "EACCES"} == lost
    assert "ENOENT" in skipped
    assert "ESRCH" in skipped
    assert len(skipped) + len(lost) == len(answers), "an answer that is neither a skip nor a loss of sight"
    for number, counted in answers.items():
        if errno.errorcode[number] in lost:
            assert counted == groupwatch.SightLost(groupwatch.AT_ENTRY, type(_os_error(number)).__name__, number)


async def test_an_unreadable_member_entry_ends_the_group_under_the_real_watch(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The real count under the real watch: the line names the entry as the place the sight was lost."""
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={"101": _os_error(errno.EACCES)})
    killed, kill = _kills()

    def size(pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        return groupwatch.group_size(pgid, limit=limit, proc=proc, read=read)

    with caplog.at_level(logging.DEBUG):
        answered = await asyncio.wait_for(
            groupwatch.watch(LEADER, profile="soffice", limit=64, size=size, kill=kill), timeout=ANSWER_S
        )

    assert (answered, killed) == (groupwatch.NOT_OBSERVABLE, [LEADER])
    (record,) = caplog.records
    assert (record.lost_at, record.exc_type, record.errno) == ("entry", "PermissionError", errno.EACCES)  # pyright: ignore[reportAttributeAccessIssue]


def test_a_command_with_brackets_and_spaces_does_not_shift_the_group_field(tmp_path: Path) -> None:
    proc = _tree(tmp_path, GROUP, comm="(we ird) x")

    assert groupwatch.group_size(LEADER, limit=64, proc=proc) == len(GROUP)


def test_a_stat_without_a_group_field_is_skipped(tmp_path: Path) -> None:
    proc = _tree(tmp_path, GROUP)
    (proc / "101" / "stat").write_text("101 (python3) S\n", encoding="ascii")

    assert groupwatch.group_size(LEADER, limit=64, proc=proc) == len(GROUP) - 1


def test_on_windows_nothing_is_read_and_no_child_is_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(groupwatch, "sys", _platform("win32"))

    def never(path: Path) -> str:
        pytest.fail(f"the count read {path} on win32, where no product child runs")

    assert groupwatch.group_size(LEADER, limit=64, proc=tmp_path, read=never) == 0


def test_the_group_field_is_the_third_one_behind_the_brackets() -> None:
    # The index the module uses, read off a real shaped line (ppid 1, pgrp 100).
    assert _stat(101, 100).rpartition(")")[TAIL].split()[groupwatch.PGRP_INDEX] == "100"


# -- the watcher -------------------------------------------------------------------------


class _Counts:
    """A count the test dictates: a number, a SightLost, None, or an exception; every call recorded."""

    def __init__(self, *answers: object, repeat: object = None) -> None:
        self.answers = list(answers)
        self.repeat = repeat
        self.calls: list[int] = []

    def __call__(self, pgid: int, *, limit: int) -> int | groupwatch.SightLost | None:
        del limit
        self.calls.append(pgid)
        answer = self.answers.pop(0) if self.answers else self.repeat
        if isinstance(answer, BaseException):
            raise answer
        assert answer is None or isinstance(answer, int | groupwatch.SightLost)
        return answer


def _kills() -> tuple[list[int], Callable[[int], None]]:
    killed: list[int] = []
    return killed, killed.append


async def test_a_group_over_the_limit_is_killed_once_and_named_in_the_log(caplog: pytest.LogCaptureFixture) -> None:
    killed, kill = _kills()
    counts = _Counts(65)

    with caplog.at_level(logging.DEBUG):
        word = await groupwatch.watch(LEADER, profile="soffice", limit=64, size=counts, kill=kill)

    assert word == groupwatch.OVER_LIMIT
    assert killed == [LEADER], "the group is killed exactly once"
    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert (record.child, record.group_size, record.group_limit) == ("soffice", 65, 64)  # pyright: ignore[reportAttributeAccessIssue]


async def test_a_count_that_cannot_be_read_ends_the_group_as_well(caplog: pytest.LogCaptureFixture) -> None:
    killed, kill = _kills()

    with caplog.at_level(logging.DEBUG):
        word = await groupwatch.watch(LEADER, profile="detect", limit=64, size=_Counts(None), kill=kill)

    assert (word, killed) == (groupwatch.NOT_OBSERVABLE, [LEADER])
    (record,) = caplog.records
    assert record.levelno == logging.ERROR


@pytest.mark.parametrize("number", [errno.ESRCH, errno.EPERM])
def test_the_kill_of_the_watch_swallows_a_group_that_is_gone_and_one_nobody_may_signal(
    number: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """killpg answers EPERM where no member may be signalled; the kill is best effort, never a raise.

    A _kill_group that passed the error on would leave watch() through run_child's finally
    before reap_group runs, and the group would never be collected (quick 261223-kxs).
    """
    sent: list[tuple[int, int]] = []

    def killpg(pgid: int, sig: int) -> None:
        sent.append((pgid, sig))
        raise _os_error(number)

    monkeypatch.setattr(groupwatch.os, "killpg", killpg, raising=False)
    # signal.SIGKILL is a Linux name; the test machine may be Windows, where it does not exist.
    monkeypatch.setattr(groupwatch.signal, "SIGKILL", 9, raising=False)

    groupwatch._kill_group(LEADER)

    assert sent == [(LEADER, 9)]


async def test_a_kill_the_kernel_refuses_does_not_leave_the_watch(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The watch with its own killer, refused by the kernel: the word still comes back.

    run_child awaits that word in its finally block, in front of reap_group; an EPERM that
    left the watch would skip the reaper and report neither the intervention nor the kill.
    """

    def killpg(pgid: int, sig: int) -> None:
        del pgid, sig
        raise _os_error(errno.EPERM)

    monkeypatch.setattr(groupwatch.os, "killpg", killpg, raising=False)
    monkeypatch.setattr(groupwatch.signal, "SIGKILL", 9, raising=False)

    with caplog.at_level(logging.DEBUG):
        word = await asyncio.wait_for(
            groupwatch.watch(LEADER, profile="soffice", limit=64, size=_Counts(65)), timeout=ANSWER_S
        )

    assert word == groupwatch.OVER_LIMIT


# A path as the kernel puts it into the text of an error, with a name no log line may carry.
NAME_IN_ERROR = "akte-mueller.docx"


def _denied() -> OSError:
    return OSError(errno.EACCES, os.strerror(errno.EACCES), f"/proc/{LEADER}/{NAME_IN_ERROR}")


async def test_the_line_of_a_loss_of_sight_names_the_place_and_the_error(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The real count under the real watch: the line says where the sight was lost and at which error.

    Three red sandbox runs carried the line "child group not observable" and
    nothing else, so the error behind it had to be guessed (quick 261222-owa).
    The line names the place, the class and the number now, as three allowed
    keys; the message stays the literal it was, and the text of the error,
    which names a path, reaches neither the record nor the JSON line.
    """
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _denied()})
    killed, kill = _kills()

    def size(pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        return groupwatch.group_size(pgid, limit=limit, proc=proc, read=read)

    with caplog.at_level(logging.DEBUG):
        # A watch that takes this error for "gone" counts on for ever; the limit turns
        # that into a red test at once (measured with PermissionError in LEADER_GONE).
        word = await asyncio.wait_for(
            groupwatch.watch(LEADER, profile="soffice", limit=64, size=size, kill=kill), timeout=ANSWER_S
        )

    assert (word, killed) == (groupwatch.NOT_OBSERVABLE, [LEADER])
    (record,) = caplog.records
    assert record.msg == "child group not observable"
    assert (record.lost_at, record.exc_type, record.errno) == ("leader", "PermissionError", errno.EACCES)  # pyright: ignore[reportAttributeAccessIssue]
    line = logs.JsonFormatter().format(record)
    written = json.loads(line)
    assert {key: written[key] for key in ("child", "group_limit", "lost_at", "exc_type", "errno")} == {
        "child": "soffice",
        "group_limit": 64,
        "lost_at": "leader",
        "exc_type": "PermissionError",
        "errno": errno.EACCES,
    }
    assert NAME_IN_ERROR in str(_denied()), "the error of this test carries no path: nothing was measured"
    assert NAME_IN_ERROR not in line
    assert "/" not in line


async def test_a_lost_listing_is_named_as_the_listing_in_the_line(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # The other place: the leader answers and /proc itself cannot be listed.
    killed, kill = _kills()

    def size(pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        return groupwatch.group_size(
            pgid, limit=limit, proc=tmp_path / "no-proc", read=lambda _path: _stat(LEADER, LEADER)
        )

    with caplog.at_level(logging.DEBUG):
        word = await asyncio.wait_for(
            groupwatch.watch(LEADER, profile="render", limit=64, size=size, kill=kill), timeout=ANSWER_S
        )

    assert (word, killed) == (groupwatch.NOT_OBSERVABLE, [LEADER])
    (record,) = caplog.records
    assert (record.lost_at, record.exc_type, record.errno) == ("listing", "FileNotFoundError", errno.ENOENT)  # pyright: ignore[reportAttributeAccessIssue]


async def test_a_count_that_answers_no_number_and_names_no_error_is_a_loss_of_sight_without_a_name(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Fail closed for whatever an injected count may answer: no number is no sight.
    killed, kill = _kills()

    def size(pgid: int, *, limit: int) -> Any:
        del pgid, limit
        return "sixty"

    with caplog.at_level(logging.DEBUG):
        word = await groupwatch.watch(LEADER, profile="detect", limit=64, size=size, kill=kill)

    assert (word, killed) == (groupwatch.NOT_OBSERVABLE, [LEADER])
    (record,) = caplog.records
    assert record.msg == "child group not observable"
    assert not {"lost_at", "exc_type", "errno"} & set(vars(record))


async def test_an_exception_of_the_count_never_leaves_the_watch(caplog: pytest.LogCaptureFixture) -> None:
    killed, kill = _kills()
    counts = _Counts(RuntimeError("the count broke"))

    with caplog.at_level(logging.DEBUG):
        word = await groupwatch.watch(LEADER, profile="render", limit=64, size=counts, kill=kill)

    assert (word, killed) == (groupwatch.WATCH_FAILED, [LEADER])
    (record,) = caplog.records
    assert record.levelno == logging.ERROR
    # The line names the class of what the count raised; an error without a number names none.
    assert record.msg == "child group watch failed"
    assert (record.exc_type, record.errno) == ("RuntimeError", None)  # pyright: ignore[reportAttributeAccessIssue]


async def test_the_line_of_a_count_that_broke_names_its_error_and_never_its_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The same diagnosis as for a loss of sight (quick 261222-q5o): class and number, no text.

    "child group watch failed" used to say nothing about what broke, like
    "child group not observable" before quick 261222-owa. The text of the
    error stays out: it names a path, here one with a file name in it.
    """
    killed, kill = _kills()
    broke = OSError(errno.EMFILE, os.strerror(errno.EMFILE), f"/proc/{LEADER}/{NAME_IN_ERROR}")
    assert NAME_IN_ERROR in str(broke), "the error of this test carries no path: nothing was measured"

    with caplog.at_level(logging.DEBUG):
        word = await groupwatch.watch(LEADER, profile="render", limit=64, size=_Counts(broke), kill=kill)

    assert (word, killed) == (groupwatch.WATCH_FAILED, [LEADER])
    (record,) = caplog.records
    assert record.msg == "child group watch failed"
    assert (record.exc_type, record.errno) == ("OSError", errno.EMFILE)  # pyright: ignore[reportAttributeAccessIssue]
    line = logs.JsonFormatter().format(record)
    written = json.loads(line)
    assert {key: written[key] for key in ("child", "group_limit", "exc_type", "errno")} == {
        "child": "render",
        "group_limit": 64,
        "exc_type": "OSError",
        "errno": errno.EMFILE,
    }
    assert "lost_at" not in written, "a count that broke lost its sight nowhere: it never answered"
    assert NAME_IN_ERROR not in line
    assert "/" not in line


async def test_a_number_that_is_no_number_is_not_written_as_the_errno_of_a_broken_count(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # An exception may carry anything under the name errno; only a real number is passed on.
    class Odd(Exception):
        errno = "/proc/100/stat"

    killed, kill = _kills()

    with caplog.at_level(logging.DEBUG):
        word = await groupwatch.watch(LEADER, profile="render", limit=64, size=_Counts(Odd()), kill=kill)

    assert (word, killed) == (groupwatch.WATCH_FAILED, [LEADER])
    (record,) = caplog.records
    assert (record.exc_type, record.errno) == ("Odd", None)  # pyright: ignore[reportAttributeAccessIssue]
    assert "/" not in logs.JsonFormatter().format(record)


async def test_the_log_lines_of_the_watch_carry_nothing_but_the_six_allowed_keys(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Three keys since plan 02-26; the place and the error of a loss of sight
    # came with quick 261222-owa (lost_at, exc_type, errno).
    allowed = {"child", "group_size", "group_limit", "lost_at", "exc_type", "errno"}
    assert allowed <= set(logs.ALLOWED_EXTRA), "a key the formatter drops would never reach a log line"
    killed, kill = _kills()
    seen: set[str] = set()
    named = groupwatch.SightLost(groupwatch.AT_LEADER, "PermissionError", errno.EACCES)
    for counts in (_Counts(65), _Counts(None), _Counts(RuntimeError("x")), _Counts(named)):
        caplog.clear()
        with caplog.at_level(logging.DEBUG):
            await groupwatch.watch(LEADER, profile="soffice", limit=64, size=counts, kill=kill)
        (record,) = caplog.records
        seen |= {key for key in vars(record) if key in logs.ALLOWED_EXTRA}
        assert "/" not in str(record.msg), "a message with a path would carry a file name"
    assert seen == allowed
    assert killed == [LEADER, LEADER, LEADER, LEADER], "each of the ways out kills the group once"


async def test_a_leader_that_ended_while_its_entry_was_read_is_no_loss_of_sight_for_the_watch(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The real count under the real watch, with a leader whose entry answers ESRCH (quick 261222-owa).

    That is what the three red sandbox runs showed: a child that ended on its
    own, the line "child group not observable", and a job that failed. The
    watch has to take the 0 of such a count like any other count under the
    limit: no kill, no line, and it counts again until run_child cancels it.
    """
    proc = _tree(tmp_path, {**GROUP, **FOREIGN})
    read = _reader([], fails={str(LEADER): _os_error(errno.ESRCH)})
    killed, kill = _kills()
    counts: list[int | groupwatch.SightLost] = []
    enough = asyncio.Event()
    loop = asyncio.get_running_loop()

    def size(pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        counted = groupwatch.group_size(pgid, limit=limit, proc=proc, read=read)
        counts.append(counted)
        if len(counts) >= COUNTS_WANTED:
            loop.call_soon_threadsafe(enough.set)
        return counted

    with caplog.at_level(logging.DEBUG):
        watcher = asyncio.ensure_future(
            groupwatch.watch(LEADER, profile="precheck", limit=64, poll_s=0.01, size=size, kill=kill)
        )
        waiter = asyncio.ensure_future(enough.wait())
        await asyncio.wait({watcher, waiter}, timeout=10, return_when=asyncio.FIRST_COMPLETED)
        answered = watcher.result() if watcher.done() else None
        waiter.cancel()
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watcher

    assert answered is None, "the watch took a child that had ended for a loss of sight"
    assert killed == []
    assert counts[:COUNTS_WANTED] == [0] * COUNTS_WANTED
    assert caplog.records == []


async def test_a_watch_without_a_proc_ends_the_group_and_says_so_instead_of_counting_zero_for_ever(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The hole of quick 261222-q5o through the real watch: no /proc, a living child, and a watch that said all is well.

    The count is the real one with the real reader on a path that is not
    there. Before the fix every count was 0, so the watch neither killed nor
    wrote a line, at every poll, for as long as the child lived.
    """
    alive = _Alive()
    monkeypatch.setattr(groupwatch, "_probe", alive)
    killed, kill = _kills()
    counts: list[int | groupwatch.SightLost] = []
    enough = asyncio.Event()
    loop = asyncio.get_running_loop()

    def size(pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        counted = groupwatch.group_size(pgid, limit=limit, proc=tmp_path / "not-proc")
        counts.append(counted)
        if len(counts) >= COUNTS_WANTED:
            loop.call_soon_threadsafe(enough.set)
        return counted

    with caplog.at_level(logging.DEBUG):
        watcher = asyncio.ensure_future(
            groupwatch.watch(LEADER, profile="detect", limit=64, poll_s=0.01, size=size, kill=kill)
        )
        waiter = asyncio.ensure_future(enough.wait())
        await asyncio.wait({watcher, waiter}, timeout=ANSWER_S, return_when=asyncio.FIRST_COMPLETED)
        answered = watcher.result() if watcher.done() else None
        waiter.cancel()
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watcher

    assert answered == groupwatch.NOT_OBSERVABLE, f"the watch counted {counts} and said nothing"
    assert killed == [LEADER]
    assert len(counts) == 1, "the watch has to answer at its first count"
    (record,) = caplog.records
    assert record.msg == "child group not observable"
    assert (record.lost_at, record.exc_type, record.errno) == (HIDDEN, "FileNotFoundError", errno.ENOENT)  # pyright: ignore[reportAttributeAccessIssue]


async def test_the_first_count_comes_at_once_and_waits_for_no_tick() -> None:
    killed, kill = _kills()
    started = time.monotonic()

    word = await groupwatch.watch(LEADER, profile="render", limit=64, poll_s=3600.0, size=_Counts(65), kill=kill)

    assert (word, killed) == (groupwatch.OVER_LIMIT, [LEADER])
    assert time.monotonic() - started < 5.0, "the watch waited for its first tick"


async def test_positive_control_a_group_under_the_limit_is_counted_again_and_never_killed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    killed, kill = _kills()
    calls: list[int] = []
    enough = asyncio.Event()
    loop = asyncio.get_running_loop()

    def size(pgid: int, *, limit: int) -> int:
        del limit
        calls.append(pgid)
        if len(calls) >= COUNTS_WANTED:
            # The count runs in a worker thread of to_thread.
            loop.call_soon_threadsafe(enough.set)
        return 1

    with caplog.at_level(logging.DEBUG):
        watcher = asyncio.ensure_future(
            groupwatch.watch(LEADER, profile="render", limit=64, poll_s=0.01, size=size, kill=kill)
        )
        await asyncio.wait_for(enough.wait(), timeout=10)
        watcher.cancel()
        with pytest.raises(asyncio.CancelledError):
            await watcher

    assert len(calls) >= COUNTS_WANTED, "the watch counted once and then stopped counting"
    assert killed == []
    assert caplog.records == []


async def test_a_cancelled_watch_kills_nothing_and_is_no_failure() -> None:
    # The cancellation of run_child's finally must not look like a watch that
    # failed: CancelledError is no Exception the watch may swallow.
    killed, kill = _kills()

    def size(pgid: int, *, limit: int) -> int | None:
        del pgid, limit
        # Short on purpose: a thread of to_thread is joined at interpreter exit.
        time.sleep(0.3)
        return 1

    watcher = asyncio.ensure_future(groupwatch.watch(LEADER, profile="render", limit=64, size=size, kill=kill))
    await asyncio.sleep(0.05)
    watcher.cancel()
    with pytest.raises(asyncio.CancelledError):
        await watcher

    assert killed == []


# -- the three limits of the watcher are written down, so a later reader finds them -------


def test_the_docstring_names_its_three_limits() -> None:
    text = groupwatch.__doc__ or ""

    assert text.count("LIMIT: Grenze") == 3, "every limit of the watcher is marked in the docstring"


# -- the test helper of the container measurements, guarded here because it runs everywhere


async def test_a_second_watch_log_in_one_test_reaches_the_real_watcher(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two installs in one test: the lowered threshold has to arrive at the real watch.

    WatchLog lives in tests/test_container_groupwatch.py and only the container
    stage runs that module, so this guard sits here instead, where it runs on
    every machine: it is the defect that cost run 48959082601 its sensitivity
    control on both architectures. It needs no process, because the real watch
    takes its count and its kill as arguments. Measured against the revert:
    without _REAL_WATCH there the second install reads the already replaced
    attribute, and this test ends in a RecursionError instead of the run's
    TypeError, because the replacement now passes extra arguments on and so
    calls itself. Same cause, other symptom; the guard holds either way.
    """
    quiet = WatchLog()
    quiet.install(monkeypatch)
    sensitive = WatchLog(limit=3)
    sensitive.install(monkeypatch)
    limits: list[int] = []
    killed: list[int] = []

    def size(pgid: int, *, limit: int) -> int:
        limits.append(limit)
        return limit + 1  # one over whatever threshold arrived, so the watch ends at once

    word = await child.groupwatch.watch(4242, profile="detect", size=size, kill=killed.append)

    assert word == groupwatch.OVER_LIMIT
    assert limits == [3], "the lowered threshold did not reach the real watch"
    assert killed == [4242]
    assert sensitive.pgids == [4242]
    assert sensitive.reasons == [groupwatch.OVER_LIMIT]
    # The first replacement is out of the way; it must not see the run of the second.
    assert quiet.pgids == []
    assert quiet.reasons == []


async def test_the_threshold_zero_of_the_sensitivity_control_trips_at_the_first_count(
    tmp_path: Path,
) -> None:
    """Threshold 0: a group that still holds its leader is over it, at the very first count.

    The control (d) in tests/test_container_groupwatch.py lowers the threshold
    to 0 and no longer to the measured peak minus one. The reason is measured:
    the peak of a real soffice group stands for 3 samples of 50 ms on amd64 and
    4 on arm64 (at_peak in run 48983485693) while the watch counts every
    POLL_S = 250 ms, so in run 48971066288 the form with limit 4 against peak 5
    held on arm64 (watch=over_limit) and missed on amd64 (watch=-), from the
    same code. This guard holds the new form where it runs
    on every machine: the leader alone is the count 1, 1 is over 0, and the
    watch answers at its first count, so no poll window can decide the control.
    """
    proc = _tree(tmp_path, {LEADER: LEADER} | FOREIGN)
    reads: list[str] = []
    read = _reader(reads)
    counts: list[int | groupwatch.SightLost] = []
    killed: list[int] = []

    def size(pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        counted = groupwatch.group_size(pgid, limit=limit, proc=proc, read=read)
        counts.append(counted)
        return counted

    word = await groupwatch.watch(LEADER, profile="soffice", limit=0, size=size, kill=killed.append)

    assert word == groupwatch.OVER_LIMIT
    assert counts == [1], "the leader alone is the count 1, and the watch must answer there"
    assert killed == [LEADER]

    # The counter check of the same instrument, so that the first half is not read as a
    # property of the count: with the threshold 1 the leader alone is NOT over it, the
    # watch keeps counting and kills nothing. That is why the control takes 0, not 1.
    counts.clear()
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(
            groupwatch.watch(LEADER, profile="soffice", limit=1, size=size, kill=killed.append),
            timeout=3 * groupwatch.POLL_S,
        )

    assert len(counts) >= 2, "the watch must count again after its poll, not answer once"
    assert set(counts) == {1}, "nothing changed in the made tree, so every count is 1"
    assert killed == [LEADER], "a group under the threshold must not be killed"


async def test_the_lowered_threshold_reaches_only_the_profile_it_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WatchLog(profile=...) hands the lowered threshold to that one child and to no other.

    The sensitivity control of the container measurements lowers the threshold
    to 0 for the soffice child alone. A 0 for every child ends the pre-check
    first, and the job reads failed/damaged instead of render_failed: measured
    in run 48983485693 on amd64 and arm64. The filter is logic of the helper,
    so it is guarded here, where it runs on every machine, and not only in the
    container stage. The count is a fake that answers one over whatever
    threshold arrived, so both watches end at their first count and the
    threshold each child got is the whole measurement.
    """
    watched = WatchLog(limit=0, profile="soffice")
    watched.install(monkeypatch)
    received: list[int] = []
    killed: list[int] = []

    def size(pgid: int, *, limit: int) -> int:
        received.append(limit)
        return limit + 1

    before = await child.groupwatch.watch(11, profile="precheck", size=size, kill=killed.append)
    named = await child.groupwatch.watch(22, profile="soffice", size=size, kill=killed.append)

    assert before == groupwatch.OVER_LIMIT
    assert named == groupwatch.OVER_LIMIT
    assert received == [groupwatch.GROUP_LIMIT, 0], "the lowered threshold reached the wrong child"
    assert killed == [11, 22]
    assert watched.pgids == [11, 22]
    assert watched.reasons == [groupwatch.OVER_LIMIT, groupwatch.OVER_LIMIT]
    # Each answer with the child it was given at (quick 261222-q5o), and as one token for the line.
    assert watched.verdicts == [("precheck", groupwatch.OVER_LIMIT), ("soffice", groupwatch.OVER_LIMIT)]
    assert watched.verdict == "precheck:over_limit,soffice:over_limit"
    assert WatchLog().verdict == gw_container.DASH


# -- the sensitivity control asks for the one answer it is made for (quick 261222-q5o) ----

SENSITIVE = gw_container.SENSITIVE_PROFILE


async def test_the_answers_of_run_50609170253_pass_any_answer_and_fail_the_control_as_it_is_meant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The red sandbox run of 20.12., replayed through the helper the container control uses.

    There the pre-check child, which keeps the threshold of the product, got a
    not_observable, the job ended failed/damaged and never reached the
    renderer. The old condition of control (d), reasons != [], held on that
    run; the test turned red only two lines later, at the reason of the job.
    The condition now names the child and the word it expects.
    """
    watched = WatchLog(limit=0, profile=SENSITIVE)
    watched.install(monkeypatch)
    killed: list[int] = []
    lost = groupwatch.SightLost(groupwatch.AT_LEADER, "PermissionError", errno.EACCES)

    word = await child.groupwatch.watch(11, profile="precheck", size=_Counts(lost), kill=killed.append)

    assert word == groupwatch.NOT_OBSERVABLE
    assert watched.reasons != [], "the old condition of the control: any answer at all"
    assert watched.verdicts == [("precheck", groupwatch.NOT_OBSERVABLE)]
    assert gw_container.sensitivity_problems(watched.verdicts, SENSITIVE) == [
        "the watch answered not_observable at precheck, a child that keeps the threshold of the product",
        "the watch gave no answer at soffice, the child whose threshold is lowered",
    ]


async def test_positive_control_the_answers_of_a_green_sensitivity_run_have_no_problem(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # What runs 51004526138 (amd64) and 50503541045 (arm64) showed as watch=over_limit:
    # the children before the renderer pass, the renderer is over its threshold of 0.
    watched = WatchLog(limit=0, profile=SENSITIVE)
    watched.install(monkeypatch)
    killed: list[int] = []

    def size(pgid: int, *, limit: int) -> int:
        del pgid, limit
        return 1  # one process: under the threshold of the product, over a threshold of 0

    before = asyncio.ensure_future(child.groupwatch.watch(11, profile="precheck", size=size, kill=killed.append))
    await asyncio.sleep(0.05)
    before.cancel()
    with pytest.raises(asyncio.CancelledError):
        await before
    word = await child.groupwatch.watch(22, profile=SENSITIVE, size=size, kill=killed.append)

    assert word == groupwatch.OVER_LIMIT
    assert killed == [22]
    assert watched.verdicts == [(SENSITIVE, groupwatch.OVER_LIMIT)]
    assert gw_container.sensitivity_problems(watched.verdicts, SENSITIVE) == []


@pytest.mark.parametrize(
    ("verdicts", "problems"),
    [
        ([], ["the watch gave no answer at soffice, the child whose threshold is lowered"]),
        (
            [("soffice", "not_observable")],
            ["the watch answered not_observable at soffice, expected over_limit once"],
        ),
        (
            [("soffice", "over_limit"), ("soffice", "over_limit")],
            ["the watch answered over_limit,over_limit at soffice, expected over_limit once"],
        ),
        (
            [("precheck", "over_limit"), ("soffice", "over_limit")],
            ["the watch answered over_limit at precheck, a child that keeps the threshold of the product"],
        ),
        (
            [("soffice", "over_limit"), ("render", "watch_failed")],
            ["the watch answered watch_failed at render, a child that keeps the threshold of the product"],
        ),
    ],
    ids=["no_answer", "wrong_word", "twice", "an_answer_before", "an_answer_after"],
)
def test_every_other_shape_of_answers_is_named_with_its_child_and_its_word(
    verdicts: list[tuple[str, str]], problems: list[str]
) -> None:
    assert gw_container.sensitivity_problems(verdicts, SENSITIVE) == problems


# -- what a red test shows of the watcher: the line of the product in its report ----------


class _ReportItem:
    """Only what the hook uses of a pytest item."""

    def __init__(self) -> None:
        self.sections: list[tuple[str, str, str]] = []

    def add_report_section(self, when: str, key: str, content: str) -> None:
        self.sections.append((when, key, content))


def _around_a_test(item: _ReportItem) -> Generator[None, object, object]:
    return conftest.pytest_runtest_call(cast("pytest.Item", item))


def test_the_hook_listens_to_the_logger_of_the_watcher() -> None:
    assert groupwatch.LOGGER.name == conftest.WATCH_LOGGER


async def test_the_report_of_a_test_carries_the_line_of_a_loss_of_sight_with_its_error() -> None:
    """What pytest prints of a record is its message; the report section carries the error behind it.

    The hook is driven by hand here, with a made item: the test that runs this
    is under the same hook, but its own section would only be printed if it
    failed. That pytest prints the section of a failed test was measured once
    by hand and stands in FINDINGS.md of quick 261222-owa.
    """
    item = _ReportItem()
    before = list(groupwatch.LOGGER.handlers)
    killed, kill = _kills()
    named = groupwatch.SightLost(groupwatch.AT_LEADER, "PermissionError", errno.EACCES)

    hook = _around_a_test(item)
    next(hook)
    await groupwatch.watch(LEADER, profile="soffice", limit=64, size=_Counts(named), kill=kill)
    with pytest.raises(StopIteration):
        hook.send(None)

    ((when, key, content),) = item.sections
    assert (when, key) == ("call", conftest.WATCH_SECTION)
    written = json.loads(content)
    assert (written["msg"], written["level"]) == ("child group not observable", "error")
    assert (written["lost_at"], written["exc_type"], written["errno"]) == ("leader", "PermissionError", errno.EACCES)
    assert (written["child"], written["group_limit"]) == ("soffice", 64)
    assert killed == [LEADER]
    assert list(groupwatch.LOGGER.handlers) == before, "the hook left its handler on the logger"


async def test_the_report_carries_the_lines_of_a_test_that_raised_as_well() -> None:
    # The case the section is made for: the test body fails, and its lines are kept all the same.
    item = _ReportItem()
    before = list(groupwatch.LOGGER.handlers)
    killed, kill = _kills()

    hook = _around_a_test(item)
    next(hook)
    await groupwatch.watch(LEADER, profile="render", limit=64, size=_Counts(65), kill=kill)
    with pytest.raises(AssertionError, match="the body of the test failed"):
        hook.throw(AssertionError("the body of the test failed"))

    ((when, key, content),) = item.sections
    assert (when, key) == ("call", conftest.WATCH_SECTION)
    assert (json.loads(content)["msg"], json.loads(content)["group_size"]) == ("child group over the limit", 65)
    assert killed == [LEADER]
    assert list(groupwatch.LOGGER.handlers) == before


def test_positive_control_a_test_without_a_line_of_the_watcher_gets_no_section() -> None:
    item = _ReportItem()

    hook = _around_a_test(item)
    next(hook)
    # Below WARNING, and from another logger: neither belongs into the section.
    groupwatch.LOGGER.info("not a line of an intervention")
    logging.getLogger("pii_redaction_backend.runner.runner").error("task failed")
    with pytest.raises(StopIteration):
        hook.send(None)

    assert item.sections == []


# -- the tally of the exit measurements (quick 261222-owa), guarded where it runs everywhere


def _race_on(root: Path, fails: Mapping[str, type[OSError] | OSError] | None = None) -> gw_container.ExitRace:
    root.mkdir(exist_ok=True)
    proc = _tree(root, {**GROUP, **FOREIGN})
    return gw_container.ExitRace(proc=proc, read=_reader([], fails=fails))


def test_the_tally_notes_the_answer_of_the_leader_and_not_the_reads_of_the_listing(tmp_path: Path) -> None:
    # One count reads the leader first and then every entry of the listing, the
    # leader among them; only the first read is the one whose error decides.
    race = _race_on(tmp_path)

    assert race.size(LEADER, limit=64) == len(GROUP)
    assert race.size(LEADER, limit=64) == len(GROUP)

    assert dict(race.leader) == {gw_container.READ_OK: 2}
    assert dict(race.answers) == {gw_container.LIVE: 2}
    assert race.lost == []


def test_the_tally_tells_the_two_ways_of_gone_apart_and_calls_neither_a_loss(tmp_path: Path) -> None:
    opened_late = _race_on(tmp_path / "a", {str(LEADER): _os_error(errno.ENOENT)})
    read_late = _race_on(tmp_path / "b", {str(LEADER): _os_error(errno.ESRCH)})

    assert opened_late.size(LEADER, limit=64) == 0
    assert read_late.size(LEADER, limit=64) == 0

    assert (opened_late.fields()["enoent"], opened_late.fields()["esrch"]) == (1, 0)
    assert (read_late.fields()["enoent"], read_late.fields()["esrch"]) == (0, 1)
    for race in (opened_late, read_late):
        assert dict(race.answers) == {gw_container.GONE: 1}
        assert race.lost == []
        assert race.fields()["other"] == gw_container.DASH
    # The words the container measurement asserts on are the ones the errors really spell.
    assert gw_container.error_word(_os_error(errno.ESRCH)) == gw_container.READ_AFTER_COLLECT
    assert gw_container.error_word(_os_error(errno.ENOENT)) == gw_container.OPEN_AFTER_COLLECT
    assert gw_container.error_word(OSError("no number")) == "OSError/-"


def test_the_tally_names_a_loss_of_sight_and_the_judge_calls_it_the_finding(tmp_path: Path) -> None:
    race = _race_on(tmp_path, {str(LEADER): _denied()})
    race.size(LEADER, limit=64)
    # A second tally that saw both a living and a gone leader, so only the loss is left to say.
    for answer in (gw_container.LIVE, gw_container.GONE):
        race.answers[answer] += 1

    word = f"lost/leader/PermissionError/{errno.EACCES}"
    assert race.lost == [word]
    assert race.fields()["lost"] == f"{word}x1"
    assert race.fields()["other"] == f"PermissionError/{errno.EACCES}x1"
    assert NAME_IN_ERROR not in str(race.fields())
    assert gw_container.exit_race_problems(race, children=50, floor=20) == [
        f"a child that ended was taken for a loss of sight: {word}"
    ]


def test_an_entry_that_fails_in_the_listing_is_not_noted_as_the_leader(tmp_path: Path) -> None:
    race = _race_on(tmp_path, {"102": FileNotFoundError})

    assert race.size(LEADER, limit=64) == len(GROUP) - 1
    assert dict(race.leader) == {gw_container.READ_OK: 1}


def test_the_judge_of_the_exit_measurements_refuses_a_run_that_measured_nothing(tmp_path: Path) -> None:
    quiet = _race_on(tmp_path)

    assert gw_container.exit_race_problems(quiet, children=3, floor=20) == [
        "only 3 children ran, under the floor of 20",
        "no count saw a living leader",
        "no count saw a leader that was gone",
    ]
    quiet.answers[gw_container.LIVE] += 1
    assert gw_container.exit_race_problems(quiet, children=20, floor=20) == ["no count saw a leader that was gone"]
    # Through run_child the last one is not asked for, and only that one is dropped.
    assert gw_container.exit_race_problems(quiet, children=20, floor=20, needs_gone=False) == []
    assert gw_container.exit_race_problems(quiet, children=19, floor=20, needs_gone=False) == [
        "only 19 children ran, under the floor of 20"
    ]
    quiet.answers[gw_container.GONE] += 1
    assert gw_container.exit_race_problems(quiet, children=20, floor=20) == []


def test_the_tally_is_read_under_its_lock_for_the_barrier(tmp_path: Path) -> None:
    race = _race_on(tmp_path)

    assert race.tally(gw_container.LIVE) == 0
    race.size(LEADER, limit=64)

    assert race.tally(gw_container.LIVE) == 1
    assert race.tally(gw_container.GONE) == 0


def test_the_barrier_returns_only_once_a_count_has_answered(tmp_path: Path) -> None:
    # The barrier of quick 261223-erx: the container measurement holds its
    # leader alive until a count of the thread saw it, so the positive control
    # "a count saw a living leader" never hangs on the tempo of the runner.
    # Here the one count comes late, and the barrier must wait for it.
    race = _race_on(tmp_path)

    def late_count() -> None:
        time.sleep(0.25)
        race.size(LEADER, limit=64)

    thread = threading.Thread(target=late_count)
    thread.start()
    try:
        waited_ms = gw_container._until_seen(race, gw_container.LIVE, deadline_s=5.0)
        seen = race.tally(gw_container.LIVE)
    finally:
        thread.join(timeout=5.0)

    assert seen == 1, "the barrier came back before any count had answered"
    assert waited_ms >= 100, f"the barrier waited {waited_ms}ms, under the 250ms the count took"


def test_the_barrier_gives_up_at_its_deadline_and_names_the_missing_answer(tmp_path: Path) -> None:
    quiet = _race_on(tmp_path)

    with pytest.raises(AssertionError, match="no count answered live"):
        gw_container._until_seen(quiet, gw_container.LIVE, deadline_s=0.05)


def test_the_red_arm64_run_is_the_missed_window_and_no_path_of_the_entry_fix(tmp_path: Path) -> None:
    """Sandbox run 51309656625 (arm64): children=137 counts=112620 live=0 gone=112620 lost=-.

    The same picture, made deterministically with the real count: every count
    runs only once the leader is collected, as on a runner whose counting
    thread never got the life of one short child. Every answer is then the
    honest gone, nothing is lost, and the judge names exactly the one missing
    positive control, in the words of the red run. The paths that quick
    261223-kxs touched cannot have made that run: a PermissionError at a
    member entry stands in lost (AT_ENTRY), and lost was empty there.
    """
    beside = _race_on(tmp_path / "beside", {str(LEADER): _os_error(errno.ENOENT)})
    for _ in range(137):
        assert beside.size(LEADER, limit=64) == 0
    assert dict(beside.answers) == {gw_container.GONE: 137}
    assert beside.fields()["lost"] == gw_container.DASH
    assert beside.fields()["enoent"] == 137
    assert gw_container.exit_race_problems(beside, children=137, floor=gw_container.EXIT_RACE_FLOOR) == [
        "no count saw a living leader"
    ]

    entry = _race_on(tmp_path / "kxs", {"101": _os_error(errno.EACCES)})
    counted = entry.size(LEADER, limit=64)
    assert isinstance(counted, groupwatch.SightLost)
    assert entry.lost == [f"lost/entry/PermissionError/{errno.EACCES}"]


def test_the_state_of_a_stat_line_is_read_behind_the_command() -> None:
    assert gw_container._state(_stat(101, 100).encode("ascii")) == "S"
    assert gw_container._state(b"7 ((we ird) Z) Z 1 7 7 0 -1\n") == "Z"


def test_a_loss_of_sight_is_one_token_in_a_measure_line() -> None:
    named = groupwatch.SightLost(groupwatch.AT_LISTING, "FileNotFoundError", errno.ENOENT)
    unnamed = groupwatch.SightLost(groupwatch.AT_LEADER, "OSError", None)

    assert gw_container.lost_word(named) == "lost/listing/FileNotFoundError/2"
    assert gw_container.lost_word(unnamed) == "lost/leader/OSError/-"
    assert " " not in gw_container.lost_word(named)


# -- the words of the measurement l_02_01_exit_hidden (quick 261222-q5o), guarded where it runs everywhere


def test_the_answer_of_the_kernel_is_one_token_in_a_measure_line(monkeypatch: pytest.MonkeyPatch) -> None:
    # Through the question of the module, which the fixture answers with "gone" unless the test says otherwise.
    assert gw_container._asked(LEADER) == gw_container.READ_AFTER_COLLECT == "ProcessLookupError/3"
    monkeypatch.setattr(groupwatch, "_probe", _Alive())
    assert gw_container._asked(LEADER) == gw_container.THERE
    monkeypatch.setattr(groupwatch, "_probe", _Asked(errno.EPERM))
    assert gw_container._asked(LEADER) == f"PermissionError/{errno.EPERM}"


def test_the_word_the_measurement_expects_for_a_hidden_leader_is_the_one_the_count_gives(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # HIDDEN_WORD is asserted in the container only; here it is held against the real count, so a
    # renamed place or class turns this test red and not the first sandbox run.
    monkeypatch.setattr(groupwatch, "_probe", _Alive())
    blind = tmp_path / "not-proc"
    blind.mkdir()

    counted = groupwatch.group_size(LEADER, limit=64, proc=blind)

    assert gw_container._count_word(counted) == gw_container.HIDDEN_WORD
    assert gw_container._count_word(3) == 3
