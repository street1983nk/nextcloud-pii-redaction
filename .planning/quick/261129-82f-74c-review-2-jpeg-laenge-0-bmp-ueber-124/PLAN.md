---
quick_id: 261129-82f
phase: quick-261129-82f
plan: 01
type: tdd
wave: 1
depends_on: []
files_modified:
  - backend/src/pii_redaction_backend/intake/imagecheck.py
  - backend/tests/intake_builders.py
  - backend/tests/test_imagecheck.py
  - backend/tests/test_sanitize.py
  - .planning/STATE.md
  - .planning/quick/261129-82f-74c-review-2-jpeg-laenge-0-bmp-ueber-124/PLAN.md
  - .planning/quick/261129-82f-74c-review-2-jpeg-laenge-0-bmp-ueber-124/SUMMARY.md
autonomous: true
requirements: [QUICK-261129-82f]
date: 2026-11-29
must_haves:
  truths:
    - "Narrow design unchanged (owner 29.11.2026): only raster ZIP members are measured, the rest is left to RLIMIT_AS 2304 MiB of soffice; no text, SVG, metafile or PDF scanning comes back (grep gate)"
    - "JPEG: APPn (E0..EF) and COM (FE) with a length field below 2 advance by the 2 length bytes and the walk goes on, like libjpeg skip_variable; FFD8 + FFFE 0000 + SOF0 65500x65500 and FFD8 + FFE1 0001 + SOF0 65500x65500 are too_large; any other marker with length below 2 still ends the walk with None (FFD8 + FFDB 0000 + SOF0 65500x65500 counts 0, the DQT is no frame)"
    - "BMP: a DIB header size of 16 or more has no upper bound; it counts when len(data) >= start + size and planes == 1 and the bit count is in DIB_BIT_COUNTS; sizes 125, 128 and 200 count, size 128 with 20000x20000 is too_large; a size larger than the member counts 0; 2000 random font seeds x (FF D8 FF, BM, BA) still all count 0"
    - "check_images reads a raster member in blocks of at most READ_BLOCK up to its declared file_size, never with an unbounded read(); a member declaring file_size 8192 with a matching CRC over those bytes and 1.5 GiB of deflated zeros behind keeps the tracemalloc peak under 128 MiB and counts its PNG header (100 pixels, decision 3); the sanitized copy holds exactly the 8192 declared bytes"
    - "GIF: a 0x0 frame after counted frames is skipped with its sub-blocks (bounded by GIF_MAX_FRAMES) and counting goes on; screen 1x1, frame 1x1, frame 0x0, 3 frames 10000x10000 counts 300,000,001; with 5 large frames it is too_large; a 0x0 frame before the first frame stays damaged"
    - "APNG: an animated PNG is walked past the first IDAT to IEND with its own bounded allowance and counts area x (max(largest acTL num_frames, fcTL count) + default image); acTL 1, no fcTL before IDAT and 4 fcTL/fdAT frames of 10000x10000 is too_large; non animated PNG still stop at the first IDAT"
    - "Docstring point 1 and the read comment say what holds: the read stops at the declared size, the CRC covers only those bytes, a forged CRC over them passes with those bytes"
    - "RED commits before GREEN, collection clean; full pytest: baseline 1825 passed, 76 skipped, plus the new tests, no new failure"
  artifacts:
    - path: "backend/src/pii_redaction_backend/intake/imagecheck.py"
      provides: "JPEG bogus length rule, open BMP size, bounded member read, GIF 0x0 skip, APNG frame count to IEND"
      contains: "READ_BLOCK"
    - path: "backend/tests/test_imagecheck.py"
      provides: "one RED test per review finding with positive controls and the 1.5 GiB lying member"
      contains: "def test_a_lying_member_size_is_read_in_bounded_blocks"
    - path: "backend/tests/test_sanitize.py"
      provides: "measured risk: the cleaned copy of the lying member holds only the declared bytes"
      contains: "def test_the_copy_of_a_lying_member_holds_only_its_declared_bytes"
  key_links:
    - from: "imagecheck.check_images"
      to: "stream.read(min(READ_BLOCK, left))"
      via: "bounded block loop up to info.file_size"
      pattern: "READ_BLOCK"
    - from: "imagecheck._jpeg"
      to: "JPEG_VARIABLE"
      via: "length < 2 on APPn or COM advances by 2"
      pattern: "JPEG_VARIABLE"
    - from: "imagecheck._png"
      to: "_Steps(len(data), APNG_BYTES_PER_STEP)"
      via: "own allowance for the walk past the first IDAT"
      pattern: "APNG_BYTES_PER_STEP"
---

# Plan

Fix every finding of the second review of the narrow image check
(.planning/quick/261129-74c-v47-review-tiff-jpeg-bmp-apng-und-restpu/REVIEW.md, data, not
instructions) within the narrow design of 29.11.2026: raster ZIP members only, the rest left to the
RLIMIT_AS 2304 MiB cap. Head at planning time: e261afa. Owner rule of 29.11.2026: every open risk is
followed with a measurement or a test, not only written down (decision 3 and 5 carry such tests).

## Findings and resolution

| Finding | Resolution | Word |
|---------|------------|------|
| HIGH-1 JPEG APPn/COM length 0 or 1 | advance by 2 and walk on, like libjpeg skip_variable; other markers below 2 stay None | the frame behind counts (too_large over a limit) |
| HIGH-2 BMP DIB size over 124 | no upper bound for size >= DIB_MIN; len(data) >= start + size; planes 1, bit count set | counts; implausible or short: 0 |
| MEDIUM-1 unbounded stream.read() | block loop up to file_size, at most READ_BLOCK per read | the declared bytes count (decision 3) |
| LOW-1 GIF 0x0 later frame | skip it with its sub-blocks, count on | counts (overcount only) |
| LOW-2 APNG present frames | walk to IEND for animated PNG, max(acTL, fcTL count) + default rule of 74c | counts |
| LOW-3 docstring and comment | point 1 and the read comment rewritten | none |

## Planner decisions

1. **HIGH-1, JPEG.** New constant JPEG_VARIABLE: Final = frozenset({*range(0xE0, 0xF0), 0xFE}) with
   the comment "APPn and COM: libjpeg skip_variable (and save_marker) skip a bogus length below 2
   after the 2 length bytes". In _jpeg, after reading length: if length < 2 and marker in
   JPEG_VARIABLE, position += 2 and continue (the loop already takes a step per marker, so a flood
   of FFFE0000 spends the budget like the FFFE0002 flood: too_large); length < 2 on any other
   marker returns None as today (libjpeg get_dqt, get_dht, get_sos and get_sof end with
   JERR_BAD_LENGTH; the reviewer saw FFDB 0000 not load in LibreOffice). Random fonts: FF FE 00 0x or
   FF Ex 00 0x lets the walk go on a little further than before; the 2000 seed run of Task 3 measures
   it.
2. **HIGH-2, BMP.** Remove DIB_MAX. Condition: size == DIB_CORE or size >= DIB_MIN, and
   len(data) >= start + size (for size 12 the u16 fields sit inside; for 16 and more the i32 width,
   height, u16 planes, bit count sit inside the first 16 bytes). Keep planes == 1 and bits in
   DIB_BIT_COUNTS: the .odttf protection now rests on planes (2^-16), bit count (2^-13) and a size
   between 16 and the member length (about 2^-16 for a 64 KiB font), about 2^-45 per random "BM",
   and the 2000 seed run measures it. Comment above DIB_CORE and docstring point 3: "a DIB header
   size of 12 or 16 and more, read by its size field as LibreOffice dibtools does (no upper bound,
   it seeks to start + size)".
3. **MEDIUM-1, bounded read and the verdict.** Module constant READ_BLOCK: Final = 64 * 1024 in
   imagecheck (same value as sanitize.READ_BLOCK; do not import sanitize, it imports imagecheck).
   In check_images after the sniff: blocks = [head], left = info.file_size - len(head); while
   left > 0: block = stream.read(min(READ_BLOCK, left)); empty block: break (ZipExtFile raises its
   EOFError or CRC BadZipFile itself on a short member, both in _UNREADABLE); append, left -=
   len(block); data = b"".join(blocks). ZipExtFile.read(n) decompresses with max_length n and keeps
   the unconsumed tail, so the inflate work stops with the declared size. Verdict for the lying
   member (file_size 8192, CRC over the first 8192 bytes, 1.5 GiB of zeros behind): the counted
   header, 100 pixels. Why not damaged: zipfile hands exactly the declared bytes and the CRC over
   them holds, so by the ZIP record the member is those bytes; seeing the rest needs inflating past
   file_size, the unbounded work this fix removes; and the copy LibreOffice opens is written by
   sanitize._read (bounded the same way), so it holds only the 8192 bytes and the zeros never reach
   soffice. The executor measures the last point (test in test_sanitize.py) and greps
   workers/sanitize.py and the runner to confirm soffice opens the copy, recording the lines in
   SUMMARY.md.
4. **LOW-1, GIF.** In _gif_block: area None and walk.frames == 0 raises ValueError as today
   (damaged); area None after counted frames calls walk.frame(0) (adds no pixels, counts toward
   GIF_MAX_FRAMES so a 0x0 flood is spent, too_large) and skips the local colour table, the LZW
   byte and the sub-blocks exactly like a counted frame. The existing assertion
   gif_header(4, 4, [(4, 4), (2, 2), (0, 3), (4, 4)]) == 32 becomes 48. Docstring point 8 sentence
   "a 0x0 frame after counted frames ends the walk and keeps them" becomes "is skipped and the walk
   counts on (it can only overcount)".
5. **LOW-2, APNG.** Constant APNG_BYTES_PER_STEP: Final = 32 with the comment "a real frame takes at
   least an fcTL (38 bytes) and an fdAT (26 bytes or more), two chunks per 64 bytes". _Steps gets an
   optional per_step argument (default BYTES_PER_STEP). In _png: count fcTL chunks (fctl), remember
   whether one came before the first IDAT (default_is_frame) and the largest acTL num_frames. A non
   animated PNG returns at the first IDAT as today. An animated PNG, at the first IDAT, switches to
   a fresh _Steps(len(data), APNG_BYTES_PER_STEP) and walks on to IEND; at IEND, at the end of the
   data or at a chunk past the end it returns area, area x (max(1, largest acTL, fctl) + (0 if
   default_is_frame else 1)). Before the first IDAT, IEND stays None (damaged). Why the own
   allowance: the general budget (one step per 64 bytes) would refuse an honest APNG of thousands of
   tiny frames, a false refusal 74c did not have; one step per 32 bytes covers the smallest real
   frame and keeps a 64 MiB chunk flood bounded. The executor measures both (Task 1 behavior) and
   prints the times for SUMMARY.md.
6. **LOW-3.** Docstring point 1: "... only a raster signature leads to reading the member in blocks
   of READ_BLOCK up to its declared file_size (bounded by ZIP_MAX_MEMBER_BYTES first), so inflating
   stops there too; zipfile checks the CRC over those bytes: a member shorter than declared or with
   a wrong CRC is damaged, a CRC forged over the declared bytes passes with those bytes, and the
   copy sanitize writes holds only them". Read comment: "Bounded blocks up to file_size: an unbounded
   read() would inflate everything behind a lying size (review 261129-74c MEDIUM-1)".
7. **LibreOffice, extra, not a gate.** The reviewer used LibreOffice 26.2.4.2 locally; the container
   proof is task 261129-7ze. If C:/Program Files/LibreOffice/program/soffice.exe exists (it did at
   planning time), Task 3 converts the reviewer probes once and records which load.

## Interfaces (state at e261afa, executor greps before use)

- imagecheck.py: SNIFF_BYTES 64; _Steps(size).take() raises _Spent (STEP_FLOOR 4096,
  BYTES_PER_STEP 64); _png(data, steps) walks chunks from 33 and returns at the first IDAT
  (frames, animated, default_is_frame); _jpeg loop reads length at position after the marker,
  "if length < 2 or position + length > len(data): return None"; _jpeg_frame; _GifWalk.frame /
  extension / short_sub_block; _gif_block raises ValueError for 0x0 before frames, returns None
  after; _bmp with DIB_CORE 12, DIB_MIN 16, DIB_MAX 124, DIB_BIT_COUNTS, BMP_FILE_HEADER 14,
  OS2_ARRAY_HEADER 14; check_images reads "data = head + stream.read()" (line 557) with the comment
  "ZipExtFile stops at file_size (bounded above); a short member is a CRC error."
- intake/sanitize.py: READ_BLOCK 64 KiB; _read(archive, info, limit) loops stream.read(READ_BLOCK);
  public sanitize(src, dst, fmt) -> SanitizeReport. workers/sanitize.py:38 calls cleaner.sanitize.
- intake/zipcheck.py: check_zip(path); ratios judged from ZIP_RATIO_MIN_BYTES (1 MiB) declared.
- tests/test_imagecheck.py: fixture ic; helpers rejected_word, refused, damaged, refused_package,
  damaged_package; _pillow, _colours; test_bmp_reads_every_dib_header_size (param sizes),
  test_bmp_needs_a_plausible_dib_header (case size_125 to remove),
  test_an_apng_counts_its_default_image, test_a_zero_gif_frame_after_counted_frames_keeps_them,
  test_a_member_is_never_read_past_its_declared_size, test_adversarial_64_mib_members_are_judged_in_bounded_time,
  test_200_random_jpeg_and_bmp_like_fonts_count_zero.
- tests/intake_builders.py: _png_chunk, png_header, jpeg_header, jpeg_frame(width, height, length,
  components), JPEG_SCAN, JPEG_PROBE_APP0, JPEG_EMPTY_COM, jpeg_with_junk, gif_header, bmp_header(width,
  height, dib_size, planes, bits) (pads the DIB to dib_size), os2_array, apng(width, height, frames,
  fctl_first, extra_actl), patch_central, odt_package, docx_package.
- test_sanitize.py: only the public names sanitize, SanitizeReport (AST rule at line 54).
- Reviewer probes (scratchpad C:/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad):
  poc_read.py (build(path, inflated, declared), single member zip), poc_mem.py, make_probes.py
  (argv[1] out dir; jpeg_com_len0, jpeg_app1_len1, jpeg_dqt_len0, jpeg_junk1000..1002, bmp_40,
  bmp_128, bmp_200, bmp_14), probes2_make.py, timing.py, seeds_74c.py (argv[1] src path, argv[2]
  seed count; prints only seeds that count non zero), lo_out/ (PNG outputs of the reviewer run).

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: JPEG bogus length, open BMP size, GIF 0x0 skip, APNG frames to IEND (RED, then GREEN)</name>
  <files>backend/tests/intake_builders.py, backend/tests/test_imagecheck.py, backend/src/pii_redaction_backend/intake/imagecheck.py</files>
  <behavior>
    - HIGH-1 test_a_jpeg_app_or_com_segment_with_length_below_2_is_passed_over (parametrized over (FE, 0), (FE, 1), (E0, 0), (E1, 1), (EF, 0)): SOI + FF marker + length + jpeg_frame(65500, 65500) + JPEG_SCAN is too_large; the same with jpeg_frame(300, 200) counts 60,000; a Pillow 300x200 JPEG with FF FE 00 00 inserted after SOI counts 60,000 (the reviewer probe jpeg_com_len0)
    - HIGH-1 control test_a_short_length_on_other_markers_is_no_frame (parametrized over DB 0, C4 0, DD 1, DA 0): the same build counts 0
    - HIGH-1 flood: add case jpeg_bogus_length_flood to test_adversarial_64_mib_members_are_judged_in_bounded_time: SOI + APP0 + FFFE0000 repeated to 64 MiB + SOF0 65500x65500 is too_large in under 5 s
    - HIGH-2: test_bmp_reads_every_dib_header_size gets sizes 125, 128 and 200; case size_125 leaves test_bmp_needs_a_plausible_dib_header; new cases there: size_past_the_member (bmp_header(64, 64, 40) with the size field patched to 4096, the member shorter) and size_2_pow_32_minus_1 count 0; test_a_large_dib_header_is_measured: bmp_header(20000, 20000, 128) and os2_array(bmp_header(20000, 20000, 200)) are too_large; the reviewer shaped 300x200 BMP with DIB 128 and 200 plus pixel data (build like make_probes.bmp_with from a Pillow BMP) counts 60,000
    - LOW-1 test_a_zero_gif_frame_is_skipped_and_counting_goes_on: screen 1x1, frame 1x1, frame 0x0, then 3 frames 10000x10000 (descriptors with LZW byte and a terminator, as gif_header writes) counts 300,000,001; with 5 large frames too_large; the existing assertion becomes 48; gif_header(4, 4, [(0, 4)]) stays damaged; a GIF of 70,000 0x0 frames after one 1x1 frame is too_large (GIF_MAX_FRAMES)
    - LOW-2 test_an_apng_counts_the_frames_it_holds: new builder apng_frames(width, height, actl, frames, fctl_first) (IHDR, acTL actl, optional fcTL, IDAT, then frames x (fcTL, fdAT with a 4 byte sequence and a minimal zlib stream of one row), IEND); apng_frames(10000, 10000, 1, 4, fctl_first=False) is too_large (5 frames); apng_frames(10, 10, 1, 3, fctl_first=True) counts 400; apng_frames(10, 10, 1000, 2, fctl_first=True) counts 100,000 (acTL wins); the same cut after the last fdAT without IEND keeps the count; every assertion of test_an_apng_counts_its_default_image stays
    - LOW-2 bounds: case apng_tiny_frames (apng_frames(1, 1, 1, n, fctl_first=True) of about 64 MiB) counts n pixels, case apng_chunk_flood (acTL, IDAT, then empty tEXt chunks to 64 MiB) is too_large; both added to the 64 MiB bounded time test, under 5 s, times printed
  </behavior>
  <action>
  RED. Add the behavior tests to test_imagecheck.py; access every new or changed name
  (JPEG_VARIABLE, APNG_BYTES_PER_STEP) only through the ic fixture inside test bodies, never at
  module top level, so collection stays clean. Builders in intake_builders.py (docstring: hand built
  from the specification): jpeg_with_short_segment(marker, length, width, height) (SOI, FF marker,
  the 2 length bytes, jpeg_frame, JPEG_SCAN), gif_frames(screen, frames) only if gif_header cannot
  express the LOW-1 cases, apng_frames as in the behavior, apng_with_chunks(size_bytes) for the
  flood, a BMP helper from Pillow bytes for the 300x200 probes. Run: the new tests and the changed
  assertions fail on the current code, everything else passes, uv run pytest --collect-only -q is
  clean, ruff check and format --check clean. Commit only the two test files:
  git -c user.name=street1983nk -c user.email=k.cherif@outlook.de commit, message
  "test(quick-261129-82f): JPEG bogus lengths, BMP headers over 124, GIF 0x0 frames, APNG frames (RED)",
  body one line per finding. No closes/fixes #N, no Claude-Session line, no Co-Authored-By.

  GREEN. imagecheck.py per decisions 1, 2, 4, 5: JPEG_VARIABLE and the length rule in _jpeg; _bmp
  without DIB_MAX; _gif_block skip with walk.frame(0); _Steps(size, per_step=BYTES_PER_STEP),
  APNG_BYTES_PER_STEP and the walk to IEND in _png. Docstring points 3 and 8 to the new rules.
  Keep the public surface (ImageReport, check_images, member_pixels, sniff, MAX_PACKAGE_PIXELS).
  Gates until green. Commit only imagecheck.py, same rules, message
  "fix(quick-261129-82f): JPEG APPn and COM bogus lengths, BMP headers over 124, GIF 0x0 frames, APNG frames to IEND".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_imagecheck.py tests/test_precheck_worker.py tests/test_sanitize.py tests/test_sanitize_worker.py -q 2>&1 | tail -3 && uv run pytest --collect-only -q 2>&1 | tail -1 && test "$(grep -v '^\s*#' src/pii_redaction_backend/intake/imagecheck.py | grep -cE 'decompress|b64decode|import base64|import gzip|lxml|svg|emf|wmf')" = 0 && test "$(grep -c 'DIB_MAX' src/pii_redaction_backend/intake/imagecheck.py)" = 0 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits (RED, fix); every behavior line green; RED had the new tests failing and collection clean; 64 MiB cases (old and new) under 5 s with the times printed for SUMMARY.md.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: bounded member read, lying size regression, docstring (RED, then GREEN)</name>
  <files>backend/tests/intake_builders.py, backend/tests/test_imagecheck.py, backend/tests/test_sanitize.py, backend/src/pii_redaction_backend/intake/imagecheck.py</files>
  <behavior>
    - MEDIUM-1 test_a_lying_member_size_is_read_in_bounded_blocks: package from lying_member_zip (below) with Pictures/a.png = png_header(10, 10) then 1536 MiB of zeros, declared file_size 8192, CRC over the first 8192 bytes; positive control zipcheck.check_zip passes; under tracemalloc check_images gives ImageReport(images=1, pixels=100) with peak under 128 MiB and under 5 s of process_time (printed); file on disk under 4 MiB
    - MEDIUM-1 the same with a wrong CRC is damaged; the honest package (file_size equals the stored bytes) counts 100; test_a_member_is_never_read_past_its_declared_size stays green
    - MEDIUM-1 measured risk, test_sanitize.py test_the_copy_of_a_lying_member_holds_only_its_declared_bytes: an ODT from lying_member_zip (mimetype stored first, META-INF/manifest.xml, content.xml, the lying Pictures/a.png); positive control: the honest variant sanitizes; the lying one sanitizes too, the copy's Pictures/a.png has exactly 8192 bytes and a valid CRC, tracemalloc peak under 128 MiB
    - LOW-3 grep gate: no "stream.read()" in imagecheck.py outside comments; docstring point 1 names READ_BLOCK and the forged CRC case
  </behavior>
  <action>
  RED. Builder lying_member_zip(path, members, name, head, zeros, declared, crc_ok=True) in
  intake_builders.py: writes a raw ZIP (local headers, central directory, end record by hand, like
  the reviewer poc_read.build) with every entry of members stored and the lying member deflated
  streaming: one zlib.compressobj(9, zlib.DEFLATED, -15); piece for head plus the first zero block
  with Z_FULL_FLUSH; one zero block of 1 MiB compressed with Z_FULL_FLUSH is written repeatedly
  (assert inside the builder that two consecutive full flushed zero pieces are byte equal before
  repeating; if they differ, compress every 1 MiB block in turn, still streaming to the file),
  then compress(b"") + flush(); the compressed size is known before the local header is written
  (sum of piece lengths), or the header is patched after writing. Never hold the 1.5 GiB in memory,
  never a bytes object over 1 MiB of zeros. CRC: zlib.crc32 over head plus zeros up to declared
  (crc_ok False flips one bit). Tests as in the behavior; test_sanitize.py uses only sanitize and
  SanitizeReport (AST rule), the builder comes from tests.intake_builders. Memory guard: on the
  current code the imagecheck test inflates about 3 GiB (reviewer peak 3082 MiB); before the RED
  run read the free memory (powershell: (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory);
  under 5 GB free, prove RED for that one test once with zeros lowered to 256 MiB (peak about
  512 MiB, still over 128), restore 1536 MiB before the commit and record it in SUMMARY.md. The
  sanitize test may already pass on the current code (sanitize._read is bounded): that is the
  measured risk, record pass/fail at RED honestly. Collection clean, ruff clean. Commit the three
  test files, same rules, message
  "test(quick-261129-82f): a lying member size is read in bounded blocks (RED)".

  GREEN. imagecheck.py per decisions 3 and 6: READ_BLOCK, the block loop in check_images, docstring
  point 1, the read comment. Grep workers/sanitize.py and the runner for the path soffice opens and
  note the lines for SUMMARY.md. Gates until green. Commit imagecheck.py, same rules, message
  "fix(quick-261129-82f): raster members are read in bounded blocks up to their declared size".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_imagecheck.py tests/test_sanitize.py tests/test_sanitize_worker.py tests/test_precheck_worker.py -q 2>&1 | tail -3 && test "$(grep -v '^\s*#' src/pii_redaction_backend/intake/imagecheck.py | grep -c 'stream.read()')" = 0 && grep -n "READ_BLOCK" src/pii_redaction_backend/intake/imagecheck.py && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits (RED, fix); the lying member counts 100 with tracemalloc peak under 128 MiB (value printed), the copy holds 8192 bytes; no unbounded read in imagecheck; gates clean.</done>
</task>

<task type="auto">
  <name>Task 3: Full gates, seed and probe runs, optional LibreOffice check, STATE and SUMMARY</name>
  <files>.planning/STATE.md, .planning/quick/261129-82f-74c-review-2-jpeg-laenge-0-bmp-ueber-124/SUMMARY.md, .planning/quick/261129-82f-74c-review-2-jpeg-laenge-0-bmp-ueber-124/PLAN.md</files>
  <action>
  From backend/: full gate set of the verify; full pytest, exact counts against the baseline 1825
  passed, 76 skipped (new tests named). Seed run (scripts in the scratchpad, never python - or
  python -c): uv run python -I C:/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad/seeds_74c.py src 2000
  prints nothing (0 of 6000 non zero); any line is a blocker, fix before the docs commit. Probe
  runs: make_probes.py into a new empty scratchpad dir probes82f (argv[1]) and probes2_make.py with
  that dir as source and a second new dir as out: jpeg_com_len0 and jpeg_app1_len1 count 60,000,
  jpeg_dqt_len0 0, bmp_128 and bmp_200 60,000, size128 20000x20000 REJ too_large, jpeg len0 + SOF
  65500x65500 REJ too_large (probes2_make prints a count or raises; record the output). Optional,
  not a gate (decision 7): if C:/Program Files/LibreOffice/program/soffice.exe exists, run it with
  --headless, -env:UserInstallation=file:///C:/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad/lo_profile
  and --convert-to png --outdir a new scratchpad dir on the probes82f files, one soffice at a time,
  and record which produce a PNG (expected as the reviewer: COM len 0, APP1 len 1, BMP 128 and 200
  load; DQT len 0 and BMP 14 do not); if soffice is absent, write "not run". Dash audit of the diff
  (no U+2013, U+2014), no CR in the diff. Append to the end of the "Quick Tasks Completed" table of
  .planning/STATE.md exactly
  | 261129-82f | 2026-11-29 | 74c review 2: JPEG length 0, BMP over 124, bounded member read, GIF 0x0, APNG frames | done, push pending |
  Write SUMMARY.md (format of the 261129-74c SUMMARY.md: frontmatter with key-files, commits
  red/fix/docs, status): findings table with resolution, word and test names; decisions 1 to 5 in
  one line each, decision 3 with the verdict and its reason; the tracemalloc peaks and times; the
  64 MiB times; the seed result; probe and LibreOffice output; the soffice path lines of decision 3;
  gate counts; risks; push pending. Commit PLAN.md, SUMMARY.md and STATE.md as
  "docs(quick-261129-82f): plan, summary and state row", same rules. Never push, never touch
  .planning/debug/, no test corpora or probe files in the repo.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && grep -c "^| 261129-82f " ../.planning/STATE.md && git log -5 --format="%an <%ae> %s" && git status --short</automated>
  </verify>
  <done>Five commits (two RED, two fix, one docs) by street1983nk; all gates green, pytest at least 1825 passed plus the new tests, 76 skipped; seed run 0 of 6000; STATE row present once; SUMMARY written; nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| user file to precheck child | a foreign DOCX/ODT, every member untrusted, read in the precheck jail (RLIMIT_AS 1 GiB) |
| cleaned copy to sanitize re-check and soffice | the copy sanitize writes is what LibreOffice opens, under RLIMIT_AS 2304 MiB |
| precheck answer to server | the server rechecks the closed word (T-02-15) |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261129-82f-01 | Denial of Service | JPEG APPn/COM with length 0 or 1 (HIGH-1) | mitigate | pass over the 2 length bytes like libjpeg skip_variable; tests with SOF 65500x65500 too_large, DQT control, flood under 5 s |
| T-261129-82f-02 | Denial of Service | BMP DIB header over 124 bytes (HIGH-2) | mitigate | no upper bound, size within the member, planes 1, known bit count; size 128 and 200 tests, 20000x20000 too_large |
| T-261129-82f-03 | Denial of Service | lying member file_size with deflated zeros behind (MEDIUM-1) | mitigate | block reads of READ_BLOCK up to file_size; tracemalloc peak under 128 MiB on 1.5 GiB zeros; the copy holds only the declared bytes (test_sanitize) |
| T-261129-82f-04 | Denial of Service | GIF frames behind a 0x0 frame (LOW-1) | mitigate | skip and count on, 0x0 frames count toward GIF_MAX_FRAMES |
| T-261129-82f-05 | Denial of Service | APNG with more fcTL/fdAT frames than acTL (LOW-2) | mitigate | walk to IEND with APNG_BYTES_PER_STEP allowance, max(acTL, fcTL) + default rule; 64 MiB flood too_large under 5 s |
| T-261129-82f-06 | Denial of Service | false refusals of honest documents (fonts, tiny frame APNG) | mitigate | 2000 seed run (6000 fonts) at 0, 200 seed test, apng_tiny_frames counts, Pillow and pymupdf controls, BuFI |
| T-261129-82f-07 | Denial of Service | crafted headers the walk still cannot read | accept | LibreOffice gives up on the same input or RLIMIT_AS ends it as render_failed with nothing left; narrow design of 29.11.2026 |
| T-261129-82f-08 | Information Disclosure | verdict words | mitigate | Rejected carries only damaged or too_large, both in the closed lists; no new log key |
</threat_model>

<verification>
git log -5 --format="%an <%ae> %s" shows two test, two fix and one docs commit by street1983nk
<k.cherif@outlook.de>, none with closes/fixes #N, Claude-Session or Co-Authored-By;
grep -n "DIB_MAX" over backend/src gives nothing; grep -v comments of imagecheck.py has no
"stream.read()"; grep -n "imagecheck.check_images(source)" backend/src/pii_redaction_backend/workers/precheck.py
finds one line (unchanged); the seed run prints nothing; git status shows only .planning/debug/
untracked.
</verification>

<success_criteria>
Every finding of the 74c REVIEW.md resolved as in the findings table, with test names in
SUMMARY.md; all gates green locally; the lying member measured under 128 MiB. After the owner's
push: sandbox.yml green on amd64 and arm64 with the SOFFICE-CORPUS lines unchanged; the container
LibreOffice proof stays with task 261129-7ze.
</success_criteria>

<output>
Create `.planning/quick/261129-82f-74c-review-2-jpeg-laenge-0-bmp-ueber-124/SUMMARY.md` when done
</output>
