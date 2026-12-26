"""The data model of the PHP app, read from its sources (no PHP on this machine).

phpunit checks the enums in CI (``php/tests/Unit/ModelTest.php``). This module
decides locally what can be decided by reading the files:

1. Every enum under ``php/lib/Model`` carries exactly the words of the closed
   lists in 01-SKELETON.md, in that order.
2. The migrations under ``php/lib/Migration`` together create exactly the
   tables with exactly the columns of 01-SKELETON.md and of plan 03-08, and no
   column name contains a part that could carry clear text (``name``,
   ``path``, ``mime``, ``text``, ``value``, ``snippet``, ``title``,
   ``comment``, ``content``): success criterion 5 of phase 1, for every
   migration, not only the first.
3. Every enum value fits the length of the column it is stored in.
4. HintType is one list on both sides: the PHP enum carries the words of
   ``pii_redaction_backend.index.model.HintType`` in the same order (03-08).

Each rule has a mutated sample that has to make it fire.
"""

import re
from pathlib import Path

import pytest

from pii_redaction_backend.index.model import HintType
from tests.conftest import REPO_ROOT

MODEL = REPO_ROOT / "php" / "lib" / "Model"
MIGRATIONS = REPO_ROOT / "php" / "lib" / "Migration"
MIGRATION = MIGRATIONS / "Version000100Date20261107000000.php"

CLOSED_LISTS = {
    "Status": [
        "queued",
        "analyzing",
        "review",
        "submitted",
        "approved",
        "applying",
        "verified",
        "published",
        "failed",
        "stale",
        "cancelled",
        "expired",
        "confirm",
    ],
    "Reason": [
        "encrypted_pdf",
        "unsupported_format",
        "too_many_pages",
        "out_of_memory",
        "repeatedly_stuck",
        "leak_detected",
        "check_error",
        "original_changed",
        "original_deleted",
        "target_not_writable",
        "backend_state_lost",
        "download_blocked",
        "not_readable",
        "render_failed",
        "backend_unavailable",
        "e2e_encrypted",
        "encrypted_document",
        "wrong_type",
        "damaged",
        "too_large",
        "unsafe_content",
        "signature_declined",
        "render_timeout",
        "protection_missing",
        "protection_broken",
        "too_many_conversions",
        "index_failed",
        "storage_full",
    ],
    "Stage": ["waiting", "fetching", "checking", "converting", "rendering", "indexing", "reading_images", "done"],
    "Task": ["analyze", "apply", "purge"],
    "Mode": ["redact", "pseudonymize"],
    "Subject": ["review_ready", "job_failed", "job_stale", "copy_created"],
    "Lang": ["de", "en", "fr"],
    # Written out by hand from 03-02 (D-03-01), not read from either side.
    "HintType": [
        "offpage_text",
        "invisible_text",
        "transparent_text",
        "white_text",
        "covered_text",
        "tiny_text",
        "hidden_layer",
        "actualtext_differs",
        "annotation_text",
        "form_field",
        "attachment",
        "older_revision",
        "bookmarks",
        "document_properties",
        "xmp_metadata",
        "hidden_text",
        "unused_header_footer",
        "comments",
        "tracked_changes",
        "embedded_object",
        "alt_text",
        "field_code",
        "hidden_part",
        "image_text_ocr",
        "image_text_unread",
        "ocr_low_resolution",
    ],
}

TABLES = {
    "pii_jobs": [
        "id",
        "file_id",
        "initiator_uid",
        "file_etag",
        "mode",
        "lang",
        "status",
        "reason",
        "task",
        "stage",
        "pages_done",
        "pages_total",
        "claim_token",
        "lease_until",
        "attempts",
        "revision",
        "revision_hash",
        "output_sha256",
        "output_size",
        "output_file_id",
        "image_width",
        "image_height",
        "created_at",
        "updated_at",
        "expires_at",
    ],
    "pii_job_events": ["id", "job_id", "uid", "action", "at"],
    "pii_slot": ["id", "job_id", "claim_token", "lease_until"],
    # Plan 03-08: HintType words and numbers only.
    "pii_job_hints": ["id", "job_id", "hint_type", "page", "x0", "y0", "x1", "y1", "hits", "created_at"],
}

# Column a list is stored in: (table, column).
STORED_IN = {
    "Status": [("pii_jobs", "status"), ("pii_job_events", "action")],
    "Reason": [("pii_jobs", "reason")],
    "Stage": [("pii_jobs", "stage")],
    "Task": [("pii_jobs", "task")],
    "Mode": [("pii_jobs", "mode")],
    "Subject": [("pii_job_events", "action")],
    "Lang": [("pii_jobs", "lang")],
    "HintType": [("pii_job_hints", "hint_type")],
}

FORBIDDEN_PARTS = ("name", "path", "mime", "text", "value", "snippet", "title", "comment", "content")

CASE = re.compile(r"^\s*case\s+\w+\s*=\s*'([^']*)';", re.MULTILINE)
TABLE = re.compile(r"createTable\('([^']+)'\)")
COLUMN = re.compile(r"addColumn\('([^']+)',\s*Types::(\w+)(?:,\s*\[([^\]]*)\])?\)")
LENGTH = re.compile(r"'length'\s*=>\s*(\d+)")


def enum_values(source: str) -> list[str]:
    return CASE.findall(source)


def schema(source: str) -> dict[str, dict[str, tuple[str, int | None]]]:
    """Table to column to (type, length), in the order of the migration."""
    tables: dict[str, dict[str, tuple[str, int | None]]] = {}
    current: dict[str, tuple[str, int | None]] | None = None
    for line in source.splitlines():
        table = TABLE.search(line)
        if table:
            current = tables.setdefault(table.group(1), {})
            continue
        column = COLUMN.search(line)
        if column and current is not None:
            length = LENGTH.search(column.group(3) or "")
            current[column.group(1)] = (column.group(2), int(length.group(1)) if length else None)
    return tables


def migration_sources(root: Path = MIGRATIONS) -> str:
    """Every migration under ``root``, in file name order, as one source."""
    files = sorted(root.glob("Version*.php"))
    assert files, f"no migration under {root}"
    return "\n".join(path.read_text(encoding="utf-8") for path in files)


def forbidden_columns(tables: dict[str, dict[str, tuple[str, int | None]]]) -> list[str]:
    return [
        f"{table}.{column}"
        for table, columns in tables.items()
        for column in columns
        if any(part in column for part in FORBIDDEN_PARTS)
    ]


@pytest.mark.parametrize("name", sorted(CLOSED_LISTS))
def test_every_enum_carries_the_closed_list(name: str) -> None:
    source = (MODEL / f"{name}.php").read_text(encoding="utf-8")
    assert f"enum {name}: string" in source
    assert enum_values(source) == CLOSED_LISTS[name]


def test_the_migrations_create_exactly_the_skeleton_tables() -> None:
    tables = schema(migration_sources())
    assert {table: list(columns) for table, columns in tables.items()} == TABLES


def test_no_column_could_carry_clear_text() -> None:
    assert forbidden_columns(schema(migration_sources())) == []


def test_no_boolean_column() -> None:
    tables = schema(migration_sources())
    assert all(kind != "BOOLEAN" for columns in tables.values() for kind, _ in columns.values())


@pytest.mark.parametrize("name", sorted(STORED_IN))
def test_every_value_fits_its_column(name: str) -> None:
    tables = schema(migration_sources())
    values = enum_values((MODEL / f"{name}.php").read_text(encoding="utf-8"))
    for table, column in STORED_IN[name]:
        kind, length = tables[table][column]
        assert kind == "STRING"
        assert length is not None
        assert max(len(value) for value in values) <= length, f"{name} in {table}.{column}"


def test_the_rules_fire_on_mutated_samples() -> None:
    mutated = MIGRATION.read_text(encoding="utf-8").replace("'file_etag', Types::STRING", "'file_name', Types::STRING")
    assert forbidden_columns(schema(mutated)) == ["pii_jobs.file_name"]

    shortened = MIGRATION.read_text(encoding="utf-8").replace(
        "addColumn('reason', Types::STRING, ['notnull' => false, 'length' => 32])",
        "addColumn('reason', Types::STRING, ['notnull' => false, 'length' => 16])",
    )
    assert schema(shortened)["pii_jobs"]["reason"] == ("STRING", 16)
    assert max(len(value) for value in CLOSED_LISTS["Reason"]) > 16

    extra = (
        (MODEL / "Task.php")
        .read_text(encoding="utf-8")
        .replace("case Purge = 'purge';", "case Purge = 'purge';\n\tcase Extra = 'extra';")
    )
    assert enum_values(extra) != CLOSED_LISTS["Task"]


def test_the_migration_rule_reads_every_migration(tmp_path: Path) -> None:
    """A clear text column in a second migration is found, not only in the first."""
    (tmp_path / "Version000100Date20261107000000.php").write_text(
        MIGRATION.read_text(encoding="utf-8"), encoding="utf-8"
    )
    (tmp_path / "Version000900Date20270101000000.php").write_text(
        "$table = $schema->createTable('pii_later');\n"
        "$table->addColumn('snippet_hash', Types::STRING, ['notnull' => true, 'length' => 64]);\n",
        encoding="utf-8",
    )
    tables = schema(migration_sources(tmp_path))
    assert "pii_jobs" in tables
    assert forbidden_columns(tables) == ["pii_later.snippet_hash"]


# -- HintType in lockstep (plan 03-08) ----------------------------------------------------


def hint_type_problems(php_source: str) -> list[str]:
    """The PHP enum against the Python enum of the container, word by word."""
    php = enum_values(php_source)
    python = [member.value for member in HintType]
    return [] if php == python else [f"php {php} differs from python {python}"]


def test_hint_type_is_one_list_on_both_sides() -> None:
    assert hint_type_problems((MODEL / "HintType.php").read_text(encoding="utf-8")) == []
    assert [member.value for member in HintType] == CLOSED_LISTS["HintType"]


def test_the_hint_type_rule_fires_on_a_mutated_php_source() -> None:
    source = (MODEL / "HintType.php").read_text(encoding="utf-8")
    dropped = source.replace("\tcase TinyText = 'tiny_text';\n", "")
    assert dropped != source
    assert hint_type_problems(dropped) != []
    renamed = source.replace("'white_text'", "'white_texts'")
    assert renamed != source
    assert hint_type_problems(renamed) != []
    swapped = source.replace("'comments'", "'@@'").replace("'bookmarks'", "'comments'").replace("'@@'", "'bookmarks'")
    assert hint_type_problems(swapped) != []


# -- job event actions (plan 02-05) ------------------------------------------------------

JOB_EVENT_MAPPER = REPO_ROOT / "php" / "lib" / "Db" / "JobEventMapper.php"
ACTION_CONSTANT = re.compile(r"const (ACTION_\w+) = '([^']*)';")
ACTION_WORD = re.compile(r"[a-z_]{1,32}")


def action_problems(source: str) -> list[str]:
    """Every ACTION_ constant is a word of at most 32 characters from [a-z_] (the action column)."""
    return [
        f"{name} = {value!r}" for name, value in ACTION_CONSTANT.findall(source) if not ACTION_WORD.fullmatch(value)
    ]


def test_every_job_event_action_is_a_short_word() -> None:
    source = JOB_EVENT_MAPPER.read_text(encoding="utf-8")
    actions = dict(ACTION_CONSTANT.findall(source))
    assert actions == {
        "ACTION_PLACEHOLDER_REQUESTED": "placeholder_requested",
        "ACTION_SIGNATURE_NOTICE": "signature_notice",
        "ACTION_SIGNATURE_CONFIRMED": "signature_confirmed",
        "ACTION_MACROS_REMOVED": "macros_removed",
        "ACTION_EXTERNAL_LINKS_REMOVED": "external_links_removed",
        "ACTION_OWNER_PROTECTION_DROPPED": "owner_protection_dropped",
        "ACTION_HINTS_ACKNOWLEDGED": "hints_acknowledged",
    }
    assert action_problems(source) == []
    for name in actions:
        assert f"self::{name}," in source  # listed in ACTIONS, so isAllowedAction takes it


def test_the_action_rule_fires_on_a_long_or_odd_word() -> None:
    long_word = "a" * 33
    assert action_problems(f"const ACTION_X = '{long_word}';") == [f"ACTION_X = '{long_word}'"]
    assert action_problems("const ACTION_Y = 'Has Space';") == ["ACTION_Y = 'Has Space'"]
    assert action_problems("const ACTION_Z = '" + "a" * 32 + "';") == []
