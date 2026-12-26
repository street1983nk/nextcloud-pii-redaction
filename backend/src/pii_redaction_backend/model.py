"""The closed lists the container shares with the PHP app (01-SKELETON.md).

The PHP side holds the same words as string backed enums in php/lib/Model/.
Nothing outside these lists is sent to Nextcloud or written to state.db, and
an answer of the PHP app with a word outside them is discarded.
"""

from enum import StrEnum


class Stage(StrEnum):
    """Where a running job stands, reported with every progress call."""

    WAITING = "waiting"
    FETCHING = "fetching"
    # The pre-check of the source in a jailed child (phase 2, SAFE-02).
    CHECKING = "checking"
    CONVERTING = "converting"
    RENDERING = "rendering"
    # Phase 3 (DOC-03): the position index is built in its own child, then the
    # OCR of the pages with images runs; the order of the members is the run.
    INDEXING = "indexing"
    READING_IMAGES = "reading_images"
    DONE = "done"


class Reason(StrEnum):
    """Why a job failed or went stale."""

    ENCRYPTED_PDF = "encrypted_pdf"
    UNSUPPORTED_FORMAT = "unsupported_format"
    TOO_MANY_PAGES = "too_many_pages"
    OUT_OF_MEMORY = "out_of_memory"
    REPEATEDLY_STUCK = "repeatedly_stuck"
    LEAK_DETECTED = "leak_detected"
    CHECK_ERROR = "check_error"
    ORIGINAL_CHANGED = "original_changed"
    ORIGINAL_DELETED = "original_deleted"
    TARGET_NOT_WRITABLE = "target_not_writable"
    BACKEND_STATE_LOST = "backend_state_lost"
    DOWNLOAD_BLOCKED = "download_blocked"
    NOT_READABLE = "not_readable"
    RENDER_FAILED = "render_failed"
    BACKEND_UNAVAILABLE = "backend_unavailable"
    # Phase 2 (JOB-05): refusals of the pre-check and of the user.
    E2E_ENCRYPTED = "e2e_encrypted"
    ENCRYPTED_DOCUMENT = "encrypted_document"
    WRONG_TYPE = "wrong_type"
    DAMAGED = "damaged"
    TOO_LARGE = "too_large"
    UNSAFE_CONTENT = "unsafe_content"
    SIGNATURE_DECLINED = "signature_declined"
    # Quick 261128-st4: soffice stopped by its wall clock or RLIMIT_CPU.
    RENDER_TIMEOUT = "render_timeout"
    # L-02-02: seccomp or Landlock is missing, DOCX and ODT are refused (replaces D-02-11).
    PROTECTION_MISSING = "protection_missing"
    # L-02-09: angebotene Schutzschicht nicht ladbar (Kind-Exit 71), fail closed.
    PROTECTION_BROKEN = "protection_broken"
    # L-02-11: Grenze je Nutzer über offene Analyse-Aufträge plus beendete
    # render_timeout-Aufträge im Fenster, abgelehnt vor dem Auftrag.
    TOO_MANY_CONVERSIONS = "too_many_conversions"
    # Phase 3: the index child failed, the document could not be read completely.
    INDEX_FAILED = "index_failed"
    # Phase 4 (04-44): no room for the copy next to the original; only the PHP app says so.
    STORAGE_FULL = "storage_full"


class Task(StrEnum):
    """What a claim asks the container to do."""

    ANALYZE = "analyze"
    APPLY = "apply"
    PURGE = "purge"


class AckResult(StrEnum):
    """How the container closes a claimed task."""

    REVIEW = "review"
    VERIFIED = "verified"
    PURGED = "purged"
    FAILED = "failed"
    # A signed PDF: the job waits for the user to confirm that the signature is lost (D-02-04).
    CONFIRM = "confirm"
