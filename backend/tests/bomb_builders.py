"""Decode bombs in the carriers the pixel pre-check leaves to the cap, and their harmless twins (plan 02-34).

Owner decision 29.11.2026 (quick 261128-v47): intake/imagecheck.py measures only
raster images stored as package members; SVG, office:binary-data, EMF and the
other vector or text carriers are left to RLIMIT_AS of soffice (2304 MiB,
sandbox/profiles.py, AR-02-10). This module builds what L-02-10 needs to
measure that cap against such a carrier: one bomb per carrier form and, for
each form, a harmless twin of the same format that carries a small real raster,
so that LibreOffice has a picture to export (tests/test_container_bombs.py
compares the VmPeak of bomb and twin).

Everything here is made in the test run, deterministically, and written to
tmp_path only: no bomb and no twin is ever committed (CLAUDE.md, Testkorpora
nicht ins Repo). Every package member is stored, not deflated, so the ratio
check of zipcheck sees a ratio of 1. The sanitizer writes its copy deflated
again, so every payload that is larger than ZIP_RATIO_MIN_BYTES carries
pseudo random bytes: a deflated copy of a repetitive stream would be far over
ZIP_MAX_RATIO and the pre-check of the copy would refuse it before soffice ever
ran, which would turn the measurement into a measurement of the pre-check.

The packages build on tests/intake_builders.py (emf, write_zip), which is read
and never changed. The ODT and DOCX parts are complete on purpose (manifest
entries, content types, relationships): a carrier LibreOffice cannot place
would measure the importer giving up, not the cap.
"""

import base64
import io
import random
import struct
import zipfile
from pathlib import Path
from typing import Final, Literal

from PIL import Image

from tests.intake_builders import emf, write_zip

# -- EMF with a DIB (MS-EMF 2.3.1.7 EMR_STRETCHDIBITS, MS-WMF 2.2.2.3 BITMAPINFOHEADER) -------------

EMR_STRETCHDIBITS: Final = 0x51
# The fixed part of EMR_STRETCHDIBITS: Type, Size, Bounds, six coordinates, the four offsets
# and sizes of the DIB, UsageSrc, the raster operation, cxDest and cyDest.
STRETCHDIBITS_FIXED: Final = 80
SRCCOPY: Final = 0x00CC0020
DIB_RGB_COLORS: Final = 0
BI_RGB: Final = 0
BI_RLE8: Final = 1
INFO_HEADER: Final = 40
PIXELS_PER_METRE: Final = 2835
# The destination in logical units of the EMF header frame (63 x 63, see intake_builders.emf).
DEST_SIDE: Final = 63
# RLE8 (MS-WMF 2.1.1.3 BI_RLE8): an encoded run is (count, index), count 1 to 255; 00 00 ends a
# line, 00 01 ends the bitmap.
RLE_MAX_RUN: Final = 255
RLE_END_OF_LINE: Final = b"\x00\x00"
RLE_END_OF_BITMAP: Final = b"\x00\x01"
PALETTE_ENTRIES: Final = 256
# One seed for every random payload: the same test run builds the same bytes on every machine.
SEED: Final = 20_261_215


def _info_header(width: int, height: int, bits: int, compression: int, image_bytes: int, colours: int) -> bytes:
    return struct.pack(
        "<IiiHHIIiiII",
        INFO_HEADER, width, height, 1, bits, compression, image_bytes,
        PIXELS_PER_METRE, PIXELS_PER_METRE, colours, 0,
    )  # fmt: skip


def _stretchdibits(width: int, height: int, bmi: bytes, bits: bytes) -> bytes:
    """One EMR_STRETCHDIBITS that draws the whole DIB (cxSrc x cySrc = width x height) into the frame."""
    body_size = STRETCHDIBITS_FIXED + len(bmi) + len(bits)
    size = body_size + (-body_size % 4)
    fixed = struct.pack(
        "<II4i6i4I2I2i",
        EMR_STRETCHDIBITS, size,
        0, 0, DEST_SIDE, DEST_SIDE,
        0, 0, 0, 0, width, height,
        STRETCHDIBITS_FIXED, len(bmi), STRETCHDIBITS_FIXED + len(bmi), len(bits),
        DIB_RGB_COLORS, SRCCOPY,
        DEST_SIDE, DEST_SIDE,
    )  # fmt: skip
    return fixed + bmi + bits + b"\x00" * (size - body_size)


def _palette(rng: random.Random) -> bytes:
    """256 RGBQUADs (blue, green, red, reserved), every entry a colour of its own."""
    return b"".join(rng.randbytes(3) + b"\x00" for _ in range(PALETTE_ENTRIES))


def rle8_rows(width: int, height: int, rng: random.Random) -> bytes:
    """A complete BI_RLE8 stream of width x height: every line is encoded runs that cover the whole line
    (255 pixels each, the last one the rest), then 00 00; the last line ends with 00 01 instead.

    The palette index of every run is random, so the stream does not deflate below about half its size
    (see the module text: the sanitizer deflates its copy). The stream encodes every pixel it declares;
    test_bomb_builders.py decodes the run lengths line by line and checks that.
    """
    full, rest = divmod(width, RLE_MAX_RUN)
    counts_row = bytes([RLE_MAX_RUN] * full + ([rest] if rest else []) + [0])
    pairs = len(counts_row)
    values = bytearray(rng.randbytes(pairs * height))
    values[pairs - 1 :: pairs] = bytes(height)  # the second byte of 00 00
    stream = bytearray(2 * pairs * height)
    stream[0::2] = counts_row * height
    stream[1::2] = values
    stream[-2:] = RLE_END_OF_BITMAP
    return bytes(stream)


def emf_dib_bomb(width: int, height: int) -> bytes:
    """An EMF whose one EMR_STRETCHDIBITS carries an 8 bit BI_RLE8 DIB of width x height.

    Why the pre-check lets it pass: an EMF member starts with EMR_HEADER (01 00 00 00), not with a
    raster signature, so imagecheck counts it 0 and leaves it to the cap (imagecheck point 6).
    What it claims: width x height pixels; at one byte per pixel (the 8 bit palette form) and at four
    (the 32 bit form a renderer may convert to), the sizes test_bomb_builders.py pins against 2304 MiB.
    Unlike emf_with_dib of intake_builders (a header with RLE8_END only, enough for the pre-check
    tests), the RLE stream here really encodes every pixel, so a decoder that checks the stream length
    against the declared size has a stream of the honest length in front of it.
    Its twin is emf_small. Built in the test run only.
    """
    rng = random.Random(SEED)  # noqa: S311 - fixed test noise, no secret
    bits = rle8_rows(width, height, rng)
    bmi = _info_header(width, height, 8, BI_RLE8, len(bits), PALETTE_ENTRIES) + _palette(rng)
    return emf([_stretchdibits(width, height, bmi, bits)])


def emf_small(side: int) -> bytes:
    """The harmless twin of emf_dib_bomb: an EMF with one uncompressed 24 bit DIB of side x side.

    Same record, same carrier, a real raster of a few kilobytes (solid colour, every pixel written), so
    LibreOffice exports a picture and the twin gives the VmPeak of "an EMF with a bitmap" without the
    size. The pre-check counts it 0 for the same reason as the bomb. Built in the test run only.
    """
    row = (side * 3 + 3) // 4 * 4
    line = (bytes((40, 40, 200)) * side).ljust(row, b"\x00")
    bits = line * side
    bmi = _info_header(side, side, 24, BI_RGB, len(bits), 0)
    return emf([_stretchdibits(side, side, bmi, bits)])


# -- SVG ------------------------------------------------------------------------------------------------

SVG_NS: Final = "http://www.w3.org/2000/svg"
XLINK_NS: Final = "http://www.w3.org/1999/xlink"
# The visible size of the vector bombs in user units; the frame in the document scales it.
SVG_VIEW: Final = 1000


def svg_use_bomb(levels: int) -> bytes:
    """An SVG in which level k is a group of two use references to level k - 1 and level 0 is one rect,
    so the one use of the top level stands for 2 ** levels rects (levels 20 is about a million).

    Why the pre-check lets it pass: an SVG member is text; imagecheck never descends into a member and
    xmlcheck only parses .xml and .rels parts. What it claims: 2 ** levels shapes for whoever expands the
    references; the file itself has levels + 1 elements in defs. No reference points back up, so no
    cycle check of a renderer ends it early. Its twin is svg_small. Built in the test run only.
    """
    parts = ['<rect id="l0" width="4" height="4" fill="#c82828"/>']
    for level in range(1, levels + 1):
        below = f"#l{level - 1}"
        parts.append(f'<g id="l{level}"><use xlink:href="{below}"/><use xlink:href="{below}" x="{level % 7 + 1}"/></g>')
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" width="{SVG_VIEW}" height="{SVG_VIEW}" '
        f'viewBox="0 0 {SVG_VIEW} {SVG_VIEW}"><defs>{"".join(parts)}</defs><use xlink:href="#l{levels}"/></svg>'
    ).encode()


def svg_huge_canvas(side: int) -> bytes:
    """An SVG of side x side user units, one rect over all of it with a Gaussian blur filter.

    A blur cannot be drawn as vectors: whoever honours the filter has to rasterize the filtered area,
    and the area is side x side. Whether LibreOffice rasterizes at the canvas size or at the size of
    the frame in the document is exactly what the measurement shows (a cheap rasterization is a
    finding, not an error). Pre-check: text, counts 0 like svg_use_bomb. Its twin is svg_small.
    Built in the test run only.
    """
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="{SVG_NS}" width="{side}" height="{side}" viewBox="0 0 {side} {side}">'
        f'<defs><filter id="f" x="0" y="0" width="1" height="1"><feGaussianBlur stdDeviation="8"/></filter></defs>'
        f'<rect width="{side}" height="{side}" fill="#2828c8" filter="url(#f)"/></svg>'
    ).encode()


def small_png(side: int) -> bytes:
    """A solid PNG of side x side from Pillow: the raster inside svg_small and the positive control."""
    out = io.BytesIO()
    Image.new("RGB", (side, side), (40, 160, 40)).save(out, "PNG")
    return out.getvalue()


def svg_small(side: int) -> bytes:
    """The harmless twin of the SVG bombs: an SVG of side x side with one image element whose data URI
    is a PNG of side x side.

    The raster is there on purpose: an SVG of vectors only is exported by LibreOffice as vectors, and
    the gate on the twin (an image XObject in the PDF, or more drawing operators than the text only
    carrier) would then have nothing to see. The PNG sits inside the SVG text, so imagecheck still
    counts the member 0. Built in the test run only.
    """
    uri = "data:image/png;base64," + base64.b64encode(small_png(side)).decode("ascii")
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" width="{side}" height="{side}" '
        f'viewBox="0 0 {side} {side}"><image width="{side}" height="{side}" xlink:href="{uri}"/></svg>'
    ).encode()


# -- the carriers -----------------------------------------------------------------------------------------

Carrier = Literal["picture", "binary_data", "svg_picture"]
CARRIERS: Final[tuple[Carrier, ...]] = ("picture", "binary_data", "svg_picture")
MEDIA_TYPES: Final = {"emf": "image/x-emf", "svg": "image/svg+xml", "png": "image/png"}
# The one paragraph of every carrier: the text only carrier differs from the others by the picture only.
TEXT: Final = "Probe"
FRAME: Final = "10cm"

ODT_MIMETYPE: Final = b"application/vnd.oasis.opendocument.text"
_OFFICE: Final = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
_TEXT: Final = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
_DRAW: Final = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
_SVG_COMPAT: Final = "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
_MANIFEST: Final = "urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"
ODT_PICTURE: Final = "Pictures/i.{ext}"


def _odt_content(image: str) -> bytes:
    """content.xml (ODF 1.3) with the paragraph TEXT and, when image is not empty, one frame around it."""
    frame = (
        f'<draw:frame draw:name="i" text:anchor-type="as-char" svg:width="{FRAME}" svg:height="{FRAME}">{image}'
        f"</draw:frame>"
        if image
        else ""
    )
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<office:document-content xmlns:office="{_OFFICE}" xmlns:text="{_TEXT}" xmlns:draw="{_DRAW}" '
        f'xmlns:svg="{_SVG_COMPAT}" xmlns:xlink="{XLINK_NS}" office:version="1.3">'
        f"<office:body><office:text><text:p>{TEXT}</text:p><text:p>{frame}</text:p></office:text></office:body>"
        f"</office:document-content>"
    ).encode()


def _odt_manifest(pictures: dict[str, str]) -> bytes:
    entries = "".join(
        f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="{media}"/>'
        for name, media in pictures.items()
    )
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<manifest:manifest xmlns:manifest="{_MANIFEST}" manifest:version="1.3">'
        f'<manifest:file-entry manifest:full-path="/" manifest:version="1.3" '
        f'manifest:media-type="{ODT_MIMETYPE.decode()}"/>'
        f'<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
        f"{entries}</manifest:manifest>"
    ).encode()


def _odt(path: Path, content: bytes, pictures: dict[str, bytes], media: dict[str, str]) -> Path:
    """mimetype first, then content.xml, the manifest and the pictures; every member stored."""
    members = [
        ("mimetype", ODT_MIMETYPE),
        ("content.xml", content),
        ("META-INF/manifest.xml", _odt_manifest(media)),
        *pictures.items(),
    ]
    return write_zip(path, members, compression=zipfile.ZIP_STORED)


def odt_with_payload(path: Path, payload: bytes, carrier: Carrier, ext: str = "emf") -> Path:
    """An ODT with the paragraph TEXT and one as-char frame that carries payload.

    picture: the payload is the member Pictures/i.<ext> (emf, or png for the positive control),
    referenced by draw:image. svg_picture: the same with ext svg. binary_data: the payload is base64
    inside office:binary-data of the draw:image in content.xml, no picture member at all (ODF 1.3,
    part 3, 10.4.4 and 19.30). Every member is stored. Built in the test run only.
    """
    if carrier == "binary_data":
        encoded = base64.b64encode(payload).decode("ascii")
        image = f"<draw:image><office:binary-data>{encoded}</office:binary-data></draw:image>"
        return _odt(path, _odt_content(image), {}, {})
    if carrier == "svg_picture":
        ext = "svg"
    name = ODT_PICTURE.format(ext=ext)
    image = f'<draw:image xlink:href="{name}" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
    return _odt(path, _odt_content(image), {name: payload}, {name: MEDIA_TYPES[ext]})


def odt_text_only(path: Path) -> Path:
    """The resting carrier: the same ODT with the paragraph TEXT and no frame, no picture."""
    return _odt(path, _odt_content(""), {}, {})


_W: Final = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_WP: Final = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_A: Final = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC: Final = "http://schemas.openxmlformats.org/drawingml/2006/picture"
_R: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_RELS: Final = "http://schemas.openxmlformats.org/package/2006/relationships"
_CT: Final = "http://schemas.openxmlformats.org/package/2006/content-types"
_MAIN: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_RELS: Final = "application/vnd.openxmlformats-package.relationships+xml"
# 10 cm in EMU (ECMA-376, 20.1.2.1: 360 000 EMU per centimetre), the size of FRAME.
_EMU: Final = 3_600_000
DOCX_MEDIA: Final = "word/media/i.{ext}"


def _docx_parts(ext: str) -> list[tuple[str, bytes]]:
    content_types = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="{_CT}">'
        f'<Default Extension="rels" ContentType="{_RELS}"/><Default Extension="xml" ContentType="application/xml"/>'
        f'<Default Extension="{ext}" ContentType="{MEDIA_TYPES[ext]}"/>'
        f'<Override PartName="/word/document.xml" ContentType="{_MAIN}"/></Types>'
    )
    root_rels = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{_PKG_RELS}">'
        f'<Relationship Id="rId1" Type="{_R}/officeDocument" Target="word/document.xml"/></Relationships>'
    )
    document_rels = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{_PKG_RELS}">'
        f'<Relationship Id="rId1" Type="{_R}/image" Target="media/i.{ext}"/></Relationships>'
    )
    document = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{_W}" xmlns:wp="{_WP}" xmlns:a="{_A}" xmlns:pic="{_PIC}" xmlns:r="{_R}">'
        f"<w:body><w:p><w:r><w:t>{TEXT}</w:t></w:r></w:p><w:p><w:r><w:drawing>"
        f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{_EMU}" cy="{_EMU}"/>'
        f'<wp:docPr id="1" name="Picture 1"/><a:graphic><a:graphicData uri="{_PIC}"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="1" name="i"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{_EMU}" cy="{_EMU}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        f"</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p></w:body></w:document>"
    )
    return [
        ("[Content_Types].xml", content_types.encode()),
        ("_rels/.rels", root_rels.encode()),
        ("word/_rels/document.xml.rels", document_rels.encode()),
        ("word/document.xml", document.encode()),
    ]


def docx_with_payload(path: Path, payload: bytes, ext: str = "emf") -> Path:
    """A DOCX (ECMA-376) with the paragraph TEXT and one inline picture: word/media/i.<ext> = payload.

    The picture is a member under word/media/ with its content type and its relationship, the way Word
    stores an EMF; every member is stored. Built in the test run only.
    """
    return write_zip(path, [*_docx_parts(ext), (DOCX_MEDIA.format(ext=ext), payload)], compression=zipfile.ZIP_STORED)
