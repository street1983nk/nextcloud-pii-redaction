"""The MRC substitute of the leak zoo: two layers that carry different canaries (plan 04-14).

usage: /app/.venv/bin/python -I ci/zoo/build_mrc.py <outdir> [--table <classes.json>]

There is no scanner (owner decision of 2026-12-17, D-04-01), so the class Z09 is
not built from a scanned sheet but from the working principle of the leak: the
visible picture layer and the searchable text layer of one file carry different
content, and a tool that reads only one of the two holds the file for clean.
That principle can be built without a device, and that is what this module does.
Everything this substitute cannot do stands in ci/zoo/recipes/z09_mrc.md and in
the register entry AR-04-01, by name and with figures; the proof of this one
class is weaker than that of every other class of the zoo, and it may never be
read as if it were not.

Three files come out of one run:

    pdf_mrc_substitute.pdf       the class file. Two pictures, the page and the
                                 marginal note; the page picture carries the
                                 canary of the slot image_only as pixels and the
                                 marginal note of the slot image_unread so small
                                 that no engine reads it there, the note picture
                                 carries the same note in a size that is read.
                                 A white on white paragraph and the document
                                 properties carry the canary of the slot
                                 invisible_text, which stands in no picture at
                                 all.
    pdf_mrc_substitute_ocr.pdf   the second file: tesseract builds an invisible
                                 text layer out of the page picture. Its text
                                 layer carries the Aktenzeichen and NOT the
                                 marginal note, which is the case "the text
                                 layer is incomplete".
    mrc_neutral.pdf              the counter check of this very build: the same
                                 two pictures and the same paragraph without a
                                 single canary. A counterpart without pictures
                                 could never disprove a picture channel, so this
                                 file is built even when the stage A counterpart
                                 neutral_pdf.pdf stands in the output folder
                                 (the class table names that one, and both are
                                 probed when it is there).

Every byte of a zoo file is the work of a foreign tool. This module writes the
*source* of a document as flat ODF text and LibreOffice writes the document;
tesseract writes the text layer of the second file. There is no PDF writer, no
ZIP writer and no picture writer here, and neither pymupdf nor pikepdf is
imported anywhere under ci/ (tests/test_zoo_independence.py is the gate).

Four measured facts stand in the code of this module and not only in its recipe.
They were measured on 2026-12-19 with LibreOffice 26.8 and tesseract 5.4.0:

  * The picture comes out of the preview picture of an ODF package, not out of a
    picture export. Plan 04-10 measured that the nogui build of the container has
    no picture export filter at all ("--convert-to png" ends with "no export
    filter"), and a class that cannot be built where the zoo lives is worth
    nothing. The preview picture is the page, fitted into 512 pixels on the long
    side (measured: 364x512 for A6, 362x512 for A4), so a point size turns into a
    pixel height that this module can compute and hold to.
  * A declared --dpi does NOT make tesseract look finer, it makes it stricter.
    Measured on one and the same picture of 2480x378 pixels: at --dpi 300 the
    line is read exactly, at --dpi 600 the engine returns nothing at all. The
    channel of the slot image_unread declares 600, so its picture has to carry
    the note large enough for that stricter reading, and the note picture is
    built for exactly that.
  * A line that is much smaller than the dominant text of its page is not misread
    but not seen at all. The page picture carries the note at 2pt, which is 2
    pixels in the preview picture, and the OCR output of that picture carries
    neither the canary nor the word Randvermerk. That is what tells "unreadable
    by construction" apart from "the engine was flaky": the Aktenzeichen of the
    same picture is read exactly in the same pass.
  * LibreOffice writes page text as glyph ids with a ToUnicode map, so a raw byte
    search finds no page text in its PDFs at all (plan 04-10 measured it, this
    plan measured it again for Carlito, Times New Roman and Courier New). The
    canary of the text layer therefore stands twice in the half of the file that
    carries no pixels: in the white on white paragraph, which both extractors
    read, and in the document properties, where the raw byte walk finds it.

Standard library plus the channel module (which brings pypdf, pdfminer.six and
rapidfuzz of the dev group). Lines of the job log:

    ZOO-MRC key=<key> file=<name> bytes=<n> ms=<n> found=<slots> where=<channel:place> result=<word>
    ZOO-MRC key=<key> channel=<channel> slot=<slot> place=<place> chars=<n> dpi=<n> edits=<n> read=<word>
    ZOO-MRC-TOOLS soffice=<word> tesseract=<word>
    ZOO-MRC-TOTAL files=<n> ok=<n> ms=<n>

Exit 2 for wrong arguments, a refusal of the preflight, a tool that failed or a
class that did not prove itself; otherwise 0. No line and no refusal ever carries
a canary value: they name the key, the slot, the channel and the place and
nothing else (T-04-04).
"""

import base64
import functools
import importlib.util
import json
import os
import shutil
import signal
import struct
import subprocess
import sys
import time
import zipfile
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Final

HERE: Final = Path(__file__).resolve().parent
CLASSES: Final = "classes.json"
FRAGMENT: Final = "manifest.mrc.json"
# The plan that owns this entry, and the one key the class table gives it.
PLAN: Final = "04-14"
KEY: Final = "pdf_mrc_substitute"
FILE_ROOT: Final = "files"
REPORT: Final = "zoo-build-mrc.json"
RECIPE: Final = "ci/zoo/recipes/z09_mrc.md"
# The counterpart of the class table, and the control this build makes for itself.
TABLE_COUNTERPART: Final = "neutral_pdf"
OWN_COUNTERPART: Final = "mrc_neutral"
OCR_FILE: Final = "pdf_mrc_substitute_ocr"

# The two foreign tools. In the image they stand under their Debian paths; on a
# developer machine the three variables name them (the pattern of
# ci/corpus/build_testset.py, plan 04-09).
SOFFICE_ENV: Final = "PII_SOFFICE"
DEFAULT_SOFFICE: Final = "/usr/bin/soffice"
TESSERACT_ENV: Final = "PII_TESSERACT"
DEFAULT_TESSERACT: Final = "tesseract"
TESSDATA_ENV: Final = "PII_TESSDATA_DIR"
# What ci/zoo/proof.py calls the engine; it looks for it on the search path and
# nowhere else, so prepare_tools() puts the named binary there before a probe.
TESSERACT_NAME: Final = "tesseract"

# One conversion of a one page document takes seconds; the limit is for a hung soffice,
# and arm64 is about three times slower than amd64 (ci/convert_corpus.py).
TIMEOUT_S: Final = 600.0
VERSION_TIMEOUT_S: Final = 30.0
EXPORT_ODT: Final = "odt:writer8"
# Lossless, and no resolution reduction: the default of the export would write the
# pictures as JPEG and could downsample them, and both would change what the engine reads.
EXPORT_PDF: Final = (
    'pdf:writer_pdf_Export:{"UseLosslessCompression":{"type":"boolean","value":"true"},'
    '"ReduceImageResolution":{"type":"boolean","value":"false"}}'
)
THUMBNAIL: Final = "Thumbnails/thumbnail.png"
DASH: Final = "-"

# How large the preview picture of a page is, measured on 2026-12-19 with LibreOffice
# 26.8: the page at 96 points per inch, and never more than 512 pixels on its long side.
# 8x8cm gave 302x302 (plan 04-10), 10.5x14.8cm gives 364x512 and 21x29.7cm gives 362x512,
# and all three are that one rule. pixels_per_cm() is the rule, and the builder holds the
# size of every picture it makes against it, so a LibreOffice that changes the rule makes
# the run red instead of changing a measurement behind everybody's back.
THUMBNAIL_DPI: Final = 96.0
THUMBNAIL_LONG_SIDE: Final = 512
# A point in centimetres, for the pixel height this module computes and holds to.
CM_PER_PT: Final = 2.54 / 72.0

# The page of the picture: A6, where 20pt becomes 24 pixels and the 2pt marginal note
# becomes 2 pixels.
PICTURE_PAGE_CM: Final = (10.5, 14.8)
PICTURE_MARGIN_CM: Final = 1.0
BIG_PT: Final = 20.0
TINY_PT: Final = 2.0
# The page of the note picture: square and under the 13.5cm where the cap of 512 begins,
# so its preview picture is the full 96 points per inch, and 28pt becomes 37 pixels. That
# is what the stricter reading of 600 needs; the canary is about 11.4cm wide at that size
# and the page leaves 12.2cm for it, so it stands on one line.
DETAIL_PAGE_CM: Final = (12.8, 12.8)
DETAIL_MARGIN_CM: Final = 0.3
DETAIL_PT: Final = 28.0
# The carrier page that holds both pictures and the invisible paragraph.
CARRIER_PAGE_CM: Final = (21.0, 29.7)
CARRIER_MARGIN_CM: Final = 2.0
PICTURE_WIDTH_CM: Final = 9.0
# The two resolutions the class table declares, and what each of them has to read.
DPI_PAGE: Final = 300
DPI_DETAIL: Final = 600
# The three pixel heights this class rests on, all three measured (see the header):
# under 4 pixels nothing is read at all, from about 17 pixels the reading at 300 is exact,
# and the stricter reading at 600 needs about twice that. The sizes of the pages are held
# against these numbers before a single file is written.
UNREADABLE_PX: Final = 4
READABLE_PX_PAGE: Final = 20
READABLE_PX_DETAIL: Final = 33

# What the recipes write as text around a canary. Behoerdendeutsch, invented throughout:
# no real name, no real number and no real address stands in a zoo document.
HEADING: Final = "Vermerk der Bauaufsicht"
FILE_NUMBER: Final = "Aktenzeichen"
MARGIN_NOTE: Final = "Randvermerk der Sachbearbeitung"
NEUTRAL_NOTE: Final = "Ohne besonderen Vermerk der Sachbearbeitung"
TAIL: Final = "Die Pruefung ist abgeschlossen."
# The word of the marginal note that the gate of the page picture looks for: it must
# not stand in the reading either, because a line that was seen and misread would be a
# flaky engine and not a line that is too small (the third measured fact of the header).
NOTE_WORD: Final = "Randvermerk"
# The word the text layer of the second file has to carry, so a missing marginal note
# is not a text layer that failed altogether.
LAYER_WORD: Final = FILE_NUMBER


class Refused(Exception):
    """The run gives no file and no verdict: the reason names a key, never a canary."""


# -- the channel module --------------------------------------------------------------------


PROOF: Final = "proof.py"


@functools.cache
def channels() -> ModuleType:
    """ci/zoo/proof.py: the one module that knows how to look for a class.

    Loaded from the file beside this one and not over sys.path, so the builder
    behaves the same when it runs as a script in the container and when a test
    loads it as a module from the repository.
    """
    spec = importlib.util.spec_from_file_location("ci_zoo_proof", HERE / PROOF)
    if spec is None or spec.loader is None:
        raise Refused(f"{PROOF} does not stand beside this builder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tool(name: str, fallback: str) -> str:
    """The path of a foreign tool: what the variable names, else the path of the image."""
    return os.environ.get(name) or fallback


def prepare_tools(environment: MutableMapping[str, str]) -> MutableMapping[str, str]:
    """What the engine needs in the environment before any channel of proof.py runs.

    ci/zoo/proof.py looks the engine up on the search path under its bare name and
    gives no verdict when it does not find it. On the developer machine the binary
    stands somewhere else and its German data stands in a folder of its own, so the
    folder of the named binary goes on the search path and the named data folder
    becomes TESSDATA_PREFIX. In the image both variables are unset and nothing here
    changes anything.
    """
    named = environment.get(TESSERACT_ENV)
    if named:
        folder = Path(named).parent
        if str(folder) not in ("", "."):
            environment["PATH"] = f"{folder}{os.pathsep}{environment.get('PATH', '')}"
    data = environment.get(TESSDATA_ENV)
    if data:
        environment["TESSDATA_PREFIX"] = data
    return environment


# -- the source of a document --------------------------------------------------------------

# A flat ODF document is text, and this is its skeleton. The tokens @name@ are filled by
# fill(); the skeleton carries no canary value, so no canary ever stands in this source
# file (T-04-04). The styles are the ones the three documents of this plan need and no more.
SKELETON: Final = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"\
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"\
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"\
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"\
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"\
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"\
 xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0"\
 xmlns:dc="http://purl.org/dc/elements/1.1/"\
 office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.text">
 <office:meta>@meta@</office:meta>
 <office:font-face-decls>
  <style:font-face style:name="Carlito" svg:font-family="Carlito"/>
 </office:font-face-decls>
 <office:automatic-styles>
  <style:page-layout style:name="pmmrc">
   <style:page-layout-properties fo:page-width="@width@" fo:page-height="@height@"\
 fo:margin-top="@margin@" fo:margin-bottom="@margin@" fo:margin-left="@margin@" fo:margin-right="@margin@"/>
  </style:page-layout>
  <style:style style:name="PBig" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="@big@" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PTiny" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="@tiny@" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PWhite" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="11pt" fo:color="#ffffff"\
 fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="PPlain" style:family="paragraph">
   <style:paragraph-properties fo:hyphenate="false"/>
   <style:text-properties style:font-name="Carlito" fo:font-size="11pt" fo:language="de" fo:country="DE"/>
  </style:style>
  <style:style style:name="GPicture" style:family="graphic">
   <style:graphic-properties style:wrap="none" style:vertical-pos="top" style:vertical-rel="paragraph"\
 style:horizontal-pos="left" style:horizontal-rel="paragraph" text:anchor-type="paragraph"/>
  </style:style>
 </office:automatic-styles>
 <office:master-styles>
  <style:master-page style:name="Standard" style:page-layout-name="pmmrc"/>
 </office:master-styles>
 <office:body>
  <office:text>@body@</office:text>
 </office:body>
</office:document>
"""

# The hardening of the profile: the keys and their values are the ones of
# backend/src/pii_redaction_backend/workers/lo_profile/registrymodifications.xcu (plan 02-17)
# and of ci/zoo/build_ci.py, written out here because no module of this folder may import or
# read the product. Automatic spell check and automatic hyphenation are off as well, so no
# writer decoration can tear a canary apart (pitfall 3).
PROFILE: Final = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema"\
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel"\
 oor:op="fuse"><value>3</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableActiveContent"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisablePythonRuntime"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableOLEAutomation"\
 oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security"><prop oor:name="LoadExoticFileFormats"\
 oor:op="fuse"><value>0</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/Content/Update"><prop oor:name="Link"\
 oor:op="fuse"><value>2</value></prop></item>
<item oor:path="/org.openoffice.Office.Linguistic/SpellChecking"><prop oor:name="IsSpellAuto"\
 oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Linguistic/SpellChecking"><prop oor:name="IsHyphAuto"\
 oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Jobs/Jobs/org.openoffice.Office.Jobs:Job['UpdateCheck']/Arguments">\
<prop oor:name="AutoCheckEnabled" oor:op="fuse"><value>false</value></prop></item>
</oor:items>
"""


def fill(text: str, values: Mapping[str, str]) -> str:
    """Every @name@ of a template by its value; a name without a value is a programming error."""
    out = text
    for name, value in values.items():
        out = out.replace(f"@{name}@", value)
    left = [piece for piece in out.split("@") if piece and piece.isidentifier() and f"@{piece}@" in out]
    if left:
        raise Refused(f"the template still carries the token {left[0]}")
    return out


def document(
    body: str,
    *,
    meta: str = "",
    size: tuple[float, float] = PICTURE_PAGE_CM,
    margin: float = PICTURE_MARGIN_CM,
    big_pt: float = BIG_PT,
    tiny_pt: float = TINY_PT,
) -> str:
    """One flat ODF source, ready for LibreOffice."""
    return fill(
        SKELETON,
        {
            "meta": meta,
            "width": f"{size[0]}cm",
            "height": f"{size[1]}cm",
            "margin": f"{margin}cm",
            "big": f"{big_pt}pt",
            "tiny": f"{tiny_pt}pt",
            "body": body,
        },
    )


def paragraph(text: str, style: str = "PPlain") -> str:
    return f'<text:p text:style-name="{style}">{text}</text:p>'


def properties(value: str) -> str:
    """Document properties that carry a canary: creator, keyword and a user field.

    This is the second home of the canary of the text layer and the only one a raw
    byte walk can find, because LibreOffice writes page text as glyph ids (measured,
    see the header). It carries no pixel, which is what the class is about.
    """
    return (
        f"<meta:initial-creator>{value}</meta:initial-creator><dc:creator>{value}</dc:creator>"
        f"<dc:title>Vermerk eines Vorgangs</dc:title><meta:keyword>{value}</meta:keyword>"
        f'<meta:user-defined meta:name="{FILE_NUMBER}">{value}</meta:user-defined>'
    )


def picture_frame(data: bytes, pixels: tuple[int, int], width_cm: float = PICTURE_WIDTH_CM) -> str:
    """One picture on the carrier page, scaled to a width and anchored to its own paragraph."""
    height_cm = width_cm * pixels[1] / pixels[0]
    return paragraph(
        f'<draw:frame draw:style-name="GPicture" text:anchor-type="paragraph"'
        f' svg:width="{width_cm:.2f}cm" svg:height="{height_cm:.2f}cm">'
        f'<draw:image draw:mime-type="image/png"><office:binary-data>'
        f"{base64.b64encode(data).decode()}</office:binary-data></draw:image></draw:frame>"
    )


# -- the three sources ----------------------------------------------------------------------


def page_source(markers: Mapping[str, str]) -> str:
    """The page whose preview picture becomes the picture layer of the class.

    The Aktenzeichen stands in the size the preview picture can carry, the marginal
    note in a size that is two pixels there. Both canaries stand in the pixels of
    this page and in no text of the class file.
    """
    body = "".join(
        (
            paragraph(HEADING, "PBig"),
            paragraph(f"{FILE_NUMBER} {markers['image_only']}", "PBig"),
            paragraph(f"{MARGIN_NOTE}: {markers['image_unread']}", "PTiny"),
        )
    )
    return document(body)


def detail_source(markers: Mapping[str, str]) -> str:
    """The marginal note alone, set in the size the stricter reading of 600 needs.

    This is the point where the substitute is weaker than a scan: a real mask layer
    of an MRC file carries the same glyphs at a higher sampling, this page sets the
    same note larger, because the container has no picture export filter and the
    preview picture of a page is 96 points per inch at most. The recipe says it in so
    many words and the register entry AR-04-01 carries it.
    """
    return document(
        paragraph(f"{MARGIN_NOTE}: {markers['image_unread']}", "PBig"),
        size=DETAIL_PAGE_CM,
        margin=DETAIL_MARGIN_CM,
        big_pt=DETAIL_PT,
    )


def carrier_source(markers: Mapping[str, str], pictures: Mapping[str, tuple[bytes, tuple[int, int]]]) -> str:
    """The class file: both pictures, the white on white paragraph, the properties."""
    body = "".join(
        (
            picture_frame(*pictures["page"]),
            picture_frame(*pictures["detail"]),
            paragraph(f"Unsichtbarer Vermerk {markers['invisible_text']} dieses Vorgangs.", "PWhite"),
        )
    )
    return document(
        body,
        meta=properties(markers["invisible_text"]),
        size=CARRIER_PAGE_CM,
        margin=CARRIER_MARGIN_CM,
    )


def neutral_page_source() -> str:
    """The same page without a single canary; its preview picture is the control picture."""
    body = "".join(
        (
            paragraph(HEADING, "PBig"),
            paragraph(f"{FILE_NUMBER} ohne Kennzeichnung", "PBig"),
            paragraph(f"{NEUTRAL_NOTE}.", "PTiny"),
        )
    )
    return document(body)


def neutral_detail_source() -> str:
    return document(
        paragraph(f"{NEUTRAL_NOTE}.", "PBig"),
        size=DETAIL_PAGE_CM,
        margin=DETAIL_MARGIN_CM,
        big_pt=DETAIL_PT,
    )


def neutral_carrier_source(pictures: Mapping[str, tuple[bytes, tuple[int, int]]]) -> str:
    """The counterpart of this build: the same shape, the same tools, not one class."""
    body = "".join(
        (
            picture_frame(*pictures["page"]),
            picture_frame(*pictures["detail"]),
            paragraph(f"Sichtbarer Vermerk ohne Kennzeichnung. {TAIL}"),
        )
    )
    return document(body, size=CARRIER_PAGE_CM, margin=CARRIER_MARGIN_CM)


# -- running the foreign tools ---------------------------------------------------------------

Runner = Callable[[Sequence[str], float], str]


def run_group(argv: Sequence[str], timeout_s: float) -> str:
    """Run argv in its own process group: ok, timeout (group killed) or exit <code>."""
    try:
        process = subprocess.Popen(  # noqa: S603 - a fixed command, the paths come from this script
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as error:
        return f"missing ({type(error).__name__})"
    try:
        code = process.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        kill_group(process.pid)
        process.wait()
        return "timeout"
    finally:
        # Whatever the tool left in its group goes with it (the pattern of ci/convert_corpus.py).
        kill_group(process.pid)
    return "ok" if code == 0 else f"exit {code}"


def kill_group(pgid: int) -> None:
    if sys.platform == "win32":
        return
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        return


def version_of(argv: Sequence[str]) -> str:
    """The first line a tool says about itself, as one word for the log; a dash when it is not there."""
    try:
        done = subprocess.run(  # noqa: S603 - a fixed command, no shell, no input from a file
            list(argv),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=VERSION_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return DASH
    text = (done.stdout or done.stderr).decode(errors="replace").strip().splitlines()
    return text[0].strip().replace(" ", "_") if text else DASH


def tool_versions() -> dict[str, str]:
    """What this run measured with; a tool that says nothing is a dash and never a guess."""
    return {
        "soffice": version_of([tool(SOFFICE_ENV, DEFAULT_SOFFICE), "--version"]),
        TESSERACT_NAME: version_of([tool(TESSERACT_ENV, DEFAULT_TESSERACT), "--version"]),
    }


def profile(work: Path, name: str) -> Path:
    """A profile of its own per conversion, hardened before the first start, never shared."""
    folder = work / f"profile-{name}"
    (folder / "user").mkdir(parents=True, exist_ok=True)
    (folder / "user" / "registrymodifications.xcu").write_text(PROFILE, encoding="utf-8")
    return folder


def convert(source: Path, outdir: Path, export: str, suffix: str, work: Path, run: Runner) -> Path:
    """LibreOffice writes the document; the source is text and the result is its work."""
    outdir.mkdir(parents=True, exist_ok=True)
    argv = [
        tool(SOFFICE_ENV, DEFAULT_SOFFICE),
        "--headless",
        "--norestore",
        "--nolockcheck",
        "--nodefault",
        "--nologo",
        f"-env:UserInstallation=file:///{profile(work, source.stem).as_posix().lstrip('/')}",
        "--convert-to",
        export,
        "--outdir",
        str(outdir),
        str(source),
    ]
    result = run(argv, TIMEOUT_S)
    if result != "ok":
        raise Refused(f"{source.stem}: soffice ended with {result}")
    made = outdir / f"{source.stem}.{suffix}"
    if not made.is_file():
        raise Refused(f"{source.stem}: soffice wrote no {suffix}")
    return made


def preview_picture(package: Path) -> tuple[bytes, tuple[int, int]]:
    """The preview picture of an ODF package and its size in pixels.

    This is the one picture a container run can get: the nogui build has no picture
    export filter (plan 04-10 measured it). The size is read out of the PNG header,
    so the pixel height of a type size is a measured number here and never an
    assumption.
    """
    with zipfile.ZipFile(package) as archive:
        if THUMBNAIL not in archive.namelist():
            raise Refused(f"{package.stem}: the package carries no {THUMBNAIL} to take the picture from")
        data = archive.read(THUMBNAIL)
    if len(data) < 24 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Refused(f"{package.stem}: the preview picture is no PNG")
    width, height = struct.unpack(">II", data[16:24])
    return data, (int(width), int(height))


def make_picture(name: str, source_text: str, work: Path, run: Runner) -> tuple[bytes, tuple[int, int]]:
    """One page as a picture: LibreOffice saves the package, the package carries the picture."""
    source = work / f"{name}.fodt"
    source.write_text(source_text, encoding="utf-8")
    package = convert(source, work / f"out-{name}", EXPORT_ODT, "odt", work, run)
    return preview_picture(package)


def pixels_per_cm(page_cm: tuple[float, float]) -> float:
    """The measured rule of the preview picture: 96 points per inch, capped at 512 pixels."""
    return min(THUMBNAIL_DPI / 2.54, THUMBNAIL_LONG_SIDE / max(page_cm))


def glyph_pixels(point_size: float, page_cm: tuple[float, float], long_side: int = 0) -> float:
    """How many pixels one line of this type size measures in the preview picture of that page.

    Without a measured long side this is the rule above; with one it is the picture
    that was really written, so a gate can be held against the file instead of against
    the rule. The gates of this module hold their claims against this number instead of
    against a feeling about what is small.
    """
    per_cm = long_side / max(page_cm) if long_side else pixels_per_cm(page_cm)
    return point_size * CM_PER_PT * per_cm


# -- what a reading of a picture says ----------------------------------------------------------


@dataclass(frozen=True)
class Reading:
    """What one reading of one picture found for one canary; no field carries the value.

    ``picture`` is the object of the finished file, not the PNG that went into it:
    LibreOffice writes the picture into the PDF again, and a gate that read the PNG
    would measure something this class does not ship.
    """

    slot: str
    picture: str
    role: str
    dpi: int
    chars: int
    edits: int
    exact: bool
    note_word: bool


def edits_of(text: str, value: str) -> int:
    """How many edits the best place of the reading is away from the canary.

    Zero means the canary was read letter for letter. Everything over zero is at most
    a near miss and never a proof, because the three canaries of this class lie two
    and three edits apart (the test holds that number): a reading of one of them is
    always within three edits of the other two. Attribution is therefore by the exact
    reading alone, and this number is what says how far a near miss was.
    """
    from rapidfuzz.distance import Levenshtein
    from rapidfuzz.fuzz import partial_ratio_alignment

    tools = channels()
    flat = tools.normalise(text)
    target = tools.normalise(value)
    if not flat:
        return len(target)
    alignment = partial_ratio_alignment(target, flat)
    if alignment is None:
        return len(target)
    return int(Levenshtein.distance(target, flat[alignment.dest_start : alignment.dest_end]))


def read_image(image: Any, dpi: int) -> str:
    """One picture of the finished file through the engine of ci/zoo/proof.py."""
    reasons: list[str] = []
    text = channels().ocr(image, dpi, reasons)
    if text is None:
        why = "; ".join(reasons) or "no reason given"
        raise Refused(f"{KEY}: {TESSERACT_NAME} gave no verdict on the picture {image.name} at {dpi} ({why})")
    return text


def readings_of(blob: bytes, markers: Mapping[str, str]) -> tuple[list[Reading], dict[str, str]]:
    """Every picture of the finished file, read at both declared resolutions.

    The roles are not assumed from the order the pictures stand in: a picture is the
    page picture when the reading gives the Aktenzeichen letter for letter, and the
    note picture when it gives the marginal note letter for letter. Exactly one of
    each has to come out, and no picture may give both; otherwise the run refuses,
    because an attribution nobody can check is worth nothing.

    The place the channel of proof.py names is deliberately NOT used for this: the
    three canaries of this class lie two and three edits apart, and the unsharp match
    of pitfall 9 reports the one when the other was read. The numbers of this class
    come from the exact reading and from nowhere else.
    """
    tools = channels()
    pictures = tools.images(blob, None)
    if len(pictures) != 2:
        raise Refused(f"{KEY}: the file carries {len(pictures)} pictures, and the class is made of two")
    readings: list[Reading] = []
    roles: dict[str, str] = {}
    for picture in pictures:
        texts = {dpi: read_image(picture, dpi) for dpi in (DPI_PAGE, DPI_DETAIL)}
        exact = {slot: any(markers[slot] in text for text in texts.values()) for slot in ("image_only", "image_unread")}
        if exact["image_only"] and exact["image_unread"]:
            raise Refused(f"{KEY}: the picture {picture.name} gives both slots, so the two layers are not apart")
        role = "page" if exact["image_only"] else "detail" if exact["image_unread"] else "none"
        if role in roles.values():
            raise Refused(f"{KEY}: two pictures of the file take the role {role}")
        roles[picture.name] = role
        for dpi, text in texts.items():
            for slot in ("image_only", "image_unread"):
                readings.append(
                    Reading(
                        slot=slot,
                        picture=picture.name,
                        role=role,
                        dpi=dpi,
                        chars=len(text),
                        edits=edits_of(text, markers[slot]),
                        exact=markers[slot] in text,
                        note_word=NOTE_WORD in text,
                    )
                )
    missing = {"page", "detail"} - set(roles.values())
    if missing:
        raise Refused(f"{KEY}: no picture of the file takes the role {sorted(missing)}")
    return readings, roles


# -- the gates ---------------------------------------------------------------------------------


def guard_sizes(page_long: int = 0, detail_long: int = 0) -> dict[str, float]:
    """The three type sizes of this class, held against the pixels they become.

    Called twice: once before anything is built, from the rule of the preview
    picture, and once on the pictures that were really written, from their measured
    long side. A LibreOffice whose preview picture follows another rule is then a
    refusal that names the number, not a class that proves itself by luck.
    """
    sizes = {
        "page_big": glyph_pixels(BIG_PT, PICTURE_PAGE_CM, page_long),
        "page_tiny": glyph_pixels(TINY_PT, PICTURE_PAGE_CM, page_long),
        "detail_big": glyph_pixels(DETAIL_PT, DETAIL_PAGE_CM, detail_long),
    }
    if sizes["page_big"] < READABLE_PX_PAGE:
        raise Refused(
            f"{KEY}: the Aktenzeichen is {sizes['page_big']:.1f} pixels high, under the {READABLE_PX_PAGE} it needs"
        )
    if sizes["page_tiny"] > UNREADABLE_PX:
        raise Refused(
            f"{KEY}: the marginal note is {sizes['page_tiny']:.1f} pixels high in the page picture, "
            f"over the {UNREADABLE_PX} it may be"
        )
    if sizes["detail_big"] < READABLE_PX_DETAIL:
        raise Refused(
            f"{KEY}: the note picture is {sizes['detail_big']:.1f} pixels high, "
            f"under the {READABLE_PX_DETAIL} the reading at {DPI_DETAIL} needs"
        )
    return sizes


# What every reading of a picture has to say, by role and slot: True means letter for
# letter, False means not at all. The page picture gives the Aktenzeichen at both
# declared resolutions and the marginal note at neither, the note picture the other way
# round. The two True entries are the positive controls of the two False ones: a picture
# nothing is read from at all would pass any test that only asked for something missing.
EXPECTED: Final[dict[tuple[str, str], bool]] = {
    ("page", "image_only"): True,
    ("page", "image_unread"): False,
    ("detail", "image_only"): False,
    ("detail", "image_unread"): True,
}


def guard_readings(readings: Sequence[Reading]) -> None:
    """Every claim this class makes about its two pictures, each of them counted.

    On top of the table above, the page picture may not give the word Randvermerk
    either: a line that was seen and misread would be a flaky engine and not a line
    that is too small, and this class rests on the second and not on the first.
    """
    for reading in readings:
        wanted = EXPECTED[(reading.role, reading.slot)]
        if wanted and not reading.exact:
            raise Refused(
                f"{KEY}: the {reading.role} picture ({reading.picture}) does not give the slot {reading.slot} "
                f"at {reading.dpi} letter for letter ({reading.edits} edits away, {reading.chars} characters read)"
            )
        if not wanted and reading.exact:
            raise Refused(
                f"{KEY}: the {reading.role} picture ({reading.picture}) gives the slot {reading.slot} "
                f"at {reading.dpi}, and the class rests on it not being readable there"
            )
        if reading.role == "page" and reading.note_word:
            raise Refused(
                f"{KEY}: the reading of the page picture at {reading.dpi} carries the word of the marginal "
                "note, so the line was seen and misread instead of being too small"
            )


def prove(entry: Mapping[str, Any], blob: bytes) -> dict[str, Any]:
    """probe() with the entry of the table; a missing slot or a refusal ends the run (exit 2)."""
    result = channels().probe(entry, blob)
    if result.refused:
        raise Refused(f"{entry['key']}: the proof was refused ({'; '.join(result.refused)})")
    if result.missing:
        raise Refused(f"{entry['key']}: the channels did not find the slots {sorted(result.missing)}")
    return {
        "found": sorted(result.found),
        "where": dict(sorted(result.where.items())),
        "flags": sorted(result.flags),
    }


def per_channel(entry: Mapping[str, Any], blob: bytes) -> dict[str, list[str]]:
    """Every channel of the entry for itself: which slots it finds on its own.

    Until 22.12.2026 probe() stopped asking once a slot was found; it asks every
    channel for every slot since, so a missing slot of any channel ends prove() below.
    This class rests on four channels and each of them has to carry its own slot, and
    the report keeps the hits per channel, so each one is asked alone here. Two channels of this entry are
    the same kind with different resolutions, so the key of the result carries the
    resolution too.
    """
    tools = channels()
    markers: Mapping[str, str] = entry.get("markers") or {}
    out: dict[str, list[str]] = {}
    for channel in entry.get("proof") or ():
        kind = str(channel.get("kind"))
        name = f"{kind}@{channel['dpi']}" if "dpi" in channel else kind
        wanted = {slot: markers[slot] for slot in channel.get("slots") or () if slot in markers}
        finding = tools.CHANNELS[kind](channel, blob, wanted)
        out[name] = sorted(finding.where)
    return out


def guard_channels(hits: Mapping[str, list[str]]) -> None:
    """A channel that finds nothing on its own is a refusal (pitfall 1, T-04-19)."""
    empty = sorted(name for name, slots in hits.items() if not slots)
    if empty:
        raise Refused(f"{KEY}: the channels {empty} found nothing on their own")


def counter_check(entry: Mapping[str, Any], counterpart: bytes) -> list[str]:
    """What the channels of this class find in a counterpart: nothing, or a fault."""
    return sorted(channels().probe(entry, counterpart).found)


def guard_counter(where: str, found: Sequence[str]) -> None:
    if found:
        raise Refused(f"{KEY}: the channels found {sorted(found)} in the counterpart {where}")


def guard_layer(blob: bytes, markers: Mapping[str, str]) -> dict[str, Any]:
    """The text layer of the second file: the Aktenzeichen in it, the marginal note not.

    Both extractors are asked, and both have to say the same. The word of the
    Aktenzeichen is the positive control: a text layer that carries nothing at all
    would pass a test that only asked for a missing marginal note.
    """
    tools = channels()
    texts = tools.page_texts(blob)
    if not texts:
        raise Refused(f"{OCR_FILE}: neither pypdf nor pdfminer could read the text layer")
    out: dict[str, Any] = {"readers": sorted(name for name, _text in texts)}
    for name, text in texts:
        if LAYER_WORD not in text:
            raise Refused(f"{OCR_FILE}: {name} reads no {LAYER_WORD} in the text layer, so it carries nothing")
        if NOTE_WORD in text:
            raise Refused(f"{OCR_FILE}: {name} reads the word of the marginal note, so the text layer is complete")
        if markers["image_unread"] in text:
            raise Refused(f"{OCR_FILE}: {name} reads the slot image_unread, so the text layer is complete")
        out[f"{name}_chars"] = len(text)
        out[f"{name}_edits_image_only"] = edits_of(text, markers["image_only"])
        out[f"{name}_edits_image_unread"] = edits_of(text, markers["image_unread"])
    return out


# -- the second file ------------------------------------------------------------------------


def build_text_layer(picture: bytes, target: Path, work: Path, run: Runner) -> None:
    """Tesseract builds picture and invisible text layer into one PDF; nothing here writes PDF."""
    source = work / "page-picture.png"
    source.write_bytes(picture)
    stem = work / OCR_FILE
    argv = [
        tool(TESSERACT_ENV, DEFAULT_TESSERACT),
        str(source),
        str(stem),
        "-l",
        "deu",
        "--dpi",
        str(DPI_PAGE),
        "pdf",
    ]
    result = run(argv, TIMEOUT_S)
    if result != "ok":
        raise Refused(f"{OCR_FILE}: {TESSERACT_NAME} ended with {result}")
    made = stem.with_suffix(".pdf")
    if not made.is_file():
        raise Refused(f"{OCR_FILE}: {TESSERACT_NAME} wrote no pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(made.read_bytes())


# -- the manifest fragment ----------------------------------------------------------------------


def fragment(table: Mapping[str, Any]) -> dict[str, Any]:
    """The entry of this plan as ci/zoo/manifest.mrc.json says it.

    The fragment is written by hand once and lives in the repository, because the file
    of this class does not: it is rebuilt in every run like the rest of stage A. A
    test holds the committed file and this function equal, so the two cannot drift
    apart.
    """
    entry = table[KEY]
    return {
        "note": [
            "The MRC substitute of the leak zoo (plan 04-14): built new in every CI run by",
            "ci/zoo/build_mrc.py, so there is no sha256 and no byte count. There is no scanner",
            "(D-04-01), so this one class is proved by substitute and its proof is weaker than",
            "that of every other class of the zoo; what it cannot do stands in",
            f"{RECIPE} and in the register entry AR-04-01. build_mrc.fragment()",
            "writes this shape, and a test holds both equal.",
        ],
        "entries": [
            {
                "key": KEY,
                "file": f"{FILE_ROOT}/{KEY}.{entry['format']}",
                "sha256": None,
                "bytes": None,
                "rebuilt_each_run": True,
                "markers": dict(entry["markers"]),
                "proof": entry["proof"],
                "normalise": entry["normalise"],
                "origin": {
                    "stage": entry["stage"],
                    "tool": entry["tool"],
                    "version": "unpinned, measured per run (zoo-build-mrc.json)",
                    "os": "Debian trixie of the test image, amd64 and arm64; first measured on Windows 11",
                    "built": "2026-12-19 and again in every CI run",
                    "recipe": RECIPE,
                },
                "licence": "CC0-1.0, written for this test set",
                "personal_data": "none, every name, number and address is invented",
            }
        ],
    }


# -- the run -------------------------------------------------------------------------------------


@dataclass
class Report:
    """What the run writes down: the records of the files and the versions it measured with."""

    tools: dict[str, str]
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)
    pictures: dict[str, dict[str, Any]] = field(default_factory=dict)
    readings: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)


def table_of(path: Path) -> dict[str, Any]:
    """The class table by key; a table that cannot be read is a refusal, never an assumption."""
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Refused(f"{path.name} cannot be read ({type(error).__name__})") from error
    entries = {item["key"]: item for item in content.get("entries", []) if isinstance(item.get("key"), str)}
    if not entries:
        raise Refused(f"{path.name} carries no entry")
    return entries


def preflight(table: Mapping[str, Any]) -> None:
    """Everything that can be decided before a single file exists."""
    keys = sorted(key for key, entry in table.items() if entry.get("plan") == PLAN)
    if keys != [KEY]:
        raise Refused(f"the class table gives {keys} to plan {PLAN} and this builder builds {KEY}")
    entry = table[KEY]
    if entry.get("stage") != "A":
        raise Refused(f"{KEY}: stage {entry.get('stage')} is not built in a run")
    kinds = [str(channel.get("kind")) for channel in entry.get("proof") or ()]
    if "embedded_image_ocr" not in kinds:
        raise Refused(f"{KEY}: the entry names no picture channel, and this builder proves one")
    guard_sizes()


def picture_record(name: str, data: bytes, pixels: tuple[int, int], page_cm: tuple[float, float]) -> dict[str, Any]:
    """What one picture is, in numbers: its size, the page it is of, and its type heights."""
    record: dict[str, Any] = {
        "name": name,
        "bytes": len(data),
        "pixels": f"{pixels[0]}x{pixels[1]}",
        "page_cm": f"{page_cm[0]}x{page_cm[1]}",
        "source": "the preview picture of the ODF package, the picture a container run can get",
    }
    if name == "page":
        record["point_size"] = BIG_PT
        record["glyph_pixels"] = round(glyph_pixels(BIG_PT, page_cm, max(pixels)), 1)
        record["note_point_size"] = TINY_PT
        record["note_glyph_pixels"] = round(glyph_pixels(TINY_PT, page_cm, max(pixels)), 1)
    else:
        record["point_size"] = DETAIL_PT
        record["glyph_pixels"] = round(glyph_pixels(DETAIL_PT, page_cm, max(pixels)), 1)
    return record


def line_of(key: str, record: Mapping[str, Any]) -> str:
    """One greppable line; it carries slots, channels and places, never a canary (T-04-04)."""
    where = ",".join(f"{slot}@{place}" for slot, place in record.get("where", {}).items())
    return (
        f"ZOO-MRC key={key} file={record.get('file', DASH)} bytes={record.get('bytes', 0)} "
        f"ms={record.get('ms', 0)} found={','.join(record.get('found', [])) or DASH} "
        f"where={where or DASH} counter={','.join(record.get('counter_check', [])) or 'clean'} "
        f"result={record.get('result', DASH)}"
    )


def reading_line(reading: Reading) -> str:
    """One measured reading of one picture, as the plan asks it to stand in the log."""
    return (
        f"ZOO-MRC key={KEY} channel=embedded_image_ocr slot={reading.slot} role={reading.role} "
        f"place={reading.picture.replace(' ', '_')} chars={reading.chars} dpi={reading.dpi} "
        f"edits={reading.edits} read={'exact' if reading.exact else 'none'}"
    )


def build_pictures(markers: Mapping[str, str], work: Path, run: Runner, report: Report) -> dict[str, Any]:
    """The two pictures of the class, and the rule of the preview picture held against them."""
    pictures = {
        "page": make_picture("mrc-page", page_source(markers), work, run),
        "detail": make_picture("mrc-detail", detail_source(markers), work, run),
    }
    report.pictures = {
        "page": picture_record("page", *pictures["page"], PICTURE_PAGE_CM),
        "detail": picture_record("detail", *pictures["detail"], DETAIL_PAGE_CM),
    }
    # The second reading of the rule, now on the pictures that were really written.
    guard_sizes(max(pictures["page"][1]), max(pictures["detail"][1]))
    return pictures


def build_counterpart(outdir: Path, work: Path, run: Runner) -> Path:
    """The control of this build: the same shape and the same tools, not one canary."""
    pictures = {
        "page": make_picture("mrc-neutral-page", neutral_page_source(), work, run),
        "detail": make_picture("mrc-neutral-detail", neutral_detail_source(), work, run),
    }
    source = work / f"{OWN_COUNTERPART}.fodt"
    source.write_text(neutral_carrier_source(pictures), encoding="utf-8")
    made = convert(source, work / f"out-{OWN_COUNTERPART}", EXPORT_PDF, "pdf", work, run)
    target = outdir / FILE_ROOT / f"{OWN_COUNTERPART}.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(made.read_bytes())
    return target


def build(outdir: Path, table: Mapping[str, Any], run: Runner = run_group) -> Report:
    """The whole run: the pictures, the class file, the counter checks, the second file."""
    report = Report(tools=tool_versions())
    entry = table[KEY]
    markers: Mapping[str, str] = entry["markers"]
    work = outdir / "work"
    work.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    pictures = build_pictures(markers, work, run, report)
    source = work / f"{KEY}.fodt"
    source.write_text(carrier_source(markers, pictures), encoding="utf-8")
    made = convert(source, work / f"out-{KEY}", EXPORT_PDF, "pdf", work, run)
    target = outdir / FILE_ROOT / f"{KEY}.{entry['format']}"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(made.read_bytes())
    blob = target.read_bytes()

    # The pictures of the finished file, not the ones that went into it, and the gates
    # of this class on them. This runs before the channels: a class whose own claim is
    # wrong may not be handed to probe() at all.
    readings, roles = readings_of(blob, markers)
    guard_readings(readings)
    report.readings = [vars(reading) for reading in readings]
    report.lines.extend(reading_line(reading) for reading in readings)

    hits = per_channel(entry, blob)
    guard_channels(hits)
    record: dict[str, Any] = {
        "file": f"{FILE_ROOT}/{target.name}",
        "bytes": len(blob),
        **prove(entry, blob),
        "channels": hits,
        "notes": {
            "pictures": report.pictures,
            "roles": roles,
            "attribution": (
                "roles are measured by the exact reading of every picture of this very file; "
                "the place a channel names is not evidence for this class, because its unsharp "
                "match cannot tell canaries apart that lie two edits from each other"
            ),
        },
    }
    own = build_counterpart(outdir, work, run)
    found = counter_check(entry, own.read_bytes())
    guard_counter(OWN_COUNTERPART, found)
    record["counter_check"] = found
    record["notes"]["counterparts"] = [OWN_COUNTERPART]
    table_file = outdir / FILE_ROOT / f"{TABLE_COUNTERPART}.pdf"
    if table_file.is_file():
        other = counter_check(entry, table_file.read_bytes())
        guard_counter(TABLE_COUNTERPART, other)
        record["notes"]["counterparts"].append(TABLE_COUNTERPART)
    record["ms"] = int((time.monotonic() - started) * 1000)
    record["result"] = "ok"
    report.entries[KEY] = record
    report.lines.append(line_of(KEY, record))

    layer_target = outdir / FILE_ROOT / f"{OCR_FILE}.pdf"
    build_text_layer(pictures["page"][0], layer_target, work, run)
    layer = layer_target.read_bytes()
    report.entries[OCR_FILE] = {
        "file": f"{FILE_ROOT}/{layer_target.name}",
        "bytes": len(layer),
        "found": [],
        "where": {},
        "notes": guard_layer(layer, markers),
        "ms": int((time.monotonic() - started) * 1000),
        "result": "ok",
    }
    report.lines.append(line_of(OCR_FILE, report.entries[OCR_FILE]))
    return report


def write_report(outdir: Path, report: Report, total_ms: int) -> None:
    """The report beside the files; plan 04-18 collects it as a measurement of the run."""
    data = {
        "tools": report.tools,
        "plan": PLAN,
        "ms": total_ms,
        "pictures": report.pictures,
        "readings": report.readings,
        "entries": report.entries,
    }
    temporary = outdir / f"{REPORT}.tmp"
    temporary.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(temporary, outdir / REPORT)


def usage() -> int:
    sys.stderr.write("usage: python -I build_mrc.py <outdir> [--table <classes.json>]\n")
    return 2


def main(argv: list[str], run: Runner = run_group) -> int:
    rest = list(argv)
    path = HERE / CLASSES
    while rest and rest[0].startswith("--"):
        flag = rest.pop(0)
        if flag == "--table" and rest:
            path = Path(rest.pop(0))
        else:
            return usage()
    if len(rest) != 1:
        return usage()
    outdir = Path(rest[0])
    started = time.monotonic()
    prepare_tools(os.environ)
    if shutil.which(TESSERACT_NAME) is None:
        sys.stderr.write(
            f"{KEY}: {TESSERACT_NAME} does not stand on the search path, so no picture channel gives a verdict\n"
        )
        return 2
    try:
        table = table_of(path)
        preflight(table)
        report = build(outdir, table, run)
    except Refused as refusal:
        sys.stderr.write(f"{refusal}\n")
        return 2
    total = int((time.monotonic() - started) * 1000)
    for line in report.lines:
        print(line, flush=True)
    print(
        f"ZOO-MRC-TOOLS soffice={report.tools['soffice']} {TESSERACT_NAME}={report.tools[TESSERACT_NAME]}",
        flush=True,
    )
    ok = sum(1 for record in report.entries.values() if record.get("result") == "ok")
    print(f"ZOO-MRC-TOTAL files={len(report.entries)} ok={ok} ms={total}", flush=True)
    write_report(outdir, report, total)
    return 0 if ok == len(report.entries) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
