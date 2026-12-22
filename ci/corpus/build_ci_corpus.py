"""Das kleine lizenzklare Korpus des CI-Laufs (Plan 04-16).

usage: python -I ci/corpus/build_ci_corpus.py [outdir]

Zwoelf Dokumente, vier je Sprache ueber die vier Formate, mit wenigstens je einem
Bescheid, einem Urteilsauszug, einer IFG-Antwort und einem Buergerbrief. Sie sind
die Grundlage des schnellen CI-Laufs; die grossen Zahlen entstehen lokal am vollen
Testsatz (ci/corpus/build_testset.py).

**Warum dieses Korpus im Baum liegen darf.** Jedes Dokument steht auf einer
SELBST VERFASSTEN Struktur (build_testset.self_written_structure), nicht auf der
Echtstruktur einer fremden Quelle, und sein Fliesstext kommt aus dem
geschlossenen Wortschatz desselben Erzeugers. Damit gehoert jede Zeile diesem
Repository, und die Lizenz ist dieselbe wie die des Repositories:
AGPL-3.0-or-later. Eine Quelle wird hier nie gelesen, auch nicht als Sperrliste:
die Sperrliste des Testsatzes zieht ihre Woerter aus den Quelldokumenten, und ein
Lauf in CI hat diese Dokumente nicht.

**Warum das Gold hier im Baum stehen darf.** Es sind Kunstpersonen in selbst
verfassten Texten, also steht ci/corpus/ci_corpus.json mit Spannen, Kategorien,
Namensherkunft und Fallenzielen neben den Dateien. Die Hygieneregel bleibt
trotzdem: in TESTMELDUNGEN stehen Fingerabdruecke und Kategorien, nie Werte
(T-04-21).

**Was woher kommt.** Geschrieben wird von LibreOffice und Tesseract, nie von
einer Bibliothek, die das Produkt auch zum Schwaerzen nimmt; gelesen wird zur
Positivkontrolle mit pdfminer.six beziehungsweise zipfile plus XML. Beides laeuft
ueber build_testset.py, damit dieses Korpus wirklich aus demselben Erzeuger kommt
und nicht aus einem Nachbau, der daneben altert.

**Die Aufloesung der Scan-Seiten ist gemessen, nicht geraten.** Der volle
Testsatz rendert A4 mit 300 Punkten je Zoll; seine Scan-PDF wiegen gemessen
296.799 bis 447.913 Byte (ci/corpus/testset_manifest.json) und reissen damit die
Grenze von 200 kB je Datei. Dieses Korpus rendert deshalb mit der halben Kante
(SCAN_PAGE_PIXELS, 150 Punkte je Zoll); die Groesse steht im Manifest und die
Positivkontrolle laeuft auf derselben Datei, die eingecheckt wird.

Zeilen im Lauf-Log:

    CI-CORPUS-DOC id=<id> language=<l> format=<f> doctype=<t> spans=<n> traps=<n> bytes=<n> ms=<n> result=<w>
    CI-CORPUS-BLOCKED cell=<cell> reason=<grund>
    CI-CORPUS-TOTAL documents=<n> blocked=<n> spans=<n> bytes=<n> ms=<n>

Exit 2 fuer falsche Argumente, ein fehlendes Werkzeug oder ein Dokument, das die
Positivkontrolle nicht besteht. Exit 3, wenn eine Zelle wegen einer GEMESSENEN
fehlenden Voraussetzung leer geblieben ist (etwa eine fehlende Sprachdatei der
Texterkennung): dann steht das Manifest mit allem, was wirklich entstanden ist,
und jede leere Zelle steht mit ihrem Grund darin. Sonst 0.
"""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
BUILDER: Final = HERE / "build_testset.py"
#: Wohin die Dokumente gehen. Dieses eine Korpus liegt mit Absicht IM Baum; das
#: Groessenbudget und die Lizenzpruefung dazu stehen in
#: backend/tests/test_ci_corpus_budget.py.
FOLDER: Final = HERE / "ci_corpus"
MANIFEST: Final = HERE / "ci_corpus.json"

#: Die Lizenz jeder Datei dieses Korpus: die des Repositories, weil jede Zeile ihm gehoert.
LICENCE: Final = "AGPL-3.0-or-later"
#: Die Stufe dieser Dateien im Sinne des Leck-Zoos: A heisst, ein Rezept baut sie
#: auf jedem Rechner neu. Stufe C bleibt lokal und kommt nie in den Baum.
STAGE: Final = "A"
PLAN: Final = "04-16"

#: Die vier Dokumenttypen dieses Korpus (Plan 04-16); der volle Testsatz traegt sieben.
DOCTYPES: Final = ("bescheid", "urteil", "ifg_antwort", "buergerbrief")
#: A4 mit 150 Punkten je Zoll. Gemessen am 22.12.2026: mit den 300 Punkten des
#: Testsatzes wiegt eine Scan-PDF dieses Erzeugers 296.799 bis 447.913 Byte und
#: reisst die Grenze von 200 kB; mit dieser Kante bleibt sie darunter UND die
#: Texterkennung findet weiterhin jede Gold-Spanne (Positivkontrolle je Datei).
SCAN_PAGE_PIXELS: Final = (1240, 1754)
#: Der Teil, der im Dokumentnamen und im Manifest steht. Dieses Korpus gehoert
#: weder zum Entwicklungsteil noch zum Holdout des Testsatzes, es steht daneben.
PART: Final = "ci"
VERSION_TIMEOUT_S: Final = 120.0


class Refused(Exception):
    """Ein Grund, diesen Lauf nicht zu Ende zu fuehren."""


@cache
def builder() -> ModuleType:
    """ci/corpus/build_testset.py, geladen ueber seinen Pfad (nie als Paket)."""
    spec = importlib.util.spec_from_file_location("build_testset", BUILDER)
    if spec is None or spec.loader is None:
        raise Refused(f"{BUILDER.name} liess sich nicht laden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True, slots=True)
class Job:
    """Ein zu bauendes Dokument dieses Korpus."""

    language: str
    fmt: str
    doctype: str

    @property
    def doc_id(self) -> str:
        return f"ci-{self.language}-{self.fmt}-{self.doctype}"

    @property
    def cell(self) -> str:
        return f"{PART}/{self.language}/{self.fmt}"


def jobs() -> tuple[Job, ...]:
    """Die zwoelf Dokumente: je Sprache vier, ueber die vier Formate und die vier Typen.

    Der Dokumenttyp wandert je Sprache um eine Stelle weiter (lateinisches
    Quadrat). Dadurch traegt JEDE Sprache alle vier Typen und JEDES Format alle
    vier Typen, und keine Zelle des kleinen Korpus wiederholt eine andere.
    """
    module = builder()
    languages = tuple(module.LANGUAGES)
    formats = tuple(module.sampling()["formats"])
    if len(formats) != len(DOCTYPES):
        raise Refused(f"dieses Korpus rechnet mit {len(DOCTYPES)} Formaten, sampling.json nennt {len(formats)}")
    return tuple(
        Job(language, fmt, DOCTYPES[(number + place) % len(DOCTYPES)])
        for number, language in enumerate(languages)
        for place, fmt in enumerate(formats)
    )


def blocked_cells() -> dict[str, str]:
    """Je Zelle, die eine gemessene fehlende Voraussetzung leer laesst, ihr Grund."""
    module = builder()
    found: dict[str, str] = {}
    for job in jobs():
        if job.fmt != module.SCAN_FORMAT:
            continue
        reason = module.missing_ocr_data(job.language)
        if reason:
            found[job.cell] = reason
    return found


def scan_document(made: Any, work: Path) -> tuple[str, bytes]:
    """Die Scan-PDF dieses Korpus: LibreOffice rendert die Seiten, Tesseract legt den Text darueber.

    Derselbe Weg wie im Testsatz, nur mit der halben Kante je Seite: die
    Bildgroesse ist der einzige Hebel, der eine Scan-PDF unter die Grenze von
    200 kB bringt, ohne die Seitenzahl eines Dokuments zu beschneiden.
    """
    module = builder()
    width, height = SCAN_PAGE_PIXELS
    options = f'png:writer_png_Export:{{"PixelWidth":{{"type":"long","value":{width}}},'
    options += f'"PixelHeight":{{"type":"long","value":{height}}}}}'
    images: list[Path] = []
    for number, page in enumerate(module.pages_of(made.blocks), start=1):
        source = work / f"{made.doc_id}-{number:02d}.rtf"
        source.write_text(module.rtf_of(page), encoding="utf-8", newline="\n")
        result, data = module.soffice_convert(source, options, "png")
        if result != "ok":
            return (result, b"")
        image = work / f"{made.doc_id}-{number:02d}.png"
        image.write_bytes(data)
        images.append(image)
    if not images:
        return ("no_output", b"")
    return module.tesseract_pdf(images, work, made.language)


def write_document(made: Any, work: Path) -> tuple[str, bytes]:
    """Die Datei eines Dokuments; die Scan-PDF mit der Aufloesung dieses Korpus."""
    module = builder()
    if made.fmt == module.SCAN_FORMAT:
        return scan_document(made, work)
    return module.write_document(made, work)


def one(job: Job, folder: Path, work: Path) -> dict[str, Any]:
    """Ein Dokument: bauen, schreiben, Positivkontrolle, Manifestzeile.

    Ein Dokument, das die Positivkontrolle nicht besteht, wird nie nachgebessert
    und hier auch nicht durch ein anderes ersetzt: dieses Korpus hat zwoelf feste
    Zellen, und eine stillschweigend getauschte waere eine Zahl ohne Herkunft.
    Der Lauf bricht stattdessen ab und nennt die Kategorien der fehlenden Spannen.
    """
    module = builder()
    started = time.monotonic()
    structure = module.self_written_structure(job.doctype, job.language)
    made = module.draft(job.doc_id, job.doctype, job.fmt, PART, structure, frozenset(), 0, job.language)
    # _inserted und _counts kommen aus demselben Erzeuger statt aus einem Nachbau daneben:
    # ein zweiter Zaehler wuerde irgendwann anders zaehlen als der Testsatz.
    inserted = module._inserted(made)
    foreign = module.foreign_words(made.text, inserted, job.language)
    if foreign:
        raise Refused(f"{job.doc_id} traegt die fremden Woerter {sorted(set(foreign))[:5]}")
    strange = module.german_findings(made.text, inserted) if job.language != module.LANGUAGE else ()
    if strange:
        raise Refused(f"{job.doc_id} traegt deutsche Merkmale: {sorted(set(strange))[:5]}")
    marks = module.mark_findings(made.text, inserted, job.language)
    if marks:
        raise Refused(f"{job.doc_id} hat die Zeichen seiner Sprache verloren: {sorted(set(marks))[:5]}")
    module.spans_of(made)  # die Formpruefung jeder Spanne durch metrics.Span

    result, data = write_document(made, work)
    suffix = module.SCAN_SUFFIX if job.fmt == module.SCAN_FORMAT else module.EXPORTS[job.fmt][1]
    name = f"{job.doc_id}.{suffix}"
    if result != "ok" or not data:
        say(job, 0, 0, result, int((time.monotonic() - started) * 1000))
        raise Refused(f"{job.doc_id} entstand nicht ({result})")
    target = folder / name
    target.write_bytes(data)
    ok, found, missing = module.control(made, module.extracted_text(target, job.fmt))
    if not ok:
        target.unlink(missing_ok=True)
        say(job, found, len(data), "control_failed:" + "+".join(missing), int((time.monotonic() - started) * 1000))
        raise Refused(f"{job.doc_id} bestand die Positivkontrolle nicht, es fehlen {missing}")
    say(job, len(made.gold), len(data), "ok", int((time.monotonic() - started) * 1000), len(made.zones))
    return {
        "name": name,
        "doc_id": job.doc_id,
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "licence": LICENCE,
        "language": job.language,
        "format": job.fmt,
        "doctype": job.doctype,
        "part": PART,
        "origin": {
            "stage": STAGE,
            "plan": PLAN,
            "structure_source": structure.origin,
            "source_id": structure.source_id,
            "tool": "tesseract" if job.fmt == module.SCAN_FORMAT else "libreoffice",
        },
        "gold_spans": len(made.gold),
        "gold_counts": module._counts(mark.category for mark in made.gold),
        "origin_counts": module._counts(mark.origin for mark in made.gold),
        "trap_counts": module._counts(mark.trap for mark in made.zones),
        "gold": [
            {
                "start": mark.start,
                "end": mark.end,
                "text": mark.text,
                "category": mark.category,
                "origin": mark.origin,
            }
            for mark in made.gold
        ],
        "traps": [
            {"start": mark.start, "end": mark.end, "target": mark.target, "trap": mark.trap} for mark in made.zones
        ],
    }


def say(job: Job, spans: int, size: int, result: str, ms: int, traps: int = 0) -> None:
    print(
        f"CI-CORPUS-DOC id={job.doc_id} language={job.language} format={job.fmt} doctype={job.doctype} "
        f"spans={spans} traps={traps} bytes={size} ms={ms} result={result.replace(' ', '_')}",
        flush=True,
    )


def build(folder: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Das Korpus bauen: Dateien nach folder, Manifestzeilen und leere Zellen zurueck."""
    skipped = blocked_cells()
    folder.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    work = Path(tempfile.mkdtemp(prefix="ci-corpus-work-"))
    try:
        for job in jobs():
            reason = skipped.get(job.cell, "")
            if reason:
                print(f"CI-CORPUS-BLOCKED cell={job.cell} reason={reason}", flush=True)
                continue
            rows.append(one(job, folder, work))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return (rows, skipped)


def version_binary(path: str) -> str:
    """Welche Datei nach der Version gefragt wird.

    Gemessen am 22.12.2026 auf diesem Rechner: `soffice.exe --version` kehrt unter
    Windows NIE zurueck (zweimal in die Zeitgrenze gelaufen, keine Ausgabe), weil
    die .exe nur startet und sich abhaengt. Die Begleitdatei soffice.com derselben
    Installation antwortet sofort ("LibreOffice 26.2.4.2 0229ac93..."). Eine
    Version, die in eine Zeitgrenze laeuft, waere hier keine Messung, sondern
    zwei verlorene Minuten je Lauf.
    """
    held = Path(path)
    sibling = held.with_suffix(".com")
    if held.suffix.lower() == ".exe" and sibling.is_file():
        return str(sibling)
    return path


def tool_version(argv: list[str]) -> str:
    """Die erste Zeile der Versionsausgabe eines Werkzeugs, gemessen statt angenommen."""
    try:
        done = subprocess.run(  # noqa: S603 - festes Kommando, der Pfad kommt aus der Umgebung dieses Skripts
            argv,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=VERSION_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return f"nicht gemessen ({type(error).__name__})"
    lines = [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    return lines[0] if lines else "nicht gemessen (keine Ausgabe)"


def tools() -> dict[str, str]:
    """Die beiden fremden Werkzeuge dieses Laufs mit ihrer gemessenen Version."""
    module = builder()
    soffice = module.tool(module.SOFFICE_ENV, module.DEFAULT_SOFFICE)
    tesseract = module.tool(module.TESSERACT_ENV, module.DEFAULT_TESSERACT)
    return {
        "libreoffice": tool_version([version_binary(soffice), "--version"]),
        "tesseract": tool_version([version_binary(tesseract), "--version"]),
    }


def write_manifest(rows: list[dict[str, Any]], skipped: dict[str, str], target: Path = MANIFEST) -> None:
    """Das Manifest neben den Dateien: Lizenz, Herkunft, Gold und die leeren Zellen mit Grund."""
    module = builder()
    held = {
        "about": (
            "Das kleine lizenzklare Korpus des CI-Laufs (Plan 04-16), gebaut von "
            "ci/corpus/build_ci_corpus.py. Jede Datei steht auf einer selbst verfassten Struktur, "
            "deshalb liegt sie unter der Lizenz dieses Repositories und darf im Baum liegen. Das "
            "Gold steht hier MIT seinem Wert, weil es Kunstpersonen in selbst verfassten Texten "
            "sind; in Testmeldungen stehen trotzdem nur Fingerabdruecke und Kategorien. Das "
            "Groessenbudget dieses Verzeichnisses ist eine Zahl und ein Test: "
            "backend/tests/test_ci_corpus_budget.py."
        ),
        "plan": PLAN,
        "licence": LICENCE,
        "built_on": datetime.now(UTC).date().isoformat(),
        "seed": int(module.sampling()["seed"]),
        "tools": tools(),
        "scan_page_pixels": list(SCAN_PAGE_PIXELS),
        "languages": list(module.LANGUAGES),
        "formats": list(module.sampling()["formats"]),
        "doctypes": list(DOCTYPES),
        "documents": len(rows),
        "gold_spans": sum(int(row["gold_spans"]) for row in rows),
        "bytes": sum(int(row["bytes"]) for row in rows),
        "blocked_cells": dict(sorted(skipped.items())),
        "files": sorted(rows, key=lambda row: str(row["name"])),
    }
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    os.replace(temporary, target)


def main(argv: list[str]) -> int:
    started = time.monotonic()
    if len(argv) > 1:
        sys.stderr.write(f"usage: python -I {Path(__file__).name} [outdir]\n")
        return 2
    folder = Path(argv[0]).resolve() if argv else FOLDER
    # Das Manifest liegt immer NEBEN seinen Dateien. Beim Lauf ohne Argument ist
    # das genau ci/corpus/ci_corpus.json; ein Probelauf in einen anderen Ordner
    # schreibt sein eigenes Manifest und ueberschreibt nie das des Baums mit
    # Zeilen ueber Dateien, die dort gar nicht liegen.
    target = folder.parent / MANIFEST.name
    try:
        rows, skipped = build(folder)
        write_manifest(rows, skipped, target)
    except Refused as refusal:
        sys.stderr.write(f"abgewiesen ({refusal})\n")
        return 2
    except OSError as error:
        sys.stderr.write(f"der Lauf brach ab ({type(error).__name__})\n")
        return 2
    print(
        f"CI-CORPUS-TOTAL documents={len(rows)} blocked={len(skipped)} "
        f"spans={sum(int(row['gold_spans']) for row in rows)} bytes={sum(int(row['bytes']) for row in rows)} "
        f"ms={int((time.monotonic() - started) * 1000)}",
        flush=True,
    )
    if skipped:
        sys.stderr.write(
            "Zellen blieben wegen einer gemessenen fehlenden Voraussetzung leer:\n"
            + "\n".join(f"{cell}: {reason}" for cell, reason in sorted(skipped.items()))
            + "\n"
        )
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
