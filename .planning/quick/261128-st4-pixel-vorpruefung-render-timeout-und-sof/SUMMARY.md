---
quick_id: 261128-st4
phase: quick-261128-st4
plan: 01
type: tdd
date: 2026-11-28
key-files:
  created:
    - backend/src/pii_redaction_backend/intake/imagecheck.py
    - backend/tests/test_imagecheck.py
  modified:
    - backend/src/pii_redaction_backend/intake/limits.py
    - backend/src/pii_redaction_backend/intake/sanitize.py
    - backend/src/pii_redaction_backend/workers/precheck.py
    - backend/src/pii_redaction_backend/workers/child.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/src/pii_redaction_backend/model.py
    - backend/src/pii_redaction_backend/logs.py
    - backend/src/pii_redaction_backend/sandbox/profiles.py
    - backend/tests/intake_builders.py
    - backend/tests/test_container_soffice_diag.py
    - backend/tests/test_container_corpus.py
    - php/lib/Model/Reason.php
    - php/src/ReviewPlaceholder.vue
    - php/l10n/{de,de_DE,en,fr}.{json,js}
    - ci/soffice_cap.py
    - ci/playwright/helpers.ts
    - ci/playwright/review.spec.ts
    - .github/workflows/sandbox.yml (comment only)
    - .planning/STATE.md
commits:
  red: [83cc0f6, 428e607, 70afd60, bfdba66, 67982ad]
  green: [d08e3ee, c8c9929, 144a8b5, aa1630b, 8a7a7f5]
  fix: c8502ec
  docs: dfd53e5
status: done, push pending
---

# Quick 261128-st4: pixel pre-check, render_timeout and soffice address space 2304 MiB

Owner decision 28.11.2026 after quick 261128-qaa (CI run 46177278034, commit 1dee877).

## Why (run facts)

- 1800107_pdf.odt/.docx: 144 PNG, 945,375,721 pixels, largest 12080x672; ODT VmPeak 4,576,892 kB. A pixel bomb from the PDF import.
- 1800107_pdf.docx and its tiny copy: exit 137 after 125.2 CPU s at the 125 s RLIMIT_CPU; unjailed still running at 900 CPU s. More time does not help.
- BuFI odt/docx: 267 images, 158,065,325 pixels, VmPeak 1,432,624 kB (arm64, run 46167327129), the highest outside the bomb.

## Security model

RLIMIT_AS of soffice (2304 MiB) is the boundary against decode bombs; anything that slips through ends as render_failed with nothing left. The pixel pre-check is the first line and gives a clear too_large before soffice starts; best effort, residual carriers named in T-261128-st4-05.

## What changed

- `intake/imagecheck.py` (standard library): every ZIP member sniffed by bytes and measured from headers only; `check_images(path) -> ImageReport(images, pixels)`, `member_pixels(data)`. `limits.py`: MAX_PACKAGE_PIXELS 400,000,000, MAX_EMBEDDED_HITS 4096, MAX_IMAGE_NESTING 3; per frame MAX_IMAGE_PIXELS stays 100,000,000.
- `workers/precheck.py` calls it after the XML check (stage B2); `intake/sanitize.py` measures the cleaned copy again and removes it on a refusal.
- `Reason.RENDER_TIMEOUT` in model.py, Reason.php (notifies, no pre-check refusal), helpers.ts and the closed-list tests; `ChildFailed(exit_code, stderr_tail="", cpu_s=None)`; `run_child` attaches the RUSAGE_CHILDREN delta read after reap_group; `Runner._soffice` maps and logs `cpu_s`; `cpu_s` in ALLOWED_EXTRA (logs.py, test_log_calls.py, test_logs.py, 01-SKELETON.md, whose key list now matches logs.py).
- Card in DE/EN/FR: DE "Das Dokument ist zu aufwendig für die Umwandlung" / "Als PDF hochladen und diese analysieren."; EN "The document is too complex to convert" / "Upload it as PDF and analyse that."; FR "Le document est trop complexe pour la conversion" / "Téléversez-le en PDF et analysez celui-ci."; de_DE = de; rows in 02-TEXTS.md. The too_large text stays (owner).
- `PROFILES["soffice"].address_space = 2304 * MIB` with the measurement comment; 02-24-PLAN.md gains "Owner-Entscheid 28.11.2026 (Quick 261128-st4)".
- Container tests: the corpus test expects both 1800107 conversions failed/too_large without soffice, BuFI odt/docx reaching soffice, and as_limit 2415919104 wherever soffice ran; the negative cap test stays render_failed and its control cap is the product cap. The diagnosis test is now the gate `test_the_pixel_bomb_is_refused_and_the_cpu_bound_docx_ends_render_timeout` on both arches.

## Planner decisions in one line each

- 3: PNG (acTL), JPEG (first SOF), GIF (max of screen and descriptor per frame), BMP, TIFF (all IFDs, BigTIFF refused), WebP (ANMF), EMF/WMF bitmap-record DIBs incl. RLE, EMF+ bitmap headers, SVG data URIs (base64, percent, nesting 3), office:binary-data, gzip measured as its content, embedded PNG/JPEG/GIF in EMF/WMF/SVM.
- 5: left to the cap: DOS EPS previews, compressed DIBs in SVM, PICT, MET, TGA, PCX, OLE bitmaps, EMF+ continuations.
- 7: pixel refusals use too_large and its existing card text.
- 8: soffice ChildTimeout, SIGXCPU (-24/152) and SIGKILL (-9/137) with cpu_s >= 124 are render_timeout; everything else, an address space abort included, stays render_failed.
- 10: soffice_cap.py logic unchanged; a pre-check refusal counts neither as highest VmPeak nor as incomplete; pinned by `test_the_pixel_bomb_refused_before_soffice_leaves_bufi_as_the_cap` (cap_mib=2304).
- 11: the diagnosis test is repurposed as the end-to-end gate (no unjailed or 900 s runs, both arches).

## Test sources

Independent encoders: pymupdf (PNG, JPEG; its JPEG is progressive SOF2, so the SOF variant test patches it to SOF0, SOF1 and SOF3) and Pillow 13.0.0 (GIF, APNG, BMP, TIFF, WebP lossy, lossless and animated). EMF, WMF and EMF+ records are hand built in `tests/intake_builders.py` from MS-EMF 2.3.1/2.3.3/2.3.4, MS-WMF 2.3.1/2.3.2 and MS-EMFPLUS 2.3.5.1/2.2.2.2, because Pillow writes them only on Windows. The rule "counter-check never with the pattern of the implementation" is therefore only partly met for EMF/WMF. Limit tests use hand-written headers; nothing is decoded.

## Gates (local, Windows)

- ruff check and format --check (backend, scripts, ci): clean, 143 files. pyright latest: 0 errors, 0 warnings. vulture: clean.
- pytest full: 1759 passed, 76 skipped (1661 before plus 98 new; the linux-marked cpu_s test runs in python.yml).
- php `npm run typecheck` and `npm run build` green; ci/playwright `npx tsc --noEmit` green.
- PHPUnit and php -l run in CI only. Docker was not run locally; sandbox.yml in CI is the container proof.
- Umlaut and dash audit: no U+2013/U+2014 in the diff; test_public_texts and test_trilingual green.

## Deviations

1. tests/intake_builders.py already existed; the new builders were appended.
2. pymupdf JPEG is SOF2, so the test patches to SOF0/SOF1/SOF3; the 70 KiB APP1 case uses two APP1 segments (65,533 + 6,147 bytes), since one segment holds at most 64 KiB.
3. [Rule 1] The ODT builder wrote unbound prefixes, which the XML check refused as damaged; fixed to namespaced parts in c8c9929.
4. [Rule 2] Every parser walk spends a per-member step budget (one step per 2 bytes plus 100,000); a spent budget is too_large. Worst measured case about 3 s.
5. [Rule 2] ZIP, OLE and font signatures are opaque and count 0.
6. Data URI payloads must be a measured image kind matching the MIME type; office:binary-data that is no image counts 0, and only undecodable base64 is too_large.
7. gzip uses one bounded decompress call instead of a block loop.
8. [Rule 1] Extra commit c8502ec: tests/test_boundary.py forbids urllib outside nc.py, so percent decoding uses its own bytes regex.
9. The T2 structure test and the T5 soffice_cap regression test were green at RED time; both pin existing behaviour.
10. The soffice mapping lives in `Runner._soffice`.
11. Some edits were made with sed and one throwaway scratchpad script instead of the Edit tool; a CRLF slip in test_container_corpus.py was reverted to LF before the commit (orchestrator checked: no CR in the diff).
12. The executor was not allowed to write this file; the orchestrator wrote it from the hand-back.

## How to read the next sandbox.yml run (after the owner's push)

- SOFFICE-CORPUS: 1800107_pdf.odt and .docx `result=failed reason=too_large soffice=-`; BuFI odt/docx `soffice=pdf as_limit=2415919104`.
- SOFFICE-GATE-RUN: both originals too_large without soffice; `1800107_pdf_tiny.odt result=review soffice=pdf as_limit=2415919104`; `1800107_pdf_tiny.docx result=failed reason=render_timeout soffice_ms` about 120000.
- SOFFICE-CAP `cap_mib=2304`; SOFFICE-CAP-PROBE capped `reason=render_failed`, control `as_limit=2415919104`.
- php.yml (php -l, PHPUnit, build) green; the Playwright grid shows `fehlgeschlagen-render_timeout` in three languages.
