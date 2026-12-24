"""Der Laeufer des Fremdmodell-Laufs ueber den versiegelten Holdout (Plan 04-20).

usage: python -I ci/annotate/holdout_run.py --archive PATH --workdir PATH --out PATH
                                           --reason TEXT [--commit SHA]

annotate.yml faehrt dieses Modul im einen Messschritt der Umgebung release-gate.
Es tut nichts, was ask_models.py nicht ohnehin taete, sondern reicht ihm die zwei
Dinge herein, die das Skript fuer sich allein nicht hat: den geoeffneten Holdout
und einen Leser fuer PDF (ci/pdf_text.py, text_of). Als Skript gestartet weist
ask_models.py jedes PDF ab, und genau mit diesem Leser ist die Kostenanzeige der
Owner-Freigabe gerechnet (04-20-TASK1-VORLAGE.md, 5,82 $ je Durchlauf).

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
import importlib.util
import io
import json
import os
import shutil
import sys
import tarfile
from collections.abc import Sequence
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
def pdf() -> ModuleType:
    return _module("ci_pdf_text", REPO_ROOT.joinpath("ci", "pdf_text.py"))


@functools.cache
def sealer() -> ModuleType:
    """seal_holdout.py, nur fuer sein festes tar: gleicher Inhalt, gleiche Bytes."""
    return _module("ci_eval_seal_holdout", REPO_ROOT.joinpath("ci", "eval", "seal_holdout.py"))


def say(line: str) -> None:
    print(line, flush=True)


def read_document(path: Path) -> str:
    """Der Leser des Laufs: PDF mit ci/pdf_text.py, docx und odt mit dem Leser von ask_models.py."""
    if path.suffix == ".pdf":
        return str(pdf().text_of(path.read_bytes()))
    return str(ask().document_text(path))


def inside_tree(folder: Path) -> bool:
    resolved = folder.resolve()
    return resolved == REPO_ROOT or REPO_ROOT in resolved.parents


# -- die Dokumente: nur sie, nur an ihren Ort --------------------------------------------------


def holdout_paths() -> dict[str, str]:
    """Dateiname -> Pfad der Holdout-Zeile im Manifest, so wie ask_models.py ihn nachschlaegt."""
    held = ask().rows_by_path(_manifest())
    found: dict[str, str] = {}
    for path, row in held.items():
        if str(row.get("part")) != PART:
            continue
        relative = PurePosixPath(path)
        if relative.is_absolute() or ".." in relative.parts or len(relative.parts) < 2:
            raise RunRefused("eine Holdout-Zeile nennt einen Pfad, der kein einfacher Ort im Testsatz ist")
        if relative.name in found:
            raise RunRefused("zwei Holdout-Zeilen nennen denselben Dateinamen")
        found[relative.name] = path
    if not found:
        raise RunRefused(f"das Manifest nennt keine Zeile mit part {PART}")
    return found


def _manifest() -> Any:
    return json.loads(Path(ask().LOCAL_MANIFEST).read_text(encoding="utf-8"))


def place(plain: bytes, testset: Path) -> int:
    """Die Dokumente des Archivs an die Pfade ihrer Holdout-Zeilen; gold.jsonl bleibt im Speicher."""
    wanted = holdout_paths()
    placed: set[str] = set()
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive.getmembers():
            if member.name in (ARCHIVE_MANIFEST, ARCHIVE_GOLD) and member.isfile():
                continue
            parts = PurePosixPath(member.name).parts
            if not member.isfile() or len(parts) != 2 or parts[0] != DOCUMENTS or parts[1] in (".", ".."):
                raise RunRefused("das Archiv traegt einen Eintrag ausserhalb von documents/")
            target = wanted.get(parts[1])
            if target is None:
                raise RunRefused("ein Dokument des Archivs hat keine Holdout-Zeile im Manifest")
            held = archive.extractfile(member)
            if held is None:
                raise RunRefused("ein Archiveintrag laesst sich nicht lesen")
            out = testset.joinpath(*PurePosixPath(target).parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(held.read())
            placed.add(parts[1])
    missing = sorted(set(wanted) - placed)
    if missing:
        raise RunRefused(f"{len(missing)} Holdout-Zeile(n) ohne Dokument im Archiv")
    # ask_models.py verlangt den Ordner documents/ und prueft ihn auf Streuner; hier liegt
    # darin nur, was eine Manifestzeile traegt, oder gar nichts.
    testset.joinpath(DOCUMENTS).mkdir(exist_ok=True)
    return len(placed)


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
        say(f"ANNOTATE-PLACED documents={place(plain, testset)}")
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
    except (RunRefused, ask().Refused, OSError, KeyError, ValueError, tarfile.TarError, RuntimeError) as error:
        # HoldoutError des Tresors erbt von RuntimeError, Refused aus ask_models.py nennt einen
        # fehlenden Schluessel nur beim Namen: keine dieser Meldungen traegt Material.
        say(f"ANNOTATE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
