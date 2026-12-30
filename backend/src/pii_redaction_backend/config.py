"""Configuration out of the environment, read once per call and never cached.

AppAPI sets APP_ID, APP_SECRET, APP_VERSION, APP_PORT, NEXTCLOUD_URL and, behind
HaRP, HP_SHARED_KEY and HP_EXAPP_SOCK. Everything the admin may change is an
<environment-variables> entry of appinfo/info.xml with the prefix PII_REDACTION_.
An unknown or broken value falls back to the default with a warning, it never
stops the container: a typo in a deploy option must not cost the admin the app.
"""

import os
import tempfile
from pathlib import Path
from typing import Final

# The largest source file the container reads through the gateway (256 MiB);
# it lives with every other pre-check limit in intake/limits.py (D-02-07).
from .intake.limits import MAX_SOURCE_BYTES as MAX_SOURCE_BYTES

KNOWN_LOG_LEVELS: Final = frozenset({"debug", "info", "warning", "error"})
# The prefix stays PII_REDACTION_ (not PII_REDACTION_BACKEND_): one short prefix
# for every admin variable of the backend, unchanged since the skeleton.
ENV_PREFIX: Final = "PII_REDACTION_"
LOG_LEVEL_VARIABLE: Final = f"{ENV_PREFIX}LOG_LEVEL"
DEFAULT_LOG_LEVEL: Final = "info"

# Our own directory inside the system temp directory when AppAPI set no volume
# (tests, a bare local run), so a cleanup never reaches beyond what this app made.
FALLBACK_STORAGE_DIRNAME: Final = "pii_redaction_backend"

# The cap over all units of one position index (index/store.py).
# AR-03-11, owner 2026-12-17, plan 03-17: twice the largest measured index size
# per page, 383696 B (same value on both architectures, sandbox run 49851687229 of
# 5879d13), over the 300 pages of MAX_PAGES = 219.6 MiB, rounded up to a multiple
# of 64 MiB = 256 MiB. That is the value this cap already had, now measured instead
# of guessed. A run over the cap ends fail-closed: the writer raises, the index
# child leaves nothing behind and the job ends index_failed (measured on the EMF
# bomb in office:binary-data, 8289672 characters in one XML unit).
# It lives here and not in index/store.py, because sandbox/profiles.py takes it as the
# file size of the profile index, and the sandbox may import nothing from index/: the
# leak checker needs the sandbox and must not get the document model with it (LEAK-01).
MAX_INDEX_BYTES: Final = 256 * 1024 * 1024

# Debian tesseract-ocr-deu/-eng/-fra in the image (Dockerfile since 02-35). TESSDATA_PREFIX is
# allowed in the environment, but the OCR child (workers/index_ocr.py) never relies on it.
# It lives here and not in that module for the same reason: sandbox/profiles.py names it as
# a read path of the profile index_ocr and may import nothing from workers/ (LEAK-01).
TESSDATA: Final = "/usr/share/tesseract-ocr/5/tessdata"

# How long uvicorn waits for running requests after SIGTERM before it closes
# them. Docker sends SIGKILL after 10 seconds by default, so this stays below.
GRACEFUL_SHUTDOWN_SECONDS: Final = 8


def log_level() -> str:
    """The configured log level, falling back to info on anything unknown."""
    level = os.environ.get(LOG_LEVEL_VARIABLE, DEFAULT_LOG_LEVEL).strip().lower()
    return level if level in KNOWN_LOG_LEVELS else DEFAULT_LOG_LEVEL


def app_version() -> str:
    """The version AppAPI deployed, as it announced it to the container."""
    return os.environ.get("APP_VERSION", "unknown")


def behind_harp() -> bool:
    """True when the container talks to Nextcloud through HaRP (unix socket plus frpc)."""
    return bool(os.environ.get("HP_SHARED_KEY"))


def binding_mode() -> str:
    """Where the server listens, without secrets."""
    if behind_harp():
        return f"unix socket {os.environ.get('HP_EXAPP_SOCK', '/tmp/exapp.sock')} (HaRP)"  # noqa: S108
    return f"tcp {os.environ.get('APP_HOST', '127.0.0.1')}:{os.environ.get('APP_PORT', 'unset')}"


def unusable_startup_variables() -> list[str]:
    """The variables that keep the process from starting, named before uvicorn fails on them.

    Only APP_PORT can be checked up front, and only without HaRP: nc_py_api reads
    it with int(environ[...]) and no default, which ends in a bare KeyError deep
    inside the library. APP_ID, APP_SECRET and NEXTCLOUD_URL are read per request,
    so a missing one is a failing request with a clear message instead.
    """
    if behind_harp():
        return []
    return [] if os.environ.get("APP_PORT", "").isdigit() else ["APP_PORT"]


def storage_root() -> Path:
    """The persistent volume (APP_PERSISTENT_STORAGE), or a directory of our own in the temp directory."""
    configured = os.environ.get("APP_PERSISTENT_STORAGE", "").strip()
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir()) / FALLBACK_STORAGE_DIRNAME


def work_dir(job_id: int) -> Path:
    """The working directory of one job, ``<storage>/work/<job_id>``; not created here.

    The job id is the only variable part, a whole number of at least one, so
    the path cannot leave ``work/`` by shape.
    """
    if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
        msg = "job id must be a whole number of at least one"
        raise ValueError(msg)
    return storage_root() / "work" / str(job_id)


def state_db_path() -> Path:
    """Where the SQLite state of the container lives."""
    return storage_root() / "state.db"
