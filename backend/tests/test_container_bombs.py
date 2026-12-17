"""L-02-10: decode bombs in carriers the pixel pre-check leaves to the cap, measured against RLIMIT_AS (plan 02-34).

Owner decision 29.11.2026: imagecheck measures raster members only; SVG, office:binary-data and
EMF are left to the address space cap of soffice (2304 MiB, sandbox/profiles.py, AR-02-10). This
module measures that cap against one bomb per carrier form (tests/bomb_builders.py), every file
through the product path (tests/product_path.run_product: the real Runner, pre-check, cleaner,
soffice and render in their jails, only the Nextcloud side replaced), soffice.bin sampled through
/proc by tests/proc_sample.PeakSampler.

How the measurement can show a failure (plan checker 11.12.2026): a 256 MiB run of a bomb is
decided in advance (soffice already dies at start under 256 MiB with sh-1.docx), so the small cap
is used only on the HARMLESS twins, as a sensitivity control of the chain. What is said about a
bomb comes from comparing its VmPeak under the product cap with the VmPeak of the twin of the same
carrier form under the same cap, with a margin above the noise (MARGIN_FACTOR and MARGIN_KB):

    ja           the bomb ended failed AND its VmPeak is over the twin by the margin
    nein_billig  the bomb ended review AND its VmPeak is not over the twin by the margin
    unklar       every other mix

nein_billig does not say "LibreOffice does not read the carrier": it says the decoding was cheap or
did not happen. Both readings stay open in the measurement.

Gates (a red test, not a measurement): no leftovers and no zombies after any run; a reason of the
closed list; the soffice child really ran (samples over 0, VmPeak over 0, never too_large: a
too_large would mean the pre-check refused and the cap was never met); the limit soffice.bin ran
under is exactly the cap of the run. The resting carrier and every twin under the product cap end
review with a PDF whose picture path pikepdf sees (an image XObject, or more drawing operators than
the PDF of the text only carrier; pikepdf (qpdf) is neither LibreOffice, which wrote the PDF, nor PyMuPDF,
the project rule Gegenprobe nie mit dem Muster der Umsetzung), and their VmPeak is over the one of
the text only carrier. Every twin under 256 MiB ends failed.

The runs are parametrized in a fixed order (resting carrier, twins, bombs, small cap); the module
keeps their entries, and every run writes the whole dictionary into gap_l_02_10 of
out/measurements.json, so a red gate later still leaves the numbers of the earlier runs.

Lines in the job log:

    BOMB case=<run> cap_mib=<n> state=<reason|review> result=<word> elapsed_s=<n> exit=<n|-> soffice=<end>
        vmpeak_kb=<n> vmpeak_plain_kb=<n|-> vmhwm_kb=<n> samples=<n> as_limit=<limit> images_in_pdf=<n|->
        ops_in_pdf=<n|-> cap_effective=<ja|nein_billig|unklar|-> left=<n> zombies=<n>
    BOMB-TAIL case=<run> tail=<the stderr tail of a failed soffice>
"""

import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import pikepdf
import pytest

from pii_redaction_backend.sandbox.profiles import PROFILES
from pii_redaction_backend.sandbox.reaper import become_subreaper
from pii_redaction_backend.workers import child, soffice
from tests import product_path
from tests.conftest import record_measurement
from tests.proc_sample import PeakSampler
from tests.test_bomb_builders import bomb_cases
from tests.test_container_corpus import MIB, capped_command, leftovers, soffice_end
from tests.test_jail_container import settled_zombies

pytestmark = [pytest.mark.container, pytest.mark.linux]

SOFFICE_BIN: Final = "soffice.bin"
# Job ids of this module, apart from every other container test (990_200 to 990_984 are taken).
JOB_BASE: Final = 991_000
_PRODUCT = PROFILES["soffice"].address_space
assert _PRODUCT is not None
PRODUCT_CAP: Final = _PRODUCT
# The sensitivity control: one step of the 256 MiB grid, where sh-1.docx already fails (02-24).
SMALL_CAP: Final = 256 * MIB
# The margin a bomb has to be over its twin before "ja": 10 per cent AND 20 MiB. The VmPeak of one
# and the same failure under 256 MiB ranged from 246,052 to 308,028 kB in the earlier runs (about
# 25 per cent around small values); both conditions together keep noise from swapping ja and
# nein_billig. Recorded with every measurement, so the reading can be checked against the numbers.
MARGIN_FACTOR: Final = 1.10
MARGIN_KB: Final = 20_480

IDLE: Final = "odt_text_only"
# Bomb -> the harmless twin of the same carrier form.
TWIN: Final = {
    "emf_odt_picture": "emf_odt_picture_plain",
    "emf_odt_binary_data": "emf_odt_binary_data_plain",
    "emf_docx_media": "emf_docx_media_plain",
    "svg_use_odt": "svg_odt_plain",
    "svg_huge_odt": "svg_odt_plain",
}
PLAINS: Final = ("emf_odt_picture_plain", "emf_odt_binary_data_plain", "emf_docx_media_plain", "svg_odt_plain")
SMALL_SUFFIX: Final = "_256"
# run name -> (case of bomb_cases, small cap or not), in the order the runs go.
RUNS: Final[dict[str, tuple[str, bool]]] = {
    IDLE: (IDLE, False),
    **{plain: (plain, False) for plain in PLAINS},
    **{bomb: (bomb, False) for bomb in TWIN},
    **{plain + SMALL_SUFFIX: (plain, True) for plain in PLAINS},
}
# The closed list of outcomes of a DOCX or ODT through the product path for this module.
# index_failed, owner 2026-12-17 (plan 03-17, AR-03-12): since the index child of
# phase 3 runs behind the preview, a bomb may now end there instead of at the
# preview. Measured on emf_odt_binary_data (sandbox run 49851687229, amd64 74.0 s
# and VmPeak 1417080 kB, arm64 84.7 s and 1422016 kB, and in process without a
# container): its base64 EMF is one text node of 8289672 characters, office_units
# makes one XML unit of it and the index writer refuses it over MAX_INDEX_BYTES
# ("index size over the cap"). Fail-closed, nothing is left behind, and the twin
# with the small EMF still ends review in 3.3 s. Not indexing the text of binary
# carriers at all is a plan of its own.
CLOSED: Final = frozenset(
    {
        ("review", None),
        ("failed", "render_failed"),
        ("failed", "render_timeout"),
        ("failed", "too_large"),
        ("failed", "index_failed"),
    }
)
DASH: Final = "-"

_MEASURED: dict[str, dict[str, Any]] = {}


# -- the PDF, read with pikepdf (qpdf) --------------------------------------------------------------
#
# The plan names pypdf for this reading; pypdf is not a dependency of the project (pyproject.toml,
# uv.lock) and installing a package is not done in a plan without the owner. pikepdf is pinned and in
# the image, and qpdf is the same kind of independent reader the plan asks for: neither LibreOffice,
# which wrote the PDF, nor MuPDF. It counts objects and operators; it decides nothing in the product
# about a LibreOffice PDF.


def _xobjects(resources: Any, seen: set[tuple[int, int]]) -> tuple[int, int]:
    """Image XObjects and the operators of the form XObjects below these resources, each object once."""
    if resources is None or "/XObject" not in resources:
        return 0, 0
    images = operators = 0
    for _, target in resources.XObject.items():
        key = target.objgen
        if key != (0, 0):
            if key in seen:
                continue
            seen.add(key)
        subtype = target.get("/Subtype")
        if subtype == pikepdf.Name.Image:
            images += 1
        elif subtype == pikepdf.Name.Form:
            operators += len(pikepdf.parse_content_stream(target))
            inner = _xobjects(target.get("/Resources"), seen)
            images, operators = images + inner[0], operators + inner[1]
    return images, operators


def pdf_drawing(path: Path) -> tuple[int, int]:
    """Image XObjects and drawing operators (page content and form XObjects) of a PDF, read with pikepdf."""
    images = operators = 0
    seen: set[tuple[int, int]] = set()
    with pikepdf.open(path) as pdf:
        for page in pdf.pages:
            operators += len(pikepdf.parse_content_stream(page))
            inner = _xobjects(page.obj.get("/Resources"), seen)
            images, operators = images + inner[0], operators + inner[1]
    return images, operators


# -- one run ---------------------------------------------------------------------------------------


@dataclass(slots=True)
class CapturingConvert:
    """soffice.convert as the runner calls it; notes how it ended and keeps a copy of its PDF.

    The copy is needed because the runner removes its work folder; it is made by the test process,
    outside every jail, after soffice has ended.
    """

    stash: Path
    end: str | None = None
    exit: int | None = None
    tail: str = ""
    pdf: Path | None = None

    async def __call__(self, src: Path, outdir: Path, job_id: str, *args: Any) -> Path:
        try:
            pdf = await soffice.convert(src, outdir, job_id, *args)
        except BaseException as exc:
            self.end = soffice_end(exc)
            if isinstance(exc, child.ChildFailed):
                self.exit = exc.exit_code
                self.tail = exc.stderr_tail
            raise
        self.end, self.exit = soffice_end(None), 0
        self.stash.mkdir(parents=True, exist_ok=True)
        self.pdf = Path(shutil.copyfile(pdf, self.stash / "out.pdf"))
        return pdf


def cap_effective(bomb: dict[str, Any], plain: dict[str, Any] | None) -> str:
    """ja, nein_billig or unklar from result and VmPeak of a bomb against its twin (module text)."""
    if plain is None or not plain["vmpeak_kb"]:
        return "unklar"
    over = (
        bomb["vmpeak_kb"] >= plain["vmpeak_kb"] * MARGIN_FACTOR and bomb["vmpeak_kb"] - plain["vmpeak_kb"] >= MARGIN_KB
    )
    if bomb["result"] == "failed" and over:
        return "ja"
    if bomb["result"] == "review" and not over:
        return "nein_billig"
    return "unklar"


def _v(value: object) -> str:
    return DASH if value is None else str(value).replace(" ", "_")


def bomb_line(name: str, entry: dict[str, Any]) -> str:
    return (
        f"BOMB case={name} cap_mib={entry['cap_mib']} state={entry['reason'] or entry['result']} "
        f"result={entry['result']} elapsed_s={entry['elapsed_s']} exit={_v(entry['exit'])} "
        f"soffice={_v(entry['soffice'])} vmpeak_kb={entry['vmpeak_kb']} vmpeak_plain_kb={_v(entry['vmpeak_plain_kb'])} "
        f"vmhwm_kb={entry['vmhwm_kb']} samples={entry['samples']} as_limit={entry['as_limit']} "
        f"images_in_pdf={_v(entry['images_in_pdf'])} ops_in_pdf={_v(entry['ops_in_pdf'])} "
        f"cap_effective={_v(entry['cap_effective'])} left={len(entry['left'])} zombies={entry['zombies']}"
    )


def _measurement() -> dict[str, Any]:
    idle = _MEASURED.get(IDLE)
    return {
        "cases": dict(_MEASURED),
        "vmpeak_idle_kb": idle["vmpeak_kb"] if idle else None,
        "margin_factor": MARGIN_FACTOR,
        "margin_kb": MARGIN_KB,
        "product_cap_bytes": PRODUCT_CAP,
        "small_cap_bytes": SMALL_CAP,
        "complete": set(_MEASURED) == set(RUNS),
    }


@pytest.mark.parametrize("name", list(RUNS))
async def test_bomb_run(
    name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert become_subreaper()
    case, small = RUNS[name]
    fmt, build, _ = bomb_cases()[case]
    source = build(tmp_path / f"{case}.{fmt}")
    cap = SMALL_CAP if small else PRODUCT_CAP
    if small:
        monkeypatch.setattr(soffice, "command", capped_command(cap))
    job_id = JOB_BASE + list(RUNS).index(name)
    convert = CapturingConvert(tmp_path / "pdf")
    error: str | None = None
    run: product_path.ProductRun | None = None
    with PeakSampler(comm=SOFFICE_BIN) as sampler:
        try:
            run = await product_path.run_product(source, job_id, tmp_path / "work", convert)
        except Exception as exc:  # recorded first, raised by the gate below
            error = f"{type(exc).__name__}: {exc}"
    zombies = settled_zombies()
    drawing = pdf_drawing(convert.pdf) if convert.pdf is not None else None
    twin = None if small or case not in TWIN else _MEASURED.get(TWIN[case])
    entry: dict[str, Any] = {
        "case": case,
        "cap_mib": cap // MIB,
        "result": run.result if run else None,
        "reason": run.reason if run else None,
        "elapsed_s": round(run.ms / 1000, 1) if run else None,
        "soffice": convert.end,
        "exit": convert.exit,
        "vmpeak_kb": sampler.vmpeak_kb,
        "vmhwm_kb": sampler.vmhwm_kb,
        "samples": sampler.samples,
        "as_limit": ",".join(sorted(sampler.as_limits)) or DASH,
        "bytes": source.stat().st_size,
        "images_in_pdf": drawing[0] if drawing else None,
        "ops_in_pdf": drawing[1] if drawing else None,
        "vmpeak_plain_kb": twin["vmpeak_kb"] if twin else None,
        "cap_effective": None,
        "left": leftovers(job_id),
        "zombies": len(zombies),
        "jail_marks": run.jail_marks if run else None,
        "stages": list(run.stages) if run else [],
        "error": error,
    }
    if case in TWIN and not small:
        entry["cap_effective"] = cap_effective(entry, twin)
    _MEASURED[name] = entry
    lines = [bomb_line(name, entry)]
    if convert.tail:
        lines.append(f"BOMB-TAIL case={name} tail={convert.tail.replace(chr(10), ' | ')[:600]}")
    with capsys.disabled():
        print()
        print("\n".join(lines))
    record_measurement("gap_l_02_10", _measurement())
    report = "\n".join(lines)

    assert error is None, report
    assert run is not None, report
    assert entry["left"] == [], report
    assert entry["zombies"] == 0, report
    assert entry["jail_marks"] == 0, report
    assert (entry["result"], entry["reason"]) in CLOSED, report
    # The soffice child really ran, and under exactly the cap of this run.
    assert entry["reason"] != "too_large", report
    assert "converting" in entry["stages"], report
    assert entry["samples"] > 0, report
    assert entry["vmpeak_kb"] > 0, report
    assert entry["as_limit"] == str(cap), report
    if small:
        # Sensitivity control: the chain sees an abort under the small cap.
        assert entry["result"] == "failed", report
        return
    if name == IDLE:
        assert (entry["result"], entry["soffice"]) == ("review", "pdf"), report
        assert entry["ops_in_pdf"] is not None, report
        return
    if name in PLAINS:
        idle = _MEASURED.get(IDLE)
        assert idle is not None, f"the resting carrier did not run before {name}\n{report}"
        assert (entry["result"], entry["soffice"]) == ("review", "pdf"), report
        # The picture path: an image XObject, or more drawing operators than the text only carrier.
        assert entry["images_in_pdf"] > 0 or entry["ops_in_pdf"] > idle["ops_in_pdf"], report
        assert entry["vmpeak_kb"] > idle["vmpeak_kb"], report
    # A bomb: the measurement above is the result, nothing more is gated.


def test_gap_l_02_10_holds_every_run() -> None:
    """Runs last (file order): every run is in the measurement, and each bomb has its reading."""
    measurement = _measurement()
    record_measurement("gap_l_02_10", measurement)
    assert measurement["complete"], sorted(set(RUNS) - set(_MEASURED))
    for bomb in TWIN:
        assert _MEASURED[bomb]["cap_effective"] in {"ja", "nein_billig", "unklar"}, bomb
        assert _MEASURED[bomb]["vmpeak_plain_kb"] is not None, bomb
