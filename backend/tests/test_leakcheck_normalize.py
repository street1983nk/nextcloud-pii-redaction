"""The checker's own normalisation with its map back to the raw text (plan 05-05).

Every expected text and every expected index is written out by hand. The second
implementation in index/normalize.py is never asked for a value: the two may
differ, and the zoo decides which one is right (05-RESEARCH.md, pattern 2).
"""

import ast
import itertools
import time

import pytest

from pii_redaction_backend.leakcheck import normalize as module
from pii_redaction_backend.leakcheck.normalize import NormalizedText, normalize, raw_slice

SHY = "\u00ad"
# What the plan names, then what index/normalize.py drops as well, then marks a
# reader does not see either: direction marks, a word joiner, a variation selector.
INVISIBLE = (
    SHY,
    "\u200b",
    "\u200c",
    "\u200d",
    "\ufeff",
    "\u2060",
    "\u200e",
    "\u202c",
    "\u034f",
    "\ufe0f",
    "\x00",
    "\ufffe",
)
SPACES = ("\u00a0", "\u202f", "\u2007", "\t")


def test_precomposed_and_decomposed_umlaut_give_the_same_text() -> None:
    one = normalize("M\u00fcller")
    two = normalize("Mu\u0308ller")
    assert one.text == two.text == "M\u00fcller"
    assert one.offsets == (0, 1, 2, 3, 4, 5)
    # u stands at 1, its mark at 2, so the first l stands at 3.
    assert two.offsets == (0, 1, 3, 4, 5, 6)


def test_ligature_becomes_two_characters_of_one_raw_index() -> None:
    norm = normalize("Gra\ufb01k")
    assert norm.text == "Grafik"
    assert norm.offsets == (0, 1, 2, 3, 3, 4)


@pytest.mark.parametrize("char", INVISIBLE, ids=lambda char: f"U+{ord(char):04X}")
def test_invisible_character_drops_and_no_index_points_to_it(char: str) -> None:
    norm = normalize(f"Mus{char}ter")
    assert norm.text == "Muster"
    assert norm.offsets == (0, 1, 2, 4, 5, 6)


def test_a_mark_behind_an_invisible_character_still_composes() -> None:
    norm = normalize("Mu\u200b\u0308ller")
    assert norm.text == "M\u00fcller"
    assert norm.offsets == (0, 1, 4, 5, 6, 7)


@pytest.mark.parametrize("space", SPACES, ids=lambda char: f"U+{ord(char):04X}")
def test_every_space_becomes_the_plain_one(space: str) -> None:
    norm = normalize(f"Max{space}Muster")
    assert norm.text == "Max Muster"
    assert norm.offsets == tuple(range(10))


@pytest.mark.parametrize(
    ("raw", "first_l"),
    [
        ("M\u00fcl-\nler", 5),
        ("M\u00fcl-\r\nler", 6),
        ("M\u00fcl- \n  ler", 8),
        ("M\u00fcl\u00ad\nler", 5),
        ("M\u00fcl\u2010\nler", 5),
        ("M\u00fcl\u2011\u2028ler", 5),
        ("M\u00fcl-\x0cler", 5),
        # What PDFium 159.0.8149.0 puts for a hyphen at a line end: no break at all.
        ("M\u00fcl\ufffeler", 4),
    ],
)
def test_hyphen_at_a_line_end_joins_the_word(raw: str, first_l: int) -> None:
    norm = normalize(raw)
    assert norm.text == "M\u00fcller"
    assert norm.offsets == (0, 1, 2, first_l, first_l + 1, first_l + 2)
    assert raw[first_l] == "l"


@pytest.mark.parametrize(
    ("raw", "text"),
    [
        # A hyphen inside a line stays.
        ("M\u00fcller-L\u00fcdenscheidt", "M\u00fcller-L\u00fcdenscheidt"),
        # A dash with a space before it is a dash, not a hyphenation.
        ("Teil -\nzwei", "Teil - zwei"),
        # Nothing follows, so there is nothing to join.
        ("Ende-\n", "Ende- "),
        ("a--\nb", "a-b"),
    ],
)
def test_other_hyphens_stay(raw: str, text: str) -> None:
    assert normalize(raw).text == text


def test_the_non_breaking_hyphen_of_word_reads_as_a_hyphen() -> None:
    assert normalize("Kai\u2011Uwe").text == normalize("Kai\u2010Uwe").text == "Kai-Uwe"


def test_a_run_of_space_becomes_one_and_points_to_its_first_character() -> None:
    norm = normalize("Max  \t\n Muster")
    assert norm.text == "Max Muster"
    assert norm.offsets == (0, 1, 2, 3, 8, 9, 10, 11, 12, 13)


def test_a_line_break_between_two_names_reads_as_one_space() -> None:
    assert normalize("Max\r\nMuster").text == "Max Muster"


def test_an_invisible_character_does_not_split_a_run_of_space() -> None:
    norm = normalize("a \u200b b")
    assert norm.text == "a b"
    assert norm.offsets == (0, 1, 4)


def test_empty_input_gives_empty_text_and_an_empty_map() -> None:
    norm = normalize("")
    assert norm == NormalizedText("", ())


def test_the_line_break_of_pdfium_is_found_and_leads_back_to_both_lines() -> None:
    """encodings_break of the small files (plan 05-03), read by PDFium 159.0.8149.0 on 2026-12-30."""
    raw = "x PIIKANARIE7Q4XZ9LEUM\ufffeBRUCH y"
    norm = normalize(raw)
    start = norm.text.index("PIIKANARIE7Q4XZ9LEUMBRUCH")
    assert raw_slice(norm, start, start + 25) == (2, 28)
    # M stands before the mark and B behind it, so the box of each comes from its own line.
    assert [raw[at] for at in norm.offsets[start + 19 : start + 21]] == ["M", "B"]
    assert norm.offsets[start + 20] - norm.offsets[start + 19] == 2


def test_only_invisible_input_gives_empty_text() -> None:
    assert normalize("\u00ad\u200b\n".strip()).text == ""


# Fixed strings, no random data, so that a failure can be repeated.
RAW_STRINGS = (
    "",
    " ",
    "\n",
    "-",
    "-\n",
    "\u00ad",
    "\u0308",
    "Max Muster",
    "Mu\u0308ller",
    "M\u00fcller-\nL\u00fcdenscheidt",
    "Stra\u00dfe\u00a012",
    "O\ufb03ce und Gra\ufb01k",
    "Mus\u00adter\u200bmann",
    "  f\u00fchrend und folgend  ",
    "a\u00ad\u0301b\u200b\u0308",
    "\u00bd Liter \u2026 \u2122",
    "IBAN DE89\u202f3704\u202f0044",
    "Zeile eins\r\nZeile zwei\r\n\r\nZeile vier",
    "\ufeffAnfang\u2028Ende\u2029",
    "\u00a8uber \u00b4e",
    "\uff2d\uff35\uff33\uff34\uff25\uff32",
    "-\u00ad-\u00ad\n-",
    "\ud800 allein",
    "\u0308\u0308 \u0308",
    "Tren-\u200b\n\u200bnung",
)


@pytest.mark.parametrize("raw", RAW_STRINGS, ids=range(len(RAW_STRINGS)))
def test_map_has_one_rising_index_inside_the_raw_text_per_character(raw: str) -> None:
    norm = normalize(raw)
    assert len(norm.text) == len(norm.offsets)
    assert all(a <= b for a, b in itertools.pairwise(norm.offsets))
    assert all(0 <= at <= len(raw) - 1 for at in norm.offsets)


@pytest.mark.parametrize("raw", RAW_STRINGS, ids=range(len(RAW_STRINGS)))
def test_no_invisible_character_and_no_double_space_survives(raw: str) -> None:
    text = normalize(raw).text
    assert not set(INVISIBLE) & set(text)
    assert "  " not in text
    assert not set("\u00a0\u202f\n\r\t\u2028") & set(text)


def test_raw_strings_are_enough_and_differ() -> None:
    assert len(set(RAW_STRINGS)) == len(RAW_STRINGS) >= 20


def test_raw_slice_leads_from_a_hit_back_to_the_raw_characters() -> None:
    raw = "Herr Mus\u00adter\u200bmann kam"
    norm = normalize(raw)
    start = norm.text.index("Mustermann")
    assert raw_slice(norm, start, start + 10) == (5, 17)
    assert raw[5:17] == "Mus\u00adter\u200bmann"


def test_raw_slice_of_half_a_ligature_is_the_whole_raw_character() -> None:
    norm = normalize("Gra\ufb01k")
    assert raw_slice(norm, 3, 4) == raw_slice(norm, 4, 5) == raw_slice(norm, 3, 5) == (3, 4)


def test_raw_slice_does_not_reach_into_the_space_behind_the_hit() -> None:
    norm = normalize("Max   Muster")
    assert raw_slice(norm, 0, 3) == (0, 3)


@pytest.mark.parametrize(("start", "end"), [(1, 1), (2, 1), (-1, 2), (0, 4)])
def test_raw_slice_refuses_a_span_outside_the_text(start: int, end: int) -> None:
    norm = normalize("abc")
    with pytest.raises(ValueError, match="span"):
        raw_slice(norm, start, end)


@pytest.mark.parametrize("offsets", [(0,), (1, 0), (-1, 0), (0, 1, 2)])
def test_a_map_that_does_not_fit_its_text_cannot_be_built(offsets: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="map"):
        NormalizedText("ab", offsets)


def test_the_text_is_not_part_of_the_repr() -> None:
    assert "Muster" not in repr(normalize("Muster"))


@pytest.mark.parametrize(
    "raw", ["a" + "\u00ad" * 200_000, "a" + "\u0301\u0323" * 100_000, "-" + " " * 200_000], ids=range(3)
)
def test_a_hostile_run_ends_in_linear_time(raw: str) -> None:
    # Quadratic work on these inputs takes minutes, linear work well under a second.
    started = time.perf_counter()
    normalize(raw)
    assert time.perf_counter() - started < 10


def index_imports(source: str) -> list[str]:
    """Every import that reaches the normalisation of the producing side."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [f"{node.module or ''}.{alias.name}" for alias in node.names]
        else:
            continue
        found += [name for name in names if "index" in name.split(".")]
    return found


def test_the_module_imports_nothing_from_index() -> None:
    with open(module.__file__, encoding="utf-8") as handle:
        source = handle.read()
    assert "def normalize" in source
    assert index_imports(source) == []


@pytest.mark.parametrize(
    "line",
    [
        "from pii_redaction_backend.index.normalize import normalize",
        "import pii_redaction_backend.index.normalize",
        "from pii_redaction_backend import index",
        "from ..index import normalize",
        "def f():\n    from pii_redaction_backend.index import normalize",
    ],
)
def test_the_import_scan_sees_a_forged_module(line: str) -> None:
    assert index_imports(line)


def test_the_import_scan_ignores_text() -> None:
    assert index_imports('"""not index.normalize"""\n# from index import normalize\n') == []
