---
quick_id: 261129-daj
phase: quick-261129-daj
plan: 01
type: execute
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/tests/test_trilingual.py
    - backend/tests/test_playwright_contract.py
    - php/src/ReviewPlaceholder.vue
    - php/l10n/de.json
    - php/l10n/de.js
    - php/l10n/de_DE.json
    - php/l10n/de_DE.js
    - php/l10n/en.json
    - php/l10n/en.js
    - php/l10n/fr.json
    - php/l10n/fr.js
    - ci/playwright/helpers.ts
    - ci/playwright/review.spec.ts
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
    - .planning/STATE.md
commits:
  test: f96b7ca
  fix: e5ebfa6
  docs: 6adead9
status: done, push pending
---

# Quick 261129-daj: render_timeout card, owner text, DOCX state, French non-breaking hyphen

Owner acceptance 29.11.2026 of the render_timeout card (CI screenshots of run 46230000869, NC 35), decision A. Nothing is pushed.

## The three owner items

1. State on a DOCX: fehlgeschlagen-render_timeout showed "Bescheid 2026-114.pdf", but render_timeout only arises in the soffice step (DOCX/ODT). The forged state now runs on its own base job of Antrag.docx (folder pw-base-<user>-docx, baseJob(who, testInfo, name: string = PDF)); the loop asserts `#pii-review h2` equals "Antrag.docx". Every other fehlgeschlagen-<reason> state and abgelaufen stay on the PDF base job.
2. New second line: owner German byte exact "Als PDF speichern, hochladen und erneut prüfen."
3. French break at the hyphen: both pronoun hyphens are U+2011; the Playwright loop asserts in fr projects that the visible `.pii-note__text` contains U+2011 and not "z-le".

## Final wording (title unchanged)

| Language | Second line | Hyphens |
|---|---|---|
| msgid / en | Save it as PDF, upload it and check again. | none |
| de, de_DE | Als PDF speichern, hochladen und erneut prüfen. | none |
| fr | Enregistrez‑le en PDF, téléversez‑le et relancez l'analyse. | both U+2011, apostrophe U+0027 |

Deviations from the owner draft for veto: U+2011 instead of "-" in Enregistrez‑le and téléversez‑le; ASCII apostrophe in l'analyse (fr.json uses only ASCII apostrophes).

## Why U+2011

UAX #14 class GL: no break before or after in Chromium, Firefox, WebKit; the glyph is in the Nextcloud font stack, a missing glyph falls back to another font, never to a break. Rejected: nowrap span (markup in the catalogue, v-html, XSS surface), "-" plus U+2060 (invisible character).

## Reason/format check

render_failed also arises for PDFs (stays PDF); out_of_memory, repeatedly_stuck, backend_state_lost, target_not_writable, check_error and abgelaufen are format neutral (stay PDF); render_timeout was the only mismatch (moved to DOCX, pinned by test_the_render_timeout_state_runs_on_a_docx). notification.spec.ts is consistent.

## Open owner question: other breakable French pronoun hyphens in php/l10n/fr.json

Rechargez-la (35), Enregistrez-le and celui-ci (59, render_failed), Relancez-la (63), alignez-les (84), Enregistrez-le (110), celui-ci (112), Ouvrez-le, enregistrez-le, celui-ci (114), Divisez-le (116 too_large, 118 too_many_pages), Enregistrez-le, celui-ci (120 unsafe_content). U+2011 for all in a later quick?

## Gates

- RED: 3 failed, 37 passed (card test, hyphen test `fr.json assert 0 == 2`, contract test `review.spec.ts has no FAILURE_FILES`); self tests green.
- php typecheck and build clean; ci/playwright tsc clean.
- ruff check and format clean (148 files), pyright latest 0 errors, vulture clean, pytest 1917 passed, 77 skipped.

## Visual proof (after the owner's push)

Next deploy-harp run, NC 35 artifact, screenshots/<project>__pruefseite__fehlgeschlagen-render_timeout.png (en w375/w768/w1280 light and dark, en-w1280-contrast, de-w375-light, de-w1280-dark, de-du-w375-light, fr-w375-light, fr-w1280-dark). Expected: heading "Antrag.docx", the new second line, in fr-w375-light "Enregistrez‑le" and "téléversez‑le" each unbroken; the other fehlgeschlagen-* pictures still show "Bescheid 2026-114.pdf".

## Deviations

1. OLD_RENDER_TIMEOUT_REMEDY stays literal in backend/tests/test_trilingual.py as the guard that the old key is gone (the plan's action asked for it, its must_have truth and verify grep contradicted it); php/src, php/l10n and ci are free of the old key.
2. SUMMARY.md written by the orchestrator (the executor may not write report files); docs commit 6adead9 carries PLAN.md and STATE.md only.
3. TOO_LARGE_REMEDY moved beside RENDER_TIMEOUT_TEXTS (ruff format); no behaviour change.
4. review.spec.ts writes U+2011 as `'‑'`; same runtime value.

Push pending (owner).
