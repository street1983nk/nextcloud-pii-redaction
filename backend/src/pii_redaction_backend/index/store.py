"""Column store of the position index in work/<job>/index (plan 03-05, DOC-01).

Pure logic: no process start, no network. Only jailed children read document
text; the server imports nothing from this package except model and never
calls load().

D-03-03 (owner 16.12.2026): the index lives exactly as long as the job, only
in the folder the caller passes (work/<job>/index), and is deleted with the
job. This module writes nowhere else: no cache, no temporary file outside the
folder, no second place for document text.

Layout of the folder (folder 0700, files 0600, written with O_EXCL):

- header.json: version, format, source, engine, pages, units, parts, elements,
  slots. version is the number of the index format and is checked FIRST, before
  any key: an index of another format version is refused by name instead of
  through an unknown key or a column length. elements holds, parallel to parts,
  the number of nodes in the element table of that part, and the element number
  of every anchor of the part is checked against it.
  Every unit entry holds id, kind, page, part and its number of characters.
- per unit u<id>.chr (array 'I', codepoints, so the text stands as UTF-32LE),
  u<id>.box (array 'f', four per character, NaN for characters without a box
  such as line borders), u<id>.org (array 'B', index into ORIGINS), u<id>.vis
  (array 'H', Visibility bits), u<id>.wrd (array 'I', word number within the
  unit), and for XML units u<id>.anc (array 'i', four per character: part,
  element number, slot code and offset or -1). The element number replaced the
  path string of format version 1 (quick 261219-4j6): the width stayed four
  whole numbers, so the index grew by no byte.

All columns are little-endian, so amd64 and arm64 read the same bytes. The
header is written last, through a temporary file in the same folder and
os.replace: a half written index has no header or the old one and either is
refused or loads the state before. append_unit is the one way for a later
child (OCR per page, plan 03-12) to add a unit; MAX_INDEX_BYTES holds over all
units together and is checked before a byte is written. load() checks the
total size, every column length against the header, every key and every value
range; its messages name the check, never the content (T-03-08).
"""

import json
import math
import os
import re
import stat
import sys
from array import array
from bisect import bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import TracebackType
from typing import Any, Final, Self

from pii_redaction_backend.index.model import Anchor, Origin, PageInfo, Visibility
from pii_redaction_backend.index.normalize import Stream, join_units

# AR-03-11, owner 2026-12-17, plan 03-17: twice the largest measured index size
# per page, 383696 B (same value on both architectures, sandbox run 49851687229 of
# 5879d13), over the 300 pages of MAX_PAGES = 219.6 MiB, rounded up to a multiple
# of 64 MiB = 256 MiB. That is the value this cap already had, now measured instead
# of guessed. A run over the cap ends fail-closed: the writer raises, the index
# child leaves nothing behind and the job ends index_failed (measured on the EMF
# bomb in office:binary-data, 8289672 characters in one XML unit).
MAX_INDEX_BYTES: Final = 256 * 1024 * 1024
# The number of the index format. Version 1 was the format whose anchors named the element
# through a path string and whose header carried the list `paths`; version 2 names it through its
# number in the element table (quick 261219-4j6). There is no migration and none is needed: no
# index of a real job exists yet, the index lives exactly as long as its job (D-03-03), and an
# index of another version is refused fail-closed.
INDEX_FORMAT_VERSION: Final = 2
HEADER_FILE: Final = "header.json"
HEADER_TMP: Final = "header.json.tmp"
FORMATS: Final = frozenset(("pdf", "docx", "odt"))
# Anchors refer to the original file (reason in plan 03-06).
SOURCES: Final = frozenset(("original",))
ORIGINS: Final = tuple(Origin)
VISIBILITY_MASK: Final = sum(int(flag) for flag in Visibility)
MAX_CODEPOINT: Final = 0x10FFFF

_DIR_MODE: Final = 0o700
_FILE_MODE: Final = 0o600
_WRITE_FLAGS: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
_READ_FLAGS: Final = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
_HEADER_KEYS: Final = frozenset(
    ("version", "format", "source", "engine", "pages", "units", "parts", "elements", "slots")
)
_UNIT_KEYS: Final = frozenset(("id", "kind", "page", "part", "chars"))
_PAGE_KEYS: Final = frozenset(("n", "width_pt", "height_pt", "rotation", "matrix"))
_BOX_SIDES: Final = 4
_ANCHOR_FIELDS: Final = 4
_COLUMN_FILE: Final = re.compile(r"u\d+\.(?:chr|box|org|vis|wrd|anc)")

type Box = tuple[float, float, float, float]


class UnitKind(StrEnum):
    """What a unit holds: a PDF page, OCR of a page, a text part of the XML, or a preview page."""

    PAGE = "page"
    OCR = "ocr"
    XML = "xml"
    PREVIEW = "preview"


@dataclass(frozen=True, slots=True)
class _Column:
    suffix: str
    attr: str
    typecode: str
    itemsize: int
    per_char: int


_COLUMNS: Final = (
    _Column("chr", "codes", "I", 4, 1),
    _Column("box", "box", "f", 4, _BOX_SIDES),
    _Column("org", "origin", "B", 1, 1),
    _Column("vis", "vis", "H", 2, 1),
    _Column("wrd", "word", "I", 4, 1),
    _Column("anc", "anchor", "i", 4, _ANCHOR_FIELDS),
)

for _spec in _COLUMNS:
    if array(_spec.typecode).itemsize != _spec.itemsize:  # pragma: no cover - only on an odd platform
        msg = "array item size differs from the index layout"
        raise ImportError(msg)


def _error(what: str) -> ValueError:
    """A refusal that names the check, never the content."""
    return ValueError(f"index {what}")


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True)
class Unit:
    """One unit of the index: the columns of its characters."""

    uid: int
    kind: UnitKind
    page: int | None
    part: int | None
    codes: array
    box: array
    origin: array
    vis: array
    word: array
    anchor: array | None

    @property
    def chars(self) -> int:
        return len(self.codes)

    def text(self) -> str:
        return "".join(map(chr, self.codes))


def _columns(unit: Unit) -> Iterable[tuple[_Column, array]]:
    for spec in _COLUMNS:
        values = getattr(unit, spec.attr)
        if values is not None:
            yield spec, values


def new_unit(
    uid: int,
    kind: UnitKind,
    page: int | None,
    part: int | None,
    text: str,
    *,
    boxes: Sequence[Box | None] | None,
    origins: Sequence[Origin],
    vis: Sequence[int],
    words: Sequence[int] | None = None,
    anchors: array | None = None,
) -> Unit:
    """A unit from Python values; boxes None means no box for any character (XML)."""
    size = len(text)
    if boxes is not None and len(boxes) != size:
        raise _error("column length differs from the char count")
    if len(origins) != size or len(vis) != size or (words is not None and len(words) != size):
        raise _error("column length differs from the char count")
    if (kind is UnitKind.XML) != (anchors is not None):
        raise _error("anchor column only and always for xml units")
    box = array("f")
    for rect in boxes if boxes is not None else [None] * size:
        box.extend((math.nan,) * _BOX_SIDES if rect is None else rect)
    unit = Unit(
        uid=uid,
        kind=kind,
        page=page,
        part=part,
        codes=array("I", map(ord, text)),
        box=box,
        origin=array("B", (ORIGINS.index(origin) for origin in origins)),
        vis=array("H", (int(bits) for bits in vis)),
        word=array("I", words if words is not None else [0] * size),
        anchor=anchors,
    )
    _check_lengths(unit)
    return unit


# -- checks ----------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Lists:
    pages: frozenset[int]
    parts: int
    # One element count per part, in the order of the part list: the upper bound of the element
    # number of every anchor of that part.
    elements: tuple[int, ...]
    slots: int

    def __post_init__(self) -> None:
        # Writer and reader both build their lists here, so the one place holds the step: an
        # element count per part, never fewer and never more.
        if len(self.elements) != self.parts:
            raise _error("header elements and parts are out of step")


def _check_lengths(unit: Unit) -> None:
    if (unit.kind is UnitKind.XML) != (unit.anchor is not None):
        raise _error("anchor column only and always for xml units")
    for spec, values in _columns(unit):
        if values.typecode != spec.typecode or len(values) != unit.chars * spec.per_char:
            raise _error("column length differs from the char count")


def _check_boxes(values: array) -> None:
    for at in range(0, len(values), _BOX_SIDES):
        quad = values[at : at + _BOX_SIDES]
        missing = [math.isnan(v) for v in quad]
        if any(missing) and not all(missing):
            raise _error("box is partly missing")
        if not any(missing) and not all(math.isfinite(v) for v in quad):
            raise _error("box is not finite")


def _check_anchors(values: array, lists: _Lists) -> None:
    """Part number FIRST, then the element number against the element count OF THAT PART.

    The order is the check: reading lists.elements[part] with an unchecked part number would be an
    IndexError instead of a refusal. Outside means fail-closed, never a correction.
    """
    for at in range(0, len(values), _ANCHOR_FIELDS):
        part, element, slot, offset = values[at : at + _ANCHOR_FIELDS]
        if not 0 <= part < lists.parts:
            raise _error("anchor outside the lists")
        if not (0 <= element < lists.elements[part] and 0 <= slot < lists.slots and offset >= -1):
            raise _error("anchor outside the lists")


def _check_unit(unit: Unit, lists: _Lists) -> None:
    if not _is_int(unit.uid) or unit.uid < 0:
        raise _error("unit id out of range")
    if not isinstance(unit.kind, UnitKind):
        raise _error("unit kind outside the list")
    if unit.kind is UnitKind.XML:
        if unit.page is not None:
            raise _error("page on an xml unit")
    elif unit.page not in lists.pages:
        raise _error("page outside the page list")
    if unit.part is not None and not (_is_int(unit.part) and 0 <= unit.part < lists.parts):
        raise _error("part outside the part list")
    _check_lengths(unit)
    if unit.chars and max(unit.codes) > MAX_CODEPOINT:
        raise _error("codepoint out of range")
    if unit.chars and max(unit.origin) >= len(ORIGINS):
        raise _error("origin outside the list")
    if any(bits & ~VISIBILITY_MASK for bits in unit.vis):
        raise _error("visibility bits outside the list")
    for spec, values in _columns(unit):
        if spec.suffix == "box":
            _check_boxes(values)
    if unit.anchor is not None:
        _check_anchors(unit.anchor, lists)


# -- files -----------------------------------------------------------------------------------------


def _le_bytes(values: array) -> bytes:
    if sys.byteorder == "big":  # pragma: no cover - amd64 and arm64 are little-endian
        values = array(values.typecode, values)
        values.byteswap()
    return values.tobytes()


def _from_le(typecode: str, data: bytes) -> array:
    values = array(typecode, data)
    if sys.byteorder == "big":  # pragma: no cover - amd64 and arm64 are little-endian
        values.byteswap()
    return values


def _write_file(path: Path, data: bytes) -> None:
    fd = os.open(path, _WRITE_FLAGS, _FILE_MODE)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def _read_file(path: Path, size: int) -> bytes:
    """Exactly size bytes of a regular file, or a refusal."""
    fd = os.open(path, _READ_FLAGS)
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise _error("column is not a regular file")
        data = handle.read(size + 1)
    if len(data) != size:
        raise _error("column length differs from the header")
    return data


def _file_size(path: Path) -> int | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return info.st_size if stat.S_ISREG(info.st_mode) else None


def _unit_files(unit_id: int, kind: UnitKind, chars: int) -> list[tuple[_Column, str, int]]:
    files = []
    for spec in _COLUMNS:
        if spec.suffix == "anc" and kind is not UnitKind.XML:
            continue
        files.append((spec, f"u{unit_id}.{spec.suffix}", chars * spec.per_char * spec.itemsize))
    return files


def _unit_bytes(unit: Unit) -> int:
    return sum(size for _, _, size in _unit_files(unit.uid, unit.kind, unit.chars))


def _write_columns(directory: Path, unit: Unit) -> None:
    for spec, values in _columns(unit):
        _write_file(directory / f"u{unit.uid}.{spec.suffix}", _le_bytes(values))


def _write_header(directory: Path, data: bytes) -> None:
    """Swap the header atomically: temporary file in the same folder, then os.replace."""
    tmp = directory / HEADER_TMP
    tmp.unlink(missing_ok=True)
    _write_file(tmp, data)
    os.replace(tmp, directory / HEADER_FILE)


# -- header ----------------------------------------------------------------------------------------


def _page_dict(page: PageInfo) -> dict[str, Any]:
    return {
        "n": page.n,
        "width_pt": page.width_pt,
        "height_pt": page.height_pt,
        "rotation": page.rotation,
        "matrix": list(page.matrix),
    }


def _unit_entry(unit: Unit) -> dict[str, Any]:
    return {"id": unit.uid, "kind": unit.kind.value, "page": unit.page, "part": unit.part, "chars": unit.chars}


def _encode_header(header: Mapping[str, Any]) -> bytes:
    return json.dumps(header, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii")


@dataclass(frozen=True, slots=True)
class _Header:
    raw: dict[str, Any]
    fmt: str
    source: str
    engine: dict[str, str]
    pages: tuple[PageInfo, ...]
    entries: tuple[tuple[int, UnitKind, int | None, int | None, int], ...]
    parts: tuple[str, ...]
    elements: tuple[int, ...]
    slots: tuple[str, ...]

    def lists(self) -> _Lists:
        return _Lists(frozenset(p.n for p in self.pages), len(self.parts), self.elements, len(self.slots))

    def files(self) -> list[tuple[int, _Column, str, int]]:
        return [
            (position, spec, name, size)
            for position, (uid, kind, _, _, chars) in enumerate(self.entries)
            for spec, name, size in _unit_files(uid, kind, chars)
        ]


def _refuse_constant(_name: str) -> None:
    raise _error("header holds a non-finite number")


def _keys(value: object, keys: frozenset[str], what: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _error(f"{what} is no object")
    if set(value) != keys:
        raise _error(f"{what} key outside the list")
    return value


def _strings(value: object, what: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise _error(f"{what} is no list of strings")
    return tuple(value)


def _counts(value: object, what: str) -> tuple[int, ...]:
    """A list of whole numbers >= 0; a bool is no whole number here (_is_int)."""
    if not isinstance(value, list) or not all(_is_int(item) and item >= 0 for item in value):
        raise _error(f"{what} is no list of counts")
    return tuple(value)


def _check_version(raw: object) -> None:
    """The format version, out of the UNCHECKED object and before any key check.

    _keys demands an equal key set, so an index of version 1 (with `paths`, without `version`)
    would be refused there with "header key outside the list", that is: before a version check
    behind it could ever speak. A version check behind _keys would be decoration; this one is the
    first thing that happens after the json is read.
    """
    if not isinstance(raw, dict):
        return  # _keys below names it: the header is no object
    if raw.get("version") != INDEX_FORMAT_VERSION or not _is_int(raw.get("version")):
        raise _error("index format version")


def _parse_page(value: object) -> PageInfo:
    page = _keys(value, _PAGE_KEYS, "page")
    matrix = page["matrix"]
    numbers = [page["width_pt"], page["height_pt"], *(matrix if isinstance(matrix, list) else [None])]
    if not all(isinstance(v, int | float) and not isinstance(v, bool) for v in numbers):
        raise _error("page value is no number")
    return PageInfo(
        n=page["n"],
        width_pt=float(page["width_pt"]),
        height_pt=float(page["height_pt"]),
        rotation=page["rotation"],
        matrix=tuple(float(v) for v in matrix),
    )


def _parse_entry(value: object) -> tuple[int, UnitKind, int | None, int | None, int]:
    entry = _keys(value, _UNIT_KEYS, "unit")
    uid, kind, page, part, chars = (entry[k] for k in ("id", "kind", "page", "part", "chars"))
    if not _is_int(uid) or uid < 0:
        raise _error("unit id out of range")
    if kind not in {k.value for k in UnitKind}:
        raise _error("unit kind outside the list")
    if page is not None and not _is_int(page):
        raise _error("page is no whole number")
    if part is not None and not _is_int(part):
        raise _error("part is no whole number")
    if not _is_int(chars) or chars < 0:
        raise _error("column char count out of range")
    return uid, UnitKind(kind), page, part, chars


def _parse_header(data: bytes) -> _Header:
    try:
        raw = json.loads(data.decode("ascii"), parse_constant=_refuse_constant)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise _error("header is no json") from None
    _check_version(raw)
    header = _keys(raw, _HEADER_KEYS, "header")
    if header["format"] not in FORMATS:
        raise _error("format outside the list")
    if header["source"] not in SOURCES:
        raise _error("source outside the list")
    engine = header["engine"]
    if not isinstance(engine, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in engine.items()):
        raise _error("header engine is no map of strings")
    if not isinstance(header["pages"], list) or not isinstance(header["units"], list):
        raise _error("header pages or units is no list")
    pages = tuple(_parse_page(page) for page in header["pages"])
    if len({p.n for p in pages}) != len(pages):
        raise _error("page number twice")
    entries = tuple(_parse_entry(entry) for entry in header["units"])
    if len({e[0] for e in entries}) != len(entries):
        raise _error("unit id twice")
    parts = _strings(header["parts"], "header parts")
    elements = _counts(header["elements"], "header elements")
    if len(elements) != len(parts):
        raise _error("header elements and parts are out of step")
    return _Header(
        raw=header,
        fmt=header["format"],
        source=header["source"],
        engine=dict(engine),
        pages=pages,
        entries=entries,
        parts=parts,
        elements=elements,
        slots=_strings(header["slots"], "header slots"),
    )


def _read_header(directory: Path) -> tuple[_Header, int]:
    size = _file_size(directory / HEADER_FILE)
    if size is None:
        raise _error("header missing")
    if size > MAX_INDEX_BYTES:
        raise _error("size over the cap")
    return _parse_header(_read_file(directory / HEADER_FILE, size)), size


def _columns_size(directory: Path, header: _Header, header_size: int) -> int:
    """Total of header and referenced columns; every column must exist with the header length."""
    total = header_size + sum(size for _, _, _, size in header.files())
    if total > MAX_INDEX_BYTES:
        raise _error("size over the cap")
    for _, _, name, size in header.files():
        if _file_size(directory / name) != size:
            raise _error("column length differs from the header")
    return total


# -- the index -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Index:
    """The loaded index: pages, units in header order and the anchor lists."""

    fmt: str
    source: str
    engine: dict[str, str]
    pages: tuple[PageInfo, ...]
    units: tuple[Unit, ...]
    parts: tuple[str, ...]
    elements: tuple[int, ...]
    slots: tuple[str, ...]
    starts: tuple[int, ...] = field(init=False, compare=False)

    def __post_init__(self) -> None:
        starts: list[int] = []
        offset = 0
        for unit in self.units:
            starts.append(offset)
            offset += unit.chars
        object.__setattr__(self, "starts", tuple(starts))

    @property
    def raw_size(self) -> int:
        return self.starts[-1] + self.units[-1].chars if self.units else 0

    def stream(self) -> Stream:
        """The normalised stream of all units in header order (join_units)."""
        return join_units([unit.text() for unit in self.units])

    def locate(self, raw: int) -> tuple[Unit, int]:
        """The unit and the raw index within it of a raw index of the stream."""
        if not 0 <= raw < self.raw_size:
            raise _error("raw index out of range")
        position = bisect_right(self.starts, raw) - 1
        while self.units[position].chars == 0:  # pragma: no cover - empty units share a start
            position += 1
        return self.units[position], raw - self.starts[position]

    def anchor(self, unit: Unit, local: int) -> Anchor | None:
        """The source of an XML character, None for units without anchors."""
        if unit.anchor is None:
            return None
        part, element, slot, offset = unit.anchor[local * _ANCHOR_FIELDS : (local + 1) * _ANCHOR_FIELDS]
        return Anchor(self.parts[part], element, self.slots[slot], None if offset < 0 else offset)


def load(directory: Path) -> Index:
    """Read and check the index of a job; only children call this, never the server."""
    header, header_size = _read_header(directory)
    _columns_size(directory, header, header_size)
    lists = header.lists()
    units: list[Unit] = []
    for uid, kind, page, part, chars in header.entries:
        values: dict[str, array] = {}
        for spec, name, size in _unit_files(uid, kind, chars):
            values[spec.suffix] = _from_le(spec.typecode, _read_file(directory / name, size))
        unit = Unit(
            uid=uid,
            kind=kind,
            page=page,
            part=part,
            codes=values["chr"],
            box=values["box"],
            origin=values["org"],
            vis=values["vis"],
            word=values["wrd"],
            anchor=values.get("anc"),
        )
        _check_unit(unit, lists)
        units.append(unit)
    return Index(
        fmt=header.fmt,
        source=header.source,
        engine=header.engine,
        pages=header.pages,
        units=tuple(units),
        parts=header.parts,
        elements=header.elements,
        slots=header.slots,
    )


class IndexWriter:
    """Writes a new index folder; the header comes last, on close."""

    def __init__(self, directory: Path, *, fmt: str, engine: Mapping[str, str], pages: Sequence[PageInfo]) -> None:
        if fmt not in FORMATS:
            raise _error("format outside the list")
        if len({p.n for p in pages}) != len(pages):
            raise _error("page number twice")
        self._directory = directory
        self._header: dict[str, Any] = {
            "version": INDEX_FORMAT_VERSION,
            "format": fmt,
            "source": "original",
            "engine": dict(engine),
            "pages": [_page_dict(page) for page in pages],
            "units": [],
            "parts": [],
            "elements": [],
            "slots": [],
        }
        self._pages = frozenset(p.n for p in pages)
        self._interned: dict[str, dict[str, int]] = {"parts": {}, "slots": {}}
        self._ids: set[int] = set()
        self._bytes = 0
        os.mkdir(directory, _DIR_MODE)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        if kind is None:
            self.close()

    def _intern(self, key: str, value: str) -> int:
        table = self._interned[key]
        if value not in table:
            table[value] = len(table)
            self._header[key].append(value)
        return table[value]

    def part_code(self, name: str, *, elements: int) -> int:
        """The number of a part in the header list, with the size of its element table.

        Name and count are announced together, so the header lists parts and elements stay in
        step; a part announced a second time with another count is a refusal, never the newer
        number. The count is the upper bound every anchor of this part is checked against.
        """
        if not _is_int(elements) or elements < 0:
            raise _error("part element count out of range")
        known = self._interned["parts"].get(name)
        if known is not None:
            if self._header["elements"][known] != elements:
                raise _error("part element count differs from the announced one")
            return known
        code = self._intern("parts", name)
        self._header["elements"].append(elements)
        return code

    def anchor_codes(self, anchors: Sequence[Anchor]) -> array:
        """The anchor column of an XML unit; part and slot go into the header lists.

        A part that part_code did not announce is REFUSED instead of interned: interning it here
        would add a part without an element count and put the header lists out of step.
        """
        codes = array("i")
        for anchor in anchors:
            part = self._interned["parts"].get(anchor.part)
            if part is None:
                raise _error("anchor part was not announced")
            # The write side checks itself against the announced size instead of trusting the
            # walk: a number outside it would name another element after every restart.
            if not _is_int(anchor.element) or not 0 <= anchor.element < self._header["elements"][part]:
                raise _error("anchor element outside the element table of its part")
            codes.extend(
                (
                    part,
                    anchor.element,
                    self._intern("slots", anchor.slot),
                    -1 if anchor.offset is None else anchor.offset,
                )
            )
        return codes

    def _lists(self) -> _Lists:
        return _Lists(
            self._pages,
            len(self._header["parts"]),
            tuple(self._header["elements"]),
            len(self._header["slots"]),
        )

    def add_unit(self, unit: Unit) -> None:
        """Check the unit and the size cap, then write its columns."""
        if unit.uid in self._ids:
            raise _error("unit id twice")
        _check_unit(unit, self._lists())
        size = _unit_bytes(unit)
        if self._bytes + size > MAX_INDEX_BYTES:
            raise _error("size over the cap")
        _write_columns(self._directory, unit)
        self._bytes += size
        self._ids.add(unit.uid)
        self._header["units"].append(_unit_entry(unit))

    def close(self) -> None:
        """Write the header last; without it the folder is no loadable index."""
        data = _encode_header(self._header)
        if self._bytes + len(data) > MAX_INDEX_BYTES:
            raise _error("size over the cap")
        _write_header(self._directory, data)


def _remove_orphans(directory: Path, header: _Header) -> None:
    referenced = {name for _, _, name, _ in header.files()}
    for entry in os.scandir(directory):
        if entry.name == HEADER_TMP or (_COLUMN_FILE.fullmatch(entry.name) and entry.name not in referenced):
            os.unlink(entry.path)


def append_unit(directory: Path, unit: Unit) -> None:
    """Add one unit to a written index (plan 03-12 calls this; it builds no write logic of its own).

    Order: check the header and the unit, remove orphan columns of an aborted
    append, check the size cap over all units, write the columns, then swap
    the header atomically. An abort before the swap leaves the old header and
    a loadable old index; its orphan columns are ignored by load() and removed
    by the next append_unit.
    """
    header, header_size = _read_header(directory)
    if unit.uid in {entry[0] for entry in header.entries}:
        raise _error("unit id twice")
    _check_unit(unit, header.lists())
    columns = _columns_size(directory, header, header_size) - header_size
    raw = dict(header.raw)
    raw["units"] = [*header.raw["units"], _unit_entry(unit)]
    data = _encode_header(raw)
    if columns + _unit_bytes(unit) + len(data) > MAX_INDEX_BYTES:
        raise _error("size over the cap")
    _remove_orphans(directory, header)
    _write_columns(directory, unit)
    _write_header(directory, data)
