"""The report of the eval harness: tables per stratum, occupancy per cell, level per number (plan 04-08).

A leak rate without its measuring level and without the occupancy of the cell it
comes from produces comparisons that do not hold: 1.1 percent out of E1 next to 0
percent out of E2 is the wrong conclusion waiting to happen (pitfall 8), and a
percentage out of nine gold spans is a number that sounds like a measurement and
is none (threat T-04-22). This module therefore shows no number without three
things beside it: its level E1 or E2, the occupancy n of its cell, and its Wilson
interval.

**It calculates nothing itself.** Every rate, every interval and every state comes
out of ci/eval/metrics.py (leak_rate, doc_leak_share, recall_overlap,
recall_exact, precision, and the wilson interval inside Rate). What this module
does is order, occupy and show: it groups the gold spans along the axes of
ci/corpus/sampling.json, it weighs the actual occupancy of every cell against the
target occupancy written down there, and it names a cell that was never measured
as a gap instead of leaving it out. A test holds that promise: report.py carries
no division at all.

Two parts, two sets of axes, because the holdout was drawn more coarsely on
purpose (plan 04-08, nachgerechnet in sampling.json):

    development   language times format times doctype, 28 cells per language,
                  checked against a target occupancy; name_origin as a minimum
                  of gold spans, because a name origin is a property of a span
                  and never of a document.
    holdout       language times format alone, 4 cells per language. doctype and
                  name_origin were only balanced while drawing, never controlled,
                  so a number out of such a cell is shown as zu_wenig and never
                  as a gap: 24 documents cannot occupy 28 fine cells.

Output in two forms. The JSON form is for the gate, the text form for the run
log, and the text form is the one that gets printed where anybody can read it.
What may leave there is a number, a cell name and a category name, and nothing
else (threat T-04-21): no document text, no gold span, no file name, no document
identifier. text_findings() checks exactly that against a closed vocabulary built
out of the closed lists of ci/eval/metrics.py, and names the place of a finding,
never its value. The structural gate assert_only_aggregates() of ci/eval/holdout.py
is the second, deliberately different pattern over the same report.

Two residues, named instead of hidden: the category axis and the names of the
declared inputs are judged by shape (capitals for a category, a short word
character name for an input), because neither is a closed list yet. A value that
has the shape of a category is therefore let through on the category axis. That is
why ci/eval/metrics.py validates the category of every gold span and why the
generator of plan 04-09 assigns it, instead of a document ever writing one.

Imports: the standard library and metrics.py beside it. Nothing of the product,
no document library, no numpy.
"""

import functools
import importlib.util
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Final

EVAL_DIR: Final = Path(__file__).resolve().parent
REPO_ROOT: Final = EVAL_DIR.parents[1]
#: The written down stratification; the only place a target occupancy is read from.
SAMPLING_FILE: Final = REPO_ROOT.joinpath("ci", "corpus", "sampling.json")

#: The parts a report can cover, each with its own set of axes.
#:
#: development and holdout are the two parts of the test set and read their
#: target occupancy out of sampling.json. ci is the small checked in corpus of
#: plan 04-16, which belongs to neither of them: it stands beside the test set,
#: it is stratified by language times format alone, and sampling.json therefore
#: carries no block for it on purpose. A report over it brings its own target
#: occupancy along in ``data`` (plan 04-22), and build_report refuses a part
#: that the given target does not describe.
PARTS: Final = ("development", "holdout", "ci")
#: The axes every report carries a table for; category is the axis of the recall table.
AXES: Final = ("category", "format", "doctype", "name_origin", "language")
#: The four numbers shown per cell, all four out of metrics.py.
METRIC_NAMES: Final = ("leak_rate", "doc_leak_share", "recall_overlap", "recall_exact")
#: The two main numbers of REL-01; they stand first, both with an interval.
HEADLINE: Final = ("leak_rate", "doc_leak_share")

#: The occupancy of a cell: actual against target.
OK: Final = "ok"
DEVIATES: Final = "deviates"
#: What the plan calls "Luecke": a cell of the target occupancy that was never measured.
GAP: Final = "gap"
#: A cell that was only balanced while drawing, never controlled: no gap and no number.
BALANCE_ONLY: Final = "balance_only"
#: An axis without a target occupancy at all, the category axis.
NOT_PLANNED: Final = "not_planned"
#: An axis with a minimum instead of a count: name_origin of the development part.
UNDER_MINIMUM: Final = "under_minimum"
OCCUPANCIES: Final = (OK, DEVIATES, GAP, BALANCE_ONLY, NOT_PLANNED, UNDER_MINIMUM)

#: A cell name, a metric name or an axis name; the very pattern of the vault (plan 04-06).
NAME: Final = re.compile(r"\A[A-Za-z][A-Za-z0-9_]{0,39}\Z")
#: A category of a gold span: capitals, as metrics.py demands of every span.
CATEGORY: Final = re.compile(r"\A[A-Z][A-Z0-9_]{1,29}\Z")
#: A commit of the run, or empty, because a local run has none.
COMMIT: Final = re.compile(r"\A(?:[0-9a-f]{40})?\Z")
#: The sha256 of an input of the run.
DIGEST: Final = re.compile(r"\A[0-9a-f]{64}\Z")
#: The moment a report was built, in UTC.
MOMENT: Final = "%Y-%m-%dT%H:%M:%SZ"
#: A word of the rendered text: everything that is no number and no separator.
WORD: Final = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
#: How a rate is written out; never in exponent form, which would read as a word.
PLACES: Final = 6
#: What stands in place of a value a cell may not carry.
MISSING: Final = "none"

#: Every word the renderer writes by itself; a word beside these has to be a cell name.
LAYOUT: Final = (
    "report",
    "meta",
    "headline",
    "precision",
    "tables",
    "grid",
    "part",
    "level",
    "created",
    "commit",
    "inputs",
    "documents",
    "spans",
    "target_documents",
    "target_spans",
    "occupancy",
    "state",
    "value",
    "low",
    "high",
    "unit",
    "k",
    "n",
    "min_spans_per_cell",
    "seed",
    "grid_axes",
    "tp",
    "fp",
    "gold",
    "rate",
    MISSING,
)


class ReportError(ValueError):
    """Anything that must stop a report before it is built or printed."""


class LevelError(ReportError):
    """A number without its measuring level, or a table over mixed levels (pitfall 8)."""


class TextLeak(ReportError):
    """The text form carries more than numbers, cell names and categories (T-04-21)."""


def _sibling(name: str) -> ModuleType:
    """metrics.py beside this file; the one place a number comes from."""
    spec = importlib.util.spec_from_file_location(f"ci_eval_{name}", Path(__file__).with_name(f"{name}.py"))
    if spec is None or spec.loader is None:
        msg = f"ci/eval/{name}.py cannot be loaded"
        raise ReportError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def metrics() -> ModuleType:
    return _sibling("metrics")


@functools.cache
def sampling(path: Path | None = None) -> dict[str, Any]:
    """The written down target occupancy of ci/corpus/sampling.json."""
    target = SAMPLING_FILE if path is None else path
    return json.loads(target.read_text(encoding="utf-8"))


@dataclass(frozen=True, slots=True)
class Provenance:
    """Date, commit and the sha256 of every input: what makes a report traceable.

    The shapes are narrow on purpose. A provenance block is the one part of a
    report that carries no cell name, so it is the one place where a document
    name could hide; a moment, a commit and a digest cannot.
    """

    created: str
    commit: str
    inputs: Mapping[str, str]

    def __post_init__(self) -> None:
        try:
            # The Z of MOMENT is the zone itself, so no zone has to be attached here.
            datetime.strptime(self.created, MOMENT)
        except ValueError as error:
            msg = f"the created moment of a provenance is {MOMENT} in UTC, {self.created!r} is none"
            raise ReportError(msg) from error
        if not COMMIT.match(self.commit):
            msg = f"the commit of a provenance is 40 hex characters or empty, {self.commit!r} is neither"
            raise ReportError(msg)
        for name, digest in self.inputs.items():
            if not NAME.match(name):
                msg = f"an input of a provenance is named like a cell, {name!r} is not"
                raise ReportError(msg)
            if not DIGEST.match(digest):
                msg = f"the input {name} of a provenance carries no sha256"
                raise ReportError(msg)


# -- building the report -------------------------------------------------------------------


def build_report(
    *,
    part: str,
    level: str,
    spans: Sequence[Any],
    coverage: Mapping[str, Any],
    control: Any,
    provenance: Provenance,
    found: Sequence[Any] = (),
    zones: Sequence[Any] = (),
    categories: Sequence[str] | None = None,
    data: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The whole report of one part on one measuring level, as a JSON ready mapping."""
    metric = metrics()
    if part not in PARTS:
        msg = f"a report covers one of the parts {PARTS}, never {part!r}"
        raise ReportError(msg)
    if level not in metric.LEVELS:
        msg = f"a report runs on one of the levels {metric.LEVELS}, never {level!r}"
        raise ReportError(msg)
    _check_categories(spans, categories)
    target = dict(sampling() if data is None else data)
    if part not in target:
        msg = f"the given target occupancy describes no part {part!r}; a report of it has to bring one along"
        raise ReportError(msg)
    grid_axes = tuple(target[part]["cells"]["axes"])
    headline = {
        name: _number(_measure(name, spans, coverage, level=level, control=control), balance_only=False)
        for name in HEADLINE
    }
    report: dict[str, Any] = {
        "meta": {
            "part": part,
            "level": level,
            "created": provenance.created,
            "commit": provenance.commit,
            "inputs": dict(provenance.inputs),
            "min_spans_per_cell": target["min_spans_per_cell"],
            "seed": target["seed"],
            "documents": len({item.doc_id for item in spans}),
            "spans": len(spans),
            "grid_axes": list(grid_axes),
        },
        "headline": headline,
        "precision": _precision(found, spans, zones, level=level),
        "tables": {
            axis: _table(axis, spans, coverage, level=level, control=control, part=part, target=target) for axis in AXES
        },
        "grid": _grid(spans, coverage, level=level, control=control, part=part, target=target),
    }
    assert_levels(report)
    return report


def _check_categories(spans: Sequence[Any], categories: Sequence[str] | None) -> None:
    """Where the categories are known, a span outside the list is refused at the source."""
    if categories is None:
        return
    allowed = set(categories)
    other = sorted({item.category for item in spans} - allowed)
    if other:
        msg = f"these gold spans name a category outside the given list: {other}"
        raise ReportError(msg)


def _measure(name: str, spans: Sequence[Any], coverage: Mapping[str, Any], *, level: str, control: Any) -> Any:
    """One of the four numbers, always out of metrics.py and never out of this file."""
    metric = metrics()
    worker = {
        "leak_rate": metric.leak_rate,
        "doc_leak_share": metric.doc_leak_share,
        "recall_overlap": metric.recall_overlap,
        "recall_exact": metric.recall_exact,
    }[name]
    return worker(list(spans), coverage, level=level, control=control)


def _number(rate: Any, *, balance_only: bool) -> dict[str, Any]:
    """One rate as it is shown: level, occupancy, state, value and the wilson interval."""
    metric = metrics()
    # n equal to zero is thin as well, whatever the cell holds in gold spans: a state
    # belastbar beside a value that does not exist would read as a measurement and is none.
    thin = balance_only or rate.state == metric.TOO_FEW or rate.n == 0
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


def _precision(found: Sequence[Any], spans: Sequence[Any], zones: Sequence[Any], *, level: str) -> dict[str, Any]:
    result = metrics().precision(list(found), list(spans), list(zones), level=level)
    return {
        "level": result.level,
        "tp": result.tp,
        "fp": result.fp,
        "officials": result.officials,
        "traps": result.traps,
        "no_gold": result.no_gold,
        "gold": result.gold,
        "rate": _number(result.rate, balance_only=False),
    }


def _cell(
    spans: Sequence[Any],
    coverage: Mapping[str, Any],
    *,
    level: str,
    control: Any,
    target_documents: int | None,
    target_spans: int | None,
    balance_only: bool,
) -> dict[str, Any]:
    """One cell with its occupancy, its state and its four numbers."""
    metric = metrics()
    documents = len({item.doc_id for item in spans})
    thin = balance_only or len(spans) < metric.MIN_SPANS
    cell: dict[str, Any] = {
        "documents": documents,
        "spans": len(spans),
        "target_documents": target_documents,
        "target_spans": target_spans,
        "occupancy": _occupancy(documents, len(spans), target_documents, target_spans, balance_only=balance_only),
        "state": metric.TOO_FEW if thin else metric.ENOUGH,
    }
    for name in METRIC_NAMES:
        cell[name] = _number(_measure(name, spans, coverage, level=level, control=control), balance_only=balance_only)
    return cell


def _occupancy(
    documents: int, spans: int, target_documents: int | None, target_spans: int | None, *, balance_only: bool
) -> str:
    """Actual against target: ok, a deviation, a gap, a minimum not reached, or no target at all."""
    if balance_only:
        return BALANCE_ONLY
    if target_documents is not None:
        if documents == 0:
            return GAP
        return OK if documents == target_documents else DEVIATES
    if target_spans is not None:
        if spans == 0:
            return GAP
        return OK if spans >= target_spans else UNDER_MINIMUM
    return NOT_PLANNED


def _table(
    axis: str,
    spans: Sequence[Any],
    coverage: Mapping[str, Any],
    *,
    level: str,
    control: Any,
    part: str,
    target: Mapping[str, Any],
) -> dict[str, dict[str, Any]]:
    """One table per axis, with every cell the stratification asks for, gaps included."""
    grouped = _grouped(axis, spans)
    balance_only = axis in target["strata"]["holdout_balance_only"] and part == "holdout"
    names = _cell_names(axis, part, target, grouped)
    targets = _axis_targets(axis, part, target)
    minimum = _axis_minimum(axis, part, target)
    return {
        name: _cell(
            grouped.get(name, ()),
            coverage,
            level=level,
            control=control,
            target_documents=targets.get(name),
            target_spans=minimum,
            balance_only=balance_only,
        )
        for name in names
    }


def _grouped(axis: str, spans: Sequence[Any]) -> dict[str, list[Any]]:
    """The gold spans of one axis, keyed by the value of that axis."""
    reader = {
        "category": lambda item: item.category,
        "format": lambda item: item.fmt,
        "doctype": lambda item: item.doctype,
        "name_origin": lambda item: item.origin,
        "language": lambda item: item.language,
    }[axis]
    grouped: dict[str, list[Any]] = {}
    for item in spans:
        grouped.setdefault(reader(item), []).append(item)
    return grouped


def _closed(axis: str, target: Mapping[str, Any]) -> tuple[str, ...]:
    """The closed list of an axis; the category axis has none yet and is judged by shape."""
    key = {"format": "formats", "doctype": "doctypes", "name_origin": "name_origins", "language": "languages"}
    return () if axis == "category" else tuple(target[key[axis]])


def _cell_names(axis: str, part: str, target: Mapping[str, Any], grouped: Mapping[str, list[Any]]) -> tuple[str, ...]:
    """Every cell the table shows: the closed list, plus whatever was measured beside it."""
    closed = _closed(axis, target)
    if not closed:
        return tuple(sorted(grouped))
    extra = tuple(sorted(set(grouped) - set(closed)))
    return closed + extra


def _axis_targets(axis: str, part: str, target: Mapping[str, Any]) -> dict[str, int]:
    """The target document count per cell of an axis, summed out of the grid of the part."""
    cells = target[part]["cells"]
    axes = tuple(cells["axes"])
    if axis not in axes:
        return {}
    summed: dict[str, int] = {}
    for key, documents in _grid_targets(part, target).items():
        name = key[axes.index(axis)]
        summed[name] = summed.get(name, 0) + documents
    return summed


def _axis_minimum(axis: str, part: str, target: Mapping[str, Any]) -> int | None:
    """The minimum of gold spans an axis carries instead of a document count."""
    if axis != "name_origin" or axis in target[part]["cells"]["axes"]:
        return None
    if axis in target["strata"]["holdout_balance_only"] and part == "holdout":
        return None
    return target["min_gold_persons_per_origin"] if axis in target["strata"]["development_minimum_only"] else None


def _grid_targets(part: str, target: Mapping[str, Any]) -> dict[tuple[str, ...], int]:
    """Every cell of the grid of a part with its target document count."""
    cells = target[part]["cells"]
    axes = tuple(cells["axes"])
    per_cell = cells["documents_per_cell"]
    values = [_closed(axis, target) for axis in axes]
    grid: dict[tuple[str, ...], int] = {}
    for key in _combinations(values):
        grid[key] = per_cell[key[axes.index("language")]]
    return grid


def _combinations(values: Sequence[Sequence[str]]) -> list[tuple[str, ...]]:
    """The cross of the axis values, first axis outermost, without itertools and without a division."""
    combined: list[tuple[str, ...]] = [()]
    for axis_values in values:
        combined = [(*head, value) for head in combined for value in axis_values]
    return combined


def _grid(
    spans: Sequence[Any],
    coverage: Mapping[str, Any],
    *,
    level: str,
    control: Any,
    part: str,
    target: Mapping[str, Any],
) -> dict[str, dict[str, Any]]:
    """The checked grid of the part: every cell, measured or a gap."""
    axes = tuple(target[part]["cells"]["axes"])
    readers = {
        "language": lambda item: item.language,
        "format": lambda item: item.fmt,
        "doctype": lambda item: item.doctype,
    }
    grouped: dict[tuple[str, ...], list[Any]] = {}
    for item in spans:
        grouped.setdefault(tuple(readers[axis](item) for axis in axes), []).append(item)
    return {
        "_".join(key): _cell(
            grouped.get(key, ()),
            coverage,
            level=level,
            control=control,
            target_documents=documents,
            target_spans=None,
            balance_only=False,
        )
        for key, documents in _grid_targets(part, target).items()
    }


# -- the level is a duty, not a footnote -----------------------------------------------------


def level_findings(report: Mapping[str, Any]) -> list[str]:
    """Every number of a report that carries no level, and every level beside the one of the run."""
    level = report.get("meta", {}).get("level")
    if level is None:
        return ["report: the report names no measuring level"]
    return _level_findings(report, "report", level)


def _level_findings(node: Any, path: str, level: str) -> list[str]:
    found: list[str] = []
    if isinstance(node, Mapping):
        numbers = {"k", "n", "value", "low", "high"} & set(node)
        if numbers and "level" not in node:
            found.append(f"{path}: a number without its measuring level")
        if "level" in node and node["level"] != level:
            found.append(f"{path}: a number of another measuring level")
        for key, value in node.items():
            found.extend(_level_findings(value, f"{path}.{key}", level))
    elif isinstance(node, list | tuple):
        for index, value in enumerate(node):
            found.extend(_level_findings(value, f"{path}.{index}", level))
    return found


def assert_levels(report: Mapping[str, Any]) -> None:
    """A table without a level, or over mixed levels, is an error and never a footnote."""
    findings = level_findings(report)
    if findings:
        msg = "this report mixes measuring levels or hides one: " + "; ".join(findings)
        raise LevelError(msg)


# -- the output gate -----------------------------------------------------------------------


def render_text(report: Mapping[str, Any]) -> str:
    """The text form for the run log: the two main numbers first, then the tables."""
    meta = report.get("meta", {})
    lines = [f"report {meta.get('part', MISSING)} {meta.get('level', MISSING)}"]
    for key, value in report.items():
        lines.extend(_rendered(value, key))
    return "\n".join(lines) + "\n"


def _rendered(node: Any, path: str) -> list[str]:
    """One line per node for the scalars it holds, then a line per child below it.

    Written out this way and not one line per field, because a report over 84 grid
    cells would otherwise be a few thousand lines nobody reads. Nothing is left out
    for it: a key this module never put into the report lands on its node's line
    just as well, which is what makes the gate below see a smuggled value.
    """
    if isinstance(node, Mapping):
        scalars = [(key, value) for key, value in node.items() if not _is_node(value)]
        lines = [_line(path, scalars)] if scalars else []
        for key, value in node.items():
            if _is_node(value):
                lines.extend(_rendered(value, f"{path}.{key}"))
        return lines
    if isinstance(node, list | tuple):
        if any(_is_node(value) for value in node):
            lines = []
            for index, value in enumerate(node):
                lines.extend(_rendered(value, f"{path}.{index}"))
            return lines
        return [f"{path} " + " ".join(_written(value) for value in node)]
    return [f"{path} {_written(node)}"]


def _is_node(value: Any) -> bool:
    return isinstance(value, Mapping | list | tuple)


def _line(path: str, scalars: Sequence[tuple[str, Any]]) -> str:
    return f"{path} " + " ".join(f"{key} {_written(value)}" for key, value in scalars)


def _written(value: Any) -> str:
    """A scalar as it is written: a rate with fixed places, never in exponent form."""
    if value is None:
        return MISSING
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{PLACES}f}"
    return str(value)


def vocabulary(report: Mapping[str, Any]) -> frozenset[str]:
    """Every word the text form of a report may carry, built out of the closed lists.

    Deliberately not built out of the report itself: a cell name smuggled into a
    report must not make itself legal by standing there.
    """
    metric = metrics()
    target = sampling()
    words = set(LAYOUT) | set(AXES) | set(METRIC_NAMES) | set(OCCUPANCIES) | set(PARTS)
    words |= set(metric.LEVELS) | set(metric.UNITS) | set(metric.TARGETS) | {metric.TOO_FEW, metric.ENOUGH}
    words |= set(metric.LANGUAGES) | set(metric.FORMATS) | set(metric.DOCTYPES) | set(metric.ORIGINS)
    # A part sampling.json does not describe (the CI corpus of plan 04-16) brings its
    # own target along; its grid is language times format and its cell names are
    # therefore the ones of the holdout part, which stands written down right here.
    for part in (name for name in PARTS if name in target):
        words |= {"_".join(key) for key in _grid_targets(part, target)}
    for name in report.get("tables", {}).get("category", {}):
        if CATEGORY.match(name):
            words.add(name)
    words |= {name for name in report.get("meta", {}).get("inputs", {}) if NAME.match(name)}
    return frozenset(words)


def text_findings(text: str, report: Mapping[str, Any]) -> list[str]:
    """Every word of a rendered report that is no number, no cell name and no category.

    A finding names its place and never its value, because the value is exactly
    what must not leave a gate run (T-04-21).
    """
    allowed = vocabulary(report)
    findings: list[str] = []
    for number, line in enumerate(_without_provenance(text, report).splitlines(), start=1):
        for index, word in enumerate(WORD.findall(line), start=1):
            if word not in allowed:
                findings.append(f"line {number}, word {index}: no number, no cell name and no category")
    return findings


def _without_provenance(text: str, report: Mapping[str, Any]) -> str:
    """The text without the moment, the commit and the digests the report declares itself."""
    meta = report.get("meta", {})
    declared: Iterable[str] = [
        str(meta.get("created", "")),
        str(meta.get("commit", "")),
        *[str(digest) for digest in meta.get("inputs", {}).values()],
    ]
    for value in declared:
        if value:
            text = text.replace(value, "")
    return text


def assert_text_safe(text: str, report: Mapping[str, Any]) -> None:
    """The gate before the text form is printed anywhere."""
    findings = text_findings(text, report)
    if findings:
        msg = "this text carries more than numbers, cell names and categories: " + "; ".join(findings)
        raise TextLeak(msg)
