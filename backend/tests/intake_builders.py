"""Builders for pre-check test files: ZIP packages, compound files and image headers, made in tmp_path.

Never committed as files. Below the compound file follow the shared builders of quick
261128-st4 (header-only images, EMF and WMF records, packages); no tests live here.
"""

import base64
import gzip
import struct
import urllib.parse
import warnings
import zipfile
import zlib
from pathlib import Path

ODT_MIMETYPE = b"application/vnd.oasis.opendocument.text"
CONTENT_TYPES = b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>'
DOCUMENT_XML = b'<?xml version="1.0"?><w:document xmlns:w="urn:w"><w:body/></w:document>'


def write_zip(path: Path, members: list[tuple[str, bytes]], *, compression: int = zipfile.ZIP_DEFLATED) -> Path:
    """A ZIP with these members in this order (duplicate names allowed, zipfile only warns)."""
    with warnings.catch_warnings(), zipfile.ZipFile(path, "w", compression=compression) as archive:
        warnings.simplefilter("ignore", UserWarning)  # "Duplicate name" is what some tests want
        for name, data in members:
            info = zipfile.ZipInfo(name)
            info.compress_type = compression
            archive.writestr(info, data)
    return path


def docx(path: Path, extra: list[tuple[str, bytes]] | None = None, *, compression: int = zipfile.ZIP_DEFLATED) -> Path:
    parts = [("[Content_Types].xml", CONTENT_TYPES), ("word/document.xml", DOCUMENT_XML), *(extra or [])]
    return write_zip(path, parts, compression=compression)


def odt(path: Path, manifest: bytes = b"<manifest:manifest/>") -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), ODT_MIMETYPE, compress_type=zipfile.ZIP_STORED)
        archive.writestr("content.xml", b"<office:document-content/>", compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("META-INF/manifest.xml", manifest, compress_type=zipfile.ZIP_DEFLATED)
    return path


def _central_entries(data: bytes) -> list[int]:
    """Offsets of every central directory header (PK\\x01\\x02)."""
    offsets = []
    at = data.find(b"PK\x01\x02")
    while at >= 0:
        offsets.append(at)
        at = data.find(b"PK\x01\x02", at + 1)
    return offsets


def patch_central(path: Path, index: int, *, file_size: int | None = None, compress_size: int | None = None,
                  flags: int | None = None, header_offset: int | None = None) -> None:  # fmt: skip
    """Rewrite declared fields of one central directory header in place."""
    data = bytearray(path.read_bytes())
    at = _central_entries(bytes(data))[index]
    if flags is not None:
        struct.pack_into("<H", data, at + 8, flags)
    if compress_size is not None:
        struct.pack_into("<I", data, at + 20, compress_size)
    if file_size is not None:
        struct.pack_into("<I", data, at + 24, file_size)
    if header_offset is not None:
        struct.pack_into("<I", data, at + 42, header_offset)
    path.write_bytes(bytes(data))


def header_offset_of(path: Path, index: int) -> int:
    data = path.read_bytes()
    at = _central_entries(data)[index]
    return struct.unpack_from("<I", data, at + 42)[0]


# Compound file ([MS-CFB] 2.2 header, 2.6 directory entry), version 3, 512 byte sectors.
_FREE = 0xFFFFFFFF
_END = 0xFFFFFFFE
_FATSECT = 0xFFFFFFFD
_NOSTREAM = 0xFFFFFFFF


def _entry(name: str, kind: int, child: int = _NOSTREAM, right: int = _NOSTREAM) -> bytes:
    encoded = (name + "\x00").encode("utf-16-le")
    field = encoded.ljust(64, b"\x00")
    rest = struct.pack("<HBBIII", len(encoded), kind, 1, _NOSTREAM, right, child)
    return (field + rest).ljust(128, b"\x00")


def compound_file(path: Path, streams: list[str]) -> Path:
    """A compound file whose directory lists these streams below the root; spans sectors as needed."""
    entries = [_entry("Root Entry", 5, child=1 if streams else _NOSTREAM)]
    for number, name in enumerate(streams, start=1):
        right = number + 1 if number < len(streams) else _NOSTREAM
        entries.append(_entry(name, 2, right=right))
    directory = b"".join(entries)
    directory += b"\x00" * (-len(directory) % 512)
    directory_sectors = len(directory) // 512
    fat = [_FATSECT]
    for number in range(directory_sectors):
        fat.append(number + 2 if number + 1 < directory_sectors else _END)
    fat += [_FREE] * (128 - len(fat))
    header = bytearray(512)
    header[0:8] = bytes.fromhex("d0cf11e0a1b11ae1")
    struct.pack_into("<HHHHH", header, 0x18, 0x3E, 3, 0xFFFE, 9, 6)
    struct.pack_into("<I", header, 0x2C, 1)  # one FAT sector
    struct.pack_into("<I", header, 0x30, 1)  # directory starts at sector 1
    struct.pack_into("<I", header, 0x38, 4096)
    struct.pack_into("<IIII", header, 0x3C, _END, 0, _END, 0)
    difat = [0] + [_FREE] * 108
    struct.pack_into("<109I", header, 0x4C, *difat)
    path.write_bytes(bytes(header) + struct.pack("<128I", *fat) + directory)
    return path


# Quick 261128-st4: header-only image builders and packages for the pixel pre-check
# (intake/imagecheck.py). Nothing here is decoded by the tests: the headers declare
# their sizes and carry at most a token of image data. The EMF and WMF records are
# hand built from the specifications field by field (Pillow writes them only on
# Windows); the section of the specification stands beside each one.

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    """PNG 1.2, 5.3: length, type, data, CRC-32 over type and data."""
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png_header(width: int, height: int, *, frames: int | None = None, idat: bool = True) -> bytes:
    """Signature, IHDR (8 bit RGB), an acTL before IDAT when frames is given, one byte of IDAT, IEND."""
    out = PNG_SIGNATURE + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    if frames is not None:
        out += _png_chunk(b"acTL", struct.pack(">II", frames, 0))
    if idat:
        out += _png_chunk(b"IDAT", b"\x00")
    return out + _png_chunk(b"IEND", b"")


def jpeg_header(width: int, height: int, *, sof: int = 0xC0) -> bytes:
    """SOI, one frame header (ITU T.81 B.2.2, one component), a minimal SOS (B.2.3), EOI."""
    frame = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    scan = b"\x01\x01\x00\x00\x3f\x00"
    return (
        b"\xff\xd8"
        + bytes((0xFF, sof))
        + struct.pack(">H", len(frame) + 2)
        + frame
        + b"\xff\xda"
        + struct.pack(">H", len(scan) + 2)
        + scan
        + b"\xff\xd9"
    )


def gif_header(screen_width: int, screen_height: int, frames: list[tuple[int, int]]) -> bytes:
    """GIF89a: logical screen without colour table, one image descriptor per frame, no image data, trailer."""
    out = b"GIF89a" + struct.pack("<HHBBB", screen_width, screen_height, 0, 0, 0)
    for width, height in frames:
        out += b"\x2c" + struct.pack("<HHHHB", 0, 0, width, height, 0) + b"\x02\x00"
    return out + b"\x3b"


def dib_header(width: int, height: int, *, compression: int = 1, core: bool = False) -> bytes:
    """BITMAPINFOHEADER (40 bytes, MS-WMF 2.2.2.3) or BITMAPCOREHEADER (12 bytes, 2.2.2.2); 1 is BI_RLE8."""
    if core:
        return struct.pack("<IHHHH", 12, width, height, 1, 8)
    return struct.pack("<IiiHHIIiiII", 40, width, height, 1, 8, compression, 2, 0, 0, 0, 0)


# RLE8 end of bitmap: two bytes that "decode" to a picture of any declared size.
RLE8_END = b"\x00\x01"

# MS-EMF 2.3.1: fixed part of each bitmap record and the record offset of offBmiSrc
# (2.3.1.1 ALPHABLEND 0x72, 2.3.1.2 BITBLT 0x4C, 2.3.1.3 MASKBLT 0x4E, 2.3.1.4 PLGBLT
# 0x4F, 2.3.1.5 SETDIBITSTODEVICE 0x50, 2.3.1.6 STRETCHBLT 0x4D, 2.3.1.7 STRETCHDIBITS
# 0x51, 2.3.1.8 TRANSPARENTBLT 0x74), and of offBmiMask for MASKBLT and PLGBLT.
EMF_FIXED = {0x4C: 100, 0x4D: 108, 0x4E: 128, 0x4F: 140, 0x50: 76, 0x51: 80, 0x72: 108, 0x74: 108}
EMF_BMI = {0x4C: 84, 0x4D: 84, 0x4E: 84, 0x4F: 96, 0x50: 48, 0x51: 48, 0x72: 84, 0x74: 84}
EMF_MASK = {0x4E: 112, 0x4F: 124}


def emf_record(kind: int, body: bytes) -> bytes:
    """MS-EMF 2.3: Type (u32), Size (u32, a multiple of 4, header included), the body padded to 4."""
    body += b"\x00" * (-len(body) % 4)
    return struct.pack("<II", kind, 8 + len(body)) + body


def emf_bitmap_record(kind: int, dib: bytes, *, mask: bytes | None = None) -> bytes:
    """One bitmap record of MS-EMF 2.3.1 with the DIB (and the mask DIB) behind its fixed part."""
    fixed = EMF_FIXED[kind]
    record = bytearray(fixed)
    struct.pack_into("<II", record, EMF_BMI[kind], fixed, len(dib))
    struct.pack_into("<II", record, EMF_BMI[kind] + 8, fixed + len(dib), 0)
    record += dib
    if mask is not None:
        struct.pack_into("<II", record, EMF_MASK[kind], len(record), len(mask))
        struct.pack_into("<II", record, EMF_MASK[kind] + 8, len(record) + len(mask), 0)
        record += mask
    record += b"\x00" * (-len(record) % 4)
    struct.pack_into("<II", record, 0, kind, len(record))
    return bytes(record)


def emf_plus_bitmap(width: int, height: int, *, continued: bool = False) -> bytes:
    """EMR_COMMENT (MS-EMF 2.3.3) carrying EMF+: EmfPlusObject (MS-EMFPLUS 2.3.5.1, ObjectType Image 5),
    EmfPlusImage of type Bitmap (2.2.1.4) and its EmfPlusBitmap header (2.2.2.2)."""
    image = struct.pack("<II", 0xDBC01002, 1) + struct.pack("<iiiII", width, height, width * 4, 0x0026200A, 0)
    flags = (0x8000 if continued else 0) | (5 << 8)
    plus = struct.pack("<HHII", 0x4008, flags, 12 + len(image), len(image)) + image
    data = b"EMF+" + plus
    return emf_record(0x46, struct.pack("<I", len(data)) + data)


def emf(records: list[bytes]) -> bytes:
    """EMR_HEADER (MS-EMF 2.3.4.2, 88 bytes, " EMF" at offset 40), the records, EMR_EOF (2.3.4.1)."""
    eof = emf_record(0x0E, struct.pack("<III", 0, 16, 20))
    body = b"".join(records) + eof
    header = struct.pack(
        "<II4i4iIIIIHHIIIiiii",
        1, 88, 0, 0, 63, 63, 0, 0, 1000, 1000, 0x464D4520, 0x10000, 88 + len(body), len(records) + 2,
        1, 0, 0, 0, 0, 1024, 768, 320, 240,
    )  # fmt: skip
    return header + body


def emf_with_dib(width: int, height: int, *, kind: int = 0x51, compression: int = 1, after: bytes = b"") -> bytes:
    """An EMF whose bitmap record of this kind declares a DIB of width x height; raw bytes may follow it."""
    dib = dib_header(width, height, compression=compression) + RLE8_END
    record = emf_bitmap_record(kind, dib, mask=dib if kind in EMF_MASK else None)
    return emf([record, after] if after else [record])


def wmf_record(function: int, params: bytes) -> bytes:
    """MS-WMF 2.3: RecordSize (u32, in 16 bit words, header included), RecordFunction (u16), parameters."""
    params += b"\x00" * (len(params) % 2)
    return struct.pack("<IH", (6 + len(params)) // 2, function) + params


def wmf(records: list[bytes], *, placeable: bool = True) -> bytes:
    """Optional placeable header (MS-WMF 2.3.2.3, key D7 CD C6 9A), META_HEADER (2.3.2.2), records, META_EOF."""
    body = b"".join(records) + struct.pack("<IH", 3, 0)
    header = struct.pack("<HHHIHIH", 1, 9, 0x0300, (18 + len(body)) // 2, 0, 3, 0)
    if not placeable:
        return header + body
    words = struct.pack("<IHhhhhHI", 0x9AC6CDD7, 0, 0, 0, 1000, 1000, 1440, 0)
    checksum = 0
    for (word,) in struct.iter_unpack("<H", words):
        checksum ^= word
    return words + struct.pack("<H", checksum) + header + body


# MS-WMF 2.3.1: bytes of parameters in front of the DIB, behind the 6 byte record header.
WMF_BEFORE_DIB = {0x0F43: 22, 0x0B41: 20, 0x0940: 16, 0x0D33: 18}


def wmf_with_dib(
    width: int, height: int, *, function: int = 0x0F43, after: bytes = b"", placeable: bool = True
) -> bytes:
    """A WMF with one DIB record: META_STRETCHDIB (2.3.1.3, DIB at 28), META_DIBSTRETCHBLT (2.3.1.3,
    at 26), META_DIBBITBLT (2.3.1.2, at 22) or META_SETDIBTODEV (2.3.1.4, at 24), parameters zero."""
    dib = dib_header(width, height) + RLE8_END
    records = [wmf_record(function, b"\x00" * WMF_BEFORE_DIB[function] + dib)]
    if after:
        records.append(after)
    return wmf(records, placeable=placeable)


def svg_with_uri(payload: bytes, mime: str = "image/png", *, encoding: str = "base64") -> bytes:
    """An SVG whose one image element points at a data URI of the payload (base64 or percent encoded)."""
    if encoding == "base64":
        uri = f"data:{mime};base64," + base64.b64encode(payload).decode("ascii")
    else:
        uri = f"data:{mime}," + urllib.parse.quote_from_bytes(payload, safe="")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
        f'<image width="1" height="1" xlink:href="{uri}"/></svg>'
    ).encode()


def gzip_member(data: bytes) -> bytes:
    """One gzip member (RFC 1952) as SVGZ, EMZ and WMZ store it."""
    return gzip.compress(data, mtime=0)


# Quick 261128-v47: hand built from the specifications, header only, nothing decoded.


def bmp_header(width: int, height: int, dib_size: int = 40, *, planes: int = 1, bits: int = 24) -> bytes:
    """BMP file header (14 bytes, "BM") and a DIB header of dib_size bytes: BITMAPCOREHEADER (12, u16
    width and height) or BITMAPINFOHEADER, the OS/2 2.x header (16 to 64) and their successors (i32
    width and height), no pixel data. Any other dib_size writes the i32 layout with that size field."""
    if dib_size == 12:
        dib = struct.pack("<IHHHH", 12, width, height, planes, bits)
    else:
        dib = struct.pack("<IiiHH", dib_size, width, height, planes, bits).ljust(max(dib_size, 16), b"\x00")
    return b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, 14 + len(dib)) + dib


def tiff_ifd_chain(count: int, entries: int) -> bytes:
    """A little endian TIFF (TIFF 6.0, section 2) of count chained IFDs, each with entries entries:
    ImageWidth 1 and ImageLength 1 (LONG), then private SHORT tags; every IFD a 1x1 image."""
    size = 2 + 12 * entries + 4
    body = struct.pack("<HHII", 256, 4, 1, 1) + struct.pack("<HHII", 257, 4, 1, 1)
    body += struct.pack("<HHII", 0x8000, 3, 1, 0) * (entries - 2)
    ifds = []
    for number in range(count):
        following = 8 + (number + 1) * size if number + 1 < count else 0
        ifds.append(struct.pack("<H", entries) + body + struct.pack("<I", following))
    return b"II*\x00" + struct.pack("<I", 8) + b"".join(ifds)


def gif_tiny_frames(size_bytes: int) -> bytes:
    """GIF89a with a 1x1 screen and as many 1x1 frames as fit into size_bytes (GIF 89a, 20 and 22):
    descriptor, LZW minimum code size, one 1 byte data sub-block, terminator; then the trailer."""
    frame = b"\x2c" + struct.pack("<HHHHB", 0, 0, 1, 1, 0) + b"\x02\x01\x00\x00"
    head = b"GIF89a" + struct.pack("<HHBBB", 1, 1, 0, 0, 0)
    return head + frame * ((size_bytes - len(head) - 1) // len(frame)) + b"\x3b"


def gif_short_sub_blocks(size_bytes: int) -> bytes:
    """GIF89a with one 1x1 frame whose data chain is a flood of 1 byte sub-blocks up to size_bytes."""
    head = b"GIF89a" + struct.pack("<HHBBB", 1, 1, 0, 0, 0) + b"\x2c" + struct.pack("<HHHHB", 0, 0, 1, 1, 0) + b"\x02"
    return head + b"\x01\x00" * ((size_bytes - len(head) - 2) // 2) + b"\x00\x3b"


def png_with_chunks(size_bytes: int) -> bytes:
    """PNG with a 1x1 IHDR, then empty tEXt chunks (12 bytes each, PNG 1.2, 5.3) up to size_bytes in
    front of one IDAT and IEND."""
    head = PNG_SIGNATURE + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    tail = _png_chunk(b"IDAT", b"\x00") + _png_chunk(b"IEND", b"")
    text = _png_chunk(b"tEXt", b"")
    return head + text * ((size_bytes - len(head) - len(tail)) // len(text)) + tail


FONT_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font"


def docx_with_fonts(path: Path, fonts: list[bytes]) -> Path:
    """A DOCX with embedded obfuscated fonts as Word writes them (ECMA-376 Part 1, 17.8.1):
    word/fonts/fontN.odttf, Default odttf of type obfuscatedFont in [Content_Types].xml,
    word/fontTable.xml and the font relationships in word/_rels/fontTable.xml.rels."""
    content_types = (
        b'<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        b'<Default Extension="odttf" ContentType="application/vnd.openxmlformats-officedocument.obfuscatedFont"/>'
        b'<Default Extension="xml" ContentType="application/xml"/></Types>'
    )
    relationships = "".join(
        f'<Relationship Id="rId{number}" Type="{FONT_TYPE}" Target="fonts/font{number}.odttf"/>'
        for number in range(1, len(fonts) + 1)
    )
    rels = (
        '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{relationships}</Relationships>"
    ).encode()
    font_table = b'<?xml version="1.0"?><w:fonts xmlns:w="urn:w"/>'
    members = [("[Content_Types].xml", content_types), ("word/document.xml", DOCUMENT_XML),
               ("word/fontTable.xml", font_table), ("word/_rels/fontTable.xml.rels", rels)]  # fmt: skip
    members += [(f"word/fonts/font{number}.odttf", data) for number, data in enumerate(fonts, start=1)]
    return write_zip(path, members)


def scramble_near_the_end(path: Path, name: str, back: int = 64) -> None:
    """Flip 8 bytes of the stored (compressed) data of one member, back bytes before its end."""
    data = bytearray(path.read_bytes())
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo(name)
    name_length, extra_length = struct.unpack_from("<HH", data, info.header_offset + 26)
    end = info.header_offset + 30 + name_length + extra_length + info.compress_size
    data[end - back : end - back + 8] = bytes(byte ^ 0x5A for byte in data[end - back : end - back + 8])
    path.write_bytes(bytes(data))


def break_deflate_start(path: Path, name: str, value: int = 0xFF) -> None:
    """Set the first stored data byte of one member (found through its local header): 0xFF is
    BFINAL 1 with the reserved BTYPE 11 (RFC 1951, 3.2.3), zlib answers "invalid block type"."""
    data = bytearray(path.read_bytes())
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo(name)
    name_length, extra_length = struct.unpack_from("<HH", data, info.header_offset + 26)
    data[info.header_offset + 30 + name_length + extra_length] = value
    path.write_bytes(bytes(data))


def docx_package(path: Path, media: list[bytes], extra: list[tuple[str, bytes]] | None = None) -> Path:
    """A DOCX with [Content_Types].xml, word/document.xml and the images under word/media/."""
    members = [(f"word/media/image{number}.bin", data) for number, data in enumerate(media, start=1)]
    return docx(path, [*members, *(extra or [])])


# Well formed parts with their namespaces: the XML check of the pre-check reads them.
ODT_CONTENT = (
    b'<?xml version="1.0"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"/>'
)
ODT_MANIFEST = (
    b'<?xml version="1.0"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>'
)


def odt_package(path: Path, pictures: list[bytes], extra: list[tuple[str, bytes]] | None = None) -> Path:
    """An ODT: mimetype first and stored, content.xml, META-INF/manifest.xml, the images under Pictures/."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), ODT_MIMETYPE, compress_type=zipfile.ZIP_STORED)
        archive.writestr("content.xml", ODT_CONTENT, compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("META-INF/manifest.xml", ODT_MANIFEST, compress_type=zipfile.ZIP_DEFLATED)
        for number, data in enumerate(pictures, start=1):
            archive.writestr(f"Pictures/{number:04d}.bin", data, compress_type=zipfile.ZIP_DEFLATED)
        for name, data in extra or []:
            archive.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    return path


def bufi_images() -> list[bytes]:
    """The image set of BMBF_BuFI-2024_Hauptband (run 46177278034): 6 PNG and 261 JPEG, the largest
    2248x2508, together 158,066,624 pixels (measured 158,065,325)."""
    rest = [png_header(760, 754) for _ in range(6)] + [jpeg_header(760, 754) for _ in range(260)]
    return [jpeg_header(2248, 2508), *rest]


def bomb_images() -> list[bytes]:
    """The image set of 1800107_pdf.odt/.docx (run 46177278034): 144 PNG, the largest 12080x672,
    together 945,648,640 pixels (measured 945,375,721)."""
    return [png_header(12080, 672)] + [png_header(2560, 2561) for _ in range(143)]


# Quick 261129-74c: hand built from the specifications, header only, nothing decoded.


def tiff_ifd(entries: list[tuple[int, int, int, int]], order: str = "<") -> bytes:
    """A TIFF (TIFF 6.0, section 2) with one IFD of these (tag, type, count, value) entries in this
    order, values stored in the entry (SHORT left justified), little ("<") or big (">") endian."""
    out = struct.pack(order + "H", len(entries))
    for tag, kind, count, value in entries:
        field = struct.pack(order + "H", value) + b"\x00\x00" if kind == 3 else struct.pack(order + "I", value)
        out += struct.pack(order + "HHI", tag, kind, count) + field
    head = b"II*\x00" if order == "<" else b"MM\x00*"
    return head + struct.pack(order + "I", 8) + out + struct.pack(order + "I", 0)


# The APP0 segment of the review probe (JFIF 1.01, ITU T.871): 16 bytes with its length field.
JPEG_PROBE_APP0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
JPEG_EMPTY_COM = b"\xff\xfe\x00\x02"  # COM (ITU T.81 B.2.4.5) with no comment bytes
JPEG_SCAN = b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00"  # SOS (B.2.3), one component


def jpeg_frame(width: int, height: int, *, length: int = 11, components: int = 1) -> bytes:
    """SOF0 (ITU T.81 B.2.2): length, precision 8, height, width, Nf, then 3 bytes per component,
    cut or zero padded to the declared length."""
    body = struct.pack(">BHHB", 8, height, width, components) + b"\x01\x11\x00" * components
    return b"\xff\xc0" + struct.pack(">H", length) + body[: length - 2].ljust(length - 2, b"\x00")


def jpeg_with_junk(width: int, height: int, runs: int, junk: bytes = b"\x00") -> bytes:
    """SOI, the probe APP0, runs times (junk, an empty COM marker), SOF0 of width x height, SOS: each
    run is extraneous data that libjpeg next_marker skips with one JWRN_EXTRANEOUS_DATA warning."""
    return b"\xff\xd8" + JPEG_PROBE_APP0 + (junk + JPEG_EMPTY_COM) * runs + jpeg_frame(width, height) + JPEG_SCAN


def os2_array(bitmap: bytes) -> bytes:
    """An OS/2 bitmap array: "BA", size (u32), offset of the next array header (u32, 0 = last),
    screen width and height (u16 each), 14 bytes, then the first bitmap file ("BM")."""
    return b"BA" + struct.pack("<IIHH", 14 + len(bitmap), 0, 0, 0) + bitmap


def apng(width: int, height: int, frames: int, *, fctl_first: bool, extra_actl: int | None = None) -> bytes:
    """APNG 1.0: IHDR, acTL with num_frames (a second acTL when extra_actl is given), an fcTL before
    the first IDAT when fctl_first (the default image is frame 1), one byte of IDAT, IEND."""
    out = PNG_SIGNATURE + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    out += _png_chunk(b"acTL", struct.pack(">II", frames, 0))
    if extra_actl is not None:
        out += _png_chunk(b"acTL", struct.pack(">II", extra_actl, 0))
    if fctl_first:
        out += _png_chunk(b"fcTL", struct.pack(">IIIIIHHBB", 0, width, height, 0, 0, 1, 10, 0, 0))
    return out + _png_chunk(b"IDAT", b"\x00") + _png_chunk(b"IEND", b"")


# Quick 261129-82f: hand built from the specifications, header only, nothing decoded.


def jpeg_with_short_segment(marker: int, length: int, width: int, height: int) -> bytes:
    """SOI, one segment FF marker with only its 2 length bytes (ITU T.81 B.1.1.4; a length below 2
    is bogus), SOF0 of width x height, SOS."""
    return b"\xff\xd8" + bytes((0xFF, marker)) + struct.pack(">H", length) + jpeg_frame(width, height) + JPEG_SCAN


def jpeg_after_soi(jpeg: bytes, segment: bytes) -> bytes:
    """A JPEG with segment inserted right after its SOI (as the review probe jpeg_com_len0)."""
    assert jpeg.startswith(b"\xff\xd8")
    return jpeg[:2] + segment + jpeg[2:]


def bmp_with_dib_size(bmp: bytes, size: int) -> bytes:
    """A BMP (file header 14, BITMAPINFOHEADER and pixels, e.g. from Pillow) rewritten with a DIB
    header of size bytes (zero padded or cut, size field set), the offset to the pixels moved along,
    as the review probe make_probes.bmp_with."""
    (dib,) = struct.unpack_from("<I", bmp, 14)
    pixels = bmp[14 + dib :]
    header = bytearray(bmp[14 : 14 + dib].ljust(size, b"\x00")[:size])
    struct.pack_into("<I", header, 0, size)
    offset = 14 + size
    return b"BM" + struct.pack("<IHHI", offset + len(pixels), 0, 0, offset) + bytes(header) + pixels


def _fctl(sequence: int, width: int, height: int) -> bytes:
    """APNG 1.0 fcTL: sequence, width, height, x and y offset, delay 1/10 s, dispose and blend 0."""
    return _png_chunk(b"fcTL", struct.pack(">IIIIIHHBB", sequence, width, height, 0, 0, 1, 10, 0, 0))


def apng_frames(width: int, height: int, actl: int, frames: int, *, fctl_first: bool, iend: bool = True) -> bytes:
    """APNG 1.0: IHDR, acTL with num_frames actl, an fcTL before the first IDAT when fctl_first, an
    IDAT with a zlib stream of one row (filter byte, RGB), then frames times (fcTL, fdAT with its 4
    byte sequence number and the same stream), IEND unless iend is False."""
    row = zlib.compress(bytes(1 + 3 * width))
    out = [PNG_SIGNATURE + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))]
    out.append(_png_chunk(b"acTL", struct.pack(">II", actl, 0)))
    sequence = 0
    if fctl_first:
        out.append(_fctl(sequence, width, height))
        sequence += 1
    out.append(_png_chunk(b"IDAT", row))
    for _ in range(frames):
        out.append(_fctl(sequence, width, height))
        out.append(_png_chunk(b"fdAT", struct.pack(">I", sequence + 1) + row))
        sequence += 2
    if iend:
        out.append(_png_chunk(b"IEND", b""))
    return b"".join(out)


def apng_with_chunks(size_bytes: int) -> bytes:
    """APNG with a 1x1 IHDR, acTL 1, one IDAT, then empty tEXt chunks (12 bytes each) up to size_bytes
    in front of IEND: a chunk flood behind the first IDAT."""
    head = PNG_SIGNATURE + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    head += _png_chunk(b"acTL", struct.pack(">II", 1, 0)) + _png_chunk(b"IDAT", zlib.compress(bytes(4)))
    tail = _png_chunk(b"IEND", b"")
    text = _png_chunk(b"tEXt", b"")
    return head + text * ((size_bytes - len(head) - len(tail)) // len(text)) + tail


# The members of an ODT in front of a lying member: mimetype first, all stored.
ODT_MEMBERS = [("mimetype", ODT_MIMETYPE), ("META-INF/manifest.xml", ODT_MANIFEST), ("content.xml", ODT_CONTENT)]
_MIB = 1024 * 1024
_DOS_DATE = 0x0021  # 1980-01-01 (APPNOTE 4.4.6)


def _local_header(name: bytes, method: int, crc: int, packed: int, size: int) -> bytes:
    """APPNOTE 4.3.7 local file header, version 2.0, no flags, no extra field."""
    return struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, method, 0, _DOS_DATE, crc, packed, size, len(name), 0) + name


def _central_header(name: bytes, method: int, crc: int, packed: int, size: int, offset: int) -> bytes:
    """APPNOTE 4.3.12 central directory header for the local header at offset."""
    fields = (0x02014B50, 20, 20, 0, method, 0, _DOS_DATE, crc, packed, size, len(name), 0, 0, 0, 0, 0, offset)
    return struct.pack("<IHHHHHHIIIHHHHHII", *fields) + name


def lying_member_zip(
    path: Path,
    members: list[tuple[str, bytes]],
    name: str,
    head: bytes,
    zeros: int,
    declared: int,
    *,
    crc_ok: bool = True,
) -> Path:
    """A ZIP written by hand (APPNOTE 4.3): the members stored, then name deflated from head and
    zeros zero bytes behind it, declaring file_size declared and the CRC-32 over the first declared
    bytes (one bit flipped unless crc_ok). The deflate stream is written while it is made: one
    compressobj, 1 MiB zero blocks each closed with Z_FULL_FLUSH; once two consecutive flushed
    pieces are byte equal, that piece is repeated. Never more than 1 MiB of zeros in memory."""
    assert len(head) <= declared <= len(head) + zeros
    block = bytes(_MIB)
    crc = zlib.crc32(head[:declared])
    left = declared - len(head)
    while left > 0:
        crc = zlib.crc32(block[: min(left, _MIB)], crc)
        left -= _MIB
    crc = crc if crc_ok else crc ^ 1
    directory = b""
    with path.open("wb") as out:
        for member_name, data in members:
            encoded, offset, member_crc = member_name.encode(), out.tell(), zlib.crc32(data)
            out.write(_local_header(encoded, 0, member_crc, len(data), len(data)) + data)
            directory += _central_header(encoded, 0, member_crc, len(data), len(data), offset)
        encoded, offset = name.encode(), out.tell()
        out.write(_local_header(encoded, 8, crc, 0, declared))  # compressed size patched below
        start = out.tell()
        compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
        first = min(zeros, _MIB)
        out.write(compressor.compress(head + block[:first]) + compressor.flush(zlib.Z_FULL_FLUSH))
        remaining, previous, repeating = zeros - first, b"", False
        while remaining >= _MIB:
            if not repeating:
                piece = compressor.compress(block) + compressor.flush(zlib.Z_FULL_FLUSH)
                repeating, previous = piece == previous, piece
            out.write(previous)
            remaining -= _MIB
        out.write(compressor.compress(block[:remaining]) + compressor.flush())
        packed = out.tell() - start
        directory += _central_header(encoded, 8, crc, packed, declared, offset)
        directory_at = out.tell()
        out.seek(offset + 18)
        out.write(struct.pack("<I", packed))
        out.seek(directory_at)
        count = len(members) + 1
        out.write(directory + struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, count, count, len(directory), directory_at, 0))
    return path
