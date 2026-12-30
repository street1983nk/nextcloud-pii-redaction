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
  attachment_glyphs   an attached PDF whose marker stands there as glyph numbers only
  attachment_kinds    the neutral attachment over the name tree, over /AF, as a file
                      annotation, as a /Filespec nobody names and as a portfolio

Fonts and a deleted page
  orphan_page         a page only the structure tree still holds, its marker as glyph
                      numbers; orphan_page_plain has a harmless word there and is a leak
                      all the same, orphan_page_removed is the file without the page
  font_maps           nine fonts, each naming its characters in another way (05-33)
  font_gap            five pages with codes nobody can translate: invented glyph names, one
                      code for two and for three letters, a /ToUnicode that names no
                      character, a code without a letter inside of the marker

Files whose value one layer alone finds, the first three encrypted
  only_pypdf          in the prefix of a page label
  only_pdfminer       drawn with no width in a form without resources of its own
  only_pdfium         in /ActualText only, another word is painted
  only_pixel          drawn as filled areas

Painted content that no page shows; the stream itself is the finding
  orphan_paths        a deleted page with the name as filled areas, no letter and no picture
  orphan_wrong_map    a deleted page whose /ToUnicode names other valid letters
  orphan_symbolic     a deleted page with a symbolic font without a map and an encoding; the
                      counterpart of all three is orphan_page_removed
  undrawn_form        a form in the resources that no operator draws, beside one that is
                      drawn; undrawn_form_pattern does the same with a pattern
  hidden_layer        text and areas in a layer that is switched off; hidden_layer_removed
                      has the same two layers and nothing in the one that is off

cases.json beside the files says what stands where, with fingerprints instead of markers.

05-32 loads this file from beside its own and uses write_pdf, stream_object and Pdf.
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
    "attachment_glyphs": "PIIKANARIE7Q4XZ9LZGLYPHE",
    "orphan_page": "PIIKANARIE7Q4XZ9LWVERWAIST",
    "font_maps_bfchar": "PIIKANARIE7Q4XZ9LMZEICHEN",
    "font_maps_bfrange": "PIIKANARIE7Q4XZ9LMSPANNE",
    "font_maps_array": "PIIKANARIE7Q4XZ9LMFELDER",
    "font_maps_no_codespace": "PIIKANARIE7Q4XZ9LMKNAPP",
    "font_maps_adobe": "PIIKANARIE7Q4XZ9LMADEL",
    "font_maps_uni": "PIIKANARIE7Q4XZ9LMVIERER",
    "font_maps_u": "PIIKANARIE7Q4XZ9LMKURZUM",
    "font_maps_winansi": "PIIKANARIE7Q4XZ9LMANSAGE",
    "font_maps_utf16": "PIIKANARIE7Q4XZ9LMPEKING",
    "font_gap_names": "PIIKANARIE7Q4XZ9LGERFUNDEN",
    "font_gap_two": "PIIKANARIE7Q4XZ9LGPAARWERK",
    "font_gap_three": "PIIKANARIE7Q4XZ9LGDREIERLEI",
    "font_gap_nul": "PIIKANARIE7Q4XZ9LGNULLEN",
    "font_gap_replacement": "PIIKANARIE7Q4XZ9LGERSATZ",
    "font_gap_private": "PIIKANARIE7Q4XZ9LGPRIVATHEIT",
    "font_gap_control": "PIIKANARIE7Q4XZ9LGSTEUERN",
    "font_gap_zero": "PIIKANARIE7Q4XZ9LGTRENNUNG",
    "only_pypdf": "PIIKANARIE7Q4XZ9LNVORSATZ",
    "only_pdfminer": "PIIKANARIE7Q4XZ9LNSCHMAL",
    "only_pdfium": "PIIKANARIE7Q4XZ9LNANDERS",
    "only_pixel": "PIIKANARIE7Q4XZ9LNKACHELN",
    "orphan_paths": "PIIKANARIE7Q4XZ9LWUMRISSE",
    "orphan_wrong_map": "PIIKANARIE7Q4XZ9LWFALSCHES",
    "orphan_symbolic": "PIIKANARIE7Q4XZ9LWSTUMM",
    "undrawn_form": "PIIKANARIE7Q4XZ9LWFORMULAR",
    "undrawn_form_pattern": "PIIKANARIE7Q4XZ9LWMUSTER",
    "hidden_layer_text": "PIIKANARIE7Q4XZ9LWEBENE",
    "hidden_layer_path": "PIIKANARIE7Q4XZ9LWSCHICHT",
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


# The standard padding of a password (ISO 32000-1, 7.6.3.3); an empty password is all padding.
PADDING: Final = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")
FILE_ID: Final = bytes(range(16))
ALL_ALLOWED: Final = -4


def _md5(data: bytes) -> bytes:
    return hashlib.md5(data, usedforsecurity=False).digest()


def rc4(key: bytes, data: bytes) -> bytes:
    state = list(range(256))
    j = 0
    for i in range(256):
        j = (j + state[i] + key[i % len(key)]) & 0xFF
        state[i], state[j] = state[j], state[i]
    i = j = 0
    out = bytearray()
    for value in data:
        i = (i + 1) & 0xFF
        j = (j + state[i]) & 0xFF
        state[i], state[j] = state[j], state[i]
        out.append(value ^ state[(state[i] + state[j]) & 0xFF])
    return bytes(out)


def _rc4_twenty_times(key: bytes, data: bytes) -> bytes:
    for step in range(20):
        data = rc4(bytes(value ^ step for value in key), data)
    return data


def _fifty_times(digest: bytes) -> bytes:
    for _ in range(50):
        digest = _md5(digest)
    return digest


class Sealed(Pdf):
    """A file encrypted with RC4 and 128 bits (V 2, R 3) under an empty user password.

    This builds a test file and protects nothing: RC4 and MD5 are broken, and whoever opens
    the file needs no password. What it is for: the bytes spell no word any more, so a layer
    that does not decrypt finds nothing. Strings go through secret(), streams on their own.
    """

    def __init__(self) -> None:
        super().__init__()
        self.owner = _rc4_twenty_times(_fifty_times(_md5(PADDING)), PADDING)
        seed = PADDING + self.owner + struct.pack("<i", ALL_ALLOWED) + FILE_ID
        self.key = _fifty_times(_md5(seed))
        self.user = _rc4_twenty_times(self.key, _md5(PADDING + FILE_ID)) + bytes(16)

    def _sealed(self, number: int, data: bytes) -> bytes:
        return rc4(_md5(self.key + struct.pack("<I", number)[:3] + b"\0\0"), data)

    def secret(self, number: int, raw: bytes) -> bytes:
        """A string inside of the object with this number."""
        return hexed(self._sealed(number, raw))

    def stream(self, data: bytes, entries: bytes = b"") -> int:
        return super().stream(self._sealed(len(self.objects) + 1, data), entries)

    def write(self, *, trailer: bytes = b"") -> bytes:
        body = f"<< /Filter /Standard /V 2 /R 3 /Length 128 /P {ALL_ALLOWED} /O ".encode()
        number = self.add(body + hexed(self.owner) + b" /U " + hexed(self.user) + b" >>")
        name = hexed(FILE_ID)
        return super().write(trailer=trailer + b"/Encrypt " + _ref(number) + b" /ID [" + name + b" " + name + b"] ")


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


def areas(text: str) -> bytes:
    """A word as filled rectangles, one per run of dark pixels in a row; a unit is a pixel.

    The base line is y 0 and the pen starts at x 0, as in a glyph.
    """
    left, top, right, bottom = (int(value) for value in _font().getbbox(text, anchor="ls"))
    image = Image.new("1", (right - left, bottom - top), 0)
    ImageDraw.Draw(image).text((-left, -top), text, fill=1, font=_font(), anchor="ls")
    out = []
    for row in range(image.height):
        dark = [bool(image.getpixel((column, row))) for column in range(image.width)]
        start = 0
        for value, run in itertools.groupby(dark):
            length = len(list(run))
            if value:
                out.append(f"{left + start} {-(top + row) - 1} {length} 1 re\n")
            start += length
    return "".join(out).encode() + b"f\n"


def painted_areas(text: str, x: float, y: float) -> bytes:
    """The areas of a word on a page, at 300 dpi one pixel per unit."""
    scale = _num(PT_PER_PX)
    return b"q " + scale + b" 0 0 " + scale + b" " + _num(x) + b" " + _num(y) + b" cm\n" + areas(text) + b"Q\n"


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


def _codes_table(glyphs: Sequence[int]) -> bytes:
    """A cmap with the one table (1, 0) that numbers some glyphs from code 1 on (format 6)."""
    body = struct.pack(f">5H{len(glyphs)}H", 6, 10 + 2 * len(glyphs), 0, 1, len(glyphs), *glyphs)
    return struct.pack(">HHHHI", 0, 1, 1, 0, 12) + body


def subset_program(chars: Iterable[str], *, numbered: bool = False) -> bytes:
    """The font program with the outlines of some characters, and of the glyph for a missing one.

    numbered gives the characters the codes 1, 2, 3 and so on in a cmap of its own.
    """
    chars = list(chars)
    tables = {tag: _program_tables()[tag] for tag in KEPT_TABLES}
    tables[b"glyf"], tables[b"loca"] = _outlines({0} | {_glyph_numbers()[char] for char in chars})
    if numbered:
        tables[b"cmap"] = _codes_table([_glyph_numbers()[char] for char in chars])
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
    """A font and the code of every character it draws."""

    number: int
    codes: dict[str, int]

    def show(self, text: str, size: int = 2) -> bytes:
        """The text as codes of one or two bytes: a string no search reads."""
        return hexed(b"".join(self.codes[char].to_bytes(size, "big") for char in text))


IDENTITY: Final = b"/Identity-H"
UTF16_CMAP: Final = b"/UniGB-UTF16-H"


def composite_font(
    pdf: Pdf,
    cids: Mapping[str, int],
    *,
    encoding: bytes = IDENTITY,
    ordering: bytes = b"(Identity) /Supplement 0",
    to_unicode: bytes | None = None,
) -> int:
    """A Type 0 font over the embedded subset; every character has the number the caller gives it."""
    glyphs = {cid: _glyph_numbers()[char] for char, cid in cids.items()}
    if all(cid == glyph for cid, glyph in glyphs.items()):
        to_glyph = b"/Identity"
    else:
        table = b"".join(struct.pack(">H", glyphs.get(cid, 0)) for cid in range(max(glyphs) + 1))
        to_glyph = _ref(pdf.stream(zlib.compress(table, 9), b"/Filter /FlateDecode"))
    widths = b" ".join(
        _num(cid) + b" [" + _num(advance(char)) + b"]" for char, cid in sorted(cids.items(), key=lambda one: one[1])
    )
    descendant = pdf.add(
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont "
        + SUBSET_NAME
        + b" /CIDSystemInfo << /Registry (Adobe) /Ordering "
        + ordering
        + b" >> /FontDescriptor "
        + _ref(_descriptor(pdf, subset_program(cids), 4))
        + b" /CIDToGIDMap "
        + to_glyph
        + b" /W ["
        + widths
        + b"] >>"
    )
    names = b"" if to_unicode is None else b" /ToUnicode " + _ref(pdf.stream(to_unicode))
    head_of = b"<< /Type /Font /Subtype /Type0 /BaseFont " + SUBSET_NAME + b" /Encoding " + encoding
    return pdf.add(head_of + b" /DescendantFonts [" + _ref(descendant) + b"]" + names + b" >>")


def glyph_font(pdf: Pdf, chars: str, *, wrong: Mapping[str, str] | None = None) -> GlyphFont:
    """A subset whose codes are the glyph numbers of the font, as Word and LibreOffice write it.

    wrong names characters that /ToUnicode gives for others than the ones the font paints.
    """
    codes = {char: _glyph_numbers()[char] for char in sorted(set(chars))}
    said = {code: (wrong or {}).get(char, char) for char, code in codes.items()}
    return GlyphFont(composite_font(pdf, codes, to_unicode=character_map(bfchar(said))), codes)


def symbolic_font(pdf: Pdf, chars: str) -> GlyphFont:
    """A simple TrueType subset with the codes 1, 2, 3; neither /Encoding nor /ToUnicode, flag 4 (symbolic)."""
    codes = {char: index for index, char in enumerate(sorted(set(chars), reverse=True), start=1)}
    widths = " ".join(str(advance(char)) for char in codes)
    descriptor = _descriptor(pdf, subset_program(codes, numbered=True), 4)
    number = pdf.add(
        b"<< /Type /Font /Subtype /TrueType /BaseFont "
        + SUBSET_NAME
        + f" /FirstChar 1 /LastChar {len(codes)} /Widths [{widths}] /FontDescriptor {descriptor} 0 R >>".encode()
    )
    return GlyphFont(number, codes)


ADOBE_DIGITS: Final = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


def adobe_name(char: str) -> str:
    return ADOBE_DIGITS[int(char)] if char.isdigit() else char


#: The first code of a font whose codes say nothing: no letter in any encoding, so no lucky guess.
FIRST_CODE: Final = 0xA1


def named_font(pdf: Pdf, chars: str, name: Callable[[str], str]) -> GlyphFont:
    """Helvetica under codes of its own, and /Differences is the only thing that says what they are."""
    codes = {char: FIRST_CODE + index for index, char in enumerate(sorted(set(chars), reverse=True))}
    names = " ".join(f"/{name(char)}" for char in codes)
    encoding = pdf.add(f"<< /Type /Encoding /Differences [{FIRST_CODE} {names}] >>".encode())
    number = pdf.add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding " + _ref(encoding) + b" >>")
    return GlyphFont(number, codes)


def drawn_font(pdf: Pdf, glyphs: Sequence[tuple[str, str]]) -> int:
    """A Type 3 font whose glyphs are painted areas: (name, the letters the glyph paints), from FIRST_CODE on."""
    procedures, widths = [], []
    for name, letters in glyphs:
        width = round(_font().getlength(letters)) if letters else 2
        number = pdf.stream(f"{width} 0 d0\n".encode() + (areas(letters) if letters else b""))
        procedures.append(f"/{name} {number} 0 R")
        widths.append(str(width))
    names = " ".join(f"/{name}" for name, _ in glyphs)
    last = FIRST_CODE + len(glyphs) - 1
    return pdf.add(
        f"<< /Type /Font /Subtype /Type3 /FontBBox [0 -{FONT_PX} {4 * FONT_PX} {FONT_PX}]"
        f" /FontMatrix [{1 / FONT_PX:.8f} 0 0 {1 / FONT_PX:.8f} 0 0] /Resources << >>"
        f" /FirstChar {FIRST_CODE} /LastChar {last} /Widths [{' '.join(widths)}]"
        f" /Encoding << /Type /Encoding /Differences [{FIRST_CODE} {names}] >>"
        f" /CharProcs << {' '.join(procedures)} >> >>".encode()
    )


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


def make_pdf_attachment_glyphs() -> bytes:
    """An attached PDF that shows its marker and spells it nowhere: a page of glyph numbers."""
    inner = Pdf()
    font = glyph_font(inner, MARKERS["attachment_glyphs"])
    line = b"BT /G1 12 Tf 72 600 Td " + font.show(MARKERS["attachment_glyphs"]) + b" Tj ET\n"
    inner.page(head() + line, fonts=b"/G1 " + _ref(font.number) + b" ")
    return _attached("bescheid.pdf", inner.write())


NOTE_NAME: Final = "hausordnung.txt"


def make_pdf_attachment_kinds_names() -> bytes:
    """The usual way: an entry in the name tree /EmbeddedFiles."""
    return _attached(NOTE_NAME, NEUTRAL_NOTE)


def make_pdf_attachment_kinds_af() -> bytes:
    """An associated file of the catalog (/AF, PDF 2.0 and PDF/A-3), in no name tree."""
    pdf = Pdf()
    pdf.catalog.append(b"/AF [" + _ref(embedded_file(pdf, NOTE_NAME, NEUTRAL_NOTE)) + b"] ")
    pdf.page(head())
    return pdf.write()


def make_pdf_attachment_kinds_annotation() -> bytes:
    """A file annotation: the paper clip on the page."""
    pdf = Pdf()
    clip = pdf.add(
        b"<< /Type /Annot /Subtype /FileAttachment /Rect [72 700 86 720] /F 4 /Name /Paperclip /FS "
        + _ref(embedded_file(pdf, NOTE_NAME, NEUTRAL_NOTE))
        + b" >>"
    )
    pdf.page(head(), extra=b"/Annots [" + _ref(clip) + b"] ")
    return pdf.write()


def make_pdf_attachment_kinds_filespec() -> bytes:
    """What is left when only the entry of the name tree is taken out: file and /Filespec, named by nobody."""
    pdf = Pdf()
    embedded_file(pdf, NOTE_NAME, NEUTRAL_NOTE)
    pdf.page(head())
    return pdf.write()


def make_pdf_attachment_kinds_portfolio() -> bytes:
    """A portfolio: /Collection shows the files of the name tree instead of the page."""
    pdf = Pdf()
    _name_tree(pdf, NOTE_NAME, embedded_file(pdf, NOTE_NAME, NEUTRAL_NOTE))
    pdf.catalog.append(b"/Collection << /Type /Collection /View /D /D " + ansi(NOTE_NAME) + b" >> ")
    pdf.page(head())
    return pdf.write()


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


# -- a page that only the structure tree still holds --------------------------------------------


class Lost(NamedTuple):
    """What a deleted page draws, and the fonts it needs."""

    content: bytes
    fonts: bytes = b""


def _deleted_page(lost: Callable[[Pdf], Lost] | None) -> bytes:
    """Page 1 in the page tree, page 2 only under /Pg of its structure element; without lost no page 2."""
    pdf = Pdf()
    pdf.page(b"/P << /MCID 0 >> BDC\n" + head() + b"EMC\n", extra=b"/StructParents 0 ")
    root = pdf.reserve()
    pages = list(pdf.pages)
    if lost is not None:
        drawn = lost(pdf)
        content = pdf.stream(b"/P << /MCID 0 >> BDC\n" + drawn.content + b"EMC\n")
        pages.append(pdf.page_object(_ref(content), fonts=drawn.fonts, extra=b"/StructParents 1 "))
    elements = [
        pdf.add(b"<< /Type /StructElem /S /P /P " + _ref(root) + b" /Pg " + _ref(page) + b" /K 0 >>") for page in pages
    ]
    parents = b" ".join(_num(index) + b" [" + _ref(number) + b"]" for index, number in enumerate(elements))
    pdf.put(
        root,
        b"<< /Type /StructTreeRoot /K ["
        + b" ".join(_ref(number) for number in elements)
        + b"] /ParentTree << /Nums ["
        + parents
        + b"] >> >>",
    )
    pdf.catalog.append(b"/MarkInfo << /Marked true >> /StructTreeRoot " + _ref(root) + b" ")
    return pdf.write()


def _lost_glyphs(text: str) -> Callable[[Pdf], Lost]:
    def draw(pdf: Pdf) -> Lost:
        font = glyph_font(pdf, text)
        return Lost(b"BT /G1 12 Tf 72 600 Td " + font.show(text) + b" Tj ET\n", b"/G1 " + _ref(font.number) + b" ")

    return draw


def make_pdf_orphan_page() -> bytes:
    """A deleted page whose marker is left as glyph numbers with a right /ToUnicode."""
    return _deleted_page(_lost_glyphs(MARKERS["orphan_page"]))


def make_pdf_orphan_page_plain() -> bytes:
    """The same rest with a harmless word: a leak all the same, because nobody but one reader looks there."""
    return _deleted_page(_lost_glyphs(plain_word("orphan_page")))


def make_pdf_orphan_page_removed() -> bytes:
    """The file without the page, its content and its structure element: the counterpart of every deleted page."""
    return _deleted_page(None)


def make_pdf_orphan_paths() -> bytes:
    """A deleted page that shows its marker as areas: nothing to read, and still painted."""
    return _deleted_page(lambda _: Lost(painted_areas(MARKERS["orphan_paths"], 72, 600)))


def _other_letters(text: str) -> dict[str, str]:
    """Every character of a text for the next one of them, the last one for the first."""
    chars = sorted(set(text))
    return dict(zip(chars, chars[1:] + chars[:1], strict=True))


def make_pdf_orphan_wrong_map() -> bytes:
    """A deleted page whose map names a valid letter for every code, and always a wrong one."""
    text = MARKERS["orphan_wrong_map"]

    def draw(pdf: Pdf) -> Lost:
        font = glyph_font(pdf, text, wrong=_other_letters(text))
        return Lost(b"BT /G1 12 Tf 72 600 Td " + font.show(text) + b" Tj ET\n", b"/G1 " + _ref(font.number) + b" ")

    return _deleted_page(draw)


def make_pdf_orphan_symbolic() -> bytes:
    """A deleted page in a font that says nothing about its codes: only the outlines know the letters."""
    text = MARKERS["orphan_symbolic"]

    def draw(pdf: Pdf) -> Lost:
        font = symbolic_font(pdf, text)
        return Lost(b"BT /S1 12 Tf 72 600 Td " + font.show(text, 1) + b" Tj ET\n", b"/S1 " + _ref(font.number) + b" ")

    return _deleted_page(draw)


# -- what stands in the resources and is never drawn, and a layer that is off --------------------

FORM_BOX: Final = b"/BBox [0 0 595 842]"
TILE: Final = (
    b"/Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 300 40] /XStep 300 /YStep 40"
    b" /Resources << /Font << /F1 3 0 R >> >>"
)


def _undrawn(*, form: str | None = None, pattern: str | None = None) -> bytes:
    """A page that draws one form and one pattern, and names a second one it never draws."""
    pdf = Pdf()

    def add_form(text: str) -> bytes:
        entries = b"/Type /XObject /Subtype /Form " + FORM_BOX + b" /Resources << /Font << /F1 3 0 R >> >>"
        return _ref(pdf.stream(text_line(72, 600, text), entries))

    forms = b"/Fm1 " + add_form("Zimmerpflanze") + b" "
    patterns = b"/P1 " + _ref(pdf.stream(b"0 0 20 20 re f\n", TILE)) + b" "
    if form is not None:
        forms += b"/Fm2 " + add_form(form) + b" "
    if pattern is not None:
        patterns += b"/P2 " + _ref(pdf.stream(text_line(4, 12, pattern), TILE)) + b" "
    shown = b"/Fm1 Do\nq /Pattern cs /P1 scn 72 400 200 40 re f Q\n"
    pdf.page(head() + shown, resources=b"/XObject << " + forms + b">> /Pattern << " + patterns + b">> ")
    return pdf.write()


def make_pdf_undrawn_form() -> bytes:
    """A form with the marker that the page names and never draws."""
    return _undrawn(form=MARKERS["undrawn_form"])


def make_pdf_undrawn_form_pattern() -> bytes:
    """A tiling pattern with the marker that no fill ever chooses."""
    return _undrawn(pattern=MARKERS["undrawn_form_pattern"])


def make_pdf_undrawn_form_removed() -> bytes:
    """The same page with the form and the pattern it draws, and no others."""
    return _undrawn()


def _layered(off: bytes) -> bytes:
    """A page with a layer that is on and one that /D switches off, and what stands in that one."""
    pdf = Pdf()
    on_layer = pdf.add(b"<< /Type /OCG /Name (Lineal) >>")
    off_layer = pdf.add(b"<< /Type /OCG /Name (Entwurf) >>")
    pdf.catalog.append(
        f"/OCProperties << /OCGs [{on_layer} 0 R {off_layer} 0 R]"
        f" /D << /Order [{on_layer} 0 R {off_layer} 0 R] /OFF [{off_layer} 0 R] >> >> ".encode()
    )
    names = f"/Properties << /MC0 {on_layer} 0 R /MC1 {off_layer} 0 R >> ".encode()
    line = b"/OC /MC0 BDC\n72 640 200 2 re f\nEMC\n"
    pdf.page(head() + line + b"/OC /MC1 BDC\n" + off + b"EMC\n", resources=names)
    return pdf.write()


def make_pdf_hidden_layer() -> bytes:
    """One marker as text and one as areas, both in the layer that is off."""
    word, drawing = MARKERS["hidden_layer_text"], MARKERS["hidden_layer_path"]
    return _layered(text_line(72, 600, word) + painted_areas(drawing, 72, 500))


def make_pdf_hidden_layer_removed() -> bytes:
    """The same two layers, and the one that is off holds nothing."""
    return _layered(b"")


# -- fonts and what they say about their characters ---------------------------------------------


def _in_order(chars: str, first: int, order: str) -> dict[str, int]:
    """The characters numbered from first on in the given order; one that the order lacks has no number."""
    return {char: first + order.index(char) for char in sorted(set(chars), key=order.index)}


DIGITS_AND_CAPITALS: Final = "".join(chr(code) for code in range(ord("0"), ord("Z") + 1))
#: No alphabet: a number then says nothing about the letter without its map.
SHUFFLED: Final = "QWERTZUIOPASDFGHJKLYXCVBNM4719"


def _own_range(pdf: Pdf, text: str) -> GlyphFont:
    """bfrange with a start value: the numbers run like the characters."""
    codes = _in_order(text, 0x0201, DIGITS_AND_CAPITALS)
    last = 0x0201 + len(DIGITS_AND_CAPITALS) - 1
    said = f"1 beginbfrange\n<0201> <{last:04X}> <0030>\nendbfrange\n".encode()
    return GlyphFont(composite_font(pdf, codes, to_unicode=character_map(said)), codes)


def _own_array(pdf: Pdf, text: str) -> GlyphFont:
    """bfrange with an array: one entry per number."""
    codes = _in_order(text, 0x0301, SHUFFLED)
    targets = " ".join(f"<{ord(char):04X}>" for char in SHUFFLED)
    said = f"1 beginbfrange\n<0301> <{0x0300 + len(SHUFFLED):04X}> [{targets}]\nendbfrange\n".encode()
    return GlyphFont(composite_font(pdf, codes, to_unicode=character_map(said)), codes)


def _own_map_without_codespace(pdf: Pdf, text: str) -> GlyphFont:
    codes = _in_order(text, 0x0401, SHUFFLED)
    said = character_map(bfchar({code: char for char, code in codes.items()}), codespace=b"")
    return GlyphFont(composite_font(pdf, codes, to_unicode=said), codes)


def _utf16_font(pdf: Pdf, text: str) -> GlyphFont:
    """A predefined CMap: the codes are UTF-16BE, and Adobe-GB1 numbers printable ASCII from 1 on."""
    cids = {char: ord(char) - 0x1F for char in sorted(set(text))}
    number = composite_font(pdf, cids, encoding=UTF16_CMAP, ordering=b"(GB1) /Supplement 4")
    return GlyphFont(number, {char: ord(char) for char in cids})


#: Slot -> font and the bytes per code; WinAnsi is Helvetica itself.
FONT_WAYS: Final[dict[str, tuple[Callable[[Pdf, str], GlyphFont], int]]] = {
    "font_maps_bfchar": (glyph_font, 2),
    "font_maps_bfrange": (_own_range, 2),
    "font_maps_array": (_own_array, 2),
    "font_maps_no_codespace": (_own_map_without_codespace, 2),
    "font_maps_adobe": (lambda pdf, text: named_font(pdf, text, adobe_name), 1),
    "font_maps_uni": (lambda pdf, text: named_font(pdf, text, lambda char: f"uni{ord(char):04X}"), 1),
    "font_maps_u": (lambda pdf, text: named_font(pdf, text, lambda char: f"u{ord(char):04X}"), 1),
    "font_maps_winansi": (lambda _, text: GlyphFont(HELVETICA_OBJECT, {char: ord(char) for char in text}), 1),
    "font_maps_utf16": (_utf16_font, 2),
}


def _font_maps(word: Words) -> bytes:
    pdf = Pdf()
    content, fonts = head(), b""
    for index, (slot, (build, size)) in enumerate(FONT_WAYS.items()):
        y = 700 - 40 * index
        font = build(pdf, word(slot))
        name = f"/M{index + 1} ".encode()
        fonts += name + _ref(font.number) + b" "
        content += text_line(72, y, LABEL)
        content += b"BT " + name + b"12 Tf 150 " + _num(y) + b" Td " + font.show(word(slot), size) + b" Tj ET\n"
    pdf.page(content, fonts=fonts)
    return pdf.write()


def make_pdf_font_maps() -> bytes:
    """Nine lines in nine fonts, each saying in another way which character a code is."""
    return _font_maps(marker)


def make_pdf_font_maps_plain() -> bytes:
    """The same fonts with harmless words."""
    return _font_maps(plain_word)


def _gap_page(pdf: Pdf, pieces: Sequence[str], invented: Sequence[int]) -> None:
    """A page whose word is drawn in pieces, one code each; the pieces in invented have a name nobody knows."""
    glyphs = {
        piece: f"kringel{'abc'[invented.index(index)]}" if index in invented else adobe_name(piece)
        for index, piece in enumerate(pieces)
    }
    font = drawn_font(pdf, [(name, piece) for piece, name in glyphs.items()])
    codes = bytes(FIRST_CODE + list(glyphs).index(piece) for piece in pieces)
    # At 300 dpi one unit of the glyphs is one pixel.
    size = _num(FONT_PX * PT_PER_PX)
    line = b"BT /T1 " + size + b" Tf 72 600 Td " + hexed(codes) + b" Tj ET\n"
    pdf.page(head() + line, fonts=b"/T1 " + _ref(font) + b" ")


def _with_ligature(text: str, letters: int) -> tuple[list[str], int]:
    """The word in pieces of one letter, but for one piece of several in its middle."""
    at = len(text) // 2
    return [*text[:at], text[at : at + letters], *text[at + letters :]], at


#: Slot -> what its map says instead of the letter: no character, by four different reasons.
NO_CHARACTER: Final = {
    "font_gap_nul": "\0",
    "font_gap_replacement": "\ufffd",
    "font_gap_private": "\ue001",
    "font_gap_control": "\a",
}


def _font_gap(word: Words) -> bytes:
    pdf = Pdf()
    names = word("font_gap_names")
    # A letter of the word that stands in it once: its name is then missing at one place only.
    rare = [index for index, char in enumerate(names) if names.count(char) == 1][-3:]
    _gap_page(pdf, list(names), rare)
    for slot, letters in (("font_gap_two", 2), ("font_gap_three", 3)):
        pieces, at = _with_ligature(word(slot), letters)
        _gap_page(pdf, pieces, [at])
    content, fonts = head(), b""
    for index, (slot, target) in enumerate(NO_CHARACTER.items()):
        text = word(slot)
        font = glyph_font(pdf, text, wrong={text[len(text) // 2]: target})
        name = f"/G{index + 1} ".encode()
        fonts += name + _ref(font.number) + b" "
        content += b"BT " + name + b"12 Tf 72 " + _num(700 - 40 * index) + b" Td " + font.show(text) + b" Tj ET\n"
    pdf.page(content, fonts=fonts)
    text = word("font_gap_zero")
    at = len(text) // 2
    _gap_page(pdf, [*text[:at], "", *text[at:]], [at])
    return pdf.write()


def make_pdf_font_gap() -> bytes:
    """Five pages that show a marker each, and no font says all of its letters."""
    return _font_gap(marker)


def make_pdf_font_gap_plain() -> bytes:
    """The same gaps in harmless words: no marker fits into them."""
    return _font_gap(plain_word)


# -- one layer alone ---------------------------------------------------------------------------


def _only_pypdf(prefix: str) -> bytes:
    pdf = Sealed()
    labels = pdf.reserve()
    pdf.put(labels, b"<< /Nums [0 << /S /D /P " + pdf.secret(labels, prefix.encode()) + b" >>] >>")
    pdf.catalog.append(b"/PageLabels " + _ref(labels) + b" ")
    pdf.page(head())
    return pdf.write()


def make_pdf_only_pypdf() -> bytes:
    """Encrypted, the marker in the prefix of a page label: on no page, and in no readable byte."""
    return _only_pypdf(f"{MARKERS['only_pypdf']} ")


def make_pdf_only_pypdf_plain() -> bytes:
    """The same with a harmless prefix."""
    return _only_pypdf(f"{plain_word('only_pypdf')} ")


def _only_pdfminer(text: str) -> bytes:
    pdf = Sealed()
    # The form names a font it does not bring along, and draws letters of no width.
    form = pdf.stream(text_line(72, 600, text, ops=b"0 Tz "), b"/Type /XObject /Subtype /Form /BBox [0 0 595 842]")
    pdf.page(head() + b"/Fm1 Do\n", resources=b"/XObject << /Fm1 " + _ref(form) + b" >> ")
    return pdf.write()


def make_pdf_only_pdfminer() -> bytes:
    """Encrypted, the marker drawn with no width in a form without resources: nothing to see on the page."""
    return _only_pdfminer(MARKERS["only_pdfminer"])


def make_pdf_only_pdfminer_plain() -> bytes:
    """The same with a harmless word."""
    return _only_pdfminer(plain_word("only_pdfminer"))


def _only_pdfium(text: str) -> bytes:
    pdf = Sealed()
    span = b"/Span << /ActualText " + ansi(text) + b" >> BDC\n"
    pdf.page(head() + span + text_line(72, 600, "Zimmerpflanze") + b"EMC\n")
    return pdf.write()


def make_pdf_only_pdfium() -> bytes:
    """Encrypted, the marker only in /ActualText; the page paints another word."""
    return _only_pdfium(MARKERS["only_pdfium"])


def make_pdf_only_pdfium_plain() -> bytes:
    """The same with a harmless /ActualText."""
    return _only_pdfium(plain_word("only_pdfium"))


def _only_pixel(text: str) -> bytes:
    pdf = Pdf()
    pdf.page(painted_areas(text, 72, 600))
    return pdf.write()


def make_pdf_only_pixel() -> bytes:
    """The marker as filled areas: neither a letter nor a picture in the whole file."""
    return _only_pixel(MARKERS["only_pixel"])


def make_pdf_only_pixel_plain() -> bytes:
    """The areas of a harmless word."""
    return _only_pixel(plain_word("only_pixel"))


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
    Case(
        "attachment_glyphs",
        "attachment_glyphs",
        make_pdf_attachment_glyphs,
        (Place("attachment_glyphs", "attachment", None, "glyphs"),),
    ),
    Case("attachment_kinds_names", "attachment_kinds", make_pdf_attachment_kinds_names),
    Case("attachment_kinds_af", "attachment_kinds", make_pdf_attachment_kinds_af),
    Case("attachment_kinds_annotation", "attachment_kinds", make_pdf_attachment_kinds_annotation),
    Case("attachment_kinds_filespec", "attachment_kinds", make_pdf_attachment_kinds_filespec),
    Case("attachment_kinds_portfolio", "attachment_kinds", make_pdf_attachment_kinds_portfolio),
    Case("orphan_page", "orphan_page", make_pdf_orphan_page, (Place("orphan_page", "orphan_stream", None, "glyphs"),)),
    Case("orphan_page_plain", "orphan_page", make_pdf_orphan_page_plain),
    Case("orphan_page_removed", "orphan_page", make_pdf_orphan_page_removed),
    Case(
        "orphan_paths", "orphan_paths", make_pdf_orphan_paths, (Place("orphan_paths", "orphan_stream", None, "areas"),)
    ),
    Case(
        "orphan_wrong_map",
        "orphan_wrong_map",
        make_pdf_orphan_wrong_map,
        (Place("orphan_wrong_map", "orphan_stream", None, "wrong_map"),),
    ),
    Case(
        "orphan_symbolic",
        "orphan_symbolic",
        make_pdf_orphan_symbolic,
        (Place("orphan_symbolic", "orphan_stream", None, "no_map"),),
    ),
    Case(
        "undrawn_form",
        "undrawn_form",
        make_pdf_undrawn_form,
        (Place("undrawn_form", "orphan_stream", None, "literal"),),
    ),
    Case(
        "undrawn_form_pattern",
        "undrawn_form",
        make_pdf_undrawn_form_pattern,
        (Place("undrawn_form_pattern", "orphan_stream", None, "literal"),),
    ),
    Case("undrawn_form_removed", "undrawn_form", make_pdf_undrawn_form_removed),
    Case(
        "hidden_layer",
        "hidden_layer",
        make_pdf_hidden_layer,
        (
            Place("hidden_layer_text", "page_text", 1, "literal"),
            Place("hidden_layer_path", "image_hidden", 1, "areas"),
        ),
    ),
    Case("hidden_layer_removed", "hidden_layer", make_pdf_hidden_layer_removed),
    Case(
        "font_maps",
        "font_maps",
        make_pdf_font_maps,
        tuple(
            Place(
                slot, "page_text", 1, {"font_maps_winansi": "literal", "font_maps_utf16": "utf16"}.get(slot, "glyphs")
            )
            for slot in FONT_WAYS
        ),
    ),
    Case("font_maps_plain", "font_maps", make_pdf_font_maps_plain),
    Case(
        "font_gap",
        "font_gap",
        make_pdf_font_gap,
        (
            Place("font_gap_names", "page_text", 1, "gap"),
            Place("font_gap_two", "page_text", 2, "gap"),
            Place("font_gap_three", "page_text", 3, "gap"),
            *(Place(slot, "page_text", 4, "gap") for slot in NO_CHARACTER),
            Place("font_gap_zero", "page_text", 5, "gap"),
        ),
    ),
    Case("font_gap_plain", "font_gap", make_pdf_font_gap_plain),
    Case("only_pypdf", "only_pypdf", make_pdf_only_pypdf, (Place("only_pypdf", "page_label", 1, "encrypted"),)),
    Case("only_pypdf_plain", "only_pypdf", make_pdf_only_pypdf_plain),
    Case(
        "only_pdfminer",
        "only_pdfminer",
        make_pdf_only_pdfminer,
        (Place("only_pdfminer", "page_text", 1, "encrypted"),),
    ),
    Case("only_pdfminer_plain", "only_pdfminer", make_pdf_only_pdfminer_plain),
    Case("only_pdfium", "only_pdfium", make_pdf_only_pdfium, (Place("only_pdfium", "page_text", 1, "encrypted"),)),
    Case("only_pdfium_plain", "only_pdfium", make_pdf_only_pdfium_plain),
    Case("only_pixel", "only_pixel", make_pdf_only_pixel, (Place("only_pixel", "image_pixels", 1, "areas"),)),
    Case("only_pixel_plain", "only_pixel", make_pdf_only_pixel_plain),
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
                    "place": row.place,
                    "page": row.page,
                    "form": row.form,
                    "fingerprint": fingerprint(row.marker),
                }
            )
    return json.dumps({"files": list(files.values())}, indent=2) + "\n"


def write_all(outdir: Path) -> list[Made]:
    """Every file of this builder and cases.json beside them."""
    rows = write_pdf_cases(outdir)
    (outdir / "cases.json").write_text(published(rows), encoding="utf-8", newline="\n")
    return rows


USAGE: Final = "usage: make_leak_fixtures.py <outdir>"


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        print(USAGE, file=sys.stderr)
        return 2
    outdir = Path(argv[0])
    write_all(outdir)
    for one in PDF_CASES:
        print(one.name, (outdir / f"{one.name}.pdf").stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
