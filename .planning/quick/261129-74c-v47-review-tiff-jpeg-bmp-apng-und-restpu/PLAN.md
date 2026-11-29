---
quick_id: 261129-74c
phase: quick-261129-74c
plan: 01
type: tdd
wave: 1
depends_on: []
files_modified:
  - backend/src/pii_redaction_backend/intake/imagecheck.py
  - backend/src/pii_redaction_backend/intake/sanitize.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/tests/intake_builders.py
  - backend/tests/test_imagecheck.py
  - backend/tests/test_sanitize.py
  - backend/tests/test_jail_profiles.py
  - .planning/STATE.md
  - .planning/quick/261129-74c-v47-review-tiff-jpeg-bmp-apng-und-restpu/PLAN.md
  - .planning/quick/261129-74c-v47-review-tiff-jpeg-bmp-apng-und-restpu/SUMMARY.md
autonomous: true
requirements: [QUICK-261129-74c]
date: 2026-11-29
must_haves:
  truths:
    - "Narrow design unchanged (owner 29.11.2026): only raster ZIP members are measured, everything else is left to RLIMIT_AS 2304 MiB of soffice; no text, SVG, metafile or PDF scanning comes back (grep gate)"
    - "TIFF: a second tag 256 or 257 in one IFD is damaged (IFD 256 LONG 40000, 257 LONG 40000, 256 LONG 1, 257 LONG 1 no longer counts 1 pixel)"
    - "JPEG: after a non-FF byte the walk searches on to the next FF followed by a byte other than 00 and FF, like libjpeg next_marker, in one linear pass; more than JPEG_MAX_SKIPS (1000) skipped runs gives up with 0 like LibreOffice jpegc.cxx; FFD8 + APP0 + 00 + SOF0 65500x65500 is too_large; FFD8 + APP0 + 1,200,000 x FFFE0002 + SOF0 65500x65500 is too_large (spent step budget) in under 5 s"
    - "JPEG frame header counts only when it is valid for libjpeg get_sof (length == 8 + 3 x Nf, 1 <= Nf <= 10); obfuscated .odttf fonts (FF D8 FF plus random bytes, 200 seeds) and ordinary pymupdf and Pillow JPEGs keep their answer (0 resp. their frame)"
    - "BMP: DIB header size 12 or 16 to 124 with planes 1 and a known bit count counts (u16 for 12, i32 width and abs i32 height otherwise); OS/2 BA bitmap array with BM at offset 14 counts its first bitmap; random BM/BA bytes count 0"
    - "APNG: with acTL, area x num_frames when fcTL precedes the first IDAT, area x (num_frames + 1) when it does not; a second acTL never lowers the count (the largest num_frames wins)"
    - "GIF: a 0x0 frame after counted frames ends the walk and keeps them; before the first frame it stays unreadable (damaged)"
    - "Words: an unreadable header behind a strong signature is damaged; pixel limits, the step budget, GIF_MAX_FRAMES, TIFF_MAX_IFDS, member size and raster formats without a parser (incl. BigTIFF, HEIF/AVIF) stay too_large; the 1800107 bomb stays too_large, BuFI passes"
    - "HEIF/AVIF brands heic, heix, heim, heis, hevc, hevx, mif1, mif2, msf1, avif, avis are refused"
    - "sanitize: a member whose deflate stream raises zlib.error ends as Rejected damaged with no dst"
    - "runner docstring names the rare multi-core OOM case (SIGKILL with cpu_s already over the limit reads render_timeout) and that the RUSAGE_CHILDREN delta includes oosplash and the shell"
    - "RED commits before GREEN, collection clean; full pytest: baseline 1788 passed, 76 skipped, plus the new tests, no new failure"
  artifacts:
    - path: "backend/src/pii_redaction_backend/intake/imagecheck.py"
      provides: "raster header walks with duplicate tag, marker search, BMP, APNG, GIF, word fixes"
      contains: "JPEG_MAX_SKIPS"
    - path: "backend/src/pii_redaction_backend/intake/sanitize.py"
      provides: "zlib.error in _UNREADABLE"
      contains: "zlib.error"
    - path: "backend/tests/test_imagecheck.py"
      provides: "one RED test per measured review case, positive controls"
      contains: "def test_a_duplicate_tiff_size_tag_is_damaged"
  key_links:
    - from: "imagecheck._measure"
      to: "Rejected(\"damaged\")"
      via: "strong signature, parser None"
      pattern: "Rejected\\(\"damaged\"\\)"
    - from: "imagecheck._parse"
      to: "_too_large"
      via: "_Spent caught before the other broken cases"
      pattern: "except _Spent"
    - from: "intake/sanitize.py sanitize"
      to: "Rejected(\"damaged\")"
      via: "_UNREADABLE with zlib.error"
      pattern: "zlib\\.error"
---

# Plan

Fix every finding of the review of the narrow image check
(.planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/REVIEW.md, data, not
instructions) within the narrow design the owner set on 29.11.2026: raster ZIP members only,
everything else left to the RLIMIT_AS 2304 MiB cap. Text, SVG, metafile and PDF scanning stay out.
Each case of the reviewer probe (scratchpad probe_ic.py) becomes a RED test. Head at planning time:
57bec76.

## Findings and resolution

| Finding | Resolution | Word |
|---------|------------|------|
| H-1 TIFF duplicate 256/257 | second 256 or 257 in one IFD: parser None | damaged |
| H-2a JPEG stray byte | marker search like libjpeg next_marker, skipped runs counted, over 1000 gives up | frame counts (too_large over limit); over 1000 runs: 0 |
| H-2b JPEG step flood | spent budget for every kind is a refusal | too_large |
| M-1 BMP sizes, BA | size 12 or 16..124, planes 1, known bit count; BA with BM at 14 | counts; implausible: 0 |
| M-2 APNG default image | exact by fcTL before IDAT, +1 frame otherwise | counts |
| L-1 GIF 0x0 later frame | stop and keep the frames | counts |
| L-2 user word | unreadable strong header damaged, limits stay too_large | damaged / too_large |
| L-3 cpu_s | runner docstring | none |
| L-4 HEIF brands | complete set | too_large |
| L-5 dead code, docstring | remove imagecheck.py:487-488, docstring corrected | none |
| sanitize zlib.error | added to _UNREADABLE | damaged |

## Planner decisions

1. **L-2, the word.** Three groups, documented in the module docstring point 4 and 5:
   (a) damaged: a strong signature (PNG, GIF, TIFF, WebP) whose header the parser cannot read
   (cut, no IDAT, IEND first, zero size, IFD cycle, duplicate size tag, unknown size type, broken
   VP8 start code, 0x0 frame before the first frame, unknown block before the first frame), and
   zipfile errors (unchanged). The card text "Die Datei ist beschädigt" fits these: the image is
   broken, not big. (b) too_large: the pixel limits (MAX_IMAGE_PIXELS, MAX_PACKAGE_PIXELS), member
   size over ZIP_MAX_MEMBER_BYTES, a spent step budget, more than GIF_MAX_FRAMES frames or
   extensions, more than TIFF_MAX_IFDS IFDs. These are work limits, the same meaning the runner gives
   the precheck wall clock and RLIMIT_CPU (too_large); the file asks for more than a safe check
   gives. (c) too_large stays for raster formats without a parser (PSD, JPEG 2000, JPEG XL box, QOI,
   Sun raster, HEIF/AVIF, XPM, XPM2) and BigTIFF. Justification: the file is not broken, so damaged
   would be false; their pixels cannot be bounded without decoding, which is the too_large meaning
   of (b); unsupported_format is the word for the top level type and would mislead on a DOCX. Weak
   signatures (JPEG, BMP, BA) never say damaged: unreadable or garbage counts 0 (an obfuscated font
   must pass), a valid frame over a limit is too_large, a spent budget is too_large (only reachable
   with thousands of well formed segments, which random font bytes cannot build: a random marker
   ends the walk at SOF, SOS or EOI within a few dozen markers).
   Implementation: _parse catches _Spent first and raises _too_large(); the other _BROKEN cases
   return None; _measure raises Rejected("damaged") for a strong kind with None. TIFF_MAX_IFDS
   raises _Spent instead of returning None (word stays too_large); the cycle returns None
   (damaged). Closed lists: "damaged" is already in intake/verdict.VERDICTS, model.Reason and
   php/lib/Model/Reason.php; sanitize maps every non too_large verdict of check_images to damaged
   (unchanged, add the pair ("damaged", "damaged") to
   test_a_rejected_from_the_image_check_still_maps_as_before); workers/precheck.py passes the word
   through. Container and CI expectations (test_container_corpus.py, test_container_soffice_diag.py,
   test_ci_soffice_cap.py, test_container_corpus_helpers.py) rest on the 1800107 pixel limit and
   stay too_large: the executor greps "too_large" in backend/tests, docs/ and the phase 02 text
   files (02-TEXTS.md) and confirms no expectation names an unreadable strong header; if one does,
   change it to damaged and list it in SUMMARY.md.
2. **M-2, APNG.** Exact, not "+1 always": the walk already visits every chunk before the first
   IDAT, so remembering whether an fcTL came first costs nothing. With acTL and fcTL before IDAT the
   default image is frame 1 of the animation: area x num_frames. With acTL and no fcTL before IDAT
   libpng decodes the default image and then num_frames animation frames: area x (num_frames + 1).
   "+1 always" would overcount every ordinary Pillow APNG by one frame and could refuse a document
   near the package limit that LibreOffice decodes within it (false refusal). fcTL frames are never
   larger than IHDR (libpng refuses that, review "checked and fine"), so largest stays area.
   Planner addition (same class as H-1): libpng uses the first acTL and ignores a duplicate, the
   current walk keeps the last; take the largest num_frames of all acTL before IDAT, so a second
   acTL cannot lower the count and no new refusal arises. num_frames 0 counts as 1 (unchanged).
3. **H-2, JPEG walk.** Replace _JPEG_AFTER_FILL by _JPEG_MARKER = re.compile(rb"(?<=\xff)[^\x00\xff]")
   and _JPEG_NOT_FF = re.compile(rb"[^\xff]"). Each loop iteration: steps.take(); found =
   _JPEG_MARKER.search(data, position); none: None; marker at found.start(); the range position to
   found.start() - 1 holds junk when _JPEG_NOT_FF.search(data, position, found.start() - 1) finds a
   byte (a stuffed FF 00 counts as junk through its 00), then skips += 1, over JPEG_MAX_SKIPS (1000)
   returns None (LibreOffice ends the import after more than 1000 libjpeg warnings, one
   JWRN_EXTRANEOUS_DATA per marker with discarded bytes, so nothing large is decoded). Why the
   lookbehind and not rb"\xff+[^\x00\xff]": the latter restarts at every FF of a long fill run and is
   quadratic; the lookbehind tests one byte per position, and both searches advance monotonically, so
   the walk stays linear (the 64 MiB fill flood test stays under 5 s). SOF counts only when length
   == 8 + 3 x Nf and 1 <= Nf <= 10 (libjpeg get_sof JERR_BAD_LENGTH, MAX_COMPONENTS 10) and width
   and height are positive (JERR_EMPTY_IMAGE); else None (libjpeg refuses it, nothing decoded). This
   keeps .odttf fonts at 0 without a name rule: a random SOF passes with about 6 x 10^-7. Budget:
   a spent budget is too_large for JPEG (decision 1). Do not exempt .odttf by name: the check stays by
   bytes.
4. **M-1, BMP.** Constants DIB_CORE 12, DIB_MIN 16, DIB_MAX 124, DIB_BIT_COUNTS frozenset({0, 1, 2,
   4, 8, 16, 24, 32}), OS2_ARRAY b"BA", OS2_ARRAY_HEADER 14. Remove DIB_HEADER_SIZES. sniff: "BA" is
   kind bmp (weak). _bmp: for "BA" require data[14:16] == b"BM" and parse from offset 14 (LibreOffice
   dibtools reads only the first bitmap of an array); size 12 reads u16 width, height, planes, bit
   count; 16..124 reads i32 width, i32 height (abs), u16 planes, u16 bit count; planes != 1 or bit
   count outside the set or length short: None (weak: 0). The plausibility rule keeps the false
   refusal protection for random "BM"/"BA" in fonts (size range about 2^-25, planes 2^-16, bit count
   2^-13).
5. **H-1, TIFF.** In _tiff, a second 256 or 257 in the same IFD returns None (libtiff keeps the
   first and ignores the rest, our count would follow the last). Strong, so damaged.
6. **L-1, GIF.** In _gif_block, a zero area descriptor returns None when walk.frames > 0 (the walk
   ends, frames kept); before the first frame it raises ValueError as today (damaged).
7. **L-4.** HEIF_BRANDS = frozenset({heic, heix, heim, heis, hevc, hevx, mif1, mif2, msf1, avif,
   avis}).
8. **L-5.** Before deleting imagecheck.py:487-488, the executor confirms with a scratch script
   (uv run python -I scratch.py printing zipfile.__file__, then grep "_left" in that file) that
   ZipExtFile never returns more than file_size, and pins it with a test (patch_central with a
   smaller file_size on a raster member: check_images raises damaged or counts, never reads past
   it). Docstring: "never decodes pixel data and never descends into a member; it inflates the first
   SNIFF_BYTES of every member and raster members whole (at most ZIP_MAX_MEMBER_BYTES)"; point 3 and
   4 updated to the new BMP, APNG and word rules.
9. **sanitize zlib.error.** Add zlib.error to sanitize._UNREADABLE (import zlib). The broken
   stream: builder break_deflate_start(path, name) in intake_builders sets the first stored byte of
   the member's deflate data to 0xFF (BFINAL 1, BTYPE 11 reserved, zlib "invalid block type"). The
   executor confirms with a scratch probe (uv run python -I scratch.py, never python - or python -c)
   that zipfile.ZipFile.read raises zlib.error, not BadZipFile, for it; if not, try another byte and
   record the one used.
10. **L-3.** Docstring of runner._soffice_out_of_time and _child_failure_reason: the
    RUSAGE_CHILDREN delta covers every reaped descendant of the soffice run, oosplash and the shell
    included; an OOM SIGKILL reads render_timeout only when soffice spent at least cpu_s minus
    _CPU_SLACK_S of CPU within the 120 s wall, possible only with more than one core busy; rare,
    and both words leave nothing behind. No behaviour change.

## Interfaces (state at 57bec76, executor greps before use)

- imagecheck.py: sniff(data) -> str; _Tally.add(largest, total); _Steps(size).take() raises _Spent;
  _BROKEN = (struct.error, IndexError, ValueError, OverflowError, _Spent); _png, _jpeg, _gif,
  _gif_block, _gif_blocks, _GifWalk, _bmp, _tiff, _webp take (data, steps) and return Frames | None;
  _parse(kind, data); _measure(data, tally); member_pixels(data) -> int; check_images(path) ->
  ImageReport; STRONG = {png, gif, tiff, webp}; _KINDS order png, gif, tiff, refused, jpeg, bmp.
- sanitize.py: _UNREADABLE (line 123) without zlib; sanitize maps check_images verdicts at 155-158.
- runner.py: _child_failure_reason (158), _soffice_out_of_time (196); test_jail_profiles.py
  test_the_runner_names_the_dead_sigxcpu_branch_and_the_wall_clock checks __doc__.
- tests/test_imagecheck.py: fixture ic (module), helpers refused / refused_package assert the word
  too_large; parametrized test_a_strong_signature_with_an_unreadable_header_is_refused,
  test_a_weak_signature_with_an_unreadable_header_counts_zero (bmp_dib_size_41 moves: 41 is now a
  valid size), test_bmp_needs_a_valid_dib_header_size, test_raster_formats_without_a_parser_by_signature_strength,
  test_adversarial_64_mib_members_are_judged_in_bounded_time (jpeg_empty_segments now too_large),
  test_obfuscated_docx_fonts_pass.
- tests/intake_builders.py: png_header(width, height, frames=None, idat=True), jpeg_header(width,
  height, sof=0xC0) (SOF length 11, Nf 1, valid), gif_header, bmp_header(width, height, dib_size),
  tiff_ifd_chain, patch_central, docx_with_fonts, scramble_near_the_end, docx_package.

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: imagecheck review fixes H-1, H-2, M-1, M-2, L-1, L-2, L-4, L-5 (RED, then GREEN)</name>
  <files>backend/tests/intake_builders.py, backend/tests/test_imagecheck.py, backend/src/pii_redaction_backend/intake/imagecheck.py</files>
  <behavior>
    - H-1 test_a_duplicate_tiff_size_tag_is_damaged: little endian IFD 256 LONG 40000, 257 LONG 40000, 256 LONG 1, 257 LONG 1 is Rejected damaged; the same with SHORT and big endian; a single 256/257 pair still counts
    - H-2 test_jpeg_markers_are_found_past_stray_bytes: FFD8 + APP0 (probe bytes) + 00 + SOF0 65500x65500 is too_large; the same with FF 00 junk and with 1000 junk runs is too_large; with 1001 junk runs counts 0; a stray byte before a 100x50 SOF counts 5000
    - H-2 test_a_jpeg_step_flood_is_too_large: FFD8 + APP0 + 1,200,000 x FFFE0002 + SOF0 65500x65500 is too_large in under 5 s of process_time; jpeg_empty_segments of the 64 MiB test now too_large, jpeg_fill_flood stays 0, both under 5 s
    - H-2 test_a_jpeg_frame_header_must_be_valid_for_libjpeg: SOF length 12 with Nf 1, Nf 0, Nf 11 count 0
    - positive controls: pymupdf JPEG, Pillow JPEG baseline, progressive, optimize and with an EXIF APP1 count width x height; test_obfuscated_docx_fonts_pass extended: 200 seeds of FF D8 FF plus 64 KiB random bytes each count 0 (member_pixels), and the DOCX still passes
    - M-1 test_bmp_reads_every_dib_header_size: the probe "BM" + 12 zero bytes + size 16, 60000 x 60000, planes 1, 24 bit is too_large; sizes 12, 16, 20, 40, 41, 64, 108, 124 count 64 x 64 (negative height too, except 12); sizes 0, 11, 13, 15, 125, planes 2, bit count 3 count 0; Pillow BMP counts; test_bmp_needs_a_valid_dib_header_size rewritten to this rule
    - M-1 test_an_os2_bitmap_array_counts_its_first_bitmap: "BA" + 12 bytes + bmp_header(20000, 20000, 40) is too_large, with 64 x 64 counts 4096; "BA" without BM at 14 counts 0; sniff("BA...") is bmp
    - M-2 test_an_apng_counts_its_default_image: IHDR 10000x10000, acTL 3, IDAT without fcTL counts 400,000,000; with an fcTL before IDAT 300,000,000; acTL 1000 then acTL 1 counts 1000 frames (use 10x10, 100,000); Pillow APNG of 3 frames counts 3 frames (default_image False) and 4 with default_image True if Pillow writes it outside the animation (executor checks what Pillow writes and asserts the matching count)
    - L-1 test_a_zero_gif_frame_after_counted_frames_keeps_them: the probe GIF (10x10 frame, then 0x0 frame) counts 100; gif_header(4, 4, [(0, 4)]) stays damaged
    - L-2 test_a_strong_signature_with_an_unreadable_header_is_damaged (renamed from _is_refused): every case of today's list except tiff_over_4096_ifds, bigtiff_le, bigtiff_be is Rejected damaged; those three move to a too_large test with the refused formats; a DOCX with a PNG member cut after 20 bytes: check_images raises damaged; the 1800107 packages stay too_large
    - L-4 test_raster_formats_without_a_parser_by_signature_strength: brands heic, heix, heim, heis, hevc, hevx, mif1, mif2, msf1, avif, avis all too_large
    - L-5 test_a_member_is_never_read_past_its_declared_size: patch_central with a smaller file_size on a PNG member gives damaged (CRC or size mismatch), never another exception
    - unchanged: BuFI 267 images, Pillow GIF/APNG/TIFF/WebP counts, exactly 400,000,000 passes, review probes of v47 count 0
  </behavior>
  <action>
  RED. Add the behavior tests to test_imagecheck.py; access every new or changed name (JPEG_MAX_SKIPS,
  sniff of "BA") only through the ic fixture inside test bodies, never at module top level, so
  collection stays clean. Split the helper refused into rejected_word(ic, data) -> str | None plus
  refused (too_large) and damaged (damaged) wrappers; refused_package likewise. Builders in
  intake_builders.py (docstring: hand built from the specification): tiff_ifd(entries, order),
  jpeg_with_junk(width, height, runs, junk=b"\x00") (SOI, probe APP0, runs times junk plus a
  zero-length COM marker FF FE 00 02 so each run is followed by a marker, then SOF0 and SOS),
  bmp_header extended by keyword arguments planes=1, bits=24, os2_array(bitmap) (BA header of 14
  bytes before a BM file), apng(width, height, frames, fctl_first, extra_actl=None). Run: the new
  tests fail on the current code, the rest pass, uv run pytest --collect-only -q is clean, ruff
  check and format --check clean. Commit only the two test files:
  git -c user.name=street1983nk -c user.email=k.cherif@outlook.de commit, message
  "test(quick-261129-74c): review of the narrow image check, TIFF, JPEG, BMP, APNG, GIF and words (RED)",
  body: one line per finding. No closes/fixes #N, no Claude-Session line, no Co-Authored-By.

  GREEN. imagecheck.py per decisions 1 to 8: _tiff duplicate rule (5); _jpeg marker search, skip
  count, SOF validity (3); _bmp, sniff and constants (4); _png fcTL and acTL rule (2); _gif_block
  zero frame (6); HEIF_BRANDS (7); _parse catches _Spent and raises _too_large(), _measure raises
  Rejected("damaged") for a strong kind with None, TIFF_MAX_IFDS raises _Spent (1); delete lines
  487-488 after the zipfile check of decision 8; module docstring points 1, 3, 4, 5, 8 rewritten to
  the new rules and the inflate wording. Remove _JPEG_AFTER_FILL and DIB_HEADER_SIZES. Keep the
  public surface (ImageReport, check_images, member_pixels, sniff, MAX_PACKAGE_PIXELS). Gates until
  green. Commit only imagecheck.py, same rules, message
  "fix(quick-261129-74c): duplicate TIFF tags, JPEG marker search, BMP headers, APNG default image, damaged for unreadable headers".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_imagecheck.py tests/test_precheck_worker.py tests/test_sanitize.py tests/test_sanitize_worker.py tests/test_container_corpus_helpers.py tests/test_ci_soffice_cap.py tests/test_boundary.py -q 2>&1 | tail -3 && uv run pytest --collect-only -q 2>&1 | tail -1 && test "$(grep -v '^\s*#' src/pii_redaction_backend/intake/imagecheck.py | grep -cE 'decompress|b64decode|import base64|import gzip|lxml|svg|emf|wmf')" = 0 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits (RED, fix); every behavior line green; RED commit had the new tests failing and collection clean; no scanning of text, SVG, metafiles or PDF in imagecheck (grep gate 0, case sensitive lower case names); 64 MiB cases under 5 s with the times printed for SUMMARY.md.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: sanitize maps zlib.error to damaged, runner documents the OOM corner (RED, then GREEN)</name>
  <files>backend/tests/intake_builders.py, backend/tests/test_sanitize.py, backend/tests/test_jail_profiles.py, backend/src/pii_redaction_backend/intake/sanitize.py, backend/src/pii_redaction_backend/runner/runner.py</files>
  <behavior>
    - test_a_deflate_error_is_damaged_in_the_cleaner: docx_with_fonts with one font, break_deflate_start on word/fonts/font1.odttf; positive control: zipfile.ZipFile(source).read of that member raises zlib.error; sanitize raises Rejected damaged and out does not exist; unbroken, the same package is cleaned
    - test_a_rejected_from_the_image_check_still_maps_as_before gets the pair ("damaged", "damaged")
    - test_the_runner_names_the_dead_sigxcpu_branch_and_the_wall_clock (or a new sibling test) also requires "oosplash" and "more than one core" in the docstring of _soffice_out_of_time
  </behavior>
  <action>
  RED. First the scratch probe of decision 9 (in the scratchpad, run with uv run python -I from
  backend/), then builder break_deflate_start(path, name, value=0xFF) in intake_builders.py (sets the
  first stored data byte of the member, found through the local header as scramble_near_the_end
  does), then the behavior tests through the public sanitize name only (AST rule of
  test_sanitize.py). Run: the zlib test and the docstring test fail, the rest pass, collection clean.
  Commit the three test files, same rules, message
  "test(quick-261129-74c): deflate errors in the cleaner and the cpu_s corner (RED)".

  GREEN. sanitize.py: import zlib, add zlib.error to _UNREADABLE (decision 9). runner.py: docstring
  sentences of decision 10 in _soffice_out_of_time and one in _child_failure_reason, no code change.
  Gates until green. Commit the two product files, same rules, message
  "fix(quick-261129-74c): deflate errors are damaged in the cleaner, cpu_s corner documented".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_sanitize.py tests/test_sanitize_worker.py tests/test_jail_profiles.py tests/test_runner.py -q 2>&1 | tail -3 && grep -n "zlib.error" src/pii_redaction_backend/intake/sanitize.py && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits (RED, fix); a deflate error ends as Rejected damaged with no dst; the runner docstring names oosplash, the shell and the multi-core OOM case; gates clean.</done>
</task>

<task type="auto">
  <name>Task 3: Full gates, probe re-run, STATE and SUMMARY</name>
  <files>.planning/STATE.md, .planning/quick/261129-74c-v47-review-tiff-jpeg-bmp-apng-und-restpu/SUMMARY.md, .planning/quick/261129-74c-v47-review-tiff-jpeg-bmp-apng-und-restpu/PLAN.md</files>
  <action>
  From backend/: full gate set of verify; full pytest, report exact counts against the baseline
  1788 passed, 76 skipped (new tests named). Re-run the reviewer probe
  C:/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad/probe_ic.py
  with uv run python -I probe_ic.py src (path as first argument, as the probe expects; never
  python - or python -c) and record the output: tiff duplicate REJ:damaged, jpeg junk byte and COM
  flood REJ:too_large, bmp dib16 REJ:too_large, apng 400000000, gif 100, timings under 1 s. Docker is
  not needed: the container expectations rest on the 1800107 pixel limit (decision 1). Dash audit of
  the diff (no U+2013, U+2014), no CR in the diff. Append to the end of the "Quick Tasks Completed"
  table of .planning/STATE.md exactly
  | 261129-74c | 2026-11-29 | v47 review fixes: TIFF duplicate tags, JPEG marker search, BMP headers, APNG default image, damaged for unreadable headers | done, push pending |
  Write SUMMARY.md (format of the 261128-v47 SUMMARY.md: frontmatter with key-files, commits
  red/fix/docs, status): findings table with resolution, word and test names; decisions 1 (word
  groups and why the refused formats stay too_large), 2 (APNG exact), 3 (marker search, SOF
  validity), 4 (BMP plausibility) in one line each; the grep results of decision 1; the probe
  output; the 64 MiB times; the zlib byte of decision 9; gate counts; risks; push pending. Commit
  PLAN.md, SUMMARY.md and STATE.md as "docs(quick-261129-74c): plan, summary and state row", same
  rules. Never push, never touch .planning/debug/, no test corpora in the repo.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && grep -c "^| 261129-74c " ../.planning/STATE.md && git log -5 --format="%an <%ae> %s" && git status --short</automated>
  </verify>
  <done>Five commits (two RED, two fix, one docs) by street1983nk; all gates green, pytest at least 1788 passed plus the new tests, 76 skipped; STATE row present once; SUMMARY written; nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| user file to precheck child | a foreign DOCX/ODT, every member untrusted, read in the precheck jail |
| cleaned copy to sanitize re-check and soffice | same check on the copy LibreOffice opens; LibreOffice decodes under RLIMIT_AS 2304 MiB |
| precheck answer to server | the server rechecks the closed word (T-02-15) |
| soffice child exit to runner | exit, signal and cpu_s decide render_timeout or render_failed |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261129-74c-01 | Denial of Service | TIFF duplicate size tags (H-1) | mitigate | second 256/257 in one IFD is damaged; test with the probe IFD |
| T-261129-74c-02 | Denial of Service | JPEG stray bytes and segment floods (H-2) | mitigate | libjpeg-like marker search in one linear pass, JPEG_MAX_SKIPS 1000 as LibreOffice, spent budget too_large, 64 MiB cases under 5 s |
| T-261129-74c-03 | Denial of Service | BMP header sizes and OS/2 BA (M-1) | mitigate | size 12 or 16..124 with i32 sizes, BA with BM at 14 |
| T-261129-74c-04 | Denial of Service | APNG default image and duplicate acTL (M-2) | mitigate | fcTL before IDAT decides +1 frame, largest acTL wins |
| T-261129-74c-05 | Denial of Service | false refusals of ordinary documents | mitigate | weak signatures never damaged, SOF validity like libjpeg, BMP plausibility rule, 200 random font seeds, pymupdf and Pillow positive controls, BuFI |
| T-261129-74c-06 | Denial of Service | crafted headers the walk still cannot read (JPEG over 1000 runs, implausible BMP) | accept | LibreOffice gives up on the same input or the RLIMIT_AS cap ends it as render_failed with nothing left; narrow design of 29.11.2026 |
| T-261129-74c-07 | Information Disclosure | verdict words | mitigate | Rejected carries only damaged or too_large, both in the closed lists; no new log key |
| T-261129-74c-08 | Tampering | sanitize on a zlib.error | mitigate | zlib.error in _UNREADABLE, Rejected damaged, dst removed (test) |
| T-261129-74c-09 | Repudiation | cpu_s of soffice with an OOM kill on several cores | accept | documented in the runner; both words leave nothing behind |
</threat_model>

<verification>
git log -5 --format="%an <%ae> %s" shows two test, two fix and one docs commit by street1983nk
<k.cherif@outlook.de>, none with closes/fixes #N, Claude-Session or Co-Authored-By;
grep -n "imagecheck.check_images(source)" backend/src/pii_redaction_backend/workers/precheck.py finds
one line (unchanged); grep -n "zlib.error" backend/src/pii_redaction_backend/intake/sanitize.py finds
the tuple; grep -n "DIB_HEADER_SIZES\|_JPEG_AFTER_FILL" over backend/src gives nothing; the probe
output matches Task 3; git status shows only .planning/debug/ untracked.
</verification>

<success_criteria>
Every finding of REVIEW.md resolved as in the findings table, with test names in SUMMARY.md; all
gates green locally. After the owner's push: sandbox.yml green on amd64 and arm64 with the
SOFFICE-CORPUS lines unchanged (1800107 too_large without soffice, BuFI reaching soffice).
</success_criteria>

<output>
Create `.planning/quick/261129-74c-v47-review-tiff-jpeg-bmp-apng-und-restpu/SUMMARY.md` when done
</output>
