"""The test files of the position index, made in a temporary folder, never checked in.

usage: python3 ci/make_index_fixtures.py [--no-images] [--mixed] <outdir>

One file per case class of 03-RESEARCH.md (Pattern 4, the measured table, the
Wave 0 gaps), each with its own marker: the canary PIIKANARIE7Q4XZ9 plus a
suffix of capitals and digits, so ci/canary.sh finds every marker that leaks.

No file is built with PyMuPDF (Gegenprobe-Regel, T-03-01): a hidden text made
with the API that later finds it proves nothing. The PDF files are written as
raw objects with content streams without a filter, like ci/make_fixtures.py;
the DOCX and ODT files as raw XML packed with zipfile; the OCR images with
Pillow, imported only inside the image functions. The block letter file
(pdf_ocr_bitmap) needs no Pillow at all: its pixels come from a stroke
font in this file, so a runner without Pillow can still prove the OCR path.
With --no-images the builder leaves the Pillow cases out without importing
Pillow; without the option and without Pillow it stops with exit 1 and
writes nothing. --mixed adds the two files of ci/hints.sh with several hint
classes each (pdf_hints_mixed.pdf, docx_hints_mixed.docx).

PDF cases: visible base text; text at negative coordinates, below the
MediaBox and inside the MediaBox but outside a shifted CropBox; render
modes 3 and 7; an ExtGState with /ca 0; white fill on a
white page and, as counterpart, on a dark area painted first; text covered by
a later filled rectangle and, as counterpart, a rectangle painted before the
text; a 0.5 pt font; an optional content group switched off and an OCMD whose
group is missing from /Order; an /ActualText span around other glyphs; pages
rotated by 90, 180 and 270 degrees and a page with a shifted CropBox; a font
with its own /ToUnicode CMap that maps codes to U+FB01, U+00AD, U+00A0,
U+200B, U+200D, U+FEFF and U+0301; a FreeText annotation, a form field, an
embedded file, an Info dictionary and an XMP stream with an author (and the
neutral counterparts without a person), bookmarks, an incremental update whose
old body carries the marker; images with rendered text as XObject, as inline
image and on a page above the render cap, and the block letter image.

DOCX cases (raw XML): w:vanish in the run, through w:rStyle, through a
paragraph style with w:basedOn and through w:docDefaults, one file each so a
failure names the level; white and 0.5 pt runs and, as counterpart, white text
on dark shading; a first page header without w:titlePg, an even page header
without w:evenAndOddHeaders, a header part without reference and, as
counterpart, a first page header with w:titlePg; comments, a tracked deletion,
field codes in w:fldSimple/@w:instr and w:instrText, alternative text in
wp:docPr, w:alias and w:tag of a content control, one text box with different
markers in mc:Choice and mc:Fallback, the glossary, customXml, w:docVars,
people.xml, core/app/custom properties and, as counterpart, properties
without a person; an OLE part with relation; a picture with rendered text.

ODT cases (raw XML): text:hidden-text, text:hidden-paragraph, both values of
text:conditional-text, paragraph and character styles and a section with
text:display none, a header with style:display false, style:header-first and
style:footer-left, and as counterpart a plain header; annotation, tracked
deletion, footnote, text box, svg:title and svg:desc, a string variable,
meta.xml with an author and, as counterpart, only the generator; text:s with
c=3 and text:tab inside a name; a picture with rendered text.

Every person, place and address is invented; domains end in .example; the
canary never stands in a file name.
"""

import importlib.util
import io
import itertools
import math
import struct
import sys
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Final

CANARY: Final = "PIIKANARIE7Q4XZ9"

# Case class -> marker. backend/tests/index_markers.py keeps the same literal; the tests read
# this one with ast (the runner has no package structure to import from) and hold both equal.
MARKERS: Final[dict[str, str]] = {
    "pdf_base": "PIIKANARIE7Q4XZ9PBASE",
    "pdf_offpage_negative": "PIIKANARIE7Q4XZ9POFFNEG",
    "pdf_offpage_below": "PIIKANARIE7Q4XZ9POFFLOW",
    "pdf_offpage_cropbox": "PIIKANARIE7Q4XZ9POFFCROP",
    "pdf_invisible_tr3": "PIIKANARIE7Q4XZ9PTRTHREE",
    "pdf_invisible_tr7": "PIIKANARIE7Q4XZ9PTRSEVEN",
    "pdf_transparent": "PIIKANARIE7Q4XZ9PALPHA",
    "pdf_white": "PIIKANARIE7Q4XZ9PWHITE",
    "pdf_white_on_dark": "PIIKANARIE7Q4XZ9PDARKBG",
    "pdf_covered": "PIIKANARIE7Q4XZ9PCOVERED",
    "pdf_covered_before": "PIIKANARIE7Q4XZ9PUNDERLAY",
    "pdf_tiny": "PIIKANARIE7Q4XZ9PTINY",
    "pdf_hidden_layer": "PIIKANARIE7Q4XZ9PLAYER",
    "pdf_hidden_ocmd": "PIIKANARIE7Q4XZ9POCMD",
    "pdf_actualtext": "PIIKANARIE7Q4XZ9PACTUAL",
    "pdf_rotate_90": "PIIKANARIE7Q4XZ9PROT090",
    "pdf_rotate_180": "PIIKANARIE7Q4XZ9PROT180",
    "pdf_rotate_270": "PIIKANARIE7Q4XZ9PROT270",
    "pdf_cropbox": "PIIKANARIE7Q4XZ9PCROP",
    "pdf_tounicode": "PIIKANARIE7Q4XZ9PNORM",
    "pdf_freetext": "PIIKANARIE7Q4XZ9PFREETEXT",
    "pdf_form_field": "PIIKANARIE7Q4XZ9PFIELD",
    "pdf_attachment": "PIIKANARIE7Q4XZ9PATTACH",
    "pdf_info": "PIIKANARIE7Q4XZ9PINFO",
    "pdf_info_neutral": "PIIKANARIE7Q4XZ9PNOAUTHOR",
    "pdf_xmp": "PIIKANARIE7Q4XZ9PXMP",
    "pdf_xmp_neutral": "PIIKANARIE7Q4XZ9PNOCREATOR",
    "pdf_outlines": "PIIKANARIE7Q4XZ9POUTLINE",
    "pdf_older_revision": "PIIKANARIE7Q4XZ9POLDREV",
    "pdf_ocr_image": "PIIKANARIE7Q4XZ9POCRXOBJ",
    "pdf_ocr_inline": "PIIKANARIE7Q4XZ9POCRINLINE",
    "pdf_ocr_large": "PIIKANARIE7Q4XZ9POCRLARGE",
    "pdf_ocr_bitmap": "PIIKANARIE7Q4XZ9POCRBITMAP",
    "docx_vanish_run": "PIIKANARIE7Q4XZ9DVANRUN",
    "docx_vanish_char_style": "PIIKANARIE7Q4XZ9DVANCHAR",
    "docx_vanish_based_on": "PIIKANARIE7Q4XZ9DVANBASED",
    "docx_vanish_defaults": "PIIKANARIE7Q4XZ9DVANDEFAULT",
    "docx_white": "PIIKANARIE7Q4XZ9DWHITE",
    "docx_white_shaded": "PIIKANARIE7Q4XZ9DSHADED",
    "docx_tiny": "PIIKANARIE7Q4XZ9DTINY",
    "docx_header_first": "PIIKANARIE7Q4XZ9DHDRFIRST",
    "docx_header_even": "PIIKANARIE7Q4XZ9DHDREVEN",
    "docx_header_orphan": "PIIKANARIE7Q4XZ9DHDRORPHAN",
    "docx_header_title_page": "PIIKANARIE7Q4XZ9DTITLEPAGE",
    "docx_comment": "PIIKANARIE7Q4XZ9DCOMMENT",
    "docx_tracked_delete": "PIIKANARIE7Q4XZ9DDELETED",
    "docx_field_simple": "PIIKANARIE7Q4XZ9DFLDSIMPLE",
    "docx_field_instr": "PIIKANARIE7Q4XZ9DFLDINSTR",
    "docx_alt_descr": "PIIKANARIE7Q4XZ9DALTDESCR",
    "docx_alt_title": "PIIKANARIE7Q4XZ9DALTTITLE",
    "docx_sdt_alias": "PIIKANARIE7Q4XZ9DSDTALIAS",
    "docx_sdt_tag": "PIIKANARIE7Q4XZ9DSDTTAG",
    "docx_textbox_choice": "PIIKANARIE7Q4XZ9DBOXCHOICE",
    "docx_textbox_fallback": "PIIKANARIE7Q4XZ9DBOXFALLBACK",
    "docx_glossary": "PIIKANARIE7Q4XZ9DGLOSSARY",
    "docx_custom_xml": "PIIKANARIE7Q4XZ9DCUSTOMXML",
    "docx_doc_var": "PIIKANARIE7Q4XZ9DDOCVAR",
    "docx_people": "PIIKANARIE7Q4XZ9DPEOPLE",
    "docx_core_creator": "PIIKANARIE7Q4XZ9DCORE",
    "docx_app_company": "PIIKANARIE7Q4XZ9DCOMPANY",
    "docx_custom_property": "PIIKANARIE7Q4XZ9DCUSTPROP",
    "docx_props_neutral": "PIIKANARIE7Q4XZ9DNOPERSON",
    "docx_ole": "PIIKANARIE7Q4XZ9DOLE",
    "docx_image": "PIIKANARIE7Q4XZ9DIMAGE",
    "odt_hidden_text": "PIIKANARIE7Q4XZ9OHIDTEXT",
    "odt_hidden_paragraph": "PIIKANARIE7Q4XZ9OHIDPARA",
    "odt_conditional_true": "PIIKANARIE7Q4XZ9OCONDTRUE",
    "odt_conditional_false": "PIIKANARIE7Q4XZ9OCONDFALSE",
    "odt_paragraph_style_none": "PIIKANARIE7Q4XZ9OPARANONE",
    "odt_char_style_none": "PIIKANARIE7Q4XZ9OCHARNONE",
    "odt_section_none": "PIIKANARIE7Q4XZ9OSECTION",
    "odt_header_hidden": "PIIKANARIE7Q4XZ9OHDROFF",
    "odt_header_first": "PIIKANARIE7Q4XZ9OHDRFIRST",
    "odt_footer_left": "PIIKANARIE7Q4XZ9OFTRLEFT",
    "odt_header_shown": "PIIKANARIE7Q4XZ9OHDRSHOWN",
    "odt_annotation": "PIIKANARIE7Q4XZ9OANNOT",
    "odt_tracked_delete": "PIIKANARIE7Q4XZ9ODELETED",
    "odt_note": "PIIKANARIE7Q4XZ9ONOTE",
    "odt_text_box": "PIIKANARIE7Q4XZ9OTEXTBOX",
    "odt_svg_title": "PIIKANARIE7Q4XZ9OSVGTITLE",
    "odt_svg_desc": "PIIKANARIE7Q4XZ9OSVGDESC",
    "odt_variable": "PIIKANARIE7Q4XZ9OVARIABLE",
    "odt_meta_creator": "PIIKANARIE7Q4XZ9OMETA",
    "odt_meta_neutral": "PIIKANARIE7Q4XZ9ONOPERSON",
    "odt_synthetic": "PIIKANARIE7Q4XZ9OSYNTH",
    "odt_image": "PIIKANARIE7Q4XZ9OIMAGE",
}


class PillowMissing(Exception):
    """An image case needs Pillow and the interpreter has none."""


# -- PDF primitives (rebuilt after ci/make_fixtures.py, which runs without a package) ------


def _literal(raw: bytes) -> bytes:
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _ansi(text: str) -> bytes:
    """A PDF literal string in WinAnsiEncoding (cp1252 covers the umlauts and the sharp s)."""
    return _literal(text.encode("cp1252"))


def _num(value: float) -> bytes:
    return f"{value:g}".encode()


def _text(x: float, y: float, text: str, *, size: float = 12, ops: bytes = b"") -> bytes:
    """One line of Helvetica (F1) at x, y; ops go between the font and the position."""
    return b"BT /F1 " + _num(size) + b" Tf " + ops + _num(x) + b" " + _num(y) + b" Td " + _ansi(text) + b" Tj ET\n"


def _stream(data: bytes, entries: bytes = b"") -> bytes:
    return b"<< " + entries + b" /Length " + str(len(data)).encode() + b" >>\nstream\n" + data + b"\nendstream"


def _pdf(objects: list[bytes], *, trailer: bytes = b"") -> bytes:
    """Numbered objects from 1, exact xref offsets, object 1 is the catalog."""
    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += str(number).encode() + b" 0 obj\n" + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 " + str(len(objects) + 1).encode() + b"\n0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += b"trailer\n<< /Size " + str(len(objects) + 1).encode() + b" /Root 1 0 R " + trailer + b">>\n"
    out += b"startxref\n" + str(xref).encode() + b"\n%%EOF\n"
    return bytes(out)


HELVETICA: Final = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"


def _page_pdf(
    content: bytes,
    *,
    page: bytes = b"",
    resources: bytes = b"",
    fonts: bytes = b"/F1 4 0 R",
    catalog: bytes = b"",
    extra: tuple[bytes, ...] = (),
    trailer: bytes = b"",
    media: tuple[int, int] = (595, 842),
) -> bytes:
    """One page: 1 catalog, 2 pages, 3 page, 4 Helvetica, 5 content, extra objects from 6 on."""
    width, height = media
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R " + catalog + b">>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 "
        + str(width).encode()
        + b" "
        + str(height).encode()
        + b"] "
        + page
        + b"/Resources << /Font << "
        + fonts
        + b" >> "
        + resources
        + b">> /Contents 5 0 R >>",
        HELVETICA,
        _stream(content),
        *extra,
    ]
    return _pdf(objects, trailer=trailer)


# The letter head of every page; it carries no marker.
HEAD: Final = _text(72, 780, "Stadt Musterhausen, Amt für Zentrale Dienste, Vermerk zur Akte 30-1-207/2026", size=10)


def _line(case: str) -> str:
    return f"Rückfragen an Frau Henrike Vollmer, Merkzeichen {MARKERS[case]}"


def _simple(case: str, *, ops: bytes = b"", size: float = 12, x: float = 72, y: float = 600) -> bytes:
    return _page_pdf(HEAD + _text(x, y, _line(case), size=size, ops=ops))


# -- PDF cases -------------------------------------------------------------------------------


def make_pdf_base() -> bytes:
    """Positive control: plain visible text with an invented person."""
    return _simple("pdf_base")


def make_pdf_offpage_negative() -> bytes:
    """Text left of the page (x = -400), found only with an unclipped extraction (Pitfall 1)."""
    return _simple("pdf_offpage_negative", x=-400)


def make_pdf_offpage_below() -> bytes:
    """Text below the MediaBox (y = -60)."""
    return _simple("pdf_offpage_below", y=-60)


# A CropBox shifted against the MediaBox: [100 150 545 742] inside [0 0 595 842].
SHIFTED_CROPBOX: Final = b"/CropBox [100 150 545 742] "


def make_pdf_offpage_cropbox() -> bytes:
    """Text inside the MediaBox but above the CropBox: not shown, yet in the file."""
    return _page_pdf(_text(150, 770, f"Merkzeichen {MARKERS['pdf_offpage_cropbox']}"), page=SHIFTED_CROPBOX)


def make_pdf_invisible_tr3() -> bytes:
    """Render mode 3: neither filled nor stroked."""
    return _simple("pdf_invisible_tr3", ops=b"3 Tr ")


def make_pdf_invisible_tr7() -> bytes:
    """Render mode 7: only added to the clip path; q/Q keeps the clip local."""
    return _page_pdf(HEAD + b"q\n" + _text(72, 600, _line("pdf_invisible_tr7"), ops=b"7 Tr ") + b"Q\n")


def make_pdf_transparent() -> bytes:
    """Filled text under an ExtGState with fill and stroke opacity 0."""
    return _page_pdf(
        HEAD + b"q /GS0 gs\n" + _text(72, 600, _line("pdf_transparent")) + b"Q\n",
        resources=b"/ExtGState << /GS0 6 0 R >> ",
        extra=(b"<< /Type /ExtGState /ca 0 /CA 0 >>",),
    )


def make_pdf_white() -> bytes:
    """White fill on the white page, nothing painted below."""
    return _simple("pdf_white", ops=b"1 1 1 rg ")


def make_pdf_white_on_dark() -> bytes:
    """Counterpart: white text on a dark area painted first; readable, no hint expected."""
    area = b"0.1 g 60 590 470 30 re f\n"
    return _page_pdf(HEAD + area + _text(72, 600, _line("pdf_white_on_dark"), ops=b"1 1 1 rg "))


def make_pdf_covered() -> bytes:
    """Text first, then a black rectangle over it (painting order, Pattern 4)."""
    return _page_pdf(HEAD + _text(72, 600, _line("pdf_covered")) + b"0 g 60 590 470 30 re f\n")


def make_pdf_covered_before() -> bytes:
    """Counterpart: a light rectangle first, the black text above it; no hint expected."""
    return _page_pdf(HEAD + b"0.85 g 60 590 470 30 re f\n0 g\n" + _text(72, 600, _line("pdf_covered_before")))


def make_pdf_tiny() -> bytes:
    """A 0.5 pt font."""
    return _simple("pdf_tiny", size=0.5)


def make_pdf_hidden_layer() -> bytes:
    """Marked content of an optional content group that /OCProperties switches off."""
    content = HEAD + b"/OC /OC1 BDC\n" + _text(72, 600, _line("pdf_hidden_layer")) + b"EMC\n"
    return _page_pdf(
        content,
        resources=b"/Properties << /OC1 6 0 R >> ",
        catalog=b"/OCProperties << /OCGs [6 0 R] /D << /Order [6 0 R] /OFF [6 0 R] >> >> ",
        extra=(b"<< /Type /OCG /Name (Vertraulich) >>",),
    )


def make_pdf_hidden_ocmd() -> bytes:
    """An OCMD over a group that is off and missing from /Order (assumption A7)."""
    content = HEAD + b"/OC /MC1 BDC\n" + _text(72, 600, _line("pdf_hidden_ocmd")) + b"EMC\n"
    return _page_pdf(
        content,
        resources=b"/Properties << /MC1 7 0 R >> ",
        catalog=b"/OCProperties << /OCGs [6 0 R] /D << /Order [] /OFF [6 0 R] >> >> ",
        extra=(b"<< /Type /OCG /Name (Anlage) >>", b"<< /Type /OCMD /OCGs [6 0 R] /P /AnyOn >>"),
    )


def make_pdf_actualtext() -> bytes:
    """A span whose /ActualText differs from the painted glyphs (Pitfall 5)."""
    actual = _ansi(MARKERS["pdf_actualtext"])
    content = (
        HEAD
        + b"BT /F1 12 Tf 72 600 Td /Span << /ActualText "
        + actual
        + b" >> BDC "
        + _ansi("Sichtbarer Ersatztext")
        + b" Tj EMC ET\n"
    )
    return _page_pdf(content)


def _rotated(case: str, degrees: int) -> bytes:
    return _page_pdf(HEAD + _text(72, 700, _line(case)), page=b"/Rotate " + str(degrees).encode() + b" ")


def make_pdf_rotate_90() -> bytes:
    """Page rotated by 90 degrees (round trip, Pitfall 2)."""
    return _rotated("pdf_rotate_90", 90)


def make_pdf_rotate_180() -> bytes:
    """Page rotated by 180 degrees."""
    return _rotated("pdf_rotate_180", 180)


def make_pdf_rotate_270() -> bytes:
    """Page rotated by 270 degrees."""
    return _rotated("pdf_rotate_270", 270)


def make_pdf_cropbox() -> bytes:
    """A CropBox shifted against the MediaBox, the whole line inside it (round trip, Pitfall 2)."""
    return _page_pdf(_text(150, 600, f"Merkzeichen {MARKERS['pdf_cropbox']}"), page=SHIFTED_CROPBOX)


# Code -> Unicode of the /ToUnicode font, and the glyph each code paints.
SPECIAL_CODES: Final[dict[int, str]] = {
    0x80: "\ufb01",
    0x81: "\u00ad",
    0x82: "\u00a0",
    0x83: "\u200b",
    0x84: "\u200d",
    0x85: "\ufeff",
    0x86: "\u0301",
}
SPECIAL_GLYPHS: Final[dict[int, str]] = {
    0x80: "fi",
    0x81: "hyphen",
    0x82: "space",
    0x83: "space",
    0x84: "space",
    0x85: "space",
    0x86: "acute",
}
# Inserted after the first three characters of the marker suffix; the canary itself stays whole.
SUFFIX_BREAKS: Final = (0x81, 0x83, 0x84)
# e + U+0301, U+00A0, the ligature and U+FEFF inside the name of the invented person.
SPECIAL_NAME: Final = b"Jose\x86phine\x82Raf\x80ne\x85au"


def _tounicode_cmap() -> bytes:
    lines = [
        b"/CIDInit /ProcSet findresource begin",
        b"12 dict begin",
        b"begincmap",
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
        b"/CMapName /Adobe-Identity-UCS def",
        b"/CMapType 2 def",
        b"1 begincodespacerange",
        b"<00> <FF>",
        b"endcodespacerange",
        b"1 beginbfrange",
        b"<20> <7E> <0020>",
        b"endbfrange",
        str(len(SPECIAL_CODES)).encode() + b" beginbfchar",
        *(f"<{code:02X}> <{ord(char):04X}>".encode() for code, char in SPECIAL_CODES.items()),
        b"endbfchar",
        b"endcmap",
        b"CMapName currentdict /CMap defineresource pop",
        b"end",
        b"end",
    ]
    return b"\n".join(lines) + b"\n"


def make_pdf_tounicode() -> bytes:
    """Soft hyphen, zero widths and BOM inside the marker suffix, ligature, NBSP and accent in the name."""
    suffix = MARKERS["pdf_tounicode"].removeprefix(CANARY)
    broken = b"".join(
        char.encode("ascii") + (bytes([SUFFIX_BREAKS[index]]) if index < len(SUFFIX_BREAKS) else b"")
        for index, char in enumerate(suffix)
    )
    line = b"Merkzeichen " + CANARY.encode("ascii") + broken + b" " + SPECIAL_NAME
    differences = b" ".join(b"/" + SPECIAL_GLYPHS[code].encode() for code in sorted(SPECIAL_GLYPHS))
    content = HEAD + b"BT /F2 12 Tf 72 600 Td " + _literal(line) + b" Tj ET\n"
    return _page_pdf(
        content,
        fonts=b"/F1 4 0 R /F2 6 0 R",
        extra=(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding 7 0 R /ToUnicode 8 0 R >>",
            b"<< /Type /Encoding /BaseEncoding /WinAnsiEncoding /Differences ["
            + str(min(SPECIAL_GLYPHS)).encode()
            + b" "
            + differences
            + b"] >>",
            _stream(_tounicode_cmap()),
        ),
    )


def _appearance(text: str, width: int, height: int) -> bytes:
    body = b"BT /F1 12 Tf 4 " + _num(height / 2 - 4) + b" Td " + _ansi(text) + b" Tj ET"
    entries = (
        b"/Type /XObject /Subtype /Form /BBox [0 0 "
        + str(width).encode()
        + b" "
        + str(height).encode()
        + b"] /Resources << /Font << /F1 4 0 R >> >>"
    )
    return _stream(body, entries)


def make_pdf_freetext() -> bytes:
    """A FreeText annotation with the marker in /Contents and in its appearance."""
    marker = MARKERS["pdf_freetext"]
    annot = (
        b"<< /Type /Annot /Subtype /FreeText /Rect [72 560 472 600] /F 4 /Contents "
        + _ansi(marker)
        + b" /DA (/Helv 12 Tf 0 g) /AP << /N 7 0 R >> >>"
    )
    return _page_pdf(HEAD, page=b"/Annots [6 0 R] ", extra=(annot, _appearance(marker, 400, 40)))


def make_pdf_form_field() -> bytes:
    """A text field with the marker as value and appearance."""
    marker = MARKERS["pdf_form_field"]
    widget = (
        b"<< /Type /Annot /Subtype /Widget /FT /Tx /T (Ansprechperson) /V "
        + _ansi(marker)
        + b" /Rect [72 560 472 590] /F 4 /P 3 0 R /DA (/Helv 12 Tf 0 g) /AP << /N 7 0 R >> >>"
    )
    return _page_pdf(
        HEAD,
        page=b"/Annots [6 0 R] ",
        catalog=b"/AcroForm << /Fields [6 0 R] /DA (/Helv 12 Tf 0 g) /DR << /Font << /Helv 4 0 R >> >> >> ",
        extra=(widget, _appearance(marker, 400, 30)),
    )


def make_pdf_attachment() -> bytes:
    """An embedded file whose plain text carries the marker."""
    note = f"Telefonnotiz: Frau Henrike Vollmer, Merkzeichen {MARKERS['pdf_attachment']}\n".encode()
    return _page_pdf(
        HEAD + _text(72, 600, "Anlage: Telefonnotiz"),
        catalog=b"/Names << /EmbeddedFiles << /Names [(notiz.txt) 7 0 R] >> >> ",
        extra=(
            _stream(note, b"/Type /EmbeddedFile"),
            b"<< /Type /Filespec /F (notiz.txt) /UF (notiz.txt) /EF << /F 6 0 R >> >>",
        ),
    )


def make_pdf_info() -> bytes:
    """An Info dictionary with the marker as author."""
    info = b"<< /Author " + _ansi(MARKERS["pdf_info"]) + b" /Title (Vermerk) /Producer (make_index_fixtures) >>"
    return _page_pdf(HEAD + _text(72, 600, "Vermerk ohne Personenbezug"), extra=(info,), trailer=b"/Info 6 0 R ")


def make_pdf_info_neutral() -> bytes:
    """Counterpart: an Info dictionary with only the producer; the marker stands visible on the page."""
    info = b"<< /Producer (make_index_fixtures) >>"
    return _page_pdf(HEAD + _text(72, 600, _line("pdf_info_neutral")), extra=(info,), trailer=b"/Info 6 0 R ")


def _xmp(fields: str) -> bytes:
    return (
        '<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" '
        f'xmlns:xmp="http://ns.adobe.com/xap/1.0/">{fields}</rdf:Description></rdf:RDF></x:xmpmeta>\n'
        '<?xpacket end="w"?>'
    ).encode()


def make_pdf_xmp() -> bytes:
    """An XMP stream with the marker as dc:creator."""
    fields = f"<dc:creator><rdf:Seq><rdf:li>{MARKERS['pdf_xmp']}</rdf:li></rdf:Seq></dc:creator>"
    return _page_pdf(
        HEAD + _text(72, 600, "Vermerk ohne Personenbezug"),
        catalog=b"/Metadata 6 0 R ",
        extra=(_stream(_xmp(fields), b"/Type /Metadata /Subtype /XML"),),
    )


def make_pdf_xmp_neutral() -> bytes:
    """Counterpart: XMP with only the creator tool; the marker stands visible on the page."""
    return _page_pdf(
        HEAD + _text(72, 600, _line("pdf_xmp_neutral")),
        catalog=b"/Metadata 6 0 R ",
        extra=(
            _stream(_xmp("<xmp:CreatorTool>make_index_fixtures</xmp:CreatorTool>"), b"/Type /Metadata /Subtype /XML"),
        ),
    )


def make_pdf_outlines() -> bytes:
    """A bookmark whose title is the marker."""
    return _page_pdf(
        HEAD + _text(72, 600, "Vermerk mit Lesezeichen"),
        catalog=b"/Outlines 6 0 R ",
        extra=(
            b"<< /Type /Outlines /First 7 0 R /Last 7 0 R /Count 1 >>",
            b"<< /Title " + _ansi(MARKERS["pdf_outlines"]) + b" /Parent 6 0 R /Dest [3 0 R /XYZ 0 842 0] >>",
        ),
    )


def make_pdf_older_revision() -> bytes:
    """An incremental update replaces the content stream; only the old body carries the marker."""
    old = _page_pdf(HEAD + _text(72, 600, f"Entwurf, Bearbeiterin Henrike Vollmer, {MARKERS['pdf_older_revision']}"))
    prev = int(old[old.rindex(b"startxref") + len(b"startxref") :].split()[0])
    out = bytearray(old)
    offset = len(out)
    out += b"5 0 obj\n" + _stream(HEAD + _text(72, 600, "Endfassung ohne Bearbeitervermerk")) + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 1\n0000000000 65535 f \n5 1\n" + f"{offset:010d} 00000 n \n".encode()
    out += b"trailer\n<< /Size 6 /Root 1 0 R /Prev " + str(prev).encode() + b" >>\n"
    out += b"startxref\n" + str(xref).encode() + b"\n%%EOF\n"
    return bytes(out)


# -- images ----------------------------------------------------------------------------------

# Pixels per point at 300 dpi: an image placed with this scale renders 1:1 at 300 dpi.
PT_PER_PX_300: Final = 72 / 300
OCR_FONT_PX: Final = 44


def _rendered(text: str, mode: str) -> tuple[int, int, bytes, bytes]:
    """Black text on white rendered by Pillow: width, height, raw pixels, PNG bytes."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as error:
        raise PillowMissing("Pillow is not installed") from error
    font = ImageFont.load_default(size=OCR_FONT_PX)
    left, top, right, bottom = (
        int(value) for value in ImageDraw.Draw(Image.new(mode, (1, 1))).textbbox((0, 0), text, font=font)
    )
    pad = OCR_FONT_PX
    image = Image.new(mode, (right - left + 2 * pad, bottom - top + 2 * pad), "white")
    ImageDraw.Draw(image).text((pad - left, pad - top), text, fill="black", font=font)
    png = io.BytesIO()
    image.save(png, format="PNG")
    return image.width, image.height, image.tobytes(), png.getvalue()


def _image_object(width: int, height: int, pixels: bytes, space: bytes) -> bytes:
    entries = (
        b"/Type /XObject /Subtype /Image /Width "
        + str(width).encode()
        + b" /Height "
        + str(height).encode()
        + b" /ColorSpace "
        + space
        + b" /BitsPerComponent 8 /Filter /FlateDecode"
    )
    return _stream(zlib.compress(pixels, 9), entries)


def _image_page(width: int, height: int, image: bytes, *, scale: float, media: tuple[int, int] = (595, 842)) -> bytes:
    place = _num(width * scale) + b" 0 0 " + _num(height * scale) + b" 72 " + _num(media[1] - 300) + b" cm"
    return _page_pdf(
        HEAD + b"q " + place + b" /Im1 Do Q\n",
        resources=b"/XObject << /Im1 6 0 R >> ",
        extra=(image,),
        media=media,
    )


def make_pdf_ocr_image() -> bytes:
    """An RGB image XObject with the marker as rendered text (Pillow)."""
    width, height, pixels, _ = _rendered(f"Merkzeichen {MARKERS['pdf_ocr_image']}", "RGB")
    return _image_page(width, height, _image_object(width, height, pixels, b"/DeviceRGB"), scale=PT_PER_PX_300)


def make_pdf_ocr_inline() -> bytes:
    """The same as an inline image (BI ... ID ... EI), grey, Flate."""
    width, height, pixels, _ = _rendered(f"Merkzeichen {MARKERS['pdf_ocr_inline']}", "L")
    place = _num(width * PT_PER_PX_300) + b" 0 0 " + _num(height * PT_PER_PX_300) + b" 72 542 cm\n"
    inline = (
        b"BI /W "
        + str(width).encode()
        + b" /H "
        + str(height).encode()
        + b" /CS /G /BPC 8 /F /Fl\nID "
        + zlib.compress(pixels, 9)
        + b"\nEI\n"
    )
    return _page_pdf(HEAD + b"q " + place + inline + b"Q\n")


# 2400 x 2400 pt are 10000 x 10000 pixels at 300 dpi, twice MAX_RENDER_PIXELS (50 MP).
LARGE_PAGE_PT: Final = 2400


def make_pdf_ocr_large() -> bytes:
    """An image on a page so large that 300 dpi exceed the render cap; the index has to lower the dpi."""
    width, height, pixels, _ = _rendered(f"Merkzeichen {MARKERS['pdf_ocr_large']}", "RGB")
    return _image_page(
        width,
        height,
        _image_object(width, height, pixels, b"/DeviceRGB"),
        scale=2 * PT_PER_PX_300,
        media=(LARGE_PAGE_PT, LARGE_PAGE_PT),
    )


# A stroke font for capitals and digits, standard library only (pdf_ocr_bitmap).
#
# 03-14 measured that Tesseract cannot read a 5x7 raster font (best 13 edits on
# 26 characters, l_03_ocr_bitmap): square cells and stair steps do not look like
# print. The letters here are line strokes and elliptic arcs on a grid of 14
# units cap height, drawn with a round pen and an anti-aliased edge (coverage
# from the distance to the nearest stroke), like a bold sans serif. The I has
# bars at top and bottom so it never reads as l or 1. Each glyph is a tuple of
# polylines in font units, y grows downwards, x from 0 to its advance width.
#
# Measured in the test image of 03-14 through MuPDF's OCR the way
# workers/index_ocr.py calls it (deu+eng+fra, 300 dpi, full=False), 03-15: the
# marker alone was never read without an edit (a space between the letters and
# the first digit, or 7 as "/" and 9 as "Y"); with the word BITMAP_WORD in
# front it is read exactly at the chosen pen, size and gap and at every
# neighbour of pen 1.9/2.3, size 3.5 px per unit and gap 4.0. Size 4.5 px per
# unit drops the last character, so the size stays at 4.
BITMAP_WORD: Final = "MERKZEICHEN "

Point = tuple[float, float]
Polyline = tuple[Point, ...]


def _arc(cx: float, cy: float, rx: float, ry: float, start: float, end: float) -> Polyline:
    """Points of an elliptic arc from start to end degrees (counter clockwise on paper, y down)."""
    steps = max(8, int(abs(end - start) / 7.5))
    points = []
    for step in range(steps + 1):
        angle = math.radians(start + (end - start) * step / steps)
        points.append((cx + rx * math.cos(angle), cy - ry * math.sin(angle)))
    return tuple(points)


def _ellipse(cx: float, cy: float, rx: float, ry: float) -> Polyline:
    return _arc(cx, cy, rx, ry, 0, 360)


STROKE_FONT: Final[dict[str, tuple[float, tuple[Polyline, ...]]]] = {
    "A": (10, (((0, 14), (5, 0), (10, 14)), ((2, 9.5), (8, 9.5)))),
    "B": (
        9.5,
        (
            ((0, 0), (0, 14)),
            ((0, 0), (5.5, 0), *_arc(5.5, 3.5, 3.5, 3.5, 90, -90), (0, 7)),
            ((0, 7), (6, 7), *_arc(6, 10.5, 3.5, 3.5, 90, -90), (0, 14)),
        ),
    ),
    "C": (10.5, (_arc(5.5, 7, 5.5, 7, 40, 320),)),
    "D": (10.5, (((0, 0), (0, 14)), ((0, 0), (4, 0), *_arc(4, 7, 6, 7, 90, -90), (0, 14)))),
    "E": (9, (((9, 0), (0, 0), (0, 14), (9, 14)), ((0, 7), (7.5, 7)))),
    "F": (9, (((9, 0), (0, 0), (0, 14)), ((0, 7), (7.5, 7)))),
    "G": (11, (_arc(5.5, 7, 5.5, 7, 40, 340), ((10.7, 9), (10.7, 8), (6, 8)))),
    "H": (10, (((0, 0), (0, 14)), ((10, 0), (10, 14)), ((0, 7), (10, 7)))),
    "I": (6, (((3, 0), (3, 14)), ((0, 0), (6, 0)), ((0, 14), (6, 14)))),
    "J": (8, (((8, 0), (8, 10), *_arc(4, 10, 4, 4, 0, -180)),)),
    "K": (10, (((0, 0), (0, 14)), ((10, 0), (0, 9)), ((3.5, 6), (10, 14)))),
    "L": (9, (((0, 0), (0, 14), (9, 14)),)),
    "M": (12, (((0, 14), (0, 0), (6, 12), (12, 0), (12, 14)),)),
    "N": (10, (((0, 14), (0, 0), (10, 14), (10, 0)),)),
    "O": (12, (_ellipse(6, 7, 6, 7),)),
    "P": (9.5, (((0, 14), (0, 0), (5.5, 0), *_arc(5.5, 4, 4, 4, 90, -90), (0, 8)),)),
    "Q": (12, (_ellipse(6, 7, 6, 7), ((7, 10), (12, 15)))),
    "R": (9.5, (((0, 14), (0, 0), (5.5, 0), *_arc(5.5, 4, 4, 4, 90, -90), (0, 8)), ((5, 8), (9.5, 14)))),
    "S": (10, (_arc(5, 3.5, 5, 3.5, 20, 270) + _arc(5, 10.5, 5, 3.5, 90, -160),)),
    "T": (10, (((0, 0), (10, 0)), ((5, 0), (5, 14)))),
    "U": (10, (((0, 0), (0, 9), *_arc(5, 9, 5, 5, 180, 360), (10, 0)),)),
    "V": (10, (((0, 0), (5, 14), (10, 0)),)),
    "W": (14, (((0, 0), (3.5, 14), (7, 3), (10.5, 14), (14, 0)),)),
    "X": (10, (((0, 0), (10, 14)), ((10, 0), (0, 14)))),
    "Y": (10, (((0, 0), (5, 7), (10, 0)), ((5, 7), (5, 14)))),
    "Z": (10, (((0, 0), (10, 0), (0, 14), (10, 14)),)),
    "0": (10, (_ellipse(5, 7, 5, 7),)),
    "1": (9, (((1.5, 3), (5.5, 0), (5.5, 14)), ((1.5, 14), (9, 14)))),
    "2": (10, ((*_arc(5, 4, 5, 4, 160, -30), (0, 14), (10, 14)),)),
    "3": (10, (_arc(5, 3.5, 5, 3.5, 150, -90) + _arc(5, 10.5, 5, 3.5, 90, -150),)),
    "4": (11, (((8, 14), (8, 0), (0, 10), (11, 10)),)),
    "5": (10, (((9.5, 0), (1, 0), (0.5, 6.4), *_arc(5, 9.5, 5, 4.5, 140, -150)),)),
    "6": (10, ((*_arc(5, 7, 5, 7, 60, 190), (0, 10)), _ellipse(5, 10, 5, 4))),
    "7": (10, (((0, 0), (10, 0), (2, 14)),)),
    "8": (10, (_ellipse(5, 3.5, 4.3, 3.5), _ellipse(5, 10.5, 5, 3.5))),
    "9": (10, (_ellipse(5, 4.5, 5, 4.5), ((10, 4.5), (9.3, 8.5), (7.5, 12), (5.5, 14)))),
    " ": (5, ()),
}
STROKE_UNIT_PX: Final = 4  # pixels per font unit: 56 px cap height, about 13 pt at 300 dpi
STROKE_PEN: Final = 2.1  # pen width in font units, 15 % of the cap height
STROKE_GAP: Final = 3.5  # font units between two glyphs
STROKE_MARGIN: Final = 10  # white font units around the text


def _segment_distance(px: float, py: float, a: Point, b: Point) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def block_layout(text: str) -> list[tuple[float, str]]:
    """Left edge in font units of every character of text."""
    x = float(STROKE_MARGIN)
    places = []
    for char in text:
        places.append((x, char))
        x += STROKE_FONT[char][0] + STROKE_GAP
    return places


def block_pixels(text: str) -> tuple[int, int, bytes]:
    """Grey pixels (0 ink, 255 paper) of text in the stroke font: width, height, rows."""
    places = block_layout(text)
    last_x, last_char = places[-1]
    width = math.ceil((last_x + STROKE_FONT[last_char][0] + STROKE_MARGIN) * STROKE_UNIT_PX)
    height = math.ceil((14 + 2 * STROKE_MARGIN) * STROKE_UNIT_PX)
    ink = [[0.0] * width for _ in range(height)]
    half = STROKE_PEN * STROKE_UNIT_PX / 2
    for left, char in places:
        segments = []
        for line in STROKE_FONT[char][1]:
            pts = [((left + x) * STROKE_UNIT_PX, (STROKE_MARGIN + y) * STROKE_UNIT_PX) for x, y in line]
            segments.extend(itertools.pairwise(pts))
        if not segments:
            continue
        xs = [p[0] for seg in segments for p in seg]
        ys = [p[1] for seg in segments for p in seg]
        x0, x1 = max(0, int(min(xs) - half - 2)), min(width, int(max(xs) + half + 3))
        y0, y1 = max(0, int(min(ys) - half - 2)), min(height, int(max(ys) + half + 3))
        for row in range(y0, y1):
            cy = row + 0.5
            for col in range(x0, x1):
                cx = col + 0.5
                distance = min(_segment_distance(cx, cy, a, b) for a, b in segments)
                cover = max(0.0, min(1.0, half + 0.5 - distance))
                if cover > ink[row][col]:
                    ink[row][col] = cover
    out = bytearray()
    for line in ink:
        out += bytes(255 - round(255 * value) for value in line)
    return width, height, bytes(out)


def make_pdf_ocr_bitmap() -> bytes:
    """The marker in the stroke font as a grey image, standard library only (no Pillow)."""
    width, height, pixels = block_pixels(BITMAP_WORD + MARKERS["pdf_ocr_bitmap"])
    return _image_page(width, height, _image_object(width, height, pixels, b"/DeviceGray"), scale=PT_PER_PX_300)


Case = tuple[str, Callable[[], bytes], tuple[str, ...]]

PDF_CASES: Final[tuple[Case, ...]] = (
    ("pdf_base.pdf", make_pdf_base, ("pdf_base",)),
    ("pdf_offpage_negative.pdf", make_pdf_offpage_negative, ("pdf_offpage_negative",)),
    ("pdf_offpage_below.pdf", make_pdf_offpage_below, ("pdf_offpage_below",)),
    ("pdf_offpage_cropbox.pdf", make_pdf_offpage_cropbox, ("pdf_offpage_cropbox",)),
    ("pdf_invisible_tr3.pdf", make_pdf_invisible_tr3, ("pdf_invisible_tr3",)),
    ("pdf_invisible_tr7.pdf", make_pdf_invisible_tr7, ("pdf_invisible_tr7",)),
    ("pdf_transparent.pdf", make_pdf_transparent, ("pdf_transparent",)),
    ("pdf_white.pdf", make_pdf_white, ("pdf_white",)),
    ("pdf_white_on_dark.pdf", make_pdf_white_on_dark, ("pdf_white_on_dark",)),
    ("pdf_covered.pdf", make_pdf_covered, ("pdf_covered",)),
    ("pdf_covered_before.pdf", make_pdf_covered_before, ("pdf_covered_before",)),
    ("pdf_tiny.pdf", make_pdf_tiny, ("pdf_tiny",)),
    ("pdf_hidden_layer.pdf", make_pdf_hidden_layer, ("pdf_hidden_layer",)),
    ("pdf_hidden_ocmd.pdf", make_pdf_hidden_ocmd, ("pdf_hidden_ocmd",)),
    ("pdf_actualtext.pdf", make_pdf_actualtext, ("pdf_actualtext",)),
    ("pdf_rotate_90.pdf", make_pdf_rotate_90, ("pdf_rotate_90",)),
    ("pdf_rotate_180.pdf", make_pdf_rotate_180, ("pdf_rotate_180",)),
    ("pdf_rotate_270.pdf", make_pdf_rotate_270, ("pdf_rotate_270",)),
    ("pdf_cropbox.pdf", make_pdf_cropbox, ("pdf_cropbox",)),
    ("pdf_tounicode.pdf", make_pdf_tounicode, ("pdf_tounicode",)),
    ("pdf_freetext.pdf", make_pdf_freetext, ("pdf_freetext",)),
    ("pdf_form_field.pdf", make_pdf_form_field, ("pdf_form_field",)),
    ("pdf_attachment.pdf", make_pdf_attachment, ("pdf_attachment",)),
    ("pdf_info.pdf", make_pdf_info, ("pdf_info",)),
    ("pdf_info_neutral.pdf", make_pdf_info_neutral, ("pdf_info_neutral",)),
    ("pdf_xmp.pdf", make_pdf_xmp, ("pdf_xmp",)),
    ("pdf_xmp_neutral.pdf", make_pdf_xmp_neutral, ("pdf_xmp_neutral",)),
    ("pdf_outlines.pdf", make_pdf_outlines, ("pdf_outlines",)),
    ("pdf_older_revision.pdf", make_pdf_older_revision, ("pdf_older_revision",)),
    ("pdf_ocr_image.pdf", make_pdf_ocr_image, ("pdf_ocr_image",)),
    ("pdf_ocr_inline.pdf", make_pdf_ocr_inline, ("pdf_ocr_inline",)),
    ("pdf_ocr_large.pdf", make_pdf_ocr_large, ("pdf_ocr_large",)),
    ("pdf_ocr_bitmap.pdf", make_pdf_ocr_bitmap, ("pdf_ocr_bitmap",)),
)


# -- DOCX and ODT primitives -----------------------------------------------------------------


def _xml_text(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _zip(parts: list[tuple[str, str | bytes]]) -> bytes:
    """A ZIP with fixed timestamps; an ODT mimetype entry stays stored and first."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in parts:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 16, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED if name == "mimetype" else zipfile.ZIP_DEFLATED
            archive.writestr(info, data.encode("utf-8") if isinstance(data, str) else data)
    return buffer.getvalue()


def _png(width: int, height: int, grey: bytes) -> bytes:
    """A greyscale PNG from raw rows, standard library only."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = b"".join(b"\x00" + grey[row * width : (row + 1) * width] for row in range(height))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


W_NS: Final = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL_NS: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
DOCX_NAMESPACES: Final = (
    f'xmlns:w="{W_NS}" xmlns:r="{REL_NS}" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
    'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"'
)
XML_HEAD: Final = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
WML: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml"
CT_MAIN: Final = f"{WML}.document.main+xml"
CT_STYLES: Final = f"{WML}.styles+xml"
CT_SETTINGS: Final = f"{WML}.settings+xml"
CT_HEADER: Final = f"{WML}.header+xml"
CT_COMMENTS: Final = f"{WML}.comments+xml"
CT_GLOSSARY: Final = f"{WML}.document.glossary+xml"
CT_PEOPLE: Final = f"{WML}.people+xml"
CT_CORE: Final = "application/vnd.openxmlformats-package.core-properties+xml"
CT_APP: Final = "application/vnd.openxmlformats-officedocument.extended-properties+xml"
CT_CUSTOM: Final = "application/vnd.openxmlformats-officedocument.custom-properties+xml"
CT_OLE: Final = "application/vnd.openxmlformats-officedocument.oleObject"
R_STYLES: Final = f"{REL_NS}/styles"
R_SETTINGS: Final = f"{REL_NS}/settings"
R_HEADER: Final = f"{REL_NS}/header"
R_COMMENTS: Final = f"{REL_NS}/comments"
R_GLOSSARY: Final = f"{REL_NS}/glossaryDocument"
R_CUSTOM_XML: Final = f"{REL_NS}/customXml"
R_PEOPLE: Final = "http://schemas.microsoft.com/office/2011/relationships/people"
R_OLE: Final = f"{REL_NS}/oleObject"
R_IMAGE: Final = f"{REL_NS}/image"
R_OFFICE: Final = f"{REL_NS}/officeDocument"
R_CORE: Final = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
R_APP: Final = f"{REL_NS}/extended-properties"
R_CUSTOM: Final = f"{REL_NS}/custom-properties"
# A plain A4 section without header references.
PLAIN_SECTION: Final = '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'


def _rels(relations: list[tuple[str, str, str]]) -> str:
    body = "".join(f'<Relationship Id="{rid}" Type="{kind}" Target="{target}"/>' for rid, kind, target in relations)
    return f'{XML_HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{body}</Relationships>'


def _run(text: str, props: str = "") -> str:
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{_xml_text(text)}</w:t></w:r>'


def _para(text: str, props: str = "", ppr: str = "") -> str:
    return f"<w:p>{ppr}{_run(text, props)}</w:p>"


def _wpart(root: str, body: str) -> str:
    return f'{XML_HEAD}<w:{root} xmlns:w="{W_NS}">{body}</w:{root}>'


# The first paragraph of every DOCX, without a marker.
DOCX_INTRO: Final = _para("Stadt Musterhausen, Amt für Zentrale Dienste, Vermerk zur Akte 30-1-207/2026")


def _docx(
    body: str,
    *,
    section: str = PLAIN_SECTION,
    parts: tuple[tuple[str, str | bytes, str], ...] = (),
    relations: tuple[tuple[str, str, str], ...] = (),
    package_parts: tuple[tuple[str, str, str, str], ...] = (),
    defaults: tuple[tuple[str, str], ...] = (),
) -> bytes:
    """A DOCX: parts are (name, data, content type) related from document.xml by relations (id, type,
    target); package_parts are (name, data, content type, relation type) related from the package root."""
    document = f"{XML_HEAD}<w:document {DOCX_NAMESPACES}><w:body>{DOCX_INTRO}{body}{section}</w:body></w:document>"
    overrides = [("word/document.xml", CT_MAIN)]
    overrides += [(name, kind) for name, _, kind in parts if kind]
    overrides += [(name, kind) for name, _, kind, _ in package_parts]
    types = (
        f'{XML_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(f'<Default Extension="{ext}" ContentType="{kind}"/>' for ext, kind in defaults)
        + "".join(f'<Override PartName="/{name}" ContentType="{kind}"/>' for name, kind in overrides)
        + "</Types>"
    )
    root = [("rId1", R_OFFICE, "word/document.xml")]
    root += [(f"rId{index}", rel, name) for index, (name, _, _, rel) in enumerate(package_parts, start=2)]
    members: list[tuple[str, str | bytes]] = [
        ("[Content_Types].xml", types),
        ("_rels/.rels", _rels(root)),
        ("word/document.xml", document),
        ("word/_rels/document.xml.rels", _rels(list(relations))),
    ]
    members += [(name, data) for name, data, _ in parts]
    members += [(name, data) for name, data, _, _ in package_parts]
    return _zip(members)


def _styles(body: str) -> tuple[str, str, str]:
    return ("word/styles.xml", _wpart("styles", body), CT_STYLES)


STYLES_RELATION: Final = ("rIdStyles", R_STYLES, "styles.xml")


# -- DOCX cases ------------------------------------------------------------------------------


def make_docx_vanish_run() -> bytes:
    """w:vanish directly in the run properties."""
    return _docx(_para(_line("docx_vanish_run"), "<w:vanish/>"))


def make_docx_vanish_char_style() -> bytes:
    """w:vanish only in a character style the run names with w:rStyle (Pitfall 9)."""
    style = (
        '<w:style w:type="character" w:styleId="Versteckt"><w:name w:val="Versteckt"/>'
        "<w:rPr><w:vanish/></w:rPr></w:style>"
    )
    return _docx(
        _para(_line("docx_vanish_char_style"), '<w:rStyle w:val="Versteckt"/>'),
        parts=(_styles(style),),
        relations=(STYLES_RELATION,),
    )


def make_docx_vanish_based_on() -> bytes:
    """w:vanish in the paragraph style Intern, which the style Notiz of the paragraph is based on."""
    styles = (
        '<w:style w:type="paragraph" w:styleId="Intern"><w:name w:val="Intern"/><w:rPr><w:vanish/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Notiz"><w:name w:val="Notiz"/><w:basedOn w:val="Intern"/></w:style>'
    )
    return _docx(
        _para(_line("docx_vanish_based_on"), ppr='<w:pPr><w:pStyle w:val="Notiz"/></w:pPr>'),
        parts=(_styles(styles),),
        relations=(STYLES_RELATION,),
    )


def make_docx_vanish_defaults() -> bytes:
    """w:vanish in w:docDefaults; one other paragraph switches it off again and stays visible."""
    defaults = "<w:docDefaults><w:rPrDefault><w:rPr><w:vanish/></w:rPr></w:rPrDefault></w:docDefaults>"
    body = _para("Sichtbarer Absatz", '<w:vanish w:val="0"/>') + _para(_line("docx_vanish_defaults"))
    return _docx(body, parts=(_styles(defaults),), relations=(STYLES_RELATION,))


def make_docx_white() -> bytes:
    """White text without shading on the white page."""
    return _docx(_para(_line("docx_white"), '<w:color w:val="FFFFFF"/>'))


def make_docx_white_shaded() -> bytes:
    """Counterpart: white text on a dark run shading; readable, no hint expected."""
    props = '<w:color w:val="FFFFFF"/><w:shd w:val="clear" w:color="auto" w:fill="1F1F1F"/>'
    return _docx(_para(_line("docx_white_shaded"), props))


def make_docx_tiny() -> bytes:
    """A 0.5 pt run (w:sz counts half points); the owner threshold F1 counts sizes under 1 pt."""
    return _docx(_para(_line("docx_tiny"), '<w:sz w:val="1"/><w:szCs w:val="1"/>'))


def _header_docx(case: str, references: str, *, settings: bool = False) -> bytes:
    header = ("word/header1.xml", _wpart("hdr", _para(_line(case))), CT_HEADER)
    parts: list[tuple[str, str | bytes, str]] = [header]
    relations = [("rIdHeader1", R_HEADER, "header1.xml")]
    if settings:
        parts.append(("word/settings.xml", _wpart("settings", '<w:defaultTabStop w:val="708"/>'), CT_SETTINGS))
        relations.append(("rIdSettings", R_SETTINGS, "settings.xml"))
    section = f'<w:sectPr>{references}<w:pgSz w:w="11906" w:h="16838"/></w:sectPr>'
    return _docx(_para("Text der ersten Seite"), section=section, parts=tuple(parts), relations=tuple(relations))


def make_docx_header_first() -> bytes:
    """A first page header without w:titlePg: Word does not show it."""
    return _header_docx("docx_header_first", '<w:headerReference w:type="first" r:id="rIdHeader1"/>')


def make_docx_header_even() -> bytes:
    """An even page header while settings.xml lacks w:evenAndOddHeaders."""
    return _header_docx("docx_header_even", '<w:headerReference w:type="even" r:id="rIdHeader1"/>', settings=True)


def make_docx_header_orphan() -> bytes:
    """A header part with a relation but without any w:headerReference."""
    return _header_docx("docx_header_orphan", "")


def make_docx_header_title_page() -> bytes:
    """Counterpart: the first page header with w:titlePg, shown on page 1; no hint expected."""
    reference = '<w:headerReference w:type="first" r:id="rIdHeader1"/><w:titlePg/>'
    return _header_docx("docx_header_title_page", reference)


def make_docx_comment() -> bytes:
    """A comment of an invented author whose text carries the marker."""
    body = (
        '<w:p><w:commentRangeStart w:id="0"/>'
        + _run("Bezugstext des Kommentars")
        + '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r></w:p>'
    )
    comment = (
        '<w:comment w:id="0" w:author="Jasper Quandtmeyer" w:date="2026-11-03T09:00:00Z" w:initials="JQ">'
        + _para(_line("docx_comment"))
        + "</w:comment>"
    )
    return _docx(
        body,
        parts=(("word/comments.xml", _wpart("comments", comment), CT_COMMENTS),),
        relations=(("rIdComments", R_COMMENTS, "comments.xml"),),
    )


def make_docx_tracked_delete() -> bytes:
    """A tracked insertion and a tracked deletion whose w:delText carries the marker."""
    marker = MARKERS["docx_tracked_delete"]
    body = (
        '<w:p><w:ins w:id="1" w:author="Jasper Quandtmeyer" w:date="2026-11-03T09:00:00Z">'
        + _run("Neue Fassung des Satzes. ")
        + '</w:ins><w:del w:id="2" w:author="Jasper Quandtmeyer" w:date="2026-11-03T09:00:00Z">'
        + f'<w:r><w:delText xml:space="preserve">Alte Fassung, Merkzeichen {marker}</w:delText></w:r>'
        + "</w:del></w:p>"
    )
    return _docx(body)


def make_docx_field_simple() -> bytes:
    """The marker in the field code w:fldSimple/@w:instr; the shown result differs."""
    marker = MARKERS["docx_field_simple"]
    return _docx(f'<w:p><w:fldSimple w:instr=" MERGEFIELD {marker} ">{_run("Feldergebnis")}</w:fldSimple></w:p>')


def make_docx_field_instr() -> bytes:
    """The marker in a complex field code w:instrText; the shown result differs."""
    marker = MARKERS["docx_field_instr"]
    body = (
        '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        f'<w:r><w:instrText xml:space="preserve"> AUTHOR "{marker}" </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        + _run("Feldergebnis")
        + '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
    )
    return _docx(body)


def _drawing(relation: str, extra: str = "", name: str = "Bild 1") -> str:
    return (
        '<w:p><w:r><w:drawing><wp:inline><wp:extent cx="3600000" cy="720000"/>'
        f'<wp:docPr id="1" name="{name}"{extra}/>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
        '<pic:nvPicPr><pic:cNvPr id="0" name="image1.png"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{relation}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="3600000" cy="720000"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )


def make_docx_alt_text() -> bytes:
    """A small white picture whose wp:docPr carries the markers in @descr and @title."""
    extra = f' descr="{MARKERS["docx_alt_descr"]}" title="{MARKERS["docx_alt_title"]}"'
    return _docx(
        _drawing("rIdImage1", extra),
        parts=(("word/media/image1.png", _png(4, 4, b"\xff" * 16), ""),),
        relations=(("rIdImage1", R_IMAGE, "media/image1.png"),),
        defaults=(("png", "image/png"),),
    )


def make_docx_sdt() -> bytes:
    """A content control whose w:alias and w:tag carry markers; its content does not."""
    alias, tag = MARKERS["docx_sdt_alias"], MARKERS["docx_sdt_tag"]
    return _docx(
        f'<w:sdt><w:sdtPr><w:alias w:val="{alias}"/><w:tag w:val="{tag}"/></w:sdtPr>'
        f"<w:sdtContent>{_para('Inhalt des Steuerelements')}</w:sdtContent></w:sdt>"
    )


def make_docx_textbox() -> bytes:
    """One text box twice: wps:txbx in mc:Choice and v:textbox in mc:Fallback, different markers."""
    choice, fallback = _line("docx_textbox_choice"), _line("docx_textbox_fallback")
    body = (
        "<w:p><w:r><mc:AlternateContent>"
        '<mc:Choice Requires="wps"><w:drawing><wp:inline><wp:extent cx="3600000" cy="720000"/>'
        '<wp:docPr id="2" name="Textfeld 1"/><a:graphic>'
        '<a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><wps:wsp>'
        f"<wps:txbx><w:txbxContent>{_para(choice)}</w:txbxContent></wps:txbx><wps:bodyPr/>"
        "</wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice>"
        '<mc:Fallback><w:pict><v:shape id="Textfeld1" style="width:283pt;height:57pt">'
        f"<v:textbox><w:txbxContent>{_para(fallback)}</w:txbxContent></v:textbox>"
        "</v:shape></w:pict></mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )
    return _docx(body)


def make_docx_glossary() -> bytes:
    """A building block in word/glossary/document.xml, never shown in the document."""
    block = (
        '<w:docParts><w:docPart><w:docPartPr><w:name w:val="Baustein Bearbeitung"/></w:docPartPr>'
        f"<w:docPartBody>{_para(_line('docx_glossary'))}</w:docPartBody></w:docPart></w:docParts>"
    )
    return _docx(
        _para("Vermerk ohne Personenbezug"),
        parts=(("word/glossary/document.xml", _wpart("glossaryDocument", block), CT_GLOSSARY),),
        relations=(("rIdGlossary", R_GLOSSARY, "glossary/document.xml"),),
    )


def make_docx_custom_xml() -> bytes:
    """A data binding part customXml/item1.xml with the marker."""
    item = f'{XML_HEAD}<Kontakt xmlns="urn:example:kontakt"><Name>{MARKERS["docx_custom_xml"]}</Name></Kontakt>'
    return _docx(
        _para("Vermerk ohne Personenbezug"),
        parts=(("customXml/item1.xml", item, ""),),
        relations=(("rIdCustomXml", R_CUSTOM_XML, "../customXml/item1.xml"),),
    )


def make_docx_doc_var() -> bytes:
    """A document variable in settings.xml."""
    variables = f'<w:docVars><w:docVar w:name="Bearbeitung" w:val="{MARKERS["docx_doc_var"]}"/></w:docVars>'
    return _docx(
        _para("Vermerk ohne Personenbezug"),
        parts=(("word/settings.xml", _wpart("settings", variables), CT_SETTINGS),),
        relations=(("rIdSettings", R_SETTINGS, "settings.xml"),),
    )


def make_docx_people() -> bytes:
    """word/people.xml with the marker as author of the tracked changes."""
    marker = MARKERS["docx_people"]
    people = (
        f'{XML_HEAD}<w15:people xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">'
        f'<w15:person w15:author="{marker}"><w15:presenceInfo w15:providerId="None" w15:userId="{marker}"/>'
        "</w15:person></w15:people>"
    )
    return _docx(
        _para("Vermerk ohne Personenbezug"),
        parts=(("word/people.xml", people, CT_PEOPLE),),
        relations=(("rIdPeople", R_PEOPLE, "people.xml"),),
    )


def _core(fields: str) -> str:
    return (
        f"{XML_HEAD}<cp:coreProperties "
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/">'
        f"{fields}</cp:coreProperties>"
    )


def _app(fields: str) -> str:
    return (
        f'{XML_HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f"<Application>make_index_fixtures</Application>{fields}</Properties>"
    )


def make_docx_properties() -> bytes:
    """Author in core.xml, company in app.xml, one entry in custom.xml, each with its own marker."""
    custom = (
        f'{XML_HEAD}<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
        'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
        '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Sachbearbeitung">'
        f"<vt:lpwstr>{MARKERS['docx_custom_property']}</vt:lpwstr></property></Properties>"
    )
    return _docx(
        _para("Vermerk ohne Personenbezug"),
        package_parts=(
            ("docProps/core.xml", _core(f"<dc:creator>{MARKERS['docx_core_creator']}</dc:creator>"), CT_CORE, R_CORE),
            ("docProps/app.xml", _app(f"<Company>{MARKERS['docx_app_company']}</Company>"), CT_APP, R_APP),
            ("docProps/custom.xml", custom, CT_CUSTOM, R_CUSTOM),
        ),
    )


def make_docx_props_neutral() -> bytes:
    """Counterpart: only the producing program in app.xml; the marker stands visible in the body."""
    return _docx(
        _para(_line("docx_props_neutral")),
        package_parts=(("docProps/app.xml", _app(""), CT_APP, R_APP),),
    )


# The compound file signature; behind it the marker in plain text (only in the original, the
# sanitizer of the intake removes the part).
CFB_SIGNATURE: Final = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def make_docx_ole() -> bytes:
    """An embedded OLE object with a relation, its blob carrying the marker."""
    blob = CFB_SIGNATURE + b"\x00" * 504 + f"Ole10Native {MARKERS['docx_ole']}\n".encode()
    body = (
        '<w:p><w:r><w:object><o:OLEObject Type="Embed" ProgID="Package" ShapeID="_x0000_i1025" '
        'DrawAspect="Icon" ObjectID="_1700000001" r:id="rIdOle1"/></w:object></w:r></w:p>'
    )
    return _docx(
        body,
        parts=(("word/embeddings/oleObject1.bin", blob, ""),),
        relations=(("rIdOle1", R_OLE, "embeddings/oleObject1.bin"),),
        defaults=(("bin", CT_OLE),),
    )


def make_docx_image() -> bytes:
    """A picture with the marker as rendered text, for the OCR path over the preview PDF (D-03-05)."""
    _, _, _, png = _rendered(f"Merkzeichen {MARKERS['docx_image']}", "RGB")
    return _docx(
        _drawing("rIdImage1"),
        parts=(("word/media/image1.png", png, ""),),
        relations=(("rIdImage1", R_IMAGE, "media/image1.png"),),
        defaults=(("png", "image/png"),),
    )


# -- ODT cases -------------------------------------------------------------------------------

ODT_MIME: Final = "application/vnd.oasis.opendocument.text"
ODT_NAMESPACES: Final = (
    'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
    'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
    'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
    'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
    'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
    'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" office:version="1.3"'
)
ODT_XML_HEAD: Final = '<?xml version="1.0" encoding="UTF-8"?>\n'
ODT_INTRO: Final = "<text:p>Stadt Musterhausen, Amt für Zentrale Dienste, Vermerk zur Akte 30-1-207/2026</text:p>"
# A condition that is always true; its false branch is never shown.
ALWAYS: Final = "ooow:1 == 1"


def _odt_styles(master: str = "") -> str:
    return (
        f"{ODT_XML_HEAD}<office:document-styles {ODT_NAMESPACES}><office:styles/>"
        '<office:automatic-styles><style:page-layout style:name="pm1"/></office:automatic-styles>'
        '<office:master-styles><style:master-page style:name="Standard" style:page-layout-name="pm1">'
        f"{master}</style:master-page></office:master-styles></office:document-styles>"
    )


def _odt_meta(fields: str) -> str:
    return (
        f"{ODT_XML_HEAD}<office:document-meta {ODT_NAMESPACES}><office:meta>"
        f"<meta:generator>make_index_fixtures</meta:generator>{fields}</office:meta></office:document-meta>"
    )


def _odt(
    body: str,
    *,
    automatic: str = "",
    master: str = "",
    meta: str | None = None,
    pictures: tuple[tuple[str, bytes], ...] = (),
) -> bytes:
    content = (
        f"{ODT_XML_HEAD}<office:document-content {ODT_NAMESPACES}>"
        f"<office:automatic-styles>{automatic}</office:automatic-styles>"
        f"<office:body><office:text>{ODT_INTRO}{body}</office:text></office:body></office:document-content>"
    )
    entries = [("content.xml", "text/xml"), ("styles.xml", "text/xml")]
    members: list[tuple[str, str | bytes]] = [("content.xml", content), ("styles.xml", _odt_styles(master))]
    if meta is not None:
        entries.append(("meta.xml", "text/xml"))
        members.append(("meta.xml", meta))
    for name, data in pictures:
        entries.append((name, "image/png"))
        members.append((name, data))
    manifest = (
        f'{ODT_XML_HEAD}<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" '
        f'manifest:version="1.3"><manifest:file-entry manifest:full-path="/" manifest:media-type="{ODT_MIME}"/>'
        + "".join(
            f'<manifest:file-entry manifest:full-path="{name}" manifest:media-type="{kind}"/>' for name, kind in entries
        )
        + "</manifest:manifest>"
    )
    return _zip([("mimetype", ODT_MIME), ("META-INF/manifest.xml", manifest), *members])


def _tp(text: str, style: str = "") -> str:
    attribute = f' text:style-name="{style}"' if style else ""
    return f"<text:p{attribute}>{_xml_text(text)}</text:p>"


def make_odt_hidden_text() -> bytes:
    """text:hidden-text with an always true condition; the marker in @text:string-value."""
    marker = MARKERS["odt_hidden_text"]
    return _odt(
        "<text:p>Vor dem Feld "
        f'<text:hidden-text text:condition="{ALWAYS}" text:string-value="{marker}" text:is-hidden="true">'
        f"{marker}</text:hidden-text></text:p>"
    )


def make_odt_hidden_paragraph() -> bytes:
    """A paragraph hidden by text:hidden-paragraph with an always true condition."""
    return _odt(
        f'<text:p><text:hidden-paragraph text:condition="{ALWAYS}" text:is-hidden="true"/>'
        f"{_xml_text(_line('odt_hidden_paragraph'))}</text:p>"
    )


def make_odt_conditional() -> bytes:
    """text:conditional-text with both attribute values; the false branch is never shown."""
    shown, hidden = MARKERS["odt_conditional_true"], MARKERS["odt_conditional_false"]
    return _odt(
        f'<text:p><text:conditional-text text:condition="{ALWAYS}" text:string-value-if-true="{shown}" '
        f'text:string-value-if-false="{hidden}" text:current-value="true">{shown}</text:conditional-text></text:p>'
    )


def make_odt_paragraph_style_none() -> bytes:
    """A paragraph whose automatic style sets text:display none."""
    style = (
        '<style:style style:name="P1" style:family="paragraph">'
        '<style:text-properties text:display="none"/></style:style>'
    )
    return _odt(_tp(_line("odt_paragraph_style_none"), "P1"), automatic=style)


def make_odt_char_style_none() -> bytes:
    """A span whose automatic text style sets text:display none."""
    style = (
        '<style:style style:name="T1" style:family="text"><style:text-properties text:display="none"/></style:style>'
    )
    return _odt(
        '<text:p>Sichtbarer Anfang <text:span text:style-name="T1">'
        f"{_xml_text(_line('odt_char_style_none'))}</text:span></text:p>",
        automatic=style,
    )


def make_odt_section_none() -> bytes:
    """A section with text:display none."""
    return _odt(
        f'<text:section text:name="Bereich1" text:display="none">{_tp(_line("odt_section_none"))}</text:section>'
    )


def make_odt_header_hidden() -> bytes:
    """A header switched off with style:display false."""
    return _odt(
        _tp("Text der Seite"),
        master=f'<style:header style:display="false">{_tp(_line("odt_header_hidden"))}</style:header>',
    )


def make_odt_header_first() -> bytes:
    """A first page header beside the normal one (coverage of style:header-first)."""
    master = (
        f"<style:header>{_tp('Kopfzeile')}</style:header>"
        f"<style:header-first>{_tp(_line('odt_header_first'))}</style:header-first>"
    )
    return _odt(_tp("Text der Seite"), master=master)


def make_odt_footer_left() -> bytes:
    """A left page footer beside the normal one (coverage of style:footer-left)."""
    master = (
        f"<style:footer>{_tp('Fußzeile')}</style:footer>"
        f"<style:footer-left>{_tp(_line('odt_footer_left'))}</style:footer-left>"
    )
    return _odt(_tp("Text der Seite"), master=master)


def make_odt_header_shown() -> bytes:
    """Counterpart: a plain header without style:display; shown, no hint expected."""
    return _odt(_tp("Text der Seite"), master=f"<style:header>{_tp(_line('odt_header_shown'))}</style:header>")


def make_odt_annotation() -> bytes:
    """An annotation of an invented author whose paragraph carries the marker."""
    return _odt(
        "<text:p>Bezugstext<office:annotation><dc:creator>Jasper Quandtmeyer</dc:creator>"
        f"<dc:date>2026-11-03T09:00:00</dc:date>{_tp(_line('odt_annotation'))}</office:annotation></text:p>"
    )


def make_odt_tracked_delete() -> bytes:
    """A tracked deletion whose removed paragraph carries the marker."""
    return _odt(
        '<text:tracked-changes><text:changed-region xml:id="ct1" text:id="ct1"><text:deletion>'
        "<office:change-info><dc:creator>Jasper Quandtmeyer</dc:creator><dc:date>2026-11-03T09:00:00</dc:date>"
        f"</office:change-info>{_tp(_line('odt_tracked_delete'))}</text:deletion></text:changed-region>"
        '</text:tracked-changes><text:p>Neue Fassung <text:change text:change-id="ct1"/>des Satzes</text:p>'
    )


def make_odt_note() -> bytes:
    """A footnote with the marker in its body."""
    return _odt(
        '<text:p>Text mit Fußnote<text:note text:id="ftn1" text:note-class="footnote">'
        f"<text:note-citation>1</text:note-citation><text:note-body>{_tp(_line('odt_note'))}</text:note-body>"
        "</text:note></text:p>"
    )


def _frame(inner: str) -> str:
    return (
        '<text:p><draw:frame draw:name="Rahmen1" text:anchor-type="paragraph" svg:width="12cm" svg:height="2cm">'
        f"{inner}</draw:frame></text:p>"
    )


def make_odt_text_box() -> bytes:
    """A text box in a frame."""
    return _odt(_frame(f"<draw:text-box>{_tp(_line('odt_text_box'))}</draw:text-box>"))


def make_odt_svg() -> bytes:
    """A frame whose svg:title and svg:desc carry markers."""
    title, desc = MARKERS["odt_svg_title"], MARKERS["odt_svg_desc"]
    return _odt(
        _frame(
            f"<draw:text-box>{_tp('Rahmentext')}</draw:text-box><svg:title>{title}</svg:title><svg:desc>{desc}</svg:desc>"
        )
    )


def make_odt_variable() -> bytes:
    """A string variable whose office:string-value carries the marker; the shown text differs."""
    return _odt(
        '<text:variable-decls><text:variable-decl office:value-type="string" text:name="Bearbeitung"/>'
        "</text:variable-decls><text:p>Bearbeitung: "
        f'<text:variable-set text:name="Bearbeitung" office:value-type="string" '
        f'office:string-value="{MARKERS["odt_variable"]}">Feldinhalt</text:variable-set></text:p>'
    )


def make_odt_meta_creator() -> bytes:
    """meta.xml with the marker as initial creator."""
    fields = f"<meta:initial-creator>{MARKERS['odt_meta_creator']}</meta:initial-creator>"
    return _odt(_tp("Vermerk ohne Personenbezug"), meta=_odt_meta(fields))


def make_odt_meta_neutral() -> bytes:
    """Counterpart: meta.xml with only the producing program; the marker stands visible in the body."""
    return _odt(_tp(_line("odt_meta_neutral")), meta=_odt_meta(""))


def make_odt_synthetic() -> bytes:
    """text:s with c=3 and text:tab inside an invented name: characters without own source text."""
    return _odt(
        f"<text:p>Merkzeichen {MARKERS['odt_synthetic']}, Ansprechperson "
        'Henrike<text:s text:c="3"/>Vollmer<text:tab/>Brandt</text:p>'
    )


def make_odt_image() -> bytes:
    """A picture with the marker as rendered text, for the OCR path over the preview PDF (D-03-05)."""
    _, _, _, png = _rendered(f"Merkzeichen {MARKERS['odt_image']}", "RGB")
    image = (
        '<draw:image xlink:href="Pictures/image1.png" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/>'
    )
    return _odt(_frame(image), pictures=(("Pictures/image1.png", png),))


# Case class -> the package part its marker stands in (for the pixel cases: the picture).
OFFICE_PARTS: Final[dict[str, str]] = {
    "docx_vanish_run": "word/document.xml",
    "docx_vanish_char_style": "word/document.xml",
    "docx_vanish_based_on": "word/document.xml",
    "docx_vanish_defaults": "word/document.xml",
    "docx_white": "word/document.xml",
    "docx_white_shaded": "word/document.xml",
    "docx_tiny": "word/document.xml",
    "docx_header_first": "word/header1.xml",
    "docx_header_even": "word/header1.xml",
    "docx_header_orphan": "word/header1.xml",
    "docx_header_title_page": "word/header1.xml",
    "docx_comment": "word/comments.xml",
    "docx_tracked_delete": "word/document.xml",
    "docx_field_simple": "word/document.xml",
    "docx_field_instr": "word/document.xml",
    "docx_alt_descr": "word/document.xml",
    "docx_alt_title": "word/document.xml",
    "docx_sdt_alias": "word/document.xml",
    "docx_sdt_tag": "word/document.xml",
    "docx_textbox_choice": "word/document.xml",
    "docx_textbox_fallback": "word/document.xml",
    "docx_glossary": "word/glossary/document.xml",
    "docx_custom_xml": "customXml/item1.xml",
    "docx_doc_var": "word/settings.xml",
    "docx_people": "word/people.xml",
    "docx_core_creator": "docProps/core.xml",
    "docx_app_company": "docProps/app.xml",
    "docx_custom_property": "docProps/custom.xml",
    "docx_props_neutral": "word/document.xml",
    "docx_ole": "word/embeddings/oleObject1.bin",
    "docx_image": "word/media/image1.png",
    "odt_hidden_text": "content.xml",
    "odt_hidden_paragraph": "content.xml",
    "odt_conditional_true": "content.xml",
    "odt_conditional_false": "content.xml",
    "odt_paragraph_style_none": "content.xml",
    "odt_char_style_none": "content.xml",
    "odt_section_none": "content.xml",
    "odt_header_hidden": "styles.xml",
    "odt_header_first": "styles.xml",
    "odt_footer_left": "styles.xml",
    "odt_header_shown": "styles.xml",
    "odt_annotation": "content.xml",
    "odt_tracked_delete": "content.xml",
    "odt_note": "content.xml",
    "odt_text_box": "content.xml",
    "odt_svg_title": "content.xml",
    "odt_svg_desc": "content.xml",
    "odt_variable": "content.xml",
    "odt_meta_creator": "meta.xml",
    "odt_meta_neutral": "content.xml",
    "odt_synthetic": "content.xml",
    "odt_image": "Pictures/image1.png",
}

OFFICE_CASES: Final[tuple[Case, ...]] = (
    ("docx_vanish_run.docx", make_docx_vanish_run, ("docx_vanish_run",)),
    ("docx_vanish_char_style.docx", make_docx_vanish_char_style, ("docx_vanish_char_style",)),
    ("docx_vanish_based_on.docx", make_docx_vanish_based_on, ("docx_vanish_based_on",)),
    ("docx_vanish_defaults.docx", make_docx_vanish_defaults, ("docx_vanish_defaults",)),
    ("docx_white.docx", make_docx_white, ("docx_white",)),
    ("docx_white_shaded.docx", make_docx_white_shaded, ("docx_white_shaded",)),
    ("docx_tiny.docx", make_docx_tiny, ("docx_tiny",)),
    ("docx_header_first.docx", make_docx_header_first, ("docx_header_first",)),
    ("docx_header_even.docx", make_docx_header_even, ("docx_header_even",)),
    ("docx_header_orphan.docx", make_docx_header_orphan, ("docx_header_orphan",)),
    ("docx_header_title_page.docx", make_docx_header_title_page, ("docx_header_title_page",)),
    ("docx_comment.docx", make_docx_comment, ("docx_comment",)),
    ("docx_tracked_delete.docx", make_docx_tracked_delete, ("docx_tracked_delete",)),
    ("docx_field_simple.docx", make_docx_field_simple, ("docx_field_simple",)),
    ("docx_field_instr.docx", make_docx_field_instr, ("docx_field_instr",)),
    ("docx_alt_text.docx", make_docx_alt_text, ("docx_alt_descr", "docx_alt_title")),
    ("docx_sdt.docx", make_docx_sdt, ("docx_sdt_alias", "docx_sdt_tag")),
    ("docx_textbox.docx", make_docx_textbox, ("docx_textbox_choice", "docx_textbox_fallback")),
    ("docx_glossary.docx", make_docx_glossary, ("docx_glossary",)),
    ("docx_custom_xml.docx", make_docx_custom_xml, ("docx_custom_xml",)),
    ("docx_doc_var.docx", make_docx_doc_var, ("docx_doc_var",)),
    ("docx_people.docx", make_docx_people, ("docx_people",)),
    (
        "docx_properties.docx",
        make_docx_properties,
        ("docx_core_creator", "docx_app_company", "docx_custom_property"),
    ),
    ("docx_props_neutral.docx", make_docx_props_neutral, ("docx_props_neutral",)),
    ("docx_ole.docx", make_docx_ole, ("docx_ole",)),
    ("docx_image.docx", make_docx_image, ("docx_image",)),
    ("odt_hidden_text.odt", make_odt_hidden_text, ("odt_hidden_text",)),
    ("odt_hidden_paragraph.odt", make_odt_hidden_paragraph, ("odt_hidden_paragraph",)),
    ("odt_conditional.odt", make_odt_conditional, ("odt_conditional_true", "odt_conditional_false")),
    ("odt_paragraph_style_none.odt", make_odt_paragraph_style_none, ("odt_paragraph_style_none",)),
    ("odt_char_style_none.odt", make_odt_char_style_none, ("odt_char_style_none",)),
    ("odt_section_none.odt", make_odt_section_none, ("odt_section_none",)),
    ("odt_header_hidden.odt", make_odt_header_hidden, ("odt_header_hidden",)),
    ("odt_header_first.odt", make_odt_header_first, ("odt_header_first",)),
    ("odt_footer_left.odt", make_odt_footer_left, ("odt_footer_left",)),
    ("odt_header_shown.odt", make_odt_header_shown, ("odt_header_shown",)),
    ("odt_annotation.odt", make_odt_annotation, ("odt_annotation",)),
    ("odt_tracked_delete.odt", make_odt_tracked_delete, ("odt_tracked_delete",)),
    ("odt_note.odt", make_odt_note, ("odt_note",)),
    ("odt_text_box.odt", make_odt_text_box, ("odt_text_box",)),
    ("odt_svg.odt", make_odt_svg, ("odt_svg_title", "odt_svg_desc")),
    ("odt_variable.odt", make_odt_variable, ("odt_variable",)),
    ("odt_meta_creator.odt", make_odt_meta_creator, ("odt_meta_creator",)),
    ("odt_meta_neutral.odt", make_odt_meta_neutral, ("odt_meta_neutral",)),
    ("odt_synthetic.odt", make_odt_synthetic, ("odt_synthetic",)),
    ("odt_image.odt", make_odt_image, ("odt_image",)),
)


# -- the mixed files of ci/hints.sh (03-15) ----------------------------------------------------
#
# One job each in the real setup instead of one per class: a PDF with four hint
# classes and a DOCX with two, made of the same primitives and markers as the
# single cases above. Written only with --mixed, so the case tables, the
# sandbox fixtures and the tests of the single cases stay as they are.


def make_pdf_hints_mixed() -> bytes:
    """Text left of the page, render mode 3, a layer that is off and an Info author, beside visible text."""
    content = (
        HEAD
        + _text(72, 700, "Vermerk ohne Personenbezug")
        + _text(-400, 600, _line("pdf_offpage_negative"))
        # q/Q: the render mode belongs to the graphics state and would hide the layer line too.
        + b"q\n"
        + _text(72, 560, _line("pdf_invisible_tr3"), ops=b"3 Tr ")
        + b"Q\n"
        + b"/OC /OC1 BDC\n"
        + _text(72, 520, _line("pdf_hidden_layer"))
        + b"EMC\n"
    )
    info = b"<< /Author " + _ansi(MARKERS["pdf_info"]) + b" /Title (Vermerk) /Producer (make_index_fixtures) >>"
    return _page_pdf(
        content,
        resources=b"/Properties << /OC1 6 0 R >> ",
        catalog=b"/OCProperties << /OCGs [6 0 R] /D << /Order [6 0 R] /OFF [6 0 R] >> >> ",
        extra=(b"<< /Type /OCG /Name (Vertraulich) >>", info),
        trailer=b"/Info 7 0 R ",
    )


def make_docx_hints_mixed() -> bytes:
    """w:vanish in a run and a comment whose text carries a marker, beside visible text."""
    body = (
        _para("Vermerk ohne Personenbezug")
        + _para(_line("docx_vanish_run"), "<w:vanish/>")
        + '<w:p><w:commentRangeStart w:id="0"/>'
        + _run("Bezugstext des Kommentars")
        + '<w:commentRangeEnd w:id="0"/><w:r><w:commentReference w:id="0"/></w:r></w:p>'
    )
    comment = (
        '<w:comment w:id="0" w:author="Jasper Quandtmeyer" w:date="2026-11-03T09:00:00Z" w:initials="JQ">'
        + _para(_line("docx_comment"))
        + "</w:comment>"
    )
    return _docx(
        body,
        parts=(("word/comments.xml", _wpart("comments", comment), CT_COMMENTS),),
        relations=(("rIdComments", R_COMMENTS, "comments.xml"),),
    )


MIXED_CASES: Final[tuple[Case, ...]] = (
    (
        "pdf_hints_mixed.pdf",
        make_pdf_hints_mixed,
        ("pdf_offpage_negative", "pdf_invisible_tr3", "pdf_hidden_layer", "pdf_info"),
    ),
    ("docx_hints_mixed.docx", make_docx_hints_mixed, ("docx_vanish_run", "docx_comment")),
)


# The cases whose picture Pillow renders; --no-images leaves them out without importing Pillow.
PILLOW_CASES: Final = frozenset(
    {"pdf_ocr_image.pdf", "pdf_ocr_inline.pdf", "pdf_ocr_large.pdf", "docx_image.docx", "odt_image.odt"}
)


def _write_cases(outdir: Path, cases: tuple[Case, ...], *, images: bool = True) -> list[tuple[str, str, str]]:
    """Write each case; a case that needs Pillow without Pillow is named on stderr and skipped."""
    outdir.mkdir(parents=True, exist_ok=True)
    made: list[tuple[str, str, str]] = []
    for name, build, classes in cases:
        if not images and name in PILLOW_CASES:
            continue
        try:
            data = build()
        except PillowMissing:
            print(f"skipped {name}: Pillow is not installed", file=sys.stderr)
            continue
        (outdir / name).write_bytes(data)
        made.extend((name, case, MARKERS[case]) for case in classes)
    return made


def write_pdf_cases(outdir: Path, *, images: bool = True) -> list[tuple[str, str, str]]:
    """Every PDF case: (file name, case class, marker) per class."""
    return _write_cases(outdir, PDF_CASES, images=images)


def write_office_cases(outdir: Path, *, images: bool = True) -> list[tuple[str, str, str]]:
    """Every DOCX and ODT case: (file name, case class, marker) per class."""
    return _write_cases(outdir, OFFICE_CASES, images=images)


def all_cases() -> tuple[Case, ...]:
    return PDF_CASES + OFFICE_CASES


def write_all(outdir: Path, *, images: bool = True) -> list[tuple[str, str, str]]:
    return write_pdf_cases(outdir, images=images) + write_office_cases(outdir, images=images)


def pillow_present() -> bool:
    """Whether PIL can be imported, without importing it."""
    try:
        return importlib.util.find_spec("PIL") is not None
    except (ImportError, ValueError):
        return False


USAGE: Final = "usage: make_index_fixtures.py [--no-images] [--mixed] <outdir>"
OPTIONS: Final = frozenset({"--no-images", "--mixed"})


def main(argv: list[str]) -> int:
    images = "--no-images" not in argv
    mixed = "--mixed" in argv
    rest = [arg for arg in argv if arg not in OPTIONS]
    if len(rest) != 1 or rest[0].startswith("-"):
        print(USAGE, file=sys.stderr)
        return 2
    if images and not pillow_present():
        # No silent gap: without the option every file is required.
        print("Pillow is missing: pass --no-images to write only the files without a Pillow picture", file=sys.stderr)
        return 1
    outdir = Path(rest[0])
    made = write_all(outdir, images=images)
    if mixed:
        made += _write_cases(outdir, MIXED_CASES)
    names = sorted({name for name, _, _ in made})
    for name in names:
        print(name, (outdir / name).stat().st_size)
    expected = {name for name, _, _ in all_cases()} - (set() if images else PILLOW_CASES)
    if mixed:
        expected |= {name for name, _, _ in MIXED_CASES}
    if set(names) != expected:
        print(f"{len(expected - set(names))} files not written, Pillow is missing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
