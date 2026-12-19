"""PDF path of the position index (plan 03-09, DOC-01 to DOC-04).

Only jailed children call this; no process start, no network, no logging, no
output. Every flag below rests on a measurement with PyMuPDF 2.1 / MuPDF
1.28.6 (03-RESEARCH.md, "Gemessen in dieser Sitzung", and the fixtures of
plan 03-01):

- Text is read with rawdict, TEXTFLAGS_RAWDICT (ligatures and white space
  kept, no dehyphenation: the 1:1 map of character to box stays) and always
  clip=INFINITE_RECT(). Without the clip, text outside the CropBox is missing
  silently; switching TEXT_MEDIABOX_CLIP off is not enough (Pitfall 1).
- Text inside the MediaBox but outside a shifted CropBox is missing EVEN with
  INFINITE_RECT() (measured in 03-01, case pdf_offpage_cropbox). It is read
  from an in-memory copy whose pages have the CropBox set to the MediaBox; the
  boxes of the copy are moved back by the difference of the two CropBox
  corners, so they stand in the space of the original page (above the page,
  y < 0, in that case). The painting log of the original page sees the same
  text at the same place (test_the_cropbox_copy_matches_the_place_of_the_page_painting).
- Boxes stay unrotated and relative to the CropBox; PageInfo carries the
  unrotated CropBox sizes and page.rotation_matrix, the rotation is applied in
  geometry.to_display only (Pitfall 2).
- Painted text of a switched off optional content group is missing in rawdict
  and bboxlog, and set_layer has no effect (Pitfall 3). A second in-memory copy
  has /OCProperties of the catalog set to null (also covering an OCMD whose
  group is missing from /Order); characters found only there carry
  HIDDEN_LAYER.
- Text of an off group that MuPDF does not paint anyway (render mode 3) stands
  in rawdict in spite of the group, so the copy above finds nothing new for it.
  get_texttrace does name the group of such a span, and _layer_keys marks those
  characters by their origin (O-03-01 of 2026-12-18).
- Runs are compared as multisets of (character, box within MATCH_PT), never
  by text alone, so a visible name and the same name in a layer stay two.
- A second run with TEXT_IGNORE_ACTUALTEXT gives the painted glyphs; with the
  default flags MuPDF gives the /ActualText instead (Pitfall 5). Both stay in
  the index: characters only in the default run get Origin.ACTUALTEXT,
  characters only in the glyph run Origin.GLYPHS.
- Characters appended from a later run form their own lines, each closed by a
  line border without box, so they never merge with a line of the main run
  (03-05: the NaN border ends an area).

Visibility per character (Pattern 4, the bits combine):
- OFFPAGE: the box does not meet the unrotated CropBox rectangle.
- INVISIBLE: alpha 0 and not FILLED, or alpha 0 with CLIPPED. Measured: render
  mode 3 gives char_flags 0, render mode 7 gives FILLED|CLIPPED (80), so the
  rule of the research text (no FILLED) alone would call mode 7 transparent.
- TRANSPARENT: alpha 0, FILLED and not CLIPPED (/ca 0 gives char_flags 16).
- WHITE: every colour channel at least WHITE_LEVEL and no fill painted before
  the text under the centre of the box, from page.get_bboxlog (painting order
  instead of comparing pixels; the counterpart white on a dark area gives no
  alarm).
- COVERED: a fill painted after the text contains the box (painting order).
  Fills inside a text markup annotation (highlight and the like) do not count:
  they are drawn over the text on purpose and leave it readable.
- TINY: font size at most model.TINY_PT (owner decision O-03-02 of 2026-12-18:
  1 pt counts in, because Word offers it as its smallest size).
- HIDDEN_LAYER: found only with all layers on, or named as a layer of the page
  text while the default configuration switches that group off.

Every bit of a character gives its own hint, so a character that is invisible
and in a switched off layer is told twice (owner decision O-03-01).

Never used: the text search and the word list of the engine, nor dehyphenation (Anti-Patterns).
"""

import math
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any, Final

import pymupdf

from pii_redaction_backend.index.geometry import areas_for_span, display_fraction
from pii_redaction_backend.index.model import MAX_HINT_COUNT, TINY_PT, Hint, HintType, Origin, PageInfo, Visibility
from pii_redaction_backend.index.pdf_meta import pdf_hints
from pii_redaction_backend.index.store import Index, Unit, UnitKind, new_unit

FLAGS: Final = pymupdf.TEXTFLAGS_RAWDICT
GLYPH_FLAGS: Final = FLAGS | pymupdf.TEXT_IGNORE_ACTUALTEXT
LINE: Final = "\n"
# char_flags of MuPDF (FZ_STEXT_FILLED, FZ_STEXT_CLIPPED).
FILLED: Final = 16
CLIPPED: Final = 64
# FZ_STEXT_SYNTHETIC and FZ_STEXT_SYNTHETIC_LARGE: a space MuPDF inserted for a gap.
SYNTHETIC: Final = 4 | 512
WHITE_LEVEL: Final = 0xF0
# Two characters of two runs are the same when every side of the box differs by at most this.
MATCH_PT: Final = 0.5
# Rows of the match pool: a character is looked up in its row and the two next to it.
ROW_PT: Final = 8.0
# A fill must contain the box grown by this to cover it (float noise of the painting log).
COVER_PT: Final = 1.0
# Per hint word and page at most this many rectangles; more are merged into one.
MAX_RECTS: Final = 20
TEXT_ARTS: Final = frozenset({"fill-text", "stroke-text", "ignore-text", "clip-text", "clip-stroke-text"})
PAINT_ARTS: Final = frozenset({"fill-path", "fill-image", "fill-imgmask", "fill-shade"})
# Painting that can hold text only as pixels or outlines: the page is an OCR candidate (Pattern 6, D-03-02).
OCR_ARTS: Final = frozenset({"fill-path", "fill-image", "fill-imgmask"})
REPLACEMENT: Final = "\ufffd"
MARKUP_ANNOTS: Final = frozenset({"Highlight", "Underline", "StrikeOut", "Squiggly"})
# Annotation types whose rectangle does not mark text of their own (links, popups, markup over page text).
NO_TEXT_ANNOTS: Final = MARKUP_ANNOTS | {"Link", "Popup"}

type Box = tuple[float, float, float, float]
# One character of one page: its first code point and its origin (see _key).
type _Key = tuple[str, float, float]


@dataclass(slots=True)
class _Char:
    text: str
    bbox: Box
    origin: Origin
    vis: Visibility
    color: int


@dataclass(frozen=True, slots=True)
class PdfResult:
    """Pages, one unit per page (origin and visibility per character), hints and OCR candidate pages."""

    pages: list[PageInfo]
    units: list[Unit]
    hints: list[Hint]
    ocr_pages: list[int]


# -- reading -------------------------------------------------------------------------------------------


def _span_vis(span: dict[str, Any]) -> Visibility:
    vis = Visibility.VISIBLE
    alpha = int(span.get("alpha", 255))
    flags = int(span.get("char_flags", FILLED))
    if alpha == 0:
        vis |= Visibility.TRANSPARENT if flags & FILLED and not flags & CLIPPED else Visibility.INVISIBLE
    if float(span.get("size", math.inf)) <= TINY_PT:
        vis |= Visibility.TINY
    return vis


def _finite(box: Iterable[float]) -> Box | None:
    x0, y0, x1, y1 = (float(v) for v in box)
    if not all(math.isfinite(v) for v in (x0, y0, x1, y1)):
        return None
    return (x0, y0, x1, y1)


def _accent_advance(span: dict[str, Any], text: str, chars: list[_Char]) -> bool:
    """Whether a character is the space MuPDF made up for the advance of a combining accent.

    Measured on pdf_tounicode: MuPDF gives U+0301 a box of width 0 and puts a synthetic
    space (char_flags FZ_STEXT_SYNTHETIC_LARGE) over the advance of the accent glyph, which
    would split "Jose\u0301phine" into two words. The space is not in the file; its box goes
    to the accent, so the area of the accent keeps its width and nothing is lost for a
    redaction. Limit: a word gap right after a decomposed accent, without a space character,
    joins the two words in the stream.
    """
    return (
        text == " "
        and bool(int(span.get("char_flags", 0)) & SYNTHETIC)
        and bool(chars)
        and unicodedata.combining(chars[-1].text) != 0
    )


def _read(
    page: Any,
    flags: int,
    shift: tuple[float, float] = (0.0, 0.0),
    hidden: frozenset[_Key] = frozenset(),
) -> list[list[_Char]]:
    """The lines of a page as characters; boxes moved by shift into the space of the original page.

    hidden holds the characters of a switched off layer that MuPDF reports anyway
    (see _layer_keys); each of them gets HIDDEN_LAYER on top of its own bits.
    """
    raw = page.get_text("rawdict", flags=flags, clip=pymupdf.INFINITE_RECT())
    dx, dy = shift
    lines: list[list[_Char]] = []
    for block in raw.get("blocks", []):
        for line in block.get("lines", []):
            chars: list[_Char] = []
            for span in line.get("spans", []):
                vis = _span_vis(span)
                color = int(span.get("color", 0))
                for char in span.get("chars", []):
                    box = _finite(char["bbox"])
                    if box is None:
                        # A box MuPDF could not place: keep the character, mark it as not on the page.
                        box, extra = (0.0, 0.0, 0.0, 0.0), Visibility.OFFPAGE
                    else:
                        extra = Visibility.VISIBLE
                    if hidden and _key(char) in hidden:
                        extra |= Visibility.HIDDEN_LAYER
                    moved = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
                    if _accent_advance(span, char["c"], chars):
                        last = chars[-1].bbox
                        chars[-1].bbox = _union(last, moved)
                        continue
                    chars.extend(_Char(code, moved, Origin.PAGE, vis | extra, color) for code in char["c"])
            if chars:
                lines.append(chars)
    return lines


class _Pool:
    """A multiset of characters with their boxes; take() removes one that matches within MATCH_PT."""

    def __init__(self, chars: Iterable[_Char]) -> None:
        self._rows: dict[tuple[str, int], list[Box]] = {}
        for char in chars:
            self._rows.setdefault((char.text, _row(char.bbox)), []).append(char.bbox)

    def take(self, char: _Char) -> bool:
        row = _row(char.bbox)
        for near in (row, row - 1, row + 1):
            boxes = self._rows.get((char.text, near))
            if not boxes:
                continue
            for position, box in enumerate(boxes):
                if all(abs(a - b) <= MATCH_PT for a, b in zip(box, char.bbox, strict=True)):
                    del boxes[position]
                    return True
        return False


def _row(box: Box) -> int:
    return math.floor(box[1] / ROW_PT)


def _flat(lines: list[list[_Char]]) -> list[_Char]:
    return [char for line in lines for char in line]


def _extras(lines: list[list[_Char]], seen: list[_Char]) -> list[list[_Char]]:
    """The characters of lines that seen does not hold, grouped by their line."""
    pool = _Pool(seen)
    out: list[list[_Char]] = []
    for line in lines:
        extra = [char for char in line if not pool.take(char)]
        if extra:
            out.append(extra)
    return out


# -- copies ----------------------------------------------------------------------------------------------


def _copy(document: Any, *, layers_on: bool) -> Any:
    """An in-memory copy with every CropBox set to the MediaBox, optionally with all layers on."""
    first = pymupdf.open("pdf", document.tobytes())
    try:
        if layers_on:
            first.xref_set_key(first.pdf_catalog(), "OCProperties", "null")
        for page in first:
            if page.cropbox != page.mediabox:
                page.set_cropbox(page.mediabox)
        return pymupdf.open("pdf", first.tobytes())
    finally:
        first.close()


def _has_layers(document: Any) -> bool:
    return document.xref_get_key(document.pdf_catalog(), "OCProperties")[0] != "null"


def _crop_shifted(document: Any) -> bool:
    return any(page.cropbox != page.mediabox for page in document)


def _off_layer_names(document: Any) -> frozenset[str]:
    """Names of the optional content groups the default configuration does not show."""
    config = document.get_layer() or {}
    names = {xref: str(item.get("name") or "") for xref, item in document.get_ocgs().items()}
    off = set(config.get("off") or ())
    if str(config.get("basestate", "ON")).upper() == "OFF":
        off |= set(names) - set(config.get("on") or ())
    return frozenset(names[xref] for xref in off if names.get(xref))


def _key(char: dict[str, Any]) -> _Key:
    """A character of one page by its first code point and its origin, rounded to the engine's precision."""
    origin = char.get("origin") or (0.0, 0.0)
    return (str(char["c"])[:1], round(float(origin[0]), 2), round(float(origin[1]), 2))


def _layer_keys(page: Any, names: frozenset[str]) -> frozenset[_Key]:
    """Characters of a switched off layer that the page text holds in spite of the layer.

    Measured on 2026-12-16 and again on 2026-12-18: a switched off group is
    missing from rawdict only as long as its text is painted. Text of render
    mode 3 goes through fz_ignore_text, which does not ask the group, so it
    stands in rawdict without a trace of the layer. get_texttrace names the
    layer of every span (fz_begin_layer), so the characters of an off group are
    named here by their origin and get HIDDEN_LAYER in _read on top of their own
    bits (owner decision O-03-01 of 2026-12-18: one hint per bit).
    """
    keys: set[_Key] = set()
    for span in page.get_texttrace():
        if span.get("layer") not in names:
            continue
        for char in span.get("chars", ()):
            keys.add((chr(int(char[0])), round(float(char[2][0]), 2), round(float(char[2][1]), 2)))
    return frozenset(keys)


# -- painting order --------------------------------------------------------------------------------------


def _meets(a: Box, b: Box) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def _holds_point(rect: Box, x: float, y: float, pad: float = COVER_PT) -> bool:
    return rect[0] - pad <= x <= rect[2] + pad and rect[1] - pad <= y <= rect[3] + pad


def _holds_box(rect: Box, box: Box, pad: float = COVER_PT) -> bool:
    return rect[0] - pad <= box[0] and rect[1] - pad <= box[1] and box[2] <= rect[2] + pad and box[3] <= rect[3] + pad


@dataclass(frozen=True, slots=True)
class _Log:
    texts: list[tuple[int, Box]]
    paints: list[tuple[int, Box]]
    drawn: bool


def _painting_log(page: Any, markup: list[Box]) -> _Log:
    texts: list[tuple[int, Box]] = []
    paints: list[tuple[int, Box]] = []
    drawn = False
    for position, (art, rect) in enumerate(page.get_bboxlog()):
        drawn = drawn or art in OCR_ARTS
        box = _finite(rect)
        if box is None:
            continue
        if art in TEXT_ARTS:
            texts.append((position, box))
        elif art in PAINT_ARTS and not any(_holds_box(mark, box) for mark in markup):
            paints.append((position, box))
    return _Log(texts, paints, drawn)


def _line_box(line: list[_Char]) -> Box:
    return (
        min(c.bbox[0] for c in line),
        min(c.bbox[1] for c in line),
        max(c.bbox[2] for c in line),
        max(c.bbox[3] for c in line),
    )


def _white(color: int) -> bool:
    return all((color >> shift) & 0xFF >= WHITE_LEVEL for shift in (16, 8, 0))


def _paint_order(line: list[_Char], log: _Log) -> None:
    """WHITE and COVERED from the painting order of the page."""
    near = _line_box(line)
    texts = [(i, r) for i, r in log.texts if _meets(r, near)]
    paints = [(i, r) for i, r in log.paints if _meets(r, near)]
    if not paints:
        for char in line:
            if _white(char.color):
                char.vis |= Visibility.WHITE
        return
    for char in line:
        x = (char.bbox[0] + char.bbox[2]) / 2
        y = (char.bbox[1] + char.bbox[3]) / 2
        own = [i for i, r in texts if _holds_point(r, x, y)]
        # Without its own entry (text of a layer, render mode 7) everything counts as painted before.
        at = own[-1] if own else math.inf
        if _white(char.color) and not any(i < at and _holds_point(r, x, y, 0.0) for i, r in paints):
            char.vis |= Visibility.WHITE
        if own and any(i > at and _holds_box(r, char.bbox) for i, r in paints):
            char.vis |= Visibility.COVERED


# -- one page ---------------------------------------------------------------------------------------------


def page_info(number: int, page: Any) -> PageInfo:
    """Unrotated CropBox sizes and the rotation matrix of a page (03-05)."""
    crop = page.cropbox
    return PageInfo(
        n=number,
        width_pt=float(crop.width),
        height_pt=float(crop.height),
        rotation=int(page.rotation),
        matrix=tuple(float(v) for v in page.rotation_matrix),
    )


def _shift(original: Any, copy: Any) -> tuple[float, float]:
    return (float(copy.cropbox.x0 - original.cropbox.x0), float(copy.cropbox.y0 - original.cropbox.y0))


def _annotation_rects(page: Any) -> tuple[list[tuple[Box, Origin]], list[Box]]:
    """Rectangles that give their characters an origin, and the rectangles of text markup."""
    owners: list[tuple[Box, Origin]] = []
    markup: list[Box] = []
    for widget in page.widgets() or []:
        box = _finite(widget.rect)
        if box is not None:
            owners.append((box, Origin.WIDGET))
    for annot in page.annots() or []:
        kind = annot.type[1]
        box = _finite(annot.rect)
        if box is None:
            continue
        if kind in MARKUP_ANNOTS:
            markup.append(box)
        if kind not in NO_TEXT_ANNOTS and kind != "Widget":
            owners.append((box, Origin.ANNOTATION))
    return owners, markup


def _set_origins(lines: list[list[_Char]], owners: list[tuple[Box, Origin]]) -> None:
    for char in (c for line in lines for c in line):
        if char.origin is not Origin.PAGE:
            continue
        x = (char.bbox[0] + char.bbox[2]) / 2
        y = (char.bbox[1] + char.bbox[3]) / 2
        for rect, origin in owners:
            if _holds_point(rect, x, y, 0.0):
                char.origin = origin
                break


def _page_lines(
    page: Any,
    copies: list[tuple[Any, Visibility, bool]],
    number: int,
    off_layers: frozenset[str] = frozenset(),
) -> list[list[_Char]]:
    hidden = _layer_keys(page, off_layers) if off_layers else frozenset()
    main = _read(page, FLAGS, hidden=hidden)
    glyphs = _read(page, GLYPH_FLAGS, hidden=hidden)
    # Default run against the glyph run: what only the default run has is ActualText.
    pool = _Pool(_flat(glyphs))
    for char in _flat(main):
        if not pool.take(char):
            char.origin = Origin.ACTUALTEXT
    lines = main + [[_glyph(c) for c in line] for line in _extras(glyphs, _flat(main))]
    for copy, bits, every_page in copies:
        twin = copy[number]
        if not every_page and page.cropbox == page.mediabox:
            continue
        shift = _shift(page, twin)
        for flags in (FLAGS, GLYPH_FLAGS):
            found = _extras(_read(twin, flags, shift), _flat(lines))
            for line in found:
                for char in line:
                    char.vis |= bits
                    if flags == GLYPH_FLAGS:
                        char.origin = Origin.GLYPHS
            lines += found
    return lines


def _glyph(char: _Char) -> _Char:
    char.origin = Origin.GLYPHS
    return char


def _offpage(lines: list[list[_Char]], info: PageInfo) -> None:
    sheet = (0.0, 0.0, info.width_pt, info.height_pt)
    for char in (c for line in lines for c in line):
        if not _meets(char.bbox, sheet):
            char.vis |= Visibility.OFFPAGE


def _unit(uid: int, number: int, lines: list[list[_Char]]) -> tuple[Unit, list[range]]:
    text: list[str] = []
    boxes: list[Box | None] = []
    origins: list[Origin] = []
    vis: list[int] = []
    spans: list[range] = []
    for line in lines:
        start = len(text)
        for char in line:
            text.append(char.text)
            boxes.append(char.bbox)
            origins.append(char.origin)
            vis.append(int(char.vis))
        spans.append(range(start, len(text)))
        text.append(LINE)
        boxes.append(None)
        origins.append(Origin.PAGE)
        vis.append(0)
    unit = new_unit(uid, UnitKind.PAGE, number, None, "".join(text), boxes=boxes, origins=origins, vis=vis)
    return unit, spans


# -- hints ------------------------------------------------------------------------------------------------

type _Test = Callable[[int, int], bool]


def _bit(flag: Visibility) -> _Test:
    return lambda vis, _origin: bool(vis & flag)


_ACTUAL: Final = frozenset({list(Origin).index(Origin.ACTUALTEXT), list(Origin).index(Origin.GLYPHS)})

PAGE_HINTS: Final[tuple[tuple[HintType, _Test], ...]] = (
    (HintType.OFFPAGE_TEXT, _bit(Visibility.OFFPAGE)),
    (HintType.INVISIBLE_TEXT, _bit(Visibility.INVISIBLE)),
    (HintType.TRANSPARENT_TEXT, _bit(Visibility.TRANSPARENT)),
    (HintType.WHITE_TEXT, _bit(Visibility.WHITE)),
    (HintType.COVERED_TEXT, _bit(Visibility.COVERED)),
    (HintType.TINY_TEXT, _bit(Visibility.TINY)),
    (HintType.HIDDEN_LAYER, _bit(Visibility.HIDDEN_LAYER)),
    (HintType.ACTUALTEXT_DIFFERS, lambda _vis, origin: origin in _ACTUAL),
)


def _runs(spans: list[range], test: Callable[[int], bool]) -> Iterable[range]:
    """Runs of consecutive characters within one line for which test holds."""
    for span in spans:
        start: int | None = None
        for char in [*span, span.stop]:
            hit = char < span.stop and test(char)
            if hit and start is None:
                start = char
            elif not hit and start is not None:
                yield range(start, char)
                start = None


def _page_hints(unit: Unit, info: PageInfo, spans: list[range]) -> list[Hint]:
    index = Index(
        fmt="pdf", source="original", engine={}, pages=(info,), units=(unit,), parts=(), elements=(), slots=()
    )
    hints: list[Hint] = []
    for word, test in PAGE_HINTS:
        for run in _runs(spans, lambda char, test=test: test(unit.vis[char], unit.origin[char])):
            for area in areas_for_span(index, run):
                rect, _clamped = display_fraction(area.rect, info)
                hints.append(Hint(word, info.n, rect, min(len(run), MAX_HINT_COUNT)))
    return hints


def aggregate(hints: Iterable[Hint]) -> list[Hint]:
    """At most MAX_RECTS rectangles per (word, page); beyond that one union rectangle with the summed count.

    Hints without a rectangle of the same (word, page) become one hint with the summed count.
    The order of the first appearance of every (word, page) stays.
    """
    groups: dict[tuple[HintType, int | None, bool], list[Hint]] = {}
    for hint in hints:
        groups.setdefault((hint.type, hint.page, hint.rect is None), []).append(hint)
    out: list[Hint] = []
    for (word, page, bare), group in groups.items():
        total = min(sum(hint.count for hint in group), MAX_HINT_COUNT)
        if bare:
            out.append(Hint(word, page, None, total))
        elif len(group) <= MAX_RECTS:
            out.extend(group)
        else:
            rects = [hint.rect for hint in group if hint.rect is not None]
            union = (
                min(r[0] for r in rects),
                min(r[1] for r in rects),
                max(r[2] for r in rects),
                max(r[3] for r in rects),
            )
            out.append(Hint(word, page, union, total))
    return out


# -- the document -----------------------------------------------------------------------------------------


def pdf_units(document: Any) -> PdfResult:
    """The position index of a PDF: one unit per page, visibility and origin per character, hints."""
    copies: list[tuple[Any, Visibility, bool]] = []
    off_layers: frozenset[str] = frozenset()
    try:
        if _crop_shifted(document):
            copies.append((_copy(document, layers_on=False), Visibility.VISIBLE, False))
        if _has_layers(document):
            copies.append((_copy(document, layers_on=True), Visibility.HIDDEN_LAYER, True))
            off_layers = _off_layer_names(document)
        pages: list[PageInfo] = []
        units: list[Unit] = []
        hints: list[Hint] = []
        ocr_pages: list[int] = []
        for number, page in enumerate(document):
            info = page_info(number + 1, page)
            owners, markup = _annotation_rects(page)
            lines = _page_lines(page, copies, number, off_layers)
            _offpage(lines, info)
            log = _painting_log(page, markup)
            for line in lines:
                _paint_order(line, log)
            _set_origins(lines, owners)
            unit, spans = _unit(number, info.n, lines)
            pages.append(info)
            units.append(unit)
            hints.extend(_page_hints(unit, info, spans))
            if _ocr_candidate(page, log, unit):
                ocr_pages.append(info.n)
        hints.extend(pdf_hints(document, pages))
    finally:
        for copy, _bits, _every in copies:
            copy.close()
    return PdfResult(pages=pages, units=units, hints=aggregate(hints), ocr_pages=ocr_pages)


def _ocr_candidate(page: Any, log: _Log, unit: Unit) -> bool:
    """Pattern 6: an image (XObject or inline), a filled path or glyphs without Unicode (U+FFFD)."""
    return bool(page.get_image_info(xrefs=True)) or log.drawn or REPLACEMENT in unit.text()


def _union(a: Box, b: Box) -> Box:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
