---
quick_id: 261129-j4u
phase: quick-261129-j4u
plan: 01
type: execute
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/tests/test_ci_soffice_cap.py
    - .planning/STATE.md
commits:
  test: be132f0
  docs: 0a8a9d7
status: done, push pending
---

# Quick 261129-j4u: soffice cap test reads the committed measurements

Commit 4e301eb (plan 02-24) put run 46253756805 with the corpus into 02-MEASUREMENTS.json, so test_negative_the_measurements_of_today_have_no_corpus_yet failed. Replaced by test_the_committed_measurements_give_the_product_cap: ci/soffice_cap.py on the committed file exits 0 with `SOFFICE-CAP mode=merged max_vmpeak_kb=1432600 at=arm64/BMBF_BuFI-2024_Hauptband_pdf.odt cap_bytes=2415919104 cap_mib=2304 values=36`, no INCOMPLETE line, and the cap equals PROFILES["soffice"].address_space: measurement and product are now tied by a test. Negative kept per architecture: a copy without soffice_corpus is refused (exit 2, "<arch>: soffice_corpus missing").

## Gates

ruff check and format clean; pyright latest 0 errors; vulture clean; full pytest 1927 passed, 77 skipped, 0 failed.

## Deviations

1. ISC004: implicit string concatenations in the list assertion put in parentheses.
2. Negative parametrized for both architectures (one test more than planned).
3. SUMMARY.md written by the orchestrator.

Push pending (owner).
