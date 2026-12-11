---
quick_id: 261211-bufi
type: execute
date: 2026-12-11
must_haves:
  truths:
    - "The container suite gets past its first step again: ci/fetch_corpus.py fetches all ten documents, writes manifest.json and exits 0"
    - "The pinned size and hash of BMBF_BuFI-2024_Hauptband.pdf stay untouched, because the file is byte for byte the one of 28.11.2026 (measured on 11.12.2026)"
    - "Only the host of that one source changes, from www to the apex host it now redirects to; https, port 443, no user part, allowlist, size and hash still decide every download"
    - "The table in 02-24-PLAN.md and the table in ci/fetch_corpus.py stay equal, because test_the_table_is_the_table_of_the_plan compares them"
---

# Quick 261211-bufi: the real corpus cannot be fetched any more

## Evidence

Run 48763978250 (a566646, push of 11.12.2026), both architectures, first step:

```
BMBF_BuFI-2024_Hauptband.pdf was refused (redirect to host bundesbericht-forschung-innovation.de)
Process completed with exit code 2
```

The container suite never ran, so the setsid proof of quick 261129-rgg is still open.

Measured with curl and the generic user agent on 11.12.2026:

- `https://www.bundesbericht-forschung-innovation.de/files/BMBF_BuFI-2024_Hauptband.pdf`
  answers `301` with `Location: https://bundesbericht-forschung-innovation.de/files/...`
- that apex URL answers `301` with `Location: /wp-content/uploads/Bundesbericht-Forschung-und-Innovation-2024.pdf`
- that answers `200 application/pdf`, `content-length: 42379911`

The apex host is not in `ALLOWED_HOSTS`, and `ALLOWED_SUFFIXES` holds
`.bundesbericht-forschung-innovation.de`, which needs a label in front, so the apex itself
does not match. The guard refused correctly; the source moved.

Download of the file on 11.12.2026: 42379911 bytes,
sha256 `531eb1088761403da79d0307fc851f9b001b55963c1d2b221d37770010c52620`, identical to the
pinned values, so the content is unchanged and the pin stays.

## Tasks

1. `ci/fetch_corpus.py`: the table entry and `ALLOWED_HOSTS` name the apex host; the module
   text records the second check of 11.12.2026 with the measured chain and the unchanged hash.
2. `.planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-24-PLAN.md`: the URL
   in the corpus table follows, so code and plan stay equal.
3. `backend/tests/test_ci_fetch_corpus.py`: allowlist cases for the apex host with and without
   port 443 and for `www.`, two negative cases against lookalike hosts, and the control for a
   followed redirect on the apex host.
4. Proof: the test file green, ruff and ruff format clean, and one real run of
   `ci/fetch_corpus.py` against the live sources.

## Not in this task

`pip-audit over the locked set` is red in the same push (run 48763978235): 30 advisories
against filelock 4.2.7, fix version 4.3.0. Lifting the override floor is a package change and
belongs to the owner, not to this task.
