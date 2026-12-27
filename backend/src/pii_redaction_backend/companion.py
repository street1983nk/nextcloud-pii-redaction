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
  (it does not take this container for its backend), or the instance could
  not be reached three times in a row.
- ``unknown``: nothing asked yet, an answer without a valid version, fewer
  than three failures in a row, or a 412 because AppAPI has not enabled this
  container yet (it asks at its start, before the enable call arrives).

The runner only claims work while the state is ``ok`` (``may_work``).
A change of state is logged once, with the state and a reason code only; no
URL, no path, no answer content.
"""

import asyncio
import logging
import re
import time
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
FAILURES_UNTIL_MISSING: Final = 3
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


def current() -> CompanionState:
    """The last known state, without asking."""
    return _current


def may_work() -> bool:
    """True only while the PHP app answered with a valid version."""
    return _current.state == OK


def reset() -> None:
    """Forget everything, as at the start of the process."""
    global _current, _failures  # one state per process, by design
    _current = _INITIAL
    _failures = 0


def _valid_version(value: str | None) -> str | None:
    if value is None:
        return None
    return value if VERSION_PATTERN.fullmatch(value) else None


def _judge(status: int | None, version: str | None) -> tuple[str, str | None, str]:
    """State, version and reason code for one answer; counts failures in a row."""
    global _failures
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
        return UNKNOWN, None, "exapp_disabled"
    _failures += 1
    if _failures >= FAILURES_UNTIL_MISSING:
        return MISSING, None, "unreachable"
    return UNKNOWN, None, "unreachable"


async def check_once() -> CompanionState:
    """Ask the PHP app once and remember the answer. Never raises."""
    global _current
    status, version = await nc.fetch_handshake()
    state, valid, reason = _judge(status, version)
    previous = _current.state
    _current = CompanionState(state=state, version=valid, checked_at=time.monotonic())
    if state != previous:
        level = logging.WARNING if state == MISSING else logging.INFO
        LOGGER.log(
            level, "companion state changed", extra={"companion": state, "reason": reason, "http_status": status}
        )
    return _current


async def refresh_if_stale() -> CompanionState:
    """Ask again unless the last answer was ok and is at most STALE_SECONDS old.

    The admin section shows ``missing`` as a fault, so an answer from before
    the fault ended must not stand there after "Check again".
    """
    checked_at = _current.checked_at
    if _current.state != OK or checked_at is None or time.monotonic() - checked_at > STALE_SECONDS:
        return await check_once()
    return _current


async def run_periodic(interval_s: int = CHECK_INTERVAL_SECONDS, retry_s: int = RETRY_SECONDS) -> None:
    """Ask at once, then every ``interval_s`` seconds (``retry_s`` while unknown) until cancelled."""
    while True:
        try:
            await check_once()
        except Exception as exc:  # the loop must outlive any single round
            LOGGER.error("companion check failed", extra={"exc_type": type(exc).__name__})
        await asyncio.sleep(retry_s if _current.state == UNKNOWN else interval_s)
