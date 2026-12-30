"""A language the picture engine cannot load is a refusal with its name, never a reading (quick 261223-ocl).

Tesseract ends with exit 0 as long as ONE language of "-l a+b" loads, and reads with
what is left. Measured on 23.12.2026 with tesseract 5.4.0 and read in the source of
5.5.0, the version of the image (src/ccmain/tessedit.cpp, init_tesseract: a language
that fails is a line "Failed loading language" on stderr and the loop goes on; only
when none loaded does the call return -1, and only then src/tesseract.cpp ends with
"Could not initialize tesseract." and EXIT_FAILURE). "--list-langs" names every file
*.traineddata it sees and ends with 0 whether the file loads or not: an empty and a
truncated file are both listed. So neither the exit code of the reading nor the list
says that a language is gone, and a channel that read with half its languages said
"read, nothing found" about a file it could not read.

This module holds the rule from four sides:

    the forged engine     tesseract on the process boundary, behaving exactly as
                          measured. The rule is asked of every way into the engine
                          (probe, the channel, ocr, the builder of the MRC class, the
                          scanner of the eval harness) and never of how the fix asks.
    the second reader     tests/test_container_zoo_mrc.py reads with a call of its
                          own, on purpose; it has to refuse as well.
    the inventory         every place in ci/, backend/src and backend/tests that hands
                          a language to the engine: one language (the exit code of the
                          engine is the check then) or a named reader of several.
    the real engine       in the container, on a copy of the language data of the image
                          with one language taken away: no model, the tool itself.

What this module cannot show outside the container is the real engine; the last two
cases run under -m container only and cannot skip there.
"""

import ast
import os
import shutil
import subprocess
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pytest

from tests import test_container_zoo_mrc as cases
from tests import test_zoo_class_proof as gate
from tests import test_zoo_positive_controls as controls
from tests.conftest import BACKEND_ROOT, CI_ROOT, ci_module
from tests.test_zoo_audit_runs import outcome, silent_ways
from tests.zoo_markers import classes, marker

THIS_FILE: Final = Path(__file__)
ENGINE: Final = "tesseract"
ENGINE_PATH: Final = "/opt/forged/tesseract"
# Above PID_MAX_LIMIT of Linux (2 ** 22): a group kill aimed at the forged process finds no one.
PID_NOBODY_HAS: Final = 2**22 + 7
# The languages of the picture channel, as a constant: the two container cases below are
# parametrised from it, and a container case must not be parametrised from a repository
# file (tests/test_collection_reads_no_files.py). Held against ci/zoo/proof.py below.
CHANNEL_LANGUAGES: Final = ("deu", "eng")
KEY: Final = "docx_cropped_image"
SLOT: Final = "cropped_margin"
PLAIN: Final = "VORSCHAU OHNE MARKER"
MRC_KEY: Final = "pdf_mrc_substitute"
TESSDATA_ENV: Final = "TESSDATA_PREFIX"
SUFFIX: Final = ".traineddata"


# -- the forged engine ---------------------------------------------------------------------------


@dataclass
class Engine:
    """Tesseract on the process boundary, as measured on 23.12.2026 and read in the source of 5.5.0.

    present    the languages --list-langs names: every file, whether it loads or not
    loadable   the languages that really load
    text       what a reading gives; the measured danger is that half an engine still reads
    """

    present: frozenset[str]
    loadable: frozenset[str]
    text: str
    calls: list[list[str]] = field(default_factory=list)

    def answer(self, argv: Sequence[str]) -> tuple[int, bytes, bytes]:
        """Exit code, stdout and stderr of one call."""
        self.calls.append(list(argv))
        if "--list-langs" in argv:
            listing = [f'List of available languages in "/forged/" ({len(self.present)}):', *sorted(self.present)]
            return 0, "\n".join(listing).encode() + b"\n", b""
        if "--version" in argv:
            return 0, b"tesseract 5.5.0\n", b""
        asked = argv[argv.index("-l") + 1].split("+") if "-l" in argv else ["eng"]
        lost = [language for language in asked if language not in self.loadable]
        said = "".join(
            f"Error opening data file /forged/{language}{SUFFIX}\nFailed loading language '{language}'\n"
            for language in lost
        )
        if len(lost) == len(asked):
            said += "Tesseract couldn't load any languages!\nCould not initialize tesseract.\n"
            return 1, b"", said.encode()
        return 0, self.text.encode(), said.encode()


class Process:
    """What subprocess.Popen hands back, as far as a caller of the engine uses it."""

    def __init__(self, engine: Engine, argv: Sequence[str], **kwargs: Any) -> None:
        if Path(str(argv[0])).name != ENGINE:
            msg = f"a program other than the engine was started: {Path(str(argv[0])).name}"
            raise AssertionError(msg)
        self.args = list(argv)
        self.pid = PID_NOBODY_HAS
        self.returncode, out, err = engine.answer([str(part) for part in argv])
        self._out = out if kwargs.get("stdout") == subprocess.PIPE else None
        self._err = err if kwargs.get("stderr") == subprocess.PIPE else None

    def __enter__(self) -> "Process":
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def communicate(self, input: object = None, timeout: float | None = None) -> tuple[bytes | None, bytes | None]:  # noqa: A002 - the name of subprocess.Popen.communicate
        del input, timeout
        return self._out, self._err

    def wait(self, timeout: float | None = None) -> int:
        del timeout
        return self.returncode

    def poll(self) -> int:
        return self.returncode

    def kill(self) -> None:
        return None


def forged(monkeypatch: pytest.MonkeyPatch, present: Sequence[str], loadable: Sequence[str], text: str) -> Engine:
    """The forged engine in the place of the real one, for every copy of ci/zoo/proof.py at once.

    The builders and the scanner each load a copy of the channel module for themselves, so
    the engine is replaced where all of them reach it: at subprocess.Popen and at
    shutil.which, and never at a name inside one copy.
    """
    engine = Engine(frozenset(present), frozenset(loadable), text)
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kwargs: Process(engine, argv, **kwargs))
    monkeypatch.setattr(shutil, "which", lambda name, *_rest, **_named: ENGINE_PATH if name == ENGINE else None)
    return engine


# (what --list-langs names, what really loads, the languages that are gone)
HALVES: Final = (
    pytest.param(("eng",), ("eng",), ("deu",), id="first-language-absent"),
    pytest.param(("deu",), ("deu",), ("eng",), id="second-language-absent"),
    pytest.param(("deu", "eng"), ("eng",), ("deu",), id="first-language-listed-but-unloadable"),
    pytest.param(("deu", "eng"), ("deu",), ("eng",), id="second-language-listed-but-unloadable"),
)
WHOLE: Final = ("deu", "eng")


def names_the_loss(reasons: Sequence[str], gone: Sequence[str]) -> list[str]:
    """The refusals that name the engine and every language that is gone, in fixed words."""
    return [
        reason
        for reason in reasons
        if ENGINE in reason and all(f"cannot load the language {language}" in reason for language in gone)
    ]


def test_the_forged_engine_reads_with_half_its_languages_and_says_so_on_stderr_only() -> None:
    """The model is the measurement: exit 0 and a reading while one language loads, exit 1 when none does."""
    half = Engine(frozenset({"eng"}), frozenset({"eng"}), "gelesen")
    broken = Engine(frozenset({"deu", "eng"}), frozenset({"eng"}), "gelesen")

    both = half.answer([ENGINE, "p.png", "stdout", "-l", "deu+eng", "--dpi", "300"])
    alone = half.answer([ENGINE, "p.png", "stdout", "-l", "deu"])
    other = half.answer([ENGINE, "p.png", "stdout", "-l", "eng"])
    listed = broken.answer([ENGINE, "--list-langs"])

    assert (both[0], both[1]) == (0, b"gelesen")
    assert b"Failed loading language 'deu'" in both[2]
    assert alone[0] == 1
    assert b"Could not initialize tesseract." in alone[2]
    assert other == (0, b"gelesen", b"")
    assert listed[0] == 0
    assert listed[1].splitlines()[1:] == [b"deu", b"eng"]


# -- every way into the engine -------------------------------------------------------------------


@pytest.mark.parametrize(("present", "loadable", "gone"), HALVES)
def test_probe_refuses_and_names_the_language_when_the_engine_cannot_load_it(
    monkeypatch: pytest.MonkeyPatch, present: tuple[str, ...], loadable: tuple[str, ...], gone: tuple[str, ...]
) -> None:
    """The engine reads the value with what is left, and the channel may not believe it."""
    forged(monkeypatch, present, loadable, marker(KEY, SLOT))

    result = gate.proof().probe(classes()[KEY], gate.image_docx(gate.png_of(PLAIN)))

    assert sorted(result.found) == []
    assert sorted(result.missing) == [SLOT]
    assert result.proved is False
    assert len(names_the_loss(result.refused, gone)) == 1, result.refused
    # The engine stands in the search path: a refusal that called it absent would name the wrong fault.
    assert [reason for reason in result.refused if "is not available" in reason] == []


@pytest.mark.parametrize(("present", "loadable", "gone"), HALVES)
def test_a_file_read_with_half_the_languages_is_never_reported_clean(
    monkeypatch: pytest.MonkeyPatch, present: tuple[str, ...], loadable: tuple[str, ...], gone: tuple[str, ...]
) -> None:
    """The other direction, the one that hides a leak: "read, nothing found" from half an engine."""
    forged(monkeypatch, present, loadable, "nichts von Belang")
    module = gate.proof()
    entry = classes()[KEY]
    channel = entry["proof"][0]

    finding = module.CHANNELS[channel["kind"]](channel, gate.image_docx(gate.png_of(PLAIN)), entry["markers"])

    assert finding.where == {}
    assert len(names_the_loss(finding.refused, gone)) == 1, finding.refused


@pytest.mark.parametrize(("present", "loadable", "gone"), HALVES)
def test_ocr_itself_gives_no_text_when_a_language_cannot_be_loaded(
    monkeypatch: pytest.MonkeyPatch, present: tuple[str, ...], loadable: tuple[str, ...], gone: tuple[str, ...]
) -> None:
    """The one function every reader of this repository goes through: no caller gets a text past it."""
    del gone
    forged(monkeypatch, present, loadable, "gelesen")
    module = gate.proof()
    picture = module.Image("word/media/image1.png", "png", gate.png_of(PLAIN))

    read = [module.ocr(picture, dpi) for dpi in (300, 600)]

    assert read == [None, None]


def test_with_every_language_loaded_the_engine_reads_and_nothing_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    """The positive control: the same calls on a whole engine give a verdict, so the refusal is no fixed red."""
    engine = forged(monkeypatch, WHOLE, WHOLE, marker(KEY, SLOT))
    module = gate.proof()
    picture = module.Image("word/media/image1.png", "png", gate.png_of(PLAIN))

    result = module.probe(classes()[KEY], gate.image_docx(gate.png_of(PLAIN)))
    read = module.ocr(picture, 300)

    assert sorted(result.found) == [SLOT]
    assert result.refused == ()
    assert result.proved is True
    assert read is not None
    # The reading itself asked for every language of the channel in one call.
    assert [call for call in engine.calls if "+".join(CHANNEL_LANGUAGES) in call] != []


@pytest.mark.parametrize(("present", "loadable", "gone"), HALVES)
def test_the_builder_of_the_mrc_class_refuses_and_names_the_language(
    monkeypatch: pytest.MonkeyPatch, present: tuple[str, ...], loadable: tuple[str, ...], gone: tuple[str, ...]
) -> None:
    """ci/zoo/build_mrc.py reads its pictures through ocr() of its own copy of the channel module."""
    forged(monkeypatch, present, loadable, "gelesen")
    module = ci_module("zoo/build_mrc")
    picture = module.channels().Image("object 4", "png", gate.png_of(PLAIN))

    with pytest.raises(module.Refused) as refusal:
        module.read_image(picture, 300)

    assert len(names_the_loss([str(refusal.value)], gone)) == 1, str(refusal.value)


def test_the_builder_of_the_mrc_class_reads_with_a_whole_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    forged(monkeypatch, WHOLE, WHOLE, "gelesen")
    module = ci_module("zoo/build_mrc")
    picture = module.channels().Image("object 4", "png", gate.png_of(PLAIN))

    assert module.read_image(picture, 300) == "gelesen"


@pytest.mark.parametrize(("present", "loadable", "gone"), HALVES)
def test_the_scanner_of_the_eval_harness_is_void_and_never_clean_on_half_an_engine(
    monkeypatch: pytest.MonkeyPatch, present: tuple[str, ...], loadable: tuple[str, ...], gone: tuple[str, ...]
) -> None:
    """ci/eval/e2_scan.py judges a redacted file: a value that stands as pixels only, read with half an engine."""
    forged(monkeypatch, present, loadable, "nichts von Belang")
    value = marker(MRC_KEY, "image_only")
    scanner = controls.e2()

    verdict = scanner.scan(
        gate.image_pdf(f"{gate.BITMAP_WORD}{value}"), [value], original=gate.plain_pdf(f"Vermerk {value}")
    )

    assert verdict.leaks is False
    assert verdict.valid is False
    assert verdict.word == "void"
    assert len(names_the_loss(verdict.refused, gone)) >= 1, verdict.refused


# -- the second reader ---------------------------------------------------------------------------


@pytest.mark.parametrize(("present", "loadable", "gone"), HALVES)
def test_the_reader_of_the_container_cases_fails_on_half_an_engine_and_never_reads(
    monkeypatch: pytest.MonkeyPatch, present: tuple[str, ...], loadable: tuple[str, ...], gone: tuple[str, ...]
) -> None:
    """tests/test_container_zoo_mrc.py calls the engine itself, so the rule has to stand there a second time."""
    del gone
    forged(monkeypatch, present, loadable, "gelesen")
    picture = cases.Picture("object 4", 2, 1, "pgm", b"P5\n2 1\n255\n\x00\xff")

    reached = [outcome(lambda dpi=dpi: cases.read_picture(picture, dpi)) for dpi in (300, 600)]

    assert reached == ["failed", "failed"]


def test_the_reader_of_the_container_cases_reads_with_a_whole_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    forged(monkeypatch, WHOLE, WHOLE, "gelesen")
    picture = cases.Picture("object 4", 2, 1, "pgm", b"P5\n2 1\n255\n\x00\xff")

    assert cases.read_picture(picture, 300) == "gelesen"
    assert silent_ways(Path(cases.__file__).read_text(encoding="utf-8"), "read_picture") == []


# -- the inventory -------------------------------------------------------------------------------

LANGUAGE_FLAG: Final = "-l"
# A call with one language: the engine itself ends with an error when that one is gone
# (tessedit.cpp, init_tesseract returns -1 when no language loaded), so its exit code is the check.
ONE: Final = "one"
# A reading with more than one language; only a reader that holds the rule of this module may do that.
SEVERAL: Final = "several"
# Every place that hands the engine a language: the file, what stands behind the flag there
# (a name, or the quoted word), and which of the two kinds it is.
PLACES: Final = {
    "ci/corpus/build_testset.py": {"ocr": ONE},
    "ci/soffice_gate.py": {"OCR_LANGUAGE": ONE},
    "ci/zoo/build_mrc.py": {"'deu'": ONE},
    # The question to one language alone, and behind it the reading with all of them.
    "ci/zoo/proof.py": {"language": ONE, "OCR_LANGUAGES": SEVERAL},
    "backend/tests/test_container_soffice.py": {"OCR_LANGUAGE": ONE},
    # The question to one language alone and the reading of Z07 with all of them (plan 04-37).
    "backend/tests/test_container_zoo_cropped.py": {"language": ONE, "LANGUAGES": SEVERAL},
    "backend/tests/test_container_zoo_mrc.py": {"LANGUAGES": SEVERAL},
    # The painted markers of the small files of plan 05-03; they are capitals and digits.
    "backend/tests/test_ci_leak_fixtures.py": {"'eng'": ONE},
    # An expectation about the call of tests/test_container_soffice.py, no call of its own.
    "backend/tests/test_soffice_risks.py": {"diag.OCR_LANGUAGE": ONE},
}
# The names above that are constants of their module, with the value the kind rests on.
SPELLED: Final = {
    ("ci/soffice_gate.py", "OCR_LANGUAGE"): "deu",
    ("backend/tests/test_container_soffice.py", "OCR_LANGUAGE"): "deu",
    ("ci/zoo/proof.py", "OCR_LANGUAGES"): "deu+eng",
    ("backend/tests/test_container_zoo_cropped.py", "LANGUAGES"): "deu+eng",
    ("backend/tests/test_container_zoo_mrc.py", "LANGUAGES"): "deu+eng",
}
# The readers of several languages: the one function of each file that may start such a reading,
# and the name that has to stand in it before the reading (the question in the channel module)
# or anywhere in it (the line of stderr in the two readers of the container tests, which can only
# be read afterwards).
READERS: Final = {
    "ci/zoo/proof.py": ("ocr", "unloadable_languages"),
    "backend/tests/test_container_zoo_cropped.py": ("read_png", "LANGUAGE_LOST"),
    "backend/tests/test_container_zoo_mrc.py": ("read_picture", "LANGUAGE_LOST"),
}
# The one place of the product that reads pictures: MuPDF's built in engine, no call of the tool.
PRODUCT_READER: Final = "backend/src/pii_redaction_backend/workers/index_ocr.py"
BUILT_IN_CALLS: Final = ("get_textpage_ocr", "pdfocr_tobytes", "pdfocr_save")
# Folders below the three roots that hold no source of this repository (see .gitignore).
NO_SOURCE: Final = frozenset({"out", "node_modules", "__pycache__", ".venv"})


def sources() -> Iterator[tuple[str, str]]:
    """Every Python file that could start the engine: ci/, the product and the tests, by a name from the root."""
    roots = (("ci", CI_ROOT), ("backend/src", BACKEND_ROOT / "src"), ("backend/tests", BACKEND_ROOT / "tests"))
    for name, root in roots:
        for path in sorted(root.rglob("*.py")):
            # Outputs of runs and installed packages of the end-to-end tests are no source of this
            # repository; a package of another language may carry Python this interpreter cannot parse.
            if NO_SOURCE.intersection(path.relative_to(root).parts) or path == THIS_FILE:
                continue
            yield f"{name}/{path.relative_to(root).as_posix()}", path.read_text(encoding="utf-8")


def flagged(node: ast.AST) -> list[tuple[int, str]]:
    """Line and word of what stands behind every "-l" in a list or a tuple below a node."""
    found: list[tuple[int, str]] = []
    for part in ast.walk(node):
        if not isinstance(part, ast.List | ast.Tuple):
            continue
        for flag, value in zip(part.elts, part.elts[1:], strict=False):
            if isinstance(flag, ast.Constant) and flag.value == LANGUAGE_FLAG:
                word = repr(value.value) if isinstance(value, ast.Constant) else ast.unparse(value)
                found.append((flag.lineno, word))
    return sorted(found)


def language_arguments(source: str) -> list[str]:
    """What stands behind every "-l" of a source, in the order of its lines: the name, or the quoted word."""
    return [word for _, word in flagged(ast.parse(source))]


def constant_of(source: str, name: str) -> object:
    """The value a module binds to a name at its top level, or None."""
    for node in ast.parse(source).body:
        if not isinstance(node, ast.AnnAssign | ast.Assign):
            continue
        target = node.target if isinstance(node, ast.AnnAssign) else node.targets[0]
        if isinstance(target, ast.Name) and target.id == name and isinstance(node.value, ast.Constant):
            return node.value.value
    return None


def readers_of(source: str, word: str) -> dict[str, list[str]]:
    """The top level functions that hand the engine this word, each with the names it uses BEFORE that line."""
    found: dict[str, list[str]] = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.FunctionDef):
            continue
        lines = [line for line, behind in flagged(node) if behind == word]
        if lines:
            names = {part.id: part.lineno for part in ast.walk(node) if isinstance(part, ast.Name)}
            found[node.name] = sorted(name for name, line in names.items() if line < lines[0])
    return found


def test_every_place_that_hands_the_engine_a_language_is_known_by_name() -> None:
    """A new call of the engine lands here and not nowhere: one language, or a reader that holds the rule."""
    texts = dict(sources())
    found = {name: language_arguments(text) for name, text in texts.items()}
    spelled = {(name, word): constant_of(texts[name], word) for name, word in SPELLED}
    kinds = {place: PLACES[place[0]][place[1]] for place in SPELLED}
    testset = ci_module("corpus/build_testset")

    assert {name: words for name, words in found.items() if words} == {
        name: list(words) for name, words in PLACES.items()
    }
    assert spelled == SPELLED
    assert {place: SEVERAL if "+" in value else ONE for place, value in SPELLED.items()} == kinds
    # The corpus builder takes its language from a table; no entry of it names more than one.
    assert sorted(testset.OCR_LANGUAGES.values()) == ["deu", "eng", "fra"]
    assert tuple(str(gate.proof().OCR_LANGUAGES).split("+")) == CHANNEL_LANGUAGES
    # Positive control of the search: it finds the flag in a list and in a tuple, by name and by word.
    assert language_arguments("a = [tool, '-l', WORD]\nb = (tool, '-l', 'deu', '--dpi')\n") == ["WORD", "'deu'"]
    assert language_arguments("a = [tool, '--dpi', '300']\n") == []
    assert constant_of("from typing import Final\n\nA: Final = 'x+y'\nB = 'z'\n", "A") == "x+y"


def test_a_reading_with_several_languages_stands_in_one_named_function_behind_the_question() -> None:
    """Who reads with more than one language is one function per file, and the rule stands in that function."""
    texts = dict(sources())
    several = sorted(name for name, words in PLACES.items() if SEVERAL in words.values())
    word = {name: next(word for word, kind in PLACES[name].items() if kind == SEVERAL) for name in several}
    found = {name: readers_of(texts[name], word[name]) for name in several}
    channel, question = READERS["ci/zoo/proof.py"]
    afterwards = {name: READERS[name] for name in several if name != "ci/zoo/proof.py"}
    forged = (
        "def read(p):\n    ask()\n    return run([tool, '-l', LANGS])\n\n\n"
        "def blind(p):\n    return run([tool, '-l', LANGS])\n"
    )

    assert several == sorted(READERS)
    assert {name: sorted(functions) for name, functions in found.items()} == {
        name: [READERS[name][0]] for name in several
    }
    # The channel module asks before it reads: the question stands above the reading.
    assert question in found["ci/zoo/proof.py"][channel]
    # The other readers can only judge by the line of the reading itself, so the name stands behind the call.
    assert len(afterwards) == 2
    for name, (reader, line) in afterwards.items():
        assert line in texts[name].split(f"def {reader}(")[1].split("\ndef ")[0], name
    # Positive control on a forged source: a reader that asks first, and one that does not.
    assert readers_of(forged, "LANGS") == {"read": ["ask"], "blind": []}


def test_the_product_reads_pictures_in_one_module_only() -> None:
    """MuPDF's built in engine has the same hole; tests/test_index_ocr_worker.py holds the rule over that module."""
    calling = sorted(
        name
        for name, text in sources()
        if name.startswith("backend/src/") and any(f".{call}(" in text for call in BUILT_IN_CALLS)
    )

    assert calling == [PRODUCT_READER]


def test_no_assert_of_this_module_can_print_a_marker() -> None:
    assert gate.leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8")) == []


# -- the real engine -----------------------------------------------------------------------------


def language_data_of_this_run() -> Path:
    """The language data of the image; a run without it is a failure with its name, never a skip."""
    named = os.environ.get(TESSDATA_ENV)
    if not named:
        pytest.fail(f"{TESSDATA_ENV} is not set: the runtime stage of the image names the language data there")
    folder = Path(named)
    missing = [language for language in CHANNEL_LANGUAGES if not (folder / f"{language}{SUFFIX}").is_file()]
    if missing:
        pytest.fail(f"{folder} carries no language data for {', '.join(missing)}")
    return folder


def copied_without(source: Path, target: Path, gone: str | None) -> Path:
    """A copy of the language data with one language taken away, or whole."""
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(f"{gone}{SUFFIX}") if gone else None)
    return target


@pytest.mark.container
@pytest.mark.parametrize("gone", CHANNEL_LANGUAGES)
def test_the_engine_of_this_run_refuses_when_one_language_is_taken_away(
    gone: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No model here: tesseract of the image, a real picture, and the language data without one language.

    The whole copy is read first, with the same calls. Only that makes the refusal the
    work of the missing language and not of a copy the engine cannot use at all.
    """
    module = gate.in_the_image()
    source = language_data_of_this_run()
    value = marker(KEY, SLOT)
    blob = gate.image_docx(gate.png_of(value))

    monkeypatch.setenv(TESSDATA_ENV, str(copied_without(source, tmp_path / "whole", None)))
    whole = module.probe(classes()[KEY], blob)
    monkeypatch.setenv(TESSDATA_ENV, str(copied_without(source, tmp_path / "half", gone)))
    half = module.probe(classes()[KEY], blob)

    assert sorted(whole.found) == [SLOT]
    assert whole.refused == ()
    assert sorted(half.found) == []
    assert len(names_the_loss(half.refused, (gone,))) == 1, half.refused


@pytest.mark.container
@pytest.mark.parametrize("gone", CHANNEL_LANGUAGES)
def test_the_second_reader_fails_at_the_engine_of_this_run_when_one_language_is_taken_away(
    gone: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The reader of the MRC container cases rests on a line the engine writes; this holds the line at the tool."""
    gate.in_the_image()
    source = language_data_of_this_run()
    width, height, pixels = gate.stroke_image(f"{gate.BITMAP_WORD}VERMERK")
    picture = cases.Picture("object 4", width, height, "pgm", b"P5\n%d %d\n255\n" % (width, height) + pixels)

    monkeypatch.setenv(TESSDATA_ENV, str(copied_without(source, tmp_path / "whole", None)))
    whole = outcome(lambda: cases.read_picture(picture, 300))
    monkeypatch.setenv(TESSDATA_ENV, str(copied_without(source, tmp_path / "half", gone)))
    half = outcome(lambda: cases.read_picture(picture, 300))

    assert whole == "passed"
    assert half == "failed"


def test_the_container_cases_of_this_module_run_in_the_container_and_cannot_skip() -> None:
    """Both real cases carry the marker, are parametrised from the constant, and nothing on their way skips."""
    source = THIS_FILE.read_text(encoding="utf-8")
    names = (
        "test_the_engine_of_this_run_refuses_when_one_language_is_taken_away",
        "test_the_second_reader_fails_at_the_engine_of_this_run_when_one_language_is_taken_away",
    )
    marks = {name: {mark.name: mark for mark in globals()[name].pytestmark} for name in names}

    assert [name for name in names if "container" not in marks[name]] == []
    assert [marks[name]["parametrize"].args[1] for name in names] == [CHANNEL_LANGUAGES, CHANNEL_LANGUAGES]
    assert [silent_ways(source, name) for name in names] == [[], []]
