---
quick_id: 261129-do6
phase: quick-261129-do6
plan: 01
type: execute
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/tests/test_trilingual.py
    - php/l10n/fr.json
    - php/l10n/fr.js
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
    - .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-UI-SPEC.md
    - .planning/STATE.md
commits:
  test: d884e5a
  fix: 7049016
  docs: b1b5b22
status: done, push pending
---

# Quick 261129-do6: French pronoun hyphens protected with U+2011

Every breakable pronoun or demonstrative hyphen of the French PHP catalogue (14 hyphens in 10 values) is now U+2011 NON-BREAKING HYPHEN, guarded by a catalogue-wide test with an explicit allow list; only "peut-être" keeps its plain hyphen.

## Owner decision

29.11.2026, answer to the open question of quick 261129-daj: protect every breakable French pronoun or demonstrative hyphen of the user-facing catalogue, not only the render_timeout line. Apostrophes stay ASCII. No change to German or English.

## Changed (fr.json and fr.js, identical values)

Rechargez‑la; Enregistrez‑le and celui‑ci (render_failed); Relancez‑la; alignez‑les; Enregistrez‑le (encrypted_document); celui‑ci (wrong_type); Ouvrez‑le, enregistrez‑le, celui‑ci (damaged); Divisez‑le (too_large); Divisez‑le (too_many_pages); Enregistrez‑le and celui‑ci (unsafe_content). With the two of render_timeout each file holds U+2011 exactly 16 times. Both files are byte identical to the previous commit once U+2011 is mapped back to "-" (cmp), so nothing else changed.

## Deliberately kept

- "peut-être": compound adverb, a break at its joint reads normally; single entry of FRENCH_PLAIN_HYPHENS.
- English keys with hyphens (end-to-end, password-protected): keys are never changed.
- ASCII apostrophes (owner); no U+2019 (asserted).
- backend/l10n fr.json/fr.js hold no translations.

## Gate (backend/tests/test_trilingual.py)

FRENCH_CLITICS widened by il, elle, ils, elles, on, je, tu and the euphonic t; FRENCH_PLAIN_HYPHENS allow list with a reason per word; plain_hyphen_words; tests: no breakable pronoun hyphen in the four French sources, plain hyphen words equal the allow list exactly, 16 U+2011 in sync without CR, BOM or U+2019, plus a self test. RED (d884e5a): 3 failed, 24 passed.

## Gates

ruff check and format clean (148 files); pyright latest 0 errors; vulture clean; full pytest 1921 passed, 77 skipped; php typecheck and build clean; ci/playwright tsc clean; fr.json parses, UTF-8 without BOM, LF only.

## Deviations

1. Substitution with the Edit tool (replace_all per form) instead of sed, on request of the orchestrator; same result as the planned list.
2. _js_catalogue got an optional directory parameter to read backend fr.js; existing calls unchanged.
3. The allow-list test checks the PHP catalogues; the empty backend catalogues are covered by the pronoun test.
4. SUMMARY.md written by the orchestrator from the hand-back (tool restriction for the executor).

## Visual proof after the owner's push

Next deploy-harp run, NC 35 artifact, fr-w375-light and fr-w1280-dark screenshots of the failure cards and the admin banner: no line starts with a stranded pronoun.

Push pending (owner).
