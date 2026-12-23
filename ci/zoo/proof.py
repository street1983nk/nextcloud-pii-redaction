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
    "channel_label",
    "first_revision",
    "images",
    "libqpdf_echo_only",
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
# The filter name the byte walk looks for in the dictionary of a stream, and how far back
# from the word "stream" that dictionary may begin.
DEFLATE: Final = b"/FlateDecode"
DICTIONARY_LOOKBACK: Final = 4096
# The number unpacked_pieces() gives the raw bytes of a piece, which are no stream.
RAW_PIECE: Final = -1
# What inflate_checked() says about a stream it did not read to its end.
LIMIT_REACHED: Final = "limit"
ENDS_EARLY: Final = "short"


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


def says_deflate(data: bytes, keyword: int) -> bool:
    """Whether the dictionary in front of a stream names the deflate filter.

    Read from the bytes between the last "obj" and the word "stream", bounded and without
    a parser. It decides one thing only: whether a stream that did not unpack is a stream
    that should have (a refusal for the channel that needs it) or one that was never
    deflated (an image, an uncompressed stream), which the raw bytes cover already.
    """
    head = data[max(0, keyword - DICTIONARY_LOOKBACK) : keyword]
    return DEFLATE in head[max(0, head.rfind(b"obj")) :]


def unpacked_pieces(data: bytes, problems: list[tuple[int, str]] | None = None) -> list[tuple[int, bytes]]:
    """The raw bytes of a piece and every stream of it that inflates, each with its number.

    The raw bytes come first and carry RAW_PIECE instead of a number.

    This is the one reader both the raw stream channel and the revision channel search
    through, so neither can unpack more weakly than the other: the same byte walk, the
    same bound per stream. problems collects what the reader could not look into, by
    stream number and never by content: a stream that names the deflate filter and does
    not unpack to its end, one that was cut at the limit, and one that never ends inside
    the piece. A caller that hands no list gets the pieces and nothing else, which is
    what the raw stream channel has always done.
    """
    pieces: list[tuple[int, bytes]] = [(RAW_PIECE, data)]
    for number, keyword, begin, end in stream_spans(data):
        if end < 0:
            if problems is not None:
                problems.append((number, "begins and does not end"))
            break
        out, wrong = inflate_checked(data[begin:end])
        if out is not None:
            pieces.append((number, out))
        if problems is None:
            continue
        if wrong == LIMIT_REACHED:
            problems.append((number, f"is larger than the limit of {MAX_STREAM_BYTES} bytes"))
        elif says_deflate(data, keyword) and (out is None or wrong == ENDS_EARLY):
            problems.append((number, "says it is deflated and does not unpack to its end"))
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
    """Unpack every stream with zlib, object streams included; search the bytes, then the text they draw."""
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
    for number, piece in unpacked_pieces(data):
        place = "raw" if number == RAW_PIECE else f"stream {number}"
        for slot, value in markers.items():
            if slot in finding.where:
                continue
            hit, split = raw_hit(piece, value)
            if hit:
                _note(finding, slot, "pdf_raw_stream", place, split)
    _search_drawn(finding, data, markers)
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


def _search_drawn(finding: Finding, data: bytes, markers: Mapping[str, str]) -> None:
    """Search what the pages draw for every value the bytes themselves did not show.

    A value that fits a place whose codes nobody can read is a refusal: this channel can then
    say neither that it is there nor that it is not.
    """
    for slot, value in markers.items():
        if slot in finding.where:
            continue
        seen = glyphs().look(drawn_text(data), value)
        if seen.number is not None:
            _note(finding, slot, "pdf_raw_stream", f"drawn text of object {seen.number}", seen.torn)
        for reason in seen.blind:
            if (words := f"drawn text of {reason}") not in finding.refused:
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
    try:
        out["names_dests"] = [str(name) for name in reader.named_destinations]
    except Exception:  # the name tree of a prepared file may be anything
        out["names_dests"] = []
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
    prefix gate of the builder asks page_label_prefixes() for that.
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
    that was asked for is searched raw and in every stream of it that inflates. The second
    half is what the channel lacked until 22.12.2026. A tool that rewrites a document
    deflates its streams while it does (measured: Acrobat, on the first signature), so an
    old state that stands in front of an appended part is as a rule a packed one, and a
    search over raw bytes alone reported such a file as carrying nothing.

    The place says where in the revision the value stood. "first" and "second" alone are a
    hit in the raw bytes, exactly as before; "first stream 3" is a hit in the unpacked
    stream 3, counted over the whole file as the raw stream channel counts it. The first
    word of a place is therefore always the revision.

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
