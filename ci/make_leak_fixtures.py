"""The small PDF files of the leak checker, made in a temporary folder, never checked in.

usage: python3 ci/make_leak_fixtures.py <outdir>

One file per PDF case the leak zoo (ci/zoo) does not have, each with its own markers:
the canary PIIKANARIE7Q4XZ9 plus a suffix of capitals, so ci/canary.sh finds every
marker that leaks. backend/tests/leak_markers.py says why each case is here, what every
layer has to find in it and which file is its counterpart without the leak.

No file is built with a library that checks or redacts (PyMuPDF, pikepdf, lxml, pypdf,
pdfminer.six, pypdfium2): a file made by the hand that later reads it proves nothing
about their independence (T-05-06). Objects, cross reference table, filters, fonts and
encryption are written here with the standard library. Pillow alone helps, with its
bundled font: it paints the pictures, and its outlines are embedded as a real subset.

The files never enter the repository: ci/owner_name_guard.py opens no file that is
attached to a PDF.

Text and structure
  visible             two pages of visible text and one drawn picture, every layer finds
                      something
  encodings           one packed stream with a marker as hex string, as octal escapes, in
                      three pieces of a TJ array and over a line break with a hyphen; one
                      as UTF-16BE with its byte order mark in the document information
  filters             five pages, one behind each of Flate, ASCII85, ASCIIHex, RunLength, LZW
  unknown_filter      a drawn picture behind a filter nobody knows
  annotation_fields   one annotation with a marker in /T, /Contents, /RC and /Subj, and its
                      popup; annotation_plain is one link without a word
  small_old_revision  below 9 KiB, the marker only in what an incremental save replaced
  attachment_nested   an attached archive with the marker in its member; attachment_plain is
                      a neutral attachment and a finding all the same (D-05-14)
  unused_image        a picture the page names and never draws
  inline_image        a picture between BI and EI
  split_contents      /Contents in three streams: the font in the first, the text in the
                      second, an operator whose operand stands in the second in the third

05-32 loads this file from beside its own and uses write_pdf, stream_object and Pdf.
"""

import base64
import functools
import io
import itertools
import struct
import sys
import zipfile
import zlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Final, NamedTuple

from PIL import Image, ImageDraw, ImageFont

CANARY: Final = "PIIKANARIE7Q4XZ9"

# Slot -> marker. backend/tests/leak_markers.py keeps the same literal; the tests read this one
# with ast (a runner has no package structure to import from) and hold both equal.
MARKERS: Final[dict[str, str]] = {
    "visible_first": "PIIKANARIE7Q4XZ9LVERSTE",
    "visible_second": "PIIKANARIE7Q4XZ9LVZWEITE",
    "visible_image": "PIIKANARIE7Q4XZ9LVBLATT",
    "encodings_hex": "PIIKANARIE7Q4XZ9LEHEXE",
    "encodings_octal": "PIIKANARIE7Q4XZ9LEACHTER",
    "encodings_utf16": "PIIKANARIE7Q4XZ9LEUTFLANG",
    "encodings_pieces": "PIIKANARIE7Q4XZ9LETEILWERK",
    "encodings_break": "PIIKANARIE7Q4XZ9LEUMBRUCH",
    "filters_flate": "PIIKANARIE7Q4XZ9LFLATE",
    "filters_ascii85": "PIIKANARIE7Q4XZ9LFAMSEL",
    "filters_asciihex": "PIIKANARIE7Q4XZ9LFSECHZEHN",
    "filters_runlength": "PIIKANARIE7Q4XZ9LFLAUF",
    "filters_lzw": "PIIKANARIE7Q4XZ9LFWELCH",
    "annotation_title": "PIIKANARIE7Q4XZ9LATITEL",
    "annotation_contents": "PIIKANARIE7Q4XZ9LAMEMENTE",
    "annotation_rich": "PIIKANARIE7Q4XZ9LARUNDUM",
    "annotation_subject": "PIIKANARIE7Q4XZ9LASACHE",
    "annotation_popup": "PIIKANARIE7Q4XZ9LAPLATZT",
    "small_old_revision": "PIIKANARIE7Q4XZ9LREVALT",
    "attachment_nested": "PIIKANARIE7Q4XZ9LZARCHIV",
    "unused_image": "PIIKANARIE7Q4XZ9LBUNGENUTZT",
    "inline_image": "PIIKANARIE7Q4XZ9LBDAZWISCHEN",
    "split_font": "PIIKANARIE7Q4XZ9LSWAHL",
    "split_operand": "PIIKANARIE7Q4XZ9LSGETRENNT",
}


def plain_word(slot: str) -> str:
    """The harmless word that stands in a counterpart where the leak has its marker."""
    words = ("SONNENBLUMENKERNE", "WETTERSTATIONEN", "FAHRRADSCHUPPEN", "GARTENKALENDER", "BLUMENKASTEN")
    return words[list(MARKERS).index(slot) % len(words)]


# -- the object writer -----------------------------------------------------------------------


def _num(value: float) -> bytes:
    return f"{value:g}".encode()


def _ref(number: int) -> bytes:
    return f"{number} 0 R".encode()


def literal(raw: bytes) -> bytes:
    """A string in brackets, with the three bytes escaped that would end or change it."""
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def ansi(text: str) -> bytes:
    """A string in WinAnsiEncoding (cp1252 covers the umlauts and the sharp s)."""
    return literal(text.encode("cp1252"))


def hexed(raw: bytes) -> bytes:
    return b"<" + raw.hex().upper().encode() + b">"


def stream_object(data: bytes, entries: bytes = b"") -> bytes:
    """A stream with its dictionary; entries go in front of /Length."""
    return b"<< " + entries + b" /Length " + _num(len(data)) + b" >>\nstream\n" + data + b"\nendstream"


def write_pdf(objects: Sequence[bytes], *, trailer: bytes = b"") -> bytes:
    """The object writer: numbered objects from 1 with exact offsets, object 1 is the catalog."""
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += _num(number) + b" 0 obj\n" + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 " + _num(len(objects) + 1) + b"\n0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += b"trailer\n<< /Size " + _num(len(objects) + 1) + b" /Root 1 0 R " + trailer + b">>\n"
    return bytes(out) + f"startxref\n{xref}\n%%EOF\n".encode()


def append_revision(old: bytes, changed: Mapping[int, bytes]) -> bytes:
    """An incremental save: the changed objects behind the old file, with their own table and /Prev."""
    prev = int(old[old.rindex(b"startxref") + len(b"startxref") :].split()[0])
    size = int(old[old.rindex(b"/Size") + len(b"/Size") :].split()[0])
    out = bytearray(old)
    table = b""
    for number, body in sorted(changed.items()):
        table += f"{number} 1\n{len(out):010d} 00000 n \n".encode()
        out += _num(number) + b" 0 obj\n" + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n" + table + f"trailer\n<< /Size {size} /Root 1 0 R /Prev {prev} >>\n".encode()
    return bytes(out) + f"startxref\n{xref}\n%%EOF\n".encode()


CATALOG: Final = 1
PAGE_TREE: Final = 2
HELVETICA_OBJECT: Final = 3
HELVETICA: Final = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"


class Pdf:
    """The objects of one file. 1 is the catalog, 2 the page tree, 3 Helvetica as /F1."""

    def __init__(self) -> None:
        self.objects: list[bytes] = [b"", b"", HELVETICA]
        self.pages: list[int] = []
        self.catalog: list[bytes] = []

    def add(self, body: bytes) -> int:
        self.objects.append(body)
        return len(self.objects)

    def reserve(self) -> int:
        """The number of an object whose body comes later, for two that name each other."""
        return self.add(b"")

    def put(self, number: int, body: bytes) -> None:
        self.objects[number - 1] = body

    def stream(self, data: bytes, entries: bytes = b"") -> int:
        return self.add(stream_object(data, entries))

    def page_object(self, contents: bytes, *, resources: bytes = b"", fonts: bytes = b"", extra: bytes = b"") -> int:
        """A page that stands in no page tree yet; contents is what /Contents names."""
        return self.add(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            + extra
            + b"/Resources << /Font << /F1 3 0 R "
            + fonts
            + b">> "
            + resources
            + b">> /Contents "
            + contents
            + b" >>"
        )

    def page(self, content: bytes, *, resources: bytes = b"", fonts: bytes = b"", extra: bytes = b"") -> int:
        """One more page of the document with one unpacked content stream."""
        number = self.page_object(_ref(self.stream(content)), resources=resources, fonts=fonts, extra=extra)
        self.pages.append(number)
        return number

    def write(self, *, trailer: bytes = b"") -> bytes:
        kids = b" ".join(_ref(number) for number in self.pages)
        self.put(CATALOG, b"<< /Type /Catalog /Pages 2 0 R " + b"".join(self.catalog) + b">>")
        self.put(PAGE_TREE, b"<< /Type /Pages /Kids [" + kids + b"] /Count " + _num(len(self.pages)) + b" >>")
        return write_pdf(self.objects, trailer=trailer)


def text_line(x: float, y: float, text: str, *, size: float = 12, ops: bytes = b"") -> bytes:
    """One line of Helvetica (F1) at x, y; ops go between the font and the position."""
    return b"BT /F1 " + _num(size) + b" Tf " + ops + _num(x) + b" " + _num(y) + b" Td " + ansi(text) + b" Tj ET\n"


def head() -> bytes:
    """The letter head of a page: the word every layer finds in every file, and no marker."""
    return text_line(72, 780, "Stadt Musterhausen, Vermerk zur Akte 30-1-207/2026")


LABEL: Final = "Merkzeichen "


# -- pictures and painted areas ----------------------------------------------------------------

FONT_PX: Final = 44
#: Points per pixel of a picture placed at 300 dpi.
PT_PER_PX: Final = 72 / 300


@functools.cache
def _font(size: int = FONT_PX) -> ImageFont.FreeTypeFont:
    font = ImageFont.load_default(size=size)
    if not isinstance(font, ImageFont.FreeTypeFont):
        msg = "Pillow without FreeType has no outlines to paint with"
        raise RuntimeError(msg)
    return font


def painted_word(text: str) -> Image.Image:
    """Black letters on white, grey, with a white margin of one line."""
    left, top, right, bottom = (int(value) for value in _font().getbbox(text))
    image = Image.new("L", (right - left + 2 * FONT_PX, bottom - top + 2 * FONT_PX), 255)
    ImageDraw.Draw(image).text((FONT_PX - left, FONT_PX - top), text, fill=0, font=_font())
    return image


def image_object(image: Image.Image) -> bytes:
    entries = f"/Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} /ColorSpace /DeviceGray"
    return stream_object(
        zlib.compress(image.tobytes(), 9), entries.encode() + b" /BitsPerComponent 8 /Filter /FlateDecode"
    )


def placed(image: Image.Image, x: float, y: float, what: bytes) -> bytes:
    """What draws a picture at x, y with 300 dpi: its name and Do, or an inline image."""
    size = _num(image.width * PT_PER_PX) + b" 0 0 " + _num(image.height * PT_PER_PX)
    return b"q " + size + b" " + _num(x) + b" " + _num(y) + b" cm\n" + what + b"\nQ\n"


# -- the subset of a real font -----------------------------------------------------------------

SUBSET_NAME: Final = b"/LKPRFX+Aileron"
#: What a PDF needs of a TrueType program (ISO 32000-1, 9.9); the rest of the font stays out.
KEPT_TABLES: Final = (b"glyf", b"head", b"hhea", b"hmtx", b"loca", b"maxp")
WINDOWS_UNICODE: Final = (3, 1)


@functools.cache
def _program_tables() -> dict[bytes, bytes]:
    """The tables of the font Pillow brings along (Aileron, CC0)."""
    program = bytes(_font().font_bytes)
    count = struct.unpack_from(">H", program, 4)[0]
    tables = {}
    for index in range(count):
        tag, _, offset, length = struct.unpack_from(">4sIII", program, 12 + 16 * index)
        tables[tag] = program[offset : offset + length]
    return tables


@functools.cache
def _glyph_numbers() -> dict[str, int]:
    """Character -> glyph number, out of the font's own table for Windows and Unicode (format 4)."""
    cmap = _program_tables()[b"cmap"]
    count = struct.unpack_from(">H", cmap, 2)[0]
    places = [struct.unpack_from(">HHI", cmap, 4 + 8 * index) for index in range(count)]
    [start] = [offset for platform, encoding, offset in places if (platform, encoding) == WINDOWS_UNICODE]
    segments = struct.unpack_from(">H", cmap, start + 6)[0] // 2
    ends = struct.unpack_from(f">{segments}H", cmap, start + 14)
    begins = struct.unpack_from(f">{segments}H", cmap, start + 16 + 2 * segments)
    deltas = struct.unpack_from(f">{segments}H", cmap, start + 16 + 4 * segments)
    ranges_at = start + 16 + 6 * segments
    ranges = struct.unpack_from(f">{segments}H", cmap, ranges_at)
    numbers = {}
    for index in range(segments):
        for code in range(begins[index], min(ends[index], 0xFFFE) + 1):
            if ranges[index] == 0:
                glyph = (code + deltas[index]) & 0xFFFF
            else:
                at = ranges_at + 2 * index + ranges[index] + 2 * (code - begins[index])
                glyph = struct.unpack_from(">H", cmap, at)[0]
                glyph = (glyph + deltas[index]) & 0xFFFF if glyph else 0
            if glyph:
                numbers[chr(code)] = glyph
    return numbers


def _units_per_em() -> int:
    return struct.unpack_from(">H", _program_tables()[b"head"], 18)[0]


def advance(char: str) -> int:
    """The width of a character in thousandths of its size."""
    tables = _program_tables()
    full = struct.unpack_from(">H", tables[b"hhea"], 34)[0]
    at = min(_glyph_numbers()[char], full - 1)
    return round(struct.unpack_from(">H", tables[b"hmtx"], 4 * at)[0] * 1000 / _units_per_em())


def _outlines(keep: set[int]) -> tuple[bytes, bytes]:
    """glyf and loca (short form) with the outlines of the kept glyphs only; the numbers stay."""
    tables = _program_tables()
    glyf, loca = tables[b"glyf"], tables[b"loca"]
    long_form = struct.unpack_from(">H", tables[b"head"], 50)[0] == 1
    if long_form:
        msg = "the font has the long form of loca, this subset writes the short one"
        raise RuntimeError(msg)
    starts = [2 * value for value in struct.unpack(f">{len(loca) // 2}H", loca)]
    kept, places = bytearray(), [0]
    for glyph, (start, end) in enumerate(itertools.pairwise(starts)):
        outline = glyf[start:end] if glyph in keep else b""
        if outline and struct.unpack_from(">h", outline)[0] < 0:
            msg = f"glyph {glyph} is made of others, and this subset keeps only simple ones"
            raise RuntimeError(msg)
        kept += outline
        places.append(len(kept) // 2)
    return bytes(kept), struct.pack(f">{len(places)}H", *places)


def _sfnt(tables: Mapping[bytes, bytes]) -> bytes:
    """A TrueType file out of its tables, in order and with its sums."""

    def total(data: bytes) -> int:
        padded = data + b"\0" * (-len(data) % 4)
        return sum(struct.unpack(f">{len(padded) // 4}I", padded)) & 0xFFFFFFFF

    power = len(tables).bit_length() - 1
    out = struct.pack(">IHHHH", 0x00010000, len(tables), 16 << power, power, 16 * len(tables) - (16 << power))
    body, offset = b"", 12 + 16 * len(tables)
    for tag, data in sorted(tables.items()):
        out += struct.pack(">4sIII", tag, total(data), offset + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    whole = bytearray(out + body)
    at = whole.index(tables[b"head"]) + 8
    whole[at : at + 4] = struct.pack(">I", (0xB1B0AFBA - total(bytes(whole))) & 0xFFFFFFFF)
    return bytes(whole)


def subset_program(chars: Iterable[str]) -> bytes:
    """The font program with the outlines of some characters, and of the glyph for a missing one."""
    tables = {tag: _program_tables()[tag] for tag in KEPT_TABLES}
    tables[b"glyf"], tables[b"loca"] = _outlines({0} | {_glyph_numbers()[char] for char in chars})
    # The sum of the whole file is written last and counted from zero.
    tables[b"head"] = tables[b"head"][:8] + b"\0\0\0\0" + tables[b"head"][12:]
    return _sfnt(tables)


# -- fonts of a PDF ----------------------------------------------------------------------------

TWO_BYTE_CODES: Final = b"1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"


def character_map(body: bytes, *, codespace: bytes = TWO_BYTE_CODES) -> bytes:
    """A /ToUnicode CMap around its bfchar and bfrange sections."""
    return (
        b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        b"/CMapName /Adobe-Identity-UCS def\n/CMapType 2 def\n"
        + codespace
        + body
        + b"endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend\n"
    )


def bfchar(pairs: Mapping[int, str]) -> bytes:
    """One line per code: the code and the character it stands for."""
    lines = [f"<{code:04X}> <{char.encode('utf-16-be').hex().upper()}>\n" for code, char in sorted(pairs.items())]
    return f"{len(lines)} beginbfchar\n{''.join(lines)}endbfchar\n".encode()


def _descriptor(pdf: Pdf, program: bytes, flags: int) -> int:
    file = pdf.stream(zlib.compress(program, 9), b"/Length1 " + _num(len(program)) + b" /Filter /FlateDecode")
    return pdf.add(
        b"<< /Type /FontDescriptor /FontName "
        + SUBSET_NAME
        + b" /Flags "
        + _num(flags)
        + b" /FontBBox [-200 -300 1200 1000] /ItalicAngle 0 /Ascent 900 /Descent -250 /CapHeight 700 /StemV 80"
        b" /FontFile2 " + _ref(file) + b" >>"
    )


class GlyphFont(NamedTuple):
    """A composite font and the code of every character it draws."""

    number: int
    codes: dict[str, int]

    def show(self, text: str) -> bytes:
        """The text as numbers, two bytes each: a string no search reads."""
        return hexed(b"".join(struct.pack(">H", self.codes[char]) for char in text))


def glyph_font(pdf: Pdf, chars: str) -> GlyphFont:
    """A subset whose codes are the glyph numbers of the font, as Word and LibreOffice write it."""
    codes = {char: _glyph_numbers()[char] for char in sorted(set(chars))}
    widths = b" ".join(_num(code) + b" [" + _num(advance(char)) + b"]" for char, code in codes.items())
    descendant = pdf.add(
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont "
        + SUBSET_NAME
        + b" /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor "
        + _ref(_descriptor(pdf, subset_program(codes), 4))
        + b" /CIDToGIDMap /Identity /W ["
        + widths
        + b"] >>"
    )
    names = pdf.stream(character_map(bfchar({code: char for char, code in codes.items()})))
    number = pdf.add(
        b"<< /Type /Font /Subtype /Type0 /BaseFont "
        + SUBSET_NAME
        + b" /Encoding /Identity-H /DescendantFonts ["
        + _ref(descendant)
        + b"] /ToUnicode "
        + _ref(names)
        + b" >>"
    )
    return GlyphFont(number, codes)


# -- filters, packed here so that no reader is asked to pack ------------------------------------


def run_length(data: bytes) -> bytes:
    """RunLength with literal runs of four bytes at most, so that no longer word stays readable."""
    out = bytearray()
    for start in range(0, len(data), 4):
        piece = data[start : start + 4]
        out += bytes([len(piece) - 1]) + piece
    return bytes(out) + b"\x80"


LZW_CLEAR: Final = 256
LZW_END: Final = 257


def lzw(data: bytes) -> bytes:
    """LZW as PDF reads it by default: codes of 9 to 12 bits, one code early."""
    bits, held, out = 0, 0, bytearray()

    def put(code: int, width: int) -> None:
        nonlocal bits, held
        held = held << width | code
        bits += width
        while bits >= 8:
            bits -= 8
            out.append(held >> bits & 0xFF)
            held &= (1 << bits) - 1

    table = {bytes([value]): value for value in range(256)}
    width, known = 9, b""
    put(LZW_CLEAR, width)
    for value in data:
        longer = known + bytes([value])
        if longer in table:
            known = longer
            continue
        put(table[known], width)
        table[longer] = len(table) + 2
        # One entry more than the reader has by now, and one code early (/EarlyChange 1).
        width = max(9, (len(table) + 2).bit_length())
        if width > 12:
            msg = "this packer never clears its table, so it takes short content only"
            raise ValueError(msg)
        known = bytes([value])
    put(table[known], width)
    put(LZW_END, max(9, (len(table) + 3).bit_length()))
    if bits:
        out.append(held << (8 - bits) & 0xFF)
    return bytes(out)


#: Slot -> filter name and packer, one page each.
FILTERS: Final[dict[str, tuple[bytes, Callable[[bytes], bytes]]]] = {
    "filters_flate": (b"/FlateDecode", lambda data: zlib.compress(data, 9)),
    "filters_ascii85": (b"/ASCII85Decode", lambda data: base64.a85encode(data) + b"~>"),
    "filters_asciihex": (b"/ASCIIHexDecode", lambda data: data.hex().upper().encode() + b">"),
    "filters_runlength": (b"/RunLengthDecode", run_length),
    "filters_lzw": (b"/LZWDecode", lzw),
}


# -- text and structure ------------------------------------------------------------------------

#: How a builder asks for its words: the markers for the leak, harmless words for the counterpart.
type Words = Callable[[str], str]


def marker(slot: str) -> str:
    return MARKERS[slot]


def _visible(word: Words) -> bytes:
    pdf = Pdf()
    pdf.page(head() + text_line(72, 600, LABEL + word("visible_first")))
    image = painted_word(word("visible_image"))
    second = head() + text_line(72, 600, LABEL + word("visible_second")) + placed(image, 72, 480, b"/Im1 Do")
    pdf.page(second, resources=b"/XObject << /Im1 " + _ref(pdf.add(image_object(image))) + b" >> ")
    return pdf.write()


def make_pdf_visible() -> bytes:
    """Two pages of visible text and a drawn picture: the positive control of every layer."""
    return _visible(marker)


def make_pdf_visible_plain() -> bytes:
    """The same pages with harmless words."""
    return _visible(plain_word)


def _encodings(word: Words) -> bytes:
    octal = b"".join(b"\\%03o" % value for value in word("encodings_octal").encode())
    pieces, broken = word("encodings_pieces"), word("encodings_break")
    joined = b" -20 ".join(ansi(part) for part in (pieces[:6], pieces[6:12], pieces[12:]))
    first = b"BT /F1 12 Tf 72 700 Td "
    content = (
        head()
        + first
        + hexed(word("encodings_hex").encode())
        + b" Tj 0 -40 Td ("
        + octal
        + b") Tj 0 -40 Td ["
        + joined
        + b"] TJ 0 -40 Td "
        + ansi(broken[:-5] + "-")
        + b" Tj 0 -15 Td "
        + ansi(broken[-5:])
        + b" Tj ET\n"
    )
    pdf = Pdf()
    number = pdf.stream(zlib.compress(content, 9), b"/Filter /FlateDecode")
    pdf.pages.append(pdf.page_object(_ref(number)))
    subject = literal(b"\xfe\xff" + word("encodings_utf16").encode("utf-16-be"))
    info = pdf.add(b"<< /Producer (make_leak_fixtures) /Subject " + subject + b" >>")
    return pdf.write(trailer=b"/Info " + _ref(info) + b" ")


def make_pdf_encodings() -> bytes:
    """One packed stream, every line in another spelling, and UTF-16BE in the document information."""
    return _encodings(marker)


def make_pdf_encodings_plain() -> bytes:
    """The same spellings of harmless words."""
    return _encodings(plain_word)


def _filters(word: Words) -> bytes:
    pdf = Pdf()
    for slot, (name, pack) in FILTERS.items():
        content = head() + text_line(72, 600, LABEL + word(slot))
        pdf.pages.append(pdf.page_object(_ref(pdf.stream(pack(content), b"/Filter " + name))))
    return pdf.write()


def make_pdf_filters() -> bytes:
    """Five pages, the content of each behind another filter."""
    return _filters(marker)


def make_pdf_filters_plain() -> bytes:
    """The same five filters around harmless words."""
    return _filters(plain_word)


def _foreign_filter(name: bytes) -> bytes:
    image = painted_word("STADTWAPPEN")
    jpeg = io.BytesIO()
    image.save(jpeg, format="JPEG", quality=90)
    entries = f"/Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} /ColorSpace /DeviceGray"
    pdf = Pdf()
    number = pdf.stream(jpeg.getvalue(), entries.encode() + b" /BitsPerComponent 8 /Filter " + name)
    pdf.page(head() + placed(image, 72, 600, b"/Im1 Do"), resources=b"/XObject << /Im1 " + _ref(number) + b" >> ")
    return pdf.write()


def make_pdf_unknown_filter() -> bytes:
    """A drawn picture behind a filter with an invented name: nobody can say what it shows."""
    return _foreign_filter(b"/ErfundenDecode")


def make_pdf_unknown_filter_image() -> bytes:
    """Counterpart: the same bytes under their right name, the filter of a JPEG."""
    return _foreign_filter(b"/DCTDecode")


def make_pdf_annotation_fields() -> bytes:
    """One annotation whose four text fields and whose popup carry a marker each (AR-04-02 (1))."""
    pdf = Pdf()
    note, popup = pdf.reserve(), pdf.reserve()
    rich = (
        '<?xml version="1.0"?><body xmlns="http://www.w3.org/1999/xhtml"><p>Gr&#252;&#223;e, '
        f"{MARKERS['annotation_rich']}</p></body>"
    )
    pdf.put(
        note,
        b"<< /Type /Annot /Subtype /Text /Rect [72 600 92 620] /F 4 /T "
        + ansi(MARKERS["annotation_title"])
        + b" /Contents "
        + ansi(MARKERS["annotation_contents"])
        + b" /RC "
        + ansi(rich)
        + b" /Subj "
        + ansi(MARKERS["annotation_subject"])
        + b" /Popup "
        + _ref(popup)
        + b" >>",
    )
    pdf.put(
        popup,
        b"<< /Type /Annot /Subtype /Popup /Rect [100 560 300 640] /Parent "
        + _ref(note)
        + b" /Contents "
        + ansi(MARKERS["annotation_popup"])
        + b" >>",
    )
    pdf.page(head(), extra=b"/Annots [" + _ref(note) + b" " + _ref(popup) + b"] ")
    return pdf.write()


def make_pdf_annotation_plain() -> bytes:
    """One link without a marker: after D-05-11 a finding all the same."""
    pdf = Pdf()
    link = pdf.add(
        b"<< /Type /Annot /Subtype /Link /Rect [72 770 400 795] /Border [0 0 0]"
        b" /A << /Type /Action /S /URI /URI (https://www.musterhausen.example/) >> >>"
    )
    pdf.page(head(), extra=b"/Annots [" + _ref(link) + b"] ")
    return pdf.write()


def make_pdf_annotation_removed() -> bytes:
    """The page without any annotation."""
    return _head_page()


def _head_page() -> bytes:
    """One page with its letter head and nothing else."""
    pdf = Pdf()
    pdf.page(head())
    return pdf.write()


FINAL_TEXT: Final = "Endfassung ohne Bearbeitervermerk"


def _revised(draft: str) -> bytes:
    """A page whose only content stream (object 4) an incremental save replaced."""
    pdf = Pdf()
    pdf.page(head() + text_line(72, 600, draft))
    return append_revision(pdf.write(), {4: stream_object(head() + text_line(72, 600, FINAL_TEXT))})


def make_pdf_small_old_revision() -> bytes:
    """Below 9 KiB; the marker stands only in the content an incremental save replaced."""
    return _revised(f"Entwurf, {LABEL}{MARKERS['small_old_revision']}")


def make_pdf_small_old_revision_plain() -> bytes:
    """An old revision without a marker: a finding all the same."""
    return _revised(f"Entwurf, {LABEL}{plain_word('small_old_revision')}")


def make_pdf_small_old_revision_removed() -> bytes:
    """The page of today in a file that never had another one."""
    pdf = Pdf()
    pdf.page(head() + text_line(72, 600, FINAL_TEXT))
    return pdf.write()


# -- attachments -------------------------------------------------------------------------------


def embedded_file(pdf: Pdf, name: str, data: bytes) -> int:
    """An attached file, packed, and the /Filespec that names it."""
    params = b"/Type /EmbeddedFile /Filter /FlateDecode /Params << /Size " + _num(len(data)) + b" >>"
    file = pdf.stream(zlib.compress(data, 9), params)
    names = b"/F " + ansi(name) + b" /UF " + ansi(name)
    return pdf.add(b"<< /Type /Filespec " + names + b" /AFRelationship /Data /EF << /F " + _ref(file) + b" >> >>")


def _name_tree(pdf: Pdf, name: str, filespec: int) -> None:
    pdf.catalog.append(b"/Names << /EmbeddedFiles << /Names [" + ansi(name) + b" " + _ref(filespec) + b"] >> >> ")


def _attached(name: str, data: bytes) -> bytes:
    pdf = Pdf()
    _name_tree(pdf, name, embedded_file(pdf, name, data))
    pdf.page(head())
    return pdf.write()


def _archive(name: str, data: bytes) -> bytes:
    """A ZIP with one packed member and a fixed time, so that two runs write the same bytes."""
    out = io.BytesIO()
    member = zipfile.ZipInfo(name, date_time=(2026, 1, 2, 3, 4, 6))
    member.compress_type = zipfile.ZIP_DEFLATED
    member.create_system = 3
    with zipfile.ZipFile(out, "w") as package:
        package.writestr(member, data)
    return out.getvalue()


def make_pdf_attachment_nested() -> bytes:
    """An attached archive; the marker stands in its member."""
    note = f"Telefonnotiz, {LABEL}{MARKERS['attachment_nested']}\n".encode()
    return _attached("anlagen.zip", _archive("notiz.txt", note))


NEUTRAL_NOTE: Final = "Hausordnung: Die Fenster sind abends zu schließen.\n".encode()


def make_pdf_attachment_plain() -> bytes:
    """A neutral attachment: after D-05-14 a finding all the same."""
    return _attached("hausordnung.txt", NEUTRAL_NOTE)


def make_pdf_attachment_removed() -> bytes:
    """The page without an attachment."""
    return _head_page()


# -- pictures ----------------------------------------------------------------------------------


def make_pdf_unused_image() -> bytes:
    """A picture in the resources of the page that no Do ever names."""
    pdf = Pdf()
    number = pdf.add(image_object(painted_word(MARKERS["unused_image"])))
    pdf.page(head(), resources=b"/XObject << /Im1 " + _ref(number) + b" >> ")
    return pdf.write()


def make_pdf_unused_image_removed() -> bytes:
    """The page without the picture, not with a harmless one in its place."""
    return _head_page()


def _inline(word: Words) -> bytes:
    image = painted_word(word("inline_image"))
    # Hex digits around the packed pixels: EI can then stand in the data by no accident.
    data = zlib.compress(image.tobytes(), 9).hex().upper().encode() + b">"
    inline = f"BI /W {image.width} /H {image.height} /CS /G /BPC 8 /F [/AHx /Fl]\nID ".encode() + data + b"\nEI"
    pdf = Pdf()
    pdf.page(head() + placed(image, 72, 600, inline))
    return pdf.write()


def make_pdf_inline_image() -> bytes:
    """A picture between BI and EI, no object of its own."""
    return _inline(marker)


def make_pdf_inline_image_plain() -> bytes:
    """The same with a harmless word in its pixels."""
    return _inline(plain_word)


def _split(word: Words) -> bytes:
    one, two = word("split_font"), word("split_operand")
    pdf = Pdf()
    font = glyph_font(pdf, one + two)
    parts = (
        head() + b"BT /G1 12 Tf 72 600 Td\n",
        font.show(one) + b" Tj 0 -40 Td " + font.show(two) + b"\n",
        b"Tj ET\n",
    )
    contents = b"[" + b" ".join(_ref(pdf.stream(part)) for part in parts) + b"]"
    pdf.pages.append(pdf.page_object(contents, fonts=b"/G1 " + _ref(font.number) + b" "))
    return pdf.write()


def make_pdf_split_contents() -> bytes:
    """Three streams that only make sense as one: font, text and the operator of the last text."""
    return _split(marker)


def make_pdf_split_contents_plain() -> bytes:
    """The same three streams with harmless words."""
    return _split(plain_word)


# -- the table of the cases --------------------------------------------------------------------


class Place(NamedTuple):
    """Where a marker stands: the word of 05-05, the page (None is no page) and the spelling."""

    slot: str
    place: str
    page: int | None
    form: str


class Case(NamedTuple):
    """One file: its name, the case it belongs to, its builder and the places of its markers."""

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
    place: str | None
    page: int | None
    form: str | None


PDF_CASES: Final[tuple[Case, ...]] = (
    Case(
        "visible",
        "visible",
        make_pdf_visible,
        (
            Place("visible_first", "page_text", 1, "literal"),
            Place("visible_second", "page_text", 2, "literal"),
            Place("visible_image", "image_pixels", 2, "pixels"),
        ),
    ),
    Case("visible_plain", "visible", make_pdf_visible_plain),
    Case(
        "encodings",
        "encodings",
        make_pdf_encodings,
        (
            Place("encodings_hex", "page_text", 1, "hex"),
            Place("encodings_octal", "page_text", 1, "octal"),
            Place("encodings_pieces", "page_text", 1, "pieces"),
            Place("encodings_break", "page_text", 1, "line_break"),
            Place("encodings_utf16", "metadata", None, "utf16"),
        ),
    ),
    Case("encodings_plain", "encodings", make_pdf_encodings_plain),
    Case(
        "filters",
        "filters",
        make_pdf_filters,
        tuple(Place(slot, "page_text", page, "literal") for page, slot in enumerate(FILTERS, start=1)),
    ),
    Case("filters_plain", "filters", make_pdf_filters_plain),
    Case("unknown_filter", "unknown_filter", make_pdf_unknown_filter),
    Case("unknown_filter_image", "unknown_filter", make_pdf_unknown_filter_image),
    Case(
        "annotation_fields",
        "annotation_fields",
        make_pdf_annotation_fields,
        tuple(
            Place(f"annotation_{field}", "annotation", 1, "literal")
            for field in ("title", "contents", "rich", "subject", "popup")
        ),
    ),
    Case("annotation_plain", "annotation_fields", make_pdf_annotation_plain),
    Case("annotation_removed", "annotation_fields", make_pdf_annotation_removed),
    Case(
        "small_old_revision",
        "small_old_revision",
        make_pdf_small_old_revision,
        (Place("small_old_revision", "old_revision", None, "literal"),),
    ),
    Case("small_old_revision_plain", "small_old_revision", make_pdf_small_old_revision_plain),
    Case("small_old_revision_removed", "small_old_revision", make_pdf_small_old_revision_removed),
    Case(
        "attachment_nested",
        "attachment_nested",
        make_pdf_attachment_nested,
        (Place("attachment_nested", "attachment", None, "archive"),),
    ),
    Case("attachment_plain", "attachment_plain", make_pdf_attachment_plain),
    Case("attachment_removed", "attachment_plain", make_pdf_attachment_removed),
    Case(
        "unused_image",
        "unused_image",
        make_pdf_unused_image,
        (Place("unused_image", "image_hidden", None, "pixels"),),
    ),
    Case("unused_image_removed", "unused_image", make_pdf_unused_image_removed),
    Case(
        "inline_image",
        "inline_image",
        make_pdf_inline_image,
        (Place("inline_image", "image_pixels", 1, "pixels"),),
    ),
    Case("inline_image_plain", "inline_image", make_pdf_inline_image_plain),
    Case(
        "split_contents",
        "split_contents",
        make_pdf_split_contents,
        (Place("split_font", "page_text", 1, "glyphs"), Place("split_operand", "page_text", 1, "glyphs")),
    ),
    Case("split_contents_plain", "split_contents", make_pdf_split_contents_plain),
)


def write_pdf_cases(outdir: Path) -> list[Made]:
    """Write every PDF case and say what stands where: one row per marker."""
    outdir.mkdir(parents=True, exist_ok=True)
    rows: list[Made] = []
    for one in PDF_CASES:
        (outdir / f"{one.name}.pdf").write_bytes(one.build())
        rows.extend(
            Made(one.name, one.case, at.slot, MARKERS[at.slot], at.place, at.page, at.form) for at in one.places
        )
        if not one.places:
            rows.append(Made(one.name, one.case, None, None, None, None, None))
    return rows


USAGE: Final = "usage: make_leak_fixtures.py <outdir>"


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        print(USAGE, file=sys.stderr)
        return 2
    outdir = Path(argv[0])
    write_pdf_cases(outdir)
    for one in PDF_CASES:
        print(one.name, (outdir / f"{one.name}.pdf").stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
