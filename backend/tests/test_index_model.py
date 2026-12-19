"""The closed lists and contracts of the position index (plan 03-02, DOC-03)."""

import re

import pytest

from pii_redaction_backend.index import model
from pii_redaction_backend.index.model import Anchor, Hint, HintType, Origin, PageInfo, Visibility

EXPECTED_HINT_TYPES = (
    "offpage_text",
    "invisible_text",
    "transparent_text",
    "white_text",
    "covered_text",
    "tiny_text",
    "hidden_layer",
    "actualtext_differs",
    "annotation_text",
    "form_field",
    "attachment",
    "older_revision",
    "bookmarks",
    "document_properties",
    "xmp_metadata",
    "hidden_text",
    "unused_header_footer",
    "comments",
    "tracked_changes",
    "embedded_object",
    "alt_text",
    "field_code",
    "hidden_part",
    "image_text_ocr",
    "image_text_unread",
    "ocr_low_resolution",
)

WORD = re.compile(r"^[a-z_]+$")
MAX_WORD = 32


def _word_ok(word: str) -> bool:
    return len(word) <= MAX_WORD and WORD.fullmatch(word) is not None


def test_hint_types_are_the_closed_list_in_order() -> None:
    assert len(EXPECTED_HINT_TYPES) == 26
    assert tuple(member.value for member in HintType) == EXPECTED_HINT_TYPES


def test_every_hint_type_is_a_short_lowercase_word() -> None:
    assert all(_word_ok(member.value) for member in HintType)


def test_word_check_rejects_a_falsified_list() -> None:
    falsified = [*EXPECTED_HINT_TYPES[:-1], "Ocr_low_resolution"]
    assert not all(_word_ok(word) for word in falsified)
    assert not _word_ok("x" * (MAX_WORD + 1))


def test_origins_are_the_closed_list() -> None:
    assert [member.value for member in Origin] == [
        "page",
        "annotation",
        "widget",
        "actualtext",
        "glyphs",
        "ocr",
        "xml",
    ]


def test_visibility_bits() -> None:
    assert Visibility.VISIBLE == 0
    expected = {
        "OFFPAGE": 1,
        "INVISIBLE": 2,
        "TRANSPARENT": 4,
        "WHITE": 8,
        "COVERED": 16,
        "TINY": 32,
        "HIDDEN_LAYER": 64,
        "HIDDEN_STYLE": 128,
        "NOT_DISPLAYED_PART": 256,
    }
    assert {name: int(Visibility[name]) for name in expected} == expected
    both = Visibility.WHITE | Visibility.TINY
    assert Visibility.WHITE in both
    assert Visibility.TINY in both
    assert Visibility.COVERED not in both


def test_limits() -> None:
    assert model.MAX_HINTS == 200
    assert model.RECT_SCALE == 10000
    assert model.MAX_HINT_COUNT == 10_000_000
    assert model.TINY_PT == 1.0
    assert model.INDEX_DIR == "index"
    assert model.HINTS_FILE == "hints.json"


def test_hint_answer_has_exactly_four_keys() -> None:
    hint = Hint(type=HintType.WHITE_TEXT, page=3, rect=(0, 10, 500, 600), count=12)
    answer = hint.to_answer()
    assert answer == {"type": "white_text", "page": 3, "rect": [0, 10, 500, 600], "count": 12}
    assert set(answer) == {"type", "page", "rect", "count"}


def test_hint_without_place() -> None:
    hint = Hint(type=HintType.DOCUMENT_PROPERTIES, page=None, rect=None, count=1)
    assert hint.to_answer() == {"type": "document_properties", "page": None, "rect": None, "count": 1}


def test_hint_with_page_and_no_rect() -> None:
    assert Hint(type=HintType.COMMENTS, page=1, rect=None, count=2).page == 1


@pytest.mark.parametrize(
    ("page", "rect", "count"),
    [
        (None, (0, 0, 1, 1), 1),
        (1, (-1, 0, 1, 1), 1),
        (1, (0, 0, 10001, 1), 1),
        (1, (0, 0, 1, 10001), 1),
        (1, (5, 0, 4, 1), 1),
        (1, (0, 5, 1, 4), 1),
        (1, (0, 0, 1, 1), 0),
        (1, (0, 0, 1, 1), 10_000_001),
        (0, None, 1),
        (True, None, 1),
        (1, None, True),
        (1, (0, 0, 1), 1),
        (1, (0.0, 0, 1, 1), 1),
    ],
)
def test_hint_rejects_out_of_range(page: object, rect: object, count: object) -> None:
    with pytest.raises(ValueError, match="hint"):
        Hint(type=HintType.TINY_TEXT, page=page, rect=rect, count=count)  # type: ignore[arg-type]


def test_hint_rejects_a_word_outside_the_list() -> None:
    with pytest.raises(ValueError, match="hint"):
        Hint(type="image_dropped", page=None, rect=None, count=1)  # type: ignore[arg-type]


def test_hint_is_frozen() -> None:
    hint = Hint(type=HintType.TINY_TEXT, page=None, rect=None, count=1)
    with pytest.raises(AttributeError):
        hint.count = 2  # type: ignore[misc]


def test_page_info_and_anchor() -> None:
    info = PageInfo(n=1, width_pt=595.0, height_pt=842.0, rotation=90, matrix=(0.0, 1.0, -1.0, 0.0, 842.0, 0.0))
    assert info.rotation == 90
    anchor = Anchor(part="word/document.xml", element=7, slot="text", offset=None)
    assert anchor.offset is None
    # The identity of a character is a NUMBER in the element table, never a path string (AR-q8v-01).
    assert anchor.element == 7


@pytest.mark.parametrize(
    ("n", "width", "height", "rotation", "matrix"),
    [
        (0, 595.0, 842.0, 0, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)),
        (1, 0.0, 842.0, 0, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)),
        (1, 595.0, float("nan"), 0, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)),
        (1, 595.0, 842.0, 45, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)),
        (1, 595.0, 842.0, 0, (1.0, 0.0, 0.0, 1.0, 0.0)),
    ],
)
def test_page_info_rejects_bad_values(n: int, width: float, height: float, rotation: int, matrix: tuple) -> None:
    with pytest.raises(ValueError, match="page"):
        PageInfo(n=n, width_pt=width, height_pt=height, rotation=rotation, matrix=matrix)
