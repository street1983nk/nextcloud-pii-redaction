"""The parts of the phase 3 container measurement (plan 03-14) that run without the container.

The pure helpers of test_container_index.py are checked here on every
machine, each rule with a case that makes it fire: a ladder rung rounded down
would measure a cap the owner never gets offered, an index cap that forgets
the 300 pages would be a per page value, an image count that misses one of
the three reference forms would turn every DOCX with a VML picture into a
false "dropped" signal, and a fuzzy search that accepts two edits would call a
garbled OCR line a proof.

The counter checks use another pattern than the implementation (project rule
"Gegenprobe nie mit dem Muster der Umsetzung"): the fuzzy search is held
against a brute force over every window with a plain edit distance, the image
count against a count with the standard library XML reader.
"""

import ast
import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from tests.index_markers import fingerprint
from tests.test_container_detect_memory import GRID_MIB
from tests.test_container_index import (
    CAPPED_RUNGS,
    DROPPED_SIGNAL,
    INDEX_GRID_MIB,
    INDEX_PAGES,
    LADDER_FACTORS,
    OCR_PAGE_LIMIT,
    PROJECTION_PAGES,
    box_inside,
    candidate_shares,
    capped_problems,
    false_alarms,
    fuzzy_hit,
    image_dropped,
    image_ref_count,
    index_bytes,
    index_size_cap,
    ladder_caps,
    marker_leaks,
    median_ms,
    ocr_candidates,
    ocr_projection,
    proposal,
    special_chars,
)

MODULE = Path(__file__).with_name("test_container_index.py")
KIB = 1024
MIB = 1024 * 1024

# -- the counter check of the two ladders (AR-03-08, plan 03-17) --------------------------------


def _try(cap_mib: int, word: str, **extra: object) -> dict[str, object]:
    """One rung of the counter check as the container test writes it down."""
    return {
        "cap_mib": cap_mib,
        "word": word,
        "as_limit": str(cap_mib * MIB),
        "vmpeak_kb": cap_mib * KIB - 356,
        "index_left": False,
        "hints_left": False,
        **extra,
    }


def test_the_counter_check_walks_down_until_it_really_bites() -> None:
    """The rungs go down, not up, and the lowest one lies under the 215 MiB this work needs."""
    assert CAPPED_RUNGS == (256, 192, 128, 96)
    assert list(CAPPED_RUNGS) == sorted(CAPPED_RUNGS, reverse=True)
    assert min(CAPPED_RUNGS) * KIB < 220_052


def test_positive_control_a_rung_that_bit_under_its_cap_is_a_proof() -> None:
    bit = _try(192, "exit:2")
    assert capped_problems([_try(256, "ok"), bit], bit) == []


def test_negative_a_counter_check_that_never_bit_is_a_failure() -> None:
    """The arm64 case of run 49964376278: the child ran through, and that is not an all clear."""
    tried = [_try(cap, "ok") for cap in CAPPED_RUNGS]
    assert capped_problems(tried, None) == [
        f"no rung of {CAPPED_RUNGS} MiB stopped the child, the counter check cannot see an abort"
    ]


def test_negative_a_rung_the_kernel_never_limited_proves_nothing() -> None:
    tried = [_try(256, "exit:2", as_limit="-")]
    assert capped_problems(tried, tried[0]) == ["rung 256 MiB did not run under its cap (as_limit=-)"]


def test_negative_a_rung_over_its_own_cap_proves_nothing() -> None:
    tried = [_try(256, "exit:2", vmpeak_kb=256 * KIB + 1)]
    assert capped_problems(tried, tried[0]) == [f"rung 256 MiB took {256 * KIB + 1} kB over a cap of {256 * KIB} kB"]


@pytest.mark.parametrize("left", ["index_left", "hints_left", "unit_left"])
def test_negative_a_stopped_child_that_left_something_behind_is_a_failure(left: str) -> None:
    bit = _try(128, "exit:2", **{left: True})
    assert capped_problems([bit], bit) == [f"the rung of 128 MiB stopped the child but left {left}"]


# -- the ladder and the proposal ---------------------------------------------------------------


def test_the_ladder_has_three_rungs_rounded_up_to_256_mib() -> None:
    # 1 048 576 kB is exactly 1024 MiB: 1280, 1536 and 2048 MiB.
    assert ladder_caps(1024 * 1024) == (1280, 1536, 2048)
    assert LADDER_FACTORS == (1.25, 1.5, 2.0)


def test_every_rung_lies_over_its_factor_times_the_peak() -> None:
    peak_kb = 300_001
    for factor, cap in zip(LADDER_FACTORS, ladder_caps(peak_kb), strict=True):
        assert cap % GRID_MIB == 0
        assert cap * KIB >= peak_kb * factor
        # Never a whole grid step too high.
        assert (cap - GRID_MIB) * KIB < peak_kb * factor


def test_a_ladder_needs_a_measured_peak() -> None:
    with pytest.raises(ValueError, match="measured VmPeak"):
        ladder_caps(0)


def test_the_proposal_is_the_grid_step_over_one_and_a_half_times_the_highest_peak() -> None:
    # 400 MiB and 700 MiB: 1.5 x 700 = 1050 MiB, the next grid step is 1280 MiB.
    assert proposal([400 * KIB, 700 * KIB]) == 1280
    # Exactly on the grid stays there: 1.5 x 512 MiB = 768 MiB.
    assert proposal([512 * KIB]) == 768


def test_the_proposal_ignores_runs_without_a_peak_but_needs_one() -> None:
    assert proposal([0, 512 * KIB]) == 768
    with pytest.raises(ValueError, match="measured VmPeak"):
        proposal([0, 0])
    with pytest.raises(ValueError, match="measured VmPeak"):
        proposal([])


# -- the index cap ---------------------------------------------------------------------------


def test_the_index_cap_is_twice_the_largest_page_times_300_pages_on_a_64_mib_grid() -> None:
    assert INDEX_PAGES == 300
    assert INDEX_GRID_MIB == 64
    # 100 KiB per page: 2 x 100 KiB x 300 = 60000 KiB = 58.6 MiB, rounded up to 64 MiB.
    assert index_size_cap([10 * KIB, 100 * KIB]) == 64
    # 200 KiB per page: 120000 KiB = 117.2 MiB, rounded up to 128 MiB.
    assert index_size_cap([200 * KIB]) == 128


def test_the_index_cap_takes_the_largest_page_not_the_mean() -> None:
    small = index_size_cap([1 * KIB] * 50)
    assert index_size_cap([1 * KIB] * 50 + [300 * KIB]) > small


def test_the_index_cap_needs_a_measured_size() -> None:
    with pytest.raises(ValueError, match="measured index size"):
        index_size_cap([])
    with pytest.raises(ValueError, match="measured index size"):
        index_size_cap([0.0])


def test_index_bytes_sums_every_file_of_the_folder(tmp_path: Path) -> None:
    (tmp_path / "header.json").write_bytes(b"x" * 10)
    (tmp_path / "u0.chr").write_bytes(b"y" * 32)
    assert index_bytes(tmp_path) == 42
    assert index_bytes(tmp_path / "missing") == 0


# -- the image references of a package ----------------------------------------------------------

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
V = "urn:schemas-microsoft-com:vml"
OFFICE = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
TEXT = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
DRAW = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
XLINK = "http://www.w3.org/1999/xlink"


def _zip(members: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in members.items():
            archive.writestr(name, text)
    return buffer.getvalue()


def _docx(body: str, header: str = "") -> bytes:
    document = (
        f'<w:document xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}" xmlns:v="{V}"><w:body>{body}</w:body></w:document>'
    )
    members = {"[Content_Types].xml": "<Types/>", "word/document.xml": document}
    if header:
        members["word/header1.xml"] = f'<w:hdr xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}">{header}</w:hdr>'
    # A blip outside the shown parts: the glossary is never laid out by LibreOffice.
    members["word/glossary/document.xml"] = (
        f'<w:glossaryDocument xmlns:w="{W}" xmlns:a="{A}" xmlns:r="{R}"><a:blip r:embed="rId9"/></w:glossaryDocument>'
    )
    return _zip(members)


def _odt(content: str, styles: str = "") -> bytes:
    head = f'xmlns:office="{OFFICE}" xmlns:text="{TEXT}" xmlns:draw="{DRAW}" xmlns:xlink="{XLINK}"'
    members = {
        "mimetype": "application/vnd.oasis.opendocument.text",
        "content.xml": (
            f"<office:document-content {head}><office:body>{content}</office:body></office:document-content>"
        ),
        "styles.xml": f"<office:document-styles {head}>{styles}</office:document-styles>",
    }
    return _zip(members)


BLIP = '<a:blip r:embed="rId1"/>'
IMAGEDATA = '<v:imagedata r:id="rId2"/>'
DRAW_IMAGE = '<draw:image xlink:href="Pictures/a.png"/>'


def test_a_docx_counts_blips_and_vml_pictures_of_the_shown_parts() -> None:
    assert image_ref_count(_docx(BLIP + BLIP + IMAGEDATA, header=BLIP)) == 4


def test_a_blip_without_embed_is_no_picture() -> None:
    # a:blip with r:link only points outside the package; LibreOffice is told not to fetch it.
    assert image_ref_count(_docx('<a:blip r:link="rId3"/>')) == 0


def test_an_odt_counts_draw_image_in_content_and_styles() -> None:
    assert image_ref_count(_odt(DRAW_IMAGE * 2, styles=DRAW_IMAGE)) == 3


def test_a_package_without_pictures_counts_zero() -> None:
    assert image_ref_count(_docx("<w:p/>")) == 0
    assert image_ref_count(_odt("<text:p/>")) == 0


def test_something_that_is_no_package_is_refused() -> None:
    with pytest.raises(ValueError, match="no DOCX or ODT"):
        image_ref_count(b"%PDF-1.7")
    with pytest.raises(ValueError, match="no DOCX or ODT"):
        image_ref_count(_zip({"a.txt": "x"}))


def _independent_count(data: bytes) -> int:
    """The same count with the standard library reader and a name test, not the reader of the module."""
    wanted = {f"{{{A}}}blip": f"{{{R}}}embed", f"{{{V}}}imagedata": None, f"{{{DRAW}}}image": None}
    shown = re.compile(r"^(word/(document|header\d*|footer\d*)\.xml|content\.xml|styles\.xml)$")
    count = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if not shown.match(name):
                continue
            for element in ET.fromstring(archive.read(name)).iter():  # noqa: S314 - built in this test
                if element.tag in wanted:
                    needed = wanted[element.tag]
                    count += 1 if needed is None or needed in element.attrib else 0
    return count


@pytest.mark.parametrize(
    "package",
    [
        _docx(BLIP * 3 + IMAGEDATA, header=BLIP),
        _docx('<a:blip r:link="rId3"/>' + BLIP),
        _odt(DRAW_IMAGE, styles=DRAW_IMAGE * 4),
    ],
)
def test_counter_check_the_count_agrees_with_an_independent_reader(package: bytes) -> None:
    assert image_ref_count(package) == _independent_count(package)


# -- the AR-02-10 signal -------------------------------------------------------------------------


def test_the_dropped_signal_fires_only_when_the_pdf_shows_fewer_pictures() -> None:
    assert image_dropped(3, 2) is True
    assert image_dropped(3, 3) is False
    # A header picture shows on every page: more placements than references is no signal.
    assert image_dropped(1, 12) is False
    assert image_dropped(0, 0) is False


def test_false_alarms_count_files_with_the_signal_and_their_share() -> None:
    result = false_alarms({"a.docx": (2, 2), "b.docx": (1, 0), "c.odt": (0, 0), "d.odt": (4, 1)})
    assert result == {"files": 4, "signal": 2, "share": 0.5, "word": DROPPED_SIGNAL}


def test_false_alarms_of_no_file_is_no_share() -> None:
    assert false_alarms({}) == {"files": 0, "signal": 0, "share": None, "word": DROPPED_SIGNAL}


# -- OCR candidates, the start cost and the projection ---------------------------------------------


def test_the_ocr_candidates_are_sorted_by_file_name_and_page_and_capped() -> None:
    pages = {"b.pdf": [3, 1], "a.pdf": [2], "c.pdf": list(range(1, 60))}
    chosen = ocr_candidates(pages)
    assert chosen[:3] == [("a.pdf", 2), ("b.pdf", 1), ("b.pdf", 3)]
    assert len(chosen) == OCR_PAGE_LIMIT == 40
    assert chosen[-1] == ("c.pdf", 37)


def test_the_ocr_candidates_obey_a_smaller_limit_and_an_empty_input() -> None:
    assert ocr_candidates({"a.pdf": [1, 2, 3]}, limit=2) == [("a.pdf", 1), ("a.pdf", 2)]
    assert ocr_candidates({}) == []


def test_the_median_of_an_odd_and_an_even_count() -> None:
    assert median_ms([30, 10, 20]) == 20
    assert median_ms([40, 10, 20, 30]) == 25
    with pytest.raises(ValueError, match="no measured run"):
        median_ms([])


def test_the_projection_is_named_as_one() -> None:
    # child_ms is the median of a whole OCR child on a page, its start included; start_ms is that start alone.
    projection = ocr_projection(child_ms=2000, start_ms=500)
    assert PROJECTION_PAGES == 300
    assert projection == {
        "pages": 300,
        "child_ms": 2000,
        "start_ms": 500,
        "projected_s": 600,
        "start_s": 150,
        "start_share": 0.25,
        "is_projection": True,
    }


def test_the_projection_needs_a_measured_child() -> None:
    with pytest.raises(ValueError, match="measured OCR child"):
        ocr_projection(child_ms=0, start_ms=0)


# -- the fuzzy search of an OCR marker -------------------------------------------------------------


def test_the_fuzzy_search_finds_an_exact_hit() -> None:
    assert fuzzy_hit("Merkzeichen ABCDEFGH Ende", "ABCDEFGH") == (12, 20, 0)


def test_the_fuzzy_search_accepts_one_substitution_insertion_or_deletion() -> None:
    assert fuzzy_hit("xx ABCDEFGX yy", "ABCDEFGH") == (3, 11, 1)
    found = fuzzy_hit("xx ABCDEXFGH yy", "ABCDEFGH")
    assert found is not None
    assert found[2] == 1
    found = fuzzy_hit("xx ABCEFGH yy", "ABCDEFGH")
    assert found is not None
    assert found[2] == 1


def test_the_fuzzy_search_refuses_two_edits() -> None:
    assert fuzzy_hit("xx ABXDEFGX yy", "ABCDEFGH") is None
    assert fuzzy_hit("", "ABCDEFGH") is None


def test_the_fuzzy_search_ignores_case_like_the_normalised_search() -> None:
    assert fuzzy_hit("xx abcdefgh yy", "ABCDEFGH") == (3, 11, 0)


def _edits(a: str, b: str) -> int:
    """A plain Levenshtein distance over the full strings: the counter check, not the module's search."""
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


@pytest.mark.parametrize(
    "text",
    [
        "Akte MUSTERAKTE7Q4XZ9P0CRBITMAP Ende",
        "Akte MUSTERAKTE7Q4XZ9POCRBlTMAP",
        "MUSTERAKTE7Q4XZ9 POCRBITMAP",
        "MUSTERAKT37Q4XZ9P0CRBITMAP",
        "nichts davon",
    ],
)
def test_counter_check_the_fuzzy_search_agrees_with_a_brute_force(text: str) -> None:
    needle = "MUSTERAKTE7Q4XZ9POCRBITMAP"
    folded = text.casefold()
    best = min(
        (
            _edits(folded[start:end], needle.casefold())
            for start in range(len(folded) + 1)
            for end in range(start, len(folded) + 1)
        ),
        default=len(needle),
    )
    found = fuzzy_hit(text, needle)
    if best <= 1:
        assert found is not None
        assert found[2] == best
        assert _edits(folded[found[0] : found[1]], needle.casefold()) == best
    else:
        assert found is None


# -- the candidate list of 03-07 as counts --------------------------------------------------------


def test_candidate_shares_count_one_several_and_none() -> None:
    data = {
        "paragraphs": [
            [0, 0, 10, [[1, 0, 1, 10, 1.0]]],
            [0, 11, 20, []],
            [1, 0, 30, [[1, 0, 1, 5, 1.0], [2, 0, 2, 5, 0.9]]],
        ],
        "unmatched": 1,
        "too_short": 0,
        "ambiguous": 0,
    }
    assert candidate_shares(data) == {
        "paragraphs": 3,
        "one": 1,
        "several": 1,
        "none": 1,
        "unmatched": 1,
        "too_short": 0,
        "ambiguous": 0,
    }


def test_candidate_shares_refuse_a_list_without_paragraphs() -> None:
    with pytest.raises(ValueError, match="no candidate list"):
        candidate_shares({"unmatched": 0})


# -- the place of an OCR word ------------------------------------------------------------------


def test_a_box_lies_inside_when_its_centre_does() -> None:
    image = (100.0, 100.0, 300.0, 200.0)
    assert box_inside((110.0, 120.0, 130.0, 140.0), image)
    # A box a little over the border but with its centre inside: OCR boxes grow by a pixel or two.
    assert box_inside((290.0, 190.0, 305.0, 205.0), image)
    assert not box_inside((310.0, 120.0, 330.0, 140.0), image)
    assert not box_inside((0.0, 0.0, 0.0, 0.0), image)


# -- what LibreOffice wrote --------------------------------------------------------------------


def test_special_chars_name_code_points_and_counts_only() -> None:
    text = "Ra\u00adf\ufb03ela Pf\ufb02iegert\u00a0x\u00ad"
    assert special_chars(text) == {"U+00A0": 1, "U+00AD": 2, "U+FB02": 1, "U+FB03": 1}
    assert special_chars("plain") == {}


# -- the module itself: no marker in a message or a measurement ------------------------------------


def test_the_container_module_names_markers_only_through_fingerprint() -> None:
    assert marker_leaks(MODULE.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "line",
    [
        "assert found, MARKERS['pdf_ocr_image']",
        "assert found, f'missing {MARKERS[case]}'",
        "assert found, f'missing {marker(case)}'",
        "record_measurement('l_03_x', {'m': MARKERS['pdf_base']})",
        "record_measurement('l_03_x', {'m': marker('pdf_base')})",
        "pytest.fail(f'{needle} missing')",
        "_say(capsys, f'{needle}')",
        "assert found, str(needle)",
        "assert found, ' '.join([needle])",
    ],
)
def test_self_marker_leaks_fire(line: str) -> None:
    source = f"def test_x():\n    needle = marker('pdf_base')\n    {line}\n"
    assert marker_leaks(source) != []


def test_self_a_value_computed_from_a_marker_is_no_marker() -> None:
    # A hit, a count or an index found with the marker carries no marker text.
    source = (
        "def test_x():\n"
        "    needle = marker('pdf_base')\n"
        "    hit = fuzzy_hit(text, needle)\n"
        "    assert hit, f'{hit} {len(needle)}'\n"
    )
    assert marker_leaks(source) == []


def test_self_marker_leaks_keep_the_fingerprint() -> None:
    source = (
        "def test_x():\n"
        "    needle = marker('pdf_base')\n"
        "    assert found, f'missing {fingerprint(needle)}'\n"
        "    record_measurement('l_03_x', {'m': fingerprint(MARKERS['pdf_base'])})\n"
    )
    assert marker_leaks(source) == []
    # The module parses as Python, so the gate reads the real tree, not a text pattern.
    ast.parse(MODULE.read_text(encoding="utf-8"))
    assert len(fingerprint("x")) == 16
