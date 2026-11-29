---
quick_id: 261129-aq1
phase: quick-261129-aq1
plan: 01
type: execute
date: 2026-11-29
key-files:
  created:
    - backend/tests/refusal.py
    - backend/tests/test_refusal.py
  modified:
    - backend/tests/test_container_corpus.py
    - backend/tests/risk_images.py
    - backend/tests/test_risk_images.py
    - backend/tests/test_container_soffice_risk.py
    - .planning/STATE.md
commits:
  test_corpus: eab3016
  test_risk: c7df687
  docs: 6ca9931
status: done, push pending
---

# Quick 261129-aq1: corpus expectation of the BuFI docx and compact BMP/TIFF risk cases

Measurement only: backend/src, ci/, .github/ and scripts/ are unchanged against a7a16e7 (diff gate 0). Nothing is pushed. No corpus file is in the repository (downloads and conversions lived only in the session scratchpad).

## CI facts (run 46230000839, commit a7a16e7)

Red on both arches only by tests/test_container_corpus.py:402 (`for name in BUFI_DERIVED: assert entries[name]["soffice_ende"] is not None`). BMBF_BuFI-2024_Hauptband_pdf.docx (35,009,737 bytes) ends failed/too_large with soffice=- in the pre-check, as in run 46167327129 before quick st4, and so does 1913500_pdf.docx (4,127,216 bytes, 0 images). The st4 expectation "BuFI odt and docx reach soffice" was wrong for the docx. The BuFI odt reaches soffice and ends too_many_pages (451 pages); unchanged.

## Evidence of Task A (scratchpad aq1/evidence.txt)

- LibreOffice local 26.2.4.2 (Windows) against 4:25.2.3-2+deb13u12 in the container.
- ci/fetch_corpus.py: exit 0, all ten files with their sha256. Conversion with exactly the arguments of ci/convert_corpus.py for docx, one file at a time: 1913500.pdf 216 s, BuFI 482 s, both exit 0.

| File | Local bytes | CI bytes | Diff | Largest member | Largest ratio | First refusal | Limit |
|------|-------------|----------|------|----------------|---------------|---------------|-------|
| BMBF_BuFI-2024_Hauptband_pdf.docx | 33,633,857 | 35,009,737 | -1,375,880 (3.9 %) | word/document.xml 89,665,747 | 23.2 | zip, too_large | member (document.xml over 67,108,864) |
| 1913500_pdf.docx | 3,998,943 | 4,127,216 | -128,273 (3.1 %) | word/document.xml 67,349,556 | 16.9 | zip, too_large | member (240,692 bytes, 0.36 %, over) |

- No other limit is exceeded; "over ratio 100" does not hold. The image check is not the reason locally (BuFI 263 raster members, 135,513,911 pixels; 1913500 no media).
- Proven for the local files only: both differ from the CI size by far more than 1 KiB, so check and limit of the CI files are unproven (the CI files are larger, which fits but does not prove it; for 1913500 the local margin is only 0.36 %). The next CI run logs the refusing check (SOFFICE-CORPUS-REFUSAL) and settles it.

## Corrected expectation (test_container_corpus.py)

- BUFI_DERIVED = ("BMBF_BuFI-2024_Hauptband_pdf.odt",), assertion unchanged.
- TOO_LARGE_DERIVED = ("BMBF_BuFI-2024_Hauptband_pdf.docx", "1913500_pdf.docx"): (ergebnis, grund, soffice_ende) == ("failed", "too_large", None) and "converting" not in stufen; only what run 46230000839 shows on both arches.
- The check name is logged only (SOFFICE-CORPUS-REFUSAL doc= stages= check= verdict= limit=, computed in the test process by tests/refusal.first_refusal, never in the product), not asserted, because the sizes were not reproduced.

## New risk cases (ours measured locally at side 8000, all equal the prediction)

| Case | Bytes at 8000 | ours | LO predicted | Refuted when | Code change if refuted (later quick) |
|------|---------------|------|--------------|--------------|--------------------------------------|
| base_bmp_rle8 | 1,142 (16 x 16) | 256 | pdf, no decode | soffice not pdf (asserted) | fix the builder |
| ctl_bmp_rle8 | 529,078 | 64,000,000 | yes | decoded=no (asserted) | fix the measurement |
| bmp_rle4_valid | 528,118 | 64,000,000 | yes | decoded=no (overcount, safe) | none |
| bmp_rle8_planes_0, bmp_rle8_planes_7 | 529,078 | 0 | no | decoded=yes | count planes != 1 by area in imagecheck._bmp, re-run the font seed probe |
| bmp_rle8_bits_3 | 528,086 | 0 | no | decoded=yes | accept the bit count LO accepts, or count unknown bit counts by area |
| bmp_ba_rle8_large_second | 529,928 | 256 | no (first bitmap only) | decoded=yes | walk the BA chain and take the largest |
| bmp_stream_twin | 192,000,018 | 0 | no decode; delta about 150,000 KiB | delta under 93,750 KiB | none if confirmed: the five ambiguous 7ze rows read as not decoded |
| ctl_tiff_deflate | 1,000,140 | 64,000,000 | yes, delta about ctl_tiff minus about 187,500 KiB | decoded=no (asserted) | fix the measurement |

Every compact member passes zipcheck.check_zip, so a compact implausible BMP read decoded=yes is a real undercount.

## How to read the next CI log

- SOFFICE-CORPUS-REFUSAL: 1800107_pdf.odt/.docx expected check=image; both docx expected check=zip limit=member if CI behaves as locally.
- bmp_stream_twin delta against the five ambiguous 7ze rows (about 148,000 to 150,700 KiB).
- planes_0, planes_7, bits_3, ba_rle8_large_second must read decoded=no against ctl_bmp_rle8.
- ctl_tiff_deflate against ctl_tiff.

## Budget

53 runs (44 + 9), far under RISK_BUDGET_S 1500 s; amd64 only; job ids 990_800 to 990_852.

## Gates

ruff check and format (148 files) green; pyright latest 0 errors; vulture clean. Full pytest 1913 passed, 77 skipped (1898 + 15 new). Diff of backend/src, ci, .github and scripts against a7a16e7: empty.

## Deviations

1. [Rule 1] The frame behaviour PNG needs an empty IDAT, otherwise the strong PNG signature makes it damaged.
2. [Rule 2] refusal.py adds the limit word "type" (raster type without a parser); "frame" means one member too_large by itself.
3. [Process] Task B builders written before their tests; RED not observed for Task B, observed for Task A.
4. [Rule 3] bmp_ba_small_first refactored onto _bitmap_array, pinned byte identical at side 64.
5. ctl_tiff_deflate shares key (tiff, docx) with ctl_tiff; control_delta is read only for APNG/GIF.
6. No TOO_LARGE_REFUSAL constant (sizes not reproduced).
7. SUMMARY.md written by the orchestrator from the hand-back (tool restriction for the executor).

## Measurement risks

1. Local 26.2.4.2 writes a different DOCX than 25.2.3 (confirmed, 3 to 4 % smaller); the limit is proven locally only, the next CI log decides.
2. RLE palette bitmaps may be kept at another depth; ctl_bmp_rle8 shows the real delta.
3. bmp_stream_twin assumes the import reads the whole media part.
4. bmp_dib_14 has no compact variant; the stream twin answers it.

Push pending (owner).

## CI result (run 46238932211, commit 0a0e9ff, 29.11.2026)

All workflows green; Container suite amd64 41 passed (11:33), arm64 40 passed, 1 skipped.

- SOFFICE-CORPUS-REFUSAL on both arches: BMBF_BuFI-2024_Hauptband_pdf.docx and 1913500_pdf.docx check=zip verdict=too_large limit=member; 1800107_pdf.docx and .odt check=image verdict=too_large limit=package. The local reading holds for CI: proven.
- bmp_stream_twin (192 MB stream, unreadable header, no decode possible): VmHWM delta 149,276 KiB, the same as the five ambiguous 7ze rows (bmp_dib_14, bmp_planes_0, bmp_planes_7, bmp_bits_3, bmp_ba_small_first: 148,372 to 150,116 KiB). Those deltas are the stream read, not decoding: measurement risk 7 confirmed, the rows read as not decoded.
- Compact RLE rows against ctl_bmp_rle8 (delta 40,452 KiB, decoded=yes) and bmp_rle4_valid (decoded=yes): bmp_rle8_planes_0, bmp_rle8_planes_7, bmp_rle8_bits_3 and bmp_ba_rle8_large_second all decoded=no (delta under 100 KiB). LibreOffice refuses implausible BMP headers and reads only the first bitmap of a BA array: the image check's rules are confirmed, no code change.
- ctl_tiff_deflate delta 524,592 KiB against ctl_tiff 711,080 KiB: 186,488 KiB less, about the 187,500 KiB of the uncompressed stream; the uncompressed controls held the stream as well.

Every open risk of 261129-7ze and 261129-aq1 is closed by measurement; no follow-up code change.
