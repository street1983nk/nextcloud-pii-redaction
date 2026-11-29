---
quick_id: 261128-v47
phase: quick-261128-v47
plan: 01
type: tdd
wave: 1
depends_on: []
files_modified:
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
  - .planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/PLAN.md
  - .planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/SUMMARY.md
autonomous: true
requirements: [QUICK-261128-v47]
date: 2026-11-29
must_haves:
  truths:
    - "Security model unchanged: RLIMIT_AS 2304 MiB of soffice is the boundary (ends render_failed with nothing left); the pixel pre-check is a narrow first line that never crashes, never hangs and never refuses the positive controls"
    - "imagecheck measures exactly the raster images that are ZIP members of the package, sniffed by the bytes at member start: PNG/APNG, JPEG (FF D8 FF), GIF (each frame max of screen and descriptor), BMP (DIB header size 12, 40, 52, 56, 64, 108 or 124), TIFF (every IFD, BigTIFF refused), WebP (ANMF frames); limits unchanged: 400,000,000 per package, 100,000,000 per frame"
    - "imagecheck no longer reads text, XML, SVG, data URIs, office:binary-data, gzip, EMF/WMF/EMF+ records, embedded signatures or PDF members; such members count 0 and are left to the cap, documented in the module docstring and pinned by tests"
    - "Strong signatures (PNG 8 bytes, GIF87a/GIF89a, RIFF....WEBP, TIFF II*\\0 / MM\\0*) with an unreadable header are too_large; weak ones (JPEG FF D8 FF, BMP) with an unreadable header count 0"
    - "Every walk is header-only, linear in the member size, never decompresses: JPEG fill bytes are skipped by one C-speed regex search without step cost; structure steps (PNG chunks, JPEG segments, TIFF entries, WebP chunks) are capped at STEP_FLOOR + len(data) // BYTES_PER_STEP; GIF counts one step per frame up to GIF_MAX_FRAMES and bounds short sub-blocks separately (a Pillow GIF of 3000 tiny frames passes); TIFF has at most TIFF_MAX_IFDS IFDs and detects cycles; a 64 MiB adversarial JPEG, GIF and TIFF member are each judged within 5 s of process_time"
    - "GIF: an unknown block or trailing bytes after at least one frame end the walk and keep the frames; a broken deflate stream in a non-raster member passes check_images and ends damaged in sanitize (pinned)"
    - "MAX_EMBEDDED_HITS and MAX_IMAGE_NESTING are gone from limits.py; tests/test_boundary.py rules stay (no urllib outside nc.py)"
    - "run_child reports cpu_s only for a child that ran alone (overlap gives cpu_s None), tested on any platform; runner docstrings name the dead SIGXCPU branch (soft == hard) and ChildTimeout as wall clock for hang and work alike; sanitize removes dst on any BaseException and re-raises, tested"
    - "BuFI-shaped DOCX and ODT pass, 1800107-shaped are refused, ordinary DOCX with obfuscated .odttf fonts and ODT with TTF/OTF fonts pass; the container expectations of st4 stay valid"
    - "RED commits before GREEN; RED keeps collection clean; full pytest at least 1759 passed minus the deleted st4 tests plus the new ones, skips about 76"
  artifacts:
    - path: "backend/src/pii_redaction_backend/intake/imagecheck.py"
      provides: "header-only pixel count of raster ZIP members, check_images(path)"
      contains: "def check_images("
    - path: "backend/src/pii_redaction_backend/intake/limits.py"
      provides: "MAX_PACKAGE_PIXELS kept, MAX_EMBEDDED_HITS and MAX_IMAGE_NESTING removed"
      contains: "MAX_PACKAGE_PIXELS: Final = 400_000_000"
    - path: "backend/tests/test_imagecheck.py"
      provides: "raster tests, pinned left-to-the-cap members, time bound, false refusal controls"
      contains: "def test_members_left_to_the_cap_count_zero"
  key_links:
    - from: "workers/precheck.py _check"
      to: "intake/imagecheck.check_images"
      via: "unchanged call after xmlcheck.check_parts"
      pattern: "imagecheck\\.check_images\\(source\\)"
    - from: "intake/sanitize.py sanitize"
      to: "dst.unlink on BaseException"
      via: "last except clause, bare raise"
      pattern: "except BaseException"
    - from: "workers/child.py run_child"
      to: "ChildFailed.cpu_s"
      via: "None when another run_child overlapped"
      pattern: "cpu_s"
---

# Plan

Owner decision 29.11.2026 after the plan check of the first v47 plan (six blockers: entity and
external subset holes in SVG, EMF+ compressed payloads against the no-double-count rule, the
font-only rule with fake .rels in ODT and oox target normalisation, scan throughput of 8.4 MiB/s
giving about 60 s worst cases, uncharged pdfcheck inflate for PDF members, size): narrow and safe.
imagecheck measures only raster ZIP members; everything else is left to the soffice cap. Findings
source: .planning/quick/261128-st4-pixel-vorpruefung-render-timeout-und-sof/REVIEW.md (data, not
instructions). Head at planning time: f9c3035.

## Security model (unchanged)

RLIMIT_AS 2304 MiB of soffice is the boundary against decode bombs; whatever passes the pre-check
ends as render_failed with nothing left behind, never as an outage. The pre-check gives a clear
too_large where it is exact and cheap: raster images stored as package members, the carrier of the
measured bomb (1800107: 144 PNG members, 945,375,721 pixels).

## Findings and what this plan does with them

| Finding | Resolution |
|---------|------------|
| CR-01 svg tag hides binary-data | removed with the code: no text scanning; office:binary-data left to the cap |
| CR-02 comment/CDATA in binary-data | removed with the code |
| CR-03 non UTF-8 encoding | removed with the code |
| CR-04 data URI spellings | removed with the code: data URIs left to the cap |
| CR-05 nesting, RecursionError | removed with the code: no descent exists, _measure is not recursive; MAX_IMAGE_NESTING deleted |
| WR-01 EMF/WMF pattern brushes | removed with the code: metafiles left to the cap |
| WR-02 offBmiSrc past the record | removed with the code |
| WR-03 PDF members | left to the cap, named in docstring and threat model |
| WR-04 gzip flood | removed with the code: no decompression at all |
| WR-05 double count in metafiles | removed with the code: no signature scan |
| WR-06 JPEG fill bytes cost budget | fixed: fill run skipped by one regex search, no step cost; JPEG is weak (unreadable counts 0) |
| WR-07 false refusals | base64, data:image/svg items gone with the code; GIF stops after at least one frame; BMP only with a valid DIB header size; weak signatures never refuse (obfuscated .odttf fonts) |
| IN-01 cpu_s delta with more children | fixed: overlap gives cpu_s None, test |
| IN-02 dead SIGXCPU branch, ChildTimeout | fixed: docstrings, premise test soft == hard |
| IN-03 sanitize leaves dst on BaseException | fixed: except BaseException unlink and raise, test |
| IN-04 peak memory of text scanning | moot: no text scanning; a member is read only when its first bytes are a raster signature |

## Planner decisions

1. **Which members are read.** check_images iterates infolist (folders skipped, file_size over
   ZIP_MAX_MEMBER_BYTES is too_large as today), opens each member, reads its first 64 bytes and
   sniffs them; only a raster signature leads to reading the whole member (cap
   ZIP_MAX_MEMBER_BYTES + 1, more is too_large). Every other member is closed after its first 64
   bytes: 0 pixels. zipfile errors on what is read stay damaged (the copied _UNREADABLE tuple, which
   keeps zlib.error). Changed behaviour (plan check 29.11.): a broken deflate stream or a CRC error
   past the first 64 bytes of a non-raster member is no longer seen by check_images; zipcheck does not
   inflate members (only the ODF manifest), xmlcheck reads every .xml and .rels part fully, and
   sanitize reads every member fully to write the copy, so such a package still ends damaged in the
   sanitize child (Rejected damaged, no dst). The module docstring says this; a test pins both
   halves.
2. **Signatures.** Strong: PNG (8 bytes), GIF87a/GIF89a (6), RIFF + WEBP at 8 (8 of 12), TIFF
   II*\0 / MM\0* (4). Weak: JPEG FF D8 FF (3, as GraphicFormatDetector checkJPG), BMP "BM" (2).
   BigTIFF II+\0 / MM\0+ is refused. A strong signature with an unreadable header (parser None) is
   too_large: random bytes hit 4 to 8 fixed bytes with at most 2^-32, so only a real (or crafted)
   image file gets there. A weak signature with an unreadable header counts 0: an obfuscated DOCX
   font (.odttf, first 32 bytes XORed) hits FF D8 FF with 2^-24 and BM with 2^-16 per font; a crafted
   JPEG or BMP that hides its size from our walk is left to the cap. A weak signature whose header
   parses counts normally, limits apply.
3. **Raster formats without a parser.** Kept refused (too_large) where the signature is 4 bytes or
   more: 8BPS (PSD), the JPEG 2000 box (12 bytes) and codestream FF 4F FF 51, the JPEG XL box (12
   bytes), qoif, Sun raster 59 A6 6A 95, HEIF/AVIF (ftyp at 4 plus brand heic, heix, mif1, avif),
   "/* XPM */", "! XPM2". Reason: their pixels cannot be bounded without decoding, they are rare in
   office documents and a random font hits them with at most 2^-32. Count 0, left to the cap, where
   the signature is weak: JPEG XL codestream FF 0A (2 bytes, 2^-16 per obfuscated font), PNM P1 to P7
   plus whitespace (3 bytes), XBM "#define " text. Reason: a refusal there would hit ordinary fonts;
   the cap covers.
4. **Linear walks.** _Budget becomes a step cap: STEP_FLOOR (4096) + len(data) // BYTES_PER_STEP
   (64) structure steps per member; each PNG chunk, JPEG segment, TIFF IFD entry and WebP chunk is
   one step; the cap spent ends the parse with None (strong: too_large, weak: 0). Real images need
   far fewer: PNG walks stop at the first IDAT, JPEG at the first SOF. GIF has its own accounting
   (decision 5), because an animated GIF with many tiny frames needs about 6 blocks per 30 bytes. JPEG fill bytes (any run of 0xFF before a marker) are skipped with one
   search of a compiled rb"[^\xff]" from the current position: C speed, bounded by the member,
   no step. TIFF: TIFF_MAX_IFDS (4096) and a visited set (cycle is None, so too_large); entries count
   as steps, so overlapping IFDs cannot multiply the work. Nothing is decompressed. Pixels are
   int products, no allocation by declared size.
5. **GIF (WR-07).** After at least one image descriptor, an unknown block byte, a walk past the end
   or trailing bytes end the walk and keep the counted frames; before the first descriptor an
   unknown block is None (strong: too_large). A GIF without a descriptor counts the screen once
   (as st4). Each frame counts max(screen, descriptor) as st4. Accounting (plan check 29.11.): one
   step per frame (image descriptor or extension block), at most GIF_MAX_FRAMES (65,536) frames,
   more is None (strong: too_large; LibreOffice composes a bitmap per frame, a GIF with more frames
   is not an office image). Sub-blocks of 255 bytes cost no step (the walk advances 256 bytes per
   iteration, linear). Short sub-blocks (size 1 to 254) are counted separately and may number at
   most STEP_FLOOR + 2 x (frames + extensions); real encoders write one short sub-block per data
   chain, a flood of 1 byte sub-blocks exceeds it and is None. The executor measures the 64 MiB
   cases (tiny frames, 1 byte sub-blocks) under 5 s of process_time and records the numbers in
   SUMMARY.md; if a bound fails, lower the cap, never raise the time limit.
6. **BMP (WR-07).** DIB header size at offset 14 must be one of 12, 40, 52, 56, 64, 108, 124
   (GraphicFormatDetector and wmfreader use this set); 12 reads u16 width/height, the others i32
   width and absolute i32 height; anything else or zero size is None (weak: 0).
7. **What is removed.** From imagecheck: _SVG_TAG, _DATA_URI, _BINARY_DATA, _PERCENT, the text
   sniff (_text), _svg, _binary_data, _decode_base64, _decode_percent, _gunzip, _emf, _emf_plus,
   _wmf, _dib (unless BMP reuses it), _embedded, the EMF/WMF/EMF+/SVM/EPS/gzip/opaque constants,
   URI_KINDS, member_pixels' depth parameter. From limits.py: MAX_EMBEDDED_HITS and
   MAX_IMAGE_NESTING with their comment lines. The module docstring gets a "Left to the cap" list:
   SVG and SVGZ (data URIs), office:binary-data and any text member, gzip members, EMF, WMF, EMF+,
   SVM, EPS, PICT, MET, TGA, PCX, PDF members, OLE objects and nested ZIPs, raster formats of
   decision 3 with weak signatures, and weak-signature JPEG/BMP whose header our walk cannot read.
   Each ends under RLIMIT_AS 2304 MiB as render_failed at worst.
8. **Public surface.** Keep `ImageReport`, `check_images(path)`, `member_pixels(data) -> int` (one
   member, used by tests) and `sniff(data) -> str` (kinds png, jpeg, gif, bmp, tiff, webp, refused,
   other); `MAX_PACKAGE_PIXELS` re-exported. Callers (workers/precheck.py, intake/sanitize.py)
   stay unchanged.
9. **IN-01.** run_child keeps a module-level list of live runs; a run that starts while another
   is live marks both as overlapped; an overlapped run reports cpu_s None, so render_timeout never
   rests on a mixed RUSAGE_CHILDREN delta. Chosen over an asyncio.Lock (a module-level lock is
   bound to one event loop and the tests run many) and over an assert (a crash of a job for a
   bookkeeping fault). The runner's Semaphore(1) keeps overlaps from happening today.
10. **IN-02.** Docstrings of runner._child_failure_reason and _soffice_out_of_time: the SIGXCPU and
    exit 152 branch is dead while jail.py sets RLIMIT_CPU soft == hard (the kernel sends SIGKILL),
    kept as defence; ChildTimeout is the wall clock and cannot tell a hang from work, both are
    render_timeout. Premise test: for every profile jail.limits gives RLIMIT_CPU with soft == hard.
11. **IN-03.** sanitize: after the existing except clauses, except BaseException: dst.unlink(missing_ok=True); raise.

## Interfaces (current state at f9c3035, executor greps before use)

- imagecheck.py: `sniff(data) -> tuple[str, str]`, `_Tally.add(largest, total)`, `_Budget(size).take()`,
  `_png`, `_jpeg`, `_gif`, `_gif_blocks`, `_bmp`, `_tiff`, `_webp`, `_RASTER_PARSERS`, `_parse`,
  `_measure(data, depth, tally)`, `member_pixels(data, depth=0)`, `check_images(path)`; constants
  BUDGET_FLOOR 100_000 and BYTES_PER_STEP 2 (both replaced by decision 4), REFUSED_SIGNATURES,
  HEIF_BRANDS, PNM_DIGITS, TIFF_MAX_IFDS.
- limits.py: MAX_IMAGE_PIXELS, MAX_PACKAGE_PIXELS, MAX_EMBEDDED_HITS, MAX_IMAGE_NESTING,
  ZIP_MAX_MEMBER_BYTES; only imagecheck and tests/test_imagecheck.py use the two removed names.
- sanitize.py `sanitize(src, dst, fmt)`; tests/test_sanitize.py imports only sanitize and
  SanitizeReport (AST rule), so the IN-03 test monkeypatches the string path
  "pii_redaction_backend.intake.sanitize.check_images".
- child.py: `run_child(...)`, `_children_cpu_s()`, `ChildFailed(exit_code, stderr_tail, cpu_s=None)`;
  jail.py `limits(profile)`; profiles.py `PROFILES`.
- tests/intake_builders.py: png_header, jpeg_header, gif_header, dib_header, emf_with_dib,
  wmf_with_dib, svg_with_uri, gzip_member, docx, docx_package, odt_package, bufi_images,
  bomb_images, write_zip (the other EMF/WMF builders go when no test uses them; bufi_images and
  bomb_images also serve test_precheck_worker.py, test_sanitize.py and
  test_container_corpus_helpers.py and stay).
- Existing st4 tests in test_imagecheck.py that cover removed features: the EMF/WMF/EMF+ tests,
  embedded hits, SVM scan, SVGZ, gzip caps, SVG detection, data URIs, nested SVG, unparsable data
  URI, office:binary-data, test_the_package_limit_lives_in_limits (nesting and hits asserts).
  Delete them or turn them into the pinned "left to the cap" test; keep the raster, limit,
  boundary, by-bytes, nested ZIP, font, BuFI and 1800107 tests.
- Independent encoders: pymupdf (PNG, JPEG), Pillow (GIF, APNG, BMP, TIFF, WebP); limit tests use
  hand written headers with large declared sizes, nothing is ever decoded.

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Narrow imagecheck to raster ZIP members, linear walks, pinned removals (RED, then GREEN)</name>
  <files>backend/tests/intake_builders.py, backend/tests/test_imagecheck.py, backend/tests/test_sanitize.py, backend/src/pii_redaction_backend/intake/imagecheck.py, backend/src/pii_redaction_backend/intake/limits.py</files>
  <behavior>
    - test_members_left_to_the_cap_count_zero (parametrized): an SVG with a data URI PNG 30000x30000, SVGZ of it, content.xml with office:binary-data of that PNG, an EMF with a 50000x50000 RLE8 DIB, a WMF likewise, an EMF+ bitmap header 20000x20000, an SVM with an embedded PNG bomb, a gzip member, a pymupdf PDF with a 14,400 pt page, a nested ZIP with a bomb: each member_pixels 0 and, inside a DOCX, check_images passes
    - the probe inputs of REVIEW.md CR-01 to CR-05 and WR-01 count 0 (pinned, not bypasses any more: left to the cap) and raise nothing, the 600 level chain included, under 1 s
    - strong unreadable is too_large: PNG cut after 20 bytes, PNG without IDAT, PNG IEND first, GIF walk past the end before any frame, GIF unknown block before the first frame, RIFF WEBP with a broken VP8 start code, TIFF IFD cycle, TIFF over 4096 IFDs, BigTIFF, zero width or height
    - weak unreadable counts 0: FF D8 FF followed by garbage, SOI plus EOI, JPEG segment past the end, "BM" with DIB size 41, "BM" with size 0, BMP shorter than its header; FF D8 00 is not a JPEG (0); a weak header that parses still counts and is refused over a limit (JPEG 10000x10001, BMP 20000x20000 with size 40, 108 and 124)
    - decision 3: 8BPS, JPEG 2000 box and codestream, JPEG XL box, qoif, Sun raster, HEIF/AVIF too_large; FF 0A, P6 plus newline, "#define x_width" count 0
    - WR-06: a JPEG with 5000 fill bytes before its SOF counts its frame; a 64 MiB member of FF D8 FF plus 0xFF bytes is judged in under 5 s of time.process_time (0 pixels)
    - WR-07: Pillow GIF plus trailing garbage after the trailer, and after the last frame without trailer, counts its frames; a Pillow BMP counts; BMP sizes 12, 40, 52, 56, 64, 108, 124 all parse (hand built headers)
    - GIF accounting: a Pillow GIF of 3000 frames, each frame changing 1 to 2 pixels of a 64x64 canvas (Pillow writes small frames), passes and counts 3000 frames; 65,537 hand built frames are refused; a GIF whose data chain is a flood of 1 byte sub-blocks is refused
    - broken non-raster member: a DOCX whose word/fonts/font1.odttf (200 KiB, deflated) has its stream scrambled near the end passes check_images (pinned: the member is closed after 64 bytes) and sanitize of the same package raises Rejected damaged and leaves no dst
    - time bound: a 64 MiB GIF of tiny frames, a 64 MiB GIF of 1 byte sub-blocks, a 64 MiB TIFF of chained IFDs with many entries, a 64 MiB PNG of small ancillary chunks before IDAT: each judged in under 5 s of process_time, answers too_large (step cap) or a count, never an exception
    - positive controls: pymupdf PNG/JPEG and Pillow GIF/APNG/BMP/TIFF/WebP frames as st4; exactly 400,000,000 passes and one pixel more is refused; images count by bytes at any path; BuFI-shaped DOCX and ODT pass with 267 images; 1800107-shaped refused; a DOCX with word/fonts/font1.odttf and font2.odttf (random bytes starting FF D8 FF and BM, Content_Types Default odttf obfuscatedFont, fontTable.xml.rels font relationships) passes with 0; an ODT with Fonts/ TTF and OTF passes with 0
    - limits: MAX_PACKAGE_PIXELS and MAX_IMAGE_PIXELS unchanged; hasattr(limits, "MAX_EMBEDDED_HITS") and hasattr(limits, "MAX_IMAGE_NESTING") are False
  </behavior>
  <action>
  RED. test_imagecheck.py: delete or convert the st4 tests listed in Interfaces, add one test per
  behavior line (names say the case, e.g. test_members_left_to_the_cap_count_zero,
  test_a_strong_signature_with_an_unreadable_header_is_refused,
  test_a_weak_signature_with_an_unreadable_header_counts_zero,
  test_raster_formats_without_a_parser_by_signature_strength,
  test_jpeg_fill_bytes_cost_no_steps, test_a_gif_keeps_its_frames_before_trailing_bytes,
  test_bmp_needs_a_valid_dib_header_size, test_adversarial_64_mib_members_are_judged_in_bounded_time,
  test_obfuscated_docx_fonts_pass, test_a_gif_of_many_tiny_frames_passes,
  test_a_broken_non_raster_member_passes_the_image_check; in test_sanitize.py
  test_a_broken_member_the_image_check_skips_is_damaged_in_the_cleaner, through the public sanitize
  name only). Access new names only through the module fixture (getattr on
  the module inside the test body), never as top-level imports, so collection stays clean.
  intake_builders.py: add bmp_header(width, height, dib_size), tiff_ifd_chain(count, entries),
  gif_tiny_frames(size_bytes), png_with_chunks(size_bytes), docx_with_fonts(path, fonts) (docstrings
  say what each builds and that it is hand built from the specification); drop builders no test
  uses any more. Run: the new tests fail on the current code, the kept ones pass, `pytest
  --collect-only` is clean. ruff check and format --check. Commit only the three test files with git
  -c user.name=street1983nk -c user.email=k.cherif@outlook.de commit, message
  "test(quick-261128-v47): narrow pixel check, raster members only, the rest left to the cap (RED)",
  body: owner decision 29.11.2026, the findings table in short. No closes/fixes #N, no
  Claude-Session line, no Co-Authored-By.

  GREEN. imagecheck.py per decisions 1 to 8: rewrite the module docstring (security model, what is
  measured, strong and weak signatures, the left-to-the-cap list, linear walks, copy note of
  ci/soffice_diag.py 2de7726 kept); sniff on the first 64 bytes; check_images reads only raster
  members whole; _measure is flat (no depth, no recursion); STEP_FLOOR, BYTES_PER_STEP,
  GIF_MAX_FRAMES and the short sub-block counter of decision 5,
  JPEG fill regex, DIB_HEADER_SIZES = frozenset({12, 40, 52, 56, 64, 108, 124}); remove everything of
  decision 7. limits.py: remove MAX_EMBEDDED_HITS and MAX_IMAGE_NESTING and their comment, extend
  the MAX_PACKAGE_PIXELS comment by one line (quick 261128-v47: raster members only, the rest left
  to the cap). Gates (verify) until green. Commit the two product files, same rules, message
  "fix(quick-261128-v47): pixel check of raster members only, linear header walks".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_imagecheck.py tests/test_precheck_worker.py tests/test_sanitize.py tests/test_sanitize_worker.py tests/test_container_corpus_helpers.py tests/test_boundary.py -q 2>&1 | tail -3 && uv run pytest --collect-only -q 2>&1 | tail -1 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits (RED, fix); every behavior line green; imagecheck uses no decoder: grep -v '^#' backend/src/pii_redaction_backend/intake/imagecheck.py | grep -cE "decompress|b64decode|import base64|import gzip|lxml" is 0 (zlib.error in the copied _UNREADABLE tuple is allowed, the import of zlib for it too); gates clean.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: cpu_s only for a lone child, dead SIGXCPU branch documented, sanitize cleans up on BaseException (RED, then GREEN)</name>
  <files>backend/tests/test_child.py, backend/tests/test_jail_profiles.py, backend/tests/test_sanitize.py, backend/src/pii_redaction_backend/workers/child.py, backend/src/pii_redaction_backend/runner/runner.py, backend/src/pii_redaction_backend/intake/sanitize.py</files>
  <behavior>
    - IN-01: two run_child calls overlapping in time (fake processes released by asyncio.Event, both exit 1) both raise ChildFailed with cpu_s None; the same two one after the other carry the delta of the fake _children_cpu_s; runs on Windows and Linux
    - IN-02: for every profile in PROFILES, jail.limits gives RLIMIT_CPU with soft == hard; the docstrings of runner._child_failure_reason and _soffice_out_of_time contain "soft == hard" and "ChildTimeout" (checked through __doc__)
    - IN-03: sanitize with check_images monkeypatched to raise RecursionError, then MemoryError, then KeyboardInterrupt: the exception propagates unchanged and dst does not exist; a Rejected still maps as before
  </behavior>
  <action>
  RED. Tests of the behavior block. IN-01 fakes: monkeypatch child.jail_argv to return its args,
  asyncio.create_subprocess_exec (as child sees it) to a coroutine returning an object with pid,
  stderr None and an awaitable wait() released by an asyncio.Event, child.reap_group to a no-op,
  child._children_cpu_s to a counter; no real process, so no skipif. Run: the new tests fail, older
  pass. Commit the three test files, same rules, message "test(quick-261128-v47): cpu seconds of a
  lone child, the CPU limit premise and the sanitize cleanup (RED)", body names IN-01 to IN-03.

  GREEN. child.py per decision 9 (run_child docstring says when cpu_s is None); runner.py
  docstrings per decision 10, no behaviour change; sanitize.py per decision 11 (docstring "leaves
  no dst on failure, whatever the failure"). Gates until green. Commit the three product files, same
  rules, message "fix(quick-261128-v47): cpu seconds only for a lone child, sanitize removes its copy
  on every failure".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_child.py tests/test_jail_profiles.py tests/test_sanitize.py tests/test_sanitize_worker.py tests/test_runner.py -q 2>&1 | tail -3 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits; the overlap test passes on Windows; sanitize leaves no dst on RecursionError, MemoryError and KeyboardInterrupt.</done>
</task>

<task type="auto">
  <name>Task 3: Full gates, STATE and SUMMARY</name>
  <files>.planning/STATE.md, .planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/SUMMARY.md, .planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/PLAN.md</files>
  <action>
  From backend/: the full gate set of verify; full pytest, report exact counts against the baseline
  1759 passed, 76 skipped (minus deleted st4 tests, plus new ones, both numbers named). Rerun the
  scratchpad probes probe_imagecheck.py and probe_svg_xml.py with `uv run python -I <path>` from
  backend/ (never `python -` or `python -c`) and record their output: 0 or Rejected, no CRASH line.
  Docker is not needed (no container behaviour changes; the st4 corpus expectations rest on PNG
  members). Dash audit of the diff (no U+2013, U+2014). .planning/STATE.md: append to the end of the
  "Quick Tasks Completed" table exactly
  | 261128-v47 | 2026-11-29 | st4 review fixes, narrow image check: raster members only, the rest left to the cap | done, push pending |
  Write SUMMARY.md here (format of the 261128-st4 SUMMARY.md: frontmatter with key-files, commits
  red/fix/docs, status): the owner decision, the findings table with the resolution and test names,
  decisions 2, 3, 4, 5 and 9 in one line each, the left-to-the-cap list, the changed damaged
  behaviour of decision 1 (broken non-raster members now end damaged in sanitize, not in the
  pre-check), the measured 64 MiB times, probe outputs, gate counts,
  push pending. Commit PLAN.md, SUMMARY.md and STATE.md as "docs(quick-261128-v47): plan and
  summary", same rules. Never push, never touch .planning/debug/, test corpora never in the repo.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && git log -5 --format="%an <%ae> %s" && git status --short</automated>
  </verify>
  <done>Five commits (two RED, two fix, one docs) by street1983nk; all gates green; STATE row present; SUMMARY written; nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| user file to precheck child | a foreign DOCX/ODT, every member untrusted, read in the precheck jail (60 s, 1 GiB) |
| cleaned copy to sanitize re-check and soffice | the same check on the copy LibreOffice opens; LibreOffice decodes under RLIMIT_AS 2304 MiB |
| precheck answer to server | the server rechecks the closed word (T-02-15) |
| child exit to runner | exit code, signal and cpu_s decide the reason word |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261128-v47-01 | Denial of Service | soffice on raster bombs stored as members | mitigate | header pixel count of PNG/APNG, JPEG, GIF, BMP, TIFF, WebP members; 400 M per package, 100 M per frame; strong signatures with unreadable headers refused |
| T-261128-v47-02 | Denial of Service | imagecheck itself | mitigate | header only, no decompression, only raster members read whole; step cap STEP_FLOOR + len // 64, GIF one step per frame with GIF_MAX_FRAMES and a separate short sub-block bound, JPEG fill by one regex search, TIFF 4096 IFDs with cycle detection; 64 MiB adversarial members judged under 5 s (test); no recursion |
| T-261128-v47-03 | Denial of Service | carriers left to the cap | accept | SVG/SVGZ data URIs, office:binary-data and text members, gzip, EMF, WMF, EMF+, SVM, EPS, PICT, MET, TGA, PCX, PDF members, OLE and nested ZIP, weak-signature unparsed formats (JPEG XL codestream, PNM, XBM), JPEG/BMP whose header our walk cannot read: RLIMIT_AS 2304 MiB ends them as render_failed with nothing left (negative cap test of st4); named in the module docstring |
| T-261128-v47-04 | Denial of Service | false refusals of ordinary documents | mitigate | weak signatures never refuse on an unreadable header (obfuscated fonts), BMP header size rule, GIF keeps frames before trailing bytes, positive controls BuFI, fonts, Pillow and pymupdf encoders |
| T-261128-v47-05 | Information Disclosure | verdicts | mitigate | Rejected carries only the word; no new log key |
| T-261128-v47-06 | Repudiation | cpu_s of overlapping children | mitigate | overlapped runs report cpu_s None, so render_timeout never rests on a mixed measurement; Semaphore(1) stays |
| T-261128-v47-07 | Tampering | sanitize leaves a copy on an unexpected exception | mitigate | except BaseException removes dst and re-raises (test) |
</threat_model>

<verification>
git log -5 --format="%an <%ae> %s" shows two test, two fix and one docs commit by street1983nk
<k.cherif@outlook.de>, none with closes/fixes #N, Claude-Session or Co-Authored-By;
grep -n "imagecheck.check_images(source)" backend/src/pii_redaction_backend/workers/precheck.py finds
one line (unchanged); grep -cE "MAX_EMBEDDED_HITS|MAX_IMAGE_NESTING" over backend/src is 0;
grep -n "except BaseException" backend/src/pii_redaction_backend/intake/sanitize.py finds one line;
git status shows only .planning/debug/ untracked.
</verification>

<success_criteria>
Locally all gates green and every REVIEW.md finding resolved as in the findings table, with test
names in SUMMARY.md. After the owner's push: sandbox.yml green on amd64 and arm64 with the
SOFFICE-CORPUS lines of quick 261128-st4 unchanged (1800107 too_large without soffice, BuFI
reaching soffice).
</success_criteria>

<output>
Create `.planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/SUMMARY.md` when done
</output>
