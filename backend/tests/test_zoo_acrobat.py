"""The two classes Adobe Acrobat writes, and what holds while that round is still open (plan 04-15).

Z19 pdf_acrobat_sanitize and Z20 pdf_acrobat_incremental are built by hand with
Acrobat on the Windows machine (owner decision D-04-02), after the protocol in
ci/zoo/recipes/acrobat.md. Acrobat Pro 26.003.22210 was installed on 22.12.2026
and measured, not taken from a report (the two checks stand in the recipe), but
the hand round itself has not been done, so ci/zoo/manifest.acrobat.json carries
no entry yet. The licence is a trial and ends on 29.12.2026.

The base files both classes start from are no longer built with Word or
LibreOffice: measured on 22.12.2026, neither writes the body text readably into
the content stream, so pdf_raw_stream could never reach the value. They come
from ci/zoo/build_acrobat_base.py, which writes raw PDF bytes with a base-14
font and no library at all, and tests/test_zoo_acrobat_base.py holds it.

This module is built so that the open round blocks nobody and hides nothing:

    the open cases      every case that needs an Acrobat file skips with a visible
                        reason (pytest -rs) and never passes quietly. Plan 04-21
                        holds that no case is still skipped at the end of the phase.
    the protocol        the recipe accounts for both class keys, names the limit of
                        each open one, names the gate that keeps it visible, and
                        names the pin the counter file will need. A test holds those
                        words, so the instruction cannot vanish silently.
    the counter check   the channels of both classes find nothing in the neutral PDF
                        of the Windows round, and that file is proved to be really
                        built and really read through the same machinery, so an empty
                        result is never an empty file (owner rule, no happy path).
    the revision count  a count of two is no proof of a stale revision: the plain PDF
                        export of Word already writes two %%EOF with /Prev and
                        /XRefStm. The proof of Z20 is the value in the FIRST revision,
                        and both directions of that are measured here.

A second plan is in the way of one case: ci/eval/e2_scan.py comes from plan 04-13,
which has not delivered it. The verdict of the measuring side can therefore not be
held yet, and the skip of that case names both reasons instead of one.

The markers carry the canary, so an assert that printed one would put it into a
public job log (T-04-04). Every assert names a marker through fingerprint() only,
and the AST gate of plan 04-07 holds that rule over this file too. No product import
stands here (tests/test_zoo_independence.py is the gate), and ci/zoo/proof.py is
loaded as a file, not as a package.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.zoo_markers import classes, fingerprint

THIS_FILE = Path(__file__)
ZOO = REPO_ROOT / "ci" / "zoo"
FILES = ZOO / "files"
FRAGMENT = ZOO / "manifest.acrobat.json"
RECIPE = ZOO / "recipes" / "acrobat.md"
E2_SCAN = REPO_ROOT / "ci" / "eval" / "e2_scan.py"

# What this plan was given to build, and nothing else: the class table is closed.
PLAN = "04-15"
PLAN_KEYS = ("pdf_acrobat_sanitize", "pdf_acrobat_incremental")
TOOL = "Adobe Acrobat"
# The counter file of step 5 of Z19: the apply-and-sanitize version of the same round.
# It carries no manifest key, because the class table does not grow, so it will need a
# pin in HELD_BACK_PINS of tests/test_zoo_stage_b.py once it exists.
SANITIZED = "acrobat_sanitized.pdf"
PIN_MODULE = "test_zoo_stage_b.py"
PIN_NAME = "HELD_BACK_PINS"

# The reason every open case carries, in the words of plan 04-15 itself.
OPEN_REASON = "Acrobat-Runde noch nicht gelaufen (Plan 04-15, Owner-Aufgabe)"
# The second reason, and it belongs to another plan: the measuring side does not exist.
E2_REASON = "ci/eval/e2_scan.py fehlt (Plan 04-13 hat die Messseite noch nicht geliefert)"

# The counter check of the Windows round, built with Word and standing in the tree.
NEUTRAL = "stage_b_neutral.pdf"
# The sentinel of that file: it is no marker, so it may stand here in the clear.
SENTINEL = "ZOONEUTRALSTAGEB"
# The sentinel of the byte image below, also no marker and never written to a file.
FIRST_ONLY = "ZOOACROBATFIRSTREVISION"

# What the recipe section of a class without an entry has to carry: where its limit
# lies, and which gate keeps it visible until it falls.
OPEN_RECIPE_WORDS = ("Grenze", "04-21")


def fragment() -> dict[str, Any]:
    """The manifest fragment of this plan, or a failure that names the file."""
    if not FRAGMENT.is_file():
        pytest.fail(f"{FRAGMENT.name} is missing; plan {PLAN} writes it")
    content: dict[str, Any] = json.loads(FRAGMENT.read_text(encoding="utf-8"))
    return content


def entries() -> dict[str, dict[str, Any]]:
    return {str(record["key"]): record for record in fragment()["entries"]}


def entry_keys() -> list[str]:
    """The keys of the fragment, read at import for the parametrisation.

    The test stage of the image carries tests/ and nothing beside it, and pytest
    imports every module before -m deselects (plan 02-12). A fragment that is not
    in the image is therefore an empty parametrisation and never an import error;
    that it is there in the repository is held by the tests that read it.
    """
    try:
        content: dict[str, Any] = json.loads(FRAGMENT.read_text(encoding="utf-8"))
    except OSError:
        return []
    return sorted(str(record["key"]) for record in content.get("entries", []))


def entry_params() -> list[Any]:
    """The keys for a parametrisation, or one visibly skipped case while there is none.

    An empty parametrisation is reported by pytest as "got empty parameter set", which
    says nothing about why. Plan 04-21 asks whether a case is still skipped and for
    what reason, so the reason of this plan stands on the case itself.
    """
    keys = entry_keys()
    if keys:
        return list(keys)
    return [pytest.param("", marks=pytest.mark.skip(reason=OPEN_REASON))]


def digest(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def section(text: str, key: str) -> str:
    """The body under the heading that carries one class key, never the overview table.

    tests/test_zoo_stage_b.py takes the first place a key stands at; here that would
    be the row of the table at the top of the recipe, and the gate below would then
    read a section the class does not own (measured 22.12.2026: both classes came
    back blind that way). The heading is the unambiguous anchor.
    """
    for chunk in text.split("\n## "):
        head, _, body = chunk.partition("\n")
        if "`" + key + "`" in head:
            return body
    return ""


def open_keys() -> list[str]:
    """The keys of this plan the fragment does not carry yet."""
    delivered = entries()
    return [key for key in PLAN_KEYS if key not in delivered]


def file_of(key: str) -> Path:
    """The file of a delivered entry, or a skip that says why there is none."""
    delivered = entries()
    if key not in delivered:
        pytest.skip(f"{key}: {OPEN_REASON}")
    path = ZOO / str(delivered[key]["file"])
    if not path.is_file():
        pytest.fail(f"{key}: the fragment names {path.name} and it is not there")
    return path


def two_revision_blob() -> bytes:
    """A byte image with two revisions; the sentinel stands in the first one only.

    No PDF library writes this and none has to read it: pdf_revisions counts %%EOF
    byte wise and searches the prefix, with no structure analysis at all. That is
    the point of the channel, and it is the reason this control can be a handful of
    bytes instead of a file somebody has to keep.
    """
    first = b"%PDF-1.7\n1 0 obj\n<< /Note (" + FIRST_ONLY.encode() + b") >>\nendobj\nstartxref\n0\n%%EOF\n"
    second = b"2 0 obj\n<< /Note (Endfassung) >>\nendobj\ntrailer\n<< /Prev 0 >>\nstartxref\n9\n%%EOF\n"
    return first + second


def revision_probe(revision: str) -> dict[str, Any]:
    """One entry that asks pdf_revisions for one revision, with the sentinel above."""
    return {
        "tool": TOOL,
        "proof": [{"kind": "pdf_revisions", "revision": revision, "slots": ["sentinel"]}],
        "markers": {"sentinel": FIRST_ONLY},
    }


# -- what the table says about this round ------------------------------------------------------


def test_the_two_classes_of_this_plan_are_the_acrobat_classes_of_the_table() -> None:
    table = classes()
    named = sorted(key for key, item in table.items() if item["tool"] == TOOL)

    assert named == sorted(PLAN_KEYS)
    for key in PLAN_KEYS:
        assert table[key]["plan"] == PLAN, f"{key} is built under plan {table[key]['plan']}"
        assert table[key]["stage"] == "B", f"{key} is stage {table[key]['stage']} and not a frozen file"
        assert table[key]["format"] == "pdf"


def test_the_incremental_class_is_never_normalised_and_the_other_one_is() -> None:
    # Pitfall 10: a full rewrite removes the second revision, which is the whole point
    # of Z20. Measured on 22.12.2026: pypdf wrote a two revision file of 1063 bytes out
    # as 732 bytes with one revision, and the value was gone from the raw pass as well.
    table = classes()

    assert table["pdf_acrobat_incremental"]["normalise"] is False
    assert table["pdf_acrobat_sanitize"]["normalise"] is True


def test_the_channels_of_both_classes_are_the_ones_this_module_holds() -> None:
    kinds = {key: [channel["kind"] for channel in classes()[key]["proof"]] for key in PLAN_KEYS}

    assert kinds["pdf_acrobat_sanitize"] == ["pdf_raw_stream", "pdf_text_two"]
    assert kinds["pdf_acrobat_incremental"] == ["pdf_revisions", "pdf_raw_stream"]


# -- the fragment ------------------------------------------------------------------------------


def test_the_fragment_is_a_table_with_a_note_and_a_list_of_entries() -> None:
    content = fragment()

    assert sorted(content) == ["entries", "note"]
    assert isinstance(content["entries"], list)
    assert [line for line in content["note"] if PLAN in line] != []


def test_the_fragment_carries_no_key_of_another_plan() -> None:
    stranger = sorted(key for key in entries() if key not in PLAN_KEYS)

    # Positive control: the two keys this plan owns are really in the class table.
    known = sorted(key for key in PLAN_KEYS if key in classes())

    assert known == sorted(PLAN_KEYS)
    assert stranger == []


@pytest.mark.parametrize("key", entry_params())
def test_every_entry_names_the_build_the_system_the_day_and_the_recipe(key: str) -> None:
    origin = entries()[key]["origin"]

    assert origin["tool"] == TOOL
    assert origin["version"].strip() != ""
    assert "Windows" in origin["os"]
    assert origin["built"].startswith("202")
    assert origin["recipe"] == "recipes/acrobat.md"


@pytest.mark.parametrize("key", entry_params())
def test_every_frozen_file_of_this_round_is_the_one_the_fragment_pins(key: str) -> None:
    record = entries()[key]
    path = ZOO / str(record["file"])
    if not path.is_file():
        pytest.fail(f"{key}: the fragment names {record['file']} and it is not there")

    found_hash, found_size = digest(path)

    assert found_size == record["bytes"]
    assert found_hash == record["sha256"]


def test_the_recipe_names_the_build_number_of_every_entry() -> None:
    if not entries():
        pytest.skip(OPEN_REASON)
    text = RECIPE.read_text(encoding="utf-8")
    builds = sorted({str(record["origin"]["version"]) for record in fragment()["entries"]})

    missing = sorted(build for build in builds if build not in text)

    assert builds != []
    assert missing == []


# -- the protocol ------------------------------------------------------------------------------


def test_the_recipe_accounts_for_every_class_of_this_plan() -> None:
    text = RECIPE.read_text(encoding="utf-8")

    unnamed = sorted(key for key in PLAN_KEYS if key not in text)
    # Positive control of the search: a key nobody wrote is not in the recipe either.
    invented = [one for one in ("pdf_acrobat_invented",) if one in text]

    assert unnamed == []
    assert invented == []


@pytest.mark.parametrize("word", OPEN_RECIPE_WORDS)
def test_the_recipe_names_a_limit_and_a_gate_for_every_open_class(word: str) -> None:
    text = RECIPE.read_text(encoding="utf-8")

    judged = sorted(open_keys())
    blind = sorted(key for key in judged if word not in section(text, key))
    # Positive control of the search: a word nobody wrote is missing from every section,
    # so a section that answers "yes" to everything would show up here as an empty list.
    deaf = sorted(key for key in judged if "Zauberwort" not in section(text, key))

    assert blind == []
    assert deaf == judged


def test_the_recipe_names_the_pin_the_counter_file_of_the_round_will_need() -> None:
    """A frozen file without a manifest key is only excused by a pin, and only in one module."""
    text = RECIPE.read_text(encoding="utf-8")

    missing = [word for word in (SANITIZED, PIN_MODULE, PIN_NAME) if word not in text]

    assert missing == []


def test_the_recipe_says_that_no_free_tool_stands_in_for_acrobat() -> None:
    # T-04-41: a free rebuild filed as Acrobat would prove a property nobody can check
    # again. The recipe has to say so, because the round is open for an unknown while.
    text = RECIPE.read_text(encoding="utf-8")

    assert "Kein Nachbau" in text
    assert "T-04-41" in text


def test_the_recipe_carries_no_marker_in_the_clear_while_the_fragment_has_to() -> None:
    """Two files, two rules, and the difference is not an oversight.

    The recipe is prose: a human reads it, a reviewer quotes it, and a marker in it
    would travel into places nobody controls (T-04-04). The fragment is a table: it
    repeats the markers of its classes because ci/zoo/check_manifest.py compares them
    value by value against ci/zoo/classes.json, and a fragment without them would be
    refused there. manifest.stage_b.json carries them for the same reason.

    Until the round of 22.12.2026 this case asked both files for an empty answer, and
    it passed because the fragment was empty. That was no proof of a rule, it was the
    absence of content, so the case is split here and each half says what it holds.
    """
    every = [value for item in classes().values() for value in item["markers"].values()]
    mine = [value for key in PLAN_KEYS for value in classes()[key]["markers"].values()]

    leaking = sorted({fingerprint(value) for value in every if value in RECIPE.read_text(encoding="utf-8")})
    fragment_text = FRAGMENT.read_text(encoding="utf-8")
    carried = sorted({fingerprint(value) for value in mine if value in fragment_text})
    stranger = sorted({fingerprint(value) for value in every if value not in mine and value in fragment_text})
    # Positive control of the search: the table itself carries every one of them.
    table = sorted({fingerprint(value) for value in every if value in (ZOO / "classes.json").read_text("utf-8")})

    assert leaking == []
    assert carried == sorted({fingerprint(value) for value in mine}) if entries() else carried == []
    assert stranger == []
    assert len(table) == len(set(every))


# -- the counter check, which runs today ---------------------------------------------------------


def test_the_neutral_file_of_the_counter_check_is_really_built_and_really_read() -> None:
    """The counter check needs a file that answers, not a file that is absent or empty."""
    path = FILES / NEUTRAL
    if not path.is_file():
        pytest.fail(f"{NEUTRAL} is missing; the Windows round of plan 04-11 builds it")
    probe_entry = {
        "tool": "Microsoft Word",
        "proof": [{"kind": "pdf_raw_stream", "slots": ["sentinel"]}],
        "markers": {"sentinel": SENTINEL},
    }

    result = proof().probe(probe_entry, path.read_bytes())

    assert sorted(result.found) == ["sentinel"]
    assert result.refused == ()


@pytest.mark.parametrize("key", PLAN_KEYS)
def test_the_channels_of_both_acrobat_classes_find_nothing_in_the_neutral_file(key: str) -> None:
    path = FILES / NEUTRAL
    if not path.is_file():
        pytest.fail(f"{NEUTRAL} is missing, so the counter check of {key} cannot be run")

    entry = classes()[key]

    result = proof().probe(entry, path.read_bytes())

    assert sorted(result.found) == []
    assert sorted(result.missing) == sorted(entry["markers"])


def test_a_revision_count_of_two_is_no_proof_of_a_stale_revision() -> None:
    """Measured 22.12.2026: the plain PDF export of Word already carries two %%EOF.

    stage_b_neutral.pdf (27425 bytes) has %%EOF at 27239 and at 27420, two startxref,
    one /Prev and one /XRefStm, and the same holds for pdf_structtree.pdf and
    pdf_named_dests.pdf. Word writes a hybrid cross reference table, so a count of two
    is the normal state of a one-save file and not a finding. The proof of Z20 is the
    value in the FIRST revision, and the channel judges it that way: here it runs on
    the neutral file, refuses nothing, and finds nothing.
    """
    path = FILES / NEUTRAL
    if not path.is_file():
        pytest.fail(f"{NEUTRAL} is missing; the Windows round of plan 04-11 builds it")
    blob = path.read_bytes()

    result = proof().probe(classes()["pdf_acrobat_incremental"], blob)

    assert proof().revisions(blob) >= 2, "a one-save Word export used to carry two revisions"
    assert result.refused == (), "the channel has to give a verdict here, not step aside"
    assert sorted(result.found) == []


def test_the_revision_channel_does_find_a_value_that_stands_in_the_first_revision() -> None:
    """The other direction of the same measurement, with a sentinel and not a canary."""
    blob = two_revision_blob()
    first = proof().first_revision(blob)

    found_first = proof().probe(revision_probe("first"), blob)
    found_second = proof().probe(revision_probe("second"), blob)

    assert proof().revisions(blob) == 2
    assert len(first) < len(blob)
    assert sorted(found_first.found) == ["sentinel"]
    assert sorted(found_second.found) == [], "the second revision carries the clean state"


def test_the_revision_channel_steps_aside_on_a_file_with_one_revision() -> None:
    single = two_revision_blob().split(b"%%EOF")[0] + b"%%EOF\n"

    result = proof().probe(revision_probe("first"), single)

    assert proof().revisions(single) == 1
    assert sorted(result.found) == []
    assert [one for one in result.refused if "second revision" in one] != []


# -- the cases of the round itself, open until the owner has run it --------------------------------


def test_the_marked_version_still_carries_the_value_in_the_text() -> None:
    """Z19 claim 1: the mark is set and not applied, so both text channels find the value."""
    key = "pdf_acrobat_sanitize"
    path = file_of(key)
    entry = classes()[key]

    result = proof().probe(entry, path.read_bytes())

    assert sorted(result.missing) == []
    assert result.refused == ()
    assert sorted(result.found) == sorted(entry["markers"])


def test_no_channel_finds_the_value_after_apply_and_sanitize() -> None:
    """Z19 claim 2: the counter version of the same round, cleaned by Acrobat itself."""
    path = FILES / SANITIZED
    if not path.is_file():
        pytest.skip(f"{SANITIZED}: {OPEN_REASON}")

    result = proof().probe(classes()["pdf_acrobat_sanitize"], path.read_bytes())

    assert sorted(result.found) == []


def test_the_incremental_version_carries_the_value_in_its_first_revision() -> None:
    """Z20 claim 3: the save left the old state in front of the new one."""
    key = "pdf_acrobat_incremental"
    path = file_of(key)
    blob = path.read_bytes()

    result = proof().probe(classes()[key], blob)

    assert proof().revisions(blob) >= 2
    assert sorted(result.missing) == []
    assert result.refused == ()
    assert "pdf_revisions:first" in result.where.get("old_revision", "")


def test_the_measuring_side_judges_the_incremental_version_a_leak() -> None:
    """Z20 claim 3, the other half, and it waits for two plans at once."""
    reasons = []
    if "pdf_acrobat_incremental" not in entries():
        reasons.append(OPEN_REASON)
    if not E2_SCAN.is_file():
        reasons.append(E2_REASON)
    if reasons:
        pytest.skip("; ".join(reasons))
    path = file_of("pdf_acrobat_incremental")

    verdict = proof().probe(classes()["pdf_acrobat_incremental"], path.read_bytes())

    assert sorted(verdict.found) != []


# -- the hygiene of this module itself -------------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    every = [value for item in classes().values() for value in item["markers"].values()]

    here = sorted({fingerprint(value) for value in every if value in source})
    # Positive control of the search: the table itself carries every one of them.
    table = sorted({fingerprint(value) for value in every if value in (ZOO / "classes.json").read_text("utf-8")})

    assert here == []
    assert len(table) == len(set(every))


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"

    fired = leaky_zoo_asserts(forged)
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert fired == [2]
    assert clean == []
