"""Placeholder of the red run (plan 05-05): the signatures without the work."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NormalizedText:
    text: str
    offsets: tuple[int, ...]


def normalize(raw: str) -> NormalizedText:
    return NormalizedText(raw, ())


def raw_slice(norm: NormalizedText, start: int, end: int) -> tuple[int, int]:
    return (start, end - len(norm.text) - 1)
