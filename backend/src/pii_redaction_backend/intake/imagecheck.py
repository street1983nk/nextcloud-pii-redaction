"""Stage B2 of the pre-check for DOCX and ODT: the pixels of the raster members, from the headers only.

Security model (owner 28.11.2026, quick 261128-st4; narrowed by the owner on 29.11.2026, quick
261128-v47): the RLIMIT_AS of soffice (sandbox/profiles.py, 2304 MiB) is the boundary against
decode bombs; whatever passes this module ends as render_failed with nothing left behind, never as
an outage. This module is a narrow first line in front of it: a clear too_large where the count is
exact and cheap, for raster images stored as package members, the carrier of the measured bomb
(1800107_pdf.odt: 144 PNG members, 945,375,721 pixels). It never crashes, never hangs, never
decodes pixel data and never descends into a member; it inflates the first SNIFF_BYTES of every
member and raster members up to their declared size (at most ZIP_MAX_MEMBER_BYTES).

1. Runs after zipcheck.check_zip and xmlcheck.check_parts (sizes, count, ratios, names and
   encryption hold before a member is read). Each member is opened and its first SNIFF_BYTES bytes
   are sniffed; only a raster signature leads to reading the member in blocks of READ_BLOCK up to
   its declared file_size (bounded by ZIP_MAX_MEMBER_BYTES first), so inflating stops there too;
   zipfile checks the CRC over those bytes: a member shorter than declared or with a wrong CRC is
   damaged, a CRC forged over the declared bytes passes with those bytes, and the copy sanitize
   writes holds only them (quick 261129-82f). Every other member is closed after those bytes and
   counts 0.
2. By bytes, not by name: at any path, with any extension; equal members count twice.
3. Measured: PNG and APNG (an animated PNG is walked past the first IDAT to IEND and counts its
   area x (the larger of the largest acTL num_frames and the fcTL count, plus the default image when
   no fcTL comes before the first IDAT); a PNG without acTL stops at the first IDAT), JPEG (the
   first frame header libjpeg get_sof accepts, any SOF variant, markers found like libjpeg
   next_marker; APPn and COM with a bogus length below 2 are passed over like libjpeg
   skip_variable, any other marker with such a length ends the walk), GIF (each frame as the larger
   of screen and descriptor), BMP (a DIB header size of 12 or 16 and more, read by its size field as
   LibreOffice dibtools does (no upper bound, it seeks to start + size), within the member, with
   planes 1 and a known bit count; an OS/2 "BA" bitmap array by its first bitmap), TIFF (every IFD;
   a second ImageWidth or ImageLength in one IFD is unreadable, libtiff keeps the first), WebP (ANMF
   frames).
4. Words (quick 261129-74c). Damaged: a strong signature (PNG 8 bytes, GIF87a/GIF89a,
   RIFF....WEBP, TIFF II*\\0 / MM\\0*) whose header cannot be read (cut, no IDAT, IEND first, zero
   size, IFD cycle, duplicate size tag, unknown size type, broken VP8 start code, a 0x0 frame or an
   unknown block before the first GIF frame): the image is broken, not big. Random bytes hit a
   strong signature with at most 2^-32, so only a real or a crafted image gets there. Too_large:
   the pixel limits, a member over ZIP_MAX_MEMBER_BYTES, a spent step budget, more than
   GIF_MAX_FRAMES frames or extensions, more than TIFF_MAX_IFDS IFDs; work limits with the meaning
   the runner gives the pre-check wall clock and RLIMIT_CPU. Weak signatures (JPEG FF D8 FF, BMP "BM"
   and "BA") never say damaged: an unreadable header counts 0, since an obfuscated DOCX font (.odttf,
   first 32 bytes XORed) hits FF D8 FF with 2^-24 and BM or BA with 2^-16 and must pass; a header
   that parses counts with the limits, and a spent budget is too_large (it needs thousands of well
   formed segments, which random bytes do not build: a random marker ends the walk within a few).
5. Refused as too_large: BigTIFF, and raster formats without a parser here whose signature has 4
   bytes or more (PSD, JPEG 2000 box and codestream, JPEG XL box, QOI, Sun raster, HEIF and AVIF
   by every brand, XPM, XPM2). They are not broken, so damaged would be false; their pixels cannot
   be bounded without decoding, the too_large meaning of point 4; unsupported_format names the type
   of the whole file and would mislead on a DOCX. They are rare in office documents.
6. Left to the cap (count 0; RLIMIT_AS ends them as render_failed at worst): SVG and SVGZ (data
   URIs), office:binary-data and any other text member, gzip members, EMF, WMF, EMF+, SVM, EPS,
   PICT, MET, TGA, PCX, PDF members, OLE objects and nested ZIPs, the raster formats without a
   parser whose signature is weak (JPEG XL codestream FF 0A, PNM, XBM), and JPEG or BMP whose
   header this walk cannot read.
7. Damaged: a zipfile error on what is read. A broken deflate stream or a CRC error past the first
   bytes of a member that is not read whole is not seen here (changed in quick 261128-v47); zipcheck
   does not inflate members, xmlcheck reads every .xml and .rels part whole, and sanitize reads
   every member whole to write the copy, so such a package ends damaged in the sanitize child.
8. Linear walks, header only: PNG chunks, JPEG segments, TIFF entries and WebP chunks are one step
   each, at most STEP_FLOOR + len(member) // BYTES_PER_STEP; the walk of an animated PNG past its
   first IDAT has its own allowance of STEP_FLOOR + len(member) // APNG_BYTES_PER_STEP; spent, the
   member is too_large for every kind. The JPEG walk finds the next marker (an FF followed by a
   byte other than 00 and FF) with one regex search and checks the bytes it passed with a second
   one; both only move forward, so fill and junk cost no step. More than JPEG_MAX_SKIPS runs of
   passed junk end the walk with None, as LibreOffice jpegc.cxx gives up after more than 1000
   libjpeg warnings. GIF counts its frames and extension blocks (each at most GIF_MAX_FRAMES) and
   bounds its short sub-blocks; a 0x0 frame after counted frames is skipped and the walk counts on
   (it can only overcount). TIFF reads at most TIFF_MAX_IFDS IFDs and detects cycles. Pixels are
   int products; nothing is allocated by a declared size.
9. Limits: MAX_PACKAGE_PIXELS per package, MAX_IMAGE_PIXELS per frame; the sum stops at the first
   image over the total.

The PNG, JPEG and GIF parsers are copied from ci/soffice_diag.py (commit 2de7726) and extended,
never imported from ci/. A refusal carries the word only (T-02-33).
"""

import re
import struct
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from zipfile import BadZipFile, ZipFile

from .limits import MAX_IMAGE_PIXELS, MAX_PACKAGE_PIXELS, ZIP_MAX_MEMBER_BYTES
from .verdict import Rejected

__all__ = ["MAX_PACKAGE_PIXELS", "ImageReport", "check_images", "member_pixels", "sniff"]

# What zipfile raises on a member it cannot read (the tuple of zipcheck, copied).
_UNREADABLE: Final = (BadZipFile, NotImplementedError, UnicodeDecodeError, ValueError, EOFError, zlib.error, OSError)

# The first bytes of a member that decide whether it is read up to its declared size.
SNIFF_BYTES: Final = 64
# The most a raster member is inflated by one read (the value of sanitize.READ_BLOCK; sanitize
# imports this module, so it is not imported from there).
READ_BLOCK: Final = 64 * 1024

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
JPEG_SOI: Final = b"\xff\xd8"
JPEG_SIGNATURE: Final = b"\xff\xd8\xff"  # as GraphicFormatDetector checkJPG
GIF_SIGNATURES: Final = (b"GIF87a", b"GIF89a")
BMP_SIGNATURE: Final = b"BM"
OS2_ARRAY: Final = b"BA"  # OS/2 bitmap array; LibreOffice dibtools reads its first bitmap
TIFF_SIGNATURES: Final = (b"II*\x00", b"MM\x00*")
BIGTIFF_SIGNATURES: Final = (b"II+\x00", b"MM\x00+")
RIFF: Final = b"RIFF"
WEBP: Final = b"WEBP"
# Raster formats without a parser here and a signature of 4 bytes or more: refused.
REFUSED_SIGNATURES: Final = (
    b"8BPS",  # Photoshop
    b"\x00\x00\x00\x0cjP  \r\n\x87\n",  # JPEG 2000 box
    b"\xff\x4f\xff\x51",  # JPEG 2000 codestream
    b"\x00\x00\x00\x0cJXL \r\n\x87\n",  # JPEG XL box
    b"qoif",  # QOI
    b"\x59\xa6\x6a\x95",  # Sun raster
    b"/* XPM */",
    b"! XPM2",
)
HEIF_BRANDS: Final = frozenset(
    {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"mif2", b"msf1", b"avif", b"avis"}
)

# Strong signatures: an unreadable header is damaged; weak ones count it 0 (quick 261129-74c).
STRONG: Final = frozenset({"png", "gif", "tiff", "webp"})

# JPEG (ITU T.81 B.1.1.3): frame headers SOF0 to SOF15 without DHT (C4), JPG (C8), DAC (CC);
# markers without a length field: TEM, RST0 to RST7, SOI, EOI. Fill bytes: any run of 0xFF.
JPEG_SOF: Final = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
JPEG_STANDALONE: Final = frozenset({0x01, *range(0xD0, 0xDA)})
JPEG_SOS: Final = 0xDA
JPEG_EOI: Final = 0xD9
# APPn and COM: libjpeg skip_variable (and save_marker) skip a bogus length below 2 after the 2
# length bytes (review 261129-74c HIGH-1); get_dqt, get_dht, get_sos and get_sof end with
# JERR_BAD_LENGTH.
JPEG_VARIABLE: Final = frozenset({*range(0xE0, 0xF0), 0xFE})
# libjpeg get_sof: length 8 + 3 x Nf (JERR_BAD_LENGTH), 1 <= Nf <= MAX_COMPONENTS (JERR_COMPONENT_COUNT).
JPEG_SOF_FIXED: Final = 8
JPEG_MAX_COMPONENTS: Final = 10
# LibreOffice jpegc.cxx ends the import after more than 1000 libjpeg warnings; next_marker warns once
# (JWRN_EXTRANEOUS_DATA) per marker with passed junk.
JPEG_MAX_SKIPS: Final = 1000
# libjpeg next_marker: a marker is an FF followed by a byte other than 00 (stuffing) and FF (fill).
# The lookbehind tests one byte per position, so a long fill run stays linear.
_JPEG_MARKER: Final = re.compile(rb"(?<=\xff)[^\x00\xff]")
_JPEG_NOT_FF: Final = re.compile(rb"[^\xff]")

GIF_EXTENSION: Final = 0x21
GIF_DESCRIPTOR: Final = 0x2C
GIF_TRAILER: Final = 0x3B
GIF_FULL_SUB_BLOCK: Final = 255
# LibreOffice composes a bitmap per frame; a GIF with more frames is not an office image.
GIF_MAX_FRAMES: Final = 65_536

# BITMAPCOREHEADER (12, u16 sizes) and every info header of 16 bytes or more (i32 sizes; OS/2 2.x
# may stop after 16): a DIB header size of 12 or 16 and more, read by its size field as LibreOffice
# dibtools does (no upper bound, it seeks to start + size; review 261129-74c HIGH-2). Planes 1, a
# known bit count and a size within the member make the header plausible: random "BM" or "BA"
# bytes in a 64 KiB font pass it with about 2^-45.
DIB_CORE: Final = 12
DIB_MIN: Final = 16
DIB_BIT_COUNTS: Final = frozenset({0, 1, 2, 4, 8, 16, 24, 32})
BMP_FILE_HEADER: Final = 14
OS2_ARRAY_HEADER: Final = 14

TIFF_WIDTH: Final = 256
TIFF_LENGTH: Final = 257
TIFF_SHORT: Final = 3
TIFF_LONG: Final = 4
TIFF_MAX_IFDS: Final = 4096

WEBP_ANIMATION_FLAG: Final = 0x02
VP8_START_CODE: Final = b"\x9d\x01\x2a"
VP8L_SIGNATURE: Final = 0x2F

# A walk takes at most STEP_FLOOR + len(member) // BYTES_PER_STEP structure steps; a real image
# needs far fewer (a PNG walk without acTL stops at the first IDAT, a JPEG walk at the first SOF).
STEP_FLOOR: Final = 4096
BYTES_PER_STEP: Final = 64
# The walk of an animated PNG past its first IDAT (review 261129-74c LOW-2): a real frame takes at
# least an fcTL (38 bytes) and an fdAT (26 bytes or more), two chunks per 64 bytes.
APNG_BYTES_PER_STEP: Final = 32

# (largest frame, all frames) in pixels.
Frames = tuple[int, int]


@dataclass(frozen=True, slots=True)
class ImageReport:
    images: int
    pixels: int


def _too_large() -> Rejected:
    return Rejected("too_large")


class _Spent(Exception):
    """A work limit of a walk is reached (steps, GIF frames or extensions, TIFF IFDs); _parse turns
    it into too_large. Never leaves the module."""


# What a parser may hit on a crafted header; caught inside, the parser answers None.
_BROKEN: Final = (struct.error, IndexError, ValueError, OverflowError)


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


class _Steps:
    """Structure steps a member's walk may take; spent, the member is too_large."""

    __slots__ = ("left",)

    def __init__(self, size: int, per_step: int = BYTES_PER_STEP) -> None:
        self.left = STEP_FLOOR + size // per_step

    def take(self) -> None:
        self.left -= 1
        if self.left < 0:
            raise _Spent


_KINDS: Final = (
    ("png", (PNG_SIGNATURE,)),
    ("gif", GIF_SIGNATURES),
    ("tiff", TIFF_SIGNATURES),
    ("refused", (*BIGTIFF_SIGNATURES, *REFUSED_SIGNATURES)),
    ("jpeg", (JPEG_SIGNATURE,)),
    ("bmp", (BMP_SIGNATURE, OS2_ARRAY)),
)


def sniff(data: bytes) -> str:
    """The kind of a member by its first SNIFF_BYTES bytes: png, jpeg, gif, bmp, tiff, webp, refused
    (a raster format without a parser and a strong signature) or other (left to the cap)."""
    head = bytes(data[:SNIFF_BYTES])
    if head.startswith(RIFF) and head[8:12] == WEBP:
        return "webp"
    if head[4:8] == b"ftyp" and head[8:12] in HEIF_BRANDS:
        return "refused"
    for kind, signatures in _KINDS:
        if head.startswith(signatures):
            return kind
    return "other"


# Raster parsers: (largest frame, all frames) or None, never an exception.


def _area(width: int, height: int) -> int | None:
    return width * height if width > 0 and height > 0 else None


def _png(data: bytes, steps: _Steps) -> Frames | None:
    # Signature (8), IHDR length (4) = 13, type (4), width (4), height (4); chunks until IDAT.
    if len(data) < 33 or not data.startswith(PNG_SIGNATURE) or data[12:16] != b"IHDR":
        return None
    length, width, height = struct.unpack_from(">I4xII", data, 8)
    area = _area(width, height)
    if length != 13 or area is None:
        return None
    position, frames, fctl, animated, default_is_frame, past_idat = 33, 1, 0, False, False, False
    while position + 8 <= len(data):
        steps.take()
        (length,) = struct.unpack_from(">I", data, position)
        kind = data[position + 4 : position + 8]
        if kind == b"IDAT" and not past_idat:
            if not animated:
                return area, area
            # An animated PNG is walked on to IEND with its own allowance, counting the fcTL frames
            # it holds (review 261129-74c LOW-2).
            past_idat, steps = True, _Steps(len(data), APNG_BYTES_PER_STEP)
        elif kind == b"IEND":
            if not past_idat:
                return None
            break
        elif kind == b"acTL" and length >= 8 and position + 16 <= len(data):
            # libpng keeps the first acTL; the largest of all never lowers the count.
            frames, animated = max(frames, struct.unpack_from(">I", data, position + 8)[0]), True
        elif kind == b"fcTL" and animated:
            fctl += 1
            default_is_frame = default_is_frame or not past_idat
        position += 12 + length
    if not past_idat:
        return None
    # APNG 1.0: without an fcTL before the first IDAT the default image is decoded besides the
    # frames of the animation. The end of the data or a chunk past it keeps the frames counted.
    extra = 0 if default_is_frame else 1
    return area, area * (max(frames, fctl) + extra)


def _jpeg(data: bytes, steps: _Steps) -> Frames | None:
    if not data.startswith(JPEG_SOI):
        return None
    position, skips = 2, 0
    while position < len(data):
        steps.take()
        # libjpeg next_marker: bytes up to an FF are discarded, then FF fill, then the marker; FF 00
        # is discarded too. The marker byte sits at position + 1 or later, so the lookbehind never
        # looks in front of the walk.
        found = _JPEG_MARKER.search(data, position + 1)
        if found is None:
            return None
        marker_at = found.start()
        if _JPEG_NOT_FF.search(data, position, marker_at - 1) is not None:
            skips += 1
            if skips > JPEG_MAX_SKIPS:
                return None
        marker = data[marker_at]
        position = marker_at + 1
        if marker in JPEG_STANDALONE:
            if marker == JPEG_EOI:
                return None
            continue
        if position + 2 > len(data):
            return None
        (length,) = struct.unpack_from(">H", data, position)
        if length < 2:
            if marker in JPEG_VARIABLE:
                position += 2  # libjpeg skip_variable: over the 2 length bytes, the walk goes on
                continue
            return None
        if position + length > len(data):
            return None
        if marker in JPEG_SOF:
            return _jpeg_frame(data, position, length)
        if marker == JPEG_SOS:
            return None
        position += length
    return None


def _jpeg_frame(data: bytes, position: int, length: int) -> Frames | None:
    """The first frame header counts when libjpeg get_sof takes it: length (2), precision (1),
    height (2), width (2), Nf (1), 3 bytes per component; width and height positive."""
    if length < JPEG_SOF_FIXED:
        return None
    height, width, components = struct.unpack_from(">HHB", data, position + 3)
    if not 1 <= components <= JPEG_MAX_COMPONENTS or length != JPEG_SOF_FIXED + 3 * components:
        return None
    area = _area(width, height)
    return None if area is None else (area, area)


class _GifWalk:
    """The accounting of a GIF walk: frames and extension blocks (each at most GIF_MAX_FRAMES),
    short sub-blocks (at most STEP_FLOOR + 2 x blocks); over a bound the walk is spent."""

    __slots__ = ("extensions", "frames", "largest", "short", "total")

    def __init__(self) -> None:
        self.frames = self.extensions = self.short = self.largest = self.total = 0

    def frame(self, pixels: int) -> None:
        self.frames += 1
        if self.frames > GIF_MAX_FRAMES:
            raise _Spent
        self.largest, self.total = max(self.largest, pixels), self.total + pixels

    def extension(self) -> None:
        self.extensions += 1
        if self.extensions > GIF_MAX_FRAMES:
            raise _Spent

    def short_sub_block(self) -> None:
        self.short += 1
        if self.short > STEP_FLOOR + 2 * (self.frames + self.extensions):
            raise _Spent


def _gif_blocks(data: bytes, position: int, walk: _GifWalk) -> int | None:
    """Skip data sub-blocks up to and over the terminator; None past the end. A full sub-block
    (255 bytes) costs nothing, the walk advances 256 bytes; a short one counts into the walk."""
    while position < len(data):
        size = data[position]
        position += 1 + size
        if size == 0:
            return position
        if size < GIF_FULL_SUB_BLOCK:
            walk.short_sub_block()
    return None


def _gif_block(data: bytes, position: int, screen: int, walk: _GifWalk) -> int | None:
    """The position after one extension or image block; None for an unknown block or past the end."""
    block = data[position]
    if block == GIF_EXTENSION:
        walk.extension()
        return _gif_blocks(data, position + 2, walk)
    if block != GIF_DESCRIPTOR or position + 10 > len(data):
        return None
    width, height, flags = struct.unpack_from("<HHB", data, position + 5)
    area = _area(width, height)
    if area is None:
        if not walk.frames:
            raise ValueError  # before the first frame, a frame without pixels is a broken header
        # After counted frames it is skipped with its sub-blocks and counts toward GIF_MAX_FRAMES
        # (review 261129-74c LOW-1); counting on can only overcount.
        walk.frame(0)
    else:
        # LibreOffice composes every frame onto a canvas that holds the frame.
        walk.frame(max(screen, area))
    position += 10 + (3 << ((flags & 7) + 1) if flags & 0x80 else 0)
    return _gif_blocks(data, position + 1, walk)  # LZW minimum code size, then the data


def _gif(data: bytes, _steps: _Steps) -> Frames | None:
    if len(data) < 13 or not data.startswith(GIF_SIGNATURES):
        return None
    screen_width, screen_height, packed = struct.unpack_from("<HHB", data, 6)
    screen = screen_width * screen_height
    position: int | None = 13 + (3 << ((packed & 7) + 1) if packed & 0x80 else 0)
    walk = _GifWalk()
    while position is not None and position < len(data) and data[position] != GIF_TRAILER:
        position = _gif_block(data, position, screen, walk)
    if walk.frames:
        # After a frame, an unknown block, a walk past the end or trailing bytes keep the frames.
        return walk.largest, walk.total
    if position is None:
        return None
    return None if screen == 0 else (screen, screen)


def _bmp(data: bytes, _steps: _Steps) -> Frames | None:
    # An OS/2 bitmap array (14 byte header) counts its first bitmap file. File header (14), DIB
    # header size (4), width, height, planes, bit count.
    base = OS2_ARRAY_HEADER if data.startswith(OS2_ARRAY) else 0
    if data[base : base + 2] != BMP_SIGNATURE:
        return None
    start = base + BMP_FILE_HEADER
    if len(data) < start + 4:
        return None
    (size,) = struct.unpack_from("<I", data, start)
    if not (size == DIB_CORE or size >= DIB_MIN) or len(data) < start + size:
        return None
    if size == DIB_CORE:
        width, height, planes, bits = struct.unpack_from("<HHHH", data, start + 4)
    else:
        width, height, planes, bits = struct.unpack_from("<iiHH", data, start + 4)
        height = abs(height)
    if planes != 1 or bits not in DIB_BIT_COUNTS:
        return None
    area = _area(width, height)
    return None if area is None else (area, area)


def _tiff(data: bytes, steps: _Steps) -> Frames | None:
    order = "<" if data.startswith(TIFF_SIGNATURES[0]) else ">" if data.startswith(TIFF_SIGNATURES[1]) else None
    if order is None or len(data) < 8:
        return None
    (offset,) = struct.unpack_from(order + "I", data, 4)
    seen: set[int] = set()
    largest = total = 0
    while offset:
        if offset in seen or offset + 2 > len(data):
            return None
        if len(seen) >= TIFF_MAX_IFDS:
            raise _Spent
        seen.add(offset)
        (count,) = struct.unpack_from(order + "H", data, offset)
        end = offset + 2 + 12 * count
        if end + 4 > len(data):
            return None
        size: dict[int, int] = {}
        for entry in range(offset + 2, end, 12):
            steps.take()
            tag, kind = struct.unpack_from(order + "HH", data, entry)
            if tag not in (TIFF_WIDTH, TIFF_LENGTH):
                continue
            if tag in size:
                return None  # libtiff keeps the first of a duplicate tag, a count of the last would lie
            if kind == TIFF_SHORT:
                size[tag] = struct.unpack_from(order + "H", data, entry + 8)[0]
            elif kind == TIFF_LONG:
                size[tag] = struct.unpack_from(order + "I", data, entry + 8)[0]
            else:
                return None
        area = _area(size.get(TIFF_WIDTH, 0), size.get(TIFF_LENGTH, 0))
        if area is None:
            return None
        largest, total = max(largest, area), total + area
        (offset,) = struct.unpack_from(order + "I", data, end)
    return (largest, total) if seen else None


def _webp(data: bytes, steps: _Steps) -> Frames | None:
    if len(data) < 30 or not data.startswith(RIFF) or data[8:12] != WEBP:
        return None
    chunk = data[12:16]
    if chunk == b"VP8 ":
        if data[23:26] != VP8_START_CODE:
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
            steps.take()
            (size,) = struct.unpack_from("<I", data, position + 4)
            if data[position : position + 4] == b"ANMF":
                frames += 1
            position += 8 + size + (size & 1)
        frames = max(frames, 1)
    return width * height, width * height * frames


_RASTER_PARSERS: Final[dict[str, Callable[[bytes, _Steps], Frames | None]]] = {
    "png": _png,
    "jpeg": _jpeg,
    "gif": _gif,
    "bmp": _bmp,
    "tiff": _tiff,
    "webp": _webp,
}


def _parse(kind: str, data: bytes) -> Frames | None:
    """The frames of a raster member, None for an unreadable header; a spent walk is too_large."""
    try:
        return _RASTER_PARSERS[kind](data, _Steps(len(data)))
    except _Spent:
        raise _too_large() from None
    except _BROKEN:
        return None


def _measure(data: bytes, tally: _Tally) -> None:
    """Count one member into the tally: flat, no descent into the member."""
    kind = sniff(data)
    if kind == "other":
        return
    if kind == "refused":
        raise _too_large()
    frames = _parse(kind, data)
    if frames is not None:
        tally.add(*frames)
    elif kind in STRONG:
        raise Rejected("damaged")  # a real or crafted image whose header cannot be read


def member_pixels(data: bytes) -> int:
    """The pixels of one member; raises Rejected("too_large") over a limit, on a spent walk or a
    format without a parser, Rejected("damaged") on a strong signature with an unreadable header."""
    tally = _Tally()
    _measure(data, tally)
    return tally.pixels


def check_images(path: Path) -> ImageReport:
    """The raster members of a package that passed check_zip, measured by their bytes; Rejected over
    a limit. A member without a raster signature is closed after its first SNIFF_BYTES bytes."""
    tally = _Tally()
    try:
        with ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                if info.file_size > ZIP_MAX_MEMBER_BYTES:
                    raise _too_large()
                with archive.open(info) as stream:
                    head = stream.read(SNIFF_BYTES)
                    if sniff(head) == "other":
                        continue
                    # Bounded blocks up to file_size: an unbounded read() would inflate everything
                    # behind a lying size (review 261129-74c MEDIUM-1). ZipExtFile raises EOFError or
                    # a CRC BadZipFile itself on a short member, both damaged.
                    blocks, left = [head], info.file_size - len(head)
                    while left > 0:
                        block = stream.read(min(READ_BLOCK, left))
                        if not block:
                            break
                        blocks.append(block)
                        left -= len(block)
                data = b"".join(blocks)
                _measure(data, tally)
    except _UNREADABLE:
        raise Rejected("damaged") from None
    return ImageReport(images=tally.images, pixels=tally.pixels)
