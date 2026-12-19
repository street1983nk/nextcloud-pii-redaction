"""The PDF path of the position index (plan 03-09, DOC-01 to DOC-04).

The fixtures come from ci/make_index_fixtures.py (plan 03-01), built into a
temporary folder as raw PDF objects without PyMuPDF, so the engine that reads
the index never made the file it reads (Gegenprobe-Regel). A marker never
stands in the clear in an assert line: results go into variables first, the
message names the marker through fingerprint() only (T-03-02), and
test_this_file_names_markers_only_through_fingerprint holds that as an AST gate.
"""

import math
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pymupdf
import pytest
from pymupdf import mupdf

from pii_redaction_backend.index import pdf
from pii_redaction_backend.index.model import MAX_HINT_COUNT, Hint, HintType, Origin, Visibility
from pii_redaction_backend.index.normalize import search
from pii_redaction_backend.index.store import ORIGINS, Index, UnitKind, new_unit
from tests.conftest import ci_module
from tests.index_markers import CLASS_HINTS, COUNTERPARTS, NORMALIZED_NAME, PIXEL_ONLY, fingerprint, marker
from tests.test_ci_index_fixtures import leaky_asserts

THIS_FILE = Path(__file__)
BOX = (0.0, 0.0, 1.0, 1.0)
PDF_SOURCE = Path(pdf.__file__)

# Classes whose marker stands only outside the page content (metadata, attachment, old body).
META_ONLY = frozenset({"pdf_attachment", "pdf_info", "pdf_xmp", "pdf_outlines", "pdf_older_revision"})
# Classes whose case is the visibility of the marker characters, with the class they must carry.
VISIBILITY_CASES = {
    "pdf_offpage_negative": Visibility.OFFPAGE,
    "pdf_offpage_below": Visibility.OFFPAGE,
    "pdf_offpage_cropbox": Visibility.OFFPAGE,
    "pdf_invisible_tr3": Visibility.INVISIBLE,
    "pdf_invisible_tr7": Visibility.INVISIBLE,
    "pdf_transparent": Visibility.TRANSPARENT,
    "pdf_white": Visibility.WHITE,
    "pdf_covered": Visibility.COVERED,
    "pdf_tiny": Visibility.TINY,
    "pdf_hidden_layer": Visibility.HIDDEN_LAYER,
    "pdf_hidden_ocmd": Visibility.HIDDEN_LAYER,
}
# Counterpart -> the class it must NOT carry.
COUNTER_VISIBILITY = {
    "pdf_white_on_dark": Visibility.WHITE,
    "pdf_covered_before": Visibility.COVERED,
}
# Visible page text without any case: not one hint expected.
PLAIN = ("pdf_base", "pdf_rotate_90", "pdf_rotate_180", "pdf_rotate_270", "pdf_cropbox", "pdf_tounicode")


@pytest.fixture(scope="module")
def builder() -> ModuleType:
    return ci_module("make_index_fixtures")


@pytest.fixture(scope="module")
def made(builder: ModuleType, tmp_path_factory: pytest.TempPathFactory) -> Path:
    outdir = tmp_path_factory.mktemp("pdf")
    builder.write_pdf_cases(outdir)
    return outdir


@pytest.fixture(scope="module")
def results(made: Path) -> dict[str, pdf.PdfResult]:
    out: dict[str, pdf.PdfResult] = {}
    for path in sorted(made.glob("*.pdf")):
        with pymupdf.open(path) as document:
            out[path.stem] = pdf.pdf_units(document)
    return out


def index_of(result: pdf.PdfResult) -> Index:
    return Index(
        fmt="pdf",
        source="original",
        engine={},
        pages=tuple(result.pages),
        units=tuple(result.units),
        parts=(),
        elements=(),
        slots=(),
    )


def hits(result: pdf.PdfResult, text: str) -> list[range]:
    return search(index_of(result).stream(), text)


def chars_of(result: pdf.PdfResult, raw: range) -> Iterator[tuple[str, Any, int, int]]:
    """Character, box, origin index and visibility bits of raw indices."""
    index = index_of(result)
    for position in raw:
        unit, local = index.locate(position)
        box = tuple(unit.box[local * 4 : local * 4 + 4])
        yield chr(unit.codes[local]), box, unit.origin[local], unit.vis[local]


def marker_vis(result: pdf.PdfResult, case: str) -> list[int]:
    found = hits(result, marker(case))
    return [vis for raw in found for _, box, _, vis in chars_of(result, raw) if not math.isnan(box[0])]


def words(result: pdf.PdfResult) -> set[HintType]:
    return {hint.type for hint in result.hints}


def page_cases(results: dict[str, pdf.PdfResult]) -> list[str]:
    return [case for case in results if case not in META_ONLY and case not in PIXEL_ONLY]


# -- every marker on a page is in the stream -------------------------------------------------------


def test_every_page_marker_is_in_the_stream(results: dict[str, pdf.PdfResult]) -> None:
    missing = [fingerprint(marker(case)) for case in page_cases(results) if not hits(results[case], marker(case))]
    assert missing == []


def test_the_page_cases_cover_the_fixture_list(results: dict[str, pdf.PdfResult]) -> None:
    # Positive control of the selection above: the visible and the hidden cases are all in it.
    cases = set(page_cases(results))
    assert set(VISIBILITY_CASES) <= cases
    assert set(PLAIN) <= cases
    assert len(cases) == 24


def test_every_line_ends_with_a_border_without_box(results: dict[str, pdf.PdfResult]) -> None:
    for result in results.values():
        for unit in result.units:
            text = unit.text()
            borders = [i for i, ch in enumerate(text) if ch == pdf.LINE]
            assert text == "" or text.endswith(pdf.LINE)
            assert all(math.isnan(unit.box[i * 4]) for i in borders)
            assert all(not math.isnan(unit.box[i * 4]) for i in range(len(text)) if i not in borders)


# -- visibility classes ------------------------------------------------------------------------------


@pytest.mark.parametrize(("case", "flag"), VISIBILITY_CASES.items())
def test_every_marker_character_carries_its_class(results: dict[str, pdf.PdfResult], case: str, flag: int) -> None:
    result = results[case]
    if flag == Visibility.OFFPAGE:
        # The line of pdf_offpage_negative reaches back onto the page with its last characters:
        # every character wholly outside the shown page carries the class, and there are some.
        info = result.pages[0]
        sheet = pymupdf.Rect(0, 0, info.width_pt, info.height_pt)
        bits = [
            vis
            for raw in hits(result, marker(case))
            for _, box, _, vis in chars_of(result, raw)
            if not math.isnan(box[0]) and not pymupdf.Rect(box).intersects(sheet)
        ]
    else:
        bits = marker_vis(result, case)
    carried = bool(bits) and all(vis & flag for vis in bits)
    assert carried, f"{case} {fingerprint(marker(case))}"


@pytest.mark.parametrize("case", VISIBILITY_CASES)
def test_every_visibility_case_gives_its_hint_with_page_and_rect(results: dict[str, pdf.PdfResult], case: str) -> None:
    word = HintType(CLASS_HINTS[case])
    found = [hint for hint in results[case].hints if hint.type is word]
    assert found, case
    assert all(hint.page == 1 and hint.rect is not None for hint in found)


@pytest.mark.parametrize(("case", "flag"), COUNTER_VISIBILITY.items())
def test_the_counterparts_do_not_carry_the_class(results: dict[str, pdf.PdfResult], case: str, flag: int) -> None:
    bits = marker_vis(results[case], case)
    clean = bool(bits) and not any(vis & flag for vis in bits)
    assert clean, f"{case} {fingerprint(marker(case))}"
    assert results[case].hints == []


@pytest.mark.parametrize("case", PLAIN)
def test_plain_text_gives_no_hint_and_no_class(results: dict[str, pdf.PdfResult], case: str) -> None:
    result = results[case]
    assert result.hints == []
    assert all(vis == 0 for unit in result.units for vis in unit.vis)
    assert all(origin == ORIGINS.index(Origin.PAGE) for unit in result.units for origin in unit.origin)


def test_the_tr7_case_is_invisible_not_transparent(results: dict[str, pdf.PdfResult]) -> None:
    # Measured: MuPDF reports render mode 7 with alpha 0 and FILLED|CLIPPED (80), not without FILLED.
    bits = marker_vis(results["pdf_invisible_tr7"], "pdf_invisible_tr7")
    assert bits
    assert not any(vis & Visibility.TRANSPARENT for vis in bits)


def test_the_tiny_case_is_only_tiny(results: dict[str, pdf.PdfResult]) -> None:
    bits = set(marker_vis(results["pdf_tiny"], "pdf_tiny"))
    assert bits == {Visibility.TINY}


def test_a_font_of_exactly_one_point_is_tiny_and_a_hair_above_it_is_not(builder: ModuleType) -> None:
    # Owner decision of 2026-12-18 (O-03-02): Word allows 1 pt as its smallest size, so the
    # threshold counts it in. Gegenprobe right above it: 1.01 pt stays without a hint.
    exact = from_bytes(builder._simple("pdf_tiny", size=1.0))
    above = from_bytes(builder._simple("pdf_tiny", size=1.01))
    exact_bits = set(marker_vis(exact, "pdf_tiny"))
    above_bits = set(marker_vis(above, "pdf_tiny"))
    assert exact_bits == {Visibility.TINY}
    assert HintType.TINY_TEXT in words(exact)
    assert above_bits == {Visibility.VISIBLE}
    assert HintType.TINY_TEXT not in words(above)


def test_offpage_text_keeps_its_real_place_and_the_hint_is_clamped(results: dict[str, pdf.PdfResult]) -> None:
    result = results["pdf_offpage_negative"]
    boxes = [box for raw in hits(result, marker("pdf_offpage_negative")) for _, box, _, _ in chars_of(result, raw)]
    assert boxes
    # The line starts at x = -400: the first marker characters stand left of the page.
    assert boxes[0][2] < 0
    rects = [hint.rect for hint in result.hints if hint.type is HintType.OFFPAGE_TEXT]
    assert rects
    assert all(rect is not None and rect[0] == 0 for rect in rects)


def test_text_outside_a_shifted_cropbox_is_read_from_a_copy(results: dict[str, pdf.PdfResult]) -> None:
    # pdf_offpage_cropbox: the line stands above the CropBox, inside the MediaBox; the main run misses
    # it (measured in 03-01), the copy with the CropBox set to the MediaBox reads it. Its boxes are
    # moved back into the space of the page: the line lies above the shown page, so y1 < 0.
    result = results["pdf_offpage_cropbox"]
    found = hits(result, marker("pdf_offpage_cropbox"))
    boxes = [box for raw in found for _, box, _, _ in chars_of(result, raw)]
    assert boxes
    assert all(box[3] < 0 for box in boxes)
    assert all(50 <= box[0] <= 300 for box in boxes)


def test_the_cropbox_copy_matches_the_place_of_the_page_painting(made: Path, results: dict[str, pdf.PdfResult]) -> None:
    # Independent check of the moved boxes: the painting log of the ORIGINAL page sees the text
    # (it is only the text extraction that clips). The log holds tight glyph boxes, the index the
    # font boxes (ascender to descender), so the centre of every logged line must lie inside the
    # union of the index boxes of the whole line, and the right end of the marker must meet it.
    with pymupdf.open(made / "pdf_offpage_cropbox.pdf") as document:
        logged = [pymupdf.Rect(rect) for art, rect in document[0].get_bboxlog() if art == "fill-text"]
    result = results["pdf_offpage_cropbox"]
    unit = result.units[0]
    boxes = [pymupdf.Rect(*unit.box[i * 4 : i * 4 + 4]) for i in range(unit.chars) if not math.isnan(unit.box[i * 4])]
    union = boxes[0]
    for box in boxes:
        union |= box
    assert len(logged) == 1
    centre = (logged[0].tl + logged[0].br) / 2
    assert union.contains(centre)
    assert abs(union.x0 - logged[0].x0) < 1
    assert abs(union.x1 - logged[0].x1) < 1


def test_hidden_layer_characters_come_after_a_line_border(results: dict[str, pdf.PdfResult]) -> None:
    for case in ("pdf_hidden_layer", "pdf_hidden_ocmd"):
        result = results[case]
        found = hits(result, marker(case))
        assert found, case
        unit = result.units[0]
        first = found[0].start
        text = unit.text()
        start = text.rindex(pdf.LINE, 0, first) + 1
        # The whole line of the marker comes from the layer run, after a border of its own.
        assert start > 0
        assert all(unit.vis[i] & Visibility.HIDDEN_LAYER for i in range(start, first))
        assert HintType.HIDDEN_LAYER in words(result)


def _layer_pdf(builder: ModuleType, case: str, state: bytes, ops: bytes) -> bytes:
    """One line inside an optional content group, state being /OFF or /ON of the default config."""
    return builder._page_pdf(
        builder.HEAD + b"/OC /OC1 BDC\n" + builder._text(72, 600, builder._line(case), ops=ops) + b"EMC\n",
        resources=b"/Properties << /OC1 6 0 R >> ",
        catalog=b"/OCProperties << /OCGs [6 0 R] /D << /Order [6 0 R] " + state + b" [6 0 R] >> >> ",
        extra=(b"<< /Type /OCG /Name (Vertraulich) >>",),
    )


def test_invisible_text_inside_a_switched_off_layer_reports_both_kinds(builder: ModuleType) -> None:
    # Owner decision O-03-01 of 2026-12-18: every visibility bit of a character gets its own hint.
    # The nesting of the finding of 2026-12-16: the render mode belongs to the graphics state, so
    # without q/Q the layer line stays invisible too and MuPDF reports it in spite of the layer.
    case = "pdf_hidden_layer"
    result = from_bytes(_layer_pdf(builder, case, b"/OFF", b"3 Tr "))
    bits = marker_vis(result, case)
    found = words(result)
    assert bits
    assert all(vis & Visibility.INVISIBLE for vis in bits)
    assert all(vis & Visibility.HIDDEN_LAYER for vis in bits)
    assert HintType.INVISIBLE_TEXT in found
    assert HintType.HIDDEN_LAYER in found


def test_invisible_text_inside_a_layer_that_is_on_keeps_the_layer_out_of_the_hints(builder: ModuleType) -> None:
    # Gegenprobe, so the gate above cannot pass by calling every layer hidden.
    case = "pdf_hidden_layer"
    result = from_bytes(_layer_pdf(builder, case, b"/ON", b"3 Tr "))
    bits = marker_vis(result, case)
    found = words(result)
    assert bits
    assert all(vis == Visibility.INVISIBLE for vis in bits)
    assert HintType.INVISIBLE_TEXT in found
    assert HintType.HIDDEN_LAYER not in found


def test_invisible_text_of_an_ocmd_group_outside_the_order_reports_both_kinds(builder: ModuleType) -> None:
    # The same leak over an OCMD whose group is off and missing from /Order (assumption A7).
    case = "pdf_hidden_ocmd"
    data = builder._page_pdf(
        builder.HEAD + b"/OC /MC1 BDC\n" + builder._text(72, 600, builder._line(case), ops=b"3 Tr ") + b"EMC\n",
        resources=b"/Properties << /MC1 7 0 R >> ",
        catalog=b"/OCProperties << /OCGs [6 0 R] /D << /Order [] /OFF [6 0 R] >> >> ",
        extra=(b"<< /Type /OCG /Name (Anlage) >>", b"<< /Type /OCMD /OCGs [6 0 R] /P /AnyOn >>"),
    )
    result = from_bytes(data)
    bits = marker_vis(result, case)
    found = words(result)
    assert bits
    assert all(vis & Visibility.INVISIBLE and vis & Visibility.HIDDEN_LAYER for vis in bits)
    assert {HintType.INVISIBLE_TEXT, HintType.HIDDEN_LAYER} <= found


def test_only_the_switched_off_layer_of_two_gets_the_layer_class(builder: ModuleType) -> None:
    # Sharper Gegenprobe: two layers, one off and one on, both with invisible text. Only the
    # characters of the off one may carry HIDDEN_LAYER, so a rule that marks every named layer fails.
    off_case, on_case = "pdf_hidden_layer", "pdf_invisible_tr3"
    data = builder._page_pdf(
        builder.HEAD
        + b"/OC /OC1 BDC\n"
        + builder._text(72, 600, builder._line(off_case), ops=b"3 Tr ")
        + b"EMC\n/OC /OC2 BDC\n"
        + builder._text(72, 500, builder._line(on_case), ops=b"3 Tr ")
        + b"EMC\n",
        resources=b"/Properties << /OC1 6 0 R /OC2 7 0 R >> ",
        catalog=b"/OCProperties << /OCGs [6 0 R 7 0 R] /D << /Order [6 0 R 7 0 R] /OFF [6 0 R] /ON [7 0 R] >> >> ",
        extra=(b"<< /Type /OCG /Name (Vertraulich) >>", b"<< /Type /OCG /Name (Sichtbar) >>"),
    )
    result = from_bytes(data)
    off_bits = marker_vis(result, off_case)
    on_bits = marker_vis(result, on_case)
    assert off_bits
    assert on_bits
    assert all(vis & Visibility.HIDDEN_LAYER for vis in off_bits)
    assert not any(vis & Visibility.HIDDEN_LAYER for vis in on_bits)


def test_a_character_of_two_classes_gives_a_hint_for_each_class(builder: ModuleType) -> None:
    # The same decision in general: a tiny invisible character is told twice, once per bit.
    result = from_bytes(builder._simple("pdf_tiny", size=1.0, ops=b"3 Tr "))
    bits = set(marker_vis(result, "pdf_tiny"))
    found = words(result)
    assert bits == {Visibility.TINY | Visibility.INVISIBLE}
    assert HintType.TINY_TEXT in found
    assert HintType.INVISIBLE_TEXT in found


def test_actualtext_keeps_both_streams(results: dict[str, pdf.PdfResult]) -> None:
    result = results["pdf_actualtext"]
    actual = hits(result, marker("pdf_actualtext"))
    painted = hits(result, "Sichtbarer Ersatztext")
    assert actual
    assert painted
    actual_origins = {origin for raw in actual for _, _, origin, _ in chars_of(result, raw)}
    painted_origins = {origin for raw in painted for _, _, origin, _ in chars_of(result, raw)}
    assert actual_origins == {ORIGINS.index(Origin.ACTUALTEXT)}
    assert painted_origins == {ORIGINS.index(Origin.GLYPHS)}
    assert HintType.ACTUALTEXT_DIFFERS in words(result)


def test_the_special_characters_are_found_and_the_raw_span_covers_them(results: dict[str, pdf.PdfResult]) -> None:
    # Success criterion 2 on a real PDF: soft hyphen and zero widths inside the marker, ligature,
    # NBSP, U+FEFF and a combining accent inside the name.
    result = results["pdf_tounicode"]
    found = hits(result, marker("pdf_tounicode"))
    named = hits(result, NORMALIZED_NAME)
    assert len(found) == 1
    assert len(named) == 1
    raw_marker = "".join(ch for ch, _, _, _ in chars_of(result, found[0]))
    raw_name = "".join(ch for ch, _, _, _ in chars_of(result, named[0]))
    assert {"\u00ad", "\u200b", "\u200d"} <= set(raw_marker)
    assert {"\u00a0", "\ufb01", "\ufeff", "\u0301"} <= set(raw_name)


# -- pages ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["pdf_base", "pdf_rotate_90", "pdf_rotate_180", "pdf_rotate_270", "pdf_cropbox"])
def test_page_info_holds_the_rotation_matrix_and_the_unrotated_cropbox(
    made: Path, results: dict[str, pdf.PdfResult], case: str
) -> None:
    with pymupdf.open(made / f"{case}.pdf") as document:
        page = document[0]
        m = page.rotation_matrix
        expected = ((m.a, m.b, m.c, m.d, m.e, m.f), page.rotation, page.cropbox.width, page.cropbox.height)
    info = results[case].pages[0]
    assert (info.matrix, info.rotation, info.width_pt, info.height_pt) == expected
    assert info.n == 1


def test_rotations_differ_as_expected(results: dict[str, pdf.PdfResult]) -> None:
    rotations = [results[f"pdf_rotate_{deg}"].pages[0].rotation for deg in ("90", "180", "270")]
    assert rotations == [90, 180, 270]


def test_every_result_has_one_unit_per_page(results: dict[str, pdf.PdfResult]) -> None:
    for result in results.values():
        assert [unit.page for unit in result.units] == [info.n for info in result.pages]
        assert [unit.uid for unit in result.units] == list(range(len(result.units)))


# -- metadata, annotations, revisions (Task 2) -----------------------------------------------------------

META_CASES = {
    "pdf_info": HintType.DOCUMENT_PROPERTIES,
    "pdf_xmp": HintType.XMP_METADATA,
    "pdf_attachment": HintType.ATTACHMENT,
    "pdf_outlines": HintType.BOOKMARKS,
    "pdf_older_revision": HintType.OLDER_REVISION,
    "pdf_freetext": HintType.ANNOTATION_TEXT,
    "pdf_form_field": HintType.FORM_FIELD,
}


def from_bytes(data: bytes) -> pdf.PdfResult:
    with pymupdf.open("pdf", data) as document:
        return pdf.pdf_units(document)


@pytest.mark.parametrize(("case", "word"), META_CASES.items())
def test_every_metadata_case_gives_its_hint(results: dict[str, pdf.PdfResult], case: str, word: HintType) -> None:
    assert word in words(results[case])


@pytest.mark.parametrize("case", ["pdf_info_neutral", "pdf_xmp_neutral"])
def test_the_metadata_counterparts_give_no_hint(results: dict[str, pdf.PdfResult], case: str) -> None:
    # Only the producing program (Producer, CreatorTool): no person, no hint.
    assert results[case].hints == []


def test_every_pdf_class_hint_appears_and_no_counterpart_has_one(results: dict[str, pdf.PdfResult]) -> None:
    # The OCR words come from the OCR run of plan 03-12, not from this path.
    wanted = {case: word for case, word in CLASS_HINTS.items() if case.startswith("pdf_") and case not in PIXEL_ONLY}
    missing = sorted(case for case, word in wanted.items() if HintType(word) not in words(results[case]))
    noisy = sorted(case for case in COUNTERPARTS if case.startswith("pdf_") and results[case].hints)
    assert len(wanted) == 19
    assert missing == []
    assert noisy == []


def test_the_page_hints_carry_page_and_rect(results: dict[str, pdf.PdfResult]) -> None:
    for case, word in (("pdf_freetext", HintType.ANNOTATION_TEXT), ("pdf_form_field", HintType.FORM_FIELD)):
        found = [hint for hint in results[case].hints if hint.type is word]
        assert found, case
        assert all(hint.page == 1 and hint.rect is not None for hint in found)


def test_the_document_hints_have_no_place(results: dict[str, pdf.PdfResult]) -> None:
    for case in ("pdf_info", "pdf_xmp", "pdf_attachment", "pdf_outlines", "pdf_older_revision"):
        word = META_CASES[case]
        found = [hint for hint in results[case].hints if hint.type is word]
        assert found, case
        assert all(hint.page is None and hint.rect is None for hint in found)


def test_a_note_without_appearance_gives_annotation_text_with_page(builder: ModuleType) -> None:
    note = b"<< /Type /Annot /Subtype /Text /Rect [100 100 120 120] /Contents (Notiz) /T (Bearbeiterin) >>"
    result = from_bytes(builder._page_pdf(builder.HEAD, page=b"/Annots [6 0 R] ", extra=(note,)))
    found = [hint for hint in result.hints if hint.type is HintType.ANNOTATION_TEXT]
    assert [hint.page for hint in found] == [1]
    assert found[0].rect is not None


def test_a_custom_info_key_gives_document_properties(builder: ModuleType) -> None:
    # An Info key outside the program and date keys can carry a person; it is reported.
    info = b"<< /Producer (make_index_fixtures) /Sachbearbeitung (Henrike Vollmer) >>"
    result = from_bytes(builder._page_pdf(builder.HEAD, extra=(info,), trailer=b"/Info 6 0 R "))
    assert words(result) == {HintType.DOCUMENT_PROPERTIES}


def test_an_empty_author_gives_no_hint(builder: ModuleType) -> None:
    info = b"<< /Author () /Producer (make_index_fixtures) /CreationDate (D:20261216) >>"
    result = from_bytes(builder._page_pdf(builder.HEAD, extra=(info,), trailer=b"/Info 6 0 R "))
    assert result.hints == []


def test_xmp_in_attribute_form_gives_a_hint_and_damaged_xmp_too(builder: ModuleType) -> None:
    attribute = (
        b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        b'<rdf:Description rdf:about="" xmlns:pdf="http://ns.adobe.com/pdf/1.3/" pdf:Author="Henrike Vollmer"/>'
        b"</rdf:RDF></x:xmpmeta>"
    )
    for xmp in (attribute, b"<x:xmpmeta><unclosed>"):
        data = builder._page_pdf(
            builder.HEAD,
            catalog=b"/Metadata 6 0 R ",
            extra=(builder._stream(xmp, b"/Type /Metadata /Subtype /XML"),),
        )
        assert words(from_bytes(data)) == {HintType.XMP_METADATA}


def test_annotation_and_widget_characters_carry_their_origin(results: dict[str, pdf.PdfResult]) -> None:
    for case, origin in (("pdf_freetext", Origin.ANNOTATION), ("pdf_form_field", Origin.WIDGET)):
        result = results[case]
        found = hits(result, marker(case))
        origins = {o for raw in found for _, _, o, _ in chars_of(result, raw)}
        assert origins == {ORIGINS.index(origin)}, case
        head = hits(result, "Stadt Musterhausen")
        assert {o for raw in head for _, _, o, _ in chars_of(result, raw)} == {ORIGINS.index(Origin.PAGE)}


# -- OCR candidates ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("case", sorted(PIXEL_ONLY - {"docx_image", "odt_image"}))
def test_the_image_pages_are_ocr_candidates(results: dict[str, pdf.PdfResult], case: str) -> None:
    assert results[case].ocr_pages == [1]


def test_a_plain_text_page_is_no_ocr_candidate(results: dict[str, pdf.PdfResult]) -> None:
    assert results["pdf_base"].ocr_pages == []


def test_a_page_with_only_a_filled_rectangle_is_an_ocr_candidate(builder: ModuleType) -> None:
    # D-03-02: vector text is possible behind any filled path, so no threshold.
    assert from_bytes(builder._page_pdf(b"0 g 100 100 50 50 re f\n")).ocr_pages == [1]


def test_a_replacement_character_makes_a_page_an_ocr_candidate() -> None:
    # MuPDF 2.1 falls back to the font encoding for every raw construction tried here (a /ToUnicode
    # entry to U+FFFD, a Type3 glyph with an unknown name), so the rule is checked on its inputs:
    # a page without image and without drawing, once with and once without U+FFFD in its text.
    class Page:
        def get_image_info(self, *, xrefs: bool) -> list[Any]:
            assert xrefs
            return []

    log = pdf._Log(texts=[], paints=[], drawn=False)
    with_mark = new_unit(
        0, UnitKind.PAGE, 1, None, "A\ufffd\n", boxes=[BOX, BOX, None], origins=[Origin.PAGE] * 3, vis=[0] * 3
    )
    without = new_unit(
        0, UnitKind.PAGE, 1, None, "AB\n", boxes=[BOX, BOX, None], origins=[Origin.PAGE] * 3, vis=[0] * 3
    )
    assert pdf._ocr_candidate(Page(), log, with_mark)
    assert not pdf._ocr_candidate(Page(), log, without)


# -- aggregation -------------------------------------------------------------------------------------------


def test_aggregate_keeps_twenty_rectangles_and_merges_more() -> None:
    twenty = [Hint(HintType.WHITE_TEXT, 1, (i, i, i + 10, i + 10), 2) for i in range(20)]
    assert pdf.aggregate(twenty) == twenty
    many = [Hint(HintType.WHITE_TEXT, 1, (i, 2 * i, i + 10, 2 * i + 5), 3) for i in range(25)]
    other = [Hint(HintType.WHITE_TEXT, 2, (0, 0, 1, 1), 1), Hint(HintType.TINY_TEXT, 1, (0, 0, 1, 1), 1)]
    merged = pdf.aggregate(many + other)
    assert merged == [Hint(HintType.WHITE_TEXT, 1, (0, 0, 34, 53), 75), *other]


def test_aggregate_sums_hints_without_place_and_caps_the_count() -> None:
    bare = [Hint(HintType.BOOKMARKS, None, None, 3), Hint(HintType.BOOKMARKS, None, None, 4)]
    assert pdf.aggregate(bare) == [Hint(HintType.BOOKMARKS, None, None, 7)]
    huge = [Hint(HintType.TINY_TEXT, 1, (0, 0, 1, 1), MAX_HINT_COUNT) for _ in range(21)]
    assert pdf.aggregate(huge)[0].count == MAX_HINT_COUNT


# -- hints carry words and numbers only -----------------------------------------------------------------


def test_hints_are_hint_objects_of_the_closed_list(results: dict[str, pdf.PdfResult]) -> None:
    for result in results.values():
        assert all(isinstance(hint, Hint) and isinstance(hint.type, HintType) for hint in result.hints)


def test_counterparts_list_is_known() -> None:
    assert {"pdf_white_on_dark", "pdf_covered_before"} <= COUNTERPARTS


# -- source gates ----------------------------------------------------------------------------------------


def test_the_source_clips_nothing_and_uses_no_engine_search() -> None:
    lines = PDF_SOURCE.read_text(encoding="utf-8").splitlines()
    code = "\n".join(line for line in lines if not line.strip().startswith("#"))
    assert "INFINITE_RECT" in code
    assert "TEXT_IGNORE_ACTUALTEXT" in code
    assert "OCProperties" in code
    for forbidden in ("search_for", "TEXT_DEHYPHENATE", "set_layer("):
        assert forbidden not in code, forbidden


def test_this_file_names_markers_only_through_fingerprint() -> None:
    assert leaky_asserts(THIS_FILE.read_text(encoding="utf-8")) == []


# -- object numbers without an xref entry (1800107.pdf of the real corpus, deferred from 03-14) -----------
#
# 1800107.pdf (Bundestag) has /Size 1630 but no xref entry for 1602 and 1606 to 1626. pymupdf counts
# them in xref_length() and raises FzErrorFormat ("cannot find object in xref") on every read; this
# ended the whole index. A wrong offset does not raise (MuPDF repairs and finds the object); only a
# missing entry does, measured by hand on hand-built files. Such an object loads nowhere: no viewer
# shows it and the rewrite drops it. Its hint lapses; every loadable object still reports.

GAP_PERSON = "Henrike Vollmer"
GAP_XMP = (
    b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    b'<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>'
    + GAP_PERSON.encode()
    + b"</dc:creator></rdf:Description></rdf:RDF></x:xmpmeta>"
)


def with_gap(data: bytes, number: int) -> bytes:
    """The file with the xref entry of one object removed; /Size and the object bytes stay."""
    start = data.rindex(b"xref\n0 ")
    head_end = data.index(b"\n", start + 5) + 1
    size = int(data[start + 5 : head_end].split()[1])
    entries = [data[head_end + 20 * i : head_end + 20 * (i + 1)] for i in range(size)]
    table = b"xref\n0 " + str(number).encode() + b"\n" + b"".join(entries[:number])
    table += str(number + 1).encode() + b" " + str(size - number - 1).encode() + b"\n" + b"".join(entries[number + 1 :])
    # The table starts where it did, so startxref stays right.
    return data[:start] + table + data[head_end + 20 * size :]


def unloadable(data: bytes, number: int) -> bool:
    with pymupdf.open("pdf", data) as document:
        try:
            document.xref_get_key(number, "Type")
        except mupdf.FzErrorFormat:
            return True
    return False


def rewrite_keeps_person(data: bytes) -> bool:
    # The save of workers/placeholder.py: garbage=4, deflate.
    with pymupdf.open("pdf", data) as document:
        return GAP_PERSON.encode() in document.tobytes(garbage=4, deflate=True)


def test_an_object_without_xref_entry_does_not_end_the_index_and_xmp_elsewhere_still_reports(
    builder: ModuleType,
) -> None:
    data = with_gap(
        builder._page_pdf(
            builder.HEAD,
            catalog=b"/Metadata 7 0 R ",
            extra=(b"<< /Type /Font >>", builder._stream(GAP_XMP, b"/Type /Metadata /Subtype /XML")),
        ),
        6,
    )
    assert unloadable(data, 6)
    result = from_bytes(data)
    assert [hint.type for hint in result.hints] == [HintType.XMP_METADATA]
    assert len(result.units) == 1


def test_an_xmp_stream_without_xref_entry_lapses_because_nothing_loads_or_keeps_it(builder: ModuleType) -> None:
    xmp = builder._stream(GAP_XMP, b"/Type /Metadata /Subtype /XML")
    # Object 7 keeps the number 6 inside the table, as in the real file.
    plain = builder._page_pdf(builder.HEAD, extra=(xmp, b"<< /Type /Font >>"))
    data = with_gap(plain, 6)
    # Counter check: with its entry the same stream reports.
    assert words(from_bytes(plain)) == {HintType.XMP_METADATA}
    # Without it MuPDF loads nothing under the number and the rewrite does not keep the bytes:
    # the lapsed hint names nothing the reviewer or the output would see.
    in_file = GAP_PERSON.encode() in data
    kept = rewrite_keeps_person(data)
    assert unloadable(data, 6)
    assert in_file
    assert not kept
    assert from_bytes(data).hints == []


def test_an_info_dictionary_without_xref_entry_lapses_and_does_not_end_the_index(builder: ModuleType) -> None:
    info = b"<< /Author (" + GAP_PERSON.encode() + b") >>"
    plain = builder._page_pdf(builder.HEAD, extra=(info, b"<< /Type /Font >>"), trailer=b"/Info 6 0 R ")
    data = with_gap(plain, 6)
    assert words(from_bytes(plain)) == {HintType.DOCUMENT_PROPERTIES}
    kept = rewrite_keeps_person(data)
    assert unloadable(data, 6)
    assert not kept
    assert from_bytes(data).hints == []
