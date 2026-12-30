"""No server module imports an index reader or a document parser (plan 03-13, T-03-32).

The server process reads only the closed answers of the children (hints.json,
ocr-<n>.json); everything that reads a document runs in a jailed child. Two
gates with two patterns hold that:

1. Syntax tree gate: the import lines of the server files (runner/, api/,
   main.py, nc.py, companion.py) name nothing of pii_redaction_backend.index
   but index.model, and no pymupdf, fitz or lxml (nor the other parsers of
   T-02-49). Import lines inside functions and importlib.import_module or
   __import__ with a fixed name count as well. Every rule has a falsified
   source that must make the gate fire, and one falsified copy of the real
   runner.py.
2. Runtime gate: tests/probes/server_imports.py imports the server modules in
   a process of its own and reports what Python really loaded, through every
   module in between. Its positive control imports index.pdf and must then
   report PyMuPDF.

Allowed places, each with its reason (checked by grep on 16.12.2026, when the
gate was made: no server file imported anything of the index but model):

- ALLOWED_DIRECT is empty.
- ALLOWED_LOADED holds the package index and index.model, the closed word
  lists of the answers. Until plan 05-01 it named index.store and
  index.normalize too, because sandbox/profiles.py took MAX_INDEX_BYTES from
  index.store; the constant lives in config.py now, so the reason is gone and
  the server process loads no reader of the document model any more.

pypdfium2 is on the list since plan 05-01 (D-05-04, D-05-08): it renders and
reads foreign files with a prebuilt binary, so it belongs in a jailed child of
the leak checker only. Its wheel brings four top level packages, and all four
are listed: pypdfium2_raw is the binding, pypdfium2_cli opens files on its own,
pypdfium2_cfg holds settings. A test compares the list with the installed
distributions, so a fifth one is seen (plan 05-02).
"""

import ast
import json
import runpy
import subprocess
import sys
from collections.abc import Iterable
from importlib.metadata import packages_distributions
from pathlib import Path
from typing import Final

import pytest

from tests.conftest import BACKEND_ROOT

PACKAGE: Final = BACKEND_ROOT / "src" / "pii_redaction_backend"
SERVER_FILES: Final = (
    *sorted((PACKAGE / "runner").glob("*.py")),
    *sorted((PACKAGE / "api").glob("*.py")),
    PACKAGE / "main.py",
    PACKAGE / "nc.py",
    PACKAGE / "companion.py",
)
INDEX_PACKAGE: Final = "pii_redaction_backend.index"
INDEX_MODEL: Final = "pii_redaction_backend.index.model"
# What reads a document: never in the server process (T-02-49 lists the same roots).
PARSER_ROOTS: Final = frozenset(
    {"pymupdf", "fitz", "lxml", "pikepdf", "pypdf", "pdfminer", "docx", "odf"}
    # Every top level package of the pypdfium2 wheel (plan 05-02).
    | {"pypdfium2", "pypdfium2_cfg", "pypdfium2_cli", "pypdfium2_raw"}
)
# file name -> imported names allowed although the rules forbid them, each with its reason above.
ALLOWED_DIRECT: Final[dict[str, frozenset[str]]] = {}
ALLOWED_LOADED: Final = frozenset({INDEX_PACKAGE, INDEX_MODEL})
PROBE: Final = Path(__file__).with_name("probes") / "server_imports.py"
PROBE_TIMEOUT_S: Final = 120


def _names(tree: ast.AST) -> list[str]:
    """Every module a source names in an import, with the imported names of a from-import."""
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            # A relative import cannot be checked by name: it counts as a finding of its own.
            module = node.module or ""
            if node.level:
                names.append(f"relative:{'.' * node.level}{module}")
                continue
            # The imported names with their module: "from pii_redaction_backend.index import
            # model" is index.model, "from pii_redaction_backend import index" the package.
            names += [f"{module}.{alias.name}" for alias in node.names]
        elif isinstance(node, ast.Call):
            func = node.func
            called = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
            if called in {"import_module", "__import__"} and node.args:
                first = node.args[0]
                names.append(
                    first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else "dynamic:?"
                )
    return names


def forbidden(name: str) -> bool:
    """A name the server may not import."""
    if name.startswith(("relative:", "dynamic:")):
        return True
    if name.split(".")[0] in PARSER_ROOTS:
        return True
    if name == INDEX_PACKAGE:
        # A plain "import pii_redaction_backend.index" or the package from pii_redaction_backend.
        return True
    if name.startswith(INDEX_PACKAGE + "."):
        return not (name == INDEX_MODEL or name.startswith(INDEX_MODEL + "."))
    return False


def findings(source: str) -> list[str]:
    """The forbidden names one source imports, in order."""
    names = _names(ast.parse(source))
    return list(dict.fromkeys(name for name in names if forbidden(name)))


def offenders(sources: Iterable[tuple[str, str]]) -> list[str]:
    """file: name for every forbidden import of the given (file name, source) pairs, less the allowed ones."""
    return [
        f"{name}: {found}"
        for name, source in sources
        for found in findings(source)
        if found not in ALLOWED_DIRECT.get(name, frozenset())
    ]


def _server_sources() -> list[tuple[str, str]]:
    return [(str(path.relative_to(PACKAGE)), path.read_text(encoding="utf-8")) for path in SERVER_FILES]


# -- gate 1: the import lines -------------------------------------------------------------


def test_no_server_file_imports_an_index_reader_or_a_parser() -> None:
    sources = _server_sources()
    names = {path.name for path in SERVER_FILES}

    # Positive control of the file set: the files the plan names are there.
    assert {"runner.py", "main.py", "nc.py", "companion.py", "pages.py", "status.py", "output.py"} <= names
    assert offenders(sources) == []
    assert ALLOWED_DIRECT == {}


def test_the_scanner_sees_the_imports_the_server_files_have() -> None:
    # Positive control: the scan is not empty by accident. nc.py and runner.py
    # import index.model since 03-13, the runner imports the child module.
    by_file = {name: _names(ast.parse(source)) for name, source in _server_sources()}
    assert f"{INDEX_MODEL}.Hint" in by_file["nc.py"]
    assert f"{INDEX_MODEL}.Hint" in by_file[str(Path("runner") / "runner.py")]
    assert "pii_redaction_backend.workers.child" in by_file[str(Path("runner") / "runner.py")]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("from pii_redaction_backend.index.store import load\n", "pii_redaction_backend.index.store.load"),
        ("import pymupdf\n", "pymupdf"),
        ("import fitz\n", "fitz"),
        ("from lxml import etree\n", "lxml.etree"),
        ("import lxml.etree\n", "lxml.etree"),
        ("import pikepdf\n", "pikepdf"),
        ("import pypdfium2\n", "pypdfium2"),
        ("import pypdfium2 as pdfium\n", "pypdfium2"),
        ("from pypdfium2 import raw\n", "pypdfium2.raw"),
        ("import pypdfium2_raw\n", "pypdfium2_raw"),
        ("import pypdfium2_cfg\n", "pypdfium2_cfg"),
        ("from pypdfium2_cli import __main__\n", "pypdfium2_cli.__main__"),
        ("def later():\n    from pypdfium2 import PdfDocument\n", "pypdfium2.PdfDocument"),
        ("from pii_redaction_backend.index import store\n", "pii_redaction_backend.index.store"),
        ("from pii_redaction_backend import index\n", "pii_redaction_backend.index"),
        ("import pii_redaction_backend.index.pdf\n", "pii_redaction_backend.index.pdf"),
        ("import pii_redaction_backend.index\n", "pii_redaction_backend.index"),
        ("def later():\n    import pymupdf\n", "pymupdf"),
        (
            "import importlib\nimportlib.import_module('pii_redaction_backend.index.pdf')\n",
            "pii_redaction_backend.index.pdf",
        ),
        ("__import__('fitz')\n", "fitz"),
        ("import importlib\nimportlib.import_module(name)\n", "dynamic:?"),
        ("from ..index import store\n", "relative:..index"),
    ],
)
def test_the_gate_fires_on_a_falsified_source(source: str, expected: str) -> None:
    assert expected in findings(source)


@pytest.mark.parametrize(
    "source",
    [
        "from pii_redaction_backend.index.model import Hint, HintType\n",
        "from pii_redaction_backend.index import model\n",
        "import pii_redaction_backend.index.model\n",
        "text = 'import pymupdf'\n# from pii_redaction_backend.index.store import load\n",
        "from pii_redaction_backend.workers import child\n",
        "import json\n",
    ],
)
def test_the_gate_lets_model_strings_and_comments_through(source: str) -> None:
    assert findings(source) == []


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("from pii_redaction_backend.index.store import load", "pii_redaction_backend.index.store.load"),
        ("import pymupdf", "pymupdf"),
        ("import pypdfium2", "pypdfium2"),
    ],
)
def test_the_gate_fires_on_a_falsified_copy_of_the_real_runner(line: str, expected: str) -> None:
    runner_name = str(Path("runner") / "runner.py")
    sources = dict(_server_sources())
    falsified = [(name, source + f"\n{line}\n" if name == runner_name else source) for name, source in sources.items()]

    assert offenders(falsified) == [f"{runner_name}: {expected}"]
    # Positive control: the copy without the line is clean.
    assert offenders(sources.items()) == []


# -- gate 2: what the server process really loads ------------------------------------------


def _probe(tmp_path: Path, *extra: str) -> dict[str, list[str]]:
    out = tmp_path / "imports.json"
    result = subprocess.run(  # noqa: S603 - a fixed interpreter and a script of this repository
        [sys.executable, "-I", str(PROBE), str(out), *extra],
        check=False,
        timeout=PROBE_TIMEOUT_S,
        capture_output=True,
    )
    assert result.returncode == 0, result.returncode

    return json.loads(out.read_text(encoding="utf-8"))


def test_the_server_process_loads_no_parser_and_of_the_index_only_the_allowed_modules(tmp_path: Path) -> None:
    answer = _probe(tmp_path)

    assert answer["parsers"] == []
    assert set(answer["index"]) <= ALLOWED_LOADED
    assert INDEX_MODEL in answer["index"], "the runner and nc import index.model"


def test_both_gates_look_for_the_same_parsers() -> None:
    # The probe runs isolated and cannot import this file, so it carries a list of its own.
    assert runpy.run_path(str(PROBE))["PARSER_ROOTS"] == PARSER_ROOTS


@pytest.mark.parametrize("distribution", ["pypdf", "pdfminer.six", "pypdfium2"])
def test_the_list_names_every_top_level_package_of_a_checker_parser(distribution: str) -> None:
    # Read from what is installed, not from this file: a wheel that brings a
    # further top level package would otherwise open a way past the gate.
    brought = {name for name, owners in packages_distributions().items() if distribution in owners}

    assert brought, f"{distribution} is not installed"
    assert brought - PARSER_ROOTS == set()


def test_the_import_probe_sees_pdfium_when_it_is_loaded(tmp_path: Path) -> None:
    # Positive control with the real package: the binding and the settings come along.
    answer = _probe(tmp_path, "pypdfium2")

    assert {"pypdfium2", "pypdfium2_cfg", "pypdfium2_raw"} <= set(answer["parsers"])


def test_the_import_probe_sees_a_parser_when_one_is_loaded(tmp_path: Path) -> None:
    # Positive control: one module of a child pulls PyMuPDF in, and the probe must say so.
    answer = _probe(tmp_path, "pii_redaction_backend.index.pdf")

    assert "pymupdf" in answer["parsers"]
    assert "pii_redaction_backend.index.pdf" in answer["index"]
    assert not set(answer["index"]) <= ALLOWED_LOADED
