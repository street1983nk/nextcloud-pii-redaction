"""Closed lists, limits and contracts of the position index (plan 03-02).

Pure logic: no process start, no network. Only jailed children read document
text; the server imports nothing from this package except model.

HintType is the one place for the hint words in the backend; the PHP app holds
the same words in php/lib/Model/ (plan 03-08). A hint carries only a word of
the list and numbers, never document text (Pattern 5, D-03-04: everything the
redaction removes later is shown before).
"""

import math
from dataclasses import dataclass
from enum import IntFlag, StrEnum
from typing import Any, Final

# At most this many hints per job; more are merged (plan 03-13).
MAX_HINTS: Final = 200
# A hint rectangle is a share of the displayed page, whole numbers 0 to RECT_SCALE.
RECT_SCALE: Final = 10000
MAX_HINT_COUNT: Final = 10_000_000
# Font size up to and including which a character counts as tiny (owner decision O-03-02 of
# 2026-12-18: 1 pt itself counts, it is the smallest size Word offers).
TINY_PT: Final = 1.0
INDEX_DIR: Final = "index"
HINTS_FILE: Final = "hints.json"
# Whether text read from images becomes the hint image_text_ocr, which the reviewer
# must acknowledge (F2 in 03-TEXTS.md, owner answer "ja" on 2026-12-16). With False
# the word stays in HintType, but plan 03-12 makes no such hint.
OCR_HINT: Final[bool] = True

_ROTATIONS: Final = frozenset((0, 90, 180, 270))
_MATRIX_LEN: Final = 6


class HintType(StrEnum):
    """What the reviewer is told about content the page does not show."""

    OFFPAGE_TEXT = "offpage_text"
    INVISIBLE_TEXT = "invisible_text"
    TRANSPARENT_TEXT = "transparent_text"
    WHITE_TEXT = "white_text"
    COVERED_TEXT = "covered_text"
    TINY_TEXT = "tiny_text"
    HIDDEN_LAYER = "hidden_layer"
    ACTUALTEXT_DIFFERS = "actualtext_differs"
    ANNOTATION_TEXT = "annotation_text"
    FORM_FIELD = "form_field"
    ATTACHMENT = "attachment"
    OLDER_REVISION = "older_revision"
    BOOKMARKS = "bookmarks"
    DOCUMENT_PROPERTIES = "document_properties"
    XMP_METADATA = "xmp_metadata"
    HIDDEN_TEXT = "hidden_text"
    UNUSED_HEADER_FOOTER = "unused_header_footer"
    COMMENTS = "comments"
    TRACKED_CHANGES = "tracked_changes"
    EMBEDDED_OBJECT = "embedded_object"
    ALT_TEXT = "alt_text"
    FIELD_CODE = "field_code"
    HIDDEN_PART = "hidden_part"
    IMAGE_TEXT_OCR = "image_text_ocr"
    IMAGE_TEXT_UNREAD = "image_text_unread"
    OCR_LOW_RESOLUTION = "ocr_low_resolution"


class Origin(StrEnum):
    """Where a character of the index comes from."""

    PAGE = "page"
    ANNOTATION = "annotation"
    WIDGET = "widget"
    ACTUALTEXT = "actualtext"
    GLYPHS = "glyphs"
    OCR = "ocr"
    XML = "xml"


class Visibility(IntFlag):
    """Why a character is not seen; one character can carry several classes."""

    VISIBLE = 0
    OFFPAGE = 1
    INVISIBLE = 2
    TRANSPARENT = 4
    WHITE = 8
    COVERED = 16
    TINY = 32
    HIDDEN_LAYER = 64
    HIDDEN_STYLE = 128
    NOT_DISPLAYED_PART = 256


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _hint_error(what: str) -> ValueError:
    return ValueError(f"hint {what}")


@dataclass(frozen=True, slots=True)
class Hint:
    """One hint: a word of the closed list, an optional place and a count."""

    type: HintType
    page: int | None
    rect: tuple[int, int, int, int] | None
    count: int

    def __post_init__(self) -> None:
        if not isinstance(self.type, HintType):
            raise _hint_error("type outside the closed list")
        if self.page is not None and (not _is_int(self.page) or self.page < 1):
            raise _hint_error("page out of range")
        if self.rect is not None:
            self._check_rect(self.rect)
        if not _is_int(self.count) or not 1 <= self.count <= MAX_HINT_COUNT:
            raise _hint_error("count out of range")

    def _check_rect(self, rect: object) -> None:
        if self.page is None:
            raise _hint_error("rect without page")
        if not isinstance(rect, tuple) or len(rect) != 4 or not all(_is_int(v) for v in rect):
            raise _hint_error("rect is not four whole numbers")
        x0, y0, x1, y1 = rect
        if not all(0 <= v <= RECT_SCALE for v in rect) or x0 > x1 or y0 > y1:
            raise _hint_error("rect out of range")

    def to_answer(self) -> dict[str, Any]:
        """The hint in the shape of the child's answer: exactly type, page, rect, count."""
        return {
            "type": self.type.value,
            "page": self.page,
            "rect": None if self.rect is None else list(self.rect),
            "count": self.count,
        }


@dataclass(frozen=True, slots=True)
class PageInfo:
    """Size and rotation of one page; matrix is the six numbers of the rotation matrix."""

    n: int
    width_pt: float
    height_pt: float
    rotation: int
    matrix: tuple[float, ...]

    def __post_init__(self) -> None:
        if not _is_int(self.n) or self.n < 1:
            msg = "page number out of range"
            raise ValueError(msg)
        for size in (self.width_pt, self.height_pt):
            if not math.isfinite(size) or size <= 0:
                msg = "page size out of range"
                raise ValueError(msg)
        if self.rotation not in _ROTATIONS:
            msg = "page rotation outside 0, 90, 180, 270"
            raise ValueError(msg)
        if len(self.matrix) != _MATRIX_LEN or not all(math.isfinite(v) for v in self.matrix):
            msg = "page matrix is not six finite numbers"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Anchor:
    """Source of a DOCX/ODT character: ZIP part, element number, slot (text, tail, @attr) and offset.

    element is the place of the element in index.office.element_table(root) of
    that part, never a path string: libxml2 numbers a path step per PREFIX
    while every reader selects per namespace URI, so two prefixes on one URI
    make a canonical path resolve to the wrong element (AR-q8v-01, measured
    18.12.2026). A number cannot be resolved wrongly because nothing resolves
    it; the readable label comes from index.office.path_of() at the open tree.
    """

    part: str
    element: int
    slot: str
    offset: int | None
