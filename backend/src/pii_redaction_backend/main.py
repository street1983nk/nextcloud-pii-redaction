"""Entry point: FastAPI application, AppAPI lifecycle, graceful shutdown.

The routes AppAPI expects come from nc_py_api's ``set_handlers``:

- ``GET /heartbeat`` answers ``{"status": "ok"}`` without authentication. It is
  the health probe of AppAPI and of the Docker HEALTHCHECK (docker/healthcheck.sh).
- ``POST /init`` acknowledges at once; an app that has to fetch models or build
  an index reports progress from a background task instead of blocking here.
- ``PUT /enabled?enabled=0|1`` calls ``enabled_handler``. It has to be a
  coroutine: a synchronous handler is deprecated in nc-py-api 0.30.x and gone
  in 0.31.0, and pyproject.toml turns that warning into a test failure.

Every other route passes ``AppAPIAuthMiddleware``: it checks EX-APP-ID against
APP_ID, requires EX-APP-VERSION and compares the secret inside
AUTHORIZATION-APP-API with APP_SECRET, and answers 401 otherwise. The user id
comes from that header alone and never from a request body.

Process hardening (RESEARCH Pitfall 1): before anything else main() makes
the server not dumpable, so a child with the same uid cannot read
/proc/<server>/environ (APP_SECRET), and makes it the subreaper of orphaned
grandchildren. Right after that install_network_guard() puts the network guard
of offline.py into this process: every Python network step that does not go to
the configured Nextcloud address ends with PermissionError and one log line
without an address (L-02-04, T-02-44). The installation sits in a function of
its own because an audit hook cannot be removed: a test replaces that one
function instead of inheriting the hook (tests/conftest.py). The lifespan then
probes the sandbox (sandbox/probe.py) before the runner takes any work.

Graceful shutdown: uvicorn turns SIGTERM into the end of the lifespan. The
``finally`` block below cancels the background tasks with a deadline below the
ten seconds Docker waits before SIGKILL.
"""

import asyncio
import contextlib
import logging
import os
import sys
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from typing import Any, Final

from fastapi import FastAPI

from pii_redaction_backend import APP_ID, companion, config, logs, offline, settings
from pii_redaction_backend.api import build_router
from pii_redaction_backend.nc import (
    AppAPIAuthMiddleware,
    AsyncNextcloudApp,
    nextcloud_target,
    run_app,
    set_handlers,
)
from pii_redaction_backend.runner.runner import Runner
from pii_redaction_backend.sandbox import probe, reaper

LOGGER = logging.getLogger(APP_ID)

# What AppAPI shows the admin when enabling fails. The detail goes to the log.
ENABLE_FAILED: Final = "PII Redaction could not remove its old settings page. Details are in the log of the ExApp."

# How long the shutdown waits for background tasks before it cancels them.
TASK_STOP_SECONDS: Final = 5.0

PR_SET_DUMPABLE: Final = 4

# Strong references to background tasks, otherwise the event loop may drop them.
_TASKS: set[asyncio.Task[None]] = set()


def start_background(coroutine: Coroutine[Any, Any, None], name: str) -> asyncio.Task[None]:
    """Start a task that the shutdown waits for and, after the deadline, cancels."""
    task = asyncio.get_running_loop().create_task(coroutine, name=name)
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return task


async def stop_background(deadline: float = TASK_STOP_SECONDS) -> int:
    """Wait for every background task up to the deadline, cancel the rest; returns how many were cancelled."""
    pending = list(_TASKS)
    if not pending:
        return 0
    _, still_running = await asyncio.wait(pending, timeout=deadline)
    for task in still_running:
        task.cancel()
    await asyncio.gather(*still_running, return_exceptions=True)
    return len(still_running)


def harden_process() -> None:
    """Not dumpable and subreaper; a failure is logged and the start goes on (Landlock is the main wall)."""
    if not sys.platform.startswith("linux"):
        return
    try:
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "prctl PR_SET_DUMPABLE failed")
        if not reaper.become_subreaper():
            raise OSError(ctypes.get_errno(), "prctl PR_SET_CHILD_SUBREAPER failed")
    except OSError as exc:
        LOGGER.warning("process hardening failed", extra={"exc_type": type(exc).__name__})


def _blocked_network(event: str) -> None:
    """One line per network step the guard stopped, with no address in it.

    ``where`` is the only key the allowlist of logs.py offers here, and its value
    is built from the closed list of offline.NETWORK_EVENTS: never a host, a
    port or a URL (T-02-91). An event the list does not know is logged as
    ``other``, so nothing from outside can reach the log through this line.
    """
    known = event if event in offline.NETWORK_EVENTS else "other"
    LOGGER.error("network blocked in the server", extra={"where": f"server_guard:{known}"})


def install_network_guard() -> None:
    """Install the network guard of the server: only the configured Nextcloud address passes (L-02-04).

    Its own function on purpose. ``sys.addaudithook`` cannot be undone, so a
    test that let main() install it would hand the hook to the whole pytest
    process; the autouse fixture in tests/conftest.py replaces this function
    instead, and tests/test_server_guard.py gates who may call the installer.
    APP_HOST is handed over because uvicorn binds to it after this call
    (nc_py_api.ex_app.run_app): a named host has to be resolvable.
    """
    offline.install_server_network_guard(nextcloud_target, _blocked_network, listen_host=os.environ.get("APP_HOST", ""))


async def enabled_handler(enabled: bool, nc: AsyncNextcloudApp) -> str:
    """Remove the settings page of earlier builds. An empty string is success for AppAPI."""
    companion.enable_changed()
    try:
        await settings.unregister(nc)
    except Exception as exc:
        LOGGER.error("enable handler failed", extra={"enabled": enabled, "exc_type": type(exc).__name__})
        return ENABLE_FAILED
    LOGGER.info("enable state changed", extra={"enabled": enabled})
    return ""


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Configure logging, register the AppAPI routes once, stop in order."""
    logs.configure(config.log_level())
    # set_handlers adds routes to the application object, which outlives the
    # lifespan; a test suite that enters it twice would otherwise get two copies.
    if not getattr(app.state, "handlers_registered", False):
        set_handlers(app, enabled_handler)  # pyright: ignore[reportArgumentType]
        app.state.handlers_registered = True
    LOGGER.info("starting", extra={"version": config.app_version(), "binding": config.binding_mode()})
    # Is the PHP app there? Asked now and every five minutes (companion.py);
    # the runner claims work only while the answer is ok.
    checker = start_background(companion.run_periodic(), "companion")
    # A missing layer does not stop the start (D-02-05); it shows in /status and
    # in this line. What it does stop is a DOCX or ODT task: the runner refuses
    # one with protection_missing while a layer is missing (L-02-02, owner
    # 2026-12-11, which replaces D-02-11). The probe therefore runs before the
    # runner, so its gate never has to judge an unknown state.
    state = await probe.run()
    LOGGER.info(
        "sandbox probed",
        extra={
            "seccomp": state.seccomp,
            "landlock": state.landlock,
            "landlock_abi": state.landlock_abi,
            "jail": state.jail,
        },
    )
    stop = asyncio.Event()
    worker = Runner()
    app.state.runner = worker
    app.state.runner_task = start_background(worker.run(stop), "runner")

    def runner_ended(task: asyncio.Task[None]) -> None:
        # /status says not ready from now on, and the admin section names this log.
        if stop.is_set():
            return
        error = None if task.cancelled() else task.exception()
        LOGGER.error("runner has ended", extra={"exc_type": None if error is None else type(error).__name__})

    app.state.runner_task.add_done_callback(runner_ended)
    try:
        yield
    finally:
        # The companion loop never ends on its own; the runner finishes its
        # round and leaves at the next pause, or is cancelled at the deadline.
        checker.cancel()
        stop.set()
        cancelled = await stop_background()
        await companion.stop()
        app.state.runner = None
        app.state.runner_task = None
        LOGGER.info("stopped", extra={"cancelled_tasks": cancelled})


APP = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
APP.add_middleware(AppAPIAuthMiddleware)
# /status, /jobs/{job_id}/pages/{n}.png, /jobs/{job_id}/output: signed only (api/__init__.py).
APP.include_router(build_router())


def main() -> None:
    """Start uvicorn the way AppAPI expects: unix socket behind HaRP, TCP otherwise."""
    harden_process()
    install_network_guard()
    unusable = config.unusable_startup_variables()
    if unusable:
        raise SystemExit(f"{APP_ID}: cannot start, missing or not a number: {', '.join(unusable)}")
    run_app(
        f"{APP_ID}.main:APP",
        log_level=config.log_level(),
        log_config=None,
        # Every request path would land in the log; logs.py silences the
        # logger as well, this keeps uvicorn from writing it at all.
        access_log=False,
        timeout_graceful_shutdown=config.GRACEFUL_SHUTDOWN_SECONDS,
    )


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
