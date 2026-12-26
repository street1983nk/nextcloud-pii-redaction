"""The Z07 reading of one architecture out of the measurements of one container run (plan 04-37).

usage: python3 ci/zoo/reading_z07.py --arch <amd64|arm64> <measurements.json>

The container case backend/tests/test_container_zoo_cropped.py writes the key
l_04_zoo_z07 into tests/out/measurements.json: the pinned engine asked for its
version by the tool itself, the stored picture of docx_cropped_image.docx read
with the canary found, the same picture with its crop really applied read
without it (and with the upper text line), and the uncropped picture through the
same way read with it again. sandbox.yml calls this script after "Collect the
measurements" for every architecture, so a run in which that case was not
collected, not run or wrote other values is red and not quiet.

Refused (exit 2): no file, no JSON object, no key l_04_zoo_z07, a key that is no
object, a call without the two arguments. Deviating (exit 1): every field of the
key that is not what the class and the pin of backend/Dockerfile demand, each
named by its field name on a line of its own; an architecture that is not the one
asked for counts the same way. Sound (exit 0): exactly one line

    ZOO-Z07 arch=<a> engine_version=<v> engine_package=<p> ... marker=<fingerprint>

on stdout and, when GITHUB_STEP_SUMMARY is set, in the step summary too.

The record carries truth values, counts, versions and the fingerprint of the
marker only, never its value, and neither does any line of this script.
Standard library only.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Final

KEY: Final = "l_04_zoo_z07"
ARCHES: Final = ("amd64", "arm64")
# platform.machine() in the container and the name of the matrix of sandbox.yml.
MACHINES: Final = {"x86_64": "amd64", "aarch64": "arm64"}
# The pin of backend/Dockerfile; backend/tests/test_container_zoo_cropped.py holds both equal.
ENGINE_VERSION: Final = "5.5.0"
ENGINE_PACKAGE: Final = "5.5.0-1+b1"
# What separates the cut line from the top of the marker line, at the least (tests/test_zoo_cropped_image.py).
MIN_MARGIN_ROWS: Final = 20
FINGERPRINT: Final = re.compile(r"[0-9a-f]{16}")
# The fields of the key in the order of the line, each with the value the class demands.
EXACT: Final[dict[str, object]] = {
    "engine_version": ENGINE_VERSION,
    "engine_package": ENGINE_PACKAGE,
    "languages_alone_ok": True,
    "file_sha256_ok": True,
    "stored_exact": True,
    "probe_found": 1,
    "probe_missing": 0,
    "probe_refused": 0,
    "cropped_exact": False,
    "cropped_fuzzy": False,
    "cropped_refused": 0,
    "cropped_top_text": True,
    "control_found": True,
}
ORDER: Final = ("arch", *EXACT, "cut_row", "marker_band_top", "margin_rows", "marker")


class Refused(Exception):
    """The measurements carry no reading of Z07 at all."""


def load(path: Path) -> dict[str, object]:
    """The record of the key out of one measurements.json; anything else is a refusal."""
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        msg = f"{path} is not there: no container run wrote measurements"
        raise Refused(msg) from exc
    except (OSError, ValueError) as exc:
        msg = f"{path} is no readable JSON file"
        raise Refused(msg) from exc
    if not isinstance(content, dict):
        msg = f"{path} carries no JSON object"
        raise Refused(msg)
    if KEY not in content:
        msg = f"the measurements carry no key {KEY}: the container case of Z07 did not run"
        raise Refused(msg)
    record = content[KEY]
    if not isinstance(record, dict):
        msg = f"the key {KEY} is no object"
        raise Refused(msg)
    return {str(name): value for name, value in record.items()}


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def deviations(record: dict[str, object], arch: str) -> list[str]:
    """The fields of the record that are not what the class demands, by name; empty is sound."""
    found: list[str] = []
    if MACHINES.get(str(record.get("arch"))) != arch:
        found.append("arch")
    for name, wanted in EXACT.items():
        value = record.get(name)
        # A bool is an int in Python, so the type is compared as well as the value.
        if name not in record or type(value) is not type(wanted) or value != wanted:
            found.append(name)
    cut = _number(record.get("cut_row"))
    top = _number(record.get("marker_band_top"))
    margin = _number(record.get("margin_rows"))
    if cut is None or cut <= 0:
        found.append("cut_row")
    if top is None or top <= 0:
        found.append("marker_band_top")
    # The margin is held against the two rows it is the distance of only where both are sound,
    # so a broken row is named once, by its own name.
    off = abs(top - cut - margin) if cut is not None and top is not None and margin is not None else 0.0
    sound_rows = cut is not None and cut > 0 and top is not None and top > 0
    if margin is None or margin < MIN_MARGIN_ROWS or (sound_rows and off > 0.01):
        found.append("margin_rows")
    if not isinstance(record.get("marker"), str) or not FINGERPRINT.fullmatch(str(record.get("marker"))):
        found.append("marker")
    return found


def line(record: dict[str, object], arch: str) -> str:
    """The one line of a sound reading, every field as one token."""
    parts = [f"ZOO-Z07 arch={arch}"]
    for name in ORDER[1:]:
        value = record.get(name)
        word = ("true" if value else "false") if isinstance(value, bool) else str(value).replace(" ", "_")
        parts.append(f"{name}={word}")
    return " ".join(parts)


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[0] != "--arch" or argv[1] not in ARCHES:
        sys.stderr.write("usage: python3 ci/zoo/reading_z07.py --arch <amd64|arm64> <measurements.json>\n")
        return 2
    arch = argv[1]
    try:
        record = load(Path(argv[2]))
    except Refused as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 2
    wrong = deviations(record, arch)
    if wrong:
        for name in wrong:
            sys.stderr.write(f"deviates: {name}\n")
        return 1
    text = line(record, arch)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
