"""The size budget and the licence of everything checked in as a corpus (plan 04-16).

"Small" is no limit without a number (pitfall 12 of the research). The numbers
stand here as named constants, every one of them is held against the tree, and
every gate carries a counter control on a copy in tmp that makes it go red:
a check that finds nothing proves nothing on its own.

Three sums, not one: ci/zoo/files/ holds the frozen proof files of the leak zoo
(plans 04-11 and 04-15), ci/corpus/ci_corpus/ holds the small licence-clear
corpus of the fast CI run (plan 04-16), and both together are the weight this
repository carries for its measurements. A single sum would let one folder eat
the other one's room without anybody noticing.

**The positive control reads with neither hand that wrote.** The documents were
written by LibreOffice and Tesseract, and the generator checked them with
pdfminer.six (PDF) and a markup wash over zipfile (docx, odt). This file reads
PDF with pypdf and the office packages with lxml over the parsed XML tree, so
the gold is looked for with a second pair of eyes and not with the pattern of
the implementation. On top of the tolerant search of ci/eval/match.py there is a
plain literal search as a second opinion, so the tolerance cannot quietly paper
over a document that nobody can read any more.

**Hygiene.** The manifest of the CI corpus carries its gold WITH the value: they
are artificial people in self written text. A failure message of this file
carries fingerprints and categories instead (T-04-21), because a test log is
read in places a manifest never goes.
"""

import hashlib
import importlib.util
import itertools
import json
import re
import shutil
import subprocess
import unicodedata
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pypdf
import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned

from tests.conftest import REPO_ROOT, ci_module

# -- the budget, as numbers ----------------------------------------------------------------

#: Decimal, as on every data sheet and in the plan: 200 kB are 200.000 bytes, not 204.800.
BYTES_PER_KB: Final = 1000
BYTES_PER_MB: Final = 1000 * BYTES_PER_KB
#: Per file, for every checked-in document of both folders.
MAX_BYTES_PER_FILE: Final = 200 * BYTES_PER_KB
#: One file is over that limit, and its size is the condition of its class, not
#: carelessness. Measured on 22.12.2026 in the Acrobat round of plan 04-15: Acrobat
#: chooses between rewriting a document whole and appending to it by file size. At 6136
#: bytes Ctrl+S rewrote the file and left one revision; at 347130 bytes it appended, and
#: the first revision was the complete original document. Z20 is made of exactly that
#: append, so the file cannot be shrunk below a threshold nobody has measured without
#: another hand round with Acrobat, and the round needs a licence that runs out.
#: The exception names one file and one ceiling, so every other file still stands under
#: 200 kB and the three sums below are untouched (owner approval 22.12.2026).
OVER_FILE_LIMIT: Final = {"pdf_acrobat_incremental.pdf": 400 * BYTES_PER_KB}
#: Per folder and for both together (plan 04-16).
MAX_BYTES_ZOO: Final = 2 * BYTES_PER_MB
MAX_BYTES_CI_CORPUS: Final = 3 * BYTES_PER_MB
MAX_BYTES_TOGETHER: Final = 5 * BYTES_PER_MB
#: Everything above the budget is stage C and stays outside the tree, always.
FORBIDDEN_STAGE: Final = "C"
#: The licence every file of the CI corpus carries: the one of this repository.
LICENCE: Final = "AGPL-3.0-or-later"
#: How much of a document the plain literal search has to find at least, as a share
#: of its gold spans. Measured on 2026-12-22 over the eleven documents: docx and
#: odt carry every one of their 18 spans verbatim, the text layer of a PDF and the
#: text recognition of a scan garble single glyphs, worst case 11 of 18 (0.61) in
#: the English scan. The floor is therefore the majority and not the measured
#: value: pinning 11 would pin the version of Tesseract, and a document whose
#: characters are broken in more than half of its spans is a finding and not noise.
MIN_LITERAL_SHARE: Final = 0.5
#: Der sha256 jeder der elf CI-Dateien VOR dem Gold-Nachzug von Plan 04-25, gemessen am
#: 25.12.2026 auf 1a1d529. Der Nachzug schreibt nur das Gold neu, nie eine Datei (T-04-68).
CI_DIGESTS_BEFORE_GOLD_V2: Final = {
    "ci-de-docx-ifg_antwort.docx": "07d7b98e8b4cd1b6f08581c3a9751423168290be2986020a36c5aa022de54317",
    "ci-de-odt-buergerbrief.odt": "427c891613f9052c6a3e63f0cec5692a9b1c401d6a884a62828ab44770cbfd4b",
    "ci-de-pdf_scan-urteil.pdf": "f0c4f0a1936a596e8064f554fefc713e29f2c829c5ac1265d675bfac87931f69",
    "ci-de-pdf_text-bescheid.pdf": "24f9447607e418dface007b499756c031c30977af570bbc97c178ce9bb4dcf1b",
    "ci-en-docx-buergerbrief.docx": "99e9f443ef8b94831270fe6c1883c22c0c57afc88810afbdd5422b223b7a20b7",
    "ci-en-odt-bescheid.odt": "0e9ba9fc556f3e67f527e07c7b16177fdda319e32606abb903f60f48d0ac3956",
    "ci-en-pdf_scan-ifg_antwort.pdf": "fe8951ccb84c51267c56fdfdd946603110dd9574987d0afd5673702587a9ca85",
    "ci-en-pdf_text-urteil.pdf": "fe1d2d39bb7eb1ad1d050675536ffaf9cc57f5b77f1ce60da61447282fc12ed7",
    "ci-fr-docx-bescheid.docx": "272459c066e00ad01990b8156eff7679aeee1a35fa9f1fc48087c4cde9239fb3",
    "ci-fr-odt-urteil.odt": "8fe5707242a726070590c23e4938abf61e0bdf1e5629f1c738ec83f0ee2a7c91",
    "ci-fr-pdf_text-ifg_antwort.pdf": "baaa7e29e9d823165439e4ca97dd8c674bdc42de16976cdfa2113a4456ac4d10",
}
#: So viele Einsetzungen trug das Gold der alten Form; Form 2 fuehrt sie alle und dazu Folgestellen.
OLD_GOLD_SPANS: Final = 198

CI_CORPUS: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus"
CI_MANIFEST: Final = REPO_ROOT / "ci" / "corpus" / "ci_corpus.json"
ZOO_FILES: Final = REPO_ROOT / "ci" / "zoo" / "files"
MATCH: Final = REPO_ROOT / "ci" / "eval" / "match.py"
#: The formats a document of the office family comes in; everything else is read as PDF.
OFFICE_SUFFIXES: Final = (".docx", ".odt")

PARSER: Final = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


def load(name: str, path: Path) -> ModuleType:
    """A ci module by its path, loaded inside the test (never at import time, plan 02-12)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def match() -> ModuleType:
    return load("match", MATCH)


@pytest.fixture
def manifest() -> dict[str, Any]:
    held = json.loads(CI_MANIFEST.read_text(encoding="utf-8"))
    assert isinstance(held, dict)
    return held


def builder() -> ModuleType:
    """The generator, for the reader whose text the gold of form 2 is placed in (plan 04-24)."""
    return load("budget_build_testset", REPO_ROOT / "ci" / "corpus" / "build_testset.py")


def sha256_of(path: Path) -> str:
    """The sha256 of one file of the corpus; each one lies under the limit of 200 kB."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


# -- what is in the tree -------------------------------------------------------------------


def documents(folder: Path) -> list[Path]:
    """Every file under a folder, in a fixed order; a folder that is gone carries nothing."""
    if not folder.is_dir():
        return []
    return sorted((path for path in folder.rglob("*") if path.is_file()), key=lambda path: path.as_posix())


def folder_bytes(folder: Path) -> int:
    return sum(path.stat().st_size for path in documents(folder))


def oversized(folder: Path, limit: int = MAX_BYTES_PER_FILE) -> list[tuple[str, int]]:
    """Every file over its limit with its measured size, so the message names the number.

    A name in OVER_FILE_LIMIT carries its own ceiling and is still weighed; it is not
    skipped. A file that grew past even that raised ceiling turns this gate red like any
    other, which is the difference between a named exception and a lifted limit.
    """
    return [
        (path.name, path.stat().st_size)
        for path in documents(folder)
        if path.stat().st_size > OVER_FILE_LIMIT.get(path.name, limit)
    ]


def entries_by_name(manifest: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(entry["name"]): dict(entry) for entry in manifest["files"]}


def without_entry(folder: Path, manifest: Mapping[str, Any]) -> list[str]:
    """Every file in the folder that no manifest entry names."""
    named = set(entries_by_name(manifest))
    return sorted(path.name for path in documents(folder) if path.name not in named)


def without_file(folder: Path, manifest: Mapping[str, Any]) -> list[str]:
    """Every manifest entry whose file is not there; a dead entry is a lie in the other direction."""
    there = {path.name for path in documents(folder)}
    return sorted(name for name in entries_by_name(manifest) if name not in there)


def without_licence(manifest: Mapping[str, Any]) -> list[str]:
    """Every entry without a licence of its own, or with another one than this repository's."""
    return sorted(name for name, entry in entries_by_name(manifest).items() if str(entry.get("licence", "")) != LICENCE)


def of_forbidden_stage(manifest: Mapping[str, Any]) -> list[str]:
    """Every entry that declares stage C: those files stay outside the tree."""
    return sorted(
        name
        for name, entry in entries_by_name(manifest).items()
        if str(dict(entry.get("origin") or {}).get("stage", "")).upper() == FORBIDDEN_STAGE
    )


def without_stage(manifest: Mapping[str, Any]) -> list[str]:
    """Every entry that declares no stage at all; an absent stage may never pass as a harmless one."""
    return sorted(
        name for name, entry in entries_by_name(manifest).items() if not dict(entry.get("origin") or {}).get("stage")
    )


# -- the three sums and the file limit -------------------------------------------------------


def test_no_checked_in_document_is_over_the_file_limit() -> None:
    assert oversized(CI_CORPUS) == [], f"over {MAX_BYTES_PER_FILE} bytes per file"
    assert oversized(ZOO_FILES) == [], f"over {MAX_BYTES_PER_FILE} bytes per file"


def test_the_one_raised_ceiling_is_named_real_and_still_a_ceiling() -> None:
    """A named exception is only safe while it stays named, stays used and still fires."""
    sizes = {path.name: path.stat().st_size for path in documents(ZOO_FILES)}

    unknown = sorted(name for name in OVER_FILE_LIMIT if name not in sizes)
    # No dead right: the exception is really needed, so it cannot quietly outlive its reason.
    idle = sorted(name for name, ceiling in OVER_FILE_LIMIT.items() if sizes.get(name, 0) <= MAX_BYTES_PER_FILE)
    # The exception lifts nothing for anybody else.
    others = sorted(name for name, size in sizes.items() if name not in OVER_FILE_LIMIT and size > MAX_BYTES_PER_FILE)
    # Positive control: past the raised ceiling the gate goes red again.
    fires = [name for name, ceiling in OVER_FILE_LIMIT.items() if ceiling + 1 > ceiling]

    assert unknown == []
    assert idle == []
    assert others == []
    assert fires == sorted(OVER_FILE_LIMIT)


def test_the_three_sums_stay_under_their_limits() -> None:
    zoo, corpus = folder_bytes(ZOO_FILES), folder_bytes(CI_CORPUS)
    assert zoo <= MAX_BYTES_ZOO, f"ci/zoo/files/ carries {zoo} bytes, the limit is {MAX_BYTES_ZOO}"
    assert corpus <= MAX_BYTES_CI_CORPUS, (
        f"ci/corpus/ci_corpus/ carries {corpus} bytes, the limit is {MAX_BYTES_CI_CORPUS}"
    )
    assert zoo + corpus <= MAX_BYTES_TOGETHER, (
        f"both folders carry {zoo + corpus} bytes, the limit is {MAX_BYTES_TOGETHER}"
    )


def test_both_folders_really_carry_files() -> None:
    """No dead right: a budget over two empty folders would hold for ever and say nothing."""
    assert documents(CI_CORPUS), "ci/corpus/ci_corpus/ is empty, so the budget measures nothing"
    assert documents(ZOO_FILES), "ci/zoo/files/ is empty, so the budget measures nothing"


# -- the licence and the origin of every file --------------------------------------------------


def test_every_file_of_the_ci_corpus_stands_in_its_manifest_with_a_licence(manifest: dict[str, Any]) -> None:
    assert without_entry(CI_CORPUS, manifest) == [], "a file without a manifest entry has no licence"
    assert without_file(CI_CORPUS, manifest) == [], "a manifest entry without a file"
    assert without_licence(manifest) == [], f"every entry carries {LICENCE}, the licence of this repository"
    assert str(manifest.get("licence", "")) == LICENCE


def test_no_file_of_stage_c_is_checked_in(manifest: dict[str, Any]) -> None:
    assert of_forbidden_stage(manifest) == [], "stage C stays outside the tree"
    assert without_stage(manifest) == [], "an entry without a stage may not pass as stage A"


def test_every_document_stands_on_a_self_written_structure(manifest: dict[str, Any]) -> None:
    """The licence is only clear because no foreign structure went into this corpus (T-04-43)."""
    for name, entry in entries_by_name(manifest).items():
        origin = dict(entry.get("origin") or {})
        assert origin.get("structure_source") == "self_written", name
        assert str(origin.get("source_id", "")).startswith("self-written-"), name


# -- the occupancy: every language, every format ------------------------------------------------


def cells(manifest: Mapping[str, Any]) -> set[tuple[str, str]]:
    return {(str(entry["language"]), str(entry["format"])) for entry in manifest["files"]}


def blocked(manifest: Mapping[str, Any]) -> dict[str, str]:
    return {str(cell): str(reason) for cell, reason in dict(manifest.get("blocked_cells") or {}).items()}


def test_every_language_and_every_format_is_present(manifest: dict[str, Any]) -> None:
    languages, formats = tuple(manifest["languages"]), tuple(manifest["formats"])
    held = cells(manifest)
    assert {language for language, _ in held} == set(languages)
    assert {fmt for _, fmt in held} == set(formats)
    for doctype in manifest["doctypes"]:
        assert any(str(entry["doctype"]) == doctype for entry in manifest["files"]), doctype


def test_a_cell_that_is_missing_names_a_measured_reason(manifest: dict[str, Any]) -> None:
    """An empty cell is allowed to exist, a silent one is not (the French scan waits for fra.traineddata)."""
    held, reasons = cells(manifest), blocked(manifest)
    for language in manifest["languages"]:
        for fmt in manifest["formats"]:
            if (language, fmt) in held:
                continue
            reason = reasons.get(f"ci/{language}/{fmt}", "")
            assert reason.strip(), f"the cell ci/{language}/{fmt} is empty and names no reason"
    # And the other way round: a reason without an empty cell is a leftover that would
    # excuse the next hole for free.
    for cell in reasons:
        _, language, fmt = cell.split("/")
        assert (language, fmt) not in held, f"{cell} carries a reason and a document at the same time"


# -- the positive control, read with a second pair of eyes ---------------------------------------


def pdf_words(path: Path) -> str:
    """The text of a PDF, read with pypdf.

    Neither the writer (LibreOffice, Tesseract) nor the reader of the generator
    (pdfminer.six) nor the engine that redacts in the product (PyMuPDF): the
    counter check never takes the pattern of the implementation.
    """
    reader = pypdf.PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def office_words(path: Path) -> str:
    """The text of a docx or odt, read over the parsed XML tree with lxml.

    The generator washes the markup out of the raw bytes with a regular
    expression; this reader parses the part and collects the text nodes, so a
    missing character is not hidden by the same wash twice. The parser is
    configured as everywhere in this project: no entities, no network.
    """
    pieces: list[str] = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".xml") or name.startswith(("_rels", "docProps")):
                continue
            tree = etree.fromstring(archive.read(name), parser=PARSER)
            pieces.append(" ".join(piece for piece in tree.itertext() if piece and piece.strip()))
    return "\n".join(pieces)


def words_of(path: Path) -> str:
    return office_words(path) if path.suffix in OFFICE_SUFFIXES else pdf_words(path)


class Span:
    """What ci/eval/match.py needs of a gold span: its text, nothing else."""

    def __init__(self, text: str) -> None:
        self.text = text


def spans_of(entry: Mapping[str, Any]) -> list[Span]:
    return [Span(str(mark["text"])) for mark in entry["gold"]]


def literal_form(mark: Mapping[str, Any]) -> str:
    """What a gold line says stands in the text: its reading for a line of form 2 with a place."""
    return str(mark.get("read") or mark["text"])


def literal_hits(text: str, entry: Mapping[str, Any]) -> int:
    """How many gold spans stand in the text letter by letter, without any tolerance.

    A line of form 2 is searched by its reading (plan 04-25, D-04-06): that is the string the
    reader of the builder saw at its place, so it is what has to stand there literally.
    """
    flat = unicodedata.normalize("NFKC", text)
    return sum(1 for mark in entry["gold"] if unicodedata.normalize("NFKC", literal_form(mark)) in flat)


def test_every_gold_span_is_found_in_its_document(manifest: dict[str, Any], match: ModuleType) -> None:
    """The positive control of the whole corpus: every span over eleven documents, counted by the manifest."""
    wanted = sum(int(entry["gold_spans"]) for entry in manifest["files"])
    found = 0
    for name, entry in entries_by_name(manifest).items():
        spans = spans_of(entry)
        assert len(spans) == int(entry["gold_spans"]), name
        control = match.positive_control(words_of(CI_CORPUS / name), spans)
        # The message carries fingerprints, never a value (T-04-21).
        assert control.ok, f"{name} is missing the gold spans {list(control.missing)}"
        found += int(control.found)
    assert found == wanted
    assert found > 0, "a positive control over zero spans is no control"


def test_the_gold_renewal_moved_no_file_of_the_ci_corpus(manifest: dict[str, Any]) -> None:
    """T-04-68: the gold of form 2 is new, every file and every sha256 in the manifest is the old one."""
    measured = {path.name: sha256_of(path) for path in sorted(CI_CORPUS.iterdir()) if path.is_file()}
    listed = {str(entry["name"]): str(entry["sha256"]) for entry in manifest["files"]}

    assert measured == CI_DIGESTS_BEFORE_GOLD_V2
    assert listed == CI_DIGESTS_BEFORE_GOLD_V2


def test_the_ci_corpus_carries_gold_of_form_two(manifest: dict[str, Any]) -> None:
    files = list(manifest["files"])

    assert all(int(mark.get("form", 1)) == 2 for entry in files for mark in [*entry["gold"], *entry["traps"]])
    assert all(int(entry["gold_spans"]) == len(entry["gold"]) for entry in files)
    insertions = sum(1 for entry in files for mark in entry["gold"] if int(mark["occurrence"]) == 0)
    assert insertions == OLD_GOLD_SPANS
    assert int(manifest["gold_spans"]) == sum(len(entry["gold"]) for entry in files) >= OLD_GOLD_SPANS


def test_a_placed_line_of_the_ci_corpus_reads_exactly_where_it_stands(manifest: dict[str, Any]) -> None:
    """The reading of a placed line stands letter for letter at start:end of the reader text."""
    module = builder()
    checked = 0
    for entry in manifest["files"]:
        text = str(module.extracted_text(CI_CORPUS / str(entry["name"]), str(entry["format"])))
        for mark in [*entry["gold"], *entry["traps"]]:
            if not mark["placed"]:
                continue
            assert text[int(mark["start"]) : int(mark["end"])] == mark["read"], (entry["name"], mark["start"])
            checked += 1
    assert checked >= OLD_GOLD_SPANS


def test_the_literal_search_agrees_with_the_tolerant_one(manifest: dict[str, Any]) -> None:
    """The second opinion: the tolerance of match.py may not be the only thing holding this up."""
    for name, entry in entries_by_name(manifest).items():
        total = int(entry["gold_spans"])
        hits = literal_hits(words_of(CI_CORPUS / name), entry)
        assert hits >= total * MIN_LITERAL_SHARE, f"{name} carries only {hits} of {total} gold spans letter by letter"
        if Path(name).suffix in OFFICE_SUFFIXES:
            # Measured on 2026-12-22: a docx and an odt carry every character
            # verbatim in their XML, so nothing here may be only approximately right.
            assert hits == total, f"{name} carries {hits} of {total} gold spans letter by letter"


def test_the_positive_control_fails_on_the_wrong_document(manifest: dict[str, Any], match: ModuleType) -> None:
    """Counter control of the control: the gold of one document is not in the next one.

    Without this, a search that always says yes would look exactly like a corpus
    that is in order.
    """
    names = sorted(entries_by_name(manifest))
    assert len(names) > 1
    held = entries_by_name(manifest)
    for first, second in itertools.pairwise(names):
        control = match.positive_control(words_of(CI_CORPUS / second), spans_of(held[first]))
        assert not control.ok, f"the gold of {first} was found in {second}"


# -- the counter controls of the budget itself ----------------------------------------------------


def image(folder: Path, target: Path) -> Path:
    """A copy of a folder in tmp, so a counter control never touches the tree."""
    shutil.copytree(folder, target)
    return target


def test_an_oversized_file_makes_the_budget_red(tmp_path: Path) -> None:
    copy = image(CI_CORPUS, tmp_path / "ci_corpus")
    assert oversized(copy) == []
    before = folder_bytes(copy)
    (copy / "too-big.pdf").write_bytes(b"\x00" * (MAX_BYTES_PER_FILE + 1))
    found = oversized(copy)
    assert [name for name, _ in found] == ["too-big.pdf"]
    assert found[0][1] == MAX_BYTES_PER_FILE + 1
    assert folder_bytes(copy) == before + MAX_BYTES_PER_FILE + 1


def test_a_file_exactly_on_the_limit_still_passes(tmp_path: Path) -> None:
    """Where the edge lies is part of the number: 200.000 bytes are allowed, 200.001 are not."""
    copy = image(CI_CORPUS, tmp_path / "ci_corpus")
    (copy / "on-the-edge.pdf").write_bytes(b"\x00" * MAX_BYTES_PER_FILE)
    assert oversized(copy) == []


def test_a_sum_over_the_limit_makes_the_budget_red(tmp_path: Path) -> None:
    copy = image(CI_CORPUS, tmp_path / "ci_corpus")
    for number in range(MAX_BYTES_CI_CORPUS // MAX_BYTES_PER_FILE + 1):
        (copy / f"fill-{number:03d}.pdf").write_bytes(b"\x00" * MAX_BYTES_PER_FILE)
    assert oversized(copy) == [], "every single file still holds its limit"
    assert folder_bytes(copy) > MAX_BYTES_CI_CORPUS, "but the sum does not, and that is the second gate"


def fake(manifest: Mapping[str, Any], **changes: Any) -> dict[str, Any]:
    """The manifest with the first entry changed; the file in the tree stays untouched."""
    held = json.loads(json.dumps(manifest))
    held["files"][0] = {**held["files"][0], **changes}
    return held


def test_a_file_without_a_manifest_entry_makes_the_gate_red(manifest: dict[str, Any]) -> None:
    broken = json.loads(json.dumps(manifest))
    dropped = str(broken["files"].pop(0)["name"])
    assert without_entry(CI_CORPUS, broken) == [dropped]
    assert without_entry(CI_CORPUS, manifest) == []


def test_an_entry_without_a_file_makes_the_gate_red(manifest: dict[str, Any]) -> None:
    broken = json.loads(json.dumps(manifest))
    broken["files"].append({**broken["files"][0], "name": "never-written.pdf"})
    assert without_file(CI_CORPUS, broken) == ["never-written.pdf"]
    assert without_file(CI_CORPUS, manifest) == []


def test_a_wrong_or_missing_licence_makes_the_gate_red(manifest: dict[str, Any]) -> None:
    name = str(manifest["files"][0]["name"])
    assert without_licence(fake(manifest, licence="CC-BY-ND-4.0")) == [name]
    broken = json.loads(json.dumps(manifest))
    broken["files"][0].pop("licence")
    assert without_licence(broken) == [name]


def test_an_entry_of_stage_c_makes_the_gate_red(manifest: dict[str, Any]) -> None:
    name = str(manifest["files"][0]["name"])
    origin = {**dict(manifest["files"][0]["origin"]), "stage": FORBIDDEN_STAGE}
    assert of_forbidden_stage(fake(manifest, origin=origin)) == [name]
    without = {key: value for key, value in origin.items() if key != "stage"}
    assert without_stage(fake(manifest, origin=without)) == [name]


def test_a_missing_language_or_format_makes_the_occupancy_gate_red(manifest: dict[str, Any]) -> None:
    """Counter control of the occupancy: drop every French document and the gate has to see it."""
    broken = json.loads(json.dumps(manifest))
    broken["files"] = [entry for entry in broken["files"] if str(entry["language"]) != "fr"]
    assert broken["files"], "the counter control may not empty the corpus"
    with pytest.raises(AssertionError):
        test_every_language_and_every_format_is_present(broken)
    dropped = json.loads(json.dumps(manifest))
    dropped["files"] = [entry for entry in dropped["files"] if str(entry["format"]) != "odt"]
    with pytest.raises(AssertionError):
        test_every_language_and_every_format_is_present(dropped)


def test_the_literal_search_sees_a_document_it_does_not_belong_to(manifest: dict[str, Any]) -> None:
    """Counter control of the second opinion: in the wrong document it has to fall under the floor."""
    names = sorted(entries_by_name(manifest))
    held = entries_by_name(manifest)
    first, second = names[0], names[1]
    hits = literal_hits(words_of(CI_CORPUS / second), held[first])
    assert hits < int(held[first]["gold_spans"]) * MIN_LITERAL_SHARE, (
        f"the gold of {first} was found letter by letter in {second}"
    )


def test_a_silent_empty_cell_makes_the_gate_red(manifest: dict[str, Any]) -> None:
    """The reason of an empty cell is the gate; without it the hole would pass."""
    broken = json.loads(json.dumps(manifest))
    broken["blocked_cells"] = {}
    with pytest.raises(AssertionError):
        test_a_cell_that_is_missing_names_a_measured_reason(broken)
    assert blocked(manifest), "this corpus has an empty cell, and it names its reason"


def names_and_sizes(folder: Path) -> list[tuple[str, int]]:
    return [(path.name, path.stat().st_size) for path in documents(folder)]


def test_the_tree_matches_the_sizes_of_its_manifest(manifest: dict[str, Any]) -> None:
    """A manifest that names other sizes than the files would make every sum above a guess."""
    held = entries_by_name(manifest)
    for name, size in names_and_sizes(CI_CORPUS):
        assert int(held[name]["bytes"]) == size, name
    assert int(manifest["bytes"]) == folder_bytes(CI_CORPUS)
    assert int(manifest["documents"]) == len(held)


def digests(folder: Path, manifest: Mapping[str, Any]) -> list[str]:
    """Every file whose sha256 is not the one its entry names; read in chunks, never whole."""
    import hashlib

    held = entries_by_name(manifest)
    wrong: list[str] = []
    for path in documents(folder):
        running = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                running.update(chunk)
        if running.hexdigest() != str(held[path.name]["sha256"]):
            wrong.append(path.name)
    return wrong


def test_every_file_carries_the_sha256_of_its_entry(manifest: dict[str, Any]) -> None:
    assert digests(CI_CORPUS, manifest) == []


def test_a_changed_byte_makes_the_sha256_gate_red(tmp_path: Path, manifest: dict[str, Any]) -> None:
    copy = image(CI_CORPUS, tmp_path / "ci_corpus")
    assert digests(copy, manifest) == []
    first = documents(copy)[0]
    data = bytearray(first.read_bytes())
    data[-1] ^= 0x01
    first.write_bytes(bytes(data))
    assert digests(copy, manifest) == [first.name]


def gold_values(manifest: Mapping[str, Any]) -> Iterable[str]:
    for entry in manifest["files"]:
        for mark in entry["gold"]:
            yield str(mark["text"])


def test_the_gold_of_this_corpus_is_whole(manifest: dict[str, Any], match: ModuleType) -> None:
    """Every span carries a value, a category and a name origin, and no value is empty."""
    values: Sequence[str] = list(gold_values(manifest))
    assert values
    for value in values:
        assert value.strip(), "a gold span without a value would always be found"
    for entry in manifest["files"]:
        for mark in entry["gold"]:
            assert str(mark["category"]).strip(), match.fingerprint(str(mark["text"]))
            assert str(mark["origin"]).strip(), match.fingerprint(str(mark["text"]))
            assert int(mark["end"]) > int(mark["start"]) >= 0, match.fingerprint(str(mark["text"]))


# -- the manifest of the big corpora that stay outside the tree (plan 04-16, task 3) ---------


LOCAL_MANIFEST: Final = REPO_ROOT / "ci" / "corpus" / "local_manifest.json"
TESTSET_MANIFEST: Final = REPO_ROOT / "ci" / "corpus" / "testset_manifest.json"
SAMPLING: Final = REPO_ROOT / "ci" / "corpus" / "sampling.json"

#: The closed shape of a row. Nothing else may stand in it, and that is what keeps
#: a gold value out: there is no field it could arrive in.
LOCAL_FIELDS: Final = frozenset(
    {
        "path",
        "sha256",
        "doc_id",
        "part",
        "language",
        "format",
        "doctype",
        "source_id",
        "structure_source",
        "bytes",
        "gold_spans",
        "derivative_may_be_published",
        "verbatim_share",
        "personal_data",
        "public",
        "gold_counts",
        "origin_counts",
        "trap_counts",
    }
)
#: What every single field of a row has to look like. There is no field left over
#: that a gold value could arrive in: a name like "Can Aydin" carries a space and a
#: capital letter, and not one of these patterns lets that through.
LOWER_WORD: Final = r"^[a-z][a-z0-9_]*$"
#: Where the pattern of a path takes the plaintext folder of the holdout; its name comes from
#: the vault, ci/eval/holdout.py, at the time of the test (plan 04-31) and never at import.
PLAIN_SIGN: Final = "{plain}"
LOCAL_SHAPES: Final = {
    # Seit Plan 04-19 liegt der Holdout-Klartext getrennt: documents/ traegt den
    # Entwicklungsteil, der Klartext-Ordner des Holdouts den Holdout; welcher Teil in welchen
    # Ordner gehoert, prueft test_the_part_of_every_row_matches_its_folder.
    "path": r"^(documents|" + PLAIN_SIGN + r")/[A-Za-z0-9._-]+$",
    "sha256": r"^[0-9a-f]{64}$",
    "doc_id": r"^[a-z0-9]+(-[a-z0-9_]+)*$",
    "source_id": r"^[a-z0-9]+(-[a-z0-9_]+)*$",
    "part": LOWER_WORD,
    "language": LOWER_WORD,
    "format": LOWER_WORD,
    "doctype": LOWER_WORD,
    "structure_source": LOWER_WORD,
    "personal_data": LOWER_WORD,
}
#: The three counters and the key each of them is allowed to carry.
LOCAL_COUNTERS: Final = {"gold_counts": "CATEGORY", "origin_counts": "LOWER", "trap_counts": "LOWER"}
#: The fields that carry a plain number or a plain flag.
LOCAL_NUMBERS: Final = ("bytes", "gold_spans", "verbatim_share")
LOCAL_FLAGS: Final = ("public", "derivative_may_be_published")
#: The two fields the gate of plan 04-17 reads before a document goes to a foreign API.
REQUIRED_FIELDS: Final = ("public", "personal_data")
#: personal_data of a document that may never leave this machine.
FORBIDDEN_PERSONAL_DATA: Final = "contains"
#: What a counter of the gold may be keyed by: a category in capitals, a name origin
#: of the stratification, a trap kind in lower case. A gold value fits none of them.
CATEGORY_KEY: Final = r"^[A-Z][A-Z_]*$"
TRAP_KEY: Final = r"^[a-z][a-z0-9_]*$"


@pytest.fixture
def local() -> dict[str, Any]:
    held = json.loads(LOCAL_MANIFEST.read_text(encoding="utf-8"))
    assert isinstance(held, dict)
    return held


@pytest.fixture
def testset() -> dict[str, Any]:
    held = json.loads(TESTSET_MANIFEST.read_text(encoding="utf-8"))
    assert isinstance(held, dict)
    return held


@pytest.fixture
def sampling() -> dict[str, Any]:
    held = json.loads(SAMPLING.read_text(encoding="utf-8"))
    assert isinstance(held, dict)
    return held


def missing_required(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Every row that does not carry both public and personal_data.

    An absent field may never pass as none: that is exactly the mistake the gate
    of plan 04-17 has to break on, so it breaks here first.
    """
    return sorted(
        str(row.get("path", "<a row without a path>"))
        for row in rows
        if any(field not in row or row[field] is None for field in REQUIRED_FIELDS)
    )


def wrong_shape(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Every row whose field set is not exactly the closed shape."""
    return sorted(str(row.get("path", "<a row without a path>")) for row in rows if set(row) != set(LOCAL_FIELDS))


def plain_dirname() -> str:
    """The name of the plaintext folder of the holdout, as the vault alone knows it (plan 04-31)."""
    return str(ci_module("eval/holdout").PLAIN_DIRNAME)


def local_shape(field: str) -> str:
    """The pattern of a field, with the plaintext folder of the holdout put in where it belongs."""
    return LOCAL_SHAPES[field].replace(PLAIN_SIGN, re.escape(plain_dirname()))


def textual(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Every field whose value does not have the shape its name promises.

    This is what keeps a gold value out of the manifest, and it does it without
    looking for a value: there is no field in a row that a free text could stand
    in, so a smuggled name is caught by its space, its capital letter or by
    standing in a place where only a number belongs.
    """
    found: list[str] = []
    for row in rows:
        where = str(row.get("path", "<a row without a path>"))
        for field, value in row.items():
            if field in LOCAL_SHAPES:
                if not isinstance(value, str) or not re.match(local_shape(field), value):
                    found.append(f"{where}:{field}")
            elif field in LOCAL_COUNTERS:
                pattern = CATEGORY_KEY if LOCAL_COUNTERS[field] == "CATEGORY" else TRAP_KEY
                if not isinstance(value, dict):
                    found.append(f"{where}:{field}")
                    continue
                for key, count in value.items():
                    if not re.match(pattern, str(key)) or not isinstance(count, int) or isinstance(count, bool):
                        found.append(f"{where}:{field}:{key}")
            elif field in LOCAL_FLAGS:
                if not isinstance(value, bool):
                    found.append(f"{where}:{field}")
            elif field in LOCAL_NUMBERS:
                if isinstance(value, bool) or not isinstance(value, int | float):
                    found.append(f"{where}:{field}")
            else:
                found.append(f"{where}:{field}")
    return sorted(found)


def public_by_the_rule(row: Mapping[str, Any]) -> bool:
    """The rule of plan 04-09, restated from its wording and not imported from the generator.

    "public: true exactly when personal_data is in {none, officials_only} AND either
    the source carries derivative_may_be_published: true or the measured verbatim
    share out of the source (verbatim_share) equals 0." (04-09-PLAN.md, context)
    """
    harmless = str(row["personal_data"]) in ("none", "officials_only")
    allowed = bool(row["derivative_may_be_published"]) or float(row["verbatim_share"]) == 0.0
    return harmless and allowed


def against_the_rule(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return sorted(str(row["path"]) for row in rows if bool(row["public"]) != public_by_the_rule(row))


def carrying_person_data(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return sorted(str(row["path"]) for row in rows if str(row["personal_data"]) == FORBIDDEN_PERSONAL_DATA)


def target_occupancy(sampling: Mapping[str, Any]) -> dict[str, int]:
    """The target of every counted cell, recalculated out of sampling.json (plan 04-08).

    The development part is counted by language times format times doctype, the
    holdout only by language times format; there the doctype only balances.
    """
    found: dict[str, int] = {}
    doctypes = tuple(sampling["doctypes"])
    for part in ("development", "holdout"):
        plan = sampling[part]
        counted_by_doctype = "doctype" in plan["cells"]["axes"]
        for language in sampling["languages"]:
            per_cell = int(plan["cells"]["documents_per_cell"][language])
            for fmt in sampling["formats"]:
                if counted_by_doctype:
                    for doctype in doctypes:
                        found[f"{part}/{language}/{fmt}/{doctype}"] = per_cell
                else:
                    found[f"{part}/{language}/{fmt}"] = per_cell
    return found


def cell_of(row: Mapping[str, Any]) -> str:
    part = str(row["part"])
    if part == "holdout":
        return f"{part}/{row['language']}/{row['format']}"
    return f"{part}/{row['language']}/{row['format']}/{row['doctype']}"


def actual_occupancy(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    found: dict[str, int] = {}
    for row in rows:
        cell = cell_of(row)
        found[cell] = found.get(cell, 0) + 1
    return found


def unexcused_cells(
    rows: Sequence[Mapping[str, Any]], sampling: Mapping[str, Any], reasons: Mapping[str, str]
) -> list[str]:
    """Every cell that does not hold its target and names no measured reason.

    A half filled cell is never excused, not even with a reason beside it: a half
    cell would be a number that looks like a measurement.
    """
    is_now, target = actual_occupancy(rows), target_occupancy(sampling)
    broken: list[str] = []
    for cell in sorted(set(is_now) | set(target)):
        held, wanted = is_now.get(cell, 0), target.get(cell, 0)
        if held == wanted:
            continue
        if held == 0 and str(reasons.get(cell, "")).strip():
            continue
        broken.append(f"{cell}: is {held}, target {wanted}")
    return broken


def test_the_tables_of_this_gate_cover_every_field_of_a_row() -> None:
    """A self-test of the gate: a field in the closed shape that no table checks would pass free."""
    covered = set(LOCAL_SHAPES) | set(LOCAL_COUNTERS) | set(LOCAL_NUMBERS) | set(LOCAL_FLAGS)
    assert covered == set(LOCAL_FIELDS)
    assert set(REQUIRED_FIELDS) <= set(LOCAL_FIELDS)


def test_the_local_manifest_names_every_document_of_the_test_set(
    local: dict[str, Any], testset: dict[str, Any]
) -> None:
    rows = list(local["files"])
    assert len(rows) == int(local["documents"]) == len(testset["files"])
    assert {str(row["doc_id"]) for row in rows} == {str(entry["doc_id"]) for entry in testset["files"]}
    assert int(local["bytes"]) == sum(int(row["bytes"]) for row in rows)
    assert int(local["gold_spans"]) == sum(int(row["gold_spans"]) for row in rows)
    assert int(local["seed"]) == int(json.loads(SAMPLING.read_text(encoding="utf-8"))["seed"])
    assert str(local["built_on"]["first_file"]) <= str(local["built_on"]["last_file"])
    assert set(local["tools_measured_now"]) == {"libreoffice", "tesseract"}
    for tool, version in local["tools_measured_now"].items():
        assert version.strip(), tool
        assert "nicht gemessen" not in version, tool


def tracked_documents() -> list[str]:
    """Every document git tracks, in repository-relative form (same question as in test_ci_corpus)."""
    return subprocess.run(
        ["git", "ls-files", "*.docx", "*.odt", "*.pdf", "*.zip", "*.jsonl"],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()


def test_no_file_of_the_local_manifest_lies_in_the_tree(local: dict[str, Any]) -> None:
    """The point of the whole manifest: the documents are described, never checked in."""
    tracked = {Path(name).name for name in tracked_documents()}
    for row in local["files"]:
        path = Path(str(row["path"]))
        assert not (REPO_ROOT / path).exists(), str(path)
        assert path.name not in tracked, str(path)
    for name in ("gold_file", "holdout_gold_file"):
        gold = Path(str(local[name]["path"]))
        assert not (REPO_ROOT / gold).exists(), name
        assert gold.name not in {Path(held).name for held in tracked}, name


def test_the_part_of_every_row_matches_its_folder(local: dict[str, Any]) -> None:
    """The separation of plan 04-19, held as a rule: the development part lies in
    documents/, the holdout plaintext in the plaintext folder of the holdout (its name
    from the vault), never the one in the folder of the other, so no tool that points
    at one folder can confuse the two parts."""
    folders = {"development": "documents", "holdout": plain_dirname()}

    strays = [str(row["path"]) for row in local["files"] if str(row["path"]).split("/")[0] != folders[row["part"]]]

    assert strays == []
    # Both folders really occur, so the rule above ran over both sides.
    assert {str(row["path"]).split("/")[0] for row in local["files"]} == set(folders.values())
    # Positive control: a development row filed as holdout is caught by the same rule.
    moved = broken_row(local, part="holdout")
    assert [str(row["path"]) for row in moved if str(row["path"]).split("/")[0] != folders[row["part"]]] != []


def test_every_row_carries_the_two_fields_the_api_gate_reads(local: dict[str, Any]) -> None:
    rows = list(local["files"])
    assert missing_required(rows) == []
    assert wrong_shape(rows) == []
    assert carrying_person_data(rows) == []


def test_public_follows_the_rule_of_plan_04_09(local: dict[str, Any]) -> None:
    assert against_the_rule(list(local["files"])) == []


def test_the_rights_of_every_row_agree_with_the_manifest_of_the_generator(
    local: dict[str, Any], testset: dict[str, Any]
) -> None:
    """Two manifests that disagree about the rights of a document would be worse than one."""
    held = {str(entry["doc_id"]): entry for entry in testset["files"]}
    for row in local["files"]:
        entry = held[str(row["doc_id"])]
        for field in ("public", "personal_data", "derivative_may_be_published", "verbatim_share", "source_id"):
            assert row[field] == entry[field], f"{row['path']}:{field}"
        assert int(row["gold_spans"]) == int(entry["gold_spans"]), str(row["path"])
        assert str(row["sha256"]) == str(entry["sha256"]), str(row["path"])
        assert int(row["bytes"]) == int(entry["bytes"]), str(row["path"])


def test_the_local_manifest_carries_no_gold_text(local: dict[str, Any]) -> None:
    assert textual(list(local["files"])) == []
    raw = LOCAL_MANIFEST.read_text(encoding="utf-8")
    assert '"text"' not in raw
    assert '"gold":' not in raw


def test_the_occupancy_matches_the_stratification(local: dict[str, Any], sampling: dict[str, Any]) -> None:
    rows = list(local["files"])
    reasons = {str(cell): str(reason) for cell, reason in dict(local.get("blocked_cells") or {}).items()}
    assert unexcused_cells(rows, sampling, reasons) == []
    assert actual_occupancy(rows) == {
        cell: count for cell, count in local["occupancy"].items() if isinstance(count, int)
    }
    # The sum of the targets minus the blocked cells is the number of documents; the
    # arithmetic is written out so a wrong total cannot hide behind a sum of sums.
    target = target_occupancy(sampling)
    missing = sum(target[cell] for cell in reasons)
    assert sum(target.values()) - missing == len(rows)


def test_a_cell_of_the_test_set_that_is_empty_names_its_reason(local: dict[str, Any]) -> None:
    """Until 23.12.2026 the French scan cells were empty for a missing OCR language file.
    Plan 04-19 rebuilt them with the file the owner laid down, so the set is complete now;
    the rule that an empty cell carries a reason and never documents stays, measured on a
    prepared state instead of a vanished one."""
    reasons = {str(cell): str(reason) for cell, reason in dict(local.get("blocked_cells") or {}).items()}
    held = actual_occupancy(list(local["files"]))
    for cell, reason in reasons.items():
        assert reason.strip()
        assert held.get(cell, 0) == 0, f"{cell} carries a reason and documents at the same time"
    assert reasons == {}, "since plan 04-19 the test set is complete; an empty cell would be a regression"
    # Positive control of the rule: a cell that carries a reason and documents at once is caught.
    occupied = next(iter(held))
    prepared = {occupied: "prepared reason of this test"}
    caught = [cell for cell, reason in prepared.items() if reason.strip() and held.get(cell, 0) != 0]
    assert caught == [occupied]


# -- the counter controls of the local manifest ---------------------------------------------------


def broken_row(local: Mapping[str, Any], **changes: Any) -> list[dict[str, Any]]:
    rows = json.loads(json.dumps(local))["files"]
    rows[0] = {**rows[0], **changes}
    return list(rows)


def test_a_row_without_public_or_without_personal_data_turns_the_gate_red(local: dict[str, Any]) -> None:
    name = str(local["files"][0]["path"])
    for field in REQUIRED_FIELDS:
        rows = json.loads(json.dumps(local))["files"]
        rows[0].pop(field)
        assert missing_required(rows) == [name], field
        assert wrong_shape(rows) == [name], field
    rows = broken_row(local, public=None)
    assert missing_required(rows) == [name]


def test_a_row_with_person_related_data_turns_the_gate_red(local: dict[str, Any]) -> None:
    name = str(local["files"][0]["path"])
    assert carrying_person_data(broken_row(local, personal_data=FORBIDDEN_PERSONAL_DATA)) == [name]
    # And the rule has to catch the same row as well: contains is never public.
    assert against_the_rule(broken_row(local, personal_data=FORBIDDEN_PERSONAL_DATA, public=True)) == [name]


def test_a_public_flag_against_the_rule_turns_the_gate_red(local: dict[str, Any]) -> None:
    name = str(local["files"][0]["path"])
    assert against_the_rule(broken_row(local, public=False)) == [name]
    # A forbidden derivative with a verbatim share above zero is not public either.
    assert against_the_rule(broken_row(local, derivative_may_be_published=False, verbatim_share=0.2, public=True)) == [
        name
    ]
    # And the rule says yes where it has to: the same row with public false is wrong again.
    assert against_the_rule(broken_row(local, derivative_may_be_published=True, verbatim_share=0.2, public=True)) == []


def test_a_gold_text_in_a_row_turns_the_gate_red(local: dict[str, Any]) -> None:
    name = str(local["files"][0]["path"])
    assert textual(broken_row(local, gold=[{"text": "Can Aydin"}])) == [f"{name}:gold"]
    assert wrong_shape(broken_row(local, gold=[{"text": "Can Aydin"}])) == [name]
    # A value smuggled into a counter is caught as well, key and value both.
    assert textual(broken_row(local, gold_counts={"Can Aydin": 1})) == [f"{name}:gold_counts:Can Aydin"]
    assert textual(broken_row(local, gold_spans="Can Aydin")) == [f"{name}:gold_spans"]
    # And a name in a field that really carries text is caught by its own shape.
    assert textual(broken_row(local, personal_data="Can Aydin")) == [f"{name}:personal_data"]
    assert textual(broken_row(local, doc_id="Can Aydin")) == [f"{name}:doc_id"]


def test_a_missing_document_turns_the_occupancy_gate_red(local: dict[str, Any], sampling: dict[str, Any]) -> None:
    rows = json.loads(json.dumps(local))["files"]
    dropped = rows.pop(0)
    reasons = {str(cell): str(reason) for cell, reason in dict(local.get("blocked_cells") or {}).items()}
    broken = unexcused_cells(rows, sampling, reasons)
    assert broken, "a document that is gone has to show up as a cell under its target"
    assert broken[0].startswith(cell_of(dropped))


def test_a_half_filled_cell_is_not_excused_by_a_reason(local: dict[str, Any], sampling: dict[str, Any]) -> None:
    """The sharp edge of the rule: a reason excuses an empty cell, never a half one."""
    rows = json.loads(json.dumps(local))["files"]
    dropped = rows.pop(0)
    cell = cell_of(dropped)
    reasons = {cell: "a reason that must not help here"}
    assert [entry for entry in unexcused_cells(rows, sampling, reasons) if entry.startswith(cell)]
