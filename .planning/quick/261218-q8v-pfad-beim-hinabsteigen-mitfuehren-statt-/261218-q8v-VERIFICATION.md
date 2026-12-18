---
phase: quick-261218-q8v + quick-261218-smu
verified: 2026-12-18
status: passed
score: 7/7 checks, 2 open items honestly stated
---

# Verification q8v + smu (HEAD 11d543c)

Status: PASSED. All numbers below were measured in this run, not taken from the summaries.

1. walk(): getpath only in the fallback. `grep getpath office.py`: code calls at line 493 (the `key is None` fallback in `_steps`) and line 623 (root of each part in `_units`). Comments aside, walk itself has exactly one. `_step_key` returns None only for node kinds other than element, comment and PI (entity nodes). parse_part rejects DOCTYPE and ENTITY (xmlcheck.py, `_DECLARATIONS`) and sets `resolve_entities=False`. Tests `test_a_doctype_is_refused...` and `test_an_undeclared_entity_is_refused...` pass. The source gate test passes.
2. Four anchor properties exist in `check_anchors` (test_index_office_paths.py): form (`getpath(node) == anchor.path` against the table element), membership (XPath hit is that element), content (`text[offset] == char`), tail run (offsets 0..n-1, joined equals .tail, closing-tag order, coverage). I seeded faults myself in a scratch script, not in the repo: offset+1 detected (content); tail anchor shifted by a sibling detected (run); text path moved to another element detected; non-canonical path detected. I also seeded two faults into `_Walker._steps` itself (index off by one; children rotated): both detected. Baseline hard_siblings: checked 4358, tails 2721, anchors 5580, 7 aliased. Detected under pytest: 71 passed (paths + display).
3. Parity probe: `files=58 units=123 anchors=20959 differences=0`, control ok, rc 0. The GAP line was printed (no corpus dir). Bench (process_time, quiet machine): prefixed 2500/5000/10000/20000 = 0.03/0.06/0.14/0.30 s; default-ns 0.03/0.05/0.12/0.30 s; factor per doubling 1.5 to 2.67 (about 2, linear). The new numbers match the summary (0.30 s). The old 5.34 s I did NOT re-measure (it needs the old code); it is plausible, since the RED run reported 5.36 s and the display test bound is 3.0 s.
4. smu: a fake tracked file `ci/zoo/files/unexplained_probe.docx`, put into a COPY of the index via GIT_INDEX_FILE and `update-index --cacheinfo` (no working tree write, real index untouched, `git status` clean), turns the gate red (3 failed, 43 passed; the two control tests also go red because the probe is in the real list, as the summary says). With real data `unexplained == []`. Forged pins (empty, uppercase, short, size 0, bool) call `unexplained` directly: each leaves docx_cropped_image.docx unexplained and is listed as forged. Struck pins leave all three files unexplained. Full-path comparison confirmed by the control test (passes).
5. Gates: ruff check "All checks passed!"; ruff format "216 files already formatted"; pyright (FORCE_VERSION=latest, via uv) "0 errors, 0 warnings, 0 informations"; vulture no output.
6. Frozen: stage_b_neutral.pdf sha256 d512cd95...3389, 27425 bytes. Diff d996cb3..HEAD under ci/ names only `ci/zoo/recipes/stage_b.md`; manifest.stage_b.json, classes.json and check_manifest.py are untouched. Working tree clean.
7. Full suite `-m "not container"`: 5 failed, 3701 passed, 116 skipped, 169 deselected. The 5 failures are exactly the 5 in test_container_zoo_build.py (stage A, plan 04-10). The diff shows a mismatch of the stage A fragment and keys (pdf_page_labels / pdf_struct_plain). That test file does not reference stage_b. The stage A recipe and manifest were last touched by 04-10 commits, not today. Not caused today.

## Open items

- AR-q8v-01 (two prefixes on one URI): honestly stated, pre-existing. Confirmed: the oracle counts `aliased_miss 7` in hard_siblings, and the pin test documents it. Acceptable as a recorded residual risk. It is a real product risk (redaction at the wrong element in a crafted file), so it should remain a tracked item with an owner, not just a test docstring. WARNING level, no blocker for these quicks.
- Real corpus DOCX/ODT absent from the parity probe: honestly stated (GAP line printed). Acceptable because 58 files with 20959 anchors, including three hard cases, show 0 differences. Before a release it should run once with `--corpus`. WARNING level.

## Notes

- Minor: the smu gate loses its guard against a new file added and pinned in the same commit. The summary and the recipe say so openly, and the other pin tests compensate.
- The 5.34 s baseline was not independently re-measured; the 17.8x factor rests on the summary's old numbers.
