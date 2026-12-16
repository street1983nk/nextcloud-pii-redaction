"""ci/hints.sh and the volume search it shares with ci/canary.sh (plan 03-15, T-03-39 to T-03-41).

The index stores text as code points in u<id>.chr (array 'I', little-endian,
so the text stands as UTF-32LE, plan 03-05). A grep -F with the ASCII canary
never hits there, so every volume search runs in two encodings. The helper
test writes a real index with IndexWriter and proves on it that the search
hits in UTF-32LE and that the ASCII search does not (the reason for two
encodings); the counter check is an index without the canary.

The search is a shell function of ci/hints.sh, loaded with HINTS_SOURCE_ONLY=1
and run by bash (Git Bash on Windows, /bin/bash on Linux). Its output is
numbers and file paths, never a line of a file; the tests check that the
canary is in no output. The canary is read from ci/lib.sh, never written here.

The static checks hold the script to its contract: strict mode, ci/lib.sh,
the four status codes of the lock (409 with hintsPending, 200 and 404 on
hints/seen, 202), the UTF-32LE search with -c, no "|| true", and the
positive control during review before every search after purge. Every check
has a self test on a falsified copy.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from pii_redaction_backend.index.model import Origin, PageInfo
from pii_redaction_backend.index.store import IndexWriter, UnitKind, new_unit
from tests.conftest import REPO_ROOT

HINTS = REPO_ROOT / "ci" / "hints.sh"
CANARY_SH = REPO_ROOT / "ci" / "canary.sh"
LIB = REPO_ROOT / "ci" / "lib.sh"
ENGINE = {"pymupdf": "2.1", "mupdf": "1.28.6"}
PAGE = PageInfo(n=1, width_pt=595.0, height_pt=842.0, rotation=0, matrix=(1.0, 0.0, 0.0, 1.0, 0.0, 0.0))


def lib_canary() -> str:
    match = re.search(r"^CANARY='([A-Z0-9]+)'$", LIB.read_text(encoding="utf-8"), re.MULTILINE)
    assert match is not None, "ci/lib.sh names no canary"
    return match.group(1)


def bash() -> str:
    """Git Bash on Windows (never the WSL bash of System32), bash from PATH elsewhere."""
    found = shutil.which("bash")
    if os.name != "nt":
        if found is None:
            pytest.fail("no bash on PATH")
        return found
    candidates = [Path(found)] if found is not None else []
    git = shutil.which("git")
    if git is not None:
        candidates += [parent / "bin" / "bash.exe" for parent in Path(git).parents[:3]]
    for candidate in candidates:
        if candidate.is_file() and "system32" not in str(candidate).lower():
            return str(candidate)
    pytest.fail("no Git Bash found")


def run_search(function: str, *args: str, canary: str | None = None) -> subprocess.CompletedProcess[str]:
    """Load the functions of ci/hints.sh only and call one of them."""
    env = {**os.environ, "HINTS_SOURCE_ONLY": "1", "CANARY": canary if canary is not None else lib_canary()}
    script = 'set -euo pipefail; . "$1"; shift; "$@"'
    return subprocess.run(  # noqa: S603 - fixed bash and a script of this repository
        [bash(), "-c", script, "search", HINTS.as_posix(), function, *args],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        check=False,
    )


def write_index(directory: Path, text: str) -> Path:
    """A real index of one page unit with IndexWriter (plan 03-05)."""
    size = len(text)
    unit = new_unit(
        0,
        UnitKind.PAGE,
        1,
        None,
        text,
        boxes=[(10.0 + i, 20.0, 11.0 + i, 30.0) for i in range(size)],
        origins=[Origin.PAGE] * size,
        vis=[0] * size,
    )
    directory.parent.mkdir(parents=True, exist_ok=True)
    with IndexWriter(directory, fmt="pdf", engine=ENGINE, pages=[PAGE]) as writer:
        writer.add_unit(unit)
    return directory


def count_of(result: subprocess.CompletedProcess[str]) -> int:
    assert result.returncode == 0, f"exit {result.returncode}: {result.stderr[-300:]}"
    assert re.fullmatch(r"\d+\n", result.stdout) is not None, "the search printed more than a number"
    return int(result.stdout)


def no_canary_in(result: subprocess.CompletedProcess[str]) -> bool:
    return lib_canary() not in result.stdout and lib_canary() not in result.stderr


# -- the helper test against a real index ------------------------------------------------------


def test_the_search_finds_the_canary_in_a_real_index_only_as_utf32le(tmp_path: Path) -> None:
    index = write_index(tmp_path / "work" / "7" / "index", f"Merkzeichen {lib_canary()}XQ Ende")
    chr_files = sorted(index.glob("u*.chr"))
    assert len(chr_files) == 1

    wide = run_search("canary_hits", "utf32le", (tmp_path / "work").as_posix())
    narrow_chr = run_search("canary_hits", "utf8", chr_files[0].as_posix())
    narrow_index = run_search("canary_hits", "utf8", index.as_posix())

    assert count_of(wide) >= 1
    # The ASCII search on the same .chr file finds nothing: one encoding alone would prove nothing.
    assert count_of(narrow_chr) == 0
    # The header and the other columns carry no text either.
    assert count_of(narrow_index) == 0
    assert all(no_canary_in(result) for result in (wide, narrow_chr, narrow_index))


def test_counter_check_an_index_without_the_canary_gives_no_hit(tmp_path: Path) -> None:
    index = write_index(tmp_path / "index", "Merkzeichen ohne Kanarie Ende")

    assert count_of(run_search("canary_hits", "utf32le", index.as_posix())) == 0
    assert count_of(run_search("canary_hits", "utf8", index.as_posix())) == 0


def test_the_utf8_search_finds_plain_bytes_and_the_utf32le_search_does_not(tmp_path: Path) -> None:
    (tmp_path / "answer.json").write_bytes(b'{"x": "' + lib_canary().encode() + b'"}')

    plain = run_search("canary_hits", "utf8", tmp_path.as_posix())
    wide = run_search("canary_hits", "utf32le", tmp_path.as_posix())

    assert count_of(plain) == 1
    assert count_of(wide) == 0
    assert no_canary_in(plain)
    assert no_canary_in(wide)


def test_the_utf32le_pattern_matches_the_codec_of_python() -> None:
    """Counter check with another pattern: Python's codec instead of printf in the shell."""
    result = run_search("canary_utf32le", lib_canary())
    expected = "".join(f"\\x{byte:02x}" for byte in lib_canary().encode("utf-32-le"))

    assert result.returncode == 0
    same = result.stdout == expected
    assert same, "the UTF-32LE pattern of ci/hints.sh differs from the codec"


def test_a_missing_root_is_an_error_and_never_a_zero(tmp_path: Path) -> None:
    result = run_search("canary_hits", "utf32le", (tmp_path / "missing").as_posix())

    assert result.returncode != 0
    assert result.stdout == ""


def test_an_unknown_encoding_and_a_canary_outside_capitals_and_digits_are_refused(tmp_path: Path) -> None:
    assert run_search("canary_hits", "latin1", tmp_path.as_posix()).returncode != 0
    assert run_search("canary_hits", "utf32le", tmp_path.as_posix(), canary="ab'c").returncode != 0


def test_hits_outside_held_jobs_are_counted_and_inside_them_are_not(tmp_path: Path) -> None:
    root = tmp_path / "volume"
    write_index(root / "work" / "11" / "index", f"Merkzeichen {lib_canary()} Ende")
    write_index(root / "work" / "12" / "index", f"Merkzeichen {lib_canary()} Ende")
    (root / "state.db").parent.mkdir(parents=True, exist_ok=True)
    (root / "state.db").write_bytes(b"x" + lib_canary().encode() + b"y")

    held_both = run_search("canary_outside", root.as_posix(), "11 12")
    held_one = run_search("canary_outside", root.as_posix(), "11")
    held_none = run_search("canary_outside", root.as_posix(), "")
    # 112 shares the digits of 11 and 12 but is another job.
    held_other = run_search("canary_outside", root.as_posix(), "112")

    assert count_of(held_both) == 1  # state.db
    assert count_of(held_one) == 2  # state.db and job 12
    assert count_of(held_none) == 3
    assert count_of(held_other) == 3
    assert all(no_canary_in(result) for result in (held_both, held_one, held_none, held_other))


# -- static checks of the script ----------------------------------------------------------------


def code_lines(source: str) -> list[str]:
    return [line for line in source.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def script_problems(source: str) -> list[str]:
    """The contract of ci/hints.sh, read from its text."""
    lines = code_lines(source)
    code = "\n".join(lines)
    problems = []
    if not source.startswith("#!/usr/bin/env bash\n"):
        problems.append("no shebang")
    if "set -euo pipefail" not in lines:
        problems.append("no strict mode")
    if not re.search(r'^\. "\$\(dirname "\$0"\)/lib\.sh"$', code, re.MULTILINE):
        problems.append("does not source ci/lib.sh")
    if "|| true" in code:
        problems.append("a failure is swallowed with || true")
    if "grep -r -c -a -P" not in code:
        problems.append("no UTF-32LE search with grep -r -c -a -P")
    if "grep -r -c -a -F" not in code:
        problems.append("no UTF-8 search with grep -r -c -a -F")
    if code.count("hints/seen") < 2:
        problems.append("hints/seen is not asked twice (initiator and stranger)")
    if "hintsPending" not in code:
        problems.append("the 409 answer is not checked for hintsPending")
    for status in ("409", "200", "202", "404"):
        if f'= "{status}"' not in code:
            problems.append(f"no check of status {status}")
    if "HintType.php" not in code:
        problems.append("the hint words are not read from HintType.php")
    if "HINTS_SOURCE_ONLY" not in code:
        problems.append("the search functions cannot be loaded alone")
    guard = code.find("HINTS_SOURCE_ONLY")
    lib = code.find('. "$(dirname "$0")/lib.sh"')
    if guard != -1 and lib != -1 and guard > lib:
        problems.append("the source only guard comes after ci/lib.sh")
    for line in lines:
        if "grep" in line and "${CANARY" in line and not re.search(r"grep [^|]*-[a-zA-Z]*[cq]", line):
            problems.append("a canary grep prints lines instead of counts")
    problems.extend(order_problems(lines))
    return problems


def order_problems(lines: list[str]) -> list[str]:
    """The positive control during review comes before every search after purge."""
    calls = [(i, line) for i, line in enumerate(lines) if re.search(r"\$\(canary_(hits|outside) ", line)]
    positive = [i for i, line in calls if "positive control" in line]
    negative = [i for i, line in calls if "positive control" not in line and "canary_outside" in line]
    problems = []
    if not positive:
        problems.append("no positive control of the volume search")
    if not negative:
        problems.append("no volume search after purge")
    if positive and negative and max(positive) > min(negative):
        problems.append("a search after purge runs before the positive control")
    return problems


def test_hints_sh_keeps_its_contract() -> None:
    assert script_problems(HINTS.read_text(encoding="utf-8")) == []


def test_hints_sh_writes_the_marker_file_of_canary_sh() -> None:
    assert "hints-ok" in HINTS.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("set -euo pipefail", "set -eu", "no strict mode"),
        ("grep -r -c -a -P", "grep -r -a -P", "no UTF-32LE search with grep -r -c -a -P"),
        ("hintsPending", "hintsWaiting", "the 409 answer is not checked for hintsPending"),
        ('= "409"', '= "400"', "no check of status 409"),
        ('= "404"', '= "403"', "no check of status 404"),
        ("HintType.php", "Hints.txt", "the hint words are not read from HintType.php"),
    ],
)
def test_self_the_contract_check_fires_on_a_falsified_copy(old: str, new: str, expected: str) -> None:
    source = HINTS.read_text(encoding="utf-8")
    assert old in source

    assert expected in script_problems(source.replace(old, new))


def test_self_the_contract_check_fires_on_a_swallowed_failure() -> None:
    source = HINTS.read_text(encoding="utf-8").replace("set -euo pipefail\n", "set -euo pipefail\nfalse || true\n", 1)

    assert "a failure is swallowed with || true" in script_problems(source)


def test_self_the_order_check_fires_when_the_negative_search_comes_first() -> None:
    lines = [
        'outside=$(canary_outside "${ROOT}" "${HELD}" docker exec c)',
        'hits=$(canary_hits utf32le "${dir}" docker exec c) # positive control',
    ]

    assert order_problems(lines) == ["a search after purge runs before the positive control"]
    assert order_problems(list(reversed(lines))) == []


def test_self_a_canary_grep_without_count_is_found() -> None:
    source = HINTS.read_text(encoding="utf-8") + '\ngrep -r -a -F -- "${CANARY}" "${x}"\n'

    assert "a canary grep prints lines instead of counts" in script_problems(source)


# -- ci/canary.sh knows the index ---------------------------------------------------------------


def canary_problems(source: str) -> list[str]:
    code = "\n".join(code_lines(source))
    problems = []
    if "work/<job>/index" not in source:
        problems.append("the index is not named as exception")
    if 'HINTS_SOURCE_ONLY=1\n# shellcheck source=ci/hints.sh\n. "${CI_DIR}/hints.sh"' not in source:
        problems.append("the search is not loaded from ci/hints.sh")
    if "grep -r -c -a -P" in code or "canary_utf32le() {" in code:
        problems.append("the search is copied instead of loaded")
    if '[ -s "${CI_OUT}/hints-ok" ]' not in code:
        problems.append("the marker of ci/hints.sh is not asked for")
    if "grep -q 'oc_pii_job_hints' \"${PII_DUMP}\"" not in code:
        problems.append("oc_pii_job_hints is not checked by name")
    if "$(canary_outside " not in code:
        problems.append("no volume search after the last purge")
    if "utf32le" not in source:
        problems.append("UTF-32LE is not named")
    return problems


def test_canary_sh_names_the_index_and_runs_the_volume_search_of_hints_sh() -> None:
    assert canary_problems(CANARY_SH.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("work/<job>/index", "work/<job>/idx", "the index is not named as exception"),
        ("ci/out/hints-ok is missing", "ci/out/x is missing", None),
        ('"${CI_OUT}/hints-ok"', '"${CI_OUT}/other"', "the marker of ci/hints.sh is not asked for"),
        ('. "${CI_DIR}/hints.sh"', '. "${CI_DIR}/search.sh"', "the search is not loaded from ci/hints.sh"),
        ("grep -q 'oc_pii_job_hints'", "grep -q 'oc_pii_jobs'", "oc_pii_job_hints is not checked by name"),
    ],
)
def test_self_the_canary_check_fires_on_a_falsified_copy(old: str, new: str, expected: str | None) -> None:
    source = CANARY_SH.read_text(encoding="utf-8")
    assert old in source
    mutated = source.replace(old, new)

    if expected is None:
        # Only the message changed: the check still sees the marker.
        assert "the marker of ci/hints.sh is not asked for" not in canary_problems(mutated)
    else:
        assert expected in canary_problems(mutated)


def test_self_a_copied_search_in_canary_sh_is_found() -> None:
    mutated = CANARY_SH.read_text(encoding="utf-8") + '\ncounts=$(grep -r -c -a -P -- "${p}" "${VOLUME}")\n'

    assert "the search is copied instead of loaded" in canary_problems(mutated)


def test_canary_sh_counts_the_copies_of_hints_sh() -> None:
    match = re.search(r'^EXPECTED_COPIES="\$\{EXPECTED_COPIES:-(\d+)\}"$', CANARY_SH.read_text(encoding="utf-8"), re.M)

    assert match is not None
    assert int(match.group(1)) == 6 * 2 + 3
