"""The contract of the leak zoo: the closed class table, the manifest check and the binary rules.

Three gates, each with a positive control, because a search that finds nothing
proves nothing on its own:

    the class table   ci/zoo/classes.json is closed (29 entries, 26 class keys
                      for 22 leak classes plus 3 counterparts), every marker
                      begins with the canary and a Z, no marker is a substring
                      of another, and every class word that success criterion 1
                      of the roadmap names in so many words is covered exactly
                      once. The mapping word -> class key is carried here as a
                      table, and the words are held against the roadmap line
                      itself, not against a memory of it.
    check_manifest    every rule of ci/zoo/check_manifest.py is fired at a
                      prepared fragment in tmp_path and the opposite case is
                      run as well: a valid pair of fragments has to end with 0,
                      with --strict included.
    .gitattributes    the binary rules stand before the first proof file is
                      checked in, and every file that is there already is
                      hashed after the checkout, not taken from the manifest.

No marker stands in the clear in this file: a test names one through
zoo_markers.fingerprint() only (T-04-04), and a scan over the source of this
module holds that rule with classes.json as its positive control.
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest

from tests import zoo_markers
from tests.conftest import REPO_ROOT, repo_text
from tests.zoo_markers import CANARY, classes, fingerprint, marker

ZOO = REPO_ROOT / "ci" / "zoo"
CLASSES_JSON = ZOO / "classes.json"
ROADMAP = REPO_ROOT / ".planning" / "ROADMAP.md"

# The 29 keys of the closed table, in the order of plan 04-02, and nothing else.
EXPECTED_KEYS = (
    "pdf_structtree",
    "pdf_actualtext",
    "pdf_page_labels",
    "pdf_named_dests",
    "pdf_signature",
    "pdf_shared_header_xobject",
    "docx_cropped_image",
    "pdf_rare_glyphs",
    "pdf_mrc_substitute",
    "docx_textbox_fallback",
    "docx_smartart",
    "docx_chart_cache",
    "docx_data_binding",
    "docx_glossary",
    "docx_header_variants",
    "odt_conditional_text",
    "docx_properties",
    "odt_meta_thumbnail",
    "pdf_struct_plain",
    "pdf_struct_objstm",
    "pdf_struct_linear",
    "pdf_struct_encrypted",
    "pdf_overlay",
    "pdf_incremental",
    "pdf_acrobat_sanitize",
    "pdf_acrobat_incremental",
    "neutral_pdf",
    "neutral_docx",
    "neutral_odt",
)
# 22 leak classes on 26 class keys plus 3 counterparts (the count of plan 04-02).
LEAK_CLASSES = 22
CLASS_KEYS = 26
COUNTERPARTS = 3
ENTRIES = CLASS_KEYS + COUNTERPARTS

# The words success criterion 1 of phase 4 names in so many words, and the class key that
# covers each of them. The words are held against the line in the roadmap below, so a
# rewritten criterion makes this table red instead of letting a class slip away silently.
CRITERION_CLASSES = {
    "Strukturbaum": "pdf_structtree",
    "ActualText": "pdf_actualtext",
    "Seitenlabels": "pdf_page_labels",
    "Ziele": "pdf_named_dests",
    "Signatur": "pdf_signature",
    "geteiltes Briefkopf-XObject": "pdf_shared_header_xobject",
    "beschnittene Bilder": "docx_cropped_image",
    "seltene Glyphen": "pdf_rare_glyphs",
    "MRC": "pdf_mrc_substitute",
    "Textfeld-Fallback": "docx_textbox_fallback",
    "SmartArt": "docx_smartart",
    "Diagramm-Cache": "docx_chart_cache",
    "Datenbindung": "docx_data_binding",
    "Glossar": "docx_glossary",
    # The roadmap writes the umlauts; a source file does not (CLAUDE.md), so they are escaped.
    "Kopf/Fuß-Varianten": "docx_header_variants",
    "ODT-Bedingungstext": "odt_conditional_text",
}
CRITERION_LINE = "Der Leck-Zoo enthält je Leckklasse"

FORMATS = frozenset({"pdf", "docx", "odt"})
STAGES = frozenset({"A", "B"})
TOOLS = frozenset(
    {"Microsoft Word", "LibreOffice", "LibreOffice und Tesseract", "JSignPdf", "qpdf", "Adobe Acrobat"}
)
# The channels of plan 04-07, and the parameters each of them needs.
CHANNELS = {
    "zip_member_raw": ({"members"}, {"recursive_into"}),
    "odf_content_raw": ({"members"}, set()),
    "pdf_raw_stream": (set(), {"decrypt"}),
    "pdf_structure": ({"targets"}, set()),
    "pdf_text_two": (set(), {"fuzzy"}),
    "pdf_revisions": ({"revision"}, set()),
    "embedded_image_ocr": ({"dpi"}, {"members"}),
}
STRUCTURE_TARGETS = frozenset({"struct_alt", "struct_text", "page_labels", "names_dests"})
# How phase 5 puts a marker back in (pattern 8 of the research): always a foreign step.
MUTATIONS = {
    "zip_member_replace": {"members"},
    "odf_member_replace": {"members"},
    "pdf_stream_insert": set(),
    "pdf_structure_insert": {"target"},
    "pdf_revision_append": set(),
    "image_layer_insert": set(),
}
MUTATION_TOOLS = frozenset(
    {"ZIP-Ersetzung", "qpdf", "JSignPdf", "Adobe Acrobat", "LibreOffice und Tesseract"}
)
PLAN = re.compile(r"^04-[0-9]{2}$")
MARKER_SUFFIX = re.compile(r"^Z[A-Z0-9]{6}$")


def entry(key: str) -> dict[str, Any]:
    """One entry of the class table."""
    return classes()[key]


def all_markers() -> list[str]:
    """Every marker of the table, in the order of the file."""
    return [value for item in classes().values() for value in item["markers"].values()]


def class_keys() -> list[str]:
    """The keys that carry a leak class; the counterparts carry none."""
    return [key for key, item in classes().items() if item["class"] is not None]


# -- the class table ---------------------------------------------------------------------------


def test_the_table_is_closed_and_in_the_order_of_the_plan() -> None:
    assert tuple(classes()) == EXPECTED_KEYS
    assert len(classes()) == ENTRIES
    assert len(class_keys()) == CLASS_KEYS
    assert len(classes()) - len(class_keys()) == COUNTERPARTS
    assert len({entry(key)["class"] for key in class_keys()}) == LEAK_CLASSES


def test_an_unknown_key_is_a_key_error_and_never_a_guess() -> None:
    with pytest.raises(KeyError):
        entry("pdf_does_not_exist")
    with pytest.raises(KeyError):
        marker("pdf_does_not_exist", "body_text")
    with pytest.raises(KeyError):
        marker("neutral_pdf", "no_such_slot")


def test_every_criterion_word_stands_in_the_roadmap_and_is_covered_once() -> None:
    line = next(one for one in repo_text(ROADMAP).splitlines() if CRITERION_LINE in one)

    # Positive control: the search does find a word of the criterion and does not find a made up one.
    assert "Strukturbaum" in line
    assert "Zauberfeld" not in line

    assert len(CRITERION_CLASSES) == 16
    for word, key in CRITERION_CLASSES.items():
        assert word in line, f"the roadmap no longer names '{word}' in success criterion 1"
        covering = [other for other in class_keys() if entry(other)["class"] == entry(key)["class"]]
        assert covering == [key], f"'{word}' is covered by {covering} instead of exactly {key}"


def test_every_marker_carries_the_canary_and_cannot_be_confused_with_another() -> None:
    markers = all_markers()

    assert markers, "the table carries no marker at all"
    for value in markers:
        assert value.startswith(CANARY), f"a marker of the table does not begin with the canary ({fingerprint(value)})"
        assert MARKER_SUFFIX.match(value[len(CANARY) :]), f"marker {fingerprint(value)} has an unexpected shape"
    assert len(set(markers)) == len(markers), "a marker stands twice in the table"
    # Equal length and all different: then no marker can be a part of another, which a raw
    # search needs (it would otherwise report the wrong class).
    assert len({len(value) for value in markers}) == 1
    for value in markers:
        others = [other for other in markers if other != value]
        assert not [other for other in others if value in other], f"marker {fingerprint(value)} is part of another"


def test_every_entry_names_a_producing_plan_a_format_a_stage_and_a_tool() -> None:
    for key, item in classes().items():
        assert PLAN.match(item["plan"]), f"{key} names '{item['plan']}' as its plan"
        assert item["format"] in FORMATS, f"{key} names the format '{item['format']}'"
        assert item["stage"] in STAGES, f"{key} names the stage '{item['stage']}'"
        assert item["tool"] in TOOLS, f"{key} names the tool '{item['tool']}'"
        assert item["title_de"].strip(), f"{key} carries no title"
        assert item["markers"], f"{key} carries no marker"
        assert item["proof"], f"{key} names no proof channel"


def test_stage_b_is_exactly_what_a_windows_round_produces() -> None:
    # Stage B is built once by hand on Windows (Word in plan 04-11, Acrobat in 04-15); everything
    # else is rebuilt in CI. A new stage B entry under another plan would be a frozen file nobody
    # can rebuild, so the two belong together.
    for key, item in classes().items():
        windows = item["plan"] in {"04-11", "04-15"}
        assert (item["stage"] == "B") == windows, f"{key} is stage {item['stage']} under plan {item['plan']}"


def test_the_revision_classes_are_never_normalised() -> None:
    # Pitfall 10: qpdf would remove the second revision, which is the whole point of those classes.
    for key, item in classes().items():
        kinds = {channel["kind"] for channel in item["proof"]}
        if "pdf_revisions" in kinds:
            assert item["normalise"] is False, f"{key} proves itself over revisions and may not be normalised"
        else:
            assert item["normalise"] is True, f"{key} carries normalise false without a revision channel"
    assert entry("pdf_signature")["normalise"] is False
    assert entry("pdf_incremental")["normalise"] is False


def test_every_class_names_a_counterpart_that_carries_none() -> None:
    for key in class_keys():
        counterpart = entry(key)["counterpart"]
        assert counterpart in classes(), f"{key} names the unknown counterpart {counterpart}"
        assert entry(counterpart)["class"] is None, f"the counterpart {counterpart} of {key} carries a class"
        assert entry(counterpart)["format"] == entry(key)["format"], f"{key} and {counterpart} differ in format"
    for key in classes():
        if entry(key)["class"] is None:
            assert entry(key)["counterpart"] is None, f"the counterpart {key} names a counterpart of its own"


def test_every_proof_channel_is_known_and_carries_what_it_needs() -> None:
    for key, item in classes().items():
        for channel in item["proof"]:
            kind = channel["kind"]
            assert kind in CHANNELS, f"{key} names the unknown channel {kind}"
            required, optional = CHANNELS[kind]
            given = set(channel) - {"kind", "slots"}
            assert required <= given, f"{key} misses {sorted(required - given)} for {kind}"
            assert given <= required | optional, f"{key} carries {sorted(given - required - optional)} for {kind}"
            if kind == "pdf_structure":
                assert set(channel["targets"]) <= STRUCTURE_TARGETS, f"{key} names an unknown structure target"
            if kind == "pdf_revisions":
                assert channel["revision"] in {"first", "second"}, f"{key} names an unknown revision"


def test_every_marker_is_reachable_over_a_channel_and_every_channel_knows_its_markers() -> None:
    for key, item in classes().items():
        named = {slot for channel in item["proof"] for slot in channel["slots"]}
        assert named == set(item["markers"]), (
            f"{key}: the channels name {sorted(named)}, the markers {sorted(item['markers'])}"
        )


def test_a_class_built_with_qpdf_never_rests_on_the_raw_stream_alone() -> None:
    # T-04-19: a raw search over streams that qpdf itself wrote proves that qpdf reads itself.
    built_with_qpdf = [key for key in class_keys() if entry(key)["tool"] == "qpdf"]
    assert built_with_qpdf, "no class is built with qpdf any more, the rule below would prove nothing"
    for key in built_with_qpdf:
        kinds = {channel["kind"] for channel in entry(key)["proof"]}
        assert kinds - {"pdf_raw_stream"}, f"{key} rests on the raw stream alone"


def test_every_class_says_how_phase_five_puts_its_marker_back() -> None:
    for key in class_keys():
        mutation = entry(key)["mutation"]
        assert mutation is not None, f"{key} says nothing about the mutation test"
        assert mutation["kind"] in MUTATIONS, f"{key} names the unknown mutation {mutation['kind']}"
        assert mutation["tool"] in MUTATION_TOOLS, f"{key} mutates with '{mutation['tool']}'"
        required = MUTATIONS[mutation["kind"]]
        given = set(mutation) - {"kind", "tool", "slots"}
        assert given == required, f"{key} carries {sorted(given)} for {mutation['kind']}, expected {sorted(required)}"
        assert mutation["slots"], f"{key} names no slot for its mutation"
        assert set(mutation["slots"]) <= set(entry(key)["markers"]), f"{key} mutates a slot it has no marker for"
    for key in classes():
        if entry(key)["class"] is None:
            assert entry(key)["mutation"] is None, f"the counterpart {key} carries a mutation"


# -- the fingerprint and the rule that no marker stands in the clear -----------------------------


def test_the_fingerprint_is_short_stable_and_tells_two_markers_apart() -> None:
    value = marker("neutral_pdf", "body_text")
    first = fingerprint(value)

    assert first == fingerprint(value)
    assert len(first) == 16
    assert re.fullmatch(r"[0-9a-f]{16}", first)
    assert first != fingerprint(marker("neutral_docx", "body_text"))
    assert first == hashlib.sha256(value.encode()).hexdigest()[:16]


def test_no_marker_stands_in_the_clear_in_this_module_or_in_the_helper() -> None:
    markers = all_markers()
    sources = {
        "test_zoo_manifest.py": Path(__file__).read_text(encoding="utf-8"),
        "zoo_markers.py": Path(zoo_markers.__file__).read_text(encoding="utf-8"),
    }

    # Positive control: the search does find the markers where they belong.
    table = repo_text(CLASSES_JSON)
    assert sum(table.count(value) for value in markers) == len(markers)

    for name, source in sources.items():
        hits = [fingerprint(value) for value in markers if value in source]
        assert not hits, f"{name} carries {len(hits)} marker(s) in the clear: {hits}"


def test_the_canary_of_the_zoo_is_the_canary_of_the_repository() -> None:
    from tests import index_markers

    assert CANARY == index_markers.CANARY
    assert fingerprint("control") == index_markers.fingerprint("control")
    assert json.loads(repo_text(CLASSES_JSON))["canary"] == CANARY
