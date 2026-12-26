"""No COM call of the stage B producer takes a path expression directly (quick 261218-ol6).

Windows PowerShell 5.1 hands the result of ``Join-Path`` on as a PSObject around the
string. ``GetType().FullName`` says ``System.String``, yet ``-is [psobject]`` is True, and
a Word COM method that gets that wrapper as a path never returns. Measured on this
producer machine on 2026-12-18: ``SaveAs2((Join-Path $dir 'red.docx'), 16)`` did not come
back within 30 s and wrote no file, while the identical build whose path went through a
function with ``[string] $Path`` saved 23083 bytes in 5.3 s. The PDF half of the producer
kept working all day for exactly that reason: ``Export-Pdf`` declares ``[string] $Path``,
so its binder converts and Word sees a bare string.

This module is the static gate against that class of fault coming back. It reads the
producer as text and never runs it, so it runs on Linux in CI as well, where no Word and
no PowerShell exist. It is text, not runtime, and it is deliberately narrow; what it does
NOT catch is named in ci/zoo/recipes/stage_b.md and must be read before anybody relies on
it. It does not replace the wall clock limit per class: that one catches the symptom of
any cause, this one catches one cause. Both stay.

The counter check does not use the pattern of the implementation (Owner rule): every
search here is proved on a sample line that stands in this file and must be hit. A gate
that silently matches nothing is worse than no gate.
"""

import re

from tests.conftest import REPO_ROOT

BUILDER = REPO_ROOT / "ci" / "zoo" / "build_windows.ps1"

# The COM methods of this producer that take a path as an argument. A class that reaches
# for Documents.Open, SaveAs, Shapes.AddPicture, AddOLEObject or Chart.Export walks past
# this gate: whoever adds one adds its name here too.
PATH_METHODS = (".SaveAs2(", ".AddPicture(", ".ExportAsFixedFormat(")
# The three wrappers that are allowed to carry such a call, each with [string] $Path.
WRAPPERS = ("Save-ZooDocx", "Add-ZooPicture", "Export-Pdf")
# The raw form this gate exists for, as it stood in the producer until 2026-12-18. It is
# the positive control and may never be reachable code of the producer again.
RAW_SAMPLE = "        $doc.SaveAs2((Join-Path $Out $file), $wdFormatXMLDocument)"
# A line of the fixed form, so the gate is proved not to hit everything it is shown.
FIXED_SAMPLE = "        Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)"


def code_lines() -> list[tuple[int, str]]:
    """The numbered lines of the producer without comment lines and without doc blocks.

    The prose of this producer names SaveAs2 and AddPicture several times, in the comment
    header, in the inline notes and in the steps of every class record. Counting those
    would make this gate worthless: its own documentation would feed it. Only PowerShell
    code lines are handed on, so the gate measures the code and nothing else.
    """
    out: list[tuple[int, str]] = []
    in_block = False
    for number, line in enumerate(BUILDER.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if in_block:
            if "#>" in stripped:
                in_block = False
            continue
        if stripped.startswith("<#"):
            in_block = "#>" not in stripped
            continue
        if stripped.startswith("#"):
            continue
        out.append((number, line))
    return out


def wrapper_spans() -> dict[str, range]:
    """The line range of each wrapper function, read out of the code, not guessed."""
    lines = code_lines()
    spans: dict[str, range] = {}
    for name in WRAPPERS:
        start = next((n for n, text in lines if re.match(rf"^function\s+{re.escape(name)}\s*\{{", text)), None)
        assert start is not None, f"the producer declares no function {name}"
        depth = 0
        end = None
        for number, text in lines:
            if number < start:
                continue
            depth += text.count("{") - text.count("}")
            if depth == 0 and number > start:
                end = number
                break
        assert end is not None, f"the function {name} is never closed"
        spans[name] = range(start, end + 1)
    return spans


def test_the_gate_hits_the_raw_form_it_exists_for() -> None:
    """Positive control: the search really matches the form that hung on 2026-12-18."""
    assert any(method in RAW_SAMPLE for method in PATH_METHODS)
    assert "Join-Path" in RAW_SAMPLE


def test_the_gate_does_not_hit_the_fixed_form() -> None:
    """Counter control: the search does not simply match every line it is shown."""
    assert not any(method in FIXED_SAMPLE for method in PATH_METHODS)


def test_the_comment_filter_really_drops_prose() -> None:
    """The filter is proved on the producer: its prose names these methods, its code less.

    Without the filter the raw text carries more hits than the code does, so a count over
    the raw text would be fed by the documentation of the producer itself.
    """
    raw = BUILDER.read_text(encoding="utf-8").splitlines()
    raw_hits = sum(1 for line in raw if "SaveAs2" in line)
    code_hits = sum(1 for _, line in code_lines() if "SaveAs2" in line)
    assert code_hits < raw_hits
    assert code_hits > 0


def test_every_path_com_call_stands_inside_a_wrapper() -> None:
    """No code line outside the three wrappers hands a path into a COM method."""
    spans = wrapper_spans()
    strays = [
        f"line {number}: {line.strip()}"
        for number, line in code_lines()
        if any(method in line for method in PATH_METHODS) and not any(number in span for span in spans.values())
    ]
    assert not strays, "COM path call outside the wrappers: " + " | ".join(strays)


def test_each_wrapper_carries_exactly_one_path_com_call() -> None:
    """A wrapper that lost its call would leave the gate green over dead code."""
    spans = wrapper_spans()
    numbered = dict(code_lines())
    for name, span in spans.items():
        hits = [n for n in span if any(method in numbered.get(n, "") for method in PATH_METHODS)]
        assert len(hits) == 1, f"{name} carries {len(hits)} path COM calls, expected exactly one"


def test_the_parent_run_refuses_an_open_word_before_it_asks_for_com() -> None:
    """T-04-128: with a Word or Excel already open nothing starts and no option is touched."""
    code = [text for _, text in code_lines()]
    asked = next(n for n, text in enumerate(code) if text.startswith("$before = @(Get-Process -Name WINWORD, EXCEL"))
    opened = next(n for n, text in enumerate(code) if text.startswith("$parentWord = Open-ZooWord"))
    repaired = next(n for n, text in enumerate(code) if text.startswith("Restore-ZooOptions"))

    refusing = [n for n, text in enumerate(code) if re.match(r"if \(\$before\.Count -gt 0\) \{ throw ", text)]

    assert len(refusing) == 1
    assert asked < refusing[0] < min(repaired, opened)


def test_every_wrapper_declares_a_string_path() -> None:
    """The conversion happens at the binder, so the binder must be told the type."""
    numbered = dict(code_lines())
    for name, span in wrapper_spans().items():
        body = "\n".join(numbered.get(n, "") for n in span)
        assert re.search(r"param\(.*\[string\]\s*\$Path", body, re.S), (
            f"the wrapper {name} does not declare [string] $Path, so its binder converts nothing"
        )
