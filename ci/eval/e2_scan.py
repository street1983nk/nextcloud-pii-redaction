"""The measuring side of level E2: leaks or does not leak, one file at a time (plan 04-13).

**This is the measuring side and not the checker.** The independent leak checker
of the product is built in phase 5 (LEAK-01 to LEAK-03) and may not import this
module, nor may this module import any part of the product. Both have to reach
the same verdict on the same files, and that comparison is only worth something
while the two share no line of code: a checker measured with the code it is
measured against proves that the code agrees with itself (pitfall 1, the
Gegenprobe rule of the owner). The rule is not left to this docstring.
tests/test_zoo_independence.py carries it as a gate in both directions, and the
gate names the duty of phase 5 to set the lock the other way round once the
checker exists.

What a verdict rests on: the channels of ci/zoo/proof.py, run over the known
values of a document instead of over the markers of a zoo class. The spike
measured why every one of them is needed. An overlay left 84 of 88 secrets
readable to both extractors, an incremental save left 81 in the first revision,
16 stood in the document properties and never in the page text, and an exact
comparison already missed 7 of 88 on the unredacted original (spike 5.2,
pitfalls 8 and 9).

    scan(blob, values, original=..., fuzzy=...)   the verdict over one file
    Verdict                                       leaks, clean or void
    Finding                                       channel, place, fingerprint

Three rules stand in the code and not in a comment:

    the duty before the row   every scan runs the positive control on the
                              unredacted original first. A value that cannot
                              even be found there voids the verdict, because a
                              measurement whose apparatus is blind reports
                              "clean" for every file (T-04-06).
    void is not clean         a channel that could not run at all (a missing
                              tesseract, a container this side does not know)
                              makes the verdict void. "No finding" and "could
                              not look" are never the same answer.
    no value in a verdict     a finding names the channel, the place and the
                              fingerprint of the value, never the value, so a
                              public job log stays free of it (T-04-04,
                              T-04-08). The fingerprint is the one of
                              ci/eval/match.py, so both halves of the
                              repository name a leak the same way.

No PDF library of its own, no renderer, no product import, no pymupdf and no
pikepdf: everything structural comes from the channel module beside the zoo,
and the arithmetic of the fingerprint and of the control from match.py.
"""

import functools
import importlib.util
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from types import ModuleType
from typing import Any, Final

__all__ = ["WORDS", "Finding", "Verdict", "scan"]

HERE: Final = Path(__file__).resolve().parent
ZOO: Final = HERE.parent / "zoo"
PROOF: Final = "proof.py"
MATCH: Final = "match.py"

#: The three words a verdict can carry, and there is no fourth.
LEAKS: Final = "leaks"
CLEAN: Final = "clean"
VOID: Final = "void"
WORDS: Final = (LEAKS, CLEAN, VOID)

#: How far into a file the PDF header is looked for; a file may carry junk in front of it.
HEAD_BYTES: Final = 1024
PDF_MAGIC: Final = b"%PDF"
ZIP_MAGIC: Final = b"PK\x03\x04"
#: The channels, spelled as ci/zoo/proof.py spells them.
RAW_STREAM: Final = "pdf_raw_stream"
TEXT_TWO: Final = "pdf_text_two"
STRUCTURE: Final = "pdf_structure"
REVISIONS: Final = "pdf_revisions"
IMAGE_OCR: Final = "embedded_image_ocr"
ZIP_RAW: Final = "zip_member_raw"
#: Both revisions of a file that has two: the old state and what was appended to it.
BOTH_REVISIONS: Final = ("first", "second")
#: Packages that may sit inside a package; the chart cache of Z12 hides a value exactly there.
NESTED: Final = ("*.docx", "*.xlsx", "*.pptx", "*.odt", "*.ods", "*.zip")
#: Members that can carry a value as pixels.
PICTURES: Final = (".png", ".jpg", ".jpeg")


class ScanError(ValueError):
    """Anything that must stop a measurement before a verdict is formed."""


def _sibling(folder: Path, name: str) -> ModuleType:
    """One module of this repository's measuring side, loaded from its file and not over sys.path."""
    spec = importlib.util.spec_from_file_location(f"ci_{folder.name}_{name[:-3]}", folder / name)
    if spec is None or spec.loader is None:
        msg = f"ci/{folder.name}/{name} cannot be loaded"
        raise ScanError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.cache
def channels() -> ModuleType:
    """ci/zoo/proof.py: the one module that knows how to look into a file."""
    return _sibling(ZOO, PROOF)


@functools.cache
def matching() -> ModuleType:
    """ci/eval/match.py: the fingerprint of a value and the shape of a positive control."""
    return _sibling(HERE, MATCH)


@dataclass(frozen=True, slots=True)
class Finding:
    """One place a known value was found; it carries the fingerprint, never the value.

    revision is set for the revision channel only, and it is the revision the
    value stands in ("first" for the state before an incremental save).
    """

    fingerprint: str
    channel: str
    place: str
    revision: str | None = None


@dataclass(frozen=True, slots=True)
class Verdict:
    """What one file was found to be: leaks, clean or void, and why.

    control is the positive control on the unredacted original. A verdict whose
    control failed is void and never clean, and so is a verdict a channel could
    not form at all.
    """

    findings: tuple[Finding, ...]
    refused: tuple[str, ...]
    control: Any

    @property
    def leaks(self) -> bool:
        """True as soon as one known value was found anywhere in the file."""
        return bool(self.findings)

    @property
    def valid(self) -> bool:
        """True while the control held and every channel of this file could run."""
        return bool(self.control.ok) and not self.refused

    @property
    def word(self) -> str:
        """The one word of this verdict; a found leak stays a leak even when a channel refused."""
        if self.findings:
            return LEAKS
        return CLEAN if self.valid else VOID


def scan(blob: bytes, values: Sequence[str], *, original: bytes, fuzzy: bool = True) -> Verdict:
    """Whether a known value of this document still stands in this file.

    ``blob`` is the file under measurement and ``original`` the unredacted
    document every one of ``values`` has to be findable in; the control over it
    is a duty and not an option, which is why it has no default. ``fuzzy``
    switches the unsharp comparison of the two extractors off, which is the
    counter check of the harness and never a mode of a measurement row.
    """
    wanted = _wanted(values)
    control, control_refusals = _control(original, wanted, fuzzy=fuzzy)
    findings, refusals = _probe(blob, wanted, fuzzy=fuzzy)
    return Verdict(tuple(findings), (*control_refusals, *refusals), control)


def _wanted(values: Sequence[str]) -> dict[str, str]:
    """The values by fingerprint; the fingerprint is the slot name every channel reports back."""
    wanted = {matching().fingerprint(value): value for value in values if value}
    if not wanted:
        msg = "no value to look for: a measurement without a value is no measurement"
        raise ScanError(msg)
    return wanted


def _control(original: bytes, wanted: Mapping[str, str], *, fuzzy: bool) -> tuple[Any, tuple[str, ...]]:
    """Every value has to be findable in the unredacted original, with the same channels."""
    findings, refusals = _probe(original, wanted, fuzzy=fuzzy)
    seen = {finding.fingerprint for finding in findings}
    missing = tuple(sorted(print_ for print_ in wanted if print_ not in seen))
    control = matching().Control(ok=not missing, found=len(wanted) - len(missing), wanted=len(wanted), missing=missing)
    return control, tuple(f"positive control: {reason}" for reason in refusals)


def _probe(blob: bytes, wanted: Mapping[str, str], *, fuzzy: bool) -> tuple[list[Finding], tuple[str, ...]]:
    """Every channel this container has against every value; the places carry no value."""
    plan = _plan(blob, fuzzy=fuzzy)
    if not plan:
        return [], (f"this side knows no container of a file that begins with {blob[:4]!r}",)
    known = channels().CHANNELS
    findings: list[Finding] = []
    refusals: list[str] = []
    for spec in plan:
        finding = known[spec["kind"]](spec, blob, wanted)
        for print_, where in finding.where.items():
            channel, _, place = where.partition(":")
            # The place of the revision channel begins with the revision and may go on with
            # the stream the value stood in ("first stream 3"); the revision is its first word.
            revision = place.split(" ", 1)[0] if channel == REVISIONS else None
            findings.append(Finding(print_, channel, place, revision))
        refusals.extend(finding.refused)
    return findings, tuple(refusals)


def _plan(blob: bytes, *, fuzzy: bool) -> list[dict[str, Any]]:
    """Which channels this file can answer at all; an empty plan is no verdict.

    A channel that cannot apply to a file is left out instead of asked and
    refused: a single revision is not a fault of the file, and neither is a
    document without a picture. What stays in the plan has to run, so every
    refusal that does come back voids the verdict.
    """
    if PDF_MAGIC in blob[:HEAD_BYTES]:
        return _pdf_plan(blob, fuzzy=fuzzy)
    if blob.startswith(ZIP_MAGIC):
        return _zip_plan(blob)
    return []


def _pdf_plan(blob: bytes, *, fuzzy: bool) -> list[dict[str, Any]]:
    """Raw streams, both extractors, the structure, the revisions and the pictures of a PDF."""
    proof = channels()
    plan: list[dict[str, Any]] = [
        {"kind": RAW_STREAM},
        {"kind": TEXT_TWO, "fuzzy": fuzzy},
        {"kind": STRUCTURE},
    ]
    if proof.revisions(blob) > 1:
        plan.extend({"kind": REVISIONS, "revision": revision} for revision in BOTH_REVISIONS)
    if proof.images(blob, None):
        plan.append({"kind": IMAGE_OCR})
    return plan


def _zip_plan(blob: bytes) -> list[dict[str, Any]]:
    """Every part of a package, the embedded packages included, and the pictures among them."""
    members = _members(blob)
    if not members:
        return []
    plan: list[dict[str, Any]] = [{"kind": ZIP_RAW, "members": members, "recursive_into": NESTED}]
    pictures = tuple(name for name in members if name.lower().endswith(PICTURES))
    if pictures and channels().images(blob, pictures):
        plan.append({"kind": IMAGE_OCR, "members": pictures})
    return plan


def _members(blob: bytes) -> tuple[str, ...]:
    """The member names of a package, so the raw search covers every part and not a named few.

    Names only; every byte of a member is still read by the bounded walk of the
    channel module, which holds the size, the depth and the name of each one
    against the limits of the intake.
    """
    try:
        with zipfile.ZipFile(BytesIO(blob)) as archive:
            return tuple(info.filename for info in archive.infolist() if not info.is_dir())
    except (zipfile.BadZipFile, OSError, ValueError):
        return ()
