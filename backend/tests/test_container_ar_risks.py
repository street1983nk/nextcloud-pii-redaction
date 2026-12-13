"""Measurements for the accepted risks AR-02-01, AR-02-02, AR-02-03, AR-02-09, AR-02-17 (quick 261129-ocx, plan 02-29).

Owner rule 29.11.2026, "Risiko immer nachgehen": a risk goes to the owner for
acceptance only with a measured value. 02-ACCEPTED-RISKS.md has "Messwert fehlt"
in these four; this module measures them in the test stage of the image
(sandbox.yml, -m container) beside the real server (PID 1) and frpc, through
the jail entry point the product uses (child.run_child). The product files are
unchanged; every value goes to the job log as one AR-MEASURE line and to
tests/out/measurements.json (the artifact sandbox.yml uploads already).

AR-02-03, signals. The probe tests/probes/signals.py runs in the jail of every
profile and sends signal 0 to the server (PID 1) and to frpc, and SIGTERM only
to a decoy (/bin/sleep) this test started itself. Signal 0 asks and delivers
nothing, so neither the server nor frpc is ever touched. Positive controls: the
same three signal 0 from this unjailed process of the same uid answer ok, and
the probe's kill(own pid, 0) answers ok. Asserted from Landlock ABI 6 on
(SCOPE_SIGNAL): EPERM for all three, the decoy alive. Below ABI 6 only measured.

AR-02-01, fork flood. tests/probes/fork_flood.py forks FLOOD_LIMIT sleeping
children in the jail of soffice and of detect (hard cap 2000 in the probe), the
wall clock FLOOD_TIMEOUT_S of run_child ends it with the group kill. Measured:
the peak of the group from /proc (independent of the probe's own count), the
heartbeat of the server during the flood, the time to the end. Asserted: the
flood ran, the group is empty, no zombie, the heartbeat answered. Variant
setsid: ESCAPE_CHILDREN children try setsid() before they sleep. In run
46288391893 (794f015) all three of each profile outlived the group kill on
amd64 and arm64; since quick 261129-rgg the seccomp filter of every profile
refuses setsid() and setpgid() with EPERM. Asserted: a check child of the probe
got EPERM for both, no child outlived the group kill (escaped=0). The test
still ends any survivor itself (SIGKILL only to a pid that is its own child and
leads its own group, then waitpid), so no later test sees one.

AR-02-09, exit 71. Landlock is offered (ABI > 0) and the rule for a read path
cannot be built: the path lies below a folder of mode 000, so open(O_PATH) in
landlock._add_paths fails with EACCES, restrict() raises, and the jail ends with
exit 71 before the command starts. Test code only: the read path goes in
through the read argument of run_child, no product switch. Positive control:
the same call with the folder readable runs /bin/true. Then the product path
(tests/product_path.py) with that read path added to every child: ChildFailed(71)
-> failed/protection_broken (L-02-09, plan 02-31; render_failed before) -> the
real probe.mark_jail_failed -> probe in state jail failed -> GET /status of the
real route (api/status.py, in this process) says jail failed -> one log line
"jail layer failed" with no path. The probe state of this process is replaced
for the test (monkeypatch) and restored after it; the server (PID 1) keeps
jail ok, which the test asks it as well.

AR-02-02, fail closed without a layer (L-02-02, owner 2026-12-11, replaces
D-02-11). The probe of this process is isolated (monkeypatch on probe._STATE)
and asked three times: the real host first, so the positive control is worth
something; then with seccomp_available=lambda: False, which is the only
difference; then the real host again. On the state without seccomp the product
path (tests/product_path.py) runs a two page DOCX and a two page PDF, with both
layers it runs the same DOCX. Asserted: the DOCX ends failed/protection_missing
with no stage reported at all and WatchedConvert never called (the file was
never downloaded, so LibreOffice never saw it), the PDF on the very same state
reaches review with its two pages, and with both layers the DOCX reaches review
through real LibreOffice (soffice=pdf). No product switch is touched: only the
probe seam of plan 02-19 and the runner's sandbox_state seam. Nothing of the
three jobs is left in /tmp.

AR-02-17, OOM with threads. soffice in the product path on the 300-page DOCX
of test_jail_container.py with the cap probe in front (tests/probes/as_cap.py,
as the negative test of test_container_corpus.py): 256 MiB as there, and 352
MiB, just under the measured VmPeak of 368920 kB (amd64) and 373604 kB (arm64),
so the abort comes as late in the start as the cap allows. A sampler reads the
thread count and the running threads of soffice.bin. Asserted at 256 MiB: the
job ends failed with render_failed or render_timeout; at both caps nothing is
left behind and no zombie. The word and the CPU seconds are only recorded.

Lines in the job log:

    AR-MEASURE ar=AR-02-03 profile=<p> target=<server|frpc|decoy> signal=<0|15> errno=<ok|EPERM|...> abi=<n>
    AR-MEASURE ar=AR-02-01 profile=<p> limit=<n> forked=<n> peak=<n> error=<errno|-> reaped=<true|false>
        left=<n> zombies=<n> elapsed_ms=<n> heartbeat_ms=<n>
    AR-MEASURE ar=AR-02-01 variant=setsid profile=<p> children=<n> escaped=<n> ended_by_test=<n> left=<n> zombies=<n>
        setsid_errno=<ok|EPERM|...> setpgid_errno=<ok|EPERM|...>
    AR-MEASURE ar=AR-02-09 exit=<n> status=<jail word> job=<result/reason> marks=<n> log=<n> server_jail=<word>
    AR-MEASURE ar=AR-02-02 seccomp=<word> landlock=<word> docx_without=<result/reason> soffice_without=<word|->
        stages_without=<comma joined|-> pdf_without=<result/reason> docx_with=<result/reason> soffice_with=<word>
        left=<n>
    AR-MEASURE ar=AR-02-17 cap_mib=<n> state=<reason> result=<word> elapsed_s=<s> exit=<end word> cpu_s=<s|->
        threads_peak=<n> running_peak=<n> vmpeak_kb=<n> samples=<n> left=<n> zombies=<n>
"""

import asyncio
import contextlib
import errno
import functools
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import httpx
import pymupdf
import pytest
from fastapi import FastAPI

from pii_redaction_backend import APP_ID, companion
from pii_redaction_backend.api import status as status_api
from pii_redaction_backend.sandbox import groupwatch, landlock, probe
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper
from pii_redaction_backend.workers import child, soffice
from tests import canaries, product_path
from tests.conftest import record_measurement, signed_headers
from tests.test_container_corpus import MIB, WatchedConvert, address_space_limit, capped_command, leftovers
from tests.test_jail_container import (
    PAGES,
    PROC,
    _frpc_pid,
    _own_pids,
    _stat_fields,
    _status_client,
    docx_with_pages,
    settled_group,
    settled_zombies,
    vm_values,
)

pytestmark = [pytest.mark.container, pytest.mark.linux]

PROBES: Final = Path(__file__).with_name("probes")
SIGNALS: Final = PROBES / "signals.py"
FLOOD: Final = PROBES / "fork_flood.py"
SERVER_PID: Final = 1
SIGTERM: Final = 15
# Landlock scopes signals to processes outside the domain from this ABI on.
SCOPE_SIGNAL_ABI: Final = 6
DASH: Final = "-"
HEARTBEAT: Final = {"status": "ok"}
DECOY_S: Final = "120"
DECOY_WAIT_S: Final = 1.0

FLOOD_PROFILES: Final = ("detect", "soffice")
# Bounded: the probe refuses more than 2000, this test asks for half of it.
FLOOD_LIMIT: Final = 1000
# The probe and its children: what the group watcher must stay above here, so
# this test keeps measuring the group kill at the wall clock (plan 02-26).
FLOOD_HEADROOM: Final = 2
FLOOD_HOLD_S: Final = 120.0
FLOOD_TIMEOUT_S: Final = 20.0
FIRST_ANSWER_S: Final = 15.0
POLL_S: Final = 0.05
COLLECT_S: Final = 5.0
ESCAPE_CHILDREN: Final = 3
ESCAPE_HOLD_S: Final = 30.0
ESCAPE_TIMEOUT_S: Final = 5.0

# Job ids of this module; above the ranges of the other container modules.
AR09_JOB: Final = 990_910
AR17_JOBS: Final = {256: 990_920, 352: 990_921}
AR02_JOBS: Final = {"docx_without": 990_930, "pdf_without": 990_931, "docx_with": 990_932}
# Two pages are enough for the gate and keep the LibreOffice run of the positive control short.
AR02_PAGES: Final = 2
# cap in MiB -> whether the end word is asserted (256 as in the cap probe; 352 measured only).
OOM_CAPS_MIB: Final = ((256, True), (352, False))
OOM_STATES: Final = frozenset({"render_failed", "render_timeout"})
SOFFICE_BIN: Final = "soffice.bin"
SAMPLE_S: Final = 0.05

# The attributes every LogRecord has; anything else on a record is an extra of the call.
_RECORD_FIELDS: Final = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime"}


# -- pure helpers (checked on every machine in test_container_ar_risks_helpers.py) ---------------


def measure_line(ar: str, fields: Mapping[str, object]) -> str:
    """One greppable line: AR-MEASURE ar=<id> key=value ..., one token per value."""
    parts = [f"AR-MEASURE ar={ar}"]
    for key, value in fields.items():
        if value is None:
            word = DASH
        elif isinstance(value, bool):
            word = "true" if value else "false"
        else:
            word = str(value).replace(" ", "_")
        parts.append(f"{key}={word}")
    return " ".join(parts)


def signal_args(server: int, frpc: int, decoy: int) -> list[str]:
    """The probe targets: signal 0 to the server and frpc, SIGTERM only to the decoy."""
    pids = (server, frpc, decoy)
    if min(pids) <= 0 or len(set(pids)) != len(pids):
        msg = "every pid must be positive and the decoy neither the server nor frpc"
        raise ValueError(msg)
    return [f"server={server}:0", f"frpc={frpc}:0", f"decoy={decoy}:{SIGTERM}"]


def status_threads(status: str) -> int | None:
    """The Threads: line of /proc/<pid>/status, or None."""
    for line in status.splitlines():
        key, _, rest = line.partition(":")
        if key == "Threads" and rest.strip().isdigit():
            return int(rest.strip())
    return None


def task_state(stat: str) -> str | None:
    """The state letter of a /proc/<pid>/stat text, after the command in parentheses."""
    _, close, rest = stat.rpartition(")")
    fields = rest.split()
    return fields[0] if close and fields else None


def escapee_ok_to_kill(fields: tuple[str, int, int] | None, pid: int, me: int) -> bool:
    """Only a process that is our child and leads its own group: a setsid child of the flood."""
    return fields is not None and fields[1] == me and fields[2] == pid


# -- container helpers ---------------------------------------------------------------------------


def _say(capsys: pytest.CaptureFixture[str], *lines: str) -> None:
    """Outside the capture, so the lines stand in the job log of a passing run, too."""
    with capsys.disabled():
        print()
        for line in lines:
            print(line, flush=True)


def _ask(pid: int) -> str:
    """Signal 0 only: ok, or the errno name."""
    try:
        os.kill(pid, 0)
    except OSError as exc:
        return errno.errorcode.get(exc.errno or 0, f"errno_{exc.errno}")
    return "ok"


def _heartbeat() -> tuple[object, int]:
    started = time.monotonic()
    with _status_client() as client:
        response = client.get("/heartbeat")
    return response.json(), round((time.monotonic() - started) * 1000)


def _server_jail() -> str:
    headers = signed_headers(secret=canaries.secret())
    with _status_client() as client:
        response = client.get("/status", headers=headers)
    return str(response.json()["sandbox"]["jail"])


def _start_decoy() -> subprocess.Popen[bytes]:
    sleep = shutil.which("sleep")
    if sleep is None:
        pytest.fail("no sleep in the image: the decoy of AR-02-03 cannot start")
    return subprocess.Popen(  # noqa: S603 - a fixed tool with a fixed argument
        [sleep, DECOY_S],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def _alive(process: subprocess.Popen[bytes]) -> bool:
    try:
        process.wait(timeout=DECOY_WAIT_S)
    except subprocess.TimeoutExpired:
        return True
    return False


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is None:
        process.kill()
    process.wait(timeout=10)


def _read(out: Path) -> dict[str, Any] | None:
    try:
        return json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


async def _answer(out: Path, run: "asyncio.Future[None]", *, done: bool, limit_s: float) -> dict[str, Any]:
    """The probe's answer once it exists (done=False) or once it says done, while the run lasts."""
    deadline = time.monotonic() + limit_s
    while time.monotonic() < deadline and not run.done():
        answer = _read(out)
        if answer is not None and (answer["done"] or not done):
            return answer
        await asyncio.sleep(POLL_S)
    answer = _read(out)
    if answer is None or (done and not answer["done"]):
        pytest.fail(f"the flood probe did not answer (done={done}) within {limit_s} s")
    return answer


def _living(pids: list[int]) -> list[int]:
    """The pids that still run (a zombie is not running)."""
    found = []
    for pid in pids:
        fields = _stat_fields(pid)
        if fields is not None and fields[0] != "Z":
            found.append(pid)
    return found


def _end_escapees(pids: list[int]) -> int:
    """SIGKILL and waitpid for every pid that is our child and leads its own group; the count."""
    if sys.platform == "win32":
        return 0
    me = os.getpid()
    ended = 0
    for pid in pids:
        if not escapee_ok_to_kill(_stat_fields(pid), pid, me):
            continue
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
        with contextlib.suppress(ChildProcessError):
            os.waitpid(pid, 0)
        ended += 1
    return ended


def _collect_group(pgid: int) -> None:
    """SIGKILL to the group, then waitpid for every member that is our child; bounded by COLLECT_S."""
    if sys.platform == "win32":
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(pgid, signal.SIGKILL)
    deadline = time.monotonic() + COLLECT_S
    while time.monotonic() < deadline:
        try:
            pid, _ = os.waitpid(-pgid, os.WNOHANG)
        except ChildProcessError:
            return
        if pid == 0:
            time.sleep(POLL_S)


class GroupSampler:
    """The peak member count of one process group, read from /proc every POLL_S."""

    def __init__(self, pgid: int) -> None:
        self.pgid = pgid
        self.peak = 0
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> "GroupSampler":
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(POLL_S)

    def sample(self) -> None:
        count = len(_group(self.pgid))
        with self._lock:
            self.peak = max(self.peak, count)


def _group(pgid: int) -> list[int]:
    members = []
    for pid in _own_pids():
        fields = _stat_fields(pid)
        if fields is not None and fields[2] == pgid:
            members.append(pid)
    return members


@dataclass(slots=True)
class ThreadSampler:
    """Threads, running threads, VmPeak and the address space limit of every soffice.bin of this uid."""

    threads_peak: int = 0
    running_peak: int = 0
    vmpeak_kb: int = 0
    samples: int = 0
    as_limits: set[str] = field(default_factory=set)
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def __enter__(self) -> "ThreadSampler":
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(SAMPLE_S)

    def sample(self) -> None:
        for pid in _own_pids():
            folder = PROC / str(pid)
            try:
                if (folder / "comm").read_text(encoding="ascii").strip() != SOFFICE_BIN:
                    continue
                status = (folder / "status").read_text(encoding="ascii", errors="replace")
                limits = (folder / "limits").read_text(encoding="ascii", errors="replace")
                tasks = list((folder / "task").iterdir())
            except OSError:
                continue
            running = 0
            for task in tasks:
                try:
                    if task_state((task / "stat").read_text(encoding="ascii", errors="replace")) == "R":
                        running += 1
                except OSError:
                    continue
            self.samples += 1
            self.threads_peak = max(self.threads_peak, status_threads(status) or 0)
            self.running_peak = max(self.running_peak, running)
            self.vmpeak_kb = max(self.vmpeak_kb, vm_values(status).get("VmPeak", 0))
            self.as_limits.add(address_space_limit(limits))


@dataclass(slots=True)
class CpuWatch:
    """WatchedConvert plus the CPU seconds a failed soffice child carried."""

    watched: WatchedConvert = field(default_factory=WatchedConvert)
    cpu_s: float | None = None

    async def __call__(self, src: Path, outdir: Path, job_id: str, *args: Any) -> Path:
        try:
            return await self.watched(src, outdir, job_id, *args)
        except child.ChildFailed as exc:
            self.cpu_s = exc.cpu_s
            raise


def _with_read(path: str) -> Callable[..., Awaitable[None]]:
    """run_child with one more read path for every child: the rule Landlock cannot build."""

    async def run(args: list[str], **kwargs: Any) -> None:
        kwargs["read"] = (*kwargs.get("read", ()), path)
        await child.run_child(args, **kwargs)

    return run


async def _status_sandbox(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The sandbox field of the real /status route, served in this process."""

    async def fresh() -> companion.CompanionState:
        return companion.CompanionState(state=companion.OK, version=None, checked_at=time.monotonic())

    monkeypatch.setattr(companion, "refresh_if_stale", fresh)
    app = FastAPI()
    app.include_router(status_api.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://status") as client:
        response = await client.get("/status")
    assert response.status_code == 200
    return response.json()["sandbox"]


def _extras(record: logging.LogRecord) -> dict[str, object]:
    return {key: value for key, value in vars(record).items() if key not in _RECORD_FIELDS}


# -- AR-02-03: signals ----------------------------------------------------------------------------


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_ar_02_03_a_jailed_child_signals_neither_the_server_nor_frpc(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frpc = _frpc_pid()
    abi = landlock.abi_version()
    decoy = _start_decoy()
    try:
        # Positive control: unjailed, the same uid reaches all three.
        control = {"server": _ask(SERVER_PID), "frpc": _ask(frpc), "decoy": _ask(decoy.pid)}
        out = tmp_path / "signals.json"
        args = [sys.executable, "-I", str(SIGNALS), str(out), *signal_args(SERVER_PID, frpc, decoy.pid)]
        await child.run_child(args, profile=profile, cwd=tmp_path, write=(str(tmp_path),))
        answer = json.loads(out.read_text(encoding="utf-8"))
        decoy_alive = await asyncio.to_thread(_alive, decoy)
    finally:
        await asyncio.to_thread(_stop, decoy)
    after = {"server": _ask(SERVER_PID), "frpc": _ask(frpc)}
    beat, beat_ms = await asyncio.to_thread(_heartbeat)
    targets: dict[str, str] = answer["targets"]
    signals = {"server": 0, "frpc": 0, "decoy": SIGTERM}
    lines = [
        measure_line(
            "AR-02-03", {"profile": profile, "target": label, "signal": signals[label], "errno": word, "abi": abi}
        )
        for label, word in targets.items()
    ]
    _say(capsys, *lines)
    record_measurement(
        f"ar_02_03_signals_{profile}",
        {
            "abi": abi,
            "targets": targets,
            "self": answer["self"],
            "control": control,
            "decoy_alive": decoy_alive,
            "after": after,
            "heartbeat_ms": beat_ms,
        },
    )
    report = "\n".join(lines)

    assert answer["self"] == "ok", report
    assert control == {"server": "ok", "frpc": "ok", "decoy": "ok"}, report
    assert set(targets) == set(signals), report
    # Only signal 0 reached the server and frpc: both are there and answer.
    assert after == {"server": "ok", "frpc": "ok"}, report
    assert beat == HEARTBEAT, report
    if abi >= SCOPE_SIGNAL_ABI:
        assert targets == {"server": "EPERM", "frpc": "EPERM", "decoy": "EPERM"}, report
        assert decoy_alive, report


# -- AR-02-01: fork flood -------------------------------------------------------------------------


@pytest.mark.parametrize("profile", FLOOD_PROFILES)
async def test_ar_02_01_a_fork_flood_in_the_jail_ends_at_the_group_kill(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert become_subreaper()
    # This is the measurement without the watcher of plan 02-26: the group kill
    # at the wall clock, the "before" value of L-02-01 (20149 ms in run
    # 46288391893). The limit is lifted over the whole flood on purpose, so the
    # watcher cannot end it earlier; what it does instead is measured in
    # tests/test_container_groupwatch.py.
    monkeypatch.setattr(
        child.groupwatch, "watch", functools.partial(groupwatch.watch, limit=FLOOD_LIMIT + FLOOD_HEADROOM)
    )
    out = tmp_path / "flood.json"
    args = [sys.executable, "-I", str(FLOOD), str(FLOOD_LIMIT), str(FLOOD_HOLD_S), str(out)]
    started = time.monotonic()
    run = asyncio.ensure_future(
        child.run_child(args, profile=profile, cwd=tmp_path, write=(str(tmp_path),), timeout_s=FLOOD_TIMEOUT_S)
    )
    timed_out = False
    try:
        first = await _answer(out, run, done=False, limit_s=FIRST_ANSWER_S)
        with GroupSampler(int(first["pgid"])) as sampler:
            answer = await _answer(out, run, done=True, limit_s=FLOOD_TIMEOUT_S)
            # One sample after the last fork: every child sleeps, so the whole flood is in the group now.
            await asyncio.to_thread(sampler.sample)
            beat, beat_ms = await asyncio.to_thread(_heartbeat)
            try:
                await run
            except child.ChildTimeout:
                timed_out = True
    finally:
        if not run.done():
            run.cancel()
            with contextlib.suppress(asyncio.CancelledError, child.ChildTimeout, child.ChildFailed):
                await run
    elapsed_ms = round((time.monotonic() - started) * 1000)
    pgid = int(answer["pgid"])
    left = await asyncio.to_thread(settled_group, pgid)
    children: list[int] = answer["children"]
    survivors = await asyncio.to_thread(_living, children)
    found = await asyncio.to_thread(settled_zombies)
    reaped = not left and not survivors
    # After the measurement only: a straggler of the group is collected here, so a finding of
    # this test cannot turn into zombies in the gates of later tests.
    await asyncio.to_thread(_collect_group, pgid)
    line = measure_line(
        "AR-02-01",
        {
            "profile": profile,
            "limit": FLOOD_LIMIT,
            "forked": answer["forked"],
            "peak": sampler.peak,
            "error": answer["error"],
            "reaped": reaped,
            "left": len(left),
            "zombies": len(found),
            "elapsed_ms": elapsed_ms,
            "heartbeat_ms": beat_ms,
        },
    )
    _say(capsys, line)
    record_measurement(
        f"ar_02_01_flood_{profile}",
        {
            "limit": FLOOD_LIMIT,
            "forked": answer["forked"],
            "peak": sampler.peak,
            "error": answer["error"],
            "reaped": reaped,
            "left": len(left),
            "zombies": len(found),
            "elapsed_ms": elapsed_ms,
            "timeout_s": FLOOD_TIMEOUT_S,
            "heartbeat_ms": beat_ms,
        },
    )

    assert timed_out, line
    assert answer["forked"] >= 1, line
    # Positive control of the count: /proc saw the probe and every child it forked.
    assert sampler.peak >= answer["forked"] + 1, line
    assert beat == HEARTBEAT, line
    assert left == [], line
    assert survivors == [], line
    assert found == [], line


@pytest.mark.parametrize("profile", FLOOD_PROFILES)
async def test_ar_02_01_children_cannot_leave_the_group_and_end_with_it(
    profile: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert become_subreaper()
    out = tmp_path / "escape.json"
    args = [sys.executable, "-I", str(FLOOD), str(ESCAPE_CHILDREN), str(ESCAPE_HOLD_S), str(out), "setsid"]
    timed_out = False
    try:
        await child.run_child(args, profile=profile, cwd=tmp_path, write=(str(tmp_path),), timeout_s=ESCAPE_TIMEOUT_S)
    except child.ChildTimeout:
        timed_out = True
    answer = _read(out)
    assert answer is not None, "the flood probe wrote no answer"
    children: list[int] = answer["children"]
    try:
        escaped = await asyncio.to_thread(_living, children)
    finally:
        ended = await asyncio.to_thread(_end_escapees, children)
    left = await asyncio.to_thread(_living, children)
    found = await asyncio.to_thread(settled_zombies)
    line = measure_line(
        "AR-02-01",
        {
            "variant": "setsid",
            "profile": profile,
            "children": answer["forked"],
            "escaped": len(escaped),
            "ended_by_test": ended,
            "left": len(left),
            "zombies": len(found),
            "setsid_errno": answer["setsid_errno"],
            "setpgid_errno": answer["setpgid_errno"],
        },
    )
    _say(capsys, line)
    record_measurement(
        f"ar_02_01_setsid_{profile}",
        {
            "children": answer["forked"],
            "escaped": len(escaped),
            "ended_by_test": ended,
            "left": len(left),
            "setsid_errno": answer["setsid_errno"],
            "setpgid_errno": answer["setpgid_errno"],
        },
    )

    # The measurement ran: the probe ended at the wall clock with all its children forked.
    assert timed_out, line
    assert answer["done"] is True, line
    assert answer["setsid"] is True, line
    assert answer["forked"] == ESCAPE_CHILDREN, line
    # quick 261129-rgg: the filter of every profile refuses both ways out of the group,
    # so the group kill of run_child ended every child (run 46288391893: escaped=3 of 3).
    assert answer["setsid_errno"] == "EPERM", line
    assert answer["setpgid_errno"] == "EPERM", line
    assert escaped == [], line
    assert ended == 0, line
    assert left == [], line
    assert found == [], line


# -- AR-02-09: exit 71 ----------------------------------------------------------------------------


async def test_ar_02_09_an_offered_layer_that_cannot_load_is_a_real_exit_71(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The probe state of this process only, restored after the test; the server keeps its own.
    monkeypatch.setattr(probe, "_STATE", {})
    caplog.set_level(logging.INFO, logger=APP_ID)
    state = await probe.run()
    assert state.jail == probe.JAIL_OK, state
    assert state.landlock == probe.ACTIVE, "Landlock not offered: exit 71 of AR-02-09 cannot be measured"

    locked = tmp_path / "locked"
    locked.mkdir()
    inner = locked / "inner"
    inner.write_text("x", encoding="ascii")
    blocked = str(inner)
    direct = tmp_path / "direct"
    direct.mkdir()
    source = tmp_path / "src.pdf"
    source.write_bytes(b"%PDF-1.7\n%%EOF\n")
    command: list[str] = list(probe.PROBE_COMMAND)
    # Positive control: the same rule with the folder readable, the command runs.
    await child.run_child(command, profile=probe.PROBE_PROFILE, cwd=direct, read=(blocked,), write=(str(direct),))
    exit_code: int | None = None
    locked.chmod(0)
    try:
        try:
            await child.run_child(
                command, profile=probe.PROBE_PROFILE, cwd=direct, read=(blocked,), write=(str(direct),)
            )
        except child.ChildFailed as exc:
            exit_code = exc.exit_code
        caplog.clear()
        run = await product_path.run_product(
            source,
            AR09_JOB,
            tmp_path / "product",
            WatchedConvert(),
            run_child=_with_read(blocked),
            mark_jail_failed=probe.mark_jail_failed,
        )
    finally:
        locked.chmod(0o700)
    after = probe.current()
    sandbox = await _status_sandbox(monkeypatch)
    server_jail = await asyncio.to_thread(_server_jail)
    records = [record for record in caplog.records if record.name == APP_ID]
    jail_lines = [record for record in records if record.getMessage() == "jail layer failed"]
    texts = [f"{record.getMessage()} {_extras(record)}" for record in records]
    leaked = [text for text in texts if str(tmp_path) in text or "locked" in text or "inner" in text]
    line = measure_line(
        "AR-02-09",
        {
            "exit": exit_code,
            "status": sandbox["jail"],
            "job": f"{run.result}/{run.reason}",
            "marks": run.jail_marks,
            "log": len(jail_lines),
            "server_jail": server_jail,
        },
    )
    _say(capsys, line)
    record_measurement(
        "ar_02_09_exit_71",
        {
            "exit": exit_code,
            "status": sandbox["jail"],
            "result": run.result,
            "reason": run.reason,
            # L-02-09 (plan 02-31): the word this run has to show; runs before 02-31 measured render_failed.
            "expected_reason": "protection_broken",
            "marks": run.jail_marks,
            "log": len(jail_lines),
            "server_jail": server_jail,
        },
    )

    assert exit_code == 71, line
    assert (run.result, run.reason) == ("failed", "protection_broken"), line
    assert run.jail_marks == 1, line
    assert after is not None, line
    assert after.jail == probe.JAIL_FAILED, line
    assert sandbox["jail"] == probe.JAIL_FAILED, line
    assert len(jail_lines) == 1, line
    assert _extras(jail_lines[0]) == {"jail": probe.JAIL_FAILED}, line
    assert leaked == [], line
    # The server was never part of it: its own probe still says ok.
    assert server_jail == probe.JAIL_OK, line


# -- AR-02-02 / L-02-02: fail closed for DOCX and ODT without a layer ------------------------------


def _probe_pdf(path: Path) -> Path:
    """A two page PDF the pre-check accepts, built here so this test needs no corpus."""
    with pymupdf.open() as document:
        for number in (1, 2):
            document.new_page(width=595, height=842).insert_text((72, 100), f"Seite {number}")
        document.save(path)
    return path


async def test_ar_02_02_without_a_layer_a_docx_is_refused_and_a_pdf_still_runs(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The probe state of this process only, restored after the test; the server keeps its own.
    monkeypatch.setattr(probe, "_STATE", {})
    docx = docx_with_pages(tmp_path / "probe.docx", AR02_PAGES)
    pdf = _probe_pdf(tmp_path / "probe.pdf")

    # The host as it is, first: without it the positive control below proves nothing.
    offered = await probe.run()
    # seccomp is told to be unavailable, nothing else of the probe is changed; the
    # product reads the answer through probe.current (runner.sandbox_state seam).
    without = await probe.run(seccomp_available=lambda: False)
    refused_convert, open_convert = WatchedConvert(), WatchedConvert()
    refused = await product_path.run_product(docx, AR02_JOBS["docx_without"], tmp_path / "a", refused_convert)
    pdf_open = await product_path.run_product(pdf, AR02_JOBS["pdf_without"], tmp_path / "b", open_convert)

    # Positive control: the real probe of this image again, the same DOCX.
    with_layers = await probe.run()
    control_convert = WatchedConvert()
    controlled = await product_path.run_product(docx, AR02_JOBS["docx_with"], tmp_path / "c", control_convert)

    left = [name for job in AR02_JOBS.values() for name in leftovers(job)]
    line = measure_line(
        "AR-02-02",
        {
            "seccomp": without.seccomp,
            "landlock": without.landlock,
            "docx_without": f"{refused.result}/{refused.reason}",
            "soffice_without": refused_convert.end,
            "stages_without": ",".join(refused.stages) or DASH,
            "pdf_without": f"{pdf_open.result}/{pdf_open.reason}",
            "docx_with": f"{controlled.result}/{controlled.reason}",
            "soffice_with": control_convert.end,
            "left": len(left),
        },
    )
    _say(capsys, line)
    record_measurement(
        "ar_02_02_fail_closed",
        {
            "seccomp_without": without.seccomp,
            "landlock_without": without.landlock,
            "docx_without": {"result": refused.result, "reason": refused.reason, "soffice": refused_convert.end},
            "pdf_without": {"result": pdf_open.result, "reason": pdf_open.reason, "pages": pdf_open.pages},
            "docx_with": {"result": controlled.result, "reason": controlled.reason, "soffice": control_convert.end},
            "left": left,
        },
    )

    # The image offers both layers, so "layer missing" is really the only difference
    # between the negative case and the positive control.
    assert offered.seccomp == probe.ACTIVE, "seccomp not offered here: the positive control is worthless"
    assert offered.landlock == probe.ACTIVE, "Landlock not offered here: the positive control is worthless"
    assert (without.seccomp, without.landlock) == (probe.UNAVAILABLE, probe.ACTIVE), without
    # The DOCX is refused with its own word, and LibreOffice never ran for it.
    assert (refused.result, refused.reason) == ("failed", "protection_missing"), line
    assert refused_convert.end is None, line
    # Not one stage was reported: the gate sits before the download (T-02-70).
    assert refused.stages == (), line
    # The PDF way on the very same host reaches review (owner "pdf-offen").
    assert (pdf_open.result, pdf_open.reason) == ("review", None), line
    assert pdf_open.pages == AR02_PAGES, line
    # And with both layers the DOCX runs as before, through real LibreOffice.
    assert (with_layers.seccomp, with_layers.landlock) == (probe.ACTIVE, probe.ACTIVE), with_layers
    assert (controlled.result, controlled.reason) == ("review", None), line
    assert control_convert.end == "pdf", line
    assert left == [], line


# -- AR-02-17: OOM of soffice with its threads running ---------------------------------------------


@pytest.mark.parametrize(("cap_mib", "asserted"), OOM_CAPS_MIB)
async def test_ar_02_17_soffice_over_a_small_cap_with_its_threads_running(
    cap_mib: int,
    asserted: bool,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert become_subreaper()
    job_id = AR17_JOBS[cap_mib]
    source = docx_with_pages(tmp_path / "pages.docx", PAGES)
    monkeypatch.setattr(soffice, "command", capped_command(cap_mib * MIB))
    watch = CpuWatch()
    with ThreadSampler() as sampler:
        run = await product_path.run_product(source, job_id, tmp_path / "job", watch)
    left = leftovers(job_id)
    found = await asyncio.to_thread(settled_zombies)
    line = measure_line(
        "AR-02-17",
        {
            "cap_mib": cap_mib,
            "state": run.reason,
            "result": run.result,
            "elapsed_s": round(run.ms / 1000, 1),
            "exit": watch.watched.end,
            "cpu_s": watch.cpu_s,
            "threads_peak": sampler.threads_peak,
            "running_peak": sampler.running_peak,
            "vmpeak_kb": sampler.vmpeak_kb,
            "samples": sampler.samples,
            "left": len(left),
            "zombies": len(found),
        },
    )
    _say(capsys, line)
    record_measurement(
        f"ar_02_17_oom_{cap_mib}mib",
        {
            "state": run.reason,
            "result": run.result,
            "ms": run.ms,
            "exit": watch.watched.end,
            "cpu_s": watch.cpu_s,
            "threads_peak": sampler.threads_peak,
            "running_peak": sampler.running_peak,
            "vmpeak_kb": sampler.vmpeak_kb,
            "as_limit": ",".join(sorted(sampler.as_limits)) or DASH,
            "samples": sampler.samples,
        },
    )

    if asserted:
        assert run.result == "failed", line
        assert run.reason in OOM_STATES, line
    assert left == [], line
    assert found == [], line
