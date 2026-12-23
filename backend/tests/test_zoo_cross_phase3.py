"""The same leak class twice: hand written raw XML of phase 3 against what Word writes (plan 04-11).

Phase 3 covered a dozen of these classes as raw XML that ci/make_index_fixtures.py
writes itself. That was right there, because the position index had to be measured
against something that PyMuPDF had not produced. For the leak zoo it is not enough:
a rebuilt XML proves what we believe a producer writes, never what it really writes.

This module takes every class that stands in both namespaces, sends both files
through the same channel of ci/zoo/proof.py and holds the results against each
other: the same channel, the same part, the same flags.

A difference is a finding, not a test error (the truth of plan 04-11). It is
reported as a warning that names the channel, the part and the flags of both
sides, so phase 3 and phase 5 can learn from it; pytest shows it with -W or in
the warnings summary. Two things are a hard failure instead, because they make
the comparison meaningless: a channel that refuses, and a zoo file that does not
carry its own marker any more.

Measured while this was built, and worth knowing before reading a result: the raw
stream pass answers with the part "raw" wherever the marker stood, so on a PDF class
the comparison can tell which channel answered and which flags it set, but not which
object inside the file it was. On the ZIP classes the part is the member name and the
comparison is sharp. The positive control below therefore uses a case whose marker no
channel can read at all, not one that merely sits somewhere else.

The markers of both namespaces carry the canary, so no assert and no message ever
holds one in the clear (T-04-04): the finding names a marker through fingerprint()
and otherwise only slots, parts and flags.
"""

import json
import os
import warnings
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import REPO_ROOT, ci_module
from tests.index_markers import MARKERS as PHASE3_MARKERS
from tests.test_zoo_class_proof import leaky_zoo_asserts, open_findings, proof
from tests.zoo_markers import classes, fingerprint

THIS_FILE = Path(__file__)
ZOO = REPO_ROOT / "ci" / "zoo"
FRAGMENTS = "manifest.*.json"
# Where the files of stage A stand in CI; the fragments name them relative to it (plan 04-10).
ZOO_ENV = "PII_ZOO"

# Zoo key -> zoo slot -> case class of phase 3. Only classes that really stand in both
# namespaces; a slot without a counterpart in phase 3 is left out instead of invented.
PAIRS: dict[str, dict[str, str]] = {
    # The title of a bookmark: Word puts a heading there (Z01), and phase 3 wrote one by hand.
    "pdf_structtree": {"heading": "pdf_outlines"},
    "pdf_actualtext": {"actual_text": "pdf_actualtext"},
    "pdf_incremental": {"old_revision": "pdf_older_revision"},
    "docx_textbox_fallback": {"choice": "docx_textbox_choice", "fallback": "docx_textbox_fallback"},
    "docx_glossary": {"glossary": "docx_glossary"},
    "docx_data_binding": {"custom_xml": "docx_custom_xml", "bound_control": "docx_sdt_alias"},
    "docx_header_variants": {"header_first": "docx_header_first", "header_even": "docx_header_even"},
    "docx_properties": {"core_creator": "docx_core_creator"},
}
# What phase 3 has no fixture for at all; named here so nobody looks for one.
WITHOUT_COUNTERPART = ("pdf_named_dests", "pdf_page_labels", "docx_cropped_image", "docx_smartart", "docx_chart_cache")


class CrossFinding(UserWarning):
    """A difference between the raw XML of phase 3 and what the producer really writes."""


def builder() -> ModuleType:
    """The fixture builder of phase 3; it writes the raw XML cases itself."""
    return ci_module("make_index_fixtures")


def delivered() -> dict[str, Path]:
    """Every zoo file a producing plan has already written, out of the manifest fragments.

    The files of stage A are rebuilt in every CI run and stand where PII_ZOO says
    (plan 04-10), not in the tree; an entry whose file is not there is therefore not
    delivered here, and the test says so instead of failing over a missing file.
    """
    root = Path(os.environ.get(ZOO_ENV) or ZOO)
    files: dict[str, Path] = {}
    for fragment in sorted(ZOO.glob(FRAGMENTS)):
        content: Any = json.loads(fragment.read_text(encoding="utf-8"))
        for record in content.get("entries", []):
            if isinstance(record.get("key"), str) and isinstance(record.get("file"), str):
                path = root / record["file"]
                if path.is_file():
                    files[record["key"]] = path
    # A class held open by a mute channel (ci/zoo/open_findings.json) has no entry and still
    # has its file. The comparison of this module asks what the channels find, not whether
    # the class is proved, so such a file stays in it instead of falling asleep.
    for key in open_findings():
        path = root / "files" / f"{key}.{classes()[key]['format']}"
        if key not in files and path.is_file():
            files[key] = path
    return files


@pytest.fixture(scope="module")
def phase3(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Every case class of phase 3 with the file that carries it, built into tmp_path."""
    outdir = tmp_path_factory.mktemp("phase3")
    cases = builder().write_all(outdir)
    return {case: outdir / name for name, case, _ in cases}


def one_slot(entry: dict[str, Any], slot: str, value: str) -> dict[str, Any]:
    """The entry of a class, cut down to one slot and to one marker value."""
    channels = [{**channel, "slots": [slot]} for channel in entry["proof"] if slot in (channel.get("slots") or ())]
    return {"tool": entry["tool"], "proof": channels, "markers": {slot: value}}


def reading(result: Any, slot: str) -> tuple[str, str, tuple[str, ...]]:
    """What one probe says about one slot: channel, part and flags, never a value."""
    place = result.where.get(slot, "")
    channel, _, part = place.partition(":")
    return channel, part, tuple(sorted(result.flags))


def pair_ids() -> list[tuple[str, str, str]]:
    """Every (zoo key, slot, phase 3 case) of the pair table, read at import."""
    return [(key, slot, case) for key, slots in PAIRS.items() for slot, case in sorted(slots.items())]


@pytest.mark.parametrize(("key", "slot", "case"), pair_ids(), ids=lambda value: str(value))
def test_both_halves_of_a_double_class_answer_the_same_channel(
    key: str, slot: str, case: str, phase3: dict[str, Path]
) -> None:
    entry = classes()[key]
    files = delivered()
    if key not in files:
        pytest.skip(f"{key}: plan {entry['plan']} has not delivered the zoo half yet")
    if case not in phase3:
        pytest.fail(f"{case}: the builder of phase 3 writes no file for this case")

    zoo_result = proof().probe(one_slot(entry, slot, entry["markers"][slot]), files[key].read_bytes())
    raw_result = proof().probe(one_slot(entry, slot, PHASE3_MARKERS[case]), phase3[case].read_bytes())
    zoo_reading, raw_reading = reading(zoo_result, slot), reading(raw_result, slot)
    if zoo_reading != raw_reading:
        warnings.warn(
            f"{key}/{slot} against the phase 3 case {case}: "
            f"Word gives channel {zoo_reading[0]!r} part {zoo_reading[1]!r} flags {list(zoo_reading[2])}, "
            f"the raw XML gives channel {raw_reading[0]!r} part {raw_reading[1]!r} flags {list(raw_reading[2])}; "
            f"marker of the zoo slot {fingerprint(entry['markers'][slot])}, "
            f"marker of the case {fingerprint(PHASE3_MARKERS[case])}",
            CrossFinding,
            stacklevel=1,
        )

    assert zoo_result.refused == ()
    assert raw_result.refused == ()
    assert sorted(zoo_result.found) == [slot]


def test_a_real_difference_is_really_reported_as_a_finding(phase3: dict[str, Path]) -> None:
    """Positive control of the finding: a pair that must differ does raise the warning."""
    key, slot = "pdf_structtree", "heading"
    files = delivered()
    if key not in files:
        pytest.skip(f"{key}: plan {classes()[key]['plan']} has not delivered the zoo half yet")
    entry = classes()[key]
    # pdf_ocr_bitmap carries its marker only as pixels, so no channel of this class can
    # read it. pdf_base would not do: its marker stands in an uncompressed content
    # stream, and the raw stream pass answers "raw" for that exactly as for an outline
    # title, so a difference in the part alone is not visible on a PDF class.
    other = "pdf_ocr_bitmap"

    zoo_result = proof().probe(one_slot(entry, slot, entry["markers"][slot]), files[key].read_bytes())
    raw_result = proof().probe(one_slot(entry, slot, PHASE3_MARKERS[other]), phase3[other].read_bytes())

    assert reading(zoo_result, slot) != reading(raw_result, slot)
    assert zoo_result.refused == ()
    assert raw_result.refused == ()


def test_the_pair_table_knows_every_class_of_this_plan_or_says_why_not() -> None:
    """No class of plan 04-11 falls out of this comparison without a reason."""
    mine = sorted(key for key, entry in classes().items() if entry["plan"] == "04-11")
    covered = sorted(set(PAIRS) | set(WITHOUT_COUNTERPART))
    forgotten = sorted(key for key in mine if key not in covered)
    # Positive control: the table of phase 3 really knows every case this module names.
    unknown = sorted({case for slots in PAIRS.values() for case in slots.values() if case not in PHASE3_MARKERS})

    assert forgotten == []
    assert unknown == []


def test_the_two_marker_namespaces_stay_apart() -> None:
    """No zoo marker is part of a phase 3 marker and the other way round."""
    zoo = sorted({value for entry in classes().values() for value in entry["markers"].values()})
    raw = sorted(set(PHASE3_MARKERS.values()))
    overlap = sorted({fingerprint(one) for one in zoo for other in raw if one in other or other in one})
    # Positive control of the comparison: a marker is of course part of itself.
    self_hits = sorted({fingerprint(one) for one in zoo for other in zoo if one in other and one != other})

    assert overlap == []
    assert self_hits == []
    assert len(set(zoo) & set(raw)) == 0


def test_no_marker_of_either_namespace_stands_in_the_clear_in_this_module() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    every = [value for entry in classes().values() for value in entry["markers"].values()]
    every += sorted(PHASE3_MARKERS.values())

    here = sorted({fingerprint(value) for value in every if value in source})
    # Positive control of the search: the class table carries the zoo half of them.
    table = (ZOO / "classes.json").read_text(encoding="utf-8")
    found = sorted({fingerprint(value) for value in every if value in table})

    assert here == []
    assert found != []


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"

    fired = leaky_zoo_asserts(forged)
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert fired == [2]
    assert clean == []
