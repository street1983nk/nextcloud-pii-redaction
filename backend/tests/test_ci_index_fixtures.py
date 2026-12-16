"""The fixture builder of the position index, checked without the engine that reads the index.

ci/make_index_fixtures.py writes one test file per case class of 03-RESEARCH.md
(Pattern 4, the measured table, the Wave 0 gaps). These tests check the
builder itself: every file exists, every marker stands where its class says,
the OCR markers stand only as pixels, and the builder never imports PyMuPDF
(Gegenprobe-Regel: a fixture built with the API that later finds it proves
nothing, T-03-01).

The markers contain the canary PIIKANARIE7Q4XZ9, so an assert that printed one
would put it into a public job log (L-02-15, T-03-02). Every assert here
therefore carries a truth value on its line and names a marker only through
fingerprint(); _leaky_asserts() holds that rule as an AST gate over this file.
"""

import ast
import hashlib
import posixpath
import re
import subprocess
import sys
import unicodedata
import zipfile
import zlib
from pathlib import Path
from types import ModuleType
from xml.etree import ElementTree

import pytest

from pii_redaction_backend.intake.limits import MAX_RENDER_PIXELS, ZIP_MAX_ENTRIES
from pii_redaction_backend.intake.zipcheck import check_zip
from tests import index_markers
from tests.conftest import REPO_ROOT, ci_module
from tests.index_markers import CANARY, MARKERS, fingerprint

BUILDER = REPO_ROOT / "ci" / "make_index_fixtures.py"
THIS_FILE = Path(__file__)
FORBIDDEN_MODULES = ("pymupdf", "fitz")
# What the index normalisation drops and maps to a space (03-RESEARCH.md, Pattern 2), rebuilt here
# from the research text instead of imported, so the check stays independent of the index code.
DROPPED = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")
SPACES = frozenset("\u00a0\u202f\u2007")


def builder() -> ModuleType:
    return ci_module("make_index_fixtures")


def pdf_classes() -> set[str]:
    return {name for name in MARKERS if name.startswith("pdf_")}


@pytest.fixture(scope="module")
def pdf_made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[tuple[str, str, str]]]:
    outdir = tmp_path_factory.mktemp("pdf")
    return outdir, builder().write_pdf_cases(outdir)


# -- the gates of this file ------------------------------------------------------------------


def forbidden_imports(source: str) -> list[str]:
    """Every module of FORBIDDEN_MODULES the source imports, by statement or by name string."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        elif isinstance(node, ast.Call):
            names = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
            callee = node.func
            called = callee.attr if isinstance(callee, ast.Attribute) else getattr(callee, "id", "")
            if called not in ("import_module", "__import__"):
                names = []
        found.extend(name.split(".")[0] for name in names if name.split(".")[0] in FORBIDDEN_MODULES)
    return found


def literal_table(source: str, name: str) -> dict[str, str]:
    """The module level dict literal assigned to name, read with ast, never imported."""
    for node in ast.parse(source).body:
        target = node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if isinstance(target, ast.Name) and target.id == name and node.value is not None:  # type: ignore[union-attr]
            value = ast.literal_eval(node.value)  # type: ignore[union-attr]
            assert isinstance(value, dict)
            return value
    raise AssertionError(f"no literal table {name}")


def table_mismatches(left: dict[str, str], right: dict[str, str]) -> list[str]:
    """The class names whose markers differ between two tables, or that only one table has."""
    return sorted(key for key in left.keys() | right.keys() if left.get(key) != right.get(key))


def prefix_pairs(markers: dict[str, str]) -> list[tuple[str, str]]:
    """Pairs of classes whose marker is a prefix of the other marker (a search could not tell them apart)."""
    return sorted(
        (first, second)
        for first, one in markers.items()
        for second, other in markers.items()
        if first != second and other.startswith(one)
    )


def _mentions_marker(node: ast.AST) -> bool:
    """Whether an expression uses a marker other than through fingerprint()."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "fingerprint":
        return False
    if isinstance(node, ast.Name) and node.id in ("marker", "markers", "MARKERS", "CANARY"):
        return True
    return any(_mentions_marker(child) for child in ast.iter_child_nodes(node))


def leaky_asserts(source: str) -> list[int]:
    """Lines of asserts whose test or message could print a marker in the clear."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Assert)
        and (_mentions_marker(node.test) or (node.msg is not None and _mentions_marker(node.msg)))
    ]


def test_the_import_gate_fires_on_every_shape_and_passes_the_builder() -> None:
    assert forbidden_imports("import pymupdf\n") == ["pymupdf"]
    assert forbidden_imports("import fitz as f\n") == ["fitz"]
    assert forbidden_imports("from pymupdf.utils import x\n") == ["pymupdf"]
    assert forbidden_imports("import importlib\nimportlib.import_module('fitz')\n") == ["fitz"]
    assert forbidden_imports("__import__('pymupdf')\n") == ["pymupdf"]
    assert forbidden_imports("import zlib\nprint('fitz')\n") == []
    assert forbidden_imports(BUILDER.read_text(encoding="utf-8")) == []


def test_the_marker_tables_of_builder_and_tests_are_equal() -> None:
    source = BUILDER.read_text(encoding="utf-8")
    built = literal_table(source, "MARKERS")
    forged = literal_table(source.replace('"pdf_base": "', '"pdf_base": "X', 1), "MARKERS")

    # Results first, then the assert: pytest would print the arguments of a call on the assert line.
    real = table_mismatches(built, MARKERS)
    changed = table_mismatches(forged, MARKERS)
    missing = table_mismatches({k: v for k, v in built.items() if k != "pdf_tiny"}, MARKERS)

    assert real == []
    # Self test: a changed value and a missing class are both reported, by class name only.
    assert changed == ["pdf_base"]
    assert missing == ["pdf_tiny"]


def test_the_assert_gate_fires_on_a_plain_marker_and_passes_this_file() -> None:
    forged = (
        "def t(marker):\n    assert marker in data\n    assert ok, f'{marker}'\n    assert ok, fingerprint(marker)\n"
    )

    assert leaky_asserts(forged) == [2, 3]
    assert leaky_asserts(THIS_FILE.read_text(encoding="utf-8")) == []


# -- the marker table ------------------------------------------------------------------------


def test_every_marker_is_the_canary_plus_a_distinct_suffix() -> None:
    suffixes = [value.removeprefix(CANARY) for value in MARKERS.values()]
    shaped = all(value.startswith(CANARY) for value in MARKERS.values())
    plain = all(re.fullmatch(r"[A-Z0-9]+", suffix) for suffix in suffixes)

    canary_kept = CANARY == "PIIKANARIE7Q4XZ9"
    pairs = prefix_pairs(MARKERS)
    forged = prefix_pairs({"a": CANARY + "AB", "b": CANARY + "ABC"})

    assert canary_kept
    assert shaped
    assert plain
    assert len(set(suffixes)) == len(suffixes)
    assert pairs == []
    # Self test: a marker that starts another marker is reported.
    assert forged == [("a", "b")]


def test_the_fingerprint_is_the_short_sha256() -> None:
    value = "Beispielwert"

    assert fingerprint(value) == hashlib.sha256(value.encode()).hexdigest()[:16]
    assert re.fullmatch(r"[0-9a-f]{16}", fingerprint(value))
    assert fingerprint(value) != fingerprint(value + "x")


def test_marker_returns_the_table_value_and_refuses_an_unknown_class() -> None:
    same = index_markers.marker("pdf_base") == MARKERS["pdf_base"]

    assert same
    with pytest.raises(KeyError):
        index_markers.marker("no_such_class")


def test_every_hint_word_is_a_closed_list_word_of_a_known_class() -> None:
    known = set(MARKERS.keys())
    assert set(index_markers.CLASS_HINTS) <= known
    assert all(re.fullmatch(r"[a-z_]{1,32}", word) for word in index_markers.CLASS_HINTS.values())
    # The counterparts expect no hint at all; they must not sit in the table.
    assert not set(index_markers.CLASS_HINTS) & index_markers.COUNTERPARTS


# -- the PDF files ---------------------------------------------------------------------------


def test_every_pdf_class_has_a_file(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = pdf_made

    assert {case for _, case, _ in made} == pdf_classes()
    assert all((outdir / name).is_file() for name, _, _ in made)
    assert len(list(outdir.iterdir())) == len({name for name, _, _ in made})


def test_the_pdf_names_are_plain_ascii_without_the_canary(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    names = {name for name, _, _ in pdf_made[1]}

    assert all(re.fullmatch(r"[a-z0-9_]+\.pdf", name) for name in names)
    clean = all(CANARY.lower() not in name.lower() for name in names)
    assert clean


def test_every_pdf_has_a_header_and_ends_with_eof(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = pdf_made
    for name, case, _ in made:
        raw = (outdir / name).read_bytes()
        assert raw.startswith(b"%PDF-"), case
        assert raw.rstrip().endswith(b"%%EOF"), case


def test_every_drawn_marker_stands_in_the_raw_bytes(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = pdf_made
    special = index_markers.PIXEL_ONLY | {"pdf_tounicode"}
    for name, case, marker in made:
        if case in special:
            continue
        found = marker.encode("ascii") in (outdir / name).read_bytes()
        assert found, f"{case}: marker {fingerprint(marker)} missing in the raw bytes"


def test_the_ocr_markers_stand_only_as_pixels(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = pdf_made
    pixel_cases = [(name, case, marker) for name, case, marker in made if case in index_markers.PIXEL_ONLY]

    assert {case for _, case, _ in pixel_cases} == {
        "pdf_ocr_image",
        "pdf_ocr_inline",
        "pdf_ocr_large",
        "pdf_ocr_bitmap",
    }
    for name, case, marker in pixel_cases:
        raw = (outdir / name).read_bytes()
        hidden = marker.encode("ascii") not in raw and CANARY.encode() not in raw
        assert hidden, f"{case}: marker {fingerprint(marker)} readable without OCR"
        assert b"/Subtype /Image" in raw or b"BI " in raw, case


def test_the_tounicode_font_maps_the_six_special_characters(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = pdf_made
    raw = (outdir / "pdf_tounicode.pdf").read_bytes()
    codes = builder().SPECIAL_CODES

    assert {ord(ch) for ch in codes.values()} == {0xFB01, 0x00AD, 0x00A0, 0x200B, 0x200D, 0xFEFF, 0x0301}
    for code, char in codes.items():
        assert f"<{code:02X}> <{ord(char):04X}>".encode() in raw, hex(code)
    assert b"/ToUnicode" in raw
    assert b"/Differences" in raw


def _normalize(raw: str) -> str:
    """The rule of Pattern 2: base plus combining marks per group, drop, space, NFKC."""
    out: list[str] = []
    index = 0
    while index < len(raw):
        end = index + 1
        while end < len(raw) and unicodedata.combining(raw[end]):
            end += 1
        group = raw[index:end]
        if group not in DROPPED:
            out.append(" " if group in SPACES else unicodedata.normalize("NFKC", group))
        index = end
    return "".join(out)


def test_the_tounicode_line_normalizes_to_the_marker_and_the_name(
    pdf_made: tuple[Path, list[tuple[str, str, str]]],
) -> None:
    outdir, _ = pdf_made
    raw = (outdir / "pdf_tounicode.pdf").read_bytes()
    codes = builder().SPECIAL_CODES
    marker = MARKERS["pdf_tounicode"]
    match = re.search(rb"/F2 [0-9.]+ Tf [0-9. ]+Td \((.*?)\) Tj", raw, re.DOTALL)
    assert match is not None
    text = "".join(codes.get(byte, chr(byte)) for byte in match.group(1))

    split = marker.encode("ascii") not in raw
    whole = _normalize(text) == f"Merkzeichen {marker} {index_markers.NORMALIZED_NAME}"
    canary_stays = CANARY.encode() in raw
    assert split, f"pdf_tounicode: marker {fingerprint(marker)} stands unbroken in the raw bytes"
    assert whole, f"pdf_tounicode: normalized line does not give marker {fingerprint(marker)}"
    assert canary_stays
    assert all(ch in text for ch in codes.values())


def test_the_stroke_font_has_every_capital_and_digit_and_no_two_alike() -> None:
    module = builder()
    font = module.STROKE_FONT

    assert set(font) == set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ")
    for char, (advance, lines) in font.items():
        points = [point for line in lines for point in line]
        inside = all(-0.01 <= x <= advance + 2.5 and -0.01 <= y <= 15.01 for x, y in points)
        assert inside, f"glyph {char!r} leaves its box"
        assert (char == " ") == (not lines)
    # Rendered alone, no two glyphs give the same pixels.
    alone = {char: module.block_pixels(char)[2] for char in font if char != " "}
    assert len(set(alone.values())) == len(alone)


def _image_stream(raw: bytes) -> tuple[int, int, bytes]:
    match = re.search(rb"/Subtype /Image /Width (\d+) /Height (\d+)[^>]*/Length (\d+) >>\nstream\n", raw)
    assert match is not None
    width, height, length = (int(value) for value in match.groups())
    return width, height, zlib.decompress(raw[match.end() : match.end() + length])


def _ink_columns(width: int, height: int, pixels: bytes) -> list[tuple[int, int]]:
    """Runs of columns with ink (a pixel darker than mid grey), left to right."""
    inked = [any(pixels[y * width + x] < 128 for y in range(height)) for x in range(width)]
    runs: list[tuple[int, int]] = []
    start = None
    for x, ink in enumerate([*inked, False]):
        if ink and start is None:
            start = x
        elif not ink and start is not None:
            runs.append((start, x))
            start = None
    return runs


def read_stroke_text(width: int, height: int, pixels: bytes, module: ModuleType) -> str:
    """Read the image back by ink columns, not by the layout of the builder.

    Every glyph of this font is one connected run of inked columns (no glyph has
    a vertical gap, the gap between glyphs is wider than the pen), and the space
    is a gap clearly wider than the normal one. Each run is matched against
    every glyph rendered alone, cut the same way, by the smallest sum of
    absolute grey differences; this is a pattern other than block_layout().
    """
    cell = module.STROKE_UNIT_PX
    templates: dict[str, tuple[int, int, bytes]] = {}
    for char in module.STROKE_FONT:
        if char == " ":
            continue
        w, h, px = module.block_pixels(char)
        ((x0, x1),) = _ink_columns(w, h, px)
        templates[char] = (x1 - x0, h, bytes(px[y * w + x] for y in range(h) for x in range(x0, x1)))
    text = []
    runs = _ink_columns(width, height, pixels)
    normal_gap = module.STROKE_GAP * cell
    for index, (x0, x1) in enumerate(runs):
        if index and x0 - runs[index - 1][1] > normal_gap + 3 * cell:
            text.append(" ")
        cut = bytes(pixels[y * width + x] for y in range(height) for x in range(x0, x1))
        best, best_cost = "?", None
        for char, (tw, th, tpx) in templates.items():
            if tw != x1 - x0 or th != height:
                continue
            cost = sum(abs(a - b) for a, b in zip(cut, tpx, strict=True))
            if best_cost is None or cost < best_cost:
                best, best_cost = char, cost
        text.append(best)
    return "".join(text)


def test_the_stroke_letters_read_back_as_word_and_marker(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = pdf_made
    module = builder()
    width, height, pixels = _image_stream((outdir / "pdf_ocr_bitmap.pdf").read_bytes())
    marker = MARKERS["pdf_ocr_bitmap"]

    same = read_stroke_text(width, height, pixels, module) == module.BITMAP_WORD + marker
    assert same, f"pdf_ocr_bitmap: image does not read back as the word and marker {fingerprint(marker)}"
    # The edge is anti-aliased: grey values between ink and paper exist.
    assert len(set(pixels)) > 16
    # Self test: one glyph swapped for another gives another reading.
    swapped = module.BITMAP_WORD + ("O" if marker[0] != "O" else "Q") + marker[1:]
    w2, h2, px2 = module.block_pixels(swapped)
    changed = read_stroke_text(w2, h2, px2, module) != module.BITMAP_WORD + marker
    assert changed


def test_the_no_images_option_writes_every_file_without_a_pillow_picture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in [name for name in sys.modules if name == "PIL" or name.startswith("PIL.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "PIL", None)
    module = builder()

    code = module.main(["--no-images", str(tmp_path / "out")])
    written = {path.name for path in (tmp_path / "out").iterdir()}
    expected = {name for name, _, _ in module.all_cases()} - module.PILLOW_CASES

    assert code == 0
    assert written == expected
    assert "pdf_ocr_bitmap.pdf" in written
    assert not written & module.PILLOW_CASES
    assert "PIL" not in [name for name in sys.modules if sys.modules[name] is not None]
    # Without the option and without Pillow: a clear stop, no file at all.
    code = module.main([str(tmp_path / "strict")])
    assert code == 1
    assert not (tmp_path / "strict").exists()
    assert "--no-images" in capsys.readouterr().err


def test_the_pillow_cases_are_exactly_the_cases_that_need_pillow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in [name for name in sys.modules if name == "PIL" or name.startswith("PIL.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "PIL", None)
    module = builder()

    needs = set()
    for name, build, _ in module.all_cases():
        try:
            build()
        except module.PillowMissing:
            needs.add(name)

    assert needs == set(module.PILLOW_CASES)


def test_the_bitmap_case_is_built_without_pillow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [name for name in sys.modules if name == "PIL" or name.startswith("PIL.")]:
        monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "PIL", None)
    module = builder()

    made = module.write_pdf_cases(tmp_path)
    classes = {case for _, case, _ in made}

    assert "pdf_ocr_bitmap" in classes
    assert not classes & {"pdf_ocr_image", "pdf_ocr_inline", "pdf_ocr_large"}
    assert classes == pdf_classes() - {"pdf_ocr_image", "pdf_ocr_inline", "pdf_ocr_large"}
    with pytest.raises(module.PillowMissing):
        module.make_pdf_ocr_image()


def test_the_large_page_lies_above_the_render_cap_at_300_dpi(
    pdf_made: tuple[Path, list[tuple[str, str, str]]],
) -> None:
    outdir, _ = pdf_made
    match = re.search(rb"/MediaBox \[0 0 (\d+) (\d+)\]", (outdir / "pdf_ocr_large.pdf").read_bytes())
    assert match is not None
    width, height = (int(value) for value in match.groups())

    assert (width * 300 / 72) * (height * 300 / 72) > MAX_RENDER_PIXELS


def test_rotation_crop_layer_and_metadata_cases_carry_their_structure(
    pdf_made: tuple[Path, list[tuple[str, str, str]]],
) -> None:
    outdir, _ = pdf_made

    def raw(name: str) -> bytes:
        return (outdir / f"{name}.pdf").read_bytes()

    for degrees in (90, 180, 270):
        assert f"/Rotate {degrees}".encode() in raw(f"pdf_rotate_{degrees}")
    assert b"/CropBox [" in raw("pdf_cropbox")
    assert b"3 Tr" in raw("pdf_invisible_tr3")
    assert b"7 Tr" in raw("pdf_invisible_tr7")
    assert b"/ca 0" in raw("pdf_transparent")
    assert b"0.5 Tf" in raw("pdf_tiny")
    layer = raw("pdf_hidden_layer")
    assert b"/OCProperties" in layer
    assert b"/OFF [" in layer
    assert b"/OC /OC1 BDC" in layer
    ocmd = raw("pdf_hidden_ocmd")
    assert b"/Type /OCMD" in ocmd
    assert b"/Order []" in ocmd
    assert b"/ActualText" in raw("pdf_actualtext")
    assert b"/Subtype /FreeText" in raw("pdf_freetext")
    assert b"/AcroForm" in raw("pdf_form_field")
    assert b"/EmbeddedFiles" in raw("pdf_attachment")
    assert b"/Info 6 0 R" in raw("pdf_info")
    assert b"/Author" not in raw("pdf_info_neutral")
    assert b"/Metadata" in raw("pdf_xmp")
    assert b"dc:creator" not in raw("pdf_xmp_neutral")
    assert b"/Outlines" in raw("pdf_outlines")
    assert b"BI " in raw("pdf_ocr_inline")


def test_the_painting_order_of_the_white_and_covered_cases(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = pdf_made

    def order(name: str) -> tuple[int, int]:
        raw = (outdir / f"{name}.pdf").read_bytes()
        return raw.index(b" re f"), raw.index(b"Tj ET", raw.index(b"72 600 Td"))

    fill, text = order("pdf_covered")
    assert fill > text
    fill, text = order("pdf_covered_before")
    assert fill < text
    fill, text = order("pdf_white_on_dark")
    assert fill < text
    assert b"1 1 1 rg" in (outdir / "pdf_white.pdf").read_bytes()
    assert b" re f" not in (outdir / "pdf_white.pdf").read_bytes()


def test_the_older_revision_lives_only_in_the_first_body(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = pdf_made
    raw = (outdir / "pdf_older_revision.pdf").read_bytes()
    marker = MARKERS["pdf_older_revision"].encode("ascii")
    first_end = raw.index(b"%%EOF")

    assert raw.count(b"%%EOF") == 2
    assert b"/Prev " in raw[first_end:]
    old_only = marker in raw[:first_end] and marker not in raw[first_end:]
    assert old_only


# -- the DOCX and ODT files ------------------------------------------------------------------

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def office_classes() -> set[str]:
    return {name for name in MARKERS if name.startswith(("docx_", "odt_"))}


@pytest.fixture(scope="module")
def office_made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[tuple[str, str, str]]]:
    outdir = tmp_path_factory.mktemp("office")
    return outdir, builder().write_office_cases(outdir)


def _members(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: archive.read(info) for info in archive.infolist()}


def test_every_office_class_has_a_file(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = office_made
    names = {name for name, _, _ in made}

    assert {case for _, case, _ in made} == office_classes()
    assert all(re.fullmatch(r"(docx|odt)_[a-z0-9_]+\.(docx|odt)", name) for name in names)
    assert all(name.startswith(name.rsplit(".", 1)[1] + "_") for name in names)
    assert len(list(outdir.iterdir())) == len(names)
    assert set(builder().OFFICE_PARTS) == office_classes()


def test_every_package_starts_like_its_format(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = office_made
    for name in sorted({name for name, _, _ in made}):
        with zipfile.ZipFile(outdir / name) as archive:
            first = archive.infolist()[0]
            if name.endswith(".odt"):
                assert first.filename == "mimetype", name
                assert first.compress_type == zipfile.ZIP_STORED, name
                assert archive.read(first) == b"application/vnd.oasis.opendocument.text", name
            else:
                assert first.filename == "[Content_Types].xml", name


def test_every_office_marker_stands_in_its_named_part(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = office_made
    parts = builder().OFFICE_PARTS
    for name, case, marker in made:
        members = _members(outdir / name)
        part = parts[case]
        assert part in members, f"{case}: part {part} missing"
        if case in index_markers.PIXEL_ONLY:
            hidden = all(marker.encode() not in data and CANARY.encode() not in data for data in members.values())
            assert hidden, f"{case}: marker {fingerprint(marker)} readable without OCR"
            assert members[part].startswith(PNG_SIGNATURE), case
            continue
        found = marker.encode() in members[part]
        assert found, f"{case}: marker {fingerprint(marker)} not in {part}"


def test_every_xml_part_is_well_formed(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = office_made
    for name in sorted({name for name, _, _ in made}):
        for part, data in _members(outdir / name).items():
            if part.endswith((".xml", ".rels")):
                try:
                    ElementTree.fromstring(data)  # noqa: S314 - our own fixed XML
                except ElementTree.ParseError as error:
                    pytest.fail(f"{name} {part}: {error.code} at {error.position}")


def test_the_pre_check_accepts_every_package(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = office_made
    for name in sorted({name for name, _, _ in made}):
        report = check_zip(outdir / name)
        assert report.entries <= ZIP_MAX_ENTRIES, name


def test_every_docx_part_has_a_content_type_and_every_relation_a_target(
    office_made: tuple[Path, list[tuple[str, str, str]]],
) -> None:
    outdir, made = office_made
    for name in sorted({name for name, _, _ in made if name.endswith(".docx")}):
        members = _members(outdir / name)
        types = ElementTree.fromstring(members["[Content_Types].xml"])  # noqa: S314 - our own fixed XML
        defaults = {node.get("Extension") for node in types if node.tag.endswith("Default")}
        overrides = {node.get("PartName") for node in types if node.tag.endswith("Override")}
        for part in members:
            if part == "[Content_Types].xml":
                continue
            typed = f"/{part}" in overrides or part.rsplit(".", 1)[-1] in defaults
            assert typed, f"{name}: {part} has no content type"
        for rels in [part for part in members if part.endswith(".rels")]:
            # word/_rels/document.xml.rels belongs to word/document.xml: targets resolve from word/.
            base = posixpath.dirname(posixpath.dirname(rels))
            for relation in ElementTree.fromstring(members[rels]):  # noqa: S314 - our own fixed XML
                resolved = posixpath.normpath(posixpath.join(base, relation.get("Target", "")))
                assert resolved in members, f"{name}: {rels} points to a missing {resolved}"


def test_every_odt_part_is_in_the_manifest(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, made = office_made
    key = "{urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}full-path"
    for name in sorted({name for name, _, _ in made if name.endswith(".odt")}):
        members = _members(outdir / name)
        manifest = ElementTree.fromstring(members["META-INF/manifest.xml"])  # noqa: S314 - our own fixed XML
        listed = {node.get(key) for node in manifest}
        missing = sorted(set(members) - listed - {"mimetype", "META-INF/manifest.xml"})
        assert missing == [], name


def test_choice_and_fallback_carry_different_markers_each_in_its_branch(
    office_made: tuple[Path, list[tuple[str, str, str]]],
) -> None:
    outdir, _ = office_made
    document = ElementTree.fromstring(  # noqa: S314 - our own fixed XML
        _members(outdir / "docx_textbox.docx")["word/document.xml"]
    )

    def branch_text(tag: str) -> str:
        return "".join("".join(node.itertext()) for node in document.iter(f"{MC}{tag}"))

    choice, fallback = MARKERS["docx_textbox_choice"], MARKERS["docx_textbox_fallback"]
    different = choice != fallback
    placed = choice in branch_text("Choice") and fallback in branch_text("Fallback")
    crossed = choice in branch_text("Fallback") or fallback in branch_text("Choice")
    assert different
    assert placed, f"textbox: {fingerprint(choice)} / {fingerprint(fallback)} not in their branch"
    assert not crossed


def test_the_counterparts_show_their_marker(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = office_made
    title = _members(outdir / "docx_header_title_page.docx")
    shaded = _members(outdir / "docx_white_shaded.docx")["word/document.xml"]
    first = _members(outdir / "docx_header_first.docx")["word/document.xml"]

    assert b"<w:titlePg/>" in title["word/document.xml"]
    assert b'w:type="first"' in title["word/document.xml"]
    assert b"<w:titlePg" not in first
    assert b'w:fill="1F1F1F"' in shaded
    assert b'w:color w:val="FFFFFF"' in shaded
    neutral = _members(outdir / "docx_props_neutral.docx")
    assert b"Company" not in neutral["docProps/app.xml"]
    assert b"dc:creator" not in neutral.get("docProps/core.xml", b"")
    odt_neutral = _members(outdir / "odt_meta_neutral.odt")["meta.xml"]
    assert b"meta:generator" in odt_neutral
    assert b"creator" not in odt_neutral


def test_the_style_cases_name_each_inheritance_level(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = office_made

    def part(name: str, member: str) -> bytes:
        return _members(outdir / f"{name}.docx").get(member, b"")

    assert b"<w:vanish/>" in part("docx_vanish_run", "word/document.xml")
    assert b"<w:vanish/>" not in part("docx_vanish_char_style", "word/document.xml")
    assert b'w:rStyle w:val="Versteckt"' in part("docx_vanish_char_style", "word/document.xml")
    assert b"<w:vanish/>" in part("docx_vanish_char_style", "word/styles.xml")
    assert b'w:basedOn w:val="Intern"' in part("docx_vanish_based_on", "word/styles.xml")
    assert b'w:pStyle w:val="Notiz"' in part("docx_vanish_based_on", "word/document.xml")
    assert b"<w:docDefaults>" in part("docx_vanish_defaults", "word/styles.xml")
    assert b"<w:vanish/>" not in part("docx_vanish_defaults", "word/document.xml")


def test_the_synthetic_characters_sit_inside_the_name(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = office_made
    content = _members(outdir / "odt_synthetic.odt")["content.xml"]
    first, rest = index_markers.SYNTHETIC_TEXT.split("   ")
    middle, last = rest.split("\t")

    assert f'{first}<text:s text:c="3"/>{middle}<text:tab/>{last}'.encode() in content


def test_the_ole_part_has_the_cfb_signature(office_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = office_made
    members = _members(outdir / "docx_ole.docx")

    assert members["word/embeddings/oleObject1.bin"].startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    assert b"oleObject1.bin" in members["word/_rels/document.xml.rels"]


def test_the_script_writes_every_case_and_refuses_a_wrong_call(tmp_path: Path) -> None:
    result = subprocess.run(  # noqa: S603 - a fixed script of this repository
        [sys.executable, "-I", str(BUILDER), str(tmp_path)],
        capture_output=True,
        check=False,
    )
    written = sorted(path.name for path in tmp_path.iterdir())
    expected = sorted({name for name, _, _ in builder().all_cases()})
    clean = CANARY.encode() not in result.stdout + result.stderr

    assert result.returncode == 0
    assert written == expected
    assert len(written) >= 34
    assert clean
    assert builder().main([]) == 2


def test_the_mixed_files_of_hints_sh_carry_every_marker_of_their_classes(tmp_path: Path) -> None:
    module = builder()

    code = module.main(["--no-images", "--mixed", str(tmp_path)])
    pdf = (tmp_path / "pdf_hints_mixed.pdf").read_bytes()
    with zipfile.ZipFile(tmp_path / "docx_hints_mixed.docx") as package:
        document = package.read("word/document.xml").decode("utf-8")
        comments = package.read("word/comments.xml").decode("utf-8")

    assert code == 0
    for case in ("pdf_offpage_negative", "pdf_invisible_tr3", "pdf_hidden_layer", "pdf_info"):
        present = MARKERS[case].encode() in pdf
        assert present, f"pdf_hints_mixed lacks marker {fingerprint(MARKERS[case])}"
    # The render mode 3 stays inside q/Q, so the layer line after it is painted normally.
    assert re.search(rb"q\nBT [^\n]*3 Tr [^\n]*ET\nQ\n/OC /OC1 BDC", pdf) is not None
    assert b"/OFF [6 0 R]" in pdf
    assert b"/Info 7 0 R" in pdf
    vanish = re.search(r"<w:r><w:rPr><w:vanish/></w:rPr><w:t[^>]*>([^<]*)</w:t>", document)
    hidden_run = vanish is not None and MARKERS["docx_vanish_run"] in vanish.group(1)
    in_comment = MARKERS["docx_comment"] in comments
    only_comment = MARKERS["docx_comment"] not in document
    assert hidden_run, f"docx_hints_mixed: no w:vanish run with {fingerprint(MARKERS['docx_vanish_run'])}"
    assert in_comment
    assert only_comment
