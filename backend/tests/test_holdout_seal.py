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
import re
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


def test_the_register_starts_with_the_probe_opening_and_every_later_one_names_its_run(holdout: ModuleType) -> None:
    """The first opening is the probe of the seal; every later opening names its run and comes in order."""
    records = lines_of(OPENINGS)

    assert records
    assert all(list(record) == RECORD_KEYS for record in records)
    assert "04-19" in records[0]["reason"]
    assert records[0]["archive_sha256"] == holdout.pinned_digest()
    for record in records[1:]:
        assert record["run_url"].startswith("https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/")
        assert re.fullmatch(r"[0-9a-f]{40}", record["commit"])
        assert re.fullmatch(r"[0-9a-f]{64}", record["archive_sha256"])
    stamps = [record["opened_at"] for record in records]
    assert stamps == sorted(stamps)


@functools.cache
def gate_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_eval_gate_run", REPO_ROOT / "ci" / "eval" / "gate_run.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _prepared_gate_archive(key: bytes) -> tuple[bytes, list[str]]:
    """A sealed mini holdout of three languages: real tar, real gold shape, prepared values."""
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
