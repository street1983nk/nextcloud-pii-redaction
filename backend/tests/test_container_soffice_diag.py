"""The end-to-end gate of the pixel pre-check and of render_timeout on the 1800107 conversions (quick 261128-st4).

Owner 28.11.2026, after the soffice diagnosis of quick 261128-qaa (run
46177278034): 1800107_pdf.odt needs its 4.58 GB VmPeak for 945,375,721 decoded
image pixels, and 1800107_pdf.docx is a CPU problem that more time does not
solve (its tiny copy, without pixels, still used 125.2 CPU s and ended with exit
137 at RLIMIT_CPU). Decisions 1 and 3 of the quick: the pixel pre-check refuses
the bomb with too_large before soffice starts, and soffice stopped by its wall
clock or RLIMIT_CPU is render_timeout.

The five runs of the diagnosis assumed an unlimited address space and product
runs of the bomb, which is now refused in seconds; the unjailed 900 s run cost
about 15 minutes per amd64 job for a question that is answered. They are gone.
What stays is a gate on both architectures, through the product path with the
product wall and the product cap of sandbox/profiles.py:

- 1800107_pdf.odt and 1800107_pdf.docx (the originals of the derived set):
  failed, too_large, soffice never called, no soffice.bin sampled;
- 1800107_pdf_tiny.odt (no pixels, 112 pages): review with a soffice PDF under
  the product cap (positive control: the cap does not break a real document);
- 1800107_pdf_tiny.docx: failed, render_timeout after about 120 s (ChildTimeout
  at the product wall of 120 s, or RLIMIT_CPU at 125 CPU s, whichever comes
  first; both are render_timeout).

The tiny copies come from the inventory step of sandbox.yml (ci/soffice_diag.py),
which also keeps SOFFICE-DIAG-IMAGES as an independent pixel count per run.

Lines in the job log:

    SOFFICE-GATE-RUN doc=<name> variant=<original|tiny> result= reason= soffice=<end|-> soffice_ms=<n|->
        vmpeak_kb= as_limit=
    JAIL-ZOMBIES after=gate n=<n>
"""

import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pytest

from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper
from tests import product_path
from tests.test_container_corpus import DASH, Sampler, WatchedConvert, leftovers, load_real_corpus
from tests.test_jail_container import settled_zombies

pytestmark = [pytest.mark.container, pytest.mark.linux]

REAL_DIAG_ENV: Final = "PII_REAL_DIAG"
MANIFEST: Final = "manifest.json"
JOB_BASE: Final = 990_700
ODT: Final = "1800107_pdf.odt"
DOCX: Final = "1800107_pdf.docx"
TINY_ODT: Final = "1800107_pdf_tiny.odt"
TINY_DOCX: Final = "1800107_pdf_tiny.docx"
# About 120 s: the product wall of soffice, or RLIMIT_CPU at 125 CPU s.
TIMEOUT_MS: Final = (100_000, 140_000)


@dataclass(slots=True)
class GateConvert:
    """The convert of the runner, counted and timed."""

    watched: WatchedConvert = field(default_factory=WatchedConvert)
    calls: int = 0
    ms: int | None = None

    async def __call__(self, src: Path, outdir: Path, job_id: str, *args: Any) -> Path:
        self.calls += 1
        started = time.monotonic()
        try:
            return await self.watched(src, outdir, job_id, *args)
        finally:
            self.ms = int((time.monotonic() - started) * 1000)


def _word(value: object) -> str:
    return DASH if value is None else str(value).replace(" ", "_")


def _files() -> dict[str, Path]:
    """The derived originals and their tiny copies; fails loudly when one is missing."""
    corpus = load_real_corpus(os.environ)
    diag = os.environ.get(REAL_DIAG_ENV, "")
    if not diag or not (Path(diag) / MANIFEST).is_file():
        pytest.fail(f"{REAL_DIAG_ENV} names no folder with {MANIFEST} (sandbox.yml makes and mounts it)")
    files = {
        ODT: corpus.derived / ODT,
        DOCX: corpus.derived / DOCX,
        TINY_ODT: Path(diag) / TINY_ODT,
        TINY_DOCX: Path(diag) / TINY_DOCX,
    }
    for name, path in files.items():
        if not path.is_file():
            pytest.fail(f"{name} is missing for the gate")
    return files


async def test_the_pixel_bomb_is_refused_and_the_cpu_bound_docx_ends_render_timeout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert become_subreaper()
    files = _files()
    cap = str(PROFILES["soffice"].address_space)
    runs = ((ODT, "original"), (DOCX, "original"), (TINY_ODT, "tiny"), (TINY_DOCX, "tiny"))
    measured: dict[str, dict[str, Any]] = {}
    lines: list[str] = []
    left: dict[str, list[str]] = {}
    jail_marks = 0
    for index, (name, variant) in enumerate(runs):
        job_id = JOB_BASE + index
        convert = GateConvert()
        with Sampler() as sampler:
            run = await product_path.run_product(files[name], job_id, tmp_path / f"run-{index}", convert)
        entry = {
            "result": run.result,
            "reason": run.reason,
            "soffice": convert.watched.end,
            "calls": convert.calls,
            "ms": convert.ms,
            "samples": sampler.samples,
            "vmpeak_kb": sampler.vmpeak_kb,
            "as_limit": ",".join(sorted(sampler.as_limits)) or DASH,
        }
        measured[name] = entry
        lines.append(
            f"SOFFICE-GATE-RUN doc={name} variant={variant} result={_word(entry['result'])} "
            f"reason={_word(entry['reason'])} soffice={_word(entry['soffice'])} soffice_ms={_word(entry['ms'])} "
            f"vmpeak_kb={entry['vmpeak_kb']} as_limit={entry['as_limit']}"
        )
        jail_marks += run.jail_marks
        if found := leftovers(job_id):
            left[name] = found
    zombies = settled_zombies()
    lines.append(f"JAIL-ZOMBIES after=gate n={len(zombies)}")
    with capsys.disabled():
        print()
        for line in lines:
            print(line)
    report = "\n".join(lines)

    # Decision 1: the bomb is refused by the pre-check, soffice never starts.
    for name in (ODT, DOCX):
        bomb = measured[name]
        assert (bomb["result"], bomb["reason"]) == ("failed", "too_large"), (name, report)
        assert bomb["calls"] == 0, (name, report)
        assert bomb["soffice"] is None, (name, report)
        assert bomb["samples"] == 0, (name, report)
    # Positive control: the tiny ODT converts under the product cap.
    tiny_odt = measured[TINY_ODT]
    assert (tiny_odt["result"], tiny_odt["soffice"]) == ("review", "pdf"), report
    assert tiny_odt["samples"] > 0, report
    assert tiny_odt["as_limit"] == cap, report
    # Decision 3: the CPU bound DOCX is stopped by time and says so.
    tiny_docx = measured[TINY_DOCX]
    assert (tiny_docx["result"], tiny_docx["reason"]) == ("failed", "render_timeout"), report
    assert tiny_docx["soffice"] not in {None, "pdf"}, report
    assert tiny_docx["ms"] is not None, report
    assert TIMEOUT_MS[0] <= tiny_docx["ms"] <= TIMEOUT_MS[1], report
    assert jail_marks == 0, report
    assert left == {}, report
    assert zombies == [], report
