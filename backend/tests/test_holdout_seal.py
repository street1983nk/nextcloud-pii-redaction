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
directory, with a self test that puts such a name into a real source. Since plan
04-31 a second gate of its own guards the plaintext folder of the holdout: no other
module names it or its gold files, only the three named readers ask the vault for
it (plain_folder), and the lock variable the test session sets stops every reader,
in a child process too.

No real key, no real holdout text and no real digest lives in this module. The
material below is prepared for the test, and the plaintext search of
test_canary_hygiene.py runs against exactly that material.
"""

import ast
import functools
import importlib.util
import json
import os
import re
import shutil
from collections.abc import Iterable
from pathlib import Path
from types import ModuleType
from typing import Any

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


def test_the_repository_pins_the_digest_of_the_sealed_holdout(holdout: ModuleType) -> None:
    """Plan 04-19 sealed the real holdout; the digest stands in the tree before any measurement."""
    pinned = holdout.pinned_digest()

    assert len(pinned) == 64
    # The same digest and nothing else is what the split of the drawing recorded.
    assert split_file()["archive"]["sha256"] == pinned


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
    # Since plan 04-19 the archive may lie here on the sealing machine; the tree never
    # takes it, because its whole folder is barred by the ci/eval/out/ line above.
    assert holdout.SEALED_ARCHIVE.relative_to(REPO_ROOT).as_posix().startswith("ci/eval/out/")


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


# -- the sealed real holdout of plan 04-19 ----------------------------------------------------

SPLIT_FILE = REPO_ROOT / "ci" / "eval" / "holdout_split.json"
SAMPLING_FILE = REPO_ROOT / "ci" / "corpus" / "sampling.json"
TESTSET_MANIFEST = REPO_ROOT / "ci" / "corpus" / "testset_manifest.json"
#: What a string of the split may look like: an identifier, a cell name, a digest or a
#: count key. A gold value like "Anna Beispiel" carries a space and a capital letter
#: behind a lower case start and fits none of these; prose lives in "about" alone.
SPLIT_WORD = re.compile(r"\A[a-z0-9][a-z0-9_/.:-]{0,79}\Z")


@functools.cache
def split_file() -> dict[str, Any]:
    return json.loads(SPLIT_FILE.read_text(encoding="utf-8"))


@functools.cache
def sampling_file() -> dict[str, Any]:
    return json.loads(SAMPLING_FILE.read_text(encoding="utf-8"))


@functools.cache
def manifest_rows() -> tuple[dict[str, Any], ...]:
    return tuple(json.loads(TESTSET_MANIFEST.read_text(encoding="utf-8"))["files"])


def split_ids() -> set[str]:
    return {doc_id for cell in split_file()["cells"].values() for doc_id in cell["doc_ids"]}


def free_text_findings(node: object, path: str = "split") -> list[str]:
    """Every string of the split that is no identifier shaped word; the place, never the value."""
    if isinstance(node, dict):
        found: list[str] = []
        for key, value in node.items():
            if key == "about" and isinstance(value, str):
                continue
            if not SPLIT_WORD.match(str(key)):
                found.append(f"{path}: a key that is no identifier shaped word")
                continue
            found.extend(free_text_findings(value, f"{path}.{key}"))
        return found
    if isinstance(node, list | tuple):
        return [finding for at, value in enumerate(node) for finding in free_text_findings(value, f"{path}[{at}]")]
    if isinstance(node, str) and not SPLIT_WORD.match(node):
        return [f"{path}: a string that is no identifier shaped word"]
    return []


def test_the_split_names_every_holdout_document_and_no_development_one() -> None:
    held = {str(row["doc_id"]) for row in manifest_rows() if row["part"] == "holdout"}
    development = {str(row["doc_id"]) for row in manifest_rows() if row["part"] == "development"}
    named = split_ids()

    assert named == held
    assert named & development == set()
    assert len(named) == split_file()["documents"]
    # Positive control of the disjointness check itself: one development id put in is caught.
    assert (named | set(sorted(development)[:1])) & development != set()


def test_the_split_occupies_every_holdout_cell_as_sampling_prescribes() -> None:
    plan = sampling_file()["holdout"]
    per_cell = plan["cells"]["documents_per_cell"]
    wanted = {
        f"holdout/{language}/{fmt}": int(per_cell[language])
        for language in sampling_file()["languages"]
        for fmt in sampling_file()["formats"]
    }

    counted = {name: len(cell["doc_ids"]) for name, cell in split_file()["cells"].items()}

    assert counted == wanted
    assert sum(counted.values()) == int(plan["total"]) == int(split_file()["documents"])
    # Every document of a cell really carries that language and that format in its row.
    rows = {str(row["doc_id"]): row for row in manifest_rows()}
    for name, cell in split_file()["cells"].items():
        _, language, fmt = name.split("/")
        for doc_id in cell["doc_ids"]:
            assert rows[doc_id]["language"] == language, doc_id
            assert rows[doc_id]["format"] == fmt, doc_id


def test_the_split_reports_doctype_and_name_origin_as_balance_without_a_target() -> None:
    """The two balance axes are shown, never judged: no target stands beside them (04-08)."""
    balance = split_file()["balance_only"]

    assert sorted(balance) == sorted(sampling_file()["strata"]["holdout_balance_only"])
    closed = {"doctype": set(sampling_file()["doctypes"]), "name_origin": set(sampling_file()["name_origins"])}
    for axis, per_language in balance.items():
        assert sorted(per_language) == sorted(sampling_file()["languages"]), axis
        for language, counts in per_language.items():
            assert counts, (axis, language)
            assert set(counts) <= closed[axis], (axis, language)
            assert all(isinstance(count, int) and count > 0 for count in counts.values()), (axis, language)
    # No target occupancy anywhere under the balance block, by word and not by promise.
    assert "target" not in json.dumps(balance)


def test_the_split_carries_no_text_no_gold_value_and_no_file_content() -> None:
    assert free_text_findings(split_file()) == []
    # Positive control on the same walk: a value and a key of the gold shape are caught.
    assert free_text_findings({"x": "Anna Beispiel, Musterweg 3"}) != []
    assert free_text_findings({"Anna Beispiel": 1}) != []
    raw = SPLIT_FILE.read_text(encoding="utf-8")
    assert '"text"' not in raw
    assert '"gold":' not in raw
    assert "holdout" in raw


#: The plans whose openings ran on the owner's machine and not in a gate run: the first seal
#: with its probe (04-19), the gold of form 2 out of the plaintext folder of the holdout and the
#: probe of the reseal (04-26), and the restore probe before the plaintext folder is deleted (04-33).
#: Every later local opening (seal_holdout.py --restore --into) needs its own entry here.
LOCAL_OPENING_PLANS = ("Plan 04-19", "Plan 04-26", "Plan 04-33")


def is_local_opening(record: dict[str, str]) -> bool:
    return record["run_url"] == "" and any(plan in record["reason"] for plan in LOCAL_OPENING_PLANS)


def sealed_archives(holdout: ModuleType) -> set[str]:
    """The pin of today and, since the reseal of plan 04-26, the archive it replaced."""
    held = {holdout.pinned_digest()}
    previous = split_file().get("previous_archive")
    if previous is not None:
        held.add(previous["sha256"])
    return held


def test_the_register_starts_with_the_probe_opening_and_every_later_one_names_its_run(holdout: ModuleType) -> None:
    """The first opening is the probe of the seal; every later opening names its run and comes in order.

    The only exceptions are the local openings of plans 04-19 and 04-26 with the owner's OK:
    they name no run, and each of them names an archive that was sealed in this tree.
    """
    records = lines_of(OPENINGS)

    assert records
    assert all(list(record) == RECORD_KEYS for record in records)
    assert "04-19" in records[0]["reason"]
    assert records[0]["archive_sha256"] in sealed_archives(holdout)
    for record in records[1:]:
        assert re.fullmatch(r"[0-9a-f]{64}", record["archive_sha256"])
        if is_local_opening(record):
            assert record["archive_sha256"] in sealed_archives(holdout), record["reason"]
            continue
        assert record["run_url"].startswith("https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/")
        assert re.fullmatch(r"[0-9a-f]{40}", record["commit"])
    stamps = [record["opened_at"] for record in records]
    assert stamps == sorted(stamps)
    # Positive control of the exception: a gate opening without its run is no local opening.
    assert not is_local_opening({**records[0], "reason": "gate run of plan 04-23"})
    assert not is_local_opening({**records[0], "run_url": "https://example.invalid/run"})
    # Positive control of plan 04-33: its line is a local opening, and one that names no archive
    # sealed in this tree is caught by the check of the loop above.
    restore_line = {**records[0], "reason": f"{RESTORE_REASON_OF_TOOL}, Vorgaenger", "archive_sha256": "f" * 64}
    assert is_local_opening(restore_line)
    assert restore_line["archive_sha256"] not in sealed_archives(holdout)


@functools.cache
def gate_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_eval_gate_run", REPO_ROOT / "ci" / "eval" / "gate_run.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _prepared_gate_archive(key: bytes, absent: str | None = None) -> tuple[bytes, list[str]]:
    """A sealed mini holdout of three languages: real tar, real gold shape, prepared values.

    With ``absent`` the first document carries one more gold line whose value stands nowhere
    in it, so the positive control of the gate run has to fail on purpose (plan 04-30).
    """
    import io
    import tarfile

    module = holdout_module()
    texts = {
        "de-hol-pdf_text-bescheid-01": "Bescheid fuer Anna Beispiel, geboren 1990. Sachbearbeiter Omer Yilmaz.",
        "en-hol-pdf_text-bescheid-01": "Decision for Anna Beispiel, issued today. Case worker Omer Yilmaz.",
        "fr-hol-pdf_text-bescheid-01": "Decision pour Anna Beispiel, rendue ce jour. Agent Omer Yilmaz.",
    }
    values = ["Anna Beispiel", "Omer Yilmaz"]
    origins = {"Anna Beispiel": "de", "Omer Yilmaz": "tr"}
    rows = []
    gold = []
    for doc_id, text in texts.items():
        rows.append(
            {
                "name": f"{doc_id}.pdf",
                "doc_id": doc_id,
                "part": "holdout",
                "language": doc_id.split("-")[0],
                "format": "pdf_text",
                "doctype": "bescheid",
                "gold_spans": len(values),
            }
        )
        for value in values:
            start = text.index(value)
            gold.append(
                json.dumps(
                    {
                        "type": "gold",
                        "doc_id": doc_id,
                        "start": start,
                        "end": start + len(value),
                        "text": value,
                        "category": "PERSON",
                        "origin": origins[value],
                    },
                    ensure_ascii=False,
                )
            )
    if absent is not None:
        first = rows[0]
        first["gold_spans"] = int(first["gold_spans"]) + 1
        gold.append(
            json.dumps(
                {
                    "type": "gold",
                    "doc_id": first["doc_id"],
                    "start": 0,
                    "end": len(absent),
                    "text": absent,
                    "category": "PERSON",
                    "origin": "de",
                },
                ensure_ascii=False,
            )
        )
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        entries = [
            ("manifest.json", json.dumps({"plan": "test", "part": "holdout", "files": rows}).encode("utf-8")),
            ("gold.jsonl", "".join(f"{line}\n" for line in gold).encode("utf-8")),
            *[(f"documents/{row['name']}", texts[str(row["doc_id"])].encode("utf-8")) for row in rows],
        ]
        for name, data in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return (module.seal(buffer.getvalue(), key), values)


def test_a_failed_control_of_the_gate_run_names_a_count_and_no_value_or_fingerprint(
    holdout: ModuleType,
    key: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """T-04-83, end to end: the gold of the holdout carries a value that stands in no document.

    The gate run ends with exit 2, and neither the value nor its fingerprint (reckoned here
    with match.fingerprint itself) reaches stdout or stderr; the line names document,
    category and count.
    """
    gate = gate_module()
    absent = "Unauffindbarix Nirgendwo"
    sealed, values = _prepared_gate_archive(key, absent=absent)
    archive = tmp_path / "prepared.sealed"
    archive.write_bytes(sealed)
    pinned = tmp_path / "holdout.sha256"
    pinned.write_text(f"{holdout.digest(sealed)}\n", encoding="utf-8")
    register = tmp_path / "openings.jsonl"
    register.write_text("", encoding="utf-8")
    vault_of_gate = gate.vault()
    monkeypatch.setattr(vault_of_gate, "DIGEST_FILE", pinned)
    monkeypatch.setattr(vault_of_gate, "OPENINGS_FILE", register)
    monkeypatch.setenv(holdout.KEY_VAR, key.hex())
    monkeypatch.setattr(gate.baseline().builder(), "extracted_text", lambda path, fmt: path.read_text("utf-8"))

    code = gate.main(
        [
            "--archive",
            str(archive),
            "--json",
            str(tmp_path / "gate-report.json"),
            "--register-line",
            str(tmp_path / "opening-line.jsonl"),
            "--reason",
            "prepared gate run of the test, no measurement of the real holdout",
            "--commit",
            "1" * 40,
        ]
    )

    said = capsys.readouterr()
    log = said.out + said.err
    assert code == 2, log
    fingerprint = gate.baseline().matching().fingerprint(absent)
    assert absent not in log
    assert fingerprint not in log
    assert "print=" not in log
    expected = "BASELINE-CONTROL-MISSING part=holdout doc=de-hol-pdf_text-bescheid-01 category=PERSON missing=1"
    assert expected in log.splitlines()
    assert plaintext_hits(log, values) == 0
    assert not (tmp_path / "gate-report.json").exists()


def test_the_gate_run_opens_measures_and_registers_a_prepared_holdout(
    holdout: ModuleType,
    key: bytes,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The whole chain of gate_run.py on a prepared vault: pin first, open once, one register
    line out, measurement with the positive control, and only aggregates in log and artifact."""
    gate = gate_module()
    sealed, values = _prepared_gate_archive(key)
    archive = tmp_path / "prepared.sealed"
    archive.write_bytes(sealed)
    pinned = tmp_path / "holdout.sha256"
    pinned.write_text(f"{holdout.digest(sealed)}\n", encoding="utf-8")
    register = tmp_path / "openings.jsonl"
    register.write_text("", encoding="utf-8")
    vault_of_gate = gate.vault()
    monkeypatch.setattr(vault_of_gate, "DIGEST_FILE", pinned)
    monkeypatch.setattr(vault_of_gate, "OPENINGS_FILE", register)
    monkeypatch.setenv(holdout.KEY_VAR, key.hex())
    # The reader of the measurement: the prepared documents are plain text, so the reader
    # of the builder (pdfminer for a real pdf) is replaced by the plain read and nothing else.
    monkeypatch.setattr(gate.baseline().builder(), "extracted_text", lambda path, fmt: path.read_text("utf-8"))

    code = gate.main(
        [
            "--archive",
            str(archive),
            "--json",
            str(tmp_path / "gate-report.json"),
            "--register-line",
            str(tmp_path / "opening-line.jsonl"),
            "--reason",
            "prepared gate run of the test, no measurement of the real holdout",
            "--commit",
            "1" * 40,
        ]
    )

    out = capsys.readouterr().out
    assert code == 0, out
    records = lines_of(register)
    assert len(records) == 1
    assert list(records[0]) == RECORD_KEYS
    assert records[0]["archive_sha256"] == holdout.digest(sealed)
    assert lines_of(tmp_path / "opening-line.jsonl") == records
    artifact = json.loads((tmp_path / "gate-report.json").read_text(encoding="utf-8"))
    runs = artifact["runs"]["holdout"]
    assert runs["corpus"]["documents"] == 3
    assert runs["control"]["ok"] is True
    assert runs["baseline"]["corpus_level"]["leak_rate"]["k"] > 0
    assert runs["ceiling"]["corpus_level"]["leak_rate"]["k"] == 0
    # Nothing of the prepared values reaches the log or the artifact; the search is proven
    # on itself right here.
    joined = out + json.dumps(artifact, ensure_ascii=False)
    assert plaintext_hits(joined, values) == 0
    assert plaintext_hits(joined + values[0], values) == 1

    # The counter check: one flipped bit, and the same pin refuses before any key is used.
    changed = bytearray(sealed)
    changed[30] ^= 0x01
    archive.write_bytes(bytes(changed))
    code = gate.main(
        [
            "--archive",
            str(archive),
            "--json",
            str(tmp_path / "gate-report-2.json"),
            "--register-line",
            str(tmp_path / "opening-line-2.jsonl"),
            "--reason",
            "prepared gate run against a changed archive",
        ]
    )
    assert code == 2
    assert lines_of(register) == records
    assert not (tmp_path / "gate-report-2.json").exists()


def test_an_archive_that_is_not_the_pinned_one_is_refused_against_the_real_pin(
    holdout: ModuleType, key: bytes, register: Path
) -> None:
    """The counter check of the pinning: a foreign or changed archive never opens here."""
    foreign = holdout.seal(PREPARED_PLAIN, key)
    assert holdout.digest(foreign) != holdout.pinned_digest()

    with pytest.raises(holdout.ArchiveDigestMismatch) as caught:
        holdout.open_sealed(foreign, key, None, PREPARED_REASON, openings_path=register)

    assert holdout.pinned_digest() in str(caught.value)
    assert lines_of(register) == []
    # And with its digest followed up, a wrong key still ends in the seal error: the pin
    # is the first gate, the seal the second, and neither opening left a line.
    with pytest.raises(holdout.SealBroken):
        holdout.open_sealed(foreign, os.urandom(32), holdout.digest(foreign), PREPARED_REASON, openings_path=register)
    assert lines_of(register) == []


# -- the reseal of plan 04-26 on a prepared vault --------------------------------------------------

SEAL_TOOL = REPO_ROOT / "ci" / "eval" / "seal_holdout.py"
BUILDER = REPO_ROOT / "ci" / "corpus" / "build_testset.py"
#: The values of the prepared holdout; no real holdout text, no real key, no real digest.
RESEAL_VALUES = ("Anna Beispiel", "Omer Yilmaz")
RESEAL_COMMIT = "2" * 40
#: The reason the restore probe of plan 04-33 writes into the register, as the tool names it.
RESTORE_REASON_OF_TOOL = "Wiederherstellungsprobe vor dem Loeschen des Klartext-Ordners (Plan 04-33)"
RESTORE_COMMIT = "3" * 40
#: The probe of the reseal and the two prior lines of the prepared register.
PRIOR_LINES = 2


def seal_tool() -> ModuleType:
    """ci/eval/seal_holdout.py, loaded fresh for every test, so no cache of one test reaches the next."""
    spec = importlib.util.spec_from_file_location("ci_eval_seal_holdout_test", SEAL_TOOL)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _form_two(doc_id: str, kind: str, start: int, value: str) -> str:
    """One line of gold of form 2 in the shape of build_testset._gold_lines_v2, prepared values."""
    line: dict[str, Any] = {
        "type": kind,
        "doc_id": doc_id,
        "form": 2,
        "coords": "reader",
        "placed": True,
        "start": start,
        "end": start + len(value),
        "read": value,
        "read_deviations": 0,
        "occurrence": 0,
        "source_start": start,
        "source_end": start + len(value),
    }
    if kind == "gold":
        line.update({"text": value, "category": "PERSON", "origin": "de", "rule": "einsetzung"})
    else:
        line.update({"target": "PERSON", "trap": "aktenzeichen"})
    return json.dumps(line, ensure_ascii=False)


class PreparedVault:
    """A test set, a manifest, a sampling plan, an old archive, its pin, a register and a key file.

    Every path of the vault module and of the seal tool is bent into tmp_path, and the real
    pin, the real register and the real split are weighed before and after the test.
    """

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: bytes) -> None:
        self.tool = seal_tool()
        self.vault = self.tool.vault()
        self.key = key
        self.testset = tmp_path / "testset"
        plain = self.testset / self.vault.PLAIN_DIRNAME
        plain.mkdir(parents=True)
        (self.testset / self.tool.DOCUMENTS).mkdir()
        rows: list[dict[str, Any]] = []
        gold: list[str] = []
        for at in (1, 2):
            doc_id = f"de-hol-pdf_text-bescheid-0{at}"
            body = f"Bescheid fuer {RESEAL_VALUES[0]}, Az. 7/2026. Sachbearbeiter {RESEAL_VALUES[1]}."
            data = f"prepared holdout document {at}, not real: {body}".encode()
            name = f"{doc_id}.pdf"
            (plain / name).write_bytes(data)
            text = data.decode()
            gold.append(_form_two(doc_id, "gold", text.index(RESEAL_VALUES[0]), RESEAL_VALUES[0]))
            gold.append(_form_two(doc_id, "zone", text.index("7/2026"), "7/2026"))
            rows.append(
                {
                    "name": name,
                    "doc_id": doc_id,
                    "part": "holdout",
                    "language": "de",
                    "format": "pdf_text",
                    "doctype": "bescheid",
                    "sha256": holdout_module().digest(data),
                    "bytes": len(data),
                    "gold_spans": 1,
                    "gold_counts": {"PERSON": 1},
                    "origin_counts": {"de": 1},
                    "trap_counts": {"aktenzeichen": 1},
                }
            )
        development = {**rows[0], "doc_id": "de-dev-pdf_text-bescheid-01", "name": "dev.pdf", "part": "development"}
        rows.append(development)
        self.gold = plain / self.vault.PLAIN_GOLD
        self.gold.write_text("".join(f"{line}\n" for line in gold), encoding="utf-8", newline="\n")
        self.gold_lines = gold
        self.development_gold = self.testset / self.tool.GOLD
        dev_line = _form_two(development["doc_id"], "gold", 0, "Erika Muster")
        self.development_gold.write_text(f"{dev_line}\n", encoding="utf-8", newline="\n")
        self.manifest = {"files": rows}
        self.sampling = {
            "seed": 7,
            "languages": ["de"],
            "formats": ["pdf_text"],
            "holdout": {"total": 2, "cells": {"documents_per_cell": {"de": 2}}},
        }
        monkeypatch.setattr(self.tool, "manifest", lambda: self.manifest)
        monkeypatch.setattr(self.tool, "sampling", lambda: self.sampling)
        self.split = tmp_path / "holdout_split.json"
        monkeypatch.setattr(self.tool, "SPLIT_FILE", self.split)
        sealed_dir = tmp_path / "vault"
        sealed_dir.mkdir()
        self.archive = sealed_dir / "holdout.sealed"
        self.old = self.vault.seal(b"prepared old archive of the test, not real", key)
        self.archive.write_bytes(self.old)
        self.old_pin = self.vault.digest(self.old)
        self.pin = tmp_path / "holdout.sha256"
        self.pin.write_text(f"{self.old_pin}\n", encoding="utf-8", newline="\n")
        self.register = tmp_path / "openings.jsonl"
        prior = [json.dumps(dict.fromkeys(RECORD_KEYS, "")) for _ in range(PRIOR_LINES)]
        self.register.write_text("".join(f"{line}\n" for line in prior), encoding="utf-8", newline="\n")
        monkeypatch.setattr(self.vault, "DIGEST_FILE", self.pin)
        monkeypatch.setattr(self.vault, "OPENINGS_FILE", self.register)
        monkeypatch.setattr(self.vault, "SEALED_DIR", sealed_dir)
        monkeypatch.setattr(self.vault, "SEALED_ARCHIVE", self.archive)
        keys = tmp_path / "keys"
        keys.mkdir()
        self.key_file = keys / "prepared.holdoutkey"
        self.key_file.write_text(f"{key.hex()}\n", encoding="utf-8", newline="\n")
        self.keys = keys
        monkeypatch.delenv(self.vault.KEY_VAR, raising=False)
        monkeypatch.setenv(self.vault.KEY_FILE_VAR, str(self.key_file))
        self.tmp = tmp_path

    def kept(self) -> Path:
        return self.archive.with_name(f"holdout.{self.old_pin[:12]}.sealed")

    def argv(self, *more: str) -> list[str]:
        return ["--reseal", "--testset", str(self.testset), "--commit", RESEAL_COMMIT, *more]

    def snapshot(self) -> dict[str, str]:
        """Every file of the prepared vault with its digest: what a refusal must leave as it was."""
        return {
            path.relative_to(self.tmp).as_posix(): holdout_module().digest(path.read_bytes())
            for path in sorted(self.tmp.rglob("*"))
            if path.is_file()
        }


REAL_FILES = (
    REPO_ROOT / "ci" / "eval" / "holdout.sha256",
    OPENINGS,
    REPO_ROOT / "ci" / "eval" / "holdout_split.json",
    REPO_ROOT / "ci" / "corpus" / "local_manifest.json",
)


@pytest.fixture
def prepared(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: bytes) -> Iterable[PreparedVault]:
    real = {path: path.read_bytes() for path in REAL_FILES}
    vault = PreparedVault(tmp_path, monkeypatch, key)

    def no_key_is_made(*_: object, **__: object) -> bytes:
        raise AssertionError("the reseal made or read a key past the vault")

    # The way that makes a key when none lies is barred for every reseal of this module.
    monkeypatch.setattr(vault.tool, "key_material", no_key_is_made)
    yield vault
    # No test of the reseal ever moved the real pin, the real register or the real split.
    assert {path: path.read_bytes() for path in REAL_FILES} == real


def opened_tar(vault: PreparedVault) -> dict[str, bytes]:
    """The new archive opened with the prepared key into a scratch register of its own."""
    import io
    import tarfile

    blob = vault.archive.read_bytes()
    scratch = vault.tmp / "scratch-openings.jsonl"
    plain = vault.vault.open_sealed(blob, vault.key, vault.vault.digest(blob), PREPARED_REASON, openings_path=scratch)
    with tarfile.open(fileobj=io.BytesIO(plain)) as archive:
        return {
            member.name: handle.read()
            for member in archive.getmembers()
            if (handle := archive.extractfile(member)) is not None
        }


def test_reseal_seals_the_same_documents_with_the_same_key_and_pins_before_the_probe(
    prepared: PreparedVault, capsys: pytest.CaptureFixture[str]
) -> None:
    before = prepared.register.read_text(encoding="utf-8")
    documents = {
        path.name: path.read_bytes() for path in (prepared.testset / prepared.vault.PLAIN_DIRNAME).glob("*.pdf")
    }
    development = prepared.development_gold.read_bytes()
    gold = prepared.gold.read_bytes()
    keys = prepared.snapshot()

    code = prepared.tool.main(prepared.argv())

    said = capsys.readouterr()
    assert code == 0, said.out + said.err
    new = prepared.archive.read_bytes()
    pinned = holdout_module().digest(new)
    assert pinned != prepared.old_pin
    assert prepared.pin.read_text(encoding="utf-8") == f"{pinned}\n"
    # The old archive is kept beside the new one, named after the first twelve signs of its digest.
    assert prepared.kept().read_bytes() == prepared.old
    # Same documents, gold of form 2, the same key: the new archive opens with the prepared key.
    entries = opened_tar(prepared)
    assert {name.split("/", 1)[1]: data for name, data in entries.items() if name.startswith("documents/")} == documents
    assert entries["gold.jsonl"].decode("utf-8").splitlines() == prepared.gold_lines
    assert json.loads(entries["manifest.json"])["plan"] == "04-26"
    # Exactly one line out of the probe, appended, and it names the new archive and its commit.
    after = prepared.register.read_text(encoding="utf-8")
    assert holdout_module().has_only_grown(before, after)
    records = lines_of(prepared.register)
    assert len(records) == PRIOR_LINES + 1
    assert records[-1]["archive_sha256"] == pinned
    assert records[-1]["commit"] == RESEAL_COMMIT
    assert "04-26" in records[-1]["reason"]
    # The split: plan, day, gold lines of form 2, the new archive and the previous one.
    split = json.loads(prepared.split.read_text(encoding="utf-8"))
    assert split["plan"] == "04-26"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", split["sealed_on"])
    assert split["gold_lines"] == len(prepared.gold_lines)
    assert split["archive"]["sha256"] == pinned
    assert split["archive"]["bytes"] == len(new)
    assert split["previous_archive"] == {
        "sha256": prepared.old_pin,
        "bytes": len(prepared.old),
        "kept_as": prepared.kept().name,
    }
    assert free_text_findings(split) == []
    # The separation of step 6 does not run again: the test set lies exactly as it lay.
    assert prepared.gold.read_bytes() == gold
    assert prepared.development_gold.read_bytes() == development
    assert sorted(path.name for path in (prepared.testset / prepared.tool.DOCUMENTS).iterdir()) == []
    assert "HOLDOUT-SEPARATE" not in said.out
    assert "HOLDOUT-COUNTER-CONTROL result=ok" in said.out
    # No key was made: the key folder holds the one prepared file and its bytes as they were.
    assert {name: value for name, value in prepared.snapshot().items() if name.startswith("keys/")} == {
        name: value for name, value in keys.items() if name.startswith("keys/")
    }
    # Nothing of a value or of the key reaches the log, the register or the split.
    joined = said.out + said.err + after + prepared.split.read_text(encoding="utf-8")
    assert plaintext_hits(joined, [*RESEAL_VALUES, prepared.key.hex()]) == 0
    assert plaintext_hits(joined + RESEAL_VALUES[0], list(RESEAL_VALUES)) == 1


def test_reseal_with_a_key_file_is_refused_before_anything_is_written(
    prepared: PreparedVault, capsys: pytest.CaptureFixture[str]
) -> None:
    before = prepared.snapshot()

    code = prepared.tool.main(prepared.argv("--key-file", str(prepared.key_file)))

    said = capsys.readouterr()
    assert code == 2
    assert "--key-file" in said.err
    assert prepared.snapshot() == before
    assert not prepared.split.exists()


def test_reseal_without_a_way_of_the_key_ends_in_exit_2_and_writes_nothing(
    prepared: PreparedVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(prepared.vault.KEY_FILE_VAR, raising=False)
    monkeypatch.delenv(prepared.vault.KEY_VAR, raising=False)
    before = prepared.snapshot()

    code = prepared.tool.main(prepared.argv())

    said = capsys.readouterr()
    assert code == 2
    # A message in plain words, which names the reseal and that nothing was written.
    assert "Neuversiegelung" in said.err
    assert "nichts geschrieben" in said.err
    assert prepared.snapshot() == before
    assert not prepared.split.exists()
    assert not prepared.kept().exists()


def test_reseal_takes_the_key_only_from_the_vault_and_never_makes_one(
    prepared: PreparedVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Counter check of the barred way: a reseal that made a key would end in the fixture's error."""
    asked: list[object] = []
    taken = prepared.vault.key_from_environment

    def counted(env: object = None) -> bytes:
        asked.append(env)
        return taken(env)

    monkeypatch.setattr(prepared.vault, "key_from_environment", counted)

    code = prepared.tool.main(prepared.argv())

    assert code == 0, capsys.readouterr().err
    # Asked exactly once, and without an environment of its own: the process environment counts.
    assert asked == [None]
    assert sorted(path.name for path in prepared.keys.iterdir()) == [prepared.key_file.name]
    # Positive control of the barred way: the fixture really refuses a key made past the vault.
    with pytest.raises(AssertionError, match="past the vault"):
        prepared.tool.key_material(prepared.keys / "made.holdoutkey")


def _changed_document(vault: PreparedVault) -> None:
    victim = sorted((vault.testset / vault.vault.PLAIN_DIRNAME).glob("*.pdf"))[0]
    victim.write_bytes(victim.read_bytes() + b" ")


def _gold_of_form_one(vault: PreparedVault) -> None:
    lines = list(vault.gold_lines)
    held = json.loads(lines[0])
    held.pop("form")
    lines[0] = json.dumps(held, ensure_ascii=False)
    vault.gold.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")


def _foreign_archive(vault: PreparedVault) -> None:
    vault.archive.write_bytes(vault.vault.seal(b"another archive than the pinned one", vault.key))


def _missing_archive(vault: PreparedVault) -> None:
    vault.archive.unlink()


def _kept_place_taken(vault: PreparedVault) -> None:
    vault.kept().write_bytes(b"another file under the name of the kept archive")


def _no_commit(vault: PreparedVault) -> None:
    del vault


REFUSALS = {
    "document_changed": (_changed_document, "anderen Bau"),
    "gold_not_form_two": (_gold_of_form_one, "Form 2"),
    "archive_not_pinned": (_foreign_archive, "Pin"),
    "archive_missing": (_missing_archive, "Archiv"),
    "kept_place_taken": (_kept_place_taken, "andere Datei"),
    "no_commit": (_no_commit, "--commit"),
}


@pytest.mark.parametrize("case", sorted(REFUSALS))
def test_reseal_refuses_and_leaves_pin_archive_register_and_split_as_they_were(
    case: str, prepared: PreparedVault, capsys: pytest.CaptureFixture[str]
) -> None:
    change, word = REFUSALS[case]
    change(prepared)
    before = prepared.snapshot()
    argv = prepared.argv()
    if case == "no_commit":
        argv = ["--reseal", "--testset", str(prepared.testset)]

    code = prepared.tool.main(argv)

    said = capsys.readouterr()
    assert code == 2, said.out
    assert word in said.out + said.err
    assert prepared.snapshot() == before
    assert not prepared.split.exists()
    assert len(lines_of(prepared.register)) == PRIOR_LINES
    assert plaintext_hits(said.out + said.err, list(RESEAL_VALUES)) == 0


def test_reseal_accepts_a_kept_copy_that_is_byte_for_byte_the_old_archive(
    prepared: PreparedVault, capsys: pytest.CaptureFixture[str]
) -> None:
    """Counter check of the refusal above: the same bytes under the kept name are no other file."""
    prepared.kept().write_bytes(prepared.old)

    code = prepared.tool.main(prepared.argv())

    assert code == 0, capsys.readouterr().err
    assert prepared.kept().read_bytes() == prepared.old
    assert len(lines_of(prepared.register)) == PRIOR_LINES + 1


def test_the_first_seal_still_needs_its_key_file(prepared: PreparedVault, capsys: pytest.CaptureFixture[str]) -> None:
    """Without --reseal the way of plan 04-19 stands as it was: no key file, no seal."""
    before = prepared.snapshot()

    code = prepared.tool.main(["--testset", str(prepared.testset)])

    assert code == 2
    assert "--key-file" in capsys.readouterr().err
    assert prepared.snapshot() == before


def test_the_seal_tool_knows_the_same_form_of_gold_as_the_builder() -> None:
    """seal_holdout.py imports no builder (gate of plan 04-07), so the number is held here."""
    held = [
        node.value.value
        for node in ast.walk(ast.parse(BUILDER.read_text(encoding="utf-8")))
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "GOLD_FORM"
        and isinstance(node.value, ast.Constant)
    ]
    assert held == [seal_tool().GOLD_FORM]


# -- the plaintext folder of the holdout, behind the vault (T-04-14, plan 04-31) ------------------
#
# Three lines guard the folder the holdout files moved into in plan 04-19: no other module
# names it (the static gate below), no other caller gets its path (plain_folder checks the
# frame above its own against PLAIN_READERS) and no test session opens the real place, not
# even through a child process (PLAIN_LOCK_VAR, set by conftest.py and read by the vault at
# the time of the call). Every case below works on a prepared test set in tmp_path.

#: The three readers, relative to the repository and in this order (owner decision of 25.12.2026).
PLAIN_READERS = ("ci/eval/seal_holdout.py", "ci/corpus/regold.py", "ci/corpus/local_manifest.py")
PREPARED_PLAIN_NAME = "de-hol-pdf_text-bescheid-01.pdf"


def prepared_plain_testset(root: Path, vault: ModuleType) -> tuple[Path, Path]:
    """A test set with a plaintext folder of the holdout and one prepared file in it."""
    testset = root / "testset"
    folder = testset / vault.PLAIN_DIRNAME
    folder.mkdir(parents=True)
    (testset / "documents").mkdir()
    (folder / PREPARED_PLAIN_NAME).write_bytes(b"prepared holdout document, not real")
    return testset, folder


def test_the_readers_of_the_plaintext_folder_are_exactly_the_three_named_tools(holdout: ModuleType) -> None:
    assert holdout.PLAIN_READERS == PLAIN_READERS
    assert all((REPO_ROOT / reader).is_file() for reader in holdout.PLAIN_READERS)
    # The folder and both gold files carry a guarded word; the gold files share its prefix.
    assert holdout.PLAIN_DIRNAME in holdout.PLAIN_GUARDED
    assert len(holdout.PLAIN_GUARDED) == 2
    stem = next(word for word in holdout.PLAIN_GUARDED if word != holdout.PLAIN_DIRNAME)
    assert holdout.PLAIN_GOLD.startswith(stem)
    assert holdout.PLAIN_GOLD_V1.startswith(stem)
    assert holdout.PLAIN_GOLD != holdout.PLAIN_GOLD_V1
    assert holdout.PLAIN_LOCK_VAR == "PII_HOLDOUT_PLAIN_LOCK"
    assert issubclass(holdout.PlainReaderRefused, holdout.HoldoutError)
    assert issubclass(holdout.PlainLocked, holdout.HoldoutError)


def test_the_seal_tool_reaches_the_plaintext_folder_through_the_vault(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = seal_tool()
    vault = tool.vault()
    monkeypatch.delenv(vault.PLAIN_LOCK_VAR, raising=False)
    testset, folder = prepared_plain_testset(tmp_path, vault)

    assert tool.locate(testset, PREPARED_PLAIN_NAME) == folder / PREPARED_PLAIN_NAME
    # Before the separation the file still lies in documents/, and locate says so.
    assert tool.locate(testset, "dev.pdf") == testset / "documents" / "dev.pdf"


def test_the_vault_refuses_a_caller_that_is_no_named_reader(
    holdout: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(holdout.PLAIN_LOCK_VAR, raising=False)
    testset = tmp_path / "testset"

    with pytest.raises(holdout.PlainReaderRefused) as caught:
        holdout.plain_folder(testset)
    said = str(caught.value)
    assert "test_holdout_seal.py" in said
    assert "T-04-14" in said
    # The refusal comes before a path is made: the test set is not named, nor the folder.
    assert str(testset) not in said
    assert holdout.PLAIN_DIRNAME not in said

    # A module with the very name of a reader, but outside the tree, is no reader either.
    impostor = tmp_path / "ci" / "eval" / "seal_holdout.py"
    impostor.parent.mkdir(parents=True)
    impostor.write_text("def ask(vault, testset):\n    return vault.plain_folder(testset)\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location("impostor_seal_holdout", impostor)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(holdout.PlainReaderRefused) as caught:
        module.ask(holdout, testset)
    assert "seal_holdout.py" in str(caught.value)
    assert "T-04-14" in str(caught.value)


def test_the_lock_variable_refuses_a_named_reader_and_lets_another_folder_through(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = seal_tool()
    vault = tool.vault()
    testset, folder = prepared_plain_testset(tmp_path, vault)
    other = tmp_path / "other" / vault.PLAIN_DIRNAME
    monkeypatch.setenv(vault.PLAIN_LOCK_VAR, os.pathsep.join([str(other), str(folder)]))

    with pytest.raises(vault.PlainLocked) as caught:
        tool.locate(testset, PREPARED_PLAIN_NAME)
    assert "T-04-14" in str(caught.value)
    assert vault.PLAIN_LOCK_VAR in str(caught.value)

    # Counter control: the variable is read at the time of the call, and another folder passes.
    monkeypatch.setenv(vault.PLAIN_LOCK_VAR, str(other))
    assert tool.locate(testset, PREPARED_PLAIN_NAME) == folder / PREPARED_PLAIN_NAME


def test_the_lock_compares_real_and_case_folded_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tool = seal_tool()
    vault = tool.vault()
    testset, folder = prepared_plain_testset(tmp_path, vault)

    # A test set named with a detour through ".." is the same test set.
    detour = tmp_path / "elsewhere" / ".." / testset.name
    monkeypatch.setenv(vault.PLAIN_LOCK_VAR, str(folder))
    with pytest.raises(vault.PlainLocked):
        tool.locate(detour, PREPARED_PLAIN_NAME)
    # The same detour in the variable locks the same folder.
    monkeypatch.setenv(vault.PLAIN_LOCK_VAR, str(tmp_path / "elsewhere" / ".." / testset.name / vault.PLAIN_DIRNAME))
    with pytest.raises(vault.PlainLocked):
        tool.locate(testset, PREPARED_PLAIN_NAME)
    if os.path.normcase("A") == "a":
        # Where the file system folds case, a folder named in other case is the same folder.
        monkeypatch.setenv(vault.PLAIN_LOCK_VAR, str(folder).swapcase())
        with pytest.raises(vault.PlainLocked):
            tool.locate(testset, PREPARED_PLAIN_NAME)
    # Counter control: a sibling whose name only begins like the folder is not locked.
    monkeypatch.setenv(vault.PLAIN_LOCK_VAR, str(folder) + "x")
    assert tool.locate(testset, PREPARED_PLAIN_NAME) == folder / PREPARED_PLAIN_NAME


def test_a_refused_caller_is_refused_even_when_the_folder_is_locked(
    holdout: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The caller is checked first: a stranger learns nothing, not even that the folder is locked."""
    testset = tmp_path / "testset"
    monkeypatch.setenv(holdout.PLAIN_LOCK_VAR, str(testset / holdout.PLAIN_DIRNAME))

    with pytest.raises(holdout.PlainReaderRefused):
        holdout.plain_folder(testset)


# -- the static gate over the plaintext folder (plan 04-31) ----------------------------------------
#
# A tuple of its own beside GUARDED_NAMES, so that the gate above keeps its three names. Two
# rules: no module under ci/ or backend/tests but the vault and this one names a word of
# PLAIN_GUARDED, not even in a comment; and under ci/ only PLAIN_READERS name plain_folder and
# the two gold names, while no ci module but the vault names the folder constant or the lock
# variable, so the folder itself is made in plain_folder() alone.

#: The test modules that may name the lock variable: the session that sets it and its two guards.
LOCK_NAMERS = ("conftest.py", "test_holdout_lock.py", "test_holdout_seal.py")
#: The names a ci module uses to reach the folder; the first three for the readers alone.
READER_NAMES = ("plain_folder", "PLAIN_GOLD", "PLAIN_GOLD_V1")
VAULT_ONLY_NAMES = ("PLAIN_DIRNAME", "PLAIN_LOCK_VAR")
VAULT_PATH = "ci/eval/holdout.py"


def named_identifiers(source: str, names: Iterable[str]) -> list[str]:
    """Every name of the list that a source uses as a name, an attribute, a definition or an import."""
    words = set(names)
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id in words:
            found.add(node.id)
        elif isinstance(node, ast.Attribute) and node.attr in words:
            found.add(node.attr)
        elif isinstance(node, ast.FunctionDef | ast.ClassDef) and node.name in words:
            found.add(node.name)
        elif isinstance(node, ast.alias):
            found.update(name for name in (node.name.rsplit(".", 1)[-1], node.asname) if name in words)
    return sorted(found)


def repo_relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def plain_guarded_hits(guarded: Iterable[str], paths: Iterable[Path]) -> dict[str, list[str]]:
    """Every scanned file that names a guarded word, in the AST or in the plain text."""
    words = list(guarded)
    hits: dict[str, list[str]] = {}
    for path in paths:
        source = source_of(path)
        found = guarded_findings(source, words)
        if plaintext_hits(source, words):
            found.append("names a guarded word in the plain text")
        if found:
            hits[repo_relative(path)] = found
    return hits


def ci_sources() -> dict[str, str]:
    return {repo_relative(path): source_of(path) for path in sorted(CI.rglob("*.py"))}


def ci_plain_findings(holdout: ModuleType, sources: dict[str, str]) -> dict[str, list[str]]:
    """Every ci module but the vault that reaches for the plaintext folder past plain_folder()."""
    readers = set(holdout.PLAIN_READERS)
    findings: dict[str, list[str]] = {}
    for name, source in sources.items():
        if name == VAULT_PATH:
            continue
        named = set(named_identifiers(source, (*READER_NAMES, *VAULT_ONLY_NAMES)))
        wrong = named & set(VAULT_ONLY_NAMES)
        if name not in readers:
            wrong |= named & set(READER_NAMES)
        if holdout.PLAIN_LOCK_VAR in source:
            wrong.add("the value of the lock variable")
        if wrong:
            findings[name] = sorted(wrong)
    return findings


def test_no_other_module_names_the_plaintext_folder_or_its_gold_files(holdout: ModuleType) -> None:
    assert plain_guarded_hits(holdout.PLAIN_GUARDED, _others()) == {}
    # Positive control: the vault names every guarded word in a string the AST gate sees.
    source = HOLDOUT.read_text(encoding="utf-8")
    assert all(guarded_findings(source, [word]) != [] for word in holdout.PLAIN_GUARDED)
    # The gate of the key variables keeps its three names.
    assert len(holdout.GUARDED_NAMES) == 3


def test_under_ci_only_the_named_readers_ask_the_vault_for_the_plaintext_folder(holdout: ModuleType) -> None:
    sources = ci_sources()

    assert ci_plain_findings(holdout, sources) == {}
    # Every reader really goes through the vault, and the vault is the one that defines the way.
    assert all("plain_folder" in named_identifiers(sources[reader], ["plain_folder"]) for reader in PLAIN_READERS)
    assert named_identifiers(sources[VAULT_PATH], [*READER_NAMES, *VAULT_ONLY_NAMES]) == sorted(
        [*READER_NAMES, *VAULT_ONLY_NAMES]
    )


def test_only_the_session_and_its_two_guards_name_the_lock_variable(holdout: ModuleType) -> None:
    named = {
        path.name
        for path in sorted(TESTS.rglob("*.py"))
        if named_identifiers(source := source_of(path), ["PLAIN_LOCK_VAR"]) or holdout.PLAIN_LOCK_VAR in source
    }

    assert named == set(LOCK_NAMERS)


def test_self_the_plain_gates_fire_at_a_name_a_comment_and_a_fourth_reader(holdout: ModuleType) -> None:
    guarded = holdout.PLAIN_GUARDED
    base = (TESTS / "test_container_smoke.py").read_text(encoding="utf-8")
    assert guarded_findings(base, guarded) == []
    assert plaintext_hits(base, list(guarded)) == 0

    folder = f'\nFOLDER = "{holdout.PLAIN_DIRNAME}"\n'
    comment = f"\n# the old gold lies in {holdout.PLAIN_GOLD_V1}\n"
    assert guarded_findings(base + folder, guarded) == [f"names {holdout.PLAIN_DIRNAME} in a string"]
    # A comment escapes the AST gate and is caught by the plain text search.
    assert guarded_findings(base + comment, guarded) == []
    assert plaintext_hits(base + comment, list(guarded)) == 1

    sources = ci_sources()
    fourth = {
        **sources,
        "ci/annotate/remerge.py": sources["ci/annotate/remerge.py"] + "\nX = vault().plain_folder(T)\n",
    }
    assert ci_plain_findings(holdout, fourth) == {"ci/annotate/remerge.py": ["plain_folder"]}
    built = {**sources, PLAIN_READERS[2]: sources[PLAIN_READERS[2]] + "\nX = T / vault().PLAIN_DIRNAME\n"}
    assert ci_plain_findings(holdout, built) == {PLAIN_READERS[2]: ["PLAIN_DIRNAME"]}
    locked = {**sources, PLAIN_READERS[1]: sources[PLAIN_READERS[1]] + f'\nX = "{holdout.PLAIN_LOCK_VAR}"\n'}
    assert ci_plain_findings(holdout, locked) == {PLAIN_READERS[1]: ["the value of the lock variable"]}
    assert named_identifiers("from holdout import PLAIN_GOLD as G\n", READER_NAMES) == ["PLAIN_GOLD"]


# -- the restore from the seals (plan 04-32) --------------------------------------------------------
#
# Before the plaintext folder of the holdout may be deleted, the seals must give back all of its
# files byte for byte: the documents and the gold of form 2 out of today's archive, the old gold
# out of the previous one. These cases build both archives in tmp_path, beside a plaintext folder
# that holds the very files, and run the probe and the restore of seal_holdout.py against them.


def _form_one(doc_id: str, start: int, value: str) -> str:
    """One line of the old gold, prepared values only."""
    return json.dumps(
        {
            "type": "gold",
            "doc_id": doc_id,
            "start": start,
            "end": start + len(value),
            "text": value,
            "category": "PERSON",
        },
        ensure_ascii=False,
    )


class RestorableVault(PreparedVault):
    """A prepared vault whose archive is today's tar and whose predecessor carries the old gold."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: bytes) -> None:
        super().__init__(tmp_path, monkeypatch, key)
        self.plain = self.testset / self.vault.PLAIN_DIRNAME
        self.holdout_rows = [row for row in self.manifest["files"] if row["part"] == "holdout"]
        old_lines = [_form_one(json.loads(line)["doc_id"], 0, RESEAL_VALUES[0]) for line in self.gold_lines[::2]]
        self.old_gold = "".join(f"{line}\n" for line in old_lines).encode("utf-8")
        (self.plain / self.vault.PLAIN_GOLD_V1).write_bytes(self.old_gold)
        previous = self.tool.archive_bytes(
            [
                ("manifest.json", b'{"plan": "04-19"}\n'),
                ("gold.jsonl", self.old_gold),
                *[(f"documents/{row['name']}", (self.plain / row["name"]).read_bytes()) for row in self.holdout_rows],
            ]
        )
        self.old = self.vault.seal(previous, key)
        self.old_pin = self.vault.digest(self.old)
        self.kept().write_bytes(self.old)
        self.seal_today(self.tool.archive_entries(self.testset, self.holdout_rows, self.gold_lines, "04-26"))
        self.split.write_text(
            json.dumps(
                {"previous_archive": {"sha256": self.old_pin, "bytes": len(self.old), "kept_as": self.kept().name}}
            ),
            encoding="utf-8",
            newline="\n",
        )
        self.local = tmp_path / "local_manifest.json"
        gold = self.gold.read_bytes()
        self.local.write_text(
            json.dumps({"holdout_gold_file": {"sha256": self.vault.digest(gold), "bytes": len(gold)}}),
            encoding="utf-8",
            newline="\n",
        )
        monkeypatch.setattr(self.tool, "LOCAL_MANIFEST_FILE", self.local)
        monkeypatch.setattr(self.tool, "OLD_GOLD_SHA256", self.vault.digest(self.old_gold))
        monkeypatch.setattr(self.tool, "OLD_GOLD_BYTES", len(self.old_gold))
        self.scratch = tmp_path / "scratch"
        self.scratch.mkdir()
        monkeypatch.setattr(self.tool, "RESTORE_SCRATCH", self.scratch)

    def seal_today(self, entries: list[tuple[str, bytes]]) -> None:
        """Seal these entries as today's archive and pin it."""
        self.today = self.vault.seal(self.tool.archive_bytes(entries), self.key)
        self.archive.write_bytes(self.today)
        self.today_pin = self.vault.digest(self.today)
        self.pin.write_text(f"{self.today_pin}\n", encoding="utf-8", newline="\n")

    def probe(self, *more: str) -> list[str]:
        return ["--restore-probe", "--testset", str(self.testset), "--commit", RESTORE_COMMIT, *more]

    def expected_names(self) -> set[str]:
        return {*(row["name"] for row in self.holdout_rows), self.vault.PLAIN_GOLD, self.vault.PLAIN_GOLD_V1}


@pytest.fixture
def restorable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: bytes) -> Iterable[RestorableVault]:
    real = {path: path.read_bytes() for path in REAL_FILES}
    vault = RestorableVault(tmp_path, monkeypatch, key)

    def no_key_is_made(*_: object, **__: object) -> bytes:
        raise AssertionError("the restore made or read a key past the vault")

    monkeypatch.setattr(vault.tool, "key_material", no_key_is_made)
    yield vault
    # No restore ever moved the real pin, the real register, the real split or the local manifest.
    assert {path: path.read_bytes() for path in REAL_FILES} == real


def test_the_restore_probe_gives_back_every_file_and_opens_each_archive_once(
    restorable: RestorableVault, capsys: pytest.CaptureFixture[str]
) -> None:
    code = restorable.tool.main(restorable.probe())

    said = capsys.readouterr()
    assert code == 0, said.out + said.err
    files = len(restorable.expected_names())
    assert f"HOLDOUT-RESTORE-COMPARE files={files} equal={files} differs=0 missing=0 extra=0" in said.out
    assert "HOLDOUT-RESTORE-TOTAL result=ok" in said.out
    # Exactly two lines, one per archive, each with its own digest, the commit and plan 04-33.
    records = lines_of(restorable.register)
    assert len(records) == PRIOR_LINES + 2
    assert [record["archive_sha256"] for record in records[-2:]] == [restorable.today_pin, restorable.old_pin]
    assert all(record["commit"] == RESTORE_COMMIT for record in records[-2:])
    assert all(RESTORE_REASON_OF_TOOL in record["reason"] for record in records[-2:])
    assert records[-2]["reason"] != records[-1]["reason"]
    assert all(record["run_url"] == "" for record in records[-2:])
    # The temporary folder is gone, and nothing else was written beside the test set.
    assert list(restorable.scratch.iterdir()) == []


def test_a_flipped_byte_in_the_plaintext_folder_is_named_by_its_document_and_ends_in_exit_2(
    restorable: RestorableVault, capsys: pytest.CaptureFixture[str]
) -> None:
    victim = restorable.plain / restorable.holdout_rows[0]["name"]
    data = bytearray(victim.read_bytes())
    data[3] ^= 0x01
    victim.write_bytes(bytes(data))

    code = restorable.tool.main(restorable.probe())

    said = capsys.readouterr()
    assert code == 2, said.out
    assert "differs=1" in said.out
    assert restorable.holdout_rows[0]["doc_id"] in said.out
    assert "HOLDOUT-RESTORE-TOTAL result=differs" in said.out
    assert list(restorable.scratch.iterdir()) == []


def test_a_missing_and_an_extra_file_are_counted_each(
    restorable: RestorableVault, capsys: pytest.CaptureFixture[str]
) -> None:
    (restorable.plain / restorable.holdout_rows[1]["name"]).unlink()
    (restorable.plain / "stray.pdf").write_bytes(b"a file the seals do not know")

    code = restorable.tool.main(restorable.probe())

    said = capsys.readouterr()
    assert code == 2, said.out
    assert "missing=1" in said.out
    assert "extra=1" in said.out
    assert list(restorable.scratch.iterdir()) == []


def _manifest_off(vault: RestorableVault) -> None:
    entries = vault.tool.archive_entries(vault.testset, vault.holdout_rows, vault.gold_lines, "04-26")
    entries = [
        (name, data.replace(b'"bytes": ', b'"bytes": 1') if name == "manifest.json" else data) for name, data in entries
    ]
    vault.seal_today(entries)


def _entry_outside(vault: RestorableVault) -> None:
    entries = vault.tool.archive_entries(vault.testset, vault.holdout_rows, vault.gold_lines, "04-26")
    vault.seal_today([*entries, ("other/stray.pdf", b"outside documents")])


ARCHIVE_REFUSALS = {"manifest_off": (_manifest_off, "manifest"), "entry_outside": (_entry_outside, "documents/")}


@pytest.mark.parametrize("case", sorted(ARCHIVE_REFUSALS))
def test_an_archive_off_the_manifest_or_with_an_entry_outside_is_refused_before_writing(
    case: str, restorable: RestorableVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    change, word = ARCHIVE_REFUSALS[case]
    change(restorable)
    written: list[int] = []

    def no_write(_folder: Path, contents: dict[str, bytes]) -> None:
        written.append(len(contents))

    monkeypatch.setattr(restorable.tool, "write_restored", no_write)

    code = restorable.tool.main(restorable.probe())

    said = capsys.readouterr()
    assert code == 2, said.out
    assert word in said.err
    assert "HOLDOUT-RESTORE-COMPARE" not in said.out
    assert list(restorable.scratch.iterdir()) == []
    # Refused before a single file was written.
    assert written == []


def test_the_probe_leaves_no_temporary_folder_after_an_abort(
    restorable: RestorableVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*_: object) -> dict[str, object]:
        raise RuntimeError("prepared abort of the comparison")

    monkeypatch.setattr(restorable.tool, "compare_plain", broken)

    code = restorable.tool.main(restorable.probe())

    assert code == 2
    assert "RuntimeError" in capsys.readouterr().out
    assert list(restorable.scratch.iterdir()) == []


def test_the_probe_prints_ids_and_numbers_and_no_value_or_text(
    restorable: RestorableVault, capsys: pytest.CaptureFixture[str]
) -> None:
    victim = restorable.plain / restorable.holdout_rows[0]["name"]
    victim.write_bytes(victim.read_bytes() + b" ")

    restorable.tool.main(restorable.probe())

    said = capsys.readouterr()
    values = [*RESEAL_VALUES, "prepared holdout document", restorable.key.hex()]
    assert plaintext_hits(said.out + said.err, values) == 0
    # Positive control: the search finds the values where they stand.
    assert plaintext_hits(restorable.gold.read_bytes() + victim.read_bytes(), values) >= 3


def test_the_restore_probe_takes_the_key_only_from_the_vault(
    restorable: RestorableVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    before = restorable.register.read_bytes()

    refused = restorable.tool.main(restorable.probe("--key-file", str(restorable.key_file)))
    assert refused == 2
    assert "--key-file" in capsys.readouterr().err
    monkeypatch.delenv(restorable.vault.KEY_FILE_VAR, raising=False)
    monkeypatch.delenv(restorable.vault.KEY_VAR, raising=False)
    keyless = restorable.tool.main(restorable.probe())
    assert keyless == 2
    capsys.readouterr()
    # Neither way left a line in the register, and no key was made.
    assert restorable.register.read_bytes() == before
    assert sorted(path.name for path in restorable.keys.iterdir()) == [restorable.key_file.name]
    assert list(restorable.scratch.iterdir()) == []


# -- the restore into a named folder, and the reseal after the deletion (plan 04-32) --------------


def restore_argv(into: Path, reason: str = "Plan 04-99: Test der Wiederherstellung", *more: str) -> list[str]:
    return ["--restore", "--into", str(into), "--reason", reason, "--commit", RESTORE_COMMIT, *more]


def test_restore_into_a_new_folder_outside_the_tree_lays_down_every_file_with_its_digest(
    restorable: RestorableVault, capsys: pytest.CaptureFixture[str]
) -> None:
    into = restorable.tmp / "restored"

    code = restorable.tool.main(restore_argv(into))

    said = capsys.readouterr()
    assert code == 0, said.out + said.err
    folder = into / restorable.vault.PLAIN_DIRNAME
    assert {path.name for path in folder.iterdir()} == restorable.expected_names()
    for name in restorable.expected_names():
        assert (folder / name).read_bytes() == (restorable.plain / name).read_bytes(), name
    records = lines_of(restorable.register)
    assert len(records) == PRIOR_LINES + 2
    assert all("Plan 04-99" in record["reason"] for record in records[-2:])
    # The output names the folder and that it is to be deleted after use; no value, no text.
    assert str(into) in said.out
    assert "loeschen" in said.out
    assert plaintext_hits(said.out + said.err, [*RESEAL_VALUES, "prepared holdout document"]) == 0


def _inside(vault: RestorableVault) -> list[str]:
    return restore_argv(REPO_ROOT / "ci" / "eval" / "out" / "restore-refused-04-32")


def _existing(vault: RestorableVault) -> list[str]:
    (vault.tmp / "exists").mkdir()
    return restore_argv(vault.tmp / "exists")


def _no_plan(vault: RestorableVault) -> list[str]:
    return restore_argv(vault.tmp / "restored", "Test ohne Plankennung")


def _restore_without_commit(vault: RestorableVault) -> list[str]:
    return ["--restore", "--into", str(vault.tmp / "restored"), "--reason", "Plan 04-99: Test"]


def _no_into(vault: RestorableVault) -> list[str]:
    del vault
    return ["--restore", "--reason", "Plan 04-99: Test", "--commit", RESTORE_COMMIT]


RESTORE_REFUSALS = {
    "inside_tree": (_inside, "Baum"),
    "existing": (_existing, "besteht"),
    "no_plan": (_no_plan, "Plan NN-NN"),
    "no_commit": (_restore_without_commit, "--commit"),
    "no_into": (_no_into, "--into"),
}


@pytest.mark.parametrize("case", sorted(RESTORE_REFUSALS))
def test_restore_refuses_before_the_first_register_line(
    case: str, restorable: RestorableVault, capsys: pytest.CaptureFixture[str]
) -> None:
    make, word = RESTORE_REFUSALS[case]
    argv = make(restorable)
    before = restorable.register.read_bytes()

    code = restorable.tool.main(argv)

    said = capsys.readouterr()
    assert code == 2, said.out
    assert word in said.err
    assert restorable.register.read_bytes() == before
    assert not (restorable.tmp / "restored").exists()
    assert not (REPO_ROOT / "ci" / "eval" / "out" / "restore-refused-04-32").exists()


def test_restore_removes_the_folder_again_when_a_written_file_deviates(
    restorable: RestorableVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    into = restorable.tmp / "restored"
    real_write = restorable.tool.write_restored

    def write_and_spoil(folder: Path, contents: dict[str, bytes]) -> None:
        real_write(folder, contents)
        victim = folder / restorable.holdout_rows[0]["name"]
        victim.write_bytes(victim.read_bytes() + b" ")

    monkeypatch.setattr(restorable.tool, "write_restored", write_and_spoil)

    code = restorable.tool.main(restore_argv(into))

    said = capsys.readouterr()
    assert code == 2, said.out
    assert restorable.holdout_rows[0]["doc_id"] in said.err
    assert not into.exists()


def test_reseal_without_the_plaintext_folder_points_to_the_restore_and_runs_on_the_restored_one(
    restorable: RestorableVault, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    into = restorable.tmp / "restored"
    assert restorable.tool.main(restore_argv(into)) == 0
    capsys.readouterr()
    shutil.rmtree(restorable.plain)
    asked: list[object] = []
    taken = restorable.vault.key_from_environment

    def counted(env: object = None) -> bytes:
        asked.append(env)
        return taken(env)

    monkeypatch.setattr(restorable.vault, "key_from_environment", counted)
    before = restorable.snapshot()

    code = restorable.tool.main(restorable.argv())

    said = capsys.readouterr()
    assert code == 2, said.out
    assert "--restore --into" in said.err
    assert "--testset" in said.err
    # Refused before the key was read and before anything was written.
    assert asked == []
    assert restorable.snapshot() == before

    code = restorable.tool.main(["--reseal", "--testset", str(into), "--commit", RESEAL_COMMIT])

    said = capsys.readouterr()
    assert code == 0, said.out + said.err
    assert asked == [None]
    assert "HOLDOUT-TOTAL result=ok" in said.out
