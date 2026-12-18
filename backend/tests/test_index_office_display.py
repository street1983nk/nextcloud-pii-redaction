"""Display rules of DOCX/ODT: hidden, not displayed, white and tiny text (plan 03-07, DOC-03).

The fixtures come from ci/make_index_fixtures.py (plan 03-01); a few extra
documents are built here with the same raw XML helpers. Every marker contains
the canary, so no assert line ever holds a marker or a stream: the truth value
is computed first, the message names a marker only through fingerprint()
(L-02-15, T-03-02).

Gegenprobe-Regel: the expected classes come from CLASS_HINTS and COUNTERPARTS
(03-01), and the characters of a marker are located by a plain string search
in the unit text, not by the style resolution of office_display.py.
"""

import io
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pii_redaction_backend.index import office, office_display
from pii_redaction_backend.index.model import HintType, Visibility
from tests.conftest import ci_module
from tests.index_markers import CLASS_HINTS, COUNTERPARTS, MARKERS, fingerprint

DISPLAY_SOURCE = Path(office_display.__file__)
DISPLAY_WORDS = frozenset({"hidden_text", "unused_header_footer", "white_text", "tiny_text"})
WORD_BITS = {
    "hidden_text": Visibility.HIDDEN_STYLE,
    "unused_header_footer": Visibility.NOT_DISPLAYED_PART,
    "white_text": Visibility.WHITE,
    "tiny_text": Visibility.TINY,
}
VANISH_CASES = ("docx_vanish_run", "docx_vanish_char_style", "docx_vanish_based_on", "docx_vanish_defaults")
INTRO = "Stadt Musterhausen"


def builder() -> ModuleType:
    return ci_module("make_index_fixtures")


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[tuple[str, str, str]]]:
    outdir = tmp_path_factory.mktemp("display")
    return outdir, builder().write_office_cases(outdir)


def _fmt(name: str) -> Any:
    return "docx" if name.endswith(".docx") else "odt"


@pytest.fixture(scope="module")
def resolved(made: tuple[Path, list[tuple[str, str, str]]]) -> dict[str, tuple[Any, Any]]:
    outdir, cases = made
    found: dict[str, tuple[Any, Any]] = {}
    for name in sorted({name for name, _, _ in cases}):
        result = office.office_units(outdir / name, _fmt(name))
        found[name] = (result, office_display.resolve_visibility(result))
    return found


def _file_of(made: tuple[Path, list[tuple[str, str, str]]], case: str) -> str:
    return next(name for name, item, _ in made[1] if item == case)


def _positions(result: Any, text: str) -> Iterator[tuple[int, int]]:
    """(unit, character) of every occurrence of text, by plain string search."""
    for number, unit in enumerate(result.units):
        at = unit.chars.find(text)
        while at >= 0:
            for offset in range(at, at + len(text)):
                yield number, offset
            at = unit.chars.find(text, at + 1)


def _bits_at(display: Any, places: list[tuple[int, int]]) -> list[int]:
    return [display.bits[unit][char] for unit, char in places]


def _words(display: Any) -> set[str]:
    return {hint.type.value for hint in display.hints}


def _count(display: Any, word: str) -> int:
    return sum(hint.count for hint in display.hints if hint.type.value == word)


def _build(tmp_path: Path, name: str, data: bytes) -> tuple[Any, Any]:
    path = tmp_path / name
    path.write_bytes(data)
    result = office.office_units(path, _fmt(name))
    return result, office_display.resolve_visibility(result)


def _replace_in_member(data: bytes, member: str, old: bytes, new: bytes) -> bytes:
    source = zipfile.ZipFile(io.BytesIO(data))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as target:
        for info in source.infolist():
            content = source.read(info)
            if info.filename == member:
                content = content.replace(old, new)
            target.writestr(info, content)
    return buffer.getvalue()


# -- shape ----------------------------------------------------------------------------------------


def test_one_bit_word_per_character_of_every_unit(resolved: dict[str, tuple[Any, Any]]) -> None:
    for name, (result, display) in resolved.items():
        assert len(display.bits) == len(result.units), f"unit count differs in {name}"
        for unit, bits in zip(result.units, display.bits, strict=True):
            assert bits.typecode == "H"
            assert len(bits) == len(unit.chars), f"bit column length differs in {name}"


def test_display_hints_carry_only_word_and_count(resolved: dict[str, tuple[Any, Any]]) -> None:
    for name, (_, display) in resolved.items():
        words = [hint.type.value for hint in display.hints]
        assert len(words) == len(set(words)), f"a word twice in {name}"
        assert set(words) <= DISPLAY_WORDS, f"foreign word in {name}"
        for hint in display.hints:
            assert hint.page is None
            assert hint.rect is None


def test_each_fixture_reports_exactly_the_display_words_its_classes_expect(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    _, cases = made
    expected: dict[str, set[str]] = {}
    for name, case, _marker in cases:
        expected.setdefault(name, set())
        word = CLASS_HINTS.get(case)
        if word in DISPLAY_WORDS:
            expected[name].add(word)
    for name, words in expected.items():
        got = _words(resolved[name][1])
        assert got == words, f"{name}: reported {sorted(got)}, expected {sorted(words)}"


def test_every_display_class_marks_the_characters_of_its_marker(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    checked = 0
    for case, word in CLASS_HINTS.items():
        if word not in DISPLAY_WORDS or not case.startswith(("docx_", "odt_")) or case == "odt_hidden_paragraph":
            continue
        result, display = resolved[_file_of(made, case)]
        places = list(_positions(result, MARKERS[case]))
        marked = bool(places) and all(bits & WORD_BITS[word] for bits in _bits_at(display, places))
        assert marked, f"{word} bit missing on marker {fingerprint(MARKERS[case])} of {case}"
        checked += 1
    assert checked >= 14


def test_counterparts_and_coverage_cases_stay_visible(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    shown = {case for case in COUNTERPARTS if case.startswith(("docx_", "odt_"))}
    shown |= {"odt_header_first", "odt_footer_left", "odt_conditional_true", "odt_synthetic", "odt_note"}
    for case in sorted(shown):
        result, display = resolved[_file_of(made, case)]
        places = list(_positions(result, MARKERS[case]))
        clean = bool(places) and not any(_bits_at(display, places))
        assert clean, f"marker {fingerprint(MARKERS[case])} of {case} carries a display bit"


# -- hidden text in DOCX: one test per level of the style chain (T-03-14) -------------------------


@pytest.mark.parametrize("case", VANISH_CASES)
def test_vanish_on_each_level_hides_its_marker_and_not_the_visible_text(
    case: str, made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    result, display = resolved[_file_of(made, case)]
    places = list(_positions(result, MARKERS[case]))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, f"{case}: marker {fingerprint(MARKERS[case])} not hidden"
    visible_text = "Sichtbarer Absatz" if case == "docx_vanish_defaults" else INTRO
    visible = list(_positions(result, visible_text))
    assert visible
    assert not any(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, visible))


def test_hidden_text_counts_the_affected_runs(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    for case in ("docx_vanish_run", "docx_vanish_char_style", "docx_vanish_based_on"):
        assert _count(resolved[_file_of(made, case)][1], "hidden_text") == 1, case
    # docDefaults hide every run that does not switch vanish off: the intro and the marker.
    assert _count(resolved[_file_of(made, "docx_vanish_defaults")][1], "hidden_text") == 2


def test_spec_vanish_and_web_hidden_hide_too(tmp_path: Path) -> None:
    make = builder()
    marker = MARKERS["docx_vanish_run"]
    for flag in ("<w:specVanish/>", "<w:webHidden/>"):
        result, display = _build(tmp_path, f"flag{len(flag)}.docx", make._docx(make._para(marker, flag)))
        places = list(_positions(result, marker))
        hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
        assert hidden, f"{flag} not hidden"


def test_direct_vanish_off_beats_a_hiding_character_style(tmp_path: Path) -> None:
    make = builder()
    style = '<w:style w:type="character" w:styleId="Versteckt"><w:rPr><w:vanish/></w:rPr></w:style>'
    marker = MARKERS["docx_vanish_char_style"]
    body = make._para(marker, '<w:rStyle w:val="Versteckt"/><w:vanish w:val="0"/>')
    result, display = _build(
        tmp_path, "off.docx", make._docx(body, parts=(make._styles(style),), relations=(make.STYLES_RELATION,))
    )
    assert "hidden_text" not in _words(display)
    assert not any(_bits_at(display, list(_positions(result, marker))))


def test_table_style_vanish_hides_the_cell_text(tmp_path: Path) -> None:
    make = builder()
    style = '<w:style w:type="table" w:styleId="Raster"><w:rPr><w:vanish/></w:rPr></w:style>'
    marker = MARKERS["docx_vanish_based_on"]
    table = (
        f'<w:tbl><w:tblPr><w:tblStyle w:val="Raster"/></w:tblPr><w:tr><w:tc>{make._para(marker)}</w:tc></w:tr></w:tbl>'
    )
    result, display = _build(
        tmp_path, "table.docx", make._docx(table, parts=(make._styles(style),), relations=(make.STYLES_RELATION,))
    )
    places = list(_positions(result, marker))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, "table style vanish not seen"


# A table without w:tblPr or without w:tblStyle (sh-1.docx/sh-2.docx of the real corpus, deferred
# from 03-14): Word formats it with the default table style (ECMA-376 17.7.4.17 tblStyle); without
# one only the document and paragraph levels apply. It never ends the index.
@pytest.mark.parametrize("props", ["", "<w:tblPr/>", '<w:tblPr><w:tblW w:w="0" w:type="auto"/></w:tblPr>'])
def test_a_table_without_a_table_style_resolves_and_shows_its_text(tmp_path: Path, props: str) -> None:
    make = builder()
    marker = MARKERS["docx_vanish_based_on"]
    table = f"<w:tbl>{props}<w:tr><w:tc>{make._para(marker)}</w:tc></w:tr></w:tbl>"
    result, display = _build(tmp_path, f"plain{len(props)}.docx", make._docx(table))
    places = list(_positions(result, marker))
    visible = bool(places) and not any(_bits_at(display, places))
    assert visible, "cell text of a table without style missing or marked"
    assert display.hints == []


def test_a_table_without_a_table_style_takes_the_default_table_style(tmp_path: Path) -> None:
    make = builder()
    style = '<w:style w:type="table" w:default="1" w:styleId="NormaleTabelle"><w:rPr><w:vanish/></w:rPr></w:style>'
    marker = MARKERS["docx_vanish_based_on"]
    body = make._para(INTRO) + f"<w:tbl><w:tblPr/><w:tr><w:tc>{make._para(marker)}</w:tc></w:tr></w:tbl>"
    result, display = _build(
        tmp_path, "default.docx", make._docx(body, parts=(make._styles(style),), relations=(make.STYLES_RELATION,))
    )
    places = list(_positions(result, marker))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, "default table style vanish not seen"
    # The default table style formats tables only: the paragraph outside stays visible.
    assert not any(_bits_at(display, list(_positions(result, INTRO))))


# -- cycles and depth of the basedOn chain (T-03-15) ----------------------------------------------


def _chain_docx(styles: str, style_id: str, marker: str) -> bytes:
    make = builder()
    body = make._para(marker, ppr=f'<w:pPr><w:pStyle w:val="{style_id}"/></w:pPr>')
    return make._docx(body, parts=(make._styles(styles),), relations=(make.STYLES_RELATION,))


def test_a_based_on_cycle_ends_counts_and_hides_nothing(tmp_path: Path) -> None:
    styles = (
        '<w:style w:type="paragraph" w:styleId="A"><w:basedOn w:val="B"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="B"><w:basedOn w:val="C"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="C"><w:basedOn w:val="A"/></w:style>'
    )
    marker = MARKERS["docx_vanish_based_on"]
    result, display = _build(tmp_path, "cycle.docx", _chain_docx(styles, "A", marker))
    assert display.style_cycles == 1
    assert "hidden_text" not in _words(display)
    assert not {hint.type for hint in display.hints} & {HintType.HIDDEN_PART}
    assert not any(_bits_at(display, list(_positions(result, marker))))


def test_a_cycle_member_with_vanish_still_hides(tmp_path: Path) -> None:
    styles = (
        '<w:style w:type="paragraph" w:styleId="A"><w:basedOn w:val="B"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="B"><w:basedOn w:val="A"/><w:rPr><w:vanish/></w:rPr></w:style>'
    )
    marker = MARKERS["docx_vanish_based_on"]
    result, display = _build(tmp_path, "cyclevanish.docx", _chain_docx(styles, "A", marker))
    assert display.style_cycles == 1
    places = list(_positions(result, marker))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, "vanish inside a cycle lost"


# The deep chain was ONE test with ONE limit of 30 s over reading AND resolving (quick 261218-q8v).
# 18 of the 19 s fell on the reading, so the limit did not protect what the name promised. The chain
# is built once here, read once, and each of the two tests below holds its own measured number.
#
# WHY PROCESSOR TIME: the wall clock of this very test grew by up to 3.6 fold under several
# executors on 18.12.2026 (32 to 69 s against 19 s on a quiet machine), the processor time of a
# single threaded run does not. Do not build this back to time.monotonic(); the wall clock is
# measured alongside and named in the message only.
DEEP_DEPTH = 20_000


@pytest.fixture(scope="module")
def deep_chain(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """The chain of 20000 styles, built once and read once; the build lies outside both windows."""
    styles = '<w:style w:type="paragraph" w:styleId="S0"><w:rPr><w:vanish/></w:rPr></w:style>' + "".join(
        f'<w:style w:type="paragraph" w:styleId="S{n}"><w:basedOn w:val="S{n - 1}"/></w:style>'
        for n in range(1, DEEP_DEPTH)
    )
    marker = MARKERS["docx_vanish_based_on"]
    path = tmp_path_factory.mktemp("deep") / "deep.docx"
    path.write_bytes(_chain_docx(styles, f"S{DEEP_DEPTH - 1}", marker))
    cpu, wall = time.process_time(), time.monotonic()
    result = office.office_units(path, "docx")  # the window holds exactly this one call
    return {
        "result": result,
        "marker": marker,
        "cpu": time.process_time() - cpu,
        "wall": time.monotonic() - wall,
    }


# MEASURED 18.12.2026, PROCESSOR time of resolve_visibility itself at 20000 styles: 0.156 to 0.172 s
# (three runs, quiet machine). Rule of this plan: at least five times the measured value, rounded
# up, never under 5.0 s. Five times 0.172 s is 0.9 s, so the floor of 5.0 s decides. The 0.48 to
# 0.67 s of the finding of 18.12.2026 are WALL CLOCK and carry no limit here.
RESOLVE_LIMIT = 5.0
# MEASURED 18.12.2026, PROCESSOR time of office_units at 20000 styles AFTER the change: 0.250 to
# 0.281 s (three runs, quiet machine); before the change the same measurement gave 5.27 to 5.36 s,
# which is why a limit of 5.0 s was the RED step. Rule of this plan: ten times the measured value,
# rounded up to a whole second, never under 3.0 s. Ten times 0.281 s is 2.81 s, rounded up 3.0 s.
READ_LIMIT = 3.0


def test_a_very_deep_chain_resolves_fast(deep_chain: dict[str, Any]) -> None:
    result = deep_chain["result"]
    cpu, wall = time.process_time(), time.monotonic()
    display = office_display.resolve_visibility(result)  # the window holds exactly this one call
    spent, clock = time.process_time() - cpu, time.monotonic() - wall
    inside = spent < RESOLVE_LIMIT
    assert inside, f"resolving took {spent:.2f} s of processor time ({clock:.2f} s wall clock)"
    assert display.style_cycles == 0
    places = list(_positions(result, deep_chain["marker"]))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, "vanish at the end of a deep chain lost"


def test_a_very_deep_chain_is_read_in_bounded_time(deep_chain: dict[str, Any]) -> None:
    spent, clock = deep_chain["cpu"], deep_chain["wall"]
    inside = spent < READ_LIMIT
    assert inside, f"reading took {spent:.2f} s of processor time ({clock:.2f} s wall clock)"


# -- headers and footers of DOCX (assumption A2) ---------------------------------------------------


def _header_case(tmp_path: Path, name: str, references: str, *, sections: str = "", settings: str = "") -> Any:
    make = builder()
    marker = MARKERS["docx_header_first"]
    header = ("word/header1.xml", make._wpart("hdr", make._para(marker)), make.CT_HEADER)
    parts: list[tuple[str, str, str]] = [header]
    relations = [("rIdHeader1", make.R_HEADER, "header1.xml")]
    if settings:
        parts.append(("word/settings.xml", make._wpart("settings", settings), make.CT_SETTINGS))
        relations.append(("rIdSettings", make.R_SETTINGS, "settings.xml"))
    section = f'<w:sectPr>{references}<w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
    body = sections + make._para("Text der Seite")
    data = make._docx(body, section=section, parts=tuple(parts), relations=tuple(relations))
    result, display = _build(tmp_path, name, data)
    return result, display, marker


@pytest.mark.parametrize("case", ["docx_header_first", "docx_header_even", "docx_header_orphan"])
def test_header_not_displayed_gives_the_hint_and_the_part_bit(
    case: str, made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    result, display = resolved[_file_of(made, case)]
    assert _count(display, "unused_header_footer") == 1
    places = list(_positions(result, MARKERS[case]))
    marked = bool(places) and all(bits & Visibility.NOT_DISPLAYED_PART for bits in _bits_at(display, places))
    assert marked, f"{case}: header characters not marked"


def test_title_page_header_is_displayed(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    _, display = resolved[_file_of(made, "docx_header_title_page")]
    assert "unused_header_footer" not in _words(display)


def test_even_header_with_even_and_odd_setting_is_displayed(tmp_path: Path) -> None:
    reference = '<w:headerReference w:type="even" r:id="rIdHeader1"/>'
    _, display, _ = _header_case(tmp_path, "even.docx", reference, settings="<w:evenAndOddHeaders/>")
    assert "unused_header_footer" not in _words(display)


def test_even_and_odd_switched_off_keeps_the_hint(tmp_path: Path) -> None:
    reference = '<w:headerReference w:type="even" r:id="rIdHeader1"/>'
    settings = '<w:evenAndOddHeaders w:val="false"/>'
    _, display, _ = _header_case(tmp_path, "evenoff.docx", reference, settings=settings)
    assert _count(display, "unused_header_footer") == 1


def test_title_page_of_a_later_section_shows_the_inherited_first_header(tmp_path: Path) -> None:
    first = '<w:p><w:pPr><w:sectPr><w:headerReference w:type="first" r:id="rIdHeader1"/></w:sectPr></w:pPr></w:p>'
    _, display, _ = _header_case(tmp_path, "inherit.docx", "<w:titlePg/>", sections=first)
    assert "unused_header_footer" not in _words(display)


def test_title_page_switched_off_keeps_the_hint(tmp_path: Path) -> None:
    reference = '<w:headerReference w:type="first" r:id="rIdHeader1"/><w:titlePg w:val="0"/>'
    _, display, _ = _header_case(tmp_path, "titleoff.docx", reference)
    assert _count(display, "unused_header_footer") == 1


def test_default_header_is_displayed(tmp_path: Path) -> None:
    reference = '<w:headerReference w:type="default" r:id="rIdHeader1"/>'
    result, display, marker = _header_case(tmp_path, "default.docx", reference)
    assert "unused_header_footer" not in _words(display)
    assert not any(_bits_at(display, list(_positions(result, marker))))


# -- white and tiny text --------------------------------------------------------------------------


def test_white_on_white_marks_and_white_on_dark_does_not(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    assert _count(resolved[_file_of(made, "docx_white")][1], "white_text") == 1
    assert "white_text" not in _words(resolved[_file_of(made, "docx_white_shaded")][1])


def test_white_text_on_a_dark_paragraph_or_page_is_readable(tmp_path: Path) -> None:
    make = builder()
    marker = MARKERS["docx_white"]
    shaded = make._para(
        marker, '<w:color w:val="FFFFFF"/>', ppr='<w:pPr><w:shd w:val="clear" w:fill="000080"/></w:pPr>'
    )
    _, display = _build(tmp_path, "parashade.docx", make._docx(shaded))
    assert "white_text" not in _words(display)
    highlighted = make._para(marker, '<w:color w:val="FFFFFF"/><w:highlight w:val="black"/>')
    _, display = _build(tmp_path, "highlight.docx", make._docx(highlighted))
    assert "white_text" not in _words(display)


def test_white_from_a_character_style_counts(tmp_path: Path) -> None:
    make = builder()
    style = '<w:style w:type="character" w:styleId="Weiss"><w:rPr><w:color w:val="ffffff"/></w:rPr></w:style>'
    marker = MARKERS["docx_white"]
    body = make._para(marker, '<w:rStyle w:val="Weiss"/>')
    result, display = _build(
        tmp_path, "whitestyle.docx", make._docx(body, parts=(make._styles(style),), relations=(make.STYLES_RELATION,))
    )
    places = list(_positions(result, marker))
    white = bool(places) and all(bits & Visibility.WHITE for bits in _bits_at(display, places))
    assert white, "white from a style lost"


def test_tiny_counts_one_point_in_and_a_bigger_size_out(tmp_path: Path) -> None:
    # Owner decision of 2026-12-18 (O-03-02): exactly 1 pt (w:sz 2 half points) is the smallest
    # size Word offers and counts as tiny; the Gegenprobe above it (1.5 pt) gives no hint.
    make = builder()
    marker = MARKERS["docx_tiny"]
    _, display = _build(tmp_path, "half.docx", make._docx(make._para(marker, '<w:sz w:val="1"/>')))
    assert _count(display, "tiny_text") == 1
    _, display = _build(tmp_path, "one.docx", make._docx(make._para(marker, '<w:sz w:val="2"/>')))
    assert _count(display, "tiny_text") == 1
    _, display = _build(tmp_path, "three.docx", make._docx(make._para(marker, '<w:sz w:val="3"/>')))
    assert "tiny_text" not in _words(display)


def test_odt_tiny_counts_one_point_in_and_a_hair_above_it_out(tmp_path: Path) -> None:
    make = builder()
    marker = MARKERS["odt_paragraph_style_none"]
    for name, size, expected in (("one.odt", "1pt", 1), ("above.odt", "1.01pt", 0)):
        automatic = (
            '<style:style style:name="T1" style:family="text">'
            f'<style:text-properties fo:font-size="{size}"/></style:style>'
        )
        body = f'<text:p><text:span text:style-name="T1">{marker}</text:span></text:p>'
        _, display = _build(tmp_path, name, make._odt(body, automatic=automatic))
        assert _count(display, "tiny_text") == expected, f"font size {size}"


def test_tiny_from_doc_defaults_counts(tmp_path: Path) -> None:
    make = builder()
    defaults = '<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="1"/></w:rPr></w:rPrDefault></w:docDefaults>'
    _, display = _build(
        tmp_path, "tinydefault.docx", make._docx("", parts=(make._styles(defaults),), relations=(make.STYLES_RELATION,))
    )
    assert _count(display, "tiny_text") == 1  # the intro run


# -- ODT -------------------------------------------------------------------------------------------


def test_conditional_text_hides_only_the_false_branch(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    result, display = resolved[_file_of(made, "odt_conditional_false")]
    false_places = list(_positions(result, MARKERS["odt_conditional_false"]))
    hidden = bool(false_places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, false_places))
    assert hidden, "false branch not hidden"
    true_places = list(_positions(result, MARKERS["odt_conditional_true"]))
    assert len(true_places) == 2 * len(MARKERS["odt_conditional_true"])  # element text and attribute
    assert not any(_bits_at(display, true_places))
    assert _count(display, "hidden_text") == 1


def test_conditional_text_with_current_value_false_hides_the_true_branch(tmp_path: Path) -> None:
    make = builder()
    shown, hidden = MARKERS["odt_conditional_false"], MARKERS["odt_conditional_true"]
    body = (
        f'<text:p><text:conditional-text text:condition="ooow:1 == 2" text:string-value-if-true="{hidden}" '
        f'text:string-value-if-false="{shown}" text:current-value="false">{shown}</text:conditional-text></text:p>'
    )
    result, display = _build(tmp_path, "condfalse.odt", make._odt(body))
    places = list(_positions(result, hidden))
    marked = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert marked, "true branch not hidden"
    assert not any(_bits_at(display, list(_positions(result, shown))))


def test_hidden_paragraph_hides_its_whole_paragraph(
    made: tuple[Path, list[tuple[str, str, str]]], resolved: dict[str, tuple[Any, Any]]
) -> None:
    result, display = resolved[_file_of(made, "odt_hidden_paragraph")]
    places = list(_positions(result, MARKERS["odt_hidden_paragraph"]))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, "hidden paragraph not hidden"
    assert not any(_bits_at(display, list(_positions(result, INTRO))))


def test_hidden_paragraph_that_is_shown_stays_visible(tmp_path: Path) -> None:
    make = builder()
    marker = MARKERS["odt_hidden_paragraph"]
    body = f'<text:p><text:hidden-paragraph text:condition="ooow:1 == 2" text:is-hidden="false"/>{marker}</text:p>'
    result, display = _build(tmp_path, "parashown.odt", make._odt(body))
    assert "hidden_text" not in _words(display)
    assert not any(_bits_at(display, list(_positions(result, marker))))


def test_named_parent_style_display_none_is_inherited(tmp_path: Path) -> None:
    make = builder()
    marker = MARKERS["odt_paragraph_style_none"]
    automatic = '<style:style style:name="P1" style:family="paragraph" style:parent-style-name="Intern"/>'
    named = (
        '<style:style style:name="Intern" style:family="paragraph">'
        '<style:text-properties text:display="none"/></style:style>'
    )
    data = make._odt(make._tp(marker, "P1"), automatic=automatic)
    data = _replace_in_member(
        data, "styles.xml", b"<office:styles/>", f"<office:styles>{named}</office:styles>".encode()
    )
    result, display = _build(tmp_path, "named.odt", data)
    places = list(_positions(result, marker))
    hidden = bool(places) and all(bits & Visibility.HIDDEN_STYLE for bits in _bits_at(display, places))
    assert hidden, "named parent style lost"


def test_odt_white_and_tiny_by_style_and_dark_background_counterpart(tmp_path: Path) -> None:
    make = builder()
    white, tiny = MARKERS["docx_white"], MARKERS["docx_tiny"]
    automatic = (
        '<style:style style:name="T1" style:family="text"><style:text-properties fo:color="#ffffff"/></style:style>'
        '<style:style style:name="T2" style:family="text"><style:text-properties fo:color="#FFFFFF" '
        'fo:background-color="#1f1f1f"/></style:style>'
        '<style:style style:name="T3" style:family="text"><style:text-properties fo:font-size="0.5pt"/></style:style>'
    )
    body = (
        f'<text:p><text:span text:style-name="T1">{white}</text:span></text:p>'
        f'<text:p><text:span text:style-name="T2">Lesbar auf Dunkel</text:span></text:p>'
        f'<text:p><text:span text:style-name="T3">{tiny}</text:span></text:p>'
    )
    result, display = _build(tmp_path, "colours.odt", make._odt(body, automatic=automatic))
    assert _count(display, "white_text") == 1
    assert _count(display, "tiny_text") == 1
    assert not any(_bits_at(display, list(_positions(result, "Lesbar auf Dunkel"))))


def test_unused_master_page_header_is_not_displayed(tmp_path: Path) -> None:
    make = builder()
    marker = MARKERS["odt_header_hidden"]
    data = make._odt(make._tp("Text der Seite"), master=f"<style:header>{make._tp('Kopfzeile')}</style:header>")
    extra = (
        '<style:master-page style:name="Ungenutzt" style:page-layout-name="pm1">'
        f"<style:header>{make._tp(marker)}</style:header></style:master-page>"
    )
    data = _replace_in_member(
        data, "styles.xml", b"</office:master-styles>", extra.encode() + b"</office:master-styles>"
    )
    result, display = _build(tmp_path, "unusedmaster.odt", data)
    assert _count(display, "unused_header_footer") == 1
    places = list(_positions(result, marker))
    marked = bool(places) and all(bits & Visibility.NOT_DISPLAYED_PART for bits in _bits_at(display, places))
    assert marked, "header of an unused master page not marked"
    assert not any(_bits_at(display, list(_positions(result, "Kopfzeile"))))


# -- no second parse (key link to OfficeResult.trees) ---------------------------------------------


def test_display_reads_only_the_parsed_trees() -> None:
    source = DISPLAY_SOURCE.read_text(encoding="utf-8")
    for forbidden in ("parse_part", "XMLParser(", "fromstring", "zipfile", "lxml"):
        assert forbidden not in source, f"office_display uses {forbidden}"
    assert "trees" in source
    assert "basedOn" in source
