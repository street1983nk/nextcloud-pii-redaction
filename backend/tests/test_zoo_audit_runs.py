"""Every case of the channel audit runs somewhere, and its container half cannot fall silent.

tests/test_zoo_class_proof.py asks every channel of every class file alone (owner
approval of 22.12.2026). When that audit became a gate, its 27 cases for stage A
slept in every environment: outside the container they skipped themselves, because
the files of stage A are built in a run and never stand in the tree, and inside it
sandbox.yml selects with -m container and they did not carry the marker. A test that
is skipped everywhere is no gate. This module is the watch over that fault, and it
looks from three sides:

    where the cases run   every case of the table has exactly one place: the
                          container run for stage A, the tree for stage B, and by
                          name a class that is held back (none). Nothing is counted
                          from a list of this module; the cases come from the
                          table and the places from the gate itself.
    the forged run        the container half in a pytest process of its own, with
                          the environment sandbox.yml sets and a zoo this module
                          made: every case is selected, none is skipped, and a
                          missing file, a missing table and a missing list are
                          each a failure with its name. A different pattern from
                          the gate (no call into it, only its outcome), and the
                          only place that shows the marker hook of
                          tests/conftest.py and the selection working together.
    the way of a case     nothing the container case calls in its own module can
                          skip, and it can pass: the same case on a file that
                          carries its values is green, on one that does not, red.

What this module cannot show is the container itself: LibreOffice, qpdf and
tesseract of the image write and read the real files, and only the run of
sandbox.yml measures those.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Final

import pytest

from tests import test_zoo_class_proof as gate
from tests import zoo_markers
from tests.conftest import BACKEND_ROOT, CI_ENV, skip_reason

GATE: Final = Path(gate.__file__)
CONTAINER_CASE: Final = "test_every_channel_of_every_stage_a_file_of_this_run_finds_every_slot_it_names"
TREE_CASE: Final = "test_every_channel_of_every_class_file_finds_every_slot_it_names"
COUNT_CASE: Final = "test_the_stage_a_half_of_the_audit_has_a_case_for_every_channel_in_this_run"
# The classes of stage B that are frozen in the tree and judged somewhere else than in the audit.
# None since plan 04-38: Z07 stood here while the engine of the environment held it back, and
# with its entry its cases run in the tree like the other nineteen channels and thirteen entries.
# Where no engine reads they are green with the warning EngineRefusal (tests/zoo_engine.py) and
# not skipped. A class that starts to sleep again turns the two counts below red.
HELD_BACK: Final[tuple[str, ...]] = ()
# What ends a case without a verdict.
SILENCERS: Final = ("skip", "skipif", "xfail", "importorskip")
RUN_TIMEOUT_S: Final = 300.0
LINE: Final = re.compile(r"^tests/test_zoo_class_proof\.py::(\w+)\[(.+)\] (PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)\b")
REASON: Final = re.compile(r"^(?:FAILED|ERROR) tests/test_zoo_class_proof\.py::(\w+)\[(.+?)\] - (.*)$")


def table_cases() -> dict[str, tuple[str, int, str]]:
    """Every case of the audit by its name, from the class table alone: key, number, stage."""
    table = zoo_markers.classes()
    return {
        gate.case_id(key, index, len(entry["proof"]), gate.proof().channel_label(channel)): (key, index, entry["stage"])
        for key, entry in table.items()
        for index, channel in enumerate(entry["proof"])
    }


def marks_of(name: str) -> frozenset[str]:
    """The markers a test function of the gate carries, as tests/conftest.py reads them."""
    return frozenset(mark.name for mark in getattr(getattr(gate, name), "pytestmark", []))


def outcome(call: Callable[[], object]) -> str:
    """How a call ends, in the words of a test report; a skip and a failure are never the same word."""
    try:
        call()
    except pytest.skip.Exception:
        return "skipped"
    except pytest.fail.Exception:
        return "failed"
    except AssertionError:
        return "red"
    except OSError as error:
        return f"error {type(error).__name__}"
    return "passed"


def places() -> dict[str, str]:
    """Where every case of the table runs: container, tree, held back, or nowhere."""
    in_container = set(gate.stage_a_ids()) if "container" in marks_of(CONTAINER_CASE) else set()
    in_tree = {str(case.id): case for case in gate.channel_cases()} if "container" not in marks_of(TREE_CASE) else {}
    found: dict[str, str] = {}
    for name, (key, _, stage) in table_cases().items():
        if stage == "A":
            found[name] = "container" if name in in_container and name not in in_tree else "nowhere"
        elif name not in in_tree or in_tree[name].marks or name in in_container:
            found[name] = "nowhere"
        else:
            reached = outcome(lambda key=key: gate.audited_file(key))
            found[name] = {"passed": "tree", "skipped": "held back"}.get(reached, "nowhere")
    return found


# -- where the cases run -----------------------------------------------------------------------------


def test_every_case_of_the_audit_has_a_place_where_it_runs() -> None:
    """49 cases, and none of them sleeps without a name: 29 in the container and 20 in the tree."""
    found = places()
    held = sorted({table_cases()[name][0] for name, place in found.items() if place == "held back"})

    assert sorted(name for name, place in found.items() if place == "nowhere") == []
    assert Counter(found.values()) == {"container": 29, "tree": 20}
    assert held == list(HELD_BACK)
    assert len(found) == 49


def test_a_frozen_file_nobody_answers_for_is_a_failure_of_the_audit_and_never_a_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The way Z07 slept until plan 04-38: frozen, without an entry, and its case a skip."""
    files = gate.delivered()
    whole = outcome(lambda: gate.audited_file("docx_cropped_image"))
    del files["docx_cropped_image"]
    monkeypatch.setattr(gate, "delivered", lambda: files)

    assert whole == "passed"
    assert outcome(lambda: gate.audited_file("docx_cropped_image")) == "failed"
    assert [place for name, place in places().items() if "docx_cropped_image" in name] == ["nowhere"]


def test_the_marker_hook_runs_the_container_half_in_the_container_and_only_there() -> None:
    """tests/conftest.py decides by markers: the half of stage A is skipped outside and runs inside."""
    container = marks_of(CONTAINER_CASE)
    tree = marks_of(TREE_CASE)

    assert "container" in container
    assert skip_reason(container, "linux", {"PII_IN_CONTAINER": "1"}) is None
    assert skip_reason(container, "linux", {}) == "container only"
    assert skip_reason(container, "win32", {}) == "container only"
    # The half of stage B carries no marker with a rule, so nothing of the hook can skip it.
    assert "container" not in tree
    assert skip_reason(tree, "linux", {}) is None
    assert skip_reason(tree, "win32", {}) is None


def test_a_stage_a_file_is_named_by_its_key_in_every_fragment_that_carries_it() -> None:
    """file_of_this_run() builds the path from the key; a fragment that named another file would be passed over."""
    table = zoo_markers.classes()
    files = gate.delivered()
    root = Path(os.environ.get(gate.ZOO_ENV) or gate.ZOO)
    keys = sorted({key for key, _, _ in gate.STAGE_A_AUDIT})

    other = [key for key in keys if key in files and files[key] != root / "files" / f"{key}.{table[key]['format']}"]

    assert other == []
    # Positive control: the comparison is not empty, most classes of stage A do carry an entry.
    assert len([key for key in keys if key in files]) >= 10


# -- the forged run ----------------------------------------------------------------------------------


def image_layout(root: Path) -> Path:
    """<root>/app with tests/ and pyproject.toml and no ci/ beside it, as the test stage of the image has it."""
    app = root / "app"
    shutil.copytree(
        BACKEND_ROOT / "tests", app / "tests", ignore=shutil.ignore_patterns("__pycache__", "out", ".pytest_cache")
    )
    shutil.copy2(BACKEND_ROOT / "pyproject.toml", app / "pyproject.toml")
    return app


def forged_zoo(root: Path, *, with_files: bool) -> Path:
    """A zoo of a run that never was: the folder, and for every class of stage A a file that proves nothing."""
    zoo = root / "zoo"
    (zoo / "files").mkdir(parents=True)
    if with_files:
        for key in sorted({key for key, _, _ in gate.STAGE_A_AUDIT}):
            (zoo / "files" / f"{key}.{zoo_markers.classes()[key]['format']}").write_bytes(b"no file of any tool")
    return zoo


def forged_run(
    app: Path,
    zoo: Path,
    storage: Path,
    select: str = "test_every_channel_of_every",
    names: tuple[str, ...] = (CONTAINER_CASE, TREE_CASE),
) -> tuple[int, dict[str, str], dict[str, str]]:
    """The audit as sandbox.yml runs it, in a process of its own: exit code, outcome and reason by case.

    select and names take another set of cases of the gate through the same run; a case is
    then known by the name of its test and its own name, "<test>[<case>]".
    """
    several = len(names) > 2
    env = {name: value for name, value in os.environ.items() if name not in (CI_ENV, gate.ZOO_ENV)}
    # APP_PERSISTENT_STORAGE: inside the container the session start asks the sandbox once
    # (tests/conftest.py), and that probe makes a folder on the volume. COLUMNS: pytest cuts
    # the reason of a short summary line to the width of the terminal.
    env.update(
        {"PII_IN_CONTAINER": "1", gate.ZOO_ENV: str(zoo), "APP_PERSISTENT_STORAGE": str(storage), "COLUMNS": "400"}
    )
    done = subprocess.run(  # noqa: S603 - this interpreter with fixed arguments
        [
            sys.executable,
            "-m",
            "pytest",
            "-v",
            "-rfE",
            "--tb=no",
            "-p",
            "no:cacheprovider",
            "-m",
            "container",
            "-k",
            select,
            str(app / "tests" / "test_zoo_class_proof.py"),
        ],
        cwd=app,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=RUN_TIMEOUT_S,
    )
    outcomes: dict[str, str] = {}
    reasons: dict[str, str] = {}
    for line in done.stdout.splitlines():
        ran = LINE.match(line)
        why = REASON.match(line)
        if ran and ran.group(1) in names:
            outcomes[f"{ran.group(1)}[{ran.group(2)}]" if several else ran.group(2)] = ran.group(3)
        if why:
            reasons[f"{why.group(1)}[{why.group(2)}]" if several else why.group(2)] = why.group(3)
    assert outcomes, done.stdout[-3000:] + done.stderr[-2000:]
    return done.returncode, outcomes, reasons


def test_a_container_run_with_an_empty_zoo_fails_every_stage_a_case_and_skips_none(tmp_path: Path) -> None:
    """The selection and the hook together, on the real tree: 29 selected, 29 red, each for its missing file."""
    wanted = sorted(name for name, (_, _, stage) in table_cases().items() if stage == "A")

    code, outcomes, reasons = forged_run(BACKEND_ROOT, forged_zoo(tmp_path, with_files=False), tmp_path / "storage")

    assert code == 1
    assert sorted(outcomes) == wanted
    assert Counter(outcomes.values()) == {"FAILED": 29}
    assert [name for name in wanted if "the zoo of this run carries no" not in reasons.get(name, "")] == []


def test_a_container_run_without_ci_in_the_image_fails_every_stage_a_case_and_skips_none(tmp_path: Path) -> None:
    """Without the mount there is no table: the list of cases is the same all the same, and every case says why.

    The files are there on purpose, so the missing file cannot be what makes this run red.
    """
    wanted = sorted(name for name, (_, _, stage) in table_cases().items() if stage == "A")
    app = image_layout(tmp_path)
    assert not (tmp_path / "ci").exists()

    code, outcomes, reasons = forged_run(app, forged_zoo(tmp_path, with_files=True), tmp_path / "storage")

    assert code == 1
    assert sorted(outcomes) == wanted
    assert Counter(outcomes.values()) == {"FAILED": 29}
    assert [name for name in wanted if "is not in this image" not in reasons.get(name, "")] == []


# -- the way of a case ---------------------------------------------------------------------------------


def silent_ways(source: str, start: str) -> list[str]:
    """Every way to end without a verdict in a function of a module and in all it calls there."""
    functions = {node.name: node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}
    seen: set[str] = set()
    waiting = [start]
    found: list[str] = []
    while waiting:
        name = waiting.pop()
        if name in seen or name not in functions:
            continue
        seen.add(name)
        for node in ast.walk(functions[name]):
            if isinstance(node, ast.Attribute) and node.attr in SILENCERS:
                found.append(f"{name}: {node.attr}")
            if isinstance(node, ast.Name) and node.id in functions:
                waiting.append(node.id)
    return sorted(set(found))


def test_nothing_on_the_way_of_the_container_case_can_skip() -> None:
    source = GATE.read_text(encoding="utf-8")
    forged = (
        "import pytest\n\n\ndef deep():\n    pytest.skip('no file')\n\n\ndef near():\n    return deep()\n\n\n"
        "@pytest.mark.skipif(True, reason='x')\ndef case():\n    near()\n\n\ndef clean():\n    return 1\n"
    )

    assert silent_ways(source, CONTAINER_CASE) == []
    # Positive control on the real file: the half of stage B does skip, and the search follows
    # its calls to where that happens.
    assert silent_ways(source, TREE_CASE) == ["file_of: skip", "finding_file: skip"]
    assert silent_ways(forged, "case") == ["case: skipif", "deep: skip"]
    assert silent_ways(forged, "clean") == []


def stage_a_keys() -> list[str]:
    return sorted({key for key, _, _ in gate.STAGE_A_AUDIT})


def test_a_stage_a_file_that_is_missing_in_the_run_is_a_failure_and_never_a_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    keys = stage_a_keys()
    names = {key: f"{key}.{zoo_markers.classes()[key]['format']}" for key in keys}
    run, tree = tmp_path / "run", tmp_path / "tree"
    (run / "files").mkdir(parents=True)
    (tree / "files").mkdir(parents=True)
    for name in names.values():
        (tree / "files" / name).write_bytes(b"a file of the tree, not of a run")

    # Without PII_ZOO there is no run. A file of the same name in the tree is not its file:
    # the fallback of the readers of stage B would judge an old file as if it were this run's.
    monkeypatch.setattr(gate, "ZOO", tree)
    monkeypatch.delenv(gate.ZOO_ENV, raising=False)
    unnamed = {key: outcome(lambda key=key: gate.file_of_this_run(key)) for key in keys}
    no_run = outcome(gate.zoo_of_this_run)
    monkeypatch.setenv(gate.ZOO_ENV, str(run))
    missing = {key: outcome(lambda key=key: gate.file_of_this_run(key)) for key in keys}
    for name in names.values():
        (run / "files" / name).write_bytes(b"there")
    there = {key: gate.file_of_this_run(key) for key in keys}

    assert len(keys) == 16
    assert no_run == "failed"
    assert unnamed == dict.fromkeys(keys, "failed")
    assert missing == dict.fromkeys(keys, "failed")
    # Positive control: with the file in place the same call answers, and with the file of the run.
    assert there == {key: run / "files" / names[key] for key in keys}


def test_a_run_without_the_list_of_open_findings_is_a_failure_and_never_a_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = outcome(gate.findings_of_this_run)
    monkeypatch.setattr(gate, "ZOO", tmp_path)
    absent = outcome(gate.findings_of_this_run)
    (tmp_path / gate.FINDINGS).write_text('{"note": []}', encoding="utf-8")
    shapeless = outcome(gate.findings_of_this_run)
    (tmp_path / gate.FINDINGS).write_text('{"entries": []}', encoding="utf-8")
    empty = outcome(gate.findings_of_this_run)

    assert real == "passed"
    assert absent == "failed"
    assert shapeless == "failed"
    # A list that is there and names nothing is an answer: every channel has to find everything.
    assert empty == "passed"


def run_case(key: str, index: int, label: str) -> str:
    return outcome(lambda: getattr(gate, CONTAINER_CASE)(key, index, label))


def test_a_run_without_the_class_table_or_the_channel_module_is_red_in_every_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each of the two files alone: without the channel module the case fails by name, without the table it errors.

    One class has a file here that carries its values, so its case is green while ci/ is
    whole: what turns it red below is the missing file of ci/ and nothing else.
    """
    sound = ("odt_conditional_text", 0, "odf_content_raw")
    (tmp_path / "files").mkdir()
    (tmp_path / "files" / "odt_conditional_text.odt").write_bytes(gate.conditional_odt())
    monkeypatch.setenv(gate.ZOO_ENV, str(tmp_path))

    whole = run_case(*sound)
    with monkeypatch.context() as patch:
        patch.setattr(gate, "PROOF", tmp_path / "proof.py")
        no_module = {case: run_case(*case) for case in gate.STAGE_A_AUDIT}
    with monkeypatch.context() as patch:
        patch.setattr(zoo_markers, "CLASSES_JSON", tmp_path / "classes.json")
        zoo_markers._source.cache_clear()
        try:
            no_table = {case: run_case(*case) for case in gate.STAGE_A_AUDIT}
        finally:
            zoo_markers._source.cache_clear()

    assert whole == "passed"
    assert no_module[sound] == "failed"
    assert no_table[sound] == "error FileNotFoundError"
    assert Counter(no_module.values()) == {"failed": 29}
    assert Counter(no_table.values()) == {"error FileNotFoundError": 29}
    # The table is back for every test after this one.
    assert len(zoo_markers.classes()) == 30
    assert run_case(*sound) == "passed"


def test_the_container_case_passes_on_a_file_that_carries_its_values_and_is_red_on_one_that_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The case is no fixed red: one class of stage A, three files the gate's own primitives build."""
    case = ("odt_conditional_text", 0, "odf_content_raw")
    target = tmp_path / "files" / "odt_conditional_text.odt"
    target.parent.mkdir()
    monkeypatch.setenv(gate.ZOO_ENV, str(tmp_path))

    target.write_bytes(gate.conditional_odt())
    carries = run_case(*case)
    # The counterpart carries its own value and none of this class: the channel stays mute.
    target.write_bytes(gate.neutral_odt())
    mute = run_case(*case)
    target.write_bytes(b"no package at all")
    refused = run_case(*case)
    wrong_label = run_case("odt_conditional_text", 0, "zip_member_raw")

    assert case in gate.STAGE_A_AUDIT
    assert carries == "passed"
    assert mute == "red"
    assert refused == "red"
    assert wrong_label == "red"


def test_an_empty_or_thinner_list_of_cases_is_a_failure_inside_the_container(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The container run itself turns red on a list that lost cases; an empty one would else be one skip."""
    count = getattr(gate, COUNT_CASE)
    marks = marks_of(COUNT_CASE)

    whole = outcome(count)
    with monkeypatch.context() as patch:
        patch.setattr(gate, "STAGE_A_AUDIT", ())
        empty = outcome(count)
    with monkeypatch.context() as patch:
        patch.setattr(gate, "STAGE_A_AUDIT", gate.STAGE_A_AUDIT[:-1])
        thinner = outcome(count)
    with monkeypatch.context() as patch:
        patch.setattr(gate, "PROOF", tmp_path / "proof.py")
        no_module = outcome(count)

    assert "container" in marks
    assert skip_reason(marks, "linux", {"PII_IN_CONTAINER": "1"}) is None
    assert silent_ways(GATE.read_text(encoding="utf-8"), COUNT_CASE) == []
    assert whole == "passed"
    assert empty == "red"
    assert thinner == "red"
    assert no_module == "failed"


# -- the three entry tests: the same fault, the same watch -------------------------------------------
#
# Finding 2 of the third addendum of plan 04-13: three more tests of the gate slept for stage A
# in every environment, 41 skips in each run. "Every delivered entry proves its class" and "every
# open finding still holds" skipped the classes of stage A without PII_ZOO and carried no
# container marker; "the channels find nothing in the counterpart" slept for EVERY class,
# because every counterpart of the table is a file of stage A. Each has a container half now,
# and this section holds it the way the section above holds the audit.

ENTRY_CASE: Final = "test_every_entry_of_stage_a_proves_its_class_at_the_file_of_this_run"
COUNTERPART_CASE: Final = "test_the_channels_of_every_class_find_nothing_in_its_counterpart_of_this_run"
FINDING_CASE: Final = "test_every_open_finding_of_stage_a_still_holds_at_the_files_of_this_run"
HALVES_COUNT_CASE: Final = "test_the_stage_a_halves_of_the_entry_tests_have_a_case_for_every_class_in_this_run"
ENTRY_TREE_CASE: Final = "test_every_delivered_entry_proves_its_class_through_its_own_channels"
FINDING_TREE_CASE: Final = "test_every_open_finding_still_holds_at_its_file"
# The two halves with a case per class. The findings have one case per half, which reads the
# list when it runs: a list that is empty would be an empty parametrisation and so a skip.
LISTED_CASES: Final = (ENTRY_CASE, COUNTERPART_CASE)
RUN_CASES: Final = (*LISTED_CASES, FINDING_CASE)
TREE_CASES: Final = (ENTRY_TREE_CASE, FINDING_TREE_CASE)
FINDING_CASES: Final = (FINDING_CASE, FINDING_TREE_CASE)
ENTRY_SELECT: Final = " or ".join(LISTED_CASES)
# What a case is about, as a word of its own; a case is (kind, class key).
ENTRY: Final = "entry"
COUNTERPART: Final = "counterpart"


def cases_of(name: str) -> list[str]:
    """The class keys a test of the gate is parametrised with, read from the function as pytest reads it."""
    marks = [mark for mark in getattr(getattr(gate, name, None), "pytestmark", []) if mark.name == "parametrize"]
    if len(marks) != 1:
        return []
    return [str(case[0] if isinstance(case, tuple) else case) for case in marks[0].args[1]]


def in_container(name: str) -> bool:
    """Whether a test of the gate carries the container marker; a test that is not there carries none."""
    return "container" in {mark.name for mark in getattr(getattr(gate, name, None), "pytestmark", [])}


def entry_cases() -> dict[tuple[str, str], str]:
    """Every case of the two listed tests, from the class table alone.

    The value is the stage of the file the case reads: the file of the class itself, and for
    a counterpart case the file of the counterpart.
    """
    table = zoo_markers.classes()
    found: dict[tuple[str, str], str] = {}
    for key, entry in table.items():
        found[(ENTRY, key)] = entry["stage"]
        if entry["counterpart"]:
            found[(COUNTERPART, key)] = table[entry["counterpart"]]["stage"]
    return found


def entry_places() -> dict[tuple[str, str], str]:
    """Where every case of the two listed tests runs: container, tree, judged elsewhere, or nowhere."""
    run = {
        ENTRY: set(cases_of(ENTRY_CASE)) if in_container(ENTRY_CASE) else set(),
        COUNTERPART: set(cases_of(COUNTERPART_CASE)) if in_container(COUNTERPART_CASE) else set(),
    }
    tree = {
        ENTRY: set() if in_container(ENTRY_TREE_CASE) else set(cases_of(ENTRY_TREE_CASE)),
        COUNTERPART: set(),
    }
    reach = {
        ENTRY: lambda key: gate.file_of(key, gate.delivered()),
    }
    found: dict[tuple[str, str], str] = {}
    for (kind, key), stage in entry_cases().items():
        if stage == "A":
            found[(kind, key)] = "container" if key in run[kind] and key not in tree[kind] else "nowhere"
        elif key not in tree[kind] or key in run[kind]:
            found[(kind, key)] = "nowhere"
        else:
            reached = outcome(lambda kind=kind, key=key: reach[kind](key))
            found[(kind, key)] = {"passed": "tree", "skipped": "judged elsewhere"}.get(reached, "nowhere")
    return found


def test_every_case_of_the_two_listed_entry_tests_has_a_place_where_it_runs() -> None:
    """57 cases, and none of them sleeps without a name: 43 in the container and 14 in the tree.

    Until 23.12.2026 it was 13 in the tree and 47 skipped, 41 of them for a file of stage A
    that stands in no tree and was asked for in no container run. The fourteenth in the tree
    is Z07, judged in test_zoo_stage_b.py until plan 04-38 wrote its entry.
    """
    found = entry_places()
    kinds = Counter(kind for kind, _ in found)
    elsewhere = sorted(case for case, place in found.items() if place == "judged elsewhere")
    # A class with an open finding carries no entry: its entry case hands over to its finding case.
    handed_over = sorted(key for kind, key in elsewhere if key in gate.open_findings())

    assert sorted(case for case, place in found.items() if place == "nowhere") == []
    assert Counter(found.values()) == {"container": 43, "tree": 14}
    assert kinds == {ENTRY: 30, COUNTERPART: 27}
    assert elsewhere == []
    assert [key for _, key in elsewhere if key not in handed_over] == list(HELD_BACK)
    # No case of the counterpart test has a place in the tree: every counterpart is a file of stage A.
    assert {place for (kind, _), place in found.items() if kind == COUNTERPART} == {"container"}
    assert len(found) == 57


def test_the_two_finding_cases_carry_no_parametrisation_that_could_run_empty() -> None:
    """One case each, one in the container and one in the tree, so an empty list cannot turn into a skip."""
    kinds = {name: {mark.name for mark in getattr(getattr(gate, name), "pytestmark", [])} for name in FINDING_CASES}

    assert kinds == {FINDING_CASE: {"container"}, FINDING_TREE_CASE: set()}


def test_the_marker_hook_runs_the_three_container_halves_in_the_container_and_only_there() -> None:
    for name in (*RUN_CASES, HALVES_COUNT_CASE):
        marks = marks_of(name)
        assert "container" in marks, name
        assert skip_reason(marks, "linux", {"PII_IN_CONTAINER": "1"}) is None, name
        assert skip_reason(marks, "linux", {}) == "container only", name
        assert skip_reason(marks, "win32", {}) == "container only", name
    for name in TREE_CASES:
        marks = marks_of(name)
        assert "container" not in marks, name
        assert skip_reason(marks, "linux", {}) is None, name
        assert skip_reason(marks, "win32", {}) is None, name


def run_names() -> list[str]:
    """Every case of the two listed container halves as the forged run names it, from the table alone."""
    test_of = {ENTRY: ENTRY_CASE, COUNTERPART: COUNTERPART_CASE}
    return sorted(f"{test_of[kind]}[{key}]" for (kind, key), stage in entry_cases().items() if stage == "A")


def test_a_container_run_with_an_empty_zoo_fails_every_case_of_the_listed_halves_and_skips_none(
    tmp_path: Path,
) -> None:
    """The selection and the hook together, on the real tree: 43 selected, 43 red, each for its missing file."""
    wanted = run_names()

    code, outcomes, reasons = forged_run(
        BACKEND_ROOT,
        forged_zoo(tmp_path, with_files=False),
        tmp_path / "storage",
        ENTRY_SELECT,
        (*LISTED_CASES, *TREE_CASES),
    )

    assert code == 1
    assert sorted(outcomes) == wanted
    assert Counter(outcomes.values()) == {"FAILED": 43}
    assert [name for name in wanted if "the zoo of this run carries no" not in reasons.get(name, "")] == []


def test_a_container_run_without_ci_in_the_image_fails_every_case_of_the_listed_halves_and_skips_none(
    tmp_path: Path,
) -> None:
    """Without the mount there is no table: the cases are the same all the same, and each says why."""
    wanted = run_names()
    app = image_layout(tmp_path)
    assert not (tmp_path / "ci").exists()

    code, outcomes, reasons = forged_run(
        app, forged_zoo(tmp_path, with_files=True), tmp_path / "storage", ENTRY_SELECT, (*LISTED_CASES, *TREE_CASES)
    )

    assert code == 1
    assert sorted(outcomes) == wanted
    assert Counter(outcomes.values()) == {"FAILED": 43}
    assert [name for name in wanted if "is not in this image" not in reasons.get(name, "")] == []


def test_nothing_on_the_way_of_the_three_container_halves_can_skip() -> None:
    source = GATE.read_text(encoding="utf-8")

    # silent_ways() answers an unknown name with nothing, so the names are held first.
    assert [name for name in (*RUN_CASES, HALVES_COUNT_CASE, *TREE_CASES) if f"\ndef {name}(" not in source] == []
    assert {name: silent_ways(source, name) for name in (*RUN_CASES, HALVES_COUNT_CASE)} == {
        ENTRY_CASE: [],
        COUNTERPART_CASE: [],
        FINDING_CASE: [],
        HALVES_COUNT_CASE: [],
    }
    # Positive control on the real file: the halves of the tree do skip, each on its own way.
    assert silent_ways(source, ENTRY_TREE_CASE) == ["file_of: skip"]
    assert silent_ways(source, FINDING_TREE_CASE) == ["finding_file: skip"]


def mute_labels_pdf() -> bytes:
    """The page labels class with its value where the structure channel is mute: plain page text.

    The raw stream channel reads the value out of the content stream, the structure channel
    finds no /PageLabels tree to read it from. Until quick 261223-kxs this fixture hid the
    value in an ASCII85 stream of the overlay class instead, with the raw stream channel as
    the mute one; that channel takes every text filter of 7.4 apart now, so the one honest
    mute left among these primitives is a structure target the file simply does not have.
    """
    value = zoo_markers.marker("pdf_page_labels", "page_label")
    return gate.plain_pdf(f"Vermerk {value}")


def name_a_finding(patch: pytest.MonkeyPatch, folder: Path) -> None:
    """A list with one finding in the place of the real one, which may be empty."""
    named = {"key": "pdf_page_labels", "channel": "pdf_structure", "slots": ["page_label"]}
    path = folder / "forged_findings.json"
    path.write_text(json.dumps({"entries": [named]}), encoding="utf-8", newline="\n")
    patch.setattr(gate, "FINDINGS", str(path))


def run_entry(name: str, *case: str) -> str:
    return outcome(lambda: getattr(gate, name)(*case))


def test_the_three_container_halves_pass_on_files_that_are_sound_and_are_red_on_files_that_are_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No case is a fixed red and none a fixed green: each on files the gate's own primitives build."""
    files = tmp_path / "files"
    files.mkdir()
    monkeypatch.setenv(gate.ZOO_ENV, str(tmp_path))
    name_a_finding(monkeypatch, tmp_path)
    odt, neutral, labels = files / "odt_conditional_text.odt", files / "neutral_odt.odt", files / "pdf_page_labels.pdf"

    odt.write_bytes(gate.conditional_odt())
    neutral.write_bytes(gate.neutral_odt())
    labels.write_bytes(mute_labels_pdf())
    sound = {
        "entry": run_entry(ENTRY_CASE, "odt_conditional_text"),
        "counterpart": run_entry(COUNTERPART_CASE, "odt_conditional_text", "neutral_odt"),
        "finding": run_entry(FINDING_CASE),
        # A class with a named finding: its entry case holds the missing slot against the list.
        "entry of a finding": run_entry(ENTRY_CASE, "pdf_page_labels"),
    }
    # The class file carries no value of its class, the counterpart carries one, and the file of
    # the finding carries its value where the mute channel finds it: the reason of the finding is gone
    # (struct_pdf writes the very marker into the /PageLabels number tree).
    odt.write_bytes(gate.neutral_odt())
    neutral.write_bytes(gate.conditional_odt())
    labels.write_bytes(gate.struct_pdf())
    unsound = {
        "entry": run_entry(ENTRY_CASE, "odt_conditional_text"),
        "counterpart": run_entry(COUNTERPART_CASE, "odt_conditional_text", "neutral_odt"),
        "finding": run_entry(FINDING_CASE),
        "entry of a finding": run_entry(ENTRY_CASE, "pdf_page_labels"),
    }
    # A file of the finding class that carries its value nowhere: EVERY channel misses the slot
    # then, the named one included. The slots missing over the whole entry are the ones the list
    # names, so an entry case that looked at them alone would pass on a file without any value
    # (measured 23.12.2026 on a zoo LibreOffice built here, with the counterpart in its place).
    labels.write_bytes(gate.neutral_pdf())
    empty = {
        "finding": run_entry(FINDING_CASE),
        "entry of a finding": run_entry(ENTRY_CASE, "pdf_page_labels"),
    }
    stale = {
        "another counterpart than the table names": run_entry(COUNTERPART_CASE, "odt_conditional_text", "neutral_pdf"),
        "a class of stage B": run_entry(ENTRY_CASE, "docx_properties"),
    }

    assert sound == dict.fromkeys(sound, "passed")
    assert unsound == dict.fromkeys(unsound, "red")
    assert empty == dict.fromkeys(empty, "red")
    assert set(stale.values()) <= {"red", "failed"}, stale


def test_the_three_container_halves_fail_without_the_run_the_table_the_module_or_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One case of each half on sound files, and each thing a run can lack taken away on its own."""
    files = tmp_path / "files"
    files.mkdir()
    (files / "odt_conditional_text.odt").write_bytes(gate.conditional_odt())
    (files / "neutral_odt.odt").write_bytes(gate.neutral_odt())
    (files / "pdf_page_labels.pdf").write_bytes(mute_labels_pdf())
    calls = {
        ENTRY_CASE: ("odt_conditional_text",),
        COUNTERPART_CASE: ("odt_conditional_text", "neutral_odt"),
        FINDING_CASE: (),
    }
    name_a_finding(monkeypatch, tmp_path)

    def all_three() -> dict[str, str]:
        return {name: run_entry(name, *case) for name, case in calls.items()}

    monkeypatch.delenv(gate.ZOO_ENV, raising=False)
    no_run = all_three()
    monkeypatch.setenv(gate.ZOO_ENV, str(tmp_path / "empty"))
    no_file = all_three()
    monkeypatch.setenv(gate.ZOO_ENV, str(tmp_path))
    whole = all_three()
    with monkeypatch.context() as patch:
        patch.setattr(gate, "PROOF", tmp_path / "proof.py")
        no_module = all_three()
    with monkeypatch.context() as patch:
        patch.setattr(gate, "FINDINGS", str(tmp_path / "no-such-list.json"))
        no_list = all_three()
    with monkeypatch.context() as patch:
        patch.setattr(zoo_markers, "CLASSES_JSON", tmp_path / "classes.json")
        zoo_markers._source.cache_clear()
        try:
            no_table = all_three()
        finally:
            zoo_markers._source.cache_clear()

    assert whole == dict.fromkeys(calls, "passed")
    assert no_run == dict.fromkeys(calls, "failed")
    assert no_file == dict.fromkeys(calls, "failed")
    assert no_module == dict.fromkeys(calls, "failed")
    # The entry case and the finding case judge by the list; the counterpart case does not read it.
    assert no_list == {ENTRY_CASE: "failed", COUNTERPART_CASE: "passed", FINDING_CASE: "failed"}
    assert no_table == dict.fromkeys(calls, "error FileNotFoundError")
    # The table is back for every test after this one.
    assert len(zoo_markers.classes()) == 30
    assert all_three() == dict.fromkeys(calls, "passed")


def test_an_empty_or_thinner_list_of_either_listed_half_is_a_failure_inside_the_container(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The container run itself turns red on a list that lost cases; an empty one would else be one skip."""
    count = getattr(gate, HALVES_COUNT_CASE)
    lists = ("STAGE_A_ENTRIES", "STAGE_A_COUNTERPARTS")
    emptied: dict[str, str] = {}
    thinner: dict[str, str] = {}

    whole = outcome(count)
    for name in lists:
        with monkeypatch.context() as patch:
            patch.setattr(gate, name, ())
            emptied[name] = outcome(count)
        with monkeypatch.context() as patch:
            patch.setattr(gate, name, getattr(gate, name)[:-1])
            thinner[name] = outcome(count)
    with monkeypatch.context() as patch:
        patch.setattr(gate, "PROOF", tmp_path / "proof.py")
        no_module = outcome(count)

    assert whole == "passed"
    assert emptied == dict.fromkeys(lists, "red")
    assert thinner == dict.fromkeys(lists, "red")
    assert no_module == "failed"


def test_no_assert_of_this_module_can_print_a_marker() -> None:
    """Two files of this module carry values of the table; no assert names one (T-04-04)."""
    assert gate.leaky_zoo_asserts(Path(__file__).read_text(encoding="utf-8")) == []
