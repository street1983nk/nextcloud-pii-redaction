"""The small DOCX and ODT files of the leak checker, made in a temporary folder, never checked in.

usage: python3 ci/make_leak_office_fixtures.py <outdir>

One file per Office case the leak zoo (ci/zoo) does not have, each with its own markers: the
canary PIIKANARIE7Q4XZ9 plus a suffix of capitals, so ci/canary.sh finds every marker that
leaks. backend/tests/leak_office_markers.py says why each case is here, what every layer has
to find in it and which file is its counterpart without the leak.

No file is built with a library that checks or redacts (PyMuPDF, pikepdf, lxml, pypdf,
pdfminer.six, pypdfium2): a file made by the hand that later reads it proves nothing about
their independence (T-05-128). Every part, relation and archive is written here with the
standard library. Pillow alone helps, with its bundled font: it paints the pictures.

Parts and text
  docx_clean, odt_clean   a letter head and one sentence, no marker and nothing to report
  docx_xmlentity          one marker as hexadecimal, one as decimal character references;
                          docx_xmlentity_plain spells harmless words the same two ways
  docx_orphan_part        a footer that no relation names; docx_orphan_part_linked has a
                          footer of the same name that the document shows
  docx_unknown_part       a part with a relation that is neither XML nor picture nor archive,
                          its marker in a form no search knows; docx_unknown_part_known has a
                          part of a known kind instead
  docx_nested_deep        archives in archives, deeper than the checker follows them;
                          docx_nested_shallow is a chain it follows to its end
  docx_hidden_text        w:vanish in the run, in a character style and in the style a
                          paragraph style is based on; docx_hidden_text_shown shows the text
  odt_hidden_text         text:display none in a text style, text:hidden-text and a hidden
                          section; odt_hidden_text_shown shows the same text

Files inside of the file, neutral, a finding all the same (D-05-14)
  docx_embedded_object    an OLE object in word/embeddings
  docx_altchunk           a foreign document taken in with w:altChunk
  odt_embedded_object     an object folder with its replacement picture

cases.json beside the files says what stands where, with fingerprints instead of markers.
Every person, place and address is invented. The canary never stands in a file name.
"""

import functools
import io
import struct
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final, NamedTuple

from PIL import Image, ImageDraw, ImageFont

CANARY: Final = "PIIKANARIE7Q4XZ9"

# Slot -> marker. backend/tests/leak_office_markers.py keeps the same literal; the tests read this
# one with ast (a runner has no package structure to import from) and hold both equal.
MARKERS: Final[dict[str, str]] = {
    "docx_xmlentity_hex": "PIIKANARIE7Q4XZ9BSECHZEHN",
    "docx_xmlentity_decimal": "PIIKANARIE7Q4XZ9BDEZIMAL",
    "docx_orphan_part": "PIIKANARIE7Q4XZ9BVERWAIST",
    "docx_unknown_part": "PIIKANARIE7Q4XZ9BUNBEKANNT",
    "docx_nested_deep": "PIIKANARIE7Q4XZ9BSCHACHTEL",
    "docx_hidden_run": "PIIKANARIE7Q4XZ9BVERDECKT",
    "docx_hidden_character": "PIIKANARIE7Q4XZ9BZEICHENART",
    "docx_hidden_paragraph": "PIIKANARIE7Q4XZ9BABSATZART",
    "odt_hidden_span": "PIIKANARIE7Q4XZ9BSPANNE",
    "odt_hidden_field": "PIIKANARIE7Q4XZ9BFELDTEXT",
    "odt_hidden_section": "PIIKANARIE7Q4XZ9BBEREICH",
}

LETTER_HEAD: Final = "Stadt Musterhausen, Amt für Zentrale Dienste, Vermerk zur Akte 30-1-207/2026"
NEUTRAL: Final = "Vermerk ohne Personenbezug"
#: The content of every file inside of a file; it names no person.
NOTE: Final = "Hausordnung für das Rathaus: Die Türen schließen um 18 Uhr, Fahrräder stehen im Hof."
#: Harmless words where a leak has its markers.
PLAIN_WORDS: Final = ("SONNENBLUMENKERNE", "WETTERSTATIONEN", "FAHRRADSCHUPPEN", "GARTENKALENDER", "BLUMENKASTEN")


def _line(slot: str) -> str:
    return f"Rückfragen an Frau Henrike Vollmer, Merkzeichen {MARKERS[slot]}"


# -- the archive -----------------------------------------------------------------------------

type Data = str | bytes


def _bytes(data: Data) -> bytes:
    return data.encode("utf-8") if isinstance(data, str) else data


def write_zip(parts: Sequence[tuple[str, Data]]) -> bytes:
    """The archive writer: parts in this order, one date for all, a mimetype stored as it is."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in parts:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 30, 0, 0, 0))
            # zipfile writes the system it runs on; the same bytes are wanted everywhere.
            info.create_system = 0
            info.compress_type = zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED
            archive.writestr(info, _bytes(data))
    return buffer.getvalue()


def xml_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# -- pictures --------------------------------------------------------------------------------

FONT_PX: Final = 32


@functools.cache
def _font(size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.load_default(size=size)
    if not isinstance(font, ImageFont.FreeTypeFont):
        msg = "Pillow without FreeType has no font of a chosen size"
        raise RuntimeError(msg)
    return font


def painted_word(text: str) -> Image.Image:
    """Black letters on white, grey, with a white margin of one line."""
    left, top, right, bottom = (int(value) for value in _font(FONT_PX).getbbox(text))
    image = Image.new("L", (right - left + 2 * FONT_PX, bottom - top + 2 * FONT_PX), 255)
    ImageDraw.Draw(image).text((FONT_PX - left, FONT_PX - top), text, fill=0, font=_font(FONT_PX))
    return image


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


# -- the compound file of an OLE object --------------------------------------------------------

SECTOR: Final = 512
CFB_FREE: Final = 0xFFFFFFFF
CFB_END: Final = 0xFFFFFFFE
CFB_FAT: Final = 0xFFFFFFFD
#: A stream below this size would stand in the mini stream; the note is repeated until it does not.
CFB_MINI_CUTOFF: Final = 4096
#: The class of a packaged file (Packager), 0003000C-0000-0000-C000-000000000046.
PACKAGE_CLASS: Final = bytes.fromhex("0c00030000000000c000000000000046")


def _cfb_entry(name: str, kind: int, child: int, start: int, size: int, clsid: bytes = bytes(16)) -> bytes:
    """One directory entry of 128 bytes ([MS-CFB] 2.6): kind 5 is the root, 2 a stream."""
    encoded = name.encode("utf-16-le") + b"\0\0"
    links = struct.pack("<III", CFB_FREE, CFB_FREE, child)
    return (
        encoded.ljust(64, b"\0")
        + struct.pack("<HBB", len(encoded), kind, 1)
        + links
        + clsid
        + bytes(20)
        + struct.pack("<IQ", start, size)
    )


def compound_file(stream: str, data: bytes) -> bytes:
    """A compound file with one stream: sector 0 the table, 1 the directory, from 2 on the stream."""
    count = -(-len(data) // SECTOR)
    chain = [CFB_FAT, CFB_END, *range(3, 2 + count), CFB_END]
    table = struct.pack(f"<{SECTOR // 4}I", *chain, *[CFB_FREE] * (SECTOR // 4 - len(chain)))
    unused = bytes(68) + struct.pack("<III", CFB_FREE, CFB_FREE, CFB_FREE) + bytes(48)
    directory = _cfb_entry("Root Entry", 5, 1, CFB_END, 0, PACKAGE_CLASS)
    directory += _cfb_entry(stream, 2, CFB_FREE, 2, len(data)) + unused * 2
    header = bytes.fromhex("d0cf11e0a1b11ae1") + bytes(16) + struct.pack("<HHHHH", 0x3E, 3, 0xFFFE, 9, 6) + bytes(6)
    header += struct.pack("<IIIIIIIII", 0, 1, 1, 0, CFB_MINI_CUTOFF, CFB_END, 0, CFB_END, 0)
    header += struct.pack("<109I", 0, *[CFB_FREE] * 108)
    return header + table + directory + data.ljust(count * SECTOR, b"\0")


def packaged_note() -> bytes:
    """A text file as Windows packs it into a document: the stream Ole10Native in a compound file."""
    note = (NOTE + "\r\n").encode("cp1252")
    note *= CFB_MINI_CUTOFF // len(note) + 1
    body = struct.pack("<H", 2) + b"hausordnung.txt\0" * 2 + struct.pack("<HH", 0, 3)
    body += struct.pack("<I", len(b"hausordnung.txt\0")) + b"hausordnung.txt\0"
    body += struct.pack("<I", len(note)) + note + bytes(2)
    return compound_file("\x01Ole10Native", struct.pack("<I", len(body)) + body)


# -- DOCX --------------------------------------------------------------------------------------

XML_HEAD: Final = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
W_NS: Final = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_NS: Final = "http://schemas.openxmlformats.org/package/2006"
WML: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml"
DOCX_NAMESPACES: Final = (
    f'xmlns:w="{W_NS}" xmlns:r="{REL_NS}" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
    'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"'
)
#: Content type of a part by its ending; every other part names its own in an Override.
ENDINGS: Final[dict[str, str]] = {
    "rels": "application/vnd.openxmlformats-package.relationships+xml",
    "xml": "application/xml",
    "bin": "application/vnd.openxmlformats-officedocument.oleObject",
    "html": "text/html",
    "zip": "application/zip",
    "dat": "application/octet-stream",
}


class Part(NamedTuple):
    """One more part of a DOCX. relation is the id the document names it with, None is no relation."""

    name: str
    data: Data
    relation: str | None
    kind: str = ""
    content_type: str | None = None


def _run(text: str, props: str = "") -> str:
    return f'<w:r>{f"<w:rPr>{props}</w:rPr>" if props else ""}<w:t xml:space="preserve">{xml_text(text)}</w:t></w:r>'


def _para(text: str, props: str = "", style: str = "") -> str:
    named = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{named}{_run(text, props)}</w:p>"


def _wpart(root: str, body: str) -> str:
    return f'{XML_HEAD}<w:{root} xmlns:w="{W_NS}">{body}</w:{root}>'


def _relations(rows: Sequence[tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{rid}" Type="{kind}" Target="{target}"/>' for rid, kind, target in rows)
    return f'{XML_HEAD}<Relationships xmlns="{PACKAGE_NS}/relationships">{body}</Relationships>'


def _target(name: str) -> str:
    """A part as seen from word/, where the relations of the document start."""
    return name.removeprefix("word/") if name.startswith("word/") else f"../{name}"


def docx(body: str, *parts: Part, section: str = "") -> bytes:
    """A DOCX: the letter head, the body, and further parts with or without a relation."""
    document = (
        f"{XML_HEAD}<w:document {DOCX_NAMESPACES}><w:body>{_para(LETTER_HEAD)}{body}"
        f'<w:sectPr>{section}<w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body></w:document>'
    )
    named = [("word/document.xml", f"{WML}.document.main+xml")]
    named += [(part.name, part.content_type) for part in parts if part.content_type]
    used = {"rels", "xml"} | {part.name.rsplit(".", 1)[-1] for part in parts if not part.content_type}
    types = (
        f'{XML_HEAD}<Types xmlns="{PACKAGE_NS}/content-types">'
        + "".join(f'<Default Extension="{end}" ContentType="{ENDINGS[end]}"/>' for end in ENDINGS if end in used)
        + "".join(f'<Override PartName="/{name}" ContentType="{kind}"/>' for name, kind in named)
        + "</Types>"
    )
    rows = [(part.relation, part.kind, _target(part.name)) for part in parts if part.relation is not None]
    return write_zip(
        [
            ("[Content_Types].xml", types),
            ("_rels/.rels", _relations([("rId1", f"{REL_NS}/officeDocument", "word/document.xml")])),
            ("word/document.xml", document),
            ("word/_rels/document.xml.rels", _relations(rows)),
            *((part.name, part.data) for part in parts),
        ]
    )


def make_docx_clean() -> bytes:
    """No marker, no part beyond the main one, nothing to report."""
    return docx(_para(NEUTRAL))


def _references(text: str, form: str) -> str:
    return "".join(form.format(ord(letter)) for letter in text)


def _xmlentity(first: str, second: str) -> bytes:
    """Two runs of which every letter is a character reference, hexadecimal and decimal."""
    body = "".join(
        f"<w:p>{_run('Merkzeichen ')}<w:r><w:t>{_references(text, form)}</w:t></w:r></w:p>"
        for text, form in ((first, "&#x{:X};"), (second, "&#{};"))
    )
    return docx(body)


def make_docx_xmlentity() -> bytes:
    """The bytes spell no marker, a program that reads the XML does."""
    return _xmlentity(MARKERS["docx_xmlentity_hex"], MARKERS["docx_xmlentity_decimal"])


def make_docx_xmlentity_plain() -> bytes:
    """Counterpart: harmless words in the same two spellings."""
    return _xmlentity(" ".join(PLAIN_WORDS[:2]), " ".join(PLAIN_WORDS[2:4]))


FOOTER: Final = "word/footer1.xml"


def _footer(text: str, relation: str | None) -> Part:
    return Part(FOOTER, _wpart("ftr", _para(text)), relation, f"{REL_NS}/footer", f"{WML}.footer+xml")


def make_docx_orphan_part() -> bytes:
    """A footer with a declared content type that no relation names: its name alone looks healthy."""
    return docx(_para(NEUTRAL), _footer(_line("docx_orphan_part"), None))


def make_docx_orphan_part_linked() -> bytes:
    """Counterpart: a footer of the same name with a harmless text, named and shown."""
    reference = '<w:footerReference w:type="default" r:id="rIdFooter1"/>'
    return docx(_para(NEUTRAL), _footer("Seite der Akte", "rIdFooter1"), section=reference)


UNKNOWN_PART: Final = "word/ablage.dat"
UNKNOWN_KEY: Final = 0x5A


def make_docx_unknown_part() -> bytes:
    """A part of an invented kind: a head and the marker, every byte of it changed with one key."""
    hidden = bytes(value ^ UNKNOWN_KEY for value in _line("docx_unknown_part").encode("utf-8"))
    kind = "https://musterhausen.example/relationships/ablage"
    return docx(_para(NEUTRAL), Part(UNKNOWN_PART, b"ABLG\x01\0\0\0" + hidden, "rIdAblage1", kind))


def make_docx_unknown_part_known() -> bytes:
    """Counterpart: as many parts, but the further one is XML with a harmless text."""
    item = f'{XML_HEAD}<ablage xmlns="https://musterhausen.example/ablage">{NEUTRAL}</ablage>'
    return docx(_para(NEUTRAL), Part("customXml/item1.xml", item, "rIdAblage1", f"{REL_NS}/customXml"))


def _object(relation: str) -> str:
    """The place in the text at which Word shows an embedded object."""
    return (
        '<w:p><w:r><w:object><v:shape id="_x0000_i1025" style="width:120pt;height:40pt"/>'
        '<o:OLEObject Type="Embed" ProgID="Package" ShapeID="_x0000_i1025" DrawAspect="Icon" '
        f'ObjectID="_1700000001" r:id="{relation}"/></w:object></w:r></w:p>'
    )


NESTED_PART: Final = "word/embeddings/package1.zip"
#: Archives inside of the DOCX: five are beyond what the checker follows (3, plan 05-07), two are
#: within, whether it counts the DOCX itself as a level or not.
DEEP: Final = 5
SHALLOW: Final = 2


def _nested(text: str, levels: int) -> bytes:
    inner = write_zip([("vermerk.txt", text)])
    for level in range(levels - 1, 0, -1):
        inner = write_zip([(f"stufe{level}.zip", inner)])
    return docx(_para(NEUTRAL) + _object("rIdPaket1"), Part(NESTED_PART, inner, "rIdPaket1", f"{REL_NS}/package"))


def nested_place(levels: int) -> str:
    """The way to the innermost part, archive by archive."""
    return "!".join([NESTED_PART, *(f"stufe{level}.zip" for level in range(1, levels)), "vermerk.txt"])


def make_docx_nested_deep() -> bytes:
    """An archive in an archive in an archive: the marker stands behind the allowed depth."""
    return _nested(_line("docx_nested_deep"), DEEP)


def make_docx_nested_shallow() -> bytes:
    """Counterpart: a chain the checker follows to its end; still an attachment."""
    return _nested(NOTE, SHALLOW)


def _hidden(vanish: str) -> bytes:
    """Three paragraphs, hidden in the run, by a character style, by the base of a paragraph style."""
    props = f"<w:rPr>{vanish}</w:rPr>" if vanish else ""
    styles = (
        f'<w:style w:type="character" w:styleId="Marke"><w:name w:val="Marke"/>{props}</w:style>'
        f'<w:style w:type="paragraph" w:styleId="Intern"><w:name w:val="Intern"/>{props}</w:style>'
        '<w:style w:type="paragraph" w:styleId="Notiz"><w:name w:val="Notiz"/><w:basedOn w:val="Intern"/></w:style>'
    )
    body = (
        _para(_line("docx_hidden_run"), vanish)
        + _para(_line("docx_hidden_character"), '<w:rStyle w:val="Marke"/>')
        + _para(_line("docx_hidden_paragraph"), style="Notiz")
    )
    part = Part("word/styles.xml", _wpart("styles", styles), "rIdStyles", f"{REL_NS}/styles", f"{WML}.styles+xml")
    return docx(_para(NEUTRAL) + body, part)


def make_docx_hidden_text() -> bytes:
    """Nobody sees the three sentences on the page, the archive holds them in plain letters."""
    return _hidden("<w:vanish/>")


def make_docx_hidden_text_shown() -> bytes:
    """Counterpart: the same sentences and styles, and nothing hides them."""
    return _hidden("")


def make_docx_embedded_object() -> bytes:
    """An OLE object whose content names nobody: the object itself is the finding (D-05-14)."""
    part = Part("word/embeddings/oleObject1.bin", packaged_note(), "rIdOle1", f"{REL_NS}/oleObject")
    return docx(_para(NEUTRAL) + _object("rIdOle1"), part)


def make_docx_altchunk() -> bytes:
    """A foreign document that Word takes in when it opens the file."""
    page = f'<!DOCTYPE html>\n<html lang="de"><head><meta charset="utf-8"></head><body><p>{NOTE}</p></body></html>\n'
    return docx(
        _para(NEUTRAL) + '<w:altChunk r:id="rIdChunk1"/>',
        Part("word/afchunk1.html", page, "rIdChunk1", f"{REL_NS}/aFChunk"),
    )


# -- ODT -----------------------------------------------------------------------------------------

ODT_HEAD: Final = '<?xml version="1.0" encoding="UTF-8"?>\n'
ODT_MIME: Final = "application/vnd.oasis.opendocument.text"
ODF: Final = "urn:oasis:names:tc:opendocument:xmlns"
ODT_NAMESPACES: Final = (
    f'xmlns:office="{ODF}:office:1.0" xmlns:text="{ODF}:text:1.0" xmlns:style="{ODF}:style:1.0" '
    f'xmlns:fo="{ODF}:xsl-fo-compatible:1.0" xmlns:draw="{ODF}:drawing:1.0" xmlns:svg="{ODF}:svg-compatible:1.0" '
    'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:ooow="http://openoffice.org/2004/writer" office:version="1.3"'
)


def _tp(text: str) -> str:
    return f"<text:p>{xml_text(text)}</text:p>"


def _content(body: str, automatic: str = "") -> str:
    return (
        f"{ODT_HEAD}<office:document-content {ODT_NAMESPACES}>"
        f"<office:automatic-styles>{automatic}</office:automatic-styles>"
        f"<office:body><office:text>{body}</office:text></office:body></office:document-content>"
    )


ODT_STYLES: Final = (
    f"{ODT_HEAD}<office:document-styles {ODT_NAMESPACES}><office:styles/>"
    '<office:automatic-styles><style:page-layout style:name="pm1"/></office:automatic-styles>'
    '<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="pm1"/>'
    "</office:master-styles></office:document-styles>"
)


class Entry(NamedTuple):
    """One more line of the manifest; a folder has no data of its own."""

    name: str
    media_type: str
    data: Data | None


def odt(body: str, *entries: Entry, automatic: str = "") -> bytes:
    """An ODT: mimetype first and stored, the letter head, the body, and what else the manifest lists."""
    parts = [
        Entry("/", ODT_MIME, None),
        Entry("content.xml", "text/xml", _content(_tp(LETTER_HEAD) + body, automatic)),
        Entry("styles.xml", "text/xml", ODT_STYLES),
        *entries,
    ]
    manifest = (
        f'{ODT_HEAD}<manifest:manifest xmlns:manifest="{ODF}:manifest:1.0" manifest:version="1.3">'
        + "".join(
            f'<manifest:file-entry manifest:full-path="{part.name}" manifest:media-type="{part.media_type}"/>'
            for part in parts
        )
        + "</manifest:manifest>"
    )
    written = [(part.name, part.data) for part in parts if part.data is not None]
    return write_zip([("mimetype", ODT_MIME), ("META-INF/manifest.xml", manifest), *written])


def make_odt_clean() -> bytes:
    """No marker, no picture, nothing to report."""
    return odt(_tp(NEUTRAL))


#: A condition that always holds. Without the namespace of its prefix LibreOffice does not evaluate it
#: and shows the text (measured 2026-12-30).
ALWAYS: Final = "ooow:1 == 1"


def make_odt_hidden_text() -> bytes:
    """Hidden by a text style, by the field for hidden text and by a section."""
    style = (
        '<style:style style:name="T1" style:family="text"><style:text-properties text:display="none"/></style:style>'
    )
    field = _line("odt_hidden_field")
    body = (
        f'<text:p>Sichtbar <text:span text:style-name="T1">{_line("odt_hidden_span")}</text:span></text:p>'
        f'<text:p>Sichtbar <text:hidden-text text:condition="{ALWAYS}" text:string-value="{field}" '
        f'text:is-hidden="true">{field}</text:hidden-text></text:p>'
        f'<text:section text:name="Bereich1" text:display="none">{_tp(_line("odt_hidden_section"))}</text:section>'
    )
    return odt(_tp(NEUTRAL) + body, automatic=style)


def make_odt_hidden_text_shown() -> bytes:
    """Counterpart: the same sentences in a bold text style, as plain text and in a section."""
    style = (
        '<style:style style:name="T1" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>'
    )
    body = (
        f'<text:p>Sichtbar <text:span text:style-name="T1">{_line("odt_hidden_span")}</text:span></text:p>'
        f"{_tp('Sichtbar ' + _line('odt_hidden_field'))}"
        f'<text:section text:name="Bereich1">{_tp(_line("odt_hidden_section"))}</text:section>'
    )
    return odt(_tp(NEUTRAL) + body, automatic=style)


def make_odt_embedded_object() -> bytes:
    """An object of an ODT is a folder with a document of its own, and a picture that stands for it."""
    body = (
        '<text:p><draw:frame draw:name="Objekt1" text:anchor-type="paragraph" svg:width="8cm" svg:height="2cm">'
        '<draw:object xlink:href="./Object 1" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
        '<draw:image xlink:href="./ObjectReplacements/Object 1" xlink:type="simple" xlink:show="embed" '
        'xlink:actuate="onLoad"/></draw:frame></text:p>'
    )
    return odt(
        _tp(NEUTRAL) + body,
        Entry("Object 1/", ODT_MIME, None),
        Entry("Object 1/content.xml", "text/xml", _content(_tp(NOTE))),
        Entry("Object 1/styles.xml", "text/xml", ODT_STYLES),
        Entry("ObjectReplacements/Object 1", "image/png", png(painted_word("HAUSORDNUNG"))),
    )


# -- what stands where ---------------------------------------------------------------------------


class Place(NamedTuple):
    """Where a marker stands: the part, the word 05-05 has for such a place, and its spelling."""

    slot: str
    part: str
    place: str
    form: str


class Case(NamedTuple):
    """One file: its name (docx_ or odt_ in front is its ending), its case and its markers."""

    name: str
    case: str
    build: Callable[[], bytes]
    places: tuple[Place, ...] = ()


class Made(NamedTuple):
    """One marker of one written file; a file without a marker has one row without a slot."""

    name: str
    case: str
    slot: str | None
    marker: str | None
    part: str | None
    place: str | None
    form: str | None


MAIN: Final = "word/document.xml"


def _all_in(part: str, place: str, form: str, *slots: str) -> tuple[Place, ...]:
    return tuple(Place(slot, part, place, form) for slot in slots)


DOCX_HIDDEN: Final = ("docx_hidden_run", "docx_hidden_character", "docx_hidden_paragraph")
ODT_HIDDEN: Final = ("odt_hidden_span", "odt_hidden_field", "odt_hidden_section")

OFFICE_CASES: Final[tuple[Case, ...]] = (
    Case("docx_clean", "docx_clean", make_docx_clean),
    Case("odt_clean", "odt_clean", make_odt_clean),
    Case(
        "docx_xmlentity",
        "docx_xmlentity",
        make_docx_xmlentity,
        (
            Place("docx_xmlentity_hex", MAIN, "page_text", "hexadecimal_references"),
            Place("docx_xmlentity_decimal", MAIN, "page_text", "decimal_references"),
        ),
    ),
    Case("docx_xmlentity_plain", "docx_xmlentity", make_docx_xmlentity_plain),
    Case(
        "docx_orphan_part",
        "docx_orphan_part",
        make_docx_orphan_part,
        (Place("docx_orphan_part", FOOTER, "office_part", "literal"),),
    ),
    Case("docx_orphan_part_linked", "docx_orphan_part", make_docx_orphan_part_linked),
    Case(
        "docx_unknown_part",
        "docx_unknown_part",
        make_docx_unknown_part,
        (Place("docx_unknown_part", UNKNOWN_PART, "office_part", "changed_bytes"),),
    ),
    Case("docx_unknown_part_known", "docx_unknown_part", make_docx_unknown_part_known),
    Case(
        "docx_nested_deep",
        "docx_nested_deep",
        make_docx_nested_deep,
        (Place("docx_nested_deep", nested_place(DEEP), "attachment", "literal"),),
    ),
    Case("docx_nested_shallow", "docx_nested_deep", make_docx_nested_shallow),
    Case(
        "docx_hidden_text",
        "docx_hidden_text",
        make_docx_hidden_text,
        _all_in(MAIN, "office_part", "literal", *DOCX_HIDDEN),
    ),
    Case(
        "docx_hidden_text_shown",
        "docx_hidden_text",
        make_docx_hidden_text_shown,
        _all_in(MAIN, "page_text", "literal", *DOCX_HIDDEN),
    ),
    Case(
        "odt_hidden_text",
        "odt_hidden_text",
        make_odt_hidden_text,
        _all_in("content.xml", "office_part", "literal", *ODT_HIDDEN),
    ),
    Case(
        "odt_hidden_text_shown",
        "odt_hidden_text",
        make_odt_hidden_text_shown,
        _all_in("content.xml", "page_text", "literal", *ODT_HIDDEN),
    ),
    Case("docx_embedded_object", "docx_embedded_object", make_docx_embedded_object),
    Case("docx_altchunk", "docx_altchunk", make_docx_altchunk),
    Case("odt_embedded_object", "odt_embedded_object", make_odt_embedded_object),
)


def file_name(name: str) -> str:
    return f"{name}.{name.split('_')[0]}"


def write_office_cases(outdir: Path) -> list[Made]:
    """Write every Office case and say what stands where: one row per marker."""
    outdir.mkdir(parents=True, exist_ok=True)
    rows: list[Made] = []
    for one in OFFICE_CASES:
        (outdir / file_name(one.name)).write_bytes(one.build())
        rows.extend(
            Made(one.name, one.case, at.slot, MARKERS[at.slot], at.part, at.place, at.form) for at in one.places
        )
        if not one.places:
            rows.append(Made(one.name, one.case, None, None, None, None, None))
    return rows
