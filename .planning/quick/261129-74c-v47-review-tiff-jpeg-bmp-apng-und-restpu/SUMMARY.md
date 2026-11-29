---
quick_id: 261129-74c
phase: quick-261129-74c
plan: 01
type: tdd
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/src/pii_redaction_backend/intake/imagecheck.py
    - backend/src/pii_redaction_backend/intake/sanitize.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/tests/intake_builders.py
    - backend/tests/test_imagecheck.py
    - backend/tests/test_sanitize.py
    - backend/tests/test_jail_profiles.py
    - .planning/STATE.md
commits:
  red: [dc35efd, 347e17f]
  test_fix: 9d8adaf
  fix: [a570a19, 68de36d]
status: done, push pending
---

# Quick 261129-74c: v47 review fixes: TIFF duplicate tags, JPEG marker search, BMP headers, APNG default image, damaged for unreadable headers

Every finding of the review of the narrow image check (261128-v47 REVIEW.md) fixed inside the narrow design of the owner (29.11.2026): only raster ZIP members are measured, everything else is left to the RLIMIT_AS 2304 MiB of soffice. No text, SVG, metafile, gzip or PDF scanning came back (grep gate 0).

## Findings and resolution

| Finding | Resolution | Word | Tests |
|---------|------------|------|-------|
| H-1 TIFF duplicate 256/257 | a second ImageWidth or ImageLength in one IFD: parser None | damaged | test_a_duplicate_tiff_size_tag_is_damaged |
| H-2a JPEG stray byte | marker search like libjpeg next_marker (regex `(?<=\xff)[^\x00\xff]` from position + 1), junk runs counted, over JPEG_MAX_SKIPS 1000: None | counts, too_large over the limit; over 1000 runs: 0 | test_jpeg_markers_are_found_past_stray_bytes |
| H-2b JPEG step flood | a spent budget is too_large for every kind (_parse catches _Spent first) | too_large | test_a_jpeg_step_flood_is_too_large, 64 MiB jpeg_empty_segments |
| H-2 SOF validity | length == 8 + 3 x Nf, 1 <= Nf <= 10, width and height positive (libjpeg get_sof) | 0 when invalid | test_a_jpeg_frame_header_must_be_valid_for_libjpeg, test_ordinary_jpegs_count_their_frame, test_200_random_jpeg_and_bmp_like_fonts_count_zero |
| M-1 BMP sizes, BA | DIB size 12 or 16..124, planes 1, bit count in {0,1,2,4,8,16,24,32}; "BA" with "BM" at 14 counts its first bitmap | counts; implausible: 0 | test_bmp_reads_every_dib_header_size, test_the_review_bmp_with_a_16_byte_header_is_too_large, test_bmp_needs_a_plausible_dib_header, test_an_os2_bitmap_array_counts_its_first_bitmap |
| M-2 APNG default image | area x num_frames with an fcTL (after acTL) before IDAT, area x (num_frames + 1) without; the largest acTL wins | counts | test_an_apng_counts_its_default_image |
| L-1 GIF 0x0 later frame | after counted frames the walk ends and keeps them | counts / damaged | test_a_zero_gif_frame_after_counted_frames_keeps_them |
| L-2 user word | strong signature with an unreadable header: damaged; limits, spent budget, GIF_MAX_FRAMES, TIFF_MAX_IFDS, member size, BigTIFF and formats without a parser stay too_large | damaged / too_large | test_a_strong_signature_with_an_unreadable_header_is_damaged, test_a_package_with_a_cut_png_is_damaged_and_the_bomb_stays_too_large |
| L-3 cpu_s | docstrings: the RUSAGE_CHILDREN delta includes oosplash and the shell; an OOM kill reads render_timeout only with more than one core busy | none | test_the_runner_names_the_multi_core_oom_corner_of_cpu_s |
| L-4 HEIF brands | heic, heix, heim, heis, hevc, hevx, mif1, mif2, msf1, avif, avis | too_large | 7 new brand cases |
| L-5 dead code, docstring | size check after the read removed (read is `head + stream.read()`); docstring corrected | none | test_a_member_is_never_read_past_its_declared_size (pin) |
| sanitize zlib.error | zlib.error added to sanitize._UNREADABLE | damaged | test_a_deflate_error_is_damaged_in_the_cleaner |

## Decisions

1. Words: damaged for a strong signature whose header cannot be read (broken, not big); too_large for work limits and for raster formats without a parser and BigTIFF (not broken, cannot be bounded without decoding); weak signatures never say damaged.
2. APNG exact, not "+1 always": "+1 always" would overcount every ordinary Pillow APNG by one frame; an fcTL counts only after an acTL.
3. JPEG: one linear marker search plus a junk check, forward only; SOF counts only when libjpeg get_sof takes it, which keeps random .odttf bytes at 0 without a name rule.
4. BMP plausibility (size range, planes 1, known bit count) passes random "BM"/"BA" bytes with about 2^-54.

Container and CI expectations of too_large all rest on the 1800107 pixel bomb, MemoryError or a monkeypatched Rejected; none changed.

## Probes

- Random fonts: 2000 seeds x (FF D8 FF, BM, BA) + 64 KiB random bytes: 0 of 6000 count non-zero. Before the fix 19 of 200 FF D8 FF seeds counted pixels.
- Reviewer probe re-run: TIFF duplicate tags damaged; JPEG plain, one junk byte, 1.2M COM flood too_large; BMP dib16 too_large; APNG 400,000,000; GIF 0x0 after a frame 100; PNG 5M chunks too_large (0.29 s); TIFF 65535 private tags damaged (no size tags).
- 64 MiB times (process_time): jpeg_fill_flood 0.812 s, jpeg_empty_segments 0.641 s, others under 0.3 s.

## Gates

ruff check and format clean; pyright latest 0 errors; vulture clean; full pytest 1825 passed, 76 skipped (baseline 1788 / 76, +37 net). RED: 42 failures on the pre-fix product files, collection clean. Diff without U+2013/U+2014 and CR.

## Deviations

1. [Rule 1] JPEG marker search starts at position + 1 (a lookbehind at position would read the byte in front of the walk).
2. [Rule 1, own test] The stray byte RED case lacked the FF D8 FF signature; corrected in 9d8adaf before GREEN (six commits instead of five).
3. The random font check is its own test; test_obfuscated_docx_fonts_pass is unchanged.
4. Pillow APNG with default_image True is asserted as 3 frames (acTL 2 + default image).
5. fcTL before IDAT counts only after an acTL.
6. _Spent removed from _BROKEN (caught first in _parse).
7. SUMMARY.md and the docs commit by the orchestrator (the executor may not write report files).

## Risks

- libtiff, libjpeg and LibreOffice behaviour from source knowledge, not checked against LibreOffice 25.2 in the container; the RLIMIT_AS cap stays the boundary.
- A real TTF behind an obfuscated FF D8 FF header could hold a valid looking SOF (about 6 x 10^-7 per SOF hit).
- JPEG with more than 1000 junk runs and BMP with implausible headers count 0, left to the cap (accepted).

Push pending (owner).
