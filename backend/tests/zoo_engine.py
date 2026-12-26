"""What a picture channel of the leak zoo owes in the environment it runs in (plan 04-38).

One class of stage B proves itself by being read out of a picture (Z07), and that takes
an OCR engine with every language of OCR_LANGUAGES. Not every machine that runs the
suite has one. Two answers to that are wrong: a red case on a machine that never could
read, and a skip, which is how such a case slept in CI for two months (lesson of
2026-12-18). This module is the third answer, and the one place it is given; both entry
tests and the channel audit judge with it.

    the engine reads        the whole proof is owed: a refusal, a missing slot and a
                            strange slot are each red
    the environment         the same, whatever the engine says. PII_OCR_REQUIRED=1 stands
    demands the engine      in the test step of python.yml behind the installation, and
                            PII_IN_CONTAINER=1 in the container
    neither                 the refusal IS the verdict: it has to be spoken, it has to name
                            the engine, it may not call an engine absent that stands in the
                            search path, and exactly the slots of that channel are missing.
                            Then the case is green and warns with EngineRefusal, which
                            pytest prints in its warning summary. Every other channel of
                            the same entry owes the whole proof all the same.

The state of the engine is asked of the tool and never read out of the channel (owner
rule: never counter check with the pattern of the implementation). ci/zoo/proof.py says
out of its own verdict that it could not read; shutil.which and `tesseract --list-langs`
say whether it could have. Only that makes a refusal on a machine that CAN read stand out.

Nothing here ends a case without a verdict, and no complaint and no warning carries a
value of the table: labels, slot names and fixed words only, and a reason that comes from
the channel has every value of the entry taken out (T-04-04).
"""

import os
import shutil
import subprocess
import warnings
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from types import ModuleType
from typing import Any, Final

from tests.zoo_markers import fingerprint

# The channels that read a picture, and so the only ones the state of the engine excuses.
PICTURE_KINDS: Final = frozenset({"embedded_image_ocr"})
# An environment that has to carry the engine says so with exactly "1" in one of the two.
REQUIRED_ENV: Final = "PII_OCR_REQUIRED"
CONTAINER_ENV: Final = "PII_IN_CONTAINER"
# How long the language question to the engine may take before it counts as no answer at all.
LIST_LANGS_TIMEOUT_S: Final = 30.0
# What a refusal may not claim while the engine does stand in the search path.
ENGINE_ABSENT_CLAIM: Final = "is not available"


class EngineRefusal(UserWarning):
    """A picture channel gave no verdict, and this environment neither can read nor has to."""


@dataclass(frozen=True)
class Engine:
    """The OCR engine of an environment: what it is, what it reads, and whether it is demanded."""

    name: str
    wanted: tuple[str, ...]
    path: str | None
    langs: frozenset[str]
    environ: Mapping[str, str]

    @property
    def reads(self) -> bool:
        return self.path is not None and set(self.wanted) <= self.langs

    @property
    def demanded(self) -> bool:
        return "1" in (self.environ.get(REQUIRED_ENV), self.environ.get(CONTAINER_ENV))

    @property
    def unclear(self) -> bool:
        """A demand nobody can read: it is named and never interpreted."""
        return self.environ.get(REQUIRED_ENV, "") not in ("", "1")


def engine_state(name: str) -> tuple[str | None, frozenset[str]]:
    """Where the tool stands in the search path and which languages it names itself.

    No answer, an answer with an error and an answer that takes too long are no language.
    """
    path = shutil.which(name)
    if path is None:
        return None, frozenset()
    try:
        answer = subprocess.run(  # noqa: S603 - the path comes from shutil.which, the pattern of ci/zoo/proof.py
            [path, "--list-langs"],
            check=False,
            capture_output=True,
            text=True,
            timeout=LIST_LANGS_TIMEOUT_S,
        )
    except (OSError, subprocess.SubprocessError):
        return path, frozenset()
    if answer.returncode != 0:
        return path, frozenset()
    # Tesseract 5 writes the list to stdout, older builds to stderr; in both the first line is
    # the headline of the list and every line after it is one language.
    written = answer.stdout if answer.stdout.strip() else answer.stderr
    return path, frozenset(line.strip().lower() for line in written.splitlines()[1:] if line.strip())


def refusal_problems(answer: Any, engine: Engine) -> list[str]:
    """Why a picture channel that may refuse did not refuse as it has to; empty is clean."""
    spoken = [text for text in answer.refused if text.strip()]
    if not spoken:
        return ["silent_refusal"]
    problems: list[str] = []
    # Every reason, not one of them: a fault of the file may not hide behind the engine.
    if any(engine.name not in text for text in spoken):
        problems.append("refusal_names_no_engine")
    if engine.path is not None and any(ENGINE_ABSENT_CLAIM in text for text in spoken):
        problems.append("engine_called_absent")
    if set(answer.missing) != set(answer.slots) or answer.found:
        problems.append("other_slots_missing")
    return problems


def proof_problems(answer: Any, engine: Engine, expected: Collection[str]) -> list[str]:
    """Why a channel that owes the whole proof did not bring it; empty is clean.

    expected are the slots a named open finding says this channel misses: exactly those,
    neither more nor less.
    """
    problems: list[str] = []
    if answer.refused:
        if answer.kind not in PICTURE_KINDS:
            problems.append("refused")
        else:
            problems.append("refused_though_the_engine_reads" if engine.reads else "refused_where_required")
    promised, found = set(answer.slots), set(answer.found)
    if set(answer.missing) != set(expected) or promised - found != set(expected):
        problems.append("missing")
    if found - promised:
        problems.append("found")
    return problems


def verdict(
    key: str,
    entry: Mapping[str, Any],
    result: Any,
    engine: Engine,
    *,
    only: int | None = None,
    expected: Collection[str] = (),
) -> list[str]:
    """Why the answer of an entry is no proof of its class in this environment; empty is clean.

    only asks for one channel of the entry, by its number, as the audit does, and expected
    goes with it: the slots a named open finding says that one channel misses. Where a
    picture channel refused and may refuse, and nothing else is wrong, the refusal is
    said out loud as one EngineRefusal per channel.
    """
    if engine.unclear:
        return [f'{REQUIRED_ENV} carries another value than "1", so nobody knows whether the engine is demanded']
    if len(result.channels) != len(entry["proof"]):
        return ["the entry got no verdict"]
    problems: list[str] = []
    refusals: list[str] = []
    for answer in result.channels if only is None else [result.channels[only]]:
        if answer.kind in PICTURE_KINDS and not engine.reads and not engine.demanded:
            named = refusal_problems(answer, engine)
            refusals.append(f"{key}: {answer.label}: {'; '.join(answer.refused)}")
        else:
            named = proof_problems(answer, engine, expected)
        problems.extend(f"{answer.label}: {word}" for word in named)
    if only is None:
        # What stands in the answer of the entry and in no channel has nobody to excuse it.
        if set(result.missing) - {slot for one in result.channels for slot in one.missing}:
            problems.append("the entry: missing")
        if set(result.refused) - {text for one in result.channels for text in one.refused}:
            problems.append("the entry: refused")
    if not problems:
        for text in refusals:
            for value in entry["markers"].values():
                text = text.replace(value, fingerprint(value))
            warnings.warn(EngineRefusal(text), stacklevel=2)
    return problems


def judge(
    module: ModuleType,
    key: str,
    entry: Mapping[str, Any],
    result: Any,
    *,
    only: int | None = None,
    expected: Collection[str] = (),
) -> list[str]:
    """The verdict in the environment of this run; module is ci/zoo/proof.py, which names tool and languages."""
    name = str(module.TESSERACT)
    pictures = any(channel["kind"] in PICTURE_KINDS for channel in entry["proof"])
    # An entry without a picture channel has no question to the engine, so none is started for it.
    path, langs = engine_state(name) if pictures else (None, frozenset())
    wanted = tuple(part for part in str(module.OCR_LANGUAGES).split("+") if part)
    return verdict(key, entry, result, Engine(name, wanted, path, langs, os.environ), only=only, expected=expected)
