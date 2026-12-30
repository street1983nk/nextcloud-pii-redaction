"""The one worker of the container: ask for a task, do it, report it.

There is exactly one Runner per process and it holds ``asyncio.Semaphore(1)``:
two rounds never work at the same time (the PHP app enforces the same with its
slot row). A round asks for work only while the PHP app answered the handshake
(``companion.may_work``) and the memory guard admits the largest child of a
task (``admit("soffice")``, the format is unknown before the download). A job
that cannot start for lack of memory stays visibly in the queue; only purge
tasks go on then, over a route of their own (``nc.claim_purge``), because they
start no child and a document must not outlive its job (plan 04-42). When the
queue route answers 403 or 404 (the PHP app was disabled or removed), the
round asks the handshake at once (``companion.check_once``), so the container
reports the companion missing within one round and claims nothing more,
instead of after the next five minute check (plan 18, PLAT-02).

Tasks (01-SKELETON.md):

- ``analyze``: a DOCX or ODT task is refused before anything is downloaded
  when the host lacks seccomp or Landlock (``protection_missing``, L-02-02,
  owner 2026-12-11; this replaces D-02-11, which kept them running with soft
  isolation). A PDF task runs on, because the PDF way never starts
  LibreOffice; the reasons stand at the gate in ``_analyze``.
  Then: source through the job bound gateway, then the pre-check in a
  jailed child (stage ``checking``, SAFE-02). A refusal ends the job with its
  word; a signed PDF the initiator has not confirmed yet ends with
  ``ack(confirm)`` (D-02-04). DOCX/ODT go through the cleaner child first
  (SAFE-03) and LibreOffice only ever sees the cleaned copy. Page 1 as PNG,
  the page count against the one cap of intake.limits (D-02-08). Then the
  position index in the index child (stage ``indexing``) and one OCR child
  per page the index names for OCR (stage ``reading_images`` n of m, plan
  03-13), then ``ack(review)`` with what the pre-check and the cleaner
  changed (D-02-10, D-02-12) and the merged hints. The server process parses
  no user file: it only reads the closed answers of the children and checks
  them again (T-02-15, T-02-49, T-03-32, T-03-34).
- ``apply``: the placeholder PDF without any source, ``ack(verified)`` with
  hash and size.
- ``purge``: delete ``work/<job>``, a leftover LibreOffice profile of the job
  and the state row, then ``ack(purged)``. While a folder is still there,
  nothing is reported and the PHP app hands the task out again.

Everything that touches a foreign file runs in a child (workers/child.py).
While a task runs, a heartbeat repeats the current stage every 30 s, sooner
after one without an answer, which extends the lease; a refused report stops the task (the child is killed by
the cancellation). Once the ack is on its way the heartbeat stops nothing any
more: the PHP app gives the claim free before its answer arrives, so only the
answer to the ack counts (plan 04-42).

Who may delete ``work/<job>`` (plan 04-42): the purge task; an analysis until
its first ack goes out, because it always starts over with an empty folder; an
apply after its ack ``failed`` was taken; and as the second line the runner
itself, once an hour while idle, for folders nobody worked on for
WORK_MAX_AGE_SECONDS (the PHP app is gone or its cron stands), but only after
SWEEP_AFTER_SECONDS without an analysis or an apply. Nobody else: a refused or
lost report of an apply may mean that the job is handed out again, and it
needs its index.
Logs carry ids, words and numbers.
"""

import asyncio
import contextlib
import hashlib
import itertools
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal, overload

from pii_redaction_backend import companion, config, nc
from pii_redaction_backend.index.model import HINTS_FILE, INDEX_DIR, MAX_HINT_COUNT, MAX_HINTS, Hint, HintType
from pii_redaction_backend.intake import limits
from pii_redaction_backend.intake.verdict import OK, VERDICTS
from pii_redaction_backend.model import AckResult, Reason, Stage, Task
from pii_redaction_backend.resources import memory_guard
from pii_redaction_backend.sandbox import probe
from pii_redaction_backend.sandbox.profiles import profile_for
from pii_redaction_backend.store import repo
from pii_redaction_backend.workers import child, soffice

# Two constants of the OCR child; at the top that module imports only the standard
# library and index.model, PyMuPDF only inside its functions (tests/test_server_boundary.py).
from pii_redaction_backend.workers.index_ocr import TESSDATA
from pii_redaction_backend.workers.index_ocr import answer_name as ocr_answer_name
from pii_redaction_backend.workers.pagefiles import page_name

LOGGER = logging.getLogger(__name__)

IDLE_MIN_SECONDS: Final = 1.0
IDLE_MAX_SECONDS: Final = 10.0
HEARTBEAT_SECONDS: Final = 30.0
# A heartbeat without an answer must be given up and sent again while the lease it was
# to extend still runs, 120 s for an analysis (JobMapper::LEASE_ANALYZE), or one lost
# request costs the whole task. So it waits far shorter than any other report
# (nc.ANSWER_SECONDS) and comes again after a short pause: two may get lost in a row. In a
# purge only one (JobMapper::LEASE_PURGE, 60 s); after a second it is handed out again.
HEARTBEAT_ANSWER_SECONDS: Final = 20.0
HEARTBEAT_RETRY_SECONDS: Final = 5.0
# 45 days (owner 2026-12-26, E5): longer than three times 14 days without contact to the
# container, review, hints confirmed, approved, claimed. The attempts of the PHP app to
# place a finished copy are not covered (JobMapper::RETENTION): each begins 14 days of its
# own, so with a cron that runs only every two weeks the copy may be deleted before the
# last one, and the job fails.
WORK_MAX_AGE_SECONDS: Final = 45 * 24 * 60 * 60
SWEEP_EVERY_SECONDS: Final = 3600.0
# The second line waits for this long without an analysis or an apply: far more than the
# longest lease of the PHP app (300 s), so a job that waited has been claimed by then, and
# little enough for a computer that sleeps every night and has work every day.
SWEEP_AFTER_SECONDS: Final = 60 * 60.0
# More wall clock than this between two rounds means that nothing ran. They are 10 s
# apart, and a round without a task ends within ASK_SECONDS.
STANDSTILL_SECONDS: Final = 600
# The claim and, when it finds the PHP app gone, the handshake; each has a limit of its
# own as well (nc.ANSWER_SECONDS, companion.HANDSHAKE_SECONDS).
ASK_SECONDS: Final = 300.0
# state.db itself is broken and stays so, unlike a lock.
_DAMAGED_STATE: Final = frozenset({sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB})
# The names config.work_dir gives, within the integers SQLite takes.
_JOB_FOLDER: Final = re.compile(r"[1-9][0-9]{0,17}")
# Every child runs within the wall clock of its jail profile (sandbox/profiles.py);
# the runner names no time limit of its own.
RENDER_DPI: Final = 120
ACK_ATTEMPTS: Final = 3
ACK_RETRY_SECONDS: Final = 2.0
META_FILE: Final = "meta.json"
VERDICT_FILE: Final = "verdict.json"
SANITIZE_FILE: Final = "sanitize.json"
OUTPUT_FILE: Final = "output.pdf"
# The source, its typed name and the cleaned copy all start with this stem, so
# _remove_sources takes every form of the user file in one sweep.
SOURCE_STEM: Final = "src"
CLEAN_STEM: Final = "src-clean"
# Plausibility caps of the protocol (QueueController::MAX_PAGES): an answer
# beyond them is broken. The page cap for the user is limits.MAX_PAGES (300,
# D-02-08), checked after rendering with its own word too_many_pages.
MAX_PAGES: Final = 100_000
# The PHP app takes no longer side, and the render child makes none.
MAX_SIDE: Final = limits.MAX_RENDER_SIDE
_HTTP_OK: Final = 200
_HTTP_SERVER_ERROR: Final = 500
# The child gave up because a layer of the jail was offered but could not be
# loaded (sandbox/jail.py EXIT_LAYER_FAILED); the admin has to see it (D-02-11).
_EXIT_LAYER_FAILED: Final = 71
# Linux numbers (x86_64 and arm64) of the signals the kernel sends at
# RLIMIT_CPU and RLIMIT_FSIZE; asyncio reports a killed child as minus the number.
_SIGXCPU: Final = 24
_SIGXFSZ: Final = 25
# RLIMIT_CPU ends soffice.bin with SIGKILL at the hard limit, and the soffice
# wrapper reports a child killed by signal n as exit 128 + n: run 46177278034
# measured exit 137 after 125.2 CPU seconds at the 125 s limit (quick 261128-st4).
_SIGKILL: Final = 9
_SHELL_SIGNAL_BASE: Final = 128
# A SIGKILL counts as the CPU limit only with at least the profile's CPU seconds
# minus this slack measured (the kernel checks the limit once a second).
_CPU_SLACK_S: Final = 1.0
# The children that judge the file itself: a limit hit there means the file is too large.
_CHECK_CHILDREN: Final = frozenset({"precheck", "sanitize"})
_VERDICT_KEYS: Final = frozenset({"verdict", "format", "pages", "signed", "ownerProtected"})
_SANITIZE_KEYS: Final = frozenset({"verdict", "macrosRemoved", "externalLinksRemoved"})
# The answers of the index children (plan 03-13, T-03-32, T-03-34): read only up to
# these sizes, with exactly these keys, every hint made again as a Hint.
HINTS_MAX_BYTES: Final = 256 * 1024
OCR_MAX_BYTES: Final = 64 * 1024
MAX_ANSWER_NUMBER: Final = 10**9
# workers/index.py takes "-" for the preview of a PDF (NO_PREVIEW there; the runner
# does not import that module, which reads documents; a test holds both equal).
INDEX_NO_PREVIEW: Final = "-"
_INDEX_KEYS: Final = frozenset({"verdict", "hints", "ocrPages", "chars", "units"})
_OCR_KEYS: Final = frozenset({"verdict", "hints", "words"})
_HINT_KEYS: Final = frozenset({"type", "page", "rect", "count"})
_HINT_WORDS: Final = frozenset(word.value for word in HintType)
_OCR_WORDS: Final = frozenset({HintType.IMAGE_TEXT_OCR, HintType.IMAGE_TEXT_UNREAD, HintType.OCR_LOW_RESOLUTION})
_OCR_FAILED: Final = "failed"
# The position of a word in HintType: the order of the merged hints.
_HINT_ORDER: Final = {word: position for position, word in enumerate(HintType)}
# A file that is not a link and never blocks: a FIFO a taken over child put in
# place of its answer would otherwise hold the open forever. 0 where the
# platform lacks the flag (Windows); the regular-file check below still holds.
_ANSWER_OPEN_FLAGS: Final = (
    os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
)


@dataclass(frozen=True, slots=True)
class ChildRun:
    """The last child that ran: its kind, peak memory and duration, for /status."""

    kind: str
    rss_kb: int
    ms: int


# The one value /status shows; written after every child (key "last").
_LAST_CHILD: dict[str, ChildRun] = {}


def last_child() -> ChildRun | None:
    """The last child that ran in this process, or None before the first."""
    return _LAST_CHILD.get("last")


def next_delay(worked: bool, delay: float) -> float:
    """1 s after work, otherwise twice the last pause, at most 10 s."""
    return IDLE_MIN_SECONDS if worked else min(delay * 2, IDLE_MAX_SECONDS)


def layers_complete(state: probe.SandboxState | None) -> bool:
    """Both protection layers of the jail are active on this host (L-02-02).

    An unknown state (None, before the first probe) counts as a missing layer:
    the gate of _analyze is fail closed and never guesses. In operation None
    cannot happen, because main.py awaits probe.run() before the runner starts.
    """
    return state is not None and state.seccomp == probe.ACTIVE and state.landlock == probe.ACTIVE


class _Abort(Exception):
    """The PHP app refused a report: stop the task, ack nothing."""


class _Fail(Exception):
    """The task ends as failed with a reason of the closed list."""

    def __init__(self, reason: Reason) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Verdict:
    """The checked answer of the pre-check child (workers/precheck.py)."""

    verdict: str
    format: Literal["pdf", "docx", "odt"] | None
    pages: int | None
    signed: bool
    owner_protected: bool


@dataclass(frozen=True, slots=True)
class IndexAnswer:
    """The checked answer of the index child (workers/index.py, hints.json)."""

    hints: tuple[Hint, ...]
    ocr_pages: tuple[int, ...]
    chars: int
    units: int


@dataclass(frozen=True, slots=True)
class OcrAnswer:
    """The checked answer of one OCR child (workers/index_ocr.py, ocr-<page>.json)."""

    failed: bool
    hints: tuple[Hint, ...]
    words: int


@dataclass(frozen=True, slots=True)
class Cleaned:
    """The checked answer of the cleaner child (workers/sanitize.py)."""

    verdict: str
    macros_removed: bool
    external_links_removed: int


def _layer_failed(exc: BaseException) -> bool:
    """True for a child that ended with exit 71: a jail layer was offered but not loadable.

    The one place that decides it (plan 02-31, L-02-09): _child_failure_reason,
    _note_jail, the render step of the analysis and the placeholder child ask here.
    """
    return isinstance(exc, child.ChildFailed) and exc.exit_code == _EXIT_LAYER_FAILED


@overload
def _child_failure_reason(kind: Literal["index_ocr"], exc: Exception) -> Reason | None: ...
@overload
def _child_failure_reason(kind: str, exc: Exception) -> Reason: ...
def _child_failure_reason(kind: str, exc: Exception) -> Reason | None:
    """The word for a child that did not end well.

    Exit 71 is the jail, not the file: protection_broken (L-02-09, plan 02-31),
    in every kind of child and before any other mapping, so a layer failure of
    soffice never reads render_timeout. The user text points to the
    administration; the runner marks the jail as failed besides and the log
    line names only the word. In precheck and sanitize, the time limit and the
    rlimit signals SIGXCPU and SIGXFSZ mean the file asks for more than a safe
    analysis gives: too_large; any other crash there is a file the parsers
    could not take: damaged. In render every failure stays render_failed.

    soffice (quick 261128-st4): stopped by its wall clock (ChildTimeout), by
    SIGXCPU (signal 24 or exit 152, only RLIMIT_CPU sends it) or by SIGKILL
    (signal 9 or exit 137) with measured CPU seconds of at least the profile's
    cpu_s minus _CPU_SLACK_S is render_timeout: the document needs more time
    than a conversion gets. A SIGKILL with less CPU (the OOM killer) and every
    other failure stay render_failed. An abort under the address space limit
    (bad_alloc, std::terminate, SIGABRT, exit 134 or a plain exit 1) is not
    mapped to too_large: an abort has many causes and the dead child leaves no
    VmPeak to tell them apart.

    Quick 261128-v47 (IN-02): the SIGXCPU branch is dead while jail.py sets
    RLIMIT_CPU with soft == hard (the kernel then sends SIGKILL at the limit,
    never SIGXCPU); it stays as defence should the limits ever part.
    ChildTimeout is the wall clock: it cannot tell a hang from work, so both
    are too_large in precheck and sanitize and render_timeout in soffice.

    Quick 261129-74c (L-3): an OOM SIGKILL of soffice reads render_timeout in
    the rare case that it used more than one core within its wall clock (see
    _soffice_out_of_time); both words leave nothing behind.

    Plan 03-13 (owner 16.12.2026: an own, honest word): every failure of the
    index child is index_failed, the wall clock (ChildTimeout), RLIMIT_CPU
    (SIGXCPU or SIGKILL), the OOM killer (SIGKILL), an abort under RLIMIT_AS
    and any other exit alike; never render_failed, render_timeout or
    too_large, because the file passed the pre-check and rendered. The OCR
    child gets no word (None): the caller turns its failure into the hint
    image_text_unread for its page and the job goes on. Exit 71 stays
    protection_broken in both, before anything else.
    """
    if _layer_failed(exc):
        return Reason.PROTECTION_BROKEN
    if kind == "index":
        return Reason.INDEX_FAILED
    if kind == "index_ocr":
        return None
    if kind == "soffice":
        return Reason.RENDER_TIMEOUT if _soffice_out_of_time(exc) else Reason.RENDER_FAILED
    if kind not in _CHECK_CHILDREN:
        return Reason.RENDER_FAILED
    if isinstance(exc, child.ChildTimeout):
        return Reason.TOO_LARGE
    if isinstance(exc, child.ChildFailed) and exc.signal in {_SIGXCPU, _SIGXFSZ}:
        return Reason.TOO_LARGE
    return Reason.DAMAGED


def _soffice_out_of_time(exc: Exception) -> bool:
    """soffice ended by its wall clock or by RLIMIT_CPU (see _child_failure_reason).

    ChildTimeout is the wall clock and cannot tell a hang from work: both are
    render_timeout. The SIGXCPU and exit 152 test is dead while jail.py sets
    RLIMIT_CPU with soft == hard (SIGKILL at the limit), kept as defence; the
    SIGKILL test with the measured cpu_s is the one that fires.

    Quick 261129-74c (L-3): the measured exc.cpu_s is the RUSAGE_CHILDREN
    delta of the run, so it covers every reaped descendant of the soffice run,
    oosplash and the shell included. An OOM SIGKILL reads render_timeout only
    when the run spent at least the profile's cpu_s minus _CPU_SLACK_S of CPU
    within the 120 s wall, which is possible only with more than one core
    busy; rare, and both words leave nothing behind. No behaviour change.
    """
    if isinstance(exc, child.ChildTimeout):
        return True
    if not isinstance(exc, child.ChildFailed):
        return False
    if exc.signal == _SIGXCPU or exc.exit_code == _SHELL_SIGNAL_BASE + _SIGXCPU:
        return True
    killed = exc.signal == _SIGKILL or exc.exit_code == _SHELL_SIGNAL_BASE + _SIGKILL
    limit = profile_for("soffice").cpu_s - _CPU_SLACK_S
    return killed and exc.cpu_s is not None and exc.cpu_s >= limit


Client = Any


class Runner:
    """One claim at a time; every outside effect can be replaced for tests."""

    def __init__(
        self,
        *,
        client_factory: Callable[[], Any] = nc.new_client,
        claim: Callable[[Client], Awaitable[nc.Claim | None]] = nc.claim,
        claim_purge: Callable[[Client], Awaitable[nc.Claim | None]] = nc.claim_purge,
        progress: Callable[..., Awaitable[nc.Outcome]] = nc.progress_outcome,
        ack: Callable[..., Awaitable[nc.Outcome]] = nc.ack_outcome,
        fetch_source: Callable[..., Awaitable[nc.FetchResult]] = nc.fetch_source,
        may_work: Callable[[], bool] = companion.may_work,
        note_queue: Callable[[bool, bool], None] = companion.note_queue,
        note_report: Callable[..., None] = companion.note_report,
        recheck_companion: Callable[[], Awaitable[object]] = companion.check_once,
        admit: Callable[[str], bool] = memory_guard.admit,
        run_child: Callable[..., Awaitable[None]] = child.run_child,
        convert: Callable[..., Awaitable[Path]] = soffice.convert,
        mark_jail_failed: Callable[[], None] = probe.mark_jail_failed,
        sandbox_state: Callable[[], probe.SandboxState | None] = probe.current,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], int] = lambda: int(time.time()),
        state_db: Callable[[], Path] = config.state_db_path,
        work_dir: Callable[[int], Path] = config.work_dir,
    ) -> None:
        self._slot = asyncio.Semaphore(1)
        self._client_factory = client_factory
        self._claim = claim
        self._claim_purge = claim_purge
        self._progress = progress
        self._ack = ack
        self._fetch = fetch_source
        self._may_work = may_work
        self._recheck_companion = recheck_companion
        self._note_queue = note_queue
        self._note_report = note_report
        self._admit = admit
        self._run_child = run_child
        self._convert = convert
        self._mark_jail_failed = mark_jail_failed
        self._sandbox_state = sandbox_state
        self._sleep = sleep
        self._clock = clock
        self._now = now
        self._state_db = state_db
        self._work_dir = work_dir
        self._client: Any = None
        self._swept_at: float | None = None
        # The end of the last analysis or apply, before the first one the start (monotonic clock).
        self._idle_since = 0.0
        # The end of the last round without a task, before the first one the start (monotonic clock).
        self._empty_at = 0.0
        # When the loop was last seen running (wall clock).
        self._seen_at = 0
        # The purges already logged as incomplete, by job and what was left.
        self._incomplete: set[tuple[int, str]] = set()
        self.busy = False
        self.delay = IDLE_MIN_SECONDS

    # -- the loop -----------------------------------------------------------------

    async def run(self, stop: asyncio.Event) -> None:
        """Rounds until ``stop`` is set: 1 s after work, doubling up to 10 s while idle.

        Nothing but the cancellation ends it: without the runner no job is
        worked on and none is purged, and nobody would start it again. The
        client is made in the first round that needs it (run_once), so a CA
        file that is missing for a while costs those rounds and no more.
        """
        self._idle_since = self._empty_at = self._clock()
        self._seen_at = self._now()
        try:
            # No conversion of this container runs yet, so every profile is a leftover of a killed one.
            await self._sweep_profiles()
            while not stop.is_set():
                self._note_standstill()
                try:
                    worked = await self.run_once()
                except Exception as exc:  # the loop must outlive any single round
                    LOGGER.error("runner round failed", extra={"exc_type": type(exc).__name__})
                    worked = False
                if worked:
                    # The time of a task is no standstill, but the host may have slept in it.
                    now = self._now()
                    if now - self._seen_at > STANDSTILL_SECONDS:
                        self._empty_at = self._clock()
                    self._seen_at = now
                else:
                    self._note_standstill()
                    self._empty_at = self._clock()
                # An approved job may wait behind the purges, so the cleanup comes in an
                # empty round. A purge that comes back for ever leaves none: then after an hour.
                if not worked or self._clock() - self._empty_at >= SWEEP_AFTER_SECONDS:
                    await self._tidy()
                self.delay = next_delay(worked, self.delay)
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), timeout=self.delay)
        finally:
            await self._drop_client()

    async def _drop_client(self) -> None:
        client, self._client = self._client, None
        closer = getattr(client, "aclose", None)
        if closer is not None:
            await closer()

    def _note_standstill(self) -> None:
        """Count a host that slept or a paused container like a start.

        Its quiet hours lie before the pause, and a job approved meanwhile or
        shortly before still waits. Only the wall clock shows a pause in both
        cases; one that jumps back changes nothing here.
        """
        now = self._now()
        if now - self._seen_at > STANDSTILL_SECONDS:
            self._idle_since = self._clock()
        self._seen_at = now

    async def run_once(self) -> bool:
        """One round: True when a task was claimed and handled."""
        async with self._slot:
            if not self._may_work():
                return False
            ask = self._claim
            if not self._admit("soffice"):
                LOGGER.info("not enough memory to take a task", extra={"reason": "out_of_memory"})
                ask = self._claim_purge
            answered = False
            claimed: nc.Claim | None = None
            try:
                if self._client is None:
                    self._client = self._client_factory()
                async with asyncio.timeout(ASK_SECONDS):
                    try:
                        claimed = await ask(self._client)
                        answered = True
                    except nc.CompanionGone:
                        # The handshake decides; while it says missing, may_work is
                        # false and the next round asks for nothing.
                        await self._recheck_companion()
                        return False
                    except nc.QueueSilent:
                        return False
            finally:
                self._note_queue(answered, claimed is not None)
                if not answered:
                    # A client reads the CA file of NPA_NC_CERT once, the handshake
                    # reads it every time: after a change only a new client gets through.
                    await self._drop_client()
            if claimed is None:
                return False
            self.busy = True
            try:
                await self._handle(claimed)
            finally:
                self.busy = False
                if claimed.task is not Task.PURGE:
                    self._idle_since = self._clock()
            return True

    async def _tidy(self) -> None:
        """The second line, at most once an hour: old work folders, then leftover profiles.

        A job over the limit may still wait in the queue, after a long time off
        for example, and no answer of the PHP app proves the opposite: it also
        says "nothing" while its one slot is taken. So only time counts, whether
        or not the PHP app answers (owner decision E5): SWEEP_AFTER_SECONDS
        without an analysis or an apply. Purge tasks put nothing off, one that
        cannot go comes back every minute.
        """
        now = self._clock()
        if now - self._idle_since < SWEEP_AFTER_SECONDS:
            return
        if self._swept_at is not None and now - self._swept_at < SWEEP_EVERY_SECONDS:
            return
        self._swept_at = now
        async with self._slot:
            try:
                await asyncio.to_thread(self._sweep_work, self._now())
            except Exception as exc:  # the loop must outlive any single cleanup
                LOGGER.error("cleanup failed", extra={"exc_type": type(exc).__name__})
            await self._sweep_profiles()

    async def _sweep_profiles(self) -> None:
        try:
            await asyncio.to_thread(soffice.sweep_profiles)
        except Exception as exc:  # the loop must outlive any single cleanup
            LOGGER.error("cleanup failed", extra={"exc_type": type(exc).__name__})

    def _sweep_work(self, now: int) -> int:
        """Delete the folder and then the row of every job nobody worked on for WORK_MAX_AGE_SECONDS.

        The age comes from the state row, without one or with a damaged state.db
        from the time of the folder. A locked state.db waits for the next hour.
        No task runs meanwhile: the loop does one thing after the other and the
        caller holds the slot. Returns how many went.
        """
        jobs = _job_folders(self._work_dir(1).parent)
        if not jobs:
            return 0
        try:
            with contextlib.closing(repo.connect(self._state_db())) as connection:
                return self._sweep_jobs(jobs, now, connection)
        except sqlite3.DatabaseError as exc:
            if exc.sqlite_errorcode & 0xFF not in _DAMAGED_STATE:
                raise
            return self._sweep_jobs(jobs, now, None)

    def _sweep_jobs(self, jobs: list[tuple[int, Path, int]], now: int, connection: sqlite3.Connection | None) -> int:
        gone = left = 0
        for job_id, folder, changed in jobs:
            row = None if connection is None else repo.get_job(connection, job_id)
            worked_at = changed if row is None else row["updated_at"]
            if now - worked_at < WORK_MAX_AGE_SECONDS:
                continue
            _remove(folder)
            if _is_gone(folder):
                if connection is not None:
                    repo.delete_job(connection, job_id)
                gone += 1
            else:
                left += 1
        if gone:
            LOGGER.info("old work folders deleted", extra={"count": gone})
        if left:
            LOGGER.warning("old work folders not deleted", extra={"count": left})
        return gone

    # -- one task -----------------------------------------------------------------

    async def _handle(self, job: nc.Claim) -> None:
        started = self._clock()
        LOGGER.info("task claimed", extra={"job_id": job.job_id, "task": job.task.value})
        stage = _StageBox(Stage.WAITING)
        work = asyncio.ensure_future(self._dispatch(job, stage))
        beat = asyncio.ensure_future(self._heartbeat(job, stage, work))
        try:
            await work
        except asyncio.CancelledError:
            if not stage.aborted:
                raise
            LOGGER.info("task stopped by the PHP app", extra={"job_id": job.job_id, "task": job.task.value})
            if job.task is Task.ANALYZE:
                await asyncio.to_thread(_remove, self._work_dir(job.job_id))
        finally:
            beat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await beat
        duration = int((self._clock() - started) * 1000)
        LOGGER.info("task ended", extra={"job_id": job.job_id, "task": job.task.value, "duration_ms": duration})

    async def _dispatch(self, job: nc.Claim, stage: "_StageBox") -> None:
        if job.task is Task.ANALYZE:
            await self._analyze(job, stage)
        elif job.task is Task.APPLY:
            await self._apply(job, stage)
        else:
            await self._purge(job, stage)

    async def _heartbeat(self, job: nc.Claim, stage: "_StageBox", work: "asyncio.Future[None]") -> None:
        """Repeat the current stage while the task runs; a refusal cancels the task until its ack goes out.

        ``closing`` is read when the answer arrives, not when the request goes
        out: a request sent before the ack may be handled after it.

        Only the time limit counts as no answer. The end of the task cancels
        this coroutine, and that goes through (asyncio.timeout tells them apart).
        """
        pause = HEARTBEAT_SECONDS
        while not work.done():
            await self._sleep(pause)
            if work.done():
                return
            try:
                async with asyncio.timeout(HEARTBEAT_ANSWER_SECONDS):
                    outcome = await self._progress(self._client, job, stage.value, stage.done, stage.total)
            except TimeoutError:
                outcome = nc.Outcome.UNREACHABLE
            pause = HEARTBEAT_RETRY_SECONDS if outcome is nc.Outcome.UNREACHABLE else HEARTBEAT_SECONDS
            self._note_outcome(job, outcome, companion.PROGRESS)
            if outcome.stops and not stage.closing:
                stage.aborted = True
                work.cancel()
                return

    def _note_outcome(self, job: nc.Claim, outcome: nc.Outcome, kind: str) -> None:
        """Tell the companion state how a report ended.

        A rejected one came through, and what it says about this one job may be
        the cause; a lost one says nothing about the job.
        """
        self._note_report(outcome.arrived, kind, job.job_id if outcome is nc.Outcome.REJECTED else None)

    async def _report(
        self, job: nc.Claim, stage: "_StageBox", value: Stage, done: int | None, total: int | None
    ) -> None:
        stage.value, stage.done, stage.total = value, done, total
        # reading_images counts the pages with images (plan 03-13); the state row keeps the document pages.
        pages_total = None if value is Stage.READING_IMAGES else total
        await self._db(
            lambda db: repo.upsert_job(
                db, job.job_id, task=job.task, stage=value, now=self._now(), pages_total=pages_total
            )
        )
        outcome = await self._progress(self._client, job, value, done, total)
        self._note_outcome(job, outcome, companion.PROGRESS)
        if outcome.stops:
            raise _Abort

    async def _close(self, job: nc.Claim, stage: "_StageBox", result: AckResult, **fields: Any) -> nc.Outcome:
        """ack, repeated while the instance does not answer; a refusal ends it. Returns how it ended."""
        stage.closing = True
        for attempt in range(1, ACK_ATTEMPTS + 1):
            outcome = await self._ack(self._client, job, result, **fields)
            self._note_outcome(job, outcome, companion.PURGE if job.task is Task.PURGE else companion.CHECK)
            if outcome is nc.Outcome.OK:
                return outcome
            if outcome.stops:
                LOGGER.info("ack refused", extra={"job_id": job.job_id, "status": result.value})
                return outcome
            LOGGER.info("ack not delivered", extra={"job_id": job.job_id, "attempt": attempt})
            if attempt < ACK_ATTEMPTS:
                await self._sleep(ACK_RETRY_SECONDS * attempt)
        return nc.Outcome.UNREACHABLE

    async def _fail(self, job: nc.Claim, stage: "_StageBox", reason: Reason) -> None:
        """ack(failed) and the deletion of what the document left behind.

        An analysis deletes first: the job starts over from the source anyway.
        An apply deletes only once the PHP app took the failure; without that
        the job may be handed out again and needs its index and page images.
        """
        LOGGER.info("task failed", extra={"job_id": job.job_id, "task": job.task.value, "reason": reason.value})
        folder = self._work_dir(job.job_id)
        if job.task is Task.APPLY:
            if await self._close(job, stage, AckResult.FAILED, reason=reason) is nc.Outcome.OK:
                await asyncio.to_thread(_remove_document, folder)
            return
        await asyncio.to_thread(_remove_document, folder)
        await self._close(job, stage, AckResult.FAILED, reason=reason)

    # -- analyze ------------------------------------------------------------------

    async def _analyze(self, job: nc.Claim, stage: "_StageBox") -> None:
        folder = self._work_dir(job.job_id)
        try:
            if job.expected is None:
                # The PHP app names no format: the file is gone or no longer
                # a PDF, DOCX or ODT (plan 02-15). Nothing to download.
                raise _Fail(Reason.UNSUPPORTED_FORMAT)
            if job.expected != "pdf" and not layers_complete(self._sandbox_state()):
                # L-02-02, fail closed before the download (owner 2026-12-11,
                # AR-02-02: "Nachbessern: fail closed"). This replaces D-02-11,
                # which let DOCX and ODT run on through LibreOffice with soft
                # isolation only. The file never enters the container now.
                #
                # Why PDF stays allowed on the same host (owner: "pdf-offen"):
                # 1. The PDF way never starts LibreOffice. The branch below
                #    ("if job.expected == 'pdf'") skips _sanitize and _soffice,
                #    so there is no import filter for foreign formats, no
                #    script machine and no oosplash process tree; the parsers
                #    are the pinned Python libraries in a "python -I" child
                #    with an emptied environment.
                # 2. The measured remaining effect without seccomp is "a taken
                #    over child can open network connections" (AR-02-02). That
                #    surface is much larger in LibreOffice than in PyMuPDF and
                #    pikepdf behind the narrow pre-check (a judgement, not a
                #    measurement: see 02-29-SUMMARY.md).
                # 3. Refusing PDF as well would make the app unusable on such a
                #    host although its main way runs without LibreOffice. The
                #    pre-check child and the render child do keep reading the
                #    file without the network block; that part stays the
                #    accepted remaining effect of AR-02-02 (T-02-72), and the
                #    admin banner keeps naming it.
                #
                # Not checked here: jail != ok. A layer that is offered and
                # fails to load is exit 71 of the child and gets its own word
                # (L-02-09), not this one.
                raise _Fail(Reason.PROTECTION_MISSING)
            await asyncio.to_thread(_fresh_folder, folder)
            await self._report(job, stage, Stage.FETCHING, None, None)
            fetched = await self._fetch(self._client, job, folder / SOURCE_STEM, max_bytes=config.MAX_SOURCE_BYTES)
            # No answer, or that nobody could give one, may come from the storage of this one user,
            # whatever the file; the page of somebody else in its place comes from the way.
            slow = fetched.http_status is None or fetched.http_status >= _HTTP_SERVER_ERROR
            self._note_report(not fetched.lost, companion.FETCH, job.user_id if fetched.lost and slow else job.file_id)
            if fetched.stale:
                # The PHP app already set the job stale; nothing to report.
                await asyncio.to_thread(_remove, folder)
                return
            if not fetched.ok:
                status = fetched.http_status
                if fetched.lost or status is None or (status != _HTTP_OK and not nc.is_refusal(status)):
                    # Nobody decided about the file, the same rule as for every report: the lease
                    # runs out and the job is handed out again, three times at most, and then the
                    # PHP app ends it as repeatedly_stuck. Otherwise the PHP app refused, or its
                    # 200 came without a usable file.
                    await asyncio.to_thread(_remove, folder)
                    return
                raise _Fail(Reason.NOT_READABLE)
            if fetched.sha256 is not None:
                digest = fetched.sha256
                await self._db(
                    lambda db: repo.set_source(db, job.job_id, sha256=digest, size=fetched.size, now=self._now())
                )

            await self._report(job, stage, Stage.CHECKING, None, None)
            verdict = await self._precheck(job, folder, job.expected)
            if verdict.verdict != OK:
                raise _Fail(Reason(verdict.verdict))
            if verdict.signed and not job.confirmed:
                # The signature is lost by any redaction: the user decides
                # first (D-02-04). Confirmed, the job comes back to the queue.
                LOGGER.info("signature needs confirmation", extra={"job_id": job.job_id})
                await asyncio.to_thread(_remove_sources, folder)
                await self._close(job, stage, AckResult.CONFIRM)
                return
            source = await asyncio.to_thread(_name_source, folder, job.expected)
            flags: dict[str, Any]
            if job.expected == "pdf":
                pdf = source
                flags = {"owner_protection_dropped": verdict.owner_protected}
            else:
                clean, cleaned = await self._sanitize(job, folder, source, job.expected)
                flags = {
                    "macros_removed": cleaned.macros_removed,
                    "external_links_removed": cleaned.external_links_removed,
                }
                await self._report(job, stage, Stage.CONVERTING, None, None)
                # LibreOffice only ever opens the cleaned copy (T-02-13).
                pdf = await self._soffice(job, clean, folder)

            await self._report(job, stage, Stage.RENDERING, 0, None)
            args = child.python_child("render", str(pdf), str(folder), str(RENDER_DPI))
            run = self._run_child(args, profile="render", cwd=folder, read=(str(pdf),), write=(str(folder),))
            await self._timed("render", run)
            pages, width, height, _reduced = await asyncio.to_thread(_read_meta, folder / META_FILE)
            if pages > limits.MAX_PAGES:
                # The one page cap (D-02-08); for DOCX and ODT the count exists
                # only now, in the PDF of LibreOffice.
                raise _Fail(Reason.TOO_MANY_PAGES)
            await self._report(job, stage, Stage.RENDERING, 1, pages)

            # The position index (D-03-03), no counter: one child for the whole file.
            await self._report(job, stage, Stage.INDEXING, None, None)
            index = await self._index(job, folder, source, pdf, job.expected, pages)
            hints = list(index.hints)
            if index.ocr_pages:
                total = len(index.ocr_pages)
                await self._report(job, stage, Stage.READING_IMAGES, 0, total)
                for done, page in enumerate(index.ocr_pages, start=1):
                    hints += await self._ocr_page(job, folder, pdf, page)
                    await self._report(job, stage, Stage.READING_IMAGES, done, total)
            merged = _merge_hints(hints)
        except _Abort:
            await asyncio.to_thread(_remove, folder)
            return
        except _Fail as failure:
            await self._fail(job, stage, failure.reason)
            return
        except (child.ChildTimeout, child.ChildFailed, soffice.ConversionFailed, ValueError, OSError) as exc:
            self._note_jail(exc)
            # Exit code, signal and the cleaned stderr tail (child.diagnostic_tail) of a
            # failed child; the other exceptions carry none of them.
            LOGGER.info(
                "render step failed",
                extra={
                    "job_id": job.job_id,
                    "exc_type": type(exc).__name__,
                    "exit_code": getattr(exc, "exit_code", None),
                    "signal": getattr(exc, "signal", None),
                    "stderr_tail": getattr(exc, "stderr_tail", None) or None,
                    # ProfileTemplateMissing: missing, unreadable, unsafe_entry, malformed or conflict, never a path.
                    "reason": exc.reason if isinstance(exc, soffice.ProfileTemplateMissing) else None,
                },
            )
            await self._fail(job, stage, Reason.PROTECTION_BROKEN if _layer_failed(exc) else Reason.RENDER_FAILED)
            return

        # Only the page images stay; the source and the converted PDF go now.
        await asyncio.to_thread(_remove_sources, folder)
        await self._db(lambda db: repo.upsert_job(db, job.job_id, task=job.task, stage=Stage.DONE, now=self._now()))
        await self._close(
            job,
            stage,
            AckResult.REVIEW,
            pages_total=pages,
            etag_seen=fetched.etag,
            image=(width, height),
            hints=merged,
            **flags,
        )

    async def _index(
        self,
        job: nc.Claim,
        folder: Path,
        source: Path,
        pdf: Path,
        fmt: Literal["pdf", "docx", "odt"],
        pages: int,
    ) -> IndexAnswer:
        """The index child on the source (D-03-03) and its checked answer; every failure is its word.

        A PDF is its own shown PDF. DOCX and ODT: the index reads the ORIGINAL
        src.<fmt> for the anchors of the redaction (plan 03-06) and the
        LibreOffice preview for pages and places, never the cleaned copy.
        """
        preview = INDEX_NO_PREVIEW if fmt == "pdf" else str(pdf)
        read = (str(source),) if fmt == "pdf" else (str(source), str(pdf))
        args = child.python_child("index", str(source), fmt, preview, str(folder))
        try:
            run = self._run_child(args, profile="index", cwd=folder, read=read, write=(str(folder),))
            await self._timed("index", run)
        except (child.ChildTimeout, child.ChildFailed) as exc:
            self._note_jail(exc)
            reason = _child_failure_reason("index", exc)
            LOGGER.info(
                "index step failed",
                extra={
                    "job_id": job.job_id,
                    "child": "index",
                    "exc_type": type(exc).__name__,
                    "exit_code": getattr(exc, "exit_code", None),
                    "signal": getattr(exc, "signal", None),
                    "reason": reason.value,
                },
            )
            raise _Fail(reason) from None
        try:
            return await asyncio.to_thread(_read_hints, folder / HINTS_FILE, pages)
        except (ValueError, OSError) as exc:
            LOGGER.info(
                "check answer refused",
                extra={"job_id": job.job_id, "child": "index", "exc_type": type(exc).__name__},
            )
            raise _Fail(Reason.INDEX_FAILED) from None

    async def _ocr_page(self, job: nc.Claim, folder: Path, pdf: Path, page: int) -> list[Hint]:
        """One OCR child for one page of the shown PDF and its checked hints (DOC-04).

        A child that ends hard (wall clock, RLIMIT_CPU, RLIMIT_AS, the OOM
        killer, any exit) or an answer outside its shape gives the hint
        image_text_unread for the page, and the job goes on (T-03-35): the
        reviewer is told instead of silence. Exit 71 ends the job with
        protection_broken: no further child runs without a layer of the jail.
        """
        unread = [Hint(HintType.IMAGE_TEXT_UNREAD, page, None, 1)]
        args = child.python_child("index_ocr", str(pdf), str(page), str(folder))
        try:
            run = self._run_child(
                args, profile="index_ocr", cwd=folder, read=(str(pdf), TESSDATA), write=(str(folder),)
            )
            await self._timed("index_ocr", run)
        except (child.ChildTimeout, child.ChildFailed) as exc:
            self._note_jail(exc)
            reason = _child_failure_reason("index_ocr", exc)
            LOGGER.info(
                "ocr step failed",
                extra={
                    "job_id": job.job_id,
                    "child": "index_ocr",
                    "exc_type": type(exc).__name__,
                    "exit_code": getattr(exc, "exit_code", None),
                    "signal": getattr(exc, "signal", None),
                    "reason": HintType.IMAGE_TEXT_UNREAD.value if reason is None else reason.value,
                },
            )
            if reason is not None:
                raise _Fail(reason) from None
            return unread
        try:
            answer = await asyncio.to_thread(_read_ocr, folder / ocr_answer_name(page), page)
        except (ValueError, OSError) as exc:
            LOGGER.info(
                "check answer refused",
                extra={"job_id": job.job_id, "child": "index_ocr", "exc_type": type(exc).__name__},
            )
            return unread
        return list(answer.hints)

    async def _soffice(self, job: nc.Claim, clean: Path, folder: Path) -> Path:
        """LibreOffice on the cleaned copy; a stopped or failed child becomes its word (quick 261128-st4)."""
        try:
            return await self._timed("soffice", self._convert(clean, folder / "pdf", str(job.job_id)))
        except (child.ChildTimeout, child.ChildFailed) as exc:
            self._note_jail(exc)
            reason = _child_failure_reason("soffice", exc)
            LOGGER.info(
                "render step failed",
                extra={
                    "job_id": job.job_id,
                    "exc_type": type(exc).__name__,
                    "exit_code": getattr(exc, "exit_code", None),
                    "signal": getattr(exc, "signal", None),
                    "stderr_tail": getattr(exc, "stderr_tail", None) or None,
                    "cpu_s": getattr(exc, "cpu_s", None),
                    "reason": reason.value,
                },
            )
            raise _Fail(reason) from None

    async def _precheck(self, job: nc.Claim, folder: Path, expected: Literal["pdf", "docx", "odt"]) -> Verdict:
        """The pre-check child on the source, its answer checked again here (T-02-15)."""
        source = folder / SOURCE_STEM
        answer = folder / VERDICT_FILE
        args = child.python_child("precheck", str(source), expected, str(answer))
        await self._check_child(job, "precheck", args, folder, read=(str(source),))
        try:
            return await asyncio.to_thread(_read_verdict, answer, expected)
        except (ValueError, OSError) as exc:
            LOGGER.info(
                "check answer refused",
                extra={"job_id": job.job_id, "child": "precheck", "exc_type": type(exc).__name__},
            )
            raise _Fail(Reason.DAMAGED) from None

    async def _sanitize(
        self, job: nc.Claim, folder: Path, source: Path, fmt: Literal["pdf", "docx", "odt"]
    ) -> tuple[Path, Cleaned]:
        """The cleaner child: a cleaned copy of a DOCX or ODT beside the source, and its checked answer."""
        clean = folder / f"{CLEAN_STEM}.{fmt}"
        answer = folder / SANITIZE_FILE
        args = child.python_child("sanitize", str(source), fmt, str(clean), str(answer))
        await self._check_child(job, "sanitize", args, folder, read=(str(source),))
        try:
            cleaned = await asyncio.to_thread(_read_sanitize, answer, clean)
        except (ValueError, OSError) as exc:
            LOGGER.info(
                "check answer refused",
                extra={"job_id": job.job_id, "child": "sanitize", "exc_type": type(exc).__name__},
            )
            raise _Fail(Reason.DAMAGED) from None
        if cleaned.verdict != OK:
            raise _Fail(Reason(cleaned.verdict))
        return clean, cleaned

    async def _check_child(
        self, job: nc.Claim, kind: str, args: list[str], folder: Path, *, read: tuple[str, ...]
    ) -> None:
        """Run precheck or sanitize in the jail profile of its kind; a failure becomes its word."""
        try:
            await self._timed(kind, self._run_child(args, profile=kind, cwd=folder, read=read, write=(str(folder),)))
        except (child.ChildTimeout, child.ChildFailed) as exc:
            reason = _child_failure_reason(kind, exc)
            self._note_jail(exc)
            LOGGER.info(
                "check step failed",
                extra={
                    "job_id": job.job_id,
                    "child": kind,
                    "exc_type": type(exc).__name__,
                    "exit_code": getattr(exc, "exit_code", None),
                    "signal": getattr(exc, "signal", None),
                    "reason": reason.value,
                },
            )
            raise _Fail(reason) from None

    def _note_jail(self, exc: BaseException) -> None:
        """Exit 71: a jail layer was offered but not loadable; /status shows jail failed from now on."""
        if _layer_failed(exc):
            self._mark_jail_failed()

    # -- apply --------------------------------------------------------------------

    async def _apply(self, job: nc.Claim, stage: "_StageBox") -> None:
        folder = self._work_dir(job.job_id)
        output = folder / OUTPUT_FILE
        try:
            await self._report(job, stage, Stage.RENDERING, None, None)
            # An earlier run may have left its output; the route serves none until this one is hashed.
            await self._db(lambda db: repo.clear_output(db, job.job_id, now=self._now()))
            await asyncio.to_thread(output.unlink, missing_ok=True)
            if not await asyncio.to_thread((folder / INDEX_DIR).is_dir):
                # A new folder would hide that the state of the review is lost (IN-05).
                raise _Fail(Reason.BACKEND_STATE_LOST)
            args = child.python_child("placeholder", str(output), str(job.job_id))
            run = self._run_child(args, profile="render", cwd=folder, write=(str(folder),))
            await self._timed("placeholder", run)
            digest, size = await asyncio.to_thread(_hash_file, output)
        except _Abort:
            # Nothing is deleted: the lease may only have run out, and the
            # apply runs again on this index. A job that ended gets its purge.
            return
        except _Fail as failure:
            await self._fail(job, stage, failure.reason)
            return
        except (child.ChildTimeout, child.ChildFailed, OSError) as exc:
            self._note_jail(exc)
            LOGGER.info(
                "placeholder step failed",
                extra={
                    "job_id": job.job_id,
                    "exc_type": type(exc).__name__,
                    "exit_code": getattr(exc, "exit_code", None),
                    "signal": getattr(exc, "signal", None),
                },
            )
            await self._fail(job, stage, Reason.PROTECTION_BROKEN if _layer_failed(exc) else Reason.RENDER_FAILED)
            return
        await self._db(lambda db: repo.upsert_job(db, job.job_id, task=job.task, stage=Stage.DONE, now=self._now()))
        await self._db(lambda db: repo.set_output(db, job.job_id, sha256=digest, size=size, now=self._now()))
        await self._close(job, stage, AckResult.VERIFIED, output=(digest, size))

    # -- purge --------------------------------------------------------------------

    async def _purge(self, job: nc.Claim, stage: "_StageBox") -> None:
        folder = self._work_dir(job.job_id)
        profile = soffice.job_profile(str(job.job_id))
        # The PHP app takes no heartbeat of a purge, the job has ended; that must not stop it.
        stage.closing = True
        await asyncio.to_thread(_remove, folder)
        await asyncio.to_thread(soffice.remove_profile, profile)
        folder_gone = await asyncio.to_thread(_is_gone, folder)
        profile_gone = await asyncio.to_thread(_is_gone, profile)
        if not (folder_gone and profile_gone):
            # No report and the row stays: the PHP app hands the purge out again once the lease ran out.
            # That is every minute without end, so one line per job and reason is enough.
            reason = "profile" if folder_gone else "folder"
            if (job.job_id, reason) not in self._incomplete:
                self._incomplete.add((job.job_id, reason))
                LOGGER.warning("purge incomplete", extra={"job_id": job.job_id, "reason": reason})
            return
        self._incomplete -= {(job.job_id, "folder"), (job.job_id, "profile")}
        await self._db(lambda db: repo.delete_job(db, job.job_id))
        await self._close(job, stage, AckResult.PURGED)

    # -- helpers ------------------------------------------------------------------

    async def _timed[T](self, kind: str, step: Awaitable[T]) -> T:
        """Await a child step and remember kind, peak memory and duration."""
        started = self._clock()
        try:
            return await step
        finally:
            ms = int((self._clock() - started) * 1000)
            rss = child.peak_child_rss_kb()
            _LAST_CHILD["last"] = ChildRun(kind=kind, rss_kb=rss, ms=ms)
            LOGGER.info("child ended", extra={"child": kind, "rss_kb": rss, "duration_ms": ms})

    async def _db(self, work: Callable[[Any], None]) -> None:
        path = self._state_db()

        def locked() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            connection = repo.connect(path)
            try:
                work(connection)
            finally:
                connection.close()

        await asyncio.to_thread(locked)


@dataclass
class _StageBox:
    """The stage the heartbeat repeats, shared between the task and its heartbeat.

    ``closing`` is set right before the first ack goes out, for a purge at its
    start, and never taken back.
    """

    value: Stage
    done: int | None = None
    total: int | None = None
    aborted: bool = False
    closing: bool = False


# -- file helpers (run in threads) ----------------------------------------------------


def _fresh_folder(folder: Path) -> None:
    """An empty folder for the job, only the owner may enter (0700)."""
    shutil.rmtree(folder, ignore_errors=True)
    _ensure_folder(folder)


def _ensure_folder(folder: Path) -> None:
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder.chmod(0o700)


def _remove(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)


def _job_folders(root: Path) -> list[tuple[int, Path, int]]:
    """(job id, folder, time of its last change) of every job folder directly in root; links are none."""
    found: list[tuple[int, Path, int]] = []
    # Missing: no job yet, or one that went in this moment; the next hour sees the rest.
    with contextlib.suppress(FileNotFoundError), os.scandir(root) as entries:
        for entry in entries:
            if _JOB_FOLDER.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False):
                changed = int(entry.stat(follow_symlinks=False).st_mtime)
                found.append((int(entry.name), Path(entry.path), changed))
    return found


def _is_gone(path: Path) -> bool:
    """True only when nothing of this name exists, not even a link; an error on the way is no proof."""
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def page_file(n: int) -> str:
    """The file name of the image of page n in the job folder (ValueError below 1).

    The render child writes the images under exactly this name: both go through
    workers.pagefiles.page_name, a module of the standard library only (the
    runner imports no child module).
    """
    return page_name(n)


def _remove_sources(folder: Path) -> None:
    """Delete the source in every form; the page images and meta.json stay."""
    for path in folder.glob(f"{SOURCE_STEM}*"):
        path.unlink(missing_ok=True)
    shutil.rmtree(folder / "pdf", ignore_errors=True)


# What the index step and the render child leave in the job folder (plan 03-13):
# the index, the answers of the index children (with their temp files), the
# candidate list and every page image with meta.json.
_INDEX_LEFTOVERS: Final = (
    f"{HINTS_FILE}*",
    "ocr-*.json*",
    "candidates.json*",
    "page-*.png*",
    f"{META_FILE}*",
)


def _remove_index(folder: Path) -> None:
    """Delete the index, its answers, the page images and meta.json (D-03-03, fail path only).

    They carry document content (the index as text, the page images as
    pixels) and a failed job never shows them, so after a failure nothing of
    the document stays in the volume. The success path keeps them for the
    review and later phases until purge; _remove_sources stays as it is.
    """
    shutil.rmtree(folder / INDEX_DIR, ignore_errors=True)
    for pattern in _INDEX_LEFTOVERS:
        for path in folder.glob(pattern):
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)


def _remove_document(folder: Path) -> None:
    """Everything of the document in the folder of a failed job.

    A failed job never shows its pages (pageImage only in review): the source,
    the index, the answers, the page images and meta.json (D-03-03, plan 03-13)
    and an output nobody verified.
    """
    (folder / OUTPUT_FILE).unlink(missing_ok=True)
    _remove_sources(folder)
    _remove_index(folder)


def _name_source(folder: Path, fmt: str) -> Path:
    """The source renamed to src.<format>, the format the pre-check confirmed; nothing is read."""
    typed = folder / f"{SOURCE_STEM}.{fmt}"
    (folder / SOURCE_STEM).replace(typed)
    return typed


def _answer_object(path: Path, keys: frozenset[str]) -> dict[str, Any]:
    """A child's answer file as an object with exactly these keys, or ValueError."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != keys:
        msg = "answer is not an object with the closed keys"
        raise ValueError(msg)
    return data


def _word(value: object) -> str:
    if not isinstance(value, str) or value not in VERDICTS:
        msg = "answer word outside the closed list"
        raise ValueError(msg)
    return value


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        msg = "answer flag is not a bool"
        raise ValueError(msg)
    return value


def _read_verdict(path: Path, expected: Literal["pdf", "docx", "odt"]) -> Verdict:
    """verdict.json of the pre-check, every field against its list and range (T-02-15).

    ok needs the format the job expects; a PDF has 1 to limits.MAX_PAGES pages,
    DOCX and ODT none yet, and only a PDF may be signed or owner protected. A
    refusal carries no format, no pages and no flag set. Anything else is a
    ValueError, which the runner turns into damaged.
    """
    data = _answer_object(path, _VERDICT_KEYS)
    word = _word(data["verdict"])
    signed = _flag(data["signed"])
    owner = _flag(data["ownerProtected"])
    pages = data["pages"]
    fmt = data["format"]
    if word != OK:
        if fmt is not None or pages is not None or signed or owner:
            msg = "a refusal carries no facts"
            raise ValueError(msg)
        return Verdict(verdict=word, format=None, pages=None, signed=False, owner_protected=False)
    if fmt != expected:
        msg = "format is not the expected one"
        raise ValueError(msg)
    if expected == "pdf":
        if isinstance(pages, bool) or not isinstance(pages, int) or not 1 <= pages <= limits.MAX_PAGES:
            msg = "pages out of range"
            raise ValueError(msg)
    elif pages is not None or signed or owner:
        msg = "an office document has no pages, signature or owner protection yet"
        raise ValueError(msg)
    return Verdict(verdict=word, format=expected, pages=pages, signed=signed, owner_protected=owner)


def _read_sanitize(path: Path, clean: Path) -> Cleaned:
    """sanitize.json of the cleaner, checked; ok also needs the cleaned copy to exist."""
    data = _answer_object(path, _SANITIZE_KEYS)
    word = _word(data["verdict"])
    macros = _flag(data["macrosRemoved"])
    links = data["externalLinksRemoved"]
    if isinstance(links, bool) or not isinstance(links, int) or not 0 <= links <= nc.MAX_LINKS_REMOVED:
        msg = "externalLinksRemoved out of range"
        raise ValueError(msg)
    if word == OK and not clean.is_file():
        msg = "the cleaned copy is missing"
        raise ValueError(msg)
    return Cleaned(verdict=word, macros_removed=macros, external_links_removed=links)


def _read_meta(path: Path) -> tuple[int, int, int, tuple[int, ...]]:
    """pages, width, height and the reduced pages out of the render child's meta.json, each checked.

    reduced names the pages rendered below RENDER_DPI to stay within the pixel
    cap: whole numbers from 1 to pages, at most pages of them, each once. The
    lowered dpi is a matter of the image only, not a notice for the user.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        msg = "meta.json is not an object"
        raise ValueError(msg)
    values = []
    for key, ceiling in (("pages", MAX_PAGES), ("width", MAX_SIDE), ("height", MAX_SIDE)):
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= ceiling:
            msg = "meta.json value out of range"
            raise ValueError(msg)
        values.append(value)
    pages = values[0]
    reduced = data.get("reduced")
    if (
        not isinstance(reduced, list)
        or len(reduced) > pages
        or len(set(reduced)) != len(reduced)
        or not all(type(number) is int and 1 <= number <= pages for number in reduced)
    ):
        msg = "meta.json reduced is not a list of page numbers"
        raise ValueError(msg)
    return pages, values[1], values[2], tuple(reduced)


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _value in pairs]
    if len(set(keys)) != len(keys):
        msg = "answer repeats a key"
        raise ValueError(msg)
    return dict(pairs)


def _no_constant(_name: str) -> object:
    msg = "answer holds NaN or Infinity"
    raise ValueError(msg)


def _capped_object(path: Path, keys: frozenset[str], cap: int) -> dict[str, Any]:
    """A child's answer of at most cap bytes as an object with exactly these keys, or ValueError.

    The size is checked on the open file before a byte is read, the read
    itself stops at cap + 1 bytes, the path may not be a link and must be a
    regular file. Duplicate keys, NaN and Infinity are refused. No message
    repeats a byte of the file (T-03-34).
    """
    fd = os.open(path, _ANSWER_OPEN_FLAGS)
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode):
            msg = "answer is not a regular file"
            raise ValueError(msg)
        if info.st_size > cap:
            msg = "answer is larger than its cap"
            raise ValueError(msg)
        raw = handle.read(cap + 1)
    if len(raw) > cap:
        msg = "answer is larger than its cap"
        raise ValueError(msg)
    try:
        data = json.loads(raw, object_pairs_hook=_no_duplicate_keys, parse_constant=_no_constant)
    except (UnicodeDecodeError, json.JSONDecodeError):
        msg = "answer is not JSON"
        raise ValueError(msg) from None
    if not isinstance(data, dict) or set(data) != keys:
        msg = "answer is not an object with the closed keys"
        raise ValueError(msg)
    return data


def _whole(value: object, low: int, high: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        msg = f"answer {what} out of range"
        raise ValueError(msg)
    return value


def _hint(value: object, pages: int) -> Hint:
    """One hint of a child's answer, made again as a Hint (which checks rect and count)."""
    if not isinstance(value, dict) or set(value) != _HINT_KEYS:
        msg = "hint is not an object with the closed keys"
        raise ValueError(msg)
    word = value["type"]
    if not isinstance(word, str) or word not in _HINT_WORDS:
        msg = "answer word outside the closed list"
        raise ValueError(msg)
    page = value["page"]
    if page is not None:
        page = _whole(page, 1, pages, "hint page")
    rect = value["rect"]
    if rect is not None:
        if not isinstance(rect, list):
            msg = "hint rect is not a list"
            raise ValueError(msg)
        rect = tuple(rect)
    return Hint(HintType(word), page, rect, value["count"])  # pyright: ignore[reportArgumentType]


def _hints(value: object, pages: int) -> tuple[Hint, ...]:
    if not isinstance(value, list) or len(value) > MAX_HINTS:
        msg = f"answer hints is not a list of at most {MAX_HINTS}"
        raise ValueError(msg)
    return tuple(_hint(item, pages) for item in value)


def _read_hints(path: Path, pages: int) -> IndexAnswer:
    """hints.json of the index child, every field against its list and range (T-03-34).

    Exactly verdict, hints, ocrPages, chars and units; verdict ok (the child
    writes no other word, it ends with exit 2 instead); at most MAX_HINTS
    hints, each a Hint with a page of 1 to pages; ocrPages strictly rising
    within 1 to pages; chars and units whole numbers 0 to MAX_ANSWER_NUMBER.
    Anything else is a ValueError, which the runner turns into index_failed.
    """
    data = _capped_object(path, _INDEX_KEYS, HINTS_MAX_BYTES)
    if data["verdict"] != OK:
        msg = "index answer is not ok"
        raise ValueError(msg)
    hints = _hints(data["hints"], pages)
    ocr = data["ocrPages"]
    if not isinstance(ocr, list):
        msg = "answer ocrPages is not a list"
        raise ValueError(msg)
    ocr_pages = tuple(_whole(number, 1, pages, "ocr page") for number in ocr)
    if any(left >= right for left, right in itertools.pairwise(ocr_pages)):
        msg = "answer ocrPages is not strictly rising"
        raise ValueError(msg)
    chars = _whole(data["chars"], 0, MAX_ANSWER_NUMBER, "chars")
    units = _whole(data["units"], 0, MAX_ANSWER_NUMBER, "units")
    return IndexAnswer(hints=hints, ocr_pages=ocr_pages, chars=chars, units=units)


def _read_ocr(path: Path, page: int) -> OcrAnswer:
    """ocr-<page>.json of one OCR child, checked (T-03-34, T-03-35).

    Exactly verdict, hints and words; verdict ok or failed; only the three OCR
    words, each with the page of this run; failed carries image_text_unread
    and ok does not (workers/index_ocr.py writes it so); words a whole number
    0 to MAX_ANSWER_NUMBER. Anything else is a ValueError, which the runner
    turns into image_text_unread for the page.
    """
    data = _capped_object(path, _OCR_KEYS, OCR_MAX_BYTES)
    verdict = data["verdict"]
    if verdict not in {OK, _OCR_FAILED}:
        msg = "answer word outside the closed list"
        raise ValueError(msg)
    hints = _hints(data["hints"], page)
    if any(hint.type not in _OCR_WORDS or hint.page != page for hint in hints):
        msg = "ocr answer holds a hint of another kind or page"
        raise ValueError(msg)
    failed = verdict == _OCR_FAILED
    if failed != any(hint.type is HintType.IMAGE_TEXT_UNREAD for hint in hints):
        msg = "ocr answer verdict and image_text_unread disagree"
        raise ValueError(msg)
    words = _whole(data["words"], 0, MAX_ANSWER_NUMBER, "words")
    return OcrAnswer(failed=failed, hints=hints, words=words)


def _hint_key(hint: Hint) -> tuple[int, int, tuple[int, ...]]:
    """Order of the merged hints: HintType, then page (no page first), then the rectangle."""
    return (_HINT_ORDER[hint.type], 0 if hint.page is None else hint.page, () if hint.rect is None else hint.rect)


def _joined(word: HintType, page: int | None, group: list[Hint]) -> Hint:
    """One hint for a group: the union rectangle (none when one lacks it) and the sum of the counts."""
    rects = [hint.rect for hint in group]
    union: tuple[int, int, int, int] | None = None
    if page is not None and rects and all(rect is not None for rect in rects):
        boxes = [rect for rect in rects if rect is not None]
        union = (
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            max(box[2] for box in boxes),
            max(box[3] for box in boxes),
        )
    return Hint(word, page, union, min(sum(hint.count for hint in group), MAX_HINT_COUNT))


def _merge_hints(hints: Iterable[Hint]) -> list[Hint]:
    """The hints of all answers of a job, at most MAX_HINTS, in the order HintType, then page.

    Within the cap every hint stays as it is. Above it, first every word and
    page becomes one hint with the union rectangle and the summed count; when
    that is still too many, the word with the most hints left loses its pages,
    one word at a time, until the list fits. So every word that occurs stays
    with at least one hint, and the sum per word stays (capped at
    MAX_HINT_COUNT). There are fewer words than MAX_HINTS, so it always ends.
    """
    merged = sorted(hints, key=_hint_key)
    if len(merged) <= MAX_HINTS:
        return merged
    by_page: dict[tuple[HintType, int | None], list[Hint]] = {}
    for hint in merged:
        by_page.setdefault((hint.type, hint.page), []).append(hint)
    merged = sorted((_joined(word, page, group) for (word, page), group in by_page.items()), key=_hint_key)
    while len(merged) > MAX_HINTS:
        per_word: dict[HintType, list[Hint]] = {}
        for hint in merged:
            per_word.setdefault(hint.type, []).append(hint)
        word = max(per_word, key=lambda key: (len(per_word[key]), -_HINT_ORDER[key]))
        rest = [hint for hint in merged if hint.type is not word]
        merged = sorted([*rest, _joined(word, None, per_word[word])], key=_hint_key)
    return merged


def _hash_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
            size += len(chunk)
    if size == 0:
        msg = "empty output"
        raise OSError(msg)
    return digest.hexdigest(), size
