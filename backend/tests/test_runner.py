"""The runner: admission, one task at a time, the three tasks and their reports.

The queue, the gateway and LibreOffice are doubled; PyMuPDF renders for real
(one test even through the real child process), and the pre-check runs its
real code on a PDF unless a test hands in the answer of a child. Every report
the runner sends lands in one list, so the tests read the exact order of
stages and acks.
"""

import ast
import asyncio
import contextlib
import functools
import hashlib
import io
import json
import logging
import os
import shutil
import sqlite3
import sys
import threading
import zipfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pymupdf
import pytest

from pii_redaction_backend import companion, logs, nc
from pii_redaction_backend.config import TESSDATA
from pii_redaction_backend.index.model import MAX_HINT_COUNT, MAX_HINTS, Hint, HintType
from pii_redaction_backend.intake import limits
from pii_redaction_backend.model import AckResult, Reason, Stage, Task
from pii_redaction_backend.runner import runner
from pii_redaction_backend.sandbox import probe
from pii_redaction_backend.store import repo
from pii_redaction_backend.workers import child, soffice
from tests.conftest import link_folder, undeletable
from tests.index_markers import CANARY, MARKERS, fingerprint

TOKEN = "0123456789abcdef0123456789abcdef"  # noqa: S105 - a test value in the shape of a claim token
ETAG = "6a1f3c0e9b2d4"
# Linux numbers of the two rlimit signals (x86_64 and arm64 alike).
SIGXCPU = 24
SIGXFSZ = 25


def _verdict(**change: object) -> dict[str, object]:
    """A pre-check answer as the child writes it; ok for a two page PDF unless changed."""
    return {"verdict": "ok", "format": "pdf", "pages": 2, "signed": False, "ownerProtected": False} | change


def _docx_verdict(**change: object) -> dict[str, object]:
    return _verdict(format="docx", pages=None) | change


def _cleaned(**change: object) -> dict[str, object]:
    """A sanitize answer as the child writes it."""
    return {"verdict": "ok", "macrosRemoved": False, "externalLinksRemoved": 0} | change


def _state(
    seccomp: str = probe.ACTIVE,
    landlock: str = probe.ACTIVE,
    jail: str = probe.JAIL_OK,
) -> probe.SandboxState:
    """The probe answer of a host with both layers, unless a test takes one away (L-02-02)."""
    return probe.SandboxState(
        seccomp=seccomp,
        landlock=landlock,
        landlock_abi=6 if landlock == probe.ACTIVE else 0,
        jail=jail,
    )


def _pdf_bytes(pages: int = 2) -> bytes:
    document = pymupdf.open()
    for number in range(1, pages + 1):
        page = document.new_page(width=595, height=842)
        page.insert_text((72, 100), f"Testseite {number}")
    data = document.tobytes()
    document.close()
    return data


def _docx_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    return buffer.getvalue()


def _write(path: Path, data: bytes) -> None:
    path.write_bytes(data)


def _is_file(path: Path) -> bool:
    return path.is_file()


def _is_dir(path: Path) -> bool:
    return path.is_dir()


def _with_index(fake: "Fake") -> None:
    """The least an apply of job 7 needs from the analysis before it: the index in the job folder."""
    (fake.work_dir(7) / "index").mkdir(parents=True)


def _names(folder: Path) -> set[str]:
    """Every name directly in folder; nothing when it does not exist."""
    return {path.name for path in folder.iterdir()} if folder.exists() else set()


def _converted(outdir: Path, src: Path) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    pdf = outdir / f"{src.stem}.pdf"
    pdf.write_bytes(_pdf_bytes(3))
    return pdf


def _claim(
    task: Task = Task.ANALYZE,
    job_id: int = 7,
    *,
    expected: Any = "pdf",
    confirmed: bool = False,
) -> nc.Claim:
    return nc.Claim(
        job_id=job_id,
        task=task,
        token=TOKEN,
        file_id=42,
        user_id="alice",
        etag=ETAG,
        lease_seconds=120,
        expected=expected if task is Task.ANALYZE else None,
        confirmed=confirmed,
    )


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


class Fake:
    """The outside world of the runner, recording every call in order."""

    def __init__(self, tmp_path: Path) -> None:
        self.root = tmp_path
        self.events: list[tuple[Any, ...]] = []
        self.claims: list[nc.Claim] = []
        self.claim_calls = 0
        # What the route for purge tasks alone hands out (plan 04-42).
        self.purge_claims: list[nc.Claim] = []
        self.purge_claim_calls = 0
        self.claim_gone: int | None = None
        self.rechecks = 0
        self.source = _pdf_bytes()
        self.fetch_status: int | None = 200
        self.fetch_stale = False
        self.progress_outcome = nc.Outcome.OK
        self.ack_outcomes: list[nc.Outcome] = []
        self.companion = True
        self.memory = True
        self.converted: list[str] = []
        self.converted_sources: list[Path] = []
        self.fetches = 0
        self.child_gate: asyncio.Event | None = None
        # The kind of child that waits at child_gate.
        self.gated_child = "render"
        # The answer to an ack waits at this gate (plan 04-42).
        self.ack_gate: asyncio.Event | None = None
        # The next progress request waits here and is then refused, while every
        # later one is answered at once: a heartbeat the PHP app handles late.
        self.late_refusal: asyncio.Event | None = None
        # What stood in the job folder each time an ack went out.
        self.at_ack: list[set[str]] = []
        # The error a child of this kind (render, precheck, sanitize, placeholder) raises.
        self.child_errors: dict[str, Exception] = {}
        self.convert_error: Exception | None = None
        # The answers of the children: None runs the real code, a dict is
        # written as JSON, a str as it is, and "missing" writes no file.
        self.verdict: object = None
        self.cleaned: object = None
        self.meta: dict[str, object] | None = None
        # The index child (plan 03-13): None runs the real workers/index.py on a
        # PDF and writes a plain ok answer with an index folder for DOCX and ODT
        # (the fake DOCX of these tests is no document the office reader takes);
        # otherwise as above. ocr_answers per page; a page without one answers
        # ok without hints. ocr_errors: the error the OCR child of that page raises.
        self.index_answer: object = None
        self.ocr_answers: dict[int, object] = {}
        self.ocr_errors: dict[int, Exception] = {}
        # (child, read paths) of every Python child, in order.
        self.reads: list[tuple[str, tuple[str, ...]]] = []
        self.jail_marks = 0
        # What probe.current() answers for this run: a healthy host, so every
        # test that says nothing about it measures a normal server (L-02-02).
        self.sandbox: probe.SandboxState | None = _state()
        # The queue route gives no usable answer (a 5xx, no connection, no JSON).
        self.claim_unanswered = False
        # What the runner told the companion state about the queue, in order.
        self.asked: list[tuple[bool, bool]] = []
        # The same for each attempt to close a task and for each stage.
        self.reported: list[tuple[bool, str]] = []
        # And for each source: whether an answer of the PHP app came, and for which file.
        self.fetched: list[tuple[bool, int | None]] = []
        self.sleeps: list[float] = []
        self.beats = asyncio.Event()

    def mark_jail_failed(self) -> None:
        self.jail_marks += 1

    def work_dir(self, job_id: int) -> Path:
        return self.root / "work" / str(job_id)

    def state_db(self) -> Path:
        return self.root / "state.db"

    async def claim(self, _client: object) -> nc.Claim | None:
        self.claim_calls += 1
        if self.claim_gone is not None:
            raise nc.CompanionGone(self.claim_gone)
        if self.claim_unanswered:
            raise nc.QueueSilent
        return self.claims.pop(0) if self.claims else None

    async def claim_purge(self, _client: object) -> nc.Claim | None:
        self.purge_claim_calls += 1
        return self.purge_claims.pop(0) if self.purge_claims else None

    async def recheck(self) -> None:
        # What companion.check_once would learn from the handshake: gone.
        self.rechecks += 1
        self.companion = False

    async def progress(
        self, _client: object, _job: nc.Claim, stage: Stage, done: int | None, total: int | None
    ) -> nc.Outcome:
        self.events.append(("progress", stage.value, done, total))
        if self.late_refusal is not None:
            held, self.late_refusal = self.late_refusal, None
            await held.wait()
            return nc.Outcome.REFUSED
        return self.progress_outcome

    async def ack(self, _client: object, job: nc.Claim, result: AckResult, **fields: Any) -> nc.Outcome:
        self.at_ack.append(_names(self.work_dir(job.job_id)))
        self.events.append(("ack", result.value, fields))
        if self.ack_gate is not None:
            await self.ack_gate.wait()
        return self.ack_outcomes.pop(0) if self.ack_outcomes else nc.Outcome.OK

    async def fetch(self, _client: object, _job: nc.Claim, target: Path, *, max_bytes: int) -> nc.FetchResult:
        assert max_bytes > 0
        self.fetches += 1
        if self.fetch_stale:
            return nc.FetchResult(ok=False, stale=True, sha256=None, size=0, etag=None, http_status=409)
        if self.fetch_status != 200:
            status = self.fetch_status
            lost = status is None
            return nc.FetchResult(ok=False, stale=False, sha256=None, size=0, etag=None, http_status=status, lost=lost)
        _write(target, self.source)
        digest = hashlib.sha256(self.source).hexdigest()
        return nc.FetchResult(ok=True, stale=False, sha256=digest, size=len(self.source), etag=ETAG, http_status=200)

    async def run_child(
        self,
        args: list[str],
        *,
        profile: str,
        cwd: Path,
        read: tuple[str, ...] = (),
        write: tuple[str, ...] = (),
        timeout_s: float | None = None,
    ) -> None:
        assert timeout_s is None or timeout_s > 0
        name = args[3].rsplit(".", 1)[-1]
        # Every Python child runs in the jail profile of its own kind; the
        # placeholder is a render of no source.
        assert profile == ("render" if name == "placeholder" else name)
        assert write == (str(cwd),)
        # The OCR child reads the language data besides the job folder (profile index_ocr).
        assert all(Path(path).is_relative_to(cwd) or (name, path) == ("index_ocr", TESSDATA) for path in read)
        self.events.append(("child", name, *args[4:]))
        self.reads.append((name, read))
        if self.child_gate is not None and name == self.gated_child:
            await self.child_gate.wait()
        if name in self.child_errors:
            raise self.child_errors[name]
        if name == "index_ocr" and int(args[5]) in self.ocr_errors:
            raise self.ocr_errors[int(args[5])]
        if name == "index":
            self._index(args[4:])
        elif name == "index_ocr":
            page = int(args[5])
            self._answer(
                Path(args[6]) / f"ocr-{page}.json", self.ocr_answers.get(page, _ocr_answer(page, hints=[], words=0))
            )
        elif name == "precheck":
            self._precheck(args[4:])
        elif name == "sanitize":
            self._sanitize(args[4:])
        elif name == "render" and self.meta is not None:
            _write_json(Path(args[5]) / "meta.json", self.meta)
        elif name == "render":
            from pii_redaction_backend.workers import render

            assert render.main(args[4:]) == 0
        else:
            from pii_redaction_backend.workers import placeholder

            assert placeholder.main(args[4:]) == 0
        assert _is_dir(cwd)

    def _answer(self, path: Path, answer: object) -> None:
        if answer == "missing":
            return
        if isinstance(answer, str):
            path.write_text(answer, encoding="utf-8")
        else:
            _write_json(path, answer)

    def _index(self, argv: list[str]) -> None:
        outdir = Path(argv[3])
        if self.index_answer is None and argv[1] == "pdf":
            from pii_redaction_backend.workers import index

            assert index.main(argv) == 0
            return
        (outdir / "index").mkdir()
        (outdir / "index" / "header.json").write_text("{}", encoding="utf-8")
        answer = _index_answer(hints=[], ocrPages=[]) if self.index_answer is None else self.index_answer
        self._answer(outdir / "hints.json", answer)

    def _precheck(self, argv: list[str]) -> None:
        if self.verdict is None:
            from pii_redaction_backend.workers import precheck

            assert precheck.main(argv) == 0
            return
        self._answer(Path(argv[2]), self.verdict)

    def _sanitize(self, argv: list[str]) -> None:
        if self.cleaned is None:
            from pii_redaction_backend.workers import sanitize

            assert sanitize.main(argv) == 0
            return
        if isinstance(self.cleaned, dict) and self.cleaned.get("verdict") == "ok":
            shutil.copyfile(argv[0], argv[2])
        self._answer(Path(argv[3]), self.cleaned)

    async def convert(self, src: Path, outdir: Path, job_id: str, *_args: Any) -> Path:
        self.converted.append(job_id)
        self.converted_sources.append(src)
        assert src.suffix in {".docx", ".odt"}
        assert _is_file(src)
        if self.convert_error is not None:
            raise self.convert_error
        return _converted(outdir, src)

    def note_report(self, answered: bool, kind: str, about: int | None = None) -> None:
        if kind == companion.FETCH:
            self.fetched.append((answered, about))
        else:
            self.reported.append((answered, kind))

    async def sleep(self, seconds: float) -> None:
        # The fake clock: a heartbeat pause lasts until a test lets beats through.
        self.sleeps.append(seconds)
        if seconds in (runner.HEARTBEAT_SECONDS, runner.HEARTBEAT_RETRY_SECONDS):
            await self.beats.wait()
        await asyncio.sleep(0)

    def runner(self, **overrides: Any) -> runner.Runner:
        seams: dict[str, Any] = {
            "client_factory": object,
            "claim": self.claim,
            "progress": self.progress,
            "ack": self.ack,
            "fetch_source": self.fetch,
            "may_work": lambda: self.companion,
            "recheck_companion": self.recheck,
            "note_queue": lambda answered, task: self.asked.append((answered, task)),
            "note_report": self.note_report,
            "admit": lambda _kind: self.memory,
            "run_child": self.run_child,
            "convert": self.convert,
            "mark_jail_failed": self.mark_jail_failed,
            "sandbox_state": lambda: self.sandbox,
            "sleep": self.sleep,
            "now": lambda: 1_800_000_000,
            "state_db": self.state_db,
            "work_dir": self.work_dir,
        }
        seams.update(overrides)
        return runner.Runner(**seams)

    def progress_events(self) -> list[tuple[Any, ...]]:
        return [event for event in self.events if event[0] == "progress"]

    def acks(self) -> list[tuple[Any, ...]]:
        return [event for event in self.events if event[0] == "ack"]

    def children(self) -> list[str]:
        return [event[1] for event in self.events if event[0] == "child"]

    def stages(self) -> list[str]:
        return [event[1] for event in self.progress_events()]


async def _until(condition: Any, seconds: float = 5.0) -> None:
    """Let the loop run until condition() holds; fail after a deadline."""
    for _ in range(int(seconds / 0.005)):
        if condition():
            return
        await asyncio.sleep(0.005)
    raise AssertionError("condition not reached")


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Fake:
    # The LibreOffice profiles of these tests: a purge deletes lo-<job> there.
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(soffice, "PROFILE_ROOT", str(tmp_path / "tmp"))
    return Fake(tmp_path)


# -- admission --------------------------------------------------------------------


@pytest.mark.parametrize("memory", [True, False])
async def test_without_the_companion_no_claim_is_asked(fake: Fake, memory: bool) -> None:
    fake.companion = False
    fake.memory = memory
    assert await fake.runner(claim_purge=fake.claim_purge).run_once() is False
    assert fake.claim_calls == 0
    assert fake.purge_claim_calls == 0


async def test_a_gone_queue_route_asks_the_handshake_at_once_and_claims_no_more(fake: Fake) -> None:
    # The PHP app was disabled: its queue route answers 404. The runner does
    # not wait for the five minute round of companion.py; it asks now, and the
    # next round claims nothing while the answer is missing.
    fake.claim_gone = 404
    worker = fake.runner()

    assert await worker.run_once() is False
    assert fake.rechecks == 1
    assert await worker.run_once() is False
    assert fake.claim_calls == 1
    assert fake.rechecks == 1
    assert fake.events == []


async def test_an_empty_queue_asks_no_handshake(fake: Fake) -> None:
    # Positive control of the rule above: an ordinary empty answer is no reason.
    assert await fake.runner().run_once() is False
    assert fake.claim_calls == 1
    assert fake.rechecks == 0


async def test_every_question_is_told_to_the_companion_state(fake: Fake) -> None:
    worker = fake.runner()
    fake.claims = [_claim()]
    await worker.run_once()  # a task
    await worker.run_once()  # an empty queue
    fake.claim_unanswered = True
    await worker.run_once()
    fake.claim_gone = 403
    await worker.run_once()
    fake.companion = False
    await worker.run_once()  # nothing asked, nothing told
    assert [answered for answered, _task in fake.asked] == [True, True, False, False]


async def test_the_companion_state_learns_whether_a_task_arrived(fake: Fake) -> None:
    fake.claims = [_claim(Task.PURGE)]
    worker = fake.runner()
    for _ in range(2):
        await worker.run_once()
    assert fake.asked == [(True, True), (True, False)]


async def test_every_attempt_to_close_a_task_is_told_to_the_companion_state(fake: Fake) -> None:
    lost = [nc.Outcome.UNREACHABLE] * 3
    fake.ack_outcomes = [nc.Outcome.UNREACHABLE, nc.Outcome.OK, nc.Outcome.REFUSED, nc.Outcome.REJECTED, *lost]
    fake.claims = [_claim(Task.PURGE)] * 4
    worker = fake.runner()
    for _ in range(4):
        await worker.run_once()
    # A conflict is a decision about the task, any other refusal means the report was not understood.
    assert fake.reported == [(answered, "purge") for answered in (False, True, True, False, False, False, False)]


@pytest.mark.parametrize("outcome", list(nc.Outcome))
async def test_the_stage_reports_are_told_to_the_companion_state(fake: Fake, outcome: nc.Outcome) -> None:
    fake.progress_outcome = outcome
    fake.claims = [_claim()]
    await fake.runner().run_once()
    told = {answered for answered, kind in fake.reported if kind == "progress"}
    assert told == {outcome in (nc.Outcome.OK, nc.Outcome.REFUSED)}
    assert {kind for _answered, kind in fake.reported} <= {"progress", "check"}


@pytest.mark.parametrize("slept", [False, True], ids=["awake", "slept in the first purge"])
async def test_an_approved_job_behind_purges_comes_before_the_cleanup(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, slept: bool
) -> None:
    """Its folder is over the limit, and it is next in the queue: the cleanup waits for an empty round."""
    old = _old_job(fake, 8, LIMIT)
    clock, wall, seen = Clock(), [NOW], []

    async def ack(client: object, job: nc.Claim, result: AckResult, **fields: Any) -> nc.Outcome:
        if slept and not fake.acks():
            clock.now += 50 * 86400
            wall[0] += 50 * 86400
        return await fake.ack(client, job, result, **fields)

    def may_work() -> bool:
        seen.append(_is_dir(old))
        # The quiet hour is over in round 2, a second after an empty round.
        clock.now += {1: SILENCE - 1.0, 2: 1.0}.get(len(seen), 0.0)
        if len(seen) == 2:
            fake.claims = [_claim(Task.PURGE, 21), _claim(Task.PURGE, 22), _claim(Task.PURGE, 23)]
        return True

    worker = fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0], ack=ack)
    await _idle_rounds(fake, worker, monkeypatch, 6)
    # Rounds 2 to 4 are the purges, round 5 finds nothing more to do.
    assert seen == [True] * 5 + [False]


async def test_a_purge_that_comes_back_for_ever_does_not_put_the_cleanup_off(
    fake: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its report never arrives, so every round has the same task and none is empty."""
    old = _old_job(fake, 7, LIMIT)
    clock, seen = Clock(), []

    def may_work() -> bool:
        seen.append(_is_dir(old))
        clock.now += SILENCE / 4
        fake.claims = [_claim(Task.PURGE, 9)]
        return True

    fake.ack_outcomes = [nc.Outcome.UNREACHABLE] * 100
    await _idle_rounds(fake, fake.runner(may_work=may_work, clock=clock), monkeypatch, 6)
    assert seen == [True] * 4 + [False] * 2


async def test_a_question_that_fails_in_any_other_way_counts_as_silence(fake: Fake) -> None:
    async def broken(_client: object) -> nc.Claim | None:
        raise RuntimeError

    with pytest.raises(RuntimeError):
        await fake.runner(claim=broken).run_once()

    def no_client() -> object:
        raise FileNotFoundError

    with pytest.raises(FileNotFoundError):
        await fake.runner(client_factory=no_client).run_once()
    assert fake.asked == [(False, False)] * 2


async def test_silence_makes_a_new_client_and_an_answer_keeps_it(fake: Fake) -> None:
    """A client reads the CA file of NPA_NC_CERT once; after a change only a new one gets through."""

    class FakeClient:
        closed = False

        async def aclose(self) -> None:
            self.closed = True

    made: list[FakeClient] = []

    def factory() -> FakeClient:
        made.append(FakeClient())
        return made[-1]

    worker = fake.runner(client_factory=factory)
    await worker.run_once()
    await worker.run_once()
    assert [client.closed for client in made] == [False]

    fake.claim_unanswered = True
    await worker.run_once()
    assert [client.closed for client in made] == [True]
    fake.claim_unanswered = False
    await worker.run_once()
    await worker.run_once()
    assert [client.closed for client in made] == [True, False]


async def test_without_memory_only_purge_tasks_are_asked(fake: Fake) -> None:
    fake.memory = False
    fake.claims = [_claim()]
    assert await fake.runner(claim_purge=fake.claim_purge).run_once() is False
    assert fake.claim_calls == 0
    assert fake.purge_claim_calls == 1
    assert fake.events == []


async def test_without_memory_a_purge_task_is_done(fake: Fake) -> None:
    worker = fake.runner(claim_purge=fake.claim_purge)
    fake.claims = [_claim()]
    await worker.run_once()
    assert fake.work_dir(7).exists()
    fake.events.clear()

    fake.memory = False
    fake.purge_claims = [_claim(Task.PURGE)]
    assert await worker.run_once() is True

    assert fake.events == [("ack", "purged", {})]
    assert not fake.work_dir(7).exists()
    assert fake.claim_calls == 1


async def test_with_memory_the_purge_route_is_not_asked(fake: Fake) -> None:
    fake.claims = [_claim(Task.PURGE)]
    worker = fake.runner(claim_purge=fake.claim_purge)
    assert await worker.run_once() is True
    assert await worker.run_once() is False
    assert fake.claim_calls == 2
    assert fake.purge_claim_calls == 0


def _php_client(status: int, task: str) -> Any:
    """A client factory whose PHP app answers every request with this status and a task of this kind."""
    answer = {
        "jobId": 7,
        "task": task,
        "token": TOKEN,
        "fileId": 42,
        "userId": "alice",
        "etag": ETAG,
        "leaseSeconds": 120,
        "expected": "pdf",
    }

    def php(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json={"ocs": {"meta": {}, "data": answer}})

    return lambda: httpx.AsyncClient(transport=httpx.MockTransport(php), follow_redirects=False)


@pytest.mark.parametrize("status", [403, 404, 405, 500, 503])
async def test_a_silent_purge_route_is_counted_and_asks_no_handshake(fake: Fake, status: int) -> None:
    # The real question of nc.py: the round ends as before, the handshake is not asked.
    fake.memory = False
    worker = fake.runner(claim_purge=nc.claim_purge, client_factory=_php_client(status, "purge"))
    assert await worker.run_once() is False
    assert fake.rechecks == 0
    assert fake.companion is True
    assert fake.events == []
    assert fake.asked == [(False, False)]


@pytest.mark.parametrize("task", ["analyze", "apply"])
async def test_without_memory_another_task_is_never_started(fake: Fake, task: str) -> None:
    fake.memory = False
    worker = fake.runner(claim_purge=nc.claim_purge, client_factory=_php_client(200, task))
    assert await worker.run_once() is False
    assert fake.events == []
    assert not fake.work_dir(7).exists()

    # Positive control: the same answer with a purge task is taken.
    worker = fake.runner(claim_purge=nc.claim_purge, client_factory=_php_client(200, "purge"))
    assert await worker.run_once() is True
    assert fake.events == [("ack", "purged", {})]


async def test_the_start_deletes_leftover_profiles_before_the_first_claim(fake: Fake) -> None:
    # A SIGKILL of the container ends convert() before it deletes its profile.
    root = Path(soffice.PROFILE_ROOT)
    _leave_profile(5)
    (root / "other").mkdir()
    stop = asyncio.Event()
    seen: list[set[str]] = []

    async def claim(_client: object) -> None:
        seen.append(_names(root))
        stop.set()

    await asyncio.wait_for(fake.runner(claim=claim).run(stop), timeout=5)
    assert seen == [{"other"}]


def test_the_idle_pause_doubles_up_to_ten_seconds() -> None:
    delay = runner.IDLE_MIN_SECONDS
    seen = []
    for _ in range(6):
        delay = runner.next_delay(False, delay)
        seen.append(delay)
    assert seen == [2.0, 4.0, 8.0, 10.0, 10.0, 10.0]
    assert runner.next_delay(True, 10.0) == 1.0


async def test_the_loop_ends_when_stop_is_set(fake: Fake) -> None:
    stop = asyncio.Event()
    stop.set()
    await asyncio.wait_for(fake.runner().run(stop), timeout=2)


async def test_two_rounds_never_work_at_the_same_time(fake: Fake) -> None:
    fake.claims = [_claim(Task.PURGE, 1), _claim(Task.PURGE, 2)]
    gate = asyncio.Event()
    inside: list[int] = []
    overlap: list[bool] = []

    async def slow_ack(_client: object, job: nc.Claim, _result: AckResult, **_fields: Any) -> nc.Outcome:
        overlap.append(bool(inside))
        inside.append(job.job_id)
        await gate.wait()
        inside.remove(job.job_id)
        return nc.Outcome.OK

    worker = fake.runner(ack=slow_ack)
    first = asyncio.ensure_future(worker.run_once())
    second = asyncio.ensure_future(worker.run_once())
    for _ in range(200):
        await asyncio.sleep(0.01)
        if inside:
            break
    for _ in range(10):
        await asyncio.sleep(0.01)
    assert inside == [1], "the second round must wait for the first"
    gate.set()
    assert await first is True
    assert await second is True
    assert overlap == [False, False]


# -- analyze ------------------------------------------------------------------------


async def test_analyze_pdf_reports_its_stages_and_acks_review(fake: Fake) -> None:
    fake.claims = [_claim()]
    assert await fake.runner().run_once() is True

    assert fake.progress_events() == [
        ("progress", "fetching", None, None),
        ("progress", "checking", None, None),
        ("progress", "rendering", 0, None),
        ("progress", "rendering", 1, 2),
        ("progress", "indexing", None, None),
    ]
    assert fake.children() == ["precheck", "render", "index"]
    (ack,) = fake.acks()
    assert ack[1] == "review"
    assert ack[2]["pages_total"] == 2
    assert ack[2]["etag_seen"] == ETAG
    assert ack[2]["owner_protection_dropped"] is False
    assert "macros_removed" not in ack[2]
    width, height = ack[2]["image"]
    assert 985 <= width <= 1000
    assert height > width
    folder = fake.work_dir(7)
    # The render child gets the job folder as outdir and writes every page there.
    (render_call,) = [event for event in fake.events if event[:2] == ("child", "render")]
    assert render_call[3:] == (str(folder), str(runner.RENDER_DPI))
    assert sorted(path.name for path in folder.glob("page-*.png")) == ["page-1.png", "page-2.png"]
    for number in (1, 2):
        assert (folder / runner.page_file(number)).read_bytes().startswith(b"\x89PNG")
    assert not list(folder.glob("src*")), "the source is deleted after rendering"
    db = repo.connect(fake.state_db())
    row = repo.get_job(db, 7)
    db.close()
    assert row is not None
    assert row["stage"] == "done"
    assert row["src_sha256"] == hashlib.sha256(fake.source).hexdigest()


async def test_the_precheck_child_gets_the_source_the_expected_format_and_its_answer_file(fake: Fake) -> None:
    fake.claims = [_claim()]
    await fake.runner().run_once()

    (precheck,) = [event for event in fake.events if event[:2] == ("child", "precheck")]
    folder = fake.work_dir(7)
    assert precheck[2:] == (str(folder / "src"), "pdf", str(folder / "verdict.json"))


async def test_analyze_docx_cleans_then_converts_the_clean_copy(fake: Fake) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned(macrosRemoved=True, externalLinksRemoved=4)
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.stages() == ["fetching", "checking", "converting", "rendering", "rendering", "indexing"]
    assert fake.children() == ["precheck", "sanitize", "render", "index"]
    (sanitize,) = [event for event in fake.events if event[:2] == ("child", "sanitize")]
    folder = fake.work_dir(7)
    source, fmt, clean = sanitize[2:5]
    assert fmt == "docx"
    assert fake.converted == ["7"]
    # LibreOffice gets the cleaned copy, never the source (T-02-13).
    assert fake.converted_sources == [Path(clean)]
    assert Path(clean) != Path(source)
    assert Path(clean).parent == folder
    (ack,) = fake.acks()
    assert ack[1] == "review"
    assert ack[2]["pages_total"] == 3
    assert ack[2]["macros_removed"] is True
    assert ack[2]["external_links_removed"] == 4
    assert "owner_protection_dropped" not in ack[2]
    assert not list(folder.glob("src*")), "source and cleaned copy are deleted after rendering"


async def test_analyze_odt_runs_the_same_way(fake: Fake) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _verdict(format="odt", pages=None)
    fake.cleaned = _cleaned()
    fake.claims = [_claim(expected="odt")]
    await fake.runner().run_once()

    assert fake.children() == ["precheck", "sanitize", "render", "index"]
    assert fake.converted_sources[0].suffix == ".odt"
    assert fake.acks()[0][2]["macros_removed"] is False


@pytest.mark.parametrize(
    "verdict",
    [
        "unsafe_content",
        "encrypted_pdf",
        "encrypted_document",
        "wrong_type",
        "damaged",
        "too_large",
        "too_many_pages",
        "unsupported_format",
    ],
)
async def test_a_refusal_of_the_precheck_fails_with_its_word_and_renders_nothing(fake: Fake, verdict: str) -> None:
    fake.verdict = _verdict(verdict=verdict, format=None, pages=None)
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason(verdict)})]
    assert fake.children() == ["precheck"]
    assert fake.converted == []
    assert not list(fake.work_dir(7).glob("src*"))


async def test_a_real_precheck_refuses_bytes_that_are_no_pdf(fake: Fake) -> None:
    # The real pre-check code, not a written answer: a GIF claimed as PDF.
    fake.source = b"GIF89a not a document"
    fake.claims = [_claim()]
    await fake.runner().run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.UNSUPPORTED_FORMAT})]
    assert not list(fake.work_dir(7).glob("src*"))


async def test_a_claim_without_a_format_fails_as_unsupported_before_any_download(fake: Fake) -> None:
    fake.claims = [_claim(expected=None)]
    await fake.runner().run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.UNSUPPORTED_FORMAT})]
    assert fake.fetches == 0
    assert fake.children() == []


# -- L-02-02: fail closed for DOCX and ODT without a protection layer --------------
#
# Owner 2026-12-11 (AR-02-02, "Nachbessern: fail closed"), replaces D-02-11. The
# gate sits before the download, so the file never enters the container. Three
# negative cases and three positive controls: PDF on the same host, DOCX on a
# host with both layers, and a failed jail, which is a different word (L-02-09).


def test_layers_complete_counts_an_unknown_state_as_a_missing_layer() -> None:
    assert runner.layers_complete(_state()) is True
    assert runner.layers_complete(_state(jail=probe.JAIL_FAILED)) is True
    assert runner.layers_complete(_state(seccomp=probe.UNAVAILABLE)) is False
    assert runner.layers_complete(_state(landlock=probe.UNAVAILABLE)) is False
    assert runner.layers_complete(None) is False


@pytest.mark.parametrize(
    ("expected", "sandbox"),
    [
        ("docx", _state(seccomp=probe.UNAVAILABLE)),
        ("odt", _state(landlock=probe.UNAVAILABLE)),
        ("docx", _state(seccomp=probe.UNAVAILABLE, landlock=probe.UNAVAILABLE)),
        ("odt", None),
    ],
)
async def test_without_a_layer_a_docx_or_odt_fails_protection_missing_before_any_download(
    fake: Fake, expected: str, sandbox: probe.SandboxState | None
) -> None:
    fake.sandbox = sandbox
    fake.source = _docx_bytes()
    fake.claims = [_claim(expected=expected)]
    assert await fake.runner().run_once() is True

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_MISSING})]
    # The word the PHP app stores, spelled out: the closed list of Reason.php
    # carries it as "protection_missing" (test_php_schema checks both sides).
    assert fake.acks()[0][2]["reason"].value == "protection_missing"
    # The file was never asked for, so no child ever saw it.
    assert fake.fetches == 0
    assert fake.children() == []
    assert fake.converted == []
    assert fake.progress_events() == []
    assert not fake.work_dir(7).exists()


async def test_positive_control_a_pdf_still_reaches_review_without_a_layer(fake: Fake) -> None:
    # The same host, the same gate: PDF runs on because its way never starts
    # LibreOffice (owner decision "pdf-offen" of 2026-12-11).
    fake.sandbox = _state(seccomp=probe.UNAVAILABLE, landlock=probe.UNAVAILABLE)
    fake.claims = [_claim(expected="pdf")]
    assert await fake.runner().run_once() is True

    (ack,) = fake.acks()
    assert ack[1] == "review"
    assert ack[2]["pages_total"] == 2
    assert fake.fetches == 1
    assert fake.children() == ["precheck", "render", "index"]


async def test_positive_control_a_docx_runs_as_before_with_both_layers_active(fake: Fake) -> None:
    fake.sandbox = _state()
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.claims = [_claim(expected="docx")]
    assert await fake.runner().run_once() is True

    (ack,) = fake.acks()
    assert ack[1] == "review"
    assert fake.fetches == 1
    assert fake.children() == ["precheck", "sanitize", "render", "index"]
    assert fake.converted == ["7"]


async def test_a_failed_jail_alone_is_not_this_gate_and_a_docx_still_runs(fake: Fake) -> None:
    # jail failed means a layer was offered and could not load: that is exit 71
    # of the child with its own word (L-02-09), not protection_missing.
    fake.sandbox = _state(jail=probe.JAIL_FAILED)
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks()[0][1] == "review"
    assert fake.fetches == 1


@pytest.mark.parametrize(
    "answer",
    [
        _verdict(verdict="rocket"),
        _verdict(verdict="OK"),
        _verdict(verdict="signature_declined", format=None, pages=None),
        _verdict(verdict="render_failed", format=None, pages=None),
        _verdict(pages=0),
        _verdict(pages=-1),
        _verdict(pages=limits.MAX_PAGES + 1),
        _verdict(pages=True),
        _verdict(pages="2"),
        _verdict(pages=None),
        _verdict(signed="yes"),
        _verdict(signed=1),
        _verdict(ownerProtected=None),
        _verdict(format="docx"),
        _verdict(format="exe"),
        _verdict(format=None),
        _docx_verdict(pages=2),
        _docx_verdict(signed=True),
        _verdict(extra="x"),
        {key: value for key, value in _verdict().items() if key != "signed"},
        _verdict(verdict="damaged", format="pdf", pages=None),
        _verdict(verdict="damaged", format=None, pages=None, signed=True),
        ["ok"],
        "not json",
        "",
        "missing",
    ],
)
async def test_an_answer_outside_the_closed_list_is_damaged(fake: Fake, answer: object) -> None:
    fake.verdict = answer
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.DAMAGED})]
    assert fake.children() == ["precheck"]


async def test_a_signed_pdf_without_confirmation_asks_first(fake: Fake) -> None:
    fake.verdict = _verdict(signed=True)
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "confirm", {})]
    assert fake.children() == ["precheck"]
    assert fake.converted == []
    assert fake.stages() == ["fetching", "checking"]
    assert not list(fake.work_dir(7).glob("src*"))


async def test_a_signed_pdf_after_confirmation_takes_the_normal_way(fake: Fake) -> None:
    fake.verdict = _verdict(signed=True)
    fake.claims = [_claim(confirmed=True)]
    await fake.runner().run_once()

    assert fake.children() == ["precheck", "render", "index"]
    assert fake.acks()[0][1] == "review"


async def test_an_owner_protected_pdf_is_reported_with_the_review(fake: Fake) -> None:
    fake.verdict = _verdict(ownerProtected=True)
    fake.claims = [_claim()]
    await fake.runner().run_once()

    (ack,) = fake.acks()
    assert ack[1] == "review"
    assert ack[2]["owner_protection_dropped"] is True


@pytest.mark.parametrize(
    "answer",
    [
        _cleaned(verdict="rocket"),
        _cleaned(macrosRemoved="yes"),
        _cleaned(externalLinksRemoved=-1),
        _cleaned(externalLinksRemoved=10_001),
        _cleaned(externalLinksRemoved=True),
        _cleaned(extra=1),
        "not json",
        "missing",
    ],
)
async def test_a_sanitize_answer_outside_the_closed_list_is_damaged(fake: Fake, answer: object) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = answer
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.DAMAGED})]
    assert fake.converted == []


async def test_a_sanitize_ok_without_the_clean_copy_is_damaged(fake: Fake) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = "missing"
    fake.claims = [_claim(expected="docx")]

    async def answer_only(args: list[str], **kwargs: Any) -> None:
        if args[3].endswith(".sanitize"):
            _write_json(Path(args[7]), _cleaned())
            return
        await fake.run_child(args, **kwargs)

    await fake.runner(run_child=answer_only).run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.DAMAGED})]
    assert fake.converted == []


async def test_a_refusal_of_the_cleaner_fails_with_its_word(fake: Fake) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned(verdict="unsafe_content")
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.UNSAFE_CONTENT})]
    assert fake.converted == []


@pytest.mark.parametrize("expected", ["pdf", "docx"])
async def test_more_than_the_page_cap_after_rendering_is_too_many_pages(fake: Fake, expected: str) -> None:
    if expected == "docx":
        fake.source = _docx_bytes()
        fake.verdict = _docx_verdict()
        fake.cleaned = _cleaned()
    else:
        fake.verdict = _verdict(pages=limits.MAX_PAGES)
    fake.meta = {"pages": limits.MAX_PAGES + 1, "width": 992, "height": 1403, "reduced": []}
    fake.claims = [_claim(expected=expected)]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.TOO_MANY_PAGES})]


@pytest.mark.parametrize("expected", ["pdf", "docx"])
async def test_exactly_the_page_cap_goes_to_review(fake: Fake, expected: str) -> None:
    if expected == "docx":
        fake.source = _docx_bytes()
        fake.verdict = _docx_verdict()
        fake.cleaned = _cleaned()
    else:
        fake.verdict = _verdict(pages=limits.MAX_PAGES)
    fake.meta = {"pages": limits.MAX_PAGES, "width": 992, "height": 1403, "reduced": []}
    fake.claims = [_claim(expected=expected)]
    await fake.runner().run_once()

    (ack,) = fake.acks()
    assert ack[1] == "review"
    assert ack[2]["pages_total"] == limits.MAX_PAGES


@pytest.mark.parametrize("kind", ["precheck", "sanitize"])
@pytest.mark.parametrize(
    "error",
    [child.ChildTimeout(), child.ChildFailed(-SIGXFSZ), child.ChildFailed(-SIGXCPU)],
    ids=["timeout", "sigxfsz", "sigxcpu"],
)
async def test_a_limit_hit_in_precheck_or_sanitize_is_too_large(fake: Fake, kind: str, error: Exception) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.child_errors = {kind: error}
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.TOO_LARGE})]
    assert fake.jail_marks == 0


@pytest.mark.parametrize("kind", ["precheck", "sanitize"])
async def test_another_crash_in_precheck_or_sanitize_is_damaged(fake: Fake, kind: str) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.child_errors = {kind: child.ChildFailed(-11)}
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.DAMAGED})]
    assert fake.jail_marks == 0


# L-02-09 (plan 02-31): exit 71 means an offered jail layer could not be loaded.
# In every way that can see it, the job ends failed/protection_broken and the
# jail is marked failed exactly once; the file itself is not judged.
@pytest.mark.parametrize("kind", ["precheck", "sanitize"])
async def test_exit_71_of_a_check_child_is_protection_broken_and_marks_the_jail_once(fake: Fake, kind: str) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.child_errors = {kind: child.ChildFailed(71)}
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.acks()[0][2]["reason"].value == "protection_broken"
    assert fake.jail_marks == 1


async def test_exit_71_of_soffice_is_protection_broken_and_marks_the_jail_once(fake: Fake) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.convert_error = child.ChildFailed(71)
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.jail_marks == 1


@pytest.mark.parametrize("expected", ["pdf", "docx"])
async def test_exit_71_of_the_render_step_is_protection_broken_and_marks_the_jail_once(
    fake: Fake, expected: str
) -> None:
    # The render step of the analysis has its own except block (not _child_failure_reason).
    if expected == "docx":
        fake.source = _docx_bytes()
        fake.verdict = _docx_verdict()
        fake.cleaned = _cleaned()
    fake.child_errors = {"render": child.ChildFailed(71)}
    fake.claims = [_claim(expected=expected)]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.jail_marks == 1


# Positive control: the same child failing in another way keeps its old word and
# marks nothing, so the new word is bound to exit 71 and not to the child.
@pytest.mark.parametrize(
    ("kind", "word"),
    [
        ("precheck", Reason.DAMAGED),
        ("sanitize", Reason.DAMAGED),
        ("render", Reason.RENDER_FAILED),
        ("placeholder", Reason.RENDER_FAILED),
    ],
)
async def test_another_failure_of_the_same_child_keeps_its_word(fake: Fake, kind: str, word: Reason) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.child_errors = {kind: child.ChildFailed(70)}
    if kind == "placeholder":
        _with_index(fake)
    fake.claims = [_claim(Task.APPLY)] if kind == "placeholder" else [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": word})]
    assert fake.jail_marks == 0


async def test_exit_71_of_soffice_at_its_cpu_limit_is_not_render_timeout(fake: Fake) -> None:
    # Positive control for the order in _child_failure_reason: the CPU seconds of
    # run 46177278034 at the limit would read render_timeout for a SIGKILL; the
    # layer failure has to win before the time mapping is asked.
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.convert_error = child.ChildFailed(71, cpu_s=125.2)
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.acks()[0][2]["reason"] is not Reason.RENDER_TIMEOUT
    assert fake.jail_marks == 1


# Quick 261128-st4: how a child ended, by a plain word. The exception is built in the
# test body, so a missing keyword fails the test and never the collection.
_EXITS = {
    "sigxcpu_signal": -SIGXCPU,
    "sigxcpu_exit": 128 + SIGXCPU,
    "sigkill_exit_at_limit": 137,
    "sigkill_signal_at_limit": -9,
    "sigkill_exit_low_cpu": 137,
    "sigkill_exit_no_cpu": 137,
    "abort_exit": 134,
    "abort_signal": -6,
    "exit1": 1,
    "exit2": 2,
    "sigxfsz": -SIGXFSZ,
    "exit71": 71,
}
# CPU seconds of run 46177278034 (125.2 at the 125 s limit of the soffice profile).
_CPU = {"sigkill_exit_at_limit": 125.2, "sigkill_signal_at_limit": 124.0, "sigkill_exit_low_cpu": 10.0}


def _ended(word: str) -> Exception:
    if word == "timeout":
        return child.ChildTimeout()
    if word in _CPU:
        return child.ChildFailed(_EXITS[word], cpu_s=_CPU[word])
    return child.ChildFailed(_EXITS[word])


async def _soffice_ends(fake: Fake, word: str) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.convert_error = _ended(word)
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()


@pytest.mark.parametrize("word", ["timeout", "sigxfsz", "sigxcpu_signal", "exit2", "sigkill_exit_at_limit"])
async def test_failures_of_render_stay_render_failed(fake: Fake, word: str) -> None:
    fake.child_errors = {"render": _ended(word)}
    fake.claims = [_claim()]
    await fake.runner().run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.RENDER_FAILED})]
    assert fake.jail_marks == 0


@pytest.mark.parametrize(
    "word", ["timeout", "sigxcpu_signal", "sigxcpu_exit", "sigkill_exit_at_limit", "sigkill_signal_at_limit"]
)
async def test_soffice_stopped_by_its_wall_clock_or_cpu_limit_is_render_timeout(fake: Fake, word: str) -> None:
    await _soffice_ends(fake, word)
    assert fake.acks() == [("ack", "failed", {"reason": Reason["RENDER_TIMEOUT"]})]
    assert fake.jail_marks == 0


@pytest.mark.parametrize(
    "word",
    ["sigkill_exit_low_cpu", "sigkill_exit_no_cpu", "abort_exit", "abort_signal", "exit1", "sigxfsz"],
)
async def test_every_other_soffice_failure_stays_render_failed(fake: Fake, word: str) -> None:
    await _soffice_ends(fake, word)
    assert fake.acks() == [("ack", "failed", {"reason": Reason.RENDER_FAILED})]
    assert fake.jail_marks == 0


async def test_a_soffice_failure_logs_its_cpu_seconds_and_word(fake: Fake, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        await _soffice_ends(fake, "sigkill_exit_at_limit")
    (record,) = [record for record in caplog.records if record.getMessage() == "render step failed"]
    assert record.__dict__["cpu_s"] == 125.2
    assert record.__dict__["exit_code"] == 137
    assert record.__dict__["reason"] == "render_timeout"


async def test_exit_71_of_the_placeholder_is_protection_broken_and_marks_the_jail_once(fake: Fake) -> None:
    _with_index(fake)
    fake.child_errors = {"placeholder": child.ChildFailed(71)}
    fake.claims = [_claim(Task.APPLY)]
    await fake.runner().run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.jail_marks == 1


def test_the_child_failure_words() -> None:
    reason = runner._child_failure_reason
    assert reason("precheck", child.ChildTimeout()) is Reason.TOO_LARGE
    assert reason("sanitize", child.ChildFailed(-SIGXFSZ)) is Reason.TOO_LARGE
    assert reason("precheck", child.ChildFailed(-SIGXCPU)) is Reason.TOO_LARGE
    for kind in ("precheck", "sanitize", "render", "soffice"):
        assert reason(kind, child.ChildFailed(71)) is Reason.PROTECTION_BROKEN, kind
    assert reason("soffice", child.ChildFailed(71, cpu_s=125.2)) is Reason.PROTECTION_BROKEN
    assert reason("sanitize", child.ChildFailed(1)) is Reason.DAMAGED
    assert reason("render", child.ChildTimeout()) is Reason.RENDER_FAILED
    assert reason("soffice", child.ChildFailed(-SIGXFSZ)) is Reason.RENDER_FAILED
    timeout = Reason["RENDER_TIMEOUT"]
    for word in ("timeout", "sigxcpu_signal", "sigxcpu_exit", "sigkill_exit_at_limit", "sigkill_signal_at_limit"):
        assert reason("soffice", _ended(word)) is timeout, word
    for word in ("sigkill_exit_low_cpu", "sigkill_exit_no_cpu", "abort_exit", "abort_signal", "exit1"):
        assert reason("soffice", _ended(word)) is Reason.RENDER_FAILED, word
    assert reason("soffice", _ended("exit71")) is Reason.PROTECTION_BROKEN
    # Only soffice knows render_timeout; render keeps render_failed, the checks keep their words.
    assert reason("render", _ended("sigxcpu_signal")) is Reason.RENDER_FAILED
    assert reason("render", _ended("sigkill_exit_at_limit")) is Reason.RENDER_FAILED
    assert reason("precheck", _ended("sigkill_exit_at_limit")) is Reason.DAMAGED
    assert reason("sanitize", _ended("timeout")) is Reason.TOO_LARGE


async def test_a_stale_source_sends_no_ack_and_clears_the_folder(fake: Fake) -> None:
    fake.fetch_stale = True
    fake.claims = [_claim()]
    await fake.runner().run_once()
    assert fake.acks() == []
    assert not fake.work_dir(7).exists()


async def test_a_refused_download_fails_as_not_readable(fake: Fake) -> None:
    fake.fetch_status = 404
    fake.claims = [_claim()]
    await fake.runner().run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.NOT_READABLE})]


async def test_an_unreachable_gateway_sends_no_ack(fake: Fake) -> None:
    fake.fetch_status = None
    fake.claims = [_claim()]
    await fake.runner().run_once()
    assert fake.acks() == []


async def test_a_child_timeout_fails_as_render_failed(fake: Fake) -> None:
    fake.child_errors = {"render": child.ChildTimeout()}
    fake.claims = [_claim()]
    await fake.runner().run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.RENDER_FAILED})]
    assert runner.last_child() is not None


async def test_a_failed_child_logs_exit_code_signal_and_its_cleaned_tail(
    fake: Fake, caplog: pytest.LogCaptureFixture
) -> None:
    fake.child_errors = {"render": child.ChildFailed(77, "Fatal exception <path>")}
    fake.claims = [_claim()]
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        await fake.runner().run_once()
    (record,) = [record for record in caplog.records if record.getMessage() == "render step failed"]
    assert record.__dict__["exit_code"] == 77
    assert record.__dict__["signal"] is None
    assert record.__dict__["stderr_tail"] == "Fatal exception <path>"
    assert fake.acks() == [("ack", "failed", {"reason": Reason.RENDER_FAILED})]


async def test_a_failed_check_logs_kind_exit_code_and_signal_only(fake: Fake, caplog: pytest.LogCaptureFixture) -> None:
    fake.child_errors = {"precheck": child.ChildFailed(-SIGXFSZ)}
    fake.claims = [_claim()]
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        await fake.runner().run_once()
    (record,) = [record for record in caplog.records if record.getMessage() == "check step failed"]
    assert record.__dict__["child"] == "precheck"
    assert record.__dict__["signal"] == SIGXFSZ
    assert record.__dict__["reason"] == "too_large"


async def test_a_missing_soffice_template_fails_closed_and_logs_only_its_reason(
    fake: Fake, caplog: pytest.LogCaptureFixture
) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.convert_error = soffice.ProfileTemplateMissing("missing")
    fake.claims = [_claim(expected="docx")]
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        await fake.runner().run_once()
    (record,) = [record for record in caplog.records if record.getMessage() == "render step failed"]
    assert record.__dict__["exc_type"] == "ProfileTemplateMissing"
    assert record.__dict__["reason"] == "missing"
    assert soffice.PROFILE_TEMPLATE not in str(record.__dict__)
    assert fake.acks() == [("ack", "failed", {"reason": Reason.RENDER_FAILED})]


async def test_negative_other_failures_log_no_template_reason(fake: Fake, caplog: pytest.LogCaptureFixture) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.convert_error = soffice.ConversionFailed()
    fake.claims = [_claim(expected="docx")]
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        await fake.runner().run_once()
    (record,) = [record for record in caplog.records if record.getMessage() == "render step failed"]
    assert record.__dict__["exc_type"] == "ConversionFailed"
    assert record.__dict__["reason"] is None


# -- no parser in the server process (T-02-49) -----------------------------------------

# What parses a user file: these run only in a jailed child.
_PARSERS = frozenset(
    {"zipfile", "pymupdf", "fitz", "pikepdf", "lxml", "pypdf", "pdfminer", "docx", "odf", "pypdfium2", "pypdfium2_raw"}
)
_CHILD_MODULES = frozenset(
    {
        "pii_redaction_backend.intake.magic",
        "pii_redaction_backend.intake.pdfcheck",
        "pii_redaction_backend.intake.zipcheck",
        "pii_redaction_backend.intake.xmlcheck",
        "pii_redaction_backend.intake.sanitize",
        "pii_redaction_backend.workers.precheck",
        "pii_redaction_backend.workers.sanitize",
        "pii_redaction_backend.workers.render",
        "pii_redaction_backend.workers.index",
        "pii_redaction_backend.index.pdf",
        "pii_redaction_backend.index.pdf_meta",
        "pii_redaction_backend.index.office",
        "pii_redaction_backend.index.office_display",
    }
)


def _imports(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_the_runner_imports_no_parser() -> None:
    imported = _imports(Path(runner.__file__))
    assert not {name for name in imported if name.split(".")[0] in _PARSERS}
    assert not imported & _CHILD_MODULES
    # Positive control: the scanner sees the imports that are there.
    assert "pii_redaction_backend.workers.child" in imported
    assert "pii_redaction_backend.intake.limits" in imported


def test_sniff_is_gone() -> None:
    package = Path(runner.__file__).resolve().parents[1]
    assert not (package / "workers" / "sniff.py").exists()
    assert not hasattr(runner, "_typed_source")


async def test_the_heartbeat_repeats_the_stage_while_a_child_runs(fake: Fake) -> None:
    fake.child_gate = asyncio.Event()
    fake.claims = [_claim()]
    round_ = asyncio.ensure_future(fake.runner().run_once())
    await _until(lambda: "render" in fake.children())
    fake.beats.set()
    await _until(lambda: len(fake.progress_events()) >= 5)
    fake.child_gate.set()
    await round_

    beats = [event for event in fake.progress_events() if event == ("progress", "rendering", 0, None)]
    assert len(beats) >= 3, "the stage of the running child is repeated"
    assert runner.HEARTBEAT_SECONDS in fake.sleeps
    assert fake.acks()[0][1] == "review"


async def test_a_refused_heartbeat_stops_the_task_without_ack(fake: Fake) -> None:
    fake.child_gate = asyncio.Event()  # never set: only the abort ends the child
    fake.claims = [_claim()]
    worker = fake.runner()
    round_ = asyncio.ensure_future(worker.run_once())
    await _until(lambda: "render" in fake.children())
    fake.progress_outcome = nc.Outcome.REFUSED
    fake.beats.set()
    assert await asyncio.wait_for(round_, timeout=2) is True
    assert fake.acks() == []
    assert not fake.work_dir(7).exists()


async def test_an_unreachable_ack_is_repeated(fake: Fake) -> None:
    fake.ack_outcomes = [nc.Outcome.UNREACHABLE, nc.Outcome.OK]
    fake.claims = [_claim(Task.PURGE)]
    await fake.runner().run_once()
    assert len(fake.acks()) == 2
    assert runner.ACK_RETRY_SECONDS in fake.sleeps


async def test_a_refused_ack_is_not_repeated(fake: Fake) -> None:
    fake.ack_outcomes = [nc.Outcome.REFUSED]
    fake.claims = [_claim(Task.PURGE)]
    await fake.runner().run_once()
    assert len(fake.acks()) == 1


# -- who may delete the work of a job (plan 04-42, CR-01) ------------------------------

# What the review and the next apply need: the index and the page images of a two page PDF.
REVIEW_STATE = {"index", "hints.json", "meta.json", "page-1.png", "page-2.png"}


def _row(fake: Fake) -> dict[str, Any] | None:
    db = repo.connect(fake.state_db())
    try:
        row = repo.get_job(db, 7)
        return None if row is None else dict(row)
    finally:
        db.close()


async def _reviewed(fake: Fake) -> runner.Runner:
    """A worker whose job 7 went through a real analysis; the records of that round are cleared."""
    worker = fake.runner()
    fake.claims = [_claim()]
    await worker.run_once()
    assert fake.acks()[0][1] == "review"
    assert _names(fake.work_dir(7)) >= REVIEW_STATE
    fake.events.clear()
    fake.at_ack.clear()
    return worker


async def _one_beat(fake: Fake) -> None:
    """Let the heartbeat send at least one report, then hold it again."""
    before = len(fake.progress_events())
    fake.beats.set()
    await _until(lambda: len(fake.progress_events()) > before)
    fake.beats.clear()


async def _settle() -> None:
    """Time for a wrong abort to run to its end, deletion in a thread included."""
    for _ in range(20):
        await asyncio.sleep(0.005)


ACK_OF = {Task.ANALYZE: "review", Task.APPLY: "verified"}


@pytest.mark.parametrize("task", [Task.ANALYZE, Task.APPLY])
async def test_a_heartbeat_during_the_ack_keeps_the_files(fake: Fake, task: Task) -> None:
    # The PHP app took the ack and gave the claim free, its answer is still on
    # the way; the heartbeat that arrives now gets 409. Only the ack decides.
    worker = await _reviewed(fake)
    fake.claims = [_claim(task)]
    fake.ack_gate = asyncio.Event()
    round_ = asyncio.ensure_future(worker.run_once())
    await _until(lambda: fake.acks())
    fake.progress_outcome = nc.Outcome.REFUSED
    await _one_beat(fake)
    await _settle()
    fake.ack_gate.set()
    assert await asyncio.wait_for(round_, timeout=5) is True

    assert [ack[1] for ack in fake.acks()] == [ACK_OF[task]]
    assert _names(fake.work_dir(7)) == fake.at_ack[0]
    assert fake.at_ack[0] >= REVIEW_STATE
    assert _row(fake) is not None


@pytest.mark.parametrize("task", [Task.ANALYZE, Task.APPLY])
async def test_a_heartbeat_sent_before_the_ack_and_refused_during_it_keeps_the_files(fake: Fake, task: Task) -> None:
    # The request left before the ack and was handled after it: what counts is
    # the state when the answer arrives, not when the request went out.
    worker = await _reviewed(fake)
    fake.claims = [_claim(task)]
    fake.gated_child = "index" if task is Task.ANALYZE else "placeholder"
    fake.child_gate = asyncio.Event()
    fake.ack_gate = asyncio.Event()
    round_ = asyncio.ensure_future(worker.run_once())
    await _until(lambda: fake.gated_child in fake.children())
    late = fake.late_refusal = asyncio.Event()
    await _one_beat(fake)
    assert fake.acks() == [], "the heartbeat left before the ack"
    fake.child_gate.set()
    await _until(lambda: fake.acks())
    late.set()
    await _settle()
    fake.ack_gate.set()
    assert await asyncio.wait_for(round_, timeout=5) is True

    assert [ack[1] for ack in fake.acks()] == [ACK_OF[task]]
    assert _names(fake.work_dir(7)) == fake.at_ack[0]
    assert fake.at_ack[0] >= REVIEW_STATE
    assert _row(fake) is not None


@pytest.mark.parametrize("task", [Task.ANALYZE, Task.APPLY])
async def test_positive_control_an_ack_without_a_heartbeat_keeps_the_files(fake: Fake, task: Task) -> None:
    worker = await _reviewed(fake)
    fake.claims = [_claim(task)]
    await worker.run_once()

    assert [ack[1] for ack in fake.acks()] == [ACK_OF[task]]
    assert _names(fake.work_dir(7)) == fake.at_ack[0]
    assert fake.at_ack[0] >= REVIEW_STATE


async def test_the_heartbeat_goes_on_while_the_ack_waits(fake: Fake) -> None:
    _with_index(fake)
    # It keeps extending the lease, a refusal in between included.
    fake.claims = [_claim(Task.APPLY)]
    fake.ack_gate = asyncio.Event()
    round_ = asyncio.ensure_future(fake.runner().run_once())
    await _until(lambda: fake.acks())
    fake.progress_outcome = nc.Outcome.REFUSED
    await _one_beat(fake)
    fake.progress_outcome = nc.Outcome.OK
    await _one_beat(fake)
    fake.ack_gate.set()
    assert await asyncio.wait_for(round_, timeout=5) is True
    assert [ack[1] for ack in fake.acks()] == ["verified"]


async def test_every_heartbeat_is_told_to_the_companion_state(fake: Fake) -> None:
    # One check can take longer than the companion state remembers a lost ack.
    _with_index(fake)
    fake.claims = [_claim(Task.APPLY)]
    fake.ack_gate = asyncio.Event()
    round_ = asyncio.ensure_future(fake.runner().run_once())
    await _until(lambda: fake.acks())
    fake.reported.clear()
    for outcome in (nc.Outcome.UNREACHABLE, nc.Outcome.OK):
        fake.progress_outcome = outcome
        await _one_beat(fake)
    fake.ack_gate.set()
    assert await asyncio.wait_for(round_, timeout=5) is True
    beats = [answered for answered, kind in fake.reported if kind == "progress"]
    assert beats[0] is False
    assert beats[-1] is True


@pytest.mark.parametrize("task", [Task.ANALYZE, Task.APPLY])
async def test_a_refused_heartbeat_does_not_stop_the_repetition_of_a_failed_ack(fake: Fake, task: Task) -> None:
    # The first failed ack finds no answer; the 409 of the heartbeat in between must not swallow the second.
    if task is Task.APPLY:
        _with_index(fake)
    fake.child_errors = {"precheck": child.ChildFailed(1), "placeholder": child.ChildFailed(1)}
    fake.ack_outcomes = [nc.Outcome.UNREACHABLE, nc.Outcome.OK]
    fake.claims = [_claim(task)]
    fake.ack_gate = asyncio.Event()
    round_ = asyncio.ensure_future(fake.runner().run_once())
    await _until(lambda: fake.acks())
    fake.progress_outcome = nc.Outcome.REFUSED
    await _one_beat(fake)
    await _settle()
    fake.ack_gate.set()
    assert await asyncio.wait_for(round_, timeout=5) is True
    assert [ack[1] for ack in fake.acks()] == ["failed", "failed"]


@pytest.mark.parametrize("task", [Task.ANALYZE, Task.APPLY])
async def test_a_refused_heartbeat_between_two_acks_keeps_the_files(fake: Fake, task: Task) -> None:
    # The PHP app took the first ack and its answer got lost: the heartbeat in
    # the pause before the second one gets 409, and so does the second ack.
    await _reviewed(fake)
    paused, resume = asyncio.Event(), asyncio.Event()

    async def sleep(seconds: float) -> None:
        if seconds == runner.ACK_RETRY_SECONDS:
            paused.set()
            await resume.wait()
        await fake.sleep(seconds)

    fake.ack_outcomes = [nc.Outcome.UNREACHABLE, nc.Outcome.REFUSED]
    fake.claims = [_claim(task)]
    round_ = asyncio.ensure_future(fake.runner(sleep=sleep).run_once())
    await asyncio.wait_for(paused.wait(), timeout=5)
    fake.progress_outcome = nc.Outcome.REFUSED
    await _one_beat(fake)
    await _settle()
    resume.set()
    assert await asyncio.wait_for(round_, timeout=5) is True

    assert [ack[1] for ack in fake.acks()] == [ACK_OF[task]] * 2
    assert _names(fake.work_dir(7)) == fake.at_ack[0]
    assert fake.at_ack[0] >= REVIEW_STATE
    assert _row(fake) is not None


@pytest.mark.parametrize("status", [302, 408, 429, 503])
async def test_a_source_nobody_answered_for_is_fetched_with_the_next_hand_out(fake: Fake, status: int) -> None:
    # The same rule as for every report (WR-01): a throttle or a proxy decided
    # nothing about the file. No ack, so the PHP app hands the job out again
    # once the lease ran out, three times at most, and then ends it as
    # repeatedly_stuck, never as "not readable". The real nc.py on every way.
    down = [True]
    acks: list[dict[str, Any]] = []

    def php(request: httpx.Request) -> httpx.Response:
        if down[0]:
            return httpx.Response(status, headers={"Location": "http://elsewhere.invalid/x"})
        if "/files/" in request.url.path:
            return httpx.Response(200, content=fake.source, headers={"X-Pii-Etag": ETAG})
        if request.url.path.endswith("/ack"):
            acks.append(json.loads(request.content))
        return httpx.Response(200, json={"ocs": {"meta": {}, "data": {"ok": True}}})

    worker = fake.runner(
        progress=nc.progress_outcome,
        fetch_source=nc.fetch_source,
        ack=nc.ack_outcome,
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(php), follow_redirects=False),
    )
    fake.claims = [_claim()]
    await worker.run_once()
    down[0] = False
    assert acks == []
    assert not fake.work_dir(7).exists()

    fake.claims = [_claim()]
    await worker.run_once()
    assert [ack["result"] for ack in acks] == ["review"]


@pytest.mark.parametrize("status", [200, 400, 403, 404, 423])
async def test_a_source_refused_or_sent_broken_is_not_readable(fake: Fake, status: int) -> None:
    # 200 without a usable file: too large, cut short or without its etag.
    async def refused(_client: object, _job: nc.Claim, _target: Path, *, max_bytes: int) -> nc.FetchResult:
        assert max_bytes > 0
        return nc.FetchResult(ok=False, stale=False, sha256=None, size=0, etag=None, http_status=status)

    fake.claims = [_claim()]
    await fake.runner(fetch_source=refused).run_once()
    assert fake.acks() == [("ack", "failed", {"reason": Reason.NOT_READABLE})]


def _php_with_a_file_route(fake: Fake, answers: list[httpx.Response], acks: list[dict[str, Any]]) -> dict[str, Any]:
    """The seams of a runner whose real client gets these answers for the file, one a round, and good ones else."""

    def php(request: httpx.Request) -> httpx.Response:
        if "/files/" in request.url.path:
            return answers.pop(0)
        if request.url.path.endswith("/ack"):
            acks.append(json.loads(request.content))
        return httpx.Response(200, json={"ocs": {"meta": {}, "data": {"ok": True}}})

    return {
        "progress": nc.progress_outcome,
        "fetch_source": nc.fetch_source,
        "ack": nc.ack_outcome,
        "client_factory": lambda: httpx.AsyncClient(transport=httpx.MockTransport(php), follow_redirects=False),
    }


@pytest.mark.parametrize("status", [200, 400, 403, 404, 409, 423, 500])
async def test_a_page_of_somebody_else_in_place_of_the_source_ends_no_job(fake: Fake, status: int) -> None:
    # WR-02: a proxy that answers the way to the file by itself. The first try ended the
    # job for good as "not readable"; now it is handed out again, three times at most.
    acks: list[dict[str, Any]] = []
    good = httpx.Response(200, content=fake.source, headers={"X-Pii-Etag": ETAG})
    seams = _php_with_a_file_route(fake, [httpx.Response(status, text="<html>"), good], acks)
    worker = fake.runner(**seams)
    fake.claims = [_claim()]
    await worker.run_once()
    assert acks == []
    assert not fake.work_dir(7).exists()

    fake.claims = [_claim()]
    await worker.run_once()
    assert [ack["result"] for ack in acks] == ["review"]
    assert fake.fetched == [(False, "alice" if status == 500 else 42), (True, 42)]


@pytest.mark.parametrize("silent", [None, 500, 502, 504])
async def test_the_slow_storage_of_one_user_closes_no_check_of_the_others(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, silent: int | None
) -> None:
    # N-12: two files of one user on a storage that hangs. No answer in time, or the page of a
    # proxy that gave up waiting, may have its cause there; only a second user tells more.
    now = [1000.0]
    companion.reset()
    monkeypatch.setattr(companion, "_clock", lambda: now[0])

    def php(request: httpx.Request) -> httpx.Response:
        if "/files/" in request.url.path:
            if silent is None:
                raise httpx.ReadTimeout("no answer", request=request)
            return httpx.Response(silent, text="<html>")
        return httpx.Response(200, json={"ocs": {"meta": {}, "data": {"ok": True}}})

    seams = _php_with_a_file_route(fake, [], [])
    seams["client_factory"] = lambda: httpx.AsyncClient(transport=httpx.MockTransport(php), follow_redirects=False)
    worker = fake.runner(**seams, note_report=companion.note_report)
    good = companion.CompanionState(state=companion.OK, version="0.1.0", checked_at=0.0)
    try:
        for turn in range(12):
            fake.claims = [replace(_claim(job_id=turn + 1), file_id=turn % 2)]
            await worker.run_once()
            now[0] += 125.0
        assert companion.reported(good) == companion.OK

        fake.claims = [replace(_claim(job_id=99), file_id=9, user_id="bob")]
        await worker.run_once()
        assert companion.reported(good) == companion.MISSING
    finally:
        companion.reset()


@pytest.mark.parametrize(("status", "acked"), [(403, ["failed"]), (404, ["failed"]), (409, []), (503, [])])
async def test_a_refusal_of_the_gateway_is_a_decision_and_no_fault_of_the_way(
    fake: Fake, status: int, acked: list[str]
) -> None:
    acks: list[dict[str, Any]] = []
    refusal = httpx.Response(status, json={"ocs": {"meta": {}, "data": []}})
    fake.claims = [_claim()]
    await fake.runner(**_php_with_a_file_route(fake, [refusal], acks)).run_once()

    assert [ack["result"] for ack in acks] == acked
    assert [ack["reason"] for ack in acks] == ["not_readable"] * len(acked)
    assert fake.fetched == [(True, 42)]


async def _lose_the_apply(fake: Fake, worker: runner.Runner, by: str) -> None:
    """Run one apply of job 7 that the PHP app refuses, by a heartbeat or by the report of the task itself."""
    fake.claims = [_claim(Task.APPLY)]
    if by == "report":
        fake.progress_outcome = nc.Outcome.REFUSED
        assert await worker.run_once() is True
    else:
        fake.gated_child = "placeholder"
        fake.child_gate = asyncio.Event()  # never set: only the abort ends the child
        round_ = asyncio.ensure_future(worker.run_once())
        await _until(lambda: "placeholder" in fake.children())
        fake.progress_outcome = nc.Outcome.REFUSED
        fake.beats.set()
        assert await asyncio.wait_for(round_, timeout=2) is True
        fake.beats.clear()
        fake.child_gate = None
    assert fake.acks() == []
    fake.progress_outcome = nc.Outcome.OK


@pytest.mark.parametrize("by", ["heartbeat", "report"])
async def test_a_lost_apply_keeps_the_review_until_the_purge_takes_all(fake: Fake, by: str) -> None:
    # 409 stops the apply without an ack, but it also means "the lease ran
    # out", so the index stays. A job that really ended carries task=purge in
    # the PHP app, and the next round takes the folder and the row.
    worker = await _reviewed(fake)
    before = _names(fake.work_dir(7))
    await _lose_the_apply(fake, worker, by)
    assert _names(fake.work_dir(7)) == before

    fake.claims = [_claim(Task.PURGE)]
    await worker.run_once()
    assert [ack[1] for ack in fake.acks()] == ["purged"]
    assert not fake.work_dir(7).exists()
    assert _row(fake) is None


@pytest.mark.parametrize("by", ["heartbeat", "report"])
async def test_an_apply_whose_lease_ran_out_runs_again_on_its_index(fake: Fake, by: str) -> None:
    worker = await _reviewed(fake)
    before = _names(fake.work_dir(7))
    await _lose_the_apply(fake, worker, by)

    fake.claims = [_claim(Task.APPLY)]
    await worker.run_once()
    assert [ack[1] for ack in fake.acks()] == ["verified"]
    assert fake.at_ack == [before | {"output.pdf"}]
    assert before >= REVIEW_STATE


@pytest.mark.parametrize(
    ("outcomes", "taken"),
    [
        pytest.param([nc.Outcome.UNREACHABLE] * 3, False, id="no-answer"),
        pytest.param([nc.Outcome.REFUSED], False, id="refused"),
        pytest.param([nc.Outcome.UNREACHABLE, nc.Outcome.REFUSED], False, id="no-answer-then-refused"),
        pytest.param([nc.Outcome.OK], True, id="taken"),
        pytest.param([nc.Outcome.UNREACHABLE, nc.Outcome.OK], True, id="no-answer-then-taken"),
    ],
)
async def test_a_failed_apply_deletes_only_after_the_ack_was_taken(
    fake: Fake, outcomes: list[nc.Outcome], taken: bool
) -> None:
    worker = await _reviewed(fake)
    before = _left_in(fake.work_dir(7))
    fake.child_errors = {"placeholder": child.ChildFailed(1)}
    fake.ack_outcomes = list(outcomes)
    fake.claims = [_claim(Task.APPLY)]
    await worker.run_once()

    assert [ack[1:] for ack in fake.acks()] == [("failed", {"reason": Reason.RENDER_FAILED})] * len(outcomes)
    assert all(names >= REVIEW_STATE for names in fake.at_ack), "nothing goes before the answer"
    assert _left_in(fake.work_dir(7)) == (set() if taken else before)


async def test_a_failed_analysis_still_deletes_before_the_ack(fake: Fake) -> None:
    # An analysis starts over with an empty folder, so nothing of the document waits for the answer.
    fake.child_errors = {"index": child.ChildFailed(1)}
    fake.ack_outcomes = [nc.Outcome.UNREACHABLE] * 3
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert [ack[1] for ack in fake.acks()] == ["failed"] * 3
    assert fake.at_ack == [{"verdict.json"}] * 3


async def test_an_ack_answered_with_503_is_repeated_and_taken(fake: Fake) -> None:
    _with_index(fake)
    # The real ack of nc.py against a PHP app in maintenance mode for one request.
    answers = [503, 200]
    sent: list[dict[str, Any]] = []

    def php(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(answers.pop(0), json={"ocs": {"meta": {}, "data": {"ok": True}}})

    fake.claims = [_claim(Task.APPLY)]
    worker = fake.runner(
        ack=nc.ack_outcome,
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(php), follow_redirects=False),
    )
    await worker.run_once()

    assert [body["result"] for body in sent] == ["verified", "verified"]
    assert answers == []
    assert runner.ACK_RETRY_SECONDS in fake.sleeps
    assert (fake.work_dir(7) / "output.pdf").is_file()


# -- the second line: old work folders (plan 04-42, owner decision E5) ------------------

NOW = 1_800_000_000
# Written out by hand, not taken from the runner: 45 days.
LIMIT = 45 * 24 * 60 * 60
# As well: 1 hour without an analysis or an apply.
SILENCE = 60 * 60.0


def _old_job(fake: Fake, job_id: int, age: int, *, row: bool = True) -> Path:
    """A job folder last worked on age seconds ago: by its state row, or by its own time without one."""
    folder = fake.work_dir(job_id)
    (folder / "index").mkdir(parents=True)
    (folder / "index" / "units.bin").write_bytes(b"text of a document")
    (folder / "page-1.png").write_bytes(b"x")
    # With a row the time of the folder says the opposite, so a test sees which one counts.
    changed = NOW - age if not row else (NOW if age >= LIMIT else NOW - 2 * LIMIT)
    os.utime(folder, (changed, changed))
    if row:
        fake.state_db().parent.mkdir(parents=True, exist_ok=True)
        db = repo.connect(fake.state_db())
        repo.upsert_job(db, job_id, task=Task.ANALYZE, stage=Stage.DONE, now=NOW - age)
        db.close()
    return folder


def _rows(fake: Fake) -> set[int]:
    db = repo.connect(fake.state_db())
    try:
        return {int(row["job_id"]) for row in db.execute("SELECT job_id FROM jobs")}
    finally:
        db.close()


class Clock:
    """The monotonic clock of the runner, moved by hand."""

    def __init__(self) -> None:
        self.now = 5000.0

    def __call__(self) -> float:
        return self.now

    def step(self, seconds: float) -> Callable[[], bool]:
        """A may_work that says yes and lets this much time pass before every round."""

        def may_work() -> bool:
            self.now += seconds
            return True

        return may_work


async def _idle_rounds(fake: Fake, worker: runner.Runner, monkeypatch: pytest.MonkeyPatch, rounds: int) -> None:
    """The real loop for this many rounds, without its pauses, then stopped."""
    monkeypatch.setattr(runner, "IDLE_MAX_SECONDS", 0.001)
    stop = asyncio.Event()
    left = [rounds]
    real = worker.run_once

    async def counted() -> bool:
        try:
            return await real()
        finally:
            left[0] -= 1
            if left[0] <= 0:
                stop.set()

    monkeypatch.setattr(worker, "run_once", counted)
    await asyncio.wait_for(worker.run(stop), timeout=20)


@pytest.mark.parametrize("row", [True, False])
async def test_a_quiet_hour_deletes_folders_over_the_limit(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, row: bool, caplog: pytest.LogCaptureFixture
) -> None:
    old = [_old_job(fake, 7, LIMIT, row=row), _old_job(fake, 8, LIMIT * 3, row=row)]
    young = _old_job(fake, 9, LIMIT - 1, row=row)
    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        clock = Clock()
        await _idle_rounds(fake, fake.runner(may_work=clock.step(SILENCE - 1), clock=clock), monkeypatch, 1)
        assert [_is_dir(folder) for folder in old] == [True, True], "one second below the hour"
        clock = Clock()
        await _idle_rounds(fake, fake.runner(may_work=clock.step(SILENCE), clock=clock), monkeypatch, 1)

    assert [_is_dir(folder) for folder in old] == [False, False]
    assert (young / "index" / "units.bin").is_file(), "one second below the limit"
    assert _rows(fake) == ({9} if row else set())
    assert fake.events == []
    (record,) = [record for record in caplog.records if record.getMessage() == "old work folders deleted"]
    line = json.loads(logs.JsonFormatter().format(record))
    assert {key: value for key, value in line.items() if key not in {"ts", "level", "logger"}} == {
        "msg": "old work folders deleted",
        "count": 2,
    }


OBSTACLES = ["unknown", "gone", "memory", "no answer"]


def _obstruct(fake: Fake, obstacle: str, there: bool) -> None:
    """Put one reason in the way of an answered claim, or take it away again."""
    fake.companion = not (there and obstacle == "unknown")
    fake.memory = not (there and obstacle == "memory")
    fake.claim_unanswered = there and obstacle == "no answer"
    # The first round hears 404; its recheck then keeps the next rounds from asking.
    fake.claim_gone = 404 if there and obstacle == "gone" else None


@pytest.mark.parametrize("obstacle", OBSTACLES)
async def test_a_job_that_only_waits_to_be_claimed_keeps_its_folder(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, obstacle: str
) -> None:
    # Everything was off for longer than the limit (WR-02). The first rounds
    # cannot ask or hear nothing usable; only then the approved job is claimed.
    folder = _old_job(fake, 7, LIMIT * 2)
    fake.claims = [_claim(Task.APPLY)]
    clock, rounds = Clock(), [0]
    _obstruct(fake, obstacle, there=True)

    def may_work() -> bool:
        rounds[0] += 1
        clock.now += 1100.0
        if rounds[0] == 4:
            _obstruct(fake, obstacle, there=False)
        return fake.companion

    worker = fake.runner(may_work=may_work, clock=clock, claim_purge=fake.claim_purge)
    await _idle_rounds(fake, worker, monkeypatch, 5)

    assert [ack[1] for ack in fake.acks()] == ["verified"]
    assert fake.at_ack == [{"index", "page-1.png", "output.pdf"}]
    assert (folder / "index" / "units.bin").is_file()


@pytest.mark.parametrize("obstacle", OBSTACLES)
async def test_without_any_answer_the_limit_holds_after_an_hour(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, obstacle: str
) -> None:
    # The PHP app is gone for good (E5): only time tells that from a slow start.
    old, young = _old_job(fake, 7, LIMIT), _old_job(fake, 8, LIMIT - 1)
    clock, rounds = Clock(), [0]
    start = clock.now
    _obstruct(fake, obstacle, there=True)
    seen: list[bool] = []

    def may_work() -> bool:
        rounds[0] += 1
        seen.append(_is_dir(old))
        clock.now = start + {1: 0.0, 2: SILENCE - 1.0, 3: SILENCE, 4: SILENCE + 1.0}[rounds[0]]
        return fake.companion

    worker = fake.runner(may_work=may_work, clock=clock, claim_purge=fake.claim_purge)
    await _idle_rounds(fake, worker, monkeypatch, 4)

    assert seen == [True, True, True, False]
    assert _is_dir(young)


async def test_a_job_behind_an_occupied_slot_keeps_its_folder(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    # WR-04: two jobs over the limit wait after a long time off. The first one
    # takes long and its report gets lost three times, so the PHP app holds the
    # one slot and says "nothing" although the second job waits.
    folders = {job_id: _old_job(fake, job_id, LIMIT * 2) for job_id in (7, 8)}
    clock = Clock()
    waiting, leased_until, said = [7, 8], [0.0], []
    fake.ack_outcomes = [nc.Outcome.UNREACHABLE] * 3

    async def claim(client: object) -> Any:
        if clock.now >= leased_until[0] and waiting:
            fake.claims = [_claim(Task.APPLY, waiting[0])]
        got = await fake.claim(client)
        said.append(isinstance(got, nc.Claim))
        return got

    async def ack(client: object, job: nc.Claim, result: AckResult, **fields: Any) -> nc.Outcome:
        if not fake.acks():
            clock.now += 700.0
        outcome = await fake.ack(client, job, result, **fields)
        if outcome is nc.Outcome.OK:
            waiting.remove(job.job_id)
            leased_until[0] = 0.0
        else:
            leased_until[0] = clock.now + 300.0
        return outcome

    worker = fake.runner(may_work=clock.step(100.0), clock=clock, claim=claim, ack=ack)
    await _idle_rounds(fake, worker, monkeypatch, 6)

    assert said == [True, False, False, True, True, False]
    assert waiting == []
    assert [item[1] for item in fake.acks()] == ["verified"] * 5
    assert all((folder / "index" / "units.bin").is_file() for folder in folders.values())


@pytest.mark.parametrize("held", [True, False], ids=["the-same-purge", "other-purges"])
async def test_purge_tasks_do_not_put_the_cleanup_off(fake: Fake, monkeypatch: pytest.MonkeyPatch, held: bool) -> None:
    # IN-10: memory stays short and a purge comes every 20 minutes, maybe always the one that cannot go.
    old = _old_job(fake, 7, LIMIT)
    fake.memory = False
    clock, seen = Clock(), []

    def may_work() -> bool:
        seen.append(_is_dir(old))
        # Every other round has a purge, the ones between have nothing.
        if len(seen) % 2 == 0:
            clock.now += 1200.0
            fake.purge_claims = [_claim(Task.PURGE, 9 if held else 100 + len(seen))]
        return True

    with undeletable(_leave_profile(9)) if held else contextlib.nullcontext():
        worker = fake.runner(may_work=may_work, clock=clock, claim_purge=fake.claim_purge)
        await _idle_rounds(fake, worker, monkeypatch, 8)
    assert seen == [True] * 7 + [False]
    assert fake.claim_calls == 0


async def test_the_quiet_hour_starts_after_the_last_task(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    # A task longer than that hour puts the cleanup off by its end, not for ever.
    old = _old_job(fake, 8, LIMIT * 2)
    fake.claims = [_claim()]
    clock, wall, seen = Clock(), [NOW], []

    async def slow_ack(client: object, job: nc.Claim, result: AckResult, **fields: Any) -> nc.Outcome:
        clock.now += 2 * SILENCE
        wall[0] += int(2 * SILENCE)
        return await fake.ack(client, job, result, **fields)

    def may_work() -> bool:
        seen.append(_is_dir(old))
        clock.now += {1: 0.0, 2: SILENCE - 1.0, 3: 1.0, 4: 1.0}[len(seen)]
        return True

    worker = fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0], ack=slow_ack)
    await _idle_rounds(fake, worker, monkeypatch, 4)
    assert [ack[1] for ack in fake.acks()] == ["review"]
    assert seen == [True, True, True, False]


async def test_a_long_purge_does_not_put_the_cleanup_off(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    # Its hours pass within one round, so they are no standstill either.
    old = _old_job(fake, 8, LIMIT)
    fake.claims = [_claim(Task.PURGE)]
    clock, wall, seen = Clock(), [NOW], []

    async def slow_ack(client: object, job: nc.Claim, result: AckResult, **fields: Any) -> nc.Outcome:
        clock.now += SILENCE
        wall[0] += int(SILENCE)
        return await fake.ack(client, job, result, **fields)

    def may_work() -> bool:
        seen.append(_is_dir(old))
        return True

    worker = fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0], ack=slow_ack)
    await _idle_rounds(fake, worker, monkeypatch, 3)
    assert [ack[1] for ack in fake.acks()] == ["purged"]
    assert seen == [True, True, False]


@pytest.mark.parametrize("monotonic_goes_on", [False, True], ids=["host-asleep", "container-paused"])
@pytest.mark.parametrize(
    ("when", "then"),
    [
        ("between two rounds", "no answer"),
        ("between two rounds", "memory"),
        ("between two rounds", "purge first"),
        ("during a claim", "no answer"),
        ("during a claim", "memory"),
    ],
)
async def test_a_standstill_counts_as_a_start(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, monotonic_goes_on: bool, when: str, then: str
) -> None:
    # The container was quiet for more than an hour, then stood still for 50
    # days. A job that was approved shortly before still waits, and the first
    # round after it does not get it.
    folder = _old_job(fake, 7, 60)
    clock, wall, rounds = Clock(), [NOW], [0]

    def stand_still() -> None:
        wall[0] += LIMIT + 5 * 24 * 3600
        clock.now += 2.0 + (LIMIT if monotonic_goes_on else 0.0)

    def next_delay(_worked: bool, _delay: float) -> float:
        if rounds[0] == 2 and when == "between two rounds":
            stand_still()
        return 0.001

    def may_work() -> bool:
        rounds[0] += 1
        # The last cleanup is almost an hour ago when everything stops.
        clock.now += {1: SILENCE, 2: 3599.0}.get(rounds[0], 0.0)
        if rounds[0] == 3:
            if when == "during a claim":
                stand_still()
            fake.claims = [_claim(Task.PURGE, 9)] if then == "purge first" else []
            fake.memory = then != "memory"
            fake.claim_unanswered = then == "no answer"
        if rounds[0] == 4:
            fake.memory = True
            fake.claim_unanswered = then == "purge first"
            fake.claims = [_claim(Task.APPLY)]
        if rounds[0] == 5:
            fake.claim_unanswered = False
        return True

    worker = fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0], claim_purge=fake.claim_purge)
    monkeypatch.setattr(runner, "next_delay", next_delay)
    await _idle_rounds(fake, worker, monkeypatch, 5)
    assert [ack[1] for ack in fake.acks() if ack[1] != "purged"] == ["verified"]
    assert (folder / "index" / "units.bin").is_file()


async def test_an_hour_after_a_standstill_the_limit_holds_again(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    old = _old_job(fake, 7, 60)
    clock, wall, seen = Clock(), [NOW], []

    def may_work() -> bool:
        seen.append(_is_dir(old))
        if len(seen) == 1:
            clock.now += SILENCE
            wall[0] += LIMIT
        else:
            clock.now += SILENCE / 2
            wall[0] += 60
        return True

    await _idle_rounds(fake, fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0]), monkeypatch, 4)
    assert seen == [True, True, True, False]


@pytest.mark.parametrize(("gap", "kept"), [(600, False), (601, True)])
async def test_a_standstill_is_longer_than_ten_minutes(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, gap: int, kept: bool
) -> None:
    old = _old_job(fake, 7, LIMIT)
    clock, wall = Clock(), [NOW]

    def may_work() -> bool:
        clock.now += SILENCE
        wall[0] += gap
        return True

    await _idle_rounds(fake, fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0]), monkeypatch, 1)
    assert _is_dir(old) is kept


async def test_an_office_computer_with_one_analysis_a_day_cleans_up(
    fake: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    # IN-12: on for 10 hours, asleep at night, one analysis at noon, no purge task ever comes.
    old, waiting = _old_job(fake, 7, LIMIT), _old_job(fake, 8, 24 * 3600)
    clock, wall, rounds = Clock(), [NOW], [0]
    a_day = 10 * 3600 // 500

    def may_work() -> bool:
        if rounds[0] % a_day == 0 and rounds[0]:
            wall[0] += 14 * 3600  # the night, the monotonic clock stands
        rounds[0] += 1
        clock.now += 500.0
        wall[0] += 500
        if rounds[0] % a_day == a_day // 2:
            fake.claims = [_claim(job_id=100 + rounds[0])]
        return True

    worker = fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0])
    await _idle_rounds(fake, worker, monkeypatch, 2 * a_day)
    assert [ack[1] for ack in fake.acks()] == ["review"] * 2
    assert (_is_dir(old), _is_dir(waiting)) == (False, True)


@pytest.mark.parametrize("hangs", ["claim", "handshake"])
async def test_an_answer_that_never_ends_does_not_put_the_cleanup_off(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, hangs: str
) -> None:
    # httpx limits each read, not the whole answer. A round without a task must
    # stay shorter than a standstill, or every round would count as a start.
    assert runner.ASK_SECONDS + runner.IDLE_MAX_SECONDS < runner.STANDSTILL_SECONDS
    monkeypatch.setattr(runner, "ASK_SECONDS", 0.02)
    old = _old_job(fake, 7, LIMIT)
    clock = Clock()

    async def for_ever(*_args: object) -> None:
        await asyncio.Event().wait()

    fake.claim_gone = 404
    seams = {"claim": for_ever} if hangs == "claim" else {"recheck_companion": for_ever}
    worker = fake.runner(may_work=clock.step(SILENCE), clock=clock, **seams)
    await _idle_rounds(fake, worker, monkeypatch, 1)
    assert not _is_dir(old)


async def test_a_handshake_that_never_ends_does_not_hold_the_runner(
    fake: Fake, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the real check: it goes on without its caller, so only its own limit ends it."""
    asked = 0

    async def for_ever(_client: object = None) -> tuple[int | None, str | None]:
        nonlocal asked
        asked += 1
        await asyncio.Event().wait()
        return None, None

    companion.reset()
    monkeypatch.setattr(nc, "fetch_handshake", for_ever)
    monkeypatch.setattr(companion, "HANDSHAKE_SECONDS", 0.02)
    monkeypatch.setattr(runner, "ASK_SECONDS", 2.0)
    fake.claim_gone = 404
    worker = fake.runner(recheck_companion=companion.check_once)
    try:
        for _ in range(3):
            assert await asyncio.wait_for(worker.run_once(), 10) is False
        assert (asked, companion.current().state) == (3, "missing")
    finally:
        await companion.stop()
        companion.reset()


async def test_the_runner_outlives_a_client_that_cannot_be_made(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """NPA_NC_CERT names a CA file that comes later: the work starts without a restart of the container."""
    made = 0

    def factory() -> object:
        nonlocal made
        made += 1
        if made < 3:
            raise FileNotFoundError
        return object()

    fake.claims = [_claim()]
    with caplog.at_level(logging.ERROR):
        await _idle_rounds(fake, fake.runner(client_factory=factory), monkeypatch, 4)

    assert made == 3
    assert [ack[1] for ack in fake.acks()] == ["review"]
    assert [getattr(r, "exc_type", None) for r in caplog.records if r.getMessage() == "runner round failed"] == [
        "FileNotFoundError"
    ] * 2


async def test_the_runner_outlives_a_cleanup_that_fails(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> None:
        raise RuntimeError

    monkeypatch.setattr(soffice, "sweep_profiles", broken)
    clock = Clock()
    worker = fake.runner(may_work=clock.step(SILENCE), clock=clock)
    await _idle_rounds(fake, worker, monkeypatch, 1)
    fake.claims = [_claim()]
    await _idle_rounds(fake, worker, monkeypatch, 1)
    assert [ack[1] for ack in fake.acks()] == ["review"]


async def test_a_wall_clock_that_jumps_deletes_nothing(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    # Back by a year and, once the time is set right, forward again; a job approved an hour ago waits.
    due, waiting = _old_job(fake, 7, LIMIT), _old_job(fake, 8, 3600)
    clock, wall, seen = Clock(), [NOW], []
    year = 365 * 24 * 3600

    def may_work() -> bool:
        seen.append((_is_dir(due), _is_dir(waiting)))
        clock.now += SILENCE if len(seen) < 3 else 60.0
        wall[0] = NOW - year if len(seen) < 3 else NOW
        return True

    await _idle_rounds(fake, fake.runner(may_work=may_work, clock=clock, now=lambda: wall[0]), monkeypatch, 4)
    assert seen == [(True, True)] * 4
    assert (_is_dir(due), _is_dir(waiting)) == (True, True)


def test_the_sweep_takes_only_folders_named_like_a_job(fake: Fake, tmp_path: Path) -> None:
    root = fake.work_dir(7).parent
    others = {"probe-x", "7x", "x7", "-7", "007", "7.old", "9" * 30}
    for name in others:
        (root / name).mkdir(parents=True)
        os.utime(root / name, (NOW - 2 * LIMIT, NOW - 2 * LIMIT))
    (root / "12").write_bytes(b"a file")
    os.utime(root / "12", (NOW - 2 * LIMIT, NOW - 2 * LIMIT))
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "file").write_bytes(b"not ours")
    os.utime(target, (NOW - 2 * LIMIT, NOW - 2 * LIMIT))
    link_folder(root / "13", target)
    old = _old_job(fake, 7, LIMIT)
    # The link itself is brand new: only an old row makes it a candidate at all.
    db = repo.connect(fake.state_db())
    for job_id in (12, 13):
        repo.upsert_job(db, job_id, task=Task.ANALYZE, stage=Stage.DONE, now=NOW - 2 * LIMIT)
    db.close()

    fake.runner()._sweep_work(NOW)

    assert not _is_dir(old)
    assert _names(root) == others | {"12", "13"}
    assert _rows(fake) == {12, 13}
    assert (target / "file").read_bytes() == b"not ours"


def test_a_folder_that_cannot_go_keeps_its_row(fake: Fake, caplog: pytest.LogCaptureFixture) -> None:
    held, other = _old_job(fake, 7, LIMIT), _old_job(fake, 8, LIMIT)
    with undeletable(held), caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        assert fake.runner()._sweep_work(NOW) == 1
        assert _is_dir(held)
    assert not _is_dir(other)
    assert _rows(fake) == {7}
    (record,) = [record for record in caplog.records if record.getMessage() == "old work folders not deleted"]
    assert record.__dict__["count"] == 1

    assert fake.runner()._sweep_work(NOW) == 1
    assert not _is_dir(held)
    assert _rows(fake) == set()


def test_without_any_work_folder_the_sweep_does_nothing(fake: Fake) -> None:
    assert fake.runner()._sweep_work(NOW) == 0
    assert not fake.state_db().exists()


async def test_the_sweep_runs_once_an_hour_and_takes_profiles_too(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    rounds = [0]
    seen: list[tuple[bool, bool]] = []
    folder, profile = fake.work_dir(7), soffice.job_profile("7")

    def may_work() -> bool:
        # Called at the start of every round: look at what the round before
        # left, then leave a fresh old folder and a fresh profile.
        rounds[0] += 1
        seen.append((_is_dir(folder), _is_dir(profile)))
        if not _is_dir(folder):
            _old_job(fake, 7, LIMIT)
        if not _is_dir(profile):
            _leave_profile(7)
        clock[0] = 1000.0 + SILENCE + {1: 0.0, 2: 1.0, 3: 3599.0, 4: 3600.0, 5: 3601.0}[rounds[0]]
        return True

    await _idle_rounds(fake, fake.runner(may_work=may_work, clock=lambda: clock[0]), monkeypatch, 5)

    # Rounds 1 and 4 clean up; rounds 2, 3 and 5 leave everything where it is.
    assert seen == [(False, False), (False, False), (True, True), (True, True), (False, False)]
    assert (_is_dir(folder), _is_dir(profile)) == (True, True)


async def test_a_claimed_job_over_the_limit_keeps_its_folder(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    # The container was off for long: claim first, clean up only when nothing is left to do.
    folder = _old_job(fake, 7, LIMIT * 2)
    fake.claims = [_claim(Task.APPLY)]
    clock = Clock()
    await _idle_rounds(fake, fake.runner(may_work=clock.step(SILENCE), clock=clock), monkeypatch, 3)

    assert [ack[1] for ack in fake.acks()] == ["verified"]
    assert fake.at_ack == [{"index", "page-1.png", "output.pdf"}]
    assert (folder / "index" / "units.bin").is_file()


def _aged(folder: Path, age: int) -> Path:
    os.utime(folder, (NOW - age, NOW - age))
    return folder


async def test_a_locked_state_makes_the_sweep_wait_and_does_not_end_the_loop(
    fake: Fake, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Whoever holds the lock may be working: the time of the folder is no answer to that.
    old = _aged(_old_job(fake, 7, LIMIT), LIMIT)
    monkeypatch.setattr(sqlite3, "connect", functools.partial(sqlite3.connect, timeout=0.05))
    other = sqlite3.connect(fake.state_db(), isolation_level=None)
    other.execute("PRAGMA journal_mode = DELETE")
    other.execute("BEGIN EXCLUSIVE")
    clock = Clock()
    try:
        with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
            await _idle_rounds(fake, fake.runner(may_work=clock.step(SILENCE), clock=clock), monkeypatch, 2)
    finally:
        other.close()
    assert fake.claim_calls == 2
    failed = [record for record in caplog.records if record.getMessage() == "cleanup failed"]
    assert [record.__dict__["exc_type"] for record in failed] == ["OperationalError"] * 2
    assert _is_dir(old)

    assert fake.runner()._sweep_work(NOW) == 1
    assert not _is_dir(old)


@pytest.mark.parametrize("damage", ["whole file", "one page"])
def test_a_damaged_state_leaves_the_time_of_the_folder(
    fake: Fake, damage: str, caplog: pytest.LogCaptureFixture
) -> None:
    # IN-13: otherwise nothing is ever deleted again.
    old, young = _aged(_old_job(fake, 7, LIMIT), LIMIT), _aged(_old_job(fake, 8, LIMIT), LIMIT - 1)
    data = bytearray(fake.state_db().read_bytes())
    start = 0 if damage == "whole file" else 4096
    data[start:] = b"\xa5" * (len(data) - start)
    fake.state_db().write_bytes(data)
    for extra in (Path(f"{fake.state_db()}-wal"), Path(f"{fake.state_db()}-shm")):
        extra.unlink(missing_ok=True)

    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        assert fake.runner()._sweep_work(NOW) == 1
    assert (_is_dir(old), _is_dir(young)) == (False, True)
    (record,) = [record for record in caplog.records if record.getMessage() == "old work folders deleted"]
    assert record.__dict__["count"] == 1


def test_only_a_missing_name_is_gone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    there, link = tmp_path / "there", tmp_path / "link"
    there.mkdir()
    assert runner._is_gone(tmp_path / "missing") is True
    assert runner._is_gone(there) is False
    # A link whose target is gone is still a name in this place.
    link_folder(link, there)
    there.rmdir()
    assert not link.exists()
    assert runner._is_gone(link) is False

    def denied(_path: Path) -> None:
        raise PermissionError(13, "denied")

    monkeypatch.setattr(Path, "lstat", denied)
    assert runner._is_gone(tmp_path / "missing") is False, "without a look there is no proof"


# -- apply and purge ----------------------------------------------------------------


async def test_apply_acks_verified_with_hash_and_size_of_the_output(fake: Fake) -> None:
    _with_index(fake)
    fake.claims = [_claim(Task.APPLY)]
    await fake.runner().run_once()

    output = fake.work_dir(7) / "output.pdf"
    data = output.read_bytes()
    assert data.startswith(b"%PDF-")
    assert fake.acks() == [("ack", "verified", {"output": (hashlib.sha256(data).hexdigest(), len(data))})]
    db = repo.connect(fake.state_db())
    row = repo.get_job(db, 7)
    db.close()
    assert row is not None
    assert row["output_sha256"] == hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("left", ["nothing", "folder"])
async def test_an_apply_without_its_index_fails_and_is_never_verified(fake: Fake, left: str) -> None:
    # The volume was reset or the second line took the folder: nothing to apply on (IN-05).
    if left == "folder":
        fake.work_dir(7).mkdir(parents=True)
        (fake.work_dir(7) / "page-1.png").write_bytes(b"x")
        (fake.work_dir(7) / "output.pdf").write_bytes(b"%PDF- of an earlier run")
    fake.claims = [_claim(Task.APPLY)]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.BACKEND_STATE_LOST})]
    assert fake.children() == []
    assert _names(fake.work_dir(7)) == set()


async def test_an_apply_starts_without_the_output_of_an_earlier_run(fake: Fake) -> None:
    await _reviewed(fake)
    fake.claims = [_claim(Task.APPLY)]
    fake.ack_outcomes = [nc.Outcome.UNREACHABLE] * 3
    await fake.runner().run_once()
    output = fake.work_dir(7) / "output.pdf"
    before = _row(fake)
    assert before is not None
    assert (before["output_sha256"] is not None, _is_file(output)) == (True, True)
    fake.events.clear()

    # Handed out again: while the child writes, the output route must find neither the file nor its hash.
    fake.gated_child = "placeholder"
    fake.child_gate = asyncio.Event()
    fake.claims = [_claim(Task.APPLY)]
    round_ = asyncio.ensure_future(fake.runner().run_once())
    await _until(lambda: "placeholder" in fake.children())
    during = _row(fake)
    assert during is not None
    assert (during["output_sha256"], during["output_bytes"], _is_file(output)) == (None, None, False)
    fake.child_gate.set()
    await asyncio.wait_for(round_, timeout=5)
    assert [ack[1] for ack in fake.acks()] == ["verified"]


def test_a_failed_job_leaves_no_output(tmp_path: Path) -> None:
    (tmp_path / "output.pdf").write_bytes(b"%PDF- half written")
    runner._remove_document(tmp_path)
    assert _names(tmp_path) == set()


async def test_a_long_purge_reports_in_its_own_round(fake: Fake, monkeypatch: pytest.MonkeyPatch) -> None:
    # The PHP app refuses every heartbeat of a purge, because the job has ended. That stops nothing (IN-01).
    await _reviewed(fake)
    started, go_on = threading.Event(), threading.Event()
    real = runner._remove

    def slow(folder: Path) -> None:
        started.set()
        assert go_on.wait(10)
        real(folder)

    monkeypatch.setattr(runner, "_remove", slow)
    fake.progress_outcome = nc.Outcome.REFUSED
    fake.claims = [_claim(Task.PURGE)]
    round_ = asyncio.ensure_future(fake.runner().run_once())
    await _until(started.is_set)
    await _one_beat(fake)
    await _settle()
    go_on.set()
    await asyncio.wait_for(round_, timeout=10)

    assert [ack[1] for ack in fake.acks()] == ["purged"]
    assert not fake.work_dir(7).exists()


async def test_a_purge_that_stays_incomplete_is_logged_once(fake: Fake, caplog: pytest.LogCaptureFixture) -> None:
    # The PHP app hands such a purge out again every minute, without end (IN-04).
    worker = fake.runner()

    async def purge(job_id: int) -> None:
        fake.claims = [_claim(Task.PURGE, job_id)]
        await worker.run_once()

    def lines() -> list[tuple[int, str]]:
        found = [record.__dict__ for record in caplog.records if record.getMessage() == "purge incomplete"]
        return [(fields["job_id"], fields["reason"]) for fields in found]

    with caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        with undeletable(_leave_profile(7)):
            for _ in range(4):
                await purge(7)
        assert lines() == [(7, "profile")]
        assert fake.acks() == []
        # Another job is news, and so is the same one after it went through.
        with undeletable(_leave_profile(9)):
            await purge(9)
        assert lines() == [(7, "profile"), (9, "profile")]
        await purge(7)
        assert [ack[1] for ack in fake.acks()] == ["purged"]
        with undeletable(_leave_profile(7)):
            await purge(7)
        assert lines() == [(7, "profile"), (9, "profile"), (7, "profile")]


async def test_purge_removes_folder_and_row(fake: Fake) -> None:
    _with_index(fake)
    fake.claims = [_claim(Task.APPLY), _claim(Task.PURGE)]
    worker = fake.runner()
    await worker.run_once()
    assert fake.work_dir(7).exists()

    await worker.run_once()

    assert not fake.work_dir(7).exists()
    db = repo.connect(fake.state_db())
    assert repo.get_job(db, 7) is None
    db.close()
    assert fake.acks()[-1] == ("ack", "purged", {})


def _leave_profile(job_id: int) -> Path:
    """The LibreOffice profile of a job whose container was killed, with a recovery copy in it."""
    profile = soffice.job_profile(str(job_id))
    (profile / "user" / "backup").mkdir(parents=True)
    (profile / "user" / "backup" / "copy.docx").write_bytes(b"part of a document")
    return profile


async def test_purge_takes_the_leftover_profile_of_its_job_before_it_reports(fake: Fake) -> None:
    worker = await _reviewed(fake)
    profile, neighbour = _leave_profile(7), _leave_profile(77)
    there: list[bool] = []

    async def ack(client: object, job: nc.Claim, result: AckResult, **fields: Any) -> nc.Outcome:
        there.extend([_is_dir(profile), _is_dir(fake.work_dir(7))])
        return await fake.ack(client, job, result, **fields)

    worker = fake.runner(ack=ack)
    fake.claims = [_claim(Task.PURGE)]
    await worker.run_once()

    assert there == [False, False]
    assert [item[1] for item in fake.acks()] == ["purged"]
    assert _is_dir(neighbour), "the profile of another job stays"


@pytest.mark.parametrize("held", ["folder", "profile"])
async def test_purge_is_not_reported_while_something_is_left(
    fake: Fake, held: str, caplog: pytest.LogCaptureFixture
) -> None:
    worker = await _reviewed(fake)
    profile = _leave_profile(7)
    stuck = fake.work_dir(7) if held == "folder" else profile
    fake.claims = [_claim(Task.PURGE)]
    with undeletable(stuck), caplog.at_level(logging.INFO, logger="pii_redaction_backend"):
        await worker.run_once()

        assert fake.acks() == [], "purged would be a lie"
        assert _is_dir(stuck)
        assert _row(fake) is not None
    (record,) = [record for record in caplog.records if record.getMessage() == "purge incomplete"]
    assert (record.__dict__["job_id"], record.__dict__["reason"]) == (7, held)
    lines = [logs.JsonFormatter().format(record) for record in caplog.records]
    assert not [line for line in lines if stuck.name + "/" in line or fake.root.name in line or "keep" in line]

    # The lease runs out, the PHP app hands the purge out again, and now nothing is in the way.
    fake.claims = [_claim(Task.PURGE)]
    await worker.run_once()
    assert [ack[1] for ack in fake.acks()] == ["purged"]
    assert not stuck.exists()
    assert not profile.exists()
    assert _row(fake) is None


async def test_purge_never_follows_a_link_in_place_of_the_profile(fake: Fake, tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    (target / "file").write_bytes(b"not ours")
    link_folder(soffice.job_profile("7"), target)
    fake.claims = [_claim(Task.PURGE)]
    await fake.runner().run_once()
    assert (target / "file").read_bytes() == b"not ours"


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need a privilege on Windows")
async def test_purge_removes_a_link_itself_and_reports(fake: Fake, tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    profile = soffice.job_profile("7")
    link_folder(profile, target)
    fake.claims = [_claim(Task.PURGE)]
    await fake.runner().run_once()
    assert not profile.is_symlink()
    assert _is_dir(target)
    assert [ack[1] for ack in fake.acks()] == ["purged"]


async def test_purge_after_analysis_leaves_no_page_image(fake: Fake) -> None:
    fake.claims = [_claim(), _claim(Task.PURGE)]
    worker = fake.runner()
    await worker.run_once()
    folder = fake.work_dir(7)
    assert len(list(folder.glob("page-*.png"))) == 2

    await worker.run_once()

    assert fake.acks()[-1] == ("ack", "purged", {})
    assert not folder.exists()
    assert not list(fake.work_dir(7).parent.glob("**/page-*.png"))


# -- meta.json and the page names (plan 03-04) ---------------------------------------


def test_read_meta_hands_back_the_reduced_pages(tmp_path: Path) -> None:
    path = tmp_path / "meta.json"
    _write_json(path, {"pages": 3, "width": 992, "height": 1403, "reduced": [2, 3]})

    assert runner._read_meta(path) == (3, 992, 1403, (2, 3))


@pytest.mark.parametrize(
    "reduced",
    [None, "2", [0], [4], [True], [1.0], [1, 1, 2, 3], {"2": 1}],
    ids=["none", "text", "zero", "beyond", "bool", "float", "too_many", "object"],
)
def test_read_meta_refuses_a_broken_reduced_list(tmp_path: Path, reduced: object) -> None:
    path = tmp_path / "meta.json"
    _write_json(path, {"pages": 3, "width": 992, "height": 1403, "reduced": reduced})

    with pytest.raises(ValueError, match="reduced"):
        runner._read_meta(path)


@pytest.mark.parametrize("side", ["width", "height"])
def test_read_meta_refuses_an_image_the_php_app_would_not_take(tmp_path: Path, side: str) -> None:
    path = tmp_path / "meta.json"
    meta = {"pages": 1, "width": 992, "height": 1403, "reduced": []} | {side: runner.MAX_SIDE}
    _write_json(path, meta)
    assert runner.MAX_SIDE in runner._read_meta(path)

    _write_json(path, meta | {side: runner.MAX_SIDE + 1})
    with pytest.raises(ValueError, match="range"):
        runner._read_meta(path)


def test_read_meta_refuses_a_meta_without_reduced(tmp_path: Path) -> None:
    path = tmp_path / "meta.json"
    _write_json(path, {"pages": 3, "width": 992, "height": 1403})

    with pytest.raises(ValueError, match="reduced"):
        runner._read_meta(path)


async def test_a_broken_reduced_list_from_the_child_is_render_failed(fake: Fake) -> None:
    fake.meta = {"pages": 2, "width": 992, "height": 1403, "reduced": [3]}
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.RENDER_FAILED})]


@pytest.mark.parametrize("number", [1, 2, limits.MAX_PAGES])
def test_page_file_is_the_name_of_the_render_child(number: int) -> None:
    from pii_redaction_backend.workers import pagefiles, render

    # The render child and the server use the one name rule.
    assert render.page_name is pagefiles.page_name
    assert runner.page_file(number) == pagefiles.page_name(number) == f"page-{number}.png"


@pytest.mark.parametrize("number", [0, -1, True])
def test_page_file_refuses_a_page_number_below_one(number: int) -> None:
    with pytest.raises(ValueError, match="page"):
        runner.page_file(number)


# -- the real child ------------------------------------------------------------------

# On the runner of python.yml the interpreter (uv), the venv and the editable
# package live below /home/runner, which the render profile does not read; the
# jail then refuses the execv of the child with EACCES and ends with 71, which
# is the right, fail-closed answer. In the image all three live below /usr and
# /app (profiles.SYSTEM_READ). The test hands exactly these three folders to
# the jail as extra read paths, the same way _jailed() in test_child.py does;
# the profile itself stays as it ships.
_TEST_INTERPRETER: tuple[str, ...] = (
    sys.base_prefix,
    sys.prefix,
    str(Path(runner.__file__).resolve().parents[2]),
)


async def _with_the_test_interpreter(args: list[str], **kwargs: Any) -> None:
    kwargs["read"] = (*kwargs.get("read", ()), *_TEST_INTERPRETER)
    await child.run_child(args, **kwargs)


def test_the_test_interpreter_paths_are_only_the_interpreter_and_the_package() -> None:
    package_root = Path(runner.__file__).resolve().parents[2]
    assert (package_root / "pii_redaction_backend").is_dir()
    assert (sys.base_prefix, sys.prefix, str(package_root)) == _TEST_INTERPRETER


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the jail needs Linux")
async def test_analyze_through_the_real_render_child(fake: Fake) -> None:
    fake.claims = [_claim(job_id=9)]
    await fake.runner(run_child=_with_the_test_interpreter).run_once()

    (ack,) = fake.acks()
    assert ack[1] == "review", ack
    meta = json.loads((fake.work_dir(9) / "meta.json").read_text(encoding="utf-8"))
    assert meta["pages"] == 2


# -- the answers of the index children (plan 03-13, T-03-32, T-03-34) ---------------------

# The answer the index child writes (workers/index.py); every test changes one field.


def _hint_answer(
    word: str = "white_text", page: int | None = 1, rect: object = None, count: int = 1
) -> dict[str, object]:
    return {"type": word, "page": page, "rect": rect, "count": count}


def _index_answer(**change: object) -> dict[str, object]:
    answer: dict[str, object] = {
        "verdict": "ok",
        "hints": [_hint_answer(), _hint_answer("document_properties", None)],
        "ocrPages": [2],
        "chars": 120,
        "units": 3,
    }
    return answer | change


def _ocr_answer(page: int = 2, /, **change: object) -> dict[str, object]:
    answer: dict[str, object] = {
        "verdict": "ok",
        "hints": [_hint_answer("image_text_ocr", page, [100, 200, 5000, 6000], 4)],
        "words": 4,
    }
    return answer | change


def _answer_file(tmp_path: Path, data: object, name: str = "hints.json") -> Path:
    path = tmp_path / name
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def test_read_hints_takes_a_valid_answer(tmp_path: Path) -> None:
    answer = runner._read_hints(_answer_file(tmp_path, _index_answer()), 2)

    assert [hint.to_answer() for hint in answer.hints] == [
        _hint_answer(),
        _hint_answer("document_properties", None),
    ]
    assert answer.ocr_pages == (2,)
    assert (answer.chars, answer.units) == (120, 3)
    # Gegenprobe with another pattern: the hints come back as Hint objects of the model.
    assert all(isinstance(hint, Hint) for hint in answer.hints)
    assert answer.hints[0].type is HintType.WHITE_TEXT


def test_read_hints_takes_a_rect_and_the_last_page(tmp_path: Path) -> None:
    hints = [_hint_answer("covered_text", 2, [0, 0, 10000, 10000], 9_999)]
    answer = runner._read_hints(_answer_file(tmp_path, _index_answer(hints=hints, ocrPages=[1, 2])), 2)
    assert answer.hints[0].rect == (0, 0, 10000, 10000)
    assert answer.ocr_pages == (1, 2)


def test_read_hints_takes_an_empty_answer(tmp_path: Path) -> None:
    answer = runner._read_hints(_answer_file(tmp_path, _index_answer(hints=[], ocrPages=[], chars=0, units=0)), 1)
    assert (answer.hints, answer.ocr_pages, answer.chars, answer.units) == ((), (), 0, 0)


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"verdict": "failed"}, id="verdict-failed"),
        pytest.param({"verdict": "damaged"}, id="verdict-other-word"),
        pytest.param({"hints": [_hint_answer("secret_text")]}, id="unknown-word"),
        pytest.param({"hints": [_hint_answer(page=0)]}, id="page-0"),
        pytest.param({"hints": [_hint_answer(page=3)]}, id="page-above-pages"),
        pytest.param({"hints": [_hint_answer(page=True)]}, id="page-bool"),  # pyright: ignore[reportArgumentType]
        pytest.param({"hints": [_hint_answer(page=None, rect=[0, 0, 1, 1])]}, id="rect-without-page"),
        pytest.param({"hints": [_hint_answer(rect=[0, 0, 10001, 1])]}, id="rect-10001"),
        pytest.param({"hints": [_hint_answer(rect=[5, 0, 1, 1])]}, id="rect-corners-swapped"),
        pytest.param({"hints": [_hint_answer(rect=[0, 0, 1])]}, id="rect-three-numbers"),
        pytest.param({"hints": [_hint_answer(rect={"x": 1})]}, id="rect-object"),
        pytest.param({"hints": [_hint_answer(count=0)]}, id="count-0"),
        pytest.param({"hints": [_hint_answer(count=10_000_001)]}, id="count-above-cap"),
        pytest.param({"hints": [{"type": "white_text", "page": 1, "count": 1}]}, id="hint-key-missing"),
        pytest.param({"hints": [_hint_answer() | {"text": "x"}]}, id="hint-key-extra"),
        pytest.param({"hints": ["white_text"]}, id="hint-not-an-object"),
        pytest.param({"hints": {"type": "white_text"}}, id="hints-not-a-list"),
        pytest.param({"hints": [_hint_answer()] * 201}, id="more-than-max-hints"),
        pytest.param({"ocrPages": [2, 1]}, id="ocr-pages-falling"),
        pytest.param({"ocrPages": [1, 1]}, id="ocr-pages-twice"),
        pytest.param({"ocrPages": [0]}, id="ocr-page-0"),
        pytest.param({"ocrPages": [3]}, id="ocr-page-above-pages"),
        pytest.param({"ocrPages": "1"}, id="ocr-pages-not-a-list"),
        pytest.param({"chars": -1}, id="chars-negative"),
        pytest.param({"chars": 1_000_000_001}, id="chars-above-cap"),
        pytest.param({"units": True}, id="units-bool"),
        pytest.param({"units": 1.5}, id="units-float"),
    ],
)
def test_read_hints_refuses_an_answer_outside_its_shape(tmp_path: Path, change: dict[str, object]) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - every rule has its own message
        runner._read_hints(_answer_file(tmp_path, _index_answer(**change)), 2)


@pytest.mark.parametrize("key", ["verdict", "hints", "ocrPages", "chars", "units"])
def test_read_hints_refuses_a_missing_key(tmp_path: Path, key: str) -> None:
    answer = _index_answer()
    del answer[key]
    with pytest.raises(ValueError, match="closed keys"):
        runner._read_hints(_answer_file(tmp_path, answer), 2)


def test_read_hints_refuses_an_extra_key(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="closed keys"):
        runner._read_hints(_answer_file(tmp_path, _index_answer(text="x")), 2)


def test_read_hints_refuses_a_file_above_256_kib_before_reading_it(tmp_path: Path) -> None:
    body = json.dumps(_index_answer())
    path = _answer_file(tmp_path, body + " " * (runner.HINTS_MAX_BYTES - len(body) + 1))
    assert path.stat().st_size == runner.HINTS_MAX_BYTES + 1
    with pytest.raises(ValueError, match="cap"):
        runner._read_hints(path, 2)
    # Positive control: the same answer exactly at the cap is taken.
    path.write_text(body + " " * (runner.HINTS_MAX_BYTES - len(body)), encoding="utf-8")
    assert runner._read_hints(path, 2).units == 3


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(
            '{"verdict": "ok", "verdict": "ok", "hints": [], "ocrPages": [], "chars": 0, "units": 0}', id="dup"
        ),
        pytest.param('{"verdict": "ok", "hints": [], "ocrPages": [], "chars": NaN, "units": 0}', id="nan"),
        pytest.param('{"verdict": "ok", "hints": [], "ocrPages": [], "chars": Infinity, "units": 0}', id="inf"),
        pytest.param("[1, 2]", id="not-an-object"),
        pytest.param("{", id="broken"),
    ],
)
def test_read_hints_refuses_broken_json(tmp_path: Path, text: str) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - json and the shape have their own messages
        runner._read_hints(_answer_file(tmp_path, text), 2)


@pytest.mark.parametrize("field", ["chars", "units", "page", "count", "ocrPages"])
def test_read_hints_refuses_a_canary_string_at_a_number_and_does_not_repeat_it(tmp_path: Path, field: str) -> None:
    marker = MARKERS["pdf_base"]
    if field in {"page", "count"}:
        answer = _index_answer(hints=[_hint_answer() | {field: marker}])
    elif field == "ocrPages":
        answer = _index_answer(ocrPages=[marker])
    else:
        answer = _index_answer(**{field: marker})
    with pytest.raises(ValueError) as caught:  # noqa: PT011 - the message is checked below
        runner._read_hints(_answer_file(tmp_path, answer), 2)
    repeated = CANARY in str(caught.value)
    assert not repeated, fingerprint(marker)


def test_read_hints_refuses_what_is_not_a_regular_file(tmp_path: Path) -> None:
    (tmp_path / "hints.json").mkdir()
    with pytest.raises((ValueError, OSError)):
        runner._read_hints(tmp_path / "hints.json", 2)


@pytest.mark.linux
@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="symlinks and FIFOs of a taken over child")
def test_read_hints_follows_no_symlink_and_never_waits_on_a_fifo(tmp_path: Path) -> None:
    import os

    target = _answer_file(tmp_path, _index_answer(), "elsewhere.json")
    (tmp_path / "hints.json").symlink_to(target)
    with pytest.raises(OSError):  # noqa: PT011 - O_NOFOLLOW gives ELOOP
        runner._read_hints(tmp_path / "hints.json", 2)
    fifo = tmp_path / "fifo.json"
    os.mkfifo(fifo)  # pyright: ignore[reportAttributeAccessIssue] - Linux only, the test is skipped elsewhere
    # Without O_NONBLOCK this open would wait for a writer forever.
    with pytest.raises(ValueError, match="regular file"):
        runner._read_hints(fifo, 2)
    # Positive control: the target itself is a valid answer.
    assert runner._read_hints(target, 2).units == 3


@pytest.mark.parametrize("word", ["image_text_ocr", "image_text_unread", "ocr_low_resolution"])
def test_read_ocr_takes_the_three_ocr_words(tmp_path: Path, word: str) -> None:
    verdict = "failed" if word == "image_text_unread" else "ok"
    hints = [_hint_answer(word, 2)]
    path = _answer_file(tmp_path, _ocr_answer(verdict=verdict, hints=hints, words=0), "ocr-2.json")
    answer = runner._read_ocr(path, 2)
    assert [hint.to_answer() for hint in answer.hints] == hints
    assert answer.failed is (verdict == "failed")


def test_read_ocr_takes_a_full_answer(tmp_path: Path) -> None:
    answer = runner._read_ocr(_answer_file(tmp_path, _ocr_answer(), "ocr-2.json"), 2)
    assert answer.words == 4
    assert answer.hints[0].rect == (100, 200, 5000, 6000)
    assert not answer.failed


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"hints": [_hint_answer("white_text", 2)]}, id="index-word"),
        pytest.param({"hints": [_hint_answer("covered_text", 2)]}, id="other-index-word"),
        pytest.param({"hints": [_hint_answer("secret_text", 2)]}, id="unknown-word"),
        pytest.param({"hints": [_hint_answer("image_text_ocr", 3)]}, id="other-page"),
        pytest.param({"hints": [_hint_answer("image_text_ocr", None)]}, id="no-page"),
        pytest.param({"hints": [_hint_answer("image_text_ocr", 2, [0, 0, 10001, 1])]}, id="rect-10001"),
        pytest.param({"hints": [_hint_answer("image_text_unread", 2)]}, id="ok-with-unread"),
        pytest.param({"verdict": "failed", "hints": [], "words": 0}, id="failed-without-unread"),
        pytest.param({"verdict": "damaged"}, id="verdict-other-word"),
        pytest.param({"words": -1}, id="words-negative"),
        pytest.param({"words": "4"}, id="words-string"),
        pytest.param({"chars": 4}, id="extra-key"),
        pytest.param({"hints": [_hint_answer("image_text_ocr", 2)] * 201}, id="more-than-max-hints"),
    ],
)
def test_read_ocr_refuses_an_answer_outside_its_shape(tmp_path: Path, change: dict[str, object]) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - every rule has its own message
        runner._read_ocr(_answer_file(tmp_path, _ocr_answer(**change), "ocr-2.json"), 2)


def test_read_ocr_refuses_a_file_above_64_kib(tmp_path: Path) -> None:
    body = json.dumps(_ocr_answer())
    path = _answer_file(tmp_path, body + " " * (runner.OCR_MAX_BYTES - len(body) + 1), "ocr-2.json")
    with pytest.raises(ValueError, match="cap"):
        runner._read_ocr(path, 2)
    path.write_text(body + " " * (runner.OCR_MAX_BYTES - len(body)), encoding="utf-8")
    assert runner._read_ocr(path, 2).words == 4


def test_read_ocr_refuses_a_canary_string_and_does_not_repeat_it(tmp_path: Path) -> None:
    marker = MARKERS["pdf_base"]
    with pytest.raises(ValueError) as caught:  # noqa: PT011 - the message is checked below
        runner._read_ocr(_answer_file(tmp_path, _ocr_answer(words=marker), "ocr-2.json"), 2)
    repeated = CANARY in str(caught.value)
    assert not repeated, fingerprint(marker)


def test_the_preview_word_is_the_one_of_the_index_child() -> None:
    from pii_redaction_backend.workers import index as index_worker

    assert runner.INDEX_NO_PREVIEW == index_worker.NO_PREVIEW == "-"


# -- merging the hints (plan 03-13) -----------------------------------------------------


def _counts(hints: list[Hint]) -> dict[HintType, int]:
    totals: dict[HintType, int] = {}
    for hint in hints:
        totals[hint.type] = totals.get(hint.type, 0) + hint.count
    return totals


def test_merge_hints_below_the_cap_keeps_every_hint_in_type_then_page_order() -> None:
    hints = [
        Hint(HintType.IMAGE_TEXT_OCR, 2, (0, 0, 10, 10), 3),
        Hint(HintType.WHITE_TEXT, 3, None, 1),
        Hint(HintType.OFFPAGE_TEXT, None, None, 2),
        Hint(HintType.WHITE_TEXT, 1, None, 1),
    ]
    merged = runner._merge_hints(hints)
    assert merged == [hints[2], hints[3], hints[1], hints[0]]


def test_merge_hints_of_500_keeps_the_sums_and_every_word_within_the_cap() -> None:
    words = list(HintType)
    hints = [
        Hint(words[n % len(words)], 1 + n % 300, (n % 50, n % 40, 100 + n % 50, 200 + n % 40), 1 + n % 7)
        for n in range(500)
    ]
    merged = runner._merge_hints(hints)

    assert len(merged) <= MAX_HINTS
    assert _counts(merged) == _counts(hints)
    assert {hint.type for hint in merged} == set(words)
    # Gegenprobe: the order follows HintType, then the page (None first).
    order = [(words.index(hint.type), 0 if hint.page is None else hint.page) for hint in merged]
    assert order == sorted(order)


def test_merge_hints_first_joins_per_word_and_page_with_the_union_rectangle() -> None:
    hints = [Hint(HintType.COVERED_TEXT, 1 + n % 2, (n, n, n + 10, n + 20), 2) for n in range(MAX_HINTS + 100)]
    merged = runner._merge_hints(hints)

    assert merged == [
        Hint(HintType.COVERED_TEXT, 1, (0, 0, 298 + 10, 298 + 20), 2 * 150),
        Hint(HintType.COVERED_TEXT, 2, (1, 1, 299 + 10, 299 + 20), 2 * 150),
    ]


def test_merge_hints_a_hint_without_rect_widens_the_page_to_no_rect() -> None:
    hints = [Hint(HintType.TINY_TEXT, 1, (0, 0, 5, 5), 1)] * MAX_HINTS + [Hint(HintType.TINY_TEXT, 1, None, 1)]
    assert runner._merge_hints(hints) == [Hint(HintType.TINY_TEXT, 1, None, MAX_HINTS + 1)]


def test_merge_hints_then_joins_per_word_without_page_only_where_needed() -> None:
    # 300 pages of white text cannot stay per page; the five covered pages can.
    hints = [Hint(HintType.WHITE_TEXT, page, None, 1) for page in range(1, 301)]
    hints += [Hint(HintType.COVERED_TEXT, page, None, 2) for page in range(1, 6)]
    merged = runner._merge_hints(hints)

    assert merged[0] == Hint(HintType.WHITE_TEXT, None, None, 300)
    assert merged[1:] == [Hint(HintType.COVERED_TEXT, page, None, 2) for page in range(1, 6)]


def test_merge_hints_keeps_the_count_within_its_cap() -> None:
    hints = [Hint(HintType.ATTACHMENT, page, None, MAX_HINT_COUNT) for page in range(1, 302)]
    merged = runner._merge_hints(hints)
    assert merged == [Hint(HintType.ATTACHMENT, None, None, MAX_HINT_COUNT)]


def test_merge_hints_of_nothing_is_nothing() -> None:
    assert runner._merge_hints([]) == []


# Gegenprobe with another pattern: not hand-made answers but the ones the real
# children write, read back once with json and once through the runner.


def _image_pdf(path: Path) -> None:
    """Page 1 with a text layer, page 2 only an image: the index child names page 2 for OCR."""
    document = pymupdf.open()
    document.new_page(width=595, height=842).insert_text((72, 100), "Testseite eins")
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 60, 40), False)
    pixmap.clear_with(200)
    document.new_page(width=595, height=842).insert_image(pymupdf.Rect(72, 72, 472, 372), pixmap=pixmap)
    document.save(path)
    document.close()


def test_read_hints_and_read_ocr_take_what_the_real_children_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pii_redaction_backend.workers import index as index_worker
    from pii_redaction_backend.workers import index_ocr

    source = tmp_path / "src.pdf"
    _image_pdf(source)
    assert index_worker.main([str(source), "pdf", "-", str(tmp_path)]) == 0
    raw = json.loads((tmp_path / "hints.json").read_text(encoding="utf-8"))
    answer = runner._read_hints(tmp_path / "hints.json", 2)
    assert [hint.to_answer() for hint in answer.hints] == raw["hints"]
    assert list(answer.ocr_pages) == raw["ocrPages"] == [2]
    assert (answer.chars, answer.units) == (raw["chars"], raw["units"])

    # Without Tesseract (here: a missing tessdata folder) the OCR child writes failed.
    monkeypatch.setattr(index_ocr, "TESSDATA", str(tmp_path / "no-tessdata"))
    assert index_ocr.main([str(source), "2", str(tmp_path)]) == 0
    ocr = runner._read_ocr(tmp_path / "ocr-2.json", 2)
    assert ocr.failed
    assert [hint.type for hint in ocr.hints] == [HintType.IMAGE_TEXT_UNREAD]
    # The same answer is not taken for another page.
    with pytest.raises(ValueError, match="page"):
        runner._read_ocr(tmp_path / "ocr-2.json", 1)


# -- index and OCR in the analysis (plan 03-13, D-03-02, D-03-03) ---------------------------


def _left_in(folder: Path) -> set[str]:
    """What of the document could still be in the job folder after a job: index, answers, images, meta."""
    names = {path.name for path in folder.iterdir()} if folder.exists() else set()
    return {
        name
        for name in names
        if name in {"index", "hints.json", "candidates.json", "meta.json", "pdf"}
        or (name.startswith(("page-", "ocr-", "src")))
    }


def _ack_hints(fake: Fake) -> list[dict[str, Any]]:
    (ack,) = fake.acks()
    assert ack[1] == "review", ack
    return [hint.to_answer() for hint in ack[2]["hints"]]


async def test_analysis_indexes_then_reads_the_image_pages_and_acks_the_hints(fake: Fake) -> None:
    fake.index_answer = _index_answer(ocrPages=[1, 2])
    fake.ocr_answers = {2: _ocr_answer(2)}
    fake.claims = [_claim()]
    assert await fake.runner().run_once() is True

    assert fake.progress_events()[-5:] == [
        ("progress", "rendering", 1, 2),
        ("progress", "indexing", None, None),
        ("progress", "reading_images", 0, 2),
        ("progress", "reading_images", 1, 2),
        ("progress", "reading_images", 2, 2),
    ]
    assert fake.stages() == ["fetching", "checking", "rendering", "rendering", "indexing"] + ["reading_images"] * 3
    assert fake.children() == ["precheck", "render", "index", "index_ocr", "index_ocr"]
    folder = fake.work_dir(7)
    (index_call,) = [event for event in fake.events if event[:2] == ("child", "index")]
    assert index_call[2:] == (str(folder / "src.pdf"), "pdf", "-", str(folder))
    ocr_calls = [event[2:] for event in fake.events if event[:2] == ("child", "index_ocr")]
    assert ocr_calls == [(str(folder / "src.pdf"), "1", str(folder)), (str(folder / "src.pdf"), "2", str(folder))]
    assert [read for name, read in fake.reads if name == "index_ocr"] == [(str(folder / "src.pdf"), TESSDATA)] * 2
    # Index hints first, OCR hint of page 2 in its place: HintType order, then page.
    assert _ack_hints(fake) == [
        _hint_answer(),
        _hint_answer("document_properties", None),
        _hint_answer("image_text_ocr", 2, [100, 200, 5000, 6000], 4),
    ]
    # Success: the index and the page images stay for the review, the source goes.
    assert (folder / "index").is_dir()
    assert (folder / "page-1.png").is_file()
    assert (folder / "meta.json").is_file()
    assert not list(folder.glob("src*"))
    assert not (folder / "pdf").exists()


async def test_the_real_index_child_runs_in_the_analysis_and_its_hints_reach_the_ack(fake: Fake) -> None:
    # Gegenprobe without a hand-made answer: the real workers/index.py on the source.
    fake.claims = [_claim()]
    await fake.runner().run_once()

    folder = fake.work_dir(7)
    raw = json.loads((folder / "hints.json").read_text(encoding="utf-8"))
    assert raw["ocrPages"] == []
    assert _ack_hints(fake) == raw["hints"]
    assert (folder / "index").is_dir()
    assert "index_ocr" not in fake.children()


async def test_without_ocr_pages_there_is_no_reading_images_stage_and_no_ocr_child(fake: Fake) -> None:
    fake.index_answer = _index_answer(ocrPages=[])
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert "reading_images" not in fake.stages()
    assert fake.stages()[-1] == "indexing"
    assert "index_ocr" not in fake.children()
    assert len(_ack_hints(fake)) == 2


async def test_the_docx_index_child_reads_the_original_and_the_preview_never_the_clean_copy(fake: Fake) -> None:
    fake.source = _docx_bytes()
    fake.verdict = _docx_verdict()
    fake.cleaned = _cleaned()
    fake.index_answer = _index_answer(ocrPages=[3])
    fake.claims = [_claim(expected="docx")]
    await fake.runner().run_once()

    folder = fake.work_dir(7)
    preview = folder / "pdf" / "src-clean.pdf"
    (index_call,) = [event for event in fake.events if event[:2] == ("child", "index")]
    assert index_call[2:] == (str(folder / "src.docx"), "docx", str(preview), str(folder))
    (index_read,) = [read for name, read in fake.reads if name == "index"]
    assert index_read == (str(folder / "src.docx"), str(preview))
    assert not any("src-clean.docx" in path for path in index_read)
    # The OCR child reads the preview, the PDF the review page shows.
    (ocr_call,) = [event for event in fake.events if event[:2] == ("child", "index_ocr")]
    assert ocr_call[2:] == (str(preview), "3", str(folder))
    assert fake.acks()[0][1] == "review"
    assert not list(folder.glob("src*"))


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(child.ChildFailed(2), id="exit-2"),
        pytest.param(child.ChildTimeout(), id="wall-clock"),
        pytest.param(child.ChildFailed(-SIGXCPU), id="rlimit-cpu-sigxcpu"),
        pytest.param(child.ChildFailed(-9), id="sigkill-oom-or-cpu"),
        pytest.param(child.ChildFailed(-6), id="abort-under-rlimit-as"),
        pytest.param(child.ChildFailed(1), id="memoryerror-exit-1"),
    ],
)
async def test_a_failed_index_child_ends_with_index_failed_and_leaves_nothing_of_the_document(
    fake: Fake, error: Exception
) -> None:
    fake.child_errors = {"index": error}
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.INDEX_FAILED})]
    folder = fake.work_dir(7)
    assert _left_in(folder) == set()
    assert "index_ocr" not in fake.children()
    assert fake.jail_marks == 0


async def test_index_failure_cleanup_takes_what_the_child_left_behind(fake: Fake) -> None:
    # The child wrote its index and answers, then the answer turns out broken.
    fake.index_answer = _index_answer(ocrPages=[5])  # page 5 of a 2 page document
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.INDEX_FAILED})]
    assert _left_in(fake.work_dir(7)) == set()


async def test_fail_removes_index_answers_images_and_meta(tmp_path: Path) -> None:
    folder = tmp_path / "job"
    folder.mkdir()
    (folder / "index").mkdir()
    (folder / "index" / "units.bin").write_bytes(b"x")
    for name in ("hints.json", "hints.json.tmp", "ocr-1.json", "ocr-12.json.tmp", "candidates.json"):
        (folder / name).write_text("{}", encoding="utf-8")
    for name in ("page-1.png", "page-300.png", "meta.json", "src.pdf"):
        (folder / name).write_bytes(b"x")
    (folder / "verdict.json").write_text("{}", encoding="utf-8")
    runner._remove_index(folder)
    runner._remove_sources(folder)

    # Gegenprobe by listing, not by the patterns of _remove_index: only the
    # closed answers of precheck and sanitize stay (words, no document content).
    assert sorted(path.name for path in folder.iterdir()) == ["verdict.json"]


async def test_exit_71_of_the_index_child_is_protection_broken(fake: Fake) -> None:
    fake.child_errors = {"index": child.ChildFailed(71)}
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.jail_marks == 1
    assert _left_in(fake.work_dir(7)) == set()


@pytest.mark.parametrize(
    "answer",
    [
        "missing",
        "not json",
        _index_answer(verdict="failed"),
        _index_answer(hints=[_hint_answer(page=9)]),
        _index_answer(chars="many"),
    ],
)
async def test_a_broken_index_answer_is_index_failed(fake: Fake, answer: object) -> None:
    fake.index_answer = answer
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.INDEX_FAILED})]
    assert _left_in(fake.work_dir(7)) == set()


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(child.ChildTimeout(), id="wall-clock"),
        pytest.param(child.ChildFailed(-9), id="sigkill"),
        pytest.param(child.ChildFailed(-SIGXCPU), id="sigxcpu"),
        pytest.param(child.ChildFailed(2), id="exit-2"),
        pytest.param(child.ChildFailed(-6), id="abort"),
    ],
)
async def test_an_ocr_child_that_ends_hard_becomes_image_text_unread_and_the_job_goes_on(
    fake: Fake, error: Exception
) -> None:
    fake.index_answer = _index_answer(hints=[], ocrPages=[1, 2])
    fake.ocr_answers = {1: _ocr_answer(1, hints=[_hint_answer("ocr_low_resolution", 1)], words=3)}
    fake.ocr_errors = {2: error}
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert _ack_hints(fake) == [
        _hint_answer("image_text_unread", 2),
        _hint_answer("ocr_low_resolution", 1),
    ]
    assert fake.stages()[-3:] == ["reading_images"] * 3
    assert fake.progress_events()[-1] == ("progress", "reading_images", 2, 2)
    assert fake.jail_marks == 0


@pytest.mark.parametrize(
    "answer",
    ["missing", "not json", _ocr_answer(2, hints=[_hint_answer("white_text", 2)]), _ocr_answer(1)],
)
async def test_a_broken_ocr_answer_becomes_image_text_unread(fake: Fake, answer: object) -> None:
    fake.index_answer = _index_answer(hints=[], ocrPages=[2])
    fake.ocr_answers = {2: answer}
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert _ack_hints(fake) == [_hint_answer("image_text_unread", 2)]


async def test_exit_71_of_an_ocr_child_is_protection_broken(fake: Fake) -> None:
    fake.index_answer = _index_answer(ocrPages=[1, 2])
    fake.ocr_errors = {1: child.ChildFailed(71)}
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert fake.acks() == [("ack", "failed", {"reason": Reason.PROTECTION_BROKEN})]
    assert fake.jail_marks == 1
    # No OCR on page 2 without a layer of the jail.
    assert fake.children().count("index_ocr") == 1
    assert _left_in(fake.work_dir(7)) == set()


async def test_many_ocr_hints_are_merged_within_the_cap(fake: Fake) -> None:
    pages = list(range(1, 3))
    fake.index_answer = _index_answer(hints=[_hint_answer(page=page) for page in pages] * 100, ocrPages=pages)
    fake.ocr_answers = {
        page: _ocr_answer(
            page, hints=[_hint_answer("image_text_ocr", page, [n, n, n + 1, n + 1], 1) for n in range(150)]
        )
        for page in pages
    }
    fake.claims = [_claim()]
    await fake.runner().run_once()

    hints = _ack_hints(fake)
    assert len(hints) <= MAX_HINTS
    totals: dict[str, int] = {}
    for hint in hints:
        totals[hint["type"]] = totals.get(hint["type"], 0) + hint["count"]
    assert totals == {"white_text": 200, "image_text_ocr": 300}


async def test_an_abort_after_the_index_step_removes_the_folder(fake: Fake) -> None:
    fake.index_answer = _index_answer(ocrPages=[1, 2])
    fake.claims = [_claim()]

    async def refuse_reading(
        _client: object, _job: nc.Claim, stage: Stage, done: int | None, total: int | None
    ) -> nc.Outcome:
        fake.events.append(("progress", stage.value, done, total))
        return nc.Outcome.REFUSED if stage is Stage.READING_IMAGES and done == 1 else nc.Outcome.OK

    worker = fake.runner(progress=refuse_reading)
    await worker.run_once()

    assert fake.acks() == []
    assert not fake.work_dir(7).exists()
    assert fake.children().count("index_ocr") == 1


async def test_purge_after_a_review_removes_the_index_with_the_folder(fake: Fake) -> None:
    fake.index_answer = _index_answer(ocrPages=[1])
    fake.claims = [_claim(), _claim(Task.PURGE)]
    worker = fake.runner()
    await worker.run_once()
    folder = fake.work_dir(7)
    assert (folder / "index").is_dir()
    await worker.run_once()

    assert not folder.exists()
    assert fake.acks()[-1][1] == "purged"


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(child.ChildTimeout(), id="wall-clock"),
        pytest.param(child.ChildFailed(-SIGXCPU), id="sigxcpu"),
        pytest.param(child.ChildFailed(-9), id="sigkill"),
        pytest.param(child.ChildFailed(128 + 9), id="exit-137"),
        pytest.param(child.ChildFailed(-6), id="sigabrt"),
        pytest.param(child.ChildFailed(1), id="exit-1"),
        pytest.param(child.ChildFailed(2), id="exit-2"),
        pytest.param(child.ChildFailed(-SIGXFSZ), id="sigxfsz"),
    ],
)
def test_child_failure_reason_of_the_index_child_is_index_failed(error: Exception) -> None:
    assert runner._child_failure_reason("index", error) is Reason.INDEX_FAILED
    # The OCR child gets no word of its own: the caller makes image_text_unread of it.
    assert runner._child_failure_reason("index_ocr", error) is None


def test_child_failure_reason_exit_71_stays_protection_broken_for_both_index_children() -> None:
    assert runner._child_failure_reason("index", child.ChildFailed(71)) is Reason.PROTECTION_BROKEN
    assert runner._child_failure_reason("index_ocr", child.ChildFailed(71)) is Reason.PROTECTION_BROKEN


@pytest.mark.parametrize(
    ("kind", "error", "reason"),
    [
        ("render", child.ChildTimeout(), Reason.RENDER_FAILED),
        ("render", child.ChildFailed(-9), Reason.RENDER_FAILED),
        ("render", child.ChildFailed(2), Reason.RENDER_FAILED),
        ("soffice", child.ChildTimeout(), Reason.RENDER_TIMEOUT),
        ("soffice", child.ChildFailed(-9), Reason.RENDER_FAILED),
        ("soffice", child.ChildFailed(-9, cpu_s=125.0), Reason.RENDER_TIMEOUT),
        ("soffice", child.ChildFailed(-SIGXCPU), Reason.RENDER_TIMEOUT),
        ("precheck", child.ChildTimeout(), Reason.TOO_LARGE),
        ("precheck", child.ChildFailed(-SIGXFSZ), Reason.TOO_LARGE),
        ("precheck", child.ChildFailed(2), Reason.DAMAGED),
        ("sanitize", child.ChildFailed(-SIGXCPU), Reason.TOO_LARGE),
        ("sanitize", child.ChildFailed(-9), Reason.DAMAGED),
        ("render", child.ChildFailed(71), Reason.PROTECTION_BROKEN),
        ("soffice", child.ChildFailed(71), Reason.PROTECTION_BROKEN),
    ],
)
def test_child_failure_reason_regression_of_the_other_children(kind: str, error: Exception, reason: Reason) -> None:
    assert runner._child_failure_reason(kind, error) is reason


def test_the_ocr_answer_name_is_the_one_of_the_child() -> None:
    from pii_redaction_backend.workers import index_ocr

    assert runner.ocr_answer_name(7) == index_ocr.answer_name(7) == "ocr-7.json"


async def test_reading_images_counts_do_not_overwrite_the_page_total_of_the_state_row(fake: Fake) -> None:
    # reading_images counts pages with images (here 1), the state row keeps the document pages (2).
    fake.index_answer = _index_answer(ocrPages=[2])
    fake.claims = [_claim()]
    await fake.runner().run_once()

    assert ("progress", "reading_images", 1, 1) in fake.progress_events()
    db = repo.connect(fake.state_db())
    row = repo.get_job(db, 7)
    db.close()
    assert row is not None
    assert row["pages_total"] == 2
