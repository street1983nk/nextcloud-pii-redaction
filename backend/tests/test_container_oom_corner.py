"""The corner of L-02-17 (AR-02-17, T-02-05) on the real product path (plan 02-38).

The runner reads render_timeout for an OOM SIGKILL of soffice only when the
RUSAGE_CHILDREN delta of the run reaches the profile's cpu_s minus the slack
(runner._soffice_out_of_time, 124 CPU seconds), which needs more than one core
within the 120 s wall clock. Run 46288391893 never reached the corner: real
LibreOffice under 256 and 352 MiB ended at start with exit 134. Owner
11.12.2026: build the corner and measure the reason; if it cannot be built
with LibreOffice, the attempt is the measurement.

Two questions, kept apart on purpose, each case says which one it answers:

Classification (cases 1 to 3). tests/probes/burn_cpu_oom.py takes the place of
the soffice call (soffice.command patched, the pattern of capped_command); the
Runner, run_child, the jail of the "soffice" profile and the mapping of the
reason stay real (product_path.run_product). The probe forks up to four
children that burn CPU, reaps them and ends with a SIGKILL to itself. That
SIGKILL is the substitute for the OOM kill: the container has no memory cgroup
of its own for one child, and RLIMIT_AS ends LibreOffice with exit 134, not
with signal 9. To the runner both look the same: signal 9, no last word.

    corner_sigkill  target 124 CPU s, SIGKILL  -> failed/render_timeout (gate, once the probe reached the target)
    below_sigkill   target 5 CPU s, SIGKILL    -> failed/render_failed  (gate: the same signal, fewer CPU seconds)
    below_exit      target 5 CPU s, exit 1     -> failed/render_failed  (gate: no signal at all)

What 1 to 3 do not prove: that real LibreOffice ever reaches this corner. They
prove which reason the runner gives once it is reached, and that the split
rests on the CPU seconds and not on the signal alone.

Reachability (case 4, soffice_real). Real LibreOffice on the heaviest DOCX the
pre-check still lets through: TEXT_PAGES text pages and CORNER_IMAGES PNG
pictures of 100 MP each, one page each, together exactly MAX_PAGES pages and
MAX_PACKAGE_PIXELS pixels,
once under the product cap and once under capped_command(256 MiB). A
PeakSampler on soffice.bin reads threads_peak, running_peak and processes_peak
(soffice processes at the same time, since more than one core could also come
from several processes instead of threads). No gate on the reason; the numbers
are the measurement. What 4 does not prove: anything about the classification.

Every case: leftovers 0 and zombies 0 are gates, and the reason belongs to the
closed list. One line per case in the job log:

    OOM-CORNER case=<name> state=<reason> result=<result> cpu_s=<n> signal=<n> exit=<n>
        threads_peak=<n> running_peak=<n> processes_peak=<n> vmpeak_kb=<n> elapsed_s=<n>
        target_reached=<ja|nein> left=<n> zombies=<n>

followed by the fields of the case: probe_cpu_s, probe_elapsed_s, workers,
children, group_samples and group_left for 1 to 3 (running_peak and
processes_peak come from the probe's group there, threads_peak and vmpeak_kb
are -); soffice, convert_cpu_s, samples and bytes for 4. cpu_s is what the
product carried (ChildFailed.cpu_s, only on a failure); convert_cpu_s is the
CPU of the convert step on success as well (TimedConvert).

All cases go into out/measurements.json under gap_l_02_17, each with the fields
substitute and does_not_prove, so the value cannot be read as more than it shows.
"""

import asyncio
import json
import os
import sys
import threading
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.intake.limits import MAX_PAGES
from pii_redaction_backend.sandbox.profiles import profile_for
from pii_redaction_backend.sandbox.reaper import become_subreaper
from pii_redaction_backend.workers import soffice
from tests import product_path
from tests.conftest import OUT_DIR, record_measurement
from tests.proc_sample import PeakSampler
from tests.test_container_ar_risks import CpuWatch
from tests.test_container_corpus import MIB, capped_command, leftovers
from tests.test_jail_container import (
    _stat_fields,
    docx_with_pages,
    group_members,
    settled_group,
    settled_zombies,
)

pytestmark = [pytest.mark.container, pytest.mark.linux]

PROBE: Final = Path(__file__).with_name("probes") / "burn_cpu_oom.py"
ANSWER: Final = "burn.json"
MEASUREMENT_KEY: Final = "gap_l_02_17"
DASH: Final = "-"
# The closed list of what the product may answer for these cases.
CLOSED_REASONS: Final = frozenset({"review", "failed/render_failed", "failed/render_timeout", "failed/too_large"})
# Job ids of this module; above the ranges of the other container modules.
JOBS: Final = {
    "corner_sigkill": 990_980,
    "below_sigkill": 990_981,
    "below_exit": 990_982,
    "soffice_real_product": 990_983,
    "soffice_real_256": 990_984,
}
# The probe never runs more than four children at once (its own cap), and never more than the cores.
MAX_WORKERS: Final = 4
# 124: the CPU seconds from which the runner reads a SIGKILL as render_timeout
# (profile cpu_s 125 minus runner._CPU_SLACK_S 1.0). The probe aims exactly there.
CORNER_TARGET_CPU_S: Final = profile_for("soffice").cpu_s - 1
# Far below 124 and still more than one slice per child: the same probe, clearly under the line.
BELOW_TARGET_CPU_S: Final = 5.0
GROUP_SAMPLE_S: Final = 0.02

# Case 4: the heaviest pictures the pixel pre-check lets through (intake/limits.py:
# one frame at most MAX_IMAGE_PIXELS 100 MP, the package at most MAX_PACKAGE_PIXELS
# 400 MP): 4 x 10000 x 10000 = 400 MP, each exactly at the frame limit. A local
# preflight with 4 x 16 MP of noise converted in 5.5 s, far from 124 CPU s, so the
# measurement takes the limit itself. Grey gradients, not noise: 100 MP of noise
# would be 100 MB per member, above the 64 MiB member limit of the ZIP check;
# LibreOffice decodes every pixel of a gradient all the same.
CORNER_IMAGES: Final = 4
CORNER_SIDE: Final = 10_000
# The text pages around them: one page per picture on top, so the PDF has exactly
# limits.MAX_PAGES (300) pages and the product does not stop at too_many_pages
# (local preflight with 300 + 4 pages: failed/too_many_pages after a clean PDF).
TEXT_PAGES: Final = MAX_PAGES - CORNER_IMAGES
# The picture on the page in EMU (5 cm); LibreOffice scales it for the PDF.
PICTURE_EMU: Final = 1_800_000
SOFFICE_BIN: Final = "soffice.bin"
# cap label -> RLIMIT_AS of the probe in front of soffice, or None for the product cap (2304 MiB).
REAL_CAPS: Final = (("product", None), ("256", 256 * MIB))

SUBSTITUTE_PROBE: Final = "self sigkill, no kernel oom"
SUBSTITUTE_PROBE_EXIT: Final = "exit 1, no signal, no kernel oom"
SUBSTITUTE_REAL: Final = "none: real libreoffice; an end under the 256 MiB cap is rlimit_as, not the kernel oom killer"
NOT_PROVEN_PROBE: Final = "reachability of the corner with real libreoffice"
NOT_PROVEN_REAL: Final = "classification of the reason, only reachability"


# -- pure helpers (checked on every machine in test_oom_corner_helpers.py) ------------------------


def probe_workers(cores: int | None) -> int:
    """The children the corner probe asks for: the cores, at most MAX_WORKERS, at least one."""
    return max(1, min(cores or 1, MAX_WORKERS))


def word(value: object) -> str:
    """One token of a measurement line: - for None, ja/nein for a bool."""
    if value is None:
        return DASH
    if isinstance(value, bool):
        return "ja" if value else "nein"
    return str(value).replace(" ", "_")


def corner_line(case: str, fields: Mapping[str, object]) -> str:
    """OOM-CORNER case=<name> key=value ..., in the order of the fields."""
    return " ".join([f"OOM-CORNER case={case}", *(f"{key}={word(value)}" for key, value in fields.items())])


def end_numbers(end: str | None) -> tuple[int | None, int | None]:
    """exit code and signal out of the end word of WatchedConvert ("exit=<n> signal=<n>")."""
    if end is None or not end.startswith("exit="):
        return None, None
    values: dict[str, int | None] = {}
    for part in end.split():
        key, _, raw = part.partition("=")
        values[key] = int(raw) if raw.lstrip("-").isdigit() else None
    return values.get("exit"), values.get("signal")


def merged_measurement(current: object, case: str, entry: Mapping[str, Any]) -> dict[str, Any]:
    """The gap_l_02_17 value with one case set; other cases stay as they are."""
    cases = dict(current) if isinstance(current, dict) else {}
    cases[case] = dict(entry)
    return cases


_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
_PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
_CT = "http://schemas.openxmlformats.org/package/2006/content-types"
_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
_RELS_TYPE = "application/vnd.openxmlformats-package.relationships+xml"
_PAGE_BREAK = '<w:br w:type="page"/>'


def _picture(number: int) -> str:
    return (
        f"<w:p><w:r>{_PAGE_BREAK}<w:drawing>"
        f'<wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{PICTURE_EMU}" cy="{PICTURE_EMU}"/>'
        f'<wp:docPr id="{number}" name="Picture {number}"/>'
        f'<a:graphic><a:graphicData uri="{_PIC}"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{number}" name="i{number}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="rId{number}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{PICTURE_EMU}" cy="{PICTURE_EMU}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        f"</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )


def corner_docx(path: Path, pages: int, pictures: list[bytes]) -> Path:
    """A DOCX of pages text pages and one page per PNG picture after them (word/media/i<n>.png)."""
    text = "".join(
        f"<w:p><w:r>{'' if page == 0 else _PAGE_BREAK}<w:t>Seite {page + 1}</w:t></w:r></w:p>" for page in range(pages)
    )
    images = "".join(_picture(number) for number in range(1, len(pictures) + 1))
    document = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{_W}" xmlns:wp="{_WP}" xmlns:a="{_A}" xmlns:pic="{_PIC}" xmlns:r="{_R}">'
        f"<w:body>{text}{images}</w:body></w:document>"
    )
    relations = "".join(
        f'<Relationship Id="rId{number}" Type="{_R}/image" Target="media/i{number}.png"/>'
        for number in range(1, len(pictures) + 1)
    )
    content_types = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="{_CT}">'
        f'<Default Extension="rels" ContentType="{_RELS_TYPE}"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>'
        f'<Default Extension="png" ContentType="image/png"/>'
        f'<Override PartName="/word/document.xml" ContentType="{_MAIN}"/></Types>'
    )
    root_rels = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="{_PKG_RELS}">'
        f'<Relationship Id="rId1" Type="{_R}/officeDocument" Target="word/document.xml"/></Relationships>'
    )
    document_rels = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<Relationships xmlns="{_PKG_RELS}">{relations}</Relationships>'
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("word/_rels/document.xml.rels", document_rels)
        archive.writestr("word/document.xml", document)
        for number, data in enumerate(pictures, start=1):
            # Stored: PNG noise does not shrink, and deflate would only cost time.
            archive.writestr(f"word/media/i{number}.png", data, compress_type=zipfile.ZIP_STORED)
    return path


def gradient_png(side: int, variant: int) -> bytes:
    """A grey PNG of side x side pixels: a gradient turned by variant, so no two pictures share bytes.

    LibreOffice keys its graphic cache by a checksum of the data, so four equal
    pictures could be decoded once; four turns of the gradient are four pictures.
    """
    import io

    from PIL import Image

    turns = (None, Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270)
    image = Image.linear_gradient("L").resize((side, side), Image.Resampling.NEAREST)
    turn = turns[variant % len(turns)]
    if turn is not None:
        image = image.transpose(turn)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", compress_level=1)
    return buffer.getvalue()


# -- container helpers ---------------------------------------------------------------------------


def _say(capsys: pytest.CaptureFixture[str], line: str) -> None:
    """Outside the capture, so the line stands in the job log of a passing run, too."""
    with capsys.disabled():
        print()
        print(line, flush=True)


def _record(case: str, entry: Mapping[str, Any]) -> None:
    target = OUT_DIR / "measurements.json"
    current: object = None
    if target.exists():
        current = json.loads(target.read_text(encoding="utf-8")).get(MEASUREMENT_KEY)
    record_measurement(MEASUREMENT_KEY, merged_measurement(current, case, entry))


def _read_answer(path: Path) -> dict[str, Any] | None:
    try:
        answer = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return answer if isinstance(answer, dict) else None


@dataclass(slots=True)
class ProbeConvert:
    """soffice.convert with the probe as the command; keeps the probe's answer before the runner clears the folder."""

    workers: int
    target_cpu_s: float
    end: str
    watch: CpuWatch = field(default_factory=CpuWatch)
    out: Path | None = None
    answer: dict[str, Any] | None = None

    def command(self, _src: Path, outdir: Path, _job_id: str) -> list[str]:
        self.out = outdir / ANSWER
        return [sys.executable, "-I", str(PROBE), str(self.out), str(self.workers), str(self.target_cpu_s), self.end]

    async def __call__(self, src: Path, outdir: Path, job_id: str, *args: Any) -> Path:
        try:
            return await self.watch(src, outdir, job_id, *args)
        finally:
            if self.out is not None:
                self.answer = _read_answer(self.out)


@dataclass(slots=True)
class GroupSampler:
    """Members and running members of the probe's group, found through the pgid in its answer file.

    Independent of RUSAGE_CHILDREN: running_peak counts processes in state R at
    the same moment, so 2 or more is a second sight of more than one core busy.
    A sampler can miss a moment, never invent one; samples 0 means it never saw the group.
    """

    convert: ProbeConvert
    running_peak: int = 0
    processes_peak: int = 0
    samples: int = 0
    pgid: int | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def __enter__(self) -> "GroupSampler":
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(GROUP_SAMPLE_S)

    def sample(self) -> None:
        if self.pgid is None:
            out = self.convert.out
            answer = None if out is None else _read_answer(out)
            pgid = None if answer is None else answer.get("pgid")
            if not isinstance(pgid, int):
                return
            self.pgid = pgid
        members = group_members(self.pgid)
        if not members:
            return
        running = 0
        for pid in members:
            fields = _stat_fields(pid)
            if fields is not None and fields[0] == "R":
                running += 1
        self.samples += 1
        self.processes_peak = max(self.processes_peak, len(members))
        self.running_peak = max(self.running_peak, running)


def _children_cpu_s() -> float | None:
    if sys.platform == "win32":
        return None
    import resource

    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


@dataclass(slots=True)
class TimedConvert:
    """CpuWatch plus the CPU seconds of the convert step, on success as well.

    The product reports cpu_s only for a failed soffice (ChildFailed.cpu_s), so a
    conversion that ends with a PDF would show no CPU at all. convert_cpu_s is the
    RUSAGE_CHILDREN delta of this test process around the convert step: the runner
    runs one child at a time, so it holds soffice, oosplash and the shell, nothing else.
    """

    watch: CpuWatch = field(default_factory=CpuWatch)
    convert_cpu_s: float | None = None

    async def __call__(self, src: Path, outdir: Path, job_id: str, *args: Any) -> Path:
        before = _children_cpu_s()
        try:
            return await self.watch(src, outdir, job_id, *args)
        finally:
            after = _children_cpu_s()
            if before is not None and after is not None:
                self.convert_cpu_s = round(after - before, 1)


def _closed(result: str, reason: str | None) -> str:
    return result if reason is None else f"{result}/{reason}"


# -- cases 1 to 3: the classification with the probe ----------------------------------------------


PROBE_CASES: Final = (
    ("corner_sigkill", CORNER_TARGET_CPU_S, "sigkill", "render_timeout"),
    ("below_sigkill", BELOW_TARGET_CPU_S, "sigkill", "render_failed"),
    ("below_exit", BELOW_TARGET_CPU_S, "exit", "render_failed"),
)


@pytest.mark.parametrize(("case", "target_cpu_s", "end", "expected"), PROBE_CASES)
async def test_the_corner_reason_on_the_real_runner(
    case: str,
    target_cpu_s: float,
    end: str,
    expected: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert become_subreaper()
    job_id = JOBS[case]
    source = product_path_source(tmp_path)
    convert = ProbeConvert(probe_workers(os.cpu_count()), target_cpu_s, end)
    monkeypatch.setattr(soffice, "command", convert.command)
    with GroupSampler(convert) as sampler:
        run = await product_path.run_product(source, job_id, tmp_path / "job", convert)
    left = leftovers(job_id)
    found = await asyncio.to_thread(settled_zombies)
    group_left = [] if sampler.pgid is None else await asyncio.to_thread(settled_group, sampler.pgid)
    answer = convert.answer or {}
    reached = answer.get("target_reached") is True
    exit_code, signal_number = end_numbers(convert.watch.watched.end)
    probe_elapsed = answer.get("elapsed_s")
    line = corner_line(
        case,
        {
            "state": run.reason,
            "result": run.result,
            "cpu_s": convert.watch.cpu_s,
            "signal": signal_number,
            "exit": exit_code,
            "threads_peak": None,
            "running_peak": sampler.running_peak,
            "processes_peak": sampler.processes_peak,
            "vmpeak_kb": None,
            "elapsed_s": round(run.ms / 1000, 1),
            "target_reached": reached,
            "left": len(left),
            "zombies": len(found),
            "probe_cpu_s": answer.get("cpu_s"),
            "probe_elapsed_s": probe_elapsed,
            "workers": answer.get("workers"),
            "children": answer.get("children"),
            "group_samples": sampler.samples,
            "group_left": len(group_left),
        },
    )
    _say(capsys, line)
    _record(
        case,
        {
            "kind": "classification",
            "state": run.reason,
            "result": run.result,
            "expected": expected,
            "gated": case != "corner_sigkill" or reached,
            "cpu_s": convert.watch.cpu_s,
            "signal": signal_number,
            "exit": exit_code,
            "end": convert.watch.watched.end,
            "running_peak": sampler.running_peak,
            "processes_peak": sampler.processes_peak,
            "group_samples": sampler.samples,
            "ms": run.ms,
            "target_cpu_s": target_cpu_s,
            "target_reached": reached,
            "probe": answer,
            "left": len(left),
            "zombies": len(found),
            "group_left": len(group_left),
            "substitute": SUBSTITUTE_PROBE if end == "sigkill" else SUBSTITUTE_PROBE_EXIT,
            "does_not_prove": NOT_PROVEN_PROBE,
        },
    )

    assert _closed(run.result, run.reason) in CLOSED_REASONS, line
    assert left == [], line
    assert found == [], line
    assert group_left == [], line
    # The probe ran in the jail and wrote its answer: without it nothing below is about the probe.
    assert answer.get("phase") == "done", line
    if case == "corner_sigkill":
        if not reached:
            # A measurement, not a gate: the line says how far the probe came in its wall budget.
            pytest.skip(f"the probe did not reach {target_cpu_s} CPU s: {line}")
        # More than one core within the wall clock, measured by the runner itself.
        assert convert.watch.cpu_s is not None, line
        assert isinstance(probe_elapsed, (int, float)), line
        assert convert.watch.cpu_s > probe_elapsed, line
    assert (run.result, run.reason) == ("failed", expected), line
    expected_signal = 9 if end == "sigkill" else None
    assert signal_number == expected_signal, line


def product_path_source(tmp_path: Path) -> Path:
    """A two page DOCX: the pre-check and the cleaner pass it fast, then the probe stands in for soffice."""
    return docx_with_pages(tmp_path / "corner.docx", 2)


# -- case 4: reachability with real LibreOffice ---------------------------------------------------


@pytest.mark.parametrize(("cap", "cap_bytes"), REAL_CAPS)
async def test_real_soffice_cores_and_processes_on_a_heavy_docx(
    cap: str,
    cap_bytes: int | None,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert become_subreaper()
    case = f"soffice_real_{cap}"
    job_id = JOBS[case]
    pictures = [gradient_png(CORNER_SIDE, variant) for variant in range(CORNER_IMAGES)]
    source = corner_docx(tmp_path / "heavy.docx", TEXT_PAGES, pictures)
    if cap_bytes is not None:
        monkeypatch.setattr(soffice, "command", capped_command(cap_bytes))
    timed = TimedConvert()
    watch = timed.watch
    with PeakSampler(comm=SOFFICE_BIN) as sampler:
        run = await product_path.run_product(source, job_id, tmp_path / "job", timed)
    left = leftovers(job_id)
    found = await asyncio.to_thread(settled_zombies)
    exit_code, signal_number = end_numbers(watch.watched.end)
    corner = signal_number == 9 and watch.cpu_s is not None and watch.cpu_s >= CORNER_TARGET_CPU_S and run.ms < 120_000
    line = corner_line(
        case,
        {
            "state": run.reason,
            "result": run.result,
            "cpu_s": watch.cpu_s,
            "signal": signal_number,
            "exit": exit_code,
            "threads_peak": sampler.threads_peak,
            "running_peak": sampler.running_peak,
            "processes_peak": sampler.processes_peak,
            "vmpeak_kb": sampler.vmpeak_kb,
            "elapsed_s": round(run.ms / 1000, 1),
            "target_reached": corner,
            "left": len(left),
            "zombies": len(found),
            "soffice": watch.watched.end,
            "convert_cpu_s": timed.convert_cpu_s,
            "samples": sampler.samples,
            "bytes": source.stat().st_size,
        },
    )
    _say(capsys, line)
    _record(
        case,
        {
            "kind": "reachability",
            "cap": cap,
            "cap_bytes": cap_bytes,
            "state": run.reason,
            "result": run.result,
            "cpu_s": watch.cpu_s,
            "convert_cpu_s": timed.convert_cpu_s,
            "signal": signal_number,
            "exit": exit_code,
            "end": watch.watched.end,
            "threads_peak": sampler.threads_peak,
            "running_peak": sampler.running_peak,
            "processes_peak": sampler.processes_peak,
            "vmpeak_kb": sampler.vmpeak_kb,
            "as_limit": ",".join(sorted(sampler.as_limits)) or DASH,
            "samples": sampler.samples,
            "ms": run.ms,
            "pages": TEXT_PAGES + CORNER_IMAGES,
            "images": CORNER_IMAGES,
            "image_side": CORNER_SIDE,
            "bytes": source.stat().st_size,
            "corner_reached": corner,
            "left": len(left),
            "zombies": len(found),
            "substitute": SUBSTITUTE_REAL,
            "does_not_prove": NOT_PROVEN_REAL,
        },
    )

    assert _closed(run.result, run.reason) in CLOSED_REASONS, line
    assert left == [], line
    assert found == [], line
    # The file reached LibreOffice and the sampler saw it: an empty measurement is red, never green.
    assert watch.watched.end is not None, line
    assert sampler.samples > 0, line
    assert timed.convert_cpu_s is not None, line
