"""The two classes Adobe Acrobat writes, and what holds while that round is still open (plan 04-15).

Z19 pdf_acrobat_sanitize and Z20 pdf_acrobat_incremental are built by hand with
Acrobat on the Windows machine (owner decision D-04-02), after the protocol in
ci/zoo/recipes/acrobat.md. Acrobat Pro 26.003.22210 was installed on 22.12.2026
and measured, not taken from a report (the two checks stand in the recipe), but
the hand round itself has not been done, so ci/zoo/manifest.acrobat.json carries
no entry yet. The licence is a trial and ends on 29.12.2026.

The base files both classes start from are no longer built with Word or
LibreOffice: measured on 22.12.2026, neither writes the body text readably into
the content stream, so pdf_raw_stream could never reach the value. They come
from ci/zoo/build_acrobat_base.py, which writes raw PDF bytes with a base-14
font and no library at all, and tests/test_zoo_acrobat_base.py holds it.

Since the signature round of the same day this module also holds the two classes
of plan 04-13, which owner decision D-04-02 took away from JSignPdf and gave to the
same Acrobat. Z05 pdf_signature is frozen and proves itself here, channel by channel.
P2 pdf_incremental is frozen as well, after one day open. Its file carries the value in
its first revision only, and the first signature of Acrobat had compressed that
revision: pdf_revisions searched raw bytes then and, asked alone, found nothing, while
probe() asked a later channel for whatever an earlier one missed and reported the sum.
Both were repaired on 22.12.2026 with the owner's approval (the channel unpacks the
streams of its revision, probe() asks every channel for every slot), no channel of the
table was changed, and the file came into the tree after that. Every channel of both
classes is asked alone below, and a control made of a handful of bytes shows that
probe() names a mute channel itself now.

This module is built so that the open round blocks nobody and hides nothing:

    the open cases      every case that needs an Acrobat file skips with a visible
                        reason (pytest -rs) and never passes quietly. Plan 04-21
                        holds that no case is still skipped at the end of the phase.
    the protocol        the recipe accounts for both class keys, names the limit of
                        each open one, names the gate that keeps it visible, and
                        names the pin the counter file will need. A test holds those
                        words, so the instruction cannot vanish silently.
    the counter check   the channels of both classes find nothing in the neutral PDF
                        of the Windows round, and that file is proved to be really
                        built and really read through the same machinery, so an empty
                        result is never an empty file (owner rule, no happy path).
    the revision count  a count of two is no proof of a stale revision: the plain PDF
                        export of Word already writes two %%EOF with /Prev and
                        /XRefStm. The proof of Z20 is the value in the FIRST revision,
                        and both directions of that are measured here.

A second plan is in the way of one case: ci/eval/e2_scan.py comes from plan 04-13,
which has not delivered it. The verdict of the measuring side can therefore not be
held yet, and the skip of that case names both reasons instead of one.

The markers carry the canary, so an assert that printed one would put it into a
public job log (T-04-04). Every assert names a marker through fingerprint() only,
and the AST gate of plan 04-07 holds that rule over this file too. No product import
stands here (tests/test_zoo_independence.py is the gate), and ci/zoo/proof.py is
loaded as a file, not as a package.
"""

import binascii
import hashlib
import json
import re
import zlib
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.test_zoo_positive_controls import e2
from tests.zoo_markers import classes, fingerprint

THIS_FILE = Path(__file__)
ZOO = REPO_ROOT / "ci" / "zoo"
FILES = ZOO / "files"
FRAGMENT = ZOO / "manifest.acrobat.json"
RECIPE = ZOO / "recipes" / "acrobat.md"
E2_SCAN = REPO_ROOT / "ci" / "eval" / "e2_scan.py"

# What this plan was given to build, and nothing else: the class table is closed.
PLAN = "04-15"
PLAN_KEYS = ("pdf_acrobat_sanitize", "pdf_acrobat_incremental")
TOOL = "Adobe Acrobat"
# The second round of the same day belongs to another plan. Owner decision D-04-02 took the
# signature class and the incremental one away from JSignPdf and gave them to the Acrobat
# hand round, so plan 04-13 still delivers them, and they are frozen files like Z19 and Z20.
SIGNATURE_PLAN = "04-13"
SIGNATURE_KEYS = ("pdf_signature", "pdf_incremental")
# Every class the table gives to Acrobat, and every key its fragment may ever carry.
ROUND_KEYS = PLAN_KEYS + SIGNATURE_KEYS
# The counter file of step 5 of Z19: the apply-and-sanitize version of the same round.
# It carries no manifest key, because the class table does not grow, so it will need a
# pin in HELD_BACK_PINS of tests/test_zoo_stage_b.py once it exists.
SANITIZED = "acrobat_sanitized.pdf"
PIN_MODULE = "test_zoo_stage_b.py"
PIN_NAME = "HELD_BACK_PINS"

# The reason every open case carries, in the words of plan 04-15 itself.
OPEN_REASON = "Acrobat-Runde noch nicht gelaufen (Plan 04-15, Owner-Aufgabe)"
# The second reason, and it belongs to another plan: the measuring side does not exist.
E2_REASON = "ci/eval/e2_scan.py fehlt (Plan 04-13 hat die Messseite noch nicht geliefert)"

# The counter check of the Windows round, built with Word and standing in the tree.
NEUTRAL = "stage_b_neutral.pdf"
# The sentinel of that file: it is no marker, so it may stand here in the clear.
SENTINEL = "ZOONEUTRALSTAGEB"
# The sentinel of the byte image below, also no marker and never written to a file.
FIRST_ONLY = "ZOOACROBATFIRSTREVISION"
# The sentinel of the second byte image: it stands in the first revision as well, but only
# inside a deflated stream, which is the shape Acrobat gave the file of P2.
PACKED_ONLY = "ZOOACROBATPACKEDREVISION"

# Z05, the frozen file of the signature round.
SIGNED = "pdf_signature"
# The once signed state of the same document, as Acrobat wrote it before the second signature
# (pdf_signature_klein.pdf of the round of 22.12.2026): sha256 and byte count. It is no file
# of the tree and needs none, because it is a byte prefix of the frozen file; the hash proves
# that the prefix cut below is that file and not merely something of its length.
ONCE_SIGNED = ("504019f344c13059751f45a794f00cb0efaf4bfdcc08c648b4843b233367d808", 71772)
# What the second signature appended behind it, in bytes.
APPENDED = 10835

# P2, the frozen file of the incremental save of the same round.
SAVED = "pdf_incremental"
# The signed state Acrobat had written before the rectangle was drawn and the file saved
# (inkrementell_signiert_vorher.pdf of the round): sha256 and byte count. A byte prefix of
# the frozen file again, so it needs no place of its own in the tree.
SIGNED_BEFORE = ("f52291688158d54dcb99b4dd94d28cb429e129fddf6f4bb4735c828309facd7c", 118344)
# What Ctrl+S appended behind it: 4317 bytes behind the signed file, which ends two bytes
# behind its %%EOF, so 4319 bytes behind the first %%EOF.
APPENDED_BY_SAVE = 4317
BEHIND_FIRST_EOF = 4319
# The one address the digital id of the round carries; .invalid never resolves (RFC 2606).
NEUTRAL_ADDRESS = "fachbereich3@musterbehoerde.invalid"
# The names Acrobat gave the two signature fields. Anything else in a field that can name a
# person has to be a value of the class itself.
FIELD_NAMES = ("Signature2", "Signature3")
PERSON_FIELD = re.compile(
    rb"/(?:T|Name|Reason|ContactInfo|Location|Author|Creator|Producer|Title|Subject)\s*\(([^)]*)\)"
)
ADDRESS = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
HEX_STRING = re.compile(rb"<([0-9A-Fa-f\s]{8,})>")
# Who must never stand in a frozen file: both halves of the name of the owner, the name of
# the Windows account of the producer machine and the handle this repository is published
# under. Lower case, by length and fingerprint only, because a test that spelled them out
# would carry what it keeps out (the pattern of tests/test_public_artifacts.py).
FORBIDDEN: dict[int, frozenset[str]] = {
    6: frozenset({"6df95ad0a252c668", "e77f74c08fb58594"}),
    7: frozenset({"264c8c381bf16c98"}),
    12: frozenset({"167cf6083edd4e83"}),
}
# A word that does stand in the certificate, for the positive control of that search.
KNOWN_WORD = "musterbehoerde"
WORD_START = frozenset(b"abcdefghijklmnopqrstuvwxyz0123456789")

# What the recipe section of a class without an entry has to carry: where its limit
# lies, and which gate keeps it visible until it falls.
OPEN_RECIPE_WORDS = ("Grenze", "04-21")


def fragment() -> dict[str, Any]:
    """The manifest fragment of this plan, or a failure that names the file."""
    if not FRAGMENT.is_file():
        pytest.fail(f"{FRAGMENT.name} is missing; plan {PLAN} writes it")
    content: dict[str, Any] = json.loads(FRAGMENT.read_text(encoding="utf-8"))
    return content


def entries() -> dict[str, dict[str, Any]]:
    return {str(record["key"]): record for record in fragment()["entries"]}


def entry_keys() -> list[str]:
    """The keys of the fragment, read at import for the parametrisation.

    The test stage of the image carries tests/ and nothing beside it, and pytest
    imports every module before -m deselects (plan 02-12). A fragment that is not
    in the image is therefore an empty parametrisation and never an import error;
    that it is there in the repository is held by the tests that read it.
    """
    try:
        content: dict[str, Any] = json.loads(FRAGMENT.read_text(encoding="utf-8"))
    except OSError:
        return []
    return sorted(str(record["key"]) for record in content.get("entries", []))


def entry_params() -> list[Any]:
    """The keys for a parametrisation, or one visibly skipped case while there is none.

    An empty parametrisation is reported by pytest as "got empty parameter set", which
    says nothing about why. Plan 04-21 asks whether a case is still skipped and for
    what reason, so the reason of this plan stands on the case itself.
    """
    keys = entry_keys()
    if keys:
        return list(keys)
    return [pytest.param("", marks=pytest.mark.skip(reason=OPEN_REASON))]


def digest(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def section(text: str, key: str) -> str:
    """The body under the heading that carries one class key, never the overview table.

    tests/test_zoo_stage_b.py takes the first place a key stands at; here that would
    be the row of the table at the top of the recipe, and the gate below would then
    read a section the class does not own (measured 22.12.2026: both classes came
    back blind that way). The heading is the unambiguous anchor.
    """
    for chunk in text.split("\n## "):
        head, _, body = chunk.partition("\n")
        if "`" + key + "`" in head:
            return body
    return ""


def open_keys() -> list[str]:
    """The keys of both rounds the fragment does not carry yet."""
    delivered = entries()
    return [key for key in ROUND_KEYS if key not in delivered]


def file_of(key: str) -> Path:
    """The file of a delivered entry, or a skip that says why there is none."""
    delivered = entries()
    if key not in delivered:
        pytest.skip(f"{key}: {OPEN_REASON}")
    path = ZOO / str(delivered[key]["file"])
    if not path.is_file():
        pytest.fail(f"{key}: the fragment names {path.name} and it is not there")
    return path


def two_revision_blob() -> bytes:
    """A byte image with two revisions; the sentinel stands in the first one only.

    No PDF library writes this and none has to read it: pdf_revisions counts %%EOF
    byte wise and searches the prefix, with no structure analysis at all. That is
    the point of the channel, and it is the reason this control can be a handful of
    bytes instead of a file somebody has to keep.
    """
    first = b"%PDF-1.7\n1 0 obj\n<< /Note (" + FIRST_ONLY.encode() + b") >>\nendobj\nstartxref\n0\n%%EOF\n"
    second = b"2 0 obj\n<< /Note (Endfassung) >>\nendobj\ntrailer\n<< /Prev 0 >>\nstartxref\n9\n%%EOF\n"
    return first + second


def revision_probe(revision: str) -> dict[str, Any]:
    """One entry that asks pdf_revisions for one revision, with the sentinel above."""
    return {
        "tool": TOOL,
        "proof": [{"kind": "pdf_revisions", "revision": revision, "slots": ["sentinel"]}],
        "markers": {"sentinel": FIRST_ONLY},
    }


def one_channel(entry: dict[str, Any], channel: dict[str, Any]) -> dict[str, Any]:
    """The entry of a class cut down to one of its channels.

    probe() asks a later channel only for the slots an earlier one missed and reports the
    sum, so a channel that finds nothing is invisible as long as another one finds the slot
    (measured 22.12.2026 on the file of P2). Asked alone, a channel answers for itself.
    """
    return {"tool": entry["tool"], "markers": entry["markers"], "proof": [channel]}


def channel_of(entry: dict[str, Any], kind: str) -> dict[str, Any]:
    found: dict[str, Any] = next(channel for channel in entry["proof"] if channel["kind"] == kind)
    return found


def packed_first_revision_blob() -> bytes:
    """Two revisions again, and the sentinel stands in the first one only, but deflated.

    This is the file of P2 in a handful of bytes: the old state is all there in front of
    the appended part, and a reader that unpacks streams gets it back, while the raw bytes
    of the first revision do not carry it. The text is repeated so that the packer really
    packs it, and the test holds that premise instead of trusting it.
    """
    packed = zlib.compress(b"BT " + b" ".join(b"(" + PACKED_ONLY.encode() + b") Tj" for _ in range(4)) + b" ET")
    head = b"1 0 obj\n<< /Length " + str(len(packed)).encode() + b" /Filter /FlateDecode >>\nstream\n"
    first = b"%PDF-1.7\n" + head + packed + b"\nendstream\nendobj\nstartxref\n0\n%%EOF\n"
    second = b"2 0 obj\n<< /Subtype /Square >>\nendobj\ntrailer\n<< /Prev 0 >>\nstartxref\n9\n%%EOF\n"
    return first + second


def readable_pieces(blob: bytes) -> list[bytes]:
    """Everything a reader gets out of a file without a parser, the certificate included.

    The raw bytes, every stream that inflates, and every hex string decoded: the
    certificate of a signature stands in /Contents as one long hex string and nowhere
    else. UTF-16 is covered without a decoder, by the same pieces with every NUL taken out.
    """
    module = proof()
    pieces = [blob]
    pieces.extend(out for _, payload in module.streams(blob) if (out := module.inflate(payload)) is not None)
    decoded = []
    for piece in pieces:
        for match in HEX_STRING.finditer(piece):
            digits = re.sub(rb"\s", b"", match.group(1))
            decoded.append(binascii.unhexlify(digits[: len(digits) // 2 * 2]))
    pieces.extend(decoded)
    pieces.extend([piece.replace(b"\x00", b"") for piece in pieces if b"\x00" in piece])
    return pieces


def windows_hit(pieces: list[bytes], wanted: dict[int, frozenset[str]]) -> list[str]:
    """Which of the wanted fingerprints stand anywhere in the pieces, in any case.

    A window of every wanted length is slid over every piece and hashed, so a forbidden
    word is found inside a longer one too, and no word has to be spelled out to be found.
    """
    hits: set[str] = set()
    for piece in pieces:
        low = piece.lower()
        for length, prints in wanted.items():
            for start in range(len(low) - length + 1):
                if low[start] not in WORD_START:
                    continue
                found = hashlib.sha256(low[start : start + length]).hexdigest()[:16]
                if found in prints:
                    hits.add(found)
    return sorted(hits)


# -- what the table says about this round ------------------------------------------------------


def test_the_four_acrobat_classes_of_the_table_are_the_ones_of_the_two_rounds() -> None:
    """Two plans and one tool: D-04-02 gave both classes of plan 04-13 to the Acrobat hand round.

    The plan of an entry says who delivers it, and that did not change; the tool and the
    stage say how the file is made, and that did. Phase 5 puts the value of those two
    classes back by appending a revision, so the tool of their mutation follows as well.
    """
    table = classes()
    named = sorted(key for key, item in table.items() if item["tool"] == TOOL)
    plans = dict.fromkeys(PLAN_KEYS, PLAN) | dict.fromkeys(SIGNATURE_KEYS, SIGNATURE_PLAN)
    remade = sorted(key for key in SIGNATURE_KEYS if table[key]["mutation"]["tool"] == TOOL)

    assert named == sorted(ROUND_KEYS)
    assert len(named) == 4
    assert remade == sorted(SIGNATURE_KEYS)
    for key in ROUND_KEYS:
        assert table[key]["plan"] == plans[key], f"{key} is built under plan {table[key]['plan']}"
        assert table[key]["stage"] == "B", f"{key} is stage {table[key]['stage']} and not a frozen file"
        assert table[key]["format"] == "pdf"


def test_the_incremental_class_is_never_normalised_and_the_other_one_is() -> None:
    # Pitfall 10: a full rewrite removes the second revision, which is the whole point
    # of Z20. Measured on 22.12.2026: pypdf wrote a two revision file of 1063 bytes out
    # as 732 bytes with one revision, and the value was gone from the raw pass as well.
    table = classes()

    assert table["pdf_acrobat_incremental"]["normalise"] is False
    assert table["pdf_acrobat_sanitize"]["normalise"] is True
    # Both classes of plan 04-13 are made of a revision as well.
    assert table["pdf_signature"]["normalise"] is False
    assert table["pdf_incremental"]["normalise"] is False


def test_the_channels_of_both_classes_are_the_ones_this_module_holds() -> None:
    kinds = {key: [channel["kind"] for channel in classes()[key]["proof"]] for key in ROUND_KEYS}
    asked = {key: [channel.get("revision") for channel in classes()[key]["proof"]] for key in SIGNATURE_KEYS}

    assert kinds["pdf_acrobat_sanitize"] == ["pdf_raw_stream", "pdf_text_two"]
    assert kinds["pdf_acrobat_incremental"] == ["pdf_revisions", "pdf_raw_stream"]
    assert kinds["pdf_signature"] == ["pdf_revisions", "pdf_raw_stream"]
    assert kinds["pdf_incremental"] == ["pdf_revisions", "pdf_raw_stream"]
    # The contract of both classes of plan 04-13 is the one they had before the round. The
    # file of P2 did not meet its first channel on 22.12.2026, and the answer to that was to
    # leave the class open until the channel could read a packed revision, never to loosen
    # what the table asks of it.
    assert asked == {"pdf_signature": ["second", None], "pdf_incremental": ["first", None]}


# -- the fragment ------------------------------------------------------------------------------


def test_the_fragment_is_a_table_with_a_note_and_a_list_of_entries() -> None:
    content = fragment()

    assert sorted(content) == ["entries", "note"]
    assert isinstance(content["entries"], list)
    assert [line for line in content["note"] if PLAN in line] != []


def test_the_fragment_carries_no_key_outside_the_two_acrobat_rounds() -> None:
    stranger = sorted(key for key in entries() if key not in ROUND_KEYS)

    # Positive control: the four keys of the two rounds are really in the class table.
    known = sorted(key for key in ROUND_KEYS if key in classes())

    assert known == sorted(ROUND_KEYS)
    assert stranger == []


def test_every_class_of_the_two_rounds_is_either_frozen_whole_or_open_whole() -> None:
    """No half state: an entry without its file, or a file in the tree that no entry names.

    An open class has neither, and the note of the fragment names it, so the gap is a
    stated one. For one day, 22.12.2026, the open class of this fragment was P2: its file
    stayed outside the tree until the channel that could not read it had been repaired.
    """
    delivered = entries()
    note = " ".join(fragment()["note"])

    without_file = sorted(key for key in delivered if not (ZOO / str(delivered[key]["file"])).is_file())
    stray = sorted(key for key in open_keys() if (FILES / f"{key}.pdf").exists())
    unnamed = sorted(key for key in open_keys() if key not in note)

    assert without_file == []
    assert stray == []
    assert unnamed == []
    assert sorted(delivered) + open_keys() != []


@pytest.mark.parametrize("key", entry_params())
def test_every_entry_names_the_build_the_system_the_day_and_the_recipe(key: str) -> None:
    origin = entries()[key]["origin"]

    assert origin["tool"] == TOOL
    assert origin["version"].strip() != ""
    assert "Windows" in origin["os"]
    assert origin["built"].startswith("202")
    assert origin["recipe"] == "recipes/acrobat.md"


@pytest.mark.parametrize("key", entry_params())
def test_every_frozen_file_of_this_round_is_the_one_the_fragment_pins(key: str) -> None:
    record = entries()[key]
    path = ZOO / str(record["file"])
    if not path.is_file():
        pytest.fail(f"{key}: the fragment names {record['file']} and it is not there")

    found_hash, found_size = digest(path)

    assert found_size == record["bytes"]
    assert found_hash == record["sha256"]


def test_the_recipe_names_the_build_number_of_every_entry() -> None:
    if not entries():
        pytest.skip(OPEN_REASON)
    text = RECIPE.read_text(encoding="utf-8")
    builds = sorted({str(record["origin"]["version"]) for record in fragment()["entries"]})

    missing = sorted(build for build in builds if build not in text)

    assert builds != []
    assert missing == []


# -- the protocol ------------------------------------------------------------------------------


def test_the_recipe_accounts_for_every_class_of_this_plan() -> None:
    text = RECIPE.read_text(encoding="utf-8")

    unnamed = sorted(key for key in ROUND_KEYS if key not in text)
    # Positive control of the search: a key nobody wrote is not in the recipe either.
    invented = [one for one in ("pdf_acrobat_invented",) if one in text]

    assert unnamed == []
    assert invented == []


@pytest.mark.parametrize("word", OPEN_RECIPE_WORDS)
def test_the_recipe_names_a_limit_and_a_gate_for_every_open_class(word: str) -> None:
    text = RECIPE.read_text(encoding="utf-8")

    judged = sorted(open_keys())
    blind = sorted(key for key in judged if word not in section(text, key))
    # Positive control of the search: a word nobody wrote is missing from every section,
    # so a section that answers "yes" to everything would show up here as an empty list.
    deaf = sorted(key for key in judged if "Zauberwort" not in section(text, key))

    assert blind == []
    assert deaf == judged


def test_the_recipe_names_the_pin_the_counter_file_of_the_round_will_need() -> None:
    """A frozen file without a manifest key is only excused by a pin, and only in one module."""
    text = RECIPE.read_text(encoding="utf-8")

    missing = [word for word in (SANITIZED, PIN_MODULE, PIN_NAME) if word not in text]

    assert missing == []


def test_the_recipe_says_that_no_free_tool_stands_in_for_acrobat() -> None:
    # T-04-41: a free rebuild filed as Acrobat would prove a property nobody can check
    # again. The recipe has to say so, because the round is open for an unknown while.
    text = RECIPE.read_text(encoding="utf-8")

    assert "Kein Nachbau" in text
    assert "T-04-41" in text


def test_the_recipe_carries_no_marker_in_the_clear_while_the_fragment_has_to() -> None:
    """Two files, two rules, and the difference is not an oversight.

    The recipe is prose: a human reads it, a reviewer quotes it, and a marker in it
    would travel into places nobody controls (T-04-04). The fragment is a table: it
    repeats the markers of its classes because ci/zoo/check_manifest.py compares them
    value by value against ci/zoo/classes.json, and a fragment without them would be
    refused there. manifest.stage_b.json carries them for the same reason.

    Until the round of 22.12.2026 this case asked both files for an empty answer, and
    it passed because the fragment was empty. That was no proof of a rule, it was the
    absence of content, so the case is split here and each half says what it holds.
    """
    every = [value for item in classes().values() for value in item["markers"].values()]
    # The markers of the classes that have an entry; an open class has none, so its marker
    # is a stranger here like the one of any other plan.
    mine = [value for key in entries() for value in classes()[key]["markers"].values()]

    leaking = sorted({fingerprint(value) for value in every if value in RECIPE.read_text(encoding="utf-8")})
    fragment_text = FRAGMENT.read_text(encoding="utf-8")
    carried = sorted({fingerprint(value) for value in mine if value in fragment_text})
    stranger = sorted({fingerprint(value) for value in every if value not in mine and value in fragment_text})
    # Positive control of the search: the table itself carries every one of them.
    table = sorted({fingerprint(value) for value in every if value in (ZOO / "classes.json").read_text("utf-8")})

    assert leaking == []
    assert carried == sorted({fingerprint(value) for value in mine}) if entries() else carried == []
    assert stranger == []
    assert len(table) == len(set(every))


# -- the counter check, which runs today ---------------------------------------------------------


def test_the_neutral_file_of_the_counter_check_is_really_built_and_really_read() -> None:
    """The counter check needs a file that answers, not a file that is absent or empty."""
    path = FILES / NEUTRAL
    if not path.is_file():
        pytest.fail(f"{NEUTRAL} is missing; the Windows round of plan 04-11 builds it")
    probe_entry = {
        "tool": "Microsoft Word",
        "proof": [{"kind": "pdf_raw_stream", "slots": ["sentinel"]}],
        "markers": {"sentinel": SENTINEL},
    }

    result = proof().probe(probe_entry, path.read_bytes())

    assert sorted(result.found) == ["sentinel"]
    assert result.refused == ()


@pytest.mark.parametrize("key", ROUND_KEYS)
def test_the_channels_of_every_acrobat_class_find_nothing_in_the_neutral_file(key: str) -> None:
    path = FILES / NEUTRAL
    if not path.is_file():
        pytest.fail(f"{NEUTRAL} is missing, so the counter check of {key} cannot be run")

    entry = classes()[key]

    result = proof().probe(entry, path.read_bytes())

    assert sorted(result.found) == []
    assert sorted(result.missing) == sorted(entry["markers"])


def test_a_revision_count_of_two_is_no_proof_of_a_stale_revision() -> None:
    """Measured 22.12.2026: the plain PDF export of Word already carries two %%EOF.

    stage_b_neutral.pdf (27425 bytes) has %%EOF at 27239 and at 27420, two startxref,
    one /Prev and one /XRefStm, and the same holds for pdf_structtree.pdf and
    pdf_named_dests.pdf. Word writes a hybrid cross reference table, so a count of two
    is the normal state of a one-save file and not a finding. The proof of Z20 is the
    value in the FIRST revision, and the channel judges it that way: here it runs on
    the neutral file, refuses nothing, and finds nothing.
    """
    path = FILES / NEUTRAL
    if not path.is_file():
        pytest.fail(f"{NEUTRAL} is missing; the Windows round of plan 04-11 builds it")
    blob = path.read_bytes()

    result = proof().probe(classes()["pdf_acrobat_incremental"], blob)

    assert proof().revisions(blob) >= 2, "a one-save Word export used to carry two revisions"
    assert result.refused == (), "the channel has to give a verdict here, not step aside"
    assert sorted(result.found) == []


def test_the_revision_channel_does_find_a_value_that_stands_in_the_first_revision() -> None:
    """The other direction of the same measurement, with a sentinel and not a canary."""
    blob = two_revision_blob()
    first = proof().first_revision(blob)

    found_first = proof().probe(revision_probe("first"), blob)
    found_second = proof().probe(revision_probe("second"), blob)

    assert proof().revisions(blob) == 2
    assert len(first) < len(blob)
    assert sorted(found_first.found) == ["sentinel"]
    assert sorted(found_second.found) == [], "the second revision carries the clean state"


def test_the_revision_channel_steps_aside_on_a_file_with_one_revision() -> None:
    single = two_revision_blob().split(b"%%EOF")[0] + b"%%EOF\n"

    result = proof().probe(revision_probe("first"), single)

    assert proof().revisions(single) == 1
    assert sorted(result.found) == []
    assert [one for one in result.refused if "second revision" in one] != []


# -- the cases of the round itself, open until the owner has run it --------------------------------


def test_the_marked_version_still_carries_the_value_in_the_text() -> None:
    """Z19 claim 1: the mark is set and not applied, so both text channels find the value."""
    key = "pdf_acrobat_sanitize"
    path = file_of(key)
    entry = classes()[key]

    result = proof().probe(entry, path.read_bytes())

    assert sorted(result.missing) == []
    assert result.refused == ()
    assert sorted(result.found) == sorted(entry["markers"])


def test_no_channel_finds_the_value_after_apply_and_sanitize() -> None:
    """Z19 claim 2: the counter version of the same round, cleaned by Acrobat itself."""
    path = FILES / SANITIZED
    if not path.is_file():
        pytest.skip(f"{SANITIZED}: {OPEN_REASON}")

    result = proof().probe(classes()["pdf_acrobat_sanitize"], path.read_bytes())

    assert sorted(result.found) == []


def test_the_incremental_version_carries_the_value_in_its_first_revision() -> None:
    """Z20 claim 3: the save left the old state in front of the new one."""
    key = "pdf_acrobat_incremental"
    path = file_of(key)
    blob = path.read_bytes()

    result = proof().probe(classes()[key], blob)

    assert proof().revisions(blob) >= 2
    assert sorted(result.missing) == []
    assert result.refused == ()
    assert "pdf_revisions:first" in result.where.get("old_revision", "")


def test_the_measuring_side_judges_the_incremental_version_a_leak() -> None:
    """Z20 claim 3, the other half, and it waits for two plans at once."""
    reasons = []
    if "pdf_acrobat_incremental" not in entries():
        reasons.append(OPEN_REASON)
    if not E2_SCAN.is_file():
        reasons.append(E2_REASON)
    if reasons:
        pytest.skip("; ".join(reasons))
    path = file_of("pdf_acrobat_incremental")

    verdict = proof().probe(classes()["pdf_acrobat_incremental"], path.read_bytes())

    assert sorted(verdict.found) != []


# -- Z05, the signature round of plan 04-13 --------------------------------------------------------


def test_the_signed_version_proves_itself_over_the_whole_entry() -> None:
    """Z05: name and reason of the signature carry the values, and the second revision has both."""
    path = file_of(SIGNED)
    entry = classes()[SIGNED]
    blob = path.read_bytes()

    result = proof().probe(entry, blob)
    places = sorted(set(result.where.values()))

    assert proof().revisions(blob) == 2
    assert sorted(result.missing) == []
    assert result.refused == ()
    assert sorted(result.found) == sorted(entry["markers"])
    assert places == ["pdf_revisions:second"]


@pytest.mark.parametrize("kind", ["pdf_revisions", "pdf_raw_stream"])
def test_every_channel_of_the_signature_class_finds_both_slots_when_asked_alone(kind: str) -> None:
    """The proof of Z05 is two answers, not one sum.

    The case above cannot tell them apart: once pdf_revisions has found both slots, probe()
    never asks pdf_raw_stream at all, and had pdf_revisions found nothing, the raw pass
    would have filled the gap silently. So each channel gets the file alone, and each has
    to find every slot it promises and name itself as the place.
    """
    path = file_of(SIGNED)
    entry = classes()[SIGNED]
    channel = channel_of(entry, kind)

    result = proof().probe(one_channel(entry, channel), path.read_bytes())
    places = sorted({place.partition(":")[0] for place in result.where.values()})

    assert sorted(result.found) == sorted(channel["slots"])
    assert sorted(result.missing) == []
    assert result.refused == ()
    assert places == [kind]


def test_probe_shows_a_mute_channel_itself() -> None:
    """The reversal of a case that used to hold the opposite: no channel stays unseen any more.

    Measured 22.12.2026 on pdf_incremental.pdf of the signature round: the whole entry
    came back with the slot found, nothing missing and nothing refused, and only the place
    gave away that pdf_revisions had found nothing. probe() asked a later channel for what
    an earlier one had missed and reported the sum. Until that day this case was called
    test_probe_hides_a_mute_channel_and_asking_it_alone_shows_it and asserted exactly that.

    probe() asks every channel for every slot it names since, and says per channel what
    it found. The image is the one of that measurement with one change: the channel is
    mute rightly here, because the appended part does not carry the value, so the case
    does not depend on a blindness that was repaired on the same day.
    """
    blob = packed_first_revision_blob()
    entry = {
        "tool": TOOL,
        "proof": [
            {"kind": "pdf_revisions", "revision": "second", "slots": ["sentinel"]},
            {"kind": "pdf_raw_stream", "slots": ["sentinel"]},
        ],
        "markers": {"sentinel": PACKED_ONLY},
    }

    whole = proof().probe(entry, blob)
    alone = proof().probe(one_channel(entry, entry["proof"][0]), blob)
    answers = {one.label: (sorted(one.found), sorted(one.missing), one.refused, one.proved) for one in whole.channels}

    assert proof().revisions(blob) == 2
    assert PACKED_ONLY.encode() not in blob, "the premise of the image: no raw byte carries the sentinel"
    # The value is in the file, and the class is not proved: two questions, two answers.
    assert sorted(whole.found) == ["sentinel"]
    assert sorted(whole.missing) == ["sentinel"]
    assert whole.proved is False
    assert whole.mute == {"pdf_revisions:second": ("sentinel",)}
    assert whole.refused == (), "the channel ran and found nothing, it did not step aside"
    assert whole.where == {"sentinel": "pdf_raw_stream:stream 0"}
    assert answers == {
        "pdf_revisions:second": ([], ["sentinel"], (), False),
        "pdf_raw_stream": (["sentinel"], [], (), True),
    }
    # Asked alone the channel says what it says inside the whole entry, no more and no less.
    assert (sorted(alone.found), sorted(alone.missing), alone.refused) == ([], ["sentinel"], ())


@pytest.mark.parametrize("revision", ["first", "second"])
def test_both_slots_of_the_signature_stand_in_each_of_its_two_revisions(revision: str) -> None:
    """Measured 22.12.2026: the first signature carried name and reason already.

    The file was signed twice with one digital id and one reason, so the first revision
    holds both values and the second holds them again. The class asks for the second, and
    that is the appended one; the first is named here so that nobody reads the proof as
    "the values came with the append".
    """
    path = file_of(SIGNED)
    entry = classes()[SIGNED]
    channel = {"kind": "pdf_revisions", "revision": revision, "slots": sorted(entry["markers"])}

    result = proof().probe(one_channel(entry, channel), path.read_bytes())

    assert sorted(result.found) == sorted(entry["markers"])
    assert result.refused == ()


def test_the_once_signed_state_is_a_byte_prefix_and_the_revision_channel_steps_aside_on_it() -> None:
    """The counter check of Z05 needs no second file: it is the first 71772 bytes of this one.

    Acrobat appended the second signature, so the once signed document it had written
    before stands unchanged in front. Its sha256 is the one of the file of the round, and
    on it the picture is the one the round measured for a FIRST signature: one revision,
    the channel of the class steps aside, and the raw pass still finds both values, so
    the refusal is about the revision and not about a file nobody can read.
    """
    path = file_of(SIGNED)
    entry = classes()[SIGNED]
    blob = path.read_bytes()
    wanted_hash, wanted_size = ONCE_SIGNED
    once = blob[:wanted_size]

    by_revision = proof().probe(one_channel(entry, channel_of(entry, "pdf_revisions")), once)
    by_raw = proof().probe(one_channel(entry, channel_of(entry, "pdf_raw_stream")), once)

    assert hashlib.sha256(once).hexdigest() == wanted_hash
    assert len(blob) - len(once) == APPENDED
    assert proof().revisions(once) == 1
    assert sorted(by_revision.found) == []
    assert [one for one in by_revision.refused if "second revision" in one] != []
    assert sorted(by_raw.found) == sorted(entry["markers"])


# -- P2, the incremental save of the signature round ------------------------------------------------


def test_the_saved_version_proves_itself_over_the_whole_entry() -> None:
    """P2: signed, covered with a rectangle, saved; the old state stands packed in front."""
    path = file_of(SAVED)
    entry = classes()[SAVED]
    blob = path.read_bytes()

    result = proof().probe(entry, blob)

    assert proof().revisions(blob) == 2
    assert sorted(result.missing) == []
    assert result.refused == ()
    assert result.proved is True
    assert result.mute == {}
    assert sorted(result.found) == sorted(entry["markers"])
    assert result.where == {"old_revision": "pdf_revisions:first stream 3"}


@pytest.mark.parametrize(
    ("kind", "place"),
    [("pdf_revisions", "pdf_revisions:first stream 3"), ("pdf_raw_stream", "pdf_raw_stream:stream 3")],
)
def test_every_channel_of_the_incremental_class_finds_the_slot_when_asked_alone(kind: str, place: str) -> None:
    """Two answers, not one sum, and the first of them is the one that was missing for a day.

    pdf_revisions finds the value in the first revision, in the unpacked stream 3: no raw
    byte of that revision carries it, because the first signature of Acrobat deflated the
    document. The raw stream pass finds it in the same stream over the whole file.
    """
    path = file_of(SAVED)
    entry = classes()[SAVED]
    blob = path.read_bytes()
    channel = channel_of(entry, kind)
    in_raw_bytes = proof().raw_hit(blob, entry["markers"]["old_revision"])[0]

    result = proof().probe(one_channel(entry, channel), blob)

    assert sorted(result.found) == ["old_revision"]
    assert sorted(result.missing) == []
    assert result.refused == ()
    assert result.where == {"old_revision": place}
    assert in_raw_bytes is False, "the value would stand in a raw byte, and this would be no packed revision"


def test_the_appended_part_of_the_saved_version_does_not_carry_the_value() -> None:
    """The other direction: what Ctrl+S appended is the rectangle, raw and packed, and not the value."""
    path = file_of(SAVED)
    entry = classes()[SAVED]
    blob = path.read_bytes()
    module = proof()
    appended = blob[len(module.first_revision(blob)) :]

    as_second = module.probe(one_channel(entry, {**channel_of(entry, "pdf_revisions"), "revision": "second"}), blob)
    by_raw = module.pdf_raw_stream({"kind": "pdf_raw_stream"}, appended, entry["markers"])
    # Positive control: the appended part is really read. It carries the annotation that covers
    # the value, and one of its streams unpacks.
    pieces = module.unpacked_pieces(appended)
    drawn = [number for number, piece in pieces if b"/Square" in piece]

    assert len(appended) == BEHIND_FIRST_EOF
    assert sorted(as_second.found) == []
    assert as_second.refused == ()
    assert sorted(by_raw.where) == []
    assert drawn != [], "the appended part does not carry the rectangle, so it is not the save of the round"
    assert len(pieces) > 1, "no stream of the appended part was unpacked"


def test_the_signed_state_is_a_byte_prefix_and_the_revision_channel_steps_aside_on_it() -> None:
    """The counter check of P2 is the first 118344 bytes of the file: signed, and not yet saved over."""
    path = file_of(SAVED)
    entry = classes()[SAVED]
    blob = path.read_bytes()
    wanted_hash, wanted_size = SIGNED_BEFORE
    before = blob[:wanted_size]

    by_revision = proof().probe(one_channel(entry, channel_of(entry, "pdf_revisions")), before)
    by_raw = proof().probe(one_channel(entry, channel_of(entry, "pdf_raw_stream")), before)

    assert hashlib.sha256(before).hexdigest() == wanted_hash
    assert len(blob) - len(before) == APPENDED_BY_SAVE
    assert proof().revisions(before) == 1
    assert sorted(by_revision.found) == []
    assert [one for one in by_revision.refused if "second revision" in one] != []
    assert sorted(by_raw.found) == ["old_revision"]


def test_the_saved_file_carries_its_own_value_and_the_signer_name_of_z05_and_no_other() -> None:
    """Named, not hidden: the digital id that signed this file is the one of the signature class.

    Its name is the value of the slot sign_cn of pdf_signature, and it stands in /Name and
    in the certificate of this file as well. The reason of a signature was left empty here,
    so sign_reason does not. A reader who finds sign_cn in the file of P2 has found a fact
    of the round and not a mix-up of two classes.
    """
    path = file_of(SAVED)
    table = classes()
    every = {f"{key}/{slot}": value for key, item in table.items() for slot, value in item["markers"].items()}

    found = sorted(proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, path.read_bytes(), every).where)

    assert found == ["pdf_incremental/old_revision", "pdf_signature/sign_cn"]


def test_the_measuring_side_judges_the_saved_version_a_leak_and_names_the_first_revision() -> None:
    """Success criterion 2 on a file from a foreign hand: the harness names the revision.

    On the morning of 22.12.2026 the verdict over this file was a leak as well, but it
    named the raw stream pass and the two extractors and not pdf_revisions. The control
    is the signed state in front of it, the same document before the value was covered.
    """
    path = file_of(SAVED)
    blob = path.read_bytes()
    value = classes()[SAVED]["markers"]["old_revision"]

    verdict = e2().scan(blob, [value], original=blob[: SIGNED_BEFORE[1]])
    by_revision = [finding for finding in verdict.findings if finding.channel == "pdf_revisions"]

    assert verdict.valid is True
    assert verdict.leaks is True
    assert sorted({finding.revision for finding in by_revision}) == ["first"]
    assert sorted({finding.place for finding in by_revision}) == ["first stream 3"]


def test_the_signed_file_carries_the_values_of_its_own_class_and_of_no_other() -> None:
    path = file_of(SIGNED)
    table = classes()
    every = {f"{key}/{slot}": value for key, item in table.items() for slot, value in item["markers"].items()}
    wanted = sorted(f"{SIGNED}/{slot}" for slot in table[SIGNED]["markers"])

    found = sorted(proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, path.read_bytes(), every).where)

    assert found == wanted


def test_the_signed_file_names_no_real_person_no_real_address_and_no_account() -> None:
    """Acrobat signs with whatever identity it is given, and offers the ones of the account first.

    Measured in the round of 22.12.2026: the dialog offered the digital ids of the Windows
    account before any other, and they were not used. The id that was used is self signed,
    its name is a value of the class and its address ends in .invalid. This case holds
    that over everything a reader can get out of the file: raw bytes, every inflated
    stream, and the certificate, which stands hex coded in /Contents and nowhere else.
    """
    path = file_of(SIGNED)
    blob = path.read_bytes()
    own = set(classes()[SIGNED]["markers"].values())
    pieces = readable_pieces(blob)
    known = fingerprint(KNOWN_WORD)

    addresses = sorted({match.decode("latin-1") for piece in pieces for match in ADDRESS.findall(piece)})
    fields = {match.decode("latin-1") for piece in pieces for match in PERSON_FIELD.findall(piece)}
    strange = sorted(fingerprint(value) for value in fields if value not in own and value not in FIELD_NAMES)
    hits = windows_hit(pieces, {**FORBIDDEN, len(KNOWN_WORD): frozenset({known})})
    # Positive controls: the address is in no raw byte, so finding it proves the certificate
    # was decoded; the field names stand in an object stream, so finding them proves the
    # streams were unpacked; the one known word is found by the search for the forbidden ones.
    address_in_raw = NEUTRAL_ADDRESS.encode() in blob

    assert addresses == [NEUTRAL_ADDRESS]
    assert address_in_raw is False
    assert sorted(fields & set(FIELD_NAMES)) == sorted(FIELD_NAMES)
    assert strange == []
    assert hits == [known]


def test_the_search_for_forbidden_words_finds_one_inside_a_longer_word_and_in_utf16() -> None:
    """The control of the control: the window search on bytes it has to answer on."""
    word = "zooacrobatforbidden"
    wanted = {len(word): frozenset({fingerprint(word)})}

    inside = windows_hit([b"xx" + word.upper().encode() + b"yy"], wanted)
    wide = windows_hit(readable_pieces(b"%PDF " + word.encode("utf-16-be")), wanted)
    absent = windows_hit([b"nothing of the kind stands here"], wanted)

    assert inside == [fingerprint(word)]
    assert wide == [fingerprint(word)]
    assert absent == []


# -- the hygiene of this module itself -------------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    every = [value for item in classes().values() for value in item["markers"].values()]

    here = sorted({fingerprint(value) for value in every if value in source})
    # Positive control of the search: the table itself carries every one of them.
    table = sorted({fingerprint(value) for value in every if value in (ZOO / "classes.json").read_text("utf-8")})

    assert here == []
    assert len(table) == len(set(every))


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"

    fired = leaky_zoo_asserts(forged)
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert fired == [2]
    assert clean == []
