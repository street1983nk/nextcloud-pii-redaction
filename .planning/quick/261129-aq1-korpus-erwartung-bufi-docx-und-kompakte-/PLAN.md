---
quick_id: 261129-aq1
phase: quick-261129-aq1
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - backend/tests/refusal.py
  - backend/tests/test_refusal.py
  - backend/tests/test_container_corpus.py
  - backend/tests/risk_images.py
  - backend/tests/test_risk_images.py
  - backend/tests/test_container_soffice_risk.py
  - .planning/STATE.md
  - .planning/quick/261129-aq1-korpus-erwartung-bufi-docx-und-kompakte-/PLAN.md
  - .planning/quick/261129-aq1-korpus-erwartung-bufi-docx-und-kompakte-/SUMMARY.md
autonomous: true
requirements: [QUICK-261129-aq1]
date: 2026-11-29
must_haves:
  truths:
    - "Measurement only: git diff a7a16e7 of backend/src, ci/, .github/ and scripts/ is empty after this quick"
    - "The refusal of BMBF_BuFI-2024_Hauptband_pdf.docx and 1913500_pdf.docx is explained with evidence: the check (zip, xml or image) and the limit that answered too_large, from a local LibreOffice conversion with the filter of ci/convert_corpus.py, with the local byte size set against the CI size (35,009,737 and 4,127,216); where the local conversion is impossible or differs, SUMMARY.md says the CI-side claim is unproven"
    - "test_container_corpus.py no longer expects the BuFI docx to reach soffice: BUFI_DERIVED holds only BMBF_BuFI-2024_Hauptband_pdf.odt, and a new constant pins both docx as failed/too_large with soffice None and no converting stage; the check name is asserted only when the local evidence reproduces the CI byte size, else it is logged only"
    - "Every docx/odt entry refused before converting prints one SOFFICE-CORPUS-REFUSAL line (doc, stages, check, verdict, limit), computed in the test process by tests/refusal.py, never in the product"
    - "Compact BMP cases (RLE8 body of about 528 KB for 8000 x 8000) separate file size from decoding: base_bmp_rle8, ctl_bmp_rle8, bmp_rle4_valid, bmp_rle8_planes_0, bmp_rle8_planes_7, bmp_rle8_bits_3, bmp_ba_rle8_large_second; bmp_stream_twin (192 MB body behind an unreadable DIB header) measures the stream read alone; ctl_tiff_deflate is the compact TIFF control; every compact member passes zipcheck.check_zip at side 8000"
    - "The risk test stays amd64 only, within RISK_BUDGET_S 1500 s, and asserts only the measurement (positive controls decoded=yes, including ctl_bmp_rle8 and ctl_tiff_deflate)"
    - "All gates green: ruff check/format on . ../scripts ../ci, pyright latest 0 errors, vulture, full pytest with passed = 1898 + the new local tests and skipped = 77"
  artifacts:
    - path: "backend/tests/refusal.py"
      provides: "first_refusal(path) naming the refusing pre-check piece and limit, test support only"
      contains: "def first_refusal"
    - path: "backend/tests/test_container_corpus.py"
      provides: "corrected corpus expectation and SOFFICE-CORPUS-REFUSAL lines"
      contains: "TOO_LARGE_DERIVED"
    - path: "backend/tests/risk_images.py"
      provides: "RLE8/RLE4 BMP builders, stream twin, deflate TIFF control, Case.family"
      contains: "def bmp_rle"
    - path: "backend/tests/test_risk_images.py"
      provides: "local checks of the compact builders with Pillow and zipcheck at side 8000"
      contains: "def test_the_compact_members_pass_the_zip_check"
  key_links:
    - from: "tests/test_container_corpus.py"
      to: "tests/refusal.first_refusal"
      via: "one call per refused docx/odt entry"
      pattern: "first_refusal\\("
    - from: "tests/test_container_soffice_risk.py"
      to: "risk_images.Case.key"
      via: "baseline lookup per family and container"
      pattern: "case\\.key"
---

# Plan

CI run 46230000839 (commit a7a16e7) is red on both arches only by tests/test_container_corpus.py:402
(`for name in BUFI_DERIVED: assert entries[name]["soffice_ende"] is not None`).
BMBF_BuFI-2024_Hauptband_pdf.docx (35,009,737 bytes) ends failed/too_large with soffice=- in the
pre-check, as it already did in run 46167327129 before quick st4, as does 1913500_pdf.docx
(4,127,216 bytes, 0 images, so the image check cannot be the reason for that one). The st4
expectation "BuFI odt and docx reach soffice" was wrong for the docx. The BuFI odt reaches soffice
(soffice=pdf) and then ends too_many_pages (451 pages); that stays as it is.

The risk proof of 7ze left five BMP lines ambiguous (bmp_dib_14, bmp_planes_0, bmp_planes_7,
bmp_bits_3, bmp_ba_small_first: decoded=yes with a VmHWM delta of about 148,000 to 150,700 KiB
while ours=0 or 256; the BMP control delta is about 524,700 KiB; LibreOffice in the container is
4:25.2.3-2+deb13u12). Measurement risk 7: the members are 192 MB uncompressed, so the delta may be
LibreOffice reading the stream into memory, not decoding. This quick makes compact members whose
body is far below the decoded size, plus a stream twin that has the size without a readable
header.

## Planner decisions

1. **Evidence before the test change (Task A).** The pre-check order for DOCX/ODT is
   workers/precheck.py `_check`: magic.detect, then `xmlcheck.check_parts(source,
   zipcheck.check_zip(source).names)`, then `imagecheck.check_images(source)`. too_large comes
   from: zipcheck.check_zip (entries over ZIP_MAX_ENTRIES 10,000; a member over
   ZIP_MAX_MEMBER_BYTES 64 MiB; all members over ZIP_MAX_TOTAL_BYTES 256 MiB; a member from
   ZIP_RATIO_MIN_BYTES 1 MiB on with ratio over ZIP_MAX_RATIO 100 and at most 1000; the ODF
   manifest over XML_MAX_PART_BYTES), xmlcheck._read_part (part over 64 MiB, normally caught by the
   zip member limit before), imagecheck.check_images (a frame over MAX_IMAGE_PIXELS 100 M, the
   package over MAX_PACKAGE_PIXELS 400 M, a spent walk, a raster type without a parser). Hypothesis
   (to be proven, not assumed): word/document.xml of the PDF import with absolutely placed frames
   is over 64 MiB or over ratio 100; for 1913500_pdf.docx the image check is ruled out by
   images=0 in SOFFICE-CORPUS-CONVERT.
2. **The check name is diagnostics in the test, never in the product.** tests/refusal.py calls the
   same three product functions in the order of `_check` inside the test process and names the
   limit from `ZipFile.infolist()` against intake/limits.py itself. The product verdict stays one
   word.
3. **RED-free assertion.** Pinned in CI only what the log of run 46230000839 already shows on both
   arches (failed, too_large, soffice None) plus "converting" not in the stages. The check and
   limit are asserted only when the local conversion reproduces the CI byte size within 1 KiB
   (CI itself varies by up to 18 bytes between arches); otherwise only logged.
4. **Compact BMP via RLE.** BI_RLE8 (biCompression 1, bit count 8, 256 palette entries) and
   BI_RLE4 (biCompression 2, bit count 4, 16 entries): every row of 8000 pixels as runs of at most
   255 (31 runs of 255 and one of 95, 2 bytes each) plus end of line 00 00, end of bitmap 00 01:
   about 528,000 bytes for 64 M pixels, every pixel written with a non-zero palette index (memory
   touched, not just allocated). 528 KB is under ZIP_RATIO_MIN_BYTES, so the product zipcheck lets
   the member through to check_images: a refutation on a compact case is a real undercount of the
   product. Height positive (bottom-up; RLE forbids top-down).
5. **bmp_dib_14 has no compact variant.** A 14 byte DIB header ends before biCompression (offset
   16 of the DIB), so it cannot declare RLE. bmp_stream_twin answers its question: the same 192 MB
   body behind a "BM" file header whose DIB size field is 0x7FFFFFF0 (no LibreOffice importer reads
   that; imagecheck gives 0). If its delta matches the about 150,000 KiB of the five ambiguous lines,
   that delta is the stream read and the five uncompressed cases did not decode.
6. **Baseline per family.** Case gets a field `family: str = ""` and a property
   `key -> tuple[str, str]` = (family or fmt, container). The RLE cases share family "bmp_rle" with
   their own baseline base_bmp_rle8 (16 x 16 RLE8); bmp_stream_twin and ctl_tiff_deflate use the
   ordinary bmp/tiff baselines. bpp 1 for the RLE family (threshold 31,250 KiB at 8000 x 8000,
   LibreOffice 25.2 vcl keeps palette bitmaps at 8 bit [ASSUMED]; the control delta shows the real
   value), bpp 3 for the stream twin and the TIFF control.
7. **Budget.** Nine new runs: compact ones about 1 to 3 s each, the stream twin about 1 s plus
   building 192 MB, the deflate TIFF about 3 s to build and 3 s to convert. The 7ze run took about
   75 s of soffice time for 44 runs; 53 runs stay far below RISK_BUDGET_S 1500 s. amd64 only as
   before. Job ids stay JOB_BASE 990_800 + index (up to 990_852; executor greps that no other test
   uses 990_8xx).

## Interfaces (current state, executor greps before use)

- tests/test_container_corpus.py: `BOMB_DERIVED` (line 86), `BUFI_DERIVED` (line 87),
  `corpus_entry(...)` returns keys format, herkunft, bytes, ergebnis, grund, soffice_ende,
  soffice_vmpeak_kb, soffice_vmhwm_kb, samples, as_limit, ms, seiten, seiten_herkunft, stufen
  (list of Stage values); `corpus_line`, `_say(capsys, lines)`, `DASH`; the assertion block at
  lines 395 to 402; module docstring lines 18 to 21 state "BuFI still does".
- model.Stage values: waiting, fetching, checking, converting, rendering, done.
- intake: `zipcheck.check_zip(path) -> ZipReport(entries, names)`, `xmlcheck.check_parts(path,
  names)`, `imagecheck.check_images(path)`, `imagecheck.member_pixels(data) -> int`, all raise
  `Rejected` (intake/verdict.py, attribute `verdict`); limits in intake/limits.py as listed in
  decision 1.
- ci/convert_corpus.py: `command(pdf, outdir, profile, export)` = soffice --headless --norestore
  --nolockcheck --nodefault --nologo -env:UserInstallation=file://<profile>
  --infilter=writer_pdf_import --convert-to "docx:MS Word 2007 XML" --outdir <out> <pdf>.
- ci/fetch_corpus.py: `python3 ci/fetch_corpus.py <outdir>` (stdlib only, fixed hashes, all ten
  files, manifest.json).
- tests/risk_images.py: `Case(name, fmt, role, width, height, bpp, container, make)` frozen slots,
  `size(side)`, `_bmp_file(side, size, planes, bits, base)`, `_dib`, `bmp_dib`,
  `bmp_ba_small_first`, `pillow(fmt, side, colour)`, `BASE_SIDE`, `EXTENSIONS`, `CASES` (44,
  baselines first, then controls, then cases).
- tests/test_container_soffice_risk.py: key `(case.fmt, case.container)` in two places
  (`base`, `control_delta`), `_threshold_kb(case)`, the control assertion "every control
  decoded yes".

## Case table (new rows of CASES)

| Case | Bytes | Pins | ours (predicted) | LO predicted | Refuted when | Code change if refuted (later quick) |
|------|-------|------|------------------|--------------|--------------|--------------------------------------|
| base_bmp_rle8 | RLE8 16 x 16, family bmp_rle | baseline | 256 | pdf, no decode | soffice not pdf (asserted) | none, fix the builder |
| ctl_bmp_rle8 | RLE8 8000 x 8000, about 528 KB | compact positive control | 64,000,000 | yes | decoded=no (asserted, the compact rows are blind) | none, fix the measurement (threshold or builder) |
| bmp_rle4_valid | RLE4 8000 x 8000, bit count 4 | RLE4 path | 64,000,000 | yes, delta about that of ctl_bmp_rle8 | decoded=no (LO drops RLE4 at this size; overcount, safe; note) | none |
| bmp_rle8_planes_0 | ctl_bmp_rle8 with planes 0 | planes rule | 0 | no | decoded=yes | count planes != 1 by width x height in imagecheck._bmp, re-run the 2000 seed font probe of 74c |
| bmp_rle8_planes_7 | planes 7 | planes rule | 0 | no | decoded=yes | as above |
| bmp_rle8_bits_3 | bit count 3, compression 1, 8 palette entries | bit count rule | 0 | no | decoded=yes | add the bit count LO accepts to DIB_BIT_COUNTS or count unknown bit counts by area; note: no here does not prove uncompressed bits 3 refused, bmp_stream_twin covers the uncompressed rows |
| bmp_ba_rle8_large_second | "BA" array: BM 16 x 16 24 bit, then "BA" (next 0) and BM 8000 x 8000 RLE8 | BA chain | 256 | no (first bitmap only) | decoded=yes | walk the BA chain in imagecheck._bmp and take the largest |
| bmp_stream_twin | "BM" header, DIB size 0x7FFFFFF0, then 192,000,000 zero bytes | measurement risk 7 | 0 | no decode; delta about 150,000 KiB, so decoded=yes by the formula | delta under 93,750 KiB: the 150 MB of the five ambiguous rows is not the stream read; then the compact rows decide and an uncompressed partial decode is investigated in a follow-up | none if confirmed: the five ambiguous rows read as not decoded |
| ctl_tiff_deflate | Pillow TIFF 8000 x 8000 RGB, compression tiff_deflate | compact TIFF control | 64,000,000 | yes, delta about ctl_tiff delta minus about 187,500 KiB | decoded=no (asserted) | none, fix the measurement |

Reading: the five ambiguous 7ze rows count as "not decoded" when bmp_stream_twin reads about
150,000 KiB and the matching compact RLE8 row reads decoded=no. A compact implausible BMP read
decoded=yes is an undercount of the product (the member passes zipcheck) and becomes a code
change in imagecheck in a later quick, never in this one.

<tasks>

<task type="auto" tdd="true">
  <name>Task A: Evidence for the docx refusals, then the corrected corpus expectation</name>
  <files>backend/tests/refusal.py, backend/tests/test_refusal.py, backend/tests/test_container_corpus.py</files>
  <behavior>
    - first_refusal of a docx made with risk_images.docx_with_image and a 16 x 16 Pillow PNG gives check "-", verdict "ok", limit "-"
    - first_refusal of a ZIP whose one member is ZIP_MAX_MEMBER_BYTES + 1 zero bytes (ZIP_DEFLATED, small on disk) gives check "zip", verdict "too_large", limit "member"
    - first_refusal of a docx whose image member is a PNG signature plus an IHDR of 20000 x 20000 (risk_images.png_chunk, no IDAT needed) gives check "image", verdict "too_large", limit "frame"
  </behavior>
  <action>
  Step 1, evidence (no repo files). SP = the scratchpad directory of the session
  (C:/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad).
  Three new empty folders: SP/aq1/corpus (downloads), SP/aq1/derived (conversions),
  SP/aq1/scripts (only the probe script written by you), plus SP/aq1/profile. Nothing of it ever
  goes below the repository. Fetch with `python -I ci/fetch_corpus.py SP/aq1/corpus` from the repo
  root (a script file, never `python -` or `python -c`). Record the local LibreOffice version
  ("C:/Program Files/LibreOffice/program/soffice.com" --version, or program/version.ini). Convert
  BMBF_BuFI-2024_Hauptband.pdf and 1913500.pdf to DOCX with
  "C:/Program Files/LibreOffice/program/soffice.exe" and exactly the arguments of
  ci/convert_corpus.py command() for the docx target (UserInstallation as a file:/// URL of
  SP/aq1/profile, --infilter=writer_pdf_import, --convert-to "docx:MS Word 2007 XML", --outdir
  SP/aq1/derived), one file at a time, run in the background with a 1800 s limit (BuFI took 218 to
  551 s in CI). Rename the outputs to <stem>_pdf.docx as derived_name() does. Write
  SP/aq1/scripts/probe_refusal.py (product modules only: pii_redaction_backend.intake zipcheck,
  xmlcheck, imagecheck, limits, verdict; stdlib zipfile) that prints for one path: file bytes,
  entry count, sum of file_size, the five largest members with file_size, compress_size and ratio,
  every limit of decision 1 that is exceeded, then runs check_zip, check_parts, check_images in the
  order of precheck._check catching Rejected and prints the first refusing check and verdict, and
  the raster pixel total of word/media/ by member_pixels. Run it from backend/ with
  `uv run python -I SP/aq1/scripts/probe_refusal.py <docx>` for both files. Write the output, the
  local and the CI byte sizes and the LibreOffice versions to SP/aq1/evidence.txt (copied into
  SUMMARY.md in Task C). If the local conversion fails or times out, say so there and reason from
  the CI sizes only (unproven); if the local size differs from CI by more than 1 KiB, say so
  (claim about CI unproven, only the local file proven).

  Step 2, tests first (RED: module missing), then code. New backend/tests/refusal.py (English
  module docstring: quick 261129-aq1, diagnostics for the container corpus test, never imported by
  the product, mirrors the order of workers/precheck._check for zip packages): frozen slots
  dataclass Refusal(check, verdict, limit) and first_refusal(path: Path) -> Refusal. Calls
  zipcheck.check_zip, then xmlcheck.check_parts with its names, then imagecheck.check_images;
  the first Rejected gives check "zip", "xml" or "image" and its verdict; none gives
  Refusal("-", "ok", "-"). The limit is named only for too_large, by the test's own reading of
  ZipFile(path).infolist() against intake/limits.py in the order of check_zip: "entries"
  (count over ZIP_MAX_ENTRIES), "member" (a file_size over ZIP_MAX_MEMBER_BYTES), "total" (sum
  over ZIP_MAX_TOTAL_BYTES), "ratio" (file_size >= ZIP_RATIO_MIN_BYTES and over ZIP_MAX_RATIO x
  max(compress_size, 1)), else "manifest" for zip; "part" for xml; for image "frame" (a member's
  member_pixels over MAX_IMAGE_PIXELS), "package" (sum over MAX_PACKAGE_PIXELS), else "walk";
  any other verdict gives limit "-". New backend/tests/test_refusal.py with the behavior above
  (tmp_path, local, fast).

  Step 3, the corpus test (container module, collected and skipped locally). In
  test_container_corpus.py: BUFI_DERIVED becomes ("BMBF_BuFI-2024_Hauptband_pdf.odt",) and its
  assertion stays `soffice_ende is not None`. New constant TOO_LARGE_DERIVED: Final =
  ("BMBF_BuFI-2024_Hauptband_pdf.docx", "1913500_pdf.docx") with the assertion, per name,
  (ergebnis, grund, soffice_ende) == ("failed", "too_large", None) and "converting" not in
  stufen, messages (name, report) like BOMB_DERIVED. Only if evidence.txt shows both local files
  within 1 KiB of the CI size and the same check and limit: a further constant
  TOO_LARGE_REFUSAL: Final = Refusal(<check>, "too_large", <limit>) asserted against the
  first_refusal of both files; otherwise no such assertion, and the comment at the constant says
  why (evidence local only). For every entry of format docx or odt with "converting" not in
  stufen, append and print (same _say path as the corpus lines) SOFFICE-CORPUS-REFUSAL doc=<name>
  stages=<comma joined stufen or -> check=<check> verdict=<verdict> limit=<limit>; add the line
  format to the module docstring list. Replace the docstring sentence of lines 18 to 21 and the
  comment above line 395: the pixel pre-check refuses 1800107_pdf.odt and .docx, the pre-check
  refuses BMBF_BuFI-2024_Hauptband_pdf.docx and 1913500_pdf.docx with too_large (the check and
  limit found in this quick, from evidence.txt), BuFI odt reaches soffice and ends
  too_many_pages. No em or en dashes.

  Commit refusal.py, test_refusal.py and test_container_corpus.py with git -c
  user.name=street1983nk -c user.email=k.cherif@outlook.de commit, message
  "test(quick-261129-aq1): corpus expectation of the BuFI docx from the pre-check evidence".
  No closes/fixes #N, no Claude-Session line, no Co-Authored-By. Stage only these files, never
  touch .planning/debug/.
  </action>
  <verify>
    <automated>SP=/c/Users/Student/AppData/Local/Temp/claude/f797e4cbc4775e2e/cd47ddfc-0cd4-4db2-8f21-d108bd73a0fa/scratchpad && cd backend && set -o pipefail && uv run pytest tests/test_refusal.py -q 2>&1 | tail -3 && uv run pytest --collect-only -q tests/test_container_corpus.py 2>&1 | tail -2 && grep -v '^\s*#' tests/test_container_corpus.py | grep -c 'TOO_LARGE_DERIVED' && grep -c 'SOFFICE-CORPUS-REFUSAL' tests/test_container_corpus.py && test -s "$SP/aq1/evidence.txt" && uv run ruff check tests/refusal.py tests/test_refusal.py tests/test_container_corpus.py && uv run ruff format --check tests/refusal.py tests/test_refusal.py tests/test_container_corpus.py && test "$(git -C .. ls-files | grep -ciE 'bufi|1913500' || true)" = 0</automated>
  </verify>
  <done>evidence.txt names check, limit, local and CI sizes and both LibreOffice versions (or says unproven); test_refusal green; corpus test no longer expects the BuFI docx in soffice, pins both docx as pre-check too_large, logs SOFFICE-CORPUS-REFUSAL; no corpus file tracked; one test commit by street1983nk.</done>
</task>

<task type="auto" tdd="true">
  <name>Task B: Compact BMP and TIFF risk cases that separate file size from decoding</name>
  <files>backend/tests/risk_images.py, backend/tests/test_risk_images.py, backend/tests/test_container_soffice_risk.py</files>
  <behavior>
    - bmp_rle(64, bits=8) and bmp_rle(64, bits=4) open and load with Pillow at 64 x 64 (mode P); the DIB holds compression 1 resp. 2, bit count 8 resp. 4, biSizeImage = body length, bfOffBits = 14 + 40 + 4 x palette entries, height positive
    - the RLE8 body at side 8000 is under ZIP_RATIO_MIN_BYTES and ends with 00 01; every row decodes to side pixels (run counts summed per row in the test, independent of the builder loop)
    - bmp_rle(64, planes=0), planes=7 and bit_count=3 carry those fields at DIB offsets 12 and 14; bit_count 3 has 8 palette entries
    - bmp_ba_rle8_large_second holds two "BA" headers, the first next field points at the second, the second bitmap has compression 1
    - bmp_stream_twin(side) starts with "BM", holds 0x7FFFFFF0 at offset 14 and is 14 + 4 + 3 x side x side bytes long (row padding as _row)
    - ctl_tiff_deflate at side 64 decodes with Pillow and Pillow reports compression tiff_adobe_deflate (or the name Pillow uses for 8)
    - every compact case (base_bmp_rle8, ctl_bmp_rle8, bmp_rle4_valid, bmp_rle8_planes_0, bmp_rle8_planes_7, bmp_rle8_bits_3, bmp_ba_rle8_large_second, ctl_tiff_deflate) packed at side 8000 with docx_with_image passes zipcheck.check_zip (the product would reach the image check)
    - CASES: 53 entries, names unique, every non-baseline key has a baseline of the same key earlier in CASES, roles only baseline/control/case
  </behavior>
  <action>
  risk_images.py (decisions 4 to 6, docstrings in English naming BMP/DIB RLE8/RLE4 and TIFF 6.0
  as the specifications, hand built bytes named as such): Case gets `family: str = ""` as last
  field and a property `key` returning (self.family or self.fmt, self.container).
  bmp_rle(side, bits=8, planes=1, bit_count=None) builds BITMAPFILEHEADER + 40 byte
  BITMAPINFOHEADER (width side, height side positive, planes, bit_count or bits, compression 1 for
  bits 8 and 2 for bits 4, biSizeImage body length, 2835 ppm, biClrUsed = palette entries) + palette
  (2 ** (bit_count or bits) entries, at most 256, BGRA: index 0 black, 1 (40, 40, 200, 0), 2
  (200, 40, 40, 0), the rest grey) + body: per row runs of at most 255 pixels with index 1 on even
  rows and 2 on odd rows (RLE4: nibble pair 0x12 resp. 0x21), 00 00 after each row but the last,
  00 01 at the end. bmp_ba_rle8_large_second(side): like bmp_ba_small_first but the second bitmap
  is bmp_rle(side) with bfOffBits counted from the file start as dibtools reads it (reuse the
  base logic of _bmp_file; refactor _bmp_file only if bmp_ba_small_first stays byte-identical,
  checked by an existing test or a new equality test against the old output at side 64).
  bmp_stream_twin(side): "BM", file header with bfOffBits 18, DIB size 0x7FFFFFF0 as u32, then
  _row(side) x side zero bytes. tiff_deflate(side): Pillow RGB solid colour, save TIFF with
  compression "tiff_deflate". New CASES rows (decision 6 for family and bpp): base_bmp_rle8 after
  base_odt_png; ctl_bmp_rle8 and ctl_tiff_deflate after ctl_odt_png; the seven other rows of the
  case table at the end. The module still never imports imagecheck.

  test_risk_images.py: the behavior above; zipcheck may be imported in the test (not the subject
  of the proof), imagecheck never. Update test_the_case_table to 53 and the key rule. Tests first
  (RED), then builders (GREEN).

  test_container_soffice_risk.py: use `case.key` for `base` and `control_delta`; docstring: the
  compact rows of quick 261129-aq1, measurement risk 7, the family baselines, 53 runs. Asserts
  unchanged in kind (controls of every key decoded=yes, baselines pdf). Locally collected and
  skipped.

  Commit the three files, same author and rules, message "test(quick-261129-aq1): compact BMP
  RLE and TIFF deflate risk cases, stream twin for measurement risk 7".
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run pytest tests/test_risk_images.py -q 2>&1 | tail -3 && uv run pytest tests/test_container_soffice_risk.py -q -rs 2>&1 | tail -3 && test "$(grep -v '^\s*#' tests/risk_images.py | grep -c 'import.*imagecheck' || true)" = 0 && uv run ruff check tests/risk_images.py tests/test_risk_images.py tests/test_container_soffice_risk.py && uv run ruff format --check tests/risk_images.py tests/test_risk_images.py tests/test_container_soffice_risk.py</automated>
  </verify>
  <done>Compact builders and nine new CASES rows exist, checked with Pillow and zipcheck at side 8000; the risk test keys baselines per family and stays skipped locally; one test commit by street1983nk.</done>
</task>

<task type="auto">
  <name>Task C: Full gates, STATE row, SUMMARY and docs commit</name>
  <files>.planning/STATE.md, .planning/quick/261129-aq1-korpus-erwartung-bufi-docx-und-kompakte-/SUMMARY.md, .planning/quick/261129-aq1-korpus-erwartung-bufi-docx-und-kompakte-/PLAN.md</files>
  <action>
  From backend/: ruff check and ruff format --check on . ../scripts ../ci,
  PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright, uv run vulture, full pytest. Expected:
  passed = 1898 + the new tests of Task A and B, skipped = 77 (no new container module). Fix until
  green (test files of this quick only).

  .planning/STATE.md: append to the end of the "Quick Tasks Completed" table exactly
  | 261129-aq1 | 2026-11-29 | corpus expectation of the BuFI docx and compact BMP/TIFF risk cases | done, push pending |
  SUMMARY.md (frontmatter like 261129-7ze: quick_id, key-files, commits, status "done, push
  pending"): the CI facts of run 46230000839, the evidence of Task A from SP/aq1/evidence.txt
  (check, limit, local and CI sizes, LibreOffice 26.2.4.2 local against 4:25.2.3-2+deb13u12 in the
  container, proven or unproven and why), the corrected expectation and whether the check name is
  asserted or only logged, decisions 1 to 7, the new case table with predictions and the code change
  per refutation, how to read the next CI log (SOFFICE-CORPUS-REFUSAL lines; bmp_stream_twin delta
  against the five ambiguous 7ze rows; ctl_tiff_deflate delta against ctl_tiff), budget, gate
  results with pytest counts, commit hashes, push pending, no corpus file in the repo. Commit
  PLAN.md, SUMMARY.md and STATE.md as "docs(quick-261129-aq1): plan, summary and state row", same
  rules. Never push, never touch .planning/debug/, never `python -` or `python -c`, no em or en
  dashes.
  </action>
  <verify>
    <automated>cd backend && set -o pipefail && uv run ruff check . ../scripts ../ci && uv run ruff format --check . ../scripts ../ci && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q 2>&1 | tail -3 && grep -c "^| 261129-aq1 " ../.planning/STATE.md && git diff --stat a7a16e7 -- src ../ci ../.github ../scripts | wc -l && git log -3 --format="%an <%ae> %s" && git status --short</automated>
  </verify>
  <done>Three commits (two test, one docs) by street1983nk; all gates green with 77 skipped; STATE row once; diff of src, ci, .github and scripts against a7a16e7 empty (wc 0); nothing pushed; only .planning/debug/ untracked.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| public PDFs from the internet to the local machine | fetched by ci/fetch_corpus.py with fixed size and sha256 into the scratchpad only |
| converted DOCX to the local probe | read by the product check functions outside a jail, on the developer machine |
| crafted packages to soffice (CI) | hostile by design, opened only by the jailed product soffice step |
| CI log | every printed line leaves the runner |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-261129-aq1-01 | Tampering | downloaded corpus | mitigate | fetch_corpus.py checks host allowlist, size and sha256; downloads in their own empty folder, scripts in another, `python -I`, never executed from the download folder |
| T-261129-aq1-02 | Information Disclosure / licence | corpus and derived files | mitigate | scratchpad only, never in the repo (Task A verify: git ls-files has no BuFI or 1913500 file), nothing pushed |
| T-261129-aq1-03 | Denial of Service | local LibreOffice on the 451 page PDF | mitigate | one conversion at a time, background with 1800 s limit, own profile folder; no Docker needed |
| T-261129-aq1-04 | Tampering | the product path | mitigate | no file below backend/src, ci/, .github/, scripts/ changes (diff gate against a7a16e7 in Task C); refusal.py is test support, the product verdict stays one word |
| T-261129-aq1-05 | Repudiation / integrity of the measurement | corpus assertion and risk test | mitigate | assert only what run 46230000839 shows on both arches; the check name only when the local size reproduces CI; compact controls ctl_bmp_rle8 and ctl_tiff_deflate asserted decoded=yes; builders checked with Pillow and zipcheck, never imagecheck |
| T-261129-aq1-06 | Denial of Service | crafted images in soffice (CI) | mitigate | product jail (RLIMIT_AS 2304 MiB, RLIMIT_CPU 125 s), RISK_WALL_S 60 s per run, RISK_BUDGET_S 1500 s, amd64 only; the compact members are smaller than the 7ze ones |
| T-261129-aq1-07 | Information Disclosure | log lines | accept | names, sizes, check and limit words only; no document content |
</threat_model>

<verification>
git log -3 --format="%an <%ae> %s" shows two test commits and one docs commit by street1983nk
<k.cherif@outlook.de>, none with closes/fixes #N, Claude-Session or Co-Authored-By; git diff
a7a16e7 -- backend/src ci .github scripts is empty; both container modules are collected and
skipped locally; no corpus file is tracked; git status shows only .planning/debug/ untracked.
</verification>

<success_criteria>
Next CI run (after the owner pushes): the corpus test is green on both arches, with
SOFFICE-CORPUS-REFUSAL lines for 1800107_pdf.odt/.docx, BMBF_BuFI-2024_Hauptband_pdf.docx and
1913500_pdf.docx; amd64 prints 53 SOFFICE-RISK lines, no SOFFICE-RISK-SKIP, JAIL-ZOMBIES
after=risk n=0. Each new risk row confirms or refutes its prediction; a compact implausible BMP
read decoded=yes is named in the follow-up with its imagecheck change.

Measurement risks (stated in SUMMARY.md): (1) the local LibreOffice 26.2.4.2 may write a
different DOCX than 25.2.3 in CI; then the named limit is proven locally only. (2) LibreOffice
may keep RLE palette bitmaps at another depth than 1 byte per pixel; ctl_bmp_rle8 shows the real
delta, threshold is half of 1 byte per pixel. (3) bmp_stream_twin assumes the DOCX import reads
the whole media part before detection; a delta near 0 refutes that and leaves the five ambiguous
rows to the compact RLE rows. (4) bmp_dib_14 has no compact variant (decision 5).
</success_criteria>

<output>
Create `.planning/quick/261129-aq1-korpus-erwartung-bufi-docx-und-kompakte-/SUMMARY.md` when done
</output>
