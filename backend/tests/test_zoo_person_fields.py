"""Every person field of every Word file of the zoo carries nobody (plan 04-41).

Word and Excel write the name of the Office sign-in into the author fields of every
file they save, and the repository is public. The entries of these files say
personal_data none, so that sentence has to be true of the fields as well. This module
reads the fields of every file Word wrote, embedded packages included, and lets three
things pass: nothing at all, the neutral name of the producer rounds, and a value of
the class table (Z17 puts its canary into the author field on purpose).

It is a list of what is allowed and not of who is forbidden, like the one of
tests/test_zoo_acrobat.py: a test that names nobody cannot leak anybody, and a name
nobody thought of is red instead of unseen. A complaint names the file, the part, the
field and the length of the text, never the text.

The reader is its own and not the one of ci/zoo/proof.py (the counter check is never
made with the pattern of the thing it checks): zipfile and a hardened lxml parser for
the packages, zlib and a byte search for the two PDF files. The fields:

    package   dc:creator and cp:lastModifiedBy of docProps/core.xml, Manager and
              Company of docProps/app.xml, w:author and w:initials in every part, and
              the same again in every package that is embedded in a package
    PDF       /Author and /T as a literal and as a hex string, in the raw bytes and in
              every stream that unpacks, and dc:creator of every XMP packet

Each kind of field has a positive control: a copy changed in memory, with a sentinel
that is no name in exactly that field, and the complaint has to name the place.
"""

import io
import json
import re
import zipfile
import zlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned

from tests.conftest import CI_ROOT
from tests.test_zoo_class_proof import leaky_zoo_asserts
from tests.test_zoo_stage_b import NEUTRAL
from tests.zoo_markers import CLASSES_JSON, classes, fingerprint

ZOO = CI_ROOT / "zoo"
FILES = ZOO / "files"
FRAGMENT = ZOO / "manifest.stage_b.json"
# Every file Word wrote. A constant, so a parametrisation reads nothing at import; a test
# below holds it against the manifest and the two counter files.
WORD_FILES = (
    "docx_chart_cache.docx",
    "docx_cropped_image.docx",
    "docx_data_binding.docx",
    "docx_glossary.docx",
    "docx_header_variants.docx",
    "docx_properties.docx",
    "docx_smartart.docx",
    "docx_textbox_fallback.docx",
    "pdf_structtree.pdf",
    "stage_b_neutral.docx",
    "stage_b_neutral.pdf",
)
# The files that still carry the name of the producer account, held until Task 3 of plan
# 04-41 rebuilds them. A case below measures the reason of each one instead of recalling it.
PENDING_0441 = (
    "docx_data_binding.docx",
    "docx_glossary.docx",
    "docx_header_variants.docx",
    "docx_properties.docx",
    "docx_smartart.docx",
    "docx_textbox_fallback.docx",
    "pdf_structtree.pdf",
    "stage_b_neutral.docx",
    "stage_b_neutral.pdf",
)
# The neutral name of every producer round of the zoo (AR-04-02, plans 04-37 and 04-41).
NEUTRAL_AUTHOR = "Sachbearbeitung Fachbereich 3"
# A text that is on no list, for the positive controls. A sentinel and no name.
FOREIGN = "ZOOFREMDEZEICHENKETTE"

CORE = "docProps/core.xml"
APP = "docProps/app.xml"
EMBEDDED = "word/embeddings/Microsoft_Excel_Worksheet.xlsx"
DC = "http://purl.org/dc/elements/1.1/"
CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
EP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
# The elements that name a person, by the part they stand in.
ELEMENTS = {
    CORE: {f"{{{DC}}}creator": "dc:creator", f"{{{CP}}}lastModifiedBy": "cp:lastModifiedBy"},
    APP: {f"{{{EP}}}Manager": "Manager", f"{{{EP}}}Company": "Company"},
}
ATTRIBUTES = {f"{{{W}}}author": "w:author", f"{{{W}}}initials": "w:initials"}
ZIP_HEAD = b"PK\x03\x04"
MAX_DEPTH = 4
MAX_STREAM_BYTES = 64 * 1024 * 1024
STREAM = re.compile(rb"stream\r?\n")
LITERAL = re.compile(rb"/(Author|T)\s*\(((?:\\.|[^\\)])*)\)", re.S)
HEX = re.compile(rb"/(Author|T)\s*<([0-9A-Fa-f\s]*)>")
XMP = re.compile(rb"<dc:creator>(.*?)</dc:creator>", re.S)
ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


@dataclass(frozen=True)
class PersonField:
    """One field that can name a person: where it stands, what it is called, what it says (never in its repr)."""

    place: str
    name: str
    text: str = field(repr=False)


# -- the reader ------------------------------------------------------------------------------


def _parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


def package_fields(blob: bytes, prefix: str = "", depth: int = 0) -> Iterator[PersonField]:
    """The person fields of one package and of every package inside it."""
    if depth > MAX_DEPTH:
        raise AssertionError(f"packages nested deeper than {MAX_DEPTH}")
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        for name in sorted(package.namelist()):
            data = package.read(name)
            if data.startswith(ZIP_HEAD):
                yield from package_fields(data, f"{prefix}{name}!", depth + 1)
            elif name.endswith((".xml", ".rels")):
                yield from _part_fields(data, name, f"{prefix}{name}")


def _part_fields(data: bytes, name: str, place: str) -> Iterator[PersonField]:
    wanted = ELEMENTS.get(name, {})
    for element in etree.fromstring(data, _parser()).iter(etree.Element):
        if element.tag in wanted:
            yield PersonField(place, wanted[element.tag], "".join(element.itertext()))
        for attribute, label in ATTRIBUTES.items():
            value = element.get(attribute)
            if value is not None:
                yield PersonField(place, label, value)


def inflated(blob: bytes) -> list[bytes]:
    """Every stream of a PDF that zlib unpacks, bounded."""
    out: list[bytes] = []
    for match in STREAM.finditer(blob):
        try:
            data = zlib.decompressobj().decompress(blob[match.end() :], MAX_STREAM_BYTES)
        except zlib.error:
            continue
        out.append(data)
    return out


def pdf_string(raw: bytes) -> str:
    """The bytes of a PDF string as text: UTF-16 with its mark, else Latin-1."""
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    return raw.decode("latin-1")


def unescaped(raw: bytes) -> bytes:
    """A PDF literal without its escapes."""

    def undo(match: re.Match[bytes]) -> bytes:
        body = match.group(1)
        if body[:1] in b"01234567":
            return bytes([int(body, 8) & 0xFF])
        return ESCAPES.get(body, body)

    return re.sub(rb"\\([0-7]{1,3}|.)", undo, raw, flags=re.S)


def pdf_fields(blob: bytes) -> Iterator[PersonField]:
    """The person fields of a PDF, in the raw bytes and in every stream that unpacks."""
    for place, piece in [("raw", blob), *(("stream", data) for data in inflated(blob))]:
        for key, body in LITERAL.findall(piece):
            yield PersonField(place, "/" + key.decode(), pdf_string(unescaped(body)))
        for key, digits in HEX.findall(piece):
            yield PersonField(place, "/" + key.decode(), pdf_string(bytes.fromhex(digits.decode())))
        for creator in XMP.findall(piece):
            yield PersonField(place, "xmp dc:creator", re.sub(rb"<[^>]+>", b"", creator).decode("utf-8", "replace"))


def person_fields(blob: bytes) -> list[PersonField]:
    return list(package_fields(blob) if blob.startswith(ZIP_HEAD) else pdf_fields(blob))


def marker_values() -> frozenset[str]:
    return frozenset(value for entry in classes().values() for value in entry["markers"].values())


def unlisted(fields: list[PersonField]) -> list[str]:
    """The fields whose text is on no list, by place, name and length and never by content."""
    allowed = {"", NEUTRAL_AUTHOR, *marker_values()}
    return [
        f"{field.place} {field.name}: an unlisted text of {len(field.text.strip())} characters"
        for field in fields
        if field.text.strip() not in allowed
    ]


def read(name: str) -> bytes:
    return (FILES / name).read_bytes()


# -- the files -------------------------------------------------------------------------------


@pytest.mark.parametrize("name", [name for name in WORD_FILES if name not in PENDING_0441])
def test_every_person_field_is_empty_neutral_or_a_marker(name: str) -> None:
    fields = person_fields(read(name))

    problems = unlisted(fields)

    assert fields != []
    assert problems == []


def test_every_pending_file_still_has_the_reason_that_holds_it() -> None:
    """A file that is clean already may not stay on the list."""
    clean = sorted(name for name in PENDING_0441 if not unlisted(person_fields(read(name))))

    assert clean == []


def test_the_list_of_word_files_is_the_manifest_plus_the_counter_files() -> None:
    entries = json.loads(FRAGMENT.read_text(encoding="utf-8"))["entries"]
    named = sorted({Path(record["file"]).name for record in entries} | set(NEUTRAL.values()))

    assert sorted(WORD_FILES) == named


def test_every_source_of_a_field_really_answers() -> None:
    """An empty result may never be a reader that read nothing."""
    by_file = {name: person_fields(read(name)) for name in WORD_FILES}
    packages = [name for name in WORD_FILES if name.endswith(".docx")]
    documents = [name for name in WORD_FILES if name.endswith(".pdf")]
    values = marker_values()

    # The branch "neutral": Word writes the last author itself, on every save.
    last_author = sorted(
        name
        for name in packages
        if [f.text for f in by_file[name] if f.place == CORE and f.name == "cp:lastModifiedBy"] == [NEUTRAL_AUTHOR]
    )
    # The branch "marker": Z17 puts its canary into the author field.
    creators = [f.text in values for f in by_file["docx_properties.docx"] if f.name == "dc:creator"]
    # The embedded workbook of Z12 is really opened.
    nested = [f.name for f in by_file["docx_chart_cache.docx"] if f.place == f"{EMBEDDED}!{CORE}"]
    # Both PDF files answer in the info dictionary and in the XMP packet.
    pdf_names = {name: {f.name for f in by_file[name]} for name in documents}

    assert last_author == [name for name in packages if name not in PENDING_0441]
    assert creators == [True]
    assert nested == ["dc:creator", "cp:lastModifiedBy"]
    assert pdf_names == {name: {"/Author", "xmp dc:creator"} for name in documents}


# -- the positive controls -------------------------------------------------------------------


def repacked(blob: bytes, change: Callable[[str, bytes], bytes]) -> bytes:
    """A copy of a package in memory with every member handed through change."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(blob)) as source, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for name in source.namelist():
            target.writestr(name, change(name, source.read(name)))
    return out.getvalue()


def with_text(blob: bytes, part: str, element: str) -> bytes:
    """A copy of a package whose element of one part says the sentinel."""

    def change(name: str, data: bytes) -> bytes:
        if name != part:
            return data
        root = etree.fromstring(data, _parser())
        found = root.find(element)
        if found is None:
            found = etree.SubElement(root, element)
        found.text = FOREIGN
        return etree.tostring(root)

    return repacked(blob, change)


def with_author_attribute(blob: bytes) -> bytes:
    """A copy of a package whose first paragraph carries the sentinel as w:author."""

    def change(name: str, data: bytes) -> bytes:
        if name != "word/document.xml":
            return data
        root = etree.fromstring(data, _parser())
        root.find(f".//{{{W}}}p").set(f"{{{W}}}author", FOREIGN)
        return etree.tostring(root)

    return repacked(blob, change)


def with_nested(blob: bytes) -> bytes:
    """A copy of Z12 whose embedded workbook carries the sentinel as its author."""

    def change(name: str, data: bytes) -> bytes:
        return with_text(data, CORE, f"{{{DC}}}creator") if name == EMBEDDED else data

    return repacked(blob, change)


def pdf_with(addition: bytes) -> bytes:
    return b"%PDF-1.7\n1 0 obj\n" + addition + b"\nendobj\n%%EOF\n"


HEX_FOREIGN = (b"\xfe\xff" + FOREIGN.encode("utf-16-be")).hex().encode()
OCTAL_FOREIGN = b"".join(b"\\%03o" % code for code in FOREIGN.encode())
XMP_FOREIGN = b"<dc:creator><rdf:Seq><rdf:li>" + FOREIGN.encode() + b"</rdf:li></rdf:Seq></dc:creator>"

PLANTED: dict[str, tuple[Callable[[], bytes], str]] = {
    "core creator": (
        lambda: with_text(read("docx_cropped_image.docx"), CORE, f"{{{DC}}}creator"),
        f"{CORE} dc:creator",
    ),
    "core last author": (
        lambda: with_text(read("docx_cropped_image.docx"), CORE, f"{{{CP}}}lastModifiedBy"),
        f"{CORE} cp:lastModifiedBy",
    ),
    "embedded workbook": (lambda: with_nested(read("docx_chart_cache.docx")), f"{EMBEDDED}!{CORE} dc:creator"),
    "company": (lambda: with_text(read("docx_cropped_image.docx"), APP, f"{{{EP}}}Company"), f"{APP} Company"),
    "manager": (lambda: with_text(read("docx_cropped_image.docx"), APP, f"{{{EP}}}Manager"), f"{APP} Manager"),
    "w:author": (lambda: with_author_attribute(read("docx_cropped_image.docx")), "word/document.xml w:author"),
    "pdf literal": (lambda: pdf_with(b"<</Author(" + FOREIGN.encode() + b")>>"), "raw /Author"),
    "pdf octal": (lambda: pdf_with(b"<</T(" + OCTAL_FOREIGN + b")>>"), "raw /T"),
    "pdf hex": (lambda: pdf_with(b"<</Author<" + HEX_FOREIGN + b">>>"), "raw /Author"),
    "pdf stream": (
        lambda: pdf_with(b"stream\n" + zlib.compress(b"<</Author(" + FOREIGN.encode() + b")>>") + b"\nendstream"),
        "stream /Author",
    ),
    "xmp": (lambda: pdf_with(XMP_FOREIGN), "raw xmp dc:creator"),
}


@pytest.mark.parametrize("kind", sorted(PLANTED))
def test_a_foreign_text_in_a_field_is_named_by_place_and_length_and_never_by_value(kind: str) -> None:
    build, place = PLANTED[kind]
    wanted = f"{place}: an unlisted text of {len(FOREIGN)} characters"

    problems = unlisted(person_fields(build()))

    assert wanted in problems
    assert FOREIGN not in " ".join(problems)


# -- the hygiene of this module itself -------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    source = Path(__file__).read_text(encoding="utf-8")
    every = marker_values()

    here = sorted({fingerprint(value) for value in every if value in source})
    table = sorted({fingerprint(value) for value in every if value in CLASSES_JSON.read_text("utf-8")})

    assert here == []
    assert len(table) == len(every)


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"

    assert leaky_zoo_asserts(forged) == [2]
    assert leaky_zoo_asserts(Path(__file__).read_text(encoding="utf-8")) == []
