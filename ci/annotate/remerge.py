"""Die Neuauswertung eines eingefrorenen Laufs gegen ein neues Gold, ohne Aufruf (Plan 04-27).

usage: python -I ci/annotate/remerge.py --run-archive PATH --holdout-archive PATH
                                        --development-gold PATH --workdir PATH --out PATH
                                        --reason TEXT --commit SHA --run-url URL

**Warum eine Neuauswertung genuegt.** Die Fremdmodelle haben das Gold nie gesehen; ihre
Antworten haengen nur an den Dokumenten. Solange die Dokumente Byte fuer Byte dieselben
sind, ist die Auswertung der eingefrorenen Antworten gegen das neue Gold dieselbe
Gegenprobe wie ein neuer Lauf, nur ohne Kosten und ohne die Streuung eines zweiten
Aufrufs. Dieses Modul ruft deshalb nie ein Modell: es liest den Laufordner ueber
ask_models.replay, und es importiert keine Netzbibliothek.

Die Reihenfolge ist der Vertrag, und jeder Schritt bricht ab, bevor der naechste beginnt:

    1. Arbeits- und Ausgabeordner liegen ausserhalb dieses Baums, der Arbeitsordner ist
       leer, Commit (40 Hexzeichen) und Lauf (Actions-Adresse dieses Repositories) sind
       genannt, und kein Schluessel eines Modells liegt in der Umgebung.
    2. Gewogen wird alles, was ohne Schluessel zu wiegen ist: run.sealed gegen seine Zeile
       in ci/annotate/runs.sha256, das Holdout-Archiv gegen ci/eval/holdout.sha256, das
       Gold des Entwicklungsteils gegen gold_file in ci/corpus/local_manifest.json. Ein
       falsches Stueck endet hier, ohne Registerzeile.
    3. Erst dann kommt der Schluessel aus dem Tresor (key_from_environment), und beide
       Wege des Schluessels verlassen danach die Umgebung dieses Prozesses. Der Tresor
       oeffnet das Archiv und den Laufordner, je mit genau einer Registerzeile; ihre
       Abschrift liegt sofort im Ausgabeordner.
    4. Der Laufordner wird gegen sein SHA256SUMS geprueft und dessen sha256 gegen die
       Zeile SHA256SUMS in runs.sha256.
    5. Die Dokumentbindung: jedes Dokument des Archivs traegt den sha256, den der Lauf
       vor dem Versand geprueft hat (request.json; fehlt er dort, die Manifestzeile), und
       das Archiv traegt kein Dokument, das der Lauf nicht sah. Eine Abweichung endet mit
       Exit 2 vor der Zusammenfuehrung.
    6. Jede Goldzeile ist von der Form 2 (Lesertext-Koordinaten des Erzeugers).
    7. replay mit dem Leser des Erzeugers (holdout_run.read_document), gold_in_text,
       merge. Dazu G-4 (Gold ohne Modelltreffer, je Spanne genau eine Ursache), G-5
       (Kanarienpraefix und Marker des Leck-Zoos ueber das Gold aller drei Teile und alle
       Antworten, mit Positivkontrolle) und die Kosten des Laufs aus der usage jeder
       eingefrorenen Antwort.

**Was hinausgeht.** Das Log traegt nur Zahlen, Kategorienamen und sha256; der Bericht
(remerge-report.json) passiert vorher assert_only_aggregates des Tresors. Die Vorlage fuer
den Owner mit Wortlaut liegt nur im Ausgabeordner ausserhalb des Baums, im Log steht ihr
sha256. Der Klartext im Arbeitsordner wird am Ende geloescht, auch nach einem Abbruch.

**Die Ursachen von G-4**, in dieser Reihenfolge, die erste passende zaehlt:

    unplaced     die Goldzeile hat keine Stelle im Lesertext (coords source oder die
                 Lesart steht nicht an ihrer Stelle); kein Modell kann sie treffen
    leseform     die Lesart weicht vom Wert ab (Texterkennung, Diakritika)
    folgestelle  eine Folgestelle (occurrence > 0), etwa die Kopfzeile auf Seite 2
    nachbar      ein Modell nennt an dieser Stelle etwas, nur in anderer Kategorie
    kurz         ein Wert von hoechstens SHORT_CHARS Zeichen (Hausnummer, Initiale)
    sonst        nichts davon

Exit 2 fuer jede Abweisung und fuer G-5 groesser 0, sonst 0. Importe: nur die
Standardbibliothek; Tresor, Lauf, Erzeuger, Abgleich und Zusammenfuehrung werden ueber ihren
Pfad geladen, wie in holdout_run.py.
"""

import argparse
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
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parents[1]
#: Die eingefrorenen sha256 von Lauf 2 (Plan 04-20): run.sealed und SHA256SUMS.
RUNS_FILE: Final = HERE / "runs.sha256"
RUN_SEALED: Final = "run.sealed"
RUN_SUMS: Final = "SHA256SUMS"
#: Das Gold des CI-Korpus steht mit seinem Wert im Baum (Kunstpersonen, Plan 04-16).
CI_CORPUS: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus.json"
ZOO_CLASSES: Final = REPO_ROOT / "ci" / "zoo" / "classes.json"
ARCHIVE_MANIFEST: Final = "manifest.json"
ARCHIVE_GOLD: Final = "gold.jsonl"
DOCUMENTS: Final = "documents"
RUN_DIR: Final = "run"
TESTSET: Final = "testset"
#: Was in den Ausgabeordner geht.
OPENING_LINES: Final = "opening-lines.jsonl"
REPORT: Final = "remerge-report.json"
OWNER_TEMPLATE: Final = "owner-vorlage-04-27.json"
#: Kurz heisst: hoechstens so viele Zeichen (Hausnummer "12a", Initiale "A.").
SHORT_CHARS: Final = 4
#: Linker Kontext einer Nennung fuer merge(), so lang wie der Prompt ihn verlangt.
CONTEXT_CHARS: Final = 20
#: Wie viel Umgebung eine Zeile der lokalen Vorlage zeigt, je Seite.
TEMPLATE_CONTEXT_CHARS: Final = 40
CAUSES: Final = ("unplaced", "leseform", "folgestelle", "nachbar", "kurz", "sonst")
REST_KINDS: Final = ("at_gold", "trap", "gold_value", "gold_part", "other")
COMMIT_SHAPE: Final = re.compile(r"\A[0-9a-f]{40}\Z")
RUN_URL: Final = re.compile(r"\Ahttps://github\.com/street1983nk/nextcloud-pii-redaction/actions/runs/[0-9]+\Z")


class RemergeRefused(ValueError):
    """Alles, was die Neuauswertung beendet, bevor ein Ergebnis entsteht."""


def say(line: str) -> None:
    print(line, flush=True)


def _module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RemergeRefused(f"{path.name} kann nicht geladen werden")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def runner() -> ModuleType:
    """holdout_run.py: sein Leser ist der von Lauf 2, seine Lader teilen Tresor und Lauf."""
    return _module("ci_annotate_holdout_run", HERE.joinpath("holdout_run.py"))


def vault() -> ModuleType:
    return runner().vault()


def ask() -> ModuleType:
    return runner().ask()


def builder() -> ModuleType:
    return runner().builder()


def matcher() -> ModuleType:
    return runner().matcher()


def sealer() -> ModuleType:
    return runner().sealer()


@functools.cache
def merger() -> ModuleType:
    return _module("ci_annotate_merge", HERE.joinpath("merge.py"))


def read_document(path: Path) -> str:
    """Der Leser von Lauf 2: der des Erzeugers (holdout_run.read_document)."""
    return str(runner().read_document(path))


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest() -> Any:
    return json.loads(Path(ask().LOCAL_MANIFEST).read_text(encoding="utf-8"))


def pinned_runs() -> dict[str, str]:
    """Die Zeilen von runs.sha256: Dateiname -> sha256; beide muessen dastehen."""
    found: dict[str, str] = {}
    for line in RUNS_FILE.read_text(encoding="utf-8").splitlines():
        value, _, name = line.strip().partition("  ")
        if name:
            found[name] = value
    if sorted(found) != sorted((RUN_SEALED, RUN_SUMS)):
        raise RemergeRefused(f"{RUNS_FILE.name} nennt nicht genau {RUN_SEALED} und {RUN_SUMS}")
    return found


# -- G-5: der Kanarienpraefix und die Marker des Leck-Zoos ------------------------------------------


def needles() -> tuple[str, list[str]]:
    """Der Praefix und jeder Marker aus ci/zoo/classes.json; jeder Marker beginnt mit dem Praefix."""
    held = json.loads(ZOO_CLASSES.read_text(encoding="utf-8"))
    canary = str(held.get("canary", ""))
    markers = sorted({str(value) for entry in held["entries"] for value in entry.get("markers", {}).values()})
    if not canary or not markers or any(not marker.startswith(canary) for marker in markers):
        raise RemergeRefused(f"{ZOO_CLASSES.name} traegt keinen Praefix, der jeden Marker anfuehrt")
    return (canary, markers)


def count_needles(values: Iterable[str], canary: str, markers: Sequence[str]) -> dict[str, int]:
    """Werte, Vorkommen des Praefixes und Vorkommen eines Markers; ein leerer Wert zaehlt nicht."""
    counted = {"values": 0, "canary": 0, "markers": 0}
    for value in values:
        if not value:
            continue
        counted["values"] += 1
        counted["canary"] += value.count(canary)
        counted["markers"] += sum(value.count(marker) for marker in markers)
    return counted


def _row_values(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    return [str(row.get(field) or "") for row in rows for field in ("text", "read")]


def ci_gold_values() -> list[str]:
    """Wert und Lesart jeder Goldzeile des CI-Korpus."""
    held = json.loads(CI_CORPUS.read_text(encoding="utf-8"))
    return _row_values(entry for item in held["files"] for entry in item.get("gold", []))


def jsonl_rows(raw: bytes) -> list[dict[str, Any]]:
    return [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]


def gold_values(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    return _row_values(row for row in rows if row.get("type") == "gold")


def answer_values(folder: Path, documents: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """Je Modellart jeder Antwortwert samt linkem Kontext, aus jeder Antwortdatei des Laufs.

    Auch eine ersetzte Antwort wird gezaehlt; eine, die sich nicht als Nutzlast lesen
    laesst, zaehlt als ein Wert mit ihrem ganzen Text.
    """
    module = ask()
    by_name = {model.name: model for model in module.MODELS}
    found: dict[str, list[str]] = {model.kind: [] for model in module.MODELS}
    for document in documents:
        for asked in document["requests"]:
            model = by_name[str(asked["model"])]
            text = folder.joinpath(str(asked["response_file"])).read_text(encoding="utf-8")
            try:
                payload = module.answer_of(model, json.loads(text))
            except (module.RunFailed, ValueError):
                found[model.kind].append(text)
                continue
            for item in payload["findings"]:
                found[model.kind] += [str(item.get("text") or ""), str(item.get("left_context") or "")]
    return found


# -- G-4: Gold ohne Modelltreffer -------------------------------------------------------------------


Spot = tuple[str, int, int, str]


def _overlap(doc_id: str, start: int, end: int, other: Spot) -> bool:
    return other[0] == doc_id and start < other[2] and other[1] < end


def hit_by(entry: Mapping[str, Any], spans: Iterable[Spot]) -> bool:
    """Ein Modell nennt die Stelle in derselben Kategorie: ein Zeichen Ueberlappung genuegt."""
    doc_id, start, end = str(entry["doc_id"]), int(entry["start"]), int(entry["end"])
    return any(span[3] == str(entry["category"]) and _overlap(doc_id, start, end, span) for span in spans)


def cause_of(entry: Mapping[str, Any], placed: bool, spans: Iterable[Spot]) -> str:
    """Die eine Ursache einer Gold-Spanne ohne Treffer; die erste passende aus CAUSES zaehlt."""
    if not placed:
        return "unplaced"
    if str(entry.get("read", "")) != str(entry["text"]):
        return "leseform"
    if int(entry.get("occurrence", 0)) > 0:
        return "folgestelle"
    doc_id, start, end = str(entry["doc_id"]), int(entry["start"]), int(entry["end"])
    if any(_overlap(doc_id, start, end, span) for span in spans):
        return "nachbar"
    if len(str(entry["text"])) <= SHORT_CHARS:
        return "kurz"
    return "sonst"


def rest_kind(
    doc_id: str,
    start: int,
    end: int,
    text: str,
    gold: Sequence[Mapping[str, Any]],
    zones: Sequence[Mapping[str, Any]],
) -> str:
    """Was eine Kandidaten- oder Widerspruchszeile beruehrt, als Wort aus REST_KINDS.

    at_gold: eine Gold-Stelle; trap: eine Falle des Erzeugers (Regel A); gold_value:
    derselbe Wert wie eine Goldzeile des Dokuments, an anderer Stelle (frueher Regel B);
    gold_part: ein Teil eines Gold-Werts, etwa der Nachname allein (frueher Regel C).
    """
    own = [entry for entry in gold if str(entry["doc_id"]) == doc_id]
    if any(_overlap(doc_id, start, end, (doc_id, int(entry["start"]), int(entry["end"]), "")) for entry in own):
        return "at_gold"
    for zone in zones:
        if _overlap(doc_id, start, end, (str(zone["doc_id"]), int(zone["start"]), int(zone["end"]), "")):
            return "trap"
    values = {str(entry.get(field) or "") for entry in own for field in ("text", "read")} - {""}
    if text in values:
        return "gold_value"
    if len(text) >= 2 and any(text in value for value in values):
        return "gold_part"
    return "other"


# -- die Abweisungen vor jeder Oeffnung --------------------------------------------------------------


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Neuauswertung eines eingefrorenen Laufs (Plan 04-27).")
    parser.add_argument("--run-archive", type=Path, required=True, help="run.sealed des Laufs")
    parser.add_argument("--holdout-archive", type=Path, required=True, help="das versiegelte Holdout-Archiv")
    parser.add_argument("--development-gold", type=Path, required=True, help="gold.jsonl des Entwicklungsteils")
    parser.add_argument("--workdir", type=Path, required=True, help="Arbeitsordner ausserhalb des Baums")
    parser.add_argument("--out", type=Path, required=True, help="Ausgabeordner ausserhalb des Baums")
    parser.add_argument("--reason", required=True, help="warum geoeffnet wird; geht ins Register")
    parser.add_argument("--commit", required=True, help="der Stand dieses Werkzeugs, 40 Hexzeichen")
    parser.add_argument("--run-url", required=True, help="der Lauf, dessen Antworten ausgewertet werden")
    return parser.parse_args(list(argv))


def preflight(options: argparse.Namespace) -> None:
    for name, folder in (("--workdir", options.workdir), ("--out", options.out)):
        if runner().inside_tree(folder):
            raise RemergeRefused(f"{name} liegt in diesem Baum; Klartext und Antworten gehoeren nie hinein")
    if options.workdir.exists() and any(options.workdir.iterdir()):
        raise RemergeRefused("der Arbeitsordner traegt schon etwas; jede Neuauswertung beginnt leer")
    if any(options.out.joinpath(name).exists() for name in (OPENING_LINES, REPORT, OWNER_TEMPLATE)):
        raise RemergeRefused("der Ausgabeordner traegt schon eine Neuauswertung; jede beginnt leer")
    if not options.reason.strip():
        raise RemergeRefused("eine Oeffnung ohne Grund laesst keine brauchbare Spur")
    if not COMMIT_SHAPE.match(options.commit):
        raise RemergeRefused("--commit muss 40 Hexzeichen tragen, damit die Registerzeile ihren Stand nennt")
    if not RUN_URL.match(options.run_url):
        raise RemergeRefused("--run-url muss der Actions-Lauf dieses Repositories sein, dessen Antworten zaehlen")
    present = [model.name for model in ask().MODELS if os.environ.get(model.key_var)]
    if present:
        raise RemergeRefused(f"der Schluessel von {', '.join(present)} liegt in der Umgebung; hier ruft niemand")
    needles()


def weigh(options: argparse.Namespace) -> tuple[bytes, bytes, str, dict[str, str]]:
    """Alles wiegen, was ohne Schluessel zu wiegen ist; ein falsches Stueck endet ohne Registerzeile."""
    pins = pinned_runs()
    run_blob = options.run_archive.read_bytes()
    holdout_blob = options.holdout_archive.read_bytes()
    pinned = vault().pinned_digest()
    development = digest(options.development_gold.read_bytes())
    expected = str(manifest().get("gold_file", {}).get("sha256", ""))
    checks = (
        ("run", run_blob, pins[RUN_SEALED]),
        ("holdout", holdout_blob, pinned),
    )
    wrong = 0
    for name, blob, wanted in checks:
        found = digest(blob)
        wrong += found != wanted
        say(
            f"REMERGE-WEIGH archive={name} bytes={len(blob)} sha256={found} "
            f"pinned={'ok' if found == wanted else 'differs'}"
        )
    wrong += development != expected
    say(f"REMERGE-DEVELOPMENT-GOLD sha256={development} pinned={'ok' if development == expected else 'differs'}")
    if wrong:
        raise RemergeRefused(f"{wrong} Stueck(e) sind nicht die festgehaltenen; nichts wurde geoeffnet")
    return (run_blob, holdout_blob, pins[RUN_SEALED], pins)


# -- die zwei Oeffnungen -----------------------------------------------------------------------------


def open_one(
    blob: bytes, key: bytes, expected: str | None, reason: str, options: argparse.Namespace, lines: list[str]
) -> bytes:
    """Eine Oeffnung mit genau einer Registerzeile; ihre Abschrift sofort in den Ausgabeordner."""
    module = vault()
    register = Path(module.OPENINGS_FILE)
    before = register.read_text(encoding="utf-8") if register.is_file() else ""
    plain = module.open_sealed(blob, key, expected, reason, run_url=options.run_url, commit=options.commit)
    after = register.read_text(encoding="utf-8")
    grown = [line for line in after[len(before) :].splitlines() if line.strip()]
    if not module.has_only_grown(before, after) or len(grown) != 1:
        raise RemergeRefused("die Oeffnung hat das Register nicht um genau eine Zeile wachsen lassen")
    lines.append(grown[0])
    options.out.mkdir(parents=True, exist_ok=True)
    options.out.joinpath(OPENING_LINES).write_text(
        "".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n"
    )
    total = len([line for line in after.splitlines() if line.strip()])
    say(f"REMERGE-REGISTER archive={digest(blob)} grown=1 lines={total}")
    return bytes(plain)


def take_key() -> bytes:
    """Der Schluessel aus dem Tresor; danach verlassen beide Wege die Umgebung dieses Prozesses."""
    module = vault()
    key = bytes(module.key_from_environment())
    for name in (module.KEY_VAR, module.KEY_FILE_VAR):
        os.environ.pop(name, None)
    return key


def unpack_run(plain: bytes, folder: Path, pins: Mapping[str, str]) -> None:
    """Den Laufordner auspacken, gegen sein SHA256SUMS und dieses gegen runs.sha256 pruefen."""
    folder.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive.getmembers():
            name = member.name
            if not member.isfile() or "/" in name or "\\" in name or name in ("", ".", ".."):
                raise RemergeRefused("der Laufordner traegt einen Eintrag, der keine einfache Datei ist")
            held = archive.extractfile(member)
            if held is None:
                raise RemergeRefused("ein Eintrag des Laufordners laesst sich nicht lesen")
            folder.joinpath(name).write_bytes(held.read())
    different = ask().verify_sums(folder)
    sums = digest(folder.joinpath(RUN_SUMS).read_bytes()) if folder.joinpath(RUN_SUMS).is_file() else ""
    files = len([path for path in folder.iterdir() if path.is_file()])
    say(
        f"REMERGE-RUN files={files} sums={'differs' if different else 'ok'} sums_sha256={sums or 'none'} "
        f"pinned={'ok' if sums == pins[RUN_SUMS] else 'differs'}"
    )
    if different or sums != pins[RUN_SUMS]:
        raise RemergeRefused("der Laufordner ist nicht der eingefrorene; keine Zusammenfuehrung")


def unpack_holdout(plain: bytes) -> tuple[dict[str, bytes], bytes]:
    """Die Dokumente (Dateiname -> Bytes) und gold.jsonl, nur im Speicher."""
    documents: dict[str, bytes] = {}
    gold = b""
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive.getmembers():
            held = archive.extractfile(member) if member.isfile() else None
            if held is None:
                raise RemergeRefused("das Archiv traegt einen Eintrag, der keine Datei ist")
            if member.name == ARCHIVE_MANIFEST:
                continue
            if member.name == ARCHIVE_GOLD:
                gold = held.read()
                continue
            parts = PurePosixPath(member.name).parts
            if len(parts) != 2 or parts[0] != DOCUMENTS or parts[1] in (".", ".."):
                raise RemergeRefused("das Archiv traegt einen Eintrag ausserhalb von documents/")
            documents[parts[1]] = held.read()
    if not gold:
        raise RemergeRefused(f"das Archiv traegt kein {ARCHIVE_GOLD}")
    return (documents, gold)


# -- die Bindung und die Zusammenfuehrung ------------------------------------------------------------


def bind(request: Sequence[Mapping[str, Any]], documents: Mapping[str, bytes]) -> dict[str, int]:
    """Jedes Dokument des Archivs gegen den sha256, den der Lauf vor dem Versand geprueft hat."""
    rows = ask().rows_by_path(manifest())
    names: set[str] = set()
    bound = 0
    for document in request:
        path = PurePosixPath(str(document["path"]))
        if path.is_absolute() or ".." in path.parts or path.name in names:
            raise RemergeRefused("der Lauf nennt einen Pfad, der kein einfacher, eindeutiger Ort ist")
        names.add(path.name)
        expected = str(document.get("sha256") or rows.get(str(document["path"]), {}).get("sha256", ""))
        data = documents.get(path.name)
        bound += bool(expected) and data is not None and digest(data) == expected
    unknown = len(set(documents) - names)
    ok = bool(request) and bound == len(request) and unknown == 0
    say(f"REMERGE-BIND documents={len(request)} bound={bound} result={'ok' if ok else 'fail'} unknown={unknown}")
    if not ok:
        raise RemergeRefused("ein Dokument ist nicht das, das der Lauf gesehen hat; keine Zusammenfuehrung")
    return {"documents": len(request), "bound": bound}


def form_two(rows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    gold = [row for row in rows if row.get("type") == "gold"]
    old = [row for row in gold if row.get("form") != builder().GOLD_FORM or "coords" not in row]
    if old or not gold:
        raise RemergeRefused(f"{len(old)} Goldzeile(n) sind nicht von der Form 2; keine Zusammenfuehrung")
    return gold


def _counts(words: Iterable[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for word in words:
        found[word] = found.get(word, 0) + 1
    return dict(sorted(found.items()))


def _excerpt(text: str | None, start: int, end: int) -> str:
    if text is None:
        return ""
    return text[max(0, start - TEMPLATE_CONTEXT_CHARS) : end + TEMPLATE_CONTEXT_CHARS]


def evaluate(
    texts: Mapping[str, str],
    gold: Sequence[Mapping[str, Any]],
    zones: Sequence[Mapping[str, Any]],
    spans: Sequence[Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Zusammenfuehrung, gold_only, G-4 und die Restzeilen: (Aggregat, lokale Vorlage)."""
    module = merger()
    find = functools.partial(matcher().find_spans, max_deviations=0)
    placed, unlocatable = module.gold_in_text(texts, gold, find)
    by_model: dict[str, list[dict[str, Any]]] = {}
    for span in spans:
        text = texts[span.doc_id]
        by_model.setdefault(span.model, []).append(
            {
                "doc_id": span.doc_id,
                "start": span.start,
                "end": span.end,
                "text": span.text,
                "category": span.category,
                "left_context": text[max(0, span.start - CONTEXT_CHARS) : span.start],
            }
        )
    for model in ask().MODELS:
        by_model.setdefault(model.name, [])
    held = module.merge(by_model, placed)
    for line in module.log_lines(held):
        say(line)

    spots: dict[str, list[Spot]] = {}
    for span in spans:
        spots.setdefault(span.doc_id, []).append((span.doc_id, span.start, span.end, span.category))
    one_model = [
        spot
        for spot in held.gold_only
        if hit_by(dict(zip(("doc_id", "start", "end", "category"), spot, strict=True)), spots.get(spot[0], []))
    ]
    missing: list[dict[str, Any]] = []
    for entry in gold:
        doc_id = str(entry["doc_id"])
        is_placed = bool(module.gold_in_text(texts, [entry], find)[0])
        if is_placed and hit_by(entry, spots.get(doc_id, [])):
            continue
        cause = cause_of(entry, is_placed, spots.get(doc_id, []))
        start, end = int(entry["start"]), int(entry["end"])
        missing.append(
            {
                "doc_id": doc_id,
                "category": str(entry["category"]),
                "cause": cause,
                "text": str(entry["text"]),
                "read": str(entry.get("read", "")),
                "occurrence": int(entry.get("occurrence", 0)),
                "rule": str(entry.get("rule", "")),
                "format": str(entry.get("format", "")),
                "start": start,
                "end": end,
                "context": _excerpt(texts.get(doc_id), start, end) if is_placed else "",
            }
        )
    by_category: dict[str, dict[str, int]] = {}
    for item in missing:
        cell = by_category.setdefault(item["category"], {})
        cell[item["cause"]] = cell.get(item["cause"], 0) + 1
    placed_zones = [zone for zone in zones if zone.get("placed")]
    rest_rows: list[dict[str, Any]] = []
    rest: dict[str, dict[str, int]] = {}
    for source, rows in (("candidates", held.candidates), ("conflicts", held.conflicts)):
        kinds = []
        for found in rows:
            kind = rest_kind(found.doc_id, found.start, found.end, found.text, placed, placed_zones)
            kinds.append(kind)
            rest_rows.append(
                {
                    "source": source,
                    "kind": kind,
                    "doc_id": found.doc_id,
                    "start": found.start,
                    "end": found.end,
                    "category": found.category,
                    "text": found.text,
                    "left_context": found.left_context,
                    "models": list(found.models),
                }
            )
        rest[source] = _counts(kinds)
    merged = {key: value for key, value in module.log_report(held).items() if key != "warnings"}
    aggregate = {
        "gold": {"rows": len(gold), "placed": len(placed), "unplaced": len(unlocatable), "zones": len(zones)},
        "merge": {**merged, "warnings": len(held.warnings)},
        "gold_only": {
            "total": len(held.gold_only),
            "no_model": len(held.gold_only) - len(one_model),
            "one_model": len(one_model),
            "by_category": _counts(spot[3] for spot in held.gold_only),
        },
        "g4": {
            "total": len(missing),
            "by_cause": {cause: sum(1 for item in missing if item["cause"] == cause) for cause in CAUSES},
            "by_category": {category: dict(sorted(cell.items())) for category, cell in sorted(by_category.items())},
        },
        "rest": rest,
    }
    template = {
        "about": (
            "Lokale Vorlage der Neuauswertung von Plan 04-27. Sie traegt den Wortlaut des Holdouts "
            "und bleibt ausserhalb des Baums: nie in ein Log, nie in ein Artefakt, nie ins Repository."
        ),
        "merge": module.owner_template(held),
        "g4": missing,
        "date_of_birth": [item for item in missing if item["category"] == "DATE_OF_BIRTH"],
        "rest": rest_rows,
    }
    return (aggregate, template)


def g5(
    holdout_rows: Sequence[Mapping[str, Any]],
    development: bytes,
    answers: Mapping[str, list[str]],
) -> dict[str, Any]:
    """Praefix und Marker ueber das Gold aller drei Teile und alle Antworten, mit Positivkontrolle."""
    canary, markers = needles()
    control = count_needles([f"x{markers[0]}y"], canary, markers)
    if control != {"values": 1, "canary": 1, "markers": 1}:
        raise RemergeRefused("die Positivkontrolle von G-5 hat nicht gezaehlt; die Zaehlung waere blind")
    say("REMERGE-G5-CONTROL canary=1 markers=1 result=ok")
    sources = {
        "gold_ci": count_needles(ci_gold_values(), canary, markers),
        "gold_development": count_needles(gold_values(jsonl_rows(development)), canary, markers),
        "gold_holdout": count_needles(gold_values(holdout_rows), canary, markers),
        **{f"answers_{kind}": count_needles(values, canary, markers) for kind, values in sorted(answers.items())},
    }
    for name, counted in sources.items():
        say(
            f"REMERGE-G5 source={name} values={counted['values']} canary={counted['canary']} "
            f"markers={counted['markers']}"
        )
    hits = sum(counted["canary"] for counted in sources.values())
    say(f"REMERGE-G5-TOTAL hits={hits} result={'ok' if hits == 0 else 'fail'}")
    return {"control": {"canary": 1, "markers": 1, "result": "ok"}, "sources": sources, "hits": hits}


def costs(folder: Path, documents: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Je Modellart und Format die Kosten des Laufs aus der usage jeder Antwort, ohne Aufruf."""
    module = ask()
    by_name = {model.name: model for model in module.MODELS}
    rows = module.rows_by_path(manifest())
    cells: dict[str, dict[str, dict[str, float]]] = {}
    total = {"calls": 0, "no_usage": 0, "input_tokens": 0, "output_tokens": 0, "thoughts_tokens": 0, "usd": 0.0}
    for document in documents:
        fmt = str(rows.get(str(document["path"]), {}).get("format", "unknown"))
        for asked in document["requests"]:
            model = by_name[str(asked["model"])]
            raw = json.loads(folder.joinpath(str(asked["response_file"])).read_text(encoding="utf-8"))
            usage = module.usage_of(model, raw) if isinstance(raw, Mapping) else None
            cell = cells.setdefault(model.kind, {}).setdefault(
                fmt, {"calls": 0, "input_tokens": 0, "output_tokens": 0, "thoughts_tokens": 0, "usd": 0.0}
            )
            cell["calls"] += 1
            total["calls"] += 1
            if usage is None:
                total["no_usage"] += 1
                continue
            usd = float(module.cost_of(model, usage))
            for target in (cell, total):
                target["input_tokens"] += usage[0]
                target["output_tokens"] += usage[1]
                target["thoughts_tokens"] += usage[2]
                target["usd"] += usd
    for kind, by_format in sorted(cells.items()):
        for fmt, cell in sorted(by_format.items()):
            cell["usd"] = round(cell["usd"], 6)
            say(
                f"REMERGE-COST model={kind} format={fmt} calls={int(cell['calls'])} in={int(cell['input_tokens'])} "
                f"out={int(cell['output_tokens'])} thoughts={int(cell['thoughts_tokens'])} usd={cell['usd']:.6f}"
            )
    made: dict[str, Any] = {kind: dict(sorted(by_format.items())) for kind, by_format in sorted(cells.items())}
    made["total"] = {
        **total,
        "usd": round(total["usd"], 6),
        "usd_with_margin": round(total["usd"] * float(module.COST_MARGIN), 6),
    }
    say(
        f"REMERGE-COST-TOTAL calls={total['calls']} no_usage={total['no_usage']} usd={made['total']['usd']:.6f} "
        f"usd_with_margin={made['total']['usd_with_margin']:.6f}"
    )
    return made


# -- der Ablauf ------------------------------------------------------------------------------------


def write_out(out: Path, report: Mapping[str, Any], template: Mapping[str, Any]) -> None:
    """Erst das Tor des Tresors, dann Bericht und Vorlage; im Log nur ihre sha256."""
    vault().assert_only_aggregates(report)
    report_text = json.dumps(report, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    template_text = json.dumps(template, ensure_ascii=False, indent=1) + "\n"
    out.joinpath(REPORT).write_text(report_text, encoding="utf-8", newline="\n")
    out.joinpath(OWNER_TEMPLATE).write_text(template_text, encoding="utf-8", newline="\n")
    say(
        f"REMERGE-OUT report_sha256={digest(report_text.encode('utf-8'))} "
        f"owner_sha256={digest(template_text.encode('utf-8'))}"
    )


def say_aggregate(report: Mapping[str, Any]) -> None:
    gold = report["gold"]
    say(f"REMERGE-GOLD rows={gold['rows']} placed={gold['placed']} unplaced={gold['unplaced']} zones={gold['zones']}")
    only = report["gold_only"]
    say(f"REMERGE-GOLD-ONLY total={only['total']} no_model={only['no_model']} one_model={only['one_model']}")
    for category, count in only["by_category"].items():
        say(f"REMERGE-GOLD-ONLY-CATEGORY category={category} count={count}")
    say(f"REMERGE-G4-TOTAL count={report['g4']['total']}")
    for cause, count in report["g4"]["by_cause"].items():
        say(f"REMERGE-G4 cause={cause} count={count}")
    for category, cell in report["g4"]["by_category"].items():
        for cause, count in cell.items():
            say(f"REMERGE-G4-CATEGORY category={category} cause={cause} count={count}")
    for source, kinds in report["rest"].items():
        for kind, count in kinds.items():
            say(f"REMERGE-REST source={source} kind={kind} count={count}")


def run(options: argparse.Namespace) -> int:
    preflight(options)
    run_blob, holdout_blob, run_digest, pins = weigh(options)
    key = take_key()
    lines: list[str] = []
    holdout_plain = open_one(holdout_blob, key, None, f"{options.reason}, Gold und Dokumente", options, lines)
    run_plain = open_one(run_blob, key, run_digest, f"{options.reason}, Rohantworten", options, lines)
    folder = options.workdir.joinpath(RUN_DIR)
    testset = options.workdir.joinpath(TESTSET)
    try:
        unpack_run(run_plain, folder, pins)
        documents, gold_raw = unpack_holdout(holdout_plain)
        request = json.loads(folder.joinpath(ask().REQUEST).read_text(encoding="utf-8"))["documents"]
        binding = bind(request, documents)
        rows = jsonl_rows(gold_raw)
        gold = form_two(rows)
        zones = [row for row in rows if row.get("type") == "zone"]
        for document in request:
            target = testset.joinpath(*PurePosixPath(str(document["path"])).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(documents[PurePosixPath(str(document["path"])).name])
        cache: dict[str, str] = {}

        def reader(path: Path) -> str:
            cache[path.name] = read_document(path)
            return cache[path.name]

        replayed = ask().replay(folder, testset, reader)
        reasons = _counts(str(item.reason) for item in replayed.contradictions)
        say(
            f"REMERGE-REPLAY documents={replayed.documents} spans={len(replayed.spans)} "
            f"contradictions={len(replayed.contradictions)} failed={len(replayed.failed)} "
            + " ".join(f"{reason}={count}" for reason, count in reasons.items())
        )
        if replayed.failed:
            raise RemergeRefused(f"{len(replayed.failed)} Antwort(en) lassen sich nicht lesen")
        texts = {str(document["doc_id"]): cache[PurePosixPath(str(document["path"])).name] for document in request}
        aggregate, template = evaluate(texts, gold, zones, replayed.spans)
        report: dict[str, Any] = {
            "binding": binding,
            "replay": {
                "documents": replayed.documents,
                "spans": len(replayed.spans),
                "contradictions": len(replayed.contradictions),
                "contradictions_by_reason": reasons,
                "failed": len(replayed.failed),
            },
            **aggregate,
            "g5": g5(rows, options.development_gold.read_bytes(), answer_values(folder, request)),
            "cost": costs(folder, request),
        }
        say_aggregate(report)
        write_out(options.out, report, template)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        shutil.rmtree(testset, ignore_errors=True)
    result = "ok" if report["g5"]["hits"] == 0 else "fail"
    say(f"REMERGE-TOTAL result={result}")
    return 0 if result == "ok" else 2


def main(argv: Sequence[str]) -> int:
    options = arguments(argv)
    try:
        return run(options)
    except (
        RemergeRefused,
        ask().Refused,
        OSError,
        KeyError,
        ValueError,
        TypeError,
        tarfile.TarError,
        RuntimeError,
    ) as error:
        # HoldoutError des Tresors erbt von RuntimeError; keine dieser Meldungen traegt Material.
        say(f"REMERGE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
