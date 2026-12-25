"""Das Manifest der grossen Korpora, die nur lokal liegen (Plan 04-16).

usage: python -I ci/corpus/local_manifest.py [testsetdir] [--holdout-from DIR]

Der volle Testsatz (Plaene 04-09 und 04-12) liegt ausserhalb des Baums und bleibt
dort: 380 Dokumente mit 39,5 MB sprengen jedes Budget, und ihr Goldstandard
gehoert ohnehin nicht ins Repository. Nachvollziehbar wird er trotzdem, und zwar
hierueber: ci/corpus/local_manifest.json nennt je Dokument seinen Pfad RELATIV zum
lokalen Verzeichnis, sha256, Groesse, Schicht und die ZAHL der Gold-Spannen, dazu
die beiden Pflichtfelder public und personal_data.

**Die beiden Pflichtfelder sind kein Beiwerk.** Das Tor in Plan 04-17 liest genau
public und personal_data, bevor ein Dokument an eine fremde API geht. Ein
fehlendes Feld muss dort ein Abbruch sein und darf nie als none durchgehen, also
steht hier je Zeile beides, und backend/tests/test_ci_corpus_budget.py laesst eine
Zeile ohne eines der beiden rot werden.

**Gemessen, nicht abgeschrieben.** sha256 und Groesse werden aus den Dateien
selbst gelesen, nicht aus ci/corpus/testset_manifest.json uebernommen; das
Manifest des Erzeugers dient nur als Quelle der Rechtslage und der Zaehlungen,
und jede Abweichung zwischen beiden bricht diesen Lauf ab (exit 2). Ein Manifest,
das Hashes abschreibt, belegt nichts ueber die Dateien auf dieser Platte.

**Was NICHT darin steht:** kein Gold-Wert, kein Textstueck, keine Datei. Die
Gold-Zaehlung je Kategorie ist eine Zahl und bleibt eine Zahl (T-04-24).

**Grenze dieser Fassung, offen benannt:** das Manifest des Erzeugers haelt keine
Werkzeugversion fest. Diese Datei misst deshalb die Versionen, die auf DIESEM
Rechner liegen, und schreibt dazu den Tag, an dem sie gemessen wurden, sowie das
aus den Dateien gelesene Erzeugungsdatum. Wer den Satz nachbaut, prueft beides
gegeneinander; als Beleg, dass genau diese Versionen die Dateien geschrieben
haben, taugt es nicht und behauptet es auch nicht.

**Der Klartext-Ordner des Holdouts (T-04-14, Plan 04-31).** Seinen Namen und die Namen
seiner Golddateien kennt nur der Tresor (ci/eval/holdout.py). Dieses Werkzeug holt den Ordner
einmal je Lauf ueber plain_folder() des Tresors, bevor eine Datei gehasht wird; der Tresor gibt
ihn nur den drei benannten Lesern und weist jeden Ordner ab, den seine Sperrvariable nennt. Die
Pfade in local_manifest.json behalten ihre Schreibweise: der Pfad der Datei unter diesem Ordner,
relativ zum Testsatzverzeichnis und in POSIX-Form.

**Nach dem Loeschen des Klartext-Ordners (Plan 04-32).** Fehlt der Klartext-Ordner im
Testsatz, bricht der Lauf ab, bevor eine einzige Datei gehasht ist, und nennt den Weg:
erst seal_holdout.py --restore --into DIR (zwei Registerzeilen), dann dieses Werkzeug mit
--holdout-from DIR, danach DIR loeschen. Mit --holdout-from kommen die Zeilen des
Entwicklungsteils aus documents/ des Testsatzes, die Holdout-Zeilen und holdout_gold_file
aus dem Klartext-Ordner unter DIR; DIR liegt ausserhalb des Baums, und die Pfade im
Ergebnis heissen wie heute. Liegen Klartext-Ordner und --holdout-from zugleich vor, ist
das ein Fehler und keine Wahl.

Zeilen im Lauf-Log:

    LOCAL-MANIFEST-FILE path=<pfad> bytes=<n> result=<w>
    LOCAL-MANIFEST-TOTAL documents=<n> bytes=<n> spans=<n> mismatched=<n> ms=<n>

Exit 2 fuer falsche Argumente, ein fehlendes Verzeichnis, eine fehlende Datei oder
eine Abweichung zwischen Datei und Manifest des Erzeugers. Sonst 0.
"""

import argparse
import functools
import hashlib
import importlib.util
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parent.parent
VAULT: Final = HERE.parent / "eval" / "holdout.py"
TESTSET_MANIFEST: Final = HERE / "testset_manifest.json"
SAMPLING: Final = HERE / "sampling.json"
TARGET: Final = HERE / "local_manifest.json"
#: Wo die Dokumente liegen; derselbe Schalter wie im Erzeuger.
OUTDIR_ENV: Final = "PII_TESTSET_DIR"
DOCUMENTS: Final = "documents"
GOLD: Final = "gold.jsonl"
HOLDOUT: Final = "holdout"
CHUNK: Final = 1 << 20

#: Die Felder, die je Zeile aus dem Manifest des Erzeugers uebernommen werden.
CARRIED: Final = (
    "doc_id",
    "part",
    "language",
    "format",
    "doctype",
    "source_id",
    "structure_source",
    "derivative_may_be_published",
    "verbatim_share",
    "personal_data",
    "public",
    "gold_spans",
    "gold_counts",
    "origin_counts",
    "trap_counts",
)


class Refused(Exception):
    """Ein Grund, dieses Manifest nicht zu schreiben."""


@functools.cache
def vault() -> ModuleType:
    """ci/eval/holdout.py als Modul: der einzige Ort, der den Klartext-Ordner des Holdouts kennt."""
    spec = importlib.util.spec_from_file_location("local_manifest_holdout", VAULT)
    if spec is None or spec.loader is None:
        raise Refused(f"{VAULT.name} laesst sich nicht laden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def written(outdir: Path, path: Path) -> str:
    """Wie eine Datei in der Zeile heisst: relativ zum Testsatzverzeichnis, in POSIX-Form."""
    return path.relative_to(outdir).as_posix()


def digest_of(path: Path) -> tuple[str, int]:
    """sha256 und Groesse einer Datei, in Stuecken gelesen und nie ganz im Speicher."""
    running = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(CHUNK)
            if not chunk:
                break
            running.update(chunk)
            size += len(chunk)
    return (running.hexdigest(), size)


def built_on(paths: list[Path]) -> dict[str, str]:
    """Wann die Dateien entstanden sind, aus ihren Zeitstempeln gelesen.

    Es ist der Zeitstempel der Platte und nicht die Angabe des Erzeugers: das
    Manifest des Erzeugers haelt keines fest. Darum stehen hier die aelteste und
    die juengste Datei, nicht ein einzelnes Datum, das genauer aussieht als es ist.
    """
    stamps = sorted(path.stat().st_mtime for path in paths)
    if not stamps:
        return {}
    return {
        "first_file": datetime.fromtimestamp(stamps[0], UTC).isoformat(timespec="seconds"),
        "last_file": datetime.fromtimestamp(stamps[-1], UTC).isoformat(timespec="seconds"),
    }


def located(outdir: Path, plain: Path, entry: dict[str, Any]) -> tuple[Path, str]:
    """Wo eine Datei liegt und wie ihr Pfad in der Zeile heisst.

    Der Entwicklungsteil liegt in documents/, der Holdout-Klartext seit Plan 04-19 im
    Klartext-Ordner des Holdouts (plain, aus plain_folder() des Tresors). Vor der Trennung
    (ein frisch gebauter Satz) liegt auch der Holdout noch in documents/; liegt eine Datei in
    beiden Ordnern, ist das ein Fehler und keine Wahl.
    """
    name = str(entry["name"])
    mixed = outdir / DOCUMENTS / name
    separated = plain / name
    if str(entry["part"]) == HOLDOUT and separated.is_file():
        if mixed.is_file():
            raise Refused(
                f"{name} liegt in {DOCUMENTS} UND im Klartext-Ordner des Holdouts; "
                "die Trennung verlangt genau einen Ort"
            )
        return (separated, written(plain.parent, separated))
    if not mixed.is_file():
        raise Refused(
            f"{name} steht im Manifest des Erzeugers, liegt aber weder in {DOCUMENTS} "
            "noch im Klartext-Ordner des Holdouts"
        )
    return (mixed, written(outdir, mixed))


def rows(outdir: Path, plain: Path, held: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str], list[Path]]:
    """Je Dokument eine Zeile, gemessen; dazu jede abweichende Datei und wo jede Datei lag."""
    folder = outdir / DOCUMENTS
    if not folder.is_dir():
        raise Refused(f"{folder} liegt nicht; setze {OUTDIR_ENV} oder nenne das Verzeichnis als Argument")
    made: list[dict[str, Any]] = []
    different: list[str] = []
    paths: list[Path] = []
    for entry in held["files"]:
        name = str(entry["name"])
        path, line_path = located(outdir, plain, entry)
        paths.append(path)
        sha256, size = digest_of(path)
        same = sha256 == str(entry["sha256"]) and size == int(entry["bytes"])
        if not same:
            different.append(name)
        print(f"LOCAL-MANIFEST-FILE path={line_path} bytes={size} result={'ok' if same else 'differs'}")
        row: dict[str, Any] = {"path": line_path, "sha256": sha256, "bytes": size}
        for field in CARRIED:
            if field not in entry:
                raise Refused(f"{name} traegt im Manifest des Erzeugers kein {field}")
            row[field] = entry[field]
        made.append(row)
    return (made, different, paths)


def occupancy(made: list[dict[str, Any]]) -> dict[str, int]:
    """Die Istbesetzung je gezaehlter Zelle, in der Schreibweise der Schichtung (04-08)."""
    found: dict[str, int] = {}
    for row in made:
        part, language, fmt, doctype = row["part"], row["language"], row["format"], row["doctype"]
        cell = f"{part}/{language}/{fmt}" if part == "holdout" else f"{part}/{language}/{fmt}/{doctype}"
        found[cell] = found.get(cell, 0) + 1
    return dict(sorted(found.items()))


def holdout_plain(outdir: Path, holdout_from: Path | None) -> Path:
    """Der Klartext-Ordner, aus dem der Holdout gemessen wird: im Testsatz oder unter --holdout-from.

    Nur Existenz, kein Lesen; jeder Abbruch hier kommt vor dem ersten Hashen.
    """
    # Der Klartext-Ordner des Holdouts kommt nur ueber den Tresor, einmal und vor jedem Hashen.
    here = vault().plain_folder(outdir)
    if holdout_from is None:
        if not here.is_dir():
            raise Refused(
                "der Klartext-Ordner des Holdouts liegt in diesem Testsatz nicht vor; erst aus den Siegeln "
                "herstellen mit seal_holdout.py --restore --into DIR --reason 'Plan NN-NN: ...' --commit SHA, "
                "dann dieses Werkzeug mit --holdout-from DIR und DIR danach loeschen"
            )
        return here
    restored = holdout_from.expanduser().resolve()
    if restored == REPO_ROOT or REPO_ROOT in restored.parents:
        raise Refused("--holdout-from muss ausserhalb des Baums liegen; Klartext des Holdouts kommt nie in den Baum")
    if here.exists():
        raise Refused(
            "der Klartext-Ordner liegt im Testsatz UND --holdout-from ist gesetzt; das ist ein Fehler und keine Wahl"
        )
    plain = vault().plain_folder(restored)
    if not plain.is_dir():
        raise Refused("unter --holdout-from liegt kein Klartext-Ordner des Holdouts")
    return plain


def write(
    outdir: Path, target: Path = TARGET, holdout_from: Path | None = None
) -> tuple[list[dict[str, Any]], list[str]]:
    """Das Manifest schreiben und die gemessenen Zeilen zurueckgeben."""
    plain = holdout_plain(outdir, holdout_from)
    held = json.loads(TESTSET_MANIFEST.read_text(encoding="utf-8"))
    plan = json.loads(SAMPLING.read_text(encoding="utf-8"))
    made, different, paths = rows(outdir, plain, held)
    gold = outdir / GOLD
    gold_sha, gold_bytes = digest_of(gold) if gold.is_file() else ("", 0)
    plain_gold = plain / vault().PLAIN_GOLD
    plain_sha, plain_bytes = digest_of(plain_gold) if plain_gold.is_file() else ("", 0)
    document = {
        "about": (
            "Der volle Testsatz der Plaene 04-09 und 04-12, der NUR LOKAL liegt (Plan 04-16). Je "
            "Dokument stehen hier Pfad, sha256, Groesse, Schicht, Rechtslage und die ZAHL der "
            "Gold-Spannen, nie ein Gold-Wert und nie die Datei selbst. public und personal_data "
            "stehen je Zeile, weil das Tor von Plan 04-17 genau sie liest, bevor ein Dokument an "
            "eine fremde API geht. Geschrieben von ci/corpus/local_manifest.py, sha256 und Groesse "
            "aus den Dateien gemessen und nicht abgeschrieben."
        ),
        "plan": "04-16",
        "outdir_env": OUTDIR_ENV,
        "measured_on": datetime.now(UTC).date().isoformat(),
        "built_on": built_on(paths),
        "seed": int(plan["seed"]),
        "tools_measured_now": tools(),
        "tools_note": (
            "Die Versionen sind auf diesem Rechner gemessen, nachdem der Satz gebaut war; das "
            "Manifest des Erzeugers haelt keine fest. Sie belegen nicht, dass genau diese "
            "Versionen die Dateien geschrieben haben."
        ),
        "documents": len(made),
        "bytes": sum(int(row["bytes"]) for row in made),
        "gold_spans": sum(int(row["gold_spans"]) for row in made),
        "gold_file": {"path": GOLD, "sha256": gold_sha, "bytes": gold_bytes},
        # Seit Plan 04-19 liegt das Gold des Holdouts getrennt; fehlt die Datei (ein frisch
        # gebauter, noch ungetrennter Satz), steht hier ein leerer Fingerabdruck.
        "holdout_gold_file": {"path": written(plain.parent, plain_gold), "sha256": plain_sha, "bytes": plain_bytes},
        "blocked_cells": dict(sorted(dict(held.get("blocked_cells") or {}).items())),
        "occupancy": occupancy(made),
        "files": made,
    }
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, target)
    return (made, different)


def tools() -> dict[str, str]:
    """Die beiden fremden Werkzeuge dieses Rechners, ueber denselben Weg gemessen wie im CI-Korpus."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("build_ci_corpus", HERE / "build_ci_corpus.py")
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    held = module.tools()
    return dict(held) if isinstance(held, dict) else {}


def arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Das Manifest der nur lokal liegenden Korpora (Plan 04-16).")
    parser.add_argument("testsetdir", nargs="?", default="", help="das Testsatzverzeichnis ausserhalb des Baums")
    parser.add_argument(
        "--holdout-from",
        type=Path,
        default=None,
        help="ein aus den Siegeln hergestellter Ordner (seal_holdout.py --restore --into), ausserhalb des Baums",
    )
    return parser.parse_args(argv)


def main(argv: list[str], *, target: Path | None = None) -> int:
    """Der Lauf. target ist eine Naht fuer Tests; ohne sie schreibt der Lauf ci/corpus/local_manifest.json."""
    started = time.monotonic()
    try:
        held = arguments(argv)
    except SystemExit:
        return 2
    named = held.testsetdir or os.environ.get(OUTDIR_ENV, "")
    if not named:
        sys.stderr.write(f"weder ein Argument noch {OUTDIR_ENV}: wo liegt der Testsatz?\n")
        return 2
    try:
        made, different = write(Path(named).resolve(), target or TARGET, held.holdout_from)
    except Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except RuntimeError as error:
        # HoldoutError des Tresors erbt von RuntimeError (PlainReaderRefused, PlainLocked);
        # seine Meldungen tragen nie Material, nur Ort und Grund.
        sys.stderr.write(f"abgewiesen ({type(error).__name__}: {error})\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"der Lauf brach ab ({type(error).__name__})\n")
        return 2
    print(
        f"LOCAL-MANIFEST-TOTAL documents={len(made)} bytes={sum(int(row['bytes']) for row in made)} "
        f"spans={sum(int(row['gold_spans']) for row in made)} mismatched={len(different)} "
        f"ms={int((time.monotonic() - started) * 1000)}",
        flush=True,
    )
    if different:
        sys.stderr.write("diese Dateien weichen vom Manifest des Erzeugers ab:\n" + "\n".join(sorted(different)) + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
