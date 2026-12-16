"""Hints about PDF content that no page shows (plan 03-09, DOC-03, D-03-04).

Only jailed children call this; no process start, no network, no logging, no
output. Everything the later redaction removes from a PDF is reported before:
document properties (Info), XMP streams, embedded files, bookmarks, older
revisions, annotations and form fields. A hint carries only a word of the
closed list and numbers, never document text (Pattern 5).

Decisions:
- Info: every key reports, except the ones that name a program or a date
  (Producer, Creator, CreationDate, ModDate, Trapped). Author, Subject,
  Keywords and Title can carry a person or the content; a custom key can carry
  anything. An empty value does not report.
- XMP: every metadata stream of the file is read (the catalog stream and the
  ones of pages, images and fonts), with the one XML parser of the package (no
  entity, no DTD, no network). Every property reports, in element or in
  attribute form, except the ones that name a program, a date, a format or an
  identifier (NEUTRAL_XMP). A stream that does not parse or exceeds the part
  cap reports as well: what cannot be read cannot be shown to be empty.
- Older revisions: doc.version_count above 1 (incremental updates); a /Prev in
  the trailer of a file that is not linearized counts too.
- Annotations: every annotation except Popup (it belongs to its parent) and
  Widget reports annotation_text with page and rectangle; a FileAttachment
  reports attachment. A widget with a value reports form_field.
- An object number without an xref entry (below /Size, in no subsection;
  1800107.pdf of the real corpus) makes pymupdf raise FzErrorFormat on every
  read. Nothing loads such an object: no viewer shows it and a rewrite drops
  it. The Info and XMP counts skip it, its hint lapses, the index goes on;
  every loadable object still reports. Only this error is caught: a damaged
  object with an entry raises FzErrorSyntax and still ends the index
  (fail closed, measured by hand).
"""

from typing import Any, Final

from pymupdf import mupdf

from pii_redaction_backend.index.geometry import display_fraction
from pii_redaction_backend.index.model import MAX_HINT_COUNT, Hint, HintType, PageInfo
from pii_redaction_backend.intake.limits import XML_MAX_PART_BYTES
from pii_redaction_backend.intake.verdict import Rejected
from pii_redaction_backend.intake.xmlcheck import parse_part

NEUTRAL_INFO: Final = frozenset({"Producer", "Creator", "CreationDate", "ModDate", "Trapped"})
NEUTRAL_XMP: Final = frozenset(
    {
        "CreatorTool",
        "Producer",
        "CreateDate",
        "ModifyDate",
        "MetadataDate",
        "format",
        "DocumentID",
        "InstanceID",
        "OriginalDocumentID",
        "VersionID",
        "PDFVersion",
        "Trapped",
        "part",
        "conformance",
        "amd",
    }
)
# rdf and the XMP envelope carry structure, never a property of their own.
RDF_NAMESPACES: Final = frozenset(
    {
        "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "adobe:ns:meta/",
        "http://www.w3.org/XML/1998/namespace",
    }
)
UNSET_FIELD_VALUES: Final = frozenset({"", "Off"})
SKIPPED_ANNOTS: Final = frozenset({"Popup", "Widget"})


def _local(name: str) -> tuple[str, str]:
    """Namespace and local name of a Clark name {ns}local."""
    if name.startswith("{"):
        namespace, _, local = name[1:].partition("}")
        return namespace, local
    return "", name


def _reports(name: str) -> bool:
    namespace, local = _local(name)
    return namespace not in RDF_NAMESPACES and local not in NEUTRAL_XMP


def xmp_reports(data: bytes) -> bool:
    """Whether an XMP stream holds a property beyond program, date, format and identifiers."""
    if len(data) > XML_MAX_PART_BYTES:
        return True
    try:
        root = parse_part(data)
    except Rejected:
        return True
    for element in root.iter():
        if not isinstance(element.tag, str):
            continue
        if any(value.strip() and _reports(key) for key, value in element.attrib.items()):
            return True
        if not (element.text or "").strip():
            continue
        # The property is the nearest element outside rdf (rdf:Seq and rdf:li stand inside it).
        owner = element
        while owner is not None and _local(owner.tag)[0] in RDF_NAMESPACES:
            owner = owner.getparent()
        if owner is not None and _reports(owner.tag):
            return True
    return False


def _info_count(document: Any) -> int:
    kind, value = document.xref_get_key(-1, "Info")
    if kind != "xref":
        return 0
    xref = int(value.split()[0])
    try:
        keys = document.xref_get_keys(xref)
    except mupdf.FzErrorFormat:  # no xref entry: nothing loads it
        return 0
    count = 0
    for key in keys:
        if key in NEUTRAL_INFO:
            continue
        key_kind, key_value = document.xref_get_key(xref, key)
        if key_kind == "null" or (key_kind == "string" and not key_value.strip()):
            continue
        count += 1
    return count


def _xmp_count(document: Any) -> int:
    count = 0
    for xref in range(1, document.xref_length()):
        try:
            kind = document.xref_get_key(xref, "Type")
        except mupdf.FzErrorFormat:  # no xref entry: nothing loads it
            continue
        if kind != ("name", "/Metadata") or not document.xref_is_stream(xref):
            continue
        if xmp_reports(document.xref_stream(xref) or b""):
            count += 1
    return count


def _older_revisions(document: Any) -> int:
    versions = int(document.version_count)
    if versions > 1:
        return versions - 1
    has_prev = document.xref_get_key(-1, "Prev")[0] != "null"
    return 1 if has_prev and not document.is_fast_webaccess else 0


def _place(rect: Any, info: PageInfo) -> tuple[int, int, int, int]:
    box = (float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1))
    return display_fraction(box, info)[0]


def _page_hints(page: Any, info: PageInfo) -> list[Hint]:
    hints: list[Hint] = []
    for annot in page.annots() or []:
        kind = annot.type[1]
        if kind in SKIPPED_ANNOTS:
            continue
        word = HintType.ATTACHMENT if kind == "FileAttachment" else HintType.ANNOTATION_TEXT
        hints.append(Hint(word, info.n, _place(annot.rect, info), 1))
    for widget in page.widgets() or []:
        value = widget.field_value
        if value is None or value is False or str(value) in UNSET_FIELD_VALUES:
            continue
        hints.append(Hint(HintType.FORM_FIELD, info.n, _place(widget.rect, info), 1))
    return hints


def pdf_hints(document: Any, pages: list[PageInfo]) -> list[Hint]:
    """The hints of a PDF beyond its page text: page hints first, then the document hints."""
    hints: list[Hint] = []
    for page, info in zip(document, pages, strict=True):
        hints.extend(_page_hints(page, info))
    counts = (
        (HintType.DOCUMENT_PROPERTIES, _info_count(document)),
        (HintType.XMP_METADATA, _xmp_count(document)),
        (HintType.ATTACHMENT, int(document.embfile_count())),
        (HintType.BOOKMARKS, len(document.get_toc(simple=True))),
        (HintType.OLDER_REVISION, _older_revisions(document)),
    )
    hints.extend(Hint(word, None, None, min(count, MAX_HINT_COUNT)) for word, count in counts if count > 0)
    return hints
