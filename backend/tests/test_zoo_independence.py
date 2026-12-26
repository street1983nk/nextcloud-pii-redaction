"""The zoo never measures with the library it later judges (plan 04-07, T-04-19).

pikepdf is the Python binding of libqpdf and PyMuPDF is the engine that will do
the redaction: a zoo file read with one of them proves that the library can read
itself and nothing else (pitfall 1, the Gegenprobe rule of the owner). A proof
channel that imported a module of the product would be worse still, because the
later leak checker is exactly that code.

The gate is an AST run over the producer and harness folders of this phase and
over the zoo test modules, in every shape an import can take: ``import x``,
``import x as y``, ``from x.y import z``, ``importlib.import_module("x")`` and
``__import__("x")``. A text search would be fooled by a mention in a docstring
and would flag this very file, which names all three on purpose; the AST run
judges statements. Two self tests hold it: one over forged sources, one over a
real file of the tree with an import inserted into its text (never into the
tree), so a gate that simply returns an empty list is red.

The folders are named here, not found: ci/eval and ci/annotate are written by
later plans of this phase, and a folder that is not there yet is reported as
absent instead of quietly skipped, so the gate cannot shrink to nothing.

Since plan 04-13 the lock runs in both directions, because the measuring side of
level E2 (ci/eval/e2_scan.py) decides for every file whether it still leaks:

    this way round   no module of the measuring side imports the product or a
                     library it later judges (the tests above).
    the other way    no module under backend/src imports e2_scan or any other
                     module of ci/eval and ci/zoo, by name or by loading its
                     file over a path.

**Duty of phase 5 (LEAK-01):** the independent leak checker is built there, in
the product, and it may not import e2_scan either. That direction cannot be
locked here, because the checker does not exist yet: LEAK-01 has to set the same
AST run over its own module, and until it does, the gate below only holds that
no product module of today reaches into the measuring side. A checker that
shared one line with e2_scan would make the cross check of both verdicts
worthless (pitfall 1, the Gegenprobe rule of the owner).
"""

import ast
from collections.abc import Sequence
from pathlib import Path

import pytest

from tests.conftest import BACKEND_ROOT, REPO_ROOT

# What no producer, no channel and no harness of this phase may import.
FORBIDDEN_MODULES = ("pymupdf", "fitz", "pikepdf")
PRODUCT = "pii_redaction_backend"
# The folders of the phase, named and not discovered (see the docstring).
FOLDERS = ("zoo", "eval", "corpus", "annotate")
# The harness modules of the zoo under backend/tests.
TEST_GLOBS = ("zoo_markers.py", "zoo_engine.py", "test_zoo_*.py")
PROOF = REPO_ROOT / "ci" / "zoo" / "proof.py"
E2_SCAN = REPO_ROOT / "ci" / "eval" / "e2_scan.py"
THIS_FILE = Path(__file__)
# The folders of the measuring side that the product may never reach into; their
# module names are read from the folders, so a module a later plan adds is locked
# as well without a second list to keep.
MEASURING_FOLDERS = ("eval", "zoo")
PRODUCT_ROOT = BACKEND_ROOT / "src" / PRODUCT
# The requirement that owns the other direction; it stands in the gate and in the
# head of e2_scan.py, so the duty is readable where the lock is.
PHASE_FIVE = "LEAK-01"


def forbidden_imports(source: str) -> list[str]:
    """Every forbidden module an import statement or an import call names, in the order of the file."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        for name in _imported(node):
            root = name.split(".")[0]
            if root in FORBIDDEN_MODULES or root == PRODUCT:
                found.append(root)
    return found


def _imported(node: ast.AST) -> list[str]:
    """The module names one node imports; an empty list for everything else."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        return [node.module] if node.module else []
    if isinstance(node, ast.Call) and _is_import_call(node.func) and node.args:
        first = node.args[0]
        return [first.value] if isinstance(first, ast.Constant) and isinstance(first.value, str) else []
    return []


def _is_import_call(func: ast.expr) -> bool:
    if isinstance(func, ast.Name):
        return func.id == "__import__"
    return isinstance(func, ast.Attribute) and func.attr == "import_module"


def watched_files() -> list[Path]:
    """Every file the gate judges: the folders of the phase and the zoo harness."""
    files: list[Path] = []
    for folder in FOLDERS:
        files.extend(sorted((REPO_ROOT / "ci" / folder).glob("*.py")))
    for pattern in TEST_GLOBS:
        files.extend(sorted((BACKEND_ROOT / "tests").glob(pattern)))
    return files


def absent_folders() -> list[str]:
    return [folder for folder in FOLDERS if not (REPO_ROOT / "ci" / folder).is_dir()]


def measuring_modules() -> tuple[str, ...]:
    """The module names of the measuring side, read from its folders and never listed here."""
    names = {path.stem for folder in MEASURING_FOLDERS for path in (REPO_ROOT / "ci" / folder).glob("*.py")}
    return tuple(sorted(names))


def measuring_imports(source: str, names: Sequence[str]) -> list[str]:
    """Every module of the measuring side an import statement or an import call names."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        for imported in _imported(node):
            root = imported.split(".")[0]
            if root in names:
                found.append(root)
    return found


def measuring_paths(source: str, names: Sequence[str]) -> list[int]:
    """Lines whose string points at a file of the measuring side: a load over a path.

    An import statement is not the only way in. ci/eval/report.py and
    ci/zoo/build_ci.py both load their sibling through
    importlib.util.spec_from_file_location, and a product module could do the
    same, so the gate judges the strings of the tree as well as its imports.
    """
    wanted = tuple(f"{name}.py" for name in names)
    found: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        flat = node.value.replace("\\", "/")
        if flat.endswith(wanted) or "ci/eval" in flat or "ci/zoo" in flat:
            found.append(node.lineno)
    return found


def product_files() -> list[Path]:
    """Every module of the product; the gate judges the whole package and not a named few."""
    return sorted(PRODUCT_ROOT.rglob("*.py"))


def test_the_gate_judges_the_channel_module_and_the_zoo_harness() -> None:
    watched = {path.name for path in watched_files()}

    # Without this the gate could pass over an empty set and prove nothing.
    assert PROOF.is_file()
    assert E2_SCAN.is_file()
    assert {"proof.py", "e2_scan.py"} <= watched
    assert {
        "zoo_markers.py",
        "test_zoo_class_proof.py",
        "test_zoo_independence.py",
        "test_zoo_positive_controls.py",
    } <= watched


def test_no_watched_file_imports_a_judging_library_or_the_product() -> None:
    offences = {
        str(path.relative_to(REPO_ROOT)): forbidden_imports(path.read_text(encoding="utf-8"))
        for path in watched_files()
    }

    assert {name: found for name, found in offences.items() if found} == {}


def test_the_gate_knows_every_shape_of_an_import() -> None:
    assert forbidden_imports("import pymupdf\n") == ["pymupdf"]
    assert forbidden_imports("import fitz as pdf\n") == ["fitz"]
    assert forbidden_imports("import pikepdf.objects\n") == ["pikepdf"]
    assert forbidden_imports("from pymupdf.utils import get_text\n") == ["pymupdf"]
    assert forbidden_imports(f"from {PRODUCT}.intake.limits import MIB\n") == [PRODUCT]
    assert forbidden_imports(f"import {PRODUCT}\n") == [PRODUCT]
    assert forbidden_imports("import importlib\nimportlib.import_module('pikepdf')\n") == ["pikepdf"]
    assert forbidden_imports("__import__('fitz')\n") == ["fitz"]
    # A mention is no import: this very file names all four in its text.
    assert forbidden_imports("import zlib\nNAME = 'pikepdf'\n# import pymupdf\n") == []
    assert forbidden_imports("from tests.zoo_markers import marker\n") == []


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("import pymupdf\n", "pymupdf"),
        ("import pikepdf\n", "pikepdf"),
        (f"from {PRODUCT}.leakcheck import check\n", PRODUCT),
    ],
)
def test_an_inserted_import_turns_the_gate_red_on_a_real_file(line: str, expected: str) -> None:
    source = PROOF.read_text(encoding="utf-8")

    clean = forbidden_imports(source)
    forged = forbidden_imports(line + source)

    assert clean == []
    assert forged == [expected]


def test_the_other_direction_is_locked_too_no_product_module_reaches_into_the_measuring_side() -> None:
    names = measuring_modules()
    files = product_files()

    offences = {
        str(path.relative_to(REPO_ROOT)): measuring_imports(path.read_text(encoding="utf-8"), names)
        + [f"line {number}" for number in measuring_paths(path.read_text(encoding="utf-8"), names)]
        for path in files
    }

    # Without these the gate could pass over an empty tree and prove nothing.
    assert len(files) > 20, len(files)
    assert {"e2_scan", "proof", "match"} <= set(names), names
    assert {name: found for name, found in offences.items() if found} == {}


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("import e2_scan\n", ["e2_scan"]),
        ("from e2_scan import scan\n", ["e2_scan"]),
        ("import proof as channels\n", ["proof"]),
        ("import importlib\nimportlib.import_module('e2_scan')\n", ["e2_scan"]),
        ("__import__('match')\n", ["match"]),
    ],
)
def test_the_other_direction_fires_on_an_inserted_import_in_a_real_product_module(
    line: str, expected: list[str]
) -> None:
    source = (PRODUCT_ROOT / "config.py").read_text(encoding="utf-8")
    names = measuring_modules()

    clean = measuring_imports(source, names)
    forged = measuring_imports(line + source, names)

    assert clean == []
    assert forged == expected


def test_the_other_direction_fires_on_a_load_over_a_path_as_well() -> None:
    source = (PRODUCT_ROOT / "config.py").read_text(encoding="utf-8")
    names = measuring_modules()
    forged = 'SCAN = "/app/ci/eval/e2_scan.py"\n'

    clean = measuring_paths(source, names)
    found = measuring_paths(forged + source, names)
    # A mention that is no path stays quiet: the gate judges strings that point at a file.
    quiet = measuring_paths('NOTE = "the measuring side is ci eval e2 scan"\n', names)

    assert clean == []
    assert found == [1]
    assert quiet == []


def test_the_lock_names_the_duty_of_phase_five_where_the_lock_stands() -> None:
    gate = THIS_FILE.read_text(encoding="utf-8")
    measuring = E2_SCAN.read_text(encoding="utf-8")

    # The note is not decoration: LEAK-01 has to set this run up in the product,
    # and a reader of either side has to find that duty without the plan at hand.
    assert PHASE_FIVE in gate
    assert PHASE_FIVE in measuring
    assert "phase 5" in measuring


def test_a_folder_of_a_later_plan_is_named_absent_and_never_silently_dropped() -> None:
    absent = absent_folders()

    # ci/zoo and ci/corpus stand (plans 04-02 and 04-05); the rest may still be missing.
    assert "zoo" not in absent
    assert "corpus" not in absent
    assert set(absent) <= {"eval", "annotate"}
