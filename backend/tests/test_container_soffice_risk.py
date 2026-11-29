"""Risk proof: what the LibreOffice of the image decodes, against what the image check counts (quick 261129-7ze).

Owner rule 29.11.2026, "Risiko immer nachgehen". The image check (intake/imagecheck.py after quicks
261129-74c and 261129-82f) rests on assumptions about libjpeg, libtiff and the LibreOffice
importers (jpegc, dibtools, the PNG and GIF readers) taken from the sources and from a local
LibreOffice 26.2.4.2 on Windows. This module measures them against the LibreOffice of the test
image, one line per crafted image (tests/risk_images.py, CASES). Measurement only: the product
files are unchanged, every refutation becomes a follow-up quick (SUMMARY.md of 261129-7ze).

1. soffice.convert is called directly, the very step the runner calls in _soffice after the
   pre-check and the cleaner (jail profile soffice, RLIMIT_AS 2304 MiB, RLIMIT_CPU unchanged, a
   fresh hardened profile, the process group reaped). The pre-check and the cleaner are left out
   on purpose: both run imagecheck.check_images in their own jail and would refuse the images
   before LibreOffice sees them. The packages hold nothing the cleaner changes (no macros, no
   external links). The uncompressed BMP and TIFF members of 8000 x 8000 (192 MB) are over
   ZIP_MAX_MEMBER_BYTES, so the product refuses them as too_large before any pixel is counted;
   here they show what LibreOffice would do.
2. 8000 x 8000 (64 Mpx), under MAX_IMAGE_PIXELS, so ours is a count for every readable case.
3. decoded=yes when vmhwm_kb - base_vmhwm_kb >= threshold_kb = 0.5 x width x height x bytes per
   pixel / 1024 (3 for RGB, 1 for GIF), base the 16 x 16 baseline of the same format and package.
   frames_est (APNG, GIF cases) is the delta over the delta of the control of that format.
4. amd64 only: decoding is the same Debian source on arm64, and the arm64 job has no room. Each
   run has a wall of RISK_WALL_S; after RISK_BUDGET_S the remaining cases are skipped with a
   SOFFICE-RISK-SKIP line and the test fails as an incomplete measurement.
5. Quick 261129-aq1, measurement risk 7: the uncompressed BMP members are 192 MB, so a delta may be
   LibreOffice reading the stream, not decoding. Compact rows separate the two: RLE8/RLE4 BMPs of
   about 528 KB for 8000 x 8000 (family bmp_rle, measured against their own baseline base_bmp_rle8
   and control ctl_bmp_rle8 at one byte per pixel), bmp_stream_twin (the 192 MB body behind an
   unreadable DIB header, against the bmp baseline: the stream read alone) and ctl_tiff_deflate
   (the compact TIFF control, against the tiff baseline). Baselines and controls are looked up by
   Case.key, (family or format, container). 53 runs; the compact members pass zipcheck, so a
   compact implausible BMP read decoded=yes would be an undercount of the product.

Lines in the job log:

    SOFFICE-RISK-VERSION package=<name> version=<dpkg version|->
    SOFFICE-RISK case= fmt= container=<docx|odt> role=<baseline|control|case> ours=<pixels|word>
        decoded=<yes|no|-> vmhwm_kb= vmpeak_kb= base_vmhwm_kb= threshold_kb= frames_est=<n|-> samples=
        as_limit= soffice=<pdf|timeout|exit=..|no_pdf|-> pages=<n|-> ms=
    SOFFICE-RISK-TAIL case= tail=<stderr tail of soffice>
    SOFFICE-RISK-SKIP case= reason=budget
    JAIL-ZOMBIES after=risk n=<n>

Asserted is only the measurement: soffice.bin sampled in every run under exactly the product cap,
every baseline ended with a PDF, every control decoded=yes, no leftover profile or socket, no
zombie, no budget skip. Neither ours nor decoded nor the end of a crafted case is asserted.
"""

import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Final

import pytest

from pii_redaction_backend.intake import imagecheck
from pii_redaction_backend.intake.verdict import Rejected
from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper
from tests import risk_images
from tests.test_container_corpus import DASH, Sampler, WatchedConvert, leftovers
from tests.test_jail_container import settled_zombies

pytestmark = [pytest.mark.container, pytest.mark.linux]

RISK_SIDE: Final = 8000
RISK_WALL_S: Final = 60.0
RISK_BUDGET_S: Final = 1500.0
JOB_BASE: Final = 990_800
AMD64: Final = frozenset({"x86_64", "amd64"})
LO_PACKAGE: Final = "libreoffice-core-nogui"
TAIL_CHARS: Final = 600


def _say(capsys: pytest.CaptureFixture[str], line: str) -> None:
    """Outside the capture, right away, so the line stands in the job log even if a later run hangs."""
    with capsys.disabled():
        print(line, flush=True)


def _version() -> str:
    tool = shutil.which("dpkg-query")
    if tool is None:
        return DASH
    result = subprocess.run(  # noqa: S603 - a fixed tool with fixed arguments
        [tool, "-W", "-f", "${Version}", LO_PACKAGE], capture_output=True, text=True, check=False, timeout=10
    )
    return result.stdout.strip() or DASH


def _ours(data: bytes) -> str:
    try:
        return str(imagecheck.member_pixels(data))
    except Rejected as exc:
        return exc.verdict


def _package(case: risk_images.Case, folder: Path, data: bytes) -> Path:
    ext = risk_images.EXTENSIONS[case.fmt]
    path = folder / f"{case.name}.{case.container}"
    if case.container == "odt":
        return risk_images.odt_with_image(path, data, ext)
    return risk_images.docx_with_image(path, data, ext)


def _threshold_kb(case: risk_images.Case) -> int:
    width, height = case.size(RISK_SIDE)
    return width * height * case.bpp // 2048


def _multi_frame(case: risk_images.Case) -> bool:
    return case.role == "case" and (case.name.startswith("apng") or case.fmt == "gif")


async def test_libreoffice_decodes_the_crafted_images_as_the_image_check_assumes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    if platform.machine().lower() not in AMD64:
        pytest.skip("risk proof on amd64 only: job budget, quick 261129-7ze")
    assert become_subreaper()
    lines = [f"SOFFICE-RISK-VERSION package={LO_PACKAGE} version={_version()}"]
    _say(capsys, lines[0])
    cap = str(PROFILES["soffice"].address_space)
    base: dict[tuple[str, str], int] = {}
    control_delta: dict[tuple[str, str], int] = {}
    runs: list[dict[str, object]] = []
    left: dict[str, list[str]] = {}
    started = time.monotonic()
    for index, case in enumerate(risk_images.CASES):
        if time.monotonic() - started > RISK_BUDGET_S:
            for rest in risk_images.CASES[index:]:
                lines.append(f"SOFFICE-RISK-SKIP case={rest.name} reason=budget")
                _say(capsys, lines[-1])
            break
        job_id = JOB_BASE + index
        data = case.make(RISK_SIDE)
        ours = _ours(data)
        src = _package(case, tmp_path, data)
        del data
        outdir = tmp_path / f"out-{index}"
        watched = WatchedConvert()
        with Sampler() as sampler:
            start = time.monotonic()
            try:
                await watched(src, outdir, str(job_id), RISK_WALL_S)
            except KeyboardInterrupt:
                raise
            except BaseException:  # noqa: S110 - the end word is in watched.end, a crafted case may fail
                pass
            ms = round((time.monotonic() - start) * 1000)
        src.unlink(missing_ok=True)
        shutil.rmtree(outdir, ignore_errors=True)
        left[case.name] = leftovers(job_id)

        key = case.key
        threshold, decoded, frames_est = DASH, DASH, DASH
        if case.role == "baseline":
            base[key] = sampler.vmhwm_kb
            decoded = "no"
        elif sampler.samples and key in base:
            delta = sampler.vmhwm_kb - base[key]
            threshold_kb = _threshold_kb(case)
            threshold = str(threshold_kb)
            decoded = "yes" if delta >= threshold_kb else "no"
            if case.role == "control":
                control_delta[key] = delta
            elif _multi_frame(case) and control_delta.get(key, 0) > 0:
                frames_est = str(round(delta / control_delta[key]))
        as_limit = ",".join(sorted(sampler.as_limits)) or DASH
        runs.append(
            {
                "case": case,
                "decoded": decoded,
                "samples": sampler.samples,
                "vmpeak_kb": sampler.vmpeak_kb,
                "as_limit": as_limit,
                "soffice": watched.end,
            }
        )
        lines.append(
            f"SOFFICE-RISK case={case.name} fmt={case.fmt} container={case.container} role={case.role} "
            f"ours={ours} decoded={decoded} vmhwm_kb={sampler.vmhwm_kb} vmpeak_kb={sampler.vmpeak_kb} "
            f"base_vmhwm_kb={base.get(key, DASH)} threshold_kb={threshold} frames_est={frames_est} "
            f"samples={sampler.samples} as_limit={as_limit} soffice={(watched.end or DASH).replace(' ', '_')} "
            f"pages={DASH if watched.pages is None else watched.pages} ms={ms}"
        )
        _say(capsys, lines[-1])
        if watched.tail:
            lines.append(f"SOFFICE-RISK-TAIL case={case.name} tail={watched.tail.replace(chr(10), ' | ')[:TAIL_CHARS]}")
            _say(capsys, lines[-1])
    zombies = settled_zombies()
    lines.append(f"JAIL-ZOMBIES after=risk n={len(zombies)}")
    _say(capsys, lines[-1])
    report = "\n".join(lines)

    # The measurement only: never ours, decoded or the end of a crafted case.
    assert not [line for line in lines if line.startswith("SOFFICE-RISK-SKIP")], report
    assert len(runs) == len(risk_images.CASES), report
    for run in runs:
        case = run["case"]
        assert isinstance(case, risk_images.Case)
        assert run["samples"] != 0, (case.name, report)
        assert run["vmpeak_kb"] != 0, (case.name, report)
        assert run["as_limit"] == cap, (case.name, report)
        if case.role == "baseline":
            assert run["soffice"] == "pdf", (case.name, report)
        if case.role == "control":
            assert run["decoded"] == "yes", (case.name, report)
    assert {name: found for name, found in left.items() if found} == {}, report
    assert zombies == [], report
