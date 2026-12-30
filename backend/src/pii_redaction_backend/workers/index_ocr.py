"""Child entry point: OCR of one candidate page into the position index (plan 03-12, DOC-04).

Runs as python -I -m pii_redaction_backend.workers.index_ocr <pdf> <page> <outdir>
inside run_child in the jail of the "index_ocr" profile, after the index
child (03-11) has written <outdir>/index. <pdf> is the PDF the review page
shows (the source, or the LibreOffice preview for DOCX and ODT, D-03-05),
<page> one of the ocrPages of the index answer.

One child per page (open question 6 of the research, fixed here): the progress
is reported honestly per page (D-03-02), wall clock and RLIMIT_AS per page
stay small and measurable (ladder in 03-14), and a malicious page only hits
its own run. The start cost of up to 300 children is measured in 03-14.

The OCR is MuPDF's built-in Tesseract, get_textpage_ocr with full=False: only
image and vector areas without legible text are read, the text layer is
kept. tessdata is ALWAYS passed explicitly (Pitfall 6): without it PyMuPDF
calls get_tessdata, which starts the shell "tesseract --list-langs". A
missing language folder is a failure of this page, never a search. So is a
language the engine cannot load: Tesseract reads on with the languages that
are left and reports nothing, so every language of LANGUAGE is asked alone
before the page is read, and a page that would be read without one of them
is "failed" with image_text_unread and never "ok" (quick 261223-ocl).

Only characters of spans in the font GlyphLessFont are taken: these are the
OCR characters, everything else is already in the index from 03-11. A
duplicate of an invisible text layer stays as well (Pitfall 8, leak rate 0),
with its own origin ocr. The characters become one unit of kind ocr for the
page, added with store.append_unit (03-05, atomic header swap, size cap over
all units); a word number per character (0 for white space) lets the
redaction widen a hit to the whole OCR word. This module has no write logic
for the index of its own.

The dpi is 300, lowered as in workers/render.py when the page image would be
larger than MAX_RENDER_PIXELS; then the hint ocr_low_resolution names the
page. The answer <outdir>/ocr-<page>.json has exactly three keys: verdict
("ok" or "failed"), hints (Hint.to_answer) and words. image_text_ocr per
image area with words (only with OCR_HINT, owner answer F2). Any failure of
the OCR or of the append gives verdict "failed" with image_text_unread for the
page and exit 0, so the reviewer is told instead of silence; a hard end of the
child (limit, wall clock) is turned into the same hint by the runner (03-13).

It logs nothing and prints nothing. Exit 2 for wrong arguments, a page outside
the document or the index, a missing index or an answer that already exists;
then no answer of this run is left behind.
"""

import json
import math
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Final

# The path lives in config.py, because sandbox/profiles.py needs it too and may import
# nothing from workers/ (LEAK-01, plan 05-01). It is read as the plain name bound here,
# which the tests replace in this module.
from pii_redaction_backend.config import TESSDATA
from pii_redaction_backend.index.model import INDEX_DIR, MAX_HINTS, OCR_HINT, Hint, HintType

LANGUAGE: Final = "deu+eng+fra"
OCR_DPI: Final = 300
# The blank page on which every language is asked alone before a page is read: its side in
# points and the resolution it is rendered at, so the question costs one small bitmap.
PROBE_SIDE: Final = 32
PROBE_DPI: Final = 72
GLYPHLESS: Final = "GlyphLessFont"
OK: Final = "ok"
FAILED: Final = "failed"
_FILE_MODE: Final = 0o600
_WRITE_FLAGS: Final = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)

type Box = tuple[float, float, float, float]


def answer_name(page: int) -> str:
    return f"ocr-{page}.json"


def ocr_textpage(page: Any, dpi: int) -> Any:
    """The text page of page with MuPDF's OCR of image and vector areas; tessdata is always given."""
    from pii_redaction_backend.index.pdf import FLAGS

    return page.get_textpage_ocr(flags=FLAGS, language=LANGUAGE, dpi=dpi, full=False, tessdata=TESSDATA)


def language_loads(language: str) -> bool:
    """Whether MuPDF's Tesseract can load this one language from TESSDATA: asked alone, on a blank page.

    The engine reads on with what is left when one language of LANGUAGE does not load:
    get_textpage_ocr returns a text page like any other, and nothing in it says that a
    language is gone (measured 2026-12-23 with PyMuPDF 2.1; the loop is init_tesseract in
    src/ccmain/tessedit.cpp of Tesseract, which fails only when no language loaded at all).
    A missing, an empty and a truncated language file all behave that way. The one call
    that fails for a lost language is a call with that language alone, so each one is asked
    alone here. full=True, so the whole blank page goes to the engine and the answer does
    not hang on what a page carries (measured the same day: the init runs and fails for a
    lost language with full=False as well, in under 15 ms per language either way).
    """
    import pymupdf

    with pymupdf.open() as probe:
        page = probe.new_page(width=PROBE_SIDE, height=PROBE_SIDE)
        try:
            page.get_textpage_ocr(flags=0, language=language, dpi=PROBE_DPI, full=True, tessdata=TESSDATA)
        except Exception:  # MuPDF's own error for a failed init: this language is gone
            return False
    return True


def unloadable_languages() -> list[str]:
    """The languages of LANGUAGE the engine cannot load, each asked alone; empty when it can read with all."""
    return [language for language in LANGUAGE.split("+") if not language_loads(language)]


def read_ocr(page: Any, dpi: int) -> dict[str, Any]:
    """rawdict of the OCR text page, without a clip so nothing outside the CropBox is lost."""
    import pymupdf

    textpage = ocr_textpage(page, dpi)
    return page.get_text("rawdict", textpage=textpage, clip=pymupdf.INFINITE_RECT())


def _finite(box: Sequence[float]) -> Box | None:
    x0, y0, x1, y1 = (float(v) for v in box)
    if not all(math.isfinite(v) for v in (x0, y0, x1, y1)):
        return None
    return (x0, y0, x1, y1)


def _ocr_lines(raw: dict[str, Any]) -> list[list[tuple[str, Box | None]]]:
    """The OCR characters per line: only spans in GlyphLessFont."""
    lines: list[list[tuple[str, Box | None]]] = []
    for block in raw.get("blocks", []):
        for line in block.get("lines", []):
            chars: list[tuple[str, Box | None]] = []
            for span in line.get("spans", []):
                if span.get("font") != GLYPHLESS:
                    continue
                for char in span.get("chars", []):
                    box = _finite(char["bbox"])
                    chars.extend((code, box) for code in char["c"])
            if chars:
                lines.append(chars)
    return lines


def _unit(uid: int, number: int, lines: list[list[tuple[str, Box | None]]]) -> tuple[Any, list[tuple[int, Box]]]:
    """The OCR unit of the page and the (word number, box) of every word character."""
    from pii_redaction_backend.index.model import Origin, Visibility
    from pii_redaction_backend.index.pdf import LINE
    from pii_redaction_backend.index.store import UnitKind, new_unit

    text: list[str] = []
    boxes: list[Box | None] = []
    vis: list[int] = []
    words: list[int] = []
    placed: list[tuple[int, Box]] = []
    word = 0
    for line in lines:
        inside = False
        for code, box in line:
            text.append(code)
            # OCR text sits on the image: it is seen; a box MuPDF could not place counts as off the page.
            boxes.append((0.0, 0.0, 0.0, 0.0) if box is None else box)
            vis.append(int(Visibility.OFFPAGE if box is None else Visibility.VISIBLE))
            if code.isspace():
                inside = False
                words.append(0)
                continue
            if not inside:
                word += 1
                inside = True
            words.append(word)
            if box is not None:
                placed.append((word, box))
        text.append(LINE)
        boxes.append(None)
        vis.append(int(Visibility.VISIBLE))
        words.append(0)
    unit = new_unit(
        uid,
        UnitKind.OCR,
        number,
        None,
        "".join(text),
        boxes=boxes,
        origins=[Origin.OCR] * len(text),
        vis=vis,
        words=words,
    )
    return unit, placed


def _holds(area: Box, box: Box) -> bool:
    x = (box[0] + box[2]) / 2
    y = (box[1] + box[3]) / 2
    return area[0] <= x <= area[2] and area[1] <= y <= area[3]


def _union(a: Box, b: Box) -> Box:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _image_hints(page: Any, number: int, placed: list[tuple[int, Box]]) -> list[Hint]:
    """image_text_ocr per image area with words; words outside every image share one union rectangle."""
    from pii_redaction_backend.index.geometry import display_fraction
    from pii_redaction_backend.index.pdf import page_info

    info = page_info(number, page)
    areas = [box for box in (_finite(image["bbox"]) for image in page.get_image_info()) if box is not None]
    groups: dict[int, tuple[Box, set[int]]] = {}
    for word, box in placed:
        slot = next((i for i, area in enumerate(areas) if _holds(area, box)), len(areas))
        rect, members = groups.get(slot, (areas[slot] if slot < len(areas) else box, set()))
        members.add(word)
        groups[slot] = (_union(rect, box), members)
    hints: list[Hint] = []
    for slot in sorted(groups):
        rect, members = groups[slot]
        fraction, _clamped = display_fraction(rect, info)
        hints.append(Hint(HintType.IMAGE_TEXT_OCR, number, fraction, len(members)))
    return hints


def _ocr(page: Any, number: int, uid: int, directory: Path) -> dict[str, Any]:
    from pii_redaction_backend.index import store
    from pii_redaction_backend.index.pdf import aggregate
    from pii_redaction_backend.workers.render import page_dpi

    hints: list[Hint] = []
    try:
        dpi = page_dpi(page, OCR_DPI)
        if dpi < OCR_DPI:
            hints.append(Hint(HintType.OCR_LOW_RESOLUTION, number, None, 1))
        if not Path(TESSDATA).is_dir():
            msg = "tessdata folder missing"
            raise FileNotFoundError(msg)
        lost = unloadable_languages()
        if lost:
            # Read with the languages that are left, the page would look read and a name with
            # an umlaut would stand in the index without it: no finding is not "no PII" then.
            msg = f"language data not loadable: {'+'.join(lost)}"
            raise LookupError(msg)
        unit, placed = _unit(uid, number, _ocr_lines(read_ocr(page, dpi)))
        words = len({word for word, _box in placed})
        if unit.text().strip():
            store.append_unit(directory, unit)
        found = _image_hints(page, number, placed) if OCR_HINT and placed else []
    except Exception:  # fail-closed: the page is reported as unread, the job goes on (W8)
        unread = Hint(HintType.IMAGE_TEXT_UNREAD, number, None, 1)
        return {"verdict": FAILED, "hints": [h.to_answer() for h in [*hints, unread]], "words": 0}
    shown = aggregate([*hints, *found])[:MAX_HINTS]
    return {"verdict": OK, "hints": [h.to_answer() for h in shown], "words": words}


def _write_answer(target: Path, answer: dict[str, Any]) -> None:
    temp = target.with_name(target.name + ".tmp")
    data = json.dumps(answer, ensure_ascii=True, allow_nan=False, sort_keys=True).encode("ascii")
    fd = os.open(temp, _WRITE_FLAGS, _FILE_MODE)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    os.replace(temp, target)


def _arguments(argv: Sequence[str]) -> tuple[Path, int, Path] | None:
    if len(argv) != 3 or not argv[1].isascii() or not argv[1].isdigit():
        return None
    number = int(argv[1])
    if number < 1:
        return None
    return Path(argv[0]), number, Path(argv[2])


def _next_uid(directory: Path, number: int) -> int:
    """The id after the last unit of the index; refuses a page the index does not have."""
    from pii_redaction_backend.index.store import load

    index = load(directory)
    if number not in {page.n for page in index.pages}:
        msg = "page not in the index"
        raise ValueError(msg)
    return max((unit.uid for unit in index.units), default=-1) + 1


def main(argv: list[str]) -> int:
    import pymupdf

    parsed = _arguments(argv)
    if parsed is None:
        return 2
    source, number, outdir = parsed
    directory = outdir / INDEX_DIR
    target = outdir / answer_name(number)
    temp = target.with_name(target.name + ".tmp")
    if target.exists() or temp.exists():
        # Never touch what this run did not make.
        return 2
    try:
        document = pymupdf.open(source)
    except Exception:  # a damaged PDF: the runner turns exit 2 into image_text_unread (03-13)
        return 2
    with document:
        try:
            if not 1 <= number <= document.page_count:
                return 2
            uid = _next_uid(directory, number)
            page = document[number - 1]
        except Exception:  # no index or a page outside it
            return 2
        answer = _ocr(page, number, uid, directory)
    try:
        _write_answer(target, answer)
    except Exception:  # fail-closed: no half answer stays
        temp.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
