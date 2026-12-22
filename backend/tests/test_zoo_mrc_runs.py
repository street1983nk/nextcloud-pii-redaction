"""The container cases of the MRC substitute cannot fall silent, and each of them can turn red.

tests/test_container_zoo_mrc.py measures the class Z09 in the container at the file the run
built. Those cases run nowhere else, so a fault in them would be seen for the first time in
a run of sandbox.yml, and a case that skips itself there would be seen never. This module is
the watch over them, the pattern of tests/test_zoo_audit_runs.py, from three sides:

    the forged run        the container half in a pytest process of its own, with the
                          environment sandbox.yml sets: every case is selected, none is
                          skipped, and an empty zoo and an image without ci/ are each a
                          failure of every case with its name.
    the way of a case     nothing a case calls in its own module can skip: no PII_ZOO, no
                          file, no report, no engine and an engine that fails are each a
                          failure, never a skip.
    the verdict of a case each case on readings this module made up. The tools of the
                          container are not on every machine that runs this suite, so the
                          judgment is held on stand-ins for what they would read: green on
                          the readings of a sound build, and red on exactly the cases a
                          canary in the wrong layer belongs to, reading by reading.

What this module cannot show is what LibreOffice and tesseract of the image really write and
read; only the run of sandbox.yml measures that.
"""

import json
import os
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Final

import pytest

from tests import test_container_zoo_mrc as cases
from tests import test_zoo_class_proof as gate
from tests.conftest import BACKEND_ROOT, CI_ENV, skip_reason
from tests.test_zoo_audit_runs import image_layout, outcome, silent_ways
from tests.zoo_markers import classes

CASES: Final = Path(cases.__file__)
READING_CASE: Final = "test_l_04_mrc_every_reading_of_the_two_pictures_is_what_the_class_claims"
CHANNEL_CASE: Final = "test_l_04_mrc_every_reader_of_the_class_file_finds_its_layer_and_not_the_other"
LAYER_CASE: Final = "test_l_04_mrc_the_text_layer_of_the_second_file_carries_the_file_number_and_not_the_note"
COUNTER_CASE: Final = "test_l_04_mrc_no_channel_of_the_class_finds_anything_in_a_counterpart"
CONTROL_CASE: Final = "test_l_04_mrc_the_counterpart_of_this_build_is_read_and_carries_no_canary"
REPORT_CASE: Final = "test_l_04_mrc_the_report_of_the_run_agrees_with_the_files"
COUNT_CASE: Final = "test_l_04_mrc_has_a_case_for_every_reading_and_every_channel_in_this_run"
CONTAINER_CASES: Final = (
    READING_CASE,
    CHANNEL_CASE,
    LAYER_CASE,
    COUNTER_CASE,
    CONTROL_CASE,
    REPORT_CASE,
    COUNT_CASE,
)
# 8 readings, 11 readers, 8 of the text layer, 8 counter checks, and the three single cases.
SELECTED: Final = 38
RUN_TIMEOUT_S: Final = 300.0
NO_FILE: Final = "the zoo of this run carries no such file"
NO_REPORT: Final = "is not in the zoo of this run"
NO_CI: Final = "is not in this image"


def markers() -> dict[str, str]:
    """The three markers of the class, read when a test runs and named by their slot only."""
    return dict(classes()[cases.MRC_KEY]["markers"])


# -- the forged run ------------------------------------------------------------------------------------


def forged_zoo(root: Path, *, with_files: bool) -> Path:
    """A zoo of a run that never was: the folder, and on demand files and a report that prove nothing."""
    zoo = root / "zoo"
    (zoo / "files").mkdir(parents=True)
    if with_files:
        for name in (*cases.MRC_FILES, cases.TABLE_COUNTERPART):
            (zoo / "files" / name).write_bytes(b"no file of any tool")
        (zoo / cases.MRC_REPORT).write_text("{}", encoding="utf-8")
    return zoo


def forged_run(app: Path, zoo: Path, storage: Path) -> tuple[int, dict[str, str], dict[str, str]]:
    """The MRC cases as sandbox.yml runs them, in a process of its own: exit code, outcome and reason by case.

    The outcomes are read from the short summary and not from the progress lines: a case that
    prints its measurement line breaks its progress line in two. A skipped case has no name
    in the summary, so it is counted under SKIPPED, where every test of this module looks.
    """
    env = {name: value for name, value in os.environ.items() if name not in (CI_ENV, gate.ZOO_ENV)}
    # APP_PERSISTENT_STORAGE and COLUMNS: see forged_run in tests/test_zoo_audit_runs.py.
    env.update(
        {"PII_IN_CONTAINER": "1", gate.ZOO_ENV: str(zoo), "APP_PERSISTENT_STORAGE": str(storage), "COLUMNS": "400"}
    )
    done = subprocess.run(  # noqa: S603 - this interpreter with fixed arguments
        [
            sys.executable,
            "-m",
            "pytest",
            "-v",
            "-rA",
            "--tb=no",
            "-p",
            "no:cacheprovider",
            "-m",
            "container",
            str(app / "tests" / "test_container_zoo_mrc.py"),
        ],
        cwd=app,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=RUN_TIMEOUT_S,
    )
    outcomes: dict[str, str] = {}
    reasons: dict[str, str] = {}
    for line in done.stdout.splitlines():
        word, _, rest = line.partition(" ")
        if word in ("PASSED", "FAILED", "ERROR", "XFAIL", "XPASS") and "::" in rest:
            case, _, why = rest.partition(" - ")
            outcomes[case.partition("::")[2]] = word
            reasons[case.partition("::")[2]] = why
        elif word == "SKIPPED":
            outcomes[f"skipped {len(outcomes)}"] = word
    assert outcomes, done.stdout[-3000:] + done.stderr[-2000:]
    return done.returncode, outcomes, reasons


def test_a_container_run_with_an_empty_zoo_fails_every_case_that_reads_a_file_and_skips_none(tmp_path: Path) -> None:
    """The selection and the marker hook together, on the real tree: 38 selected, 37 red, each for what is missing.

    The one case that passes holds the lists of cases against the builder and reads no file of the run.
    """
    code, outcomes, reasons = forged_run(BACKEND_ROOT, forged_zoo(tmp_path, with_files=False), tmp_path / "storage")
    red = sorted(name for name, word in outcomes.items() if word == "FAILED")

    assert code == 1
    assert len(outcomes) == SELECTED
    assert Counter(outcomes.values()) == {"FAILED": SELECTED - 1, "PASSED": 1}
    assert [name for name, word in outcomes.items() if word == "PASSED"] == [COUNT_CASE]
    assert [
        name for name in red if NO_FILE not in reasons.get(name, "") and NO_REPORT not in reasons.get(name, "")
    ] == []
    # Both reasons occur: a file of the build and the report of the builder are two things.
    assert sum(NO_FILE in why for why in reasons.values()) == SELECTED - 2
    assert sum(NO_REPORT in why for why in reasons.values()) == 1


def test_a_container_run_without_ci_in_the_image_fails_every_case_and_skips_none(tmp_path: Path) -> None:
    """Without the mount there is no builder, no table and no channel module: 38 selected, 38 red, each says so.

    The files are there on purpose, so a missing file cannot be what makes this run red.
    """
    app = image_layout(tmp_path)
    assert not (tmp_path / "ci").exists()

    code, outcomes, reasons = forged_run(app, forged_zoo(tmp_path, with_files=True), tmp_path / "storage")

    assert code == 1
    assert len(outcomes) == SELECTED
    assert Counter(outcomes.values()) == {"FAILED": SELECTED}
    assert [name for name in sorted(outcomes) if NO_CI not in reasons.get(name, "")] == []


def test_the_selection_is_what_the_lists_of_cases_add_up_to() -> None:
    lists = (cases.READINGS, cases.CHANNEL_CLAIMS, cases.LAYER_CLAIMS, cases.COUNTER_CLAIMS)

    assert sum(len(one) for one in lists) + 3 == SELECTED
    assert [len(one) for one in lists] == [8, 11, 8, 8]
    # No case stands twice in a list: a doubled one would count and judge nothing new.
    assert [len(set(one)) for one in lists] == [8, 11, 8, 8]


# -- the way of a case -----------------------------------------------------------------------------------


def test_every_container_case_carries_the_marker_and_nothing_on_its_way_can_skip() -> None:
    source = CASES.read_text(encoding="utf-8")
    marks = {
        name: frozenset(mark.name for mark in getattr(getattr(cases, name), "pytestmark", []))
        for name in CONTAINER_CASES
    }
    named = sorted(name for name in dir(cases) if name.startswith("test_l_04_mrc_"))
    softened = source.replace('pytest.fail(f"{name}: the zoo of this run', 'pytest.skip(f"{name}: the zoo of this run')

    assert named == sorted(CONTAINER_CASES)
    assert [name for name, found in marks.items() if "container" not in found] == []
    assert [skip_reason(found, "linux", {"PII_IN_CONTAINER": "1"}) for found in marks.values()] == [None] * 7
    assert [skip_reason(found, "linux", {}) for found in marks.values()] == ["container only"] * 7
    assert {name: silent_ways(source, name) for name in CONTAINER_CASES} == {name: [] for name in CONTAINER_CASES}
    # Positive control on the real file: one fail turned into a skip is found on the way of the cases that read a file.
    assert softened != source
    assert silent_ways(softened, READING_CASE) == ["run_file: skip"]
    assert silent_ways(softened, COUNT_CASE) == []


def test_a_run_without_a_zoo_a_file_or_a_report_is_a_failure_and_never_a_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "files").mkdir()

    monkeypatch.delenv(gate.ZOO_ENV, raising=False)
    unnamed = [outcome(cases.zoo_root), outcome(lambda: cases.run_file(cases.MRC_FILES[0])), outcome(cases.run_report)]
    monkeypatch.setenv(gate.ZOO_ENV, str(tmp_path))
    missing = {name: outcome(lambda name=name: cases.run_file(name)) for name in cases.MRC_FILES}
    no_report = outcome(cases.run_report)
    for name in cases.MRC_FILES:
        (tmp_path / "files" / name).write_bytes(b"there")
    (tmp_path / cases.MRC_REPORT).write_text('{"entries": {}}', encoding="utf-8")
    there = {name: cases.run_file(name) for name in cases.MRC_FILES}

    assert unnamed == ["failed", "failed", "failed"]
    assert missing == dict.fromkeys(cases.MRC_FILES, "failed")
    assert no_report == "failed"
    # Positive control: with the files in place the same calls answer.
    assert there == {name: tmp_path / "files" / name for name in cases.MRC_FILES}
    assert cases.run_report() == {"entries": {}}


def test_a_run_without_the_engine_or_with_an_engine_that_fails_is_a_failure_and_never_a_skip(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No tesseract on the search path, and a program in its place that ends with an error."""
    picture = cases.Picture("object 4", 2, 1, "pgm", b"P5\n2 1\n255\n\x00\xff")

    monkeypatch.setattr(cases.shutil, "which", lambda name: None)
    absent = outcome(lambda: cases.read_picture(picture, 300))
    # This interpreter in the place of the engine: it takes the picture for a script and ends with an error.
    monkeypatch.setattr(cases.shutil, "which", lambda name: sys.executable)
    failing = outcome(lambda: cases.read_picture(picture, 300))

    assert absent == "failed"
    assert failing == "failed"


def test_a_file_without_the_two_pictures_of_the_class_is_a_failure(tmp_path: Path) -> None:
    """pypdf pulls the pictures out of a file this repository made by hand, and the shape rule names what it got."""
    one = cases.pictures_of(gate.image_pdf("VERMERK"))
    none = cases.pictures_of(gate.plain_pdf("Vermerk ohne Bild"))
    upright = cases.Picture("object 4", 364, 512, "ppm", b"")
    square = cases.Picture("object 5", 484, 484, "ppm", b"")

    assert [(picture.kind, picture.data[:2]) for picture in one] == [("pgm", b"P5")]
    assert len(one[0].data) == len(b"P5\n%d %d\n255\n" % (one[0].width, one[0].height)) + one[0].width * one[0].height
    assert none == []
    assert outcome(lambda: cases.by_shape(one)) == "failed"
    assert outcome(lambda: cases.by_shape(none)) == "failed"
    assert outcome(lambda: cases.by_shape([upright, upright])) == "failed"
    assert outcome(lambda: cases.by_shape([square, square])) == "failed"
    assert outcome(lambda: cases.by_shape([upright, square, square])) == "failed"
    # Positive control: one upright and one square picture are told apart, in either order.
    assert cases.by_shape([square, upright]) == {"page": upright, "detail": square}
    assert cases.by_shape([upright, square]) == {"page": upright, "detail": square}


# -- the verdict of a case, on readings made up here -------------------------------------------------------

WORDS: Final = {"note": "Randvermerk", "file_number": "Aktenzeichen", "neutral": "Sachbearbeitung"}
Texts = dict[tuple[str, int], str]


def sound_texts() -> Texts:
    """What the engine reads from the two pictures of a sound build, at both resolutions."""
    values = markers()
    page = f"Vermerk der Bauaufsicht\nAktenzeichen {values['image_only']}\n"
    detail = f"Randvermerk der Sachbearbeitung:\n{values['image_unread']}\n"
    return {("page", 300): page, ("page", 600): page, ("detail", 300): detail, ("detail", 600): detail}


def readings_of(texts: Texts) -> dict[tuple[str, int], Any]:
    places = {"page": ("object 4", "364x512"), "detail": ("object 5", "484x484")}
    return {key: cases.Read(*places[key[0]], text) for key, text in texts.items()}


def sound_report() -> dict[str, Any]:
    """The readings the builder writes down for a sound build, in the shape of zoo-build-mrc.json."""
    places = {"page": "object 4", "detail": "object 5"}
    return {
        "readings": [
            {"picture": places[role], "role": role, "dpi": dpi, "slot": slot, "exact": exact}
            for role, dpi, slot, exact in cases.READINGS
        ]
    }


def red_readings(texts: Texts, report: dict[str, Any]) -> list[str]:
    """The names of the eight cases that find something wrong with these readings and this report."""
    values = markers()
    return [
        name
        for name, case in zip(cases.reading_ids(), cases.READINGS, strict=True)
        if cases.reading_problems(readings_of(texts), report, WORDS, case, values[case[2]])[1]
    ]


def test_the_eight_readings_are_green_on_a_sound_build_and_each_turns_red_on_its_own_reading() -> None:
    """A canary in the wrong layer turns red exactly the cases of the picture and the resolution it was read at."""
    values = markers()
    sound = sound_texts()

    def with_text(key: tuple[str, int], change: Callable[[str], str]) -> Texts:
        return {**sound, key: change(sound[key])}

    note_readable = with_text(
        ("page", 300), lambda text: text + f"Randvermerk der Sachbearbeitung: {values['image_unread']}\n"
    )
    note_value_only = with_text(("page", 600), lambda text: text + values["image_unread"])
    number_lost = with_text(("page", 300), lambda text: text.replace(values["image_only"], "unlesbar"))
    blank_page = with_text(("page", 600), lambda text: "")
    number_in_note = with_text(("detail", 600), lambda text: text + values["image_only"])
    note_lost = with_text(("detail", 300), lambda text: text.replace(values["image_unread"], "unlesbar"))
    word_lost = with_text(("detail", 600), lambda text: text.replace("Randvermerk", "Rand"))

    assert red_readings(sound, sound_report()) == []
    # The marginal note is read in the page picture: both cases of that reading, the second for the word of the note.
    assert red_readings(note_readable, sound_report()) == ["page-300-image_only-exact", "page-300-image_unread-none"]
    assert red_readings(note_value_only, sound_report()) == ["page-600-image_unread-none"]
    assert red_readings(number_lost, sound_report()) == ["page-300-image_only-exact"]
    # A picture nothing is read from: the absence of the note is no proof without the file number beside it.
    assert red_readings(blank_page, sound_report()) == ["page-600-image_only-exact", "page-600-image_unread-none"]
    assert red_readings(number_in_note, sound_report()) == ["detail-600-image_only-none"]
    assert red_readings(note_lost, sound_report()) == ["detail-300-image_unread-exact"]
    assert red_readings(word_lost, sound_report()) == ["detail-600-image_only-none", "detail-600-image_unread-exact"]


def test_a_reading_the_builder_wrote_down_otherwise_or_not_at_all_is_red() -> None:
    """The second measurement and the one of the builder have to agree, picture by picture."""
    swapped = sound_report()
    for one in swapped["readings"]:
        one["role"] = {"page": "detail", "detail": "page"}[one["role"]]
    other = sound_report()
    other["readings"][0]["exact"] = False
    thinner = {"readings": sound_report()["readings"][1:]}

    assert len(red_readings(sound_texts(), swapped)) == 8
    assert red_readings(sound_texts(), other) == ["page-300-image_only-exact"]
    assert red_readings(sound_texts(), thinner) == ["page-300-image_only-exact"]
    assert len(red_readings(sound_texts(), {})) == 8


def test_a_reading_is_held_against_the_class_and_not_against_what_the_builder_wrote_down() -> None:
    """A builder that wrote down the same wrong reading is no excuse: the claim of the class decides.

    The cases above change a reading and keep the report of a sound build, so the two disagree
    and the case is red for that alone. A judgment that only compared the two would pass a run
    in which both say the same wrong thing; the mutation that took the comparison with the
    class away survived until this case stood here (22.12.2026).
    """
    values = markers()
    sound = sound_texts()

    def agreeing(case: tuple[str, int, str], exact: bool) -> dict[str, Any]:
        report = sound_report()
        for one in report["readings"]:
            if (one["role"], one["dpi"], one["slot"]) == case:
                one["exact"] = exact
        return report

    note_read = {**sound, ("page", 600): sound[("page", 600)] + values["image_unread"]}
    number_lost = {**sound, ("page", 300): sound[("page", 300)].replace(values["image_only"], "unlesbar")}
    note_lost = {**sound, ("detail", 600): "Randvermerk der Sachbearbeitung: unlesbar\n"}
    number_in_note = {**sound, ("detail", 300): sound[("detail", 300)] + values["image_only"]}

    assert red_readings(note_read, agreeing(("page", 600, "image_unread"), True)) == ["page-600-image_unread-none"]
    assert red_readings(number_lost, agreeing(("page", 300, "image_only"), False)) == ["page-300-image_only-exact"]
    assert red_readings(note_lost, agreeing(("detail", 600, "image_unread"), False)) == [
        "detail-600-image_unread-exact"
    ]
    assert red_readings(number_in_note, agreeing(("detail", 300, "image_only"), True)) == ["detail-300-image_only-none"]
    # Positive control: the forged reports are sound ones for everything they were not changed in.
    assert red_readings(sound, agreeing(("page", 600, "image_unread"), False)) == []


def sound_blob() -> bytes:
    """Bytes that carry the canary of the text layer where a raw search finds it, and no picture canary."""
    return b"%PDF-1.7\n1 0 obj\n<< /Author (" + markers()["invisible_text"].encode() + b") >>\nendobj\n"


def sound_page_texts() -> dict[str, str]:
    text = f"Unsichtbarer Vermerk {markers()['invisible_text']} dieses Vorgangs."
    return {"pypdf": text, "pdfminer": text}


def red_channels(blob: bytes, texts: dict[str, str], pictures: Texts) -> list[str]:
    values = markers()
    return [
        name
        for name, case in zip(cases.claim_ids(cases.CHANNEL_CLAIMS), cases.CHANNEL_CLAIMS, strict=True)
        if cases.channel_problems(gate.proof(), blob, texts, readings_of(pictures), values, case)[1]
    ]


def test_the_readers_are_green_on_a_sound_build_and_each_turns_red_on_a_canary_in_its_layer() -> None:
    values = markers()
    blob, texts, pictures = sound_blob(), sound_page_texts(), sound_texts()
    raw_picture_canary = blob + b"2 0 obj\n(" + values["image_only"].encode() + b")\nendobj\n"
    raw_nothing = b"%PDF-1.7\n1 0 obj\n<< /Author (niemand) >>\nendobj\n"
    text_picture_canary = {**texts, "pypdf": texts["pypdf"] + f" Randvermerk {values['image_unread']}"}
    text_nothing = {**texts, "pdfminer": "Unsichtbarer Vermerk dieses Vorgangs."}
    pixels_text_canary = {**pictures, ("page", 600): pictures[("page", 600)] + values["invisible_text"]}
    pixels_nothing = {**pictures, ("detail", 300): ""}

    assert red_channels(blob, texts, pictures) == []
    assert red_channels(raw_picture_canary, texts, pictures) == ["pdf_raw_stream-image_only-absent"]
    # A reader that finds nothing at all: its own slot is red, and so is every absence it was asked for.
    assert red_channels(raw_nothing, texts, pictures) == [
        "pdf_raw_stream-invisible_text-found",
        "pdf_raw_stream-image_only-absent",
        "pdf_raw_stream-image_unread-absent",
    ]
    # The two picture canaries lie two edits apart, so the unsharp match reports one for the other (limit 7 of
    # the recipe): a picture canary in the text of one extractor turns both of its absences red.
    assert red_channels(blob, text_picture_canary, pictures) == ["pypdf-image_only-absent", "pypdf-image_unread-absent"]
    assert red_channels(blob, text_nothing, pictures) == [
        "pdfminer-invisible_text-found",
        "pdfminer-image_only-absent",
        "pdfminer-image_unread-absent",
    ]
    assert red_channels(blob, texts, pixels_text_canary) == ["ocr@600-invisible_text-absent"]
    # The engine read nothing from one picture at 300: its silence about the text layer says nothing there.
    assert red_channels(blob, texts, pixels_nothing) == ["ocr@300-invisible_text-absent"]


def test_a_reader_that_gave_no_verdict_is_red_whatever_it_found() -> None:
    """A refusal of the raw search (a file it could not decrypt) is no finding and no absence."""
    values = markers()

    def reader(refused: list[str]) -> Any:
        finding = SimpleNamespace(where={"invisible_text": "pdf_raw_stream:raw"}, refused=refused)
        return SimpleNamespace(CHANNELS={"pdf_raw_stream": lambda spec, blob, wanted: finding})

    def problems(module: Any) -> list[int]:
        return [len(cases.channel_problems(module, b"", {}, {}, values, case)[1]) for case in cases.CHANNEL_CLAIMS[:3]]

    assert problems(reader([])) == [0, 0, 0]
    assert problems(reader(["decryption with an empty user password failed"])) == [1, 1, 1]


def red_layer(texts: dict[str, str]) -> list[str]:
    needles = cases.layer_needles(cases.builder(), markers())
    return [
        name
        for name, case in zip(cases.claim_ids(cases.LAYER_CLAIMS), cases.LAYER_CLAIMS, strict=True)
        if cases.layer_problems(texts, needles, case)[1]
    ]


def test_the_text_layer_is_green_when_it_is_incomplete_and_red_when_it_is_complete_or_empty() -> None:
    values = markers()
    layer = f"Vermerk der Bauaufsicht\nAktenzeichen {values['image_only']}\n"
    sound = {"pypdf": layer, "pdfminer": layer}
    complete = {**sound, "pypdf": layer + f"Randvermerk der Sachbearbeitung: {values['image_unread']}\n"}
    empty = {**sound, "pdfminer": ""}
    misread = {**sound, "pdfminer": layer + "Randvermerk der Sachbearbeitung: unlesbar\n"}

    assert red_layer(sound) == []
    assert red_layer(complete) == ["pypdf-image_unread-absent", "pypdf-note_word-absent"]
    assert red_layer(empty) == ["pdfminer-file_number_word-found", "pdfminer-image_only-found"]
    # A line that was seen and misread is another fault than a line that is too small, and it has its own case.
    assert red_layer(misread) == ["pdfminer-note_word-absent"]


def answer(label: str, found: tuple[str, ...] = (), refused: tuple[str, ...] = ()) -> SimpleNamespace:
    return SimpleNamespace(label=label, found=frozenset(found), refused=refused)


def test_a_counter_check_is_red_on_a_hit_on_a_refusal_and_on_another_channel() -> None:
    own = ("mrc_neutral.pdf", 0, "embedded_image_ocr@300")
    table_picture = ("neutral_pdf.pdf", 1, "embedded_image_ocr@600")
    table_text = ("neutral_pdf.pdf", 3, "pdf_text_two")

    def problems(case: tuple[str, int, str], given: SimpleNamespace) -> int:
        return len(cases.counter_problems(given, case)[1])

    assert problems(own, answer(own[2])) == 0
    assert problems(own, answer(own[2], found=("image_only",))) == 1
    # The counterpart of this build has pictures: a channel that could not read them proved nothing.
    assert problems(own, answer(own[2], refused=("tesseract read nothing from object 4",))) == 1
    assert problems(own, answer(own[2], refused=(cases.NO_PICTURE,))) == 1
    assert problems(own, answer("pdf_raw_stream")) == 1
    # The counterpart of the class table has none: the picture channel says so, and only that.
    assert problems(table_picture, answer(table_picture[2], refused=(cases.NO_PICTURE,))) == 0
    assert problems(table_picture, answer(table_picture[2])) == 1
    assert problems(table_picture, answer(table_picture[2], refused=("tesseract is not available",))) == 1
    assert problems(table_text, answer(table_text[2])) == 0
    assert problems(table_text, answer(table_text[2], refused=(cases.NO_PICTURE,))) == 1
    assert problems(table_text, answer(table_text[2], found=("invisible_text",))) == 1


def test_the_control_is_red_when_nothing_is_read_from_the_counterpart_or_a_canary_is_in_it() -> None:
    page = "Vermerk der Bauaufsicht\nAktenzeichen ohne Kennzeichnung\n"
    detail = "Ohne besonderen Vermerk der\nSachbearbeitung.\n"
    sound = {("page", 300): page, ("page", 600): page, ("detail", 300): detail, ("detail", 600): detail}
    texts = {"pypdf": "Sichtbarer Vermerk ohne Kennzeichnung.", "pdfminer": "Sichtbarer Vermerk ohne Kennzeichnung."}
    blob = b"%PDF-1.7\n1 0 obj\n<< /Producer (LibreOffice) >>\nendobj\n"

    def problems(given_blob: bytes, given_texts: dict[str, str], pictures: Texts) -> int:
        return len(cases.control_problems(gate.proof(), given_blob, given_texts, readings_of(pictures), WORDS)[1])

    assert problems(blob, texts, sound) == 0
    assert problems(blob, texts, {**sound, ("page", 600): ""}) == 1
    assert problems(blob, texts, {**sound, ("detail", 300): "", ("detail", 600): ""}) == 2
    assert problems(sound_blob(), texts, sound) == 1
    assert problems(blob, sound_page_texts(), sound) == 1
    assert problems(blob, texts, sound_texts()) == 1


def whole_report(root: Path) -> dict[str, Any]:
    """The report of a whole build and the two files it names, in a folder of this test."""
    mrc = cases.builder()
    (root / "files").mkdir(exist_ok=True)
    entries: dict[str, Any] = {}
    for key in (mrc.KEY, mrc.OCR_FILE):
        (root / "files" / f"{key}.pdf").write_bytes(b"a file of this test")
        entries[key] = {"file": f"files/{key}.pdf", "bytes": 19, "result": "ok"}
    entries[mrc.KEY].update(
        {
            "counter_check": [],
            "channels": {label: ["slot"] for _, _, label in cases.COUNTER_CLAIMS[:4]},
            "notes": {"counterparts": [mrc.OWN_COUNTERPART, mrc.TABLE_COUNTERPART]},
        }
    )
    return {
        "entries": entries,
        "tools": {"soffice": "LibreOffice_26.8.3.1", "tesseract": "tesseract_5.5.0"},
        "readings": sound_report()["readings"],
        "pictures": {"page": {"pixels": "364x512"}, "detail": {"pixels": "484x484"}},
        "ms": 1,
    }


def test_the_report_case_is_red_on_every_way_a_build_can_be_less_than_whole(tmp_path: Path) -> None:
    mrc = cases.builder()
    whole = whole_report(tmp_path)

    def changed(change: Callable[[dict[str, Any]], object]) -> list[str]:
        content = json.loads(json.dumps(whole))
        change(content)
        return cases.report_problems(content, tmp_path, mrc)[1]

    record = mrc.KEY
    assert cases.report_problems(whole, tmp_path, mrc)[1] == []
    # The branch plan 04-14 could not run: the counterpart of the class table was not probed.
    assert len(changed(lambda content: content["entries"][record]["notes"]["counterparts"].pop())) == 1
    assert len(changed(lambda content: content["entries"][record].update(bytes=20))) == 1
    assert len(changed(lambda content: content["entries"][record].update(file="files/gone.pdf"))) == 1
    assert len(changed(lambda content: content["entries"][record].update(result="refused"))) == 1
    assert len(changed(lambda content: content["entries"][record].update(counter_check=["image_only"]))) == 1
    assert len(changed(lambda content: content["entries"][record]["channels"].update(pdf_text_two=[]))) == 1
    assert len(changed(lambda content: content["entries"].pop(mrc.OCR_FILE))) == 1
    assert len(changed(lambda content: content["readings"].pop())) == 1
    assert len(changed(lambda content: content["tools"].update(soffice="-"))) == 1
    assert len(changed(lambda content: content["tools"].pop("tesseract"))) == 1
    assert len(cases.report_problems({}, tmp_path, mrc)[1]) == 6


def test_the_count_case_is_red_on_a_list_that_lost_a_case(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """An empty list is one skip and exit 0 for pytest, so the case that holds the lists has to see it."""
    count = getattr(cases, COUNT_CASE)
    lists = ("READINGS", "CHANNEL_CLAIMS", "LAYER_CLAIMS", "COUNTER_CLAIMS")
    thinner: dict[str, str] = {}
    empty: dict[str, str] = {}

    whole = outcome(count)
    for name in lists:
        with monkeypatch.context() as patch:
            patch.setattr(cases, name, getattr(cases, name)[:-1])
            thinner[name] = outcome(count)
        with monkeypatch.context() as patch:
            patch.setattr(cases, name, ())
            empty[name] = outcome(count)
    with monkeypatch.context() as patch:
        patch.setattr(cases, "LANGUAGES", "eng")
        other_language = outcome(count)
    with monkeypatch.context() as patch:
        patch.setattr(cases, "BUILDER", tmp_path / "build_mrc.py")
        no_builder = outcome(count)

    assert whole == "passed"
    assert thinner == dict.fromkeys(lists, "red")
    assert empty == dict.fromkeys(lists, "red")
    assert other_language == "red"
    assert no_builder == "failed"


# -- the cases themselves, on a run this module staged -----------------------------------------------------


def neutral_pictures() -> Texts:
    page = "Vermerk der Bauaufsicht\nAktenzeichen ohne Kennzeichnung\n"
    detail = "Ohne besonderen Vermerk der\nSachbearbeitung.\n"
    return {("page", 300): page, ("page", 600): page, ("detail", 300): detail, ("detail", 600): detail}


def sound_answers() -> dict[str, list[SimpleNamespace]]:
    """What the channels of the class answer on the two counterparts of a sound build."""
    labels = [label for _, _, label in cases.COUNTER_CLAIMS[:4]]
    return {
        cases.MRC_FILES[2]: [answer(label) for label in labels],
        cases.TABLE_COUNTERPART: [
            answer(label, refused=(cases.NO_PICTURE,) if label.startswith("embedded_image_ocr") else ())
            for label in labels
        ],
    }


class Stage:
    """A run without tools: the files are there, and what the tools would read from them is made up here."""

    def __init__(self, zoo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.pictures = sound_texts()
        self.texts = sound_page_texts()
        layer = f"Vermerk der Bauaufsicht\nAktenzeichen {markers()['image_only']}\n"
        self.layer = {"pypdf": layer, "pdfminer": layer}
        self.report = whole_report(zoo)
        self.answers = sound_answers()
        self.said: list[str] = []
        self.recorded: list[tuple[str, object]] = []
        (zoo / "files" / cases.MRC_FILES[0]).write_bytes(sound_blob())
        (zoo / "files" / cases.MRC_FILES[2]).write_bytes(b"%PDF-1.7\n")
        (zoo / "files" / cases.TABLE_COUNTERPART).write_bytes(b"%PDF-1.7\n")
        self.report["entries"][cases.MRC_KEY]["bytes"] = len(sound_blob())
        neutral = {
            "pypdf": "Sichtbarer Vermerk ohne Kennzeichnung.",
            "pdfminer": "Sichtbarer Vermerk ohne Kennzeichnung.",
        }
        monkeypatch.setenv(gate.ZOO_ENV, str(zoo))
        monkeypatch.setattr(
            cases,
            "picture_readings",
            lambda path: readings_of(neutral_pictures() if path.name == cases.MRC_FILES[2] else self.pictures),
        )
        monkeypatch.setattr(
            cases,
            "reader_texts",
            lambda path, readers=cases.TEXT_READERS: {
                reader: text
                for reader, text in {cases.MRC_FILES[0]: self.texts, cases.MRC_FILES[1]: self.layer}.get(
                    path.name, neutral
                ).items()
                if reader in readers
            },
        )
        monkeypatch.setattr(cases, "run_report", lambda: self.report)
        monkeypatch.setattr(
            cases, "probe_of", lambda path: SimpleNamespace(channels=self.answers[path.name], refused=())
        )
        monkeypatch.setattr(cases, "_say", lambda capsys, *lines: self.said.extend(lines))
        monkeypatch.setattr(cases, "record_measurement", lambda key, value: self.recorded.append((key, value)))

    def red(self, capsys: pytest.CaptureFixture[str]) -> list[str]:
        """Every container case with its parameters, called as pytest calls it; the ones that are not green."""
        runs: list[tuple[str, Callable[[], object]]] = []
        for name, case in zip(cases.reading_ids(), cases.READINGS, strict=True):
            runs.append((name, lambda case=case: getattr(cases, READING_CASE)(*case, capsys)))
        for name, case in zip(cases.claim_ids(cases.CHANNEL_CLAIMS), cases.CHANNEL_CLAIMS, strict=True):
            runs.append((name, lambda case=case: getattr(cases, CHANNEL_CASE)(*case, capsys)))
        for name, case in zip(cases.claim_ids(cases.LAYER_CLAIMS), cases.LAYER_CLAIMS, strict=True):
            runs.append((f"layer-{name}", lambda case=case: getattr(cases, LAYER_CASE)(*case, capsys)))
        for name, case in zip(cases.counter_ids(), cases.COUNTER_CLAIMS, strict=True):
            runs.append((name, lambda case=case: getattr(cases, COUNTER_CASE)(*case, capsys)))
        runs.append(("control", lambda: getattr(cases, CONTROL_CASE)(capsys)))
        runs.append(("report", lambda: getattr(cases, REPORT_CASE)(capsys)))
        runs.append(("count", getattr(cases, COUNT_CASE)))
        assert len(runs) == SELECTED
        return [f"{name}: {word}" for name, call in runs if (word := outcome(call)) != "passed"]


def test_the_cases_themselves_are_green_on_a_sound_run_and_red_on_a_canary_in_the_wrong_layer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The 38 cases as pytest calls them, on a staged run: what the helpers judge, the cases really assert.

    Each change below is one fault of one layer, and the list names exactly the cases that belong to it.
    """
    values = markers()
    stage = Stage(tmp_path, monkeypatch)
    sound = (dict(stage.pictures), dict(stage.texts), dict(stage.layer), dict(stage.answers))

    whole = stage.red(capsys)
    lines = len(stage.said)
    stage.pictures[("page", 300)] += values["image_unread"]
    note_in_page = stage.red(capsys)
    stage.pictures = dict(sound[0])
    stage.texts["pdfminer"] += f" {values['image_only']}"
    number_in_text = stage.red(capsys)
    stage.texts = dict(sound[1])
    stage.layer["pypdf"] += f"Randvermerk der Sachbearbeitung: {values['image_unread']}\n"
    layer_complete = stage.red(capsys)
    stage.layer = dict(sound[2])
    stage.answers[cases.MRC_FILES[2]][2] = answer("pdf_raw_stream", found=("invisible_text",))
    control_dirty = stage.red(capsys)
    stage.answers = sound_answers()
    stage.report["entries"][cases.MRC_KEY]["notes"]["counterparts"].pop()
    one_counterpart = stage.red(capsys)

    assert whole == []
    # Every case but the one that holds the lists says a line and writes a measurement down.
    assert lines == SELECTED - 1
    assert len({key for key, _ in stage.recorded}) == SELECTED - 1
    assert note_in_page == ["page-300-image_unread-none: red"]
    # The unsharp match takes one picture canary for the other (limit 7 of the recipe), so both absences turn.
    assert number_in_text == ["pdfminer-image_only-absent: red", "pdfminer-image_unread-absent: red"]
    assert layer_complete == ["layer-pypdf-image_unread-absent: red", "layer-pypdf-note_word-absent: red"]
    assert control_dirty == ["mrc_neutral-3of4-pdf_raw_stream: red"]
    assert one_counterpart == ["report: red"]
    # No line and no recorded value carries a value of the table (T-04-04).
    written = "\n".join(stage.said) + json.dumps(stage.recorded)
    assert [slot for slot, value in values.items() if value in written] == []
    assert "marker=" in written


def test_a_run_without_the_engine_still_judges_every_reader_of_bytes_and_of_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each reader for itself: the cases that need no picture are not decided by a missing engine.

    Until 22.12.2026 every reader case asked for the readings of the pictures first, so a run
    without tesseract was red in the raw search and in both text extractors as well, measured on
    a replay of the container run without the engine on the search path (23 red instead of 14).
    """
    stage = Stage(tmp_path, monkeypatch)

    def no_engine(path: Path) -> object:
        pytest.fail(f"tesseract is not on the search path of this run ({path.name})")

    monkeypatch.setattr(cases, "picture_readings", no_engine)

    red = stage.red(capsys)

    assert red == [
        *(f"{name}: failed" for name in cases.reading_ids()),
        "ocr@300-invisible_text-absent: failed",
        "ocr@600-invisible_text-absent: failed",
        "control: failed",
        "report: failed",
    ]


def test_no_assert_of_the_two_modules_can_print_a_marker() -> None:
    """Both modules handle the values of the table; no assert names one (T-04-04)."""
    assert gate.leaky_zoo_asserts(CASES.read_text(encoding="utf-8")) == []
    assert gate.leaky_zoo_asserts(Path(__file__).read_text(encoding="utf-8")) == []
