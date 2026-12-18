"""The vault of the holdout set of phase 4: seal, open, pin and register (plan 04-06).

The holdout set is the yardstick for everything that comes later, and a yardstick
that was looked at is blunt. "Opened for the gate only" must therefore be an
access control and not an agreement (threats T-04-14 to T-04-17):

    seal()                  writes nonce (12 bytes) || ciphertext with AESGCM and
                            the fixed additional data pii-holdout-v1, so a changed
                            archive cannot be opened even by the right key.
    pinned_digest()         the sha256 of the sealed archive, written down in
                            ci/eval/holdout.sha256 BEFORE the measurement. While
                            that file is missing, every opening is an error; it is
                            plan 04-19 that fills it.
    open_sealed()           weighs the archive against that pinned digest FIRST,
                            decrypts SECOND and appends exactly one line to the
                            register THIRD. The order is part of the contract: a
                            swapped archive is refused before any key is touched.
    append_opening_record() one line per opening in .planning/holdout-openings.jsonl,
                            append only, so an opening without a trace stands out.
    assert_only_aggregates()  the second gate before anything is printed: numbers,
                            cell counts and category names may leave a gate run, a
                            document text, a span text or a file name may not.

Where the key lives is NOT decided. That is the open owner question O-04-01
(a GitHub environment with a required approval, or the key only locally with the
owner), and it belongs to plan 04-19. This module therefore keeps both ways open
and chooses neither, and it deliberately carries no default location:

    PII_HOLDOUT_KEY_FILE    the path of a key file OUTSIDE this tree, the local
                            way of the owner.
    PII_HOLDOUT_KEY         the key itself, the secret of a GitHub environment and
                            the way of the gate job.

Both set at once is an error and not an order of precedence: two sources mean
nobody knows any more which key counts. Neither set is an error too, and that
error names both ways and says that O-04-01 is still open. The key is 32 bytes,
hex or base64, and it is never written to a log, not even as a fingerprint of
itself; fingerprints are taken of the archive and of the report.

Only this file knows the two variable names and the holdout directory. Every
other file under backend/tests or ci/ that even names one of them turns the AST
gate in backend/tests/test_holdout_seal.py red.

The module imports nothing of the product and no document library: cryptography
for AESGCM (owner decision of 18.12.2026, plan 04-01) and the standard library.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import os
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# -- what the seal is made of ----------------------------------------------------------

ADDITIONAL_DATA = b"pii-holdout-v1"
NONCE_BYTES = 12
TAG_BYTES = 16
KEY_BYTES = 32

# -- where things are ------------------------------------------------------------------

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parents[1]
# The digest of the sealed archive, pinned before the measurement. Plan 04-19 writes it.
DIGEST_FILE = EVAL_DIR / "holdout.sha256"
# The register of openings: append only, one line of JSON per opening.
OPENINGS_FILE = REPO_ROOT / ".planning" / "holdout-openings.jsonl"
# The folder of the sealed holdout; barred from the tree by .gitignore, never committed.
HOLDOUT_DIRNAME = "holdout-sealed"
SEALED_DIR = EVAL_DIR / "out" / HOLDOUT_DIRNAME
SEALED_ARCHIVE = SEALED_DIR / "holdout.sealed"

# -- the two ways of the key, both open and neither chosen -------------------------------

KEY_FILE_VAR = "PII_HOLDOUT_KEY_FILE"
KEY_VAR = "PII_HOLDOUT_KEY"
# What no other file may even name; the path gate of the test module reads this tuple.
GUARDED_NAMES = (KEY_FILE_VAR, KEY_VAR, HOLDOUT_DIRNAME)

HEX_DIGEST = re.compile(r"\A[0-9a-f]{64}\Z")
# A category name, a metric name or a language tag: letters, digits and underscores, short.
AGGREGATE_NAME = re.compile(r"\A[A-Za-z][A-Za-z0-9_]{0,39}\Z")
# The fields of one line of the register, in this order.
RECORD_FIELDS = ("opened_at", "commit", "reason", "run_url", "report_sha256", "archive_sha256")


class HoldoutError(RuntimeError):
    """Anything that must stop an opening of the holdout."""


class KeyNotAvailable(HoldoutError):
    """No way of the key is set, or the named key file is not there."""


class KeyAmbiguous(HoldoutError):
    """Both ways are set: nobody knows which key counts."""


class KeyMalformed(HoldoutError):
    """The key material is not 32 bytes of hex or base64."""


class KeyInsideTree(HoldoutError):
    """The named key file lies inside this repository, where no key may ever lie."""


class ArchiveDigestMissing(HoldoutError):
    """ci/eval/holdout.sha256 is not there, so nothing was pinned before the measurement."""


class ArchiveDigestMismatch(HoldoutError):
    """The archive is not the one whose digest was written down before the measurement."""


class SealBroken(HoldoutError):
    """The seal does not authenticate: wrong key, changed archive or other additional data."""


class AggregateLeak(HoldoutError):
    """A report carries more than numbers, cell counts and category names."""


# -- digests -----------------------------------------------------------------------------


def digest(data: bytes) -> str:
    """The sha256 of some bytes, lower case hex: the only fingerprint this module ever prints."""
    return hashlib.sha256(data).hexdigest()


def pinned_digest(path: Path | None = None) -> str:
    """The digest written down before the measurement; its absence is an error, never a pass."""
    target = DIGEST_FILE if path is None else path
    if not target.is_file():
        raise ArchiveDigestMissing(
            f"no digest of the holdout archive is pinned: {target.name} is missing at {target}. "
            "Nothing was written down before the measurement, so nothing may be opened. "
            "Plan 04-19 seals the holdout and writes this file, after the owner answered O-04-01."
        )
    text = target.read_text(encoding="utf-8").strip()
    if not HEX_DIGEST.match(text):
        raise HoldoutError(
            f"{target.name} must hold exactly one sha256 in lower case hex and nothing else; "
            f"it holds {len(text)} characters that do not have that shape"
        )
    return text


# -- the key, both ways and no default -----------------------------------------------------


def decode_key(material: str) -> bytes:
    """32 bytes out of hex or base64; nothing of the material ever enters a message."""
    text = material.strip()
    if not text:
        raise KeyMalformed(f"the holdout key material is empty; {KEY_VAR} or the key file carries nothing")
    raw: bytes | None = None
    if len(text) == 2 * KEY_BYTES:
        try:
            raw = bytes.fromhex(text)
        except ValueError:
            raw = None
    if raw is None:
        padded = text + "=" * (-len(text) % 4)
        try:
            raw = base64.b64decode(padded, validate=True)
        except (binascii.Error, ValueError):
            raise KeyMalformed(
                f"the holdout key is neither {KEY_BYTES} bytes of hex nor {KEY_BYTES} bytes of base64"
            ) from None
    if len(raw) != KEY_BYTES:
        raise KeyMalformed(f"the holdout key must be {KEY_BYTES} bytes; this material decodes to another length")
    return raw


def _key_from_file(path: Path) -> bytes:
    """A key file outside this tree, the local way of the owner."""
    resolved = path.expanduser().resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise KeyInsideTree(
            f"{KEY_FILE_VAR} names a path inside this repository ({resolved}). "
            "No key ever lies in the tree; name a file outside it."
        )
    if not resolved.is_file():
        raise KeyNotAvailable(f"{KEY_FILE_VAR} names {resolved}, and there is no file there")
    return decode_key(resolved.read_text(encoding="utf-8"))


def key_from_environment(env: Mapping[str, str] | None = None) -> bytes:
    """The holdout key out of either way. Both ways is an error, neither way is an error."""
    source: Mapping[str, str] = os.environ if env is None else env
    key_file = (source.get(KEY_FILE_VAR) or "").strip()
    inline = (source.get(KEY_VAR) or "").strip()
    if key_file and inline:
        raise KeyAmbiguous(
            f"{KEY_FILE_VAR} and {KEY_VAR} are both set. Two sources mean nobody knows which key counts, "
            "so this is an error and not an order of precedence: unset one of the two."
        )
    if not key_file and not inline:
        raise KeyNotAvailable(
            "the holdout key is not available, and this run opens nothing without it. Two ways stand open: "
            f"{KEY_FILE_VAR} names a key file outside this tree (the local way of the owner), or "
            f"{KEY_VAR} carries the key itself (the secret of a GitHub environment, the way of the gate job). "
            "Which of the two holds the key is the open owner question O-04-01; it is not answered yet and "
            "this module picks no default. Plan 04-19 records the answer and lays the key down."
        )
    if inline:
        return decode_key(inline)
    return _key_from_file(Path(key_file))


def _checked_key(key: bytes) -> bytes:
    if len(key) != KEY_BYTES:
        raise KeyMalformed(f"the holdout key must be {KEY_BYTES} bytes; this one is not")
    return key


# -- sealing and opening ---------------------------------------------------------------


def seal(plain: bytes, key: bytes) -> bytes:
    """nonce (12 bytes) || ciphertext, authenticated over the fixed additional data."""
    nonce = os.urandom(NONCE_BYTES)
    return nonce + AESGCM(_checked_key(key)).encrypt(nonce, plain, ADDITIONAL_DATA)


def open_sealed(
    blob: bytes,
    key: bytes,
    expected_sha256: str | None = None,
    reason: str = "",
    *,
    run_url: str | None = None,
    commit: str | None = None,
    report_sha256: str = "",
    openings_path: Path | None = None,
    digest_path: Path | None = None,
) -> bytes:
    """Weigh the archive, then decrypt, then append one line. The order is the contract.

    `report_sha256` stays empty for an opening that is yet to produce its report; a run that
    re-measures a report it already has hands the digest of that report in, so the register
    says which report the opening belongs to. Nothing of the plaintext is ever recorded.
    """
    if not reason.strip():
        raise HoldoutError("an opening without a reason leaves no trace worth having: name why the holdout is opened")
    pinned = pinned_digest(digest_path) if expected_sha256 is None else expected_sha256
    archive = digest(blob)
    if not hmac.compare_digest(archive, pinned):
        raise ArchiveDigestMismatch(
            "the sealed archive is not the one that was pinned before the measurement: "
            f"pinned {pinned}, archive {archive}"
        )
    _checked_key(key)
    if len(blob) < NONCE_BYTES + TAG_BYTES:
        raise SealBroken("the sealed archive is too short to hold a nonce and a tag")
    try:
        plain = AESGCM(key).decrypt(blob[:NONCE_BYTES], blob[NONCE_BYTES:], ADDITIONAL_DATA)
    except InvalidTag:
        raise SealBroken(
            "the seal of the holdout does not authenticate: wrong key, changed archive "
            "or other additional data than pii-holdout-v1"
        ) from None
    append_opening_record(
        openings_path,
        reason=reason,
        archive_sha256=archive,
        report_sha256=report_sha256,
        run_url=run_url,
        commit=commit,
    )
    return plain


# -- the register ------------------------------------------------------------------------


def append_opening_record(
    path: Path | None = None,
    *,
    reason: str,
    archive_sha256: str,
    report_sha256: str = "",
    run_url: str | None = None,
    commit: str | None = None,
) -> dict[str, str]:
    """One line of JSON per opening, appended and never rewritten."""
    environment = os.environ
    record = {
        "opened_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": environment.get("GITHUB_SHA", "") if commit is None else commit,
        "reason": reason,
        "run_url": environment.get("GITHUB_RUN_URL", "") if run_url is None else run_url,
        "report_sha256": report_sha256,
        "archive_sha256": archive_sha256,
    }
    target = OPENINGS_FILE if path is None else path
    line = json.dumps(record, ensure_ascii=False, sort_keys=False)
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(f"{line}\n")
    return record


def has_only_grown(before: str, after: str) -> bool:
    """The register may only grow: the older text must stand unchanged at the start of the newer one."""
    return len(after) >= len(before) and after[: len(before)] == before


# -- the output gate -----------------------------------------------------------------------


def aggregate_findings(report: object, path: str = "report") -> list[str]:
    """Everything in a report that is no number, no cell count and no category name.

    A finding names the place and never the value, because the value is exactly what must
    not leave the gate run.
    """
    if report is None or isinstance(report, bool | int | float):
        return []
    if isinstance(report, str):
        if AGGREGATE_NAME.match(report):
            return []
        return [f"{path}: a string that is no number, no cell count and no category name"]
    if isinstance(report, Mapping):
        found: list[str] = []
        for raw_key, value in report.items():
            if not isinstance(raw_key, str) or not AGGREGATE_NAME.match(raw_key):
                found.append(f"{path}: a key that is no category name")
                continue
            found.extend(aggregate_findings(value, f"{path}[{raw_key!r}]"))
        return found
    if isinstance(report, list | tuple):
        found = []
        for index, value in enumerate(report):
            found.extend(aggregate_findings(value, f"{path}[{index}]"))
        return found
    return [f"{path}: a value of type {type(report).__name__} is no aggregate"]


def assert_only_aggregates(report: object) -> None:
    """The gate before anything is printed: aggregates leave, documents and spans stay."""
    findings = aggregate_findings(report)
    if findings:
        raise AggregateLeak("this report carries more than aggregates and must not be printed: " + "; ".join(findings))
