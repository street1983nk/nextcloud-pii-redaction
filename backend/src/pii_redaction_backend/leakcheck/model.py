"""The contracts of the leak checker: closed words, frozen records, one verdict.

Rule behind every type here: what cannot be read is never clean. A layer that
failed, a layer without its positive control, a part nobody could decode and a
finding each have their own word, and none of them can be turned into CLEAN.
There is no default anywhere, because a default is a value nobody stated.

Three kinds of records cross a process border as a JSON file: the request goes
into the jail, the head of a layer and the answer of the judge come out of it.
Both directions use to_answer() and from_answer(), and from_answer() is strict:
a missing key, a key too many, an unknown word, a bool where a number belongs or
a number that is not finite is a ValueError. A refusal names the field, never the
value, because the value may come out of a document.

The server never opens a LayerText (T-02-15); only the judge child reads it.
"""

import dataclasses
import functools
import hashlib
import re
import sys
import types
import typing
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import pairwise
from typing import Any, Final

from pii_redaction_backend.intake.limits import MAX_PAGES
from pii_redaction_backend.leakcheck.normalize import NormalizedText, normalize

DIGEST_CHARS: Final = 16
# The two directions a picture is read in: as it stands, and turned by a quarter.
READ_TURNS: Final = (0, 90)
_ROTATIONS: Final = (0, 90, 180, 270)
_MAX_NUMBER: Final = sys.float_info.max
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_DIGEST: Final = re.compile(rf"[0-9a-f]{{{DIGEST_CHARS}}}")
_VERSION: Final = re.compile(r"[A-Za-z0-9.+@_ -]{1,64}")
_MODULE: Final = re.compile(r"[A-Za-z0-9_-]{1,128}")

type Box = tuple[float, float, float, float]
"""x0, y0, x1, y1 in PDF points of the displayed page; may be flat, never inverted."""
type Matrix = tuple[float, float, float, float, float, float]
type Point = tuple["Layer", int | None]
"""One place that needs a positive control: a layer on a page, or a layer on the whole file."""


# --- closed words ---------------------------------------------------------------------------


class FileFormat(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    ODT = "odt"


class Mode(StrEnum):
    REDACT = "redact"
    PSEUDONYMIZE = "pseudonymize"
    HIGHEST_SECURITY = "highest_security"


class Category(StrEnum):
    """Kinds of personal data. Phase 7 brings the real list."""

    UNCLASSIFIED = "unclassified"


class Layer(StrEnum):
    TEXT_PYPDF = "text_pypdf"  # A
    TEXT_PDFMINER = "text_pdfminer"  # B
    TEXT_PDFIUM = "text_pdfium"  # C
    RAW = "raw"  # R
    PIXEL = "pixel"  # P
    EMBEDDED_IMAGES = "embedded_images"  # I
    OFFICE_TEXT = "office_text"  # L


class Place(StrEnum):
    """Where a hit lies. Outside of the visible places every hit counts (D-05-02)."""

    PAGE_TEXT = "page_text"
    METADATA = "metadata"
    XMP = "xmp"
    ATTACHMENT = "attachment"
    OLD_REVISION = "old_revision"
    OBJSTM = "objstm"
    ANNOTATION = "annotation"
    FORM_VALUE = "form_value"
    OUTLINE = "outline"
    PAGE_LABEL = "page_label"
    NAMED_DESTINATION = "named_destination"
    OFFICE_PART = "office_part"
    # A hit in pixels whose box on a page is known; it always carries page and box.
    IMAGE_PIXELS = "image_pixels"
    # Every other hit in a picture: preview, never drawn, inside an office file.
    IMAGE_HIDDEN = "image_hidden"
    ORPHAN_STREAM = "orphan_stream"


class Verdict(StrEnum):
    CLEAN = "clean"
    LEAK = "leak"
    BLIND = "blind"
    FAILED = "failed"


class StructureWord(StrEnum):
    """Findings that need no searched value. Each of them stops the output."""

    ANNOTATION_PRESENT = "annotation_present"
    ATTACHMENT_PRESENT = "attachment_present"
    OLD_REVISION = "old_revision"
    ORPHAN_CONTENT = "orphan_content"
    UNVERIFIABLE = "unverifiable"
    ENCRYPTED = "encrypted"
    UNEXPECTED_PART = "unexpected_part"


class UnreadableReason(StrEnum):
    """Why something is unverifiable. At most 32 characters each (column of the report)."""

    FILTER_UNKNOWN = "filter_unknown"
    STREAM_DAMAGED = "stream_damaged"
    STREAM_UNKNOWN = "stream_unknown"
    LIMIT_REACHED = "limit_reached"
    DEPTH_REACHED = "depth_reached"
    GLYPH_GAP = "glyph_gap"
    REVISION_CHAIN = "revision_chain"
    ANNOTATION_DAMAGED = "annotation_damaged"
    PART_UNKNOWN = "part_unknown"
    IMAGE_JPX = "image_jpx"
    IMAGE_CCITT = "image_ccitt"
    IMAGE_JBIG2 = "image_jbig2"
    IMAGE_COLOUR = "image_colour"
    IMAGE_VECTOR = "image_vector"
    IMAGE_FORMAT = "image_format"
    IMAGE_SMALL = "image_small"
    IMAGE_UNREAD = "image_unread"
    IMAGE_INLINE = "image_inline"
    PATTERN_CONTENT = "pattern_content"


class NoteWord(StrEnum):
    PAGE_WITHOUT_WORDS = "page_without_words"
    IMAGE_WITHOUT_WORDS = "image_without_words"


class FailureCause(StrEnum):
    TIMEOUT = "timeout"
    CRASH = "crash"
    ANSWER = "answer"
    MODULES = "modules"
    LANGUAGE = "language"
    WRONG_HASH = "wrong_hash"
    FILE_CHANGED = "file_changed"
    TIME_EXCEEDED = "time_exceeded"
    JUDGE = "judge"


class PageKind(StrEnum):
    """What the raw layer found on a page. Only blank and unread paint nothing."""

    TEXT = "text"
    IMAGE = "image"
    FORM = "form"
    DRAWING = "drawing"
    BLANK = "blank"
    UNREAD = "unread"


class ImageView(StrEnum):
    WHOLE = "whole"
    COLOUR = "colour"
    MASK = "mask"
    PREVIEW = "preview"
    FRAME = "frame"


class ImageState(StrEnum):
    """What the image child knows, before anybody read a word."""

    TO_READ = "to_read"
    UNIFORM = "uniform"
    UNVERIFIABLE = "unverifiable"


class ImageWord(StrEnum):
    """What the judge knows after reading the picture."""

    READ = "read"
    NO_WORDS = "no_words"
    UNIFORM = "uniform"
    UNVERIFIABLE = "unverifiable"


class EmptyState(StrEnum):
    """Outcome for a page somebody claims to be empty."""

    CONFIRMED = "confirmed"
    WITHOUT_WORDS = "without_words"
    BLIND = "blind"


class FindingKind(StrEnum):
    VALUE = "value"
    STRUCTURE = "structure"


class MatchKind(StrEnum):
    EXACT = "exact"
    FUZZY = "fuzzy"


class OcrLanguage(StrEnum):
    DEU = "deu"
    ENG = "eng"
    FRA = "fra"


class SearchForm(StrEnum):
    """The spelling in which the raw layer met a value."""

    UTF8 = "utf8"
    UTF16LE = "utf16le"
    UTF16BE = "utf16be"
    LATIN1 = "latin1"
    PDFDOC = "pdfdoc"
    HEX = "hex"
    HEX_SPACED = "hex_spaced"
    OCTAL = "octal"
    XML_ENTITY = "xml_entity"
    TJ_JOINED = "tj_joined"
    DEHYPHENATED = "dehyphenated"
    DRAWN = "drawn"


class OfficePart(StrEnum):
    MAIN = "main"
    HEADER = "header"
    FOOTER = "footer"
    FOOTNOTE = "footnote"
    COMMENT = "comment"
    TRACKED = "tracked"
    GLOSSARY = "glossary"
    CUSTOMXML = "customxml"
    DOCPROPS = "docprops"
    SETTINGS = "settings"
    PEOPLE = "people"
    MEDIA = "media"
    CHART = "chart"
    DIAGRAM = "diagram"
    EMBEDDING = "embedding"
    ORPHAN = "orphan"


_TEXT_LAYERS: Final = (Layer.TEXT_PYPDF, Layer.TEXT_PDFMINER, Layer.TEXT_PDFIUM)
PAGE_LAYERS: Final = (*_TEXT_LAYERS, Layer.PIXEL)
"""The layers that work page by page and need their control on every page."""
_OCR_LAYERS: Final = (Layer.PIXEL, Layer.EMBEDDED_IMAGES)
LAYERS_OF_FORMAT: Final = {
    FileFormat.PDF: (*_TEXT_LAYERS, Layer.RAW, Layer.PIXEL, Layer.EMBEDDED_IMAGES),
    FileFormat.DOCX: (Layer.RAW, Layer.EMBEDDED_IMAGES, Layer.OFFICE_TEXT),
    FileFormat.ODT: (Layer.RAW, Layer.EMBEDDED_IMAGES, Layer.OFFICE_TEXT),
}
_CAUSES_OF_A_LAYER: Final = frozenset(
    {FailureCause.TIMEOUT, FailureCause.CRASH, FailureCause.ANSWER, FailureCause.MODULES, FailureCause.LANGUAGE}
)
_VISIBLE_PLACES: Final = (Place.PAGE_TEXT, Place.IMAGE_PIXELS)


def is_visible(place: object) -> bool:
    """Whether a reader sees text at this place on the page.

    Everything else is not visible, no place and an unknown word included: there every
    hit counts, so the doubt leads to the stricter rule.
    """
    return place in _VISIBLE_PLACES


# D-05-06: the digest exists at run time only, in the result inside the container. It never
# goes into the PDF of the protocol, the JSON or a log line: the digest of a short value can
# be guessed by trying all of them. Model of the function: digest() in tests/canaries.py.
def digest(value: str) -> str:
    """The first 16 hex characters of the sha256 of a found piece of text."""
    # A document can hold half of a surrogate pair; the checker must not end over it.
    return hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()[:DIGEST_CHARS]


# --- strict types, in memory and in files -----------------------------------------------------


def _refuse(what: str) -> typing.NoReturn:
    raise ValueError(what)


def _need(condition: bool, what: str) -> None:
    if not condition:
        _refuse(what)


def _is_number(value: object) -> bool:
    # The comparison is false for NaN and for both infinities, and it holds for any int.
    return type(value) in (int, float) and -_MAX_NUMBER <= typing.cast("float", value) <= _MAX_NUMBER


def _is_whole(value: object) -> bool:
    return type(value) is int and 0 <= value < 2**63


def _is_box(value: Any) -> bool:
    return (
        type(value) is tuple
        and len(value) == 4
        and all(map(_is_number, value))
        and value[0] <= value[2]
        and value[1] <= value[3]
    )


def _plain(hint: Any) -> Any:
    return getattr(hint, "__value__", hint)


def _union(hint: Any) -> tuple[Any, ...]:
    """The members of a union, or the hint alone."""
    return typing.get_args(hint) if isinstance(hint, types.UnionType) else (hint,)


@functools.cache
def _hints(kind: type) -> dict[str, Any]:
    return typing.get_type_hints(kind)


@functools.cache
def _test_of(hint: Any) -> Callable[[Any], bool]:
    """A test whether a value in memory has exactly this type."""
    if hint is Box:
        return _is_box
    hint = _plain(hint)
    if isinstance(hint, types.UnionType):
        tests = tuple(_test_of(one) for one in _union(hint))
        return lambda value: any(test(value) for test in tests)
    if typing.get_origin(hint) is tuple:
        inner = typing.get_args(hint)
        first = _test_of(inner[0])
        if inner[-1] is Ellipsis:
            return lambda value: type(value) is tuple and all(map(first, value))
        # The only fixed tuples of this module hold numbers.
        return lambda value: type(value) is tuple and len(value) == len(inner) and all(map(first, value))
    if hint is int:
        return _is_whole
    if hint is float:
        return _is_number
    if hint is types.NoneType:
        return lambda value: value is None
    return lambda value: isinstance(value, hint)


class _Contract:
    """Base of every record: the types are checked in memory as well, then the rules."""

    __slots__ = ()

    def __post_init__(self) -> None:
        for name, hint in _hints(type(self)).items():
            if not _test_of(hint)(getattr(self, name)):
                _refuse(f"{type(self).__name__}.{name} does not hold what belongs there")
        self._check()

    def _check(self) -> None:
        """The rules between the fields; a record without rules keeps this one."""


def to_answer(item: Any) -> Any:
    """A record as plain JSON types.

    For the files between server and jail only. The output holds what the record holds,
    values and digests included: it is no way into a log or a report (D-05-06).
    """
    if dataclasses.is_dataclass(item) and not isinstance(item, type):
        return {one.name: to_answer(getattr(item, one.name)) for one in dataclasses.fields(item)}
    if isinstance(item, tuple):
        return [to_answer(one) for one in item]
    return item.value if isinstance(item, StrEnum) else item


@functools.cache
def _reader_of(hint: Any) -> Callable[[Any], Any]:
    """A function that turns plain JSON into the type of hint, or raises."""
    hint = _plain(hint)
    if isinstance(hint, types.UnionType):
        return _union_reader(hint)
    if typing.get_origin(hint) is tuple:
        inner = typing.get_args(hint)
        first = _reader_of(inner[0])
        size = None if inner[-1] is Ellipsis else len(inner)

        def read_list(data: Any) -> Any:
            _need(type(data) is list and size in (None, len(data)), "answer holds no list of the right length")
            return tuple(map(first, data))

        return read_list
    if isinstance(hint, type) and issubclass(hint, StrEnum):
        words = {word.value: word for word in hint}

        def read_word(data: Any) -> Any:
            word = words.get(data) if type(data) is str else None
            return _refuse(f"answer holds no known word of {hint.__name__}") if word is None else word

        return read_word
    if dataclasses.is_dataclass(hint):
        return functools.partial(from_answer, typing.cast("type", hint))
    if hint is float:

        def read_number(data: Any) -> float:
            _need(_is_number(data), "answer holds no finite number")
            return float(data)

        return read_number
    test, name = _test_of(hint), "whole number" if hint is int else hint.__name__

    def read_plain(data: Any) -> Any:
        _need(test(data), f"answer holds no {name}")
        return data

    return read_plain


def _union_reader(hint: Any) -> Callable[[Any], Any]:
    members = [one for one in _union(hint) if one is not types.NoneType]
    optional = len(members) < len(_union(hint))
    # Two records in one field are told apart by their keys.
    by_keys = {frozenset(_hints(_plain(one))): _reader_of(one) for one in members[: len(members) if members[1:] else 0]}
    only = _reader_of(members[0])

    def read(data: Any) -> Any:
        if data is None and optional:
            return None
        if not by_keys:
            return only(data)
        reader = by_keys.get(frozenset(data)) if type(data) is dict else None
        return _refuse("answer has other fields than its contract") if reader is None else reader(data)

    return read


def from_answer[T](kind: type[T], data: Any) -> T:
    """A record out of plain JSON types; anything that does not fit exactly is a ValueError."""
    hints = _hints(kind)
    _need(type(data) is dict and data.keys() == hints.keys(), f"answer has other fields than {kind.__name__}")
    return kind(**{name: _reader_of(hint)(data[name]) for name, hint in hints.items()})


def _at_least(item: object, low: int, *names: str) -> None:
    for name in names:
        value = getattr(item, name)
        _need(value is None or value >= low, f"{type(item).__name__}.{name} is below {low}")


def _no_repeat(items: Iterable[Any], what: str) -> None:
    listed = tuple(items)
    _need(len(set(listed)) == len(listed), f"{what} twice")


def _rising(pages: tuple[int, ...], what: str) -> None:
    _need(all(page >= 1 for page in pages) and all(a < b for a, b in pairwise(pages)), f"{what} are not rising from 1")


# --- the request --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Occurrence(_Contract):
    """One place of a value. Without a page: metadata and office files."""

    page: int | None
    rect: Box | None

    def _check(self) -> None:
        _at_least(self, 1, "page")
        _need(self.page is not None or self.rect is None, "occurrence has a box without a page")


def _searchable(text: str) -> bool:
    return bool(normalize(text).text.strip())


@dataclass(frozen=True, slots=True)
class ForbiddenValue(_Contract):
    """One searched value. value_id is its index in the request; every report uses only that."""

    value_id: int
    category: Category
    text: str = field(repr=False)
    accepted: tuple[Occurrence, ...]
    rejected: tuple[Occurrence, ...]

    def _check(self) -> None:
        _need(_searchable(self.text), "forbidden value has no searchable character")
        boxed = [place for place in self.rejected if place.rect is not None]
        # A box counted twice would allow one hit more than people left standing.
        _no_repeat(boxed, "rejected occurrence stands")
        _need(not set(boxed) & set(self.accepted), "the same box is accepted and rejected")


@dataclass(frozen=True, slots=True)
class ExpectedValue(_Contract):
    """A text these layers have to find: proof that they can see at all."""

    text: str = field(repr=False)
    layers: tuple[Layer, ...]
    page: int | None

    def _check(self) -> None:
        _need(_searchable(self.text), "expected value has no searchable character")
        _need(bool(self.layers), "expected value without layers")
        _no_repeat(self.layers, "expected value names layers")
        _at_least(self, 1, "page")


@dataclass(frozen=True, slots=True)
class PlannedLayer(_Contract):
    """A layer of the run and the pages it reads; no pages for a layer on the whole file."""

    layer: Layer
    pages: tuple[int, ...]

    def _check(self) -> None:
        _rising(self.pages, "pages of a planned layer")
        _need(self.layer in PAGE_LAYERS or not self.pages, f"plan gives pages to {self.layer}")


@dataclass(frozen=True, slots=True)
class LayerPlan(_Contract):
    """Which layer runs on which pages, and what somebody claims about the pages.

    An incomplete plan can be built, so that nobody has to guess what a broken one does:
    require_control() refuses it, and verdict_of() answers FAILED.
    """

    fmt: FileFormat
    page_count: int
    layers: tuple[PlannedLayer, ...]
    text_free_pages: tuple[int, ...]
    empty_pages: tuple[int, ...]
    wordless_pages: tuple[int, ...]

    def _check(self) -> None:
        if self.fmt is FileFormat.PDF:
            _need(1 <= self.page_count <= MAX_PAGES, "page_count of a PDF outside its bounds")
        else:
            _need(self.page_count == 0, "page_count of an office file is not 0: it has no pages")
        names = tuple(planned.layer for planned in self.layers)
        _no_repeat(names, "plan names a layer")
        for planned in self.layers:
            _need(planned.layer in LAYERS_OF_FORMAT[self.fmt], f"plan has {planned.layer} for {self.fmt}")
            self._inside(planned.pages, "planned page")
        lists = (self.text_free_pages, self.empty_pages, self.wordless_pages)
        for pages in lists:
            _rising(pages, "page numbers of a list")
            self._inside(pages, "listed page")
        _need(len(set().union(*lists)) == sum(map(len, lists)), "a page stands in two lists")

    def _inside(self, pages: tuple[int, ...], what: str) -> None:
        _need(all(1 <= page <= self.page_count for page in pages), f"{what} outside the file")

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(range(1, self.page_count + 1))

    @property
    def complete(self) -> bool:
        """Whether every layer of the format reads every page it has to read."""
        given = {planned.layer: planned.pages for planned in self.layers}
        return given == _pages_of_layers(self.fmt, self.page_count)

    def control_points(self) -> tuple[Point, ...]:
        """Every place the judge has to answer with met or not met."""
        return tuple(
            (planned.layer, page)
            for planned in self.layers
            for page in (planned.pages if planned.layer in PAGE_LAYERS else (None,))
        )


def _pages_of_layers(fmt: FileFormat, page_count: int) -> dict[Layer, tuple[int, ...]]:
    pages = tuple(range(1, page_count + 1))
    return {layer: pages if layer in PAGE_LAYERS else () for layer in LAYERS_OF_FORMAT[fmt]}


@dataclass(frozen=True, slots=True)
class CheckRequest(_Contract):
    """What the checker is asked. It only exists with a control for every layer and page.

    source_words is the number of values before anybody left some out as unsearchable;
    the report shows both numbers (05-14).
    """

    job_id: int
    output_sha256: str
    fmt: FileFormat
    mode: Mode
    values: tuple[ForbiddenValue, ...]
    source_words: int
    expected: tuple[ExpectedValue, ...]
    text_free_pages: tuple[int, ...]
    empty_pages: tuple[int, ...]
    wordless_pages: tuple[int, ...]
    page_count: int

    def _check(self) -> None:
        _need(_SHA256.fullmatch(self.output_sha256) is not None, "output_sha256 is no sha256")
        plan = full_coverage(self)
        _need(
            all(value.value_id == index for index, value in enumerate(self.values)),
            "value_id is not the index of its value",
        )
        _need(self.source_words >= len(self.values), "source_words is below the number of values")
        for value in self.values:
            for place in (*value.accepted, *value.rejected):
                _need(place.page is None or place.page <= self.page_count, "occurrence on a page outside the file")
        require_control(self, plan)

    @property
    def searched_words(self) -> int:
        return len(self.values)


def full_coverage(request: CheckRequest) -> LayerPlan:
    """The only plan that may end in CLEAN: every layer of the format on every page."""
    return LayerPlan(
        fmt=request.fmt,
        page_count=request.page_count,
        layers=tuple(
            PlannedLayer(layer=layer, pages=pages)
            for layer, pages in _pages_of_layers(request.fmt, request.page_count).items()
        ),
        text_free_pages=request.text_free_pages,
        empty_pages=request.empty_pages,
        wordless_pages=request.wordless_pages,
    )


def _layers_with_text(plan: LayerPlan, page: int) -> tuple[Layer, ...]:
    """The layers that have to find an expected value on this page (rules 2 to 5)."""
    if page in plan.empty_pages or page in plan.wordless_pages:
        return ()
    return (Layer.PIXEL,) if page in plan.text_free_pages else PAGE_LAYERS


def require_control(request: CheckRequest, plan: LayerPlan) -> None:
    """The coverage rule of the positive control, for the request and for 05-14 alike.

    1. office_text needs exactly one expected value, without a page. raw and
       embedded_images have a control of their own and take no expected value.
    2. Each page layer needs an expected value on each page.
    3. On a text free page only pixel needs one.
    4. An empty page needs none: empty_state() asks the layers instead.
    5. A wordless page needs none: the page image and the control image stand in.
    6. A page that none of this covers makes the request invalid.

    A value for a layer that, by the lists, sees no text there is refused as well: it could
    never be met without contradicting the list. No message shows a text.
    """
    claims = (request.fmt, request.page_count, request.text_free_pages, request.empty_pages, request.wordless_pages)
    planned = (plan.fmt, plan.page_count, plan.text_free_pages, plan.empty_pages, plan.wordless_pages)
    _need(claims == planned and plan.complete, "plan does not cover the request")
    office = 0
    given: set[tuple[Layer, int]] = set()
    for value in request.expected:
        for layer in value.layers:
            if layer is Layer.OFFICE_TEXT:
                _need(layer in LAYERS_OF_FORMAT[plan.fmt] and value.page is None, "office_text takes no page")
                office += 1
                continue
            _need(layer in PAGE_LAYERS, f"{layer} takes no expected value")
            page = _refuse(f"expected value for {layer} without a page") if value.page is None else value.page
            _need(page in plan.pages, f"expected value for {layer} page {page} outside the file")
            _need(
                layer in _layers_with_text(plan, page),
                f"expected value for {layer} page {page} contradicts the list of the page",
            )
            given.add((layer, page))
    _need(office == (Layer.OFFICE_TEXT in LAYERS_OF_FORMAT[plan.fmt]), "office_text needs exactly one expected value")
    for page in plan.pages:
        for layer in _layers_with_text(plan, page):
            _need((layer, page) in given, f"no expected value for {layer} page {page}")


# --- the head of a layer ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextSeen(_Contract):
    """Whether a layer read at least one character that is no white space."""

    page: int | None
    seen: bool

    def _check(self) -> None:
        _at_least(self, 1, "page")


@dataclass(frozen=True, slots=True)
class PageImage(_Contract):
    """The image of a page as it was written for the text recognition."""

    page: int
    turn: int
    width: int
    height: int
    # Visible part of the page in PDF points and the rotation the page itself carries:
    # both are needed to lead a word box back onto the page (05-09).
    crop: Box
    rotation: int
    uniform: bool

    def _check(self) -> None:
        _at_least(self, 1, "page", "width", "height")
        _need(self.turn in READ_TURNS, "turn of a page image is unknown")
        _need(self.rotation in _ROTATIONS, "rotation of a page is unknown")
        _need(self.crop[0] < self.crop[2] and self.crop[1] < self.crop[3], "crop of a page is flat")


def _check_reason(word: StructureWord | None, reason: UnreadableReason | None) -> None:
    _need(
        (word is StructureWord.UNVERIFIABLE) == (reason is not None),
        "a reason stands at unverifiable, there always, and nowhere else",
    )


@dataclass(frozen=True, slots=True)
class StructureCount(_Contract):
    """A structure finding as a layer reports it."""

    word: StructureWord
    reason: UnreadableReason | None
    page: int | None
    count: int

    def _check(self) -> None:
        _check_reason(self.word, self.reason)
        _at_least(self, 1, "page", "count")

    def to_finding(self, layer: Layer) -> "Finding":
        return Finding(
            kind=FindingKind.STRUCTURE,
            layer=layer,
            page=self.page,
            rect=None,
            value_id=None,
            structure=self.word,
            reason=self.reason,
            match=None,
            score=None,
            place=None,
            digest=None,
            count=self.count,
        )


@dataclass(frozen=True, slots=True)
class RawHit(_Contract):
    """A value the raw layer met in the bytes. It knows a page at most, never a box."""

    value_id: int
    place: Place
    page: int | None
    count: int
    form: SearchForm
    part: OfficePart | None

    def _check(self) -> None:
        _at_least(self, 1, "page", "count")
        _need(self.place is not Place.IMAGE_PIXELS, "a raw hit has no box and cannot lie in image_pixels")


@dataclass(frozen=True, slots=True)
class RawPage(_Contract):
    """What the content of one page paints. has_glyphs counts no white space."""

    page: int
    kind: PageKind
    has_glyphs: bool
    has_image: bool
    has_drawing: bool

    def _check(self) -> None:
        _at_least(self, 1, "page")
        painted = {
            PageKind.IMAGE: self.has_image,
            PageKind.DRAWING: self.has_drawing,
            PageKind.BLANK: not (self.has_glyphs or self.has_image or self.has_drawing),
        }
        _need(painted.get(self.kind, True), "the kind of a page contradicts what lies on it")


@dataclass(frozen=True, slots=True)
class StructureControl(_Contract):
    """The positive control of the raw layer. main_part belongs to office files only."""

    page_count: int
    pages: tuple[RawPage, ...]
    damaged_streams: int
    main_part: bool | None

    def _check(self) -> None:
        counted = tuple(page.page for page in self.pages)
        _need(counted == tuple(range(1, self.page_count + 1)), "pages of the control are not counted through")
        _need(self.main_part is None or not self.pages, "main_part and pages exclude each other")


@dataclass(frozen=True, slots=True)
class ImageControl(_Contract):
    """How many pictures the file has, and how many of them the child could not assign."""

    image_count: int
    unmatched: int


@dataclass(frozen=True, slots=True)
class ImageReading(_Contract):
    """One file for the text recognition. The number is part of its name.

    Written: turned, then enlarged, then given a border. A word box goes the way back:
    border off, divided by the scale, turned back, then through the matrix onto the page.
    """

    number: int
    turn: int
    scale: int
    border: int

    def _check(self) -> None:
        _need(self.turn in READ_TURNS, "turn of a reading is unknown")
        _at_least(self, 1, "scale")


@dataclass(frozen=True, slots=True)
class ImageDraw(_Contract):
    """One place a page draws the picture at."""

    page: int
    matrix: Matrix

    def _check(self) -> None:
        _at_least(self, 1, "page")


@dataclass(frozen=True, slots=True)
class ImageRecord(_Contract):
    """One view of one picture, written before anybody read a word in it.

    The key is number and view. A further frame or a preview is a picture with a number of
    its own. Whether a word stands in it is not known here (ImageOutcome).
    """

    number: int
    view: ImageView
    fmt: FileFormat
    width: int
    height: int
    placed: bool
    state: ImageState
    reason: UnreadableReason | None
    readings: tuple[ImageReading, ...]
    draws: tuple[ImageDraw, ...]

    def _check(self) -> None:
        _at_least(self, 1, "width", "height")
        if self.fmt is FileFormat.PDF:
            _need(self.placed == bool(self.draws), "draws and placed contradict each other")
        else:
            _need(not self.draws, "draws in an office file, which has no pages")
        _need(self.view is not ImageView.PREVIEW or not self.placed, "a preview is never placed")
        _need(bool(self.readings) == (self.state is ImageState.TO_READ), "readings stand at to_read and only there")
        _no_repeat((reading.number for reading in self.readings), "number of readings stands")
        _need(
            (self.reason is not None) == (self.state is ImageState.UNVERIFIABLE),
            "a reason stands at an unverifiable picture and only there",
        )


@dataclass(frozen=True, slots=True)
class LayerHead(_Contract):
    """What the server reads of a layer: numbers and closed words, no text of the document.

    languages and control_image are unknown to the child of the layer. The server adds them
    after the text recognition (dataclasses.replace), and require_head() misses them.
    revisions is the number of earlier states written out for a run of their own (05-22).
    """

    layer: Layer
    ok: bool
    pages: tuple[int, ...]
    saw_text: tuple[TextSeen, ...]
    page_images: tuple[PageImage, ...]
    images: tuple[ImageRecord, ...]
    control: StructureControl | ImageControl | None
    control_image: bool | None
    languages: tuple[OcrLanguage, ...]
    structure: tuple[StructureCount, ...]
    hits: tuple[RawHit, ...]
    revisions: int
    tool_version: str | None
    loaded_modules: tuple[str, ...]

    def _check(self) -> None:
        _rising(self.pages, "pages of a head")
        self._check_names()
        self._check_owner()
        if self.ok:
            self._check_whole()
        _no_repeat((seen.page for seen in self.saw_text), "saw_text names a page")
        _need({seen.page for seen in self.saw_text} <= {*self.pages, None}, "saw_text names a page nobody read")
        _no_repeat(((image.page, image.turn) for image in self.page_images), "page_images holds an image")
        _need({image.page for image in self.page_images} <= set(self.pages), "page_images of a page nobody read")
        self._check_images()

    def _check_names(self) -> None:
        version = self.tool_version
        _need(version is None or _VERSION.fullmatch(version) is not None, "tool_version has other characters")
        _need(
            all(_MODULE.fullmatch(name) for name in self.loaded_modules)
            and all(a < b for a, b in pairwise(self.loaded_modules)),
            "loaded_modules is no sorted list of plain names",
        )
        _no_repeat(self.languages, "languages names one")

    def _check_owner(self) -> None:
        """Each field belongs to certain layers; from any other layer it would be made up."""
        owners = {
            "pages": (*PAGE_LAYERS, Layer.RAW),
            "saw_text": (*_TEXT_LAYERS, Layer.OFFICE_TEXT),
            "page_images": (Layer.PIXEL,),
            "images": (Layer.EMBEDDED_IMAGES,),
            "control_image": _OCR_LAYERS,
            "languages": _OCR_LAYERS,
            "hits": (Layer.RAW,),
            "revisions": (Layer.RAW,),
        }
        for name, layers in owners.items():
            value = getattr(self, name)
            # False is an answer: the control image was not read.
            unused = value is None or (value is not False and not value)
            _need(self.layer in layers or unused, f"{name} does not belong to {self.layer}")
        wanted = {Layer.RAW: StructureControl, Layer.EMBEDDED_IMAGES: ImageControl}.get(self.layer)
        _need(
            self.control is None or (wanted is not None and isinstance(self.control, wanted)),
            f"control does not belong to {self.layer}",
        )

    def _check_whole(self) -> None:
        """A layer that says ok has answered everything it can know."""
        if self.layer in _TEXT_LAYERS:
            _need({seen.page for seen in self.saw_text} == set(self.pages), "saw_text does not cover the pages")
        if self.layer is Layer.OFFICE_TEXT:
            _need([seen.page for seen in self.saw_text] == [None], "saw_text of the office text is missing")
        if self.layer is Layer.PIXEL:
            wanted = {(page, turn) for page in self.pages for turn in READ_TURNS}
            _need(
                {(image.page, image.turn) for image in self.page_images} == wanted,
                "page_images do not cover the pages in both turns",
            )
        if self.layer in (Layer.RAW, Layer.EMBEDDED_IMAGES):
            _need(self.control is not None, f"control of {self.layer} is missing")
        if isinstance(self.control, StructureControl):
            counted = tuple(page.page for page in self.control.pages)
            _need(self.pages == counted, "pages and the control of the raw layer differ")
        old = any(count.word is StructureWord.OLD_REVISION for count in self.structure)
        _need(old or not self.revisions, "revisions without the finding old_revision")
        _need(
            self.layer not in PAGE_LAYERS or self.tool_version is not None,
            f"tool_version of {self.layer} is missing",
        )

    def _check_images(self) -> None:
        _no_repeat(((image.number, image.view) for image in self.images), "images holds a view")
        _no_repeat((reading.number for image in self.images for reading in image.readings), "number of readings stands")
        if isinstance(self.control, ImageControl):
            _need(
                self.control.image_count == len({image.number for image in self.images}),
                "image_count is not the number of pictures",
            )
        named = {count.reason for count in self.structure}
        _need(
            all(image.reason in named for image in self.images if image.reason is not None),
            "an unverifiable picture is no structure finding of its head",
        )


# --- the text of a layer, only for the judge ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextPiece(_Contract):
    """A piece of text with its place. boxes: one per RAW character, or none at all."""

    place: Place
    page: int | None
    norm: NormalizedText
    boxes: tuple[Box | None, ...] = field(repr=False)

    def _check(self) -> None:
        _at_least(self, 1, "page")
        offsets = self.norm.offsets
        _need(not self.boxes or not offsets or len(self.boxes) > offsets[-1], "boxes do not cover the raw text")
        if self.place is Place.IMAGE_PIXELS:
            boxed = bool(self.boxes) and all(
                self.boxes[at] is not None for char, at in zip(self.norm.text, offsets, strict=True) if char != " "
            )
            _need(self.page is not None and boxed, "image_pixels needs a page and a box for every character")


@dataclass(frozen=True, slots=True)
class LayerText(_Contract):
    """The text of a layer: the visible text once per page, and every other piece."""

    layer: Layer
    pages: tuple[TextPiece, ...]
    pieces: tuple[TextPiece, ...]

    def _check(self) -> None:
        _need(
            all(piece.page is not None and is_visible(piece.place) for piece in self.pages),
            "pages holds a text that is not the visible text of a page",
        )
        _no_repeat((piece.page for piece in self.pages), "pages holds a page")


# --- findings and the answer of the judge -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Finding(_Contract):
    """One finding. There is no field for what was found: value_id leads to it.

    place None is a hit nobody can place; is_visible() treats it as not visible.
    count is more than one for structure findings that a layer added up.
    """

    kind: FindingKind
    layer: Layer
    page: int | None
    rect: Box | None
    value_id: int | None
    structure: StructureWord | None
    reason: UnreadableReason | None
    match: MatchKind | None
    score: float | None
    place: Place | None
    # Run time only, see digest(): never in the protocol, the JSON or a log (D-05-06).
    digest: str | None = field(repr=False, metadata={"runtime_only": True})
    count: int

    def _check(self) -> None:
        _at_least(self, 1, "page", "count")
        _need(self.rect is None or self.page is not None, "rect of a finding without a page")
        _check_reason(self.structure, self.reason)
        value_side = {name: getattr(self, name) for name in ("value_id", "match", "score", "digest")}
        if self.kind is FindingKind.VALUE:
            for name, item in value_side.items():
                _need(item is not None, f"value finding without {name}")
            _need(self.structure is None, "value finding with a structure word")
            _need(self.score is None or 0 <= self.score <= 100, "score outside 0 to 100")
            _need(_DIGEST.fullmatch(self.digest or "") is not None, "digest is no digest")
        else:
            for name, item in (*value_side.items(), ("place", self.place)):
                _need(item is None, f"structure finding with {name}")
            _need(self.structure is not None, "structure finding without a structure word")
        _need(
            self.place is not Place.IMAGE_PIXELS or self.rect is not None,
            "image_pixels needs a page and a box",
        )

    def to_log(self) -> dict[str, str | int | None]:
        """Everything a log line may show."""
        return {"layer": self.layer, "page": self.page, "place": self.place, "value_id": self.value_id}


@dataclass(frozen=True, slots=True)
class PageNote(_Contract):
    """Something a person has to look at. It never changes the verdict and is never dropped."""

    word: NoteWord
    page: int | None

    def _check(self) -> None:
        _at_least(self, 1, "page")
        _need(self.word is not NoteWord.PAGE_WITHOUT_WORDS or self.page is not None, "page note without its page")


@dataclass(frozen=True, slots=True)
class Control(_Contract):
    """Whether a layer proved on this page that it can see."""

    layer: Layer
    page: int | None
    met: bool

    def _check(self) -> None:
        _at_least(self, 1, "page")


@dataclass(frozen=True, slots=True)
class ImageOutcome(_Contract):
    """What became of one ImageRecord. There is no word for "not read yet"."""

    number: int
    view: ImageView
    word: ImageWord


@dataclass(frozen=True, slots=True)
class JudgeAnswer(_Contract):
    """What the judge child answers. require_judge() holds it against the heads."""

    findings: tuple[Finding, ...]
    controls: tuple[Control, ...]
    notes: tuple[PageNote, ...]
    images: tuple[ImageOutcome, ...]
    loaded_modules: tuple[str, ...]

    def _check(self) -> None:
        _no_repeat(((one.layer, one.page) for one in self.controls), "controls answers a point")
        _no_repeat(((one.number, one.view) for one in self.images), "images holds a picture")
        _no_repeat((one for one in self.notes if one.word is NoteWord.PAGE_WITHOUT_WORDS), "notes holds a page")


@dataclass(frozen=True, slots=True)
class Answers(_Contract):
    """Everything the children of a run said. judge is None if it never answered."""

    heads: tuple[LayerHead, ...]
    judge: JudgeAnswer | None


# --- what the heads prove ---------------------------------------------------------------------------


def _head_of(heads: Iterable[LayerHead], layer: Layer) -> LayerHead | None:
    """The head of a layer that finished; one that did not proves nothing."""
    return next((head for head in heads if head.layer is layer and head.ok), None)


def _saw_text(head: LayerHead | None, page: int | None) -> bool | None:
    seen = () if head is None else (one.seen for one in head.saw_text if one.page == page)
    return next(iter(seen), None)


def _raw_page(heads: Iterable[LayerHead], page: int) -> RawPage | None:
    head = _head_of(heads, Layer.RAW)
    if head is None or not isinstance(head.control, StructureControl):
        return None
    return next((one for one in head.control.pages if one.page == page and one.kind is not PageKind.UNREAD), None)


def _is_uniform(heads: Iterable[LayerHead], page: int) -> bool | None:
    """Whether the page image is one colour in every turn; None if a turn is missing."""
    head = _head_of(heads, Layer.PIXEL)
    images = () if head is None else tuple(one for one in head.page_images if one.page == page)
    return all(one.uniform for one in images) if len(images) == len(READ_TURNS) else None


def _control_image_read(heads: Iterable[LayerHead], layer: Layer) -> bool:
    head = _head_of(heads, layer)
    return head is not None and head.control_image is True


def empty_state(page: int, heads: tuple[LayerHead, ...]) -> EmptyState:
    """Whether the layers agree that a page claimed to be empty is empty.

    | what the layers say                                        | outcome       |
    |------------------------------------------------------------|---------------|
    | one colour, no character anywhere, nothing drawn           | CONFIRMED     |
    | a picture or a line, no character, control image read      | WITHOUT_WORDS |
    | a character, or something seen that raw does not know      | BLIND         |
    | an answer is missing                                       | BLIND         |

    A page that draws a picture while its page image is one colour is BLIND as well: rule 5
    asks for a page image that shows something, and this one shows nothing of the picture.
    """
    raw = _raw_page(heads, page)
    uniform = _is_uniform(heads, page)
    seen = [_saw_text(_head_of(heads, layer), page) for layer in _TEXT_LAYERS]
    if raw is None or uniform is None or raw.has_glyphs or any(one is not False for one in seen):
        return EmptyState.BLIND
    if raw.has_image or raw.has_drawing:
        shown = not uniform and _control_image_read(heads, Layer.PIXEL)
        return EmptyState.WITHOUT_WORDS if shown else EmptyState.BLIND
    return EmptyState.CONFIRMED if uniform else EmptyState.BLIND


def structure_met(heads: tuple[LayerHead, ...], plan: LayerPlan) -> bool:
    """The positive control of the raw layer: it saw every page paint something.

    A blank page passes only as an empty page every other layer confirms, an unread one
    never. Another number of pages, a stream nobody could unpack or an office file without
    its main part make the layer blind.
    """
    head = _head_of(heads, Layer.RAW)
    if head is None or not isinstance(head.control, StructureControl) or head.control.damaged_streams:
        return False
    if plan.fmt is not FileFormat.PDF:
        return head.control.main_part is True
    if head.control.page_count != plan.page_count:
        return False
    for page in head.control.pages:
        if page.kind is PageKind.UNREAD:
            return False
        confirmed = page.page in plan.empty_pages and empty_state(page.page, heads) is EmptyState.CONFIRMED
        if page.kind is PageKind.BLANK and not confirmed:
            return False
    return True


def refuted_points(heads: tuple[LayerHead, ...], plan: LayerPlan) -> frozenset[Point]:
    """The controls that cannot be met, whatever the judge found: the heads refute them.

    The judge uses this for its answer (05-11), and require_judge() holds it against it.
    """
    refuted: set[Point] = set()
    if not structure_met(heads, plan):
        refuted.add((Layer.RAW, None))
    images = _head_of(heads, Layer.EMBEDDED_IMAGES)
    control = None if images is None else images.control
    matched = isinstance(control, ImageControl) and not control.unmatched
    if not matched or not _control_image_read(heads, Layer.EMBEDDED_IMAGES):
        refuted.add((Layer.EMBEDDED_IMAGES, None))
    if _saw_text(_head_of(heads, Layer.OFFICE_TEXT), None) is not True:
        refuted.add((Layer.OFFICE_TEXT, None))
    for page in plan.pages:
        refuted |= _refuted_on_page(page, heads, plan)
    return frozenset(refuted & set(plan.control_points()))


def _refuted_on_page(page: int, heads: tuple[LayerHead, ...], plan: LayerPlan) -> set[Point]:
    listed = page in (*plan.text_free_pages, *plan.empty_pages, *plan.wordless_pages)
    # A list claims that no layer reads a character here; everywhere else each of them has to.
    refuted: set[Point] = {
        (layer, page) for layer in _TEXT_LAYERS if _saw_text(_head_of(heads, layer), page) is not (not listed)
    }
    raw = _raw_page(heads, page)
    if listed and (raw is None or raw.has_glyphs):
        refuted.add((Layer.RAW, None))
    if page in plan.empty_pages:
        if empty_state(page, heads) is EmptyState.BLIND:
            refuted |= {(layer, page) for layer in PAGE_LAYERS}
    elif _is_uniform(heads, page) is not False:
        refuted.add((Layer.PIXEL, page))
    if not _control_image_read(heads, Layer.PIXEL):
        refuted.add((Layer.PIXEL, page))
    return refuted


def require_head(head: LayerHead, plan: LayerPlan) -> None:
    """Whether a head can carry a verdict at all; if not, the layer failed.

    A raw layer that saw another number of pages passes here: it is blind, not broken.
    """
    name = head.layer
    planned = next((one for one in plan.layers if one.layer is name), None)
    pages = _refuse(f"{name} is not planned") if planned is None else planned.pages
    _need(head.ok, f"{name} did not finish")
    _need(bool(head.loaded_modules), f"{name} does not name its modules")
    last = plan.page_count
    if isinstance(head.control, StructureControl):
        office = plan.fmt is not FileFormat.PDF
        _need((head.control.main_part is not None) == office, f"{name} answered for another format")
        _need(not office or not head.pages, f"{name} counted pages in an office file")
        last = max(last, head.control.page_count)
    else:
        _need(head.pages == pages, f"{name} read other pages than planned")
    used = [one.page for one in (*head.structure, *head.hits)]
    used += [draw.page for image in head.images for draw in image.draws]
    _need(all(page is None or page <= last for page in used), f"{name} names a page outside the file")
    _need(all(image.fmt is plan.fmt for image in head.images), f"{name} answered for another format")
    if name in _OCR_LAYERS:
        _need(set(head.languages) == set(OcrLanguage), f"{name} without a proof for every language")
        _need(head.control_image is not None, f"{name} without its control image")


def _missing_notes(judge: JudgeAnswer, heads: tuple[LayerHead, ...], plan: LayerPlan) -> bool:
    """Whether a page or a visible picture without words lacks its note."""
    wanted: Counter[tuple[NoteWord, int | None]] = Counter(
        (NoteWord.PAGE_WITHOUT_WORDS, page)
        for page in (*plan.empty_pages, *plan.wordless_pages)
        if page in plan.wordless_pages or empty_state(page, heads) is EmptyState.WITHOUT_WORDS
    )
    # Whole and mask of one picture make one note together, on every page that draws it.
    silent = {
        (image.number, page)
        for image in _records_without_words(judge, heads)
        if image.placed and image.view in (ImageView.WHOLE, ImageView.MASK)
        for page in ({draw.page for draw in image.draws} or {None})
    }
    wanted.update((NoteWord.IMAGE_WITHOUT_WORDS, page) for _, page in silent)
    return not wanted <= Counter((note.word, note.page) for note in judge.notes)


def _records_without_words(judge: JudgeAnswer, heads: tuple[LayerHead, ...]) -> list[ImageRecord]:
    silent = {(one.number, one.view) for one in judge.images if one.word is ImageWord.NO_WORDS}
    return [image for head in heads for image in head.images if (image.number, image.view) in silent]


def _missing_findings(judge: JudgeAnswer, heads: tuple[LayerHead, ...]) -> bool:
    """Whether something nobody can see on a page was passed over in silence."""
    hidden = [
        image
        for image in _records_without_words(judge, heads)
        if image.view in (ImageView.PREVIEW, ImageView.FRAME)
        or (not image.placed and image.view is not ImageView.COLOUR)
    ]
    unread = any(one.reason is UnreadableReason.IMAGE_UNREAD for one in judge.findings)
    found = {one.value_id for one in judge.findings if one.layer is Layer.RAW}
    met = {hit.value_id for head in heads for hit in head.hits if not is_visible(hit.place)}
    return bool(hidden and not unread) or not met <= found


def require_judge(judge: JudgeAnswer, heads: tuple[LayerHead, ...], plan: LayerPlan) -> None:
    """Whether the judge said everything the heads force it to say; if not, it failed."""
    _need(bool(judge.loaded_modules), "judge does not name its modules")
    points = set(plan.control_points())
    met = {(one.layer, one.page): one.met for one in judge.controls}
    _need(points <= met.keys(), "judge left out controls")
    # Beyond the plan it may only name the page on which the raw layer saw nothing.
    extra = {(layer, page) for layer, page in met.keys() - points if layer is not Layer.RAW or met[layer, page]}
    _need(not extra, "judge answers controls nobody planned")
    pages = {None, *plan.pages}
    layers = {planned.layer for planned in plan.layers}
    _need({one.page for one in judge.controls} <= pages, "judge answers controls outside the file")
    _need(all(one.page in pages and one.layer in layers for one in judge.findings), "judge has findings off the plan")
    _need({one.page for one in judge.notes} <= pages, "judge has notes outside the file")
    _need(not any(met[point] for point in refuted_points(heads, plan)), "judge calls refuted controls met")

    states = {(image.number, image.view): image.state for head in heads for image in head.images}
    words = {(one.number, one.view): one.word for one in judge.images}
    _need(states.keys() == words.keys(), "judge answers other images than there are")
    after = {
        ImageState.TO_READ: (ImageWord.READ, ImageWord.NO_WORDS),
        ImageState.UNIFORM: (ImageWord.UNIFORM,),
        ImageState.UNVERIFIABLE: (ImageWord.UNVERIFIABLE,),
    }
    _need(all(words[key] in after[state] for key, state in states.items()), "judge contradicts the state of images")
    _need(not _missing_notes(judge, heads, plan), "judge left out notes")
    _need(not _missing_findings(judge, heads), "judge left out findings")


# --- the verdict --------------------------------------------------------------------------------------


def _all_layers_ran(answers: Answers, plan: LayerPlan) -> bool:
    planned = sorted(one.layer for one in plan.layers)
    if not plan.complete or sorted(head.layer for head in answers.heads) != planned or answers.judge is None:
        return False
    try:
        for head in answers.heads:
            require_head(head, plan)
        require_judge(answers.judge, answers.heads, plan)
    except ValueError:
        return False
    return True


def _no_finding(answers: Answers, findings: tuple[Finding, ...]) -> bool:
    judged = () if answers.judge is None else answers.judge.findings
    return not findings and not judged and not any(head.structure for head in answers.heads)


def _all_controls_met(answers: Answers, plan: LayerPlan) -> bool:
    controls = () if answers.judge is None else answers.judge.controls
    return all(one.met for one in controls) and not refuted_points(answers.heads, plan)


def verdict_of(answers: Answers, findings: tuple[Finding, ...], plan: LayerPlan) -> Verdict:
    """The only place where a verdict comes into being.

    LEAK-03: an output is clean only if every planned layer ran, every one of them proved on
    every page that it can see, and none of them found anything, value or structure. Every
    other state is a word of its own that stops the output. There is no switch, no setting
    and no default that turns this off.

    A finding outranks a missing control, because it is the worse news. A layer that did not
    run outranks both: then nobody knows what else there is.
    """
    if not _all_layers_ran(answers, plan):
        return Verdict.FAILED
    if not _no_finding(answers, findings):
        return Verdict.LEAK
    if not _all_controls_met(answers, plan):
        return Verdict.BLIND
    return Verdict.CLEAN


# --- the result of a run --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Failure(_Contract):
    """Why a run failed. A cause of the whole run names no layer: none is to be made up."""

    cause: FailureCause
    layer: Layer | None

    def _check(self) -> None:
        _need(
            (self.cause in _CAUSES_OF_A_LAYER) == (self.layer is not None),
            f"{self.cause} and its layer do not fit",
        )


@dataclass(frozen=True, slots=True)
class LayerRun(_Contract):
    """A layer that ran, with the version of its engine for the report."""

    layer: Layer
    tool_version: str | None


@dataclass(frozen=True, slots=True)
class CheckResult(_Contract):
    """The result of a run. verdict comes from verdict_of(), or is FAILED with a cause.

    The record refuses a verdict its own fields contradict. It carries the plan for that:
    without it nobody could tell a whole run from half of one.
    """

    plan: LayerPlan
    verdict: Verdict
    findings: tuple[Finding, ...]
    controls: tuple[Control, ...]
    notes: tuple[PageNote, ...]
    layers: tuple[LayerRun, ...]
    failures: tuple[Failure, ...]

    def _check(self) -> None:
        verdict = self.verdict
        _need(bool(self.failures) == (verdict is Verdict.FAILED), "failures stand at failed and only there")
        if verdict is Verdict.FAILED:
            return
        ran = sorted(one.layer for one in self.layers)
        answered = {(one.layer, one.page) for one in self.controls}
        _need(
            self.plan.complete
            and ran == sorted(one.layer for one in self.plan.layers)
            and answered >= set(self.plan.control_points()),
            f"{verdict} after an incomplete run",
        )
        unmet = any(not one.met for one in self.controls)
        fits = {
            Verdict.CLEAN: not self.findings and not unmet,
            Verdict.LEAK: bool(self.findings),
            Verdict.BLIND: unmet and not self.findings,
        }
        _need(fits[verdict], f"{verdict} contradicts the findings or the controls")
        noted = {note.page for note in self.notes if note.word is NoteWord.PAGE_WITHOUT_WORDS}
        _need(set(self.plan.wordless_pages) <= noted, "a wordless page lost its note")
