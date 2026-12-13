"""ci/soffice_gate.py, the two product runs docker.yml makes on the pushed image (plan 02-16, 02-35).

The conversion needs LibreOffice and the OCR needs Tesseract, so both halves
run only in docker.yml; the DOCX and the page image they work on, the two lines
they print and the rule that decides the exit status are decided here, on made
up facts and without a container.
"""

import zipfile
from pathlib import Path
from types import ModuleType

from tests.conftest import ci_module

GOOD = {"pdf": "ja", "marker": "ja", "rest": 0, "ms": 900, "reason": "ok"}
GOOD_OCR = {"text": "ja", "marker": "ja", "ms": 90, "version": "tesseract5.5.0", "reason": "ok"}
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def gate() -> ModuleType:
    return ci_module("soffice_gate")


def test_the_docx_holds_the_marker(tmp_path: Path) -> None:
    module = gate()
    path = module.write_docx(tmp_path / "gate.docx")
    with zipfile.ZipFile(path) as archive:
        assert set(archive.namelist()) == {"[Content_Types].xml", "_rels/.rels", "word/document.xml"}
        assert module.MARKER in archive.read("word/document.xml").decode()


def test_the_gate_line_and_its_pass_rule() -> None:
    module = gate()
    assert module.gate_line(GOOD) == "SOFFICE-GATE pdf=ja marker=ja rest=0 ms=900 reason=ok"
    assert module.passed(GOOD)


def test_negative_each_failure_fails_the_gate() -> None:
    module = gate()
    assert not module.passed({**GOOD, "pdf": "nein", "reason": "exit1"})
    assert not module.passed({**GOOD, "marker": "nein"})
    assert not module.passed({**GOOD, "rest": 1})


# -- the OCR half (plan 02-35, L-02-13) ------------------------------------------------


def test_the_page_image_is_a_png_with_the_marker(tmp_path: Path) -> None:
    """The image really is written, and it is a raster image: an empty file would pass no OCR."""
    module = gate()
    path = module.write_page(tmp_path / "page.png")
    assert path.read_bytes().startswith(PNG_MAGIC)
    # 400 x 120 pt at 150 dpi is roughly 833 x 250 pixels, so far above an empty canvas.
    assert path.stat().st_size > 2000, path.stat().st_size


def test_the_ocr_gate_line_and_its_pass_rule() -> None:
    module = gate()
    assert module.ocr_gate_line(GOOD_OCR) == "OCR-GATE text=ja marker=ja ms=90 version=tesseract5.5.0 reason=ok"
    assert module.ocr_passed(GOOD_OCR)


def test_negative_each_ocr_failure_fails_the_ocr_half() -> None:
    module = gate()
    # No binary at all, the pin gone from the image.
    assert not module.ocr_passed({**GOOD_OCR, "text": "nein", "version": "absent", "reason": "absent"})
    # A text file, but the marker is not in it: a working binary without its language data.
    assert not module.ocr_passed({**GOOD_OCR, "marker": "nein"})
    assert not module.ocr_passed({**GOOD_OCR, "text": "nein", "reason": "no_text_file"})


def test_a_failing_ocr_half_fails_the_whole_gate() -> None:
    """The point of the plan: a tag never follows a soffice run alone (plan 02-35)."""
    module = gate()
    assert module.exit_code(GOOD, GOOD_OCR) == 0
    assert module.exit_code(GOOD, {**GOOD_OCR, "marker": "nein"}) == 1
    assert module.exit_code(GOOD, {**GOOD_OCR, "text": "nein", "reason": "absent"}) == 1
    # And the other way round, so neither half can carry the gate on its own.
    assert module.exit_code({**GOOD, "pdf": "nein"}, GOOD_OCR) == 1
    assert module.exit_code({**GOOD, "rest": 1}, {**GOOD_OCR, "marker": "nein"}) == 1


def test_the_line_keeps_one_token_per_value() -> None:
    """The line is read with grep, so a version with spaces in it would split the line."""
    module = gate()
    # "tesseract 5.5.0" is the real first line in the image, measured in a
    # throwaway container on the pinned base on 13.12.2026; the gate joins it.
    line = module.ocr_gate_line({**GOOD_OCR, "version": "tesseract5.5.0"})
    words = dict(part.split("=", 1) for part in line.split()[1:])
    assert line.split()[0] == "OCR-GATE"
    assert words == {"text": "ja", "marker": "ja", "ms": "90", "version": "tesseract5.5.0", "reason": "ok"}


def test_a_missing_binary_becomes_a_word_not_an_exception() -> None:
    """Every failure of the version call is a word, so the line is always printable."""
    module = gate()
    assert module.tesseract_version("/does/not/exist") in {"FileNotFoundError", "NotADirectoryError", "OSError"}
