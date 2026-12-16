"""Container proofs and profile measurements of phase 3 (plan 03-14, DOC-01 to DOC-04).

Placeholder docstring of task 1; task 2 writes the full one.
"""

import ast
import io
import math
import re
import statistics
import zipfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Final

import pytest

from tests.test_container_detect_memory import GRID_MIB, LADDER_FACTORS, MIB, cap_mib_over, round_up_mib
from tests.test_container_detect_memory import ladder_caps_mib as ladder_caps

pytestmark = [pytest.mark.container, pytest.mark.linux]

__all__ = ["GRID_MIB", "LADDER_FACTORS", "ladder_caps"]

# The factor of the proposal (the pattern of 02-28): the grid step over 1.5 x the highest VmPeak.
PROPOSAL_FACTOR: Final = 1.5
# MAX_INDEX_BYTES: twice the largest measured index per page, for the 300 pages of the product limit.
INDEX_PAGES: Final = 300
INDEX_FACTOR: Final = 2
INDEX_GRID_MIB: Final = 64
# OCR candidates of the real corpus: at most this many, chosen by file name and page, never by content.
OCR_PAGE_LIMIT: Final = 40
# The projection of the OCR time for a document with this many image pages.
PROJECTION_PAGES: Final = 300
# OCR reads a marker with at most this many edits (one wrong glyph); more is no proof.
OCR_EDITS: Final = 1
# The word of the AR-02-10 signal: fewer pictures in the preview PDF than references in the XML.
DROPPED_SIGNAL: Final = "image_dropped_signal"

# The XML parts LibreOffice lays out; a picture in the glossary or in customXml is never shown.
_SHOWN_PARTS: Final = re.compile(r"^(?:word/(?:document|header\d*|footer\d*)\.xml|content\.xml|styles\.xml)$")
_A: Final = "http://schemas.openxmlformats.org/drawingml/2006/main"
_R: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_V: Final = "urn:schemas-microsoft-com:vml"
_DRAW: Final = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
_BLIP: Final = f"{{{_A}}}blip"
_EMBED: Final = f"{{{_R}}}embed"
_IMAGEDATA: Final = f"{{{_V}}}imagedata"
_DRAW_IMAGE: Final = f"{{{_DRAW}}}image"
# The code points LibreOffice may write that the normalisation handles (normalize.DROP, SPACE, ligatures, hyphens).
_SPECIAL: Final = frozenset(
    "\u00ad\u200b\u200c\u200d\u2060\ufeff\u00a0\u202f\u2007\u2010\u2011\ufb00\ufb01\ufb02\ufb03\ufb04\ufb05\ufb06"
)
# Where a marker could leave the run: an assert message and these calls.
_SINKS: Final = frozenset({"fail", "skip", "record_measurement", "_say", "print", "measured", "measure_line"})
_MARKER_TABLE: Final = "MARKERS"
_MARKER_CALL: Final = "marker"
_SAFE_CALL: Final = "fingerprint"


# -- pure helpers (checked without a container in test_container_index_helpers.py) -----------------


def proposal(vmpeaks_kb: Iterable[int]) -> int:
    """The grid step in MiB over PROPOSAL_FACTOR times the highest measured VmPeak."""
    usable = [value for value in vmpeaks_kb if value > 0]
    if not usable:
        msg = "a proposal needs at least one measured VmPeak"
        raise ValueError(msg)
    return cap_mib_over(max(usable), PROPOSAL_FACTOR)


def index_size_cap(bytes_per_page: Iterable[float]) -> int:
    """MAX_INDEX_BYTES in MiB: INDEX_FACTOR x the largest index per page x INDEX_PAGES, up to the 64 MiB grid."""
    usable = [value for value in bytes_per_page if value > 0]
    if not usable:
        msg = "an index cap needs a measured index size"
        raise ValueError(msg)
    return round_up_mib(math.ceil(INDEX_FACTOR * max(usable) * INDEX_PAGES / MIB), INDEX_GRID_MIB)


def index_bytes(directory: Path) -> int:
    """The bytes of every file below directory, 0 when it does not exist."""
    if not directory.is_dir():
        return 0
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


def image_ref_count(data: bytes) -> int:
    """Picture references of the shown parts of a DOCX (a:blip r:embed, v:imagedata) or an ODT (draw:image)."""
    from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned

    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False, remove_blank_text=False)
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as error:
        msg = "no DOCX or ODT: not a ZIP package"
        raise ValueError(msg) from error
    with archive:
        names = [name for name in archive.namelist() if _SHOWN_PARTS.match(name)]
        if "word/document.xml" not in names and "content.xml" not in names:
            msg = "no DOCX or ODT: neither word/document.xml nor content.xml"
            raise ValueError(msg)
        count = 0
        for name in names:
            root = etree.fromstring(archive.read(name), parser)
            for element in root.iter(_BLIP, _IMAGEDATA, _DRAW_IMAGE):
                if element.tag != _BLIP or element.get(_EMBED) is not None:
                    count += 1
    return count


def image_dropped(xml_refs: int, pdf_images: int) -> bool:
    """The cheap AR-02-10 signal: the preview PDF places fewer pictures than the XML references."""
    return pdf_images < xml_refs


def false_alarms(pairs: Mapping[str, tuple[int, int]]) -> dict[str, Any]:
    """How many files of a corpus the signal fires on (xml references, pdf placements per file)."""
    signal = sum(1 for refs, images in pairs.values() if image_dropped(refs, images))
    files = len(pairs)
    return {
        "files": files,
        "signal": signal,
        "share": round(signal / files, 4) if files else None,
        "word": DROPPED_SIGNAL,
    }


def ocr_candidates(pages: Mapping[str, Iterable[int]], limit: int = OCR_PAGE_LIMIT) -> list[tuple[str, int]]:
    """At most limit (file, page) pairs, by file name and then page: a fixed choice that never reads content."""
    pairs = sorted((name, page) for name, numbers in pages.items() for page in numbers)
    return pairs[:limit]


def median_ms(values: Iterable[int]) -> int:
    """The median of measured durations in ms, rounded to whole ms."""
    measured = list(values)
    if not measured:
        msg = "no measured run for a median"
        raise ValueError(msg)
    return round(statistics.median(measured))


def ocr_projection(child_ms: int, start_ms: int, pages: int = PROJECTION_PAGES) -> dict[str, Any]:
    """A projection, never a measurement: pages OCR children at the median duration of one (its start included)."""
    if child_ms <= 0:
        msg = "a projection needs a measured OCR child"
        raise ValueError(msg)
    return {
        "pages": pages,
        "child_ms": child_ms,
        "start_ms": start_ms,
        "projected_s": round(pages * child_ms / 1000),
        "start_s": round(pages * start_ms / 1000),
        "start_share": round(start_ms / child_ms, 4),
        "is_projection": True,
    }


def fuzzy_hit(text: str, needle: str, max_edits: int = OCR_EDITS) -> tuple[int, int, int] | None:
    """The best substring of text within max_edits edits of needle, casefolded: (start, end, edits), or None.

    Sellers' approximate search: one column of edit costs per text position,
    with the start of the best path carried along. A tie at the next position
    with the same start extends the hit, so a substituted last glyph is part of it.
    """
    pattern = needle.casefold()
    folded = text.casefold()
    size = len(pattern)
    if not size or not folded:
        return None
    cost = list(range(size + 1))
    start = [0] * (size + 1)
    best: tuple[int, int, int] | None = None
    for j, char in enumerate(folded, 1):
        new_cost = [0] * (size + 1)
        new_start = [j] * (size + 1)
        for i in range(1, size + 1):
            options = (
                (cost[i - 1] + (pattern[i - 1] != char), start[i - 1]),
                (cost[i] + 1, start[i]),
                (new_cost[i - 1] + 1, new_start[i - 1]),
            )
            new_cost[i], new_start[i] = min(options, key=lambda option: option[0])
        cost, start = new_cost, new_start
        edits = cost[size]
        if edits > max_edits:
            continue
        if best is None or edits < best[2] or (edits == best[2] and start[size] == best[0] and j == best[1] + 1):
            best = (start[size], j, edits)
    return best


def box_inside(box: tuple[float, float, float, float], rect: tuple[float, float, float, float]) -> bool:
    """Whether the centre of a box with an area lies in rect (OCR boxes grow over a border by a pixel or two)."""
    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        return False
    x = (x0 + x1) / 2
    y = (y0 + y1) / 2
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def special_chars(text: str) -> dict[str, int]:
    """The special code points in text as U+XXXX with their count: never the text itself."""
    found: dict[str, int] = {}
    for char in text:
        if char in _SPECIAL:
            key = f"U+{ord(char):04X}"
            found[key] = found.get(key, 0) + 1
    return dict(sorted(found.items()))


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def _raw_marker(node: ast.AST, tainted: set[str]) -> bool:
    """Whether node holds a marker outside a fingerprint call: MARKERS[...], marker(...) or a tainted name."""
    if isinstance(node, ast.Call) and _call_name(node) == _SAFE_CALL:
        return False
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == _MARKER_TABLE:
        return True
    if isinstance(node, ast.Call) and _call_name(node) == _MARKER_CALL:
        return True
    if isinstance(node, ast.Name) and node.id in tainted:
        return True
    return any(_raw_marker(child, tainted) for child in ast.iter_child_nodes(node))


def _tainted_names(tree: ast.AST) -> set[str]:
    """Names that are given a marker anywhere in the module, to a fixed point."""
    tainted: set[str] = set()
    while True:
        before = len(tainted)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
                if not _raw_marker(node.value, tainted):
                    continue
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    tainted.update(name.id for name in ast.walk(target) if isinstance(name, ast.Name))
        if len(tainted) == before:
            return tainted


def marker_leaks(source: str) -> list[str]:
    """Every assert message and every call in _SINKS that carries a marker not wrapped in fingerprint()."""
    tree = ast.parse(source)
    tainted = _tainted_names(tree)
    leaks: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert) and node.msg is not None and _raw_marker(node.msg, tainted):
            leaks.append(f"line {node.lineno}: assert message")
        if isinstance(node, ast.Call) and _call_name(node) in _SINKS:
            values = [*node.args, *(keyword.value for keyword in node.keywords)]
            if any(_raw_marker(value, tainted) for value in values):
                leaks.append(f"line {node.lineno}: {_call_name(node)}()")
    return leaks
