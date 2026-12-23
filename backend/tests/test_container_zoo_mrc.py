"""The MRC substitute is built in every run, and its readings are measured again where it was built.

Plan 04-14 built the class Z09 (ci/zoo/build_mrc.py) and measured it on the development
machine. No workflow ran the builder, so the class was proved nowhere in CI: the four cases
of the channel audit for it would have been red in the next container run, and plan 04-18
asks for a line ZOO-MRC per architecture that no step printed. This module holds the step
that closes the gap, from three sides:

    the rules over sandbox.yml   the step "Build the leak zoo, the MRC substitute": that it
                                 runs the builder in the test image, as the user of the
                                 server and without a network, into the folder stage A
                                 built in and sbx mounts, after stage A and before the
                                 server; that it asks for the files under the names the
                                 builder writes; that it has a time limit of its own above
                                 the one of the builder; that nothing in it can pass a
                                 failure. Every rule has a self test that sees it fire.
    the step itself, run         Docker is not used on the development machine, so the step
                                 is written blind. What can be run without Docker is run:
                                 the script of the step, taken out of the workflow as it
                                 stands, by bash against a stand-in for docker that plays a
                                 sound build and each kind of a failed one.
    the proof in the container   the files of the run under PII_ZOO, read a second way.
                                 The builder attributes a picture by what the engine reads
                                 from it and pulls it out with ci/zoo/proof.py; these cases
                                 pull the pictures out with pypdf, tell them apart by their
                                 shape and call the engine themselves (owner rule: the
                                 counter check never uses the pattern of the
                                 implementation). One case per reading and per channel,
                                 never one verdict over all of them, and nothing on the way
                                 of a case can skip: no PII_ZOO, no file, no engine, no
                                 report and no ci/ are each a failure with its name
                                 (tests/test_zoo_mrc_runs.py holds that on forged runs).

What this module cannot show is the container itself: whether LibreOffice and tesseract of
the image write and read the same as the tools of the development machine is measured by
the run of sandbox.yml and by nothing else.

No marker stands in the clear in an assert or in a line (T-04-04): the cases compute what
they found first and assert on words about it, and a line names a marker by its fingerprint.
"""

import functools
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.conftest import BACKEND_ROOT, CI_ROOT, record_measurement
from tests.test_ci_hints import bash
from tests.test_container_ar_risks import _say, measure_line
from tests.test_container_zoo_build import (
    MRC_KEY,
    MRC_STEP,
    SANDBOX,
    SERVER_STEP,
    ZOO_CI_MOUNT,
    ZOO_MOUNT,
    ZOO_STEP,
    code_of,
    step_of,
    without_step,
)
from tests.test_zoo_class_proof import ZOO_ENV, in_the_image
from tests.zoo_markers import CANARY, classes, fingerprint

# ci/ through the place sandbox.yml names (see CI_ROOT in tests/conftest.py).
ZOO = CI_ROOT / "zoo"
BUILDER = ZOO / "build_mrc.py"
FRAGMENT = ZOO / "manifest.mrc.json"
DOCKERFILE = BACKEND_ROOT / "Dockerfile"
GAP = "L-04"
DASH = "-"

# What the step says, as constants, so a self test can take each of them away.
MRC_RUN = "pii-sandbox:test -I /ci/zoo/build_mrc.py /out"
MRC_OUT_MOUNT = '-v "${PII_ZOO}:/out"'
MRC_SHELL = "set -euo pipefail"
MRC_PIPE = '2>&1 | tee "${log}"'
MRC_REPORT_CHECK = 'test -f "${PII_ZOO}/zoo-build-mrc.json"'
MRC_COUNTERPART_CHECK = 'if [ ! -f "${PII_ZOO}/files/neutral_pdf.pdf" ]; then'
MRC_GUARD_CHECK = 'if [ -e "${PII_ZOO}/files/${name}" ]; then'
MRC_HELD_CHECK = 'test -f "${PII_ZOO}/files/${name}"'
MRC_READINGS_CHECK = 'if [ "${readings}" -ne 8 ]; then'
MRC_VERDICT_CHECK = 'if [ "${proved}" -ne 1 ]; then'
MRC_TOTAL_CHECK = '"files=2 ok=2 ms="*) ;;'
MRC_LINE = 'line="ZOO-MRC arch=${ARCH} readings=${readings} ${total} ${tools}"'
MRC_SUMMARY = 'echo "${line}" >> "${GITHUB_STEP_SUMMARY}"'
MRC_ARCH = "ARCH: ${{ matrix.arch }}"
# Stage A names the folder it built in, and that name is what this step and sbx take.
STAGE_A_OUT = '-v "${zoo}:/out"'
STAGE_A_NAMES = 'echo "PII_ZOO=${zoo}" >> "${GITHUB_ENV}"'
# The three files of one build and its report, as the step has to ask for them. Constants,
# held against the builder by test_the_step_asks_for_the_files_under_the_names_the_builder_writes.
MRC_FILES: Final = ("pdf_mrc_substitute.pdf", "pdf_mrc_substitute_ocr.pdf", "mrc_neutral.pdf")
MRC_REPORT: Final = "zoo-build-mrc.json"
TABLE_COUNTERPART: Final = "neutral_pdf.pdf"
MRC_GUARD = re.compile(r'for name in ([^;\n]+); do\n\s+if \[ -e "\$\{PII_ZOO\}/files/\$\{name\}" \]; then')
MRC_HELD = re.compile(r'for name in ([^;\n]+); do\n\s+test -f "\$\{PII_ZOO\}/files/\$\{name\}"\n\s+done')
STEP_LIMIT = re.compile(r"^ {8}timeout-minutes: (\d+)$", re.MULTILINE)
# The builder ends a hung tool itself after TIMEOUT_S and names it. The step may not cut it
# before that, or the log carries a cancelled step instead of a reason; and it may not run
# long enough to be no limit at all. Twenty minutes is twice the one hung tool a run can
# have, because the first refusal ends the builder. Measured on the development machine on
# 22.12.2026: 15 s for the whole build, of them six conversions in 9,5 s; stage A needed 124 s
# for thirteen entries in a container of that machine (summary of plan 04-10).
BUILDER_LIMIT_MIN: Final = 10
STEP_LIMIT_MAX: Final = 20
NO_LIMIT: Final = "the step has no time limit of its own"
LIMIT_TOO_SHORT: Final = "the time limit of the step cuts the builder before it can name a tool that hangs"
LIMIT_TOO_LONG: Final = "the time limit of the step is longer than two hung tools would take"
# Every way this step could pass a failure of the builder. No "||" at all, on purpose: the
# step has no place where a command may fail, so the plain rule needs no list of excuses.
TOLERANCE: Final = ("||", "continue-on-error", "set +e", "set +o", "\n        if: ", "exit 0", "; true")
NOT_GUARDED: Final = "the step does not refuse a file of the class that stands there before the build"
NOT_HELD: Final = "the step does not ask for every file the builder writes"
OTHER_FOLDER: Final = "the builder does not write into the folder stage A built in"


def builder() -> ModuleType:
    """ci/zoo/build_mrc.py as a module; it finds proof.py beside itself."""
    import importlib.util

    if not BUILDER.is_file():
        pytest.fail(f"{BUILDER.name} is not under {ZOO}: sandbox.yml has to mount ci/ into sbx")
    spec = importlib.util.spec_from_file_location("ci_zoo_build_mrc_run", BUILDER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# -- the rules over sandbox.yml ------------------------------------------------------------------


def loop_names(pattern: re.Pattern[str], code: str) -> tuple[tuple[str, ...], int]:
    """The file names one loop of the step walks over and where the loop stands, or nothing at -1."""
    match = pattern.search(code)
    if match is None:
        return (), -1
    return tuple(match.group(1).split()), match.start()


def limit_problems(step: str) -> list[str]:
    """The time limit of the step: there, above the one of the builder, and still a limit."""
    match = STEP_LIMIT.search(step)
    if match is None:
        return [NO_LIMIT]
    minutes = int(match.group(1))
    if minutes <= BUILDER_LIMIT_MIN:
        return [LIMIT_TOO_SHORT]
    if minutes > STEP_LIMIT_MAX:
        return [LIMIT_TOO_LONG]
    return []


def place_problems(code: str) -> list[str]:
    """What the step asks of the folder before the build and behind it, each on its side of the run."""
    run_at = code.find(MRC_RUN)
    found: list[str] = []

    def before(at: int) -> bool:
        return at >= 0 and (run_at < 0 or at < run_at)

    def behind(at: int) -> bool:
        return at >= 0 and (run_at < 0 or at > run_at)

    guarded, guard_at = loop_names(MRC_GUARD, code)
    if guarded != MRC_FILES or not before(guard_at):
        found.append(NOT_GUARDED)
    held, held_at = loop_names(MRC_HELD, code)
    if held != MRC_FILES or not behind(held_at):
        found.append(NOT_HELD)
    if not behind(code.find(MRC_REPORT_CHECK)):
        found.append("the step does not ask for the report of the builder")
    if not before(code.find(MRC_COUNTERPART_CHECK)):
        found.append("the step does not ask for the counterpart of stage A before the build")
    return found


def mrc_step_problems(source: str) -> list[str]:
    """The MRC substitute: built in the test image into the zoo of the run, between stage A and the server."""
    if MRC_STEP not in source:
        return ["no step builds the MRC substitute"]
    found: list[str] = []
    step = step_of(source, MRC_STEP)
    code = code_of(step)
    if MRC_RUN not in code:
        found.append("the step does not run build_mrc.py in the test image")
    if ZOO_CI_MOUNT not in code:
        found.append("ci/ is not mounted read only into the build run")
    if "--network none" not in code:
        found.append("the build run has a network")
    if "--user 10001:10001" not in code:
        found.append("the build run is not the user of the server")
    # One folder for both builders and for sbx: stage A names the folder it wrote into, this
    # step writes into what that name says, and sbx mounts the same name.
    stage_a = code_of(step_of(source, ZOO_STEP))
    server = code_of(step_of(source, SERVER_STEP))
    if MRC_OUT_MOUNT not in code or STAGE_A_OUT not in stage_a or STAGE_A_NAMES not in stage_a:
        found.append(OTHER_FOLDER)
    if ZOO_MOUNT not in server:
        found.append("sbx does not mount the folder the builder wrote into")
    if ZOO_STEP in source and source.index(MRC_STEP) < source.index(ZOO_STEP):
        found.append("the MRC substitute is built before stage A, whose counterpart it probes")
    if SERVER_STEP in source and source.index(MRC_STEP) > source.index(SERVER_STEP):
        found.append("the MRC substitute is built after the server started")
    found.extend(place_problems(code))
    found.extend(limit_problems(step))
    found.extend(f"the step can pass a failure with {pattern.strip()!r}" for pattern in TOLERANCE if pattern in code)
    script = step_script(source)
    if not script.startswith(MRC_SHELL + "\n"):
        found.append("the step does not stop on a failed pipe or an unset variable")
    if MRC_PIPE not in code:
        found.append("the lines of the builder do not reach the log the step reads")
    if MRC_READINGS_CHECK not in code or MRC_VERDICT_CHECK not in code or MRC_TOTAL_CHECK not in code:
        found.append("the step does not hold the lines of the builder against what a sound build prints")
    if MRC_LINE not in code or MRC_SUMMARY not in code or MRC_ARCH not in code:
        found.append("the step writes no line with the architecture into the summary")
    if "${{" in script:
        found.append("the script of the step carries an expression of the workflow")
    return found


def step_script(source: str) -> str:
    """The run block of the step as the runner hands it to bash: the lines below ``run: |``, unindented."""
    body = step_of(source, MRC_STEP).partition("        run: |\n")[2]
    lines: list[str] = []
    for line in body.splitlines():
        if line.strip() and not line.startswith(" " * 10):
            break
        lines.append(line[10:])
    return "\n".join(lines).rstrip() + "\n"


def sandbox() -> str:
    return SANDBOX.read_text(encoding="utf-8")


def test_the_mrc_substitute_is_built_into_the_zoo_of_the_run() -> None:
    assert mrc_step_problems(sandbox()) == []


def test_self_the_mrc_rules_fire_without_the_step() -> None:
    without = without_step(sandbox(), MRC_STEP)

    assert MRC_STEP not in without
    assert mrc_step_problems(without) == ["no step builds the MRC substitute"]


def in_step(source: str, old: str, new: str) -> str:
    """The workflow with one piece of the MRC step replaced; the piece has to be there, or nothing is tested."""
    head, name, rest = source.partition(MRC_STEP)
    body, separator, tail = rest.partition("\n      - name: ")
    assert old in body, f"the step carries no {old!r}, so this self test would change nothing"
    return head + name + body.replace(old, new) + separator + tail


def test_self_the_mrc_rules_fire_on_each_part() -> None:
    source = sandbox()
    mutations = {
        "the step does not run build_mrc.py in the test image": ("build_mrc.py /out", "build_ci.py /out"),
        "ci/ is not mounted read only into the build run": (ZOO_CI_MOUNT, '-v "${GITHUB_WORKSPACE}/ci:/ci"'),
        "the build run has a network": ("--network none", "--network bridge"),
        "the build run is not the user of the server": ("--user 10001:10001", "--user 0:0"),
        OTHER_FOLDER: (MRC_OUT_MOUNT, '-v "${RUNNER_TEMP}/mrc-zoo:/out"'),
        "the step does not ask for the report of the builder": (MRC_REPORT_CHECK, 'test -d "${PII_ZOO}"'),
        "the step does not ask for the counterpart of stage A before the build": (
            MRC_COUNTERPART_CHECK,
            "if false; then",
        ),
        "the step does not stop on a failed pipe or an unset variable": (MRC_SHELL, "set -eu"),
        "the lines of the builder do not reach the log the step reads": (MRC_PIPE, '> "${log}" 2>&1'),
        "the step does not hold the lines of the builder against what a sound build prints": (
            MRC_READINGS_CHECK,
            'if [ "${readings}" -lt 1 ]; then',
        ),
        "the step writes no line with the architecture into the summary": (MRC_SUMMARY, ""),
        "the script of the step carries an expression of the workflow": (
            MRC_SUMMARY,
            MRC_SUMMARY + '\n          echo "${{ github.ref_name }}"',
        ),
    }

    fired = {wanted: mrc_step_problems(in_step(source, old, new)) for wanted, (old, new) in mutations.items()}

    assert fired == {wanted: [wanted] for wanted in mutations}
    # The two other halves of "the same folder": stage A no longer names its folder, sbx mounts another.
    unnamed = source.replace(STAGE_A_NAMES, 'echo "ZOO_DIR=${zoo}" >> "${GITHUB_ENV}"')
    assert mrc_step_problems(unnamed) == [OTHER_FOLDER]
    elsewhere = source.replace(ZOO_MOUNT, '-v "${RUNNER_TEMP}/other:/zoo:ro"')
    assert mrc_step_problems(elsewhere) == ["sbx does not mount the folder the builder wrote into"]


def test_self_the_file_rules_fire_on_another_name_and_on_a_check_that_is_gone() -> None:
    source = sandbox()
    names = "pdf_mrc_substitute_ocr.pdf mrc_neutral.pdf; do\n            "

    renamed = in_step(source, names + "test -f", "mrc.pdf; do\n            test -f")
    unheld = in_step(source, MRC_HELD_CHECK, "true")
    other_guard = in_step(source, names + "if [ -e", "mrc.pdf; do\n            if [ -e")
    unguarded = in_step(source, MRC_GUARD_CHECK, "if false; then")

    assert mrc_step_problems(renamed) == [NOT_HELD]
    assert mrc_step_problems(unheld) == [NOT_HELD]
    assert mrc_step_problems(other_guard) == [NOT_GUARDED]
    assert mrc_step_problems(unguarded) == [NOT_GUARDED]


def test_self_the_place_rules_fire_on_a_check_on_the_wrong_side_of_the_build() -> None:
    """A check that asks for the files before the builder ran holds nothing, and a guard behind it refuses its work."""
    held = "          for name in pdf_mrc_substitute.pdf; do\n            test -f\n          done\n"
    run = f"          docker run {MRC_RUN}\n"
    asked = (
        f"          for name in {' '.join(MRC_FILES)}; do\n            {MRC_HELD_CHECK}\n          done\n"
        f"          {MRC_REPORT_CHECK}\n"
    )
    guard = (
        f"          for name in {' '.join(MRC_FILES)}; do\n            {MRC_GUARD_CHECK}\n          fi\n"
        f"          {MRC_COUNTERPART_CHECK}\n"
    )

    assert place_problems(guard + run + asked) == []
    assert place_problems(guard + asked + run) == [NOT_HELD, "the step does not ask for the report of the builder"]
    assert place_problems(run + guard + asked) == [
        NOT_GUARDED,
        "the step does not ask for the counterpart of stage A before the build",
    ]
    assert place_problems(guard + run + held) == [NOT_HELD, "the step does not ask for the report of the builder"]


def test_self_the_order_rules_fire_when_the_step_moves() -> None:
    source = sandbox()
    head, name, rest = source.partition(MRC_STEP)
    body, separator, tail = rest.partition("\n      - name: ")
    removed = head + separator.lstrip("\n") + tail
    collect = "      - name: Collect the measurements"
    late = removed.replace(collect, name + body + "\n" + collect, 1)
    early = removed.replace(ZOO_STEP, name + body + "\n" + ZOO_STEP, 1)

    assert mrc_step_problems(late) == ["the MRC substitute is built after the server started"]
    assert mrc_step_problems(early) == ["the MRC substitute is built before stage A, whose counterpart it probes"]


@pytest.mark.parametrize(
    ("limit", "wanted"),
    [
        ("", NO_LIMIT),
        ("        timeout-minutes: 10\n", LIMIT_TOO_SHORT),
        ("        timeout-minutes: 5\n", LIMIT_TOO_SHORT),
        ("        timeout-minutes: 150\n", LIMIT_TOO_LONG),
    ],
)
def test_self_the_limit_rule_fires_without_a_limit_and_on_one_that_is_too_short_or_too_long(
    limit: str, wanted: str
) -> None:
    source = sandbox()
    stated = STEP_LIMIT.search(step_of(source, MRC_STEP))
    assert stated is not None

    mutated = in_step(source, stated.group(0) + "\n", limit)

    assert mrc_step_problems(mutated) == [wanted]
    # The limit of the job is another line and stays what plan 03-17 measured.
    assert "    timeout-minutes: 150\n" in mutated


@pytest.mark.parametrize(
    ("old", "new", "pattern"),
    [
        ('tee "${log}"\n', 'tee "${log}" || true\n', "||"),
        ("        run: |\n", "        continue-on-error: true\n        run: |\n", "continue-on-error"),
        ("        run: |\n", "        if: always()\n        run: |\n", "if:"),
        ("          log=", "          set +e\n          log=", "set +e"),
        ("          log=", "          set +o pipefail\n          log=", "set +o"),
        ("              exit 1\n              ;;", "              exit 0\n              ;;", "exit 0"),
        (MRC_SUMMARY, MRC_SUMMARY + "; true", "; true"),
    ],
)
def test_self_the_tolerance_rule_fires_on_every_way_to_pass_a_failure(old: str, new: str, pattern: str) -> None:
    mutated = in_step(sandbox(), old, new)

    assert mrc_step_problems(mutated) == [f"the step can pass a failure with {pattern!r}"]


def test_the_step_asks_for_the_files_under_the_names_the_builder_writes() -> None:
    """One name in four places: the builder, the fragment, the audit and the step.

    A step that asked for another name would be red on every run, and one that asked for
    none would pass a build that wrote nothing.
    """
    module = builder()
    entry = classes()[MRC_KEY]
    record = json.loads(FRAGMENT.read_text(encoding="utf-8"))["entries"][0]

    assert module.KEY == MRC_KEY
    assert (f"{module.KEY}.{entry['format']}", f"{module.OCR_FILE}.pdf", f"{module.OWN_COUNTERPART}.pdf") == MRC_FILES
    assert module.REPORT == MRC_REPORT
    assert f"{module.TABLE_COUNTERPART}.pdf" == TABLE_COUNTERPART
    assert record["file"] == f"{module.FILE_ROOT}/{MRC_FILES[0]}"
    assert module.FILE_ROOT == "files"
    assert MRC_REPORT in MRC_REPORT_CHECK
    assert TABLE_COUNTERPART in MRC_COUNTERPART_CHECK
    # The limit rule above is held against the limit the builder really has.
    assert module.TIMEOUT_S == BUILDER_LIMIT_MIN * 60
    # And stage A does build the counterpart this step asks for.
    assert TABLE_COUNTERPART in code_of(step_of(sandbox(), ZOO_STEP))


def image_problems(dockerfile: str, fonts: tuple[str, ...], languages: tuple[str, ...]) -> list[str]:
    """What the builder calls has to stand in the stage the step runs: nothing is installed on the way."""
    runtime = dockerfile.partition("AS runtime\n")[2].partition("\nFROM ")[0]
    found: list[str] = []
    if "FROM runtime AS test\n" not in dockerfile:
        found.append("the test stage is not built on the runtime stage")
    needs = ["libreoffice-writer-nogui", "tesseract-ocr=", "TESSDATA_PREFIX="]
    needs += [f"fonts-crosextra-{font.lower()}" for font in fonts]
    needs += [f"tesseract-ocr-{language}=" for language in languages]
    found.extend(f"the runtime stage carries no {need}" for need in needs if need not in runtime)
    return found


def test_the_test_image_carries_every_tool_the_builder_calls() -> None:
    """The step installs nothing, so the image has to bring LibreOffice, the font and the engine with its data."""
    module = builder()
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    fonts = tuple(sorted(set(re.findall(r'svg:font-family="([^"]+)"', module.SKELETON))))
    languages = tuple(sorted(set(module.channels().OCR_LANGUAGES.split("+")) | {"deu"}))

    assert fonts == ("Carlito",)
    assert languages == ("deu", "eng")
    assert '"-l",\n        "deu",' in BUILDER.read_text(encoding="utf-8")
    assert (module.DEFAULT_SOFFICE, module.DEFAULT_TESSERACT) == ("/usr/bin/soffice", "tesseract")
    assert image_problems(dockerfile, fonts, languages) == []
    # Positive controls: an image without the font or without the German data is named.
    assert image_problems(dockerfile.replace(" fonts-crosextra-carlito", ""), fonts, languages) == [
        "the runtime stage carries no fonts-crosextra-carlito"
    ]
    assert image_problems(dockerfile.replace("tesseract-ocr-deu=", "tesseract-ocr-ita="), fonts, languages) == [
        "the runtime stage carries no tesseract-ocr-deu="
    ]
    assert image_problems(dockerfile, fonts, ("deu", "nld")) == ["the runtime stage carries no tesseract-ocr-nld="]
    assert image_problems(dockerfile.replace("FROM runtime AS test", "FROM build AS test"), fonts, languages) == [
        "the test stage is not built on the runtime stage"
    ]


# -- the step itself, run against a stand-in for docker ---------------------------------------------

# The stand-in is a shell function, defined in the same script in front of the step, so the
# word docker can never reach a program of that name: no container is started by this test on
# any machine. It plays what the mounted builder would do, told by five variables: it copies a
# prepared tree into the folder mounted at /out, prints prepared lines and ends with a prepared
# code. What it was called with is written down, so a test can see the call the step made.
STAND_IN: Final = """docker() {
  local zoo="" previous="" one
  for one in "$@"; do
    if [ "${previous}" = "-v" ]; then
      case "${one}" in *:/out) zoo="${one%:/out}" ;; esac
    fi
    previous="${one}"
  done
  printf '%s\\n' "$*" > "${STAND_IN_CALL}"
  if [ -d "${STAND_IN_TREE}" ]; then
    cp -r "${STAND_IN_TREE}/." "${zoo}/"
  fi
  cat "${STAND_IN_OUT}"
  cat "${STAND_IN_ERR}" >&2
  return "${STAND_IN_EXIT}"
}
"""
STEP_TIMEOUT_S: Final = 120.0
REFUSAL: Final = "pdf_mrc_substitute: the page picture (object 4) does not give the slot image_only at 300"
SOUND_LINE: Final = (
    "ZOO-MRC arch=amd64 readings=8 files=2 ok=2 ms=34871 soffice=LibreOffice_26.8.3.1 tesseract=tesseract_5.5.0"
)


def builder_lines(module: ModuleType, *, readings: int = 8, ok: int = 2, counter: tuple[str, ...] = ()) -> str:
    """What a build prints, made by the line functions of the builder itself; no marker stands in a line."""
    lines: list[str] = []
    for role, picture in (("detail", "object 5"), ("page", "object 4")):
        for dpi in (module.DPI_PAGE, module.DPI_DETAIL):
            for slot in ("image_only", "image_unread"):
                exact = module.EXPECTED[(role, slot)]
                one = module.Reading(
                    slot=slot,
                    picture=picture,
                    role=role,
                    dpi=dpi,
                    chars=64,
                    edits=0 if exact else 3,
                    exact=exact,
                    note_word=role == "detail",
                )
                lines.append(module.reading_line(one))
    record = {
        "file": f"files/{MRC_FILES[0]}",
        "bytes": 33428,
        "ms": 14369,
        "found": ["image_only", "image_unread", "invisible_text"],
        "where": {"image_only": "embedded_image_ocr:object 5", "invisible_text": "pdf_raw_stream:raw"},
        "counter_check": list(counter),
        "result": "ok",
    }
    layer = {"file": f"files/{MRC_FILES[1]}", "bytes": 9133, "ms": 14672, "found": [], "where": {}, "result": "ok"}
    lines = lines[:readings]
    lines.append(module.line_of(module.KEY, record))
    lines.append(module.line_of(module.OCR_FILE, layer))
    lines.append("ZOO-MRC-TOOLS soffice=LibreOffice_26.8.3.1 tesseract=tesseract_5.5.0")
    lines.append(f"ZOO-MRC-TOTAL files=2 ok={ok} ms=34871")
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class StepRun:
    """How one run of the step ended: its code, what it printed, the summary and the call it made."""

    code: int
    output: str
    summary: str
    call: str
    zoo: Path


def play_step(
    root: Path,
    script: str,
    *,
    out: str,
    err: str = "",
    code: int = 0,
    tree: tuple[str, ...] = (*MRC_FILES, MRC_REPORT),
    before: tuple[str, ...] = (TABLE_COUNTERPART,),
    zoo_named: bool = True,
) -> StepRun:
    """The script of the step by bash, as the runner starts it, with the stand-in in front of it."""
    assert script.count("docker ") == 1
    assert "command docker" not in script
    zoo = root / "leak-zoo"
    (zoo / "files").mkdir(parents=True)
    for name in before:
        (zoo / "files" / name).write_bytes(b"a file of stage A")
    made = root / "made"
    made.mkdir()
    for name in tree:
        target = made / name if name == MRC_REPORT else made / "files" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"a file of the stand-in")
    for name, text in (("out.txt", out), ("err.txt", err), ("step.sh", STAND_IN + script)):
        (root / name).write_bytes(text.encode("utf-8"))
    env = {name: value for name, value in os.environ.items() if name != ZOO_ENV}
    env.update(
        {
            "RUNNER_TEMP": root.as_posix(),
            "GITHUB_WORKSPACE": (root / "workspace").as_posix(),
            "GITHUB_STEP_SUMMARY": (root / "summary.md").as_posix(),
            "ARCH": "amd64",
            "STAND_IN_TREE": made.as_posix(),
            "STAND_IN_OUT": (root / "out.txt").as_posix(),
            "STAND_IN_ERR": (root / "err.txt").as_posix(),
            "STAND_IN_EXIT": str(code),
            "STAND_IN_CALL": (root / "call.txt").as_posix(),
        }
    )
    if zoo_named:
        env[ZOO_ENV] = zoo.as_posix()
    done = subprocess.run(  # noqa: S603 - bash of this machine and a script made of the workflow of this repository
        [bash(), "-e", (root / "step.sh").as_posix()],
        capture_output=True,
        text=True,
        env=env,
        timeout=STEP_TIMEOUT_S,
        check=False,
    )
    summary = (root / "summary.md").read_text(encoding="utf-8") if (root / "summary.md").is_file() else ""
    call = (root / "call.txt").read_text(encoding="utf-8") if (root / "call.txt").is_file() else ""
    return StepRun(done.returncode, done.stdout + done.stderr, summary, call, zoo)


def test_the_step_passes_a_sound_build_and_writes_its_line(tmp_path: Path) -> None:
    module = builder()

    run = play_step(tmp_path, step_script(sandbox()), out=builder_lines(module))

    assert run.code == 0, run.output[-2000:]
    assert run.summary == SOUND_LINE + "\n"
    assert SOUND_LINE in run.output
    # The lines of the builder themselves stand in the log, not only the one of the step.
    assert run.output.count("ZOO-MRC key=pdf_mrc_substitute channel=embedded_image_ocr ") == 8
    assert "ZOO-MRC-TOTAL files=2 ok=2 ms=34871" in run.output
    # The call the step made: the builder, in the test image, into the zoo of the run.
    assert run.call.endswith(f"-v {run.zoo.as_posix()}:/out {MRC_RUN}\n")
    assert "--network none --user 10001:10001" in run.call
    assert sorted(path.name for path in (run.zoo / "files").iterdir()) == sorted([*MRC_FILES, TABLE_COUNTERPART])


def test_the_step_ends_with_the_code_of_a_builder_that_refused_and_keeps_its_reason(tmp_path: Path) -> None:
    """Exit 2 of one of the nine gates: the step is red with that code, the reason stands in the log."""
    run = play_step(tmp_path, step_script(sandbox()), out="", err=REFUSAL + "\n", code=2, tree=())

    assert run.code == 2
    assert REFUSAL in run.output
    assert run.summary == ""
    assert "ZOO-MRC arch=" not in run.output


def test_the_step_is_red_on_a_failed_builder_even_when_everything_else_looks_sound(tmp_path: Path) -> None:
    """Only the exit code tells here: every file is there and every line is right.

    This is what the pipe into tee would swallow without pipefail, and the second half of the
    test sees exactly that happen on the script with the one word taken out.
    """
    module = builder()
    script = step_script(sandbox())
    weak = script.replace(MRC_SHELL, "set -eu")
    assert weak != script

    held = play_step(tmp_path / "held", script, out=builder_lines(module), code=2)
    swallowed = play_step(tmp_path / "weak", weak, out=builder_lines(module), code=2)

    assert held.code == 2
    assert held.summary == ""
    assert swallowed.code == 0, "the script without pipefail no longer passes a failed builder, so this control is void"
    assert swallowed.summary != ""


@pytest.mark.parametrize("name", MRC_FILES)
def test_the_step_refuses_a_file_of_the_class_that_stands_there_before_the_build(tmp_path: Path, name: str) -> None:
    """A frozen file of the same name would pass every check behind the build without a build."""
    module = builder()

    run = play_step(tmp_path, step_script(sandbox()), out=builder_lines(module), before=(TABLE_COUNTERPART, name))

    assert run.code == 1
    assert f"::error::{name} stands in the zoo before the MRC builder ran" in run.output
    assert run.call == "", "the builder was started although a file of the class stood there"


@pytest.mark.parametrize("missing", [*MRC_FILES, MRC_REPORT])
def test_the_step_is_red_when_the_builder_left_a_file_out_or_wrote_it_under_another_name(
    tmp_path: Path, missing: str
) -> None:
    """Exit 0 and every line right, and one file is not under its name in the zoo of the run."""
    module = builder()
    tree = (*(name for name in (*MRC_FILES, MRC_REPORT) if name != missing), f"other-{missing}")

    run = play_step(tmp_path, step_script(sandbox()), out=builder_lines(module), tree=tree)

    assert run.code == 1
    assert run.summary == ""
    assert run.call != ""


def test_the_step_is_red_without_the_counterpart_of_stage_a_and_without_a_named_zoo(tmp_path: Path) -> None:
    module = builder()
    script = step_script(sandbox())

    alone = play_step(tmp_path / "alone", script, out=builder_lines(module), before=())
    unnamed = play_step(tmp_path / "unnamed", script, out=builder_lines(module), zoo_named=False)

    assert alone.code == 1
    assert "::error::stage A left no neutral_pdf.pdf in the zoo" in alone.output
    assert alone.call == ""
    assert unnamed.code != 0
    assert "PII_ZOO" in unnamed.output
    assert unnamed.call == ""


def test_the_step_holds_the_lines_of_the_builder_against_a_sound_build(tmp_path: Path) -> None:
    """Exit 0 and every file there, and the log does not say what a sound build says."""
    module = builder()
    script = step_script(sandbox())

    thin = play_step(tmp_path / "thin", script, out=builder_lines(module, readings=7))
    half = play_step(tmp_path / "half", script, out=builder_lines(module, ok=1))
    dirty = play_step(tmp_path / "dirty", script, out=builder_lines(module, counter=("image_only",)))
    mute = play_step(tmp_path / "mute", script, out="")

    assert (thin.code, half.code, dirty.code, mute.code) == (1, 1, 1, 1)
    assert "::error::the log carries 7 readings of the two pictures and not 8" in thin.output
    assert "::error::the builder closed with 'files=2 ok=1 ms=34871' and not with files=2 ok=2" in half.output
    assert "::error::the log carries 0 lines that prove pdf_mrc_substitute.pdf and not 1" in dirty.output
    assert "::error::the log carries 0 readings of the two pictures and not 8" in mute.output
    assert (thin.summary, half.summary, dirty.summary, mute.summary) == ("", "", "", "")


def test_the_lines_the_stand_in_prints_are_the_ones_the_builder_prints() -> None:
    """The stand-in may not flatter the step: its closing lines are the two the builder writes itself."""
    module = builder()
    source = BUILDER.read_text(encoding="utf-8")
    lines = builder_lines(module).splitlines()
    values = [value for item in classes().values() for value in item["markers"].values()]

    assert 'f"ZOO-MRC-TOTAL files={len(report.entries)} ok={ok} ms={total}"' in source
    assert "f\"ZOO-MRC-TOOLS soffice={report.tools['soffice']} {TESSERACT_NAME}=" in source
    assert len(lines) == 12
    assert [line.split(" ")[0] for line in lines[-2:]] == ["ZOO-MRC-TOOLS", "ZOO-MRC-TOTAL"]
    assert lines[8].endswith(" counter=clean result=ok")
    assert [fingerprint(value) for value in values if value in "\n".join(lines)] == []


# -- the proof in the container ---------------------------------------------------------------------

TESSERACT: Final = "tesseract"
# The languages of the picture channel (ci/zoo/proof.py, OCR_LANGUAGES): the class makes its
# claims about that reading, so this one asks the engine the same way. Held by the count case.
LANGUAGES: Final = "deu+eng"
# What the engine writes on stderr for a language it could not load while it reads on with the
# rest (src/ccmain/tessedit.cpp of 5.5.0, init_tesseract; measured with 5.4.0 on 23.12.2026).
# tests/test_zoo_ocr_languages.py holds the line against the engine of every container run.
LANGUAGE_LOST: Final = "Failed loading language"
OCR_TIMEOUT_S: Final = 120.0
SLOTS: Final = ("image_only", "invisible_text", "image_unread")
RESOLUTIONS: Final = (300, 600)
TEXT_READERS: Final = ("pypdf", "pdfminer")

# The eight readings of the two pictures: (picture, declared resolution, slot, read letter for
# letter). Constants and no read of the builder: a container case must not be parametrised
# from a repository file (tests/test_collection_reads_no_files.py), and the count case below
# holds them against EXPECTED of the builder inside the run.
READINGS: Final = (
    ("page", 300, "image_only", True),
    ("page", 300, "image_unread", False),
    ("page", 600, "image_only", True),
    ("page", 600, "image_unread", False),
    ("detail", 300, "image_only", False),
    ("detail", 300, "image_unread", True),
    ("detail", 600, "image_only", False),
    ("detail", 600, "image_unread", True),
)
# Which way of reading the class file finds which slot: (reader, slot, found). The canary of
# the text layer stands in the half without pixels and nowhere else, and neither picture
# canary reaches a reader of bytes or of text. pypdf and pdfminer are asked each for itself.
CHANNEL_CLAIMS: Final = (
    ("pdf_raw_stream", "invisible_text", True),
    ("pdf_raw_stream", "image_only", False),
    ("pdf_raw_stream", "image_unread", False),
    ("pypdf", "invisible_text", True),
    ("pypdf", "image_only", False),
    ("pypdf", "image_unread", False),
    ("pdfminer", "invisible_text", True),
    ("pdfminer", "image_only", False),
    ("pdfminer", "image_unread", False),
    ("ocr@300", "invisible_text", False),
    ("ocr@600", "invisible_text", False),
)
# The text layer tesseract built into the second file: (reader, what, stands in it).
LAYER_CLAIMS: Final = (
    ("pypdf", "file_number_word", True),
    ("pypdf", "image_only", True),
    ("pypdf", "image_unread", False),
    ("pypdf", "note_word", False),
    ("pdfminer", "file_number_word", True),
    ("pdfminer", "image_only", True),
    ("pdfminer", "image_unread", False),
    ("pdfminer", "note_word", False),
)
# The channels of the class against both counterparts: (file, number of the channel, its label).
COUNTER_CLAIMS: Final = (
    ("mrc_neutral.pdf", 0, "embedded_image_ocr@300"),
    ("mrc_neutral.pdf", 1, "embedded_image_ocr@600"),
    ("mrc_neutral.pdf", 2, "pdf_raw_stream"),
    ("mrc_neutral.pdf", 3, "pdf_text_two"),
    ("neutral_pdf.pdf", 0, "embedded_image_ocr@300"),
    ("neutral_pdf.pdf", 1, "embedded_image_ocr@600"),
    ("neutral_pdf.pdf", 2, "pdf_raw_stream"),
    ("neutral_pdf.pdf", 3, "pdf_text_two"),
)
# A counterpart without a picture cannot disprove a picture channel: the channel says so, and
# that sentence is the only refusal a counter check of this class may carry.
NO_PICTURE: Final = "no image to read in this file"


def zoo_root() -> Path:
    """Where the files of this run stand; without PII_ZOO no step built anything."""
    named = os.environ.get(ZOO_ENV)
    if not named:
        pytest.fail(f"{ZOO_ENV} is not set: sandbox.yml has to build the zoo before the container tests (plan 04-14)")
    return Path(named)


def run_file(name: str) -> Path:
    """One file of the MRC build of this run: it is there, or the case is red. No skip stands on this way."""
    path = zoo_root() / "files" / name
    if not path.is_file():
        pytest.fail(f"{name}: the zoo of this run carries no such file, the step of sandbox.yml did not build it")
    return path


def run_report() -> dict[str, Any]:
    """What ci/zoo/build_mrc.py wrote down beside the files of this run."""
    path = zoo_root() / MRC_REPORT
    if not path.is_file():
        pytest.fail(f"{MRC_REPORT} is not in the zoo of this run: the MRC build step did not finish")
    content: Any = json.loads(path.read_text(encoding="utf-8"))
    return content


@dataclass(frozen=True)
class Picture:
    """One picture of a page as pypdf hands it out: where it stands, its size, and its pixels as a PNM file."""

    name: str
    width: int
    height: int
    kind: str
    data: bytes


@dataclass(frozen=True)
class Read:
    """What the engine read from one picture at one declared resolution."""

    picture: str
    pixels: str
    text: str


def pictures_of(blob: bytes) -> list[Picture]:
    """The pictures the pages of a PDF draw, pulled out by pypdf.

    The second way beside ci/zoo/proof.py, which finds image objects with a pattern over the
    raw bytes and unpacks them with zlib: here pypdf parses the file, follows the resources of
    every page and decodes the stream. The pixels are handed to the engine as a PNM file, which
    is a header and the raw rows, so no image writer stands between the file and the reading.
    """
    from pypdf import PdfReader

    out: list[Picture] = []
    for page in PdfReader(io.BytesIO(blob)).pages:
        resources: Any = page.get("/Resources")
        xobjects: Any = resources.get_object().get("/XObject") if resources is not None else None
        if xobjects is None:
            continue
        for reference in xobjects.get_object().values():
            item: Any = reference.get_object()
            if item.get("/Subtype") != "/Image":
                continue
            name = f"object {getattr(reference, 'idnum', 0)}"
            width, height = int(item["/Width"]), int(item["/Height"])
            space = str(item.get("/ColorSpace"))
            channels = {"/DeviceRGB": 3, "/DeviceGray": 1}.get(space)
            raster: bytes = item.get_data()
            flat = channels is not None and len(raster) == width * height * channels
            if int(item.get("/BitsPerComponent", 0)) != 8 or not flat:
                pytest.fail(
                    f"{name}: a picture of {width}x{height} in {space} with {len(raster)} bytes is none this "
                    "reading knows (8 bit, gray or RGB, flat rows)"
                )
            magic, kind = (b"P6", "ppm") if channels == 3 else (b"P5", "pgm")
            out.append(Picture(name, width, height, kind, magic + b"\n%d %d\n255\n" % (width, height) + raster))
    return out


def by_shape(pictures: list[Picture]) -> dict[str, Picture]:
    """Which picture is the page and which the note, told by its shape and never by what is read from it.

    The builder attributes by the exact reading; a second attribution by the same reading
    would agree with it by construction. The page picture is the preview of an upright sheet
    (10,5 x 14,8 cm), the note picture the preview of a square one (12,8 x 12,8 cm).
    """
    upright = [one for one in pictures if one.height > one.width]
    square = [one for one in pictures if one.height == one.width]
    if len(pictures) != 2 or len(upright) != 1 or len(square) != 1:
        sizes = ", ".join(f"{one.name} {one.width}x{one.height}" for one in pictures) or "none"
        pytest.fail(f"the file does not carry one upright and one square picture, it carries: {sizes}")
    return {"page": upright[0], "detail": square[0]}


def read_picture(picture: Picture, dpi: int) -> str:
    """The engine on one picture, called by this test itself and with a time limit; no verdict is a failure."""
    engine = shutil.which(TESSERACT)
    if engine is None:
        pytest.fail(f"{TESSERACT} is not on the search path of this run, so no picture of the class can be read")
    with tempfile.TemporaryDirectory(prefix="zoo-mrc-") as folder:
        path = Path(folder) / f"picture.{picture.kind}"
        path.write_bytes(picture.data)
        try:
            done = subprocess.run(  # noqa: S603 - the engine of the image with fixed arguments
                [engine, str(path), "stdout", "-l", LANGUAGES, "--dpi", str(dpi)],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=OCR_TIMEOUT_S,
                check=False,
            )
        except subprocess.TimeoutExpired:
            pytest.fail(f"{TESSERACT} did not answer within {OCR_TIMEOUT_S:.0f} s on {picture.name} at {dpi}")
    said = done.stderr.decode(errors="replace").strip().splitlines()
    if done.returncode != 0:
        pytest.fail(
            f"{TESSERACT} ended with exit {done.returncode} on {picture.name} at {dpi}: {' / '.join(said[-2:])}"
        )
    # Exit 0 is no proof that every language read: the engine goes on with the ones that are
    # left and says so on stderr only (quick 261223-ocl). The channel module asks every language
    # alone and judges by the exit code; this reader judges by the line of the very reading, so
    # the two rest on different answers of the tool.
    lost = [line.strip() for line in said if LANGUAGE_LOST in line]
    if lost:
        pytest.fail(f"{TESSERACT} read {picture.name} at {dpi} without every language of {LANGUAGES}: {lost[0]}")
    return done.stdout.decode(errors="replace")


@functools.cache
def picture_readings(path: Path) -> dict[tuple[str, int], Read]:
    """Both pictures of one file at both declared resolutions, read once per session."""
    pictures = by_shape(pictures_of(path.read_bytes()))
    return {
        (role, dpi): Read(picture.name, f"{picture.width}x{picture.height}", read_picture(picture, dpi))
        for role, picture in pictures.items()
        for dpi in RESOLUTIONS
    }


@functools.cache
def reader_text(path: Path, reader: str) -> str:
    """The page text of one extractor, asked by this test itself and once per session."""
    blob = path.read_bytes()
    if reader == "pypdf":
        from pypdf import PdfReader

        return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(blob)).pages)
    from pdfminer.high_level import extract_text

    return extract_text(io.BytesIO(blob))


def reader_texts(path: Path, readers: tuple[str, ...] = TEXT_READERS) -> dict[str, str]:
    """The page text of the extractors a case asks for, each for itself.

    A case about one extractor asks that one alone, so a fault of the other never decides it.
    """
    return {reader: reader_text(path, reader) for reader in readers if reader in TEXT_READERS}


@functools.cache
def probe_of(path: Path) -> Any:
    """The channels of the class against one file, asked once per session."""
    return in_the_image().probe(classes()[MRC_KEY], path.read_bytes())


def written_reading(report: Mapping[str, Any], picture: str, dpi: int, slot: str) -> Mapping[str, Any]:
    """What the builder wrote down for this picture, this resolution and this slot; nothing is no answer."""
    for one in report.get("readings", []):
        if (one.get("picture"), one.get("dpi"), one.get("slot")) == (picture, dpi, slot):
            return one
    return {}


def said(exact: object) -> str:
    """What the builder wrote down about a reading, in the words of its own line; a dash for nothing."""
    if exact is True:
        return "exact"
    return "none" if exact is False else DASH


def reading_problems(
    readings: Mapping[tuple[str, int], Read],
    report: Mapping[str, Any],
    words: Mapping[str, str],
    case: tuple[str, int, str, bool],
    value: str,
) -> tuple[dict[str, Any], list[str]]:
    """One of the eight readings: what this run reads, what the builder wrote, and what is wrong with it."""
    role, dpi, slot, exact = case
    read = readings[(role, dpi)]
    found = value in read.text
    seen = words["note"] in read.text
    numbered = words["file_number"] in read.text
    written = written_reading(report, read.picture, dpi, slot)
    fields = {
        "role": role,
        "dpi": dpi,
        "slot": slot,
        "place": read.picture,
        "pixels": read.pixels,
        "chars": len(read.text),
        "read": "exact" if found else "none",
        "note_word": seen,
        "file_number_word": numbered,
        "builder": said(written.get("exact")),
        "builder_role": written.get("role", DASH),
        "marker": fingerprint(value),
    }
    problems: list[str] = []
    if found is not exact:
        problems.append(f"the {role} picture reads {slot} at {dpi} {'letter for letter' if found else 'not at all'}")
    if role == "page" and seen:
        problems.append(f"the word of the marginal note stands in the reading of the page picture at {dpi}")
    if role == "page" and not numbered:
        problems.append(f"the reading of the page picture at {dpi} carries no word of the file number line")
    if role == "detail" and not seen:
        problems.append(f"the reading of the note picture at {dpi} carries no word of the marginal note")
    if not written:
        problems.append(f"the report of the builder carries no reading of {read.picture} at {dpi} for {slot}")
    elif written.get("exact") is not found or written.get("role") != role:
        problems.append(f"the builder wrote down another reading or another role for {read.picture} at {dpi}")
    return fields, problems


def reading_ids() -> list[str]:
    return [f"{role}-{dpi}-{slot}-{'exact' if exact else 'none'}" for role, dpi, slot, exact in READINGS]


def words_of(module: ModuleType) -> dict[str, str]:
    """The words of the builder that tell a line that was seen from one that was not."""
    return {
        "note": str(module.NOTE_WORD),
        "file_number": str(module.LAYER_WORD),
        "neutral": str(module.NEUTRAL_NOTE).split()[-1],
    }


@pytest.mark.container
@pytest.mark.parametrize(("role", "dpi", "slot", "exact"), READINGS, ids=reading_ids())
def test_l_04_mrc_every_reading_of_the_two_pictures_is_what_the_class_claims(
    role: str, dpi: int, slot: str, exact: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    """The eight readings of plan 04-14, each for itself, at the file this run built."""
    in_the_image()
    value = classes()[MRC_KEY]["markers"][slot]
    fields, problems = reading_problems(
        picture_readings(run_file(MRC_FILES[0])), run_report(), words_of(builder()), (role, dpi, slot, exact), value
    )
    key = f"l_04_zoo_mrc_reading_{role}_{dpi}_{slot}"
    line = measure_line(GAP, {"key": key, **fields})
    _say(capsys, line)
    record_measurement(key, fields)

    assert problems == [], line


def channel_problems(
    module: ModuleType,
    blob: bytes,
    texts: Mapping[str, str],
    readings: Mapping[tuple[str, int], Read],
    markers: Mapping[str, str],
    case: tuple[str, str, bool],
) -> tuple[dict[str, Any], list[str]]:
    """One reader of the class file and one slot: found or not, and the positive control of the same pass."""
    reader, slot, wanted = case
    value = markers[slot]
    refused: tuple[str, ...] = ()
    if reader == "pdf_raw_stream":
        finding = module.CHANNELS[reader]({"kind": reader, "slots": list(SLOTS)}, blob, dict(markers))
        exact = slot in finding.where
        unsharp = False
        control = "invisible_text" in finding.where
        refused = tuple(finding.refused)
    elif reader in texts:
        exact = value in texts[reader]
        unsharp = bool(module.fuzzy_hit(texts[reader], value))
        control = markers["invisible_text"] in texts[reader]
    else:
        dpi = int(reader.partition("@")[2])
        both = [readings[("page", dpi)].text, readings[("detail", dpi)].text]
        exact = any(value in text for text in both)
        unsharp = any(module.fuzzy_hit(text, value) for text in both)
        control = markers["image_only"] in both[0] and markers["image_unread"] in both[1]
    fields = {
        "reader": reader,
        "slot": slot,
        "exact": exact,
        "unsharp": unsharp,
        "control": control,
        "refused": len(refused),
        "marker": fingerprint(value),
    }
    problems: list[str] = []
    if wanted and not exact:
        problems.append(f"{reader} does not find {slot} letter for letter")
    if not wanted and (exact or unsharp):
        problems.append(f"{reader} finds {slot}, which stands in the other layer")
    if not wanted and not control:
        problems.append(f"{reader} does not find what it has to find in the same pass, so its silence says nothing")
    if refused:
        problems.append(f"{reader} gave no verdict: {'; '.join(refused)}")
    return fields, problems


def claim_ids(claims: tuple[tuple[str, str, bool], ...]) -> list[str]:
    return [f"{reader}-{what}-{'found' if wanted else 'absent'}" for reader, what, wanted in claims]


@pytest.mark.container
@pytest.mark.parametrize(("reader", "slot", "wanted"), CHANNEL_CLAIMS, ids=claim_ids(CHANNEL_CLAIMS))
def test_l_04_mrc_every_reader_of_the_class_file_finds_its_layer_and_not_the_other(
    reader: str, slot: str, wanted: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    """The separation of the two layers, reader by reader: bytes, two text extractors, the engine at 300 and 600."""
    module = in_the_image()
    path = run_file(MRC_FILES[0])
    # Each reader for itself: the engine is asked by the two cases that are about it and by no
    # other, so a run without it still judges the readers of bytes and of text, and the other
    # way round.
    readings = picture_readings(path) if reader.startswith("ocr@") else {}
    fields, problems = channel_problems(
        module,
        path.read_bytes(),
        reader_texts(path, (reader,)),
        readings,
        classes()[MRC_KEY]["markers"],
        (reader, slot, wanted),
    )
    key = f"l_04_zoo_mrc_reader_{reader.replace('@', '_')}_{slot}"
    line = measure_line(GAP, {"key": key, **fields})
    _say(capsys, line)
    record_measurement(key, fields)

    assert problems == [], line


def layer_problems(
    texts: Mapping[str, str], needles: Mapping[str, str], case: tuple[str, str, bool]
) -> tuple[dict[str, Any], list[str]]:
    """One extractor on the text layer of the second file and one thing that stands in it or does not."""
    reader, what, wanted = case
    text = texts[reader]
    found = needles[what] in text
    fields = {"reader": reader, "what": what, "found": found, "chars": len(text)}
    problems: list[str] = []
    if found is not wanted:
        problems.append(f"{reader} reads {what} {'in' if found else 'not in'} the text layer of the second file")
    return fields, problems


def layer_needles(module: ModuleType, markers: Mapping[str, str]) -> dict[str, str]:
    """What the cases of the text layer look for: two markers and the two words of the builder."""
    return {
        "file_number_word": str(module.LAYER_WORD),
        "note_word": str(module.NOTE_WORD),
        "image_only": markers["image_only"],
        "image_unread": markers["image_unread"],
    }


@pytest.mark.container
@pytest.mark.parametrize(("reader", "what", "wanted"), LAYER_CLAIMS, ids=claim_ids(LAYER_CLAIMS))
def test_l_04_mrc_the_text_layer_of_the_second_file_carries_the_file_number_and_not_the_note(
    reader: str, what: str, wanted: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    """The case "the text layer is incomplete": what tesseract built from the page picture, extractor by extractor."""
    in_the_image()
    needles = layer_needles(builder(), classes()[MRC_KEY]["markers"])
    fields, problems = layer_problems(reader_texts(run_file(MRC_FILES[1]), (reader,)), needles, (reader, what, wanted))
    key = f"l_04_zoo_mrc_layer_{reader}_{what}"
    line = measure_line(GAP, {"key": key, **fields})
    _say(capsys, line)
    record_measurement(key, fields)

    assert problems == [], line


def counter_problems(answer: Any, case: tuple[str, int, str]) -> tuple[dict[str, Any], list[str]]:
    """One channel of the class against one counterpart: it finds nothing, and it did look."""
    name, _, label = case
    refused = tuple(answer.refused)
    looked = name != TABLE_COUNTERPART or not label.startswith("embedded_image_ocr")
    allowed: tuple[str, ...] = () if looked else (NO_PICTURE,)
    fields = {
        "file": name,
        "channel": label,
        "found": ",".join(sorted(answer.found)) or "clean",
        "refused": len(refused),
        "looked": looked,
    }
    problems: list[str] = []
    if answer.label != label:
        problems.append(f"the channel at this place of the entry is {answer.label} and not {label}")
    if sorted(answer.found):
        problems.append(f"{label} finds {sorted(answer.found)} in the counterpart {name}")
    if refused != allowed:
        problems.append(f"{label} refused on {name}: {'; '.join(refused) or 'nothing, although it has no picture'}")
    return fields, problems


def counter_ids() -> list[str]:
    return [f"{name.removesuffix('.pdf')}-{index + 1}of4-{label}" for name, index, label in COUNTER_CLAIMS]


@pytest.mark.container
@pytest.mark.parametrize(("name", "index", "label"), COUNTER_CLAIMS, ids=counter_ids())
def test_l_04_mrc_no_channel_of_the_class_finds_anything_in_a_counterpart(
    name: str, index: int, label: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both counterparts, channel by channel: the one of this build and the one of the class table."""
    result = probe_of(run_file(name))
    if len(result.channels) <= index:
        pytest.fail(f"{name}: the entry got no verdict at all ({'; '.join(result.refused)})")
    fields, problems = counter_problems(result.channels[index], (name, index, label))
    key = f"l_04_zoo_mrc_counter_{name.removesuffix('.pdf')}_{label.replace('@', '_')}"
    line = measure_line(GAP, {"key": key, **fields})
    _say(capsys, line)
    record_measurement(key, fields)

    assert problems == [], line


def control_problems(
    module: ModuleType,
    blob: bytes,
    texts: Mapping[str, str],
    readings: Mapping[tuple[str, int], Read],
    words: Mapping[str, str],
) -> tuple[dict[str, Any], list[str]]:
    """The counterpart of this build: its pictures are read like those of the class, and no canary is in it."""
    seen = {f"{role}_{dpi}": len(read.text) for (role, dpi), read in sorted(readings.items())}
    raw = "canary" in module.CHANNELS["pdf_raw_stream"]({"kind": "pdf_raw_stream"}, blob, {"canary": CANARY}).where
    in_text = sorted(name for name, text in texts.items() if CANARY in text)
    in_pictures = sorted(f"{role}@{dpi}" for (role, dpi), read in readings.items() if CANARY in read.text)
    fields = {**seen, "pixels": ",".join(sorted({read.pixels for read in readings.values()})), "canary_raw": raw}
    problems: list[str] = []
    problems.extend(
        f"the reading of the page picture at {dpi} carries no word of the file number line"
        for dpi in RESOLUTIONS
        if words["file_number"] not in readings[("page", dpi)].text
    )
    problems.extend(
        f"the reading of the note picture at {dpi} carries no word of its line"
        for dpi in RESOLUTIONS
        if words["neutral"] not in readings[("detail", dpi)].text
    )
    if raw or in_text or in_pictures:
        problems.append(f"the counterpart carries the canary: raw {raw}, text {in_text}, pictures {in_pictures}")
    return fields, problems


@pytest.mark.container
def test_l_04_mrc_the_counterpart_of_this_build_is_read_and_carries_no_canary(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A counter check on pictures nothing is read from would pass on any file, so the control is read too."""
    module = in_the_image()
    path = run_file(MRC_FILES[2])
    fields, problems = control_problems(
        module, path.read_bytes(), reader_texts(path), picture_readings(path), words_of(builder())
    )
    line = measure_line(GAP, {"key": "l_04_zoo_mrc_control", **fields})
    _say(capsys, line)
    record_measurement("l_04_zoo_mrc_control", fields)

    assert problems == [], line


def report_problems(content: Mapping[str, Any], root: Path, mrc: ModuleType) -> tuple[dict[str, Any], list[str]]:
    """The report of the builder against the files of the run and against what a whole build writes down."""
    entries: Mapping[str, Any] = content.get("entries", {})
    tools: Mapping[str, Any] = content.get("tools", {})
    pictures: Mapping[str, Any] = content.get("pictures", {})
    written = len(content.get("readings", []))
    problems: list[str] = []
    if sorted(entries) != sorted([mrc.KEY, mrc.OCR_FILE]):
        problems.append(f"the report carries the entries {sorted(entries)}")
    for key, record in sorted(entries.items()):
        path = root / str(record.get("file"))
        if not path.is_file():
            problems.append(f"{key}: the file the report names is not there")
        elif path.stat().st_size != record.get("bytes"):
            problems.append(f"{key}: the file has another size than the report says")
        if record.get("result") != "ok":
            problems.append(f"{key}: the result is {record.get('result')}")
        if record.get("counter_check", []) != []:
            problems.append(f"{key}: the counter check found something")
    record = entries.get(mrc.KEY, {})
    counterparts = record.get("notes", {}).get("counterparts", [])
    if counterparts != [mrc.OWN_COUNTERPART, mrc.TABLE_COUNTERPART]:
        problems.append(f"the builder probed the counterparts {counterparts} and not both")
    alone = sorted(name for name, slots in record.get("channels", {}).items() if slots)
    if alone != sorted(label for _, _, label in COUNTER_CLAIMS[:4]):
        problems.append(f"the channels that found a slot on their own are {alone}")
    if written != len(READINGS):
        problems.append(f"the report carries {written} readings")
    problems.extend(
        f"the run did not write down its {name}" for name in ("soffice", TESSERACT) if tools.get(name, DASH) == DASH
    )
    fields = {
        "entries": len(entries),
        "readings": written,
        "counterparts": ",".join(counterparts) or DASH,
        "page_pixels": pictures.get("page", {}).get("pixels", DASH),
        "detail_pixels": pictures.get("detail", {}).get("pixels", DASH),
        "note_glyph_pixels": pictures.get("page", {}).get("note_glyph_pixels", DASH),
        "detail_glyph_pixels": pictures.get("detail", {}).get("glyph_pixels", DASH),
        "soffice": tools.get("soffice", DASH),
        "tesseract": tools.get(TESSERACT, DASH),
        "ms": content.get("ms", 0),
    }
    return fields, problems


@pytest.mark.container
def test_l_04_mrc_the_report_of_the_run_agrees_with_the_files(capsys: pytest.CaptureFixture[str]) -> None:
    """What the builder says it built is in the zoo of this run, and both counterparts were probed.

    The second counterpart is the branch plan 04-14 could not run: files/neutral_pdf.pdf stands
    in the folder only when stage A was built into it, which is this run.
    """
    in_the_image()
    fields, problems = report_problems(run_report(), zoo_root(), builder())
    # The pictures in the finished file are the ones that went in: the export resampled nothing.
    drawn = picture_readings(run_file(MRC_FILES[0]))
    fields["file_page_pixels"] = drawn[("page", 300)].pixels
    fields["file_detail_pixels"] = drawn[("detail", 300)].pixels
    if (fields["file_page_pixels"], fields["file_detail_pixels"]) != (fields["page_pixels"], fields["detail_pixels"]):
        problems.append("the pictures of the finished file have another size than the ones the builder put in")
    line = measure_line(GAP, {"key": "l_04_zoo_mrc_report", **fields})
    _say(capsys, line)
    record_measurement("l_04_zoo_mrc_report", fields)

    assert problems == [], line


@pytest.mark.container
def test_l_04_mrc_has_a_case_for_every_reading_and_every_channel_in_this_run() -> None:
    """The lists of cases are constants, so this case holds them against the builder and the table of the mount.

    A list that lost a case is silent, and an empty one is a single skip and exit 0
    (pytest: "got empty parameter set"). The pattern of
    test_the_stage_a_half_of_the_audit_has_a_case_for_every_channel_in_this_run.
    """
    module = in_the_image()
    mrc = builder()
    entry = classes()[MRC_KEY]
    labels = [module.channel_label(channel) for channel in entry["proof"]]
    expected = sorted(
        (role, dpi, slot, exact)
        for (role, slot), exact in mrc.EXPECTED.items()
        for dpi in (mrc.DPI_PAGE, mrc.DPI_DETAIL)
    )
    readers = ("pdf_raw_stream", *TEXT_READERS)

    assert sorted(READINGS) == expected
    assert len(READINGS) == 8
    assert (mrc.DPI_PAGE, mrc.DPI_DETAIL) == RESOLUTIONS
    assert sorted(entry["markers"]) == sorted(SLOTS)
    assert module.OCR_LANGUAGES == LANGUAGES
    assert module.TESSERACT == TESSERACT
    # Every reader of bytes and of text is asked for every slot, the engine for the one of the text layer.
    assert sorted(CHANNEL_CLAIMS[:9]) == sorted(
        (reader, slot, slot == "invisible_text") for reader in readers for slot in SLOTS
    )
    assert CHANNEL_CLAIMS[9:] == tuple((f"ocr@{dpi}", "invisible_text", False) for dpi in RESOLUTIONS)
    assert sorted(LAYER_CLAIMS) == sorted(
        (reader, what, what in ("file_number_word", "image_only"))
        for reader in TEXT_READERS
        for what in layer_needles(mrc, entry["markers"])
    )
    assert list(COUNTER_CLAIMS) == [
        (name, index, label)
        for name in (f"{mrc.OWN_COUNTERPART}.pdf", f"{mrc.TABLE_COUNTERPART}.pdf")
        for index, label in enumerate(labels)
    ]
    assert (len(CHANNEL_CLAIMS), len(LAYER_CLAIMS), len(COUNTER_CLAIMS)) == (11, 8, 8)
