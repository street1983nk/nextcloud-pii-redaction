---
phase: quick-261129-74c
depth: standard
reviewed_range: 57bec76..3b6bcba (backend/src)
findings: {critical: 0, high: 2, medium: 1, low: 3}
status: issues_found
evidence: local LibreOffice 26.2.4.2 (soffice --headless --convert-to png, Draw import, same GraphicFilter); not yet checked against the LibreOffice of the container image
---

# Review of quick 261129-74c (gsd-code-reviewer, 29.11.2026)

No critical finding; the RLIMIT_AS boundary of soffice holds.

## High

- HIGH-1 JPEG segment length 0 or 1 (imagecheck.py:304 `if length < 2 ... return None`): libjpeg skip_variable/save_marker skip APPn and COM with a bogus length < 2 without error and search on right after the 2 length bytes; the walk gives None, JPEG is weak, so the image counts 0. FFD8 FFFE 0000 + rest of a Pillow JPEG from offset 2 loads in LO (also FFE1 0001); with SOF0 65500x65500 member_pixels gives 0, without the COM too_large. Control: FFDB 0000 (DQT) does not load in LO. Fix: for APPn (E0..EF) and COM (FE) with length < 2 advance by 2 and continue; else None. Test: COM length 0 before SOF 65500x65500 is too_large.
- HIGH-2 BMP DIB header larger than 124 counts 0 (imagecheck.py:412 `DIB_MIN <= size <= DIB_MAX`): LO reads the info header by nSize and seeks to start + nSize, no upper bound. A 300x200 BMP with DIB size 128 or 200 (bfOffBits adapted) loads in LO, member_pixels 0; size 128 with 20000x20000 gives 0, size 40 too_large. Controls LO refuses: size 14, planes 0 or 7, bits 3 (the plausibility filter is right). tests/test_imagecheck.py:330-338 case size_125 pins the gap. Fix: no upper bound for size >= DIB_MIN, require len(data) >= start + size and read width, height, planes, bits; .odttf protection stays via planes == 1 and the bit counts; replace size_125 by a positive case (128 counts).

## Medium

- MEDIUM-1 unbounded stream.read() (imagecheck.py:557 `data = head + stream.read()`, regression from L-5): ZipExtFile.read() without n reads all compressed bytes and decompresses them with max 2^31-1 before cutting to _left; the return is bounded by file_size, memory and time are not. zipcheck's ratio check starts at 1 MiB declared size and the CRC can match the first file_size bytes. ODT with Pictures/a.png declaring file_size 8192 but holding a PNG header and 1.5 GB of deflated zeros (file 1.5 MB): check_zip passes, check_images pixels=100 with tracemalloc peak 3082 MiB and 1.2 s; the old read(64 MiB + 1 - len(head)) was bounded near 64 MiB. In the precheck child (RLIMIT_AS 1 GiB) it ends MemoryError -> too_large (no bypass), but without RLIMIT it takes 3 GB+ per member; the docstring "zipfile stops at the declared file_size" is wrong for the work; the pin test only covers CRC error cases. Fix: read in blocks like sanitize._read or `stream.read(info.file_size - len(head))`; regression test with a lying file_size and matching CRC keeping the tracemalloc peak under about 128 MiB.

## Low

- LOW-1 GIF 0x0 frame after counted frames ends the walk (imagecheck.py:376-377): if LO gifread skips the 0x0 frame and reads on, later frames go uncounted. Screen 1x1, frame 1x1, frame 0x0, then N frames 10000x10000 counts 1. Fix: skip the 0x0 frame with its sub-blocks and keep counting (can only overcount).
- LOW-2 APNG counts acTL num_frames, not present fcTL/fdAT (imagecheck.py:254-275): the walk stops at the first IDAT; acTL=1 with 1000 fdAT frames counts 1 frame if LO decodes present frames. Fix: for animated PNG walk to IEND and take max(num_frames, number of fcTL); bounded by the step budget.
- LOW-3 docstring point 1 and line 556: "a short member is a CRC error" holds only with an unforged CRC; correct after MEDIUM-1.

## Checked without finding

JPEG_MAX_SKIPS: LO loads 1000 junk runs, not 1001 and 1002 (exact, no off-by-one). Linear time: FF flood 64 MiB 0.74 s, FF00 flood 0.56 s, TEM flood 0.46 s, GIF extension flood 0.03 s, PNG chunk flood 0.26 s; the lookbehind never looks before the walk position. BMP planes and bits match LO; BA offset 14 matches ImplReadDIBFileHeader. TIFF duplicate size tags and _Spent -> too_large consistent. sanitize zlib.error correct; runner.py comment only; check_images(dst) in the sanitize child sees honest sizes.

Probes and LO outputs (scratchpad): poc_read.py, poc_mem.py, make_probes.py, probes2_make.py, timing.py, lo_out/.
