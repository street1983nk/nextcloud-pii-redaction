---
quick_id: 261128-st4
phase: quick-261128-st4
plan: 01
type: tdd
wave: 1
depends_on: []
files_modified:
  - backend/src/pii_redaction_backend/intake/imagecheck.py
  - backend/src/pii_redaction_backend/intake/limits.py
  - backend/src/pii_redaction_backend/intake/sanitize.py
  - backend/src/pii_redaction_backend/workers/precheck.py
  - backend/src/pii_redaction_backend/workers/child.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/src/pii_redaction_backend/model.py
  - backend/src/pii_redaction_backend/logs.py
  - backend/src/pii_redaction_backend/sandbox/profiles.py
  - backend/tests/intake_builders.py
  - backend/tests/test_imagecheck.py
  - backend/tests/test_precheck_worker.py
  - backend/tests/test_sanitize.py
  - backend/tests/test_container_corpus_helpers.py
  - backend/tests/test_runner.py
  - backend/tests/test_child.py
  - backend/tests/test_model.py
  - backend/tests/test_php_schema.py
  - backend/tests/test_log_calls.py
  - backend/tests/test_logs.py
  - backend/tests/test_trilingual.py
  - backend/tests/test_playwright_contract.py
  - backend/tests/test_jail_profiles.py
  - backend/tests/test_ci_soffice_cap.py
  - backend/tests/test_container_corpus.py
  - backend/tests/test_container_soffice_diag.py
  - backend/tests/probes/as_cap.py
  - ci/soffice_cap.py
  - ci/playwright/helpers.ts
  - ci/playwright/review.spec.ts
  - .github/workflows/sandbox.yml
  - php/lib/Model/Reason.php
  - php/src/ReviewPlaceholder.vue
  - php/l10n/de.json
  - php/l10n/de.js
  - php/l10n/de_DE.json
  - php/l10n/de_DE.js
  - php/l10n/en.json
  - php/l10n/en.js
  - php/l10n/fr.json
  - php/l10n/fr.js
  - php/tests/Unit/ModelTest.php
  - php/tests/Unit/JobServiceTest.php
  - .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-SKELETON.md
  - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-24-PLAN.md
  - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
  - .planning/STATE.md
  - .planning/quick/261128-st4-pixel-vorpruefung-render-timeout-und-sof/PLAN.md
  - .planning/quick/261128-st4-pixel-vorpruefung-render-timeout-und-sof/SUMMARY.md
autonomous: true
requirements: [QUICK-261128-st4]
date: 2026-11-28
must_haves:
  truths:
    - "Security model (orchestrator 28.11.2026): the soffice RLIMIT_AS of 2304 MiB is the security boundary against decode bombs, any bomb that slips past the pre-check ends as render_failed with nothing left, never as a server outage; the pixel pre-check is the first line that refuses the bombs it can measure with a clear too_large before soffice starts"
    - "Decision 1: the pre-check child refuses a DOCX or ODT with verdict too_large, before sanitize and soffice, when the header pixels of all images in the package (never decoded) exceed 400,000,000, or one image frame exceeds limits.MAX_IMAGE_PIXELS (100,000,000); exactly 400,000,000 passes, 400,000,001 is refused"
    - "Images are found by their bytes in every member at any depth, never by name or media folder; measured: PNG (APNG frames), JPEG (the first frame header, any SOF variant), GIF (every frame as max of screen and descriptor), BMP, TIFF (every IFD), WebP (animation frames), DIBs in the bitmap records of EMF and WMF (RLE4/RLE8 included), EMF+ bitmap headers, data URIs of SVG (base64 and percent encoded, nested SVG to depth 3), office:binary-data of XML parts, gzip members (SVGZ, EMZ, WMZ) as their content; refused: BigTIFF, unreadable headers of measured raster formats, unparsed raster formats, more than 4096 embedded hits in one member, gzip over its cap, nesting deeper than 3"
    - "A made BuFI-shaped package (267 images, largest 2248x2508, about 158,065,325 pixels) passes, a legit EMF with a small DIB passes; a made 1800107-shaped package (144 PNG, largest 12080x672, at least 945,375,721 pixels) is refused; through tests/product_path the refused one ends failed/too_large and the convert double is never called"
    - "Decision 2: PROFILES['soffice'].address_space == 2304 MiB (2,415,919,104 bytes), 1.5 x 1432624 kB rounded up to 256 MiB, comment with the values, 2026-11-28, runs 46167327129 and 46177278034 and the excluded pixel bomb; 02-24-PLAN.md carries the owner-decision note"
    - "Decision 3: Reason render_timeout exists in model.py, Reason.php, helpers.ts and the UI card in DE, EN, FR; soffice stopped by its wall clock (ChildTimeout), by SIGXCPU (signal 24 or exit 152) or by SIGKILL (signal 9 or exit 137) with measured child CPU >= profile cpu_s - 1 is render_timeout; every other soffice failure, an address space abort included, stays render_failed; cpu_s is an allowed log key in logs.py, test_log_calls.py, test_logs.py and 01-SKELETON.md"
    - "Decision 4: the container corpus test expects 1800107_pdf.odt and .docx failed/too_large with soffice never started, BuFI odt/docx reaching soffice, as_limit 2415919104 wherever soffice ran; the negative cap test still ends failed/render_failed under 256 MiB with nothing left, its control cap is the product cap; the gate test shows the tiny DOCX ending render_timeout after about 120 s wall"
    - "Pixel text (owner): the existing too_large card text stays, no separate pixel text"
    - "Every behaviour has a RED commit before its GREEN commit; all gates green; full pytest at least 1661 passed on top of the new tests"
  artifacts:
    - path: "backend/src/pii_redaction_backend/intake/imagecheck.py"
      provides: "header-only pixel count of a ZIP package, check_images(path) raising Rejected('too_large')"
      contains: "def check_images("
    - path: "backend/src/pii_redaction_backend/intake/limits.py"
      provides: "MAX_PACKAGE_PIXELS and the bounds of the embedded scans"
      contains: "MAX_PACKAGE_PIXELS: Final = 400_000_000"
    - path: "backend/tests/intake_builders.py"
      provides: "shared header and package builders for imagecheck, precheck, sanitize and product_path tests"
      contains: "def png_header("
    - path: "backend/src/pii_redaction_backend/sandbox/profiles.py"
      provides: "soffice address space 2304 MiB with the measurement comment"
      contains: "address_space=2304 * MIB"
    - path: "backend/src/pii_redaction_backend/model.py"
      provides: "Reason.RENDER_TIMEOUT"
      contains: "RENDER_TIMEOUT = \"render_timeout\""
    - path: "backend/src/pii_redaction_backend/logs.py"
      provides: "cpu_s in ALLOWED_EXTRA"
      contains: "\"cpu_s\""
    - path: "php/lib/Model/Reason.php"
      provides: "Reason::RenderTimeout"
      contains: "case RenderTimeout = 'render_timeout';"
    - path: "php/src/ReviewPlaceholder.vue"
      provides: "failure card of render_timeout"
      contains: "case 'render_timeout':"
    - path: "backend/tests/test_imagecheck.py"
      provides: "parser, limit, boundary, carrier and positive control tests with pymupdf and Pillow as independent encoders"
      contains: "def test_exactly_the_package_limit_passes_and_one_pixel_more_is_refused"
  key_links:
    - from: "workers/precheck.py _check"
      to: "intake/imagecheck.check_images"
      via: "call after xmlcheck.check_parts for docx and odt"
      pattern: "imagecheck\\.check_images\\(source\\)"
    - from: "intake/sanitize.py"
      to: "intake/imagecheck.check_images"
      via: "the cleaned copy is checked again before soffice opens it"
      pattern: "check_images\\(dst\\)"
    - from: "runner/runner.py _analyze"
      to: "Reason.RENDER_TIMEOUT"
      via: "_child_failure_reason('soffice', exc) on the exception of self._convert"
      pattern: "RENDER_TIMEOUT"
    - from: "workers/child.py run_child"
      to: "ChildFailed.cpu_s"
      via: "RUSAGE_CHILDREN delta after reap_group"
      pattern: "cpu_s"
    - from: "runner/runner.py LOGGER.info extra cpu_s"
      to: "logs.py ALLOWED_EXTRA"
      via: "allowlist, checked statically by tests/test_log_calls.py"
      pattern: "\"cpu_s\""
---

# Plan

Owner decision 28.11.2026 after quick 261128-qaa (CI run 46177278034, commit 1dee877): the soffice
memory of 1800107_pdf.odt is a pixel bomb from the PDF import, and 1800107_pdf.docx is a CPU
problem that more time does not solve. Four decisions: a pixel pre-check before soffice, the
soffice address space 2304 MiB, a new reason render_timeout, the container tests updated.
Revised after the plan check (orchestrator, same day): security model, more carriers, cpu_s log
key, task split, verify hygiene.

Facts from the job log of run 46177278034 (SOFFICE-DIAG lines, both arches identical):

- 1800107_pdf.odt/.docx: 144 PNG, pixels 945,375,721, largest 12080x672. ODT product run VmPeak
  4,576,892 kB, 66 s; tiny ODT 870,400 kB, 14.5 s, review, 112 pages.
- 1800107_pdf.docx jailed with a 900 s wall: soffice=exit=137_signal=None, soffice_ms 125230,
  cpu_s 125.2; tiny DOCX the same (125.2 CPU s, exit 137); unjailed still running at 900.1 CPU s.
  RLIMIT_CPU kills soffice.bin with SIGKILL and the soffice wrapper reports it as exit 137.
- BuFI odt/docx: 267 images (6 PNG, 261 JPEG), pixels 158,065,325, largest 2248x2508 (5.6 MP).
  BuFI odt VmPeak 1,432,624 kB (arm64, run 46167327129), the highest outside the bomb.
- 1913500 odt/docx: no images.

## Security model (orchestrator decision 28.11.2026)

The RLIMIT_AS of soffice (2304 MiB) is the security boundary against decode bombs: whatever
slips through ends as render_failed with nothing left behind, never as an outage of the server.
The pixel pre-check is the first line: it measures exactly where that is cheap and the carrier
is common, and gives the user a clear too_large before soffice starts. It is best effort, not
the boundary; residual carriers are named in T-261128-st4-05.

## Planner decisions

1. **Where the check runs.** New module intake/imagecheck.py, called in the precheck child (jail
   profile precheck: 60 s, 1 GiB) after zipcheck.check_zip and xmlcheck.check_parts, so the ZIP
   structure rules (entry count, member and total sizes, ratios, traversal and colliding names,
   overlapping data, encryption) hold before the first member is read. The cleaner checks its
   cleaned copy again with the same call (LibreOffice only opens that copy, T-02-13). Each member
   is read once, whole, at most limits.ZIP_MAX_MEMBER_BYTES, one at a time (the sum is bounded by
   ZIP_MAX_TOTAL_BYTES = 256 MiB from check_zip). Nested ZIP archives are never opened
   (ZIP_MAX_DEPTH 0), as in zipcheck.
2. **By bytes, not by name.** soffice finds an image through any relationship or href, at any
   path, with any extension. Every non-folder member is sniffed by its first bytes; nested
   folders, missing or misleading extensions count the same. Two members with the same bytes
   count twice (LibreOffice may share one bitmap; counting twice errs safe).
3. **Measured exactly** (parsers for PNG, JPEG, GIF copied from ci/soffice_diag.py, commit
   2de7726, and extended; never imported from ci/):
   - PNG: IHDR; an acTL chunk before the first IDAT multiplies by num_frames.
   - JPEG: segment walk from SOI (fill bytes, standalone markers, lengths bounds checked); every
     SOF variant (SOF0 to SOF15 except C4, C8, CC) is recognised, and the FIRST frame header
     before the first SOS is counted. Reason: a JPEG has one frame header in baseline,
     progressive, extended and lossless coding; libjpeg-turbo, LibreOffice's decoder, decodes
     that first frame and rejects hierarchical streams, so a later SOF is never decoded. An EXIF
     thumbnail inside APP1 is skipped with its segment (a separate decode only for previews).
   - GIF: block walk (extensions and sub-blocks skipped by their lengths); each image
     descriptor counts max(screen_w x screen_h, desc_w x desc_h), because LibreOffice composes
     every frame onto a canvas that must hold the frame; the per-frame limit applies to that
     value. A GIF without a descriptor counts the screen once.
   - BMP: DIB header size 12 (u16 width/height) or 40 and more (i32 width, absolute i32 height).
   - TIFF: II*\0 or MM\0*, main IFD chain, ImageWidth 256 and ImageLength 257 as SHORT or LONG,
     sum over IFDs, visited offsets, at most 4096 IFDs. BigTIFF (II+\0, MM\0+) is refused.
   - WebP: RIFF/WEBP; VP8, VP8L, VP8X canvas; with ANIM the canvas times the ANMF count.
   - EMF (record 1 with " EMF" at offset 40) and WMF (placeable D7 CD C6 9A or standard header):
     bounded record walk (EMF: Type and Size u32, Size a multiple of 4, at least 8, the record fully
     inside the member, stop at EMR_EOF 0x0E; WMF: Size u32 in 16 bit words, at least 3 words,
     Function u16, the record fully inside the member, stop at META_EOF 0x0000). Any record that
     breaks these rules ends the walk at once (no loop on a Size of 0, so a broken file costs
     microseconds, never the 60 s wall of the precheck jail) and keeps what was counted. In the bitmap records (EMF 0x4C BITBLT,
     0x4D STRETCHBLT, 0x4E MASKBLT, 0x4F PLGBLT, 0x50 SETDIBITSTODEVICE, 0x51 STRETCHDIBITS, 0x72
     ALPHABLEND, 0x74 TRANSPARENTBLT with offBmi/cbBmi, MASKBLT and PLGBLT also offBmiMask, at the
     offsets of MS-EMF 2.3.1; WMF 0x0940 DIBBITBLT, 0x0B41 DIBSTRETCHBLT, 0x0F43 STRETCHDIB, 0x0D33
     SETDIBTODEV with the DIB at the parameter offset of MS-WMF 2.3.1, the no-bitmap variants by
     record size) the BITMAPINFOHEADER or BITMAPCOREHEADER gives width x |height|, whatever the
     compression (RLE4 and RLE8 declare large sizes with few bytes, which is exactly the bomb).
     EMF+ (EMR_COMMENT 0x46 with "EMF+"): EmfPlusObject of type Image with an EmfPlusBitmap header
     gives Width x Height; continuation records and anything unparsable are left to the cap. A
     broken record walk stops the walk and keeps what was counted (EMF is common in real Word
     documents and is never refused for being odd); a DIB over the per-frame limit or the total
     refuses. The "8 px per stored byte" rule of the first draft is dropped.
   - gzip members (1F 8B: SVGZ, EMZ, WMZ): decompressed with zlib.decompressobj(wbits=31) in
     blocks, output capped at ZIP_MAX_MEMBER_BYTES and at ZIP_MALICIOUS_RATIO times the input;
     over a cap, trailing data after the first gzip member, or gzip inside gzip is too_large; the
     content is then measured as its sniffed format.
   - Order of the sniff: binary signatures first (raster formats, refused raster formats, EMF,
     WMF, SVM, EPS, gzip, and fonts 00 01 00 00, OTTO, true, ttcf, wOFF, wOF2, which count 0);
     only a member without a binary signature that decodes as text (strict UTF-8, or UTF-16 when
     it starts with a UTF-16 BOM) is looked at as SVG or XML. An undecodable member that happens
     to contain an svg tag (a font with an SVG table, an OLE object) counts as other, 0.
   - SVG: a text member is SVG when a bounded scan finds an svg start tag (regex for an optional
     prefix, "svg", then whitespace, "/" or ">") anywhere in it, decoded as UTF-8, or as UTF-16
     when it starts with a UTF-16 BOM (see the sniff order above). Every data:image URI in it is measured: base64 (strict
     decode after whitespace removal) and percent encoded (urllib.parse.unquote_to_bytes);
     image/svg+xml payloads recurse, depth at most 3, deeper is too_large; an undecodable or
     unparsable payload is too_large. The vector part counts 0.
   - XML parts (start with "<" after BOM and whitespace, not SVG): every office:binary-data
     element (ODF inline image) is base64 decoded and measured; unparsable is too_large.
   - Embedded scan of EMF, WMF and SVM members: PNG, JPEG and GIF signatures found with a bytes.find
     loop are parsed from their offset and counted when they parse (failed matches are ignored,
     random bytes match three byte signatures by chance). At most limits.MAX_EMBEDDED_HITS = 4096
     signature hits, data URIs or binary-data elements per member; more is too_large.
4. **Refused as too_large:** a member sniffed as a measured raster format whose header is
   truncated, zero sized or out of bounds; BigTIFF; a raster format the parser does not read
   (Photoshop 8BPS, JPEG 2000 box and codestream, JPEG XL, HEIF/AVIF ftyp brands heic heix mif1
   avif, QOI, PNM P1 to P7 followed by whitespace, Sun raster, XPM, XBM): rare in office
   packages, their pixels cannot be bounded without decoding, and the too_large text already
   says "reduce the images".
5. **Left to the cap, no new parser** (residual, T-261128-st4-05): the binary TIFF/WMF preview
   of DOS EPS, the zlib compressed DIBs inside SVM (only plain embedded PNG/JPEG/GIF signatures
   are counted), PICT, MET, TGA, PCX, bitmaps inside OLE embeddings, EMF+ continuation objects.
6. **Limits.** limits.MAX_PACKAGE_PIXELS = 400,000,000 (owner) and the existing
   limits.MAX_IMAGE_PIXELS = 100,000,000 per frame (the PDF stage C limit; BuFI's largest is
   5.6 MP, the bomb's largest 8.1 MP, so it decides neither and stops a single giant bitmap that
   alone decodes to 400 MB). New limits.MAX_EMBEDDED_HITS = 4096 and limits.MAX_IMAGE_NESTING = 3.
   Over any: Rejected("too_large"). The sum stops early once over the total.
7. **Pixel case text: owner decision.** The reason is too_large with its existing card text
   ("It exceeds a safety limit. Split it into smaller files or reduce the images."); no separate
   pixel text.
8. **render_timeout mapping.** run_child measures the CPU seconds of the child as the delta of
   resource.getrusage(RUSAGE_CHILDREN) ru_utime + ru_stime around the run, the second reading
   after reap_group (one child at a time; the server is subreaper, so an orphaned soffice.bin is
   counted when reaped), and attaches it to ChildFailed as cpu_s (None on Windows). Run 46177278034
   measured exactly this delta: 125.2 s at the 125 s limit. For kind soffice: ChildTimeout, signal
   24 or exit 152 (SIGXCPU, only RLIMIT_CPU sends it), and signal 9 or exit 137 with cpu_s >= the
   soffice profile cpu_s minus 1 are render_timeout. A SIGKILL with less CPU (OOM killer) and
   everything else stay render_failed. An address space abort (bad_alloc, std::terminate,
   SIGABRT, exit 134 or a plain exit 1) is NOT mapped to too_large: abort has many causes and the
   product has no VmPeak of the dead child; the negative cap test pins this as render_failed.
   cpu_s goes into the log as a number, so it joins ALLOWED_EXTRA (logs.py), the literal set in
   tests/test_log_calls.py, the literal SKELETON_EXTRA in tests/test_logs.py and the key list of
   01-SKELETON.md.
9. **render_timeout notifies** like render_failed (Reason::isPrecheckRefusal stays false): a
   failure after the conversion started, not a pre-check refusal.
10. **soffice_cap.py keeps its logic.** A file the pre-check refuses never reaches soffice, so its
   entry has soffice_ende None and no VmPeak; derive() neither counts it toward the highest
   VmPeak nor marks it incomplete, and comment() prints "no soffice (too_large)". The printed cap
   becomes 2304 MiB by itself (BuFI odt arm64 1432624 kB is the highest). One docstring sentence
   and a regression test pin it.
11. **The diagnosis test is repurposed.** Its five runs assumed an unlimited address space and
   product runs of the bomb (now refused in seconds), and the unjailed 900 s run cost about 15
   minutes per amd64 job for an answered question. It becomes the end-to-end gate of decisions 1
   and 3 on both arches: both 1800107 originals refused too_large before soffice; the tiny ODT
   (no pixels, 112 pages) reaches review under the 2304 MiB cap (positive control); the tiny DOCX
   ends render_timeout after about 120 s wall (ChildTimeout at the product wall of 120 s, or
   RLIMIT_CPU at 125 CPU s, whichever comes first; both map to render_timeout). The inventory
   step of sandbox.yml, ci/soffice_diag.py and its unit tests stay: the tiny copies feed this
   gate, and SOFFICE-DIAG-IMAGES stays an independent pixel count per CI run.
12. **Test hygiene.** Shared builders live in backend/tests/intake_builders.py (no test
   functions): png_header, jpeg_header, gif_header, emf_with_dib, wmf_with_dib, svg_with_uri,
   gzip_member, docx_package, odt_package. RED tests never break collection: parametrize with
   plain words, build exceptions and new symbols inside the test body. Every verify chain runs
   under set -o pipefail.

## Interfaces (current state, executor greps before use)

- intake/verdict.py: `Rejected(verdict)`, `VERDICTS`, `OK`. intake/limits.py: `MAX_IMAGE_PIXELS`,
  `ZIP_MAX_MEMBER_BYTES`, `ZIP_MAX_TOTAL_BYTES`, `ZIP_MALICIOUS_RATIO`, `MIB`.
  intake/zipcheck.py: `check_zip(path) -> ZipReport(entries, names)`, `_UNREADABLE` (copy the
  tuple, never import a private name).
- workers/precheck.py: `_check(source, expected)`, `judge(source, expected) -> Answer`
  (Rejected -> its word, MemoryError -> too_large, any other Exception -> damaged).
- intake/sanitize.py: `sanitize(src, dst, fmt) -> SanitizeReport`; after writing it calls
  `check_zip(dst)` and `check_parts`; a Rejected removes dst.
- workers/child.py: `ChildTimeout`, `ChildFailed(exit_code, stderr_tail="")` with `.signal`,
  `run_child(...)` with `reap_group(process.pid)` in finally.
- runner/runner.py: `_child_failure_reason(kind, exc)`, `_SIGXCPU = 24`, `_SIGXFSZ = 25`,
  `_EXIT_LAYER_FAILED = 71`; `_analyze` calls `self._timed("soffice", self._convert(clean,
  folder / "pdf", str(job.job_id)))`; the generic except logs "render step failed" with
  exc_type, exit_code, signal, stderr_tail, reason.
- logs.py: `ALLOWED_EXTRA` frozenset; tests/test_log_calls.py holds the same set as a literal and
  test_the_allowlist_matches_logs_py_once_it_carries_one compares them; tests/test_logs.py holds
  its own literal SKELETON_EXTRA and asserts frozenset(logs.ALLOWED_EXTRA) == SKELETON_EXTRA; 01-SKELETON.md line 53
  lists the keys (bring the list in line with logs.py when adding cpu_s).
- sandbox/profiles.py: `PROFILES`, `profile_for(name)`, `Profile.cpu_s = wall_s + 5` (soffice 125).
- tests: `test_runner.py` Fake (`convert_error`, `child_errors`),
  `test_failures_of_render_or_soffice_stay_render_failed`, `test_the_child_failure_words`;
  `test_container_corpus.py` `Sampler`, `WatchedConvert`, `leftovers`, `DASH`,
  `load_real_corpus`, `TEST_CAP`, `CONTROL_CAP`, `PRODUCT_COMMAND`;
  `product_path.run_product(source, job_id, root, convert) -> ProductRun(result, reason, ...)`;
  `test_ci_soffice_cap.py` `sc()`; `tests/conftest.py` `ci_module`.
- Independent encoders (rule "Gegenprobe nie mit dem Muster der Umsetzung"): pymupdf (PNG, JPEG)
  and Pillow 13.0.0 (in uv.lock through pikepdf: animated GIF, APNG, BMP, multi-page TIFF, WebP
  static and animated; Pillow also writes a WMF/EMF only on Windows, so EMF/WMF records are hand
  built from MS-EMF/MS-WMF in intake_builders.py, and SUMMARY.md says so). Limit tests use hand
  written headers with large declared sizes: nothing is ever decoded.

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: imagecheck parsers and unit tests (RED, then GREEN)</name>
  <files>backend/tests/intake_builders.py, backend/tests/test_imagecheck.py, backend/src/pii_redaction_backend/intake/imagecheck.py, backend/src/pii_redaction_backend/intake/limits.py</files>
  <behavior>
    - frames of pymupdf PNG 3x2 and JPEG 30x17, a JPEG with a 70 KiB APP1 before the SOF, a JPEG patched to SOF2 (first frame header counted); Pillow GIF 5x7 with 3 frames, APNG 4x4 with 2 frames, BMP 9x6 bottom up and top down, TIFF pages 8x8 and 4x2, WebP 16x10 static and animated with 3 frames
    - GIF with screen 1x1 and one frame 30000x30000 counts 900,000,000 and is refused (per frame)
    - BigTIFF II+ and MM+ refused; a TIFF IFD loop refused; a PNG cut after 20 bytes, a PNG without IDAT, SOI plus EOI, a JPEG segment past the end, a GIF walk past the end, zero width or height: all refused
    - exactly 400,000,000 pixels (four PNG headers 10000x10000) pass; one more 1x1 PNG is refused; one PNG 10000x10001 is refused, 10000x10000 passes
    - images under deep paths, with a wrong or no extension, all count; identical members count twice; a nested ZIP with a bomb inside is not opened and passes
    - every refused raster format of planner decision 4 is too_large
    - EMF and WMF each declaring a 50000x50000 RLE8 DIB in a bitmap record are refused; a legit EMF with a 64x64 DIB passes and counts 4096; an EMF with a broken record after a small DIB passes; a WMF with a Size 0 record after a 64x64 DIB counts 4096, passes and runs in under 1 s (time.monotonic in the test); an EMF+ bitmap header 20000x20000 is refused
    - SVGZ (gzip) carrying an SVG with a data URI PNG 10000x10001 is refused; gzip over its output cap and gzip inside gzip are refused
    - SVG detection: svg tag after a long comment, UTF-16 with BOM; base64 and percent-encoded data URIs measured; nested image/svg+xml depth 3 passes, depth 4 refused; unparsable payload refused; an SVG without data URIs counts 0; positive control: an ODT whose Pictures/ or Fonts/ holds a made TTF (00 01 00 00, an SVG table whose bytes contain an svg tag with a data URI bomb, plus invalid UTF-8 bytes) passes and counts 0; a made OTTO and a wOFF member count 0; an ODF XML part with office:binary-data of a PNG 10000x10001 is refused
    - an EMF with 4097 PNG signatures is refused; 4096 harmless hits pass; random bytes with a JPEG SOI inside an EMF that do not parse are ignored
    - positive control: BuFI-shaped DOCX and ODT pass; 1800107-shaped DOCX and ODT are refused
  </behavior>
  <action>
  RED. New backend/tests/intake_builders.py (module docstring: shared builders of quick
  261128-st4, no tests; the EMF/WMF records follow MS-EMF 2.3.1 and MS-WMF 2.3.1 field by field
  with the section in a comment; packages are written into a given path with zipfile, DOCX with
  [Content_Types].xml, word/document.xml and word/media/, ODT with mimetype first and stored,
  content.xml, META-INF/manifest.xml and Pictures/). Header-only builders: PNG signature + IHDR
  + 1 byte IDAT + IEND with zlib.crc32 CRCs; JPEG SOI + SOF0 + SOS + EOI; GIF header, screen and
  descriptors without image data beyond one empty sub-block. New backend/tests/test_imagecheck.py
  (docstring: owner 28.11.2026, quick 261128-st4, run 46177278034 facts in two lines, the
  security model in one line, the independent encoders) with the tests of the behavior block;
  the boundary test is named test_exactly_the_package_limit_passes_and_one_pixel_more_is_refused.
  BuFI-shaped: 6 PNG and 261 JPEG, largest 2248x2508, total within 1 % of 158,065,325.
  1800107-shaped: 144 PNG, one 12080x672, total at least 945,375,721. Refusals assert
  pytest.raises(Rejected) and .verdict == "too_large"; imports of the product module happen
  inside a fixture or the test body, so collection works while the module is missing. Run: the
  new tests fail (module missing), older tests pass, collection of the whole suite is clean.
  ruff check and format --check on both files. Commit only these two files with git -c
  user.name=street1983nk -c user.email=k.cherif@outlook.de commit, message
  "test(quick-261128-st4): header-only pixel count of DOCX and ODT packages (RED)", body one line
  naming run 46177278034. No closes/fixes #N, no Claude-Session line, no Co-Authored-By.

  GREEN. limits.py: MAX_PACKAGE_PIXELS: Final = 400_000_000 with a comment (owner 28.11.2026,
  quick 261128-st4: 1800107_pdf.odt 945,375,721 pixels, 3.78 GB decoded, VmPeak 4.58 GB; BuFI
  158,065,325; one frame stays MAX_IMAGE_PIXELS; the RLIMIT_AS of soffice is the boundary, this
  is the first line), MAX_EMBEDDED_HITS: Final = 4096, MAX_IMAGE_NESTING: Final = 3. New
  intake/imagecheck.py, standard library only, module docstring with the security model,
  planner decisions 1 to 6 in short and the copy note (ci/soffice_diag.py, 2de7726); Final
  constants for every signature and record type; frozen slots dataclass ImageReport(images,
  pixels). Functions (names may vary, behaviour may not): sniff(data); per-format frame parsers
  returning (width, height, frames) or None and never raising (struct.error, IndexError,
  ValueError caught inside); metafile walkers for EMF and WMF returning a list of frame pixel
  counts; _gunzip(data) bounded; _svg_payloads(text) and _binary_data(text) bounded by
  MAX_EMBEDDED_HITS; member_pixels(data, depth) applying planner decisions 3 to 6 and raising
  Rejected("too_large"); check_images(path) -> ImageReport over ZipFile.infolist (folders
  skipped, each member read with a cap of ZIP_MAX_MEMBER_BYTES + 1, more is too_large), early
  stop over MAX_PACKAGE_PIXELS, zipfile's unreadable errors (same tuple as zipcheck) mapped to
  Rejected("damaged"). No message, name or number travels in an exception (T-02-33). Gates
  (verify) until green. Commit limits.py and imagecheck.py, same author and rules, message
  "feat(quick-261128-st4): header-only pixel count of DOCX and ODT packages".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_imagecheck.py -q 2>&1 | tail -3 && uv run pytest --collect-only -q 2>&1 | tail -1 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits (RED, feat); every behavior line green; ruff, pyright, vulture clean; imagecheck is not yet called by the product.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 2: Wire the pixel check into precheck, sanitize and the product path (RED, then GREEN)</name>
  <files>backend/tests/test_precheck_worker.py, backend/tests/test_sanitize.py, backend/tests/test_container_corpus_helpers.py, backend/src/pii_redaction_backend/workers/precheck.py, backend/src/pii_redaction_backend/intake/sanitize.py</files>
  <behavior>
    - precheck.judge on a 1800107-shaped DOCX and ODT answers verdict too_large, format None; on a BuFI-shaped one answers ok
    - a package that is a pixel bomb and also carries a traversal name answers unsafe_content (structure first)
    - sanitize of a pixel bomb raises Rejected too_large and leaves no dst
    - product_path.run_product of the 1800107-shaped DOCX: failed, too_large, the convert double never called
  </behavior>
  <action>
  RED. Add the tests of the behavior block to the three test files, packages from
  tests/intake_builders.py; the product_path test uses a convert double that records calls
  (follow the doubles already in test_container_corpus_helpers.py). Run: the new tests fail
  (judge answers ok), older ones pass. Commit the three files, same author and rules, message
  "test(quick-261128-st4): the pixel check runs in the pre-check and on the cleaned copy (RED)".

  GREEN. workers/precheck.py: import imagecheck in _check and call
  imagecheck.check_images(source) after xmlcheck.check_parts(...) for docx and odt; docstring
  names stage B2 and the security model in one sentence. intake/sanitize.py: call
  check_images(dst) right after the existing re-check of the cleaned copy, inside the same
  Rejected handling so dst is removed. Gates until green. Commit the two product files, message
  "feat(quick-261128-st4): pixel pre-check of DOCX and ODT before soffice, 400 million pixels per
  package".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_precheck_worker.py tests/test_sanitize.py tests/test_sanitize_worker.py tests/test_container_corpus_helpers.py tests/test_imagecheck.py -q 2>&1 | tail -3 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits; the bomb is refused in the pre-check child and on the cleaned copy; BuFI-shaped passes; the product path never calls convert for the bomb.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 3: Reason render_timeout, its mapping and the cpu_s log key (RED, then GREEN)</name>
  <files>backend/tests/test_runner.py, backend/tests/test_child.py, backend/tests/test_model.py, backend/tests/test_php_schema.py, backend/tests/test_log_calls.py, backend/tests/test_logs.py, php/tests/Unit/ModelTest.php, php/tests/Unit/JobServiceTest.php, ci/playwright/helpers.ts, backend/src/pii_redaction_backend/model.py, backend/src/pii_redaction_backend/workers/child.py, backend/src/pii_redaction_backend/runner/runner.py, backend/src/pii_redaction_backend/logs.py, php/lib/Model/Reason.php, .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-SKELETON.md</files>
  <behavior>
    - soffice: timeout, sigxcpu_signal (-24), sigxcpu_exit (152), sigkill_exit_at_limit (137, cpu_s 125.2), sigkill_signal_at_limit (-9, cpu_s 124.0) are render_timeout
    - soffice: sigkill_exit_low_cpu (137, cpu_s 10.0), sigkill_exit_no_cpu (137), abort_exit (134), abort_signal (-6), exit1, sigxfsz are render_failed; exit71 is render_failed and marks the jail once
    - render child: timeout and sigxcpu stay render_failed; precheck and sanitize words unchanged
    - ChildFailed keeps its positional signature, cpu_s defaults to None; on Linux run_child attaches cpu_s of at least 0.5 for a child that burns 1 s of CPU and exits 3 (linux marked)
    - the closed lists end with render_timeout in Python, PHP, test_php_schema and helpers.ts; ModelTest puts it among the errors, JobServiceTest errorReasons notifies for it
    - cpu_s is in the literal ALLOWED_EXTRA of test_log_calls.py and in the literal SKELETON_EXTRA of test_logs.py; both allowlist tests then demand it in logs.py
  </behavior>
  <action>
  RED. test_runner.py: split test_failures_of_render_or_soffice_stay_render_failed into a render
  test (all errors stay render_failed) and soffice tests parametrised with the plain words of the
  behavior block; a helper in the test body turns a word into the exception (ChildFailed with
  the cpu_s keyword is built there, so the missing keyword fails the test, not the collection)
  and the expected reason is looked up by name with getattr(Reason, "RENDER_TIMEOUT") inside the
  body. Extend test_the_child_failure_words the same way. test_child.py: cpu_s default None and
  the linux marked run_child test (the child is a script file written to tmp_path, run with
  python -I, that loops on time.process_time for 1 s and exits 3; never python -c).
  test_model.py, test_php_schema.py: append "render_timeout" after "signature_declined".
  test_log_calls.py: add "cpu_s" to the literal ALLOWED_EXTRA; test_logs.py: add "cpu_s" to the literal SKELETON_EXTRA (asserted equal to logs.ALLOWED_EXTRA, line about 75). php ModelTest.php: append to the
  closed list and to the non-refusal list; JobServiceTest.php errorReasons: yield
  'render_timeout'. ci/playwright/helpers.ts REASONS: append 'render_timeout'. Run: the new
  backend tests fail (no RENDER_TIMEOUT, no cpu_s, allowlist differs), older ones pass,
  collection clean; PHPUnit is CI only (no PHP on this machine). Commit these nine files, same
  author and rules, message "test(quick-261128-st4): reason render_timeout for soffice stopped by
  time or CPU (RED)".

  GREEN. model.py: RENDER_TIMEOUT = "render_timeout" last, comment "quick 261128-st4: soffice
  stopped by its wall clock or RLIMIT_CPU". child.py: ChildFailed(exit_code, stderr_tail="",
  cpu_s: float | None = None); run_child reads the children CPU (helper _children_cpu_s(), None
  on win32) before create_subprocess_exec and again after reap_group and passes the delta.
  runner.py: constants _SIGKILL = 9, _SHELL_SIGNAL_BASE = 128, _CPU_SLACK_S = 1.0 with comments
  (run 46177278034: exit 137, cpu_s 125.2 at the 125 s limit); _child_failure_reason gains the
  soffice branch of planner decision 8 after the exit 71 rule, its docstring says why an address
  space abort stays render_failed. In _analyze wrap only the soffice call: on ChildTimeout or
  ChildFailed call self._note_jail, log "render step failed" with the existing keys plus cpu_s
  and the reason word, and raise _Fail(_child_failure_reason("soffice", exc)) from None; the
  generic except stays for render and the rest. logs.py: "cpu_s" into ALLOWED_EXTRA (scalar).
  01-SKELETON.md line 53: add cpu_s to the key list and bring the list in line with logs.py
  (German prose, no dashes). Reason.php: case RenderTimeout = 'render_timeout'; last, one line
  comment; isPrecheckRefusal unchanged (planner decision 9). Gates until green. Commit the
  product files and 01-SKELETON.md, message "feat(quick-261128-st4): render_timeout when soffice
  is stopped by its wall clock or RLIMIT_CPU".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_runner.py tests/test_child.py tests/test_model.py tests/test_php_schema.py tests/test_log_calls.py tests/test_logs.py tests/test_playwright_contract.py tests/test_nc.py -q 2>&1 | tail -3 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits; the mapping table holds; closed lists equal on both sides; cpu_s allowed in logs.py, test_log_calls.py and 01-SKELETON.md; nothing outside the soffice call changed its word.</done>
</task>

<task type="auto" tdd="true">
  <name>Task 4: The render_timeout card in DE, EN, FR (RED, then GREEN)</name>
  <files>backend/tests/test_trilingual.py, backend/tests/test_playwright_contract.py, php/src/ReviewPlaceholder.vue, php/l10n/de.json, php/l10n/de.js, php/l10n/de_DE.json, php/l10n/de_DE.js, php/l10n/en.json, php/l10n/en.js, php/l10n/fr.json, php/l10n/fr.js, ci/playwright/review.spec.ts, .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md</files>
  <behavior>
    - ReviewPlaceholder.vue failure() has case 'render_timeout' with the two keys below
    - every php catalogue (de, de_DE, en, fr; .json and .js) carries both keys with the texts below; de equals de_DE; DE contains "für"
    - review.spec.ts FAILURE_REASONS and EXPANDED of test_playwright_contract.py name render_timeout
    - the too_large card text stays unchanged (owner)
  </behavior>
  <action>
  Texts (02-TEXTS.md style: title without period, one remedy sentence, German infinitive, French
  vous imperative; close to the owner wording "Dokument zu aufwendig für die Umwandlung, bitte als
  PDF hochladen"): title EN "The document is too complex to convert", DE "Das Dokument ist zu
  aufwendig für die Umwandlung", FR "Le document est trop complexe pour la conversion"; sentence
  EN "Upload it as PDF and analyse that.", DE "Als PDF hochladen und diese analysieren.", FR
  "Téléversez-le en PDF et analysez celui-ci.". de_DE identical to de. No dashes, real umlauts, no
  French punctuation that needs U+00A0.

  RED. test_trilingual.py: test_the_render_timeout_card_is_in_every_language asserting the vue
  holds "case 'render_timeout':" followed within the case by both English keys, and each php
  catalogue maps them to the texts above (literal strings in the test); plus an assertion that
  the too_large sentence is still "It exceeds a safety limit. Split it into smaller files or
  reduce the images." in en. test_playwright_contract.py: add "render_timeout" to
  EXPANDED["review.spec.ts"]. Run: the new checks fail, older pass. Commit the two files, message
  "test(quick-261128-st4): render_timeout card in DE, EN and FR (RED)".

  GREEN. ReviewPlaceholder.vue: case 'render_timeout' directly after case 'render_failed'. Both
  keys into all eight catalogue files in the position and format of their neighbours (.js pairs
  mirror .json). review.spec.ts: append 'render_timeout' to FAILURE_REASONS. 02-TEXTS.md: rows
  render_timeout T and A in Gruppe 1 after the too_large rows, plus one German sentence that the
  pixel pre-check uses too_large and its existing text (owner 28.11.2026). Gates (verify). Commit,
  message "feat(quick-261128-st4): render_timeout card in DE, EN and FR".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_trilingual.py tests/test_public_texts.py tests/test_settings.py tests/test_playwright_contract.py -q 2>&1 | tail -3 && cd ../php && npm run typecheck && npm run build && cd ../ci/playwright && npx tsc --noEmit -p tsconfig.json</automated>
  </verify>
  <done>Two commits; the card exists in three languages and four codes; typecheck and build green; the Playwright grid names the new state (screenshots in CI).</done>
</task>

<task type="auto" tdd="true">
  <name>Task 5: soffice address space 2304 MiB, cap script, container tests (RED, then GREEN)</name>
  <files>backend/tests/test_jail_profiles.py, backend/tests/test_ci_soffice_cap.py, backend/tests/test_container_corpus.py, backend/tests/test_container_soffice_diag.py, backend/tests/probes/as_cap.py, backend/src/pii_redaction_backend/sandbox/profiles.py, ci/soffice_cap.py, .github/workflows/sandbox.yml, .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-24-PLAN.md</files>
  <behavior>
    - PROFILES["soffice"].address_space == 2304 * MIB, a multiple of 256 MiB, at least 1.5 x 1432624 KiB, below 1.5 x 4576892 KiB (the bomb excluded on purpose); the comment block holds "VmPeak", "1432624", "46167327129", "46177278034", "2026-11-28"; only detect runs without an address space limit
    - soffice_cap: a merged measurement with 1800107 odt/docx refused by the pre-check (soffice_ende None, ergebnis failed, grund too_large) and BuFI odt arm64 1432624 kB prints cap_mib=2304, exit 0, no SOFFICE-CAP-INCOMPLETE, comment line "1800107_pdf.odt: no soffice (too_large) | no soffice (too_large)"
  </behavior>
  <action>
  RED. test_jail_profiles.py: replace test_only_torch_and_libreoffice_run_without_an_address_space_limit
  by test_only_torch_runs_without_an_address_space_limit plus
  test_the_soffice_cap_is_the_measured_value_without_the_pixel_bomb (behavior block; the comment
  check reads profiles.py as text). test_ci_soffice_cap.py: the regression test, built like the
  existing merged fixtures (expected green already: it pins planner decision 10, say so in the
  commit body). Run: the profile tests fail. Commit the two files, message
  "test(quick-261128-st4): soffice address space 2304 MiB without the pixel bomb (RED)".

  GREEN. profiles.py: soffice address_space=2304 * MIB, the comment replacing "no address space
  limit until plan 02-24 has measured it": RLIMIT_AS (D-02-13), owner 2026-11-28, quick
  261128-st4, the security boundary against decode bombs: 1.5 x VmPeak 1432624 kB of
  BMBF_BuFI-2024_Hauptband_pdf.odt (arm64, run 46167327129), the highest outside the pixel bomb,
  rounded up to a multiple of 256 MiB = 2304 MiB; 1800107_pdf.odt (VmPeak 4576892 kB, 945,375,721
  pixels, run 46177278034) excluded because the pixel pre-check (intake/imagecheck.py) refuses it
  before soffice; tiny ODT 870400 kB; an abort under the cap is render_failed.
  ci/soffice_cap.py docstring: one sentence per planner decision 10. tests/probes/as_cap.py
  docstring: the soffice profile now has a cap; the probe can only lower it (a higher value fails
  with EPERM). test_container_corpus.py: docstring lines 18 to 19 and 21 to 27 updated;
  CONTROL_CAP = PROFILES["soffice"].address_space (import PROFILES, assert not None); the sampler
  assertion becomes as_limit == str(PROFILES["soffice"].address_space); after the loop assert for
  1800107_pdf.odt and 1800107_pdf.docx: ergebnis failed, grund too_large, soffice_ende None; for
  both BuFI derived files soffice_ende is not None; the capped run keeps reason render_failed
  (planner decision 8). test_container_soffice_diag.py rewritten per planner decision 11
  (docstring with the decision and why the unjailed and 900 s runs are gone; JOB_BASE 990_700;
  imports from tests.test_container_corpus of Sampler, WatchedConvert, leftovers, DASH,
  load_real_corpus only; no amd64 skip, no DIAG_WALL_S): one async test,
  test_the_pixel_bomb_is_refused_and_the_cpu_bound_docx_ends_render_timeout: the 1800107_pdf.odt
  and .docx originals (failed, too_large, convert never called, zero samples), the tiny ODT
  (review, soffice pdf, as_limit the product cap), the tiny DOCX (failed, render_timeout, soffice
  end not pdf, soffice ms between 100,000 and 140,000, about 120 s wall at the product wall or the
  CPU limit); one line per run SOFFICE-GATE-RUN doc= variant= result= reason= soffice=
  soffice_ms= vmpeak_kb= as_limit=, printed outside the capture like _say; leftovers empty after
  each run, settled_zombies() empty at the end (line JAIL-ZOMBIES after=gate n=<n>). sandbox.yml:
  only the comment of the inventory step changes (the tiny copies feed the render_timeout gate on
  both arches); no step, mount, env or if: changes. 02-24-PLAN.md: after the Nachtrag a section
  "## Owner-Entscheid 28.11.2026 (Quick 261128-st4)" in German with real umlauts and no dashes:
  cap 2304 MiB from BuFI odt 1.432.624 kB (Lauf 46167327129); the pixel bomb 1800107_pdf.odt
  (4.576.892 kB, Lauf 46177278034) is excluded because the pixel pre-check refuses it, which
  deviates from "höchste VmPeak über den Testsatz" in step 4; RLIMIT_AS is the security boundary,
  the pre-check the first line; the acceptance of Task 3 stays (test_jail_profiles green, grep
  VmPeak in profiles.py at least 1, sandbox.yml green on both arches after the owner's push).
  Gates until green; container files collect and skip locally. Commit, message
  "feat(quick-261128-st4): soffice address space 2304 MiB behind the pixel pre-check".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_jail_profiles.py tests/test_jail.py tests/test_ci_soffice_cap.py tests/test_ci_soffice_diag.py tests/test_workflows.py tests/test_container_corpus.py tests/test_container_soffice_diag.py tests/test_container_corpus_helpers.py -q -rs 2>&1 | tail -4 && test "$(grep -c VmPeak src/pii_redaction_backend/sandbox/profiles.py)" -ge 1 && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture</automated>
  </verify>
  <done>Two commits; profile tests green; grep VmPeak at least 1; container tests collect and skip off the container; workflow rules green; the 02-24 note is in place.</done>
</task>

<task type="auto">
  <name>Task 6: Full gates, STATE and SUMMARY</name>
  <files>.planning/STATE.md, .planning/quick/261128-st4-pixel-vorpruefung-render-timeout-und-sof/SUMMARY.md, .planning/quick/261128-st4-pixel-vorpruefung-render-timeout-und-sof/PLAN.md</files>
  <action>
  From backend/: the full gate set of verify; full pytest at least 1661 passed plus the new
  tests, skips about 75 (report exact numbers). Docker only with at least 4 GiB RAM free and no
  other Docker work; otherwise CI is the container proof (say which). Umlaut and dash audit of
  every changed user-facing text (test_public_texts; also grep the diff for U+2013 and U+2014).
  .planning/STATE.md: append to the end of the "Quick Tasks Completed" table exactly
  | 261128-st4 | 2026-11-28 | pixel pre-check, render_timeout and soffice address space 2304 MiB | done, push pending |
  Write SUMMARY.md here (format of the 261128-qaa SUMMARY.md: frontmatter with key-files, commits
  red/green/docs, status): what changed and why (run facts), the security model, planner
  decisions 3, 5, 7, 8, 10, 11 in one line each, that EMF/WMF test records are hand built from
  the specs, gate results with counts, that PHPUnit and php -l run in CI only, push pending, how
  to read the next sandbox.yml run (SOFFICE-CORPUS: 1800107 too_large without soffice, BuFI with
  as_limit 2415919104; SOFFICE-GATE-RUN; SOFFICE-CAP cap_mib=2304). Commit PLAN.md, SUMMARY.md
  and STATE.md as "docs(quick-261128-st4): plan and summary", same rules. Never push, never
  touch .planning/debug/, never `python -` or `python -c`, test corpora never in the repo.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && git log -11 --format="%an <%ae> %s" && git status --short</automated>
  </verify>
  <done>Eleven commits (five RED, five feat, one docs) by street1983nk; all gates green; STATE row present; SUMMARY written; nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| user file to precheck child | a foreign DOCX/ODT, every member and header untrusted, parsed in the jail (precheck profile) |
| cleaned copy to soffice | LibreOffice decodes every image it finds, under the soffice profile limits |
| precheck answer to server | the server rechecks the closed word (T-02-15) |
| soffice child to runner | exit code, signal and CPU seconds decide the reason word |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261128-st4-01 | Denial of Service | soffice on a pixel bomb in a common carrier | mitigate | imagecheck sums header pixels before soffice, 400 M per package, 100 M per frame, frames of GIF (max of screen and descriptor), APNG, WebP and TIFF counted; refused with too_large |
| T-261128-st4-02 | Denial of Service | imagecheck parsers themselves | mitigate | runs after check_zip (sizes, count, ratio) in the precheck jail (60 s, 1 GiB), one member at a time capped at 64 MiB; walks bounded by data length, EMF/WMF walks end at EOF records and on the first broken record (Size 0 included), TIFF visited offsets and 4096 IFDs, gzip output capped by size and ratio, at most 4096 embedded hits per member, nesting at most 3; parsers return None instead of raising; the sum stops early |
| T-261128-st4-03 | Tampering | images hidden by name, path, compression or inline data | mitigate | sniffed by bytes in every member at any depth; binary signatures (fonts included) before any text check, so a font SVG table is not taken for an SVG member; gzip members measured as their content; SVG detected anywhere in a member incl. UTF-16; data URIs base64 and percent encoded; ODF office:binary-data; cleaned copy checked again in sanitize |
| T-261128-st4-04 | Denial of Service | decode bombs in any carrier, measured or not | mitigate | the security boundary is RLIMIT_AS 2304 MiB of soffice (sandbox/profiles.py): any bomb that slips through ends as render_failed with nothing left (negative cap test), never as a server outage; the pre-check is best effort on top, exact where cheap and common: EMF/WMF DIBs in the bitmap records incl. RLE4/RLE8, EMF+ bitmap headers, SVG data URIs, embedded PNG/JPEG/GIF signatures; BigTIFF and unparsed raster formats refused |
| T-261128-st4-05 | Denial of Service | residual carriers left to the cap | accept | named explicitly: DOS EPS binary preview, zlib compressed DIBs inside SVM, PICT, MET, TGA, PCX, bitmaps inside OLE embeddings, EMF+ continuation objects; no parser for them (rare, no cheap exact count); the cap ends them as render_failed |
| T-261128-st4-06 | Repudiation | wrong reason word | mitigate | render_timeout only for ChildTimeout, SIGXCPU, or SIGKILL with measured CPU at the limit; address space aborts stay render_failed (documented, negative cap test); unit table in test_runner |
| T-261128-st4-07 | Information Disclosure | verdicts and logs | mitigate | Rejected carries only the word; the new log key cpu_s is a scalar number in ALLOWED_EXTRA (logs.py, test_log_calls.py and test_logs.py gates); no name, size or pixel count leaves the child (T-02-33) |
| T-261128-st4-08 | Denial of Service | cap too low for real documents | mitigate | 2304 MiB is 1.6 x the highest measured real document outside the bomb on both arches; the corpus test asserts BuFI still reaches soffice under it; EMF never refused for being odd, only for counted pixels |
</threat_model>

<verification>
git log -11 --format="%an <%ae> %s" shows five test, five feat and one docs commit by street1983nk
<k.cherif@outlook.de>; grep -n "imagecheck.check_images(source)" backend/src/pii_redaction_backend/workers/precheck.py
finds one line; grep -n "address_space=2304 \* MIB" backend/src/pii_redaction_backend/sandbox/profiles.py
finds one line; grep -n '"cpu_s"' backend/src/pii_redaction_backend/logs.py backend/tests/test_log_calls.py
backend/tests/test_logs.py finds all three; grep -n "render_timeout" php/lib/Model/Reason.php php/src/ReviewPlaceholder.vue
php/l10n/fr.json backend/src/pii_redaction_backend/model.py finds each; git status shows only
.planning/debug/ untracked.
</verification>

<success_criteria>
Locally: all gates green, full pytest at least 1661 passed plus the new tests. Next CI run after
the owner's push: sandbox.yml green on amd64 and arm64; SOFFICE-CORPUS lines show 1800107_pdf.odt
and .docx failed/too_large without soffice, BuFI with soffice and as_limit 2415919104;
SOFFICE-GATE-RUN shows tiny ODT review and tiny DOCX render_timeout after about 120 s; SOFFICE-CAP
prints cap_mib=2304; php.yml (php -l, PHPUnit, build) green; the Playwright grid shows the
fehlgeschlagen-render_timeout card in three languages.
</success_criteria>

<output>
Create `.planning/quick/261128-st4-pixel-vorpruefung-render-timeout-und-sof/SUMMARY.md` when done
</output>
