"""The index child: one index per job and a closed answer of words and numbers (plan 03-11, D-03-03).

The fixtures come from ci/make_index_fixtures.py (plan 03-01), built into a
tmp_path; every marker contains the canary, so no assert line holds a marker:
the truth value is computed first, a message names a marker only through
fingerprint() (L-02-15).

Gegenprobe-Regel: the expected hint words come from CLASS_HINTS (03-01), not
from the index modules; the DOCX/ODT preview is built with the raw PDF writer
of the fixture builder from text read with xml.etree, never with PyMuPDF or
office.py; the index folder is read back with store.load, the answer with json.
"""

import json
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any
from xml.etree import ElementTree

import pytest

from pii_redaction_backend.index.candidates import CANDIDATES_FILE
from pii_redaction_backend.index.model import HINTS_FILE, INDEX_DIR, MAX_HINTS, HintType
from pii_redaction_backend.index.store import UnitKind, load
from pii_redaction_backend.workers import index as worker
from tests.conftest import ci_module
from tests.index_markers import CANARY, CLASS_HINTS, PIXEL_ONLY, fingerprint

ANSWER_KEYS = {"verdict", "hints", "ocrPages", "chars", "units"}
HINT_KEYS = {"type", "page", "rect", "count"}
WORDS = {hint.value for hint in HintType}
PARAGRAPH_TAGS = (
    "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p",
    "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p",
)
MAIN_PARTS = ("word/document.xml", "content.xml")
MIN_PARAGRAPH = 8


def builder() -> ModuleType:
    return ci_module("make_index_fixtures")


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[tuple[str, str, str]]]:
    outdir = tmp_path_factory.mktemp("cases")
    return outdir, builder().write_all(outdir)


def _visible_text(path: Path) -> str:
    """The text of the first paragraphs of the main part, read with the standard library."""
    with zipfile.ZipFile(path) as archive:
        name = next(part for part in MAIN_PARTS if part in archive.namelist())
        root = ElementTree.fromstring(archive.read(name))  # noqa: S314 - our own fixture
    lines = ["".join(p.itertext()) for p in root.iter() if p.tag in PARAGRAPH_TAGS]
    text = next(line for line in lines if len(line.strip()) >= MIN_PARAGRAPH)
    return text.encode("cp1252", "replace").decode("cp1252")


def _preview(path: Path, target: Path) -> Path:
    """A small PDF with the visible text of the document, written by the raw PDF builder."""
    make = builder()
    target.write_bytes(make._page_pdf(make._text(20, 700, _visible_text(path), size=5)))
    return target


def _run(tmp: Path, source: Path, fmt: str, preview: str = "-") -> tuple[int, Path]:
    outdir = tmp / f"out-{source.stem}"
    outdir.mkdir()
    return worker.main([str(source), fmt, preview, str(outdir)]), outdir


def _answer(outdir: Path) -> dict[str, Any]:
    return json.loads((outdir / HINTS_FILE).read_text(encoding="utf-8"))


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for key, item in value.items() for s in (key, *_strings(item))]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    return []


def _check_shape(answer: dict[str, Any]) -> None:
    assert set(answer) == ANSWER_KEYS
    assert answer["verdict"] == "ok"
    assert all(set(hint) == HINT_KEYS and hint["type"] in WORDS for hint in answer["hints"])
    assert len(answer["hints"]) <= MAX_HINTS
    assert all(type(page) is int for page in answer["ocrPages"])
    assert type(answer["chars"]) is int and answer["chars"] > 0  # noqa: PT018 - one shape check
    assert type(answer["units"]) is int and answer["units"] > 0  # noqa: PT018 - one shape check


def _fmt(name: str) -> str:
    return name.rsplit(".", 1)[1]


def test_every_fixture_gives_an_index_and_a_closed_answer_without_any_marker(
    made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path
) -> None:
    outdir, cases = made
    missing: list[str] = []
    leaking: list[str] = []
    for name in sorted({name for name, _, _ in cases}):
        source = outdir / name
        fmt = _fmt(name)
        preview = "-" if fmt == "pdf" else str(_preview(source, tmp_path / f"{source.stem}.preview.pdf"))
        code, out = _run(tmp_path, source, fmt, preview)
        assert code == 0, name
        answer = _answer(out)
        _check_shape(answer)
        raw = (out / HINTS_FILE).read_text(encoding="utf-8")
        found = {hint["type"] for hint in answer["hints"]}
        for case_name, case, mark in cases:
            if case_name != name:
                continue
            expected = CLASS_HINTS.get(case)
            if case in PIXEL_ONLY:
                # Text only in pixels: the OCR child (03-12) gives the word; the index child names the page.
                if fmt == "pdf" and not answer["ocrPages"]:
                    missing.append(f"{case}:ocrPages")
            elif expected is not None and expected not in found:
                missing.append(f"{case}:{expected}")
            if any(mark[i : i + 6] in raw for i in range(len(mark) - 5)):
                leaking.append(fingerprint(mark))
        strings_ok = all(s in ANSWER_KEYS | HINT_KEYS | WORDS | {"ok"} for s in _strings(answer))
        assert strings_ok, name
    assert not missing, missing
    canary_out = not leaking
    assert canary_out, leaking


def test_a_pdf_index_has_page_units_and_reads_back(
    made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path
) -> None:
    outdir, _ = made
    code, out = _run(tmp_path, outdir / "pdf_base.pdf", "pdf")
    assert code == 0
    index = load(out / INDEX_DIR)
    assert index.fmt == "pdf"
    assert {unit.kind for unit in index.units} == {UnitKind.PAGE}
    answer = _answer(out)
    assert answer["units"] == len(index.units)
    assert answer["chars"] == len(index.stream().text)
    assert not (out / INDEX_DIR / CANDIDATES_FILE).exists()


@pytest.mark.parametrize("name", ["docx_white.docx", "odt_hidden_paragraph.odt"])
def test_an_office_index_has_xml_and_preview_units_and_candidates(
    made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path, name: str
) -> None:
    outdir, _ = made
    source = outdir / name
    preview = _preview(source, tmp_path / "preview.pdf")
    code, out = _run(tmp_path, source, _fmt(name), str(preview))
    assert code == 0
    index = load(out / INDEX_DIR)
    kinds = [unit.kind for unit in index.units]
    assert UnitKind.XML in kinds
    assert UnitKind.PREVIEW in kinds
    assert kinds.index(UnitKind.PREVIEW) > max(i for i, kind in enumerate(kinds) if kind is UnitKind.XML)
    assert all(unit.anchor is not None for unit in index.units if unit.kind is UnitKind.XML)
    assert all(unit.part is not None for unit in index.units if unit.kind is UnitKind.XML)
    assert all(unit.page is not None for unit in index.units if unit.kind is UnitKind.PREVIEW)
    data = json.loads((out / INDEX_DIR / CANDIDATES_FILE).read_text(encoding="ascii"))
    with_candidates = sum(1 for paragraph in data["paragraphs"] if paragraph[3])
    assert with_candidates >= 1


def _no_output(out: Path) -> bool:
    return not (out / INDEX_DIR).exists() and not any(out.iterdir())


def test_a_damaged_source_gives_exit_2_and_leaves_nothing(tmp_path: Path) -> None:
    source = tmp_path / "broken.pdf"
    source.write_bytes(b"%PDF-1.7\n" + bytes(range(256)) * 8)
    code, out = _run(tmp_path, source, "pdf")
    assert code == 2
    assert _no_output(out)


def test_a_damaged_office_file_gives_exit_2_and_leaves_nothing(
    made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path
) -> None:
    outdir, _ = made
    source = tmp_path / "broken.docx"
    source.write_bytes(b"PK\x03\x04" + b"\x00" * 64)
    preview = _preview(outdir / "docx_white.docx", tmp_path / "p.pdf")
    code, out = _run(tmp_path, source, "docx", str(preview))
    assert code == 2
    assert _no_output(out)


def test_a_damaged_preview_gives_exit_2_and_leaves_nothing(
    made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path
) -> None:
    outdir, _ = made
    preview = tmp_path / "p.pdf"
    preview.write_bytes(b"not a pdf")
    code, out = _run(tmp_path, outdir / "docx_white.docx", "docx", str(preview))
    assert code == 2
    assert _no_output(out)


def test_wrong_arguments_give_exit_2(made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path) -> None:
    outdir, _ = made
    pdf_file = str(outdir / "pdf_base.pdf")
    docx_file = str(outdir / "docx_white.docx")
    out = tmp_path / "out"
    out.mkdir()
    assert worker.main([pdf_file, "rtf", "-", str(out)]) == 2
    assert worker.main([pdf_file, "pdf", pdf_file, str(out)]) == 2
    assert worker.main([docx_file, "docx", "-", str(out)]) == 2
    assert worker.main([pdf_file, "pdf", "-"]) == 2
    assert worker.main([]) == 2
    assert not any(out.iterdir())


def test_an_existing_index_folder_is_not_touched(made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path) -> None:
    outdir, _ = made
    out = tmp_path / "out"
    (out / INDEX_DIR).mkdir(parents=True)
    keep = out / INDEX_DIR / "keep"
    keep.write_bytes(b"x")
    assert worker.main([str(outdir / "pdf_base.pdf"), "pdf", "-", str(out)]) == 2
    assert keep.read_bytes() == b"x"
    assert not (out / HINTS_FILE).exists()


def test_the_child_writes_nothing_outside_outdir(made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path) -> None:
    outdir, _ = made
    source = tmp_path / "src.pdf"
    source.write_bytes((outdir / "pdf_base.pdf").read_bytes())
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    out = tmp_path / "out"
    out.mkdir()
    assert worker.main([str(source), "pdf", "-", str(out)]) == 0
    after = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*") if out not in p.parents and p != out)
    assert after == before
    assert sorted(p.name for p in out.iterdir()) == sorted([INDEX_DIR, HINTS_FILE])


def test_the_answer_file_is_private_and_no_temp_file_stays(
    made: tuple[Path, list[tuple[str, str, str]]], tmp_path: Path
) -> None:
    outdir, _ = made
    code, out = _run(tmp_path, outdir / "pdf_base.pdf", "pdf")
    assert code == 0
    assert not list(out.glob("*.tmp"))
    if hasattr(__import__("os"), "geteuid"):
        assert (out / HINTS_FILE).stat().st_mode & 0o777 == 0o600


def test_the_worker_has_no_output_calls() -> None:
    source = Path(worker.__file__).read_text(encoding="utf-8")
    assert "print(" not in source
    assert "logging" not in source
    assert CANARY not in source
