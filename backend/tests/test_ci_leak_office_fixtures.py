"""The builder of the leak checker's DOCX and ODT files, checked by a reader of another hand.

ci/make_leak_office_fixtures.py writes the Office cases the leak zoo does not have (plan 05-29).
A fixture proves something only if its leak really is in the file and its counterpart lacks it,
so both are measured here for every file, and never with the code that wrote it:

    the archive         zipfile and the XML reader of the standard library: every part, every
                        relation, every character reference resolved, archives inside of it
    the pixels          Pillow decodes every view of every picture: as a whole, its colours without
                        their transparency, the transparency alone, a preview, a second picture
                        behind the first, a second frame, the insides of an SVG. A word counts as
                        shown when the ink is the ink of that word and of no other
    what a reader sees  a small reader of its own that follows w:vanish through the styles and
                        text:display through the styles, the fields and the sections of an ODT
    the intake          check_zip, check_parts, check_images and the compound file reader of the
                        product accept the files

What LibreOffice shows of them and what Tesseract reads in the pictures was measured once by hand,
see 05-29-SUMMARY.md; in the suite it comes with 05-10 and 05-23. The markers contain the canary,
so an assert that printed one would put it into a public job log (T-05-129): every assert carries a
truth value or names, a marker is named through fingerprint() only, and leaky_asserts() holds that
as a gate over this file.
"""

import base64
import functools
import hashlib
import io
import json
import posixpath
import re
import struct
import subprocess
import sys
import zipfile
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import ModuleType
from typing import Any, Final
from xml.etree import ElementTree

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFont

from pii_redaction_backend.intake.imagecheck import check_images
from pii_redaction_backend.intake.limits import MIB, ZIP_MAX_DEPTH
from pii_redaction_backend.intake.xmlcheck import check_parts
from pii_redaction_backend.intake.zipcheck import check_zip
from tests import leak_markers
from tests.conftest import REPO_ROOT, ci_module
from tests.index_markers import MARKERS as INDEX_MARKERS
from tests.leak_office_markers import (
    CANARY,
    COUNTERPARTS,
    EXPECTED,
    HEAD_WORD,
    LAYERS,
    LOWEST_READABLE,
    MARKERS,
    ONLY_LAYER_OFFICE,
    REASONS,
    STRUCTURE,
    TINY_HEIGHTS,
    UNREADABLE,
    cases_without_reason,
    fingerprint,
)
from tests.test_ci_leak_fixtures import differing, forbidden_imports, leaky_asserts, literal_table, spelled

BUILDER = REPO_ROOT / "ci" / "make_leak_office_fixtures.py"
ZOO_TABLE = REPO_ROOT / "ci" / "zoo" / "classes.json"
THIS_FILE = Path(__file__)
#: LEAK_CONTAINER_DEPTH of plan 05-07: as deep as the checker will follow an archive in an archive.
CHECKER_DEPTH: Final = 3

type Element = ElementTree.Element

W: Final = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R: Final = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
RELATION: Final = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
TYPES: Final = "{http://schemas.openxmlformats.org/package/2006/content-types}"
OFFICE: Final = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
TEXT: Final = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
STYLE: Final = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
MANIFEST: Final = "{urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}"


class Files:
    """Every file of one run of the builder, with the rows the builder says about it."""

    def __init__(self, outdir: Path, rows: list[Any]) -> None:
        self.outdir = outdir
        self.rows = rows
        self.paths = {path.stem: path for path in sorted(outdir.iterdir()) if path.suffix in (".docx", ".odt")}
        self.data = {name: path.read_bytes() for name, path in self.paths.items()}

    def slots(self, name: str) -> list[str]:
        """The slots of one file, as the builder says it."""
        return [row.slot for row in self.rows if row.name == name and row.slot]

    def __getitem__(self, name: str) -> bytes:
        return self.data[name]


def builder() -> ModuleType:
    return ci_module("make_leak_office_fixtures")


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> Files:
    outdir = tmp_path_factory.mktemp("leak-office")
    return Files(outdir, builder().write_office_cases(outdir))


# -- the gates of this file ------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        "import pymupdf",
        "import fitz as f",
        "from pikepdf import Pdf",
        "import lxml.etree",
        "from pypdf.generic import NameObject",
        "import importlib\nimportlib.import_module('pdfminer.high_level')",
        "__import__('pypdfium2')",
    ],
)
def test_the_import_rule_fires_in_a_forged_copy_of_the_builder(line: str) -> None:
    source = BUILDER.read_text(encoding="utf-8")

    assert forbidden_imports(source) == []
    assert len(forbidden_imports(f"{source}\n{line}\n")) == 1


def test_the_marker_tables_of_builder_and_tests_are_equal() -> None:
    source = BUILDER.read_text(encoding="utf-8")
    built = literal_table(source, "MARKERS")
    forged = literal_table(source.replace('"docx_orphan_part": "', '"docx_orphan_part": "X', 1), "MARKERS")

    # Results first, then the assert: pytest would print the arguments of a call on the assert line.
    real = differing(built, MARKERS)
    changed = differing(forged, MARKERS)
    missing = differing({slot: value for slot, value in built.items() if slot != "odt_hidden_span"}, MARKERS)

    assert real == []
    # Self test: a changed value and a missing slot are both reported, by slot name only.
    assert changed == ["docx_orphan_part"]
    assert missing == ["odt_hidden_span"]


def test_the_assert_gate_passes_this_file_and_fires_on_a_forged_copy() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    forged = f"{source}\n\ndef test_forged(marker):\n    assert marker in data\n"

    assert leaky_asserts(source) == []
    assert len(leaky_asserts(forged)) == 1


# -- the tables ------------------------------------------------------------------------------


def test_every_marker_is_the_canary_plus_a_suffix_no_other_table_has() -> None:
    suffixes = [value.removeprefix(CANARY) for value in MARKERS.values()]
    canaries = all(value.startswith(CANARY) for value in MARKERS.values())
    zoo = json.loads(ZOO_TABLE.read_text(encoding="utf-8"))
    foreign = {value for entry in zoo["entries"] for value in entry["markers"].values()}
    foreign |= set(INDEX_MARKERS.values()) | set(leak_markers.MARKERS.values())
    # A marker that starts another one, here or elsewhere, could not be told apart by a search.
    known = [*foreign, *MARKERS.values()]
    clashes = [
        slot
        for slot, one in MARKERS.items()
        if sum(other.startswith(one) or one.startswith(other) for other in known) > 1
    ]

    assert canaries
    assert len(foreign) > 150
    assert all(re.fullmatch(r"B[A-Z]{4,}", suffix) for suffix in suffixes)
    assert clashes == []


def test_every_case_says_why_the_zoo_does_not_have_it(made: Files) -> None:
    cases = {row.case for row in made.rows}
    short = {**REASONS, "docx_clean": "no reason"}
    gone = {case: reason for case, reason in REASONS.items() if case != "docx_altchunk"}

    assert cases_without_reason(cases, REASONS) == []
    # Self test: a case without a reason, one with an empty phrase and a reason without a case.
    assert cases_without_reason(cases, gone) == ["docx_altchunk"]
    assert cases_without_reason(cases, short) == ["docx_clean"]
    assert cases_without_reason(cases - {"docx_altchunk"}, REASONS) == ["docx_altchunk"]


def test_no_case_is_a_class_of_the_zoo() -> None:
    zoo = {entry["key"] for entry in json.loads(ZOO_TABLE.read_text(encoding="utf-8"))["entries"]}

    assert len(zoo) > 20
    assert zoo & (set(REASONS) | set(EXPECTED)) == set()


def test_the_tables_name_exactly_the_files_of_the_builder(made: Files) -> None:
    slots = set(MARKERS)

    assert set(EXPECTED) == set(made.data)
    assert {row.name for row in made.rows} == set(made.data)
    assert set(STRUCTURE) <= set(made.data)
    assert {name for name, words in STRUCTURE.items() if "unverifiable" in words} == set(UNREADABLE)
    assert {row.slot for row in made.rows if row.slot} == slots
    assert all(set(layers) <= set(LAYERS) for layers in EXPECTED.values())
    assert all(set(pages) == {None} for layers in EXPECTED.values() for pages in layers.values())


def test_every_leak_has_a_counterpart_and_every_chain_ends_in_a_clean_file(made: Files) -> None:
    leaks = {name for name in made.data if made.slots(name) or name in STRUCTURE}

    assert set(COUNTERPARTS) == leaks
    for name in leaks:
        seen = [name]
        while seen[-1] in COUNTERPARTS and len(seen) < 5:
            seen.append(COUNTERPARTS[seen[-1]])
        assert seen[-1] not in leaks, name
        assert {made.paths[one].suffix for one in seen} == {made.paths[name].suffix}
    # The one file beside the pairs is the healthy photo.
    assert set(made.data) - leaks - set(COUNTERPARTS.values()) == {"docx_photo"}


# -- every file --------------------------------------------------------------------------------


def members(data: bytes) -> dict[str, bytes]:
    """The parts of a package in the order of its directory."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        assert package.testzip() is None
        return {name: package.read(name) for name in package.namelist()}


def tree(data: bytes) -> Element:
    """The XML of a part this run has built itself; no foreign input reaches it."""
    return ElementTree.fromstring(data)  # noqa: S314 - our own XML, built in this test run


def kind_of(data: bytes) -> str:
    """What a part is, by its bytes and never by its name."""
    if data.startswith(b"PK\x03\x04"):
        return "archive"
    if data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8", b"II*\0", b"MM\0*")):
        return "raster"
    if data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
        return "compound"
    try:
        root = tree(data)
    except ElementTree.ParseError:
        return "unknown"
    return "vector" if root.tag == "{http://www.w3.org/2000/svg}svg" else "xml"


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_the_file_is_a_sound_package_within_the_limits_of_the_intake(made: Files, name: str) -> None:
    path = made.paths[name]
    # Each of the three raises Rejected with its reason.
    report = check_zip(path)
    check_parts(path, report.names)
    check_images(path)
    parts = members(made[name])
    named_xml = [part for part in parts if part.endswith((".xml", ".rels", ".svg"))]

    assert re.fullmatch(r"(docx|odt)_[a-z0-9_]+", name) is not None
    assert path.suffix == f".{name.split('_')[0]}"
    assert len(made[name]) < MIB
    assert [part for part in named_xml if kind_of(parts[part]) not in ("xml", "vector")] == []
    assert len(named_xml) >= 3


@pytest.mark.parametrize("name", [name for name in sorted(EXPECTED) if name.startswith("docx_")])
def test_a_docx_starts_with_its_content_types_and_declares_every_part(made: Files, name: str) -> None:
    parts = members(made[name])
    types = tree(parts["[Content_Types].xml"])
    endings = {item.get("Extension") for item in types.iter(f"{TYPES}Default")}
    named = {str(item.get("PartName")).removeprefix("/") for item in types.iter(f"{TYPES}Override")}
    undeclared = [
        part for part in parts if part not in named and part.rsplit(".", 1)[-1] not in endings and "Types" not in part
    ]

    assert next(iter(parts)) == "[Content_Types].xml"
    assert undeclared == []
    assert named <= set(parts)


@pytest.mark.parametrize("name", [name for name in sorted(EXPECTED) if name.startswith("odt_")])
def test_an_odt_starts_with_its_plain_mimetype_and_lists_every_part(made: Files, name: str) -> None:
    with zipfile.ZipFile(io.BytesIO(made[name])) as package:
        first = package.infolist()[0]
    parts = members(made[name])
    listed = {item.get(f"{MANIFEST}full-path") for item in tree(parts["META-INF/manifest.xml"])}

    assert (first.filename, first.compress_type, first.extra) == ("mimetype", zipfile.ZIP_STORED, b"")
    assert parts["mimetype"] == b"application/vnd.oasis.opendocument.text"
    assert set(parts) - listed == {"mimetype", "META-INF/manifest.xml"}
    assert {part for part in listed if part and not part.endswith("/")} <= set(parts)


def test_two_runs_write_the_same_bytes(made: Files, tmp_path: Path) -> None:
    again = Files(tmp_path, builder().write_office_cases(tmp_path))

    assert [name for name in made.data if again.data.get(name) != made.data[name]] == []
    assert again.rows == made.rows


# -- relations ---------------------------------------------------------------------------------


def relations(parts: dict[str, bytes]) -> list[tuple[str, str]]:
    """Every relation of a DOCX: the last word of its type and the part it names."""
    found = []
    for name, data in parts.items():
        if name.endswith(".rels"):
            folder = name.partition("_rels/")[0]
            for item in tree(data).iter(RELATION):
                target = str(item.get("Target"))
                found.append((str(item.get("Type")).rsplit("/", 1)[-1], posixpath.normpath(folder + target)))
    return found


def pointing_at(data: bytes, part: str) -> int:
    return sum(target == part for _, target in relations(members(data)))


def without_relation(parts: dict[str, bytes]) -> list[str]:
    targets = {target for _, target in relations(parts)}
    return [part for part in parts if part not in targets and not part.endswith((".rels", "[Content_Types].xml"))]


@pytest.mark.parametrize("name", [name for name in sorted(EXPECTED) if name.startswith("docx_")])
def test_every_relation_names_a_part_and_every_reference_a_relation(made: Files, name: str) -> None:
    parts = members(made[name])
    dangling = [target for _, target in relations(parts) if target not in parts]
    ids = {item.get("Id") for item in tree(parts["word/_rels/document.xml.rels"]).iter(RELATION)}
    used = {
        value for item in tree(parts["word/document.xml"]).iter() for key, value in item.items() if key.startswith(R)
    }

    assert dangling == []
    assert used <= ids


# -- what stands in the bytes ------------------------------------------------------------------


def texts(root: Element) -> Iterator[str]:
    """Every text and every attribute of a part, with its character references resolved."""
    for item in root.iter():
        yield from (value for value in (item.text, item.tail, *item.attrib.values()) if value)


def places_of(data: bytes, value: str, depth: int = CHECKER_DEPTH, above: str = "") -> list[str]:
    """The parts a value stands in, as bytes or as resolved text; archives are opened to a depth."""
    found = []
    for name, part in members(data).items():
        kind = kind_of(part)
        if spelled(part, value) or (kind in ("xml", "vector") and any(value in one for one in texts(tree(part)))):
            found.append(above + name)
        if kind == "archive" and depth > 0:
            found += places_of(part, value, depth - 1, f"{above}{name}!")
    return found


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_the_raw_view_finds_what_the_table_promises_and_nothing_else(made: Files, name: str) -> None:
    promised = {value for values in EXPECTED[name].get("raw", {}).values() for value in values}
    wrong = [slot for slot, value in MARKERS.items() if bool(places_of(made[name], value)) != (value in promised)]

    assert wrong == [], name


def test_every_marker_of_the_bytes_stands_in_the_part_its_row_names_and_in_no_other(made: Files) -> None:
    rows = [row for row in made.rows if row.slot and row.marker in EXPECTED[row.name].get("raw", {}).get(None, ())]
    wrong = [(row.name, row.slot) for row in rows if places_of(made[row.name], row.marker) != [row.part]]

    assert len(rows) >= 9
    assert wrong == []


def test_the_canary_stands_in_no_file_that_promises_nothing(made: Files) -> None:
    silent = [name for name in made.data if not made.slots(name)]
    wrong = [name for name in silent if places_of(made[name], CANARY, depth=9)]

    assert len(silent) >= 8
    assert wrong == []


# -- what a reader of the document sees --------------------------------------------------------


def switched_on(props: Element | None) -> bool | None:
    """w:vanish of some run properties: on, off, or None where they do not speak of it."""
    item = None if props is None else props.find(f"{W}vanish")
    return None if item is None else item.get(f"{W}val", "true") not in ("0", "false", "off")


def docx_text(data: bytes) -> tuple[str, str]:
    """The text of the main part and its headers and footers: what is shown and what is hidden."""
    parts = members(data)
    styles: dict[str | None, Element] = {}
    if "word/styles.xml" in parts:
        styles = {item.get(f"{W}styleId"): item for item in tree(parts["word/styles.xml"]).iter(f"{W}style")}

    def by_style(name: str | None) -> bool:
        while name in styles:
            state = switched_on(styles[name].find(f"{W}rPr"))
            if state is not None:
                return state
            base = styles[name].find(f"{W}basedOn")
            name = None if base is None else base.get(f"{W}val")
        return False

    seen: tuple[list[str], list[str]] = ([], [])
    referenced = {target for kind, target in relations(parts) if kind in ("header", "footer")}
    for part in ("word/document.xml", *sorted(referenced)):
        for paragraph in tree(parts[part]).iter(f"{W}p"):
            style = paragraph.find(f"{W}pPr/{W}pStyle")
            whole = by_style(None if style is None else style.get(f"{W}val"))
            for run in paragraph.iter(f"{W}r"):
                state = switched_on(run.find(f"{W}rPr"))
                named = run.find(f"{W}rPr/{W}rStyle")
                if state is None:
                    state = whole or by_style(None if named is None else named.get(f"{W}val"))
                seen[state].extend(item.text or "" for item in run.iter(f"{W}t"))
            seen[False].append("\n")
    return "".join(seen[False]), "\n".join(seen[True])


def odt_text(data: bytes) -> tuple[str, str]:
    """The text of the body: what is shown and what a style, a field or a section hides."""
    root = tree(members(data)["content.xml"])
    veiled = {
        item.get(f"{STYLE}name")
        for item in root.iter(f"{STYLE}style")
        for props in item.iter(f"{STYLE}text-properties")
        if props.get(f"{TEXT}display") == "none"
    }
    seen: tuple[list[str], list[str]] = ([], [])

    def walk(item: Element, hidden: bool) -> None:
        inside = (
            hidden
            or item.tag == f"{TEXT}hidden-text"
            or (item.tag == f"{TEXT}section" and item.get(f"{TEXT}display") == "none")
            or item.get(f"{TEXT}style-name") in veiled
        )
        seen[inside].append(item.text or "")
        for child in item:
            walk(child, inside)
            seen[inside].append(child.tail or "")
        if item.tag == f"{TEXT}p":
            seen[inside].append("\n")

    body = root.find(f"{OFFICE}body")
    assert body is not None
    walk(body, False)
    return "".join(seen[False]), "".join(seen[True])


def reading(made: Files, name: str) -> tuple[str, str]:
    return docx_text(made[name]) if name.startswith("docx_") else odt_text(made[name])


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_a_reader_sees_the_text_the_builder_calls_visible_and_nothing_else(made: Files, name: str) -> None:
    seen, _ = reading(made, name)
    # A computed value stands in no text; what it shows has a test of its own below.
    visible = {row.slot for row in made.rows if row.name == name and row.place == "page_text"}
    visible -= {row.slot for row in ONLY_LAYER_OFFICE}
    wrong = [slot for slot, value in MARKERS.items() if (value in seen) != (slot in visible)]
    [exported] = EXPECTED[name]["office_text"].values()
    unsaid = [slot for slot in visible if MARKERS[slot] not in exported]
    headed = HEAD_WORD in seen and HEAD_WORD in exported

    assert headed
    assert wrong == [], name
    assert unsaid == [], name


HIDDEN: Final = {
    "docx_hidden_text": ["docx_hidden_run", "docx_hidden_character", "docx_hidden_paragraph"],
    "odt_hidden_text": ["odt_hidden_span", "odt_hidden_field", "odt_hidden_section"],
}


@pytest.mark.parametrize("name", sorted(HIDDEN))
def test_hidden_text_is_hidden_in_the_leak_and_the_same_text_is_shown_in_its_counterpart(
    made: Files, name: str
) -> None:
    seen, hidden = reading(made, name)
    other_seen, other_hidden = reading(made, COUNTERPARTS[name])
    slots = HIDDEN[name]
    leak = ([slot for slot in slots if MARKERS[slot] in seen], [slot for slot in slots if MARKERS[slot] in hidden])
    clean = (
        [slot for slot in slots if MARKERS[slot] in other_seen],
        [slot for slot in slots if MARKERS[slot] in other_hidden],
    )

    assert made.slots(name) == made.slots(COUNTERPARTS[name]) == slots
    assert leak == ([], slots)
    assert clean == (slots, [])
    assert not other_hidden.strip()


def test_each_of_the_three_markers_of_docx_hidden_text_is_hidden_on_a_way_of_its_own(made: Files) -> None:
    parts = members(made["docx_hidden_text"])
    ways = {}
    for paragraph in tree(parts["word/document.xml"]).iter(f"{W}p"):
        text = "".join(item.text or "" for item in paragraph.iter(f"{W}t"))
        for slot in HIDDEN["docx_hidden_text"]:
            if MARKERS[slot] in text:
                ways[slot] = {
                    item.tag.removeprefix(W) for item in paragraph.iter() if item.tag in (f"{W}vanish", f"{W}rStyle")
                } | {item.tag.removeprefix(W) for item in paragraph.iter(f"{W}pStyle")}

    assert ways == {
        "docx_hidden_run": {"vanish"},
        "docx_hidden_character": {"rStyle"},
        "docx_hidden_paragraph": {"pStyle"},
    }
    # The paragraph style says nothing itself; the one it is based on does.
    assert parts["word/styles.xml"].count(b"<w:vanish/>") == 2
    assert parts["word/styles.xml"].count(b"<w:basedOn ") == 1
    assert b"vanish" not in b"".join(members(made["docx_hidden_text_shown"]).values())


def test_each_of_the_three_markers_of_odt_hidden_text_is_hidden_on_a_way_of_its_own(made: Files) -> None:
    root = tree(members(made["odt_hidden_text"])["content.xml"])
    ways = {
        "odt_hidden_span": [*root.iter(f"{TEXT}span")],
        "odt_hidden_field": [*root.iter(f"{TEXT}hidden-text")],
        "odt_hidden_section": [*root.iter(f"{TEXT}section")],
    }
    inside = {
        way: [slot for slot in ways if any(MARKERS[slot] in "".join(item.itertext()) for item in items)]
        for way, items in ways.items()
    }

    assert inside == {way: [way] for way in ways}
    # Without the namespace of its prefix the condition is not evaluated, and the text is on the page.
    condition = str(ways["odt_hidden_field"][0].get(f"{TEXT}condition"))
    comparison = re.fullmatch(r"ooow:(\d+) == (\d+)", condition)
    assert comparison is not None
    # The field hides its text while the condition holds.
    assert comparison[1] == comparison[2]
    assert b' xmlns:ooow="http://openoffice.org/2004/writer"' in members(made["odt_hidden_text"])["content.xml"]


# -- what stands in the pixels -----------------------------------------------------------------

SVG: Final = "{http://www.w3.org/2000/svg}"
#: Sizes at which a word is compared, well around those of the builder; the test does not ask it.
SIZES: Final = range(8, 41)
#: The part of the ink that may differ between a picture and the word it is taken for.
TOLERANCE: Final = 0.1


def uniform(image: Image.Image) -> bool:
    # None stands for more colours than asked for.
    return image.convert("RGB").getcolors(1) is not None


def ink(image: Image.Image) -> Image.Image | None:
    """The dark pixels of a picture as white on black, cut to their frame."""
    dark = image.convert("L").point([255] * 128 + [0] * 128)
    box = dark.getbbox()
    return dark.crop(box) if box else None


@functools.cache
def word_ink(word: str, size: int) -> Image.Image:
    font = ImageFont.load_default(size=size)
    canvas = Image.new("L", (int(font.getlength(word)) + 40, 3 * size), 255)
    ImageDraw.Draw(canvas).text((20, size // 2), word, fill=0, font=font)
    found = ink(canvas)
    assert found is not None
    return found


def shows_word(image: Image.Image, word: str) -> bool:
    """Whether the ink of a picture is the ink of this word at some size."""
    seen = ink(image)
    if seen is None:
        return False
    for size in SIZES:
        want = word_ink(word, size)
        if abs(want.width - seen.width) > 2 or abs(want.height - seen.height) > 1:
            continue
        canvas = Image.new("L", (max(want.width, seen.width), max(want.height, seen.height)), 0)
        other = canvas.copy()
        canvas.paste(want)
        other.paste(seen)
        wrong = ImageChops.difference(canvas, other).histogram()[255]
        if wrong <= TOLERANCE * want.histogram()[255]:
            return True
    return False


def read_word(image: Image.Image) -> str | None:
    """The slot whose marker a picture shows, or the harmless word it shows; None is neither."""
    words = {**MARKERS, **{word: word for word in builder().PLAIN_WORDS}}
    found = [slot for slot, value in words.items() if shows_word(image, value)]
    assert len(found) <= 1
    return found[0] if found else None


def jpeg_end(data: bytes) -> int:
    """Where the first picture of some JPEG bytes ends, segment by segment, behind its EOI."""
    at = 2
    while data[at + 1] != 0xDA:
        at += 2 + int.from_bytes(data[at + 2 : at + 4], "big")
    return data.index(b"\xff\xd9", at) + 2


def exif_preview(data: bytes) -> bytes | None:
    """The preview in the second directory of the metadata, by its two tags."""
    raw = Image.open(io.BytesIO(data)).info.get("exif", b"").removeprefix(b"Exif\0\0")
    if not raw:
        return None
    first = struct.unpack_from("<I", raw, 4)[0]
    second = struct.unpack_from("<I", raw, first + 2 + 12 * struct.unpack_from("<H", raw, first)[0])[0]
    if second == 0:
        return None
    tags = {}
    for index in range(struct.unpack_from("<H", raw, second)[0]):
        tag, _, _, value = struct.unpack_from("<HHII", raw, second + 2 + 12 * index)
        tags[tag] = value
    return raw[tags[0x0201] : tags[0x0201] + tags[0x0202]]


def pictures_in_text(data: bytes) -> list[bytes]:
    """Every picture that stands as base64 in a text or an attribute of a part."""
    found = []
    for text in texts(tree(data)):
        for piece in re.findall(r"[A-Za-z0-9+/]{100,}={0,2}", text):
            raw = base64.b64decode(piece + "=" * (-len(piece) % 4))
            if raw.startswith((b"\x89PNG", b"\xff\xd8\xff")):
                found.append(raw)
    return found


def path_picture(data: bytes) -> Image.Image | None:
    """The rectangles of the paths of an SVG, filled at one pixel per unit."""
    root = tree(data)
    boxes = [
        [int(value) for value in run]
        for item in root.iter(f"{SVG}path")
        for run in re.findall(r"M(\d+) (\d+)h(\d+)v(\d+)h-\d+z", str(item.get("d")))
    ]
    if not boxes:
        return None
    image = Image.new("L", (int(str(root.get("width"))), int(str(root.get("height")))), 255)
    for x, y, width, height in boxes:
        ImageDraw.Draw(image).rectangle((x, y, x + width - 1, y + height - 1), fill=0)
    return image


def veiled_colours(part: bytes) -> bool:
    """Whether a picture has colours of more than one value where its transparency is full."""
    image = Image.open(io.BytesIO(part))
    if image.mode != "RGBA":
        return False
    veil = image.getchannel("A").point([255] + [0] * 255)
    ranges = [image.getchannel(band).histogram(veil) for band in "RGB"]
    return any(sum(count > 0 for count in values) > 1 for values in ranges)


def look(view: str, found: list[bytes]) -> dict[str, Image.Image]:
    """The one picture found in a part under the name of its view; a second one would be lost here."""
    assert len(found) <= 1
    return {view: Image.open(io.BytesIO(found[0]))} if found else {}


def views(part: bytes) -> dict[str, Image.Image]:
    """Every way to look at a picture. whole is the usual one: the first frame on white paper."""
    kind = kind_of(part)
    if kind == "xml":
        return look("inline", pictures_in_text(part))
    if kind == "vector":
        path = path_picture(part)
        inside = look("vector_raster", pictures_in_text(part))
        return inside if path is None else {**inside, "vector_path": path}
    if kind != "raster":
        return {}
    image = Image.open(io.BytesIO(part))
    if image.mode == "RGBA":
        paper = Image.new("RGBA", image.size, "white")
        mask = ImageChops.invert(image.getchannel("A"))
        return {"whole": Image.alpha_composite(paper, image), "colour": image.convert("RGB"), "mask": mask}
    found: dict[str, Image.Image] = {"whole": image.convert("RGB")}
    if image.format == "JPEG":
        behind = part[jpeg_end(part) :]
        preview = exif_preview(part)
        found |= {"appended": Image.open(io.BytesIO(behind))} if behind else {}
        found |= {"preview": Image.open(io.BytesIO(preview))} if preview else {}
    for number in range(1, getattr(image, "n_frames", 1)):
        image.seek(number)
        found[f"frame{number + 1}"] = image.convert("RGB")
    return found


@functools.cache
def sights(data: bytes) -> list[tuple[str, str, str]]:
    """Part, view and what it shows, for every view of a file that shows a known word."""
    return [
        (name, view, word)
        for name, part in members(data).items()
        for view, image in views(part).items()
        if (word := read_word(image)) is not None
    ]


#: What the builder calls the look at which a painted marker shows.
LOOKS: Final = ("whole", "colour", "mask", "preview", "appended", "frame2", "vector_raster", "vector_path", "inline")
#: Painted markers no layer promises: the picture is reported instead (UNREADABLE).
BEYOND: Final = ("docx_tiny_14", "docx_svg_raster", "docx_svg_path", "docx_inline_image")


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_every_painted_marker_shows_in_the_one_view_its_row_names_and_in_no_other(made: Files, name: str) -> None:
    said = [(row.part, row.form, row.slot) for row in made.rows if row.name == name and row.form in LOOKS]
    found = [one for one in sights(made[name]) if one[2] in MARKERS]
    promised = {value for values in EXPECTED[name].get("embedded_images", {}).values() for value in values}
    unsaid = [slot for _, _, slot in found if slot not in BEYOND and MARKERS[slot] not in promised]
    unseen = [slot for slot, value in MARKERS.items() if value in promised and slot not in {one[2] for one in found}]

    assert sorted(found) == sorted(said)
    assert unsaid == unseen == []


def test_the_usual_look_shows_a_marker_in_the_small_pictures_only(made: Files) -> None:
    usual = {slot for name in made.data for _, view, slot in sights(made[name]) if view == "whole" and slot in MARKERS}

    assert usual == set(TINY_HEIGHTS)


@pytest.mark.parametrize("name", [name for name in sorted(EXPECTED) if name.startswith("docx_")])
def test_the_document_places_every_picture_it_has(made: Files, name: str) -> None:
    parts = members(made[name])
    main = parts["word/document.xml"]
    kept = {part for part, data in parts.items() if part.startswith("word/media/") and kind_of(data) != "xml"}
    ids = {
        str(item.get("Id")): posixpath.normpath(f"word/{item.get('Target')}")
        for item in tree(parts["word/_rels/document.xml.rels"]).iter(RELATION)
    }
    placed = {ids[str(value)] for item in tree(main).iter() if (value := item.get(f"{R}embed")) is not None}

    assert placed == kept


def test_a_word_is_told_apart_from_every_other_and_from_a_damaged_one() -> None:
    # The canary is the same in all of them: only the suffix can make the difference.
    values = [*MARKERS.values(), *builder().PLAIN_WORDS]
    mixed = [index for index, value in enumerate(values) for other in values if (value == other) != twin(value, other)]

    assert mixed == []
    assert read_word(Image.new("L", (300, 40), 255)) is None


def twin(value: str, other: str) -> bool:
    canvas = Image.new("L", (900, 60), 255)
    ImageDraw.Draw(canvas).text((7, 9), value, fill=0, font=ImageFont.load_default(size=32))
    return shows_word(canvas, other)


# -- the structure words -----------------------------------------------------------------------


def archive_depth(data: bytes) -> int:
    """How many archives lie inside of one another; 0 is a package without one."""
    inner = [archive_depth(part) + 1 for part in members(data).values() if kind_of(part) == "archive"]
    return max(inner, default=0)


def objects_of(parts: dict[str, bytes]) -> list[str]:
    """What is a file inside of the file: objects, packages and foreign documents (D-05-14)."""
    if "mimetype" in parts:
        return sorted({name.split("/")[0] for name in parts if re.match(r"Object \d+/|ObjectReplacements/", name)})
    kinds = ("oleObject", "package", "aFChunk")
    return sorted(
        {name for name in parts if name.startswith("word/embeddings/")}
        | {target for kind, target in relations(parts) if kind in kinds}
    )


def unreadable(data: bytes) -> set[str]:
    """The reasons for unverifiable that a file raises, found without any module of the checker."""
    parts = members(data)
    reasons: set[str] = set()
    rasters = [Image.open(io.BytesIO(part)) for part in parts.values() if kind_of(part) == "raster"]
    if any(min(image.size) < LOWEST_READABLE and not uniform(image) for image in rasters):
        reasons.add("image_small")
    if any(kind_of(part) == "vector" for part in parts.values()):
        reasons.add("image_vector")
    if any(kind_of(part) == "xml" and pictures_in_text(part) for part in parts.values()):
        reasons.add("image_inline")
    if archive_depth(data) > CHECKER_DEPTH:
        reasons.add("depth_reached")
    if any(kind_of(part) == "unknown" for name, part in parts.items() if name not in ("mimetype", *objects_of(parts))):
        reasons.add("part_unknown")
    return reasons


def structure_words(data: bytes) -> set[str]:
    """The structure words of 05-05 a file raises, found without any module of the checker."""
    parts = members(data)
    words: set[str] = set()
    if objects_of(parts):
        words.add("attachment_present")
    if "mimetype" not in parts and without_relation(parts):
        words.add("unexpected_part")
    if unreadable(data):
        words.add("unverifiable")
    if any(veiled_colours(part) for part in parts.values() if kind_of(part) == "raster"):
        words.add("orphan_content")
    return words


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_a_file_raises_exactly_the_structure_words_of_the_table(made: Files, name: str) -> None:
    assert structure_words(made[name]) == set(STRUCTURE.get(name, ()))
    assert unreadable(made[name]) == set(UNREADABLE.get(name, ()))


def test_the_frozen_docx_of_the_zoo_have_none_of_the_structures_built_here() -> None:
    words = {}
    hidden = []
    for path in sorted((REPO_ROOT / "ci" / "zoo" / "files").glob("*.docx")):
        words[path.stem] = structure_words(path.read_bytes())
        hidden += [path.stem for text in docx_text(path.read_bytes())[1].split() if text]

    # Real files of Word, so this is the healthy case of the readers above as well.
    assert len(words) == 9
    assert {name: found for name, found in words.items() if found} == {"docx_chart_cache": {"attachment_present"}}
    assert hidden == []


@pytest.mark.parametrize("name", sorted(set(COUNTERPARTS) - set(HIDDEN)))
def test_no_marker_of_a_leak_is_left_in_its_counterpart(made: Files, name: str) -> None:
    counterpart = COUNTERPARTS[name]
    painted = {slot for _, _, slot in sights(made[counterpart])}
    left = [slot for slot in made.slots(name) if places_of(made[counterpart], MARKERS[slot], depth=9)]
    left += [slot for slot in made.slots(name) if slot in painted]

    assert made.slots(counterpart) == []
    assert left == []
    assert set(STRUCTURE.get(counterpart, ())) < set(STRUCTURE.get(name, ())) or made.slots(name)


# -- the place of every marker, case by case ---------------------------------------------------


def escaped(text: str, form: str) -> bytes:
    return "".join(form.format(ord(letter)) for letter in text).encode()


def test_xmlentity_spells_each_marker_in_references_of_its_own_kind_only(made: Files) -> None:
    main = members(made["docx_xmlentity"])["word/document.xml"]
    forms = {"docx_xmlentity_hex": "&#x{:X};", "docx_xmlentity_decimal": "&#{};"}
    counted = {
        slot: [main.count(escaped(MARKERS[slot], form)) for form in forms.values()]
        for slot in ("docx_xmlentity_hex", "docx_xmlentity_decimal")
    }
    readable = [
        slot for slot in forms for part in members(made["docx_xmlentity"]).values() if spelled(part, MARKERS[slot])
    ]
    # A piece of a marker in plain letters would be a hit for a careless search as well.
    canary_seen = CANARY[:4].encode() in main
    plain = members(made["docx_xmlentity_plain"])["word/document.xml"]

    assert counted == {"docx_xmlentity_hex": [1, 0], "docx_xmlentity_decimal": [0, 1]}
    assert readable == []
    assert not canary_seen
    # The counterpart is written in the same two spellings.
    assert [len(re.findall(form, plain)) > 20 for form in (rb"&#x[0-9A-F]+;", rb"&#\d+;")] == [True, True]


def test_no_relation_names_the_orphan_part_and_one_names_the_same_part_in_its_counterpart(made: Files) -> None:
    [row] = [row for row in made.rows if row.slot == "docx_orphan_part"]
    leak, linked = made["docx_orphan_part"], made["docx_orphan_part_linked"]
    footers = [*tree(members(linked)["word/document.xml"]).iter(f"{W}footerReference")]

    assert without_relation(members(leak)) == [row.part]
    assert pointing_at(leak, row.part) == 0
    assert pointing_at(linked, row.part) == 1
    assert without_relation(members(linked)) == []
    assert len(footers) == 1


def test_one_relation_names_the_unknown_part_and_no_search_reads_it(made: Files) -> None:
    [row] = [row for row in made.rows if row.slot == "docx_unknown_part"]
    leak = made["docx_unknown_part"]
    part = members(leak)[row.part]
    value = MARKERS["docx_unknown_part"].encode()
    # The one key the marker does stand under; the test looks for it and does not take it from the builder.
    keys = [key for key in range(256) if bytes(byte ^ key for byte in value) in part]
    turned = value[::-1] in part or value.lower() in part.lower()
    known = members(made["docx_unknown_part_known"])

    assert pointing_at(leak, row.part) == 1
    assert kind_of(part) == "unknown"
    assert len(keys) == 1
    assert keys != [0]
    assert not turned
    assert len(known) == len(members(leak))
    assert {kind_of(one) for one in known.values()} == {"xml"}


def test_the_nested_chain_goes_beyond_the_depth_of_the_checker(made: Files) -> None:
    depths = {name: archive_depth(made[name]) for name in made.data}
    nested = {name: depth for name, depth in depths.items() if depth > ZIP_MAX_DEPTH}
    value = MARKERS["docx_nested_deep"]
    within = places_of(made["docx_nested_deep"], value)
    beyond = places_of(made["docx_nested_deep"], value, depth=9)
    [row] = [row for row in made.rows if row.slot == "docx_nested_deep"]

    # Clearly beyond and clearly within, whether the DOCX itself counts as a level or not.
    assert nested == {"docx_nested_deep": CHECKER_DEPTH + 2, "docx_nested_shallow": CHECKER_DEPTH - 1}
    assert within == []
    assert beyond == [row.part]


def test_the_embedded_object_is_a_real_compound_file_with_neutral_content(made: Files) -> None:
    from pii_redaction_backend.intake import magic

    parts = members(made["docx_embedded_object"])
    [name] = objects_of(parts)
    blob = parts[name]
    streams = magic._stream_names(io.BytesIO(blob), len(blob))
    used = [item for item in tree(parts["word/document.xml"]).iter() if item.tag.endswith("}OLEObject")]

    assert name.startswith("word/embeddings/")
    assert kind_of(parts[name]) == "compound"
    assert streams == {"\x01Ole10Native"}
    assert parts[name].count(b"Hausordnung") > 0
    assert len(used) == 1
    assert pointing_at(made["docx_embedded_object"], name) == 1


def test_the_altchunk_takes_in_a_foreign_document_from_the_main_part(made: Files) -> None:
    parts = members(made["docx_altchunk"])
    [name] = objects_of(parts)
    chunks = [*tree(parts["word/document.xml"]).iter(f"{W}altChunk")]

    assert not name.startswith("word/embeddings/")
    assert len(chunks) == 1
    assert b"Hausordnung" in parts[name]


def test_the_odt_object_is_a_folder_with_its_own_content_and_a_replacement_picture(made: Files) -> None:
    parts = members(made["odt_embedded_object"])
    drawn = [item for item in tree(parts["content.xml"]).iter() if item.tag.endswith("}object")]
    listed = {
        item.get(f"{MANIFEST}full-path"): item.get(f"{MANIFEST}media-type")
        for item in tree(parts["META-INF/manifest.xml"])
    }

    assert objects_of(parts) == ["Object 1", "ObjectReplacements"]
    assert [item.get("{http://www.w3.org/1999/xlink}href") for item in drawn] == ["./Object 1"]
    assert str(listed["Object 1/"]).startswith("application/vnd.oasis.opendocument.")
    assert kind_of(parts["ObjectReplacements/Object 1"]) == "raster"


def pictures(data: bytes) -> dict[str, bytes]:
    """The picture files of a DOCX by their part."""
    return {name: part for name, part in members(data).items() if name.startswith("word/media/")}


def test_the_metadata_of_a_picture_carry_one_marker_in_letters_and_one_in_utf16(made: Files) -> None:
    [leak] = pictures(made["docx_image_exif"]).values()
    [clean] = pictures(made["docx_image_exif_plain"]).values()
    tags = {name: dict(Image.open(io.BytesIO(part)).getexif()) for name, part in (("leak", leak), ("clean", clean))}
    wide = bytes(tags["leak"][0x9C9D]).decode("utf-16-le").rstrip("\0")
    right = (tags["leak"][0x013B] == MARKERS["docx_exif_ascii"], wide == MARKERS["docx_exif_utf16"])
    forms = [spelled(leak, MARKERS[slot]) for slot in ("docx_exif_ascii", "docx_exif_utf16")]

    assert right == (True, True)
    assert forms[0] == ["plain"]
    # Shifted by one byte the same letters read as the other order too; what counts is that none is plain.
    assert "utf16le" in forms[1]
    assert "plain" not in forms[1]
    # The counterpart has the same two entries with harmless words, and the same pixels.
    assert set(tags["clean"]) == set(tags["leak"])
    assert Image.open(io.BytesIO(leak)).tobytes() == Image.open(io.BytesIO(clean)).tobytes()


def test_the_small_pictures_have_the_heights_of_the_table_and_one_is_a_single_point(made: Files) -> None:
    heights = {
        slot: Image.open(io.BytesIO(members(made["docx_tiny_images"])[part])).height
        for part, _, slot in sights(made["docx_tiny_images"])
    }
    points = [image for part in pictures(made["docx_tiny_images"]).values() if (image := opened(part)).size == (1, 1)]
    plain = sorted(opened(part).height for part in pictures(made["docx_tiny_images_plain"]).values())
    harmless = [word for _, _, word in sights(made["docx_tiny_images_plain"])]

    assert heights == TINY_HEIGHTS
    assert len(points) == 1
    assert uniform(points[0])
    # The counterpart lacks the height below the limit, and shows harmless words at the others.
    assert plain == [1, *sorted(set(TINY_HEIGHTS.values()) - {14})]
    assert len(harmless) == 4


def opened(part: bytes) -> Image.Image:
    return Image.open(io.BytesIO(part))


def test_the_svg_pictures_are_named_by_the_extension_and_have_a_harmless_stand_in(made: Files) -> None:
    parts = members(made["docx_svg"])
    named = [item for item in tree(parts["word/document.xml"]).iter() if item.tag.endswith("}svgBlip")]
    vectors = [part for part in parts.values() if kind_of(part) == "vector"]
    whole = [word for _, view, word in sights(made["docx_svg"]) if view == "whole"]
    other = {view for _, view, _ in sights(made["docx_svg_png"])}

    assert len(named) == len(vectors) == 2
    assert [b"base64," in part for part in vectors] == [True, False]
    assert len(whole) == 1
    assert whole[0] in builder().PLAIN_WORDS
    assert other == {"whole"}


def test_one_picture_hides_its_word_under_the_transparency_and_one_in_it(made: Files) -> None:
    images = {
        slot: opened(members(made["docx_image_alpha"])[part]) for part, _, slot in sights(made["docx_image_alpha"])
    }
    colour, mask = images["docx_alpha_colour"], images["docx_alpha_mask"]
    healthy = [opened(part) for part in pictures(made["docx_image_alpha_plain"]).values()]

    assert colour.getchannel("A").getextrema() == (0, 0)
    assert not uniform(colour)
    # White on white: neither the colours nor the sheet show the word, the transparency alone does.
    assert colour.mode == mask.mode == "RGBA"
    assert uniform(mask.convert("RGB"))
    assert mask.getchannel("A").getextrema() == (0, 255)
    # The counterpart keeps both kinds of channel: one all clear over one colour, one opaque with a word.
    assert [image.getchannel("A").getextrema() for image in healthy] == [(0, 0), (255, 255)]
    assert uniform(healthy[0].convert("RGB"))
    assert [view for _, view, _ in sights(made["docx_image_alpha_plain"])] == ["whole", "colour"]


@pytest.mark.parametrize("name", ["docx_image_preview", "docx_image_preview_plain"])
def test_the_second_picture_of_a_jpeg_starts_in_its_metadata_and_behind_its_end(made: Files, name: str) -> None:
    within, behind = pictures(made[name]).values()
    first = within.index(b"\xff\xe1")
    size = int.from_bytes(within[first + 2 : first + 4], "big")
    starts = [found.start() for found in re.finditer(rb"\xff\xd8\xff", within)]
    later = [found.start() for found in re.finditer(rb"\xff\xd8\xff", behind)]
    main = [word for _, view, word in sights(made[name]) if view == "whole"]

    assert starts[0] == 0
    assert len(starts) == 2
    assert first < starts[1] < first + 2 + size
    assert jpeg_end(within) == len(within)
    assert later == [0, jpeg_end(behind)]
    # What a program shows of either file is a harmless word.
    assert len(main) == 2
    assert set(main) <= set(builder().PLAIN_WORDS)


def test_the_preview_of_the_counterpart_shows_what_the_picture_shows(made: Files) -> None:
    found = {(part, view): word for part, view, word in sights(made["docx_image_preview_plain"])}
    [part] = [part for part, view in found if view == "preview"]

    assert found[part, "preview"] == found[part, "whole"]


@pytest.mark.parametrize("name", ["docx_image_frames", "docx_image_frames_plain"])
def test_the_frames_of_a_gif_and_a_tiff_differ_and_the_first_is_harmless(made: Files, name: str) -> None:
    images = [opened(part) for part in pictures(made[name]).values()]
    counted = [(image.format, getattr(image, "n_frames", 1)) for image in images]
    first = [word for _, view, word in sights(made[name]) if view == "whole"]
    second = [word for _, view, word in sights(made[name]) if view == "frame2"]

    assert counted == [("GIF", 2), ("TIFF", 2)]
    assert len(first) == len(second) == 2
    assert set(first) <= set(builder().PLAIN_WORDS)
    assert set(first).isdisjoint(second)


def test_the_inline_picture_is_bound_to_the_document_and_no_file_of_the_archive(made: Files) -> None:
    parts = members(made["docx_inline_image"])
    carrying = [name for name, part in parts.items() if kind_of(part) == "xml" and pictures_in_text(part)]
    bindings = list(tree(parts["word/document.xml"]).iter(f"{W}dataBinding"))
    own = [str(value) for item in tree(parts["customXml/itemProps1.xml"]).iter() for value in item.attrib.values()]
    clean = members(made["docx_inline_image_plain"])

    assert carrying == ["customXml/item1.xml"]
    assert [item.get(f"{W}storeItemID") for item in bindings] == own[:1]
    # The same picture stands in both documents as a file; the counterpart keeps a text in the part.
    assert pictures(made["docx_inline_image"]) == pictures(made["docx_inline_image_plain"])
    assert "customXml/item1.xml" in clean


def test_the_photo_is_not_of_one_colour_and_shows_no_word(made: Files) -> None:
    [photo] = [opened(part) for part in pictures(made["docx_photo"]).values()]
    tones = sum(count > 0 for count in photo.convert("L").histogram())

    assert not uniform(photo)
    assert min(photo.size) >= 200
    assert tones > 100
    assert sights(made["docx_photo"]) == []


# -- values that are put together when the document is shown -------------------------------------


def joined_views(data: bytes) -> Iterator[str]:
    """Every part as it is, without its tags, and its texts and attributes in a row."""
    for part in members(data).values():
        raw = part.decode("utf-8", errors="replace")
        yield raw
        yield re.sub(r"<[^>]*>", "", raw)
        if kind_of(part) == "xml":
            root = tree(part)
            yield "".join(root.itertext())
            yield "".join(value for item in root.iter() for value in item.attrib.values())


@pytest.mark.parametrize("name", [row.file for row in ONLY_LAYER_OFFICE])
def test_a_computed_value_stands_whole_in_no_part(made: Files, name: str) -> None:
    [slot] = made.slots(name)
    whole = sum(MARKERS[slot] in view for view in joined_views(made[name]))
    canary = sum(CANARY in view for view in joined_views(made[name]))
    found = places_of(made[name], MARKERS[slot], depth=9)

    assert whole == 0
    assert canary == 0
    assert found == []


def test_the_rows_for_office_text_name_the_three_computed_cases_as_unmeasured(made: Files) -> None:
    computed = {row.name for row in made.rows if row.form == "computed"}
    rows = {row.file: row for row in ONLY_LAYER_OFFICE}
    alone = [
        row.file
        for row in ONLY_LAYER_OFFICE
        if [layer for layer, pages in EXPECTED[row.file].items() if MARKERS[row.slot] in pages[None]] == ["office_text"]
    ]

    assert set(rows) == computed == {"docx_list_label", "odt_list_label", "odt_date_field"}
    assert alone == list(rows)
    assert all(COUNTERPARTS[row.file] == row.counterpart for row in ONLY_LAYER_OFFICE)
    assert {(row.state, row.plan) for row in ONLY_LAYER_OFFICE} == {("unmeasured", "05-10")}


def word_label(data: bytes) -> str:
    """The label of the one paragraph of the third level, put together from the numbering part."""
    parts = members(data)
    levels = {
        str(item.get(f"{W}ilvl")): {child.tag.removeprefix(W): child.get(f"{W}val") for child in item}
        for item in tree(parts["word/numbering.xml"]).iter(f"{W}lvl")
    }
    used = [str(item.get(f"{W}val")) for item in tree(parts["word/document.xml"]).iter(f"{W}ilvl")]
    # One paragraph per level, in this order: every level still stands at its first number.
    assert used == ["0", "1", "2"]
    label = str(levels["2"]["lvlText"])
    for level, props in levels.items():
        assert props["numFmt"] == "decimal"
        label = label.replace(f"%{int(level) + 1}", str(props["start"]))
    return label


def odt_label(data: bytes) -> str:
    root = tree(members(data)["content.xml"])
    [level] = root.iter(f"{TEXT}list-level-style-number")
    assert len([*root.iter(f"{TEXT}list-item")]) == 1
    start = level.get(f"{TEXT}start-value")
    return f"{level.get(f'{STYLE}num-prefix')}{start}{level.get(f'{STYLE}num-suffix')}"


def odt_date(data: bytes) -> str:
    root = tree(members(data)["content.xml"])
    [field] = root.iter(f"{TEXT}date")
    [chosen] = [item for item in root.iter() if item.tag.endswith("}date-style")]
    found = re.fullmatch(r"(\d+)-(\d+)-(\d+)T(\d+):\d+:\d+", str(field.get(f"{TEXT}date-value")))
    assert found is not None
    values: dict[str, str] = dict(zip(("year", "month", "day", "hours"), found.groups(), strict=True))
    pieces = [(item.tag.rpartition("}")[2], item.text) for item in chosen]
    return "".join(str(text) if kind == "text" else str(int(values[kind])) for kind, text in pieces)


COMPUTED: Final = {"docx_list_label": word_label, "odt_list_label": odt_label, "odt_date_field": odt_date}


@pytest.mark.parametrize("name", sorted(COMPUTED))
def test_a_computed_value_is_what_the_pattern_and_the_numbers_give(made: Files, name: str) -> None:
    right = COMPUTED[name](made[name]) == MARKERS[name]
    clean = CANARY[:4] in COMPUTED[name](made[COUNTERPARTS[name]])

    assert right, f"{name}: {fingerprint(MARKERS[name])} is not what the document shows"
    assert not clean


# -- cases.json and the command ------------------------------------------------------------------


def spoken(text: str, words: Mapping[str, str]) -> list[str]:
    """The slots whose marker a text holds in the clear; the canary alone counts as well."""
    return [slot for slot, value in words.items() if value in text] + (["canary"] if CANARY in text else [])


def test_cases_json_names_every_place_by_its_fingerprint_and_never_by_its_marker(made: Files, tmp_path: Path) -> None:
    rows = builder().write_all(tmp_path)
    text = (tmp_path / "cases.json").read_text(encoding="utf-8")
    entries = json.loads(text)["files"]
    first = MARKERS["docx_orphan_part"]
    forged = text.replace(fingerprint(first), first)
    said = {
        (entry["name"], entry["case"], at["slot"], at["part"], at["place"], at["form"], at["fingerprint"])
        for entry in entries
        for at in entry["places"]
    }
    # Results first, then the assert: a failure would print the rows with their markers.
    wanted = {
        (row.name, row.case, row.slot, row.part, row.place, row.form, fingerprint(row.marker))
        for row in rows
        if row.slot
    }
    same = said == wanted
    plain, told = spoken(text, MARKERS), spoken(forged, MARKERS)

    assert same
    assert [entry["name"] for entry in entries] == list(dict.fromkeys(row.name for row in made.rows))
    assert plain == []
    # Self test: a marker in the clear is reported, by its slot.
    assert told == ["docx_orphan_part", "canary"]
    assert text.endswith("}\n")


def test_the_command_writes_every_file_and_prints_no_marker(made: Files, tmp_path: Path) -> None:
    result = subprocess.run(  # noqa: S603 - our own builder with the interpreter of this test
        [sys.executable, str(BUILDER), str(tmp_path / "out")], capture_output=True, text=True, timeout=120, check=False
    )
    written = {path.name for path in (tmp_path / "out").iterdir()}
    printed = spoken(result.stdout + result.stderr, MARKERS)

    assert result.returncode == 0
    assert written == {path.name for path in made.paths.values()} | {"cases.json"}
    assert printed == []
    assert len(result.stdout.splitlines()) == len(made.data)


@pytest.mark.parametrize("argv", [[], ["-h"], ["one", "two"]])
def test_the_command_without_one_folder_says_how_it_is_called(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    code = builder().main(argv)

    assert code == 2
    assert capsys.readouterr().err.startswith("usage: ")


def test_the_fingerprint_is_the_short_sha256() -> None:
    assert fingerprint("Beispielwert") == hashlib.sha256(b"Beispielwert").hexdigest()[:16]
