"""Candidate list XML paragraph -> spans of the preview PDF, only prepared (plan 03-07, DOC-01).

Pure logic: no process start, no network. Only jailed children call this.

This list is material, not a mapping. Which preview span belongs to which
XML paragraph is decided in Phase 7 (ROADMAP research flag, 03-CONTEXT.md
Deferred: the procedure over an after-rendering is only prepared here). Phase 3
shows the list to nobody; it is written into the index as numbers only, so
that a wrong guess can never mark a wrong place (T-03-16). A paragraph found
several times keeps every hit (a header on every page, Pitfall 11), never only
the first.

A paragraph is a stretch of a unit between two line borders of 03-06 (every
paragraph ends in a line border). Its text is compared with the preview stream
through index.normalize (normalize, casefold_view, raw_span), so case, NFKC
forms, soft hyphens and zero width characters do not hide a hit. Whitespace is
collapsed on both sides: a line break in the preview is a wrap, not content.

Quality 1.0: the same normalised text up to whitespace. Quality 0.9: a hit
only in the view where a hyphen before a line break is joined, as LibreOffice
sets it when it hyphenates (removed before a lower case letter, kept before
anything else, so a hard hyphen at a line end matches too). Such a view is a
separate string with its own map; the index itself is never changed (Pattern 2
of 03-RESEARCH.md keeps hard hyphens). A hit of quality 0.9 overlapping a hit
of 1.0 is dropped. No hit: no candidate, the paragraph counts in unmatched
(comments, deleted text and hidden parts are never in the preview). Paragraphs
shorter than MIN_CHARS normalised characters get no candidates (too ambiguous)
and count in too_short; a paragraph with more than MAX_CANDIDATES hits gets
none either and counts in ambiguous, which bounds the list.
"""

import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pii_redaction_backend.index.normalize import Stream, casefold_view, normalize, raw_span

CANDIDATES_FILE: Final = "candidates.json"
MIN_CHARS: Final = 4
# More hits than a header on every page of the largest accepted document, four times over.
MAX_CANDIDATES: Final = 1200
EXACT: Final = 1.0
HYPHENATED: Final = 0.9
PARAGRAPH_BORDER: Final = "\n"
MAX_FILE_BYTES: Final = 64 * 1024 * 1024
_FILE_MODE: Final = 0o600
_WRITE_FLAGS: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)


@dataclass(frozen=True, slots=True)
class Candidate:
    """A preview span: first preview unit and raw start, last preview unit and raw end (exclusive)."""

    preview_first: int
    preview_start: int
    preview_last: int
    preview_end: int
    quality: float


@dataclass(frozen=True, slots=True)
class Paragraph:
    """An XML paragraph: unit number, raw range [start, end) in the unit, its candidates."""

    unit: int
    start: int
    end: int
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True, slots=True)
class CandidateSet:
    """Every paragraph with its 0..n candidates and the counts of the paragraphs without any."""

    paragraphs: list[Paragraph]
    unmatched: int
    too_short: int
    ambiguous: int


def _view(text: str, *, join_hyphens: bool) -> tuple[str, list[int]]:
    """text with whitespace runs as one space (and joined line end hyphens), plus the index in text per char."""
    out: list[str] = []
    where: list[int] = []
    size = len(text)
    i = 0
    while i < size:
        char = text[i]
        if char.isspace():
            j = i
            while j < size and text[j].isspace():
                j += 1
            out.append(" ")
            where.append(i)
            i = j
            continue
        if join_hyphens and char == "-":
            j = i + 1
            while j < size and text[j].isspace() and text[j] != "\n":
                j += 1
            if j < size and text[j] == "\n":
                while j < size and text[j].isspace():
                    j += 1
                if j < size:
                    if not text[j].islower():
                        out.append(char)
                        where.append(i)
                    i = j
                    continue
        out.append(char)
        where.append(i)
        i += 1
    return "".join(out), where


@dataclass(frozen=True, slots=True)
class _Searchable:
    folded: str
    to_stream: list[int]  # folded index -> index in stream.text


def _searchable(stream: Stream, *, join_hyphens: bool) -> _Searchable:
    view, where = _view(stream.text, join_hyphens=join_hyphens)
    folded, fmap = casefold_view(view)
    return _Searchable(folded, [where[index] for index in fmap])


def _needle(raw: str) -> str:
    text, _ = normalize(raw)
    view, _ = _view(text, join_hyphens=False)
    return casefold_view(view.strip())[0]


def _hits(space: _Searchable, needle: str, limit: int) -> list[tuple[int, int]]:
    """(start, end) in stream.text of up to limit non-overlapping hits."""
    found: list[tuple[int, int]] = []
    at = space.folded.find(needle)
    while at >= 0 and len(found) < limit:
        end = at + len(needle)
        found.append((space.to_stream[at], space.to_stream[end - 1] + 1))
        at = space.folded.find(needle, end)
    return found


def _candidate(stream: Stream, span: tuple[int, int], quality: float) -> Candidate:
    raw = raw_span(stream.groups, *span)
    starts = stream.unit_starts
    first = _unit_of(starts, raw.start)
    last = _unit_of(starts, raw.stop - 1)
    return Candidate(first, raw.start - starts[first], last, raw.stop - starts[last], quality)


def _unit_of(starts: list[int], raw_index: int) -> int:
    unit = 0
    low, high = 0, len(starts) - 1
    while low <= high:
        middle = (low + high) // 2
        if starts[middle] <= raw_index:
            unit = middle
            low = middle + 1
        else:
            high = middle - 1
    return unit


def _paragraphs(units: Sequence[str]) -> list[tuple[int, int, int]]:
    """(unit, start, end) of every stretch between line borders that holds more than whitespace."""
    found: list[tuple[int, int, int]] = []
    for number, chars in enumerate(units):
        start = 0
        for end in [*(i for i, c in enumerate(chars) if c == PARAGRAPH_BORDER), len(chars)]:
            if chars[start:end].strip():
                found.append((number, start, end))
            start = end + 1
    return found


def candidates(xml_units: Sequence[str], preview_stream: Stream) -> CandidateSet:
    """Every XML paragraph (unit texts of 03-06) with its 0..n preview candidates; material for Phase 7."""
    exact = _searchable(preview_stream, join_hyphens=False)
    joined = _searchable(preview_stream, join_hyphens=True)
    paragraphs: list[Paragraph] = []
    unmatched = too_short = ambiguous = 0
    for unit, start, end in _paragraphs(xml_units):
        needle = _needle(xml_units[unit][start:end])
        if len(needle) < MIN_CHARS:
            too_short += 1
            paragraphs.append(Paragraph(unit, start, end, ()))
            continue
        spans = [(span, EXACT) for span in _hits(exact, needle, MAX_CANDIDATES + 1)]
        taken = [span for span, _ in spans]
        for span in _hits(joined, needle, MAX_CANDIDATES + 1):
            if not any(span[0] < other[1] and other[0] < span[1] for other in taken):
                spans.append((span, HYPHENATED))
        if len(spans) > MAX_CANDIDATES:
            ambiguous += 1
            spans = []
        elif not spans:
            unmatched += 1
        spans.sort()
        found = tuple(_candidate(preview_stream, span, quality) for span, quality in spans)
        paragraphs.append(Paragraph(unit, start, end, found))
    return CandidateSet(paragraphs, unmatched, too_short, ambiguous)


def write_candidates(directory: Path, cs: CandidateSet) -> None:
    """index/candidates.json with numbers only; the file is new (O_EXCL, 0600), never overwritten."""
    data = {
        "paragraphs": [
            [
                p.unit,
                p.start,
                p.end,
                [[c.preview_first, c.preview_start, c.preview_last, c.preview_end, c.quality] for c in p.candidates],
            ]
            for p in cs.paragraphs
        ],
        "unmatched": cs.unmatched,
        "too_short": cs.too_short,
        "ambiguous": cs.ambiguous,
    }
    encoded = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")
    if len(encoded) > MAX_FILE_BYTES:
        msg = "candidates over the size cap"
        raise ValueError(msg)
    fd = os.open(directory / CANDIDATES_FILE, _WRITE_FLAGS, _FILE_MODE)
    with os.fdopen(fd, "wb") as handle:
        handle.write(encoded)
