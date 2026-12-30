"""GET /status: version, readiness, the companion state, the last child and the sandbox.

No route in info.xml points here; ExAppService::status() calls it signed
(01-SKELETON.md "Signierte Container-Endpunkte"). The answer carries no name,
no path and no job number.

The companion state is asked again first unless it is ok and at most
companion.STALE_SECONDS old: after the PHP app came back from being
disabled, the admin section and the next start see ok again without waiting
for the five minute round of companion.run_periodic. A handshake that hangs is
not waited for: the PHP app gives this route 1.5 s, and without an answer it
would call the backend silent instead of cut off.

The word for it is ``missing`` as well while the handshake is fine and only the
queue gives the runner no answer or its reports do not arrive (companion.reported).

``ready`` says that the runner is at work, not only that it was started.
"""

import asyncio

from fastapi import APIRouter, Request

from pii_redaction_backend import companion, config
from pii_redaction_backend.runner.runner import Runner, last_child
from pii_redaction_backend.sandbox import probe

router = APIRouter()


@router.get("/status")
async def status(request: Request) -> dict[str, object]:
    """``{version, ready, companion, busy, lastChild, sandbox}`` with numbers and words only."""
    worker = getattr(request.app.state, "runner", None)
    task = getattr(request.app.state, "runner_task", None)
    ready = isinstance(worker, Runner) and isinstance(task, asyncio.Task) and not task.done()
    last = last_child()
    state = await companion.refresh_if_stale()
    sandbox = probe.current()
    return {
        "version": config.app_version(),
        "ready": ready,
        "companion": companion.reported(state),
        "busy": worker.busy if isinstance(worker, Runner) else False,
        "lastChild": None if last is None else {"kind": last.kind, "rssKb": last.rss_kb, "ms": last.ms},
        # Fixed words and the Landlock ABI only (D-02-11); null before the probe.
        "sandbox": None
        if sandbox is None
        else {
            "seccomp": sandbox.seccomp,
            "landlock": sandbox.landlock,
            "landlockAbi": sandbox.landlock_abi,
            "jail": sandbox.jail,
        },
    }
