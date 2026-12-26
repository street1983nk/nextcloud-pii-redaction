"""Test-only probe for the controls of plan 02-33: the network guard of the server process.

    python -I server_guard_probe.py <out.json> <mode>        mode: httpx | socket

Besides main.py this is the only place that installs the guard, and it is a
process of its own that ends right after. ``sys.addaudithook`` cannot be undone:
a test process that installed the guard would break every later socket of the
suite, the canary servers of the other container tests included
(tests/test_server_guard.py holds the gates that keep it that way).

Both modes run two counting canary servers on 127.0.0.1 and put NEXTCLOUD_URL
on the first one, so the guard has a real address to let through and a second
one, on the same machine, that it must not let through.

    httpx   the product path: nc.new_client(), nc.fetch_handshake and nc.claim
            reach the first canary (positive control), and the same request at
            the port of the second canary is the counter control.
    socket  the same decision one layer lower and without a third party library:
            a plain connect to each canary, plus an AF_UNIX connection, which
            has to stay allowed because HaRP and uvicorn talk over a socket file.
    control the positive control of that counter control: the same two connects
            with no guard installed at all. The second canary must count a
            connection here, otherwise the 0 of the socket run would mean
            nothing (it could be a canary nobody could have reached anyway).
            The counts of the two plain connects are read at a named moment and
            the answer says how long that took (canary_wait_ms, see below).
    bind    T-02-44 from the other side: can the server still bind its own port
            while the guard is installed? A numeric APP_HOST, a named one
            without listen_host (the risk) and the same named one with it (the
            remedy).

A recorder hook runs before the guard and counts every network audit event, so
``allowed`` is a measured number and not the absence of a finding; the
resolutions the guard makes itself count as allowed events as well.

The answer is written as <out.json>.tmp and renamed, so a half answer is never
read. Exit 2 on wrong arguments, otherwise 0: the words are the result.
"""

import asyncio
import json
import os
import socket
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from pii_redaction_backend import offline

MODES = ("httpx", "socket", "control", "bind")
# How long a plain connect may take to show up in the counter of the canary it
# reached, and how often that is looked at. The two are not the same moment:
# connect() returns as soon as the kernel put the handshake into the backlog of
# the listening socket, while Canary.connected() runs in the thread
# ThreadingHTTPServer starts after accept(). Run 50454766629 measured
# allowed_outcome=connected together with canary_allowed=0 on amd64 for exactly
# that reason, and 1 of 30 runs on the development machine lost both counters
# the same way. So the count is read at a named moment and the answer says how
# long that took; a wait can never make a count, only find one that is already
# on its way (tests/test_server_guard.py holds that from the other side).
CANARY_WAIT_S = 5.0
CANARY_POLL_S = 0.01
HANDSHAKE_SUFFIX = "/handshake"
CLAIM_SUFFIX = "/queue/claim"
VERSION = "0.0.0-probe"
# A claim in the shape nc._parse_claim demands (01-SKELETON.md).
CLAIM = {
    "jobId": 4711,
    "fileId": 815,
    "task": "analyze",
    "token": "a" * 32,
    "userId": "probe",
    "etag": "0123456789abcdef",
    "leaseSeconds": 60,
    "expected": "pdf",
    "confirmed": False,
}
SCHEME_PORTS = {"http": 80, "https": 443}

SEEN: list[str] = []
BLOCKED: list[str] = []


def _recorder(event: str, args: tuple[object, ...]) -> None:
    del args
    if event in offline.NETWORK_EVENTS:
        SEEN.append(event)


def _blocked(event: str) -> None:
    BLOCKED.append(event)


class Canary:
    """A counting HTTP server on 127.0.0.1 that answers the handshake and a claim."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connections = 0
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(self))
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    @property
    def connections(self) -> int:
        with self._lock:
            return self._connections

    def connected(self) -> None:
        with self._lock:
            self._connections += 1

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)


def _handler(canary: "Canary") -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def setup(self) -> None:
            canary.connected()
            super().setup()

        def _answer(self, data: object) -> None:
            body = json.dumps({"ocs": {"meta": {"status": "ok", "statuscode": 200}, "data": data}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path.split("?")[0].endswith(HANDSHAKE_SUFFIX):
                self._answer({"version": VERSION})
            else:
                self.send_error(404)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(length)
            if self.path.split("?")[0].endswith(CLAIM_SUFFIX):
                self._answer(dict(CLAIM))
            else:
                self.send_error(404)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - the name of the base method
            return

    return Handler


def _target_from_env() -> tuple[str, int] | None:
    """Host and port of NEXTCLOUD_URL, the way nc.nextcloud_target reads them.

    Only used when nc.py cannot be imported, which is the case in a plain Linux
    container without the third party libraries of the image; the answer names
    which of the two was asked.
    """
    try:
        parts = urlsplit(os.environ.get("NEXTCLOUD_URL", ""))
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname
    if not host:
        return None
    port = port or SCHEME_PORTS.get(parts.scheme)
    return (host.casefold(), port) if port else None


def _target() -> tuple[Callable[[], tuple[str, int] | None], str]:
    try:
        from pii_redaction_backend import nc
    except ImportError:
        return _target_from_env, "probe"
    return nc.nextcloud_target, "nc"


async def _product_calls(foreign_port: int) -> dict[str, object]:
    """The handshake and a claim at the allowed canary, then the same request at the foreign port."""
    from pii_redaction_backend import nc

    async with nc.new_client() as client:
        status, version = await nc.fetch_handshake(client)
        claim = await nc.claim(client)
        foreign = ""
        try:
            await client.get(
                f"http://127.0.0.1:{foreign_port}{nc.HANDSHAKE_PATH}",
                params={"format": "json"},
                headers=nc.app_api_headers(),
                follow_redirects=False,
            )
            foreign = "answered"
        except Exception as exc:  # the name of the error is the result, not a traceback
            foreign = type(exc).__name__
    return {
        "handshake_status": status,
        "handshake_version": version,
        "claim_ok": isinstance(claim, nc.Claim) and claim.job_id == CLAIM["jobId"],
        "foreign_outcome": foreign,
    }


def _plain_connect(port: int) -> str:
    """One connect to 127.0.0.1:port; the word is the result."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(10)
        try:
            probe.connect(("127.0.0.1", port))
        except PermissionError:
            return "blocked"
        except OSError as exc:
            return f"error {type(exc).__name__}"
    return "connected"


def _wait_for_connections(canaries: Sequence["Canary"], expected: int, limit: float) -> float:
    """Wait until every canary of the list counted its connection; the waited seconds are the result.

    Nothing here produces a connection: a canary nobody reached stands at 0 when
    the limit is up, and the returned number then says how long was waited in
    vain. That is the whole point of the counter check in test_server_guard.py.
    """
    start = time.monotonic()
    while any(canary.connections < expected for canary in canaries):
        if time.monotonic() - start >= limit:
            break
        time.sleep(CANARY_POLL_S)
    return time.monotonic() - start


def _unix_connect() -> bool | None:
    """Whether an AF_UNIX connection is allowed; None where the family does not exist (Windows)."""
    if sys.platform == "win32":
        return None
    folder = tempfile.mkdtemp(prefix="server-guard-")
    path = os.path.join(folder, "probe.sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(path)
        server.listen(1)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(10)
            try:
                client.connect(path)
            except PermissionError:
                return False
    return True


async def _bind(host: str) -> str:
    """Bind a listening socket the way uvicorn does (asyncio resolves a named host); the word is the result."""
    try:
        server = await asyncio.start_server(_nothing, host=host, port=0)
    except PermissionError:
        return "blocked"
    except OSError as exc:
        return f"error {type(exc).__name__}"
    server.close()
    await server.wait_closed()
    return "bound"


async def _nothing(reader: object, writer: object) -> None:
    del reader, writer


async def _listening_side(target: Callable[[], tuple[str, int] | None]) -> dict[str, object]:
    """Does the guard let the server bind its own port? T-02-44 from the other side.

    uvicorn binds APP_HOST after the guard is installed
    (nc_py_api.ex_app.run_app). A numeric host needs no resolution and never
    reaches the guard; a named one does, and without listen_host the guard would
    stop the server from starting. All three words are measured here, the risk
    and its remedy included.
    """
    numeric = await _bind("127.0.0.1")
    named_without = await _bind("localhost")
    offline.install_server_network_guard(target, _blocked, listen_host="localhost")
    named_with = await _bind("localhost")
    return {"bind_numeric": numeric, "bind_named_without": named_without, "bind_named_with": named_with}


def _run(mode: str, answer: dict[str, object]) -> None:
    """Fill answer; the caller keeps whatever is in it when a step raises."""
    allowed_canary, foreign_canary = Canary(), Canary()
    try:
        os.environ["NEXTCLOUD_URL"] = f"http://127.0.0.1:{allowed_canary.port}"
        sys.addaudithook(_recorder)
        target, source = _target()
        answer["target_source"] = source
        if mode != "control":
            offline.install_server_network_guard(target, _blocked)
        answer["guard_installed"] = offline.guard_installed()
        if mode == "httpx":
            answer.update(asyncio.run(_product_calls(foreign_canary.port)))
        elif mode == "bind":
            answer.update(asyncio.run(_listening_side(target)))
        else:
            answer["allowed_outcome"] = _plain_connect(allowed_canary.port)
            answer["foreign_outcome"] = _plain_connect(foreign_canary.port)
            answer["unix_allowed"] = _unix_connect()
            # Only a connect that said "connected" has a count to wait for: in
            # mode socket the guard blocks the foreign one, and waiting for a
            # count that must stay 0 would just burn the limit.
            connects = (
                (allowed_canary, answer["allowed_outcome"]),
                (foreign_canary, answer["foreign_outcome"]),
            )
            reached = [canary for canary, outcome in connects if outcome == "connected"]
            answer["canary_wait_ms"] = round(_wait_for_connections(reached, 1, CANARY_WAIT_S) * 1000)
    finally:
        answer["canary_allowed"] = allowed_canary.connections
        answer["canary_foreign"] = foreign_canary.connections
        allowed_canary.stop()
        foreign_canary.stop()


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in MODES:
        return 2
    out, mode = argv
    answer: dict[str, object] = {"mode": mode, "error": ""}
    try:
        _run(mode, answer)
    except Exception as exc:  # a broken probe says so in its answer, it never ends as a traceback
        answer["error"] = f"{type(exc).__name__}: {exc}"
    answer["blocked"] = len(BLOCKED)
    answer["events"] = sorted(set(BLOCKED))
    answer["seen"] = sorted(set(SEEN))
    answer["allowed"] = len(SEEN) - len(BLOCKED)
    temporary = f"{out}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(answer, handle, sort_keys=True)
    os.replace(temporary, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
