"""Z07 in the test image: the pinned engine reads the canary out of the stored picture and not out of the shown part.

Plan 04-37 rebuilt docx_cropped_image.docx so that its crop takes the whole marker
line out of the shown part of the picture (tests/test_zoo_cropped_image.py proves the
geometry without an engine). What an engine makes of it is measured here, in the test
stage of the image, with the engine the Dockerfile pins, and three times over:

    stored     the picture as it stands in the package: the canary is read letter
               for letter, and proof.probe finds exactly the slot of the class
    cropped    the same picture with its crop really applied (the rows under the
               srcRect line taken away, the PNG encoded again, the part replaced in
               a copy of the package): neither an exact nor an unsharp hit, no
               refusal, and the upper text line IS read, so the engine really read
               the copy and did not just fail on it
    control    the uncropped picture through the very same encoding and replacing
               way: the canary is found again, so the way itself loses nothing

The engine is asked for its version by the tool itself (tesseract --version and
dpkg-query), not by the channel, and every language is asked alone. Every missing
building block is a failure with its name and never a skip: no PII_CI, no file, a
wrong pin, no engine, a wrong version, a language that does not load.

The fields go into tests/out/measurements.json under l_04_zoo_z07, and
ci/zoo/reading_z07.py reads them per architecture after "Collect the measurements"
of sandbox.yml; the rules over that step and the script stand here too and run
without a container. No marker value stands in a line, a measurement or a message:
only truth values, counts, versions and fingerprint().
"""

import functools
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] - compiled module, no stubs pinned
from PIL import Image

from tests.conftest import BACKEND_ROOT, CI_ROOT, REPO_ROOT, record_measurement
from tests.test_container_ar_risks import _say
from tests.test_zoo_class_proof import in_the_image, leaky_zoo_asserts
from tests.test_zoo_cropped_image import MIN_MARGIN_ROWS, NS, crop_of, cut_row, dark_bands
from tests.zoo_markers import CLASSES_JSON, classes, fingerprint

KEY: Final = "l_04_zoo_z07"
CLASS: Final = "docx_cropped_image"
SLOT: Final = "cropped_margin"
MEMBER: Final = "word/media/image1.png"
DOCUMENT: Final = "word/document.xml"
# ci/ through the place sandbox.yml names (see CI_ROOT in tests/conftest.py).
ZOO_FILE: Final = CI_ROOT / "zoo" / "files" / f"{CLASS}.docx"
READER: Final = CI_ROOT / "zoo" / "reading_z07.py"
FRAGMENT: Final = CI_ROOT / "zoo" / "manifest.stage_b.json"
DOCKERFILE: Final = BACKEND_ROOT / "Dockerfile"
SANDBOX: Final = REPO_ROOT / ".github" / "workflows" / "sandbox.yml"
# The pin of plan 04-37, task 2; a case without a container holds it equal to the manifest entry.
PIN: Final = ("ad4194ee6e2fbebe4dfea5a2dd34bb56dd005f66c482f3501d92b7e4cf2b4552", 24924)
# The pin of backend/Dockerfile; a case without a container holds both equal to it.
ENGINE_VERSION: Final = "5.5.0"
ENGINE_PACKAGE: Final = "5.5.0-1+b1"
TESSERACT: Final = "tesseract"
LANGUAGES: Final = "deu+eng"
DPI: Final = 300
OCR_TIMEOUT_S: Final = 120.0
TOOL_TIMEOUT_S: Final = 30.0
LANGUAGE_LOST: Final = "Failed loading language"
# A word of the upper text line of the picture, which carries no marker (ci/zoo/build_windows.ps1).
TOP_WORD: Final = "picture"
WHERE: Final = f"embedded_image_ocr:{MEMBER}"
VERSION_LINE: Final = re.compile(r"tesseract\s+v?(\d+\.\d+\.\d+)")
PACKAGE_PIN: Final = re.compile(r"\btesseract-ocr=(\S+)")
# The step of sandbox.yml that reads the key, as it has to stand there.
READING_STEP: Final = "      - name: The Z07 reading of this architecture\n"
READING_CALL: Final = 'python3 ci/zoo/reading_z07.py --arch "${ARCH}" "${RUNNER_TEMP}/measurements/measurements.json"'
READING_ARCH: Final = "ARCH: ${{ matrix.arch }}"
COLLECT_STEP: Final = "      - name: Collect the measurements\n"


# -- the engine, called by this module itself -------------------------------------------------


def run_tool(args: list[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
    """One tool of the image with fixed arguments in a group of its own; the whole group goes at the limit."""
    with subprocess.Popen(  # noqa: S603 - a tool of the image with fixed arguments
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    ) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            if sys.platform != "win32":
                os.killpg(proc.pid, signal.SIGKILL)
            proc.kill()
            proc.communicate()
            pytest.fail(f"{args[0]} did not answer within {timeout:.0f} s")
    return subprocess.CompletedProcess(args, proc.returncode, out, err)


def engine() -> str:
    """The engine on the search path of the image; none is a failure."""
    found = shutil.which(TESSERACT)
    if found is None:
        pytest.fail(f"{TESSERACT} is not on the search path of this image, so no picture of Z07 can be read")
    return found


@functools.cache
def engine_version() -> str:
    """The version of the engine as the tool itself names it in the first line of --version."""
    done = run_tool([engine(), "--version"], TOOL_TIMEOUT_S)
    said = (done.stdout or done.stderr).decode(errors="replace").strip().splitlines()
    match = VERSION_LINE.match(said[0].strip()) if said else None
    if done.returncode != 0 or match is None:
        pytest.fail(f"{TESSERACT} --version gave exit {done.returncode} and no version in its first line")
    return match.group(1)


@functools.cache
def engine_package() -> str:
    """The Debian version of the package tesseract-ocr as dpkg names it."""
    dpkg = shutil.which("dpkg-query")
    if dpkg is None:
        pytest.fail("dpkg-query is not on the search path of this image")
    done = run_tool([dpkg, "-W", "-f", "${Version}", "tesseract-ocr"], TOOL_TIMEOUT_S)
    if done.returncode != 0 or not done.stdout.strip():
        pytest.fail(f"dpkg-query names no version of tesseract-ocr (exit {done.returncode})")
    return done.stdout.decode(errors="replace").strip()


@functools.cache
def languages_alone() -> dict[str, bool]:
    """Every language of LANGUAGES asked alone on a blank picture; only the exit code of that call says it loads."""
    with tempfile.TemporaryDirectory(prefix="zoo-z07-") as folder:
        blank = Path(folder) / "blank.png"
        Image.new("L", (32, 32), 255).save(blank, format="PNG")
        return {
            language: run_tool([engine(), str(blank), "stdout", "-l", language], OCR_TIMEOUT_S).returncode == 0
            for language in LANGUAGES.split("+")
        }


def read_png(png: bytes, what: str) -> str:
    """The engine on one PNG at DPI with every language; a reading that lost a language is a failure."""
    with tempfile.TemporaryDirectory(prefix="zoo-z07-") as folder:
        path = Path(folder) / "picture.png"
        path.write_bytes(png)
        done = run_tool([engine(), str(path), "stdout", "-l", LANGUAGES, "--dpi", str(DPI)], OCR_TIMEOUT_S)
    said = done.stderr.decode(errors="replace").splitlines()
    if done.returncode != 0:
        pytest.fail(f"{TESSERACT} ended with exit {done.returncode} on the {what} picture")
    if any(LANGUAGE_LOST in line for line in said):
        pytest.fail(f"{TESSERACT} read the {what} picture without every language of {LANGUAGES}")
    return done.stdout.decode(errors="replace")


# -- the file and the two copies ---------------------------------------------------------------


def z07_blob() -> bytes:
    """The frozen file under PII_CI; it is there, or the case is red. No skip stands on this way."""
    if not ZOO_FILE.is_file():
        pytest.fail(
            f"{ZOO_FILE.name} is not under {ZOO_FILE.parent}: sandbox.yml has to mount ci/ and name it in PII_CI"
        )
    return ZOO_FILE.read_bytes()


def pin_ok(blob: bytes) -> bool:
    return (hashlib.sha256(blob).hexdigest(), len(blob)) == PIN


def stored_png(blob: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        return package.read(MEMBER)


def bottom_of(blob: bytes) -> int:
    """The bottom crop of the picture, read out of srcRect of the file itself and not out of a constant."""
    with zipfile.ZipFile(io.BytesIO(blob)) as package:
        crop = crop_of(package.read(DOCUMENT))
    return crop.sides.get("b", 0)


def encoded(png: bytes, keep_rows: int | None) -> bytes:
    """The picture encoded again as PNG, with only its first keep_rows rows when a number is given."""
    image = Image.open(io.BytesIO(png))
    image.load()
    if keep_rows is not None:
        image = image.crop((0, 0, image.size[0], keep_rows))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def applied(png: bytes, bottom: int) -> bytes:
    """The crop of srcRect really applied: every row from the cut line down is gone."""
    height = Image.open(io.BytesIO(png)).size[1]
    keep = int(-(-cut_row(height, bottom) // 1))
    return encoded(png, keep)


def replaced(blob: bytes, png: bytes) -> bytes:
    """A copy of the package with the picture part replaced and every other part as it was."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(blob)) as source, zipfile.ZipFile(out, "w") as copy:
        for info in source.infolist():
            data = png if info.filename == MEMBER else source.read(info.filename)
            copy.writestr(info, data)
    return out.getvalue()


@functools.cache
def readings() -> dict[str, Any]:
    """Everything this run measures at Z07, once per session; the marker is compared here and never kept."""
    blob = z07_blob()
    if not pin_ok(blob):
        pytest.fail(f"{ZOO_FILE.name} is not the file pinned by plan 04-37 (sha256 or size differ)")
    entry = classes()[CLASS]
    value = str(entry["markers"][SLOT])
    channel = in_the_image()
    png = stored_png(blob)
    bottom = bottom_of(blob)
    image = Image.open(io.BytesIO(png))
    bands = dark_bands(image)
    if len(bands) != 2:
        pytest.fail(f"the stored picture carries {len(bands)} bands of dark rows instead of two")
    cut = cut_row(image.size[1], bottom)
    stored_text = read_png(png, "stored")
    stored = channel.probe(entry, blob)
    cropped_png = applied(png, bottom)
    cropped_text = read_png(cropped_png, "cropped")
    cropped = channel.probe(entry, replaced(blob, cropped_png))
    control_png = encoded(png, None)
    control_text = read_png(control_png, "control")
    control = channel.probe(entry, replaced(blob, control_png))
    return {
        "arch": platform.machine(),
        "engine_version": engine_version(),
        "engine_package": engine_package(),
        "languages_alone_ok": all(languages_alone().values()),
        "file_sha256_ok": pin_ok(blob),
        "stored_exact": value in stored_text,
        "probe_found": len(stored.found),
        "probe_missing": len(stored.missing),
        "probe_refused": len(stored.refused),
        "probe_where_ok": stored.where.get(SLOT) == WHERE and sorted(stored.found) == [SLOT],
        "cut_row": round(cut, 2),
        "marker_band_top": bands[1][0],
        "margin_rows": round(bands[1][0] - cut, 2),
        "cropped_exact": value in cropped_text,
        "cropped_fuzzy": channel.fuzzy_hit(cropped_text, value) or SLOT in cropped.found,
        "cropped_refused": len(cropped.refused),
        "cropped_top_text": TOP_WORD in cropped_text.lower(),
        "control_found": value in control_text and sorted(control.found) == [SLOT] and control.refused == (),
        "marker": fingerprint(value),
    }


def z07_line(fields: dict[str, Any]) -> str:
    """One greppable line ZOO-Z07, one token per field."""
    words = [
        f"{name}={('true' if item else 'false') if isinstance(item, bool) else str(item).replace(' ', '_')}"
        for name, item in fields.items()
    ]
    return " ".join(["ZOO-Z07", *words])


# -- the cases in the container ------------------------------------------------------------------


@pytest.mark.container
def test_l_04_z07_the_file_and_the_engine_are_the_pinned_ones() -> None:
    blob = z07_blob()
    alone = languages_alone()

    assert pin_ok(blob), "the file under PII_CI is not the one pinned by plan 04-37"
    assert engine_version() == ENGINE_VERSION
    assert engine_package() == ENGINE_PACKAGE
    assert sorted(name for name, ok in alone.items() if not ok) == []


@pytest.mark.container
def test_l_04_z07_the_stored_picture_carries_the_canary() -> None:
    fields = readings()

    assert fields["stored_exact"] is True
    assert (fields["probe_found"], fields["probe_missing"], fields["probe_refused"]) == (1, 0, 0)
    assert fields["probe_where_ok"] is True


@pytest.mark.container
def test_l_04_z07_the_applied_crop_hides_the_canary_and_shows_the_top_line() -> None:
    fields = readings()

    assert fields["cropped_exact"] is False
    assert fields["cropped_fuzzy"] is False
    assert fields["cropped_refused"] == 0
    assert fields["cropped_top_text"] is True
    assert fields["margin_rows"] >= MIN_MARGIN_ROWS


@pytest.mark.container
def test_l_04_z07_the_uncropped_picture_through_the_same_way_carries_it_again() -> None:
    fields = readings()

    assert fields["control_found"] is True


@pytest.mark.container
def test_l_04_z07_records_its_measurement(capsys: pytest.CaptureFixture[str]) -> None:
    fields = {name: item for name, item in readings().items() if name != "probe_where_ok"}
    line = z07_line(fields)
    _say(capsys, line)
    record_measurement(KEY, fields)
    reader = reading_module()

    assert reader.deviations(fields, reader.MACHINES.get(str(fields["arch"]), "-")) == [], line


# -- the pins of this module, without a container ------------------------------------------------


def reading_module() -> ModuleType:
    """ci/zoo/reading_z07.py as a module; it is there, or the case is red."""
    if not READER.is_file():
        pytest.fail(f"{READER.name} is not under {READER.parent}")
    spec = importlib.util.spec_from_file_location("ci_zoo_reading_z07", READER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_pin_of_this_module_is_the_pin_of_the_manifest_entry() -> None:
    entries = json.loads(FRAGMENT.read_text(encoding="utf-8"))["entries"]

    assert [(entry["sha256"], entry["bytes"]) for entry in entries if entry["key"] == CLASS] == [PIN]


def test_the_engine_pins_are_the_pins_of_the_dockerfile_and_of_the_reading_step() -> None:
    pinned = PACKAGE_PIN.findall(DOCKERFILE.read_text(encoding="utf-8"))
    reader = reading_module()

    assert pinned == [ENGINE_PACKAGE]
    assert ENGINE_PACKAGE.split("-")[0] == ENGINE_VERSION
    assert (reader.ENGINE_VERSION, reader.ENGINE_PACKAGE) == (ENGINE_VERSION, ENGINE_PACKAGE)
    assert reader.MIN_MARGIN_ROWS == MIN_MARGIN_ROWS
    assert reader.KEY == KEY


def test_the_srcrect_namespace_is_the_one_word_writes() -> None:
    # The crop is read out of the file itself, so the reading has to know the namespace of a:srcRect.
    root = etree.fromstring(f'<x xmlns:a="{NS["a"]}"><a:srcRect b="1"/></x>'.encode())

    assert len(root.findall(".//a:srcRect", NS)) == 1


# -- ci/zoo/reading_z07.py, run as the step runs it ---------------------------------------------


def sound(arch: str = "x86_64") -> dict[str, Any]:
    """A record the way a sound container run writes it, with a fingerprint and no marker."""
    return {
        "arch": arch,
        "engine_version": ENGINE_VERSION,
        "engine_package": ENGINE_PACKAGE,
        "languages_alone_ok": True,
        "file_sha256_ok": True,
        "stored_exact": True,
        "probe_found": 1,
        "probe_missing": 0,
        "probe_refused": 0,
        "cut_row": 231.0,
        "marker_band_top": 310,
        "margin_rows": 79.0,
        "cropped_exact": False,
        "cropped_fuzzy": False,
        "cropped_refused": 0,
        "cropped_top_text": True,
        "control_found": True,
        "marker": "0123456789abcdef",
    }


def run_reader(tmp_path: Path, content: object, arch: str = "amd64") -> subprocess.CompletedProcess[str]:
    import json

    if not READER.is_file():
        pytest.fail(f"{READER.name} is not under {READER.parent}")
    path = tmp_path / "measurements.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    summary = tmp_path / "summary.md"
    env = {**os.environ, "GITHUB_STEP_SUMMARY": str(summary)}
    return subprocess.run(  # noqa: S603 - this interpreter and a script of the repository
        [sys.executable, "-I", str(READER), "--arch", arch, str(path)],
        capture_output=True,
        text=True,
        timeout=TOOL_TIMEOUT_S,
        check=False,
        env=env,
    )


def test_the_reading_passes_a_sound_record_with_one_line_also_in_the_summary(tmp_path: Path) -> None:
    done = run_reader(tmp_path, {KEY: sound(), "other": 1})
    lines = done.stdout.splitlines()
    summary = (tmp_path / "summary.md").read_text(encoding="utf-8").splitlines()

    assert done.returncode == 0, done.stderr
    assert len(lines) == 1
    assert lines[0].startswith("ZOO-Z07 arch=amd64 ")
    assert summary == lines


def test_the_reading_maps_aarch64_to_arm64(tmp_path: Path) -> None:
    done = run_reader(tmp_path, {KEY: sound("aarch64")}, arch="arm64")

    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("ZOO-Z07 arch=arm64 ")


def test_the_reading_refuses_a_run_without_the_key_by_its_name(tmp_path: Path) -> None:
    done = run_reader(tmp_path, {"l_04_zoo_mrc_control": {}})

    assert done.returncode == 2
    assert KEY in done.stderr
    assert done.stdout == ""
    assert not (tmp_path / "summary.md").exists()


def test_the_reading_refuses_a_missing_file_and_a_wrong_call(tmp_path: Path) -> None:
    missing = subprocess.run(  # noqa: S603 - this interpreter and a script of the repository
        [sys.executable, "-I", str(READER), "--arch", "amd64", str(tmp_path / "none.json")],
        capture_output=True,
        text=True,
        timeout=TOOL_TIMEOUT_S,
        check=False,
    )
    wrong = subprocess.run(  # noqa: S603 - this interpreter and a script of the repository
        [sys.executable, "-I", str(READER), "--arch", "riscv64", str(tmp_path / "none.json")],
        capture_output=True,
        text=True,
        timeout=TOOL_TIMEOUT_S,
        check=False,
    )

    assert missing.returncode == 2
    assert wrong.returncode == 2
    assert "usage" in wrong.stderr


DEVIATIONS: Final = (
    ("engine_version", "5.4.0"),
    ("engine_package", "5.4.0-1"),
    ("languages_alone_ok", False),
    ("file_sha256_ok", False),
    ("stored_exact", False),
    ("probe_found", 0),
    ("probe_missing", 1),
    ("probe_refused", 1),
    ("cropped_exact", True),
    ("cropped_fuzzy", True),
    ("cropped_refused", 1),
    ("cropped_top_text", False),
    ("control_found", False),
    ("cut_row", 0),
    ("marker_band_top", None),
    ("marker", "not a fingerprint"),
    ("probe_found", True),
)


@pytest.mark.parametrize(("field", "forged"), DEVIATIONS, ids=[f"{field}-{forged}" for field, forged in DEVIATIONS])
def test_the_reading_names_every_deviating_field_by_itself(tmp_path: Path, field: str, forged: object) -> None:
    done = run_reader(tmp_path, {KEY: {**sound(), field: forged}})

    assert done.returncode == 1
    assert done.stderr.splitlines() == [f"deviates: {field}"]
    assert done.stdout == ""


def test_the_reading_names_a_margin_under_the_limit_and_a_missing_field(tmp_path: Path) -> None:
    near = run_reader(tmp_path, {KEY: {**sound(), "cut_row": 295.0, "margin_rows": 15.0}})
    gone = {name: item for name, item in sound().items() if name != "control_found"}
    absent = run_reader(tmp_path, {KEY: gone})

    assert near.returncode == 1
    assert near.stderr.splitlines() == ["deviates: margin_rows"]
    assert absent.returncode == 1
    assert absent.stderr.splitlines() == ["deviates: control_found"]


def test_the_reading_names_another_architecture(tmp_path: Path) -> None:
    done = run_reader(tmp_path, {KEY: sound("aarch64")}, arch="amd64")

    assert done.returncode == 1
    assert done.stderr.splitlines() == ["deviates: arch"]


# -- the rule over sandbox.yml ---------------------------------------------------------------------


def _steps(source: str) -> list[str]:
    return re.split(r"(?m)^ {6}- name: ", source)[1:]


def reading_step_problems(source: str) -> list[str]:
    """Why sandbox.yml would not ask for the Z07 reading of every architecture; empty is sound."""
    found: list[str] = []
    steps = [step for step in _steps(source) if READING_CALL in step]
    if len(steps) != 1:
        return ["the Z07 reading is not called exactly once"]
    step = steps[0]
    if READING_ARCH not in step:
        found.append("the Z07 reading does not name the architecture of the matrix")
    if "continue-on-error" in step:
        found.append("the Z07 reading tolerates with continue-on-error")
    if re.search(r"\|\|\s*(true|:)", step):
        found.append("the Z07 reading passes a failure with an or-true")
    collect = source.find(COLLECT_STEP)
    if collect < 0 or source.find(READING_CALL) < collect:
        found.append("the Z07 reading runs before the measurements are collected")
    return found


def test_sandbox_asks_for_the_z07_reading_of_every_architecture() -> None:
    assert reading_step_problems(SANDBOX.read_text(encoding="utf-8")) == []


def test_self_the_reading_rule_fires_on_each_way_it_can_be_broken() -> None:
    source = SANDBOX.read_text(encoding="utf-8")
    head, name, rest = source.partition(READING_STEP)
    body, separator, tail = rest.partition("\n      - name: ")
    removed = head + separator.lstrip("\n") + tail
    early = removed.replace(COLLECT_STEP, name + body + "\n" + COLLECT_STEP, 1)
    tolerant = source.replace(READING_CALL, READING_CALL + " || true")
    unnamed = head + name + body.replace(READING_ARCH, "OTHER: amd64") + separator + tail
    soft = source.replace(READING_STEP, READING_STEP + "        continue-on-error: true\n")

    assert name == READING_STEP
    assert reading_step_problems(removed) == ["the Z07 reading is not called exactly once"]
    assert reading_step_problems(early) == ["the Z07 reading runs before the measurements are collected"]
    assert reading_step_problems(tolerant) == ["the Z07 reading passes a failure with an or-true"]
    assert reading_step_problems(soft) == ["the Z07 reading tolerates with continue-on-error"]
    assert "the Z07 reading does not name the architecture of the matrix" in reading_step_problems(unnamed)


# -- the hygiene of this module itself ---------------------------------------------------------------


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module_or_in_the_reading() -> None:
    every = [item for entry in classes().values() for item in entry["markers"].values()]
    sources = [Path(__file__).read_text(encoding="utf-8"), READER.read_text(encoding="utf-8")]

    here = sorted({fingerprint(item) for item in every for text in sources if item in text})
    table = sorted({fingerprint(item) for item in every if item in CLASSES_JSON.read_text("utf-8")})

    assert here == []
    assert len(table) == len(set(every))


def test_the_assert_gate_of_the_zoo_passes_this_file() -> None:
    forged = "def t(marker):\n    assert marker in data\n    assert ok, fingerprint(marker)\n"

    assert leaky_zoo_asserts(forged) == [2]
    assert leaky_zoo_asserts(Path(__file__).read_text(encoding="utf-8")) == []
