"""The PDFs of the real corpus as DOCX and ODT, made by LibreOffice outside the sandbox (plan 02-24, step 2).

usage: python -I convert_corpus.py <corpus> <outdir>
       python -I convert_corpus.py --check <corpus> <outdir>

The product never sends a PDF to LibreOffice; it converts DOCX and ODT. To
measure LibreOffice with long real documents, the three PDFs of
ci/fetch_corpus.py are turned into a DOCX and an ODT each, by a foreign tool
and not by the code under test (phase 4 pattern): LibreOffice of the test
image with its PDF import (writer_pdf_import, part of libreoffice-core-nogui),
unjailed, in a throwaway container with --network none (sandbox.yml). The
product path then reads them like any other upload.

Each conversion gets a fresh profile and a fresh output folder, its own
process group and a time limit; a timeout kills the whole group. What it made
is moved to <outdir>/<stem>_pdf.<docx|odt>; manifest.json there names every
attempt with source, format, size, number of images, time, result (ok,
timeout, exit <code>, no_output) and the sha256 of what was made. A failed
conversion is written down, not hidden: the container test fails on it
(test_container_corpus.py), so the measurement never runs on a smaller set
without saying so. The files stay in RUNNER_TEMP of the runner and are never
uploaded (the PDFs are runtime downloads only, see ci/fetch_corpus.py).

The conversions run side by side (plan 03-17, owner 17.12.2026: "Umfang nicht
kuerzen, sondern wenn Aufgaben parallel gehen, machen"). Measured serially in
run 49964376278: arm64 38,9 min for six conversions, 21,7 min of it the BuFI
pair (docx 582,5 s, odt 718,7 s). Nothing is left out; the longest source
comes first, so the longest conversion is never the last one started. Every
conversion keeps its own profile folder, its own output folder and its own
process group, which is what makes them independent. PII_CONVERT_WORKERS sets
how many run at once (default WORKERS, 1 to MAX_WORKERS); ms of a line is
therefore a duration under contention and not comparable with a serial run,
which is why workers=<n> stands in every line.

--check reads <outdir> instead of writing it: it is the gate of the conversion
cache in sandbox.yml. It passes only when the manifest names exactly the
conversions this corpus asks for, every one of them is ok, and every file is
there with the recorded size and sha256. Exit 3 says "do not use this folder",
and the workflow then converts.

Lines in the job log:

    CORPUS-CONVERT source=<pdf> format=<docx|odt> result=<word> bytes=<n> images=<n> ms=<n> workers=<n>
    CORPUS-CONVERT-TOTAL files=<n> ok=<n> workers=<n> ms=<n>
    CORPUS-CONVERT-CHECK result=<ok|reason> files=<n>

Standard library only (it runs with the interpreter of the image). Exit 2 for
wrong arguments, a missing or malformed manifest or a corpus without a PDF,
exit 3 for a --check that does not pass; otherwise 0, whatever the conversions
did.
"""

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final

SOFFICE: Final = "/usr/bin/soffice"
# 28.11.2026, run 46150036977 (commit bddb6a1): arm64 timed out at 600 s on the 451-page
# BuFI PDF for docx and odt, amd64 took 190 s / 226 s. arm64 is about 3 times slower, so
# about 10 to 11 min per format. The slowest conversion measured since then is 718,7 s
# (arm64 BuFI odt, run 49964376278), so even three times that stays under this limit;
# the room is for the contention of WORKERS conversions at once.
TIMEOUT_S: Final = 1800.0
# The runners of sandbox.yml have four cores (ubuntu-24.04 and ubuntu-24.04-arm), and one
# conversion is one soffice process. Three at once leaves a core for the runner itself.
WORKERS: Final = 3
MAX_WORKERS: Final = 6
WORKERS_ENV: Final = "PII_CONVERT_WORKERS"
CHECK: Final = "--check"
CHUNK: Final = 1 << 20
MANIFEST: Final = "manifest.json"
PDF_IMPORT: Final = "writer_pdf_import"
# Target format, the export filter of LibreOffice, and the folder of the package that holds the images.
TARGETS: Final = (
    ("docx", "docx:MS Word 2007 XML", "word/media/"),
    ("odt", "odt:writer8", "Pictures/"),
)
SUFFIX: Final = "_pdf"


@dataclass(frozen=True, slots=True)
class Converted:
    name: str
    source: str
    format: str
    result: str
    bytes: int
    images: int
    ms: int
    sha256: str = ""


def digest(path: Path) -> str:
    """The sha256 of a file, read in chunks (a derived DOCX can be tens of MB)."""
    hashed = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            hashed.update(chunk)
    return hashed.hexdigest()


def workers_from(env: Mapping[str, str]) -> int:
    """How many conversions run at once: WORKERS, or PII_CONVERT_WORKERS when it names 1 to MAX_WORKERS."""
    try:
        asked = int(env.get(WORKERS_ENV, ""))
    except ValueError:
        return WORKERS
    return asked if 1 <= asked <= MAX_WORKERS else WORKERS


def derived_name(pdf_name: str, fmt: str) -> str:
    """sample.pdf as DOCX: sample_pdf.docx (the name the container test and ci/soffice_cap.py expect)."""
    stem = pdf_name.removesuffix(".pdf")
    return f"{stem}{SUFFIX}.{fmt}"


def command(pdf: Path, outdir: Path, profile: Path, export: str) -> list[str]:
    return [
        SOFFICE,
        "--headless",
        "--norestore",
        "--nolockcheck",
        "--nodefault",
        "--nologo",
        f"-env:UserInstallation=file://{profile}",
        f"--infilter={PDF_IMPORT}",
        "--convert-to",
        export,
        "--outdir",
        str(outdir),
        str(pdf),
    ]


def run_group(argv: list[str], timeout_s: float) -> str:
    """Run argv in its own process group: ok, timeout (group killed) or exit <code>."""
    process = subprocess.Popen(  # noqa: S603 - a fixed command, the paths come from this script
        argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
    )
    try:
        code = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_group(process.pid)
        process.wait()
        return "timeout"
    finally:
        # Whatever soffice left in its group goes with it.
        kill_group(process.pid)
    return "ok" if code == 0 else f"exit {code}"


def kill_group(pgid: int) -> None:
    if sys.platform == "win32":
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return


def count_images(path: Path, folder: str) -> int:
    with zipfile.ZipFile(path) as archive:
        return sum(1 for name in archive.namelist() if name.startswith(folder) and not name.endswith("/"))


Runner = Callable[[list[str], float], str]


def convert_one(pdf: Path, outdir: Path, target: tuple[str, str, str], run: Runner = run_group) -> Converted:
    fmt, export, images_folder = target
    name = derived_name(pdf.name, fmt)
    profile = Path(tempfile.mkdtemp(prefix="convert-profile-"))
    work = Path(tempfile.mkdtemp(prefix="convert-out-"))
    started = time.monotonic()
    try:
        result = run(command(pdf, work, profile, export), TIMEOUT_S)
        ms = int((time.monotonic() - started) * 1000)
        made = work / f"{pdf.stem}.{fmt}"
        if result == "ok" and not made.is_file():
            result = "no_output"
        if result != "ok":
            return Converted(name, pdf.name, fmt, result, 0, 0, ms)
        target_path = outdir / name
        shutil.move(made, target_path)
        try:
            images = count_images(target_path, images_folder)
        except zipfile.BadZipFile:
            target_path.unlink()
            return Converted(name, pdf.name, fmt, "not_a_package", 0, 0, ms)
        return Converted(name, pdf.name, fmt, "ok", target_path.stat().st_size, images, ms, digest(target_path))
    finally:
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)


class BadCorpus(Exception):
    """The corpus folder has no usable manifest or no PDF."""


def pdf_names(corpus: Path) -> list[str]:
    try:
        data = json.loads((corpus / MANIFEST).read_text(encoding="utf-8"))
        files = data["files"]
        names = [entry["name"] for entry in files if entry["format"] == "pdf"]
    except (OSError, ValueError, KeyError, TypeError):
        raise BadCorpus from None
    if not names or not all(isinstance(name, str) and "/" not in name and name.endswith(".pdf") for name in names):
        raise BadCorpus
    return names


def line(entry: Converted, workers: int) -> str:
    return (
        f"CORPUS-CONVERT source={entry.source} format={entry.format} result={entry.result.replace(' ', '_')} "
        f"bytes={entry.bytes} images={entry.images} ms={entry.ms} workers={workers}"
    )


def _size(pdf: Path) -> int:
    try:
        return pdf.stat().st_size
    except OSError:
        return 0


def order(corpus: Path, names: list[str]) -> list[tuple[str, tuple[str, str, str]]]:
    """Every conversion of this corpus, the largest source first (its conversion is the longest one)."""
    largest = sorted(names, key=lambda name: (-_size(corpus / name), name))
    return [(name, target) for name in largest for target in TARGETS]


def convert_all(corpus: Path, outdir: Path, names: list[str], run: Runner, workers: int) -> list[Converted]:
    """Every conversion, workers of them at once; the manifest keeps the order of the corpus."""
    done: dict[tuple[str, str], Converted] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(convert_one, corpus / name, outdir, target, run) for name, target in order(corpus, names)
        ]
        # as_completed and not the order above: a line appears when its conversion is done,
        # so a long step says what it is doing instead of staying silent for a quarter of an hour.
        for future in as_completed(futures):
            entry = future.result()
            print(line(entry, workers), flush=True)
            done[(entry.source, entry.format)] = entry
    return [done[(name, fmt)] for name in names for fmt, _, _ in TARGETS]


def check_problems(corpus: Path, outdir: Path, names: list[str]) -> str:
    """Why <outdir> may not stand in for a conversion of this corpus, or an empty string when it may."""
    try:
        data = json.loads((outdir / MANIFEST).read_text(encoding="utf-8"))
        entries = {str(entry["name"]): entry for entry in data["files"]}
    except (OSError, ValueError, KeyError, TypeError):
        return "no_manifest"
    wanted = [derived_name(name, fmt) for name in names for fmt, _, _ in TARGETS]
    if sorted(entries) != sorted(wanted):
        return "other_corpus"
    for name in wanted:
        entry = entries[name]
        if entry.get("result") != "ok":
            return "not_ok"
        path = outdir / name
        if not path.is_file() or path.stat().st_size != entry.get("bytes"):
            return "size"
        if not entry.get("sha256") or digest(path) != entry["sha256"]:
            return "sha256"
    return ""


def main(argv: list[str], run: Runner = run_group) -> int:
    checking = bool(argv) and argv[0] == CHECK
    rest = argv[1:] if checking else argv
    if len(rest) != 2:
        sys.stderr.write("usage: python -I convert_corpus.py [--check] <corpus> <outdir>\n")
        return 2
    corpus, outdir = Path(rest[0]), Path(rest[1])
    try:
        names = pdf_names(corpus)
    except BadCorpus:
        sys.stderr.write("the corpus has no usable manifest.json with a PDF\n")
        return 2
    if checking:
        problem = check_problems(corpus, outdir, names)
        print(f"CORPUS-CONVERT-CHECK result={problem or 'ok'} files={len(names) * len(TARGETS)}", flush=True)
        return 3 if problem else 0
    outdir.mkdir(parents=True, exist_ok=True)
    workers = workers_from(os.environ)
    started = time.monotonic()
    made = convert_all(corpus, outdir, names, run, workers)
    total = int((time.monotonic() - started) * 1000)
    temporary = outdir / f"{MANIFEST}.tmp"
    temporary.write_text(json.dumps({"files": [asdict(entry) for entry in made]}, indent=1), encoding="utf-8")
    os.replace(temporary, outdir / MANIFEST)
    ok = sum(entry.result == "ok" for entry in made)
    print(f"CORPUS-CONVERT-TOTAL files={len(made)} ok={ok} workers={workers} ms={total}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
