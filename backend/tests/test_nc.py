"""nc.py: the queue client and the job bound source download, against a fake transport.

No request leaves the computer: a test hands in an ``httpx.AsyncClient`` on an
``httpx.MockTransport`` that records what the container sent and answers like
the PHP app would (OCS envelope, ``X-Pii-Etag``, 409 for a changed file). Only
the cookie test and those about answers that never end use the real client,
against a server on the loopback.
"""

import asyncio
import base64
import hashlib
import json
import logging
import threading
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from pii_redaction_backend import config, logs, nc
from pii_redaction_backend.index.model import Hint, HintType
from pii_redaction_backend.model import AckResult, Reason, Stage, Task
from tests.conftest import SECRET
from tests.drip_server import dripping

TOKEN = "0123456789abcdef0123456789abcdef"  # noqa: S105 - a test value in the shape of a claim token
ETAG = "6a1f3c0e9b2d4"
CONTENT = b"%PDF-1.7 fake source bytes " * 200
CLAIM_ANSWER = {
    "jobId": 7,
    "task": "analyze",
    "token": TOKEN,
    "fileId": 42,
    "userId": "alice",
    "etag": ETAG,
    "leaseSeconds": 120,
    "expected": "pdf",
    "confirmed": False,
}


def _ocs(data: object, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json={"ocs": {"meta": {"status": "ok"}, "data": data}})


class Recorder:
    """A fake PHP app: records each request and answers through a handler."""

    def __init__(self, handler: Callable[[httpx.Request], httpx.Response]) -> None:
        self.handler = handler
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.handler(request)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self), follow_redirects=False)

    def body(self, index: int = -1) -> dict[str, object]:
        return json.loads(self.requests[index].content)


def _entries(directory: Path) -> list[Path]:
    """What a directory holds, synchronous on purpose (no blocking call inside a coroutine)."""
    return sorted(directory.iterdir())


def _claim(**fields: object) -> nc.Claim:
    values: dict[str, object] = {
        "job_id": 7,
        "task": Task.ANALYZE,
        "token": TOKEN,
        "file_id": 42,
        "user_id": "alice",
        "etag": ETAG,
        "lease_seconds": 120,
        "expected": "pdf",
        "confirmed": False,
    } | fields
    return nc.Claim(**values)  # pyright: ignore[reportArgumentType]


# -- signed headers --------------------------------------------------------------


def test_queue_calls_carry_the_app_id_and_an_empty_user() -> None:
    headers = nc.app_api_headers()

    assert headers["EX-APP-ID"] == "pii_redaction_backend"
    assert base64.b64decode(headers["AUTHORIZATION-APP-API"]).decode() == f":{SECRET}"
    assert headers["OCS-APIRequest"] == "true"


def test_the_client_never_follows_a_redirect() -> None:
    client = nc.new_client()

    assert client.follow_redirects is False


@contextmanager
def _server_with_a_session(seen: list[tuple[str, str | None]]) -> Iterator[str]:
    """A Nextcloud on the loopback that opens a session with every answer, like the real one."""

    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            seen.append((self.path.split("?")[0].rsplit("/", 1)[-1], self.headers.get("Cookie")))
            body = json.dumps({"ocs": {"meta": {"status": "ok"}, "data": {"version": "0.1.0"}}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Set-Cookie", "ocinstance=abc; path=/; HttpOnly; SameSite=Lax")
            self.send_header("Set-Cookie", "oc_sessionPassphrase=def; path=/; HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = _answer

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - the name of the base class
            """Quiet."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


async def test_the_client_never_sends_a_cookie_back(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The PHP app refuses a request with a cookie: a session proves an earlier request, not this one."""
    seen: list[tuple[str, str | None]] = []
    with _server_with_a_session(seen) as address:
        monkeypatch.setenv("NEXTCLOUD_URL", address)
        async with nc.new_client() as client:
            await nc.claim(client)
            await nc.claim_purge(client)
            assert await nc.progress(client, _claim(), Stage.FETCHING, None, None)
            await nc.fetch_source(client, _claim(), tmp_path / "source.pdf", max_bytes=1024)
            assert await nc.ack(client, _claim(), AckResult.PURGED)
            assert await nc.fetch_handshake(client) == (200, "0.1.0")
            await nc.claim(client)

    assert seen == [(name, None) for name in ("claim", "claim-purge", "progress", "7", "ack", "handshake", "claim")]


# -- claim -----------------------------------------------------------------------


async def test_a_full_answer_is_a_claim() -> None:
    php = Recorder(lambda _request: _ocs(CLAIM_ANSWER))

    async with php.client() as client:
        claim = await nc.claim(client)

    assert claim == _claim()
    request = php.requests[0]
    assert request.method == "POST"
    assert request.url.path == "/ocs/v2.php/apps/pii_redaction/api/v1/queue/claim"
    assert request.url.params["format"] == "json"
    assert request.headers["EX-APP-ID"] == "pii_redaction_backend"


@pytest.mark.parametrize("data", [{}, [], None, "no"])
async def test_an_empty_answer_is_no_claim(data: object) -> None:
    async with Recorder(lambda _request: _ocs(data)).client() as client:
        assert await nc.claim(client) is None


@pytest.mark.parametrize(
    "change",
    [
        {"task": "delete"},
        {"jobId": -3},
        {"jobId": True},
        {"jobId": "7x"},
        {"token": None},
        {"token": "not hex!"},
        {"etag": "e" * 41},
        {"etag": ""},
        {"fileId": 0},
        {"userId": ""},
        {"userId": "a" * 65},
        {"userId": "alice\nbob"},
        {"leaseSeconds": 0},
    ],
)
async def test_a_field_outside_its_shape_discards_the_claim(change: dict[str, object]) -> None:
    answer = CLAIM_ANSWER | change

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        assert await nc.claim(client) is None


async def test_a_missing_field_discards_the_claim() -> None:
    answer = {key: value for key, value in CLAIM_ANSWER.items() if key != "token"}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        assert await nc.claim(client) is None


# -- claim: expected and confirmed (plan 02-15/02-19, JOB-05) ----------------------


@pytest.mark.parametrize(
    "change",
    [
        {"expected": "doc"},
        {"expected": "PDF"},
        {"expected": ""},
        {"expected": 1},
        {"expected": ["pdf"]},
        {"confirmed": "true"},
        {"confirmed": 1},
        {"confirmed": None},
    ],
)
async def test_an_analyze_claim_with_expected_or_confirmed_outside_its_shape_is_discarded(
    change: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    answer = CLAIM_ANSWER | change

    with caplog.at_level(logging.WARNING, logger="pii_redaction_backend"):
        async with Recorder(lambda _request: _ocs(answer)).client() as client:
            assert await nc.claim(client) is None

    (record,) = [record for record in caplog.records if record.getMessage() == "claim answer discarded"]
    assert record.__dict__["reason"] == "shape"


async def test_an_analyze_claim_without_expected_is_discarded() -> None:
    answer = {key: value for key, value in CLAIM_ANSWER.items() if key != "expected"}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        assert await nc.claim(client) is None


async def test_expected_null_is_a_claim_without_a_format() -> None:
    # The PHP app sends null when the file is gone or its mime type is no
    # longer one of the three (02-15); the runner ends such a job itself.
    answer = CLAIM_ANSWER | {"expected": None}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        claim = await nc.claim(client)

    assert claim == _claim(expected=None)


@pytest.mark.parametrize("word", ["pdf", "docx", "odt"])
async def test_every_format_word_is_taken(word: str) -> None:
    answer = CLAIM_ANSWER | {"expected": word, "confirmed": True}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        claim = await nc.claim(client)

    assert claim == _claim(expected=word, confirmed=True)


async def test_a_missing_confirmed_is_false() -> None:
    answer = {key: value for key, value in CLAIM_ANSWER.items() if key != "confirmed"}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        claim = await nc.claim(client)

    assert claim is not None
    assert claim.confirmed is False


@pytest.mark.parametrize("task", [Task.APPLY, Task.PURGE])
async def test_other_tasks_carry_neither_format_nor_confirmation(task: Task) -> None:
    # Apply and purge claims of the PHP app carry neither field (02-15); a
    # stray value is not taken over into the claim.
    base = {key: value for key, value in CLAIM_ANSWER.items() if key not in {"expected", "confirmed"}}
    answer = base | {"task": task.value}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        claim = await nc.claim(client)

    assert claim == _claim(task=task, expected=None, confirmed=False)


async def test_numbers_as_strings_are_accepted_like_ocs_may_send_them() -> None:
    answer = CLAIM_ANSWER | {"jobId": "7", "fileId": "42", "leaseSeconds": "120"}

    async with Recorder(lambda _request: _ocs(answer)).client() as client:
        assert await nc.claim(client) == _claim()


@pytest.mark.parametrize("status", [401, 412, 500])
async def test_an_error_status_is_no_answer_of_the_queue(status: int) -> None:
    async with Recorder(lambda _request: _ocs(CLAIM_ANSWER, status)).client() as client:
        with pytest.raises(nc.QueueSilent):
            await nc.claim(client)


@pytest.mark.parametrize("status", [403, 404])
async def test_a_queue_route_that_is_gone_says_so(status: int) -> None:
    # 404: the PHP app is disabled or removed; 403: it does not take this
    # container for its backend. The runner asks the handshake at once.
    async with Recorder(lambda _request: _ocs(CLAIM_ANSWER, status)).client() as client:
        with pytest.raises(nc.CompanionGone) as raised:
            await nc.claim(client)

    assert raised.value.http_status == status


async def test_a_network_error_is_no_answer_of_the_queue() -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    async with Recorder(broken).client() as client:
        with pytest.raises(nc.QueueSilent):
            await nc.claim(client)


@pytest.mark.parametrize("ask", ["claim", "claim_purge"])
@pytest.mark.parametrize("body", ["<html>", "", "[]", "{}", '{"ocs": {}}', '{"ocs": {"meta": {}}}', '{"ocs": []}'])
async def test_a_200_of_somebody_else_is_no_answer_of_the_queue(ask: str, body: str) -> None:
    # A login page or a proxy that answers everything: an empty queue looks different.
    async with Recorder(lambda _request: httpx.Response(200, text=body)).client() as client:
        with pytest.raises(nc.QueueSilent):
            await getattr(nc, ask)(client)


# -- claim_purge: purge tasks alone, for a runner without memory (plan 04-42) ---------


PURGE_ANSWER = {key: value for key, value in CLAIM_ANSWER.items() if key not in {"expected", "confirmed"}} | {
    "task": "purge"
}


async def test_claim_purge_asks_its_own_route() -> None:
    php = Recorder(lambda _request: _ocs(PURGE_ANSWER))

    async with php.client() as client:
        claim = await nc.claim_purge(client)

    assert claim == _claim(task=Task.PURGE, expected=None)
    (request,) = php.requests
    assert request.method == "POST"
    assert request.url.path == "/ocs/v2.php/apps/pii_redaction/api/v1/queue/claim-purge"
    assert request.headers["EX-APP-ID"] == "pii_redaction_backend"
    assert php.body() == {}


@pytest.mark.parametrize("task", ["analyze", "apply"])
async def test_claim_purge_discards_every_other_task(task: str, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING, logger="pii_redaction_backend"):
        async with Recorder(lambda _request: _ocs(CLAIM_ANSWER | {"task": task})).client() as client:
            assert await nc.claim_purge(client) is None

    (record,) = [record for record in caplog.records if record.getMessage() == "claim answer discarded"]
    assert record.__dict__["reason"] == "task"


@pytest.mark.parametrize("data", [{}, [], None, PURGE_ANSWER | {"token": "not hex!"}])
async def test_claim_purge_without_a_usable_task_is_none(data: object) -> None:
    async with Recorder(lambda _request: _ocs(data)).client() as client:
        assert await nc.claim_purge(client) is None


@pytest.mark.parametrize("status", [401, 403, 412, 500, 503])
async def test_a_refused_purge_claim_leaves_one_line(status: int, caplog: pytest.LogCaptureFixture) -> None:
    # Wrong credentials would otherwise stop every deletion in silence (IN-07).
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        async with Recorder(lambda _request: _ocs(PURGE_ANSWER, status)).client() as client:
            with pytest.raises(nc.QueueSilent) as raised:
                await nc.claim_purge(client)
    assert not isinstance(raised.value, nc.CompanionGone)

    (record,) = caplog.records
    line = json.loads(logs.JsonFormatter().format(record))
    assert set(line) == {"ts", "level", "logger", "msg", "http_status"}
    assert (line["msg"], line["http_status"]) == ("purge claim refused", status)


@pytest.mark.parametrize("status", [404, 405])
async def test_a_purge_route_that_is_not_there_is_silent_and_leaves_no_line(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    # No word about the PHP app itself: no CompanionGone, and no line that
    # counts as a refused claim (deploy-harp.yml counts those). The runner
    # counts it, so deletions that wait for ever show up (companion.note_queue).
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        async with Recorder(lambda _request: _ocs(PURGE_ANSWER, status)).client() as client:
            with pytest.raises(nc.QueueSilent) as raised:
                await nc.claim_purge(client)
    assert not isinstance(raised.value, nc.CompanionGone)

    assert [record.getMessage() for record in caplog.records] == []


async def test_claim_purge_without_an_answer_says_so() -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    async with Recorder(broken).client() as client:
        with pytest.raises(nc.QueueSilent):
            await nc.claim_purge(client)


# -- progress and ack ------------------------------------------------------------


async def test_progress_sends_the_stage_and_the_pages() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        assert await nc.progress(client, _claim(), Stage.RENDERING, 0, 3) is True

    assert php.requests[0].url.path == "/ocs/v2.php/apps/pii_redaction/api/v1/queue/7/progress"
    assert php.body() == {"token": TOKEN, "stage": "rendering", "pagesDone": 0, "pagesTotal": 3}


async def test_progress_with_a_409_is_false() -> None:
    async with Recorder(lambda _request: _ocs(None, 409)).client() as client:
        assert await nc.progress(client, _claim(), Stage.FETCHING, None, None) is False


async def test_progress_refuses_a_word_outside_the_list_before_sending() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        with pytest.raises(ValueError, match="is not a valid"):
            await nc.progress(client, _claim(), "uploading", None, None)  # pyright: ignore[reportArgumentType]

    assert php.requests == []


async def test_ack_review_sends_the_closed_fields() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        done = await nc.ack(client, _claim(), AckResult.REVIEW, pages_total=3, etag_seen=ETAG, image=(992, 1403))

    assert done is True
    assert php.requests[0].url.path == "/ocs/v2.php/apps/pii_redaction/api/v1/queue/7/ack"
    assert php.body() == {
        "token": TOKEN,
        "result": "review",
        "pagesTotal": 3,
        "etagSeen": ETAG,
        "image": {"width": 992, "height": 1403},
        "hints": [],
    }


async def test_ack_failed_carries_the_reason_and_verified_the_output() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))
    digest = hashlib.sha256(b"x").hexdigest()

    async with php.client() as client:
        assert await nc.ack(client, _claim(), AckResult.FAILED, reason=Reason.RENDER_FAILED)
        assert await nc.ack(client, _claim(), AckResult.VERIFIED, output=(digest, 1234))

    assert php.body(0) == {"token": TOKEN, "result": "failed", "reason": "render_failed"}
    assert php.body(1) == {"token": TOKEN, "result": "verified", "output": {"sha256": digest, "size": 1234}}


async def test_ack_with_a_409_is_false() -> None:
    async with Recorder(lambda _request: _ocs(None, 409)).client() as client:
        assert await nc.ack(client, _claim(), AckResult.PURGED) is False


REPORTS = {
    "progress": lambda client: nc.progress_outcome(client, _claim(), Stage.RENDERING, 0, 3),
    "ack": lambda client: nc.ack_outcome(client, _claim(), AckResult.PURGED),
}


@pytest.mark.parametrize("report", sorted(REPORTS))
@pytest.mark.parametrize("status", [200, 400, 403, 404, 413])
async def test_an_answer_of_somebody_else_decides_nothing_about_a_report(report: str, status: int) -> None:
    # A proxy that does not let the body through, or a login page: the PHP app never saw the report.
    async with Recorder(lambda _request: httpx.Response(status, text="<html>")).client() as client:
        assert await REPORTS[report](client) is nc.Outcome.UNREACHABLE


@pytest.mark.parametrize("report", sorted(REPORTS))
@pytest.mark.parametrize("status", [500, 502, 503, 504, 408, 429, 302, 307, 204])
async def test_a_server_error_is_no_refusal(report: str, status: int) -> None:
    # Maintenance mode, a proxy or an overloaded server answered, not the PHP
    # app: the lease may still be alive (plan 04-42, CR-01a).
    php = Recorder(lambda _request: httpx.Response(status, headers={"Location": "http://elsewhere.invalid/x"}))

    async with php.client() as client:
        assert await REPORTS[report](client) is nc.Outcome.UNREACHABLE

    assert len(php.requests) == 1, "one request, no redirect followed"


@pytest.mark.parametrize("report", sorted(REPORTS))
@pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 412, 423, 451, 499])
async def test_an_answer_of_the_app_against_a_report_is_a_refusal(report: str, status: int) -> None:
    async with Recorder(lambda _request: _ocs(None, status)).client() as client:
        outcome = await REPORTS[report](client)
    # 409 is a decision about the task; with any other the PHP app did not take the report for one.
    assert outcome is (nc.Outcome.REFUSED if status == 409 else nc.Outcome.REJECTED)
    assert outcome.stops


@pytest.mark.parametrize(
    "kwargs",
    [
        {"reason": "file.pdf"},
        {"output": ("not a hash", 3)},
        {"output": ("a" * 64, -1)},
        {"image": (0, 10)},
        {"pages_total": -1},
    ],
)
async def test_ack_refuses_values_outside_their_shape(kwargs: dict[str, object]) -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        with pytest.raises(ValueError):  # noqa: PT011 - each shape has its own message
            await nc.ack(client, _claim(), AckResult.FAILED, **kwargs)  # pyright: ignore[reportArgumentType]

    assert php.requests == []


async def test_ack_confirm_sends_only_the_word() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        assert await nc.ack(client, _claim(), AckResult.CONFIRM) is True

    assert php.body() == {"token": TOKEN, "result": "confirm"}


async def test_ack_review_carries_the_cleaning_flags() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        await nc.ack(
            client,
            _claim(),
            AckResult.REVIEW,
            pages_total=3,
            etag_seen=ETAG,
            image=(992, 1403),
            macros_removed=True,
            external_links_removed=10_000,
        )
        await nc.ack(
            client,
            _claim(),
            AckResult.REVIEW,
            pages_total=3,
            etag_seen=ETAG,
            image=(992, 1403),
            owner_protection_dropped=False,
            external_links_removed=0,
        )

    assert php.body(0)["macrosRemoved"] is True
    assert php.body(0)["externalLinksRemoved"] == 10_000
    assert "ownerProtectionDropped" not in php.body(0)
    assert php.body(1)["ownerProtectionDropped"] is False
    assert php.body(1)["externalLinksRemoved"] == 0
    assert "macrosRemoved" not in php.body(1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"macros_removed": "yes"},
        {"macros_removed": 1},
        {"owner_protection_dropped": 0},
        {"owner_protection_dropped": "false"},
        {"external_links_removed": -1},
        {"external_links_removed": 10_001},
        {"external_links_removed": True},
        {"external_links_removed": "7"},
    ],
)
async def test_review_flags_outside_their_type_raise_before_sending(kwargs: dict[str, object]) -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        with pytest.raises(ValueError):  # noqa: PT011 - each flag has its own message
            await nc.ack(
                client,
                _claim(),
                AckResult.REVIEW,
                pages_total=3,
                etag_seen=ETAG,
                image=(992, 1403),
                **kwargs,  # pyright: ignore[reportArgumentType]
            )

    assert php.requests == []


@pytest.mark.parametrize("result", [AckResult.FAILED, AckResult.CONFIRM, AckResult.VERIFIED, AckResult.PURGED])
@pytest.mark.parametrize(
    "flag",
    [{"macros_removed": True}, {"external_links_removed": 0}, {"owner_protection_dropped": False}],
)
async def test_cleaning_flags_belong_to_review_only(result: AckResult, flag: dict[str, object]) -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        with pytest.raises(ValueError, match="review"):
            await nc.ack(client, _claim(), result, **flag)  # pyright: ignore[reportArgumentType]

    assert php.requests == []


async def test_a_network_error_in_ack_is_false() -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    async with Recorder(broken).client() as client:
        assert await nc.ack(client, _claim(), AckResult.PURGED) is False


# -- fetch_source ----------------------------------------------------------------


def _source(status: int = 200, *, content: bytes = CONTENT, etag: str | None = ETAG) -> Recorder:
    def answer(_request: httpx.Request) -> httpx.Response:
        headers = {"X-Pii-Etag": etag} if etag is not None else {}
        return httpx.Response(status, content=content, headers=headers)

    return Recorder(answer)


async def test_the_source_is_written_and_hashed_in_the_stream(tmp_path: Path) -> None:
    php = _source()
    target = tmp_path / "src"

    async with php.client() as client:
        result = await nc.fetch_source(client, _claim(), target, max_bytes=1 << 20)

    assert result == nc.FetchResult(
        ok=True,
        stale=False,
        sha256=hashlib.sha256(CONTENT).hexdigest(),
        size=len(CONTENT),
        etag=ETAG,
        http_status=200,
    )
    assert target.read_bytes() == CONTENT
    assert _entries(tmp_path) == [target]
    request = php.requests[0]
    assert request.method == "GET"
    assert request.url.path == "/ocs/v2.php/apps/pii_redaction/api/v1/files/7"
    assert request.url.params["token"] == TOKEN


def _refusal(status: int) -> Recorder:
    """A DataResponse of the GatewayController: OCS answers in XML unless the request asks for JSON."""

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("format") == "json":
            return _ocs([], status)
        return httpx.Response(status, text="<?xml version='1.0'?><ocs><meta/><data/></ocs>")

    return Recorder(answer)


async def _fetch(php: Recorder, tmp_path: Path) -> nc.FetchResult:
    async with php.client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)
    assert (_entries(tmp_path) == []) is not result.ok
    return result


async def test_a_409_is_stale(tmp_path: Path) -> None:
    result = await _fetch(_refusal(409), tmp_path)

    assert (result.ok, result.stale, result.lost, result.http_status) == (False, True, False, 409)


@pytest.mark.parametrize("status", [400, 403, 404, 423, 503])
async def test_a_refusal_of_the_gateway_arrives(tmp_path: Path, status: int) -> None:
    result = await _fetch(_refusal(status), tmp_path)

    assert (result.ok, result.stale, result.lost, result.http_status) == (False, False, False, status)


FOREIGN = {
    "page": b"<html>",
    "nothing": b"",
    "json of somebody else": b'{"error": "denied"}',
    "envelope without data": b'{"ocs": {"meta": {}}}',
    "nested without end": b"[" * 60_000,
    "envelope behind too much": b" " * nc.REFUSAL_MAX_BYTES + b'{"ocs": {"meta": {}, "data": []}}',
}


@pytest.mark.parametrize("body", FOREIGN.values(), ids=FOREIGN)
@pytest.mark.parametrize("status", [302, 400, 403, 404, 409, 500, 503])
async def test_an_answer_of_somebody_else_decides_nothing_about_the_file(
    tmp_path: Path, status: int, body: bytes
) -> None:
    """The rule of every report: a proxy that refuses the way to the file is not the PHP app (WR-02)."""
    result = await _fetch(_source(status, content=body), tmp_path)

    assert (result.ok, result.stale, result.lost, result.http_status) == (False, False, True, status)


@pytest.mark.parametrize("endless", ["blocks", "silence"])
async def test_a_refusal_is_read_only_up_to_a_size_and_a_time(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, endless: str
) -> None:
    monkeypatch.setattr(nc, "REFUSAL_SECONDS", 0.2 if endless == "silence" else 30.0)
    sent = 0

    class Endless(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            nonlocal sent
            while True:
                sent += 1
                yield b" " * 1024
                await asyncio.sleep(0 if endless == "blocks" else 3600)

    async with asyncio.timeout(10):
        result = await _fetch(Recorder(lambda _request: httpx.Response(404, stream=Endless())), tmp_path)

    assert (result.ok, result.lost, result.http_status) == (False, True, 404)
    assert sent <= nc.REFUSAL_MAX_BYTES // 1024 + 1


async def test_a_200_without_the_etag_of_the_gateway_is_somebody_else(tmp_path: Path) -> None:
    """The PHP app names it with every file, a login page does not."""
    assert (await _fetch(_source(content=b"<html>", etag=None), tmp_path)).lost is True


async def test_a_file_that_is_too_large_arrived(tmp_path: Path) -> None:
    result = await _fetch(_source(content=b"x" * ((1 << 20) + 1)), tmp_path)

    assert (result.ok, result.lost, result.http_status) == (False, False, 200)


@pytest.mark.parametrize("status", [403, 404, 500])
async def test_a_refusal_is_not_ok_and_writes_nothing(tmp_path: Path, status: int) -> None:
    async with _source(status, content=b"<ocs/>").client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)

    assert (result.ok, result.stale, result.sha256, result.http_status) == (False, False, None, status)
    assert _entries(tmp_path) == []


async def test_more_than_max_bytes_is_not_ok_and_leaves_no_part_file(tmp_path: Path) -> None:
    async with _source().client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=len(CONTENT) - 1)

    assert result.ok is False
    assert _entries(tmp_path) == []


async def test_a_redirect_is_not_followed(tmp_path: Path) -> None:
    php = Recorder(lambda _request: httpx.Response(302, headers={"Location": "http://elsewhere.invalid/x"}))

    async with php.client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)

    assert (result.ok, result.http_status) == (False, 302)
    assert len(php.requests) == 1
    assert _entries(tmp_path) == []


@pytest.mark.parametrize("etag", [None, "", "e" * 41])
async def test_a_missing_or_broken_etag_header_is_not_ok(tmp_path: Path, etag: str | None) -> None:
    async with _source(etag=etag).client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)

    assert (result.ok, result.etag) == (False, None)
    assert _entries(tmp_path) == []


async def test_a_stream_that_breaks_off_is_not_ok(tmp_path: Path) -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise httpx.RemoteProtocolError("peer closed")

    async with Recorder(broken).client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)

    assert (result.ok, result.lost, result.http_status) == (False, True, None)
    assert _entries(tmp_path) == []


async def test_an_existing_target_is_replaced_only_on_success(tmp_path: Path) -> None:
    target = tmp_path / "src"
    target.write_bytes(b"old")

    async with _source(409, content=b"").client() as client:
        await nc.fetch_source(client, _claim(), target, max_bytes=1 << 20)

    assert target.read_bytes() == b"old"


# -- answers that never end ---------------------------------------------------------------


@pytest.mark.parametrize("call", ["claim", "claim_purge", "progress", "ack"])
async def test_an_answer_of_the_queue_that_drips_is_no_answer(monkeypatch: pytest.MonkeyPatch, call: str) -> None:
    """Each read brings a byte in time, so only a limit for the whole answer ends it."""
    monkeypatch.setattr(nc, "ANSWER_SECONDS", 0.3)
    with dripping() as server:
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        async with nc.new_client() as client, asyncio.timeout(10):
            if call in {"claim", "claim_purge"}:
                with pytest.raises(nc.QueueSilent):
                    await getattr(nc, call)(client)
            elif call == "progress":
                outcome = await nc.progress_outcome(client, _claim(), Stage.FETCHING, None, None)
                assert outcome is nc.Outcome.UNREACHABLE
            else:
                assert await nc.ack_outcome(client, _claim(), AckResult.PURGED) is nc.Outcome.UNREACHABLE
    assert server.requests == 1


async def test_a_source_that_drips_is_given_up(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The heartbeat keeps the claim alive meanwhile, so nobody else would ever end such a job."""
    monkeypatch.setattr(nc, "FETCH_GRACE_SECONDS", 0.3)
    with dripping() as server:
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        async with nc.new_client() as client, asyncio.timeout(10):
            result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 28)

    # No status: nobody decided about the file, the job is handed out again.
    assert (result.ok, result.stale, result.lost, result.http_status) == (False, False, True, None)
    assert _entries(tmp_path) == []


async def test_a_slow_source_that_goes_on_arrives_whole(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Longer than the grace, faster than the lowest rate: no fixed limit cuts a large file off."""
    monkeypatch.setattr(nc, "FETCH_GRACE_SECONDS", 1.0)
    monkeypatch.setattr(nc, "FETCH_MIN_BYTES_PER_SECOND", 8 * 1024)
    monkeypatch.setattr(nc, "CHUNK_SIZE", 1024)
    block = b"x" * 8192

    class Slow(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            for _ in range(20):
                await asyncio.sleep(0.1)
                yield block

    php = Recorder(lambda _request: httpx.Response(200, stream=Slow(), headers={"X-Pii-Etag": ETAG}))
    started = time.monotonic()
    async with php.client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)

    assert (result.ok, result.size) == (True, 20 * len(block))
    assert time.monotonic() - started > nc.FETCH_GRACE_SECONDS


async def test_a_source_below_the_lowest_rate_is_given_up(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Whole blocks keep coming in time, but each of them buys only the time it is worth."""
    monkeypatch.setattr(nc, "FETCH_GRACE_SECONDS", 0.5)
    monkeypatch.setattr(nc, "CHUNK_SIZE", 1024)
    sent = 0

    class Crawl(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            nonlocal sent
            for _ in range(100):
                await asyncio.sleep(0.05)
                sent += 1
                yield b"x" * 1024

    php = Recorder(lambda _request: httpx.Response(200, stream=Crawl(), headers={"X-Pii-Etag": ETAG}))
    async with php.client() as client:
        result = await nc.fetch_source(client, _claim(), tmp_path / "src", max_bytes=1 << 20)

    assert (result.ok, result.http_status) == (False, None)
    assert 0 < sent < 100
    assert _entries(tmp_path) == []


def test_the_limits_leave_room_for_one_slow_read_and_for_the_largest_file() -> None:
    read, connect = nc._TIMEOUT.read, nc._TIMEOUT.connect
    assert read is not None
    assert connect is not None
    assert read + connect < nc.ANSWER_SECONDS
    # A refusal is a few hundred bytes, there at once behind its head.
    assert nc.REFUSAL_SECONDS < nc.FETCH_GRACE_SECONDS
    assert nc.REFUSAL_MAX_BYTES < nc.CHUNK_SIZE
    # The first block, at the lowest rate and after one slow read, is there before the grace is over.
    assert read + nc.CHUNK_SIZE / nc.FETCH_MIN_BYTES_PER_SECOND < nc.FETCH_GRACE_SECONDS
    # The largest file ends far below the fourteen days of the PHP app, three times over.
    longest = nc.FETCH_GRACE_SECONDS + config.MAX_SOURCE_BYTES / nc.FETCH_MIN_BYTES_PER_SECOND
    assert 3600 < longest < 2 * 3600


# -- the hints of a review ack (plan 03-13) ---------------------------------------------


async def test_ack_review_carries_the_hints_in_the_shape_of_to_answer() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))
    hints = [
        Hint(HintType.WHITE_TEXT, 2, (0, 10, 5000, 6000), 3),
        Hint(HintType.DOCUMENT_PROPERTIES, None, None, 1),
    ]

    async with php.client() as client:
        await nc.ack(client, _claim(), AckResult.REVIEW, pages_total=3, etag_seen=ETAG, image=(992, 1403), hints=hints)

    assert php.body()["hints"] == [hint.to_answer() for hint in hints]
    # Gegenprobe written out by hand, not through to_answer.
    assert php.body()["hints"] == [
        {"type": "white_text", "page": 2, "rect": [0, 10, 5000, 6000], "count": 3},
        {"type": "document_properties", "page": None, "rect": None, "count": 1},
    ]


async def test_ack_review_without_hints_sends_an_empty_list() -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        await nc.ack(client, _claim(), AckResult.REVIEW, pages_total=3, etag_seen=ETAG, image=(992, 1403))

    assert php.body()["hints"] == []


@pytest.mark.parametrize("result", [AckResult.FAILED, AckResult.CONFIRM, AckResult.VERIFIED, AckResult.PURGED])
async def test_hints_belong_to_review_only(result: AckResult) -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        with pytest.raises(ValueError, match="review"):
            await nc.ack(client, _claim(), result, hints=[])
        # Positive control: the same ack without hints carries no hints field.
        await nc.ack(client, _claim(), result, reason=Reason.RENDER_FAILED if result is AckResult.FAILED else None)

    assert len(php.requests) == 1
    assert "hints" not in php.body()


@pytest.mark.parametrize(
    "hints",
    [
        pytest.param([{"type": "white_text", "page": 1, "rect": None, "count": 1}], id="dict-not-hint"),
        pytest.param(["white_text"], id="word-not-hint"),
        pytest.param([Hint(HintType.WHITE_TEXT, 1, None, 1)] * 201, id="more-than-max"),
        pytest.param("white_text", id="string"),
    ],
)
async def test_hints_outside_their_shape_raise_before_sending(hints: object) -> None:
    php = Recorder(lambda _request: _ocs({"ok": True}))

    async with php.client() as client:
        with pytest.raises(ValueError, match="hints"):
            await nc.ack(
                client,
                _claim(),
                AckResult.REVIEW,
                pages_total=3,
                etag_seen=ETAG,
                image=(992, 1403),
                hints=hints,  # pyright: ignore[reportArgumentType]
            )

    assert php.requests == []
