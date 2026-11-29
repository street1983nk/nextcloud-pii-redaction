"""Crafted images and their packages for the LibreOffice risk proof (quick 261129-7ze).

Owner rule 29.11.2026, "Risiko immer nachgehen": the assumptions of the image check about libjpeg,
libtiff and the LibreOffice importers (jpegc, dibtools, the PNG and GIF readers) are measured
against the LibreOffice of the test image (tests/test_container_soffice_risk.py). Never committed
as images: ordinary images come from Pillow, everything else is hand built from the specifications
(TIFF 6.0, ITU T.81, BMP/DIB with the OS/2 bitmap array, APNG 1.0, GIF89a) and named as such
below. Solid colours, real pixel data everywhere: a header-only image would let a decoder fail on
missing data after allocating untouched memory, which VmHWM does not show. This module never
imports the image check; CASES is the case table of the plan, with the predictions in SUMMARY.md.
No tests live here (tests/test_risk_images.py checks the builders with independent readers).
"""

import io
import struct
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from PIL import Image

from tests.intake_builders import JPEG_EMPTY_COM

EXTENSIONS: Final = {"png": "png", "jpeg": "jpeg", "bmp": "bmp", "tiff": "tif", "gif": "gif"}
MIME: Final = {"png": "image/png", "jpeg": "image/jpeg", "bmp": "image/bmp", "tif": "image/tiff", "gif": "image/gif"}
PILLOW_FORMAT: Final = {"png": "PNG", "jpeg": "JPEG", "bmp": "BMP", "tiff": "TIFF", "gif": "GIF"}

BASE_SIDE: Final = 16
JPEG_QUALITY: Final = 85
# A fixed palette for every GIF: index i is (i, 255 - i, (7 * i) % 256).
GIF_PALETTE: Final = [channel for index in range(256) for channel in (index, 255 - index, (7 * index) % 256)]
GIF_INDEX: Final = 40

# -- packages ----------------------------------------------------------------------------

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
_CT = "http://schemas.openxmlformats.org/package/2006/content-types"
_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_RELS = "application/vnd.openxmlformats-package.relationships+xml"
_EMU: Final = 1_800_000

ODT_MIMETYPE: Final = b"application/vnd.oasis.opendocument.text"


def _content_types(ext: str) -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Types xmlns="{_CT}">'
        f'<Default Extension="rels" ContentType="{_RELS}"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>'
        f'<Default Extension="{ext}" ContentType="{MIME[ext]}"/>'
        f'<Override PartName="/word/document.xml" ContentType="{_MAIN}"/>'
        f"</Types>"
    ).encode()


def _root_rels() -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_RELS}">'
        f'<Relationship Id="rId1" Type="{_R}/officeDocument" Target="word/document.xml"/>'
        f"</Relationships>"
    ).encode()


def _document_rels(ext: str) -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_RELS}">'
        f'<Relationship Id="rId1" Type="{_R}/image" Target="media/i.{ext}"/>'
        f"</Relationships>"
    ).encode()


def _document() -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{_W}" xmlns:wp="{_WP}" xmlns:a="{_A}" xmlns:pic="{_PIC}" xmlns:r="{_R}">'
        f"<w:body><w:p><w:r><w:drawing>"
        f'<wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{_EMU}" cy="{_EMU}"/>'
        f'<wp:docPr id="1" name="Picture 1"/>'
        f'<a:graphic><a:graphicData uri="{_PIC}">'
        f"<pic:pic>"
        f'<pic:nvPicPr><pic:cNvPr id="1" name="i"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{_EMU}" cy="{_EMU}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        f"</pic:pic>"
        f"</a:graphicData></a:graphic>"
        f"</wp:inline>"
        f"</w:drawing></w:r></w:p></w:body></w:document>"
    ).encode()


def docx_with_image(path: Path, data: bytes, ext: str) -> Path:
    """A DOCX (ECMA-376) whose one paragraph holds one inline picture: word/media/i.<ext> = data."""
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _content_types(ext))
        archive.writestr("_rels/.rels", _root_rels())
        archive.writestr("word/_rels/document.xml.rels", _document_rels(ext))
        archive.writestr("word/document.xml", _document())
        archive.writestr(f"word/media/i.{ext}", data)
    return path


_OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
_TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_DRAW = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
_SVG = "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
_XLINK = "http://www.w3.org/1999/xlink"
_MANIFEST = "urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"


def _odt_content(ext: str) -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<office:document-content xmlns:office="{_OFFICE}" xmlns:text="{_TEXT}" xmlns:draw="{_DRAW}" '
        f'xmlns:svg="{_SVG}" xmlns:xlink="{_XLINK}" office:version="1.3">'
        f"<office:body><office:text><text:p>"
        f'<draw:frame draw:name="i" text:anchor-type="as-char" svg:width="5cm" svg:height="5cm">'
        f'<draw:image xlink:href="Pictures/i.{ext}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
        f"</draw:frame>"
        f"</text:p></office:text></office:body></office:document-content>"
    ).encode()


def _odt_manifest(ext: str) -> bytes:
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<manifest:manifest xmlns:manifest="{_MANIFEST}" manifest:version="1.3">'
        f'<manifest:file-entry manifest:full-path="/" manifest:version="1.3" '
        f'manifest:media-type="{ODT_MIMETYPE.decode()}"/>'
        f'<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
        f'<manifest:file-entry manifest:full-path="Pictures/i.{ext}" manifest:media-type="{MIME[ext]}"/>'
        f"</manifest:manifest>"
    ).encode()


def odt_with_image(path: Path, data: bytes, ext: str) -> Path:
    """An ODT (ODF 1.3): mimetype first and stored, one as-char frame with Pictures/i.<ext> = data."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), ODT_MIMETYPE, compress_type=zipfile.ZIP_STORED)
        archive.writestr("content.xml", _odt_content(ext), compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("META-INF/manifest.xml", _odt_manifest(ext), compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr(f"Pictures/i.{ext}", data, compress_type=zipfile.ZIP_DEFLATED)
    return path


# -- ordinary images (Pillow) ------------------------------------------------------------


def _save(image: Image.Image, fmt: str, **options: object) -> bytes:
    out = io.BytesIO()
    image.save(out, PILLOW_FORMAT[fmt], **options)
    return out.getvalue()


def gif_image(side: int, index: int = GIF_INDEX) -> Image.Image:
    image = Image.new("P", (side, side), index)
    image.putpalette(GIF_PALETTE)
    return image


def pillow(fmt: str, side: int, colour: tuple[int, int, int] = (200, 40, 40)) -> bytes:
    """An ordinary image of side x side from Pillow, solid colour, RGB (GIF: mode P, GIF_INDEX)."""
    if fmt == "gif":
        return _save(gif_image(side), fmt, optimize=False)
    image = Image.new("RGB", (side, side), colour)
    if fmt == "jpeg":
        return _save(image, fmt, quality=JPEG_QUALITY)
    if fmt == "tiff":
        return _save(image, fmt, compression="raw")
    return _save(image, fmt)


# -- TIFF 6.0, hand built ----------------------------------------------------------------

_TIFF_SHORT: Final = 3
_TIFF_LONG: Final = 4


def tiff_dup(side: int, small_first: bool, dedup: bool = False) -> bytes:
    """Hand built little endian TIFF 6.0, uncompressed 8 bit RGB, one strip of side x side zeros;
    ImageWidth (256) and ImageLength (257) appear twice each: 16 then side when small_first, else
    side then 16. dedup drops the two 16 entries (an ordinary TIFF, for the reader check)."""
    sizes = [BASE_SIDE, side] if small_first else [side, BASE_SIDE]
    if dedup:
        sizes = [side]
    strip = side * side * 3
    entries: list[tuple[int, int, int, int]] = [(256, _TIFF_LONG, 1, value) for value in sizes]
    entries += [(257, _TIFF_LONG, 1, value) for value in sizes]
    count = len(entries) + 7
    ifd_end = 8 + 2 + 12 * count + 4
    bits_at, strip_at = ifd_end, ifd_end + 6
    entries += [
        (258, _TIFF_SHORT, 3, bits_at),
        (259, _TIFF_SHORT, 1, 1),
        (262, _TIFF_SHORT, 1, 2),
        (273, _TIFF_LONG, 1, strip_at),
        (277, _TIFF_SHORT, 1, 3),
        (278, _TIFF_LONG, 1, side),
        (279, _TIFF_LONG, 1, strip),
    ]
    out = bytearray(b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", count))
    for tag, kind, number, value in entries:
        packed = (
            struct.pack("<H", value) + b"\x00\x00" if kind == _TIFF_SHORT and number == 1 else struct.pack("<I", value)
        )
        out += struct.pack("<HHI", tag, kind, number) + packed
    out += struct.pack("<I", 0)
    out += struct.pack("<HHH", 8, 8, 8)
    return bytes(out) + bytes(strip)


# -- JPEG (ITU T.81), Pillow JPEG with hand built segments --------------------------------


def _app0_end(jpeg: bytes) -> int:
    if jpeg[2:4] != b"\xff\xe0":
        msg = "Pillow JPEG without APP0 at offset 2"
        raise ValueError(msg)
    return 4 + struct.unpack_from(">H", jpeg, 4)[0]


def jpeg_junk(side: int, runs: int) -> bytes:
    """A Pillow JPEG with runs x (one stray 00 byte + an empty COM) right after APP0: every run is
    passed junk in front of a marker, one libjpeg JWRN_EXTRANEOUS_DATA warning each."""
    jpeg = pillow("jpeg", side)
    end = _app0_end(jpeg)
    return jpeg[:end] + (b"\x00" + JPEG_EMPTY_COM) * runs + jpeg[end:]


def jpeg_sof_bad(side: int, kind: str) -> bytes:
    """A Pillow JPEG with a hand built SOF0 of side x side after APP0, before the real SOF0: Nf 1 with
    length 12 (kind "length", one pad byte; get_sof wants 11) or Nf 0 with length 8 (kind "nf0")."""
    jpeg = pillow("jpeg", side)
    end = _app0_end(jpeg)
    if kind == "length":
        body = struct.pack(">BHHB", 8, side, side, 1) + b"\x01\x11\x00" + b"\x00"
    elif kind == "nf0":
        body = struct.pack(">BHHB", 8, side, side, 0)
    else:
        msg = f"unknown kind {kind}"
        raise ValueError(msg)
    segment = b"\xff\xc0" + struct.pack(">H", len(body) + 2) + body
    return jpeg[:end] + segment + jpeg[end:]


def jpeg_short(side: int, marker: int, length: int) -> bytes:
    """FF D8, then FF marker with a bogus length (no payload), then the Pillow JPEG from offset 2."""
    jpeg = pillow("jpeg", side)
    return b"\xff\xd8" + bytes([0xFF, marker]) + struct.pack(">H", length) + jpeg[2:]


# -- BMP / DIB, hand built ---------------------------------------------------------------

_BMP_FILE_HEADER: Final = 14
_DIB_CORE: Final = 12


def _row(side: int) -> int:
    return (side * 3 + 3) // 4 * 4


def _dib(side: int, size: int, planes: int, bits: int) -> bytes:
    if size == _DIB_CORE:
        return struct.pack("<IHHHH", size, side, side, planes, bits)
    packed = struct.pack("<IiiHH", size, side, side, planes, bits)
    return packed[:size] if size < len(packed) else packed.ljust(size, b"\x00")


def _bmp_file(side: int, size: int, planes: int, bits: int, base: int) -> bytes:
    """BITMAPFILEHEADER + DIB header + side rows of 24 bit zeros (padded to 4); bfOffBits is counted
    from base (0 for a BMP file, the start of the file in an OS/2 bitmap array)."""
    pixels = _row(side) * side
    offset = _BMP_FILE_HEADER + size
    header = b"BM" + struct.pack("<IHHI", offset + pixels, 0, 0, base + offset)
    return header + _dib(side, size, planes, bits) + bytes(pixels)


def bmp_dib(side: int, size: int, planes: int = 1, bits: int = 24) -> bytes:
    """Hand built 24 bit BMP with DIB header size field size: 12 is the u16 BITMAPCOREHEADER, every
    other size the i32 layout zero padded (or cut, below 16) to size; bfOffBits 14 + size."""
    return _bmp_file(side, size, planes, bits, 0)


def bmp_ba_small_first(side: int) -> bytes:
    """Hand built OS/2 bitmap array: "BA" header (u32 size, u32 offset of the next header, u16 0,
    u16 0), BM 16 x 16, a second "BA" header (next 0), BM side x side; DIB 40, offsets from the
    start of the file as dibtools reads them (bfOffBits - 28 for the first bitmap)."""
    first = _bmp_file(BASE_SIDE, 40, 1, 24, 14)
    second_at = 14 + len(first)
    second = _bmp_file(side, 40, 1, 24, second_at + 14)
    return (
        b"BA" + struct.pack("<IIHH", 14, second_at, 0, 0) + first + b"BA" + struct.pack("<IIHH", 14, 0, 0, 0) + second
    )


# -- APNG 1.0, Pillow with a hand patched acTL -------------------------------------------


def png_chunk(kind: bytes, data: bytes) -> bytes:
    """PNG 1.2, 5.3: length, type, data, CRC-32 over type and data (copied from intake_builders)."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


APNG_COLOURS: Final = ((200, 40, 40), (40, 200, 40), (40, 40, 200))


def apng(side: int, default_image: bool, actl: int | None = None) -> bytes:
    """A Pillow APNG of three solid RGB frames of different colours (so Pillow writes three full
    frames). default_image True: acTL 2, the first image is the default image outside the animation;
    False: acTL 3, an fcTL before the IDAT. actl patches acTL num_frames and rewrites its CRC."""
    frames = [Image.new("RGB", (side, side), colour) for colour in APNG_COLOURS]
    out = io.BytesIO()
    frames[0].save(out, "PNG", save_all=True, append_images=frames[1:], default_image=default_image)
    data = out.getvalue()
    if actl is None:
        return data
    at = data.index(b"acTL") - 4
    (length,) = struct.unpack_from(">I", data, at)
    body = struct.pack(">I", actl) + data[at + 12 : at + 8 + length]
    return data[:at] + png_chunk(b"acTL", body) + data[at + 12 + length :]


# -- GIF89a, Pillow with hand built descriptors ------------------------------------------

_GIF_ZERO: Final = b"\x2c" + struct.pack("<HHHH", 0, 0, 0, 0) + b"\x00" + b"\x02\x00"  # 0x0, LZW 2, no data
_GIF_ONE: Final = b"\x2c" + struct.pack("<HHHH", 0, 0, 1, 1) + b"\x00" + b"\x02\x02\x44\x01\x00"  # 1x1, index 0


def _gif_table_end(data: bytes) -> int:
    packed = data[10]
    return 13 + (3 << ((packed & 7) + 1) if packed & 0x80 else 0)


def _gif_first_descriptor(data: bytes) -> int:
    """The offset of the first image descriptor, past the extension blocks."""
    position = _gif_table_end(data)
    while data[position] == 0x21:
        position += 2
        while data[position]:
            position += 1 + data[position]
        position += 1
    if data[position] != 0x2C:
        msg = "Pillow GIF without an image descriptor after its extensions"
        raise ValueError(msg)
    return position


def gif_zero_after_large(side: int) -> bytes:
    """A Pillow GIF of side x side (mode P) with a hand built 0x0 descriptor (no colour table, LZW
    size 2, empty data) inserted before the trailer."""
    data = pillow("gif", side)
    return data[:-1] + _GIF_ZERO + b"\x3b"


def gif_zero_then_large(side: int) -> bytes:
    """Hand built GIF89a: screen 1x1 with the global table of the Pillow GIFs, a 1x1 frame, a 0x0
    frame, then the descriptor and LZW data of two Pillow GIFs of side x side (cut from their first
    image descriptor to before the trailer; indices 41 and 42, the same palette), trailer."""
    large = [_save(gif_image(side, GIF_INDEX + 1 + number), "gif", optimize=False) for number in range(2)]
    table_end = _gif_table_end(large[0])
    if large[1][10:table_end] != large[0][10:table_end]:
        msg = "the two Pillow GIFs differ in their global table"
        raise ValueError(msg)
    header = b"GIF89a" + struct.pack("<HH", 1, 1) + large[0][10:table_end]
    frames = b"".join(data[_gif_first_descriptor(data) : -1] for data in large)
    return header + _GIF_ONE + _GIF_ZERO + frames + b"\x3b"


# -- the case table ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Case:
    """One run of the proof: width and height of the largest frame (an int, or a callable of the
    side) for the threshold, bytes per decoded pixel, the package kind and the member bytes."""

    name: str
    fmt: str
    role: str
    width: Callable[[int], int] | int
    height: Callable[[int], int] | int
    bpp: int
    container: str
    make: Callable[[int], bytes]

    def size(self, side: int) -> tuple[int, int]:
        width = self.width(side) if callable(self.width) else self.width
        height = self.height(side) if callable(self.height) else self.height
        return width, height


def _side(side: int) -> int:
    return side


def _bpp(fmt: str) -> int:
    return 1 if fmt == "gif" else 3


def _baseline(fmt: str, container: str = "docx", name: str | None = None) -> Case:
    return Case(
        name or f"base_{fmt}",
        fmt,
        "baseline",
        BASE_SIDE,
        BASE_SIDE,
        _bpp(fmt),
        container,
        lambda _side: pillow(fmt, BASE_SIDE),
    )


def _control(fmt: str, container: str = "docx", name: str | None = None) -> Case:
    return Case(
        name or f"ctl_{fmt}", fmt, "control", _side, _side, _bpp(fmt), container, lambda side: pillow(fmt, side)
    )


def _case(name: str, fmt: str, make: Callable[[int], bytes]) -> Case:
    return Case(name, fmt, "case", _side, _side, _bpp(fmt), "docx", make)


_FORMATS: Final = ("png", "jpeg", "bmp", "tiff", "gif")
_JUNK_RUNS: Final = (1, 10, 999, 1000, 1001, 5000)
_DIB_SIZES: Final = (12, 16, 20, 40, 64, 108, 124, 128, 200)


def _junk(runs: int) -> Callable[[int], bytes]:
    return lambda side: jpeg_junk(side, runs)


def _dib_case(size: int) -> Callable[[int], bytes]:
    return lambda side: bmp_dib(side, size)


CASES: Final = (
    *(_baseline(fmt) for fmt in _FORMATS),
    _baseline("png", "odt", "base_odt_png"),
    *(_control(fmt) for fmt in _FORMATS),
    _control("png", "odt", "ctl_odt_png"),
    _case("tiff_dup_small_first", "tiff", lambda side: tiff_dup(side, small_first=True)),
    _case("tiff_dup_large_first", "tiff", lambda side: tiff_dup(side, small_first=False)),
    *(_case(f"jpeg_junk_{runs}", "jpeg", _junk(runs)) for runs in _JUNK_RUNS),
    _case("jpeg_sof_bad_length", "jpeg", lambda side: jpeg_sof_bad(side, "length")),
    _case("jpeg_sof_nf0", "jpeg", lambda side: jpeg_sof_bad(side, "nf0")),
    _case("jpeg_com_len0", "jpeg", lambda side: jpeg_short(side, 0xFE, 0)),
    _case("jpeg_app1_len1", "jpeg", lambda side: jpeg_short(side, 0xE1, 1)),
    _case("jpeg_dqt_len0", "jpeg", lambda side: jpeg_short(side, 0xDB, 0)),
    *(_case(f"bmp_dib_{size}", "bmp", _dib_case(size)) for size in _DIB_SIZES),
    _case("bmp_dib_14", "bmp", _dib_case(14)),
    _case("bmp_planes_0", "bmp", lambda side: bmp_dib(side, 40, planes=0)),
    _case("bmp_planes_7", "bmp", lambda side: bmp_dib(side, 40, planes=7)),
    _case("bmp_bits_3", "bmp", lambda side: bmp_dib(side, 40, bits=3)),
    _case("bmp_ba_small_first", "bmp", bmp_ba_small_first),
    _case("apng_default", "png", lambda side: apng(side, default_image=True)),
    _case("apng_no_default", "png", lambda side: apng(side, default_image=False)),
    _case("apng_actl1", "png", lambda side: apng(side, default_image=False, actl=1)),
    _case("gif_zero_after_large", "gif", gif_zero_after_large),
    _case("gif_zero_then_large", "gif", gif_zero_then_large),
)
