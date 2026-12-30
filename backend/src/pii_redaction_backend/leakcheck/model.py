"""The contracts of the leak checker: closed words, frozen records, one verdict.

RED (plan 05-05): the fields and words are here, the rules between them are not.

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
import sys
import types
import typing
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Final

from pii_redaction_backend.leakcheck.normalize import NormalizedText

DIGEST_CHARS: Final = 16
# The two directions a picture is read in: as it stands, and turned by a quarter.
READ_TURNS: Final = (0, 90)
_MAX_NUMBER: Final = sys.float_info.max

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
LAYERS_OF_FORMAT: Final = {
    FileFormat.PDF: (*_TEXT_LAYERS, Layer.RAW, Layer.PIXEL, Layer.EMBEDDED_IMAGES),
    FileFormat.DOCX: (Layer.RAW, Layer.EMBEDDED_IMAGES, Layer.OFFICE_TEXT),
    FileFormat.ODT: (Layer.RAW, Layer.EMBEDDED_IMAGES, Layer.OFFICE_TEXT),
}


def is_visible(place: object) -> bool:
    """Whether a reader sees text at this place on the page.

    Everything else is not visible, no place and an unknown word included: there every
    hit counts, so the doubt leads to the stricter rule.
    """
    return True


# D-05-06: the digest exists at run time only, in the result inside the container. It never
# goes into the PDF of the protocol, the JSON or a log line: the digest of a short value can
# be guessed by trying all of them. Model of the function: digest() in tests/canaries.py.
def digest(value: str) -> str:
    """The first 16 hex characters of the sha256 of a found piece of text."""
    # A document can hold half of a surrogate pair; the checker must not end over it.
    return ""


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
        """Not there yet."""

    def _check(self) -> None:
        """The rules between the fields; a record without rules keeps this one."""


def to_answer(item: Any) -> Any:
    """A record as plain JSON types.

    For the files between server and jail only. The output holds what the record holds,
    values and digests included: it is no way into a log or a report (D-05-06).
    """
    return dataclasses.asdict(item)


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
    return kind(**data)


# --- the request --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Occurrence(_Contract):
    """One place of a value. Without a page: metadata and office files."""

    page: int | None
    rect: Box | None

    def _check(self) -> None:
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class ForbiddenValue(_Contract):
    """One searched value. value_id is its index in the request; every report uses only that."""

    value_id: int
    category: Category
    text: str = field(repr=False)
    accepted: tuple[Occurrence, ...]
    rejected: tuple[Occurrence, ...]

    def _check(self) -> None:
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class ExpectedValue(_Contract):
    """A text these layers have to find: proof that they can see at all."""

    text: str = field(repr=False)
    layers: tuple[Layer, ...]
    page: int | None

    def _check(self) -> None:
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class PlannedLayer(_Contract):
    """A layer of the run and the pages it reads; no pages for a layer on the whole file."""

    layer: Layer
    pages: tuple[int, ...]

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(range(1, self.page_count + 1))

    @property
    def complete(self) -> bool:
        """Whether every layer of the format reads every page it has to read."""
        return True

    def control_points(self) -> tuple[Point, ...]:
        """Every place the judge has to answer with met or not met."""
        return ()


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
        """Not there yet."""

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


# --- the head of a layer ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextSeen(_Contract):
    """Whether a layer read at least one character that is no white space."""

    page: int | None
    seen: bool

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class StructureCount(_Contract):
    """A structure finding as a layer reports it."""

    word: StructureWord
    reason: UnreadableReason | None
    page: int | None
    count: int

    def _check(self) -> None:
        """Not there yet."""

    def to_finding(self, layer: Layer) -> "Finding":
        raise ValueError("not there yet")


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
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class RawPage(_Contract):
    """What the content of one page paints. has_glyphs counts no white space."""

    page: int
    kind: PageKind
    has_glyphs: bool
    has_image: bool
    has_drawing: bool

    def _check(self) -> None:
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class StructureControl(_Contract):
    """The positive control of the raw layer. main_part belongs to office files only."""

    page_count: int
    pages: tuple[RawPage, ...]
    damaged_streams: int
    main_part: bool | None

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class ImageDraw(_Contract):
    """One place a page draws the picture at."""

    page: int
    matrix: Matrix

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""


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
        """Not there yet."""


# --- the text of a layer, only for the judge ------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextPiece(_Contract):
    """A piece of text with its place. boxes: one per RAW character, or none at all."""

    place: Place
    page: int | None
    norm: NormalizedText
    boxes: tuple[Box | None, ...] = field(repr=False)

    def _check(self) -> None:
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class LayerText(_Contract):
    """The text of a layer: the visible text once per page, and every other piece."""

    layer: Layer
    pages: tuple[TextPiece, ...]
    pieces: tuple[TextPiece, ...]

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""

    def to_log(self) -> dict[str, str | int | None]:
        """Everything a log line may show."""
        return dataclasses.asdict(self)


@dataclass(frozen=True, slots=True)
class PageNote(_Contract):
    """Something a person has to look at. It never changes the verdict and is never dropped."""

    word: NoteWord
    page: int | None

    def _check(self) -> None:
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class Control(_Contract):
    """Whether a layer proved on this page that it can see."""

    layer: Layer
    page: int | None
    met: bool

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""


@dataclass(frozen=True, slots=True)
class Answers(_Contract):
    """Everything the children of a run said. judge is None if it never answered."""

    heads: tuple[LayerHead, ...]
    judge: JudgeAnswer | None


# --- what the heads prove ---------------------------------------------------------------------------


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
    return EmptyState.CONFIRMED


def structure_met(heads: tuple[LayerHead, ...], plan: LayerPlan) -> bool:
    """The positive control of the raw layer: it saw every page paint something.

    A blank page passes only as an empty page every other layer confirms, an unread one
    never. Another number of pages, a stream nobody could unpack or an office file without
    its main part make the layer blind.
    """
    return True


def refuted_points(heads: tuple[LayerHead, ...], plan: LayerPlan) -> frozenset[Point]:
    """The controls that cannot be met, whatever the judge found: the heads refute them.

    The judge uses this for its answer (05-11), and require_judge() holds it against it.
    """
    return frozenset()


def require_head(head: LayerHead, plan: LayerPlan) -> None:
    """Whether a head can carry a verdict at all; if not, the layer failed.

    A raw layer that saw another number of pages passes here: it is blind, not broken.
    """


def require_judge(judge: JudgeAnswer, heads: tuple[LayerHead, ...], plan: LayerPlan) -> None:
    """Whether the judge said everything the heads force it to say; if not, it failed."""


# --- the verdict --------------------------------------------------------------------------------------


def verdict_of(answers: Answers, findings: tuple[Finding, ...], plan: LayerPlan) -> Verdict:
    """The only place where a verdict comes into being.

    LEAK-03: an output is clean only if every planned layer ran, every one of them proved on
    every page that it can see, and none of them found anything, value or structure. Every
    other state is a word of its own that stops the output. There is no switch, no setting
    and no default that turns this off.

    A finding outranks a missing control, because it is the worse news. A layer that did not
    run outranks both: then nobody knows what else there is.
    """
    return Verdict.CLEAN


# --- the result of a run --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Failure(_Contract):
    """Why a run failed. A cause of the whole run names no layer: none is to be made up."""

    cause: FailureCause
    layer: Layer | None

    def _check(self) -> None:
        """Not there yet."""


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
        """Not there yet."""
