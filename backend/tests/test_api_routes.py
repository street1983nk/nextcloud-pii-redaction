"""The container routes: exactly the contract, signed only, files by id only.

appinfo/info.xml declares no route (test_store_metadata.py), so HaRP lets no
browser through; this file holds the application side: the list of routes is
exactly the three of 01-SKELETON.md plus the AppAPI lifecycle, every own route
answers 401 without a valid signature, and the file routes hand out nothing
but a rendered page from 1 to limits.MAX_PAGES and a verified output.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pii_redaction_backend import config
from pii_redaction_backend.intake import limits
from pii_redaction_backend.store import repo
from tests.conftest import signed_headers

OWN_ROUTES = ("/status", "/jobs/{job_id}/pages/{n}.png", "/jobs/{job_id}/output")
# nc_py_api's set_handlers: the lifecycle and the static l10n folder, both
# behind the same signature check except /heartbeat.
LIFECYCLE_ROUTES = ("/heartbeat", "/init", "/enabled", "/l10n")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.fixture(autouse=True)
def storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("APP_PERSISTENT_STORAGE", str(tmp_path))
    return tmp_path


def _flatten(routes: list[object]) -> list[str]:
    """Paths of every route, also inside included routers (FastAPI keeps those lazily)."""
    paths: list[str] = []
    for route in routes:
        inner = getattr(route, "original_router", None)
        if inner is not None:
            paths += _flatten(list(inner.routes))
        else:
            paths.append(str(getattr(route, "path", "")))
    return paths


def _paths(test_client: TestClient) -> list[str]:
    return _flatten(list(test_client.app.routes))  # pyright: ignore[reportAttributeAccessIssue]


def _page(job_id: int, numbers: tuple[int, ...] = (1,)) -> None:
    folder = config.work_dir(job_id)
    folder.mkdir(parents=True, exist_ok=True)
    for number in numbers:
        # Written by hand, not through page_file(), so the route is checked against the plain name.
        (folder / f"page-{number}.png").write_bytes(PNG + bytes([number % 256]))


def _output(job_id: int, *, verified: bool) -> None:
    folder = config.work_dir(job_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "output.pdf").write_bytes(b"%PDF-1.7 placeholder")
    connection = repo.connect(config.state_db_path())
    repo.upsert_job(connection, job_id, task="apply", stage="done", now=1)
    if verified:
        repo.set_output(connection, job_id, sha256="a" * 64, size=20, now=1)
    connection.close()


def test_the_routes_are_exactly_the_contract(client: TestClient) -> None:
    assert sorted(_paths(client)) == sorted(OWN_ROUTES + LIFECYCLE_ROUTES)


@pytest.mark.parametrize("path", ["/status", "/jobs/7/pages/1.png", "/jobs/7/output"])
def test_every_own_route_refuses_an_unsigned_request(client: TestClient, path: str) -> None:
    _page(7)
    _output(7, verified=True)
    assert client.get(path).status_code == 401
    assert client.get(path, headers=signed_headers(secret="wrong")).status_code == 401  # noqa: S106 - a wrong test value


def test_page_one_comes_back_as_png_with_no_store(client: TestClient) -> None:
    _page(7)
    response = client.get("/jobs/7/pages/1.png", headers=signed_headers())

    assert response.status_code == 200
    assert response.content == PNG + b"\x01"
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_page_two_comes_back_with_no_store(client: TestClient) -> None:
    _page(7, (1, 2))
    response = client.get("/jobs/7/pages/2.png", headers=signed_headers())

    assert response.status_code == 200
    assert response.content == PNG + b"\x02"
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "private, no-store"


def test_the_last_page_within_the_cap_comes_back(client: TestClient) -> None:
    _page(7, (limits.MAX_PAGES,))
    response = client.get(f"/jobs/7/pages/{limits.MAX_PAGES}.png", headers=signed_headers())

    assert response.status_code == 200


def test_a_page_outside_the_range_is_404_even_with_a_file(client: TestClient) -> None:
    # page-0.png and page-301.png lie in the folder: the range check alone refuses them.
    _page(7, (0, limits.MAX_PAGES + 1))
    for number in (0, limits.MAX_PAGES + 1, -1):
        assert client.get(f"/jobs/7/pages/{number}.png", headers=signed_headers()).status_code == 404, number


def test_a_page_without_its_image_is_404(client: TestClient) -> None:
    _page(7)
    assert client.get("/jobs/7/pages/2.png", headers=signed_headers()).status_code == 404
    assert client.get("/jobs/0/pages/1.png", headers=signed_headers()).status_code == 404
    assert client.get("/jobs/8/pages/1.png", headers=signed_headers()).status_code == 404


def test_a_path_like_id_never_reaches_the_file_system(client: TestClient) -> None:
    _page(7)
    for path in ("/jobs/..%2F7/pages/1.png", "/jobs/7a/pages/1.png", "/jobs/7/pages/1a.png"):
        assert client.get(path, headers=signed_headers()).status_code in {404, 422}, path


def test_the_output_is_404_until_the_job_is_verified(client: TestClient) -> None:
    _output(7, verified=False)
    assert client.get("/jobs/7/output", headers=signed_headers()).status_code == 404

    _output(7, verified=True)
    response = client.get("/jobs/7/output", headers=signed_headers())
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_no_route_answers_with_a_name_or_a_path(client: TestClient, storage: Path) -> None:
    body = client.get("/status", headers=signed_headers()).text
    assert str(storage) not in body
    assert "work" not in body


def test_status_reports_a_silent_queue_as_missing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # The handshake is ok and only the questions for a task get no answer: the
    # admin section must not say that both apps are connected (T-04-164).
    from pii_redaction_backend import companion

    now = [1000.0]

    async def answered() -> companion.CompanionState:
        return companion.CompanionState(state=companion.OK, version="0.1.0", checked_at=now[0])

    companion.reset()
    monkeypatch.setattr(companion, "_clock", lambda: now[0])
    monkeypatch.setattr(companion, "refresh_if_stale", answered)
    try:
        companion.note_queue(answered=False)
        assert client.get("/status", headers=signed_headers()).json()["companion"] == "ok"
        now[0] += companion.DOUBT_UNTIL_MISSING_SECONDS
        companion.note_queue(answered=False)
        assert client.get("/status", headers=signed_headers()).json()["companion"] == "missing"
    finally:
        companion.reset()


def test_status_asks_the_handshake_again_when_its_answer_is_stale(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The PHP app reads /status for the admin state and before a start. After
    # the PHP app came back from being disabled, the container must not keep
    # saying missing until its five minute round: /status refreshes a stale
    # answer first (companion.refresh_if_stale, as in AVS api/status.py).
    from pii_redaction_backend import companion

    calls: list[str] = []

    async def refreshed() -> companion.CompanionState:
        calls.append("refresh")
        return companion.CompanionState(state=companion.OK, version="0.1.0", checked_at=1.0)

    monkeypatch.setattr(companion, "refresh_if_stale", refreshed)

    body = client.get("/status", headers=signed_headers()).json()

    assert calls == ["refresh"]
    assert body["companion"] == "ok"
