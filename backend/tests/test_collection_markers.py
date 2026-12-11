"""The skip rule for the container and linux markers, and the measurement helper (plan 02-07)."""

import json
import os
from pathlib import Path

import pytest

from tests.conftest import (
    SECRET,
    keeps_real_environment,
    needs_sandbox_probe,
    pytest_collection_modifyitems,
    record_measurement,
    skip_reason,
)


@pytest.mark.parametrize(
    ("markers", "platform", "env", "expected"),
    [
        (frozenset({"container"}), "linux", {}, "container only"),
        (frozenset({"container"}), "linux", {"PII_IN_CONTAINER": "0"}, "container only"),
        (frozenset({"container"}), "linux", {"PII_IN_CONTAINER": "1"}, None),
        (frozenset({"linux"}), "win32", {}, "linux only"),
        (frozenset({"linux"}), "linux", {}, None),
        (frozenset({"container", "linux"}), "win32", {"PII_IN_CONTAINER": "1"}, "linux only"),
        (frozenset(), "win32", {}, None),
        (frozenset({"parametrize"}), "win32", {}, None),
    ],
)
def test_skip_reason(markers: frozenset[str], platform: str, env: dict[str, str], expected: str | None) -> None:
    assert skip_reason(markers, platform, env) == expected


@pytest.mark.parametrize(
    ("env", "probed", "expected"),
    [
        ({"PII_IN_CONTAINER": "1"}, False, True),
        # Once per process is enough: a second call finds a state.
        ({"PII_IN_CONTAINER": "1"}, True, False),
        # Outside the image nothing is probed, not even while a state is missing.
        ({"PII_IN_CONTAINER": "0"}, False, False),
        ({}, False, False),
    ],
)
def test_needs_sandbox_probe(env: dict[str, str], probed: bool, expected: bool) -> None:
    # L-02-02: the gate of the runner reads probe.current(), and an unknown
    # state counts as a missing layer, so a container test process has to probe.
    assert needs_sandbox_probe(env, probed) is expected


def test_inside_the_container_nothing_is_swallowed() -> None:
    # Positive control: in the image (Linux, variable set) a test with both markers runs.
    assert skip_reason(frozenset({"container", "linux"}), "linux", {"PII_IN_CONTAINER": "1"}) is None


class FakeItem:
    """Just what the hook touches: iter_markers and add_marker."""

    def __init__(self, *names: str) -> None:
        self.marks = [getattr(pytest.mark, name).mark for name in names]
        self.added: list[pytest.MarkDecorator] = []

    def iter_markers(self) -> list[pytest.Mark]:
        return list(self.marks)

    def add_marker(self, marker: pytest.MarkDecorator) -> None:
        self.added.append(marker)


def test_the_hook_skips_exactly_the_marked_item(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PII_IN_CONTAINER", raising=False)
    marked = FakeItem("container")
    plain = FakeItem()
    pytest_collection_modifyitems(None, [marked, plain])  # type: ignore[arg-type]
    assert [mark.mark.name for mark in marked.added] == ["skip"]
    assert marked.added[0].mark.kwargs == {"reason": "container only"}
    assert plain.added == []


def test_record_measurement_merges_keys_atomically(tmp_path: Path) -> None:
    record_measurement("rss_kb", 1234, out_dir=tmp_path)
    record_measurement("frpc_environ_readable", False, out_dir=tmp_path)
    record_measurement("rss_kb", 2345, out_dir=tmp_path)
    data = json.loads((tmp_path / "measurements.json").read_text(encoding="utf-8"))
    assert data == {"frpc_environ_readable": False, "rss_kb": 2345}
    assert sorted(path.name for path in tmp_path.iterdir()) == ["measurements.json"]


# -- the AppAPI test environment (plan 02-16) ---------------------------------------------


def test_only_container_tests_keep_the_real_environment() -> None:
    assert keeps_real_environment(frozenset({"container"}))
    assert keeps_real_environment(frozenset({"container", "linux"}))
    # Every other test gets the test values, HP_SHARED_KEY removed.
    assert not keeps_real_environment(frozenset())
    assert not keeps_real_environment(frozenset({"linux"}))


def test_positive_control_an_ordinary_test_sees_the_test_values() -> None:

    assert os.environ["APP_SECRET"] == SECRET
    assert os.environ["APP_PORT"] == "23000"
    assert "HP_SHARED_KEY" not in os.environ
