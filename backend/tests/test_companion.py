"""The other direction of the counterpart state: is the PHP app there?

``nc.fetch_handshake`` is replaced by a script of answers; the HTTP side of it
is tested in test_handshake.py.
"""

import asyncio
import io
import json
import logging
import re
from collections.abc import Callable, Iterator

import pytest

from pii_redaction_backend import companion, logs, nc
from tests.conftest import REPO_ROOT
from tests.drip_server import dripping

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


# -- a doubt that does not end ---------------------------------------------------------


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
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS - 1
    assert (await companion.check_once()).state == "unknown"
    clock.now += 1
    assert (await companion.check_once()).state == "missing"
    assert companion.may_work() is False


Answer = tuple[int | None, str | None]
REFUSED: Answer = (412, None)
SILENCE: Answer = (None, None)


@pytest.mark.parametrize(
    "round_of_answers",
    [
        # A page for logging in behind NEXTCLOUD_URL that answers everything with 200.
        [(200, None)],
        [(200, "Anmelden")],
        # A lasting 412 with a gap now and then.
        [*[REFUSED] * 18, SILENCE],
        [REFUSED, REFUSED, (503, None)],
        [(200, None), REFUSED, SILENCE, SILENCE],
        # The PHP app goes, and then AppAPI refuses.
        [(404, None), REFUSED, REFUSED],
    ],
)
async def test_five_minutes_without_ok_are_missing_whatever_the_answers(
    monkeypatch: pytest.MonkeyPatch, round_of_answers: list[Answer]
) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, *round_of_answers * 200)
    start = clock.now
    states: list[tuple[float, str]] = []
    while clock.now - start < 4 * 3600:
        states.append((clock.now - start, (await companion.check_once()).state))
        clock.now += companion.RETRY_SECONDS

    first = [state for at, state in states if at < companion.DOUBT_UNTIL_MISSING_SECONDS]
    assert "unknown" in first
    assert {state for at, state in states if at >= companion.DOUBT_UNTIL_MISSING_SECONDS} == {"missing"}


async def test_the_reason_in_the_log_is_the_last_answer(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, (200, None))
    await companion.check_once()
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    with caplog.at_level(logging.WARNING):
        await companion.check_once()
    changes = [r for r in caplog.records if r.getMessage() == "companion state changed"]
    assert [(getattr(r, "companion", None), getattr(r, "reason", None)) for r in changes] == [("missing", "no_version")]


async def test_a_good_answer_starts_the_doubt_anew(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, REFUSED, (200, "0.1.0"), REFUSED, REFUSED)
    await companion.check_once()
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    assert (await companion.check_once()).state == "ok"

    assert (await companion.check_once()).state == "unknown"
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS - 1
    assert (await companion.check_once()).state == "unknown"


# httpx warns about a path in verify, pytest would turn that into the error of this test.
@pytest.mark.filterwarnings("ignore:.verify=:DeprecationWarning")
async def test_a_question_that_cannot_be_asked_counts_like_silence(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """NPA_NC_CERT names a CA file that is not there: the real client cannot even be made."""
    monkeypatch.setenv("NEXTCLOUD_URL", "https://127.0.0.1:9")
    monkeypatch.setenv("NPA_NC_CERT", "/nowhere/" + CANARY + ".pem")
    with caplog.at_level(logging.INFO):
        states = [await companion.check_once() for _ in range(4)]

    assert [state.state for state in states] == ["unknown", "unknown", "missing", "missing"]
    assert all(state.checked_at is not None for state in states)
    # Once, not with every question, and without the path.
    failed = [r for r in caplog.records if r.getMessage() == "companion check failed"]
    assert [getattr(r, "exc_type", None) for r in failed] == ["FileNotFoundError"]
    assert CANARY not in caplog.text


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


@pytest.mark.parametrize("answer", [(404, None), (200, None), SILENCE, REFUSED])
async def test_after_the_enable_call_the_answers_are_judged_anew(
    monkeypatch: pytest.MonkeyPatch, answer: Answer
) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, answer)
    for _ in range(3):
        await companion.check_once()
    clock.now += 3 * 3600
    assert (await companion.check_once()).state == "missing"

    companion.enable_changed()

    # Only a clear refusal of the PHP app is a fault at once, as at every start.
    assert (await companion.check_once()).state == ("missing" if answer == (404, None) else "unknown")


@pytest.mark.parametrize("status", [403, 404])
async def test_after_the_enable_call_the_next_question_is_no_longer_put_off(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    """A clear no waits REFUSED_RETRY_SECONDS, but the no from before the enable call says nothing any more (IN-01)."""
    clock = Clock(monkeypatch)
    _script(monkeypatch, (status, None))
    await companion.check_once()
    clock.now += companion.RETRY_SECONDS
    assert companion._due(companion.CHECK_INTERVAL_SECONDS) is False

    companion.enable_changed()

    assert companion._due(companion.CHECK_INTERVAL_SECONDS) is True


async def test_the_enable_call_leaves_a_good_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    _script(monkeypatch, (200, "0.1.0"))
    await companion.check_once()
    companion.enable_changed()
    assert companion.may_work() is True


async def test_a_long_412_ends_with_the_first_good_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    _script(monkeypatch, (412, None), (412, None), (200, "0.1.0"))
    await companion.check_once()
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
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


async def test_a_handshake_that_never_ends_gives_the_way_free(monkeypatch: pytest.MonkeyPatch) -> None:
    """It counts like an instance that cannot be reached, and the next question goes out."""
    hanging = Hanging()
    monkeypatch.setattr(nc, "fetch_handshake", hanging)
    monkeypatch.setattr(companion, "HANDSHAKE_SECONDS", 0.02)

    seen = [(await asyncio.wait_for(companion.check_once(), 5)).state for _ in range(3)]

    assert seen == ["unknown", "unknown", "missing"]
    assert (hanging.calls, hanging.open, hanging.most) == (3, 0, 1)


async def test_an_answer_that_drips_does_not_hold_the_questions_after_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real client against a real server: every read brings a byte, so no read ever takes too long."""
    good = json.dumps({"ocs": {"meta": {"status": "ok"}, "data": {"version": "0.1.0"}}}).encode()
    monkeypatch.setattr(companion, "HANDSHAKE_SECONDS", 1.0)
    monkeypatch.setattr(companion, "STATUS_WAIT_SECONDS", 0.1)
    with dripping(lambda number: (200, good) if number in {1, 4} else None if number < 4 else (404, b"")) as server:
        monkeypatch.setenv("NEXTCLOUD_URL", server.address)
        assert (await companion.check_once()).state == "ok"
        assert (await asyncio.wait_for(companion.check_once(), 20)).state == "unknown"
        # /status answers from what is known while the next one drips.
        assert (await asyncio.wait_for(companion.refresh_if_stale(), 5)).state == "unknown"
        assert (await asyncio.wait_for(companion.check_once(), 20)).state == "unknown"
        # The proxy is repaired: the next question gets through, and so does the bad news after it.
        assert (await companion.check_once()).state == "ok"
        assert (await companion.check_once()).state == "missing"
        assert server.requests == 5


async def test_a_handshake_may_take_longer_than_one_read() -> None:
    # Or a slow answer within the patience of nc.py would be cut off here.
    read, connect = nc._TIMEOUT.read, nc._TIMEOUT.connect
    assert read is not None
    assert connect is not None
    assert read + connect < companion.HANDSHAKE_SECONDS < companion.DOUBT_UNTIL_MISSING_SECONDS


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
    assert script.calls >= 4
    assert companion.current().state == "missing"


async def test_the_periodic_check_goes_on_asking_after_a_long_412(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fault ends in the proxy, without a call to this container: the claims must not wait for the long round."""
    clock = Clock(monkeypatch)
    script = _script(monkeypatch, (412, None), (412, None), (200, "0.1.0"))
    await companion.check_once()
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    assert (await companion.check_once()).state == "missing"

    task = asyncio.create_task(companion.run_periodic(interval_s=300, retry_s=0))
    for _ in range(20):
        await asyncio.sleep(0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert (script.calls, companion.current().state) == (3, "ok")


# -- how often the periodic check asks -------------------------------------------------


class Asked:
    """run_periodic on a clock of the test: when it asked, for as long as it is told."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, answer: Callable[[float], Answer]) -> None:
        self.clock = Clock(monkeypatch)
        self.start = self.clock.now
        self.at: list[float] = []

        async def fetch(_client: object = None) -> Answer:
            self.at.append(self.clock.now - self.start)
            return answer(self.at[-1])

        monkeypatch.setattr(nc, "fetch_handshake", fetch)

        async def sleep(seconds: float) -> None:
            self.clock.now += seconds
            if self.clock.now - self.start > self.until:
                raise asyncio.CancelledError

        monkeypatch.setattr(companion, "_sleep", sleep)
        self.until = 0.0

    async def run(self, seconds: float) -> list[float]:
        self.until = seconds
        with pytest.raises(asyncio.CancelledError):
            await companion.run_periodic()
        return self.at


async def test_after_an_outage_the_container_is_back_within_one_short_round(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nextcloud in maintenance for forty seconds: the queue must not stand for five minutes."""
    asked = Asked(monkeypatch, lambda at: SILENCE if at < 40 else (200, "0.1.0"))
    assert await asked.run(120) == [0, 15, 30, 45]
    assert companion.may_work() is True


@pytest.mark.parametrize(
    ("answer", "most"),
    [
        # Every five minutes while all is well.
        ((200, "0.1.0"), 13),
        # In doubt, and as long as nobody answers, every 15 seconds: less than the claims of a
        # container at work, which come every ten.
        (SILENCE, 241),
        (REFUSED, 241),
        ((200, None), 241),
        # A clear no. The PHP app logs each 403, so once a minute is enough.
        ((403, None), 61),
        ((404, None), 61),
    ],
)
async def test_the_load_of_the_periodic_check_is_bounded(
    monkeypatch: pytest.MonkeyPatch, answer: Answer, most: int
) -> None:
    assert len(await Asked(monkeypatch, lambda _at: answer).run(3600)) == most


# -- the queue: the handshake gets through, the questions for a task do not (T-04-164) ----


async def _ok(monkeypatch: pytest.MonkeyPatch) -> Clock:
    """The handshake is ok; returns the clock."""
    clock = Clock(monkeypatch)
    _script(monkeypatch, (200, "0.1.0"))
    await companion.check_once()
    return clock


def _reported() -> str:
    return companion.reported(companion.current())


async def test_a_queue_without_an_answer_for_five_minutes_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    companion.note_queue(answered=False)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS - 1
    companion.note_queue(answered=False)
    assert _reported() == "ok"

    clock.now += 1
    companion.note_queue(answered=False)
    assert _reported() == "missing"
    # The runner must go on asking, or it would never find back.
    assert companion.may_work() is True

    companion.note_queue(answered=True, task=True)
    assert _reported() == "ok"


async def test_empty_answers_between_lost_ones_do_not_hide_the_loss(monkeypatch: pytest.MonkeyPatch) -> None:
    """The answer with a task gets lost, the PHP app has handed it out, and the next question finds nothing."""
    clock = await _ok(monkeypatch)
    seen = []
    for _ in range(12):
        for answered in (False, False, False, True):
            companion.note_queue(answered=answered)
            clock.now += 15.0
        seen.append(_reported())
    assert seen == ["ok"] * 5 + ["missing"] * 7


async def test_a_queue_that_answers_every_other_time_is_no_fault(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    for number in range(400):
        companion.note_queue(answered=number % 2 == 1)
        clock.now += 10.0
        assert _reported() == "ok"


async def test_after_a_long_outage_a_few_empty_answers_are_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    for _ in range(500):
        companion.note_queue(answered=False)
        clock.now += 10.0
    seen = []
    for _ in range(companion.DOUBT_MAX_WEIGHT):
        assert _reported() == "missing"
        companion.note_queue(answered=True)
        seen.append(_reported())
    assert seen == ["missing"] * (companion.DOUBT_MAX_WEIGHT - 1) + ["ok"]
    assert companion.DOUBT_MAX_WEIGHT == 5


async def test_one_answer_of_the_queue_starts_the_time_anew(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    for _ in range(5):
        companion.note_queue(answered=False)
        clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS - 1
        companion.note_queue(answered=True)
        clock.now += 1
    assert _reported() == "ok"


async def test_time_without_a_question_is_no_silence(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    companion.note_queue(answered=True)
    clock.now += 10 * companion.DOUBT_UNTIL_MISSING_SECONDS  # one long task
    assert _reported() == "ok"
    companion.note_queue(answered=False)
    assert _reported() == "ok"


async def test_after_an_outage_the_queue_is_asked_before_it_counts_as_silent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Maintenance: the queue failed first, then the handshake; the end of it is no fault."""
    clock = await _ok(monkeypatch)
    companion.note_queue(answered=False)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    companion.note_queue(answered=False)
    _script(monkeypatch, (404, None), (200, "0.1.0"))
    await companion.check_once()
    assert _reported() == "missing"
    await companion.check_once()
    assert _reported() == "ok"

    # But a handshake that fails now and then does not hide a queue that stays silent.
    companion.note_queue(answered=False)
    assert _reported() == "missing"


async def test_the_enable_call_forgets_the_silence_of_the_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    companion.note_queue(answered=False)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    companion.note_queue(answered=False)
    companion.enable_changed()
    assert _reported() == "ok"
    companion.note_queue(answered=False)
    assert _reported() == "ok"


async def test_a_silent_queue_is_logged_once_and_its_end_too(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    buffer = io.StringIO()
    monkeypatch.setattr("sys.stdout", buffer)
    logs.configure("info")
    for _ in range(3):
        companion.note_queue(answered=False)
        clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    for _ in range(6):
        companion.note_queue(answered=True)

    lines = [json.loads(text) for text in buffer.getvalue().strip().splitlines()]
    assert [(line["level"], line["msg"]) for line in lines] == [
        ("warning", "queue does not answer"),
        ("info", "queue answers again"),
    ]


async def test_a_handshake_that_comes_and_goes_does_not_hide_a_silent_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every other handshake fails: the state is never missing by itself, and unknown is no reason for green."""
    clock = await _ok(monkeypatch)
    companion.note_queue(answered=False)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    companion.note_queue(answered=False)
    _script(monkeypatch, *[(500, None), (200, "0.1.0")] * 5)
    seen = []
    for _ in range(10):
        seen.append((await companion.check_once()).state)
        assert _reported() == "missing"
    assert seen == ["unknown", "ok"] * 5


async def test_reports_that_do_not_arrive_for_five_minutes_are_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    companion.note_report(answered=False)
    # The queue goes on handing out tasks, and that says nothing about the reports.
    companion.note_queue(answered=True)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS - 1
    companion.note_report(answered=False)
    assert _reported() == "ok"
    clock.now += 1
    companion.note_report(answered=False)
    companion.note_queue(answered=True)
    assert _reported() == "missing"
    assert companion.may_work() is True

    companion.note_report(answered=True)
    assert _reported() == "ok"


async def test_old_failures_of_reports_do_not_block_new_checks_for_ever(monkeypatch: pytest.MonkeyPatch) -> None:
    """While missing no new check starts, so maybe nothing is left that could be reported after the repair."""
    clock = await _ok(monkeypatch)
    companion.note_report(answered=False)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    companion.note_report(answered=False)
    clock.now += companion.REPORT_MEMORY_SECONDS - 1
    assert _reported() == "missing"
    clock.now += 1
    assert _reported() == "ok"
    # One later failure is a new beginning, not the end of the old five minutes.
    companion.note_report(answered=False)
    assert _reported() == "ok"


async def test_the_enable_call_forgets_the_reports_that_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    companion.note_report(answered=False)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    companion.note_report(answered=False)
    companion.enable_changed()
    assert _reported() == "ok"


async def test_reports_that_do_not_arrive_are_logged_once(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    buffer = io.StringIO()
    monkeypatch.setattr("sys.stdout", buffer)
    logs.configure("info")
    for _ in range(4):
        companion.note_report(answered=False)
        clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS
    companion.note_report(answered=True)
    companion.note_report(answered=True)
    lines = [json.loads(text) for text in buffer.getvalue().strip().splitlines()]
    assert [(line["level"], line["msg"]) for line in lines] == [
        ("warning", "reports to the queue do not arrive"),
        ("info", "reports to the queue arrive again"),
    ]


@pytest.mark.parametrize("lost", ["check", "purge", "progress"])
async def test_reports_of_one_kind_do_not_hide_the_loss_of_another(monkeypatch: pytest.MonkeyPatch, lost: str) -> None:
    clock = await _ok(monkeypatch)
    # Any report that closes a task makes up for lost stages, a stage for nothing but stages.
    other = "progress" if lost != "progress" else None
    for _ in range(6):
        companion.note_report(answered=False, kind=lost)
        for kind in {"check": ["purge", "progress"], "purge": ["check", "progress"]}.get(lost, []):
            companion.note_report(answered=True, kind=kind)
        clock.now += 60.0
    assert _reported() == "missing"
    if other is not None:
        companion.note_report(answered=True, kind=other)
        assert _reported() == "missing"
    companion.note_report(answered=True, kind=lost)
    assert _reported() == "ok"


# -- the source of a check: the way to it, or only one file (WR-02) --------------------------


async def test_sources_that_do_not_arrive_are_missing_from_the_second_file_on(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    seen = []
    for file_id in (42, 42, 42, 43, 43, 43):
        companion.note_report(answered=False, kind="fetch", about=file_id)
        seen.append(_reported())
        clock.now += 100.0
    assert seen == ["ok"] * 3 + ["missing"] * 3

    companion.note_report(answered=True, kind="fetch", about=44)
    assert _reported() == "ok"


async def test_one_file_that_never_arrives_is_no_fault(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    for _ in range(50):
        companion.note_report(answered=False, kind="fetch", about=42)
        clock.now += 125.0
        assert _reported() == "ok"


async def test_two_files_within_five_minutes_are_no_fault_yet(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    companion.note_report(answered=False, kind="fetch", about=42)
    clock.now += companion.DOUBT_UNTIL_MISSING_SECONDS - 1
    companion.note_report(answered=False, kind="fetch", about=43)
    assert _reported() == "ok"
    clock.now += 1
    companion.note_report(answered=False, kind="fetch", about=43)
    assert _reported() == "missing"


async def test_with_few_checks_a_day_lost_sources_are_seen_too(monkeypatch: pytest.MonkeyPatch) -> None:
    """Three tries of one job end within five minutes; only the next file, hours later, tells more."""
    clock = await _ok(monkeypatch)
    for _ in range(3):
        companion.note_report(answered=False, kind="fetch", about=42)
        clock.now += 125.0
    clock.now += 5 * 3600.0
    assert _reported() == "ok"
    companion.note_report(answered=False, kind="fetch", about=43)
    assert _reported() == "missing"
    # Like every other: no new check starts meanwhile, so it must end by itself.
    clock.now += companion.REPORT_MEMORY_SECONDS
    assert _reported() == "ok"


@pytest.mark.parametrize(("kind", "pair"), [("fetch", ("bob", "alice")), ("fetch", (43, 42)), ("check", (8, 7))])
async def test_an_old_loss_of_two_causes_does_not_judge_a_new_one_alone(
    monkeypatch: pytest.MonkeyPatch, kind: str, pair: tuple[int | str, int | str]
) -> None:
    """Nothing arrived since, as no new check could start: the next loss of one cause begins anew."""
    clock = await _ok(monkeypatch)
    companion.note_report(answered=False, kind=kind, about=pair[0])
    clock.now += 400.0
    companion.note_report(answered=False, kind=kind, about=pair[1])
    assert _reported() == "missing"
    clock.now += companion.REPORT_MEMORY_SECONDS
    assert _reported() == "ok"
    for _ in range(4):
        clock.now += 7 * 86_400.0
        companion.note_report(answered=False, kind=kind, about=pair[1])
        assert _reported() == "ok"
    # A second cause counts with it as before.
    companion.note_report(answered=False, kind=kind, about=pair[0])
    assert _reported() == "missing"


async def test_one_user_and_one_file_are_not_two_causes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The proxy answers 504 at first (counted by user) and 429 later (by file): still one user with one file."""
    clock = await _ok(monkeypatch)
    for about in ("alice", 42) * 5:
        companion.note_report(answered=False, kind="fetch", about=about)
        clock.now += 400.0
        assert _reported() == "ok"
    companion.note_report(answered=False, kind="fetch", about="bob")
    assert _reported() == "missing"
    # A source that arrives makes up for both.
    companion.note_report(answered=True, kind="fetch", about=44)
    assert _reported() == "ok"
    companion.note_report(answered=False, kind="fetch", about=43)
    assert _reported() == "ok"


@pytest.mark.parametrize("lost", ["check", "purge", "progress"])
async def test_a_source_that_arrives_makes_up_for_no_report(monkeypatch: pytest.MonkeyPatch, lost: str) -> None:
    clock = await _ok(monkeypatch)
    for _ in range(6):
        companion.note_report(answered=False, kind=lost)
        companion.note_report(answered=True, kind="fetch", about=42)
        clock.now += 60.0
    assert _reported() == "missing"


async def test_a_report_that_arrives_makes_up_for_no_source(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    for file_id in range(6):
        companion.note_report(answered=False, kind="fetch", about=file_id)
        for kind in ("check", "purge", "progress"):
            companion.note_report(answered=True, kind=kind)
        clock.now += 60.0
    assert _reported() == "missing"
    companion.enable_changed()
    assert _reported() == "ok"


async def test_a_closed_task_makes_up_for_its_lost_stages(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = await _ok(monkeypatch)
    for _ in range(11):
        companion.note_report(answered=False, kind="progress")
        clock.now += 30.0
    assert _reported() == "missing"
    companion.note_report(answered=True, kind="check")
    assert _reported() == "ok"
