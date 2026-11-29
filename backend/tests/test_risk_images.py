"""The builders of the LibreOffice risk proof (quick 261129-7ze), checked with independent readers.

The packages are read with zipfile and lxml (relationships and namespaces resolved here, not taken
from the builder), the image bytes with Pillow; the image check (intake/imagecheck.py) is never
imported: it has its own tests, and the proof pairs its count with what LibreOffice did.
"""

import hashlib
import io
import struct
import zipfile
import zlib
from pathlib import Path

import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned
from PIL import Image

# The zip check is imported for the compact members only (quick 261129-aq1): it is not the subject
# of the proof, it shows that the product would let them through to the image check.
from pii_redaction_backend.intake import zipcheck
from pii_redaction_backend.intake.limits import ZIP_RATIO_MIN_BYTES
from tests import risk_images
from tests.risk_images import CASES

SIDE = 64

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
DRAW = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
XLINK = "http://www.w3.org/1999/xlink"
MANIFEST = "urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True)


def _xml(archive: zipfile.ZipFile, name: str) -> etree._Element:
    return etree.fromstring(archive.read(name), _PARSER)


def _decoded(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


# -- packages ----------------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["png", "jpeg", "bmp", "tiff", "gif"])
def test_the_docx_references_its_one_image(tmp_path: Path, fmt: str) -> None:
    data = risk_images.pillow(fmt, 16)
    ext = risk_images.EXTENSIONS[fmt]
    path = risk_images.docx_with_image(tmp_path / "x.docx", data, ext)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        document = _xml(archive, "word/document.xml")
        inlines = document.findall(f".//{{{WP}}}inline")
        assert len(inlines) == 1
        assert inlines[0].find(f"{{{A}}}graphic/{{{A}}}graphicData/{{{PIC}}}pic") is not None
        blips = document.findall(f".//{{{A}}}blip")
        assert len(blips) == 1
        rid = blips[0].get(f"{{{R}}}embed")
        rels = _xml(archive, "word/_rels/document.xml.rels")
        targets = [rel.get("Target") for rel in rels.findall(f"{{{PKG_RELS}}}Relationship") if rel.get("Id") == rid]
        assert len(targets) == 1
        assert targets[0] is not None
        assert archive.read(f"word/{targets[0]}") == data
        root_rels = _xml(archive, "_rels/.rels")
        assert [rel.get("Target") for rel in root_rels] == ["word/document.xml"]
        types = _xml(archive, "[Content_Types].xml")
        defaults = {node.get("Extension") for node in types.findall(f"{{{CT}}}Default")}
        assert {"rels", "xml", ext} <= defaults
    assert _decoded(data).size == (16, 16)


def test_the_odt_references_its_one_image(tmp_path: Path) -> None:
    data = risk_images.pillow("png", 16)
    path = risk_images.odt_with_image(tmp_path / "x.odt", data, "png")
    with zipfile.ZipFile(path) as archive:
        first = archive.infolist()[0]
        assert first.filename == "mimetype"
        assert first.compress_type == zipfile.ZIP_STORED
        assert archive.read("mimetype") == b"application/vnd.oasis.opendocument.text"
        content = _xml(archive, "content.xml")
        images = content.findall(f".//{{{DRAW}}}image")
        assert len(images) == 1
        href = images[0].get(f"{{{XLINK}}}href")
        assert href == "Pictures/i.png"
        assert archive.read(href) == data
        manifest = _xml(archive, "META-INF/manifest.xml")
        paths = {entry.get(f"{{{MANIFEST}}}full-path") for entry in manifest}
        assert paths == {"/", "content.xml", "Pictures/i.png"}


# -- ordinary images ---------------------------------------------------------------------


@pytest.mark.parametrize("fmt", ["png", "jpeg", "bmp", "tiff", "gif"])
def test_the_pillow_images_decode_to_the_declared_size(fmt: str) -> None:
    image = _decoded(risk_images.pillow(fmt, SIDE))
    assert image.size == (SIDE, SIDE)
    assert image.mode == ("P" if fmt == "gif" else "RGB")


def _palette(case: risk_images.Case) -> bool:
    return case.fmt == "gif" or case.family == risk_images.RLE_FAMILY


def test_every_baseline_and_control_builder_decodes() -> None:
    for case in CASES:
        if case.role == "case":
            continue
        image = _decoded(case.make(SIDE))
        side = 16 if case.role == "baseline" else SIDE
        assert image.size == (side, side), case.name
        assert image.mode == ("P" if _palette(case) else "RGB"), case.name


# -- TIFF --------------------------------------------------------------------------------


def _ifd_tags(data: bytes) -> list[tuple[int, int]]:
    assert data.startswith(b"II*\x00")
    (offset,) = struct.unpack_from("<I", data, 4)
    (count,) = struct.unpack_from("<H", data, offset)
    tags = []
    for entry in range(offset + 2, offset + 2 + 12 * count, 12):
        tag, kind, _n = struct.unpack_from("<HHI", data, entry)
        value = struct.unpack_from("<I" if kind == 4 else "<H", data, entry + 8)[0]
        tags.append((tag, value))
    return tags


def test_the_deduplicated_tiff_decodes_with_pillow() -> None:
    image = _decoded(risk_images.tiff_dup(SIDE, small_first=True, dedup=True))
    assert image.size == (SIDE, SIDE)
    assert image.mode == "RGB"


@pytest.mark.parametrize("small_first", [True, False])
def test_the_duplicate_tiff_holds_both_sizes_twice(small_first: bool) -> None:
    tags = _ifd_tags(risk_images.tiff_dup(SIDE, small_first=small_first))
    widths = [value for tag, value in tags if tag == 256]
    lengths = [value for tag, value in tags if tag == 257]
    expected = [16, SIDE] if small_first else [SIDE, 16]
    assert widths == expected
    assert lengths == expected


# -- JPEG --------------------------------------------------------------------------------


def _app0_end(data: bytes) -> int:
    assert data[2:4] == b"\xff\xe0"
    return 4 + struct.unpack_from(">H", data, 4)[0]


def test_the_junk_runs_stand_right_after_app0() -> None:
    plain = risk_images.pillow("jpeg", SIDE)
    junk = risk_images.jpeg_junk(SIDE, 10)
    end = _app0_end(plain)
    run = b"\x00\xff\xfe\x00\x02"
    assert junk[end : end + 10 * len(run)] == run * 10
    assert junk[:end] + junk[end + 10 * len(run) :] == plain


def test_the_junk_jpeg_decodes_with_pillow() -> None:
    assert _decoded(risk_images.jpeg_junk(SIDE, 10)).size == (SIDE, SIDE)


@pytest.mark.parametrize(("kind", "length", "components"), [("length", 12, 1), ("nf0", 8, 0)])
def test_the_bad_sof_stands_after_app0(kind: str, length: int, components: int) -> None:
    plain = risk_images.pillow("jpeg", SIDE)
    data = risk_images.jpeg_sof_bad(SIDE, kind)
    end = _app0_end(plain)
    assert data[end : end + 2] == b"\xff\xc0"
    got_length, precision, height, width, nf = struct.unpack_from(">HBHHB", data, end + 2)
    assert (got_length, precision, height, width, nf) == (length, 8, SIDE, SIDE, components)
    assert data[:end] + data[end + 2 + length :] == plain


@pytest.mark.parametrize(("marker", "length"), [(0xFE, 0), (0xE1, 1), (0xDB, 0)])
def test_the_short_segment_follows_the_soi(marker: int, length: int) -> None:
    plain = risk_images.pillow("jpeg", SIDE)
    data = risk_images.jpeg_short(SIDE, marker, length)
    assert data == b"\xff\xd8" + bytes([0xFF, marker]) + struct.pack(">H", length) + plain[2:]


@pytest.mark.parametrize(("marker", "length"), [(0xFE, 0), (0xE1, 1)])
def test_pillow_reads_the_short_app_and_com_jpeg(marker: int, length: int) -> None:
    assert _decoded(risk_images.jpeg_short(SIDE, marker, length)).size == (SIDE, SIDE)


def test_pillow_refuses_the_dqt_length_0_jpeg() -> None:
    with pytest.raises((OSError, SyntaxError, ValueError)):
        _decoded(risk_images.jpeg_short(SIDE, 0xDB, 0))


# -- BMP ---------------------------------------------------------------------------------


@pytest.mark.parametrize("size", [12, 40, 64, 108, 124])
def test_the_bmp_with_a_dib_size_pillow_knows_decodes(size: int) -> None:
    image = _decoded(risk_images.bmp_dib(SIDE, size))
    assert image.size == (SIDE, SIDE)


@pytest.mark.parametrize("size", [12, 14, 16, 20, 40, 64, 108, 124, 128, 200])
def test_every_bmp_has_its_size_field_and_pixel_offset(size: int) -> None:
    data = risk_images.bmp_dib(SIDE, size)
    assert data[:2] == b"BM"
    file_size, offset = struct.unpack_from("<I4xI", data, 2)
    assert file_size == len(data)
    assert offset == 14 + size
    assert struct.unpack_from("<I", data, 14)[0] == size
    row = (SIDE * 3 + 3) // 4 * 4
    assert len(data) == offset + row * SIDE


@pytest.mark.parametrize(("planes", "bits"), [(0, 24), (7, 24), (1, 3)])
def test_the_implausible_bmp_fields_are_set(planes: int, bits: int) -> None:
    data = risk_images.bmp_dib(SIDE, 40, planes=planes, bits=bits)
    assert struct.unpack_from("<iiHH", data, 18) == (SIDE, SIDE, planes, bits)


def test_the_bitmap_array_chains_two_headers() -> None:
    data = risk_images.bmp_ba_small_first(SIDE)
    assert data[:2] == b"BA"
    (next_header,) = struct.unpack_from("<I", data, 6)
    assert data[next_header : next_header + 2] == b"BA"
    assert struct.unpack_from("<I", data, next_header + 6)[0] == 0
    assert data[14:16] == b"BM"
    assert struct.unpack_from("<ii", data, 14 + 18) == (16, 16)
    assert data[next_header + 14 : next_header + 16] == b"BM"
    assert struct.unpack_from("<ii", data, next_header + 14 + 18) == (SIDE, SIDE)
    # bfOffBits from the start of the file (OS/2 array), the pixels of each bitmap in the member.
    for header in (14, next_header + 14):
        assert struct.unpack_from("<I", data, header + 10)[0] < len(data)


# Quick 261129-aq1: the output of bmp_ba_small_first at side 64 before its refactor onto
# _bitmap_array (sha256 and length taken with the builder of commit 31a8049).
BA_SMALL_FIRST_64_SHA256 = "69cf2d097591cae0a669d51f690748ba3232032a6636c0d25ae11f8e3ad562f2"
BA_SMALL_FIRST_64_BYTES = 13_192


def test_the_bitmap_array_stays_byte_identical() -> None:
    data = risk_images.bmp_ba_small_first(SIDE)
    assert len(data) == BA_SMALL_FIRST_64_BYTES
    assert hashlib.sha256(data).hexdigest() == BA_SMALL_FIRST_64_SHA256


# -- compact BMP (RLE), stream twin and deflate TIFF (quick 261129-aq1) --------------------

RISK_SIDE = 8000
DIB = 14
COMPACT = (
    "base_bmp_rle8",
    "ctl_bmp_rle8",
    "bmp_rle4_valid",
    "bmp_rle8_planes_0",
    "bmp_rle8_planes_7",
    "bmp_rle8_bits_3",
    "bmp_ba_rle8_large_second",
    "ctl_tiff_deflate",
)


def _dib_fields(data: bytes, at: int = 0) -> tuple[int, ...]:
    """(width, height, planes, bit count, compression, size image, colours used) of the DIB at at."""
    return struct.unpack_from("<iiHHII8xI", data, at + DIB + 4)


def _rle_rows(body: bytes) -> list[int]:
    """Pixels per row of an RLE8/RLE4 body by its own walk: (count, value) pairs, 00 00 end of line,
    00 01 end of bitmap; absolute and delta escapes are not expected and fail the walk."""
    rows, pixels, position = [], 0, 0
    while True:
        count, value = body[position], body[position + 1]
        position += 2
        if count:
            pixels += count
            continue
        assert value in (0, 1), f"escape {value} at {position}"
        rows.append(pixels)
        pixels = 0
        if value == 1:
            assert position == len(body)
            return rows


@pytest.mark.parametrize(("bits", "compression"), [(8, 1), (4, 2)])
def test_the_rle_bmp_decodes_with_pillow(bits: int, compression: int) -> None:
    data = risk_images.bmp_rle(SIDE, bits=bits)
    image = _decoded(data)
    assert image.size == (SIDE, SIDE)
    assert image.mode == "P"
    assert image.getpixel((0, SIDE - 1)) != 0
    entries = 2**bits
    width, height, planes, count, got_compression, size_image, used = _dib_fields(data)
    assert (width, height, planes, count, got_compression, used) == (SIDE, SIDE, 1, bits, compression, entries)
    offset = struct.unpack_from("<I", data, 10)[0]
    assert offset == 14 + 40 + 4 * entries
    assert size_image == len(data) - offset


@pytest.mark.parametrize("bits", [8, 4])
def test_the_rle_body_at_8000_is_compact_and_every_row_is_whole(bits: int) -> None:
    data = risk_images.bmp_rle(RISK_SIDE, bits=bits)
    body = data[struct.unpack_from("<I", data, 10)[0] :]
    assert len(body) < ZIP_RATIO_MIN_BYTES
    assert body.endswith(b"\x00\x01")
    assert _rle_rows(body) == [RISK_SIDE] * RISK_SIDE


@pytest.mark.parametrize(
    ("options", "planes", "count", "entries"),
    [({"planes": 0}, 0, 8, 256), ({"planes": 7}, 7, 8, 256), ({"bit_count": 3}, 1, 3, 8)],
)
def test_the_implausible_rle_fields_are_set(options: dict[str, int], planes: int, count: int, entries: int) -> None:
    data = risk_images.bmp_rle(SIDE, **options)
    assert struct.unpack_from("<HH", data, DIB + 12) == (planes, count)
    _w, _h, _p, _c, compression, _size, used = _dib_fields(data)
    assert (compression, used) == (1, entries)
    assert struct.unpack_from("<I", data, 10)[0] == 14 + 40 + 4 * entries


def test_the_rle_bitmap_array_chains_to_an_rle_second() -> None:
    data = risk_images.bmp_ba_rle8_large_second(SIDE)
    assert data[:2] == b"BA"
    (next_header,) = struct.unpack_from("<I", data, 6)
    assert data[next_header : next_header + 2] == b"BA"
    assert struct.unpack_from("<I", data, next_header + 6)[0] == 0
    assert data.count(b"BA", 0, next_header + 2) == 2
    assert _dib_fields(data, 14)[:5] == (16, 16, 1, 24, 0)
    second = next_header + 14
    assert data[second : second + 2] == b"BM"
    assert _dib_fields(data, second)[:5] == (SIDE, SIDE, 1, 8, 1)
    # bfOffBits from the start of the file: the RLE body of the second bitmap ends the member.
    offset = struct.unpack_from("<I", data, second + 10)[0]
    assert _rle_rows(data[offset:]) == [SIDE] * SIDE


def test_the_stream_twin_has_the_size_without_a_readable_header() -> None:
    data = risk_images.bmp_stream_twin(SIDE)
    assert data[:2] == b"BM"
    assert struct.unpack_from("<I", data, 14)[0] == 0x7FFFFFF0
    row = (SIDE * 3 + 3) // 4 * 4
    assert len(data) == 14 + 4 + row * SIDE
    assert struct.unpack_from("<I", data, 10)[0] == 18
    assert data[18:] == bytes(row * SIDE)


def test_the_deflate_tiff_decodes_with_pillow() -> None:
    image = _decoded(risk_images.tiff_deflate(SIDE))
    assert image.size == (SIDE, SIDE)
    assert image.mode == "RGB"
    assert image.info.get("compression") in {"tiff_adobe_deflate", "tiff_deflate"}
    assert image.getpixel((0, 0)) == (200, 40, 40)


def test_the_compact_members_pass_the_zip_check(tmp_path: Path) -> None:
    by_name = {case.name: case for case in CASES}
    for name in COMPACT:
        case = by_name[name]
        data = case.make(RISK_SIDE)
        assert len(data) < ZIP_RATIO_MIN_BYTES, name
        path = risk_images.docx_with_image(tmp_path / f"{name}.docx", data, risk_images.EXTENSIONS[case.fmt])
        # The product would reach the image check: the zip check refuses nothing here.
        assert zipcheck.check_zip(path).entries == 5, name


# -- APNG --------------------------------------------------------------------------------


def _chunks(data: bytes) -> list[tuple[bytes, bytes, int]]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    position, found = 8, []
    while position + 8 <= len(data):
        (length,) = struct.unpack_from(">I", data, position)
        kind = data[position + 4 : position + 8]
        body = data[position + 8 : position + 8 + length]
        (crc,) = struct.unpack_from(">I", data, position + 8 + length)
        found.append((kind, body, crc))
        position += 12 + length
    return found


@pytest.mark.parametrize(("default_image", "actl", "fctl_first"), [(True, 2, False), (False, 3, True)])
def test_the_apng_holds_three_frames(default_image: bool, actl: int, fctl_first: bool) -> None:
    data = risk_images.apng(SIDE, default_image)
    chunks = _chunks(data)
    kinds = [kind for kind, _body, _crc in chunks]
    assert struct.unpack_from(">I", next(body for kind, body, _ in chunks if kind == b"acTL"))[0] == actl
    assert (kinds.index(b"fcTL") < kinds.index(b"IDAT")) is fctl_first
    image = Image.open(io.BytesIO(data))
    # Pillow reports n_frames 3 for both: with default_image it counts the default image as a frame.
    assert getattr(image, "n_frames", 1) == 3
    colours = set()
    for frame in range(3):
        image.seek(frame)
        colours.add(image.convert("RGB").getpixel((0, 0)))
    assert len(colours) == 3


def test_the_patched_actl_says_one_frame_with_a_valid_crc() -> None:
    chunks = _chunks(risk_images.apng(SIDE, False, actl=1))
    (body, crc) = next((body, crc) for kind, body, crc in chunks if kind == b"acTL")
    assert struct.unpack_from(">I", body)[0] == 1
    assert crc == zlib.crc32(b"acTL" + body)
    assert sum(1 for kind, _body, _crc in chunks if kind == b"fcTL") == 3


# -- GIF ---------------------------------------------------------------------------------


def _descriptor(width: int, height: int) -> bytes:
    return b"\x2c" + struct.pack("<HHHH", 0, 0, width, height)


def test_the_zero_frame_stands_before_the_trailer() -> None:
    plain = risk_images.pillow("gif", SIDE)
    data = risk_images.gif_zero_after_large(SIDE)
    assert data.endswith(_descriptor(0, 0) + b"\x00\x02\x00\x3b")
    assert data[: len(plain) - 1] == plain[:-1]
    assert _decoded(data).size == (SIDE, SIDE)


def test_the_zero_then_large_gif_has_its_frames_in_order() -> None:
    data = risk_images.gif_zero_then_large(SIDE)
    assert data[:6] == b"GIF89a"
    assert struct.unpack_from("<HH", data, 6) == (1, 1)
    position = 0
    for width, height in ((1, 1), (0, 0), (SIDE, SIDE), (SIDE, SIDE)):
        found = data.find(_descriptor(width, height), position)
        assert found > position, (width, height)
        position = found + 1
    assert data.endswith(b"\x3b")
    assert Image.open(io.BytesIO(data)).size == (1, 1)


# -- the case table ----------------------------------------------------------------------


def test_the_case_table() -> None:
    names = [case.name for case in CASES]
    assert len(names) == 53
    assert len(set(names)) == 53
    assert {case.role for case in CASES} == {"baseline", "control", "case"}
    assert {case.container for case in CASES} == {"docx", "odt"}
    formats = ("png", "jpeg", "bmp", "tiff", "gif")
    extra = {"baseline": ["base_bmp_rle8"], "control": ["ctl_bmp_rle8", "ctl_tiff_deflate"]}
    extra_keys = {"baseline": [("bmp_rle", "docx")], "control": [("bmp_rle", "docx"), ("tiff", "docx")]}
    for role, prefix in (("baseline", "base_"), ("control", "ctl_")):
        chosen = [case for case in CASES if case.role == role]
        assert sorted(case.name for case in chosen) == sorted(
            [f"{prefix}{fmt}" for fmt in formats] + [f"{prefix}odt_png"] + extra[role]
        )
        assert sorted(case.key for case in chosen) == sorted(
            [(fmt, "docx") for fmt in formats] + [("png", "odt")] + extra_keys[role]
        )
    # Every case and control is measured against a baseline of its key that ran before it.
    seen: set[tuple[str, str]] = set()
    for case in CASES:
        if case.role == "baseline":
            seen.add(case.key)
        else:
            assert case.key in seen, case.name
    for case in CASES:
        assert case.key == (case.family or case.fmt, case.container), case.name
        assert case.family in {"", "bmp_rle"}, case.name
        assert case.bpp == (1 if _palette(case) else 3), case.name
        assert case.size(8000) == ((16, 16) if case.role == "baseline" else (8000, 8000)), case.name


def test_no_case_imports_the_image_check() -> None:
    lines = Path(risk_images.__file__).read_text(encoding="utf-8").splitlines()
    imports = [line for line in lines if line.startswith(("import ", "from "))]
    assert imports
    assert not [line for line in imports if "imagecheck" in line or "pii_redaction_backend" in line]
