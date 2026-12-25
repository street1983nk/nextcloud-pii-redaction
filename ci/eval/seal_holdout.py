"""Ziehen, Versiegeln und Festlegen des Holdouts (Plan 04-19), Neuversiegelung (Plan 04-26).

usage: python -I ci/eval/seal_holdout.py --key-file PATH [--testset PATH] [--commit SHA]
       python -I ci/eval/seal_holdout.py --reseal --commit SHA [--testset PATH]
       python -I ci/eval/seal_holdout.py --restore-probe --commit SHA [--testset PATH]
       python -I ci/eval/seal_holdout.py --restore --into DIR --reason "Plan NN-NN: ..." --commit SHA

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

**Die Wiederherstellung aus den Siegeln (Plan 04-32).** Bevor der Klartext-Ordner
des Holdouts geloescht werden darf, muss belegt sein, dass die Siegel alle seine
Dateien Byte fuer Byte zurueckgeben: die 120 Dokumente und das Gold der Form 2 aus
dem heutigen Archiv, das alte Gold aus dem Vorgaenger (previous_archive im Split,
liegt unter kept_as neben dem heutigen Archiv). restore_plain() oeffnet beide mit
open_sealed (je genau eine Registerzeile), entpackt nur im Speicher (nur Dateien,
nur documents/<name>, gold.jsonl und manifest.json), haelt manifest.json gegen die
Holdout-Zeilen von testset_manifest.json und jede Datei gegen ihren festgehaltenen
sha256 (Dokumente gegen das Manifest, Gold der Form 2 gegen local_manifest.json,
altes Gold gegen OLD_GOLD_SHA256), BEVOR es schreibt, und danach noch einmal auf
der Platte. Der Schluessel kommt wie bei --reseal nur ueber key_from_environment.

    --restore-probe     stellt in einen Temporaerordner her, vergleicht jede Datei
                        per sha256 mit der gleichen Namens im heutigen Klartext-Ordner,
                        verlangt gleiche Namensmengen und loescht den Temporaerordner
                        in jedem Fall, auch nach einem Abbruch. Zeilen: HOLDOUT-RESTORE
                        je Archiv, HOLDOUT-RESTORE-COMPARE, HOLDOUT-RESTORE-TOTAL; nur
                        Kennungen und Zahlen. Zwei Registerzeilen, Grund RESTORE_REASON.
    --restore --into    stellt in einen NEUEN Ordner ausserhalb des Baums her (DIR darf
                        noch nicht bestehen), prueft jede Datei gegen den festgehaltenen
                        sha256 und raeumt DIR bei jeder Abweichung wieder ab. --reason
                        muss eine Plankennung "Plan NN-NN" tragen, und dieser Plan braucht
                        einen eigenen Eintrag in LOCAL_OPENING_PLANS des Registertests
                        (backend/tests/test_holdout_seal.py), sonst wird der Registertest
                        rot: lokale Oeffnungen gibt es nur fuer benannte Plaene. Zwei
                        Registerzeilen. DIR traegt danach Klartext ausserhalb des Siegels
                        und ist nach Gebrauch zu loeschen.

**Nach dem Loeschen des Klartext-Ordners.** Werkzeuge, die ihn brauchen, brechen ohne
ihn ab, bevor ein Schluessel gelesen oder eine Registerzeile geschrieben wird, und
nennen diesen Weg:

    Gold-Nachzug und Neuversiegelung (vier Registerzeilen: zwei fuer die Herstellung,
    eine fuer regold.py, eine fuer die Probeoeffnung der Neuversiegelung):
        1. seal_holdout.py --restore --into DIR --reason "Plan NN-NN: ..." --commit SHA
        2. regold.py --part holdout --testset DIR --reason "Plan NN-NN: ..." --commit SHA
           (mit --out auf die Golddatei unter DIR und --write-manifest, wie in Plan 04-26)
        3. seal_holdout.py --reseal --testset DIR --commit SHA
        4. DIR loeschen
    Neuschreiben von local_manifest.json (zwei Registerzeilen, beide fuer die Herstellung):
        1. seal_holdout.py --restore --into DIR --reason "Plan NN-NN: ..." --commit SHA
        2. local_manifest.py <testsatz> --holdout-from DIR
        3. DIR loeschen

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
import shutil
import sys
import tarfile
import tempfile
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any, Final

EVAL_DIR: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = EVAL_DIR.parents[1]
CORPUS_DIR: Final = REPO_ROOT.joinpath("ci", "corpus")
SAMPLING_FILE: Final = CORPUS_DIR.joinpath("sampling.json")
MANIFEST_FILE: Final = CORPUS_DIR.joinpath("testset_manifest.json")
SPLIT_FILE: Final = EVAL_DIR.joinpath("holdout_split.json")
#: Die festgehaltene Groesse und der sha256 des Golds der Form 2 (holdout_gold_file).
LOCAL_MANIFEST_FILE: Final = CORPUS_DIR.joinpath("local_manifest.json")
#: Das alte Gold des Holdouts, so in ci/corpus/local_manifest.json bis 271bb90 (holdout_gold_file,
#: nachzulesen mit git show 271bb90:ci/corpus/local_manifest.json); heute steht der Wert nur hier.
OLD_GOLD_SHA256: Final = "ca3547ac84fa7e3601f18644bca830a5df10f4fb34a853b389c3eb6720716d43"
OLD_GOLD_BYTES: Final = 607856
#: Wo die Probe ihren Temporaerordner anlegt; None ist der Temporaerordner des Systems.
RESTORE_SCRATCH: Path | None = None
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
#: Ein Grund einer lokalen Oeffnung nennt seinen Plan (Registertest LOCAL_OPENING_PLANS).
PLAN_TAG: Final = re.compile(r"\bPlan \d{2}-\d{2}\b")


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
    parser.add_argument(
        "--restore-probe",
        action="store_true",
        help="aus beiden Siegeln in einen Temporaerordner herstellen und vergleichen (Plan 04-32), nie mit --key-file",
    )
    parser.add_argument(
        "--restore",
        action="store_true",
        help="aus beiden Siegeln in einen neuen Ordner ausserhalb des Baums herstellen (Plan 04-32), mit --into",
    )
    parser.add_argument("--into", type=Path, default=None, help="der neue Ordner der Herstellung, ausserhalb des Baums")
    parser.add_argument("--reason", default="", help="Grund der Oeffnung mit Plankennung, Pflicht bei --restore")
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
    # Nur die Existenz, kein Lesen: ohne Klartext-Ordner wird weder ein Schluessel gelesen noch etwas geschrieben.
    if not vault().plain_folder(testset).is_dir():
        raise Refused(
            "der Klartext-Ordner des Holdouts liegt in diesem Testsatz nicht vor; erst aus den Siegeln herstellen "
            "mit seal_holdout.py --restore --into DIR --reason 'Plan NN-NN: ...' --commit SHA, dann "
            "seal_holdout.py --reseal --testset DIR --commit SHA und DIR danach loeschen"
        )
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


# -- die Wiederherstellung aus den Siegeln (Plan 04-32) ---------------------------------------------

RESTORE_REASON: Final = "Wiederherstellungsprobe vor dem Loeschen des Klartext-Ordners (Plan 04-33)"
#: Wie die Ausgabe die beiden Golddateien nennt: eine Rolle, nie ein Dateiname.
GOLD_ROLES: Final = ("gold_form2", "gold_v1")


def unpack_sealed(plain: bytes) -> tuple[dict[str, bytes], bytes, bytes]:
    """Dokumente (Name zu Bytes), gold.jsonl und manifest.json eines Archivs, nur im Speicher.

    Erlaubt sind nur Dateieintraege mit den Namen documents/<name>, gold.jsonl und
    manifest.json, jeder hoechstens einmal; alles andere ist ein Abbruch vor dem Schreiben.
    """
    documents: dict[str, bytes] = {}
    gold: bytes | None = None
    body: bytes | None = None
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive.getmembers():
            held = archive.extractfile(member) if member.isfile() else None
            if held is None:
                raise Refused("das Archiv traegt einen Eintrag, der keine Datei ist")
            data = held.read()
            parts = PurePosixPath(member.name).parts
            if member.name == ARCHIVE_MANIFEST and body is None:
                body = data
            elif member.name == ARCHIVE_GOLD and gold is None:
                gold = data
            elif (
                len(parts) == 2
                and parts[0] == DOCUMENTS
                and parts[1] not in (".", "..")
                and "\\" not in parts[1]
                and member.name == f"{DOCUMENTS}/{parts[1]}"
                and parts[1] not in documents
            ):
                documents[parts[1]] = data
            else:
                raise Refused("das Archiv traegt einen Eintrag ausserhalb von documents/, gold.jsonl und manifest.json")
    if gold is None or body is None:
        raise Refused(f"das Archiv traegt kein {ARCHIVE_GOLD} oder kein {ARCHIVE_MANIFEST}")
    return (documents, gold, body)


def previous_archive() -> tuple[Path, str]:
    """Wo der Vorgaenger liegt und welchen sha256 der Split fuer ihn festhaelt."""
    previous = json.loads(SPLIT_FILE.read_text(encoding="utf-8")).get("previous_archive")
    if not isinstance(previous, dict):
        raise Refused("der Split nennt kein previous_archive; das alte Gold liegt nur im Vorgaenger")
    kept = str(previous.get("kept_as", ""))
    sha256 = str(previous.get("sha256", ""))
    if not kept or Path(kept).name != kept or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise Refused("previous_archive im Split hat nicht die Form kept_as und sha256")
    return (vault().SEALED_ARCHIVE.with_name(kept), sha256)


def expected_files() -> dict[str, tuple[str, int]]:
    """Der festgehaltene sha256 und die Groesse jeder Datei des Klartext-Ordners, aus dem Baum."""
    module = vault()
    expected = {str(row["name"]): (str(row["sha256"]), int(row["bytes"])) for row in holdout_rows()}
    held = json.loads(LOCAL_MANIFEST_FILE.read_text(encoding="utf-8"))["holdout_gold_file"]
    expected[module.PLAIN_GOLD] = (str(held["sha256"]), int(held["bytes"]))
    expected[module.PLAIN_GOLD_V1] = (OLD_GOLD_SHA256, OLD_GOLD_BYTES)
    return expected


def label_of(name: str) -> str:
    """Wie die Ausgabe eine Datei nennt: Kennung des Dokuments oder Rolle des Golds."""
    module = vault()
    roles = dict(zip((module.PLAIN_GOLD, module.PLAIN_GOLD_V1), GOLD_ROLES, strict=True))
    if name in roles:
        return roles[name]
    ids = {str(row["name"]): str(row["doc_id"]) for row in holdout_rows()}
    return ids.get(name, "unbekannt")


def write_restored(folder: Path, contents: dict[str, bytes]) -> None:
    """Die geprueften Dateien in einen neuen Klartext-Ordner; keine Datei wird ueberschrieben."""
    folder.mkdir(parents=True)
    for name, data in sorted(contents.items()):
        with folder.joinpath(name).open("xb") as handle:
            handle.write(data)


def restore_plain(into: Path, *, key: bytes, commit: str, reason: str) -> dict[str, int]:
    """Beide Siegel oeffnen, pruefen und den Klartext-Ordner unter into herstellen.

    Zwei Registerzeilen, eine je Archiv. Geschrieben wird erst, wenn manifest.json und jede
    Datei gegen das Festgehaltene stimmen; danach wird jede geschriebene Datei noch einmal
    gemessen. Der Bericht traegt nur Zahlen.
    """
    module = vault()
    old_path, old_sha256 = previous_archive()
    today_blob = module.SEALED_ARCHIVE.read_bytes()
    old_blob = old_path.read_bytes()
    today_sha256 = module.digest(today_blob)
    today = module.open_sealed(
        today_blob, key, None, f"{reason}, heutiges Archiv {today_sha256[:KEPT_DIGITS]}", run_url="", commit=commit
    )
    say(f"HOLDOUT-RESTORE role=today archive={today_sha256} plain_bytes={len(today)}")
    old = module.open_sealed(
        old_blob, key, old_sha256, f"{reason}, Vorgaenger {old_sha256[:KEPT_DIGITS]}", run_url="", commit=commit
    )
    say(f"HOLDOUT-RESTORE role=previous archive={old_sha256} plain_bytes={len(old)}")
    documents, gold, body = unpack_sealed(today)
    _, old_gold, _ = unpack_sealed(old)
    rows = sorted(holdout_rows(), key=lambda row: str(row["doc_id"]))
    if json.loads(body.decode("utf-8")).get("files") != rows:
        raise Refused("manifest.json des heutigen Archivs gleicht nicht den Holdout-Zeilen von testset_manifest.json")
    contents = {**documents, module.PLAIN_GOLD: gold, module.PLAIN_GOLD_V1: old_gold}
    expected = expected_files()
    if set(contents) != set(expected):
        raise Refused(f"die Archive geben {len(contents)} Dateien statt der {len(expected)} festgehaltenen")
    off = sorted(
        label_of(name) for name, data in contents.items() if (module.digest(data), len(data)) != expected[name]
    )
    if off:
        raise Refused(f"{len(off)} Dateien der Archive weichen vom festgehaltenen sha256 ab: {', '.join(off)}")
    folder = module.plain_folder(into)
    write_restored(folder, contents)
    written = sorted(label_of(name) for name in contents if digest_of(folder.joinpath(name)) != expected[name])
    if written:
        raise Refused(f"{len(written)} geschriebene Dateien weichen vom festgehaltenen sha256 ab: {', '.join(written)}")
    report = {
        "archives": 2,
        "documents": len(documents),
        "gold_files": 2,
        "files": len(contents),
        "bytes": sum(len(data) for data in contents.values()),
    }
    module.assert_only_aggregates(report)
    return report


def compare_plain(here: Path, restored: Path) -> dict[str, list[str]]:
    """Jede Datei des heutigen Klartext-Ordners gegen die gleichen Namens aus den Siegeln, per sha256."""
    present = {path.name for path in here.iterdir()}
    back = {path.name for path in restored.iterdir()}
    common = sorted(present & back)
    differs = [name for name in common if digest_of(here.joinpath(name)) != digest_of(restored.joinpath(name))]
    return {
        "equal": [name for name in common if name not in differs],
        "differs": differs,
        "missing": sorted(back - present),
        "extra": sorted(present - back),
    }


def restore_probe(options: argparse.Namespace, testset: Path) -> int:
    """Herstellen in einen Temporaerordner und mit dem heutigen Klartext-Ordner vergleichen (Plan 04-33)."""
    if options.key_file is not None:
        raise Refused("--restore-probe nimmt nie --key-file: der Schluessel kommt nur ueber die Umgebung des Tresors")
    if not COMMIT_SHAPE.match(options.commit):
        raise Refused("--restore-probe verlangt --commit mit dem Stand des Baums in 40 Hexzeichen")
    here = vault().plain_folder(testset)
    if not here.is_dir():
        raise Refused("die Probe vergleicht mit dem heutigen Klartext-Ordner des Holdouts, und der liegt nicht vor")
    key = reseal_key()
    with tempfile.TemporaryDirectory(prefix="holdout-restore-", dir=RESTORE_SCRATCH) as scratch:
        report = restore_plain(Path(scratch), key=key, commit=options.commit, reason=RESTORE_REASON)
        found = compare_plain(here, vault().plain_folder(Path(scratch)))
    for kind in ("differs", "missing", "extra"):
        for name in found[kind]:
            say(f"HOLDOUT-RESTORE-{kind.upper()} id={label_of(name)}")
    files = report["files"]
    say(
        f"HOLDOUT-RESTORE-COMPARE files={files} equal={len(found['equal'])} differs={len(found['differs'])} "
        f"missing={len(found['missing'])} extra={len(found['extra'])}"
    )
    clean = len(found["equal"]) == files and not (found["differs"] or found["missing"] or found["extra"])
    say(f"HOLDOUT-RESTORE-TOTAL result={'ok' if clean else 'differs'} documents={report['documents']}")
    return 0 if clean else 2


def restore_into(options: argparse.Namespace) -> int:
    """In einen neuen Ordner ausserhalb des Baums herstellen; bei jeder Abweichung wieder abraeumen."""
    if options.key_file is not None:
        raise Refused("--restore nimmt nie --key-file: der Schluessel kommt nur ueber die Umgebung des Tresors")
    if options.into is None:
        raise Refused("--restore verlangt --into DIR, einen neuen Ordner ausserhalb des Baums")
    if not COMMIT_SHAPE.match(options.commit):
        raise Refused("--restore verlangt --commit mit dem Stand des Baums in 40 Hexzeichen")
    reason = options.reason.strip()
    if not PLAN_TAG.search(reason):
        raise Refused("--restore verlangt --reason mit einer Plankennung der Form Plan NN-NN")
    into = options.into.expanduser().resolve()
    if into == REPO_ROOT or REPO_ROOT in into.parents:
        raise Refused("--into muss ausserhalb des Baums liegen; Klartext des Holdouts kommt nie in den Baum")
    if into.exists() or into.is_symlink():
        raise Refused("--into besteht schon; die Herstellung verlangt einen neuen Ordner")
    key = reseal_key()
    done = False
    try:
        report = restore_plain(into, key=key, commit=options.commit, reason=reason)
        done = True
    finally:
        if not done:
            shutil.rmtree(into, ignore_errors=True)
    say(f"HOLDOUT-RESTORE-INTO files={report['files']} documents={report['documents']} dir={into}")
    say("HOLDOUT-RESTORE-INTO-NOTE der Ordner traegt Klartext ausserhalb des Siegels: nach Gebrauch loeschen")
    return 0


def main(argv: Sequence[str]) -> int:
    options = arguments(argv)
    started = time.monotonic()
    named = os.environ.get(OUTDIR_ENV)
    testset = options.testset or (Path(named) if named else DEFAULT_OUTDIR)
    try:
        if options.restore_probe:
            return restore_probe(options, testset)
        if options.restore:
            return restore_into(options)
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
