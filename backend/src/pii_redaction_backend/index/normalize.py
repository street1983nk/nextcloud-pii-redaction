"""Normalisation of index text with a map back to the raw characters (DOC-02).

Pure logic: no process start, no network. Only jailed children read document
text; the server imports nothing from this package except model.

The raw text is cut into groups, a base character plus the combining characters
that follow it. Each group is normalised on its own (NFKC), and every output
character points to its raw group [start, end). Soft hyphen and the zero width
characters drop out of the stream but stay raw characters with their own box;
the no-break spaces become U+0020. A hard hyphen at a line end stays
(03-RESEARCH.md Pattern 2: "Müller-Lüdenscheidt" must not be joined).

Upper and lower case are compared through casefold_view, which carries its own
map because a casefold can change the length (sharp s becomes ss). There is one
way to search: search() over the normalised stream. The text search and word
lists of the PDF engine are not used anywhere (03-RESEARCH.md, measured: they
miss names with zero width characters).

raw_span covers everything from the first to the last raw index of a span,
dropped characters in between included; otherwise a soft hyphen in the middle
of a name would stay after the redaction (T-03-03).
"""

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

DROP: Final = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")
SPACE: Final = frozenset("\u00a0\u202f\u2007")
UNIT_SEPARATOR: Final = "\n"

type Groups = list[tuple[int, int]]


@dataclass(frozen=True, slots=True)
class Stream:
    """Normalised text of several units.

    groups holds one raw group per character of text; raw indices run through
    all units. Every separator has the empty group (k, k) at the border.
    unit_starts holds the raw start index of each unit.
    """

    text: str
    groups: Groups
    unit_starts: list[int]


def _group_text(group: str) -> str:
    if group[0] in SPACE:
        group = " " + group[1:]
    text = unicodedata.normalize("NFKC", group)
    return "".join(ch for ch in text if ch not in DROP)


def normalize(raw: str) -> tuple[str, Groups]:
    """Normalised text plus the raw group [start, end) of every output character."""
    out: list[str] = []
    groups: Groups = []
    i = 0
    size = len(raw)
    while i < size:
        j = i + 1
        if raw[i] not in DROP:
            while j < size and unicodedata.combining(raw[j]):
                j += 1
            for ch in _group_text(raw[i:j]):
                out.append(ch)
                groups.append((i, j))
        i = j
    return "".join(out), groups


def join_units(units: Sequence[str]) -> Stream:
    """One stream of all units, a line break between two units."""
    parts: list[str] = []
    groups: Groups = []
    starts: list[int] = []
    offset = 0
    for number, unit in enumerate(units):
        if number:
            parts.append(UNIT_SEPARATOR)
            groups.append((offset, offset))
        starts.append(offset)
        text, unit_groups = normalize(unit)
        parts.append(text)
        groups.extend((start + offset, end + offset) for start, end in unit_groups)
        offset += len(unit)
    return Stream(text="".join(parts), groups=groups, unit_starts=starts)


def raw_span(groups: Groups, start: int, end: int) -> range:
    """Raw indices of the normalised span [start, end), dropped characters in between included."""
    if not 0 <= start < end <= len(groups):
        msg = "span out of range"
        raise ValueError(msg)
    picked = groups[start:end]
    return range(min(s for s, _ in picked), max(e for _, e in picked))


def casefold_view(text: str) -> tuple[str, list[int]]:
    """Casefolded text plus the index in text of every casefolded character."""
    out: list[str] = []
    fmap: list[int] = []
    for index, ch in enumerate(text):
        folded = ch.casefold()
        out.append(folded)
        fmap.extend([index] * len(folded))
    return "".join(out), fmap


def search(stream: Stream, query: str) -> list[range]:
    """Raw ranges of all non-overlapping hits of query, compared normalised and casefolded."""
    needle, _ = casefold_view(normalize(query)[0])
    if not needle:
        return []
    folded, fmap = casefold_view(stream.text)
    hits: list[range] = []
    at = folded.find(needle)
    while at >= 0:
        end = at + len(needle)
        hits.append(raw_span(stream.groups, fmap[at], fmap[end - 1] + 1))
        at = folded.find(needle, end)
    return hits
