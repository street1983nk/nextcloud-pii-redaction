"""The markers of the Office fixtures of the leak checker, and what every layer owes at each file.

ci/make_leak_office_fixtures.py writes the DOCX and ODT files the leak zoo does not have (plan
05-29). Every place in them carries its own marker, the canary PIIKANARIE7Q4XZ9 plus a suffix of
capitals that starts with B, so ci/canary.sh finds any marker that leaks anywhere. The files with
the PDF cases and their table stand in leak_markers.py; the shapes are the same.

    MARKERS       slot -> marker, the same literal as in the builder; the test reads both
                  with ast and holds them equal
    REASONS       case -> why the zoo does not have it; a case without a reason is red
    EXPECTED      file -> layer -> page -> the values this layer has to find there. An Office
                  file has no pages, so the page is None in every row
    STRUCTURE     file -> the structure words of 05-05 the file has to raise, whatever value
                  is searched. A file that is missing in it raises none
    UNREADABLE    file -> the reasons that belong to its word unverifiable
    COUNTERPARTS  leak -> the file that lacks exactly this leak
    TINY_HEIGHTS  slot -> how high the small picture is that shows it
    ONLY_LAYER_OFFICE  the candidates for a value that office_text finds and no other layer

What of EXPECTED is held by tests/test_ci_leak_office_fixtures.py: raw, in both directions, with a
reader of its own on the XML of the standard library, and embedded_images on the pixels of every
view of every picture; that Tesseract reads them there is measured in 05-23. The lines for
office_text were measured once by hand on 2026-12-30 with LibreOffice 26.2.4.2 (txt:Text
(encoded):UTF8); the suite repeats them from plan 05-10 on. No layer of the product has read these
files yet.

A marker never stands in the clear in an assert line or message (T-05-129): tests name it through
fingerprint() only.
"""

from typing import Final

from tests.leak_markers import CANARY, HEAD_WORD, LAYERS, OnlyLayer, Pages, cases_without_reason, fingerprint

__all__ = [
    "CANARY",
    "COUNTERPARTS",
    "EXPECTED",
    "HEAD_WORD",
    "LAYERS",
    "LOWEST_READABLE",
    "MARKERS",
    "ONLY_LAYER_OFFICE",
    "REASONS",
    "STRUCTURE",
    "TINY_HEIGHTS",
    "UNREADABLE",
    "cases_without_reason",
    "fingerprint",
]

# Slot -> marker. Same literal as in ci/make_leak_office_fixtures.py, value for value.
MARKERS: Final[dict[str, str]] = {
    "docx_xmlentity_hex": "PIIKANARIE7Q4XZ9BSECHZEHN",
    "docx_xmlentity_decimal": "PIIKANARIE7Q4XZ9BDEZIMAL",
    "docx_orphan_part": "PIIKANARIE7Q4XZ9BVERWAIST",
    "docx_unknown_part": "PIIKANARIE7Q4XZ9BUNBEKANNT",
    "docx_nested_deep": "PIIKANARIE7Q4XZ9BSCHACHTEL",
    "docx_hidden_run": "PIIKANARIE7Q4XZ9BVERDECKT",
    "docx_hidden_character": "PIIKANARIE7Q4XZ9BZEICHENART",
    "docx_hidden_paragraph": "PIIKANARIE7Q4XZ9BABSATZART",
    "odt_hidden_span": "PIIKANARIE7Q4XZ9BSPANNE",
    "odt_hidden_field": "PIIKANARIE7Q4XZ9BFELDTEXT",
    "odt_hidden_section": "PIIKANARIE7Q4XZ9BBEREICH",
    "docx_exif_ascii": "PIIKANARIE7Q4XZ9BURHEBER",
    "docx_exif_utf16": "PIIKANARIE7Q4XZ9BBREITSCHRIFT",
    "docx_tiny_14": "PIIKANARIE7Q4XZ9BKVIERZEHN",
    "docx_tiny_18": "PIIKANARIE7Q4XZ9BKACHTZEHN",
    "docx_tiny_20": "PIIKANARIE7Q4XZ9BKZWANZIG",
    "docx_tiny_22": "PIIKANARIE7Q4XZ9BKZWEIZWO",
    "docx_tiny_23": "PIIKANARIE7Q4XZ9BKDREIZWO",
    "docx_svg_raster": "PIIKANARIE7Q4XZ9BVRASTER",
    "docx_svg_path": "PIIKANARIE7Q4XZ9BVUMRISS",
    "docx_alpha_colour": "PIIKANARIE7Q4XZ9BDFARBEN",
    "docx_alpha_mask": "PIIKANARIE7Q4XZ9BDMASKE",
    "docx_preview_exif": "PIIKANARIE7Q4XZ9BWVORSCHAU",
    "docx_preview_appended": "PIIKANARIE7Q4XZ9BWDAHINTER",
    "docx_frame_gif": "PIIKANARIE7Q4XZ9BWZWEITES",
    "docx_frame_tiff": "PIIKANARIE7Q4XZ9BWFOLGEBLATT",
    "docx_inline_image": "PIIKANARIE7Q4XZ9BWDATENFELD",
    "docx_list_label": "PIIKANARIE7Q4XZ9BRNUMMER",
    "odt_list_label": "PIIKANARIE7Q4XZ9BRLISTE",
    "odt_date_field": "PIIKANARIE7Q4XZ9BRDATUM",
}

# Case -> why the zoo (ci/zoo/classes.json) does not have it. Its 27 entries were read for this:
# eleven classes and two neutral files are DOCX or ODT. Counted on 2026-12-30 in the nine frozen DOCX
# of ci/zoo/files: no part without a relation, none of an unknown kind, no w:vanish, no OLE object, no
# altChunk, no numbering, no base64 picture, one archive in an archive, and one picture (one frame, no
# metadata, its alpha channel opaque). The ODT files are built in CI and were not counted.
REASONS: Final[dict[str, str]] = {
    "docx_clean": "The neutral DOCX of the zoo carries a marker as its control word, so no zoo DOCX is free of "
    "every marker. A structure rule needs one at which it has to stay silent.",
    "odt_clean": "The neutral ODT of the zoo carries a marker as its control word, and LibreOffice puts a preview "
    "picture into every ODT it writes. This one has neither.",
    "docx_xmlentity": "The only character references in the frozen DOCX are 30 line ends of a text box, none is a "
    "letter. Nothing there shows that a search over bytes alone misses a marker spelled that way.",
    "docx_orphan_part": "No class of the zoo asks for a part that no relation names. No program shows it, and it "
    "still lies in the archive.",
    "docx_unknown_part": "Every member a class of the zoo names is XML, a picture or a workbook. A part of another "
    "kind can carry a name in a form that no search knows.",
    "docx_nested_deep": "The deepest class of the zoo is docx_chart_cache, one workbook in a DOCX. A chain beyond "
    "the allowed depth has to stop the output instead of being left out.",
    "docx_hidden_text": "No class of the zoo hides text with w:vanish. Nobody sees it on the page, and a search "
    "finds it in the main part, where a hit would count as visible.",
    "odt_hidden_text": "Z16 has the branches of a condition and a hidden paragraph. Text hidden by a text style, by "
    "the field text:hidden-text or by a section is no part of it.",
    "docx_embedded_object": "The workbook of docx_chart_cache carries a marker, so it proves the value and not the "
    "object. D-05-14 stops an output for an object without any value; no class has an OLE object.",
    "docx_altchunk": "No class of the zoo takes in a foreign document with w:altChunk. It is a file inside of the "
    "file and an attachment by D-05-14.",
    "odt_embedded_object": "No class of the zoo has an object in an ODT. There it is a folder and no single file, so "
    "a rule for word/embeddings does not see it.",
    "docx_image_exif": "No class of the zoo has a marker in the metadata of a picture. It is no pixel and no text of "
    "the document, and Windows writes the author there in UTF-16.",
    "docx_tiny_images": "No class of the zoo asks for a small picture. A word can be read from about 17 pixels on "
    "and by luck below, so a rule that leaves small pictures out would hide a name (blocker 3).",
    "docx_svg": "No class of the zoo asks for a vector picture. An SVG can carry a word as a picture inside of it "
    "and as an outline, and no reader of pixels opens either.",
    "docx_image_alpha": "No class of the zoo hides a word with an alpha channel. Under full transparency Tesseract "
    "reads nothing while the colours still show the word (measured 2026-12-30).",
    "docx_image_preview": "No class of the zoo asks for a picture that carries a second one, in its metadata or "
    "behind its end. A program that crops a photo may keep the old preview.",
    "docx_image_frames": "No class of the zoo asks for a picture with several frames. GIF and TIFF hold them, and a "
    "reader that takes the first one never sees the second.",
    "docx_inline_image": "Z13 binds a text to customXml. A bound picture stands there as base64 inside of the XML: it "
    "is no file of the archive, and no picture layer meets it.",
    "docx_photo": "Every class of the zoo with a picture asks for a word in it. The note image_without_words needs a "
    "healthy picture in which nobody can read one.",
    "docx_list_label": "Every slot of the zoo stands somewhere in its file. The label of a list is put together only "
    "when the document is shown; for the layer office_text there was not one file (blocker 5).",
    "odt_list_label": "The same in the other format: an ODT keeps what stands before and after the number in two "
    "attributes, and no class of the zoo has a computed label.",
    "odt_date_field": "Z16 has fields whose text stands in the file. A date field shows what its value and its "
    "format give together, and no part has the result.",
}


def _slots(*names: str) -> tuple[str, ...]:
    return tuple(MARKERS[name] for name in names)


def _exported(*names: str) -> Pages:
    """What the text export of LibreOffice holds: the letter head and these markers."""
    return {None: (HEAD_WORD, *_slots(*names))}


#: A file whose letter head is all that a layer has to find.
_PLAIN: Final[dict[str, Pages]] = {"office_text": _exported()}
_DOCX_HIDDEN: Final = ("docx_hidden_run", "docx_hidden_character", "docx_hidden_paragraph")
_ODT_HIDDEN: Final = ("odt_hidden_span", "odt_hidden_field", "odt_hidden_section")
_EXIF: Final = ("docx_exif_ascii", "docx_exif_utf16")
_ALPHA: Final = ("docx_alpha_colour", "docx_alpha_mask")
_PREVIEWS: Final = ("docx_preview_exif", "docx_preview_appended")
_FRAMES: Final = ("docx_frame_gif", "docx_frame_tiff")
_ENTITIES: Final = ("docx_xmlentity_hex", "docx_xmlentity_decimal")

#: Slot -> height in pixels of the small picture that shows it. From about 17 on a word is readable,
#: below it is luck (05-23, measured 2026-12-30). The word at 14 is not promised, though Tesseract
#: 5.4.0 read this one: there the picture itself has to be reported.
TINY_HEIGHTS: Final[dict[str, int]] = {
    "docx_tiny_14": 14,
    "docx_tiny_18": 18,
    "docx_tiny_20": 20,
    "docx_tiny_22": 22,
    "docx_tiny_23": 23,
}
LOWEST_READABLE: Final = 17
_TINY_READ: Final = tuple(slot for slot, height in TINY_HEIGHTS.items() if height >= LOWEST_READABLE)

EXPECTED: Final[dict[str, dict[str, Pages]]] = {
    "docx_clean": _PLAIN,
    "odt_clean": _PLAIN,
    "docx_xmlentity": {"office_text": _exported(*_ENTITIES), "raw": {None: _slots(*_ENTITIES)}},
    "docx_xmlentity_plain": _PLAIN,
    "docx_orphan_part": {**_PLAIN, "raw": {None: _slots("docx_orphan_part")}},
    "docx_orphan_part_linked": _PLAIN,
    # Nobody finds a value in these two: the part itself and the depth are the finding.
    "docx_unknown_part": _PLAIN,
    "docx_unknown_part_known": _PLAIN,
    "docx_nested_deep": _PLAIN,
    "docx_nested_shallow": _PLAIN,
    # The raw search finds the text in the leak and in its counterpart, and so does the export: it
    # writes hidden text out like any other, in both formats (measured 2026-12-30). Only the PDF
    # leaves it out. What tells the two files apart is the place of the hit in raw (05-07).
    "docx_hidden_text": {"office_text": _exported(*_DOCX_HIDDEN), "raw": {None: _slots(*_DOCX_HIDDEN)}},
    "docx_hidden_text_shown": {"office_text": _exported(*_DOCX_HIDDEN), "raw": {None: _slots(*_DOCX_HIDDEN)}},
    "odt_hidden_text": {"office_text": _exported(*_ODT_HIDDEN), "raw": {None: _slots(*_ODT_HIDDEN)}},
    "odt_hidden_text_shown": {"office_text": _exported(*_ODT_HIDDEN), "raw": {None: _slots(*_ODT_HIDDEN)}},
    "docx_embedded_object": _PLAIN,
    "docx_altchunk": _PLAIN,
    "odt_embedded_object": _PLAIN,
    # The metadata of a picture are bytes, no pixels.
    "docx_image_exif": {**_PLAIN, "raw": {None: _slots(*_EXIF)}},
    "docx_image_exif_plain": _PLAIN,
    "docx_tiny_images": {**_PLAIN, "embedded_images": {None: _slots(*_TINY_READ)}},
    "docx_tiny_images_plain": _PLAIN,
    # Nobody reads a vector picture, nor one that stands as text in a part: the picture is the finding.
    "docx_svg": _PLAIN,
    "docx_svg_png": _PLAIN,
    "docx_image_alpha": {**_PLAIN, "embedded_images": {None: _slots(*_ALPHA)}},
    "docx_image_alpha_plain": _PLAIN,
    "docx_image_preview": {**_PLAIN, "embedded_images": {None: _slots(*_PREVIEWS)}},
    "docx_image_preview_plain": _PLAIN,
    # 05-23 may report a format it cannot take apart as unverifiable instead (image_format).
    "docx_image_frames": {**_PLAIN, "embedded_images": {None: _slots(*_FRAMES)}},
    "docx_image_frames_plain": _PLAIN,
    "docx_inline_image": _PLAIN,
    "docx_inline_image_plain": _PLAIN,
    "docx_photo": _PLAIN,
    "docx_list_label": {"office_text": _exported("docx_list_label")},
    "docx_list_label_plain": _PLAIN,
    "odt_list_label": {"office_text": _exported("odt_list_label")},
    "odt_list_label_plain": _PLAIN,
    "odt_date_field": {"office_text": _exported("odt_date_field")},
    "odt_date_field_plain": _PLAIN,
}

# File -> structure words of 05-05 (StructureWord). Which word a part without a relation gets is
# decided in 05-10; unexpected_part is the one of the closed list that says it.
STRUCTURE: Final[dict[str, tuple[str, ...]]] = {
    "docx_orphan_part": ("unexpected_part",),
    "docx_unknown_part": ("unverifiable",),
    "docx_nested_deep": ("attachment_present", "unverifiable"),
    "docx_nested_shallow": ("attachment_present",),
    "docx_embedded_object": ("attachment_present",),
    "docx_altchunk": ("attachment_present",),
    "odt_embedded_object": ("attachment_present",),
    "docx_tiny_images": ("unverifiable",),
    "docx_svg": ("unverifiable",),
    # Colours under full transparency that are not of one value: shown by nobody, whatever they say.
    "docx_image_alpha": ("orphan_content",),
    "docx_inline_image": ("unverifiable",),
}

# File -> why it cannot be verified (UnreadableReason of 05-05).
UNREADABLE: Final[dict[str, tuple[str, ...]]] = {
    "docx_unknown_part": ("part_unknown",),
    "docx_nested_deep": ("depth_reached",),
    "docx_tiny_images": ("image_small",),
    # The picture inside of the first SVG is base64 in XML as well; image_inline beside it is no error.
    "docx_svg": ("image_vector",),
    "docx_inline_image": ("image_inline",),
}

# Leak -> the file that lacks exactly this leak. A file that still raises a structure word or shows
# a marker is a leak in turn and has its own counterpart; a file without an entry is clean. The two
# files with visible text carry the markers of their leak on purpose: there the leak is the hiding.
COUNTERPARTS: Final[dict[str, str]] = {
    "docx_xmlentity": "docx_xmlentity_plain",
    "docx_orphan_part": "docx_orphan_part_linked",
    "docx_unknown_part": "docx_unknown_part_known",
    "docx_nested_deep": "docx_nested_shallow",
    "docx_nested_shallow": "docx_clean",
    "docx_hidden_text": "docx_hidden_text_shown",
    "docx_hidden_text_shown": "docx_clean",
    "odt_hidden_text": "odt_hidden_text_shown",
    "odt_hidden_text_shown": "odt_clean",
    "docx_embedded_object": "docx_clean",
    "docx_altchunk": "docx_clean",
    "odt_embedded_object": "odt_clean",
    "docx_image_exif": "docx_image_exif_plain",
    "docx_tiny_images": "docx_tiny_images_plain",
    "docx_svg": "docx_svg_png",
    "docx_image_alpha": "docx_image_alpha_plain",
    "docx_image_preview": "docx_image_preview_plain",
    "docx_image_frames": "docx_image_frames_plain",
    "docx_inline_image": "docx_inline_image_plain",
    "docx_list_label": "docx_list_label_plain",
    "odt_list_label": "odt_list_label_plain",
    "odt_date_field": "odt_date_field_plain",
}

# The files at which office_text alone has to prove that it sees: the value is put together when the
# document is shown and stands whole in no part. These are candidates. 05-10 measures them with the
# LibreOffice of the image, sets the state of each to "measured" and drops those that show nothing.
ONLY_LAYER_OFFICE: Final[tuple[OnlyLayer, ...]] = (
    OnlyLayer("docx_list_label", "docx_list_label", "docx_list_label_plain", "unmeasured", "05-10"),
    OnlyLayer("odt_list_label", "odt_list_label", "odt_list_label_plain", "unmeasured", "05-10"),
    OnlyLayer("odt_date_field", "odt_date_field", "odt_date_field_plain", "unmeasured", "05-10"),
)
