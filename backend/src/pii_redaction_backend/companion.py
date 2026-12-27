"""Is the PHP app there? The container side of the counterpart state (PLAT-02).

The PHP app (the companion) owns the file action, the jobs, the queue and the
job bound gateway; without it the container has nothing to work for and no
way to read a file. The container asks the handshake route of the PHP app at
its start and every five minutes (nc.fetch_handshake) and keeps one of three
states:

- ``ok``: the PHP app answered 200 with a version that looks like a version.
  Whether that version matches this backend (lockstep) is judged by /status,
  which shows both.
- ``missing``: the PHP app answered 404 (not installed or not enabled) or 403
  (it does not take this container for its backend), the instance could not be
  reached three times in a row, or AppAPI has refused this container with 412
  for REFUSED_UNTIL_MISSING_SECONDS without a break.
- ``unknown``: nothing asked yet, an answer without a valid version, fewer
  than three failures in a row, or a 412 for a shorter time: AppAPI has not
  enabled this container yet (it asks at its start, before the enable call).

There is never more than one handshake under way: everybody who asks waits for
the same one, and /status waits only STATUS_WAIT_SECONDS for it.

The runner only claims work while the state is ``ok`` (``may_work``).
A change of state is logged once, with the state and a reason code only; no
URL, no path, no answer content.
"""

import asyncio
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from pii_redaction_backend import nc

LOGGER = logging.getLogger(__name__)

OK: Final = "ok"
MISSING: Final = "missing"
UNKNOWN: Final = "unknown"

CHECK_INTERVAL_SECONDS: Final = 300
# While the state is unknown (above all right after the start, before AppAPI
# enabled the container) the periodic check asks again this soon.
RETRY_SECONDS: Final = 15
# /status asks again when the last ok is older than this, so a change shows
# up in the admin section without waiting for the next periodic round.
STALE_SECONDS: float = 30.0
# How long /status waits for a handshake before it answers with the last known
# state. ExAppService::STATUS_TIMEOUT_SECONDS gives the whole answer 1.5 s; the
# rest is for the way through AppAPI and HaRP.
STATUS_WAIT_SECONDS: float = 1.0
FAILURES_UNTIL_MISSING: Final = 3
# An unbroken row of 412 for this long is no start any more: a proxy strips the
# headers of AppAPI, or the secret is wrong. AppAPI marks the container enabled
# before it calls /enabled, and that call starts the time anew (enable_changed),
# so a good container is through at the next question, at most RETRY_SECONDS
# later. Five minutes are twenty such questions, and still soon enough for the
# admin who has just set the app up.
REFUSED_UNTIL_MISSING_SECONDS: Final = 300.0
_MISSING_STATUS: Final = frozenset({403, 404})
# AppAPI's answer to a call from an ExApp it has not enabled (yet).
_EXAPP_DISABLED: Final = 412
_OK_STATUS: Final = 200
# The same shape the PHP app accepts for a version (ExAppService VERSION_PATTERN).
VERSION_PATTERN: Final = re.compile(r"\d{1,5}\.\d{1,5}(?:\.[0-9A-Za-z][0-9A-Za-z.-]{0,19})?")


@dataclass(frozen=True, slots=True)
class CompanionState:
    """What the container knows about the PHP app; ``checked_at`` is a monotonic clock value."""

    state: str
    version: str | None
    checked_at: float | None


_INITIAL: Final = CompanionState(state=UNKNOWN, version=None, checked_at=None)
_current: CompanionState = _INITIAL
_failures: int = 0
# Since when AppAPI refuses with 412 without a break; None after any other answer.
_refused_since: float | None = None
_asking: asyncio.Task[None] | None = None
_clock: Callable[[], float] = time.monotonic


def current() -> CompanionState:
    """The last known state, without asking."""
    return _current


def may_work() -> bool:
    """True only while the PHP app answered with a valid version."""
    return _current.state == OK


def reset() -> None:
    """Forget everything, as at the start of the process."""
    global _current, _failures, _refused_since, _asking  # one state per process, by design
    _current = _INITIAL
    _failures = 0
    _refused_since = None
    _asking = None


def enable_changed() -> None:
    """AppAPI enabled or disabled this container: the refusals before that count no longer."""
    global _current, _refused_since
    if _refused_since is not None and _current.state == MISSING:
        _current = CompanionState(state=UNKNOWN, version=None, checked_at=_current.checked_at)
    _refused_since = None


def _valid_version(value: str | None) -> str | None:
    if value is None:
        return None
    return value if VERSION_PATTERN.fullmatch(value) else None


def _judge(status: int | None, version: str | None) -> tuple[str, str | None, str]:
    """State, version and reason code for one answer; counts failures in a row."""
    global _failures, _refused_since
    if status != _EXAPP_DISABLED:
        _refused_since = None
    if status == _OK_STATUS:
        _failures = 0
        valid = _valid_version(version)
        return (OK, valid, "answered") if valid is not None else (UNKNOWN, None, "no_version")
    if status in _MISSING_STATUS:
        _failures = 0
        return MISSING, None, "not_found" if status == 404 else "forbidden"
    if status == _EXAPP_DISABLED:
        # Says nothing about the PHP app, but the instance answered: the row of failures ends here.
        _failures = 0
        now = _clock()
        if _refused_since is None:
            _refused_since = now
        if now - _refused_since >= REFUSED_UNTIL_MISSING_SECONDS:
            return MISSING, None, "appapi_refused"
        return UNKNOWN, None, "exapp_disabled"
    _failures += 1
    if _failures >= FAILURES_UNTIL_MISSING:
        return MISSING, None, "unreachable"
    return UNKNOWN, None, "unreachable"


async def _ask() -> None:
    """One handshake and its verdict. Never raises: nobody may be waiting for it any more."""
    global _current
    try:
        status, version = await nc.fetch_handshake()
    except Exception as exc:
        LOGGER.error("companion check failed", extra={"exc_type": type(exc).__name__})
        return
    state, valid, reason = _judge(status, version)
    previous = _current.state
    _current = CompanionState(state=state, version=valid, checked_at=_clock())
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
    """Whether the periodic check has to ask now: in doubt always, else once per interval."""
    checked_at = _current.checked_at
    if checked_at is None or _current.state == UNKNOWN or _refused_since is not None:
        return True
    return _clock() - checked_at >= interval_s


async def run_periodic(interval_s: int = CHECK_INTERVAL_SECONDS, retry_s: int = RETRY_SECONDS) -> None:
    """Ask at once, then every ``interval_s`` seconds until cancelled; every ``retry_s`` while in doubt.

    In doubt is unknown and an unbroken 412. The state is looked at every
    ``retry_s``, because /status can turn it to unknown in between.
    """
    while True:
        try:
            if _due(interval_s):
                await check_once()
        except Exception as exc:  # the loop must outlive any single round
            LOGGER.error("companion check failed", extra={"exc_type": type(exc).__name__})
        await asyncio.sleep(min(retry_s, interval_s))
