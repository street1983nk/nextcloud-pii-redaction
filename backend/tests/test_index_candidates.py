"""Candidate list XML paragraph -> preview spans, only prepared (plan 03-07, DOC-01).

The texts here are invented (no canary needed: they are no markers). The
expected spans are checked against the raw preview text with a whitespace
collapse of the standard library re module, not with the views of
candidates.py (Gegenprobe-Regel).
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from pii_redaction_backend.index import candidates as cand
from pii_redaction_backend.index.normalize import join_units

PARAGRAPH = "Die Verwaltungsangelegenheit von Frau Henrike Vollmer wurde am Montag geprüft."
# The preview wraps lines at a space, never inside a word (a split inside a word is the hyphen case).
WRAP = PARAGRAPH.index(" Henrike")
HEADER = "Stadt Musterhausen, Amt für Zentrale Dienste"


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _preview_text(pages: list[str], candidate: Any) -> str:
    """The raw preview text a candidate covers, over a page border if needed."""
    if candidate.preview_first == candidate.preview_last:
        return pages[candidate.preview_first][candidate.preview_start : candidate.preview_end]
    parts = [pages[candidate.preview_first][candidate.preview_start :]]
    parts += pages[candidate.preview_first + 1 : candidate.preview_last]
    parts.append(pages[candidate.preview_last][: candidate.preview_end])
    return "\n".join(parts)


def _only(result: Any, unit: int = 0) -> Any:
    found = [paragraph for paragraph in result.paragraphs if paragraph.unit == unit]
    assert len(found) == 1
    return found[0]


def test_a_paragraph_found_once_gives_one_exact_candidate() -> None:
    pages = [f"Vorwort\n{PARAGRAPH[:WRAP]}\n{PARAGRAPH[WRAP + 1 :]}\nSeite 1"]
    result = cand.candidates([f"{PARAGRAPH}\n"], join_units(pages))
    paragraph = _only(result)
    assert (paragraph.start, paragraph.end) == (0, len(PARAGRAPH))
    assert len(paragraph.candidates) == 1
    candidate = paragraph.candidates[0]
    assert candidate.quality == 1.0
    assert _collapse(_preview_text(pages, candidate)) == _collapse(PARAGRAPH)
    assert result.unmatched == 0


def test_a_header_on_three_pages_gives_three_candidates() -> None:
    pages = [f"{HEADER}\nText der Seite {n}" for n in range(1, 4)]
    result = cand.candidates(["Haupttext ohne Gegenstück\n", f"{HEADER}\n"], join_units(pages))
    header = _only(result, unit=1)
    assert [c.preview_first for c in header.candidates] == [0, 1, 2]
    assert all(c.quality == 1.0 for c in header.candidates)
    for candidate in header.candidates:
        assert _collapse(_preview_text(pages, candidate)) == _collapse(HEADER)


def test_a_hyphenated_paragraph_gives_a_candidate_of_quality_point_nine() -> None:
    pages = ["Die Verwaltungsangelegen-\nheit von Frau Henrike Vollmer wurde am Montag geprüft."]
    result = cand.candidates([PARAGRAPH], join_units(pages))
    paragraph = _only(result)
    assert [c.quality for c in paragraph.candidates] == [0.9]
    covered = _preview_text(pages, paragraph.candidates[0])
    assert _collapse(covered.replace("-\n", "")) == _collapse(PARAGRAPH)


def test_a_hard_hyphen_at_a_line_end_stays_and_matches() -> None:
    text = "Ansprechperson ist Frau Müller-Lüdenscheidt aus dem Bauamt."
    pages = ["Ansprechperson ist Frau Müller-\nLüdenscheidt aus dem Bauamt."]
    paragraph = _only(cand.candidates([text], join_units(pages)))
    assert [c.quality for c in paragraph.candidates] == [0.9]


def test_an_exact_hit_is_not_listed_twice_as_hyphenated() -> None:
    pages = [PARAGRAPH]
    paragraph = _only(cand.candidates([PARAGRAPH], join_units(pages)))
    assert [c.quality for c in paragraph.candidates] == [1.0]


def test_a_comment_missing_in_the_preview_has_no_candidate_and_counts_unmatched() -> None:
    comment = "Bitte Rücksprache mit Herrn Jasper Quandtmeyer halten."
    result = cand.candidates([f"{PARAGRAPH}\n", f"{comment}\n"], join_units([PARAGRAPH]))
    assert _only(result, unit=1).candidates == ()
    assert result.unmatched == 1


def test_short_paragraphs_get_no_candidates_and_count_too_short() -> None:
    result = cand.candidates(["Ja\nAbc\n", f"{PARAGRAPH}\n"], join_units(["Ja Abc " + PARAGRAPH]))
    assert result.too_short == 2
    assert result.unmatched == 0
    assert all(not p.candidates for p in result.paragraphs if p.unit == 0)


def test_empty_and_blank_lines_are_no_paragraphs() -> None:
    result = cand.candidates(["\n\n   \n"], join_units(["x"]))
    assert result.paragraphs == []
    assert (result.unmatched, result.too_short) == (0, 0)


def test_a_paragraph_over_a_page_border_spans_two_preview_units() -> None:
    pages = [f"Seite eins {PARAGRAPH[:WRAP]}", f"{PARAGRAPH[WRAP + 1 :]} Seite zwei"]
    paragraph = _only(cand.candidates([PARAGRAPH], join_units(pages)))
    assert len(paragraph.candidates) == 1
    candidate = paragraph.candidates[0]
    assert (candidate.preview_first, candidate.preview_last) == (0, 1)
    assert _collapse(_preview_text(pages, candidate)) == _collapse(PARAGRAPH)


def test_case_and_normalisation_do_not_hide_a_candidate() -> None:
    preview = "DIE VERWALTUNGSANGELEGENHEIT VON FRAU HENRIKE\u00a0VOLLMER WURDE AM MONTAG GEPRÜFT."
    paragraph = _only(cand.candidates([PARAGRAPH], join_units([preview])))
    assert [c.quality for c in paragraph.candidates] == [1.0]


def test_too_many_hits_are_no_material_and_count_ambiguous() -> None:
    line = "Wiederkehrende Zeile"
    pages = ["\n".join([line] * (cand.MAX_CANDIDATES + 1))]
    result = cand.candidates([line], join_units(pages))
    assert _only(result).candidates == ()
    assert result.ambiguous == 1
    assert result.unmatched == 0


def test_write_candidates_writes_only_numbers(tmp_path: Path) -> None:
    pages = [
        f"{HEADER}\nText",
        f"{HEADER}\nMehr",
        "Die Verwaltungsangelegen-\nheit von Frau Henrike Vollmer wurde am Montag geprüft.",
    ]
    result = cand.candidates([f"{HEADER}\n{PARAGRAPH}\nKommentar ohne Vorschau\nJa\n"], join_units(pages))
    cand.write_candidates(tmp_path, result)
    raw = (tmp_path / cand.CANDIDATES_FILE).read_text(encoding="ascii")
    data = json.loads(raw)
    assert set(data) == {"paragraphs", "unmatched", "too_short", "ambiguous"}

    def numbers_only(value: Any) -> bool:
        if isinstance(value, list):
            return all(numbers_only(item) for item in value)
        return isinstance(value, int | float) and not isinstance(value, bool)

    assert all(numbers_only(data[key]) for key in data)
    assert "Henrike" not in raw
    assert data["unmatched"] == 1
    assert data["too_short"] == 1
    qualities = sorted(c[4] for p in data["paragraphs"] for c in p[3])
    assert qualities == [0.9, 1.0, 1.0]


def test_write_candidates_refuses_to_overwrite(tmp_path: Path) -> None:
    result = cand.candidates([PARAGRAPH], join_units([PARAGRAPH]))
    cand.write_candidates(tmp_path, result)
    with pytest.raises(FileExistsError):
        cand.write_candidates(tmp_path, result)


def test_the_module_says_it_is_material_for_phase_7() -> None:
    source = Path(cand.__file__).read_text(encoding="utf-8")
    assert "Phase 7" in source
    assert "normalize" in source
