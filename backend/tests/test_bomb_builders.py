"""The bombs and twins of tests/bomb_builders.py, checked on every machine (plan 02-34, Task 1).

Three statements are pinned here before the container measures anything:

1. Every carrier is a package the product takes: the pre-check (workers.precheck.judge, the code of
   the pre-check child) answers ok, the sanitizer writes its copy without a refusal and keeps the
   payload, every member is stored (ratio 1) and every ZIP limit holds. A carrier refused here would
   never reach soffice, and the container would measure the pre-check instead of the cap.
2. The pixel check counts zero measured members in every carrier (imagecheck.check_images).
3. The same "no raster member" holds on a second way that shares nothing with imagecheck (project
   rule: Gegenprobe nie mit dem Muster der Umsetzung): Pillow, restricted to its raster formats,
   cannot open a single member or office:binary-data payload, and a plain zipfile plus ElementTree
   walk finds no raster signature at the start of any of them. A positive control with a small real
   PNG member proves that this second way is not blind: there imagecheck counts one image AND Pillow
   opens it AND the signature walk finds it.

The sizes of the bombs are pinned against the product cap of the soffice profile (2304 MiB).
"""

import base64
import functools
import io
import struct
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Final
from xml.etree import ElementTree

import pytest
from PIL import Image, UnidentifiedImageError

from pii_redaction_backend.intake import imagecheck
from pii_redaction_backend.intake.limits import (
    MAX_SOURCE_BYTES,
    ZIP_MAX_ENTRIES,
    ZIP_MAX_MEMBER_BYTES,
    ZIP_MAX_NAME_BYTES,
    ZIP_MAX_TOTAL_BYTES,
)
from pii_redaction_backend.intake.sanitize import sanitize
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.workers import precheck
from tests.bomb_builders import (
    BI_RGB,
    BI_RLE8,
    EMR_STRETCHDIBITS,
    STRETCHDIBITS_FIXED,
    docx_with_payload,
    emf_dib_bomb,
    emf_small,
    odt_text_only,
    odt_with_payload,
    small_png,
    svg_huge_canvas,
    svg_small,
    svg_use_bomb,
)

MIB: Final = 1024 * 1024
_CAP = PROFILES["soffice"].address_space
assert _CAP is not None
CAP_BYTES: Final = _CAP

# The EMF bomb of a package member: 50 000 x 50 000 = 2.5 billion pixels, over the cap even at one
# byte per pixel (the 8 bit palette form, 2384 MiB against 2304 MiB) and about four times the cap at
# four bytes (the 32 bit form). The RLE stream is 19.8 MB, under ZIP_MAX_MEMBER_BYTES.
EMF_BOMB_SIDE: Final = 50_000
# The EMF bomb inside office:binary-data: the base64 text sits in one text node of content.xml, and
# the parser of xmlcheck and of the sanitizer (lxml without huge_tree) refuses a text node over
# 10,000,000 bytes. 28 000 x 28 000 gives 8.3 MB of base64 and 784 million pixels: 748 MiB at one
# byte per pixel (under the cap) and 2991 MiB at four (over it); which form LibreOffice decodes
# into is what the measurement shows.
EMF_TEXT_BOMB_SIDE: Final = 28_000
LIBXML_TEXT_NODE_MAX: Final = 10_000_000
# 2 ** 24 = 16.8 million rects behind one use element. At a few hundred bytes per expanded shape in
# a renderer that is several GiB; the factor is an estimate, the VmPeak is the measurement.
SVG_USE_LEVELS: Final = 24
# 60 000 x 60 000 user units = 3.6 billion pixels for a blur at one pixel per unit, about 13 GiB at
# four bytes; a renderer that rasterizes at frame size needs far less (a finding, not an error).
SVG_CANVAS_SIDE: Final = 60_000
# The twins: a raster of a few kilobytes.
TWIN_SIDE: Final = 32

PICTURE_MEMBERS: Final = {"emf": "Pictures/i.emf", "svg": "Pictures/i.svg", "png": "Pictures/i.png"}
ODT_BASE: Final = ("mimetype", "content.xml", "META-INF/manifest.xml")
DOCX_BASE: Final = ("[Content_Types].xml", "_rels/.rels", "word/_rels/document.xml.rels", "word/document.xml")

# Pillow restricted to raster plugins: without the list, its WMF stub plugin identifies an EMF as
# "WMF" (a vector stub), which would say nothing about rasters.
PILLOW_RASTER: Final = ("PNG", "JPEG", "GIF", "BMP", "DIB", "TIFF", "WEBP", "PPM", "TGA", "PCX", "ICO")
# The raster signatures of the second way, written from the format specifications, not from imagecheck.
RASTER_SIGNATURES: Final = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a", b"BM", b"II*\x00", b"MM\x00*")
OFFICE_BINARY_DATA: Final = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}binary-data"
SVG_IMAGE: Final = "{http://www.w3.org/2000/svg}image"
XLINK_HREF: Final = "{http://www.w3.org/1999/xlink}href"
DATA_URI_BASE64: Final = ";base64,"


# -- the cases, built once per module (the large bombs take a few seconds) --------------------------------

Build = Callable[[Path], Path]


@functools.cache
def bomb_cases() -> dict[str, tuple[str, Build, tuple[str, ...]]]:
    """name -> (format, builder, the member names the carrier must hold)."""
    bomb = emf_dib_bomb(EMF_BOMB_SIDE, EMF_BOMB_SIDE)
    text_bomb = emf_dib_bomb(EMF_TEXT_BOMB_SIDE, EMF_TEXT_BOMB_SIDE)
    plain_emf, plain_svg = emf_small(TWIN_SIDE), svg_small(TWIN_SIDE)
    emf_odt = (*ODT_BASE, PICTURE_MEMBERS["emf"])
    svg_odt = (*ODT_BASE, PICTURE_MEMBERS["svg"])
    docx = (*DOCX_BASE, "word/media/i.emf")
    return {
        "odt_text_only": ("odt", odt_text_only, ODT_BASE),
        "emf_odt_picture": ("odt", lambda p: odt_with_payload(p, bomb, "picture"), emf_odt),
        "emf_odt_picture_plain": ("odt", lambda p: odt_with_payload(p, plain_emf, "picture"), emf_odt),
        "emf_odt_binary_data": ("odt", lambda p: odt_with_payload(p, text_bomb, "binary_data"), ODT_BASE),
        "emf_odt_binary_data_plain": ("odt", lambda p: odt_with_payload(p, plain_emf, "binary_data"), ODT_BASE),
        "emf_docx_media": ("docx", lambda p: docx_with_payload(p, bomb), docx),
        "emf_docx_media_plain": ("docx", lambda p: docx_with_payload(p, plain_emf), docx),
        "svg_use_odt": ("odt", lambda p: odt_with_payload(p, svg_use_bomb(SVG_USE_LEVELS), "svg_picture"), svg_odt),
        "svg_huge_odt": (
            "odt",
            lambda p: odt_with_payload(p, svg_huge_canvas(SVG_CANVAS_SIDE), "svg_picture"),
            svg_odt,
        ),
        "svg_odt_plain": ("odt", lambda p: odt_with_payload(p, plain_svg, "svg_picture"), svg_odt),
    }


CASE_NAMES: Final = (
    "odt_text_only",
    "emf_odt_picture",
    "emf_odt_picture_plain",
    "emf_odt_binary_data",
    "emf_odt_binary_data_plain",
    "emf_docx_media",
    "emf_docx_media_plain",
    "svg_use_odt",
    "svg_huge_odt",
    "svg_odt_plain",
)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, tuple[str, Path, tuple[str, ...]]]:
    folder = tmp_path_factory.mktemp("bombs")
    out = {}
    for name, (fmt, build, members) in bomb_cases().items():
        out[name] = (fmt, build(folder / f"{name}.{fmt}"), members)
    return out


# -- the second way: zipfile, ElementTree, Pillow; nothing of imagecheck --------------------------------


def own_xml(data: bytes) -> ElementTree.Element:
    """ElementTree on the XML this module built itself in tmp_path (no foreign input, no entities)."""
    return ElementTree.fromstring(data)  # noqa: S314 - our own XML, built in this test run


def has_raster_signature(data: bytes) -> bool:
    return data.startswith(RASTER_SIGNATURES)


def pillow_opens(data: bytes) -> bool:
    """True when one of Pillow's raster plugins identifies the bytes (a bomb size counts as opened)."""
    try:
        with Image.open(io.BytesIO(data), formats=PILLOW_RASTER) as image:
            return image.size[0] > 0
    except Image.DecompressionBombError:
        return True
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        return False


def binary_data_payloads(archive: zipfile.ZipFile) -> list[bytes]:
    """The decoded office:binary-data of every .xml member, found with ElementTree."""
    found = []
    for name in archive.namelist():
        if name.endswith(".xml"):
            root = own_xml(archive.read(name))
            found += [base64.b64decode(node.text or "") for node in root.iter(OFFICE_BINARY_DATA)]
    return found


def svg_embedded_rasters(archive: zipfile.ZipFile) -> list[bytes]:
    """The decoded base64 data URIs of the image elements of every .svg member (inside the member)."""
    found = []
    for name in archive.namelist():
        if name.endswith(".svg"):
            for node in own_xml(archive.read(name)).iter(SVG_IMAGE):
                href = node.get(XLINK_HREF, "")
                if DATA_URI_BASE64 in href:
                    found.append(base64.b64decode(href.split(DATA_URI_BASE64, 1)[1]))
    return found


def second_way(path: Path) -> dict[str, int]:
    """Members and binary-data payloads that are rasters, counted without imagecheck."""
    with zipfile.ZipFile(path) as archive:
        blobs = [archive.read(info) for info in archive.infolist()] + binary_data_payloads(archive)
    return {
        "signature": sum(has_raster_signature(blob) for blob in blobs),
        "pillow": sum(pillow_opens(blob) for blob in blobs),
    }


# -- the carriers ------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", CASE_NAMES)
def test_every_carrier_is_a_valid_package_under_every_zip_limit(
    built: dict[str, tuple[str, Path, tuple[str, ...]]], name: str
) -> None:
    _, path, members = built[name]
    assert path.stat().st_size <= MAX_SOURCE_BYTES
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        infos = archive.infolist()
        assert tuple(info.filename for info in infos) == members
        assert len(infos) <= ZIP_MAX_ENTRIES
        assert sum(info.file_size for info in infos) <= ZIP_MAX_TOTAL_BYTES
        for info in infos:
            assert info.compress_type == zipfile.ZIP_STORED, info.filename
            assert info.compress_size == info.file_size, info.filename  # ratio 1
            assert info.file_size <= ZIP_MAX_MEMBER_BYTES, info.filename
            assert len(info.filename.encode()) <= ZIP_MAX_NAME_BYTES
        for info in infos:
            if info.filename.endswith(".xml"):
                own_xml(archive.read(info))  # well formed


@pytest.mark.parametrize("name", CASE_NAMES)
def test_the_pre_check_takes_every_carrier_and_counts_no_raster_member(
    built: dict[str, tuple[str, Path, tuple[str, ...]]], name: str
) -> None:
    fmt, path, _ = built[name]
    answer = precheck.judge(path, "odt" if fmt == "odt" else "docx")
    assert answer["verdict"] == "ok", answer
    assert answer["format"] == fmt
    report = imagecheck.check_images(path)
    assert (report.images, report.pixels) == (0, 0)


@pytest.mark.parametrize("name", CASE_NAMES)
def test_the_sanitizer_keeps_the_payload(
    built: dict[str, tuple[str, Path, tuple[str, ...]]], name: str, tmp_path: Path
) -> None:
    fmt, path, _ = built[name]
    copy = tmp_path / f"clean.{fmt}"
    sanitize(path, copy, "odt" if fmt == "odt" else "docx")  # raises Rejected on a refusal
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(copy) as clean:
        for info in source.infolist():
            if not info.filename.endswith((".xml", ".rels")):
                assert clean.read(info.filename) == source.read(info), info.filename
        assert binary_data_payloads(clean) == binary_data_payloads(source)
    report = imagecheck.check_images(copy)
    assert (report.images, report.pixels) == (0, 0)


@pytest.mark.parametrize("name", CASE_NAMES)
def test_no_raster_member_on_the_second_way(built: dict[str, tuple[str, Path, tuple[str, ...]]], name: str) -> None:
    _, path, _ = built[name]
    assert second_way(path) == {"signature": 0, "pillow": 0}


def test_positive_control_a_real_png_member_is_seen_on_both_ways(tmp_path: Path) -> None:
    path = odt_with_payload(tmp_path / "png.odt", small_png(TWIN_SIDE), "picture", ext="png")
    assert precheck.judge(path, "odt")["verdict"] == "ok"
    report = imagecheck.check_images(path)
    assert (report.images, report.pixels) == (1, TWIN_SIDE * TWIN_SIDE)
    assert second_way(path) == {"signature": 1, "pillow": 1}


def test_positive_control_a_png_inside_binary_data_is_seen_by_the_second_way(tmp_path: Path) -> None:
    # The binary-data path of the second way is not blind either; imagecheck counts it 0 (left to the cap).
    path = odt_with_payload(tmp_path / "png-text.odt", small_png(TWIN_SIDE), "binary_data")
    assert imagecheck.check_images(path).images == 0
    assert second_way(path) == {"signature": 1, "pillow": 1}


def test_the_harmless_svg_twin_carries_a_raster_inside_its_member_and_the_bombs_carry_none(
    built: dict[str, tuple[str, Path, tuple[str, ...]]],
) -> None:
    rasters = {}
    for name in ("svg_odt_plain", "svg_use_odt", "svg_huge_odt"):
        with zipfile.ZipFile(built[name][1]) as archive:
            rasters[name] = svg_embedded_rasters(archive)
    assert len(rasters["svg_odt_plain"]) == 1
    with Image.open(io.BytesIO(rasters["svg_odt_plain"][0]), formats=["PNG"]) as image:
        assert image.size == (TWIN_SIDE, TWIN_SIDE)
    assert rasters["svg_use_odt"] == []
    assert rasters["svg_huge_odt"] == []


def test_the_carriers_differ_from_the_text_only_carrier_by_the_picture_only(
    built: dict[str, tuple[str, Path, tuple[str, ...]]],
) -> None:
    with zipfile.ZipFile(built["odt_text_only"][1]) as archive:
        idle = archive.read("content.xml").decode()
    assert "<draw:frame" not in idle
    assert "<text:p>Probe</text:p>" in idle
    for name in CASE_NAMES[1:]:
        with zipfile.ZipFile(built[name][1]) as archive:
            text = archive.read("word/document.xml" if "docx" in name else "content.xml").decode()
        assert "Probe</" in text, name


# -- the builders --------------------------------------------------------------------------------------


def _stretchdibits(data: bytes) -> tuple[bytes, bytes, tuple[int, ...]]:
    """BMI, bits and (width, height, bit count, compression) of the one EMR_STRETCHDIBITS behind the header."""
    header_size = struct.unpack_from("<I", data, 4)[0]
    kind, size = struct.unpack_from("<II", data, header_size)
    assert kind == EMR_STRETCHDIBITS
    assert size % 4 == 0
    off_bmi, cb_bmi, off_bits, cb_bits = struct.unpack_from("<4I", data, header_size + 48)
    assert off_bmi == STRETCHDIBITS_FIXED
    record = data[header_size : header_size + size]
    bmi, bits = record[off_bmi : off_bmi + cb_bmi], record[off_bits : off_bits + cb_bits]
    assert len(bits) == cb_bits
    _, width, height, _, count, compression = struct.unpack_from("<IiiHHI", bmi)
    return bmi, bits, (width, height, count, compression)


def rle8_line_widths(bits: bytes) -> list[int]:
    """The pixel count of every line of a BI_RLE8 stream that uses encoded runs and the two end codes only."""
    widths, current, at = [], 0, 0
    while at < len(bits):
        count, value = bits[at], bits[at + 1]
        at += 2
        if count:
            current += count
        elif value in {0, 1}:
            widths.append(current)
            current = 0
            if value == 1:
                assert at == len(bits)
        else:
            pytest.fail(f"escape {value} is not written by the builder")
    return widths


@pytest.mark.parametrize("side", [EMF_BOMB_SIDE, EMF_TEXT_BOMB_SIDE])
def test_the_emf_bomb_declares_its_size_and_encodes_every_pixel(side: int) -> None:
    data = emf_dib_bomb(side, side)
    assert data[40:44] == b" EMF"
    _, bits, (width, height, count, compression) = _stretchdibits(data)
    assert (width, height, count, compression) == (side, side, 8, BI_RLE8)
    assert rle8_line_widths(bits) == [side] * side
    # Deterministic: the same bytes on every run and machine.
    assert emf_dib_bomb(side, side) == data


def test_the_bomb_sizes_against_the_cap() -> None:
    assert CAP_BYTES == 2304 * MIB
    assert EMF_BOMB_SIDE**2 > CAP_BYTES  # one byte per pixel
    assert EMF_TEXT_BOMB_SIDE**2 < CAP_BYTES < 4 * EMF_TEXT_BOMB_SIDE**2  # only the 32 bit form is over it
    assert len(emf_dib_bomb(EMF_BOMB_SIDE, EMF_BOMB_SIDE)) < ZIP_MAX_MEMBER_BYTES
    encoded = base64.b64encode(emf_dib_bomb(EMF_TEXT_BOMB_SIDE, EMF_TEXT_BOMB_SIDE))
    assert len(encoded) < LIBXML_TEXT_NODE_MAX
    assert SVG_CANVAS_SIDE**2 > CAP_BYTES  # one byte per pixel


def test_the_emf_twin_carries_an_uncompressed_raster() -> None:
    data = emf_small(TWIN_SIDE)
    _, bits, (width, height, count, compression) = _stretchdibits(data)
    assert (width, height, count, compression) == (TWIN_SIDE, TWIN_SIDE, 24, BI_RGB)
    assert len(bits) == TWIN_SIDE * ((TWIN_SIDE * 3 + 3) // 4 * 4)
    assert any(bits)
    assert len(data) < 8 * 1024


def _uses(root: ElementTree.Element) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for node in root.iter():
        node_id = node.get("id")
        if node_id is not None:
            groups[node_id] = [
                use.get(XLINK_HREF, "").lstrip("#") for use in node.iter("{http://www.w3.org/2000/svg}use")
            ]
    return groups


def test_the_use_bomb_expands_to_two_to_the_levels_shapes() -> None:
    root = own_xml(svg_use_bomb(SVG_USE_LEVELS))
    groups = _uses(root)
    memo: dict[str, int] = {}

    def shapes(node_id: str) -> int:
        if node_id not in memo:
            memo[node_id] = sum(shapes(child) for child in groups[node_id]) if groups[node_id] else 1
        return memo[node_id]

    assert shapes(f"l{SVG_USE_LEVELS}") == 2**SVG_USE_LEVELS
    assert len(svg_use_bomb(SVG_USE_LEVELS)) < 8 * 1024
    # No level refers to itself or above: no cycle a renderer could stop at.
    for level in range(1, SVG_USE_LEVELS + 1):
        assert groups[f"l{level}"] == [f"l{level - 1}"] * 2


def test_the_canvas_bomb_declares_its_canvas_and_a_blur() -> None:
    root = own_xml(svg_huge_canvas(SVG_CANVAS_SIDE))
    assert (root.get("width"), root.get("height")) == (str(SVG_CANVAS_SIDE), str(SVG_CANVAS_SIDE))
    assert next(root.iter("{http://www.w3.org/2000/svg}feGaussianBlur"), None) is not None
    rect = next(root.iter("{http://www.w3.org/2000/svg}rect"))
    assert rect.get("filter") == "url(#f)"
