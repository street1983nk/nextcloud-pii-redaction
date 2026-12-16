"""Areas from spans, the display of rotated pages and the share of a page (plan 03-05, DOC-01).

The test may use pymupdf to fetch the rotation matrix of a rotated page and to
render it; the module under test imports no PDF engine. The pixel tests are the
counter check: they look for ink in a rendered page instead of repeating the
matrix arithmetic of the implementation.
"""

import ast
import math
from array import array
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import numpy as np
import pymupdf
import pytest

from pii_redaction_backend.index import geometry, store
from pii_redaction_backend.index.geometry import Area, areas_for_span, display_fraction, to_display
from pii_redaction_backend.index.model import RECT_SCALE, Origin, PageInfo
from pii_redaction_backend.index.store import Index, Unit, UnitKind, new_unit

INDEX_PACKAGE = Path(geometry.__file__).parent
NAN = math.nan
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
A4 = (595.0, 842.0)
INK = 128


def _page(n: int = 1, rotation: int = 0, matrix: tuple[float, ...] = IDENTITY, size=(100.0, 200.0)) -> PageInfo:
    return PageInfo(n=n, width_pt=size[0], height_pt=size[1], rotation=rotation, matrix=matrix)


def _unit(
    uid: int,
    text: str,
    boxes: Sequence[tuple[float, float, float, float] | None],
    *,
    page: int | None = 1,
    kind: UnitKind = UnitKind.PAGE,
    origin: Origin = Origin.PAGE,
    words: Sequence[int] | None = None,
) -> Unit:
    return new_unit(
        uid,
        kind,
        page,
        None,
        text,
        boxes=boxes,
        origins=[origin] * len(text),
        vis=[0] * len(text),
        words=words,
    )


def _xml_unit(uid: int, text: str) -> Unit:
    return new_unit(
        uid,
        UnitKind.XML,
        None,
        0,
        text,
        boxes=None,
        origins=[Origin.XML] * len(text),
        vis=[0] * len(text),
        anchors=array("i", [0, 0, 0, 0] * len(text)),
    )


def _index(*units: Unit, pages: Sequence[PageInfo] = (_page(),)) -> Index:
    return Index(
        fmt="pdf",
        source="original",
        engine={},
        pages=tuple(pages),
        units=tuple(units),
        parts=("word/document.xml",),
        paths=("/w:document",),
        slots=("text",),
    )


def _two_lines() -> Index:
    boxes = [(10, 10, 20, 20), (20, 10, 30, 20), None, (10, 30, 20, 40), (20, 30, 30, 40)]
    return _index(_unit(0, "Ab\nCd", boxes))


# -- areas_for_span ---------------------------------------------------------------------------------


def test_two_lines_give_two_areas_never_one_over_both() -> None:
    areas = areas_for_span(_two_lines(), range(5))
    assert areas == [Area(1, (10.0, 10.0, 30.0, 20.0)), Area(1, (10.0, 30.0, 30.0, 40.0))]


def test_line_border_is_skipped_and_moves_nothing() -> None:
    index = _two_lines()
    assert areas_for_span(index, range(1, 4)) == [Area(1, (20.0, 10.0, 30.0, 20.0)), Area(1, (10.0, 30.0, 20.0, 40.0))]
    # Adding the border character to a span of the first line changes nothing.
    assert areas_for_span(index, range(3)) == areas_for_span(index, range(2))
    # A span of only the border has no area.
    assert areas_for_span(index, range(2, 3)) == []
    for area in areas_for_span(index, range(5)):
        assert all(math.isfinite(v) for v in area.rect)


def test_zero_width_span_widens_to_the_left_neighbour() -> None:
    index = _index(_unit(0, "Xab", [(10, 10, 30, 20), (30, 10, 30, 20), (30, 10, 30, 20)]))
    assert areas_for_span(index, range(1, 3)) == [Area(1, (10.0, 10.0, 30.0, 20.0))]


def test_zero_width_span_widens_to_the_right_neighbour_at_line_start() -> None:
    index = _index(_unit(0, "aX", [(10, 10, 10, 20), (10, 10, 30, 20)]))
    assert areas_for_span(index, range(1)) == [Area(1, (10.0, 10.0, 30.0, 20.0))]


def test_zero_width_without_neighbour_uses_half_the_height_as_width() -> None:
    # The neighbour X stands on another line and must not be taken.
    index = _index(_unit(0, "a\nX", [(50, 10, 50, 20), None, (10, 30, 30, 40)]))
    (area,) = areas_for_span(index, range(1))
    x0, y0, x1, y1 = area.rect
    assert x1 - x0 == pytest.approx(5.0)
    assert (x0 + x1) / 2 == pytest.approx(50.0)
    assert (y0, y1) == (10.0, 20.0)


def test_zero_width_and_zero_height_still_give_an_area() -> None:
    index = _index(_unit(0, "a", [(50, 10, 50, 10)]))
    (area,) = areas_for_span(index, range(1))
    x0, y0, x1, y1 = area.rect
    assert x1 > x0
    assert y1 > y0


def _ocr_index(origin: Origin) -> Index:
    boxes = [(10, 10, 20, 20), (20, 10, 30, 20), (30, 10, 40, 20), (40, 10, 50, 20), (50, 10, 55, 20)]
    boxes += [(55, 10, 65, 20), (65, 10, 75, 20)]
    kind = UnitKind.OCR if origin is Origin.OCR else UnitKind.PAGE
    return _index(_unit(0, "abcd ef", boxes, kind=kind, origin=origin, words=[0, 0, 0, 0, 1, 2, 2]))


def test_ocr_part_of_a_word_widens_to_the_whole_word_box() -> None:
    assert areas_for_span(_ocr_index(Origin.OCR), range(1, 3)) == [Area(1, (10.0, 10.0, 50.0, 20.0))]


def test_page_text_part_of_a_word_stays_on_its_characters() -> None:
    # Counter check: the same characters from the page get no widening.
    assert areas_for_span(_ocr_index(Origin.PAGE), range(1, 3)) == [Area(1, (20.0, 10.0, 40.0, 20.0))]


def test_span_over_two_page_units_gives_one_area_per_page() -> None:
    first = _unit(0, "Ab", [(10, 10, 20, 20), (20, 10, 30, 20)], page=1)
    second = _unit(1, "Cd", [(10, 30, 20, 40), (20, 30, 30, 40)], page=2)
    index = _index(first, second, pages=(_page(1), _page(2)))
    assert areas_for_span(index, range(1, 3)) == [Area(1, (20.0, 10.0, 30.0, 20.0)), Area(2, (10.0, 30.0, 20.0, 40.0))]


def test_xml_units_have_no_area() -> None:
    index = _index(_xml_unit(0, "Ab"), _unit(1, "Cd", [(10, 10, 20, 20), (20, 10, 30, 20)]))
    assert areas_for_span(index, range(4)) == [Area(1, (10.0, 10.0, 30.0, 20.0))]


@pytest.mark.parametrize("bad", [range(-1, 2), range(0, 9), range(0, 4, 2)])
def test_span_outside_the_index_is_refused(bad: range) -> None:
    with pytest.raises(ValueError, match="span"):
        areas_for_span(_two_lines(), bad)


# -- one area function ------------------------------------------------------------------------------


def _functions_reading_box(source: str) -> list[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and any(
            isinstance(inner, ast.Attribute) and inner.attr == "box" for inner in ast.walk(node)
        ):
            names.append(node.name)
    return names


def test_exactly_one_function_in_the_index_package_reads_boxes() -> None:
    found: list[str] = []
    for path in sorted(INDEX_PACKAGE.glob("*.py")):
        found += _functions_reading_box(path.read_text(encoding="utf-8"))
    assert found == ["areas_for_span"]


def test_box_reader_count_finds_a_second_function() -> None:
    falsified = "def a(u):\n    return u.box\n\ndef b(u):\n    return min(u.box)\n"
    assert _functions_reading_box(falsified) == ["a", "b"]


def test_geometry_and_store_import_no_pdf_engine() -> None:
    for name in ("geometry.py", "store.py"):
        tree = ast.parse((INDEX_PACKAGE / name).read_text(encoding="utf-8"))
        modules = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        modules |= {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        assert not {m for m in modules if m.split(".")[0] in {"pymupdf", "fitz", "pypdfium2"}}


# -- to_display -------------------------------------------------------------------------------------


def _rotated_a4(rotation: int, cropbox: pymupdf.Rect | None = None) -> tuple[pymupdf.Document, pymupdf.Page]:
    doc = pymupdf.open()
    page = doc.new_page(width=A4[0], height=A4[1])
    page.insert_text((200, 300), "WMW", fontsize=24)
    if cropbox is not None:
        page.set_cropbox(cropbox)
    page.set_rotation(rotation)
    return doc, page


def _info(page: pymupdf.Page) -> PageInfo:
    crop = page.cropbox
    m = page.rotation_matrix
    return PageInfo(
        n=1,
        width_pt=crop.width,
        height_pt=crop.height,
        rotation=page.rotation,
        matrix=(m.a, m.b, m.c, m.d, m.e, m.f),
    )


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("dpi", [72, 120, 150])
def test_to_display_equals_rect_times_rotation_matrix_times_dpi(rotation: int, dpi: int) -> None:
    doc, page = _rotated_a4(rotation)
    with doc:
        rect = (200.0, 278.0, 246.0, 306.0)
        expected = pymupdf.Rect(rect) * page.rotation_matrix * pymupdf.Matrix(dpi / 72, dpi / 72)
        assert to_display(rect, _info(page), dpi) == pytest.approx((expected.x0, expected.y0, expected.x1, expected.y1))


def test_measured_probe_rotation_90_covers_the_measured_ink() -> None:
    # 03-RESEARCH.md Pitfall 2: rotation 90, text at [200, 278, 246, 306], ink at x 542 to 556 (72 dpi).
    doc, page = _rotated_a4(90)
    with doc:
        x0, _, x1, _ = to_display((200.0, 278.0, 246.0, 306.0), _info(page), 72)
    assert x0 <= 542
    assert x1 >= 556


def _text_box(page: pymupdf.Page) -> tuple[float, float, float, float]:
    raw = cast("dict[str, Any]", page.get_text("rawdict", clip=pymupdf.INFINITE_RECT()))
    boxes = [
        char["bbox"]
        for block in raw["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
        for char in span["chars"]
    ]
    assert boxes
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _ink(page: pymupdf.Page) -> tuple[int, int, int, int]:
    pix = page.get_pixmap(dpi=72, alpha=False)
    pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    rows, cols = np.nonzero(pixels.min(axis=2) < INK)
    assert rows.size
    return int(cols.min()), int(rows.min()), int(cols.max()) + 1, int(rows.max()) + 1


def _inside(ink: tuple[int, int, int, int], rect: tuple[float, float, float, float]) -> bool:
    return ink[0] >= rect[0] - 1 and ink[1] >= rect[1] - 1 and ink[2] <= rect[2] + 1 and ink[3] <= rect[3] + 1


CROP = pymupdf.Rect(40, 50, 540, 800)


@pytest.mark.parametrize(
    ("rotation", "cropbox"),
    [(0, None), (90, None), (180, None), (270, None), (0, CROP), (90, CROP), (270, CROP)],
)
def test_display_area_lies_over_the_ink_of_the_rendered_page(rotation: int, cropbox: pymupdf.Rect | None) -> None:
    doc, page = _rotated_a4(rotation, cropbox)
    with doc:
        info = _info(page)
        shown = to_display(_text_box(page), info, 72)
        ink = _ink(page)
    assert _inside(ink, shown)
    if rotation:
        # Counter check: the same box without the rotation does not lie over the ink.
        unrotated = PageInfo(n=1, width_pt=info.width_pt, height_pt=info.height_pt, rotation=0, matrix=IDENTITY)
        assert not _inside(ink, to_display(_text_box_for(rotation, cropbox), unrotated, 72))


def _text_box_for(rotation: int, cropbox: pymupdf.Rect | None) -> tuple[float, float, float, float]:
    doc, page = _rotated_a4(rotation, cropbox)
    with doc:
        return _text_box(page)


@pytest.mark.parametrize("dpi", [0, -72, math.inf, math.nan])
def test_to_display_refuses_a_bad_dpi(dpi: float) -> None:
    with pytest.raises(ValueError, match="dpi"):
        to_display((0.0, 0.0, 1.0, 1.0), _page(), dpi)


def test_to_display_refuses_a_box_without_numbers() -> None:
    with pytest.raises(ValueError, match="box"):
        to_display((NAN, 0.0, 1.0, 1.0), _page(), 72)


# -- display_fraction -------------------------------------------------------------------------------


def test_fraction_of_an_upright_page() -> None:
    assert display_fraction((10.0, 20.0, 50.0, 100.0), _page()) == ((1000, 1000, 5000, 5000), False)


def test_fraction_of_a_page_rotated_by_90() -> None:
    # Page 100 x 200, displayed 200 x 100: x' = 200 - y, y' = x.
    page = _page(rotation=90, matrix=(0.0, 1.0, -1.0, 0.0, 200.0, 0.0))
    assert display_fraction((10.0, 20.0, 50.0, 100.0), page) == ((5000, 1000, 9000, 5000), False)


def test_fraction_rounds_outwards() -> None:
    rect, clamped = display_fraction((10.004, 20.004, 49.996, 99.996), _page())
    assert rect == (1000, 1000, 5000, 5000)
    assert not clamped


def test_fraction_clamps_a_box_beyond_the_page() -> None:
    assert display_fraction((-10.0, -5.0, 50.0, 300.0), _page()) == ((0, 0, 5000, RECT_SCALE), True)


def test_fraction_clamps_a_box_wholly_off_the_page() -> None:
    rect, clamped = display_fraction((-400.0, 10.0, -300.0, 20.0), _page())
    assert clamped
    x0, y0, x1, y1 = rect
    assert (x0, x1) == (0, 0)
    assert 0 <= y0 <= y1 <= RECT_SCALE


def test_store_codes_origin_in_the_order_of_the_closed_list() -> None:
    assert tuple(Origin) == store.ORIGINS
