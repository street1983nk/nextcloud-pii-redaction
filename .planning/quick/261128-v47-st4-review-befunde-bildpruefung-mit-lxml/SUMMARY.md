---
quick_id: 261128-v47
phase: quick-261128-v47
plan: 01
type: tdd
date: 2026-11-29
key-files:
  created: []
  modified:
    - backend/src/pii_redaction_backend/intake/imagecheck.py
    - backend/src/pii_redaction_backend/intake/limits.py
    - backend/src/pii_redaction_backend/intake/sanitize.py
    - backend/src/pii_redaction_backend/workers/child.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/tests/intake_builders.py
    - backend/tests/test_imagecheck.py
    - backend/tests/test_sanitize.py
    - backend/tests/test_child.py
    - backend/tests/test_jail_profiles.py
    - .planning/STATE.md
commits:
  red: [0d495c6, b310ce7]
  fix: [3788cb1, 26d34e3]
  docs: 6f6a6e9
status: done, push pending
---

# Quick 261128-v47: st4 review fixes, narrow image check: raster members only, the rest left to the cap

Owner decision 29.11.2026 after the plan check of the first v47 plan (six blockers: SVG entity and external subset holes, EMF+ compressed payloads, the font-only rule with fake .rels, scan throughput of about 60 s worst cases, uncharged PDF inflate, size): narrow and safe. The pixel pre-check measures only raster images stored as ZIP members; everything else is left to the RLIMIT_AS 2304 MiB of soffice, which stays the security boundary (render_failed, nothing left).

## Findings of the st4 review and their resolution

| Finding | Resolution | Tests |
|---------|------------|-------|
| CR-01 svg tag hides binary-data | removed with the code, office:binary-data left to the cap | test_members_left_to_the_cap_count_zero[office_binary_data], test_the_review_probes_count_zero_and_raise_nothing (cr01) |
| CR-02 comment/CDATA in binary-data | removed with the code | test_the_review_probes_count_zero_and_raise_nothing (cr02_comment, cr02_cdata) |
| CR-03 non UTF-8 encoding | removed with the code | test_the_review_probes_count_zero_and_raise_nothing (cr03_latin_1) |
| CR-04 data URI spellings | removed with the code, data URIs left to the cap | test_members_left_to_the_cap_count_zero[svg_data_uri, svgz], probes cr04_char_ref, cr04_space |
| CR-05 nesting, RecursionError | removed with the code: _measure is flat, MAX_IMAGE_NESTING deleted | probe cr05_600_levels, test_the_package_limit_lives_in_limits |
| WR-01 EMF/WMF pattern brushes | removed with the code, metafiles left to the cap | probe wr01_pattern_brush, test_members_left_to_the_cap_count_zero[emf_rle8_dib, wmf_rle8_dib, emf_plus_bitmap, svm_with_a_png_bomb] |
| WR-02 offBmiSrc past the record | removed with the code | (as WR-01) |
| WR-03 PDF members | left to the cap, named in the docstring | test_members_left_to_the_cap_count_zero[pdf_with_a_14400_pt_page] |
| WR-04 gzip flood | removed with the code: nothing is inflated | test_members_left_to_the_cap_count_zero[gzip_member, svgz] |
| WR-05 double count in metafiles | removed with the code: no signature scan | (as WR-01) |
| WR-06 JPEG fill bytes cost budget | fill run skipped by one regex search, no step; JPEG is weak | test_jpeg_fill_bytes_cost_no_steps, test_adversarial_64_mib_members_are_judged_in_bounded_time[jpeg_fill_flood] |
| WR-07 false refusals | weak signatures never refuse; BMP only with a valid DIB header size; GIF keeps its frames before trailing bytes | test_a_weak_signature_with_an_unreadable_header_counts_zero, test_bmp_needs_a_valid_dib_header_size, test_a_gif_keeps_its_frames_before_trailing_bytes, test_obfuscated_docx_fonts_pass, test_a_gif_of_many_tiny_frames_passes |
| IN-01 cpu_s delta with more children | overlapping run_child calls report cpu_s None | test_overlapping_children_report_no_cpu_seconds, test_children_one_after_the_other_carry_their_cpu_delta |
| IN-02 dead SIGXCPU branch, ChildTimeout | docstrings, premise test soft == hard | test_the_cpu_limit_is_hard_at_once, test_the_runner_names_the_dead_sigxcpu_branch_and_the_wall_clock |
| IN-03 sanitize leaves dst on BaseException | except BaseException: unlink, raise | test_an_unexpected_failure_propagates_unchanged_and_leaves_no_output, test_a_rejected_from_the_image_check_still_maps_as_before |
| IN-04 peak memory of text scanning | moot: no text scanning, a member is read whole only behind a raster signature | test_members_left_to_the_cap_count_zero |

## Decisions

- Signatures: strong (PNG 8, GIF87a/89a 6, RIFF+WEBP, TIFF 4) refuse an unreadable header; weak (JPEG FF D8 FF, BMP "BM") count it 0; a weak header that parses counts with the limits; BigTIFF refused.
- Raster formats without a parser: refused with a signature of 4 bytes or more (PSD, JPEG 2000 box and codestream, JPEG XL box, QOI, Sun raster, HEIF/AVIF, XPM, XPM2); count 0 with a weak one (JPEG XL codestream FF 0A, PNM, XBM).
- Linear walks: STEP_FLOOR 4096 + len // 64 steps per member, one per PNG chunk, JPEG segment, TIFF entry, WebP chunk; TIFF_MAX_IFDS 4096 with cycle detection; nothing inflated.
- GIF: frames and extension blocks each at most GIF_MAX_FRAMES (65,536); 255 byte sub-blocks cost nothing; short sub-blocks at most STEP_FLOOR + 2 x (frames + extensions); after a frame an unknown block, a walk past the end or trailing bytes keep the frames.
- IN-01: a module level list of live runs; a run that starts while another is live marks both overlapped, an overlapped run reports cpu_s None.

## Left to the cap

SVG and SVGZ (data URIs), office:binary-data and any other text member, gzip members, EMF, WMF, EMF+, SVM, EPS, PICT, MET, TGA, PCX, PDF members, OLE objects and nested ZIPs, raster formats without a parser and a weak signature (JPEG XL codestream, PNM, XBM), and JPEG or BMP whose header the walk cannot read. Each ends under RLIMIT_AS 2304 MiB as render_failed at worst.

## Changed damaged behaviour

check_images reads only the first 64 bytes of a member without a raster signature. A broken deflate stream or CRC error past those bytes of a non-raster member is no longer seen by the pre-check; sanitize reads every member whole, so such a package ends damaged in the sanitize child (Rejected damaged, no dst). Pinned by test_a_broken_non_raster_member_passes_the_image_check and test_a_broken_member_the_image_check_skips_is_damaged_in_the_cleaner.

## Measured 64 MiB worst cases (Windows, time.process_time)

| Member | Bytes | process_time | Answer |
|--------|-------|--------------|--------|
| JPEG FF D8 FF + 0xFF flood | 67,108,864 | 0.234 s | 0 |
| JPEG empty APP0 segments | 67,108,862 | 0.500 s | 0 (step cap, weak) |
| GIF of 1x1 frames | 67,108,860 | 0.031 s | too_large (GIF_MAX_FRAMES) |
| GIF of 1 byte sub-blocks | 67,108,864 | 0.000 s | too_large |
| TIFF 4000 chained IFDs x 1390 entries | 66,744,008 | 0.203 s | too_large (step cap) |
| PNG of empty tEXt chunks before IDAT | 67,108,858 | 0.281 s | too_large (step cap) |

All under the 5 s bound; the caps were not lowered.

## Probe re-run

probe_imagecheck.py and probe_svg_xml.py (scratchpad): all review inputs count 0, no exception, exit 0.

## Gates

- ruff check and format --check (backend, ../scripts, ../ci): clean; pyright latest 0 errors; vulture clean.
- pytest: 1788 passed, 76 skipped (baseline 1759 / 76): 57 st4 items for removed features deleted, 86 new (test_imagecheck.py 71, test_child.py 2, test_jail_profiles.py 7, test_sanitize.py 6).
- grep for decompress, b64decode, base64, gzip or lxml in imagecheck.py outside comments: 0; MAX_EMBEDDED_HITS and MAX_IMAGE_NESTING in backend/src: 0; dash audit of the diff: 0; no CR in the diff (orchestrator).

## TDD

RED 0d495c6 (44 failed, 77 passed) before fix 3788cb1; RED b310ce7 (5 failed, 128 passed) before fix 26d34e3. Collection clean in both.

## Deviations

1. [Rule 3, test fix] The TIFF tests with 4096 and 4097 IFDs carry 300 KB of padding so they meet TIFF_MAX_IFDS and not the step cap; committed with 3788cb1.
2. GIF_MAX_FRAMES bounds image descriptors and extension blocks separately (each 65,536).
3. A GIF frame counts when its descriptor parses; a walk past the end inside its data chain keeps the frame (more pixels counted, never fewer).
4. Added builders gif_short_sub_blocks and scramble_near_the_end; the EMF/WMF builders serve the left-to-the-cap test.
5. [Observation, not fixed here] intake/sanitize.py lacks zlib.error in _UNREADABLE: a deflate error (not a CRC error) would leave sanitize() as zlib.error (dst removed by the new BaseException clause; the sanitize worker maps every Exception to damaged). Follow-up quick task.
6. The executor could not write SUMMARY.md; the orchestrator wrote it from the hand-back. Docs commit 6f6a6e9 holds PLAN.md and the STATE row.

Push pending (owner).
