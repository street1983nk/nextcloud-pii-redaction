"""ci/eval/run_baseline.py: the baseline run of the eval harness over a real corpus (plan 04-22).

Until here the harness was green on cases somebody calculated by hand (plan
04-08) and on zoo files built for one leak class each (plan 04-13). A yardstick
that never ran over a whole corpus has not shown its own fitness, and success
criterion 3 of this phase asks for exactly that: real numbers over a real
corpus, with the occupancy of every cell beside them.

Three runs against two known states, and the third one is the real test:

    baseline E1   the gold spans against an EMPTY find list: on corpus level a
                  leak rate of 1, a document share of 1 and a recall of 0.
    baseline E2   the unredacted templates through ci/eval/e2_scan.py: every
                  single one of them judges "leaks", and none of them "clean".
    ceiling E1    the gold against itself: leak rate 0 and recall exactly 1. If
                  the comparison cannot find its own gold in its own document,
                  every later number is worthless (pitfall 9, spike 5.2: the
                  exact comparison found 81 of 88 in the unredacted original).

The counter control of the ceiling stands here as well, and it is not a
formality: a coverage built out of the NON SPACE places of every gold span
alone, which looks like the same thing, measures recall exact 0.65 on this
corpus, because the inner space of a two part name belongs to the core of its
span. So the ceiling check tests something, and the shape of its coverage is a
measured decision and not a taste.

What the plan assumed and what was measured: plan 04-22 wrote that the CI corpus
carries twelve documents and that no single cell of it reaches the threshold of
thirty gold spans. Measured on 2026-12-22 it carries ELEVEN documents and 198
gold spans, because the cell ci/fr/pdf_scan stayed empty for a missing OCR
language file (plan 04-16), and the cells of the axes language, format and
doctype all lie at 36 gold spans and above, so they carry a percentage with
every right. What is held here is therefore the rule itself and not that
assumption: a cell under thirty gold spans carries no percentage, and this
corpus occupies cells on BOTH sides of the threshold, which is what makes the
rule testable at all.

No gold value stands on an assert line of this file, and everything the run
writes is searched for every single one of them with a pattern of its own.
"""

import ast
import functools
import importlib.util
import json
import zipfile
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT

RUN_BASELINE = REPO_ROOT / "ci" / "eval" / "run_baseline.py"
REPORT = REPO_ROOT / "ci" / "eval" / "report.py"
METRICS = REPO_ROOT / "ci" / "eval" / "metrics.py"
MATCH = REPO_ROOT / "ci" / "eval" / "match.py"
HOLDOUT = REPO_ROOT / "ci" / "eval" / "holdout.py"
PHASE = REPO_ROOT / ".planning" / "phases" / "04-testsatz-leck-zoo-und-eval-harness"
ARTIFACT = PHASE / "04-BASELINE.json"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "python.yml"
#: The step of the workflow that runs the baseline over the checked in corpus.
STEP = "Baseline report of the eval harness"
#: The step the baseline has to stand behind: a report of a broken harness proves nothing.
AFTER = "Tests"
#: The name the report carries both in the run line and in the upload of the workflow.
REPORT_NAME = "04-BASELINE-ci"
#: A moment that makes two runs comparable; it is provenance and never a measurement.
MOMENT = "2026-12-22T09:00:00Z"


def load(name: str, path: Path) -> ModuleType:
    """A ci module by its path, loaded inside the test and never at import time (plan 02-12)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def baseline() -> ModuleType:
    return load("ci_eval_run_baseline", RUN_BASELINE)


@functools.cache
def report_module() -> ModuleType:
    return load("ci_eval_report", REPORT)


@functools.cache
def metrics() -> ModuleType:
    return load("ci_eval_metrics", METRICS)


@functools.cache
def matching() -> ModuleType:
    return load("ci_eval_match", MATCH)


@functools.cache
def vault() -> ModuleType:
    return load("ci_eval_holdout", HOLDOUT)


@functools.cache
def manifest() -> dict[str, Any]:
    return baseline().corpus()


@functools.cache
def spans() -> tuple[Any, ...]:
    return baseline().spans_of(manifest())


@functools.cache
def control() -> Any:
    """The positive control over the whole CI corpus; the duty before every number below."""
    return baseline().control_of(manifest(), baseline().texts_of(manifest()))


@functools.cache
def runs() -> Mapping[str, Any]:
    """Both E1 runs over the CI corpus: the baseline and the ceiling, with a fixed moment."""
    module = baseline()
    return module.e1_runs(spans=spans(), zones=module.zones_of(manifest()), control=control(), created=MOMENT)


@functools.cache
def e2() -> Mapping[str, Any]:
    """The E2 baseline over the whole CI corpus; the slow run of this file, taken once."""
    return baseline().e2_run(manifest())


@functools.cache
def artifact() -> dict[str, Any]:
    return json.loads(ARTIFACT.read_text(encoding="utf-8"))


def rates(node: Any) -> list[Mapping[str, Any]]:
    """Every rate of a report: a mapping that carries a value, a state, a sample size and a level."""
    found: list[Mapping[str, Any]] = []
    if isinstance(node, Mapping):
        if {"state", "value", "n", "level", "low", "high"} <= set(node):
            found.append(node)
        for value in node.values():
            found.extend(rates(value))
    elif isinstance(node, list | tuple):
        for value in node:
            found.extend(rates(value))
    return found


def gold_values() -> list[str]:
    """Every gold value of the CI corpus."""
    return [entry["text"] for row in manifest()["files"] for entry in row["gold"]]


def searchable_values() -> list[str]:
    """Every gold value that can be told apart from a measurement number at all.

    Measured on 2026-12-22: the corpus carries gold values that are nothing but
    digits and separators, a house number "33" among them, and a report is
    nothing but numbers. Searching such a value as a substring says yes on every
    report and no on none, so it measures the search and not the report. Those
    values are held by the structural gate instead, which lets a string through
    only if it is shaped like a cell name, and a bare number is not; the test
    below plants one and shows the gate going red on it, so this is a division of
    labour between two gates and not a hole.
    """
    return [value for value in gold_values() if any(char.isalpha() for char in value)]


def numeric_value() -> str:
    """One gold value without a single letter; the planted value of the counter control."""
    return next(value for value in gold_values() if not any(char.isalpha() for char in value))


def document_names() -> list[str]:
    return [row["doc_id"] for row in manifest()["files"]] + [row["name"] for row in manifest()["files"]]


def tiny_corpus(folder: Path, *, value: str, inside: str) -> Path:
    """A corpus of one document with one gold span, so the gate can be fired on purpose.

    ``value`` is the gold value and ``inside`` the text the document really
    carries. Where the two differ, the positive control has to fail, and that is
    the counter control of the gate.
    """
    name = "ci-de-docx-bescheid.docx"
    with zipfile.ZipFile(folder / name, "w") as archive:
        archive.writestr("word/document.xml", f"<w:document><w:t>{inside}</w:t></w:document>")
    rows = {
        "documents": 1,
        "gold_spans": 1,
        "blocked_cells": {},
        "files": [
            {
                "name": name,
                "doc_id": "ci-de-docx-bescheid",
                "language": "de",
                "format": "docx",
                "doctype": "bescheid",
                "gold": [{"start": 0, "end": len(value), "text": value, "category": "PERSON", "origin": "de"}],
                "traps": [],
            }
        ],
    }
    target = folder / "tiny_corpus.json"
    target.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8", newline="\n")
    return target


def run_tiny(folder: Path, *, value: str, inside: str) -> int:
    """The whole run over the tiny corpus; the return value is what the gate decided."""
    target = tiny_corpus(folder, value=value, inside=inside)
    return baseline().main(
        [
            "--manifest",
            str(target),
            "--folder",
            str(folder),
            "--json",
            str(folder / "out.json"),
            "--text",
            str(folder / "out.txt"),
            "--created",
            MOMENT,
        ]
    )


# -- the duty before every number: the positive control ---------------------------------------


def test_the_positive_control_finds_every_gold_span_of_the_ci_corpus_in_its_document() -> None:
    """The ceiling of the whole phase: a value that cannot be found voids every number on it."""
    passed = control()

    assert passed.ok, passed.missing
    assert passed.found == passed.wanted == len(spans())
    assert passed.wanted >= 190


def test_a_failed_positive_control_ends_the_run_with_exit_two_and_prints_no_value(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The counter control: the gold value stands in no document, so nothing may be measured."""
    absent = "Unauffindbarix"

    code = run_tiny(tmp_path, value=absent, inside="hier steht etwas ganz anderes")

    printed = capsys.readouterr().out
    assert code == 2
    assert "ci-de-docx-bescheid" in printed
    assert matching().fingerprint(absent) in printed
    assert absent not in printed
    assert not (tmp_path / "out.json").exists()


def test_the_same_run_with_a_findable_value_ends_with_exit_zero(tmp_path: Path) -> None:
    """The positive control of the gate itself: the same harness, the value inside the document."""
    present = "Auffindbarix"

    code = run_tiny(tmp_path, value=present, inside=f"Sehr geehrter Herr {present}, Ihr Antrag")

    assert code == 0
    assert (tmp_path / "out.json").is_file()
    assert (tmp_path / "out.txt").is_file()


# -- the part holdout counts and never fingerprints (plan 04-30, T-04-83) ------------------------
#
# The log of the gate run is public, and the names of the gold come from the public table
# ci/corpus/name_origins.csv: a fingerprint without salt is one dictionary lookup away from
# the value and its document. So a failed positive control over the part holdout names only
# document, category and count; the parts ci and development keep their fingerprints.

#: The line of the count, as run_over writes it for the part holdout.
MISSING_COUNT = "BASELINE-CONTROL-MISSING part=holdout doc={doc} category={category} missing={count}"


def control_run(folder: Path, *, gold: list[tuple[str, str]], inside: str, part: str) -> int:
    """run_over over one document with these (value, category) gold lines; the code of the run."""
    name = f"{TINY_DOC}.docx"
    with zipfile.ZipFile(folder / name, "w") as archive:
        archive.writestr("word/document.xml", f"<w:document><w:t>{inside}</w:t></w:document>")
    marks = [
        {"start": 0, "end": len(value), "text": value, "category": category, "origin": "de"} for value, category in gold
    ]
    held = {
        "documents": 1,
        "gold_spans": len(marks),
        "blocked_cells": {},
        "files": [
            {
                "name": name,
                "doc_id": TINY_DOC,
                "language": "de",
                "format": "docx",
                "doctype": "bescheid",
                "gold": marks,
                "traps": [],
            }
        ],
    }
    _, _, code = baseline().run_over(
        manifest=held, folder=folder, created=MOMENT, commit="", inputs={}, part=part, with_e2=False
    )
    return code


def test_a_failed_control_over_the_holdout_prints_a_count_and_no_fingerprint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    absent = "Unauffindbarix"

    code = control_run(tmp_path, gold=[(absent, "PERSON")], inside="hier steht etwas anderes", part="holdout")

    printed = capsys.readouterr()
    log = printed.out + printed.err
    assert code == 2
    assert MISSING_COUNT.format(doc=TINY_DOC, category="PERSON", count=1) in log.splitlines()
    assert "print=" not in log
    assert print_of(absent) not in log
    assert absent not in log


def test_the_same_failed_control_over_the_development_part_keeps_the_fingerprint(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Counter control: only the part holdout counts; development and ci name the fingerprint."""
    absent = "Unauffindbarix"

    code = control_run(tmp_path, gold=[(absent, "PERSON")], inside="hier steht etwas anderes", part="development")

    log = capsys.readouterr().out
    assert code == 2
    assert f"BASELINE-CONTROL-MISSING part=development doc={TINY_DOC} print={print_of(absent)}" in log.splitlines()
    assert absent not in log


def test_the_count_per_document_and_category_is_the_number_of_missing_spans(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two places of one absent value, one more absent person, one absent IBAN, one found value."""
    present = "Auffindbarix"
    gold = [
        ("Unauffindbarix", "PERSON"),
        ("Unauffindbarix", "PERSON"),
        ("Nirgendwoerin", "PERSON"),
        ("DE00999999999999999999", "IBAN"),
        (present, "PERSON"),
    ]

    code = control_run(tmp_path, gold=gold, inside=f"Sehr geehrter Herr {present}", part="holdout")

    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("BASELINE-CONTROL-MISSING")]
    assert code == 2
    assert sorted(lines) == sorted(
        [
            MISSING_COUNT.format(doc=TINY_DOC, category="IBAN", count=1),
            MISSING_COUNT.format(doc=TINY_DOC, category="PERSON", count=3),
        ]
    )


# -- D-04-06 way a: the original value and its reading (plan 04-25) -------------------------------
#
# The owner decided on 25.12.2026 that a value the text recognition reads otherwise carries both:
# text is the inserted original, read the exact reading at its place. A loader that drops the
# reading makes the measurement blind to the text layer of a scan (T-04-67).

#: An invented value and a reading with one wrong glyph, as a text recognition hands it out.
ORIGINAL = "Platzhalterbrück"
READING = "Platzha1terbrück"
TINY_DOC = "ci-de-docx-bescheid"


def form_two_line(start: int, *, read: str = READING, coords: str = "reader") -> dict[str, Any]:
    """A gold line of form 2 as the builder writes it; reader coordinates unless told otherwise."""
    placed = coords == "reader"
    return {
        "type": "gold",
        "doc_id": TINY_DOC,
        "form": 2,
        "coords": coords,
        "placed": placed,
        "start": start,
        "end": start + (len(read) if placed else len(ORIGINAL)),
        "text": ORIGINAL,
        "read": read if placed else "",
        "read_deviations": 1 if placed else 0,
        "occurrence": 0,
        "source_start": 0,
        "source_end": len(ORIGINAL),
        "category": "CITY",
        "origin": "de",
        "rule": "insert",
    }


def tiny_row(gold: list[dict[str, Any]]) -> dict[str, Any]:
    entry = baseline().gold_entry
    return {
        "name": f"{TINY_DOC}.docx",
        "doc_id": TINY_DOC,
        "language": "de",
        "format": "docx",
        "doctype": "bescheid",
        "gold": [entry(line) for line in gold],
        "traps": [],
    }


def print_of(value: str) -> str:
    return str(matching().fingerprint(value))


def test_the_loader_takes_the_reading_where_a_line_stands_in_reader_coordinates() -> None:
    entry = baseline().gold_entry

    held = entry(form_two_line(8))
    old = entry({"type": "gold", "start": 8, "end": 24, "text": ORIGINAL, "category": "CITY", "origin": "de"})
    unplaced = entry(form_two_line(0, coords="source"))

    assert (print_of(held["text"]), print_of(held["read"])) == (print_of(ORIGINAL), print_of(READING))
    assert "read" not in old
    assert "read" not in unplaced


def test_the_gate_run_takes_the_reading_out_of_the_archive_as_well(tmp_path: Path) -> None:
    gate = load("ci_eval_gate_run_reading", REPO_ROOT / "ci" / "eval" / "gate_run.py")
    row = {"name": f"{TINY_DOC}.docx", "doc_id": TINY_DOC, "part": "holdout", "language": "de"}
    row |= {"format": "docx", "doctype": "bescheid", "gold_spans": 1}
    (tmp_path / "manifest.json").write_text(json.dumps({"files": [row]}), encoding="utf-8", newline="\n")
    (tmp_path / "gold.jsonl").write_text(json.dumps(form_two_line(8)) + "\n", encoding="utf-8", newline="\n")

    [held] = gate.corpus_of(tmp_path)["files"][0]["gold"]

    assert print_of(held["read"]) == print_of(READING)


def test_a_reading_of_another_length_is_the_span_at_its_place() -> None:
    """A reading over a line break is longer than its value; the span is what stands there."""
    broken = "Platzhalter-\nbrück"

    [span] = baseline().spans_of({"files": [tiny_row([form_two_line(8, read=broken)])]})

    assert (span.start, span.end) == (8, 8 + len(broken))


def test_the_positive_control_wants_the_reading_exactly_where_a_form_two_line_stands() -> None:
    texts = {TINY_DOC: f"Wohnort {READING}."}
    control = baseline().control_of

    assert control({"files": [tiny_row([form_two_line(8)])]}, texts).ok
    shifted = control({"files": [tiny_row([form_two_line(7)])]}, texts)
    assert not shifted.ok
    assert shifted.missing == (print_of(ORIGINAL),)
    # Counter control: the same shifted place without a reading passes, because the tolerant
    # search finds the value somewhere; only the reading makes the place checkable at all.
    old = {"type": "gold", "start": 7, "end": 23, "text": ORIGINAL, "category": "CITY", "origin": "de"}
    assert control({"files": [tiny_row([old])]}, texts).ok


def reading_document(folder: Path) -> None:
    """A docx that carries the value ONLY in its reading, the text layer of a scan in small."""
    with zipfile.ZipFile(folder / f"{TINY_DOC}.docx", "w") as archive:
        archive.writestr("word/document.xml", f"<w:document><w:t>Wohnort {READING}.</w:t></w:document>")


def test_e2_sees_a_value_that_only_its_reading_carries(tmp_path: Path) -> None:
    reading_document(tmp_path)

    verdict = baseline().verdict_of(tiny_row([form_two_line(8)]), tmp_path)

    assert verdict["word"] == "leaks"
    assert verdict["values"] == 2
    # Counter control: with the original value alone the same file does not judge leaks; this is
    # the blind spot the reading closes.
    blind = {key: value for key, value in form_two_line(8).items() if key != "read"}
    assert baseline().verdict_of(tiny_row([blind]), tmp_path)["word"] != "leaks"


def test_e2_asks_for_a_reading_that_equals_its_value_only_once(tmp_path: Path) -> None:
    reading_document(tmp_path)

    verdict = baseline().verdict_of(
        tiny_row([form_two_line(8, read=READING), form_two_line(30, read=READING)]), tmp_path
    )

    assert verdict["values"] == 2


# -- the two known states ----------------------------------------------------------------------


def test_the_baseline_of_the_unredacted_template_leaks_everything_on_corpus_level() -> None:
    corpus_level = runs()["baseline"]["corpus_level"]

    assert corpus_level["leak_rate"]["value"] == 1.0
    assert corpus_level["doc_leak_share"]["value"] == 1.0
    assert corpus_level["recall_overlap"]["value"] == 0.0
    assert corpus_level["recall_exact"]["value"] == 0.0
    assert corpus_level["leak_rate"]["k"] == corpus_level["leak_rate"]["n"]
    assert corpus_level["doc_leak_share"]["n"] == manifest()["documents"]


def test_the_ceiling_finds_the_whole_gold_back_on_corpus_level() -> None:
    """If the comparison does not find its own gold, every later number is worthless (T-04-59)."""
    corpus_level = runs()["ceiling"]["corpus_level"]

    assert corpus_level["leak_rate"]["value"] == 0.0
    assert corpus_level["doc_leak_share"]["value"] == 0.0
    assert corpus_level["recall_overlap"]["value"] == 1.0
    assert corpus_level["recall_exact"]["value"] == 1.0
    assert corpus_level["recall_exact"]["k"] == len(spans())


def test_the_ceiling_is_not_free_the_non_space_places_alone_fall_through() -> None:
    """The counter control of the ceiling, with another coverage than the run takes.

    A coverage of the non space places alone covers every character a leak rate
    counts, so the leak rate reads 0 all the same, and recall exact still falls
    through: the inner space of a two part name belongs to the core of its span.
    A ceiling built on that coverage would pass without measuring anything.
    """
    thin: dict[str, set[int]] = {}
    for span in spans():
        thin.setdefault(span.doc_id, set()).update(span.places)

    leak = metrics().leak_rate(list(spans()), thin, level="E1", control=control())
    exact = metrics().recall_exact(list(spans()), thin, level="E1", control=control())
    ceiling = baseline().coverage_of("ceiling", spans())

    assert leak.value == 0.0
    assert exact.value is not None
    assert exact.value < 1.0
    # And the coverage the run really takes is a strict superset of that one.
    assert all(thin[doc_id] < ceiling[doc_id] for doc_id in thin)


# -- the four axes, the occupancy and the threshold ----------------------------------------------


def test_the_report_carries_all_four_axes_with_occupancy_and_interval() -> None:
    tables = runs()["baseline"]["report"]["tables"]

    assert {"category", "format", "doctype", "name_origin"} <= set(tables)
    for axis in ("category", "format", "doctype", "name_origin"):
        assert tables[axis], axis
        for name, cell in tables[axis].items():
            assert cell["occupancy"] in report_module().OCCUPANCIES, (axis, name)
            assert cell["state"] in (metrics().TOO_FEW, metrics().ENOUGH), (axis, name)
            for metric in report_module().METRIC_NAMES:
                assert cell[metric]["n"] >= 0, (axis, name, metric)
                assert 0.0 <= cell[metric]["low"] <= cell[metric]["high"] <= 1.0, (axis, name, metric)


def test_no_number_of_a_thin_cell_carries_a_percentage() -> None:
    """The rule of pattern 5 over both runs: under thirty gold spans no percentage."""
    for name, run in runs().items():
        for rate in rates(run):
            if rate["state"] == metrics().TOO_FEW:
                assert rate["value"] is None, (name, rate["n"])


def test_the_ci_corpus_occupies_cells_on_both_sides_of_the_threshold() -> None:
    """What makes the rule above testable, measured instead of assumed (correction of plan 04-22)."""
    tables = runs()["baseline"]["report"]["tables"]
    states = {axis: {cell["state"] for cell in cells.values()} for axis, cells in tables.items()}

    assert states["format"] == {metrics().ENOUGH}
    assert metrics().ENOUGH in states["doctype"]
    assert metrics().TOO_FEW in states["category"]
    assert metrics().TOO_FEW in states["name_origin"]


def test_the_empty_cell_of_the_corpus_stands_as_a_gap_and_is_never_left_out() -> None:
    """The cell that stayed empty for a missing OCR language file is named, not dropped."""
    grid = runs()["baseline"]["report"]["grid"]
    gaps = sorted(name for name, cell in grid.items() if cell["occupancy"] == report_module().GAP)
    blocked = sorted(name.removeprefix("ci/").replace("/", "_") for name in manifest()["blocked_cells"])

    assert len(grid) == 12
    assert gaps == blocked
    for name in gaps:
        assert grid[name]["documents"] == 0, name
        assert grid[name]["spans"] == 0, name


def test_the_two_measuring_levels_stay_apart() -> None:
    """A table over mixed levels is an error and never a footnote (pitfall 8)."""
    module = report_module()

    for name, run in runs().items():
        assert run["level"] == "E1", name
        assert module.level_findings(run["report"]) == [], name
    assert e2()["meta"]["level"] == "E2"
    assert module.level_findings(e2()) == []


# -- the E2 baseline ------------------------------------------------------------------------------


def test_the_e2_baseline_judges_every_unredacted_document_a_leak() -> None:
    result = e2()

    assert result["meta"]["documents"] == manifest()["documents"]
    assert result["meta"]["leaks"] == manifest()["documents"]
    assert result["meta"]["clean"] == 0
    assert result["meta"]["void"] == 0
    assert result["leak_share"]["value"] == 1.0
    assert result["leak_share"]["level"] == "E2"


def test_the_e2_baseline_names_a_refusal_instead_of_swallowing_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Void is not clean: a channel that cannot run is counted, and the verdict stays a leak."""
    row = next(entry for entry in manifest()["files"] if entry["format"] == "odt")
    monkeypatch.setenv("PATH", str(tmp_path))

    verdict = baseline().verdict_of(row)

    assert verdict["word"] == "leaks"
    assert verdict["refusals"] >= 1
    assert verdict["valid"] is False


# -- nothing but numbers, cell names and categories leaves the run -----------------------------------


def test_the_text_form_passes_the_output_gate_of_the_report() -> None:
    module = report_module()

    for name, run in runs().items():
        text = module.render_text(run["report"])
        assert module.text_findings(text, run["report"]) == [], name


def test_the_run_carries_no_gold_text_and_no_document_name() -> None:
    """The structural gate of plan 04-06 and, beside it, a search with its own pattern."""
    measured = baseline().measured({"ci_corpus": {**runs(), "e2": e2()}})
    written = json.dumps(measured, ensure_ascii=False)

    vault().assert_only_aggregates(measured)
    assert searchable_values()
    for value in searchable_values():
        assert value not in written
    for name in document_names():
        assert name not in written


def test_the_structural_gate_goes_red_on_a_planted_value_of_digits_alone() -> None:
    """The counter control of the division of labour between the two gates (see searchable_values)."""
    measured = baseline().measured({"ci_corpus": dict(runs())})
    measured["ci_corpus"]["baseline"]["corpus_level"]["leak_rate"]["unit"] = numeric_value()

    with pytest.raises(vault().AggregateLeak):
        vault().assert_only_aggregates(measured)


def test_two_runs_give_the_same_report_but_for_the_moment() -> None:
    module = baseline()

    again = module.e1_runs(spans=spans(), zones=module.zones_of(manifest()), control=control(), created=MOMENT)

    assert again == runs()


def test_the_run_does_no_arithmetic_of_its_own() -> None:
    """Every rate comes out of ci/eval/metrics.py; this module orders and shows (plan 04-08)."""
    tree = ast.parse(RUN_BASELINE.read_text(encoding="utf-8"))
    divisions = [node for node in ast.walk(tree) if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)]

    assert divisions == []
    planted = ast.parse("rate = k / n\n")
    assert [node for node in ast.walk(planted) if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)] != []


def test_the_import_gate_of_the_phase_watches_the_new_module() -> None:
    """The module may not import the product, pymupdf or pikepdf (plan 04-07); the gate holds it."""
    from tests.test_zoo_independence import forbidden_imports, watched_files

    assert RUN_BASELINE in watched_files()
    assert forbidden_imports(RUN_BASELINE.read_text(encoding="utf-8")) == []


# -- the artifact and the step in the workflow (task 2) ----------------------------------------------


def test_the_artifact_carries_both_runs_with_level_occupancy_and_interval() -> None:
    written = artifact()

    assert written["plan"] == "04-22"
    assert set(written["runs"]) == {"ci_corpus", "development"}
    for part, run in written["runs"].items():
        assert run["baseline"]["corpus_level"]["leak_rate"]["value"] == 1.0, part
        assert run["baseline"]["corpus_level"]["doc_leak_share"]["value"] == 1.0, part
        assert run["baseline"]["corpus_level"]["recall_overlap"]["value"] == 0.0, part
        assert run["ceiling"]["corpus_level"]["recall_exact"]["value"] == 1.0, part
        assert run["control"]["ok"] is True, part
        for rate in rates(run):
            assert rate["level"] in metrics().LEVELS, part
            assert rate["state"] in (metrics().TOO_FEW, metrics().ENOUGH), part
            assert 0.0 <= rate["low"] <= rate["high"] <= 1.0, part
    assert written["runs"]["ci_corpus"]["corpus"]["documents"] == 11
    assert written["runs"]["ci_corpus"]["report"]["tables"]
    assert written["runs"]["development"]["corpus"]["documents"] >= 200


def test_the_artifact_names_the_sha256_of_every_input_and_the_moment_of_the_run() -> None:
    written = artifact()
    module = report_module()

    assert module.COMMIT.match(written["commit"])
    for part, run in written["runs"].items():
        assert run["inputs"], part
        for name, digest in run["inputs"].items():
            assert module.NAME.match(name), (part, name)
            assert module.DIGEST.match(digest), (part, name)


def test_the_artifact_carries_no_gold_text_and_no_document_name() -> None:
    """The second pattern over the same file: its raw text is searched for every gold value."""
    written = ARTIFACT.read_text(encoding="utf-8")

    assert searchable_values()
    for value in searchable_values():
        assert value not in written
    for name in document_names():
        assert name not in written


def workflow_findings(source: str) -> list[str]:
    """What is wrong with the baseline step of a workflow text; an empty list means nothing is."""
    names = [line.split("- name:", 1)[1].strip() for line in source.splitlines() if line.strip().startswith("- name:")]
    findings: list[str] = []
    if STEP not in names:
        return [f"the workflow carries no step {STEP!r}"]
    if AFTER not in names or names.index(AFTER) > names.index(STEP):
        findings.append(f"the step {STEP!r} does not stand behind {AFTER!r}")
    behind = source.split(f"- name: {STEP}", 1)[1]
    if "ci/eval/run_baseline.py" not in behind.split("- name:", 1)[0]:
        findings.append("the step does not run the baseline of the eval harness")
    # The upload is a step of its own behind it, so that a red run still hands the
    # report out: everything that follows the baseline step is searched for it.
    if "upload-artifact" not in behind or REPORT_NAME not in behind:
        findings.append("the report is not uploaded behind the step")
    return findings


def test_the_workflow_runs_the_baseline_behind_the_tests_and_uploads_the_report() -> None:
    assert workflow_findings(WORKFLOW.read_text(encoding="utf-8")) == []


def test_the_workflow_rule_fires_on_a_mutated_copy_of_the_real_file() -> None:
    """The positive control of the rule above; without it the rule could pass over nothing."""
    source = WORKFLOW.read_text(encoding="utf-8")

    without = source.replace(f"- name: {STEP}", "- name: Something else")
    assert workflow_findings(without) == [f"the workflow carries no step {STEP!r}"]
    renamed = source.replace(f"- name: {AFTER}\n", "- name: Something else\n")
    assert f"the step {STEP!r} does not stand behind {AFTER!r}" in workflow_findings(renamed)
    unpublished = source.replace("upload-artifact", "download-artifact")
    assert "the report is not uploaded behind the step" in workflow_findings(unpublished)
