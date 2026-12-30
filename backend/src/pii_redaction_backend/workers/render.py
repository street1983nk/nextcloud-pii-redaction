"""Child entry point: every page of a PDF as PNG, plus meta.json beside them.

Runs as python -I -m pii_redaction_backend.workers.render <src> <outdir> <dpi>
inside run_child (empty environment, own process group, time limit). It logs
nothing and prints nothing: exit 0 means page-1.png up to page-<pages>.png and
meta.json exist in outdir, exit 2 means the file could not be rendered (the
parent maps that to render_failed); on exit 2 no page image and no meta.json
of this run is left behind.

meta.json carries numbers only: pages, width and height of the image of page 1,
and reduced, the page numbers rendered below the requested dpi because their
image would have been larger than limits.MAX_RENDER_PIXELS or longer than
limits.MAX_RENDER_SIDE. A document with
more than limits.MAX_PAGES pages gets meta.json only and no image; the parent
turns the count into too_many_pages.

The page file names come from workers.pagefiles.page_name, the same rule the
server reads them by; pymupdf is imported inside the functions only.
"""

import json
import math
import sys
from pathlib import Path
from typing import Any, Final

from pii_redaction_backend.intake.limits import MAX_PAGES, MAX_RENDER_BYTES, MAX_RENDER_PIXELS, MAX_RENDER_SIDE
from pii_redaction_backend.workers.pagefiles import page_name

MIN_DPI: Final = 36
MAX_DPI: Final = 300
META_NAME: Final = "meta.json"


def _pixels(page: Any, dpi: int) -> tuple[int, int]:
    """Width and height in pixels of page at dpi, as get_pixmap would make them."""
    import pymupdf

    zoom = dpi / 72
    box = (page.rect * pymupdf.Matrix(zoom, zoom)).irect
    return box.width, box.height


def page_dpi(page: Any, dpi: int, longest: int | None = None) -> int:
    """dpi itself, or the largest dpi from MIN_DPI on whose image stays within MAX_RENDER_PIXELS.

    With ``longest`` also no side of the image is longer. Only the images for the
    review page have that limit; the OCR child reads its page at the higher dpi.
    """
    area = page.rect.width * page.rect.height
    if not area > 0:
        msg = "page without area"
        raise ValueError(msg)
    chosen = min(dpi, math.floor(72 * math.sqrt(MAX_RENDER_PIXELS / area)))
    # The rounding of the pixel box can add a pixel per side, and a side may be too long:
    # step down until it fits.
    while chosen >= MIN_DPI:
        width, height = _pixels(page, chosen)
        if width * height <= MAX_RENDER_PIXELS and (longest is None or max(width, height) <= longest):
            return chosen
        chosen -= 1
    msg = "page too large even at the lowest dpi"
    raise ValueError(msg)


def main(argv: list[str]) -> int:
    if len(argv) != 3 or not argv[2].isdigit() or not MIN_DPI <= int(argv[2]) <= MAX_DPI:
        return 2
    source, outdir, dpi = Path(argv[0]), Path(argv[1]), int(argv[2])
    meta = outdir / META_NAME
    written: list[Path] = []
    try:
        import pymupdf

        with pymupdf.open(source) as document:
            pages = document.page_count
            if pages < 1:
                return 2
            reduced: list[int] = []
            if pages > MAX_PAGES:
                # Nothing is rendered; the numbers of page 1 keep meta.json complete.
                width, height = _pixels(document[0], page_dpi(document[0], dpi, MAX_RENDER_SIDE))
            else:
                width = height = 0
                for number in range(1, pages + 1):
                    page = document[number - 1]
                    chosen = page_dpi(page, dpi, MAX_RENDER_SIDE)
                    pixmap = page.get_pixmap(dpi=chosen)
                    if (
                        pixmap.width * pixmap.height > MAX_RENDER_PIXELS
                        or max(pixmap.width, pixmap.height) > MAX_RENDER_SIDE
                    ):
                        msg = "rendered page over the pixel or the side cap"
                        raise ValueError(msg)
                    target = outdir / page_name(number)
                    written.append(target)
                    pixmap.save(target)
                    while (size := target.stat().st_size) > MAX_RENDER_BYTES:
                        if chosen <= MIN_DPI:
                            msg = "page image over the byte cap even at the lowest dpi"
                            raise ValueError(msg)
                        # The bytes go about with the pixels, so one more try is nearly always enough.
                        chosen = max(MIN_DPI, math.floor(chosen * 0.95 * math.sqrt(MAX_RENDER_BYTES / size)))
                        del pixmap
                        pixmap = page.get_pixmap(dpi=chosen)
                        pixmap.save(target)
                    if chosen < dpi:
                        reduced.append(number)
                    if number == 1:
                        width, height = pixmap.width, pixmap.height
                    del pixmap
        info = {"pages": pages, "width": width, "height": height, "reduced": reduced}
        meta.write_text(json.dumps(info), encoding="utf-8")
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        meta.unlink(missing_ok=True)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
