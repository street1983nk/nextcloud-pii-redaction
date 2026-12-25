"""Die lokale Probe vor dem neuen Holdout-Lauf (Plan 04-20, Weg C, Owner 24.12.2026).

usage: python -I ci/annotate/probe_local.py --testset DIR --out DIR --max-usd X

Der Owner startet sie selbst in seiner Shell, mit seinen Schluesseln. Sie vergleicht
drei Arme an denselben drei oeffentlichen Dokumenten des Entwicklungsteils, die nie im
Holdout lagen, und spricht nur die zwei Anbieter aus D-04-05 an:

    gpt           gpt-6.1-sol, unveraendert
    gemini-low    gemini-3.1-pro-preview auf der niedrigsten zulaessigen Stufe (LOW)
    gemini-high   dasselbe Modell mit der Vorgabe des Anbieters (high), wie Lauf 1

Ein vierter Arm (Mistral Large 4 ueber einen fremden Router) lief am 24.12.2026 zweimal und
ist seit Plan 04-34 entfernt (Owner-Entscheid 25.12.2026, Weg A): was hinausging, steht in
04-20-SUMMARY.md, die Bedingungen in 04-TERMS.md Abschnitt 7.

Was sie zusichert, in dieser Reihenfolge, und jeder Schritt bricht vor dem naechsten ab:

    1. Sie kennt den Tresor nicht: ist eine der beiden Variablen des Holdout-Schluessels
       gesetzt, endet sie sofort. Sie oeffnet nichts und schreibt keine Registerzeile.
    2. Der Ausgabeordner liegt ausserhalb dieses Baums, der Deckel ist eine Zahl ueber 0
       und hoechstens 1,20 Dollar.
    3. Jeder Schluessel kommt aus einer Datei, deren Pfad in <SCHLUESSELVARIABLE>_FILE steht;
       die Datei liegt ausserhalb dieses Baums. Kein Wert steht je in einer Ausgabe.
    4. Der kostenlose Gueltigkeitsabruf je Anbieter (Fix B).
    5. Je Dokument das Tor aus ask_models.py (public, personal_data, sha256) und das
       Lesbarkeitstor aus holdout_run.py, gegen das Kunstgold des Testsatzes.
    6. Die Arme nacheinander ueber dieselben Wege wie der Holdout-Lauf (run_rows:
       Kostenbremse, Wiederholung bei truncated ohne Funde, Fehlerdatei). Der Deckel gilt
       ueber alle Arme zusammen. Reisst die Bremse, endet die Probe; scheitert ein Arm
       anders, laeuft der naechste weiter, damit der Vergleich nicht an einem Arm haengt.
    7. Je Arm der Abgleich gegen das Kunstgold, verortet mit ci/eval/match.py und
       verglichen mit merge.py, und die Hochrechnung auf die 120 Holdout-Dokumente.

Auf stdout stehen nur Kennungen, Kategorienamen und Zahlen; probe.json im Ausgabeordner
traegt dieselben Zahlen. Die Rohantworten liegen je Arm unter runs/ im Ausgabeordner, auch
sie ausserhalb des Baums. Exit 0, wenn alle Arme durchliefen, sonst 2.
"""

import argparse
import dataclasses
import functools
import http.client
import importlib.util
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = HERE.parents[1]
#: Die drei festen Dokumente: Entwicklungsteil, public true, personal_data none, je ein Format.
#: Deutsch wie 72 der 120 Holdout-Dokumente, Bescheid wie das Abbruchdokument von Lauf 1.
PROBE_DOCUMENTS: Final = (
    "de-dev-docx-bescheid-01",
    "de-dev-pdf_scan-bescheid-01",
    "de-dev-pdf_text-bescheid-01",
)
PROBE_PART: Final = "development"
#: Der Deckel der Probe (Owner 24.12.2026: 11,22 + 1,20 + 17,50 = 29,92 Dollar, unter 30).
PROBE_CEILING_USD: Final = 1.2
PROJECTED_DOCUMENTS: Final = 120
KEY_FILE_SUFFIX: Final = "_FILE"
GOLD: Final = "gold.jsonl"
SUMMARY: Final = "probe.json"
#: Wohin der Anfang einer abgebrochenen Antwort geht, und wie viel davon (Owner 24.12.2026): nur
#: in der Probe, die oeffentliche Kunstdokumente fragt, nie im Holdout-Lauf, nie auf stdout.
DIAGNOSIS: Final = "diagnosis"
DIAGNOSIS_BYTES: Final = 200
#: Abweichungen beim Verorten des Golds im Lesertext: keine (Joker bleiben erlaubt). Gemessen am
#: 24.12.2026 an den drei Probedokumenten: mit der Toleranz der Leckmessung (eine Abweichung bis
#: zwoelf Zeichen) lagen 3 Hausnummern an 58 Stellen und 21 Personen an 122, weil ein kurzer Wert
#: mit einer Abweichung fast ueberall passt. Ohne Abweichung: 52 von 54 Werten verortet, 2 nicht.
RELOCATE_DEVIATIONS: Final = 0


class ProbeRefused(ValueError):
    """Alles, was die Probe beendet, bevor ein bezahlter Aufruf hinausgeht."""


def _module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        msg = f"{path.name} kann nicht geladen werden"
        raise ProbeRefused(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def runner() -> ModuleType:
    return _module("ci_annotate_holdout_run", HERE.joinpath("holdout_run.py"))


@functools.cache
def merger() -> ModuleType:
    return _module("ci_annotate_merge", HERE.joinpath("merge.py"))


def ask() -> ModuleType:
    return runner().ask()


def vault() -> ModuleType:
    """Nur fuer die Namen der beiden Holdout-Variablen; geoeffnet wird hier nichts."""
    return runner().vault()


def say(line: str) -> None:
    print(line, flush=True)


def arms() -> tuple[tuple[str, Any], ...]:
    gemini, openai = ask().MODELS
    # Billig zuerst, der teuerste Arm zuletzt: reisst die Bremse, fehlt nur er, und die zwei
    # anderen sind vollstaendig gemessen (Lauf 1: rund 13.000 Ausgabe-Token je Aufruf bei high).
    return (
        ("gpt", openai),
        ("gemini-low", gemini),
        ("gemini-high", dataclasses.replace(gemini, thinking_level=None)),
    )


def inside_tree(path: Path) -> bool:
    resolved = path.expanduser().resolve()
    return resolved == REPO_ROOT or REPO_ROOT in resolved.parents


# -- die Schluessel: nur aus Dateien ausserhalb des Baums --------------------------------------


def key_from_file(variable: str, env: Mapping[str, str]) -> str:
    """Der Inhalt der Datei, die variable nennt; jede Meldung nennt die Variable, nie den Wert."""
    named = env.get(variable, "").strip()
    if not named:
        raise ProbeRefused(f"{variable} ist nicht gesetzt; die Variable nennt die Schluesseldatei")
    path = Path(named)
    if inside_tree(path):
        raise ProbeRefused(f"{variable} nennt einen Pfad in diesem Baum; kein Schluessel liegt je darin")
    if not path.expanduser().is_file():
        raise ProbeRefused(f"{variable} nennt eine Datei, die es nicht gibt")
    raw = path.expanduser().read_bytes()
    try:
        # Windows PowerShell 5.1 schreibt mit Set-Content UTF-16, der Editor oft UTF-8 mit BOM.
        wide = raw[:2] in (b"\xff\xfe", b"\xfe\xff")
        value = (raw.decode("utf-16") if wide else raw.decode("utf-8-sig")).strip()
    except UnicodeDecodeError:
        raise ProbeRefused(f"{variable} nennt eine Datei, die weder UTF-8 noch UTF-16 ist") from None
    if not value:
        raise ProbeRefused(f"{variable} nennt eine leere Datei")
    return value


def keys_from_files(models: Sequence[Any], env: Mapping[str, str]) -> dict[str, str]:
    """Je Modellname der Schluessel; jede Variable wird genau einmal gelesen."""
    by_var: dict[str, str] = {}
    for model in models:
        if model.key_var not in by_var:
            by_var[model.key_var] = key_from_file(f"{model.key_var}{KEY_FILE_SUFFIX}", env)
    return {model.name: by_var[model.key_var] for model in models}


def preflight(options: argparse.Namespace, env: Mapping[str, str]) -> float:
    """Tresor fern, Ausgabe ausserhalb, Deckel in der Grenze; gibt den Deckel zurueck."""
    guarded = (vault().KEY_VAR, vault().KEY_FILE_VAR)
    if any(name in env for name in guarded):
        raise ProbeRefused("eine Variable des Holdout-Schluessels ist gesetzt; die Probe kennt den Tresor nicht")
    if inside_tree(options.out):
        raise ProbeRefused("--out liegt in diesem Baum; Antworten gehoeren nie hinein")
    if options.out.joinpath("runs").exists():
        raise ProbeRefused("der Ausgabeordner traegt schon eine Probe; jede Probe beginnt leer")
    return float(ask().cap_of(options.max_usd, PROBE_CEILING_USD))


# -- die Dokumente und ihr Gold -------------------------------------------------------------------


def probe_rows(testset: Path) -> list[dict[str, Any]]:
    """Die Manifestzeilen der drei Dokumente; jede muss im Entwicklungsteil liegen."""
    held = json.loads(Path(ask().LOCAL_MANIFEST).read_text(encoding="utf-8"))
    by_id = {str(row["doc_id"]): dict(row) for row in held["files"]}
    rows: list[dict[str, Any]] = []
    for doc_id in PROBE_DOCUMENTS:
        row = by_id.get(doc_id)
        if row is None:
            raise ProbeRefused(f"{doc_id} hat keine Manifestzeile")
        if str(row.get("part")) != PROBE_PART:
            raise ProbeRefused(f"{doc_id} liegt nicht im Entwicklungsteil; die Probe fragt nie den Holdout")
        ask().gate(row, testset.joinpath(str(row["path"])).read_bytes())
        rows.append(row)
    return rows


def gold_of(testset: Path) -> list[dict[str, Any]]:
    """Die Goldzeilen der drei Dokumente aus gold.jsonl des Testsatzes (Kunstgold, kein Holdout)."""
    found: list[dict[str, Any]] = []
    for line in testset.joinpath(GOLD).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        mark = json.loads(line)
        if mark.get("type") == "gold" and str(mark.get("doc_id")) in PROBE_DOCUMENTS:
            found.append(mark)
    return found


def quality(spans: Sequence[Any], texts: Mapping[str, str], gold: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Je Kategorie: Gold-Stellen, Treffer, verfehlt, Zusatzfunde, nicht verortbar. Nur Zahlen."""
    module = merger()
    find = functools.partial(runner().matcher().find_spans, max_deviations=RELOCATE_DEVIATIONS)
    placed, unlocatable = module.gold_in_text(texts, gold, find)
    named = [
        {
            "doc_id": span.doc_id,
            "start": span.start,
            "end": span.end,
            "text": span.text,
            "category": span.category,
            "left_context": "",
        }
        for span in spans
    ]
    merged = module.merge({"arm": named}, placed)
    categories = sorted({entry["category"] for entry in placed} | {entry["category"] for entry in named})
    categories = sorted(set(categories) | {category for _, category in unlocatable})
    made: dict[str, Any] = {}
    for category in categories:
        located = sum(1 for entry in placed if entry["category"] == category)
        missed = sum(1 for entry in merged.gold_only if entry[3] == category)
        made[category] = {
            "gold": located,
            "hit": located - missed,
            "missed": missed,
            "extra": sum(1 for entry in merged.candidates if entry.category == category),
            "unlocatable": sum(1 for _, named_category in unlocatable if named_category == category),
        }
    return made


# -- der Lauf ---------------------------------------------------------------------------------------


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Die lokale Probe vor dem Holdout-Lauf (Plan 04-20).")
    parser.add_argument("--testset", type=Path, required=True, help="der Testsatz mit documents/ und gold.jsonl")
    parser.add_argument("--out", type=Path, required=True, help="Ausgabeordner ausserhalb des Baums")
    parser.add_argument("--max-usd", required=True, help="Deckel ueber alle Arme, hoechstens 1,20 Dollar")
    parser.add_argument(
        "--arms",
        default="",
        help="Komma-Liste der Arme (gpt, gemini-low, gemini-high); leer heisst alle drei",
    )
    return parser.parse_args(list(argv))


def projection(usd: float) -> dict[str, Any]:
    per_document = usd / len(PROBE_DOCUMENTS)
    return {
        "documents": len(PROBE_DOCUMENTS),
        "per_document_usd": round(per_document, 6),
        "projected_documents": PROJECTED_DOCUMENTS,
        "usd": round(per_document * PROJECTED_DOCUMENTS, 4),
    }


def selected_arms(named: str | None) -> tuple[tuple[str, Any], ...]:
    """Die Arme dieses Starts: alle drei, oder die genannten in ihrer Reihenfolge, jeder hoechstens einmal."""
    known = dict(arms())
    if named is None:
        return arms()
    asked = named.split(",")
    if not named or any(not arm for arm in asked):
        raise ProbeRefused("--arms nennt einen leeren Arm")
    unknown = [arm for arm in asked if arm not in known]
    if unknown:
        raise ProbeRefused(f"--arms nennt unbekannte Arme {unknown}; bekannt sind {list(known)}")
    if len(set(asked)) != len(asked):
        raise ProbeRefused("--arms nennt einen Arm zweimal")
    return tuple((arm, known[arm]) for arm in asked)


def diagnose(out: Path, arm: str, call: int, error: BaseException) -> None:
    """Hoechstens DIAGNOSIS_BYTES Bytes einer abgebrochenen Antwort in eine Datei, auf stdout nur die Laenge."""
    partial = getattr(error, "partial", b"")
    if not isinstance(partial, bytes) or not partial:
        return
    folder = out / DIAGNOSIS
    folder.mkdir(parents=True, exist_ok=True)
    kept = partial[:DIAGNOSIS_BYTES]
    folder.joinpath(f"{arm}.call{call:02d}.partial.bin").write_bytes(kept)
    say(f"PROBE-DIAGNOSIS arm={arm} call={call} bytes={len(kept)} of={len(partial)}")


def run(options: argparse.Namespace, opener: Any) -> int:
    module = ask()
    chosen = selected_arms(options.arms if options.arms_given else None)
    cap = preflight(options, os.environ)
    models = [model for _, model in chosen]
    keys = keys_from_files(models, os.environ)
    hosts = frozenset().union(*(module.hosts_of(model) for model in models))
    used = opener if opener is not None else module.default_opener(hosts)
    checked: set[str] = set()
    for model in models:
        if model.key_var not in checked:
            module.check_access(model, keys[model.name], used)
            checked.add(model.key_var)
            say(f"ANNOTATE-KEY-CHECK model={model.name} result=ok")

    rows = probe_rows(options.testset)
    texts = {str(row["doc_id"]): runner().read_document(options.testset.joinpath(str(row["path"]))) for row in rows}
    gold = gold_of(options.testset)
    values: dict[str, list[str]] = {}
    for mark in gold:
        values.setdefault(str(mark["doc_id"]), []).append(str(mark["text"]))
    runner().readable_gate(texts, values)
    pieces = {doc_id: module.chunks(text) for doc_id, text in texts.items()}

    progress = module.Progress(cap=cap)
    results: dict[str, Any] = {}
    calls: list[dict[str, Any]] = []
    stopped = False
    for arm, model in chosen:
        before = len(progress.log)
        failed: str | None = None
        spans: Sequence[Any] = ()
        say(f"PROBE-ARM arm={arm} model={model.name} result=start")
        try:
            _, spans, _, _ = module.run_rows(
                rows, texts, pieces, keys, used, options.out / "runs" / arm, cap, (model,), progress
            )
        except module.CostCap:
            failed, stopped = "CostCap", True
        except (module.Refused, OSError, ValueError, KeyError, http.client.HTTPException) as error:
            # Ein Arm scheitert fuer sich; die anderen laufen weiter (Befund der ersten Probe).
            failed = str(getattr(error, "cause", type(error).__name__))
            diagnose(options.out, arm, progress.call_number, error)
        entries = [{"arm": arm, **entry} for entry in progress.log[before:]]
        calls += entries
        usd = sum(float(entry["usd"]) for entry in entries)
        results[arm] = {
            "model": model.name,
            "thinking_level": model.thinking_level,
            "failed": failed,
            "calls": len(entries),
            "usd": round(usd, 6),
            "projection": projection(usd),
            "quality": quality(spans, texts, gold) if failed is None else {},
        }
        say(f"PROBE-ARM arm={arm} calls={len(entries)} usd={usd:.6f} result={failed or 'ok'}")
        if stopped:
            break

    total = round(progress.usd, 6)
    summary = {
        "about": "Lokale Probe von Plan 04-20, Weg C: nur Zahlen und Kategorienamen.",
        "documents": list(PROBE_DOCUMENTS),
        "max_usd": cap,
        "total_usd": total,
        "arms": results,
        "calls": calls,
    }
    options.out.mkdir(parents=True, exist_ok=True)
    options.out.joinpath(SUMMARY).write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
    for arm, held in results.items():
        for category, counts in held["quality"].items():
            say(
                f"PROBE-QUALITY arm={arm} category={category} gold={counts['gold']} hit={counts['hit']} "
                f"missed={counts['missed']} extra={counts['extra']} unlocatable={counts['unlocatable']}"
            )
        shown = held["projection"]
        say(
            f"PROBE-PROJECTION arm={arm} documents={shown['documents']} "
            f"per_document_usd={shown['per_document_usd']:.6f} "
            f"projected_documents={shown['projected_documents']} usd={shown['usd']:.4f}"
        )
    projected = sum(held["projection"]["usd"] for held in results.values())
    say(f"PROBE-PROJECTION arm=all projected_documents={PROJECTED_DOCUMENTS} usd={projected:.4f}")
    say(f"PROBE-TOTAL usd={total:.6f} max_usd={cap:.2f}")
    return 0 if all(held["failed"] is None for held in results.values()) and len(results) == len(chosen) else 2


def main(argv: Sequence[str], opener: Any = None) -> int:
    try:
        options = arguments(argv)
    except SystemExit as stop:
        return int(stop.code or 2)
    options.arms_given = "--arms" in argv or any(piece.startswith("--arms=") for piece in argv)
    try:
        return run(options, opener)
    except (
        ProbeRefused,
        ask().Refused,
        OSError,
        KeyError,
        ValueError,
        RuntimeError,
        http.client.HTTPException,
    ) as error:
        say(f"PROBE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
