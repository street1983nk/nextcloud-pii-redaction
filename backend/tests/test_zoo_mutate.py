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

No marker value stands in this module and no assert line carries one (T-04-04).
"""

import ast
import hashlib
import io
import posixpath
import re
import sys
import zipfile
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned
from PIL import Image

from tests import zoo_engine
from tests.conftest import CI_ROOT, ci_module
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.test_zoo_cropped_image import RATIO_TOLERANCE, crop_of, dark_bands, geometry_problems, ratio_gap
from tests.zoo_markers import CLASSES_JSON, classes, fingerprint

THIS_FILE = Path(__file__)
ZOO = CI_ROOT / "zoo"
NEUTRAL_DOCX = ZOO / "files" / "stage_b_neutral.docx"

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


@pytest.mark.parametrize("key", keys_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_red_proves_the_class_through_its_own_channel(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    entry = asked(key)

    result = proof().probe(entry, one.red.read_bytes())
    problems = zoo_engine.judge(proof(), key, entry, result)
    slots = entry["mutation"]["slots"]

    assert (one.key, [one.slot]) == (key, slots)
    assert problems == []


@pytest.mark.parametrize("key", keys_of(ZIP_KIND, ODF_KIND))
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


@pytest.mark.parametrize("key", keys_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_red_changes_the_parts_of_its_class_and_no_other(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    red, green = members(one.red.read_bytes()), members(one.green.read_bytes())

    changed = {name for name in red if green.get(name) != red[name]}

    assert set(TOUCHED) == set(keys_of(ZIP_KIND, ODF_KIND))
    assert changed == TOUCHED[key]
    # The parts of the counterpart keep their order, and what is new stands behind them.
    assert list(red)[: len(green)] == list(green)


@pytest.mark.parametrize("key", keys_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_red_carries_the_slot_of_the_mutation_and_no_other_marker(key: str, tmp_path: Path) -> None:
    one = mutated(key, tmp_path)
    entry = classes()[key]
    in_pixels = one.slot == "cropped_margin"

    found = markers_in(one.red.read_bytes())

    # The canary of the cropped picture stands in its pixels and in no byte of the package.
    expected = set() if in_pixels else {fingerprint(entry["markers"][one.slot])}
    assert found == expected
    assert one.fingerprint == fingerprint(entry["markers"][one.slot])


@pytest.mark.parametrize("key", keys_of(ZIP_KIND, ODF_KIND))
def test_zip_and_odf_two_builds_give_the_same_bytes(key: str, tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    source = counterpart(key, tmp_path)

    first = builder().mutate(key, source, tmp_path / "a")[0]
    second = builder().mutate(key, source, tmp_path / "b")[0]

    assert first.red.read_bytes() == second.red.read_bytes()


@pytest.mark.parametrize("key", keys_of(ZIP_KIND))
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
