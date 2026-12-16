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
from tests.index_markers import CANARY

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

    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path))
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

    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path))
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
    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path))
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
    monkeypatch.setattr(worker, "TESSDATA", str(tmp_path))
    monkeypatch.setattr(worker, "read_ocr", lambda _page, _dpi: _raw(_glyphless("Abc", 120.0, 120.0)))

    def refuse(_directory: Path, _unit: Any) -> None:
        msg = "index size over the cap"
        raise ValueError(msg)

    monkeypatch.setattr(store, "append_unit", refuse)
    assert worker.main([str(pdf), "1", str(outdir)]) == 0
    answer = _answer(outdir)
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
