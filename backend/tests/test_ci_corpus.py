"""Self-test of the attack corpus (ci/make_corpus.py), with means independent of the pre-check.

Never with the pattern of the implementation: no import of
pii_redaction_backend.intake and no pikepdf here (checked below on the
syntax tree). ZIP files are judged with zipfile metadata and raw bytes, PDFs
with PyMuPDF and byte patterns. No bomb is unpacked; only declarations are read.
"""

import ast
import json
import re
import struct
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any

import pymupdf
import pytest

from tests.conftest import REPO_ROOT

CI_SCRIPT = REPO_ROOT / "ci" / "make_corpus.py"
WORDS = {
    "ok",
    "confirm",
    "encrypted_pdf",
    "encrypted_document",
    "wrong_type",
    "damaged",
    "too_large",
    "too_many_pages",
    "unsafe_content",
    "unsupported_format",
}


def central_entries(data: bytes) -> list[tuple[str, int, int, int, bytes]]:
    """Raw central directory: (name, file size, compressed size, local offset, raw name bytes)."""
    entries = []
    at = data.find(b"PK\x01\x02")
    while at >= 0:
        compressed, size = struct.unpack_from("<II", data, at + 20)
        name_len = struct.unpack_from("<H", data, at + 28)[0]
        offset = struct.unpack_from("<I", data, at + 42)[0]
        raw = data[at + 46 : at + 46 + name_len]
        entries.append((raw.decode("utf-8", errors="replace"), size, compressed, offset, raw))
        at = data.find(b"PK\x01\x02", at + 1)
    return entries


def raw_names(path: Path) -> list[bytes]:
    return [entry[4] for entry in central_entries(path.read_bytes())]


def end_record_count(data: bytes) -> int:
    end = data.rfind(b"PK\x05\x06")
    return struct.unpack_from("<H", data, end + 10)[0]


def test_the_manifest_names_a_known_word_for_every_file(corpus: tuple[Path, dict]) -> None:
    folder, manifest = corpus
    assert len(manifest) >= 45
    for name, entry in manifest.items():
        assert (folder / name).is_file(), name
        assert entry["expect"], name
        assert set(entry["expect"]) <= WORDS, name
        assert entry["expected_format"] in {"pdf", "docx", "odt"}, name
    assert json.loads((folder / "manifest.json").read_text(encoding="utf-8")) == manifest


# The one place a document may be checked in, and why. Stage B of the leak zoo
# holds classes only Word can write (plan 04-11), and no runner has Word, so
# those files are frozen in the tree instead of rebuilt. The ban itself stays:
# it exists so a corpus cannot grow into the repository unnoticed, and a
# corpus would not arrive under this name. Owner decision of 2026-12-18, choice
# "Ausnahme nur fuer ci/zoo/files/", after plan 04-10 found that 04-11 and 04-05
# contradicted each other.
ZOO_FILES = "ci/zoo/files/"
# The second place, and a different reason. Plan 04-16 checks in a small corpus
# for the fast CI run (ci/corpus/ci_corpus/): every one of its documents stands
# on a SELF WRITTEN structure, so it carries the licence of this repository and
# its licence is not in question, and a CI run needs something to calculate its
# numbers on without downloading 400 documents. What keeps that exception from
# becoming a hole is a size budget that is a number and a test, plus a manifest
# entry with a licence for every single file: tests/test_ci_corpus_budget.py.
# The ban itself stays, and for the big corpora it stays absolute.
CI_CORPUS_FILES = "ci/corpus/ci_corpus/"
#: Every place a document may be checked in at all. Nothing else, and never a
#: pattern wide enough to swallow a folder that arrives later.
CHECKED_IN_PLACES = (ZOO_FILES, CI_CORPUS_FILES)


def tracked_documents() -> list[str]:
    """Every document git tracks, in repository-relative form."""
    return subprocess.run(
        ["git", "ls-files", "*.docx", "*.odt", "*.pdf", "*.zip"],  # noqa: S607
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()


def test_no_corpus_file_is_checked_in() -> None:
    tracked = tracked_documents()
    assert [name for name in tracked if not name.startswith(CHECKED_IN_PLACES)] == []
    # No dead right: both exceptions really carry files. An exception that names
    # an empty folder would quietly turn into a place where anything may land.
    for place in CHECKED_IN_PLACES:
        assert [name for name in tracked if name.startswith(place)], f"{place} is an exception without a single file"


# The exceptions of the gate below are read out of the pin module, never copied
# into this file. PIN_NAMES are the three module level dicts it is read for:
# NEUTRAL names the two files the counter check of stage B really probes,
# NEUTRAL_PINS and HELD_BACK_PINS carry sha256 and byte count of every frozen file
# that has no manifest entry.
PIN_MODULE = "test_zoo_stage_b.py"
PIN_NAMES = ("NEUTRAL", "NEUTRAL_PINS", "HELD_BACK_PINS")
PINNED_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def pins_from_source(source: str, where: str) -> dict[str, dict[str, Any]]:
    """The three pin dicts of a module text, read with ast and never imported.

    Nothing of the pin module is executed: this file may not pull the product in
    over an import chain (test_the_self_test_does_not_use_the_implementation), and
    a read also cannot be fooled by a module that computes its pins at import time.
    A name that is missing, assigned twice, not a literal or not a dict is a loud
    failure that names this module and the name, and it excuses nothing.
    """
    found: dict[str, list[ast.expr]] = {name: [] for name in PIN_NAMES}
    for node in ast.parse(source).body:
        if isinstance(node, ast.AnnAssign):
            pairs = [(node.target, node.value)]
        elif isinstance(node, ast.Assign):
            pairs = [(target, node.value) for target in node.targets]
        else:
            continue
        for target, value in pairs:
            if isinstance(target, ast.Name) and target.id in found and value is not None:
                found[target.id].append(value)

    pins: dict[str, dict[str, Any]] = {}
    for name in PIN_NAMES:
        nodes = found[name]
        if len(nodes) != 1:
            pytest.fail(f"{where}: {name} needs exactly one module level assignment, found {len(nodes)}")
        try:
            value = ast.literal_eval(nodes[0])
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError) as error:
            pytest.fail(f"{where}: {name} is no literal this gate can read without importing it: {error!r}")
        if not isinstance(value, dict):
            pytest.fail(f"{where}: {name} is not a dict but a {type(value).__name__}")
        read: dict[str, Any] = {str(key): item for key, item in value.items()}
        pins[name] = read
    return pins


def pinned_zoo_files() -> dict[str, dict[str, Any]]:
    """The pins of the stage B module, the one source of every exception of the gate."""
    return pins_from_source(Path(__file__).with_name(PIN_MODULE).read_text(encoding="utf-8"), PIN_MODULE)


def excused_zoo_files(pins: dict[str, dict[str, Any]]) -> tuple[set[str], list[str]]:
    """The repository paths a pin excuses, and every pin that excuses nothing.

    Only a lowercase 64 character sha256 together with a positive byte count
    excuses, because only such a pin really freezes the file. An empty, a short,
    an uppercase or a non hex hash, and a size of zero, excuse nothing.
    """
    excused: set[str] = set()
    forged: list[str] = []
    for which in ("NEUTRAL_PINS", "HELD_BACK_PINS"):
        for name, pin in pins[which].items():
            frozen = (
                isinstance(pin, tuple | list)
                and len(pin) == 2
                and isinstance(pin[0], str)
                and PINNED_SHA256.match(pin[0]) is not None
                and isinstance(pin[1], int)
                and not isinstance(pin[1], bool)
                and pin[1] > 0
            )
            if frozen:
                excused.add(ZOO_FILES + str(name))
            else:
                forged.append(f"{which}[{name}]")
    return excused, sorted(forged)


def unexplained(checked_in: list[str], pins: dict[str, dict[str, Any]]) -> list[str]:
    """The whole gate in one function, so a control measures the gate and not a filter.

    It reads the manifests itself and forms the exceptions out of the pin dicts it
    is handed, so a widened exception set, a forged pin or a manifest that suddenly
    names everything changes what it returns. The comparison runs on the full
    repository path: a second file of an excused base name in a subfolder is not
    excused by the name of the first.
    """
    named: set[str] = set()
    for path in sorted((REPO_ROOT / "ci" / "zoo").glob("manifest.*.json")):
        entries = json.loads(path.read_text(encoding="utf-8")).get("entries") or {}
        for entry in entries.values() if isinstance(entries, dict) else entries:
            name = entry.get("file") if isinstance(entry, dict) else None
            if name:
                named.add(f"ci/zoo/{Path(name).as_posix()}")
    excused, _ = excused_zoo_files(pins)
    allowed = named | excused
    return sorted(name for name in checked_in if name not in allowed)


def test_every_checked_in_document_of_the_zoo_stands_in_its_manifest() -> None:
    """The exception is as narrow as it claims to be.

    A file under ci/zoo/files/ that no manifest names is a corpus file by
    another name: it carries no checksum, no recipe and no class, so nothing
    would notice it growing. The manifests of stage B are the first entry, and
    since the owner decision of 2026-12-18, choice (c), a pin in
    tests/test_zoo_stage_b.py is the second: three frozen files have no manifest
    entry, because check_manifest.py only knows keys of the closed class table and
    none of those names stands in it (two neutral files and the counter file of Z19;
    Z07 left the pins with its entry in plan 04-38). Those names are read out of the pin module here, not written down
    a second time, so there is one source for one truth and a struck pin reddens
    this gate instead of quietly widening it.

    What this gate no longer catches: a new file under ci/zoo/files/ that the same
    commit pins. A reader has to read two files now to see how narrow it is.

    What catches it instead, measured on every run of the same CI job (the gates
    job of .github/workflows/python.yml runs the whole suite in one step, so these
    tests always run together):
      test_every_neutral_file_is_pinned_here_because_it_carries_no_manifest_entry
      and test_every_held_back_file_is_pinned_here_too freeze sha256 and byte count
      of every excused file, so a corpus cannot grow under an excused name;
      test_every_frozen_file_stays_under_the_size_budget holds every exception
      under 200 kB;
      test_every_pinned_file_is_either_a_held_back_class_or_a_named_counter_file asks
      every pin for the module that proves its file; and
      test_the_recipe_names_a_limit_for_every_class_the_fragment_does_not_carry
      demands a measured limit in the recipe for every class without an entry.
    """
    pins = pinned_zoo_files()
    excused, forged = excused_zoo_files(pins)
    checked_in = [name for name in tracked_documents() if name.startswith(ZOO_FILES)]

    assert checked_in, "the exception exists for stage B; with no file under it, say so instead"
    assert forged == [], "a pin without a real sha256 and a positive size excuses nothing"
    # A neutral exception is always one of the names the counter check really probes.
    assert set(pins["NEUTRAL"].values()) == set(pins["NEUTRAL_PINS"])
    # No dead right: every exception is really checked in under ci/zoo/files/.
    assert sorted(name for name in excused if name not in checked_in) == []
    assert unexplained(checked_in, pins) == []


def test_an_unexplained_file_of_the_zoo_still_fails_this_gate() -> None:
    """Positive control of the gate above, taking the same function as the real case."""
    pins = pinned_zoo_files()
    real = [name for name in tracked_documents() if name.startswith(ZOO_FILES)]
    probe = ZOO_FILES + "unexplained_probe.docx"
    # An excused base name in a subfolder is a different file and stays unexplained.
    deep = ZOO_FILES + "sub/" + sorted(pins["NEUTRAL_PINS"])[0]

    assert unexplained(real, pins) == []
    assert unexplained([*real, probe], pins) == [probe]
    assert unexplained([*real, deep], pins) == [deep]


def test_a_forged_pin_of_the_zoo_excuses_nothing() -> None:
    """The form of a pin excuses, not its presence: a forged pin reddens the gate."""
    pins = pinned_zoo_files()
    real = [name for name in tracked_documents() if name.startswith(ZOO_FILES)]
    held = dict(pins["HELD_BACK_PINS"])
    name = sorted(held)[0]
    forgeries: list[Any] = [
        ("", 0),
        ("", 27425),
        ("0" * 63, 27425),
        ("0" * 65, 27425),
        ("0" * 64, 0),
        ("0" * 64, -1),
        ("A" * 64, 27425),
        ("z" * 64, 27425),
        ("0" * 64,),
        None,
    ]

    for forgery in forgeries:
        forged_pins = {**pins, "HELD_BACK_PINS": {**held, name: forgery}}
        excused, complaints = excused_zoo_files(forged_pins)

        assert complaints == [f"HELD_BACK_PINS[{name}]"], forgery
        assert ZOO_FILES + name not in excused, forgery
        assert unexplained(real, forged_pins) == [ZOO_FILES + name], forgery


def test_a_pin_module_this_gate_cannot_read_fails_loudly_and_excuses_nothing() -> None:
    """A renamed, doubled or computed pin dict is a failure that names module and name."""
    good = 'NEUTRAL = {"pdf": "a.pdf"}\nNEUTRAL_PINS = {"a.pdf": ("ab", 1)}\nHELD_BACK_PINS = {}\n'

    assert pins_from_source(good, "forged.py")["NEUTRAL"] == {"pdf": "a.pdf"}

    cases = [
        ("NEUTRAL = {}\nNEUTRAL_PINS = {}\n", "HELD_BACK_PINS needs exactly one module level assignment, found 0"),
        (good + "HELD_BACK_PINS = {}\n", "HELD_BACK_PINS needs exactly one module level assignment, found 2"),
        ('NEUTRAL = {}\nNEUTRAL_PINS = dict(a=("b", 1))\nHELD_BACK_PINS = {}\n', "NEUTRAL_PINS is no literal"),
        ("NEUTRAL = {}\nNEUTRAL_PINS = {k: k for k in ()}\nHELD_BACK_PINS = {}\n", "NEUTRAL_PINS is no literal"),
        ("NEUTRAL = {}\nNEUTRAL_PINS = [1]\nHELD_BACK_PINS = {}\n", "NEUTRAL_PINS is not a dict but a list"),
    ]
    for source, said in cases:
        with pytest.raises(pytest.fail.Exception) as caught:
            pins_from_source(source, "forged.py")

        assert said in str(caught.value), source
        assert "forged.py" in str(caught.value), source


def test_the_self_test_does_not_use_the_implementation() -> None:
    imported = set()
    for path in (Path(__file__), CI_SCRIPT):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
    assert not any(name.startswith(("pikepdf", "pii_redaction_backend")) for name in imported)


# -- ZIP structure -------------------------------------------------------------------


def test_the_ratio_bomb_is_over_one_thousand(corpus: tuple[Path, dict]) -> None:
    with zipfile.ZipFile(corpus[0] / "zip_ratio_bomb.docx") as archive:
        bomb = archive.getinfo("word/media/zeros.bin")
    assert bomb.file_size >= 32 * 1024 * 1024
    assert bomb.file_size / bomb.compress_size > 1000


def test_the_lying_size_declares_less_than_it_holds(corpus: tuple[Path, dict]) -> None:
    data = (corpus[0] / "zip_lying_size.docx").read_bytes()
    entry = next(entry for entry in central_entries(data) if entry[0] == "word/document.xml")
    assert entry[1] == 1000
    assert entry[2] > 1000  # the compressed stream alone is larger than the declared content


def test_the_overlap_shares_one_local_header(corpus: tuple[Path, dict]) -> None:
    offsets = [entry[3] for entry in central_entries((corpus[0] / "zip_overlap.docx").read_bytes())]
    assert len(offsets) != len(set(offsets))


@pytest.mark.parametrize(("name", "count"), [("zip_entries_10001.docx", 10_001), ("zip_entries_10000.docx", 10_000)])
def test_the_entry_floods_have_their_count(corpus: tuple[Path, dict], name: str, count: int) -> None:
    data = (corpus[0] / name).read_bytes()
    assert end_record_count(data) == count
    assert len(central_entries(data)) == count


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("traversal_dotdot.docx", b"../evil.xml"),
        ("traversal_abs.docx", b"/abs.xml"),
        ("traversal_drive.docx", b"C:/drive.xml"),
        ("traversal_backslash.docx", b"word\\..\\..\\evil.xml"),
        ("traversal_nul.docx", b"word\x00nul.xml"),
    ],
)
def test_the_traversal_names_are_raw_in_the_directory(corpus: tuple[Path, dict], name: str, raw: bytes) -> None:
    assert raw in raw_names(corpus[0] / name)


def test_the_duplicates_collide_the_way_their_name_says(corpus: tuple[Path, dict]) -> None:
    folder = corpus[0]
    exact = raw_names(folder / "dup_exact.docx")
    assert exact.count(b"word/document.xml") == 2
    case = [name.decode() for name in raw_names(folder / "dup_case.docx")]
    assert "word/document.xml" in case
    assert "Word/Document.xml" in case
    nfc = [
        name.decode() for name in raw_names(folder / "dup_nfc.docx") if name.startswith(b"word/") and b".xml" in name
    ]
    pair = [name for name in nfc if name not in ("word/document.xml",)]
    assert len(pair) == 2
    assert pair[0] != pair[1]
    assert unicodedata.normalize("NFC", pair[0]) == unicodedata.normalize("NFC", pair[1])
    dot = raw_names(folder / "dup_dot.docx")
    assert b"./word/a.xml" in dot
    assert b"word/a.xml" in dot


def test_the_prefix_case_hides_a_member_before_the_listed_ones(corpus: tuple[Path, dict]) -> None:
    data = (corpus[0] / "zip_prefix.docx").read_bytes()
    assert data.startswith(b"PK\x03\x04")
    offsets = [entry[3] for entry in central_entries(data)]
    assert min(offsets) > 0
    assert b"hidden.bin" in data[: min(offsets)]


# -- XML and external references ---------------------------------------------------------


@pytest.mark.parametrize(
    "name", ["xml_billion_laughs.docx", "xml_xxe_file.docx", "xml_xxe_http.docx", "xml_param_entity.docx"]
)
def test_the_xml_attacks_carry_a_doctype_with_entities(corpus: tuple[Path, dict], name: str) -> None:
    with zipfile.ZipFile(corpus[0] / name) as archive:
        document = archive.read("word/document.xml")
    assert b"<!DOCTYPE" in document
    assert b"<!ENTITY" in document


def test_the_doctype_only_case_has_no_entity(corpus: tuple[Path, dict]) -> None:
    with zipfile.ZipFile(corpus[0] / "xml_doctype_only.docx") as archive:
        document = archive.read("word/document.xml")
    assert b"<!DOCTYPE" in document
    assert b"<!ENTITY" not in document


def test_the_external_cases_point_at_the_canary(tmp_path: Path) -> None:
    module = load_corpus_module()
    module.build(tmp_path, 41234)
    canary = b"http://127.0.0.1:41234"
    with zipfile.ZipFile(tmp_path / "ext_image.docx") as archive:
        rels = archive.read("word/_rels/document.xml.rels")
    assert b'TargetMode="External"' in rels
    assert canary in rels
    with zipfile.ZipFile(tmp_path / "ext_template.docx") as archive:
        assert canary in archive.read("word/_rels/settings.xml.rels")
    with zipfile.ZipFile(tmp_path / "ext_includepicture.docx") as archive:
        assert b"INCLUDEPICTURE" in archive.read("word/document.xml")
    with zipfile.ZipFile(tmp_path / "odt_ext_image.odt") as archive:
        assert canary in archive.read("content.xml")


def test_the_macro_cases_carry_their_macros(corpus: tuple[Path, dict]) -> None:
    with zipfile.ZipFile(corpus[0] / "macro_vba.docx") as archive:
        assert "word/vbaProject.bin" in archive.namelist()
        assert b"macroEnabled" in archive.read("[Content_Types].xml")
    with zipfile.ZipFile(corpus[0] / "odt_basic.odt") as archive:
        assert "Basic/Standard/Module1.xml" in archive.namelist()
        assert b"office:event-listeners" in archive.read("content.xml")
    assert all(corpus[1][name]["sanitize"] for name in ("macro_vba.docx", "odt_basic.odt", "ext_image.docx"))


def test_the_encrypted_office_files(corpus: tuple[Path, dict]) -> None:
    with zipfile.ZipFile(corpus[0] / "odt_encrypted.odt") as archive:
        assert b"encryption-data" in archive.read("META-INF/manifest.xml")
    cfb = (corpus[0] / "cfb_encrypted.docx").read_bytes()
    assert cfb.startswith(bytes.fromhex("d0cf11e0a1b11ae1"))
    assert "EncryptedPackage".encode("utf-16-le") in cfb


@pytest.mark.parametrize("name", ["harmless.docx", "harmless.odt"])
def test_the_office_controls_are_valid(corpus: tuple[Path, dict], name: str) -> None:
    with zipfile.ZipFile(corpus[0] / name) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        if name.endswith(".odt"):
            assert names[0] == "mimetype"
            assert archive.read("mimetype") == b"application/vnd.oasis.opendocument.text"
            assert archive.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
        else:
            assert "[Content_Types].xml" in names
            assert b"wordprocessingml.document.main" in archive.read("[Content_Types].xml")


# -- PDF ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "pages"), [("pdf_301_pages.pdf", 301), ("pdf_300_pages.pdf", 300), ("harmless.pdf", 1)]
)
def test_pymupdf_counts_the_pages(corpus: tuple[Path, dict], name: str, pages: int) -> None:
    with pymupdf.open(corpus[0] / name) as document:
        assert document.page_count == pages


def test_the_harmless_pdf_has_its_text(corpus: tuple[Path, dict]) -> None:
    with pymupdf.open(corpus[0] / "harmless.pdf") as document:
        assert "Harmloser Inhalt" in document[0].get_text()


def test_the_user_password_pdf_needs_a_password(corpus: tuple[Path, dict]) -> None:
    with pymupdf.open(corpus[0] / "pdf_user_password.pdf") as document:
        assert document.needs_pass
        assert document.authenticate("geheim")
        assert "Harmloser Inhalt" in document[0].get_text()  # the RC4 key is right


def test_the_owner_only_pdf_opens_without_a_password(corpus: tuple[Path, dict]) -> None:
    with pymupdf.open(corpus[0] / "pdf_owner_only.pdf") as document:
        assert not document.needs_pass
        assert document.metadata is not None
        assert "RC4" in (document.metadata.get("encryption") or "")  # still encrypted, opened with the empty password
        assert "Harmloser Inhalt" in document[0].get_text()
    assert corpus[1]["pdf_owner_only.pdf"]["owner_protected"] is True


def test_the_signed_pdf_has_a_signature_field(corpus: tuple[Path, dict]) -> None:
    data = (corpus[0] / "pdf_signed.pdf").read_bytes()
    assert b"/SigFlags 3" in data
    assert b"/ByteRange" in data
    assert b"/FT /Sig" in data


def test_the_huge_cases_declare_their_size(corpus: tuple[Path, dict]) -> None:
    image = (corpus[0] / "pdf_huge_image.pdf").read_bytes()
    assert b"/Width 100000" in image
    assert b"/Height 100000" in image
    assert len(image) < 4096
    assert b"[0 0 20000 20000]" in (corpus[0] / "pdf_huge_mediabox.pdf").read_bytes()
    bomb = (corpus[0] / "pdf_flate_bomb.pdf").read_bytes()
    assert b"/FlateDecode" in bomb
    assert len(bomb) < 1024 * 1024


def test_the_object_flood_has_500001_objects(corpus: tuple[Path, dict]) -> None:
    data = (corpus[0] / "pdf_objects_500001.pdf").read_bytes()
    assert len(re.findall(rb"(?m)^\d+ 0 obj$", data)) == 500_001


def test_the_page_loop_names_its_own_pages_node(corpus: tuple[Path, dict]) -> None:
    assert b"2 0 obj\n<< /Type /Pages /Kids [2 0 R" in (corpus[0] / "pdf_page_loop.pdf").read_bytes()


def test_the_broken_and_wrong_files(corpus: tuple[Path, dict]) -> None:
    folder, manifest = corpus
    assert (folder / "pdf_prefix.pdf").read_bytes().startswith(b"JUNK\n%PDF-")
    assert (folder / "wrong_pdf_as_docx.docx").read_bytes().startswith(b"%PDF-")
    assert (folder / "wrong_docx_as_pdf.pdf").read_bytes().startswith(b"PK\x03\x04")
    assert manifest["wrong_docx_as_pdf.pdf"]["expected_format"] == "pdf"
    assert b"opendocument" in (folder / "wrong_odt_as_docx.docx").read_bytes()
    with pytest.raises(zipfile.BadZipFile):
        zipfile.ZipFile(folder / "truncated.docx")
    assert len((folder / "truncated.pdf").read_bytes()) == 40


# -- the command line ------------------------------------------------------------------


def load_corpus_module() -> ModuleType:
    import importlib.util

    spec = importlib.util.spec_from_file_location("ci_make_corpus_selftest", CI_SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_e2e_mode_writes_exactly_seven_files(tmp_path: Path) -> None:
    result = subprocess.run(  # noqa: S603 - fixed interpreter and script
        [sys.executable, "-I", str(CI_SCRIPT), str(tmp_path), "--e2e", "--canary-port", "8099"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    made = sorted(path.name for path in tmp_path.iterdir() if path.name != "manifest.json")
    assert made == sorted(
        [
            "wrong_pdf_as_docx.docx",
            "pdf_301_pages.pdf",
            "pdf_user_password.pdf",
            "pdf_signed.pdf",
            "harmless.pdf",
            "ext_image.docx",
            "cfb_encrypted.docx",
        ]
    )


@pytest.mark.parametrize("args", [[], ["a", "b"], ["out", "--canary-port"], ["out", "--canary-port", "70000"]])
def test_a_wrong_call_is_refused(args: list[str], tmp_path: Path) -> None:
    result = subprocess.run(  # noqa: S603 - fixed interpreter and script
        [sys.executable, "-I", str(CI_SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        cwd=tmp_path,
    )
    assert result.returncode == 2
    assert "usage" in result.stderr


def test_every_package_that_should_pass_has_well_formed_xml(corpus: tuple[Path, dict]) -> None:
    """A file the pre-check must accept may not fail on its own syntax (the INCLUDEPICTURE lesson)."""
    from xml.etree import ElementTree

    folder, manifest = corpus
    checked = 0
    for name, entry in manifest.items():
        # unit_only files are judged by one stage only (zip_entries_10000 has empty parts).
        if entry["expect"] != ["ok"] or entry["unit_only"] or not name.endswith((".docx", ".odt")):
            continue
        with zipfile.ZipFile(folder / name) as archive:
            for member in archive.namelist():
                if member.endswith((".xml", ".rels")):
                    ElementTree.fromstring(archive.read(member))  # noqa: S314
                    checked += 1
    assert checked > 10
