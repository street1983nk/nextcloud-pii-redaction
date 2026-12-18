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
"""

import ast
from pathlib import Path

import pytest

from tests.conftest import BACKEND_ROOT, REPO_ROOT

# What no producer, no channel and no harness of this phase may import.
FORBIDDEN_MODULES = ("pymupdf", "fitz", "pikepdf")
PRODUCT = "pii_redaction_backend"
# The folders of the phase, named and not discovered (see the docstring).
FOLDERS = ("zoo", "eval", "corpus", "annotate")
# The harness modules of the zoo under backend/tests.
TEST_GLOBS = ("zoo_markers.py", "test_zoo_*.py")
PROOF = REPO_ROOT / "ci" / "zoo" / "proof.py"
THIS_FILE = Path(__file__)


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


def test_the_gate_judges_the_channel_module_and_the_zoo_harness() -> None:
    watched = {path.name for path in watched_files()}

    # Without this the gate could pass over an empty set and prove nothing.
    assert PROOF.is_file()
    assert "proof.py" in watched
    assert {"zoo_markers.py", "test_zoo_class_proof.py", "test_zoo_independence.py"} <= watched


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


def test_a_folder_of_a_later_plan_is_named_absent_and_never_silently_dropped() -> None:
    absent = absent_folders()

    # ci/zoo and ci/corpus stand (plans 04-02 and 04-05); the rest may still be missing.
    assert "zoo" not in absent
    assert "corpus" not in absent
    assert set(absent) <= {"eval", "annotate"}
