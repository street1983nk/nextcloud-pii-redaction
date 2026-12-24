"""Der Laeufer des Fremdmodell-Laufs ueber den versiegelten Holdout (Plan 04-20).

usage: python -I ci/annotate/holdout_run.py --archive PATH --workdir PATH --out PATH
                                           --reason TEXT [--commit SHA]

annotate.yml faehrt dieses Modul im einen Messschritt der Umgebung release-gate.
Es tut nichts, was ask_models.py nicht ohnehin taete, sondern reicht ihm die zwei
Dinge herein, die das Skript fuer sich allein nicht hat: den geoeffneten Holdout
und einen Leser fuer PDF. Als Skript gestartet weist ask_models.py jedes PDF ab.

**Der Leser ist der des Erzeugers** (build_testset.extracted_text, pdfminer fuer PDF),
Owner-Entscheid vom 24.12.2026. Der fruehere Leser der Phase 1 loeste die
ToUnicode-Tabellen der LibreOffice- und Tesseract-PDF nicht auf und las Glyphensalat:
in Lauf 1 gingen so alle 60 PDF des Holdouts unlesbar hinaus. Mit dem Leser des
Erzeugers lief auch die Positivkontrolle des Golds, und das Lesbarkeitstor unten haelt
jeden Lauf an, dessen Text nicht lesbar ist.

Die Reihenfolge ist der Vertrag, und jeder Schritt bricht ab, bevor der naechste
beginnt:

    1. Arbeits- und Ausgabeordner liegen ausserhalb dieses Baums, beide
       Schluessel der Modelle sind gesetzt, und der Gueltigkeitsabruf je Anbieter
       (GET auf das konfigurierte Modell, Fix B vom 24.12.2026) nimmt beide an.
       Sonst wird der Tresor gar nicht erst geoeffnet: eine Oeffnung ohne
       moeglichen Lauf waere eine Spur ohne Zweck, und es entsteht keine
       Registerzeile.
    2. Das Archiv wird gegen die Festlegung in ci/eval/holdout.sha256 gewogen
       (annotate.yml wiegt es vorher schon mit sha256sum), dann oeffnet der
       Tresor es und haengt genau eine Zeile an das Oeffnungsregister. Deren
       Abschrift liegt sofort im Ausgabeordner, auch wenn danach etwas scheitert.
    3. Der Schluessel des Tresors verlaesst danach die Umgebung dieses Prozesses;
       ask_models.py bekommt nur die beiden Schluessel der Modelle zu sehen.
    4. Aus dem Archiv kommen nur die Dokumente heraus, jedes an den Pfad, den
       seine Holdout-Zeile in ci/corpus/local_manifest.json nennt. gold.jsonl
       wird nie auf die Platte geschrieben. Ein Dokument ohne Zeile, eine Zeile
       ohne Dokument oder ein Eintrag ausserhalb von documents/ beendet den Lauf
       vor dem ersten Aufruf. Das Tor je Datei (public, personal_data, sha256)
       faehrt danach ask_models.py selbst, unveraendert.
    4b. Das Lesbarkeitstor ueber ALLE Dokumente, vor dem ersten Aufruf: Anteil
       Buchstaben, Anteil Steuerzeichen und Anteil Gold-Werte, die der tolerante
       Abgleich aus ci/eval/match.py im Lesertext findet. Das Gold liest es nur im
       Speicher aus dem geoeffneten Archiv. Faellt ein Dokument durch, endet der Lauf
       mit Exit 2, und das Log traegt nur Kennung und Zahlen.
    5. ask_models.main() mit dem Leser. Jede Antwort liegt im Laufordner, sobald
       sie da ist. Bricht ein Modell ab oder schneidet es still ab (HTTP-Fehler,
       Zeitgrenze, finish_reason, truncated, kaputtes JSON), schliesst
       ask_models.py den Teilordner mit failure.json und SHA256SUMS, und der Lauf
       endet mit Exit 2: ein Fehlschlag, nie ein kurzes Ergebnis (Fix A).
    6. Der Laufordner, ganz oder als Teilordner, wird gegen sein eigenes
       SHA256SUMS geprueft, zu einem festen tar gepackt und mit demselben Tresor
       versiegelt. Hinaus gehen nur run.sealed, sein sha256 (run.sha256), eine
       Abschrift von SHA256SUMS (Hashes und Dateinamen, kein Inhalt), bei einem
       Fehlschlag failure.json (Modell, Aufruf, Fehlertyp, HTTP-Status) und die
       Registerzeile.

**Warum der Lauf versiegelt hinausgeht.** Das Repository ist oeffentlich, und
ein Artefakt eines oeffentlichen Repositories kann jeder angemeldete Mensch
herunterladen. Die Rohantworten tragen jede Nennung woertlich samt linkem
Kontext, also das, was der Goldstandard des Holdouts misst. Offen hinausgegeben
waere der Holdout danach angesehen, und ein angesehener Massstab ist stumpf.
Plan 04-20 sagt es selbst: der Inhalt bleibt draussen beziehungsweise im
Tresor, im Repository steht nur sein Hash.

Der Klartext lebt nur im Arbeitsordner unter RUNNER_TEMP und wird am Ende
geloescht. Kein Schluessel, kein Dokumenttext und kein Spannenwert steht im Log.

Exit 2 fuer jede Abweisung und jeden fehlgeschlagenen Lauf (falsche Argumente
beendet argparse selbst, ebenfalls mit 2), sonst 0. Importe: nur die Standardbibliothek; Tresor, Lauf und
PDF-Leser werden ueber ihren Pfad geladen.
"""

import argparse
import functools
import hashlib
import http.client
import importlib.util
import io
import json
import os
import shutil
import sys
import tarfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parents[1]
ARCHIVE_MANIFEST: Final = "manifest.json"
ARCHIVE_GOLD: Final = "gold.jsonl"
DOCUMENTS: Final = "documents"
PART: Final = "holdout"
#: Was in den Ausgabeordner geht, und nichts sonst.
OPENING_LINE: Final = "opening-line.jsonl"
SEALED_RUN: Final = "run.sealed"
RUN_DIGEST: Final = "run.sha256"
TESTSET: Final = "testset"
RUNS: Final = "runs"


class RunRefused(ValueError):
    """Alles, was den Lauf beendet, bevor ein Dokument hinausgeht oder ein Siegel entsteht."""


def _module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        msg = f"{path.name} kann nicht geladen werden"
        raise RunRefused(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def vault() -> ModuleType:
    return _module("ci_eval_holdout", REPO_ROOT.joinpath("ci", "eval", "holdout.py"))


@functools.cache
def ask() -> ModuleType:
    return _module("ci_annotate_ask_models", HERE.joinpath("ask_models.py"))


@functools.cache
def builder() -> ModuleType:
    """Der Erzeuger des Testsatzes, nur fuer seinen Leser (extracted_text)."""
    return _module("ci_corpus_build_testset", REPO_ROOT.joinpath("ci", "corpus", "build_testset.py"))


@functools.cache
def matcher() -> ModuleType:
    """Der tolerante Abgleich der Messreihe (Plan 04-03), fuer das Lesbarkeitstor und den Gold-Abgleich."""
    return _module("ci_eval_match", REPO_ROOT.joinpath("ci", "eval", "match.py"))


@functools.cache
def sealer() -> ModuleType:
    """seal_holdout.py, nur fuer sein festes tar: gleicher Inhalt, gleiche Bytes."""
    return _module("ci_eval_seal_holdout", REPO_ROOT.joinpath("ci", "eval", "seal_holdout.py"))


def say(line: str) -> None:
    print(line, flush=True)


def read_document(path: Path) -> str:
    """Der Leser des Laufs: der des Erzeugers, fuer PDF also pdfminer, fuer docx und odt zipfile."""
    if path.suffix not in (".pdf", ".docx", ".odt"):
        raise RunRefused(f"fuer {path.suffix} gibt es keinen Leser")
    return str(builder().extracted_text(path, "pdf_text" if path.suffix == ".pdf" else path.suffix[1:]))


# -- das Lesbarkeitstor (Owner 24.12.2026) -------------------------------------------------------
#
# Hergeleitet aus der Messung ueber alle 280 Dokumente des Entwicklungsteils am 24.12.2026,
# mit dem Leser des Erzeugers gegen den frueheren PDF-Leser der Phase 1 (nur Zaehlungen):
#
#                  Buchstaben           Steuerzeichen        Gold gefunden
#   Erzeuger docx  0,421 bis 0,499      0                    alle 70 voll
#   Erzeuger odt   0,742 bis 0,762      0                    alle 70 voll
#   Erzeuger pdf   0,667 bis 0,757      0,0005 bis 0,0017    alle 140 voll
#   alt pdf_text   0,038 bis 0,061      0,628 bis 0,781      0,944 bis 1,0 (Joker!)
#   alt pdf_scan   0,323 bis 0,363      0,460 bis 0,470      0,167 bis 0,444
#
# Die Steuerzeichen trennen am schaerfsten: die Schwelle 0,01 liegt beim Sechsfachen des
# hoechsten lesbaren Werts und beim 46. Teil des niedrigsten unlesbaren. Die Buchstaben-
# schwelle 0,39 liegt mittig zwischen 0,363 (unlesbar) und 0,421 (lesbar, docx). Gold: alle
# Werte, wie die Positivkontrolle von match.py es verlangt; alle 280 lesbaren Dokumente
# erfuellen das. Allein waere das Gold blind, denn ein Steuerzeichen ist fuer match.py ein
# Joker: genau so fand es im Salat des alten Lesers bei pdf_text 94 bis 100 Prozent.
LETTERS_MIN: Final = 0.39
CONTROL_MAX: Final = 0.01
GOLD_MIN: Final = 1.0
_LINE_ENDS: Final = frozenset("\n\t\r")


@dataclass(frozen=True, slots=True)
class Readable:
    """Was das Tor an einem Lesertext misst: drei Anteile, kein Wert."""

    letters: float
    control: float
    gold: float | None


@dataclass(frozen=True, slots=True)
class _Value:
    text: str


def readability(text: str, values: Sequence[str]) -> Readable:
    """Anteil Buchstaben, Anteil Steuerzeichen ohne Zeilenende und Tab, Anteil gefundener Gold-Werte."""
    size = max(len(text), 1)
    letters = sum(char.isalpha() for char in text) / size
    control = sum(1 for char in text if ord(char) < 32 and char not in _LINE_ENDS) / size
    if not values:
        return Readable(letters, control, None)
    found = matcher().positive_control(text, [_Value(value) for value in values])
    return Readable(letters, control, found.found / found.wanted)


def unreadable(measured: Readable) -> list[str]:
    """Die Masse, an denen ein Text scheitert; leer heisst lesbar. Ohne Gold ist nichts belegt."""
    reasons: list[str] = []
    if measured.control > CONTROL_MAX:
        reasons.append("control")
    if measured.gold is None or measured.gold < GOLD_MIN:
        reasons.append("gold")
    if measured.letters < LETTERS_MIN:
        reasons.append("letters")
    return sorted(reasons)


def readable_gate(texts: Mapping[str, str], gold: Mapping[str, Sequence[str]]) -> None:
    """Jedes Dokument messen und melden, dann abbrechen, wenn eines durchfiel: vor dem ersten Aufruf."""
    failed: list[str] = []
    for doc_id in sorted(texts):
        measured = readability(texts[doc_id], gold.get(doc_id, ()))
        reasons = unreadable(measured)
        share = "none" if measured.gold is None else f"{measured.gold:.3f}"
        say(
            f"ANNOTATE-READABLE doc={doc_id} letters={measured.letters:.3f} control={measured.control:.4f} "
            f"gold={share} result={'fail' if reasons else 'ok'}"
        )
        if reasons:
            failed.append(doc_id)
    if failed:
        raise RunRefused(f"{len(failed)} Dokument(e) nicht lesbar, zuerst {failed[0]}; kein Aufruf ging hinaus")


def inside_tree(folder: Path) -> bool:
    resolved = folder.resolve()
    return resolved == REPO_ROOT or REPO_ROOT in resolved.parents


# -- die Dokumente: nur sie, nur an ihren Ort --------------------------------------------------


def holdout_paths() -> dict[str, tuple[str, str]]:
    """Dateiname -> (Pfad, Kennung) der Holdout-Zeile im Manifest, so wie ask_models.py nachschlaegt."""
    held = ask().rows_by_path(_manifest())
    found: dict[str, tuple[str, str]] = {}
    for path, row in held.items():
        if str(row.get("part")) != PART:
            continue
        relative = PurePosixPath(path)
        if relative.is_absolute() or ".." in relative.parts or len(relative.parts) < 2:
            raise RunRefused("eine Holdout-Zeile nennt einen Pfad, der kein einfacher Ort im Testsatz ist")
        if relative.name in found:
            raise RunRefused("zwei Holdout-Zeilen nennen denselben Dateinamen")
        found[relative.name] = (path, str(row.get("doc_id", "")))
    if not found:
        raise RunRefused(f"das Manifest nennt keine Zeile mit part {PART}")
    return found


def _manifest() -> Any:
    return json.loads(Path(ask().LOCAL_MANIFEST).read_text(encoding="utf-8"))


@dataclass(frozen=True, slots=True)
class Placed:
    """Was aus dem Archiv kam: je Kennung die Datei auf der Platte und die Gold-Werte im Speicher."""

    paths: dict[str, Path]
    gold: dict[str, list[str]]


def _gold_values(raw: bytes) -> dict[str, list[str]]:
    """Die Werte von gold.jsonl je Dokument, nur fuer das Tor; geschrieben wird davon nichts."""
    found: dict[str, list[str]] = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        mark = json.loads(line)
        if mark.get("type") == "gold":
            found.setdefault(str(mark["doc_id"]), []).append(str(mark["text"]))
    return found


def place(plain: bytes, testset: Path) -> Placed:
    """Die Dokumente des Archivs an die Pfade ihrer Holdout-Zeilen; gold.jsonl bleibt im Speicher."""
    wanted = holdout_paths()
    placed: set[str] = set()
    paths: dict[str, Path] = {}
    gold: dict[str, list[str]] = {}
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive.getmembers():
            if member.name == ARCHIVE_GOLD and member.isfile():
                read = archive.extractfile(member)
                gold = _gold_values(read.read()) if read is not None else {}
                continue
            if member.name == ARCHIVE_MANIFEST and member.isfile():
                continue
            parts = PurePosixPath(member.name).parts
            if not member.isfile() or len(parts) != 2 or parts[0] != DOCUMENTS or parts[1] in (".", ".."):
                raise RunRefused("das Archiv traegt einen Eintrag ausserhalb von documents/")
            known = wanted.get(parts[1])
            if known is None:
                raise RunRefused("ein Dokument des Archivs hat keine Holdout-Zeile im Manifest")
            target, doc_id = known
            held = archive.extractfile(member)
            if held is None:
                raise RunRefused("ein Archiveintrag laesst sich nicht lesen")
            out = testset.joinpath(*PurePosixPath(target).parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(held.read())
            placed.add(parts[1])
            paths[doc_id] = out
    missing = sorted(set(wanted) - placed)
    if missing:
        raise RunRefused(f"{len(missing)} Holdout-Zeile(n) ohne Dokument im Archiv")
    # ask_models.py verlangt den Ordner documents/ und prueft ihn auf Streuner; hier liegt
    # darin nur, was eine Manifestzeile traegt, oder gar nichts.
    testset.joinpath(DOCUMENTS).mkdir(exist_ok=True)
    return Placed(paths, gold)


# -- der versiegelte Lauf ------------------------------------------------------------------------


def the_run(runs: Path) -> Path:
    found = sorted(path for path in runs.iterdir() if path.is_dir()) if runs.is_dir() else []
    if len(found) != 1:
        raise RunRefused(f"der Lauf hinterliess {len(found)} Laufordner statt genau einem")
    return found[0]


def seal_run(folder: Path, key: bytes) -> tuple[bytes, bytes]:
    """SHA256SUMS pruefen, den Ordner fest packen und versiegeln: (Siegel, SHA256SUMS)."""
    module = ask()
    different = module.verify_sums(folder)
    if different:
        raise RunRefused(f"SHA256SUMS des Laufs stimmt fuer {len(different)} Datei(en) nicht")
    files = sorted(path for path in folder.iterdir())
    if any(not path.is_file() for path in files):
        raise RunRefused("der Laufordner traegt etwas anderes als Dateien")
    entries = [(path.name, path.read_bytes()) for path in files]
    sealed = vault().seal(sealer().archive_bytes(entries), key)
    return (sealed, folder.joinpath(module.SUMS).read_bytes())


# -- der Lauf ---------------------------------------------------------------------------------------


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Der Fremdmodell-Lauf ueber den versiegelten Holdout (Plan 04-20).")
    parser.add_argument("--archive", type=Path, required=True, help="das versiegelte Archiv, schon gewogen")
    parser.add_argument("--workdir", type=Path, required=True, help="Arbeitsordner ausserhalb des Baums")
    parser.add_argument("--out", type=Path, required=True, help="Ausgabeordner ausserhalb des Baums, das Artefakt")
    parser.add_argument("--reason", required=True, help="warum der Holdout geoeffnet wird; geht ins Register")
    parser.add_argument("--commit", default="", help="der gemessene Stand; leer heisst GITHUB_SHA")
    parser.add_argument("--max-usd", required=True, help="der Kostendeckel des Laufs in Dollar, hoechstens 17,50")
    return parser.parse_args(list(argv))


def preflight(options: argparse.Namespace, opener: Any) -> dict[str, str]:
    """Alles, was ohne Oeffnung geprueft werden kann; gibt die Umgebung fuer ask_models.py zurueck.

    Dazu gehoert seit Fix B der Gueltigkeitsabruf je Anbieter: ein abgewiesener Schluessel
    oder ein fehlendes Modell haelt den Tresor zu, und es entsteht keine Registerzeile.
    """
    # Weg C: der Deckel zuerst; ein falscher Deckel haelt den Tresor zu wie ein falscher Schluessel.
    ask().cap_of(options.max_usd)
    for name, folder in (("--workdir", options.workdir), ("--out", options.out)):
        if inside_tree(folder):
            raise RunRefused(f"{name} liegt in diesem Baum; Klartext und Antworten gehoeren nie hinein")
    if options.workdir.joinpath(TESTSET).exists() or options.workdir.joinpath(RUNS).exists():
        raise RunRefused("der Arbeitsordner traegt schon einen Lauf; jeder Lauf beginnt leer")
    env = {model.key_var: os.environ.get(model.key_var, "") for model in ask().MODELS}
    ask().check_keys(ask().keys_of(env), opener)
    return env


def open_once(options: argparse.Namespace) -> tuple[bytes, bytes]:
    """Wiegen, oeffnen, genau eine Registerzeile, ihre Abschrift hinaus: (Klartext, Schluessel)."""
    module = vault()
    pinned = module.pinned_digest()
    blob = options.archive.read_bytes()
    weighed = module.digest(blob)
    say(f"ANNOTATE-ARCHIVE bytes={len(blob)} sha256={weighed} pinned={'ok' if weighed == pinned else 'differs'}")
    key = module.key_from_environment()
    # Ab hier braucht niemand mehr den Schluessel des Tresors aus der Umgebung.
    os.environ.pop(module.KEY_VAR, None)
    register = Path(module.OPENINGS_FILE)
    before = register.read_text(encoding="utf-8") if register.is_file() else ""
    plain = module.open_sealed(blob, key, None, options.reason, commit=options.commit or None)
    after = register.read_text(encoding="utf-8")
    grown = [line for line in after[len(before) :].splitlines() if line.strip()]
    if not module.has_only_grown(before, after) or len(grown) != 1:
        raise RunRefused("die Oeffnung hat das Register nicht um genau eine Zeile wachsen lassen")
    options.out.mkdir(parents=True, exist_ok=True)
    options.out.joinpath(OPENING_LINE).write_text(f"{grown[0]}\n", encoding="utf-8", newline="\n")
    say(f"ANNOTATE-REGISTER grown=1 lines={len([line for line in after.splitlines() if line.strip()])}")
    return (plain, key)


def write_sealed(folder: Path, key: bytes, out: Path) -> None:
    """Den Laufordner versiegelt in den Ausgabeordner, mit sha256, SHA256SUMS und der Fehlerdatei."""
    sealed, sums = seal_run(folder, key)
    out.joinpath(SEALED_RUN).write_bytes(sealed)
    out.joinpath(RUN_DIGEST).write_text(f"{vault().digest(sealed)}\n", encoding="utf-8", newline="\n")
    out.joinpath(ask().SUMS).write_bytes(sums)
    failure = folder.joinpath(ask().FAILURE)
    if failure.is_file():
        # Modell, Aufruf, Fehlertyp, HTTP-Status: nichts davon ist Material, also liegt es auch offen da.
        out.joinpath(ask().FAILURE).write_bytes(failure.read_bytes())
    say(
        f"ANNOTATE-SEALED files={len(sums.splitlines())} bytes={len(sealed)} complete={not failure.is_file()} "
        f"sha256={vault().digest(sealed)} sums_sha256={hashlib.sha256(sums).hexdigest()}"
    )


def run(options: argparse.Namespace, opener: Any) -> int:
    used = opener if opener is not None else ask().default_opener()
    env = preflight(options, used)
    plain, key = open_once(options)
    testset = options.workdir.joinpath(TESTSET)
    runs = options.workdir.joinpath(RUNS)
    try:
        testset.mkdir(parents=True)
        placed = place(plain, testset)
        say(f"ANNOTATE-PLACED documents={len(placed.paths)}")
        readable_gate({doc_id: read_document(path) for doc_id, path in placed.paths.items()}, placed.gold)
        argv = [str(testset), str(runs), f"--max-usd={options.max_usd}"]
        code = int(ask().main(argv, opener=used, reader=read_document, env=env))
    finally:
        shutil.rmtree(testset, ignore_errors=True)
    if code != 0:
        say(f"ANNOTATE-RUN-FAILED exit={code}")
        # Fix A: was bezahlt ist, geht versiegelt hinaus, auch wenn der Lauf scheiterte. Bricht
        # er vor dem ersten Aufruf ab (Tor, Leser), gibt es keinen Ordner und nichts zu siegeln.
        if runs.is_dir() and any(runs.iterdir()):
            write_sealed(the_run(runs), key, options.out)
        return code
    write_sealed(the_run(runs), key, options.out)
    shutil.rmtree(runs, ignore_errors=True)
    return 0


def main(argv: Sequence[str], opener: Any = None) -> int:
    options = arguments(argv)
    try:
        return run(options, opener)
    except (
        RunRefused,
        ask().Refused,
        OSError,
        KeyError,
        ValueError,
        tarfile.TarError,
        RuntimeError,
        http.client.HTTPException,
    ) as error:
        # HoldoutError des Tresors erbt von RuntimeError, Refused aus ask_models.py nennt einen
        # fehlenden Schluessel nur beim Namen: keine dieser Meldungen traegt Material.
        say(f"ANNOTATE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
