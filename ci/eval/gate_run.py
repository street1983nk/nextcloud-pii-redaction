"""Der Gate-Lauf ueber den versiegelten Holdout (Plan 04-19, Weg A von O-04-01).

usage: python -I ci/eval/gate_run.py --archive PATH --json PATH --register-line PATH
                                     --reason TEXT [--commit SHA] [--created MOMENT]

Der Lauf gehoert in den Job der Umgebung mit Pflichtfreigabe (gate.yml); nur dort
liegt der Schluessel des Tresors, und append_opening_record liest Commit und
Lauf-URL aus der Umgebung des Runners. Die Reihenfolge ist der Vertrag des
Tresors (ci/eval/holdout.py), und dieses Modul haelt sie sichtbar ein:

    1. Archivhash pruefen: der sha256 des Archivs gegen die Festlegung in
       ci/eval/holdout.sha256, noch einmal ausdruecklich, obwohl open_sealed ihn
       ohnehin zuerst wiegt.
    2. Oeffnen: key_from_environment() und open_sealed(); genau eine Zeile geht an
       das Oeffnungsregister, und ihre Abschrift geht als Artefakt hinaus, damit
       der Owner sie in den Baum uebernehmen kann (der Job hat nur contents: read).
    3. Messreihe mit Positivkontrolle: die beiden E1-Laeufe des Grundlaufs (Plan
       04-22) ueber den geoeffneten Holdout, mit derselben Kontrolle, denselben
       Toren und demselben Teil-Raster (part=holdout aus sampling.json).
    4. Bericht in Aggregatform: corpus_level und Besetzung je Achse, nie eine
       einzelne Spanne, nie ein Dokumenttext, nie ein Dateiname; das Ausgabe-Tor
       des Tresors laeuft innerhalb der Messreihe.

Der Klartext des Archivs lebt nur in einem Temporaerverzeichnis des Runners und
wird mit dem Lauf weggeraeumt; kein entpacktes Dokument und kein Gold-Wert wird
geschrieben, hochgeladen oder protokolliert.

Exit 2, wenn die Positivkontrolle nicht besteht oder Festlegung, Schluessel oder
Archiv nicht tragen; exit 3, wenn eine Pruefung der Messreihe rot ist; exit 1
fuer falsche Argumente. Der Bericht wird nur bei Gruen geschrieben; die
Registerzeile steht, sobald die Oeffnung geschah, und bleibt auch bei Rot.
"""

import argparse
import functools
import importlib.util
import io
import json
import os
import sys
import tarfile
import tempfile
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Final

EVAL_DIR: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = EVAL_DIR.parents[1]
ARCHIVE_MANIFEST: Final = "manifest.json"
ARCHIVE_GOLD: Final = "gold.jsonl"
DOCUMENTS: Final = "documents"
PART: Final = "holdout"
ABOUT: Final = (
    "Der Gate-Lauf ueber den versiegelten Holdout (Plan 04-19): beide E1-Laeufe des "
    "Grundlaufs mit Positivkontrolle, je Zahl die Messebene, die Besetzung n, das "
    "Wilson-Intervall und der Zustand. Nur Aggregate: keine Gold-Werte, keine "
    "Dokumenttexte, keine Dateinamen (Ausgabe-Tor aus Plan 04-06)."
)


class GateError(ValueError):
    """Alles, was den Lauf beendet, bevor eine Zahl entsteht."""


def _module(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"ci_{path.parent.name}_{path.stem}", path)
    if spec is None or spec.loader is None:
        msg = f"ci/{path.parent.name}/{path.name} kann nicht geladen werden"
        raise GateError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def vault() -> ModuleType:
    return _module(EVAL_DIR.joinpath("holdout.py"))


@functools.cache
def baseline() -> ModuleType:
    return _module(EVAL_DIR.joinpath("run_baseline.py"))


def say(line: str) -> None:
    print(line, flush=True)


# -- das Archiv: entpacken ohne Pfadtricks --------------------------------------------------------


def unpack(plain: bytes, target: Path) -> None:
    """Das tar der Versiegelung in ein Temporaerverzeichnis, jeder Name geprueft."""
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive.getmembers():
            name = member.name
            if not member.isfile() or name.startswith(("/", "\\")) or ".." in Path(name).parts:
                raise GateError("das Archiv traegt einen Eintrag, der kein einfacher Dateiname ist")
            held = archive.extractfile(member)
            if held is None:
                raise GateError("ein Archiveintrag laesst sich nicht lesen")
            out = target.joinpath(*Path(name).parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(held.read())


def corpus_of(folder: Path) -> dict[str, Any]:
    """Der geoeffnete Holdout in der Gestalt, die der Grundlauf misst (wie local_corpus)."""
    manifest = json.loads(folder.joinpath(ARCHIVE_MANIFEST).read_text(encoding="utf-8"))
    rows: dict[str, dict[str, Any]] = {}
    for row in manifest["files"]:
        if row["part"] != PART:
            raise GateError("das Archiv traegt eine Zeile, die nicht zum Holdout gehoert")
        rows[str(row["doc_id"])] = {
            "name": str(row["name"]),
            "doc_id": str(row["doc_id"]),
            "language": row["language"],
            "format": row["format"],
            "doctype": row["doctype"],
            "gold_spans": int(row["gold_spans"]),
            "gold": [],
            "traps": [],
        }
    with folder.joinpath(ARCHIVE_GOLD).open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            mark = json.loads(line)
            row = rows.get(str(mark["doc_id"]))
            if row is None:
                raise GateError("eine Goldzeile des Archivs gehoert zu keinem seiner Dokumente")
            if mark["type"] == "gold":
                row["gold"].append({key: mark[key] for key in ("start", "end", "text", "category", "origin")})
            elif mark["type"] == "zone":
                row["traps"].append({key: mark[key] for key in ("start", "end", "target", "trap")})
    files = [rows[doc_id] for doc_id in sorted(rows)]
    return {
        "documents": len(files),
        "gold_spans": sum(len(row["gold"]) for row in files),
        "blocked_cells": {},
        "files": files,
    }


# -- der Lauf -------------------------------------------------------------------------------------


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Der Gate-Lauf ueber den versiegelten Holdout (Plan 04-19).")
    parser.add_argument("--archive", type=Path, required=True, help="das versiegelte Archiv")
    parser.add_argument("--json", type=Path, required=True, help="wohin der Aggregat-Bericht geht")
    parser.add_argument("--register-line", type=Path, required=True, help="Abschrift der neuen Registerzeile")
    parser.add_argument("--reason", required=True, help="warum der Holdout geoeffnet wird; geht ins Register")
    parser.add_argument("--commit", default="", help="der gemessene Stand; leer heisst GITHUB_SHA")
    parser.add_argument("--created", default="", help="der Moment des Laufs, in UTC")
    return parser.parse_args(list(argv))


def main(argv: Sequence[str]) -> int:
    options = arguments(argv)
    started = time.monotonic()
    module = vault()
    runner = baseline()
    try:
        pinned = module.pinned_digest()
        blob = options.archive.read_bytes()
        weighed = module.digest(blob)
        say(f"GATE-ARCHIVE bytes={len(blob)} sha256={weighed} pinned={'ok' if weighed == pinned else 'differs'}")
        key = module.key_from_environment()
        register: Path = module.OPENINGS_FILE
        before = register.read_text(encoding="utf-8") if register.is_file() else ""
        plain = module.open_sealed(
            blob,
            key,
            None,
            options.reason,
            commit=options.commit or None,
        )
        after = register.read_text(encoding="utf-8")
        grown = [line for line in after[len(before) :].splitlines() if line.strip()]
        if not module.has_only_grown(before, after) or len(grown) != 1:
            msg = "die Oeffnung hat das Register nicht um genau eine Zeile wachsen lassen"
            raise GateError(msg)
        options.register_line.parent.mkdir(parents=True, exist_ok=True)
        options.register_line.write_text(f"{grown[0]}\n", encoding="utf-8", newline="\n")
        say(f"GATE-REGISTER grown=1 lines={len([line for line in after.splitlines() if line.strip()])}")

        created = options.created or datetime.now(UTC).strftime(runner.report().MOMENT)
        commit = options.commit or os.environ.get("GITHUB_SHA", "")
        with tempfile.TemporaryDirectory(prefix="holdout-gate-") as opened_dir:
            opened = Path(opened_dir)
            unpack(plain, opened)
            manifest = corpus_of(opened)
            inputs = {
                **runner.digests_of(opened.joinpath(ARCHIVE_MANIFEST)),
                "holdout_archive_sealed": pinned,
            }
            body, red, code = runner.run_over(
                manifest=manifest,
                folder=opened.joinpath(DOCUMENTS),
                created=created,
                commit=commit,
                inputs=inputs,
                part=PART,
                with_e2=False,
            )
        for finding in red:
            say(f"GATE-CHECK-FAILED {finding}")
        if code != 0:
            return code
        artifact = {"about": ABOUT, "plan": "04-19", "created": created, "commit": commit, "runs": {PART: body}}
        options.json.parent.mkdir(parents=True, exist_ok=True)
        options.json.write_text(json.dumps(artifact, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        ms = int((time.monotonic() - started) * 1000)
        say(f"GATE-TOTAL documents={manifest['documents']} spans={manifest['gold_spans']} ms={ms}")
    except (GateError, runner.BaselineError, OSError, KeyError, ValueError) as error:
        say(f"GATE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2
    except RuntimeError as error:
        # HoldoutError des Tresors erbt von RuntimeError; seine Meldungen tragen nie Material.
        say(f"GATE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
