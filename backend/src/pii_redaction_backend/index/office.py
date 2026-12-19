"""DOCX/ODT text stream with source anchors on the ORIGINAL file (plan 03-06, DOC-01, DOC-03).

Pure logic: no process start, no network. Only jailed children call this.

Anchors refer to the original src.<fmt>, not to the sanitized copy that
LibreOffice renders: what the redaction removes later (OLE objects, loading
fields, external targets) stands only in the original and must be shown
before (D-03-04, Pitfall 10); the original has passed the pre-check, and every
XML part is read here only through intake.xmlcheck.parse_part (no entity, no
DTD, no network) and with a byte counter per part and over all parts.

Every member of the package is listed in OfficeResult.parts. Every XML member
is parsed and walked: the known suffixes (.xml, .rels, .vml, .rdf) and every
other member whose first bytes are markup, so an unknown part is read, never
skipped (T-03-13, assumption A1 of 03-RESEARCH.md: the part list is not proven
complete, the leak zoo of phase 4 is the later check). A binary member (picture,
OLE blob) is only listed. A part that does not parse, carries a DOCTYPE or
exceeds a cap ends the run with ValueError, never with a silent skip.

The stream of a part is a depth-first walk in document order: attribute values
of the text bearing attribute list, then .text, then the children, then each
child's .tail. A character's anchor is (part, the NUMBER of the element in
element_table(root), slot, offset) with slot "text", "tail" or "@{ns}name"; a
tail anchor names the CHILD whose .tail the characters are. The number is the
identity, and it is the walk's own counter, checked per part against
len(element_table(root)). A path string is no identity: libxml2 numbers a step
per PREFIX while every reader selects per namespace URI, so two prefixes on one
URI make a canonical path resolve to the wrong element (AR-q8v-01, quick
261219-4j6). The readable label is path_of() at the open tree. The path is
still carried down while descending (_Walker._steps builds the paths of all
children of a parent in one pass) and asked of lxml only for the root of a part
and in the fallback for an unknown node kind, but no anchor carries it any
more; asking getpath() per element made lxml count the same-named
siblings over and over (quick 261218-q8v); synthetic characters (text:s,
text:tab, text:line-break, w:tab, w:br, w:cr and the line borders) have offset
None (stored as -1) and point to their element. elements holds per character
the position of an element in element_table(root) (document order, the order
of root.iter()): the element itself for text, attributes and synthetic
characters, and the PARENT for a tail, because the parent decides whether a
tail is shown (plan 03-07 sets the visibility through it).

Reading order of the units: main part, headers and footers in reference order,
footnotes, endnotes, comments, text boxes (mc:Choice and mc:Fallback as two
units), then every other part alphabetically.
"""

import posixpath
import re
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import IntEnum
from pathlib import Path
from typing import Any, Final, Literal

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned

from pii_redaction_backend.index.model import Anchor, Hint, HintType
from pii_redaction_backend.intake.limits import XML_MAX_PART_BYTES, ZIP_MAX_TOTAL_BYTES
from pii_redaction_backend.intake.verdict import Rejected
from pii_redaction_backend.intake.xmlcheck import READ_BLOCK, XML_SUFFIXES, parse_part
from pii_redaction_backend.intake.zipcheck import normalized_name

# The caps of the pre-check, not new numbers: one part as in xmlcheck, all parts as the ZIP total.
PART_READ_LIMIT: Final = XML_MAX_PART_BYTES
TOTAL_READ_LIMIT: Final = ZIP_MAX_TOTAL_BYTES
# Suffixes that are always XML; everything else is sniffed on its first bytes.
MARKUP_SUFFIXES: Final = (*XML_SUFFIXES, ".vml", ".rdf")
SNIFF_BYTES: Final = 64
# text:s c="n" beyond this gives this many spaces: whitespace only, it bounds the memory.
MAX_SPACE_RUN: Final = 1024
LINE: Final = "\n"
# An element in the default namespace cannot be named in an lxml path; this is the step it gets.
GENERIC_STEP: Final = "*"

_BOMS: Final = (
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\xef\xbb\xbf", "utf-8"),
    (b"\xfe\xff", "utf-16-be"),
    (b"\xff\xfe", "utf-16-le"),
)
_UNREADABLE: Final = (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, OSError, NotImplementedError, KeyError)

# Namespace -> short key; transitional and strict OOXML share a key, so the rules hold for both.
NAMESPACES: Final[dict[str, str]] = {
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main": "w",
    "http://purl.oclc.org/ooxml/wordprocessingml/main": "w",
    "http://schemas.microsoft.com/office/word/2012/wordml": "w15",
    "http://schemas.openxmlformats.org/markup-compatibility/2006": "mc",
    "http://schemas.openxmlformats.org/drawingml/2006/main": "a",
    "http://purl.oclc.org/ooxml/drawingml/main": "a",
    "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing": "wp",
    "http://purl.oclc.org/ooxml/drawingml/wordprocessingDrawing": "wp",
    "http://schemas.openxmlformats.org/drawingml/2006/picture": "pic",
    "http://purl.oclc.org/ooxml/drawingml/picture": "pic",
    "http://schemas.microsoft.com/office/word/2010/wordprocessingShape": "wps",
    "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup": "wpg",
    "http://schemas.openxmlformats.org/drawingml/2006/diagram": "dgm",
    "http://schemas.openxmlformats.org/drawingml/2006/chart": "c",
    "urn:schemas-microsoft-com:vml": "v",
    "urn:schemas-microsoft-com:office:office": "o",
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships": "r",
    "http://purl.oclc.org/ooxml/officeDocument/relationships": "r",
    "http://schemas.openxmlformats.org/package/2006/relationships": "pr",
    "http://schemas.openxmlformats.org/package/2006/metadata/core-properties": "cp",
    "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties": "ep",
    "http://purl.oclc.org/ooxml/officeDocument/extendedProperties": "ep",
    "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties": "cust",
    "http://purl.oclc.org/ooxml/officeDocument/customProperties": "cust",
    "http://purl.org/dc/elements/1.1/": "dc",
    "urn:oasis:names:tc:opendocument:xmlns:office:1.0": "office",
    "urn:oasis:names:tc:opendocument:xmlns:text:1.0": "text",
    "urn:oasis:names:tc:opendocument:xmlns:style:1.0": "style",
    "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0": "draw",
    "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0": "svg",
    "urn:oasis:names:tc:opendocument:xmlns:meta:1.0": "meta",
    "http://www.w3.org/1999/xlink": "xlink",
}
# Namespaces of the office formats themselves: there only the attributes below carry text.
# Any other namespace (custom XML data, unknown parts) gives every attribute value to the stream.
OFFICE_NAMESPACE_ROOTS: Final = (
    "http://schemas.openxmlformats.org/",
    "http://purl.oclc.org/ooxml/",
    "http://schemas.microsoft.com/office/",
    "urn:schemas-microsoft-com:",
    "urn:oasis:names:tc:opendocument:",
    "http://www.w3.org/",
    "http://purl.org/dc/",
    "http://openoffice.org/",
    "http://www.openoffice.org/",
    "urn:org:documentfoundation:",
    "http://libreoffice.org/",
)
# Attribute (short name) -> elements it carries text on; None means on any element.
TEXT_ATTRIBUTES: Final[dict[str, frozenset[str] | None]] = {
    "w:instr": None,  # w:fldSimple field code
    "w:val": frozenset({"w:alias", "w:tag", "w:docVar", "w:default", "w:statusText", "w:helpText", "w:listEntry"}),
    "w:name": frozenset({"w:docVar"}),
    "w:author": None,  # comments and tracked changes
    "w:initials": None,
    "w15:author": None,  # people.xml
    "w15:userId": None,
    "descr": None,  # alternative text of drawings
    "title": None,
    "alt": None,  # VML alternative text
    "o:title": None,
    "name": frozenset({"cust:property"}),
    "text:string-value": None,
    "text:string-value-if-true": None,
    "text:string-value-if-false": None,
    "text:description": None,
    "office:string-value": None,
    "office:date-value": None,
    "office:time-value": None,
    "xlink:href": frozenset({"text:a", "draw:a"}),
}
# Paragraphs end in a line border, always.
PARAGRAPHS: Final = frozenset({"w:p", "text:p", "text:h", "a:p"})
# Namespaces whose elements run inline (runs, spans); elements of any other namespace are blocks.
INLINE_KEYS: Final = frozenset({"w", "text", "a"})
# Inline namespace, but a variant of its own (deleted text, field codes): bordered like a block.
BORDERED: Final = frozenset({"w:del", "w:moveFrom", "w:instrText", "w:delInstrText"})
# Characters an element stands for without own source text; (parent required or None, text).
SYNTHETIC: Final[dict[str, tuple[str | None, str]]] = {
    "w:tab": ("w:r", "\t"),
    "w:br": ("w:r", LINE),
    "w:cr": ("w:r", LINE),
    "w:noBreakHyphen": ("w:r", "-"),
    "w:softHyphen": ("w:r", "­"),
    "text:tab": (None, "\t"),
    "text:line-break": (None, LINE),
}
TEXT_S: Final = "text:s"
EXTERNAL: Final = "External"


class Bucket(IntEnum):
    """The reading order of the units."""

    MAIN = 0
    HEADER_FOOTER = 1
    FOOTNOTES = 2
    ENDNOTES = 3
    COMMENTS = 4
    TEXT_BOXES = 5
    REST = 6


def _note_bucket(element: Any) -> Bucket:
    return Bucket.ENDNOTES if _attribute(element, "text:note-class") == "endnote" else Bucket.FOOTNOTES


# Subtrees that become units of their own (once; a split inside a split stays where it is).
SPLITS: Final[dict[str, Callable[[Any], Bucket]]] = {
    "mc:Choice": lambda _el: Bucket.TEXT_BOXES,
    "mc:Fallback": lambda _el: Bucket.TEXT_BOXES,
    "w:txbxContent": lambda _el: Bucket.TEXT_BOXES,
    "draw:text-box": lambda _el: Bucket.TEXT_BOXES,
    "office:annotation": lambda _el: Bucket.COMMENTS,
    "text:note": _note_bucket,
    **dict.fromkeys(
        (
            "style:header",
            "style:header-left",
            "style:header-first",
            "style:footer",
            "style:footer-left",
            "style:footer-first",
        ),
        lambda _el: Bucket.HEADER_FOOTER,
    ),
}
# DOCX relation types (suffix of the type URI) -> bucket of the target part.
RELATION_BUCKETS: Final[dict[str, Bucket]] = {
    "/header": Bucket.HEADER_FOOTER,
    "/footer": Bucket.HEADER_FOOTER,
    "/footnotes": Bucket.FOOTNOTES,
    "/endnotes": Bucket.ENDNOTES,
    "/comments": Bucket.COMMENTS,
}
OFFICE_DOCUMENT: Final = "/officeDocument"
DOCX_MAIN: Final = "word/document.xml"
ODT_MAIN: Final = "content.xml"
ROOT_RELS: Final = "_rels/.rels"


@dataclass(frozen=True, slots=True)
class XmlUnit:
    """One unit of the stream: characters, one anchor and one element position per character."""

    part: str
    chars: str
    anchors: list[Anchor]
    elements: list[int]


@dataclass(frozen=True, slots=True)
class OfficeResult:
    """Units in reading order, every member name, the hints and the parsed roots per XML part."""

    fmt: str
    units: list[XmlUnit]
    parts: list[str]
    hints: list[Hint]
    trees: dict[str, Any] = field(repr=False)


def _error(what: str) -> ValueError:
    return ValueError(f"office {what}")


def short_name(name: str) -> str:
    """Clark name -> short key name (w:t); an unknown namespace gives ?:local, no namespace the bare name."""
    if not name.startswith("{"):
        return name
    uri, _, local = name[1:].partition("}")
    return f"{NAMESPACES.get(uri, '?')}:{local}"


def _tag(element: Any) -> str:
    tag = element.tag
    return short_name(tag) if isinstance(tag, str) else ""


def _attribute(element: Any, name: str) -> str | None:
    for key, value in element.attrib.items():
        if short_name(key) == name:
            return value
    return None


def _office_namespace(name: str, *, bare: bool) -> bool:
    """Whether a Clark name lies in an office namespace; bare is the answer for a name without one."""
    if not name.startswith("{"):
        return bare
    return name[1:].startswith(OFFICE_NAMESPACE_ROOTS)


def _step_key(child: Any) -> str | None:
    """The step libxml2 counts a child under, without its index; None for an unknown node kind.

    The key is PREFIX plus local name, never the Clark name: libxml2 counts per prefix, so two
    prefixes on one URI are counted apart (measured 18.12.2026). An element in the default
    namespace cannot be named in a path at all and becomes the generic step. A comment and a
    processing instruction are each counted on their own axis, the second per target; neither of
    them shifts an element number. No element name can look like one of these steps, so the step
    text itself is a safe key.
    """
    tag = child.tag
    if isinstance(tag, str):
        if not tag.startswith("{"):
            return tag  # no namespace at all: its own key, apart from the default namespace
        prefix = child.prefix
        local = tag[1:].partition("}")[2]
        return GENERIC_STEP if prefix is None else f"{prefix}:{local}"
    if tag is etree.Comment:
        return "comment()"
    if tag is etree.ProcessingInstruction:
        return f"processing-instruction('{child.target}')"
    return None


def element_table(root: Any) -> list[Any]:
    """Every node of a part in document order; XmlUnit.elements are positions in this list."""
    return list(root.iter())


def path_of(root: Any, number: int) -> str:
    """The readable LABEL of an element number, taken from the open tree. NEVER an identity.

    A label is for a human to read: the review page (phase 9) and the protocol (phase 11) have the
    tree or the rendered image in front of them and ask for one label at a time, never millions.
    It must not become an identity again, and this is why: libxml2 numbers a path step per PREFIX
    while XPath selects per namespace URI, so with two prefixes on one URI the path lxml writes
    for the third child (`/a:root/a:x[2]`) resolves, canonical form and a single hit, to the
    SECOND child (AR-q8v-01, measured 18.12.2026). The label of such an element therefore points
    elsewhere when anyone resolves it, and that stays without consequence only as long as nobody
    does; the gate test_no_product_code_resolves_an_anchor_path holds that second line.
    """
    return root.getroottree().getpath(element_table(root)[number])


def path_namespaces(root: Any) -> dict[str, str]:
    """Prefix -> namespace of every prefixed element; the map getpath() paths resolve with.

    A prefix bound to two namespaces would make a path ambiguous: ValueError.
    """
    found: dict[str, str] = {}
    for element in root.iter():
        prefix = getattr(element, "prefix", None)
        tag = element.tag
        if not prefix or not isinstance(tag, str) or not tag.startswith("{"):
            continue
        uri = tag[1:].partition("}")[0]
        if found.setdefault(prefix, uri) != uri:
            raise _error("prefix bound to two namespaces")
    return found


# -- reading -------------------------------------------------------------------------------------


@dataclass(slots=True)
class _Reader:
    archive: zipfile.ZipFile
    total: int = 0

    def read(self, info: zipfile.ZipInfo) -> bytes:
        """A member read in blocks with a counter, against the part cap and the total cap."""
        if info.file_size > PART_READ_LIMIT:
            raise _error("part over the read cap")
        blocks: list[bytes] = []
        read = 0
        with self.archive.open(info) as stream:
            while block := stream.read(READ_BLOCK):
                read += len(block)
                self.total += len(block)
                if read > PART_READ_LIMIT:
                    raise _error("part over the read cap")
                if self.total > TOTAL_READ_LIMIT:
                    raise _error("package over the read cap")
                blocks.append(block)
        return b"".join(blocks)

    def head(self, info: zipfile.ZipInfo) -> bytes:
        with self.archive.open(info) as stream:
            return stream.read(SNIFF_BYTES)


def _looks_like_markup(head: bytes) -> bool:
    for bom, encoding in _BOMS:
        if head.startswith(bom):
            text = head[len(bom) :].decode(encoding, errors="ignore")
            break
    else:
        text = head.decode("utf-8", errors="ignore")
    return text.lstrip(" \t\r\n\x00").startswith("<")


def _parse(data: bytes) -> Any:
    try:
        return parse_part(data)
    except Rejected as refused:
        raise _error(f"part refused ({refused.verdict})") from None


def _read_package(path: Path) -> tuple[list[str], dict[str, Any]]:
    try:
        with zipfile.ZipFile(path) as archive:
            infos = [info for info in archive.infolist() if not info.is_dir()]
            seen: set[str] = set()
            for info in infos:
                key = normalized_name(info.filename)
                if key in seen:
                    raise _error("member names collide")
                seen.add(key)
            reader = _Reader(archive)
            trees: dict[str, Any] = {}
            for info in infos:
                name = info.filename
                if name.lower().endswith(MARKUP_SUFFIXES) or _looks_like_markup(reader.head(info)):
                    trees[name] = _parse(reader.read(info))
            return [info.filename for info in infos], trees
    except _UNREADABLE:
        raise _error("package unreadable") from None


# -- walking -------------------------------------------------------------------------------------


@dataclass(slots=True)
class _Draft:
    part: str
    bucket: Bucket
    rank: int
    seq: int
    chars: list[str] = field(default_factory=list)
    anchors: list[Anchor] = field(default_factory=list)
    elements: list[int] = field(default_factory=list)

    def add(self, text: str, anchor_of: Callable[[int], Anchor], element: int) -> None:
        for offset, char in enumerate(text):
            self.chars.append(char)
            self.anchors.append(anchor_of(offset))
            self.elements.append(element)

    def synthetic(self, text: str, anchor: Anchor, element: int) -> None:
        for char in text:
            self.chars.append(char)
            self.anchors.append(anchor)
            self.elements.append(element)

    def border(self, anchor: Anchor, element: int) -> None:
        """A line border unless the unit is empty or already ends in one."""
        if self.chars and self.chars[-1] != LINE:
            self.synthetic(LINE, anchor, element)


@dataclass(slots=True)
class _Walker:
    part: str
    rank: int
    tree: Any
    drafts: list[_Draft]
    counter: list[int]
    index: int = -1

    def new_draft(self, bucket: Bucket) -> _Draft:
        draft = _Draft(self.part, bucket, self.rank, self.counter[0])
        self.counter[0] += 1
        self.drafts.append(draft)
        return draft

    def walk(self, element: Any, draft: _Draft, split: bool, path: str) -> int:
        """Walk one node into draft (or a new unit); returns its position in the element table.

        That position IS the identity every anchor of this node carries. The tail anchors of a
        child carry the number of the CHILD (the characters are its .tail), while the element
        column of the unit keeps naming this node, the parent, because the parent decides whether
        a tail is shown (plan 03-07).

        The path still comes from above and is never asked of lxml again (_steps builds the paths
        of all children of a parent in one pass); since quick 261219-4j6 no anchor carries it any
        more, see the note at _steps.
        """
        self.index += 1
        own = self.index
        name = _tag(element)
        if not split and name in SPLITS:
            draft = self.new_draft(SPLITS[name](element))
            split = True
        if not isinstance(element.tag, str):  # comment, processing instruction
            text = element.text or ""
            draft.add(text, lambda offset: Anchor(self.part, own, "text", offset), own)
            return own
        block = name in PARAGRAPHS or name in BORDERED or name.partition(":")[0] not in INLINE_KEYS
        element_anchor = Anchor(self.part, own, "text", None)
        if block:
            draft.border(element_anchor, own)
        self._attributes(element, name, draft, own)
        self._synthetic(element, name, element_anchor, draft, own)
        draft.add(element.text or "", lambda offset: Anchor(self.part, own, "text", offset), own)
        children = list(element)
        for child, _child_path in zip(children, self._steps(children, path), strict=True):
            child_own = self.walk(child, draft, split, _child_path)
            tail = child.tail or ""
            if tail:
                # The one place where an anchor names another node than own: the tail belongs to
                # the CHILD, the element column below keeps the parent.
                draft.add(tail, lambda offset, c=child_own: Anchor(self.part, c, "tail", offset), own)
        if name in PARAGRAPHS:
            draft.synthetic(LINE, element_anchor, own)
        elif block:
            draft.border(element_anchor, own)
        return own

    def _steps(self, children: list[Any], path: str) -> list[str]:
        """The path of every child in ONE pass per parent, after the measured getpath rules.

        Measured on 18.12.2026 against lxml 6.1.3 / libxml2 2.11.9 and held as literals by
        tests/test_index_office_paths.py; a library change surfaces there, not here.

        Since quick 261219-4j6 NO consumer is left: the anchor names a number and the readable
        label comes from path_of() at the open tree. The pass is kept because removing it, with
        the path carried down and the getpath fallback below, is a change of its own; that it has
        become superfluous is recorded in the deferred items of phase 03.
        """
        keys = [_step_key(child) for child in children]
        counted: dict[str, int] = {}
        for key in keys:
            if key is not None:
                counted[key] = counted.get(key, 0) + 1
        # A `*` step is numbered among ALL element siblings, so the elements are counted apart.
        elements = sum(1 for child in children if isinstance(child.tag, str))
        seen: dict[str, int] = {}
        place = 0
        found: list[str] = []
        for child, key in zip(children, keys, strict=True):
            if isinstance(child.tag, str):
                place += 1
            if key is None:
                # The one getpath left in the walk: a node kind we do not know. parse_part lets no
                # entity and no DOCTYPE through (proven in test_index_office_paths.py), so nothing
                # is expected here; the fallback keeps the old form for whatever may still come.
                found.append(self.tree.getpath(child))
                continue
            seen[key] = seen.get(key, 0) + 1
            if key == GENERIC_STEP:
                step = GENERIC_STEP if elements == 1 else f"{GENERIC_STEP}[{place}]"
            elif counted[key] == 1:
                step = key
            else:
                step = f"{key}[{seen[key]}]"
            found.append(f"{path}/{step}")
        return found

    def _attributes(self, element: Any, name: str, draft: _Draft, own: int) -> None:
        for key, value in element.attrib.items():
            if not value or not self._carries_text(element, name, key):
                continue
            slot = f"@{key}"
            draft.add(value, lambda offset, s=slot: Anchor(self.part, own, s, offset), own)
            draft.synthetic(LINE, Anchor(self.part, own, slot, None), own)

    @staticmethod
    def _carries_text(element: Any, name: str, key: str) -> bool:
        if name == "pr:Relationship":
            return key == "Target" and element.get("TargetMode") == EXTERNAL
        # An element without namespace is custom data; an attribute without one belongs to its element.
        if not (_office_namespace(element.tag, bare=False) and _office_namespace(key, bare=True)):
            return True  # custom data: every attribute value
        allowed = TEXT_ATTRIBUTES.get(short_name(key), frozenset())
        return allowed is None or name in allowed

    @staticmethod
    def _synthetic(element: Any, name: str, anchor: Anchor, draft: _Draft, own: int) -> None:
        if name == TEXT_S:
            draft.synthetic(" " * _space_count(element), anchor, own)
            return
        rule = SYNTHETIC.get(name)
        if rule is None:
            return
        parent, text = rule
        if parent is None or (element.getparent() is not None and _tag(element.getparent()) == parent):
            draft.synthetic(text, anchor, own)


def _space_count(element: Any) -> int:
    raw = _attribute(element, "text:c")
    try:
        count = int(raw) if raw is not None else 1
    except ValueError:
        count = 1
    return min(max(count, 1), MAX_SPACE_RUN)


# -- order of the parts --------------------------------------------------------------------------


def _relations(trees: dict[str, Any], part: str) -> list[tuple[str, str, str]]:
    """(id, type, target part) of the internal relations of a part, targets resolved to member names."""
    folder, base = posixpath.split(part)
    rels = posixpath.join(folder, "_rels", f"{base}.rels")
    root = trees.get(rels)
    if root is None:
        return []
    found: list[tuple[str, str, str]] = []
    for relation in root:
        if _tag(relation) != "pr:Relationship" or relation.get("TargetMode") == EXTERNAL:
            continue
        target = relation.get("Target") or ""
        resolved = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(folder, target))
        found.append((relation.get("Id") or "", relation.get("Type") or "", resolved))
    return found


def _by_key(names: list[str], wanted: str) -> str | None:
    key = normalized_name(wanted)
    return next((name for name in names if normalized_name(name) == key), None)


def _docx_plan(trees: dict[str, Any]) -> tuple[str | None, dict[str, tuple[Bucket, int]]]:
    names = list(trees)
    main_target = next(
        (target for _, kind, target in _relations(trees, "") if kind.endswith(OFFICE_DOCUMENT)), DOCX_MAIN
    )
    main = _by_key(names, main_target)
    plan: dict[str, tuple[Bucket, int]] = {}
    if main is None:
        return None, plan
    relations = _relations(trees, main)
    by_id = {rid: target for rid, _, target in relations}
    order: list[str] = []
    for element in trees[main].iter():
        if _tag(element) in ("w:headerReference", "w:footerReference"):
            target = by_id.get(_attribute(element, "r:id") or "")
            if target is not None and target not in order:
                order.append(target)
    for _, kind, target in relations:
        bucket = next((b for suffix, b in RELATION_BUCKETS.items() if kind.endswith(suffix)), None)
        member = _by_key(names, target)
        if bucket is None or member is None:
            continue
        rank = order.index(target) if target in order else len(order) + sorted(names).index(member)
        plan[member] = (bucket, rank)
    return main, plan


def _part_order(fmt: str, trees: dict[str, Any]) -> list[tuple[str, Bucket, int]]:
    """(part, base bucket, rank) for every parsed part, in walking order."""
    if fmt == "docx":
        main, plan = _docx_plan(trees)
    else:
        main, plan = (ODT_MAIN if ODT_MAIN in trees else None), {}
    order: list[tuple[str, Bucket, int]] = []
    if main is not None:
        order.append((main, Bucket.MAIN, 0))
    order += sorted(((part, *where) for part, where in plan.items()), key=lambda item: (item[1], item[2]))
    done = {part for part, _, _ in order}
    order += [(part, Bucket.REST, 0) for part in sorted(trees) if part not in done]
    return order


def _units(fmt: str, trees: dict[str, Any]) -> list[XmlUnit]:
    drafts: list[_Draft] = []
    counter = [0]
    for rank, (part, bucket, _sub) in enumerate(_part_order(fmt, trees)):
        root = trees[part]
        path_namespaces(root)
        tree = root.getroottree()
        walker = _Walker(part, rank, tree, drafts, counter)
        draft = walker.new_draft(bucket)
        # One getpath per PART, for the root only: that way the root form is lxml's own, `/*`
        # in the default namespace included. Everything below it is carried down.
        walker.walk(root, draft, split=False, path=tree.getpath(root))
        # The numbers the anchors carry are positions in element_table(root), counted by the walk
        # itself. If the walk ever saw another number of nodes than the table holds, every number
        # behind the difference would name the wrong element: refuse, never correct silently.
        if walker.index + 1 != len(element_table(root)):
            raise _error("walk counted other nodes than the element table")
    drafts.sort(key=lambda d: (d.bucket, d.rank, d.seq))
    return [XmlUnit(d.part, "".join(d.chars), d.anchors, d.elements) for d in drafts if d.chars]


def office_units(path: Path, fmt: Literal["docx", "odt"]) -> OfficeResult:
    """Read the original package: units with anchors, every member name, hints, parsed roots."""
    if fmt not in ("docx", "odt"):
        raise _error("format unknown")
    parts, trees = _read_package(path)
    result = OfficeResult(fmt=fmt, units=_units(fmt, trees), parts=parts, hints=[], trees=trees)
    return replace(result, hints=office_hints(result))


# -- hints (D-03-04 broad): words and counts, never text, never a place -------------------------

TRACKED_DOCX: Final = frozenset(
    {
        "w:ins",
        "w:del",
        "w:moveFrom",
        "w:moveTo",
        "w:rPrChange",
        "w:pPrChange",
        "w:sectPrChange",
        "w:tblPrChange",
        "w:tblPrExChange",
        "w:trPrChange",
        "w:tcPrChange",
        "w:tblGridChange",
        "w:numberingChange",
        "w:cellIns",
        "w:cellDel",
        "w:cellMerge",
    }
)
# Fields of the document properties that can name a person or carry free text. The producing
# program (app.xml Application, meta:generator), dates, counts and the template name are not
# listed: a file with only those is the counterpart and must give no hint. Beyond the plan's
# list (creator, last modified by, company, manager, initial creator) the free text fields title,
# subject, description, keywords and category are listed too: they are typed by a person and
# often hold a name or a file number (Leckrate 0 before fewer hints).
PERSONAL_PROPERTIES: Final[dict[str, frozenset[str]]] = {
    "cp:coreProperties": frozenset(
        {"dc:creator", "cp:lastModifiedBy", "dc:title", "dc:subject", "dc:description", "cp:keywords", "cp:category"}
    ),
    "ep:Properties": frozenset({"ep:Company", "ep:Manager", "ep:HyperlinkBase"}),
    "office:document-meta": frozenset(
        {
            "meta:initial-creator",
            "dc:creator",
            "meta:printed-by",
            "dc:title",
            "dc:subject",
            "dc:description",
            "meta:keyword",
            "meta:user-defined",
        }
    ),
}
# Every entry counts in these parts: custom properties and the people of the tracked changes.
EVERY_ENTRY: Final[dict[str, str]] = {"cust:Properties": "cust:property", "w15:people": "w15:person"}
DRAWING_KEYS: Final = frozenset({"wp", "pic", "a", "wps", "wpg", "v", "dgm", "c"})
ALT_ATTRIBUTES: Final = frozenset({"descr", "title", "alt", "o:title"})
ODF_ALT: Final = frozenset({"svg:title", "svg:desc"})
ODF_FIELD_VALUES: Final = frozenset(
    {"office:string-value", "office:value", "office:date-value", "office:time-value", "office:boolean-value"}
)
DOCX_HIDDEN_PARTS: Final = (
    re.compile(r"word/glossary/[^/]+\.xml"),
    re.compile(r"customxml/item\d+\.xml"),
    re.compile(r"word/charts/[^/]+\.xml"),
    re.compile(r"word/diagrams/drawing\d*\.xml"),
    re.compile(r"docprops/thumbnail\.[a-z]+"),
)
ODT_HIDDEN_PARTS: Final = (re.compile(r"thumbnails/.+"),)
CHART_CACHES: Final = frozenset({"c:strCache", "c:numCache", "c:multiLvlStrCache"})
HEADER_FOOTER_PART: Final = re.compile(r"(.*/)?(header|footer)\d*\.xml")
DOCX_EMBEDDED: Final = re.compile(r".*/(embeddings|activex)/.+")
ODT_OBJECT: Final = re.compile(r"object \d+")
ODT_PACKAGE_FILES: Final = ("mimetype", "meta-inf/")
HINT_ORDER: Final = (
    HintType.COMMENTS,
    HintType.TRACKED_CHANGES,
    HintType.DOCUMENT_PROPERTIES,
    HintType.EMBEDDED_OBJECT,
    HintType.ALT_TEXT,
    HintType.FIELD_CODE,
    HintType.HIDDEN_PART,
)


def _filled(element: Any) -> bool:
    return bool("".join(element.itertext()).strip())


def _elements(trees: dict[str, Any]) -> list[tuple[str, Any]]:
    return [(_tag(element), element) for root in trees.values() for element in root.iter()]


def _count_comments(fmt: str, elements: list[tuple[str, Any]]) -> int:
    wanted = "w:comment" if fmt == "docx" else "office:annotation"
    return sum(1 for name, _ in elements if name == wanted)


def _count_tracked(fmt: str, elements: list[tuple[str, Any]]) -> int:
    if fmt == "docx":
        return sum(1 for name, _ in elements if name in TRACKED_DOCX)
    return sum(1 for name, _ in elements if name == "text:changed-region")


def _count_properties(trees: dict[str, Any]) -> int:
    count = 0
    for root in trees.values():
        kind = _tag(root)
        if kind in EVERY_ENTRY:
            count += sum(1 for element in root.iter() if _tag(element) == EVERY_ENTRY[kind])
        elif kind in PERSONAL_PROPERTIES:
            fields = PERSONAL_PROPERTIES[kind]
            count += sum(1 for element in root.iter() if _tag(element) in fields and _filled(element))
    return count


def _count_embedded(fmt: str, parts: list[str]) -> int:
    names = [normalized_name(part) for part in parts]
    if fmt == "docx":
        return sum(1 for name in names if DOCX_EMBEDDED.fullmatch(name))
    return len(
        {name.partition("/")[0] for name in names if "/" in name and ODT_OBJECT.fullmatch(name.partition("/")[0])}
    )


def _count_alt(fmt: str, elements: list[tuple[str, Any]]) -> int:
    if fmt == "odt":
        return sum(1 for name, element in elements if name in ODF_ALT and _filled(element))
    count = 0
    for name, element in elements:
        if name.partition(":")[0] not in DRAWING_KEYS:
            continue
        if any(value.strip() and short_name(key) in ALT_ATTRIBUTES for key, value in element.attrib.items()):
            count += 1
    return count


def _count_fields(fmt: str, elements: list[tuple[str, Any]]) -> int:
    if fmt == "odt":
        return sum(
            1
            for name, element in elements
            if name.startswith("text:") and any(short_name(key) in ODF_FIELD_VALUES for key in element.attrib)
        )
    return sum(1 for name, element in elements if _docx_field(name, element))


def _docx_field(name: str, element: Any) -> bool:
    """A simple field, the begin of a complex field, or a content control with alias or tag."""
    if name == "w:fldSimple":
        return True
    if name == "w:fldChar":
        return _attribute(element, "w:fldCharType") == "begin"
    if name == "w:sdtPr":
        return any(
            _tag(child) in ("w:alias", "w:tag") and bool((_attribute(child, "w:val") or "").strip())
            for child in element
        )
    return False


def _docx_referenced(trees: dict[str, Any]) -> set[str]:
    referenced: set[str] = set()
    for rels in trees:
        folder, base = posixpath.split(rels)
        if posixpath.basename(folder) != "_rels" or not base.endswith(".rels"):
            continue
        source = posixpath.join(posixpath.dirname(folder), base.removesuffix(".rels"))
        referenced.update(normalized_name(target) for _, _, target in _relations(trees, source))
    return referenced


def _hidden_docx(trees: dict[str, Any], parts: list[str], elements: list[tuple[str, Any]]) -> int:
    hidden: set[str] = set()
    for part in parts:
        name = normalized_name(part)
        if any(rule.fullmatch(name) for rule in DOCX_HIDDEN_PARTS):
            is_chart = name.startswith("word/charts/")
            root = trees.get(part)
            if not is_chart or (root is not None and any(_tag(el) in CHART_CACHES for el in root.iter())):
                hidden.add(name)
    referenced = _docx_referenced(trees)
    for part in parts:
        name = normalized_name(part)
        if name == "[content_types].xml" or name.endswith(".rels") or HEADER_FOOTER_PART.fullmatch(name):
            continue
        if name not in referenced:
            hidden.add(name)
    settings = sum(1 for tag, _ in elements if tag in ("w:docVar", "w:attachedTemplate"))
    return len(hidden) + settings


def _hidden_odt(trees: dict[str, Any], parts: list[str]) -> int:
    hidden = {normalized_name(p) for p in parts if any(r.fullmatch(normalized_name(p)) for r in ODT_HIDDEN_PARTS)}
    manifest = next((root for part, root in trees.items() if normalized_name(part) == "meta-inf/manifest.xml"), None)
    listed: list[str] = []
    if manifest is not None:
        for element in manifest.iter():
            path = next((value for key, value in element.attrib.items() if key.endswith("}full-path")), None)
            if path and path != "/":
                listed.append(normalized_name(path) + ("/" if path.endswith("/") else ""))
    for part in parts:
        name = normalized_name(part)
        if name.startswith(ODT_PACKAGE_FILES):
            continue
        if not any(name == entry or (entry.endswith("/") and name.startswith(entry)) for entry in listed):
            hidden.add(name)
    return len(hidden)


def office_hints(result: OfficeResult) -> list[Hint]:
    """One hint per word of this plan with the number of places; only type and count, no page, no rect."""
    elements = _elements(result.trees)
    fmt = result.fmt
    counts = {
        HintType.COMMENTS: _count_comments(fmt, elements),
        HintType.TRACKED_CHANGES: _count_tracked(fmt, elements),
        HintType.DOCUMENT_PROPERTIES: _count_properties(result.trees),
        HintType.EMBEDDED_OBJECT: _count_embedded(fmt, result.parts),
        HintType.ALT_TEXT: _count_alt(fmt, elements),
        HintType.FIELD_CODE: _count_fields(fmt, elements),
        HintType.HIDDEN_PART: (
            _hidden_docx(result.trees, result.parts, elements)
            if fmt == "docx"
            else _hidden_odt(result.trees, result.parts)
        ),
    }
    return [Hint(word, None, None, counts[word]) for word in HINT_ORDER if counts[word] > 0]
