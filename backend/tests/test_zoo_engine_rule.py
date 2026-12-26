"""The rule of the named refusal, fired at forged answers (plan 04-38, task 1).

tests/zoo_engine.py says what a picture channel of the zoo owes in the environment it
runs in: the whole proof where the engine reads or where the environment demands it, a
named refusal and nothing less where neither holds. One machine reaches one of these
branches with the real file, so the others would never be tried. Every complaint is
therefore fired here on a forged answer, each of them on its own.

    the judgment        forged ProbeResult objects against forged engines
    the engine          asked of the tool, on forged answers of the tool
    the warning         one per refusing channel, with class, channel and reason, and
                        never with a value of the table (T-04-04)
    the workflow        python.yml installs the engine and demands it afterwards, so the
                        refusal cannot sleep where the engine has to stand (T-04-108)
"""

import ast
import importlib
import re
import shutil
import subprocess
import warnings
from collections.abc import Callable, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import BACKEND_ROOT, REPO_ROOT, repo_text
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.zoo_markers import CANARY, classes

RULE: Final = BACKEND_ROOT / "tests" / "zoo_engine.py"
PYTHON_YML: Final = REPO_ROOT / ".github" / "workflows" / "python.yml"
KEY: Final = "docx_forged_picture"
# A value of the shape a marker has, and none of the table: this module may name it.
VALUE: Final = f"{CANARY}ZFORGED"
PICTURE: Final = "embedded_image_ocr@300"
RAW: Final = "zip_member_raw"
ENTRY: Final[dict[str, Any]] = {
    "proof": [
        {"kind": "embedded_image_ocr", "dpi": 300, "slots": ["margin"]},
        {"kind": "zip_member_raw", "slots": ["body"]},
    ],
    "markers": {"margin": VALUE, "body": f"{CANARY}ZFORGEB"},
}
ABSENT: Final = "tesseract is not available, so this channel gives no verdict"
UNLOADED: Final = (
    "tesseract cannot load the language deu (exit 1 when asked for it alone), so this channel gives no verdict"
)
SILENCERS: Final = ("skip", "skipif", "xfail", "importorskip")


def rule() -> ModuleType:
    """tests/zoo_engine.py as a module; it is there, or the case is red and says so."""
    if not RULE.is_file():
        pytest.fail(f"{RULE.name} is not there: the rule of the named refusal has no place yet")
    return importlib.import_module("tests.zoo_engine")


def engine(path: str | None, *langs: str, **environ: str) -> Any:
    """A forged engine: where it stands, what it reads, and what the environment demands."""
    return rule().Engine("tesseract", ("deu", "eng"), path, frozenset(langs), environ)


def channel(
    kind: str,
    slots: Sequence[str],
    *,
    found: Sequence[str] | None = None,
    missing: Sequence[str] = (),
    refused: Sequence[str] = (),
) -> Any:
    label = PICTURE if kind == "embedded_image_ocr" else kind
    there = frozenset(set(slots) - set(missing) if found is None else found)
    places = dict.fromkeys(there, f"{label}:forged")
    return proof().ChannelResult(
        label, kind, tuple(slots), there, frozenset(missing), places, frozenset(), tuple(refused)
    )


def answer(*channels: Any, missing: Sequence[str] = (), refused: Sequence[str] = ()) -> Any:
    """The answer of a whole entry; missing and refused are what stands in no channel."""
    found = frozenset(slot for one in channels for slot in one.found)
    lacking = frozenset(slot for one in channels for slot in one.missing) | frozenset(missing)
    said = tuple(text for one in channels for text in one.refused) + tuple(refused)
    return proof().ProbeResult(found, {}, frozenset(), lacking, said, tuple(channels))


def picture(**given: Any) -> Any:
    return channel("embedded_image_ocr", ["margin"], **given)


def body(**given: Any) -> Any:
    return channel("zip_member_raw", ["body"], **given)


def refusing(*reasons: str, **given: Any) -> Any:
    return picture(missing=["margin"], refused=reasons, **given)


def judged(result: Any, seen_by: Any, **given: Any) -> tuple[list[str], list[str]]:
    """What the rule complains about, and the text of every EngineRefusal it warned with."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        problems = rule().verdict(KEY, ENTRY, result, seen_by, **given)
    strange = [one.category.__name__ for one in caught if one.category is not rule().EngineRefusal]
    assert strange == []
    return problems, [str(one.message) for one in caught]


# -- the judgment ------------------------------------------------------------------------------


def test_where_the_engine_reads_the_full_proof_is_owed_and_every_fault_has_its_name() -> None:
    reads = engine("/usr/bin/tesseract", "deu", "eng", "osd")

    assert judged(answer(picture(), body()), reads) == ([], [])
    assert judged(answer(picture(refused=[UNLOADED]), body()), reads) == (
        [f"{PICTURE}: refused_though_the_engine_reads"],
        [],
    )
    assert judged(answer(picture(missing=["margin"]), body()), reads) == ([f"{PICTURE}: missing"], [])
    assert judged(answer(picture(found=["margin", "elsewhere"]), body()), reads) == ([f"{PICTURE}: found"], [])


@pytest.mark.parametrize("variable", ["PII_OCR_REQUIRED", "PII_IN_CONTAINER"])
@pytest.mark.parametrize(("path", "langs"), [(None, ()), ("/opt/tesseract", ("eng",))])
def test_where_the_environment_demands_the_engine_a_refusal_is_red(
    variable: str, path: str | None, langs: tuple[str, ...]
) -> None:
    demanded = engine(path, *langs, **{variable: "1"})
    reason = ABSENT if path is None else UNLOADED

    problems, said = judged(answer(refusing(reason), body()), demanded)

    assert problems == [f"{PICTURE}: refused_where_required", f"{PICTURE}: missing"]
    assert said == []
    # The demand asks for the proof and for nothing else: a proved class stays clean.
    assert judged(answer(picture(), body()), demanded) == ([], [])


def test_without_an_engine_a_named_refusal_is_clean_and_warns_once_with_class_and_channel() -> None:
    result = answer(refusing(ABSENT), body())

    with pytest.warns(rule().EngineRefusal) as caught:
        problems = rule().verdict(KEY, ENTRY, result, engine(None))

    assert problems == []
    assert [str(one.message) for one in caught] == [f"{KEY}: {PICTURE}: {ABSENT}"]
    # An engine without German is the same case, and it is not called absent.
    assert judged(answer(refusing(UNLOADED), body()), engine("/opt/tesseract", "eng")) == (
        [],
        [f"{KEY}: {PICTURE}: {UNLOADED}"],
    )
    assert issubclass(rule().EngineRefusal, UserWarning)


def test_a_refusal_that_is_silent_or_names_another_reason_is_no_reason() -> None:
    blind = engine(None)
    other = "no image to read in this file"

    assert judged(answer(refusing(), body()), blind) == ([f"{PICTURE}: silent_refusal"], [])
    assert judged(answer(refusing("  "), body()), blind) == ([f"{PICTURE}: silent_refusal"], [])
    assert judged(answer(refusing(other), body()), blind) == ([f"{PICTURE}: refusal_names_no_engine"], [])
    # A second reason beside the engine is a fault of the file and may not hide behind it.
    assert judged(answer(refusing(ABSENT, other), body()), blind) == ([f"{PICTURE}: refusal_names_no_engine"], [])


def test_an_engine_in_the_search_path_may_not_be_called_absent() -> None:
    half = engine("/opt/tesseract", "eng")

    assert judged(answer(refusing(ABSENT), body()), half) == ([f"{PICTURE}: engine_called_absent"], [])


def test_without_an_engine_exactly_the_slots_of_the_picture_channel_may_be_missing() -> None:
    blind = engine(None)
    # The picture channel found its slot and refuses all the same: one of the two is wrong.
    both = picture(refused=[ABSENT])

    assert judged(answer(both, body()), blind) == ([f"{PICTURE}: other_slots_missing"], [])
    # Every other channel of the same entry owes the whole proof.
    assert judged(answer(refusing(ABSENT), body(missing=["body"])), blind) == ([f"{RAW}: missing"], [])
    assert judged(answer(refusing(ABSENT), body(refused=["not unpacked"])), blind) == ([f"{RAW}: refused"], [])


def test_an_entry_without_a_verdict_and_a_fault_outside_the_channels_are_complaints() -> None:
    blind = engine(None)

    assert judged(answer(refused=["the entry names no channel"]), blind) == (["the entry got no verdict"], [])
    assert judged(answer(refusing(ABSENT)), blind) == (["the entry got no verdict"], [])
    assert judged(answer(refusing(ABSENT), body(), missing=["third"]), blind) == (["the entry: missing"], [])
    assert judged(answer(refusing(ABSENT), body(), refused=["another"]), blind) == (["the entry: refused"], [])


def test_the_audit_asks_for_one_channel_and_a_named_open_finding_may_miss_its_slots() -> None:
    blind = engine(None)
    result = answer(refusing(ABSENT), body(missing=["body"]))

    # One channel alone: the fault of the other one belongs to the case of the other one.
    assert judged(result, blind, only=0) == ([], [f"{KEY}: {PICTURE}: {ABSENT}"])
    assert judged(result, blind, only=1) == ([f"{RAW}: missing"], [])
    # The named finding has to miss exactly what the list names, neither more nor less.
    assert judged(result, blind, only=1, expected=["body"]) == ([], [])
    assert judged(answer(refusing(ABSENT), body()), blind, only=1, expected=["body"]) == ([f"{RAW}: missing"], [])


@pytest.mark.parametrize("value", ["0", "true", "yes", " 1", "1 "])
def test_any_other_value_of_the_demand_is_a_complaint_with_the_name_of_the_variable(value: str) -> None:
    unclear = engine(None, PII_OCR_REQUIRED=value)

    problems, said = judged(answer(refusing(ABSENT), body()), unclear)

    assert len(problems) == 1
    assert "PII_OCR_REQUIRED" in problems[0]
    assert said == []


def test_an_empty_demand_is_none() -> None:
    assert judged(answer(refusing(ABSENT), body()), engine(None, PII_OCR_REQUIRED="", PII_IN_CONTAINER="0"))[0] == []


def test_no_complaint_and_no_warning_carries_a_value_of_the_entry() -> None:
    """The reasons come from the channel, so a reason that carries a value is put in on purpose."""
    leaking = f"tesseract read nothing from {VALUE}.png"
    half = engine("/opt/tesseract", "eng")

    problems, said = judged(answer(refusing(leaking), body()), half)
    red, _ = judged(answer(refusing(leaking), body(missing=["body"])), engine(None, PII_OCR_REQUIRED="1"))
    leaks = [number for number, text in enumerate([*said, *red]) if CANARY in text]

    assert problems == []
    assert len(said) == 1
    assert leaks == []
    assert red != []
    # What is left still says which class, which channel and why.
    assert said[0].startswith(f"{KEY}: {PICTURE}: tesseract read nothing from ")


# -- the engine, asked of the tool -------------------------------------------------------------


def told(code: int, out: str = "", err: str = "") -> Callable[..., subprocess.CompletedProcess[str]]:
    return lambda argv, **_: subprocess.CompletedProcess(argv, code, out, err)


def test_the_engine_is_asked_for_its_languages_and_no_answer_is_no_language(monkeypatch: pytest.MonkeyPatch) -> None:
    listed = 'List of available languages in "/data/" (2):\ndeu\nEng\n'
    state = rule().engine_state

    def stuck(argv: Sequence[str], **_: Any) -> None:
        raise subprocess.TimeoutExpired(argv, 1.0)

    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/tesseract")
    seen: dict[str, Any] = {}
    for name, run in {
        "stdout": told(0, listed),
        "stderr": told(0, "", listed),
        "exit": told(1, listed),
        "stuck": stuck,
    }.items():
        monkeypatch.setattr(subprocess, "run", run)
        seen[name] = state("tesseract")
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    absent = state("tesseract")

    both = ("/usr/bin/tesseract", frozenset({"deu", "eng"}))
    none = ("/usr/bin/tesseract", frozenset())
    assert seen == {"stdout": both, "stderr": both, "exit": none, "stuck": none}
    assert absent == (None, frozenset())


def test_the_judgment_asks_the_tool_of_the_channel_module_and_the_environment_of_the_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """judge() is the way the entry tests take: the forged tool is absent, whatever this machine carries."""
    module = proof()
    monkeypatch.setattr(module, "TESSERACT", "tesseract-not-here-04-38")
    reason = "tesseract-not-here-04-38 is not available, so this channel gives no verdict"
    result = answer(refusing(reason), body())

    for name in ("PII_OCR_REQUIRED", "PII_IN_CONTAINER"):
        monkeypatch.delenv(name, raising=False)
    with pytest.warns(rule().EngineRefusal, match=KEY):
        free = rule().judge(module, KEY, ENTRY, result)
    monkeypatch.setenv("PII_OCR_REQUIRED", "1")
    demanded = rule().judge(module, KEY, ENTRY, result)

    assert free == []
    assert demanded == [f"{PICTURE}: refused_where_required", f"{PICTURE}: missing"]


def test_the_rule_knows_the_picture_channel_of_the_table_by_its_name() -> None:
    """A picture channel under another name would be judged as if it needed no engine."""
    kinds = {str(one["kind"]) for item in classes().values() for one in item["proof"]}

    assert sorted(rule().PICTURE_KINDS) == ["embedded_image_ocr"]
    assert kinds >= rule().PICTURE_KINDS
    assert set(proof().CHANNELS) >= rule().PICTURE_KINDS


def test_nothing_in_the_rule_can_skip_a_case() -> None:
    def silent(source: str) -> list[str]:
        attributes = [node.attr for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Attribute)]
        return [name for name in attributes if name in SILENCERS]

    rule()

    assert silent(RULE.read_text(encoding="utf-8")) == []
    assert silent("pytest.skip('no engine')\n") == ["skip"]


# -- the guard in python.yml -------------------------------------------------------------------

PACKAGES: Final = ("tesseract-ocr", "tesseract-ocr-deu", "tesseract-ocr-eng")
DEMAND: Final = re.compile(r"^ {10}PII_OCR_REQUIRED: (['\"])1\1$", re.MULTILINE)
STEP: Final = re.compile(r"^ {6}- name: ", re.MULTILINE)
INSTALL: Final = re.compile(r"^ +(?:sudo )?apt-get install ([^\n]+)$", re.MULTILINE)


def guard_problems(source: str) -> list[str]:
    """Why the tests of python.yml would not demand the engine they have; empty is clean."""
    steps = STEP.split(source)[1:]
    tests = [at for at, step in enumerate(steps) if step.startswith("Tests\n")]
    installs = [
        at for at, step in enumerate(steps) if any(set(PACKAGES) <= set(line.split()) for line in INSTALL.findall(step))
    ]
    problems: list[str] = []
    if len(tests) != 1:
        return ["no single step named Tests"]
    if not DEMAND.search(steps[tests[0]].partition("        run: ")[0]):
        problems.append("the step Tests does not demand the engine")
    if not installs:
        problems.append("no step installs the engine with German and English")
    elif min(installs) > tests[0]:
        problems.append("the engine is installed after the tests")
    return problems


def test_python_yml_demands_the_engine_it_installs() -> None:
    assert guard_problems(repo_text(PYTHON_YML)) == []


def test_self_the_guard_rule_fires_without_the_demand_and_on_a_swapped_order() -> None:
    install = (
        "      - name: Install the OCR engine\n        run: |\n"
        "          sudo apt-get install -y tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng\n"
    )
    env = '        env:\n          PII_OCR_REQUIRED: "1"\n'
    run = "        run: |\n          uv run pytest\n"
    tests = "      - name: Tests\n"
    late = "        run: |\n          PII_OCR_REQUIRED=1 echo\n" + env

    assert guard_problems(install + tests + env + run) == []
    assert guard_problems(install + tests + run) == ["the step Tests does not demand the engine"]
    assert guard_problems(install + tests + env.replace("1", "0") + run) == [
        "the step Tests does not demand the engine"
    ]
    assert guard_problems(install + tests + late) == ["the step Tests does not demand the engine"]
    assert guard_problems(tests + env + run + install) == ["the engine is installed after the tests"]
    assert guard_problems(install.replace(" tesseract-ocr-deu", "") + tests + env + run) == [
        "no step installs the engine with German and English"
    ]
    assert guard_problems(install + env + run) == ["no single step named Tests"]


# -- the hygiene of this module ----------------------------------------------------------------


def test_no_assert_of_this_module_can_print_a_marker() -> None:
    values = [value for item in classes().values() for value in item["markers"].values()]
    source = Path(__file__).read_text(encoding="utf-8")

    assert leaky_zoo_asserts(source) == []
    assert [number for number, value in enumerate(values) if value in source] == []
