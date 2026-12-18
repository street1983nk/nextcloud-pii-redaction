"""The vault of the holdout set of phase 4: seal, open, pin, register (plan 04-06).

Four threats are held here (T-04-14 to T-04-17), every one of them with a
positive control, because a check that never fired proves nothing:

    seal / open_sealed      a sealed archive changed by one bit must fail to
                            open, and this module flips that bit instead of
                            claiming the failure. The digest pinned before the
                            measurement is compared before the key is touched at
                            all, and the proof of that order is an opening with
                            a deliberately wrong key that still ends in the
                            digest error, not in a seal error.
    key_from_environment    both ways of the open owner question O-04-01 stand
                            open and neither is chosen here: a key file outside
                            this tree, or the key itself out of the secret of an
                            environment. Both set at once is an error and no
                            order of precedence; none set names both ways and
                            says that O-04-01 is open.
    append_opening_record   one line per opening and nothing else, and
                            has_only_grown sees a deleted or changed earlier
                            line.
    assert_only_aggregates  numbers, cell counts and category names pass; a span
                            text, a document text or a file name does not.

Beside them the path gate: an AST walk over backend/tests and ci/ in which no
file but ci/eval/holdout.py may even name the two key variables or the holdout
directory, with a self test that puts such a name into a real source.

No real key, no real holdout text and no real digest lives in this module. The
material below is prepared for the test, and the plaintext search of
test_canary_hygiene.py runs against exactly that material.
"""

import ast
import functools
import importlib.util
import json
import os
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType

import pytest

from tests.conftest import BACKEND_ROOT, REPO_ROOT
from tests.test_canary_hygiene import plaintext_hits

HOLDOUT = REPO_ROOT / "ci" / "eval" / "holdout.py"
TESTS = BACKEND_ROOT / "tests"
CI = REPO_ROOT / "ci"
GITIGNORE = REPO_ROOT / ".gitignore"
OPENINGS = REPO_ROOT / ".planning" / "holdout-openings.jsonl"
# Prepared material, known to this module only: no real holdout text, no real key.
PREPARED_PLAIN = b"prepared holdout text, not real: Vorgang 7/2026, Anna Beispiel, Musterweg 3"
PREPARED_REASON = "prepared opening of the test, no measurement"
RECORD_KEYS = ["opened_at", "commit", "reason", "run_url", "report_sha256", "archive_sha256"]


@functools.cache
def holdout_module() -> ModuleType:
    """ci/eval/holdout.py as a module, loaded once per session and never at import time."""
    spec = importlib.util.spec_from_file_location("ci_eval_holdout", HOLDOUT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def holdout() -> ModuleType:
    return holdout_module()


@pytest.fixture
def key() -> bytes:
    """A key of the prescribed length, made here and nowhere stored."""
    return os.urandom(32)


@pytest.fixture
def register(tmp_path: Path) -> Path:
    return tmp_path / "openings.jsonl"


def lines_of(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


# -- seal and open -----------------------------------------------------------------------


def test_seal_and_open_are_inverse_and_leave_exactly_one_line(holdout: ModuleType, key: bytes, register: Path) -> None:
    blob = holdout.seal(PREPARED_PLAIN, key)

    assert len(blob) == 12 + len(PREPARED_PLAIN) + 16
    # The sealed bytes carry none of the plaintext in the clear.
    assert plaintext_hits(blob, [PREPARED_PLAIN.decode()]) == 0

    opened = holdout.open_sealed(
        blob, key, holdout.digest(blob), PREPARED_REASON, openings_path=register, commit="abc1234", run_url="prepared"
    )

    assert opened == PREPARED_PLAIN
    assert [record["reason"] for record in lines_of(register)] == [PREPARED_REASON]


def test_two_seals_of_the_same_text_differ_because_the_nonce_is_fresh(holdout: ModuleType, key: bytes) -> None:
    first = holdout.seal(PREPARED_PLAIN, key)
    second = holdout.seal(PREPARED_PLAIN, key)

    assert first != second
    assert first[:12] != second[:12]
    assert holdout.digest(first) != holdout.digest(second)


def test_a_flipped_bit_fails_authenticated_even_with_the_digest_followed_up(
    holdout: ModuleType, key: bytes, register: Path
) -> None:
    blob = bytearray(holdout.seal(PREPARED_PLAIN, key))
    blob[20] ^= 0x01
    changed = bytes(blob)

    # Positive control of the way the test changes the archive: the digest really moved,
    # and it is followed up here, so the archive passes the first gate and must fail at the second.
    assert holdout.digest(changed) != holdout.digest(holdout.seal(PREPARED_PLAIN, key))
    with pytest.raises(holdout.SealBroken):
        holdout.open_sealed(changed, key, holdout.digest(changed), PREPARED_REASON, openings_path=register)

    # A failed opening is no opening: nothing was appended.
    assert lines_of(register) == []


def test_a_rebuilt_archive_with_other_additional_data_fails(holdout: ModuleType, key: bytes, register: Path) -> None:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = os.urandom(12)
    foreign = nonce + AESGCM(key).encrypt(nonce, PREPARED_PLAIN, b"pii-holdout-v0")

    # Positive control: with the prescribed additional data the very same bytes open.
    mine = nonce + AESGCM(key).encrypt(nonce, PREPARED_PLAIN, holdout.ADDITIONAL_DATA)
    assert holdout.open_sealed(mine, key, holdout.digest(mine), PREPARED_REASON, openings_path=register)

    with pytest.raises(holdout.SealBroken):
        holdout.open_sealed(foreign, key, holdout.digest(foreign), PREPARED_REASON, openings_path=register)


def test_the_digest_is_compared_before_the_key_is_used(holdout: ModuleType, key: bytes, register: Path) -> None:
    blob = holdout.seal(PREPARED_PLAIN, key)
    wrong_key = os.urandom(32)
    pinned = holdout.digest(b"a different archive than the one measured")

    # Deliberately wrong key and deliberately wrong digest: the digest error must come,
    # which is only possible if the archive is weighed before the key is touched.
    with pytest.raises(holdout.ArchiveDigestMismatch):
        holdout.open_sealed(blob, wrong_key, pinned, PREPARED_REASON, openings_path=register)

    # Positive control: with the right digest the same wrong key ends in the seal error.
    with pytest.raises(holdout.SealBroken):
        holdout.open_sealed(blob, wrong_key, holdout.digest(blob), PREPARED_REASON, openings_path=register)
    assert lines_of(register) == []


def test_an_archive_too_short_for_a_nonce_is_no_archive(holdout: ModuleType, key: bytes, register: Path) -> None:
    stub = b"short"
    with pytest.raises(holdout.SealBroken):
        holdout.open_sealed(stub, key, holdout.digest(stub), PREPARED_REASON, openings_path=register)


def test_an_opening_without_a_reason_is_refused(holdout: ModuleType, key: bytes, register: Path) -> None:
    blob = holdout.seal(PREPARED_PLAIN, key)

    with pytest.raises(holdout.HoldoutError, match="reason"):
        holdout.open_sealed(blob, key, holdout.digest(blob), "   ", openings_path=register)
    assert lines_of(register) == []


# -- the digest pinned before the measurement --------------------------------------------


def test_a_missing_pinned_digest_is_an_error_naming_the_file_and_the_plan(
    holdout: ModuleType, key: bytes, tmp_path: Path, register: Path
) -> None:
    missing = tmp_path / "holdout.sha256"

    with pytest.raises(holdout.ArchiveDigestMissing) as caught:
        holdout.pinned_digest(missing)
    message = str(caught.value)
    assert "holdout.sha256" in message
    assert "04-19" in message

    blob = holdout.seal(PREPARED_PLAIN, key)
    with pytest.raises(holdout.ArchiveDigestMissing):
        holdout.open_sealed(blob, key, None, PREPARED_REASON, openings_path=register, digest_path=missing)
    assert lines_of(register) == []


def test_a_pinned_digest_of_the_wrong_shape_is_an_error(holdout: ModuleType, tmp_path: Path) -> None:
    pinned = tmp_path / "holdout.sha256"
    good = holdout.digest(b"prepared archive of the test")
    pinned.write_text(f"{good}\n", encoding="utf-8")
    assert holdout.pinned_digest(pinned) == good

    for bad in ("", "   \n", good[:63], good.upper(), f"{good} {good}"):
        pinned.write_text(bad, encoding="utf-8")
        with pytest.raises(holdout.HoldoutError):
            holdout.pinned_digest(pinned)


def test_the_repository_pins_no_digest_yet() -> None:
    """Plan 04-19 seals the real holdout and writes this file; before that every opening is an error."""
    assert not (REPO_ROOT / "ci" / "eval" / "holdout.sha256").exists()


# -- both ways of the key, and neither chosen --------------------------------------------


def test_a_key_file_outside_the_tree_and_the_secret_give_the_same_key(
    holdout: ModuleType, key: bytes, tmp_path: Path
) -> None:
    as_hex = key.hex()
    key_file = tmp_path / "prepared.holdoutkey"
    key_file.write_text(f"{as_hex}\n", encoding="utf-8")

    from_file = holdout.key_from_environment({holdout.KEY_FILE_VAR: str(key_file)})
    from_secret = holdout.key_from_environment({holdout.KEY_VAR: as_hex})

    assert from_file == from_secret == key


def test_base64_material_is_read_the_same_way(holdout: ModuleType, key: bytes) -> None:
    import base64

    padded = base64.b64encode(key).decode()
    bare = padded.rstrip("=")

    assert holdout.key_from_environment({holdout.KEY_VAR: padded}) == key
    assert holdout.key_from_environment({holdout.KEY_VAR: bare}) == key


def test_both_ways_set_at_once_is_an_error_and_no_order_of_precedence(
    holdout: ModuleType, key: bytes, tmp_path: Path
) -> None:
    key_file = tmp_path / "prepared.holdoutkey"
    key_file.write_text(key.hex(), encoding="utf-8")
    env = {holdout.KEY_FILE_VAR: str(key_file), holdout.KEY_VAR: key.hex()}

    with pytest.raises(holdout.KeyAmbiguous) as caught:
        holdout.key_from_environment(env)

    message = str(caught.value)
    assert holdout.KEY_FILE_VAR in message
    assert holdout.KEY_VAR in message
    assert plaintext_hits(message, [key.hex()]) == 0


def test_no_way_set_names_both_ways_and_the_open_question(holdout: ModuleType) -> None:
    with pytest.raises(holdout.KeyNotAvailable) as caught:
        holdout.key_from_environment({})

    message = str(caught.value)
    assert holdout.KEY_FILE_VAR in message
    assert holdout.KEY_VAR in message
    assert "O-04-01" in message
    assert "04-19" in message


def test_a_key_file_inside_the_tree_is_refused_before_it_is_read(holdout: ModuleType) -> None:
    inside = REPO_ROOT / "ci" / "eval" / "out" / "prepared.holdoutkey"
    assert not inside.exists()

    with pytest.raises(holdout.KeyInsideTree) as caught:
        holdout.key_from_environment({holdout.KEY_FILE_VAR: str(inside)})

    assert holdout.KEY_FILE_VAR in str(caught.value)
    # The refusal did not create or read anything inside the tree.
    assert not inside.exists()


def test_a_missing_key_file_is_an_error_naming_the_variable(holdout: ModuleType, tmp_path: Path) -> None:
    with pytest.raises(holdout.KeyNotAvailable, match=holdout.KEY_FILE_VAR):
        holdout.key_from_environment({holdout.KEY_FILE_VAR: str(tmp_path / "nothing.holdoutkey")})


def test_a_key_of_the_wrong_length_or_encoding_is_an_error(holdout: ModuleType) -> None:
    import base64

    short = base64.b64encode(os.urandom(16)).decode()
    long = os.urandom(48).hex()

    for material in (short, long, "not-a-key-at-all!!", "", "   "):
        with pytest.raises(holdout.HoldoutError):
            holdout.key_from_environment({holdout.KEY_VAR: material})
    # Positive control of the same door: a key of the right length passes it.
    assert len(holdout.key_from_environment({holdout.KEY_VAR: os.urandom(32).hex()})) == 32


def test_the_key_material_never_stands_in_a_message(holdout: ModuleType, tmp_path: Path) -> None:
    import base64

    material = base64.b64encode(os.urandom(31)).decode()
    key_file = tmp_path / "prepared.holdoutkey"
    key_file.write_text(material, encoding="utf-8")
    messages: list[str] = []

    for env in ({holdout.KEY_VAR: material}, {holdout.KEY_FILE_VAR: str(key_file)}):
        with pytest.raises(holdout.HoldoutError) as caught:
            holdout.key_from_environment(env)
        messages.append(str(caught.value))

    joined = "".join(messages)
    assert plaintext_hits(joined, [material]) == 0
    # Positive control of the search on this very text: the material put in is found.
    assert plaintext_hits(joined + material, [material]) == 1


def test_seal_refuses_a_key_of_the_wrong_length(holdout: ModuleType) -> None:
    with pytest.raises(holdout.KeyMalformed):
        holdout.seal(PREPARED_PLAIN, os.urandom(16))


# -- the register, only growing ----------------------------------------------------------


def test_every_opening_appends_exactly_one_line_with_the_prescribed_fields(
    holdout: ModuleType, key: bytes, register: Path
) -> None:
    blob = holdout.seal(PREPARED_PLAIN, key)
    pinned = holdout.digest(blob)

    holdout.open_sealed(blob, key, pinned, "first prepared opening", openings_path=register, commit="1111111")
    after_one = register.read_text(encoding="utf-8")
    holdout.open_sealed(blob, key, pinned, "second prepared opening", openings_path=register, commit="2222222")
    after_two = register.read_text(encoding="utf-8")

    records = lines_of(register)
    assert len(records) == 2
    assert [list(record) for record in records] == [RECORD_KEYS, RECORD_KEYS]
    assert [record["archive_sha256"] for record in records] == [pinned, pinned]
    assert [record["commit"] for record in records] == ["1111111", "2222222"]
    assert all(record["opened_at"].endswith("Z") for record in records)
    assert holdout.has_only_grown(after_one, after_two)
    # No opened holdout text and no key ever reaches the register.
    assert plaintext_hits(after_two, [PREPARED_PLAIN.decode(), key.hex()]) == 0


def test_has_only_grown_sees_a_deleted_or_changed_earlier_line(holdout: ModuleType) -> None:
    before = '{"reason": "one"}\n{"reason": "two"}\n'
    appended = f'{before}{{"reason": "three"}}\n'

    assert holdout.has_only_grown(before, appended)
    assert holdout.has_only_grown(before, before)
    assert not holdout.has_only_grown(before, '{"reason": "one"}\n')
    assert not holdout.has_only_grown(before, '{"reason": "one"}\n{"reason": "zwo"}\n{"reason": "three"}\n')
    assert not holdout.has_only_grown(before, "")


def test_the_register_in_the_repository_holds_only_well_formed_records() -> None:
    assert OPENINGS.exists()
    for record in lines_of(OPENINGS):
        assert list(record) == RECORD_KEYS, record


# -- the output gate ---------------------------------------------------------------------


def test_a_report_of_numbers_and_category_names_passes(holdout: ModuleType) -> None:
    report = {
        "leak_rate": 0.0,
        "recall": 0.987,
        "documents": 120,
        "by_category": {"PERSON": {"gold": 412, "found": 409, "missed": 3}, "IBAN": {"gold": 12, "found": 12}},
        "languages": ["de", "en", "fr"],
        "complete": True,
        "note": None,
    }

    holdout.assert_only_aggregates(report)
    assert holdout.aggregate_findings(report) == []


@pytest.mark.parametrize(
    "report",
    [
        {"spans": ["Anna Beispiel, Musterweg 3"]},
        {"by_category": {"PERSON": {"example": "Dr. Anna Beispiel"}}},
        {"files": ["holdout-042.pdf"]},
        {"source": "ci/eval/out/sealed/archive.sealed"},
        {"Anna Beispiel": 1},
        {"blob": b"raw bytes are no aggregate"},
        {"document": "Die Betroffene wohnt in Musterweg 3."},
    ],
)
def test_a_report_with_a_span_text_or_a_file_name_is_refused(holdout: ModuleType, report: object) -> None:
    assert holdout.aggregate_findings(report) != []
    with pytest.raises(holdout.AggregateLeak):
        holdout.assert_only_aggregates(report)


def test_the_refusal_names_the_place_and_not_the_value(holdout: ModuleType) -> None:
    leak = "Dr. Anna Beispiel, Musterweg 3"
    report = {"by_category": {"PERSON": {"gold": 7, "worst": leak}}}

    with pytest.raises(holdout.AggregateLeak) as caught:
        holdout.assert_only_aggregates(report)

    message = str(caught.value)
    assert "by_category" in message
    assert "PERSON" in message
    # Positive control: the search knows the value, it is in the report, and it is not in the message.
    assert plaintext_hits(message, [leak]) == 0
    assert plaintext_hits(message + leak, [leak]) == 1


def test_a_key_that_is_no_category_name_is_named_without_being_shown(holdout: ModuleType) -> None:
    report = {"Anna Beispiel": 1}

    with pytest.raises(holdout.AggregateLeak) as caught:
        holdout.assert_only_aggregates(report)

    assert plaintext_hits(str(caught.value), ["Anna Beispiel"]) == 0


# -- the path gate -------------------------------------------------------------------------


def guarded_findings(source: str, guarded: Iterable[str]) -> list[str]:
    """Every place in a source that names a key variable or the holdout directory."""
    words = tuple(guarded)
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.extend(f"names {word} in a string" for word in words if word in node.value)
        elif isinstance(node, ast.Name):
            found.extend(f"names {word} as a name" for word in words if word == node.id)
        elif isinstance(node, ast.Attribute):
            found.extend(f"names {word} as an attribute" for word in words if word == node.attr)
    return found


def source_of(path: Path) -> str:
    """The text of a scanned file; a byte that is no UTF-8 must not blind the gate.

    A guarded name is ASCII, so a replacement character can never hide one: a file that
    is not valid UTF-8 is a fault of its own, and this gate keeps judging it instead of
    ending in a decoding error before it reached the rest of the tree.
    """
    return path.read_text(encoding="utf-8", errors="replace")


def _scanned() -> list[Path]:
    tests = sorted(TESTS.rglob("*.py"))
    scripts = sorted(CI.rglob("*.py"))
    # Positive control of the scan: both folders really were walked.
    assert len(tests) > 40, len(tests)
    assert len(scripts) > 5, len(scripts)
    return tests + scripts


def _others() -> list[Path]:
    mine = {HOLDOUT.resolve(), Path(__file__).resolve()}
    return [path for path in _scanned() if path.resolve() not in mine]


def test_only_the_vault_itself_names_the_key_variables_or_the_holdout_directory(holdout: ModuleType) -> None:
    guarded = holdout.GUARDED_NAMES

    named = {path.name: findings for path in _others() if (findings := guarded_findings(source_of(path), guarded))}

    assert named == {}
    # Positive control: the gate does see the vault, it is let through by path only.
    assert guarded_findings(HOLDOUT.read_text(encoding="utf-8"), guarded) != []
    assert len(guarded) == 3


def test_self_the_gate_fires_at_a_name_put_into_another_source(holdout: ModuleType) -> None:
    guarded = holdout.GUARDED_NAMES
    source = (TESTS / "test_container_smoke.py").read_text(encoding="utf-8")
    assert guarded_findings(source, guarded) == []

    read = f'\nx = os.environ["{holdout.KEY_VAR}"]\n'
    folder = f'\nFOLDER = "ci/eval/out/{holdout.HOLDOUT_DIRNAME}"\n'

    assert guarded_findings(source + read, guarded) == [f"names {holdout.KEY_VAR} in a string"]
    assert guarded_findings(source + folder, guarded) == [f"names {holdout.HOLDOUT_DIRNAME} in a string"]
    assert guarded_findings(f"{holdout.KEY_FILE_VAR} = 1\n", guarded) != []


def test_no_other_file_even_mentions_the_names_in_a_comment(holdout: ModuleType) -> None:
    """A second check beside the AST gate and deliberately not its pattern: a plain text search."""
    guarded = list(holdout.GUARDED_NAMES)

    named = {path.name: hits for path in _others() if (hits := plaintext_hits(source_of(path), guarded))}

    assert named == {}
    # Positive control: the search finds the names where they stand, and the AST gate ignores a comment.
    assert plaintext_hits(HOLDOUT.read_text(encoding="utf-8"), guarded) >= len(guarded)
    assert guarded_findings(f"# {holdout.KEY_VAR}\n", guarded) == []
    assert plaintext_hits(f"# {holdout.KEY_VAR}\n", guarded) == 1


# -- nothing of the vault enters the tree ----------------------------------------------------


def test_the_sealed_archive_and_a_key_file_are_barred_from_the_tree(holdout: ModuleType) -> None:
    ignored = GITIGNORE.read_text(encoding="utf-8").splitlines()

    assert "*.sealed" in ignored
    assert "*.holdoutkey" in ignored
    assert "ci/eval/out/" in ignored
    assert holdout.SEALED_ARCHIVE.name.endswith(".sealed")
    assert holdout.SEALED_ARCHIVE.parent.name == holdout.HOLDOUT_DIRNAME
    assert not holdout.SEALED_ARCHIVE.exists()


def test_the_vault_imports_nothing_of_the_product(holdout: ModuleType) -> None:
    """The vault measures, so it stays out of backend/src and out of every document library."""
    forbidden = ("pii_redaction_backend", "fitz", "pymupdf", "pikepdf", "pypdf", "pdfminer")
    imported: list[str] = []

    for node in ast.walk(ast.parse(HOLDOUT.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)

    assert [name for name in imported if name.split(".")[0] in forbidden] == []
    assert any(name.startswith("cryptography") for name in imported), imported
    assert holdout.ADDITIONAL_DATA == b"pii-holdout-v1"
