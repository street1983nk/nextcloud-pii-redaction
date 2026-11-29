"""The diagnostics of tests/refusal.py: which pre-check piece refuses a package, and by which limit (quick 261129-aq1).

Local and fast: the packages are built here, the product check functions are the real ones.
"""

import io
import struct
import zipfile
from pathlib import Path

from PIL import Image

from pii_redaction_backend.intake.limits import ZIP_MAX_MEMBER_BYTES
from tests import risk_images
from tests.refusal import Refusal, first_refusal

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
LARGE_SIDE = 20_000
BLOCK = 1024 * 1024


def _png(side: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (side, side), (200, 40, 40)).save(out, "PNG")
    return out.getvalue()


def test_a_small_docx_passes_every_check(tmp_path: Path) -> None:
    path = risk_images.docx_with_image(tmp_path / "small.docx", _png(16), "png")
    assert first_refusal(path) == Refusal("-", "ok", "-")


def test_a_member_over_the_member_limit_is_named_by_the_zip_check(tmp_path: Path) -> None:
    path = tmp_path / "member.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive, archive.open("big.bin", "w") as out:
        left = ZIP_MAX_MEMBER_BYTES + 1
        zeros = bytes(BLOCK)
        while left > 0:
            out.write(zeros[: min(BLOCK, left)])
            left -= BLOCK
    # Small on disk, large declared: the zip check judges the declaration, never the bytes.
    assert path.stat().st_size < ZIP_MAX_MEMBER_BYTES // 100
    assert first_refusal(path) == Refusal("zip", "too_large", "member")


def test_a_frame_over_the_image_limit_is_named_by_the_image_check(tmp_path: Path) -> None:
    # IHDR of 20000 x 20000 (400 M pixels), 8 bit RGB, then an empty IDAT: the header walk of the
    # image check stops at the first IDAT, no pixel data is needed.
    ihdr = struct.pack(">IIBBBBB", LARGE_SIDE, LARGE_SIDE, 8, 2, 0, 0, 0)
    data = PNG_SIGNATURE + risk_images.png_chunk(b"IHDR", ihdr) + risk_images.png_chunk(b"IDAT", b"")
    path = risk_images.docx_with_image(tmp_path / "frame.docx", data, "png")
    assert first_refusal(path) == Refusal("image", "too_large", "frame")
