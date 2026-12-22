"""Measurements of the group watcher of a child (plan 02-26, L-02-01, threat T-02-05).

The watcher of sandbox/groupwatch.py is supposed to end a fork flood in
seconds instead of at the wall clock of the profile (60, 120 or 3600 s). This
module measures that in the test stage of the image (sandbox.yml, -m
container), beside the real server (PID 1) and frpc, through the entry point
the product uses (workers/child.run_child) and through the product path of a
real document (tests/product_path.py). No product file is changed by a
measurement; the limit is only lowered or lifted where a line says so.

Five measurements, each with a greppable line in the job log and a key in
tests/out/measurements.json (the artifact sandbox.yml uploads):

(a) l_02_01_group_peak_<profile>: how large the process group of a normal job
    of every profile really gets. The threshold GROUP_LIMIT has to stay at
    least PEAK_FACTOR times over the largest of these numbers, or a normal job
    could trip the watcher (T-02-56).
(b) l_02_01_flood_watch_<profile>: the fork flood of tests/probes/fork_flood.py
    in the jail of detect and of soffice, with the watcher as the product has
    it. The comparison value before_ms=20149 is the same flood ending at the
    group kill of the wall clock (run 46288391893, SHA 794f015).
(c) l_02_01_product_watch: the whole product path of a real corpus file with
    the watcher live. Expected: no intervention at all.
(d) l_02_01_sensitivity: the very same work, with the threshold lowered to 0
    for the soffice child alone. Expected: the watcher steps in and the job ends
    as render_failed. Without this control a quiet (c) could also mean a dead
    watcher. Two things were measured into this form, both from red runs:
    - Why 0 and not the peak of (c) minus one: that form held only on arm64
      (run 48971066288, limit 4 against peak 5, amd64 watch=-, arm64
      watch=over_limit), because the group stands at its peak for 3 samples of
      50 ms on amd64 and 4 on arm64 (at_peak in (c)) while the watch counts
      every 250 ms. A control that has to hit that window measures two clocks;
      the miss itself belongs to Grenze 1 of sandbox/groupwatch.py.
    - Why the soffice child alone: a threshold of 0 for every child ends the
      pre-check first, and the job reads failed/damaged instead of
      render_failed (run 48983485693, both architectures).
(e) l_02_01_churn_<profile>: the fork and exit chain (churn mode of the probe),
    the one flood the watcher cannot see (T-02-62). Expected: no intervention,
    and the child still ends, at the wall clock or at RLIMIT_CPU. This is the
    measured limit of the watcher, not its effect; it goes into AR-02-01 as a
    remaining risk.

Besides them l_02_01_count_cross (the watcher's own count against the full
listing of /proc on a real group, a counter check that does not use the
pattern of the implementation) and l_02_01_count_cost (what one count costs in
a small group and in a flood of a thousand processes, the number POLL_S is
argued with in Task 3).

Lines in the job log:

    AR-MEASURE ar=L-02-01 key=<l_02_01_...> profile=<p> work=<word> peak=<n> limit=<n> factor=<n>
        ms=<n> samples=<n> reason=<word|-> left=<n> zombies=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_flood_watch_<p> profile=<p> forked=<n> peak=<n>
        kill_ms_sampler=<n> kill_ms_log=<n|-> before_ms=20149 end=<word> left=<n> zombies=<n>
        heartbeat_ms=<n> heartbeat_group=<n> reason=<word>
    AR-MEASURE ar=L-02-01 key=l_02_01_product_watch doc=<name> result=<word> reason=<word|->
        peak=<n> at_peak=<n> watch=<word|-> log=<n> left=<n> zombies=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_sensitivity doc=<name> on=<profile> limit=0 peak=<n>
        at_peak=<n> result=<word> reason=<word|-> watch=<word|-> left=<n> zombies=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_churn_<p> profile=<p> forked=<n> rounds=<n> peak=<n>
        watch=<word|-> end=<word> cpu_s=<s> left=<n> zombies=<n> heartbeat_ms=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_count_cross pgid=<n> full=<n> watcher=<n|-> after_full=<n>
        after_watcher=<n|->
    AR-MEASURE ar=L-02-01 key=l_02_01_count_cost group=<n> small_ms=<ms> flood_group=<n>
        flood_ms=<ms> calls=<n> poll_s=<s> share=<percent>
"""

import asyncio
import contextlib
import json
import logging
import os
import shutil
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.sandbox import groupwatch
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper
from pii_redaction_backend.workers import child
from tests import product_path
from tests import test_container_soffice as diag
from tests.conftest import record_measurement
from tests.test_container_ar_risks import (
    DASH,
    FIRST_ANSWER_S,
    FLOOD,
    FLOOD_HEADROOM,
    FLOOD_HOLD_S,
    FLOOD_LIMIT,
    FLOOD_PROFILES,
    HEARTBEAT,
    _answer,
    _collect_group,
    _group,
    _heartbeat,
    _read,
    measure_line,
)
from tests.test_container_corpus import RealCorpus, WatchedConvert, leftovers, load_real_corpus
from tests.test_jail_container import settled_group, settled_zombies

pytestmark = [pytest.mark.container, pytest.mark.linux]

# Job ids of this module, above the ranges of every other container module.
PEAK_JOB: Final = 990_940
PRODUCT_JOB: Final = 990_941
SENSITIVE_JOB: Final = 990_942
# The child of the sensitivity control: the one whose group really grows (peak 5,
# l_02_01_group_peak_soffice), and the only one whose failure the runner names
# render_failed as long as it is not out of time (runner/runner.py, _child_failure_reason).
SENSITIVE_PROFILE: Final = "soffice"

MEASURE: Final = "L-02-01"

# -- the clock of every measurement here -------------------------------------------------
#
# The clock is time.monotonic(). The start point of kill_ms_sampler is the
# first sample of GroupPeak above GROUP_LIMIT (one sample every SAMPLE_S, each
# with its monotonic and its wall time); its end point is the return of
# "await run", so after process.wait() and reap_group of workers/child.py.
# kill_ms_log has the same start point and ends at the time stamp of the
# watcher line "child group over the limit" out of caplog, which is wall time:
# that is why every sample carries both clocks. The assertion is on
# kill_ms_sampler, kill_ms_log is the independent second reading.
SAMPLE_S: Final = 0.05
KILL_MS_GATE: Final = 2000
# The same flood at the group kill of the test wall clock, without a watcher:
# run 46288391893 (SHA 794f015), 20149 ms on amd64.
BEFORE_MS: Final = 20149
HEARTBEAT_MS_GATE: Final = 50
# The wall clock of the flood runs here: far over what the watcher needs, so a
# slow kill shows up as a number instead of hiding behind the time limit.
WATCHED_FLOOD_TIMEOUT_S: Final = 60.0
# How much room GROUP_LIMIT has to keep over the measured normal need.
PEAK_FACTOR: Final = 8

# The fork and exit chain: rounds of this many forks, longer than the wall
# clock of the run, so the end comes from RLIMIT_CPU or from the time limit.
CHURN_FORKS: Final = 1000
CHURN_HOLD_S: Final = 120.0
CHURN_TIMEOUT_S: Final = 60.0
# A child killed by SIGKILL (the wall clock) or by SIGXCPU (RLIMIT_CPU).
SIGKILL_NUMBER: Final = 9
SIGXCPU_NUMBER: Final = 24

# The cross check and the cost of one count: a small real group of our own.
CROSS_CHILDREN: Final = 5
CROSS_HOLD_S: Final = 30.0
CROSS_TIMEOUT_S: Final = 20.0
COUNT_CALLS: Final = 20
# A loose sanity gate only: whether one count really stays under one percent of
# POLL_S is decided in Task 3 with the number this test records.
COUNT_COST_GATE_MS: Final = 25.0

DETECT_TIMEOUT_S: Final = diag.DETECT_TIMEOUT_S
# Tesseract is not in the image yet (L-02-13): until it is, the ocr profile is
# measured with a probe of one process and the number says work=probe.
PROBE_WORK: Final = "probe"


# -- what the watcher answered, with the real watch underneath ---------------------------

# The watcher the product ships, taken before any test can replace it. install()
# used to read groupwatch.watch when it ran, so a second WatchLog inside one
# test handed its limit to the first replacement, which has no limit at all:
# TypeError on both architectures in run 48959082601, and the sensitivity
# control (d) never ran. Captured here, every install delegates to the real one.
_REAL_WATCH: Final = groupwatch.watch


@dataclass(slots=True)
class WatchLog:
    """Records the pgid and the answer of every watcher of a run; the watch itself is the real one.

    limit is handed to the real watch only where it is not None: the
    sensitivity control lowers it, the cost measurement lifts it, and every
    other measurement here runs on the threshold the product ships. With
    profile set, the changed limit reaches that one child only and every other
    child of the same run keeps the threshold of the product. The sensitivity
    control needs that: a product run starts several children, and a threshold
    that holds for all of them ends the first one, which is the pre-check, so
    the job reads damaged and never reaches the renderer whose group grows
    (measured in run 48983485693: result=failed reason=damaged on amd64 and
    arm64, where the plan asks for render_failed).
    """

    limit: int | None = None
    profile: str | None = None
    reasons: list[str] = field(default_factory=list)
    pgids: list[int] = field(default_factory=list)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        async def watch(pgid: int, *, profile: str, **passed: Any) -> str | None:
            self.pgids.append(pgid)
            if self.limit is not None and self.profile in (None, profile):
                passed["limit"] = self.limit
            word = await _REAL_WATCH(pgid, profile=profile, **passed)
            if word is not None:
                self.reasons.append(word)
            return word

        monkeypatch.setattr(child.groupwatch, "watch", watch)

    def live(self) -> int | None:
        """The group of the child that runs now, or None while none runs."""
        return self.pgids[-1] if self.pgids else None

    @property
    def reason(self) -> str:
        return ",".join(self.reasons) or DASH


# -- counting the group while a child runs -----------------------------------------------


@dataclass(frozen=True, slots=True)
class Sample:
    """One sample of the group, on both clocks."""

    count: int
    monotonic: float
    wall: float


class GroupPeak:
    """The peak of a child's group, every count, and the first sample above a limit.

    Samples every SAMPLE_S. Every count is kept, so at_peak can say in how many
    samples the group really stood at its peak: a peak that only one sample of
    50 ms saw says something different about a watch that counts every 250 ms
    than a peak that stood for a second.

    Counted with the full listing _group() of test_container_ar_risks.py and
    never with the count of the watcher itself: a counter check must not use
    the pattern of the implementation (owner rule). Only the cross check and
    the cost measurement call that count, each on one line of its own. The
    group is asked from source() at every sample, so the sampler can start
    before the child exists.
    """

    def __init__(self, source: Callable[[], int | None], limit: int) -> None:
        self.source = source
        self.limit = limit
        self.peak = 0
        self.samples = 0
        self.counts: list[int] = []
        self.over: Sample | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self) -> "GroupPeak":
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(SAMPLE_S)

    def sample(self) -> None:
        pgid = self.source()
        if pgid is None:
            return
        taken = Sample(len(_group(pgid)), time.monotonic(), time.time())
        with self._lock:
            self.samples += 1
            self.counts.append(taken.count)
            self.peak = max(self.peak, taken.count)
            if self.over is None and taken.count > self.limit:
                self.over = taken

    @property
    def at_peak(self) -> int:
        """In how many samples the group stood at its peak, so how long it really stood there."""
        with self._lock:
            return sum(1 for count in self.counts if count == self.peak)


def watch_record(records: list[logging.LogRecord]) -> logging.LogRecord | None:
    """The one line of the watcher that says the group was over the limit, if it came."""
    for record in records:
        if record.name == groupwatch.LOGGER.name and record.msg == "child group over the limit":
            return record
    return None


def kill_ms(over: Sample | None, returned: float) -> int | None:
    """Milliseconds from the first sample over the limit to the return of the run."""
    return None if over is None else round((returned - over.monotonic) * 1000)


def log_ms(over: Sample | None, record: logging.LogRecord | None) -> int | None:
    """Milliseconds from the same start point to the line of the watcher (wall clock of both)."""
    return None if over is None or record is None else round((record.created - over.wall) * 1000)


def end_word(error: BaseException | None) -> str:
    """How the child ended, as one token."""
    if error is None:
        return "exit=0"
    if isinstance(error, child.ChildTimeout):
        return "timeout"
    if isinstance(error, child.ChildFailed):
        return f"exit={error.exit_code}/signal={error.signal}"
    return type(error).__name__


async def ended(run: "asyncio.Future[None]") -> BaseException | None:
    """Wait for the run and hand back what it raised, instead of letting it through."""
    try:
        await run
    except (child.ChildFailed, child.ChildTimeout) as error:
        return error
    return None


def children_cpu_s() -> float:
    """User plus system CPU seconds of every child reaped so far (RUSAGE_CHILDREN).

    Read here and not through workers/child.py: the counter check of a number
    never uses the pattern of the implementation. Imported inside the function,
    because the module has to stay collectable on Windows.
    """
    if sys.platform == "win32":
        return 0.0
    import resource

    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def _say(capsys: pytest.CaptureFixture[str], *lines: str) -> None:
    """Outside the capture, so the lines stand in the job log of a passing run, too."""
    with capsys.disabled():
        print()
        for line in lines:
            print(line, flush=True)


def _flood_argv(limit: int, hold: float, out: Path, mode: str = "") -> list[str]:
    return [sys.executable, "-I", str(FLOOD), str(limit), str(hold), str(out), *([mode] if mode else [])]


def _corpus_docx(corpus: RealCorpus) -> Path:
    """The first DOCX of the mounted set, as test_container_corpus.py picks it."""
    names = sorted(entry["name"] for entry in corpus.originals if entry["format"] == "docx")
    assert names, "the real corpus holds no DOCX"
    return corpus.root / names[0]


@pytest.fixture(scope="module")
def corpus() -> RealCorpus:
    """Both mounted folders; fails loudly where sandbox.yml did not mount them."""
    return load_real_corpus(os.environ)


# -- (a) the normal group of every profile -----------------------------------------------


def _works_of(profile: str, folder: Path, models: Path) -> list[diag.Work]:
    """The real work of this profile, as test_container_soffice.py defines it.

    The three builders of that module are reused on purpose: a second copy of
    the sample files would measure a different job than the sandbox proof does.
    """
    works = diag.profile_works(
        diag._pdf(folder / "probe.pdf"),
        diag._docx(folder / "probe.docx"),
        diag._png(folder / "probe.png"),
        models,
        shutil.which("tesseract"),
    )
    return [work for work in works if isinstance(work, diag.Work) and work.profile == profile]


async def _probe_work(profile: str, folder: Path) -> None:
    """One process in the jail of this profile, for a profile whose tool is not in the image yet."""
    true = shutil.which("true")
    assert true is not None, "no /bin/true in the image"
    await child.run_child([true], profile=profile, cwd=folder, timeout_s=20)


@pytest.mark.parametrize("profile", sorted(PROFILES))
async def test_l_02_01_the_normal_group_of_a_profile_stays_far_under_the_limit(
    profile: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    corpus: RealCorpus,
) -> None:
    """How large the group of a normal job gets, and that the watcher never minds (T-02-56)."""
    assert become_subreaper()
    watch = WatchLog()
    watch.install(monkeypatch)
    models = Path(os.environ.get("PII_MODELS", "/models"))
    started = time.monotonic()
    done: list[str] = []
    with caplog.at_level(logging.DEBUG), GroupPeak(watch.live, groupwatch.GROUP_LIMIT) as sampler:
        if profile == "soffice":
            source = _corpus_docx(corpus)
            run = await product_path.run_product(source, PEAK_JOB, tmp_path / "soffice", WatchedConvert())
            assert run.result in {"review", "confirm"}, f"the product path of {source.name} ended {run.result}"
            done.append(f"product/{source.name}")
        else:
            works = _works_of(profile, tmp_path, models)
            if not works:
                await _probe_work(profile, tmp_path)
                done.append(PROBE_WORK)
            for work in works:
                out = tmp_path / f"{work.profile}-{work.name}"
                out.mkdir()
                limit = DETECT_TIMEOUT_S if work.profile == "detect" else work.timeout_s
                # A work that does not run is no measurement: a failure raises here.
                await child.run_child(
                    work.argv(out), profile=profile, cwd=out, read=work.read, write=(str(out),), timeout_s=limit
                )
                done.append(work.name)
    ms = round((time.monotonic() - started) * 1000)
    left = settled_group(watch.pgids[-1]) if watch.pgids else []
    zombies = settled_zombies()
    factor = groupwatch.GROUP_LIMIT // sampler.peak if sampler.peak else 0
    fields: dict[str, object] = {
        "key": f"l_02_01_group_peak_{profile}",
        "profile": profile,
        "work": ",".join(done) or DASH,
        "peak": sampler.peak,
        "limit": groupwatch.GROUP_LIMIT,
        "factor": factor,
        "ms": ms,
        "samples": sampler.samples,
        "reason": watch.reason,
        "left": len(left),
        "zombies": len(zombies),
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement(f"l_02_01_group_peak_{profile}", fields)

    assert sampler.peak >= 1, line
    assert watch.reasons == [], line
    assert sampler.peak * PEAK_FACTOR <= groupwatch.GROUP_LIMIT, line
    assert left == [], line
    assert zombies == [], line


# -- (b) the fork flood with the watcher -------------------------------------------------


@pytest.mark.parametrize("profile", FLOOD_PROFILES)
async def test_l_02_01_a_fork_flood_ends_at_the_watcher_in_under_two_seconds(
    profile: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert become_subreaper()
    watch = WatchLog()
    watch.install(monkeypatch)
    out = tmp_path / "flood.json"
    args = _flood_argv(FLOOD_LIMIT, FLOOD_HOLD_S, out)
    with caplog.at_level(logging.DEBUG), GroupPeak(watch.live, groupwatch.GROUP_LIMIT) as sampler:
        run = asyncio.ensure_future(
            child.run_child(
                args, profile=profile, cwd=tmp_path, write=(str(tmp_path),), timeout_s=WATCHED_FLOOD_TIMEOUT_S
            )
        )
        first = await _answer(out, run, done=False, limit_s=FIRST_ANSWER_S)
        beat, beat_ms = await asyncio.to_thread(_heartbeat)
        beat_group = len(await asyncio.to_thread(_group, int(first["pgid"])))
        error = await ended(run)
        returned = time.monotonic()
    answer = _read(out) or first
    pgid = int(answer["pgid"])
    left = await asyncio.to_thread(settled_group, pgid)
    zombies = await asyncio.to_thread(settled_zombies)
    # After the measurement only, so a straggler cannot turn into a finding of a later test.
    await asyncio.to_thread(_collect_group, pgid)
    record = watch_record(caplog.records)
    fields: dict[str, object] = {
        "key": f"l_02_01_flood_watch_{profile}",
        "profile": profile,
        "forked": answer["forked"],
        "peak": sampler.peak,
        "kill_ms_sampler": kill_ms(sampler.over, returned),
        "kill_ms_log": log_ms(sampler.over, record),
        "before_ms": BEFORE_MS,
        "end": end_word(error),
        "left": len(left),
        "zombies": len(zombies),
        "heartbeat_ms": beat_ms,
        "heartbeat_group": beat_group,
        "reason": watch.reason,
        "samples": sampler.samples,
        "timeout_s": WATCHED_FLOOD_TIMEOUT_S,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement(f"l_02_01_flood_watch_{profile}", fields)

    # The group the watcher saw is the group the probe reported, measured apart.
    assert watch.pgids == [pgid], line
    assert sampler.over is not None, f"no sample saw the group over the limit: {line}"
    assert watch.reasons == [groupwatch.OVER_LIMIT], line
    assert isinstance(error, child.ChildFailed), line
    assert error.signal == SIGKILL_NUMBER, line
    assert sampler.peak > groupwatch.GROUP_LIMIT, line
    kill_sampler = kill_ms(sampler.over, returned)
    assert kill_sampler is not None, line
    assert kill_sampler < KILL_MS_GATE, line
    assert record is not None, f"the watcher killed without a line in the log: {line}"
    assert left == [], line
    assert zombies == [], line
    assert beat == HEARTBEAT, line
    assert beat_ms <= HEARTBEAT_MS_GATE, line


# -- (c) and (d): the product path, and the same work with a threshold under its group ---


async def test_l_02_01_the_product_path_runs_untouched_and_the_watcher_is_still_awake(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    corpus: RealCorpus,
) -> None:
    """One real document twice: with the shipped threshold (no intervention) and under its group.

    Both runs in one measurement on purpose: a quiet first run only means
    something when the second one, with nothing changed but the threshold,
    shows that the watcher of this very run would have stepped in.
    """
    assert become_subreaper()
    source = _corpus_docx(corpus)
    lines: list[str] = []

    # (c) the product threshold: the watcher must not touch a normal job.
    watch = WatchLog()
    watch.install(monkeypatch)
    watched = WatchedConvert()
    with caplog.at_level(logging.DEBUG), GroupPeak(watch.live, groupwatch.GROUP_LIMIT) as sampler:
        run = await product_path.run_product(source, PRODUCT_JOB, tmp_path / "product", watched)
    product_left = leftovers(PRODUCT_JOB)
    product_zombies = await asyncio.to_thread(settled_zombies)
    watch_lines = [record for record in caplog.records if record.name == groupwatch.LOGGER.name]
    product: dict[str, object] = {
        "key": "l_02_01_product_watch",
        "doc": source.name,
        "result": run.result,
        "reason": run.reason or DASH,
        "soffice": watched.end or DASH,
        "pages": run.pages,
        "peak": sampler.peak,
        "at_peak": sampler.at_peak,
        "limit": groupwatch.GROUP_LIMIT,
        "watch": watch.reason,
        "log": len(watch_lines),
        "left": len(product_left),
        "zombies": len(product_zombies),
        "ms": run.ms,
    }
    lines.append(measure_line(MEASURE, product))
    record_measurement("l_02_01_product_watch", product)

    # (d) the sensitivity control: a threshold under every group of the one child whose
    # group grows, so that what answers here is the watcher and not the sampling clock.
    # One step under the measured peak was the first try and it held only on arm64: in
    # run 48971066288, from the same code and with limit 4 against peak 5, amd64
    # answered watch=- and arm64 watch=over_limit. The window is measured and stands
    # in the line above as at_peak: 3 samples of SAMPLE_S = 50 ms on amd64 and 4 on
    # arm64, so 150 to 200 ms against a watch that counts every POLL_S = 250 ms. A
    # threshold that depends on hitting that window measures two clocks, not the
    # watcher; the miss itself is Grenze 1 of the module docstring of
    # sandbox/groupwatch.py. With 0 the group lies over the threshold from the first
    # count on, so a quiet watcher here would be a silent one. The threshold reaches
    # SENSITIVE_PROFILE alone, because the children before it keep the product
    # threshold and the job has to end in the renderer, not in the pre-check.
    lowered = 0
    caplog.clear()
    sensitive = WatchLog(limit=lowered, profile=SENSITIVE_PROFILE)
    sensitive.install(monkeypatch)
    sensitive_watched = WatchedConvert()
    with caplog.at_level(logging.DEBUG):
        sensitive_run = await product_path.run_product(source, SENSITIVE_JOB, tmp_path / "sensitive", sensitive_watched)
    sensitive_left = leftovers(SENSITIVE_JOB)
    sensitive_zombies = await asyncio.to_thread(settled_zombies)
    control: dict[str, object] = {
        "key": "l_02_01_sensitivity",
        "doc": source.name,
        "on": SENSITIVE_PROFILE,
        "limit": lowered,
        "peak": sampler.peak,
        "at_peak": sampler.at_peak,
        "result": sensitive_run.result,
        "reason": sensitive_run.reason or DASH,
        "watch": sensitive.reason,
        "left": len(sensitive_left),
        "zombies": len(sensitive_zombies),
    }
    lines.append(measure_line(MEASURE, control))
    record_measurement("l_02_01_sensitivity", control)
    _say(capsys, *lines)
    report = "\n".join(lines)

    # (c): the job went through as it does without a watcher, and nothing was logged.
    assert run.result in {"review", "confirm"}, report
    assert watch.reasons == [], report
    assert watch_lines == [], report
    assert sampler.peak >= 1, report
    assert product_left == [], report
    assert product_zombies == [], report
    # (d): the same work, under every group it can have, and the watcher ends the job.
    assert sensitive.reasons != [], report
    assert sensitive_run.result == "failed", report
    assert sensitive_run.reason == "render_failed", report
    assert sensitive_left == [], report
    assert sensitive_zombies == [], report


# -- (e) the fork and exit chain: the limit of the watcher, measured ---------------------


@pytest.mark.parametrize("profile", FLOOD_PROFILES)
async def test_l_02_01_a_fork_and_exit_chain_passes_the_watcher_and_still_ends(
    profile: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """T-02-62: every child ends at once, the group stays small, and the watcher is blind to it.

    What ends the chain is the wall clock of the run or RLIMIT_CPU of the
    profile, never the watcher. The numbers of this run are the remaining risk
    of AR-02-01.
    """
    assert become_subreaper()
    watch = WatchLog()
    watch.install(monkeypatch)
    out = tmp_path / "churn.json"
    args = _flood_argv(CHURN_FORKS, CHURN_HOLD_S, out, "churn")
    cpu_before = children_cpu_s()
    with caplog.at_level(logging.DEBUG), GroupPeak(watch.live, groupwatch.GROUP_LIMIT) as sampler:
        run = asyncio.ensure_future(
            child.run_child(args, profile=profile, cwd=tmp_path, write=(str(tmp_path),), timeout_s=CHURN_TIMEOUT_S)
        )
        first = await _answer(out, run, done=False, limit_s=FIRST_ANSWER_S)
        beat, beat_ms = await asyncio.to_thread(_heartbeat)
        error = await ended(run)
    cpu_s = round(children_cpu_s() - cpu_before, 1)
    answer = _read(out) or first
    pgid = int(answer["pgid"])
    left = await asyncio.to_thread(settled_group, pgid)
    zombies = await asyncio.to_thread(settled_zombies)
    await asyncio.to_thread(_collect_group, pgid)
    fields: dict[str, object] = {
        "key": f"l_02_01_churn_{profile}",
        "profile": profile,
        "forked": answer["forked"],
        "rounds": answer["rounds"],
        "peak": sampler.peak,
        "limit": groupwatch.GROUP_LIMIT,
        "watch": watch.reason,
        "end": end_word(error),
        "cpu_s": cpu_s,
        "cpu_limit_s": PROFILES[profile].cpu_s,
        "wall_s": CHURN_TIMEOUT_S,
        "left": len(left),
        "zombies": len(zombies),
        "heartbeat_ms": beat_ms,
        "samples": sampler.samples,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement(f"l_02_01_churn_{profile}", fields)

    assert int(answer["forked"]) >= 1, line
    assert int(answer["rounds"]) >= 1, line
    # The whole point: the group never grows, so the watcher has nothing to see.
    assert sampler.peak <= groupwatch.GROUP_LIMIT, line
    assert watch.reasons == [], line
    # It ends all the same: the wall clock (SIGKILL) or RLIMIT_CPU (SIGXCPU).
    assert error is not None, line
    if isinstance(error, child.ChildFailed):
        assert error.signal in {SIGKILL_NUMBER, SIGXCPU_NUMBER}, line
    else:
        assert isinstance(error, child.ChildTimeout), line
    assert left == [], line
    assert zombies == [], line
    assert beat == HEARTBEAT, line


# -- the counter check of the count, and what one count costs ----------------------------


def lost_word(lost: groupwatch.SightLost) -> str:
    """One token for a measure line: lost/<place>/<class>/<errno or ->."""
    return f"lost/{lost.at}/{lost.exc_type}/{DASH if lost.errno is None else lost.errno}"


def both_counts(pgid: int) -> tuple[int, int | str]:
    """The two counts of one moment: the full listing of /proc, and the watcher's own.

    A count of the watcher that lost its sight comes back as the word of
    lost_word(), so the line and the measurement name the place and the error
    instead of a dash; it is no number and so it never equals the listing.
    """
    mine = groupwatch.group_size(pgid, limit=groupwatch.GROUP_LIMIT)
    return len(_group(pgid)), lost_word(mine) if isinstance(mine, groupwatch.SightLost) else mine


async def test_l_02_01_the_count_of_the_watcher_matches_the_full_listing_of_proc(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A real group of our own, counted twice by two different patterns, and once more when it is gone."""
    assert become_subreaper()
    watch = WatchLog()
    watch.install(monkeypatch)
    out = tmp_path / "cross.json"
    args = _flood_argv(CROSS_CHILDREN, CROSS_HOLD_S, out)
    run = asyncio.ensure_future(
        child.run_child(args, profile="render", cwd=tmp_path, write=(str(tmp_path),), timeout_s=CROSS_TIMEOUT_S)
    )
    try:
        answer = await _answer(out, run, done=True, limit_s=CROSS_TIMEOUT_S)
        pgid = int(answer["pgid"])
        full, mine = await asyncio.to_thread(both_counts, pgid)
    finally:
        if not run.done():
            run.cancel()
            with contextlib.suppress(asyncio.CancelledError, child.ChildFailed, child.ChildTimeout):
                await run
    await asyncio.to_thread(_collect_group, pgid)
    after_full, after_mine = await asyncio.to_thread(both_counts, pgid)
    fields: dict[str, object] = {
        "key": "l_02_01_count_cross",
        "pgid": pgid,
        "forked": answer["forked"],
        "full": full,
        "watcher": mine,
        "after_full": after_full,
        "after_watcher": after_mine,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_01_count_cross", fields)

    # Positive control: there really was a group to count (the probe and its children).
    assert full >= CROSS_CHILDREN + 1, line
    assert mine == full, line
    # And once the group is gone, both say so: 0 is not a loss of sight.
    assert (after_full, after_mine) == (0, 0), line
    record_measurement("l_02_01_count_cross_after", {"full": after_full, "watcher": after_mine, "pgid": pgid})


def count_cost_ms(pgid: int, calls: int) -> tuple[float, float]:
    """The mean and the worst of calls counts of the watcher, in milliseconds."""
    times = []
    for _ in range(calls):
        started = time.monotonic()
        groupwatch.group_size(pgid, limit=groupwatch.GROUP_LIMIT)
        times.append((time.monotonic() - started) * 1000)
    return sum(times) / len(times), max(times)


async def test_l_02_01_one_count_costs_little_in_a_small_group_and_in_a_flood(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """What POLL_S is argued with: the cost of one count, with a small group and with a thousand processes.

    The threshold is lifted over the whole flood on purpose here: the subject
    is the cost of counting a large group, which needs the group to stay for
    the length of the measurement.
    """
    assert become_subreaper()
    watch = WatchLog(limit=FLOOD_LIMIT + FLOOD_HEADROOM)
    watch.install(monkeypatch)
    small_out = tmp_path / "small.json"
    small_args = _flood_argv(CROSS_CHILDREN, CROSS_HOLD_S, small_out)
    small_run = asyncio.ensure_future(
        child.run_child(small_args, profile="render", cwd=tmp_path, write=(str(tmp_path),), timeout_s=CROSS_TIMEOUT_S)
    )
    try:
        small_answer = await _answer(small_out, small_run, done=True, limit_s=CROSS_TIMEOUT_S)
        small_pgid = int(small_answer["pgid"])
        small_group = len(await asyncio.to_thread(_group, small_pgid))
        small_mean, small_worst = await asyncio.to_thread(count_cost_ms, small_pgid, COUNT_CALLS)
    finally:
        if not small_run.done():
            small_run.cancel()
            with contextlib.suppress(asyncio.CancelledError, child.ChildFailed, child.ChildTimeout):
                await small_run
    await asyncio.to_thread(_collect_group, small_pgid)

    flood_out = tmp_path / "flood.json"
    flood_args = _flood_argv(FLOOD_LIMIT, FLOOD_HOLD_S, flood_out)
    flood_run = asyncio.ensure_future(
        child.run_child(
            flood_args, profile="detect", cwd=tmp_path, write=(str(tmp_path),), timeout_s=WATCHED_FLOOD_TIMEOUT_S
        )
    )
    try:
        flood_answer = await _answer(flood_out, flood_run, done=True, limit_s=WATCHED_FLOOD_TIMEOUT_S)
        flood_pgid = int(flood_answer["pgid"])
        flood_group = len(await asyncio.to_thread(_group, flood_pgid))
        flood_mean, flood_worst = await asyncio.to_thread(count_cost_ms, flood_pgid, COUNT_CALLS)
    finally:
        if not flood_run.done():
            flood_run.cancel()
            with contextlib.suppress(asyncio.CancelledError, child.ChildFailed, child.ChildTimeout):
                await flood_run
    await asyncio.to_thread(_collect_group, flood_pgid)
    zombies = await asyncio.to_thread(settled_zombies)
    share = round(flood_mean / (groupwatch.POLL_S * 1000) * 100, 3)
    fields: dict[str, object] = {
        "key": "l_02_01_count_cost",
        "group": small_group,
        "small_ms": round(small_mean, 3),
        "small_worst_ms": round(small_worst, 3),
        "flood_group": flood_group,
        "flood_ms": round(flood_mean, 3),
        "flood_worst_ms": round(flood_worst, 3),
        "calls": COUNT_CALLS,
        "poll_s": groupwatch.POLL_S,
        "share": share,
        "forked": flood_answer["forked"],
        "zombies": len(zombies),
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_01_count_cost", fields)

    # Positive control: there was a flood to count, and the lifted threshold let it stand.
    assert flood_group > groupwatch.GROUP_LIMIT, line
    assert watch.reasons == [], line
    assert small_mean < COUNT_COST_GATE_MS, line
    assert flood_mean < COUNT_COST_GATE_MS, line
    assert zombies == [], line


def test_l_02_01_the_module_writes_every_key_the_plan_asks_for() -> None:
    """A gate on the measurement file itself: every key of the plan is in it after the run."""
    out = Path(__file__).resolve().parent / "out" / "measurements.json"
    wanted = {
        "l_02_01_count_cost",
        "l_02_01_count_cross",
        "l_02_01_flood_watch_detect",
        "l_02_01_flood_watch_soffice",
        "l_02_01_product_watch",
        "l_02_01_sensitivity",
        *(f"l_02_01_group_peak_{profile}" for profile in PROFILES),
        *(f"l_02_01_churn_{profile}" for profile in FLOOD_PROFILES),
    }
    data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}

    assert wanted <= set(data), sorted(wanted - set(data))
