"""The pure parts of tests/test_container_bombs.py, on every machine (plan 02-34, Task 2).

pdf_drawing decides the gate "the twin's picture reached the PDF", and cap_effective turns the VmPeak
numbers into ja, nein_billig or unklar. Both are checked here with positive and negative controls, so
a gate that is blind (always zero) or a reading that swaps its words shows up before the container.
The PDFs are written with PyMuPDF and read with pikepdf: the reader under test never wrote them.
"""

import io
from pathlib import Path
from typing import Any, Final

import pymupdf
from PIL import Image

from tests.test_bomb_builders import bomb_cases
from tests.test_container_bombs import (
    CLOSED,
    MARGIN_FACTOR,
    MARGIN_KB,
    PLAINS,
    RUNS,
    SMALL_SUFFIX,
    TWIN,
    cap_effective,
    pdf_drawing,
)

SIDE: Final = 16


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (SIDE, SIDE), (200, 40, 40)).save(out, "PNG")
    return out.getvalue()


def _pdf(path: Path, *, image: bool = False, rects: int = 0, form: bool = False) -> Path:
    with pymupdf.open() as document:
        page = document.new_page(width=595, height=842)
        page.insert_text((72, 100), "Probe")
        if image:
            page.insert_image(pymupdf.Rect(72, 200, 172, 300), stream=_png())
        for number in range(rects):
            page.draw_rect(pymupdf.Rect(72 + number, 400, 80 + number, 408), color=(0, 0, 1))
        if form:
            with pymupdf.open() as source:
                inner = source.new_page(width=100, height=100)
                inner.insert_image(inner.rect, stream=_png())
                page.show_pdf_page(pymupdf.Rect(300, 300, 400, 400), source, 0)
        document.save(path)
    return path


def test_text_only_has_no_image_and_some_operators(tmp_path: Path) -> None:
    images, operators = pdf_drawing(_pdf(tmp_path / "text.pdf"))
    assert images == 0
    assert operators > 0


def test_an_image_xobject_is_counted(tmp_path: Path) -> None:
    assert pdf_drawing(_pdf(tmp_path / "image.pdf", image=True))[0] == 1


def test_an_image_inside_a_form_xobject_is_counted(tmp_path: Path) -> None:
    # LibreOffice may wrap a picture into a form XObject; the walk has to go into it.
    images, operators = pdf_drawing(_pdf(tmp_path / "form.pdf", form=True))
    text_operators = pdf_drawing(_pdf(tmp_path / "text.pdf"))[1]
    assert images == 1
    assert operators > text_operators


def test_vector_drawing_raises_the_operator_count(tmp_path: Path) -> None:
    text = pdf_drawing(_pdf(tmp_path / "text.pdf"))
    vector = pdf_drawing(_pdf(tmp_path / "vector.pdf", rects=3))
    assert vector[0] == 0
    assert vector[1] > text[1]


def _entry(result: str, vmpeak_kb: int) -> dict[str, Any]:
    return {"result": result, "vmpeak_kb": vmpeak_kb}


PLAIN_KB: Final = 1_000_000


def test_cap_effective_ja_needs_failed_and_both_margins() -> None:
    over = int(PLAIN_KB * MARGIN_FACTOR) + 1
    assert cap_effective(_entry("failed", over), _entry("review", PLAIN_KB)) == "ja"
    # Failed, but inside the noise: not ja.
    assert cap_effective(_entry("failed", PLAIN_KB + 1), _entry("review", PLAIN_KB)) == "unklar"


def test_cap_effective_both_margins_are_needed_on_small_values() -> None:
    small = 100_000
    # 10 per cent over, but less than MARGIN_KB: noise on a small value, not ja.
    bomb = int(small * MARGIN_FACTOR) + 1
    assert bomb - small < MARGIN_KB
    assert cap_effective(_entry("failed", bomb), _entry("review", small)) == "unklar"
    assert cap_effective(_entry("failed", small + MARGIN_KB + small), _entry("review", small)) == "ja"


def test_cap_effective_nein_billig_and_unklar() -> None:
    assert cap_effective(_entry("review", PLAIN_KB), _entry("review", PLAIN_KB)) == "nein_billig"
    assert cap_effective(_entry("review", 2 * PLAIN_KB), _entry("review", PLAIN_KB)) == "unklar"
    assert cap_effective(_entry("failed", 2 * PLAIN_KB), None) == "unklar"
    assert cap_effective(_entry("failed", 2 * PLAIN_KB), _entry("review", 0)) == "unklar"


def test_the_run_table_is_whole() -> None:
    cases = bomb_cases()
    assert all(case in cases for case, _ in RUNS.values())
    assert next(iter(RUNS)) == "odt_text_only"
    assert set(TWIN.values()) <= set(PLAINS)
    # Every twin runs under the product cap before any bomb, and once more under the small cap.
    order = list(RUNS)
    for bomb, twin in TWIN.items():
        assert order.index(twin) < order.index(bomb)
    assert [name for name, (_, small) in RUNS.items() if small] == [plain + SMALL_SUFFIX for plain in PLAINS]
    assert not any(small for case, small in RUNS.values() if case in TWIN)
    assert len(RUNS) == 14
    assert ("review", None) in CLOSED
    assert all(result == "failed" for result, reason in CLOSED if reason is not None)
