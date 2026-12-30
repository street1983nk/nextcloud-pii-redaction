"""Over the wire: the handshake gets through and the questions for a task do not (T-04-164).

The real runner, client and companion state against a server on the loopback;
only the clock is moved.
"""

import json
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from pii_redaction_backend import companion, nc
from pii_redaction_backend.runner.runner import Runner
from tests.conftest import REPO_ROOT
from tests.drip_server import DripServer, dripping

HANDSHAKE = (200, json.dumps({"ocs": {"meta": {}, "data": {"version": "0.1.0"}}}).encode())
EMPTY_QUEUE = (200, json.dumps({"ocs": {"meta": {}, "data": []}}).encode())
STEP_SECONDS = 60


@pytest.fixture(autouse=True)
def fresh_state() -> Iterator[None]:
    companion.reset()
    yield
    companion.reset()


@pytest.mark.parametrize("memory", [True, False], ids=["claim", "claim-purge"])
@pytest.mark.parametrize(
    "answer",
    [(200, b"<html>"), (403, b""), (404, b""), (405, b""), (500, b""), None],
    ids=["foreign page", "403", "404", "405", "500", "drips"],
)
async def test_a_silent_queue_is_reported_and_its_return_too(
    monkeypatch: pytest.MonkeyPatch, answer: tuple[int, bytes] | None, memory: bool
) -> None:
    now = [1000.0]
    monkeypatch.setattr(companion, "_clock", lambda: now[0])
    patience = nc.ANSWER_SECONDS
    monkeypatch.setattr(nc, "ANSWER_SECONDS", 0.1)
    queue: list[tuple[int, bytes] | None] = [answer]
    servers: list[DripServer] = []

    def answers(_number: int) -> tuple[int, bytes] | None:
        return HANDSHAKE if servers[0].method == "GET" else queue[0]

    with dripping(answers) as server:
        servers.append(server)
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        worker = Runner(admit=lambda _kind: memory)
        seen: list[str] = []
        for _ in range(7):
            state = await companion.check_once()
            await worker.run_once()
            seen.append(companion.reported(state))
            now[0] += STEP_SECONDS
        assert seen == ["ok"] * 5 + ["missing"] * 2

        # Good answers get the time they have in the product: a slow computer is no silence.
        monkeypatch.setattr(nc, "ANSWER_SECONDS", patience)
        queue[0] = EMPTY_QUEUE
        for _ in range(companion.DOUBT_MAX_WEIGHT):
            await worker.run_once()
        assert companion.reported(companion.current()) == "ok"
        await worker._drop_client()


@pytest.mark.parametrize("answer", [(403, b"<html>"), (500, b""), (200, b"<html>")], ids=["403", "500", "foreign page"])
async def test_reports_that_do_not_arrive_are_reported_and_their_return_too(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, answer: tuple[int, bytes]
) -> None:
    """Something in between takes the empty question and not the report: the same purge comes back for ever."""
    now = [1000.0]
    monkeypatch.setattr(companion, "_clock", lambda: now[0])
    purge = {"jobId": 7, "task": "purge", "token": "0123456789abcdef" * 2, "fileId": 42, "userId": "alice"}
    purge |= {"etag": "6a1f3c0e9b2d4", "leaseSeconds": 60}
    task = (200, json.dumps({"ocs": {"meta": {}, "data": purge}}).encode())
    ack = [answer]
    servers: list[DripServer] = []

    def answers(_number: int) -> tuple[int, bytes] | None:
        if servers[0].method == "GET":
            return HANDSHAKE
        return ack[0] if servers[0].path.endswith("/7/ack") else task

    async def no_pause(_seconds: float) -> None:
        return

    with dripping(answers) as server:
        servers.append(server)
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        worker = Runner(
            admit=lambda _kind: True,
            sleep=no_pause,
            state_db=lambda: tmp_path / "state.db",
            work_dir=lambda job: tmp_path / "work" / str(job),
        )
        seen: list[str] = []
        for _ in range(7):
            state = await companion.check_once()
            assert await worker.run_once() is True
            seen.append(companion.reported(state))
            now[0] += STEP_SECONDS
        assert seen == ["ok"] * 5 + ["missing"] * 2

        ack[0] = (200, json.dumps({"ocs": {"meta": {}, "data": {"ok": True}}}).encode())
        assert await worker.run_once() is True
        assert companion.reported(companion.current()) == "ok"
        await worker._drop_client()


def _ocs(data: object, status: int = 200) -> tuple[int, bytes]:
    return status, json.dumps({"ocs": {"meta": {}, "data": data}}).encode()


@pytest.mark.parametrize("users", [["alice"] * 7, ["alice"] * 3 + ["bob"] * 4], ids=["one user", "two users"])
@pytest.mark.parametrize("files", [[42, 42, 42, 43, 43, 43, 44], [42] * 7], ids=["several files", "one file"])
@pytest.mark.parametrize("answer", [(403, b"<html>"), (404, b"<html>"), (409, b""), (502, b"")], ids=lambda a: a[0])
async def test_sources_that_do_not_arrive_are_reported_and_their_return_too(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, answer: tuple[int, bytes], files: list[int], users: list[str]
) -> None:
    """Something in between answers for the file alone: no job ends by it, and it does not stay green (WR-02).

    A page below 500 is counted by file. From 500 on the storage of one user may be the cause,
    whatever the file, so only a second user turns it red (N-12).
    """
    now = [1000.0]
    monkeypatch.setattr(companion, "_clock", lambda: now[0])
    wanted = list(zip(files, users, strict=True))
    source = [answer]
    acks: list[str] = []
    servers: list[DripServer] = []

    def answers(_number: int) -> tuple[int, bytes] | None:
        path = servers[0].path
        if "/files/" in path:
            return source[0]
        if servers[0].method == "GET":
            return HANDSHAKE
        if path.endswith("/claim"):
            file_id, user = wanted.pop(0)
            task = {"jobId": 7, "task": "analyze", "token": "0123456789abcdef" * 2, "fileId": file_id}
            task |= {"userId": user, "etag": "6a1f3c0e9b2d4", "leaseSeconds": 120, "expected": "pdf"}
            return _ocs(task)
        if path.endswith("/ack"):
            acks.append(path)
        return _ocs({"ok": True})

    with dripping(answers) as server:
        servers.append(server)
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        worker = Runner(
            admit=lambda _kind: True,
            state_db=lambda: tmp_path / "state.db",
            work_dir=lambda job: tmp_path / "work" / str(job),
        )
        seen: list[str] = []
        for _ in files:
            state = await companion.check_once()
            assert await worker.run_once() is True
            seen.append(companion.reported(state))
            now[0] += STEP_SECONDS
        assert acks == []
        causes = files if answer[0] < 500 else users
        assert seen == (["ok"] * 7 if len(set(causes)) == 1 else ["ok"] * 5 + ["missing"] * 2)

        # The PHP app says no itself: that file ends its job, and the way is free again.
        source[0], wanted[:] = _ocs([], 404), [(45, "alice")]
        assert await worker.run_once() is True
        assert len(acks) == 1
        assert companion.reported(companion.current()) == "ok"
        await worker._drop_client()


@pytest.mark.parametrize("task", ["analyze", "purge"])
@pytest.mark.parametrize("jobs", [[7, 7, 7, 8, 8, 8, 9], [7] * 7], ids=["several tasks", "one task"])
async def test_reports_the_app_rejects_are_reported_from_the_second_task_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, jobs: list[int], task: str
) -> None:
    """400 of the PHP app for what one task reports closes no checks for everybody, for every task it does (WR-03)."""
    now = [1000.0]
    monkeypatch.setattr(companion, "_clock", lambda: now[0])
    waiting = list(jobs)
    verdict = [_ocs([], 400)]
    servers: list[DripServer] = []

    def answers(_number: int) -> tuple[int, bytes] | None:
        path = servers[0].path
        if servers[0].method == "GET":
            # The file of the check is gone: its end is reported at once.
            return _ocs([], 404) if "/files/" in path else HANDSHAKE
        if path.endswith("/claim"):
            claim = {"jobId": waiting.pop(0), "task": task, "token": "0123456789abcdef" * 2, "fileId": 42}
            claim |= {"userId": "alice", "etag": "6a1f3c0e9b2d4", "leaseSeconds": 120, "expected": "pdf"}
            return _ocs(claim)
        return verdict[0] if path.endswith("/ack") else _ocs({"ok": True})

    with dripping(answers) as server:
        servers.append(server)
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        worker = Runner(
            admit=lambda _kind: True,
            state_db=lambda: tmp_path / "state.db",
            work_dir=lambda job: tmp_path / "work" / str(job),
        )
        seen: list[str] = []
        for _ in jobs:
            state = await companion.check_once()
            assert await worker.run_once() is True
            seen.append(companion.reported(state))
            now[0] += STEP_SECONDS
        assert seen == (["ok"] * 7 if len(set(jobs)) == 1 else ["ok"] * 5 + ["missing"] * 2)

        verdict[0], waiting[:] = _ocs({"ok": True}), [10]
        assert await worker.run_once() is True
        assert companion.reported(companion.current()) == "ok"
        await worker._drop_client()


async def test_a_long_page_reaches_the_review_within_the_side_the_app_takes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The way of WR-03 with the real children, up to the ack: 200 x 14 400 pt, 24 000 px at 120 dpi."""
    import pymupdf

    from pii_redaction_backend.workers import index, precheck, render

    document = pymupdf.open()
    document.new_page(width=200, height=14_400).insert_text((20, 100), "Testseite")
    source = document.tobytes()
    document.close()
    task = {"jobId": 7, "task": "analyze", "token": "0123456789abcdef" * 2, "fileId": 42, "userId": "alice"}
    task |= {"etag": "6a1f3c0e9b2d4", "leaseSeconds": 120, "expected": "pdf"}
    images: list[dict[str, int]] = []

    async def in_process(args: list[str], **_kwargs: object) -> None:
        name = args[3].rsplit(".", 1)[-1]
        assert {"precheck": precheck, "render": render, "index": index}[name].main(args[4:]) == 0

    async def ack(_client: object, _job: object, result: object, **fields: object) -> nc.Outcome:
        assert result == "review", fields
        width, height = fields["image"]  # type: ignore[misc]
        images.append({"width": width, "height": height})
        return nc.Outcome.OK

    def answers(_number: int) -> tuple[int, bytes] | None:
        if servers[0].method == "GET":
            return 200, source
        return _ocs(task if servers[0].path.endswith("/claim") else {"ok": True})

    servers: list[DripServer] = []
    with dripping(answers) as server:
        servers.append(server)
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        worker = Runner(
            admit=lambda _kind: True,
            may_work=lambda: True,
            run_child=in_process,
            ack=ack,
            state_db=lambda: tmp_path / "state.db",
            work_dir=lambda job: tmp_path / "work" / str(job),
        )
        assert await worker.run_once() is True
        await worker._drop_client()
    queue = (REPO_ROOT / "php" / "lib" / "Controller" / "QueueController.php").read_text(encoding="utf-8")
    (side,) = re.findall(r"public const MAX_IMAGE_SIDE = (\d+);", queue)
    assert len(images) == 1
    assert images[0]["width"] < images[0]["height"] <= int(side)
