"""Container proofs and profile measurements of phase 3 (plan 03-14, DOC-01 to DOC-04).

OCR and LibreOffice exist only in the image (03-RESEARCH.md, Environment
Availability), and the limits of a profile are measured, never estimated
(CLAUDE.md). Every child runs in its product jail through child.run_child
with its own profile; the parent reads /proc of the child (tests/proc_sample.py
PeakSampler, the pattern of 02-28 and 02-41: in the jail a child cannot read
its own /proc). The children are started from a second name of the
interpreter (sampled_interpreter of 02-28), so the comm of the measured child
differs from pytest and from the server.

Proofs (gates):

* test_l_03_ocr_finds_text_in_pdf_image: the marker that stands only as pixels
  of an image XObject and of an inline image reaches the index with origin ocr
  after the OCR child, at most one edit away, and every box of its characters
  lies in an image rectangle of the page (get_image_info checks the place,
  never the text). Counter check: the same index before the OCR child does not
  hold the marker. Success criterion 4.
* test_l_03_ocr_bitmap: the block letter file (stroke font since 03-15, no Pillow) the same
  way; found with no edit at all, or this run is red: the OCR proof of
  ci/hints.sh (03-15) searches the exact canary in the index.
* test_l_03_ocr_through_preview_docx_odt: a picture in a DOCX and in an ODT
  through the real product path (pre-check, sanitizer, soffice, render, index,
  OCR, tests/product_path.py), the marker with origin ocr in the OCR unit of a
  preview page (D-03-05).
* test_l_03_libreoffice_ligatures_and_soft_hyphens: an ODT in Carlito, the
  font LibreOffice sets ligature glyphs in (measured 16.12.2026 in the test
  image: ToUnicode entries with two and three code points for ff, fl, ffi and
  ffl; Liberation Serif and Caladea got none), once in a wide line and once in
  a column so narrow that every soft hyphen breaks the line. LibreOffice drops
  a soft hyphen that does not break and writes U+00AD for one that does; MuPDF
  gives a ligature glyph as its letters, the first with the box of the glyph
  and the others with width 0. The name is found through normalize.search, the
  raw span holds every U+00AD that LibreOffice wrote, and every box of the hit
  lies in the union of its line, which has an area (success criterion 2 on
  real engine output). Counter check with pikepdf (qpdf), not MuPDF: the
  ligature glyphs really are in the PDF.

Measurements (record_measurement, artifact sandbox-measurements-<arch>):

* l_03_index_profile: every file of the real corpus (PII_REAL_CORPUS, and
  PII_REAL_DERIVED for DOCX and ODT with the preview of the soffice child) and
  of the fixtures: pages, VmPeak, VmHWM, duration, index bytes in total and per
  page, OCR candidate pages, word; plus the maximum of this architecture.
  Files over MAX_PAGES are measured and named (over_max_pages), but stay out of
  the ladder and the proposals: the product refuses them before indexing.
* l_03_index_ladder and l_03_index_capped: the ladder 1.25, 1.5 and 2 x the
  highest VmPeak over probes/as_cap.py, and the counter check, which has to
  fail. A rung over the cap of the profile cannot run (the probe only lowers a
  hard limit, 02-28) and is named over_product_cap; the gate is then the
  product run under the cap of the profile. The counter check is no longer one
  fixed value but the walk down CAPPED_RUNGS until a cap really stops the
  child (plan 03-17, AR-03-08): one line per rung, and the rung that bit is the
  measured value (bit, rungs, tried).
* l_03_index_size: the proposal for MAX_INDEX_BYTES, 2 x the largest index per
  page x 300 pages on the 64 MiB grid, beside the value of today.
* l_03_ocr_start: an OCR child on an empty page, 10 times, the median (the
  start cost of one child; open question 6 of the research, one child per page
  or bundles, goes to the owner in 03-17).
* l_03_ocr_profile: every OCR candidate page of the fixtures and up to 40 of
  the real corpus (sorted by file name and page, never chosen by content):
  VmPeak, duration, words, verdict. The OCR child loads the whole index in
  _next_uid before it appends, so its peak grows with the index of the file
  (handover of 03-13); the pages run in order on the same index, as in the
  product.
* l_03_ocr_ladder and l_03_ocr_capped: the ladder on the page with the highest
  VmPeak, each rung on a copy of the index, and the same counter check down
  CAPPED_RUNGS. A child that dies after append_unit leaves its unit in the index
  while the runner reports image_text_unread (handover of 03-13): unit_left
  says whether that happened in the control.
* l_03_ocr_projection: 300 image pages at the median duration of one OCR
  child of the real corpus, named as a projection.
* l_03_render_all: the render child on the longest document of the corpus up
  to 300 pages: duration against its wall clock of 60 s, VmPeak against 1 GiB,
  the sum of the PNG sizes.
* l_03_image_dropped: for the hint "picture dropped by LibreOffice" (AR-02-10,
  deferred) only the count: picture references in the XML against picture
  placements in the preview PDF, (a) for the EMF bomb of 02-34 as DOCX,
  (b) for every DOCX and ODT of the real corpus, and how many of those the
  signal fires on although nothing was dropped. Nothing is detected in the
  product.
* l_03_ocmd: the OCMD fixture (assumption A7) through the index child: found,
  and marked as hidden layer.
* l_03_ligatures: what LibreOffice wrote in the ligature test, as code points
  and counts.

No measurement and no message carries document text: words, numbers, code
points and the fingerprint of a marker (tests/index_markers.py; the AST gate
marker_leaks in test_container_index_helpers.py holds that for this file).

What only later phases can measure: the detection on OCR text (the recognizer
of phase 5 and later runs on the index stream, so the effect of OCR errors on
the recall is open), and scanned pages without any text layer, whose OCR
quality and duration belong to phase 12; the pages here are born digital with
pictures.

Lines in the job log, in the house format of the AR measurements:

    AR-MEASURE ar=L-03 key=<key> name=value ...
"""

import ast
import asyncio
import io
import json
import math
import os
import re
import shutil
import statistics
import sys
import time
import zipfile
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.config import TESSDATA
from pii_redaction_backend.index import store
from pii_redaction_backend.index.model import INDEX_DIR, Origin, Visibility
from pii_redaction_backend.index.normalize import search
from pii_redaction_backend.intake.limits import MAX_PAGES
from pii_redaction_backend.resources import hardware
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper
from pii_redaction_backend.workers import child, soffice
from pii_redaction_backend.workers.index_ocr import answer_name
from tests import product_path
from tests.conftest import record_measurement
from tests.index_markers import fingerprint, marker
from tests.proc_sample import PeakSampler
from tests.test_container_ar_risks import _say, measure_line
from tests.test_container_detect_memory import (
    AS_CAP,
    KIB,
    LADDER_FACTORS,
    MIB,
    OVER_PRODUCT_CAP,
    _end_of,
    _interpreter,
    cap_mib_over,
    comm_of_path,
    round_up_mib,
    rung_runs,
)
from tests.test_container_detect_memory import ladder_caps_mib as ladder_caps

pytestmark = [pytest.mark.container, pytest.mark.linux]

# The factor of the proposal (the pattern of 02-28): the grid step over 1.5 x the highest VmPeak.
PROPOSAL_FACTOR: Final = 1.5
# MAX_INDEX_BYTES: twice the largest measured index per page, for the 300 pages of the product limit.
INDEX_PAGES: Final = 300
INDEX_FACTOR: Final = 2
INDEX_GRID_MIB: Final = 64
# OCR candidates of the real corpus: at most this many, chosen by file name and page, never by content.
OCR_PAGE_LIMIT: Final = 40
# Candidate pages of the real corpus without any picture (filled paths only): a few, for their duration.
VECTOR_PAGE_LIMIT: Final = 10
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
# Calls that hand their text on: a marker inside them is still a marker.
_TEXT_CALLS: Final = frozenset({"str", "repr", "format", "join", "upper", "lower", "casefold", "strip", "replace"})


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


def candidate_shares(data: Mapping[str, Any]) -> dict[str, Any]:
    """The candidate list of 03-07 (index/candidates.json) as counts: paragraphs with one, several, no candidate."""
    paragraphs = data.get("paragraphs")
    if not isinstance(paragraphs, list):
        msg = "no candidate list: paragraphs missing"
        raise ValueError(msg)
    counts = [len(entry[3]) if isinstance(entry, list) and len(entry) == 4 else 0 for entry in paragraphs]
    return {
        "paragraphs": len(counts),
        "one": sum(1 for n in counts if n == 1),
        "several": sum(1 for n in counts if n > 1),
        "none": sum(1 for n in counts if n == 0),
        "unmatched": data.get("unmatched"),
        "too_short": data.get("too_short"),
        "ambiguous": data.get("ambiguous"),
    }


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
    if isinstance(node, ast.Call) and _call_name(node) not in _TEXT_CALLS | _SINKS:
        # Any other call gives a value of its own (a hit, a count, an index), never the marker itself.
        return False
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


# -- the container part ----------------------------------------------------------------------------

GAP: Final = "L-03"
DASH: Final = "-"
OK: Final = "ok"
FIXTURES_ENV: Final = "PII_INDEX_FIXTURES"
REAL_CORPUS_ENV: Final = "PII_REAL_CORPUS"
REAL_DERIVED_ENV: Final = "PII_REAL_DERIVED"
MANIFEST: Final = "manifest.json"
INDEX_MODULE: Final = "pii_redaction_backend.workers.index"
OCR_MODULE: Final = "pii_redaction_backend.workers.index_ocr"
RENDER_MODULE: Final = "pii_redaction_backend.workers.render"
INDEX_CAP: Final = PROFILES["index"].address_space
OCR_CAP: Final = PROFILES["index_ocr"].address_space
RENDER_PROFILE: Final = PROFILES["render"]
# The dpi of the runner (runner.RENDER_DPI); the render child gets it as an argument.
RENDER_DPI: Final = 120
# The counter check of both ladders: a cap so small that the child has to give up, which is what
# proves the apparatus can see an abort at all. Until 17.12.2026 this was the single value 256 MiB
# (the grid step of 02-24) with the comment "far under any measured peak". The measurement of run
# 49964376278 showed that it is not far under anything: on the index child of real/1800107.pdf the
# cap of 262144 KiB met a VmPeak of 259352 KiB on amd64 (abort) and of 261788 KiB on arm64, which
# is 356 KiB under the cap, so there the child ran through and the test was red (AR-03-08). The
# counter check sat on the edge and its outcome depended on the architecture. It now walks down
# until it really bites, and the first biting rung is a measured value, not a guess. That it must
# bite somewhere is certain: resident memory can never exceed the address space, and the same runs
# measured a VmHWM of 220344 KiB (amd64) and 220052 KiB (arm64), so a rung under 215 MiB cannot be
# survived by this work.
CAPPED_RUNGS: Final = (256, 192, 128, 96)
START_REPEATS: Final = 10
# The cases of 03-01 whose marker stands only as pixels of a PDF image.
PDF_OCR_CASES: Final = ("pdf_ocr_image", "pdf_ocr_inline")
BITMAP_CASE: Final = "pdf_ocr_bitmap"
OFFICE_OCR_CASES: Final = ("docx_image", "odt_image")
OCMD_CASE: Final = "pdf_hidden_ocmd"
# Job ids of this module, apart from the other container modules (990_200 to 991_100 are taken).
JOBS: Final[Mapping[str, int]] = {
    "preview": 993_000,
    "product": 993_500,
    "ligatures": 993_600,
    "dropped": 993_700,
}
FORMATS: Final[Mapping[str, str]] = {".pdf": "pdf", ".docx": "docx", ".odt": "odt"}
_OCR_ORIGIN: Final = store.ORIGINS.index(Origin.OCR)
_HIDDEN_LAYER: Final = int(Visibility.HIDDEN_LAYER)
type Rect = tuple[float, float, float, float]


def measured(key: str, fields: Mapping[str, object]) -> str:
    """One greppable line of this plan, in the house format of the AR measurements."""
    return measure_line(GAP, {"key": key, **fields})


@dataclass(frozen=True, slots=True)
class Run:
    """How one jailed child ended and what /proc showed of it."""

    end: str
    exit: int | None
    signal: int | None
    ms: int
    vmpeak_kb: int
    vmhwm_kb: int
    samples: int
    as_limit: str
    processes_peak: int
    tail: str

    def fields(self) -> dict[str, Any]:
        return {
            "end": self.end,
            "exit": self.exit,
            "signal": self.signal,
            "ms": self.ms,
            "vmpeak_kb": self.vmpeak_kb,
            "vmhwm_kb": self.vmhwm_kb,
            "samples": self.samples,
            "as_limit": self.as_limit,
            "processes_peak": self.processes_peak,
        }


async def _jailed(
    module: str,
    args: list[str],
    *,
    profile: str,
    work: Path,
    read: tuple[str, ...],
    cap_mib: int | None = None,
) -> Run:
    """One child of this package in the jail of profile, sampled through /proc, optionally behind as_cap."""
    interpreter = _interpreter()
    command = [interpreter, "-I", "-m", module, *args]
    if cap_mib is not None:
        command = [sys.executable, "-I", str(AS_CAP), str(cap_mib * MIB), *command]
    started = time.monotonic()
    with PeakSampler(comm=comm_of_path(interpreter)) as sampler:
        end = await _end_of(command, work, timeout_s=PROFILES[profile].wall_s, read=read, profile=profile)
    exit_code, signal = end["exit"], end["signal"]
    return Run(
        end=str(end["end"]),
        exit=exit_code if isinstance(exit_code, int) else None,
        signal=signal if isinstance(signal, int) else None,
        ms=round((time.monotonic() - started) * 1000),
        vmpeak_kb=sampler.vmpeak_kb,
        vmhwm_kb=sampler.vmhwm_kb,
        samples=sampler.samples,
        as_limit=",".join(sorted(sampler.as_limits)) or DASH,
        processes_peak=sampler.processes_peak,
        tail=str(end["tail"]),
    )


def _json_any(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return None


def _json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


@dataclass(slots=True)
class Indexed:
    """One file through soffice (DOCX, ODT) and the index child, with the folder the index stays in."""

    name: str
    origin: str
    fmt: str
    source: Path
    work: Path
    shown: Path | None = None
    pages: int | None = None
    preview_word: str = DASH
    preview_ms: int | None = None
    run: Run | None = None
    answer: dict[str, Any] | None = None
    index_bytes: int = 0
    ocr_pages: list[int] = field(default_factory=list)
    # DOCX and ODT: the candidate list XML paragraph to preview span as counts (material for 03-17 and Phase 7).
    candidates: dict[str, Any] | None = None

    @property
    def word(self) -> str:
        if self.shown is None:
            return f"preview_{self.preview_word}"
        if self.run is None:
            return "not_run"
        if self.run.end != OK:
            return self.run.end
        return OK if self.answer is not None and self.answer.get("verdict") == OK else "no_answer"

    @property
    def eligible(self) -> bool:
        """Indexed, and a file the product would index at all (MAX_PAGES)."""
        return self.word == OK and self.pages is not None and self.pages <= MAX_PAGES

    def entry(self) -> dict[str, Any]:
        per_page = round(self.index_bytes / self.pages) if self.pages and self.index_bytes else None
        return {
            "origin": self.origin,
            "format": self.fmt,
            "word": self.word,
            "pages": self.pages,
            "over_max_pages": self.pages is not None and self.pages > MAX_PAGES,
            "preview": self.preview_word,
            "preview_ms": self.preview_ms,
            **(self.run.fields() if self.run else {}),
            "index_bytes": self.index_bytes,
            "bytes_per_page": per_page,
            "ocr_candidates": len(self.ocr_pages),
            "chars": self.answer.get("chars") if self.answer else None,
            "units": self.answer.get("units") if self.answer else None,
            "candidates": self.candidates,
        }


_INDEXED: dict[str, Indexed] = {}


@pytest.fixture(scope="module")
def workspace(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("index-measure")


def _fixtures() -> Path:
    root = os.environ.get(FIXTURES_ENV, "")
    if not root or not (Path(root) / f"{BITMAP_CASE}.pdf").is_file():
        pytest.fail(f"{FIXTURES_ENV} names no folder of ci/make_index_fixtures.py (sandbox.yml makes and mounts it)")
    return Path(root)


def _manifest(variable: str) -> tuple[Path, list[dict[str, Any]]]:
    root = os.environ.get(variable, "")
    path = Path(root) / MANIFEST
    if not root or not path.is_file():
        pytest.fail(f"{variable} names no folder with {MANIFEST} (sandbox.yml fetches and mounts it)")
    files = json.loads(path.read_text(encoding="utf-8")).get("files")
    if not isinstance(files, list) or not files:
        pytest.fail(f"{MANIFEST} of {variable} lists no file")
    return Path(root), files


def corpus_files() -> list[tuple[str, Path]]:
    """(origin, path) of every fixture and every file of the real corpus, in a fixed order."""
    fixtures = _fixtures()
    files = [("fixture", path) for path in sorted(fixtures.iterdir()) if path.suffix in FORMATS]
    root, originals = _manifest(REAL_CORPUS_ENV)
    files += [("real", root / entry["name"]) for entry in originals]
    derived, conversions = _manifest(REAL_DERIVED_ENV)
    files += [("derived", derived / entry["name"]) for entry in conversions if entry.get("result") == OK]
    return files


async def _preview(source: Path, outdir: Path, job_id: int) -> tuple[Path | None, str, int]:
    """The LibreOffice preview of source by the product soffice child, or the word of its end."""
    become_subreaper()
    started = time.monotonic()
    word = OK
    pdf: Path | None = None
    try:
        pdf = await soffice.convert(source, outdir, str(job_id))
    except child.ChildTimeout:
        word = "timeout"
    except child.ChildFailed as failed:
        word = f"signal:{failed.signal}" if failed.signal is not None else f"exit:{failed.exit_code}"
    except soffice.ConversionFailed:
        word = "no_pdf"
    return pdf, word, round((time.monotonic() - started) * 1000)


def staged(source: Path, work: Path) -> Path:
    """A copy of source in the work folder as src.<suffix>, the way the runner fetches a file (src.<fmt>).

    The children read the copy, never the mount: a jailed child read nothing from the read only
    bind mount of Docker Desktop (exit 2 in the local run of 16.12.2026) while the same file in the
    work folder went through, and the product never reads a source outside its job folder either.
    """
    target = work / f"src{source.suffix}"
    shutil.copyfile(source, target)
    return target


def _page_count(pdf: Path) -> int | None:
    import pymupdf

    try:
        with pymupdf.open(pdf) as document:
            return document.page_count
    except Exception:  # a PDF MuPDF cannot open has no page count; the word of the run says the rest
        return None


def _index_args(item: "Indexed", outdir: Path) -> tuple[list[str], tuple[str, ...]]:
    if item.fmt == "pdf":
        return [str(item.source), "pdf", "-", str(outdir)], (str(item.source),)
    assert item.shown is not None
    return [str(item.source), item.fmt, str(item.shown), str(outdir)], (str(item.source), str(item.shown))


async def _index_one(origin: str, source: Path, workspace: Path, number: int) -> Indexed:
    """Preview (DOCX, ODT) and index of one file, measured; memoised for the whole module."""
    key = f"{origin}/{source.name}"
    if key in _INDEXED:
        return _INDEXED[key]
    fmt = FORMATS[source.suffix]
    work = workspace / f"index-{number}"
    work.mkdir()
    copy = await asyncio.to_thread(staged, source, work)
    item = Indexed(name=source.name, origin=origin, fmt=fmt, source=copy, work=work)
    if fmt == "pdf":
        item.shown = copy
    else:
        item.shown, item.preview_word, item.preview_ms = await _preview(
            copy, workspace / f"preview-{number}", JOBS["preview"] + number
        )
    if item.shown is not None:
        item.pages = _page_count(item.shown)
        args, read = _index_args(item, work)
        item.run = await _jailed(INDEX_MODULE, args, profile="index", work=work, read=read)
        item.answer = _json(work / "hints.json")
        item.index_bytes = index_bytes(work / INDEX_DIR)
        pages = item.answer.get("ocrPages") if item.answer else None
        item.ocr_pages = [page for page in pages if isinstance(page, int)] if isinstance(pages, list) else []
        listed = await asyncio.to_thread(_json_any, work / INDEX_DIR / "candidates.json")
        item.candidates = candidate_shares(listed) if fmt != "pdf" and isinstance(listed, dict) else None
    _INDEXED[key] = item
    return item


async def _index_all(workspace: Path) -> list[Indexed]:
    return [await _index_one(origin, path, workspace, n) for n, (origin, path) in enumerate(corpus_files())]


async def _ocr(
    shown: Path, page: int, outdir: Path, *, cap_mib: int | None = None
) -> tuple[Run, dict[str, Any] | None]:
    """One OCR child on page of the shown PDF, appending to the index in outdir."""
    run = await _jailed(
        OCR_MODULE,
        [str(shown), str(page), str(outdir)],
        profile="index_ocr",
        work=outdir,
        read=(str(shown), TESSDATA),
        cap_mib=cap_mib,
    )
    return run, _json(outdir / answer_name(page))


def _ocr_word(run: Run, answer: Mapping[str, Any] | None) -> str:
    if run.end != OK:
        return run.end
    if answer is None:
        return "no_answer"
    return OK if answer.get("verdict") == OK else f"verdict_{answer.get('verdict')}"


def _image_rects(pdf: Path, page: int | None) -> list[Rect]:
    """The rectangles of the images of a page, in the unrotated page space of the index boxes."""
    import pymupdf

    if page is None:
        return []
    with pymupdf.open(pdf) as document:
        rects: list[Rect] = []
        for info in document[page - 1].get_image_info():
            x0, y0, x1, y1 = (float(value) for value in info["bbox"])
            rects.append((x0, y0, x1, y1))
        return rects


def _image_pages(pdf: Path) -> set[int]:
    """The pages of a PDF that place at least one picture (place only, never content)."""
    import pymupdf

    with pymupdf.open(pdf) as document:
        return {number + 1 for number in range(document.page_count) if document[number].get_image_info()}


def _placements(pdf: Path) -> int:
    """Every picture placement of a PDF, inline images included."""
    import pymupdf

    with pymupdf.open(pdf) as document:
        return sum(len(page.get_image_info()) for page in document)


def _box(unit: store.Unit, i: int) -> Rect:
    x0, y0, x1, y1 = unit.box[4 * i : 4 * i + 4]
    return (float(x0), float(y0), float(x1), float(y1))


@dataclass(frozen=True, slots=True)
class OcrHit:
    """Where OCR put a marker: edits, origin of every character, and how many boxes lie in an image."""

    found: bool = False
    edits: int | None = None
    page: int | None = None
    all_ocr: bool = False
    boxes: int = 0
    inside: int = 0
    units: int = 0
    # The edits of the best substring of any OCR unit, without a limit: how far a miss was.
    best_edits: int | None = None


def find_in_ocr(index: store.Index, needle: str, pdf: Path | None) -> OcrHit:
    """The marker in the OCR units of an index, at most OCR_EDITS edits away, with origin and place of every box."""
    ocr_units = [unit for unit in index.units if unit.kind == store.UnitKind.OCR]
    for unit in ocr_units:
        text = unit.text()
        hit = fuzzy_hit(text, needle)
        if hit is None:
            continue
        start, end, edits = hit
        boxes = [_box(unit, i) for i in range(start, end) if not text[i].isspace()]
        rects = _image_rects(pdf, unit.page) if pdf is not None else []
        inside = sum(1 for box in boxes if any(box_inside(box, rect) for rect in rects))
        all_ocr = all(unit.origin[i] == _OCR_ORIGIN for i in range(start, end))
        return OcrHit(True, edits, unit.page, all_ocr, len(boxes), inside, len(ocr_units), edits)
    best = [hit[2] for unit in ocr_units if (hit := fuzzy_hit(unit.text(), needle, len(needle))) is not None]
    return OcrHit(units=len(ocr_units), best_edits=min(best) if best else None)


def _nowhere(index: store.Index, needle: str) -> bool:
    """The counter check: no unit of the index holds the marker within OCR_EDITS edits."""
    return all(fuzzy_hit(unit.text(), needle) is None for unit in index.units)


async def _load(directory: Path) -> store.Index | None:
    if not await asyncio.to_thread(directory.is_dir):
        return None
    return await asyncio.to_thread(store.load, directory)


# -- proofs: OCR of a picture in a PDF -------------------------------------------------------------


async def _pdf_ocr_case(case: str, tmp_path: Path) -> tuple[dict[str, Any], OcrHit]:
    """Index child, counter check, OCR child on every candidate page, then the search in the OCR units."""
    source = await asyncio.to_thread(staged, _fixtures() / f"{case}.pdf", tmp_path)
    needle = marker(case)
    item = Indexed(name=source.name, origin="fixture", fmt="pdf", source=source, work=tmp_path, shown=source)
    args, read = _index_args(item, tmp_path)
    index_run = await _jailed(INDEX_MODULE, args, profile="index", work=tmp_path, read=read)
    answer = _json(tmp_path / "hints.json") or {}
    pages = [page for page in answer.get("ocrPages", []) if isinstance(page, int)]
    before = await _load(tmp_path / INDEX_DIR)
    absent_before = before is not None and _nowhere(before, needle)
    words: list[str] = []
    found_words = 0
    for page in pages:
        run, ocr_answer = await _ocr(source, page, tmp_path)
        words.append(_ocr_word(run, ocr_answer))
        found_words += int(ocr_answer.get("words", 0)) if ocr_answer else 0
    after = await _load(tmp_path / INDEX_DIR)
    hit = find_in_ocr(after, needle, source) if after is not None else OcrHit()
    fields: dict[str, Any] = {
        "case": case,
        "marker": fingerprint(needle),
        "index": index_run.end,
        "ocr_pages": len(pages),
        "ocr_words": ",".join(words) or DASH,
        "words": found_words,
        "absent_before_ocr": absent_before,
        "found": hit.found,
        "edits": hit.edits,
        "best_edits": hit.best_edits,
        "marker_chars": len(needle),
        "all_origin_ocr": hit.all_ocr,
        "boxes": hit.boxes,
        "boxes_in_image": hit.inside,
        "ocr_units": hit.units,
    }
    return fields, hit


@pytest.mark.parametrize("case", PDF_OCR_CASES)
async def test_l_03_ocr_finds_text_in_pdf_image(case: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    fields, hit = await _pdf_ocr_case(case, tmp_path)
    line = measured(f"l_03_ocr_{case}", fields)
    _say(capsys, line)
    record_measurement(f"l_03_ocr_{case}", fields)
    assert fields["index"] == OK, line
    assert fields["ocr_pages"] >= 1, f"{line}: the index did not name the picture page as an OCR candidate"
    # Counter check without OCR: the marker is only pixels, so only the OCR child can bring it.
    assert fields["absent_before_ocr"], f"{line}: the marker was in the index before any OCR ran"
    assert hit.found, f"{line}: OCR did not read the marker {fingerprint(marker(case))}"
    assert hit.all_ocr, line
    assert hit.boxes > 0, line
    assert hit.inside == hit.boxes, f"{line}: a box of the marker lies outside every image of the page"


async def test_l_03_ocr_bitmap(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The block letter file: ci/hints.sh (03-15) searches the exact canary in the index, so no edit is allowed."""
    fields, hit = await _pdf_ocr_case(BITMAP_CASE, tmp_path)
    line = measured("l_03_ocr_bitmap", fields)
    _say(capsys, line)
    record_measurement("l_03_ocr_bitmap", fields)
    assert fields["index"] == OK, line
    assert fields["absent_before_ocr"], line
    assert hit.found, f"{line}: the block letters were not read with at most {OCR_EDITS} edit"
    assert hit.edits is not None
    assert hit.edits == 0, f"{line}: ci/hints.sh needs the canary read without an edit"
    assert hit.all_ocr, line
    assert hit.inside == hit.boxes, line


# -- proofs: OCR of a picture in DOCX and ODT over the preview ----------------------------------------


@dataclass(slots=True)
class KeepPreview:
    """soffice.convert as the runner calls it, keeping a copy of the preview the runner removes later."""

    target: Path
    copy: Path | None = None

    async def __call__(self, src: Path, outdir: Path, job_id: str, *args: Any) -> Path:
        pdf = await soffice.convert(src, outdir, job_id, *args)
        shutil.copyfile(pdf, self.target)
        self.copy = self.target
        return pdf


@pytest.mark.parametrize("case", OFFICE_OCR_CASES)
async def test_l_03_ocr_through_preview_docx_odt(case: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The whole product path; the index stays in the work folder of a job that ends in review."""
    assert become_subreaper()
    suffix = ".docx" if case.startswith("docx") else ".odt"
    source = _fixtures() / f"{case}{suffix}"
    needle = marker(case)
    job_id = JOBS["product"] + OFFICE_OCR_CASES.index(case)
    keep = KeepPreview(tmp_path / "preview-copy.pdf")
    run = await product_path.run_product(source, job_id, tmp_path, keep)
    index = await _load(tmp_path / "work" / str(job_id) / INDEX_DIR)
    hit = OcrHit()
    elsewhere = False
    on_preview = False
    if index is not None:
        not_ocr = [unit for unit in index.units if unit.kind != store.UnitKind.OCR]
        elsewhere = any(fuzzy_hit(unit.text(), needle) is not None for unit in not_ocr)
        # The runner removes the preview with the sources; KeepPreview copied it, so the place of every
        # box is checked against the images of the very PDF the OCR child read.
        hit = find_in_ocr(index, needle, keep.copy)
        on_preview = hit.page in {page.n for page in index.pages}
    fields: dict[str, Any] = {
        "case": case,
        "marker": fingerprint(needle),
        "result": run.result,
        "reason": run.reason,
        "stages": ",".join(run.stages),
        "format": index.fmt if index is not None else None,
        "found": hit.found,
        "edits": hit.edits,
        "all_origin_ocr": hit.all_ocr,
        "on_preview_page": on_preview,
        "outside_ocr_unit": elsewhere,
        "boxes": hit.boxes,
        "boxes_in_image": hit.inside,
        "ocr_units": hit.units,
    }
    line = measured(f"l_03_ocr_{case}", fields)
    _say(capsys, line)
    record_measurement(f"l_03_ocr_{case}", fields)
    assert run.result == "review", line
    assert "reading_images" in run.stages, line
    assert index is not None, line
    # Counter check: the picture is the only place of the marker.
    assert not elsewhere, f"{line}: the marker {fingerprint(needle)} stands outside the OCR unit"
    assert hit.found, f"{line}: OCR over the preview did not read the marker {fingerprint(needle)}"
    assert hit.all_ocr, line
    assert on_preview, line
    assert hit.boxes > 0, line
    assert hit.inside == hit.boxes, f"{line}: a box of the marker lies outside every image of the preview page"


# -- proof: ligatures and soft hyphens in a real LibreOffice export ----------------------------------

SHY: Final = chr(0x00AD)
# Two invented names, split into the syllables a soft hyphen separates. Carlito sets ffi and ffl.
FORENAME: Final = ("Raffi", "nelle")
SURNAME: Final = ("Pflau", "mer", "schaffl", "inger")
LIGATURE_FONT: Final = "Carlito"
# Left margin of the narrow paragraph: only one syllable fits a line, so every soft hyphen breaks it
# (measured 16.12.2026 in the test image at 16 pt).
NARROW_MARGIN_CM: Final = 15.0
_ODT_HEAD: Final = (
    'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
    'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
    'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
    'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" office:version="1.3"'
)
_ODT_MANIFEST: Final = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
    '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
    '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>'
    "</manifest:manifest>"
)
_TOUNICODE_MULTI: Final = re.compile(rb"<[0-9A-Fa-f]{2,4}>\s*<((?:[0-9A-Fa-f]{4}){2,})>")


def ligature_odt() -> bytes:
    """An ODT in Carlito: the name in a wide line and in a column where every soft hyphen breaks."""
    name = f"{SHY.join(FORENAME)} {SHY.join(SURNAME)}"
    styles = "".join(
        f'<style:style style:name="P{n}" style:family="paragraph">'
        f'<style:paragraph-properties fo:margin-left="{margin}cm"/>'
        f'<style:text-properties style:font-name="{LIGATURE_FONT}" fo:font-size="16pt" fo:language="de" '
        f'fo:country="DE"/></style:style>'
        for n, margin in enumerate((0, NARROW_MARGIN_CM))
    )
    content = (
        f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {_ODT_HEAD}>'
        f'<office:font-face-decls><style:font-face style:name="{LIGATURE_FONT}" '
        f"svg:font-family=\"'{LIGATURE_FONT}'\"/></office:font-face-decls>"
        f"<office:automatic-styles>{styles}</office:automatic-styles><office:body><office:text>"
        f'<text:p text:style-name="P0">Vermerk offiziell {name} Aktenlage</text:p>'
        f'<text:p text:style-name="P1">Vermerk offiziell {name} Aktenlage</text:p>'
        "</office:text></office:body></office:document-content>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(zipfile.ZipInfo("mimetype"), "application/vnd.oasis.opendocument.text")
        archive.writestr("content.xml", content, compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("META-INF/manifest.xml", _ODT_MANIFEST, compress_type=zipfile.ZIP_DEFLATED)
    return buffer.getvalue()


def ligature_entries(pdf: Path) -> int:
    """ToUnicode entries that map one glyph to several code points, read with pikepdf (qpdf), not MuPDF."""
    import pikepdf

    count = 0
    with pikepdf.open(pdf) as document:
        for page in document.pages:
            fonts = page.Resources.get("/Font")
            if fonts is None:
                continue
            for _name, font in fonts.items():
                tounicode = font.get("/ToUnicode")
                if tounicode is not None:
                    count += len(_TOUNICODE_MULTI.findall(tounicode.read_bytes()))
    return count


@dataclass(frozen=True, slots=True)
class SpanCheck:
    """One hit of normalize.search, read back through the index: kind of unit, U+00AD, boxes per line."""

    kind: str
    shy: int
    zero_width: int
    lines: int
    line_area_min: float
    zero_inside: bool


def check_span(index: store.Index, hit: range) -> SpanCheck:
    """The raw characters of a hit with their boxes: every box with width 0 must lie in the union of its line."""
    unit, _ = index.locate(hit.start)
    placed = unit.kind in {store.UnitKind.PREVIEW, store.UnitKind.PAGE}
    lines: list[list[Rect]] = [[]]
    shy = 0
    for raw in hit:
        owner, local = index.locate(raw)
        char = chr(owner.codes[local])
        if char == "\n":
            lines.append([])
            continue
        shy += char == SHY
        # XML units have no boxes (plan 03-06): their place is the anchor, not a rectangle.
        if placed:
            lines[-1].append(_box(owner, local))
    areas: list[float] = []
    zero = 0
    zero_inside = True
    for boxes in lines:
        if not boxes:
            continue
        union = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        areas.append((union[2] - union[0]) * (union[3] - union[1]))
        for box in boxes:
            if box[2] - box[0] <= 0:
                zero += 1
                zero_inside &= union[0] <= box[0] <= union[2] and union[1] <= (box[1] + box[3]) / 2 <= union[3]
    return SpanCheck(str(unit.kind), shy, zero, len(areas), round(min(areas), 2) if areas else 0.0, zero_inside)


async def test_l_03_libreoffice_ligatures_and_soft_hyphens(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "ligatures.odt"
    source.write_bytes(ligature_odt())
    pdf, word, preview_ms = await _preview(source, tmp_path / "preview", JOBS["ligatures"])
    assert pdf is not None, measured("l_03_ligatures", {"preview": word})
    work = tmp_path / "work"
    work.mkdir()
    item = Indexed(name=source.name, origin="built", fmt="odt", source=source, work=work, shown=pdf)
    args, read = _index_args(item, work)
    run = await _jailed(INDEX_MODULE, args, profile="index", work=work, read=read)
    index = await _load(work / INDEX_DIR)
    assert index is not None, measured("l_03_ligatures", {"index": run.end})
    stream = index.stream()
    preview_text = "".join(unit.text() for unit in index.units if unit.kind == store.UnitKind.PREVIEW)
    queries = {
        "wide": f"{''.join(FORENAME)} {''.join(SURNAME)}",
        "forename_broken": "\n".join(FORENAME),
        "surname_broken": "\n".join(SURNAME),
    }
    checks = {label: [check_span(index, hit) for hit in search(stream, query)] for label, query in queries.items()}
    on_preview = {label: [c for c in found if c.kind == store.UnitKind.PREVIEW] for label, found in checks.items()}
    fields: dict[str, Any] = {
        "preview": word,
        "preview_ms": preview_ms,
        "index": run.end,
        "ligature_entries": ligature_entries(pdf),
        "preview_specials": json.dumps(special_chars(preview_text), sort_keys=True).replace(" ", ""),
        **{f"{label}_hits": len(found) for label, found in checks.items()},
        **{f"{label}_preview_hits": len(found) for label, found in on_preview.items()},
        "wide_zero_width": sum(c.zero_width for c in on_preview["wide"]),
        "forename_shy": [c.shy for c in on_preview["forename_broken"]],
        "surname_shy": [c.shy for c in on_preview["surname_broken"]],
        "line_area_min": min((c.line_area_min for found in on_preview.values() for c in found), default=0.0),
        "zero_width_inside": all(c.zero_inside for found in on_preview.values() for c in found),
    }
    line = measured("l_03_ligatures", fields)
    _say(capsys, line)
    record_measurement("l_03_ligatures", fields)
    # Counter check with qpdf: LibreOffice really set ligature glyphs, so the test measures them.
    assert fields["ligature_entries"] >= 1, f"{line}: no ligature glyph in the export, the test would prove nothing"
    # In the wide line LibreOffice writes no U+00AD; the name is still found, ligature tails included.
    assert on_preview["wide"], line
    assert fields["wide_zero_width"] >= 1, f"{line}: no ligature tail of width 0 in the hit"
    # In the narrow column every soft hyphen breaks: each is written, and the raw span holds all of them.
    assert [c.shy for c in on_preview["forename_broken"]] == [len(FORENAME) - 1], line
    assert [c.shy for c in on_preview["surname_broken"]] == [len(SURNAME) - 1], line
    assert fields["line_area_min"] > 0, f"{line}: a line of a hit has no area"
    assert fields["zero_width_inside"], f"{line}: a box of width 0 lies outside the union of its line"


# -- measurement: the OCMD fixture (assumption A7) -------------------------------------------------------


async def test_l_03_ocmd_layer_in_container(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = await asyncio.to_thread(staged, _fixtures() / f"{OCMD_CASE}.pdf", tmp_path)
    needle = marker(OCMD_CASE)
    item = Indexed(name=source.name, origin="fixture", fmt="pdf", source=source, work=tmp_path, shown=source)
    args, read = _index_args(item, tmp_path)
    run = await _jailed(INDEX_MODULE, args, profile="index", work=tmp_path, read=read)
    answer = _json(tmp_path / "hints.json") or {}
    index = await _load(tmp_path / INDEX_DIR)
    hits = search(index.stream(), needle) if index is not None else []
    hidden = 0
    for hit in hits:
        assert index is not None
        for raw in hit:
            owner, local = index.locate(raw)
            hidden += bool(owner.vis[local] & _HIDDEN_LAYER)
    hint_words = sorted({str(hint.get("type")) for hint in answer.get("hints", []) if isinstance(hint, dict)})
    fields: dict[str, Any] = {
        "marker": fingerprint(needle),
        "index": run.end,
        "found": bool(hits),
        "hits": len(hits),
        "hidden_layer_chars": hidden,
        "hint_hidden_layer": "hidden_layer" in hint_words,
    }
    line = measured("l_03_ocmd", fields)
    _say(capsys, line)
    record_measurement("l_03_ocmd", fields)
    # A measurement (A7), no gate on the answer; only that the index child ran at all.
    assert run.end == OK, line


# -- measurement: the index child on the corpus, its ladder and the index cap -----------------------------


def capped_problems(tried: Sequence[Mapping[str, Any]], bit: Mapping[str, Any] | None) -> list[str]:
    """Why a counter check proves nothing: no rung stopped the child, or a rung did not run under its cap.

    A rung that the kernel never limited, or one whose VmPeak stands over the cap it was given,
    says nothing about the cap: then the apparatus is broken, not the child. The rung that bit
    has to leave the work folder empty, because the child of this package is fail closed.
    """
    found: list[str] = []
    for attempt in tried:
        cap_kb = int(attempt["cap_mib"]) * KIB
        if attempt["as_limit"] != str(int(attempt["cap_mib"]) * MIB):
            found.append(f"rung {attempt['cap_mib']} MiB did not run under its cap (as_limit={attempt['as_limit']})")
        if int(attempt["vmpeak_kb"]) > cap_kb:
            found.append(f"rung {attempt['cap_mib']} MiB took {attempt['vmpeak_kb']} kB over a cap of {cap_kb} kB")
    if bit is None:
        found.append(f"no rung of {CAPPED_RUNGS} MiB stopped the child, the counter check cannot see an abort")
        return found
    for key in ("index_left", "hints_left", "unit_left"):
        if bit.get(key):
            found.append(f"the rung of {bit['cap_mib']} MiB stopped the child but left {key}")
    return found


def _rung(factor: float, cap_mib: int, product_cap: int | None, word: str, run: Run | None) -> dict[str, Any]:
    return {
        "factor": factor,
        "gated": factor == LADDER_FACTORS[-1],
        "cap_mib": cap_mib,
        "word": word,
        **(run.fields() if run is not None else {}),
        "product_cap_mib": product_cap // MIB if product_cap else None,
    }


async def _until_it_bites(
    rung: Callable[[int, Path], Awaitable[dict[str, Any]]], under: Path
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """The counter check: the rungs of CAPPED_RUNGS from above, until one of them stops the child.

    It stops at the first rung that bites, so an architecture on which the first rung already
    bites pays nothing for the ones below it (amd64 in run 49964376278), and an architecture on
    which it does not keeps measuring instead of passing in silence (arm64, AR-03-08).
    """
    tried: list[dict[str, Any]] = []
    for cap_mib in CAPPED_RUNGS:
        attempt = await rung(cap_mib, under / f"capped-{cap_mib}")
        tried.append(attempt)
        if attempt["word"] != OK:
            return tried, attempt
    return tried, None


async def _index_rung(item: Indexed, outdir: Path, cap_mib: int) -> tuple[str, Run]:
    await asyncio.to_thread(outdir.mkdir)
    args, read = _index_args(item, outdir)
    run = await _jailed(INDEX_MODULE, args, profile="index", work=outdir, read=read, cap_mib=cap_mib)
    answer = _json(outdir / "hints.json")
    word = run.end if run.end != OK else (OK if answer is not None and answer.get("verdict") == OK else "no_answer")
    return word, run


async def test_l_03_index_profile_ladder_and_size(
    workspace: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    items = await _index_all(workspace)
    arch = hardware.detect().architecture
    files = {f"{item.origin}/{item.name}": item.entry() for item in items}
    lines = [measured("l_03_index_profile", {"file": name, **entry}) for name, entry in files.items()]
    eligible = [item for item in items if item.eligible and item.run is not None]
    assert eligible, "\n".join(lines)
    peak = max(eligible, key=lambda item: item.run.vmpeak_kb if item.run else 0)
    assert peak.run is not None
    per_page = [item.index_bytes / item.pages for item in eligible if item.pages]
    maxima: dict[str, Any] = {
        "arch": arch,
        "files": len(items),
        "ok": sum(item.word == OK for item in items),
        "eligible": len(eligible),
        "vmpeak_kb": peak.run.vmpeak_kb,
        "vmpeak_file": f"{peak.origin}/{peak.name}",
        "vmhwm_kb": max(item.run.vmhwm_kb for item in eligible if item.run),
        "ms": max(item.run.ms for item in eligible if item.run),
        "wall_s": PROFILES["index"].wall_s,
        "index_bytes": max(item.index_bytes for item in eligible),
        "bytes_per_page": round(max(per_page)) if per_page else None,
        "ocr_candidates": sum(len(item.ocr_pages) for item in eligible),
        "proposal_mib": proposal(item.run.vmpeak_kb for item in eligible if item.run),
        "profile_mib": INDEX_CAP // MIB if INDEX_CAP else None,
        "set_here": False,
    }
    lines.append(measured("l_03_index_profile", {"key2": "max", **maxima}))
    record_measurement("l_03_index_profile", {"files": files, "max": maxima})

    rungs: list[dict[str, Any]] = []
    for factor, cap_mib in zip(LADDER_FACTORS, ladder_caps(peak.run.vmpeak_kb), strict=True):
        if not rung_runs(cap_mib, INDEX_CAP):
            rungs.append(_rung(factor, cap_mib, INDEX_CAP, OVER_PRODUCT_CAP, None))
            continue
        word, run = await _index_rung(peak, tmp_path / f"rung-{factor}-{cap_mib}", cap_mib)
        rungs.append(_rung(factor, cap_mib, INDEX_CAP, word, run))

    async def capped_rung(cap_mib: int, outdir: Path) -> dict[str, Any]:
        word, run = await _index_rung(peak, outdir, cap_mib)
        return {
            "file": f"{peak.origin}/{peak.name}",
            "cap_mib": cap_mib,
            "word": word,
            **run.fields(),
            "index_left": (outdir / INDEX_DIR).exists(),
            "hints_left": (outdir / "hints.json").exists(),
        }

    tried, bit = await _until_it_bites(capped_rung, tmp_path)
    # The rung that bit carries the keys of this measurement; which rungs were walked stays in the
    # record and in one log line per rung, so a later reader sees what each architecture needed.
    capped: dict[str, Any] = {**(bit or tried[-1]), "bit": bit is not None, "rungs": len(tried)}
    sizes: dict[str, Any] = {
        "bytes_per_page_max": maxima["bytes_per_page"],
        "factor": INDEX_FACTOR,
        "pages": INDEX_PAGES,
        "grid_mib": INDEX_GRID_MIB,
        "proposal_mib": index_size_cap(per_page),
        "now_mib": store.MAX_INDEX_BYTES // MIB,
        "set_here": False,
    }
    lines += [measured("l_03_index_ladder", rung) for rung in rungs]
    lines += [measured("l_03_index_capped", {"n": n, **attempt}) for n, attempt in enumerate(tried, 1)]
    lines.append(measured("l_03_index_size", sizes))
    _say(capsys, *lines)
    record_measurement("l_03_index_ladder", {"file": f"{peak.origin}/{peak.name}", "rungs": rungs})
    record_measurement("l_03_index_capped", {**capped, "tried": tried})
    record_measurement("l_03_index_size", sizes)

    report = "\n".join(lines[-6:])
    assert peak.run.samples >= 1, f"{report}\n/proc never showed the index child"
    assert peak.run.processes_peak == 1, f"{report}\nthe sampled comm matched more than the index child"
    gated = [rung for rung in rungs if rung["gated"]]
    assert len(gated) == 1, report
    # Over the cap of the profile a rung cannot run; the gate is then the product run, which was ok.
    assert gated[0]["word"] in {OK, OVER_PRODUCT_CAP}, f"{report}\ntwice the VmPeak already breaks the index child"
    # The counter check: a cap that really stops the index child, on every architecture, and a
    # child that leaves nothing behind when it is stopped.
    assert capped_problems(tried, bit) == [], report


# -- measurement: the OCR child, its start cost, its ladder and the projection ------------------------------


def _blank_pdf(path: Path) -> Path:
    """One empty A4 page: the OCR child has nothing to read, so its duration is its start."""
    import pymupdf

    with pymupdf.open() as document:
        document.new_page(width=595, height=842)
        document.save(path)
    return path


async def _start_cost(tmp_path: Path) -> dict[str, Any]:
    blank = _blank_pdf(tmp_path / "blank.pdf")
    work = tmp_path / "start"
    work.mkdir()
    item = Indexed(name=blank.name, origin="built", fmt="pdf", source=blank, work=work, shown=blank)
    args, read = _index_args(item, work)
    index_run = await _jailed(INDEX_MODULE, args, profile="index", work=work, read=read)
    runs: list[Run] = []
    words: list[str] = []
    for _ in range(START_REPEATS):
        run, answer = await _ocr(blank, 1, work)
        runs.append(run)
        words.append(_ocr_word(run, answer))
        (work / answer_name(1)).unlink(missing_ok=True)
    durations = [run.ms for run in runs]
    return {
        "index": index_run.end,
        "repeats": START_REPEATS,
        "median_ms": median_ms(durations),
        "min_ms": min(durations),
        "max_ms": max(durations),
        "vmpeak_kb": max(run.vmpeak_kb for run in runs),
        "vmhwm_kb": max(run.vmhwm_kb for run in runs),
        "words": ",".join(sorted(set(words))),
        "samples_min": min(run.samples for run in runs),
    }


@dataclass(slots=True)
class OcrPage:
    item: Indexed
    page: int
    group: str
    run: Run
    word: str
    words: int
    index_bytes_before: int

    def entry(self) -> dict[str, Any]:
        return {
            "file": f"{self.item.origin}/{self.item.name}",
            "page": self.page,
            "group": self.group,
            "word": self.word,
            "words": self.words,
            "index_bytes_before": self.index_bytes_before,
            **self.run.fields(),
        }


async def _ocr_rung(page: OcrPage, outdir: Path, cap_mib: int) -> tuple[str, Run, int, int]:
    """The OCR child on a copy of the index; units before and after, for a unit a failed child left behind."""
    assert page.item.shown is not None
    await asyncio.to_thread(outdir.mkdir)
    await asyncio.to_thread(shutil.copytree, page.item.work / INDEX_DIR, outdir / INDEX_DIR)
    before = await _load(outdir / INDEX_DIR)
    run, answer = await _ocr(page.item.shown, page.page, outdir, cap_mib=cap_mib)
    after = await _load(outdir / INDEX_DIR)
    return (
        _ocr_word(run, answer),
        run,
        len(before.units) if before else -1,
        len(after.units) if after else -1,
    )


async def test_l_03_ocr_start_profile_ladder_and_projection(
    workspace: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    start = await _start_cost(tmp_path)
    items = await _index_all(workspace)
    fixture_pages = [
        (item, page) for item in items if item.origin == "fixture" and item.eligible for page in item.ocr_pages
    ]
    # Real pages: every indexed file, also one over MAX_PAGES (the cost of one OCR child does not depend on the
    # page limit, and the files with real pictures are the long ones). Candidates with a picture first, as
    # the plan asks; then a few candidates without any picture (only filled paths, Pattern 6), because those
    # are what a born digital text document sends to OCR.
    real = {item.name: item for item in items if item.origin != "fixture" and item.word == OK}
    pictured: dict[str, list[int]] = {}
    for name, item in real.items():
        assert item.shown is not None
        shown_images = await asyncio.to_thread(_image_pages, item.shown)
        pictured[name] = [page for page in item.ocr_pages if page in shown_images]
    chosen = ocr_candidates(pictured)
    vector = ocr_candidates(
        {name: [page for page in item.ocr_pages if page not in pictured[name]] for name, item in real.items()},
        limit=VECTOR_PAGE_LIMIT,
    )
    runs = [
        *((item, number, "fixture") for item, number in fixture_pages),
        *((real[name], number, "image") for name, number in chosen),
        *((real[name], number, "vector") for name, number in vector),
    ]
    pages: list[OcrPage] = []
    for item, number, group in runs:
        assert item.shown is not None
        before = index_bytes(item.work / INDEX_DIR)
        run, answer = await _ocr(item.shown, number, item.work)
        words = int(answer.get("words", 0)) if answer else 0
        pages.append(OcrPage(item, number, group, run, _ocr_word(run, answer), words, before))
    lines = [measured("l_03_ocr_start", start)]
    lines += [measured("l_03_ocr_profile", page.entry()) for page in pages]
    ok_pages = [page for page in pages if page.word == OK]
    image_ok = [page for page in ok_pages if page.group == "image"]
    vector_ok = [page for page in ok_pages if page.group == "vector"]
    assert ok_pages, "\n".join(lines)
    peak = max(ok_pages, key=lambda page: page.run.vmpeak_kb)
    maxima: dict[str, Any] = {
        "arch": hardware.detect().architecture,
        "pages": len(pages),
        "fixture_pages": len(fixture_pages),
        "image_pages": len(chosen),
        "image_files": ",".join(sorted({name for name, _ in chosen})) or DASH,
        "vector_pages": len(vector),
        "vector_files": ",".join(sorted({name for name, _ in vector})) or DASH,
        "ok": len(ok_pages),
        "vmpeak_kb": peak.run.vmpeak_kb,
        "vmpeak_at": f"{peak.item.origin}/{peak.item.name}#{peak.page}",
        "ms_max": max(page.run.ms for page in pages),
        "ms_median_image": median_ms(page.run.ms for page in image_ok) if image_ok else None,
        "ms_median_vector": median_ms(page.run.ms for page in vector_ok) if vector_ok else None,
        "words_median_image": median_ms(page.words for page in image_ok) if image_ok else None,
        "index_bytes_before_max": max(page.index_bytes_before for page in pages),
        "wall_s": PROFILES["index_ocr"].wall_s,
        "proposal_mib": proposal(page.run.vmpeak_kb for page in ok_pages),
        "profile_mib": OCR_CAP // MIB if OCR_CAP else None,
        "set_here": False,
    }
    lines.append(measured("l_03_ocr_profile", {"key2": "max", **maxima}))
    record_measurement("l_03_ocr_start", start)
    record_measurement("l_03_ocr_profile", {"pages": [page.entry() for page in pages], "max": maxima})
    basis = image_ok or ok_pages
    projection = {
        **ocr_projection(median_ms(page.run.ms for page in basis), start["median_ms"]),
        "basis": "real_image_pages" if image_ok else "fixtures",
    }
    lines.append(measured("l_03_ocr_projection", projection))
    record_measurement("l_03_ocr_projection", projection)

    rungs: list[dict[str, Any]] = []
    for factor, cap_mib in zip(LADDER_FACTORS, ladder_caps(peak.run.vmpeak_kb), strict=True):
        if not rung_runs(cap_mib, OCR_CAP):
            rungs.append(_rung(factor, cap_mib, OCR_CAP, OVER_PRODUCT_CAP, None))
            continue
        word, run, _, _ = await _ocr_rung(peak, tmp_path / f"rung-{factor}-{cap_mib}", cap_mib)
        rungs.append(_rung(factor, cap_mib, OCR_CAP, word, run))

    async def capped_rung(cap_mib: int, outdir: Path) -> dict[str, Any]:
        word, run, units_before, units_after = await _ocr_rung(peak, outdir, cap_mib)
        return {
            "at": maxima["vmpeak_at"],
            "cap_mib": cap_mib,
            "word": word,
            **run.fields(),
            "units_before": units_before,
            "units_after": units_after,
            "unit_left": units_after > units_before and word != OK,
        }

    tried, bit = await _until_it_bites(capped_rung, tmp_path)
    capped: dict[str, Any] = {**(bit or tried[-1]), "bit": bit is not None, "rungs": len(tried)}
    lines += [measured("l_03_ocr_ladder", rung) for rung in rungs]
    lines += [measured("l_03_ocr_capped", {"n": n, **attempt}) for n, attempt in enumerate(tried, 1)]
    _say(capsys, *lines)
    record_measurement("l_03_ocr_ladder", {"at": maxima["vmpeak_at"], "rungs": rungs})
    record_measurement("l_03_ocr_capped", {**capped, "tried": tried})

    report = "\n".join(lines[-5:])
    assert start["index"] == OK, report
    assert start["samples_min"] >= 1, f"{report}\n/proc did not show every OCR child of the start measurement"
    assert peak.run.processes_peak == 1, report
    gated = [rung for rung in rungs if rung["gated"]]
    assert len(gated) == 1, report
    assert gated[0]["word"] in {OK, OVER_PRODUCT_CAP}, f"{report}\ntwice the VmPeak already breaks the OCR child"
    # The same counter check as for the index child: a cap that really stops this one too.
    assert capped_problems(tried, bit) == [], report


# -- measurement: the render child on the longest document ---------------------------------------------------


def _png_stats(folder: Path) -> tuple[int, int]:
    """How many page images the render child wrote, and their bytes together."""
    pngs = sorted(folder.glob("page-*.png"))
    return len(pngs), sum(path.stat().st_size for path in pngs)


async def test_l_03_render_all(workspace: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    items = [item for item in await _index_all(workspace) if item.shown is not None and item.pages]
    longest = max((item for item in items if item.pages and item.pages <= MAX_PAGES), key=lambda item: item.pages or 0)
    assert longest.shown is not None
    run = await _jailed(
        RENDER_MODULE,
        [str(longest.shown), str(tmp_path), str(RENDER_DPI)],
        profile="render",
        work=tmp_path,
        read=(str(longest.shown),),
    )
    png_files, png_bytes = await asyncio.to_thread(_png_stats, tmp_path)
    meta = _json(tmp_path / "meta.json") or {}
    limit = RENDER_PROFILE.address_space or 0
    fields: dict[str, Any] = {
        "file": f"{longest.origin}/{longest.name}",
        "pages": longest.pages,
        "dpi": RENDER_DPI,
        **run.fields(),
        "wall_s": RENDER_PROFILE.wall_s,
        "share_of_wall": round(run.ms / 1000 / RENDER_PROFILE.wall_s, 3),
        "cap_mib": limit // MIB,
        "share_of_cap": round(run.vmpeak_kb * 1024 / limit, 3) if limit else None,
        "png_files": png_files,
        "png_bytes": png_bytes,
        "reduced": len(meta.get("reduced", [])) if isinstance(meta.get("reduced"), list) else None,
    }
    line = measured("l_03_render_all", fields)
    _say(capsys, line)
    record_measurement("l_03_render_all", fields)
    # A measurement against the wall clock and the cap, no gate; only that the child was seen.
    assert run.samples >= 1, f"{line}: /proc never showed the render child"


# -- measurement: the AR-02-10 signal "picture dropped by LibreOffice" -----------------------------------------


async def test_l_03_image_dropped(workspace: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from tests.test_bomb_builders import bomb_cases

    _fmt, build, _members = bomb_cases()["emf_docx_media"]
    bomb = build(tmp_path / "emf_docx_media.docx")
    bomb_refs = image_ref_count(bomb.read_bytes())
    pdf, word, ms = await _preview(bomb, tmp_path / "bomb-preview", JOBS["dropped"])
    placements = _placements(pdf) if pdf is not None else None
    case_a: dict[str, Any] = {
        "case": "emf_docx_media",
        "xml_refs": bomb_refs,
        "preview": word,
        "preview_ms": ms,
        "pdf_images": placements,
        "signal": image_dropped(bomb_refs, placements) if placements is not None else None,
    }
    items = await _index_all(workspace)
    office = [item for item in items if item.fmt != "pdf" and item.shown is not None]
    pairs = {
        f"{item.origin}/{item.name}": (image_ref_count(item.source.read_bytes()), _placements(item.shown))
        for item in office
        if item.shown is not None
    }
    real = {name: pair for name, pair in pairs.items() if not name.startswith("fixture/")}
    controls = {name: pairs.get(name, (0, 0)) for name in ("fixture/docx_image.docx", "fixture/odt_image.odt")}
    case_b = {**false_alarms(real), "per_file": {name: list(pair) for name, pair in real.items()}}
    fixtures = false_alarms({name: pair for name, pair in pairs.items() if name.startswith("fixture/")})
    fields = {
        "bomb": case_a,
        "real": case_b,
        "fixtures": fixtures,
        "controls": {k: list(v) for k, v in controls.items()},
    }
    lines = [
        measured("l_03_image_dropped", case_a),
        measured("l_03_image_dropped", {"set": "real", **{k: v for k, v in case_b.items() if k != "per_file"}}),
        *(
            measured("l_03_image_dropped", {"file": name, "xml_refs": a, "pdf_images": b})
            for name, (a, b) in real.items()
        ),
        measured("l_03_image_dropped", {"set": "fixtures", **fixtures}),
    ]
    _say(capsys, *lines)
    record_measurement("l_03_image_dropped", fields)
    # The counter of the measurement itself: a PNG in a DOCX and in an ODT is one reference and one placement.
    for name, (refs, images) in controls.items():
        assert refs == 1, f"{name}: {refs} references"
        assert images >= refs, f"{name}: {images} placements for {refs} references, the count is broken"
