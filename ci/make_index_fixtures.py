"""The test files of the position index, made in a temporary folder, never checked in.

usage: python3 ci/make_index_fixtures.py <outdir>

One file per case class of 03-RESEARCH.md (Pattern 4, the measured table, the
Wave 0 gaps), each with its own marker: the canary PIIKANARIE7Q4XZ9 plus a
suffix of capitals and digits, so ci/canary.sh finds every marker that leaks.

No file is built with PyMuPDF (Gegenprobe-Regel, T-03-01): a hidden text made
with the API that later finds it proves nothing. The PDF files are written as
raw objects with content streams without a filter, like ci/make_fixtures.py;
the DOCX and ODT files as raw XML packed with zipfile; the OCR images with
Pillow, imported only inside the image functions. The block letter file
(pdf_ocr_bitmap) needs no Pillow at all: its pixels come from a 5x7 raster
font in this file, so a runner without Pillow can still prove the OCR path.
Without Pillow the builder writes every other file, names each skipped one
on stderr and exits with 1.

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

Every person, place and address is invented; domains end in .example; the
canary never stands in a file name.
"""

import io
import sys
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
    info = b"<< /Title (Vermerk) /Producer (make_index_fixtures) >>"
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


# A 5x7 raster font for capitals and digits, standard library only (pdf_ocr_bitmap).
BLOCK_FONT: Final[dict[str, tuple[str, ...]]] = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": ("..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."),
}
BITMAP_CELL: Final = 8  # pixels per raster point, a square of 8 x 8
BITMAP_MARGIN: Final = 2  # white raster points around the text
BITMAP_ADVANCE: Final = 6  # raster points per character: 5 for the glyph, 1 gap


def block_pixels(text: str) -> tuple[int, int, bytes]:
    """Grey pixels (0 ink, 255 paper) of text in the block font: width, height, rows."""
    columns = 2 * BITMAP_MARGIN + BITMAP_ADVANCE * len(text) - 1
    rows = 7 + 2 * BITMAP_MARGIN
    width, height = columns * BITMAP_CELL, rows * BITMAP_CELL
    grid = [[False] * columns for _ in range(rows)]
    for index, char in enumerate(text):
        for row, bits in enumerate(BLOCK_FONT[char]):
            for col, bit in enumerate(bits):
                grid[BITMAP_MARGIN + row][BITMAP_MARGIN + index * BITMAP_ADVANCE + col] = bit == "#"
    out = bytearray()
    for row in grid:
        line = b"".join((b"\x00" if ink else b"\xff") * BITMAP_CELL for ink in row)
        out += line * BITMAP_CELL
    return width, height, bytes(out)


def make_pdf_ocr_bitmap() -> bytes:
    """The marker in block letters as a grey image, standard library only (no Pillow)."""
    width, height, pixels = block_pixels(MARKERS["pdf_ocr_bitmap"])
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


def _write_cases(outdir: Path, cases: tuple[Case, ...]) -> list[tuple[str, str, str]]:
    """Write each case; a case that needs Pillow without Pillow is named on stderr and skipped."""
    outdir.mkdir(parents=True, exist_ok=True)
    made: list[tuple[str, str, str]] = []
    for name, build, classes in cases:
        try:
            data = build()
        except PillowMissing:
            print(f"skipped {name}: Pillow is not installed", file=sys.stderr)
            continue
        (outdir / name).write_bytes(data)
        made.extend((name, case, MARKERS[case]) for case in classes)
    return made


def write_pdf_cases(outdir: Path) -> list[tuple[str, str, str]]:
    """Every PDF case: (file name, case class, marker) per class."""
    return _write_cases(outdir, PDF_CASES)


def all_cases() -> tuple[Case, ...]:
    return PDF_CASES


def write_all(outdir: Path) -> list[tuple[str, str, str]]:
    return write_pdf_cases(outdir)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: make_index_fixtures.py <outdir>", file=sys.stderr)
        return 2
    outdir = Path(argv[0])
    made = write_all(outdir)
    names = sorted({name for name, _, _ in made})
    for name in names:
        print(name, (outdir / name).stat().st_size)
    expected = {name for name, _, _ in all_cases()}
    if set(names) != expected:
        print(f"{len(expected) - len(names)} files not written, Pillow is missing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
