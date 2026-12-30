"""Is the PHP app there? The container side of the counterpart state (PLAT-02).

The PHP app (the companion) owns the file action, the jobs, the queue and the
job bound gateway; without it the container has nothing to work for and no
way to read a file. The container asks the handshake route of the PHP app
(nc.fetch_handshake) at its start, every five minutes while all is well and
more often while it is not (_due), and keeps one of three states:

- ``ok``: the PHP app answered 200 with a version that looks like a version.
  Whether that version matches this backend (lockstep) is judged by /status,
  which shows both.
- ``missing``: the PHP app answered 404 (not installed or not enabled) or 403
  (it does not take this container for its backend), three questions in a row
  got no answer, or no question got a good answer for
  DOUBT_UNTIL_MISSING_SECONDS, whatever came instead.
- ``unknown``: nothing asked yet, or for a shorter time an answer without a
  valid version, fewer than three failures in a row, or a 412: AppAPI has not
  enabled this container yet (it asks at its start, before the enable call).

There is never more than one handshake under way: everybody who asks waits for
the same one, and /status waits only STATUS_WAIT_SECONDS for it. The handshake
itself ends after HANDSHAKE_SECONDS, because nobody who waits can end it.

The runner only claims work while the state is ``ok`` (``may_work``).
A change of state is logged once, with the state and a reason code only; no
URL, no path, no answer content.

The handshake is a GET, the queue is asked with a POST, and something in
between can stop only the second. So the runner tells how its questions ended
(``note_queue``): mostly no answer of the queue for DOUBT_UNTIL_MISSING_SECONDS while
the handshake is ok, and /status says ``missing`` as well (``reported``).
``may_work`` stays with the handshake, or the runner would stop asking and
never learn that the queue is back.

The reports about a task have times of their own (``note_report``), one for each
kind: with the one that closes a task lost, the PHP app hands the same task out
again and again, and each time the queue answers well. The stages of a check
count too, because one check can take longer than REPORT_MEMORY_SECONDS.

The source of a check is one more kind (FETCH): with something in between that
answers for the file route alone, every check would end without a result and
all else would look well. But one file can be the cause itself, for example on
a storage that hangs. So such a loss names what it is about and counts only
once two different ones are lost and none arrived in between. The same holds
for a report the PHP app rejects (nc.Outcome.REJECTED): what it says about its
one job may be the cause, and that must not close the checks of everybody.
"""

import asyncio
import logging
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Final

from pii_redaction_backend import nc

LOGGER = logging.getLogger(__name__)

OK: Final = "ok"
MISSING: Final = "missing"
UNKNOWN: Final = "unknown"

# The kinds of reports (note_report); FETCH is the way of the source to the container.
CHECK: Final = "check"
PURGE: Final = "purge"
PROGRESS: Final = "progress"
FETCH: Final = "fetch"

CHECK_INTERVAL_SECONDS: Final = 300
# While the state is not ok the periodic check asks again this soon: right after
# the start, before AppAPI enabled the container, and after an outage, because
# the queue stands until the next good answer. The runner asks for nothing
# meanwhile, so the server gets fewer requests than from a container at work,
# which asks for a task every ten seconds.
RETRY_SECONDS: Final = 15
# After a clear no of the PHP app (403, 404): it logs each 403, and only an admin
# can change the answer.
REFUSED_RETRY_SECONDS: Final = 60
# /status asks again when the last ok is older than this, so a change shows
# up in the admin section without waiting for the next periodic round.
STALE_SECONDS: float = 30.0
# How long /status waits for a handshake before it answers with the last known
# state. ExAppService::STATUS_TIMEOUT_SECONDS gives the whole answer 1.5 s; the
# rest is for the way through AppAPI and HaRP.
STATUS_WAIT_SECONDS: float = 1.0
# The whole handshake, from the connection to the last byte. httpx limits only
# each read (nc.py), so an answer that drips would never end. Longer than one
# read and the connection may take together.
HANDSHAKE_SECONDS: float = 90.0
FAILURES_UNTIL_MISSING: Final = 3
# This long without one good answer is no start any more: a proxy strips the
# headers of AppAPI, NEXTCLOUD_URL leads to a page that answers everything with
# 200, the secret is wrong. AppAPI marks the container enabled before it calls
# /enabled, and that call starts the time anew (enable_changed), so a good
# container is through at the next question, at most RETRY_SECONDS later. Five
# minutes are twenty such questions, and still soon enough for the admin who
# has just set the app up.
DOUBT_UNTIL_MISSING_SECONDS: Final = 300.0
# An empty queue takes back one question without an answer, not all of them: when
# the answer with a task gets lost, the PHP app has handed the task out already
# and says "nothing" to the next question. No more than this many count, so after
# an outage as many rounds are enough, less than a minute.
DOUBT_MAX_WEIGHT: Final = 5
# So long after the last lost report the lost ones count no more. While they do,
# no new check starts, so after the repair there may be nothing left to report.
# Longer than the way from one lost report to the next: three attempts of
# nc.ANSWER_SECONDS each, or the longest lease of the PHP app (300 s). Only the
# ends of two long checks can lie further apart.
REPORT_MEMORY_SECONDS: Final = 900.0
_MISSING_STATUS: Final = frozenset({403, 404})
# AppAPI's answer to a call from an ExApp it has not enabled (yet).
_EXAPP_DISABLED: Final = 412
_OK_STATUS: Final = 200
_NOT_FOUND: Final = "not_found"
_FORBIDDEN: Final = "forbidden"
_FAILED: Final = "failed"
# The same shape the PHP app accepts for a version (ExAppService VERSION_PATTERN).
VERSION_PATTERN: Final = re.compile(r"\d{1,5}\.\d{1,5}(?:\.[0-9A-Za-z][0-9A-Za-z.-]{0,19})?")


@dataclass(frozen=True, slots=True)
class CompanionState:
    """What the container knows about the PHP app; ``checked_at`` is a monotonic clock value."""

    state: str
    version: str | None
    checked_at: float | None


@dataclass(frozen=True, slots=True)
class _Lost:
    """The lost reports of one kind since the last that arrived: the first, the last, and what they are about.

    ``only`` is the one job, file or user they all belong to, which may be the cause itself;
    None when there is no such excuse.
    """

    first: float
    last: float
    only: int | str | None


_INITIAL: Final = CompanionState(state=UNKNOWN, version=None, checked_at=None)
_current: CompanionState = _INITIAL
_failures: int = 0
# The first answer that was not ok since the last one that was; None while all is well.
_doubt_since: float | None = None
# The reason code of the last answer.
_reason: str = ""
_asking: asyncio.Task[None] | None = None
# The first question without an answer that the later answers have not made up for; None while all is well.
_queue_doubt_since: float | None = None
_queue_doubt_weight: int = 0
_queue_silent: bool = False
# For each kind of report the lost ones since the last that arrived; those that may have
# a cause of their own apart from the others, and users apart from files, so that none helps the other over the line.
_reports_lost: dict[tuple[str, type], _Lost] = {}
_clock: Callable[[], float] = time.monotonic
_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep


def current() -> CompanionState:
    """The last known state, without asking."""
    return _current


def may_work() -> bool:
    """True only while the PHP app answered with a valid version."""
    return _current.state == OK


def reset() -> None:
    """Forget everything, as at the start of the process."""
    global _current, _failures, _doubt_since, _reason, _asking  # one state per process, by design
    global _queue_doubt_since, _queue_doubt_weight, _queue_silent
    _current = _INITIAL
    _failures = 0
    _doubt_since = None
    _reason = ""
    _asking = None
    _queue_doubt_since = None
    _queue_doubt_weight = 0
    _queue_silent = False
    _reports_lost.clear()


def enable_changed() -> None:
    """AppAPI enabled or disabled this container: the bad answers before that count no longer."""
    global _current, _failures, _doubt_since, _reason  # one state per process, by design
    global _queue_doubt_since, _queue_doubt_weight, _queue_silent
    if _current.state == MISSING:
        _current = CompanionState(state=UNKNOWN, version=None, checked_at=_current.checked_at)
    _failures = 0
    _doubt_since = None
    _reason = ""  # a no from before puts the next question off no longer (_due)
    _queue_doubt_since = None
    _queue_doubt_weight = 0
    _queue_silent = False
    _reports_lost.clear()


def note_queue(answered: bool, task: bool = False) -> None:
    """The runner asked the queue: a task proves that answers arrive, an empty queue only a little."""
    global _queue_doubt_since, _queue_doubt_weight, _queue_silent
    if answered:
        _queue_doubt_weight = 0 if task else max(0, _queue_doubt_weight - 1)
        if _queue_doubt_weight > 0:
            return
        if _queue_silent:
            LOGGER.info("queue answers again")
        _queue_doubt_since = None
        _queue_silent = False
        return
    now = _clock()
    _queue_doubt_weight = min(DOUBT_MAX_WEIGHT, _queue_doubt_weight + 1)
    if _queue_doubt_since is None:
        _queue_doubt_since = now
    if not _queue_silent and now - _queue_doubt_since >= DOUBT_UNTIL_MISSING_SECONDS:
        _queue_silent = True
        LOGGER.warning("queue does not answer")


def _reports_missing() -> bool:
    now = _clock()
    return any(
        lost.only is None
        and lost.last - lost.first >= DOUBT_UNTIL_MISSING_SECONDS
        and now - lost.last < REPORT_MEMORY_SECONDS
        for lost in _reports_lost.values()
    )


def note_report(answered: bool, kind: str = CHECK, about: int | str | None = None) -> None:
    """The runner reported about a task: the end of a check or of a purge, or a stage (PROGRESS).

    An end that arrived makes up for lost stages, but no kind for the end of another.
    With FETCH it asked for the source instead, which makes up for nothing else.
    ``about`` is the job, with FETCH the file or the user, that may itself be the cause of the loss.
    """
    before = _reports_missing()
    if answered:
        made_up = {kind, kind if kind == FETCH else PROGRESS}
        for key in [key for key in _reports_lost if key[0] in made_up]:
            del _reports_lost[key]
        if before and not _reports_missing():
            LOGGER.info("reports to the queue arrive again")
        return
    now = _clock()
    key = (kind, type(about))
    lost = _reports_lost.get(key)
    # Where a check is rare, the next one, hours later, must still count together with the last,
    # or the loss stays unseen. But once two causes made it missing and that ran out, the count
    # begins anew: otherwise the next loss of one alone would close all checks again.
    if lost is None or (lost.only is None and now - lost.last >= REPORT_MEMORY_SECONDS):
        lost = _Lost(now, now, about)
    _reports_lost[key] = _Lost(lost.first, now, about if lost.only == about else None)
    if not before and _reports_missing():
        LOGGER.warning("reports to the queue do not arrive")


def reported(state: CompanionState) -> str:
    """The word for /status: missing too while only the queue or the reports get no answer.

    Also while the handshake is unknown: one that comes and goes would hide it.
    """
    return MISSING if _queue_silent or _reports_missing() else state.state


def _valid_version(value: str | None) -> str | None:
    if value is None:
        return None
    return value if VERSION_PATTERN.fullmatch(value) else None


def _judge(status: int | None, version: str | None) -> tuple[str, str | None, str]:
    """State, version and reason code for one answer; counts failures in a row and the time without ok."""
    global _failures, _doubt_since
    valid = _valid_version(version) if status == _OK_STATUS else None
    if valid is not None:
        _failures = 0
        _doubt_since = None
        return OK, valid, "answered"
    now = _clock()
    if _doubt_since is None:
        _doubt_since = now
    if status in _MISSING_STATUS:
        _failures = 0
        return MISSING, None, _NOT_FOUND if status == 404 else _FORBIDDEN
    if status in {_OK_STATUS, _EXAPP_DISABLED}:
        # Says nothing about the PHP app, but somebody answered: the row of failures ends here.
        _failures = 0
        reason = "no_version" if status == _OK_STATUS else "exapp_disabled"
    else:
        _failures += 1
        reason = "unreachable"
    late = now - _doubt_since >= DOUBT_UNTIL_MISSING_SECONDS
    return MISSING if late or _failures >= FAILURES_UNTIL_MISSING else UNKNOWN, None, reason


async def _ask() -> None:
    """One handshake and its verdict. Never raises: nobody may be waiting for it any more.

    A question that takes too long or cannot be asked at all, for example
    because NPA_NC_CERT names a file that is not there, counts like silence.
    """
    global _current, _reason, _queue_silent
    status, version, failed = None, None, False
    try:
        async with asyncio.timeout(HANDSHAKE_SECONDS):
            status, version = await nc.fetch_handshake()
    except TimeoutError:
        LOGGER.debug("handshake took too long")
    except Exception as exc:
        failed = True
        if _reason != _FAILED:  # once, not with every question
            LOGGER.error("companion check failed", extra={"exc_type": type(exc).__name__})
    state, valid, reason = _judge(status, version)
    _reason = reason = _FAILED if failed else reason
    previous = _current.state
    _current = CompanionState(state=state, version=valid, checked_at=_clock())
    if state == OK and previous == MISSING:
        # Nobody asked the queue meanwhile: its next answer decides, and the time goes on.
        _queue_silent = False
    if state != previous:
        level = logging.WARNING if state == MISSING else logging.INFO
        LOGGER.log(
            level, "companion state changed", extra={"companion": state, "reason": reason, "http_status": status}
        )


def _handshake() -> asyncio.Task[None]:
    """The handshake under way, or a new one."""
    global _asking
    if _asking is None or _asking.done():
        _asking = asyncio.get_running_loop().create_task(_ask(), name="companion handshake")
    return _asking


async def check_once() -> CompanionState:
    """Ask the PHP app once, or join the question under way, and return the verdict."""
    # Shielded: one caller that gives up does not take the answer from the others.
    await asyncio.shield(_handshake())
    return _current


async def stop() -> None:
    """End a handshake that is still under way, at the shutdown."""
    if _asking is not None and not _asking.done():
        _asking.cancel()
        await asyncio.gather(_asking, return_exceptions=True)


async def refresh_if_stale() -> CompanionState:
    """Ask again unless the last answer was ok and is at most STALE_SECONDS old.

    The admin section shows ``missing`` as a fault, so an answer from before
    the fault ended must not stand there after "Check again". A handshake that
    takes longer than STATUS_WAIT_SECONDS goes on without this caller, who gets
    the last known state.
    """
    checked_at = _current.checked_at
    if _current.state != OK or checked_at is None or _clock() - checked_at > STALE_SECONDS:
        await asyncio.wait({_handshake()}, timeout=STATUS_WAIT_SECONDS)
    return _current


def _due(interval_s: float) -> bool:
    """Whether the periodic check has to ask now: once per interval while ok, else as soon as it looks.

    Only a clear no waits a little longer (REFUSED_RETRY_SECONDS).
    """
    checked_at = _current.checked_at
    if checked_at is None:
        return True
    if _current.state != OK:
        interval_s = REFUSED_RETRY_SECONDS if _reason in {_NOT_FOUND, _FORBIDDEN} else 0
    return _clock() - checked_at >= interval_s


async def run_periodic(interval_s: int = CHECK_INTERVAL_SECONDS, retry_s: int = RETRY_SECONDS) -> None:
    """Ask at once, then every ``interval_s`` seconds until cancelled; more often while not ok (_due).

    The state is looked at every ``retry_s``, because /status and the runner
    can change it in between.
    """
    while True:
        try:
            if _due(interval_s):
                await check_once()
        except Exception as exc:  # the loop must outlive any single round
            LOGGER.error("companion check failed", extra={"exc_type": type(exc).__name__})
        await _sleep(min(retry_s, interval_s))
