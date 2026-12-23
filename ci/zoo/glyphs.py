"""Drawn text of a PDF, read out of its bytes: glyph numbers back into characters (quick task 261223-gzr).

A writer that embeds a subset of a font draws text as numbers of that subset, and the
content stream then carries <01020304> where a reader sees a name. The only place that
says what a number means is the ToUnicode CMap of the font (ISO 32000-1, 9.10.2 and
9.10.3). A search over unpacked bytes finds nothing in such a file, however many streams
it opens: LibreOffice writes every page that way and Word every heading (measured
22.12.2026 and 23.12.2026, ci/zoo/recipes/stage_a.md).

    read(data, unpacked, spans)  every piece of drawn text of the file, and what could not be read
    Drawn.runs                   one string per show operator, in the order they are drawn
    Drawn.trouble                why some of this text has no characters, never with a value of it
    look(pieces, value)          where a value is drawn, and where nobody can say that it is not

No library reads here. pypdf and pdfminer.six are the two readers of the channel
pdf_text_two, and a third channel that leaned on one of them would agree with it for the
wrong reason. The one thing taken from pdfminer.six is a table: which character a glyph
name and a code of a named simple encoding stand for.

What this reader rests on, and what it does not need. It needs the objects of the file and
no cross reference table: every "n g obj" is found by its bytes, the objects inside object
streams by the numbers in front of them. A file whose table is broken, and a state of the
file that a later save replaced, are therefore read like any other: at every %%EOF the
objects written so far are one state of the document, the newest one of a number wins, and
the drawn text of every state is read.

"Cannot read" is never "nothing there" (the rule of the picture channel in proof.py). A code
nobody can turn into a character stays in the run as a gap, and look() answers with three
words instead of two: the value is there, it is not there, or it fits a place with gaps in it.
The third one is what a channel has to refuse on. A gap elsewhere on the page decides nothing
about this value and is no reason to refuse: LibreOffice leaves a ligature out of its map now
and then (measured on six files of the spike of 06.11.2026), and a rule that gave up on every
such file would never call one clean.
"""

import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final, NamedTuple

__all__ = ["Drawn", "Look", "look", "read"]

#: How deep a chain of parents, a nesting of arrays or a stack of q may go in a prepared file.
MAX_DEPTH: Final = 64
#: How many codes one range of a CMap may cover; two bytes hold no more than that.
MAX_RANGE: Final = 0x10000
#: What stands in a run for a code nobody can read; no value of a document carries it.
UNREAD: Final = "\ufffd"
#: How many characters one glyph draws at most: a ligature of three letters, as in "ffi".
GLYPH_CHARACTERS: Final = 3
#: The gaps that stand for the rest of a stream behind a string that never ends.
LOST: Final = UNREAD * 1024
#: The one font of the standard fourteen that holds pictures and not a single letter.
PICTURES: Final = "ZapfDingbats"
#: How many sets of fonts are tried on a stream nothing in the file explains.
MAX_TABLES: Final = 64
#: Keys only a stream carries that never holds drawn text: pictures, embedded programs, object
#: and reference streams, attachments, metadata.
NEVER_CONTENT: Final = frozenset({"Type", "Subtype", "Length1", "N", "Alternate", "Width", "CMapName", "FunctionType"})

OBJECT: Final = re.compile(rb"(?<!\d)(\d{1,10})\s+\d{1,5}\s+obj\b")
END_OF_FILE: Final = b"%%EOF"
END_OF_OBJECT: Final = b"endobj"
STREAM: Final = b"stream"
#: Everything an object or a content stream is made of, but the string in brackets.
TOKEN: Final = re.compile(
    rb"[\x00\t\n\x0c\r ]+|%[^\r\n]*"
    rb"|(?P<open><<)|(?P<close>>>)|(?P<begin>\[)|(?P<end>\])|(?P<text>\()"
    rb"|<(?P<hex>[0-9A-Fa-f\x00\t\n\x0c\r ]*)>"
    rb"|/(?P<name>[^\x00\t\n\x0c\r ()<>\[\]{}/%]*)"
    rb"|(?P<number>[+-]?(?:\d+\.?\d*|\.\d+)(?=[\x00\t\n\x0c\r ()<>\[\]{}/%]|$))"
    rb"|(?P<word>[^\x00\t\n\x0c\r ()<>\[\]{}/%]+)"
    rb"|.",
    re.DOTALL,
)
IN_STRING: Final = re.compile(rb"[()\\]")
ESCAPED_NAME: Final = re.compile(rb"#([0-9A-Fa-f]{2})")
ESCAPE: Final = re.compile(rb"\\(?:([0-7]{1,3})|(\r\n|.))|\r\n?", re.DOTALL)
ESCAPES: Final[dict[bytes, bytes]] = {
    b"n": b"\n",
    b"r": b"\r",
    b"t": b"\t",
    b"b": b"\b",
    b"f": b"\x0c",
    b"\n": b"",
    b"\r": b"",
    b"\r\n": b"",
}
INLINE_IMAGE_END: Final = re.compile(rb"[\x00\t\n\x0c\r ]EI(?=[\x00\t\n\x0c\r ]|$)")
IDENTITY: Final = ("Identity-H", "Identity-V")
TWO_BYTES: Final = ((2, b"\x00\x00", b"\xff\xff"),)
#: The operators that show a string (9.4.3), and the two shapes a stream with drawn text has.
SHOWING: Final = (b"Tj", b"TJ", b"'", b'"')
SHOWS: Final = re.compile(rb"[)>\]][\x00\t\n\x0c\r ]*(?:T[jJ]|['\"])(?![A-Za-z])")
TEXT_OBJECT: Final = re.compile(rb"(?<![A-Za-z])BT(?![A-Za-z])")
FONT_USED: Final = re.compile(
    rb"/([^\x00\t\n\x0c\r ()<>\[\]{}/%]+)[\x00\t\n\x0c\r ]+[-+.\d]+[\x00\t\n\x0c\r ]+Tf(?![A-Za-z])"
)


# -- what a PDF is written in -------------------------------------------------------------------


class Name(str):
    """A name object without its slash."""

    __slots__ = ()


class Word(bytes):
    """A keyword or an operator."""

    __slots__ = ()


class Ref(NamedTuple):
    """A reference to an object, by number."""

    number: int


class Unended(bytes):
    """A string whose closing bracket never comes: everything behind it is lost to the walk."""

    __slots__ = ()


def _named(raw: bytes) -> Name:
    """A name as it is meant, the bytes written as #xx put back (7.3.5)."""
    return Name(ESCAPED_NAME.sub(lambda one: bytes([int(one[1], 16)]), raw).decode("latin-1"))


def _string_end(data: bytes, start: int) -> int:
    """Where the string that opened in front of start ends; -1 when it never does."""
    depth = 1
    position = start
    while True:
        match = IN_STRING.search(data, position)
        if match is None:
            return -1
        position = match.end()
        if match.group() == b"\\":
            position += 1
        elif match.group() == b"(":
            depth += 1
        else:
            depth -= 1
            if not depth:
                return match.start()


def _unescaped(raw: bytes) -> bytes:
    def one(match: re.Match[bytes]) -> bytes:
        octal, other = match.groups()
        if octal is not None:
            return bytes([int(octal, 8) & 0xFF])
        if other is None:
            return b"\n"
        return ESCAPES.get(other, other)

    return ESCAPE.sub(one, raw)


def _hexed(digits: bytes) -> bytes:
    flat = bytes(char for char in digits if char > 0x20)
    return bytes.fromhex((flat + b"0" * (len(flat) % 2)).decode("ascii"))


def operations(data: bytes) -> Iterator[tuple[bytes, list[Any]]]:
    """Every keyword of a piece with the operands in front of it; the last one is b"" for what is left.

    Arrays come as lists, dictionaries as dicts, "n g R" as a Ref. One walk serves the body
    of an object, a CMap and a content stream, because all three are written in the same
    tokens (7.2 and 7.3); only an inline image has to be stepped over by hand (8.9.7).
    """
    frames: list[list[Any]] = [[]]
    kinds: list[bytes] = []
    position = 0
    while position < len(data):
        match = TOKEN.match(data, position)
        if match is None:
            break
        position = match.end()
        kind = match.lastgroup
        here = frames[-1]
        if kind is None:
            continue
        if kind == "text":
            end = _string_end(data, position)
            here.append(Unended(b"") if end < 0 else _unescaped(data[position:end]))
            position = len(data) if end < 0 else end + 1
        elif kind == "hex":
            here.append(_hexed(match["hex"]))
        elif kind == "number":
            raw = match["number"]
            here.append(float(raw) if b"." in raw else int(raw))
        elif kind == "name":
            here.append(_named(match["name"]))
        elif kind in ("open", "begin"):
            if len(frames) <= MAX_DEPTH:
                frames.append([])
                kinds.append(match.group())
        elif kind in ("close", "end"):
            if len(frames) > 1:
                items = frames.pop()
                frames[-1].append(_dictionary(items) if kinds.pop() == b"<<" else items)
        elif match["word"] == b"R" and len(here) > 1 and isinstance(here[-2], int):
            here[-2:] = [Ref(here[-2])]
        elif match["word"] in (b"true", b"false", b"null"):
            here.append(None if match["word"] == b"null" else match["word"] == b"true")
        elif len(frames) == 1:
            yield match["word"], here
            frames[0] = []
            if match["word"] == b"ID":
                image = INLINE_IMAGE_END.search(data, position)
                position = len(data) if image is None else image.end()
        elif match["word"] in SHOWING or match["word"] == b"ET":
            # An array that never closed swallows the operators behind it. The walk starts over
            # at this one instead of losing the rest of the page.
            yield match["word"], [Unended(b"")]
            frames, kinds = [[]], []
    yield b"", frames[0]


def _dictionary(items: Sequence[Any]) -> dict[str, Any]:
    return {str(key): value for key, value in zip(items[::2], items[1::2], strict=False) if isinstance(key, Name)}


# -- the objects of a file, state by state ---------------------------------------------------------


@dataclass(frozen=True, eq=False)
class Entry:
    """One object as it stands in the bytes: what it says, and its unpacked stream.

    stream is None for an object without one and for a stream the shared reader of proof.py
    could not unpack. A content stream of that kind is passed over here as it always was in
    the raw search (known, and not solved here); a map of a font is not.
    """

    number: int
    value: Any
    stream: bytes | None = None


def _value(body: bytes) -> Any:
    """What the body of an object says; None for what is no object."""
    for _, operands in operations(body):
        return operands[0] if operands else None
    return None


def _entries(
    data: bytes, unpacked: Mapping[int, bytes], spans: Iterable[tuple[int, int, int, int]]
) -> Iterator[tuple[int, Entry]]:
    """Every object of the file with the place it is written at, the ones inside object streams too."""
    after = iter(spans)
    span = next(after, None)
    position = 0
    while match := OBJECT.search(data, position):
        # An "n g obj" inside a stream is a chance hit in packed bytes and no object.
        while span is not None and span[2] <= match.start() and 0 <= span[3] <= match.start():
            span = next(after, None)
        if span is not None and span[2] <= match.start():
            position = len(data) if span[3] < 0 else span[3]
            continue
        end = data.find(END_OF_OBJECT, match.end())
        end = len(data) if end < 0 else end
        own = span if span is not None and span[1] < end else None
        body = data[match.end() : end if own is None else own[1]]
        number, place = int(match[1]), match.start()
        value = _value(body)
        if own is None:
            yield place, Entry(number, value)
            position = max(end, match.end())
            continue
        filters = value.get("Filter") if isinstance(value, dict) else None
        stream = unpacked.get(own[0])
        if stream is None and not filters and own[3] >= 0:
            stream = data[own[2] : own[3]]
        yield place, Entry(number, value, stream)
        if stream is not None and isinstance(value, dict) and value.get("Type") == "ObjStm":
            yield from ((place, entry) for entry in _packed(value, stream))
        position = len(data) if own[3] < 0 else own[3]


def _packed(head: Mapping[str, Any], stream: bytes) -> Iterator[Entry]:
    """The objects of one object stream (7.5.7): pairs of number and offset, then the bodies."""
    first, count = head.get("First"), head.get("N")
    if not isinstance(first, int) or not isinstance(count, int):
        return
    numbers = [int(one) for one in re.findall(rb"\d+", stream[: max(first, 0)])][: 2 * max(count, 0)]
    pairs = list(zip(numbers[::2], numbers[1::2], strict=False))
    for index, (number, offset) in enumerate(pairs):
        end = first + pairs[index + 1][1] if index + 1 < len(pairs) else len(stream)
        yield Entry(number, _value(stream[first + offset : end]))


@dataclass
class State:
    """The document as one %%EOF left it: the newest object of every number up to there."""

    objects: dict[int, Entry] = field(default_factory=dict)

    def get(self, value: Any) -> Any:
        """What a value says, over a reference when it is one."""
        for _ in range(MAX_DEPTH):
            if not isinstance(value, Ref):
                return value
            entry = self.objects.get(value.number)
            value = None if entry is None else entry.value
        return None

    def table(self, value: Any) -> dict[str, Any]:
        found = self.get(value)
        return found if isinstance(found, dict) else {}

    def entry(self, value: Any) -> Entry | None:
        """The object a value points at."""
        for _ in range(MAX_DEPTH):
            if not isinstance(value, Ref):
                return None
            entry = self.objects.get(value.number)
            if entry is None or not isinstance(entry.value, Ref):
                return entry
            value = entry.value
        return None

    def inherited(self, page: Mapping[str, Any], key: str) -> Any:
        """A value of a page, or of the nearest node above it that has one (7.7.3.4)."""
        node: Mapping[str, Any] = page
        for _ in range(MAX_DEPTH):
            if key in node:
                return node[key]
            node = self.table(node.get("Parent"))
        return None


# -- what a code of a font stands for --------------------------------------------------------------


@dataclass(frozen=True)
class Font:
    """A font as this reader needs it: how long a code is and what it stands for.

    spaces   (length, lowest, highest) of the codes, byte by byte (9.7.6.2); empty means one byte
    known    code to characters
    trouble  why no code of this font can be read at all; "" when some can
    """

    number: int
    spaces: tuple[tuple[int, bytes, bytes], ...] = ()
    known: Mapping[int, str] = field(default_factory=dict)
    trouble: str = ""

    def codes(self, shown: bytes) -> Iterator[int]:
        position = 0
        shortest = min((length for length, _, _ in self.spaces), default=1)
        while position < len(shown):
            size = next((space[0] for space in self.spaces if _within(shown, position, space)), shortest)
            yield int.from_bytes(shown[position : position + size], "big")
            position += size

    def text(self, shown: bytes) -> str:
        return "".join(self.known.get(code, UNREAD) for code in self.codes(shown))


def _within(shown: bytes, position: int, space: tuple[int, bytes, bytes]) -> bool:
    length, low, high = space
    code = shown[position : position + length]
    return len(code) == length and all(a <= b <= c for a, b, c in zip(low, code, high, strict=True))


def _characters(raw: Any) -> str:
    """The characters a CMap gives for a code: UTF-16BE (9.10.3); "" for anything else."""
    if not isinstance(raw, bytes) or not raw:
        return ""
    if len(raw) == 1:
        return chr(raw[0])
    try:
        text = raw.decode("utf-16-be")
    except UnicodeDecodeError:
        return ""
    return "" if "\x00" in text or UNREAD in text else text


def cmap(data: bytes) -> tuple[tuple[tuple[int, bytes, bytes], ...], dict[int, str]]:
    """The code spaces and the characters of a CMap (9.7.5.4, 9.10.3)."""
    spaces: list[tuple[int, bytes, bytes]] = []
    known: dict[int, str] = {}
    for word, operands in operations(data):
        if word == b"endcodespacerange":
            for low, high in zip(operands[::2], operands[1::2], strict=False):
                if isinstance(low, bytes) and isinstance(high, bytes) and 0 < len(low) == len(high) <= 4:
                    spaces.append((len(low), low, high))
        elif word == b"endbfchar":
            for code, raw in zip(operands[::2], operands[1::2], strict=False):
                if isinstance(code, bytes) and (text := _characters(raw)):
                    known[int.from_bytes(code, "big")] = text
        elif word == b"endbfrange":
            for low, high, raw in zip(operands[::3], operands[1::3], operands[2::3], strict=False):
                if isinstance(low, bytes) and isinstance(high, bytes):
                    known.update(_range(int.from_bytes(low, "big"), int.from_bytes(high, "big"), raw))
    return tuple(sorted(spaces)), known


def _range(low: int, high: int, raw: Any) -> dict[int, str]:
    if not 0 <= high - low < MAX_RANGE:
        return {}
    if raw == b"\x00\x00":
        # The map of an invisible OCR layer: every code is its own character (measured on the
        # scans of ci/corpus). The code 0 names none.
        return {low + step: chr(step) for step in range(1, high - low + 1) if not 0xD800 <= step <= 0xDFFF}
    if isinstance(raw, list):
        named = zip(range(low, high + 1), raw, strict=False)
        return {code: text for code, one in named if (text := _characters(one))}
    text = _characters(raw)
    if not text:
        return {}
    last = ord(text[-1])
    return {low + step: text[:-1] + chr(last + step) for step in range(high - low + 1) if last + step <= 0x10FFFF}


def _simple_encoding(state: State, font: Mapping[str, Any]) -> dict[int, str]:
    """What the codes of a simple font stand for by its /Encoding (9.6.6); empty when nothing says so.

    An embedded font without an encoding is numbered as its program pleases, and that numbering
    is no statement about characters: it stays unreadable here instead of being guessed.
    """
    from pdfminer.encodingdb import EncodingDB

    base = str(font.get("BaseFont", "")).split("+")[-1]
    if base == PICTURES:
        # Ticks and stars: such a font holds no letter, so there is no value to miss in it.
        return dict.fromkeys(range(256), " ")
    said = state.get(font.get("Encoding"))
    named = said.get("BaseEncoding") if isinstance(said, dict) else said
    listed = state.get(said.get("Differences")) if isinstance(said, dict) else None
    embedded = any(key.startswith("FontFile") for key in state.table(font.get("FontDescriptor")))
    if named not in EncodingDB.encodings and not embedded and base != "Symbol" and font.get("Subtype") != "Type3":
        named = "StandardEncoding"
    known: dict[int, str] = {}
    if named in EncodingDB.encodings:
        known = dict.fromkeys(range(0x20), " ")
        if named == "WinAnsiEncoding":
            # Table D.2, notes 3, 5 and 6: an unused code is a bullet, 173 a hyphen, 160 a space.
            known.update(dict.fromkeys(range(0x21, 0x100), "\u2022") | {0xA0: " ", 0xAD: "-"})
        known.update(EncodingDB.encodings[named])
    known.update(_differences(listed if isinstance(listed, list) else []))
    return known


def _differences(listed: Sequence[Any]) -> dict[int, str]:
    """The /Differences of an encoding; a glyph name that says nothing about a character says so here."""
    from pdfminer.encodingdb import name2unicode

    known: dict[int, str] = {}
    code = 0
    for one in listed:
        if isinstance(one, int):
            code = one
        elif isinstance(one, Name):
            try:
                known[code] = name2unicode(str(one))
            except (KeyError, ValueError):
                known[code] = " " if one == ".notdef" else UNREAD
            code += 1
    return known


def _font(state: State, value: Any) -> Font:
    """One font of a resource dictionary."""
    entry = state.entry(value)
    number = entry.number if entry is not None else 0
    font = state.table(value)
    if not font:
        return Font(number, trouble="is not in the file")
    wide = font.get("Subtype") == "Type0"
    spaces: tuple[tuple[int, bytes, bytes], ...] = ()
    known: dict[int, str] = {}
    source = state.entry(font.get("ToUnicode"))
    if source is not None:
        # A map goes first (9.10.2), and what it leaves out or a map that is broken is not made
        # good by the encoding: that would read a renumbered font as plain text and call it read.
        spaces, known = cmap(source.stream or b"")
        trouble = f"has a ToUnicode map that {'does not unpack' if source.stream is None else 'names no character'}"
    else:
        known = {} if wide else _simple_encoding(state, font)
        trouble = "carries no ToUnicode map and nothing else that names its characters"
    trouble = "" if known else trouble
    if not wide:
        # A simple font has codes of one byte whatever its map says about code spaces (9.4.3).
        return Font(number, (), known, trouble)
    encoding = state.get(font.get("Encoding"))
    written = state.entry(font.get("Encoding"))
    if encoding in IDENTITY:
        spaces = TWO_BYTES
    elif written is not None and written.stream is not None:
        spaces = cmap(written.stream)[0] or spaces
    return Font(number, spaces or TWO_BYTES, known, trouble)


# -- the drawn text ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Drawn:
    """The text of one page or of one form, as it is drawn.

    number   the object the text belongs to: the page, the form or a stream nobody uses
    runs     one string per show operator, in the order of the stream; a code nobody can read
             stands in it as U+FFFD
    trouble  why some of it could not be read, by font number and reason, never by content
    """

    number: int
    runs: tuple[str, ...]
    trouble: tuple[str, ...]


def _drawn(number: int, content: bytes, fonts: Callable[[str], Font | None], states: Callable[[str], Any]) -> Drawn:
    """Walk one content stream; the font is part of the graphics state, so q and Q carry it (8.4)."""
    runs: list[str] = []
    trouble: dict[str, None] = {}
    font: Font | None = None
    saved: list[Font | None] = []
    for word, operands in operations(content):
        if any(isinstance(one, Unended) for one in operands):
            trouble["a string or an array that never ends"] = None
            runs.append(LOST)
        if word == b"q":
            saved.append(font)
        elif word == b"Q":
            font = saved.pop() if saved else font
        elif word == b"Tf" and len(operands) > 1 and isinstance(operands[-2], Name):
            font = fonts(operands[-2]) or Font(0, trouble="is not in the resources")
        elif word == b"gs" and operands and isinstance(operands[-1], Name):
            font = states(operands[-1]) or font
        elif word in SHOWING and operands:
            last = operands[-1]
            shown = b"".join(one for one in (last if isinstance(last, list) else [last]) if isinstance(one, bytes))
            if not shown:
                continue
            run, reason = _shown(font, shown)
            runs.append(run)
            if reason:
                trouble[reason] = None
    return Drawn(number, tuple(runs), tuple(trouble))


def _shown(font: Font | None, shown: bytes) -> tuple[str, str]:
    """What one string shows, one gap for every code nobody can read, and why there is one."""
    if font is None:
        return UNREAD * len(shown), "text without a font"
    if font.trouble:
        return UNREAD * sum(1 for _ in font.codes(shown)), f"font {font.number} {font.trouble}"
    run = font.text(shown)
    return run, f"font {font.number} shows a code its map does not name" if UNREAD in run else ""


def _contents(state: State, page: Mapping[str, Any]) -> tuple[Entry, ...]:
    """The content streams of a page, in their order; an array of them is one stream (7.8.2)."""
    said = page.get("Contents")
    listed = state.get(said)
    parts = listed if isinstance(listed, list) else [said]
    return tuple(entry for part in parts if (entry := state.entry(part)) is not None)


class _Reader:
    """The drawn text of a file over all of its states, each piece read once however many carry it."""

    def __init__(self) -> None:
        # Content to the readings of it, one per set of fonts. Both keys are identities of
        # entries and fonts, so everything they name is kept alive below.
        self.pieces: dict[tuple[int, ...], dict[tuple[int, ...], Drawn]] = {}
        # The same for the pieces whose own resources do not name every font they use.
        self.guessed: dict[tuple[int, ...], dict[tuple[int, ...], Drawn]] = {}
        self.fonts: dict[tuple[int, ...], Font] = {}
        self.used: set[int] = set()
        self.sets: list[Mapping[str, Any]] | None = None
        self.alive: list[Any] = []

    def pages(self, state: State) -> None:
        """Every page and every form of a state."""
        self.alive.extend(state.objects.values())
        self.sets = None
        for entry in state.objects.values():
            value = entry.value
            if not isinstance(value, dict):
                continue
            if "Contents" in value and "Subtype" not in value and value.get("Type") in ("Page", None):
                parts = _contents(state, value)
                self.used.update(id(part) for part in parts)
                self.piece(state, entry.number, parts, state.inherited(value, "Resources"))
            elif entry.stream is not None and ("Resources" in value or value.get("Subtype") == "Form"):
                self.used.add(id(entry))
                self.piece(state, entry.number, (entry,), value.get("Resources"))

    def loose(self, state: State) -> None:
        """Every stream that draws text and belongs to no page and no form of any state."""
        self.sets = None
        for entry in state.objects.values():
            value = entry.value
            if entry.stream is None or id(entry) in self.used or not isinstance(value, dict):
                continue
            if value.keys() & NEVER_CONTENT:
                continue
            if TEXT_OBJECT.search(entry.stream) and FONT_USED.search(entry.stream):
                self.piece(state, entry.number, (entry,), None)

    def tables(self, state: State) -> Iterator[Mapping[str, Any]]:
        """Every set of fonts a state names anywhere: in resources, and in the defaults of a form (12.7.3)."""
        for entry in state.objects.values():
            if not isinstance(entry.value, dict):
                continue
            form = state.table(entry.value.get("AcroForm"))
            for holder in (entry.value.get("Resources"), entry.value.get("DR"), form.get("DR"), entry.value):
                if fonts := state.table(state.table(holder).get("Font")):
                    yield fonts

    def piece(self, state: State, number: int, parts: Sequence[Entry], resources: Any) -> None:
        """One piece with the fonts its resources name, or with every set of fonts that could be meant.

        A stream nobody uses (a page that was taken out and not cleared away) and a form that
        leaves its fonts to the page name fonts nothing around them explains. Then every set
        of fonts of the state that has all the names is tried.
        """
        content = b"\n".join(part.stream for part in parts if part.stream is not None)
        if not SHOWS.search(content):
            return
        names = sorted({_named(match[1]) for match in FONT_USED.finditer(content)})
        own = state.table(state.table(resources).get("Font"))
        graphics = state.table(state.table(resources).get("ExtGState"))
        sets: list[Mapping[str, Any]] = [own]
        pieces = self.pieces
        if not own.keys() >= set(names):
            pieces = self.guessed
            self.sets = list(self.tables(state)) if self.sets is None else self.sets
            sets = [one for one in self.sets if one.keys() >= set(names)] or sets
        held = pieces.setdefault(tuple(id(part) for part in parts), {})
        for fonts in sets:
            named = {name: self.font(state, fonts[name]) for name in names if name in fonts}
            key = tuple(id(font) for font in named.values())
            if key in held or len(held) >= MAX_TABLES:
                continue

            def by_state(name: str) -> Font | None:
                said = state.get(state.table(graphics.get(name)).get("Font"))
                return self.font(state, said[0]) if isinstance(said, list) and said else None

            held[key] = _drawn(number, content, named.get, by_state)

    def font(self, state: State, value: Any) -> Font:
        """One font, parsed once per set of objects it is written in."""
        entry = state.entry(value)
        if entry is None or not isinstance(entry.value, dict):
            self.alive.append(made := _font(state, value))
            return made
        parts = [entry, *(state.entry(entry.value.get(key)) for key in ("ToUnicode", "Encoding", "FontDescriptor"))]
        key = tuple(id(part) for part in parts)
        if key not in self.fonts:
            self.fonts[key] = _font(state, value)
        return self.fonts[key]

    def drawn(self) -> tuple[Drawn, ...]:
        """Every piece. Of the sets of fonts tried on one that names none, those that read it whole count."""
        out = [one for held in self.pieces.values() for one in held.values()]
        for held in self.guessed.values():
            whole = [one for one in held.values() if not one.trouble]
            out.extend(whole or held.values())
        return tuple(out)


def read(data: bytes, unpacked: Mapping[int, bytes], spans: Iterable[tuple[int, int, int, int]]) -> tuple[Drawn, ...]:
    """The drawn text of a file, over every state a save has left in it.

    unpacked   the streams that inflate, by the number the shared reader of proof.py gives them
    spans      where every stream stands: number, keyword, begin, end (stream_spans of proof.py)
    """
    entries = list(_entries(data, unpacked, list(spans)))
    reader = _Reader()
    for state in _states(data, entries):
        reader.pages(state)
    for state in _states(data, entries):
        reader.loose(state)
    return reader.drawn()


def _states(data: bytes, entries: Sequence[tuple[int, Entry]]) -> Iterator[State]:
    """The document after every save: one state per %%EOF that has something new in front of it."""
    state = State()
    position = 0
    for end in [*(match.start() for match in re.finditer(END_OF_FILE, data)), len(data)]:
        fresh = position
        while position < len(entries) and entries[position][0] < end:
            entry = entries[position][1]
            state.objects[entry.number] = entry
            position += 1
        if position > fresh:
            yield state


# -- looking for a value ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Look:
    """Where a value is drawn.

    number  the object whose text carries it, or None
    torn    it is whole only once the strings of the piece are put together
    blind   why nobody can say that it is not there: the trouble of every piece with a place
            the value fits into when a gap may be any glyph; empty once it was found
    """

    number: int | None = None
    torn: bool = False
    blind: tuple[str, ...] = ()


def compact(text: str) -> str:
    """A text without white space and invisible characters, ligatures taken apart.

    A jump of the pen is no character: a value drawn as two strings, or one letter at a time,
    carries nothing between them, and a value with a space in it may be drawn without one.
    """
    kept = (char for char in unicodedata.normalize("NFKC", text) if not char.isspace())
    return "".join(char for char in kept if unicodedata.category(char) != "Cf")


def look(pieces: Iterable[Drawn], value: str) -> Look:
    """Where the value is drawn, or where a gap keeps this reader from saying that it is not."""
    wanted = compact(value)
    if not wanted:
        return Look()
    blind: dict[str, None] = {}
    for piece in pieces:
        text = compact("".join(piece.runs))
        if wanted in text:
            return Look(piece.number, torn=not any(wanted in compact(run) for run in piece.runs))
        if _fits(text, wanted):
            blind.update(dict.fromkeys(f"object {piece.number}: {reason}" for reason in piece.trouble))
    return Look(blind=tuple(blind))


def _fits(text: str, wanted: str) -> bool:
    """Whether the value fits a place of the text when a gap stands for up to three characters.

    One bit per beginning of the value that ends at this place of the text (shift and, Baeza-Yates
    and Gonnet), so a page costs one step per character however many gaps it has.
    """
    if UNREAD not in text:
        return False
    masks: dict[str, int] = {}
    for index, char in enumerate(wanted):
        masks[char] = masks.get(char, 0) | 1 << index
    full = (1 << len(wanted)) - 1
    done = 1 << len(wanted) - 1
    live = 0
    for char in text:
        if char == UNREAD:
            for _ in range(GLYPH_CHARACTERS):
                live |= (live << 1 | 1) & full
        else:
            live = (live << 1 | 1) & masks.get(char, 0)
        if live & done:
            return True
    return False
