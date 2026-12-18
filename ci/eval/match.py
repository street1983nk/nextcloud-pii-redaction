"""Normalisation, fuzzy match and positive control of the eval harness (plan 04-03).

Every recall and every leak rate of this project answers one question: does a
value of the gold standard stand in a text or not. The spike answered it with an
exact comparison and was wrong on the *unredacted* original. pypdf and pdfminer
read single glyphs of a LibreOffice PDF wrong, so the exact comparison found 81
of 88 secrets and called the other seven clean (spike 5.2, pitfall 9). A harness
built on that comparison reports recall 100 percent and means nothing.

The answer of this module has three parts.

**normalise** takes everything out of the way that is invisible on paper and
never a letter: NFKD, combining marks dropped, soft hyphen and the zero width
characters dropped, every space (protected, narrow, line break, tabulator) made
a plain space. It keeps the position of every remaining character, so a match
is reported in the coordinates of the original text, not of the normalised one.
Case stays as it is, and the sharp s stays a sharp s: neither is a glyph error.

**find_spans** compares with rapidfuzz: Levenshtein distance up to one deviation
for values up to twelve characters and up to two above. Characters that are no
letter, no digit, no punctuation and no space are jokers, the unreadable glyph
of the spike: a joker matches any character and costs no deviation. That is the
one place where the joker earns its keep, because two garbled glyphs in a short
value are two deviations and would fall out of the tolerance otherwise.

**positive_control** is the duty before any measurement: every gold span has to
be findable in the unredacted original. If it is not, the extraction is broken
and every recall measured on it is void, so the caller stops (T-04-06). The
report names the missing spans as fingerprints, never in the clear (T-04-08).

Pure arithmetic: standard library plus rapidfuzz, no file, no process, no
network, no import of the product and no PDF library. The proof over a real
file is built in plan 04-07.
"""

import functools
import hashlib
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from rapidfuzz.distance import Levenshtein

#: sha256, the first sixteen hex characters: the one spelling of a finding in this project.
FINGERPRINT_CHARS: Final = 16
#: Up to this length one deviation is allowed, above it two (plan 04-03).
SHORT_VALUE: Final = 12
DEVIATIONS_SHORT: Final = 1
DEVIATIONS_LONG: Final = 2
#: Invisible on paper, gone before any comparison: soft hyphen, zero width, byte order mark.
DROPPED: Final = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")
#: A character of one of these Unicode categories is content, never a joker.
KEPT_CATEGORIES: Final = ("L", "N", "P")
#: How many normalised texts are kept; a measurement asks one document for every value of it.
CACHED_TEXTS: Final = 8


@dataclass(frozen=True, slots=True)
class Normal:
    """A normalised text that still knows where each of its characters came from."""

    text: str
    #: For every character of text the index of the character of the original it came from.
    offsets: tuple[int, ...]
    source_length: int

    def origin(self, start: int, end: int) -> tuple[int, int]:
        """The half open range of the original text behind the normalised range."""
        if not 0 <= start < end <= len(self.text):
            raise ValueError(f"the range {start}:{end} is no range of this normalised text")
        return self.offsets[start], self.offsets[end - 1] + 1


@dataclass(frozen=True, slots=True)
class Match:
    """One found occurrence, in the coordinates of the original text."""

    start: int
    end: int
    #: Levenshtein distance of the match; a joker costs nothing.
    deviations: int
    #: How many unreadable glyphs the match had to read over.
    jokers: int

    @property
    def exact(self) -> bool:
        """True only for a match that needed neither a deviation nor a joker."""
        return self.deviations == 0 and self.jokers == 0


@dataclass(frozen=True, slots=True)
class Control:
    """The result of the positive control: never a value, only counts and fingerprints."""

    ok: bool
    found: int
    wanted: int
    missing: tuple[str, ...]


class HasText(Protocol):
    """What the positive control needs of a gold span: its literal value."""

    @property
    def text(self) -> str: ...


def fingerprint(value: str) -> str:
    """The name of a gold value in a report: sha256, its first sixteen hex characters."""
    return hashlib.sha256(value.encode()).hexdigest()[:FINGERPRINT_CHARS]


def is_joker(char: str) -> bool:
    """True for an unreadable glyph: no letter, no digit, no punctuation and no space."""
    if len(char) != 1:
        raise ValueError("a joker is asked of one character, never of a string")
    return _is_joker(char)


@functools.cache
def _is_joker(char: str) -> bool:
    """The same decision for the hot loops, kept per character.

    The alphabet of a document is a few hundred characters, and the loops below
    ask every one of them many times over; the cache keeps the Unicode lookup
    out of the inner loop. Measured on its own it was not the hot spot, the
    normalisation below was, so this is tidiness, not the speed.
    """
    return not char.isspace() and unicodedata.category(char)[0] not in KEPT_CATEGORIES


@functools.lru_cache(maxsize=CACHED_TEXTS)
def normalise(text: str) -> Normal:
    """NFKD, diacritics and invisible characters out, every space a plain space.

    Kept for the last CACHED_TEXTS texts, because a measurement asks the same
    document for every gold value of that document: measured on a text of 37728
    characters and 62 values, the search went from 1.38 to 0.27 seconds, and the
    cache stays small enough that one document at a time is no memory question.
    The result is frozen, so handing out the same one twice is safe.
    """
    if text.isascii():
        plain = "".join(" " if char.isspace() else char for char in text)
        return Normal(plain, tuple(range(len(text))), len(text))
    pieces: list[str] = []
    offsets: list[int] = []
    for index, char in enumerate(text):
        for piece in unicodedata.normalize("NFKD", char):
            if piece in DROPPED or unicodedata.category(piece) == "Mn":
                continue
            pieces.append(" " if piece.isspace() else piece)
            offsets.append(index)
    return Normal("".join(pieces), tuple(offsets), len(text))


def allowed_deviations(value: str) -> int:
    """One deviation up to twelve normalised characters, two above (plan 04-03)."""
    return DEVIATIONS_SHORT if len(normalise(value).text) <= SHORT_VALUE else DEVIATIONS_LONG


def find_spans(haystack: str, value: str, *, max_deviations: int | None = None) -> tuple[Match, ...]:
    """Every occurrence of value in haystack, in the coordinates of haystack.

    Overlapping candidates are resolved in favour of the smaller deviation, so
    one occurrence is never reported twice.
    """
    budget = allowed_deviations(value) if max_deviations is None else max_deviations
    if budget < 0:
        raise ValueError("a negative number of deviations is no tolerance")
    needle = normalise(value)
    hay = normalise(haystack)
    if not needle.text or not hay.text:
        return ()
    found: list[Match] = []
    for start in _candidate_starts(hay.text, needle.text, budget):
        window = _best_window(hay.text, needle.text, start, budget)
        if window is None:
            continue
        end, deviations, jokers = window
        origin_start, origin_end = hay.origin(start, end)
        found.append(Match(start=origin_start, end=origin_end, deviations=deviations, jokers=jokers))
    return _without_overlap(found)


def positive_control(original_text: str, gold_spans: Sequence[HasText]) -> Control:
    """Every gold span has to stand in the unredacted original; a miss voids the measurement."""
    missing = tuple(fingerprint(span.text) for span in gold_spans if not find_spans(original_text, span.text))
    return Control(ok=not missing, found=len(gold_spans) - len(missing), wanted=len(gold_spans), missing=missing)


def _candidate_starts(hay: str, needle: str, budget: int) -> tuple[int, ...]:
    """Where a match can begin at all.

    Pigeonhole: a match with at most budget deviations leaves at least one of
    budget + 1 blocks of the needle untouched, so a window that holds no block
    and no joker can never match. A joker is free, so it breaks the argument
    locally: every window around a joker stays a candidate.
    """
    starts: set[int] = set()
    blocks = _blocks(needle, budget + 1)
    if blocks is None:
        starts.update(range(len(hay)))
    else:
        for offset, block in blocks:
            position = hay.find(block)
            while position != -1:
                for shift in range(-budget, budget + 1):
                    start = position - offset + shift
                    if 0 <= start < len(hay):
                        starts.add(start)
                position = hay.find(block, position + 1)
    for index, char in enumerate(hay):
        if _is_joker(char):
            starts.update(range(max(0, index - len(needle) - budget), min(index + 1, len(hay))))
    return tuple(sorted(starts))


def _blocks(needle: str, count: int) -> tuple[tuple[int, str], ...] | None:
    """count blocks of the needle with their offsets, or None when the argument does not hold."""
    if count > len(needle):
        return None
    cuts = [len(needle) * part // count for part in range(count + 1)]
    blocks = tuple((cuts[part], needle[cuts[part] : cuts[part + 1]]) for part in range(count))
    if any(_is_joker(char) for _, block in blocks for char in block):
        return None
    return blocks


def _best_window(hay: str, needle: str, start: int, budget: int) -> tuple[int, int, int] | None:
    """The end, the deviations and the jokers of the best match that begins at start."""
    best: tuple[int, int, int] | None = None
    joker_in_needle = any(_is_joker(char) for char in needle)
    for length in range(max(1, len(needle) - budget), len(needle) + budget + 1):
        end = start + length
        if end > len(hay):
            break
        window = hay[start:end]
        jokers = sum(1 for char in window if _is_joker(char))
        if jokers or joker_in_needle:
            deviations = _joker_distance(needle, window, budget)
        else:
            deviations = int(Levenshtein.distance(needle, window, score_cutoff=budget))
        if deviations <= budget and (best is None or deviations < best[1]):
            best = (end, deviations, jokers)
    return best


def _joker_distance(needle: str, window: str, budget: int) -> int:
    """Levenshtein distance where a joker on either side matches any character.

    rapidfuzz knows no wildcard, so this one case is counted here; everything
    without a joker goes through rapidfuzz, which is the far more frequent way.
    """
    previous = list(range(len(window) + 1))
    for row, left in enumerate(needle, start=1):
        current = [row]
        for column, right in enumerate(window, start=1):
            same = left == right or _is_joker(left) or _is_joker(right)
            current.append(
                min(previous[column] + 1, current[column - 1] + 1, previous[column - 1] + (0 if same else 1))
            )
        if min(current) > budget:
            return budget + 1
        previous = current
    return previous[-1]


def _without_overlap(found: Iterable[Match]) -> tuple[Match, ...]:
    """The best match of every place: fewest deviations first, then fewest jokers, then leftmost."""
    kept: list[Match] = []
    for candidate in sorted(found, key=lambda span: (span.deviations, span.jokers, span.start, -span.end)):
        if all(candidate.start >= taken.end or candidate.end <= taken.start for taken in kept):
            kept.append(candidate)
    return tuple(sorted(kept, key=lambda span: span.start))
