"""The markers of the leak checker fixtures, and what every layer owes at each of the files.

ci/make_leak_fixtures.py writes the PDF files the leak zoo does not have (plan 05-03).
Every place in them carries its own marker, the canary PIIKANARIE7Q4XZ9 plus a suffix of
capitals that starts with L, so ci/canary.sh finds any marker that leaks anywhere.

    MARKERS       slot -> marker, the same literal as in the builder; the test reads both
                  with ast and holds them equal
    REASONS       case -> why the zoo does not have it; a case without a reason is red
    EXPECTED      file -> layer -> page -> the values this layer has to find there. The
                  positive control and the leak stand in one table. Page None: found in
                  the file, but not in the text of a page (document information, an
                  annotation, an attachment)
    STRUCTURE     file -> the structure words of 05-05 the file has to raise, whatever
                  value is searched. A file that is missing in it raises none
    COUNTERPARTS  leak -> the file that lacks exactly this leak; none of the markers of
                  the leak may be found in it
    ONLY_LAYER    layer -> the file whose value this layer finds and no other one

What of EXPECTED is held by tests/test_ci_leak_fixtures.py: text_pypdf and text_pdfminer
with the two real engines, in both directions (a marker found and not promised is red as
well), raw with the reader of the zoo in ci/zoo/glyphs.py. The lines for text_pdfium and
pixel were measured once by hand on 2026-12-30 with PDFium 159.0.8149.0 and Tesseract
5.4.0 at 300 dpi; the suite repeats them from plan 05-21 and 05-09 on.

A marker never stands in the clear in an assert line or message (T-05-07): tests name it
through fingerprint() only.
"""

import hashlib
from collections.abc import Mapping
from typing import Final, NamedTuple

CANARY: Final = "PIIKANARIE7Q4XZ9"
FINGERPRINT_CHARS: Final = 16

# The layers of 05-05 as plain words: this table exists before the product module does.
TEXT_LAYERS: Final = ("text_pypdf", "text_pdfminer", "text_pdfium")
PDF_LAYERS: Final = (*TEXT_LAYERS, "raw", "pixel", "embedded_images")
LAYERS: Final = (*PDF_LAYERS, "office_text")

# Slot -> marker. Same literal as in ci/make_leak_fixtures.py, value for value.
MARKERS: Final[dict[str, str]] = {
    "visible_first": "PIIKANARIE7Q4XZ9LVERSTE",
    "visible_second": "PIIKANARIE7Q4XZ9LVZWEITE",
    "visible_image": "PIIKANARIE7Q4XZ9LVBLATT",
    "encodings_hex": "PIIKANARIE7Q4XZ9LEHEXE",
    "encodings_octal": "PIIKANARIE7Q4XZ9LEACHTER",
    "encodings_utf16": "PIIKANARIE7Q4XZ9LEUTFLANG",
    "encodings_pieces": "PIIKANARIE7Q4XZ9LETEILWERK",
    "encodings_break": "PIIKANARIE7Q4XZ9LEUMBRUCH",
    "filters_flate": "PIIKANARIE7Q4XZ9LFLATE",
    "filters_ascii85": "PIIKANARIE7Q4XZ9LFAMSEL",
    "filters_asciihex": "PIIKANARIE7Q4XZ9LFSECHZEHN",
    "filters_runlength": "PIIKANARIE7Q4XZ9LFLAUF",
    "filters_lzw": "PIIKANARIE7Q4XZ9LFWELCH",
    "annotation_title": "PIIKANARIE7Q4XZ9LATITEL",
    "annotation_contents": "PIIKANARIE7Q4XZ9LAMEMENTE",
    "annotation_rich": "PIIKANARIE7Q4XZ9LARUNDUM",
    "annotation_subject": "PIIKANARIE7Q4XZ9LASACHE",
    "annotation_popup": "PIIKANARIE7Q4XZ9LAPLATZT",
    "small_old_revision": "PIIKANARIE7Q4XZ9LREVALT",
    "attachment_nested": "PIIKANARIE7Q4XZ9LZARCHIV",
    "unused_image": "PIIKANARIE7Q4XZ9LBUNGENUTZT",
    "inline_image": "PIIKANARIE7Q4XZ9LBDAZWISCHEN",
    "split_font": "PIIKANARIE7Q4XZ9LSWAHL",
    "split_operand": "PIIKANARIE7Q4XZ9LSGETRENNT",
    "attachment_glyphs": "PIIKANARIE7Q4XZ9LZGLYPHE",
    "orphan_page": "PIIKANARIE7Q4XZ9LWVERWAIST",
    "font_maps_bfchar": "PIIKANARIE7Q4XZ9LMZEICHEN",
    "font_maps_bfrange": "PIIKANARIE7Q4XZ9LMSPANNE",
    "font_maps_array": "PIIKANARIE7Q4XZ9LMFELDER",
    "font_maps_no_codespace": "PIIKANARIE7Q4XZ9LMKNAPP",
    "font_maps_adobe": "PIIKANARIE7Q4XZ9LMADEL",
    "font_maps_uni": "PIIKANARIE7Q4XZ9LMVIERER",
    "font_maps_u": "PIIKANARIE7Q4XZ9LMKURZUM",
    "font_maps_winansi": "PIIKANARIE7Q4XZ9LMANSAGE",
    "font_maps_utf16": "PIIKANARIE7Q4XZ9LMPEKING",
    "font_gap_names": "PIIKANARIE7Q4XZ9LGERFUNDEN",
    "font_gap_two": "PIIKANARIE7Q4XZ9LGPAARWERK",
    "font_gap_three": "PIIKANARIE7Q4XZ9LGDREIERLEI",
    "font_gap_nul": "PIIKANARIE7Q4XZ9LGNULLEN",
    "font_gap_replacement": "PIIKANARIE7Q4XZ9LGERSATZ",
    "font_gap_private": "PIIKANARIE7Q4XZ9LGPRIVATHEIT",
    "font_gap_control": "PIIKANARIE7Q4XZ9LGSTEUERN",
    "font_gap_zero": "PIIKANARIE7Q4XZ9LGTRENNUNG",
    "only_pypdf": "PIIKANARIE7Q4XZ9LNVORSATZ",
    "only_pdfminer": "PIIKANARIE7Q4XZ9LNSCHMAL",
    "only_pdfium": "PIIKANARIE7Q4XZ9LNANDERS",
    "only_pixel": "PIIKANARIE7Q4XZ9LNKACHELN",
    "orphan_paths": "PIIKANARIE7Q4XZ9LWUMRISSE",
    "orphan_wrong_map": "PIIKANARIE7Q4XZ9LWFALSCHES",
    "orphan_symbolic": "PIIKANARIE7Q4XZ9LWSTUMM",
    "undrawn_form": "PIIKANARIE7Q4XZ9LWFORMULAR",
    "undrawn_form_pattern": "PIIKANARIE7Q4XZ9LWMUSTER",
    "hidden_layer_text": "PIIKANARIE7Q4XZ9LWEBENE",
    "hidden_layer_path": "PIIKANARIE7Q4XZ9LWSCHICHT",
}

# Case -> why the zoo (ci/zoo/classes.json) does not have it. 27 keys were read for this.
REASONS: Final[dict[str, str]] = {
    "visible": "The zoo has no small PDF whose every layer has a value of its own to find, page by page: "
    "its neutral files carry one control word, and none in a picture.",
    "encodings": "Every zoo writer spells its strings in one way. Hex, octal, UTF-16, the pieces of a TJ array "
    "and a hyphen at a line break never stand side by side there, each with a marker of its own.",
    "filters": "Every packed stream of the eight frozen files is behind Flate (counted 2026-12-30: 182 of 182). "
    "ASCII85, ASCIIHex, RunLength and LZW do not occur, and no class of the zoo asks for them.",
    "unknown_filter": "No zoo file names a filter nobody knows, so nothing there shows that a layer says so.",
    "annotation_fields": "The Acrobat files of the zoo carry their marker in one field of an annotation. "
    "AR-04-02 (1) names /T, /Contents, /RC, /Subj and the popup one by one.",
    "small_old_revision": "The real old revisions of the zoo (P2, Z20) carry their marker in the page of today "
    "as well, and pdf_acrobat_sanitize.pdf has none. AR-04-02 (2) asks for the channel alone, below 9 KiB.",
    "attachment_nested": "No zoo PDF carries an attachment, let alone an archive inside of one (D-05-14).",
    "attachment_plain": "D-05-14 stops an output for the attachment itself. That needs one without any value.",
    "unused_image": "Every picture of a zoo PDF is drawn by a page. A picture no page draws is the only one "
    "that embedded_images alone can find.",
    "inline_image": "No zoo writer puts a picture between BI and EI; there it is no object with a number.",
    "split_contents": "In 5 of 23 public authority PDFs the font is chosen in another part of /Contents than the "
    "one that draws, in none of the eight frozen files (measured 2026-12-30).",
    "attachment_glyphs": "attachment_nested has a marker that unpacking makes readable. An attached PDF whose name "
    "stands there as glyph numbers only is found by no search over bytes; only the attachment itself is.",
    "attachment_kinds": "No zoo PDF carries an attachment. A file can hang on a PDF in five ways, and a rule that "
    "knows one of them is not shown to know the others.",
    "orphan_page": "A deleted page that the structure tree still holds exists in no zoo class. No text engine and no "
    "rendered page sees it (measured 2026-12-30 on a Word PDF).",
    "font_maps": "The frozen files have bfchar, bfrange with an array, WinAnsi and Adobe names, never with a "
    "marker for each. uniXXXX, uXXXX, a map without a code space and a UTF-16 CMap do not occur (2026-12-30).",
    "font_gap": "No class of the zoo asks for a code that nobody can translate, for one that stands for two or three "
    "letters, or for a /ToUnicode that names no character. A gap that swallows a name has to stop the output.",
    "only_pypdf": "In the zoo a value in a page label is readable in the raw bytes too, so it proves no layer alone.",
    "only_pdfminer": "No zoo class is found by pdfminer alone; without such a file the layer could be blind unnoticed.",
    "only_pdfium": "The mutation of Z02 is found by raw too. Encrypted, the value in /ActualText is left to PDFium.",
    "only_pixel": "No zoo class draws a name as areas. For the layer pixel there was not one file (blocker 5).",
    "orphan_paths": "A deleted page with a name as outlines has no letter any reader could give back. In the frozen "
    "files only the rest of annotations and old revisions is painted by no page, never a page of its own.",
    "orphan_wrong_map": "A map that names other valid letters leaves no gap, so a reader is sure and wrong. No class "
    "of the zoo asks for such a font.",
    "orphan_symbolic": "A symbolic subset without a map and without an encoding says nothing about its codes, only its "
    "outlines do. None of the eight frozen files embeds a font like that (measured 2026-12-30).",
    "undrawn_form": "None of the eight frozen files names a form or a pattern that no operator draws (05-28). A rule "
    "that takes resources for page content would call it visible.",
    "hidden_layer": "None of the eight frozen files has a layer at all (measured 2026-12-30). Text engines read "
    "what is switched off, the picture of the page does not show it, and a path in it is seen by nobody.",
}

# The word every page with a letter head shows; it is no marker and stands in clean files too.
HEAD_WORD: Final = "Musterhausen"

type Pages = dict[int | None, tuple[str, ...]]


def _text(pages: Pages, **other: Pages) -> dict[str, Pages]:
    """The same pages for the three text engines, and what the other layers find."""
    return {**dict.fromkeys(TEXT_LAYERS, pages), **other}


def _slots(*names: str) -> tuple[str, ...]:
    return tuple(MARKERS[name] for name in names)


_HEAD: Final[Pages] = {1: (HEAD_WORD,)}
#: One page with its letter head and nothing else a layer has to find.
_PLAIN: Final = _text(_HEAD, pixel=_HEAD)
_FIVE_HEADS: Final[Pages] = dict.fromkeys(range(1, 6), (HEAD_WORD,))
_ENCODED_ON_PAGE: Final = _slots("encodings_hex", "encodings_octal", "encodings_pieces", "encodings_break")
_FILTERED: Final = ("filters_flate", "filters_ascii85", "filters_asciihex", "filters_runlength", "filters_lzw")
_ANNOTATED: Final = _slots(
    "annotation_title", "annotation_contents", "annotation_rich", "annotation_subject", "annotation_popup"
)
_MAPPED: Final = tuple(slot for slot in MARKERS if slot.startswith("font_maps_"))

EXPECTED: Final[dict[str, dict[str, Pages]]] = {
    "visible": _text(
        {1: (HEAD_WORD, *_slots("visible_first")), 2: (HEAD_WORD, *_slots("visible_second"))},
        raw={1: _slots("visible_first"), 2: _slots("visible_second")},
        pixel={1: (HEAD_WORD, *_slots("visible_first")), 2: (HEAD_WORD, *_slots("visible_second", "visible_image"))},
        embedded_images={2: _slots("visible_image")},
    ),
    "visible_plain": _text({1: (HEAD_WORD,), 2: (HEAD_WORD,)}, pixel={1: (HEAD_WORD,), 2: (HEAD_WORD,)}),
    "encodings": {
        "text_pypdf": {1: (HEAD_WORD, *_ENCODED_ON_PAGE), None: _slots("encodings_utf16")},
        "text_pdfminer": {1: (HEAD_WORD, *_ENCODED_ON_PAGE)},
        "text_pdfium": {1: (HEAD_WORD, *_ENCODED_ON_PAGE), None: _slots("encodings_utf16")},
        "raw": {1: _ENCODED_ON_PAGE, None: _slots("encodings_utf16")},
        "pixel": {1: (HEAD_WORD, *_ENCODED_ON_PAGE)},
    },
    "encodings_plain": _PLAIN,
    "filters": _text(
        {page: (HEAD_WORD, *_slots(slot)) for page, slot in enumerate(_FILTERED, start=1)},
        raw={page: _slots(slot) for page, slot in enumerate(_FILTERED, start=1)},
        pixel={page: (HEAD_WORD, *_slots(slot)) for page, slot in enumerate(_FILTERED, start=1)},
    ),
    "filters_plain": _text(_FIVE_HEADS, pixel=_FIVE_HEADS),
    "unknown_filter": _PLAIN,
    "unknown_filter_image": _PLAIN,
    "annotation_fields": {**_PLAIN, "text_pypdf": {**_HEAD, None: _ANNOTATED}, "raw": {None: _ANNOTATED}},
    "annotation_plain": _PLAIN,
    "annotation_removed": _PLAIN,
    "small_old_revision": {**_PLAIN, "raw": {None: _slots("small_old_revision")}},
    "small_old_revision_plain": _PLAIN,
    "small_old_revision_removed": _PLAIN,
    "attachment_nested": {**_PLAIN, "raw": {None: _slots("attachment_nested")}},
    "attachment_plain": _PLAIN,
    "attachment_removed": _PLAIN,
    "unused_image": {**_PLAIN, "embedded_images": {None: _slots("unused_image")}},
    "unused_image_removed": _PLAIN,
    "inline_image": {
        **_PLAIN,
        "pixel": {1: (HEAD_WORD, *_slots("inline_image"))},
        "embedded_images": {1: _slots("inline_image")},
    },
    "inline_image_plain": _PLAIN,
    "split_contents": _text(
        {1: (HEAD_WORD, *_slots("split_font", "split_operand"))},
        raw={1: _slots("split_font", "split_operand")},
        pixel={1: (HEAD_WORD, *_slots("split_font", "split_operand"))},
    ),
    "split_contents_plain": _PLAIN,
    # No layer promises the marker inside of the attached PDF: the finding is the attachment.
    "attachment_glyphs": _PLAIN,
    **{f"attachment_kinds_{way}": _PLAIN for way in ("names", "af", "annotation", "filespec", "portfolio")},
    "orphan_page": {**_PLAIN, "raw": {None: _slots("orphan_page")}},
    "orphan_page_plain": _PLAIN,
    "orphan_page_removed": _PLAIN,
    "font_maps": _text(
        {1: (HEAD_WORD, *_slots(*_MAPPED))},
        raw={1: _slots(*_MAPPED)},
        pixel={1: (HEAD_WORD, *_slots(*_MAPPED))},
    ),
    "font_maps_plain": _PLAIN,
    # Nobody reads these out of the text: that is the case. The page shows all of them.
    "font_gap": _text(
        _FIVE_HEADS,
        pixel={
            1: (HEAD_WORD, *_slots("font_gap_names")),
            2: (HEAD_WORD, *_slots("font_gap_two")),
            3: (HEAD_WORD, *_slots("font_gap_three")),
            4: (HEAD_WORD, *_slots(*(f"font_gap_{what}" for what in ("nul", "replacement", "private", "control")))),
            5: (HEAD_WORD, *_slots("font_gap_zero")),
        },
    ),
    "font_gap_plain": _text(_FIVE_HEADS, pixel=_FIVE_HEADS),
    "only_pypdf": {**_PLAIN, "text_pypdf": {**_HEAD, None: _slots("only_pypdf")}},
    "only_pypdf_plain": _PLAIN,
    "only_pdfminer": {**_PLAIN, "text_pdfminer": {1: (HEAD_WORD, *_slots("only_pdfminer"))}},
    "only_pdfminer_plain": _PLAIN,
    "only_pdfium": {**_PLAIN, "text_pdfium": {1: (HEAD_WORD, *_slots("only_pdfium"))}},
    "only_pdfium_plain": _PLAIN,
    # Not even a letter head: the file has no text at all.
    "only_pixel": {"pixel": {1: _slots("only_pixel")}},
    "only_pixel_plain": {"pixel": {1: ()}},
    # Nobody finds a value in these three: the stream that no page draws is the finding.
    "orphan_paths": _PLAIN,
    "orphan_wrong_map": _PLAIN,
    "orphan_symbolic": _PLAIN,
    "undrawn_form": {**_PLAIN, "raw": {None: _slots("undrawn_form")}},
    "undrawn_form_pattern": {**_PLAIN, "raw": {None: _slots("undrawn_form_pattern")}},
    "undrawn_form_removed": _PLAIN,
    # The text engines ask no layer whether it is on; the path is read by none of them.
    "hidden_layer": _text(
        {1: (HEAD_WORD, *_slots("hidden_layer_text"))}, raw={1: _slots("hidden_layer_text")}, pixel=_HEAD
    ),
    "hidden_layer_removed": _PLAIN,
}

# File -> structure words of 05-05 (StructureWord). A gap of a font is no part of this table: it
# stops an output only for a value that fits into it (05-33).
STRUCTURE: Final[dict[str, tuple[str, ...]]] = {
    "unknown_filter": ("unverifiable",),
    "annotation_fields": ("annotation_present",),
    "annotation_plain": ("annotation_present",),
    "small_old_revision": ("old_revision",),
    "small_old_revision_plain": ("old_revision",),
    "attachment_nested": ("attachment_present",),
    "attachment_plain": ("attachment_present",),
    "unused_image": ("orphan_content",),
    "attachment_glyphs": ("attachment_present",),
    "attachment_kinds_names": ("attachment_present",),
    "attachment_kinds_af": ("attachment_present",),
    "attachment_kinds_annotation": ("attachment_present", "annotation_present"),
    "attachment_kinds_filespec": ("attachment_present",),
    "attachment_kinds_portfolio": ("attachment_present",),
    "orphan_page": ("orphan_content",),
    "orphan_page_plain": ("orphan_content",),
    "orphan_paths": ("orphan_content",),
    "orphan_wrong_map": ("orphan_content",),
    "orphan_symbolic": ("orphan_content",),
    "undrawn_form": ("orphan_content",),
    "undrawn_form_pattern": ("orphan_content",),
    "hidden_layer": ("orphan_content",),
    "only_pypdf": ("encrypted",),
    "only_pypdf_plain": ("encrypted",),
    "only_pdfminer": ("encrypted",),
    "only_pdfminer_plain": ("encrypted",),
    "only_pdfium": ("encrypted",),
    "only_pdfium_plain": ("encrypted",),
}

# Leak -> the file that lacks exactly this leak. A file that still raises a structure word is
# itself a leak and has a counterpart in turn; a file without an entry is clean. The one word
# that ends no chain is encrypted: the three counterparts of the encrypted files keep it, because
# it is what makes one layer the only one that reads, and it is no part of the leak.
COUNTERPARTS: Final[dict[str, str]] = {
    "visible": "visible_plain",
    "encodings": "encodings_plain",
    "filters": "filters_plain",
    "unknown_filter": "unknown_filter_image",
    "annotation_fields": "annotation_plain",
    "annotation_plain": "annotation_removed",
    "small_old_revision": "small_old_revision_plain",
    "small_old_revision_plain": "small_old_revision_removed",
    "attachment_nested": "attachment_plain",
    "attachment_plain": "attachment_removed",
    "unused_image": "unused_image_removed",
    "inline_image": "inline_image_plain",
    "split_contents": "split_contents_plain",
    "attachment_glyphs": "attachment_plain",
    "attachment_kinds_names": "attachment_removed",
    "attachment_kinds_af": "attachment_removed",
    "attachment_kinds_annotation": "attachment_removed",
    "attachment_kinds_filespec": "attachment_removed",
    "attachment_kinds_portfolio": "attachment_removed",
    "orphan_page": "orphan_page_removed",
    "orphan_page_plain": "orphan_page_removed",
    "orphan_paths": "orphan_page_removed",
    "orphan_wrong_map": "orphan_page_removed",
    "orphan_symbolic": "orphan_page_removed",
    "undrawn_form": "undrawn_form_removed",
    "undrawn_form_pattern": "undrawn_form_removed",
    "hidden_layer": "hidden_layer_removed",
    "font_maps": "font_maps_plain",
    "font_gap": "font_gap_plain",
    "only_pypdf": "only_pypdf_plain",
    "only_pdfminer": "only_pdfminer_plain",
    "only_pdfium": "only_pdfium_plain",
    "only_pixel": "only_pixel_plain",
}


class OnlyLayer(NamedTuple):
    """A file whose value one layer finds and no other one, the file without it, and how that is known.

    state is "measured" or "unmeasured"; an unmeasured row names the plan that measures it.
    """

    file: str
    slot: str
    counterpart: str
    state: str
    plan: str | None = None


# Layer -> the file at which this layer alone has to prove that it sees. The rows for office_text
# come with 05-29 (ONLY_LAYER_OFFICE); 05-20 joins both and 05-18 makes a gate of them. orphan_page
# and unused_image raise orphan_content as well: the proof of the layer is the value it finds, never
# the structure word. "measured" speaks of the engines of 2026-12-30, not of the layers of the
# product, which come later.
ONLY_LAYER: Final[dict[str, OnlyLayer]] = {
    "raw": OnlyLayer("orphan_page", "orphan_page", "orphan_page_removed", "measured"),
    "text_pypdf": OnlyLayer("only_pypdf", "only_pypdf", "only_pypdf_plain", "measured"),
    "text_pdfminer": OnlyLayer("only_pdfminer", "only_pdfminer", "only_pdfminer_plain", "measured"),
    "text_pdfium": OnlyLayer("only_pdfium", "only_pdfium", "only_pdfium_plain", "measured"),
    "pixel": OnlyLayer("only_pixel", "only_pixel", "only_pixel_plain", "measured"),
    "embedded_images": OnlyLayer("unused_image", "unused_image", "unused_image_removed", "unmeasured", "05-23"),
}


def fingerprint(text: str) -> str:
    """The name of a marker in a test output: sha256, its first FINGERPRINT_CHARS hex characters."""
    return hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_CHARS]


def cases_without_reason(cases: set[str], reasons: Mapping[str, str]) -> list[str]:
    """The cases nobody says a reason for, and the reasons that belong to no case."""
    spoken = {case for case, reason in reasons.items() if len(reason.split()) >= 8}
    return sorted(cases ^ spoken)


def layers_without_row(table: Mapping[str, OnlyLayer]) -> list[str]:
    """The PDF layers that have no file of their own to prove themselves at."""
    return sorted(set(PDF_LAYERS) - set(table))
