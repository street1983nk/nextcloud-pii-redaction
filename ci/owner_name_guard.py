"""The guard over the full name of the owner: no tracked file carries it (plan 04-41).

Word had written the name of the Office account into the author fields of ten frozen files
of the leak zoo, and this repository is public. The owner decided on 25.12.2026 (B1) that
the name leaves the current tree and that the history stays as it is. This guard holds the
first half in every run of python.yml, without carrying what it looks for: beside it lies
ci/owner_name_guard.json with a salt and salted digests of the name forms.

The digests are no secret and are not meant as one. Whoever has the salt and a dictionary
finds the name, and the history carries it in the clear anyway (AR-04-09). What they avoid
is a copy of the name in the very file that keeps it out.

    forms       full             the display name Office writes into author fields
                short            its first two words
                short_reversed   the same two words the other way round
                first_last       its first and its last word, and last_first the other way
    words       runs of letters after NFKD, without combining marks and invisible
                characters, case folded; every other character separates
    match       a window of words whose joined digest is a digest of the file. The two
                byte prefixes of the word digests only spare the full digest where no
                word of the window could belong to a form.

Every file is looked at in several views, because a name hides behind an encoding as easily
as behind a container: the raw bytes as UTF-8, Latin-1 and UTF-16 in both orders and both
alignments; markup without its tags and with its references resolved; every member of a ZIP
package, nested ones included, and of a tar archive; what a gzip holds; PDF streams, literals
and hex strings; Base64 runs; the text chunks of a PNG. The path of a file is read as well. A
container that does not open is a finding and never a file stepped over, and so are an archive
nobody here can open (bzip2, xz, 7z, rar, zstd), a file attached to a PDF, and bytes of a ZIP
package that stand in no member its directory names.

The one exception was decided by the owner on 25.12.2026 (C1): the short form in the
SPDX-FileCopyrightText line of the eleven files of COPYRIGHT_FILES, exactly once per file.
A file of that list without its line is a finding too, so the list cannot go stale.

What the guard does not see, and says so: the name written without a separator (as in an
account name), a name torn apart by the kerning of a PDF page or drawn with
glyph numbers, PDF filters other than Flate, pixels, and words escaped in JSON or a URL.

A finding names the file, the view, the kind of form and the line, never a text. Where the
path itself carries a form, it names the number of the file in the scan instead. The name
itself is read from a file outside this tree only, named by PII_OWNER_NAME_FILE. There is no
variable that carries the name, because variables end up in process lists and logs.

    python ci/owner_name_guard.py scan <root>        every tracked file, exit 1 on a finding
    python ci/owner_name_guard.py scan-stdin         text from standard input, the same rules
    python ci/owner_name_guard.py digests --out F    write the digest file out of the name file
"""

import argparse
import base64
import binascii
import functools
import hmac
import html
import io
import itertools
import json
import os
import re
import secrets
import subprocess
import sys
import tarfile
import unicodedata
import warnings
import zipfile
import zlib
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any, Final, NamedTuple

__all__ = [
    "COPYRIGHT_FILES",
    "Digests",
    "Finding",
    "OwnerNameError",
    "OwnerNameRefusal",
    "digests_of",
    "load_digests",
    "names_from_environment",
    "plain_findings",
    "scan_files",
]

REPO_ROOT: Final = Path(__file__).resolve().parents[1]
DIGEST_FILE: Final = Path(__file__).resolve().with_suffix(".json")
NAME_FILE_VAR: Final = "PII_OWNER_NAME_FILE"
REQUIRED_VAR: Final = "PII_OWNER_NAME_REQUIRED"

FULL: Final = "full"
SHORT: Final = "short"
REVERSED: Final = "short_reversed"
FIRST_LAST: Final = "first_last"
LAST_FIRST: Final = "last_first"
KINDS: Final = (FULL, SHORT, REVERSED, FIRST_LAST, LAST_FIRST)
# No form, but a container nobody could look into; and a copyright line that is not there.
UNREADABLE: Final = "unreadable"
NO_LINE: Final = "no_copyright_line"

# The copyright lines the owner set on purpose (C1, 25.12.2026), one line per file. A new
# line of that kind is a visible diff here and never a wider pattern.
COPYRIGHT_FILES: Final = (
    "php/css/admin.css",
    "php/css/files.css",
    "php/css/review.css",
    "php/src/ReviewPlaceholder.vue",
    "php/src/admin.ts",
    "php/src/hintWords.ts",
    "php/src/init.ts",
    "php/src/review.ts",
    "php/src/shims-vue.d.ts",
    "php/src/startToast.ts",
    "php/vite.config.ts",
)
PATH_VIEW: Final = "path"
# The views of the text of a file itself, whose lines are the lines of the file.
RAW_VIEWS: Final = ("utf-8", "latin-1", "markup", "markup-separated")
COPYRIGHT_LINE: Final = re.compile(r"^[\s/*#<!\-]*SPDX-FileCopyrightText:\s*\d{4}\s+(?P<holder>[^\n]*?)[\s*/\->]*$")

MIB: Final = 1024 * 1024
MAX_DEPTH: Final = 4
MAX_MEMBER_BYTES: Final = 64 * MIB
MAX_TOTAL_BYTES: Final = 256 * MIB
MAX_MEMBERS: Final = 10_000
MIN_BASE64: Final = 64

# From this size on the unpacked pieces of a container lose their long runs of one byte.
LONG_BYTES: Final = 64 * 1024
REPEATED: Final = re.compile(rb"(.)\1{8,}", re.S)

HEX_64: Final = re.compile(r"[0-9a-f]{64}")
HEX_4: Final = re.compile(r"[0-9a-f]{4}")
WORD: Final = re.compile(r"[^\W\d_]+")
ASCII_WORD: Final = re.compile(r"[a-z]+")
TAG: Final = re.compile(r"<[^>]*>")
# What a reader does not see: combining marks after NFKD, and invisible format characters.
MARKS: Final = re.compile(
    "["
    + "".join(
        re.escape(chr(code))
        for code in (*range(0x80, 0x10000), *range(0xE0000, 0xE0080))
        if unicodedata.category(chr(code)) in ("Mn", "Me", "Cf")
    )
    + "]+"
)
ZIP_HEAD: Final = b"PK\x03\x04"
PDF_HEAD: Final = b"%PDF-"
PNG_HEAD: Final = b"\x89PNG\r\n\x1a\n"
GZIP_HEAD: Final = b"\x1f\x8b\x08"
# The end of the directory of a ZIP package, its size, and how far from the end it may stand.
ZIP_END: Final = b"PK\x05\x06"
ZIP_END_BYTES: Final = 22
ZIP_TAIL_BYTES: Final = ZIP_END_BYTES + 0xFFFF
# Archives the standard library does not open or nobody needs here: bzip2, xz, 7z, rar, zstd.
CLOSED_HEADS: Final = (b"BZh", b"\xfd7zXZ\x00", b"7z\xbc\xaf\x27\x1c", b"Rar!\x1a\x07", b"\x28\xb5\x2f\xfd")
PDF_STREAM: Final = re.compile(rb"(?<!end)stream\r?\n")
PDF_FLATE: Final = re.compile(rb"/(?:FlateDecode|Fl)\b")
PDF_LITERAL: Final = re.compile(rb"\(((?:\\.|[^\\()]|\((?:\\.|[^\\()])*\))*)\)", re.S)
PDF_HEX: Final = re.compile(rb"<([0-9A-Fa-f\s]{4,})>")
PDF_ESCAPE: Final = re.compile(rb"\\([0-7]{1,3}|\r\n|.)", re.S)
PDF_ESCAPES: Final = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f", b"\n": b"", b"\r\n": b""}
# How far back from the word "stream" its dictionary may begin.
DICTIONARY_BYTES: Final = 4096
# A run may be wrapped, by white space or, inside an attribute of XML, by its reference.
BASE64_GAP: Final = rb"(?:\s|&#(?:x[0-9A-Fa-f]{1,2}|[0-9]{1,2});|\\[rn])"
BASE64_RUN: Final = re.compile(
    rb"[A-Za-z0-9+/]{16,}(?:"
    + BASE64_GAP
    + rb"{1,8}[A-Za-z0-9+/]{16,})*(?:"
    + BASE64_GAP
    + rb"{1,8}[A-Za-z0-9+/]{1,15})?={0,2}"
)
BASE64_NOISE: Final = re.compile(BASE64_GAP + rb"|=")
CONTAINER_SUFFIXES: Final = (
    *(".docx", ".xlsx", ".pptx", ".odt", ".ods", ".zip", ".pdf"),
    *(".gz", ".tgz", ".tar", ".bz2", ".xz", ".7z", ".rar", ".zst", ".br"),
)


class OwnerNameRefusal(UserWarning):
    """The comparison with the real name was not made, and this says why."""


class OwnerNameError(RuntimeError):
    """The guard cannot judge: its digest file or the name file is not usable."""


class DigestsMissing(OwnerNameError):
    """ci/owner_name_guard.json is not there."""


class DigestsMalformed(OwnerNameError):
    """The digest file does not say what it has to say."""


class NameFileInsideTree(OwnerNameError):
    """The name file lies inside this repository, where the name may never lie."""


class NameFileMissing(OwnerNameError):
    """The named file is not there."""


class NameFileMalformed(OwnerNameError):
    """The name file does not hold two lines with a full and a short form."""


class NameRequired(OwnerNameError):
    """The comparison was asked for and no name file is set."""


class Names(NamedTuple):
    """The words of the full and of the short form, in memory only."""

    full: tuple[str, ...]
    short: tuple[str, ...]

    def __repr__(self) -> str:
        return f"Names({len(self.full)} words, {len(self.short)} words)"

    def forms(self) -> dict[str, tuple[str, ...]]:
        ends = (self.full[0], self.full[-1])
        return {
            FULL: self.full,
            SHORT: self.short,
            REVERSED: self.short[::-1],
            FIRST_LAST: ends,
            LAST_FIRST: ends[::-1],
        }


class Digests(NamedTuple):
    """The salt, the digest of every form by its kind and word count, the word prefixes."""

    salt: bytes
    forms: dict[tuple[int, str], str]
    prefixes: frozenset[str]


class Finding(NamedTuple):
    """One place of one form. It names where and never what."""

    file: str
    view: str
    kind: str
    line: int


class Report(NamedTuple):
    """What a scan read and what it found."""

    files: int
    containers: int
    findings: list[Finding]
    excused: int


# -- words and digests ---------------------------------------------------------------------


def normalised(text: str) -> str:
    """The text as the comparison sees it; line breaks stay, so a line number survives."""
    if text.isascii():
        return text.lower()
    return MARKS.sub("", unicodedata.normalize("NFKD", text)).casefold()


def words_of(text: str) -> tuple[str, ...]:
    return tuple(WORD.findall(normalised(text)))


def _digest(salt: bytes, domain: bytes, text: str) -> str:
    return hmac.digest(salt, domain + text.encode("utf-8", "surrogatepass"), "sha256").hex()


def word_prefix(salt: bytes, word: str) -> str:
    return _digest(salt, b"word:", word)[:4]


def form_digest(salt: bytes, words: Iterable[str]) -> str:
    return _digest(salt, b"form:", " ".join(words))


def digests_of(names: Names, salt: bytes) -> Digests:
    """The digests of a name under one salt."""
    forms = names.forms()
    return Digests(
        salt,
        {(len(words), form_digest(salt, words)): kind for kind, words in forms.items()},
        frozenset(word_prefix(salt, word) for words in forms.values() for word in words),
    )


def load_digests(path: Path = DIGEST_FILE) -> Digests:
    """The checked in digests; whatever is wrong with the file has a name and never passes."""
    if not path.is_file():
        raise DigestsMissing(f"{path.name} is not there, so the guard knows nothing to look for")
    try:
        content: Any = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise DigestsMalformed(f"{path.name} is no valid JSON") from exc
    if not isinstance(content, dict):
        raise DigestsMalformed(f"{path.name} holds no object")
    salt = content.get("salt")
    if not isinstance(salt, str) or not HEX_64.fullmatch(salt):
        raise DigestsMalformed(f"{path.name} has no salt of 64 lower case hex digits")
    prefixes = content.get("word_prefixes")
    if not isinstance(prefixes, list) or not prefixes:
        raise DigestsMalformed(f"{path.name} has no word prefixes, so no word could ever match")
    if not all(isinstance(one, str) and HEX_4.fullmatch(one) for one in prefixes):
        raise DigestsMalformed(f"{path.name} has a word prefix that is not four hex digits")
    forms: dict[tuple[int, str], str] = {}
    for form in content.get("forms") or ():
        kind, count, digest = (
            (form.get(key) for key in ("kind", "words", "digest")) if isinstance(form, dict) else [None] * 3
        )
        if kind not in KINDS or not isinstance(count, int) or count < 2:
            raise DigestsMalformed(f"{path.name} has a form without a known kind or word count")
        if not isinstance(digest, str) or not HEX_64.fullmatch(digest):
            raise DigestsMalformed(f"{path.name} has a form without a digest of 64 hex digits")
        forms[count, digest] = kind
    missing = [kind for kind in KINDS if kind not in forms.values()]
    if missing:
        raise DigestsMalformed(f"{path.name} lacks the form {', '.join(missing)}")
    return Digests(bytes.fromhex(salt), forms, frozenset(prefixes))


def digest_document(digests: Digests) -> dict[str, Any]:
    return {
        "note": [
            "Salted digests of the forms of the owner's name, for ci/owner_name_guard.py (plan 04-41).",
            "No secret: the name stands in the history of this repository (AR-04-09, owner decision B1).",
            "The digests only keep the name itself out of the file that guards the tree against it.",
            "Written by: uv run python ../ci/owner_name_guard.py digests --out ../ci/owner_name_guard.json,",
            "run in backend/ with PII_OWNER_NAME_FILE naming the name file outside this tree.",
        ],
        "salt": digests.salt.hex(),
        "forms": [
            {"kind": kind, "words": count, "digest": digest}
            for (count, digest), kind in sorted(digests.forms.items(), key=lambda item: KINDS.index(item[1]))
        ],
        "word_prefixes": sorted(digests.prefixes),
    }


# -- the name file -------------------------------------------------------------------------


def read_names(path: Path) -> Names:
    """The two forms out of a file outside this tree; no message ever carries a line of it."""
    resolved = path.expanduser().resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise NameFileInsideTree(
            f"{NAME_FILE_VAR} names a file inside this repository; the name never lies in the tree"
        )
    if not resolved.is_file():
        raise NameFileMissing(f"{NAME_FILE_VAR} names a file that is not there")
    try:
        lines = [words_of(line) for line in resolved.read_text(encoding="utf-8").splitlines() if line.strip()]
    except UnicodeDecodeError:
        raise NameFileMalformed(f"the file of {NAME_FILE_VAR} is not UTF-8") from None
    if len(lines) != 2 or len(lines[1]) != 2 or lines[0][:2] != lines[1]:
        raise NameFileMalformed(
            f"the file of {NAME_FILE_VAR} must hold the full form and its first two words, one per line"
        )
    return Names(lines[0], lines[1])


def names_from_environment(env: Mapping[str, str] | None = None) -> Names | None:
    """The name, or None with the warning OwnerNameRefusal where nobody asked for it."""
    source: Mapping[str, str] = os.environ if env is None else env
    required = (source.get(REQUIRED_VAR) or "").strip()
    if required not in ("", "1"):
        raise NameRequired(
            f"{REQUIRED_VAR} is set to something else than 1, so nobody knows whether the name is asked for"
        )
    named = (source.get(NAME_FILE_VAR) or "").strip()
    if named:
        return read_names(Path(named))
    if required:
        raise NameRequired(f"{REQUIRED_VAR}=1 asks for the comparison with the name, and {NAME_FILE_VAR} is not set")
    warnings.warn(
        f"{NAME_FILE_VAR} is not set: the digests were not compared with the name, only the tree with the digests",
        OwnerNameRefusal,
        stacklevel=2,
    )
    return None


# -- the views of a file -------------------------------------------------------------------


class Unreadable(Exception):
    """A container that does not open, or a bound that was reached."""


class _Budget:
    """How many unpacked bytes one file may still produce."""

    def __init__(self) -> None:
        self.left = MAX_TOTAL_BYTES

    def take(self, size: int) -> None:
        self.left -= size
        if self.left < 0:
            raise Unreadable


def _shortened(data: bytes) -> bytes:
    """An unpacked piece without its long runs of one byte.

    The pixels of a scanned page unpack to millions of equal bytes. No name carries the same
    byte eight times in a row, so a longer run is cut to eight and stays the gap it was.
    """
    return REPEATED.sub(lambda run: run.group(1) * 8, data) if len(data) > LONG_BYTES else data


def _markup(label: str, text: str) -> Iterator[tuple[str, str]]:
    """A text without its tags, once joined and once separated, with its references resolved."""
    if "<" in text or "&" in text:
        # The line breaks inside a tag stay, so a line of this view is a line of the file.
        yield f"{label}markup", html.unescape(TAG.sub(lambda tag: "\n" * tag.group(0).count("\n"), text))
        yield (
            f"{label}markup-separated",
            html.unescape(TAG.sub(lambda tag: " " + "\n" * tag.group(0).count("\n"), text)),
        )


def _texts(label: str, data: bytes) -> Iterator[tuple[str, str]]:
    """Some bytes as every text they could be."""
    if label:
        data = _shortened(data)
    text = data.decode("utf-8", "replace")
    yield f"{label}utf-8", text
    if not data.isascii():
        yield f"{label}latin-1", data.decode("latin-1")
    yield from _markup(label, text)
    # In UTF-16 every plain letter has a NUL byte and every full width letter an FF byte, so
    # bytes without either are no such text and are not read four times for nothing.
    if b"\x00" not in data and b"\xff" not in data:
        return
    for name in ("utf-16-le", "utf-16-be"):
        for offset in (0, 1):
            wide = data[offset : offset + (len(data) - offset) // 2 * 2].decode(name, "replace")
            yield f"{label}{name}+{offset}", wide


def _zip_views(label: str, data: bytes, depth: int, budget: _Budget) -> Iterator[tuple[str, str]]:
    if depth > MAX_DEPTH:
        raise Unreadable
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            members = package.infolist()
            if len(members) > MAX_MEMBERS or any(one.file_size > MAX_MEMBER_BYTES for one in members):
                raise Unreadable
            for index, member in enumerate(members):
                yield f"{label}member name", member.filename
                with package.open(member) as handle:
                    content = handle.read(MAX_MEMBER_BYTES + 1)
                if len(content) > MAX_MEMBER_BYTES:
                    raise Unreadable
                budget.take(len(content))
                # A member name could be the name; the finding then says the number of the member.
                yield from _views(f"{label}member {index}:", content, depth + 1, budget)
            if _outside(data, members, package.start_dir):
                raise Unreadable
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError, OSError) as exc:
        raise Unreadable from exc


def _outside(data: bytes, members: list[zipfile.ZipInfo], directory: int) -> bool:
    """Whether bytes of a package stand in no member its directory names, or in two of them."""
    position = 0
    for member in sorted(members, key=lambda one: one.header_offset):
        begin = member.header_offset
        if begin != position:
            return True
        lengths = data[begin + 26 : begin + 28], data[begin + 28 : begin + 30]
        position = begin + 30 + sum(int.from_bytes(one, "little") for one in lengths) + member.compress_size
        if member.flag_bits & 8:
            position += 16 if data[position : position + 4] == b"PK\x07\x08" else 12
    end = data.rfind(ZIP_END)
    size = int.from_bytes(data[end + 12 : end + 16], "little")
    comment = int.from_bytes(data[end + 20 : end + 22], "little")
    return (position, directory + size, end + ZIP_END_BYTES + comment) != (directory, end, len(data))


def _gzip_views(label: str, data: bytes, depth: int, budget: _Budget) -> Iterator[tuple[str, str]]:
    if depth > MAX_DEPTH:
        raise Unreadable
    held: list[bytes] = []
    while data.startswith(GZIP_HEAD):
        unpacker = zlib.decompressobj(wbits=31)
        try:
            held.append(unpacker.decompress(data, MAX_MEMBER_BYTES))
        except zlib.error as exc:
            raise Unreadable from exc
        if not unpacker.eof:
            raise Unreadable
        budget.take(len(held[-1]))
        data = unpacker.unused_data
    yield from _views(f"{label}gzip:", b"".join(held), depth + 1, budget)
    if data.strip(b"\x00"):
        raise Unreadable


def _tar_views(label: str, data: bytes, depth: int, budget: _Budget) -> Iterator[tuple[str, str]]:
    if depth > MAX_DEPTH:
        raise Unreadable
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            for index, member in enumerate(archive):
                if index >= MAX_MEMBERS or member.size > MAX_MEMBER_BYTES:
                    raise Unreadable
                yield f"{label}member name", f"{member.name}\n{member.linkname}"
                handle = archive.extractfile(member) if member.isfile() else None
                if handle is not None:
                    content = handle.read()
                    budget.take(len(content))
                    yield from _views(f"{label}member {index}:", content, depth + 1, budget)
            if data[archive.offset :].strip(b"\x00"):
                raise Unreadable
    except (tarfile.TarError, EOFError, OSError, ValueError) as exc:
        raise Unreadable from exc


def _inflated(data: bytes, budget: _Budget) -> Iterator[bytes]:
    for match in PDF_STREAM.finditer(data):
        unpacker = zlib.decompressobj()
        try:
            content = unpacker.decompress(data[match.end() :], MAX_MEMBER_BYTES)
        except zlib.error as exc:
            # A stream of another filter is none for zlib. One that says Flate has to open.
            header = data[max(0, match.start() - DICTIONARY_BYTES) : match.start()].rpartition(b"obj")[2]
            if PDF_FLATE.search(header):
                raise Unreadable from exc
            continue
        if unpacker.unconsumed_tail:
            raise Unreadable
        budget.take(len(content))
        yield _shortened(content)


def _pdf_literal(raw: bytes) -> bytes:
    def undo(match: re.Match[bytes]) -> bytes:
        body = match.group(1)
        return bytes([int(body, 8) & 0xFF]) if body[:1] in b"01234567" else PDF_ESCAPES.get(body, body)

    return PDF_ESCAPE.sub(undo, raw)


def _pdf_string(raw: bytes) -> str:
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", "replace")
    return raw.decode("latin-1")


def _pdf_views(label: str, data: bytes, budget: _Budget) -> Iterator[tuple[str, str]]:
    if b"%%EOF" not in data or b"/Encrypt" in data:
        raise Unreadable
    pieces = [("", data), *((f"stream {number}:", content) for number, content in enumerate(_inflated(data, budget)))]
    for place, piece in pieces:
        if place:
            yield from _texts(f"{label}{place}", piece)
        literals = [_pdf_string(_pdf_literal(body)) for body in PDF_LITERAL.findall(piece)]
        if literals:
            yield f"{label}{place}literal", "\n".join(literals)
        digits = (re.sub(rb"\s", b"", body) for body in PDF_HEX.findall(piece))
        decoded = [_pdf_string(binascii.unhexlify(one + b"0" * (len(one) % 2))) for one in digits]
        if decoded:
            yield f"{label}{place}hex string", "\n".join(decoded)
    if any(place and is_packed(piece) for place, piece in pieces):
        raise Unreadable


def _png_views(label: str, data: bytes) -> Iterator[tuple[str, str]]:
    position = len(PNG_HEAD)
    while position + 8 <= len(data):
        size, kind = int.from_bytes(data[position : position + 4], "big"), data[position + 4 : position + 8]
        body = data[position + 8 : position + 8 + size]
        if len(body) != size:
            raise Unreadable
        position += size + 12
        if kind == b"tEXt":
            yield f"{label}tEXt", body.replace(b"\x00", b"\n").decode("latin-1")
        elif kind == b"zTXt":
            yield f"{label}zTXt", _unpacked(body.partition(b"\x00")[2][1:]).decode("latin-1")
        elif kind == b"iTXt":
            packed, rest = body.partition(b"\x00")[2][:1] == b"\x01", body.partition(b"\x00")[2][2:]
            head, text = rest.split(b"\x00", 2)[:2], rest.split(b"\x00", 2)[-1]
            yield f"{label}iTXt", b"\n".join([*head, _unpacked(text) if packed else text]).decode("utf-8", "replace")


def _unpacked(data: bytes) -> bytes:
    try:
        return zlib.decompressobj().decompress(data, MAX_MEMBER_BYTES)
    except zlib.error as exc:
        raise Unreadable from exc


def _base64_views(label: str, data: bytes, depth: int, budget: _Budget) -> Iterator[tuple[str, str]]:
    """Every long Base64 run, decoded once. A container in one is opened like any other."""
    plain: list[bytes] = []
    for match in BASE64_RUN.finditer(data):
        run = BASE64_NOISE.sub(b"", match.group(0))
        if len(run) < MIN_BASE64:
            continue
        content = base64.b64decode(run[: len(run) // 4 * 4] + _tail(run))
        if content.startswith((ZIP_HEAD, PDF_HEAD, PNG_HEAD, GZIP_HEAD)):
            budget.take(len(content))
            yield from _views(f"{label}base64:", content, depth + 1, budget, nested=True)
        else:
            plain.append(content)
    if plain:
        # Joined with an even gap, so a UTF-16 text keeps its alignment to its own start.
        yield from _texts(f"{label}base64:", b"\n\n".join(one + b"\n" * (len(one) % 2) for one in plain))


def _tail(run: bytes) -> bytes:
    """The last incomplete group of a run with its padding; one lone character is dropped."""
    rest = run[len(run) // 4 * 4 :]
    return rest + b"=" * (4 - len(rest)) if len(rest) >= 2 else b""


def _views(label: str, data: bytes, depth: int, budget: _Budget, *, nested: bool = False) -> Iterator[tuple[str, str]]:
    """Every view of some bytes: name of the view and its text."""
    yield from _texts(label, data)
    if data.startswith(CLOSED_HEADS):
        raise Unreadable
    if is_pdf(data):
        yield from _pdf_views(label, data, budget)
    elif data.startswith(PNG_HEAD):
        yield from _png_views(label, data)
    elif data.startswith(GZIP_HEAD):
        yield from _gzip_views(label, data, depth, budget)
    elif is_tar(data):
        yield from _tar_views(label, data, depth, budget)
    # Asked for by itself: a package may stand behind something else, a PDF for one.
    if is_package(data):
        yield from _zip_views(label, data, depth, budget)
    if not nested:
        yield from _base64_views(label, data, depth, budget)


def is_pdf(data: bytes) -> bool:
    """A PDF, junk in front of its header included; a source text that names the header is none."""
    if data.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(PDF_HEAD):
        return True
    if PDF_HEAD not in data[:1024]:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def is_package(data: bytes) -> bool:
    """A ZIP package, one with other bytes in front of it included.

    Behind other bytes its directory has to end where the data ends, or every archive that
    keeps a package unpacked would look like one.
    """
    if data.startswith(ZIP_HEAD):
        return True
    end = data.rfind(ZIP_END, max(0, len(data) - ZIP_TAIL_BYTES))
    return end >= 0 and end + ZIP_END_BYTES + int.from_bytes(data[end + 20 : end + 22], "little") == len(data)


def is_tar(data: bytes) -> bool:
    return data[257:262] == b"ustar"


def is_packed(data: bytes) -> bool:
    return data.startswith((GZIP_HEAD, *CLOSED_HEADS)) or is_tar(data) or is_package(data)


def opens_as_container(data: bytes) -> bool:
    return is_packed(data) or is_pdf(data)


def is_container(name: str, data: bytes) -> bool:
    return opens_as_container(data) or name.lower().endswith(CONTAINER_SUFFIXES)


# -- the comparison ------------------------------------------------------------------------

Matcher = Callable[[str], Iterator[tuple[str, int]]]


def digest_matcher(digests: Digests) -> Matcher:
    """The comparison without the name: (kind, line) of every form in one text."""

    @functools.lru_cache(maxsize=1 << 18)
    def candidate(word: str) -> bool:
        return word_prefix(digests.salt, word) in digests.prefixes

    counts = sorted({count for count, _ in digests.forms})

    def matches(text: str) -> Iterator[tuple[str, int]]:
        plain = normalised(text)
        pattern = ASCII_WORD if plain.isascii() else WORD
        words = pattern.findall(plain)
        possible = {word for word in set(words) if candidate(word)}
        if not possible:
            return
        starts: list[int] = []
        for first, word in enumerate(words):
            if word not in possible:
                continue
            for count in counts:
                window = words[first : first + count]
                if len(window) < count or not possible.issuperset(window):
                    break
                kind = digests.forms.get((count, form_digest(digests.salt, window)))
                if kind is not None:
                    starts = starts or [match.start() for match in pattern.finditer(plain)]
                    yield kind, plain.count("\n", 0, starts[first]) + 1

    return matches


def name_matcher(names: Names) -> Matcher:
    """The same question asked of the name itself, with a plain search and no digest."""
    patterns = {
        kind: re.compile(r"(?<![^\W\d_])" + r"[\W\d_]+".join(re.escape(word) for word in words) + r"(?![^\W\d_])")
        for kind, words in names.forms().items()
    }

    def matches(text: str) -> Iterator[tuple[str, int]]:
        plain = normalised(text)
        for kind, pattern in patterns.items():
            for match in pattern.finditer(plain):
                yield kind, plain.count("\n", 0, match.start()) + 1

    return matches


def findings_in(name: str, data: bytes, matches: Matcher) -> list[Finding]:
    """Every place of every form in one file; a container that does not open is one as well."""
    found: list[Finding] = []
    views = itertools.chain([(PATH_VIEW, name)], _views("", data, 0, _Budget()))
    try:
        found.extend(Finding(name, view, kind, line) for view, text in views for kind, line in matches(text))
        if name.lower().endswith(CONTAINER_SUFFIXES) and not opens_as_container(data):
            raise Unreadable
    except Unreadable:
        found.append(Finding(name, "container", UNREADABLE, 0))
    return found


def excused_lines(data: bytes, digests: Digests) -> list[int]:
    """The copyright lines of a file whose holder is the short form and nothing else."""
    out: list[int] = []
    for number, line in enumerate(data.decode("utf-8", "replace").split("\n"), start=1):
        match = COPYRIGHT_LINE.match(line)
        if match is None:
            continue
        holder = words_of(match.group("holder"))
        if digests.forms.get((len(holder), form_digest(digests.salt, holder))) == SHORT:
            out.append(number)
    return out


def without_excused(name: str, data: bytes, found: list[Finding], digests: Digests) -> list[Finding]:
    """The findings of a file after the exception C1: one line, the short form, the raw text."""
    if name not in COPYRIGHT_FILES:
        return found
    lines = excused_lines(data, digests)
    if len(lines) != 1:
        return [*found, Finding(name, "utf-8", NO_LINE, len(lines))]
    on_line = [one for one in found if one.kind == SHORT and one.line == lines[0] and one.view in RAW_VIEWS]
    # The exception is the short form once on that line, not whatever else stands on it.
    if sum(one.view == "utf-8" for one in on_line) != 1:
        return found
    return [one for one in found if one not in on_line]


def _scan(files: Iterable[tuple[str, bytes]], matches: Matcher, digests: Digests, *, listed: bool) -> Report:
    count, containers, excused = 0, 0, 0
    found: list[Finding] = []
    seen: set[str] = set()
    for name, data in files:
        count += 1
        containers += is_container(name, data)
        seen.add(name)
        here = findings_in(name, data, matches)
        kept = without_excused(name, data, here, digests)
        excused += len(kept) < len(here)
        if any(one.view == PATH_VIEW for one in kept):
            # The path is the name of a finding, so here it would repeat what was found.
            kept = [one._replace(file=f"tracked file {count}") for one in kept]
        found.extend(kept)
    if listed:
        found.extend(Finding(name, "utf-8", NO_LINE, 0) for name in COPYRIGHT_FILES if name not in seen)
    return Report(count, containers, found, excused)


def scan_files(files: Iterable[tuple[str, bytes]], digests: Digests, *, listed: bool = False) -> Report:
    """Files as (name relative to the root, bytes) against the digests.

    listed says that the files are the whole tree, so every file of COPYRIGHT_FILES has to
    be among them.
    """
    return _scan(files, digest_matcher(digests), digests, listed=listed)


def plain_findings(files: Iterable[tuple[str, bytes]], names: Names, digests: Digests) -> Report:
    """The same files and views with a plain search for the name; the digests only excuse."""
    return _scan(files, name_matcher(names), digests, listed=False)


def tracked(root: Path) -> list[tuple[str, bytes]]:
    """Every file git tracks below a root, by its name and with its bytes."""
    listing = subprocess.run(  # fixed arguments, git from PATH
        ["git", "ls-files", "-z"],  # noqa: S607
        cwd=root,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [(name, (root / name).read_bytes()) for name in listing.split("\0") if name and (root / name).is_file()]


# -- the command line ----------------------------------------------------------------------


def _print(report: Report) -> int:
    for one in report.findings:
        print(f"{one.file}: view {one.view!r}, {one.kind}, line {one.line}")
    print(
        f"files={report.files} containers={report.containers} findings={len(report.findings)} excused={report.excused}"
    )
    return 1 if report.findings else 0


def _compared(files: list[tuple[str, bytes]], digests: Digests, report: Report) -> int:
    """The comparison with the name itself, where a name file is set; says loudly when not."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", OwnerNameRefusal)
        names = names_from_environment()
    for warning in caught:
        print(f"OwnerNameRefusal: {warning.message}", file=sys.stderr)
    if names is None:
        return 0
    if digests_of(names, digests.salt) != digests:
        print("the digests do not belong to the name of the name file")
        return 1
    plain = plain_findings(files, names, digests)
    judged = {one for one in report.findings if one.kind in KINDS}
    same = {one for one in plain.findings if one.kind in KINDS} == judged
    print(f"digests belong to the name file, plain search agrees={'yes' if same else 'no'}")
    return 0 if same else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="No tracked file carries the full name of the owner.")
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("scan")
    scan.add_argument("root", type=Path)
    commands.add_parser("scan-stdin")
    write = commands.add_parser("digests")
    write.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "digests":
            named = (os.environ.get(NAME_FILE_VAR) or "").strip()
            if not named:
                raise NameRequired(f"{NAME_FILE_VAR} is not set, and the digests come from nowhere else")
            made = digests_of(read_names(Path(named)), secrets.token_bytes(32))
            text = json.dumps(digest_document(made), indent=2) + "\n"
            arguments.out.write_text(text, encoding="utf-8", newline="\n")
            print(f"forms={len(made.forms)}")
            return 0
        digests = load_digests()
        whole = arguments.command == "scan"
        files = tracked(arguments.root) if whole else [("<stdin>", sys.stdin.buffer.read())]
        report = scan_files(files, digests, listed=whole)
        return max(_print(report), _compared(files, digests, report))
    except OwnerNameError as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
