"""The two base files the Acrobat round starts from, and why they are written byte by byte.

Plan 04-15 hands the owner two documents, he does the Acrobat handwork on them,
and the result becomes the frozen files of Z19 and Z20. The recipe used to say
the base could come from Word or LibreOffice. Measured on 22.12.2026 on the
producer machine, it cannot:

    LibreOffice 26.2.4.2, font Carlito       pdf_text_two finds the value, pdf_raw_stream nothing
    LibreOffice 26.2.4.2, font Helvetica     pdf_text_two finds the value, pdf_raw_stream nothing
    ci/zoo/build_acrobat_base.py             both channels find the value

LibreOffice writes the body text as subset glyph numbers (<01020304...>Tj), so a
raw search cannot reach a marker in drawn text whatever font is asked for. The
two Word PDFs already in the tree pass pdf_raw_stream only because their markers
sit in a heading, a destination name and an alt text, which stand literally in
the object area; their drawn text is glyph coded just the same.

Both Acrobat classes name pdf_raw_stream on a value in the drawn text, so the
base has to carry the text readably, and that needs a base-14 font, referenced
and not embedded. A base from PyMuPDF would do it in three lines, and that is
exactly what the owner rejected on 22.12.2026 ("der sorgfaeltige Weg"): PyMuPDF
is the library that redacts later, and the counter check never carries the
pattern of the implementation. Hence raw bytes and no library at all.

**The limit of that, named and not hidden:** a referenced base-14 font is itself
untypical. Real agency exports embed their fonts, which is why a raw search
finds no drawn text in them. Z19 in its current form is therefore only provable
on a file that is unusual in this one respect. That is a finding for phase 5,
not a property of Acrobat.

What this module holds, and it holds it against a file it builds itself in a
temporary folder, never against the tree: both channels answer on the right
file, neither answers on the other one, the search still answers when the value
is gone (no empty result from an empty file), the bytes are reproducible, every
glyph stands inside the text frame, both reading engines give every line back
verbatim with its umlauts, the file carries one revision and no document
information, and every offset of its cross reference table points at its object.

Since the signature round of plan 04-13 (22.12.2026, owner decision D-04-02) the
generator writes three more bases: two without any value for the signature class
Z05 and one with the value of the class P2. They are held differently from the
first two, and more strictly: the files the hand round really started from lie
outside the tree, so their sha256 and their byte count are pinned here, and a
generator that writes one byte differently is red. The input of a frozen file
can then be rebuilt instead of being remembered.

The geometry is measured with pdfminer, not with PyMuPDF: the independence gate
of plan 04-07 forbids pymupdf, fitz and pikepdf in a zoo test module, and that
is the same rule that forbids PyMuPDF as the builder above. The overflow this
test catches was found exactly that way: pypdf read a header line in full while
the glyphs beyond the page edge were not rendered at all.
"""

import hashlib
import importlib.util
import json
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar, LTContainer, LTPage
from pypdf import PdfReader

from tests.conftest import REPO_ROOT
from tests.test_zoo_class_proof import leaky_zoo_asserts, proof
from tests.zoo_markers import classes, fingerprint

THIS_FILE = Path(__file__)
BUILDER = REPO_ROOT / "ci" / "zoo" / "build_acrobat_base.py"
CLASSES_JSON = REPO_ROOT / "ci" / "zoo" / "classes.json"

# The two classes of plan 04-15, the slot each puts into the drawn text, and the page
# count of its base. The second one is long on purpose: measured on 22.12.2026, Acrobat
# rewrites a 6 KB file whole on Ctrl+S (1 revision) and appends to a 347 KB one (2
# revisions, the first being the complete original). Z20 is made of that append, so its
# base has to be above whatever size makes Acrobat choose it.
ROUND = (("pdf_acrobat_sanitize", "marked_text", 2), ("pdf_acrobat_incremental", "old_revision", 122))
BASE_FILES = ("acrobat_base_sanitize.pdf", "acrobat_base_incremental.pdf")
PAGES: dict[str, int] = dict(zip(BASE_FILES, (item[2] for item in ROUND), strict=True))

# The three bases of the signature round of plan 04-13, as the round used them on
# 22.12.2026: sha256, byte count, page count, and the class key whose value the drawn
# text carries (an empty key is a base without any value). The hashes are the ones of
# the files in the working folder of that round, rebuilt and compared byte for byte
# (cmp) on the same day, so this table pins the input of the frozen file of Z05 and
# of the still open P2. A hash names no value, so it may stand here (T-04-04).
SIGNATURE_BASES: dict[str, tuple[str, int, int, str]] = {
    "signatur_basis_klein.pdf": (
        "e8bb9f0434d4fe49c5d5323cf6a4420cd7fe6d5d37dd33c8cf7fcd15188da776",
        3978,
        2,
        "",
    ),
    "signatur_basis_gross.pdf": (
        "c8160b7452174e901b56e54287ca402d71f2ef14e892f33113d3ade8157d0687",
        347803,
        122,
        "",
    ),
    "inkrementell_basis.pdf": (
        "990ef6ba7af1a92a4d22e06e5d3976ba92325b3d5457ae282d9cad303cadada9",
        347809,
        122,
        "pdf_incremental",
    ),
}
PAGES.update({name: pinned[2] for name, pinned in SIGNATURE_BASES.items()})
ALL_FILES = (*BASE_FILES, *SIGNATURE_BASES)

# The page and the text frame of the base document, in PDF points.
PAGE_WIDTH = 595
PAGE_HEIGHT = 842
LEFT = 56
RIGHT = PAGE_WIDTH - 40
# A glyph may reach a hair over its own box without leaving the page; the gate is the
# page edge and not a design rule, so the tolerance stays small and is written down.
SLACK = 1.0

# A sentinel, no marker, so it may stand here in the clear: it proves the search still
# answers on a file the value was taken out of (owner rule, no happy path).
SENTINEL = "ZOOACROBATBASESENTINEL"

# Lines of the document that have to come back from both reading engines unchanged.
# They carry the umlauts, which is the one thing WinAnsiEncoding can get wrong, and
# the last one stands on the second page, so a document that lost a page is red here.
VERBATIM = (
    "Musterbehörde der Freien und Hansestadt",
    "Betreff: Akteneinsicht, Herausgabe in Kopie, Prüfung auf personenbezogene Daten",
    "sichtbaren Flächentext der Seite, nicht in einer Anmerkung und nicht in den",
    "Metadaten. Sie ist der einzige Wert dieses Dokuments, der geschützt gehört.",
    "Mit freundlichen Grüßen",
    "Anlage 1: Übersicht der geprüften Unterlagen",
)


def builder() -> ModuleType:
    """ci/zoo/build_acrobat_base.py as a module, loaded as a file like proof.py."""
    spec = importlib.util.spec_from_file_location("ci_zoo_build_acrobat_base", BUILDER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_into(folder: Path) -> dict[str, bytes]:
    """Run the generator into a folder and give back what it wrote, by file name."""
    code = builder().main(["build_acrobat_base.py", str(folder)])
    assert code == 0, f"the generator refused with code {code}"
    return {path.name: path.read_bytes() for path in sorted(folder.glob("*.pdf"))}


@pytest.fixture
def bases(tmp_path: Path) -> dict[str, bytes]:
    return build_into(tmp_path)


def value_of(key: str, slot: str) -> str:
    return str(classes()[key]["markers"][slot])


def chars(blob: bytes, folder: Path) -> Iterator[tuple[int, LTChar]]:
    """Every rendered glyph of the document with the number of the page it stands on."""
    path = folder / "measured.pdf"
    path.write_bytes(blob)
    for number, page in enumerate(extract_pages(str(path)), start=1):
        assert isinstance(page, LTPage)
        yield from ((number, char) for char in walk(page))


def walk(item: Any) -> Iterator[LTChar]:
    if isinstance(item, LTChar):
        yield item
    elif isinstance(item, LTContainer):
        for child in item:
            yield from walk(child)


def xref_findings(blob: bytes) -> list[str]:
    """Every offset of the cross reference table points at the object it promises."""
    tail = blob.rsplit(b"startxref", 1)
    if len(tail) != 2:
        return ["no startxref in the file"]
    start = int(tail[1].split()[0])
    table = blob[start:]
    if not table.startswith(b"xref"):
        return [f"byte {start} is no xref table but {table[:16]!r}"]
    header = table.split(b"\n")[1].split()
    count = int(header[1])
    lines = table.split(b"\n")[2 : 2 + count]
    findings = []
    for number, line in enumerate(lines):
        offset, _, kind = line.split()[:3]
        if kind == b"f":
            continue
        want = str(number).encode("ascii") + b" 0 obj"
        if not blob[int(offset) :].startswith(want):
            findings.append(
                f"object {number} is promised at {int(offset)}, which holds {blob[int(offset) : int(offset) + 16]!r}"
            )
    return findings


# -- what the generator writes -------------------------------------------------------------


def test_the_generator_writes_exactly_the_base_files_of_both_rounds(bases: dict[str, bytes]) -> None:
    assert sorted(bases) == sorted(ALL_FILES)
    assert len(set(ALL_FILES)) == 5
    for name, blob in bases.items():
        assert blob.startswith(b"%PDF-1.7"), f"{name} is no PDF"
        assert blob.rstrip().endswith(b"%%EOF"), f"{name} does not end with %%EOF"


def test_two_runs_of_the_generator_give_the_same_bytes(tmp_path: Path) -> None:
    """No timestamp and no document id: the base is reproducible, unlike anything Acrobat writes."""
    one, two = tmp_path / "a", tmp_path / "b"
    one.mkdir()
    two.mkdir()

    first = build_into(one)
    second = build_into(two)

    assert sorted(first) == sorted(ALL_FILES)
    assert {name: hashlib.sha256(blob).hexdigest() for name, blob in first.items()} == {
        name: hashlib.sha256(blob).hexdigest() for name, blob in second.items()
    }


def test_the_generator_refuses_to_write_into_the_repository(tmp_path: Path) -> None:
    """The base files are inputs of the hand round, never corpus files (recipe acrobat.md)."""
    inside = builder().main(["build_acrobat_base.py", str(BUILDER.parent)])
    missing = builder().main(["build_acrobat_base.py", str(tmp_path / "nowhere")])
    # Positive control: the same call into a real folder outside the tree is accepted.
    accepted = builder().main(["build_acrobat_base.py", str(tmp_path)])

    assert inside == 2
    assert missing == 2
    assert accepted == 0


# -- the two channels of the two classes ------------------------------------------------------


@pytest.mark.parametrize(("key", "slot", "pages"), ROUND)
def test_every_channel_of_the_class_finds_its_value_in_its_own_base(
    key: str, slot: str, pages: int, bases: dict[str, bytes], tmp_path: Path
) -> None:
    """The raw channel is the one the recipe could not satisfy with LibreOffice."""
    name = dict(zip((item[0] for item in ROUND), BASE_FILES, strict=True))[key]
    entry = classes()[key]

    raw = proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, bases[name], entry["markers"])

    assert sorted(raw.where) == [slot], f"{fingerprint(value_of(key, slot))} is not readable in the stream"
    assert raw.refused == []


def test_the_marked_class_is_also_found_by_the_two_reading_engines(bases: dict[str, bytes]) -> None:
    key, slot = ROUND[0][0], ROUND[0][1]
    entry = classes()[key]

    text = proof().pdf_text_two({"kind": "pdf_text_two"}, bases[BASE_FILES[0]], entry["markers"])

    assert sorted(text.where) == [slot]
    assert "pdfminer+pypdf" in text.where[slot], "one engine alone is no second opinion"


def test_the_revision_channel_steps_aside_on_the_base_of_the_incremental_class(
    bases: dict[str, bytes],
) -> None:
    """One revision now, so a second one later is Acrobat's doing and nothing the base brought."""
    key = ROUND[1][0]
    blob = bases[BASE_FILES[1]]
    spec = {"kind": "pdf_revisions", "revision": "first", "slots": ["old_revision"]}

    result = proof().pdf_revisions(spec, blob, classes()[key]["markers"])

    assert proof().revisions(blob) == 1
    assert sorted(result.where) == []
    assert [one for one in result.refused if "second revision" in one] != []


@pytest.mark.parametrize(("key", "slot", "pages"), ROUND)
def test_no_base_carries_the_marker_of_the_other_class(
    key: str, slot: str, pages: int, bases: dict[str, bytes], tmp_path: Path
) -> None:
    """Each file carries one value, so a hit can never come from the neighbour of the round."""
    other = dict(zip(BASE_FILES, reversed(BASE_FILES), strict=True))[
        dict(zip((item[0] for item in ROUND), BASE_FILES, strict=True))[key]
    ]

    stray = proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, bases[other], classes()[key]["markers"])

    assert sorted(stray.where) == []


def test_the_search_still_answers_when_the_value_is_taken_out(bases: dict[str, bytes]) -> None:
    """An empty result from an empty file is no counter check (owner rule, no happy path)."""
    key, slot = ROUND[0][0], ROUND[0][1]
    value = value_of(key, slot)
    blank = bases[BASE_FILES[0]].replace(value.encode("ascii"), SENTINEL.ljust(len(value), "X").encode("ascii"))

    gone = proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, blank, classes()[key]["markers"])
    answers = proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, blank, {"sentinel": SENTINEL})

    assert len(blank) == len(bases[BASE_FILES[0]]), "the replacement has to keep the byte count"
    assert sorted(gone.where) == []
    assert sorted(answers.where) == ["sentinel"], "the channel went blind instead of finding nothing"


# -- the document itself -------------------------------------------------------------------


@pytest.mark.parametrize("name", ALL_FILES)
def test_the_document_has_its_pages_and_no_document_information(
    name: str, bases: dict[str, bytes], tmp_path: Path
) -> None:
    """The value stands in the drawn text and nowhere else: no Info, no XMP, no annotation."""
    path = tmp_path / name
    reader = PdfReader(str(path))

    assert len(reader.pages) == PAGES[name]
    assert reader.metadata in (None, {}), "a base with document information would carry the value twice"
    assert reader.xmp_metadata is None
    assert b"/Annots" not in bases[name], "an annotation is what Acrobat adds, not what the base brings"


def test_the_base_of_the_incremental_class_is_large_enough_for_acrobat_to_append(
    bases: dict[str, bytes],
) -> None:
    """Measured 22.12.2026, and the reason this base is 122 pages instead of two.

    Acrobat chooses between two kinds of save by file size, not by what changed. At 6136
    bytes Ctrl+S rewrote the file whole and left one revision; at 347130 bytes it
    appended, and the first revision was the complete original document. The run at 6 KB
    was repeated with "Speichern unter optimiert fuer schnelle Webanzeige" turned off and
    came out the same, so that setting is not what decides it.

    The threshold itself is not measured: it lies somewhere between those two sizes, and
    pinning it down would cost a hand round per probe. The floor here is the size that
    was measured to work, which is the honest way to state it.
    """
    builder_source = BUILDER.read_text(encoding="utf-8")

    assert len(bases[BASE_FILES[1]]) >= 300_000, "Acrobat would rewrite this base instead of appending"
    assert len(bases[BASE_FILES[0]]) < 100_000, "the short base stays short: Z19 needs no append"
    assert "347" in builder_source, "the measurement that forced the size is not written down"


@pytest.mark.parametrize("name", BASE_FILES)
def test_no_glyph_of_the_document_stands_outside_the_text_frame(
    name: str, bases: dict[str, bytes], tmp_path: Path
) -> None:
    """A line over the page edge is read by pypdf and not rendered at all: measured 22.12.2026.

    The first header line of the first draft ran to 552 points in a frame of 499, pypdf
    gave it back in full and pdfminer stopped at the edge. Only this gate saw it.
    """
    outside = [
        f"page {number}: {char.get_text()!r} at x {char.x0:.1f} to {char.x1:.1f}"
        for number, char in chars(bases[name], tmp_path)
        if char.x0 < LEFT - SLACK or char.x1 > RIGHT + SLACK or char.y0 < 0 or char.y1 > PAGE_HEIGHT
    ]
    # Positive control: the measurement really walked glyphs and did not come back empty.
    counted = sum(1 for _ in chars(bases[name], tmp_path))

    assert counted > 400, f"only {counted} glyphs were measured, the walk is not reading the pages"
    assert outside == []


@pytest.mark.parametrize("line", VERBATIM)
def test_both_reading_engines_give_every_line_back_with_its_umlauts(
    line: str, bases: dict[str, bytes], tmp_path: Path
) -> None:
    """WinAnsiEncoding is the one place where an umlaut becomes a different character."""
    path = tmp_path / BASE_FILES[0]
    from_pypdf = "\n".join(page.extract_text() for page in PdfReader(str(path)).pages)
    from_pdfminer = "".join(char.get_text() for _, char in chars(bases[BASE_FILES[0]], tmp_path))

    assert line in from_pypdf
    assert line.replace(" ", "") in from_pdfminer.replace(" ", "").replace("\n", "")


@pytest.mark.parametrize("name", ALL_FILES)
def test_every_offset_of_the_cross_reference_table_points_at_its_object(name: str, bases: dict[str, bytes]) -> None:
    """A table written by hand is wrong in silence: a reader repairs it and says nothing."""
    blob = bases[name]

    findings = xref_findings(blob)
    # Positive control: one byte more in front of the body moves every object and the gate fires.
    shifted = xref_findings(blob.replace(b"%PDF-1.7\n", b"%PDF-1.7\n%shift\n", 1))

    assert findings == []
    assert shifted != []


# -- the three bases of the signature round of plan 04-13 ------------------------------------


@pytest.mark.parametrize("name", sorted(SIGNATURE_BASES))
def test_every_base_of_the_signature_round_is_the_file_the_round_started_from(
    name: str, bases: dict[str, bytes]
) -> None:
    """Byte for byte: the hash is the one of the file Acrobat was handed on 22.12.2026."""
    wanted_hash, wanted_size, _, _ = SIGNATURE_BASES[name]
    blob = bases[name]
    # Positive control: the comparison is not deaf, one changed byte gives another hash.
    forged = hashlib.sha256(blob[:-1] + b"X").hexdigest()

    assert len(blob) == wanted_size
    assert hashlib.sha256(blob).hexdigest() == wanted_hash
    assert forged != wanted_hash


@pytest.mark.parametrize("name", sorted(SIGNATURE_BASES))
def test_every_base_of_the_signature_round_carries_its_own_value_or_none_at_all(
    name: str, bases: dict[str, bytes]
) -> None:
    """Z05 keeps its values in the signature, so its two bases carry no marker of the table.

    That is what makes the frozen file of Z05 readable later: every marker found in it
    was put there by the signature and by nothing the base brought along. The third
    base carries the one value of its own class and no other. An empty result is held
    against a search that answers: the neutral text of the two empty bases is found by
    the same channel (owner rule, no happy path).
    """
    own = SIGNATURE_BASES[name][3]
    blob = bases[name]
    every = {f"{key}/{slot}": value for key, item in classes().items() for slot, value in item["markers"].items()}

    found = sorted(proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, blob, every).where)
    canary = blob.count(str(json.loads(CLASSES_JSON.read_text(encoding="utf-8"))["canary"]).encode("ascii"))
    neutral = proof().pdf_raw_stream({"kind": "pdf_raw_stream"}, blob, {"neutral": builder().NEUTRAL})
    # Slot names only: the table is read here and not in the assert, so a failure can
    # never print a value (the rule of leaky_zoo_asserts, held below over this file).
    wanted = [f"{own}/{slot}" for slot in sorted(classes()[own]["markers"])] if own else []

    assert found == wanted
    assert canary == (1 if own else 0)
    assert sorted(neutral.where) == ([] if own else ["neutral"])


@pytest.mark.parametrize("name", sorted(SIGNATURE_BASES))
def test_every_base_of_the_signature_round_has_one_revision_and_no_signature(
    name: str, bases: dict[str, bytes]
) -> None:
    """One revision and no signature now, so both are Acrobat's doing later (T-04-37)."""
    blob = bases[name]

    assert proof().revisions(blob) == 1
    assert b"/Sig" not in blob
    assert b"/ByteRange" not in blob


def test_the_large_bases_of_the_signature_round_are_as_large_as_the_one_of_z20(
    bases: dict[str, bytes],
) -> None:
    """The size question of Z20 was asked again for a signature, on bases of the same size.

    Measured 22.12.2026: the first signature rewrote the small base (3978 bytes) and the
    large one (347803 bytes) alike and left one revision each. Size does not decide
    here; an existing signature does. That answer is only worth something because the
    large base really is of the size at which Acrobat appended for Z20.
    """
    large = [len(bases[name]) for name in ("signatur_basis_gross.pdf", "inkrementell_basis.pdf")]

    assert min(large) >= builder().LARGE_ENOUGH
    assert len(bases["inkrementell_basis.pdf"]) == len(bases[BASE_FILES[1]])
    assert len(bases["signatur_basis_klein.pdf"]) < 100_000


# -- the hygiene of this module itself -------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    every = [value for item in classes().values() for value in item["markers"].values()]

    here = sorted({fingerprint(value) for value in every if value in source})
    # Positive control of the search: the table itself carries every one of them.
    table = sorted({fingerprint(value) for value in every if value in CLASSES_JSON.read_text("utf-8")})

    assert here == []
    assert len(table) == len(set(every))


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"

    fired = leaky_zoo_asserts(forged)
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert fired == [2]
    assert clean == []


def test_the_generator_names_the_measurement_that_forced_it() -> None:
    """The reason for a hand written PDF has to stand in the file, not in a commit message."""
    text = BUILDER.read_text(encoding="utf-8")
    table = json.loads(CLASSES_JSON.read_text(encoding="utf-8"))
    every = [value for entry in table["entries"] for value in entry["markers"].values()]

    missing = [word for word in ("LibreOffice", "pdf_raw_stream", "PyMuPDF", "2026-12-22") if word not in text]
    leaking = sorted({fingerprint(value) for value in every if value in text})

    assert missing == []
    assert leaking == [], "the generator reads the markers and never spells one out"
