---
quick_id: 261129-7ze
phase: quick-261129-7ze
plan: 01
type: execute
date: 2026-11-29
key-files:
  created:
    - backend/tests/risk_images.py
    - backend/tests/test_risk_images.py
    - backend/tests/test_container_soffice_risk.py
  modified:
    - .planning/STATE.md
commits:
  test: 31a8049
  ci: dbd4765
  docs: 571d02e
status: done, push pending
---

# Quick 261129-7ze: risk proof, LibreOffice image decoding against the image check, in the container

Owner rule 29.11.2026, "Risiko immer nachgehen". The image check (imagecheck.py after 261129-74c and 261129-82f) rests on assumptions about libjpeg, libtiff and the LibreOffice importers (jpegc, dibtools, PNG and GIF readers), from source knowledge and a local LibreOffice 26.2.4.2 on Windows. This quick adds a container test that measures them against the LibreOffice of the test image: 44 runs through the jailed product soffice step, one SOFFICE-RISK line per crafted image, pairing our count (imagecheck.member_pixels of the very member bytes) with whether LibreOffice decoded the image (VmHWM delta against a 16 x 16 baseline of the same format). Measurement only: backend/src, ci/, .github/ and scripts/ are unchanged (diff gate 0). It runs in CI after the owner's push; locally it is collected and skipped.

## What was added

- `backend/tests/risk_images.py`: DOCX (one inline picture) and ODT (one as-char frame) builders; Pillow images; hand built TIFF with duplicate size tags, JPEG junk runs, bad SOF and short APPn/COM/DQT segments, BMP with every DIB size and implausible fields, an OS/2 "BA" array, APNG (Pillow, acTL patched), GIF with 0x0 frames; `CASES` (44 entries).
- `backend/tests/test_risk_images.py`: 51 local checks of the builders with independent readers (zipfile + lxml, Pillow, struct), never the image check.
- `backend/tests/test_container_soffice_risk.py`: `test_libreoffice_decodes_the_crafted_images_as_the_image_check_assumes`, markers container and linux, amd64 only.

## Decisions

1. Bypass: soffice.convert called directly (jail profile soffice, RLIMIT_AS 2304 MiB, RLIMIT_CPU unchanged, fresh profile, process group reaped) via WatchedConvert; precheck and sanitize are left out on purpose because both run check_images.
2. 8000 x 8000 (64 Mpx), under MAX_IMAGE_PIXELS, so ours is a count for every readable case.
3. threshold_kb = 0.5 x w x h x B / 1024 (B 3 RGB, 1 GIF): 93,750 KiB RGB, 31,250 KiB GIF; decoded=yes when vmhwm_kb - base_vmhwm_kb >= threshold_kb; frames_est = round(delta / control delta) for APNG and GIF.
4. amd64 only; RISK_WALL_S 60 s per run; RISK_BUDGET_S 1500 s total, then SOFFICE-RISK-SKIP lines and a failing test.
5. No workflow change; job ids 990_800 to 990_843.
6. Assertions only on the measurement: samples and VmPeak > 0, as_limit = product cap, every baseline ends with a PDF, every control shows decoded=yes, no leftovers, no zombies, no budget skip.

## Case table: predictions and the change per refutation

"ours" measured locally at HEAD (member_pixels over CASES at side 8000); every value equals the plan's prediction.

| Case | ours | LibreOffice predicted | Refuted when | Change if refuted |
|------|------|-----------------------|--------------|-------------------|
| base_* (5 formats + ODT PNG) | 256 | no | soffice not pdf (asserted) | none |
| ctl_* (5 formats + ODT PNG) | 64,000,000 | yes | decoded=no (asserted) | fix the measurement |
| tiff_dup_small_first | damaged | no (libtiff keeps the first) | yes | docstring only (damaged refuses either way) |
| tiff_dup_large_first | damaged | yes | no | as above |
| jpeg_junk_1, _10, _999, _1000 | 64,000,000 | yes | no | overcount only, note it |
| jpeg_junk_1001, _5000 | 0 | no | yes | raise JPEG_MAX_SKIPS to the measured bound, or too_large over the limit |
| jpeg_sof_bad_length, jpeg_sof_nf0 | 0 | no | yes | walk on past an invalid SOF and count the next valid one |
| jpeg_com_len0, jpeg_app1_len1 | 64,000,000 | yes | ours 0 | reopen HIGH-1 |
| jpeg_dqt_len0 | 0 | no | yes | extend the short-length skip to every marker LO skips |
| bmp_dib_12..200 (9 sizes) | 64,000,000 | yes | ours 0 where yes | reopen HIGH-2 / tighten the range |
| bmp_dib_14 | 0 | no | yes | accept size 14 |
| bmp_planes_0, bmp_planes_7 | 0 | no | yes | drop the planes rule, re-run the 2000 seed font probe |
| bmp_bits_3 | 0 | no | yes | add the bit count LO accepts |
| bmp_ba_small_first | 256 | no (first bitmap only) | yes | walk the BA chain and take the largest |
| apng_default, apng_no_default | 192,000,000 | yes, frames_est about 3 | frames_est above 3 | count more frames |
| apng_actl1 | 192,000,000 | yes, frames_est 1 to 3 | ours 64 M | reopen LOW-2 |
| gif_zero_after_large | 64,000,000 | yes | decoded=no (overcount, safe) | none |
| gif_zero_then_large | 128,000,001 | yes, or no when LO clips to the 1x1 screen | ours 1 while decoded=yes | reopen LOW-1 |

The "count 0, left to the cap" claim is pinned by jpeg_junk_1001/5000, jpeg_sof_*, jpeg_dqt_len0, bmp_dib_14, bmp_planes_*, bmp_bits_3: decoded=yes there is an undercount and becomes a follow-up fix.

## How to read the next CI log (amd64 job)

- `SOFFICE-RISK-VERSION package=libreoffice-core-nogui version=...` once; compare with 26.2.4.2.
- 44 `SOFFICE-RISK` lines: compare decoded with the predicted column; decoded=yes with ours=0 is an undercount.
- frames_est on APNG/GIF against ours / 64,000,000; frames_est 1 with a long ms means frames decoded one at a time.
- vmpeak_kb, samples and ms next to decoded=no tell an early allocation failure from a refusal; SOFFICE-RISK-TAIL carries the stderr tail.
- Expected: `JAIL-ZOMBIES after=risk n=0`, no `SOFFICE-RISK-SKIP`; arm64 shows "risk proof on amd64 only".

## Measurement risks

1. LibreOffice may pass a JPEG through to the PDF without decoding: ctl_jpeg then reads decoded=no and the test fails on purpose.
2. A decode that fails right after allocating, or a peak inside one 50 ms sample, can read decoded=no; VmPeak, samples and ms show it.
3. APNG/GIF frames may be decoded one at a time; then judge by ms against ctl_png.
4. LibreOffice may store images at another depth; the controls show the real delta, the threshold is half the assumed size.
5. The container LibreOffice version differs from 26.2.4.2; the version line names it.
6. The GIF threshold of 31,250 KiB is the tightest against noise.
7. The uncompressed BMP and TIFF members at 8000 x 8000 are 192 MB, over ZIP_MAX_MEMBER_BYTES (64 MiB): in the product check_images refuses them as too_large by size before counting. A BMP or TIFF refutation therefore matters for compressed or smaller variants of the same header (BMP RLE, TIFF deflate), which a follow-up must build.

## Budget

Build of every member about 20 s plus about 1 s ZIP deflate per 192 MB member. Expected 9 to 12 min on top of the amd64 job; worst case about 26 min (1500 s budget plus one 60 s run), under timeout-minutes 120.

## Gates

ruff check and format (146 files) clean; pyright latest 0 errors; vulture green. Full pytest 1898 passed, 77 skipped (82f baseline 1847/76: +51 builder tests, +1 skipped container module). Container module collected and skipped locally. Diff of backend/src, ci, .github and scripts: empty. CR 0, no en or em dash.

## Deviations

1. [Rule 3] python-docx and odfpy are not in the venv; nothing was installed; packages checked with zipfile + lxml, the test resolves relationships, namespaces and hrefs itself.
2. Pillow also reads jpeg_com_len0 (shared parametrized test with app1_len1); jpeg_dqt_len0 raises in Pillow as planned.
3. Pillow reports n_frames 3 for both APNG variants; asserted as reported plus three distinct frame colours.
4. The pyright fix of test_risk_images.py was amended into the unpushed test commit (three commits kept).
5. bmp_ba_small_first: bfOffBits counted from the file start as dibtools ImplReadDIBFileHeader reads it.
6. Measurement risk 7 added.
7. Process slip: one shell command carried a stray `python3 -`; it got no input, executed nothing and was killed. Scratch scripts ran with `uv run python -I <file>`.
8. SUMMARY.md written by the orchestrator from the hand-back (tool restriction for the executor).

Push pending (owner).
