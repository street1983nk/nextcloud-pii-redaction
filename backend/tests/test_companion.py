"""The other direction of the counterpart state: is the PHP app there?

``nc.fetch_handshake`` is replaced by a script of answers; the HTTP side of it
is tested in test_handshake.py.
"""

import asyncio
import io
import json
import logging
import re
from collections.abc import Iterator

import pytest

from pii_redaction_backend import companion, logs, nc
from tests.conftest import REPO_ROOT

CANARY = "PIIKANARIE7Q4XZ9"


class Handshakes:
    """A scripted fetch_handshake; the last answer repeats."""

    def __init__(self, *answers: tuple[int | None, str | None]) -> None:
        self.answers = list(answers)
        self.calls = 0

    async def __call__(self, _client: object = None) -> tuple[int | None, str | None]:
        self.calls += 1
        if len(self.answers) > 1:
            return self.answers.pop(0)
        return self.answers[0]


@pytest.fixture(autouse=True)
def fresh_state() -> Iterator[None]:
    companion.reset()
    yield
    companion.reset()


def _script(monkeypatch: pytest.MonkeyPatch, *answers: tuple[int | None, str | None]) -> Handshakes:
    script = Handshakes(*answers)
    monkeypatch.setattr(nc, "fetch_handshake", script)
    return script


def test_nothing_asked_yet_is_unknown_and_no_work() -> None:
    assert companion.current().state == "unknown"
    assert companion.may_work() is False


async def test_a_200_with_the_same_version_is_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, (200, "0.1.0"))

    state = await companion.check_once()

    assert (state.state, state.version) == ("ok", "0.1.0")
    assert state.checked_at is not None
    assert companion.may_work() is True


@pytest.mark.parametrize("status", [403, 404])
async def test_a_404_or_403_is_missing_at_once(monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    _script(monkeypatch, (status, None))

    state = await companion.check_once()

    assert (state.state, state.version) == ("missing", None)
    assert companion.may_work() is False


async def test_a_412_before_the_enable_call_is_unknown_and_not_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, (412, None))

    seen = [(await companion.check_once()).state for _ in range(5)]

    assert seen == ["unknown"] * 5


async def test_a_network_failure_is_unknown_and_missing_after_three_in_a_row(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, (None, None))

    seen = [(await companion.check_once()).state for _ in range(4)]

    assert seen == ["unknown", "unknown", "missing", "missing"]


async def test_a_success_in_between_resets_the_failure_count(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, (None, None), (None, None), (200, "0.1.0"), (500, None), (None, None))

    seen = [(await companion.check_once()).state for _ in range(5)]

    assert seen == ["unknown", "unknown", "ok", "unknown", "unknown"]


@pytest.mark.parametrize("version", [None, "", "latest", CANARY, "1.2.3.4.5.6.7.8.9.0.1.2.3.4.5.6.7.8.9.0"])
async def test_a_200_without_a_valid_version_is_unknown(monkeypatch: pytest.MonkeyPatch, version: str | None) -> None:
    _script(monkeypatch, (200, version))

    state = await companion.check_once()

    assert (state.state, state.version) == ("unknown", None)


async def test_a_change_to_missing_is_logged_once_without_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    buffer = io.StringIO()
    monkeypatch.setattr("sys.stdout", buffer)
    logs.configure("info")
    _script(monkeypatch, (404, None))

    await companion.check_once()
    await companion.check_once()

    lines = [json.loads(text) for text in buffer.getvalue().strip().splitlines()]
    changes = [line for line in lines if line["msg"] == "companion state changed"]
    assert len(changes) == 1
    assert changes[0]["level"] == "warning"
    assert (changes[0]["companion"], changes[0]["reason"], changes[0]["http_status"]) == ("missing", "not_found", 404)


async def test_refresh_asks_again_while_unknown_and_not_while_fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    script = _script(monkeypatch, (412, None), (200, "0.1.0"))

    await companion.refresh_if_stale()
    await companion.refresh_if_stale()
    await companion.refresh_if_stale()

    assert script.calls == 2
    assert companion.current().state == "ok"


async def test_refresh_asks_again_while_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """The admin section calls this a fault: an answer from before the fault ended must not be shown."""
    script = _script(monkeypatch, (404, None), (200, "0.1.0"))
    await companion.check_once()
    assert companion.current().state == "missing"

    assert (await companion.refresh_if_stale()).state == "ok"

    assert script.calls == 2


@pytest.mark.parametrize(
    "answers",
    [
        # Before AppAPI has enabled the container, as many rounds as it takes.
        [(412, None)] * 12,
        # Nextcloud comes up later than the container: less than three in a row.
        [(None, None), (503, None), (412, None), (None, None), (None, None)],
    ],
)
async def test_a_normal_start_is_never_missing(
    monkeypatch: pytest.MonkeyPatch, answers: list[tuple[int | None, str | None]]
) -> None:
    _script(monkeypatch, *answers, (200, "0.1.0"))
    seen = [(await companion.check_once()).state for _ in range(len(answers) + 1)]
    assert seen == ["unknown"] * len(answers) + ["ok"]


async def test_the_periodic_check_survives_a_failing_round(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    rounds = 0

    async def broken() -> companion.CompanionState:
        nonlocal rounds
        rounds += 1
        if rounds >= 2:
            raise asyncio.CancelledError
        raise RuntimeError(CANARY)

    monkeypatch.setattr(companion, "check_once", broken)

    with caplog.at_level(logging.ERROR), pytest.raises(asyncio.CancelledError):
        await companion.run_periodic(interval_s=0, retry_s=0)

    assert rounds == 2
    record = next(record for record in caplog.records if record.getMessage() == "companion check failed")
    assert getattr(record, "exc_type", None) == "RuntimeError"
    assert record.exc_info is None


# -- a 412 that does not end ---------------------------------------------------------


class Clock:
    """The clock of the module, moved by the test."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = 1000.0
        monkeypatch.setattr(companion, "_clock", lambda: self.now)


async def test_a_412_that_does_not_end_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """A proxy that strips the headers of AppAPI, or a wrong secret: nothing is ever claimed, so say so."""
    clock = Clock(monkeypatch)
    _script(monkeypatch, (412, None))

    await companion.check_once()
    clock.now += companion.REFUSED_UNTIL_MISSING_SECONDS - 1
    assert (await companion.check_once()).state == "unknown"
    clock.now += 1
    assert (await companion.check_once()).state == "missing"
    assert companion.may_work() is False


@pytest.mark.parametrize("between", [(200, "0.1.0"), (404, None), (500, None), (None, None)])
async def test_any_other_answer_starts_the_412_anew(
    monkeypatch: pytest.MonkeyPatch, between: tuple[int | None, str | None]
) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, (412, None), between, (412, None), (412, None))
    await companion.check_once()
    clock.now += companion.REFUSED_UNTIL_MISSING_SECONDS
    await companion.check_once()

    assert (await companion.check_once()).state == "unknown"
    clock.now += companion.REFUSED_UNTIL_MISSING_SECONDS - 1
    assert (await companion.check_once()).state == "unknown"


async def test_the_enable_call_starts_the_412_anew(monkeypatch: pytest.MonkeyPatch) -> None:
    """Disabled for hours, then enabled: the old refusals say nothing about the time after."""
    clock = Clock(monkeypatch)
    _script(monkeypatch, (412, None))
    await companion.check_once()
    clock.now += 3 * 3600
    assert (await companion.check_once()).state == "missing"

    companion.enable_changed()

    assert companion.current().state == "unknown"
    assert (await companion.check_once()).state == "unknown"


async def test_the_enable_call_leaves_every_other_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, (404, None))
    await companion.check_once()
    companion.enable_changed()
    assert companion.current().state == "missing"


async def test_a_long_412_ends_with_the_first_good_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, (412, None), (412, None), (200, "0.1.0"))
    await companion.check_once()
    clock.now += companion.REFUSED_UNTIL_MISSING_SECONDS
    assert (await companion.check_once()).state == "missing"
    assert (await companion.refresh_if_stale()).state == "ok"


# -- a handshake that hangs ----------------------------------------------------------


class Hanging:
    """A fetch_handshake that answers only when the test lets it."""

    def __init__(self) -> None:
        self.calls = 0
        self.open = 0
        self.most = 0
        self.release = asyncio.Event()

    async def __call__(self, _client: object = None) -> tuple[int | None, str | None]:
        self.calls += 1
        self.open += 1
        self.most = max(self.most, self.open)
        try:
            await self.release.wait()
        finally:
            self.open -= 1
        return 404, None


async def test_status_does_not_wait_for_a_handshake_that_hangs(monkeypatch: pytest.MonkeyPatch) -> None:
    hanging = Hanging()
    monkeypatch.setattr(nc, "fetch_handshake", hanging)
    monkeypatch.setattr(companion, "STATUS_WAIT_SECONDS", 0.05)

    states = [(await asyncio.wait_for(companion.refresh_if_stale(), 1)).state for _ in range(3)]

    # The last known state, and the one question is still open.
    assert states == ["unknown"] * 3
    assert (hanging.calls, hanging.open) == (1, 1)

    # It ends in the background, and its answer counts.
    hanging.release.set()
    assert (await companion.check_once()).state == "missing"
    assert (hanging.calls, hanging.most) == (1, 1)


async def test_every_asker_shares_the_one_handshake(monkeypatch: pytest.MonkeyPatch) -> None:
    """The periodic check, the runner and /status at once: never two questions."""
    hanging = Hanging()
    monkeypatch.setattr(nc, "fetch_handshake", hanging)
    askers = [asyncio.create_task(companion.check_once()) for _ in range(3)]
    askers.append(asyncio.create_task(companion.refresh_if_stale()))
    await asyncio.sleep(0)
    # One of them gives up; the question of the others goes on.
    askers[0].cancel()
    await asyncio.sleep(0)
    hanging.release.set()
    results = await asyncio.gather(*askers, return_exceptions=True)

    assert isinstance(results[0], asyncio.CancelledError)
    assert [getattr(result, "state", None) for result in results[1:]] == ["missing"] * 3
    assert (hanging.calls, hanging.most) == (1, 1)


async def test_the_shutdown_leaves_no_handshake_behind(monkeypatch: pytest.MonkeyPatch) -> None:
    hanging = Hanging()
    monkeypatch.setattr(nc, "fetch_handshake", hanging)
    monkeypatch.setattr(companion, "STATUS_WAIT_SECONDS", 0.01)
    await companion.refresh_if_stale()
    assert hanging.open == 1

    await companion.stop()

    assert hanging.open == 0


def test_status_answers_within_the_patience_of_the_php_app() -> None:
    service = (REPO_ROOT / "php" / "lib" / "Service" / "ExAppService.php").read_text(encoding="utf-8")
    patience = re.search(r"STATUS_TIMEOUT_SECONDS = ([0-9.]+);", service)
    assert patience is not None
    # Room for the way through AppAPI and HaRP.
    assert float(patience.group(1)) - companion.STATUS_WAIT_SECONDS >= 0.4


async def test_the_periodic_check_soon_asks_again_after_status_found_the_app_gone_silent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A state that /status turned to unknown must not wait for the five minute round."""
    script = _script(monkeypatch, (200, "0.1.0"), (None, None))
    fourth = asyncio.Event()

    async def counted(client: object = None) -> tuple[int | None, str | None]:
        if script.calls == 3:
            fourth.set()
        return await script(client)

    monkeypatch.setattr(nc, "fetch_handshake", counted)
    task = asyncio.create_task(companion.run_periodic(interval_s=60, retry_s=0))
    for _ in range(20):
        await asyncio.sleep(0)
    # The good answer is fresh: no second question before the round is over.
    assert (script.calls, companion.current().state) == (1, "ok")

    monkeypatch.setattr(companion, "STALE_SECONDS", -1.0)
    assert (await companion.refresh_if_stale()).state == "unknown"
    await asyncio.wait_for(fourth.wait(), 5)
    for _ in range(20):
        await asyncio.sleep(0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert (script.calls, companion.current().state) == (4, "missing")


async def test_the_periodic_check_goes_on_asking_after_a_long_412(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fault ends in the proxy, without a call to this container: the claims must not wait for the long round."""
    clock = Clock(monkeypatch)
    script = _script(monkeypatch, (412, None), (412, None), (200, "0.1.0"))
    await companion.check_once()
    clock.now += companion.REFUSED_UNTIL_MISSING_SECONDS
    assert (await companion.check_once()).state == "missing"

    task = asyncio.create_task(companion.run_periodic(interval_s=300, retry_s=0))
    for _ in range(20):
        await asyncio.sleep(0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert (script.calls, companion.current().state) == (3, "ok")
