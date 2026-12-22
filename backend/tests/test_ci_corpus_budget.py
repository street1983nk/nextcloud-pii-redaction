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

import importlib.util
import itertools
import json
import shutil
import unicodedata
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pypdf
import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned

from tests.conftest import REPO_ROOT

# -- the budget, as numbers ----------------------------------------------------------------

#: Decimal, as on every data sheet and in the plan: 200 kB are 200.000 bytes, not 204.800.
BYTES_PER_KB: Final = 1000
BYTES_PER_MB: Final = 1000 * BYTES_PER_KB
#: Per file, for every checked-in document of both folders.
MAX_BYTES_PER_FILE: Final = 200 * BYTES_PER_KB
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


# -- what is in the tree -------------------------------------------------------------------


def documents(folder: Path) -> list[Path]:
    """Every file under a folder, in a fixed order; a folder that is gone carries nothing."""
    if not folder.is_dir():
        return []
    return sorted((path for path in folder.rglob("*") if path.is_file()), key=lambda path: path.as_posix())


def folder_bytes(folder: Path) -> int:
    return sum(path.stat().st_size for path in documents(folder))


def oversized(folder: Path, limit: int = MAX_BYTES_PER_FILE) -> list[tuple[str, int]]:
    """Every file over the limit with its measured size, so the message names the number."""
    return [(path.name, path.stat().st_size) for path in documents(folder) if path.stat().st_size > limit]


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


def literal_hits(text: str, entry: Mapping[str, Any]) -> int:
    """How many gold spans stand in the text letter by letter, without any tolerance."""
    flat = unicodedata.normalize("NFKC", text)
    return sum(1 for mark in entry["gold"] if unicodedata.normalize("NFKC", str(mark["text"])) in flat)


def test_every_gold_span_is_found_in_its_document(manifest: dict[str, Any], match: ModuleType) -> None:
    """The positive control of the whole corpus: 198 spans over eleven documents."""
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
