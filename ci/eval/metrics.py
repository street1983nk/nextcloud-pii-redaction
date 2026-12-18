"""The numbers of the eval harness: leak rate, document share, recall, precision (plan 04-03).

REL-01 names two main numbers for the test set, and both are taken word for word
from the spike (section 1.4), so that the 1.1 percent of the v1 stack stays
comparable:

* **leak rate in characters** is the share of the non space characters inside
  gold spans that no coverage touches,
* **share of documents with a leak** is the share of documents with at least one
  uncovered non space character. For a user this is the honest one: a leak rate
  of one percent can mean that every second document still carries a rest.

Next to them stand **recall overlap** (at least one character of the gold span
covered), **recall exact** (the bounds meet after the edge spaces and the edge
punctuation of the gold span are cut off, so a hyphen in the middle of a name
still has to be covered) and **precision** with the false alarms broken down by
target: officials, traps, no_gold.

Two measuring levels are carried with every number and never mixed (pattern 5,
pitfall 8): E1 is the span list of the detector against the gold standard, E2 is
the finished file against the gold values and the canaries. A calculation over
mixed levels is a ValueError, because comparing 1.1 percent out of E1 with 0
percent out of E2 is the wrong conclusion waiting to happen.

Statistics, so that a small cell is not louder than it may be (T-04-07): every
rate carries a Wilson interval of 95 percent instead of the normal
approximation, which would sell a leak rate of 0 out of a hundred characters as
"certainly zero"; every number over documents carries a bootstrap over documents
with a fixed seed, because characters inside one document are not independent;
and a cell under thirty gold spans carries the state "zu_wenig" instead of a
percentage. Plan 04-08 does the presentation, this module only the arithmetic.

Pure arithmetic: standard library only, no file, no process, no network, no
import of the product, no PDF library and no numpy.
"""

import math
import random
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Protocol

#: E1 detection (span list against gold), E2 output (finished file against gold and canaries).
LEVELS: Final = ("E1", "E2")
#: The formats of the stratification (pattern 5); pdf_text and pdf_scan are counted apart.
FORMATS: Final = ("pdf_text", "pdf_scan", "docx", "odt")
#: The document types of the source table of plan 04-05.
DOCTYPES: Final = ("bescheid", "ifg_antwort", "urteil", "ratsvorlage", "protokoll", "vermerk", "buergerbrief")
LANGUAGES: Final = ("de", "en", "fr")
#: The eight language areas of the name table of plan 04-04, in the order it reports them.
ORIGINS: Final = ("de", "tr", "ar_latin", "pl", "ru_latin", "vi", "it", "fr")
#: Where a false alarm sits, in the order it is attributed; no_gold is the rest.
TARGETS: Final = ("officials", "traps", "no_gold")
#: What the sample size of a rate counts.
UNITS: Final = ("chars", "spans", "docs", "finds")
#: Under this many gold spans a cell carries no percentage.
MIN_SPANS: Final = 30
#: Under this many documents a bootstrap over documents carries no percentage either.
MIN_DOCS: Final = 30
TOO_FEW: Final = "zu_wenig"
ENOUGH: Final = "belastbar"
#: Draws of the bootstrap over documents, and the 95 percent of the Wilson interval.
DRAWS: Final = 2000
Z95: Final = 1.96
CONFIDENCE: Final = 0.95
CATEGORY_SIGNS: Final = "_0123456789"


def _check_level(level: str) -> None:
    if level not in LEVELS:
        raise ValueError(f"a measurement knows the levels {LEVELS}, never {level!r}")


def _check_count(k: int, n: int) -> None:
    if n < 0 or not 0 <= k <= n:
        raise ValueError(f"k has to lie between 0 and n, {k} of {n} does not")


@dataclass(frozen=True, slots=True)
class Span:
    """One gold span of the test set, with every field the stratification of REL-01 needs."""

    doc_id: str
    start: int
    end: int
    text: str
    category: str
    origin: str
    doctype: str
    fmt: str
    language: str
    level: str

    def __post_init__(self) -> None:
        if not self.doc_id:
            raise ValueError("a gold span names the document it stands in")
        if not 0 <= self.start < self.end:
            raise ValueError(f"a gold span runs forward, {self.start}:{self.end} does not")
        if len(self.text) != self.end - self.start:
            raise ValueError(f"a gold span of {self.end - self.start} characters carries {len(self.text)}")
        if not self.category or self.category != self.category.upper() or not _is_category(self.category):
            raise ValueError(f"a gold span names a category in capitals, {self.category!r} is none")
        if self.origin not in ORIGINS:
            raise ValueError(f"a gold span names a name origin of {ORIGINS}, never {self.origin!r}")
        if self.doctype not in DOCTYPES:
            raise ValueError(f"a gold span names a document type of {DOCTYPES}, never {self.doctype!r}")
        if self.fmt not in FORMATS:
            raise ValueError(f"a gold span names a format of {FORMATS}, never {self.fmt!r}")
        if self.language not in LANGUAGES:
            raise ValueError(f"a gold span names a language of {LANGUAGES}, never {self.language!r}")
        if self.level not in LEVELS:
            raise ValueError(f"a gold span names a level of {LEVELS}, never {self.level!r}")
        if not any(not _is_edge(char) for char in self.text):
            raise ValueError("a gold span carries a value, not only spaces and punctuation")

    @property
    def core(self) -> range:
        """The span without its edge spaces and edge punctuation: what recall exact measures."""
        start, end = self.start, self.end
        while _is_edge(self.text[start - self.start]):
            start += 1
        while _is_edge(self.text[end - 1 - self.start]):
            end -= 1
        return range(start, end)

    @property
    def places(self) -> tuple[int, ...]:
        """Every position of the span that is no space: only these ever count."""
        return tuple(self.start + offset for offset, char in enumerate(self.text) if not char.isspace())


@dataclass(frozen=True, slots=True)
class Found:
    """One span a detector or a redaction reported, on one measuring level."""

    doc_id: str
    start: int
    end: int
    level: str

    def __post_init__(self) -> None:
        if not self.doc_id:
            raise ValueError("a find names the document it stands in")
        if not 0 <= self.start < self.end:
            raise ValueError(f"a find runs forward, {self.start}:{self.end} does not")
        if self.level not in LEVELS:
            raise ValueError(f"a find names a level of {LEVELS}, never {self.level!r}")


@dataclass(frozen=True, slots=True)
class Zone:
    """A region of a document that a false alarm is attributed to: officials or traps."""

    doc_id: str
    start: int
    end: int
    target: str

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.end:
            raise ValueError(f"a zone runs forward, {self.start}:{self.end} does not")
        if self.target not in TARGETS[:-1]:
            raise ValueError(f"a zone names a target of {TARGETS[:-1]}, never {self.target!r}")


@dataclass(frozen=True, slots=True)
class Rate:
    """k of n on one measuring level, with the occupancy of its cell and its interval."""

    k: int
    n: int
    level: str
    unit: str
    #: How many gold spans stand behind this number; it alone decides over the state.
    spans: int = 0

    def __post_init__(self) -> None:
        _check_count(self.k, self.n)
        if self.unit not in UNITS:
            raise ValueError(f"a rate names a unit of {UNITS}, never {self.unit!r}")
        if self.level not in LEVELS:
            raise ValueError(f"a rate names a level of {LEVELS}, never {self.level!r}")
        if self.spans < 0:
            raise ValueError("a cell holds no negative number of gold spans")

    @property
    def value(self) -> float | None:
        """The rate itself, and None where there is nothing to divide."""
        return None if self.n == 0 else self.k / self.n

    @property
    def state(self) -> str:
        """A cell under MIN_SPANS gold spans carries no percentage (pattern 5)."""
        return TOO_FEW if self.spans < MIN_SPANS else ENOUGH

    @property
    def interval(self) -> tuple[float, float]:
        """The Wilson interval of 95 percent, never the normal approximation."""
        return wilson(self.k, self.n)


@dataclass(frozen=True, slots=True)
class Precision:
    """Precision with the false alarms broken down by target; each one counted once."""

    tp: int
    fp: int
    level: str
    officials: int
    traps: int
    no_gold: int
    gold: int

    def __post_init__(self) -> None:
        if self.officials + self.traps + self.no_gold != self.fp:
            raise ValueError("every false alarm is counted once and in exactly one target")

    @property
    def rate(self) -> Rate:
        return Rate(k=self.tp, n=self.tp + self.fp, level=self.level, unit="finds", spans=self.gold)


@dataclass(frozen=True, slots=True)
class Interval:
    """A bootstrap interval over documents, with the number of documents it rests on."""

    low: float
    high: float
    docs: int
    draws: int
    state: str
    level: str


class PositiveControl(Protocol):
    """What a recall needs of the positive control of ci/eval/match.py."""

    @property
    def ok(self) -> bool: ...

    @property
    def found(self) -> int: ...

    @property
    def wanted(self) -> int: ...

    @property
    def missing(self) -> tuple[str, ...]: ...


def _is_category(category: str) -> bool:
    return all(char.isalpha() or char in CATEGORY_SIGNS for char in category) and category[0].isalpha()


def _is_edge(char: str) -> bool:
    """A space or a punctuation character: what recall exact cuts off at the edges."""
    return char.isspace() or unicodedata.category(char).startswith("P")


def _one_level(spans: Sequence[Span], level: str) -> None:
    """A calculation over mixed levels never happens (pattern 5, pitfall 8)."""
    _check_level(level)
    other = sorted({span.level for span in spans} - {level})
    if other:
        raise ValueError(f"the measurement runs on level {level!r}, these gold spans carry {other}")


def _require_control(control: PositiveControl) -> None:
    """No recall number without a positive control that passed (T-04-06)."""
    if not control.ok:
        raise ValueError(
            "the positive control did not pass, so every recall on this text is void: "
            f"{control.found} of {control.wanted} gold spans found, missing {list(control.missing)}"
        )


def _covered(coverage: Mapping[str, frozenset[int] | set[int]], doc_id: str) -> frozenset[int] | set[int]:
    return coverage.get(doc_id, frozenset())


def leak_rate(
    spans: Sequence[Span],
    coverage: Mapping[str, frozenset[int] | set[int]],
    *,
    level: str,
    control: PositiveControl,
) -> Rate:
    """The main number of REL-01: uncovered non space characters of all gold spans.

    The positive control is a duty here as well, not only for the recall: on
    level E2 a coverage says "the value is gone out of the file", and a broken
    extraction finds nothing, so every value would count as gone and the leak
    rate would read 0 where nothing was redacted at all (T-04-06).
    """
    _one_level(spans, level)
    _require_control(control)
    leaked = 0
    total = 0
    for span in spans:
        covered = _covered(coverage, span.doc_id)
        for place in span.places:
            total += 1
            if place not in covered:
                leaked += 1
    return Rate(k=leaked, n=total, level=level, unit="chars", spans=len(spans))


def doc_leak_share(
    spans: Sequence[Span],
    coverage: Mapping[str, frozenset[int] | set[int]],
    *,
    level: str,
    control: PositiveControl,
) -> Rate:
    """The second main number: documents with at least one uncovered non space character."""
    _one_level(spans, level)
    _require_control(control)
    leaking: set[str] = set()
    for span in spans:
        covered = _covered(coverage, span.doc_id)
        if any(place not in covered for place in span.places):
            leaking.add(span.doc_id)
    return Rate(
        k=len(leaking),
        n=len({span.doc_id for span in spans}),
        level=level,
        unit="docs",
        spans=len(spans),
    )


def recall_overlap(
    spans: Sequence[Span],
    coverage: Mapping[str, frozenset[int] | set[int]],
    *,
    level: str,
    control: PositiveControl,
) -> Rate:
    """Gold spans with at least one covered non space character."""
    _one_level(spans, level)
    _require_control(control)
    hits = sum(1 for span in spans if any(place in _covered(coverage, span.doc_id) for place in span.places))
    return Rate(k=hits, n=len(spans), level=level, unit="spans", spans=len(spans))


def recall_exact(
    spans: Sequence[Span],
    coverage: Mapping[str, frozenset[int] | set[int]],
    *,
    level: str,
    control: PositiveControl,
) -> Rate:
    """Gold spans whose core is covered completely: edge spaces and edge punctuation cut off."""
    _one_level(spans, level)
    _require_control(control)
    hits = sum(1 for span in spans if set(span.core) <= set(_covered(coverage, span.doc_id)))
    return Rate(k=hits, n=len(spans), level=level, unit="spans", spans=len(spans))


def precision(found: Sequence[Found], gold: Sequence[Span], zones: Sequence[Zone], *, level: str) -> Precision:
    """Precision with the false alarms broken down by officials, traps and no_gold."""
    _one_level(gold, level)
    other = sorted({find.level for find in found} - {level})
    if other:
        raise ValueError(f"the measurement runs on level {level!r}, these finds carry {other}")
    counted: dict[str, int] = dict.fromkeys(TARGETS, 0)
    hits = 0
    for find in found:
        if any(_overlap(find, span.start, span.end) for span in gold if span.doc_id == find.doc_id):
            hits += 1
            continue
        counted[_target_of(find, zones)] += 1
    return Precision(
        tp=hits,
        fp=sum(counted.values()),
        level=level,
        officials=counted["officials"],
        traps=counted["traps"],
        no_gold=counted["no_gold"],
        gold=len(gold),
    )


def _overlap(find: Found, start: int, end: int) -> bool:
    return find.start < end and start < find.end


def _target_of(find: Found, zones: Sequence[Zone]) -> str:
    """Where a false alarm sits; the first target of TARGETS wins, so it counts once."""
    for target in TARGETS[:-1]:
        for zone in zones:
            if zone.doc_id == find.doc_id and zone.target == target and _overlap(find, zone.start, zone.end):
                return target
    return "no_gold"


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """The Wilson interval, usable at k = 0 as well, where the normal approximation is not."""
    _check_count(k, n)
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    divisor = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / divisor
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / divisor
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_docs(
    per_doc: Mapping[str, Rate], *, level: str, seed: int, draws: int = DRAWS, confidence: float = CONFIDENCE
) -> Interval:
    """A bootstrap over documents: resample the documents, pool k and n, take the quantiles.

    Over documents, not over characters, because characters inside one document
    are not independent (pattern 5). The draw depends on the seed alone, so the
    same cell gives the same interval on every machine.
    """
    _check_level(level)
    if draws < 1:
        raise ValueError("a bootstrap with less than one draw is no bootstrap, draws has to be at least 1")
    if not 0 < confidence < 1:
        raise ValueError("a confidence lies between 0 and 1")
    other = sorted({rate.level for rate in per_doc.values()} - {level})
    if other:
        raise ValueError(f"the measurement runs on level {level!r}, these documents carry {other}")
    shape = [(per_doc[doc_id].k, per_doc[doc_id].n) for doc_id in sorted(per_doc)]
    state = TOO_FEW if len(shape) < MIN_DOCS else ENOUGH
    if not shape:
        return Interval(low=0.0, high=1.0, docs=0, draws=draws, state=TOO_FEW, level=level)
    rng = random.Random(seed)  # noqa: S311 - a measurement, never a secret
    samples = sorted(_pooled(rng.choices(shape, k=len(shape))) for _ in range(draws))
    rest = 1 - confidence
    low = samples[math.floor(rest / 2 * draws)]
    high = samples[math.ceil((1 - rest / 2) * draws) - 1]
    return Interval(low=low, high=high, docs=len(shape), draws=draws, state=state, level=level)


def _pooled(drawn: Sequence[tuple[int, int]]) -> float:
    total = sum(n for _, n in drawn)
    return 0.0 if total == 0 else sum(k for k, _ in drawn) / total
