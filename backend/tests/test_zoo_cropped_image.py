"""Z07 docx_cropped_image shows its class without any reading engine (plan 04-37).

The class of Z07 is "the canary stands in the cut away margin of the embedded
picture". Whether a file shows that is a question of geometry and not of OCR: the
stored picture word/media/image1.png carries every pixel, a:srcRect says how much of
it Word cuts away, and wp:extent says what Word really shows. This module answers the
question from the pixels and those two numbers alone, with Pillow and a hardened lxml
parser, and never through ci/zoo/proof.py or an engine (the counter check is never
made with the pattern of the thing it checks).

The file of 18.12.2026 failed that question, measured on 25.12.2026 by the planning
and again by the executor of 04-37: b="19433" put the cut line at row 338.4 of 420,
and 28.4 of the 35 rows of the marker line stood in the visible part. The producer
had taken the shown height, already scaled down to the page width, while Word counts
the crop in points of the original size. This module holds the rebuilt file to the
class: two bands of dark rows, the upper one fully shown, the marker line fully cut
away with a margin of at least MIN_MARGIN_ROWS rows.

It also holds the author fields of the package to the neutral name of the producer
rounds, because the repository is public and the entry of this class says
personal_data none. A wrong field is named by its field name and never by its value.

The positive controls run on pictures and XML drawn in memory, so each complaint is
seen to fire. No marker value stands in this module; the assert gate of the zoo holds
that rule over it.
"""

import io
import zipfile
from dataclasses import dataclass

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned
from PIL import Image, ImageDraw

from tests.conftest import CI_ROOT
from tests.test_zoo_class_proof import leaky_zoo_asserts
from tests.zoo_markers import CLASSES_JSON, classes, fingerprint

FILE = CI_ROOT / "zoo" / "files" / "docx_cropped_image.docx"
MEMBER = "word/media/image1.png"
DOCUMENT = "word/document.xml"
CORE = "docProps/core.xml"
APP = "docProps/app.xml"
# The neutral name of every producer round of the zoo (AR-04-02, plan 04-37).
NEUTRAL_AUTHOR = "Sachbearbeitung Fachbereich 3"
# A row counts as dark when one pixel of it lies under this grey value.
DARK = 128
# What separates the cut line from the top of the marker line, at the least.
MIN_MARGIN_ROWS = 20
# How far the shown aspect ratio may lie from the ratio of the cropped picture.
RATIO_TOLERANCE = 0.005
# srcRect counts in thousandths of a percent.
SRC_RECT_FULL = 100000
# The crop of the file of 18.12.2026 and the rows its two bands took, for the controls.
OLD_BOTTOM = 19433
OLD_UPPER = (50, 90)
OLD_LOWER = (310, 344)
PICTURE = (1400, 420)
# The fields of core.xml that carry a person, and the fields of app.xml that could.
NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "dc": "http://purl.org/dc/elements/1.1/",
    "cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties",
    "ep": "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties",
}
AUTHOR_FIELDS = ("dc:creator", "cp:lastModifiedBy")
APP_PERSON_FIELDS = ("ep:Company", "ep:Manager")


def _parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


def _member(name: str) -> bytes:
    with zipfile.ZipFile(FILE) as package:
        return package.read(name)


@dataclass(frozen=True)
class Crop:
    """srcRect of the one picture and the shown size of wp:extent."""

    sides: dict[str, int]
    cx: int
    cy: int


def crop_of(document_xml: bytes) -> Crop:
    """The crop and the shown extent of the only picture of the document."""
    root = etree.fromstring(document_xml, _parser())
    rects = root.findall(".//a:srcRect", NS)
    extents = root.findall(".//wp:extent", NS)
    if len(rects) != 1 or len(extents) != 1:
        raise AssertionError(f"one picture expected, found {len(rects)} srcRect and {len(extents)} extent")
    sides = {name: int(value) for name, value in rects[0].attrib.items()}
    return Crop(sides, int(extents[0].get("cx", "0")), int(extents[0].get("cy", "0")))


def dark_bands(image: Image.Image) -> list[tuple[int, int]]:
    """The runs of rows that carry at least one dark pixel, first and last row of each."""
    grey = image.convert("L")
    width, height = grey.size
    data = grey.tobytes()
    bands: list[tuple[int, int]] = []
    start: int | None = None
    for row in range(height + 1):
        dark = row < height and min(data[row * width : (row + 1) * width]) < DARK
        if dark and start is None:
            start = row
        elif not dark and start is not None:
            bands.append((start, row - 1))
            start = None
    return bands


def cut_row(height: int, bottom: int) -> float:
    """The first row Word no longer shows, for a crop of bottom thousandths of a percent."""
    return height * (1 - bottom / SRC_RECT_FULL)


def geometry_problems(height: int, bands: list[tuple[int, int]], sides: dict[str, int]) -> list[str]:
    """Why a picture does not show the class "canary in the cut away margin"; empty is clean."""
    problems = [f"also cropped at {side}" for side in sorted(sides) if side != "b" and sides[side] != 0]
    if len(bands) < 2:
        return [*problems, "kein Markerband"]
    if len(bands) > 2:
        return [*problems, f"{len(bands)} bands instead of two"]
    cut = cut_row(height, sides.get("b", 0))
    upper, lower = bands
    if upper[1] + 1 > cut:
        problems.append("upper text line not fully shown")
    visible = max(0.0, min(lower[1] + 1, cut) - lower[0])
    if visible > 0:
        problems.append(f"marker band with {visible:.1f} visible rows")
    elif lower[0] - cut < MIN_MARGIN_ROWS:
        problems.append(f"margin of {lower[0] - cut:.1f} rows under {MIN_MARGIN_ROWS}")
    return problems


def ratio_gap(width: int, height: int, crop: Crop) -> float:
    """How far the shown aspect ratio lies from the ratio of the cropped picture, relative."""
    kept = 1 - (crop.sides.get("t", 0) + crop.sides.get("b", 0)) / SRC_RECT_FULL
    wide = 1 - (crop.sides.get("l", 0) + crop.sides.get("r", 0)) / SRC_RECT_FULL
    expected = (width * wide) / (height * kept)
    shown = crop.cx / crop.cy
    return abs(shown - expected) / expected


def author_problems(core_xml: bytes) -> list[str]:
    """The person fields of core.xml whose value is not the neutral name, by field name only."""
    root = etree.fromstring(core_xml, _parser())
    problems: list[str] = []
    for field in AUTHOR_FIELDS:
        found = root.findall(field, NS)
        if len(found) != 1 or (found[0].text or "") != NEUTRAL_AUTHOR:
            problems.append(field)
    return problems


def app_problems(app_xml: bytes) -> list[str]:
    """The fields of app.xml that could carry a person and carry anything but nothing."""
    root = etree.fromstring(app_xml, _parser())
    return [
        field
        for field in APP_PERSON_FIELDS
        for element in root.findall(field, NS)
        if (element.text or "").strip() not in ("", NEUTRAL_AUTHOR)
    ]


def _forged_picture(*bands: tuple[int, int]) -> Image.Image:
    image = Image.new("L", PICTURE, 255)
    canvas = ImageDraw.Draw(image)
    for first, last in bands:
        canvas.rectangle((24, first, 600, last), fill=0)
    return image


def _forged_core(creator: str, modifier: str) -> bytes:
    return (
        (
            '<cp:coreProperties xmlns:cp="{cp}" xmlns:dc="{dc}">'
            "<dc:creator>{creator}</dc:creator><cp:lastModifiedBy>{modifier}</cp:lastModifiedBy>"
            "</cp:coreProperties>"
        )
        .format(cp=NS["cp"], dc=NS["dc"], creator=creator, modifier=modifier)
        .encode()
    )


# -- the file -------------------------------------------------------------------------------


def test_the_marker_line_lies_wholly_in_the_cut_away_margin_and_the_top_line_stays_shown() -> None:
    image = Image.open(io.BytesIO(_member(MEMBER)))
    crop = crop_of(_member(DOCUMENT))

    problems = geometry_problems(image.size[1], dark_bands(image), crop.sides)

    assert problems == []


def test_word_shows_exactly_the_cropped_part_of_the_picture() -> None:
    image = Image.open(io.BytesIO(_member(MEMBER)))
    crop = crop_of(_member(DOCUMENT))

    gap = ratio_gap(image.size[0], image.size[1], crop)

    assert gap <= RATIO_TOLERANCE


def test_the_author_fields_carry_only_the_neutral_name() -> None:
    problems = author_problems(_member(CORE))

    assert problems == []


def test_the_extended_properties_carry_no_person() -> None:
    problems = app_problems(_member(APP))

    assert problems == []


# -- the positive controls ------------------------------------------------------------------


def test_a_picture_like_the_old_file_is_named_with_its_visible_marker_rows() -> None:
    image = _forged_picture(OLD_UPPER, OLD_LOWER)
    bands = dark_bands(image)

    problems = geometry_problems(PICTURE[1], bands, {"b": OLD_BOTTOM})

    assert bands == [OLD_UPPER, OLD_LOWER]
    assert len(problems) == 1
    assert problems[0].startswith("marker band with ")
    assert float(problems[0].split()[3]) > 0


def test_a_picture_without_a_lower_band_is_named_as_such() -> None:
    problems = geometry_problems(PICTURE[1], dark_bands(_forged_picture(OLD_UPPER)), {"b": 45000})

    assert problems == ["kein Markerband"]


def test_a_cut_too_close_to_the_marker_line_is_named_by_its_margin() -> None:
    # 30000 puts the cut at row 294, sixteen rows above the band: hidden, but too close.
    problems = geometry_problems(PICTURE[1], dark_bands(_forged_picture(OLD_UPPER, OLD_LOWER)), {"b": 30000})
    # And a cut through the upper line is named too.
    deep = geometry_problems(PICTURE[1], dark_bands(_forged_picture(OLD_UPPER, OLD_LOWER)), {"b": 80000})
    clean = geometry_problems(PICTURE[1], dark_bands(_forged_picture(OLD_UPPER, OLD_LOWER)), {"b": 45000})

    assert problems == ["margin of 16.0 rows under 20"]
    assert "upper text line not fully shown" in deep
    assert clean == []


def test_a_shown_size_that_does_not_fit_the_crop_is_seen() -> None:
    # The shown size of a picture cropped by 19433 against a crop of 45000: Word would show
    # another part than the one srcRect claims.
    old = Crop({"b": OLD_BOTTOM}, 5760720, 1392066)
    claimed = Crop({"b": 45000}, 5760720, 1392066)

    assert ratio_gap(*PICTURE, old) <= RATIO_TOLERANCE
    assert ratio_gap(*PICTURE, claimed) > RATIO_TOLERANCE


def test_a_foreign_author_is_named_by_its_field_and_never_by_its_value() -> None:
    foreign = "Jemand Anderes"

    both = author_problems(_forged_core(foreign, foreign))
    one = author_problems(_forged_core(NEUTRAL_AUTHOR, foreign))
    clean = author_problems(_forged_core(NEUTRAL_AUTHOR, NEUTRAL_AUTHOR))

    assert both == list(AUTHOR_FIELDS)
    assert one == ["cp:lastModifiedBy"]
    assert clean == []
    assert foreign not in " ".join(both + one)


def test_a_company_in_the_extended_properties_is_named() -> None:
    forged = (f'<Properties xmlns="{NS["ep"]}"><Company>Irgendeine Firma</Company><Manager/></Properties>').encode()

    assert app_problems(forged) == ["ep:Company"]


# -- the hygiene of this module itself ------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    with open(__file__, encoding="utf-8") as handle:
        source = handle.read()
    every = [value for entry in classes().values() for value in entry["markers"].values()]

    here = sorted({fingerprint(value) for value in every if value in source})
    table = sorted({fingerprint(value) for value in every if value in CLASSES_JSON.read_text("utf-8")})

    assert here == []
    assert len(table) == len(set(every))


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"
    with open(__file__, encoding="utf-8") as handle:
        source = handle.read()

    assert leaky_zoo_asserts(forged) == [2]
    assert leaky_zoo_asserts(source) == []
