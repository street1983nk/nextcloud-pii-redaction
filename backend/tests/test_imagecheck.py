"""The header-only pixel count of the raster members of DOCX and ODT packages.

Quick 261128-st4 (owner 28.11.2026), narrowed by quick 261128-v47 (owner 29.11.2026): only raster
images stored as package members are measured; text, SVG, data URIs, office:binary-data, gzip,
metafiles, PDF and nested archives count 0 and are left to the RLIMIT_AS of soffice.
Run 46177278034: 1800107_pdf.odt holds 144 PNG with 945,375,721 pixels (VmPeak of soffice 4.58 GB);
BMBF_BuFI-2024 holds 267 images with 158,065,325 pixels and converts under 1.5 GB.
Independent encoders: pymupdf writes the PNG and JPEG, Pillow the GIF, APNG, BMP, TIFF and WebP;
the limit tests use hand written headers with large declared sizes, nothing is ever decoded.
New names of the module are reached through the fixture only, so collection stays clean.
"""

import base64
import io
import random
import struct
import time
import tracemalloc
import zipfile
from pathlib import Path
from types import ModuleType

import pymupdf
import pytest
from PIL import Image

from pii_redaction_backend.intake.verdict import Rejected
from tests.intake_builders import (
    JPEG_EMPTY_COM,
    JPEG_PROBE_APP0,
    JPEG_SCAN,
    ODT_MEMBERS,
    apng,
    apng_frames,
    apng_with_chunks,
    bmp_header,
    bmp_with_dib_size,
    bomb_images,
    bufi_images,
    docx_package,
    docx_with_fonts,
    emf,
    emf_plus_bitmap,
    emf_record,
    emf_with_dib,
    gif_header,
    gif_short_sub_blocks,
    gif_tiny_frames,
    gzip_member,
    jpeg_after_soi,
    jpeg_frame,
    jpeg_header,
    jpeg_with_junk,
    jpeg_with_short_segment,
    lying_member_zip,
    odt_package,
    os2_array,
    patch_central,
    png_header,
    png_with_chunks,
    scramble_near_the_end,
    svg_with_uri,
    tiff_ifd,
    tiff_ifd_chain,
    wmf_with_dib,
    write_zip,
)

PACKAGE_LIMIT = 400_000_000
MIB = 1024 * 1024
OFFICE_NS = 'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"'
# Trailing bytes behind hand built IFDs: with 300 KB the step cap (about 10,960) stays above the
# 8194 entries of 4097 IFDs, so the IFD limit is what the TIFF tests meet.
TIFF_PADDING = bytes(300_000)


@pytest.fixture
def ic() -> ModuleType:
    from pii_redaction_backend.intake import imagecheck

    return imagecheck


def rejected_word(ic: ModuleType, data: bytes) -> str | None:
    """The word of a refused member, None when it passes."""
    try:
        ic.member_pixels(data)
    except Rejected as rejected:
        return rejected.verdict
    return None


def rejected_package_word(ic: ModuleType, path: Path) -> str | None:
    try:
        ic.check_images(path)
    except Rejected as rejected:
        return rejected.verdict
    return None


def _with_word(word: str | None, expected: str) -> bool:
    """True when refused; a refusal must carry the expected word, never another one."""
    if word is None:
        return False
    assert word == expected
    return True


def refused(ic: ModuleType, data: bytes) -> bool:
    """True when the member is refused as too_large (a limit, a spent walk, a format without a parser)."""
    return _with_word(rejected_word(ic, data), "too_large")


def damaged(ic: ModuleType, data: bytes) -> bool:
    """True when the member is refused as damaged (a strong signature with an unreadable header)."""
    return _with_word(rejected_word(ic, data), "damaged")


def refused_package(ic: ModuleType, path: Path) -> bool:
    return _with_word(rejected_package_word(ic, path), "too_large")


def damaged_package(ic: ModuleType, path: Path) -> bool:
    return _with_word(rejected_package_word(ic, path), "damaged")


def _pymupdf(width: int, height: int, kind: str) -> bytes:
    pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height), False)
    return pixmap.tobytes(kind)


def _pillow(frames: list[Image.Image], kind: str, **options: object) -> bytes:
    out = io.BytesIO()
    if len(frames) > 1:
        frames[0].save(out, kind, save_all=True, append_images=frames[1:], **options)
    else:
        frames[0].save(out, kind, **options)
    return out.getvalue()


def _colours(size: tuple[int, int], count: int) -> list[Image.Image]:
    return [Image.new("RGB", size, (40 * number + 10, 255 - 30 * number, 7 * number)) for number in range(count)]


def _replace_marker(data: bytes, old: int, new: int) -> bytes:
    """The first frame header marker of a pymupdf JPEG (found by a walk in the test) set to another SOF."""
    position = 2
    while data[position] == 0xFF and data[position + 1] != old:
        (length,) = struct.unpack(">H", data[position + 2 : position + 4])
        position += 2 + length
    assert data[position + 1] == old
    return data[: position + 1] + bytes((new,)) + data[position + 2 :]


def _binary_data(image: bytes) -> bytes:
    head = f"<office:document-content {OFFICE_NS}><draw:image><office:binary-data>\n".encode()
    return head + base64.encodebytes(image) + b"</office:binary-data></draw:image></office:document-content>"


def _pdf_with_a_large_page() -> bytes:
    document = pymupdf.open()
    document.new_page(width=14_400, height=14_400)
    return document.tobytes()


# Frames from independent encoders.


def test_pymupdf_png_and_jpeg_count_their_frame(ic: ModuleType) -> None:
    assert ic.member_pixels(_pymupdf(3, 2, "png")) == 6
    assert ic.member_pixels(_pymupdf(30, 17, "jpg")) == 510


@pytest.mark.parametrize("sof", ["baseline", "extended", "lossless"])
def test_the_first_frame_header_of_any_sof_variant_counts(ic: ModuleType, sof: str) -> None:
    # pymupdf writes progressive JPEG (SOF2); patched to the other frame header variants.
    marker = {"baseline": 0xC0, "extended": 0xC1, "lossless": 0xC3}[sof]
    assert ic.member_pixels(_replace_marker(_pymupdf(30, 17, "jpg"), 0xC2, marker)) == 510


def test_a_jpeg_with_70_kib_of_app1_before_the_frame_header_counts(ic: ModuleType) -> None:
    jpeg = _pymupdf(30, 17, "jpg")
    app1 = b"".join(b"\xff\xe1" + struct.pack(">H", 2 + size) + b"Exif\x00\x00" + b"\x00" * (size - 6)
                    for size in (65_533, 6_147))  # fmt: skip
    data = jpeg[:2] + app1 + jpeg[2:]
    assert len(app1) > 70 * 1024
    assert ic.member_pixels(data) == 510


def test_pillow_gif_apng_bmp_tiff_and_webp_count_every_frame(ic: ModuleType) -> None:
    assert ic.member_pixels(_pillow(_colours((5, 7), 3), "GIF", duration=100)) == 3 * 35
    assert ic.member_pixels(_pillow(_colours((4, 4), 2), "PNG")) == 2 * 16
    bmp = _pillow(_colours((9, 6), 1), "BMP")
    assert ic.member_pixels(bmp) == 54
    top_down = bytearray(bmp)
    struct.pack_into("<i", top_down, 22, -6)
    assert ic.member_pixels(bytes(top_down)) == 54
    tiff = _pillow([Image.new("RGB", (8, 8)), Image.new("RGB", (4, 2))], "TIFF")
    assert ic.member_pixels(tiff) == 64 + 8
    assert ic.member_pixels(_pillow(_colours((16, 10), 1), "WEBP")) == 160
    assert ic.member_pixels(_pillow(_colours((16, 10), 1), "WEBP", lossless=True)) == 160
    assert ic.member_pixels(_pillow(_colours((16, 10), 3), "WEBP", duration=100)) == 3 * 160


def test_a_gif_frame_counts_as_the_larger_of_screen_and_descriptor(ic: ModuleType) -> None:
    assert ic.member_pixels(gif_header(10, 10, [(2, 3), (20, 1)])) == 100 + 100
    assert ic.member_pixels(gif_header(6, 6, [])) == 36
    assert refused(ic, gif_header(1, 1, [(30_000, 30_000)]))


def test_sniff_names_the_kind_by_the_first_bytes(ic: ModuleType) -> None:
    assert ic.sniff(png_header(1, 1)) == "png"
    assert ic.sniff(jpeg_header(1, 1)) == "jpeg"
    assert ic.sniff(gif_header(1, 1, [])) == "gif"
    assert ic.sniff(bmp_header(1, 1)) == "bmp"
    assert ic.sniff(tiff_ifd_chain(1, 2)) == "tiff"
    assert ic.sniff(_pillow(_colours((2, 2), 1), "WEBP")) == "webp"
    assert ic.sniff(b"8BPS\x00\x01") == "refused"
    assert ic.sniff(svg_with_uri(png_header(1, 1))) == "other"


# Decision 2 of quick 261128-v47, words of quick 261129-74c: a strong signature with an unreadable
# header is damaged, a weak one counts 0; limits and spent walks stay too_large.


@pytest.mark.parametrize(
    "case",
    [
        "png_cut_after_20_bytes",
        "png_without_idat",
        "png_iend_first",
        "png_zero_width",
        "gif_walk_past_the_end_before_any_frame",
        "gif_descriptor_cut_before_any_frame",
        "gif_unknown_block_before_the_first_frame",
        "gif_zero_screen",
        "gif_zero_frame",
        "webp_broken_vp8_start_code",
        "tiff_ifd_cycle",
    ],
)
def test_a_strong_signature_with_an_unreadable_header_is_damaged(ic: ModuleType, case: str) -> None:
    cycle = b"II*\x00\x08\x00\x00\x00" + struct.pack("<H", 2) + struct.pack("<HHII", 256, 4, 1, 8)
    cycle += struct.pack("<HHII", 257, 4, 1, 8) + struct.pack("<I", 8)
    png = png_header(10, 10)
    gif = b"GIF89a" + struct.pack("<HHBBB", 4, 4, 0, 0, 0)
    webp = bytearray(_pillow(_colours((16, 10), 1), "WEBP"))
    assert bytes(webp[12:16]) == b"VP8 "
    webp[23:26] = b"\x00\x00\x00"
    data = {
        "png_cut_after_20_bytes": png[:20],
        "png_without_idat": png_header(10, 10, idat=False),
        "png_iend_first": png[:33] + png[-12:] + png[33:-12],
        "png_zero_width": png_header(0, 10),
        "gif_walk_past_the_end_before_any_frame": gif + b"\x21\xf9\x04\x00\x00",
        "gif_descriptor_cut_before_any_frame": gif_header(4, 4, [(4, 4)])[:-4],
        "gif_unknown_block_before_the_first_frame": gif + b"\x99" + gif_header(4, 4, [(4, 4)])[13:],
        "gif_zero_screen": gif_header(0, 0, []),
        "gif_zero_frame": gif_header(4, 4, [(0, 4)]),
        "webp_broken_vp8_start_code": bytes(webp),
        "tiff_ifd_cycle": cycle,
    }[case]
    assert damaged(ic, data)


def test_a_package_with_a_cut_png_is_damaged_and_the_bomb_stays_too_large(ic: ModuleType, tmp_path: Path) -> None:
    assert damaged_package(ic, docx_package(tmp_path / "cut.docx", [png_header(10, 10)[:20]]))
    assert damaged_package(ic, odt_package(tmp_path / "cut.odt", [png_header(10, 10)[:20]]))
    assert refused_package(ic, docx_package(tmp_path / "bomb.docx", bomb_images()))


def test_a_duplicate_tiff_size_tag_is_damaged(ic: ModuleType) -> None:
    # libtiff TIFFReadDirectory keeps the first of a duplicate tag; the review probe declares
    # 40000 x 40000 first and 1 x 1 second.
    for kind, order in ((4, "<"), (3, "<"), (4, ">"), (3, ">")):
        duplicate = [(256, kind, 1, 40_000), (257, kind, 1, 40_000), (256, kind, 1, 1), (257, kind, 1, 1)]
        assert damaged(ic, tiff_ifd(duplicate, order)), (kind, order)
        assert damaged(ic, tiff_ifd([(256, kind, 1, 1), (257, kind, 1, 1), (257, kind, 1, 40_000)], order))
        assert ic.member_pixels(tiff_ifd([(256, kind, 1, 40), (257, kind, 1, 30)], order)) == 1200
    assert ic.member_pixels(tiff_ifd([(257, 4, 1, 30), (0x8000, 3, 1, 0), (256, 3, 1, 40)])) == 1200


def test_4096_tiff_ifds_still_count(ic: ModuleType) -> None:
    # Padding stands for the strip data of a real TIFF, so the step cap is not what ends the walk.
    assert ic.member_pixels(tiff_ifd_chain(4096, 2) + TIFF_PADDING) == 4096


@pytest.mark.parametrize(
    "case",
    [
        "jpeg_soi_then_garbage",
        "jpeg_soi_eoi",
        "jpeg_segment_past_the_end",
        "jpeg_zero_height",
        "ff_d8_00_is_no_jpeg",
        "bmp_dib_size_0",
        "bmp_shorter_than_its_header",
        "bmp_zero_width",
    ],
)
def test_a_weak_signature_with_an_unreadable_header_counts_zero(ic: ModuleType, case: str) -> None:
    data = {
        "jpeg_soi_then_garbage": b"\xff\xd8\xff\xe0\x00\x04ab" + b"garbage, no marker" * 100,
        "jpeg_soi_eoi": b"\xff\xd8\xff\xd9",
        "jpeg_segment_past_the_end": b"\xff\xd8\xff\xe0\x40\x00JFIF",
        "jpeg_zero_height": jpeg_header(10, 0),
        "ff_d8_00_is_no_jpeg": b"\xff\xd8\x00" + jpeg_header(10_000, 10_001)[2:],
        "bmp_dib_size_0": bmp_header(20_000, 20_000, 0),
        "bmp_shorter_than_its_header": bmp_header(20_000, 20_000, 40)[:30],
        "bmp_zero_width": bmp_header(0, 10, 40),
    }[case]
    assert ic.member_pixels(data) == 0


def test_a_weak_header_that_parses_counts_and_is_refused_over_a_limit(ic: ModuleType) -> None:
    assert ic.member_pixels(jpeg_header(100, 50)) == 5000
    assert refused(ic, jpeg_header(10_000, 10_001))
    for size in (40, 108, 124):
        assert refused(ic, bmp_header(20_000, 20_000, size))


@pytest.mark.parametrize("size", [12, 16, 20, 40, 41, 52, 56, 64, 108, 124, 125, 128, 200])
def test_bmp_reads_every_dib_header_size(ic: ModuleType, size: int) -> None:
    # LibreOffice dibtools reads BITMAPCOREHEADER (12) and every info header of 16 bytes or more by its
    # size field (no upper bound, it seeks to start + size; review 261129-74c HIGH-2); the OS/2 2.x
    # header may stop after 16 bytes.
    assert ic.member_pixels(bmp_header(64, 64, size)) == 4096
    if size != 12:  # BITMAPCOREHEADER holds u16 sizes; the others a signed height (top down)
        assert ic.member_pixels(bmp_header(64, -64, size)) == 4096


def test_the_review_bmp_with_a_16_byte_header_is_too_large(ic: ModuleType) -> None:
    probe = b"BM" + b"\x00" * 12 + struct.pack("<IiiHH", 16, 60_000, 60_000, 1, 24)
    assert refused(ic, probe)
    assert refused(ic, bmp_header(60_000, 60_000, 16))
    assert ic.member_pixels(_pillow(_colours((9, 6), 1), "BMP")) == 54


@pytest.mark.parametrize("case", ["size_0", "size_11", "size_13", "size_15", "size_past_the_member",
                                  "size_2_pow_32_minus_1", "planes_2", "bits_3", "core_planes_0",
                                  "core_bits_5"])  # fmt: skip
def test_bmp_needs_a_plausible_dib_header(ic: ModuleType, case: str) -> None:
    data = {
        "size_0": bmp_header(64, 64, 0),
        "size_11": bmp_header(64, 64, 11),
        "size_13": bmp_header(64, 64, 13),
        "size_15": bmp_header(64, 64, 15),
        "size_past_the_member": _bmp_size_field(bmp_header(64, 64, 40), 4096),
        "size_2_pow_32_minus_1": _bmp_size_field(bmp_header(64, 64, 40), 2**32 - 1),
        "planes_2": bmp_header(64, 64, 40, planes=2),
        "bits_3": bmp_header(64, 64, 40, bits=3),
        "core_planes_0": bmp_header(64, 64, 12, planes=0),
        "core_bits_5": bmp_header(64, 64, 12, bits=5),
    }[case]
    assert ic.member_pixels(data) == 0
    for bits in (0, 1, 2, 4, 8, 16, 24, 32):
        assert ic.member_pixels(bmp_header(64, 64, 40, bits=bits)) == 4096


def _bmp_size_field(bmp: bytes, size: int) -> bytes:
    """The DIB header size field of a BMP set to size, the member left as it is."""
    patched = bytearray(bmp)
    struct.pack_into("<I", patched, 14, size)
    return bytes(patched)


def test_a_large_dib_header_is_measured(ic: ModuleType) -> None:
    # Review 261129-74c HIGH-2: LibreOffice 26.2.4.2 loads the 300x200 probes with DIB 128 and 200.
    assert refused(ic, bmp_header(20_000, 20_000, 128))
    assert refused(ic, os2_array(bmp_header(20_000, 20_000, 200)))
    bmp = _pillow(_colours((300, 200), 1), "BMP")
    assert ic.member_pixels(bmp) == 60_000  # positive control: the Pillow BMP with its 40 byte header
    for size in (128, 200):
        assert ic.member_pixels(bmp_with_dib_size(bmp, size)) == 60_000, size
    assert ic.member_pixels(_bmp_size_field(bmp_header(64, 64, 128), 129)) == 0  # one byte past the member


def test_an_os2_bitmap_array_counts_its_first_bitmap(ic: ModuleType) -> None:
    assert ic.sniff(os2_array(bmp_header(64, 64))) == "bmp"
    assert refused(ic, os2_array(bmp_header(20_000, 20_000, 40)))
    assert ic.member_pixels(os2_array(bmp_header(64, 64, 40))) == 4096
    assert ic.member_pixels(os2_array(bmp_header(64, 64, 12))) == 4096
    assert ic.member_pixels(b"BA" + bytes(12) + b"XX" + bmp_header(20_000, 20_000)[2:]) == 0
    assert ic.member_pixels(b"BA" + bytes(12)) == 0


# Decision 3 of quick 261128-v47: raster formats without a parser, by the strength of their
# signature; with BigTIFF and more than TIFF_MAX_IFDS IFDs they stay too_large (quick 261129-74c).


@pytest.mark.parametrize(
    "fmt",
    ["photoshop", "jp2_box", "j2k_codestream", "jxl_box", "heic", "heix", "heim", "heis", "hevc", "hevx", "mif1",
     "mif2", "msf1", "avif", "avis", "qoi", "sun_raster", "xpm", "xpm2", "bigtiff_le", "bigtiff_be",
     "tiff_over_4096_ifds", "jxl_codestream", "pnm_p1", "pnm_p6", "xbm"],
)  # fmt: skip
def test_raster_formats_without_a_parser_by_signature_strength(ic: ModuleType, fmt: str) -> None:
    brands = ("heic", "heix", "heim", "heis", "hevc", "hevx", "mif1", "mif2", "msf1", "avif", "avis")
    data = {
        "photoshop": b"8BPS\x00\x01" + b"\x00" * 20,
        "jp2_box": b"\x00\x00\x00\x0cjP  \r\n\x87\n" + b"\x00" * 20,
        "j2k_codestream": b"\xff\x4f\xff\x51" + b"\x00" * 20,
        "jxl_box": b"\x00\x00\x00\x0cJXL \r\n\x87\n" + b"\x00" * 20,
        **{brand: b"\x00\x00\x00\x18ftyp" + brand.encode() + b"\x00" * 16 for brand in brands},
        "bigtiff_le": b"II+\x00\x08\x00\x00\x00\x10\x00\x00\x00\x00\x00\x00\x00",
        "bigtiff_be": b"MM\x00+\x00\x08\x00\x00\x00\x00\x00\x00\x00\x10",
        "tiff_over_4096_ifds": tiff_ifd_chain(4097, 2) + TIFF_PADDING,
        "qoi": b"qoif" + struct.pack(">II", 10, 10) + b"\x04\x00",
        "sun_raster": b"\x59\xa6\x6a\x95" + b"\x00" * 28,
        "xpm": b'/* XPM */\nstatic char *x[] = {"1 1 1 1", ". c None", "."};\n',
        "xpm2": b"! XPM2\n1 1 1 1\n. c None\n.\n",
        "jxl_codestream": b"\xff\x0a" + b"\x00" * 20,
        "pnm_p1": b"P1\n2 2\n0 1 1 0\n",
        "pnm_p6": b"P6\n1 1\n255\n\x00\x00\x00",
        "xbm": b"#define x_width 8\n#define x_height 1\nstatic char x_bits[] = {0x00};\n",
    }[fmt]
    weak = fmt in ("jxl_codestream", "pnm_p1", "pnm_p6", "xbm")
    if weak:
        assert ic.member_pixels(data) == 0
    else:
        assert refused(ic, data)


# WR-06: fill bytes, WR-07: GIF trailing bytes, the GIF accounting.


def test_jpeg_fill_bytes_cost_no_steps(ic: ModuleType) -> None:
    jpeg = jpeg_header(30, 17)
    assert ic.member_pixels(jpeg[:2] + b"\xff" * 5000 + jpeg[2:]) == 510
    flood = b"\xff\xd8\xff" + b"\xff" * (64 * MIB - 3)
    started = time.process_time()
    assert ic.member_pixels(flood) == 0
    assert time.process_time() - started < 5.0


# Quick 261129-74c, H-2: the JPEG walk searches markers like libjpeg next_marker.


def test_jpeg_markers_are_found_past_stray_bytes(ic: ModuleType) -> None:
    probe = b"\xff\xd8" + JPEG_PROBE_APP0 + b"\x00" + jpeg_frame(65_500, 65_500) + b"\xff\xda"
    assert refused(ic, probe)
    assert refused(ic, b"\xff\xd8" + JPEG_PROBE_APP0 + jpeg_frame(65_500, 65_500) + b"\xff\xda")
    assert refused(ic, jpeg_with_junk(65_500, 65_500, 1, b"\xff\x00"))
    assert refused(ic, jpeg_with_junk(65_500, 65_500, 1, b"\x00\xff\xff\x00\x13"))
    # LibreOffice jpegc.cxx ends the import after more than 1000 libjpeg warnings.
    assert ic.JPEG_MAX_SKIPS == 1000
    assert refused(ic, jpeg_with_junk(65_500, 65_500, 1000))
    assert ic.member_pixels(jpeg_with_junk(65_500, 65_500, 1001)) == 0
    assert ic.member_pixels(jpeg_with_junk(100, 50, 1)) == 5000
    assert ic.member_pixels(jpeg_with_junk(100, 50, 0)) == 5000
    assert ic.member_pixels(b"\xff\xd8" + JPEG_EMPTY_COM + b"stray" + jpeg_header(100, 50)[2:]) == 5000


def test_a_jpeg_step_flood_is_too_large(ic: ModuleType) -> None:
    flood = b"\xff\xd8" + JPEG_PROBE_APP0 + JPEG_EMPTY_COM * 1_200_000 + jpeg_frame(65_500, 65_500) + JPEG_SCAN
    started = time.process_time()
    assert refused(ic, flood)
    spent = time.process_time() - started
    print(f"jpeg_com_flood: {len(flood)} bytes, {spent:.3f} s process_time")  # measured for SUMMARY.md
    assert spent < 5.0


# Quick 261129-82f, review 261129-74c HIGH-1: libjpeg skip_variable passes over APPn and COM with a
# bogus length below 2 (the 2 length bytes); every other marker ends with JERR_BAD_LENGTH.


@pytest.mark.parametrize(("marker", "length"), [(0xFE, 0), (0xFE, 1), (0xE0, 0), (0xE1, 1), (0xEF, 0)])
def test_a_jpeg_app_or_com_segment_with_length_below_2_is_passed_over(ic: ModuleType, marker: int, length: int) -> None:
    assert refused(ic, jpeg_with_short_segment(marker, length, 65_500, 65_500))
    assert ic.member_pixels(jpeg_with_short_segment(marker, length, 300, 200)) == 60_000
    jpeg = _pillow(_colours((300, 200), 1), "JPEG")
    assert ic.member_pixels(jpeg) == 60_000  # positive control
    assert ic.member_pixels(jpeg_after_soi(jpeg, b"\xff\xfe\x00\x00")) == 60_000  # review probe jpeg_com_len0
    assert ic.member_pixels(jpeg_after_soi(jpeg, b"\xff\xe1\x00\x01")) == 60_000  # review probe jpeg_app1_len1
    assert marker in ic.JPEG_VARIABLE
    assert frozenset({*range(0xE0, 0xF0), 0xFE}) == ic.JPEG_VARIABLE


@pytest.mark.parametrize(("marker", "length"), [(0xDB, 0), (0xC4, 0), (0xDD, 1), (0xDA, 0)])
def test_a_short_length_on_other_markers_is_no_frame(ic: ModuleType, marker: int, length: int) -> None:
    assert ic.member_pixels(jpeg_with_short_segment(marker, length, 65_500, 65_500)) == 0
    assert ic.member_pixels(jpeg_with_short_segment(marker, length, 300, 200)) == 0
    jpeg = _pillow(_colours((300, 200), 1), "JPEG")
    assert ic.member_pixels(jpeg_after_soi(jpeg, b"\xff\xdb\x00\x00")) == 0  # review probe jpeg_dqt_len0
    # Positive control: with a valid length (an empty segment) the frame behind counts.
    assert ic.member_pixels(jpeg_with_short_segment(0xFE, 2, 300, 200)) == 60_000


@pytest.mark.parametrize(("length", "components"), [(12, 1), (8, 0), (41, 11), (10, 1), (7, 1)])
def test_a_jpeg_frame_header_must_be_valid_for_libjpeg(ic: ModuleType, length: int, components: int) -> None:
    # libjpeg get_sof: length == 8 + 3 x Nf (JERR_BAD_LENGTH), 1 <= Nf <= MAX_COMPONENTS (10).
    frame = jpeg_frame(100, 50, length=length, components=components)
    assert ic.member_pixels(b"\xff\xd8" + frame + JPEG_SCAN) == 0
    valid = jpeg_frame(100, 50, length=8 + 3 * 10, components=10)
    assert ic.member_pixels(b"\xff\xd8" + valid + JPEG_SCAN) == 5000


def test_ordinary_jpegs_count_their_frame(ic: ModuleType) -> None:
    exif = Image.Exif()
    exif[0x010F] = "positive control"
    image = _colours((31, 19), 1)
    for options in ({}, {"progressive": True}, {"optimize": True}, {"exif": exif.tobytes()},
                    {"quality": 95, "subsampling": 0}):  # fmt: skip
        assert ic.member_pixels(_pillow(image, "JPEG", **options)) == 31 * 19, options
    assert ic.member_pixels(_pillow([Image.new("L", (40, 3))], "JPEG")) == 120
    assert ic.member_pixels(_pillow([Image.new("CMYK", (5, 8))], "JPEG")) == 40
    assert ic.member_pixels(_pymupdf(301, 7, "jpg")) == 2107


# Quick 261129-74c, M-2 and L-1: the APNG default image, a 0x0 GIF frame after counted frames.


def test_an_apng_counts_its_default_image(ic: ModuleType) -> None:
    assert ic.member_pixels(apng(10_000, 10_000, 3, fctl_first=False)) == 400_000_000
    assert ic.member_pixels(apng(10_000, 10_000, 3, fctl_first=True)) == 300_000_000
    assert ic.member_pixels(apng(10, 10, 1000, fctl_first=True, extra_actl=1)) == 100_000
    assert ic.member_pixels(apng(10, 10, 1, fctl_first=True, extra_actl=1000)) == 100_000
    assert ic.member_pixels(apng(10, 10, 0, fctl_first=True)) == 100
    assert refused(ic, apng(10_000, 10_000, 4, fctl_first=False))
    frames = _colours((4, 4), 3)
    # Pillow writes fcTL before IDAT (default image is frame 1, acTL 3) unless default_image=True:
    # then IDAT comes first, outside the animation, and acTL holds the 2 other frames.
    assert ic.member_pixels(_pillow(frames, "PNG")) == 3 * 16
    assert ic.member_pixels(_pillow(frames, "PNG", default_image=True)) == (2 + 1) * 16


def test_a_zero_gif_frame_after_counted_frames_keeps_them(ic: ModuleType) -> None:
    gif = b"GIF89a" + struct.pack("<HHB", 10, 10, 0) + b"\x00\x00"
    gif += b"\x2c" + struct.pack("<HHHHB", 0, 0, 10, 10, 0) + b"\x02\x01\x00\x00"
    gif += b"\x2c" + struct.pack("<HHHHB", 0, 0, 0, 0, 0) + b"\x02\x01\x00\x00" + b"\x3b"
    assert ic.member_pixels(gif) == 100
    assert ic.member_pixels(gif_header(4, 4, [(4, 4), (2, 2), (0, 3), (4, 4)])) == 48
    assert damaged(ic, gif_header(4, 4, [(0, 4)]))


# Quick 261129-82f, review 261129-74c LOW-1 and LOW-2: the frames behind a 0x0 GIF frame and the
# APNG frames the file holds.


def test_a_zero_gif_frame_is_skipped_and_counting_goes_on(ic: ModuleType) -> None:
    large = [(10_000, 10_000)]
    assert ic.member_pixels(gif_header(1, 1, [(1, 1), (0, 0), *large * 3])) == 300_000_001
    assert refused(ic, gif_header(1, 1, [(1, 1), (0, 0), *large * 5]))
    assert ic.member_pixels(gif_header(1, 1, [(1, 1), *large * 3])) == 300_000_001  # positive control
    assert damaged(ic, gif_header(4, 4, [(0, 4)]))
    assert damaged(ic, gif_header(1, 1, [(0, 0), *large * 3]))
    # A 0x0 flood counts toward GIF_MAX_FRAMES.
    assert refused(ic, gif_header(1, 1, [(1, 1), *[(0, 0)] * 70_000]))
    assert ic.member_pixels(gif_header(1, 1, [(1, 1), *[(0, 0)] * 1000])) == 1


def test_an_apng_counts_the_frames_it_holds(ic: ModuleType) -> None:
    # acTL 1 and no fcTL before IDAT: the default image and 4 frames of 10000 x 10000.
    assert refused(ic, apng_frames(10_000, 10_000, 1, 4, fctl_first=False))
    assert ic.member_pixels(apng_frames(10_000, 10_000, 1, 3, fctl_first=False)) == 400_000_000
    assert ic.member_pixels(apng_frames(10, 10, 1, 3, fctl_first=True)) == 400
    assert ic.member_pixels(apng_frames(10, 10, 1000, 2, fctl_first=True)) == 100_000  # acTL wins
    cut = apng_frames(10, 10, 1, 3, fctl_first=True, iend=False)
    assert ic.member_pixels(cut) == 400
    assert ic.member_pixels(cut + b"\x00\x00\x01\x00fdAT") == 400  # a chunk past the end
    assert ic.member_pixels(apng_frames(10, 10, 1, 0, fctl_first=True)) == 100
    # A non animated PNG still stops at the first IDAT.
    assert ic.member_pixels(png_header(10, 10) + bytes(100)) == 100
    assert ic.APNG_BYTES_PER_STEP == 32


# Quick 261129-74c, L-5: zipfile never hands more than the declared size of a member.


def test_a_member_is_never_read_past_its_declared_size(ic: ModuleType, tmp_path: Path) -> None:
    image = png_header(10, 10) * 50
    package = docx_package(tmp_path / "short.docx", [image])
    assert ic.check_images(package).pixels == 100  # positive control
    with zipfile.ZipFile(package) as archive:
        assert archive.infolist()[2].filename == "word/media/image1.bin"
    for size in (len(image) - 1, 40, 8):
        patch_central(package, 2, file_size=size)
        assert damaged_package(ic, package), size
    patch_central(package, 2, file_size=len(image))
    assert ic.check_images(package).pixels == 100


# Quick 261129-82f, review 261129-74c MEDIUM-1: a member declaring 8192 bytes with 1.5 GiB of
# deflated zeros behind; an unbounded read() inflated all of it (reviewer peak 3082 MiB).
LYING_ZEROS = 1536 * MIB
LYING_DECLARED = 8192


def test_a_lying_member_size_is_read_in_bounded_blocks(ic: ModuleType, tmp_path: Path) -> None:
    from pii_redaction_backend.intake import zipcheck

    head = png_header(10, 10)
    package = lying_member_zip(tmp_path / "lying.odt", ODT_MEMBERS, "Pictures/a.png", head, LYING_ZEROS, LYING_DECLARED)
    assert package.stat().st_size < 4 * MIB
    zipcheck.check_zip(package)  # positive control: the structure check passes it
    with zipfile.ZipFile(package) as archive:
        info = archive.getinfo("Pictures/a.png")
    assert info.file_size == LYING_DECLARED
    assert info.compress_size > MIB  # far more deflate stream than 8192 bytes could need
    tracemalloc.start()
    try:
        started = time.process_time()
        report = ic.check_images(package)
        spent = time.process_time() - started
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    print(f"lying_member check_images: peak {peak / MIB:.2f} MiB, {spent:.3f} s process_time, "
          f"file {package.stat().st_size} bytes")  # fmt: skip
    assert report == ic.ImageReport(images=1, pixels=100)  # the declared bytes count (decision 3)
    assert peak < 128 * MIB
    assert spent < 5.0


def test_a_lying_member_with_a_wrong_crc_is_damaged_and_the_honest_one_counts(ic: ModuleType, tmp_path: Path) -> None:
    head = png_header(10, 10)
    wrong = lying_member_zip(tmp_path / "wrong.odt", ODT_MEMBERS, "Pictures/a.png", head, LYING_ZEROS, LYING_DECLARED,
                             crc_ok=False)  # fmt: skip
    assert damaged_package(ic, wrong)
    honest = lying_member_zip(tmp_path / "honest.odt", ODT_MEMBERS, "Pictures/a.png", head,
                              LYING_DECLARED - len(head), LYING_DECLARED)  # fmt: skip
    with zipfile.ZipFile(honest) as archive:
        assert archive.read("Pictures/a.png") == head + bytes(LYING_DECLARED - len(head))  # positive control
    assert ic.check_images(honest) == ic.ImageReport(images=1, pixels=100)


def test_a_gif_keeps_its_frames_before_trailing_bytes(ic: ModuleType) -> None:
    gif = _pillow(_colours((5, 7), 3), "GIF", duration=100)
    assert gif.endswith(b"\x3b")
    assert ic.member_pixels(gif + b"trailing garbage") == 3 * 35
    assert ic.member_pixels(gif[:-1]) == 3 * 35
    assert ic.member_pixels(gif[:-1] + b"junk after the last frame") == 3 * 35
    assert ic.member_pixels(gif_header(4, 4, [(4, 4)])[:-1] + b"\x99") == 16


def test_a_gif_of_many_tiny_frames_passes(ic: ModuleType) -> None:
    canvas = Image.new("L", (64, 64), 0)
    frames = []
    for number in range(3000):
        canvas = canvas.copy()
        canvas.putpixel((number % 64, (number // 64) % 64), 255 - (number // 4096))
        frames.append(canvas)
    gif = _pillow(frames, "GIF", duration=20)
    assert ic.member_pixels(gif) == 3000 * 64 * 64
    assert refused(ic, gif_header(1, 1, [(1, 1)] * 65_537))
    assert ic.member_pixels(gif_header(1, 1, [(1, 1)] * 65_536)) == 65_536
    assert refused(ic, gif_short_sub_blocks(64 * 1024))


# 1x1 frames of 66 bytes (fcTL 38, fdAT 28) that fill about 64 MiB.
APNG_TINY_FRAMES = 1_016_000


def _jpeg_bogus_length_flood() -> bytes:
    frame = jpeg_frame(65_500, 65_500) + JPEG_SCAN
    head = b"\xff\xd8" + JPEG_PROBE_APP0
    return head + b"\xff\xfe\x00\x00" * ((64 * MIB - len(head) - len(frame)) // 4) + frame


@pytest.mark.parametrize(
    "case",
    ["jpeg_fill_flood", "jpeg_empty_segments", "gif_tiny_frames", "gif_short_sub_blocks", "tiff_ifd_chain",
     "png_small_chunks", "jpeg_bogus_length_flood", "apng_tiny_frames", "apng_chunk_flood"],
)  # fmt: skip
def test_adversarial_64_mib_members_are_judged_in_bounded_time(ic: ModuleType, case: str) -> None:
    build = {
        "jpeg_fill_flood": lambda: b"\xff\xd8\xff" + b"\xff" * (64 * MIB - 3),
        "jpeg_empty_segments": lambda: b"\xff\xd8" + b"\xff\xe0\x00\x02" * (16 * MIB - 1),
        "gif_tiny_frames": lambda: gif_tiny_frames(64 * MIB),
        "gif_short_sub_blocks": lambda: gif_short_sub_blocks(64 * MIB),
        "tiff_ifd_chain": lambda: tiff_ifd_chain(4000, 1390),
        "png_small_chunks": lambda: png_with_chunks(64 * MIB),
        "jpeg_bogus_length_flood": _jpeg_bogus_length_flood,
        "apng_tiny_frames": lambda: apng_frames(1, 1, 1, APNG_TINY_FRAMES, fctl_first=True),
        "apng_chunk_flood": lambda: apng_with_chunks(64 * MIB),
    }[case]
    data = build()
    assert 60 * MIB < len(data) <= 64 * MIB
    started = time.process_time()
    try:
        answer: object = ic.member_pixels(data)
    except Rejected as rejected:
        answer = rejected.verdict
    spent = time.process_time() - started
    print(f"{case}: {len(data)} bytes, {spent:.3f} s process_time, {answer}")  # measured for SUMMARY.md
    assert spent < 5.0
    # A spent walk is too_large for every kind (quick 261129-74c); a fill flood finds no marker: 0;
    # an honest APNG of tiny frames counts its default image (frame 1) and every frame behind it.
    expected = {"jpeg_fill_flood": 0, "apng_tiny_frames": APNG_TINY_FRAMES + 1}
    assert answer == expected.get(case, "too_large")


# Pinned: what is left to the cap counts 0 (owner 29.11.2026).


def _left_to_the_cap() -> dict[str, bytes]:
    bomb = png_header(30_000, 30_000)
    nested = io.BytesIO()
    with zipfile.ZipFile(nested, "w") as archive:
        for number in range(5):
            archive.writestr(f"bomb{number}.png", png_header(20_000, 20_000))
    return {
        "svg_data_uri": svg_with_uri(bomb),
        "svgz": gzip_member(svg_with_uri(bomb)),
        "office_binary_data": _binary_data(bomb),
        "emf_rle8_dib": emf_with_dib(50_000, 50_000),
        "wmf_rle8_dib": wmf_with_dib(50_000, 50_000),
        "emf_plus_bitmap": emf([emf_plus_bitmap(20_000, 20_000)]),
        "svm_with_a_png_bomb": b"VCLMTF" + b"\x00" * 40 + bomb,
        "gzip_member": gzip_member(bomb),
        "pdf_with_a_14400_pt_page": _pdf_with_a_large_page(),
        "nested_zip_with_bombs": nested.getvalue(),
    }


@pytest.mark.parametrize(
    "case",
    ["svg_data_uri", "svgz", "office_binary_data", "emf_rle8_dib", "wmf_rle8_dib", "emf_plus_bitmap",
     "svm_with_a_png_bomb", "gzip_member", "pdf_with_a_14400_pt_page", "nested_zip_with_bombs"],
)  # fmt: skip
def test_members_left_to_the_cap_count_zero(ic: ModuleType, tmp_path: Path, case: str) -> None:
    data = _left_to_the_cap()[case]
    assert ic.sniff(data) == "other"
    assert ic.member_pixels(data) == 0
    report = ic.check_images(docx_package(tmp_path / "left.docx", [data]))
    assert (report.images, report.pixels) == (0, 0)


def _review_probes() -> dict[str, bytes]:
    """The inputs of REVIEW.md (quick 261128-st4) CR-01 to CR-05 and WR-01, rebuilt here."""
    big = base64.b64encode(png_header(20_000, 20_000)).decode()
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><image href="{}"/></svg>'
    chain = png_header(1, 1)
    for _ in range(600):
        chain = gzip_member(f"<r {OFFICE_NS}><office:binary-data>{base64.b64encode(chain).decode()}"
                            "</office:binary-data></r>".encode())  # fmt: skip
    bmi = struct.pack("<IiiHHIIiiII", 40, 20_000, 20_000, 1, 8, 1, 0, 0, 0, 0, 0)
    brush = emf_record(0x5E, struct.pack("<IIIIII", 1, 0, 32, len(bmi), 32 + len(bmi), 0) + bmi)
    latin = f'<?xml version="1.0" encoding="ISO-8859-1"?><r {OFFICE_NS}><p>\xe9</p>'
    return {
        "cr01_svg_tag_in_content": f'<r {OFFICE_NS} xmlns:x="urn:x"><x:svg/><office:binary-data>{big}'
        "</office:binary-data></r>".encode(),
        "cr02_comment": f"<r {OFFICE_NS}><office:binary-data><!-- -->{big}</office:binary-data></r>".encode(),
        "cr02_cdata": f"<r {OFFICE_NS}><office:binary-data><![CDATA[{big}]]></office:binary-data></r>".encode(),
        "cr03_latin_1": (latin + f"<office:binary-data>{big}</office:binary-data></r>").encode("latin-1"),
        "cr04_char_ref": svg.format("&#100;ata:image/png;base64," + big).encode(),
        "cr04_space": svg.format("data: image/png;base64," + big).encode(),
        "cr05_600_levels": chain,
        "wr01_pattern_brush": emf([brush]),
    }


def test_the_review_probes_count_zero_and_raise_nothing(ic: ModuleType) -> None:
    probes = _review_probes()
    started = time.process_time()
    counts = {name: ic.member_pixels(data) for name, data in probes.items()}
    assert time.process_time() - started < 1.0
    assert counts == dict.fromkeys(probes, 0)


# The limits.


def test_exactly_the_package_limit_passes_and_one_pixel_more_is_refused(ic: ModuleType, tmp_path: Path) -> None:
    from pii_redaction_backend.intake.limits import MAX_IMAGE_PIXELS

    four = [png_header(10_000, 10_000) for _ in range(4)]
    report = ic.check_images(docx_package(tmp_path / "exact.docx", four))
    assert report.pixels == PACKAGE_LIMIT
    assert report.images == 4
    assert refused_package(ic, docx_package(tmp_path / "over.docx", [*four, png_header(1, 1)]))
    assert MAX_IMAGE_PIXELS == 100_000_000
    assert ic.member_pixels(png_header(10_000, 10_000)) == MAX_IMAGE_PIXELS
    assert refused(ic, png_header(10_000, 10_001))


def test_the_package_limit_lives_in_limits(ic: ModuleType) -> None:
    from pii_redaction_backend.intake import limits

    assert limits.MAX_PACKAGE_PIXELS == PACKAGE_LIMIT
    assert limits.MAX_IMAGE_PIXELS == 100_000_000
    assert ic.MAX_PACKAGE_PIXELS == PACKAGE_LIMIT
    assert not hasattr(limits, "MAX_EMBEDDED_HITS")
    assert not hasattr(limits, "MAX_IMAGE_NESTING")


# By bytes, not by name.


def test_images_count_by_their_bytes_wherever_they_sit(ic: ModuleType, tmp_path: Path) -> None:
    image = png_header(1000, 1000)
    members = [
        ("[Content_Types].xml", b"<Types/>"),
        ("word/document.xml", b"<w:document/>"),
        ("a/b/c/d/e/f/deep.png", image),
        ("word/media/wrong.txt", image),
        ("customXml/noextension", image),
        ("word/media/same1.png", image),
        ("word/media/same2.png", image),
    ]
    report = ic.check_images(write_zip(tmp_path / "names.docx", members))
    assert report.images == 5
    assert report.pixels == 5 * 1_000_000


def test_a_nested_zip_is_not_opened(ic: ModuleType, tmp_path: Path) -> None:
    inner = write_zip(tmp_path / "inner.zip", [(f"bomb{n}.png", png_header(20_000, 20_000)) for n in range(5)])
    package = docx_package(tmp_path / "nested.docx", [], [("word/embeddings/inner.zip", inner.read_bytes())])
    assert ic.check_images(package).pixels == 0


# Positive controls: fonts and the shapes of the real corpus.


def test_fonts_count_zero_even_with_an_svg_table_and_a_bomb_inside(ic: ModuleType, tmp_path: Path) -> None:
    svg_table = svg_with_uri(png_header(30_000, 30_000))
    ttf = b"\x00\x01\x00\x00\x00\x01\x00\x10" + b"SVG " + b"\x00" * 12 + svg_table + b"\xff\xfe\xc3\x28"
    for data in (ttf, b"OTTO" + svg_table, b"wOFF" + svg_table, b"wOF2" + svg_table, b"ttcf" + svg_table,
                 b"true" + svg_table):  # fmt: skip
        assert ic.member_pixels(data) == 0
    package = odt_package(tmp_path / "fonts.odt", [ttf], [("Fonts/font.ttf", ttf)])
    assert ic.check_images(package).pixels == 0


def test_obfuscated_docx_fonts_pass(ic: ModuleType, tmp_path: Path) -> None:
    noise = random.Random(26112847)  # noqa: S311 - fixed test noise, no secret
    jpeg_like = b"\xff\xd8\xff" + noise.randbytes(64 * 1024)
    bmp_like = b"BM" + noise.randbytes(64 * 1024)
    assert ic.sniff(jpeg_like) == "jpeg"
    assert ic.sniff(bmp_like) == "bmp"
    report = ic.check_images(docx_with_fonts(tmp_path / "fonts.docx", [jpeg_like, bmp_like]))
    assert report.pixels == 0
    ttf = b"\x00\x01\x00\x00" + noise.randbytes(4096)
    otf = b"OTTO" + noise.randbytes(4096)
    package = odt_package(tmp_path / "fonts.odt", [], [("Fonts/a.ttf", ttf), ("Fonts/b.otf", otf)])
    assert ic.check_images(package).pixels == 0


def test_200_random_jpeg_and_bmp_like_fonts_count_zero(ic: ModuleType, tmp_path: Path) -> None:
    # Quick 261129-74c: the marker search walks further than the old walk, and BMP reads more header
    # sizes and the BA prefix; random bytes behind the weak signatures must still count 0.
    fonts = []
    for seed in range(200):
        noise = random.Random(seed)  # noqa: S311 - fixed test noise, no secret
        for head in (b"\xff\xd8\xff", b"BM", b"BA"):
            font = head + noise.randbytes(64 * 1024)
            assert ic.member_pixels(font) == 0, (seed, head)
            fonts.append(font)
    report = ic.check_images(docx_with_fonts(tmp_path / "fonts.docx", fonts[:30]))
    assert (report.images, report.pixels) == (0, 0)


def test_a_broken_non_raster_member_passes_the_image_check(ic: ModuleType, tmp_path: Path) -> None:
    font = b"\x00\x01\x00\x00" + bytes(range(256)) * 800
    package = docx_with_fonts(tmp_path / "broken.docx", [font])
    scramble_near_the_end(package, "word/fonts/font1.odttf")
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() == "word/fonts/font1.odttf"  # positive control: the member is broken
    report = ic.check_images(package)
    assert (report.images, report.pixels) == (0, 0)


def test_bufi_shaped_packages_pass(ic: ModuleType, tmp_path: Path) -> None:
    for package in (docx_package(tmp_path / "bufi.docx", bufi_images()),
                    odt_package(tmp_path / "bufi.odt", bufi_images())):  # fmt: skip
        report = ic.check_images(package)
        assert report.images == 267
        assert abs(report.pixels - 158_065_325) <= 1_580_653


def test_1800107_shaped_packages_are_refused(ic: ModuleType, tmp_path: Path) -> None:
    assert len(bomb_images()) == 144
    assert refused_package(ic, docx_package(tmp_path / "bomb.docx", bomb_images()))
    assert refused_package(ic, odt_package(tmp_path / "bomb.odt", bomb_images()))


def test_an_unreadable_member_is_damaged(ic: ModuleType, tmp_path: Path) -> None:
    package = docx_package(tmp_path / "broken.docx", [png_header(10, 10) * 50])
    data = bytearray(package.read_bytes())
    at = data.find(b"word/media/image1.bin") + len("word/media/image1.bin")
    data[at + 10 : at + 20] = b"\xff" * 10  # scramble the deflate stream of the first member
    package.write_bytes(bytes(data))
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is not None
    with pytest.raises(Rejected) as caught:
        ic.check_images(package)
    assert caught.value.verdict == "damaged"
