"""The heartbeat against the lease of the PHP app: one lost request must not cost the task (WR-01).

The real ``Runner._heartbeat`` and the real client. The clock is one of the
event loop that jumps to the next thing due, so minutes pass at once and the
numbers are the ones of the product, not scaled ones.
"""

import asyncio
import json
import re
from collections.abc import Coroutine
from dataclasses import dataclass, field

import httpx
import pytest

from pii_redaction_backend import nc
from pii_redaction_backend.model import Stage, Task
from pii_redaction_backend.runner import runner
from tests.conftest import REPO_ROOT


def _php_lease(name: str) -> int:
    """A lease in seconds as the PHP app has it."""
    source = (REPO_ROOT / "php" / "lib" / "Db" / "JobMapper.php").read_text(encoding="utf-8")
    found = re.findall(rf"public const {name} = (\d+);", source)
    assert len(found) == 1, name
    return int(found[0])


class _JumpingLoop(asyncio.SelectorEventLoop):
    """Its time stands still while something runs and jumps to the next timer when nothing does."""

    def __init__(self) -> None:
        super().__init__()
        self.now = 0.0

    def time(self) -> float:
        return self.now

    def _run_once(self) -> None:
        if not self._ready:  # type: ignore[attr-defined]
            due = [handle.when() for handle in self._scheduled if not handle.cancelled()]  # type: ignore[attr-defined]
            self.now = max(self.now, min(due, default=self.now))
        super()._run_once()  # type: ignore[misc]


def _run(main: Coroutine[object, object, None]) -> None:
    with asyncio.Runner(loop_factory=_JumpingLoop) as loop:
        loop.run(main)


@dataclass
class Lease:
    """The rule of QueueController::progress: a lease that ran out is not extended any more, but answered 409."""

    hangs: frozenset[int]
    # A task without a word of its own: its lease began with the claim.
    until: float = field(default_factory=lambda: float(_php_lease("LEASE_ANALYZE")))
    asked: list[float] = field(default_factory=list)
    refused: int = 0

    async def __call__(self, _request: httpx.Request) -> httpx.Response:
        now = asyncio.get_running_loop().time()
        self.asked.append(now)
        if len(self.asked) in self.hangs:
            await asyncio.Event().wait()  # on the way for ever: the PHP app never sees it
        if self.until <= now:
            self.refused += 1
            return httpx.Response(409, json={"ocs": {"meta": {}, "data": []}})
        self.until = now + _php_lease("LEASE_ANALYZE")
        return httpx.Response(200, json={"ocs": {"meta": {}, "data": {"ok": True}}})


def _claim() -> nc.Claim:
    return nc.Claim(
        job_id=7, task=Task.ANALYZE, token="0" * 32, file_id=42, user_id="alice", etag="e", lease_seconds=120
    )


@dataclass
class Beating:
    """A heartbeat over a task that says nothing by itself, and what the companion state heard."""

    lease: Lease
    told: list[bool] = field(default_factory=list)
    stage: runner._StageBox = field(default_factory=lambda: runner._StageBox(Stage.INDEXING))

    async def over(self, seconds: float) -> "asyncio.Future[None]":
        """Let the task run this long, then end the heartbeat; the task as it stands."""
        work: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        beat = await self.start(work)
        await asyncio.sleep(seconds)
        beat.cancel()
        await asyncio.gather(beat, return_exceptions=True)
        return work

    async def start(self, work: "asyncio.Future[None]") -> "asyncio.Task[None]":
        client = httpx.AsyncClient(transport=httpx.MockTransport(self.lease))
        worker = runner.Runner(note_report=lambda answered, *_rest: self.told.append(answered))
        worker._client = client
        return asyncio.create_task(worker._heartbeat(_claim(), self.stage, work))


@pytest.mark.parametrize("hangs", [{1}, {2}, {1, 2}, {3, 4}, {2, 4, 6}], ids=str)
def test_a_heartbeat_that_hangs_does_not_cost_the_task(hangs: set[int]) -> None:
    beating = Beating(Lease(frozenset(hangs)))

    async def main() -> None:
        work = await beating.over(900)
        assert not work.cancelled()

    _run(main())
    assert not beating.stage.aborted
    assert beating.lease.refused == 0
    # The lost ones are told to the companion state like before (T-04-164), the others too.
    assert beating.told.count(False) == len(hangs)
    assert beating.told.count(True) >= 20


def test_positive_control_a_lease_that_ran_out_ends_the_task() -> None:
    beating = Beating(Lease(frozenset(range(1, 6))))

    async def main() -> None:
        work = await beating.over(900)
        assert work.cancelled()

    _run(main())
    assert beating.stage.aborted
    assert beating.lease.refused == 1


def test_a_heartbeat_with_answers_keeps_its_pace() -> None:
    """The short pause is for a lost one only."""
    beating = Beating(Lease(frozenset()))

    async def main() -> None:
        await beating.over(10 * runner.HEARTBEAT_SECONDS + 1)

    _run(main())
    assert beating.lease.asked == [runner.HEARTBEAT_SECONDS * n for n in range(1, 11)]


@pytest.mark.parametrize("after", [1.0, 20.0, 24.0], ids=["while it hangs", "as its limit ends", "in the pause"])
def test_the_end_of_the_task_ends_a_heartbeat_that_hangs(after: float) -> None:
    """The limit of one request must not take the cancellation of the task for its own."""
    beating = Beating(Lease(frozenset(range(1, 100))))

    async def main() -> None:
        loop = asyncio.get_running_loop()
        beat = await beating.start(loop.create_future())
        loop.call_later(runner.HEARTBEAT_SECONDS + after, beat.cancel)
        async with asyncio.timeout(300):
            with pytest.raises(asyncio.CancelledError):
                await beat
        assert loop.time() == pytest.approx(runner.HEARTBEAT_SECONDS + after)

    _run(main())


def test_the_heartbeat_fits_into_the_lease_of_the_php_app() -> None:
    """Both halves name their own numbers; two lost requests in a row still leave time for a third."""
    lost = runner.HEARTBEAT_ANSWER_SECONDS + runner.HEARTBEAT_RETRY_SECONDS
    answer = runner.HEARTBEAT_ANSWER_SECONDS
    shortest = min(_php_lease("LEASE_ANALYZE"), _php_lease("LEASE_APPLY"))
    assert runner.HEARTBEAT_SECONDS + 2 * lost + answer < shortest
    # A purge has the shortest lease: one lost request, and the next still leaves in time.
    assert runner.HEARTBEAT_SECONDS + lost < _php_lease("LEASE_PURGE") <= runner.HEARTBEAT_SECONDS + 2 * lost
    assert runner.HEARTBEAT_RETRY_SECONDS < runner.HEARTBEAT_SECONDS
    # Longer than the connection may take, or a slow one would never get through.
    assert nc._TIMEOUT.connect is not None
    assert nc._TIMEOUT.connect < runner.HEARTBEAT_ANSWER_SECONDS < nc.ANSWER_SECONDS


def test_the_answer_of_the_lease_is_the_one_the_client_reads() -> None:
    """The stand-in above speaks the language of the PHP app: 409 is refused, 200 is ok."""
    lease = Lease(frozenset())

    async def main() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(lease)) as client:
            first = await nc.progress_outcome(client, _claim(), Stage.INDEXING, None, None)
            await asyncio.sleep(_php_lease("LEASE_ANALYZE"))
            second = await nc.progress_outcome(client, _claim(), Stage.INDEXING, None, None)
        assert (first, second) == (nc.Outcome.OK, nc.Outcome.REFUSED)
        assert json.dumps(lease.asked) == json.dumps([0.0, float(_php_lease("LEASE_ANALYZE"))])

    _run(main())
