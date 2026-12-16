"""The markers of the position index fixtures and the one way to name them in a test output.

ci/make_index_fixtures.py writes one file per case class; every class carries
its own marker, the canary PIIKANARIE7Q4XZ9 plus a suffix of capitals and
digits (P for PDF, D for DOCX, O for ODT). Because every marker contains the
canary, ci/canary.sh finds any marker that leaks anywhere.

The builder runs in the CI runner without the package structure of the
backend, so it cannot import this module; it keeps the same literal table.
tests/test_ci_index_fixtures.py reads the builder table with ast and holds
both tables equal.

A marker never stands in the clear in an assert line or message (L-02-15,
T-03-02): tests name it through fingerprint() only.
"""

import hashlib
from typing import Final

CANARY: Final = "PIIKANARIE7Q4XZ9"
FINGERPRINT_CHARS: Final = 16

# Case class -> marker. Same literal as in ci/make_index_fixtures.py, value for value.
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

# Case class -> the hint word the index must report for it (closed list of plan 03-02, HintType).
# Classes missing here expect no hint: the positive controls, the counterparts in COUNTERPARTS and
# the pure coverage cases (rotation, CropBox, normalisation, text boxes, notes, header-first and
# footer-left of ODF, synthetic characters). The tests of 03-02 and 03-09 hold the words equal to
# HintType; 03-06 and 03-07 confirm the office words (sdt and the ODF variable as field_code,
# the conditional text by its false branch) or change them here with a reason.
CLASS_HINTS: Final[dict[str, str]] = {
    "pdf_offpage_negative": "offpage_text",
    "pdf_offpage_below": "offpage_text",
    "pdf_offpage_cropbox": "offpage_text",
    "pdf_invisible_tr3": "invisible_text",
    "pdf_invisible_tr7": "invisible_text",
    "pdf_transparent": "transparent_text",
    "pdf_white": "white_text",
    "pdf_covered": "covered_text",
    "pdf_tiny": "tiny_text",
    "pdf_hidden_layer": "hidden_layer",
    "pdf_hidden_ocmd": "hidden_layer",
    "pdf_actualtext": "actualtext_differs",
    "pdf_freetext": "annotation_text",
    "pdf_form_field": "form_field",
    "pdf_attachment": "attachment",
    "pdf_info": "document_properties",
    "pdf_xmp": "xmp_metadata",
    "pdf_outlines": "bookmarks",
    "pdf_older_revision": "older_revision",
    "pdf_ocr_image": "image_text_ocr",
    "pdf_ocr_inline": "image_text_ocr",
    "pdf_ocr_large": "ocr_low_resolution",
    "pdf_ocr_bitmap": "image_text_ocr",
    "docx_vanish_run": "hidden_text",
    "docx_vanish_char_style": "hidden_text",
    "docx_vanish_based_on": "hidden_text",
    "docx_vanish_defaults": "hidden_text",
    "docx_white": "white_text",
    "docx_tiny": "tiny_text",
    "docx_header_first": "unused_header_footer",
    "docx_header_even": "unused_header_footer",
    "docx_header_orphan": "unused_header_footer",
    "docx_comment": "comments",
    "docx_tracked_delete": "tracked_changes",
    "docx_field_simple": "field_code",
    "docx_field_instr": "field_code",
    "docx_alt_descr": "alt_text",
    "docx_alt_title": "alt_text",
    "docx_sdt_alias": "field_code",
    "docx_sdt_tag": "field_code",
    "docx_glossary": "hidden_part",
    "docx_custom_xml": "hidden_part",
    "docx_doc_var": "hidden_part",
    "docx_people": "document_properties",
    "docx_core_creator": "document_properties",
    "docx_app_company": "document_properties",
    "docx_custom_property": "document_properties",
    "docx_ole": "embedded_object",
    "docx_image": "image_text_ocr",
    "odt_hidden_text": "hidden_text",
    "odt_hidden_paragraph": "hidden_text",
    "odt_conditional_false": "hidden_text",
    "odt_paragraph_style_none": "hidden_text",
    "odt_char_style_none": "hidden_text",
    "odt_section_none": "hidden_text",
    "odt_header_hidden": "unused_header_footer",
    "odt_annotation": "comments",
    "odt_tracked_delete": "tracked_changes",
    "odt_svg_title": "alt_text",
    "odt_svg_desc": "alt_text",
    "odt_variable": "field_code",
    "odt_meta_creator": "document_properties",
    "odt_image": "image_text_ocr",
}

# The counterparts: the same construction without the case, so a hint there is a false alarm.
COUNTERPARTS: Final = frozenset(
    {
        "pdf_white_on_dark",
        "pdf_covered_before",
        "pdf_info_neutral",
        "pdf_xmp_neutral",
        "docx_white_shaded",
        "docx_header_title_page",
        "docx_props_neutral",
        "odt_header_shown",
        "odt_meta_neutral",
    }
)

# Classes whose marker stands only as pixels of an image: the raw bytes must not contain it,
# so only an OCR run can put it into the index.
PIXEL_ONLY: Final = frozenset(
    {"pdf_ocr_image", "pdf_ocr_inline", "pdf_ocr_large", "pdf_ocr_bitmap", "docx_image", "odt_image"}
)

# What the pdf_tounicode line gives after the normalisation of Pattern 2, behind its marker:
# e plus U+0301, U+00A0 between the names, the ligature U+FB01 and U+FEFF inside the surname.
NORMALIZED_NAME: Final = "Jos\u00e9phine Raffineau"
# What odt_synthetic gives as text behind its marker: text:s c=3 and text:tab inside the name.
SYNTHETIC_TEXT: Final = "Henrike   Vollmer\tBrandt"


def fingerprint(text: str) -> str:
    """The name of a marker in a test output: sha256, its first FINGERPRINT_CHARS hex characters."""
    return hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_CHARS]


def marker(case: str) -> str:
    """The marker of a case class; an unknown class is a KeyError, never a guess."""
    return MARKERS[case]
