"""Test-only probe for quick 261219-4j6: does every character still point at the SAME element?

    python -I anchor_parity.py [<commit>] [--corpus <dir>]

Anchor equality is explicitly NOT the goal here. Quick 261219-4j6 replaces the
identity inside the anchor: `Anchor.path: str` became `Anchor.element: int`, so
the stored datum changes on purpose. What must stay identical is the
ASSIGNMENT: which element every single character points at. The probe compares
that, character for character, between the version at <commit> and the one in
the working tree.

Three things make this probe easy to get wrong; each is answered here:

(1) THE REFERENCE SIDE NEVER USES XPATH. Resolving the old path string with
    `root.xpath(...)` would, in a part with two prefixes on one URI, land on
    the wrong element itself (AR-q8v-01: libxml2 numbers per PREFIX, XPath
    selects per URI), and every difference would then be blamed on "the
    documented alias case" even if the NEW side were wrong. `getpath` strings
    are unique per node, only XPath collapses them. The probe therefore builds
    the reverse dictionary {getpath(node): position of node} over the element
    table of the old tree and looks the old path up by STRING EQUALITY, never
    through `root.xpath`. That the strings really are unique is checked per
    part; a collision ends the run instead of being averaged away.

(2) THE OLD ANCHORS ARE READ POSITIONALLY. `old_module` loads only
    `index/office.py`, not `index/model.py`, so the old `Anchor(self.part,
    path, slot, offset)` is built positionally against the NEW
    `Anchor(part, element, slot, offset)`: the second field carries the path
    STRING on the old side. The old side is therefore read through
    `dataclasses.astuple(anchor)` and never through `.path` (gone) or
    `.element` (there, but holding a string). For the same reason the positive
    control below moves the old path with `replace(anchor, element=...)`.

(3) THE ALIAS PARTS ARE COMPUTED, NOT GUESSED. A part counts as an alias part
    when two DIFFERENT prefixes hang on the same URI, computed from the
    elements of the part itself, never from a difference the comparison found.
    A difference inside an alias part is counted and printed one by one and
    checked against the measured number; a difference outside one is exit 1.

(4) THE NEW SIDE IS CONFIRMED INDEPENDENTLY, so the implementation is not its
    own witness: for every character the element the NUMBER names must really
    carry it (tail through `child.tail[offset]`, text and @attr through the
    element column of the unit), and a tail anchor must name a CHILD of the
    element the column names.

Input set: the 46 office fixtures, the nine frozen zoo DOCX (read only, never
written), the three hard cases of test_index_office_paths.py. Real corpus files
are taken along with --corpus <dir> when they lie locally; they are not in the
repository. No network, no process start apart from the one `git show`.

Exit 0 only when the coverage floors below are reached, every stream is equal
apart from counted alias differences, and the independent confirmation holds.
"""

import subprocess
import sys
import tempfile
from dataclasses import astuple, replace
from importlib import util as import_util
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.conftest import REPO_ROOT
from tests.test_index_office_paths import HARD_CASES, ZOO_DOCX, ZOO_FILES, builder, write_hard_cases

from pii_redaction_backend.index import office

# The state BEFORE this quick: the last commit that touched index/office.py, the fix of quick
# 261218-q8v that carries the element path down. Its predecessor dba547a is the RED commit of that
# quick and still holds the quadratic walk, so comparing against it would compare two changes.
BEFORE = "6843c06"
MEMBER = "backend/src/pii_redaction_backend/index/office.py"
CORPUS_SUFFIXES = (".docx", ".odt")
# MEASURED 18.12.2026 over the input set without a corpus; demanded, not only printed, because a
# comparison over fewer files would look exactly as green as one over all of them.
FILES_FLOOR = 58
UNITS_FLOOR = 123
ANCHORS_FLOOR = 20959
# MEASURED 19.12.2026: differences between old and new assignment per input, all of them inside an
# alias part. The reference side of (1) resolves the old path by string, which is exact even where
# XPath collapses, so old and new agree even in the alias part of hard case 1.
ALIAS_DIFFERENCES: dict[str, int] = {}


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


def _table(root: Any) -> list[Any]:
    """Every node of a part in document order; the probe counts for itself, not through a module."""
    return list(root.iter())


def _reverse(root: Any) -> tuple[dict[str, int], str | None]:
    """{getpath(node): position} over the element table, and a complaint if a string is not unique."""
    tree = root.getroottree()
    table = _table(root)
    found = {tree.getpath(node): number for number, node in enumerate(table)}
    if len(found) != len(table):
        return found, f"{len(table) - len(found)} getpath strings of one part are not unique"
    return found, None


def _aliased(root: Any) -> bool:
    """Two DIFFERENT prefixes on one URI anywhere in this part, read off the elements themselves."""
    prefixes: dict[str, set[str]] = {}
    for node in _table(root):
        tag = node.tag
        prefix = getattr(node, "prefix", None)
        if not prefix or not isinstance(tag, str) or not tag.startswith("{"):
            continue
        prefixes.setdefault(tag[1:].partition("}")[0], set()).add(prefix)
    return any(len(names) > 1 for names in prefixes.values())


def _new_rows(result: Any) -> list[tuple[tuple[Any, ...], int]]:
    """Per character: the fields that must stay equal, and the element NUMBER of the anchor."""
    rows: list[tuple[tuple[Any, ...], int]] = []
    for number, unit in enumerate(result.units):
        for place, anchor in enumerate(unit.anchors):
            head = (number, unit.part, place, unit.chars[place], unit.elements[place], anchor.part, anchor.slot)
            rows.append(((*head, anchor.offset), anchor.element))
    return rows


def _old_rows(result: Any) -> list[tuple[tuple[Any, ...], str]]:
    """The same fields of the OLD side; its anchors are read POSITIONALLY, see (2) in the head."""
    rows: list[tuple[tuple[Any, ...], str]] = []
    for number, unit in enumerate(result.units):
        for place, anchor in enumerate(unit.anchors):
            part, path, slot, offset = astuple(anchor)
            head = (number, unit.part, place, unit.chars[place], unit.elements[place], part, slot)
            rows.append(((*head, offset), path))
    return rows


def _source(node: Any, slot: str) -> str:
    if slot == "text":
        return node.text or ""
    if slot == "tail":
        return node.tail or ""
    return node.get(slot[1:]) or ""


def confirm(result: Any) -> tuple[int, list[str]]:
    """(4): the element the NUMBER names really carries the character; tails name a CHILD."""
    tables = {part: _table(root) for part, root in result.trees.items()}
    checked = 0
    broken: list[str] = []
    for number, unit in enumerate(result.units):
        table = tables[unit.part]
        for place, anchor in enumerate(unit.anchors):
            where = f"unit {number} ({unit.part}) character {place}"
            if not 0 <= anchor.element < len(table):
                broken.append(f"{where}: element number outside the element table")
                continue
            node = table[anchor.element]
            if anchor.slot == "tail":
                if node.getparent() is not table[unit.elements[place]]:
                    broken.append(f"{where}: the tail anchor does not name a child of its element column")
            elif anchor.element != unit.elements[place]:
                broken.append(f"{where}: anchor number and element column disagree")
            if anchor.offset is None:
                continue
            text = _source(node, anchor.slot)
            if anchor.offset >= len(text) or text[anchor.offset] != unit.chars[place]:
                broken.append(f"{where}: the named element does not carry this character ({anchor.slot})")
                continue
            checked += 1
    return checked, broken[:5]


def _fmt(name: str) -> Any:
    return "odt" if name.lower().endswith(".odt") else "docx"


class Seen:
    """What one file contributed: counts, the differences and the independent confirmation."""

    def __init__(self) -> None:
        self.units = 0
        self.anchors = 0
        self.confirmed = 0
        self.alias_differences = 0
        self.broken: list[str] = []


def compare(before: Any, path: Path, *, quiet: bool = False) -> Seen:
    """Compare the assignment of both versions over one file; see the head for the four rules.

    quiet is for the positive control below: its difference is wanted, counted and reported by
    control() itself, so it is not printed again as a difference of the real comparison.
    """
    seen = Seen()
    fmt = _fmt(path.name)
    old = before.office_units(path, fmt)
    new = office.office_units(path, fmt)
    seen.units = len(new.units)
    if len(old.units) != len(new.units):
        seen.broken.append(f"{path.name}: {len(old.units)} units before, {len(new.units)} after")
        return seen
    reverse: dict[str, dict[str, int]] = {}
    alias: dict[str, bool] = {}
    for part, root in old.trees.items():
        table, complaint = _reverse(root)
        if complaint is not None:
            seen.broken.append(f"{path.name} ({part}): {complaint}")
            return seen
        reverse[part] = table
        alias[part] = _aliased(root)
    first, second = _old_rows(old), _new_rows(new)
    seen.anchors = len(second)
    if len(first) != len(second):
        seen.broken.append(f"{path.name}: {len(first)} anchors before, {len(second)} after")
        return seen
    for (left_head, left_path), (right_head, right_element) in zip(first, second, strict=True):
        if left_head != right_head:
            seen.broken.append(
                f"{path.name}: unit {right_head[0]} ({right_head[1]}) character {right_head[2]}: "
                f"before {left_head[3:]}, after {right_head[3:]}"
            )
            continue
        part = right_head[1]
        was = reverse[part].get(left_path)
        if was == right_element:
            continue
        line = (
            f"{path.name}: unit {right_head[0]} ({part}) character {right_head[2]} "
            f"({right_head[6]}, offset {right_head[7]!r}): before path {left_path!r} = element {was}, "
            f"after element {right_element}"
        )
        if was is None:
            seen.broken.append(f"{line} [the old path names no node of the old tree]")
        elif alias[part]:
            seen.alias_differences += 1
            if not quiet:
                print(f"ALIAS DIFFERENCE {line}")
        else:
            seen.broken.append(f"{line} [outside any alias part]")
    seen.confirmed, confirmation = confirm(new)
    seen.broken += [f"{path.name}: {item}" for item in confirmation]
    return seen


class _Shifted:
    """The old version with ONE tail anchor moved to the next same-named sibling.

    Positive control: a comparison that finds nothing proves nothing on its own. The probe runs
    this first; if the control does not produce a difference, the comparison is blind and the
    probe ends with 2 instead of reporting equality. The path of the old anchor sits in the field
    the NEW dataclass calls `element` (see (2) in the head), which is why it is moved there.
    """

    def __init__(self, before: Any) -> None:
        self.before = before
        self.moved = False

    def office_units(self, path: Path, fmt: Any) -> Any:
        result = self.before.office_units(path, fmt)
        for unit in result.units:
            paths = {astuple(anchor)[1] for anchor in unit.anchors}
            for place, anchor in enumerate(unit.anchors):
                own = astuple(anchor)[1]
                if anchor.slot != "tail" or not own.endswith("]"):
                    continue
                head, _, number = own[:-1].rpartition("[")
                wrong = f"{head}[{int(number) + 1}]"
                if wrong in paths:
                    unit.anchors[place] = replace(anchor, element=wrong)
                    self.moved = True
                    return result
        return result


def control(before: Any, path: Path) -> str:
    shifted = _Shifted(before)
    seen = compare(shifted, path, quiet=True)
    if not shifted.moved:
        return "the control could not move a tail anchor"
    if not seen.broken and seen.alias_differences == 0:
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


def _floors(files: int, units: int, anchors: int, confirmed: int) -> list[str]:
    short: list[str] = []
    if files < FILES_FLOOR:
        short.append(f"only {files} files, {FILES_FLOOR} demanded")
    if units < UNITS_FLOOR:
        short.append(f"only {units} units, {UNITS_FLOOR} demanded")
    if anchors < ANCHORS_FLOOR:
        short.append(f"only {anchors} anchors, {ANCHORS_FLOOR} demanded")
    if confirmed == 0:
        short.append("not one character was confirmed on the new side")
    return short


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
        units = anchors = confirmed = 0
        broken: list[str] = []
        unexpected: list[str] = []
        for kind, path in files:
            seen = compare(before, path)
            units += seen.units
            anchors += seen.anchors
            confirmed += seen.confirmed
            broken += [f"[{kind}] {item}" for item in seen.broken]
            expected = ALIAS_DIFFERENCES.get(path.name, 0)
            if seen.alias_differences != expected:
                unexpected.append(
                    f"[{kind}] {path.name}: {seen.alias_differences} alias differences, {expected} measured"
                )
        short = _floors(len(files), units, anchors, confirmed)
        print(
            f"commit={commit} files={len(files)} units={units} anchors={anchors} "
            f"confirmed={confirmed} differences={len(broken)}"
        )
        for line in broken:
            print(f"DIFFERENCE {line}")
        for line in unexpected:
            print(f"ALIAS COUNT {line}")
        for line in short:
            print(f"COVERAGE {line}")
        return 1 if broken or unexpected or short else 0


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
