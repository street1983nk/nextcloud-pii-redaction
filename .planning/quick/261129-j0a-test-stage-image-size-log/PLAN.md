---
quick_id: 261129-j0a
type: execute
date: 2026-11-29
files_modified:
  - backend/tests/test_workflows.py
  - .github/workflows/sandbox.yml
  - .planning/STATE.md
must_haves:
  truths:
    - "sandbox.yml logs the size of the loaded test stage image pii-sandbox:test on both architectures as one line IMAGE-SIZE stage=test arch=<arch> bytes=<n> mib=<n>, right after the build step"
    - "The step fails when the image is missing or the size is not a positive integer"
    - "test_workflows.py pins the step (name, docker image inspect of pii-sandbox:test, the IMAGE-SIZE line, position after the build step)"
---

# Quick 261129-j0a: log the test stage image size in sandbox.yml

## Why

Plan 02-24 asks for the image size of the test stage in its SUMMARY; run 46253756805 logs only manifest sizes (2455 and 3722 bytes). Owner 29.11.2026: "Ja".

## Task 1 (RED)

backend/tests/test_workflows.py: a rule set in the style of the existing sandbox.yml checks (problem function plus self test) that wants a step named "Log the test stage image size" directly after "Build the test stage locally", running `docker image inspect --format '{{.Size}}' pii-sandbox:test`, failing on a non-positive or non-numeric value, and echoing `IMAGE-SIZE stage=test arch=... bytes=... mib=...` (arch from the job matrix or `uname -m`). RED against the current workflow.

## Task 2 (GREEN)

Add the step to .github/workflows/sandbox.yml (bash, `set -euo pipefail`, no new action, no secrets, no network). Also append the line to `$GITHUB_STEP_SUMMARY`. Comment: plan 02-24, image size of the test stage.

## Gates

ruff check and format, pyright with PYRIGHT_PYTHON_FORCE_VERSION=latest, vulture, full pytest; actionlint if available locally, otherwise state so. LF only.

## Rules

Edit/Write only; commits as street1983nk <k.cherif@outlook.de> (test, ci, docs), no closes words, no trailers; no push; .planning/debug/ untouched; never `python -` or `python -c`. STATE.md quick table row for 261129-j0a.
