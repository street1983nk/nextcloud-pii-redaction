"""Which piece of the pre-check refuses a ZIP package, and by which limit (quick 261129-aq1).

Diagnostics for the container corpus test (tests/test_container_corpus.py), never imported by the
product: the product verdict stays one word (T-02-33). first_refusal mirrors the order of
workers/precheck._check for DOCX and ODT: zipcheck.check_zip, then xmlcheck.check_parts with its
names, then imagecheck.check_images. The first Rejected names the check ("zip", "xml" or "image")
and its verdict. For too_large the limit is named by this module's own reading of the package
against intake/limits.py, in the order of check_zip: entries, member, total, ratio, else the ODF
manifest; "part" for the XML check; for the image check "type" (a raster member without a parser,
refused by its signature), "frame" (one member over a limit by itself, MAX_IMAGE_PIXELS for a
single frame), "package" (the sum over MAX_PACKAGE_PIXELS), else "walk". Any other verdict gives
the limit "-".
"""

import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pii_redaction_backend.intake import imagecheck, limits, xmlcheck, zipcheck
from pii_redaction_backend.intake.verdict import Rejected

NONE: Final = "-"
TOO_LARGE: Final = "too_large"


@dataclass(frozen=True, slots=True)
class Refusal:
    check: str
    verdict: str
    limit: str


def _zip_limit(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
    if len(infos) > limits.ZIP_MAX_ENTRIES:
        return "entries"
    if any(info.file_size > limits.ZIP_MAX_MEMBER_BYTES for info in infos):
        return "member"
    if sum(info.file_size for info in infos) > limits.ZIP_MAX_TOTAL_BYTES:
        return "total"
    if any(
        info.file_size >= limits.ZIP_RATIO_MIN_BYTES
        and info.file_size > limits.ZIP_MAX_RATIO * max(info.compress_size, 1)
        for info in infos
    ):
        return "ratio"
    return "manifest"


def _image_limit(path: Path) -> str:
    total = 0
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if info.is_dir() or info.file_size > limits.ZIP_MAX_MEMBER_BYTES:
                continue
            data = archive.read(info)
            kind = imagecheck.sniff(data)
            if kind == "other":
                continue
            if kind == "refused":
                return "type"
            try:
                total += imagecheck.member_pixels(data)
            except Rejected as exc:
                if exc.verdict == TOO_LARGE:
                    return "frame"
                continue
            if total > limits.MAX_PACKAGE_PIXELS:
                return "package"
    return "walk"


def _limit(check: str, path: Path) -> str:
    if check == "zip":
        return _zip_limit(path)
    if check == "xml":
        return "part"
    return _image_limit(path)


def first_refusal(path: Path) -> Refusal:
    """The first pre-check piece that refuses the package, its verdict and, for too_large, the limit."""
    check = "zip"
    try:
        names = zipcheck.check_zip(path).names
        check = "xml"
        xmlcheck.check_parts(path, names)
        check = "image"
        imagecheck.check_images(path)
    except Rejected as exc:
        limit = _limit(check, path) if exc.verdict == TOO_LARGE else NONE
        return Refusal(check, exc.verdict, limit)
    return Refusal(NONE, "ok", NONE)
