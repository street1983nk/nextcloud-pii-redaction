"""Child entry point: the position index of one file and a closed answer in hints.json.

Runs as python -I -m pii_redaction_backend.workers.index <src> <fmt> <preview|-> <outdir>
inside run_child (empty environment, own process group, time limit) in the
jail of the "index" profile (D-02-05, D-02-07). <fmt> is pdf, docx or odt,
the format the pre-check found. <preview> is "-" for a PDF and the
LibreOffice preview PDF for DOCX and ODT.

PDF: pdf_units on the source, one page unit per page. DOCX and ODT: the text
stream of the ORIGINAL (office_units, anchors for the redaction, plan 03-06),
visibility per character (resolve_visibility), the preview pages as preview
units after the XML units, and the candidate list XML paragraph to preview
span in index/candidates.json (material for Phase 7). The pages of the index
are the pages of the PDF the review page shows: the source or the preview.

The index goes to <outdir>/index (store.IndexWriter, size cap
MAX_INDEX_BYTES), the answer to <outdir>/hints.json with exactly five keys:
verdict ("ok"), hints (Hint.to_answer of the aggregated hints, at most
MAX_HINTS per file, page and rectangle from the shown PDF, XML hints without
place), ocrPages (pages without a usable text layer, from the shown PDF,
D-05), chars (length of the normalised stream of the written index, read back
with store.load) and units. Only words of closed lists and numbers, no text
of the document (D-03-03); the server checks the answer again (03-13), the
child counts as one an attacker may have taken over. The server turns every
other exit into the refusal "failed", which carries no facts.

It logs nothing and prints nothing. Exit 0 only with a complete index and the
answer; exit 2 for wrong arguments or any failure, and then no index folder
and no hints.json of this run is left behind (pattern of workers/render.py).
hints.json is written through a temp file and os.replace, mode 0600.
pymupdf and the index modules are imported inside the functions only.
"""

import dataclasses
import json
import os
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Final

from pii_redaction_backend.index.model import HINTS_FILE, INDEX_DIR, MAX_HINTS, Hint

FORMATS: Final = ("pdf", "docx", "odt")
NO_PREVIEW: Final = "-"
OK: Final = "ok"
_FILE_MODE: Final = 0o600
_WRITE_FLAGS: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)


@dataclasses.dataclass(frozen=True, slots=True)
class _Built:
    hints: list[Hint]
    ocr_pages: list[int]


def _engine() -> dict[str, str]:
    import pymupdf

    return {"pymupdf": str(pymupdf.VersionBind)}


def _build_pdf(source: Path, directory: Path) -> _Built:
    import pymupdf

    from pii_redaction_backend.index.pdf import pdf_units
    from pii_redaction_backend.index.store import IndexWriter

    with pymupdf.open(source) as document:
        result = pdf_units(document)
    with IndexWriter(directory, fmt="pdf", engine=_engine(), pages=result.pages) as writer:
        for unit in result.units:
            writer.add_unit(unit)
    return _Built(result.hints, result.ocr_pages)


def _build_office(source: Path, fmt: Any, preview: Path, directory: Path) -> _Built:
    import pymupdf

    from pii_redaction_backend.index.candidates import candidates, write_candidates
    from pii_redaction_backend.index.model import Origin
    from pii_redaction_backend.index.normalize import join_units
    from pii_redaction_backend.index.office import office_units
    from pii_redaction_backend.index.office_display import resolve_visibility
    from pii_redaction_backend.index.pdf import aggregate, pdf_units
    from pii_redaction_backend.index.store import IndexWriter, UnitKind, new_unit

    office = office_units(source, fmt)
    display = resolve_visibility(office)
    with pymupdf.open(preview) as document:
        shown = pdf_units(document)
    first_preview = len(office.units)
    previews = [
        dataclasses.replace(unit, uid=first_preview + number, kind=UnitKind.PREVIEW)
        for number, unit in enumerate(shown.units)
    ]
    with IndexWriter(directory, fmt=fmt, engine=_engine(), pages=shown.pages) as writer:
        for uid, (xml, bits) in enumerate(zip(office.units, display.bits, strict=True)):
            size = len(xml.chars)
            writer.add_unit(
                new_unit(
                    uid,
                    UnitKind.XML,
                    None,
                    writer.part_code(xml.part, elements=display.elements[xml.part]),
                    xml.chars,
                    boxes=None,
                    origins=[Origin.XML] * size,
                    vis=bits,
                    anchors=writer.anchor_codes(xml.anchors),
                )
            )
        for unit in previews:
            writer.add_unit(unit)
    preview_stream = join_units([unit.text() for unit in previews])
    write_candidates(directory, candidates([xml.chars for xml in office.units], preview_stream))
    hints = aggregate([*shown.hints, *office.hints, *display.hints])
    return _Built(hints, shown.ocr_pages)


def _answer(built: _Built, directory: Path) -> dict[str, Any]:
    from pii_redaction_backend.index.store import load

    index = load(directory)
    return {
        "verdict": OK,
        "hints": [hint.to_answer() for hint in built.hints[:MAX_HINTS]],
        "ocrPages": sorted(set(built.ocr_pages)),
        "chars": len(index.stream().text),
        "units": len(index.units),
    }


def _write_answer(target: Path, answer: dict[str, Any]) -> None:
    temp = target.with_name(target.name + ".tmp")
    data = json.dumps(answer, ensure_ascii=True, allow_nan=False, sort_keys=True).encode("ascii")
    fd = os.open(temp, _WRITE_FLAGS, _FILE_MODE)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.replace(temp, target)


def _arguments(argv: Sequence[str]) -> tuple[Path, str, Path | None, Path] | None:
    if len(argv) != 4 or argv[1] not in FORMATS:
        return None
    source, fmt, preview, outdir = argv
    if (fmt == "pdf") != (preview == NO_PREVIEW):
        return None
    return Path(source), fmt, None if preview == NO_PREVIEW else Path(preview), Path(outdir)


def main(argv: list[str]) -> int:
    parsed = _arguments(argv)
    if parsed is None:
        return 2
    source, fmt, preview, outdir = parsed
    directory = outdir / INDEX_DIR
    target = outdir / HINTS_FILE
    temp = target.with_name(target.name + ".tmp")
    if directory.exists() or target.exists():
        # Never touch what this run did not make.
        return 2
    try:
        built = _build_pdf(source, directory) if preview is None else _build_office(source, fmt, preview, directory)
        _write_answer(target, _answer(built, directory))
    except Exception:  # fail-closed: whatever a reader raises, nothing of this run stays
        shutil.rmtree(directory, ignore_errors=True)
        temp.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
