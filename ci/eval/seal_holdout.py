"""Ziehen, Versiegeln und Festlegen des Holdouts (Plan 04-19), Neuversiegelung (Plan 04-26).

usage: python -I ci/eval/seal_holdout.py --key-file PATH [--testset PATH] [--commit SHA]
       python -I ci/eval/seal_holdout.py --reseal --commit SHA [--testset PATH]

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
       ziehen in den Klartext-Ordner des Holdouts im Testsatzverzeichnis um, ihre
       Goldzeilen in dessen Golddatei, und gold.jsonl behaelt nur den
       Entwicklungsteil. Ein Werkzeug, das auf documents/ und gold.jsonl zeigt,
       sieht danach kein Holdout-Dokument mehr (T-04-52).

**Der Klartext-Ordner des Holdouts (T-04-14, Plan 04-31).** Seinen Namen und die
Namen seiner Golddateien kennt nur der Tresor; dieses Modul kommt nur ueber
plain_folder() des Tresors dorthin, das den Pfad allein den drei benannten Lesern
gibt (PLAIN_READERS) und jeden Ordner abweist, den die Sperrvariable des Tresors
nennt. Die Testsitzung setzt sie, also oeffnet auch ein Unterprozess dieses
Werkzeugs aus einem Test nie den echten Holdout.

Der Schluessel wird NIE protokolliert und verlaesst diesen Rechner nicht:
--key-file nennt eine Datei AUSSERHALB des Baums; liegt dort keine, entstehen
32 Byte aus os.urandom und werden nur dorthin geschrieben. Bei Weg A (O-04-01,
Entscheid vom 23.12.2026) legt der Owner den Inhalt dieser Datei selbst als
Geheimnis der Umgebung release-gate ab; dieses Modul laedt nichts hoch.

**Die Neuversiegelung (--reseal, Plan 04-26).** Der Holdout bekommt Gold der Form 2,
aus denselben 120 Dokumenten und mit demselben Schluessel; der Owner hat ihn als
Geheimnis der Umgebung release-gate hinterlegt, ein neuer Schluessel verlangte dort
einen neuen Handgriff. Deshalb gilt fuer diesen Weg:

    a. Der Schluessel kommt NUR ueber key_from_environment() des Tresors; welche
       Variable ihn nennt, weiss nur ci/eval/holdout.py. --key-file mit --reseal ist
       ein Abbruch, und dieser Weg erzeugt nie einen Schluessel. Ist kein Weg
       gesetzt, endet der Lauf mit Exit 2, bevor eine Datei oder Registerzeile
       entsteht.
    b. Vor jedem Schreiben: Ziehung und sha256 jeder Holdout-Datei wie in Schritt 1,
       jede Goldzeile des Holdouts in Form 2, das vorhandene Archiv traegt den
       heutigen Pin, und --commit nennt den Stand mit 40 Hexzeichen.
    c. Das vorhandene Archiv bleibt im selben Ordner liegen, unter seinem Namen mit
       den ersten zwoelf Zeichen seines sha256 (holdout.<zwoelf>.sealed); liegt dort
       eine andere Datei, Abbruch, liegen dort dieselben Bytes, gilt es als
       aufgehoben.
    d. Danach wie Schritte 2 bis 5: neues Archiv, neuer Pin vor jeder Messung,
       Gegenkontrollen, Probeoeffnung mit genau einer Registerzeile, Split mit plan,
       sealed_on, gold_lines, archive und previous_archive. Die Trennung aus
       Schritt 6 laeuft nicht erneut: der Testsatz ist seit Plan 04-19 getrennt.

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
import re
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
#: Die Namen im Archiv, vor den Dokumenten; das tar ist nach Namen sortiert.
ARCHIVE_MANIFEST: Final = "manifest.json"
ARCHIVE_GOLD: Final = GOLD
CHUNK: Final = 1 << 20
KEY_BYTES: Final = 32
#: Der Plan der ersten Versiegelung und der der Neuversiegelung.
FIRST_PLAN: Final = "04-19"
RESEAL_PLAN: Final = "04-26"
#: Die Form des Golds, das die Neuversiegelung verlangt; gleich build_testset.GOLD_FORM
#: (der Test haelt beide gleich, dieses Modul importiert den Erzeuger nicht).
GOLD_FORM: Final = 2
#: So viele Zeichen des sha256 traegt der Name des aufgehobenen Archivs.
KEPT_DIGITS: Final = 12
COMMIT_SHAPE: Final = re.compile(r"\A[0-9a-f]{40}\Z")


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


#: Der getrennte Ablageort des Holdout-Klartexts nach der Versiegelung (Schritt 6), aus dem Tresor;
#: steht nur noch, bis conftest.py den Namen selbst beim Tresor holt (Plan 04-31, Task 3).
PLAIN: Final = vault().PLAIN_DIRNAME
PLAIN_GOLD: Final = vault().PLAIN_GOLD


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
    """Wo eine Holdout-Datei liegt: nach der Trennung im Klartext-Ordner des Holdouts, davor in documents."""
    separated = vault().plain_folder(testset).joinpath(name)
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
    for where in (testset.joinpath(GOLD), vault().plain_folder(testset).joinpath(vault().PLAIN_GOLD)):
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


def archive_entries(
    testset: Path, rows: Sequence[dict[str, Any]], lines: Sequence[str], plan: str = FIRST_PLAN
) -> list[tuple[str, bytes]]:
    ordered = sorted(rows, key=lambda row: str(row["doc_id"]))
    body = json.dumps({"plan": plan, "part": "holdout", "files": ordered}, ensure_ascii=False, indent=1) + "\n"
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


def counter_controls(sealed: bytes, key: bytes, scratch: Path, plan: str = FIRST_PLAN) -> list[str]:
    """Der Verschluss wird mit einem gekippten Bit belegt, die Festlegung mit einem fremden Hash."""
    found: list[str] = []
    module = vault()
    reason = f"Gegenkontrolle Plan {plan}"
    flipped = bytearray(sealed)
    flipped[len(flipped) // 2] ^= 0x01
    changed = bytes(flipped)
    try:
        module.open_sealed(changed, key, module.digest(changed), reason, openings_path=scratch)
        found.append("ein gekipptes Bit hat sich geoeffnet, das Siegel haelt nicht")
    except module.SealBroken:
        pass
    try:
        module.open_sealed(changed, key, None, reason, openings_path=scratch)
        found.append("ein fremdes Archiv kam an der Festlegung vorbei")
    except module.ArchiveDigestMismatch:
        pass
    if scratch.exists() and scratch.read_text(encoding="utf-8").strip():
        found.append("eine abgewiesene Oeffnung hat eine Registerzeile hinterlassen")
    return found


FIRST_PROBE: Final = "Probeoeffnung nach der Versiegelung (Plan 04-19): das Archiv kommt vollstaendig zurueck"
RESEAL_PROBE: Final = (
    "Probeoeffnung nach der Neuversiegelung (Plan 04-26): das Archiv mit Gold der Form 2 kommt vollstaendig zurueck"
)


def probe_opening(plain: bytes, key: bytes, commit: str, reason: str = FIRST_PROBE) -> list[str]:
    """Einmal oeffnen, vollstaendig vergleichen, genau eine Registerzeile."""
    module = vault()
    register: Path = module.OPENINGS_FILE
    before = register.read_text(encoding="utf-8") if register.is_file() else ""
    opened = module.open_sealed(
        module.SEALED_ARCHIVE.read_bytes(),
        key,
        None,
        reason,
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


RESEAL_ABOUT: Final = (
    " Neu versiegelt in Plan 04-26 mit Gold der Form 2 aus denselben Dokumenten (sha256 je Datei gegen "
    "das Manifest) und mit demselben Schluessel. Das vorige Archiv steht unter previous_archive und "
    "liegt unter kept_as neben dem neuen; sein Pin ist der, an den die Antworten von Lauf 2 gebunden sind."
)


def write_split(
    rows: Sequence[dict[str, Any]],
    lines: Sequence[str],
    pinned: str,
    size: int,
    plan: str = FIRST_PLAN,
    previous: dict[str, Any] | None = None,
) -> None:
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
            + (RESEAL_ABOUT if previous is not None else "")
        ),
        "plan": plan,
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
    if previous is not None:
        body["previous_archive"] = previous
    temporary = SPLIT_FILE.with_name(SPLIT_FILE.name + ".tmp")
    temporary.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, SPLIT_FILE)


# -- die Trennung: der Entwicklungsteil bleibt, der Holdout zieht um ------------------------------


def separate(testset: Path, rows: Sequence[dict[str, Any]]) -> tuple[int, int, int]:
    """Holdout-Dateien in den Klartext-Ordner des Holdouts, Holdout-Gold in die eigene Datei, Rest bleibt.

    Idempotent: ein zweiter Lauf findet nichts mehr zu bewegen und laesst alles stehen.
    """
    plain = vault().plain_folder(testset)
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
        target = plain.joinpath(vault().PLAIN_GOLD)
        with target.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("".join(f"{line}\n" for line in taken))
        temporary = gold.with_name(gold.name + ".tmp")
        temporary.write_text("".join(f"{line}\n" for line in kept), encoding="utf-8", newline="\n")
        os.replace(temporary, gold)
    return (moved, len(taken), len(kept))


# -- der Lauf -------------------------------------------------------------------------------------


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Den Holdout ziehen, versiegeln und festlegen (Plan 04-19).")
    parser.add_argument("--key-file", type=Path, default=None, help="Schluesseldatei AUSSERHALB des Baums")
    parser.add_argument(
        "--reseal",
        action="store_true",
        help="neu versiegeln mit dem vorhandenen Schluessel aus der Umgebung (Plan 04-26), nie mit --key-file",
    )
    parser.add_argument("--testset", type=Path, default=None, help="das Testsatzverzeichnis ausserhalb des Baums")
    parser.add_argument("--commit", default="", help="der Stand des Baums zur Probeoeffnung, 40 Hexzeichen")
    return parser.parse_args(list(argv))


def form_findings(lines: Sequence[str]) -> list[str]:
    """Jede Goldzeile des Holdouts, die nicht Form 2 traegt; gezaehlt, nie gezeigt."""
    off = sum(1 for line in lines if json.loads(line).get("form") != GOLD_FORM)
    if off:
        return [f"{off} von {len(lines)} Goldzeilen des Holdouts tragen nicht Form {GOLD_FORM}"]
    return []


def kept_path(archive: Path, sha256: str) -> Path:
    """Der Name des aufgehobenen Archivs: derselbe Ordner, die ersten zwoelf Zeichen seines sha256."""
    return archive.with_name(f"{archive.stem}.{sha256[:KEPT_DIGITS]}{archive.suffix}")


def pinned_archive() -> tuple[str, int]:
    """Das vorhandene Archiv traegt den heutigen Pin; sonst wird nichts neu versiegelt."""
    module = vault()
    archive: Path = module.SEALED_ARCHIVE
    if not archive.is_file():
        raise Refused("es liegt kein versiegeltes Archiv, das neu versiegelt werden koennte")
    pinned = module.pinned_digest()
    sha256, size = digest_of(archive)
    if sha256 != pinned:
        raise Refused("das vorhandene Archiv traegt nicht den heutigen Pin; neu versiegelt wird nur das gepinnte")
    return (sha256, size)


def keep_previous(sha256: str) -> Path:
    """Das vorhandene Archiv im selben Ordner aufheben; eine andere Datei unter dem Namen ist ein Abbruch."""
    archive: Path = vault().SEALED_ARCHIVE
    kept = kept_path(archive, sha256)
    if kept.exists():
        if not kept.is_file() or digest_of(kept)[0] != sha256:
            raise Refused(f"unter {kept.name} liegt schon eine andere Datei; der Altbestand wird nie ueberschrieben")
        say(f"HOLDOUT-KEPT name={kept.name} result=already")
        return kept
    with kept.open("xb") as handle:
        handle.write(archive.read_bytes())
    if digest_of(kept)[0] != sha256:
        raise Refused(f"{kept.name} traegt nach dem Aufheben nicht den sha256 des vorhandenen Archivs")
    say(f"HOLDOUT-KEPT name={kept.name} result=written")
    return kept


def reseal_key() -> bytes:
    """Der vorhandene Schluessel, nur ueber den Tresor; erzeugt wird hier nie einer."""
    module = vault()
    try:
        return module.key_from_environment()
    except module.HoldoutError as error:
        raise Refused(
            "die Neuversiegelung nimmt den vorhandenen Schluessel nur aus der Umgebung "
            "(ci/eval/holdout.py, key_from_environment) und erzeugt nie einen; es wurde nichts geschrieben. "
            f"Der Tresor meldet: {error}"
        ) from None


def reseal(options: argparse.Namespace, testset: Path) -> int:
    """Gold der Form 2, dieselben Dokumente, derselbe Schluessel: neues Siegel, neuer Pin (Plan 04-26)."""
    if options.key_file is not None:
        raise Refused("--reseal nimmt nie --key-file: der Schluessel kommt nur ueber die Umgebung des Tresors")
    if not COMMIT_SHAPE.match(options.commit):
        raise Refused("--reseal verlangt --commit mit dem Stand des Baums in 40 Hexzeichen")
    key = reseal_key()
    rows = holdout_rows()
    found = draw_findings(rows)
    found += file_findings(testset, rows)
    lines = holdout_gold(gold_lines(testset), rows)
    found += gold_findings(lines, rows)
    found += form_findings(lines)
    for finding in found:
        say(f"HOLDOUT-CHECK-FAILED {finding}")
    if found:
        return 2
    previous, previous_size = pinned_archive()
    say(f"HOLDOUT-RESEAL-CHECK documents={len(rows)} gold_lines={len(lines)} form={GOLD_FORM} previous={previous}")

    module = vault()
    kept = keep_previous(previous)
    plain = archive_bytes(archive_entries(testset, rows, lines, RESEAL_PLAN))
    sealed = module.seal(plain, key)
    module.SEALED_ARCHIVE.write_bytes(sealed)
    pinned = module.digest(sealed)
    module.DIGEST_FILE.write_text(f"{pinned}\n", encoding="utf-8", newline="\n")
    say(f"HOLDOUT-SEAL plain_bytes={len(plain)} sealed_bytes={len(sealed)} sha256={pinned} previous={previous}")

    with tempfile.TemporaryDirectory(prefix="holdout-counter-") as scratch_dir:
        found = counter_controls(sealed, key, Path(scratch_dir).joinpath("scratch.jsonl"), RESEAL_PLAN)
    say(f"HOLDOUT-COUNTER-CONTROL result={'ok' if not found else 'failed'} findings={len(found)}")
    found += probe_opening(plain, key, options.commit, RESEAL_PROBE)
    write_split(
        rows,
        lines,
        pinned,
        len(sealed),
        RESEAL_PLAN,
        {"sha256": previous, "bytes": previous_size, "kept_as": kept.name},
    )
    for finding in found:
        say(f"HOLDOUT-CHECK-FAILED {finding}")
    return 2 if found else 0


def main(argv: Sequence[str]) -> int:
    options = arguments(argv)
    started = time.monotonic()
    named = os.environ.get(OUTDIR_ENV)
    testset = options.testset or (Path(named) if named else DEFAULT_OUTDIR)
    try:
        if options.reseal:
            code = reseal(options, testset)
            if code:
                return code
            say(f"HOLDOUT-TOTAL result=ok ms={int((time.monotonic() - started) * 1000)}")
            return 0
        if options.key_file is None:
            raise Refused("die erste Versiegelung (Plan 04-19) verlangt --key-file mit einem Pfad ausserhalb des Baums")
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
