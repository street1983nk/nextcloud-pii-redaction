"""Normalisation with a map back to the raw characters (plan 03-02, DOC-02).

The expected values are written out by hand from the Unicode tables, never
computed with the code under test (rule: the counter check never uses the
pattern of the implementation).
"""

import itertools
import random

import pytest

from pii_redaction_backend.index.normalize import casefold_view, join_units, normalize, raw_span, search

SHY = "\u00ad"
ZERO_WIDTH = ("\u200b", "\u200c", "\u200d", "\u2060", "\ufeff")
DROPPED = frozenset((SHY, *ZERO_WIDTH))
SPACES = ("\u00a0", "\u202f", "\u2007")


def test_ligature_expands_and_points_to_one_raw_char() -> None:
    text, groups = normalize("O\ufb03ce")
    assert text == "Office"
    assert groups == [(0, 1), (1, 2), (1, 2), (1, 2), (2, 3), (3, 4)]


def test_ligature_fi() -> None:
    text, groups = normalize("O\ufb01ce")
    assert text == "Oice".replace("i", "fi")
    assert groups[1] == (1, 2)
    assert groups[2] == (1, 2)


def test_soft_hyphens_drop_and_the_span_keeps_them() -> None:
    raw = f"Mus{SHY}ter{SHY}mann"
    text, groups = normalize(raw)
    assert text == "Mustermann"
    assert len(raw) == 12
    assert raw_span(groups, 0, len(text)) == range(12)
    # A span that starts and ends around the second hyphen still covers it.
    span = raw_span(groups, 4, 7)
    assert raw[span.start : span.stop] == f"er{SHY}m"


def test_no_break_spaces_become_space_one_to_one() -> None:
    for space in SPACES:
        text, groups = normalize(f"Herr{space}Max")
        assert text == "Herr Max"
        assert groups == [(i, i + 1) for i in range(8)]


@pytest.mark.parametrize("char", ZERO_WIDTH)
def test_zero_width_inside_a_name_drops_and_stays_in_span(char: str) -> None:
    raw = f"Max{char}Muster"
    text, groups = normalize(raw)
    assert text == "MaxMuster"
    assert raw_span(groups, 0, 9) == range(10)
    assert raw_span(groups, 2, 4) == range(2, 5)


def test_combining_accent_stays_one_group_and_composes() -> None:
    raw = "Rene\u0301"
    text, groups = normalize(raw)
    assert text == "Ren\u00e9"
    assert groups == [(0, 1), (1, 2), (2, 3), (3, 5)]


def test_dropped_char_never_reaches_the_stream_even_before_a_combining_char() -> None:
    text, groups = normalize(f"a{SHY}\u0301b\u200b\u0308")
    assert not DROPPED & set(text)
    assert len(text) == len(groups)


def test_hard_hyphen_at_line_end_stays() -> None:
    stream = join_units(["M\u00fcller-", "L\u00fcdenscheidt"])
    assert stream.text == "M\u00fcller-\nL\u00fcdenscheidt"


def test_join_units_separator_has_an_empty_group_at_the_border() -> None:
    stream = join_units(["Zeile eins", "Zeile zwei"])
    assert stream.text == "Zeile eins\nZeile zwei"
    assert stream.groups[10] == (10, 10)
    assert stream.groups[9] == (9, 10)
    assert stream.groups[11] == (10, 11)
    assert stream.unit_starts == [0, 10]
    assert len(stream.groups) == len(stream.text)
    # Across the border: raw indices of both sides without a gap.
    assert raw_span(stream.groups, 6, 16) == range(6, 15)


def test_join_units_counts_raw_indices_through_with_dropped_chars() -> None:
    stream = join_units([f"a{SHY}b", "c"])
    assert stream.text == "ab\nc"
    assert stream.unit_starts == [0, 3]
    assert stream.groups == [(0, 1), (2, 3), (3, 3), (3, 4)]


def test_join_units_empty_unit() -> None:
    stream = join_units(["", "x"])
    assert stream.text == "\nx"
    assert stream.unit_starts == [0, 0]
    assert stream.groups == [(0, 0), (0, 1)]


def test_raw_span_rejects_an_empty_or_reversed_span() -> None:
    _, groups = normalize("abc")
    with pytest.raises(ValueError, match="span"):
        raw_span(groups, 1, 1)
    with pytest.raises(ValueError, match="span"):
        raw_span(groups, 2, 1)
    with pytest.raises(ValueError, match="span"):
        raw_span(groups, 0, 4)


def test_casefold_view_maps_sharp_s() -> None:
    folded, fmap = casefold_view("STRASSE Stra\u00dfe")
    assert folded == "strasse strasse"
    assert len(fmap) == len(folded)
    # "Straße": S=8 t=9 r=10 a=11 ß=12 e=13; both s of ß point to 12.
    assert fmap[8:] == [8, 9, 10, 11, 12, 12, 13]
    assert fmap[:8] == list(range(8))
    query = "stra\u00dfe".casefold()
    assert query == "strasse"
    second = folded.index(query, 1)
    assert second == 8
    assert fmap[second] == 8
    assert fmap[second + len(query) - 1] == 13


def test_search_finds_a_name_through_soft_hyphen_and_case() -> None:
    raw_one = f"Herr MUS{SHY}TER{SHY}MANN kam."
    stream = join_units([raw_one, "Frau Mustermann"])
    hits = search(stream, "mustermann")
    assert len(hits) == 2
    first, second = hits
    assert raw_one[first.start : first.stop] == f"MUS{SHY}TER{SHY}MANN"
    assert second == range(len(raw_one) + 5, len(raw_one) + 15)


def test_search_with_sharp_s_in_text_and_query() -> None:
    raw = "Gro\u00dfe Stra\u00dfe, GROSSE STRASSE"
    stream = join_units([raw])
    hits = search(stream, "STRASSE")
    assert [raw[h.start : h.stop] for h in hits] == ["Stra\u00dfe", "STRASSE"]
    hits = search(stream, "stra\u00dfe")
    assert len(hits) == 2


def test_search_through_ligature_and_zero_width() -> None:
    raw = "Die O\ufb03ce von Max\u200bMuster"
    stream = join_units([raw])
    office = search(stream, "office")
    assert [raw[h.start : h.stop] for h in office] == ["O\ufb03ce"]
    name = search(stream, "maxmuster")
    assert [raw[h.start : h.stop] for h in name] == ["Max\u200bMuster"]


def test_search_query_is_normalized_the_same_way() -> None:
    stream = join_units(["Herr Max Muster"])
    assert search(stream, "Herr\u00a0Max") == [range(0, 8)]
    assert search(stream, f"Mus{SHY}ter") == [range(9, 15)]


def test_search_yields_nothing_for_a_query_that_only_drops() -> None:
    stream = join_units([f"a{SHY}b"])
    assert search(stream, SHY) == []
    assert search(stream, "") == []
    assert search(stream, "\u200b\u2060") == []


def test_search_does_not_join_across_units() -> None:
    stream = join_units(["Max", "Muster"])
    assert search(stream, "maxmuster") == []
    assert search(stream, "muster") == [range(3, 9)]


def test_search_hits_do_not_overlap() -> None:
    stream = join_units(["aaaa"])
    assert search(stream, "aa") == [range(0, 2), range(2, 4)]


def test_search_finds_only_real_hits() -> None:
    raw = f"Anna Ann{SHY}a Anja"
    stream = join_units([raw])
    assert [raw[h.start : h.stop] for h in search(stream, "anna")] == ["Anna", f"Ann{SHY}a"]


ALPHABET = (
    "abcxyzABCXYZ"
    "\u00e4\u00f6\u00fc\u00c4\u00d6\u00dc\u00df"
    "\u00ad\u200b\u200c\u200d\u2060\ufeff"
    "\u00a0\u202f\u2007"
    "\ufb00\ufb01\ufb02\ufb03\ufb04\ufb05\ufb06"
    "\u0301\u0308\u0327\u030a"
    " -\n"
)
COMBINING = frozenset("\u0301\u0308\u0327\u030a")


def _random_strings(count: int, seed: int) -> list[str]:
    rng = random.Random(seed)  # noqa: S311 - fixed test strings, no secret
    return ["".join(rng.choice(ALPHABET) for _ in range(rng.randint(0, 40))) for _ in range(count)]


def test_property_normalize_map() -> None:
    for raw in _random_strings(500, 20261216):
        text, groups = normalize(raw)
        # (a) one group per output character
        assert len(groups) == len(text)
        # (b) groups do not fall
        for before, after in itertools.pairwise(groups):
            assert before[0] <= after[0]
            assert before[1] <= after[1]
        # (c) every span lies inside the raw string
        for start in range(len(text)):
            for end in range(start + 1, len(text) + 1):
                span = raw_span(groups, start, end)
                assert 0 <= span.start < span.stop <= len(raw)
        # (d) every raw character that does not drop is covered by a group
        covered: set[int] = set()
        for start, end in groups:
            covered.update(range(start, end))
        kept = {i for i, ch in enumerate(raw) if ch not in DROPPED}
        assert kept <= covered
        # no dropped or no-break character reaches the stream
        assert not (DROPPED | set(SPACES)) & set(text)


def test_property_span_covers_dropped_chars_inside() -> None:
    for raw in _random_strings(500, 4711):
        text, groups = normalize(raw)
        if not text:
            continue
        span = raw_span(groups, 0, len(text))
        first_kept = min(start for start, _ in groups)
        last_kept = max(end for _, end in groups)
        assert span == range(first_kept, last_kept)
        inner_dropped = [i for i in range(first_kept, last_kept) if raw[i] in DROPPED]
        assert all(i in span for i in inner_dropped)


def test_property_search_maps_back_to_the_raw_text() -> None:
    rng = random.Random(1983)  # noqa: S311 - fixed test strings, no secret
    for raw in _random_strings(200, 77):
        units = [raw, "".join(rng.choice("abc\u00ad") for _ in range(10))]
        stream = join_units(units)
        assert len(stream.groups) == len(stream.text)
        assert stream.unit_starts == [0, len(raw)]
        total = len(raw) + len(units[1])
        for hit in search(stream, "ab"):
            assert 0 <= hit.start < hit.stop <= total
            joined = "".join(units)
            kept = [ch for ch in joined[hit.start : hit.stop] if ch not in DROPPED and ch not in COMBINING]
            assert "".join(kept).casefold() == "ab"
