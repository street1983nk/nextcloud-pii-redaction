"""The DOCX/ODT path of the position index: text stream with anchors on the original (plan 03-06).

The fixtures come from ci/make_index_fixtures.py (plan 03-01), built into a
tmp_path; every marker contains the canary, so no assert line ever holds a
marker or a stream: the truth value is computed first, the message names a
marker only through fingerprint() (L-02-15, T-03-02).

Gegenprobe-Regel: the round trip resolves every anchor by XPath on a tree
parsed anew, with a prefix map read by the standard library (start-ns events),
not by the depth-first walk of office.py; the coverage test counts the text of
every part with xml.etree.ElementTree, a parser office.py never uses.
"""

import dataclasses
import io
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any
from xml.etree import ElementTree

import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned

from pii_redaction_backend.index import office
from pii_redaction_backend.index.model import Anchor, Hint, HintType
from pii_redaction_backend.intake.xmlcheck import make_parser
from tests.conftest import ci_module
from tests.index_markers import CANARY, CLASS_HINTS, MARKERS, SYNTHETIC_TEXT, fingerprint

OFFICE_SOURCE = Path(office.__file__)
XML_PARTS = (".xml", ".rels")
TEXT_SLOTS = ("text", "tail")


def builder() -> ModuleType:
    return ci_module("make_index_fixtures")


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[tuple[str, str, str]]]:
    outdir = tmp_path_factory.mktemp("office")
    return outdir, builder().write_office_cases(outdir)


@pytest.fixture(scope="module")
def results(made: tuple[Path, list[tuple[str, str, str]]]) -> dict[str, Any]:
    outdir, cases = made
    files = sorted({name for name, _, _ in cases})
    return {name: office.office_units(outdir / name, _fmt(name)) for name in files}


def _fmt(name: str) -> Any:
    return "docx" if name.endswith(".docx") else "odt"


def _stream(result: Any, part: str | None = None) -> str:
    return "".join(unit.chars for unit in result.units if part is None or unit.part == part)


def _members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: archive.read(info) for info in archive.infolist()}


def _rezip(path: Path, members: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)


def _prefixes(data: bytes) -> dict[str, str]:
    """Every prefix of a part, read with the standard library instead of lxml."""
    found: dict[str, str] = {}
    for _event, item in ElementTree.iterparse(io.BytesIO(data), events=("start-ns",)):  # noqa: S314 - our own fixture
        prefix, uri = item  # pyright: ignore[reportGeneralTypeIssues] - start-ns gives (prefix, uri)
        if prefix:
            found[prefix] = uri
    return found


def _slot_value(element: Any, slot: str) -> str:
    if slot == "text":
        return element.text or ""
    if slot == "tail":
        return element.tail or ""
    return element.get(slot[1:]) or ""


def _anchored(result: Any) -> Iterator[tuple[str, str, Anchor]]:
    for unit in result.units:
        for char, anchor in zip(unit.chars, unit.anchors, strict=True):
            yield unit.part, char, anchor


# -- Task 1: parts, stream, anchors ------------------------------------------------------------


def test_every_marker_stands_in_the_stream_of_its_part(
    made: tuple[Path, list[tuple[str, str, str]]], results: dict[str, Any]
) -> None:
    parts = builder().OFFICE_PARTS
    _, cases = made
    checked = 0
    for name, case, marker in cases:
        part = parts[case]
        if not part.endswith(XML_PARTS):
            continue  # pixels or an OLE blob: no text stream, the hints and OCR cover them
        found = marker in _stream(results[name], part)
        assert found, f"marker {fingerprint(marker)} of {case} missing in {part}"
        checked += 1
    assert checked >= 50


def test_units_carry_one_anchor_and_one_element_per_character(results: dict[str, Any]) -> None:
    for name, result in results.items():
        for unit in result.units:
            same = len(unit.chars) == len(unit.anchors) == len(unit.elements)
            assert same, f"column lengths differ in {name}"
            assert unit.chars, f"empty unit in {name}"
            table = office.element_table(result.trees[unit.part])
            inside = all(0 <= index < len(table) for index in unit.elements)
            assert inside, f"element index out of the table in {name}"


def test_every_anchor_gives_back_its_character(
    made: tuple[Path, list[tuple[str, str, str]]], results: dict[str, Any]
) -> None:
    outdir, _ = made
    resolved = 0
    for name, result in results.items():
        members = _members(outdir / name)
        # A SECOND, independent parse of the same bytes: the anchor number must name the same
        # node there. Nothing is resolved through a string, so no prefix map is needed any more.
        roots = {part: etree.fromstring(members[part], make_parser()) for part in result.trees}
        tables = {part: list(root.iter()) for part, root in roots.items()}
        for part, char, anchor in _anchored(result):
            assert anchor.part == part, f"anchor part differs in {name}"
            inside = 0 <= anchor.element < len(tables[part])
            assert inside, f"element number outside the second parse in {name}"
            if anchor.offset is None:
                continue
            value = _slot_value(tables[part][anchor.element], anchor.slot)
            same = anchor.offset < len(value) and value[anchor.offset] == char
            assert same, f"anchor does not give back its character in {name} ({anchor.slot})"
            resolved += 1
    assert resolved > 5000


def test_every_text_node_of_every_part_is_in_the_stream(
    made: tuple[Path, list[tuple[str, str, str]]], results: dict[str, Any]
) -> None:
    """Counted with ElementTree: all .text and .tail of a part equal the anchored text characters."""
    outdir, _ = made
    for name, result in results.items():
        members = _members(outdir / name)
        for part in result.trees:
            root = ElementTree.fromstring(members[part])  # noqa: S314 - our own fixture
            expected = sum(len(node.text or "") + len(node.tail or "") for node in root.iter())
            got = sum(
                1
                for unit in result.units
                if unit.part == part
                for anchor in unit.anchors
                if anchor.slot in TEXT_SLOTS and anchor.offset is not None
            )
            assert got == expected, f"{name} {part}: {got} anchored text characters, {expected} in the part"


def test_every_xml_part_is_parsed_and_every_member_listed(
    made: tuple[Path, list[tuple[str, str, str]]], results: dict[str, Any]
) -> None:
    outdir, _ = made
    for name, result in results.items():
        members = _members(outdir / name)
        assert sorted(result.parts) == sorted(members), f"part list differs in {name}"
        xml = {part for part in members if part.endswith(XML_PARTS)}
        assert set(result.trees) == xml, f"parsed parts differ in {name}"


def test_choice_and_fallback_are_two_units(results: dict[str, Any]) -> None:
    result = results["docx_textbox.docx"]
    choice, fallback = MARKERS["docx_textbox_choice"], MARKERS["docx_textbox_fallback"]
    holders = [(index, choice in unit.chars, fallback in unit.chars) for index, unit in enumerate(result.units)]
    with_choice = [index for index, has, _ in holders if has]
    with_fallback = [index for index, _, has in holders if has]
    assert len(with_choice) == 1, f"choice marker {fingerprint(choice)} in {len(with_choice)} units"
    assert len(with_fallback) == 1, f"fallback marker {fingerprint(fallback)} in {len(with_fallback)} units"
    assert with_choice[0] < with_fallback[0], "choice must come before its fallback"
    assert with_choice[0] > 0, "the text box unit follows the main part"


def test_text_s_gives_synthetic_spaces_anchored_on_the_element(results: dict[str, Any]) -> None:
    result = results["odt_synthetic.odt"]
    unit = next(unit for unit in result.units if SYNTHETIC_TEXT in unit.chars)
    start = unit.chars.index(SYNTHETIC_TEXT) + len("Henrike")
    table = office.element_table(result.trees[unit.part])
    for position in range(start, start + 3):
        anchor, element = unit.anchors[position], table[unit.elements[position]]
        assert unit.chars[position] == " "
        assert anchor.offset is None
        # The anchor names the element by its number, so the element itself answers for the name.
        assert table[anchor.element] is element
        assert etree.QName(element).localname == "s"
    tab = start + 3 + len("Vollmer")
    assert unit.chars[tab] == "\t"
    assert unit.anchors[tab].offset is None
    assert etree.QName(table[unit.anchors[tab].element]).localname == "tab"


def test_paragraphs_end_in_a_line_border(results: dict[str, Any]) -> None:
    result = results["docx_props_neutral.docx"]
    main = result.units[0]
    assert main.part == "word/document.xml"
    borders = [position for position, char in enumerate(main.chars) if char == "\n"]
    assert len(borders) >= 2
    table = office.element_table(result.trees[main.part])
    for position in borders:
        assert main.anchors[position].offset is None
        assert etree.QName(table[main.elements[position]]).localname == "p"


def test_tail_characters_point_to_the_parent_element(results: dict[str, Any]) -> None:
    result = results["odt_synthetic.odt"]
    for unit in result.units:
        table = office.element_table(result.trees[unit.part])
        for anchor, index in zip(unit.anchors, unit.elements, strict=True):
            if anchor.slot != "tail":
                continue
            # The anchor names the CHILD whose tail the characters are, the column its PARENT.
            assert table[anchor.element].getparent() is table[index]


def test_reading_order_main_headers_notes_comments_text_boxes_rest(results: dict[str, Any]) -> None:
    docx = results["docx_header_title_page.docx"]
    assert [unit.part for unit in docx.units[:2]] == ["word/document.xml", "word/header1.xml"]
    comment = results["docx_comment.docx"]
    assert comment.units[0].part == "word/document.xml"
    assert comment.units[1].part == "word/comments.xml"
    odt = results["odt_header_first.odt"]
    first = MARKERS["odt_header_first"]
    header_units = [index for index, unit in enumerate(odt.units) if first in unit.chars]
    assert odt.units[0].part == "content.xml"
    assert len(header_units) == 1
    assert odt.units[header_units[0]].part == "styles.xml"
    assert [unit.part for unit in odt.units] == ["content.xml", "styles.xml", "styles.xml"]
    assert header_units == [2], "header-first follows the plain header, both before the remaining parts"
    glossary = results["docx_glossary.docx"]
    assert glossary.units[0].part == "word/document.xml"
    assert glossary.units[-1].part == "word/glossary/document.xml"
    note = results["odt_note.odt"]
    marker = MARKERS["odt_note"]
    holders = [index for index, unit in enumerate(note.units) if marker in unit.chars]
    assert holders, f"note {fingerprint(marker)} must be its own unit after the main text"
    assert holders[0] > 0, f"note {fingerprint(marker)} must be its own unit after the main text"
    annotation = results["odt_annotation.odt"]
    marker = MARKERS["odt_annotation"]
    holders = [index for index, unit in enumerate(annotation.units) if marker in unit.chars]
    assert holders, f"annotation {fingerprint(marker)} must be its own unit"
    assert holders[0] > 0, f"annotation {fingerprint(marker)} must be its own unit"


def test_unknown_xml_parts_are_read_and_binary_parts_only_listed(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(builder().make_docx_props_neutral())
    members = _members(source)
    unknown, blob = f"{CANARY}FREMDTEIL", f"{CANARY}BINAER"
    members["word/fremd.dat"] = f'<?xml version="1.0"?><Daten><Wert a="{unknown}"/></Daten>'.encode()
    members["word/blob.bin"] = b"\x00\x01\x02" + blob.encode()
    target = tmp_path / "extended.docx"
    _rezip(target, members)
    result = office.office_units(target, "docx")
    assert "word/fremd.dat" in result.trees
    found = unknown in _stream(result, "word/fremd.dat")
    assert found, f"attribute of an unknown part {fingerprint(unknown)} missing"
    assert "word/blob.bin" in result.parts
    assert "word/blob.bin" not in result.trees
    leaked = blob in _stream(result)
    assert not leaked, "a binary part must not be read as text"


def test_a_part_with_doctype_is_refused(made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path) -> None:
    outdir, _ = made
    members = _members(outdir / "docx_comment.docx")
    document = members["word/document.xml"]
    head, _, body = document.partition(b"?>")
    members["word/document.xml"] = head + b'?><!DOCTYPE w:document [<!ENTITY x "y">]>' + body
    target = tmp_path / "doctype.docx"
    _rezip(target, members)
    with pytest.raises(ValueError, match="part"):
        office.office_units(target, "docx")


def test_a_part_over_the_read_cap_is_refused(
    made: tuple[Path, list[tuple[str, str, str]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    outdir, _ = made
    monkeypatch.setattr(office, "PART_READ_LIMIT", 200)
    with pytest.raises(ValueError, match="cap"):
        office.office_units(outdir / "docx_comment.docx", "docx")


def test_colliding_member_names_are_refused(tmp_path: Path) -> None:
    source = tmp_path / "source.docx"
    source.write_bytes(builder().make_docx_props_neutral())
    members = _members(source)
    members["Word/Document.XML"] = members["word/document.xml"]
    target = tmp_path / "collision.docx"
    _rezip(target, members)
    with pytest.raises(ValueError, match="collide"):
        office.office_units(target, "docx")


def test_a_damaged_package_is_a_value_error(tmp_path: Path) -> None:
    target = tmp_path / "damaged.odt"
    target.write_bytes(b"PK\x03\x04 not a zip")
    with pytest.raises(ValueError, match="package"):
        office.office_units(target, "odt")


def test_office_reads_xml_only_through_the_one_parser() -> None:
    source = OFFICE_SOURCE.read_text(encoding="utf-8")
    assert source.count("XMLParser(") == 0
    assert "parse_part" in source
    assert "xmlcheck" in source


# -- Task 2: metadata and part hints -----------------------------------------------------------

# The hint words this plan reports; the display words (hidden_text, white_text, tiny_text,
# unused_header_footer) are plan 03-07, image_text_ocr is the OCR path.
PLAN_WORDS = frozenset(
    {"comments", "tracked_changes", "document_properties", "embedded_object", "alt_text", "field_code", "hidden_part"}
)
# Word -> (files that must report it, counterpart files of the same construction that must not).
POSITIVE_AND_COUNTERPART = {
    "comments": (("docx_comment.docx", "odt_annotation.odt"), ("docx_props_neutral.docx", "odt_meta_neutral.odt")),
    "tracked_changes": (
        ("docx_tracked_delete.docx", "odt_tracked_delete.odt"),
        ("docx_props_neutral.docx", "odt_meta_neutral.odt"),
    ),
    "document_properties": (
        ("docx_properties.docx", "docx_people.docx", "odt_meta_creator.odt"),
        ("docx_props_neutral.docx", "odt_meta_neutral.odt"),
    ),
    "embedded_object": (("docx_ole.docx",), ("docx_image.docx", "docx_alt_text.docx")),
    "alt_text": (("docx_alt_text.docx", "odt_svg.odt"), ("docx_image.docx", "odt_text_box.odt")),
    "field_code": (
        ("docx_field_simple.docx", "docx_field_instr.docx", "docx_sdt.docx", "odt_variable.odt"),
        ("docx_props_neutral.docx", "odt_hidden_text.odt", "odt_conditional.odt"),
    ),
    "hidden_part": (
        ("docx_glossary.docx", "docx_custom_xml.docx", "docx_doc_var.docx"),
        ("docx_header_even.docx", "docx_props_neutral.docx"),
    ),
}


def _words(result: Any) -> set[str]:
    return {hint.type.value for hint in result.hints}


def _count(result: Any, word: str) -> int:
    return sum(hint.count for hint in result.hints if hint.type.value == word)


def test_every_office_word_of_class_hints_is_a_hint_type() -> None:

    words = {word for case, word in CLASS_HINTS.items() if case.startswith(("docx_", "odt_"))}
    assert words <= {member.value for member in HintType}
    assert words >= PLAN_WORDS


def test_each_fixture_reports_exactly_the_plan_words_its_classes_expect(
    made: tuple[Path, list[tuple[str, str, str]]], results: dict[str, Any]
) -> None:

    _, cases = made
    expected: dict[str, set[str]] = {}
    for name, case, _marker in cases:
        word = CLASS_HINTS.get(case)
        expected.setdefault(name, set())
        if word in PLAN_WORDS:
            expected[name].add(word)
    for name, words in expected.items():
        got = _words(results[name]) & PLAN_WORDS
        assert got == words, f"{name}: reported {sorted(got)}, expected {sorted(words)}"


@pytest.mark.parametrize("word", sorted(POSITIVE_AND_COUNTERPART))
def test_hint_positive_and_counterpart(word: str, results: dict[str, Any]) -> None:
    positives, counterparts = POSITIVE_AND_COUNTERPART[word]
    for name in positives:
        assert word in _words(results[name]), f"{word} missing in {name}"
    for name in counterparts:
        assert word not in _words(results[name]), f"{word} is a false alarm in {name}"


def test_hint_counts_are_the_number_of_places(results: dict[str, Any]) -> None:
    assert _count(results["docx_comment.docx"], "comments") == 1
    assert _count(results["odt_annotation.odt"], "comments") == 1
    assert _count(results["docx_tracked_delete.docx"], "tracked_changes") == 2  # one w:ins, one w:del
    assert _count(results["odt_tracked_delete.odt"], "tracked_changes") == 1
    assert _count(results["docx_properties.docx"], "document_properties") == 3  # creator, company, custom
    assert _count(results["docx_people.docx"], "document_properties") == 1
    assert _count(results["odt_meta_creator.odt"], "document_properties") == 1
    assert _count(results["docx_alt_text.docx"], "alt_text") == 1  # one drawing with descr and title
    assert _count(results["odt_svg.odt"], "alt_text") == 2
    assert _count(results["docx_sdt.docx"], "field_code") == 1
    assert _count(results["docx_ole.docx"], "embedded_object") == 1


def test_hints_carry_no_text(results: dict[str, Any]) -> None:

    assert [item.name for item in dataclasses.fields(Hint)] == ["type", "page", "rect", "count"]
    for name, result in results.items():
        for hint in result.hints:
            assert hint.page is None, f"office hint with a page in {name}"
            assert hint.rect is None, f"office hint with a rect in {name}"
            assert set(hint.to_answer()) == {"type", "page", "rect", "count"}
            words = {hint.type.value for hint in result.hints}
            assert len(words) == len(result.hints), f"a word twice in {name}"


def _extended(tmp_path: Path, source: bytes, suffix: str, extra: dict[str, bytes]) -> Any:
    base = tmp_path / f"base{suffix}"
    base.write_bytes(source)
    members = _members(base)
    members.update(extra)
    target = tmp_path / f"extended{suffix}"
    _rezip(target, members)
    return office.office_units(base, _fmt(suffix)), office.office_units(target, _fmt(suffix))


def test_odt_object_folder_is_an_embedded_object(tmp_path: Path) -> None:
    content = (
        b'<?xml version="1.0"?><office:document-content '
        b'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"/>'
    )
    base, extended = _extended(tmp_path, builder().make_odt_meta_neutral(), ".odt", {"Object 1/content.xml": content})
    assert "embedded_object" not in _words(base)
    assert _count(extended, "embedded_object") == 1


def test_unreferenced_part_and_thumbnail_are_hidden_parts(tmp_path: Path) -> None:
    extra = {"word/stray.xml": b'<?xml version="1.0"?><Rest/>', "docProps/thumbnail.jpeg": b"\xff\xd8\xff"}
    base, extended = _extended(tmp_path, builder().make_docx_props_neutral(), ".docx", extra)
    assert "hidden_part" not in _words(base)
    assert _count(extended, "hidden_part") == 2


def test_odt_part_missing_in_the_manifest_is_a_hidden_part(tmp_path: Path) -> None:
    extra = {"Thumbnails/thumbnail.png": b"\x89PNG\r\n\x1a\n"}
    base, extended = _extended(tmp_path, builder().make_odt_meta_neutral(), ".odt", extra)
    assert "hidden_part" not in _words(base)
    assert _count(extended, "hidden_part") == 1
