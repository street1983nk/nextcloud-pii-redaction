---
quick_id: 261129-fh2
phase: quick-261129-fh2
plan: 01
type: execute
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/tests/test_playwright_contract.py
    - ci/playwright/review.spec.ts
    - .planning/STATE.md
commits:
  test: 4d727eb
  fix: 7eef5b1
  docs: 7a16979
status: done, push pending
---

# Quick 261129-fh2: French render_timeout check selects one paragraph

HaRP run 46244508319 (commit 225cc43): every deploy-harp job 285 passed, 2 failed, both review.spec.ts:227 in fr-w375-light and fr-w1280-dark, strict mode violation: `.pii-note__text` matched the card text and the link paragraph "Afficher dans Fichiers". Test fault only; the log and the failure screenshot show the deployed text with U+2011.

## Fix

The locator keeps the paragraph with "PDF", asserts toHaveCount(1), then toContainText for Enregistrez‑le and téléversez‑le (U+2011) and not.toContainText('z-le'). php/ unchanged.

## Gate

test_playwright_contract.py: render_timeout_fr_check_problems over the guarded fr block (scope, count before text, both words with U+2011, no 'z-le'); real spec test plus self test on eight variants including the failing form (all four problems). RED: 1 failed, 18 passed; GREEN 19 passed.

## Gates

ruff check and format clean; pyright latest 0 errors; vulture clean; full pytest 1923 passed, 77 skipped; ci/playwright tsc clean; LF only, no BOM.

## Deviations

1. RUF001 on U+2011 in Python strings: one constant `NB_HYPHEN = "‑"  # noqa: RUF001`, other places use f-strings; pyproject unchanged.
2. SUMMARY.md written by the orchestrator (tool restriction for the executor).

## Visual proof after the owner's push

Next deploy-harp run: no failure; fr-w375-light and fr-w1280-dark screenshots of fehlgeschlagen-render_timeout, the following failure states and the admin banner (do6).

Push pending (owner).
