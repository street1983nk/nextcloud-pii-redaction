"""Test-only probe for quick 261218-q8v: is the anchor stream of the OLD code and the NEW one equal?

    python -I anchor_parity.py [<commit>] [--corpus <dir>]

The requirement of the owner's decision of 18.12.2026: carrying the element
path down must leave EVERY anchor character for character where it was,
because a moved anchor would black out the wrong place with every test green.

The probe is the one-off check for the day of the change, not a suite test: it
needs a git version of the file. It fetches
`backend/src/pii_redaction_backend/index/office.py` at <commit> (default: the
commit before the change), writes it into a temporary directory and imports it
with importlib.util.spec_from_file_location under its own module name, next to
the new module. Both versions then read THE SAME files, and both streams are
compared element by element: the number of units, and per unit the part, the
characters, the element positions and per character (part, path, slot, offset)
of the anchor. A difference names the file, the unit, the character index and
BOTH anchors, never only a digest.

Gegenprobe-Regel: this does not check against the pattern of the change. The
suite checks the four properties per anchor against lxml (`getpath` as the
oracle) and the element table; this one checks against the old version itself.

Input set: the 46 office fixtures, the nine frozen zoo DOCX (read only, never
written), the three hard cases of test_index_office_paths.py. Real corpus
files are taken along with --corpus <dir> when they lie locally; they are not
in the repository. No network, no process start apart from the one `git show`.
Exit 0 only when every stream is equal.
"""

import subprocess
import sys
import tempfile
from dataclasses import replace
from importlib import util as import_util
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.conftest import REPO_ROOT
from tests.test_index_office_paths import HARD_CASES, ZOO_DOCX, ZOO_FILES, builder, write_hard_cases

from pii_redaction_backend.index import office

# The commit before the change: the RED commit of this quick carries the old walk unchanged.
BEFORE = "dba547a"
MEMBER = "backend/src/pii_redaction_backend/index/office.py"
CORPUS_SUFFIXES = (".docx", ".odt")


def old_module(commit: str, folder: Path) -> Any:
    """The version of index/office.py at commit, imported under its own module name."""
    shown = subprocess.run(  # noqa: S603 - fixed argument list, no shell, output is read as bytes
        ["git", "show", f"{commit}:{MEMBER}"],  # noqa: S607 - git from PATH, as every gate here does
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    )
    target = folder / "office_before.py"
    target.write_bytes(shown.stdout)
    spec = import_util.spec_from_file_location("office_before", target)
    if spec is None or spec.loader is None:
        msg = "the old version could not be loaded"
        raise RuntimeError(msg)
    module = import_util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stream(result: Any) -> list[tuple[Any, ...]]:
    """Units, characters, element positions and the four fields of every anchor."""
    rows: list[tuple[Any, ...]] = []
    for number, unit in enumerate(result.units):
        for place, anchor in enumerate(unit.anchors):
            rows.append(
                (
                    number,
                    unit.part,
                    place,
                    unit.chars[place],
                    unit.elements[place],
                    anchor.part,
                    anchor.path,
                    anchor.slot,
                    anchor.offset,
                )
            )
    return rows


def _fmt(name: str) -> Any:
    return "odt" if name.lower().endswith(".odt") else "docx"


def compare(before: Any, path: Path) -> tuple[int, int, str | None]:
    """(units, anchors, the first difference as a text or None) for one file."""
    fmt = _fmt(path.name)
    old = before.office_units(path, fmt)
    new = office.office_units(path, fmt)
    if len(old.units) != len(new.units):
        return len(new.units), 0, f"{path.name}: {len(old.units)} units before, {len(new.units)} after"
    first, second = _stream(old), _stream(new)
    if len(first) != len(second):
        return len(new.units), len(second), f"{path.name}: {len(first)} anchors before, {len(second)} after"
    for left, right in zip(first, second, strict=True):
        if left != right:
            return (
                len(new.units),
                len(second),
                (
                    f"{path.name}: unit {right[0]} ({right[1]}) character {right[2]}: "
                    f"before (part={left[5]!r}, path={left[6]!r}, slot={left[7]!r}, offset={left[8]!r}), "
                    f"after (part={right[5]!r}, path={right[6]!r}, slot={right[7]!r}, offset={right[8]!r})"
                ),
            )
    return len(new.units), len(second), None


class _Shifted:
    """The old version with ONE tail anchor moved to the next same-named sibling.

    Positive control: a comparison that finds nothing proves nothing on its own. The probe runs
    this first; if the control does not produce a difference, the comparison is blind and the
    probe ends with 2 instead of reporting equality.
    """

    def __init__(self, before: Any) -> None:
        self.before = before
        self.moved = False

    def office_units(self, path: Path, fmt: Any) -> Any:
        result = self.before.office_units(path, fmt)
        for unit in result.units:
            paths = {anchor.path for anchor in unit.anchors}
            for place, anchor in enumerate(unit.anchors):
                if anchor.slot != "tail" or not anchor.path.endswith("]"):
                    continue
                head, _, number = anchor.path[:-1].rpartition("[")
                wrong = f"{head}[{int(number) + 1}]"
                if wrong in paths:
                    unit.anchors[place] = replace(anchor, path=wrong)
                    self.moved = True
                    return result
        return result


def control(before: Any, path: Path) -> str:
    shifted = _Shifted(before)
    _, _, difference = compare(shifted, path)
    if not shifted.moved:
        return "the control could not move a tail anchor"
    if difference is None:
        return "the control moved a tail anchor and the comparison did not see it"
    return ""


def inputs(folder: Path, corpus: Path | None) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    fixtures = folder / "fixtures"
    fixtures.mkdir()
    cases = builder().write_office_cases(fixtures)
    found += [("fixture", fixtures / name) for name in sorted({name for name, _, _ in cases})]
    for name in ZOO_DOCX:
        target = ZOO_FILES / name
        if target.is_file():
            found.append(("zoo", target))
        else:
            print(f"GAP: frozen zoo DOCX missing: {name}")
    hard = folder / "hard"
    hard.mkdir()
    write_hard_cases(hard)
    found += [("hard", hard / name) for name in HARD_CASES]
    if corpus is None:
        print("GAP: no corpus directory given; the real DOCX and ODT of the corpus did not run along")
    elif not corpus.is_dir():
        print(f"GAP: corpus directory {corpus} does not exist; the real files did not run along")
    else:
        real = sorted(item for item in corpus.rglob("*") if item.suffix.lower() in CORPUS_SUFFIXES)
        if not real:
            print(f"GAP: no DOCX or ODT under {corpus}")
        found += [("corpus", item) for item in real]
    return found


def run(commit: str, corpus: Path | None) -> int:
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        before = old_module(commit, folder)
        files = inputs(folder, corpus)
        hard = next(path for kind, path in files if kind == "hard")
        blind = control(before, hard)
        if blind:
            print(f"FAIL: {blind}")
            return 2
        print(f"control ok: a tail anchor moved by one sibling is seen in {hard.name}")
        units = anchors = 0
        broken: list[str] = []
        for kind, path in files:
            seen_units, seen_anchors, difference = compare(before, path)
            units += seen_units
            anchors += seen_anchors
            if difference is not None:
                broken.append(f"[{kind}] {difference}")
        print(f"files={len(files)} units={units} anchors={anchors} differences={len(broken)}")
        for line in broken:
            print(f"DIFFERENCE {line}")
        return 1 if broken else 0


def main(argv: list[str]) -> int:
    commit = BEFORE
    corpus: Path | None = None
    rest = list(argv)
    if "--corpus" in rest:
        at = rest.index("--corpus")
        if at + 1 >= len(rest):
            print(__doc__)
            return 2
        corpus = Path(rest[at + 1])
        rest = rest[:at] + rest[at + 2 :]
    if len(rest) > 1:
        print(__doc__)
        return 2
    if rest:
        commit = rest[0]
    return run(commit, corpus)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
