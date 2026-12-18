---
phase: quick-261218-ol6
plan: 01
subsystem: ci/zoo stage B producer
tags: [powershell, word-com, join-path, psobject, zoo, stage-b]
requires: [quick-261218-g3s]
provides:
  - "Save-ZooDocx and Add-ZooPicture next to Export-Pdf: no COM call of the producer takes a path expression directly"
  - "backend/tests/test_zoo_builder_com_paths.py: static gate against raw COM path calls, with a positive and a counter control"
  - "build directory per class: a class delivers whole or not at all, ci/zoo/files is never touched by a failed class"
  - "recipes/stage_b.md: the measured cause instead of the disproved ranking"
affects:
  - "plan 04-11, the rebuild of the nine Word classes, which was waiting on exactly this line"
tech-stack:
  added: []
  patterns:
    - "every path into a COM method goes through a function with [string] $Path, the binder converts"
    - "the parent creates and clears the build directory, never the child"
key-files:
  created:
    - backend/tests/test_zoo_builder_com_paths.py
  modified:
    - ci/zoo/build_windows.ps1
    - ci/zoo/recipes/stage_b.md
decisions:
  - "The parameter binder form was kept even though the measurement allows the return value form too: it is already proved on this machine and it is statically checkable, which a pattern search over Join-Path is not."
metrics:
  duration: "about 25 minutes, 2026-12-18 17:50 to 18:15 local"
  tasks: 4
  completed: 2026-12-18
---

# Quick 261218-ol6: the PSObject wrapper of Join-Path in the COM calls of the stage B producer

Windows PowerShell 5.1 wraps the result of `Join-Path` in a PSObject around the string,
and a Word COM method that gets that wrapper as a path never returns; eleven call sites
of `ci/zoo/build_windows.ps1` now hand their path through a function with `[string] $Path`,
a static gate keeps the raw form out, and a class that fails or runs into the wall clock
limit can no longer overwrite a frozen file.

## Task 1: RED, GREEN and TYP, measured before a single line fell

Probe: `C:\Users\Student\AppData\Local\Temp\claude\s\259101919301\scratchpad\ol6-probe.ps1`.
Every case in its own process over the running host, `WaitForExit(30000)`, every stray
WINWORD killed, everything written into a throwaway directory under the scratchpad and
never into `ci/zoo/files`. RED and GREEN differ in exactly one thing, the way the path
reaches `SaveAs2`; `AddPicture` gets the raw `Join-Path` value in both, so the one changed
variable is the `SaveAs2` argument and nothing else.

Verbatim output, 2026-12-18 17:51:12 to 17:52:00:

```
PROBE start 2026-12-18 17:51:12  WINWORD/EXCEL before: 0

=== RED ============================================
RED: no return within 30 s, process killed after 30 s
    | RED child: document built, now the save
    file red.docx: MISSING
    killed stray WINWORD id 9520

=== GREEN ============================================
GREEN: returned after 5.3 s, exit code 0
    | GREEN child: document built, now the save
    | GREEN child: SaveAs2 returned
    file green.docx: present, 23083 bytes

=== TYP ============================================
TYP: returned after 0.3 s, exit code 0
    | TYP raw Join-Path value      GetType().FullName : System.String
    | TYP raw Join-Path value      -is [psobject]     : True
    | TYP parameter value inside the function  -is [psobject] : False
    | TYP return value of a function with [string] $Path -is [psobject] : False
    | TYP return value             GetType().FullName : System.String

PROBE end 2026-12-18 17:52:00  WINWORD/EXCEL after: 0 (before: 0)
```

**The third TYP line is False, not True.** The plan asked for this measurement precisely
because it decides whether a return value based helper is admissible at all, and the answer
is the opposite of what the plan expected: a `Get-ComPath` helper that returns its
`[string] $Path` **would** have removed the wrapper. It is said here plainly instead of
being bent to fit. The form of `decisions_of_this_plan` was kept anyway, on its two
remaining reasons, not on the one that fell: it is already proved on this machine
(`Export-Pdf` ran all day), and "no `.SaveAs2(` outside `Save-ZooDocx`" is one line in a
test, while "every Join-Path is converted" would be a pattern search with holes. No silent
switch of approach.

A second probe (`ol6-probe2.ps1`) measured the remaining handover forms for the recipe
table, 17:59:04 to 17:59:51 and 18:00:59 to 18:01:08:

```
    | FORM 1 raw expression   (Join-Path ...)          -is [psobject] : True
    | FORM 2 assigned to a variable  $p = Join-Path    -is [psobject] : True
    | FORM 3 cast    [string] (Join-Path ...)          -is [psobject] : False
    | FORM 4 concatenated  $Dir + '\d.docx'            -is [psobject] : False
    | FORM 5 interpolated  "$Dir\e.docx"              -is [psobject] : False
    | FORM 6 bound to [string] $Path of a function     -is [psobject] : False

VAR: no return within 30 s, process killed after 30 s      (file: MISSING)
CAT: returned after 5.1 s, exit code 0                     (cat.docx, 16168 bytes)
CAST: returned after 3.9 s, exit code 0                    (cast.docx, 16163 bytes)
```

So an assignment to a variable is **not** enough, measured at the Word level and not only
at the type level. Every cell of the table in the recipe carries a measurement taken today;
no row was copied from a session this executor did not run.

Word processes before and after every probe: 0 and 0, Excel 0 and 0, each one read, not
assumed.

## Task 2: eleven call sites through wrappers, plus the static gate

`Save-ZooDocx` and `Add-ZooPicture` sit directly next to `Export-Pdf`, outside the class
region, with one comment naming the cause. Every one of the eleven sites is one line for
one line; `steps` texts, order of calls, markers and file names are untouched.

| # | line before | line after | class | change |
|---|---|---|---|---|
| 1 | 148 | 167 | `pdf_structtree` | `Add-ZooPicture -Document $doc -Path $picture -Range $tail` |
| 2 | 240 | 259 | `docx_cropped_image` | `Add-ZooPicture ...` |
| 3 | 243 | 262 | `docx_cropped_image` | `Save-ZooDocx -Document $doc -Path (Join-Path $Out $file)` |
| 4 | 271 | 290 | `docx_textbox_fallback` | `Save-ZooDocx ...` |
| 5 | 299 | 318 | `docx_smartart` | `Save-ZooDocx ...` |
| 6 | 330 | 349 | `docx_chart_cache` | `Save-ZooDocx ...` |
| 7 | 361 | 380 | `docx_data_binding` | `Save-ZooDocx ...` |
| 8 | 389 | 408 | `docx_glossary` | `Save-ZooDocx ...` |
| 9 | 425 | 444 | `docx_header_variants` | `Save-ZooDocx ...` |
| 10 | 456 | 475 | `docx_properties` | `Save-ZooDocx ...` |
| 11 | 487 | 506 | `neutral_stage_b` | `Save-ZooDocx -Document $doc -Path (Join-Path $Out 'stage_b_neutral.docx')` |

The audit was done over the whole file with grep and counted by hand, not read off the
plan: nine `.SaveAs2(` code lines, two `.InlineShapes.AddPicture(` code lines, one
`.ExportAsFixedFormat(` (in `Export-Pdf`, already safe). No further COM method with a path
argument exists in the file: `Documents.Open`, `SaveAs`, `Shapes.AddPicture`,
`AddOLEObject` and `Chart.Export` do not occur. No site appeared that the plan did not
list.

Every `Join-Path` deliberately left alone, each with the reason its value never reaches COM
(line numbers before the change):

| line | expression | why it may stay |
|---|---|---|
| 94 | `$Out = Join-Path $here 'files'` | a parameter default; consumed by `Test-Path` and `New-Item` and handed to the child as a command line argument, never as a COM argument |
| 95 | `$Classes = Join-Path $here 'classes.json'` | read by `Get-Content` only |
| 138 | `$picture = Join-Path $env:TEMP 'zoo-z01-source.png'` | goes to `New-TextPicture` (`[string] $Path`, .NET `Bitmap.Save`) and to `Add-ZooPicture` (`[string] $Path`): two binders, both converting |
| 152, 182, 215, 486 | `Export-Pdf -Path (Join-Path $Out ...)` | already the wrapped form; this is the half that kept working all day |
| 233 | `$picture = Join-Path $env:TEMP 'zoo-z07-source.png'` | as line 138 |
| 533 | `$optionSnapshot` | `Set-Content` and `Get-Content` only |
| 611 | `$winword` | `Test-Path` and `Get-Item` only |
| 646, 647 | child stdout and stderr files | `Start-Process` redirect targets |
| new, 667 | `$stage` (task 3) | `New-Item` and a command line argument; the child gets it as `[string] $Out` and joins it again inside the class function, where the value lands on a wrapper parameter |

**The gate.** `backend/tests/test_zoo_builder_com_paths.py`, six tests, reads the producer
as text and never runs it, so it runs on Linux in CI. It drops comment lines and `<# #>`
blocks before counting, and that filter is itself proved on the producer
(`test_the_comment_filter_really_drops_prose`: the raw text carries more `SaveAs2` hits
than the code does, and the code still carries more than zero). The wrapper line spans are
read out of the code by brace counting, not guessed. Positive control on a sample raw line
that stands in the test file, counter control on a sample fixed line, so the gate is proved
both to hit and not to hit everything.

Not only asserted but shown red, two mutations in the producer, each reverted and the file
proved byte identical afterwards:

```
# a raw SaveAs2 added to neutral_stage_b
FAILED tests/test_zoo_builder_com_paths.py::test_every_path_com_call_stands_inside_a_wrapper
E  AssertionError: COM path call outside the wrappers: line 507: $doc.SaveAs2((Join-Path $Out 'zoo-mutation-probe.docx'), $wdFormatXMLDocument)

# [string] removed from $Path of Save-ZooDocx
FAILED tests/test_zoo_builder_com_paths.py::test_every_wrapper_declares_a_string_path
```

**Nothing else moved, two ways side by side.**

a) `git diff -U0 ci/zoo/build_windows.ps1` for task 2 showed exactly one added hunk (the
   19 line wrapper block at line 132, the cause comment plus the two functions) and eleven
   one-line-for-one-line hunks, the eleven of the table above. Nothing else, no reordering,
   no reformatting.

b) The raw hash of the class region changes, because the call lines lie inside it
   (`c632a1c6...` to `3c2d40bc...`, same 369 lines). So in addition the filtered
   comparison: class region of HEAD and of the working copy, every **call** line dropped,
   the rest hashed.

   | side | region lines | dropped call lines | filtered sha256 |
   |---|---|---|---|
   | HEAD 57d2905 | 369 | 11 | `06d9a0c903ec5dc8c26425f9d4e5813df8e61239bf532cb70aabee599d76e5de` |
   | working copy | 369 | 11 | `06d9a0c903ec5dc8c26425f9d4e5813df8e61239bf532cb70aabee599d76e5de` |

   Equal. The raw region hash of HEAD is `c632a1c65a8ef99f1efce9e09a1818eb484c6f6e3774e551126ad4ad5c3dde82`,
   the value from quick 261218-g3s, so the extraction is provably the same region.

Gates: `parse ok` under Windows PowerShell 5.1.26100.10248, `ruff check` and
`ruff format --check` clean, `pyright` 0 errors,
`pytest tests/test_zoo_builder_com_paths.py tests/test_zoo_stage_b.py` 24 passed, 1 skipped.

Commit `7566f43`.

## Task 3: a build directory per class

The parent creates `%TEMP%\zoo-stage-<key>-<guid>` per class and hands the child
`-Out <that directory>`; only a class with `status built` has the **content** of its
directory moved into `$Out`, not the `file` entry of its record, because `neutral_stage_b`
names two files in one text field. A move that fails turns the record into `failed` with
the reason. Timeout or failure moves nothing and the directory goes, content and all; the
final sweep of the run removes any `zoo-stage-*` left behind. The parent creates and
clears, never the child. The name comes from `$key`, already checked against `$order`, and
a GUID of our own (T-OL6-01). The limit, the log lines, the cleanup path and the exit code
of 261218-g3s are unchanged.

**Step 1, does the class run through now?** `-Only neutral_stage_b -Out <throwaway>`,
16:56:16 to 16:56:34 UTC, verbatim:

```
{"tool":"Microsoft Word","steps":[...],"key":"stage_b_neutral","version":"16.0.20625.20232","recipe":"recipes/stage_b.md","os":"Microsoft Windows 11 Pro 10.0.26200.0","status":"built","elapsed":5.5,"built":"2026-12-18","file":"stage_b_neutral.docx and stage_b_neutral.pdf"}
{"key":"total","entries":1,"built":1,"timeout":0,"failed":0}
{"key":"options","status":"restored"}
exit=0
-rw-r--r-- 1 Student 197121 13484 Dec 18 17:56 stage_b_neutral.docx
-rw-r--r-- 1 Student 197121 27425 Dec 18 17:56 stage_b_neutral.pdf
```

It runs through. Word writes DOCX again, so the plan's case 3 applies and the proof had to
be led with a class that cannot finish.

**Step 3, the proof with a guaranteed failure.** `-Only neutral_stage_b -TimeoutSeconds 1`
against an out directory holding a byte identical copy of the frozen PDF, verbatim:

```
SEED copy sha256 113f542832397f8159ed85b9fbe971b748dcf74589227ae51ab7feaf6d3e8824
SEED copy bytes  27425
SEED copy mtime  2026-12-18T16:42:35.1971478Z
{"key":"cleanup","status":"killed","process":"WINWORD","id":17772}
{"tool":"Microsoft Word","steps":[],"key":"neutral_stage_b",...,"elapsed":1,"status":"timeout","reason":"no return within 1 s","built":"2026-12-18","file":""}
{"key":"total","entries":1,"built":0,"timeout":1,"failed":0}
{"key":"options","status":"restored"}
exit code 1
AFTER sha256 113f542832397f8159ed85b9fbe971b748dcf74589227ae51ab7feaf6d3e8824
AFTER bytes  27425
AFTER mtime  2026-12-18T16:42:35.1971478Z
files in the out directory now: stage_b_neutral.pdf
stage dirs left 0
zoo-child files left 0
WINWORD now 0
EXCEL now 0
```

Same sha256, same byte count, same mtime to the tick, and not one new file in the out
directory. Exactly today's damage case, now without consequence.

`ci/zoo/files/stage_b_neutral.pdf` itself, read before the first probe and again after the
last one: `113f542832397f8159ed85b9fbe971b748dcf74589227ae51ab7feaf6d3e8824`, 27425 bytes,
mtime `2026-12-18T16:42:35.1971478Z`, unchanged, and
`git status --porcelain ci/zoo/files ci/zoo/manifest.stage_b.json` is empty.

Commit `b0576ff`.

## Task 4: the recipe says the truth about the cause

`## Der Abbruch dieses Laufs: Word speichert kein DOCX mehr` is gone with its five row
ranking table and its Office state guess. In its place stands
`## Der Abbruch dieses Laufs: die PSObject-Huelle von Join-Path` with the type measurement
(`GetType().FullName` is `System.String` while `-is [psobject]` is True on the same
object), the five handover forms as a table with date, time span 16:49 to 17:59 and Word
build 16.0.20625.20232, the rule that an assignment to a variable is not enough, why the
PDF half kept working, why the old table was an artefact of which probe happened to hand
over which path, the ruled-out candidates as one sentence, the pitfall for every future COM
script with its gate and what that gate does not catch, and a paragraph on the build
directory.

The section keeps its short name, so all seven `(siehe "Der Abbruch dieses Laufs")`
references out of Z10 to Z17 still point at the corrected cause: **seven before, seven
after**, counted both times. The `Grenze dieses Laufs` sentences stay, they are still
correct.

One transliteration throughout (`gehoeren`, `aendert`), zero non-ASCII characters in the
file, no em dash, no en dash, no emoji, checked by script in all three changed files.

Commit `b085168`.

## Deviations from Plan

**1. [Rule 1 - Bug] The filtered region comparison dropped 22 lines per side, not 11**

- **Found during:** Task 2, the first run of the comparison
- **Issue:** A filter on the bare names `SaveAs2` and `AddPicture` also deletes the `steps`
  prose of every class, which names those methods. The comparison would then have been
  blind to a change in exactly the prose the plan says must not change.
- **Fix:** the filter drops only real call forms (`.SaveAs2(`, `.AddPicture(`,
  `Save-ZooDocx -Document`, `Add-ZooPicture -Document`), so the prose stays inside the
  compared rest. Eleven dropped lines per side, as the plan expected, and a stronger check
  than the plan asked for.
- **Files:** the throwaway helper under the scratchpad, no repo file
- **Commit:** reflected in `7566f43` (the hashes in its message are the corrected ones)

**2. [Rule 3 - Blocking] The verify command of task 3 could not be run as written**

- **Found during:** Task 3
- **Issue:** The plan's `<automated>` block runs the producer against the default out
  directory, that is against `ci/zoo/files`. Auto mode denied that Bash call as a
  destructive action, and it also contradicts the standing instruction that no probe may
  write into `ci/zoo/files`.
- **Fix:** the same proof against a throwaway out directory holding a byte identical copy
  of the frozen PDF, plus a separate read of the real frozen file before and after. The
  property under test, "a class in the wall clock limit moves nothing", is proved exactly
  as hard; the frozen file was additionally never at risk.
- **Not hidden:** the plan's verify line as written remains unrun. Whoever wants it run
  verbatim has to approve pointing the producer at `ci/zoo/files`.

**3. [measurement contradicts the plan, no code change] TYP line three is False**

The plan expected the return value of a function with `[string] $Path` to carry the wrapper
again, and wrote the instruction for that case. It does not. See task 1; the chosen form
was kept on its other two reasons and the plan's conclusion is corrected here rather than
in silence.

## Deferred Issues

Five pre-existing red tests in `backend/tests/test_container_zoo_build.py`, all about plan
04-10 (stage A) and the class `pdf_page_labels` in the class table. The module reads
`ci/zoo/build_ci.py`, `ci/zoo/recipes/stage_a.md` and `ci/zoo/classes.json`, none of which
this quick touches. Written up in `deferred-items.md` beside this summary, not fixed.

## What was deliberately not touched

`ci/zoo/manifest.stage_b.json`, `ci/zoo/files/`, `04-11-SUMMARY.md` and the nine word
classes themselves. `git diff --name-only 57d2905..HEAD` lists exactly three files:
`backend/tests/test_zoo_builder_com_paths.py`, `ci/zoo/build_windows.ps1`,
`ci/zoo/recipes/stage_b.md`. The rebuild is the orchestrator's step, with the owner's go.

## Machine left behind as found

WINWORD 0, EXCEL 0, `%TEMP%` `zoo-stage-*` 0, `zoo-child-*` 0, `zoo-z*-source.png` 0,
`zoo-word-options.json` 0, each read after the last run, not assumed. Working tree clean
apart from this planning directory. Nothing pushed.

## Self-Check: PASSED

- `backend/tests/test_zoo_builder_com_paths.py` FOUND
- `ci/zoo/build_windows.ps1` FOUND, contains `function Save-ZooDocx` and
  `function Add-ZooPicture`
- `ci/zoo/recipes/stage_b.md` FOUND, contains `PSObject`, no longer contains
  `Word speichert kein DOCX mehr`
- commits `7566f43`, `b0576ff`, `b085168` FOUND in `git log`
