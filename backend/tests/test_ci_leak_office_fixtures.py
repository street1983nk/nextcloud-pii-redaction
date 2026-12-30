"""The builder of the leak checker's DOCX and ODT files, checked by a reader of another hand.

ci/make_leak_office_fixtures.py writes the Office cases the leak zoo does not have (plan 05-29).
A fixture proves something only if its leak really is in the file and its counterpart lacks it,
so both are measured here for every file, and never with the code that wrote it:

    the archive         zipfile and the XML reader of the standard library: every part, every
                        relation, every character reference resolved, archives inside of it
    what a reader sees  a small reader of its own that follows w:vanish through the styles and
                        text:display through the styles, the fields and the sections of an ODT
    the intake          check_zip, check_parts, check_images and the compound file reader of the
                        product accept the files

What LibreOffice shows of them was measured once by hand, see 05-29-SUMMARY.md; in the suite it
comes with 05-10. The markers contain the canary, so an assert that printed one would put it into
a public job log (T-05-129): every assert carries a truth value or names, a marker is named
through fingerprint() only, and leaky_asserts() holds that as a gate over this file.
"""

import hashlib
import io
import json
import posixpath
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any, Final
from xml.etree import ElementTree

import pytest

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
    MARKERS,
    REASONS,
    STRUCTURE,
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
    visible = {row.slot for row in made.rows if row.name == name and row.place == "page_text"}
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
    assert condition.startswith("ooow:")
    assert b' xmlns:ooow="http://openoffice.org/2004/writer"' in members(made["odt_hidden_text"])["content.xml"]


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
    return words


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_a_file_raises_exactly_the_structure_words_of_the_table(made: Files, name: str) -> None:
    assert structure_words(made[name]) == set(STRUCTURE.get(name, ()))
    assert unreadable(made[name]) == set(UNREADABLE.get(name, ()))


@pytest.mark.parametrize("name", sorted(set(COUNTERPARTS) - set(HIDDEN)))
def test_no_marker_of_a_leak_is_left_in_its_counterpart(made: Files, name: str) -> None:
    counterpart = COUNTERPARTS[name]
    left = [slot for slot in made.slots(name) if places_of(made[counterpart], MARKERS[slot], depth=9)]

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


def test_the_fingerprint_is_the_short_sha256() -> None:
    assert fingerprint("Beispielwert") == hashlib.sha256(b"Beispielwert").hexdigest()[:16]
