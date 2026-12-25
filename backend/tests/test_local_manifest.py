"""ci/corpus/local_manifest.py an einem vorbereiteten Testsatz, ohne echte Datei (Plan 04-32).

Seit Plan 04-32 darf der Klartext-Ordner des Holdouts fehlen: er wird nach der
Wiederherstellungsprobe geloescht (Plan 04-33). Ohne ihn bricht das Werkzeug ab, bevor eine
einzige Datei gehasht ist, und nennt den Weg ueber das Siegel; mit --holdout-from nimmt es den
Holdout aus einem wiederhergestellten Ordner ausserhalb des Baums, und die Pfade im Ergebnis
heissen wie heute. Liegen Klartext-Ordner und --holdout-from zugleich vor, ist das ein Fehler
und keine Wahl.

Jeder Fall laeuft an einem Testsatz in tmp_path, mit Manifest, Schichtung und Ziel ebenfalls
in tmp_path; das echte ci/corpus/local_manifest.json wird vor und nach jedem Fall gewogen.
"""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from tests.conftest import CI_ROOT, ci_module

REAL_TARGET = CI_ROOT / "corpus" / "local_manifest.json"
CARRIED_VALUES: dict[str, Any] = {
    "language": "de",
    "format": "pdf_text",
    "doctype": "bescheid",
    "source_id": "prepared-source",
    "structure_source": "selbstverfasst",
    "derivative_may_be_published": True,
    "verbatim_share": 0.0,
    "personal_data": "none",
    "public": True,
    "gold_spans": 1,
    "gold_counts": {"PERSON": 1},
    "origin_counts": {"de": 1},
    "trap_counts": {},
}


def tool() -> ModuleType:
    return ci_module("corpus/local_manifest")


def vault() -> ModuleType:
    return ci_module("eval/holdout")


class Prepared:
    """Ein Testsatz mit einem Dokument je Teil, sein Manifest und ein Ziel in tmp_path."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.tmp = tmp_path
        self.testset = tmp_path / "testset"
        (self.testset / "documents").mkdir(parents=True)
        self.dev = b"prepared development document, not real"
        self.hol = b"prepared holdout document, not real"
        self.gold = b'{"type": "gold", "doc_id": "de-hol-pdf_text-bescheid-01"}\n'
        (self.testset / "documents" / "dev.pdf").write_bytes(self.dev)
        (self.testset / "gold.jsonl").write_bytes(b"")
        rows = [
            self.row("dev.pdf", "de-dev-pdf_text-bescheid-01", "development", self.dev),
            self.row("hol.pdf", "de-hol-pdf_text-bescheid-01", "holdout", self.hol),
        ]
        manifest = tmp_path / "testset_manifest.json"
        manifest.write_text(json.dumps({"files": rows}), encoding="utf-8", newline="\n")
        sampling = tmp_path / "sampling.json"
        sampling.write_text(json.dumps({"seed": 7}), encoding="utf-8", newline="\n")
        self.target = tmp_path / "local_manifest.json"
        module = tool()
        monkeypatch.setattr(module, "TESTSET_MANIFEST", manifest)
        monkeypatch.setattr(module, "SAMPLING", sampling)
        monkeypatch.setattr(module, "tools", lambda: {})
        self.hashed: list[str] = []
        real = module.digest_of

        def counted(path: Path) -> tuple[str, int]:
            self.hashed.append(path.name)
            return real(path)

        monkeypatch.setattr(module, "digest_of", counted)

    @staticmethod
    def row(name: str, doc_id: str, part: str, data: bytes) -> dict[str, Any]:
        sha256 = hashlib.sha256(data).hexdigest()
        return {"name": name, "doc_id": doc_id, "part": part, "sha256": sha256, "bytes": len(data), **CARRIED_VALUES}

    def lay_plain(self, where: Path) -> Path:
        folder = where / vault().PLAIN_DIRNAME
        folder.mkdir(parents=True)
        (folder / "hol.pdf").write_bytes(self.hol)
        (folder / vault().PLAIN_GOLD).write_bytes(self.gold)
        return folder

    def run(self, *more: str) -> int:
        return tool().main([str(self.testset), *more], target=self.target)

    def written(self) -> dict[str, Any]:
        return json.loads(self.target.read_text(encoding="utf-8"))


@pytest.fixture
def prepared(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Prepared]:
    before = REAL_TARGET.read_bytes()
    yield Prepared(tmp_path, monkeypatch)
    assert REAL_TARGET.read_bytes() == before


def plain_path(name: str) -> str:
    return f"{vault().PLAIN_DIRNAME}/{name}"


def test_without_the_plaintext_folder_it_refuses_before_a_single_file_is_hashed(
    prepared: Prepared, capsys: pytest.CaptureFixture[str]
) -> None:
    code = prepared.run()

    said = capsys.readouterr()
    assert code == 2
    assert "--restore --into" in said.err
    assert "--holdout-from" in said.err
    assert prepared.hashed == []
    assert not prepared.target.exists()


def test_with_the_plaintext_folder_it_writes_as_today(prepared: Prepared, capsys: pytest.CaptureFixture[str]) -> None:
    """Counter control of the refusal: the folder lies beside documents/, and the run goes through."""
    prepared.lay_plain(prepared.testset)

    code = prepared.run()

    assert code == 0, capsys.readouterr().err
    held = prepared.written()
    assert [row["path"] for row in held["files"]] == ["documents/dev.pdf", plain_path("hol.pdf")]
    assert held["holdout_gold_file"]["path"] == plain_path(vault().PLAIN_GOLD)
    assert held["holdout_gold_file"]["sha256"] == hashlib.sha256(prepared.gold).hexdigest()


def test_holdout_from_takes_the_holdout_out_of_a_restored_folder_and_names_the_paths_as_today(
    prepared: Prepared, capsys: pytest.CaptureFixture[str]
) -> None:
    restored = prepared.tmp / "restored"
    prepared.lay_plain(restored)

    code = prepared.run("--holdout-from", str(restored))

    assert code == 0, capsys.readouterr().err
    held = prepared.written()
    rows = {row["doc_id"]: row for row in held["files"]}
    assert rows["de-dev-pdf_text-bescheid-01"]["path"] == "documents/dev.pdf"
    assert rows["de-hol-pdf_text-bescheid-01"]["path"] == plain_path("hol.pdf")
    # Measured, not copied: the digest is the one of the file in the restored folder.
    assert rows["de-hol-pdf_text-bescheid-01"]["sha256"] == hashlib.sha256(prepared.hol).hexdigest()
    assert held["holdout_gold_file"] == {
        "path": plain_path(vault().PLAIN_GOLD),
        "sha256": hashlib.sha256(prepared.gold).hexdigest(),
        "bytes": len(prepared.gold),
    }
    assert sorted(prepared.hashed) == sorted(["dev.pdf", "hol.pdf", "gold.jsonl", vault().PLAIN_GOLD])


def test_holdout_from_inside_the_tree_is_refused(prepared: Prepared, capsys: pytest.CaptureFixture[str]) -> None:
    inside = CI_ROOT / "eval" / "out" / "holdout-from-04-32"

    code = prepared.run("--holdout-from", str(inside))

    assert code == 2
    assert "Baum" in capsys.readouterr().err
    assert prepared.hashed == []
    assert not inside.exists()


def test_the_plaintext_folder_and_holdout_from_at_once_is_an_error_and_no_choice(
    prepared: Prepared, capsys: pytest.CaptureFixture[str]
) -> None:
    prepared.lay_plain(prepared.testset)
    restored = prepared.tmp / "restored"
    prepared.lay_plain(restored)

    code = prepared.run("--holdout-from", str(restored))

    assert code == 2
    assert "keine Wahl" in capsys.readouterr().err
    assert prepared.hashed == []
    assert not prepared.target.exists()


def test_holdout_from_without_a_plaintext_folder_there_is_refused(
    prepared: Prepared, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = prepared.tmp / "empty"
    empty.mkdir()

    code = prepared.run("--holdout-from", str(empty))

    assert code == 2
    assert "--holdout-from" in capsys.readouterr().err
    assert prepared.hashed == []
