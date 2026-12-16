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
import re
import sys
import unicodedata
import zlib
from pathlib import Path
from types import ModuleType

import pytest

from pii_redaction_backend.intake.limits import MAX_RENDER_PIXELS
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


def test_the_block_font_has_every_capital_and_digit_and_no_two_alike() -> None:
    font = builder().BLOCK_FONT

    assert set(font) == set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
    assert all(len(rows) == 7 and all(re.fullmatch(r"[#.]{5}", row) for row in rows) for rows in font.values())
    assert len(set(font.values())) == len(font)


def _image_stream(raw: bytes) -> tuple[int, int, bytes]:
    match = re.search(rb"/Subtype /Image /Width (\d+) /Height (\d+)[^>]*/Length (\d+) >>\nstream\n", raw)
    assert match is not None
    width, height, length = (int(value) for value in match.groups())
    return width, height, zlib.decompress(raw[match.end() : match.end() + length])


def read_block_text(width: int, height: int, pixels: bytes, module: ModuleType) -> str:
    """Sample the centre of every raster cell and map each 5x7 raster back to its character."""
    cell, margin, advance = module.BITMAP_CELL, module.BITMAP_MARGIN, module.BITMAP_ADVANCE
    assert len(pixels) == width * height
    assert height == (7 + 2 * margin) * cell
    reverse = {rows: char for char, rows in module.BLOCK_FONT.items()}
    count = (width // cell - 2 * margin + 1) // advance
    text = []
    for index in range(count):
        rows = []
        for row in range(7):
            y = (margin + row) * cell + cell // 2
            bits = ""
            for col in range(5):
                x = (margin + index * advance + col) * cell + cell // 2
                bits += "#" if pixels[y * width + x] < 128 else "."
            rows.append(bits)
        text.append(reverse.get(tuple(rows), "?"))
    return "".join(text)


def test_the_block_letters_read_back_as_the_marker(pdf_made: tuple[Path, list[tuple[str, str, str]]]) -> None:
    outdir, _ = pdf_made
    module = builder()
    width, height, pixels = _image_stream((outdir / "pdf_ocr_bitmap.pdf").read_bytes())
    marker = MARKERS["pdf_ocr_bitmap"]

    same = read_block_text(width, height, pixels, module) == marker
    assert same, f"pdf_ocr_bitmap: raster does not read back as marker {fingerprint(marker)}"
    # Self test: one flipped cell centre turns a character into another raster.
    broken = bytearray(pixels)
    centre = (module.BITMAP_MARGIN * module.BITMAP_CELL + module.BITMAP_CELL // 2) * (width + 1)
    broken[centre] = 255 - broken[centre]
    changed = read_block_text(width, height, bytes(broken), module) != marker
    assert changed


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
