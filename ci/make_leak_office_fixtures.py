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

Pictures whose word the usual look does not show; the _plain files have harmless words there
  docx_image_exif         a marker in the metadata, one as letters and one as UTF-16
  docx_tiny_images        words in pictures 14, 18, 20, 22 and 23 pixels high, and one point of
                          one colour; docx_tiny_images_plain lacks the 14 pixels below the limit
  docx_svg                an SVG with a picture as base64 and one with the word as a path;
                          docx_svg_png has pixels instead
  docx_image_alpha        a word in the colours under full transparency, and one that stands in
                          the transparency alone, white on white
  docx_image_preview      a JPEG whose metadata carry a preview of another picture, and one with
                          a second JPEG behind its end
  docx_image_frames       a GIF and a TIFF with the word in the second frame
  docx_inline_image       a picture as base64 in customXml, no file of the archive;
                          docx_inline_image_plain keeps a text there
  docx_photo              soft patches without a word, the healthy case of a picture

Values that are put together when the document is shown and stand whole in no part
  docx_list_label         the label of a list from its pattern and three start numbers
  odt_list_label          the same from prefix, start number and suffix
  odt_date_field          a date field from its value and its date style

cases.json beside the files says what stands where, with fingerprints instead of markers.
Every person, place and address is invented. The canary never stands in a file name.
"""

import base64
import functools
import hashlib
import io
import itertools
import json
import struct
import sys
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
    "docx_exif_ascii": "PIIKANARIE7Q4XZ9BURHEBER",
    "docx_exif_utf16": "PIIKANARIE7Q4XZ9BBREITSCHRIFT",
    "docx_tiny_14": "PIIKANARIE7Q4XZ9BKVIERZEHN",
    "docx_tiny_18": "PIIKANARIE7Q4XZ9BKACHTZEHN",
    "docx_tiny_20": "PIIKANARIE7Q4XZ9BKZWANZIG",
    "docx_tiny_22": "PIIKANARIE7Q4XZ9BKZWEIZWO",
    "docx_tiny_23": "PIIKANARIE7Q4XZ9BKDREIZWO",
    "docx_svg_raster": "PIIKANARIE7Q4XZ9BVRASTER",
    "docx_svg_path": "PIIKANARIE7Q4XZ9BVUMRISS",
    "docx_alpha_colour": "PIIKANARIE7Q4XZ9BDFARBEN",
    "docx_alpha_mask": "PIIKANARIE7Q4XZ9BDMASKE",
    "docx_preview_exif": "PIIKANARIE7Q4XZ9BWVORSCHAU",
    "docx_preview_appended": "PIIKANARIE7Q4XZ9BWDAHINTER",
    "docx_frame_gif": "PIIKANARIE7Q4XZ9BWZWEITES",
    "docx_frame_tiff": "PIIKANARIE7Q4XZ9BWFOLGEBLATT",
    "docx_inline_image": "PIIKANARIE7Q4XZ9BWDATENFELD",
    "docx_list_label": "PIIKANARIE7Q4XZ9BRNUMMER",
    "odt_list_label": "PIIKANARIE7Q4XZ9BRLISTE",
    "odt_date_field": "PIIKANARIE7Q4XZ9BRDATUM",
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


def painted_word(text: str, size: int = FONT_PX, height: int | None = None) -> Image.Image:
    """Black letters on white, grey, with a white margin of one line or in a picture of this height."""
    font = _font(size)
    left, top, right, bottom = (int(value) for value in font.getbbox(text))
    room = 2 * size if height is None else height - (bottom - top)
    image = Image.new("L", (right - left + 2 * size, bottom - top + room), 255)
    ImageDraw.Draw(image).text((size - left, room // 2 - top), text, fill=0, font=font)
    return image


def png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def jpeg(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=90)
    return out.getvalue()


def two_frames(first: str, second: str, kind: str) -> bytes:
    """A GIF or a TIFF with two frames of the same size, each with a word."""
    words = [painted_word(first), painted_word(second)]
    size = (max(word.width for word in words), max(word.height for word in words))
    frames = [Image.new("L", size, 255) for _ in words]
    for frame, word in zip(frames, words, strict=True):
        frame.paste(word)
    out = io.BytesIO()
    if kind == "gif":
        # Back to the background after each frame: the second one is whole, not a change of the first.
        frames[0].save(out, format="GIF", save_all=True, append_images=frames[1:], duration=1000, disposal=2)
    else:
        frames[0].save(out, format="TIFF", save_all=True, append_images=frames[1:])
    return out.getvalue()


# Entries of the metadata of a picture (EXIF 2.32): tag, type and value.
EXIF_ASCII: Final = 2
EXIF_BYTE: Final = 1
EXIF_LONG: Final = 4
TAG_ARTIST: Final = 0x013B
TAG_COMPRESSION: Final = 0x0103
TAG_PREVIEW_START: Final = 0x0201
TAG_PREVIEW_LENGTH: Final = 0x0202
#: The author as the file explorer of Windows writes it: UTF-16 in bytes.
TAG_XP_AUTHOR: Final = 0x9C9D
type Tag = tuple[int, int, bytes]


def _directory(tags: Sequence[Tag], start: int, following: int) -> bytes:
    """One directory of tags at an offset; a value beyond four bytes stands behind it."""
    sizes = {EXIF_ASCII: 1, EXIF_BYTE: 1, EXIF_LONG: 4}
    behind = start + 2 + 12 * len(tags) + 4
    rows, values = b"", b""
    for tag, kind, value in tags:
        rows += struct.pack("<HHI", tag, kind, len(value) // sizes[kind])
        if len(value) <= 4:
            rows += value.ljust(4, b"\0")
        else:
            rows += struct.pack("<I", behind + len(values))
            values += value + bytes(len(value) % 2)
    return struct.pack("<H", len(tags)) + rows + struct.pack("<I", following) + values


def with_metadata(picture: bytes, tags: Sequence[Tag], preview: bytes | None = None) -> bytes:
    """A JPEG with an APP1 segment behind its start: some tags and, in a second directory, a preview."""
    start = 8
    first = _directory(tags, start, 0)
    second = b""
    if preview is not None:
        at = start + len(first)
        first = _directory(tags, start, at)
        place = at + 2 + 12 * 3 + 4
        numbers = (
            (TAG_COMPRESSION, EXIF_LONG, struct.pack("<I", 6)),
            (TAG_PREVIEW_START, EXIF_LONG, struct.pack("<I", place)),
            (TAG_PREVIEW_LENGTH, EXIF_LONG, struct.pack("<I", len(preview))),
        )
        second = _directory(numbers, at, 0) + preview
    segment = b"Exif\0\0" + b"II*\0" + struct.pack("<I", start) + first + second
    return picture[:2] + b"\xff\xe1" + struct.pack(">H", len(segment) + 2) + segment + picture[2:]


SVG_HEAD: Final = '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '


def svg_with_picture(image: Image.Image) -> str:
    """An SVG that holds a PNG as base64 and nothing else."""
    size = f'width="{image.width}" height="{image.height}"'
    data = base64.b64encode(png(image)).decode("ascii")
    return (
        f'{SVG_HEAD}xmlns:xlink="http://www.w3.org/1999/xlink" {size}>'
        f'<image {size} xlink:href="data:image/png;base64,{data}"/></svg>\n'
    )


def svg_with_path(image: Image.Image) -> str:
    """An SVG that fills the dark runs of every row as one path: the shape of a word, no letter."""
    pieces = []
    for row in range(image.height):
        column = 0
        for dark, run in itertools.groupby(
            image.crop((0, row, image.width, row + 1)).tobytes(), key=lambda value: value < 128
        ):
            length = len(list(run))
            if dark:
                pieces.append(f"M{column} {row}h{length}v1h-{length}z")
            column += length
    return f'{SVG_HEAD}width="{image.width}" height="{image.height}"><path d="{"".join(pieces)}" fill="#000"/></svg>\n'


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
    'xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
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
    "png": "image/png",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "tiff": "image/tiff",
    "svg": "image/svg+xml",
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


# -- DOCX with pictures ----------------------------------------------------------------------------

#: The usual width of a line of text; a picture is never placed wider. English Metric Units.
LINE_WIDTH: Final = 5_760_000
PIXEL: Final = 9525
R_IMAGE: Final = f"{REL_NS}/image"


class Picture(NamedTuple):
    """A picture file, its ending, its size in pixels; stand_in is the PNG beside an SVG."""

    data: Data
    ending: str
    size: tuple[int, int]
    stand_in: bytes | None = None


def _shown_png(image: Image.Image) -> Picture:
    return Picture(png(image), "png", image.size)


def _frame(picture: Picture, relation: str, vector: str, number: int) -> str:
    """The drawing that places a picture in the text."""
    scale = min(PIXEL, LINE_WIDTH // picture.size[0])
    extent = f'cx="{picture.size[0] * scale}" cy="{picture.size[1] * scale}"'
    extension = (
        '<a:extLst><a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
        f'<asvg:svgBlip r:embed="{vector}"/></a:ext></a:extLst>'
        if vector
        else ""
    )
    return (
        f'<w:r><w:drawing><wp:inline><wp:extent {extent}/><wp:docPr id="{number}" name="Bild {number}"/>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{number}" name="Bild {number}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{relation}">{extension}</a:blip><a:stretch><a:fillRect/></a:stretch>'
        f'</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext {extent}/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
    )


def _placed(pictures: Sequence[Picture]) -> tuple[list[str], list[Part]]:
    """The drawings and the parts of some pictures: word/media/image1 and so on, in this order."""
    frames, parts = [], []
    for number, picture in enumerate(pictures, start=1):
        name, relation, vector = f"word/media/image{number}", f"rIdBild{number}", ""
        if picture.stand_in is not None:
            vector = f"rIdVektor{number}"
            parts.append(Part(f"{name}.png", picture.stand_in, relation, R_IMAGE))
            parts.append(Part(f"{name}.{picture.ending}", picture.data, vector, R_IMAGE))
        else:
            parts.append(Part(f"{name}.{picture.ending}", picture.data, relation, R_IMAGE))
        frames.append(_frame(picture, relation, vector, number))
    return frames, parts


def docx_with(*pictures: Picture) -> bytes:
    """A DOCX that shows these pictures below one another."""
    frames, parts = _placed(pictures)
    return docx(_para(NEUTRAL) + "".join(f"<w:p>{frame}</w:p>" for frame in frames), *parts)


def media(number: int, ending: str) -> str:
    return f"word/media/image{number}.{ending}"


def _exif(letters: str, wide: str) -> bytes:
    image = painted_word(PLAIN_WORDS[0])
    tags = (
        (TAG_ARTIST, EXIF_ASCII, letters.encode("ascii") + b"\0"),
        (TAG_XP_AUTHOR, EXIF_BYTE, wide.encode("utf-16-le") + b"\0\0"),
    )
    return docx_with(Picture(with_metadata(jpeg(image), tags), "jpeg", image.size))


def make_docx_image_exif() -> bytes:
    """Who took the picture stands in its metadata, once in letters and once as Windows writes it."""
    return _exif(MARKERS["docx_exif_ascii"], MARKERS["docx_exif_utf16"])


def make_docx_image_exif_plain() -> bytes:
    """Counterpart: the same picture and the same two entries with harmless words."""
    return _exif(PLAIN_WORDS[1], PLAIN_WORDS[2])


#: Slot -> height of the picture and size of its letters, chosen so that Tesseract reads each of the
#: words in the picture enlarged three and four times (measured 2026-12-30 with Tesseract 5.4.0). It
#: reads the 14 pixels as well: the limit of plan 05-23 says what is relied on, not what can happen.
TINY: Final[dict[str, tuple[int, int]]] = {
    "docx_tiny_14": (14, 12),
    "docx_tiny_18": (18, 18),
    "docx_tiny_20": (20, 19),
    "docx_tiny_22": (22, 21),
    "docx_tiny_23": (23, 23),
}


def _tiny(words: Sequence[tuple[str, tuple[int, int]]]) -> bytes:
    """Small pictures with a word each, and last one point of one colour, as a counter of readers has."""
    pictures = [_shown_png(painted_word(word, size, height)) for word, (height, size) in words]
    return docx_with(*pictures, _shown_png(Image.new("L", (1, 1), 0)))


def make_docx_tiny_images() -> bytes:
    """Words in pictures of 14 to 23 pixels."""
    return _tiny([(MARKERS[slot], sizes) for slot, sizes in TINY.items()])


def make_docx_tiny_images_plain() -> bytes:
    """Counterpart: harmless words, and no picture with a word below the height that counts as readable."""
    return _tiny(
        list(zip(PLAIN_WORDS, [sizes for slot, sizes in TINY.items() if slot != "docx_tiny_14"], strict=False))
    )


def make_docx_svg() -> bytes:
    """Two vector pictures with a harmless PNG beside each, as Word writes them."""
    raster, path = painted_word(MARKERS["docx_svg_raster"]), painted_word(MARKERS["docx_svg_path"])
    # One stand-in shows a word, the other one is plain paper.
    first, second = png(painted_word(PLAIN_WORDS[3])), png(Image.new("L", path.size, 255))
    return docx_with(
        Picture(svg_with_picture(raster), "svg", raster.size, first),
        Picture(svg_with_path(path), "svg", path.size, second),
    )


def make_docx_svg_png() -> bytes:
    """Counterpart: two pictures of pixels with harmless words, no vector picture."""
    return docx_with(_shown_png(painted_word(PLAIN_WORDS[3])), _shown_png(painted_word(PLAIN_WORDS[4])))


def _rgba(colour: Image.Image, alpha: Image.Image) -> Picture:
    return _shown_png(Image.merge("RGBA", (colour, colour, colour, alpha)))


def make_docx_image_alpha() -> bytes:
    """Black on white under full transparency, and white on white with the word in the transparency."""
    colour, mask = painted_word(MARKERS["docx_alpha_colour"]), painted_word(MARKERS["docx_alpha_mask"])
    clear, white = Image.new("L", colour.size, 0), Image.new("L", mask.size, 255)
    return docx_with(_rgba(colour, clear), _rgba(white, mask.point(lambda value: 255 - value)))


def make_docx_image_alpha_plain() -> bytes:
    """Counterpart: one colour under full transparency, and an opaque picture with a harmless word."""
    word = painted_word(PLAIN_WORDS[0])
    white, clear = Image.new("L", word.size, 255), Image.new("L", word.size, 0)
    return docx_with(_rgba(white, clear), _rgba(word, white))


def _previews(within: str, behind: str) -> bytes:
    """Two JPEG pictures of harmless words: one with a preview, one with a second JPEG behind it."""
    first, second = painted_word(PLAIN_WORDS[1]), painted_word(PLAIN_WORDS[2])
    return docx_with(
        Picture(with_metadata(jpeg(first), (), jpeg(painted_word(within))), "jpeg", first.size),
        Picture(jpeg(second) + jpeg(painted_word(behind)), "jpeg", second.size),
    )


def make_docx_image_preview() -> bytes:
    """The picture was changed, what it carries along was not."""
    return _previews(MARKERS["docx_preview_exif"], MARKERS["docx_preview_appended"])


def make_docx_image_preview_plain() -> bytes:
    """Counterpart: a preview of the picture itself, and a second picture with a harmless word."""
    return _previews(PLAIN_WORDS[1], PLAIN_WORDS[3])


def _frames(gif: str, tiff: str) -> bytes:
    pictures = []
    for first, second, ending in ((PLAIN_WORDS[0], gif, "gif"), (PLAIN_WORDS[1], tiff, "tiff")):
        data = two_frames(first, second, ending)
        with Image.open(io.BytesIO(data)) as image:
            pictures.append(Picture(data, ending, image.size))
    return docx_with(*pictures)


def make_docx_image_frames() -> bytes:
    """The first frame is harmless, the second one is seen by who turns the page."""
    return _frames(MARKERS["docx_frame_gif"], MARKERS["docx_frame_tiff"])


def make_docx_image_frames_plain() -> bytes:
    """Counterpart: two frames each, all of them harmless."""
    return _frames(PLAIN_WORDS[2], PLAIN_WORDS[3])


ITEM: Final = "customXml/item1.xml"
ITEM_ID: Final = "{5A0D7C11-29B4-4E52-9C1B-05290529AAAA}"
ITEM_NS: Final = "https://musterhausen.example/ablage"


def _with_item(content: str, *, bound: bool) -> bytes:
    """A document with one harmless picture and a data part; bound says that the picture comes from there."""
    [frame], parts = _placed([_shown_png(painted_word(PLAIN_WORDS[4]))])
    control = (
        f"<w:sdt><w:sdtPr><w:dataBinding w:prefixMappings=\"xmlns:a='{ITEM_NS}'\" "
        f'w:xpath="/a:ablage[1]/a:bild[1]" w:storeItemID="{ITEM_ID}"/><w:picture/></w:sdtPr>'
        f"<w:sdtContent><w:p>{frame}</w:p></w:sdtContent></w:sdt>"
    )
    custom = "http://schemas.openxmlformats.org/officeDocument/2006/customXml"
    properties = (
        f'{XML_HEAD}<ds:datastoreItem ds:itemID="{ITEM_ID}" xmlns:ds="{custom}">'
        f'<ds:schemaRefs><ds:schemaRef ds:uri="{ITEM_NS}"/></ds:schemaRefs></ds:datastoreItem>'
    )
    return docx(
        _para(NEUTRAL) + (control if bound else f"<w:p>{frame}</w:p>"),
        *parts,
        Part(ITEM, f'{XML_HEAD}<ablage xmlns="{ITEM_NS}">{content}</ablage>', "rIdDaten1", f"{REL_NS}/customXml"),
        Part(
            "customXml/itemProps1.xml",
            properties,
            None,
            content_type="application/vnd.openxmlformats-officedocument.customXmlProperties+xml",
        ),
        Part(
            "customXml/_rels/item1.xml.rels",
            _relations([("rId1", f"{REL_NS}/customXmlProps", "itemProps1.xml")]),
            None,
        ),
    )


def make_docx_inline_image() -> bytes:
    """A picture bound to customXml: the file was exchanged, the data part keeps the old one as base64."""
    old = base64.b64encode(jpeg(painted_word(MARKERS["docx_inline_image"]))).decode("ascii")
    return _with_item(f"<bild>{old}</bild>", bound=True)


def make_docx_inline_image_plain() -> bytes:
    """Counterpart: the same picture as a file, and a data part that holds a text."""
    return _with_item(f"<vermerk>{NEUTRAL}</vermerk>", bound=False)


PHOTO_SIZE: Final = (480, 320)
#: Share of the grain. With 0.2 and with 0.08 Tesseract made words of three and more letters out of it
#: in the enlarged picture (--psm 6 and 11), with 0.03 in no mode and no size (measured 2026-12-30).
GRAIN: Final = 0.03


def photo() -> Image.Image:
    """Soft patches with grain over them, the same every time and without a word."""
    width, height = PHOTO_SIZE
    count = 6 * 4
    bands = []
    for band in ("rot", "grün", "blau"):
        noise = hashlib.shake_256(f"Kleindatei {band}".encode()).digest(count + width * height)
        patches = Image.frombytes("L", (6, 4), noise[:count]).resize(PHOTO_SIZE, Image.Resampling.BICUBIC)
        bands.append(Image.blend(patches, Image.frombytes("L", PHOTO_SIZE, noise[count:]), GRAIN))
    return Image.merge("RGB", bands)


def make_docx_photo() -> bytes:
    """A healthy picture nobody can read a word in (note image_without_words)."""
    return docx_with(Picture(jpeg(photo()), "jpeg", PHOTO_SIZE))


def _numbered(label: str) -> bytes:
    """Three levels that start at 7, 4 and 9; the third one shows all three numbers in its label."""
    levels = "".join(
        f'<w:lvl w:ilvl="{level}"><w:start w:val="{start}"/><w:numFmt w:val="decimal"/>'
        f'<w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/></w:lvl>'
        for level, start, text in ((0, 7, "%1."), (1, 4, "%1.%2."), (2, 9, label))
    )
    numbering = (
        f'<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="multilevel"/>{levels}</w:abstractNum>'
        '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
    )
    body = "".join(
        f'<w:p><w:pPr><w:numPr><w:ilvl w:val="{level}"/><w:numId w:val="1"/></w:numPr></w:pPr>{_run(text)}</w:p>'
        for level, text in enumerate(("Bauamt", "Bauanträge", "Akte im Umlauf"))
    )
    part = Part(
        "word/numbering.xml",
        _wpart("numbering", numbering),
        "rIdNumbering",
        f"{REL_NS}/numbering",
        f"{WML}.numbering+xml",
    )
    return docx(_para(NEUTRAL) + body, part)


#: The canary around its three digits; every computed case puts the digits in at another place.
BEFORE: Final = "PIIKANARIE"
SUFFIX_LABEL: Final = MARKERS["docx_list_label"].removeprefix(CANARY)


def make_docx_list_label() -> bytes:
    """The label of the third level is the marker; the file has the pattern and the numbers apart."""
    return _numbered(f"{BEFORE}%1Q%2XZ%3{SUFFIX_LABEL}")


def make_docx_list_label_plain() -> bytes:
    """Counterpart: a computed label of the usual kind."""
    return _numbered("Abschnitt %1.%2.%3")


# -- ODT -----------------------------------------------------------------------------------------

ODT_HEAD: Final = '<?xml version="1.0" encoding="UTF-8"?>\n'
ODT_MIME: Final = "application/vnd.oasis.opendocument.text"
ODF: Final = "urn:oasis:names:tc:opendocument:xmlns"
ODT_NAMESPACES: Final = (
    f'xmlns:office="{ODF}:office:1.0" xmlns:text="{ODF}:text:1.0" xmlns:style="{ODF}:style:1.0" '
    f'xmlns:fo="{ODF}:xsl-fo-compatible:1.0" xmlns:number="{ODF}:datastyle:1.0" '
    f'xmlns:draw="{ODF}:drawing:1.0" xmlns:svg="{ODF}:svg-compatible:1.0" '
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


def _odt_label(prefix: str, suffix: str) -> bytes:
    """A list of one entry that starts at 7."""
    style = (
        '<text:list-style style:name="L1"><text:list-level-style-number text:level="1" '
        f'style:num-prefix="{prefix}" style:num-suffix="{suffix}" style:num-format="1" text:start-value="7"/>'
        "</text:list-style>"
    )
    entry = f'<text:list text:style-name="L1"><text:list-item>{_tp("Akte im Umlauf")}</text:list-item></text:list>'
    return odt(_tp(NEUTRAL) + entry, automatic=style)


def make_odt_list_label() -> bytes:
    """What stands before and after the number are two attributes, the number is a third."""
    return _odt_label(BEFORE, MARKERS["odt_list_label"].removeprefix(f"{BEFORE}7"))


def make_odt_list_label_plain() -> bytes:
    """Counterpart: a computed label of the usual kind."""
    return _odt_label("Abschnitt ", ".")


def _odt_date(style: str) -> bytes:
    """A fixed date field: 7 April 2026, 9 o'clock, shown the way the date style says."""
    named = f'<number:date-style style:name="N1">{style}</number:date-style>'
    field = (
        '<text:p>Stand: <text:date style:data-style-name="N1" text:date-value="2026-04-07T09:00:00" '
        'text:fixed="true">Datum</text:date></text:p>'
    )
    return odt(_tp(NEUTRAL) + field, automatic=named)


def make_odt_date_field() -> bytes:
    """Day, month and hour are the digits of the marker, its letters are the fixed text of the format."""
    suffix = MARKERS["odt_date_field"].removeprefix(CANARY)
    return _odt_date(
        f"<number:text>{BEFORE}</number:text><number:day/><number:text>Q</number:text><number:month/>"
        f"<number:text>XZ</number:text><number:hours/><number:text>{suffix}</number:text>"
    )


def make_odt_date_field_plain() -> bytes:
    """Counterpart: the same moment in the usual format."""
    return _odt_date(
        "<number:day/><number:text>.</number:text><number:month/><number:text>.</number:text><number:year/>"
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
#: An Office file has no page, so every word in a picture is one nobody shows a place for (05-05).
HIDDEN_IMAGE: Final = "image_hidden"
#: A reader sees the value like any text, but no part has it.
COMPUTED: Final = "page_text"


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
    Case(
        "docx_image_exif",
        "docx_image_exif",
        make_docx_image_exif,
        (
            Place("docx_exif_ascii", media(1, "jpeg"), "office_part", "literal"),
            Place("docx_exif_utf16", media(1, "jpeg"), "office_part", "utf16"),
        ),
    ),
    Case("docx_image_exif_plain", "docx_image_exif", make_docx_image_exif_plain),
    Case(
        "docx_tiny_images",
        "docx_tiny_images",
        make_docx_tiny_images,
        tuple(Place(slot, media(number, "png"), HIDDEN_IMAGE, "whole") for number, slot in enumerate(TINY, start=1)),
    ),
    Case("docx_tiny_images_plain", "docx_tiny_images", make_docx_tiny_images_plain),
    Case(
        "docx_svg",
        "docx_svg",
        make_docx_svg,
        (
            Place("docx_svg_raster", media(1, "svg"), HIDDEN_IMAGE, "vector_raster"),
            Place("docx_svg_path", media(2, "svg"), HIDDEN_IMAGE, "vector_path"),
        ),
    ),
    Case("docx_svg_png", "docx_svg", make_docx_svg_png),
    Case(
        "docx_image_alpha",
        "docx_image_alpha",
        make_docx_image_alpha,
        (
            Place("docx_alpha_colour", media(1, "png"), HIDDEN_IMAGE, "colour"),
            Place("docx_alpha_mask", media(2, "png"), HIDDEN_IMAGE, "mask"),
        ),
    ),
    Case("docx_image_alpha_plain", "docx_image_alpha", make_docx_image_alpha_plain),
    Case(
        "docx_image_preview",
        "docx_image_preview",
        make_docx_image_preview,
        (
            Place("docx_preview_exif", media(1, "jpeg"), HIDDEN_IMAGE, "preview"),
            Place("docx_preview_appended", media(2, "jpeg"), HIDDEN_IMAGE, "appended"),
        ),
    ),
    Case("docx_image_preview_plain", "docx_image_preview", make_docx_image_preview_plain),
    Case(
        "docx_image_frames",
        "docx_image_frames",
        make_docx_image_frames,
        (
            Place("docx_frame_gif", media(1, "gif"), HIDDEN_IMAGE, "frame2"),
            Place("docx_frame_tiff", media(2, "tiff"), HIDDEN_IMAGE, "frame2"),
        ),
    ),
    Case("docx_image_frames_plain", "docx_image_frames", make_docx_image_frames_plain),
    Case(
        "docx_inline_image",
        "docx_inline_image",
        make_docx_inline_image,
        (Place("docx_inline_image", ITEM, HIDDEN_IMAGE, "inline"),),
    ),
    Case("docx_inline_image_plain", "docx_inline_image", make_docx_inline_image_plain),
    Case("docx_photo", "docx_photo", make_docx_photo),
    Case(
        "docx_list_label",
        "docx_list_label",
        make_docx_list_label,
        (Place("docx_list_label", "word/numbering.xml", COMPUTED, "computed"),),
    ),
    Case("docx_list_label_plain", "docx_list_label", make_docx_list_label_plain),
    Case(
        "odt_list_label",
        "odt_list_label",
        make_odt_list_label,
        (Place("odt_list_label", "content.xml", COMPUTED, "computed"),),
    ),
    Case("odt_list_label_plain", "odt_list_label", make_odt_list_label_plain),
    Case(
        "odt_date_field",
        "odt_date_field",
        make_odt_date_field,
        (Place("odt_date_field", "content.xml", COMPUTED, "computed"),),
    ),
    Case("odt_date_field_plain", "odt_date_field", make_odt_date_field_plain),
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


def fingerprint(value: str) -> str:
    """A short name for a marker, the one the tests use; the marker does not follow from it."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def published(rows: Sequence[Made]) -> str:
    """What stands where, for a public job: files, cases, places and fingerprints, never a marker."""
    files: dict[str, dict[str, object]] = {}
    for row in rows:
        entry = files.setdefault(row.name, {"name": row.name, "case": row.case, "places": []})
        places = entry["places"]
        if row.marker is not None and isinstance(places, list):
            places.append(
                {
                    "slot": row.slot,
                    "part": row.part,
                    "place": row.place,
                    "form": row.form,
                    "fingerprint": fingerprint(row.marker),
                }
            )
    return json.dumps({"files": list(files.values())}, indent=2) + "\n"


def write_all(outdir: Path) -> list[Made]:
    """Every file of this builder and cases.json beside them."""
    rows = write_office_cases(outdir)
    (outdir / "cases.json").write_text(published(rows), encoding="utf-8", newline="\n")
    return rows


USAGE: Final = "usage: make_leak_office_fixtures.py <outdir>"


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        print(USAGE, file=sys.stderr)
        return 2
    outdir = Path(argv[0])
    write_all(outdir)
    for one in OFFICE_CASES:
        print(one.name, (outdir / file_name(one.name)).stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
