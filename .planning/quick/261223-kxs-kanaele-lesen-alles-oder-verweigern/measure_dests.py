"""Welche Form benannter Ziele pypdf liest: Katalog-Verzeichnis /Dests, Namensbaum /Names /Dests, beide.

Aufruf: uv run python measure_dests.py <proof.py>   (aus backend/)

Baut drei Dateien mit den Rohbaustein-Primitiven von ci/make_index_fixtures.py (Phase 3,
bewusst fremder Herkunft) und misst je Datei, was reader.named_destinations nennt und was
der Kanal pdf_structure unter dem Ziel names_dests findet. Die Werte sind Prüfwerte dieses
Skripts und keine Marker der Tabelle.
"""

import importlib.util
import io
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CATALOG_VALUE = "ZOOCATDESTSENTINEL"
TREE_VALUE = "ZOOTREEDESTSENTINEL"


def files(make) -> dict[str, bytes]:
    catalog_only = make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"),
        catalog=b"/Dests 6 0 R ",
        extra=(b"<< /" + CATALOG_VALUE.encode() + b" [3 0 R /XYZ 0 800 0] >>",),
    )
    tree_only = make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"),
        catalog=b"/Names << /Dests 6 0 R >> ",
        extra=(b"<< /Names [(" + TREE_VALUE.encode() + b") [3 0 R /XYZ 0 800 0]] >>",),
    )
    both = make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"),
        catalog=b"/Dests 6 0 R /Names << /Dests 7 0 R >> ",
        extra=(
            b"<< /" + CATALOG_VALUE.encode() + b" [3 0 R /XYZ 0 800 0] >>",
            b"<< /Names [(" + TREE_VALUE.encode() + b") [3 0 R /XYZ 0 800 0]] >>",
        ),
    )
    return {"katalog": catalog_only, "baum": tree_only, "beide": both}


def main(argv: list[str]) -> int:
    proof = load(Path(argv[0]).resolve(), "measured_proof")
    make = load(REPO / "ci" / "make_index_fixtures.py", "measured_fixtures")
    from pypdf import PdfReader

    for name, blob in files(make).items():
        reader = PdfReader(io.BytesIO(blob))
        named = sorted(str(one) for one in reader.named_destinations)
        texts = proof.structure_texts(blob)
        print(f"{name}:")
        print(f"   pypdf named_destinations: {named}")
        for target, values in sorted(texts.items()):
            if "dest" in target:
                print(f"   structure_texts[{target}]: {sorted(values)}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
