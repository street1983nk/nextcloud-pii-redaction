---
phase: quick-261219-7j5
verified: 2026-12-19
status: gaps_found
score: 7/8 must-haves verified (1 WARNING, no BLOCKER)
gaps:
  - truth: "No real canary value appears in notes, log lines or recipe (T-04-04)"
    status: partial
    reason: "build_labels() writes notes.options = label_options(value), which contains the real canary (1:r/1/<canary>, 2:D/1/<canary>) into zoo-build.json. The comment above it says 'never a prefix value'."
    artifacts:
      - path: ci/zoo/build_ci.py
        issue: "line ~1096 'options': list(options) carries the canary; line ~1094 comment says the opposite"
    missing:
      - "Write a placeholder or only the option names into notes.options for pdf_page_labels"
---

# Verification: Z03 pdf_page_labels in stage A

Result: the lamp is green for the right reason. One small leak (WARNING) is open.

| # | Point | Status | Evidence |
|---|-------|--------|----------|
| 1 | page_label_prefixes() reads the declared form | VERIFIED | ci/zoo/proof.py 446-472: reads Root /PageLabels and walks it with _strings(keys=("/P",), skip=()). reader.page_labels is not called there. Fail-closed on any parser error. |
| 2 | Test separates declared from computed by exact equality | VERIFIED | test_zoo_class_proof.py: `declared == wanted`, `computed == [wanted[0]+"1"]`, `computed != declared`, no /PageLabels gives `[]` against pypdf `['1']`. No substring check. |
| 3 | skip parameter keeps the cycle guard and the parent cut | VERIFIED | _strings still has the `seen` id set and the depth > 64 stop. Default skip=PARENT_KEYS, so struct_alt and struct_text are unchanged. Positive control: test_the_parent_chain_of_the_structure_tree_stays_cut_after_the_label_repair. The cut is tested; the cycle guard is only untouched, with no dedicated new test. |
| 4 | Prefix gate needs 2 marker-bearing prefixes, exit 2 otherwise | VERIFIED | build_labels(): `if declared < 2: raise Refused`. declared counts raw_hit on page_label_prefixes() only. Refused ends the run with exit 2, per the existing contract. A pages < 2 gate and an empty-channel gate are also there. |
| 5 | notes carries a measured number | VERIFIED | notes.declared_prefix_hits = sum(...) and label_prefixes = len(prefixes). Computed from the file, not a constant. |
| 6 | The four edited tests are not weaker | VERIFIED | Edits in test_container_zoo_build.py: the key constant gains pdf_page_labels, and LABELS joins the union and the 13 -> 14 count. L-04 adds `declared_prefix_hits >= 2` as a new assert. No assert was removed or loosened. No new container marker. |
| 7 | No real canary in notes, log or recipe | PARTIAL (WARNING) | Log line (line_of) and recipe are clean: the recipe uses `<kanarie>`. But notes.options holds the real value (see gap). The canary value is in the diff only in manifest.stage_a.json, which is where markers belong. zoo-build.json is written to /out and the workflow does not upload it as an artifact, so the practical exposure is low. |
| 8 | Honesty about qpdf | VERIFIED | SUMMARY "Was nicht gemessen werden konnte" and FINDINGS "UNGEMESSEN" / "Aufgeschobene Messung: Containerlauf von Plan 04-18" list the real build, both channels on the built file, the neutral_pdf counter-check and ZOO-BUILD-TOTAL entries=14 as deferred. FINDINGS also says that local tests do not check qpdf's behaviour. The code docstring of label_options says UNMEASURED. Nowhere is it claimed as done. |

## Other checks
- Wiring: LABELS is in preflight, build() and the workflow file list (pdf_page_labels.pdf). The manifest entry exists with `sha256: null` and `rebuilt_each_run: true`, like the other stage A entries.
- Out-of-scope files (build_windows.ps1, stage_b.md, test_zoo_stage_b.py) are untouched, matching the orchestrator measurement.
- Stub check: none. source_page_labels() is a real two-page source that carries no marker, by design.
- Probes: none declared. Behavioural tests were taken from the orchestrator (12 passed, full suite 3730 passed) and not re-run.

## Not decidable locally (accepted, deferred)
- qpdf option syntax `--set-page-labels 1:r/1/<p> 2:D/1/<p> --` and whether qpdf writes the prefix as a string under /P. This is checked in the container run of Plan 04-18. A wrong option fails there loudly (qpdf_variant Refused, exit 2), not silently.

## Gap summary
No BLOCKER. A WARNING: notes.options in zoo-build.json contains the real canary, against T-04-04 and the comment next to it. Fix is a one-liner, but it would be a separate small change. I did not change code.
