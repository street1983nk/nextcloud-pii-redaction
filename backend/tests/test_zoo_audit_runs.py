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
                          name the one class that is held back. Nothing is counted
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
# The one class of stage B the audit skips in every environment: frozen in the tree without an
# entry and without a finding, held back by the engine of the environment and judged in
# tests/test_zoo_stage_b.py (ENGINE_HELD there, plan 04-18 writes its entry). Named here so the
# number of sleeping cases is a counted one: a second class that starts to skip turns this red.
HELD_BACK: Final = ("docx_cropped_image",)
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
    """47 cases, and none of them sleeps without a name: 27 in the container, 19 in the tree, 1 held back."""
    found = places()
    held = sorted({table_cases()[name][0] for name, place in found.items() if place == "held back"})

    assert sorted(name for name, place in found.items() if place == "nowhere") == []
    assert Counter(found.values()) == {"container": 27, "tree": 19, "held back": 1}
    assert held == list(HELD_BACK)
    assert len(found) == 47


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


def forged_run(app: Path, zoo: Path, storage: Path) -> tuple[int, dict[str, str], dict[str, str]]:
    """The audit as sandbox.yml runs it, in a process of its own: exit code, outcome and reason by case."""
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
            "test_every_channel_of_every",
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
        if ran and ran.group(1) in (CONTAINER_CASE, TREE_CASE):
            outcomes[ran.group(2)] = ran.group(3)
        if why:
            reasons[why.group(2)] = why.group(3)
    assert outcomes, done.stdout[-3000:] + done.stderr[-2000:]
    return done.returncode, outcomes, reasons


def test_a_container_run_with_an_empty_zoo_fails_every_stage_a_case_and_skips_none(tmp_path: Path) -> None:
    """The selection and the hook together, on the real tree: 27 selected, 27 red, each for its missing file."""
    wanted = sorted(name for name, (_, _, stage) in table_cases().items() if stage == "A")

    code, outcomes, reasons = forged_run(BACKEND_ROOT, forged_zoo(tmp_path, with_files=False), tmp_path / "storage")

    assert code == 1
    assert sorted(outcomes) == wanted
    assert Counter(outcomes.values()) == {"FAILED": 27}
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
    assert Counter(outcomes.values()) == {"FAILED": 27}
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
    assert silent_ways(source, TREE_CASE) == ["audited_file: skip", "file_of: skip", "finding_file: skip"]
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

    assert len(keys) == 15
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
    (tmp_path / gate.FINDINGS).write_text('{"entries": []}', encoding="utf-8")
    empty = outcome(gate.findings_of_this_run)

    assert real == "passed"
    assert absent == "failed"
    assert empty == "failed"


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
    assert Counter(no_module.values()) == {"failed": 27}
    assert Counter(no_table.values()) == {"error FileNotFoundError": 27}
    # The table is back for every test after this one.
    assert len(zoo_markers.classes()) == 29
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


def test_no_assert_of_this_module_can_print_a_marker() -> None:
    """Two files of this module carry values of the table; no assert names one (T-04-04)."""
    assert gate.leaky_zoo_asserts(Path(__file__).read_text(encoding="utf-8")) == []
