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

The state in front of the fix was measured first, by this module at fe88d9b
(keys l_02_19_before_<profile> and l_02_19_unix_send_before, section
l_02_19_measure of 02-MEASUREMENTS.json): a fix without a measured gap would
only be claimed. The two tests that asserted that state are replaced here by
their counterparts; the evidence lives in the measured values of that run.

The state after the fix (sandbox/seccomp.py: masked family comparison, sendto
with a destination, sendmsg and sendmmsg refused):

    l_02_19_after_<profile>      every section of the answer and the counts of the
                                 canary: EACCES for every family and way, 0 datagrams
    l_02_19_unix_send_after      the AF_UNIX section of every profile: what the lock costs
    l_02_19_control_no_seccomp   the positive control: the same probe through
                                 jail_layers.py layers landlock (rlimits and Landlock,
                                 no seccomp); the socket comes into being, the datagrams arrive
    l_02_19_product_soffice      gate: a real corpus file through the product path
    l_02_19_product_detect       gate: the detect work in the product jail of detect
    l_02_19_masked_audit         the classification of every argument comparison of
                                 the filter (test_seccomp.py) as lines of the job log

Lines in the job log:

    AR-MEASURE ar=L-02-19 key=l_02_19_after_<p> profile=<p> machine=<m> inet_plain=<word>
        inet_plain_fd=<n> inet_upper=<word> ... send_target=<word> sendto=<word> sendto_bytes=<n>
        sendmsg=<word> ... unix_socketpair=<word> ... canary_datagrams=<n> canary_bytes=<n>
    AR-MEASURE ar=L-02-19 key=l_02_19_unix_send_after profile=<p> unix_socket=<word>
        unix_socketpair=<word> unix_send=<word> unix_send_bytes=<n> unix_sendto_no_address=<word>
        unix_sendto_no_address_bytes=<n> unix_sendmsg=<word> unix_sendmsg_bytes=<n> unix_received=<n>
    AR-MEASURE ar=L-02-19 key=l_02_19_control_no_seccomp profile=soffice exit=<n> ... canary_datagrams=<n>
        canary_bytes=<n>
    AR-MEASURE ar=L-02-19 key=l_02_19_product_soffice doc=<name> result=<word> reason=<word|->
        soffice=<word> pages=<n> left=<n> zombies=<n> heartbeat_ms=<n> ms=<n>
    AR-MEASURE ar=L-02-19 key=l_02_19_product_detect result=<word> exit=<n|-> ok=<true|false>
        tail=<word> zombies=<n> heartbeat_ms=<n> ms=<n>
    AR-MEASURE ar=L-02-19 key=l_02_19_masked_audit call=<name> arg=<n> class=<masked|fail_closed>
        reason=<words> escapes=<n> holds=<true|false>
"""

import asyncio
import contextlib
import errno
import json
import os
import socket
import sys
import threading
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.sandbox import seccomp
from pii_redaction_backend.sandbox.jail import jail_argv
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper, reap_group
from pii_redaction_backend.workers import child
from tests import product_path
from tests import test_container_soffice as diag
from tests.conftest import record_measurement
from tests.test_container_ar_risks import DASH, HEARTBEAT, _heartbeat, measure_line
from tests.test_container_corpus import RealCorpus, WatchedConvert, leftovers, load_real_corpus
from tests.test_container_signals import _corpus_docx, _detect_work
from tests.test_jail_container import settled_zombies
from tests.test_seccomp import WINDOW_CEILING, WINDOW_PGID, FakeSeccomp, masked_or_fail_closed_rows

pytestmark = [pytest.mark.container, pytest.mark.linux]

MEASURE: Final = "L-02-19"
RAW_SOCKET: Final = Path(__file__).with_name("probes") / "raw_socket.py"
LAYERS: Final = Path(__file__).with_name("jail_layers.py")
# Job ids of this module, above the ranges of every other container module.
SOFFICE_JOB: Final = 990_980
# The profile of the positive control: the one with the most Landlock rules.
CONTROL_PROFILE: Final = "soffice"
CONTROL_TIMEOUT_S: Final = 60.0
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


# -- the state after the fix ---------------------------------------------------------------------


# One run per profile serves the measurement of every family and way and the AF_UNIX section.
_AFTER: dict[str, Run] = {}


async def _after(profile: str, folder: Path, capsys: pytest.CaptureFixture[str]) -> Run:
    """The run of profile under the filter of plan 02-40; recorded and logged once."""
    if profile in _AFTER:
        return _AFTER[profile]
    run = await run_probe(profile, folder)
    key = f"l_02_19_after_{profile}"
    fields: dict[str, object] = {
        "key": key,
        "profile": profile,
        **probe_fields(run.answer),
        "canary_datagrams": run.got[0],
        "canary_bytes": run.got[1],
    }
    _say(capsys, measure_line(MEASURE, fields))
    record_measurement(key, {**fields, **_sections(run)})
    _AFTER[profile] = run
    return run


def _sections(run: Run) -> dict[str, object]:
    return {
        "sockets": run.answer["sockets"],
        "send": run.answer["send"],
        "unix": run.answer["unix"],
        "canary_before": list(run.mark),
        "canary_after": list(run.after),
        "payload_len": run.answer["payload_len"],
    }


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_l_02_19_after_every_family_and_every_addressed_way_is_refused(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """T-02-67 and T-02-68 closed: EACCES for every family in both variants and for every way, 0 datagrams."""
    run = await _after(profile, tmp_path, capsys)
    answer = run.answer
    line = measure_line(MEASURE, {"key": f"l_02_19_after_{profile}", **probe_fields(answer)})
    sockets = {
        f"{family}_{variant}": answer["sockets"][family][variant]["word"]
        for family in FAMILY_NAMES
        for variant in VARIANT_NAMES
    }

    assert answer["machine"] in MACHINES, line
    assert sockets == dict.fromkeys(sockets, EACCES), line
    assert open_sockets(answer) == [], line
    # No IPv4 socket is left to send through; the filter answers before it looks at the descriptor.
    assert answer["send"]["target"] == "unix_fallback", line
    assert send_words(answer) == dict.fromkeys(SEND_WAYS, EACCES), line
    # Counted outside the jail: nothing arrived, for the whole quiet time.
    assert run.got == (0, 0), line
    # AF_UNIX stays: LibreOffice binds its own Unix socket.
    assert answer["unix"]["socket"]["word"] == OK, line
    assert answer["unix"]["socketpair"]["word"] == OK, line


async def test_l_02_19_unix_send_after(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """What the lock costs a child on AF_UNIX: sendmsg is refused, send and sendto without an address stay."""
    measured: dict[str, dict[str, object]] = {}
    lines = []
    for profile in sorted(PROFILES):
        folder = tmp_path / profile
        folder.mkdir()
        run = await _after(profile, folder, capsys)
        fields = unix_fields(run.answer)
        measured[profile] = fields
        lines.append(measure_line(MEASURE, {"key": "l_02_19_unix_send_after", "profile": profile, **fields}))
    _say(capsys, *lines)
    record_measurement("l_02_19_unix_send_after", measured)
    report = "\n".join(lines)

    for fields in measured.values():
        assert fields["unix_socket"] == OK, report
        assert fields["unix_socketpair"] == OK, report
        assert fields["unix_send"] == OK, report
        assert fields["unix_sendto_no_address"] == OK, report
        assert fields["unix_sendmsg"] == EACCES, report
        # Two of three arrived on the other end of the pair, the refused one did not.
        assert fields["unix_received"] == 2 * PAYLOAD_LEN, report


async def _without_seccomp(profile: str, args: list[str], folder: Path) -> int:
    """jail_layers.py layers landlock: rlimits, no_new_privs and Landlock of profile, no seccomp."""
    product = jail_argv(profile, args, write=(str(folder),))
    command = [sys.executable, "-I", str(LAYERS), "layers", "landlock", *product[4:]]
    process = await asyncio.create_subprocess_exec(
        *command,
        cwd=folder,
        env=child.child_env(profile=profile),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    try:
        _, err = await asyncio.wait_for(process.communicate(), timeout=CONTROL_TIMEOUT_S)
    finally:
        reap_group(process.pid)
    code = process.returncode
    if code != 0:
        tail = child.diagnostic_tail(err, child.TAIL_LINES) or DASH
        pytest.fail(f"the control without seccomp ended with exit {code}: {tail}")
    return code


async def test_l_02_19_control_no_seccomp(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The positive control: the same probe and canary without the filter, so a green run cannot be blind.

    rlimits and Landlock of the soffice profile stay; only seccomp is left out.
    The socket with upper bits comes into being and the canary counts the datagrams.
    """
    with running_udp_canary() as canary:
        mark = canary.snapshot()
        out = tmp_path / "raw_socket.json"
        args = [sys.executable, "-I", str(RAW_SOCKET), str(out), str(canary.port), str(PAYLOAD_LEN)]
        code = await _without_seccomp(CONTROL_PROFILE, args, tmp_path)
        answer = json.loads(out.read_text(encoding="utf-8"))
        announced = sum(1 for word in send_words(answer).values() if word == OK)
        got = await asyncio.to_thread(wait_for_datagrams, canary, mark, announced, DELIVERY_S if announced else QUIET_S)
    fields: dict[str, object] = {
        "key": "l_02_19_control_no_seccomp",
        "profile": CONTROL_PROFILE,
        "exit": code,
        **probe_fields(answer),
        "canary_datagrams": got[0],
        "canary_bytes": got[1],
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_19_control_no_seccomp", fields)

    assert "inet_upper" in open_sockets(answer), line
    assert send_words(answer) == dict.fromkeys(SEND_WAYS, OK), line
    assert got == (len(SEND_WAYS), len(SEND_WAYS) * PAYLOAD_LEN), line


# -- the two product gates -----------------------------------------------------------------------


@pytest.fixture(scope="module")
def corpus() -> RealCorpus:
    """Both mounted folders; fails loudly where sandbox.yml did not mount them."""
    return load_real_corpus(os.environ)


async def test_l_02_19_product_soffice(tmp_path: Path, capsys: pytest.CaptureFixture[str], corpus: RealCorpus) -> None:
    """A gate, not a measurement: does the new filter refuse anything LibreOffice needs?

    Fails this one, the lock is narrowed (sendmsg out of SEND_SYSCALLS, a
    residual of its own), never the gate lowered; the owner decides (plan 02-40, Task 3).
    """
    assert become_subreaper()
    source = _corpus_docx(corpus)
    watched = WatchedConvert()
    run = await product_path.run_product(source, SOFFICE_JOB, tmp_path / "product", watched)
    left = leftovers(SOFFICE_JOB)
    zombies = await asyncio.to_thread(settled_zombies)
    beat, beat_ms = await asyncio.to_thread(_heartbeat)
    fields: dict[str, object] = {
        "key": "l_02_19_product_soffice",
        "doc": source.name,
        "result": run.result,
        "reason": run.reason or DASH,
        "soffice": watched.end or DASH,
        "pages": run.pages,
        "left": len(left),
        "zombies": len(zombies),
        "heartbeat_ms": beat_ms,
        "ms": run.ms,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_19_product_soffice", fields)

    assert run.result in {"review", "confirm"}, line
    assert watched.end == "pdf", line
    assert left == [], line
    assert zombies == [], line
    assert beat == HEARTBEAT, line


async def test_l_02_19_product_detect(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The same gate for the heaviest child: the detect work in the product jail of detect."""
    assert become_subreaper()
    models = Path(os.environ.get("PII_MODELS", "/models"))
    work = _detect_work(tmp_path, models)
    out = tmp_path / "detect"
    out.mkdir()
    started = time.monotonic()
    command = jail_argv("detect", work.argv(out), read=work.read, write=(str(out),))
    result = await diag._run_work(command, "detect", diag.DETECT_TIMEOUT_S, work.trace(out))
    ms = round((time.monotonic() - started) * 1000)
    zombies = await asyncio.to_thread(settled_zombies)
    beat, beat_ms = await asyncio.to_thread(_heartbeat)
    fields: dict[str, object] = {
        "key": "l_02_19_product_detect",
        "result": result["result"],
        "exit": result["exit"],
        "ok": result["ok"],
        "tail": result["tail"] or DASH,
        "zombies": len(zombies),
        "heartbeat_ms": beat_ms,
        "ms": ms,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_19_product_detect", fields)

    assert result["ok"], line
    assert zombies == [], line
    assert beat == HEARTBEAT, line


# -- the classification of every argument comparison ---------------------------------------------


async def test_l_02_19_masked_audit(capsys: pytest.CaptureFixture[str]) -> None:
    """The table of test_every_argument_comparison_is_masked_or_fail_closed as lines of the job log.

    The rules come from the filter code of this image (install_network_denylist
    into the recording stand-in, deny_connect as every profile has it), so the
    cross check stands in the CI protocol next to the measurements.
    """
    fake = FakeSeccomp()
    seccomp.install_network_denylist(fake, deny_connect=True, pgid=WINDOW_PGID, ceiling=WINDOW_CEILING)
    rows = masked_or_fail_closed_rows(fake)
    lines = [measure_line(MEASURE, {"key": "l_02_19_masked_audit", **row}) for row in rows]
    _say(capsys, *lines)
    record_measurement("l_02_19_masked_audit", rows)
    report = "\n".join(lines)

    assert rows, report
    assert all(row["holds"] for row in rows), report
