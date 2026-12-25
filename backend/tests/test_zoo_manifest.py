"""The contract of the leak zoo: the closed class table, the manifest check and the binary rules.

Three gates, each with a positive control, because a search that finds nothing
proves nothing on its own:

    the class table   ci/zoo/classes.json is closed (30 entries, 27 class keys
                      for 23 leak classes plus 3 counterparts), every marker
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

import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests import zoo_markers
from tests.conftest import REPO_ROOT, ci_module, repo_text
from tests.zoo_markers import CANARY, classes, fingerprint, marker

ZOO = REPO_ROOT / "ci" / "zoo"
CLASSES_JSON = ZOO / "classes.json"
CHECK_MANIFEST = ZOO / "check_manifest.py"
ZOO_FILES = ZOO / "files"
GITATTRIBUTES = REPO_ROOT / ".gitattributes"
ROADMAP = REPO_ROOT / ".planning" / "ROADMAP.md"

# Which producer plan writes which fragment: no two plans of one wave write the same file.
# Plan 04-13 writes into the Acrobat fragment and no longer into the one of stage A: owner
# decision D-04-02 replaced JSignPdf by the Acrobat hand round, so its two classes are frozen
# files with a hash, and a fragment of stage A carries none.
FRAGMENTS = {
    "stage_a": frozenset({"04-10"}),
    "stage_b": frozenset({"04-11"}),
    "mrc": frozenset({"04-14"}),
    # The real fragment also carries pdf_named_dests of plan 04-11 since 23.12.2026; the plans of
    # this map stay disjoint, because complete_zoo() writes every entry exactly once.
    "acrobat": frozenset({"04-15", "04-13"}),
}
# The two classes plan 04-13 delivers, and all it owns in the table: the rest of that plan is
# the measuring side, which is code and carries no entry.
SIGNATURE_ROUND_KEYS = ("pdf_signature", "pdf_incremental")

# The 30 keys of the closed table, in the order of plan 04-02 plus the catalog destinations
# of quick 261223-kxs behind their sibling, and nothing else.
EXPECTED_KEYS = (
    "pdf_structtree",
    "pdf_actualtext",
    "pdf_page_labels",
    "pdf_named_dests",
    "pdf_catalog_dests",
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
# 23 leak classes on 27 class keys plus 3 counterparts (the count of plan 04-02
# plus Z21 of quick 261223-kxs).
LEAK_CLASSES = 23
CLASS_KEYS = 27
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
# JSignPdf stood here until 22.12.2026. Owner decision D-04-02 replaced it by Acrobat, it was
# never fetched, and since the signature round no entry of the table names it any more; the
# test below holds both sets against the table in both directions, so it cannot come back
# unnoticed and no other name can linger here without an entry.
TOOLS = frozenset({"Microsoft Word", "LibreOffice", "LibreOffice und Tesseract", "qpdf", "Adobe Acrobat"})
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
STRUCTURE_TARGETS = frozenset({"struct_alt", "struct_text", "page_labels", "names_dests", "outlines"})
# How phase 5 puts a marker back in (pattern 8 of the research): always a foreign step.
MUTATIONS = {
    "zip_member_replace": {"members"},
    "odf_member_replace": {"members"},
    "pdf_stream_insert": set(),
    "pdf_structure_insert": {"target"},
    "pdf_revision_append": set(),
    "image_layer_insert": set(),
}
MUTATION_TOOLS = frozenset({"ZIP-Ersetzung", "qpdf", "Adobe Acrobat", "LibreOffice und Tesseract"})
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


def test_the_tool_sets_are_exactly_the_tools_the_table_names() -> None:
    # Measured on 22.12.2026 after the signature round: five building tools and four ways to put
    # a value back. A set that is wider than the table would let a tool nobody uses pass.
    used = {item["tool"] for item in classes().values()}
    remade = {item["mutation"]["tool"] for item in classes().values() if item["mutation"] is not None}

    assert used == TOOLS
    assert remade == MUTATION_TOOLS


def test_stage_b_is_exactly_what_a_windows_round_produces() -> None:
    # Stage B is built once by hand on Windows: with Word in plan 04-11, with Acrobat in plan
    # 04-15, and with the same Acrobat for the two classes of plan 04-13, which owner decision
    # D-04-02 took away from JSignPdf. Everything else is rebuilt in CI. A new stage B entry
    # anywhere else would be a frozen file nobody can rebuild, so the two belong together.
    table = classes()
    hand_round = {key for key, item in table.items() if item["plan"] in {"04-11", "04-15"}} | set(SIGNATURE_ROUND_KEYS)
    of_plan_13 = sorted(key for key, item in table.items() if item["plan"] == "04-13")
    by_acrobat = sorted(key for key in SIGNATURE_ROUND_KEYS if table[key]["tool"] == "Adobe Acrobat")

    for key, item in table.items():
        assert (item["stage"] == "B") == (key in hand_round), (
            f"{key} is stage {item['stage']} under plan {item['plan']}"
        )
    # The plan of an entry says who delivers it, and that did not change with the tool.
    assert of_plan_13 == sorted(SIGNATURE_ROUND_KEYS)
    assert by_acrobat == sorted(SIGNATURE_ROUND_KEYS)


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


# -- the manifest check ----------------------------------------------------------------------


def checker() -> Any:
    """ci/zoo/check_manifest.py as a module."""
    return ci_module("zoo/check_manifest")


def zoo_dir(tmp_path: Path) -> Path:
    """A zoo directory with the real class table and an empty file folder."""
    target = tmp_path / "zoo"
    (target / "files").mkdir(parents=True)
    shutil.copyfile(CLASSES_JSON, target / "classes.json")
    return target


def manifest_entry(key: str, target: Path) -> dict[str, Any]:
    """A manifest entry that says the truth about its key, with its file written for stage B."""
    item = entry(key)
    record: dict[str, Any] = {
        "key": key,
        "file": f"files/{key}.{item['format']}",
        "sha256": None,
        "bytes": None,
        "markers": dict(item["markers"]),
        "proof": [dict(channel) for channel in item["proof"]],
        "origin": {
            "stage": item["stage"],
            "tool": item["tool"],
            "version": "test-build",
            "os": "test-os",
            "built": "2026-12-18",
            "recipe": f"recipes/{key}.md",
        },
        "licence": "selbst verfasst, AGPL-3.0-or-later wie das Repo",
        "personal_data": "none",
        "normalise": item["normalise"],
    }
    if item["stage"] == "A":
        record["rebuilt_each_run"] = True
    else:
        blob = f"zoo proof file for {key}".encode()
        (target / record["file"]).write_bytes(blob)
        record["sha256"] = hashlib.sha256(blob).hexdigest()
        record["bytes"] = len(blob)
    return record


def write_fragment(target: Path, name: str, entries: list[dict[str, Any]]) -> Path:
    """One manifest fragment in the shape the producer plans write it."""
    path = target / f"manifest.{name}.json"
    path.write_text(json.dumps({"entries": entries}, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def complete_zoo(tmp_path: Path) -> Path:
    """Every entry of the table, spread over the four fragments of the producer plans."""
    target = zoo_dir(tmp_path)
    for name, plans in FRAGMENTS.items():
        write_fragment(target, name, [manifest_entry(key, target) for key in classes() if entry(key)["plan"] in plans])
    return target


def run(target: Path, *flags: str) -> tuple[int, str, str]:
    """The checker on a directory; the code, what it printed and what it reported."""
    streams: dict[str, io.StringIO] = {"out": io.StringIO(), "err": io.StringIO()}
    with (
        contextlib.redirect_stdout(streams["out"]),
        contextlib.redirect_stderr(streams["err"]),
    ):
        code = checker().main([str(target), *flags])
    return code, streams["out"].getvalue(), streams["err"].getvalue()


def test_a_complete_zoo_passes_in_both_modes(tmp_path: Path) -> None:
    target = complete_zoo(tmp_path)

    code, out, err = run(target)
    assert (code, err) == (0, "")
    assert str(ENTRIES) in out

    code, out, err = run(target, "--strict")
    assert (code, err) == (0, ""), err
    assert str(ENTRIES) in out


def write_findings(target: Path, items: list[dict[str, Any]]) -> Path:
    """The list of named open findings in the shape ci/zoo/open_findings.json has."""
    path = target / "open_findings.json"
    path.write_text(json.dumps({"note": ["test"], "entries": items}, indent=1), encoding="utf-8")
    return path


def a_finding(key: str, channel: str, slots: list[str]) -> dict[str, Any]:
    return {
        "key": key,
        "channel": channel,
        "slots": slots,
        "measured": "2026-12-22",
        "measured_on": "a test",
        "reason": "the channel cannot find the slot in a file of this kind",
        "proposal": "none, this is a test",
    }


def test_a_named_open_finding_is_named_with_its_channel_by_the_strict_run(tmp_path: Path) -> None:
    """Open is not one word: a class held open by a mute channel says which one and for which slots."""
    target = zoo_dir(tmp_path)
    kept = [key for key in classes() if key != "pdf_named_dests"]
    write_fragment(target, "all", [manifest_entry(key, target) for key in kept])
    write_findings(target, [a_finding("pdf_named_dests", "pdf_structure", ["dest_name"])])

    code, out, err = run(target, "--strict")
    quiet, _, quiet_err = run(target)

    assert code == 1
    assert "open=1" in out
    assert "pdf_named_dests" in err
    assert "open finding, the channel pdf_structure does not find dest_name" in err
    # Without --strict an open class is no fault, named or not.
    assert (quiet, quiet_err) == (0, "")


def test_a_class_with_an_entry_and_an_open_finding_is_a_contradiction(tmp_path: Path) -> None:
    target = complete_zoo(tmp_path)
    write_findings(target, [a_finding("pdf_named_dests", "pdf_structure", ["dest_name"])])

    code, _, err = run(target)

    assert code == 2
    assert "pdf_named_dests carries an entry" in err
    assert "one of them is wrong" in err


def test_a_finding_about_a_channel_or_a_slot_the_class_does_not_have_is_refused(tmp_path: Path) -> None:
    """A finding nobody can measure is no finding: the channel and its slots have to be the table's."""
    cases = {
        "names a channel its class does not have": a_finding("pdf_named_dests", "pdf_text_two", ["dest_name"]),
        "names slots the channel pdf_structure does not promise": a_finding("pdf_named_dests", "pdf_structure", ["x"]),
        "the key pdf_invented is not in the class table": a_finding("pdf_invented", "pdf_structure", ["dest_name"]),
        "misses the field proposal": {
            key: value
            for key, value in a_finding("pdf_named_dests", "pdf_structure", ["dest_name"]).items()
            if key != "proposal"
        },
        "names no date for measured": {
            **a_finding("pdf_named_dests", "pdf_structure", ["dest_name"]),
            "measured": "soon",
        },
    }
    for number, (complaint, item) in enumerate(cases.items()):
        target = zoo_dir(tmp_path / str(number))
        write_findings(target, [item])

        code, _, err = run(target)

        assert code == 2, complaint
        assert complaint in err, complaint

    # Positive control: the same list with a finding that is true about the table passes.
    sound = zoo_dir(tmp_path / "sound")
    write_findings(sound, [a_finding("pdf_named_dests", "pdf_structure", ["dest_name"])])
    assert run(sound)[0] == 0


def test_the_checker_and_the_channels_name_a_channel_the_same_way() -> None:
    """Two spellings of one label would let a finding name a channel no result ever carries."""
    module = ci_module("zoo/proof")
    labels = [
        (checker().channel_label(channel), module.channel_label(channel))
        for item in classes().values()
        for channel in item["proof"]
    ]

    assert labels != []
    assert [pair for pair in labels if pair[0] != pair[1]] == []
    assert ("pdf_revisions:first", "pdf_revisions:first") in labels
    assert [left for left, _ in labels if "@" in left] != [], "no channel of the table carries a resolution"


def test_the_list_of_open_findings_in_the_repository_is_sound_and_names_no_delivered_class() -> None:
    code, out, err = run(ZOO)

    assert (code, err) == (0, ""), err
    assert "findings=0" in out


def test_a_run_through_the_command_line_ends_with_the_same_code(tmp_path: Path) -> None:
    # The in-process runs above never touch sys.exit; one real call proves the exit code itself.
    done = subprocess.run(  # noqa: S603 - the interpreter of this test run on a script of this repository
        [sys.executable, "-I", str(CHECK_MANIFEST), str(complete_zoo(tmp_path)), "--strict"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert done.returncode == 0, done.stderr
    assert str(ENTRIES) in done.stdout


def test_an_empty_set_of_fragments_is_open_but_not_complete(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)

    code, out, err = run(target)
    assert (code, err) == (0, "")
    assert "0" in out

    code, _, err = run(target, "--strict")
    assert code == 1
    for key in classes():
        assert key in err, f"the strict mode is silent about the open entry {key}"
    for value in all_markers():
        assert value not in err


def test_an_unknown_key_is_refused_by_its_name(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    record = manifest_entry("neutral_pdf", target)
    record["key"] = "pdf_invented_class"
    write_fragment(target, "stage_a", [record])

    code, _, err = run(target)

    assert code == 2
    assert "pdf_invented_class" in err


def test_the_same_key_in_two_fragments_is_refused(tmp_path: Path) -> None:
    target = complete_zoo(tmp_path)
    write_fragment(target, "extra", [manifest_entry("docx_glossary", target)])

    code, _, err = run(target)

    assert code == 2
    assert "docx_glossary" in err
    assert "manifest.extra.json" in err
    assert "manifest.stage_b.json" in err


def test_a_marker_in_the_file_name_is_refused(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    record = manifest_entry("pdf_actualtext", target)
    record["file"] = f"files/{marker('pdf_actualtext', 'actual_text')}.pdf"
    write_fragment(target, "stage_a", [record])

    code, _, err = run(target)

    assert code == 2
    assert "pdf_actualtext" in err
    # The refusal names the key, never the value it refuses.
    assert marker("pdf_actualtext", "actual_text") not in err


def test_a_wrong_hash_or_size_names_the_file_and_no_marker(tmp_path: Path) -> None:
    for broken, field in (("sha256", "sha256"), ("bytes", "bytes")):
        target = zoo_dir(tmp_path / broken)
        record = manifest_entry("docx_glossary", target)
        record[field] = "0" * 64 if field == "sha256" else 1
        write_fragment(target, "stage_b", [record])

        code, _, err = run(target)

        assert code == 2
        assert "files/docx_glossary.docx" in err
        assert field in err
        for value in all_markers():
            assert value not in err


def test_a_file_of_stage_b_that_is_missing_is_refused(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    record = manifest_entry("docx_glossary", target)
    (target / record["file"]).unlink()
    write_fragment(target, "stage_b", [record])

    code, _, err = run(target)

    assert code == 2
    assert "files/docx_glossary.docx" in err


def test_stage_a_carries_no_hash_and_stage_b_carries_one(tmp_path: Path) -> None:
    # Pattern 2: stage A is rebuilt in every run, so byte equality is not asked for there.
    # The other way round a missing hash would mean a frozen file nobody can hold to anything.
    with_hash = zoo_dir(tmp_path / "a")
    record = manifest_entry("pdf_actualtext", with_hash)
    record["sha256"] = "0" * 64
    write_fragment(with_hash, "stage_a", [record])
    code, _, err = run(with_hash)
    assert code == 2
    assert "sha256" in err
    assert "pdf_actualtext" in err

    without_hash = zoo_dir(tmp_path / "b")
    record = manifest_entry("docx_glossary", without_hash)
    record["sha256"] = None
    write_fragment(without_hash, "stage_b", [record])
    code, _, err = run(without_hash)
    assert code == 2
    assert "sha256" in err
    assert "docx_glossary" in err

    rebuilt = zoo_dir(tmp_path / "c")
    record = manifest_entry("pdf_actualtext", rebuilt)
    del record["rebuilt_each_run"]
    write_fragment(rebuilt, "stage_a", [record])
    code, _, err = run(rebuilt)
    assert code == 2
    assert "rebuilt_each_run" in err


def test_a_contradiction_about_the_normalisation_is_refused(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    record = manifest_entry("pdf_signature", target)
    record["normalise"] = True
    write_fragment(target, "acrobat", [record])

    code, _, err = run(target)

    assert code == 2
    assert "normalise" in err
    assert "pdf_signature" in err


def test_a_changed_marker_table_or_proof_channel_is_refused(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    record = manifest_entry("odt_conditional_text", target)
    record["markers"].pop("condition_false")
    write_fragment(target, "stage_a", [record])
    code, _, err = run(target)
    assert code == 2
    assert "condition_false" in err
    for value in all_markers():
        assert value not in err

    other = zoo_dir(tmp_path / "proof")
    record = manifest_entry("odt_conditional_text", other)
    record["proof"] = [{"kind": "pdf_text_two", "slots": ["condition_true"]}]
    write_fragment(other, "stage_a", [record])
    code, _, err = run(other)
    assert code == 2
    assert "proof" in err


def test_a_missing_field_is_named_and_an_unknown_one_too(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    record = manifest_entry("pdf_actualtext", target)
    del record["licence"]
    record["origin"].pop("version")
    record["suspicious"] = "nothing the contract knows"
    write_fragment(target, "stage_a", [record])

    code, _, err = run(target)

    assert code == 2
    assert "licence" in err
    assert "version" in err
    assert "suspicious" in err


def test_a_fragment_that_is_no_table_at_all_is_refused_by_its_name(tmp_path: Path) -> None:
    target = zoo_dir(tmp_path)
    (target / "manifest.broken.json").write_text("[not json", encoding="utf-8")

    code, _, err = run(target)

    assert code == 2
    assert "manifest.broken.json" in err


def test_a_missing_class_table_is_refused_instead_of_assumed(tmp_path: Path) -> None:
    target = tmp_path / "empty"
    target.mkdir()

    code, _, err = run(target)

    assert code == 2
    assert "classes.json" in err


def test_the_usage_line_answers_a_wrong_call() -> None:
    streams = io.StringIO()
    with contextlib.redirect_stderr(streams):
        code = checker().main([])

    assert code == 2
    assert "usage" in streams.getvalue()


# -- the phase gate (plan 04-21) ---------------------------------------------------------------

# The entries of the REAL zoo the strict run may name as open, each with the register entry where
# the owner decides about it. Measured on 25.12.2026 in plan 04-21: exactly one, decided the same day (not accepted,
# a small follow-up plan before phase 5 writes its entry). Z07 has its file
# built, frozen and pinned (HELD_BACK_PINS in tests/test_zoo_stage_b.py), and no fragment entry.
# A key leaves this table in the same commit that writes its entry; any other open entry, and a
# finding of any kind, turns the gate red, so a gap torn open later cannot pass unnoticed (T-04-56).
OPEN_WITH_OWNER_DECISION = {"docx_cropped_image": "AR-04-08"}
GATE_REPORT = REPO_ROOT / ".planning" / "phases" / "04-testsatz-leck-zoo-und-eval-harness" / "04-GATE.md"
OPEN_LINE = re.compile(r"^open: (?P<key>[a-z0-9_]+) \(")


def strict_report(target: Path, *flags: str) -> tuple[int, str, list[str], list[str]]:
    """The strict run on a zoo: the code, the count line, the open keys and every other line."""
    code, out, err = run(target, "--strict", *flags)
    lines = err.splitlines()
    named = [found["key"] for line in lines if (found := OPEN_LINE.match(line))]
    other = [line for line in lines if not OPEN_LINE.match(line)]
    return code, out, named, other


def copy_of_the_real_zoo(tmp_path: Path) -> Path:
    """The table, the fragments and the list of findings of the repository, without the files."""
    target = tmp_path / "zoo"
    target.mkdir()
    for path in [CLASSES_JSON, ZOO / "open_findings.json", *sorted(ZOO.glob("manifest.*.json"))]:
        shutil.copyfile(path, target / path.name)
    return target


def test_the_strict_run_of_the_real_zoo_names_only_what_the_owner_holds_open() -> None:
    code, out, named, other = strict_report(ZOO)

    assert other == [], other
    assert "findings=0" in out
    assert sorted(named) == sorted(OPEN_WITH_OWNER_DECISION)
    assert f"entries={ENTRIES - len(OPEN_WITH_OWNER_DECISION)}" in out
    assert code == (1 if OPEN_WITH_OWNER_DECISION else 0)


def test_every_entry_the_gate_holds_open_is_named_in_the_gate_report_with_its_register_entry() -> None:
    text = repo_text(GATE_REPORT)

    for key, risk in OPEN_WITH_OWNER_DECISION.items():
        assert key in text, f"04-GATE.md does not name the open entry {key}"
        assert risk in text, f"04-GATE.md does not name {risk} for {key}"
    assert set(OPEN_WITH_OWNER_DECISION) <= set(classes())


def test_a_gap_torn_open_again_turns_the_phase_gate_red(tmp_path: Path) -> None:
    """Positive control: the copy answers like the real zoo, and one dropped entry is named."""
    target = copy_of_the_real_zoo(tmp_path)
    same = strict_report(target, "--files", str(ZOO))
    assert same == strict_report(ZOO)

    fragment = target / "manifest.stage_b.json"
    content = json.loads(fragment.read_text(encoding="utf-8"))
    dropped = content["entries"].pop(0)["key"]
    fragment.write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")

    code, _, named, other = strict_report(target, "--files", str(ZOO))

    assert code == 1
    assert other == []
    assert dropped in named
    assert dropped not in OPEN_WITH_OWNER_DECISION
    assert sorted(named) != sorted(OPEN_WITH_OWNER_DECISION)


# -- the binary rules ------------------------------------------------------------------------


def attribute_lines() -> list[str]:
    """The lines of .gitattributes a checkout reads, without the comments."""
    return [line.strip() for line in repo_text(GITATTRIBUTES).splitlines() if line.strip() and line[0] != "#"]


def binary_rule(name: str, lines: list[str]) -> str | None:
    """The line that makes a file of this name binary, or None if no line does."""
    suffix = Path(name).suffix
    return next((line for line in lines if line == f"*{suffix} binary"), None)


def zoo_files() -> list[Path]:
    """The proof files that are checked in already; before plan 04-11 there are none."""
    return sorted(path for path in ZOO_FILES.glob("*") if path.is_file()) if ZOO_FILES.is_dir() else []


def manifest_records() -> dict[str, dict[str, Any]]:
    """Every entry of every fragment that stands in the repository, by key."""
    records: dict[str, dict[str, Any]] = {}
    for fragment in sorted(ZOO.glob("manifest.*.json")):
        for record in json.loads(repo_text(fragment))["entries"]:
            records[record["key"]] = record
    return records


def test_the_binary_rules_stand_and_stand_after_the_text_rule() -> None:
    lines = attribute_lines()
    at_text = lines.index("* text=auto eol=lf")

    # Positive control: the search does see a rule that is there and does not see one that is not.
    assert binary_rule("logo.png", lines) == "*.png binary"
    assert binary_rule("notes.txt", lines) is None

    for suffix in (".pdf", ".docx", ".odt", ".p12"):
        rule = f"*{suffix} binary"
        assert rule in lines, f"{rule} is missing: a checkout could change a proof file"
        # Later lines win in .gitattributes, so a binary rule before the text rule would do nothing.
        assert lines.index(rule) > at_text, f"{rule} stands before the text rule and would have no effect"


def test_every_format_of_the_class_table_is_pinned_as_binary() -> None:
    lines = attribute_lines()

    for key, item in classes().items():
        name = f"example.{item['format']}"
        assert binary_rule(name, lines) is not None, f"the format of {key} is not pinned as binary"


def test_every_proof_file_that_is_checked_in_is_pinned_and_unchanged_after_the_checkout() -> None:
    lines = attribute_lines()
    records = manifest_records()
    checked = 0

    for path in zoo_files():
        assert binary_rule(path.name, lines) is not None, f"{path.name} has no binary rule"
        key = path.stem
        if key not in records or records[key]["sha256"] is None:
            continue
        # Hashed after the checkout, not taken from the manifest: that is the point of the rule.
        found, size = checker().digest_and_size(path)
        assert found == records[key]["sha256"], f"{path.name} has another sha256 than its fragment says"
        assert size == records[key]["bytes"], f"{path.name} has another size than its fragment says"
        checked += 1

    # Positive control for the comparison itself, which is vacuous while no file is checked in
    # (plan 04-11 and 04-15 bring the first ones).
    assert checked == len([path for path in zoo_files() if path.stem in records])
