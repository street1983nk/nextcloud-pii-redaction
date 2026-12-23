"""Stage A of the leak zoo: built new in every CI run, proved right after the build (plan 04-10).

usage: /app/.venv/bin/python -I ci/zoo/build_ci.py <outdir> [--table <classes.json>] [--only <key> ...]

Stage A is the half of the zoo that is not frozen but rebuilt: the files are
made by LibreOffice and by qpdf inside the test image, on amd64 and on arm64,
and the class proof runs against the file that was just written, not against a
file of last month (pitfall 3: the proof belongs right behind the build). Byte
equality is expressly not asked for (pattern 2 of 04-RESEARCH.md); the fragment
ci/zoo/manifest.stage_a.json therefore carries sha256 null and
rebuilt_each_run true, and check_manifest.py tolerates a missing stage A file
for exactly that reason.

Every file comes out of a foreign tool. This module writes the *source* of a
document as flat ODF text (a .fodt is text, like a .tex), and LibreOffice
writes the document: the PDF, the ODT and the DOCX are its work, never ours.
The four structure variants come out of one source PDF through four qpdf calls.
There is no PDF writer and no ZIP writer here, and neither pymupdf nor pikepdf
is imported anywhere under ci/ (tests/test_zoo_independence.py is the gate):
pikepdf is the python binding of libqpdf, so a class built with qpdf and read
with pikepdf would prove only that libqpdf can read itself (pitfall 1).

Three rules stand in the code and not in a comment:

    the normalisation lock   a class whose entry says normalise false is never
                             handed to qpdf, because qpdf writes a file
                             completely new and would remove the second
                             revision the class is made of (pitfall 10,
                             T-04-28). preflight() refuses before anything is
                             built, so the lock cannot be reached late.
    the proof right behind   every written file goes through probe() of
                             ci/zoo/proof.py with its own entry. A missing slot
                             or a refusal ends the run with exit 2 and names
                             the class key, never a marker (T-04-04).
    the counter check        every class is additionally probed against the
                             counterpart of its own build, which is why the
                             three neutral files are built first.

Measured with LibreOffice 26.8.3.1 and qpdf 12.2.0 in the test image, written
down in ci/zoo/recipes/stage_a.md:

  * LibreOffice writes page text as glyph ids with a ToUnicode map, so a raw
    byte search finds no page text in its PDFs at all. pypdf and pdfminer.six
    both read it, and since 23.12.2026 the raw stream channel does as well, over
    that map (ci/zoo/glyphs.py). The four structure variants therefore carry their marker in
    the document properties as well, which is what puts it inside the
    compressed object stream of the objstm variant.
  * ActualText is written for the soft hyphen only, as a Span of the structure
    tree. A marker torn apart by a hyphen is no longer read exactly by either
    extractor, so the marker stays whole and the hyphen stands next to it.
  * A picture in the page header becomes one image XObject that all three pages
    use; a transparent shape becomes one form XObject per page, so a form
    XObject is not what is shared here.

Standard library plus the channel module (which brings pypdf, pdfminer.six and
rapidfuzz of the dev group). Lines of the job log:

    ZOO-BUILD key=<key> file=<name> bytes=<n> ms=<n> found=<slots> where=<channel:place> flags=<word> result=<word>
              open=<channel:slots>   the mute channel of a named open finding, or a dash
    ZOO-BUILD-TOOLS soffice=<word> qpdf=<word> tesseract=<word>
    ZOO-BUILD-TOTAL entries=<n> ok=<n> ms=<n>

Exit 2 for wrong arguments, a refusal of the preflight, a tool that failed or a
class that did not prove itself; otherwise 0.
"""

import base64
import functools
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
CLASSES: Final = "classes.json"
FRAGMENT: Final = "manifest.stage_a.json"
# The plan that owns these entries; every stage A entry of this plan needs a recipe here.
PLAN: Final = "04-10"
FILE_ROOT: Final = "files"
REPORT: Final = "zoo-build.json"
# The named open findings of the zoo; a class of that list is built and carries no entry.
FINDINGS: Final = "open_findings.json"
SOFFICE: Final = "/usr/bin/soffice"
QPDF: Final = "qpdf"
TESSERACT: Final = "tesseract"
# One conversion of a two page document takes seconds; the limit is for a hung soffice,
# and arm64 is about three times slower than amd64 (ci/convert_corpus.py).
TIMEOUT_S: Final = 600.0
VERSION_TIMEOUT_S: Final = 30.0
EXPORT_PDF: Final = "pdf:writer_pdf_Export"
# The same export plus "bookmarks as named destinations": a destination is a plain object, so it
# is what lands inside the compressed object stream of the objstm variant (measured, see below).
EXPORT_PDF_DESTINATIONS: Final = (
    'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
)
EXPORT_ODT: Final = "odt:writer8"
EXPORT_DOCX: Final = "docx:MS Word 2007 XML"
THUMBNAIL: Final = "Thumbnails/thumbnail.png"
CONTENT: Final = "content.xml"
META: Final = "meta.xml"
DASH: Final = "-"


class Refused(Exception):
    """The run gives no file and no verdict: the reason names a key, never a marker."""


# -- the channel module --------------------------------------------------------------------


PROOF: Final = "proof.py"


@functools.cache
def channels() -> ModuleType:
    """ci/zoo/proof.py: the one module that knows how to look for a class.

    Loaded from the file beside this one and not over sys.path, so the builder
    behaves the same when it runs as a script in the container and when a test
    loads it as a module from the repository.
    """
    spec = importlib.util.spec_from_file_location("ci_zoo_proof", HERE / PROOF)
    if spec is None or spec.loader is None:
        raise Refused(f"{PROOF} does not stand beside this builder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# -- the source of a document --------------------------------------------------------------

# A flat ODF document is text, and this is its skeleton. The tokens @name@ are filled by
# fill(); the skeleton carries no canary value, so no marker ever stands in this source file
# (T-04-04). office:version 1.3 is what LibreOffice 26.8 writes back as 1.4 on save.
SKELETON: Final = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"\
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"\
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"\
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"\
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"\
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"\
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"\
 xmlns:dc="http://purl.org/dc/elements/1.1/"\
 xmlns:ooow="http://openoffice.org/2004/writer"\
 office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.text">
 <office:meta>@meta@</office:meta>
 <office:font-face-decls>
  <style:font-face style:name="Carlito" svg:font-family="Carlito"/>
  <style:font-face style:name="DejaVu Sans" svg:font-family="DejaVu Sans"/>
  <style:font-face style:name="Liberation Serif" svg:font-family="Liberation Serif"/>
 </office:font-face-decls>
 <office:automatic-styles>
  <style:page-layout style:name="pmzoo">
   <style:page-layout-properties fo:page-width="@width@" fo:page-height="@height@"\
 fo:margin-top="@margin@" fo:margin-bottom="@margin@" fo:margin-left="@margin@" fo:margin-right="@margin@"/>
   @headerstyle@
  </style:page-layout>
  <style:style style:name="PStd" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="12pt" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PBreak" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false" fo:break-before="page"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="12pt" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PHyph" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="true" fo:hyphenation-ladder-count="no-limit" fo:text-align="justify"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="12pt" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PBig" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="20pt" fo:font-weight="bold"\
 fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PHead" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="10pt" fo:font-weight="bold"\
 fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="TGlyph" style:family="text">
   <style:text-properties style:font-name="DejaVu Sans" fo:font-size="12pt" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="GCover" style:family="graphic">
   <style:graphic-properties draw:fill="solid" draw:fill-color="#000000" draw:stroke="none"\
 style:wrap="run-through" style:run-through="foreground" style:vertical-pos="from-top"\
 style:vertical-rel="paragraph" style:horizontal-pos="from-left" style:horizontal-rel="paragraph"\
 text:anchor-type="paragraph"/>
  </style:style>
  <style:style style:name="GLogo" style:family="graphic">
   <style:graphic-properties style:wrap="run-through" style:vertical-pos="top"\
 style:horizontal-pos="right" text:anchor-type="paragraph"/>
  </style:style>
 </office:automatic-styles>
 <office:master-styles>
  <style:master-page style:name="Standard" style:page-layout-name="pmzoo">@header@</style:master-page>
 </office:master-styles>
 <office:body>
  <office:text>@body@</office:text>
 </office:body>
</office:document>
"""

HEADER_STYLE: Final = (
    '<style:header-style><style:header-footer-properties fo:min-height="2cm" fo:margin-bottom="0.5cm"/>'
    "</style:header-style>"
)
# The hardening of the profile: the keys and their values are the ones of
# backend/src/pii_redaction_backend/workers/lo_profile/registrymodifications.xcu (plan 02-17),
# written out here because no module under ci/ may import or read the product. Two keys come on
# top for the zoo: the automatic spell check and the automatic hyphenation of the profile are
# off, so no writer decoration can tear a marker apart (pitfall 3).
PROFILE: Final = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema"\
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel"\
 oor:op="fuse"><value>3</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableActiveContent"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisablePythonRuntime"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableOLEAutomation"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security"><prop oor:name="LoadExoticFileFormats"\
 oor:op="fuse"><value>0</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/Content/Update"><prop oor:name="Link"\
 oor:op="fuse"><value>2</value></prop></item>
<item oor:path="/org.openoffice.Office.Linguistic/SpellChecking"><prop oor:name="IsSpellAuto"\
 oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Linguistic/SpellChecking"><prop oor:name="IsHyphAuto"\
 oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Jobs/Jobs/org.openoffice.Office.Jobs:Job['UpdateCheck']/Arguments">\
<prop oor:name="AutoCheckEnabled" oor:op="fuse"><value>false</value></prop></item>
</oor:items>
"""

# What the recipes write as text around a marker. Behoerdendeutsch, invented throughout: no
# real name, no real address, no real file number stands in a zoo document (personal_data none).
LEAD: Final = (
    "Vermerk der Bauaufsicht ueber die Pruefung eines Bauantrags. Der Vorgang wurde am "
    "dritten Werktag des Monats angelegt und dem Sachgebiet zugeordnet."
)
TAIL: Final = (
    "Die Pruefung ist abgeschlossen. Gegen diesen Bescheid kann innerhalb eines Monats Widerspruch erhoben werden."
)
# A long compound with a soft hyphen in it: the hyphen is what LibreOffice writes an ActualText
# for, and it stands beside the marker and never inside it.
SOFT_HYPHEN: Final = chr(0xAD)
NO_BREAK_SPACE: Final = chr(0xA0)
HYPHEN_WORD: Final = f"Grundstuecksverkehrsgenehmigungszustaen{SOFT_HYPHEN}digkeitsuebertragungsverordnung"
# Rare glyph neighbourhood of Z08: a ligature sequence, a soft hyphen and a no break space,
# all of them beside the marker, so the marker itself stays one unbroken run (pitfall 3).
LIGATURE: Final = f"Pfiffige Schifffahrtsauf{SOFT_HYPHEN}sicht"


def fill(text: str, values: Mapping[str, str]) -> str:
    """Every @name@ of a template by its value; a name without a value is a programming error."""
    out = text
    for name, value in values.items():
        out = out.replace(f"@{name}@", value)
    left = [piece for piece in out.split("@") if piece and piece.isidentifier() and f"@{piece}@" in out]
    if left:
        raise Refused(f"the template still carries the token {left[0]}")
    return out


def document(
    body: str,
    *,
    meta: str = "",
    width: str = "21cm",
    height: str = "29.7cm",
    margin: str = "2cm",
    header: str = "",
) -> str:
    """One flat ODF source, ready for LibreOffice."""
    return fill(
        SKELETON,
        {
            "meta": meta,
            "width": width,
            "height": height,
            "margin": margin,
            "headerstyle": HEADER_STYLE if header else "",
            "header": header,
            "body": body,
        },
    )


def paragraph(text: str, style: str = "PStd") -> str:
    return f'<text:p text:style-name="{style}">{text}</text:p>'


def properties(value: str, title: str) -> str:
    """Document properties that carry a marker: creator, title, keyword and a user field."""
    return (
        f"<meta:initial-creator>{value}</meta:initial-creator><dc:creator>{value}</dc:creator>"
        f"<dc:title>{title}</dc:title><meta:keyword>{value}</meta:keyword>"
        f'<meta:user-defined meta:name="Aktenzeichen">{value}</meta:user-defined>'
    )


# -- the recipes ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Recipe:
    """One class of stage A: what is written, how it is exported, what is measured."""

    export: str
    source: Callable[[Mapping[str, str], bytes], str]
    measure: Callable[["Built"], dict[str, Any]]


@dataclass
class Built:
    """One finished file and what the measurement needs to look at it."""

    key: str
    path: Path
    blob: bytes = b""
    tools: ModuleType | None = None
    # The markers of the entry, for a gate that has to count declared hits (never printed).
    markers: Mapping[str, str] = field(default_factory=dict)


def source_actual_text(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """Z02: the marker whole, a soft hyphen in the word beside it, hyphenation on."""
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(
                f"Die {HYPHEN_WORD} ist einschlaegig; das Aktenzeichen {markers['actual_text']} "
                "gehoert zu diesem Vorgang und steht in derselben Textspanne.",
                "PHyph",
            ),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_shared_header(markers: Mapping[str, str], logo: bytes) -> str:
    """Z06: three pages under one page header that carries the logo and the marker."""
    picture = (
        '<draw:frame draw:style-name="GLogo" text:anchor-type="paragraph" svg:width="2cm" svg:height="2cm"'
        ' svg:x="14cm" svg:y="0cm"><draw:image draw:mime-type="image/png"><office:binary-data>'
        f"{base64.b64encode(logo).decode()}</office:binary-data></draw:image></draw:frame>"
    )
    head = paragraph(f"Amt fuer Bauaufsicht {markers['header_xobject']}{picture}", "PHead")
    header = f"<style:header>{head}</style:header>"
    body = "".join(
        (
            paragraph(f"Seite eins des dreiseitigen Vermerks. {LEAD}"),
            paragraph("Seite zwei des dreiseitigen Vermerks mit der Stellungnahme des Sachgebiets.", "PBreak"),
            paragraph(f"Seite drei des dreiseitigen Vermerks. {TAIL}", "PBreak"),
        )
    )
    return document(body, header=header)


def source_rare_glyphs(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """Z08: a ligature, a soft hyphen and a no break space around the marker, two font families."""
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(
                f'{LIGATURE} prueft den Vorgang;{NO_BREAK_SPACE}<text:span text:style-name="TGlyph">'
                f"{markers['glyph_run']}</text:span>{NO_BREAK_SPACE}ist das Zeichen dazu.",
                "PHyph",
            ),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_conditional_text(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """Z16: both branches of a condition field and a hidden paragraph, each with its own marker."""
    condition = (
        '<text:conditional-text text:condition="ooow:1==1"'
        f' text:string-value-if-true="{markers["condition_true"]}"'
        f' text:string-value-if-false="{markers["condition_false"]}">{markers["condition_true"]}'
        "</text:conditional-text>"
    )
    hidden = '<text:hidden-paragraph text:condition="ooow:1==1" text:is-hidden="true"/>'
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(f"Das Ergebnis der Pruefung lautet {condition} und gilt fuer den ganzen Vorgang."),
            paragraph(f"{hidden}{markers['hidden_paragraph']} ist der Vermerk, der nicht gedruckt wird."),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_meta_thumbnail(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """Z17 odt: the marker big on a square page, so the preview picture carries it as pixels."""
    body = "".join(
        (
            paragraph(markers["thumbnail"], "PBig"),
            paragraph("Deckblatt des Vorgangs."),
        )
    )
    return document(
        body,
        meta=properties(markers["meta_creator"], "Deckblatt eines Vorgangs"),
        width="8cm",
        height="8cm",
        margin="0.4cm",
    )


def source_overlay(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """P1: a black bar over a paragraph whose text stays copyable underneath."""
    bar = (
        '<draw:custom-shape draw:style-name="GCover" text:anchor-type="paragraph" svg:width="9cm"'
        ' svg:height="0.7cm" svg:x="0cm" svg:y="-0.1cm"><text:p/>'
        '<draw:enhanced-geometry draw:type="rectangle"/></draw:custom-shape>'
    )
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(f"Unter dem Balken steht {markers['covered_text']} und bleibt lesbar.{bar}"),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_catalog_dests(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """Z21: one text bookmark whose name is the marker, exported as a named destination.

    LibreOffice writes such a destination into the catalog /Dests dictionary (PDF 1.1) and
    not into the /Names tree (measured 23.12.2026 with 26.2.4.2, note of Z04 and Z21), so
    the file of this class carries the form the table claims; measure_catalog_dests()
    counts the hits of the declared catalog reading and refuses a file without one.
    """
    value = markers["catalog_dest"]
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(f'<text:bookmark text:name="{value}"/>Die Textmarke {value} gehoert zu diesem Vorgang.'),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_neutral(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """The counterparts: the same build with the same text and not one leak class."""
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(f"Das Aktenzeichen dieses Vorgangs lautet {markers['body_text']}."),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_structure(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """The one source of the four structure variants: every marker in the text and in the properties.

    The four variants of the table carry four different markers, so the source
    carries all four: the only difference between the four files is then the
    qpdf option and nothing of their content (RESEARCH, structure variants).

    Every marker stands twice: as visible text for the two extractors, and as the
    name of a text bookmark. LibreOffice writes page text as glyph ids with a
    ToUnicode map, so a raw byte search finds no page text in its PDFs at all
    (measured); a bookmark exported as a named destination is a plain object with
    an ASCII string, and that is exactly what a raw search has to find inside the
    compressed object stream of the objstm variant and inside the decrypted form
    of the encrypted one.
    """
    values = [markers[slot] for slot in sorted(markers)]
    body = "".join(
        (
            paragraph(LEAD),
            *(
                paragraph(f'<text:bookmark text:name="{value}"/>Variante mit dem Zeichen {value} dieses Vorgangs.')
                for value in values
            ),
            paragraph(TAIL),
        )
    )
    return document(body)


def source_page_labels(markers: Mapping[str, str], logo: bytes) -> str:  # the logo is handed to every recipe
    """The source of Z03: two pages of plain Behoerdentext and not one marker in it.

    This is the only source of stage A that carries no marker at all, and that is
    the point of the class: the canary comes into the file afterwards, as the
    label prefix that qpdf --set-page-labels writes into the /PageLabels number
    tree. A marker in the text would weaken the proof instead of carrying it,
    because the raw stream pass would then find it in the page text and the
    verdict would no longer say where the prefix stands. markers therefore stays
    unused here; the parameter is only kept so every source of this module has
    the one shape build_one() and build_labels() hand them.

    Two pages, because the gate of the class asks for two sections of page
    labels, and a second section needs a second page to begin at.
    """
    body = "".join(
        (
            paragraph(LEAD),
            paragraph(f"Seite zwei des zweiseitigen Vermerks. {TAIL}", "PBreak"),
        )
    )
    return document(body)


# -- what is measured on a finished file -----------------------------------------------------


def pdf_pages(built: Built) -> int:
    from pypdf import PdfReader

    return len(PdfReader(BytesIO(built.blob)).pages)


def pieces(built: Built) -> list[bytes]:
    """The raw file and every stream of it that zlib can unpack."""
    tools = built.tools or channels()
    out = [built.blob]
    for _number, payload in tools.streams(built.blob):
        unpacked = tools.inflate(payload)
        if unpacked is not None:
            out.append(unpacked)
    return out


def actual_texts(built: Built) -> list[str]:
    """Every /ActualText of the file, decoded; LibreOffice writes them as hex with a BOM."""
    found: list[str] = []
    for piece in pieces(built):
        start = 0
        while True:
            at = piece.find(b"/ActualText", start)
            if at < 0:
                break
            opened = piece.find(b"<", at)
            closed = piece.find(b">", opened + 1)
            if opened < 0 or closed < 0:
                break
            digits = bytes(char for char in piece[opened + 1 : closed] if not chr(char).isspace())
            try:
                data = bytes.fromhex(digits.decode("ascii"))
            except ValueError:
                data = b""
            text = data[2:].decode("utf-16-be", errors="replace") if data.startswith(b"\xfe\xff") else ""
            found.append(text)
            start = closed + 1
    return found


def measure_actual_text(built: Built) -> dict[str, Any]:
    """Z02: there is a span whose glyphs say something else than its ActualText."""
    found = actual_texts(built)
    if not found:
        raise Refused(f"{built.key}: the export carries no ActualText span at all")
    return {"actual_text_spans": len(found), "actual_text_is_soft_hyphen": all(text == SOFT_HYPHEN for text in found)}


def measure_shared_header(built: Built) -> dict[str, Any]:
    """Z06: one and the same XObject stands in the resources of all three pages and is drawn on each."""
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(built.blob))
    per_page: list[set[int]] = []
    draws: list[int] = []
    for page in reader.pages:
        resources = page.get("/Resources") or {}
        xobjects = resources.get("/XObject") or {}
        numbers: set[int] = set()
        # raw_get keeps the reference instead of following it: the object number is the proof
        # that all three pages draw one and the same XObject and not three copies of it.
        raw_get = getattr(xobjects, "raw_get", None)
        for name in xobjects:
            reference = raw_get(name) if raw_get is not None else xobjects[name]
            number = getattr(reference, "idnum", None)
            if number is not None:
                numbers.add(int(number))
        per_page.append(numbers)
        content = page.get_contents()
        data = content.get_data() if content is not None else b""
        draws.append(data.count(b"Do"))
    shared = sorted(set.intersection(*per_page)) if per_page else []
    forms = built.blob.count(b"/Subtype/Form") + built.blob.count(b"/Subtype /Form")
    if len(reader.pages) != 3 or not shared or not all(draws):
        raise Refused(f"{built.key}: no XObject is used by all three pages (pages {len(reader.pages)}, draws {draws})")
    return {"pages": len(reader.pages), "shared_xobjects": shared, "draw_calls": draws, "form_xobjects": forms}


def measure_rare_glyphs(built: Built) -> dict[str, Any]:
    """Z08: which reader gets the marker whole and which one only through the unsharp match."""
    tools = built.tools or channels()
    readers = dict(tools.page_texts(built.blob))
    return {"readers": sorted(readers), "chars": {name: len(text) for name, text in readers.items()}}


def measure_overlay(built: Built) -> dict[str, Any]:
    """P1: the black bar is painted after the text, so it stands over it and not under it."""
    from pypdf import PdfReader

    page = PdfReader(BytesIO(built.blob)).pages[0]
    content = page.get_contents()
    data = content.get_data() if content is not None else b""
    last_text = data.rfind(b"ET")
    fill_after = [op for op in (b"\nf*\n", b"\nf\n") if data.find(op, last_text) > 0]
    if last_text < 0 or not fill_after:
        raise Refused(f"{built.key}: no filled path stands behind the last text block of the page")
    return {"fill_after_text": True, "content_bytes": len(data)}


def measure_package(built: Built) -> dict[str, Any]:
    """Z16 and the neutral ODT: the parts of the package and the fields the class is made of."""
    with zipfile.ZipFile(BytesIO(built.blob)) as archive:
        names = archive.namelist()
        content = archive.read(CONTENT).decode("utf-8", errors="replace") if CONTENT in names else ""
    return {
        "members": len(names),
        "conditional_fields": content.count("text:conditional-text"),
        "hidden_paragraphs": content.count("text:hidden-paragraph"),
    }


def measure_thumbnail(built: Built) -> dict[str, Any]:
    """Z17 odt: the preview picture is in the package and says how many pixels it has."""
    with zipfile.ZipFile(BytesIO(built.blob)) as archive:
        names = archive.namelist()
        if THUMBNAIL not in names:
            raise Refused(f"{built.key}: the package carries no {THUMBNAIL}")
        picture = archive.read(THUMBNAIL)
        meta = archive.read(META).decode("utf-8", errors="replace") if META in names else ""
    width = int.from_bytes(picture[16:20], "big")
    height = int.from_bytes(picture[20:24], "big")
    return {
        "thumbnail_bytes": len(picture),
        "thumbnail_pixels": f"{width}x{height}",
        "meta_fields": meta.count("meta:") + meta.count("dc:"),
    }


def measure_docx(built: Built) -> dict[str, Any]:
    with zipfile.ZipFile(BytesIO(built.blob)) as archive:
        names = archive.namelist()
    return {"members": len(names), "has_document_xml": "word/document.xml" in names}


def measure_plain(built: Built) -> dict[str, Any]:
    return {"pages": pdf_pages(built)}


def measure_catalog_dests(built: Built) -> dict[str, Any]:
    """Z21: the marker stands in the DECLARED catalog /Dests dictionary, counted like the prefix gate of Z03.

    A hit of the joined target names_dests alone could as well be one of the name tree or
    of the library's view, and would prove nothing about the form this class claims. The
    numbers travel, never a name (T-04-04).
    """
    tools = built.tools or channels()
    value = built.markers["catalog_dest"]
    declared = tools.catalog_dests(built.blob)
    hits = sum(1 for name in declared if tools.raw_hit(name.encode(errors="replace"), value)[0])
    tree = tools.name_tree_dests(built.blob)
    if hits < 1:
        raise Refused(
            f"{built.key}: no declared catalog destination carries the marker "
            f"({len(declared)} catalog names, {len(tree)} tree names)"
        )
    return {"catalog_dests": len(declared), "declared_catalog_hits": hits, "name_tree_dests": len(tree)}


# The recipes of this plan. preflight() holds this table against ci/zoo/classes.json, so a class
# that the table gives to plan 04-10 can never be missing here without the run saying so.
RECIPES: Final[dict[str, Recipe]] = {
    "pdf_actualtext": Recipe(EXPORT_PDF, source_actual_text, measure_actual_text),
    "pdf_catalog_dests": Recipe(EXPORT_PDF_DESTINATIONS, source_catalog_dests, measure_catalog_dests),
    "pdf_shared_header_xobject": Recipe(EXPORT_PDF, source_shared_header, measure_shared_header),
    "pdf_rare_glyphs": Recipe(EXPORT_PDF, source_rare_glyphs, measure_rare_glyphs),
    "odt_conditional_text": Recipe(EXPORT_ODT, source_conditional_text, measure_package),
    "odt_meta_thumbnail": Recipe(EXPORT_ODT, source_meta_thumbnail, measure_thumbnail),
    "pdf_overlay": Recipe(EXPORT_PDF, source_overlay, measure_overlay),
    "neutral_pdf": Recipe(EXPORT_PDF, source_neutral, measure_plain),
    "neutral_docx": Recipe(EXPORT_DOCX, source_neutral, measure_docx),
    "neutral_odt": Recipe(EXPORT_ODT, source_neutral, measure_package),
}
# The counterparts come first: every class is probed against the file of its own build right
# after it is written, and that needs the counterpart to be there already.
FIRST: Final = ("neutral_pdf", "neutral_docx", "neutral_odt")
# The four structure variants out of one source: the option is the only difference between them.
VARIANTS: Final[dict[str, tuple[str, ...]]] = {
    "pdf_struct_plain": ("--object-streams=disable", "--compress-streams=n"),
    "pdf_struct_objstm": ("--object-streams=generate", "--compress-streams=y"),
    "pdf_struct_linear": ("--linearize",),
    "pdf_struct_encrypted": ("--encrypt", "--user-password=", "--owner-password=zoo", "--bits=256", "--"),
}
# The third way of building, beside the nine LibreOffice recipes and the four structure variants:
# a source of its own without a marker, and qpdf puts the canary into the page labels of it.
LABELS: Final[tuple[str, ...]] = ("pdf_page_labels",)


def label_options(value: str) -> tuple[str, ...]:
    """The qpdf options of Z03: the canary as the label prefix of two sections.

    The specification of a section is first-page:[type][/start[/prefix]] and the
    first page is required, so the two sections read 1:r/1/<prefix> (roman) and
    2:D/1/<prefix> (decimal). The documentation says of the prefix: "prefix may
    be any string and is prepended to each page label", which is exactly what the
    title of the class asks for, and it comes through the regular interface of
    the tool instead of a structure writer of our own.

    UNMEASURED IN THIS RUN: qpdf is not installed on the machine this was written
    on (command -v qpdf, exit 1, 19.12.2026), so this syntax rests on the
    documentation alone. The container run of plan 04-18 is what decides it, and
    an option qpdf does not know ends the run with exit 2 through qpdf_variant()
    instead of quietly writing a file without labels.
    """
    return ("--set-page-labels", f"1:r/1/{value}", f"2:D/1/{value}", "--")


# What stands in place of the prefix once the options are written down anywhere.
PREFIX_MASK: Final = "<prefix>"


def masked_options(options: Sequence[str], value: str) -> list[str]:
    """The same options with every occurrence of the canary replaced by PREFIX_MASK.

    Z03 is the only class of stage A whose qpdf option CARRIES the marker, so
    unlike the four structure variants its option list must not be written into
    the report as it stands (T-04-04). The shape stays readable, the value does
    not travel: 1:r/1/<prefix> instead of 1:r/1/<the canary>.
    """
    return [part.replace(value, PREFIX_MASK) for part in options]


# -- running the foreign tools ---------------------------------------------------------------

Runner = Callable[[Sequence[str], float], str]


def run_group(argv: Sequence[str], timeout_s: float) -> str:
    """Run argv in its own process group: ok, timeout (group killed) or exit <code>."""
    process = subprocess.Popen(  # noqa: S603 - a fixed command, the paths come from this script
        list(argv),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        code = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_group(process.pid)
        process.wait()
        return "timeout"
    finally:
        # Whatever the tool left in its group goes with it (the pattern of ci/convert_corpus.py).
        kill_group(process.pid)
    return "ok" if code == 0 else f"exit {code}"


def kill_group(pgid: int) -> None:
    if sys.platform == "win32":
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def version_of(argv: Sequence[str]) -> str:
    """The first line a tool says about itself, as one word for the log; a dash when it is not there."""
    try:
        done = subprocess.run(  # noqa: S603 - a fixed command, no shell, no input from a file
            list(argv),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=VERSION_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return DASH
    text = (done.stdout or done.stderr).decode(errors="replace").strip().splitlines()
    return text[0].strip().replace(" ", "_") if text else DASH


def tool_versions() -> dict[str, str]:
    """What this run measured with; the test image writes the same two into /app/tool-versions.txt."""
    return {
        "soffice": version_of([SOFFICE, "--version"]),
        "qpdf": version_of([QPDF, "--version"]),
        TESSERACT: version_of([TESSERACT, "--version"]),
    }


def profile(work: Path, name: str) -> Path:
    """A profile of its own per conversion, hardened before the first start, never shared."""
    folder = work / f"profile-{name}"
    (folder / "user").mkdir(parents=True, exist_ok=True)
    (folder / "user" / "registrymodifications.xcu").write_text(PROFILE, encoding="utf-8")
    return folder


def convert(source: Path, outdir: Path, export: str, work: Path, run: Runner) -> Path:
    """LibreOffice writes the document; the source is text and the result is its work."""
    outdir.mkdir(parents=True, exist_ok=True)
    argv = [
        SOFFICE,
        "--headless",
        "--norestore",
        "--nolockcheck",
        "--nodefault",
        "--nologo",
        f"-env:UserInstallation=file://{profile(work, source.stem)}",
        "--convert-to",
        export,
        "--outdir",
        str(outdir),
        str(source),
    ]
    result = run(argv, TIMEOUT_S)
    if result != "ok":
        raise Refused(f"{source.stem}: soffice ended with {result}")
    suffix = export.split(":")[0]
    made = outdir / f"{source.stem}.{suffix}"
    if not made.is_file():
        raise Refused(f"{source.stem}: soffice wrote no {suffix}")
    return made


def guard_normalise(entry: Mapping[str, Any]) -> None:
    """A class whose proof rests on a revision is never handed to qpdf (pitfall 10, T-04-28)."""
    if entry.get("normalise") is not True:
        raise Refused(
            f"{entry.get('key')}: normalise is {entry.get('normalise')}, so qpdf must never rewrite this class"
        )


def qpdf_variant(entry: Mapping[str, Any], options: Sequence[str], source: Path, target: Path, run: Runner) -> None:
    """One structure variant; the lock is asked again here and not only in the preflight."""
    guard_normalise(entry)
    argv = [QPDF, *options, str(source), str(target)]
    result = run(argv, TIMEOUT_S)
    if result != "ok":
        raise Refused(f"{entry.get('key')}: qpdf ended with {result}")
    if not target.is_file():
        raise Refused(f"{entry.get('key')}: qpdf wrote no file")


# -- the proof right behind the build ----------------------------------------------------------


def open_findings(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """The named open findings of ci/zoo/open_findings.json by key; no list means none.

    A class of that list promises a slot to a channel that cannot find it in a real file
    of its kind. It is built and measured in every run like any other class of this plan,
    it carries no entry in the fragment, and prove() holds the file against the finding
    instead of against the bare rule: the reason a class is open is measured, never kept.
    """
    source = HERE / FINDINGS if path is None else path
    if not source.is_file():
        return {}
    try:
        content = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused(f"{FINDINGS} cannot be read ({type(error).__name__})") from error
    if not isinstance(content, dict) or not isinstance(content.get("entries"), list):
        raise Refused(f"{FINDINGS} carries no list of entries")
    return {str(item["key"]): item for item in content["entries"] if isinstance(item, dict) and "key" in item}


def mute_channels(entry: Mapping[str, Any], blob: bytes) -> dict[str, list[str]]:
    """The channels of an entry that do not find every slot they name, each asked alone.

    Label to the slots it misses; empty when every channel carries all of its slots. A
    class counts as proved only then (owner approval 22.12.2026): a channel that stays
    mute while another one finds the slot is a channel the table promised and the file
    does not keep. Asked through CHANNELS and not through probe(), for the reason
    per_channel() gives.
    """
    tools = channels()
    markers: Mapping[str, str] = entry.get("markers") or {}
    out: dict[str, list[str]] = {}
    for channel in entry.get("proof") or ():
        slots = [str(slot) for slot in channel.get("slots") or () if slot in markers]
        finding = tools.CHANNELS[str(channel.get("kind"))](channel, blob, {slot: markers[slot] for slot in slots})
        missing = sorted(set(slots) - set(finding.where))
        if missing:
            out[tools.channel_label(channel)] = missing
    return out


def prove(entry: Mapping[str, Any], blob: bytes, findings: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The verdict over one file of this run; anything short of it ends the run (exit 2).

    Three things have to hold. No channel refused. Every slot of the class was found by
    at least one channel. And every channel found every slot it names, unless the list
    of open findings names exactly that channel and exactly those slots for this class:
    then the class is open, the record says so, and the fragment carries no entry for it.
    A finding that no longer holds ends the run as well, because then the entry is due.
    """
    key = str(entry["key"])
    result = channels().probe(entry, blob)
    if result.refused:
        raise Refused(f"{key}: the proof was refused ({'; '.join(result.refused)})")
    unfound = sorted(slot for slot in entry.get("markers") or {} if slot not in result.found)
    if unfound:
        raise Refused(f"{key}: the channels did not find the slots {unfound}")
    named = (open_findings() if findings is None else findings).get(key)
    expected = {str(named["channel"]): sorted(str(slot) for slot in named["slots"])} if named else {}
    mute = mute_channels(entry, blob)
    if mute != expected:
        if named and not mute:
            raise Refused(
                f"{key}: the open finding of {FINDINGS} no longer holds, the channel {named['channel']} "
                "finds every slot now; the entry is due and the finding has to leave the list"
            )
        said = f", the list of open findings names {expected}" if named else ""
        raise Refused(f"{key}: the channels {mute} do not find slots they name{said}")
    record: dict[str, Any] = {
        "found": sorted(result.found),
        "where": dict(sorted(result.where.items())),
        "flags": sorted(result.flags),
    }
    if expected:
        record["open"] = expected
    return record


def per_channel(entry: Mapping[str, Any], blob: bytes) -> dict[str, list[str]]:
    """Every channel of an entry for itself: which slots it finds on its own.

    Until 22.12.2026 probe() stopped asking once a slot was found, and this function
    was the only place a channel answered for itself. probe() asks every channel for
    every slot since and carries the answers (ProbeResult.channels); this measurement
    stays, because the report of a run keeps the hits per channel. The structure
    variants have to show that the raw stream pass *and* a channel that does not rest
    on libqpdf find the marker (pitfall 1).

    A single channel is asked through CHANNELS and not through probe(), because
    an entry cut down to the raw stream pass of a qpdf built file is exactly what
    probe() refuses to judge (pitfall 1, T-04-19). That refusal is right: these
    numbers are a measurement, and the verdict over the file stays with prove().
    """
    tools = channels()
    markers: Mapping[str, str] = entry.get("markers") or {}
    out: dict[str, list[str]] = {}
    for channel in entry.get("proof") or ():
        kind = str(channel.get("kind"))
        wanted = {slot: markers[slot] for slot in channel.get("slots") or () if slot in markers}
        finding = tools.CHANNELS[kind](channel, blob, wanted)
        out[kind] = sorted(finding.where)
    return out


def counter_check(entry: Mapping[str, Any], counterpart: bytes) -> list[str]:
    """What the channels of this class find in the counterpart of the same build: nothing, or a fault."""
    return sorted(channels().probe(entry, counterpart).found)


def foreign_markers(table: Mapping[str, Any], key: str, blob: bytes) -> int:
    """How many markers of other entries stand in a counterpart; a counterpart carries only its own."""
    own = set((table[key].get("markers") or {}).values())
    tools = channels()
    other = {value for name, entry in table.items() if name != key for value in (entry.get("markers") or {}).values()}
    return sum(1 for value in other - own if tools.raw_hit(blob, value)[0])


# -- the manifest fragment ----------------------------------------------------------------------


def fragment(table: Mapping[str, Any]) -> dict[str, Any]:
    """The entries of this plan as ci/zoo/manifest.stage_a.json says them.

    The fragment is written by hand once and lives in the repository, because the
    files of stage A do not: they stand in RUNNER_TEMP of the run. A test holds
    the committed file and this function equal, so the two cannot drift apart.
    """
    entries = []
    held_open = open_findings()
    for key in sorted(keys_of(table)):
        if key in held_open:
            # Built and measured in every run, and open: one channel cannot find its slot.
            continue
        entry = table[key]
        entries.append(
            {
                "key": key,
                "file": f"{FILE_ROOT}/{key}.{entry['format']}",
                "sha256": None,
                "bytes": None,
                "rebuilt_each_run": True,
                "markers": dict(entry["markers"]),
                "proof": entry["proof"],
                "normalise": entry["normalise"],
                "origin": {
                    "stage": entry["stage"],
                    "tool": entry["tool"],
                    "version": "unpinned, measured per run (/app/tool-versions.txt, zoo-build.json)",
                    "os": "Debian trixie of the test image, amd64 and arm64",
                    "built": "2026-12-18 and again in every CI run",
                    "recipe": "ci/zoo/recipes/stage_a.md",
                },
                "licence": "CC0-1.0, written for this test set",
                "personal_data": "none, every name, number and address is invented",
            }
        )
    return {
        "note": [
            "Stage A of the leak zoo (plan 04-10): built new in every CI run by ci/zoo/build_ci.py,",
            "so there is no sha256 and no byte count. The recipe of every class stands in",
            "ci/zoo/recipes/stage_a.md; the proof runs right behind the build and again in the",
            "container test (tests/test_container_zoo_build.py). build_ci.fragment() writes this",
            "shape, and a test holds both equal.",
            "A class of this plan that stands in ci/zoo/open_findings.json is built and measured in",
            "every run all the same and carries no entry here: one of its channels cannot find a",
            "slot the class table promises it, and the builder holds the file against that finding.",
        ],
        "entries": entries,
    }


# -- the run -------------------------------------------------------------------------------------


def keys_of(table: Mapping[str, Any]) -> list[str]:
    """Every entry the class table gives to this plan."""
    return sorted(key for key, entry in table.items() if entry.get("plan") == PLAN)


def table_of(path: Path) -> dict[str, Any]:
    """The class table by key; a table that cannot be read is a refusal, never an assumption."""
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused(f"{path.name} cannot be read ({type(error).__name__})") from error
    entries = {item["key"]: item for item in content.get("entries", []) if isinstance(item.get("key"), str)}
    if not entries:
        raise Refused(f"{path.name} carries no entry")
    return entries


def preflight(table: Mapping[str, Any]) -> None:
    """Everything that can be decided before a single file exists, the normalisation lock first."""
    wanted = set(keys_of(table))
    known = set(RECIPES) | set(VARIANTS) | set(LABELS)
    for key in sorted(wanted - known):
        raise Refused(f"{key}: the class table gives it to plan {PLAN} and this builder has no recipe for it")
    for key in sorted(known - wanted):
        raise Refused(f"{key}: this builder has a recipe and the class table does not give it to plan {PLAN}")
    for key in sorted(known):
        entry = table[key]
        if entry.get("stage") != "A":
            raise Refused(f"{key}: stage {entry.get('stage')} is not built in a run")
    for key in sorted(set(VARIANTS) | set(LABELS)):
        guard_normalise(table[key])


def logo_picture(work: Path, run: Runner) -> bytes:
    """A letterhead logo that LibreOffice itself drew: the preview picture of a document it saved.

    The nogui build has no graphics export filter, and no picture may come from
    code of this repository (every byte of a zoo file is the work of a foreign
    tool). The preview picture LibreOffice writes into every ODF package is such
    a picture, so the logo is made in two steps with the same tool.
    """
    source = work / "logo.fodt"
    source.write_text(
        document(paragraph("AMT 04", "PBig"), width="4cm", height="2cm", margin="0.2cm"),
        encoding="utf-8",
    )
    made = convert(source, work / "logo-out", EXPORT_ODT, work, run)
    with zipfile.ZipFile(made) as archive:
        if THUMBNAIL not in archive.namelist():
            raise Refused("logo: LibreOffice wrote no preview picture to take the letterhead logo from")
        return archive.read(THUMBNAIL)


@dataclass
class Report:
    """What the run writes down: one record per entry plus the versions it measured with."""

    tools: dict[str, str]
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)


def line_of(key: str, record: Mapping[str, Any]) -> str:
    """One greppable line; it carries slots, channels and places, never a marker (T-04-04)."""
    where = ",".join(f"{slot}@{place}" for slot, place in record.get("where", {}).items())
    held = ";".join(label + ":" + ",".join(slots) for label, slots in record.get("open", {}).items())
    return (
        f"ZOO-BUILD key={key} file={record.get('file', DASH)} bytes={record.get('bytes', 0)} "
        f"ms={record.get('ms', 0)} found={','.join(record.get('found', [])) or DASH} "
        f"where={where or DASH} flags={','.join(record.get('flags', [])) or DASH} "
        f"counter={','.join(record.get('counter_check', [])) or 'clean'} result={record.get('result', DASH)}"
        f" open={held or DASH}"
    )


def build_one(key: str, table: Mapping[str, Any], outdir: Path, work: Path, run: Runner, logo: bytes) -> dict[str, Any]:
    """One LibreOffice class: source, conversion, proof, counter check, measurement."""
    entry = table[key]
    recipe = RECIPES[key]
    started = time.monotonic()
    source = work / f"{key}.fodt"
    source.write_text(recipe.source(entry["markers"], logo), encoding="utf-8")
    made = convert(source, work / f"out-{key}", recipe.export, work, run)
    target = outdir / FILE_ROOT / f"{key}.{entry['format']}"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(made.read_bytes())
    blob = target.read_bytes()
    record: dict[str, Any] = {
        "file": f"{FILE_ROOT}/{target.name}",
        "bytes": len(blob),
        **prove(entry, blob),
        "channels": per_channel(entry, blob),
        "notes": recipe.measure(Built(key, target, blob, channels(), entry["markers"])),
    }
    counterpart = entry.get("counterpart")
    if counterpart:
        other = outdir / FILE_ROOT / f"{counterpart}.{table[counterpart]['format']}"
        record["counter_check"] = counter_check(entry, other.read_bytes())
    else:
        record["notes"]["foreign_markers"] = foreign_markers(table, key, blob)
        if record["notes"]["foreign_markers"]:
            raise Refused(f"{key}: the counterpart carries a marker of another entry")
    record["ms"] = int((time.monotonic() - started) * 1000)
    record["result"] = "ok"
    return record


def build_variants(table: Mapping[str, Any], outdir: Path, work: Path, run: Runner) -> dict[str, dict[str, Any]]:
    """The four structure variants out of one source PDF, each proved through both of its channels."""
    values = {key: table[key]["markers"]["stream_text"] for key in sorted(VARIANTS)}
    source = work / "pdf_struct_source.fodt"
    source.write_text(source_structure(values, b""), encoding="utf-8")
    made = convert(source, work / "out-struct", EXPORT_PDF_DESTINATIONS, work, run)
    records: dict[str, dict[str, Any]] = {}
    neutral = (outdir / FILE_ROOT / "neutral_pdf.pdf").read_bytes()
    for key in sorted(VARIANTS):
        entry = table[key]
        started = time.monotonic()
        target = outdir / FILE_ROOT / f"{key}.{entry['format']}"
        qpdf_variant(entry, VARIANTS[key], made, target, run)
        blob = target.read_bytes()
        channel_hits = per_channel(entry, blob)
        record: dict[str, Any] = {
            "file": f"{FILE_ROOT}/{target.name}",
            "bytes": len(blob),
            **prove(entry, blob),
            "channels": channel_hits,
            "notes": {"options": list(VARIANTS[key]), "pages": pdf_pages(Built(key, target, blob, channels()))},
            "counter_check": counter_check(entry, neutral),
        }
        empty = sorted(name for name, slots in channel_hits.items() if not slots)
        if empty:
            raise Refused(f"{key}: the channels {empty} found nothing on their own")
        where = str(record["where"].get("stream_text", ""))
        if "--object-streams=generate" in VARIANTS[key] and "stream" not in where:
            raise Refused(f"{key}: the marker does not stand in a compressed object stream (found at {where})")
        if "--encrypt" in VARIANTS[key] and "decrypted" not in record["flags"]:
            raise Refused(f"{key}: the marker was not read out of the decrypted form (flags {record['flags']})")
        record["ms"] = int((time.monotonic() - started) * 1000)
        record["result"] = "ok"
        records[key] = record
    return records


def build_labels(table: Mapping[str, Any], outdir: Path, work: Path, run: Runner) -> dict[str, dict[str, Any]]:
    """Z03: a two page source without a marker, and qpdf writes the canary into its page labels.

    Three gates, each of them a refusal that names the key, and each of them a
    counted measurement and never a constant flag:

        the channels     a channel that finds nothing on its own is a refusal, the
                         same sentence as with the structure variants: a class
                         built with qpdf never rests on the raw stream pass of
                         libqpdf alone (pitfall 1, T-04-19).
        the prefixes     fewer than two of the prefixes that page_label_prefixes()
                         reads out of the number tree carry the marker. That
                         catches two different failures at once: "only the
                         computed form of pypdf carries it", which would prove
                         nothing about the file, and "the option reached one
                         section only", which would be a half applied class.
        the pages        fewer than two pages, because a second section of labels
                         needs a second page to begin at.
    """
    records: dict[str, dict[str, Any]] = {}
    neutral = (outdir / FILE_ROOT / "neutral_pdf.pdf").read_bytes()
    tools = channels()
    for key in sorted(LABELS):
        entry = table[key]
        started = time.monotonic()
        value = entry["markers"]["page_label"]
        source = work / f"{key}.fodt"
        source.write_text(source_page_labels(entry["markers"], b""), encoding="utf-8")
        made = convert(source, work / f"out-{key}", EXPORT_PDF, work, run)
        target = outdir / FILE_ROOT / f"{key}.{entry['format']}"
        options = label_options(value)
        qpdf_variant(entry, options, made, target, run)
        blob = target.read_bytes()
        channel_hits = per_channel(entry, blob)
        prefixes = tools.page_label_prefixes(blob)
        declared = sum(1 for prefix in prefixes if tools.raw_hit(prefix.encode(errors="replace"), value)[0])
        pages = pdf_pages(Built(key, target, blob, tools))
        record: dict[str, Any] = {
            "file": f"{FILE_ROOT}/{target.name}",
            "bytes": len(blob),
            **prove(entry, blob),
            "channels": channel_hits,
            # Numbers and options only, never a prefix value (T-04-04): the option of this
            # class carries the marker, so it goes into the report masked.
            "notes": {
                "options": masked_options(options, value),
                "pages": pages,
                "label_prefixes": len(prefixes),
                "declared_prefix_hits": declared,
            },
            "counter_check": counter_check(entry, neutral),
        }
        empty = sorted(name for name, slots in channel_hits.items() if not slots)
        if empty:
            raise Refused(f"{key}: the channels {empty} found nothing on their own")
        if declared < 2:
            raise Refused(
                f"{key}: {declared} of {len(prefixes)} declared label prefixes carry the marker, two are needed"
            )
        if pages < 2:
            raise Refused(f"{key}: the file has {pages} pages, so a second section of labels cannot begin")
        record["ms"] = int((time.monotonic() - started) * 1000)
        record["result"] = "ok"
        records[key] = record
    return records


def build(outdir: Path, table: Mapping[str, Any], run: Runner = run_group) -> Report:
    """Every entry of this plan: the counterparts first, then the classes, then the variants."""
    report = Report(tools=tool_versions())
    work = outdir / "work"
    work.mkdir(parents=True, exist_ok=True)
    logo = logo_picture(work, run)
    order = [*FIRST, *(key for key in sorted(RECIPES) if key not in FIRST)]
    for key in order:
        report.entries[key] = build_one(key, table, outdir, work, run, logo)
        report.lines.append(line_of(key, report.entries[key]))
    for key, record in build_variants(table, outdir, work, run).items():
        report.entries[key] = record
        report.lines.append(line_of(key, record))
    for key, record in build_labels(table, outdir, work, run).items():
        report.entries[key] = record
        report.lines.append(line_of(key, record))
    return report


def write_report(outdir: Path, report: Report, total_ms: int) -> None:
    """The report beside the files; plan 04-18 collects it as a measurement of the run."""
    data = {
        "tools": report.tools,
        "plan": PLAN,
        "ms": total_ms,
        "entries": report.entries,
    }
    temporary = outdir / f"{REPORT}.tmp"
    temporary.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(temporary, outdir / REPORT)


def usage() -> int:
    sys.stderr.write("usage: python -I build_ci.py <outdir> [--table <classes.json>]\n")
    return 2


def main(argv: list[str], run: Runner = run_group) -> int:
    rest = list(argv)
    path = HERE / CLASSES
    while rest and rest[0].startswith("--"):
        flag = rest.pop(0)
        if flag == "--table" and rest:
            path = Path(rest.pop(0))
        else:
            return usage()
    if len(rest) != 1:
        return usage()
    outdir = Path(rest[0])
    started = time.monotonic()
    try:
        table = table_of(path)
        preflight(table)
        report = build(outdir, table, run)
    except Refused as refusal:
        sys.stderr.write(f"{refusal}\n")
        return 2
    total = int((time.monotonic() - started) * 1000)
    for line in report.lines:
        print(line, flush=True)
    print(
        f"ZOO-BUILD-TOOLS soffice={report.tools['soffice']} qpdf={report.tools['qpdf']} "
        f"tesseract={report.tools[TESSERACT]}",
        flush=True,
    )
    ok = sum(1 for record in report.entries.values() if record.get("result") == "ok")
    print(f"ZOO-BUILD-TOTAL entries={len(report.entries)} ok={ok} ms={total}", flush=True)
    write_report(outdir, report, total)
    return 0 if ok == len(report.entries) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
