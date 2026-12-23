"""The OCR child: one child per candidate page, tessdata always explicit, honest hints (plan 03-12, DOC-04).

Locally there is no Tesseract: these tests check the logic and the contracts
(arguments, answer shape, the call into MuPDF, the unit written through
store.append_unit, the hints). The real OCR path (words recognised, origin
ocr, word boxes in the image area) is a container test of plan 03-14 and is
not faked here; where a test replaces the OCR call it says so.

Gegenprobe-Regel: the expected tessdata path and language are literals of
this file, not the constants of the worker; the lowered dpi is checked with
its own arithmetic against MAX_RENDER_PIXELS; the index is read back with
store.load and the answer with json. No document text appears in any
answer: the words of the synthetic OCR text are plain letters, no canary.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pymupdf
import pytest

from pii_redaction_backend.index import store
from pii_redaction_backend.index.model import INDEX_DIR, OCR_HINT, HintType, Origin
from pii_redaction_backend.index.store import UnitKind, load
from pii_redaction_backend.intake.limits import MAX_RENDER_PIXELS
from pii_redaction_backend.workers import index as index_worker
from pii_redaction_backend.workers import index_ocr as worker
from tests.conftest import skip_reason
from tests.index_markers import CANARY
from tests.test_zoo_audit_runs import silent_ways

ANSWER_KEYS = {"verdict", "hints", "words"}
HINT_KEYS = {"type", "page", "rect", "count"}
EXPECTED_TESSDATA = "/usr/share/tesseract-ocr/5/tessdata"
EXPECTED_LANGUAGE = "deu+eng+fra"
FULL_DPI = 300
IMAGE_RECT = (100.0, 100.0, 300.0, 200.0)
BIG_SIDE = 5000.0
HUGE_SIDE = 14400.0


def _pdf(path: Path, width: float = 595.0, height: float = 842.0) -> Path:
    """One page with a line of text and one embedded image."""
    with pymupdf.open() as document:
        page = document.new_page(width=width, height=height)
        page.insert_text((72, 72), "Seite mit Bild", fontsize=11)
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20), 0)
        pixmap.clear_with(200)
        page.insert_image(pymupdf.Rect(*IMAGE_RECT), pixmap=pixmap)
        document.save(path)
    return path


def _indexed(tmp_path: Path, **size: float) -> tuple[Path, Path]:
    """The PDF and an outdir that already holds the index of the index child (03-11)."""
    pdf = _pdf(tmp_path / "doc.pdf", **size)
    outdir = tmp_path / "out"
    outdir.mkdir()
    assert index_worker.main([str(pdf), "pdf", "-", str(outdir)]) == 0
    return pdf, outdir


def _answer(outdir: Path, page: int = 1) -> dict[str, Any]:
    return json.loads((outdir / f"ocr-{page}.json").read_text(encoding="utf-8"))


def _types(answer: dict[str, Any]) -> list[str]:
    return [hint["type"] for hint in answer["hints"]]


def _check_shape(answer: dict[str, Any]) -> None:
    assert set(answer) == ANSWER_KEYS
    assert answer["verdict"] in {"ok", "failed"}
    assert isinstance(answer["words"], int)
    assert answer["words"] >= 0
    for hint in answer["hints"]:
        assert set(hint) == HINT_KEYS
        assert hint["type"] in {word.value for word in HintType}


@pytest.fixture
def no_process(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """subprocess.run and subprocess.Popen record every call instead of starting anything."""
    calls: list[str] = []

    def refuse(*_args: object, **_kwargs: object) -> None:
        calls.append("process")
        msg = "a process start in the OCR child"
        raise AssertionError(msg)

    monkeypatch.setattr(subprocess, "run", refuse)
    monkeypatch.setattr(subprocess, "Popen", refuse)
    return calls


def _glyphless(text: str, x: float, y: float, font: str = "GlyphLessFont") -> dict[str, Any]:
    chars = [{"c": c, "bbox": (x + 6 * i, y, x + 6 * i + 5, y + 10)} for i, c in enumerate(text)]
    return {"font": font, "size": 10.0, "alpha": 0, "color": 0, "char_flags": 0, "chars": chars}


def _raw(*spans: dict[str, Any]) -> dict[str, Any]:
    return {"blocks": [{"type": 0, "lines": [{"spans": list(spans)}]}]}


# MuPDF's built in Tesseract reads on with what is left when one language of "deu+eng+fra"
# does not load (quick 261223-ocl, the section at the end of this module). A test that replaces
# the OCR result and wants it believed therefore needs an engine that loads all three.
LANGUAGES = ("deu", "eng", "fra")


def _engine(
    monkeypatch: pytest.MonkeyPatch,
    folder: Path,
    *,
    listed: tuple[str, ...] = LANGUAGES,
    loadable: tuple[str, ...] = LANGUAGES,
) -> list[dict[str, Any]]:
    """MuPDF's engine on the call boundary, as measured: it reads while one language loads, and raises when none does.

    A language loads when its file lies in the folder and is not empty. The reading itself is
    the plain text page, so no Tesseract is needed here; what is held is the rule, on every
    call the worker makes.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for language in listed:
        (folder / f"{language}.traineddata").write_bytes(b"model" if language in loadable else b"")
    calls: list[dict[str, Any]] = []

    def get_textpage_ocr(self: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        asked = str(kwargs.get("language", "eng")).split("+")
        files = [Path(str(kwargs.get("tessdata"))) / f"{language}.traineddata" for language in asked]
        if not [path for path in files if path.is_file() and path.stat().st_size > 0]:
            msg = "code=3: Tesseract language initialisation failed"
            raise RuntimeError(msg)
        return self.get_textpage()

    monkeypatch.setattr(pymupdf.Page, "get_textpage_ocr", get_textpage_ocr)
    monkeypatch.setattr(worker, "TESSDATA", str(folder))
    return calls


# -- fail-closed without Tesseract -------------------------------------------------------------------


def test_missing_tessdata_gives_failed_with_unread_hint_and_starts_no_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_process: list[str]
) -> None:
    pdf, outdir = _indexed(tmp_path)
    before = len(load(outdir / INDEX_DIR).units)
    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path / "missing"))
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    _check_shape(answer)
    assert answer["verdict"] == "failed"
    assert answer["words"] == 0
    unread = [hint for hint in answer["hints"] if hint["type"] == "image_text_unread"]
    assert len(unread) == 1
    assert unread[0]["page"] == 1
    assert no_process == []
    assert len(load(outdir / INDEX_DIR).units) == before


def test_empty_tessdata_folder_fails_inside_mupdf_without_a_shell(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_process: list[str]
) -> None:
    """The real get_textpage_ocr runs on a page with an image; without language data it must fail, not shell out."""
    pdf, outdir = _indexed(tmp_path)
    empty = tmp_path / "tessdata"
    empty.mkdir()
    monkeypatch.setattr(worker, "TESSDATA", str(empty))
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    assert answer["verdict"] == "failed"
    assert "image_text_unread" in _types(answer)
    assert no_process == []


# -- the call into MuPDF -----------------------------------------------------------------------------


class _RecordingPage:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def get_textpage_ocr(self, **kwargs: Any) -> str:
        self.calls.append(kwargs)
        return "textpage"


def test_the_ocr_call_always_passes_tessdata_full_false_and_the_three_languages() -> None:
    page = _RecordingPage()
    assert worker.ocr_textpage(page, 200) == "textpage"
    assert len(page.calls) == 1
    call = page.calls[0]
    assert call["tessdata"] == EXPECTED_TESSDATA
    assert call["full"] is False
    assert call["language"] == EXPECTED_LANGUAGE
    assert call["dpi"] == 200


def test_the_worker_source_names_tessdata_and_has_no_output_calls() -> None:
    source = Path(worker.__file__).read_text(encoding="utf-8")
    assert "tessdata=TESSDATA" in source
    assert "full=False" in source
    assert "print(" not in source
    assert "logging" not in source
    assert CANARY not in source


# -- dpi cap and ocr_low_resolution ---------------------------------------------------------------------


def test_a_page_over_the_pixel_cap_lowers_the_dpi_and_reports_low_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The OCR call is replaced by the plain text page (no Tesseract here); the dpi it got is recorded."""
    pdf, outdir = _indexed(tmp_path, width=BIG_SIDE, height=BIG_SIDE)
    seen: list[int] = []

    def plain(page: Any, dpi: int) -> Any:
        seen.append(dpi)
        return page.get_textpage()

    _engine(monkeypatch, tmp_path)
    monkeypatch.setattr(worker, "ocr_textpage", plain)
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    _check_shape(answer)
    assert answer["verdict"] == "ok"
    assert len(seen) == 1
    pixels = round(BIG_SIDE * seen[0] / 72) ** 2
    assert seen[0] < FULL_DPI
    assert pixels <= MAX_RENDER_PIXELS
    low = [hint for hint in answer["hints"] if hint["type"] == "ocr_low_resolution"]
    assert len(low) == 1
    assert low[0]["page"] == 1


def test_a_normal_page_keeps_300_dpi_and_has_no_low_resolution_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf, outdir = _indexed(tmp_path)
    seen: list[int] = []

    def plain(page: Any, dpi: int) -> Any:
        seen.append(dpi)
        return page.get_textpage()

    _engine(monkeypatch, tmp_path)
    monkeypatch.setattr(worker, "ocr_textpage", plain)
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    assert seen == [FULL_DPI]
    assert "ocr_low_resolution" not in _types(answer)
    # The plain text page has no GlyphLessFont span: nothing of the text layer is taken twice.
    assert answer["words"] == 0
    assert "image_text_ocr" not in _types(answer)


# -- the OCR unit in the index (synthetic OCR result, logic only) ------------------------------------------


def test_glyphless_spans_become_an_ocr_unit_with_word_numbers_and_an_image_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf, outdir = _indexed(tmp_path)
    before = load(outdir / INDEX_DIR)
    raw = _raw(
        _glyphless("Abc Def", 120.0, 120.0),
        _glyphless("Layer", 72.0, 60.0, font="Helvetica"),
    )
    _engine(monkeypatch, tmp_path)
    monkeypatch.setattr(worker, "read_ocr", lambda _page, _dpi: raw)
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    _check_shape(answer)
    assert answer["verdict"] == "ok"
    assert answer["words"] == 2
    after = load(outdir / INDEX_DIR)
    assert len(after.units) == len(before.units) + 1
    unit = after.units[-1]
    assert unit.kind is UnitKind.OCR
    assert unit.page == 1
    assert unit.uid == max(u.uid for u in before.units) + 1
    text = unit.text()
    assert text.rstrip("\n") == "Abc Def"
    letters = [i for i, c in enumerate(text) if c.isalpha()]
    assert {unit.origin[i] for i in letters} == {list(Origin).index(Origin.OCR)}
    assert [unit.word[i] for i in letters] == [1, 1, 1, 2, 2, 2]
    assert unit.word[text.index(" ")] == 0
    images = [hint for hint in answer["hints"] if hint["type"] == "image_text_ocr"]
    if OCR_HINT:
        assert len(images) == 1
        assert images[0]["page"] == 1
        assert images[0]["count"] == 2
        x0, y0, x1, y1 = images[0]["rect"]
        # The image sits at 100..300 x 100..200 pt on a 595 x 842 pt page.
        assert (x0, y0) <= (round(100 / 595 * 10000), round(100 / 842 * 10000))
        assert x1 >= round(300 / 595 * 10000) - 1
        assert y1 >= round(200 / 842 * 10000) - 1
    else:
        assert images == []


def test_a_failed_append_gives_failed_and_leaves_the_index_loadable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf, outdir = _indexed(tmp_path)
    before = len(load(outdir / INDEX_DIR).units)
    _engine(monkeypatch, tmp_path)
    monkeypatch.setattr(worker, "read_ocr", lambda _page, _dpi: _raw(_glyphless("Abc", 120.0, 120.0)))

    asked: list[int] = []

    def refuse(_directory: Path, _unit: Any) -> None:
        asked.append(1)
        msg = "index size over the cap"
        raise ValueError(msg)

    monkeypatch.setattr(store, "append_unit", refuse)
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    # The append is what failed here, and nothing in front of it (the engine loads every language).
    assert asked == [1]
    assert answer["verdict"] == "failed"
    assert answer["words"] == 0
    assert "image_text_unread" in _types(answer)
    assert "image_text_ocr" not in _types(answer)
    assert len(load(outdir / INDEX_DIR).units) == before


# -- arguments --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("page", ["0", "2", "-1", "x", "1.0", ""])
def test_a_page_outside_the_document_gives_exit_2_and_no_answer(tmp_path: Path, page: str) -> None:
    pdf, outdir = _indexed(tmp_path)
    assert worker.main([str(pdf), page, str(outdir)]) == 2
    assert not list(outdir.glob("ocr-*"))


def test_wrong_argument_counts_and_a_missing_index_give_exit_2(tmp_path: Path) -> None:
    pdf, outdir = _indexed(tmp_path)
    assert worker.main([]) == 2
    assert worker.main([str(pdf), "1"]) == 2
    assert worker.main([str(pdf), "1", str(outdir), "x"]) == 2
    bare = tmp_path / "bare"
    bare.mkdir()
    assert worker.main([str(pdf), "1", str(bare)]) == 2
    assert not list(bare.iterdir())


def test_an_existing_answer_is_not_touched(tmp_path: Path) -> None:
    pdf, outdir = _indexed(tmp_path)
    target = outdir / "ocr-1.json"
    target.write_bytes(b"keep")
    assert worker.main([str(pdf), "1", str(outdir)]) == 2
    assert target.read_bytes() == b"keep"


def test_the_answer_file_is_private_and_no_temp_file_stays(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pdf, outdir = _indexed(tmp_path)
    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path / "missing"))
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    assert not list(outdir.glob("*.tmp"))
    if hasattr(__import__("os"), "geteuid"):
        assert (outdir / "ocr-1.json").stat().st_mode & 0o777 == 0o600


def test_a_page_too_large_even_at_the_lowest_dpi_is_reported_unread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """14400 pt square needs under 36 dpi for MAX_RENDER_PIXELS: no OCR, an honest image_text_unread."""
    pdf, outdir = _indexed(tmp_path, width=HUGE_SIDE, height=HUGE_SIDE)
    assert (HUGE_SIDE * 36 / 72) ** 2 > MAX_RENDER_PIXELS
    calls: list[int] = []
    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path))
    monkeypatch.setattr(worker, "read_ocr", lambda _page, dpi: calls.append(dpi))
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    assert answer["verdict"] == "failed"
    assert "image_text_unread" in _types(answer)
    assert calls == []


# -- a language the engine cannot load (quick 261223-ocl) --------------------------------------------------
#
# MuPDF's built in Tesseract reads on with what is left when one language of "deu+eng+fra"
# does not load: get_textpage_ocr returns a text page, and nothing in it says that a
# language is gone. Measured on 23.12.2026 with PyMuPDF 2.1 on language data of its own
# folder: without deu the words came back without their umlauts and the call ended like any
# other; only without ANY language it raised "Tesseract language initialisation failed".
# An empty and a truncated language file behave like a missing one. The same loop as in the
# tool: src/ccmain/tessedit.cpp of Tesseract 5.5.0, init_tesseract.

# (the files in the folder, the ones that load, the language that is gone)
HALVES = [
    pytest.param(("eng", "fra"), ("eng", "fra"), id="deu-absent"),
    pytest.param(("deu", "fra"), ("deu", "fra"), id="eng-absent"),
    pytest.param(("deu", "eng"), ("deu", "eng"), id="fra-absent"),
    pytest.param(LANGUAGES, ("eng", "fra"), id="deu-empty"),
    pytest.param(LANGUAGES, ("deu", "fra"), id="eng-empty"),
    pytest.param(LANGUAGES, ("deu", "eng"), id="fra-empty"),
]


def test_the_forged_engine_reads_with_one_language_and_raises_with_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The model is the measurement: a text page while one language loads, an error only when none does."""
    folder = tmp_path / "tessdata"
    _engine(monkeypatch, folder, listed=LANGUAGES, loadable=("eng",))
    with pymupdf.open() as document:
        page = document.new_page()
        half = page.get_textpage_ocr(language="deu+eng+fra", tessdata=str(folder))
        alone = page.get_textpage_ocr(language="eng", tessdata=str(folder))
        with pytest.raises(RuntimeError, match="language initialisation failed"):
            page.get_textpage_ocr(language="deu", tessdata=str(folder))
        with pytest.raises(RuntimeError, match="language initialisation failed"):
            page.get_textpage_ocr(language="deu+fra", tessdata=str(folder))
    assert half is not None
    assert alone is not None


@pytest.mark.parametrize(("listed", "loadable"), HALVES)
def test_a_page_read_without_one_of_its_languages_is_failed_and_never_ok(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_process: list[str],
    listed: tuple[str, ...],
    loadable: tuple[str, ...],
) -> None:
    """The reading itself would come back: the worker has to refuse before it believes it."""
    pdf, outdir = _indexed(tmp_path)
    before = len(load(outdir / INDEX_DIR).units)
    _engine(monkeypatch, tmp_path / "tessdata", listed=listed, loadable=loadable)
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    _check_shape(answer)
    assert answer["verdict"] == "failed"
    assert answer["words"] == 0
    unread = [hint for hint in answer["hints"] if hint["type"] == "image_text_unread"]
    assert len(unread) == 1
    assert unread[0]["page"] == 1
    assert no_process == []
    assert len(load(outdir / INDEX_DIR).units) == before


@pytest.mark.parametrize(("listed", "loadable"), HALVES)
def test_words_read_without_one_language_never_reach_the_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listed: tuple[str, ...], loadable: tuple[str, ...]
) -> None:
    """The OCR result is replaced by a synthetic one with two words; with half an engine none of it may be kept."""
    pdf, outdir = _indexed(tmp_path)
    before = len(load(outdir / INDEX_DIR).units)
    _engine(monkeypatch, tmp_path / "tessdata", listed=listed, loadable=loadable)
    monkeypatch.setattr(worker, "read_ocr", lambda _page, _dpi: _raw(_glyphless("Abc Def", 120.0, 120.0)))
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
    assert answer["verdict"] == "failed"
    assert answer["words"] == 0
    assert "image_text_unread" in _types(answer)
    assert "image_text_ocr" not in _types(answer)
    assert len(load(outdir / INDEX_DIR).units) == before


def test_with_every_language_loaded_the_same_page_is_ok(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The positive control: the same two calls on a whole engine are ok, so failed above is no fixed answer."""
    pdf, outdir = _indexed(tmp_path)
    before = len(load(outdir / INDEX_DIR).units)
    calls = _engine(monkeypatch, tmp_path / "tessdata")
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    plain = _answer(outdir)
    (outdir / "ocr-1.json").unlink()
    monkeypatch.setattr(worker, "read_ocr", lambda _page, _dpi: _raw(_glyphless("Abc Def", 120.0, 120.0)))
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    words = _answer(outdir)
    assert plain["verdict"] == "ok"
    assert "image_text_unread" not in _types(plain)
    assert words["verdict"] == "ok"
    assert words["words"] == 2
    assert len(load(outdir / INDEX_DIR).units) == before + 1
    # The reading itself asked for the three languages in one call, with the folder named.
    reading = [call for call in calls if call.get("language") == EXPECTED_LANGUAGE]
    assert len(reading) == 1
    assert reading[0]["tessdata"] == str(tmp_path / "tessdata")
    assert reading[0]["full"] is False


# -- the real engine and the language data of the image ----------------------------------------------------

TESSDATA_ENV = "TESSDATA_PREFIX"
ENGINE_CASE = "test_the_engine_of_this_run_gives_failed_when_one_language_is_taken_away"


def _scan(path: Path) -> Path:
    """One page that is nothing but a picture of a line of text: without OCR there is no word on it."""
    with pymupdf.open() as source:
        written = source.new_page(width=420, height=120)
        written.insert_text((24, 70), "Aktenzeichen Vermerk", fontsize=28)
        pixmap = written.get_pixmap(dpi=200)
    with pymupdf.open() as document:
        page = document.new_page(width=420, height=120)
        page.insert_image(page.rect, pixmap=pixmap)
        document.save(path)
    return path


def _language_data() -> Path:
    """The language data of the image; a run without it is a failure with its name, never a skip."""
    folder = Path(os.environ.get(TESSDATA_ENV) or EXPECTED_TESSDATA)
    missing = [language for language in LANGUAGES if not (folder / f"{language}.traineddata").is_file()]
    if missing:
        pytest.fail(f"{folder} carries no language data for {', '.join(missing)}")
    return folder


@pytest.mark.container
@pytest.mark.parametrize("gone", LANGUAGES)
def test_the_engine_of_this_run_gives_failed_when_one_language_is_taken_away(
    gone: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_process: list[str]
) -> None:
    """No model here: MuPDF's own engine, a scanned page, and the language data of the image without one language.

    The whole copy is read first and has to give words. Only that makes "failed" the work
    of the missing language and not of a copy the engine cannot use at all.
    """
    source = _language_data()
    answers: dict[str, dict[str, Any]] = {}
    for name, without in (("whole", None), ("half", gone)):
        data = tmp_path / f"{name}-data"
        shutil.copytree(source, data, ignore=shutil.ignore_patterns(f"{without}.traineddata") if without else None)
        work = tmp_path / name
        outdir = work / "out"
        outdir.mkdir(parents=True)
        pdf = _scan(work / "scan.pdf")
        assert index_worker.main([str(pdf), "pdf", "-", str(outdir)]) == 0
        monkeypatch.setattr(worker, "TESSDATA", str(data))
        assert worker.main([str(pdf), "1", str(outdir)]) == 0
        answers[name] = _answer(outdir)
    assert answers["whole"]["verdict"] == "ok"
    assert answers["whole"]["words"] >= 2
    assert "image_text_unread" not in _types(answers["whole"])
    assert answers["half"]["verdict"] == "failed"
    assert answers["half"]["words"] == 0
    assert "image_text_unread" in _types(answers["half"])
    assert no_process == []


def test_the_case_at_the_real_engine_runs_in_the_container_and_cannot_skip() -> None:
    """It carries the marker, is parametrised from a constant of this module, and nothing on its way skips."""
    case = globals()[ENGINE_CASE]
    marks = {mark.name: mark for mark in case.pytestmark}
    assert "container" in marks
    assert skip_reason(frozenset(marks), "linux", {"PII_IN_CONTAINER": "1"}) is None
    assert skip_reason(frozenset(marks), "linux", {}) == "container only"
    assert marks["parametrize"].args[1] == LANGUAGES
    assert silent_ways(Path(__file__).read_text(encoding="utf-8"), ENGINE_CASE) == []
    # The constant is the language string of the worker, language by language.
    assert "+".join(LANGUAGES) == EXPECTED_LANGUAGE
    assert worker.LANGUAGE == EXPECTED_LANGUAGE
