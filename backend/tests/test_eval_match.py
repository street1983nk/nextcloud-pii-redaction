"""ci/eval/match.py: normalisation, fuzzy match and the positive control (plan 04-03).

Every recall number of this project rests on one question: does a value of the
gold standard stand in a text or not. The spike answered it with an exact
comparison and was wrong on the *unredacted* original: pypdf and pdfminer read
single glyphs of LibreOffice PDF wrong (a control character instead of the
umlaut), so 81 of 88 secrets were found and 7 looked clean (spike 5.2, pitfall
9). A harness built on that comparison would report recall 100 percent and mean
nothing.

The tests below therefore hold three things at once: the normalisation drops
only what is invisible (diacritics, soft hyphen, zero width) and never a
letter, the fuzzy match carries one deviation up to twelve characters and two
above and stops right there, and the positive control on the original is a duty
before any measurement, with fingerprints in its report instead of the gold
value itself (T-04-06, T-04-08).
"""

import ast
import functools
import hashlib
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import pytest

from tests.conftest import REPO_ROOT

MATCH = REPO_ROOT / "ci" / "eval" / "match.py"
METRICS = REPO_ROOT / "ci" / "eval" / "metrics.py"
#: What the two measuring modules may import: the standard library plus rapidfuzz (plan 04-01).
ALLOWED_IMPORTS = frozenset(
    {
        "collections",
        "dataclasses",
        "functools",
        "hashlib",
        "math",
        "random",
        "statistics",
        "typing",
        "unicodedata",
        "rapidfuzz",
    }
)
#: Nothing of the product and no PDF library: the proof over the file is built in plan 04-07.
FORBIDDEN_IMPORTS = ("pymupdf", "fitz", "pikepdf", "pypdf", "pdfminer", "pii_redaction_backend", "subprocess", "os")


@functools.cache
def match() -> ModuleType:
    """ci/eval/match.py as a module, loaded inside the test (never at import time, plan 02-12)."""
    spec = importlib.util.spec_from_file_location("ci_eval_match", MATCH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True, slots=True)
class Gold:
    """What positive_control needs of a gold span: the literal value, nothing else."""

    text: str


def imported(source: str) -> set[str]:
    """Every top level module name a source imports."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None and node.level == 0:
            names.add(node.module.split(".")[0])
    return names


def fp(value: str) -> str:
    """The fingerprint the module has to use: sha256, the first sixteen hex characters."""
    return hashlib.sha256(value.encode()).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Independence: pure arithmetic, no file, no process, no product code
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", [MATCH, METRICS])
def test_the_measuring_modules_import_nothing_but_the_standard_library_and_rapidfuzz(path: Path) -> None:
    names = imported(path.read_text(encoding="utf-8"))
    assert names <= ALLOWED_IMPORTS, sorted(names - ALLOWED_IMPORTS)
    for forbidden in FORBIDDEN_IMPORTS:
        assert forbidden not in names, forbidden


def test_the_import_check_itself_catches_a_doctored_source() -> None:
    # Positive control for the test above: with pikepdf in the source it has to fire.
    doctored = "import pikepdf\nimport unicodedata\n"
    names = imported(doctored)
    assert "pikepdf" in names
    assert not names <= ALLOWED_IMPORTS


@pytest.mark.parametrize("path", [MATCH, METRICS])
def test_the_measuring_modules_open_no_file_and_start_no_process(path: Path) -> None:
    called = {
        node.func.id
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert not called & {"open", "exec", "eval", "compile", "input"}, sorted(called)


# ---------------------------------------------------------------------------
# normalise
# ---------------------------------------------------------------------------


def test_normalise_keeps_a_plain_value_and_maps_every_character_back() -> None:
    normal = match().normalise("Max Mustermann")
    assert normal.text == "Max Mustermann"
    assert normal.offsets == tuple(range(14))
    assert normal.source_length == 14


def test_normalise_drops_the_diacritic_but_never_the_letter_under_it() -> None:
    # "Mu" plus combining diaeresis is what pdfminer hands back for "Mü".
    assert match().normalise("Mu\u0308ller").text == "Muller"
    assert match().normalise("Müller").text == "Muller"
    assert match().normalise("Lüdenscheidt").text == "Ludenscheidt"


def test_normalise_drops_the_invisible_characters_and_evens_out_the_spaces() -> None:
    # soft hyphen, zero width space, zero width non joiner, word joiner, byte order mark
    invisible = "Mu\u00adller\u200b-\u200cLud\u2060enscheidt\ufeff"
    assert match().normalise(invisible).text == "Muller-Ludenscheidt"
    # protected space, narrow protected space, line break and tabulator all become a plain space
    assert match().normalise("Max\u00a0Mustermann").text == "Max Mustermann"
    assert match().normalise("Max\u202fMustermann").text == "Max Mustermann"
    assert match().normalise("Max\nMustermann").text == "Max Mustermann"
    assert match().normalise("Max\tMustermann").text == "Max Mustermann"


def test_normalise_resolves_a_ligature_and_still_maps_back_to_the_one_character() -> None:
    normal = match().normalise("Pfei\ufb00er")  # U+FB00 is the ff ligature
    assert normal.text == "Pfeiffer"
    # The two f of the ligature both point back to index 4, the one character in the original.
    assert normal.offsets == (0, 1, 2, 3, 4, 4, 5, 6)
    assert normal.source_length == 7


def test_normalise_meets_the_garbled_glyph_only_over_the_joker() -> None:
    garbled = match().normalise("Schu\u0012ler")  # what pdfminer read instead of "Schüler"
    clean = match().normalise("Schüler")
    assert clean.text == "Schuler"
    # Counter control: the exact comparison fails here, and that is the whole point of pitfall 9.
    assert garbled.text != clean.text
    # Over the joker the two meet: where the control character stands in the place of the
    # umlaut it matches it, free of charge, and the match carries no deviation at all.
    found = match().find_spans("Der Sch\u0012ler kam.", "Schüler")
    assert len(found) == 1
    assert found[0].deviations == 0
    assert found[0].jokers == 1
    assert not found[0].exact


def test_two_garbled_glyphs_only_pass_because_a_joker_costs_nothing() -> None:
    # "Müller" normalises to "Muller", six characters, so one deviation is allowed.
    # Two glyphs read as a control character are two places, and without the joker
    # rule they would be two deviations, one over the tolerance.
    found = match().find_spans("Frau M\u0012ll\u0012r hat angerufen.", "Müller")
    assert len(found) == 1
    assert (found[0].deviations, found[0].jokers) == (0, 2)
    # Counter control: two wrong letters are two real deviations and fall out.
    assert match().find_spans("Frau Mxllxr hat angerufen.", "Müller") == ()
    # With two deviations allowed the same two letters are found again, so it was
    # the tolerance that decided and not the spelling.
    assert len(match().find_spans("Frau Mxllxr hat angerufen.", "Müller", max_deviations=2)) == 1


def test_the_joker_is_an_unreadable_glyph_never_a_letter_digit_punctuation_or_space() -> None:
    is_joker = match().is_joker
    assert is_joker("\u0012")  # control character, category Cc
    assert is_joker("\ufffd")  # replacement character, category So
    assert is_joker("\u25a1")  # white square, the empty box of a missing glyph
    for kept in ("a", "Z", "ü", "7", "-", ".", "'", " ", "\u00a0", "\n"):
        assert not is_joker(kept), kept


def test_allowed_deviations_follows_the_length_rule_of_the_plan() -> None:
    allowed = match().allowed_deviations
    assert allowed("Max Mueller") == 1  # eleven characters
    assert allowed("Maxi Mueller") == 1  # twelve characters, still one
    assert allowed("Maxim Mueller") == 2  # thirteen characters, two from here on
    assert allowed("Müller-Lüdenscheidt") == 2


# ---------------------------------------------------------------------------
# find_spans
# ---------------------------------------------------------------------------


def test_find_spans_finds_the_plain_value_and_reports_the_original_positions() -> None:
    text = "Sehr geehrter Herr Max Mustermann,"
    found = match().find_spans(text, "Max Mustermann")
    assert len(found) == 1
    assert (found[0].start, found[0].end) == (19, 33)
    assert text[found[0].start : found[0].end] == "Max Mustermann"
    assert found[0].exact
    assert found[0].deviations == 0


def test_find_spans_reads_through_soft_hyphen_decomposed_umlauts_and_a_ligature() -> None:
    # Exactly what a LibreOffice PDF hands back: hyphenation hint, decomposed umlauts, ligature.
    text = "Frau Mu\u0308l\u00adler-Lu\u0308denscheidt und Herr Pfei\ufb00er"
    muller = match().find_spans(text, "Müller-Lüdenscheidt")
    assert len(muller) == 1
    assert muller[0].deviations == 0
    assert text[muller[0].start : muller[0].end] == "Mu\u0308l\u00adler-Lu\u0308denscheidt"
    pfeiffer = match().find_spans(text, "Pfeiffer")
    assert len(pfeiffer) == 1
    assert text[pfeiffer[0].start : pfeiffer[0].end] == "Pfei\ufb00er"


def test_find_spans_stops_right_at_the_tolerance() -> None:
    # "Müller-Lüdenscheidt" normalises to "Muller-Ludenscheidt", nineteen characters,
    # so two deviations are allowed. "Mler-Ludenscheidt" is that value without the "u"
    # and one "l" of "Muller": two deletions, distance two, still found.
    two = match().find_spans("Frau Mler-Ludenscheidt wohnt hier.", "Müller-Lüdenscheidt")
    assert len(two) == 1
    assert two[0].deviations == 2
    assert not two[0].exact
    # "Mler-Ldenscheidt" is the same value with the "u" of "Ludenscheidt" taken out
    # as well: three deletions, distance three, over the tolerance, nothing reported.
    assert match().find_spans("Frau Mler-Ldenscheidt wohnt hier.", "Müller-Lüdenscheidt") == ()


def test_find_spans_with_two_deviations_reads_rn_as_m_but_reports_no_other_name() -> None:
    # The classic OCR mistake: "rn" instead of "m". Levenshtein distance two.
    garbled = "Herr Musterrnann hat widersprochen."
    assert match().find_spans(garbled, "Mustermann") == ()  # ten characters, one deviation allowed
    found = match().find_spans(garbled, "Mustermann", max_deviations=2)
    assert len(found) == 1
    assert found[0].deviations == 2
    assert garbled[found[0].start : found[0].end] == "Musterrnann"
    # Counter control: another name is four deviations away and is never reported.
    assert match().find_spans("Frau Musterfrau hat widersprochen.", "Mustermann", max_deviations=2) == ()


def test_find_spans_finds_every_occurrence_and_never_two_that_overlap() -> None:
    text = "Max Mustermann schreibt an Max Mustermann."
    found = match().find_spans(text, "Max Mustermann")
    assert len(found) == 2
    assert [(span.start, span.end) for span in found] == [(0, 14), (27, 41)]
    assert found[0].end <= found[1].start


def test_find_spans_finds_a_value_that_a_line_break_cut_in_two() -> None:
    text = "Unterschrieben von Max\nMustermann am 1.1.2026"
    found = match().find_spans(text, "Max Mustermann")
    assert len(found) == 1
    assert text[found[0].start : found[0].end] == "Max\nMustermann"
    assert found[0].deviations == 0


def test_find_spans_on_an_empty_value_or_an_empty_text_finds_nothing() -> None:
    assert match().find_spans("Max Mustermann", "") == ()
    assert match().find_spans("", "Max Mustermann") == ()
    assert match().find_spans("Max Mustermann", "\u00ad\u200b") == ()


def test_find_spans_never_reports_a_value_that_is_simply_not_there() -> None:
    assert match().find_spans("Die Akte liegt beim Amt.", "Max Mustermann") == ()


# ---------------------------------------------------------------------------
# positive_control
# ---------------------------------------------------------------------------


def test_positive_control_passes_on_the_unredacted_original() -> None:
    original = "Max Mustermann, Musterweg 3, 12345 Musterstadt"
    spans = (Gold("Max Mustermann"), Gold("Musterweg 3"), Gold("12345 Musterstadt"))
    control = match().positive_control(original, spans)
    assert control.ok
    assert (control.found, control.wanted) == (3, 3)
    assert control.missing == ()


def test_positive_control_passes_on_the_original_a_bad_extractor_garbled() -> None:
    # The whole reason for the fuzzy match: this original is already garbled, and the
    # control still has to pass, because the value really stands there (spike 5.2).
    original = "Der Schu\u0012ler Mu\u0308l\u00adler-Lu\u0308denscheidt wohnt im Musterweg 3."
    spans = (Gold("Schüler"), Gold("Müller-Lüdenscheidt"), Gold("Musterweg 3"))
    control = match().positive_control(original, spans)
    assert control.ok, control.missing


def test_positive_control_fails_and_names_the_missing_span_only_as_a_fingerprint() -> None:
    original = "Max Mustermann, Musterweg 3"
    spans = (Gold("Max Mustermann"), Gold("Erika Beispiel"))
    control = match().positive_control(original, spans)
    assert not control.ok
    assert (control.found, control.wanted) == (1, 2)
    assert control.missing == (fp("Erika Beispiel"),)
    # T-04-08: no gold value in the clear, in no field of the report.
    for field in (*control.missing, str(control)):
        assert "Erika" not in field
        assert "Beispiel" not in field


def test_positive_control_on_an_empty_gold_set_passes_and_counts_nothing() -> None:
    control = match().positive_control("Die Akte liegt beim Amt.", ())
    assert control.ok
    assert (control.found, control.wanted) == (0, 0)


def test_the_fingerprint_is_the_one_of_the_rest_of_the_project() -> None:
    # tests/index_markers.py and tests/zoo_markers.py name a leak the same way; a
    # second spelling would make two halves of one finding unrecognisable.
    assert match().fingerprint("Max Mustermann") == fp("Max Mustermann")
    assert len(match().fingerprint("Max Mustermann")) == 16
