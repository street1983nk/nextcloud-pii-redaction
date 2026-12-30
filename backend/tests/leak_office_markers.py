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

What of EXPECTED is held by tests/test_ci_leak_office_fixtures.py: raw, in both directions, with a
reader of its own on the XML of the standard library. The lines for office_text were measured once
by hand on 2026-12-30 with LibreOffice 26.2.4.2 (txt:Text (encoded):UTF8); the suite repeats them
from plan 05-10 on. No layer of the product has read these files yet.

A marker never stands in the clear in an assert line or message (T-05-129): tests name it through
fingerprint() only.
"""

from typing import Final

from tests.leak_markers import CANARY, HEAD_WORD, LAYERS, Pages, cases_without_reason, fingerprint

__all__ = [
    "CANARY",
    "COUNTERPARTS",
    "EXPECTED",
    "HEAD_WORD",
    "LAYERS",
    "MARKERS",
    "REASONS",
    "STRUCTURE",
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
}

# Case -> why the zoo (ci/zoo/classes.json) does not have it. Its 27 entries were read for this:
# eleven classes and two neutral files are DOCX or ODT.
REASONS: Final[dict[str, str]] = {
    "docx_clean": "The neutral DOCX of the zoo carries a marker as its control word, so no zoo DOCX is free of "
    "every marker. A structure rule needs one at which it has to stay silent.",
    "odt_clean": "The neutral ODT of the zoo carries a marker as its control word, and every ODT there is written by "
    "LibreOffice with a preview picture. This one has neither.",
    "docx_xmlentity": "Word and LibreOffice write a letter as a letter. No zoo part spells its marker with character "
    "references, so a search over bytes alone would never be shown to miss one.",
    "docx_orphan_part": "Every part of the zoo files is named by a relation. A part no relation names is shown by no "
    "program and still lies in the archive.",
    "docx_unknown_part": "Every zoo part is XML, a picture or a package. A part of another kind can carry a name in a "
    "form that no search knows, and nothing there shows that a layer says so.",
    "docx_nested_deep": "The deepest zoo file is docx_chart_cache with one workbook in a DOCX. A chain beyond the "
    "allowed depth has to stop the output instead of being left out.",
    "docx_hidden_text": "No zoo class hides text with w:vanish. Nobody sees it on the page, and the search finds it in "
    "the main part, where a hit would count as visible.",
    "odt_hidden_text": "Z16 has the branches of a condition and a hidden paragraph. Hidden by a text style, by the "
    "field text:hidden-text and by a section is not in it.",
    "docx_embedded_object": "The workbook of docx_chart_cache carries a marker, so it proves the value and not the "
    "object. D-05-14 stops an output for an object without any value; no zoo file has an OLE object.",
    "docx_altchunk": "No zoo file takes in a foreign document with w:altChunk. It is a file inside of the file and "
    "an attachment by D-05-14.",
    "odt_embedded_object": "No zoo ODT carries an object. In an ODT it is a folder of its own and no single file, so a "
    "rule for word/embeddings does not see it.",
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
_ENTITIES: Final = ("docx_xmlentity_hex", "docx_xmlentity_decimal")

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
}

# File -> why it cannot be verified (UnreadableReason of 05-05).
UNREADABLE: Final[dict[str, tuple[str, ...]]] = {
    "docx_unknown_part": ("part_unknown",),
    "docx_nested_deep": ("depth_reached",),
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
}
