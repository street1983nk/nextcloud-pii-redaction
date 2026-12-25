"""The baseline run of the eval harness over a real corpus (plan 04-22).

usage: python -I ci/eval/run_baseline.py [--json PATH] [--text PATH]
                                         [--manifest PATH] [--folder PATH]
                                         [--development PATH] [--commit SHA]
                                         [--created MOMENT]

Up to here the harness was green on cases somebody calculated by hand (plan
04-08) and on zoo files built for one leak class each (plan 04-13). A yardstick
that never ran over a whole corpus has not shown its own fitness, and success
criterion 3 of this phase asks for exactly that. This module runs it, and it
runs it against states that are known BEFORE the run, so that the run can be
wrong:

    baseline E1   every gold span against an EMPTY find list. On corpus level
                  every non space character of every gold span leaks, every
                  document leaks, and the recall is zero.
    baseline E2   the unredacted templates through ci/eval/e2_scan.py. Every
                  single one of them has to judge "leaks"; a "clean" or a "void"
                  here means the measuring side is blind.
    ceiling E1    the gold against itself. Leak rate zero and recall exactly
                  one. This is the real test of the three: if the comparison
                  cannot find its own gold in its own document, every later
                  number is worthless (pitfall 9; spike 5.2 measured 81 of 88
                  with an exact comparison on the UNREDACTED original).

**It calculates nothing itself.** Every rate, every interval and every state
comes out of ci/eval/metrics.py and is ordered by ci/eval/report.py; a test
holds that this file carries no division at all. What it does is load a corpus,
run the positive control, hand the three states to the report and check the
numbers that have to be true. A path is therefore joined with joinpath and never
with the slash operator, which is the same node in the syntax tree as a division
and would make that test unreadable (ci/eval/report.py does it the same way).

**The three corpus numbers are checked as counts, never as percentages.** On
corpus level the baseline means "k equals n", the ceiling means "k equals zero",
and a count is an exact fact. A corpus small enough to carry no percentage at
all (the state zu_wenig of pattern 5) would hide the check behind a None if the
check read the rate instead, and a run over a handful of documents would then
pass without measuring anything.

What makes a run red:

    exit 2   the positive control did not pass. The log names the document and
             the FINGERPRINT of the missing value, never the value (T-04-08).
             The part holdout only counts: document, category and the number of
             missing spans, no fingerprint (plan 04-30, T-04-83). Its log is the
             public log of the gate run, and a fingerprint without salt of a name
             out of the public ci/corpus/name_origins.csv is one dictionary
             lookup away from the value and its document.
    exit 3   a corpus number of a baseline or of the ceiling does not hold, a
             document of the E2 baseline does not judge "leaks", a cell under
             thirty gold spans carries a percentage all the same, the two
             measuring levels got mixed, or the report carries more than
             aggregates. Nothing is written in that case.
    exit 1   a wrong argument or an input that cannot be read.

A cell under thirty gold spans carrying the state zu_wenig is NOT red: that is
the honest state of a small cell and the report says so. The CI corpus of plan
04-16 carries eleven documents with 198 gold spans (measured on 2026-12-22; the
cell ci/fr/pdf_scan stayed empty for a missing OCR language file), so the cells
of its axes language, format and doctype lie above the threshold and the cells
of its axes category and name_origin lie below it. Both states occur, and the
rule that is held is the rule itself: no percentage out of a thin cell.

Imports: the standard library, the modules of ci/eval beside this one, and
ci/corpus/build_testset.py for the reader of the positive control, so the text
is read exactly as the corpus builder read it and not by a rebuild that ages
next to it. No import of the product, no pymupdf, no pikepdf (the gate of plan
04-07 covers this module as well).
"""

import argparse
import functools
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Final

EVAL_DIR: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = EVAL_DIR.parents[1]
CORPUS_DIR: Final = REPO_ROOT.joinpath("ci", "corpus")
#: The checked in corpus of plan 04-16: the one a CI run can measure without a download.
CORPUS_FILE: Final = CORPUS_DIR.joinpath("ci_corpus.json")
CORPUS_FOLDER: Final = CORPUS_DIR.joinpath("ci_corpus")
#: The manifest of the full test set; its documents live outside the tree (plan 04-16).
LOCAL_FILE: Final = CORPUS_DIR.joinpath("local_manifest.json")
LOCAL_DOCUMENTS: Final = "documents"
LOCAL_GOLD: Final = "gold.jsonl"
#: The fields of a gold line and of a trap line the run measures with (plans 04-22 and 04-25).
GOLD_FIELDS: Final = ("start", "end", "text", "category", "origin")
TRAP_FIELDS: Final = ("start", "end", "target", "trap")
#: A gold line of form 2 in these coordinates stands in the text of the reader and carries its
#: reading there (plan 04-24, D-04-06); any other line keeps the old way.
READER: Final = "reader"

#: The part of the stratification this corpus belongs to; it stands beside the test set.
PART: Final = "ci"
#: The part of the test set a measurement may run over; the holdout stays sealed (plan 04-19).
DEVELOPMENT: Final = "development"
#: The part the gate run measures (ci/eval/gate_run.py); its missing spans are only counted.
HOLDOUT: Final = "holdout"
#: The measuring level of the two E1 runs; E2 is the second half and never mixed with it.
LEVEL: Final = "E1"
LEVEL_E2: Final = "E2"
#: The two states a run is held against, in the order the report shows them.
BASELINE: Final = "baseline"
CEILING: Final = "ceiling"
RUNS: Final = (BASELINE, CEILING)
#: One document per cell of language times format: the latin square of plan 04-16.
DOCUMENTS_PER_CELL: Final = 1
#: What a provenance block carries and a measurement never does.
PROVENANCE: Final = ("created", "commit", "inputs")
#: The word of a verdict that every unredacted document has to carry.
LEAKS: Final = "leaks"
#: The names of the checks a green run passed; they stand in the artifact so the gate is readable.
CHECKS: Final = (
    "positive_control",
    "baseline_corpus_level",
    "ceiling_corpus_level",
    "thin_cells_carry_no_percentage",
    "e2_every_document_leaks",
    "levels_stay_apart",
    "only_aggregates",
    "text_gate",
)
#: How a rate is written into the log; never in exponent form, which would read as a word.
PLACES: Final = 6
MISSING: Final = "none"
ABOUT: Final = (
    "Der Grundlauf des Eval-Harness ueber zwei echte Korpora (Plan 04-22): zwei Basislinien und eine "
    "Obergrenze, je Zahl die Messebene, die Besetzung n, das Wilson-Intervall und der Zustand. Das "
    "CI-Korpus steht vollstaendig darin, der Entwicklungsteil nur als Aggregat mit Zellenbesetzung. "
    "Keine Gold-Werte, keine Dokumenttexte, keine Dateinamen (Ausgabe-Tor aus Plan 04-06). Das Feld "
    "commit ist bei einem lokalen Lauf leer, weil ein lokaler Lauf keinen hat (ci/eval/report.py); was "
    "gemessen wurde, steht genauer als jeder Commit in inputs, naemlich als sha256 je Eingabe und je "
    "Modul. Im CI-Lauf traegt das Feld GITHUB_SHA."
)


class BaselineError(ValueError):
    """Anything that must stop the run before a number is formed."""


def _module(path: Path) -> ModuleType:
    """One module of this repository, loaded from its file and never over sys.path."""
    spec = importlib.util.spec_from_file_location(f"ci_{path.parent.name}_{path.stem}", path)
    if spec is None or spec.loader is None:
        msg = f"ci/{path.parent.name}/{path.name} cannot be loaded"
        raise BaselineError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def metrics() -> ModuleType:
    """The one place a number comes from."""
    return _module(EVAL_DIR.joinpath("metrics.py"))


@functools.cache
def report() -> ModuleType:
    """The one place a number is ordered, occupied and shown."""
    return _module(EVAL_DIR.joinpath("report.py"))


@functools.cache
def matching() -> ModuleType:
    """The fuzzy match and the positive control."""
    return _module(EVAL_DIR.joinpath("match.py"))


@functools.cache
def scanning() -> ModuleType:
    """The measuring side of level E2."""
    return _module(EVAL_DIR.joinpath("e2_scan.py"))


@functools.cache
def vault() -> ModuleType:
    """The structural output gate of the harness."""
    return _module(EVAL_DIR.joinpath("holdout.py"))


@functools.cache
def builder() -> ModuleType:
    """The corpus builder; its reader is the one the positive control was taken with."""
    return _module(CORPUS_DIR.joinpath("build_testset.py"))


# -- the corpus ------------------------------------------------------------------------------


def corpus(path: Path | None = None) -> dict[str, Any]:
    """The manifest of the checked in CI corpus, gold spans and trap zones included."""
    target = CORPUS_FILE if path is None else path
    return json.loads(target.read_text(encoding="utf-8"))


def gold_entry(mark: Mapping[str, Any]) -> dict[str, Any]:
    """One gold line as the run takes it: its five fields, and its reading where it has one.

    D-04-06 (owner, 25.12.2026, way a): a value the text recognition reads otherwise carries
    the inserted original in text and the exact reading at its place in read. A loader that
    drops the reading makes the positive control and E2 blind to exactly that text (T-04-67).
    A line of form 1, and a line of form 2 that found no place, carries no reading.
    """
    entry = {key: mark[key] for key in GOLD_FIELDS}
    if mark.get("coords") == READER and mark.get("read"):
        entry["read"] = mark["read"]
    return entry


def trap_entry(mark: Mapping[str, Any]) -> dict[str, Any]:
    """One trap line as the run takes it: where it stands and what it is a trap for."""
    return {key: mark[key] for key in TRAP_FIELDS}


def _at_place(mark: Mapping[str, Any]) -> str:
    """What stands at start:end of a gold line: its reading where it has one, else its value."""
    return str(mark.get("read") or mark["text"])


def spans_of(manifest: Mapping[str, Any]) -> tuple[Any, ...]:
    """Every gold span of the manifest as metrics.Span; the shape is checked there.

    The span is what stands at its place: for a line with a reading that is the reading, which
    may be longer or shorter than the value (a line break, a glyph read twice).
    """
    span = metrics().Span
    return tuple(
        span(
            doc_id=row["doc_id"],
            start=mark["start"],
            end=mark["end"],
            text=_at_place(mark),
            category=mark["category"],
            origin=mark["origin"],
            doctype=row["doctype"],
            fmt=row["format"],
            language=row["language"],
            level=LEVEL,
        )
        for row in manifest["files"]
        for mark in row["gold"]
    )


def zones_of(manifest: Mapping[str, Any]) -> tuple[Any, ...]:
    """Every trap zone of the manifest as metrics.Zone: where a false alarm is attributed."""
    zone = metrics().Zone
    return tuple(
        zone(doc_id=row["doc_id"], start=mark["start"], end=mark["end"], target=mark["target"])
        for row in manifest["files"]
        for mark in row.get("traps", ())
        if mark["target"] in metrics().TARGETS[:-1]
    )


def texts_of(manifest: Mapping[str, Any], folder: Path | None = None) -> dict[str, str]:
    """The extracted text of every document of the corpus, read with the reader of the builder."""
    where = CORPUS_FOLDER if folder is None else folder
    read = builder().extracted_text
    return {row["doc_id"]: read(where.joinpath(row["name"]), row["format"]) for row in manifest["files"]}


def missing_of(manifest: Mapping[str, Any], texts: Mapping[str, str]) -> tuple[tuple[str, str, str], ...]:
    """Every gold line that cannot be found in its own document, as document, fingerprint and category.

    Every value has to be findable in its document with the tolerance of match.py, and a line
    with a reading (D-04-06) has to carry that reading letter for letter at start:end besides:
    a reading that stands nowhere or somewhere else is a broken gold line, not a measurement.
    One entry per missing span, so a value missing at two places counts twice (plan 04-30).
    """
    module = matching()
    missed: list[tuple[str, str, str]] = []
    for row in manifest["files"]:
        text = texts.get(row["doc_id"], "")
        for mark in row["gold"]:
            value = str(mark["text"])
            found = bool(module.find_spans(text, value))
            if mark.get("read"):
                found = found and text[int(mark["start"]) : int(mark["end"])] == mark["read"]
            if not found:
                missed.append((str(row["doc_id"]), module.fingerprint(value), str(mark["category"])))
    return tuple(sorted(missed))


def missing_counts(missed: Sequence[tuple[str, str, str]]) -> dict[tuple[str, str], int]:
    """The missing spans per document and category: what the log of the part holdout may say."""
    counted: dict[tuple[str, str], int] = {}
    for doc_id, _, category in missed:
        counted[(doc_id, category)] = counted.get((doc_id, category), 0) + 1
    return dict(sorted(counted.items()))


def control_from(spans: Sequence[Any], missed: Sequence[tuple[str, str, str]]) -> Any:
    """The positive control as the harness takes it: counts and fingerprints, never a value."""
    return matching().Control(
        ok=not missed,
        found=len(spans) - len(missed),
        wanted=len(spans),
        missing=tuple(entry[1] for entry in missed),
    )


def control_of(manifest: Mapping[str, Any], texts: Mapping[str, str]) -> Any:
    """The duty before every number: every gold span has to stand in its unredacted document."""
    return control_from(spans_of(manifest), missing_of(manifest, texts))


# -- the three states ---------------------------------------------------------------------------


def coverage_of(run: str, spans: Sequence[Any]) -> dict[str, set[int]]:
    """The find list of a run: empty for a baseline, the gold itself for the ceiling.

    The ceiling covers the WHOLE range of every gold span and not only its non
    space places, and that is a measured decision: recall exact asks for the core
    of a span, and the core of a two part name holds the space between the parts.
    A coverage of the non space places alone measured recall exact 0.65 on the CI
    corpus, so a ceiling built on it would pass without testing anything.
    """
    if run not in RUNS:
        msg = f"a run is one of {RUNS}, never {run!r}"
        raise BaselineError(msg)
    covered: dict[str, set[int]] = {}
    for span in spans:
        places = covered.setdefault(span.doc_id, set())
        if run == CEILING:
            places.update(range(span.start, span.end))
    return covered


def finds_of(run: str, spans: Sequence[Any]) -> tuple[Any, ...]:
    """The reported spans of a run, for the precision of the report; the baseline reports none."""
    found = metrics().Found
    if run == BASELINE:
        return ()
    return tuple(found(doc_id=span.doc_id, start=span.start, end=span.end, level=LEVEL) for span in spans)


def number(rate: Any) -> dict[str, Any]:
    """One rate as it is shown: level, occupancy, state, value and the wilson interval.

    The same shape ci/eval/report.py gives a number, so a rate of this module and
    a rate of a table read the same way. A thin cell carries no percentage, and
    so does a rate with nothing to divide.
    """
    metric = metrics()
    thin = rate.state == metric.TOO_FEW or rate.n == 0
    low, high = rate.interval
    return {
        "level": rate.level,
        "unit": rate.unit,
        "k": rate.k,
        "n": rate.n,
        "spans": rate.spans,
        "state": metric.TOO_FEW if thin else metric.ENOUGH,
        "value": None if thin else rate.value,
        "low": low,
        "high": high,
    }


def corpus_level(spans: Sequence[Any], coverage: Mapping[str, set[int]], *, control: Any) -> dict[str, Any]:
    """The four numbers over the whole corpus; the three checked states live here, not per cell."""
    metric = metrics()
    workers = {
        "leak_rate": metric.leak_rate,
        "doc_leak_share": metric.doc_leak_share,
        "recall_overlap": metric.recall_overlap,
        "recall_exact": metric.recall_exact,
    }
    return {
        name: number(worker(list(spans), coverage, level=LEVEL, control=control)) for name, worker in workers.items()
    }


def ci_target(data: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The target occupancy of the CI corpus; sampling.json describes the test set, not this one.

    Twelve cells of language times format with one document each (plan 04-16,
    latin square), so a cell that stayed empty stands in the report as a gap and
    is never silently left out. The name origin axis carries NO minimum here:
    this corpus never promised thirty gold spans per group, and a cell judged
    against a target it never had would read as a deviation and is none.
    """
    base = dict(report().sampling() if data is None else data)
    base[PART] = {
        "total": len(base["languages"]) * len(base["formats"]),
        "cells": {
            "axes": ["language", "format"],
            "cells_per_language": len(base["formats"]),
            "documents_per_cell": dict.fromkeys(base["languages"], DOCUMENTS_PER_CELL),
        },
    }
    base["strata"] = {**base["strata"], "development_minimum_only": []}
    return base


def provenance_of(inputs: Mapping[str, str], *, created: str, commit: str) -> Any:
    """Date, commit and the sha256 of every input of the run."""
    return report().Provenance(created=created, commit=commit, inputs=dict(inputs))


def e1_runs(
    *,
    spans: Sequence[Any],
    zones: Sequence[Any],
    control: Any,
    created: str,
    commit: str = "",
    inputs: Mapping[str, str] | None = None,
    part: str = PART,
    data: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Both E1 runs over one corpus: the baseline and the ceiling, each with its full report."""
    module = report()
    target = ci_target(data) if part == PART else dict(module.sampling() if data is None else data)
    declared = digests_of() if inputs is None else inputs
    built: dict[str, Any] = {}
    for run in RUNS:
        coverage = coverage_of(run, spans)
        built[run] = {
            "level": LEVEL,
            "corpus_level": corpus_level(spans, coverage, control=control),
            "report": module.build_report(
                part=part,
                level=LEVEL,
                spans=list(spans),
                coverage=coverage,
                control=control,
                provenance=provenance_of(declared, created=created, commit=commit),
                found=finds_of(run, spans),
                zones=list(zones),
                data=target,
            ),
        }
    return built


# -- the E2 baseline --------------------------------------------------------------------------------


def verdict_of(row: Mapping[str, Any], folder: Path | None = None) -> dict[str, Any]:
    """The verdict over one unredacted file: leaks, clean or void, plus what could not run.

    A channel that could not run at all is counted as a refusal and never
    swallowed: "no finding" and "could not look" are not the same answer. A found
    leak stays a leak even then, which is why the word and the refusals stand
    side by side here.
    """
    where = CORPUS_FOLDER if folder is None else folder
    blob = where.joinpath(row["name"]).read_bytes()
    # D-04-06: the original value AND its reading, each once. With the value alone a scan whose
    # text layer carries only the reading would judge clean (T-04-67).
    values = list(dict.fromkeys(form for mark in row["gold"] for form in (mark["text"], mark.get("read")) if form))
    verdict = scanning().scan(blob, values, original=blob)
    return {
        "level": LEVEL_E2,
        "word": verdict.word,
        "valid": verdict.valid,
        "refusals": len(verdict.refused),
        "values": len({matching().fingerprint(value) for value in values}),
        "found": len({finding.fingerprint for finding in verdict.findings}),
        "channels": sorted({finding.channel for finding in verdict.findings}),
    }


def ocr_engine() -> bool:
    """Whether the picture channel of the measuring side can run here at all.

    It stands in the report because the number of refusals below depends on it:
    without the engine the picture channel of every document that carries a
    picture refuses, the verdict of such a document is valid only if another
    channel found the value, and a reader of the report has to be able to tell
    the two situations apart. The name of the binary comes from the channel
    module, so this file does not keep a second one.
    """
    return shutil.which(scanning().channels().TESSERACT) is not None


def e2_run(manifest: Mapping[str, Any], folder: Path | None = None) -> dict[str, Any]:
    """The E2 baseline over a whole corpus, per cell of language times format."""
    words = scanning().WORDS
    rows = list(manifest["files"])
    counted = dict.fromkeys(words, 0)
    refusals = 0
    cells: dict[str, dict[str, Any]] = {}
    for row in rows:
        verdict = verdict_of(row, folder)
        counted[verdict["word"]] += 1
        refusals += verdict["refusals"]
        cell = cells.setdefault(
            f"{row['language']}_{row['format']}",
            {"level": LEVEL_E2, "documents": 0, "refusals": 0, "channels": [], **dict.fromkeys(words, 0)},
        )
        cell["documents"] += 1
        cell[verdict["word"]] += 1
        cell["refusals"] += verdict["refusals"]
        cell["channels"] = sorted(set(cell["channels"]) | set(verdict["channels"]))
    spans = sum(row["gold_spans"] if "gold_spans" in row else len(row["gold"]) for row in rows)
    share = metrics().Rate(k=counted[LEAKS], n=len(rows), level=LEVEL_E2, unit="docs", spans=spans)
    return {
        "meta": {
            "level": LEVEL_E2,
            "documents": len(rows),
            "refusals": refusals,
            "ocr_engine": ocr_engine(),
            **counted,
        },
        "leak_share": number(share),
        "cells": cells,
    }


# -- what makes a run red ------------------------------------------------------------------------------


def state_findings(node: Any, path: str = "report") -> list[str]:
    """Every number that carries a percentage although its cell is too thin (pattern 5)."""
    metric = metrics()
    found: list[str] = []
    if isinstance(node, Mapping):
        if node.get("state") == metric.TOO_FEW and node.get("value") is not None:
            found.append(f"{path}: a cell under {metric.MIN_SPANS} gold spans carries a percentage")
        for key, value in node.items():
            found.extend(state_findings(value, f"{path}.{key}"))
    elif isinstance(node, list | tuple):
        for index, value in enumerate(node):
            found.extend(state_findings(value, f"{path}.{index}"))
    return found


def baseline_findings(numbers: Mapping[str, Any]) -> list[str]:
    """The baseline of the unredacted template, checked as counts and never as percentages."""
    leak = numbers["leak_rate"]
    documents = numbers["doc_leak_share"]
    found: list[str] = []
    if leak["n"] == 0 or leak["k"] != leak["n"]:
        found.append("baseline: not every non space character of the gold spans leaks")
    if documents["n"] == 0 or documents["k"] != documents["n"]:
        found.append("baseline: not every document of the corpus leaks")
    if numbers["recall_overlap"]["k"] != 0 or numbers["recall_exact"]["k"] != 0:
        found.append("baseline: a gold span counts as found although nothing was reported")
    return found


def ceiling_findings(numbers: Mapping[str, Any]) -> list[str]:
    """The ceiling: the gold against itself has to come back whole (T-04-59)."""
    leak = numbers["leak_rate"]
    found: list[str] = []
    if leak["n"] == 0 or leak["k"] != 0:
        found.append("ceiling: the gold does not cover its own characters")
    if numbers["doc_leak_share"]["k"] != 0:
        found.append("ceiling: a document still leaks although the whole gold is covered")
    for name in ("recall_overlap", "recall_exact"):
        if numbers[name]["k"] != numbers[name]["n"]:
            found.append(f"ceiling: {name} does not find the whole gold back in its own document")
    return found


def e2_findings(result: Mapping[str, Any]) -> list[str]:
    """Every unredacted document has to judge "leaks"; clean and void are both wrong here."""
    meta = result["meta"]
    if meta[LEAKS] != meta["documents"]:
        return [f"e2: {meta['documents'] - meta[LEAKS]} of {meta['documents']} unredacted documents do not leak"]
    return []


def level_findings(runs: Mapping[str, Any], e2: Mapping[str, Any] | None) -> list[str]:
    """E1 and E2 stand apart; a number of the other level inside a report is an error."""
    module = report()
    found: list[str] = []
    for name, run in runs.items():
        found.extend(f"{name}.{finding}" for finding in module.level_findings(run["report"]))
    if e2 is not None:
        found.extend(f"e2.{finding}" for finding in module.level_findings(e2))
    return found


def measured(node: Any) -> Any:
    """The same structure without its provenance: the moment, the commit and the digests.

    The structural gate judges by shape, and a moment, a commit and a sha256 are
    no aggregate names by shape. They are declared provenance and are checked by
    their own patterns in ci/eval/report.py, so they are taken out before the
    gate reads what was measured.
    """
    if isinstance(node, Mapping):
        return {key: measured(value) for key, value in node.items() if key not in PROVENANCE}
    if isinstance(node, list | tuple):
        return [measured(value) for value in node]
    return node


def findings(runs: Mapping[str, Any], e2: Mapping[str, Any] | None, control: Any) -> list[str]:
    """Everything that makes this run red; an empty list is the only green."""
    module = report()
    found: list[str] = []
    if not control.ok:
        found.append(f"control: {control.found} of {control.wanted} gold spans were found")
    found.extend(baseline_findings(runs[BASELINE]["corpus_level"]))
    found.extend(ceiling_findings(runs[CEILING]["corpus_level"]))
    for name, run in runs.items():
        found.extend(state_findings(run["report"], f"{name}.report"))
        found.extend(state_findings(run["corpus_level"], f"{name}.corpus_level"))
    if e2 is not None:
        found.extend(e2_findings(e2))
    found.extend(level_findings(runs, e2))
    found.extend(vault().aggregate_findings(measured(dict(runs))))
    for name, run in runs.items():
        text = module.render_text(run["report"])
        found.extend(f"{name}.{finding}" for finding in module.text_findings(text, run["report"]))
    return found


# -- the whole artifact ---------------------------------------------------------------------------------


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digests_of(manifest: Path | None = None) -> dict[str, str]:
    """The sha256 of every input of the run: the manifest, the stratification and every module."""
    target = CORPUS_FILE if manifest is None else manifest
    inputs = {
        "corpus_manifest": target,
        "sampling_json": report().SAMPLING_FILE,
        "run_baseline_py": Path(__file__).resolve(),
        "report_py": EVAL_DIR.joinpath("report.py"),
        "metrics_py": EVAL_DIR.joinpath("metrics.py"),
        "match_py": EVAL_DIR.joinpath("match.py"),
        "e2_scan_py": EVAL_DIR.joinpath("e2_scan.py"),
    }
    return {name: digest(path.read_bytes()) for name, path in inputs.items()}


def occupancy_of(report_body: Mapping[str, Any]) -> dict[str, Any]:
    """The occupancy of a report as an aggregate: how many cells, how occupied, how thin.

    This is what the development part carries instead of its full tables: 84 grid
    cells times four numbers is a file nobody reads, and the question the part has
    to answer here is the occupancy, not the single cell.

    No document count stands here, and that is measured and not an omission: a
    document carries gold spans of several categories and several name origins at
    once, so the documents of the cells of those axes add up to more than the
    corpus holds (on the CI corpus to 132 of 11 on the category axis). The number
    of gold spans is exact on every axis, because a span lies in exactly one cell
    of each, and how many cells hold a document at all is exact as well.
    """
    aggregate: dict[str, Any] = {}
    for name, cells in (*report_body["tables"].items(), ("grid", report_body["grid"])):
        aggregate[name] = {
            "cells": len(cells),
            "cells_with_documents": len([cell for cell in cells.values() if cell["documents"]]),
            "spans": sum(cell["spans"] for cell in cells.values()),
            "occupancy": _counted(cell["occupancy"] for cell in cells.values()),
            "state": _counted(cell["state"] for cell in cells.values()),
        }
    return aggregate


def _counted(values: Iterable[str]) -> dict[str, int]:
    counted: dict[str, int] = {}
    for value in values:
        counted[value] = counted.get(value, 0) + 1
    return dict(sorted(counted.items()))


def run_over(
    *,
    manifest: Mapping[str, Any],
    folder: Path,
    created: str,
    commit: str,
    inputs: Mapping[str, str],
    part: str,
    with_e2: bool,
) -> tuple[dict[str, Any], list[str], int]:
    """One whole run over one corpus: control, both E1 states, the E2 baseline and the checks."""
    spans = spans_of(manifest)
    zones = zones_of(manifest)
    started = time.monotonic()
    missed = missing_of(manifest, texts_of(manifest, folder))
    control = control_from(spans, missed)
    control_ms = int((time.monotonic() - started) * 1000)
    say(
        f"BASELINE-CONTROL part={part} documents={len(manifest['files'])} spans={len(spans)} "
        f"found={control.found} missing={len(missed)} ms={control_ms}"
    )
    if part == HOLDOUT:
        for (doc_id, category), count in missing_counts(missed).items():
            say(f"BASELINE-CONTROL-MISSING part={part} doc={doc_id} category={category} missing={count}")
    else:
        for doc_id, print_, _ in missed:
            say(f"BASELINE-CONTROL-MISSING part={part} doc={doc_id} print={print_}")
    if not control.ok:
        return ({}, [f"control: {control.found} of {control.wanted} gold spans were found"], 2)

    runs = e1_runs(spans=spans, zones=zones, control=control, created=created, commit=commit, inputs=inputs, part=part)
    for name, run in runs.items():
        numbers = run["corpus_level"]
        say(
            f"BASELINE-E1 part={part} run={name} "
            + " ".join(f"{metric}={written(numbers[metric]['value'])}" for metric in numbers)
            + f" spans={len(spans)}"
        )
    e2 = e2_run(manifest, folder) if with_e2 else None
    if e2 is not None:
        meta = e2["meta"]
        say(
            f"BASELINE-E2 part={part} documents={meta['documents']} leaks={meta[LEAKS]} "
            f"clean={meta['clean']} void={meta['void']} refusals={meta['refusals']}"
        )
    red = findings(runs, e2, control)
    body: dict[str, Any] = {
        "corpus": {
            "documents": len(manifest["files"]),
            "spans": len(spans),
            "zones": len(zones),
            "empty_cells": len(manifest.get("blocked_cells", {})),
        },
        "inputs": dict(inputs),
        "control": {"level": LEVEL, "ok": control.ok, "found": control.found, "wanted": control.wanted},
    }
    for name, run in runs.items():
        body[name] = {
            "level": LEVEL,
            "corpus_level": run["corpus_level"],
            "occupancy": occupancy_of(run["report"]),
        }
    if part == PART:
        body["report"] = runs[BASELINE]["report"]
    if e2 is not None:
        body["e2"] = e2
    body["checks"] = dict.fromkeys(CHECKS, "ok")
    return (body, red, 3 if red else 0)


def local_corpus(folder: Path) -> dict[str, Any]:
    """The development part of the full test set, read out of its local manifest and its gold file.

    The holdout is NOT opened here: only rows of the development part are taken,
    and a gold line of another part is skipped by the identifier of its document.
    """
    manifest = json.loads(LOCAL_FILE.read_text(encoding="utf-8"))
    rows: dict[str, dict[str, Any]] = {}
    for row in manifest["files"]:
        if row["part"] != DEVELOPMENT:
            continue
        rows[row["doc_id"]] = {
            "name": str(row["path"]).removeprefix(f"{LOCAL_DOCUMENTS}/"),
            "doc_id": row["doc_id"],
            "language": row["language"],
            "format": row["format"],
            "doctype": row["doctype"],
            "gold_spans": row["gold_spans"],
            "gold": [],
            "traps": [],
        }
    with folder.joinpath(LOCAL_GOLD).open(encoding="utf-8") as handle:
        for line in handle:
            mark = json.loads(line)
            row = rows.get(mark["doc_id"])
            if row is None:
                continue
            if mark["type"] == "gold":
                row["gold"].append(gold_entry(mark))
            elif mark["type"] == "zone":
                row["traps"].append(trap_entry(mark))
    files = [rows[doc_id] for doc_id in sorted(rows)]
    return {
        "documents": len(files),
        "gold_spans": sum(len(row["gold"]) for row in files),
        "blocked_cells": {
            cell: reason for cell, reason in manifest["blocked_cells"].items() if cell.startswith(DEVELOPMENT)
        },
        "files": files,
    }


# -- the run ------------------------------------------------------------------------------------------------


def say(line: str) -> None:
    print(line, flush=True)


def written(value: float | None) -> str:
    """A rate as it is written into the log; never in exponent form, which would read as a word."""
    return MISSING if value is None else f"{value:.{PLACES}f}"


def text_of(runs: Mapping[str, Any]) -> str:
    """The text form for the run log: every full report of the artifact, through the output gate."""
    module = report()
    pieces: list[str] = []
    for part, body in runs.items():
        if "report" not in body:
            continue
        text = module.render_text(body["report"])
        module.assert_text_safe(text, body["report"])
        pieces.append(f"part {part} run {BASELINE}")
        pieces.append(text)
    return "\n".join(pieces) + "\n"


def moment() -> str:
    return datetime.now(UTC).strftime(report().MOMENT)


def arguments(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="The baseline run of the eval harness (plan 04-22).")
    parser.add_argument("--json", type=Path, default=None, help="where the report is written as JSON")
    parser.add_argument("--text", type=Path, default=None, help="where the report is written as text")
    parser.add_argument("--manifest", type=Path, default=CORPUS_FILE, help="the manifest of the CI corpus")
    parser.add_argument("--folder", type=Path, default=CORPUS_FOLDER, help="the folder of the CI corpus")
    parser.add_argument("--development", type=Path, default=None, help="the folder of the full test set")
    parser.add_argument("--created", default="", help="the moment of the run, in UTC")
    parser.add_argument("--commit", default="", help="the commit of the run, 40 hex characters")
    return parser.parse_args(list(argv))


def main(argv: Sequence[str]) -> int:
    """The whole run; see the head of this file for what every return value means."""
    options = arguments(argv)
    created = options.created or moment()
    commit = options.commit or os.environ.get("GITHUB_SHA", "")
    started = time.monotonic()
    try:
        manifest = corpus(options.manifest)
        inputs = digests_of(options.manifest)
        body, red, code = run_over(
            manifest=manifest,
            folder=options.folder,
            created=created,
            commit=commit,
            inputs=inputs,
            part=PART,
            with_e2=True,
        )
        runs = {"ci_corpus": body}
        if code == 0 and options.development is not None:
            local = local_corpus(options.development)
            body, red, code = run_over(
                manifest=local,
                folder=options.development.joinpath(LOCAL_DOCUMENTS),
                created=created,
                commit=commit,
                inputs={**inputs, "local_manifest": digest(LOCAL_FILE.read_bytes())},
                part=DEVELOPMENT,
                with_e2=False,
            )
            runs[DEVELOPMENT] = body
        for finding in red:
            say(f"BASELINE-CHECK-FAILED {finding}")
        if code != 0:
            return code
        # The writing stands inside the same guard: a report that cannot be written
        # is a refused run with a named reason and never a traceback over a half
        # written file.
        artifact = {"about": ABOUT, "plan": "04-22", "created": created, "commit": commit, "runs": runs}
        if options.json is not None:
            options.json.write_text(json.dumps(artifact, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        if options.text is not None:
            options.text.write_text(text_of(runs), encoding="utf-8", newline="\n")
    except (BaselineError, OSError, KeyError, ValueError) as error:
        say(f"BASELINE-REFUSED reason={type(error).__name__}")
        print(error, file=sys.stderr)
        return 1
    say(
        f"BASELINE-TOTAL parts={len(runs)} documents={sum(run['corpus']['documents'] for run in runs.values())} "
        f"spans={sum(run['corpus']['spans'] for run in runs.values())} checks={len(CHECKS)} "
        f"ms={int((time.monotonic() - started) * 1000)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
