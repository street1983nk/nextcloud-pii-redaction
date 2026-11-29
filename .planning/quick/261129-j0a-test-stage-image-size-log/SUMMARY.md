---
quick_id: 261129-j0a
phase: quick-261129-j0a
plan: 01
type: execute
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/tests/test_workflows.py
    - .github/workflows/sandbox.yml
    - .planning/STATE.md
commits:
  test: 5b13fb3
  ci: 1808e44
  docs: 68eabf3
status: done, push pending
---

# Quick 261129-j0a: test stage image size in the sandbox.yml log

Plan 02-24 asks for the image size of the test stage; run 46253756805 logged only manifest sizes. New step "Log the test stage image size" directly after "Build the test stage locally": `docker image inspect --format '{{.Size}}' pii-sandbox:test`, fails on an empty or non-numeric or non-positive value, logs `IMAGE-SIZE stage=test arch=<arch> bytes=<n> mib=<n>` and writes it to the step summary. No new action, no secrets, no network.

## Gate

test_workflows.py image_size_problems (step once, right after the build, no `if:`, the inspect command, set -euo pipefail, number check, ARCH from the matrix, IMAGE-SIZE line, step summary) with a self test per rule. RED: 2 failed, 43 passed; GREEN 45 passed.

## Gates

ruff check and format clean; pyright latest 0 errors; vulture clean; actionlint not installed locally. Full pytest: 1 failed, 1924 passed, 77 skipped. The failure is test_ci_soffice_cap.py::test_negative_the_measurements_of_today_have_no_corpus_yet, stale since commit 4e301eb (02-24 measurements now hold the corpus); not caused by this quick, fixed in quick 261129-j4u.

## Proof after the owner's push

sandbox.yml log of the next run: one IMAGE-SIZE line per architecture; value goes into 02-24-SUMMARY.

Push pending (owner).
