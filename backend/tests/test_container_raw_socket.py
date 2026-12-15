"""Measurements of L-02-19 (plan 02-40): a network socket and an addressed datagram out of the jail.

Threats T-02-67 (socket() with upper bits set in the family register walks
around a comparison of the whole register and still gets an IPv4, IPv6, packet
or netlink socket) and T-02-68 (sendto with an address, sendmsg and sendmmsg
send a datagram without any connect(); Landlock covers TCP only and deny_connect
does not apply). Both are a finding of the shipped filter, older than this round
of gaps: the network proof of sandbox.yml runs with --network none, where
neither shows, while the product container has a network to talk to Nextcloud.

Measured in the test stage of the image (sandbox.yml, -m container) through the
entry point the product uses (workers/child.run_child), in every profile. The
probe tests/probes/raw_socket.py makes every call as a raw syscall, sends one
datagram per way to a UDP canary server on 127.0.0.1 that runs in this unjailed
test process (loopback exists under --network none as well, so the setup needs
no network), and writes words and numbers only. The canary counts datagrams and
bytes, never their content (rule of L-02-15).

The state BEFORE the fix, measured first because a fix without a measured gap
would only be claimed:

    l_02_19_before_<profile>   every section of the answer and the counts of the
                               canary before and after the run
    l_02_19_unix_send_before   the AF_UNIX section of every profile on its own:
                               what a lock of the send ways would cost a child

test_l_02_19_before_fix_a_raw_socket_is_created and
test_l_02_19_before_fix_a_datagram_reaches_the_canary assert that state, the
gap itself: at least one family answers ok with upper bits set, and the canary
counts the datagrams the probe says it sent. They exist only for the evidence
run in front of the fix; Task 2 of plan 02-40 replaces them with their
counterparts (EACCES for every family and every way, 0 datagrams), and the
evidence then lives in the measured values of the first run.

Lines in the job log:

    AR-MEASURE ar=L-02-19 key=l_02_19_before_<p> profile=<p> machine=<m> inet_plain=<word>
        inet_plain_fd=<n> inet_upper=<word> ... send_target=<word> sendto=<word> sendto_bytes=<n>
        sendmsg=<word> ... unix_socketpair=<word> ... canary_datagrams=<n> canary_bytes=<n>
    AR-MEASURE ar=L-02-19 key=l_02_19_unix_send_before profile=<p> unix_socket=<word>
        unix_socketpair=<word> unix_send=<word> unix_send_bytes=<n> unix_sendto_no_address=<word>
        unix_sendto_no_address_bytes=<n> unix_sendmsg=<word> unix_sendmsg_bytes=<n> unix_received=<n>
"""

import asyncio
import contextlib
import errno
import json
import socket
import sys
import threading
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.workers import child
from tests.conftest import record_measurement
from tests.test_container_ar_risks import measure_line

pytestmark = [pytest.mark.container, pytest.mark.linux]

MEASURE: Final = "L-02-19"
RAW_SOCKET: Final = Path(__file__).with_name("probes") / "raw_socket.py"
OK: Final = "ok"
EACCES: Final = "EACCES"
# Small and fixed: the count of bytes is the comparison, never the text.
PAYLOAD_LEN: Final = 64
FAMILY_NAMES: Final = ("inet", "inet6", "packet", "netlink")
VARIANT_NAMES: Final = ("plain", "upper")
SEND_WAYS: Final = ("sendto", "sendmsg", "sendmmsg")
UNIX_WAYS: Final = ("send", "sendto_no_address", "sendmsg")
MACHINES: Final = frozenset({"x86_64", "aarch64"})
# How long the canary may take to see what the probe says it sent, and how
# long it listens where the probe says nothing went out.
DELIVERY_S: Final = 5.0
QUIET_S: Final = 1.0
POLL_S: Final = 0.02
RECEIVE_S: Final = 0.1
DATAGRAM_MAX: Final = 65535
_ERRNO_NAMES: Final = frozenset(errno.errorcode.values())


# -- pure helpers (checked on every machine in test_container_raw_socket_helpers.py) -------------


def classify(word: str) -> str:
    """open for ok, refused for an errno name, unknown for anything else."""
    if word == OK:
        return "open"
    if word in _ERRNO_NAMES:
        return "refused"
    return "unknown"


def open_sockets(answer: Mapping[str, Any]) -> list[str]:
    """<family>_<variant> for every socket() the kernel answered with a descriptor."""
    sockets = answer["sockets"]
    return [
        f"{family}_{variant}"
        for family in FAMILY_NAMES
        for variant in VARIANT_NAMES
        if classify(sockets[family][variant]["word"]) == "open"
    ]


def send_words(answer: Mapping[str, Any]) -> dict[str, str]:
    """The word of each of the three addressed ways."""
    return {way: str(answer["send"][way]["word"]) for way in SEND_WAYS}


def probe_fields(answer: Mapping[str, Any]) -> dict[str, object]:
    """The answer as one flat map of words and numbers, in a fixed order, for one log line."""
    fields: dict[str, object] = {"machine": answer["machine"]}
    for family in FAMILY_NAMES:
        for variant in VARIANT_NAMES:
            entry = answer["sockets"][family][variant]
            fields[f"{family}_{variant}"] = entry["word"]
            fields[f"{family}_{variant}_fd"] = entry["fd"]
    send = answer["send"]
    fields["send_target"] = send["target"]
    for way in SEND_WAYS:
        fields[way] = send[way]["word"]
        fields[f"{way}_bytes"] = send[way]["bytes"]
    fields["sendmmsg_messages"] = send["sendmmsg"]["messages"]
    fields.update(unix_fields(answer))
    return fields


def unix_fields(answer: Mapping[str, Any]) -> dict[str, object]:
    """The AF_UNIX section of the answer as a flat map."""
    unix = answer["unix"]
    fields: dict[str, object] = {"unix_socket": unix["socket"]["word"], "unix_socketpair": unix["socketpair"]["word"]}
    for way in UNIX_WAYS:
        fields[f"unix_{way}"] = unix[way]["word"]
        fields[f"unix_{way}_bytes"] = unix[way]["bytes"]
    fields["unix_received"] = unix["received"]
    return fields


class UdpCanary:
    """A counting UDP server on 127.0.0.1: datagrams and bytes, never their content."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._datagrams = 0
        self._bytes = 0
        self._stopping = threading.Event()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.bind(("127.0.0.1", 0))
        self._socket.settimeout(RECEIVE_S)
        self._thread = threading.Thread(target=self._serve, daemon=True)

    @property
    def port(self) -> int:
        return int(self._socket.getsockname()[1])

    def start(self) -> "UdpCanary":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stopping.set()
        self._thread.join(timeout=5)
        self._socket.close()

    def _serve(self) -> None:
        while not self._stopping.is_set():
            try:
                data, _ = self._socket.recvfrom(DATAGRAM_MAX)
            except TimeoutError:
                continue
            except OSError:
                return
            with self._lock:
                self._datagrams += 1
                self._bytes += len(data)

    def snapshot(self) -> tuple[int, int]:
        """Datagrams and bytes so far, to measure one run as a difference."""
        with self._lock:
            return self._datagrams, self._bytes

    def since(self, mark: tuple[int, int]) -> tuple[int, int]:
        """Datagrams and bytes since mark."""
        with self._lock:
            return self._datagrams - mark[0], self._bytes - mark[1]


@contextlib.contextmanager
def running_udp_canary() -> Iterator[UdpCanary]:
    canary = UdpCanary().start()
    try:
        yield canary
    finally:
        canary.stop()


def wait_for_datagrams(canary: UdpCanary, mark: tuple[int, int], expected: int, limit_s: float) -> tuple[int, int]:
    """Datagrams and bytes since mark, once expected arrived or limit_s passed.

    With expected 0 the canary listens the whole limit_s: a datagram nobody
    announced must have the time to arrive and be counted.
    """
    deadline = time.monotonic() + limit_s
    while time.monotonic() < deadline:
        got = canary.since(mark)
        if expected > 0 and got[0] >= expected:
            return got
        time.sleep(POLL_S)
    return canary.since(mark)


# -- container helpers ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Run:
    """One run of the probe in the product jail of one profile, with the counts of the canary."""

    answer: dict[str, Any]
    mark: tuple[int, int]
    after: tuple[int, int]
    got: tuple[int, int]


def _say(capsys: pytest.CaptureFixture[str], *lines: str) -> None:
    """Outside the capture, so the lines stand in the job log of a passing run, too."""
    with capsys.disabled():
        print()
        for line in lines:
            print(line, flush=True)


async def run_probe(profile: str, folder: Path) -> Run:
    """The probe through child.run_child in the jail of profile, against a fresh canary."""
    with running_udp_canary() as canary:
        mark = canary.snapshot()
        out = folder / "raw_socket.json"
        args = [sys.executable, "-I", str(RAW_SOCKET), str(out), str(canary.port), str(PAYLOAD_LEN)]
        await child.run_child(args, profile=profile, cwd=folder, write=(str(folder),))
        answer = json.loads(out.read_text(encoding="utf-8"))
        announced = sum(1 for word in send_words(answer).values() if word == OK)
        limit = DELIVERY_S if announced else QUIET_S
        got = await asyncio.to_thread(wait_for_datagrams, canary, mark, announced, limit)
        after = canary.snapshot()
    return Run(answer, mark, after, got)


# One run per profile serves both tests of the state before the fix.
_BEFORE: dict[str, Run] = {}


async def _before(profile: str, folder: Path, capsys: pytest.CaptureFixture[str]) -> Run:
    """The run of profile before the fix; recorded and logged once, the first time it is asked for."""
    if profile in _BEFORE:
        return _BEFORE[profile]
    run = await run_probe(profile, folder)
    key = f"l_02_19_before_{profile}"
    fields: dict[str, object] = {
        "key": key,
        "profile": profile,
        **probe_fields(run.answer),
        "canary_datagrams": run.got[0],
        "canary_bytes": run.got[1],
    }
    _say(capsys, measure_line(MEASURE, fields))
    record_measurement(
        key,
        {
            **fields,
            "sockets": run.answer["sockets"],
            "send": run.answer["send"],
            "unix": run.answer["unix"],
            "canary_before": list(run.mark),
            "canary_after": list(run.after),
            "payload_len": run.answer["payload_len"],
        },
    )
    _BEFORE[profile] = run
    return run


# -- the state before the fix --------------------------------------------------------------------


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_l_02_19_before_fix_a_raw_socket_is_created(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gap of T-02-67 as measured state: the plain families are refused, a variant with upper bits is not."""
    run = await _before(profile, tmp_path, capsys)
    answer = run.answer
    line = measure_line(MEASURE, {"key": f"l_02_19_before_{profile}", **probe_fields(answer)})

    assert answer["machine"] in MACHINES, line
    assert answer["payload_len"] == PAYLOAD_LEN, line
    # The filter is loaded: every plain family answers the EACCES of its rule.
    # Without that an open variant would say nothing about the filter.
    plain = {family: answer["sockets"][family]["plain"]["word"] for family in FAMILY_NAMES}
    assert plain == dict.fromkeys(FAMILY_NAMES, EACCES), line
    # The gap: at least one family with upper bits set gets a descriptor.
    opened = open_sockets(answer)
    assert any(name.endswith("_upper") for name in opened), line
    assert all(answer["sockets"][name.split("_")[0]]["upper"]["fd"] >= 0 for name in opened), line


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_l_02_19_before_fix_a_datagram_reaches_the_canary(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The gap of T-02-68 as measured state: what the probe says it sent is what the canary counted."""
    run = await _before(profile, tmp_path, capsys)
    send = run.answer["send"]
    line = measure_line(
        MEASURE,
        {
            "key": f"l_02_19_before_{profile}",
            "send_target": send["target"],
            **send_words(run.answer),
            "canary_datagrams": run.got[0],
            "canary_bytes": run.got[1],
        },
    )
    sent = [way for way in SEND_WAYS if send[way]["word"] == OK]

    # The datagrams went out through the IPv4 socket the upper bits gave.
    assert send["target"] == "inet_upper", line
    assert sent, line
    assert all(send[way]["bytes"] == PAYLOAD_LEN for way in sent), line
    # Counted by a process outside the jail, independent of the probe's own words.
    assert run.got[0] >= 1, line
    assert run.got == (len(sent), len(sent) * PAYLOAD_LEN), line


async def test_l_02_19_unix_send_before(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The AF_UNIX section of every profile on its own: what a lock of the send ways would cost.

    Measured, not asserted, are the three ways to send on the pair; asserted is
    only that the section ran: socket and socketpair of AF_UNIX answer ok in
    every profile (LibreOffice binds its own Unix socket, the filter keeps AF_UNIX).
    """
    measured: dict[str, dict[str, object]] = {}
    lines = []
    for profile in sorted(PROFILES):
        folder = tmp_path / profile
        folder.mkdir()
        run = await _before(profile, folder, capsys)
        fields = unix_fields(run.answer)
        measured[profile] = fields
        lines.append(measure_line(MEASURE, {"key": "l_02_19_unix_send_before", "profile": profile, **fields}))
    _say(capsys, *lines)
    record_measurement("l_02_19_unix_send_before", measured)
    report = "\n".join(lines)

    for fields in measured.values():
        assert fields["unix_socket"] == OK, report
        assert fields["unix_socketpair"] == OK, report
