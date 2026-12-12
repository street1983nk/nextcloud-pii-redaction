"""No canary value ever stands in the clear in a log, an answer file or an artifact (L-02-15, AR-02-15).

Three gates, all of them with a positive control, because a search that finds
nothing proves nothing on its own:

    plaintext_hits()   the search itself: it finds a value that is put into a
                       text, and reports 0 for a text without one. Every claim
                       "no plaintext" in this plan rests on this function, so it
                       is checked against a text with the value inserted first.
    canary_readers()   an AST gate over backend/tests and ci/: only
                       tests/canaries.py may read one of the three canary
                       variables from the process environment. It knows two
                       shapes, a literal name and a key the scan cannot read
                       (the old _canaries() looped over CANARY_VARIABLES), and a
                       self test fires each of them at a changed real source.
    the form of an assert
                       pytest prints every expression of a failing assert line.
                       A test with prepared values shows that the prescribed
                       form (truth value on the line, digests only in the
                       message) keeps both values out of the report.

The scan reads the sources, never the environment: this module performs no
environment access of its own, so the gate has nothing to find here.
"""

import ast
import re
from collections.abc import Iterable
from pathlib import Path

import pytest

from tests import canaries
from tests.conftest import BACKEND_ROOT, OUT_DIR, REPO_ROOT

TESTS = BACKEND_ROOT / "tests"
CI = REPO_ROOT / "ci"
CANARIES = TESTS / "canaries.py"
PHASE = REPO_ROOT / ".planning" / "phases" / "02-sicherer-dateieingang-und-kindprozess-sandbox"
MEASUREMENTS = PHASE / "02-MEASUREMENTS.json"
# What the environment is read with; os.environ[k], .get(k), .setdefault(k), .pop(k) and os.getenv(k).
ENVIRON_READERS = ("get", "setdefault", "pop")
# The shape the canaries had until this plan: derivable from the run number of the job.
OLD_SHAPES = ("canary-app-{run}", "canary-hp-{run}", "canary-key-{run}")
RUN_IN_URL = re.compile(r"actions/runs/(\d+)")
# Prepared values for the form of the assert; known to this test only.
PREPARED_LEFT = "prepared-left-not-real"
PREPARED_RIGHT = "prepared-right-not-real"
LEFT_NAME = "PII_PREPARED_LEFT"
RIGHT_NAME = "PII_PREPARED_RIGHT"


# -- the search ------------------------------------------------------------------------------


def plaintext_hits(haystack: str | bytes, values: Iterable[str]) -> int:
    """How often one of the values stands in the clear in a text; 0 is the gate, and it is controlled."""
    blob = haystack if isinstance(haystack, bytes) else haystack.encode(errors="replace")
    # An empty value would count every position: it is not a value and never a hit.
    return sum(blob.count(value.encode()) for value in values if value)


def test_the_search_finds_an_inserted_value_and_nothing_else() -> None:
    values = [PREPARED_LEFT, PREPARED_RIGHT]

    # Positive control: without this line a result of 0 would only mean the search is blind.
    assert plaintext_hits(f"JAIL-READ control=read key={PREPARED_LEFT}", values) == 1
    assert plaintext_hits(f"{PREPARED_RIGHT} and {PREPARED_RIGHT}".encode(), values) == 2
    assert plaintext_hits(f"{PREPARED_LEFT} {PREPARED_RIGHT}", values) == 2
    assert plaintext_hits("JAIL-READ profile=detect control=read canary_hits=0", values) == 0
    assert plaintext_hits(canaries.digest(PREPARED_LEFT), values) == 0
    # An empty string is no value: it must not turn every text into a hit.
    assert plaintext_hits("anything", ["", PREPARED_LEFT]) == 0


# -- the digests -----------------------------------------------------------------------------


def test_the_digest_is_short_stable_and_tells_two_values_apart() -> None:
    first = canaries.digest(PREPARED_LEFT)

    assert len(first) == canaries.DIGEST_CHARS
    assert first == canaries.digest(PREPARED_LEFT)
    assert first != canaries.digest(PREPARED_RIGHT)
    assert canaries.digests([PREPARED_RIGHT, PREPARED_LEFT, PREPARED_LEFT]) == sorted(
        {first, canaries.digest(PREPARED_RIGHT)}
    )


# -- the form of a failing comparison --------------------------------------------------------


def _compare_in_the_prescribed_form() -> None:
    """Exactly the form test_container_smoke.py uses: the truth value on the line, the digests in the message."""
    same, _, _ = canaries.matches_environment(LEFT_NAME, RIGHT_NAME)
    assert same, canaries.mismatch_message(LEFT_NAME, RIGHT_NAME)


def test_a_failing_comparison_shows_digests_and_no_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LEFT_NAME, PREPARED_LEFT)
    monkeypatch.setenv(RIGHT_NAME, PREPARED_RIGHT)

    with pytest.raises(AssertionError) as caught:
        _compare_in_the_prescribed_form()

    report = str(caught.value)
    # Positive control of the measurement: the values are in the environment of this test,
    # the search knows them, and it still finds none of them in what pytest would print.
    assert plaintext_hits(report, [PREPARED_LEFT, PREPARED_RIGHT]) == 0
    assert canaries.digest(PREPARED_LEFT) in report
    assert canaries.digest(PREPARED_RIGHT) in report
    assert LEFT_NAME in report
    assert RIGHT_NAME in report


def test_the_same_values_compare_equal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(LEFT_NAME, PREPARED_LEFT)
    monkeypatch.setenv(RIGHT_NAME, PREPARED_LEFT)

    same, left, right = canaries.matches_environment(LEFT_NAME, RIGHT_NAME)

    assert same
    assert left == right == canaries.digest(PREPARED_LEFT)


def test_a_missing_variable_fails_with_the_name_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(LEFT_NAME, raising=False)
    monkeypatch.setenv(RIGHT_NAME, PREPARED_RIGHT)

    with pytest.raises(pytest.fail.Exception, match=LEFT_NAME) as caught:
        canaries.matches_environment(LEFT_NAME, RIGHT_NAME)

    assert plaintext_hits(str(caught.value), [PREPARED_RIGHT]) == 0


def test_the_three_values_fail_loudly_when_the_workflow_set_none(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in canaries.CANARY_VARIABLES:
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(pytest.fail.Exception, match="PII_CANARY_SECRET, PII_CANARY_HP, PII_CANARY_KEY"):
        canaries.values()
    with pytest.raises(pytest.fail.Exception, match="PII_CANARY_SECRET"):
        canaries.secret()


# -- the AST gate ----------------------------------------------------------------------------


def _is_environ(node: ast.expr) -> bool:
    """os.environ, environ or anything.environ: the mapping of the process environment."""
    if isinstance(node, ast.Attribute):
        return node.attr == "environ"
    return isinstance(node, ast.Name) and node.id == "environ"


def _is_getenv(node: ast.expr) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr == "getenv"
    return isinstance(node, ast.Name) and node.id == "getenv"


def _environ_key(node: ast.AST) -> ast.expr | None:
    """The key expression of one read of the environment, or None for every other node."""
    if isinstance(node, ast.Subscript) and _is_environ(node.value):
        return node.slice
    if isinstance(node, ast.Call) and node.args:
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr in ENVIRON_READERS and _is_environ(func.value):
            return node.args[0]
        if _is_getenv(func):
            return node.args[0]
    return None


def _knows_the_names(tree: ast.Module) -> bool:
    """The file names CANARY_VARIABLES, as a name of its own or through the module: it can loop over them."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == "CANARY_VARIABLES":
            return True
        if isinstance(node, ast.Attribute) and node.attr == "CANARY_VARIABLES":
            return True
    return False


def environment_findings(source: str) -> list[str]:
    """Reads of a canary value from the environment: by its name, or with a key the scan cannot read."""
    tree = ast.parse(source)
    loops_over_the_names = _knows_the_names(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        key = _environ_key(node)
        if key is None:
            continue
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            if key.value in canaries.CANARY_VARIABLES:
                found.append(f"reads {key.value} from the environment")
        elif loops_over_the_names:
            found.append(f"reads the environment with a key the scan cannot read: {ast.unparse(key)}")
    return found


def canary_readers(files: Iterable[Path]) -> list[str]:
    """Every file but tests/canaries.py that reads a canary value out of the environment."""
    found: list[str] = []
    for path in sorted(files):
        if path.resolve() == CANARIES.resolve():
            continue
        for finding in environment_findings(path.read_text(encoding="utf-8")):
            found.append(f"{path.name}: {finding}")
    return found


def _scanned() -> list[Path]:
    tests = sorted(TESTS.rglob("*.py"))
    scripts = sorted(CI.rglob("*.py"))
    # Positive control of the scan: both folders really were walked.
    assert len(tests) > 40, len(tests)
    assert len(scripts) > 5, len(scripts)
    return tests + scripts


def test_only_the_single_read_site_reads_a_canary_value() -> None:
    assert canary_readers(_scanned()) == []


def test_no_other_file_even_names_a_canary_variable() -> None:
    """A second check beside the AST gate, and deliberately not its pattern: a plain text search."""
    mine = {CANARIES.resolve(), Path(__file__).resolve()}
    named = {
        path.name: hits
        for path in _scanned()
        if path.resolve() not in mine
        and (hits := plaintext_hits(path.read_text(encoding="utf-8"), canaries.CANARY_VARIABLES))
    }

    assert named == {}
    # Positive control: the search does find the names where they stand.
    assert plaintext_hits(CANARIES.read_text(encoding="utf-8"), canaries.CANARY_VARIABLES) >= len(
        canaries.CANARY_VARIABLES
    )


def test_the_one_comparison_names_the_server_secret_and_the_canary() -> None:
    assert canaries.SERVER_SECRET_PAIR[0] == "APP_SECRET"
    assert canaries.SERVER_SECRET_PAIR[1] in canaries.CANARY_VARIABLES


def test_the_single_read_site_is_the_only_exception() -> None:
    source = CANARIES.read_text(encoding="utf-8")

    # Positive control: the gate does see this file; canary_readers lets it pass by path only.
    assert environment_findings(source) != []
    assert canary_readers([CANARIES]) == []


def test_self_the_gate_fires_at_a_literal_name() -> None:
    source = (TESTS / "test_container_smoke.py").read_text(encoding="utf-8")
    assert environment_findings(source) == []

    # The comparison this plan removed, put back as it stood on 11.12.2026.
    old = '    assert os.environ["APP_SECRET"] == os.environ["PII_CANARY_SECRET"]\n'
    back = f"{source}\n\ndef test_old() -> None:\n{old}"

    assert environment_findings(back) == ["reads PII_CANARY_SECRET from the environment"]
    assert environment_findings(source + '\nx = os.environ.get("PII_CANARY_HP")\n') == [
        "reads PII_CANARY_HP from the environment"
    ]
    assert environment_findings(source + '\nx = os.getenv("PII_CANARY_KEY")\n') == [
        "reads PII_CANARY_KEY from the environment"
    ]


def test_self_the_gate_fires_at_a_key_it_cannot_read() -> None:
    source = (TESTS / "test_jail_container.py").read_text(encoding="utf-8")
    assert environment_findings(source) == []

    # The _canaries() of 11.12.2026: a loop variable as the key, invisible to a gate that knows only literals.
    back = (
        f'{source}\n\nCANARY_VARIABLES = ("A", "B")\n\n\ndef _canaries() -> list[str]:\n'
        "    missing = [name for name in CANARY_VARIABLES if not os.environ.get(name)]\n"
        "    return missing or [os.environ[name] for name in CANARY_VARIABLES]\n"
    )

    assert environment_findings(back) == [
        "reads the environment with a key the scan cannot read: name",
        "reads the environment with a key the scan cannot read: name",
    ]
    # Without the names in the file the same two reads are no finding: they are no canary loop.
    assert environment_findings("import os\n\nfor name in ('A',):\n    x = os.environ[name]\n") == []


def test_the_scan_ignores_a_name_in_a_string_or_a_comment() -> None:
    assert environment_findings('text = \'os.environ["PII_CANARY_SECRET"]\'\n# os.environ["PII_CANARY_HP"]\n') == []
    assert environment_findings('import os\n\nx = os.environ["APP_SECRET"]\n') == []


# -- the measurement files carry no derivable old value ---------------------------------------


def derivable_values(text: str) -> list[str]:
    """The canaries of the runs a text names: until this plan they followed the run number."""
    runs = sorted(set(RUN_IN_URL.findall(text)))
    return [shape.format(run=run) for run in runs for shape in OLD_SHAPES]


def test_no_measurement_file_carries_a_derivable_old_canary() -> None:
    files = [MEASUREMENTS, *sorted(OUT_DIR.glob("*.json"))]
    texts = {path: path.read_text(encoding="utf-8") for path in files if path.exists()}
    assert MEASUREMENTS in texts, MEASUREMENTS
    values = derivable_values("".join(texts.values()))
    # Positive control: the files name runs at all, so the list is not empty by accident.
    assert len(values) >= len(OLD_SHAPES), values

    assert {path.name: plaintext_hits(text, values) for path, text in texts.items()} == dict.fromkeys(
        (path.name for path in texts), 0
    )
    # Positive control of the search on this very text: one value put in is found once.
    assert plaintext_hits(texts[MEASUREMENTS] + values[0], values) == 1
