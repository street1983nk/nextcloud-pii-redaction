---
phase: quick-261128-v47
depth: deep
reviewed_range: 1dee877..fecc27c (backend/src)
findings: {critical: 0, high: 2, medium: 2, low: 5}
status: issues_found
---

# Review of the narrow image check (gsd-code-reviewer, 29.11.2026)

No critical finding: nothing breaks the RLIMIT_AS 2304 MiB boundary; every bypass below ends at worst as render_failed instead of a clear too_large. Cases 1 to 5 measured with member_pixels (scratchpad probe_ic.py). libtiff, libjpeg and LibreOffice behaviour is from source knowledge, not checked against LibreOffice 25.2 in the container.

## High

- H-1 TIFF duplicate tags: imagecheck.py:379-389 `size[tag] = ...` keeps the last value, libtiff TIFFReadDirectory ignores duplicates (the first wins). IFD with 256 LONG 40000, 257 LONG 40000, 256 LONG 1, 257 LONG 1 counts 1 pixel, libtiff decodes 1.6 Gpx. Fix: a second 256/257 in one IFD is unreadable (strong, refused); test with exactly this input.
- H-2 JPEG: one stray byte or a spent step budget counts 0 (imagecheck.py:243-244, :177-180, :460). (a) libjpeg next_marker() skips non-FF bytes and FF 00 with only JWRN_EXTRANEOUS_DATA; LibreOffice (jpegc.cxx, ofz#3002) aborts only after more than 1000 warnings. FFD8 + APP0 + 00 + SOF0(65500x65500) counts 0, without the byte too_large. (b) FFD8 + APP0 + 1,200,000 x FFFE0002 (4.8 MB) + SOF0 65500x65500 counts 0 in 0.04 s. Fix: on a non-FF byte search on to the next FF[^\x00\xFF] like libjpeg (one linear regex search), count the skipped runs and give up above 1000 like LO; treat a spent budget for JPEG as too_large (real JPEGs have dozens of segments, the budget is 4096 + n/64); keep the false refusal risk for .odttf fonts negligible (FF D8 FF without a readable SOF stays 0) or exempt .odttf from the search.

## Medium

- M-1 BMP: other DIB header sizes and the OS/2 "BA" prefix count 0 (imagecheck.py:110, :353, :189). LO reads the info header by nSize (16, 20 and more) and knows "BA" bitmap arrays. "BM" + 12 zero bytes + DIB size 16, width 60000, height 60000 counts 0. Fix: read any size 16 to 124 with int32 width/height, recognise "BA" with offset 14; adapt test_bmp_needs_a_valid_dib_header_size.
- M-2 APNG: the default image outside the animation is not counted (imagecheck.py:231-232). Without fcTL before IDAT the default image is decoded in addition: IHDR 10000x10000, acTL num_frames=3, IDAT without fcTL counts 300,000,000 while up to 400 Mpx are decoded. Fix: remember whether fcTL came before IDAT, else area * (frames + 1); simpler and more conservative: always +1 when acTL is present.

## Low

- L-1 GIF: a 0x0 frame after valid frames gives too_large (imagecheck.py:323-324): the ValueError reaches _parse and becomes None, although :341 says counted frames are kept. Fix: stop with walk.frames > 0 and keep the frames; raise only before the first frame.
- L-2 wrong word for users (imagecheck.py:460-461): a broken PNG or GIF in an otherwise ordinary document is now too_large ("zu groß"), which is misleading. Fix: report damaged in this branch, or justify the word.
- L-3 cpu_s: an OOM SIGKILL counts as render_timeout if the delta already reaches 124 s, only possible when soffice uses more than one core within the 120 s wall; the delta includes oosplash and the shell. Rare and harmless, document it. Otherwise the logic is right: None maps safely to render_failed; _LIVE has no race (one asyncio thread, finally removes it); the start probe runs through run_child and is marked as well.
- L-4 HEIF brands incomplete (imagecheck.py:89): heim, heis, hevc, hevx, msf1, avis, mif2 missing; relevant only if LO ever imports HEIF/AVIF.
- L-5 dead code and doc contradiction: imagecheck.py:487-488 is dead (ZipExtFile returns at most file_size, already bounded at :480); the docstring at :9 says "never ... inflates" although raster members are inflated whole.

## Also open (executor observation of v47)

- intake/sanitize.py lacks zlib.error in _UNREADABLE: a deflate error that is not a CRC error leaves sanitize() as zlib.error instead of Rejected damaged (dst is removed, the worker maps it to damaged).

## Checked and fine

Exceptions on hostile bytes (all indexing guarded, Rejected is no ValueError, MemoryError maps to too_large); linear time (PNG with 5 million tiny chunks 0.24 s, GIF with 64 MiB full sub-blocks 0.02 s, TIFF with 65535 entries 0.01 s); memory about 128 MiB peak per member; limits use `>` consistent with pdfcheck, exactly 100M and 400M pass; GIF interlace, PNG IDAT larger than IHDR, TIFF SubIFDs and tiles, WebP VP8X, fcTL larger than IHDR (libpng APNG refuses) are no size problem; runner mapping (exit 71 first, ChildTimeout render_timeout, 134 and aborts render_failed); sanitize except BaseException removes dst and re-raises.
