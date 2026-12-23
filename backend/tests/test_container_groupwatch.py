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
        at_peak=<n> result=<word> reason=<word|-> watch=<word|-> watch_on=<profile:word|->
        left=<n> zombies=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_churn_<p> profile=<p> forked=<n> rounds=<n> peak=<n>
        watch=<word|-> end=<word> cpu_s=<s> left=<n> zombies=<n> heartbeat_ms=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_count_cross pgid=<n> full=<n> watcher=<n|-> after_full=<n>
        after_watcher=<n|->
    AR-MEASURE ar=L-02-01 key=l_02_01_count_cost group=<n> small_ms=<ms> flood_group=<n>
        flood_ms=<ms> calls=<n> poll_s=<s> share=<percent>

Since quick 261222-owa three more, on a child that ends on its own. Three red
runs of this stage (50503541045, 50609170253, 51004526138) carried the line
"child group not observable" for a child that had ended with 0: the count took
ESRCH at the entry of a collected leader for a loss of sight.

(f) l_02_01_exit_kernel: what the kernel of this runner really answers, on a
    child whose end the test holds in its hand: the entry of a living leader,
    of a zombie, the read of an entry that was opened before the leader was
    collected (ESRCH) and the open after it (ENOENT), and that the count of
    the product takes both for 0. Deterministic, no luck involved.
(g) l_02_01_exit_race: a held leader first, alive until a count of the thread
    saw it live and watched until one saw it gone (the positive controls,
    deterministic since quick 261223-erx); then short children one after the
    other while the thread counts the group of the one that runs, with the
    count of the product and without a pause. Expected: never a loss of
    sight; the line says how often the entry of the leader answered ENOENT
    and how often ESRCH.
(h) l_02_01_exit_product: the same through run_child, with the real watch
    counting without a pause. Expected: every child a success, no answer of
    the watch, no line.
(i) l_02_01_exit_hidden (quick 261222-q5o): a missing entry is "gone" only
    where the kernel says so as well. A folder that is no /proc stands in for
    a /proc that is not mounted: for a living child and for a zombie the count
    is a loss of sight (hidden), for a collected child it is 0. Then a leader
    that ends while a descendant of its group lives: the kernel knows no
    process with its pid, and the count is 0. And what a count on the way of a
    missing entry costs, the only way that asks the kernel a second time.

    AR-MEASURE ar=L-02-01 key=l_02_01_exit_kernel kernel=<release> live=<state> count_live=<n>
        zombie=<state> count_zombie=<n> exit=<n> read_after_collect=<class/errno>
        open_after_collect=<class/errno> count_after=<n> race_read=<class/errno> count_race=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_exit_race children=<n> exit_codes=<codes> counts=<n>
        live=<n> gone=<n> lost=<words|-> leader_ok=<n> enoent=<n> esrch=<n> other=<words|->
        sync_live_ms=<ms> sync_gone_ms=<ms> ms=<n> budget_s=<s> most=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_exit_hidden kernel=<release> asked_live=<there|class/errno>
        blind_live=<word> asked_zombie=<...> blind_zombie=<word> exit=<n> asked_gone=<class/errno>
        blind_gone=<n> real_gone=<n> orphans=<n> asked_orphaned=<class/errno> count_orphaned=<n>
        left=<n> gone_ms=<ms> calls=<n>
    AR-MEASURE ar=L-02-01 key=l_02_01_exit_product profile=<p> children=<n> failures=<words|->
        watch=<word|-> log=<n> counts=<n> live=<n> gone=<n> lost=<words|-> leader_ok=<n>
        enoent=<n> esrch=<n> other=<words|-> zombies=<n> ms=<n> budget_s=<s> most=<n>
"""

import asyncio
import contextlib
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from collections import Counter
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
    # Every answer with the child it was given at, in the order of the run (quick
    # 261222-q5o): reasons alone cannot tell an over_limit at the renderer from a
    # not_observable at the pre-check.
    verdicts: list[tuple[str, str]] = field(default_factory=list)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        async def watch(pgid: int, *, profile: str, **passed: Any) -> str | None:
            self.pgids.append(pgid)
            if self.limit is not None and self.profile in (None, profile):
                passed["limit"] = self.limit
            word = await _REAL_WATCH(pgid, profile=profile, **passed)
            if word is not None:
                self.reasons.append(word)
                self.verdicts.append((profile, word))
            return word

        monkeypatch.setattr(child.groupwatch, "watch", watch)

    def live(self) -> int | None:
        """The group of the child that runs now, or None while none runs."""
        return self.pgids[-1] if self.pgids else None

    @property
    def reason(self) -> str:
        return ",".join(self.reasons) or DASH

    @property
    def verdict(self) -> str:
        """Every answer as <profile>:<word>, one token for a measure line."""
        return ",".join(f"{profile}:{word}" for profile, word in self.verdicts) or DASH


def sensitivity_problems(verdicts: list[tuple[str, str]], profile: str) -> list[str]:
    """Why the answers of a sensitivity run are not the one the control is made for; empty where they are.

    The control lowers the threshold to 0 for one child, so exactly one answer
    is right: over_limit, at that child, once. Until quick 261222-q5o the
    control asked for "any answer" (reasons != []), and in sandbox run
    50609170253 that held although the watch had never judged the renderer:
    the one answer was a not_observable at the pre-check, a child that keeps
    the threshold of the product. Every line here names the child and the
    word, so a red run says what happened without the artifact.
    """
    problems = [
        f"the watch answered {word} at {where}, a child that keeps the threshold of the product"
        for where, word in verdicts
        if where != profile
    ]
    at_profile = [word for where, word in verdicts if where == profile]
    if not at_profile:
        problems.append(f"the watch gave no answer at {profile}, the child whose threshold is lowered")
    elif at_profile != [groupwatch.OVER_LIMIT]:
        problems.append(
            f"the watch answered {','.join(at_profile)} at {profile}, expected {groupwatch.OVER_LIMIT} once"
        )
    return problems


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
        "watch_on": sensitive.verdict,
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
    # (d): the same work, under every group it can have, and the watcher ends the job:
    # over_limit at the renderer, once, and no answer at any child before it. "Any
    # answer" was the condition until quick 261222-q5o and held in run 50609170253
    # on a not_observable at the pre-check.
    assert sensitivity_problems(sensitive.verdicts, SENSITIVE_PROFILE) == [], report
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


# -- a child that ends on its own is never a loss of sight (quick 261222-owa) -------------

# The budgets: a few seconds for the three measurements together, whatever the runner.
# Each loop ends at its time or at its number of children, whichever comes first, and
# each has a floor under which it has measured too little to say anything.
EXIT_RACE_S: Final = 2.0
EXIT_RACE_CHILDREN: Final = 400
EXIT_RACE_FLOOR: Final = 20
EXIT_PRODUCT_S: Final = 3.0
EXIT_PRODUCT_CHILDREN: Final = 24
EXIT_PRODUCT_FLOOR: Final = 3
# /bin/true in the jail of this profile is what _probe_work already runs for it
# (work=probe in l_02_01_group_peak_index_ocr, run 51004526138).
EXIT_PROFILE: Final = "index_ocr"
# The wait for one child of our own to end; a guard, not a measurement.
EXIT_WAIT_S: Final = 10.0
# How a count that kept its sight is named in the tally, and a read that answered.
LIVE: Final = "live"
GONE: Final = "gone"
READ_OK: Final = "ok"
# The two answers of the kernel for a leader that is gone, as error_word() spells them:
# the read of an entry opened before the leader was collected, and the open after it.
READ_AFTER_COLLECT: Final = "ProcessLookupError/3"
OPEN_AFTER_COLLECT: Final = "FileNotFoundError/2"


def error_word(error: OSError) -> str:
    """One token for an error: <class>/<errno or ->. Never its text, which names a path."""
    return f"{type(error).__name__}/{DASH if error.errno is None else error.errno}"


class ExitRace:
    """The counts of the product on children that end, and what the entry of the leader answered to each.

    size() is the count of the product (groupwatch.group_size) with one thing
    added: its reader notes how the first read of every count ended. That is
    the read of the entry of the group leader, the only one whose error
    decides the answer; the reads of the listing behind it are not noted. The
    answers are sorted into live (a number above 0), gone (0) and the word of
    every loss of sight. The tally is kept per count and under a lock, because
    a count of a watch that was cancelled may still run while the next begins.
    """

    def __init__(self, proc: Path = groupwatch.PROC, read: Callable[[Path], str] = groupwatch._read_text) -> None:
        self.proc = proc
        self._read = read
        self._lock = threading.Lock()
        self.answers: Counter[str] = Counter()
        self.leader: Counter[str] = Counter()

    def _note(self, tally: Counter[str], word: str) -> None:
        with self._lock:
            tally[word] += 1

    def tally(self, word: str) -> int:
        """How many counts have answered word so far; read under the lock, for the barrier of a measurement."""
        with self._lock:
            return self.answers[word]

    def size(self, pgid: int, *, limit: int) -> int | groupwatch.SightLost:
        first = [True]

        def read(path: Path) -> str:
            mine, first[0] = first[0], False
            try:
                text = self._read(path)
            except OSError as error:
                if mine:
                    self._note(self.leader, error_word(error))
                raise
            if mine:
                self._note(self.leader, READ_OK)
            return text

        counted = groupwatch.group_size(pgid, limit=limit, proc=self.proc, read=read)
        if isinstance(counted, groupwatch.SightLost):
            self._note(self.answers, lost_word(counted))
        else:
            self._note(self.answers, LIVE if counted else GONE)
        return counted

    @property
    def lost(self) -> list[str]:
        """The word of every loss of sight among the answers; empty where the count never lost it."""
        return sorted(word for word in self.answers if word not in {LIVE, GONE})

    def fields(self) -> dict[str, object]:
        """The tally as fields of a measure line."""
        named = {READ_OK, OPEN_AFTER_COLLECT, READ_AFTER_COLLECT}
        other = sorted(f"{word}x{number}" for word, number in self.leader.items() if word not in named)
        return {
            "counts": sum(self.answers.values()),
            "live": self.answers[LIVE],
            "gone": self.answers[GONE],
            "lost": ",".join(f"{word}x{self.answers[word]}" for word in self.lost) or DASH,
            "leader_ok": self.leader[READ_OK],
            "enoent": self.leader[OPEN_AFTER_COLLECT],
            "esrch": self.leader[READ_AFTER_COLLECT],
            "other": ",".join(other) or DASH,
        }


def exit_race_problems(race: ExitRace, children: int, floor: int, *, needs_gone: bool = True) -> list[str]:
    """Why a measurement on ending children shows the defect or proves nothing; empty where it holds.

    The first line is the finding itself. The other three keep a quiet run
    from passing for a good one: too few children, a counter that never saw a
    living leader (it ran beside the children), or one that never saw the end.
    The last one is left out with needs_gone=False, for the measurement through
    run_child: there the watch is cancelled as soon as the child is collected,
    so whether one more count sees the leader gone is up to the event loop.
    """
    problems = []
    if race.lost:
        problems.append(f"a child that ended was taken for a loss of sight: {','.join(race.lost)}")
    if children < floor:
        problems.append(f"only {children} children ran, under the floor of {floor}")
    if not race.answers[LIVE]:
        problems.append("no count saw a living leader")
    if needs_gone and not race.answers[GONE]:
        problems.append("no count saw a leader that was gone")
    return problems


def _held_child() -> subprocess.Popen[bytes]:
    """A child of our own that leads its group and lives until its stdin is closed; then it ends with 0."""
    cat = shutil.which("cat")
    assert cat is not None, "no cat in the image"
    return subprocess.Popen(  # noqa: S603 - a fixed tool without an argument
        [cat],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def _let_end(held: subprocess.Popen[bytes]) -> None:
    """End of input: cat ends on its own, with 0."""
    assert held.stdin is not None
    held.stdin.close()


def _put_away(held: subprocess.Popen[bytes]) -> None:
    """Whatever happened before: this child of ours is gone and collected afterwards."""
    if held.poll() is None:
        held.kill()
        held.wait(timeout=EXIT_WAIT_S)


def _until_seen(race: ExitRace, word: str, *, deadline_s: float = EXIT_WAIT_S) -> int:
    """Wait until a count of the race has answered word; how long that took, in ms.

    The barrier of the exit race measurement (quick 261223-erx): its positive
    controls must not hang on the tempo of the runner. The held leader lives
    until this barrier saw the answer live, so live=0 can only mean a counting
    thread that does not count, never a runner too slow for the life of a
    short child (run 51309656625, arm64: live=0 over 112620 counts, where the
    same code had answered live=2 in the morning).
    """
    started = time.monotonic()
    while race.tally(word) == 0 and time.monotonic() - started < deadline_s:
        time.sleep(0.001)
    assert race.tally(word) > 0, f"no count answered {word} within {deadline_s}s"
    return round((time.monotonic() - started) * 1000)


def _state(stat: bytes) -> str:
    """The state letter of a stat line: the first field behind the command."""
    return stat.decode("ascii", "replace").rpartition(")")[2].split()[0]


def test_l_02_01_the_kernel_says_gone_in_two_ways_and_the_count_takes_both_for_zero(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The answers of this kernel for a leader that ends, and the count of the product on each of them.

    The fix of quick 261222-owa rests on a reading of fs/proc/base.c: the read
    of an entry that was opened before its task was collected answers ESRCH,
    the open after it ENOENT, and a zombie answers like a living process. Here
    the kernel of the runner says so itself, on a child whose end is in the
    hand of the test (cat, which ends when its input does), so nothing depends
    on a race being hit. The last step puts the same order of events into the
    count of the product: its reader opens the entry of the leader, the child
    ends and is collected, and only then comes the read. On the code before
    the fix that count answered a loss of sight.
    """
    if sys.platform == "win32":
        pytest.fail("this measurement needs the Linux kernel")
    limit = groupwatch.GROUP_LIMIT
    held = _held_child()
    stat = groupwatch.PROC / str(held.pid) / "stat"
    early = os.open(stat, os.O_RDONLY)
    try:
        live = _state(stat.read_bytes())
        count_live = groupwatch.group_size(held.pid, limit=limit)
        _let_end(held)
        # Ended and not collected: WNOWAIT leaves the zombie where it is.
        os.waitid(os.P_PID, held.pid, os.WEXITED | os.WNOWAIT)
        zombie = _state(stat.read_bytes())
        count_zombie = groupwatch.group_size(held.pid, limit=limit)
        code = held.wait(timeout=EXIT_WAIT_S)
        # Opened while the leader lived, never read so far, read after it was collected.
        try:
            read_after = _state(os.read(early, 4096))
        except OSError as error:
            read_after = error_word(error)
    finally:
        os.close(early)
        _put_away(held)
    try:
        os.close(os.open(stat, os.O_RDONLY))
        open_after = "opened"
    except OSError as error:
        open_after = error_word(error)
    count_after = groupwatch.group_size(held.pid, limit=limit)

    second = _held_child()
    straddled: list[str] = []

    def straddling(path: Path) -> str:
        """The reader of the product; for the leader, once, the child is collected between open and read."""
        if straddled or path.parent.name != str(second.pid):
            return groupwatch._read_text(path)
        descriptor = os.open(path, os.O_RDONLY)
        try:
            _let_end(second)
            second.wait(timeout=EXIT_WAIT_S)
            try:
                text = os.read(descriptor, 4096).decode("ascii", "replace")
            except OSError as error:
                straddled.append(error_word(error))
                raise
            straddled.append("read")
            return text
        finally:
            os.close(descriptor)

    try:
        counted = groupwatch.group_size(second.pid, limit=limit, read=straddling)
    finally:
        _put_away(second)
    count_race = lost_word(counted) if isinstance(counted, groupwatch.SightLost) else counted

    fields: dict[str, object] = {
        "key": "l_02_01_exit_kernel",
        "kernel": os.uname().release,
        "live": live,
        "count_live": count_live if isinstance(count_live, int) else lost_word(count_live),
        "zombie": zombie,
        "count_zombie": count_zombie if isinstance(count_zombie, int) else lost_word(count_zombie),
        "exit": code,
        "read_after_collect": read_after,
        "open_after_collect": open_after,
        "count_after": count_after if isinstance(count_after, int) else lost_word(count_after),
        "race_read": ",".join(straddled) or DASH,
        "count_race": count_race,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_01_exit_kernel", fields)

    # Positive control: the child was really there, alone in its group, and ended on its own.
    assert live in {"S", "R"}, line
    assert count_live == 1, line
    assert code == 0, line
    # A leader that has ended and is not collected answers, and is counted like a living one.
    assert zombie == "Z", line
    assert count_zombie == 1, line
    # The two answers of the kernel for a leader that is gone, each at its own call.
    assert read_after == READ_AFTER_COLLECT, line
    assert open_after == OPEN_AFTER_COLLECT, line
    assert count_after == 0, line
    # And the order of events of the three red runs, through the count of the product:
    # the reader really met ESRCH, and the answer is the honest 0.
    assert straddled == [READ_AFTER_COLLECT], line
    assert count_race == 0, line


def test_l_02_01_a_child_that_ends_is_never_a_loss_of_sight_for_the_count(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Many short children, and the count of the product without a pause on the one that runs.

    The measurement above is certain and narrow. This one is wide: every child
    here ends at a moment nobody picked, while a thread counts its group as
    fast as it can, so the collection of the child falls before, into and
    behind the reads of the count. Whatever the entry of the leader answers
    then, the count must never call it a loss of sight. How often it answered
    ENOENT and how often ESRCH stands in the line; esrch=0 would only say that
    this run did not hit the window, which is why nothing is asserted on it.

    The positive controls do not race (quick 261223-erx): before the short
    children, a held leader of our own lives until a count saw it live and
    stays the watched pid until a count saw it gone, both behind _until_seen.
    Whether a count falls into the life of a short child is the runner's luck
    (run 51309656625, arm64: live=0 over 112620 counts); whether the thread
    counts at all is not, and only that is what the controls must prove.
    """
    true = shutil.which("true")
    assert true is not None, "no /bin/true in the image"
    race = ExitRace()
    watched = [0]
    stop = threading.Event()

    def counting() -> None:
        while not stop.is_set():
            pgid = watched[0]
            if pgid:
                race.size(pgid, limit=groupwatch.GROUP_LIMIT)

    thread = threading.Thread(target=counting, daemon=True)
    codes: Counter[int] = Counter()
    started = time.monotonic()
    thread.start()
    try:
        # The positive controls first, deterministic: a held leader whose end is
        # in the hand of the test. It lives until a count of the thread saw it
        # live, and it stays the watched pid until a count saw it gone; only the
        # race below is left to the tempo of the runner.
        held = _held_child()
        try:
            watched[0] = held.pid
            sync_live_ms = _until_seen(race, LIVE)
            _let_end(held)
            codes[held.wait(timeout=EXIT_WAIT_S)] += 1
            sync_gone_ms = _until_seen(race, GONE)
        finally:
            _put_away(held)
        started = time.monotonic()
        while sum(codes.values()) < EXIT_RACE_CHILDREN and time.monotonic() - started < EXIT_RACE_S:
            short = subprocess.Popen(  # noqa: S603 - a fixed tool without an argument
                [true],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            watched[0] = short.pid
            codes[short.wait(timeout=EXIT_WAIT_S)] += 1
    finally:
        stop.set()
        thread.join(timeout=EXIT_WAIT_S)
    ms = round((time.monotonic() - started) * 1000)
    children = sum(codes.values())
    fields: dict[str, object] = {
        "key": "l_02_01_exit_race",
        "children": children,
        "exit_codes": ",".join(f"{code}x{number}" for code, number in sorted(codes.items())) or DASH,
        **race.fields(),
        "sync_live_ms": sync_live_ms,
        "sync_gone_ms": sync_gone_ms,
        "ms": ms,
        "budget_s": EXIT_RACE_S,
        "most": EXIT_RACE_CHILDREN,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_01_exit_race", fields)

    assert not thread.is_alive(), line
    # Every child ended on its own, with 0: that is the case the count must not misread.
    assert set(codes) == {0}, line
    assert exit_race_problems(race, children, EXIT_RACE_FLOOR) == [], line


# What the kernel answered to the question whether a process is there, where it had no error.
THERE: Final = "there"
# The count for a child whose entry is missing while the kernel says it is there.
HIDDEN_WORD: Final = "lost/hidden/FileNotFoundError/2"


def _asked(pid: int) -> str:
    """The answer of the kernel to the question of the product, as one token."""
    try:
        groupwatch._probe(pid)
    except OSError as error:
        return error_word(error)
    return THERE


def _count_word(counted: int | groupwatch.SightLost) -> int | str:
    return lost_word(counted) if isinstance(counted, groupwatch.SightLost) else counted


def test_l_02_01_a_missing_entry_is_gone_only_where_the_kernel_says_so_as_well(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The second witness of quick 261222-q5o, asked of the kernel of this runner.

    Until then a missing entry alone was "gone": without a /proc the watch
    counted 0 at every poll for a child that was alive. /proc cannot be taken
    away from a running test, so a folder that holds no entry stands in for
    it; what is real here is the child, its end, and the kernel's answer to
    signal 0. The second half is the case the decision of quick 261222-owa
    names: the leader is collected, a descendant of its group still lives.
    The kernel then knows no process with the pid of the leader, although the
    group still carries it, and the count stays 0; the descendant is ended by
    the collector, as reap_group does in the product.
    """
    if sys.platform == "win32":
        pytest.fail("this measurement needs the Linux kernel")
    assert become_subreaper()
    limit = groupwatch.GROUP_LIMIT
    blind = tmp_path / "not-proc"
    blind.mkdir()
    held = _held_child()
    try:
        asked_live = _asked(held.pid)
        blind_live = _count_word(groupwatch.group_size(held.pid, limit=limit, proc=blind))
        _let_end(held)
        # Ended and not collected: WNOWAIT leaves the zombie where it is.
        os.waitid(os.P_PID, held.pid, os.WEXITED | os.WNOWAIT)
        asked_zombie = _asked(held.pid)
        blind_zombie = _count_word(groupwatch.group_size(held.pid, limit=limit, proc=blind))
        code = held.wait(timeout=EXIT_WAIT_S)
    finally:
        _put_away(held)
    asked_gone = _asked(held.pid)
    blind_gone = _count_word(groupwatch.group_size(held.pid, limit=limit, proc=blind))
    real_gone = _count_word(groupwatch.group_size(held.pid, limit=limit))

    started = time.perf_counter()
    for _ in range(COUNT_CALLS):
        groupwatch.group_size(held.pid, limit=limit)
    gone_ms = (time.perf_counter() - started) * 1000 / COUNT_CALLS

    shell = shutil.which("sh")
    assert shell is not None, "no sh in the image"
    leader = subprocess.Popen(  # noqa: S603 - a fixed tool with a fixed script
        [shell, "-c", "sleep 30 & exit 0"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        leader_code = leader.wait(timeout=EXIT_WAIT_S)
        # Counted with the full listing of test_container_ar_risks.py, not with the count of the watcher.
        orphans = len(_group(leader.pid))
        asked_orphaned = _asked(leader.pid)
        count_orphaned = _count_word(groupwatch.group_size(leader.pid, limit=limit))
    finally:
        _collect_group(leader.pid)
    left = settled_group(leader.pid)

    fields: dict[str, object] = {
        "key": "l_02_01_exit_hidden",
        "kernel": os.uname().release,
        "asked_live": asked_live,
        "blind_live": blind_live,
        "asked_zombie": asked_zombie,
        "blind_zombie": blind_zombie,
        "exit": code,
        "asked_gone": asked_gone,
        "blind_gone": blind_gone,
        "real_gone": real_gone,
        "leader_exit": leader_code,
        "orphans": orphans,
        "asked_orphaned": asked_orphaned,
        "count_orphaned": count_orphaned,
        "left": len(left),
        "gone_ms": round(gone_ms, 3),
        "calls": COUNT_CALLS,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_01_exit_hidden", fields)

    # A child that is there, alive or a zombie: the kernel says so, and a missing entry is a loss of sight.
    assert (asked_live, blind_live) == (THERE, HIDDEN_WORD), line
    assert (asked_zombie, blind_zombie) == (THERE, HIDDEN_WORD), line
    assert code == 0, line
    # A child that was collected: the kernel knows no such process, and the count is the honest 0,
    # with a /proc that shows nothing as well as with the real one.
    assert asked_gone == READ_AFTER_COLLECT, line
    assert (blind_gone, real_gone) == (0, 0), line
    # The leader is collected and a descendant of its group lives (positive control: it was
    # really there). The kernel answers for the pid of the leader, not for the group.
    assert leader_code == 0, line
    assert orphans >= 1, line
    assert asked_orphaned == READ_AFTER_COLLECT, line
    assert count_orphaned == 0, line
    assert left == [], line
    # The way of a missing entry is the only one that asks the kernel twice; it stays far under the gate.
    assert gone_ms < COUNT_COST_GATE_MS, line


async def test_l_02_01_a_child_that_ends_under_a_watch_without_a_pause_is_a_success(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The same through run_child: the real watch, counting without a pause, on children that end with 0.

    This is the way the three red runs went: a child ended on its own, the
    watch answered not_observable, and run_child raised ChildFailed(-9) for a
    child with exit code 0. The watch of the product counts every 250 ms; here
    it counts again as soon as a count is back, so the end of every child
    falls into far more counts than in the product. Nothing else is changed:
    the count is the count of the product, the kill is the real one.
    """
    assert become_subreaper()
    race = ExitRace()
    answers: list[str] = []

    async def watch(pgid: int, *, profile: str, **passed: Any) -> str | None:
        word = await _REAL_WATCH(pgid, profile=profile, poll_s=0.0, size=race.size, **passed)
        if word is not None:
            answers.append(word)
        return word

    monkeypatch.setattr(child.groupwatch, "watch", watch)
    failures: list[str] = []
    children = 0
    started = time.monotonic()
    with caplog.at_level(logging.DEBUG):
        while children < EXIT_PRODUCT_CHILDREN and time.monotonic() - started < EXIT_PRODUCT_S:
            try:
                await _probe_work(EXIT_PROFILE, tmp_path)
            except child.ChildFailed as error:
                failures.append(f"ChildFailed/{error.exit_code}")
            except child.ChildTimeout:
                failures.append("ChildTimeout")
            children += 1
    ms = round((time.monotonic() - started) * 1000)
    watch_lines = [record for record in caplog.records if record.name == groupwatch.LOGGER.name]
    zombies = await asyncio.to_thread(settled_zombies)
    fields: dict[str, object] = {
        "key": "l_02_01_exit_product",
        "profile": EXIT_PROFILE,
        "children": children,
        "failures": ",".join(failures) or DASH,
        "watch": ",".join(answers) or DASH,
        "log": len(watch_lines),
        **race.fields(),
        "zombies": len(zombies),
        "ms": ms,
        "budget_s": EXIT_PRODUCT_S,
        "most": EXIT_PRODUCT_CHILDREN,
    }
    line = measure_line(MEASURE, fields)
    _say(capsys, line)
    record_measurement("l_02_01_exit_product", fields)

    assert failures == [], line
    assert answers == [], line
    assert watch_lines == [], line
    assert exit_race_problems(race, children, EXIT_PRODUCT_FLOOR, needs_gone=False) == [], line
    assert zombies == [], line


def test_l_02_01_the_module_writes_every_key_the_plan_asks_for() -> None:
    """A gate on the measurement file itself: every key of the plan is in it after the run."""
    out = Path(__file__).resolve().parent / "out" / "measurements.json"
    wanted = {
        "l_02_01_count_cost",
        "l_02_01_count_cross",
        "l_02_01_exit_hidden",
        "l_02_01_exit_kernel",
        "l_02_01_exit_product",
        "l_02_01_exit_race",
        "l_02_01_flood_watch_detect",
        "l_02_01_flood_watch_soffice",
        "l_02_01_product_watch",
        "l_02_01_sensitivity",
        *(f"l_02_01_group_peak_{profile}" for profile in PROFILES),
        *(f"l_02_01_churn_{profile}" for profile in FLOOD_PROFILES),
    }
    data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}

    assert wanted <= set(data), sorted(wanted - set(data))
