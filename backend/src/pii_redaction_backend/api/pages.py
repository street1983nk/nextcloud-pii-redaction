"""GET /jobs/{job_id}/pages/{n}.png: page n of a job as PNG, nothing else.

The path is built from the whole number job id and page_file(n), the one name
rule the render child writes by; no part of the request becomes a file name
(T-01-10-02, T-03-06). n is a whole number from 1 to limits.MAX_PAGES, any
other n is 404 before the file system is asked, and so is a page without its
image. The PHP app asks only after its recheck of the user and the etag and
passes the bytes on with no-store.
"""

import asyncio
from pathlib import Path
from typing import Final

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from pii_redaction_backend import config
from pii_redaction_backend.intake import limits
from pii_redaction_backend.runner.runner import page_file

router = APIRouter()

NO_STORE: Final = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def _page(job_id: int, n: int) -> Path | None:
    path = config.work_dir(job_id) / page_file(n)
    return path if path.is_file() else None


@router.get("/jobs/{job_id}/pages/{n}.png")
async def page(job_id: int, n: int) -> FileResponse:
    """The PNG of page n, or 404 for any other page, an unknown job or a missing image."""
    if job_id < 1 or not 1 <= n <= limits.MAX_PAGES:
        raise HTTPException(status_code=404)
    path = await asyncio.to_thread(_page, job_id, n)
    if path is None:
        raise HTTPException(status_code=404)
    return FileResponse(path, media_type="image/png", headers=NO_STORE)
