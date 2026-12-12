"""The first container test: the real image, the server as PID 1, /heartbeat and the sandbox state in /status.

Runs only inside the test stage of the image (sandbox.yml sets
PII_IN_CONTAINER=1) and is skipped everywhere else by the marker hook of
conftest.py. Behind HaRP (HP_SHARED_KEY set) the server listens on its unix
socket, otherwise on APP_PORT; nothing here leaves 127.0.0.1. It is also the
fallback of the bridge step until test_lo_network.py exists (plan 02-22).
"""

import os

import httpx
import pytest

from tests import canaries
from tests.conftest import record_measurement, signed_headers

pytestmark = [pytest.mark.container, pytest.mark.linux]

STATES = {"active", "unavailable"}


def _client() -> httpx.Client:
    if os.environ.get("HP_SHARED_KEY"):
        socket = os.environ.get("HP_EXAPP_SOCK", "/tmp/exapp.sock")  # noqa: S108 - the HaRP socket path
        return httpx.Client(transport=httpx.HTTPTransport(uds=socket), base_url="http://localhost", timeout=10)
    return httpx.Client(base_url=f"http://127.0.0.1:{os.environ['APP_PORT']}", timeout=10)


def test_the_tests_see_the_environment_of_the_server() -> None:
    # conftest.appapi_environment leaves container tests alone: the secret the
    # signed headers use is the canary the server got, and behind HaRP the
    # client takes the unix socket, not a test port.
    # AR-02-15: until 11.12.2026 this line compared the two values directly, so a
    # failure would have written both into the public job log. The comparison now
    # happens in tests/canaries.py; the truth value stands here alone, because
    # pytest prints every expression of the assert line, and the message carries
    # fingerprints only.
    same, _, _ = canaries.matches_environment(*canaries.SERVER_SECRET_PAIR)
    assert same, canaries.mismatch_message(*canaries.SERVER_SECRET_PAIR)
    assert os.environ.get("HP_SHARED_KEY")
    assert os.environ["APP_PORT"] != "23000"


def test_the_heartbeat_answers() -> None:
    with _client() as client:
        response = client.get("/heartbeat")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_status_shows_the_sandbox_state() -> None:
    headers = signed_headers(secret=canaries.secret())
    with _client() as client:
        response = client.get("/status", headers=headers)
    assert response.status_code == 200
    sandbox = response.json()["sandbox"]
    assert sandbox is not None
    assert sandbox["seccomp"] in STATES
    assert sandbox["landlock"] in STATES
    assert isinstance(sandbox["landlockAbi"], int)
    assert sandbox["jail"] in {"ok", "failed"}
    record_measurement("sandbox_seccomp", sandbox["seccomp"])
    record_measurement("sandbox_landlock", sandbox["landlock"])
    record_measurement("sandbox_landlock_abi", sandbox["landlockAbi"])
    record_measurement("sandbox_jail", sandbox["jail"])


def test_positive_control_a_wrong_secret_is_refused() -> None:
    with _client() as client:
        response = client.get("/status", headers=signed_headers(secret="not-the-canary"))  # noqa: S106 - a wrong value
    assert response.status_code == 401
