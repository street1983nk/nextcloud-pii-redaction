"""The product conversion and the product OCR on the pushed image, before docker.yml tags it (plan 02-16, 02-35).

usage: /app/.venv/bin/python -I soffice_gate.py   (inside the runtime image, as uid 10001)

Two packages decide a result here and neither is checked by the build alone.
LibreOffice is not pinned: a rebuild on a new base digest, the monthly
rebuild included, can bring a new package and with it a profile template made
by the new version. Tesseract is pinned exactly (plan 02-35, L-02-13), but a
pin is a text in a file: only a run says that the binary, its three language
files and the tessdata folder are really there and really recognise text.
docker.yml copies this file into the container it started from the digest it
just pushed and runs it there; the merge job that sets the dev and version tags
needs this job, so an image whose LibreOffice does not convert or whose
Tesseract does not read its own page never gets a tag.

The conversion half writes a one-paragraph DOCX with the standard library,
converts it with workers.soffice.convert (template copy, jail, cleanup: the
product path) and checks the PDF with PyMuPDF. The OCR half renders a page
image with the same marker, runs tesseract through workers.child.run_child in
the jail of the ocr profile and reads the text file it writes. Two lines go to
stdout:

    SOFFICE-GATE pdf=<ja|nein> marker=<ja|nein> rest=<n> ms=<ms> reason=<word>
    OCR-GATE text=<ja|nein> marker=<ja|nein> ms=<ms> version=<word> reason=<word>

rest counts LibreOffice pipe sockets left in /tmp after the cleanup. Exit 0
only for pdf=ja marker=ja rest=0 AND text=ja marker=ja: either half alone fails
the gate, so a missing or silent Tesseract stops the tag as surely as a broken
LibreOffice. The version word is the first line of "tesseract --version"
without spaces, so the log of the gate names the package that produced the
result. Standard library plus the image's own packages; nothing is fetched.

This gate does not measure the ocr profile. Time, peak memory and the socket
descriptors of a real run are measured in the container suite
(tests/test_container_soffice.py, PROFILE-WORK and the measurement
gap_l_02_13); here the question is only whether the pushed image can do it.
"""

import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Final

MARKER: Final = "Gate Umwandlung 4711"
JOB_ID: Final = "990009"
# The OCR half: the binary, the profile it runs in, the language of the marker,
# and the page image. 150 dpi on a small page is the pattern of _png in
# tests/test_container_soffice.py and takes well under a second; the long page
# that the /proc sampling needs belongs to the measurement, not to this gate.
TESSERACT: Final = "tesseract"
OCR_PROFILE: Final = "ocr"
OCR_LANGUAGE: Final = "deu"
OCR_STEM: Final = "page"
OCR_DPI: Final = 150
# A version call that hangs would hang the gate; the binary answers in
# milliseconds, so five seconds is a generous ceiling.
VERSION_S: Final = 5.0
ABSENT: Final = "absent"
JA: Final = "ja"
NEIN: Final = "nein"
W_NS: Final = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
CONTENT_TYPES: Final = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    "</Types>"
)
PACKAGE_RELS: Final = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/>'
    "</Relationships>"
)


def write_docx(path: Path) -> Path:
    document = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="{W_NS}">'
        f"<w:body><w:p><w:r><w:t>{MARKER}</w:t></w:r></w:p></w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", PACKAGE_RELS)
        archive.writestr("word/document.xml", document)
    return path


def gate_line(facts: dict[str, object]) -> str:
    return (
        f"SOFFICE-GATE pdf={facts['pdf']} marker={facts['marker']} rest={facts['rest']} "
        f"ms={facts['ms']} reason={facts['reason']}"
    )


def passed(facts: dict[str, object]) -> bool:
    return facts["pdf"] == "ja" and facts["marker"] == "ja" and facts["rest"] == 0


async def convert_once(folder: Path) -> dict[str, object]:
    import pymupdf

    from pii_redaction_backend.workers import child, soffice

    facts: dict[str, object] = {"pdf": "nein", "marker": "nein", "rest": 0, "ms": 0, "reason": "ok"}
    source = write_docx(folder / "gate.docx")
    started = time.monotonic()
    try:
        pdf = await soffice.convert(source, folder / "pdf", JOB_ID)
    except soffice.ProfileTemplateMissing as missing:
        facts["reason"] = f"template_{missing.reason}"
    except child.ChildFailed as failed:
        facts["reason"] = f"exit{failed.exit_code}"
    except (child.ChildTimeout, soffice.ConversionFailed, OSError) as error:
        facts["reason"] = type(error).__name__
    else:
        facts["pdf"] = "ja"
        with pymupdf.open(pdf) as document:
            facts["marker"] = "ja" if MARKER in document[0].get_text() else "nein"
    facts["ms"] = int((time.monotonic() - started) * 1000)
    return facts


def pipe_rest() -> int:
    """LibreOffice pipe sockets still in /tmp after the cleanup of convert."""
    from pii_redaction_backend.workers import soffice

    return len(list(Path(soffice.PROFILE_ROOT).glob(soffice.IPC_SOCKET_GLOB)))


def write_page(path: Path) -> Path:
    """A page image carrying the marker, rendered with PyMuPDF at OCR_DPI."""
    import pymupdf

    with pymupdf.open() as document:
        page = document.new_page(width=400, height=120)
        page.insert_text((20, 60), MARKER, fontsize=24)
        page.get_pixmap(dpi=OCR_DPI).save(path)
    return path


def tesseract_version(binary: str) -> str:
    """The first line of "tesseract --version" without spaces, or a word for a failure."""
    try:
        done = subprocess.run(  # noqa: S603 - the binary found by shutil.which, one fixed argument
            [binary, "--version"], capture_output=True, text=True, timeout=VERSION_S, check=False
        )
    except (OSError, subprocess.SubprocessError) as error:
        return type(error).__name__
    lines = (done.stdout or done.stderr).splitlines()
    return lines[0].replace(" ", "") if lines else "unknown"


def ocr_gate_line(facts: dict[str, object]) -> str:
    return (
        f"OCR-GATE text={facts['text']} marker={facts['marker']} ms={facts['ms']} "
        f"version={facts['version']} reason={facts['reason']}"
    )


def ocr_passed(facts: dict[str, object]) -> bool:
    return facts["text"] == JA and facts["marker"] == JA


async def ocr_once(folder: Path) -> dict[str, object]:
    """Tesseract on one page image in the jail of the ocr profile; the marker has to come back."""
    from pii_redaction_backend.workers import child

    facts: dict[str, object] = {"text": NEIN, "marker": NEIN, "ms": 0, "version": ABSENT, "reason": "ok"}
    binary = shutil.which(TESSERACT)
    if binary is None:
        # The pin in the Dockerfile says the binary is here; if it is not, the
        # gate says so in one word instead of passing with an empty result.
        facts["reason"] = ABSENT
        return facts
    facts["version"] = tesseract_version(binary)
    source = write_page(folder / f"{OCR_STEM}.png")
    out = folder / "ocr"
    out.mkdir()
    started = time.monotonic()
    try:
        await child.run_child(
            [binary, str(source), str(out / OCR_STEM), "-l", OCR_LANGUAGE],
            profile=OCR_PROFILE,
            cwd=out,
            read=(str(source),),
            write=(str(out),),
        )
    except child.ChildFailed as failed:
        facts["reason"] = f"exit{failed.exit_code}"
    except (child.ChildTimeout, OSError) as error:
        facts["reason"] = type(error).__name__
    else:
        written = out / f"{OCR_STEM}.txt"
        if written.is_file():
            facts["text"] = JA
            flat = " ".join(written.read_text(encoding="utf-8", errors="replace").split())
            facts["marker"] = JA if MARKER in flat else NEIN
        else:
            facts["reason"] = "no_text_file"
    facts["ms"] = int((time.monotonic() - started) * 1000)
    return facts


def exit_code(facts: dict[str, object], ocr: dict[str, object]) -> int:
    """0 only when both halves pass; either half alone fails the gate and stops the tag."""
    return 0 if passed(facts) and ocr_passed(ocr) else 1


def main() -> int:
    folder = Path(tempfile.mkdtemp(prefix="soffice-gate-"))
    try:
        facts = asyncio.run(convert_once(folder))
        ocr = asyncio.run(ocr_once(folder))
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    facts["rest"] = pipe_rest()
    print(gate_line(facts), flush=True)
    print(ocr_gate_line(ocr), flush=True)
    return exit_code(facts, ocr)


if __name__ == "__main__":
    sys.exit(main())
