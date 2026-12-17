"""ci/convert_corpus.py without LibreOffice: the command, the names, what is written down when a conversion fails.

The real conversion runs only in sandbox.yml (the test image has LibreOffice,
this machine does not). Here a fake runner stands in for soffice; the process
group handling is checked with real processes on Linux.
"""

import hashlib
import io
import json
import os
import sys
import threading
import time
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

from tests.conftest import ci_module


def cc() -> ModuleType:
    return ci_module("convert_corpus")


def _package(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


DOCX = _package({"word/document.xml": b"<w/>", "word/media/image1.png": b"p", "word/media/image2.png": b"p"})
ODT = _package({"content.xml": b"<o/>", "Pictures/a.png": b"p", "Pictures/": b""})


def _corpus(root: Path, names: list[tuple[str, str]], sizes: dict[str, int] | None = None) -> Path:
    root.mkdir()
    files = [{"name": name, "format": fmt} for name, fmt in names]
    (root / "manifest.json").write_text(json.dumps({"files": files}), encoding="utf-8")
    for name, _ in names:
        (root / name).write_bytes(b"%PDF-1.7".ljust((sizes or {}).get(name, 8), b"0"))
    return root


class FakeSoffice:
    """Plays soffice: writes <stem>.<fmt> into --outdir, or does what the test asks."""

    def __init__(
        self, answer: str = "ok", body: dict[str, bytes] | None = None, write: bool = True, sleep_s: float = 0.0
    ) -> None:
        self.answer = answer
        self.body = body or {"docx": DOCX, "odt": ODT}
        self.write = write
        self.sleep_s = sleep_s
        self.calls: list[list[str]] = []
        self._lock = threading.Lock()
        self.running = 0
        self.at_once = 0

    def __call__(self, argv: list[str], timeout_s: float) -> str:
        assert timeout_s == cc().TIMEOUT_S
        with self._lock:
            self.calls.append(argv)
            self.running += 1
            self.at_once = max(self.at_once, self.running)
        try:
            outdir = Path(argv[argv.index("--outdir") + 1])
            fmt = argv[argv.index("--convert-to") + 1].split(":", 1)[0]
            assert outdir.is_dir()
            if self.sleep_s:
                time.sleep(self.sleep_s)
            if self.write:
                (outdir / f"{Path(argv[-1]).stem}.{fmt}").write_bytes(self.body[fmt])
            return self.answer
        finally:
            with self._lock:
                self.running -= 1

    def profiles(self) -> list[Path]:
        prefix = "-env:UserInstallation=file://"
        return [Path(next(a for a in argv if a.startswith(prefix)).removeprefix(prefix)) for argv in self.calls]

    def sources(self) -> list[str]:
        """The PDF of every call, in the order the calls were started."""
        return [Path(argv[-1]).name for argv in self.calls]


def test_the_derived_names() -> None:
    assert cc().derived_name("1913500.pdf", "docx") == "1913500_pdf.docx"
    assert cc().derived_name("BMBF_BuFI-2024_Hauptband.pdf", "odt") == "BMBF_BuFI-2024_Hauptband_pdf.odt"


def test_the_time_limit_fits_the_arm64_bufi_conversion() -> None:
    """arm64 needs about 10 to 11 min per format for the 451-page BuFI PDF (run 46150036977)."""
    assert cc().TIMEOUT_S == 1800.0


def test_the_command_imports_the_pdf_into_writer_and_exports_the_format(tmp_path: Path) -> None:
    argv = cc().command(tmp_path / "a.pdf", tmp_path / "out", tmp_path / "profile", "docx:MS Word 2007 XML")
    assert argv[0] == "/usr/bin/soffice"
    assert "--headless" in argv
    assert "--infilter=writer_pdf_import" in argv
    assert argv[argv.index("--convert-to") + 1] == "docx:MS Word 2007 XML"
    assert argv[argv.index("--outdir") + 1] == str(tmp_path / "out")
    assert f"-env:UserInstallation=file://{tmp_path / 'profile'}" in argv
    assert argv[-1] == str(tmp_path / "a.pdf")
    assert [fmt for fmt, _, _ in cc().TARGETS] == ["docx", "odt"]


def test_positive_control_every_pdf_becomes_a_docx_and_an_odt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(cc().WORKERS_ENV, raising=False)
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf"), ("b.docx", "docx"), ("c.pdf", "pdf")])
    out = tmp_path / "out"
    soffice = FakeSoffice()

    assert cc().main([str(corpus), str(out)], soffice) == 0

    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))["files"]
    assert [(e["name"], e["source"], e["format"], e["result"]) for e in manifest] == [
        ("a_pdf.docx", "a.pdf", "docx", "ok"),
        ("a_pdf.odt", "a.pdf", "odt", "ok"),
        ("c_pdf.docx", "c.pdf", "docx", "ok"),
        ("c_pdf.odt", "c.pdf", "odt", "ok"),
    ]
    assert manifest[0]["images"] == 2
    assert manifest[1]["images"] == 1
    assert manifest[0]["bytes"] == len(DOCX)
    assert (out / "a_pdf.docx").read_bytes() == DOCX
    assert sorted(path.name for path in out.iterdir()) == [
        "a_pdf.docx",
        "a_pdf.odt",
        "c_pdf.docx",
        "c_pdf.odt",
        "manifest.json",
    ]
    # The DOCX of the corpus is not sent to the PDF import.
    assert all(argv[-1].endswith(".pdf") for argv in soffice.calls)
    assert manifest[0]["sha256"] == hashlib.sha256(DOCX).hexdigest()
    lines = capsys.readouterr().out.splitlines()
    # Four conversions, then the closing line; the four come in the order they finished.
    assert len(lines) == 5
    assert sorted(line.split(" ms=")[0] for line in lines[:4]) == [
        f"CORPUS-CONVERT source=a.pdf format=docx result=ok bytes={len(DOCX)} images=2",
        f"CORPUS-CONVERT source=a.pdf format=odt result=ok bytes={len(ODT)} images=1",
        f"CORPUS-CONVERT source=c.pdf format=docx result=ok bytes={len(DOCX)} images=2",
        f"CORPUS-CONVERT source=c.pdf format=odt result=ok bytes={len(ODT)} images=1",
    ]
    assert all(line.endswith(f" workers={cc().WORKERS}") for line in lines[:4])
    assert lines[4].startswith(f"CORPUS-CONVERT-TOTAL files=4 ok=4 workers={cc().WORKERS} ms=")


def test_every_conversion_gets_a_fresh_profile_that_is_removed_after(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf")])
    soffice = FakeSoffice()
    assert cc().main([str(corpus), str(tmp_path / "out")], soffice) == 0
    profiles = soffice.profiles()
    assert len(set(profiles)) == 2
    assert not any(profile.exists() for profile in profiles)
    workdirs = [Path(argv[argv.index("--outdir") + 1]) for argv in soffice.calls]
    assert not any(folder.exists() for folder in workdirs)


@pytest.mark.parametrize(
    ("answer", "write", "body", "result"),
    [
        ("timeout", False, None, "timeout"),
        ("exit 81", False, None, "exit 81"),
        ("ok", False, None, "no_output"),
        ("ok", True, {"docx": b"not a zip", "odt": b"not a zip"}, "not_a_package"),
    ],
)
def test_negative_a_failed_conversion_is_written_down_and_leaves_no_file(
    tmp_path: Path, answer: str, write: bool, body: dict[str, bytes] | None, result: str
) -> None:
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf")])
    out = tmp_path / "out"
    assert cc().main([str(corpus), str(out)], FakeSoffice(answer, body, write)) == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))["files"]
    assert [(e["name"], e["result"], e["bytes"], e["images"]) for e in manifest] == [
        ("a_pdf.docx", result, 0, 0),
        ("a_pdf.odt", result, 0, 0),
    ]
    assert sorted(path.name for path in out.iterdir()) == ["manifest.json"]


@pytest.mark.parametrize(
    "manifest",
    [
        None,
        "not json",
        json.dumps({"files": []}),
        json.dumps({"files": [{"name": "a.docx", "format": "docx"}]}),
        json.dumps({"files": [{"name": "../a.pdf", "format": "pdf"}]}),
        json.dumps({"files": [{"name": "a.pdf"}]}),
        json.dumps({"other": 1}),
        json.dumps([1, 2]),
    ],
)
def test_negative_a_corpus_without_a_usable_pdf_is_exit_2(
    tmp_path: Path, manifest: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    if manifest is not None:
        (corpus / "manifest.json").write_text(manifest, encoding="utf-8")
    soffice = FakeSoffice()
    assert cc().main([str(corpus), str(tmp_path / "out")], soffice) == 2
    assert soffice.calls == []
    assert "no usable manifest" in capsys.readouterr().err


def test_wrong_arguments_are_exit_2() -> None:
    assert cc().main([]) == 2
    assert cc().main(["a"]) == 2
    assert cc().main(["--check"]) == 2
    assert cc().main(["--check", "a"]) == 2


# -- the conversions run side by side (plan 03-17) ---------------------------------------------


def test_how_many_conversions_run_at_once() -> None:
    module = cc()
    assert module.WORKERS == 3
    assert module.workers_from({}) == 3
    assert module.workers_from({module.WORKERS_ENV: "1"}) == 1
    assert module.workers_from({module.WORKERS_ENV: str(module.MAX_WORKERS)}) == module.MAX_WORKERS
    # Nonsense and values outside the range keep the measured default instead of failing the run.
    for asked in ("", "0", "-2", "x", "99"):
        assert module.workers_from({module.WORKERS_ENV: asked}) == module.WORKERS


def test_the_largest_pdf_is_started_first(tmp_path: Path) -> None:
    """The longest conversion must not be the last one started, or it alone decides the step."""
    corpus = _corpus(
        tmp_path / "corpus",
        [("small.pdf", "pdf"), ("huge.pdf", "pdf"), ("middle.pdf", "pdf")],
        {"small.pdf": 10, "middle.pdf": 2000, "huge.pdf": 90_000},
    )
    names = cc().pdf_names(corpus)
    assert [name for name, _ in cc().order(corpus, names)] == [
        "huge.pdf",
        "huge.pdf",
        "middle.pdf",
        "middle.pdf",
        "small.pdf",
        "small.pdf",
    ]


def test_positive_control_three_conversions_really_run_at_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Six conversions of 0,2 s each: serially that is 1,2 s, with three workers it stays far under."""
    monkeypatch.setenv(cc().WORKERS_ENV, "3")
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf"), ("b.pdf", "pdf"), ("c.pdf", "pdf")])
    soffice = FakeSoffice(sleep_s=0.2)
    started = time.monotonic()
    assert cc().main([str(corpus), str(tmp_path / "out")], soffice) == 0
    took = time.monotonic() - started
    assert len(soffice.calls) == 6
    assert soffice.at_once == 3, f"{soffice.at_once} conversions at once, not three"
    assert took < 0.9, f"six conversions of 0,2 s took {took:.2f} s, that is no three at once"


def test_negative_one_worker_is_the_old_serial_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The counter check of the test above: with one worker nothing overlaps and it takes the sum."""
    monkeypatch.setenv(cc().WORKERS_ENV, "1")
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf"), ("b.pdf", "pdf"), ("c.pdf", "pdf")])
    soffice = FakeSoffice(sleep_s=0.2)
    started = time.monotonic()
    assert cc().main([str(corpus), str(tmp_path / "out")], soffice) == 0
    assert soffice.at_once == 1
    assert time.monotonic() - started >= 1.2


def test_the_manifest_keeps_the_order_of_the_corpus_whatever_finishes_first(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path / "corpus",
        [("a.pdf", "pdf"), ("b.pdf", "pdf")],
        {"a.pdf": 10, "b.pdf": 90_000},
    )
    out = tmp_path / "out"
    assert cc().main([str(corpus), str(out)], FakeSoffice()) == 0
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))["files"]
    assert [(e["source"], e["format"]) for e in manifest] == [
        ("a.pdf", "docx"),
        ("a.pdf", "odt"),
        ("b.pdf", "docx"),
        ("b.pdf", "odt"),
    ]


# -- --check: the gate of the conversion cache in sandbox.yml ----------------------------------


def _converted(tmp_path: Path) -> tuple[Path, Path]:
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf"), ("c.pdf", "pdf")])
    out = tmp_path / "out"
    assert cc().main([str(corpus), str(out)], FakeSoffice()) == 0
    return corpus, out


def test_positive_control_check_passes_on_a_folder_this_corpus_made(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus, out = _converted(tmp_path)
    capsys.readouterr()
    assert cc().main([cc().CHECK, str(corpus), str(out)]) == 0
    assert capsys.readouterr().out.splitlines() == ["CORPUS-CONVERT-CHECK result=ok files=4"]


@pytest.mark.parametrize("reason", ["no_manifest", "other_corpus", "not_ok", "size", "sha256"])
def test_negative_check_is_exit_3_when_the_folder_does_not_match(
    tmp_path: Path, reason: str, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus, out = _converted(tmp_path)
    manifest = out / "manifest.json"
    files = json.loads(manifest.read_text(encoding="utf-8"))["files"]
    if reason == "no_manifest":
        manifest.unlink()
    elif reason == "other_corpus":
        # A folder made from a corpus with one more PDF: nothing is broken, it is just not ours.
        files.append(dict(files[0], name="d_pdf.docx", source="d.pdf"))
        manifest.write_text(json.dumps({"files": files}), encoding="utf-8")
    elif reason == "not_ok":
        files[0]["result"] = "timeout"
        manifest.write_text(json.dumps({"files": files}), encoding="utf-8")
    elif reason == "size":
        (out / files[0]["name"]).write_bytes(DOCX + b"x")
    else:
        files[0]["sha256"] = "0" * 64
        manifest.write_text(json.dumps({"files": files}), encoding="utf-8")
    capsys.readouterr()
    assert cc().main([cc().CHECK, str(corpus), str(out)]) == 3
    assert capsys.readouterr().out.splitlines() == [f"CORPUS-CONVERT-CHECK result={reason} files=4"]


def test_negative_check_is_exit_3_on_a_folder_that_was_never_written(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf")])
    assert cc().main([cc().CHECK, str(corpus), str(tmp_path / "nothing")]) == 3


def test_negative_check_does_not_convert(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path / "corpus", [("a.pdf", "pdf")])
    soffice = FakeSoffice()
    assert cc().main([cc().CHECK, str(corpus), str(tmp_path / "out")], soffice) == 3
    assert soffice.calls == []
    assert not (tmp_path / "out").exists()


# -- the process group, with real processes ------------------------------------------------


@pytest.mark.linux
def test_run_group_ok_and_exit_code() -> None:
    assert cc().run_group([sys.executable, "-I", "-c", "raise SystemExit(0)"], 30) == "ok"
    assert cc().run_group([sys.executable, "-I", "-c", "raise SystemExit(3)"], 30) == "exit 3"


@pytest.mark.linux
def test_negative_a_timeout_kills_the_group_with_its_grandchild(tmp_path: Path) -> None:
    ids = tmp_path / "ids"
    script = (
        "import subprocess, sys, time\n"
        "p = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(60)'])\n"
        f"open({str(ids)!r}, 'w').write(str(p.pid))\n"
        "time.sleep(60)\n"
    )
    started = time.monotonic()
    assert cc().run_group([sys.executable, "-I", "-c", script], 2) == "timeout"
    assert time.monotonic() - started < 30
    grandchild = int(ids.read_text(encoding="utf-8"))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and _alive(grandchild):
        time.sleep(0.1)
    assert not _alive(grandchild)


def _alive(pid: int) -> bool:
    """True while pid exists and is no zombie."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    except OSError:
        return False
    return stat.rpartition(")")[2].split()[0] != "Z" and os.path.exists(f"/proc/{pid}")
