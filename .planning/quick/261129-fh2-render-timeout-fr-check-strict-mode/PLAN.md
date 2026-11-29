---
quick_id: 261129-fh2
type: execute
date: 2026-11-29
files_modified:
  - backend/tests/test_playwright_contract.py
  - ci/playwright/review.spec.ts
  - .planning/STATE.md
must_haves:
  truths:
    - "The French render_timeout check in review.spec.ts selects exactly one paragraph and asserts the count before any text assertion"
    - "The check asserts Enregistrez‑le and téléversez‑le with U+2011 and that 'z-le' is absent"
    - "php/src and php/l10n are byte unchanged"
---

# Quick 261129-fh2: strict mode violation in the French render_timeout check

## Cause (HaRP run 46244508319, commit 225cc43)

All seven deploy-harp jobs: 285 passed, 2 failed, both `review.spec.ts:227` in fr-w375-light and fr-w1280-dark. `locator('#pii-review .pii-note__text').filter({ visible: true })` resolves to two paragraphs: the card text and the link paragraph "Afficher dans Fichiers" (php/src/ReviewPlaceholder.vue lines 35 and 38 share the class). The product is right: the log and the failure screenshot show "Enregistrez‑le en PDF, téléversez‑le et relancez l'analyse." with U+2011.

## Task 1 (RED): contract test

backend/tests/test_playwright_contract.py: a function `render_timeout_fr_check_problems(spec: str) -> list[str]` over the text of ci/playwright/review.spec.ts, reading the block guarded by `shot.state === 'fehlgeschlagen-render_timeout' && language(testInfo) === 'fr'`. Problems when the block:
- lacks `.filter({ hasText: 'PDF' })` on the `.pii-note__text` locator (or an equivalent unique scope),
- lacks `toHaveCount(1)` before the first `toContainText`,
- lacks `toContainText('Enregistrez‑le')` and `toContainText('téléversez‑le')` with U+2011 (written as the literal character, as in the existing spec),
- lacks `not.toContainText('z-le')`.
A test asserting the real spec has no problems (RED now), plus a self test on a good and a bad snippet (the current failing form must report the missing count and missing scope).

## Task 2 (GREEN): spec fix

ci/playwright/review.spec.ts, the fr block only:

```ts
const note = page.locator('#pii-review .pii-note__text').filter({ visible: true }).filter({ hasText: 'PDF' });
await expect(note).toHaveCount(1);
await expect(note).toContainText('Enregistrez‑le');
await expect(note).toContainText('téléversez‑le');
await expect(note).not.toContainText('z-le');
```

Comment updated: the card has a text paragraph and a link paragraph with the same class.

## Gates

ci/playwright `npx tsc --noEmit`; ruff check and format; pyright with PYRIGHT_PYTHON_FORCE_VERSION=latest; vulture; full pytest. diff of php/ against HEAD empty. LF only, no BOM.

## Rules

Edits only with Edit/Write. Commits as street1983nk <k.cherif@outlook.de>, test commit then fix commit, no closes words, no trailer lines. No push. Do not touch .planning/debug/. Do not run `python -` or `python -c`. STATE.md quick table row for 261129-fh2.
