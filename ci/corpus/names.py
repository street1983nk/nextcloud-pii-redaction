"""The name ground of the test set: load ci/corpus/name_origins.csv, check it and draw from it (plan 04-04).

The recall by name origin is a measurement only when every name line says
where it comes from. This module is the gate in front of that table. It reads
the rows into a frozen dataclass and refuses the whole table as soon as one
row misses a mandatory field, names a group, kind, difficulty, licence or
derivation outside the closed lists, carries a character that is no letter,
hyphen, apostrophe, dot or space, repeats a value of another row, or as soon
as a group falls under the occupancy rule (30 given and 30 family names per
group, three rows per group that are not plain, all seven difficulties in
group de). Nothing here passes silently: a broken table raises ValueError.

Two sources feed the table, both read on 18.12.2026 and both named per row:
the perception study Scientific Data 12:1883 (doi 10.1038/s41597-025-06153-8),
whose data deposit doi 10.17605/OSF.IO/YD5QV carries CC-By Attribution 4.0,
and Wikidata (CC0-1.0, P31 family or given name plus P407, language of the
name). The head of the CSV holds that in full, including the mapping of the
country groups of the study onto language areas.

draw() picks without replacement and depends on the seed alone: the order
comes from a blake2b digest over seed and value, so the same seed gives the
same rows on every machine and in every Python version. The table holds name
parts, never people; plan 04-09 composes the test persons from them.
"""

import csv
import functools
import hashlib
from dataclasses import dataclass
from pathlib import Path

TABLE = Path(__file__).resolve().parent / "name_origins.csv"

#: The eight language areas, in the order the measurement reports them.
GROUPS: tuple[str, ...] = ("de", "tr", "ar_latin", "pl", "ru_latin", "vi", "it", "fr")
KINDS: tuple[str, ...] = ("given", "family")
#: The closed list of difficulty marks; "homonym" means the value is a German word of its own.
DIFFICULTIES: tuple[str, ...] = ("plain", "hyphen", "multipart", "diacritics", "homonym", "double_given", "initial")
#: Only licences that allow reuse; a row under any other licence never enters the repository.
LICENCES: tuple[str, ...] = ("CC-BY-4.0", "CC0-1.0")
DERIVATION_PREFIXES: tuple[str, ...] = ("hyphen:", "double:", "initial:", "particle:")
FIELDS: tuple[str, ...] = ("group", "kind", "value", "source", "licence", "difficulty", "derivation", "note")
#: Every field but the note has to carry something.
MANDATORY: tuple[str, ...] = FIELDS[:-1]
ALLOWED_SIGNS = "-'. "
MIN_PER_KIND = 30
MIN_NOT_PLAIN = 3


@dataclass(frozen=True, slots=True)
class Name:
    """One name part with its origin: what it is, where it comes from and why it is hard."""

    group: str
    kind: str
    value: str
    source: str
    licence: str
    difficulty: str
    derivation: str
    note: str


def groups() -> tuple[str, ...]:
    """The eight group keys, in the fixed order of the report."""
    return GROUPS


def load(path: Path | None = None) -> tuple[Name, ...]:
    """The rows of the table, checked field by field; a broken table is a ValueError."""
    return _load(path or TABLE)


def draw(group: str, n: int, seed: int, kind: str | None = None, path: Path | None = None) -> tuple[Name, ...]:
    """n rows of the group, without replacement and the same for the same seed."""
    if group not in GROUPS:
        raise ValueError(f"unknown group {group!r}, the table knows {GROUPS}")
    pool = [row for row in load(path) if row.group == group and (kind is None or row.kind == kind)]
    if n > len(pool):
        raise ValueError(f"group {group!r} holds {len(pool)} rows of kind {kind or 'any'}, {n} were asked for")
    ordered = sorted(pool, key=lambda row: _digest(seed, row.value))
    return tuple(ordered[:n])


def _digest(seed: int, value: str) -> bytes:
    return hashlib.blake2b(f"{seed}:{value}".encode(), digest_size=16).digest()


@functools.cache
def _load(path: Path) -> tuple[Name, ...]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    reader = csv.DictReader(lines)
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError(f"header of {path.name} is {reader.fieldnames}, expected {list(FIELDS)}")
    rows = tuple(_row(raw, number, path) for number, raw in enumerate(reader, start=2))
    _check_table(rows, path)
    return rows


def _row(raw: dict[str, str | None], number: int, path: Path) -> Name:
    where = f"{path.name} line {number}"
    if len(raw) != len(FIELDS) or any(value is None for value in raw.values()):
        raise ValueError(f"{where} has {len(raw)} fields, {len(FIELDS)} were expected")
    values = {field: (raw[field] or "").strip() for field in FIELDS}
    for field in MANDATORY:
        if not values[field]:
            raise ValueError(f"{where} carries no {field}")
    name = Name(**values)
    if name.group not in GROUPS:
        raise ValueError(f"{where} names the unknown group {name.group!r}")
    if name.kind not in KINDS:
        raise ValueError(f"{where} names the unknown kind {name.kind!r}")
    if name.difficulty not in DIFFICULTIES:
        raise ValueError(f"{where} names the unknown difficulty {name.difficulty!r}")
    if name.licence not in LICENCES:
        raise ValueError(f"{where} names the licence {name.licence!r}, which is not one of {LICENCES}")
    if name.derivation != "verbatim" and not name.derivation.startswith(DERIVATION_PREFIXES):
        raise ValueError(f"{where} names the unknown derivation {name.derivation!r}")
    if name.derivation != "verbatim" and not name.derivation.split(":", 1)[1].strip():
        raise ValueError(f"{where} names the derivation {name.derivation!r} without the parts it was built from")
    for char in name.value:
        if not char.isalpha() and char not in ALLOWED_SIGNS:
            raise ValueError(f"{where} holds {name.value!r} with the character {char!r}")
    return name


def _check_table(rows: tuple[Name, ...], path: Path) -> None:
    seen: dict[str, str] = {}
    for row in rows:
        if row.value in seen:
            raise ValueError(f"{path.name} holds {row.value!r} twice, in group {seen[row.value]} and {row.group}")
        seen[row.value] = row.group
    for group in GROUPS:
        inside = [row for row in rows if row.group == group]
        for kind in KINDS:
            held = sum(1 for row in inside if row.kind == kind)
            if held < MIN_PER_KIND:
                raise ValueError(f"group {group!r} holds {held} names of kind {kind}, {MIN_PER_KIND} are required")
        hard = sum(1 for row in inside if row.difficulty != "plain")
        if hard < MIN_NOT_PLAIN:
            raise ValueError(f"group {group!r} holds {hard} rows that are not plain, {MIN_NOT_PLAIN} are required")
    missing = set(DIFFICULTIES) - {row.difficulty for row in rows if row.group == "de"}
    if missing:
        raise ValueError(f"group 'de' is missing the difficulties {sorted(missing)}")
