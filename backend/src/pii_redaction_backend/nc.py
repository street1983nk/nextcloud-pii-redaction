"""The only module that talks HTTP: nc_py_api for the AppAPI contract, httpx for the PHP app.

Every other module takes the AppAPI building blocks and the calls into
Nextcloud from here. Three reasons, the first two from Findling:

1. An nc_py_api update hits exactly one file. The sync API disappears in 0.31.0,
   so only the async entry points are handed out.
2. What the container may do in Nextcloud is checkable by reading one file.
   tests/test_boundary.py fails when another module imports nc_py_api or an
   HTTP client.
3. APP_SECRET only ever leaves this process inside the signed headers built
   here; the child processes never see it (workers/child.py).

What the container may do in Nextcloud, all of it signed as this ExApp with an
empty user (the PHP app acts as the initiator of a job by itself):

- ``claim``, ``progress``, ``ack``: the work queue of the PHP app
  (QueueController). Every answer is checked field by field against the closed
  lists of model.py and the shapes of 01-SKELETON.md; an answer outside them is
  discarded, never half used.
- ``fetch_source``: the job bound gateway. It hands out only the file of the
  job this container holds the claim token for, only while the lease runs and
  only while the etag is the one the job was started with (409 otherwise).
- ``fetch_handshake``: is the PHP app there (companion.py)?

One thing this module hands out that is not a call: ``nextcloud_target``, the
host and the port of the configured address. It is the one gap in the network
guard of the server process (offline.py, plan 02-33); splitting a URL belongs
here because offline.py may not import urllib.

Clients of nc_py_api live only inside ``nc_app()``: every AsyncNextcloudApp
opens its own HTTP sessions and nc_py_api has no public close, so a client that
is never closed leaks connections until the garbage collector finds it
(Gameworld WR-05). The httpx client is one per runner (``new_client``) and never
follows a redirect: a redirect would carry the signed headers to another host.
It keeps no cookies either: the PHP app takes only requests that sign themselves.

Logs carry the job id, an HTTP status, a byte count and a reason code; never a
URL (it holds the claim token), a user, an etag or a body.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
from base64 import b64encode
from collections.abc import AsyncIterator, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import StrEnum
from http.cookiejar import CookieJar, DefaultCookiePolicy
from pathlib import Path
from typing import Any, BinaryIO, Final, Literal
from urllib.parse import urlsplit

import httpx
from nc_py_api import AsyncNextcloudApp, NextcloudException
from nc_py_api.ex_app import AppAPIAuthMiddleware, run_app, set_handlers

from pii_redaction_backend.index.model import MAX_HINTS, Hint
from pii_redaction_backend.model import AckResult, Reason, Stage, Task

__all__ = [
    "AppAPIAuthMiddleware",
    "AsyncNextcloudApp",
    "Claim",
    "CompanionGone",
    "FetchResult",
    "NextcloudException",
    "ack",
    "app_api_headers",
    "claim",
    "claim_purge",
    "close_nc",
    "fetch_handshake",
    "fetch_source",
    "is_refusal",
    "nc_app",
    "new_client",
    "nextcloud_target",
    "progress",
    "run_app",
    "set_handlers",
]

LOGGER = logging.getLogger(__name__)

# The release the code was read against; an upgrade re-verifies this module.
NC_PY_API_VERIFIED_VERSION: Final = "0.30.3"

_ADAPTERS: Final = ("adapter", "adapter_dav")


async def close_nc(nc: object) -> None:
    """Close both HTTP sessions of a client; a failure while closing is logged, never raised."""
    session = getattr(nc, "_session", None)
    for name in _ADAPTERS:
        close = getattr(getattr(session, name, None), "close", None)
        if close is None:
            continue
        try:
            await close()
        except Exception as exc:  # closing must never disturb the caller
            LOGGER.debug("nextcloud session not closed", extra={"exc_type": type(exc).__name__})


@asynccontextmanager
async def nc_app() -> AsyncIterator[AsyncNextcloudApp]:
    """A client in the app context without a user, closed on every way out."""
    nc = AsyncNextcloudApp()
    try:
        yield nc
    finally:
        await close_nc(nc)


# -- the routes of the PHP app ---------------------------------------------------

API_BASE: Final = "/ocs/v2.php/apps/pii_redaction/api/v1"
CLAIM_PATH: Final = API_BASE + "/queue/claim"
# Hands out purge tasks alone (plan 04-43); an older PHP app answers 404.
PURGE_CLAIM_PATH: Final = API_BASE + "/queue/claim-purge"
PROGRESS_PATH: Final = API_BASE + "/queue/{job_id}/progress"
ACK_PATH: Final = API_BASE + "/queue/{job_id}/ack"
FILES_PATH: Final = "/ocs/v2.php/apps/pii_redaction/api/v1/files/{job_id}"
HANDSHAKE_PATH: Final = API_BASE + "/handshake"

# The PHP app names the etag it served in this header (GatewayController).
ETAG_HEADER: Final = "X-Pii-Etag"

_DEFAULT_AA_VERSION: Final = "2.2.0"
# Connect fast or fail; a block of a large file may take a while on slow storage.
# The 60 s are the limit of each single read, not of an answer: one that brings a
# byte now and then would never end. Hence the two limits below; the one of the
# handshake is in companion.py.
_TIMEOUT: Final = httpx.Timeout(60.0, connect=10.0)
# The whole of a claim, a report or an ack. Their answers are a few hundred bytes,
# so only the time until the first one counts: the connection and one long read.
ANSWER_SECONDS: float = 90.0
# The whole of a source is limited by its pace, not by a fixed time: this long, and
# one second more for every FETCH_MIN_BYTES_PER_SECOND that have arrived. The rate
# is half a megabit per second, far below any line a server and its container
# share, and the largest file (MAX_SOURCE_BYTES) still gets 70 minutes. An answer
# that drips ends after two minutes instead of holding the one worker for ever:
# the heartbeat goes on meanwhile, so the claim would never run out.
FETCH_GRACE_SECONDS: float = 120.0
FETCH_MIN_BYTES_PER_SECOND: int = 64 * 1024
# One mebibyte per block (Findling's measured value); nothing is kept per block.
CHUNK_SIZE: Final = 1024 * 1024
# A refusal in place of the source is a few hundred bytes of the PHP app, there right
# behind its head; what is larger or slower is the page of somebody else.
REFUSAL_MAX_BYTES: Final = 64 * 1024
REFUSAL_SECONDS: float = 10.0
_OK: Final = 200
_CONFLICT: Final = 409

# Shapes of the fields of a claim (01-SKELETON.md, columns of pii_jobs).
_TOKEN: Final = re.compile(r"[0-9a-f]{16,64}")
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_TASKS: Final = frozenset(item.value for item in Task)
_ETAG_MAX: Final = 40
# The formats an analyze claim may name (JobService::formatOf of the PHP app).
_FORMATS: Final = ("pdf", "docx", "odt")
# The most external links one cleaned copy may report (QueueController::MAX_LINKS_REMOVED).
MAX_LINKS_REMOVED: Final = 10_000
_USER_MAX: Final = 64


def _base_url() -> str:
    """NEXTCLOUD_URL normalised the way nc_py_api does it."""
    return os.environ.get("NEXTCLOUD_URL", "").removesuffix("/").removesuffix("/index.php").removesuffix("/")


# The port a scheme means when the address names none.
_SCHEME_PORTS: Final[Mapping[str, int]] = {"http": 80, "https": 443}


def nextcloud_target() -> tuple[str, int] | None:
    """Host and port of the configured Nextcloud address, for the network guard of the server (offline.py).

    None when NEXTCLOUD_URL names no host, no usable port or a scheme that is
    neither http nor https; the guard then blocks every network step of the
    server (fail closed), which costs nothing because no request would have
    reached that address either.
    """
    try:
        parts = urlsplit(_base_url())
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname
    if not host:
        return None
    if port is None:
        port = _SCHEME_PORTS.get(parts.scheme)
    return (host.casefold(), port) if port else None


def app_api_headers(header_user: str = "") -> dict[str, str]:
    """The headers AppAPI authenticates an ExApp call with, built from the environment."""
    secret = os.environ.get("APP_SECRET", "")
    return {
        "AA-VERSION": os.environ.get("AA_VERSION", _DEFAULT_AA_VERSION),
        "EX-APP-ID": os.environ.get("APP_ID", ""),
        "EX-APP-VERSION": os.environ.get("APP_VERSION", ""),
        "AUTHORIZATION-APP-API": b64encode(f"{header_user}:{secret}".encode()).decode(),
        "OCS-APIRequest": "true",
    }


def _certificate_setting() -> bool | str:
    """Mirror NPA_NC_CERT of nc_py_api: True, False, or a path to a CA bundle."""
    value = os.environ.get("NPA_NC_CERT", "True")
    if value.lower() in {"false", "0"}:
        return False
    if value.lower() in {"true", "1"}:
        return True
    return value


def new_client() -> httpx.AsyncClient:
    """The client for every call into the PHP app.

    Redirects are not followed: they would carry the credential away. Cookies
    are not kept: every request signs itself, and the PHP app refuses one with
    a session, because a session proves an earlier request and not this one
    (BackendOnly.php).
    """
    return httpx.AsyncClient(
        verify=_certificate_setting(),
        timeout=_TIMEOUT,
        follow_redirects=False,
        cookies=CookieJar(policy=DefaultCookiePolicy(allowed_domains=[])),
    )


# -- field checks (Findling nc/queue.py _mapping, _positive_int) ------------------


def _mapping(value: object) -> Mapping[str, Any] | None:
    """The value as a string keyed mapping, or None. PHP renders an empty array as ``[]``."""
    return value if isinstance(value, dict) else None


def _positive_int(value: object) -> int | None:
    """A whole number above zero, or None. Accepts the string form OCS may deliver; rejects bool."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.isascii() and value.isdigit():
        number = int(value)
        return number if number > 0 else None
    return None


def _etag(value: object) -> str | None:
    """An etag of 1 to 40 visible ASCII characters, or None."""
    if not isinstance(value, str) or not 0 < len(value) <= _ETAG_MAX:
        return None
    return value if value.isascii() and value.isprintable() and " " not in value else None


def _user_id(value: object) -> str | None:
    """A user id of 1 to 64 printable characters, or None."""
    if not isinstance(value, str) or not 0 < len(value) <= _USER_MAX:
        return None
    return value if value.isprintable() else None


def _envelope(body: bytes) -> Mapping[str, Any]:
    """The ``ocs`` part of a JSON document, empty when it is not one."""
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        return {}
    ocs = _mapping(payload)
    return (_mapping(ocs.get("ocs")) if ocs is not None else None) or {}


def _ocs_envelope(response: httpx.Response) -> Mapping[str, Any]:
    """The ``ocs`` part of a JSON answer, empty when it is not one."""
    return _envelope(response.content)


def _ocs_data(response: httpx.Response) -> object:
    """The ``ocs.data`` part of a JSON answer, or None when it is not one."""
    return _ocs_envelope(response).get("data")


# -- the queue -------------------------------------------------------------------


@dataclass(frozen=True)
class Claim:
    """One task the PHP app handed to this container, every field checked."""

    job_id: int
    task: Task
    token: str
    file_id: int
    user_id: str
    etag: str
    lease_seconds: int
    # Only an analyze claim carries these two (plan 02-15). expected is the
    # format of the file by its Nextcloud mime type, None when the PHP app
    # could not name one (file gone or of another type); confirmed is true once
    # the initiator accepted the loss of a signature (D-02-04).
    expected: Literal["pdf", "docx", "odt"] | None = None
    confirmed: bool = False


_MISSING: Final = object()


def _expected(value: object) -> tuple[bool, Literal["pdf", "docx", "odt"] | None]:
    """(valid, format): null is valid without a format, a word outside the three is not."""
    if value is None:
        return True, None
    if value == "pdf":
        return True, "pdf"
    if value == "docx":
        return True, "docx"
    if value == "odt":
        return True, "odt"
    return False, None


def _analyze_fields(fields: Mapping[str, Any]) -> tuple[bool, Literal["pdf", "docx", "odt"] | None, bool]:
    """(valid, expected, confirmed) of an analyze claim; expected must be there, confirmed defaults to false."""
    raw = fields.get("expected", _MISSING)
    valid, expected = (False, None) if raw is _MISSING else _expected(raw)
    confirmed = fields.get("confirmed", False)
    if not isinstance(confirmed, bool):
        return False, None, False
    return valid, expected, confirmed


def _parse_claim(data: object) -> Claim | None:
    fields = _mapping(data)
    if not fields:
        return None
    job_id = _positive_int(fields.get("jobId"))
    file_id = _positive_int(fields.get("fileId"))
    lease = _positive_int(fields.get("leaseSeconds"))
    task_word = fields.get("task")
    token = fields.get("token")
    user_id = _user_id(fields.get("userId"))
    etag = _etag(fields.get("etag"))
    if (
        job_id is None
        or file_id is None
        or lease is None
        or user_id is None
        or etag is None
        or not isinstance(task_word, str)
        or task_word not in _TASKS
        or not isinstance(token, str)
        or not _TOKEN.fullmatch(token)
    ):
        LOGGER.warning("claim answer discarded", extra={"reason": "shape"})
        return None
    expected: Literal["pdf", "docx", "odt"] | None = None
    confirmed = False
    if task_word == Task.ANALYZE.value:
        valid, expected, confirmed = _analyze_fields(fields)
        if not valid:
            LOGGER.warning("claim answer discarded", extra={"reason": "shape"})
            return None
    return Claim(
        job_id=job_id,
        task=Task(task_word),
        token=token,
        file_id=file_id,
        user_id=user_id,
        etag=etag,
        lease_seconds=lease,
        expected=expected,
        confirmed=confirmed,
    )


async def _post(client: httpx.AsyncClient, path: str, body: dict[str, object]) -> httpx.Response | None:
    """POST one queue route; None when the instance could not be reached or did not finish its answer."""
    try:
        async with asyncio.timeout(ANSWER_SECONDS):
            return await client.post(
                _base_url() + path,
                params={"format": "json"},
                json=body,
                headers=app_api_headers() | {"Accept": "application/json"},
                follow_redirects=False,
            )
    except (httpx.HTTPError, TimeoutError) as exc:
        # Debug only: the runner counts the rounds that came back like this and
        # owns the log policy for them (Findling Poller._retreat).
        LOGGER.debug("queue not reached", extra={"exc_type": type(exc).__name__})
        return None


class QueueSilent(Exception):
    """A question for a task got no answer of the queue: nothing, a refusal, or the page of somebody else.

    An empty queue is an answer. The runner counts the silence
    (companion.note_queue), because the handshake can be fine meanwhile.
    """


class CompanionGone(QueueSilent):
    """The queue route of the PHP app answered 403 or 404.

    404: the PHP app is disabled or removed; 403: it does not take this
    container for its backend. The runner asks the handshake at once
    (companion.check_once) instead of at the next five minute round.
    """

    def __init__(self, http_status: int) -> None:
        super().__init__(http_status)
        self.http_status = http_status


# The answers of the claim route that mean the PHP app is not there for us; the
# same two the handshake reads as missing (companion._MISSING_STATUS).
_GONE_STATUS: Final = frozenset({403, 404})
# The answers of a PHP app that does not know the route for purge tasks yet.
_NO_ROUTE: Final = frozenset({404, 405})


def _queue_answer(response: httpx.Response) -> object:
    """What the queue said in a 200; QueueSilent when the answer is not from it."""
    envelope = _ocs_envelope(response)
    if "data" not in envelope:
        raise QueueSilent
    return envelope["data"]


async def claim(client: httpx.AsyncClient) -> Claim | None:
    """Ask for one task. None for an empty queue or a task outside its shape.

    Raises CompanionGone when the queue route answers 403 or 404, and
    QueueSilent when the queue gave no answer for any other reason.
    """
    response = await _post(client, CLAIM_PATH, {})
    if response is None:
        raise QueueSilent
    if response.status_code != _OK:
        LOGGER.info("claim refused", extra={"http_status": response.status_code})
        if response.status_code in _GONE_STATUS:
            raise CompanionGone(response.status_code)
        raise QueueSilent
    return _parse_claim(_queue_answer(response))


async def claim_purge(client: httpx.AsyncClient) -> Claim | None:
    """Ask for one purge task, the only kind a runner without memory may take (plan 04-42).

    None for an empty queue and a task outside its shape, QueueSilent for
    everything else. A PHP app without this route is not gone, so there is no
    CompanionGone and no line for 404 and 405. Any other refusal leaves one;
    its words differ from those of ``claim``, which deploy-harp.yml counts. A
    task of another kind is discarded: it could start a child, and the memory
    guard has just said no to that.
    """
    response = await _post(client, PURGE_CLAIM_PATH, {})
    if response is None:
        raise QueueSilent
    if response.status_code != _OK:
        if response.status_code not in _NO_ROUTE:
            LOGGER.info("purge claim refused", extra={"http_status": response.status_code})
        raise QueueSilent
    claimed = _parse_claim(_queue_answer(response))
    if claimed is not None and claimed.task is not Task.PURGE:
        LOGGER.warning("claim answer discarded", extra={"reason": "task"})
        return None
    return claimed


def _count(value: int | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        msg = "a count must be a whole number of zero or more"
        raise ValueError(msg)
    return value


class Outcome(StrEnum):
    """How a report to the queue ended.

    ``refused`` is the decision of the PHP app about the job (409 for a lost
    token or lease). ``rejected`` is any other answer of Nextcloud against the
    report (400 and every other 4xx but 408 and 429): it did not get through as
    one. After both the runner stops working on the job (``stops``).
    ``unreachable`` is everything else but 200, no answer at all, a 5xx of a
    server in maintenance, or a redirect, a page or a refusal of a proxy: then
    the PHP app decided nothing, the lease may still be alive, and the runner
    may try again (plan 04-42).
    """

    OK = "ok"
    REFUSED = "refused"
    REJECTED = "rejected"
    UNREACHABLE = "unreachable"

    @property
    def stops(self) -> bool:
        """The runner gives the job up."""
        return self in (Outcome.REFUSED, Outcome.REJECTED)

    @property
    def arrived(self) -> bool:
        """The PHP app took the report for one, whatever it decided."""
        return self in (Outcome.OK, Outcome.REFUSED)


# 4xx answers that ask for another try instead of refusing: request timeout and too many requests.
_TRY_AGAIN: Final = frozenset({408, 429})


def is_refusal(status: int) -> bool:
    """The PHP app decided against the request; every other status but 200 decided nothing."""
    return 400 <= status < 500 and status not in _TRY_AGAIN


async def _report(client: httpx.AsyncClient, path: str, job: Claim, body: dict[str, object]) -> Outcome:
    response = await _post(client, path.format(job_id=job.job_id), body)
    if response is None:
        return Outcome.UNREACHABLE
    if "data" not in _ocs_envelope(response):
        # A login page or the refusal of a proxy: the PHP app never saw the report.
        LOGGER.info("queue report not taken", extra={"job_id": job.job_id, "http_status": response.status_code})
        return Outcome.UNREACHABLE
    if response.status_code == _OK:
        return Outcome.OK
    if is_refusal(response.status_code):
        LOGGER.info("queue report refused", extra={"job_id": job.job_id, "http_status": response.status_code})
        return Outcome.REFUSED if response.status_code == _CONFLICT else Outcome.REJECTED
    LOGGER.info("queue report not taken", extra={"job_id": job.job_id, "http_status": response.status_code})
    return Outcome.UNREACHABLE


async def progress(
    client: httpx.AsyncClient, claim: Claim, stage: Stage, pages_done: int | None, pages_total: int | None
) -> bool:
    """True when the PHP app took the report; see :func:`progress_outcome`."""
    return await progress_outcome(client, claim, stage, pages_done, pages_total) is Outcome.OK


async def progress_outcome(
    client: httpx.AsyncClient, claim: Claim, stage: Stage, pages_done: int | None, pages_total: int | None
) -> Outcome:
    """Report the stage of a running task and extend the lease.

    ``refused`` when the PHP app answered 409 (the token is no longer the one of
    the job, the lease ran out or the job left its state) or any other refusal;
    the runner then stops working on the job. ``unreachable`` when no answer
    came or somebody else answered for the PHP app (5xx, 408, 429, a redirect).
    A value outside its list raises before anything is sent.
    """
    body: dict[str, object] = {
        "token": claim.token,
        "stage": Stage(stage).value,
        "pagesDone": _count(pages_done),
        "pagesTotal": _count(pages_total),
    }
    return await _report(client, PROGRESS_PATH, claim, body)


def _ack_body(
    claim: Claim,
    result: AckResult,
    *,
    reason: Reason | None,
    pages_total: int | None,
    etag_seen: str | None,
    image: tuple[int, int] | None,
    output: tuple[str, int] | None,
    flags: "ReviewFlags | None" = None,
    hints: Sequence[Hint] | None = None,
) -> dict[str, object]:
    body: dict[str, object] = {"token": claim.token, "result": AckResult(result).value}
    if flags is not None:
        body |= _flag_fields(AckResult(result), flags)
    if AckResult(result) is AckResult.REVIEW:
        # The PHP app requires the field in every review ack, an empty list included (plan 03-08).
        body["hints"] = _hint_fields(() if hints is None else hints)
    elif hints is not None:
        msg = "hints belong to a review ack only"
        raise ValueError(msg)
    if reason is not None:
        body["reason"] = Reason(reason).value
    if pages_total is not None:
        body["pagesTotal"] = _count(pages_total)
    if etag_seen is not None:
        if _etag(etag_seen) is None:
            msg = "etag outside its shape"
            raise ValueError(msg)
        body["etagSeen"] = etag_seen
    if image is not None:
        width, height = (_positive_int(side) for side in image)
        if width is None or height is None:
            msg = "image size must be two whole numbers above zero"
            raise ValueError(msg)
        body["image"] = {"width": width, "height": height}
    if output is not None:
        digest, size = output
        if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
            msg = "output hash must be 64 lowercase hex digits"
            raise ValueError(msg)
        body["output"] = {"sha256": digest, "size": _count(size)}
    return body


@dataclass(frozen=True)
class ReviewFlags:
    """What the pre-check and the cleaner changed for the analysis (D-02-10, D-02-12); None is not sent."""

    macros_removed: bool | None = None
    external_links_removed: int | None = None
    owner_protection_dropped: bool | None = None


def _hint_fields(hints: Sequence[Hint]) -> list[dict[str, Any]]:
    """The hints of a review ack in the shape of Hint.to_answer; anything but Hint objects is a programming error.

    A Hint checked its word, page, rectangle and count when it was made
    (index/model.py); the runner made it from the checked answer of a child
    (plan 03-13). The PHP app checks the list a third time (plan 03-08).
    """
    if isinstance(hints, str | bytes) or len(hints) > MAX_HINTS or not all(isinstance(h, Hint) for h in hints):
        msg = f"hints must be at most {MAX_HINTS} Hint objects"
        raise ValueError(msg)
    return [hint.to_answer() for hint in hints]


def _flag_fields(result: AckResult, flags: ReviewFlags) -> dict[str, object]:
    """The flags as fields of a review ack; any other result or type is a programming error."""
    fields: dict[str, object] = {}
    for key, value in (
        ("macrosRemoved", flags.macros_removed),
        ("ownerProtectionDropped", flags.owner_protection_dropped),
    ):
        if value is None:
            continue
        if not isinstance(value, bool):
            msg = f"{key} must be a bool"
            raise ValueError(msg)
        fields[key] = value
    links = flags.external_links_removed
    if links is not None:
        if isinstance(links, bool) or not isinstance(links, int) or not 0 <= links <= MAX_LINKS_REMOVED:
            msg = f"externalLinksRemoved must be a whole number from 0 to {MAX_LINKS_REMOVED}"
            raise ValueError(msg)
        fields["externalLinksRemoved"] = links
    if fields and result is not AckResult.REVIEW:
        msg = "cleaning flags belong to a review ack only"
        raise ValueError(msg)
    return fields


async def ack(
    client: httpx.AsyncClient,
    claim: Claim,
    result: AckResult,
    *,
    reason: Reason | None = None,
    pages_total: int | None = None,
    etag_seen: str | None = None,
    image: tuple[int, int] | None = None,
    output: tuple[str, int] | None = None,
    macros_removed: bool | None = None,
    external_links_removed: int | None = None,
    owner_protection_dropped: bool | None = None,
    hints: Sequence[Hint] | None = None,
) -> bool:
    """Close a claimed task. False on 409 or any other refusal; a value outside its shape raises before sending."""
    outcome = await ack_outcome(
        client,
        claim,
        result,
        reason=reason,
        pages_total=pages_total,
        etag_seen=etag_seen,
        image=image,
        output=output,
        macros_removed=macros_removed,
        external_links_removed=external_links_removed,
        owner_protection_dropped=owner_protection_dropped,
        hints=hints,
    )
    return outcome is Outcome.OK


async def ack_outcome(
    client: httpx.AsyncClient,
    claim: Claim,
    result: AckResult,
    *,
    reason: Reason | None = None,
    pages_total: int | None = None,
    etag_seen: str | None = None,
    image: tuple[int, int] | None = None,
    output: tuple[str, int] | None = None,
    macros_removed: bool | None = None,
    external_links_removed: int | None = None,
    owner_protection_dropped: bool | None = None,
    hints: Sequence[Hint] | None = None,
) -> Outcome:
    """Close a claimed task and say how the report ended (:class:`Outcome`).

    ``confirm`` carries no field but the token; the three cleaning flags go
    only with ``review`` and only with their types (plan 02-15). ``review``
    always carries ``hints``, at most MAX_HINTS of them, an empty list when
    none are given; hints with any other result raise (plan 03-13).
    """
    flags = ReviewFlags(
        macros_removed=macros_removed,
        external_links_removed=external_links_removed,
        owner_protection_dropped=owner_protection_dropped,
    )
    body = _ack_body(
        claim,
        result,
        reason=reason,
        pages_total=pages_total,
        etag_seen=etag_seen,
        image=image,
        output=output,
        flags=flags,
        hints=hints,
    )
    return await _report(client, ACK_PATH, claim, body)


# -- the job bound gateway -------------------------------------------------------


@dataclass
class FetchResult:
    """The outcome of one source download.

    ``ok`` only for a 200 with a valid etag header whose bytes stayed within the
    cap and now sit at the target. ``stale`` for a 409 of the PHP app: the file
    changed since the job started. ``lost`` when no answer of the PHP app came
    through: nothing, a broken stream, or the page of somebody in between, with
    whatever status. Then nobody decided about the file (the same rule as for
    every report, :class:`Outcome`).
    """

    ok: bool
    stale: bool
    sha256: str | None
    size: int
    etag: str | None
    http_status: int | None
    lost: bool = False


def _write(handle: BinaryIO, chunk: bytes) -> None:
    handle.write(chunk)


def _open_part(part: Path) -> BinaryIO:
    part.parent.mkdir(parents=True, exist_ok=True)
    return part.open("wb")


def _unlink(path: Path) -> None:
    path.unlink(missing_ok=True)


def _refused(job_id: int, reason: str, status: int, *, stale: bool = False, lost: bool = False) -> FetchResult:
    LOGGER.info("source download refused", extra={"job_id": job_id, "reason": reason, "http_status": status})
    return FetchResult(ok=False, stale=stale, sha256=None, size=0, etag=None, http_status=status, lost=lost)


async def _from_the_app(response: httpx.Response) -> bool:
    """Whether the PHP app itself refused: its answer has the OCS envelope, the page of a proxy has not."""
    body = bytearray()
    try:
        async with asyncio.timeout(REFUSAL_SECONDS):
            async for block in response.aiter_bytes():
                body += block
                if len(body) > REFUSAL_MAX_BYTES:
                    return False
    except (httpx.HTTPError, TimeoutError):
        return False
    return "data" in _envelope(bytes(body))


async def _stream(
    client: httpx.AsyncClient, claim: Claim, part: Path, max_bytes: int, limit: asyncio.Timeout
) -> FetchResult:
    started = asyncio.get_running_loop().time()
    digest = hashlib.sha256()
    size = 0
    async with client.stream(
        "GET",
        _base_url() + FILES_PATH.format(job_id=claim.job_id),
        # A refusal is an OCS answer, and those are XML unless the request asks for JSON.
        params={"token": claim.token, "format": "json"},
        headers=app_api_headers(),
        follow_redirects=False,
    ) as response:
        status = response.status_code
        if status != _OK:
            # A redirect (not followed), a refusal or an error, of the PHP app or of
            # somebody in between. Only its own 409 means that it set the job stale.
            lost = not await _from_the_app(response)
            stale = status == _CONFLICT and not lost
            return _refused(claim.job_id, "stale" if stale else "status", status, stale=stale, lost=lost)
        etag = _etag(response.headers.get(ETAG_HEADER))
        if etag is None:
            # The PHP app names it with every file, so this is a login page or the like.
            return _refused(claim.job_id, "etag", status, lost=True)
        declared = response.headers.get("Content-Length", "")
        if declared.isascii() and declared.isdigit() and int(declared) > max_bytes:
            return _refused(claim.job_id, "too_large", status)
        handle = await asyncio.to_thread(_open_part, part)
        try:
            async for chunk in response.aiter_bytes(CHUNK_SIZE):
                size += len(chunk)
                if size > max_bytes:
                    return _refused(claim.job_id, "too_large", status)
                limit.reschedule(started + FETCH_GRACE_SECONDS + size / FETCH_MIN_BYTES_PER_SECOND)
                digest.update(chunk)
                await asyncio.to_thread(_write, handle, chunk)
        finally:
            await asyncio.to_thread(handle.close)
        if declared.isascii() and declared.isdigit() and size != int(declared):
            return _refused(claim.job_id, "short_read", status)
    return FetchResult(ok=True, stale=False, sha256=digest.hexdigest(), size=size, etag=etag, http_status=status)


async def fetch_source(client: httpx.AsyncClient, claim: Claim, target: Path, *, max_bytes: int) -> FetchResult:
    """Read the source file of a claimed job into ``target``, hashing it on the way.

    The bytes go to ``target`` with the suffix ``.part`` first and replace
    ``target`` only after a complete, valid download; on every other way out
    the part file is deleted and ``target`` stays as it was. 409 is ``stale``;
    any other status, a redirect, a missing etag header, more than
    ``max_bytes``, a short read, a broken stream or one slower than
    FETCH_MIN_BYTES_PER_SECOND is not ``ok``. ``lost`` says whether the PHP app
    had a part in it.
    """
    part = target.with_name(target.name + ".part")
    try:
        async with asyncio.timeout(FETCH_GRACE_SECONDS) as limit:
            result = await _stream(client, claim, part, max_bytes, limit)
    except (httpx.HTTPError, TimeoutError) as exc:
        LOGGER.warning("source download broke off", extra={"job_id": claim.job_id, "exc_type": type(exc).__name__})
        result = FetchResult(ok=False, stale=False, sha256=None, size=0, etag=None, http_status=None, lost=True)
    except OSError as exc:
        LOGGER.warning("source could not be written", extra={"job_id": claim.job_id, "exc_type": type(exc).__name__})
        result = FetchResult(ok=False, stale=False, sha256=None, size=0, etag=None, http_status=None)
    if result.ok:
        await asyncio.to_thread(os.replace, part, target)
        LOGGER.info("source fetched", extra={"job_id": claim.job_id, "bytes": result.size})
    else:
        await asyncio.to_thread(_unlink, part)
    return result


# -- the handshake ---------------------------------------------------------------


async def _ask_handshake(client: httpx.AsyncClient) -> tuple[int | None, str | None]:
    try:
        response = await client.get(
            _base_url() + HANDSHAKE_PATH,
            params={"format": "json"},
            headers=app_api_headers() | {"Accept": "application/json"},
            follow_redirects=False,
        )
    except httpx.HTTPError as exc:
        LOGGER.debug("handshake not answered", extra={"exc_type": type(exc).__name__})
        return None, None
    if response.status_code != _OK:
        return response.status_code, None
    data = _mapping(_ocs_data(response))
    version = data.get("version") if data is not None else None
    return _OK, version if isinstance(version, str) else None


async def fetch_handshake(client: httpx.AsyncClient | None = None) -> tuple[int | None, str | None]:
    """Ask the PHP app whether it is there; returns (status, version).

    200 with the version string as the PHP app sent it (unchecked, companion.py
    validates it), an error status as it came (404: not installed or not
    enabled, 412: AppAPI has not enabled this container yet), and
    ``(None, None)`` when the instance could not be reached. Raises when no
    client can be made (a CA file that is missing). The caller limits the time
    of the whole answer (companion.HANDSHAKE_SECONDS).
    """
    if client is not None:
        return await _ask_handshake(client)
    async with new_client() as owned:
        return await _ask_handshake(owned)
