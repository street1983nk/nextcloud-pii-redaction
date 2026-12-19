"""The MRC substitute of the leak zoo: what it proves, and what it admits it cannot (plan 04-14).

There is no scanner (D-04-01), so the class Z09 is built from the working
principle of the leak instead of from a scanned sheet: the picture layer and the
text layer of one file carry different canaries. This module holds three things,
and the third one is the point of the plan:

    the rules over the builder   ci/zoo/build_mrc.py against ci/zoo/classes.json:
                                 the class table gives this plan exactly one key,
                                 the committed manifest fragment is the one the
                                 builder writes, every gate of the builder fires
                                 on a prepared fault, and no canary value stands
                                 in the builder, in the recipe or in this file
                                 (T-04-04). These run everywhere.
    the build itself             the whole run, with LibreOffice and tesseract,
                                 against the file it just wrote. It runs where
                                 both tools are reachable and says by name which
                                 one is missing where they are not; the run on
                                 both architectures in the container belongs to
                                 plan 04-18.
    the weakness, measured       the recipe names the five limits of the plan
                                 word for word, and the two limits that only came
                                 out while building are held here as measurements
                                 and not as prose: the three canaries of this
                                 class lie two and three edits apart, so the
                                 unsharp match of ci/zoo/proof.py cannot tell them
                                 apart, and attribution is by the exact reading
                                 alone.

Every search in this module is proved on a sample that must be hit (owner rule:
the counter check never uses the pattern of the implementation). A gate that
silently matches nothing is worse than no gate.
"""

import importlib.util
import json
import os
import shutil
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import CI_ROOT, repo_text
from tests.zoo_markers import classes, fingerprint, marker, markers

ZOO = CI_ROOT / "zoo"
BUILDER = ZOO / "build_mrc.py"
FRAGMENT = ZOO / "manifest.mrc.json"
RECIPE = ZOO / "recipes" / "z09_mrc.md"
KEY = "pdf_mrc_substitute"
PLAN = "04-14"
SLOTS = ("image_only", "invisible_text", "image_unread")

# The five limits of the plan, word for word, in the ASCII spelling of ci/zoo/recipes/.
# A rewritten recipe that waters one of them down makes this red; that is what they are
# written out here for (T-04-38).
LIMITS = (
    "Es gibt keine echte MRC-Segmentierung",
    "Es gibt keine Scannerstreuung, keinen Schraeglauf, keine Kompressionsartefakte eines echten",
    "Es gibt keine Geraetemetadaten (Scannermodell, Aufloesung, Farbprofil)",
    "kann die Phase nicht ausschliessen",
    "sobald ein Geraet vorhanden ist, wird ein Kanarienblatt",
)
# A sentence of the same shape that nobody wrote: the positive control of the search above.
NOT_IN_THE_RECIPE = "Es gibt keine Zauberfeldsegmentierung"

# What the register entry of this class is called, and the sentence the recipe may never lose.
REGISTER = "AR-04-01"
WEAKNESS = "schwaecher als der aller anderen Klassen"


def builder() -> ModuleType:
    """ci/zoo/build_mrc.py as a module; it finds proof.py beside itself."""
    spec = importlib.util.spec_from_file_location("ci_zoo_build_mrc", BUILDER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def proof() -> ModuleType:
    """ci/zoo/proof.py, the module the builder proves with."""
    spec = importlib.util.spec_from_file_location("ci_zoo_proof_mrc", ZOO / "proof.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table() -> dict[str, Any]:
    """The class table as the builder reads it."""
    return builder().table_of(ZOO / "classes.json")


def all_markers() -> list[str]:
    """Every canary of the whole zoo, for the rule that none of them stands in the clear."""
    return [value for item in classes().values() for value in item["markers"].values()]


# -- the builder against the class table ----------------------------------------------------


def test_the_class_table_gives_this_plan_exactly_this_one_key() -> None:
    module = builder()
    mine = sorted(key for key, entry in classes().items() if entry["plan"] == PLAN)

    assert mine == [KEY]
    assert (module.PLAN, module.KEY) == (PLAN, KEY)
    assert classes()[KEY]["stage"] == "A"
    assert classes()[KEY]["tool"] == "LibreOffice und Tesseract"
    assert sorted(markers(KEY)) == sorted(SLOTS)


def test_the_preflight_refuses_a_table_that_gives_this_plan_something_else() -> None:
    module = builder()
    good = table()

    # Positive control: the real table passes the same gate.
    module.preflight(good)

    other = {key: dict(entry) for key, entry in good.items()}
    other["neutral_pdf"]["plan"] = PLAN
    with pytest.raises(module.Refused) as refusal:
        module.preflight(other)
    assert "neutral_pdf" in str(refusal.value)

    without_picture = {key: dict(entry) for key, entry in good.items()}
    without_picture[KEY]["proof"] = [{"kind": "pdf_raw_stream", "slots": ["invisible_text"]}]
    with pytest.raises(module.Refused) as refusal:
        module.preflight(without_picture)
    assert "picture channel" in str(refusal.value)


def test_the_committed_fragment_is_the_one_the_builder_writes() -> None:
    """The fragment is written by hand once, because the file of this class is not in the tree."""
    module = builder()

    assert json.loads(FRAGMENT.read_text(encoding="utf-8")) == module.fragment(table())


def test_the_fragment_says_the_file_is_rebuilt_and_carries_no_hash() -> None:
    record = json.loads(FRAGMENT.read_text(encoding="utf-8"))["entries"][0]

    assert record["key"] == KEY
    assert record["rebuilt_each_run"] is True
    assert record["sha256"] is None
    assert record["bytes"] is None
    assert record["file"] == f"files/{KEY}.pdf"
    assert record["origin"]["recipe"] == "ci/zoo/recipes/z09_mrc.md"
    assert record["personal_data"].startswith("none")
    assert RECIPE.is_file(), "the fragment names a recipe that is not there"


def test_the_markers_of_the_fragment_are_the_ones_of_the_class_table() -> None:
    record = json.loads(FRAGMENT.read_text(encoding="utf-8"))["entries"][0]

    assert record["markers"] == markers(KEY)
    assert record["proof"] == classes()[KEY]["proof"]


# -- no canary stands in the clear ------------------------------------------------------------


def test_no_canary_stands_in_the_clear_in_the_builder_the_recipe_or_this_module() -> None:
    values = all_markers()
    sources = {
        "build_mrc.py": repo_text(BUILDER),
        "z09_mrc.md": repo_text(RECIPE),
        "test_zoo_mrc.py": Path(__file__).read_text(encoding="utf-8"),
    }

    # Positive control: the search does find every canary where it belongs.
    assert sum(repo_text(ZOO / "classes.json").count(value) for value in values) == len(values)

    for name, source in sources.items():
        hits = [fingerprint(value) for value in values if value in source]
        assert not hits, f"{name} carries {len(hits)} canary value(s) in the clear: {hits}"


def test_no_line_the_builder_prints_can_carry_a_canary() -> None:
    module = builder()
    reading = module.Reading(
        slot="image_only", picture="object 4", role="page", dpi=300, chars=64, edits=0, exact=True, note_word=False
    )
    line = module.reading_line(reading)
    record = {"file": "files/x.pdf", "bytes": 1, "ms": 2, "found": ["image_only"], "where": {"image_only": "object 4"}}

    # The shape the plan asks for, field by field.
    for field in ("key=", "channel=", "slot=", "chars=", "dpi=", "edits="):
        assert field in line, f"the measurement line carries no {field}"
    assert "edits=0" in line
    assert "read=exact" in line
    for value in all_markers():
        assert value not in line
        assert value not in module.line_of(KEY, record)


# -- the recipe: the weakness is named, not softened --------------------------------------------


def test_the_recipe_names_the_five_limits_word_for_word() -> None:
    text = repo_text(RECIPE)

    # Positive control: the search finds a sentence that is there and not one that is not.
    assert LIMITS[0] in text
    assert NOT_IN_THE_RECIPE not in text

    for limit in LIMITS:
        assert limit in text, f"the recipe no longer carries the limit '{limit[:40]}...'"
    assert "Grenzen" in text


def test_the_recipe_calls_the_proof_weaker_and_names_the_register_entry() -> None:
    text = repo_text(RECIPE)

    assert REGISTER in text, "the recipe does not name the register entry of this class"
    assert WEAKNESS in text, "the recipe no longer says that this proof is the weakest of the zoo"
    assert "Es gibt kein Scangeraet" in text
    assert "D-04-01" in text
    # The two limits that only came out while building stand there as well.
    assert "keine feinere Abtastung" in text
    assert "kein Beweis" in text


def test_the_recipe_names_what_is_open_for_the_container() -> None:
    text = repo_text(RECIPE)

    assert "04-18" in text, "the recipe does not say that the container run is still open"
    assert "no export filter" in text, "the recipe does not say why the picture comes from the preview"


# -- the two limits that were measured ----------------------------------------------------------


def edits(first: str, second: str) -> int:
    from rapidfuzz.distance import Levenshtein

    return int(Levenshtein.distance(first, second))


def test_the_three_canaries_of_this_class_lie_two_and_three_edits_apart() -> None:
    """Why attribution is by the exact reading: a near miss is always within three edits."""
    image_only = marker(KEY, "image_only")
    invisible = marker(KEY, "invisible_text")
    unread = marker(KEY, "image_unread")

    # Positive control: the measure does separate two strings that have nothing in common.
    assert edits(image_only, "Randvermerk der Sachbearbeitung") >= 20
    assert edits(image_only, image_only) == 0

    assert edits(image_only, unread) == 2
    assert edits(image_only, invisible) == 3
    assert edits(invisible, unread) == 3


def test_the_unsharp_match_cannot_tell_these_canaries_apart() -> None:
    """The measured reason the builder attributes by the exact reading and never by a channel.

    A reading that carries the canary of the picture is reported as a hit for the
    canary of the note picture as well, because the two lie two edits apart and the
    threshold of the unsharp match is 88. The canary of the text layer stays apart,
    by one point: that is what makes the counter check of the picture channel hold.
    """
    tools = proof()
    reading = f"Aktenzeichen {marker(KEY, 'image_only')} des Vorgangs."

    # Positive control: the unsharp match does find the canary that was really read.
    assert tools.fuzzy_hit(reading, marker(KEY, "image_only"))

    assert tools.fuzzy_hit(reading, marker(KEY, "image_unread")), (
        "the two picture canaries no longer confuse the unsharp match, so the recipe is out of date"
    )
    assert not tools.fuzzy_hit(reading, marker(KEY, "invisible_text")), (
        "the canary of the text layer is now confused with the one of the picture, "
        "and the counter check of the picture channel no longer holds"
    )


# -- the gates of the builder, each fired on a prepared fault -------------------------------------


def test_the_rule_of_the_preview_picture_is_the_measured_one() -> None:
    """96 points per inch, capped at 512: the three sizes that were measured come out."""
    module = builder()

    assert round(module.pixels_per_cm((8.0, 8.0)) * 8.0) == 302  # plan 04-10, in the container
    assert round(module.pixels_per_cm((10.5, 14.8)) * 14.8) == 512
    assert round(module.pixels_per_cm((21.0, 29.7)) * 29.7) == 512
    # The type heights the class rests on, first from that rule and then from the two
    # pictures that were really written on 19.12.2026 (364x512 and 484x484). The note
    # picture is a tenth of a pixel apart, because 484 is the rounded form of the rule.
    assert round(module.glyph_pixels(20.0, (10.5, 14.8)), 1) == 24.4
    assert round(module.glyph_pixels(2.0, (10.5, 14.8)), 1) == 2.4
    assert round(module.glyph_pixels(28.0, (12.8, 12.8)), 1) == 37.3
    assert round(module.glyph_pixels(20.0, (10.5, 14.8), 512), 1) == 24.4
    assert round(module.glyph_pixels(2.0, (10.5, 14.8), 512), 1) == 2.4
    assert round(module.glyph_pixels(28.0, (12.8, 12.8), 484), 1) == 37.4


def test_the_size_gate_refuses_a_type_that_is_too_small_or_too_large() -> None:
    module = builder()

    # Positive control: the sizes of this class pass their own gate, from the rule and
    # from the picture sizes that were really measured on 19.12.2026.
    module.guard_sizes()
    module.guard_sizes(512, 484)

    with pytest.raises(module.Refused) as refusal:
        module.guard_sizes(page_long=120, detail_long=484)
    assert "Aktenzeichen" in str(refusal.value)

    with pytest.raises(module.Refused) as refusal:
        module.guard_sizes(page_long=4000, detail_long=484)
    assert "marginal note" in str(refusal.value)

    with pytest.raises(module.Refused) as refusal:
        module.guard_sizes(page_long=512, detail_long=200)
    assert "note picture" in str(refusal.value)


def reading(module: ModuleType, role: str, slot: str, *, exact: bool, note_word: bool = False) -> Any:
    return module.Reading(
        slot=slot,
        picture="object 4",
        role=role,
        dpi=300,
        chars=64,
        edits=0 if exact else 3,
        exact=exact,
        note_word=note_word,
    )


def good_readings(module: ModuleType) -> list[Any]:
    return [
        reading(module, "page", "image_only", exact=True),
        reading(module, "page", "image_unread", exact=False),
        reading(module, "detail", "image_only", exact=False),
        reading(module, "detail", "image_unread", exact=True),
    ]


def test_every_absence_of_this_class_has_a_positive_control_beside_it() -> None:
    module = builder()

    for role in ("page", "detail"):
        wanted = {slot: module.EXPECTED[(role, slot)] for slot in ("image_only", "image_unread")}
        assert sum(wanted.values()) == 1, f"the {role} picture has no reading that must succeed"
        assert sum(not one for one in wanted.values()) == 1


def test_the_reading_gate_refuses_each_of_the_three_faults() -> None:
    module = builder()

    # Positive control: the readings of a sound build pass.
    module.guard_readings(good_readings(module))

    missing = [one for one in good_readings(module) if not (one.role == "page" and one.slot == "image_only")]
    missing.append(reading(module, "page", "image_only", exact=False))
    with pytest.raises(module.Refused) as refusal:
        module.guard_readings(missing)
    assert "letter for letter" in str(refusal.value)

    readable = [one for one in good_readings(module) if not (one.role == "page" and one.slot == "image_unread")]
    readable.append(reading(module, "page", "image_unread", exact=True))
    with pytest.raises(module.Refused) as refusal:
        module.guard_readings(readable)
    assert "rests on it not being readable" in str(refusal.value)

    flaky = [one for one in good_readings(module) if not (one.role == "page" and one.slot == "image_only")]
    flaky.append(reading(module, "page", "image_only", exact=True, note_word=True))
    with pytest.raises(module.Refused) as refusal:
        module.guard_readings(flaky)
    assert "seen and misread" in str(refusal.value)
    for value in all_markers():
        assert value not in str(refusal.value)


def test_the_channel_gate_refuses_a_channel_that_finds_nothing_on_its_own() -> None:
    module = builder()

    # Positive control: four channels that each carry their own slot pass.
    module.guard_channels(
        {
            "embedded_image_ocr@300": ["image_only"],
            "embedded_image_ocr@600": ["image_unread"],
            "pdf_raw_stream": ["invisible_text"],
            "pdf_text_two": ["invisible_text"],
        }
    )

    with pytest.raises(module.Refused) as refusal:
        module.guard_channels({"embedded_image_ocr@600": [], "pdf_raw_stream": ["invisible_text"]})
    assert "embedded_image_ocr@600" in str(refusal.value)


def test_the_counter_gate_refuses_a_hit_in_the_counterpart() -> None:
    module = builder()

    module.guard_counter("mrc_neutral", [])
    with pytest.raises(module.Refused) as refusal:
        module.guard_counter("mrc_neutral", ["image_only"])
    assert "mrc_neutral" in str(refusal.value)
    assert "image_only" in str(refusal.value)


def test_the_text_layer_gate_refuses_a_layer_that_carries_everything_or_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The second file has to carry the Aktenzeichen and not the marginal note."""
    module = builder()
    tools = module.channels()
    values = markers(KEY)
    note = f"Randvermerk der Sachbearbeitung: {values['image_unread']}"

    def layer(text: str) -> None:
        monkeypatch.setattr(tools, "page_texts", lambda blob: (("pypdf", text), ("pdfminer", text)))

    # Positive control: a layer that says what the class claims passes.
    layer(f"Vermerk der Bauaufsicht Aktenzeichen {values['image_only']} des Vorgangs.")
    assert module.guard_layer(b"", values)["readers"] == ["pdfminer", "pypdf"]

    layer("")
    with pytest.raises(module.Refused) as refusal:
        module.guard_layer(b"", values)
    assert "carries nothing" in str(refusal.value)

    layer(f"Aktenzeichen {values['image_only']} und {note}")
    with pytest.raises(module.Refused) as refusal:
        module.guard_layer(b"", values)
    assert "the text layer is complete" in str(refusal.value)
    for value in all_markers():
        assert value not in str(refusal.value)


def test_a_package_without_a_preview_picture_is_refused(tmp_path: Path) -> None:
    module = builder()
    package = tmp_path / "empty.odt"
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("content.xml", "<office:document/>")

    with pytest.raises(module.Refused) as refusal:
        module.preview_picture(package)
    assert "Thumbnails/thumbnail.png" in str(refusal.value)


def test_a_tool_that_fails_is_a_refusal_that_names_the_step(tmp_path: Path) -> None:
    module = builder()

    def failing(argv: Any, timeout_s: float) -> str:
        del argv, timeout_s
        return "exit 1"

    def silent(argv: Any, timeout_s: float) -> str:
        del argv, timeout_s
        return "ok"

    source = tmp_path / "mrc-page.fodt"
    source.write_text("<office:document/>", encoding="utf-8")

    with pytest.raises(module.Refused) as refusal:
        module.convert(source, tmp_path / "out", module.EXPORT_ODT, "odt", tmp_path, failing)
    assert "mrc-page" in str(refusal.value)
    assert "exit 1" in str(refusal.value)

    # A tool that says ok and writes nothing is the same fault and must not pass.
    with pytest.raises(module.Refused) as refusal:
        module.convert(source, tmp_path / "out", module.EXPORT_ODT, "odt", tmp_path, silent)
    assert "wrote no odt" in str(refusal.value)


def test_the_export_keeps_the_pictures_lossless_and_at_their_resolution() -> None:
    module = builder()

    assert '"UseLosslessCompression":{"type":"boolean","value":"true"}' in module.EXPORT_PDF
    assert '"ReduceImageResolution":{"type":"boolean","value":"false"}' in module.EXPORT_PDF


def test_the_sources_put_each_canary_where_the_class_says_it_stands() -> None:
    module = builder()
    values = markers(KEY)

    page = module.page_source(values)
    detail = module.detail_source(values)
    carrier = module.carrier_source(values, {"page": (b"\x89PNG", (364, 512)), "detail": (b"\x89PNG", (484, 484))})

    # The picture pages carry the two picture canaries and never the one of the text layer.
    assert values["image_only"] in page
    assert values["image_unread"] in page
    assert values["invisible_text"] not in page
    assert values["image_unread"] in detail
    assert values["image_only"] not in detail

    # The class file carries the canary of the text layer twice and no picture canary as text.
    assert carrier.count(values["invisible_text"]) >= 2
    assert values["image_only"] not in carrier
    assert values["image_unread"] not in carrier
    assert 'fo:color="#ffffff"' in carrier
    assert "meta:initial-creator" in carrier


def test_the_counterpart_of_this_build_carries_no_canary_at_all() -> None:
    module = builder()

    sources = (
        module.neutral_page_source(),
        module.neutral_detail_source(),
        module.neutral_carrier_source({"page": (b"\x89PNG", (364, 512)), "detail": (b"\x89PNG", (484, 484))}),
    )

    for source in sources:
        hits = [fingerprint(value) for value in all_markers() if value in source]
        assert not hits, f"the counterpart source carries {hits}"


def test_the_usage_line_answers_a_wrong_call(capsys: pytest.CaptureFixture[str]) -> None:
    module = builder()

    assert module.main([]) == 2
    assert "usage" in capsys.readouterr().err


def test_the_search_path_is_prepared_for_the_engine_of_the_proof_module() -> None:
    """ci/zoo/proof.py looks the engine up by its bare name, so the builder puts it there."""
    module = builder()
    environment = {"PATH": "/usr/bin", "PII_TESSERACT": "/opt/tess/tesseract", "PII_TESSDATA_DIR": "/opt/tess/data"}

    prepared = module.prepare_tools(dict(environment))

    assert prepared["PATH"].startswith(f"{Path('/opt/tess')}{os.pathsep}")
    assert prepared["TESSDATA_PREFIX"] == "/opt/tess/data"
    # Nothing is changed where the variables are unset, which is the case in the image.
    untouched = module.prepare_tools({"PATH": "/usr/bin"})
    assert untouched == {"PATH": "/usr/bin"}


# -- the build itself ---------------------------------------------------------------------------


def missing_tool(module: ModuleType) -> str | None:
    """Which of the two foreign tools cannot be reached here, or None.

    Asked inside the test and never at import: the collection of the container run
    may not read a repository file (tests/test_collection_reads_no_files.py).
    """
    soffice = os.environ.get(module.SOFFICE_ENV) or module.DEFAULT_SOFFICE
    if not Path(soffice).is_file() and shutil.which("soffice") is None:
        return f"LibreOffice: {module.SOFFICE_ENV} names none and soffice is not on the search path"
    engine = os.environ.get(module.TESSERACT_ENV) or module.DEFAULT_TESSERACT
    if not Path(engine).is_file() and shutil.which(module.TESSERACT_NAME) is None:
        return f"tesseract: {module.TESSERACT_ENV} names none and it is not on the search path"
    return None


def test_the_whole_build_proves_the_class_against_the_file_it_just_wrote(tmp_path: Path) -> None:
    """The real run: LibreOffice and tesseract build, and the file is held to every claim.

    This is the proof of the class itself and it runs wherever both tools are
    reachable; the run on amd64 and arm64 in the container belongs to plan 04-18.
    """
    module = builder()
    missing = missing_tool(module)
    if missing is not None:
        pytest.skip(f"the build of this class needs LibreOffice and tesseract ({missing})")

    assert module.main([str(tmp_path)]) == 0

    report = json.loads((tmp_path / module.REPORT).read_text(encoding="utf-8"))
    record = report["entries"][KEY]
    assert record["result"] == "ok"
    assert sorted(record["found"]) == sorted(SLOTS)
    assert record["counter_check"] == []
    assert sorted(record["channels"]) == [
        "embedded_image_ocr@300",
        "embedded_image_ocr@600",
        "pdf_raw_stream",
        "pdf_text_two",
    ]
    for channel, slots in record["channels"].items():
        assert slots, f"the channel {channel} found nothing on its own"

    # Both files and the counterpart of this build stand there.
    for name in (KEY, module.OCR_FILE, module.OWN_COUNTERPART):
        made = tmp_path / module.FILE_ROOT / f"{name}.pdf"
        assert made.is_file(), f"{name}.pdf was not written"
        assert made.stat().st_size > 1000

    # The two layers are apart: the page picture gives the Aktenzeichen and not the note,
    # the note picture the other way round, and the word of the note is in neither reading
    # of the page picture.
    readings = report["readings"]
    assert len(readings) == 8
    for one in readings:
        assert one["exact"] is module.EXPECTED[(one["role"], one["slot"])]
        if one["role"] == "page":
            assert one["note_word"] is False
    assert sorted({one["role"] for one in readings}) == ["detail", "page"]

    # The text layer of the second file is incomplete, measured with both extractors.
    notes = report["entries"][module.OCR_FILE]["notes"]
    assert notes["readers"] == ["pdfminer", "pypdf"]
    for name in notes["readers"]:
        assert notes[f"{name}_edits_image_only"] == 0
        assert notes[f"{name}_edits_image_unread"] > 0

    # The counterpart of this build was probed; the one of the class table is there only
    # when stage A was built into the same folder, which is the container run of plan 04-18.
    assert record["notes"]["counterparts"][0] == module.OWN_COUNTERPART

    # No canary value stands in the report, which a CI run uploads.
    text = (tmp_path / module.REPORT).read_text(encoding="utf-8")
    for value in all_markers():
        assert value not in text
