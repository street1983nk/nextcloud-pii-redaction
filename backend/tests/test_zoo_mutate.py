"""The mutation builder of the leak zoo puts a leak where its class says it stands (plan 05-19).

ci/zoo/mutate.py takes a clean counterpart and the mutation entry of a class in
ci/zoo/classes.json and gives back two paths: red is the mutated file, green is the
counterpart it came from, untouched. A mutation is worth something only when the marker
really stands where the class says, so every case here asks the channel of the class in
ci/zoo/proof.py and never the builder (T-05-68), and the same channel has to find nothing
in the counterpart.

    the ZIP kinds   run against ci/zoo/files/stage_b_neutral.docx, a file Word wrote. A part
                    the counterpart does not carry needs a content type, a relationship and
                    a place that uses it, otherwise no program reads it; package_problems()
                    asks for all three with a parser the builder does not have.
    the ODF kind    runs against a small package written here, because the ODT counterpart
                    of stage A stands in the zoo of a run only. The run on the real one is
                    part of plan 05-20.
    the PDF kinds   are orders to qpdf, which this machine need not have. The order itself is
                    text and is checked here: DOCUMENT_JSON is a small file in the JSON form of
                    qpdf, FakeQpdf answers the two calls of the builder with it and applies the
                    update the way qpdf does (an object of the update replaces the object of
                    the file), and pdf_of() writes the result as a plain PDF the channels read.
                    The run with the real qpdf is part of plan 05-20.

No marker value stands in this module and no assert line carries one (T-04-04).
"""

import ast
import base64
import hashlib
import io
import json
import posixpath
import re
import sys
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned
from PIL import Image
from pypdf import PdfReader

from tests import zoo_engine
from tests.conftest import CI_ROOT, ci_module
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.test_zoo_cropped_image import RATIO_TOLERANCE, crop_of, dark_bands, geometry_problems, ratio_gap
from tests.test_zoo_independence import watched_files
from tests.zoo_markers import CLASSES_JSON, classes, fingerprint

THIS_FILE = Path(__file__)
ZOO = CI_ROOT / "zoo"
NEUTRAL_DOCX = ZOO / "files" / "stage_b_neutral.docx"

STRUCTURE_KIND: Final = "pdf_structure_insert"
STREAM_KIND: Final = "pdf_stream_insert"
IMAGE_KIND: Final = "image_layer_insert"
REVISION_KIND: Final = "pdf_revision_append"
ZIP_KIND: Final = "zip_member_replace"
ODF_KIND: Final = "odf_member_replace"
CONTENT_TYPES: Final = "[Content_Types].xml"
DOCUMENT: Final = "word/document.xml"
DOCUMENT_RELS: Final = "word/_rels/document.xml.rels"
NS: Final = {
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "ds": "http://schemas.openxmlformats.org/officeDocument/2006/customXml",
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
}
OFFICE_REL: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WIRED: Final = frozenset({CONTENT_TYPES, DOCUMENT, DOCUMENT_RELS})

# Which parts of the package a mutation may change or add, by key. Everything else has to
# be the counterpart byte for byte, so this table is the whole reach of the builder.
TOUCHED: Final[dict[str, frozenset[str]]] = {
    "docx_cropped_image": WIRED | {"word/media/image1.png"},
    "docx_textbox_fallback": frozenset({DOCUMENT}),
    "docx_smartart": WIRED
    | {
        "word/diagrams/data1.xml",
        "word/diagrams/layout1.xml",
        "word/diagrams/quickStyle1.xml",
        "word/diagrams/colors1.xml",
    },
    "docx_chart_cache": WIRED | {"word/charts/chart1.xml"},
    "docx_data_binding": WIRED | {"customXml/item1.xml", "customXml/itemProps1.xml", "customXml/_rels/item1.xml.rels"},
    # A glossary hangs on the document part by its relationship alone, no text refers to it.
    "docx_glossary": frozenset({CONTENT_TYPES, DOCUMENT_RELS, "word/glossary/document.xml"}),
    "docx_header_variants": WIRED | {"word/header2.xml", "word/settings.xml"},
    "docx_properties": frozenset({"docProps/core.xml"}),
    "odt_conditional_text": frozenset({"content.xml"}),
    "odt_meta_thumbnail": frozenset({"meta.xml"}),
}
# The part a class adds, what the package has to say it is, and the relationship to it.
ADDED: Final[dict[str, tuple[str, str]]] = {
    "docx_cropped_image": ("image/png", f"{OFFICE_REL}/image"),
    "docx_smartart": (
        "application/vnd.openxmlformats-officedocument.drawingml.diagramData+xml",
        f"{OFFICE_REL}/diagramData",
    ),
    "docx_chart_cache": ("application/vnd.openxmlformats-officedocument.drawingml.chart+xml", f"{OFFICE_REL}/chart"),
    "docx_data_binding": ("application/xml", f"{OFFICE_REL}/customXml"),
    "docx_glossary": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document.glossary+xml",
        f"{OFFICE_REL}/glossaryDocument",
    ),
    "docx_header_variants": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml",
        f"{OFFICE_REL}/header",
    ),
}
# The added parts nothing in the text of the document has to name by a relationship id.
BY_RELATIONSHIP_ALONE: Final = frozenset({"docx_glossary", "docx_data_binding"})


def builder() -> ModuleType:
    """ci/zoo/mutate.py, the module under test."""
    return ci_module("zoo/mutate")


def keys_of(*kinds: str) -> list[str]:
    """The keys of the table whose mutation is of one of the kinds; the table decides, not a list here."""
    return [key for key, entry in classes().items() if entry["mutation"] and entry["mutation"]["kind"] in kinds]


def cases_of(*kinds: str) -> list[str]:
    """keys_of() for a parametrisation, which is read when this module is imported.

    The test stage of the image has no ci/, and pytest imports every module before -m deselects
    (tests/test_collection_reads_no_files.py). A missing table is no case there and never an import
    error; that no case is missing in the repository is held by
    test_the_cases_of_this_file_are_all_the_keys_of_the_table.
    """
    try:
        return keys_of(*kinds)
    except OSError:
        return []


def members(blob: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        return {info.filename: package.read(info) for info in package.infolist()}


def tree(data: bytes) -> Any:
    return etree.fromstring(data, etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False))


def asked(key: str) -> dict[str, Any]:
    """The entry of a class cut down to the slots its mutation puts in, every channel of them kept."""
    entry = classes()[key]
    slots = set(entry["mutation"]["slots"])
    channels = [
        {**channel, "slots": [slot for slot in channel["slots"] if slot in slots]}
        for channel in entry["proof"]
        if slots & set(channel["slots"])
    ]
    return {**entry, "proof": channels, "markers": {slot: entry["markers"][slot] for slot in sorted(slots)}}


def markers_in(blob: bytes) -> set[str]:
    """Every marker of the whole table that stands in a member of a package, by fingerprint."""
    parts = members(blob).values()
    every = {value for entry in classes().values() for value in entry["markers"].values()}
    return {fingerprint(value) for value in every if any(proof().raw_hit(part, value)[0] for part in parts)}


def small_odt(folder: Path, creator: str = "") -> Path:
    """A minimal ODT with the parts a mutation touches; creator stands in meta.xml when it is given."""
    space = " ".join(f'xmlns:{name}="{NS[name]}"' for name in ("office", "text"))
    meta = f'<dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/">{creator}</dc:creator>' if creator else ""
    head = '<?xml version="1.0" encoding="UTF-8"?>'
    path = folder / "small.odt"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("mimetype", "application/vnd.oasis.opendocument.text", zipfile.ZIP_STORED)
        package.writestr(
            "content.xml",
            f"{head}<office:document-content {space}><office:body><office:text><text:p>Ein Vermerk.</text:p>"
            "</office:text></office:body></office:document-content>",
        )
        package.writestr(
            "meta.xml", f"{head}<office:document-meta {space}><office:meta>{meta}</office:meta></office:document-meta>"
        )
        package.writestr(
            "META-INF/manifest.xml",
            f'{head}<m:manifest xmlns:m="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>',
        )
    return path


def repacked(source: Path, target: Path, change: Mapping[str, bytes]) -> Path:
    parts = {**members(source.read_bytes()), **change}
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as package:
        for name, data in parts.items():
            package.writestr(name, data)
    return target


def counterpart(key: str, folder: Path) -> Path:
    return NEUTRAL_DOCX if classes()[key]["format"] == "docx" else small_odt(folder, "Sachbearbeitung")


def mutated(key: str, folder: Path) -> Any:
    """The one mutation of a key, built out of its counterpart into a folder of its own."""
    out = folder / "red"
    out.mkdir(exist_ok=True)
    built = builder().mutate(key, counterpart(key, folder), out)
    assert len(built) == 1
    return built[0]


# -- what a program asks of a package --------------------------------------------------------


def relationships(parts: Mapping[str, bytes], owner: str) -> dict[str, tuple[str, str]]:
    """Relationship id to (type, member) for one owner part, "" for the package itself."""
    folder, name = posixpath.split(owner)
    data = parts.get(posixpath.join(folder, "_rels", f"{name}.rels"))
    if data is None:
        return {}
    return {
        one.get("Id"): (one.get("Type"), posixpath.normpath(posixpath.join(folder, one.get("Target"))))
        for one in tree(data).findall("rel:Relationship", NS)
    }


def content_type(parts: Mapping[str, bytes], member: str) -> str | None:
    """What the package says a part is: its own entry first, then the one of its extension."""
    root = tree(parts[CONTENT_TYPES])
    for one in root.findall("ct:Override", NS):
        if one.get("PartName") == f"/{member}":
            return one.get("ContentType")
    for one in root.findall("ct:Default", NS):
        if one.get("Extension") == member.rpartition(".")[2]:
            return one.get("ContentType")
    return None


def package_problems(parts: Mapping[str, bytes]) -> list[str]:
    """Why a program would not read every part of this package; empty is clean."""
    problems: list[str] = []
    reached: set[str] = set()
    waiting = [""]
    while waiting:
        owner = waiting.pop()
        for number, (_, member) in relationships(parts, owner).items():
            if member not in parts:
                problems.append(f"{owner or 'the package'}: {number} leads to a part that is not there")
            elif member not in reached:
                reached.add(member)
                waiting.append(member)
    for name, data in parts.items():
        if name.endswith((".xml", ".rels")):
            try:
                tree(data)
            except etree.XMLSyntaxError:
                problems.append(f"{name}: no XML")
        if name == CONTENT_TYPES or name.endswith(".rels"):
            continue
        if name not in reached:
            problems.append(f"{name}: no relationship leads here")
        if content_type(parts, name) is None:
            problems.append(f"{name}: no content type")
    used = set(re.findall(rb'\br:(?:id|embed|dm|lo|qs|cs)="([^"]+)"', parts[DOCUMENT]))
    for number in sorted(used - {number.encode() for number in relationships(parts, DOCUMENT)}):
        problems.append(f"the document names the relationship {number.decode()} and has none of it")
    return problems


def test_the_package_check_sees_a_part_nobody_can_reach() -> None:
    parts = members(NEUTRAL_DOCX.read_bytes())

    clean = package_problems(parts)
    lonely = package_problems({**parts, "word/header2.xml": b"<x/>", "word/a.png": b"", "word/b.xml": b"<x>"})
    torn = package_problems({name: data for name, data in parts.items() if name != "word/styles.xml"})
    dangling = package_problems({**parts, DOCUMENT: b'<x xmlns:r="urn:r" r:id="rId99"/>'})

    assert clean == []
    assert "word/header2.xml: no relationship leads here" in lonely
    assert "word/a.png: no content type" in lonely
    assert "word/b.xml: no XML" in lonely
    assert [text for text in torn if "leads to a part that is not there" in text]
    assert dangling == ["the document names the relationship rId99 and has none of it"]


# -- the ZIP kinds ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", cases_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_red_proves_the_class_through_its_own_channel(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    entry = asked(key)

    result = proof().probe(entry, one.red.read_bytes())
    problems = zoo_engine.judge(proof(), key, entry, result)
    slots = entry["mutation"]["slots"]

    assert (one.key, [one.slot]) == (key, slots)
    assert problems == []


@pytest.mark.parametrize("key", cases_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_green_shows_the_same_channel_nothing(key: str, tmp_path: Path) -> None:
    source = counterpart(key, tmp_path)
    before = hashlib.sha256(source.read_bytes()).hexdigest()

    one = mutated(key, tmp_path)
    result = proof().probe(asked(key), one.green.read_bytes())

    # A picture channel has no picture to read in the counterpart and has to say so; every
    # other channel reads the parts it names and refuses nothing.
    pictures = {channel["kind"] for channel in asked(key)["proof"]} == {"embedded_image_ocr"}
    assert result.found == frozenset()
    assert result.refused == (("no image to read in this file",) if pictures else ())
    assert one.green != one.red
    assert hashlib.sha256(one.green.read_bytes()).hexdigest() == before


@pytest.mark.parametrize("key", cases_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_red_changes_the_parts_of_its_class_and_no_other(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    red, green = members(one.red.read_bytes()), members(one.green.read_bytes())

    changed = {name for name in red if green.get(name) != red[name]}

    assert set(TOUCHED) == set(keys_of(ZIP_KIND, ODF_KIND))
    assert changed == TOUCHED[key]
    # The parts of the counterpart keep their order, and what is new stands behind them.
    assert list(red)[: len(green)] == list(green)


@pytest.mark.parametrize("key", cases_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_red_carries_the_slot_of_the_mutation_and_no_other_marker(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    entry = classes()[key]
    in_pixels = one.slot == "cropped_margin"

    found = markers_in(one.red.read_bytes())

    # The canary of the cropped picture stands in its pixels and in no byte of the package.
    expected = set() if in_pixels else {fingerprint(entry["markers"][one.slot])}
    assert found == expected
    assert one.fingerprint == fingerprint(entry["markers"][one.slot])


@pytest.mark.parametrize("key", cases_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_two_builds_give_the_same_bytes(key: str, tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    source = counterpart(key, tmp_path)

    first = builder().mutate(key, source, tmp_path / "a")[0]
    second = builder().mutate(key, source, tmp_path / "b")[0]

    assert first.red.read_bytes() == second.red.read_bytes()


@pytest.mark.parametrize("key", cases_of(ZIP_KIND))
def test_zip_red_is_a_package_whose_every_part_a_program_reaches(key: str, tmp_path: Path) -> None:
    parts = members(mutated(key, tmp_path).red.read_bytes())

    assert package_problems(parts) == []


@pytest.mark.parametrize("key", sorted(ADDED))
def test_zip_a_part_the_counterpart_lacked_gets_its_content_type_and_its_relationship(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    member = classes()[key]["mutation"]["members"][0]
    kind, relation = ADDED[key]
    green, red = members(one.green.read_bytes()), members(one.red.read_bytes())

    links = {number: said for number, said in relationships(red, DOCUMENT).items() if said == (relation, member)}

    assert member not in green
    assert member in red
    assert content_type(red, member) == kind
    assert len(links) == 1
    # A picture, a chart, a diagram and a header are read where the text names them.
    named = f'="{next(iter(links))}"'.encode() in red[DOCUMENT]
    assert named is (key not in BY_RELATIONSHIP_ALONE)


def test_zip_the_cropped_picture_hides_the_canary_line_and_shows_the_other(tmp_path: Path) -> None:
    parts = members(mutated("docx_cropped_image", tmp_path).red.read_bytes())
    image = Image.open(io.BytesIO(parts["word/media/image1.png"]))
    crop = crop_of(parts[DOCUMENT])

    problems = geometry_problems(image.size[1], dark_bands(image), crop.sides)

    assert problems == []
    assert ratio_gap(image.size[0], image.size[1], crop) <= RATIO_TOLERANCE


def test_zip_the_fallback_of_the_text_box_carries_the_canary_and_the_choice_does_not(tmp_path: Path) -> None:
    key = "docx_textbox_fallback"
    parts = members(mutated(key, tmp_path).red.read_bytes())
    value = classes()[key]["markers"]["fallback"]
    root = tree(parts[DOCUMENT])

    choice = "".join(root.xpath("//mc:Choice//w:t/text()", namespaces=NS))
    fallback = "".join(root.xpath("//mc:Fallback//w:t/text()", namespaces=NS))
    split = (value in choice, value in fallback)

    assert split == (False, True)
    assert choice.strip() != ""


def test_zip_the_bound_control_shows_another_word_than_the_part_it_is_bound_to(tmp_path: Path) -> None:
    key = "docx_data_binding"
    parts = members(mutated(key, tmp_path).red.read_bytes())
    value = classes()[key]["markers"]["custom_xml"]
    binding = tree(parts[DOCUMENT]).find(".//w:sdt/w:sdtPr/w:dataBinding", NS)
    store = tree(parts["customXml/itemProps1.xml"]).get(f"{{{NS['ds']}}}itemID")
    item = tree(parts["customXml/item1.xml"])

    prefix, _, space = binding.get(f"{{{NS['w']}}}prefixMappings").partition("=")
    bound = item.xpath(binding.get(f"{{{NS['w']}}}xpath"), namespaces={prefix.removeprefix("xmlns:"): space.strip("'")})
    shown = "".join(tree(parts[DOCUMENT]).xpath("//w:sdtContent//w:t/text()", namespaces=NS))
    leaks = (value == bound[0].text, value in shown)

    # The path of the binding leads to the canary, and the page says something else.
    assert binding.get(f"{{{NS['w']}}}storeItemID") == store
    assert leaks == (True, False)
    assert shown != ""


def test_zip_the_even_header_is_switched_on(tmp_path: Path) -> None:
    parts = members(mutated("docx_header_variants", tmp_path).red.read_bytes())
    settings = tree(parts["word/settings.xml"])
    names = [etree.QName(one).localname for one in settings]

    reference = tree(parts[DOCUMENT]).find(".//w:sectPr/w:headerReference", NS)

    # Without the switch Word keeps the part and never shows it; the schema wants it in front.
    assert names.count("evenAndOddHeaders") == 1
    assert names.index("evenAndOddHeaders") < names.index("characterSpacingControl")
    assert reference.get(f"{{{NS['w']}}}type") == "even"


def test_zip_the_even_header_is_switched_on_in_settings_libreoffice_wrote_as_well(tmp_path: Path) -> None:
    """The DOCX counterpart of stage A carries no characterSpacingControl, only the compat block."""
    settings = members(NEUTRAL_DOCX.read_bytes())["word/settings.xml"]
    bare = re.sub(rb"<w:characterSpacingControl[^>]*/>", b"", settings)
    source = repacked(NEUTRAL_DOCX, tmp_path / "stage_a.docx", {"word/settings.xml": bare})

    built = builder().mutate("docx_header_variants", source, tmp_path / "red")[0]
    names = [etree.QName(one).localname for one in tree(members(built.red.read_bytes())["word/settings.xml"])]

    assert bare != settings
    assert names.index("evenAndOddHeaders") < names.index("compat")


# -- the ODF kind ----------------------------------------------------------------------------


def test_odf_the_false_branch_carries_the_canary_and_the_page_shows_the_true_one(tmp_path: Path) -> None:
    key = "odt_conditional_text"
    parts = members(mutated(key, tmp_path).red.read_bytes())
    value = classes()[key]["markers"]["condition_false"]
    field = tree(parts["content.xml"]).find(".//office:text//text:conditional-text", NS)

    text = f"{{{NS['text']}}}"
    where = (field.get(f"{text}string-value-if-false") == value, field.text == value)

    assert where == (True, False)
    assert field.text == field.get(f"{text}string-value-if-true")


@pytest.mark.parametrize("creator", ["", "Sachbearbeitung"])
def test_odf_the_creator_is_replaced_or_added_and_stands_once(creator: str, tmp_path: Path) -> None:
    key = "odt_meta_thumbnail"
    built = builder().mutate(key, small_odt(tmp_path, creator), tmp_path / "red")[0]
    parts = members(built.red.read_bytes())
    found = tree(parts["meta.xml"]).findall(".//{http://purl.org/dc/elements/1.1/}creator")

    right = [one.text == classes()[key]["markers"]["meta_creator"] for one in found]

    assert right == [True]


def test_odf_the_mimetype_stays_first_and_stored(tmp_path: Path) -> None:
    with zipfile.ZipFile(mutated("odt_conditional_text", tmp_path).red) as package:
        first = package.infolist()[0]

    assert (first.filename, first.compress_type) == ("mimetype", zipfile.ZIP_STORED)


# -- the PDF kinds: a small file in the JSON form of qpdf, and what stands in for qpdf ---------

# One page with inherited resources and an inherited page size, tagged, as LibreOffice writes it;
# the shape was read off the output of qpdf 12.4.2 over such a file on 30.12.2026.
DOCUMENT_JSON: Final[dict[str, Any]] = {
    "qpdf": [
        {
            "jsonversion": 2,
            "pdfversion": "1.7",
            "pushedinheritedpageresources": False,
            "calledgetallpages": False,
            "maxobjectid": 9,
        },
        {
            "obj:1 0 R": {"value": {"/Type": "/Page", "/Parent": "3 0 R", "/Contents": "2 0 R", "/StructParents": 0}},
            "obj:2 0 R": {
                "stream": {
                    "dict": {},
                    "data": base64.b64encode(b"BT /F1 12 Tf 56 700 Td (Ein Vermerk.) Tj ET").decode(),
                }
            },
            "obj:3 0 R": {
                "value": {
                    "/Type": "/Pages",
                    "/Count": 1,
                    "/Kids": ["1 0 R"],
                    "/MediaBox": [0, 0, 595.25, 842],
                    "/Resources": "4 0 R",
                }
            },
            "obj:4 0 R": {"value": {"/Font": "5 0 R", "/ProcSet": ["/PDF", "/Text"]}},
            "obj:5 0 R": {"value": {"/F1": "6 0 R"}},
            "obj:6 0 R": {"value": {"/Type": "/Font", "/Subtype": "/Type1", "/BaseFont": "/Helvetica"}},
            "obj:7 0 R": {
                "value": {
                    "/Type": "/Catalog",
                    "/Pages": "3 0 R",
                    "/Lang": "u:de-DE",
                    "/MarkInfo": {"/Marked": True},
                    "/StructTreeRoot": "8 0 R",
                }
            },
            "obj:8 0 R": {"value": {"/Type": "/StructTreeRoot", "/K": ["9 0 R"]}},
            "obj:9 0 R": {"value": {"/Type": "/StructElem", "/S": "/Document", "/P": "8 0 R", "/Pg": "1 0 R"}},
            "trailer": {"value": {"/Root": "7 0 R", "/Size": 10}},
        },
    ]
}
# The channels that stay silent on a mutation although the table names them for the class, with
# the reason. Z02: the canary stands in the entry /ActualText alone, and neither pypdf nor
# pdfminer.six reads that entry; the zoo file of the class carries it in the painted text
# (AR-04-04). The silence is a promise of its own below.
SILENT: Final[dict[str, frozenset[str]]] = {"pdf_actualtext": frozenset({"pdf_text_two"})}


def pdf_value(value: Any) -> str:
    """One value of the qpdf JSON as PDF syntax."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return f"[{' '.join(pdf_value(one) for one in value)}]"
    if isinstance(value, dict):
        return f"<<{' '.join(f'{key} {pdf_value(one)}' for key, one in value.items())}>>"
    if value.startswith("/") or re.fullmatch(r"\d+ \d+ R", value):
        return value
    kind, _, text = value.partition(":")
    if kind == "b":
        return f"<{text}>"
    if kind != "u" or set(text) & set("()\\"):
        raise ValueError("a string this writer does not know")
    return f"({text})"


def pdf_of(objects: Mapping[str, Any]) -> bytes:
    """The objects of a qpdf JSON as a plain PDF: no compression, one cross reference table."""
    out = bytearray(b"%PDF-1.7\n")
    places: dict[int, int] = {}
    for name, said in objects.items():
        if name == "trailer":
            continue
        number = int(name.removeprefix("obj:").split()[0])
        places[number] = len(out)
        if "stream" in said:
            data = base64.b64decode(said["stream"]["data"])
            head = pdf_value({**said["stream"]["dict"], "/Length": len(data)}).encode()
            body = head + b"\nstream\n" + data + b"\nendstream"
        else:
            body = pdf_value(said["value"]).encode()
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    start = len(out)
    size = max(places) + 1
    lines = [b"0000000000 65535 f "] + [
        f"{places[number]:010d} 00000 n ".encode() if number in places else b"0000000000 00000 f "
        for number in range(1, size)
    ]
    trailer = pdf_value({**objects["trailer"]["value"], "/Size": size}).encode()
    out += f"xref\n0 {size}\n".encode() + b"\n".join(lines) + b"\ntrailer\n" + trailer
    return bytes(out + f"\nstartxref\n{start}\n%%EOF\n".encode())


def objects_of(document: Mapping[str, Any], update: str = "") -> dict[str, Any]:
    """The objects of a file after an update: an object the update names replaces the old one."""
    changes = json.loads(update)["qpdf"] if update else [{"jsonversion": 2}, {}]
    assert changes[0]["jsonversion"] == 2
    return {**document["qpdf"][1], **changes[1]}


class FakeQpdf:
    """Answers the builder the way qpdf does, for one document, and keeps what it was asked."""

    def __init__(self, module: ModuleType, document: Mapping[str, Any] = DOCUMENT_JSON) -> None:
        self.module = module
        self.document = document
        self.calls: list[list[str]] = []
        self.updates: list[str] = []

    def __call__(self, argv: Sequence[str], timeout_s: float) -> str:
        assert timeout_s > 0
        self.calls.append(list(argv))
        target = Path(argv[-1])
        if argv[0] != self.module.QPDF:
            files = target / "files"
            files.mkdir(parents=True, exist_ok=True)
            (files / "pdf_mrc_substitute.pdf").write_bytes(pdf_of(self.document["qpdf"][1]))
            return "ok"
        if "--json-output" in argv:
            target.write_text(json.dumps(self.document), encoding="utf-8", newline="\n")
            return "ok"
        order = next(one for one in argv if one.startswith("--update-from-json="))
        self.updates.append(Path(order.partition("=")[2]).read_text(encoding="utf-8"))
        target.write_bytes(pdf_of(objects_of(self.document, self.updates[-1])))
        return "ok"

    @property
    def options(self) -> list[str]:
        """The switches of the last writing call, without the files and without the update."""
        return [one for one in self.calls[-1][2:-1] if not one.startswith("--update-from-json=")]


def neutral_pdf(folder: Path) -> Path:
    path = folder / "neutral.pdf"
    path.write_bytes(pdf_of(DOCUMENT_JSON["qpdf"][1]))
    return path


def written(key: str, folder: Path, document: Mapping[str, Any] = DOCUMENT_JSON) -> tuple[Any, FakeQpdf]:
    """The one mutation of a PDF key, through the whole builder with the stand in for qpdf."""
    module = builder()
    fake = FakeQpdf(module, document)
    built = module.mutate(key, neutral_pdf(folder), folder / "red", run=fake)
    assert len(built) == 1
    return built[0], fake


PDF_KEYS: Final = tuple(cases_of(STRUCTURE_KIND, STREAM_KIND))


@pytest.mark.parametrize("key", PDF_KEYS)
def test_pdf_red_proves_the_class_through_its_own_channel(key: str, tmp_path: Path) -> None:
    one, _ = written(key, tmp_path)

    red = proof().probe(asked(key), one.red.read_bytes())
    green = proof().probe(asked(key), one.green.read_bytes())
    silent = {answer.kind for answer in red.channels if not answer.found}

    assert red.refused == ()
    assert silent == SILENT.get(key, frozenset())
    assert {answer.kind for answer in red.channels if answer.proved} != set()
    # The same channels read the counterpart to its end and find nothing.
    assert (green.found, green.refused) == (frozenset(), ())


@pytest.mark.parametrize("key", PDF_KEYS)
def test_pdf_red_keeps_the_text_of_the_counterpart_and_carries_one_marker(key: str, tmp_path: Path) -> None:
    one, fake = written(key, tmp_path)
    entry = classes()[key]
    every = {value for other in classes().values() for value in other["markers"].values()}
    text = PdfReader(one.red).pages[0].extract_text()

    found = {fingerprint(value) for value in every if proof().raw_hit(one.red.read_bytes(), value)[0]}
    orders = "".join(" ".join(call) for call in fake.calls)
    told = sorted(fingerprint(value) for value in every if value in orders)

    assert found == {fingerprint(entry["markers"][one.slot])}
    assert one.fingerprint in found
    assert "Ein Vermerk." in text
    # A command line is readable for everybody on the machine and lands in logs.
    assert told == []


@pytest.mark.parametrize("key", PDF_KEYS)
def test_pdf_the_order_changes_no_object_it_does_not_have_to(key: str, tmp_path: Path) -> None:
    """The old streams, fonts and structure elements are not part of the order at all."""
    _, fake = written(key, tmp_path)
    before = DOCUMENT_JSON["qpdf"][1]
    changed = json.loads(fake.updates[0])["qpdf"][1]

    touched = {name for name in changed if name in before}

    # The page, the page tree, the catalog and the root of the structure tree; nothing else.
    assert touched <= {"obj:1 0 R", "obj:3 0 R", "obj:7 0 R", "obj:8 0 R"}
    assert "trailer" not in changed


# -- Z02: the value in the entry, and another word on the page (AR-04-04) --


def test_pdf_the_canary_of_z02_stands_in_the_entry_actualtext_of_a_span(tmp_path: Path) -> None:
    value = classes()["pdf_actualtext"]["markers"]["actual_text"]
    one, _ = written("pdf_actualtext", tmp_path)
    content = PdfReader(one.red).pages[0].get_contents()
    assert content is not None

    spans = [
        operands[1]["/ActualText"]
        for operands, operator in content.operations
        if operator == b"BDC" and operands[0] == "/Span"
    ]

    right = [str(said) == value for said in spans]
    assert right == [True]


def test_pdf_the_painted_glyphs_of_z02_say_another_word(tmp_path: Path) -> None:
    value = classes()["pdf_actualtext"]["markers"]["actual_text"]
    one, _ = written("pdf_actualtext", tmp_path)
    content = PdfReader(one.red).pages[0].get_contents()
    assert content is not None

    painted = b" ".join(operands[0].original_bytes for operands, operator in content.operations if operator == b"Tj")
    texts = dict(proof().page_texts(one.red.read_bytes()))
    leaks = [value.encode() in painted, *(value in text for text in texts.values())]

    assert set(texts) == {"pypdf", "pdfminer"}
    assert leaks == [False, False, False]
    assert builder().PAINTED.encode() in painted
    assert [name for name, text in texts.items() if builder().PAINTED not in text] == []


# -- the shape of the other classes --


def test_pdf_the_two_forms_of_a_named_destination_stay_apart(tmp_path: Path) -> None:
    """Z04 is the name tree and Z21 the catalog dictionary: a reader of one form misses the other."""
    (tmp_path / "tree").mkdir()
    (tmp_path / "catalog").mkdir()
    tree_file = written("pdf_named_dests", tmp_path / "tree")[0].red.read_bytes()
    catalog_file = written("pdf_catalog_dests", tmp_path / "catalog")[0].red.read_bytes()

    counted = [
        (len(proof().name_tree_dests(blob)), len(proof().catalog_dests(blob))) for blob in (tree_file, catalog_file)
    ]

    assert counted == [(1, 0), (0, 1)]


def test_pdf_the_label_prefix_is_a_declared_one(tmp_path: Path) -> None:
    one, _ = written("pdf_page_labels", tmp_path)
    value = classes()["pdf_page_labels"]["markers"]["page_label"]

    right = [prefix == value for prefix in proof().page_label_prefixes(one.red.read_bytes())]

    assert right == [True]


def test_pdf_the_alternative_text_belongs_to_a_figure_in_the_tree_of_the_file(tmp_path: Path) -> None:
    tagged = written("pdf_structtree", tmp_path)[0]
    plain = json.loads(json.dumps(DOCUMENT_JSON))
    for name in ("/StructTreeRoot", "/MarkInfo"):
        del plain["qpdf"][1]["obj:7 0 R"]["value"][name]
    (tmp_path / "plain").mkdir()
    untagged = written("pdf_structtree", tmp_path / "plain", plain)[0]

    kinds = []
    for one in (tagged, untagged):
        catalog: Any = PdfReader(one.red).trailer["/Root"]
        kinds.append([kid.get_object()["/S"] for kid in catalog["/StructTreeRoot"]["/K"]])

    assert kinds == [["/Document", "/Figure"], ["/Figure"]]


def test_pdf_the_shared_header_is_one_form_that_three_pages_paint(tmp_path: Path) -> None:
    pages: Any = PdfReader(written("pdf_shared_header_xobject", tmp_path)[0].red).pages

    forms = {
        page["/Resources"]["/XObject"].raw_get(name).idnum for page in pages for name in page["/Resources"]["/XObject"]
    }
    painted = [b" Do" in page.get_contents().get_data() for page in pages]

    assert (len(pages), len(forms)) == (3, 1)
    assert painted == [True, True, True]


def test_pdf_the_rare_glyphs_stand_around_the_canary_in_two_fonts(tmp_path: Path) -> None:
    one, _ = written("pdf_rare_glyphs", tmp_path)
    text = PdfReader(one.red).pages[0].extract_text()
    fonts: Any = PdfReader(one.red).pages[0]["/Resources"]

    assert "\ufb01" in text
    assert "\xad" in text
    assert "\xa0" in text
    # The font of the counterpart plus the two of the mutation, none of them embedded.
    assert len(fonts["/Font"]) == 3


def rectangle_covers(content: bytes, value: str) -> bool:
    """Whether a filled rectangle painted behind the text lies over the whole of its line."""
    line = re.search(rb"([\d.]+) Tf ([\d.]+) ([\d.]+) Td \(" + value.encode() + rb"\) Tj", content)
    bar = re.search(rb"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re f", content)
    if line is None or bar is None or bar.start() < line.start():
        return False
    size, left, base = (float(one) for one in line.groups())
    x, y, wide, high = (float(one) for one in bar.groups())
    return x <= left and x + wide >= left + 0.6 * size * len(value) and y < base and y + high >= base + 0.6 * size


def test_pdf_the_bar_of_the_overlay_lies_over_the_whole_canary(tmp_path: Path) -> None:
    value = classes()["pdf_overlay"]["markers"]["covered_text"]
    page = PdfReader(written("pdf_overlay", tmp_path)[0].red).pages[0]
    content = page.get_contents()
    assert content is not None

    covered = rectangle_covers(content.get_data(), value)
    short = rectangle_covers(b"BT /F 10 Tf 5 5 Td (ABC) Tj ET 5 3 9 12 re f", "ABC")
    under = rectangle_covers(b"5 3 90 12 re f BT /F 10 Tf 5 5 Td (ABC) Tj ET", "ABC")

    assert covered
    assert (short, under) == (False, False)


def test_pdf_the_acrobat_mark_is_set_and_not_applied(tmp_path: Path) -> None:
    page = PdfReader(written("pdf_acrobat_sanitize", tmp_path)[0].red).pages[0]
    notes: Any = page["/Annots"]
    note = notes[0].get_object()

    x, y, right, top = (float(one) for one in note["/Rect"])

    assert note["/Subtype"] == "/Redact"
    assert len(notes) == 1
    assert right > x
    assert top > y
    # The mark itself carries no word: the canary stands under it, in the page alone.
    assert {"/Contents", "/OverlayText", "/T"} & set(note) == set()


def masked(update: str, value: str) -> str:
    """An order with its streams in the clear and the marker taken out of all of it."""
    objects = json.loads(update)["qpdf"][1]
    for said in objects.values():
        if "stream" in said:
            said["stream"]["data"] = base64.b64decode(said["stream"]["data"]).decode()
    return json.dumps(objects).replace(value, "<value>")


def test_pdf_the_four_structure_variants_differ_in_the_switches_of_qpdf_alone(tmp_path: Path) -> None:
    orders: dict[str, tuple[str, list[str]]] = {}
    variants = [key for key, entry in classes().items() if entry["class"] == "Z18"]
    for key in variants:
        (tmp_path / key).mkdir()
        one, fake = written(key, tmp_path / key)
        value = classes()[key]["markers"][one.slot]
        orders[key] = (masked(fake.updates[0], value), fake.options)

    changes = len({text for text, _ in orders.values()})
    switches = [tuple(options) for _, options in orders.values()]

    assert len(variants) == 4
    assert changes == 1
    assert len(set(switches)) == 4
    assert "--user-password=" in orders["pdf_struct_encrypted"][1]
    # The zoo builder writes the files of the class with the same switches.
    assert {key: tuple(options) for key, (_, options) in orders.items()} == dict(ci_module("zoo/build_ci").VARIANTS)


def test_pdf_a_page_with_its_own_lists_keeps_what_stands_in_them(tmp_path: Path) -> None:
    """Contents, fonts, destinations and annotations a counterpart brings along stay in the file."""
    rich = json.loads(json.dumps(DOCUMENT_JSON))
    objects = rich["qpdf"][1]
    link = {"/Type": "/Annot", "/Subtype": "/Link", "/Rect": [0, 0, 1, 1]}
    objects["obj:1 0 R"]["value"] |= {
        "/Contents": "10 0 R",
        "/Annots": "11 0 R",
        "/Resources": {"/Font": {"/F1": "6 0 R"}, "/ExtGState": {"/GS1": {"/ca": 1}}},
    }
    objects["obj:7 0 R"]["value"]["/Dests"] = {"/alt": ["1 0 R", "/Fit"]}
    objects |= {"obj:10 0 R": {"value": ["2 0 R"]}, "obj:11 0 R": {"value": [link]}}
    (tmp_path / "mark").mkdir()
    (tmp_path / "dest").mkdir()

    marked = PdfReader(written("pdf_acrobat_sanitize", tmp_path / "mark", rich)[0].red).pages[0]
    dests = proof().catalog_dests(written("pdf_catalog_dests", tmp_path / "dest", rich)[0].red.read_bytes())
    notes: Any = marked["/Annots"]
    resources: Any = marked["/Resources"]

    assert [note.get_object()["/Subtype"] for note in notes] == ["/Link", "/Redact"]
    assert "/GS1" in resources["/ExtGState"]
    assert "/F1" in resources["/Font"]
    assert "Ein Vermerk." in marked.extract_text()
    assert len(dests) == 2
    assert "/alt" in dests


def test_pdf_an_update_reads_nothing_but_the_text_it_is_handed() -> None:
    """The order is a pure function: text in, text out, the same text every time."""
    module = builder()
    text = json.dumps(DOCUMENT_JSON)

    same = [key for key in PDF_KEYS if module.qpdf_update(key, text) != module.qpdf_update(key, text)]

    assert same == []
    for broken in (
        "no json",
        "{}",
        json.dumps({"qpdf": [{"jsonversion": 1}, {}]}),
        '{"qpdf": [{"jsonversion": 2}, {}]}',
    ):
        with pytest.raises(module.Refused, match=r"^pdf_page_labels: "):
            module.qpdf_update("pdf_page_labels", broken)


# -- the thin run of qpdf --


def test_pdf_a_missing_qpdf_is_a_clear_refusal_and_leaves_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = builder()
    monkeypatch.setattr(module, "QPDF", "qpdf-of-nobody-0519")
    out = tmp_path / "red"

    with pytest.raises(module.Refused, match=r"^pdf_overlay: qpdf-of-nobody-0519 is not installed"):
        module.mutate("pdf_overlay", neutral_pdf(tmp_path), out)

    assert list(out.iterdir()) == []


@pytest.mark.parametrize(("answer", "said"), [("exit 2", "ended with exit 2"), ("timeout", "ended with timeout")])
def test_pdf_a_failed_run_leaves_no_half_file(answer: str, said: str, tmp_path: Path) -> None:
    module = builder()
    target = tmp_path / "out.pdf"

    def torn(argv: Sequence[str], timeout_s: float) -> str:
        Path(argv[-1]).write_bytes(b"%PDF-1.7 half")
        return answer

    with pytest.raises(module.Refused, match=said):
        module.run_qpdf(["in.pdf", str(target)], torn)
    with pytest.raises(module.Refused, match="wrote no file"):
        module.run_qpdf(["in.pdf", str(target)], lambda argv, timeout_s: "ok")

    assert list(tmp_path.iterdir()) == []


def test_pdf_the_runner_ends_a_program_at_its_time_limit_and_passes_its_exit_code_on() -> None:
    module = builder()

    late = module.run_group([sys.executable, "-c", "import time; time.sleep(60)"], 0.5)
    wrong = module.run_group([sys.executable, "-c", "raise SystemExit(3)"], 60)
    right = module.run_group([sys.executable, "-c", "pass"], 60)

    assert (late, wrong, right) == ("timeout", "exit 3", "ok")


# -- the image layer and the frozen files --


def test_pdf_the_image_layer_comes_from_the_builder_of_its_class(tmp_path: Path) -> None:
    module = builder()
    fake = FakeQpdf(module)
    source = neutral_pdf(tmp_path)

    built = module.mutate("pdf_mrc_substitute", source, tmp_path / "red", run=fake)

    assert [(one.slot, one.green) for one in built] == [("image_only", source)]
    assert fake.calls[0][:3] == [sys.executable, "-I", str(ZOO / "build_mrc.py")]
    assert len(fake.calls) == 1
    # Only the class file stays; the folder the builder worked in is gone.
    assert [path.name for path in (tmp_path / "red").iterdir()] == [built[0].red.name]


def test_pdf_a_work_folder_that_stays_is_a_refusal_and_never_silent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The folder carries every canary of the class; LibreOffice on Windows lets go of it late."""
    module = builder()
    monkeypatch.setattr(module, "DISCARD_WAIT_S", 0)
    held = tmp_path / "held"
    held.mkdir()
    real, tries = module.shutil.rmtree, []

    def late(folder: Path, ignore_errors: bool) -> None:
        tries.append(ignore_errors)
        if len(tries) == 3:
            real(folder)

    monkeypatch.setattr(module.shutil, "rmtree", late)
    module.discard(held)
    gone = held.exists()
    held.mkdir()
    monkeypatch.setattr(module.shutil, "rmtree", lambda folder, ignore_errors: None)

    with pytest.raises(module.Refused, match="cannot be removed"):
        module.discard(held)

    assert (len(tries), gone) == (3, False)


@pytest.mark.parametrize("key", cases_of(REVISION_KIND))
def test_pdf_an_acrobat_class_is_named_frozen_and_not_left_out(key: str, tmp_path: Path) -> None:
    module = builder()
    slots = tuple(classes()[key]["mutation"]["slots"])

    said = module.mutate(key, neutral_pdf(tmp_path), tmp_path / "red")

    assert isinstance(said, module.Frozen)
    assert said.key == key
    assert said.slots == slots
    assert said.file == ZOO / "files" / f"{key}.pdf"
    assert said.file.is_file()
    assert not (tmp_path / "red").exists()


# -- every key of the table has a builder or a name for having none ---------------------------


def test_the_cases_of_this_file_are_all_the_keys_of_the_table() -> None:
    """cases_of() is empty without the table; here it has to hold every key, each kind on its own."""
    cases = {kind: cases_of(kind) for kind in (ZIP_KIND, ODF_KIND, STRUCTURE_KIND, STREAM_KIND, REVISION_KIND)}
    image = keys_of(IMAGE_KIND)
    wanted = {key for key, entry in classes().items() if entry["mutation"]}

    assert {kind: len(found) for kind, found in cases.items()} == {
        ZIP_KIND: 8,
        ODF_KIND: 2,
        STRUCTURE_KIND: 4,
        STREAM_KIND: 9,
        REVISION_KIND: 3,
    }
    assert {key for found in cases.values() for key in found} | set(image) == wanted
    assert set(PDF_KEYS) == set(cases[STRUCTURE_KIND] + cases[STREAM_KIND])


def test_every_key_with_a_mutation_has_a_builder_or_is_frozen() -> None:
    module = builder()
    table = classes()
    wanted = {key for key, entry in table.items() if entry["mutation"]}

    assert set(module.BUILT) | set(module.FROZEN) == wanted
    assert set(module.BUILT) & set(module.FROZEN) == set()
    assert set(module.FROZEN) == {"pdf_signature", "pdf_incremental", "pdf_acrobat_incremental"}
    assert module.uncovered(table) == []


def test_a_key_nobody_builds_and_a_builder_nobody_asks_for_are_named() -> None:
    module = builder()
    table = classes()
    copied = json.loads(json.dumps(table["pdf_overlay"]))
    kind = json.loads(json.dumps(table["pdf_overlay"]))
    kind["mutation"]["kind"] = "docx_of_nobody"

    added = module.uncovered({**table, "pdf_new_class": copied})
    lost = module.uncovered({key: entry for key, entry in table.items() if key != "pdf_overlay"})
    strange = module.uncovered({**table, "pdf_overlay": kind})
    thawed = module.uncovered({**table, "pdf_signature": {**table["pdf_signature"], "mutation": copied["mutation"]}})

    assert added == ["pdf_new_class: the table asks for a mutation and no builder writes it"]
    assert lost == ["pdf_overlay: a builder stands here and the table asks for no mutation"]
    assert strange == ["pdf_overlay: the builder writes pdf_stream_insert and the table asks for docx_of_nobody"]
    assert thawed == ["pdf_signature: the builder writes pdf_revision_append and the table asks for pdf_stream_insert"]


# -- the command line ------------------------------------------------------------------------


def stock(folder: Path) -> Path:
    """What build_ci.py leaves behind, as far as the mutations need it."""
    files = folder / "zoo" / "files"
    files.mkdir(parents=True)
    neutral_pdf(files).rename(files / "neutral_pdf.pdf")
    small_odt(files, "Sachbearbeitung").rename(files / "neutral_odt.odt")
    return folder / "zoo"


def test_the_command_line_builds_every_mutation_and_writes_the_index(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    module = builder()
    out = tmp_path / "out"

    code = module.main([str(stock(tmp_path)), str(out)], FakeQpdf(module))
    said = capsys.readouterr()
    text = (out / "mutations.json").read_text(encoding="utf-8")
    index = json.loads(text)
    every = {value for entry in classes().values() for value in entry["markers"].values()}

    shown = [fingerprint(value) for value in every if any(value in one for one in (text, said.out, said.err))]
    named = {fingerprint(value) for value in every if fingerprint(value) in text}
    lost = [one["key"] for one in index["mutations"] for side in ("red", "green") if not (out / one[side]).is_file()]
    alike = [
        one["key"] for one in index["mutations"] if (out / one["red"]).read_bytes() == (out / one["green"]).read_bytes()
    ]

    assert code == 0
    assert {one["key"] for one in index["mutations"]} == set(module.BUILT)
    assert len(index["mutations"]) == len(module.BUILT) == 24
    assert {one["key"]: one["file"] for one in index["frozen"]} == {
        key: f"ci/zoo/files/{key}.pdf" for key in module.FROZEN
    }
    assert shown == []
    # Positive control of the search: every slot the index carries is there by its fingerprint.
    assert len(named) == len(index["mutations"]) + sum(len(one["slots"]) for one in index["frozen"])
    assert lost == []
    # The stand in for the MRC builder hands the counterpart back; every real order changes the file.
    assert alike == ["pdf_mrc_substitute"]
    assert f"ZOO-MUTATE-TOTAL mutations={len(module.BUILT)} frozen=3" in said.out


def test_the_command_line_leaves_no_index_behind_a_failed_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    module = builder()
    out = tmp_path / "out"
    out.mkdir()
    (out / "mutations.json").write_text("{}", encoding="utf-8")
    zoo = stock(tmp_path)

    failed = module.main([str(zoo), str(out)], lambda argv, timeout_s: "exit 2")
    after = (out / "mutations.json").exists()
    (zoo / "files" / "neutral_pdf.pdf").unlink()
    missing = module.main([str(zoo), str(out)], FakeQpdf(module))
    said = capsys.readouterr().err

    assert (failed, after, missing) == (2, False, 2)
    assert "ended with exit 2" in said
    assert "neutral_pdf.pdf" in said
    assert module.main([]) == 2
    assert module.main(["--table", "x"]) == 2


def test_the_builder_stands_in_the_independence_gate() -> None:
    assert Path(str(builder().__file__)) in watched_files()


# -- what the builder refuses ----------------------------------------------------------------


def test_zip_a_counterpart_the_builder_cannot_wire_is_refused_by_key(tmp_path: Path) -> None:
    module = builder()
    out = tmp_path / "red"
    parts = members(NEUTRAL_DOCX.read_bytes())
    there = repacked(NEUTRAL_DOCX, tmp_path / "there.docx", {"word/header2.xml": b"<x/>"})
    bare = repacked(NEUTRAL_DOCX, tmp_path / "bare.docx", {DOCUMENT: b"<w:document><w:body/></w:document>"})
    torn = tmp_path / "torn.docx"
    torn.write_bytes(b"no package")
    lost = tmp_path / "lost.docx"
    with zipfile.ZipFile(lost, "w") as package:
        for name, data in parts.items():
            if name != "docProps/core.xml":
                package.writestr(name, data)

    for key, source in (
        ("docx_header_variants", there),
        ("docx_chart_cache", bare),
        ("docx_properties", torn),
        ("docx_properties", lost),
        ("docx_properties", small_odt(tmp_path)),
        ("docx_properties", tmp_path / "nowhere.docx"),
    ):
        with pytest.raises(module.Refused, match=f"^{key}: "):
            module.mutate(key, source, out)
        # A refusal leaves no file behind that a later step could take for a mutation.
        assert not out.exists() or list(out.iterdir()) == [], (key, source.name)


def test_zip_the_counterpart_is_never_the_target(tmp_path: Path) -> None:
    module = builder()
    key = "docx_properties"
    slot = classes()[key]["mutation"]["slots"][0]
    own = tmp_path / f"{key}.{slot}.docx"
    own.write_bytes(NEUTRAL_DOCX.read_bytes())

    with pytest.raises(module.Refused, match="its own counterpart"):
        module.mutate(key, own, tmp_path)

    assert own.read_bytes() == NEUTRAL_DOCX.read_bytes()


def test_zip_an_unknown_key_and_a_counterpart_key_are_refused(tmp_path: Path) -> None:
    module = builder()

    with pytest.raises(module.Refused, match="the table names no such key"):
        module.mutation_of("pdf_of_nobody")
    with pytest.raises(module.Refused, match="carries no mutation"):
        module.mutate("neutral_docx", NEUTRAL_DOCX, tmp_path)


# -- the hygiene of this module and of the builder -------------------------------------------


def test_zip_and_odf_no_marker_stands_in_the_builder_or_in_this_module() -> None:
    every = {value for entry in classes().values() for value in entry["markers"].values()}
    sources = [THIS_FILE.read_text(encoding="utf-8"), Path(str(builder().__file__)).read_text(encoding="utf-8")]

    here = sorted({fingerprint(value) for value in every for source in sources if value in source})
    # Positive control of the search: the table itself carries every one of them.
    table = {fingerprint(value) for value in every if value in CLASSES_JSON.read_text(encoding="utf-8")}

    assert here == []
    assert len(table) == len(every)


def test_zip_and_odf_no_assert_of_this_module_can_print_a_marker() -> None:
    assert leaky_zoo_asserts("def t(marker):\n    assert marker in data\n") == [2]
    assert leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8")) == []


def test_zip_and_odf_the_builder_imports_the_standard_library_only() -> None:
    """Not the product, not the engine of the redaction and not a reader of the checker (T-05-70)."""

    def foreign(source: str) -> list[str]:
        roots: set[str] = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                roots |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                roots.add((node.module or "").split(".")[0])
        return sorted(roots - set(sys.stdlib_module_names))

    source = Path(str(builder().__file__)).read_text(encoding="utf-8")

    assert foreign("import pypdf\nfrom pypdfium2 import raw\nimport zlib\n") == ["pypdf", "pypdfium2"]
    assert foreign(source) == []
