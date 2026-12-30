"""The AppAPI contract of the application: lifecycle routes, auth, shutdown."""

import asyncio
import json
import logging
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from pii_redaction_backend import companion, main, nc, offline, settings
from pii_redaction_backend.runner.runner import Runner
from tests.conftest import real_install_network_guard, signed_headers
from tests.test_server_guard import GUARD_NAME


def _paths(test_client: TestClient) -> list[str]:
    return [getattr(route, "path", "") for route in test_client.app.routes]  # pyright: ignore[reportAttributeAccessIssue]


def test_heartbeat_answers_without_authentication(client: TestClient) -> None:
    # AppAPI and the Docker HEALTHCHECK call it without a signature.
    response = client.get("/heartbeat")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_the_lifecycle_routes_exist_once(client: TestClient) -> None:
    paths = _paths(client)

    for path in ("/heartbeat", "/init", "/enabled"):
        assert paths.count(path) == 1, path


def test_entering_the_lifespan_twice_registers_the_routes_once() -> None:
    with TestClient(main.APP):
        pass
    with TestClient(main.APP) as second:
        assert _paths(second).count("/enabled") == 1


def test_an_unsigned_request_is_refused(client: TestClient) -> None:
    assert client.get("/status").status_code == 401


@pytest.mark.parametrize(
    "headers",
    [
        signed_headers(secret="wrong"),  # noqa: S106 - a deliberately wrong test value
        signed_headers(app_id="another_app"),
        {key: value for key, value in signed_headers().items() if key != "EX-APP-VERSION"},
    ],
    ids=["wrong secret", "foreign app id", "no version header"],
)
def test_a_badly_signed_request_is_refused(client: TestClient, headers: dict[str, str]) -> None:
    assert client.get("/status", headers=headers).status_code == 401


def test_a_signed_status_request_answers_with_codes_and_numbers(client: TestClient) -> None:
    response = client.get("/status", headers=signed_headers())

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"version", "ready", "companion", "busy", "lastChild", "sandbox"}
    assert body["version"] == "0.1.0"
    assert body["ready"] is True
    assert body["companion"] in {"ok", "missing", "unknown"}
    assert body["busy"] is False


def test_status_is_not_ready_once_the_runner_has_ended(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ends(_self: Runner, _stop: asyncio.Event) -> None:
        return

    monkeypatch.setattr(Runner, "run", ends)
    with TestClient(main.APP) as running:
        assert running.get("/status", headers=signed_headers()).json()["ready"] is False


@pytest.mark.parametrize("error", [None, RuntimeError])
def test_the_end_of_the_runner_is_in_the_log_and_a_shutdown_is_not(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], error: type[Exception] | None
) -> None:
    """The admin section sends the admin to this log (ExAppService::determineState)."""

    async def ends(_self: Runner, _stop: asyncio.Event) -> None:
        if error is not None:
            raise error

    def ended() -> list[tuple[str, object]]:
        # The start routes every line to stdout (logs.configure), past caplog.
        lines = [json.loads(text) for text in capsys.readouterr().out.splitlines()]
        assert "stopped" in [line["msg"] for line in lines]
        return [(line["level"], line.get("exc_type")) for line in lines if line["msg"] == "runner has ended"]

    with TestClient(main.APP) as running:
        running.get("/heartbeat")
    assert ended() == []

    monkeypatch.setattr(Runner, "run", ends)
    with TestClient(main.APP) as running:
        running.get("/heartbeat")
    assert ended() == [("error", None if error is None else error.__name__)]


def test_the_end_of_the_lifespan_ends_a_handshake_under_way(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    async def stop() -> None:
        calls.append("stop")

    monkeypatch.setattr(companion, "stop", stop)
    with TestClient(main.APP):
        assert calls == []
    assert calls == ["stop"]


def test_the_runner_starts_with_the_lifespan_and_stops_with_it() -> None:
    with TestClient(main.APP) as running:
        worker = running.app.state.runner  # pyright: ignore[reportAttributeAccessIssue]
        assert isinstance(worker, Runner)
        names = {task.get_name() for task in main._TASKS}
        assert {"runner", "companion"} <= names
    assert main.APP.state.runner is None
    assert not main._TASKS


def test_init_acknowledges_at_once(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # The default /init hands the work to a background task that reports progress
    # to Nextcloud; the test holds only the immediate answer.
    monkeypatch.setattr("nc_py_api.ex_app.integration_fastapi.fetch_models_task", lambda *_args: None)

    response = client.post("/init", headers=signed_headers())

    assert response.status_code == 200
    assert response.json() == {}


def test_the_enabled_route_reaches_the_handler(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    async def unregister(_nc: object) -> None:
        calls.append("unregister")

    monkeypatch.setattr(settings, "unregister", unregister)

    response = client.put("/enabled?enabled=1", headers=signed_headers())

    assert response.status_code == 200
    assert response.json() == {"error": ""}
    assert calls == ["unregister"]


class _FakeSettingsApi:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.unregistered: list[str] = []

    async def unregister_form(self, form_id: str) -> None:
        if self.fail:
            raise RuntimeError("nextcloud is down")
        self.unregistered.append(form_id)


def _fake_nc(api: _FakeSettingsApi) -> Any:
    return SimpleNamespace(ui=SimpleNamespace(settings=api))


async def test_enabling_and_disabling_both_remove_the_form_of_earlier_builds() -> None:
    api = _FakeSettingsApi()

    assert await main.enabled_handler(True, _fake_nc(api)) == ""
    assert await main.enabled_handler(False, _fake_nc(api)) == ""

    assert api.unregistered == [settings.FORM_ID, settings.FORM_ID]


@pytest.mark.parametrize("fail", [False, True])
async def test_every_enable_call_tells_the_companion_check(monkeypatch: pytest.MonkeyPatch, fail: bool) -> None:
    """The refusals from the time while AppAPI had this container disabled must not count any more."""
    calls: list[str] = []
    monkeypatch.setattr(companion, "enable_changed", lambda: calls.append("changed"))

    await main.enabled_handler(True, _fake_nc(_FakeSettingsApi(fail=fail)))
    await main.enabled_handler(False, _fake_nc(_FakeSettingsApi(fail=fail)))

    assert calls == ["changed", "changed"]


async def test_a_failing_enable_returns_a_message_and_logs_the_type(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.ERROR)

    answer = await main.enabled_handler(True, _fake_nc(_FakeSettingsApi(fail=True)))

    assert answer == main.ENABLE_FAILED
    assert any(getattr(record, "exc_type", "") == "RuntimeError" for record in caplog.records)


async def test_shutdown_lets_a_short_task_finish_and_cancels_a_hanging_one() -> None:
    finished: list[str] = []

    async def short() -> None:
        await asyncio.sleep(0)
        finished.append("short")

    async def hanging() -> None:
        await asyncio.Event().wait()

    main.start_background(short(), "short")
    main.start_background(hanging(), "hanging")

    cancelled = await main.stop_background(deadline=0.05)

    assert finished == ["short"]
    assert cancelled == 1
    assert await main.stop_background() == 0


def test_main_refuses_to_start_without_a_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_PORT")

    with pytest.raises(SystemExit, match="APP_PORT"):
        main.main()


def test_main_installs_the_network_guard_once_and_right_after_the_hardening(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The guard is its own function so that a test can replace it; the hook itself is never installed here."""
    order: list[str] = []

    def unusable() -> list[str]:
        order.append("check")
        return []

    monkeypatch.setattr(main, "harden_process", lambda: order.append("harden"))
    monkeypatch.setattr(main, "install_network_guard", lambda: order.append("guard"))
    monkeypatch.setattr(main.config, "unusable_startup_variables", unusable)
    monkeypatch.setattr(main, "run_app", lambda *_args, **_kwargs: order.append("run"))

    main.main()

    assert order == ["harden", "guard", "check", "run"]
    assert order.count("guard") == 1
    assert offline.guard_installed() is False


def test_the_guard_is_installed_with_the_nextcloud_target_and_the_logging_way(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The installation as main.py writes it, with a spy instead of the real hook (it could not be removed)."""
    seen: dict[str, object] = {}

    def spy(target: object, on_block: object, *, listen_host: str = "") -> None:
        seen["target"] = target
        seen["on_block"] = on_block
        seen["listen_host"] = listen_host

    # The name comes from the gate file, so this module does not carry it: a
    # test that names the installer is a finding there (tests/test_server_guard.py).
    monkeypatch.setattr(main.offline, GUARD_NAME, spy)
    monkeypatch.setenv("APP_HOST", "app.internal")

    real_install_network_guard()()

    assert seen["target"] is nc.nextcloud_target
    assert seen["on_block"] is main._blocked_network
    assert seen["listen_host"] == "app.internal"
    assert offline.guard_installed() is False


def test_a_blocked_network_step_is_one_line_without_an_address(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.ERROR, logger="pii_redaction_backend")

    main._blocked_network("socket.connect")

    lines = [record for record in caplog.records if record.getMessage() == "network blocked in the server"]
    assert len(lines) == 1
    assert lines[0].__dict__["where"] == "server_guard:socket.connect"
    assert set(lines[0].__dict__) & {"host", "port", "url", "address"} == set()


def test_an_event_the_guard_does_not_know_is_logged_as_a_fixed_word(caplog: pytest.LogCaptureFixture) -> None:
    """The value of ``where`` comes from a closed list, so no name from outside can reach the log."""
    caplog.set_level(logging.ERROR, logger="pii_redaction_backend")

    main._blocked_network("socket.connect to https://secret.example.org/path")

    lines = [record for record in caplog.records if record.getMessage() == "network blocked in the server"]
    assert [line.__dict__["where"] for line in lines] == ["server_guard:other"]


def test_main_hands_uvicorn_the_graceful_shutdown_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_run_app(target: str, **kwargs: Any) -> None:
        seen["target"] = target
        seen.update(kwargs)

    monkeypatch.setattr(main, "run_app", fake_run_app)

    main.main()

    assert seen["target"] == "pii_redaction_backend.main:APP"
    assert seen["timeout_graceful_shutdown"] < 10
    assert seen["log_config"] is None
    assert seen["access_log"] is False


def test_the_application_publishes_no_api_description(client: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path, headers=signed_headers()).status_code == 404


def test_status_carries_the_sandbox_state_after_the_probe(client: TestClient) -> None:
    sandbox = client.get("/status", headers=signed_headers()).json()["sandbox"]
    assert set(sandbox) == {"seccomp", "landlock", "landlockAbi", "jail"}
    assert sandbox["seccomp"] in {"active", "unavailable"}
    assert sandbox["landlock"] in {"active", "unavailable"}
    assert isinstance(sandbox["landlockAbi"], int)
    assert sandbox["jail"] in {"ok", "failed"}


def test_status_shows_a_jail_that_failed_later(client: TestClient) -> None:
    from pii_redaction_backend.sandbox import probe

    probe.mark_jail_failed()
    assert client.get("/status", headers=signed_headers()).json()["sandbox"]["jail"] == "failed"
