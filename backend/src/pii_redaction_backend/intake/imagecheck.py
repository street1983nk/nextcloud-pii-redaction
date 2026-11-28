"""Stage B2 of the pre-check for DOCX and ODT: the pixels of every image, from the headers only.

Security model (owner 28.11.2026, quick 261128-st4): the RLIMIT_AS of soffice
(sandbox/profiles.py) is the boundary against decode bombs; whatever slips past
this module ends as render_failed with nothing left behind. This module is the
first line: it measures where that is cheap and the carrier is common, and
refuses with too_large before soffice starts. Nothing is ever decoded.

1. Runs after zipcheck.check_zip and xmlcheck.check_parts (sizes, count,
   ratios, names and encryption hold before a member is read); each member is
   read once, whole, at most ZIP_MAX_MEMBER_BYTES, one at a time. Nested ZIP
   archives are never opened.
2. By bytes, not by name: every member is sniffed by its first bytes, at any
   path, with any extension; equal members count twice.
3. Measured: PNG (acTL frames), JPEG (the first frame header before SOS, any
   SOF variant), GIF (each frame as the larger of screen and descriptor), BMP,
   TIFF (every IFD), WebP (ANMF frames), the DIBs of the EMF and WMF bitmap
   records (any compression, RLE included), EMF+ bitmap headers, data URIs of
   SVG (base64 and percent encoded, nested SVG to MAX_IMAGE_NESTING), the
   office:binary-data of XML parts, gzip members as their content, and PNG,
   JPEG and GIF signatures inside EMF, WMF and SVM. Fonts, EPS, OLE and ZIP
   members count 0.
4. Refused as too_large: an unreadable header of a measured raster format,
   BigTIFF, raster formats without a parser here, more than MAX_EMBEDDED_HITS
   hits in one member, gzip over its cap, nesting deeper than allowed.
5. Left to the cap (T-261128-st4-05): DOS EPS previews, compressed DIBs in
   SVM, PICT, MET, TGA, PCX, bitmaps inside OLE objects, EMF+ continuations.
6. Limits: MAX_PACKAGE_PIXELS per package, MAX_IMAGE_PIXELS per frame; the sum
   stops at the first image over the total.

The PNG, JPEG and GIF parsers are copied from ci/soffice_diag.py (commit
2de7726) and extended, never imported from ci/. Every walk spends a budget
proportional to the member size, so a crafted member costs milliseconds, not
the wall clock of the jail. A refusal carries the word only (T-02-33).
"""

import base64
import binascii
import re
import struct
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from zipfile import BadZipFile, ZipFile

from .limits import (
    MAX_EMBEDDED_HITS,
    MAX_IMAGE_NESTING,
    MAX_IMAGE_PIXELS,
    MAX_PACKAGE_PIXELS,
    ZIP_MALICIOUS_RATIO,
    ZIP_MAX_MEMBER_BYTES,
)
from .verdict import Rejected

__all__ = ["MAX_PACKAGE_PIXELS", "ImageReport", "check_images", "member_pixels", "sniff"]

# What zipfile raises on a member it cannot read (the tuple of zipcheck, copied).
_UNREADABLE: Final = (BadZipFile, NotImplementedError, UnicodeDecodeError, ValueError, EOFError, zlib.error, OSError)
# What a parser may hit on a crafted header; caught inside, the parser answers None.
_BROKEN: Final = (struct.error, IndexError, ValueError, OverflowError)

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
JPEG_SOI: Final = b"\xff\xd8"
JPEG_SCAN_SIGNATURE: Final = b"\xff\xd8\xff"
GIF_SIGNATURES: Final = (b"GIF87a", b"GIF89a")
BMP_SIGNATURE: Final = b"BM"
TIFF_SIGNATURES: Final = (b"II*\x00", b"MM\x00*")
BIGTIFF_SIGNATURES: Final = (b"II+\x00", b"MM\x00+")
RIFF: Final = b"RIFF"
WEBP: Final = b"WEBP"
GZIP_SIGNATURE: Final = b"\x1f\x8b"
EMF_SIGNATURE: Final = b" EMF"  # at offset 40 of EMR_HEADER (MS-EMF 2.3.4.2)
WMF_PLACEABLE: Final = b"\xd7\xcd\xc6\x9a"  # MS-WMF 2.3.2.3
WMF_STANDARD: Final = (b"\x01\x00\x09\x00\x00\x01", b"\x01\x00\x09\x00\x00\x03",
                       b"\x02\x00\x09\x00\x00\x01", b"\x02\x00\x09\x00\x00\x03")  # fmt: skip
SVM_SIGNATURE: Final = b"VCLMTF"
EPS_SIGNATURES: Final = (b"%!PS", b"\xc5\xd0\xd3\xc6")
# Members that hold no image soffice decodes from this package: fonts, nested ZIP, OLE.
OPAQUE_SIGNATURES: Final = (
    b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf", b"wOFF", b"wOF2",
    b"PK\x03\x04", b"PK\x05\x06", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
)  # fmt: skip
# Raster formats without a parser here: their pixels cannot be bounded without decoding.
REFUSED_SIGNATURES: Final = (
    b"8BPS",  # Photoshop
    b"\x00\x00\x00\x0cjP  \r\n\x87\n",  # JPEG 2000 box
    b"\xff\x4f\xff\x51",  # JPEG 2000 codestream
    b"\xff\x0a",  # JPEG XL codestream
    b"\x00\x00\x00\x0cJXL \r\n\x87\n",  # JPEG XL box
    b"qoif",  # QOI
    b"\x59\xa6\x6a\x95",  # Sun raster
    b"/* XPM */",
    b"! XPM2",
)
HEIF_BRANDS: Final = frozenset({b"heic", b"heix", b"mif1", b"avif"})
PNM_DIGITS: Final = b"1234567"
WHITESPACE: Final = b" \t\r\n\x0b\x0c"

# JPEG (ITU T.81 B.1.1.3): frame headers SOF0 to SOF15 without DHT (C4), JPG (C8), DAC (CC);
# markers without a length field: TEM, RST0 to RST7, SOI, EOI.
JPEG_SOF: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
JPEG_STANDALONE: Final = frozenset({0x01, *range(0xD0, 0xDA)})
JPEG_SOS: Final = 0xDA
JPEG_EOI: Final = 0xD9

GIF_EXTENSION: Final = 0x21
GIF_DESCRIPTOR: Final = 0x2C
GIF_TRAILER: Final = 0x3B

TIFF_WIDTH: Final = 256
TIFF_LENGTH: Final = 257
TIFF_SHORT: Final = 3
TIFF_LONG: Final = 4
TIFF_MAX_IFDS: Final = 4096

WEBP_ANIMATION_FLAG: Final = 0x02
VP8_START_CODE: Final = b"\x9d\x01\x2a"
VP8L_SIGNATURE: Final = 0x2F

# MS-EMF 2.3: record types and the record offset of offBmiSrc / offBmiMask in the bitmap
# records of 2.3.1 (ALPHABLEND 0x72, BITBLT 0x4C, MASKBLT 0x4E, PLGBLT 0x4F,
# SETDIBITSTODEVICE 0x50, STRETCHBLT 0x4D, STRETCHDIBITS 0x51, TRANSPARENTBLT 0x74).
EMR_HEADER: Final = 0x01
EMR_EOF: Final = 0x0E
EMR_COMMENT: Final = 0x46
EMF_BMI_OFFSET: Final = {0x4C: 84, 0x4D: 84, 0x4E: 84, 0x4F: 96, 0x50: 48, 0x51: 48, 0x72: 84, 0x74: 84}
EMF_MASK_OFFSET: Final = {0x4E: 112, 0x4F: 124}
EMF_PLUS: Final = b"EMF+"
# MS-EMFPLUS: EmfPlusObject (2.3.5.1), ObjectType Image (5), continuation bit, ImageDataType Bitmap (1).
EMF_PLUS_OBJECT: Final = 0x4008
EMF_PLUS_IMAGE: Final = 5
EMF_PLUS_CONTINUED: Final = 0x8000
EMF_PLUS_BITMAP: Final = 1

# MS-WMF 2.3.1: record offset of the DIB (META_STRETCHDIB, META_DIBSTRETCHBLT,
# META_DIBBITBLT, META_SETDIBTODEV) and the size in words of the variants without a bitmap.
META_EOF: Final = 0x0000
WMF_DIB_OFFSET: Final = {0x0F43: 28, 0x0B41: 26, 0x0940: 22, 0x0D33: 24}
WMF_NO_BITMAP_WORDS: Final = {0x0940: 12, 0x0B41: 14}
WMF_PLACEABLE_SIZE: Final = 22
WMF_HEADER_WORDS: Final = 9
WMF_MIN_RECORD_WORDS: Final = 3

# DIB headers: BITMAPCOREHEADER (12 bytes) and BITMAPINFOHEADER (40 bytes or more).
DIB_CORE: Final = 12
DIB_INFO: Final = 40

# A walk may take one step per BYTES_PER_STEP bytes of the member, plus a floor: a real
# image needs far fewer (a PNG chunk is 12 bytes at least, a GIF sub-block up to 256).
BYTES_PER_STEP: Final = 2
BUDGET_FLOOR: Final = 100_000

# The svg start tag with an optional prefix; data URIs of images; ODF inline images.
_SVG_TAG: Final = re.compile(r"<(?:[A-Za-z_][\w.\-]*:)?svg[\s/>]")
_DATA_URI: Final = re.compile(r"data:image/([\w.+\-]+)((?:;[\w.+\-=]*)*),([^\"'()<>]*)", re.IGNORECASE)
_BINARY_DATA: Final = re.compile(r"<(?:[\w.\-]+:)?binary-data\b[^<>]*>([^<]*)<")
_PERCENT: Final = re.compile(rb"%([0-9A-Fa-f]{2})")

RASTER: Final = frozenset({"png", "jpeg", "gif", "bmp", "tiff", "webp"})
# What a data URI may carry: an image this module measures.
URI_KINDS: Final = RASTER | {"emf", "wmf", "svg"}

Buffer = bytes | memoryview
# (largest frame, all frames) in pixels.
Frames = tuple[int, int]


@dataclass(frozen=True, slots=True)
class ImageReport:
    images: int
    pixels: int


def _too_large() -> Rejected:
    return Rejected("too_large")


class _Tally:
    """Images and pixels so far; over a limit is too_large at once."""

    __slots__ = ("images", "pixels")

    def __init__(self) -> None:
        self.images = 0
        self.pixels = 0

    def add(self, largest: int, total: int) -> None:
        if largest > MAX_IMAGE_PIXELS:
            raise _too_large()
        self.images += 1
        self.pixels += total
        if self.pixels > MAX_PACKAGE_PIXELS:
            raise _too_large()


class _Budget:
    """Steps a member's walks may take; spent, the member is too_large."""

    __slots__ = ("left",)

    def __init__(self, size: int) -> None:
        self.left = BUDGET_FLOOR + size // BYTES_PER_STEP

    def take(self) -> None:
        self.left -= 1
        if self.left < 0:
            raise _too_large()


def _starts(data: Buffer, at: int, signature: bytes) -> bool:
    return bytes(data[at : at + len(signature)]) == signature


def _starts_any(data: Buffer, signatures: tuple[bytes, ...]) -> bool:
    return any(_starts(data, 0, signature) for signature in signatures)


def sniff(data: Buffer) -> tuple[str, str]:
    """The kind of a member by its first bytes, binary signatures first; only a member without one
    that decodes as text (strict UTF-8, or UTF-16 behind its BOM) is svg, xml or other. The decoded
    text comes back for svg and xml, else an empty string."""
    kind = _sniff_binary(bytes(data[:64]))
    if kind is not None:
        return kind, ""
    text = _text(data)
    if text is None:
        return "other", ""
    if _SVG_TAG.search(text):
        return "svg", text
    return ("xml", text) if text.lstrip().startswith("<") else ("other", "")


def _sniff_binary(head: bytes) -> str | None:
    raster = (
        ("png", (PNG_SIGNATURE,)),
        ("jpeg", (JPEG_SOI,)),
        ("gif", GIF_SIGNATURES),
        ("bmp", (BMP_SIGNATURE,)),
        ("tiff", TIFF_SIGNATURES),
    )
    for kind, signatures in raster:
        if head.startswith(signatures):
            return kind
    if head.startswith(RIFF) and head[8:12] == WEBP:
        return "webp"
    if head.startswith((*BIGTIFF_SIGNATURES, *REFUSED_SIGNATURES)) or _refused_raster(head):
        return "refused"
    if len(head) >= 44 and head[:4] == struct.pack("<I", EMR_HEADER) and head[40:44] == EMF_SIGNATURE:
        return "emf"
    if head.startswith((WMF_PLACEABLE, *WMF_STANDARD)):
        return "wmf"
    if head.startswith(SVM_SIGNATURE):
        return "svm"
    if head.startswith(EPS_SIGNATURES):
        return "eps"
    if head.startswith(GZIP_SIGNATURE):
        return "gzip"
    if head.startswith(OPAQUE_SIGNATURES):
        return "opaque"
    return None


def _refused_raster(head: bytes) -> bool:
    if head[4:8] == b"ftyp" and head[8:12] in HEIF_BRANDS:
        return True
    if len(head) >= 3 and head[0:1] == b"P" and head[1] in PNM_DIGITS and head[2] in WHITESPACE:
        return True
    return head.startswith(b"#define ") and b"_width" in head


def _text(data: Buffer) -> str | None:
    raw = bytes(data)
    codec = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        return raw.decode(codec)
    except UnicodeDecodeError:
        return None


# Raster parsers: (largest frame, all frames) or None, never an exception but the budget.


def _area(width: int, height: int) -> int | None:
    return width * height if width > 0 and height > 0 else None


def _png(data: Buffer, budget: _Budget) -> Frames | None:
    # Signature (8), IHDR length (4) = 13, type (4), width (4), height (4); chunks until IDAT.
    if len(data) < 33 or not _starts(data, 0, PNG_SIGNATURE) or not _starts(data, 12, b"IHDR"):
        return None
    length, width, height = struct.unpack_from(">I4xII", data, 8)
    area = _area(width, height)
    if length != 13 or area is None:
        return None
    position, frames = 33, 1
    while position + 8 <= len(data):
        budget.take()
        (length,) = struct.unpack_from(">I", data, position)
        kind = bytes(data[position + 4 : position + 8])
        if kind == b"IDAT":
            return area, area * frames
        if kind == b"IEND":
            return None
        if kind == b"acTL" and length >= 8 and position + 16 <= len(data):
            frames = max(struct.unpack_from(">I", data, position + 8)[0], 1)
        position += 12 + length
    return None


def _jpeg(data: Buffer, budget: _Budget) -> Frames | None:
    if not _starts(data, 0, JPEG_SOI):
        return None
    position = 2
    while position < len(data):
        budget.take()
        if data[position] != 0xFF:
            return None
        # Fill bytes: any number of 0xFF in front of a marker.
        while position < len(data) and data[position] == 0xFF:
            budget.take()
            position += 1
        if position >= len(data):
            return None
        marker = data[position]
        position += 1
        if marker in JPEG_STANDALONE:
            if marker == JPEG_EOI:
                return None
            continue
        if position + 2 > len(data):
            return None
        (length,) = struct.unpack_from(">H", data, position)
        if length < 2 or position + length > len(data):
            return None
        if marker in JPEG_SOF:
            # Length (2), precision (1), height (2), width (2): the first frame header counts.
            if length < 7:
                return None
            height, width = struct.unpack_from(">HH", data, position + 3)
            area = _area(width, height)
            return None if area is None else (area, area)
        if marker == JPEG_SOS:
            return None
        position += length
    return None


def _gif_blocks(data: Buffer, position: int, budget: _Budget) -> int | None:
    """Skip data sub-blocks up to and over the terminator; None past the end."""
    while True:
        budget.take()
        if position >= len(data):
            return None
        size = data[position]
        position += 1
        if size == 0:
            return position
        position += size


def _gif(data: Buffer, budget: _Budget) -> Frames | None:
    if len(data) < 13 or not _starts_any(data, GIF_SIGNATURES):
        return None
    screen_width, screen_height, packed = struct.unpack_from("<HHB", data, 6)
    screen = screen_width * screen_height
    position: int | None = 13 + (3 << ((packed & 7) + 1) if packed & 0x80 else 0)
    largest = total = frames = 0
    while position is not None and position < len(data):
        budget.take()
        block = data[position]
        if block == GIF_TRAILER:
            break
        if block == GIF_EXTENSION:
            position = _gif_blocks(data, position + 2, budget)
        elif block == GIF_DESCRIPTOR:
            if position + 10 > len(data):
                return None
            width, height, flags = struct.unpack_from("<HHB", data, position + 5)
            if _area(width, height) is None:
                return None
            position += 10 + (3 << ((flags & 7) + 1) if flags & 0x80 else 0)
            position = _gif_blocks(data, position + 1, budget)  # LZW minimum code size, then the data
            # LibreOffice composes every frame onto a canvas that holds the frame.
            frame = max(screen, width * height)
            largest, total, frames = max(largest, frame), total + frame, frames + 1
        else:
            return None
    if position is None:
        return None
    if frames == 0:
        return None if screen == 0 else (screen, screen)
    return largest, total


def _bmp(data: Buffer, _budget: _Budget) -> Frames | None:
    # File header (14), DIB header size (4), then width and height.
    if len(data) < 26 or not _starts(data, 0, BMP_SIGNATURE):
        return None
    area = _dib(data, 14, len(data))
    return None if area is None else (area, area)


def _tiff(data: Buffer, budget: _Budget) -> Frames | None:
    order = "<" if _starts(data, 0, TIFF_SIGNATURES[0]) else ">" if _starts(data, 0, TIFF_SIGNATURES[1]) else None
    if order is None or len(data) < 8:
        return None
    (offset,) = struct.unpack_from(order + "I", data, 4)
    seen: set[int] = set()
    largest = total = 0
    while offset:
        if offset in seen or len(seen) >= TIFF_MAX_IFDS or offset + 2 > len(data):
            return None
        seen.add(offset)
        (count,) = struct.unpack_from(order + "H", data, offset)
        end = offset + 2 + 12 * count
        if end + 4 > len(data):
            return None
        size = {TIFF_WIDTH: 0, TIFF_LENGTH: 0}
        for entry in range(offset + 2, end, 12):
            budget.take()
            tag, kind = struct.unpack_from(order + "HH", data, entry)
            if tag in size:
                if kind == TIFF_SHORT:
                    size[tag] = struct.unpack_from(order + "H", data, entry + 8)[0]
                elif kind == TIFF_LONG:
                    size[tag] = struct.unpack_from(order + "I", data, entry + 8)[0]
                else:
                    return None
        area = _area(size[TIFF_WIDTH], size[TIFF_LENGTH])
        if area is None:
            return None
        largest, total = max(largest, area), total + area
        (offset,) = struct.unpack_from(order + "I", data, end)
    return (largest, total) if seen else None


def _webp(data: Buffer, budget: _Budget) -> Frames | None:
    if len(data) < 30 or not _starts(data, 0, RIFF) or not _starts(data, 8, WEBP):
        return None
    chunk = bytes(data[12:16])
    if chunk == b"VP8 ":
        if not _starts(data, 23, VP8_START_CODE):
            return None
        width, height = struct.unpack_from("<HH", data, 26)
        area = _area(width & 0x3FFF, height & 0x3FFF)
        return None if area is None else (area, area)
    if chunk == b"VP8L":
        if data[20] != VP8L_SIGNATURE:
            return None
        b0, b1, b2, b3 = data[21], data[22], data[23], data[24]
        width = 1 + (b0 | (b1 & 0x3F) << 8)
        height = 1 + ((b1 >> 6) | b2 << 2 | (b3 & 0x0F) << 10)
        return width * height, width * height
    if chunk != b"VP8X":
        return None
    flags = data[20]
    width = 1 + int.from_bytes(data[24:27], "little")
    height = 1 + int.from_bytes(data[27:30], "little")
    frames = 1
    if flags & WEBP_ANIMATION_FLAG:
        frames, position = 0, 12
        while position + 8 <= len(data):
            budget.take()
            (size,) = struct.unpack_from("<I", data, position + 4)
            if _starts(data, position, b"ANMF"):
                frames += 1
            position += 8 + size + (size & 1)
        frames = max(frames, 1)
    return width * height, width * height * frames


_RASTER_PARSERS: Final[dict[str, Callable[[Buffer, _Budget], Frames | None]]] = {
    "png": _png,
    "jpeg": _jpeg,
    "gif": _gif,
    "bmp": _bmp,
    "tiff": _tiff,
    "webp": _webp,
}


def _parse(kind: str, data: Buffer, budget: _Budget) -> Frames | None:
    try:
        return _RASTER_PARSERS[kind](data, budget)
    except _BROKEN:
        return None


# Metafiles: the DIBs of the bitmap records; a broken record ends the walk and keeps the count.


def _dib(data: Buffer, at: int, end: int) -> int | None:
    """width x |height| of a BITMAPCOREHEADER or BITMAPINFOHEADER at ``at``, whatever the compression."""
    try:
        if at < 0 or at + 4 > end:
            return None
        (size,) = struct.unpack_from("<I", data, at)
        if size == DIB_CORE and at + 8 <= end:
            width, height = struct.unpack_from("<HH", data, at + 4)
        elif size >= DIB_INFO and at + 12 <= end:
            width, height = struct.unpack_from("<ii", data, at + 4)
            height = abs(height)
        else:
            return None
        return _area(width, height)
    except _BROKEN:
        return None


def _emf(data: Buffer, tally: _Tally, budget: _Budget) -> None:
    position = 0
    while position + 8 <= len(data):
        budget.take()
        kind, size = struct.unpack_from("<II", data, position)
        if size < 8 or size % 4 or position + size > len(data) or kind == EMR_EOF:
            return
        end = position + size
        if kind in EMF_BMI_OFFSET:
            for field in (EMF_BMI_OFFSET[kind], EMF_MASK_OFFSET.get(kind)):
                if field is None or field + 8 > size:
                    continue
                offset, length = struct.unpack_from("<II", data, position + field)
                area = _dib(data, position + offset, end) if offset and length else None
                if area is not None:
                    tally.add(area, area)
        elif kind == EMR_COMMENT and size >= 16 and _starts(data, position + 12, EMF_PLUS):
            (data_size,) = struct.unpack_from("<I", data, position + 8)
            _emf_plus(data, position + 16, min(end, position + 12 + data_size), tally, budget)
        position = end


def _emf_plus(data: Buffer, position: int, end: int, tally: _Tally, budget: _Budget) -> None:
    while position + 12 <= end:
        budget.take()
        kind, flags, size = struct.unpack_from("<HHI", data, position)
        if size < 12 or size % 4 or position + size > end:
            return
        image = (flags >> 8) & 0x7F == EMF_PLUS_IMAGE and not flags & EMF_PLUS_CONTINUED
        if kind == EMF_PLUS_OBJECT and image and size >= 12 + 16:
            # EmfPlusImage: Version, Type; EmfPlusBitmap: Width, Height, ...
            _version, image_type, width, height = struct.unpack_from("<IIii", data, position + 12)
            area = _area(width, height) if image_type == EMF_PLUS_BITMAP else None
            if area is not None:
                tally.add(area, area)
        position += size


def _wmf(data: Buffer, tally: _Tally, budget: _Budget) -> None:
    base = WMF_PLACEABLE_SIZE if _starts(data, 0, WMF_PLACEABLE) else 0
    if base + 18 > len(data):
        return
    (header_words,) = struct.unpack_from("<H", data, base + 2)
    if header_words != WMF_HEADER_WORDS:
        return
    position = base + 2 * header_words
    while position + 6 <= len(data):
        budget.take()
        words, function = struct.unpack_from("<IH", data, position)
        size = 2 * words
        if words < WMF_MIN_RECORD_WORDS or position + size > len(data) or function == META_EOF:
            return
        if function in WMF_DIB_OFFSET and WMF_NO_BITMAP_WORDS.get(function) != words:
            area = _dib(data, position + WMF_DIB_OFFSET[function], position + size)
            if area is not None:
                tally.add(area, area)
        position += size


def _embedded(data: Buffer, tally: _Tally, budget: _Budget) -> None:
    """PNG, JPEG and GIF signatures inside a metafile; counted when they parse, ignored when not."""
    raw = bytes(data)
    view = memoryview(raw)
    hits = 0
    for kind, signature in (("png", PNG_SIGNATURE), ("jpeg", JPEG_SCAN_SIGNATURE), ("gif", b"GIF87a"),
                            ("gif", b"GIF89a")):  # fmt: skip
        at = raw.find(signature)
        while at >= 0:
            hits += 1
            if hits > MAX_EMBEDDED_HITS:
                raise _too_large()
            frames = _parse(kind, view[at:], budget)
            if frames is not None:
                tally.add(*frames)
            at = raw.find(signature, at + 1)


# Gzip, SVG and XML.


def _gunzip(data: Buffer) -> bytes:
    """The content of one gzip member, capped by size and ratio; anything odd is too_large."""
    cap = min(ZIP_MAX_MEMBER_BYTES, ZIP_MALICIOUS_RATIO * len(data))
    stream = zlib.decompressobj(wbits=31)
    try:
        out = stream.decompress(bytes(data), cap + 1)
    except zlib.error:
        raise _too_large() from None
    if len(out) > cap or not stream.eof or stream.unused_data or out.startswith(GZIP_SIGNATURE):
        raise _too_large()
    return out


def _decode_base64(text: str) -> bytes:
    try:
        return base64.b64decode("".join(text.split()), validate=True)
    except (binascii.Error, ValueError):
        raise _too_large() from None


def _decode_percent(text: str) -> bytes:
    """RFC 3986 percent decoding as urllib.parse.unquote_to_bytes does it (a bare % stays); urllib
    itself stays out of the package, only nc.py may import it (tests/test_boundary.py)."""
    return _PERCENT.sub(lambda match: bytes((int(match.group(1), 16),)), text.encode("utf-8"))


def _svg(text: str, depth: int, tally: _Tally) -> None:
    if depth > MAX_IMAGE_NESTING:
        raise _too_large()
    for hits, match in enumerate(_DATA_URI.finditer(text), start=1):
        if hits > MAX_EMBEDDED_HITS:
            raise _too_large()
        mime, params, payload = match.group(1).lower(), match.group(2).lower(), match.group(3)
        encoded = "base64" in params.split(";")
        raw = _decode_base64(payload) if encoded else _decode_percent(payload)
        kind = _measure(raw, depth + 1, tally)
        if kind not in URI_KINDS or (mime == "svg+xml") != (kind == "svg"):
            raise _too_large()


def _binary_data(text: str, depth: int, tally: _Tally) -> None:
    for hits, match in enumerate(_BINARY_DATA.finditer(text), start=1):
        if hits > MAX_EMBEDDED_HITS:
            raise _too_large()
        _measure(_decode_base64(match.group(1)), depth + 1, tally)


def _measure(data: Buffer, depth: int, tally: _Tally) -> str:
    """Count one member (or payload) into the tally; its kind comes back."""
    budget = _Budget(len(data))
    kind, text = sniff(data)
    if kind in RASTER:
        frames = _parse(kind, data, budget)
        if frames is None:
            raise _too_large()
        tally.add(*frames)
    elif kind == "refused":
        raise _too_large()
    elif kind in ("emf", "wmf", "svm"):
        try:
            if kind == "emf":
                _emf(data, tally, budget)
            elif kind == "wmf":
                _wmf(data, tally, budget)
        except _BROKEN:
            pass  # a broken metafile keeps what was counted
        _embedded(data, tally, budget)
    elif kind == "gzip":
        return _measure(_gunzip(data), depth, tally)
    elif kind == "svg":
        _svg(text, depth, tally)
    elif kind == "xml":
        _binary_data(text, depth, tally)
    return kind


def member_pixels(data: bytes, depth: int = 0) -> int:
    """The pixels of one member; raises Rejected("too_large") over a limit or on an unreadable image."""
    tally = _Tally()
    _measure(data, depth, tally)
    return tally.pixels


def check_images(path: Path) -> ImageReport:
    """Every member of a package that passed check_zip, measured by its bytes; Rejected over a limit."""
    tally = _Tally()
    try:
        with ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                if info.file_size > ZIP_MAX_MEMBER_BYTES:
                    raise _too_large()
                with archive.open(info) as stream:
                    data = stream.read(ZIP_MAX_MEMBER_BYTES + 1)
                if len(data) > ZIP_MAX_MEMBER_BYTES:
                    raise _too_large()
                _measure(data, 0, tally)
    except _UNREADABLE:
        raise Rejected("damaged") from None
    return ImageReport(images=tally.images, pixels=tally.pixels)
