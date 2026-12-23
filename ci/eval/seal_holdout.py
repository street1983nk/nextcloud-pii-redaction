"""Ziehen, Versiegeln und Festlegen des Holdouts (Plan 04-19).

usage: python -I ci/eval/seal_holdout.py --key-file PATH [--testset PATH] [--commit SHA]

Der Holdout wurde mit dem Seed aus ci/corpus/sampling.json beim Bau des Testsatzes
gezogen (Plaene 04-09 und 04-12): jede Kennung traegt ihren Teil, und das
Erzeugermanifest haelt ihn fest. Dieses Modul legt den gezogenen Teil fest, statt
neu zu wuerfeln, und zwar in dieser Reihenfolge:

    1. Jede Holdout-Zelle (Sprache mal Format) traegt genau die Sollbesetzung aus
       sampling.json, der Holdout ist dokumentweise disjunkt zum Entwicklungsteil,
       und jede Datei stimmt mit sha256 und Groesse des Erzeugermanifests ueberein.
    2. Dokumente, Goldzeilen und Manifestzeilen des Holdouts werden zu einem
       deterministischen tar gepackt und mit dem Tresor (ci/eval/holdout.py)
       versiegelt; der sha256 des VERSIEGELTEN Archivs wird in
       ci/eval/holdout.sha256 festgeschrieben, bevor irgendeine Messung an ihm
       stattfindet.
    3. Zwei Gegenkontrollen belegen den Verschluss, statt ihn zu behaupten: ein
       gekipptes Bit scheitert am Siegel, obwohl sein Fingerabdruck nachgefuehrt
       wurde, und dasselbe Archiv scheitert an der Festlegung, bevor der Schluessel
       ueberhaupt gebraucht wird.
    4. Eine Probeoeffnung belegt, dass das Archiv vollstaendig zurueckkommt, und
       haengt genau eine Zeile an das Oeffnungsregister an.
    5. ci/eval/holdout_split.json schreibt die Kennungen und die Zellenbesetzung;
       Dokumenttyp und Namensherkunft stehen nur als Verteilung ohne Soll
       (strata.holdout_balance_only), nie ein Text und nie ein Gold-Wert.
    6. Danach wird der Entwicklungsteil getrennt abgelegt: die Holdout-Dateien
       ziehen in den Ordner holdout-plain des Testsatzverzeichnisses um, ihre
       Goldzeilen in holdout-plain/holdout-gold.jsonl, und gold.jsonl behaelt nur
       den Entwicklungsteil. Ein Werkzeug, das auf documents/ und gold.jsonl
       zeigt, sieht danach kein Holdout-Dokument mehr (T-04-52).

Der Schluessel wird NIE protokolliert und verlaesst diesen Rechner nicht:
--key-file nennt eine Datei AUSSERHALB des Baums; liegt dort keine, entstehen
32 Byte aus os.urandom und werden nur dorthin geschrieben. Bei Weg A (O-04-01,
Entscheid vom 23.12.2026) legt der Owner den Inhalt dieser Datei selbst als
Geheimnis der Umgebung release-gate ab; dieses Modul laedt nichts hoch.

Importe: die Standardbibliothek und der Tresor; kein Produktcode, kein
PDF-Werkzeug (das Tor aus Plan 04-07 deckt auch dieses Modul).

Exit 2 fuer jede verletzte Pruefung, 1 fuer falsche Argumente, sonst 0.
"""

import argparse
import contextlib
import functools
import hashlib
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
CORPUS_DIR: Final = REPO_ROOT.joinpath("ci", "corpus")
SAMPLING_FILE: Final = CORPUS_DIR.joinpath("sampling.json")
MANIFEST_FILE: Final = CORPUS_DIR.joinpath("testset_manifest.json")
SPLIT_FILE: Final = EVAL_DIR.joinpath("holdout_split.json")
#: Wo der Testsatz liegt; derselbe Schalter wie im Erzeuger (ci/corpus/build_testset.py).
OUTDIR_ENV: Final = "PII_TESTSET_DIR"
DEFAULT_OUTDIR: Final = REPO_ROOT.parent.joinpath("pii-testset")
DOCUMENTS: Final = "documents"
GOLD: Final = "gold.jsonl"
#: Der getrennte Ablageort des Holdout-Klartexts nach der Versiegelung (Schritt 6).
PLAIN: Final = "holdout-plain"
PLAIN_GOLD: Final = "holdout-gold.jsonl"
#: Die Namen im Archiv, vor den Dokumenten; das tar ist nach Namen sortiert.
ARCHIVE_MANIFEST: Final = "manifest.json"
ARCHIVE_GOLD: Final = GOLD
CHUNK: Final = 1 << 20
KEY_BYTES: Final = 32


class Refused(Exception):
    """Ein Grund, nichts zu versiegeln und nichts festzulegen."""


@functools.cache
def vault() -> ModuleType:
    """ci/eval/holdout.py als Modul; der einzige Ort, der Siegel und Register kennt."""
    path = EVAL_DIR.joinpath("holdout.py")
    spec = importlib.util.spec_from_file_location("ci_eval_holdout", path)
    if spec is None or spec.loader is None:
        raise Refused(f"{path.name} kann nicht geladen werden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def sampling() -> dict[str, Any]:
    return json.loads(SAMPLING_FILE.read_text(encoding="utf-8"))


@functools.cache
def manifest() -> dict[str, Any]:
    return json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))


def say(line: str) -> None:
    print(line, flush=True)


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


# -- die Ziehung: nachrechnen, nicht wuerfeln ---------------------------------------------------


def cell_of(row: dict[str, Any]) -> str:
    return f"holdout/{row['language']}/{row['format']}"


def holdout_rows() -> list[dict[str, Any]]:
    return [row for row in manifest()["files"] if row["part"] == "holdout"]


def development_rows() -> list[dict[str, Any]]:
    return [row for row in manifest()["files"] if row["part"] == "development"]


def target_cells() -> dict[str, int]:
    """Die Sollbesetzung jeder Holdout-Zelle aus sampling.json, Sprache mal Format."""
    plan = sampling()["holdout"]["cells"]["documents_per_cell"]
    return {
        f"holdout/{language}/{fmt}": int(plan[language])
        for language in sampling()["languages"]
        for fmt in sampling()["formats"]
    }


def draw_findings(rows: Sequence[dict[str, Any]]) -> list[str]:
    """Alles, was die Ziehung verletzt; eine leere Liste ist das einzige Gruen."""
    found: list[str] = []
    counted: dict[str, int] = {}
    for row in rows:
        counted[cell_of(row)] = counted.get(cell_of(row), 0) + 1
    wanted = target_cells()
    for cell in sorted(set(wanted) | set(counted)):
        if counted.get(cell, 0) != wanted.get(cell, 0):
            found.append(f"Zelle {cell}: {counted.get(cell, 0)} Dokumente statt {wanted.get(cell, 0)}")
    if len(rows) != int(sampling()["holdout"]["total"]):
        found.append(f"{len(rows)} Holdout-Dokumente statt {sampling()['holdout']['total']}")
    held = {str(row["doc_id"]) for row in rows}
    development = {str(row["doc_id"]) for row in development_rows()}
    shared = sorted(held & development)
    if shared:
        found.append(f"{len(shared)} Kennungen liegen in beiden Teilen")
    if len(held) != len(rows):
        found.append("eine Holdout-Kennung kommt doppelt vor")
    return found


def locate(testset: Path, name: str) -> Path:
    """Wo eine Holdout-Datei liegt: nach der Trennung in holdout-plain, davor in documents."""
    separated = testset.joinpath(PLAIN, name)
    if separated.is_file():
        return separated
    return testset.joinpath(DOCUMENTS, name)


def file_findings(testset: Path, rows: Sequence[dict[str, Any]]) -> list[str]:
    """Jede Datei, die fehlt oder vom Erzeugermanifest abweicht; der Ort, nie ein Inhalt."""
    found: list[str] = []
    for row in rows:
        path = locate(testset, str(row["name"]))
        if not path.is_file():
            found.append(f"{row['doc_id']}: die Datei liegt nicht im Testsatz")
            continue
        sha256, size = digest_of(path)
        if sha256 != str(row["sha256"]) or size != int(row["bytes"]):
            found.append(f"{row['doc_id']}: die Datei stammt aus einem anderen Bau als das Manifest")
    return found


def gold_lines(testset: Path) -> list[str]:
    """Alle Goldzeilen des Testsatzes, aus gold.jsonl und, nach der Trennung, dem Holdout-Teil."""
    lines: list[str] = []
    for where in (testset.joinpath(GOLD), testset.joinpath(PLAIN, PLAIN_GOLD)):
        if where.is_file():
            lines += [line for line in where.read_text(encoding="utf-8").splitlines() if line.strip()]
    return lines


def gold_findings(lines: Sequence[str], rows: Sequence[dict[str, Any]]) -> list[str]:
    """Die Goldzeilen des Holdouts gegen die Zaehlung des Erzeugermanifests."""
    found: list[str] = []
    held = {str(row["doc_id"]) for row in rows}
    spans = sum(1 for line in lines if json.loads(line)["type"] == "gold" and json.loads(line)["doc_id"] in held)
    zones = sum(1 for line in lines if json.loads(line)["type"] == "zone" and json.loads(line)["doc_id"] in held)
    wanted_spans = sum(int(row["gold_spans"]) for row in rows)
    wanted_zones = sum(sum(int(count) for count in row["trap_counts"].values()) for row in rows)
    if spans != wanted_spans:
        found.append(f"{spans} Gold-Spannen statt {wanted_spans}")
    if zones != wanted_zones:
        found.append(f"{zones} Fehlalarmziele statt {wanted_zones}")
    covered = {json.loads(line)["doc_id"] for line in lines}
    bare = sorted(held - covered)
    if bare:
        found.append(f"{len(bare)} Holdout-Dokumente ohne eine einzige Goldzeile")
    return found


def holdout_gold(lines: Sequence[str], rows: Sequence[dict[str, Any]]) -> list[str]:
    held = {str(row["doc_id"]) for row in rows}
    return [line for line in lines if json.loads(line)["doc_id"] in held]


# -- das Archiv: deterministisch, sortiert, ohne Zeitstempel ------------------------------------


def archive_bytes(entries: Sequence[tuple[str, bytes]]) -> bytes:
    """Ein tar mit festen Rechten, Zeit 0 und sortierten Namen: gleicher Inhalt, gleiche Bytes."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, data in sorted(entries):
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def archive_entries(testset: Path, rows: Sequence[dict[str, Any]], lines: Sequence[str]) -> list[tuple[str, bytes]]:
    ordered = sorted(rows, key=lambda row: str(row["doc_id"]))
    body = json.dumps({"plan": "04-19", "part": "holdout", "files": ordered}, ensure_ascii=False, indent=1) + "\n"
    entries: list[tuple[str, bytes]] = [
        (ARCHIVE_MANIFEST, body.encode("utf-8")),
        (ARCHIVE_GOLD, "".join(f"{line}\n" for line in lines).encode("utf-8")),
    ]
    entries += [(f"{DOCUMENTS}/{row['name']}", locate(testset, str(row["name"])).read_bytes()) for row in ordered]
    return entries


# -- der Schluessel: ausserhalb des Baums, nie im Log --------------------------------------------


def key_material(named: Path) -> bytes:
    """Der Schluessel aus der Datei ausserhalb des Baums; fehlt sie, entsteht er dort.

    Nichts vom Material erreicht eine Meldung, auch kein Fingerabdruck seiner
    selbst: Fingerabdruecke gibt es nur vom Archiv (ci/eval/holdout.py haelt es
    genauso).
    """
    resolved = named.expanduser().resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise Refused("die Schluesseldatei darf nie im Baum liegen; nenne einen Pfad ausserhalb")
    if resolved.is_file():
        say("HOLDOUT-KEY result=read")
        return vault().decode_key(resolved.read_text(encoding="utf-8"))
    made = os.urandom(KEY_BYTES)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(made.hex() + "\n", encoding="utf-8", newline="\n")
    with contextlib.suppress(OSError):
        os.chmod(resolved, 0o600)
    say("HOLDOUT-KEY result=created bytes=32")
    return made


# -- Gegenkontrollen und Probeoeffnung -----------------------------------------------------------


def counter_controls(sealed: bytes, key: bytes, scratch: Path) -> list[str]:
    """Der Verschluss wird mit einem gekippten Bit belegt, die Festlegung mit einem fremden Hash."""
    found: list[str] = []
    module = vault()
    flipped = bytearray(sealed)
    flipped[len(flipped) // 2] ^= 0x01
    changed = bytes(flipped)
    try:
        module.open_sealed(changed, key, module.digest(changed), "Gegenkontrolle Plan 04-19", openings_path=scratch)
        found.append("ein gekipptes Bit hat sich geoeffnet, das Siegel haelt nicht")
    except module.SealBroken:
        pass
    try:
        module.open_sealed(changed, key, None, "Gegenkontrolle Plan 04-19", openings_path=scratch)
        found.append("ein fremdes Archiv kam an der Festlegung vorbei")
    except module.ArchiveDigestMismatch:
        pass
    if scratch.exists() and scratch.read_text(encoding="utf-8").strip():
        found.append("eine abgewiesene Oeffnung hat eine Registerzeile hinterlassen")
    return found


def probe_opening(plain: bytes, key: bytes, commit: str) -> list[str]:
    """Einmal oeffnen, vollstaendig vergleichen, genau eine Registerzeile."""
    module = vault()
    register: Path = module.OPENINGS_FILE
    before = register.read_text(encoding="utf-8") if register.is_file() else ""
    opened = module.open_sealed(
        module.SEALED_ARCHIVE.read_bytes(),
        key,
        None,
        "Probeoeffnung nach der Versiegelung (Plan 04-19): das Archiv kommt vollstaendig zurueck",
        run_url="",
        commit=commit,
    )
    found: list[str] = []
    if opened != plain:
        found.append("die Probeoeffnung liefert nicht die versiegelten Bytes zurueck")
    after = register.read_text(encoding="utf-8")
    if not module.has_only_grown(before, after):
        found.append("das Register ist nicht nur gewachsen")
    grown = [line for line in after[len(before) :].splitlines() if line.strip()]
    if len(grown) != 1:
        found.append(f"die Probeoeffnung haengte {len(grown)} Zeilen an statt genau einer")
    say(f"HOLDOUT-PROBE opened=equal register_grown={len(grown)}")
    return found


# -- der Split: Kennungen und Besetzung, nie Text und nie Gold -----------------------------------


def balance(rows: Sequence[dict[str, Any]]) -> dict[str, dict[str, dict[str, int]]]:
    """Dokumenttyp (Dokumente) und Namensherkunft (Gold-Spannen) je Sprache, nur als Verteilung."""
    doctypes: dict[str, dict[str, int]] = {}
    origins: dict[str, dict[str, int]] = {}
    for row in rows:
        language = str(row["language"])
        held = doctypes.setdefault(language, {})
        held[str(row["doctype"])] = held.get(str(row["doctype"]), 0) + 1
        spans = origins.setdefault(language, {})
        for origin, count in row["origin_counts"].items():
            spans[str(origin)] = spans.get(str(origin), 0) + int(count)
    return {
        "doctype": {language: dict(sorted(held.items())) for language, held in sorted(doctypes.items())},
        "name_origin": {language: dict(sorted(held.items())) for language, held in sorted(origins.items())},
    }


def write_split(rows: Sequence[dict[str, Any]], lines: Sequence[str], pinned: str, size: int) -> None:
    counted: dict[str, dict[str, Any]] = {}
    for row in sorted(rows, key=lambda row: str(row["doc_id"])):
        cell = counted.setdefault(cell_of(row), {"target": target_cells()[cell_of(row)], "documents": 0, "doc_ids": []})
        cell["documents"] += 1
        cell["doc_ids"].append(str(row["doc_id"]))
    body = {
        "about": (
            "Welche Dokumentkennungen im versiegelten Holdout liegen (Plan 04-19), gezogen mit dem "
            "Seed aus ci/corpus/sampling.json beim Bau des Testsatzes. Nur Kennungen, Besetzung und "
            "Verteilung: kein Text, kein Gold-Wert, keine Datei. Dokumenttyp und Namensherkunft sind "
            "blosse Ausgleichsmerkmale der Ziehung (strata.holdout_balance_only) und tragen deshalb "
            "keine Sollpruefung. Der sha256 unter archive ist der des VERSIEGELTEN Archivs und steht "
            "zugleich in ci/eval/holdout.sha256; vor jeder Messung wird er verglichen."
        ),
        "plan": "04-19",
        "part": "holdout",
        "seed": int(sampling()["seed"]),
        "sealed_on": datetime.now(UTC).date().isoformat(),
        "drawn_from": "ci/corpus/testset_manifest.json",
        "documents": len(rows),
        "gold_lines": len(lines),
        "development_documents": len(development_rows()),
        "cells": dict(sorted(counted.items())),
        "balance_only": balance(rows),
        "archive": {
            "sha256": pinned,
            "bytes": size,
            "entries": len(rows) + 2,
            "digest_file": "ci/eval/holdout.sha256",
        },
    }
    temporary = SPLIT_FILE.with_name(SPLIT_FILE.name + ".tmp")
    temporary.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, SPLIT_FILE)


# -- die Trennung: der Entwicklungsteil bleibt, der Holdout zieht um ------------------------------


def separate(testset: Path, rows: Sequence[dict[str, Any]]) -> tuple[int, int, int]:
    """Holdout-Dateien nach holdout-plain, Holdout-Gold in die eigene Datei, Rest bleibt.

    Idempotent: ein zweiter Lauf findet nichts mehr zu bewegen und laesst alles stehen.
    """
    plain = testset.joinpath(PLAIN)
    plain.mkdir(exist_ok=True)
    moved = 0
    for row in rows:
        source = testset.joinpath(DOCUMENTS, str(row["name"]))
        target = plain.joinpath(str(row["name"]))
        if source.is_file():
            if target.is_file():
                raise Refused(f"{row['doc_id']} liegt in beiden Verzeichnissen; die Trennung verlangt genau einen Ort")
            os.replace(source, target)
            moved += 1
    held = {str(row["doc_id"]) for row in rows}
    gold = testset.joinpath(GOLD)
    kept: list[str] = []
    taken: list[str] = []
    for line in gold.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        (taken if json.loads(line)["doc_id"] in held else kept).append(line)
    if taken:
        target = plain.joinpath(PLAIN_GOLD)
        with target.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("".join(f"{line}\n" for line in taken))
        temporary = gold.with_name(gold.name + ".tmp")
        temporary.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8", newline="\n")
        os.replace(temporary, gold)
    return (moved, len(taken), len(kept))


# -- der Lauf -------------------------------------------------------------------------------------


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Den Holdout ziehen, versiegeln und festlegen (Plan 04-19).")
    parser.add_argument("--key-file", type=Path, required=True, help="Schluesseldatei AUSSERHALB des Baums")
    parser.add_argument("--testset", type=Path, default=None, help="das Testsatzverzeichnis ausserhalb des Baums")
    parser.add_argument("--commit", default="", help="der Stand des Baums zur Probeoeffnung, 40 Hexzeichen")
    return parser.parse_args(list(argv))


def main(argv: Sequence[str]) -> int:
    options = arguments(argv)
    started = time.monotonic()
    named = os.environ.get(OUTDIR_ENV)
    testset = options.testset or (Path(named) if named else DEFAULT_OUTDIR)
    try:
        rows = holdout_rows()
        found = draw_findings(rows)
        found += file_findings(testset, rows)
        lines = holdout_gold(gold_lines(testset), rows)
        found += gold_findings(lines, rows)
        for finding in found:
            say(f"HOLDOUT-CHECK-FAILED {finding}")
        if found:
            return 2
        spans = sum(int(row["gold_spans"]) for row in rows)
        say(
            f"HOLDOUT-DRAW documents={len(rows)} development={len(development_rows())} "
            f"cells={len(target_cells())} spans={spans} gold_lines={len(lines)}"
        )
        counted: dict[str, int] = {}
        for row in rows:
            counted[cell_of(row)] = counted.get(cell_of(row), 0) + 1
        for cell, wanted in sorted(target_cells().items()):
            say(f"HOLDOUT-CELL cell={cell} documents={counted.get(cell, 0)} target={wanted}")

        module = vault()
        key = key_material(options.key_file)
        plain = archive_bytes(archive_entries(testset, rows, lines))
        sealed = module.seal(plain, key)
        module.SEALED_ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
        module.SEALED_ARCHIVE.write_bytes(sealed)
        pinned = module.digest(sealed)
        module.DIGEST_FILE.write_text(f"{pinned}\n", encoding="utf-8", newline="\n")
        say(f"HOLDOUT-SEAL plain_bytes={len(plain)} sealed_bytes={len(sealed)} sha256={pinned}")

        with tempfile.TemporaryDirectory(prefix="holdout-counter-") as scratch_dir:
            found = counter_controls(sealed, key, Path(scratch_dir).joinpath("scratch.jsonl"))
        say(f"HOLDOUT-COUNTER-CONTROL result={'ok' if not found else 'failed'} findings={len(found)}")
        found += probe_opening(plain, key, options.commit)
        write_split(rows, lines, pinned, len(sealed))
        moved, taken, kept = separate(testset, rows)
        say(f"HOLDOUT-SEPARATE moved={moved} gold_moved={taken} gold_kept={kept}")
        for finding in found:
            say(f"HOLDOUT-CHECK-FAILED {finding}")
        if found:
            return 2
    except Refused as refusal:
        say(f"HOLDOUT-REFUSED reason={type(refusal).__name__}")
        print(refusal, file=sys.stderr)
        return 2
    except RuntimeError as error:
        # HoldoutError des Tresors erbt von RuntimeError; seine Meldungen tragen nie Material.
        say(f"HOLDOUT-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2
    except OSError as error:
        say(f"HOLDOUT-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2
    say(f"HOLDOUT-TOTAL result=ok ms={int((time.monotonic() - started) * 1000)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
