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
child's .tail. A character's anchor is (part, getpath of the element, slot,
offset) with slot "text", "tail" or "@{ns}name"; synthetic characters (text:s,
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
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Any, Final, Literal

from pii_redaction_backend.index.model import Anchor, Hint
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


def element_table(root: Any) -> list[Any]:
    """Every node of a part in document order; XmlUnit.elements are positions in this list."""
    return list(root.iter())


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

    def walk(self, element: Any, draft: _Draft, split: bool) -> int:
        """Walk one node into draft (or a new unit); returns its position in the element table."""
        self.index += 1
        own = self.index
        name = _tag(element)
        if not split and name in SPLITS:
            draft = self.new_draft(SPLITS[name](element))
            split = True
        path = self.tree.getpath(element)
        if not isinstance(element.tag, str):  # comment, processing instruction
            text = element.text or ""
            draft.add(text, lambda offset: Anchor(self.part, path, "text", offset), own)
            return own
        block = name in PARAGRAPHS or name in BORDERED or name.partition(":")[0] not in INLINE_KEYS
        element_anchor = Anchor(self.part, path, "text", None)
        if block:
            draft.border(element_anchor, own)
        self._attributes(element, name, path, draft, own)
        self._synthetic(element, name, element_anchor, draft, own)
        draft.add(element.text or "", lambda offset: Anchor(self.part, path, "text", offset), own)
        for child in element:
            self.walk(child, draft, split)
            tail = child.tail or ""
            if tail:
                child_path = self.tree.getpath(child)
                draft.add(tail, lambda offset, p=child_path: Anchor(self.part, p, "tail", offset), own)
        if name in PARAGRAPHS:
            draft.synthetic(LINE, element_anchor, own)
        elif block:
            draft.border(element_anchor, own)
        return own

    def _attributes(self, element: Any, name: str, path: str, draft: _Draft, own: int) -> None:
        for key, value in element.attrib.items():
            if not value or not self._carries_text(element, name, key):
                continue
            slot = f"@{key}"
            draft.add(value, lambda offset, s=slot: Anchor(self.part, path, s, offset), own)
            draft.synthetic(LINE, Anchor(self.part, path, slot, None), own)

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
        walker = _Walker(part, rank, root.getroottree(), drafts, counter)
        draft = walker.new_draft(bucket)
        walker.walk(root, draft, split=False)
    drafts.sort(key=lambda d: (d.bucket, d.rank, d.seq))
    return [XmlUnit(d.part, "".join(d.chars), d.anchors, d.elements) for d in drafts if d.chars]


def office_units(path: Path, fmt: Literal["docx", "odt"]) -> OfficeResult:
    """Read the original package: units with anchors, every member name, hints, parsed roots."""
    if fmt not in ("docx", "odt"):
        raise _error("format unknown")
    parts, trees = _read_package(path)
    return OfficeResult(fmt=fmt, units=_units(fmt, trees), parts=parts, hints=[], trees=trees)
