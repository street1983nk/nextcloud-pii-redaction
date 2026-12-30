"""The frozen stage B files of the leak zoo prove their class on every run (plan 04-11).

Stage B is what only Microsoft Word writes. Those files are built once on the
producer machine through the Word object model (ci/zoo/build_windows.ps1), frozen
in ci/zoo/files/ and pinned with sha256 in ci/zoo/manifest.stage_b.json. Byte
equality is expressly not asked for and cannot be had: Word writes other rsid
values, another docId and new timestamps on every save. The proof is this module:

    the pinning     every entry is the file it names, byte count and sha256 as
                    they stand after the checkout (T-04-32)
    the protocol    every entry names the Word build, the operating system, the
                    day and the recipe, because "built with Word" without a build
                    number is worth nothing six months later (T-04-30)
    the class       every entry proves its slots through exactly the channels its
                    class names in ci/zoo/classes.json; what a picture channel owes
                    where no engine can read is the rule of tests/zoo_engine.py
    the counter     the same channels find nothing in the neutral file of the same
                    build, and that neutral file is proved to be really built and
                    really read through the same machinery, so an empty result is
                    never an empty file (Owner rule, no happy path)

The markers carry the canary, so an assert that printed one would put it into a
public job log (T-04-04). Every assert carries a truth value on its line and names
a marker only through fingerprint(); the AST gate of plan 04-07 holds that rule
over this file too. No product import stands here (tests/test_zoo_independence.py
is the gate), and ci/zoo/proof.py is loaded as a file, not as a package.
"""

import hashlib
import io
import json
import zipfile
from collections.abc import Collection
from pathlib import Path
from typing import Any

import pytest

from tests import zoo_engine
from tests.conftest import REPO_ROOT
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.zoo_markers import classes, fingerprint

THIS_FILE = Path(__file__)
ZOO = REPO_ROOT / "ci" / "zoo"
FILES = ZOO / "files"
FRAGMENT = ZOO / "manifest.stage_b.json"
RECIPE = ZOO / "recipes" / "stage_b.md"
BUILDER = ZOO / "build_windows.ps1"

# The counter check of this stage, built in the same run, carrying no canary at all.
NEUTRAL = {"pdf": "stage_b_neutral.pdf", "docx": "stage_b_neutral.docx"}
# The sentinel of those two files: it is no marker, so it may stand here in the clear.
SENTINEL = "ZOONEUTRALSTAGEB"
# sha256 and size of the neutral files, pinned here because they carry no manifest entry:
# the keys neutral_pdf and neutral_docx belong to plan 04-10 (LibreOffice, stage A).
# Both halves come out of the run of 2026-12-26 with Word 16.0.20625.20254 (plan 04-41): one
# run, one Word, both files, which is what the recipe claims about this counter check. The
# halves of 2026-12-18 went because Word had written the name of the producer account into
# their author fields, and the owner decided on 25.12.2026 (B1) that it leaves the tree.
NEUTRAL_PINS: dict[str, tuple[str, int]] = {
    "stage_b_neutral.docx": ("f702d95b991bddf0ca67319fbc4d1259062f94cc1831fafd51ea3a110a77cbba", 13485),
    "stage_b_neutral.pdf": ("929b487cfc33f57b3e8e46c2eb05ddfd887c846b14ee63f4f89cb9c0552258b7", 27430),
}
# Frozen files without a manifest entry, pinned here because nothing else would hold them after
# a checkout (T-04-32): a counter file (COUNTER_PINS) or a class with a named open finding
# (OPEN_FINDING_PINS), and no third kind. Until 26.12.2026 the file of Z07 stood here as well,
# held back by the engine of the environment. Since plan 04-38 manifest.stage_b.json pins it,
# and tests/zoo_engine.py says what its picture channel owes where no engine can read.
HELD_BACK_PINS: dict[str, tuple[str, int]] = {
    # The counter file of Z19, written by Acrobat in the same session and from the same
    # document as pdf_acrobat_sanitize.pdf (plan 04-15, round of 22.12.2026): the version
    # where the redaction mark was applied and the document sanitised afterwards. It
    # carries no manifest key because the class table is closed and does not grow, so the
    # corpus gate needs this pin to excuse it. What it proves stands in
    # tests/test_zoo_acrobat.py: no channel of Z19 finds the value in it any more.
    "acrobat_sanitized.pdf": ("164aa9e761cc67610f1816d951f4ff32b7a400701c3d5e7f213594f72b7f71ad", 4221),
}
# Not every pinned file is a held back CLASS. A counter file carries no class at all: it is
# the second half of a round, frozen because the class table is closed and does not grow, and
# its name is therefore no key of that table. The two cases are judged differently and are
# listed apart here, so neither can slip into the other by accident. Each counter file names
# the module that proves what it is for; a pin without such a proof is a file nobody watches.
COUNTER_PINS = {"acrobat_sanitized.pdf": "backend/tests/test_zoo_acrobat.py"}
# The other kind is a class of the list of named open findings, held back by a channel that
# cannot find one of its slots, whatever the machine; its question is asked where the channels
# are (tests/test_zoo_class_proof.py). The names are a constant, and a test below holds them
# against the list.
# Empty since 23.12.2026: Z01 has its entry again, and the file of Z04 comes from Acrobat now.
OPEN_FINDING_PINS: tuple[str, ...] = ()
FINDINGS = ZOO / "open_findings.json"
# What plan 04-11 was given to build, and what became of it. A class that Word cannot
# write is named here instead of being invented; the recipe carries the measurement.
PLAN_KEYS = (
    "pdf_structtree",
    "pdf_page_labels",
    "pdf_named_dests",
    "docx_cropped_image",
    "docx_textbox_fallback",
    "docx_smartart",
    "docx_chart_cache",
    "docx_data_binding",
    "docx_glossary",
    "docx_header_variants",
    "docx_properties",
)
# The parts a class is about, where Word mirrors a value into a second part. The channel of
# such a class is content with the first part that answers, so a build that lost the value in
# the part the class is named after still passes the class proof. Measured on 26.12.2026: two
# of six builds of Z12 kept the old category name in the chart cache and carried the marker in
# the embedded workbook only (plan 04-41, recipes/stage_b.md). A "!" opens a nested package.
CHART_PART = "word/charts/chart1.xml"
WORKBOOK_PART = "word/embeddings/Microsoft_Excel_Worksheet.xlsx!xl/sharedStrings.xml"
DIAGRAM_PARTS = ("word/diagrams/data1.xml", "word/diagrams/drawing1.xml")
OWN_PARTS: dict[str, dict[str, tuple[str, ...]]] = {
    "docx_chart_cache": {"chart_xml": (CHART_PART, WORKBOOK_PART), "embedded_xlsx": (WORKBOOK_PART,)},
    "docx_data_binding": {
        "custom_xml": ("customXml/item1.xml", "word/document.xml"),
        "bound_control": ("word/document.xml",),
    },
    "docx_smartart": {"diagram_data": DIAGRAM_PARTS, "diagram_drawing": DIAGRAM_PARTS},
}
# Every file of the zoo stays under 200 kB and the whole frozen set under 2 MB.
MAX_FILE_BYTES = 200 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
# One file is over the per file limit, and its size is the condition of its class, not
# carelessness. Measured on 22.12.2026: Acrobat chooses by file size between rewriting a
# document whole and appending to it. At 6136 bytes Ctrl+S rewrote and left one revision;
# at 347130 bytes it appended, and the first revision was the complete original. Z20 is
# made of that append, so its file cannot be shrunk below a threshold nobody has measured
# without another hand round with Acrobat. The exception names this one file, so every
# other file still stands under 200 kB, and the total budget is untouched: the frozen set
# was 624 kB of the 2 MB then (owner approval 22.12.2026). Since the signed file of Z05
# came in on the same day (plan 04-13, 82607 bytes, under the limit and no exception) the
# folder carried 706533 bytes, and with the file of P2 (122661 bytes, no exception either) it
# carried 829194 bytes. With the file of Z04 from Acrobat in place of the one from Word (70781
# bytes for 18166) it carries 881809 bytes, 881 kB of the 2 MB.
OVER_BUDGET = {"files/pdf_acrobat_incremental.pdf": 400 * 1024}


def fragment() -> dict[str, Any]:
    """The manifest fragment of this plan, or a failure that names the file."""
    if not FRAGMENT.is_file():
        pytest.fail(f"{FRAGMENT.name} is missing; plan 04-11 writes it")
    content: dict[str, Any] = json.loads(FRAGMENT.read_text(encoding="utf-8"))
    return content


def entries() -> dict[str, dict[str, Any]]:
    return {record["key"]: record for record in fragment()["entries"]}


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


def digest(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


# -- the pinning ---------------------------------------------------------------------------


@pytest.mark.parametrize("key", entry_keys())
def test_every_frozen_file_is_the_one_the_fragment_pins(key: str) -> None:
    record = entries()[key]
    path = ZOO / record["file"]
    if not path.is_file():
        pytest.fail(f"{key}: the fragment names {record['file']} and it is not there")

    found_hash, found_size = digest(path)

    assert found_size == record["bytes"]
    assert found_hash == record["sha256"]


def every_frozen_size() -> dict[str, int]:
    """Byte count of every frozen file of the zoo, by the name its gate knows it under.

    Every file the corpus gate of tests/test_ci_corpus.py excuses rides along here, so a
    held back file stands under the same limit as one with an entry. Without them a
    pinned file could grow to any size and still pass both gates (checker of 2026-12-18
    on plan quick-261218-smu). The Acrobat fragment of plan 04-15 rides along for the
    same reason: its files are frozen exactly like these, the two of plan 04-15 and the
    signed file of plan 04-13.
    """
    sizes = {record["file"]: (ZOO / record["file"]).stat().st_size for record in fragment()["entries"]}
    acrobat = json.loads((ZOO / "manifest.acrobat.json").read_text(encoding="utf-8"))
    sizes.update({record["file"]: (ZOO / record["file"]).stat().st_size for record in acrobat["entries"]})
    excused = sorted({*NEUTRAL.values(), *NEUTRAL_PINS, *HELD_BACK_PINS})
    sizes.update({name: (FILES / name).stat().st_size for name in excused if (FILES / name).is_file()})
    return sizes


def test_every_frozen_file_stays_under_the_size_budget() -> None:
    sizes = every_frozen_size()

    too_big = sorted(name for name, size in sizes.items() if size > OVER_BUDGET.get(name, MAX_FILE_BYTES))

    assert too_big == []
    assert sum(sizes.values()) <= MAX_TOTAL_BYTES


def test_the_size_budget_covers_the_acrobat_round_and_its_exception_is_no_blanket() -> None:
    """A named exception is only safe while it stays named and the gate still fires."""
    sizes = every_frozen_size()

    # The Acrobat files are weighed, not forgotten.
    counted = sorted(name for name in sizes if "acrobat" in name)
    # So is every file of the Acrobat fragment whatever it is called: the signed file of
    # plan 04-13 (Z05) carries no "acrobat" in its name and would slip through the line above.
    acrobat = json.loads((ZOO / "manifest.acrobat.json").read_text(encoding="utf-8"))
    named = sorted(str(record["file"]) for record in acrobat["entries"])
    unweighed = sorted(name for name in named if name not in sizes)
    # The exception is for one file and does not lift the limit for the rest.
    others = sorted(name for name, size in sizes.items() if name not in OVER_BUDGET and size > MAX_FILE_BYTES)
    # Positive control: the gate fires on a file that passes even the raised limit.
    forged = {**sizes, "files/pdf_acrobat_incremental.pdf": 500 * 1024}
    fires = sorted(name for name, size in forged.items() if size > OVER_BUDGET.get(name, MAX_FILE_BYTES))

    assert counted == [
        "acrobat_sanitized.pdf",
        "files/pdf_acrobat_incremental.pdf",
        "files/pdf_acrobat_sanitize.pdf",
    ]
    assert others == []
    assert fires == ["files/pdf_acrobat_incremental.pdf"]
    assert "files/pdf_signature.pdf" in named
    assert unweighed == []


def test_no_file_name_of_this_stage_carries_a_marker() -> None:
    every = [value for entry in classes().values() for value in entry["markers"].values()]
    names = [record["file"] for record in fragment()["entries"]] + sorted(NEUTRAL.values())

    leaking = sorted({fingerprint(value) for value in every for name in names if value in name})
    # Positive control of the search: it finds a value that is put into such a name.
    planted = [value for value in every if value in f"files/{every[0]}.docx"]

    assert leaking == []
    assert len(planted) == 1


# -- the protocol --------------------------------------------------------------------------


@pytest.mark.parametrize("key", entry_keys())
def test_every_entry_names_the_build_the_system_the_day_and_the_recipe(key: str) -> None:
    origin = entries()[key]["origin"]

    assert origin["tool"] == "Microsoft Word"
    assert origin["version"].startswith("16.0.")
    assert "Windows" in origin["os"]
    assert origin["built"].startswith("2026-")
    assert origin["recipe"] == "recipes/stage_b.md"


def test_the_recipe_names_the_build_number_of_every_entry() -> None:
    text = RECIPE.read_text(encoding="utf-8")
    builds = sorted({record["origin"]["version"] for record in fragment()["entries"]})
    missing = sorted(build for build in builds if build not in text)

    assert builds != []
    assert missing == []


def test_the_recipe_accounts_for_every_class_of_this_plan() -> None:
    text = RECIPE.read_text(encoding="utf-8")
    source = BUILDER.read_text(encoding="utf-8")
    unnamed = sorted(key for key in PLAN_KEYS if key not in text)
    unbuilt = sorted(key for key in PLAN_KEYS if f"function {key} " not in source)

    assert unnamed == []
    assert unbuilt == []


def test_the_recipe_names_a_limit_for_every_class_the_fragment_does_not_carry() -> None:
    text = RECIPE.read_text(encoding="utf-8")
    open_keys = sorted(key for key in PLAN_KEYS if key not in entries())
    # A class without an entry has to carry a measured limit in its recipe, never silence.
    without_limit = sorted(key for key in open_keys if "Grenze" not in _section(text, key))

    assert without_limit == []


def _section(text: str, key: str) -> str:
    """The part of the recipe that belongs to one class key."""
    start = text.find("`" + key + "`")
    if start < 0:
        return ""
    end = text.find("\n## ", start)
    return text[start:] if end < 0 else text[start:end]


# -- the class and its counter check ---------------------------------------------------------


@pytest.mark.parametrize("key", entry_keys())
def test_every_frozen_class_proves_itself_through_its_own_channels(key: str) -> None:
    entry = classes()[key]
    blob = (ZOO / entries()[key]["file"]).read_bytes()

    result = proof().probe(entry, blob)
    problems = zoo_engine.judge(proof(), key, entry, result)

    assert problems == [], f"{key}: {problems}"
    # Every slot of the class was asked for: a slot no channel names would be in neither set.
    assert sorted(result.found | result.missing) == sorted(entry["markers"])


@pytest.mark.parametrize("key", entry_keys())
def test_the_channels_of_every_frozen_class_find_nothing_in_the_neutral_file(key: str) -> None:
    entry = classes()[key]
    name = NEUTRAL[str(entry["format"])]
    path = FILES / name
    if not path.is_file():
        pytest.fail(f"{name} is missing, and {key} is delivered: the counter check cannot be run")

    result = proof().probe(entry, path.read_bytes())

    assert sorted(result.found) == []


def stray_slots(key: str, blob: bytes) -> list[str]:
    """The slots of one class that do not stand in a part of OWN_PARTS, by slot and part."""
    values = classes()[key]["markers"]
    strays: list[str] = []
    for slot, parts in OWN_PARTS[key].items():
        for part in parts:
            data = blob
            for member in part.split("!"):
                with zipfile.ZipFile(io.BytesIO(data)) as package:
                    data = package.read(member) if member in package.namelist() else b""
                if not data:
                    break
            if values[slot].encode() not in data:
                strays.append(f"{slot} in {part}")
    return strays


@pytest.mark.parametrize("key", sorted(OWN_PARTS))
def test_every_slot_stands_in_each_part_its_class_is_about(key: str) -> None:
    strays = stray_slots(key, (ZOO / entries()[key]["file"]).read_bytes())

    assert strays == []


def test_a_chart_cache_that_kept_the_old_category_is_named_although_the_class_proof_passes() -> None:
    """The file the producer wrote in two of six builds on 26.12.2026, forged in memory."""
    key = "docx_chart_cache"
    entry = classes()[key]
    old = b"Kategorie 1"
    out = io.BytesIO()
    source = zipfile.ZipFile(ZOO / entries()[key]["file"])
    with source, zipfile.ZipFile(out, "w") as target:
        for name in source.namelist():
            data = source.read(name)
            if name == CHART_PART:
                data = data.replace(entry["markers"]["chart_xml"].encode(), old)
            target.writestr(name, data)

    result = proof().probe(entry, out.getvalue())

    # The channel finds the slot in the embedded workbook, so the proof alone stays green.
    assert sorted(result.missing) == []
    assert stray_slots(key, out.getvalue()) == [f"chart_xml in {CHART_PART}"]


@pytest.mark.parametrize(("fmt", "name"), sorted(NEUTRAL.items()))
def test_the_neutral_file_of_this_stage_is_really_built_and_really_read(fmt: str, name: str) -> None:
    """The counter check needs a file that answers, not a file that is absent or empty."""
    path = FILES / name
    if not path.is_file():
        pytest.fail(f"{name} is missing; build_windows.ps1 builds it in the same run")
    blob = path.read_bytes()
    spec: dict[str, Any] = (
        {"kind": "zip_member_raw", "members": ["word/document.xml"], "slots": ["sentinel"]}
        if fmt == "docx"
        else {"kind": "pdf_raw_stream", "slots": ["sentinel"]}
    )
    probe_entry = {"tool": "Microsoft Word", "proof": [spec], "markers": {"sentinel": SENTINEL}}

    result = proof().probe(probe_entry, blob)

    assert sorted(result.found) == ["sentinel"]
    assert result.refused == ()


@pytest.mark.parametrize("name", sorted(NEUTRAL_PINS))
def test_every_neutral_file_is_pinned_here_because_it_carries_no_manifest_entry(name: str) -> None:
    path = FILES / name
    if not path.is_file():
        pytest.fail(f"{name} is pinned in this module and not in the tree")
    wanted_hash, wanted_size = NEUTRAL_PINS[name]

    found_hash, found_size = digest(path)

    assert found_size == wanted_size
    assert found_hash == wanted_hash


# -- the frozen files without an entry -----------------------------------------------------------


def test_every_held_back_file_is_pinned_here_too() -> None:
    """A frozen file without a fragment entry is pinned here, or nothing holds it at all.

    One case for all of them and none per file: the table may run empty one day, and an
    empty parametrisation is a skip nobody asked for.
    """
    absent = sorted(name for name in HELD_BACK_PINS if not (FILES / name).is_file())
    changed = sorted(name for name, pin in HELD_BACK_PINS.items() if name not in absent and digest(FILES / name) != pin)

    assert absent == []
    assert changed == []


def unheld(names: Collection[str], entered: Collection[str], findings: Collection[str]) -> list[str]:
    """The frozen files nobody answers for: no entry, no named open finding, no counter pin, no neutral file.

    names are file names of ci/zoo/files/, entered the ones a fragment names, and findings
    the keys of the list of named open findings.
    """
    held = {*entered, *COUNTER_PINS, *NEUTRAL_PINS}
    return sorted(name for name in names if name not in held and Path(name).stem not in findings)


def test_no_frozen_file_lies_in_the_tree_without_an_entry_a_finding_or_a_counter_pin() -> None:
    """What the hold on Z07 leaves behind since plan 04-38: no class is held back quietly any more.

    A frozen class whose entry got lost would else be a skip in the entry test ("has not
    built it yet"), and a pin alone would even excuse it at the corpus gate.
    """
    frozen = sorted(path.name for path in FILES.iterdir() if path.is_file())
    records = [
        record
        for path in sorted(ZOO.glob("manifest.*.json"))
        for record in json.loads(path.read_text(encoding="utf-8"))["entries"]
    ]
    entered = {Path(record["file"]).name for record in records}
    findings = {item["key"] for item in json.loads(FINDINGS.read_text(encoding="utf-8"))["entries"]}
    cropped = "docx_cropped_image.docx"

    assert unheld(frozen, entered, findings) == []
    # Positive control: the entry of Z07 gone, the same file is named; a finding would answer for it.
    assert cropped in frozen
    assert unheld(frozen, entered - {cropped}, findings) == [cropped]
    assert unheld(frozen, entered - {cropped}, {*findings, "docx_cropped_image"}) == []


def test_every_pinned_file_is_either_a_held_back_class_or_a_named_counter_file() -> None:
    """No third kind: a pin whose name is neither is a file that nothing watches."""
    table = classes()

    strays = sorted(name for name in HELD_BACK_PINS if name not in COUNTER_PINS and name not in OPEN_FINDING_PINS)
    # Every counter file really is one: no class of the table carries its name.
    miscast = sorted(name for name in COUNTER_PINS if Path(name).stem in table)
    # Every counter file is pinned, really lies in the tree, and names a module that proves it.
    unpinned = sorted(name for name in COUNTER_PINS if name not in HELD_BACK_PINS)
    missing = sorted(name for name in COUNTER_PINS if not (FILES / name).is_file())
    unproven = sorted(name for name, module in COUNTER_PINS.items() if not (REPO_ROOT / module).is_file())

    assert strays == []
    assert miscast == []
    assert unpinned == []
    assert missing == []
    assert unproven == []


def test_every_class_held_open_by_a_mute_channel_is_pinned_listed_and_without_an_entry() -> None:
    """The second kind of pin: a class of the list of named open findings.

    Its file is frozen like any other, so it is pinned here and the corpus gate excuses
    it. It carries no entry, because a class with a mute channel is not proved. And the
    list is the only reason it may stand here: a pin of this kind whose class left the
    list, or a frozen class of the list without a pin, is red.
    """
    listed = json.loads(FINDINGS.read_text(encoding="utf-8"))["entries"]
    frozen = sorted(
        f"{item['key']}.{classes()[item['key']]['format']}" for item in listed if classes()[item["key"]]["stage"] == "B"
    )
    recipe = RECIPE.read_text(encoding="utf-8")

    unpinned = sorted(name for name in OPEN_FINDING_PINS if name not in HELD_BACK_PINS)
    with_entry = sorted(name for name in OPEN_FINDING_PINS if Path(name).stem in entries())
    without_limit = sorted(name for name in OPEN_FINDING_PINS if "Grenze" not in _section(recipe, Path(name).stem))
    unnamed = sorted(
        name for name in OPEN_FINDING_PINS if "open_findings.json" not in _section(recipe, Path(name).stem)
    )

    assert sorted(OPEN_FINDING_PINS) == frozen
    assert unpinned == []
    assert with_entry == []
    assert without_limit == []
    assert unnamed == []


# -- the hygiene of this module itself ---------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    every = [value for entry in classes().values() for value in entry["markers"].values()]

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


def test_the_producer_names_no_marker_and_reads_the_table_instead() -> None:
    source = BUILDER.read_text(encoding="utf-8")
    every = [value for entry in classes().values() for value in entry["markers"].values()]

    leaking = sorted({fingerprint(value) for value in every if value in source})

    assert leaking == []
    assert "Read-Markers" in source
