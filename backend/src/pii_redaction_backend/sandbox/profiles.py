"""Fixed limits for every kind of child that touches a foreign file (D-02-05, D-02-07).

A profile is the whole budget of one child: wall clock, CPU seconds, address
space, the largest file it may write, open files, and the paths Landlock lets
it read or write. The values are constants on purpose (D-02-07): no admin
setting can loosen them, and a change is a reviewed commit.

The paths here are the system part only. The job paths (source file, work
folder, LibreOffice profile) are added per run by the jail (plan 02-08). No
profile names the persistent volume, /frpc.toml, /certs or /proc of another
process: those hold APP_SECRET, HP_SHARED_KEY and the frp client key, and a
parser that was taken over must not reach them (RESEARCH Pitfall 1).

The core size is always 0, so a crashing parser leaves no memory image with
document content behind. The process count limit is never set: the kernel counts
it for the whole uid 10001, which Findling and AV share on the same host, so a
limit for one child would make children of the other apps fail at random.
"""

import types
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

# config only, never index/ or workers/: every child of the leak checker needs this
# module, and through it the checker would hold the document model and PyMuPDF
# (LEAK-01, held by the import tests in tests/test_config.py).
from pii_redaction_backend.config import MAX_INDEX_BYTES, MAX_SOURCE_BYTES, TESSDATA

MIB: Final = 1024 * 1024
GIB: Final = 1024 * MIB

# CPU seconds are the wall clock plus this margin, so the wall clock in the
# server (killpg) fires first and the CPU limit is only the backstop.
CPU_MARGIN_S: Final = 5

# A file the sanitizer writes is the cleaned copy of the source; it can grow a
# little when the archive is written anew. 10 % on top of the largest source,
# rounded up to a whole 16 MiB step: 288 MiB for the 256 MiB source limit.
_SANITIZE_STEP: Final = 16 * MIB
SANITIZE_FILE_SIZE: Final = -(-(MAX_SOURCE_BYTES * 11 // 10) // _SANITIZE_STEP) * _SANITIZE_STEP

# What every child may read: the interpreter, the libraries, the app code and
# the two harmless devices. /lib64 exists on amd64 only; missing paths are
# skipped by the Landlock layer.
SYSTEM_READ: Final[tuple[str, ...]] = (
    "/usr",
    "/lib",
    "/lib64",
    "/etc",
    "/app/.venv",
    "/app",
    "/dev/null",
    "/dev/urandom",
)

# LibreOffice reads its own installation and the fonts on top.
SOFFICE_READ: Final[tuple[str, ...]] = (*SYSTEM_READ, "/usr/share/fonts", "/usr/lib/libreoffice")

# LibreOffice binds its single-instance pipe as a Unix socket at
# /tmp/OSL_PIPE_<user>_SingleOfficeIPC_<hash> (sal/osl/unx/pipe.cxx: /tmp
# whenever access(2) calls it writable, and Landlock does not answer access(2)).
# Without it soffice ends with a bootstrap error before it opens the document
# (desktop/source/app/app.cxx, IPC_STATUS_PIPE_ERROR). The rule grants only the
# creation of a socket below /tmp: no file, no folder, no removal, no read.
# Its temporary files go to TMPDIR inside the job profile (workers/soffice.py).
SOFFICE_SOCKETS: Final[tuple[str, ...]] = ("/tmp",)  # noqa: S108 - socket creation only, see above


@dataclass(frozen=True, slots=True)
class Profile:
    """The fixed budget of one kind of child."""

    name: str
    wall_s: float
    cpu_s: int
    # None means no address space limit. No profile uses it since plan 02-28:
    # detect got a measured cap as well (owner 2026-12-14).
    address_space: int | None
    file_size: int
    open_files: int
    read_paths: tuple[str, ...]
    write_paths: tuple[str, ...]
    # A Python child gets one malloc arena before it parses (Findling pattern).
    python_child: bool
    # Always 0: no core file with document content.
    core: int = 0
    # Folders below which the child may only create a Unix socket.
    socket_paths: tuple[str, ...] = ()
    # seccomp refuses connect() with EACCES for every address family.
    deny_connect: bool = False


def _profile(
    name: str,
    *,
    wall_s: int,
    address_space: int | None,
    file_size: int,
    open_files: int = 256,
    read_paths: tuple[str, ...] = SYSTEM_READ,
    python_child: bool = True,
    socket_paths: tuple[str, ...] = (),
    deny_connect: bool = False,
) -> Profile:
    return Profile(
        name=name,
        wall_s=float(wall_s),
        cpu_s=wall_s + CPU_MARGIN_S,
        address_space=address_space,
        file_size=file_size,
        open_files=open_files,
        read_paths=read_paths,
        write_paths=(),
        python_child=python_child,
        socket_paths=socket_paths,
        deny_connect=deny_connect,
    )


# connect() refused for every family (seccomp, deny_connect): a child of
# soffice, render, precheck and sanitize reaches no socket, the HaRP socket of the server included. soffice
# first (owner 17.11., secure-phase SOCKET-CONNECT); render, precheck and
# sanitize after the sandbox run of df2d2e5 (R2, PROFILE-DENY-CONNECT: ok=ja
# and product_ok=ja with no audit event on amd64 and arm64; owner 17.11.).
# detect after the sandbox run 46123496042 of 4fd4b05 (PROFILE-DENY-CONNECT
# detect/detect: ok with presidio, spaCy and GLiNER2 loaded, amd64 and arm64;
# owner 28.11.). ocr is closed as well (owner 28.11.); since plan 02-35 the
# image ships tesseract and the profile is measured with real OCR work under
# the refusal (L-02-13, and OCR-GATE on the pushed digest in run 49567409866).
# No profile keeps connect() any more.

PROFILES: Final[Mapping[str, Profile]] = types.MappingProxyType(
    {
        # MuPDF renders one page to PNG: 60 s like the phase 1 deadline, 1 GiB
        # address space, the PNG of a large page stays far below 512 MiB.
        "render": _profile("render", wall_s=60, address_space=GIB, file_size=512 * MIB, deny_connect=True),
        # The pre-check only answers with a verdict file of a few hundred bytes.
        "precheck": _profile("precheck", wall_s=60, address_space=GIB, file_size=MIB, deny_connect=True),
        # The sanitizer writes the cleaned copy of the source.
        "sanitize": _profile("sanitize", wall_s=60, address_space=GIB, file_size=SANITIZE_FILE_SIZE, deny_connect=True),
        # LibreOffice: 120 s like phase 1; it opens many files at start.
        # It may bind its own pipe, connect() is refused (see above).
        # RLIMIT_AS (D-02-13), owner 2026-11-28, quick 261128-st4: the security
        # boundary against decode bombs. 1.5 x VmPeak 1432624 kB of
        # BMBF_BuFI-2024_Hauptband_pdf.odt (arm64, run 46167327129), the highest
        # outside the pixel bomb, rounded up to a multiple of 256 MiB = 2304 MiB.
        # 1800107_pdf.odt (VmPeak 4576892 kB, 945,375,721 pixels, run 46177278034)
        # is excluded: the pixel pre-check (intake/imagecheck.py) refuses it before
        # soffice starts. The tiny ODT of it peaks at 870400 kB. An abort under the
        # cap ends as render_failed with nothing left behind.
        "soffice": _profile(
            "soffice",
            wall_s=120,
            address_space=2304 * MIB,
            file_size=512 * MIB,
            open_files=1024,
            read_paths=SOFFICE_READ,
            python_child=False,
            socket_paths=SOFFICE_SOCKETS,
            deny_connect=True,
        ),
        # Tesseract on one page image.
        "ocr": _profile(
            "ocr", wall_s=120, address_space=GIB, file_size=512 * MIB, python_child=False, deny_connect=True
        ),
        # The detector loads torch and writes only findings.
        # RLIMIT_AS (AR-02-12), owner 2026-12-14, plan 02-28: 1.5 x the highest
        # VmPeak of the detect work in its jail, 6533904 kB (arm64; amd64 5676924 kB),
        # sandbox run 49241106942 of 6154e47, rounded up to a multiple of 256 MiB
        # = 9728 MiB, one value for both architectures (the amd64 proposal was
        # 8448 MiB). The ladder of 1.25, 1.5 and 2 x VmPeak reached done on both.
        # This replaces the old line "no RLIMIT_AS for the torch worker": the
        # measured torch stack runs through under the cap.
        # Wall clock 3600 s, owner 2026-12-14: 300 pages at 8 to 11 s each come to
        # 2400 to 3300 s. That is a projection from the research, not a measurement
        # of the real detection child, which comes in a later phase.
        "detect": _profile("detect", wall_s=3600, address_space=9728 * MIB, file_size=64 * MIB, deny_connect=True),
        # The index child (plan 03-11) reads the source with MuPDF or the
        # original with lxml, plus the preview PDF, and writes only <outdir>/index
        # and hints.json.
        # RLIMIT_AS (AR-03-09), owner 2026-12-17, plan 03-17: 1.5 x the highest
        # VmPeak of the index work on the real corpus, 559316 kB (arm64; amd64
        # 535044 kB, both on real/1800107.pdf with 112 pages), sandbox run
        # 49851687229 of 5879d13, rounded up to a multiple of 256 MiB = 1024 MiB,
        # one value for both architectures. The ladder of 1.25, 1.5 and 2 x VmPeak
        # (768, 1024, 1280 MiB) ran through on both, so the chosen cap carries the
        # work itself. The highest VmPeak measured at all, 816 MiB of the 451 page
        # BMBF_BuFI ODT, also stays under it; the pre-check refuses that file as
        # too_many_pages before the index child starts.
        # Wall clock 510 s, owner 2026-12-17: 2 x the worst measured duration per
        # page inside the page cap, 838.6 ms (arm64, real/1800107.pdf, 93923 ms for
        # 112 pages), projected to the 300 pages of MAX_PAGES = 503.2 s, rounded up
        # to a multiple of 30 s. The old 300 s were a start value and too tight:
        # the 451 page ODT ran into them on both architectures (word=timeout).
        "index": _profile("index", wall_s=510, address_space=1024 * MIB, file_size=MAX_INDEX_BYTES, deny_connect=True),
        # The OCR child (plan 03-12): MuPDF's built-in Tesseract on one candidate
        # page, one child per page, appends one ocr unit to <outdir>/index and
        # writes ocr-<page>.json; not the ocr profile of the Tesseract CLI
        # (L-02-13), which stays as it is.
        # RLIMIT_AS (AR-03-10), owner 2026-12-17, plan 03-17: 1.5 x the highest
        # VmPeak of one OCR child, 893068 kB (arm64; amd64 892192 kB, both on
        # fixture/pdf_ocr_large.pdf page 1, the page above the render cap), sandbox
        # run 49851687229 of 5879d13, rounded up to a multiple of 256 MiB
        # = 1536 MiB, one value for both architectures. The ladder of 1.25, 1.5 and
        # 2 x VmPeak (1280, 1536, 1792 MiB) ran through on both.
        # Wall clock stays at 120 s per page, owner 2026-12-17: the longest page of
        # the same run took 21436 ms (arm64), 18 percent of it.
        # File size 64 MiB for the columns of one OCR unit and the new header.
        # TESSDATA is named in read_paths on its own, although /usr covers it, so
        # a narrower SYSTEM_READ can never cut the language data off silently.
        "index_ocr": _profile(
            "index_ocr",
            wall_s=120,
            address_space=1536 * MIB,
            file_size=64 * MIB,
            read_paths=(*SYSTEM_READ, TESSDATA),
            deny_connect=True,
        ),
        # The children of the leak checker (phase 5, plan 05-01). The checker reads the
        # output of the app like a foreign file, so each child gets a budget before it is
        # built, and one of its own, so a value measured for one layer never loosens another.
        # All nine: connect() refused, SYSTEM_READ only, no socket, no write path but the job
        # paths of the run. None of the numbers below is measured on the child itself: every
        # one is a Startwert, a start value. The ladder of plan 05-16 (1.25, 1.5 and 2 x
        # VmPeak, amd64 and arm64) measures it, the owner decides in plan 05-17.
        # Tesseract and LibreOffice get no new profile, they run in ocr and soffice.
        #
        # Text of the output through pypdf. The same load as the measured profile index,
        # 300 pages of text, so its wall clock and address space; the text file is small.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_pypdf": _profile(
            "leak_pypdf", wall_s=510, address_space=1024 * MIB, file_size=64 * MIB, deny_connect=True
        ),
        # Text of the output through pdfminer.six, the second pure Python reader. The same
        # load as index; a profile apart from leak_pypdf, so each reader keeps its own value.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_pdfminer": _profile(
            "leak_pdfminer", wall_s=510, address_space=1024 * MIB, file_size=64 * MIB, deny_connect=True
        ),
        # Text of the output through PDFium, the third engine. The same load as index.
        # D-05-04: the prebuilt PDFium binary runs here, so deny_connect and Landlock are a
        # condition of using it at all.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_pdfium": _profile(
            "leak_pdfium", wall_s=510, address_space=1024 * MIB, file_size=64 * MIB, deny_connect=True
        ),
        # The raw layer: every stream of the file decompressed and searched with the standard
        # library, against a decompression bomb by the address space.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_raw": _profile("leak_raw", wall_s=300, address_space=1024 * MIB, file_size=64 * MIB, deny_connect=True),
        # PDFium renders one page per child to an image for Tesseract: one A4 page at 300 dpi
        # is about 26 MB, the file size is the one of the profile render.
        # D-05-04: the prebuilt PDFium binary runs here, so deny_connect and Landlock are a
        # condition of using it at all.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_render": _profile(
            "leak_render", wall_s=60, address_space=1024 * MIB, file_size=512 * MIB, deny_connect=True
        ),
        # The images inside the output, taken out one by one for Tesseract; more than one per
        # run, so twice the wall clock of leak_render.
        # D-05-04: the prebuilt PDFium binary runs here, so deny_connect and Landlock are a
        # condition of using it at all.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_images": _profile(
            "leak_images", wall_s=120, address_space=1024 * MIB, file_size=512 * MIB, deny_connect=True
        ),
        # Reads only the text file LibreOffice exported from the DOCX or ODT, no document
        # format, so half the address space of the readers (child leak_read_export).
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_export": _profile(
            "leak_export", wall_s=60, address_space=512 * MIB, file_size=64 * MIB, deny_connect=True
        ),
        # Compares the text of every layer with the check request, 300 pages of it: the same
        # load as index. The wall clock also ends a fuzzy match that does not come to an end.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "leak_judge": _profile(
            "leak_judge", wall_s=510, address_space=1024 * MIB, file_size=64 * MIB, deny_connect=True
        ),
        # Writes the check request from the position index. A child of the producer side
        # (workers/check_request.py), and a profile apart from index, whose file size of
        # 256 MiB it does not need: the request is a short list of values and places.
        # Startwert, ladder in 05-16, owner decision in 05-17.
        "check_request": _profile(
            "check_request", wall_s=60, address_space=512 * MIB, file_size=16 * MIB, deny_connect=True
        ),
    }
)


def profile_for(name: str) -> Profile:
    """The profile with this name; an unknown name is a programming error."""
    try:
        return PROFILES[name]
    except KeyError:
        msg = f"unknown sandbox profile {name!r}"
        raise ValueError(msg) from None
