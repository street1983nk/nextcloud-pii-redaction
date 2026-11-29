---
quick_id: 261129-82f
phase: quick-261129-82f
plan: 01
type: tdd
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/src/pii_redaction_backend/intake/imagecheck.py
    - backend/tests/intake_builders.py
    - backend/tests/test_imagecheck.py
    - backend/tests/test_sanitize.py
    - .planning/STATE.md
commits:
  red: [f7a5e25, 0febcd7]
  fix: [821afca, ed0884a]
  docs: b9df07f
status: done, push pending
---

# Quick 261129-82f: 74c review 2: JPEG length 0, BMP over 124, bounded member read, GIF 0x0, APNG frames

Every finding of the second review of the narrow image check (261129-74c REVIEW.md) fixed inside the narrow design of the owner (29.11.2026): only raster ZIP members are measured, the rest is left to the RLIMIT_AS 2304 MiB of soffice. No text, SVG, metafile, gzip or PDF scanning came back (grep gate 0, DIB_MAX gate 0). Public surface unchanged.

## Findings and resolution

| Finding | Resolution | Word | Tests |
|---------|------------|------|-------|
| HIGH-1 JPEG APPn/COM length 0 or 1 | JPEG_VARIABLE (E0..EF, FE): length below 2 advances by the 2 length bytes (libjpeg skip_variable); other markers below 2 stay None | the frame behind counts, too_large over a limit | test_a_jpeg_app_or_com_segment_with_length_below_2_is_passed_over (5), test_a_short_length_on_other_markers_is_no_frame, 64 MiB jpeg_bogus_length_flood |
| HIGH-2 BMP DIB size over 124 | DIB_MAX removed; size 12 or >= 16, len(data) >= start + size, planes 1, bit count in DIB_BIT_COUNTS | counts; implausible or past the member: 0 | test_bmp_reads_every_dib_header_size (+125, 128, 200), test_bmp_needs_a_plausible_dib_header, test_a_large_dib_header_is_measured |
| MEDIUM-1 unbounded stream.read() | READ_BLOCK 64 KiB; block loop up to info.file_size | the declared bytes count | test_a_lying_member_size_is_read_in_bounded_blocks, test_a_lying_member_with_a_wrong_crc_is_damaged_and_the_honest_one_counts, test_the_copy_of_a_lying_member_holds_only_its_declared_bytes |
| LOW-1 GIF 0x0 later frame | walk.frame(0), skipped with colour table, LZW byte, sub-blocks; counts toward GIF_MAX_FRAMES | counts (overcount only) | test_a_zero_gif_frame_is_skipped_and_counting_goes_on |
| LOW-2 APNG present frames | animated PNG walked to IEND with APNG_BYTES_PER_STEP 32; area x (max(1, largest acTL, fcTL count) + default image if no fcTL before IDAT) | counts, too_large over a limit | test_an_apng_counts_the_frames_it_holds, 64 MiB apng_tiny_frames, apng_chunk_flood |
| LOW-3 docstring and comment | point 1 and the read comment rewritten (READ_BLOCK, forged CRC) | none | grep gate: no stream.read() outside comments |

## Decisions

1. JPEG: APPn and COM only; a bogus length costs one step, a FFFE0000 flood spends the budget (too_large); DQT/DHT/SOS/SOF/DRI below 2 stay None.
2. BMP: no upper bound; size within the member, planes 1, known bit count: about 2^-45 per random "BM"/"BA".
3. Lying member (8192 declared, CRC over them, 1.5 GiB zeros behind): counted header (100 pixels), not damaged: zipfile hands exactly the declared bytes and their CRC holds; seeing more needs the unbounded inflate this fix removes; the copy soffice opens is written by the bounded sanitize._read and holds only the 8192 bytes (measured).
4. GIF: a 0x0 after counted frames adds no pixels and counts toward GIF_MAX_FRAMES.
5. APNG: own allowance of one step per 32 bytes past the first IDAT, so about 1M honest 1x1 frames count while a 64 MiB chunk flood stays bounded.

## Measurements

- RED task 1 (f7a5e25): 15 failed, 124 passed, collection clean. RED task 2 (0febcd7): free RAM 6.2 GB, full 1536 MiB run: `assert 3270417974 < (128 * 1048576)`, tracemalloc peak 3118.91 MiB; the sanitize copy test was already green at RED (peak 0.32 MiB): the measured risk did not exist there.
- GREEN: lying member peak 0.08 MiB, 0.000 s; sanitize copy holds 8192 bytes with a valid CRC.
- 64 MiB worst cases (process_time): all under 1.5 s (jpeg_fill_flood 1.484 s highest).

## Seeds, probes, local LibreOffice

- Random fonts: 0 of 6000 count non-zero; a crafted BM with DIB 128 counts 60000.
- Local LibreOffice (evidence, not a gate) loads jpeg_plain, jpeg_com_len0, jpeg_app1_len1, jpeg_junk1000, bmp_40, bmp_128, bmp_200 and refuses jpeg_dqt_len0, jpeg_junk1001, jpeg_junk1002, bmp_14. The image check counts every loaded probe and counts 0 for every refused one.

## Gates

ruff check and format, pyright latest 0 errors, vulture green. Full pytest 1847 passed, 76 skipped (baseline 1825/76, +22). Dash audit 0, CR 0.

## Deviations

1. probes2_make.py stops at its first Rejected; a wrapped scratchpad copy records every case.
2. Extra builders: jpeg_after_soi, bmp_with_dib_size, ODT_MEMBERS, iend flag on apng_frames.
3. apng_tiny_frames counts n + 1 (the default image is frame 1 with fctl_first).
4. Extra positive controls in the GIF and APNG tests.
5. SUMMARY.md written by the orchestrator from the hand-back (tool restriction for the executor).

## Risks

The container proof of the LibreOffice behaviour (version of the test image) follows in 261129-7ze.

Push pending (owner).
