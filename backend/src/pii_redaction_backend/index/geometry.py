"""Areas from spans and their display on the page image (plan 03-05, DOC-01).

Pure logic: no process start, no network, no PDF engine. Only jailed children
read document text; the server imports nothing from this package except model.

areas_for_span is the one function that turns raw characters into areas. The
display and the later redaction both call it, so the surface never marks
anything else than the redaction removes (T-03-09). The index keeps PDF points
in the unrotated space relative to the CropBox (the space of get_text and of
the redaction, 03-RESEARCH.md Pitfall 2); to_display is the one place that
applies the rotation: rect times PageInfo.matrix (page.rotation_matrix, filled
by 03-09) times dpi/72. PageInfo.width_pt and height_pt are the unrotated
CropBox sizes, so the displayed page is the page rectangle through the matrix.

Rules of an area, measured in 03-RESEARCH.md:
- one area per page and line, never one area over two lines; a character
  without a box (NaN, the line border) ends a line and adds nothing;
- a line part of only zero width boxes (ActualText overhang, resolved
  ligatures, Pitfall 4) widens to the nearest box with width of the same line,
  left first, then right; without one the width is half the box height, at
  least MIN_WIDTH_PT (documented lower bound);
- OCR character boxes are estimates (Pitfall 7): a character of origin ocr
  widens the area to the whole box of its word.
"""

import math
from array import array
from dataclasses import dataclass
from typing import Final

from pii_redaction_backend.index.model import RECT_SCALE, Origin, PageInfo
from pii_redaction_backend.index.store import ORIGINS, Index

ZERO_WIDTH_FACTOR: Final = 0.5
MIN_WIDTH_PT: Final = 1.0
_SIDES: Final = 4
_OCR: Final = ORIGINS.index(Origin.OCR)

type Rect = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class Area:
    """One area on one page, in unrotated PDF points relative to the CropBox."""

    page: int
    rect: Rect


def _rect_at(boxes: array, char: int) -> Rect | None:
    quad = boxes[char * _SIDES : (char + 1) * _SIDES]
    if math.isnan(quad[0]):
        return None
    return (float(quad[0]), float(quad[1]), float(quad[2]), float(quad[3]))


def _union(rects: list[Rect]) -> Rect:
    return (
        min(r[0] for r in rects),
        min(r[1] for r in rects),
        max(r[2] for r in rects),
        max(r[3] for r in rects),
    )


def _lines(boxes: array, chars: int) -> list[range]:
    """The lines of a unit: runs of characters between characters without a box."""
    lines: list[range] = []
    start = 0
    for char in range(chars + 1):
        if char == chars or _rect_at(boxes, char) is None:
            if char > start:
                lines.append(range(start, char))
            start = char + 1
    return lines


def _widen(rect: Rect, boxes: array, line: range, picked: range) -> Rect:
    """Give a zero width area a width: nearest wide box of the line, else half the height."""
    for char in [*range(picked.start - 1, line.start - 1, -1), *range(picked.stop, line.stop)]:
        neighbour = _rect_at(boxes, char)
        if neighbour is not None and neighbour[2] > neighbour[0]:
            return _union([rect, neighbour])
    x0, y0, x1, y1 = rect
    if y1 <= y0:
        y0, y1 = y0 - MIN_WIDTH_PT / 2, y0 + MIN_WIDTH_PT / 2
    half = max((y1 - y0) * ZERO_WIDTH_FACTOR, MIN_WIDTH_PT) / 2
    middle = (x0 + x1) / 2
    return (middle - half, y0, middle + half, y1)


def areas_for_span(index: Index, raw_range: range) -> list[Area]:
    """The areas of raw characters: one per page and line, in index order."""
    if raw_range.step != 1 or raw_range.start < 0 or raw_range.stop > index.raw_size:
        msg = "span out of range"
        raise ValueError(msg)
    areas: list[Area] = []
    for unit, start in zip(index.units, index.starts, strict=True):
        low = max(raw_range.start, start) - start
        high = min(raw_range.stop, start + unit.chars) - start
        if low >= high or unit.page is None:
            continue
        boxes = unit.box
        for line in _lines(boxes, unit.chars):
            picked = range(max(low, line.start), min(high, line.stop))
            if not picked:
                continue
            rects = [r for r in (_rect_at(boxes, char) for char in picked) if r is not None]
            words = {unit.word[char] for char in picked if unit.origin[char] == _OCR}
            rects += [
                r
                for r in (
                    _rect_at(boxes, char) for char in line if unit.origin[char] == _OCR and unit.word[char] in words
                )
                if r is not None
            ]
            rect = _union(rects)
            if rect[2] <= rect[0] or rect[3] <= rect[1]:
                rect = _widen(rect, boxes, line, picked)
            areas.append(Area(unit.page, rect))
    return areas


def to_display(rect: Rect, page: PageInfo, dpi: float) -> Rect:
    """The box in the rotated page image: rect times the rotation matrix times dpi/72."""
    if not math.isfinite(dpi) or dpi <= 0:
        msg = "dpi out of range"
        raise ValueError(msg)
    if not all(math.isfinite(v) for v in rect):
        msg = "box is not finite"
        raise ValueError(msg)
    a, b, c, d, e, f = page.matrix
    x0, y0, x1, y1 = rect
    corners = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    xs = [a * x + c * y + e for x, y in corners]
    ys = [b * x + d * y + f for x, y in corners]
    scale = dpi / 72
    return (min(xs) * scale, min(ys) * scale, max(xs) * scale, max(ys) * scale)


def display_fraction(rect: Rect, page: PageInfo) -> tuple[tuple[int, int, int, int], bool]:
    """The box as share 0 to RECT_SCALE of the displayed page, rounded outwards and clamped.

    The second value is True when the box reached beyond the page.
    """
    shown = to_display(rect, page, 72)
    sheet = to_display((0.0, 0.0, page.width_pt, page.height_pt), page, 72)
    width = sheet[2] - sheet[0]
    height = sheet[3] - sheet[1]
    raw = (
        math.floor((shown[0] - sheet[0]) * RECT_SCALE / width),
        math.floor((shown[1] - sheet[1]) * RECT_SCALE / height),
        math.ceil((shown[2] - sheet[0]) * RECT_SCALE / width),
        math.ceil((shown[3] - sheet[1]) * RECT_SCALE / height),
    )
    x0, y0, x1, y1 = (min(max(v, 0), RECT_SCALE) for v in raw)
    return (x0, y0, x1, y1), (x0, y0, x1, y1) != raw
