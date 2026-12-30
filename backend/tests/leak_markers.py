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
                  the leak may be found in it (forbidden)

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
from typing import Final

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
}

# Case -> why the zoo (ci/zoo/classes.json) does not have it. 27 keys were read for this.
REASONS: Final[dict[str, str]] = {
    "visible": "The zoo has no small PDF whose every layer has a value of its own to find, page by page: "
    "its neutral files carry one control word, and none in a picture.",
    "encodings": "Every zoo writer spells its strings in one way. Hex, octal, UTF-16, the pieces of a TJ array "
    "and a hyphen at a line break never stand side by side there, each with a marker of its own.",
    "filters": "Every stream of the zoo is packed with Flate. ASCII85, ASCIIHex, RunLength and LZW do not occur.",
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
}

# Leak -> the file that lacks exactly this leak. A file that still raises a structure word is
# itself a leak and has a counterpart in turn; a file without an entry is clean.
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
}


def fingerprint(text: str) -> str:
    """The name of a marker in a test output: sha256, its first FINGERPRINT_CHARS hex characters."""
    return hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_CHARS]


def cases_without_reason(cases: set[str], reasons: Mapping[str, str]) -> list[str]:
    """The cases nobody says a reason for, and the reasons that belong to no case."""
    spoken = {case for case, reason in reasons.items() if len(reason.split()) >= 8}
    return sorted(cases ^ spoken)
