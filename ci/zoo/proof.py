"""The proof channels of the leak zoo: how a file shows which class it carries (plan 04-07).

Word writes other rsid values, another docId and new timestamps on every save, so
byte equality is no proof of a class (patterns 2 and 4 of 04-RESEARCH.md). The
proof is: the marker of the class is findable through exactly the channel that
class names in ci/zoo/classes.json, and the same channel finds nothing in the
counterpart of the same build. This module is the one place that knows how to
look; which class looks how stands in the table and nowhere else. There is no
list of classes in this file, and none may ever be added: probe() reads the
channels, the slots and the building tool out of the entry it is handed.

    probe(proof, blob)      every channel of one entry of the table against one file
    CHANNELS                the channels by name, as the table spells them
    images(blob, members)   the image objects of a file, without rendering a page
    revisions(blob)         how many %%EOF a file carries, byte wise
    unpacked_pieces(blob)   the raw bytes and every stream that inflates, bounded; the one
                            reader of the raw stream channel and of the revision channel
    raw_hit(blob, marker)   the search itself, with the second pass of pitfall 3

No PDF library of its own and no renderer. The raw stream pass is a byte walk
with zlib and no structure analysis at all: it has to understand nothing, which
is why it still finds a marker in a file no parser accepts. For a value those
bytes do not show it then reads what the pages draw, glyph numbers turned back
into characters over the ToUnicode map of the font (ci/zoo/glyphs.py, by bytes as
well and without a cross reference table), and where a font does not say what
its numbers mean and the value could stand there it refuses. Everything
structural comes from pypdf, text additionally from pdfminer.six (plan 04-01),
and nothing here ever touches the binding of libqpdf or the engine that will do
the redaction: the binding is the same libqpdf that qpdf is, and a class read
with the library that wrote it proves only that the library can read itself
(pitfall 1, T-04-19). tests/test_zoo_independence.py names both by name and
holds that as a gate over this file, so this one may stay free of their names
and the check of the plan can be a plain search.

Two rules of the research stand in the code, not in a comment:

    pitfall 1   an entry whose building tool is qpdf and whose only channel is
                the raw stream pass is refused. The verdict then is a refusal
                and never "no class", because an answer nobody may believe is
                worse than no answer.
    pitfall 3   every channel searches a second time with all marks <...> taken
                out of the piece it looks at. A marker Word tore into runs is
                then reported as a hit with the flag split_runs instead of
                falling silently through.

A foreign file is read, never run. Every member name is held against zip slip,
the depth of embedded containers is bounded, and the unpacked size is bounded by
the limits of the intake (T-04-18); tesseract runs as a subprocess in its own
process group with a time limit, and a timeout kills the whole group (the
pattern of ci/convert_corpus.py). A missing tesseract is a refusal, never a
quiet "no marker": a channel that cannot run must not look like a clean file.
The same holds for a language the engine cannot load: tesseract reads on with
the languages that are left and ends with exit 0, so ocr() asks every language
alone before it reads and refuses with the name of the one that is gone.

No finding and no flag ever carries a marker value: a result names the slot, the
channel and the place, so the log of a public job stays free of canary values
(T-04-04, pitfall 11), exactly as ci/zoo/check_manifest.py holds it.
"""

import base64
import contextlib
import functools
import importlib.util
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
import zlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from fnmatch import fnmatch
from io import BytesIO
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any, Final

__all__ = [
    "CHANNELS",
    "ChannelResult",
    "Image",
    "ProbeResult",
    "catalog_dests",
    "channel_label",
    "first_revision",
    "images",
    "libqpdf_echo_only",
    "name_tree_dests",
    "normalise",
    "page_label_prefixes",
    "probe",
    "raw_hit",
    "revisions",
]

MIB: Final = 1024 * 1024
# Embedded containers (an xlsx in a docx, a zip in a zip). The intake never opens a nested
# archive at all (ZIP_MAX_DEPTH 0); a proof channel has to, because the chart cache of Z12
# hides its second marker exactly there, so this depth is the bound of the zoo and not of
# the product.
MAX_DEPTH: Final = 3
# The size limits are the ones of pii_redaction_backend/intake/limits.py, written out here
# because no module of this folder may import the product (T-04-19). The test holds the two
# numbers equal by reading that file's source.
MAX_MEMBER_BYTES: Final = 64 * MIB
MAX_TOTAL_BYTES: Final = 256 * MIB
MAX_ENTRIES: Final = 10_000
# One decompressed stream of a PDF and one embedded image, as the intake bounds them.
MAX_STREAM_BYTES: Final = 64 * MIB
MAX_IMAGE_PIXELS: Final = 100_000_000

# The parts an ODF package keeps its text, its styles and its metadata in.
ODF_PARTS: Final = ("content.xml", "styles.xml", "meta.xml")
# What a channel may say about the tool that built the file (pitfall 1); the binding of libqpdf is never used here.
LIBQPDF_TOOLS: Final = ("qpdf",)
# The one channel that a libqpdf built file could answer out of its own writing.
LIBQPDF_ECHO: Final = frozenset({"pdf_raw_stream"})

TESSERACT: Final = "tesseract"
OCR_LANGUAGES: Final = "deu+eng"
OCR_TIMEOUT_S: Final = 120.0
# The side of the blank picture on which every language is asked alone before a reading.
OCR_BLANK_SIDE: Final = 32
# The unsharp match of the leak checker (pitfall 9): the spike found 81 of 88 with an exact one.
FUZZY_MIN: Final = 88.0
# What a writer may put between the letters of a marker without changing what a reader sees.
INVISIBLE: Final = "".join(chr(code) for code in (0xAD, 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0xA0, 0x202F, 0x2007))

MARK: Final = re.compile(rb"<[^>]*>")
OBJECT: Final = re.compile(rb"(\d+)\s+0\s+obj\b")
NUMBER: Final = re.compile(rb"/%s\s+(\d+)")
EOF: Final = b"%%EOF"
# How far back from the word "stream" the dictionary of its object may begin.
DICTIONARY_LOOKBACK: Final = 65536
# The number unpacked_pieces() gives the raw bytes of a piece, which are no stream.
RAW_PIECE: Final = -1
# What a checked unpacking says about a stream it did not read to its end.
LIMIT_REACHED: Final = "limit"
ENDS_EARLY: Final = "short"
# The filters of ISO 32000-1, 7.4 that hold pixels and never text: the picture channel reads
# those, a byte search cannot, so a stream packed this way is known by its name and is never
# a refusal (measured 23.12.2026 on 23 real files: 31 DCTDecode and 5 CCITTFaxDecode streams
# in 14 of them; a refusal would void most real scans). The short names are the ones of
# inline images (8.9.7), accepted because refusing them would cost more than they do.
IMAGE_FILTERS: Final = frozenset({"DCTDecode", "DCT", "JPXDecode", "CCITTFaxDecode", "CCF", "JBIG2Decode"})
# The PDF white space of 7.2.3, for the two filters that carry text as digits.
PDF_WHITESPACE: Final = b"\x00\t\n\x0c\r "
# What LZW starts with (7.4.4): nine bit codes, 256 clears the table, 257 is the end.
LZW_WIDTH: Final = 9
LZW_CLEAR: Final = 256
LZW_END: Final = 257
LZW_LIMIT: Final = 12


# -- what a probe answers ------------------------------------------------------------------


@dataclass(frozen=True)
class ChannelResult:
    """What one channel of an entry answered when it was asked for every slot it names.

    label     the name of the channel (channel_label): kind, plus :revision or @dpi
    kind      the channel as the table spells it
    slots     the slots the table promises through this channel
    found     the ones it found, on its own and whatever another channel found
    missing   the ones it did not
    where     slot to "<channel>:<place>" for this channel alone
    flags     the flags of this channel alone
    refused   why this channel gave no verdict
    """

    label: str
    kind: str
    slots: tuple[str, ...]
    found: frozenset[str]
    missing: frozenset[str]
    where: dict[str, str]
    flags: frozenset[str]
    refused: tuple[str, ...]

    @property
    def proved(self) -> bool:
        """Whether this channel carries everything the table promises through it."""
        return not self.missing and not self.refused


@dataclass(frozen=True)
class ProbeResult:
    """What every channel of one entry found in one file.

    found     the slots at least one channel found, by name
    where     slot to "<channel>:<place>" of the first channel that found it
    flags     split_runs, decrypted, extractor_mismatch, fuzzy
    missing   the slots some channel names and did not find
    refused   why a channel or the whole entry gave no verdict at all
    channels  the answer of every channel for itself, in the order of the entry

    found and missing are two questions and no longer two halves. A slot one channel
    found and another one missed stands in both: it is in the file, and the class is
    not proved, because a class is proved only when every channel finds every slot it
    names. Until 22.12.2026 a later channel was asked only for what an earlier one had
    missed, and a channel that found nothing stayed unseen behind the one that did
    (measured on the file of P2 and on four frozen or rebuilt classes).
    """

    found: frozenset[str]
    where: dict[str, str]
    flags: frozenset[str]
    missing: frozenset[str]
    refused: tuple[str, ...]
    channels: tuple[ChannelResult, ...] = ()

    @property
    def proved(self) -> bool:
        """Every channel found every slot it names, and nothing refused."""
        return not self.missing and not self.refused

    @property
    def mute(self) -> dict[str, tuple[str, ...]]:
        """The channels that miss a slot they name: label to those slots, never a value."""
        return {one.label: tuple(sorted(one.missing)) for one in self.channels if one.missing}


@dataclass
class Finding:
    """What one channel brings back; the places carry no marker, only slot names."""

    where: dict[str, str] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)
    refused: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Image:
    """One image object of a file: where it stood, what it is, and its bytes."""

    name: str
    kind: str
    data: bytes


# -- the search itself ---------------------------------------------------------------------


def forms(marker: str) -> tuple[bytes, ...]:
    """Every byte shape a marker can take in a container or in a PDF object."""
    plain = marker.encode()
    return (
        plain,
        marker.encode("utf-16-be"),
        marker.encode("utf-16-le"),
        plain.hex().encode(),
        plain.hex().upper().encode(),
    )


def raw_hit(blob: bytes, marker: str) -> tuple[bool, bool]:
    """(found, only after the marks were taken out): the second pass is pitfall 3."""
    shapes = forms(marker)
    if any(shape in blob for shape in shapes):
        return True, False
    stripped = MARK.sub(b"", blob)
    if any(shape in stripped for shape in shapes):
        return True, True
    return False, False


def normalise(text: str) -> str:
    """Upper case without diacritics, without the invisible characters and without spaces."""
    folded = unicodedata.normalize("NFKD", text)
    kept = (char for char in folded if not unicodedata.combining(char) and char not in INVISIBLE)
    return "".join(kept).upper().replace(" ", "").replace("\n", "").replace("\r", "").replace("\t", "")


def fuzzy_hit(text: str, marker: str) -> bool:
    """Whether the marker stands in the text up to one or two unreadable glyphs."""
    from rapidfuzz import fuzz

    flat = normalise(text)
    if not flat:
        return False
    target = normalise(marker)
    if target in flat:
        return True
    return fuzz.partial_ratio(target, flat) >= FUZZY_MIN


def _note(finding: Finding, slot: str, channel: str, place: str, split: bool) -> None:
    """Write one hit into a finding; within a channel the first place a slot stands at is kept."""
    finding.where.setdefault(slot, f"{channel}:{place}")
    if split:
        finding.flags.add("split_runs")


# -- the containers ----------------------------------------------------------------------


def unsafe_name(name: str) -> bool:
    """Whether a member name would leave its package (zip slip, the rule of the intake)."""
    if name.startswith(("/", "\\")) or "\\" in name:
        return True
    if len(name) > 1 and name[1] == ":":
        return True
    return ".." in PurePosixPath(name).parts


@dataclass
class Budget:
    """What one container walk may still read, over all of its levels."""

    bytes_left: int = MAX_TOTAL_BYTES


def _members(
    blob: bytes,
    wanted: Sequence[str],
    patterns: Sequence[str],
    depth: int,
    prefix: str,
    budget: Budget,
    finding: Finding,
    *,
    everything: bool = False,
) -> Iterator[tuple[str, bytes]]:
    """The members of one package, bounded in number, in size and in depth."""
    if depth > MAX_DEPTH:
        finding.refused.append(f"depth over the limit at {prefix or 'the package'}")
        return
    try:
        archive = zipfile.ZipFile(BytesIO(blob))
    except (zipfile.BadZipFile, OSError, ValueError):
        finding.refused.append(f"{prefix or 'the file'} is no package")
        return
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ENTRIES:
            finding.refused.append("too many members")
            return
        for info in infos:
            if unsafe_name(info.filename):
                finding.refused.append(f"unsafe member name in {prefix or 'the package'}")
                continue
            if info.is_dir():
                continue
            nested = any(fnmatch(info.filename, pattern) for pattern in patterns)
            if not (everything or nested or info.filename in wanted):
                continue
            data = _read(archive, info, prefix, budget, finding)
            if data is None:
                continue
            place = f"{prefix}{info.filename}"
            if nested:
                yield from _members(data, wanted, patterns, depth + 1, f"{place}!", budget, finding, everything=True)
            if everything or info.filename in wanted:
                yield place, data


def _read(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, prefix: str, budget: Budget, finding: Finding
) -> bytes | None:
    """One member, refused when it is over a size limit or when its header lies about it."""
    if info.file_size > MAX_MEMBER_BYTES:
        finding.refused.append(f"member over the size limit in {prefix or 'the package'}")
        return None
    if info.file_size > budget.bytes_left:
        finding.refused.append("unpacked size over the limit")
        return None
    try:
        with archive.open(info) as member:
            data = member.read(MAX_MEMBER_BYTES + 1)
    except (zipfile.BadZipFile, OSError, ValueError, RuntimeError):
        finding.refused.append(f"member cannot be read in {prefix or 'the package'}")
        return None
    if len(data) > MAX_MEMBER_BYTES:
        finding.refused.append(f"member over the size limit in {prefix or 'the package'}")
        return None
    budget.bytes_left -= len(data)
    return data


def _search_members(
    blob: bytes,
    wanted: Sequence[str],
    patterns: Sequence[str],
    markers: Mapping[str, str],
    channel: str,
) -> Finding:
    """The raw search in the named members of a package, recursively into the named containers."""
    finding = Finding()
    for place, data in _members(blob, wanted, patterns, 0, "", Budget(), finding):
        for slot, value in markers.items():
            if slot in finding.where:
                continue
            hit, split = raw_hit(data, value)
            if hit:
                _note(finding, slot, channel, place, split)
    return finding


def zip_member_raw(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """Raw search in the named ZIP parts, recursively into the named embedded containers."""
    return _search_members(
        blob, tuple(spec.get("members", ())), tuple(spec.get("recursive_into", ())), markers, "zip_member_raw"
    )


def odf_content_raw(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """Raw search in content.xml, styles.xml and meta.xml, whichever of them the entry names."""
    wanted = tuple(dict.fromkeys((*ODF_PARTS, *spec.get("members", ()))))
    return _search_members(blob, wanted, (), markers, "odf_content_raw")


# -- the PDF byte walk ---------------------------------------------------------------------


def stream_spans(data: bytes) -> Iterator[tuple[int, int, int, int]]:
    """Every stream of a PDF as (number, keyword, begin, end), understanding nothing.

    keyword is where the word "stream" stands, so a caller can look at the dictionary in
    front of it. A stream that begins and never ends comes back with end -1, once and
    last: the walk cannot go on behind it, and a caller that has to answer for the whole
    piece needs to know that it could not.
    """
    position = 0
    number = 0
    while True:
        start = data.find(b"stream", position)
        if start < 0:
            return
        begin = start + len(b"stream")
        if data[begin : begin + 2] == b"\r\n":
            begin += 2
        elif data[begin : begin + 1] in (b"\n", b"\r"):
            begin += 1
        end = data.find(b"endstream", begin)
        if end < 0:
            yield number, start, begin, -1
            return
        yield number, start, begin, end
        number += 1
        position = end + len(b"endstream")


def streams(data: bytes) -> Iterator[tuple[int, bytes]]:
    """Every stream payload of a PDF, in the order of the file, understanding nothing."""
    for number, _, begin, end in stream_spans(data):
        if end >= 0:
            yield number, data[begin:end]


def inflate_checked(payload: bytes) -> tuple[bytes | None, str]:
    """A deflated stream, bounded, and what was wrong with it.

    (None, "") when the bytes are not deflated at all. Otherwise the unpacked bytes and
    one of three words: "" for a stream that was read to its end, LIMIT_REACHED for one
    that was cut at MAX_STREAM_BYTES, ENDS_EARLY for one whose data stops before the
    packer said it would. The bytes are returned in every case; whether a cut or a short
    stream is a reason to refuse belongs to the channel that asked.
    """
    for window in (15, -15):
        unpacker = zlib.decompressobj(window)
        try:
            out = unpacker.decompress(payload, MAX_STREAM_BYTES)
        except zlib.error:
            continue
        if not out:
            continue
        if unpacker.eof:
            return out, ""
        return out, LIMIT_REACHED if unpacker.unconsumed_tail else ENDS_EARLY
    return None, ""


def inflate(payload: bytes) -> bytes | None:
    """A deflated stream, bounded; None when the bytes are not deflated at all."""
    return inflate_checked(payload)[0]


def flate_checked(payload: bytes, parms: Mapping[str, Any]) -> tuple[bytes | None, str]:
    """FlateDecode as one declared step of a chain; the parameters carry nothing an inflation needs.

    Not inflate_checked: that is the blind pass, and it skips an unpacking that comes out
    empty because almost any short byte pair inflates to nothing. A stream that DECLARES
    the deflate filter and unpacks to a complete empty stream is simply empty (LibreOffice
    writes such placeholders), not a stream that failed.
    """
    del parms
    for window in (15, -15):
        unpacker = zlib.decompressobj(window)
        try:
            out = unpacker.decompress(payload, MAX_STREAM_BYTES)
        except zlib.error:
            continue
        if unpacker.eof:
            return out, ""
        if not out:
            continue
        return out, LIMIT_REACHED if unpacker.unconsumed_tail else ENDS_EARLY
    return None, ""


def _digits(payload: bytes, end: bytes) -> tuple[bytes, str]:
    """The digits of a filter that carries text as characters, up to its end marker."""
    cut = payload.find(end)
    return (payload[:cut], "") if cut >= 0 else (payload, ENDS_EARLY)


def ascii_hex_checked(payload: bytes, parms: Mapping[str, Any]) -> tuple[bytes | None, str]:
    """ASCIIHexDecode (7.4.2): pairs of digits, white space anywhere, > is the end."""
    del parms
    digits, wrong = _digits(payload, b">")
    flat = bytes(char for char in digits if char not in PDF_WHITESPACE)
    try:
        out = bytes.fromhex((flat + b"0" * (len(flat) % 2)).decode("ascii"))
    except (UnicodeDecodeError, ValueError):
        return None, ""
    return (out[:MAX_STREAM_BYTES], LIMIT_REACHED) if len(out) > MAX_STREAM_BYTES else (out, wrong)


def ascii85_checked(payload: bytes, parms: Mapping[str, Any]) -> tuple[bytes | None, str]:
    """ASCII85Decode (7.4.3): groups of five, z for four zeros, ~> is the end."""
    del parms
    flat = bytes(char for char in payload if char not in PDF_WHITESPACE)
    digits, wrong = _digits(flat, b"~>")
    try:
        out = base64.a85decode(digits[2:] if digits.startswith(b"<~") else digits)
    except ValueError:
        return None, ""
    return (out[:MAX_STREAM_BYTES], LIMIT_REACHED) if len(out) > MAX_STREAM_BYTES else (out, wrong)


def run_length_checked(payload: bytes, parms: Mapping[str, Any]) -> tuple[bytes | None, str]:
    """RunLengthDecode (7.4.5): a length byte, then a literal run or one byte repeated; 128 is the end."""
    del parms
    out = bytearray()
    place = 0
    while place < len(payload):
        length = payload[place]
        place += 1
        if length == 128:
            return bytes(out), ""
        if length < 128:
            piece = payload[place : place + length + 1]
            place += length + 1
            out += piece
            if len(piece) < length + 1:
                return bytes(out), ENDS_EARLY
        else:
            if place >= len(payload):
                return bytes(out), ENDS_EARLY
            out += payload[place : place + 1] * (257 - length)
            place += 1
        if len(out) > MAX_STREAM_BYTES:
            return bytes(out[:MAX_STREAM_BYTES]), LIMIT_REACHED
    return bytes(out), ENDS_EARLY


def lzw_checked(payload: bytes, parms: Mapping[str, Any]) -> tuple[bytes | None, str]:
    """LZWDecode (7.4.4): nine to twelve bit codes, the table one entry behind the packer.

    The width grows when the table reaches 2^width - EarlyChange entries: one entry early
    with the default 1, on time with 0 (the encoder of the test suite is held against
    pypdf for the default, and the offset between the two is pinned there).
    """
    early = parms.get("EarlyChange", 1)
    early = early if isinstance(early, int) else 1
    table: dict[int, bytes] = {number: bytes([number]) for number in range(256)}
    next_code = LZW_END + 1
    width = LZW_WIDTH
    out = bytearray()
    previous: bytes | None = None
    held = 0
    bits = 0
    for byte in payload:
        held = held << 8 | byte
        bits += 8
        while bits >= width:
            bits -= width
            code = (held >> bits) & ((1 << width) - 1)
            if code == LZW_CLEAR:
                table = {number: bytes([number]) for number in range(256)}
                next_code = LZW_END + 1
                width = LZW_WIDTH
                previous = None
                continue
            if code == LZW_END:
                return bytes(out), ""
            if previous is None:
                entry = table.get(code)
                if entry is None:
                    return (bytes(out), ENDS_EARLY) if out else (None, "")
            else:
                known = table.get(code)
                if known is not None:
                    entry = known
                elif code == next_code:
                    entry = previous + previous[:1]
                else:
                    return (bytes(out), ENDS_EARLY) if out else (None, "")
                table[next_code] = previous + entry[:1]
                next_code += 1
                if next_code == (1 << width) - early and width < LZW_LIMIT:
                    width += 1
            out += entry
            previous = entry
            if len(out) > MAX_STREAM_BYTES:
                return bytes(out[:MAX_STREAM_BYTES]), LIMIT_REACHED
    return (bytes(out), ENDS_EARLY) if out else (None, "")


def _paeth(left: int, up: int, corner: int) -> int:
    """The nearest of the three neighbours (RFC 2083, 6.6), ties in the written order."""
    spread = left + up - corner
    best = min((abs(spread - one), index, one) for index, one in enumerate((left, up, corner)))
    return best[2]


def unpredicted(data: bytes, parms: Mapping[str, Any]) -> bytes | None:
    """The bytes with the predictor of the parameters taken off; None where nobody here can.

    Predictor 2 is the horizontal differencing of TIFF, 10 to 15 are the PNG row filters
    (the number only says which family, the tag of every row decides). A sample width
    other than eight bits, an unknown predictor and rows that do not add up are a None,
    which the caller turns into a refusal: predicted bytes search as noise, and a search
    over noise would call a file clean that nobody read.
    """
    predictor = parms.get("Predictor", 1)
    if not isinstance(predictor, int) or predictor == 1:
        return data if predictor == 1 else None
    columns = parms.get("Columns", 1)
    colors = parms.get("Colors", 1)
    depth = parms.get("BitsPerComponent", 8)
    if not all(isinstance(one, int) and one > 0 for one in (columns, colors, depth)) or depth != 8:
        return None
    stride = columns * colors
    if predictor == 2:
        rows = [bytearray(data[place : place + stride]) for place in range(0, len(data), stride)]
        for row in rows:
            for place in range(colors, len(row)):
                row[place] = (row[place] + row[place - colors]) % 256
        return b"".join(bytes(row) for row in rows)
    if not 10 <= predictor <= 15 or len(data) % (stride + 1):
        return None
    previous = bytearray(stride)
    out = bytearray()
    for begin in range(0, len(data), stride + 1):
        tag = data[begin]
        row = bytearray(data[begin + 1 : begin + 1 + stride])
        if tag > 4:
            return None
        for place in range(len(row)):
            left = row[place - colors] if place >= colors else 0
            up = previous[place]
            corner = previous[place - colors] if place >= colors else 0
            if tag == 1:
                row[place] = (row[place] + left) % 256
            elif tag == 2:
                row[place] = (row[place] + up) % 256
            elif tag == 3:
                row[place] = (row[place] + (left + up) // 2) % 256
            elif tag == 4:
                row[place] = (row[place] + _paeth(left, up, corner)) % 256
        out += row
        previous = row
    return bytes(out)


# The text filters of 7.4 this reader can take off, under their names and the short forms of
# inline images (8.9.7). Anything outside this table and IMAGE_FILTERS, a Crypt filter
# included, is a filter nobody here can take off: a named refusal, never a quiet pass.
UNPACKERS: Final[dict[str, Callable[[bytes, Mapping[str, Any]], tuple[bytes | None, str]]]] = {
    "FlateDecode": flate_checked,
    "Fl": flate_checked,
    "LZWDecode": lzw_checked,
    "LZW": lzw_checked,
    "ASCIIHexDecode": ascii_hex_checked,
    "AHx": ascii_hex_checked,
    "ASCII85Decode": ascii85_checked,
    "A85": ascii85_checked,
    "RunLengthDecode": run_length_checked,
    "RL": run_length_checked,
}

# What declared_filters() says about a stream whose filters hold pixels.
PICTURE: Final = "picture"


def stream_table(data: bytes, keyword: int) -> dict[str, Any] | None:
    """The dictionary in front of a stream; None where the keyword is no stream at all.

    Read from the bytes between the last "obj" and the word "stream", bounded by the
    lookback. A keyword that no closed dictionary precedes is a chance hit of the word
    inside packed bytes, and the walk treats it as it always has: it tries to inflate
    and owes nobody an answer about filters.
    """
    head = data[max(0, keyword - DICTIONARY_LOOKBACK) : keyword]
    if not head.rstrip().endswith(b">>"):
        return None
    value = glyphs()._value(head[max(0, head.rfind(b"obj")) :][3:])
    return value if isinstance(value, dict) else {}


def _referenced(data: bytes, number: int) -> Mapping[str, Any] | None:
    """The newest table written under this object number, found by its bytes; None where none is.

    The same statement glyphs.py rests on: every "n g obj" is found without a cross
    reference table, and the newest object of a number wins. Decode parameters of a real
    scanner stand behind such a reference (measured 23.12.2026 on the public corpus), so
    a walk that could not follow one would refuse real, healthy files.
    """
    found: Mapping[str, Any] | None = None
    for match in re.finditer(rb"(?<!\d)" + str(number).encode() + rb"\s+\d+\s+obj\b", data):
        end = data.find(b"endobj", match.end())
        value = glyphs()._value(data[match.end() : end if end > 0 else len(data)])
        if isinstance(value, dict):
            found = value
    return found


def declared_filters(table: Mapping[str, Any] | None, data: bytes) -> tuple[list[str], list[Mapping[str, Any]], str]:
    """What the dictionary of a stream declares: the chain, its parameters, and a verdict.

    The verdict is "" for a chain this reader can take off (an empty one included),
    PICTURE for a stream whose filter holds pixels, and otherwise the sentence of a
    refusal: a filter nobody here can take off, or one that stands behind a reference.
    Decode parameters behind a reference are followed over the bytes (_referenced),
    because real scanners write them that way.
    """
    if not table:
        return [], [], ""
    said = table.get("Filter")
    if said is None:
        return [], [], ""
    names = said if isinstance(said, list) else [said]
    if not all(isinstance(one, str) for one in names):
        return [], [], "names its filters behind a reference this reader cannot follow"
    if any(one in IMAGE_FILTERS for one in names):
        return [], [], PICTURE
    unknown = [one for one in names if one not in UNPACKERS]
    if unknown:
        return [], [], f"names the filter {unknown[0]} nobody here can take off"
    said_parms = table.get("DecodeParms", table.get("DP"))
    raw = said_parms if isinstance(said_parms, list) else [said_parms] * len(names)
    parms: list[Mapping[str, Any]] = []
    for one in raw[: len(names)] + [None] * (len(names) - len(raw)):
        if one is not None and not isinstance(one, dict):
            one = _referenced(data, one.number) if isinstance(one, glyphs().Ref) else None
            if one is None:
                return [], [], "names decode parameters this reader cannot read"
        parms.append(one or {})
    return [str(one) for one in names], parms, ""


def decode_checked(
    payload: bytes, chain: Sequence[str], parms: Sequence[Mapping[str, Any]]
) -> tuple[bytes | None, str]:
    """A declared chain taken off in its order, each step bounded, the predictors included.

    (None, "") where a step did not decode at all; otherwise the bytes and "" for a chain
    read to its end, LIMIT_REACHED for one cut at MAX_STREAM_BYTES, ENDS_EARLY for one
    whose data stops before its packer said it would.
    """
    out = payload
    worst = ""
    for name, parm in zip(chain, parms, strict=True):
        step, wrong = UNPACKERS[name](out, parm)
        if step is None:
            return None, ""
        if wrong == LIMIT_REACHED:
            return step, LIMIT_REACHED
        if parm.get("Predictor", 1) != 1:
            plain = unpredicted(step, parm)
            if plain is None:
                return None, ""
            step = plain
        worst = worst or wrong
        out = step
    return out, worst


def _said_of(chain: Sequence[str]) -> str:
    """The sentence of a declared chain that did not unpack, the old wording for plain deflate."""
    if list(chain) == ["FlateDecode"]:
        return "says it is deflated and does not unpack to its end"
    return f"says it is packed as {'+'.join(chain)} and does not unpack to its end"


def unpacked_pieces(data: bytes, problems: list[tuple[int, str]] | None = None) -> list[tuple[int, bytes]]:
    """The raw bytes of a piece and every stream of it that unpacks, each with its number.

    The raw bytes come first and carry RAW_PIECE instead of a number.

    This is the one reader both the raw stream channel and the revision channel search
    through, so neither can unpack more weakly than the other: the same byte walk, the
    same bound per stream, the same filters of 7.4 (quick 261223-kxs). A stream that
    declares a chain is read through it, predictors taken off; one that declares nothing
    is tried as deflate, which is what the walk has always done. problems collects what
    the reader could not look into, by stream number and never by content: a declared
    chain that does not unpack to its end, a stream cut at the limit, one that never ends
    inside the piece, and a filter nobody here can take off. A stream whose filter holds
    pixels is no problem and no piece: the picture channel reads those, a byte search
    cannot (IMAGE_FILTERS). A caller that hands no list gets the pieces and nothing else.
    """
    pieces: list[tuple[int, bytes]] = [(RAW_PIECE, data)]
    for number, keyword, begin, end in stream_spans(data):
        if end < 0:
            if problems is not None:
                problems.append((number, "begins and does not end"))
            break
        payload = data[begin:end]
        chain, parms, word = declared_filters(stream_table(data, keyword), data)
        if word == PICTURE:
            continue
        if word:
            if problems is not None:
                problems.append((number, word))
            continue
        if not chain:
            out, wrong = inflate_checked(payload)
            if out is not None:
                pieces.append((number, out))
            if problems is not None and wrong == LIMIT_REACHED:
                problems.append((number, f"is larger than the limit of {MAX_STREAM_BYTES} bytes"))
            continue
        out, wrong = decode_checked(payload, chain, parms)
        if out is not None:
            pieces.append((number, out))
        if problems is None:
            continue
        if wrong == LIMIT_REACHED:
            problems.append((number, f"is larger than the limit of {MAX_STREAM_BYTES} bytes"))
        elif out is None or wrong == ENDS_EARLY:
            problems.append((number, _said_of(chain)))
    return pieces


def decrypted(blob: bytes) -> bytes | None:
    """The same file with an empty user password taken off, written out by pypdf."""
    from pypdf import PdfReader, PdfWriter

    try:
        reader = PdfReader(BytesIO(blob))
        if reader.is_encrypted and not reader.decrypt(""):
            return None
        out = BytesIO()
        PdfWriter(clone_from=reader).write(out)
    except Exception:  # a prepared file may break the parser in any way
        return None
    return out.getvalue()


def pdf_raw_stream(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """Unpack every stream through the shared reader; search the bytes, then the text they draw.

    A stream the reader could not look into is a refusal with its number, never a quiet
    "nothing found" (quick 261223-kxs): a verdict over a file is only worth something when
    all of the file was read. A picture is not such a stream; the reader knows the image
    filters by name and leaves them to the picture channel.
    """
    finding = Finding()
    data = blob
    if b"/Encrypt" in blob:
        plain = decrypted(blob)
        if plain is None:
            finding.refused.append("decryption with an empty user password failed")
            if spec.get("decrypt"):
                return finding
        else:
            data = plain
            finding.flags.add("decrypted")
    problems: list[tuple[int, str]] = []
    for number, piece in unpacked_pieces(data, problems):
        place = "raw" if number == RAW_PIECE else f"stream {number}"
        for slot, value in markers.items():
            if slot in finding.where:
                continue
            hit, split = raw_hit(piece, value)
            if hit:
                _note(finding, slot, "pdf_raw_stream", place, split)
    _search_drawn(finding, data, markers)
    finding.refused.extend(f"stream {number} {what}" for number, what in problems)
    return finding


@functools.cache
def glyphs() -> ModuleType:
    """ci/zoo/glyphs.py beside this file: what a page draws, read out of its bytes."""
    path = Path(__file__).resolve().parent / "glyphs.py"
    spec = importlib.util.spec_from_file_location("ci_zoo_glyphs", path)
    if spec is None or spec.loader is None:
        msg = "ci/zoo/glyphs.py cannot be loaded"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=8)
def drawn_text(data: bytes) -> tuple[Any, ...]:
    """The drawn text of a file with its glyph numbers turned back into characters."""
    return glyphs().read(data, dict(unpacked_pieces(data)[1:]), stream_spans(data))


def _search_drawn(
    finding: Finding,
    data: bytes,
    markers: Mapping[str, str],
    channel: str = "pdf_raw_stream",
    place: str = "",
    said: str = "",
) -> None:
    """Search what the pages draw for every value the bytes themselves did not show.

    A value that fits a place whose codes nobody can read is a refusal: this channel can then
    say neither that it is there nor that it is not. The revision channel reads one piece of
    the file through the same pass (quick 261223-kxs) and hands its own channel name, the
    revision in front of the place, and the words of its refusals.
    """
    for slot, value in markers.items():
        if slot in finding.where:
            continue
        seen = glyphs().look(drawn_text(data), value)
        if seen.number is not None:
            _note(finding, slot, channel, f"{place}drawn text of object {seen.number}", seen.torn)
        for reason in seen.blind:
            if (words := f"{said}drawn text of {reason}") not in finding.refused:
                finding.refused.append(words)


# -- what pypdf reads out of the structure ---------------------------------------------------


# The parent chain of a structure element: /P points back at the element above and /Pg at its
# page, so a walk that followed them would read the whole tree a second time from the top. This
# is the default of _strings() and not a rule of the function, because /P is at the same time the
# one key a page label prefix stands under (page_label_prefixes below hands an empty skip).
PARENT_KEYS: Final = ("/P", "/Pg")


def _strings(
    node: Any, keys: tuple[str, ...], seen: set[int], depth: int = 0, skip: tuple[str, ...] = PARENT_KEYS
) -> Iterator[str]:
    """Every string under one of the keys, anywhere in the tree, the skipped keys left out."""
    if depth > 64:
        return
    if hasattr(node, "get_object"):
        node = node.get_object()
    if id(node) in seen:
        return
    seen.add(id(node))
    if isinstance(node, dict):
        for key, value in node.items():
            if key in skip:
                continue
            if key in keys and isinstance(value, str):
                yield value
            else:
                yield from _strings(value, keys, seen, depth + 1, skip)
    elif isinstance(node, list):
        for item in node:
            yield from _strings(item, keys, seen, depth + 1, skip)


def page_label_prefixes(blob: bytes) -> list[str]:
    """The label prefixes that stand as a string in the /PageLabels number tree of the file.

    This is the declared form and the only one that says what the class Z03
    claims, namely that the prefix is written in the file. reader.page_labels is
    deliberately not asked here: that is the computed replacement of the library,
    which pypdf also hands out for a file whose catalog carries no /PageLabels at
    all (measured on 19.12.2026: '1' for a file without one). The two differ by
    the page number pypdf appends, so only exact equality separates them, and the
    prefix gate of ci/zoo/build_ci.py counts the hits of this reading alone.

    Fail closed like structure_texts(): a reader that breaks on a prepared file
    yields an empty list, never a guess.
    """
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(blob))
        if reader.is_encrypted:
            reader.decrypt("")
        labels = _get(reader.trailer["/Root"], "/PageLabels")
    except Exception:  # a prepared file may break the parser in any way
        return []
    if labels is None:
        return []
    try:
        return list(_strings(labels, ("/P",), set(), skip=()))
    except Exception:  # a prepared number tree may be anything at all
        return []


def outline_titles(outlines: Any) -> list[str]:
    """The /Title of every item of a document outline (ISO 32000-1, 12.3.3).

    The items of a level are a linked list over /Next and the children of an item begin at its
    /First, so the walk is a loop with a stack: a recursion would end at the first long
    chapter list. Nothing else of an item is followed. /Dest, /A and /SE lead out of the
    outline, into the pages and the structure tree, and what stands there is no bookmark. Every
    item is visited once, so a ring ends the walk, and there is no count that cuts it off.
    """
    titles: list[str] = []
    seen: set[int] = set()
    waiting = [outlines]
    while waiting:
        item = waiting.pop()
        if item is None or id(item) in seen:
            continue
        seen.add(id(item))
        title = _get(item, "/Title")
        if isinstance(title, (str, bytes)):
            titles.append(title if isinstance(title, str) else title.decode("latin-1"))
        waiting += [_get(item, "/Next"), _get(item, "/First")]
    return titles


def _catalog(blob: bytes) -> Any:
    """The catalog of the file as pypdf reads it; None where no reader gets that far."""
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(blob))
        if reader.is_encrypted:
            reader.decrypt("")
        return reader.trailer["/Root"]
    except Exception:  # a prepared file may break the parser in any way
        return None


def catalog_dests(blob: bytes) -> list[str]:
    """The keys of the catalog /Dests dictionary (PDF 1.1, 12.3.2.3), the declared form.

    This is what LibreOffice, Chromium and reportlab write (measured 23.12.2026, note of
    Z04), and the form the class of the catalog destinations claims; the gate of its
    builder counts the hits of this reading alone. Fail closed like structure_texts().
    """
    said = _get(_catalog(blob), "/Dests")
    if not isinstance(said, dict):
        return []
    try:
        return [str(name) for name in said]
    except Exception:  # a prepared dictionary may be anything at all
        return []


def name_tree_dests(blob: bytes) -> list[str]:
    """The name strings of the /Names /Dests tree (PDF 1.2, 7.9.6), the declared form.

    reader.named_destinations is deliberately not asked here: pypdf reads the catalog
    /Dests dictionary INSTEAD of the tree as soon as a file carries both (measured
    23.12.2026), so a value in the tree of such a file would be silent. The tree is
    walked like the outline: every node once, so a ring ends the walk.
    """
    found: list[str] = []
    seen: set[int] = set()
    waiting = [_get(_get(_catalog(blob), "/Names"), "/Dests")]
    while waiting:
        node = waiting.pop()
        if not isinstance(node, dict) or id(node) in seen:
            continue
        seen.add(id(node))
        names = _get(node, "/Names")
        if isinstance(names, list):
            for name in names[::2]:
                with contextlib.suppress(Exception):
                    found.append(name if isinstance(name, str) else bytes(name).decode("latin-1"))
        kids = _get(node, "/Kids")
        for kid in kids if isinstance(kids, list) else []:
            waiting.append(kid.get_object() if hasattr(kid, "get_object") else kid)
    return found


def structure_texts(blob: bytes) -> dict[str, list[str]]:
    """What the five targets of the structure channel read, by target name."""
    from pypdf import PdfReader

    out: dict[str, list[str]] = {"struct_alt": [], "struct_text": [], "page_labels": [], "names_dests": []}
    out["outlines"] = []
    try:
        reader = PdfReader(BytesIO(blob))
        if reader.is_encrypted:
            reader.decrypt("")
        root = reader.trailer["/Root"]
    except Exception:  # a prepared file may break the parser in any way
        return out
    tree = _get(root, "/StructTreeRoot")
    if tree is not None:
        out["struct_alt"] = list(_strings(tree, ("/Alt",), set()))
        out["struct_text"] = list(_strings(tree, ("/ActualText", "/T", "/E"), set()))
    # Two readings, and their order is the statement: first the declared prefixes, the strings
    # that really stand in the /PageLabels number tree of this file, then the computed form of
    # pypdf, which the library hands out for a file without any /PageLabels as well. Only the
    # declared reading proves what the class Z03 says, so the prefix gate of ci/zoo/build_ci.py
    # counts page_label_prefixes() and never this joined target; the computed form stays here
    # because a prepared file may put the marker into either of them.
    out["page_labels"] = page_label_prefixes(blob)
    with contextlib.suppress(Exception):
        out["page_labels"].extend(str(label) for label in reader.page_labels)
    # Three readings, the two declared forms first: the name tree (Acrobat, Z04) and the
    # catalog /Dests dictionary (LibreOffice, the class of the catalog destinations), each
    # read for itself, because pypdf's named_destinations reads the dictionary INSTEAD of
    # the tree as soon as a file carries both (measured 23.12.2026): a value in the tree
    # of such a file was silent until quick 261223-kxs. The library's view stays behind
    # them for the same reason as with page_labels.
    out["names_dests"] = name_tree_dests(blob) + catalog_dests(blob)
    with contextlib.suppress(Exception):
        out["names_dests"].extend(str(name) for name in reader.named_destinations)
    out["outlines"] = outline_titles(_get(root, "/Outlines"))
    return out


def _get(root: Any, key: str) -> Any:
    try:
        value = root.get(key)
    except Exception:  # a prepared catalog may refuse every access
        return None
    return value.get_object() if hasattr(value, "get_object") else value


def pdf_structure(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """pypdf: the structure tree and its alternative texts, page labels, the name tree, the outline.

    The outline is a target of its own and no part of struct_text: the catalog names the two
    under different keys (ISO 32000-1, Table 28), a file may carry either without the other,
    and 12.3.3 calls the outline a table of contents that displays the structure of the
    document. Word writes a heading there and nowhere in its structure tree (Z01, measured
    22.12.2026), so a hit says which of the two carried it.

    The target page_labels carries two readings, the declared prefixes of the
    number tree first and the computed form of pypdf behind them, so a hit in
    this channel alone does not say which of the two the marker stood in. The
    prefix gate of the builder asks page_label_prefixes() for that. The target
    names_dests carries three the same way: the declared name tree, the declared
    catalog /Dests dictionary, and the library's view; the gate of the catalog
    class asks catalog_dests() alone (quick 261223-kxs).
    """
    finding = Finding()
    texts = structure_texts(blob)
    targets = tuple(spec.get("targets") or texts)
    for target in targets:
        if target not in texts:
            finding.refused.append(f"unknown structure target {target}")
            continue
        joined = "\u0000".join(texts[target])
        for slot, value in markers.items():
            if slot in finding.where:
                continue
            hit, split = raw_hit(joined.encode(errors="replace"), value)
            if hit:
                _note(finding, slot, "pdf_structure", target, split)
    return finding


# -- what the two extractors read ---------------------------------------------------------


@functools.lru_cache(maxsize=8)
def page_texts(blob: bytes) -> tuple[tuple[str, str], ...]:
    """The page text of pypdf and of pdfminer.six, each for itself, each with its name."""
    out: list[tuple[str, str]] = []
    for name, reader in (("pypdf", _pypdf_text), ("pdfminer", _pdfminer_text)):
        text = reader(blob)
        if text is not None:
            out.append((name, text))
    return tuple(out)


def _pypdf_text(blob: bytes) -> str | None:
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(blob))
        if reader.is_encrypted:
            reader.decrypt("")
        return "\n".join(page.extract_text() for page in reader.pages)
    except Exception:  # a prepared file may break the parser in any way
        return None


def _pdfminer_text(blob: bytes) -> str | None:
    from pdfminer.high_level import extract_text

    try:
        return extract_text(BytesIO(blob), password="")
    except Exception:  # a prepared file may break the parser in any way
        return None


def pdf_text_two(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """pypdf and pdfminer.six each for itself; one hit is a hit, a difference is reported."""
    finding = Finding()
    texts = page_texts(blob)
    if not texts:
        finding.refused.append("neither pypdf nor pdfminer could read the file")
        return finding
    fuzzy = bool(spec.get("fuzzy"))
    for slot, value in markers.items():
        exact = {name for name, text in texts if value in text}
        loose = {name for name, text in texts if fuzzy and fuzzy_hit(text, value)} if fuzzy else set()
        readers = exact or loose
        if not readers:
            continue
        _note(finding, slot, "pdf_text_two", "+".join(sorted(readers)), split=False)
        if not exact and loose:
            finding.flags.add("fuzzy")
        if len(readers) == 1 and len(texts) > 1:
            finding.flags.add("extractor_mismatch")
    return finding


# -- the revisions of a file ------------------------------------------------------------


def revisions(blob: bytes) -> int:
    """How many %%EOF the file carries: one per saved state, byte wise and nothing else."""
    return blob.count(EOF)


def first_revision(blob: bytes) -> bytes:
    """The state of the file up to and including its first %%EOF."""
    cut = blob.find(EOF)
    return blob if cut < 0 else blob[: cut + len(EOF)]


def pdf_revisions(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """Count the %%EOF and search the state up to the first one, or what was appended to it.

    Still without any parser: the file is cut at its first %%EOF, byte wise, and the piece
    that was asked for is searched raw, in every stream of it that unpacks, and in the
    text its pages draw. The second half is what the channel lacked until 22.12.2026 (a
    tool that rewrites a document deflates its streams while it does; measured: Acrobat,
    on the first signature). The third came with quick 261223-kxs: a first revision as
    Word and LibreOffice really write it draws its text as glyph numbers of a subset, and
    a value of it went through this channel without a hit and without a refusal (measured,
    MESSUNGEN.md of that task) while the raw stream channel read it over the ToUnicode
    map. The same reader reads here, on the first revision alone, which is a whole file
    by construction: what it cannot explain is a refusal where the value could stand,
    never a quiet miss. The appended part is deliberately NOT read this way: an
    incremental update names objects of the old state by design (its fonts above all),
    so a drawn reading of that piece alone would refuse nearly every real update
    (measured on the zoo's own incremental fixture); what the appended part draws is
    read by the raw stream channel over the whole file, where those fonts are.

    The place says where in the revision the value stood. "first" and "second" alone are a
    hit in the raw bytes, exactly as before; "first stream 3" is a hit in the unpacked
    stream 3, counted over the whole file as the raw stream channel counts it; "first
    drawn text of object 5" is a hit in what that object draws. The first word of a place
    is therefore always the revision.

    A stream of the piece this channel could not look into is a refusal with its number,
    never a quiet "nothing found": the verdict over a revision is only worth something
    when all of the revision was read.
    """
    finding = Finding()
    if revisions(blob) < 2:
        finding.refused.append("the file carries no second revision")
        return finding
    first = first_revision(blob)
    wanted = str(spec.get("revision", "first"))
    piece = first if wanted == "first" else blob[len(first) :]
    # The appended part counts its streams on from the ones in front of it.
    offset = 0 if wanted == "first" else sum(1 for _ in streams(first))
    problems: list[tuple[int, str]] = []
    for number, part in unpacked_pieces(piece, problems):
        where = wanted if number == RAW_PIECE else f"{wanted} stream {number + offset}"
        for slot, value in markers.items():
            if slot in finding.where:
                continue
            hit, split = raw_hit(part, value)
            if hit:
                _note(finding, slot, "pdf_revisions", where, split)
    if wanted == "first":
        _search_drawn(finding, piece, markers, "pdf_revisions", f"{wanted} ", f"the {wanted} revision: ")
    finding.refused.extend(f"the {wanted} revision: stream {number + offset} {what}" for number, what in problems)
    return finding


# -- the images and the second pair of eyes on them ----------------------------------------


def png(width: int, height: int, raster: bytes, channels: int) -> bytes:
    """A PNG from raw rows, standard library only: no image library is needed to carry pixels."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    stride = width * channels
    rows = b"".join(b"\x00" + raster[row * stride : (row + 1) * stride] for row in range(height))
    colour = {1: 0, 3: 2}[channels]
    header = struct.pack(">IIBBBBB", width, height, 8, colour, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def images(blob: bytes, members: Sequence[str] | None, finding: Finding | None = None) -> list[Image]:
    """Every image object of a file: named ZIP members, or the image XObjects of a PDF.

    A caller that hands in a finding gets the refusals of the container walk as
    well, so a member left behind for its size or its name never looks like a
    file without any image at all.
    """
    report = Finding() if finding is None else finding
    if members:
        out: list[Image] = []
        for place, data in _members(blob, tuple(members), (), 0, "", Budget(), report):
            kind = _picture_kind(data)
            if kind == "unknown":
                report.refused.append(f"{place} is no picture this channel knows")
                continue
            out.append(Image(place, kind, data))
        return out
    return _pdf_images(blob)


def _picture_kind(data: bytes) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    return "unknown"


def _pdf_images(blob: bytes) -> list[Image]:
    """Image XObjects pulled straight out of the bytes, without rendering a single page."""
    out: list[Image] = []
    for match in OBJECT.finditer(blob):
        end = blob.find(b"endobj", match.end())
        body = blob[match.end() : end if end > 0 else len(blob)]
        if b"/Image" not in body:
            continue
        payloads = list(streams(body))
        if not payloads:
            continue
        payload = payloads[0][1]
        name = f"object {match.group(1).decode()}"
        if b"/DCTDecode" in body:
            out.append(Image(name, "jpg", payload))
            continue
        if b"/FlateDecode" not in body:
            continue
        picture = _raster_png(body, payload)
        if picture is not None:
            out.append(Image(name, "png", picture))
    return out


def _raster_png(body: bytes, payload: bytes) -> bytes | None:
    """A deflated raster as a PNG; None when the numbers of the object do not add up."""
    width = _number(body, b"Width")
    height = _number(body, b"Height")
    if not width or not height or width * height > MAX_IMAGE_PIXELS:
        return None
    if _number(body, b"BitsPerComponent") != 8:
        return None
    raster = inflate(payload)
    if raster is None:
        return None
    channels = 3 if b"/DeviceRGB" in body else 1
    if len(raster) != width * height * channels:
        return None
    return png(width, height, raster, channels)


def _number(body: bytes, key: bytes) -> int:
    match = re.search(rb"/" + key + rb"\s+(\d+)", body)
    return int(match.group(1)) if match else 0


def engine(argv: Sequence[str]) -> tuple[str, bytes]:
    """One call of tesseract in its own process group and with a time limit: ok, timeout or exit <code>, and stdout."""
    process = subprocess.Popen(  # noqa: S603 - a fixed command, the path comes from this module
        list(argv),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        out, _ = process.communicate(timeout=OCR_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        kill_group(process.pid)
        process.wait()
        return "timeout", b""
    finally:
        kill_group(process.pid)
    return ("ok" if process.returncode == 0 else f"exit {process.returncode}"), out


def unloadable_languages(folder: Path) -> list[str]:
    """Why the engine cannot read with every language of OCR_LANGUAGES, language by language; empty when it can.

    Tesseract ends with exit 0 as long as ONE language of "-l a+b" loads, and reads
    with what is left: the language that failed is a line on stderr and nothing
    else (measured 23.12.2026 with 5.4.0; in 5.5.0 src/ccmain/tessedit.cpp,
    init_tesseract, goes on after "Failed loading language" and returns -1 only
    when no language loaded at all). "--list-langs" is no answer either: it names
    every *.traineddata it sees, an empty or a truncated file included. The one
    call whose exit code says that a language is gone is a call with that
    language alone, so every language is asked alone here, on a blank picture.
    """
    blank = folder / "blank.png"
    blank.write_bytes(png(OCR_BLANK_SIDE, OCR_BLANK_SIDE, b"\xff" * (OCR_BLANK_SIDE * OCR_BLANK_SIDE), 1))
    lost: list[str] = []
    for language in OCR_LANGUAGES.split("+"):
        word, _ = engine([TESSERACT, str(blank), "stdout", "-l", language])
        if word != "ok":
            lost.append(f"cannot load the language {language} ({word} when asked for it alone)")
    return lost


def ocr(image: Image, dpi: int, refused: list[str] | None = None) -> str | None:
    """Tesseract on one image; None means no reading, and the reason goes into refused.

    This is the one place that starts the engine to read, so the rule stands here
    and no caller gets a text past it: a language of OCR_LANGUAGES the engine
    cannot load is no reading at all. A text read with half the languages looks
    like any other text, and "read, nothing found" from half an engine is how a
    leak in a picture would pass (finding 1 of the MRC step, plan 04-14).
    """
    reasons: list[str] = []
    text: str | None = None
    if shutil.which(TESSERACT) is None:
        reasons.append(f"{TESSERACT} is not available, so this channel gives no verdict")
    else:
        with tempfile.TemporaryDirectory(prefix="zoo-ocr-") as folder:
            lost = unloadable_languages(Path(folder))
            if lost:
                reasons.append(f"{TESSERACT} {', '.join(lost)}, so this channel gives no verdict")
            else:
                path = Path(folder) / f"image.{image.kind}"
                path.write_bytes(image.data)
                word, out = engine([TESSERACT, str(path), "stdout", "-l", OCR_LANGUAGES, "--dpi", str(dpi)])
                if word == "ok":
                    text = out.decode(errors="replace")
                else:
                    reasons.append(f"{TESSERACT} read nothing from {image.name}")
    if refused is not None:
        refused.extend(reason for reason in reasons if reason not in refused)
    return text


def kill_group(pgid: int) -> None:
    """Whatever tesseract left in its group goes with it (the pattern of ci/convert_corpus.py)."""
    if sys.platform == "win32":
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def embedded_image_ocr(spec: Mapping[str, Any], blob: bytes, markers: Mapping[str, str]) -> Finding:
    """Pull the image object out of the file and let tesseract read it; no page is rendered."""
    finding = Finding()
    found = images(blob, spec.get("members"), finding)
    if not found:
        finding.refused.append("no image to read in this file")
        return finding
    dpi = int(spec.get("dpi", 300))
    for image in found:
        # Why a picture got no reading (no engine, a language it cannot load, a call that
        # failed) is said by ocr() itself, once per reason and not once per picture.
        text = ocr(image, dpi, finding.refused)
        if text is None:
            continue
        for slot, value in markers.items():
            if slot in finding.where:
                continue
            if value in text or fuzzy_hit(text, value):
                _note(finding, slot, "embedded_image_ocr", image.name, split=False)
    return finding


Channel = Callable[[Mapping[str, Any], bytes, Mapping[str, str]], Finding]

CHANNELS: Final[dict[str, Channel]] = {
    "embedded_image_ocr": embedded_image_ocr,
    "odf_content_raw": odf_content_raw,
    "pdf_raw_stream": pdf_raw_stream,
    "pdf_revisions": pdf_revisions,
    "pdf_structure": pdf_structure,
    "pdf_text_two": pdf_text_two,
    "zip_member_raw": zip_member_raw,
}


# -- one entry of the table against one file --------------------------------------------


def channel_label(channel: Mapping[str, Any]) -> str:
    """The name of one channel of an entry: its kind, plus what tells two of one kind apart.

    "pdf_revisions:first", "embedded_image_ocr@300", "pdf_raw_stream". An entry may name the
    same kind twice (two resolutions of the picture channel), and a result that is kept per
    channel needs a name for each.
    """
    label = str(channel.get("kind"))
    if "revision" in channel:
        label += f":{channel['revision']}"
    if "dpi" in channel:
        label += f"@{channel['dpi']}"
    return label


def libqpdf_echo_only(entry: Mapping[str, Any]) -> bool:
    """Whether an entry would prove its class out of the writing of libqpdf alone (pitfall 1)."""
    tool = str(entry.get("tool") or "").lower()
    if not any(name in tool for name in LIBQPDF_TOOLS):
        return False
    kinds = {str(channel.get("kind")) for channel in entry.get("proof") or ()}
    return bool(kinds) and kinds <= LIBQPDF_ECHO


def contract_refusals(entry: Mapping[str, Any]) -> list[str]:
    """Why an entry gets no verdict at all: an unknown channel or a proof nobody may believe."""
    refusals: list[str] = []
    channels = entry.get("proof") or ()
    markers = entry.get("markers") or {}
    if not channels:
        refusals.append("the entry names no channel")
    for channel in channels:
        kind = str(channel.get("kind"))
        if kind not in CHANNELS:
            refusals.append(f"unknown channel {kind}")
        for slot in channel.get("slots") or ():
            if slot not in markers:
                refusals.append(f"the channel {kind} names the slot {slot}, and the entry carries no marker for it")
    if libqpdf_echo_only(entry):
        refusals.append("the only channel is the raw stream pass of a libqpdf built file")
    return refusals


def probe(proof: Mapping[str, Any], blob: bytes) -> ProbeResult:
    """Every channel of one entry of ci/zoo/classes.json against one file.

    ``proof`` is the entry, not one channel of it: a channel names its slots only,
    while the marker values, the building tool and the whole list of channels stand
    in the entry, and the rule of pitfall 1 can only be judged on the whole list.

    Every channel is asked for every slot it names and answers for itself
    (ProbeResult.channels). The class table says so in its own words, "the slots each
    of them has to find", and a second channel that only fills the gaps of the first
    is no second opinion: it is the first one's excuse.
    """
    promised = frozenset(slot for channel in proof.get("proof") or () for slot in channel.get("slots") or ())
    refusals = contract_refusals(proof)
    if refusals:
        return ProbeResult(frozenset(), {}, frozenset(), promised, tuple(refusals))
    markers: Mapping[str, str] = proof.get("markers") or {}
    where: dict[str, str] = {}
    flags: set[str] = set()
    answers: list[ChannelResult] = []
    for channel in proof["proof"]:
        slots: tuple[str, ...] = tuple(channel.get("slots") or ())
        # Every channel is asked for every slot it names, whatever an earlier one found.
        finding = CHANNELS[str(channel["kind"])](channel, blob, {slot: markers[slot] for slot in slots})
        answers.append(
            ChannelResult(
                channel_label(channel),
                str(channel["kind"]),
                slots,
                frozenset(finding.where),
                frozenset(slots) - frozenset(finding.where),
                dict(finding.where),
                frozenset(finding.flags),
                tuple(finding.refused),
            )
        )
        where.update({slot: place for slot, place in finding.where.items() if slot not in where})
        flags |= finding.flags
        refusals.extend(finding.refused)
    found = frozenset(where)
    missing = (promised - found) | frozenset(slot for one in answers for slot in one.missing)
    return ProbeResult(found, where, frozenset(flags), missing, tuple(refusals), tuple(answers))
