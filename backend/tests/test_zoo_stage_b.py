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
                    class names in ci/zoo/classes.json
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
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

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
# Both halves come out of the run of 2026-12-18 18:06, the first run after the PSObject
# wrapper of Join-Path was taken out of every COM call: one run, one Word, both files,
# which is what the recipe claims about this counter check.
NEUTRAL_PINS: dict[str, tuple[str, int]] = {
    "stage_b_neutral.docx": ("2c8e781e8d3a36d1c9b50223c0c63988269aca9b61bae984ae618d743f0596af", 13488),
    "stage_b_neutral.pdf": ("d512cd959986273b050914634f450d9d5706a6acadfd834fd2f5529ac5233389", 27425),
}
# Built, frozen and pinned, and still without a manifest entry: the proof channel of this
# class is embedded_image_ocr with deu+eng, and on the producer machine the engine stands
# outside the search path and without deu, so probe answers with missing and with a refusal
# there (measured 18.12.2026 and again 19.12.2026). In the runner it is the other way round:
# the ubuntu-24.04 image still brings no engine, but the job gates installs tesseract-ocr
# with deu and eng since 22f5357, and there the channel DOES give a verdict (measured in run
# 50449309977, where exactly this case went red for it). The reason that holds the file back
# is therefore a reason per ENVIRONMENT, not per machine, and held_back_problems() below
# judges it that way. The entry itself stays with plan 04-18, because the figures an entry
# rests on have to rest on the pinned engine of the test stage and not on the unpinned one of
# the runner; that line is drawn by the comment of 22f5357 in .github/workflows/python.yml
# itself. A file in the tree without a pin would be unproved after a checkout (T-04-32), so it
# is pinned here, where its own test says why it stands outside the fragment.
HELD_BACK_PINS: dict[str, tuple[str, int]] = {
    "docx_cropped_image.docx": ("d6f4fff5f4779116a325d580b95d6ad4a763707045783b4d4b3a9cd3262e39df", 24920),
    # The counter file of Z19, written by Acrobat in the same session and from the same
    # document as pdf_acrobat_sanitize.pdf (plan 04-15, round of 22.12.2026): the version
    # where the redaction mark was applied and the document sanitised afterwards. It
    # carries no manifest key because the class table is closed and does not grow, so the
    # corpus gate needs this pin to excuse it. What it proves stands in
    # tests/test_zoo_acrobat.py: no channel of Z19 finds the value in it any more.
    "acrobat_sanitized.pdf": ("164aa9e761cc67610f1816d951f4ff32b7a400701c3d5e7f213594f72b7f71ad", 4221),
    # Frozen, proved by one of its two channels, and without an entry since 22.12.2026: the
    # other channel cannot find a slot the class table promises it, and a class counts as
    # proved only when every channel finds every slot it names. The reason stands in
    # ci/zoo/open_findings.json and is measured on every run in tests/test_zoo_class_proof.py.
    "pdf_named_dests.pdf": ("ec71583aea938109983f9400dc6b1fc41ed7b54879426d35afd35116d8640fe4", 18166),
    "pdf_structtree.pdf": ("f21ba0be873aeb7bb65f5591463e3b0c2aec72ebcf864178a0c7cfa444588a3d", 34058),
}
# What the recipe section of a held back class has to carry: where its limit lies and which plan
# writes the entry once that limit falls. Two tests hold these words, so neither can go quietly.
HELD_BACK_RECIPE_WORDS = ("Grenze", "04-18")
# Not every pinned file is a held back CLASS. A counter file carries no class at all: it is
# the second half of a round, frozen because the class table is closed and does not grow, and
# its name is therefore no key of that table. The two cases are judged differently and are
# listed apart here, so neither can slip into the other by accident. Each counter file names
# the module that proves what it is for; a pin without such a proof is a file nobody watches.
COUNTER_PINS = {"acrobat_sanitized.pdf": "backend/tests/test_zoo_acrobat.py"}
# And not every held back class is held back by the engine. A class of the list of named open
# findings is held back by a channel that cannot find one of its slots, whatever the machine;
# the engine question below has no answer for it, and its own question is asked where the
# channels are (tests/test_zoo_class_proof.py). The names are a constant, because pytest reads
# a parametrisation at import, and a test below holds them against the list.
OPEN_FINDING_PINS = ("pdf_named_dests.pdf", "pdf_structtree.pdf")
FINDINGS = ZOO / "open_findings.json"
# What is held back by the engine of the environment, and by nothing else.
ENGINE_HELD = sorted(set(HELD_BACK_PINS) - set(COUNTER_PINS) - set(OPEN_FINDING_PINS))
# How long the language question to the engine may take before it counts as no answer at all.
LIST_LANGS_TIMEOUT_S = 30.0
# What a refusal may not claim while the engine does stand in the search path.
ENGINE_ABSENT_CLAIM = "is not available"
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
# carries 829194 bytes, 829 kB of the 2 MB.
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

    assert sorted(result.missing) == []
    assert result.refused == ()
    assert sorted(result.found) == sorted(entry["markers"])


@pytest.mark.parametrize("key", entry_keys())
def test_the_channels_of_every_frozen_class_find_nothing_in_the_neutral_file(key: str) -> None:
    entry = classes()[key]
    name = NEUTRAL[str(entry["format"])]
    path = FILES / name
    if not path.is_file():
        pytest.fail(f"{name} is missing, and {key} is delivered: the counter check cannot be run")

    result = proof().probe(entry, path.read_bytes())

    assert sorted(result.found) == []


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


# -- the reason that holds a file back, measured per environment -------------------------------


def engine_state() -> tuple[str | None, frozenset[str]]:
    """The OCR engine of THIS environment, asked of the tool itself and not of our channel.

    This is the measurement from the other direction (owner rule: never counter check
    with the pattern of the implementation). ci/zoo/proof.py answers out of its own
    verdict; shutil.which and `tesseract --list-langs` answer out of the tool. Only
    that makes a refusal in an environment that CAN read stand out, instead of
    passing for a reason: the lesson of 18.12.2026 is a skipif test on a missing tool
    that slept in CI for two months.
    """
    name = str(proof().TESSERACT)
    path = shutil.which(name)
    if path is None:
        return None, frozenset()
    try:
        answer = subprocess.run(  # noqa: S603 - the path comes from shutil.which, the pattern of ci/zoo/proof.py
            [path, "--list-langs"],
            check=False,
            capture_output=True,
            text=True,
            timeout=LIST_LANGS_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return path, frozenset()
    if answer.returncode != 0:
        return path, frozenset()
    # Tesseract 5 writes the list to stdout, older builds to stderr; in both the first line is
    # the headline of the list and every line after it is one language.
    written = answer.stdout if answer.stdout.strip() else answer.stderr
    return path, frozenset(line.strip().lower() for line in written.splitlines()[1:] if line.strip())


def held_back_problems(
    entry: dict[str, Any],
    result: Any,
    *,
    delivered: bool,
    engine: str | None,
    langs: frozenset[str],
) -> list[str]:
    """Why a held back class would not be held back any more, by complaint; empty is clean.

    Two branches, told apart by the engine of the environment and not by the machine.
    Where the engine reads every language the channel asks for, a verdict is a duty
    and the class has to prove itself in full. Where it does not, a refusal is the
    reason, it has to name the engine, and it may not claim the engine is absent
    while it stands in the search path. No marker value and no found value goes into
    a complaint, only slot names and fixed words (T-04-04).
    """
    problems: list[str] = []
    if delivered:
        problems.append("entry")
    wanted = [part for part in str(proof().OCR_LANGUAGES).split("+") if part]
    spoken = [text for text in result.refused if text.strip()]
    if engine is not None and all(part in langs for part in wanted):
        if result.refused != ():
            problems.append("refused_though_the_engine_reads")
        if sorted(result.missing) != []:
            problems.append("missing")
        if sorted(result.found) != sorted(entry["markers"]):
            problems.append("found")
        return problems
    if not spoken or (engine is None and not any(str(proof().TESSERACT) in text for text in spoken)):
        problems.append("silent_refusal")
    if engine is not None and any(ENGINE_ABSENT_CLAIM in text for text in spoken):
        problems.append("engine_called_absent")
    return problems


def recipe_problems(text: str, key: str) -> list[str]:
    """The words HELD_BACK_RECIPE_WORDS the recipe section of one class does not carry."""
    section = _section(text, key)
    return [word for word in HELD_BACK_RECIPE_WORDS if word not in section]


@pytest.mark.parametrize("name", sorted(set(HELD_BACK_PINS) - set(COUNTER_PINS)))
def test_every_held_back_file_is_pinned_here_too(name: str) -> None:
    """A frozen file without a fragment entry is pinned here, or nothing holds it at all."""
    path = FILES / name
    if not path.is_file():
        pytest.fail(f"{name} is pinned in this module and not in the tree")
    wanted_hash, wanted_size = HELD_BACK_PINS[name]

    found_hash, found_size = digest(path)

    assert found_size == wanted_size
    assert found_hash == wanted_hash


@pytest.mark.parametrize("name", ENGINE_HELD)
def test_every_held_back_file_still_has_the_reason_that_holds_it_back(name: str) -> None:
    """The reason is measured on every run, per ENVIRONMENT and never remembered from a note.

    Where no engine stands in the search path the channel has to refuse and the
    refusal has to name the engine: that refusal IS the reason the file stands
    outside the fragment, and a silent no-marker is no reason at all.

    Where the engine reads there is no such reason, so the very same case does not
    fall silent but asks for MORE than before: a verdict is a duty, nothing may be
    missing, and the slots found have to be exactly the slots of the class. That is
    the whole class assurance an entry carries, only without the figures an entry
    rests on, which nobody can measure on an unpinned engine.

    Which branch holds is measured from the other direction (engine_state), so this
    case can sleep in no environment.
    """
    key = Path(name).stem
    entry = classes()[key]
    engine, langs = engine_state()

    result = proof().probe(entry, (FILES / name).read_bytes())
    problems = held_back_problems(entry, result, delivered=key in entries(), engine=engine, langs=langs)

    assert problems == [], f"{key}: {problems}"


def test_every_pinned_file_is_either_a_held_back_class_or_a_named_counter_file() -> None:
    """No third kind: a pin whose name is neither is a file that nothing watches.

    The two tests above walk the held back classes and ask the channel of each for the
    refusal that holds it back. A counter file has no class and no channel of its own, so
    that question has no answer for it; without this split it would have been asked all
    the same and the gate would have died on a KeyError instead of judging.
    """
    table = classes()

    strays = sorted(name for name in HELD_BACK_PINS if Path(name).stem not in table and name not in COUNTER_PINS)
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
    """The third kind of pin: a class of the list of named open findings.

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
    assert [name for name in ENGINE_HELD if name in OPEN_FINDING_PINS] == []


def test_the_held_back_rule_names_every_way_it_can_be_broken() -> None:
    """The positive control of that judgment, on forged results instead of the real file.

    The real file reaches exactly one of the two branches per machine, so the other
    one would never be tried. Every complaint is therefore fired on its own here. The
    forged entry carries a slot name and no value of the table (T-04-04).
    """
    made = proof().ProbeResult
    entry = {"markers": {"cropped_margin": "forged, no value of the table"}}
    absent = f"{proof().TESSERACT} is not available, so this channel gives no verdict"
    unread = f"{proof().TESSERACT} read nothing from word/media/image1.png"
    slot = frozenset({"cropped_margin"})
    refused = made(frozenset(), {}, frozenset(), slot, (absent,))
    silent = made(frozenset(), {}, frozenset(), slot, ())
    proved = made(slot, {}, frozenset(), frozenset(), ())
    blind = {"engine": None, "langs": frozenset()}
    reading = {"engine": "/usr/bin/tesseract", "langs": frozenset({"deu", "eng"})}
    half = {"engine": "/opt/tesseract", "langs": frozenset({"eng"})}

    clean_without_engine = held_back_problems(entry, refused, delivered=False, **blind)
    clean_without_language = held_back_problems(
        entry, made(frozenset(), {}, frozenset(), slot, (unread,)), delivered=False, **half
    )
    clean_while_reading = held_back_problems(entry, proved, delivered=False, **reading)
    with_an_entry = held_back_problems(entry, refused, delivered=True, **blind)
    without_a_word = held_back_problems(entry, silent, delivered=False, **blind)
    calling_it_absent = held_back_problems(entry, refused, delivered=False, **half)
    refusing_while_reading = held_back_problems(
        entry, made(slot, {}, frozenset(), frozenset(), (unread,)), delivered=False, **reading
    )
    still_missing = held_back_problems(entry, made(slot, {}, frozenset(), slot, ()), delivered=False, **reading)
    other_slots = held_back_problems(
        entry, made(frozenset({"elsewhere"}), {}, frozenset(), frozenset(), ()), delivered=False, **reading
    )

    assert clean_without_engine == []
    assert clean_without_language == []
    assert clean_while_reading == []
    assert with_an_entry == ["entry"]
    assert without_a_word == ["silent_refusal"]
    assert calling_it_absent == ["engine_called_absent"]
    assert refusing_while_reading == ["refused_though_the_engine_reads"]
    assert still_missing == ["missing"]
    assert other_slots == ["found"]


@pytest.mark.parametrize("name", ENGINE_HELD)
def test_the_recipe_of_every_held_back_class_names_its_limit_and_where_the_entry_is_due(name: str) -> None:
    """A held back class says in the recipe where its limit lies and which plan writes the entry.

    That keeps the place of the due entry written down even on the day no test goes
    red over it any more (the strong branch above only falls where an engine reads).
    """
    text = RECIPE.read_text(encoding="utf-8")
    key = Path(name).stem

    problems = recipe_problems(text, key)
    # Positive control: on a text without that section the same helper names both words.
    blind = recipe_problems(f"## nothing about {key} stands here\n", key)

    assert problems == []
    assert blind == list(HELD_BACK_RECIPE_WORDS)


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
