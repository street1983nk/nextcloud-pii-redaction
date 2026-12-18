"""ci/eval/metrics.py: leak rate, document share, recall, precision and the intervals (plan 04-03).

REL-01 names the leak rate in characters and the share of documents with a leak
as the two main numbers of the test set. They decide later over a release, so a
too kind arithmetic is a silent error (threat T-04-07). Every case below is
therefore counted by hand in its comment: if someone changes a definition, the
test goes red instead of quietly adapting.

Three rules hold over all of it. A rate near zero is reported with a Wilson
interval, never with the normal approximation, because wilson(0, 100) has an
upper bound well above zero and "leak rate 0" out of a small sample is not
"certainly 0". A number over documents carries a bootstrap over documents,
because characters inside one document are not independent. And a cell under
thirty gold spans carries the state "zu_wenig" instead of a percentage.
"""

import functools
import importlib.util
import math
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT

METRICS = REPO_ROOT / "ci" / "eval" / "metrics.py"
MATCH = REPO_ROOT / "ci" / "eval" / "match.py"
NAMES = REPO_ROOT / "ci" / "corpus" / "names.py"
FETCH_PUBLIC = REPO_ROOT / "ci" / "corpus" / "fetch_public.py"


def load(name: str, path: Path) -> ModuleType:
    """A ci module by its path, loaded inside the test (never at import time, plan 02-12)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def metrics() -> ModuleType:
    return load("ci_eval_metrics", METRICS)


@functools.cache
def match() -> ModuleType:
    return load("ci_eval_match", MATCH)


@dataclass(frozen=True, slots=True)
class FailedControl:
    """A positive control that did not pass: what a caller must never measure on."""

    ok: bool = False
    found: int = 1
    wanted: int = 2
    missing: tuple[str, ...] = ("0123456789abcdef",)


def passed() -> Any:
    """A positive control that passed, built by the real module, not faked."""
    return match().positive_control("Max Mustermann", (metrics().Span(**span_fields()),))


def span_fields(**extra: Any) -> dict[str, Any]:
    """A gold span of the test set; every field of the contract is named, never guessed."""
    fields: dict[str, Any] = {
        "doc_id": "d1",
        "start": 0,
        "end": 14,
        "text": "Max Mustermann",
        "category": "PERSON",
        "origin": "de",
        "doctype": "bescheid",
        "fmt": "pdf_text",
        "language": "de",
        "level": "E1",
    }
    fields.update(extra)
    return fields


def span(**extra: Any) -> Any:
    return metrics().Span(**span_fields(**extra))


def spans_over(count: int, *, level: str = "E1") -> tuple[Any, ...]:
    """count gold spans, one per document, all of the same level."""
    return tuple(
        span(doc_id=f"d{index}", start=0, end=14, text="Max Mustermann", level=level) for index in range(count)
    )


def rates(shape: list[tuple[int, int]], *, level: str = "E1") -> dict[str, Any]:
    """One rate per document, in the shape (k, n) the hand calculation names."""
    rate = metrics().Rate
    return {f"d{index}": rate(k=k, n=n, level=level, unit="chars", spans=1) for index, (k, n) in enumerate(shape)}


# ---------------------------------------------------------------------------
# The contract: the closed lists are the ones of the first wave
# ---------------------------------------------------------------------------


def test_the_closed_lists_are_the_ones_of_the_corpus_contract() -> None:
    # The stratification of REL-01 only works if the harness and the corpus speak
    # of the same groups: the name origins come from plan 04-04, the document
    # types and languages from the source table of plan 04-05.
    assert load("ci_corpus_names", NAMES).groups() == metrics().ORIGINS
    public = load("ci_corpus_fetch_public", FETCH_PUBLIC)
    assert set(metrics().DOCTYPES) == set(public.DOCTYPES)
    assert set(metrics().LANGUAGES) == set(public.LANGUAGES)
    assert metrics().LEVELS == ("E1", "E2")
    assert metrics().FORMATS == ("pdf_text", "pdf_scan", "docx", "odt")
    assert metrics().TARGETS == ("officials", "traps", "no_gold")
    assert metrics().MIN_SPANS == 30


def test_a_gold_span_names_every_field_of_the_contract_and_refuses_a_wrong_one() -> None:
    assert span().text == "Max Mustermann"  # positive control: the good span builds
    for broken in (
        {"level": "E3"},
        {"fmt": "pdf"},
        {"doctype": "antrag"},
        {"language": "es"},
        {"origin": "german"},
        {"category": ""},
        {"category": "person"},
        {"start": 14, "end": 14},
        {"end": 13},
        {"doc_id": ""},
    ):
        with pytest.raises(ValueError, match="gold span"):
            span(**broken)


# ---------------------------------------------------------------------------
# leak_rate
# ---------------------------------------------------------------------------


def test_leak_rate_counts_the_uncovered_characters_of_the_gold_spans() -> None:
    # "Max Mustermann" is fourteen characters, one of them a space, so thirteen
    # count. Covered are the positions 0, 1, 2 ("Max"), so three of thirteen are
    # covered and ten leak: leak_rate is 10 of 13.
    rate = metrics().leak_rate((span(),), {"d1": {0, 1, 2}}, level="E1", control=passed())
    assert (rate.k, rate.n) == (10, 13)
    assert rate.level == "E1"
    assert math.isclose(rate.value or 0.0, 10 / 13)


def test_leak_rate_counts_no_space_in_either_direction() -> None:
    # The protected space U+00A0 is a space as well: it never counts, not even
    # when it is the only position the redaction covered.
    gold = span(text="Max\u00a0Mustermann")
    rate = metrics().leak_rate((gold,), {"d1": {3}}, level="E1", control=passed())
    assert (rate.k, rate.n) == (13, 13)  # thirteen letters, the covered position is the space
    # Counter control: the same coverage one position further covers a letter.
    assert metrics().leak_rate((gold,), {"d1": {4}}, level="E1", control=passed()).k == 12


def test_leak_rate_over_an_empty_gold_set_is_zero_of_zero_and_divides_nothing() -> None:
    rate = metrics().leak_rate((), {}, level="E1", control=passed())
    assert (rate.k, rate.n) == (0, 0)
    assert rate.value is None  # no percentage out of nothing
    assert rate.state == "zu_wenig"
    assert rate.interval == (0.0, 1.0)


def test_leak_rate_over_a_fully_covered_span_is_zero_but_never_a_certain_zero() -> None:
    rate = metrics().leak_rate((span(),), {"d1": set(range(14))}, level="E1", control=passed())
    assert (rate.k, rate.n) == (0, 13)
    assert rate.value == 0.0
    # T-04-07: zero out of thirteen characters is not "certainly zero".
    assert rate.interval[1] > 0.2


def test_a_rate_over_mixed_levels_is_a_value_error() -> None:
    mixed = (span(doc_id="d1", level="E1"), span(doc_id="d2", level="E2"))
    with pytest.raises(ValueError, match="E2"):
        metrics().leak_rate(mixed, {}, level="E1", control=passed())
    with pytest.raises(ValueError, match="E1"):
        metrics().leak_rate(mixed, {}, level="E2", control=passed())
    # Positive control: one level only, same spans, same coverage, no error.
    same = (span(doc_id="d1", level="E2"), span(doc_id="d2", level="E2"))
    assert metrics().leak_rate(same, {}, level="E2", control=passed()).n == 26


def test_a_rate_only_knows_the_two_levels_of_the_contract() -> None:
    with pytest.raises(ValueError, match="E3"):
        metrics().leak_rate((), {}, level="E3", control=passed())


# ---------------------------------------------------------------------------
# doc_leak_share
# ---------------------------------------------------------------------------


def test_doc_leak_share_counts_documents_not_characters() -> None:
    # Three documents, one gold span each. In d0 and d1 everything is covered, in
    # d2 one single letter is not: one of three documents leaks.
    gold = spans_over(3)
    coverage = {"d0": set(range(14)), "d1": set(range(14)), "d2": set(range(13))}
    share = metrics().doc_leak_share(gold, coverage, level="E1", control=passed())
    assert (share.k, share.n) == (1, 3)
    assert share.unit == "docs"
    # Counter control: cover that last letter too and no document leaks any more.
    coverage["d2"] = set(range(14))
    assert metrics().doc_leak_share(gold, coverage, level="E1", control=passed()).k == 0


def test_doc_leak_share_ignores_an_uncovered_space() -> None:
    # d0 misses only the space of "Max Mustermann", and that is no leak.
    gold = spans_over(1)
    covered = set(range(14)) - {3}
    assert metrics().doc_leak_share(gold, {"d0": covered}, level="E1", control=passed()).k == 0


def test_doc_leak_share_over_an_empty_gold_set_is_zero_of_zero() -> None:
    share = metrics().doc_leak_share((), {}, level="E2", control=passed())
    assert (share.k, share.n) == (0, 0)
    assert share.value is None


# ---------------------------------------------------------------------------
# recall_overlap and recall_exact
# ---------------------------------------------------------------------------


def test_recall_overlap_and_recall_exact_part_ways_when_the_coverage_is_one_character_short() -> None:
    gold = (span(),)
    coverage = {"d1": set(range(13))}  # the final "n" of "Mustermann" is not covered
    assert metrics().recall_overlap(gold, coverage, level="E1", control=passed()).k == 1
    assert metrics().recall_exact(gold, coverage, level="E1", control=passed()).k == 0
    # Positive control for both: the full coverage counts in both readings.
    full = {"d1": set(range(14))}
    assert metrics().recall_overlap(gold, full, level="E1", control=passed()).k == 1
    assert metrics().recall_exact(gold, full, level="E1", control=passed()).k == 1


def test_recall_overlap_needs_one_covered_character_and_no_more() -> None:
    gold = (span(),)
    assert metrics().recall_overlap(gold, {"d1": {13}}, level="E1", control=passed()).k == 1
    # Counter control: no covered character at all, and a covered space is none either.
    assert metrics().recall_overlap(gold, {"d1": set()}, level="E1", control=passed()).k == 0
    assert metrics().recall_overlap(gold, {"d1": {3}}, level="E1", control=passed()).k == 0


def test_recall_exact_ignores_edge_spaces_and_a_closing_dot_but_not_a_hyphen_in_the_middle() -> None:
    # The gold span carries " Müller-Lüdenscheidt." with a leading space and a
    # closing dot: twenty-one characters, the core runs from 1 to 20.
    value = " Müller-Lüdenscheidt."
    assert len(value) == 21
    gold = (span(text=value, end=21),)
    core = set(range(1, 20))
    assert metrics().recall_exact(gold, {"d1": core}, level="E1", control=passed()).k == 1
    # The hyphen sits in the middle, at index 7, and is part of the core.
    assert value[7] == "-"
    assert metrics().recall_exact(gold, {"d1": core - {7}}, level="E1", control=passed()).k == 0
    # Counter control for the edges: the space and the dot may stay uncovered, and
    # a coverage that takes them in as well is exact too.
    assert metrics().recall_exact(gold, {"d1": set(range(21))}, level="E1", control=passed()).k == 1


def test_no_number_of_this_module_exists_without_a_passed_positive_control() -> None:
    gold = (span(),)
    coverage = {"d1": set(range(14))}
    gates = (metrics().recall_overlap, metrics().recall_exact, metrics().leak_rate, metrics().doc_leak_share)
    for function in gates:
        with pytest.raises(ValueError, match="positive control"):
            function(gold, coverage, level="E1", control=FailedControl())
    # Positive control: the same calls with a control that passed give a number.
    assert metrics().leak_rate(gold, coverage, level="E1", control=passed()).k == 0
    assert metrics().recall_overlap(gold, coverage, level="E1", control=passed()).k == 1


def test_the_broken_control_reports_fingerprints_only_and_no_gold_value() -> None:
    gold = (span(),)
    with pytest.raises(ValueError, match="positive control") as caught:
        metrics().recall_exact(gold, {}, level="E1", control=FailedControl())
    assert "Mustermann" not in str(caught.value)
    assert "0123456789abcdef" in str(caught.value)


# ---------------------------------------------------------------------------
# precision
# ---------------------------------------------------------------------------


def test_precision_breaks_the_false_alarms_down_by_target_and_counts_each_one_once() -> None:
    found = metrics().Found
    zone = metrics().Zone
    gold = (span(doc_id="d1"),)
    reported = (
        found(doc_id="d1", start=0, end=14, level="E1"),  # the gold span: a hit
        found(doc_id="d1", start=30, end=43, level="E1"),  # an official in office
        found(doc_id="d1", start=60, end=70, level="E1"),  # a trap of the test set
        found(doc_id="d1", start=90, end=99, level="E1"),  # neither, so no_gold
    )
    zones = (
        zone(doc_id="d1", start=28, end=45, target="officials"),
        zone(doc_id="d1", start=58, end=72, target="traps"),
    )
    result = metrics().precision(reported, gold, zones, level="E1")
    assert (result.tp, result.fp) == (1, 3)
    assert (result.officials, result.traps, result.no_gold) == (1, 1, 1)
    assert result.officials + result.traps + result.no_gold == result.fp
    assert (result.rate.k, result.rate.n) == (1, 4)


def test_a_false_alarm_in_two_zones_at_once_counts_once_and_as_the_first_target() -> None:
    found = metrics().Found
    zone = metrics().Zone
    reported = (found(doc_id="d1", start=10, end=20, level="E1"),)
    zones = (
        zone(doc_id="d1", start=0, end=30, target="traps"),
        zone(doc_id="d1", start=0, end=30, target="officials"),
    )
    result = metrics().precision(reported, (), zones, level="E1")
    assert (result.tp, result.fp) == (0, 1)
    # officials comes before traps in TARGETS, so the overlap counts as officials.
    assert (result.officials, result.traps, result.no_gold) == (1, 0, 0)


def test_precision_counts_a_zone_of_another_document_for_nothing() -> None:
    found = metrics().Found
    zone = metrics().Zone
    reported = (found(doc_id="d1", start=10, end=20, level="E1"),)
    zones = (zone(doc_id="d2", start=0, end=30, target="officials"),)
    result = metrics().precision(reported, (), zones, level="E1")
    assert (result.officials, result.no_gold) == (0, 1)


def test_precision_over_nothing_found_is_zero_of_zero() -> None:
    result = metrics().precision((), (), (), level="E2")
    assert (result.tp, result.fp) == (0, 0)
    assert result.rate.value is None
    assert result.level == "E2"


def test_precision_refuses_a_find_of_another_level_and_a_zone_of_another_target() -> None:
    with pytest.raises(ValueError, match="E2"):
        metrics().precision((metrics().Found(doc_id="d1", start=0, end=1, level="E2"),), (), (), level="E1")
    with pytest.raises(ValueError, match="target"):
        metrics().Zone(doc_id="d1", start=0, end=1, target="no_gold")


# ---------------------------------------------------------------------------
# wilson
# ---------------------------------------------------------------------------


def test_wilson_over_zero_of_a_hundred_has_a_lower_bound_of_zero_and_a_real_upper_bound() -> None:
    low, high = metrics().wilson(0, 100)
    # Counted by hand with z = 1.96: d = 1 + 3.8416/100 = 1.038416,
    # centre = (0 + 3.8416/200)/d = 0.0192080/1.038416 = 0.01849740,
    # half = 1.96 * sqrt(0 + 3.8416/40000)/d = 0.0192080/1.038416 = 0.01849740.
    assert low == 0.0
    assert math.isclose(high, 0.03699481, abs_tol=1e-8)
    # T-04-07: the normal approximation would give (0.0, 0.0) here, and that is the lie.
    assert high > 0.03


def test_wilson_over_nothing_at_all_is_the_whole_range() -> None:
    assert metrics().wilson(0, 0) == (0.0, 1.0)


def test_wilson_over_fifty_of_a_hundred_lies_symmetrically_around_one_half() -> None:
    low, high = metrics().wilson(50, 100)
    # half = 1.96 * sqrt(0.25/100 + 3.8416/40000)/1.038416
    #      = 1.96 * sqrt(0.00259604)/1.038416 = 0.09986449/1.038416 = 0.09617017
    assert math.isclose(low, 0.5 - 0.09617017, abs_tol=1e-8)
    assert math.isclose(high, 0.5 + 0.09617017, abs_tol=1e-8)
    assert math.isclose(low + high, 1.0, abs_tol=1e-12)


def test_wilson_never_leaves_the_unit_range() -> None:
    assert metrics().wilson(0, 1)[0] == 0.0
    assert metrics().wilson(1, 1)[1] == 1.0
    assert metrics().wilson(3, 3)[1] <= 1.0
    for k, n in ((0, 7), (1, 7), (7, 7)):
        low, high = metrics().wilson(k, n)
        assert 0.0 <= low <= high <= 1.0


def test_wilson_refuses_a_count_above_the_sample() -> None:
    with pytest.raises(ValueError, match="between 0 and n"):
        metrics().wilson(2, 1)
    with pytest.raises(ValueError, match="between 0 and n"):
        metrics().wilson(-1, 10)


# ---------------------------------------------------------------------------
# bootstrap_docs
# ---------------------------------------------------------------------------


def test_bootstrap_over_twenty_equal_documents_is_the_pooled_rate_with_no_width() -> None:
    # Twenty documents, each one leak of ten characters: every resample pools to
    # 20/200 = 0.1, whatever it draws. Hand counted, so the interval has width 0.
    interval = metrics().bootstrap_docs(rates([(1, 10)] * 20), level="E1", seed=20261218)
    assert interval.low == interval.high == 0.1
    assert interval.docs == 20


def test_bootstrap_over_twenty_documents_with_one_leak_stays_in_the_hand_counted_frame() -> None:
    # Nineteen clean documents of ten characters and one that leaks all ten:
    # pooled rate 10/200 = 0.05. A resample that draws the leaking document c
    # times pools to 10c/200 = c/20, so every bound is a multiple of 0.05.
    # c is binomial(20, 1/20): P(c = 0) = 0.3585, so the 2.5 percent quantile is
    # 0.0, and P(c <= 3) = 0.9842 while P(c <= 2) = 0.9246, so the 97.5 percent
    # quantile is 3/20 = 0.15.
    interval = metrics().bootstrap_docs(rates([(0, 10)] * 19 + [(10, 10)]), level="E1", seed=20261218)
    assert interval.low == 0.0
    assert 0.10 <= interval.high <= 0.20
    for bound in (interval.low, interval.high):
        assert math.isclose(bound * 20, round(bound * 20), abs_tol=1e-9), bound
    assert interval.low <= 0.05 <= interval.high


def test_bootstrap_with_the_same_seed_gives_the_same_interval_twice() -> None:
    shape = [(0, 10)] * 19 + [(10, 10)]
    first = metrics().bootstrap_docs(rates(shape), level="E1", seed=7)
    second = metrics().bootstrap_docs(rates(shape), level="E1", seed=7)
    assert first == second
    # Counter control: another seed is another draw, and it stays in the frame.
    other = metrics().bootstrap_docs(rates(shape), level="E1", seed=8)
    assert other.low == 0.0
    assert 0.10 <= other.high <= 0.20


def test_bootstrap_over_a_single_document_has_width_zero_and_says_zu_wenig() -> None:
    interval = metrics().bootstrap_docs(rates([(3, 10)]), level="E1", seed=1)
    assert interval.low == interval.high == 0.3
    assert interval.docs == 1
    assert interval.state == "zu_wenig"
    # Counter control: thirty documents carry the number.
    many = metrics().bootstrap_docs(rates([(3, 10)] * 30), level="E1", seed=1)
    assert many.state == "belastbar"


def test_bootstrap_over_no_document_is_the_whole_range_and_says_zu_wenig() -> None:
    interval = metrics().bootstrap_docs({}, level="E1", seed=1)
    assert (interval.low, interval.high) == (0.0, 1.0)
    assert interval.state == "zu_wenig"


def test_bootstrap_refuses_mixed_levels_and_a_level_that_is_not_the_asked_one() -> None:
    with pytest.raises(ValueError, match="E2"):
        metrics().bootstrap_docs(rates([(1, 10)], level="E2"), level="E1", seed=1)
    mixed = {**rates([(1, 10)], level="E1"), "dx": metrics().Rate(k=1, n=10, level="E2", unit="chars", spans=1)}
    with pytest.raises(ValueError, match="E2"):
        metrics().bootstrap_docs(mixed, level="E1", seed=1)


def test_bootstrap_draws_what_it_was_told_to_draw() -> None:
    shape = [(0, 10)] * 19 + [(10, 10)]
    assert metrics().bootstrap_docs(rates(shape), level="E1", seed=3, draws=50).draws == 50
    assert metrics().bootstrap_docs(rates(shape), level="E1", seed=3).draws == metrics().DRAWS
    with pytest.raises(ValueError, match="draws"):
        metrics().bootstrap_docs(rates(shape), level="E1", seed=3, draws=0)


# ---------------------------------------------------------------------------
# The state of a cell
# ---------------------------------------------------------------------------


def test_a_cell_under_thirty_gold_spans_carries_no_percentage_but_the_state_zu_wenig() -> None:
    rate = metrics().Rate
    assert rate(k=1, n=29, level="E1", unit="spans", spans=29).state == "zu_wenig"
    assert rate(k=1, n=30, level="E1", unit="spans", spans=30).state == "belastbar"
    assert rate(k=0, n=0, level="E1", unit="spans", spans=0).state == "zu_wenig"


def test_a_rate_refuses_a_count_above_the_sample_and_an_unknown_unit() -> None:
    rate = metrics().Rate
    with pytest.raises(ValueError, match="between 0 and n"):
        rate(k=2, n=1, level="E1", unit="spans", spans=1)
    with pytest.raises(ValueError, match="unit"):
        rate(k=1, n=2, level="E1", unit="characters", spans=2)
    with pytest.raises(ValueError, match="E3"):
        rate(k=1, n=2, level="E3", unit="spans", spans=2)


def test_every_number_of_this_module_carries_its_level() -> None:
    gold = (span(level="E2"),)
    coverage = {"d1": set(range(14))}
    control = passed()
    numbers = (
        metrics().leak_rate(gold, coverage, level="E2", control=passed()),
        metrics().doc_leak_share(gold, coverage, level="E2", control=passed()),
        metrics().recall_overlap(gold, coverage, level="E2", control=control),
        metrics().recall_exact(gold, coverage, level="E2", control=control),
        metrics().precision((), (), (), level="E2"),
        metrics().bootstrap_docs(rates([(1, 10)], level="E2"), level="E2", seed=1),
    )
    for number in numbers:
        assert number.level == "E2", number
