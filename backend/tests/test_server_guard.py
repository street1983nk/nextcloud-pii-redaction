"""The network guard of the server process: the decision, the gates, and the controls in the image.

L-02-04 (owner 2026-12-11, from AR-02-04): the network tripwire of offline.py
runs in detection children and in tests only, never in the server, because an
audit hook there would break the connection to Nextcloud (T-02-44). The guard
of this plan is that tripwire with exactly one exception, the host and the port
of the configured Nextcloud address (``nc.nextcloud_target``).

Two things shape this file:

1. **An audit hook cannot be removed.** A test that installs it keeps it for the
   whole pytest process and breaks every later socket of the suite. So no test
   here installs the guard: the pure decision ``offline.decide`` is called
   directly, and the positive and the counter control run in
   ``tests/probes/server_guard_probe.py``, each in a process of its own.
2. **A fourth caller of ``main.main()`` must fall out.** The autouse fixture
   ``no_server_network_guard`` of conftest.py replaces the installation in every
   test. Two gates keep that cover honest: a text gate on the name of the
   installer and an AST gate on the files that call ``main.main()``.

Lines in the job log of the container part:

    SERVER-GUARD mode=<httpx|socket|control|bind> allowed=<n> blocked=<n>
        canary_allowed=<n> canary_foreign=<n> outcome=<allowed>/<foreign>
        wait=<ms> handshake=<n> claim=<bool> unix=<bool>
        bind=<numeric>,<named>,<named with listen_host> events=<names> error=<word>
    SERVER-GUARD-BENCH events=<n> plain_ms=<n> guard_ms=<n> extra_ms=<n>

The two outcome words and the wait are in the line since quick task 261219-d41:
without them run 50454766629 said canary_allowed=0 and nothing else, and the
artefact had to be downloaded to see that the connect had said "connected". A
word of this probe is never a secret, a port or a marker, always a fixed word.
"""

import ast
import functools
import importlib.util
import json
import subprocess
import sys
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from types import ModuleType
from typing import Final

import pytest

from pii_redaction_backend import offline
from tests.conftest import BACKEND_ROOT, record_measurement

PROBE: Final = Path(__file__).with_name("probes") / "server_guard_probe.py"
BENCH: Final = Path(__file__).with_name("probes") / "audit_bench.py"
PROBE_TIMEOUT_S: Final = 180
BENCH_EVENTS: Final = 100_000

# What the configured Nextcloud address stands for in the pure decisions below.
HOST: Final = "nextcloud.invalid"
PORT: Final = 8443

Target = Callable[[], tuple[str, int] | None]


def target() -> tuple[str, int] | None:
    """The configured Nextcloud address of these tests."""
    return HOST, PORT


def no_target() -> tuple[str, int] | None:
    """What nc.nextcloud_target answers for an empty or unreadable NEXTCLOUD_URL."""
    return None


def answering(host: str, port: int) -> Target:
    """A target function with these two values (a factory, so no closure reads a loop variable)."""

    def answer() -> tuple[str, int] | None:
        return host, port

    return answer


class Resolver:
    """A countable stand-in for offline._resolve_host: it gives its answers in order, the last one forever."""

    def __init__(self, *answers: Iterable[str]) -> None:
        self.answers = [frozenset(answer) for answer in answers]
        self.calls: list[tuple[str, int]] = []

    def __call__(self, host: str, port: int) -> frozenset[str]:
        self.calls.append((host, port))
        return self.answers[min(len(self.calls) - 1, len(self.answers) - 1)]


@pytest.fixture(autouse=True)
def _empty_resolution_cache() -> None:
    """Every decision test starts without a cached resolution; the cache lives in the module."""
    offline.forget_resolutions()


@pytest.fixture
def resolver(monkeypatch: pytest.MonkeyPatch) -> Resolver:
    """offline._resolve_host replaced by a counting stand-in; no decision test asks the real resolver."""
    fake = Resolver({"10.0.0.1"})
    monkeypatch.setattr(offline, "_resolve_host", fake)
    return fake


# -- the pure decision -------------------------------------------------------------------


def test_an_event_outside_the_network_events_never_asks_the_target() -> None:
    asked: list[str] = []

    def counting() -> tuple[str, int] | None:
        asked.append("asked")
        return HOST, PORT

    for event in ("open", "import", "exec", "socket.gethostbyaddr"):
        assert offline.decide(event, ("x",), counting) == offline.ALLOW, event
    assert asked == []


def test_a_name_lookup_of_the_configured_host_is_allowed() -> None:
    assert offline.decide("socket.getaddrinfo", (HOST, PORT, 0, 1, 0, 0), target) == offline.ALLOW


def test_a_name_lookup_is_compared_without_case_and_without_brackets() -> None:
    assert offline.decide("socket.getaddrinfo", ("NextCloud.INVALID", PORT), target) == offline.ALLOW
    assert offline.decide("socket.getaddrinfo", (b"nextcloud.invalid", PORT), target) == offline.ALLOW
    assert offline.decide("socket.getaddrinfo", ("[::1]", PORT), answering("::1", PORT)) == offline.ALLOW


def test_a_name_lookup_of_another_host_is_blocked() -> None:
    for host in ("example.org", "nextcloud.invalid.evil.test", "", None, 7, b"\xff\xfe"):
        assert offline.decide("socket.getaddrinfo", (host, PORT), target) == offline.BLOCK, host


def test_the_host_the_server_listens_on_may_be_resolved() -> None:
    """Without this the guard would stop the server from binding a named APP_HOST (T-02-44)."""
    args = ("app.internal", 10035, 0, 1, 0, 0)
    assert offline.decide("socket.getaddrinfo", args, target) == offline.BLOCK
    assert offline.decide("socket.getaddrinfo", args, target, listen_host="APP.internal") == offline.ALLOW


def test_a_connect_to_the_configured_address_is_allowed(resolver: Resolver) -> None:
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.ALLOW
    assert resolver.calls == [(HOST, PORT)]


def test_a_connect_to_an_ipv6_address_of_the_configured_host_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(offline, "_resolve_host", Resolver({"2001:db8::1"}))
    assert offline.decide("socket.connect", (object(), ("2001:db8::1", PORT, 0, 0)), target) == offline.ALLOW


def test_a_connect_to_another_port_of_the_same_machine_is_blocked(resolver: Resolver) -> None:
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", 9)), target) == offline.BLOCK
    # The port decides before any resolution: a foreign port is never resolved.
    assert resolver.calls == []


def test_a_connect_to_another_address_on_the_right_port_is_blocked(resolver: Resolver) -> None:
    assert offline.decide("socket.connect", (object(), ("10.0.0.9", PORT)), target) == offline.BLOCK
    # Once from the cache, once fresh: a stale stand must not break a real connection.
    assert resolver.calls == [(HOST, PORT), (HOST, PORT)]


def test_a_connect_without_a_readable_address_is_blocked(resolver: Resolver) -> None:
    for address in (None, (), ("10.0.0.1",), 42, (None, PORT), ("10.0.0.1", None)):
        assert offline.decide("socket.connect", (object(), address), target) == offline.BLOCK, address
    assert resolver.calls == []


def test_a_connect_to_a_unix_path_is_allowed() -> None:
    """HaRP and uvicorn talk over /tmp/exapp.sock; such a connection never leaves the host."""
    for address in ("/tmp/exapp.sock", b"/tmp/exapp.sock", "\0abstract"):  # noqa: S108 - the path AppAPI uses
        assert offline.decide("socket.connect", (object(), address), target) == offline.ALLOW, address
    # Also without a configured address, because it is not a network step.
    assert offline.decide("socket.connect", (object(), "/tmp/exapp.sock"), no_target) == offline.ALLOW  # noqa: S108


def test_the_three_remaining_events_are_always_blocked(resolver: Resolver) -> None:
    assert offline.decide("socket.sendto", (object(), (HOST, PORT)), target) == offline.BLOCK
    assert offline.decide("socket.gethostbyname", (HOST,), target) == offline.BLOCK
    assert offline.decide("urllib.Request", (f"https://{HOST}:{PORT}/", None, {}, "GET"), target) == offline.BLOCK
    assert resolver.calls == []


def test_without_a_configured_address_every_network_step_is_blocked() -> None:
    for event in sorted(offline.NETWORK_EVENTS):
        args = (HOST, PORT) if event == "socket.getaddrinfo" else (object(), (HOST, PORT))
        assert offline.decide(event, args, no_target) == offline.BLOCK, event


def test_a_target_without_a_host_or_a_usable_port_is_blocked() -> None:
    for host, port in (("", PORT), (HOST, 0), (HOST, -1)):
        found = offline.decide("socket.getaddrinfo", (HOST, PORT), answering(host, port))
        assert found == offline.BLOCK, (host, port)


# -- the resolution: a stale stand must not break the connection ---------------------------


def test_a_changed_ip_is_resolved_once_more_without_the_cache_and_then_allowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The counter control of T-02-44 over time: Docker hands Nextcloud another IP while the server runs."""
    fake = Resolver({"10.0.0.1"}, {"10.0.0.2"})
    monkeypatch.setattr(offline, "_resolve_host", fake)

    assert offline.decide("socket.connect", (object(), ("10.0.0.2", PORT)), target) == offline.ALLOW
    assert len(fake.calls) == 2, "the stale stand was not resolved again"
    # The fresh answer became the new stand: the next connect needs no resolution.
    assert offline.decide("socket.connect", (object(), ("10.0.0.2", PORT)), target) == offline.ALLOW
    assert len(fake.calls) == 2


def test_a_wrong_ip_is_resolved_again_only_once(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = Resolver({"10.0.0.1"})
    monkeypatch.setattr(offline, "_resolve_host", fake)

    assert offline.decide("socket.connect", (object(), ("10.0.0.9", PORT)), target) == offline.BLOCK
    assert len(fake.calls) == 2


def test_the_resolution_is_cached_for_a_while_and_keyed_by_the_raw_url(
    monkeypatch: pytest.MonkeyPatch, resolver: Resolver
) -> None:
    monkeypatch.setenv("NEXTCLOUD_URL", "https://first.invalid")
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.ALLOW
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.ALLOW
    assert len(resolver.calls) == 1

    monkeypatch.setenv("NEXTCLOUD_URL", "https://second.invalid")
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.ALLOW
    assert len(resolver.calls) == 2, "a changed NEXTCLOUD_URL answered from the old stand"


def test_an_old_cache_entry_is_not_used(monkeypatch: pytest.MonkeyPatch, resolver: Resolver) -> None:
    clock = iter([0.0, offline.RESOLVE_TTL_S + 1.0])
    monkeypatch.setattr(offline.time, "monotonic", lambda: next(clock))

    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.ALLOW
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.ALLOW
    assert len(resolver.calls) == 2


def test_a_resolution_that_answers_nothing_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(offline, "_resolve_host", Resolver(()))
    assert offline.decide("socket.connect", (object(), ("10.0.0.1", PORT)), target) == offline.BLOCK


def test_the_real_resolver_answers_for_loopback_and_not_for_an_invalid_name() -> None:
    """The positive control of the stand-in above: the real resolver really answers."""
    assert "127.0.0.1" in offline._resolve_host("127.0.0.1", 80)
    assert offline._resolve_host("no-such-host.invalid", 80) == frozenset()


# -- no test process carries the hook ------------------------------------------------------


def test_no_hook_is_installed_in_this_test_process() -> None:
    """What the gates below are about: this process must stay without the guard."""
    assert offline.guard_installed() is False


def test_the_fixture_that_keeps_the_installation_out_of_a_test_is_autouse() -> None:
    """Without autouse the central replacement would be switched off silently."""
    from tests import conftest

    marker = conftest.no_server_network_guard._fixture_function_marker
    assert marker.autouse is True
    assert conftest.no_server_network_guard.name == "no_server_network_guard"


def test_the_installation_of_the_server_is_replaced_in_a_test() -> None:
    from pii_redaction_backend import main
    from tests import conftest

    assert main.install_network_guard is conftest.no_guard
    assert offline.guard_installed() is False


# -- gate (a): who may name the installer --------------------------------------------------

GUARD_NAME: Final = "install_server_network_guard"
SCANNED_ROOTS: Final = (BACKEND_ROOT / "src", BACKEND_ROOT / "tests")
# offline.py defines it, main.py installs it in the server, the two probes
# install it in a process of their own, this file names it in the gates below.
MAY_NAME_THE_GUARD: Final = frozenset(
    {"offline.py", "main.py", "server_guard_probe.py", "audit_bench.py", "test_server_guard.py"}
)
# Only these call it; anywhere else the hook would stay in a process that keeps working.
MAY_CALL_THE_GUARD: Final = frozenset({"main.py", "server_guard_probe.py", "audit_bench.py"})
PROBE_FOLDER: Final = BACKEND_ROOT / "tests" / "probes"


def scanned_files() -> list[Path]:
    return sorted(path for root in SCANNED_ROOTS if root.is_dir() for path in root.rglob("*.py"))


def guard_calls(source: str) -> list[int]:
    """The lines where source calls the installer, by name or through a module."""
    found: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.Call):
            continue
        callee = node.func
        by_name = isinstance(callee, ast.Name) and callee.id == GUARD_NAME
        through_module = isinstance(callee, ast.Attribute) and callee.attr == GUARD_NAME
        if by_name or through_module:
            found.append(node.lineno)
    return found


def test_the_gate_reads_the_source_and_the_tests() -> None:
    names = {path.name for path in scanned_files()}
    assert {"offline.py", "main.py", "nc.py", "conftest.py", "server_guard_probe.py"} <= names


def test_only_five_files_name_the_installer_at_all() -> None:
    naming = {path.name for path in scanned_files() if GUARD_NAME in path.read_text(encoding="utf-8")}
    assert naming == MAY_NAME_THE_GUARD


def test_only_the_server_and_the_probes_call_the_installer() -> None:
    calling = [path for path in scanned_files() if guard_calls(path.read_text(encoding="utf-8"))]
    assert {path.name for path in calling} == MAY_CALL_THE_GUARD
    # The rule behind the list: the server, or a probe that is a process of its own.
    for path in calling:
        assert path.name == "main.py" or path.parent == PROBE_FOLDER, path


def test_this_gate_file_names_the_installer_without_calling_it() -> None:
    here = Path(__file__).read_text(encoding="utf-8")
    assert GUARD_NAME in here
    assert guard_calls(here) == []


def test_the_call_gate_fires_on_its_probes() -> None:
    assert guard_calls(f"{GUARD_NAME}(a, b)\n") == [1]
    assert guard_calls(f"offline.{GUARD_NAME}(a, b)\n") == [1]
    assert guard_calls(f"name = '{GUARD_NAME}'\n") == []
    assert guard_calls("offline.install_network_tripwire()\n") == []


# -- gate (b): a fourth caller of main.main() ----------------------------------------------
#
# Every file in this list is covered by the autouse fixture of conftest.py; a
# new one makes this test red until somebody takes it in knowingly.

MAIN_CALLERS: Final = frozenset({"test_main.py", "test_probe.py"})


def calls_main(source: str) -> list[int]:
    """The lines where source calls the entry point of the server, in either import form."""
    tree = ast.parse(source)
    imported = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "pii_redaction_backend.main"
        and any(alias.name == "main" for alias in node.names)
        for node in ast.walk(tree)
    )
    found: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        callee = node.func
        named_module = (
            isinstance(callee, ast.Attribute)
            and callee.attr == "main"
            and isinstance(callee.value, ast.Name)
            and callee.value.id == "main"
        )
        if named_module or (imported and isinstance(callee, ast.Name) and callee.id == "main"):
            found.append(node.lineno)
    return found


def main_callers(files: Iterable[Path]) -> list[str]:
    """The names of the files that call main.main()."""
    return sorted(path.name for path in files if calls_main(path.read_text(encoding="utf-8")))


def test_exactly_the_known_files_call_the_entry_point_of_the_server() -> None:
    found = main_callers(sorted((BACKEND_ROOT / "tests").rglob("*.py")))
    assert set(found) == MAIN_CALLERS, (
        f"these test files call main.main(): {found}. Each of them inherits whatever main() "
        "installs, and an audit hook cannot be removed. Take a new one in here only after "
        "checking that the autouse fixture no_server_network_guard covers it."
    )


def test_the_caller_gate_fires_on_its_probes() -> None:
    assert calls_main("from pii_redaction_backend import main\nmain.main()\n") == [2]
    assert calls_main("from pii_redaction_backend.main import main\nmain()\n") == [2]
    assert calls_main("from pii_redaction_backend import main\nmain.harden_process()\n") == []
    assert calls_main("from pii_redaction_backend.runner import runner\nrunner.main()\n") == []
    assert calls_main("text = 'main.main()'\n") == []


# -- the probes, each in a process of its own ------------------------------------------------


def number(answer: Mapping[str, object], key: str) -> int | None:
    """The value under key as a whole number, or None when it is none."""
    value = answer.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def extra_cost(plain: Mapping[str, object], guarded: Mapping[str, object]) -> int | None:
    """The milliseconds the guard costs for the audit events it does not decide."""
    before, after = number(plain, "ms"), number(guarded, "ms")
    return None if before is None or after is None else after - before


def ran_at_all(code: int, answer: Mapping[str, object]) -> list[str]:
    """What every mode is judged by first: the probe ran, answered, and asked the product for the address.

    ``target_source`` is ``nc`` once nc.py can be imported, which is always the
    case in the image; a probe that fell back to reading the variable itself
    would prove the guard but not that it guards ``nc.nextcloud_target``.
    """
    found: list[str] = []
    if code != 0:
        found.append(f"exit {code}")
    if answer.get("error"):
        found.append(f"error {answer['error']}")
    if answer.get("target_source") != "nc":
        found.append(f"the address came from {answer.get('target_source')}")
    return found


def probe_problems(code: int, answer: Mapping[str, object], mode: str) -> list[str]:
    """Why the control failed. Empty means: the one address came through and nothing else did."""
    found = ran_at_all(code, answer)
    if number(answer, "blocked") != 1:
        found.append(f"blocked {answer.get('blocked')} instead of 1")
    if number(answer, "canary_foreign") != 0:
        found.append(f"the foreign canary counted {answer.get('canary_foreign')} connections")
    allowed_connections = number(answer, "canary_allowed")
    if allowed_connections is None or allowed_connections < 1:
        found.append(f"the allowed canary counted {answer.get('canary_allowed')} connections")
    allowed_events = number(answer, "allowed")
    if allowed_events is None or allowed_events < 1:
        found.append(f"allowed {answer.get('allowed')}")
    if answer.get("foreign_outcome") == "answered":
        found.append("the foreign canary answered")
    if mode == "httpx":
        if number(answer, "handshake_status") != 200:
            found.append(f"handshake {answer.get('handshake_status')}")
        if answer.get("claim_ok") is not True:
            found.append("the claim did not come through")
    if mode == "socket":
        if answer.get("unix_allowed") is not True:
            found.append("a unix socket was not allowed")
        if answer.get("allowed_outcome") != "connected":
            found.append(f"the allowed address said {answer.get('allowed_outcome')}")
        if answer.get("foreign_outcome") != "blocked":
            found.append(f"the foreign port said {answer.get('foreign_outcome')}")
    return found


def control_problems(code: int, answer: Mapping[str, object]) -> list[str]:
    """Why the positive control cannot be read: without a guard both canaries have to be reachable.

    Without this run the 0 of the counter control would mean nothing: a canary
    nobody could have reached counts 0 for the wrong reason.
    """
    found = ran_at_all(code, answer)
    if answer.get("guard_installed") is not False:
        found.append("the control run installed the guard")
    if number(answer, "blocked") != 0:
        found.append(f"blocked {answer.get('blocked')} without a guard")
    allowed_connections = number(answer, "canary_allowed")
    if allowed_connections is None or allowed_connections < 1:
        found.append(f"the allowed canary counted {answer.get('canary_allowed')} connections")
    foreign_connections = number(answer, "canary_foreign")
    if foreign_connections is None or foreign_connections < 1:
        found.append(f"the foreign canary counted {answer.get('canary_foreign')} connections")
    if answer.get("foreign_outcome") != "connected":
        found.append(f"the foreign port said {answer.get('foreign_outcome')}")
    return found


def bind_problems(code: int, answer: Mapping[str, object]) -> list[str]:
    """Why the listening side is not proven: the server has to be able to bind its own port.

    uvicorn binds APP_HOST after the guard is installed. A numeric host is bound
    without any resolution; a named one is resolved, and the middle word is the
    measured risk: without listen_host the guard would stop the start. The third
    word is the remedy at work.
    """
    found = ran_at_all(code, answer)
    if answer.get("guard_installed") is not True:
        found.append("the bind run installed no guard")
    if answer.get("bind_numeric") != "bound":
        found.append(f"a numeric host said {answer.get('bind_numeric')}")
    if answer.get("bind_named_without") != "blocked":
        found.append(f"a named host without listen_host said {answer.get('bind_named_without')}")
    if answer.get("bind_named_with") != "bound":
        found.append(f"a named host with listen_host said {answer.get('bind_named_with')}")
    return found


def bench_problems(code: int, answer: Mapping[str, object], mode: str) -> list[str]:
    """Why the cost measurement cannot be read: a broken run, a wrong count, or a guard that woke up."""
    found: list[str] = []
    if code != 0:
        found.append(f"exit {code}")
    if number(answer, "events") != BENCH_EVENTS:
        found.append(f"events {answer.get('events')}")
    if number(answer, "ms") is None:
        found.append("no milliseconds")
    if number(answer, "target_calls") != 0:
        found.append(f"the guard asked the target {answer.get('target_calls')} times")
    if answer.get("guard_installed") is not (mode == "guard"):
        found.append(f"guard_installed {answer.get('guard_installed')} in mode {mode}")
    return found


def test_the_evaluation_of_a_probe_answer_judges_made_up_values() -> None:
    good: dict[str, object] = {
        "mode": "httpx",
        "target_source": "nc",
        "allowed": 4,
        "blocked": 1,
        "canary_allowed": 2,
        "canary_foreign": 0,
        "handshake_status": 200,
        "claim_ok": True,
        "error": "",
    }
    assert probe_problems(0, good, "httpx") == []
    assert probe_problems(1, good, "httpx") == ["exit 1"]
    assert probe_problems(0, {**good, "blocked": 0}, "httpx") == ["blocked 0 instead of 1"]
    assert probe_problems(0, {**good, "blocked": 2}, "httpx") == ["blocked 2 instead of 1"]
    assert probe_problems(0, {**good, "canary_foreign": 1}, "httpx") == ["the foreign canary counted 1 connections"]
    assert probe_problems(0, {**good, "canary_allowed": 0}, "httpx") == ["the allowed canary counted 0 connections"]
    assert probe_problems(0, {**good, "allowed": 0}, "httpx") == ["allowed 0"]
    assert probe_problems(0, {**good, "handshake_status": 401}, "httpx") == ["handshake 401"]
    assert probe_problems(0, {**good, "claim_ok": False}, "httpx") == ["the claim did not come through"]
    assert probe_problems(0, {"error": "no-answer"}, "httpx")[0] == "error no-answer"
    assert probe_problems(0, {**good, "foreign_outcome": "answered"}, "httpx") == ["the foreign canary answered"]
    lower: dict[str, object] = {
        **good,
        "mode": "socket",
        "unix_allowed": True,
        "allowed_outcome": "connected",
        "foreign_outcome": "blocked",
    }
    assert probe_problems(0, lower, "socket") == []
    assert probe_problems(0, {**lower, "unix_allowed": False}, "socket") == ["a unix socket was not allowed"]
    assert probe_problems(0, {**lower, "allowed_outcome": "blocked"}, "socket") == ["the allowed address said blocked"]
    assert probe_problems(0, {**lower, "foreign_outcome": "connected"}, "socket") == ["the foreign port said connected"]


def test_the_evaluation_of_the_positive_control_judges_made_up_values() -> None:
    good: dict[str, object] = {
        "mode": "control",
        "target_source": "nc",
        "guard_installed": False,
        "blocked": 0,
        "canary_allowed": 1,
        "canary_foreign": 1,
        "foreign_outcome": "connected",
        "error": "",
    }
    assert control_problems(0, good) == []
    assert control_problems(0, {**good, "canary_foreign": 0}) == ["the foreign canary counted 0 connections"]
    assert control_problems(0, {**good, "blocked": 1}) == ["blocked 1 without a guard"]
    assert control_problems(0, {**good, "guard_installed": True}) == ["the control run installed the guard"]
    assert control_problems(0, {**good, "foreign_outcome": "blocked"}) == ["the foreign port said blocked"]


@functools.cache
def probe_module() -> ModuleType:
    """tests/probes/server_guard_probe.py as a module, loaded once per session.

    Importing it installs nothing: the guard goes in inside _run, which only the
    processes of the controls above ever reach. So a function of the probe can be
    looked at from here without breaking a single socket of this suite.
    """
    spec = importlib.util.spec_from_file_location("server_guard_probe_read_only", PROBE)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_wait_for_a_canary_nobody_reached_counts_nothing() -> None:
    """The counter check to the named moment of the control run: a wait finds a count, it never makes one.

    Since quick task 261219-d41 the control run waits for the count of every
    canary its connect reached, because connect() returns before the serving
    thread counts (run 50454766629: allowed_outcome=connected, canary_allowed=0).
    This case comes from the other direction: nobody connects, the whole limit is
    waited, and the counter stands at 0 all the same.
    """
    module = probe_module()
    canary = module.Canary()
    try:
        waited = module._wait_for_connections([canary], 1, module.CANARY_WAIT_S)
    finally:
        canary.stop()

    assert canary.connections == 0
    assert waited >= module.CANARY_WAIT_S
    # The whole probe still has to end inside the limit the test above gives it.
    assert module.CANARY_WAIT_S < PROBE_TIMEOUT_S


def test_the_wait_finds_the_count_of_a_connect_without_burning_its_limit() -> None:
    """The other half of the same question: a wait that always ran to the end would pass the case above."""
    module = probe_module()
    canary = module.Canary()
    try:
        outcome = module._plain_connect(canary.port)
        waited = module._wait_for_connections([canary], 1, module.CANARY_WAIT_S)
    finally:
        canary.stop()

    assert outcome == "connected"
    assert canary.connections == 1
    assert waited < module.CANARY_WAIT_S


def test_the_line_of_the_job_log_carries_both_outcome_words_and_the_wait() -> None:
    """Without them run 50454766629 said canary_allowed=0 and the reason only stood in the artefact."""
    line = guard_line(
        {
            "mode": "control",
            "allowed": 3,
            "blocked": 0,
            "canary_allowed": 0,
            "canary_foreign": 1,
            "allowed_outcome": "connected",
            "foreign_outcome": "connected",
            "canary_wait_ms": 0,
            "error": "",
        }
    )

    assert "outcome=connected/connected" in line
    # A measured 0 is a number in the line, never a dash.
    assert "wait=0 " in line
    assert "outcome=-/- " in guard_line({"mode": "bind"})
    assert "wait=- " in guard_line({"mode": "bind"})


def test_the_evaluation_of_the_listening_side_judges_made_up_values() -> None:
    good: dict[str, object] = {
        "mode": "bind",
        "target_source": "nc",
        "guard_installed": True,
        "bind_numeric": "bound",
        "bind_named_without": "blocked",
        "bind_named_with": "bound",
        "error": "",
    }
    assert bind_problems(0, good) == []
    assert bind_problems(0, {**good, "bind_numeric": "blocked"}) == ["a numeric host said blocked"]
    assert bind_problems(0, {**good, "bind_named_with": "blocked"}) == ["a named host with listen_host said blocked"]
    assert bind_problems(0, {**good, "bind_named_without": "bound"}) == ["a named host without listen_host said bound"]


def test_the_evaluation_of_a_bench_answer_judges_made_up_values() -> None:
    good: dict[str, object] = {"events": BENCH_EVENTS, "ms": 42, "target_calls": 0, "guard_installed": True}
    assert bench_problems(0, good, "guard") == []
    assert bench_problems(0, {**good, "guard_installed": False}, "plain") == []
    assert bench_problems(0, good, "plain") == ["guard_installed True in mode plain"]
    assert bench_problems(2, good, "guard") == ["exit 2"]
    assert bench_problems(0, {**good, "events": 5}, "guard") == ["events 5"]
    assert bench_problems(0, {**good, "ms": None}, "guard") == ["no milliseconds"]
    assert bench_problems(0, {**good, "target_calls": 3}, "guard") == ["the guard asked the target 3 times"]


def test_the_bench_numbers_are_read_as_a_difference() -> None:
    assert extra_cost({"ms": 120}, {"ms": 200}) == 80
    assert extra_cost({"ms": 200}, {"ms": 120}) == -80
    assert extra_cost({}, {"ms": 200}) is None


def _answer(out: Path) -> dict[str, object]:
    """The answer of a probe; a missing file is a finding, never a silent note."""
    try:
        return json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"error": "no-answer"}


def run_probe(script: Path, out: Path, mode: str) -> tuple[int, dict[str, object]]:
    result = subprocess.run(  # noqa: S603 - a fixed interpreter and a script of this repository
        [sys.executable, "-I", str(script), str(out), mode],
        check=False,
        timeout=PROBE_TIMEOUT_S,
    )
    return result.returncode, _answer(out)


def guard_line(answer: Mapping[str, object]) -> str:
    events = answer.get("events")
    names = ",".join(str(name) for name in events) if isinstance(events, list) else ""
    # A 0 here is a measured number and not a missing one, so it is not read as absent.
    waited = answer.get("canary_wait_ms")
    return (
        f"SERVER-GUARD mode={answer.get('mode')} allowed={answer.get('allowed')} "
        f"blocked={answer.get('blocked')} canary_allowed={answer.get('canary_allowed')} "
        f"canary_foreign={answer.get('canary_foreign')} "
        f"outcome={answer.get('allowed_outcome') or '-'}/{answer.get('foreign_outcome') or '-'} "
        f"wait={waited if waited is not None else '-'} handshake={answer.get('handshake_status')} "
        f"claim={answer.get('claim_ok')} unix={answer.get('unix_allowed')} "
        f"bind={answer.get('bind_numeric')},{answer.get('bind_named_without')},{answer.get('bind_named_with')} "
        f"events={names or '-'} error={answer.get('error') or '-'}"
    )


def bench_line(plain: Mapping[str, object], guarded: Mapping[str, object]) -> str:
    return (
        f"SERVER-GUARD-BENCH events={plain.get('events')} plain_ms={plain.get('ms')} "
        f"guard_ms={guarded.get('ms')} extra_ms={extra_cost(plain, guarded)}"
    )


def _say(capsys: pytest.CaptureFixture[str], text: str) -> None:
    with capsys.disabled():
        print()
        print(text)


@pytest.mark.container
@pytest.mark.linux
def test_the_guard_lets_the_nextcloud_address_through_and_nothing_else(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The controls in the image, each in a process of its own: the hook they install dies with them.

    httpx: the product client (nc.new_client), the product path and the product
    headers reach the canary that NEXTCLOUD_URL names, the handshake and a claim
    included, while the same call at another port of the same machine is blocked.
    socket: the same decision one layer lower, plus the AF_UNIX connection that
    HaRP needs. Both probes count every network audit event, so ``allowed`` is a
    measured number and not the absence of one.
    """
    answers: dict[str, dict[str, object]] = {}
    problems: dict[str, list[str]] = {}
    judges: Mapping[str, Callable[[int, Mapping[str, object]], list[str]]] = {
        "httpx": lambda code, answer: probe_problems(code, answer, "httpx"),
        "socket": lambda code, answer: probe_problems(code, answer, "socket"),
        "control": control_problems,
        "bind": bind_problems,
    }
    for mode, judge in judges.items():
        code, answer = run_probe(PROBE, tmp_path / f"server-guard-{mode}.json", mode)
        _say(capsys, guard_line(answer))
        answers[mode] = {**answer, "exit": code}
        problems[mode] = judge(code, answer)

    plain_code, plain = run_probe(BENCH, tmp_path / "bench-plain.json", "plain")
    guard_code, guarded = run_probe(BENCH, tmp_path / "bench-guard.json", "guard")
    _say(capsys, bench_line(plain, guarded))

    record_measurement(
        "gap_l_02_04",
        {
            **answers,
            "bench": {
                "events": plain.get("events"),
                "plain_ms": plain.get("ms"),
                "guard_ms": guarded.get("ms"),
                "extra_ms": extra_cost(plain, guarded),
                "exit": [plain_code, guard_code],
            },
        },
    )
    report = "\n".join([*(guard_line(answer) for answer in answers.values()), bench_line(plain, guarded)])
    assert problems == {"httpx": [], "socket": [], "control": [], "bind": []}, report
    assert bench_problems(plain_code, plain, "plain") == [], report
    assert bench_problems(guard_code, guarded, "guard") == [], report
