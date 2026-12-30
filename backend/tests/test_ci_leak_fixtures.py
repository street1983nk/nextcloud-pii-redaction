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
from PIL import Image, ImageFont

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
    ONLY_LAYER,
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
    leaks = {name for name in made.data if made.markers(name) or set(STRUCTURE.get(name, ())) - {"encrypted"}}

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


def unlocked(data: bytes) -> bytes:
    """The same file without its encryption; a file without one comes back as it is."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        if not pdf.is_encrypted:
            return data
        out = io.BytesIO()
        pdf.save(out, encryption=False, compress_streams=False)
        return out.getvalue()


def raw_finds(data: bytes, value: str) -> bool:
    """Whether a value is in the file without a page: bytes, streams, strings, archives, drawn text.

    Nothing is decrypted here, as in the layer raw of the product (05-07).
    """
    pieces = opened_pieces(data) if b"/Encrypt" not in data else [data]
    if any(spelled(piece, value) for piece in pieces + archived(pieces)):
        return True
    proof = ci_module("zoo/proof")
    # The pieces of a TJ array and a broken line stand torn in the bytes and joined in the drawn text.
    joined = squash("\n".join(run for drawn in proof.drawn_text(data) for run in drawn.runs))
    return value in joined or value in joined.replace("-", "")


def stands_anywhere(data: bytes, value: str) -> bool:
    """Whether any reader of this file finds a value, with the encryption taken away."""
    shown = " ".join([*pypdf_pages(data).values(), *pdfminer_pages(data).values()])
    return raw_finds(unlocked(data), value) or value in shown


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
    # Every other stream of these files parses as content; one that did not would stop the test.
    return [operator for _, operator in operations(item) if operator in PAINTING]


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
    left = [slot for slot, value in made.markers(name).items() if stands_anywhere(made[counterpart], value)]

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


# -- a deleted page ----------------------------------------------------------------------------


def pages_outside_the_tree(data: bytes) -> list[Any]:
    """The content of every page object no /Kids names, as operators."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        kept = {page.obj.objgen for page in pdf.pages}
        lost = [
            item
            for item in pdf.objects
            if isinstance(item, pikepdf.Dictionary) and item.get("/Type") == pikepdf.Name.Page
        ]
        return [operations(page.Contents) for page in lost if page.objgen not in kept]


def structure_pages(data: bytes) -> tuple[int, int]:
    """How many structure elements point at a page of the tree, and how many at one outside of it."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        kept = {page.obj.objgen for page in pdf.pages}
        named = [item.Pg.objgen for item in pdf.Root.StructTreeRoot.K]
        return sum(number in kept for number in named), sum(number not in kept for number in named)


@pytest.mark.parametrize("name", ["orphan_page", "orphan_page_plain"])
def test_the_deleted_page_is_held_by_the_structure_tree_only(made: Files, name: str) -> None:
    [content] = pages_outside_the_tree(made[name])

    assert structure_pages(made[name]) == (1, 1)
    assert undrawn(made[name]) == ["Tj"]
    assert [operator for _, operator in content if operator in PAINTING] == ["Tj"]


def test_the_marker_of_orphan_page_is_drawn_and_readable_in_no_stream(made: Files) -> None:
    value = MARKERS["orphan_page"]
    readable = [form for piece in opened_pieces(made["orphan_page"]) for form in spelled(piece, value)]
    drawn = raw_finds(made["orphan_page"], value)

    assert readable == []
    assert drawn, f"orphan_page: {fingerprint(MARKERS['orphan_page'])} not drawn"


def test_orphan_page_removed_holds_neither_the_page_nor_its_stream_nor_the_reference(made: Files) -> None:
    kept = len(pypdf_objects(made["orphan_page_removed"]))

    assert pages_outside_the_tree(made["orphan_page_removed"]) == []
    assert structure_pages(made["orphan_page_removed"]) == (1, 0)
    assert kept < len(pypdf_objects(made["orphan_page"]))
    # What the reader of the page sees is the same in all three.
    assert len({pypdf_pages(made[f"orphan_page{end}"])[1] for end in ("", "_plain", "_removed")}) == 1


def pypdf_objects(data: bytes) -> list[int]:
    import pypdf

    return sorted(pypdf.PdfReader(io.BytesIO(data)).xref[0])


# -- attachments of every kind -----------------------------------------------------------------


def test_attachment_glyphs_is_a_pdf_that_draws_its_marker_and_never_spells_it(made: Files) -> None:
    value = MARKERS["attachment_glyphs"]
    [inner] = attached(made["attachment_glyphs"])
    pieces = opened_pieces(made["attachment_glyphs"]) + opened_pieces(inner)
    readable = [form for piece in pieces for form in spelled(piece, value)]
    by_pypdf = value in pypdf_pages(inner)[1]
    by_pdfminer = value in pdfminer_pages(inner)[1]
    with pikepdf.open(io.BytesIO(inner)) as pdf:
        problems = pdf.check_pdf_syntax()

    assert problems == []
    assert readable == []
    assert by_pypdf
    assert by_pdfminer


KIND_WAYS: Final = {
    "names": {"names"},
    "af": {"af"},
    "annotation": {"annotation"},
    "filespec": {"filespec"},
    # A portfolio is /Collection over the name tree; without the tree it holds no file at all.
    "portfolio": {"portfolio", "names"},
}


@pytest.mark.parametrize("kind", sorted(KIND_WAYS))
def test_attachment_kinds_hangs_the_same_note_on_the_file_in_one_way_each(made: Files, kind: str) -> None:
    name = f"attachment_kinds_{kind}"

    assert attachment_ways(made[name]) == KIND_WAYS[kind]
    assert attached(made[name]) == attached(made["attachment_plain"])


# -- fonts -------------------------------------------------------------------------------------

#: Slot -> what its font says about its characters, and what it does not say.
FONT_WAYS: Final[dict[str, tuple[bytes, bytes | None]]] = {
    "font_maps_bfchar": (rb"beginbfchar", rb"beginbfrange"),
    "font_maps_bfrange": (rb"beginbfrange\n<[0-9A-F]{4}> <[0-9A-F]{4}> <0030>\nendbfrange", rb"beginbfchar"),
    "font_maps_array": (
        rb"beginbfrange\n<[0-9A-F]{4}> <[0-9A-F]{4}> \[(<[0-9A-F]{4}> ?)+\]\nendbfrange",
        rb"beginbfchar",
    ),
    "font_maps_no_codespace": (rb"beginbfchar", rb"codespacerange"),
    "font_maps_adobe": (rb"/Differences \[ ?\d+ .*/seven", rb"/uni?0|ToUnicode|BaseEncoding"),
    "font_maps_uni": (rb"/Differences \[ ?\d+ .*/uni0037", rb"/seven|/u0037|ToUnicode|BaseEncoding"),
    "font_maps_u": (rb"/Differences \[ ?\d+ .*/u0037", rb"/seven|/uni0037|ToUnicode|BaseEncoding"),
    "font_maps_winansi": (rb"/WinAnsiEncoding", rb"/Differences|ToUnicode"),
    "font_maps_utf16": (rb"/UniGB-UTF16-H", rb"ToUnicode"),
}


def font_words(data: bytes) -> dict[str, tuple[bytes, bytes]]:
    """Slot of font_maps -> what its font says about characters, and the string drawn with it."""
    slots = [slot for slot in MARKERS if slot.startswith("font_maps_")]
    words: dict[str, tuple[bytes, bytes]] = {}
    with pikepdf.open(io.BytesIO(data)) as pdf:
        fonts = pdf.pages[0].obj.Resources.Font
        chosen, drawn = "", []
        for operands, operator in operations(pdf.pages[0]):
            if operator == "Tf":
                chosen = str(operands[0])
            elif operator == "Tj" and not bytes(operands[0]).startswith((b"Stadt", b"Merkzeichen")):
                drawn.append((fonts[chosen], bytes(operands[0])))
        for slot, (font, codes) in zip(slots, drawn, strict=True):
            said = font.unparse_resolved() if hasattr(font, "unparse_resolved") else font.unparse(resolved=True)
            encoding = font.get("/Encoding")
            if isinstance(encoding, pikepdf.Dictionary):
                said += encoding.unparse(resolved=True)
            if "/ToUnicode" in font:
                said += font.ToUnicode.read_bytes()
            words[slot] = (said, codes)
    return words


@pytest.mark.parametrize("slot", sorted(FONT_WAYS))
def test_every_font_of_font_maps_names_its_characters_in_its_own_way(made: Files, slot: str) -> None:
    said, codes = font_words(made["font_maps"])[slot]
    wanted, unwanted = FONT_WAYS[slot]
    readable = spelled(codes, MARKERS[slot])

    assert re.search(wanted, said, re.DOTALL) is not None
    assert unwanted is None or re.search(unwanted, said) is None
    # Only the two whose codes are the characters themselves stand readable in the bytes.
    assert readable == {"font_maps_winansi": ["plain"], "font_maps_utf16": ["utf16be"]}.get(slot, [])


def painted_glyphs(font: Any, codes: bytes) -> Image.Image:
    """What a Type 3 font paints for some codes, out of the rectangles of its glyph procedures."""
    names: dict[int, str] = {}
    code = 0
    for item in font.Encoding.Differences:
        if isinstance(item, pikepdf.Name):
            names[code] = str(item)
            code += 1
        else:
            code = int(item)
    boxes, pen = [], 0
    for code in codes:
        for x, y, width, height in rectangles(operations(font.CharProcs[names[code]])):
            boxes.append((pen + x, y, width, height))
        pen += int(font.Widths[code - int(font.FirstChar)])
    return raster(boxes)


def rectangles(steps: list[tuple[list[Any], str]]) -> list[tuple[int, int, int, int]]:
    """The filled rectangles of a content stream in the units of its innermost matrix."""
    open_path: list[tuple[int, int, int, int]] = []
    filled: list[tuple[int, int, int, int]] = []
    for operands, operator in steps:
        if operator == "re":
            x, y, width, height = (int(value) for value in operands)
            open_path.append((x, y, width, height))
        elif operator == "f":
            filled += open_path
            open_path = []
    return filled


def raster(boxes: list[tuple[int, int, int, int]], margin: int = 40) -> Image.Image:
    """Rectangles as black pixels on white, one unit per pixel, y turned downwards."""
    left, low = min(box[0] for box in boxes), min(box[1] for box in boxes)
    right, high = max(box[0] + box[2] for box in boxes), max(box[1] + box[3] for box in boxes)
    image = Image.new("L", (right - left + 2 * margin, high - low + 2 * margin), 255)
    for x, y, width, height in boxes:
        top = high - y - height
        image.paste(0, (x - left + margin, top + margin, x - left + margin + width, top + margin + height))
    return image


#: Page of font_gap -> its slot and how many codes fewer than letters its string has.
GAP_PAGES: Final = {
    1: ("font_gap_names", 0),
    2: ("font_gap_two", 1),
    3: ("font_gap_three", 2),
    5: ("font_gap_zero", -1),
}


def gap_line(data: bytes, page: int) -> tuple[bytes, Image.Image, list[str]]:
    """The codes of the Type 3 line of a page, what they paint, and the names of their glyphs."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        fonts = pdf.pages[page - 1].obj.Resources.Font
        [font] = [item for _, item in fonts.items() if item.Subtype == pikepdf.Name.Type3]
        codes = [bytes(operands[0]) for operands, operator in operations(pdf.pages[page - 1]) if operator == "Tj"][-1]
        names = [str(item) for item in font.Encoding.Differences if isinstance(item, pikepdf.Name)]
        assert "/ToUnicode" not in font
        return codes, painted_glyphs(font, codes), names


@pytest.mark.parametrize("page", sorted(GAP_PAGES))
def test_a_gap_paints_the_whole_marker_and_names_it_in_part(made: Files, page: int) -> None:
    slot, fewer = GAP_PAGES[page]
    codes, painted, names = gap_line(made["font_gap"], page)
    letters = {f"/{char}" for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"} | {"/four", "/seven", "/nine"}
    invented = [name for name in names if name not in letters]
    seen = read_picture(painted)
    fitting = len(codes) == len(MARKERS[slot]) - fewer

    assert fitting
    assert invented
    assert len(invented) < len(names)
    # A name that a reader could take for a code or a character would be no gap.
    assert [name for name in invented if re.fullmatch(r"/(uni|u|g|c|cid|gid|glyph|a|index)?[0-9A-Fa-f]+", name)] == []
    if seen is not None:
        there = shows(seen, MARKERS[slot])
        assert there, f"font_gap page {page}: {fingerprint(MARKERS[slot])} not painted"


@pytest.mark.parametrize("page", sorted(GAP_PAGES))
def test_the_reader_of_the_zoo_calls_a_gap_a_place_the_marker_fits_into(made: Files, page: int) -> None:
    proof = ci_module("zoo/proof")
    slot = GAP_PAGES[page][0]
    leak = proof.glyphs().look(proof.drawn_text(made["font_gap"]), MARKERS[slot])
    clean = proof.glyphs().look(proof.drawn_text(made["font_gap_plain"]), MARKERS[slot])
    found = (leak.number, clean.number)

    assert found == (None, None)
    # The counterpart has the same gap between other letters: the marker does not fit there.
    assert leak.blind
    assert clean.blind == ()


BAD_TARGETS: Final = {
    "font_gap_nul": b"<0000>",
    "font_gap_replacement": b"<FFFD>",
    "font_gap_private": b"<E001>",
    "font_gap_control": b"<0007>",
}


def alphabet(made: Files) -> dict[int, str]:
    """Glyph number -> letter, out of the maps of files whose text pypdf and pdfminer read right."""
    known: dict[int, str] = {}
    [inner] = attached(made["attachment_glyphs"])
    for data in (made["split_contents"], made["split_contents_plain"], made["orphan_page"], inner):
        with pikepdf.open(io.BytesIO(data)) as pdf:
            for item in pdf.objects:
                if isinstance(item, pikepdf.Dictionary) and "/ToUnicode" in item:
                    _, said = ci_module("zoo/glyphs").cmap(item.ToUnicode.read_bytes())
                    assert all(known.get(code, char) == char for code, char in said.items())
                    known |= said
    return known


def test_page_four_of_font_gap_maps_one_letter_of_each_marker_to_no_letter(made: Files) -> None:
    letters = alphabet(made)
    wrong = []
    with pikepdf.open(io.BytesIO(made["font_gap"])) as pdf:
        page = pdf.pages[3]
        chosen, lines = "", []
        for operands, operator in operations(page):
            if operator == "Tf":
                chosen = str(operands[0])
            elif operator == "Tj" and chosen != "/F1":
                lines.append((page.obj.Resources.Font[chosen].ToUnicode.read_bytes(), bytes(operands[0])))
    for (slot, target), (said, codes) in zip(BAD_TARGETS.items(), lines, strict=True):
        numbers = [int.from_bytes(codes[at : at + 2], "big") for at in range(0, len(codes), 2)]
        whole = "".join(letters.get(number, "?") for number in numbers) == MARKERS[slot]
        bad = [int(code, 16) for code, to in re.findall(rb"<([0-9A-F]{4})> (<[0-9A-F]{4}>)\n", said) if to == target]
        others = [one for one in BAD_TARGETS.values() if one != target and one in said.split(b"beginbfchar")[1]]
        if not whole or len(bad) != 1 or bad[0] not in numbers or others:
            wrong.append(slot)

    assert wrong == []


# -- one layer alone ---------------------------------------------------------------------------

SEALED: Final = ("only_pypdf", "only_pdfminer", "only_pdfium")


@pytest.mark.parametrize("name", [name + end for name in SEALED for end in ("", "_plain")])
def test_a_sealed_file_opens_without_a_password_and_spells_nothing(made: Files, name: str) -> None:
    raw = made[name]
    readable = [slot for slot, value in MARKERS.items() if spelled(raw, value)]
    neutral = b"Musterhausen" in raw
    with pikepdf.open(io.BytesIO(raw), password="") as pdf:
        said = pdf.encryption

    assert check_pdf(made.outdir / f"{name}.pdf").owner_protected
    assert (said.V, said.R, said.bits) == (2, 3, 128)
    assert readable == []
    assert not neutral


@pytest.mark.parametrize("name", SEALED)
def test_the_marker_of_a_sealed_file_stands_in_it_once_it_is_unlocked(made: Files, name: str) -> None:
    there = raw_finds(unlocked(made[name]), MARKERS[name])

    assert there, f"{name}: {fingerprint(MARKERS[name])} missing"


def test_only_pypdf_carries_its_marker_as_the_prefix_of_a_page_label(made: Files) -> None:
    with pikepdf.open(io.BytesIO(made["only_pypdf"])) as pdf:
        prefix = str(pdf.Root.PageLabels.Nums[1].P)
    same = prefix.strip() == MARKERS["only_pypdf"]

    assert same


def test_only_pdfminer_draws_with_no_width_in_a_form_without_resources(made: Files) -> None:
    with pikepdf.open(io.BytesIO(made["only_pdfminer"])) as pdf:
        [form] = [item for item in pdf.objects if isinstance(item, pikepdf.Stream) and "/BBox" in item]
        steps = operations(form)
        names = "/Resources" in form
    drawn = [bytes(operands[0]) for operands, operator in steps if operator == "Tj"]
    same = drawn == [MARKERS["only_pdfminer"].encode()]

    assert not names
    assert [[int(value) for value in operands] for operands, operator in steps if operator == "Tz"] == [[0]]
    assert same


def test_only_pdfium_paints_another_word_than_its_actualtext_says(made: Files) -> None:
    with pikepdf.open(io.BytesIO(made["only_pdfium"])) as pdf:
        steps = operations(pdf.pages[0])
        said = [str(operands[1].ActualText) for operands, operator in steps if operator == "BDC"]
        drawn = b" ".join(bytes(operands[0]) for operands, operator in steps if operator == "Tj")
    same = said == [MARKERS["only_pdfium"]]
    painted = spelled(drawn, MARKERS["only_pdfium"])

    assert same
    assert painted == []


@pytest.mark.parametrize("name", ["only_pixel", "only_pixel_plain"])
def test_only_pixel_has_neither_a_picture_nor_a_letter(made: Files, name: str) -> None:
    with pikepdf.open(io.BytesIO(made[name])) as pdf:
        used = {
            operator for item in pdf.objects if isinstance(item, pikepdf.Stream) for _, operator in operations(item)
        }
        images = [item for item in pdf.objects if isinstance(item, pikepdf.Stream) and "/Subtype" in item]

    assert images == []
    assert used & PAINTING == {"f"}


def painted_areas(data: bytes, stream: int = 0) -> Image.Image:
    """The rectangles the first page fills, as a picture."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        return raster(rectangles(operations(pdf.pages[stream])))


def test_the_areas_of_only_pixel_show_its_marker(made: Files) -> None:
    leak, clean = painted_areas(made["only_pixel"]), painted_areas(made["only_pixel_plain"])
    seen, other = read_picture(leak), read_picture(clean)

    assert leak.size != clean.size
    if seen is not None and other is not None:
        there, absent = shows(seen, MARKERS["only_pixel"]), not shows(other, MARKERS["only_pixel"])
        assert there, f"only_pixel: {fingerprint(MARKERS['only_pixel'])} not read"
        assert absent


def test_every_pdf_layer_has_a_file_it_alone_can_prove_itself_at(made: Files) -> None:
    shorter = {layer: row for layer, row in ONLY_LAYER.items() if layer != "pixel"}

    assert leak_markers.layers_without_row(ONLY_LAYER) == []
    # Self test: a table without a layer names it.
    assert leak_markers.layers_without_row(shorter) == ["pixel"]
    assert set(ONLY_LAYER) == set(leak_markers.PDF_LAYERS)


@pytest.mark.parametrize("layer", sorted(ONLY_LAYER))
def test_the_row_of_a_layer_names_a_value_no_other_layer_promises(made: Files, layer: str) -> None:
    row = ONLY_LAYER[layer]
    value = MARKERS[row.slot]
    promising = [
        other for other, pages in EXPECTED[row.file].items() if any(value in promised for promised in pages.values())
    ]
    # What the engines of this suite say themselves, beside what the table promises for them.
    reading = [name for name, read in ENGINES.items() if any(value in text for text in read(made[row.file]).values())]
    reading += ["raw"] if raw_finds(made[row.file], value) else []
    left = stands_anywhere(made[row.counterpart], value)

    assert promising == [layer]
    assert reading == ([layer] if layer in (*ENGINES, "raw") else [])
    assert list(made.markers(row.file)) == [row.slot]
    assert COUNTERPARTS[row.file] == row.counterpart
    assert not left
    assert (row.state, row.plan is None) in {("measured", True), ("unmeasured", False)}


# -- content no page shows ---------------------------------------------------------------------

LOST_PAGES: Final = ("orphan_page", "orphan_page_plain", "orphan_paths", "orphan_wrong_map", "orphan_symbolic")
#: Letter tables a font can bring along; orphan_symbolic has none of them.
LETTER_TABLES: Final = ("/ToUnicode", "/Encoding", "/DescendantFonts")


def lost_page(pdf: Any) -> Any:
    """The one page object no /Kids names."""
    kept = {page.obj.objgen for page in pdf.pages}
    pages = [item for item in pdf.objects if isinstance(item, pikepdf.Dictionary) and item.get("/Type") == "/Page"]
    [lost] = [page for page in pages if page.objgen not in kept]
    return lost


@pytest.mark.parametrize("name", LOST_PAGES)
def test_every_lost_page_shares_a_counterpart_that_paints_nothing_outside_of_its_page(made: Files, name: str) -> None:
    clean = made[COUNTERPARTS[name]]
    with pikepdf.open(io.BytesIO(clean)) as pdf:
        streams = [item.objgen for item in pdf.objects if isinstance(item, pikepdf.Stream)]
        shown = [page.obj.Contents.objgen for page in pdf.pages]
        same = streams == shown

    assert COUNTERPARTS[name] == "orphan_page_removed"
    # Not only no painted one: beside the content of the page there is no stream at all.
    assert same
    assert len(pages_outside_the_tree(made[name])) == 1
    assert structure_pages(made[name]) == (1, 1)


def test_orphan_paths_has_neither_a_letter_nor_a_picture_outside_of_the_tree(made: Files) -> None:
    [content] = pages_outside_the_tree(made["orphan_paths"])
    used = {operator for _, operator in content}
    seen = read_picture(raster(rectangles(content)))

    assert undrawn(made["orphan_paths"]) == ["f"]
    assert used & PAINTING == {"f"}
    assert not used & {"BT", "Tf"}
    if seen is not None:
        there = shows(seen, MARKERS["orphan_paths"])
        assert there, f"orphan_paths: {fingerprint(MARKERS['orphan_paths'])} not painted"


def outline(program: bytes, number: int) -> bytes:
    """The outline of a glyph in an embedded TrueType program; empty when it has none."""
    count = int.from_bytes(program[4:6], "big")
    rows = [program[12 + 16 * index : 28 + 16 * index] for index in range(count)]
    starts = {row[:4]: int.from_bytes(row[8:12], "big") for row in rows}
    assert program[starts[b"head"] + 50 : starts[b"head"] + 52] == b"\0\0", "loca in its short form"
    at = starts[b"loca"] + 2 * number
    begin, end = (2 * int.from_bytes(program[place : place + 2], "big") for place in (at, at + 2))
    return program[starts[b"glyf"] + begin : starts[b"glyf"] + end]


def composite_line(font: Any, content: list[tuple[list[Any], str]]) -> tuple[list[int], dict[int, str], bytes]:
    """The numbers a stream draws with a composite font, what its map says, and its program."""
    [codes] = [bytes(operands[0]) for operands, operator in content if operator == "Tj"]
    _, said = ci_module("zoo/glyphs").cmap(font.ToUnicode.read_bytes())
    program = font.DescendantFonts[0].FontDescriptor.FontFile2.read_bytes()
    return [int.from_bytes(codes[at : at + 2], "big") for at in range(0, len(codes), 2)], said, program


def test_orphan_wrong_map_paints_its_marker_and_names_only_other_valid_letters(made: Files) -> None:
    value = MARKERS["orphan_wrong_map"]
    letters = alphabet(made)
    with pikepdf.open(io.BytesIO(made["orphan_wrong_map"])) as pdf:
        page = lost_page(pdf)
        numbers, said, program = composite_line(page.Resources.Font.G1, operations(page.Contents))
    with pikepdf.open(io.BytesIO(made["orphan_page"])) as pdf:
        page = lost_page(pdf)
        *_, right = composite_line(page.Resources.Font.G1, operations(page.Contents))
    known = {number for number, char in letters.items() if char in MARKERS["orphan_page"]}
    painted = "".join(letters.get(number, "?") for number in numbers) == value
    named = [said.get(number, "") for number in numbers]
    kept_right = [index for index, char in enumerate(named) if char == value[index]]
    # The drawing is the one of the letter, not only its number: same outline as in a right file.
    foreign = [number for number in set(numbers) & known if outline(program, number) != outline(right, number)]

    assert painted
    assert all(outline(program, number) for number in numbers)
    assert foreign == []
    assert len(set(numbers) & known) >= 10
    # Every code has a letter, and not one of them is the right one: a reader sees no gap.
    assert all(re.fullmatch(r"[A-Z0-9]", char) for char in named)
    assert kept_right == []
    assert len(set(named)) == len(set(numbers))


def test_the_reader_of_the_zoo_has_no_doubt_at_orphan_wrong_map(made: Files) -> None:
    proof = ci_module("zoo/proof")
    lost = [drawn for drawn in proof.drawn_text(made["orphan_wrong_map"]) if HEAD_WORD not in "".join(drawn.runs)]
    found = proof.glyphs().look(lost, MARKERS["orphan_wrong_map"])

    assert len(lost) == 1
    assert found == proof.glyphs().Look()


def test_orphan_symbolic_draws_with_a_font_that_says_nothing_about_its_letters(made: Files) -> None:
    value = MARKERS["orphan_symbolic"]
    with pikepdf.open(io.BytesIO(made["orphan_symbolic"])) as pdf:
        page = lost_page(pdf)
        font = page.Resources.Font.S1
        [codes] = [bytes(operands[0]) for operands, operator in operations(page.Contents) if operator == "Tj"]
        tables = [key for key in LETTER_TABLES if key in font]
        kind, flags = str(font.Subtype), int(font.FontDescriptor.Flags)
        program = font.FontDescriptor.FontFile2.read_bytes()
    fitting = len(codes) == len(value) and len(set(codes)) == len(set(value))
    # FreeType opens the embedded program by its own table (1, 0) and paints the codes.
    face = ImageFont.truetype(io.BytesIO(program), 50, encoding="armn", layout_engine=ImageFont.Layout.BASIC)
    # getmask, because the drawing of a text would take the code 10 for the end of a line.
    mask: Any = face.getmask(codes.decode("latin-1"), mode="L")
    width, height = mask.size
    pixels = bytes(mask.getpixel((x, y)) for y in range(height) for x in range(width))
    drawn = Image.frombytes("L", (width, height), pixels)
    image = Image.new("L", (drawn.width + 80, drawn.height + 80), 255)
    image.paste(0, (40, 40), drawn)
    seen = read_picture(image)

    assert (kind, tables, flags) == ("/TrueType", [], 4)
    assert fitting
    assert max(codes) < 0x20
    if seen is not None:
        there = shows(seen, value)
        assert there, f"orphan_symbolic: {fingerprint(MARKERS['orphan_symbolic'])} not painted"


def resource_names(data: bytes, kind: str) -> tuple[set[str], set[str]]:
    """The names a page has for its forms or patterns, and the ones its content calls."""
    calling = {"/XObject": ("Do",), "/Pattern": ("scn", "SCN")}[kind]
    with pikepdf.open(io.BytesIO(data)) as pdf:
        page = pdf.pages[0]
        named = {str(name) for name in page.obj.Resources[kind]}
        return named, {str(operands[-1]) for operands, operator in operations(page) if operator in calling}


UNDRAWN: Final = (("undrawn_form", "/XObject"), ("undrawn_form_pattern", "/Pattern"))


@pytest.mark.parametrize(("name", "kind"), UNDRAWN)
def test_the_undrawn_content_stands_in_the_resources_beside_one_that_is_drawn(
    made: Files, name: str, kind: str
) -> None:
    named, called = resource_names(made[name], kind)
    clean, clean_called = resource_names(made["undrawn_form_removed"], kind)
    with pikepdf.open(io.BytesIO(made[name])) as pdf:
        [lost] = named - called
        stream = pdf.pages[0].obj.Resources[kind][lost]
        there = spelled(unpacked(stream), MARKERS[name])

    assert len(named) == 2
    assert len(called) == 1
    assert there == ["plain"]
    assert undrawn(made[name]) == ["Tj"]
    # The counterpart still has a form and a pattern, and both are drawn.
    assert clean == clean_called == called


def layer_steps(data: bytes) -> tuple[list[tuple[list[Any], str]], bool]:
    """What stands between the marks of the layer that /D switches off, and whether it is the only one off."""
    with pikepdf.open(io.BytesIO(data)) as pdf:
        settings = pdf.Root.OCProperties
        [off] = list(settings.D.OFF)
        everyone = {item.objgen for item in settings.OCGs}
        page = pdf.pages[0]
        names = {str(name): item.objgen for name, item in page.obj.Resources.Properties.items()}
        inside: list[tuple[list[Any], str]] = []
        marks: list[bool] = []
        for operands, operator in operations(page):
            if operator == "BDC":
                marks.append(str(operands[0]) == "/OC" and names[str(operands[1])] == off.objgen)
            elif operator == "EMC":
                marks.pop()
            elif any(marks):
                inside.append((operands, operator))
        return inside, off.objgen in everyone and len(everyone) == 2 and set(names.values()) == everyone


def test_hidden_layer_holds_its_text_and_its_areas_in_the_layer_that_is_off(made: Files) -> None:
    inside, declared = layer_steps(made["hidden_layer"])
    drawn = [bytes(operands[0]) for operands, operator in inside if operator == "Tj"]
    same = drawn == [MARKERS["hidden_layer_text"].encode()]
    seen = read_picture(raster(rectangles(inside)))

    assert declared
    assert same
    assert undrawn(made["hidden_layer"]) == ["layer"]
    if seen is not None:
        there = shows(seen, MARKERS["hidden_layer_path"])
        assert there, f"hidden_layer: {fingerprint(MARKERS['hidden_layer_path'])} not painted"


def test_hidden_layer_removed_keeps_both_layers_and_nothing_in_the_one_that_is_off(made: Files) -> None:
    inside, declared = layer_steps(made["hidden_layer_removed"])
    with pikepdf.open(io.BytesIO(made["hidden_layer_removed"])) as pdf:
        painted = [operator for _, operator in operations(pdf.pages[0]) if operator in PAINTING]

    assert declared
    assert inside == []
    # The head and what the layer that is on shows: a rule that only sees a layer is too strict.
    assert painted == ["Tj", "f"]


# -- cases.json and the script -----------------------------------------------------------------


def told_markers(text: str) -> list[str]:
    """The slots whose marker a published text carries, and 'canary' for the start all of them share."""
    blob = text.encode("utf-8")
    found = [slot for slot, value in MARKERS.items() if spelled(blob, value)]
    return found + (["canary"] if spelled(blob, CANARY) else [])


def test_the_published_table_says_where_every_marker_stands_and_never_which_it_is(tmp_path: Path) -> None:
    rows = builder().write_all(tmp_path)
    text = (tmp_path / "cases.json").read_text(encoding="utf-8")
    table = json.loads(text)
    told = {
        (file["name"], file["case"], place["slot"], place["place"], place["page"], place["form"], place["fingerprint"])
        for file in table["files"]
        for place in file["places"]
    }
    wanted = {
        (row.name, row.case, row.slot, row.place, row.page, row.form, fingerprint(MARKERS[row.slot]))
        for row in rows
        if row.slot
    }
    first = MARKERS["visible_first"]
    forged = [text.replace(fingerprint(first), value, 1) for value in (first, first.encode().hex(), CANARY)]
    caught = [told_markers(one) for one in forged]
    clean = told_markers(text)
    complete = {place[2] for place in told} == set(MARKERS)

    assert [file["name"] for file in table["files"]] == [case.name for case in builder().PDF_CASES]
    assert told == wanted
    assert complete
    assert clean == []
    # Self test: the marker itself, its hex form and the canary alone are each seen.
    assert caught == [["visible_first", "canary"], ["visible_first", "canary"], ["canary"]]


def test_the_place_words_are_the_ones_of_the_contract(made: Files) -> None:
    words = {
        "page_text",
        "metadata",
        "xmp",
        "attachment",
        "old_revision",
        "annotation",
        "form_value",
        "outline",
        "page_label",
        "named_destination",
        "image_pixels",
        "image_hidden",
        "orphan_stream",
    }
    used = {row.place for row in made.rows if row.place}

    assert used - words == set()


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
    assert {path.name for path in tmp_path.iterdir() if path.suffix != ".pdf"} == {"cases.json"}
