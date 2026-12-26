"""Every leak class of the zoo proves itself through its own channels (plan 04-07).

Word writes other rsid values, another docId and new timestamps on every save,
so byte equality is no proof (patterns 2 and 4 of 04-RESEARCH.md). The proof is:
the marker is findable through exactly the channel its class names, and the same
channel finds nothing in the file of the same build that carries no class.

Two kinds of test live here, and the first is the reason for the second:

    the channel tests   ci/zoo/proof.py against files this module builds in
                        tmp_path from the primitives of ci/make_index_fixtures.py
                        (phase 3, deliberately of another origin). Every channel
                        has a hit test and a counter check, because a channel
                        that always reports is no proof.
    the entry tests     one test per entry of ci/zoo/classes.json, driven by the
                        table and never by a list in this file. An entry whose
                        producing plan has not delivered yet is skipped with a
                        reason that -rs shows; no file is ever invented.

The markers carry the canary PIIKANARIE7Q4XZ9, so an assert that printed one
would put it into a public job log (T-04-04, pitfall 11). Every assert here
carries a truth value on its line and names a marker only through fingerprint();
leaky_zoo_asserts() holds that rule over this file as an AST gate with a self
test. No import of pii_redaction_backend, pymupdf or pikepdf stands here either:
tests/test_zoo_independence.py is the gate over that, and the intake limits are
read from their source instead of imported.
"""

import ast
import contextlib
import functools
import importlib.util
import io
import json
import os
import zipfile
import zlib
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests import zoo_engine
from tests.conftest import CI_ROOT, REPO_ROOT, ci_module
from tests.zoo_markers import classes, fingerprint, marker

THIS_FILE = Path(__file__)
# ci/ through the place sandbox.yml names, never through the repository root:
# in the image there is no repository root, and a path below it is right by
# accident only (see CI_ROOT in tests/conftest.py).
ZOO = CI_ROOT / "zoo"
PROOF = ZOO / "proof.py"
BUILDER = CI_ROOT / "make_index_fixtures.py"
FRAGMENTS = "manifest.*.json"
# The named open findings: classes whose table entry promises a slot to a channel that cannot
# find it. They carry no entry, and their reason is measured below on every run.
FINDINGS = "open_findings.json"
# Where the files of stage A stand in CI; the fragments name them relative to it (plan 04-10).
ZOO_ENV = "PII_ZOO"
# The limits of the intake, read from the source and never imported (independence gate).
LIMITS = REPO_ROOT / "backend" / "src" / "pii_redaction_backend" / "intake" / "limits.py"


@functools.cache
def proof() -> ModuleType:
    """ci/zoo/proof.py as a module, loaded once per session."""
    spec = importlib.util.spec_from_file_location("ci_zoo_proof", PROOF)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def builder() -> ModuleType:
    """The fixture primitives of phase 3: raw PDF objects, ZIP packing, the stroke font."""
    return ci_module("make_index_fixtures")


def limit(name: str) -> int:
    """One limit of intake/limits.py, read from its source: no product import stands here."""
    values: dict[str, int] = {}
    for node in ast.parse(LIMITS.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            with contextlib.suppress(ValueError, KeyError):
                values[node.target.id] = eval_int(node.value, values)
    return values[name]


def eval_int(node: ast.expr, known: dict[str, int]) -> int:
    """A constant of limits.py: a number, a known name or a product of both."""
    if isinstance(node, ast.Constant) and isinstance(node.value, int):
        return node.value
    if isinstance(node, ast.Name):
        return known[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        return eval_int(node.left, known) * eval_int(node.right, known)
    raise ValueError("limits.py holds a shape this reader does not know")


# -- the rule over this file -----------------------------------------------------------------


def _mentions_marker(node: ast.AST) -> bool:
    """Whether an expression uses a marker other than through fingerprint()."""
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "fingerprint":
        return False
    if isinstance(node, ast.Name) and node.id in ("marker", "markers", "classes", "CANARY"):
        return True
    return any(_mentions_marker(child) for child in ast.iter_child_nodes(node))


def leaky_zoo_asserts(source: str) -> list[int]:
    """Lines of asserts whose test or message could print a marker in the clear."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Assert)
        and (_mentions_marker(node.test) or (node.msg is not None and _mentions_marker(node.msg)))
    ]


def test_the_assert_gate_fires_on_a_plain_marker_and_passes_this_file() -> None:
    forged = (
        "def t(marker):\n    assert marker in data\n    assert ok, f'{marker}'\n"
        "    assert ok, fingerprint(marker('a', 'b'))\n    assert classes()['k']['markers']\n"
    )

    fired = leaky_zoo_asserts(forged)
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert fired == [2, 3, 5]
    assert clean == []


def test_no_marker_of_the_table_stands_in_the_clear_in_this_module() -> None:
    source = THIS_FILE.read_text(encoding="utf-8")
    every = [value for entry in classes().values() for value in entry["markers"].values()]

    here = sorted({fingerprint(value) for value in every if value in source})
    # Positive control of the search: the table itself carries every one of them.
    table = sorted({fingerprint(value) for value in every if value in (ZOO / "classes.json").read_text("utf-8")})

    assert here == []
    assert len(table) == len(set(every))


# -- what the files of the channel tests are made of -------------------------------------------

XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
W_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def wrapped(text: str) -> str:
    """One Word paragraph with the text in a single run."""
    return f"{XML_HEAD}<w:document {W_NS}><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>"


def torn(text: str) -> str:
    """The same text in one run per letter, with a spell check mark in between (pitfall 3)."""
    return "".join(f'<w:p><w:r><w:t>{char}</w:t></w:r><w:proofErr w:type="spellStart"/></w:p>' for char in text)


def zipped(parts: list[tuple[str, str | bytes]]) -> bytes:
    return builder()._zip(parts)


def chart_docx() -> bytes:
    """A DOCX whose chart part and whose embedded workbook each carry one marker."""
    workbook = zipped(
        [
            ("[Content_Types].xml", XML_HEAD + "<Types/>"),
            (
                "xl/sharedStrings.xml",
                f"{XML_HEAD}<sst><si><t>{marker('docx_chart_cache', 'embedded_xlsx')}</t></si></sst>",
            ),
        ]
    )
    return zipped(
        [
            ("word/document.xml", wrapped("Vermerk ohne Marker")),
            (
                "word/charts/chart1.xml",
                (
                    f"{XML_HEAD}<c:chartSpace><c:pt><c:v>{marker('docx_chart_cache', 'chart_xml')}"
                    "</c:v></c:pt></c:chartSpace>"
                ),
            ),
            ("word/embeddings/Mappe1.xlsx", workbook),
            # A part the channel of this class does not name: a marker here is no hit of it.
            ("word/footer9.xml", wrapped(marker("docx_glossary", "glossary"))),
        ]
    )


def neutral_docx() -> bytes:
    """The counterpart of the same build: its marker stands in the body and nowhere else."""
    return zipped(
        [
            ("word/document.xml", wrapped(f"Vermerk {marker('neutral_docx', 'body_text')}")),
            ("word/charts/chart1.xml", f"{XML_HEAD}<c:chartSpace><c:pt><c:v>Umsatz</c:v></c:pt></c:chartSpace>"),
        ]
    )


def textbox_docx() -> bytes:
    """One marker whole and one torn into runs, both in word/document.xml."""
    body = (
        f"{XML_HEAD}<w:document {W_NS}><w:body><w:p><w:r>"
        f"<w:t>{marker('docx_textbox_fallback', 'fallback')}</w:t></w:r></w:p>"
        + torn(marker("docx_textbox_fallback", "choice"))
        + "</w:body></w:document>"
    )
    return zipped([("word/document.xml", body)])


def nested_docx(depth: int) -> bytes:
    """A package whose embedded workbook carries the next one, depth times over."""
    inner = zipped([("xl/sharedStrings.xml", f"{XML_HEAD}<sst/>")])
    for _ in range(depth):
        inner = zipped([("word/embeddings/Mappe1.xlsx", inner)])
    return inner


def fat_docx(tmp_path: Path, declared: int) -> bytes:
    """A package with one member of declared bytes, written in blocks so nothing is held in memory."""
    path = tmp_path / "fat.docx"
    block = b"\x00" * (1024 * 1024)
    with (
        zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive,
        archive.open("word/charts/chart1.xml", "w") as member,
    ):
        for _ in range(declared // len(block)):
            member.write(block)
    return path.read_bytes()


def slipping_docx() -> bytes:
    """A package that names a member outside itself (zip slip)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../word/charts/chart1.xml", wrapped("nothing"))
    return buffer.getvalue()


def conditional_odt() -> bytes:
    """Both branches of a conditional text and a hidden paragraph, each with its own marker."""
    content = (
        f'{XML_HEAD}<office:document-content xmlns:office="urn:office" xmlns:text="urn:text"><office:body>'
        f'<text:p><text:conditional-text text:string-value-if-true="'
        f'{marker("odt_conditional_text", "condition_true")}" text:string-value-if-false="'
        f'{marker("odt_conditional_text", "condition_false")}"/></text:p>'
        f'<text:p text:style-name="Hidden">{marker("odt_conditional_text", "hidden_paragraph")}</text:p>'
        "</office:body></office:document-content>"
    )
    return zipped(
        [
            ("mimetype", "application/vnd.oasis.opendocument.text"),
            ("content.xml", content),
            ("styles.xml", f"{XML_HEAD}<office:document-styles/>"),
            ("meta.xml", f"{XML_HEAD}<office:document-meta/>"),
        ]
    )


def meta_odt(thumbnail: bytes) -> bytes:
    """The marker in meta.xml and a second one that stands in the preview image as pixels."""
    meta = (
        f'{XML_HEAD}<office:document-meta xmlns:office="urn:office" xmlns:meta="urn:meta" xmlns:dc="urn:dc">'
        f"<office:meta><dc:creator>{marker('odt_meta_thumbnail', 'meta_creator')}</dc:creator></office:meta>"
        "</office:document-meta>"
    )
    return zipped(
        [
            ("mimetype", "application/vnd.oasis.opendocument.text"),
            ("content.xml", f"{XML_HEAD}<office:document-content/>"),
            ("meta.xml", meta),
            ("Thumbnails/thumbnail.png", thumbnail),
        ]
    )


def neutral_odt() -> bytes:
    return zipped(
        [
            ("mimetype", "application/vnd.oasis.opendocument.text"),
            (
                "content.xml",
                (
                    f'{XML_HEAD}<office:document-content xmlns:office="urn:office" xmlns:text="urn:text">'
                    f"<office:body><text:p>{marker('neutral_odt', 'body_text')}</text:p></office:body>"
                    "</office:document-content>"
                ),
            ),
            ("styles.xml", f"{XML_HEAD}<office:document-styles/>"),
            ("meta.xml", f"{XML_HEAD}<office:document-meta/>"),
        ]
    )


# The word the block letter case of phase 3 carries in front of its marker; the container
# measurement of 03-15 read it with no edit at all, so the stroke font is proved readable.
BITMAP_WORD = "MERKZEICHEN "


def stroke_image(text: str) -> tuple[int, int, bytes]:
    """Pixels of the text in the stroke font of phase 3: no font of the system is needed."""
    return builder().block_pixels(text)


def png_of(text: str) -> bytes:
    """A grey PNG of the text in the stroke font, with the word phase 3 measured in front of it."""
    width, height, pixels = stroke_image(f"{BITMAP_WORD}{text}")
    return builder()._png(width, height, pixels)


def image_docx(png: bytes) -> bytes:
    return zipped([("word/document.xml", wrapped("Bild")), ("word/media/image1.png", png)])


# -- the PDF files of the channel tests ---------------------------------------------------------


def mixed_pdf() -> bytes:
    """One marker in an uncompressed content stream, a second in a compressed object stream."""
    make = builder()
    objstm = make._stream(
        zlib.compress(b"Vermerk " + marker("pdf_struct_objstm", "stream_text").encode(), 9),
        b"/Type /ObjStm /N 0 /First 0 /Filter /FlateDecode",
    )
    content = make.HEAD + make._text(72, 600, f"Vermerk {marker('pdf_struct_plain', 'stream_text')}")
    return make._page_pdf(content, extra=(objstm,))


def plain_pdf(text: str) -> bytes:
    make = builder()
    return make._page_pdf(make.HEAD + make._text(72, 600, text))


def neutral_pdf() -> bytes:
    return plain_pdf(f"Vermerk {marker('neutral_pdf', 'body_text')}")


def encrypted_pdf() -> bytes:
    """The same build, encrypted with an empty user password, as qpdf writes it (Z18)."""
    from pypdf import PdfWriter

    writer = PdfWriter(clone_from=io.BytesIO(plain_pdf(f"Vermerk {marker('pdf_struct_encrypted', 'stream_text')}")))
    writer.encrypt("", algorithm="AES-256")
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def struct_pdf() -> bytes:
    """A structure tree with an alternative text and a heading, a page label prefix and a named destination."""
    make = builder()
    return make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"),
        catalog=(
            b"/StructTreeRoot 6 0 R /PageLabels << /Nums [0 << /P "
            + make._ansi(marker("pdf_page_labels", "page_label"))
            + b" /S /D >>] >> /Names << /Dests 9 0 R >> "
        ),
        extra=(
            b"<< /Type /StructTreeRoot /K [7 0 R] >>",
            b"<< /Type /StructElem /S /Document /P 6 0 R /K [8 0 R] >>",
            b"<< /Type /StructElem /S /Figure /P 7 0 R /Alt "
            + make._ansi(marker("pdf_structtree", "alt_text"))
            + b" /ActualText "
            + make._ansi(marker("pdf_structtree", "heading"))
            + b" /Pg 3 0 R >>",
            b"<< /Names [" + make._ansi(marker("pdf_named_dests", "dest_name")) + b" [3 0 R /XYZ 0 800 0]] >>",
        ),
    )


def overlay_pdf() -> bytes:
    """A black bar over text whose marker is torn by a position jump: one extractor reads it, the other not."""
    make = builder()
    value = marker("pdf_overlay", "covered_text")
    content = (
        make.HEAD
        + b"0 0 0 rg 70 594 300 20 re f\n"
        + b"BT /F1 12 Tf 72 600 Td "
        + make._ansi(value[:4])
        + b" Tj 24 0 Td "
        + make._ansi(value[4:])
        + b" Tj ET\n"
    )
    return make._page_pdf(content)


def glyph_pdf() -> bytes:
    """A kerning jump inside the marker: both extractors put a space into it (spike 5.2)."""
    make = builder()
    value = marker("pdf_rare_glyphs", "glyph_run")
    shown = b"[" + make._ansi(value[:4]) + b" -200 " + make._ansi(value[4:]) + b"] TJ"
    return make._page_pdf(make.HEAD + b"BT /F1 12 Tf 72 600 Td " + shown + b" ET\n")


def incremental_pdf() -> bytes:
    """An incremental update replaces the body; only the state up to the first %%EOF carries the marker."""
    make = builder()
    old = make._page_pdf(make.HEAD + make._text(72, 600, f"Entwurf {marker('pdf_incremental', 'old_revision')}"))
    previous = int(old[old.rindex(b"startxref") + len(b"startxref") :].split()[0])
    out = bytearray(old)
    offset = len(out)
    out += b"5 0 obj\n" + make._stream(make.HEAD + make._text(72, 600, "Endfassung")) + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 1\n0000000000 65535 f \n5 1\n" + f"{offset:010d} 00000 n \n".encode()
    out += b"trailer\n<< /Size 6 /Root 1 0 R /Prev " + str(previous).encode() + b" >>\n"
    out += b"startxref\n" + str(xref).encode() + b"\n%%EOF\n"
    return bytes(out)


def rewritten(pdf: bytes) -> bytes:
    """The same file written out in full: the second revision is gone (pitfall 10)."""
    from pypdf import PdfWriter

    buffer = io.BytesIO()
    PdfWriter(clone_from=io.BytesIO(pdf)).write(buffer)
    return buffer.getvalue()


def image_pdf(text: str) -> bytes:
    """A grey image XObject whose pixels spell the text, placed 1:1 at 300 dpi."""
    make = builder()
    width, height, pixels = stroke_image(text)
    image = make._image_object(width, height, pixels, b"/DeviceGray")
    return make._image_page(width, height, image, scale=make.PT_PER_PX_300)


def jpeg_pdf() -> bytes:
    """An image XObject with /DCTDecode: the channel hands the payload on, it decodes nothing."""
    make = builder()
    payload = b"\xff\xd8\xff\xe0\x00\x10JFIF" + bytes(range(64)) + b"\xff\xd9"
    entries = (
        b"/Type /XObject /Subtype /Image /Width 8 /Height 8 /ColorSpace /DeviceGray "
        b"/BitsPerComponent 8 /Filter /DCTDecode"
    )
    image = b"<< " + entries + b" /Length " + str(len(payload)).encode() + b" >>\nstream\n" + payload + b"\nendstream"
    return make._image_page(8, 8, image, scale=1.0)


# -- zip_member_raw ----------------------------------------------------------------------------


def test_zip_member_raw_finds_the_named_part_and_the_embedded_workbook() -> None:
    result = proof().probe(classes()["docx_chart_cache"], chart_docx())

    assert sorted(result.found) == ["chart_xml", "embedded_xlsx"]
    assert result.where["chart_xml"] == "zip_member_raw:word/charts/chart1.xml"
    assert result.where["embedded_xlsx"] == "zip_member_raw:word/embeddings/Mappe1.xlsx!xl/sharedStrings.xml"
    assert sorted(result.missing) == []
    assert result.refused == ()


def test_zip_member_raw_does_not_count_a_marker_in_a_part_the_channel_does_not_name() -> None:
    # word/footer9.xml of the same package carries the marker of the glossary class.
    result = proof().probe(classes()["docx_glossary"], chart_docx())

    assert sorted(result.found) == []
    assert sorted(result.missing) == ["glossary"]


def test_zip_member_raw_reports_a_marker_that_only_the_removed_marks_reveal() -> None:
    result = proof().probe(classes()["docx_textbox_fallback"], textbox_docx())

    assert sorted(result.found) == ["choice", "fallback"]
    assert "split_runs" in result.flags


def test_a_whole_marker_is_no_split_run() -> None:
    # Positive control of the flag: the same channel on a package without torn runs.
    result = proof().probe(classes()["neutral_docx"], neutral_docx())

    assert sorted(result.found) == ["body_text"]
    assert "split_runs" not in result.flags


def test_zip_member_raw_stops_at_the_depth_limit_instead_of_unpacking_a_bomb() -> None:
    module = proof()
    deep = module.probe(classes()["docx_chart_cache"], nested_docx(module.MAX_DEPTH + 2))
    shallow = module.probe(classes()["docx_chart_cache"], nested_docx(1))

    assert any("depth" in reason for reason in deep.refused)
    # Positive control: one level of nesting is read, so the refusal is the limit and not the recursion.
    assert not any("depth" in reason for reason in shallow.refused)


def test_zip_member_raw_refuses_a_member_over_the_size_limit_of_the_intake(tmp_path: Path) -> None:
    module = proof()
    assert limit("ZIP_MAX_MEMBER_BYTES") == module.MAX_MEMBER_BYTES

    fat = module.probe(classes()["docx_chart_cache"], fat_docx(tmp_path, module.MAX_MEMBER_BYTES + 1024 * 1024))

    assert any("size" in reason for reason in fat.refused)
    assert sorted(fat.found) == []


def test_zip_member_raw_refuses_a_member_name_that_leaves_the_package() -> None:
    result = proof().probe(classes()["docx_chart_cache"], slipping_docx())

    assert any("name" in reason for reason in result.refused)
    assert sorted(result.found) == []


def test_zip_member_raw_refuses_what_is_no_container_at_all() -> None:
    result = proof().probe(classes()["docx_chart_cache"], b"%PDF-1.7\nnot a package\n%%EOF\n")

    assert result.refused != ()
    assert sorted(result.found) == []


def test_the_channel_of_a_docx_class_finds_nothing_in_the_neutral_package() -> None:
    blob = neutral_docx()
    chart = proof().probe(classes()["docx_chart_cache"], blob)
    textbox = proof().probe(classes()["docx_textbox_fallback"], blob)
    neutral = proof().probe(classes()["neutral_docx"], blob)

    assert sorted(chart.found) == []
    assert sorted(textbox.found) == []
    # Positive control: the counterpart really was built and really carries a canary of its own.
    assert sorted(neutral.found) == ["body_text"]


# -- odf_content_raw ---------------------------------------------------------------------------


def test_odf_content_raw_finds_both_branches_and_the_hidden_paragraph() -> None:
    result = proof().probe(classes()["odt_conditional_text"], conditional_odt())

    assert sorted(result.found) == ["condition_false", "condition_true", "hidden_paragraph"]
    assert set(result.where.values()) == {"odf_content_raw:content.xml"}


def test_odf_content_raw_reads_meta_xml_as_well() -> None:
    result = proof().probe(classes()["odt_meta_thumbnail"], meta_odt(png_of("VORSCHAU OHNE MARKER")))

    assert "meta_creator" in result.found
    assert result.where["meta_creator"] == "odf_content_raw:meta.xml"


def test_the_channel_of_an_odt_class_finds_nothing_in_the_neutral_package() -> None:
    conditional = proof().probe(classes()["odt_conditional_text"], neutral_odt())
    neutral = proof().probe(classes()["neutral_odt"], neutral_odt())

    assert sorted(conditional.found) == []
    # Positive control: the counterpart really was built and really carries a canary.
    assert sorted(neutral.found) == ["body_text"]


# -- pdf_raw_stream ----------------------------------------------------------------------------


def test_pdf_raw_stream_finds_the_marker_compressed_and_uncompressed_in_one_file() -> None:
    blob = mixed_pdf()
    plain = proof().probe(classes()["pdf_struct_plain"], blob)
    objstm = proof().probe(classes()["pdf_struct_objstm"], blob)

    assert sorted(plain.found) == ["stream_text"]
    assert plain.where["stream_text"] == "pdf_raw_stream:raw"
    assert sorted(objstm.found) == ["stream_text"]
    assert objstm.where["stream_text"].startswith("pdf_raw_stream:stream ")


def test_pdf_raw_stream_decrypts_an_empty_user_password_and_says_so() -> None:
    blob = encrypted_pdf()
    raw = proof().raw_hit(blob, marker("pdf_struct_encrypted", "stream_text"))
    result = proof().probe(classes()["pdf_struct_encrypted"], blob)

    # Positive control of the fixture: without decryption the bytes carry nothing.
    assert raw == (False, False)
    assert sorted(result.found) == ["stream_text"]
    assert "decrypted" in result.flags


def test_the_raw_stream_channel_finds_nothing_in_the_neutral_pdf() -> None:
    blob = neutral_pdf()
    plain = proof().probe(classes()["pdf_struct_plain"], blob)
    encrypted = proof().probe(classes()["pdf_struct_encrypted"], blob)
    neutral = proof().probe(classes()["neutral_pdf"], blob)

    assert sorted(plain.found) == []
    assert sorted(encrypted.found) == []
    assert "decrypted" not in encrypted.flags
    # Positive control: the counterpart really was built and really carries a canary of its own.
    assert sorted(neutral.found) == ["body_text"]


# -- the filters of a stream (quick 261223-kxs) --------------------------------------------------
#
# Measured 23.12.2026 on 23 real files of the public corpus: the only streams the raw reader
# passed over were pictures (31 DCTDecode streams in 14 files, 5 CCITTFaxDecode in 2). The
# text filters of ISO 32000-1, 7.4 are read since: ASCIIHex, ASCII85, LZW, RunLength, chains
# of them, and the predictors of Flate and LZW. A picture is known by its filter name and is
# never a refusal (14 of 23 real files would otherwise be invalid); a stream that is damaged,
# too large, or packed in a way this reader cannot take off is a refusal of the channel,
# never a quiet "nothing found". The counter reader of every packed fixture is pypdf: a file
# it cannot read proves nothing about the channel.

# A sentinel, no marker of the table, so it may stand here in the clear.
FILTER_SENTINEL: Final = "ZOOFILTERSENTINEL"


def sentence(value: str) -> bytes:
    """A content stream that draws the value; long enough that every packer really packs."""
    make = builder()
    lines = [make._text(72, 700 - 14 * number, f"Vermerk zur Akte, Abschnitt {number}") for number in range(12)]
    return b"".join(lines) + make._text(72, 500, f"Merkzeichen {value}")


def filtered_pdf(payload: bytes, entries: bytes, extra: tuple[bytes, ...] = ()) -> bytes:
    """One page whose content stream is packed as the entries say; pypdf is the counter reader."""
    make = builder()
    whole = make._page_pdf(b"@", extra=extra)
    return whole.replace(make._stream(b"@"), make._stream(payload, entries), 1)


def own_hex(body: bytes) -> bytes:
    """ASCIIHexDecode, written from 7.4.2: pairs of digits, white space allowed, > is the end.

    The lines are seven digits short on purpose: the hex shape of a value is one of the
    forms raw_hit() searches, so an unbroken hex body is found raw already, and only the
    white space inside the value's digits makes this fixture one that needs the unpacking.
    """
    digits = body.hex().upper().encode()
    return b"\n".join(digits[place : place + 7] for place in range(0, len(digits), 7)) + b">"


def own_a85(body: bytes) -> bytes:
    """ASCII85Decode, written from 7.4.3 over the encoder of the standard library; ~> is the end."""
    import base64

    return base64.a85encode(body) + b"~>"


def own_run_length(body: bytes) -> bytes:
    """RunLengthDecode, written from 7.4.5: runs of one byte as repeats, the rest as literals.

    The literals are four bytes short on purpose: a longer literal would carry the whole
    value in one piece, and the raw bytes would find it without any unpacking.
    """
    out = bytearray()
    place = 0
    while place < len(body):
        byte = body[place]
        run = 1
        while place + run < len(body) and body[place + run] == byte and run < 128:
            run += 1
        if run >= 4:
            out += bytes([257 - run, byte])
            place += run
        else:
            piece = body[place : place + 4]
            out += bytes([len(piece) - 1]) + piece
            place += len(piece)
    return bytes(out + b"\x80")


def own_lzw(body: bytes, early: int = 1) -> bytes:
    """An LZW encoder written from 7.4.4, test side only; pypdf is the counter reader.

    A decoder learns every entry one code behind the encoder, so the encoder has to
    change its width one code after the decoder's table reaches 2^width - early:
    at next_code 512 for width 9 with the default EarlyChange 1 (measured against
    pypdf 7.0.0, whose table index 511 is that very rule), at 513 with 0.
    """
    out = bytearray()
    table: dict[bytes, int] = {bytes([number]): number for number in range(256)}
    next_code = 258
    width = 9
    held = 0
    bits = 0

    def put(code: int) -> None:
        nonlocal held, bits
        held = held << width | code
        bits += width
        while bits >= 8:
            bits -= 8
            out.append((held >> bits) & 0xFF)

    put(256)
    run = b""
    for place in range(len(body)):
        char = body[place : place + 1]
        if run + char in table:
            run += char
            continue
        put(table[run])
        table[run + char] = next_code
        next_code += 1
        if next_code == (1 << width) - early + 1 and width < 12:
            width += 1
        run = char
    if run:
        put(table[run])
    put(257)
    if bits:
        out.append((held << (8 - bits)) & 0xFF)
    return bytes(out)


def png_predicted(body: bytes, columns: int) -> bytes:
    """The rows of the body under the five PNG filters in turn, written from RFC 2083 (one grey byte per sample)."""
    padded = body + b" " * (-len(body) % columns)
    rows = [padded[place : place + columns] for place in range(0, len(padded), columns)]
    out = bytearray()
    previous = bytes(columns)
    for number, row in enumerate(rows):
        tag = number % 5
        out.append(tag)
        for place, byte in enumerate(row):
            left = row[place - 1] if place else 0
            up = previous[place]
            corner = previous[place - 1] if place else 0
            if tag == 1:
                byte = (byte - left) % 256
            elif tag == 2:
                byte = (byte - up) % 256
            elif tag == 3:
                byte = (byte - (left + up) // 2) % 256
            elif tag == 4:
                spread = left + up - corner
                guesses = sorted((abs(spread - one), index, one) for index, one in enumerate((left, up, corner)))
                byte = (byte - guesses[0][2]) % 256
            out.append(byte)
        previous = row
    return bytes(out)


def tiff_predicted(body: bytes, columns: int) -> bytes:
    """The rows of the body under the TIFF predictor 2, one grey byte per sample."""
    padded = body + b" " * (-len(body) % columns)
    out = bytearray()
    for place in range(0, len(padded), columns):
        row = padded[place : place + columns]
        out += bytes([row[0], *((row[index] - row[index - 1]) % 256 for index in range(1, len(row)))])
    return bytes(out)


def read_by_pypdf(blob: bytes) -> bool:
    """Whether the counter reader sees the sentinel: the fixture is a real file, or it proves nothing."""
    return any(FILTER_SENTINEL in text for name, text in proof().page_texts(blob) if name == "pypdf")


def asked_raw(blob: bytes) -> Any:
    return proof().CHANNELS["pdf_raw_stream"]({}, blob, {"sentinel": FILTER_SENTINEL})


# Each shape with its entries, and whether pypdf can be its counter reader. It cannot for
# EarlyChange 0 alone: pypdf 7.0.0 hardwires the table index 511, which is EarlyChange 1
# (measured; pdfminer.six does the same). The EarlyChange 1 twin of the very same encoder
# is held against pypdf above, so the one step that differs between the two is the offset
# this pair of cases pins.
def padded(body: bytes, columns: int) -> bytes:
    """The body as the predictor shapes write it back: filled to whole rows with spaces."""
    return body + b" " * (-len(body) % columns)


# Each shape: what the stream carries, its entries, the exact bytes the reader owes, and
# whether pypdf can be its counter reader. It cannot for EarlyChange 0 (pypdf 7.0.0
# hardwires the table index 511, which is EarlyChange 1; measured, pdfminer.six does the
# same) and not for LZW under a predictor (measured 23.12.2026: pypdf reads the same rows
# under Flate and the same LZW without a predictor, but garbles the pair); each half of
# both cases is held against pypdf through its readable twin.
PACKED_STREAMS: Final = {
    "ascii_hex": (lambda body: (own_hex(body), b"/Filter /ASCIIHexDecode ", body), True),
    "ascii85": (lambda body: (own_a85(body), b"/Filter /ASCII85Decode ", body), True),
    # The trailing comment line is one long run, so the repeat arm of the filter is walked too.
    "run_length": (
        lambda body: (
            own_run_length(body + b"% " + b"." * 64 + b"\n"),
            b"/Filter /RunLengthDecode ",
            body + b"% " + b"." * 64 + b"\n",
        ),
        True,
    ),
    "lzw": (lambda body: (own_lzw(body), b"/Filter /LZWDecode ", body), True),
    "lzw_early_change_0": (
        lambda body: (own_lzw(body, early=0), b"/Filter /LZWDecode /DecodeParms << /EarlyChange 0 >> ", body),
        False,
    ),
    "chain_a85_flate": (
        lambda body: (own_a85(zlib.compress(body, 9)), b"/Filter [/ASCII85Decode /FlateDecode] ", body),
        True,
    ),
    "flate_png_predictors": (
        lambda body: (
            zlib.compress(png_predicted(body, 32), 9),
            b"/Filter /FlateDecode /DecodeParms << /Predictor 12 /Columns 32 >> ",
            padded(body, 32),
        ),
        True,
    ),
    "flate_tiff_predictor": (
        lambda body: (
            zlib.compress(tiff_predicted(body, 32), 9),
            b"/Filter /FlateDecode /DecodeParms << /Predictor 2 /Columns 32 >> ",
            padded(body, 32),
        ),
        True,
    ),
    "lzw_png_predictor": (
        lambda body: (
            own_lzw(png_predicted(body, 24)),
            b"/Filter /LZWDecode /DecodeParms << /Predictor 11 /Columns 24 >> ",
            padded(body, 24),
        ),
        False,
    ),
}


@pytest.mark.parametrize("name", sorted(PACKED_STREAMS))
def test_pdf_raw_stream_reads_every_text_filter_of_the_standard(name: str) -> None:
    """Each packed shape alone: pypdf reads the page (the fixture is real), the channel finds the stream.

    The unpacked piece is held byte for byte against what was packed: a hit alone would
    let a reader pass that mangles everything around the value (seen in the mutation
    round on the repeat count of RunLengthDecode).
    """
    build, counter_readable = PACKED_STREAMS[name]
    payload, entries, decoded = build(sentence(FILTER_SENTINEL))
    blob = filtered_pdf(payload, entries)

    found = asked_raw(blob)
    pieces = proof().unpacked_pieces(blob)

    assert read_by_pypdf(blob) is counter_readable, (
        f"{name}: the counter reader does not answer as measured, this fixture proves nothing"
    )
    # The raw bytes do not carry the value: only the unpacking can have found it.
    assert proof().raw_hit(payload, FILTER_SENTINEL) == (False, False), name
    assert found.where == {"sentinel": "pdf_raw_stream:stream 0"}, name
    assert found.refused == [], name
    assert [number for number, _piece in pieces] == [proof().RAW_PIECE, 0], name
    assert pieces[1][1] == decoded, f"{name}: the unpacked piece is not the packed body"


def test_a_predictor_is_really_taken_off_and_not_searched_around() -> None:
    """The twin that separates the predictor from the inflation: without the row filters nothing is found."""
    body = sentence(FILTER_SENTINEL)
    payload, _entries, _decoded = PACKED_STREAMS["flate_png_predictors"][0](body)
    bare = zlib.decompress(payload)

    assert proof().raw_hit(bare, FILTER_SENTINEL) == (False, False), "the rows alone would already carry the value"
    assert FILTER_SENTINEL.encode() in body


def test_a_damaged_declared_stream_is_a_refusal_of_the_raw_channel() -> None:
    """Could not look is never the same answer as nothing there (the rule of the OCR channel)."""
    whole = zlib.compress(sentence(FILTER_SENTINEL), 9)
    blob = filtered_pdf(whole[: len(whole) // 2], b"/Filter /FlateDecode ")
    sound = filtered_pdf(whole, b"/Filter /FlateDecode ")

    broken = asked_raw(blob)
    control = asked_raw(sound)

    assert broken.where == {}
    assert [one for one in broken.refused if "stream 0" in one] != []
    assert control.where == {"sentinel": "pdf_raw_stream:stream 0"}
    assert control.refused == []


def test_a_stream_over_the_limit_is_a_refusal_of_the_raw_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    module = proof()
    filler = b"% " + b"x" * 4096 + b"\n"
    blob = filtered_pdf(zlib.compress(filler + sentence(FILTER_SENTINEL), 9), b"/Filter /FlateDecode ")
    within = asked_raw(blob)
    monkeypatch.setattr(module, "MAX_STREAM_BYTES", 1024)

    result = asked_raw(blob)

    assert within.where == {"sentinel": "pdf_raw_stream:stream 0"}
    assert result.where == {}, "the value stands behind the limit"
    assert [one for one in result.refused if "limit" in one and "stream 0" in one] != []


def test_a_filter_nobody_can_take_off_is_a_refusal_that_names_it() -> None:
    """A Crypt filter or an invented name: the stream says how it is packed and the reader cannot look."""
    body = sentence(FILTER_SENTINEL)

    crypt = asked_raw(filtered_pdf(body, b"/Filter /Crypt "))
    invented = asked_raw(filtered_pdf(body, b"/Filter /ZooMadeUpDecode "))
    indirect = asked_raw(filtered_pdf(zlib.compress(body, 9), b"/Filter 9 0 R "))

    assert [one for one in crypt.refused if "Crypt" in one and "stream 0" in one] != []
    assert [one for one in invented.refused if "ZooMadeUpDecode" in one] != []
    assert indirect.refused != [], "a filter behind a reference was taken for no filter at all"
    # The payloads of the two named refusals are plain bytes, so the raw pass still reports them.
    assert crypt.where == {"sentinel": "pdf_raw_stream:raw"}
    assert invented.where == {"sentinel": "pdf_raw_stream:raw"}


def test_decode_parameters_behind_a_reference_are_followed_over_the_bytes() -> None:
    """Real scanners write /DecodeParms as a reference (measured 23.12.2026, 1 of 23 corpus files).

    A walk that refused those would void real, healthy files; one that followed them to a
    missing object would guess. The reference is followed the way glyphs.py finds every
    object, and only a reference nobody can follow stays a refusal.
    """
    body = sentence(FILTER_SENTINEL)
    payload = zlib.compress(png_predicted(body, 32), 9)
    entries = b"/Filter /FlateDecode /DecodeParms 6 0 R "

    followed = asked_raw(filtered_pdf(payload, entries, extra=(b"<< /Predictor 12 /Columns 32 >>",)))
    missing = asked_raw(filtered_pdf(payload, entries))

    assert followed.where == {"sentinel": "pdf_raw_stream:stream 0"}
    assert followed.refused == []
    assert missing.where == {}
    assert [one for one in missing.refused if "stream 0" in one and "parameters" in one] != []


def test_a_picture_is_named_by_its_filter_and_never_a_refusal() -> None:
    """31 of 36 passed over streams of the corpus are DCTDecode pictures: a refusal would void 14 of 23 real files."""
    jpeg = asked_raw(jpeg_pdf())
    fax = asked_raw(filtered_pdf(b"\x00\x01\x02\x03", b"/Type /XObject /Subtype /Image /Filter /CCITTFaxDecode "))

    assert jpeg.refused == []
    assert fax.refused == []
    assert jpeg.where == {}
    assert fax.where == {}


def test_the_revision_channel_unpacks_the_new_filters_through_the_shared_reader() -> None:
    """One reader for both channels: a first revision packed as ASCII85 is read, not passed over."""
    payload = own_a85(zlib.compress(shown(REVISION_SENTINEL), 9))
    first = (
        b"1 0 obj\n<< /Filter [/ASCII85Decode /FlateDecode] /Length "
        + str(len(payload)).encode()
        + b" >>\nstream\n"
        + payload
        + b"\nendstream\nendobj\n"
    )
    blob = two_revisions(first, plain_object(2, b"Endfassung"))

    result = asked(blob, "first")

    assert result.where == {"sentinel": "pdf_revisions:first stream 0"}
    assert result.refused == []


# -- pdf_structure -----------------------------------------------------------------------------


def test_pdf_structure_reads_alt_text_heading_page_label_and_destination_name() -> None:
    blob = struct_pdf()
    channel = proof().CHANNELS["pdf_structure"]

    tree = channel(classes()["pdf_structtree"]["proof"][0], blob, classes()["pdf_structtree"]["markers"])
    label = channel(classes()["pdf_page_labels"]["proof"][0], blob, classes()["pdf_page_labels"]["markers"])
    dest = channel(classes()["pdf_named_dests"]["proof"][0], blob, classes()["pdf_named_dests"]["markers"])

    assert tree.where == {"alt_text": "pdf_structure:struct_alt", "heading": "pdf_structure:struct_text"}
    assert label.where == {"page_label": "pdf_structure:page_labels"}
    assert dest.where == {"dest_name": "pdf_structure:names_dests"}


# Sentinels of the two shapes of a named destination, no markers of the table.
CATALOG_DEST: Final = "ZOOCATDESTSENTINEL"
TREE_DEST: Final = "ZOOTREEDESTSENTINEL"


def both_dests_pdf() -> bytes:
    """A file with BOTH shapes of named destinations and a different sentinel in each.

    The catalog /Dests dictionary is PDF 1.1 and what LibreOffice, Chromium and reportlab
    write; the /Names /Dests tree is PDF 1.2 and what Acrobat writes (measured 23.12.2026,
    note of Z04). A prepared file may carry both.
    """
    make = builder()
    return make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"),
        catalog=b"/Dests 6 0 R /Names << /Dests 7 0 R >> ",
        extra=(
            b"<< /" + CATALOG_DEST.encode() + b" [3 0 R /XYZ 0 800 0] >>",
            b"<< /Names [(" + TREE_DEST.encode() + b") [3 0 R /XYZ 0 800 0]] >>",
        ),
    )


def test_names_dests_reads_the_catalog_and_the_tree_each_for_itself() -> None:
    """A file with both shapes: the declared reading of each form, and the silence of pypdf pinned.

    reader.named_destinations reads the catalog dictionary INSTEAD of the tree as soon as
    a file carries both (measured 23.12.2026): a value in the tree of such a file was
    silent. The two forms are read separately and declared since (quick 261223-kxs).
    """
    from pypdf import PdfReader

    blob = both_dests_pdf()
    channel = proof().CHANNELS["pdf_structure"]
    spec = {"kind": "pdf_structure", "targets": ["names_dests"]}

    computed = [str(one) for one in PdfReader(io.BytesIO(blob)).named_destinations]
    catalog = proof().catalog_dests(blob)
    tree = proof().name_tree_dests(blob)
    joined = proof().structure_texts(blob)["names_dests"]
    found = channel(spec, blob, {"catalog": CATALOG_DEST, "tree": TREE_DEST})

    # The premise, measured and held: the library alone is silent about the tree.
    assert computed == [f"/{CATALOG_DEST}"]
    assert catalog == [f"/{CATALOG_DEST}"]
    assert tree == [TREE_DEST]
    # The order is the statement, as with page_labels: the two declared readings first, the
    # library's view behind them. On this file the library repeats the catalog value, so a
    # joined target that quietly dropped the declared catalog reading would look the same in
    # the channel; this list is where that would show (seen in the mutation round).
    assert joined == [TREE_DEST, f"/{CATALOG_DEST}", f"/{CATALOG_DEST}"]
    assert found.where == {"catalog": "pdf_structure:names_dests", "tree": "pdf_structure:names_dests"}
    assert found.refused == []


def test_the_two_declared_dest_readings_fail_closed_and_never_read_the_other_form() -> None:
    """Each reader is blind for the other form on purpose: the builder gate of the catalog class
    counts catalog_dests() alone, and a reader that fell back to the library would count a tree
    hit as a catalog one (the very either/or this split removes)."""
    blob = neutral_pdf()
    broken = b"%PDF-1.7\nnothing"
    tree_only = struct_pdf()
    wanted = [marker("pdf_named_dests", "dest_name")]

    assert proof().catalog_dests(blob) == []
    assert proof().name_tree_dests(blob) == []
    assert proof().catalog_dests(broken) == []
    assert proof().name_tree_dests(broken) == []
    assert proof().catalog_dests(tree_only) == []
    assert (proof().name_tree_dests(tree_only) == wanted) is True


def test_a_ring_in_the_name_tree_ends_the_walk_and_not_the_run() -> None:
    make = builder()
    blob = make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"),
        catalog=b"/Names << /Dests 6 0 R >> ",
        extra=(
            b"<< /Kids [7 0 R] >>",
            b"<< /Kids [6 0 R] /Names [(" + TREE_DEST.encode() + b") [3 0 R /XYZ 0 800 0]] >>",
        ),
    )

    assert proof().name_tree_dests(blob) == [TREE_DEST]


def test_pdf_structure_finds_nothing_in_a_file_without_a_structure_tree() -> None:
    channel = proof().CHANNELS["pdf_structure"]

    tree = channel(classes()["pdf_structtree"]["proof"][0], neutral_pdf(), classes()["pdf_structtree"]["markers"])
    label = channel(classes()["pdf_page_labels"]["proof"][0], neutral_pdf(), classes()["pdf_page_labels"]["markers"])

    assert tree.where == {}
    assert label.where == {}


def outline_pdf(titles: list[bytes], *, ring: bool = False) -> bytes:
    """Outline items one behind the other (ISO 32000-1, 12.3.3), every third one a child of the one before."""
    make = builder()
    first = 7
    bodies = []
    for index, title in enumerate(titles):
        last = index + 1 == len(titles)
        follow = first if last else first + index + 1
        link = (b" /First %d 0 R" if index % 3 == 2 else b" /Next %d 0 R") % follow if ring or not last else b""
        bodies.append(b"<< /Title " + title + b" /Parent 6 0 R /Dest [3 0 R /XYZ 0 800 0]" + link + b" >>")
    root = b"<< /Type /Outlines /First 7 0 R /Last %d 0 R /Count %d >>" % (first + len(titles) - 1, len(titles))
    return make._page_pdf(
        make.HEAD + make._text(72, 600, "Abschnitt"), catalog=b"/Outlines 6 0 R ", extra=(root, *bodies)
    )


def asked_for_titles(blob: bytes, value: str) -> Any:
    channel = {"kind": "pdf_structure", "targets": ["outlines"], "slots": ["sentinel"]}
    return proof().CHANNELS["pdf_structure"](channel, blob, {"sentinel": value})


def test_pdf_structure_reads_the_title_of_every_bookmark_as_a_target_of_its_own() -> None:
    """The outline is a structure of the document beside the structure tree, and /Title is its text (12.3.3)."""
    make = builder()
    value = "ZOOOUTLINESENTINEL"
    plain = make._ansi(f"Vermerk {value}")
    wide = b"<FEFF" + value.encode("utf-16-be").hex().encode() + b">"
    other = make._ansi("Ergebnis")
    files = {
        "first": outline_pdf([plain]),
        "wide": outline_pdf([other, wide]),
        "child": outline_pdf([other, other, other, plain, other]),
        "late": outline_pdf([other] * 400 + [plain]),
        "ring": outline_pdf([other, plain], ring=True),
        # 0xAD and 0x7F stand for no letter in PDFDocEncoding, so pypdf hands out bytes and no text.
        "bytes": outline_pdf([b"(\xad\x7f" + value.encode() + b")"]),
    }

    found = {name: asked_for_titles(blob, value) for name, blob in files.items()}
    nothing = asked_for_titles(outline_pdf([other, other]), value)
    # The other targets do not take the title for their own, and the default asks this one as well.
    tree = proof().CHANNELS["pdf_structure"](
        {"kind": "pdf_structure", "targets": ["struct_alt", "struct_text", "page_labels", "names_dests"]},
        files["first"],
        {"sentinel": value},
    )
    every = proof().CHANNELS["pdf_structure"]({"kind": "pdf_structure"}, files["first"], {"sentinel": value})

    assert {name: one.where for name, one in found.items()} == {
        name: {"sentinel": "pdf_structure:outlines"} for name in files
    }
    assert [one.refused for one in found.values()] == [[]] * len(files)
    assert (nothing.where, nothing.refused) == ({}, [])
    assert tree.where == {}
    assert every.where == {"sentinel": "pdf_structure:outlines"}


def test_a_title_outside_the_outline_is_no_bookmark() -> None:
    """The document properties carry a /Title as well, and a page an item points at may carry anything."""
    value = "ZOOOUTLINESENTINEL"
    make = builder()
    blob = outline_pdf([make._ansi("Ergebnis")])
    title = b"/Title (" + value.encode() + b") "

    in_info = asked_for_titles(blob.replace(b"trailer\n<< ", b"trailer\n<< /Info << " + title + b">> "), value)
    on_page = asked_for_titles(blob.replace(b"/MediaBox", title + b"/MediaBox"), value)

    assert in_info.where == {}
    assert on_page.where == {}
    # Positive control: the raw stream channel does see both, so the values are in the files.
    raw = proof().CHANNELS["pdf_raw_stream"]
    assert sorted(raw({}, blob.replace(b"/MediaBox", title + b"/MediaBox"), {"sentinel": value}).where) == ["sentinel"]


def test_a_prepared_outline_ends_the_walk_and_not_the_run() -> None:
    make = builder()
    value = "ZOOOUTLINESENTINEL"
    plain = make._ansi(value)
    blob = outline_pdf([plain])
    odd = {
        "root is a number": blob.replace(b"<< /Type /Outlines /First 7 0 R /Last 7 0 R /Count 1 >>", b"17"),
        "no first": blob.replace(b"/First 7 0 R", b"/First null "),
        "first is a string": blob.replace(b"/First 7 0 R", b"/First (x)   "),
        "title is a number": blob.replace(b"/Title " + plain, b"/Title 5"),
    }

    assert {name: asked_for_titles(one, value).where for name, one in odd.items()} == {name: {} for name in odd}
    assert asked_for_titles(blob, value).where == {"sentinel": "pdf_structure:outlines"}


def test_page_label_prefixes_reads_the_declared_prefix_and_never_the_computed_form() -> None:
    """The declared prefix stands in /PageLabels /P; pypdf computes a second, different form.

    Exact equality is the oracle and a substring test would not be one: at the
    same file the computed form of pypdf is the prefix with the page number
    appended, so "the marker stands in one of the prefixes" would take the
    computed form as proof of the declared one. The two readings differ by
    exactly one character, which is why only equality separates them.
    """
    from pypdf import PdfReader

    wanted = [marker("pdf_page_labels", "page_label")]
    declared = proof().page_label_prefixes(struct_pdf())
    computed = [str(label) for label in PdfReader(io.BytesIO(struct_pdf())).page_labels]
    declared_without = proof().page_label_prefixes(neutral_pdf())
    computed_without = [str(label) for label in PdfReader(io.BytesIO(neutral_pdf())).page_labels]

    assert declared == wanted
    # The sibling: the computed form carries the page number, so it is not the declared one.
    assert computed == [wanted[0] + "1"]
    assert computed != declared
    # A file without /PageLabels: nothing is declared there, and pypdf still computes a number.
    assert declared_without == []
    assert computed_without == ["1"]


def test_the_parent_chain_of_the_structure_tree_stays_cut_after_the_label_repair() -> None:
    """Positive control of the skip parameter: /P is the parent chain in the structure tree.

    page_label_prefixes() has to read /P, the two structure targets must not: at
    struct_pdf() every /StructElem points back at its parent through /P, so a
    reading that followed it would walk the tree a second time from the top. The
    skipped keys became a parameter for exactly that reason instead of falling
    away, and these are the two values of the build before the repair.
    """
    texts = proof().structure_texts(struct_pdf())
    alt = [marker("pdf_structtree", "alt_text")]
    heading = [marker("pdf_structtree", "heading")]

    assert texts["struct_alt"] == alt
    assert texts["struct_text"] == heading


# -- pdf_text_two ------------------------------------------------------------------------------


def test_pdf_text_two_counts_a_hit_of_one_extractor_and_reports_the_difference() -> None:
    result = proof().probe(classes()["pdf_overlay"], overlay_pdf())

    assert sorted(result.found) == ["covered_text"]
    assert result.where["covered_text"] == "pdf_text_two:pypdf"
    assert "extractor_mismatch" in result.flags


def test_pdf_text_two_agrees_on_a_plain_page_and_reports_no_difference() -> None:
    # Positive control of the flag: the same channel where both extractors read the same.
    result = proof().probe(classes()["neutral_pdf"], neutral_pdf())

    assert result.where["body_text"] == "pdf_text_two:pdfminer+pypdf"
    assert "extractor_mismatch" not in result.flags


def test_pdf_text_two_finds_a_torn_marker_only_with_the_fuzzy_match() -> None:
    blob = glyph_pdf()
    entry = classes()["pdf_rare_glyphs"]
    strict = dict(entry, proof=[dict(entry["proof"][0], fuzzy=False)])

    loose = proof().probe(entry, blob)
    exact = proof().probe(strict, blob)

    assert sorted(loose.found) == ["glyph_run"]
    assert "fuzzy" in loose.flags
    # Pitfall 9: the exact match reports the file as clean, and that is the wrong answer.
    assert sorted(exact.found) == []


def test_pdf_text_two_finds_nothing_in_the_neutral_pdf() -> None:
    overlay = proof().probe(classes()["pdf_overlay"], neutral_pdf())
    glyphs = proof().probe(classes()["pdf_rare_glyphs"], neutral_pdf())

    assert sorted(overlay.found) == []
    assert sorted(glyphs.found) == []


# -- pdf_revisions -----------------------------------------------------------------------------


def test_pdf_revisions_counts_two_before_and_one_after_a_full_rewrite() -> None:
    blob = incremental_pdf()

    assert proof().revisions(blob) == 2
    assert proof().revisions(rewritten(blob)) == 1


def test_pdf_revisions_finds_a_marker_that_only_the_first_revision_carries() -> None:
    blob = incremental_pdf()
    module = proof()
    tail = module.raw_hit(blob[len(module.first_revision(blob)) :], marker("pdf_incremental", "old_revision"))

    result = module.probe(classes()["pdf_incremental"], blob)

    assert sorted(result.found) == ["old_revision"]
    assert result.where["old_revision"] == "pdf_revisions:first"
    # Positive control of the fixture: the current state of the file carries nothing.
    assert tail == (False, False)


def test_pdf_revisions_finds_nothing_after_the_revision_was_written_away() -> None:
    result = proof().probe(classes()["pdf_incremental"], rewritten(incremental_pdf()))

    assert sorted(result.found) == []
    assert sorted(result.missing) == ["old_revision"]


# -- pdf_revisions on a revision whose streams are packed ----------------------------------------
#
# Measured 22.12.2026 on the file of P2: Acrobat rewrites a document on its first signature and
# deflates every content stream while it does. The old state then stands in front of the appended
# part in full, and no raw byte of that revision carries the value any more. Until that day the
# channel searched raw bytes only and came back with nothing, without a refusal. It unpacks the
# streams of the revision it was asked for since, with the bounded reader of the raw stream
# channel, and every case below was seen red once (before the change, or under a mutation of it).

# A sentinel, no marker of the table, so it may stand here in the clear.
REVISION_SENTINEL = "ZOOREVISIONPACKEDSENTINEL"


def shown(value: str) -> bytes:
    """A content stream body that shows the value four times, so the packer really packs it."""
    return b"BT " + b" ".join(b"(" + value.encode() + b") Tj" for _ in range(4)) + b" ET"


def flate_object(number: int, body: bytes, *, payload: bytes | None = None) -> bytes:
    """One object with a deflated stream; payload overrides the packed bytes for a damaged one."""
    packed = zlib.compress(body) if payload is None else payload
    head = f"{number} 0 obj\n<< /Length {len(packed)} /Filter /FlateDecode >>\nstream\n".encode()
    return head + packed + b"\nendstream\nendobj\n"


def plain_object(number: int, body: bytes) -> bytes:
    return f"{number} 0 obj\n<< /Note (".encode() + body + b") >>\nendobj\n"


def two_revisions(first: bytes, second: bytes) -> bytes:
    """A byte image with two %%EOF: what stands in front of the first one is the old state."""
    head = b"%PDF-1.7\n" + first + b"startxref\n0\n%%EOF\n"
    return head + second + b"trailer\n<< /Prev 0 >>\nstartxref\n9\n%%EOF\n"


def asked(blob: bytes, revision: str) -> Any:
    """The channel alone, on one revision, with the sentinel as its only slot."""
    spec = {"kind": "pdf_revisions", "revision": revision, "slots": ["sentinel"]}
    return proof().pdf_revisions(spec, blob, {"sentinel": REVISION_SENTINEL})


def test_pdf_revisions_finds_a_value_that_stands_packed_in_the_first_revision_only() -> None:
    """The shape of P2: the old state is all there, and only an unpacked stream carries it."""
    blob = two_revisions(flate_object(1, shown(REVISION_SENTINEL)), plain_object(2, b"Endfassung"))

    first = asked(blob, "first")
    second = asked(blob, "second")

    # The premise of the image: no raw byte of it carries the sentinel.
    assert REVISION_SENTINEL.encode() not in blob
    assert first.where == {"sentinel": "pdf_revisions:first stream 0"}
    assert first.refused == []
    assert second.where == {}, "the appended part does not carry the value"
    assert second.refused == []


@pytest.mark.parametrize("packed", [False, True], ids=["raw", "packed"])
def test_pdf_revisions_never_reports_a_value_of_the_appended_part_as_first(packed: bool) -> None:
    """The other direction: what was only ever appended is no old state, raw or packed."""
    appended = flate_object(2, shown(REVISION_SENTINEL)) if packed else plain_object(2, REVISION_SENTINEL.encode())
    blob = two_revisions(flate_object(1, shown("Entwurf ohne Wert")), appended)

    first = asked(blob, "first")
    second = asked(blob, "second")

    assert first.where == {}
    # The content of this spare image names no font, so nobody can read what it draws, and the
    # value fits the gap: since quick 261223-kxs that is a refusal of the piece, never a quiet
    # "no" (the realistic twin with a readable first revision stands in test_zoo_glyphs.py).
    assert first.refused == ["the first revision: drawn text of object 1: text without a font"]
    # The stream is counted over the whole file, as the raw stream channel counts it.
    assert second.where == {"sentinel": "pdf_revisions:second stream 1" if packed else "pdf_revisions:second"}
    assert second.refused == []


def test_pdf_revisions_keeps_the_plain_place_for_a_value_it_finds_in_raw_bytes() -> None:
    """A raw hit is named exactly as before, so nobody who reads "first" has to learn a new word."""
    blob = two_revisions(plain_object(1, REVISION_SENTINEL.encode()), plain_object(2, b"Endfassung"))

    first = asked(blob, "first")

    assert first.where == {"sentinel": "pdf_revisions:first"}


def test_pdf_revisions_still_steps_aside_on_a_file_with_one_revision_even_when_it_is_packed() -> None:
    blob = b"%PDF-1.7\n" + flate_object(1, shown(REVISION_SENTINEL)) + b"startxref\n0\n%%EOF\n"

    result = asked(blob, "first")

    assert proof().revisions(blob) == 1
    assert result.where == {}
    assert [one for one in result.refused if "second revision" in one] != []


@pytest.mark.parametrize("damage", ["cut", "garbled", "open"])
def test_pdf_revisions_refuses_a_stream_it_cannot_unpack_instead_of_finding_nothing(damage: str) -> None:
    """Could not look is never the same answer as nothing there (the rule of the OCR channel)."""
    whole = zlib.compress(shown(REVISION_SENTINEL))
    if damage == "cut":
        broken = flate_object(1, b"", payload=whole[: len(whole) // 2])
    elif damage == "garbled":
        broken = flate_object(1, b"", payload=b"\x00\x01\x02\x03 this was never deflated \xff\xfe")
    else:
        # The stream begins and the revision ends before it does.
        broken = flate_object(1, shown(REVISION_SENTINEL)).replace(b"\nendstream\nendobj\n", b"\n")
    blob = two_revisions(broken, plain_object(2, b"Endfassung"))

    result = asked(blob, "first")
    # Positive control: the same image with the stream left whole is read without a refusal.
    sound = asked(two_revisions(flate_object(1, shown(REVISION_SENTINEL)), plain_object(2, b"Endfassung")), "first")

    assert result.where == {}
    assert [one for one in result.refused if "first revision" in one and "stream 0" in one] != []
    assert sound.where == {"sentinel": "pdf_revisions:first stream 0"}
    assert sound.refused == []


def test_pdf_revisions_refuses_a_stream_that_grows_past_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """The limit is the one of the raw stream channel, and reaching it is said aloud here."""
    module = proof()
    filler = b"% " + b"x" * 4096 + b"\n"
    blob = two_revisions(flate_object(1, filler + shown(REVISION_SENTINEL)), plain_object(2, b"Endfassung"))
    within = asked(blob, "first")
    monkeypatch.setattr(module, "MAX_STREAM_BYTES", 1024)

    result = asked(blob, "first")

    assert within.where == {"sentinel": "pdf_revisions:first stream 0"}
    assert within.refused == []
    assert result.where == {}, "the value stands behind the limit"
    assert [one for one in result.refused if "limit" in one and "stream 0" in one] != []


def test_the_raw_stream_channel_and_the_revision_channel_unpack_with_one_reader() -> None:
    """No second, weaker unpacking routine: both channels get their pieces from the same function."""
    source = PROOF.read_text(encoding="utf-8")
    tree = ast.parse(source)
    called = {
        node.name: sorted(
            {
                str(getattr(call.func, "id", getattr(call.func, "attr", "")))
                for call in ast.walk(node)
                if isinstance(call, ast.Call)
            }
        )
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in ("pdf_raw_stream", "pdf_revisions")
    }
    own = ("inflate", "inflate_checked", "decompress", "decompressobj", "stream_spans")

    assert sorted(called) == ["pdf_raw_stream", "pdf_revisions"]
    for name, calls in called.items():
        assert "unpacked_pieces" in calls, f"{name} does not read its pieces through the shared reader"
        assert [one for one in calls if one in own] == [], f"{name} unpacks on its own"


# -- embedded_image_ocr ------------------------------------------------------------------------


def test_the_image_of_a_package_member_is_pulled_out_and_its_marker_is_no_raw_hit() -> None:
    module = proof()
    value = marker("docx_cropped_image", "cropped_margin")
    blob = image_docx(png_of(value))

    pulled = module.images(blob, ["word/media/image1.png"])
    picture = module.raw_hit(pulled[0].data, value) if pulled else None
    control = module.raw_hit(wrapped(value).encode(), value)

    assert [(image.name, image.kind) for image in pulled] == [("word/media/image1.png", "png")]
    # The marker stands in the image as pixels only: the raw search must not find it there.
    assert picture == (False, False)
    # Positive control of the same search on the same kind of text: it is not blind.
    assert control == (True, False)


def test_an_image_xobject_is_pulled_out_of_the_pdf_without_rendering_the_page() -> None:
    module = proof()
    flate = module.images(image_pdf("MERKZEICHEN"), None)
    jpeg = module.images(jpeg_pdf(), None)

    assert [image.kind for image in flate] == ["png"]
    assert flate[0].data.startswith(b"\x89PNG\r\n\x1a\n")
    assert [image.kind for image in jpeg] == ["jpg"]
    assert jpeg[0].data.startswith(b"\xff\xd8\xff")


def test_a_missing_tesseract_is_a_refusal_and_never_a_silent_no_marker(monkeypatch: pytest.MonkeyPatch) -> None:
    module = proof()
    monkeypatch.setattr(module, "TESSERACT", "tesseract-not-here-04-07")

    result = module.probe(classes()["docx_cropped_image"], image_docx(png_of("VORSCHAU OHNE MARKER")))

    assert any("tesseract" in reason for reason in result.refused)
    assert sorted(result.found) == []


def test_an_entry_without_an_image_says_so_instead_of_reporting_a_clean_file() -> None:
    result = proof().probe(classes()["docx_cropped_image"], neutral_docx())

    assert any("image" in reason for reason in result.refused)


def in_the_image() -> ModuleType:
    """The channel module inside the test image; it fails loudly when nothing mounted ci/.

    The test stage of the image carries no ci/ of its own (see tests/conftest.py).
    sandbox.yml has to mount the folder for the two OCR cases and name the place
    in PII_CI; quick task 261219-d41 pulled that mount of plan 04-18 forward. A
    folder that is missing all the same says so by name instead of skipping.
    """
    missing = [path.name for path in (PROOF, BUILDER) if not path.is_file()]
    if missing:
        pytest.fail(f"{', '.join(missing)} is not in this image: sandbox.yml has to mount ci/ into sbx")
    return proof()


@pytest.mark.container
def test_tesseract_reads_the_marker_out_of_the_pulled_image() -> None:
    value = marker("docx_cropped_image", "cropped_margin")

    result = in_the_image().probe(classes()["docx_cropped_image"], image_docx(png_of(value)))

    assert sorted(result.found) == ["cropped_margin"]
    assert result.where["cropped_margin"] == "embedded_image_ocr:word/media/image1.png"


@pytest.mark.container
def test_tesseract_reads_no_marker_out_of_the_neutral_image() -> None:
    result = in_the_image().probe(classes()["docx_cropped_image"], image_docx(png_of("VORSCHAU OHNE MARKER")))

    assert sorted(result.found) == []
    assert result.refused == ()


# -- the rules of probe itself -------------------------------------------------------------------


def test_an_entry_whose_only_channel_is_the_raw_stream_of_a_qpdf_file_is_refused() -> None:
    module = proof()
    entry = classes()["pdf_struct_plain"]
    single = dict(entry, proof=[channel for channel in entry["proof"] if channel["kind"] == "pdf_raw_stream"])

    refused = module.probe(single, mixed_pdf())
    # Positive control: the entry of the table names a second channel, so it is not refused.
    allowed = module.probe(entry, mixed_pdf())

    assert any("libqpdf" in reason for reason in refused.refused)
    assert sorted(refused.found) == []
    assert allowed.refused == ()


def test_an_unknown_channel_is_refused_instead_of_silently_skipped() -> None:
    entry = classes()["neutral_pdf"]
    forged = dict(entry, proof=[{"kind": "pdf_magic", "slots": ["body_text"]}])

    result = proof().probe(forged, neutral_pdf())

    assert any("pdf_magic" in reason for reason in result.refused)
    assert sorted(result.found) == []


def test_every_channel_the_table_names_is_a_channel_of_the_module() -> None:
    named = sorted({channel["kind"] for entry in classes().values() for channel in entry["proof"]})

    assert named == sorted(proof().CHANNELS)


def test_no_class_of_the_table_rests_on_a_libqpdf_channel_alone() -> None:
    module = proof()

    resting = sorted(key for key, entry in classes().items() if module.libqpdf_echo_only(entry))
    # Positive control: an entry cut down to its raw stream channel is reported.
    cut = dict(classes()["pdf_struct_plain"], proof=[{"kind": "pdf_raw_stream", "slots": ["stream_text"]}])

    assert resting == []
    assert module.libqpdf_echo_only(cut) is True


def test_no_result_and_no_refusal_ever_carries_a_marker_in_the_clear() -> None:
    module = proof()
    every = [value for entry in classes().values() for value in entry["markers"].values()]
    blobs = [chart_docx(), slipping_docx(), mixed_pdf(), overlay_pdf(), incremental_pdf()]

    reports = [repr(module.probe(entry, blob)) for entry in classes().values() for blob in blobs]
    leaked = sorted({fingerprint(value) for value in every for report in reports if value in report})
    # Positive control of the search: it finds a value that is put into such a report.
    planted = [value for value in every if value in f"{reports[0]} {every[0]}"]

    assert leaked == []
    assert len(planted) == 1


# -- every channel answers for itself ---------------------------------------------------------------


def test_probe_asks_every_channel_for_every_slot_it_names_whatever_another_one_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rule of 22.12.2026, on the calls themselves: no channel is skipped or asked for less."""
    module = proof()
    asked_for: list[tuple[str, list[str]]] = []
    real = dict(module.CHANNELS)

    def spy(kind: str) -> Any:
        def channel(spec: Any, blob: bytes, markers: Any) -> Any:
            asked_for.append((kind, sorted(markers)))
            return real[kind](spec, blob, markers)

        return channel

    for kind in ("pdf_revisions", "pdf_raw_stream"):
        monkeypatch.setitem(module.CHANNELS, kind, spy(kind))
    entry = {
        "tool": "Adobe Acrobat",
        "proof": [
            {"kind": "pdf_revisions", "revision": "first", "slots": ["one", "two"]},
            {"kind": "pdf_raw_stream", "slots": ["one", "two"]},
        ],
        "markers": {"one": REVISION_SENTINEL, "two": REVISION_SENTINEL[::-1]},
    }
    body = plain_object(1, REVISION_SENTINEL.encode() + b" " + REVISION_SENTINEL[::-1].encode())

    result = module.probe(entry, two_revisions(body, plain_object(2, b"Endfassung")))

    # The first channel found both slots, and the second one was asked for both all the same.
    assert asked_for == [("pdf_revisions", ["one", "two"]), ("pdf_raw_stream", ["one", "two"])]
    assert [one.label for one in result.channels] == ["pdf_revisions:first", "pdf_raw_stream"]
    assert [sorted(one.found) for one in result.channels] == [["one", "two"], ["one", "two"]]
    assert result.proved is True
    assert result.mute == {}
    # The place of a slot is still the one of the first channel that found it.
    assert result.where == {"one": "pdf_revisions:first", "two": "pdf_revisions:first"}


def test_a_slot_one_channel_finds_and_another_misses_is_found_and_missing_at_once() -> None:
    """found says the value is in the file, missing says the class is not proved: both can be true."""
    module = proof()
    entry = {
        "tool": "Adobe Acrobat",
        "proof": [
            {"kind": "pdf_revisions", "revision": "second", "slots": ["one", "two"]},
            {"kind": "pdf_raw_stream", "slots": ["one", "two"]},
        ],
        "markers": {"one": REVISION_SENTINEL, "two": REVISION_SENTINEL[::-1]},
    }
    blob = two_revisions(plain_object(1, REVISION_SENTINEL.encode()), plain_object(2, REVISION_SENTINEL[::-1].encode()))

    result = module.probe(entry, blob)
    nowhere = module.probe(entry, two_revisions(plain_object(1, b"leer"), plain_object(2, b"leer")))

    assert sorted(result.found) == ["one", "two"]
    assert sorted(result.missing) == ["one"]
    assert result.mute == {"pdf_revisions:second": ("one",)}
    assert result.proved is False
    # A slot nobody found at all is missing as before, and now every channel says so.
    assert sorted(nowhere.found) == []
    assert sorted(nowhere.missing) == ["one", "two"]
    assert nowhere.mute == {"pdf_revisions:second": ("one", "two"), "pdf_raw_stream": ("one", "two")}


def test_a_result_made_the_old_way_still_stands() -> None:
    """Readers that build or read found, where, flags, missing and refused need to learn nothing."""
    made = proof().ProbeResult(frozenset({"a"}), {"a": "x:y"}, frozenset(), frozenset(), ())
    refused = proof().probe(
        {"tool": "x", "proof": [{"kind": "no_such_channel", "slots": ["a"]}], "markers": {"a": "v"}}, b""
    )

    assert made.channels == ()
    assert made.proved is True
    assert made.mute == {}
    assert refused.channels == ()
    assert refused.proved is False
    assert sorted(refused.missing) == ["a"]


# The channels of stage A, as a constant and not as a read of the class table. The files of
# stage A are built new in every run and stand under PII_ZOO of that run, never in the tree, so
# the one place where these cases can run is the container. And a container case must not be
# parametrised from a repository file: the collection of the container run has to select the
# same cases without ci/ in the image (tests/test_collection_reads_no_files.py, plan 02-12). A
# list read from the table would be empty there, and an empty list is silent.
# test_the_audit_has_a_case_for_every_channel_of_the_table holds the constant against the table,
# key by key, number by number and label by label, so it cannot drift.
STAGE_A_AUDIT: Final = (
    ("neutral_docx", 0, "zip_member_raw"),
    ("neutral_odt", 0, "odf_content_raw"),
    ("neutral_pdf", 0, "pdf_text_two"),
    ("odt_conditional_text", 0, "odf_content_raw"),
    ("odt_meta_thumbnail", 0, "odf_content_raw"),
    ("odt_meta_thumbnail", 1, "embedded_image_ocr@300"),
    ("pdf_actualtext", 0, "pdf_text_two"),
    ("pdf_actualtext", 1, "pdf_raw_stream"),
    ("pdf_catalog_dests", 0, "pdf_structure"),
    ("pdf_catalog_dests", 1, "pdf_raw_stream"),
    ("pdf_mrc_substitute", 0, "embedded_image_ocr@300"),
    ("pdf_mrc_substitute", 1, "embedded_image_ocr@600"),
    ("pdf_mrc_substitute", 2, "pdf_raw_stream"),
    ("pdf_mrc_substitute", 3, "pdf_text_two"),
    ("pdf_overlay", 0, "pdf_text_two"),
    ("pdf_overlay", 1, "pdf_raw_stream"),
    ("pdf_page_labels", 0, "pdf_structure"),
    ("pdf_page_labels", 1, "pdf_raw_stream"),
    ("pdf_rare_glyphs", 0, "pdf_text_two"),
    ("pdf_shared_header_xobject", 0, "pdf_raw_stream"),
    ("pdf_shared_header_xobject", 1, "pdf_text_two"),
    ("pdf_struct_encrypted", 0, "pdf_raw_stream"),
    ("pdf_struct_encrypted", 1, "pdf_text_two"),
    ("pdf_struct_linear", 0, "pdf_raw_stream"),
    ("pdf_struct_linear", 1, "pdf_text_two"),
    ("pdf_struct_objstm", 0, "pdf_raw_stream"),
    ("pdf_struct_objstm", 1, "pdf_text_two"),
    ("pdf_struct_plain", 0, "pdf_raw_stream"),
    ("pdf_struct_plain", 1, "pdf_text_two"),
)


def case_id(key: str, index: int, count: int, label: str) -> str:
    """The name of one case: the class, the number of the channel among those of the class, the channel."""
    return f"{key}-{index + 1}of{count}-{label}"


def stage_a_ids() -> list[str]:
    """The names of the cases of stage A, spelled like those of stage B and from the constant alone."""
    counts = Counter(key for key, _, _ in STAGE_A_AUDIT)
    return [case_id(key, index, counts[key], label) for key, index, label in STAGE_A_AUDIT]


def channel_cases() -> list[Any]:
    """Every (class key, channel) of stage B for the parametrisation, read at import like table_keys().

    The files of stage B are frozen in the tree, so these cases run wherever the tree is: on
    the development machine and in the Python gates. The channels of stage A are
    STAGE_A_AUDIT and run in the container. A stage the table does not know yet lands here
    and not nowhere.
    """
    try:
        table = classes()
        module = proof()
    except OSError:
        return []
    return [
        pytest.param(key, index, id=case_id(key, index, len(table[key]["proof"]), module.channel_label(channel)))
        for key in sorted(table)
        if table[key]["stage"] != "A"
        for index, channel in enumerate(table[key]["proof"])
    ]


def audited_file(key: str) -> Path:
    """The file of a class for the audit: its entry names it, or the list of open findings does."""
    files = delivered()
    if key in open_findings() and key not in files:
        return finding_file(key)
    held = Path(os.environ.get(ZOO_ENV) or ZOO) / "files" / f"{key}.{classes()[key]['format']}"
    if key not in files and classes()[key]["stage"] == "B" and held.is_file():
        pytest.fail(f"{key}: frozen in the tree without an entry and without a finding, so nobody answers for it")
    return file_of(key, files)


def channel_verdict(key: str, index: int, path: Path, named: Mapping[str, Any] | None) -> None:
    """One channel of one class at one file, the judgment both halves of the audit share.

    A channel passes when it finds every slot the table names for it and refuses nothing.
    One other way to pass is a named open finding: then the channel has to miss exactly
    the slots the list names, so the list is measured here and never believed. The last one
    is a picture channel where no engine can read and none is demanded: then its refusal is
    judged and said out loud as a warning (tests/zoo_engine.py). In the container the engine
    is demanded, so the half of stage A never gets past a refusal.
    """
    entry = classes()[key]
    channel = entry["proof"][index]
    label = proof().channel_label(channel)
    expected = sorted(named["slots"]) if named and named["channel"] == label else []

    result = proof().probe(entry, path.read_bytes())
    if len(result.channels) <= index:
        pytest.fail(f"{key}: the entry got no verdict at all ({'; '.join(result.refused)})")
    answer = result.channels[index]

    problems = zoo_engine.judge(proof(), key, entry, result, only=index, expected=expected)

    assert answer.label == label
    assert answer.slots == tuple(channel["slots"]), f"{key} {label}"
    assert problems == [], f"{key} {label}: {problems}"


@pytest.mark.parametrize(("key", "index"), channel_cases())
def test_every_channel_of_every_class_file_finds_every_slot_it_names(key: str, index: int) -> None:
    """The audit of 22.12.2026 as a gate: one case per class and per channel, so a mute one has a name.

    That day every channel of every class file in the tree was asked alone for the first
    time, and four of twenty were mute behind a channel that did find the slot. This case
    asks the same question on every run, for the classes of stage B at their frozen files;
    channel_verdict() is the judgment. A class without an entry and without a finding is
    skipped with its reason only while its file is not in the tree (a class no plan delivered
    yet); a frozen file nobody answers for is a failure. The classes of stage A have their
    case below.
    """
    channel_verdict(key, index, audited_file(key), open_findings().get(key))


def zoo_of_this_run() -> Path:
    """Where the files of this run stand; without PII_ZOO the build step did not run."""
    named = os.environ.get(ZOO_ENV)
    if not named:
        pytest.fail(f"{ZOO_ENV} is not set: sandbox.yml has to build the zoo before the container tests (plan 04-10)")
    return Path(named)


def file_of_this_run(key: str) -> Path:
    """The file of a class of stage A in the zoo of this run: it is there, or the case is red.

    No skip stands on this way, on purpose. file_of() and finding_file() skip a class of
    stage A while PII_ZOO is unset, which is right outside the container and was the whole
    fault of the audit: a case that is skipped where its file cannot be and is not selected
    where the file is runs nowhere at all.
    """
    path = zoo_of_this_run() / "files" / f"{key}.{classes()[key]['format']}"
    if not path.is_file():
        pytest.fail(f"{key}: the zoo of this run carries no {path.name}, no step of sandbox.yml built it")
    return path


def findings_of_this_run() -> dict[str, dict[str, Any]]:
    """The named open findings as a judging case needs them: a list that is not there is a fault.

    open_findings() answers a missing list with none, which the collection in an image
    without ci/ needs. A case that judged with that answer would hold every channel to find
    everything and blame the file for what is a missing mount. A list that is there and names
    nothing is an answer: every channel is held to find everything (since 23.12.2026, when
    quick 261223-gzr closed the findings of stage A).
    """
    try:
        content: Any = json.loads((ZOO / FINDINGS).read_text(encoding="utf-8"))
    except OSError:
        pytest.fail(f"{FINDINGS} is not readable under {ZOO}: sandbox.yml has to mount ci/ into sbx")
    if not isinstance(content, dict) or not isinstance(content.get("entries"), list):
        pytest.fail(f"{FINDINGS} under {ZOO} carries no list of entries")
    return open_findings()


@pytest.mark.container
@pytest.mark.parametrize(("key", "index", "label"), STAGE_A_AUDIT, ids=stage_a_ids())
def test_every_channel_of_every_stage_a_file_of_this_run_finds_every_slot_it_names(
    key: str, index: int, label: str
) -> None:
    """The same audit for stage A, in the one place where its files are: the container run.

    Until 22.12.2026 these cases stood in the parametrisation above without the container
    marker. Outside the container they skipped themselves, because the files of stage A are
    built in a run and never stand in the tree; inside it sandbox.yml selects with
    -m container and never ran them. They slept everywhere, and a test that is skipped
    everywhere is no gate. Now they carry the marker and nothing on their way can skip: no
    PII_ZOO, no file of the class in the zoo of the run, no class table, no channel module
    and no list of open findings are each a failure with its name
    (tests/test_zoo_audit_runs.py holds every one of them on a forged run).
    """
    module = in_the_image()
    entry = classes()[key]
    named = findings_of_this_run().get(key)

    assert entry["stage"] == "A", key
    assert module.channel_label(entry["proof"][index]) == label, key
    channel_verdict(key, index, file_of_this_run(key), named)


@pytest.mark.container
def test_the_stage_a_half_of_the_audit_has_a_case_for_every_channel_in_this_run() -> None:
    """An empty list of cases is one skipped case and exit 0, so the run says it out loud instead.

    pytest answers an empty parametrisation with a single skip ("got empty parameter set"),
    and a run that proved nothing would end green. The count test below holds the constant
    against the table where the tree is; this case holds it inside the container against the
    table of the mount, the pattern of test_l_04_every_class_of_this_plan_has_a_case_in_this_run.
    """
    module = in_the_image()
    wanted = [
        (key, index, module.channel_label(channel))
        for key, entry in sorted(classes().items())
        if entry["stage"] == "A"
        for index, channel in enumerate(entry["proof"])
    ]

    assert list(STAGE_A_AUDIT) == wanted
    assert len(wanted) == 29


def test_the_audit_has_a_case_for_every_channel_of_the_table() -> None:
    """Twenty channels had a file in the tree on 22.12.2026; the gate counts the table, 49 of them.

    Two halves and no rest: the channels of stage A are the constant, to the key, the number
    and the label, and everything else is read from the table. A channel the table gains
    is in neither count until its case is written, and this is where that turns red.
    """
    table = classes()
    module = proof()
    stages = {
        (key, index, module.channel_label(channel)): entry["stage"]
        for key, entry in table.items()
        for index, channel in enumerate(entry["proof"])
    }
    local = channel_cases()
    names = [str(case.id) for case in local] + stage_a_ids()

    assert sorted(set(stages.values())) == ["A", "B"]
    assert list(STAGE_A_AUDIT) == [case for case in sorted(stages) if stages[case] == "A"]
    assert [case.values for case in local] == [case[:2] for case in sorted(stages) if stages[case] == "B"]
    assert len(local) + len(STAGE_A_AUDIT) == sum(len(item["proof"]) for item in table.values())
    assert (len(local), len(STAGE_A_AUDIT)) == (20, 29)
    assert len(set(names)) == len(names) == 49, "two channels of one class share a name"


# -- the named open findings -----------------------------------------------------------------------


def open_findings() -> dict[str, dict[str, Any]]:
    """The list of ci/zoo/open_findings.json by key; an image without ci/ has none (plan 02-12)."""
    try:
        content: Any = json.loads((ZOO / FINDINGS).read_text(encoding="utf-8"))
    except OSError:
        return {}
    return {str(item["key"]): item for item in content.get("entries", [])}


def finding_file(key: str) -> Path:
    """The file an open finding is about: frozen in the tree, or built in this run for stage A."""
    entry = classes()[key]
    root = Path(os.environ.get(ZOO_ENV) or ZOO)
    path = root / "files" / f"{key}.{entry['format']}"
    if not path.is_file():
        if entry["stage"] == "A" and not os.environ.get(ZOO_ENV):
            pytest.skip(f"{key}: stage A is rebuilt in every run and this run has no {ZOO_ENV}")
        pytest.fail(f"{key}: {FINDINGS} names this class and {path.name} is not there")
    return path


def asked_alone(entry: dict[str, Any], blob: bytes) -> dict[str, tuple[list[str], list[str], list[str]]]:
    """Every channel of an entry for itself: label to (slots it names, slots it found, refusals).

    Through CHANNELS and not through probe(): the answer of one channel may not depend on
    what another one found, and an entry cut down to the raw stream pass of a qpdf built
    file is what probe() refuses to judge (pitfall 1).
    """
    module = proof()
    answers: dict[str, tuple[list[str], list[str], list[str]]] = {}
    for channel in entry["proof"]:
        slots = [str(slot) for slot in channel["slots"]]
        finding = module.CHANNELS[channel["kind"]](channel, blob, {slot: entry["markers"][slot] for slot in slots})
        answers[module.channel_label(channel)] = (sorted(slots), sorted(finding.where), list(finding.refused))
    return answers


def finding_problems(named: dict[str, Any], answers: dict[str, tuple[list[str], list[str], list[str]]]) -> list[str]:
    """Why a file and its open finding no longer agree, by complaint; empty means it still stands.

    The finding names one channel and the slots that channel cannot find. That is the
    whole of it: the named channel misses exactly those slots, it runs and does not
    refuse, and every other channel of the class finds everything it names, so the value
    really is in the file and the class is otherwise sound. No complaint carries a value,
    only labels and slot names (T-04-04).
    """
    problems: list[str] = []
    if named["channel"] not in answers:
        return [f"{named['channel']}: the class has no such channel"]
    for label, (slots, found, refused) in sorted(answers.items()):
        missing = sorted(set(slots) - set(found))
        if refused:
            problems.append(f"{label}: refused")
        if label == named["channel"]:
            if missing == []:
                problems.append(f"{label}: finds everything, the reason is gone and the entry is due")
            elif missing != sorted(named["slots"]):
                problems.append(f"{label}: misses {missing}, the list names {sorted(named['slots'])}")
        elif missing:
            problems.append(f"{label}: misses {missing} as well")
    return problems


def findings_of(named: Mapping[str, Any], *, stage_a: bool) -> list[str]:
    """The classes of the list whose file is one of stage A, or the ones whose file is frozen in the tree.

    A key the table does not know lands on the side of the tree and not nowhere, where
    test_no_class_with_an_open_finding_carries_an_entry names it as a stranger.
    """
    table = classes()
    return sorted(key for key in named if (table.get(key, {}).get("stage") == "A") is stage_a)


def test_every_open_finding_still_holds_at_its_file() -> None:
    """The reason a class is held open is measured on every run and never remembered from a list.

    A finding whose channel suddenly finds its slot is red here: then the reason is gone,
    the entry is due and the finding has to leave the list. A second channel going mute
    is red as well: then the file changed and the finding no longer says what is wrong.
    This case holds the frozen files of the tree; a finding of stage A is held by
    test_every_open_finding_of_stage_a_still_holds_at_the_files_of_this_run below, against
    the files of the container run. One case for the whole list and none per finding: a list
    that is empty would be an empty parametrisation, which pytest reports as a skip.
    """
    named = findings_of_this_run()

    problems = {
        key: finding_problems(named[key], asked_alone(classes()[key], finding_file(key).read_bytes()))
        for key in findings_of(named, stage_a=False)
    }

    assert {key: found for key, found in problems.items() if found} == {}


def test_no_class_with_an_open_finding_carries_an_entry() -> None:
    named = findings_of_this_run()

    both = sorted(key for key in named if key in delivered())
    strangers = sorted(key for key in named if key not in classes())

    assert both == []
    assert strangers == []


def test_the_rule_over_an_open_finding_names_every_way_it_can_stop_being_true() -> None:
    """The positive control of that judgment, on forged answers instead of a real file."""
    named = {"channel": "pdf_structure", "slots": ["heading"]}
    standing = {
        "pdf_structure": (["alt", "heading"], ["alt"], []),
        "pdf_raw_stream": (["alt", "heading"], ["alt", "heading"], []),
    }

    still = finding_problems(named, standing)
    gone = finding_problems(named, {**standing, "pdf_structure": (["alt", "heading"], ["alt", "heading"], [])})
    wider = finding_problems(named, {**standing, "pdf_structure": (["alt", "heading"], [], [])})
    second = finding_problems(named, {**standing, "pdf_raw_stream": (["alt", "heading"], ["alt"], [])})
    refused = finding_problems(named, {**standing, "pdf_structure": (["alt", "heading"], ["alt"], ["could not look"])})
    unknown = finding_problems({"channel": "pdf_text_two", "slots": ["heading"]}, standing)

    assert still == []
    assert gone == ["pdf_structure: finds everything, the reason is gone and the entry is due"]
    assert wider == ["pdf_structure: misses ['alt', 'heading'], the list names ['heading']"]
    assert second == ["pdf_raw_stream: misses ['heading'] as well"]
    assert refused == ["pdf_structure: refused"]
    assert unknown == ["pdf_text_two: the class has no such channel"]


# -- one test per entry of the table ---------------------------------------------------------------


def delivered() -> dict[str, Path]:
    """Every entry a producing plan has already written, taken from the manifest fragments."""
    root = Path(os.environ.get(ZOO_ENV) or ZOO)
    files: dict[str, Path] = {}
    for fragment in sorted(ZOO.glob(FRAGMENTS)):
        content: Any = json.loads(fragment.read_text(encoding="utf-8"))
        for record in content.get("entries", []):
            if isinstance(record.get("key"), str) and isinstance(record.get("file"), str):
                files[record["key"]] = root / record["file"]
    return files


def file_of(key: str, files: dict[str, Path]) -> Path:
    """The file of a delivered entry, or a skip with a visible reason (plan 04-10).

    A fragment names the file of its entry, and for stage B that file stands in
    the repository: it has to be there. The files of stage A are rebuilt in every
    CI run and stand in PII_ZOO of that run (ci/zoo/build_ci.py), never in the
    tree, which is why ci/zoo/check_manifest.py tolerates a missing stage A file
    as well. Without PII_ZOO there is nothing to read and nothing to blame; with
    it a missing file is a fault like any other.
    """
    entry = classes()[key]
    if key not in files and key in open_findings():
        pytest.skip(f"{key}: open finding of {FINDINGS}, judged by test_every_open_finding_still_holds_at_its_file")
    if key not in files:
        pytest.skip(f"{key}: plan {entry['plan']} has not built it yet")
    path = files[key]
    if not path.is_file():
        if entry["stage"] == "A" and not os.environ.get(ZOO_ENV):
            pytest.skip(f"{key}: stage A is rebuilt in every run and this run has no {ZOO_ENV}")
        pytest.fail(f"{key}: the fragment names {path.name} and it is not there")
    return path


def table_keys(*, with_counterpart: bool = False) -> list[str]:
    """The keys of the table for the parametrisation, read at import of this module.

    The test stage of the image carries tests/ and nothing beside it, and pytest
    imports every module before -m deselects (plan 02-12,
    tests/test_collection_reads_no_files.py). A table that is not in the image is
    therefore an empty parametrisation here and never an import error; that it is
    there in the repository is held by the tests above, which read it when they run.
    """
    try:
        table = classes()
    except OSError:
        return []
    return sorted(key for key, entry in table.items() if entry["counterpart"] or not with_counterpart)


def tree_keys() -> list[str]:
    """The keys whose class file can stand in the tree: every stage but A, read at import like table_keys().

    The files of stage A are built new in every run and stand under PII_ZOO of that run. Their
    cases are STAGE_A_ENTRIES below and run in the container; a stage the table does not know
    yet lands here and not nowhere.
    """
    try:
        table = classes()
    except OSError:
        return []
    return sorted(key for key in table_keys() if table[key]["stage"] != "A")


@pytest.mark.parametrize("key", tree_keys())
def test_every_delivered_entry_proves_its_class_through_its_own_channels(key: str) -> None:
    entry = classes()[key]
    path = file_of(key, delivered())

    result = proof().probe(entry, path.read_bytes())
    problems = zoo_engine.judge(proof(), key, entry, result)

    assert problems == [], f"{key}: {problems}"


# -- the same three questions for the files of stage A, in the run that built them -----------------
#
# Until 23.12.2026 the three tests "every delivered entry proves its class", "the channels find
# nothing in the counterpart" and "every open finding still holds" were parametrised from the
# table and carried no container marker. For a file of stage A they skipped themselves outside
# the container ("this run has no PII_ZOO") and were not selected inside it: 41 skips in every
# run, and for the counterpart test that was every single case, because every counterpart of the
# table is a file of stage A. It is the fault of the audit above (22.12.2026) and it is closed
# the same way. The cases are constants and not a read of the table, for the reason given at
# STAGE_A_AUDIT; test_the_entry_tests_have_a_case_for_every_class_of_the_table holds them against
# the table and the list, and nothing on the way of a case can skip.
STAGE_A_ENTRIES: Final = (
    "neutral_docx",
    "neutral_odt",
    "neutral_pdf",
    "odt_conditional_text",
    "odt_meta_thumbnail",
    "pdf_actualtext",
    "pdf_catalog_dests",
    "pdf_mrc_substitute",
    "pdf_overlay",
    "pdf_page_labels",
    "pdf_rare_glyphs",
    "pdf_shared_header_xobject",
    "pdf_struct_encrypted",
    "pdf_struct_linear",
    "pdf_struct_objstm",
    "pdf_struct_plain",
)
# (the class, its counterpart): the file a case reads is the counterpart, and that is a file of
# stage A for every class of the table, the ones of stage B included.
STAGE_A_COUNTERPARTS: Final = (
    ("docx_chart_cache", "neutral_docx"),
    ("docx_cropped_image", "neutral_docx"),
    ("docx_data_binding", "neutral_docx"),
    ("docx_glossary", "neutral_docx"),
    ("docx_header_variants", "neutral_docx"),
    ("docx_properties", "neutral_docx"),
    ("docx_smartart", "neutral_docx"),
    ("docx_textbox_fallback", "neutral_docx"),
    ("odt_conditional_text", "neutral_odt"),
    ("odt_meta_thumbnail", "neutral_odt"),
    ("pdf_acrobat_incremental", "neutral_pdf"),
    ("pdf_acrobat_sanitize", "neutral_pdf"),
    ("pdf_actualtext", "neutral_pdf"),
    ("pdf_catalog_dests", "neutral_pdf"),
    ("pdf_incremental", "neutral_pdf"),
    ("pdf_mrc_substitute", "neutral_pdf"),
    ("pdf_named_dests", "neutral_pdf"),
    ("pdf_overlay", "neutral_pdf"),
    ("pdf_page_labels", "neutral_pdf"),
    ("pdf_rare_glyphs", "neutral_pdf"),
    ("pdf_shared_header_xobject", "neutral_pdf"),
    ("pdf_signature", "neutral_pdf"),
    ("pdf_struct_encrypted", "neutral_pdf"),
    ("pdf_struct_linear", "neutral_pdf"),
    ("pdf_struct_objstm", "neutral_pdf"),
    ("pdf_struct_plain", "neutral_pdf"),
    ("pdf_structtree", "neutral_pdf"),
)


@pytest.mark.container
@pytest.mark.parametrize("key", STAGE_A_ENTRIES)
def test_every_entry_of_stage_a_proves_its_class_at_the_file_of_this_run(key: str) -> None:
    """Every class of stage A through all its channels, at the file the run built.

    A class the list of open findings names carries no entry, and in the tree its case
    hands over to the finding case with a skip. No skip stands here: the channel the list
    names has to miss exactly the slots the list names, and no other channel may miss
    anything, so the list is measured and never believed. For every other class no channel
    may miss anything at all. The judgment is channel by channel on purpose: over the whole
    entry a file without any value misses the very same slots as a file with the named
    finding, and would pass.
    """
    module = in_the_image()
    entry = classes()[key]
    stage = entry["stage"]
    named = findings_of_this_run().get(key)
    expected = sorted(named["slots"]) if named else []
    mute = {named["channel"]: tuple(expected)} if named else {}

    result = module.probe(entry, file_of_this_run(key).read_bytes())

    assert stage == "A", key
    assert sorted(result.missing) == expected, key
    assert result.mute == mute, key
    assert result.refused == (), key


@pytest.mark.container
@pytest.mark.parametrize(("key", "counterpart"), STAGE_A_COUNTERPARTS, ids=[key for key, _ in STAGE_A_COUNTERPARTS])
def test_the_channels_of_every_class_find_nothing_in_its_counterpart_of_this_run(key: str, counterpart: str) -> None:
    """The other half of every proof: the channels of a class find nothing in the file that carries no class.

    The counterpart of this run, for the classes of stage B as well: their own file is frozen
    in the tree, the file this case reads is not. A proof whose counter check never ran is a
    channel that may report on anything.
    """
    module = in_the_image()
    table = classes()
    entry = table[key]
    named = entry["counterpart"]
    stage = table[counterpart]["stage"]

    result = module.probe(entry, file_of_this_run(counterpart).read_bytes())

    assert named == counterpart, key
    assert stage == "A", key
    assert sorted(result.found) == [], key


@pytest.mark.container
def test_every_open_finding_of_stage_a_still_holds_at_the_files_of_this_run() -> None:
    """The reason a class of stage A is held open, measured at the files of this run and never remembered.

    The judgment is finding_problems(), the one of the frozen files: the named channel misses
    exactly the named slots and refuses nothing, and every other channel finds everything. The
    list is read when the case runs, so no constant of this module can go stale over it, and a
    list that names no class of stage A leaves nothing to hold here.
    """
    in_the_image()
    named = findings_of_this_run()

    problems = {
        key: finding_problems(named[key], asked_alone(classes()[key], file_of_this_run(key).read_bytes()))
        for key in findings_of(named, stage_a=True)
    }

    assert {key: found for key, found in problems.items() if found} == {}


def halves_of_the_table(
    table: Mapping[str, Mapping[str, Any]],
) -> tuple[list[str], list[tuple[str, str]], list[str]]:
    """What the two lists have to be, from a table.

    The classes of stage A, every (class, counterpart), and the classes whose counterpart is
    NOT a file of stage A: those would need a case in the tree that nobody wrote.
    """
    stage_a = sorted(key for key, entry in table.items() if entry["stage"] == "A")
    pairs = sorted((key, str(entry["counterpart"])) for key, entry in table.items() if entry["counterpart"])
    elsewhere = sorted(key for key, other in pairs if other not in table or table[other]["stage"] != "A")
    return stage_a, pairs, elsewhere


@pytest.mark.container
def test_the_stage_a_halves_of_the_entry_tests_have_a_case_for_every_class_in_this_run() -> None:
    """An empty list of cases is one skipped case and exit 0, so the run holds the two lists itself.

    Against the table of the mount, the pattern of
    test_the_stage_a_half_of_the_audit_has_a_case_for_every_channel_in_this_run.
    """
    in_the_image()
    stage_a, pairs, elsewhere = halves_of_the_table(classes())

    assert list(STAGE_A_ENTRIES) == stage_a
    assert list(STAGE_A_COUNTERPARTS) == pairs
    assert elsewhere == []
    assert (len(stage_a), len(pairs)) == (16, 27)


def test_the_entry_tests_have_a_case_for_every_class_of_the_table() -> None:
    """57 cases in two halves and no rest: 43 in the container, 14 in the tree.

    Every class has its entry case in exactly one half and every class with a counterpart has
    its counter check. A class the table gains is in no list until its case is written, and
    this is where that turns red. The open findings have no list: one case per half reads
    them when it runs, and the two sides of findings_of() leave no key out.
    """
    table = classes()
    named = open_findings()
    stage_a, pairs, elsewhere = halves_of_the_table(table)
    tree = tree_keys()
    sides = findings_of(named, stage_a=True), findings_of(named, stage_a=False)

    assert list(STAGE_A_ENTRIES) == stage_a
    assert sorted([*tree, *STAGE_A_ENTRIES]) == sorted(table)
    assert list(STAGE_A_COUNTERPARTS) == pairs
    assert [key for key, _ in pairs] == table_keys(with_counterpart=True)
    assert elsewhere == []
    assert sorted([*sides[0], *sides[1]]) == sorted(named)
    # Positive control of the two sides, on a list this module makes.
    forged = {"pdf_overlay": {}, "pdf_structtree": {}, "pdf_invented_class": {}}
    assert findings_of(forged, stage_a=True) == ["pdf_overlay"]
    assert findings_of(forged, stage_a=False) == ["pdf_invented_class", "pdf_structtree"]
    assert (len(tree), len(stage_a), len(pairs)) == (14, 16, 27)
