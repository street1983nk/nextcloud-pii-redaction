"""The header-only pixel count of DOCX and ODT packages (owner 28.11.2026, quick 261128-st4).

Run 46177278034: 1800107_pdf.odt holds 144 PNG with 945,375,721 pixels (VmPeak of soffice 4.58 GB);
BMBF_BuFI-2024 holds 267 images with 158,065,325 pixels and converts under 1.5 GB.
Security model: the RLIMIT_AS of soffice is the boundary, this count is the first line before it.
Independent encoders: pymupdf writes the PNG and JPEG, Pillow the GIF, APNG, BMP, TIFF and WebP;
the limit tests use hand written headers with large declared sizes, nothing is ever decoded.
"""

import io
import random
import struct
import time
import zipfile
from pathlib import Path
from types import ModuleType

import pymupdf
import pytest
from PIL import Image

from pii_redaction_backend.intake.verdict import Rejected
from tests.intake_builders import (
    bomb_images,
    bufi_images,
    dib_header,
    docx_package,
    emf,
    emf_bitmap_record,
    emf_plus_bitmap,
    emf_record,
    emf_with_dib,
    gif_header,
    gzip_member,
    jpeg_header,
    odt_package,
    png_header,
    svg_with_uri,
    wmf_record,
    wmf_with_dib,
    write_zip,
)

PACKAGE_LIMIT = 400_000_000


@pytest.fixture
def ic() -> ModuleType:
    from pii_redaction_backend.intake import imagecheck

    return imagecheck


def refused(ic: ModuleType, data: bytes) -> bool:
    """True when the member is refused; a refusal is always too_large, never another word."""
    try:
        ic.member_pixels(data)
    except Rejected as rejected:
        word = rejected.verdict
    else:
        return False
    assert word == "too_large"
    return True


def refused_package(ic: ModuleType, path: Path) -> bool:
    try:
        ic.check_images(path)
    except Rejected as rejected:
        word = rejected.verdict
    else:
        return False
    assert word == "too_large"
    return True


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


# Unreadable headers of measured raster formats.


@pytest.mark.parametrize(
    "case",
    [
        "bigtiff_le",
        "bigtiff_be",
        "tiff_ifd_loop",
        "png_cut_after_20_bytes",
        "png_without_idat",
        "jpeg_soi_eoi",
        "jpeg_segment_past_the_end",
        "gif_walk_past_the_end",
        "png_zero_width",
        "jpeg_zero_height",
        "gif_zero_screen",
        "bmp_zero_width",
    ],
)
def test_unreadable_or_zero_sized_headers_are_refused(ic: ModuleType, case: str) -> None:
    loop = b"II*\x00\x08\x00\x00\x00" + struct.pack("<H", 2) + struct.pack("<HHII", 256, 4, 1, 8)
    loop += struct.pack("<HHII", 257, 4, 1, 8) + struct.pack("<I", 8)
    bmp = bytearray(_pillow(_colours((9, 6), 1), "BMP"))
    struct.pack_into("<i", bmp, 18, 0)
    data = {
        "bigtiff_le": b"II+\x00\x08\x00\x00\x00\x10\x00\x00\x00\x00\x00\x00\x00",
        "bigtiff_be": b"MM\x00+\x00\x08\x00\x00\x00\x00\x00\x00\x00\x10",
        "tiff_ifd_loop": loop,
        "png_cut_after_20_bytes": png_header(10, 10)[:20],
        "png_without_idat": png_header(10, 10, idat=False),
        "jpeg_soi_eoi": b"\xff\xd8\xff\xd9",
        "jpeg_segment_past_the_end": b"\xff\xd8\xff\xe0\x40\x00JFIF",
        "gif_walk_past_the_end": gif_header(4, 4, [(4, 4)])[:-4],
        "png_zero_width": png_header(0, 10),
        "jpeg_zero_height": jpeg_header(10, 0),
        "gif_zero_screen": gif_header(0, 0, []),
        "bmp_zero_width": bytes(bmp),
    }[case]
    assert refused(ic, data)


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
    from pii_redaction_backend.intake.limits import MAX_EMBEDDED_HITS, MAX_IMAGE_NESTING, MAX_PACKAGE_PIXELS

    assert MAX_PACKAGE_PIXELS == PACKAGE_LIMIT
    assert MAX_EMBEDDED_HITS == 4096
    assert MAX_IMAGE_NESTING == 3
    assert ic.MAX_PACKAGE_PIXELS == PACKAGE_LIMIT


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


@pytest.mark.parametrize(
    "fmt",
    ["photoshop", "jp2_box", "j2k_codestream", "jxl_codestream", "jxl_box", "heic", "heix", "mif1", "avif",
     "qoi", "pnm_p1", "pnm_p4", "pnm_p6", "pnm_p7", "sun_raster", "xpm", "xbm"],
)  # fmt: skip
def test_unparsed_raster_formats_are_refused(ic: ModuleType, fmt: str) -> None:
    data = {
        "photoshop": b"8BPS\x00\x01" + b"\x00" * 20,
        "jp2_box": b"\x00\x00\x00\x0cjP  \r\n\x87\n" + b"\x00" * 20,
        "j2k_codestream": b"\xff\x4f\xff\x51" + b"\x00" * 20,
        "jxl_codestream": b"\xff\x0a" + b"\x00" * 20,
        "jxl_box": b"\x00\x00\x00\x0cJXL \r\n\x87\n" + b"\x00" * 20,
        "heic": b"\x00\x00\x00\x18ftypheic" + b"\x00" * 16,
        "heix": b"\x00\x00\x00\x18ftypheix" + b"\x00" * 16,
        "mif1": b"\x00\x00\x00\x18ftypmif1" + b"\x00" * 16,
        "avif": b"\x00\x00\x00\x18ftypavif" + b"\x00" * 16,
        "qoi": b"qoif" + struct.pack(">II", 10, 10) + b"\x04\x00",
        "pnm_p1": b"P1\n2 2\n0 1 1 0\n",
        "pnm_p4": b"P4 8 1\n\x00",
        "pnm_p6": b"P6\n1 1\n255\n\x00\x00\x00",
        "pnm_p7": b"P7\nWIDTH 1\nHEIGHT 1\n",
        "sun_raster": b"\x59\xa6\x6a\x95" + b"\x00" * 28,
        "xpm": b'/* XPM */\nstatic char *x[] = {"1 1 1 1", ". c None", "."};\n',
        "xbm": b"#define x_width 8\n#define x_height 1\nstatic char x_bits[] = {0x00};\n",
    }[fmt]
    assert refused(ic, data)


# EMF, WMF and EMF+.


@pytest.mark.parametrize("record", ["bitblt", "stretchblt", "maskblt", "plgblt", "setdibits", "stretchdibits",
                                    "alphablend", "transparentblt"])  # fmt: skip
def test_an_emf_declaring_a_huge_rle8_dib_in_a_bitmap_record_is_refused(ic: ModuleType, record: str) -> None:
    kind = {"bitblt": 0x4C, "stretchblt": 0x4D, "maskblt": 0x4E, "plgblt": 0x4F, "setdibits": 0x50,
            "stretchdibits": 0x51, "alphablend": 0x72, "transparentblt": 0x74}[record]  # fmt: skip
    assert refused(ic, emf_with_dib(50_000, 50_000, kind=kind))
    assert ic.member_pixels(emf_with_dib(64, 64, kind=kind)) >= 4096


@pytest.mark.parametrize("record", ["stretchdib", "dibstretchblt", "dibbitblt", "setdibtodev"])
def test_a_wmf_declaring_a_huge_rle8_dib_is_refused(ic: ModuleType, record: str) -> None:
    function = {"stretchdib": 0x0F43, "dibstretchblt": 0x0B41, "dibbitblt": 0x0940, "setdibtodev": 0x0D33}[record]
    assert refused(ic, wmf_with_dib(50_000, 50_000, function=function))
    assert ic.member_pixels(wmf_with_dib(64, 64, function=function)) == 4096
    assert ic.member_pixels(wmf_with_dib(64, 64, function=function, placeable=False)) == 4096


def test_a_legit_emf_with_a_small_dib_passes_and_counts_it(ic: ModuleType) -> None:
    assert ic.member_pixels(emf_with_dib(64, 64)) == 4096
    core = emf([emf_bitmap_record(0x51, dib_header(64, 64, core=True) + b"\x00" * 8)])
    assert ic.member_pixels(core) == 4096
    assert ic.member_pixels(emf([])) == 0


def test_an_emf_with_a_broken_record_after_a_small_dib_passes(ic: ModuleType) -> None:
    broken = struct.pack("<II", 0x51, 6)  # Size 6: not a multiple of 4
    assert ic.member_pixels(emf_with_dib(64, 64, after=broken)) == 4096
    beyond = struct.pack("<II", 0x51, 0x7FFF_FFF0)
    assert ic.member_pixels(emf_with_dib(64, 64, after=beyond)) == 4096


def test_a_wmf_record_of_size_zero_ends_the_walk_at_once(ic: ModuleType) -> None:
    zero = struct.pack("<IH", 0, 0x0F43) + b"\x00" * 64
    started = time.monotonic()
    assert ic.member_pixels(wmf_with_dib(64, 64, after=zero)) == 4096
    assert time.monotonic() - started < 1.0


def test_a_wmf_bitblt_without_a_bitmap_counts_nothing(ic: ModuleType) -> None:
    plain = wmf_record(0x0940, b"\x00" * 18)  # 12 words: the variant without a bitmap
    assert ic.member_pixels(wmf_with_dib(64, 64, after=plain)) == 4096


def test_an_emf_plus_bitmap_header_counts(ic: ModuleType) -> None:
    assert refused(ic, emf([emf_plus_bitmap(20_000, 20_000)]))
    assert ic.member_pixels(emf([emf_plus_bitmap(100, 50)])) == 5000
    # A continuation object is left to the cap (T-261128-st4-05).
    assert ic.member_pixels(emf([emf_plus_bitmap(20_000, 20_000, continued=True)])) == 0


# Embedded signatures in metafiles.


def test_png_inside_a_metafile_counts_and_too_many_hits_are_refused(ic: ModuleType) -> None:
    comment = emf_record(0x46, struct.pack("<I", 0) + png_header(100, 100))
    assert ic.member_pixels(emf([comment])) == 10_000
    assert refused(ic, emf([emf_record(0x46, png_header(10_000, 10_001))]))
    harmless = emf_record(0x46, b"\x89PNG\r\n\x1a\n" * 4096)
    assert ic.member_pixels(emf([harmless])) == 0
    assert refused(ic, emf([emf_record(0x46, b"\x89PNG\r\n\x1a\n" * 4097)]))


def test_random_bytes_with_a_jpeg_soi_inside_an_emf_are_ignored(ic: ModuleType) -> None:
    noise = random.Random(261128).randbytes(4000)  # noqa: S311 - fixed test noise, no secret
    noise = noise[:1000] + b"\xff\xd8\xff" + noise[1000:2000] + b"GIF89a" + noise[2000:]
    assert ic.member_pixels(emf([emf_record(0x46, noise)])) == 0


def test_an_svm_member_is_scanned_for_embedded_images(ic: ModuleType) -> None:
    svm = b"VCLMTF" + b"\x00" * 40 + png_header(10_000, 10_001)
    assert refused(ic, svm)
    assert ic.member_pixels(b"VCLMTF" + b"\x00" * 40 + png_header(10, 10)) == 100


# gzip members.


def test_svgz_with_a_bomb_inside_is_refused(ic: ModuleType) -> None:
    assert refused(ic, gzip_member(svg_with_uri(png_header(10_000, 10_001))))
    assert ic.member_pixels(gzip_member(svg_with_uri(png_header(10, 10)))) == 100
    assert ic.member_pixels(gzip_member(emf_with_dib(64, 64))) == 4096


def test_gzip_over_its_cap_inside_gzip_or_with_trailing_data_is_refused(ic: ModuleType) -> None:
    assert refused(ic, gzip_member(b"\x00" * (10 * 1024 * 1024)))
    assert refused(ic, gzip_member(gzip_member(png_header(1, 1))))
    assert refused(ic, gzip_member(png_header(1, 1)) + b"trailing")
    assert refused(ic, gzip_member(png_header(1, 1))[:-6])


# SVG and XML.


def test_svg_is_found_after_a_long_comment_and_in_utf16(ic: ModuleType) -> None:
    bomb = svg_with_uri(png_header(10_000, 10_001))
    assert refused(ic, b"<?xml version='1.0'?><!--" + b"x" * 200_000 + b"-->" + bomb)
    assert refused(ic, b"\xff\xfe" + bomb.decode().encode("utf-16-le"))
    assert refused(ic, b"\xfe\xff" + bomb.decode().encode("utf-16-be"))
    prefixed = bomb.replace(b"<svg ", b"<s:svg xmlns:s='x' ").replace(b"</svg>", b"</s:svg>")
    assert refused(ic, prefixed)


def test_base64_and_percent_encoded_data_uris_are_measured(ic: ModuleType) -> None:
    assert ic.member_pixels(svg_with_uri(png_header(10, 20))) == 200
    assert ic.member_pixels(svg_with_uri(png_header(10, 20), encoding="percent")) == 200
    assert refused(ic, svg_with_uri(png_header(10_000, 10_001), encoding="percent"))
    spaced = svg_with_uri(png_header(10, 20)).replace(b"base64,", b"base64,\n ")
    assert ic.member_pixels(spaced) == 200


def test_nested_svg_data_uris_pass_to_depth_three_and_deeper_is_refused(ic: ModuleType) -> None:
    def nested(levels: int) -> bytes:
        inner = svg_with_uri(png_header(10, 10))
        for _ in range(levels):
            inner = svg_with_uri(inner, "image/svg+xml")
        return inner

    assert ic.member_pixels(nested(3)) == 100
    assert refused(ic, nested(3 + 1))


def test_an_unparsable_data_uri_payload_is_refused(ic: ModuleType) -> None:
    assert refused(ic, b'<svg><image href="data:image/png;base64,!!!notbase64"/></svg>')
    assert refused(ic, svg_with_uri(b"not an image at all"))
    assert refused(ic, svg_with_uri(b"no svg tag here", "image/svg+xml"))


def test_an_svg_without_data_uris_counts_zero(ic: ModuleType) -> None:
    assert ic.member_pixels(b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="9" height="9"/></svg>') == 0


def test_fonts_count_zero_even_with_an_svg_table_and_a_bomb_inside(ic: ModuleType, tmp_path: Path) -> None:
    svg_table = svg_with_uri(png_header(30_000, 30_000))
    ttf = b"\x00\x01\x00\x00\x00\x01\x00\x10" + b"SVG " + b"\x00" * 12 + svg_table + b"\xff\xfe\xc3\x28"
    for data in (ttf, b"OTTO" + svg_table, b"wOFF" + svg_table, b"wOF2" + svg_table, b"ttcf" + svg_table,
                 b"true" + svg_table):  # fmt: skip
        assert ic.member_pixels(data) == 0
    package = odt_package(tmp_path / "fonts.odt", [ttf], [("Fonts/font.ttf", ttf)])
    assert ic.check_images(package).pixels == 0


def test_office_binary_data_is_measured(ic: ModuleType) -> None:
    import base64

    def part(image: bytes) -> bytes:
        head = b'<office:document-content xmlns:office="o"><draw:image><office:binary-data>\n'
        return head + base64.encodebytes(image) + b"</office:binary-data></draw:image></office:document-content>"

    assert refused(ic, part(png_header(10_000, 10_001)))
    assert ic.member_pixels(part(png_header(10, 10))) == 100
    assert refused(ic, b"<office:document-content><office:binary-data>@@@</office:binary-data>")


# Positive control: shapes of the real corpus.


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
