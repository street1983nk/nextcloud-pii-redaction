"""Round trip span -> area -> pixel (plan 03-09, success criterion 1 for text PDF, T-03-21).

For every marker on the rotated pages, the page with a shifted CropBox and the
plain page: span from search() over the index stream, areas from
areas_for_span (the one area function of display and redaction), display box
from to_display at 120 dpi. The page image comes from the render child
(workers.render.main), the pixels are read with Pillow, never with a PyMuPDF
pixmap query, so the check and the index do not share the API that answers.

Ink is a pixel with a brightness below INK_LEVEL. Each area grown by 1 px must
hold ink; the same area moved across the line by 125 percent of its short
side must hold none (Gegenprobe gegen eine verschobene Fläche: an area beside
the text fails). The self test puts an unrotated area on the 90 degree page
and shows that the check fails it. Messages name class, page and fingerprint.
"""

from pathlib import Path
from types import ModuleType

import pymupdf
import pytest
from PIL import Image

from pii_redaction_backend.index import pdf
from pii_redaction_backend.index.geometry import areas_for_span, to_display
from pii_redaction_backend.index.model import PageInfo
from pii_redaction_backend.index.normalize import search
from pii_redaction_backend.index.store import Index
from pii_redaction_backend.workers import render
from pii_redaction_backend.workers.pagefiles import page_name
from tests.conftest import ci_module
from tests.index_markers import fingerprint, marker
from tests.test_ci_index_fixtures import leaky_asserts

THIS_FILE = Path(__file__)
DPI = 120
INK_LEVEL = 128
GROW_PX = 1
SHIFT = 1.25
CASES = ("pdf_base", "pdf_rotate_90", "pdf_rotate_180", "pdf_rotate_270", "pdf_cropbox")

type Rect = tuple[float, float, float, float]


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> Path:
    builder: ModuleType = ci_module("make_index_fixtures")
    outdir = tmp_path_factory.mktemp("roundtrip")
    builder.write_pdf_cases(outdir)
    return outdir


@pytest.fixture(scope="module")
def pages(made: Path, tmp_path_factory: pytest.TempPathFactory) -> dict[str, tuple[Index, Image.Image]]:
    out: dict[str, tuple[Index, Image.Image]] = {}
    for case in CASES:
        target = tmp_path_factory.mktemp(case)
        assert render.main([str(made / f"{case}.pdf"), str(target), str(DPI)]) == 0
        with pymupdf.open(made / f"{case}.pdf") as document:
            result = pdf.pdf_units(document)
        index = Index("pdf", "original", {}, tuple(result.pages), tuple(result.units), (), (), ())
        with Image.open(target / page_name(1)) as image:
            out[case] = (index, image.convert("L"))
    return out


def ink(image: Image.Image, rect: Rect) -> int:
    """Dark pixels inside rect (pixel coordinates), clamped to the image."""
    x0, y0 = max(int(rect[0]), 0), max(int(rect[1]), 0)
    x1, y1 = min(int(rect[2]) + 1, image.width), min(int(rect[3]) + 1, image.height)
    if x0 >= x1 or y0 >= y1:
        return 0
    return sum(image.crop((x0, y0, x1, y1)).histogram()[:INK_LEVEL])


def grown(rect: Rect, px: float) -> Rect:
    return (rect[0] - px, rect[1] - px, rect[2] + px, rect[3] + px)


def beside(rect: Rect) -> list[Rect]:
    """The rect moved across its line (along the short side) by SHIFT times that side, both ways."""
    width, height = rect[2] - rect[0], rect[3] - rect[1]
    if width >= height:
        step = SHIFT * height
        return [(rect[0], rect[1] - step, rect[2], rect[3] - step), (rect[0], rect[1] + step, rect[2], rect[3] + step)]
    step = SHIFT * width
    return [(rect[0] - step, rect[1], rect[2] - step, rect[3]), (rect[0] + step, rect[1], rect[2] + step, rect[3])]


def display_boxes(index: Index, case: str, page: PageInfo) -> list[Rect]:
    stream = index.stream()
    found = search(stream, marker(case))
    return [to_display(area.rect, page, DPI) for raw in found for area in areas_for_span(index, raw)]


def check(image: Image.Image, boxes: list[Rect]) -> bool:
    """Every box holds ink and no box moved beside its line does."""
    return (
        bool(boxes)
        and all(ink(image, grown(box, GROW_PX)) > 0 for box in boxes)
        and all(ink(image, moved) == 0 for box in boxes for moved in beside(box))
    )


@pytest.mark.parametrize("case", CASES)
def test_every_marker_area_lies_on_its_ink(pages: dict[str, tuple[Index, Image.Image]], case: str) -> None:
    index, image = pages[case]
    page = index.pages[0]
    boxes = display_boxes(index, case, page)
    hit = check(image, boxes)
    assert hit, f"{case} page {page.n} rotation {page.rotation} {fingerprint(marker(case))}"


@pytest.mark.parametrize("case", CASES)
def test_the_area_covers_the_whole_marker_ink(pages: dict[str, tuple[Index, Image.Image]], case: str) -> None:
    # The marker ends its line: past the end of the area along the text direction the line holds no
    # further ink, so an area that stops short of the word shows ink in that strip.
    index, image = pages[case]
    page = index.pages[0]
    boxes = display_boxes(index, case, page)
    assert len(boxes) == 1, case
    x0, y0, x1, y1 = boxes[0]
    tail = {
        0: (x1 + 2, y0, image.width, y1),
        90: (x0, y1 + 2, x1, image.height),
        180: (0, y0, x0 - 2, y1),
        270: (x0, 0, x1, y0 - 2),
    }[page.rotation]
    clean = ink(image, tail) == 0
    assert clean, f"{case} page {page.n} rotation {page.rotation} {fingerprint(marker(case))}"


def test_the_check_fails_an_unrotated_area_on_the_rotated_page(pages: dict[str, tuple[Index, Image.Image]]) -> None:
    # Self test: the same index with the identity matrix on the 90 degree page; a check that passed
    # this would not see a rotation error.
    index, image = pages["pdf_rotate_90"]
    page = index.pages[0]
    flat = PageInfo(page.n, page.width_pt, page.height_pt, 0, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    wrong = display_boxes(index, "pdf_rotate_90", flat)
    right = display_boxes(index, "pdf_rotate_90", page)
    assert check(image, right)
    assert not check(image, wrong)


def test_the_check_fails_an_area_beside_the_text(pages: dict[str, tuple[Index, Image.Image]]) -> None:
    index, image = pages["pdf_base"]
    boxes = display_boxes(index, "pdf_base", index.pages[0])
    moved = [beside(box)[0] for box in boxes]
    assert check(image, boxes)
    assert not check(image, moved)


def test_this_file_names_markers_only_through_fingerprint() -> None:
    assert leaky_asserts(THIS_FILE.read_text(encoding="utf-8")) == []
