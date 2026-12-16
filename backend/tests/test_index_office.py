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
from pii_redaction_backend.index.model import Anchor
from pii_redaction_backend.intake.xmlcheck import make_parser
from tests.conftest import ci_module
from tests.index_markers import CANARY, MARKERS, SYNTHETIC_TEXT, fingerprint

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
        roots = {part: etree.fromstring(members[part], make_parser()) for part in result.trees}
        maps = {part: _prefixes(members[part]) for part in result.trees}
        for part, char, anchor in _anchored(result):
            assert anchor.part == part, f"anchor part differs in {name}"
            if anchor.offset is None:
                continue
            hits = roots[part].getroottree().xpath(anchor.path, namespaces=maps[part])
            assert len(hits) == 1, f"path resolves to {len(hits)} nodes in {name}"
            value = _slot_value(hits[0], anchor.slot)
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
        assert anchor.path.endswith("text:s")
        assert etree.QName(element).localname == "s"
    tab = start + 3 + len("Vollmer")
    assert unit.chars[tab] == "\t"
    assert unit.anchors[tab].offset is None
    assert unit.anchors[tab].path.endswith("text:tab")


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
            owner = result.trees[unit.part].getroottree().xpath(anchor.path, namespaces=_namespace_map(result, unit))
            assert table[index] is owner[0].getparent()


def _namespace_map(result: Any, unit: Any) -> dict[str, str]:
    root = result.trees[unit.part]
    return {prefix: uri for prefix, uri in root.nsmap.items() if prefix}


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
