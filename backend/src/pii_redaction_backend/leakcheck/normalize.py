"""The checker's own normalisation, with a map back to the raw characters.

This is ON PURPOSE a second implementation beside index/normalize.py
(05-RESEARCH.md, pattern 2). Importing or copying that one would break LEAK-01
and carry on exactly the mistake the checker is there to find: a slip in the
normalisation of the index is one reason why a redaction misses a place. The two
may differ, the zoo decides which one is right, and the difference belongs into
the zoo report (plan 05-18).

What happens to the text, in one pass:
- NFKC per group, a character plus the combining marks behind it. A ligature
  becomes several characters that all point to the one raw index.
- Characters nobody sees drop out: soft hyphen, zero width, direction marks,
  variation selectors, control characters. They drop before the grouping, so a
  zero width character between u and its two dots does not hide the umlaut.
- Every run of white space, line breaks included, becomes one U+0020 that points
  to the first character of the run.
- A hyphen at a line end goes together with the break, and the word is whole
  again. The price: a real hyphen that happens to stand at a line end goes too
  ("Kai-" / "Uwe" reads as "KaiUwe"). Whoever searches a value with a hyphen has
  to search it without the hyphen as well (plan 05-11).

Upper and lower case stay as they are; comparing them is the matcher's job.
"""

import unicodedata
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Final

LINE_BREAKS: Final = frozenset("\n\r\x0b\x0c\x85\u2028\u2029")
# What ends a line inside a word: hyphen minus, hyphen, non-breaking hyphen, soft hyphen.
LINE_HYPHENS: Final = frozenset("-\u2010\u2011\u00ad")
# Invisible without being a format character (category Cf): the grapheme joiner and the
# two noncharacters. PDFium 159.0.8149.0 puts U+FFFE where a line ended in a hyphen, and
# no break behind it (measured 2026-12-30), so dropping it joins the word.
_UNSEEN: Final = frozenset("\u034f\ufffe\uffff")
_VARIATION_SELECTORS: Final = range(0xFE00, 0xFE10)
# At most this many marks belong to one character (Unicode UAX 15, stream-safe text). NFKC
# sorts the marks of a group, and an endless pile of them would cost quadratic time.
MAX_MARKS: Final = 30


@dataclass(frozen=True, slots=True)
class NormalizedText:
    """Normalised text and, for each of its characters, the raw index it came from."""

    # Document text: out of every repr, so that no log line and no assert text shows it.
    text: str = field(repr=False)
    offsets: tuple[int, ...] = field(repr=False)

    def __post_init__(self) -> None:
        if len(self.text) != len(self.offsets):
            msg = "offset map has another length than its text"
            raise ValueError(msg)
        if self.offsets and (self.offsets[0] < 0 or any(a > b for a, b in pairwise(self.offsets))):
            msg = "offset map is not rising from 0"
            raise ValueError(msg)


def _is_unseen(ch: str) -> bool:
    if ch.isspace():
        return False
    return unicodedata.category(ch) in ("Cf", "Cc") or ch in _UNSEEN or ord(ch) in _VARIATION_SELECTORS


def _run_end(raw: str, start: int) -> tuple[int, bool]:
    """End of the run of space and unseen characters from start, and whether it breaks the line."""
    at = start
    broken = False
    while at < len(raw) and (raw[at].isspace() or _is_unseen(raw[at])):
        broken = broken or raw[at] in LINE_BREAKS
        at += 1
    return at, broken


def _group_end(raw: str, start: int) -> tuple[int, str]:
    """End of the character at start with its marks, and the group without unseen characters."""
    group = raw[start]
    end = at = start + 1
    while at < len(raw) and len(group) <= MAX_MARKS:
        if unicodedata.combining(raw[at]):
            group += raw[at]
            end = at + 1
        elif not _is_unseen(raw[at]):
            break
        at += 1
    return end, group


def normalize(raw: str) -> NormalizedText:
    """The text the checker compares, with the raw index of every character."""
    out: list[str] = []
    offsets: list[int] = []

    def put(text: str, at: int) -> None:
        for ch in text:
            if not ch.isspace():
                # NFKC turns the non-breaking hyphen into U+2010; both read as a hyphen.
                out.append("-" if ch == "\u2010" else ch)
            elif out and out[-1] == " ":
                continue
            else:
                out.append(" ")
            offsets.append(at)

    at = 0
    plain_until = 0  # up to here no line end follows; keeps a run of soft hyphens linear
    while at < len(raw):
        ch = raw[at]
        if ch in LINE_HYPHENS and at >= plain_until and out and out[-1] != " ":
            end, broken = _run_end(raw, at + 1)
            if broken and end < len(raw):
                at = end
                continue
            plain_until = end
        if _is_unseen(ch):
            at += 1
        elif ch.isspace():
            put(" ", at)
            at += 1
        else:
            end, group = _group_end(raw, at)
            put(unicodedata.normalize("NFKC", group), at)
            at = end
    return NormalizedText("".join(out), tuple(offsets))


def raw_slice(norm: NormalizedText, start: int, end: int) -> tuple[int, int]:
    """The raw span [first, last) of the normalised span [start, end).

    Unseen characters inside the span are covered. The span ends right behind the
    raw character of the last hit, never at the next one: a longer span would make
    the rectangle of a hit larger, and a larger rectangle touches an allowed place
    more easily (D-05-02).
    """
    if not 0 <= start < end <= len(norm.text):
        msg = "span outside the text"
        raise ValueError(msg)
    return norm.offsets[start], norm.offsets[end - 1] + 1
