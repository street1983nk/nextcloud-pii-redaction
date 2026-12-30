"""A Nextcloud on the loopback whose answers never end: a byte now and then, for as long as the client listens."""

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class DripServer:
    """``answers`` decides per request (1, 2, ...): None drips, everything else is a (status, body)."""

    def __init__(self, answers: Callable[[int], tuple[int, bytes] | None]) -> None:
        self.answers = answers
        self.address = ""
        self.requests = 0
        # GET or POST of the request that is being answered.
        self.method = ""
        self.path = ""
        # Requests whose answer is still dripping.
        self.open = 0
        self.stop = threading.Event()


@contextmanager
def dripping(answers: Callable[[int], tuple[int, bytes] | None] = lambda _number: None) -> Iterator[DripServer]:
    state = DripServer(answers)

    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            state.requests += 1
            state.method = self.command
            state.path = self.path.split("?")[0]
            answer = state.answers(state.requests)
            self.send_response(200 if answer is None else answer[0])
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Pii-Etag", "6a1f3c0e9b2d4")
            self.end_headers()
            if answer is not None:
                self.wfile.write(answer[1])
                return
            state.open += 1
            try:
                while not state.stop.is_set():
                    self.wfile.write(b" ")
                    self.wfile.flush()
                    time.sleep(0.01)
            except OSError:
                pass
            finally:
                state.open -= 1

        do_GET = do_POST = _answer

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - the name of the base class
            """Quiet."""

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    state.address = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield state
    finally:
        state.stop.set()
        server.shutdown()
        server.server_close()
        thread.join(5)
