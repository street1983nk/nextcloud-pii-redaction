---
quick_id: 261129-j4u
type: execute
date: 2026-11-29
files_modified:
  - backend/tests/test_ci_soffice_cap.py
  - .planning/STATE.md
must_haves:
  truths:
    - "The stale test test_negative_the_measurements_of_today_have_no_corpus_yet is replaced: the committed 02-MEASUREMENTS.json (run 46253756805, 201b483) holds the corpus"
    - "A new test runs ci/soffice_cap.py main on the committed file and asserts exit 0, mode=merged, max_vmpeak_kb=1432600 at arm64/BMBF_BuFI-2024_Hauptband_pdf.odt, cap_bytes 2415919104, and that cap_bytes equals PROFILES['soffice'].address_space"
    - "The negative case 'soffice_corpus missing' stays covered with a tmp_path file without the corpus key"
---

# Quick 261129-j4u: soffice cap test reads the real measurements

## Why

Commit 4e301eb (plan 02-24) replaced 02-MEASUREMENTS.json with run 46253756805, which holds the corpus. test_negative_the_measurements_of_today_have_no_corpus_yet asserted the old state and fails (1 failed, 1924 passed). Measured by hand on 29.11.2026: `ci/soffice_cap.py 02-MEASUREMENTS.json 2026-11-29` exits 0 with `SOFFICE-CAP mode=merged max_vmpeak_kb=1432600 at=arm64/BMBF_BuFI-2024_Hauptband_pdf.odt cap_bytes=2415919104 cap_mib=2304 values=36`.

## Task

1. Replace the stale test by test_the_committed_measurements_give_the_product_cap: the real file gives the SOFFICE-CAP line above and cap_bytes == PROFILES["soffice"].address_space (links measurement and product).
2. Keep the negative: a tmp_path copy of the committed file with soffice_corpus removed on one architecture yields exit 2 and "soffice_corpus missing" (reuse existing helpers like _refused if they fit).
3. Gates: ruff check and format, pyright latest, vulture, full pytest must be fully green.

## Rules

Edit/Write only; commits as street1983nk <k.cherif@outlook.de> (test, docs), no closes words, no trailers; no push; .planning/debug/ untouched; never `python -` or `python -c`. STATE.md quick table row for 261129-j4u.
