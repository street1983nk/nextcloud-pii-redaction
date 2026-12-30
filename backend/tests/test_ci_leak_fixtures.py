"""The builder of the leak checker's small PDF files, checked by readers of another hand.

ci/make_leak_fixtures.py writes the PDF cases the leak zoo does not have (plan 05-03). A
fixture proves something only if its leak really is in the file and its counterpart lacks
it, so both are measured here for every file, and never with the code that wrote it:

    the bytes           where a marker stands and in which spelling, read from the file as
                        it lies on the disk
    qpdf (pikepdf)      objects, page tree, decryption and the operators of every stream.
                        It is a strict reader, no part of the leak checker, and it did not
                        build the files (the import rule below)
    pypdf, pdfminer     the two text engines that a runner has, against EXPECTED in both
                        directions
    ci/zoo/glyphs.py    the reader of the zoo for drawn glyph numbers, against EXPECTED
    Tesseract           the pictures and the painted areas. Where no engine reads and none
                        is demanded, the case says so as a warning (tests/zoo_engine.py);
                        the shapes are compared without it in every case

PDFium and a rendered page stand in plan 05-32, because PDFium comes with 05-02; what was
measured by hand with it before is in 05-03-SUMMARY.md.

The markers contain the canary, so an assert that printed one would put it into a public
job log (T-05-07). Every assert carries a truth value or names, and a marker is named
through fingerprint() only; leaky_asserts() holds that as a gate over this file.
"""

import ast
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import warnings
import zipfile
from collections.abc import Iterator, Mapping
from difflib import SequenceMatcher
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pikepdf
import pytest
from PIL import Image

from pii_redaction_backend.intake.pdfcheck import check_pdf
from tests import leak_markers, zoo_engine
from tests.conftest import REPO_ROOT, ci_module
from tests.index_markers import MARKERS as INDEX_MARKERS
from tests.leak_markers import (
    CANARY,
    COUNTERPARTS,
    EXPECTED,
    HEAD_WORD,
    MARKERS,
    REASONS,
    STRUCTURE,
    cases_without_reason,
    fingerprint,
)

BUILDER = REPO_ROOT / "ci" / "make_leak_fixtures.py"
ZOO_TABLE = REPO_ROOT / "ci" / "zoo" / "classes.json"
THIS_FILE = Path(__file__)
# What checks or redacts may not build a fixture (T-05-06); fitz is the old name of PyMuPDF.
FORBIDDEN_MODULES = ("pymupdf", "fitz", "pikepdf", "lxml", "pypdf", "pdfminer", "pypdfium2")
#: Below this a wrong reading of a marker is still the marker; the canary alone reaches 0.8.
READ_RATIO: Final = 0.85


class Files:
    """Every file of one run of the builder, with the rows the builder says about it."""

    def __init__(self, outdir: Path, rows: list[Any]) -> None:
        self.outdir = outdir
        self.rows = rows
        self.data = {path.stem: path.read_bytes() for path in sorted(outdir.glob("*.pdf"))}

    def markers(self, name: str) -> dict[str, str]:
        """slot -> marker of one file, as the builder says it."""
        return {row.slot: row.marker for row in self.rows if row.name == name and row.slot}

    def __getitem__(self, name: str) -> bytes:
        return self.data[name]


def builder() -> ModuleType:
    return ci_module("make_leak_fixtures")


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> Files:
    outdir = tmp_path_factory.mktemp("leak")
    return Files(outdir, builder().write_pdf_cases(outdir))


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
            called = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if called in ("import_module", "__import__"):
                names = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
        found.extend(root for name in names if (root := name.split(".")[0]) in FORBIDDEN_MODULES)
    return found


def literal_table(source: str, name: str) -> dict[str, str]:
    """The module level dict literal assigned to name, read with ast, never imported."""
    for node in ast.parse(source).body:
        target = node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(target, ast.Name) and target.id == name and isinstance(node, ast.AnnAssign) and node.value:
            table = ast.literal_eval(node.value)
            assert isinstance(table, dict)
            return table
    raise AssertionError(f"no literal table {name}")


def differing(left: Mapping[str, str], right: Mapping[str, str]) -> list[str]:
    """The slots whose markers differ between two tables, or that only one table has."""
    return sorted(key for key in left.keys() | right.keys() if left.get(key) != right.get(key))


def _mentions_marker(node: ast.AST) -> bool:
    """Whether an expression uses a marker other than through fingerprint()."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "fingerprint":
        return False
    if isinstance(node, ast.Name) and node.id in ("marker", "markers", "MARKERS", "CANARY", "shown", "blob"):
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


@pytest.mark.parametrize(
    "line",
    [
        "import pymupdf",
        "import fitz as f",
        "from pikepdf import Pdf",
        "import lxml.etree",
        "from pypdf.generic import NameObject",
        "import importlib\nimportlib.import_module('pdfminer.high_level')",
        "__import__('pypdfium2')",
    ],
)
def test_the_import_rule_fires_in_a_forged_copy_of_the_builder(line: str) -> None:
    source = BUILDER.read_text(encoding="utf-8")

    assert forbidden_imports(source) == []
    assert len(forbidden_imports(f"{source}\n{line}\n")) == 1


def test_the_import_rule_passes_a_name_that_is_only_printed() -> None:
    assert forbidden_imports("import zlib\nprint('fitz')\n") == []


def test_the_marker_tables_of_builder_and_tests_are_equal() -> None:
    source = BUILDER.read_text(encoding="utf-8")
    built = literal_table(source, "MARKERS")
    forged = literal_table(source.replace('"visible_first": "', '"visible_first": "X', 1), "MARKERS")

    # Results first, then the assert: pytest would print the arguments of a call on the assert line.
    real = differing(built, MARKERS)
    changed = differing(forged, MARKERS)
    missing = differing({slot: value for slot, value in built.items() if slot != "filters_lzw"}, MARKERS)

    assert real == []
    # Self test: a changed value and a missing slot are both reported, by slot name only.
    assert changed == ["visible_first"]
    assert missing == ["filters_lzw"]


def test_the_assert_gate_fires_on_a_plain_marker_and_passes_this_file() -> None:
    forged = (
        "def t(marker):\n    assert marker in data\n    assert ok, f'{marker}'\n    assert ok, fingerprint(marker)\n"
    )

    assert leaky_asserts(forged) == [2, 3]
    assert leaky_asserts(THIS_FILE.read_text(encoding="utf-8")) == []


# -- the tables ------------------------------------------------------------------------------


def test_every_marker_is_the_canary_plus_a_suffix_no_other_table_has() -> None:
    suffixes = [value.removeprefix(CANARY) for value in MARKERS.values()]
    shaped = all(value.startswith(CANARY) for value in MARKERS.values())
    zoo = json.loads(ZOO_TABLE.read_text(encoding="utf-8"))
    foreign = {value for entry in zoo["entries"] for value in entry["markers"].values()} | set(INDEX_MARKERS.values())
    shared = [slot for slot, value in MARKERS.items() if value in foreign]
    starts = [
        (first, second)
        for first, one in MARKERS.items()
        for second, other in MARKERS.items()
        if first != second and other.startswith(one)
    ]

    assert shaped
    assert len(foreign) > 100
    assert all(re.fullmatch(r"L[A-Z]{4,}", suffix) for suffix in suffixes)
    assert len(set(suffixes)) == len(suffixes)
    assert shared == []
    # A marker that starts another one could not be told apart by a search.
    assert starts == []


def test_the_fingerprint_is_the_short_sha256() -> None:
    assert fingerprint("Beispielwert") == hashlib.sha256(b"Beispielwert").hexdigest()[:16]


def test_every_case_says_why_the_zoo_does_not_have_it(made: Files) -> None:
    cases = {row.case for row in made.rows}
    short = {**REASONS, "visible": "no reason"}
    gone = {case: reason for case, reason in REASONS.items() if case != "filters"}

    assert cases_without_reason(cases, REASONS) == []
    # Self test: a case without a reason, one with an empty phrase and a reason without a case.
    assert cases_without_reason(cases, gone) == ["filters"]
    assert cases_without_reason(cases, short) == ["visible"]
    assert cases_without_reason(cases - {"filters"}, REASONS) == ["filters"]


def test_the_tables_name_exactly_the_files_of_the_builder(made: Files) -> None:
    slots = set(MARKERS)

    assert set(EXPECTED) == set(made.data)
    assert {row.name for row in made.rows} == set(made.data)
    assert set(STRUCTURE) <= set(made.data)
    assert set(COUNTERPARTS) | set(COUNTERPARTS.values()) == set(made.data)
    assert {row.slot for row in made.rows if row.slot} == slots
    assert all(set(layers) <= set(leak_markers.LAYERS) for layers in EXPECTED.values())


def test_every_leak_has_a_counterpart_and_every_chain_ends_in_a_clean_file(made: Files) -> None:
    leaks = {name for name in made.data if made.markers(name) or name in STRUCTURE}

    assert set(COUNTERPARTS) == leaks
    for name in leaks:
        seen = [name]
        while seen[-1] in COUNTERPARTS and len(seen) < 5:
            seen.append(COUNTERPARTS[seen[-1]])
        assert seen[-1] not in leaks, name


# -- every file --------------------------------------------------------------------------------


def test_the_names_are_plain_and_carry_no_marker(made: Files) -> None:
    assert all(re.fullmatch(r"[a-z0-9_]+", name) for name in made.data)


def test_two_runs_write_the_same_bytes(made: Files, tmp_path: Path) -> None:
    again = Files(tmp_path, builder().write_pdf_cases(tmp_path))

    assert [name for name in made.data if again.data.get(name) != made.data[name]] == []
    assert again.rows == made.rows


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_the_file_is_sound_and_within_the_limits_of_the_intake(made: Files, name: str) -> None:
    path = made.outdir / f"{name}.pdf"
    raw = path.read_bytes()
    pages = max((page or 1) for layer in EXPECTED[name].values() for page in layer)

    # check_pdf raises Rejected with its reason (T-05-08).
    assert check_pdf(path).pages == pages
    with pikepdf.open(path) as pdf:
        assert pdf.check_pdf_syntax() == []
    assert raw.startswith(b"%PDF-1.")
    assert raw.endswith(b"%%EOF\n")


# -- readers of another hand -------------------------------------------------------------------


def squash(text: str) -> str:
    """Text without white space, and without the hyphen that a line break put into a word."""
    return re.sub(r"\s", "", re.sub(r"-\s*\n\s*", "", text))


def pypdf_pages(data: bytes) -> dict[int | None, str]:
    """What pypdf reads per page, and under None what it finds outside of a page text."""
    import pypdf

    reader = pypdf.PdfReader(io.BytesIO(data))
    pages: dict[int | None, str] = {
        number: squash(page.extract_text()) for number, page in enumerate(reader.pages, start=1)
    }
    beside = [str(value) for value in (reader.metadata or {}).values()]
    beside += [label for label in reader.page_labels if "/PageLabels" in reader.root_object]
    for page in reader.pages:
        for annotation in page.annotations or []:
            entry = annotation.get_object()
            beside += [str(entry.get(key, "")) for key in ("/T", "/Contents", "/RC", "/Subj")]
    pages[None] = " ".join(beside)
    return pages


def pdfminer_pages(data: bytes) -> dict[int | None, str]:
    from pdfminer.high_level import extract_text

    pages: dict[int | None, str] = {}
    for number in range(1, len(pypdf_pages(data))):
        pages[number] = squash(extract_text(io.BytesIO(data), page_numbers=[number - 1]))
    return pages


ENGINES: Final = {"text_pypdf": pypdf_pages, "text_pdfminer": pdfminer_pages}


@pytest.mark.parametrize("layer", sorted(ENGINES))
@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_the_two_text_engines_find_what_the_table_promises_and_nothing_else(made: Files, name: str, layer: str) -> None:
    pages = ENGINES[layer](made[name])
    promised = EXPECTED[name].get(layer, {})
    values = {HEAD_WORD, *MARKERS.values()}
    wrong = [
        (page, fingerprint(value))
        for page, shown in pages.items()
        for value in values
        if (value in shown) != (value in promised.get(page, ()))
    ]

    assert set(promised) <= set(pages)
    assert wrong == [], f"{name}: {layer}"


def spellings(value: str) -> dict[str, bytes]:
    """The ways a value can stand readable in bytes."""
    plain = value.encode("ascii")
    return {
        "plain": plain,
        "utf16be": value.encode("utf-16-be"),
        "utf16le": value.encode("utf-16-le"),
        "hex": plain.hex().upper().encode(),
        "hex_lower": plain.hex().encode(),
        "hex_utf16": value.encode("utf-16-be").hex().upper().encode(),
        "octal": b"".join(b"\\%03o" % byte for byte in plain),
    }


def spelled(blob: bytes, value: str) -> list[str]:
    """In which spelling a value stands in some bytes; empty is nowhere."""
    return [name for name, form in spellings(value).items() if form in blob]


def strings_of(value: Any, depth: int = 0) -> Iterator[bytes]:
    """Every string and every name below an object, without following a reference."""
    if isinstance(value, pikepdf.String):
        yield bytes(value)
    elif isinstance(value, pikepdf.Array):
        for item in value:
            if not getattr(item, "is_indirect", False) and depth < 8:
                yield from strings_of(item, depth + 1)
    elif isinstance(value, pikepdf.Dictionary | pikepdf.Stream):
        for key, item in value.items():
            yield str(key).encode()
            if not getattr(item, "is_indirect", False) and depth < 8:
                yield from strings_of(item, depth + 1)


UNPACKED: Final = frozenset(
    {"/FlateDecode", "/ASCII85Decode", "/ASCIIHexDecode", "/RunLengthDecode", "/LZWDecode", "/Fl", "/AHx"}
)
PICTURE_FILTERS: Final = frozenset({"/DCTDecode", "/JPXDecode", "/CCITTFaxDecode", "/JBIG2Decode"})


def filters_of(item: Any) -> list[str]:
    chosen = item.get("/Filter")
    if chosen is None:
        return []
    return [str(one) for one in chosen] if isinstance(chosen, pikepdf.Array) else [str(chosen)]


def unpacked(item: Any) -> bytes:
    """A stream behind its filters; RunLength is one that qpdf undoes only when asked."""
    return item.read_bytes(pikepdf.StreamDecodeLevel.specialized)


def opened_pieces(data: bytes) -> list[bytes]:
    """The raw bytes, every stream as it lies there and unpacked, every string of every object."""
    pieces = [data]
    with pikepdf.open(io.BytesIO(data)) as pdf:
        for item in pdf.objects:
            pieces.extend(strings_of(item))
            if isinstance(item, pikepdf.Stream):
                pieces.append(item.read_raw_bytes())
                if set(filters_of(item)) <= UNPACKED:
                    pieces.append(unpacked(item))
    return pieces


def archived(pieces: list[bytes]) -> list[bytes]:
    """The members of every archive among some pieces."""
    members: list[bytes] = []
    for piece in pieces:
        if piece.startswith(b"PK\x03\x04"):
            with zipfile.ZipFile(io.BytesIO(piece)) as package:
                members.extend(package.read(name) for name in package.namelist())
    return members


def raw_finds(data: bytes, value: str) -> bool:
    """Whether a value is in the file without a page: bytes, streams, strings, archives, drawn text."""
    pieces = opened_pieces(data)
    if any(spelled(piece, value) for piece in pieces + archived(pieces)):
        return True
    proof = ci_module("zoo/proof")
    # The pieces of a TJ array and a broken line stand torn in the bytes and joined in the drawn text.
    joined = squash("\n".join(run for drawn in proof.drawn_text(data) for run in drawn.runs))
    return value in joined or value in joined.replace("-", "")


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_the_raw_view_finds_what_the_table_promises_and_nothing_else(made: Files, name: str) -> None:
    promised = {value for values in EXPECTED[name].get("raw", {}).values() for value in values}
    wrong = [slot for slot, value in MARKERS.items() if raw_finds(made[name], value) != (value in promised)]

    assert wrong == [], name


# -- what a page draws and what no page draws --------------------------------------------------

TEXT_OPS: Final = frozenset({"Tj", "TJ", "'", '"'})
PATH_OPS: Final = frozenset({"f", "F", "f*", "S", "s", "B", "B*", "b", "b*", "sh"})
PAINTING: Final = TEXT_OPS | PATH_OPS | {"Do", "INLINE IMAGE"}


def operations(stream: Any) -> list[tuple[list[Any], str]]:
    """Operands and operator of a content stream or of all the streams of a page."""
    return [(list(getattr(step, "operands", ())), str(step.operator)) for step in pikepdf.parse_content_stream(stream)]


class Drawing:
    """What the pages of a file draw, by following every call from the page tree down."""

    def __init__(self, pdf: Any) -> None:
        self.pdf = pdf
        self.reached: set[tuple[int, int]] = set()
        self.hidden = 0
        layers = pdf.Root.get("/OCProperties")
        self.off = {item.objgen for item in layers.D.get("/OFF", [])} if layers is not None else set()
        for page in pdf.pages:
            contents = page.obj.get("/Contents", [])
            for one in contents if isinstance(contents, pikepdf.Array) else [contents]:
                self.reached.add(one.objgen)
            self.follow(page, page.obj.get("/Resources", pikepdf.Dictionary()), 0)

    def follow(self, stream: Any, resources: Any, depth: int) -> None:
        marks: list[bool] = []
        for operands, operator in operations(stream):
            if operator in ("BDC", "BMC"):
                marks.append(self.is_off(operands, resources))
            elif operator == "EMC":
                marks.pop()
            elif any(marks):
                self.hidden += operator in PAINTING
            elif depth < 8:
                self.call(operator, operands, resources, depth)

    def is_off(self, operands: list[Any], resources: Any) -> bool:
        if len(operands) < 2 or str(operands[0]) != "/OC":
            return False
        return resources.Properties[str(operands[1])].objgen in self.off

    def call(self, operator: str, operands: list[Any], resources: Any, depth: int) -> None:
        kind = {"Do": "/XObject", "scn": "/Pattern", "SCN": "/Pattern", "Tf": "/Font"}.get(operator)
        if kind is None or not operands:
            return
        name = str(operands[0] if operator == "Tf" else operands[-1])
        target = resources.get(kind, {}).get(name)
        if target is None:
            return
        if kind == "/Font":
            for glyph in dict(target.get("/CharProcs", {})).values():
                self.reached.add(glyph.objgen)
            return
        self.reached.add(target.objgen)
        if target.get("/Subtype") != pikepdf.Name.Image:
            self.follow(target, target.get("/Resources", resources), depth + 1)


def painting_operators(item: Any) -> list[str]:
    """The painting operators of a stream; a stream that is no content has none."""
    kind = str(item.get("/Type", ""))
    if item.get("/Subtype") == pikepdf.Name.Image or kind in ("/EmbeddedFile", "/Metadata") or "/Length1" in item:
        return []
    try:
        found = operations(item)
    except pikepdf.PdfError:
        return []
    return [operator for _, operator in found if operator in PAINTING]


def undrawn(data: bytes) -> list[str]:
    """What the file paints and no page draws: 'image', the operators of a stream, 'layer'."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        drawing = Drawing(pdf)
        helpers = {
            item[key].objgen
            for item in pdf.objects
            if isinstance(item, pikepdf.Dictionary)
            for key in ("/CIDToGIDMap", "/ToUnicode")
            if isinstance(item.get(key), pikepdf.Stream)
        }
        left: list[str] = ["layer"] if drawing.hidden else []
        for item in pdf.objects:
            if not isinstance(item, pikepdf.Stream) or item.objgen in drawing.reached | helpers:
                continue
            if item.get("/Subtype") == pikepdf.Name.Image:
                left.append("image")
            elif painted := painting_operators(item):
                left.append(" ".join(sorted(set(painted))))
        return left


def attachment_ways(data: bytes) -> set[str]:
    """In which ways a file hangs on this one: the five of attachment_kinds."""
    ways: set[str] = set()
    with pikepdf.open(io.BytesIO(data)) as pdf:
        root = pdf.Root
        named = set()
        if "/Collection" in root:
            ways.add("portfolio")
        if "/Names" in root and "/EmbeddedFiles" in root.Names:
            ways.add("names")
            named |= {item.objgen for item in root.Names.EmbeddedFiles.Names if isinstance(item, pikepdf.Dictionary)}
        if "/AF" in root:
            ways.add("af")
            named |= {item.objgen for item in root.AF}
        for page in pdf.pages:
            for annotation in page.obj.get("/Annots", []):
                if annotation.get("/Subtype") == pikepdf.Name.FileAttachment:
                    ways.add("annotation")
                    named.add(annotation.FS.objgen)
        for item in pdf.objects:
            if isinstance(item, pikepdf.Dictionary) and "/EF" in item and item.objgen not in named:
                ways.add("filespec")
    return ways


def structure_words(data: bytes) -> set[str]:
    """The structure words of 05-05 a file raises, found here without any module of the checker."""
    words: set[str] = set()
    if attachment_ways(data):
        words.add("attachment_present")
    if undrawn(data):
        words.add("orphan_content")
    # A trailer that names a predecessor; no file of this builder is linearised or hybrid.
    if re.search(rb"trailer\s*<<[^>]*/Prev \d+", data):
        words.add("old_revision")
    with pikepdf.open(io.BytesIO(data)) as pdf:
        if pdf.is_encrypted:
            words.add("encrypted")
        if any(len(page.obj.get("/Annots", [])) for page in pdf.pages):
            words.add("annotation_present")
        streams = [item for item in pdf.objects if isinstance(item, pikepdf.Stream)]
        if any(set(filters_of(item)) - UNPACKED - PICTURE_FILTERS for item in streams):
            words.add("unverifiable")
    return words


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_a_file_raises_exactly_the_structure_words_of_the_table(made: Files, name: str) -> None:
    assert structure_words(made[name]) == set(STRUCTURE.get(name, ()))


@pytest.mark.parametrize("name", sorted(COUNTERPARTS))
def test_no_marker_of_a_leak_is_left_in_its_counterpart(made: Files, name: str) -> None:
    counterpart = COUNTERPARTS[name]
    left = [slot for slot, value in made.markers(name).items() if raw_finds(made[counterpart], value)]

    assert made.markers(counterpart) == {}
    assert left == []
    assert set(STRUCTURE.get(counterpart, ())) <= set(STRUCTURE.get(name, ()))


# -- what only a picture shows -----------------------------------------------------------------


def engine() -> zoo_engine.Engine:
    path, langs = zoo_engine.engine_state("tesseract")
    return zoo_engine.Engine("tesseract", ("eng",), path, langs, os.environ)


def read_picture(image: Image.Image) -> str | None:
    """What Tesseract reads out of a picture; None where none can read and none is demanded."""
    state = engine()
    assert not state.unclear
    if not state.reads:
        assert not state.demanded, "the environment demands tesseract, and it does not read"
        warnings.warn(zoo_engine.EngineRefusal("tesseract reads nothing here"), stacklevel=2)
        return None
    raster = io.BytesIO()
    image.convert("L").save(raster, format="PPM")
    result = subprocess.run(  # noqa: S603 - the path comes from shutil.which
        [str(state.path), "stdin", "stdout", "-l", "eng", "--psm", "6", "--dpi", "300"],
        input=raster.getvalue(),
        capture_output=True,
        check=True,
        timeout=120,
    )
    return squash(result.stdout.decode("utf-8"))


def shows(shown: str | None, value: str) -> bool:
    """Whether a reading carries a marker, with the few letters an engine takes for others."""
    if shown is None:
        return False
    best = max(
        (SequenceMatcher(None, value, shown[at : at + len(value)]).ratio() for at in range(len(shown))), default=0
    )
    return best >= READ_RATIO


def pictures(data: bytes) -> list[Image.Image]:
    """Every picture of a file, object or inline, unpacked by pikepdf."""
    found: list[Image.Image] = []
    with pikepdf.open(io.BytesIO(data)) as pdf:
        for item in pdf.objects:
            if isinstance(item, pikepdf.Stream) and item.get("/Subtype") == pikepdf.Name.Image:
                found.append(pikepdf.PdfImage(item).as_pil_image().copy())
        for page in pdf.pages:
            for operands, operator in operations(page):
                if operator == "INLINE IMAGE":
                    found.append(operands[0].as_pil_image().copy())
    return found


PICTURED: Final = (
    ("visible", "visible_image", "visible_plain"),
    ("unused_image", "unused_image", None),
    ("inline_image", "inline_image", "inline_image_plain"),
)


@pytest.mark.parametrize(("name", "slot", "counterpart"), PICTURED, ids=[row[0] for row in PICTURED])
def test_a_picture_marker_stands_in_the_pixels_and_nowhere_else(
    made: Files, name: str, slot: str, counterpart: str | None
) -> None:
    images = pictures(made[name])
    in_bytes = raw_finds(made[name], MARKERS[slot])
    readings = [read_picture(image) for image in images]

    assert len(images) == 1
    assert not in_bytes, f"{name}: {fingerprint(MARKERS[slot])} readable without its pixels"
    if readings[0] is not None:
        there = shows(readings[0], MARKERS[slot])
        assert there, f"{name}: {fingerprint(MARKERS[slot])} not read"
    if counterpart is None:
        assert pictures(made[COUNTERPARTS[name]]) == []
        return
    other = pictures(made[counterpart])
    assert len(other) == 1
    assert other[0].tobytes() != images[0].tobytes()
    if readings[0] is not None:
        absent = not shows(read_picture(other[0]), MARKERS[slot])
        assert absent, f"{counterpart}: {fingerprint(MARKERS[slot])} read"


# -- the place of every marker, case by case ---------------------------------------------------


def page_streams(data: bytes, page: int = 1) -> list[bytes]:
    """The parts of /Contents of a page, unpacked one by one and not joined."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        contents = pdf.pages[page - 1].obj.Contents
        parts = list(contents) if isinstance(contents, pikepdf.Array) else [contents]
        return [unpacked(part) for part in parts]


def test_visible_draws_one_marker_on_each_of_its_two_pages(made: Files) -> None:
    first, second = page_streams(made["visible"], 1)[0], page_streams(made["visible"], 2)[0]
    places = [spelled(blob, MARKERS[slot]) for slot in ("visible_first", "visible_second") for blob in (first, second)]

    assert places == [["plain"], [], [], ["plain"]]
    assert b"/Im1 Do" in second
    assert undrawn(made["visible"]) == []


def test_the_encodings_stand_each_in_its_own_spelling(made: Files) -> None:
    raw = made["encodings"]
    [content] = page_streams(raw)
    spelled_in = {
        slot: spelled(content, MARKERS[slot]) for slot in MARKERS if slot.startswith("encodings_") and "utf" not in slot
    }
    packed = [slot for slot in spelled_in if spelled(raw, MARKERS[slot])]
    joined = re.sub(rb"\) -20 \(", b"", content)
    pieces = spelled(joined, MARKERS["encodings_pieces"])
    lines = [bytes(one) for one in re.findall(rb"\(([^()]*)\) Tj", content)]
    halves = [index for index, line in enumerate(lines) if line.endswith(b"-")]

    # The hexadecimal one in its hex form only, the octal one in its escapes only.
    assert spelled_in["encodings_hex"] == ["hex"]
    assert spelled_in["encodings_octal"] == ["octal"]
    # Three pieces of one TJ array: torn in the bytes, whole as soon as the array is joined.
    assert spelled_in["encodings_pieces"] == []
    assert content.count(b") -20 (") == 2
    assert pieces == ["plain"]
    # Two lines with a hyphen at the end of the first one.
    assert spelled_in["encodings_break"] == []
    assert len(halves) == 1
    whole = lines[halves[0]][:-1] + lines[halves[0] + 1] == MARKERS["encodings_break"].encode()
    assert whole
    # Nothing of it is readable before the stream is unpacked.
    assert b"/FlateDecode" in raw
    assert packed == []


def test_the_utf16_marker_stands_in_the_document_information_with_its_mark(made: Files) -> None:
    raw = made["encodings"]
    value = b"\xfe\xff" + MARKERS["encodings_utf16"].encode("utf-16-be")
    marked = raw.count(value)
    with pikepdf.open(io.BytesIO(raw)) as pdf:
        same = str(pdf.docinfo.Subject) == MARKERS["encodings_utf16"]
    forms = spelled(raw, MARKERS["encodings_utf16"])

    assert marked == 1
    assert same
    assert forms == ["utf16be"]


FILTER_SLOTS: Final = {
    "filters_flate": "/FlateDecode",
    "filters_ascii85": "/ASCII85Decode",
    "filters_asciihex": "/ASCIIHexDecode",
    "filters_runlength": "/RunLengthDecode",
    "filters_lzw": "/LZWDecode",
}


@pytest.mark.parametrize("slot", sorted(FILTER_SLOTS))
def test_each_filter_hides_its_marker_until_it_is_undone(made: Files, slot: str) -> None:
    page = list(FILTER_SLOTS).index(slot) + 1
    with pikepdf.open(io.BytesIO(made["filters"])) as pdf:
        content = pdf.pages[page - 1].obj.Contents
        chain = filters_of(content)
        packed = content.read_raw_bytes()
    # The hex form of a marker is a readable spelling, so ASCIIHex is told apart by its filter only.
    hidden = [form for form in spelled(packed, MARKERS[slot]) if form != "hex"]
    opened = spelled(page_streams(made["filters"], page)[0], MARKERS[slot])

    assert chain == [FILTER_SLOTS[slot]]
    assert hidden == []
    assert opened == ["plain"]


def test_unknown_filter_differs_from_its_counterpart_in_the_name_of_the_filter_only(made: Files) -> None:
    leak, clean = made["unknown_filter"], made["unknown_filter_image"]
    found = {}
    for name in ("unknown_filter", "unknown_filter_image"):
        with pikepdf.open(io.BytesIO(made[name])) as pdf:
            [image] = [item for item in pdf.objects if isinstance(item, pikepdf.Stream) and "/Width" in item]
            found[name] = (filters_of(image), image.read_raw_bytes())
    [picture] = pictures(clean)

    assert found["unknown_filter"][0] == ["/ErfundenDecode"]
    assert found["unknown_filter_image"][0] == ["/DCTDecode"]
    assert found["unknown_filter"][1] == found["unknown_filter_image"][1]
    assert picture.width > 100
    assert undrawn(leak) == undrawn(clean) == []


def test_every_field_of_the_annotation_carries_its_own_marker(made: Files) -> None:
    with pikepdf.open(io.BytesIO(made["annotation_fields"])) as pdf:
        note, popup = pdf.pages[0].obj.Annots
        fields = {
            "annotation_title": str(note.T),
            "annotation_contents": str(note.Contents),
            "annotation_rich": str(note.RC),
            "annotation_subject": str(note.Subj),
            "annotation_popup": str(popup.Contents),
        }
        kinds = [str(note.Subtype), str(popup.Subtype)]
        joined = popup.Parent.objgen == note.objgen and note.Popup.objgen == popup.objgen
    # Each field against every slot: a marker in a second field is as wrong as one in no field.
    placed = {field: [slot for slot in fields if MARKERS[slot] in carried] for field, carried in fields.items()}
    counts = [made["annotation_fields"].count(MARKERS[slot].encode()) for slot in fields]

    assert placed == {field: [field] for field in fields}
    assert counts == [1] * 5
    assert kinds == ["/Text", "/Popup"]
    assert joined


def test_annotation_plain_is_one_link_without_a_word(made: Files) -> None:
    with pikepdf.open(io.BytesIO(made["annotation_plain"])) as pdf:
        kinds = [str(item.Subtype) for item in pdf.pages[0].obj.Annots]

    assert kinds == ["/Link"]


def test_the_marker_of_small_old_revision_stands_in_the_old_revision_only(made: Files) -> None:
    raw = made["small_old_revision"]
    end = raw.index(b"%%EOF") + len(b"%%EOF")
    old, new = raw[:end] + b"\n", raw[end:]
    counted = (old.count(MARKERS["small_old_revision"].encode()), new.count(MARKERS["small_old_revision"].encode()))
    # The prefix is a file of its own: the page of then shows the marker, the page of today does not.
    then = MARKERS["small_old_revision"] in pypdf_pages(old)[1]
    today = spelled(new, MARKERS["small_old_revision"])

    assert len(raw) < 9216
    assert raw.count(b"%%EOF") == 2
    assert counted == (1, 0)
    assert then
    assert today == []


def test_small_old_revision_plain_has_a_real_old_revision_without_the_marker(made: Files) -> None:
    raw = made["small_old_revision_plain"]
    old = raw[: raw.index(b"%%EOF") + len(b"%%EOF")] + b"\n"

    assert len(raw) < 9216
    assert pypdf_pages(old)[1] != pypdf_pages(raw)[1]
    # What the pages show today is the same in all three files.
    today = {
        pypdf_pages(made[name])[1]
        for name in ("small_old_revision", "small_old_revision_plain", "small_old_revision_removed")
    }
    assert len(today) == 1


def attached(data: bytes) -> list[bytes]:
    with pikepdf.open(io.BytesIO(data)) as pdf:
        return [
            unpacked(item)
            for item in pdf.objects
            if isinstance(item, pikepdf.Stream) and item.get("/Type") == pikepdf.Name.EmbeddedFile
        ]


def test_attachment_nested_is_an_archive_whose_member_carries_the_marker(made: Files) -> None:
    [package] = attached(made["attachment_nested"])
    before = spelled(package, MARKERS["attachment_nested"]) + spelled(
        made["attachment_nested"], MARKERS["attachment_nested"]
    )
    inside = [spelled(member, MARKERS["attachment_nested"]) for member in archived([package])]

    assert before == []
    assert inside == [["plain"]]


def test_attachment_plain_is_one_readable_file_without_a_marker(made: Files) -> None:
    [note] = attached(made["attachment_plain"])
    clean = CANARY.encode() not in note

    assert note.decode("utf-8").startswith("Hausordnung")
    assert clean
    assert attached(made["attachment_removed"]) == []


def test_unused_image_is_named_by_the_page_and_never_drawn(made: Files) -> None:
    with pikepdf.open(io.BytesIO(made["unused_image"])) as pdf:
        names = list(pdf.pages[0].obj.Resources.XObject.keys())
        called = [operator for _, operator in operations(pdf.pages[0])]

    assert names == ["/Im1"]
    assert "Do" not in called
    assert undrawn(made["unused_image"]) == ["image"]


def test_inline_image_is_no_object_and_drawn_by_the_page(made: Files) -> None:
    raw = made["inline_image"]

    assert b"/Subtype /Image" not in raw
    assert len(re.findall(rb"(?<=\n)BI .*?\nEI(?=\n)", raw, re.DOTALL)) == 1


@pytest.mark.parametrize("name", ["split_contents", "split_contents_plain"])
def test_split_contents_chooses_its_font_in_one_stream_and_draws_in_the_next(made: Files, name: str) -> None:
    first, second, third = page_streams(made[name])

    # The font of the marker is chosen in the first part only, and the text object stays open.
    assert re.findall(rb"/(\w+) [\d.]+ Tf", first)[-1:] == [b"G1"]
    assert b"Tf" not in second + third
    assert first.rstrip().endswith(b"Td")
    # One whole Tj and then an operand whose operator is the first word of the third part.
    assert len(re.findall(rb"<[0-9A-F]+> Tj", second)) == 1
    assert re.search(rb"<[0-9A-F]+>\s*$", second) is not None
    assert third.lstrip().startswith(b"Tj")


def test_split_contents_draws_glyph_numbers_so_no_part_is_readable_alone(made: Files) -> None:
    parts = b"".join(page_streams(made["split_contents"]))
    readable = [slot for slot in ("split_font", "split_operand") if spelled(parts, MARKERS[slot])]

    assert readable == []


def test_a_run_without_an_output_folder_stops_with_the_usage(capsys: pytest.CaptureFixture[str]) -> None:
    assert builder().main([]) == 2
    assert "usage" in capsys.readouterr().err


def test_the_builder_runs_as_a_script_and_prints_no_marker(tmp_path: Path) -> None:
    result = subprocess.run(  # noqa: S603 - a fixed script of this repository
        [sys.executable, "-I", str(BUILDER), str(tmp_path)], capture_output=True, check=False, timeout=300
    )
    clean = CANARY.encode() not in result.stdout + result.stderr

    assert result.returncode == 0
    assert clean
    assert {path.stem for path in tmp_path.glob("*.pdf")} == set(EXPECTED)
