"""Test-only probe of plan 03-13: which document readers the server process holds.

    python -I server_imports.py <out.json> [module]

The probe imports what the server process imports (main with its FastAPI
app, the api routes, the runner, nc and companion), then the one optional
module, the positive control of tests/test_server_boundary.py, and writes
the modules in sys.modules that read documents or belong to
pii_redaction_backend.index, sorted, as {"parsers": [...], "index": [...]}.

This is the second pattern beside the syntax tree gate: it sees what Python
really loaded, through every module in between (sandbox/profiles.py
included), where the gate sees only the import lines of the server files.
A process of its own, because the test process has long loaded PyMuPDF.

zipfile is not on the list: the standard library itself loads it
(importlib.metadata), the server never opens a user file with it, and the
syntax tree gate of tests/test_runner.py keeps it out of the runner.

The answer is written as <out.json>.tmp and renamed, so a half answer is
never read. Exit 2 on wrong arguments, otherwise 0.
"""

import importlib
import json
import os
import sys
from pathlib import Path

SERVER_MODULES = (
    "pii_redaction_backend.main",
    "pii_redaction_backend.api.output",
    "pii_redaction_backend.api.pages",
    "pii_redaction_backend.api.status",
    "pii_redaction_backend.runner.runner",
    "pii_redaction_backend.nc",
    "pii_redaction_backend.companion",
)
# The same list as in tests/test_server_boundary.py, which compares the two.
PARSER_ROOTS = frozenset(
    {"pymupdf", "fitz", "lxml", "pikepdf", "pypdf", "pdfminer", "docx", "odf"}
    # Every top level package of the pypdfium2 wheel (plan 05-02).
    | {"pypdfium2", "pypdfium2_cfg", "pypdfium2_cli", "pypdfium2_raw"}
)
INDEX_PACKAGE = "pii_redaction_backend.index"


def main(argv: list[str]) -> int:
    if len(argv) not in {1, 2}:
        return 2
    out = Path(argv[0])
    for name in (*SERVER_MODULES, *argv[1:]):
        importlib.import_module(name)
    loaded = sorted(sys.modules)
    answer = {
        "parsers": sorted({name.split(".")[0] for name in loaded if name.split(".")[0] in PARSER_ROOTS}),
        "index": [name for name in loaded if name == INDEX_PACKAGE or name.startswith(INDEX_PACKAGE + ".")],
    }
    temp = out.with_name(out.name + ".tmp")
    temp.write_text(json.dumps(answer), encoding="utf-8")
    os.replace(temp, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
