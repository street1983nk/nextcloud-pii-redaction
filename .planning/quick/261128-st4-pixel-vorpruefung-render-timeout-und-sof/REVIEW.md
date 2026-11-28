---
phase: quick-261128-st4
depth: deep
reviewed_head: c78d1ea
files_reviewed:
  - backend/src/pii_redaction_backend/intake/imagecheck.py
  - backend/src/pii_redaction_backend/intake/limits.py
  - backend/src/pii_redaction_backend/intake/sanitize.py
  - backend/src/pii_redaction_backend/workers/precheck.py
  - backend/src/pii_redaction_backend/workers/child.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/src/pii_redaction_backend/sandbox/profiles.py
  - backend/src/pii_redaction_backend/model.py
findings: {critical: 5, warning: 7, info: 4, total: 16}
status: issues_found
---

# Review of quick 261128-st4 (gsd-code-reviewer and gsd-verifier, 28.11.2026)

Probes (scratchpad, read only, run against `member_pixels`): probe_imagecheck.py, probe_svg_xml.py. Control: plain PNG 20000x20000 is refused too_large. The limits themselves are right (400,000,000 and 100,000,000 exactly allowed, 4096 hits allowed and 4097 refused, depth 3 allowed and 4 refused). The render_timeout mapping fits soft == hard in jail.py:132.

Important for all bypasses: `sanitize._clean_xml` (sanitize.py:217) passes unchanged XML parts byte identical, non-XML parts (SVG, EMF) anyway, so a bypass also lives in the cleaned copy soffice opens.

## Critical

- CR-01 (also verifier W-1): `sniff` returns "svg" as soon as `_SVG_TAG` matches anywhere (imagecheck.py:231-233), then only `_svg` runs, never `_binary_data` (:662-665). Input: content.xml with `<x:svg xmlns:x="urn:x"/>` or `<!--<svg>-->` plus office:binary-data with a 20000x20000 PNG gives 0 pixels (proven).
- CR-02: a comment or CDATA inside office:binary-data escapes the regex `([^<]*)<` (:159, :633-637): empty capture, 0 pixels (proven); LibreOffice reads the character data and decodes the image. Fix: parse with `xmlcheck.make_parser()` and read `"".join(el.itertext())` of elements with localname binary-data.
- CR-03: a non UTF-8 encoding (`encoding="ISO-8859-1"` with byte 0xE9) makes strict UTF-8 fail, the part counts as other, 0 pixels (proven) (:274-280, :228-230); lxml and LibreOffice read it. Same for an SVG member with a Latin-1 declaration. Fix: detect text through lxml with the hardened parser; a member without binary signature that lxml parses is XML/SVG; a member starting with `<` that does not parse is too_large (fail closed).
- CR-04: the data URI regex (:158) misses spellings LibreOffice accepts: `&#100;ata:image/png;base64,...` and `data: image/png;base64,...` (both 0 pixels, proven). svgio readImageLink (svgtools.cxx) probably also accepts `datax:`, `imagex;base64,`, `base64 ,` (to confirm in the source). Fix together with CR-01 to CR-03: parse SVG and XML with lxml, decode every attribute value (href, xlink:href, style) parser backed, strip whitespace, decode and measure every value that starts with data and holds a comma; undecodable is too_large.
- CR-05: nesting XML, binary-data, gzip, XML: depth is only checked in `_svg`; `_binary_data` and the gzip path of `_measure` never check it (:633-637, :660-661). About 300 levels raise RecursionError (proven), precheck judge and sanitize clean turn it into damaged instead of too_large; exponential fan out of 4096 hits per level. Fix: check `depth > MAX_IMAGE_NESTING` at the start of `_measure`; every descent (binary-data, data URI, gzip) adds 1.

## Warnings

- WR-01 (high): pattern brush bitmaps not counted: EMR_CREATEDIBPATTERNBRUSHPT 0x5E, EMR_CREATEMONOBRUSH 0x5D (offBmi at record offset 16), META_DIBCREATEPATTERNBRUSH 0x0142 (DIB from record offset 10 when Style == BS_DIBPATTERNPT). LibreOffice reads them with ReadDIB. EMF with 0x5E, offBmi 32, RLE8 header 20000x20000: 0 pixels (proven).
- WR-02 (medium): offBmiSrc is only searched inside its own record (:525-526); LibreOffice seeks `nStart + offBmiSrc` absolutely, also past the record end (derived, to confirm in emfreader.cxx). Fix: bound by len(data); offset set but header unreadable is a refusal.
- WR-03 (medium): PDF graphics in an ODT (draw:image) count 0 (`%PDF` has no signature here); LibreOffice renders them with pdfium at about 96 dpi, a 14400 pt page is about 19200x19200, 368 million pixels in one frame. Fix: treat `%PDF-` as refused or measure the MediaBox with pdfcheck; at least list it as left to the cap. Render behaviour to confirm in the container.
- WR-04 (medium): a small file can hold the worker for the full 60 s: gzip cap `min(64 MiB, 1000 x len)` uses ZIP_MALICIOUS_RATIO instead of ZIP_MAX_RATIO 100; about 750 binary-data elements each base64(gzip(64 MiB zeros)) with a random FCOMMENT against the ZIP ratio, about 1 MB, force about 48 GB of inflate, ChildTimeout, too_large after 60 s; nested SVGZ data URIs grow with R to the power of the depth. Fix: package wide budget of decoded bytes (sum of all inflated and decoded bytes at most ZIP_MAX_TOTAL_BYTES, else too_large), ratio ZIP_MAX_RATIO.
- WR-05 (low-medium): double count in metafiles (EMF+ bitmap with PNG/JPEG data counted by header and by the signature scan; DIB with BI_PNG/BI_JPEG likewise): false refusals of ordinary charts with large photos. Fix: remember ranges counted per record and skip them in the scan.
- WR-06 (low-medium): JPEG fill bytes cost one budget step each (:322-324); a random FF D8 FF hit before a long 0xFF run (white uncompressed 24 bit DIB) spends the shared budget, an ordinary EMF becomes too_large. Fix: skip fill bytes without budget, or cap them and return None.
- WR-07 (low-medium): false refusals: `validate=True` refuses missing `=` padding and `&#10;` in an attribute (proven too_large), LibreOffice decodes tolerantly; a GIF with trailing bytes after the last frame gives None and too_large; `data:image/svg;base64,` without `+xml` is too_large; the 2 byte signatures BM and FFD8 hit obfuscated DOCX fonts (.odttf, first 32 bytes XOR obfuscated) with about 3/65536 per font. Fix: add padding and resolve references through the parser; GIF stops at an unknown block after at least one frame; allow svg as MIME; skip fonts via [Content_Types].xml, relationship type font or fonts/*.odttf, or accept BMP only with a valid DIB header size (12, 40, 52, 56, 64, 108, 124).

## Info

- IN-01: the RUSAGE_CHILDREN delta (child.py:205, :235-238) is only right while exactly one child runs; nothing enforces it (today the runner uses Semaphore(1)). Fix: lock or assertion in run_child, or per child measurement via os.wait4 or cgroup cpu.stat.
- IN-02: the SIGXCPU branch (runner.py:196) is dead code because jail.py:132 sets soft == hard; ChildTimeout always maps to render_timeout, also when soffice hangs instead of computing. Say both in the docstring.
- IN-03: sanitize does not delete the copy itself on RecursionError or MemoryError from check_images (sanitize.py:150-158); workers/sanitize.clean cleans up, but the promise "leaves no dst on failure" does not hold. Fix: `except BaseException: dst.unlink(missing_ok=True); raise`.
- IN-04: peak memory on large members: a 64 MiB XML with one character outside the BMP becomes a UCS-4 string of about 256 MiB plus copies (lstrip, split, decoded payload); MemoryError possible under 1 GiB, mapped correctly to too_large. Fix: lxml streaming parse (iterparse).

## Verifier summary (same date)

Status human_needed, 9/9 must-haves verified, gates green (1759 passed, 76 skipped). Open human checks: sandbox.yml after the push on both arches, php.yml, joint Playwright acceptance of the render_timeout card (3 widths, light and dark, DE/EN/FR). SUMMARY.md modified list shorter than the 49 changed files (harmless).
