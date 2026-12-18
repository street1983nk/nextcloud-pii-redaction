"""ci/corpus/sampling.json and ci/eval/report.py: the stratification and the report (plan 04-08).

Two things are held here, and they belong together. The first is the written down
stratification: 400 documents, 280 in the development part, 120 in the sealed
holdout. A stratification that does not add up is not a detail, it is a test set
that cannot be built, and the planning of this phase already had to correct one
split that asked 24 documents to occupy 28 cells. Every sum is therefore counted
here, not read.

The second is the report. A leak rate without its measuring level and without the
occupancy of its cell produces comparisons that do not hold (anti pattern of the
research, pitfall 8), so the report carries both with every number, and a cell
under thirty gold spans carries the state zu_wenig instead of a percentage
(threat T-04-22). And because the report is the one thing of this phase that is
printed into a public run log, it may carry numbers, cell names and categories and
nothing else (threat T-04-21); the counter control smuggles a gold value into a
built report and the gate has to go red.

Nothing here reads a repository file at import time (plan 02-12).
"""

import ast
import functools
import importlib.util
import json
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT

REPORT = REPO_ROOT / "ci" / "eval" / "report.py"
METRICS = REPO_ROOT / "ci" / "eval" / "metrics.py"
VAULT = REPO_ROOT / "ci" / "eval" / "holdout.py"
SAMPLING = REPO_ROOT / "ci" / "corpus" / "sampling.json"
SOURCES = REPO_ROOT / "ci" / "corpus" / "sources.json"
NAME_ORIGINS = REPO_ROOT / "ci" / "corpus" / "name_origins.csv"

#: A gold value as it really stands in a test document; it must never reach a report.
GOLD_VALUE = "Mueller-Luedenscheidt"
#: The same thing once more, with the characters that a renderer might mangle.
GOLD_VALUE_RAW = "M\u00fcller-L\u00fcdenscheidt"
#: A document identifier: a name that is no cell name either.
DOC_NAME = "doc_de_0001"


def load(name: str, path: Path) -> ModuleType:
    """A ci module by its path, loaded inside the test (never at import time, plan 02-12)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def report_module() -> ModuleType:
    return load("ci_eval_report", REPORT)


@functools.cache
def metrics() -> ModuleType:
    return load("ci_eval_metrics", METRICS)


@functools.cache
def vault() -> ModuleType:
    return load("ci_eval_holdout", VAULT)


@functools.cache
def sampling() -> dict[str, Any]:
    return json.loads(SAMPLING.read_text(encoding="utf-8"))


class Passed:
    """A positive control that passed: what every number of the harness needs."""

    ok = True
    found = 3
    wanted = 3
    missing: tuple[str, ...] = ()


class Failed:
    """A positive control that did not pass: nothing may be measured on it."""

    ok = False
    found = 2
    wanted = 3
    missing: tuple[str, ...] = ("4f2a",)


def provenance(module: ModuleType, **changed: Any) -> Any:
    """The provenance block of a report: date, commit and the digests of the inputs."""
    fields: dict[str, Any] = {
        "created": "2026-12-18T10:00:00Z",
        "commit": "0" * 40,
        "inputs": {"sampling_json": "a" * 64},
    }
    fields.update(changed)
    return module.Provenance(**fields)


def span(module: ModuleType, index: int, **changed: Any) -> Any:
    """One gold span with every field the stratification needs; 20 characters, no spaces."""
    fields: dict[str, Any] = {
        "doc_id": DOC_NAME,
        "start": index * 100,
        "end": index * 100 + 20,
        "text": "A" * 20,
        "category": "PERSON",
        "origin": "de",
        "doctype": "bescheid",
        "fmt": "pdf_text",
        "language": "de",
        "level": "E1",
    }
    fields.update(changed)
    return module.Span(**fields)


def spans_of(count: int, **changed: Any) -> list[Any]:
    """count gold spans in one cell, each in its own document unless told otherwise."""
    metric = metrics()
    return [span(metric, index, doc_id=f"{DOC_NAME}{index}", **changed) for index in range(count)]


def built(**changed: Any) -> dict[str, Any]:
    """A report over one development cell, everything covered, so nothing leaks."""
    module = report_module()
    spans = changed.pop("spans", spans_of(30))
    coverage = changed.pop("coverage", {item.doc_id: set(range(item.start, item.end)) for item in spans})
    fields: dict[str, Any] = {
        "part": "development",
        "level": "E1",
        "spans": spans,
        "coverage": coverage,
        "control": Passed(),
        "provenance": provenance(module),
    }
    fields.update(changed)
    return module.build_report(**fields)


# -- the stratification adds up ------------------------------------------------------------


def test_the_totals_of_the_stratification_add_up() -> None:
    data = sampling()

    assert data["total"] == 400
    assert sum(data["per_language"].values()) == 400
    assert data["development"]["total"] == 280
    assert sum(data["development"]["per_language"].values()) == 280
    assert data["holdout"]["total"] == 120
    assert sum(data["holdout"]["per_language"].values()) == 120
    assert data["development"]["total"] + data["holdout"]["total"] == data["total"]
    for language in data["languages"]:
        development = data["development"]["per_language"][language]
        holdout = data["holdout"]["per_language"][language]
        assert development + holdout == data["per_language"][language], language
        # The quota holds per language, not only in the sum: 240 * 0.3 = 72, 80 * 0.3 = 24.
        assert holdout == round(data["per_language"][language] * data["holdout"]["quota"]), language


def test_the_development_grid_divides_without_a_rest() -> None:
    data = sampling()
    cells = data["development"]["cells"]

    assert cells["axes"] == ["language", "format", "doctype"]
    assert cells["cells_per_language"] == len(data["formats"]) * len(data["doctypes"]) == 28
    for language, per_cell in cells["documents_per_cell"].items():
        # 28 * 6 = 168 de, 28 * 2 = 56 en and fr: no cell is left with a fraction of a document.
        assert per_cell * cells["cells_per_language"] == data["development"]["per_language"][language], language


def test_the_holdout_grid_is_coarse_because_the_fine_one_cannot_be_occupied() -> None:
    """The correction the planning had to make, counted instead of believed."""
    data = sampling()
    fine = len(data["formats"]) * len(data["doctypes"])
    coarse = data["holdout"]["cells"]

    assert coarse["axes"] == ["language", "format"]
    assert coarse["cells_per_language"] == len(data["formats"]) == 4
    for language, per_cell in coarse["documents_per_cell"].items():
        assert per_cell * coarse["cells_per_language"] == data["holdout"]["per_language"][language], language
    # The counter control of the correction: en and fr hold 24 documents, the fine grid
    # asks for 28 cells, so the fine grid cannot be occupied at all.
    assert data["holdout"]["per_language"]["en"] < fine
    assert data["holdout"]["per_language"]["fr"] < fine
    # And de could occupy it with 2 documents per cell only if the draw were forced, which
    # is exactly why doctype stays a balancing feature here.
    assert data["holdout"]["per_language"]["de"] // fine == 2
    assert sorted(data["strata"]["holdout_balance_only"]) == ["doctype", "name_origin"]


def test_every_projected_number_of_gold_spans_is_the_document_count_times_the_floor() -> None:
    data = sampling()
    floor = data["min_spans_per_document"]

    assert floor == 15
    for part in ("development", "holdout"):
        for language, documents in data[part]["per_language"].items():
            assert data[part]["gold_spans_expected"][language] == documents * floor, (part, language)


def test_a_development_cell_of_a_foreign_language_sits_exactly_on_the_threshold() -> None:
    """The knife edge of this stratification, written down instead of smoothed over."""
    data = sampling()
    floor = data["min_spans_per_document"]
    per_cell = data["development"]["cells"]["documents_per_cell"]

    assert per_cell["de"] * floor == 90
    # 2 documents times 15 spans is exactly 30, the threshold itself and not one span more.
    assert per_cell["en"] * floor == data["min_spans_per_cell"] == 30
    assert per_cell["fr"] * floor == data["min_spans_per_cell"]
    # One document under the floor and the cell is no longer readable; the report has to
    # say so out of the real occupancy, which is what makes the state a measurement.
    assert (per_cell["en"] * floor) - 1 < data["min_spans_per_cell"]


def test_the_closed_lists_are_the_ones_of_the_metrics_module() -> None:
    data, metric = sampling(), metrics()

    assert tuple(data["languages"]) == metric.LANGUAGES
    assert tuple(data["formats"]) == metric.FORMATS
    assert tuple(data["doctypes"]) == metric.DOCTYPES
    assert tuple(data["name_origins"]) == metric.ORIGINS
    assert data["min_spans_per_cell"] == metric.MIN_SPANS


def test_the_name_origin_axis_carries_a_minimum_and_no_document_count() -> None:
    """A span property cannot be a document target: the full cross would be 224 cells over 168 documents."""
    data = sampling()

    assert data["strata"]["development_minimum_only"] == ["name_origin"]
    assert "name_origin" not in data["development"]["cells"]["axes"]
    full_cross = len(data["formats"]) * len(data["doctypes"]) * len(data["name_origins"])
    assert full_cross > data["development"]["per_language"]["de"]
    assert data["min_gold_persons_per_origin"] == 30
    for language, spans in data["development"]["gold_spans_expected"].items():
        # 2520 / 8 = 315 de, 840 / 8 = 105 en and fr: the marginal carries the axis.
        assert spans >= len(data["name_origins"]) * data["min_spans_per_cell"], language


def test_the_name_table_really_holds_enough_parts_for_every_group() -> None:
    data = sampling()
    rows = [line for line in NAME_ORIGINS.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    groups = [row.split(",")[0] for row in rows[1:] if row]

    for origin in data["name_origins"]:
        assert groups.count(origin) >= data["min_gold_persons_per_origin"], origin


def test_every_number_of_the_stratification_names_its_reason() -> None:
    data = sampling()

    for key in ("total", "per_language", "development", "holdout", "min_spans_per_cell", "seed"):
        assert key in data["reasons"], key
        assert len(data["reasons"][key]) > 80, key
    # A reason that names a key which does not exist would send the next reader nowhere.
    for key in data["reasons"]:
        head = key.split(".")[0]
        assert head in data or head in data["strata"], key


def test_the_coverage_of_real_structures_is_counted_and_its_gap_is_named() -> None:
    """The statement about the public sources is weighed against the source table itself."""
    data = sampling()
    documents = json.loads(SOURCES.read_text(encoding="utf-8"))["documents"]
    stated = data["structure_source_coverage"]

    for language in data["languages"]:
        of_language = [item for item in documents if item["language"] == language]
        assert stated["documents_per_language"][language] == len(of_language), language
        present = sorted({item["doctype"] for item in of_language})
        assert stated["doctypes_present"][language] == present, language
        missing = sorted(set(data["doctypes"]) - set(present))
        assert stated["doctypes_missing"][language] == missing, language
    # Positive control of the gap: the table really does not carry every type everywhere,
    # so the statement is not a formality.
    assert stated["doctypes_missing"]["fr"] != []


# -- the report carries level, occupancy and interval ----------------------------------------


def test_every_axis_gets_a_table_with_n_value_interval_and_state() -> None:
    module = report_module()
    report = built()

    for axis in module.AXES:
        table = report["tables"][axis]
        assert table, axis
        for name, cell in table.items():
            assert module.NAME.match(name), (axis, name)
            for metric in module.METRIC_NAMES:
                number = cell[metric]
                assert number["level"] == "E1"
                assert number["n"] >= 0
                assert 0.0 <= number["low"] <= number["high"] <= 1.0
                assert number["state"] in (metrics().TOO_FEW, metrics().ENOUGH)


def test_a_cell_of_twentynine_gold_spans_carries_no_percentage_and_thirty_does() -> None:
    metric = metrics()
    thin = built(spans=spans_of(29))["headline"]["leak_rate"]
    thick = built(spans=spans_of(30))["headline"]["leak_rate"]

    assert thin["spans"] == 29
    assert thin["state"] == metric.TOO_FEW
    assert thin["value"] is None
    # The interval stays: the honest statement about a thin cell is its upper bound.
    assert thin["high"] > 0.0
    assert thick["spans"] == 30
    assert thick["state"] == metric.ENOUGH
    assert thick["value"] == 0.0


def test_the_two_main_numbers_stand_first_and_both_carry_an_interval() -> None:
    module = report_module()
    report = built()

    assert list(report) == ["meta", "headline", "precision", "tables", "grid"]
    assert list(report["headline"]) == list(module.HEADLINE) == ["leak_rate", "doc_leak_share"]
    for number in report["headline"].values():
        assert set(number) >= {"level", "k", "n", "spans", "state", "value", "low", "high", "unit"}
        assert number["low"] <= number["high"]


def test_a_number_without_a_level_is_an_error_and_mixed_levels_are_too() -> None:
    module, metric = report_module(), metrics()
    report = built()

    assert module.level_findings(report) == []
    without = json.loads(json.dumps(report))
    del without["headline"]["leak_rate"]["level"]
    assert module.level_findings(without) != []
    with pytest.raises(module.LevelError):
        module.assert_levels(without)

    mixed = json.loads(json.dumps(report))
    mixed["tables"]["format"]["pdf_text"]["leak_rate"]["level"] = "E2"
    with pytest.raises(module.LevelError):
        module.assert_levels(mixed)
    # And the mixture is refused at the source as well, not only afterwards.
    with pytest.raises(ValueError, match="E2"):
        built(spans=[*spans_of(29), span(metric, 99, doc_id="doc_de_0099", level="E2")])


def test_a_level_that_is_no_level_is_refused() -> None:
    with pytest.raises(ValueError, match="E1"):
        built(level="E3")


def test_a_part_that_is_no_part_is_refused() -> None:
    with pytest.raises(ValueError, match="development"):
        built(part="everything")


# -- occupancy: target against actual, and the gap -------------------------------------------


def test_a_cell_that_was_never_measured_is_shown_as_a_gap_and_never_left_out() -> None:
    module, data = report_module(), sampling()
    report = built()

    grid = report["grid"]
    assert len(grid) == len(data["languages"]) * data["development"]["cells"]["cells_per_language"] == 84
    occupied = [name for name, cell in grid.items() if cell["occupancy"] != module.GAP]
    assert occupied == ["de_pdf_text_bescheid"]
    gap = grid["de_pdf_scan_urteil"]
    assert gap["occupancy"] == module.GAP
    assert gap["documents"] == 0
    assert gap["target_documents"] == 6
    assert gap["leak_rate"]["value"] is None
    assert gap["state"] == metrics().TOO_FEW


def test_every_axis_table_carries_its_whole_closed_list_and_marks_the_rest_a_gap() -> None:
    """Not only the grid: an axis table that leaves its unmeasured cells out hides them."""
    module, data = report_module(), sampling()
    report = built()

    expected = {
        "format": data["formats"],
        "doctype": data["doctypes"],
        "name_origin": data["name_origins"],
        "language": data["languages"],
    }
    for axis, names in expected.items():
        assert list(report["tables"][axis]) == list(names), axis
        measured = [name for name, cell in report["tables"][axis].items() if cell["spans"] > 0]
        gaps = [name for name, cell in report["tables"][axis].items() if cell["occupancy"] == module.GAP]
        assert len(measured) == 1, axis
        assert len(gaps) == len(names) - 1, axis
    # The category axis has no closed list yet, so it shows what was measured and nothing else.
    assert list(report["tables"]["category"]) == ["PERSON"]


def test_a_cell_whose_actual_occupancy_differs_from_the_target_shows_both_numbers() -> None:
    module = report_module()
    report = built(spans=spans_of(30))

    cell = report["grid"]["de_pdf_text_bescheid"]
    # 30 spans in 30 documents against a target of 6: both numbers stand there.
    assert cell["documents"] == 30
    assert cell["target_documents"] == 6
    assert cell["occupancy"] == module.DEVIATES

    exact = built(spans=[span(metrics(), index, doc_id=f"{DOC_NAME}{index % 6}") for index in range(30)])
    assert exact["grid"]["de_pdf_text_bescheid"]["documents"] == 6
    assert exact["grid"]["de_pdf_text_bescheid"]["occupancy"] == module.OK


def test_the_holdout_checks_language_and_format_only_and_never_calls_the_rest_a_gap() -> None:
    module, metric = report_module(), metrics()
    report = built(part="holdout")

    assert list(report["grid"]) == [f"{language}_{fmt}" for language in metric.LANGUAGES for fmt in metric.FORMATS]
    assert report["grid"]["de_pdf_text"]["target_documents"] == 18
    assert report["grid"]["en_odt"]["occupancy"] == module.GAP
    for axis in ("doctype", "name_origin"):
        for name, cell in report["tables"][axis].items():
            assert cell["occupancy"] == module.BALANCE_ONLY, (axis, name)
            assert cell["state"] == metric.TOO_FEW, (axis, name)
            assert cell["leak_rate"]["value"] is None, (axis, name)
    # The counter control: in the development part the same axis is checked and can be a gap.
    assert report_module().GAP in {cell["occupancy"] for cell in built()["tables"]["doctype"].values()}


def test_a_balance_only_cell_stays_zu_wenig_even_when_it_is_full() -> None:
    """A cell whose occupancy was never controlled is not comparable, however many spans it holds."""
    metric = metrics()
    report = built(part="holdout", spans=spans_of(100))

    assert report["tables"]["doctype"]["bescheid"]["leak_rate"]["spans"] == 100
    assert report["tables"]["doctype"]["bescheid"]["state"] == metric.TOO_FEW
    assert report["tables"]["doctype"]["bescheid"]["leak_rate"]["value"] is None
    # On the same axis of the development part 100 spans do carry a number.
    assert built(spans=spans_of(100))["tables"]["doctype"]["bescheid"]["state"] == metric.ENOUGH


# -- nothing pretty out of nothing -------------------------------------------------------------


def test_a_report_over_no_document_at_all_shows_no_number() -> None:
    module, metric = report_module(), metrics()
    report = built(spans=[], coverage={})

    assert report["meta"]["documents"] == 0
    assert report["meta"]["spans"] == 0
    for number in report["headline"].values():
        assert number["n"] == 0
        assert number["value"] is None
        assert number["state"] == metric.TOO_FEW
        # The interval of nothing is the whole range, never a narrow zero.
        assert (number["low"], number["high"]) == (0.0, 1.0)
    assert {cell["occupancy"] for cell in report["grid"].values()} == {module.GAP}
    assert metric.ENOUGH not in render_of(report)
    assert report["precision"]["rate"]["value"] is None


def test_a_report_over_no_find_at_all_reads_as_a_full_leak_and_never_as_zero() -> None:
    report = built(coverage={})

    assert report["headline"]["leak_rate"]["value"] == 1.0
    assert report["headline"]["doc_leak_share"]["value"] == 1.0
    assert report["tables"]["category"]["PERSON"]["recall_overlap"]["value"] == 0.0
    assert report["tables"]["category"]["PERSON"]["recall_exact"]["value"] == 0.0
    # And the interval of a full leak does not reach down to zero.
    assert report["headline"]["leak_rate"]["low"] > 0.9


def test_a_rate_with_nothing_to_divide_never_reads_belastbar() -> None:
    """Found by looking at a real report: 40 gold spans and not one find read belastbar."""
    metric = metrics()
    spans = spans_of(30)
    without = built(spans=spans)["precision"]["rate"]

    assert without["spans"] == 30
    assert without["n"] == 0
    assert without["value"] is None
    assert without["state"] == metric.TOO_FEW
    # Counter control: one find on the same gold and the same rate carries a number.
    found = [metric.Found(doc_id=spans[0].doc_id, start=spans[0].start, end=spans[0].end, level="E1")]
    with_one = built(spans=spans, found=found)["precision"]["rate"]
    assert (with_one["n"], with_one["value"], with_one["state"]) == (1, 1.0, metric.ENOUGH)


def test_the_text_form_holds_one_line_per_node_and_stays_readable() -> None:
    """A run log of a few thousand lines is read by nobody; nothing is left out for it."""
    report = built()
    lines = render_of(report).splitlines()

    assert len(lines) < 700
    # Every cell of the grid stands there with its own line, gap or not.
    for name in report["grid"]:
        assert any(line.startswith(f"grid.{name} ") for line in lines), name
        for metric_name in report_module().METRIC_NAMES:
            assert any(line.startswith(f"grid.{name}.{metric_name} ") for line in lines), (name, metric_name)


def test_a_positive_control_that_did_not_pass_stops_the_report_even_without_a_span() -> None:
    with pytest.raises(ValueError, match="positive control"):
        built(control=Failed())
    with pytest.raises(ValueError, match="positive control"):
        built(spans=[], coverage={}, control=Failed())


def test_precision_counts_every_false_alarm_once_and_shows_its_targets() -> None:
    metric = metrics()
    spans = spans_of(30)
    found = [metric.Found(doc_id=item.doc_id, start=item.start, end=item.end, level="E1") for item in spans[:20]] + [
        metric.Found(doc_id=DOC_NAME, start=9000, end=9010, level="E1")
    ]
    zones = [metric.Zone(doc_id=DOC_NAME, start=8990, end=9020, target="traps")]
    report = built(spans=spans, found=found, zones=zones)

    assert report["precision"]["tp"] == 20
    assert report["precision"]["fp"] == 1
    assert report["precision"]["traps"] == 1
    assert report["precision"]["officials"] == 0
    assert report["precision"]["no_gold"] == 0
    assert report["precision"]["rate"]["level"] == "E1"
    assert report["precision"]["rate"]["n"] == 21


# -- the provenance block -----------------------------------------------------------------------


def test_the_report_names_date_commit_and_the_digest_of_every_input() -> None:
    report = built()

    assert report["meta"]["created"] == "2026-12-18T10:00:00Z"
    assert report["meta"]["commit"] == "0" * 40
    assert report["meta"]["inputs"] == {"sampling_json": "a" * 64}
    assert report["meta"]["min_spans_per_cell"] == 30
    assert report["meta"]["seed"] == sampling()["seed"]
    assert report["meta"]["part"] == "development"
    assert report["meta"]["level"] == "E1"


@pytest.mark.parametrize(
    "changed",
    [
        {"created": "yesterday"},
        {"created": "2026-13-01T10:00:00Z"},
        {"commit": "nope"},
        {"commit": "A" * 40},
        {"inputs": {"sampling_json": "short"}},
        {"inputs": {GOLD_VALUE: "a" * 64}},
        {"inputs": {"sampling json": "a" * 64}},
    ],
)
def test_a_provenance_of_the_wrong_shape_is_refused(changed: dict[str, Any]) -> None:
    module = report_module()

    with pytest.raises(ValueError, match=r"provenance|commit|created|input"):
        provenance(module, **changed)


def test_an_empty_commit_is_allowed_because_a_local_run_has_none() -> None:
    module = report_module()

    assert provenance(module, commit="").commit == ""


# -- the output gate: numbers, cell names and categories, nothing else -------------------------


def render_of(report: dict[str, Any]) -> str:
    return report_module().render_text(report)


def test_the_text_form_puts_the_two_main_numbers_first() -> None:
    text = render_of(built())
    lines = [line for line in text.splitlines() if line.strip()]

    assert "leak_rate" in text
    head = text.index("leak_rate")
    assert head < text.index("recall_overlap")
    assert lines[0].startswith("report")
    assert "E1" in text
    assert "development" in text


def test_the_text_form_carries_nothing_but_numbers_cell_names_and_categories() -> None:
    module = report_module()
    report = built()

    assert module.text_findings(render_of(report), report) == []
    module.assert_text_safe(render_of(report), report)


@pytest.mark.parametrize("value", [GOLD_VALUE, GOLD_VALUE_RAW, DOC_NAME, "C:/Users/Student/corpus/akte.pdf"])
def test_a_gold_value_smuggled_into_a_report_turns_the_gate_red(value: str) -> None:
    """The counter control of T-04-21, once as a value and once as a cell name."""
    module = report_module()

    as_value = built()
    as_value["tables"]["format"]["pdf_text"]["note"] = value
    assert module.text_findings(module.render_text(as_value), as_value) != []
    with pytest.raises(module.TextLeak):
        module.assert_text_safe(module.render_text(as_value), as_value)

    as_name = built()
    as_name["tables"]["format"][value] = as_name["tables"]["format"]["pdf_text"]
    assert module.text_findings(module.render_text(as_name), as_name) != []


def test_the_finding_names_the_place_and_never_the_value() -> None:
    module = report_module()
    report = built()
    report["tables"]["format"]["pdf_text"]["note"] = GOLD_VALUE

    findings = module.text_findings(module.render_text(report), report)

    assert findings != []
    joined = " ".join(findings)
    assert GOLD_VALUE not in joined
    assert "Mueller" not in joined
    assert "line" in joined


def test_the_gate_lets_the_declared_digests_through_and_no_other_long_word() -> None:
    module = report_module()
    report = built()

    assert module.text_findings(module.render_text(report), report) == []
    # A digest that the report does not declare is not provenance, it is an unknown word.
    other = built()
    other["tables"]["format"]["pdf_text"]["note"] = "b" * 64
    assert module.text_findings(module.render_text(other), other) != []


def test_the_body_of_the_report_passes_the_gate_of_the_vault_itself() -> None:
    """The second, deliberately different pattern: the structural gate of plan 04-06."""
    report = built()
    body = {key: value for key, value in report.items() if key != "meta"}

    assert vault().aggregate_findings(body) == []
    vault().assert_only_aggregates(body)
    # Positive control: the same gate sees a gold value in the same place.
    body["tables"]["format"]["pdf_text"]["note"] = GOLD_VALUE
    assert vault().aggregate_findings(body) != []


def test_the_name_pattern_of_the_report_is_the_one_of_the_vault() -> None:
    assert report_module().NAME.pattern == vault().AGGREGATE_NAME.pattern


def test_a_category_outside_a_given_list_is_refused_at_the_source() -> None:
    """Where the categories are known, the gate judges names and not only shape."""
    assert built(categories=["PERSON", "IBAN"])["tables"]["category"]["PERSON"]["spans"] == 30
    with pytest.raises(ValueError, match="category"):
        built(categories=["IBAN"])


def test_an_uppercase_word_on_the_category_axis_is_let_through_and_that_is_the_limit() -> None:
    """Honest about the residue: without a given list the category axis is judged by shape only."""
    module = report_module()
    report = built(spans=spans_of(30, category="MUSTERMANN"))

    assert module.text_findings(module.render_text(report), report) == []
    # Which is why a lower case value on the same axis cannot even be built.
    with pytest.raises(ValueError, match="category"):
        built(spans=spans_of(30, category="Mustermann"))


# -- the report does no arithmetic of its own ----------------------------------------------------


def source_of_report() -> str:
    return REPORT.read_text(encoding="utf-8")


def test_the_report_divides_nothing_itself_but_asks_the_metrics_module() -> None:
    """Pattern of the plan: report.py orders, occupies and shows; metrics.py calculates."""
    tree = ast.parse(source_of_report())

    divisions = [node for node in ast.walk(tree) if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)]
    assert divisions == []
    assert "import math" not in source_of_report()
    # Positive control of the scan: it does see a division where one stands.
    planted = ast.parse("value = k / n\n")
    assert [node for node in ast.walk(planted) if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)] != []


def test_the_report_names_wilson_only_through_the_metrics_module() -> None:
    source = source_of_report()

    assert "wilson" in source
    assert re.search(r"def wilson", source) is None


def test_the_report_imports_nothing_of_the_product_and_no_document_library() -> None:
    forbidden = ("pii_redaction_backend", "fitz", "pymupdf", "pikepdf", "pypdf", "pdfminer", "numpy")
    imported: list[str] = []
    for node in ast.walk(ast.parse(source_of_report())):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)

    assert [name for name in imported if name.split(".")[0] in forbidden] == []
    # Positive control: the scan does see such an import when one stands in a source.
    planted = ast.parse("import pikepdf\n")
    assert [node for node in ast.walk(planted) if isinstance(node, ast.Import)] != []
