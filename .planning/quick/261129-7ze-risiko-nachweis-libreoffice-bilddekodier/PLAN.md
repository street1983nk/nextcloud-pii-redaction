---
quick_id: 261129-7ze
phase: quick-261129-7ze
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - backend/tests/risk_images.py
  - backend/tests/test_risk_images.py
  - backend/tests/test_container_soffice_risk.py
  - .planning/STATE.md
  - .planning/quick/261129-7ze-risiko-nachweis-libreoffice-bilddekodier/PLAN.md
  - .planning/quick/261129-7ze-risiko-nachweis-libreoffice-bilddekodier/SUMMARY.md
autonomous: true
requirements: [QUICK-261129-7ze]
date: 2026-11-29
must_haves:
  truths:
    - "Measurement only: git diff of backend/src, ci/, .github/ and scripts/ is empty after this quick; profiles.py, soffice.py, imagecheck.py stay byte-identical"
    - "Every case of the case table runs through soffice.convert (the jailed product soffice step the runner calls in _soffice, product cap 2304 MiB, RLIMIT_CPU unchanged) with only precheck and sanitize left out, and prints exactly one SOFFICE-RISK line with case, fmt, ours, decoded, vmhwm_kb, vmpeak_kb, base_vmhwm_kb, threshold_kb, samples, soffice end and ms"
    - "ours is imagecheck.member_pixels of the very member bytes in the DOCX (a pixel count or the Rejected word), so each line pairs our count with what LibreOffice did"
    - "decoded=yes means vmhwm_kb - base_vmhwm_kb >= threshold_kb = 0.5 x width x height x bytes_per_pixel / 1024 against the tiny baseline of the same format (bytes_per_pixel 3 for RGB, 1 for GIF)"
    - "The LibreOffice package version of the container is logged once (SOFFICE-RISK-VERSION)"
    - "Asserted is only the measurement: soffice.bin sampled in every run, every baseline ended with a PDF, every positive control decoded=yes, no leftover profile or socket per run, no zombie at the end, the case budget not exceeded; nothing about the crafted cases or ours is asserted"
    - "amd64 only (pytest.skip with a reason elsewhere); locally the module is collected and skipped"
    - "All test images are made in code (Pillow for ordinary images, hand built bytes named as such in risk_images.py); no binary file enters the repo"
  artifacts:
    - path: "backend/tests/risk_images.py"
      provides: "DOCX/ODT with one referenced image, Pillow images, crafted variants, the CASES table"
      contains: "CASES: Final"
    - path: "backend/tests/test_risk_images.py"
      provides: "local checks of the builders with independent readers (python-docx, odfpy, Pillow), small sizes"
      contains: "def test_the_docx_references_its_one_image"
    - path: "backend/tests/test_container_soffice_risk.py"
      provides: "the measurement runs, SOFFICE-RISK lines, amd64 only"
      contains: "RISK_SIDE: Final = 8000"
  key_links:
    - from: "tests/test_container_soffice_risk.py"
      to: "workers/soffice.convert"
      via: "WatchedConvert from tests.test_container_corpus, timeout_s=RISK_WALL_S"
      pattern: "from tests.test_container_corpus import"
    - from: "tests/test_container_soffice_risk.py"
      to: "intake/imagecheck.member_pixels"
      via: "ours of the same member bytes"
      pattern: "imagecheck.member_pixels"
    - from: "tests/test_container_soffice_risk.py"
      to: "tests/risk_images.CASES"
      via: "one run per case"
      pattern: "risk_images.CASES"
---

# Plan

Owner rule 29.11.2026: "Risiko immer nachgehen". The image check (imagecheck.py after 261129-74c
and after the fix task of its second review, REVIEW.md commit e261afa) rests on assumptions about
libjpeg, libtiff and the LibreOffice importers (jpegc, dibtools, PNG and GIF readers) that came
from source knowledge and partly from a local LibreOffice 26.2.4.2 on Windows. This quick measures
them against the LibreOffice of the test image, through the jailed product soffice step, one log
line per crafted image. Measurement only: no product change; refutations become follow-up quicks
with the code changes named below.

## Planner decisions

1. **Bypass: call soffice.convert directly.** The runner calls `self._convert(clean, folder /
   "pdf", str(job_id))` in `_soffice` after precheck and sanitize; both children run
   `imagecheck.check_images` in their own jailed process (sanitize.py:164), so neither can be
   switched off from the test. `soffice.convert(src, outdir, job_id, timeout_s)` is the same step:
   jail profile "soffice", RLIMIT_AS 2304 MiB, RLIMIT_CPU 125 s, fresh hardened profile, process
   group reaped. The crafted DOCX contains nothing sanitize would change (no macros, no external
   links), so the copy soffice opens equals what sanitize would have written. WatchedConvert of
   test_container_corpus.py wraps it (end word, pages).
2. **Size 8000 x 8000 (64 Mpx), not 12000 x 12000.** 64 Mpx is under MAX_IMAGE_PIXELS 100 M, so
   ours is a number for every readable case (at 144 Mpx every line would say too_large and hide
   the count). RGB decoded 192 MB (3 B/px) or 256 MB (4 B/px) against a baseline VmHWM of about
   0.3 to 0.4 GB, clearly measurable. The APNG cases with 3 frames stay at about 0.6 to 0.8 GB of
   frames, under the cap with room for the PDF export copy. Real pixel data everywhere (solid
   colours, deflate in the ZIP keeps the DOCX small): header-only images would let a decoder fail
   on missing data after allocating untouched memory, which VmHWM does not show.
3. **Threshold.** Per format one baseline DOCX with a 16 x 16 Pillow image of that format.
   threshold_kb = 0.5 x w x h x B / 1024 with B = 3 for PNG, APNG, JPEG, BMP, TIFF (all built RGB
   24 bit) and B = 1 for GIF (palette), w x h the largest frame the case declares or carries
   (8000 x 8000: 93,750 KiB RGB, 31,250 KiB GIF). decoded = yes when vmhwm_kb - base_vmhwm_kb >=
   threshold_kb. For the multi-frame cases (APNG, GIF) the line also carries frames_est =
   round((vmhwm_kb - base_vmhwm_kb) / control_delta_kb), control_delta_kb the delta of the
   ordinary control of that format. VmPeak is logged beside it (the cap is on address space).
4. **amd64 only.** Decoding is arch independent (same Debian source package, same importer code;
   SIMD in libjpeg-turbo changes speed, not the warning count). Budget: 44 runs, undecoded ones
   about 4 s, decoded ones about 8 to 20 s with the PDF export, image building about 1 min:
   realistic about 8 to 12 min on top of the amd64 job (about 40 min); per run the wall is
   RISK_WALL_S = 60 s (passed as timeout_s; RLIMIT_CPU of the profile is unchanged), worst case
   44 min, still under timeout-minutes 120. A case budget RISK_BUDGET_S = 1500 s stops further
   cases (SOFFICE-RISK-SKIP lines) and fails the test as an incomplete measurement. On arm64
   (job 35 to 56 min, soffice 1.5 to 3 times slower) the worst case would not fit.
5. **No workflow change.** The test needs no corpus: the existing "Run the container tests" step
   collects every container module under /app/tests. Job ids 990_800 + index (990_200, 990_210,
   990_300, 990_390/391, 990_400, 990_600, 990_700 are taken).
6. **DOCX for every case, ODT once.** Both containers hand the image to the same vcl GraphicFilter;
   one ODT baseline and one ODT PNG control show that the ODT path decodes the same.
7. **Gegenprobe:** the builders are checked locally with independent readers (python-docx and
   odfpy for the packages, Pillow for the image bytes), never with imagecheck; ours is only
   logged, never asserted (imagecheck has its own tests).

## Interfaces (current state, executor greps before use)

- tests/test_container_corpus.py: `Sampler` (context manager; vmpeak_kb, vmhwm_kb, samples,
  as_limits; samples soffice.bin of this uid every 50 ms), `WatchedConvert` (async
  `__call__(src, outdir, job_id, *args)`, forwards *args to soffice.convert; fields end, pages,
  tail), `soffice_end(exc)`, `leftovers(job_id: int) -> list[str]`, `DASH`. Import only these
  names, never a test function.
- workers/soffice.py: `convert(src, outdir, job_id: str, timeout_s=DEFAULT_TIMEOUT_S) -> Path`.
- intake/imagecheck.py: `member_pixels(data: bytes) -> int`, raises `Rejected` (intake/verdict.py,
  attribute `verdict`).
- sandbox/reaper.py `become_subreaper()`; tests/test_jail_container.py `settled_zombies()`;
  sandbox/profiles.py `PROFILES["soffice"].address_space`.
- tests/intake_builders.py (reuse, do not change): `PNG_SIGNATURE`, `_png_chunk` is private (copy
  the four lines into risk_images.py as `png_chunk`), `JPEG_EMPTY_COM` (FF FE 00 02).
- Pillow 13.0.0 is in the venv (via pikepdf); python-docx and odfpy are dev/runtime readers.

## Case table (CASES in risk_images.py)

Each case: name, fmt (png, jpeg, bmp, tiff, gif), role (baseline, control, case), width and height
of the largest frame for the threshold, bytes per pixel, a builder `make(side) -> bytes`, and the
prediction (ours after the REVIEW.md fix, LibreOffice). "Confirms" and "refuted" read the line.

| Case | Bytes | Pins | ours (predicted) | LO predicted | Refuted when | Code change if refuted |
|------|-------|------|------------------|--------------|--------------|------------------------|
| base_{png,jpeg,bmp,tiff,gif}, base_odt_png | Pillow 16x16 | baseline | 256 | no | soffice not pdf (measurement broken, asserted) | none |
| ctl_{png,jpeg,bmp,tiff,gif}, ctl_odt_png | Pillow 8000x8000 RGB (GIF: mode P) | positive control | 64,000,000 | yes | decoded=no (asserted: measurement cannot see decoding) | none, fix the measurement |
| tiff_dup_small_first | hand built uncompressed RGB TIFF, 256/257 = 16 first, then 8000 each, strip of 8000x8000 | H-1 | damaged | no (libtiff keeps the first) | yes | none for safety (damaged refuses either way); correct the docstring "libtiff keeps the first" |
| tiff_dup_large_first | same, 8000 first, then 16 | H-1 | damaged | yes | no | as above |
| jpeg_junk_{1,10,999,1000,1001,5000} | Pillow JPEG, after APP0 runs x (00 + empty COM); runs 1 is the single stray byte | H-2, JPEG_MAX_SKIPS | 64 M for 1 to 1000, 0 for 1001 and 5000 | yes up to 1000, no from 1001 | decoded=yes at 1001 or 5000 (ours 0 undercounts), or no at 999/1000 | LO limit higher: raise JPEG_MAX_SKIPS to the measured bound; LO never gives up: over the limit is too_large, not 0 |
| jpeg_sof_bad_length | Pillow JPEG, a SOF0 with Nf 1 and length 12 inserted after APP0 before the real SOF0 | SOF validity | 0 | no (get_sof JERR_BAD_LENGTH ends the import) | yes | walk on past an invalid SOF and count the next valid one |
| jpeg_sof_nf0 | same with Nf 0, length 8 | SOF validity | 0 | no | yes | as above |
| jpeg_com_len0 | FF D8 FF FE 00 00 + Pillow JPEG from offset 2 | REVIEW HIGH-1 | 64 M | yes | ours 0 (fix missing) or LO no (fix overcounts, safe) | ours 0: the HIGH-1 fix did not land, reopen it |
| jpeg_app1_len1 | FF D8 FF E1 00 01 + Pillow JPEG from offset 2 | REVIEW HIGH-1 | 64 M | yes | as above | as above |
| jpeg_dqt_len0 | FF D8 FF DB 00 00 + Pillow JPEG from offset 2 | HIGH-1 control | 0 | no | decoded=yes | extend the short-length skip to every marker LO skips |
| bmp_dib_{12,16,20,40,64,108,124,128,200} | hand built 24 bit BMP, DIB size field n, header zero padded to n (12: u16 core), bfOffBits 14 + n, 8000x8000x3 zero bytes | M-1, REVIEW HIGH-2 | 64 M each | yes | decoded=no for a size we count (overcount, safe; note) or ours 0 where yes | ours 0 at 128/200: the HIGH-2 fix did not land; a size LO refuses: tighten the range |
| bmp_dib_14 | DIB size 14 | plausibility | 0 | no | yes | accept size 14 |
| bmp_planes_{0,7} | dib 40, planes 0 or 7 | plausibility | 0 | no | yes | drop the planes rule and re-run the 2000 seed font probe of 74c |
| bmp_bits_3 | dib 40, bit count 3 | plausibility | 0 | no | yes | add the bit count LO accepts |
| bmp_ba_small_first | "BA" array: header (next = offset of the second header), BM 16x16, second "BA" header (next 0), BM 8000x8000 | M-1 BA | 256 | no (first bitmap only) | yes | walk the BA chain and take the largest |
| apng_default | Pillow APNG, 3 RGB frames of different solid colours, default_image True (acTL 2, default outside) | M-2 | 192 M | yes, frames_est about 3 | frames_est 1 means LO keeps one frame: memory cannot show the count, judge by ms against ctl_png and say so | frames_est above ours / 64 M: count more frames |
| apng_no_default | same, default_image False (acTL 3, fcTL before IDAT) | M-2 | 192 M | yes, frames_est about 3 | as above | as above |
| apng_actl1 | apng_no_default with acTL num_frames patched to 1 (CRC fixed) | REVIEW LOW-2 | 192 M (max of acTL and fcTL) | yes, frames_est 1 to 3 | ours 64 M (fix missing) | reopen LOW-2 |
| gif_zero_after_large | Pillow GIF 8000x8000 (mode P), then a hand built 0x0 image descriptor with an empty data block before the trailer | L-1 | 64 M | yes | decoded=no (LO drops the GIF; overcount, safe; note) | none |
| gif_zero_then_large | hand built: screen 1x1, frame 1x1, frame 0x0, then two 8000x8000 frames spliced from Pillow GIFs (descriptor and LZW data), different palette index | REVIEW LOW-1 | 128 M + 1 | yes, frames_est 1 to 2, or no when LO clips to the 1x1 screen | ours 1 (fix missing) while decoded=yes | reopen LOW-1 |

The weak "count 0, left to the cap" claim is pinned by jpeg_junk_1001/5000, jpeg_sof_*,
jpeg_dqt_len0, bmp_dib_14, bmp_planes_*, bmp_bits_3: every decoded=yes there is an undercount
and becomes a follow-up fix; decoded=no confirms that LibreOffice gives up on the same input.

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Builders of the crafted images and packages, checked with independent readers</name>
  <files>backend/tests/risk_images.py, backend/tests/test_risk_images.py</files>
  <behavior>
    - docx_with_image(path, data, ext) gives a DOCX that python-docx opens with exactly one inline shape whose image part holds data byte-identical; odt_with_image(path, data, ext) gives an ODT whose content.xml (odfpy) has one draw:image with href Pictures/i.<ext> and that member holds data byte-identical; mimetype first and stored
    - Every control and baseline builder at side 64 decodes with Pillow to the declared size and mode RGB (GIF mode P)
    - tiff_dup without its first two size entries (the builder takes an order flag and a dedup flag for this check) decodes with Pillow at 64x64; with both entries the IFD holds 256 and 257 twice
    - jpeg_junk(runs=10) and jpeg_com_len0, jpeg_app1_len1 at side 64 decode with Pillow (libjpeg warns only); jpeg_dqt_len0 raises in Pillow
    - bmp_dib(n) for n in 12, 40, 64, 108, 124 at side 64 decodes with Pillow at 64x64; every bmp_dib(n) has bfOffBits 14 + n and the size field n at offset 14
    - bmp_ba_small_first holds two "BA" headers, the first next field points at the second
    - apng builders: Pillow reads n_frames 3 (default True: 2 frames plus default per Pillow semantics, asserted as Pillow reports it), apng_actl1 has an acTL with num_frames 1 and a valid CRC (zlib.crc32 over type and data)
    - gif_zero_then_large at side 64: Pillow opens it; the byte layout has screen 1x1, a 1x1 descriptor, a 0x0 descriptor and two 64x64 descriptors in that order
    - CASES: names unique, roles only baseline/control/case, one baseline and one control per format plus base_odt_png and ctl_odt_png, 44 entries
  </behavior>
  <action>
  New backend/tests/risk_images.py, module docstring in English: quick 261129-7ze, owner rule
  29.11.2026, never committed as images, Pillow for ordinary images, everything else hand built
  from the specifications (TIFF 6.0, ITU T.81, BMP/DIB, APNG 1.0, GIF89a) and named as such, no
  tests here. No em or en dashes.

  Packages: docx_with_image(path, data, ext) writes with zipfile (ZIP_DEFLATED) the members
  [Content_Types].xml (Defaults rels, xml and the image extension with its MIME type: png
  image/png, jpeg image/jpeg, bmp image/bmp, tif image/tiff, gif image/gif; Override
  /word/document.xml of the wordprocessingml main content type), _rels/.rels (officeDocument to
  word/document.xml), word/_rels/document.xml.rels (rId1 of type image to media/i.<ext>),
  word/media/i.<ext> = data, word/document.xml with one w:p holding w:r/w:drawing/wp:inline
  (wp:extent cx and cy 1800000 EMU, wp:docPr id 1, a:graphic with graphicData uri of the picture
  namespace, pic:pic with pic:nvPicPr, pic:blipFill a:blip r:embed rId1 and a:stretch, pic:spPr
  with a:xfrm ext 1800000 x 1800000 and a:prstGeom rect). Use the real namespace URIs of
  WordprocessingML, DrawingML wordprocessingDrawing, main and picture, and officeDocument
  relationships. odt_with_image(path, data, ext): mimetype first ZIP_STORED, content.xml with
  office:document-content / office:body / office:text / text:p / draw:frame (svg:width and
  svg:height 5cm, text:anchor-type as-char) / draw:image xlink:href Pictures/i.<ext>
  (xlink:type simple, xlink:show embed, xlink:actuate onLoad), META-INF/manifest.xml with entries
  for /, content.xml and the picture.

  Images (side = edge length, solid colours, RGB unless named): pillow(fmt, side, colour) via
  Image.new and save to BytesIO (PNG, JPEG quality 85, BMP, TIFF uncompressed, GIF from mode P
  with a fixed palette index); tiff_dup(side, small_first, dedup=False): hand built little endian
  TIFF, uncompressed 8 bit RGB, entries 256, 256, 257, 257 (16 then side when small_first, else
  side then 16; dedup drops the two 16 entries), 258 (count 3, offset to 8,8,8), 259=1, 262=2,
  273 strip offset, 277=3, 278=side, 279=side*side*3, strip of zeros; jpeg_junk(side, runs)
  inserts runs x (b"\x00" + JPEG_EMPTY_COM) right after the APP0 segment of a Pillow JPEG
  (locate APP0 by FF E0 at offset 2 and its length); jpeg_sof_bad(side, kind) inserts after APP0
  a SOF0 of side x side with Nf 1 and length 12 (kind "length") or Nf 0 and length 8 (kind
  "nf0"); jpeg_short(side, marker, length) = FF D8 + FF marker + length as u16 + the Pillow JPEG
  from offset 2 (com_len0: FE 0, app1_len1: E1 1, dqt_len0: DB 0); bmp_dib(side, size, planes=1,
  bits=24): "BM", file header with bfOffBits 14 + size, DIB with size field, width, height,
  planes, bits (size 12: u16 core layout; else i32 layout zero padded to size), then side*side*3
  zero bytes (row 24000 bytes at 8000, divisible by 4; at other sides pad rows to 4);
  bmp_ba_small_first(side): two OS/2 array headers ("BA", u32 size, u32 next, u16 0, u16 0)
  chained, BM 16x16 then BM side x side; apng(side, default_image, actl=None): Pillow save_all
  of three RGB frames with different colours (so Pillow writes three full frames), actl patches
  the acTL num_frames and rewrites its CRC; gif_zero_after_large(side): Pillow GIF with a 0x0
  descriptor (2C, position 0, size 0x0, no table, LZW size 2, empty block 00) inserted before the
  trailer; gif_zero_then_large(side): GIF89a header with screen 1x1 and a global table, a 1x1
  frame, the 0x0 descriptor, then the descriptor plus LZW data of two Pillow GIFs of side x side
  (cut from the first 2C to before the trailer, each from its own mode P image with a different
  index and the same palette), trailer.

  CASES: Final tuple of a frozen slots dataclass Case(name, fmt, role, width, height, bpp,
  container "docx" or "odt", make: Callable[[int], bytes]); width and height are callables of
  side or ints for the 16x16 baselines, exactly the rows of the case table of the plan (44). The
  module never imports imagecheck.

  New backend/tests/test_risk_images.py with the behavior above at side 64 (tmp_path, no
  imagecheck import, no `python -` or `python -c`). Write the tests first, run them red (module
  missing), then the module, then green. Commit both files with git -c user.name=street1983nk -c
  user.email=k.cherif@outlook.de commit, message "test(quick-261129-7ze): builders of the crafted
  images for the LibreOffice risk proof". No closes/fixes #N, no Claude-Session line, no
  Co-Authored-By. Stage only these files, never touch .planning/debug/.

  Before Task 1 starts: `git log --oneline -15` must show the fix commit(s) of the second 74c
  review (after e261afa, touching imagecheck.py for HIGH-1/HIGH-2); if absent, stop and report to
  the orchestrator (the predicted ours column assumes the fixed code).
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_risk_images.py -q 2>&1 | tail -3 && uv run ruff check tests/risk_images.py tests/test_risk_images.py && uv run ruff format --check tests/risk_images.py tests/test_risk_images.py</automated>
  </verify>
  <done>Builders and CASES exist, every behavior test green with independent readers, one test commit by street1983nk.</done>
</task>

<task type="auto">
  <name>Task 2: Container measurement through the jailed soffice step, amd64 only</name>
  <files>backend/tests/test_container_soffice_risk.py</files>
  <action>
  New backend/tests/test_container_soffice_risk.py, pytestmark container and linux, module
  docstring in English: owner rule 29.11.2026, decisions 1 to 4 of this plan in short, the line
  format, that the precheck and sanitize are left out on purpose and the product files are
  unchanged. Constants: RISK_SIDE: Final = 8000, RISK_WALL_S: Final = 60.0, RISK_BUDGET_S:
  Final = 1500.0, JOB_BASE: Final = 990_800, AMD64: Final = frozenset({"x86_64", "amd64"}),
  LO_PACKAGE: Final = "libreoffice-core-nogui". Imports: Sampler, WatchedConvert, leftovers, DASH
  from tests.test_container_corpus; risk_images; imagecheck; Rejected; become_subreaper;
  settled_zombies; PROFILES.

  One async test, test_libreoffice_decodes_the_crafted_images_as_the_image_check_assumes:
  pytest.skip("risk proof on amd64 only: job budget, quick 261129-7ze") when platform.machine()
  .lower() not in AMD64; assert become_subreaper(). Version once: subprocess.run(["dpkg-query",
  "-W", "-f", "${Version}", LO_PACKAGE], capture_output, text, check False, timeout 10), line
  SOFFICE-RISK-VERSION package=<name> version=<stdout or DASH>. Order: all baselines first (their
  vmhwm per fmt and container), then the controls (their delta per fmt), then the cases. Per case
  with index i: data = case.make(RISK_SIDE) (16 for baselines), ours = str(imagecheck
  .member_pixels(data)) or the Rejected verdict word; write the package with the case container
  into tmp_path / f"{case.name}.{container}", drop data; then with Sampler(): start =
  time.monotonic(); await WatchedConvert()(src, tmp_path / f"out-{i}", str(JOB_BASE + i),
  RISK_WALL_S) inside try/except BaseException that is not KeyboardInterrupt (the end word is in
  watched.end; never re-raise ChildTimeout, ChildFailed, ConversionFailed); ms. Remove the
  package and the output folder after the run. Compute threshold_kb and decoded per decision 3
  (baselines print decoded=no and threshold_kb=-), frames_est for fmt png with "apng" in the
  name and for gif cases with more than one frame, and print (capsys.disabled, flush) right after
  each run:
  SOFFICE-RISK case=<name> fmt=<fmt> container=<docx|odt> role=<role> ours=<n|word> decoded=<yes|no|->
  vmhwm_kb= vmpeak_kb= base_vmhwm_kb= threshold_kb= frames_est=<n|-> samples= as_limit= soffice=<end|->
  pages=<n|-> ms=, plus SOFFICE-RISK-TAIL case= tail=<first 600 chars, newlines as " | "> when
  watched.tail is set. Collect leftovers(JOB_BASE + i) per run. When the elapsed time of the
  cases passes RISK_BUDGET_S, print SOFFICE-RISK-SKIP case=<name> reason=budget for every case
  left and stop. At the end JAIL-ZOMBIES after=risk n=<n>.

  Asserts (measurement only, with the joined lines as message): no SOFFICE-RISK-SKIP; every run
  samples > 0 and vmpeak_kb > 0; as_limit equals str(PROFILES["soffice"].address_space) where
  sampled; every baseline soffice == "pdf"; every control (role control, both containers)
  decoded == "yes"; no leftovers; settled_zombies() empty. Never assert ours, decoded or the end
  of a crafted case.

  Locally (Windows) the module collects and skips. Docker locally only with at least 4 GiB free
  RAM and no other Docker work (optional; CI is the measurement), never parallel. Commit the
  file, same author and rules, message "ci(quick-261129-7ze): container risk proof of the
  LibreOffice image decoding against the image check, amd64 only".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_container_soffice_risk.py -q -rs 2>&1 | tail -3 && uv run pytest --collect-only -q tests/test_container_soffice_risk.py 2>&1 | grep -c "test_libreoffice_decodes_the_crafted_images_as_the_image_check_assumes" && uv run ruff check tests/test_container_soffice_risk.py && uv run ruff format --check tests/test_container_soffice_risk.py</automated>
  </verify>
  <done>Container module collected (1) and skipped locally; one ci commit; no file below backend/src, ci/ or .github/ touched.</done>
</task>

<task type="auto">
  <name>Task 3: Full gates, STATE row, SUMMARY and docs commit</name>
  <files>.planning/STATE.md, .planning/quick/261129-7ze-risiko-nachweis-libreoffice-bilddekodier/SUMMARY.md, .planning/quick/261129-7ze-risiko-nachweis-libreoffice-bilddekodier/PLAN.md</files>
  <action>
  From backend/: ruff check and ruff format --check on . ../scripts ../ci, PYRIGHT_PYTHON_FORCE_VERSION=latest
  uv run pyright, uv run vulture, full pytest. Expected: passed = the count after the REVIEW.md
  fix task (baseline 1825 before it, plus its new tests) plus the new unit tests of Task 1;
  skipped = the previous skip count plus 1 (the container module). Fix until green (test files
  of this quick only).

  .planning/STATE.md: append to the end of the "Quick Tasks Completed" table the row
  | 261129-7ze | 2026-11-29 | risk proof: LibreOffice image decoding against the image check, in the container | done, push pending |
  Write SUMMARY.md (frontmatter like 261129-74c: quick_id, key-files, commits, status "done,
  push pending"): what was added and why, decisions 1 to 7, the case table with the predictions
  and the code change per refutation (copied from this plan), how to read the next CI log (per
  line: decoded against the prediction; frames_est for APNG/GIF; the version line against the
  reviewer's 26.2.4.2), the measurement risks (below), gate results with pytest counts, commit
  hashes, push pending. Commit PLAN.md, SUMMARY.md and STATE.md as "docs(quick-261129-7ze): plan,
  summary and state row", same rules. Never push, never touch .planning/debug/, never `python -`
  or `python -c`.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && grep -c "^| 261129-7ze " ../.planning/STATE.md && git diff --stat HEAD~3 -- src ../ci ../.github ../scripts | wc -l && git log -3 --format="%an <%ae> %s" && git status --short</automated>
  </verify>
  <done>Three commits (test, ci, docs) by street1983nk; all gates green; STATE row once; diff of src, ci, .github and scripts empty (wc 0); nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| crafted package to soffice | hostile by design, opened only by the jailed soffice step with the product cap |
| CI log | every printed line leaves the runner |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261129-7ze-01 | Denial of Service | crafted images in soffice | mitigate | jail profile soffice (RLIMIT_AS 2304 MiB, RLIMIT_CPU 125 s), wall RISK_WALL_S 60 s per run, process group reaped, RISK_BUDGET_S 1500 s for all cases, amd64 only; worst case under timeout-minutes 120 |
| T-261129-7ze-02 | Tampering | the product path | mitigate | no file below backend/src, ci/, .github/, scripts/ changes (diff gate in Task 3); precheck and sanitize are bypassed only inside the test module |
| T-261129-7ze-03 | Information Disclosure | log lines | accept | synthetic images only (solid colours, no document content); lines carry names and numbers |
| T-261129-7ze-04 | Repudiation / integrity of the measurement | container test | mitigate | positive controls per format must read decoded=yes, baselines must end with a PDF, samples > 0 per run, no leftovers, no zombies, no budget skip; builders checked with independent readers (Pillow, python-docx, odfpy), never with imagecheck |
| T-261129-7ze-05 | Elevation of Privilege | test-only bypass | accept | the direct soffice.convert call exists only in a container-marked test; the runner always runs precheck and sanitize first |
</threat_model>

<verification>
git log -3 --format="%an <%ae> %s" shows the test, ci and docs commits by street1983nk <k.cherif@outlook.de>, none with closes/fixes #N, Claude-Session or Co-Authored-By; git diff HEAD~3 -- backend/src ci .github scripts is empty; the container module is collected and skipped locally; git status shows only .planning/debug/ untracked.
</verification>

<success_criteria>
Next CI run (after the owner pushes): amd64 prints SOFFICE-RISK-VERSION once, 44 SOFFICE-RISK
lines and JAIL-ZOMBIES after=risk n=0, no SOFFICE-RISK-SKIP; arm64 shows the stated skip; both jobs
green under 120 min. Each crafted line confirms or refutes its row of the case table; every
refutation is named in SUMMARY.md with its follow-up code change.

Measurement risks (stated in SUMMARY.md): (1) LibreOffice may pass a JPEG through to the PDF
without decoding; then ctl_jpeg reads decoded=no and the test fails on purpose, since the JPEG rows
would be blind. (2) A decode that fails right after allocating, or a soffice.bin that ends within
one 50 ms sample of its peak, can read decoded=no; VmPeak, samples and ms in the same line show it.
(3) APNG/GIF frames may be decoded one at a time; frames_est then reads 1 and the frame question
is judged by ms against ctl_png, said so in the line interpretation. (4) LibreOffice may store GIF
or other images with another depth than assumed (B); the controls show the real delta, and
threshold_kb is half of the assumed size. (5) The container LibreOffice differs from the
reviewer's 26.2.4.2; the version line names it. (6) Run-to-run noise of VmHWM is small against
93,750 KiB, the GIF threshold of 31,250 KiB is the tightest.
</success_criteria>

<output>
Create `.planning/quick/261129-7ze-risiko-nachweis-libreoffice-bilddekodier/SUMMARY.md` when done
</output>
