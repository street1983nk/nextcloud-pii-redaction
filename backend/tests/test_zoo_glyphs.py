"""Text a page draws as glyph numbers is text: the raw stream channel reads it (quick 261223-gzr).

A writer that embeds a subset of a font draws numbers of that subset, and the ToUnicode map
of the font is the one place that says what they mean (ISO 32000-1, 9.10.2 and 9.10.3).
Measured on 23.12.2026: LibreOffice 26.2.4.2 writes every page as codes of one byte of a
simple font, Word 16.0 writes a heading as codes of two bytes of a Type0 font, and in both
the raw stream channel found nothing without saying that it could not look.

The files here are built from the primitives of phase 3 and carry invented sentinels. That
they are what they claim is held by the two readers of pdf_text_two, which share no line
with the reader under test: every file whose value has to be found is read by them as well.

Every case that ends in "not found" has a twin that differs in one thing and ends in "found",
and the difference between "not there" and "nobody can say" is the subject of half of them.
"""

import functools
import importlib.util
import re
import zlib
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any, Final

import pytest

from tests.test_zoo_class_proof import ZOO, builder, leaky_zoo_asserts, proof, two_revisions
from tests.test_zoo_positive_controls import e2
from tests.zoo_markers import classes

THIS_FILE: Final = Path(__file__)
# Sentinels, no markers of the table, so they may stand here in the clear.
VALUE: Final = "ZOOGLYPHSENTINELQX"
SPACED: Final = "Frau Zoografin Musterwert"
LINE: Final = f"Vermerk {VALUE} zur Akte"
OTHER: Final = "Vermerk ohne den Wert zur Akte"
KIND: Final = "pdf_raw_stream"


@functools.cache
def reader() -> ModuleType:
    """ci/zoo/glyphs.py as a module, loaded inside the test and never at import (plan 02-12)."""
    spec = importlib.util.spec_from_file_location("ci_zoo_glyphs", ZOO / "glyphs.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# -- the files ----------------------------------------------------------------------------------


def numbered(text: str) -> dict[str, int]:
    """The glyph numbers of a subset as LibreOffice gives them: 1, 2, 3 in the order of appearance."""
    return {char: index for index, char in enumerate(dict.fromkeys(text), start=1)}


def codes(text: str, numbers: dict[str, int], width: int) -> bytes:
    """A shown string: the numbers as a hex string, as both writers put them down."""
    return b"<" + "".join(f"{numbers[char]:0{2 * width}X}" for char in text).encode() + b">"


def cmap(numbers: dict[str, int], width: int) -> bytes:
    """A ToUnicode map in the shape of 9.10.3, one bfchar per glyph."""
    top = "F" * 2 * width
    lines = [
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
        "/CMapName /Adobe-Identity-UCS def /CMapType 2 def",
        f"1 begincodespacerange <{'0' * 2 * width}> <{top}> endcodespacerange",
        f"{len(numbers)} beginbfchar",
        *(f"<{number:0{2 * width}X}> <{char.encode('utf-16-be').hex().upper()}>" for char, number in numbers.items()),
        "endbfchar endcmap CMapName currentdict /CMap defineresource pop end end",
    ]
    return "\n".join(lines).encode()


def packed(body: bytes, *, entries: bytes = b"", payload: bytes | None = None) -> bytes:
    """A deflated stream; payload overrides the packed bytes for a damaged one."""
    return builder()._stream(zlib.compress(body) if payload is None else payload, entries + b"/Filter /FlateDecode ")


def font_objects(width: int, tounicode: bytes | None) -> tuple[bytes, ...]:
    """Objects 6 to 9: the font, its map, its descriptor and an embedded program nobody reads.

    One byte per code is the simple TrueType font of LibreOffice without an /Encoding, two
    bytes the Type0 font of Word with Identity-H. Without a map neither of them says what a
    number means.
    """
    link = b"/ToUnicode 7 0 R " if tounicode is not None else b""
    if width == 1:
        font = b"<< /Type /Font /Subtype /TrueType /BaseFont /BAAAAA+Probe /FontDescriptor 8 0 R " + link + b">>"
    else:
        font = (
            b"<< /Type /Font /Subtype /Type0 /BaseFont /BAAAAA+Probe /Encoding /Identity-H "
            + link
            + b"/DescendantFonts"
            b" [<< /Type /Font /Subtype /CIDFontType2 /BaseFont /BAAAAA+Probe /FontDescriptor 8 0 R"
            b" /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> >>] >>"
        )
    descriptor = b"<< /Type /FontDescriptor /FontName /BAAAAA+Probe /Flags 4 /FontFile2 9 0 R >>"
    return font, tounicode or packed(b""), descriptor, packed(b"no program", entries=b"/Length1 10 ")


def drawn_pdf(content: bytes, width: int, tounicode: bytes | None, *, extra: Sequence[bytes] = ()) -> bytes:
    """One page whose content stream is deflated, with F2 as the subset font."""
    make = builder()
    whole = make._page_pdf(b"@", fonts=b"/F1 4 0 R /F2 6 0 R", extra=(*font_objects(width, tounicode), *extra))
    # The primitive writes the content plain; the page of a real writer is packed.
    return whole.replace(make._stream(b"@"), packed(content), 1)


def shown(*strings: bytes) -> bytes:
    """A text object that shows every string for itself, with a jump of the pen in between (P1)."""
    return b"BT /F2 12 Tf 72 600 Td " + b" 120 0 Td ".join(one + b" Tj" for one in strings) + b" ET\n"


def subset_pdf(text: str, width: int, *, cut: int | None = None, tounicode: bytes | None = None) -> bytes:
    """A page that draws the text in a subset font, whole or as two strings."""
    numbers = numbered(LINE + OTHER)
    parts = [text] if cut is None else [text[:cut], text[cut:]]
    mapped = packed(cmap(numbers, width)) if tounicode is None else tounicode
    return drawn_pdf(shown(*(codes(part, numbers, width) for part in parts)), width, mapped)


def asked(blob: bytes, value: str = VALUE, kind: str = KIND) -> Any:
    """One channel alone, with the sentinel as its only slot."""
    return proof().CHANNELS[kind]({"kind": kind, "slots": ["sentinel"]}, blob, {"sentinel": value})


def read_by_others(blob: bytes, value: str = VALUE) -> list[str]:
    """Which of the two other readers sees the value, white space aside: the counter check of a file."""
    flat = "".join(value.split())
    return [name for name, text in proof().page_texts(blob) if flat in "".join(text.split())]


WIDTHS: Final = pytest.mark.parametrize("width", [1, 2], ids=["one-byte", "two-byte"])


# -- the value is there --------------------------------------------------------------------------


@WIDTHS
def test_a_value_drawn_as_glyph_numbers_is_found_and_its_place_names_the_page(width: int) -> None:
    blob = subset_pdf(LINE, width)
    without = subset_pdf(OTHER, width)

    result = asked(blob)
    nothing = asked(without)

    # The premise: no byte of the file, packed or unpacked, carries the value.
    assert not any(proof().raw_hit(piece, VALUE)[0] for _, piece in proof().unpacked_pieces(blob))
    assert read_by_others(blob) == ["pypdf", "pdfminer"]
    assert result.where == {"sentinel": "pdf_raw_stream:drawn text of object 3"}
    assert result.refused == []
    assert "split_runs" not in result.flags
    # The same page without the value: read to its end, so this is "not there" and no refusal.
    assert read_by_others(without) == []
    assert nothing.where == {}
    assert nothing.refused == []


@WIDTHS
@pytest.mark.parametrize("cut", [9, 14, 25])
def test_a_value_drawn_as_two_strings_with_a_jump_between_them_is_found_and_flagged(width: int, cut: int) -> None:
    """The shape of P1 of the spike: the value begins in one string and ends in another."""
    result = asked(subset_pdf(LINE, width, cut=cut))
    # The twin: cut outside the value, so it stands whole in one string and carries no flag.
    whole = asked(subset_pdf(LINE, width, cut=4))

    assert LINE.index(VALUE) < cut < LINE.index(VALUE) + len(VALUE)
    assert result.where == {"sentinel": "pdf_raw_stream:drawn text of object 3"}
    assert "split_runs" in result.flags
    assert result.refused == []
    assert whole.where == result.where
    assert "split_runs" not in whole.flags


def test_a_plain_string_torn_by_kerning_or_by_a_jump_is_found_in_a_font_without_a_map() -> None:
    """The same gap with letters that are letters: WinAnsi says what a code is (9.6.6), and the string is torn."""
    make = builder()
    half = len(VALUE) // 2
    kerned = b"BT /F1 12 Tf 72 600 Td [" + make._ansi(VALUE[:half]) + b" -20 " + make._ansi(VALUE[half:]) + b"] TJ ET\n"
    jumped = b"BT /F1 12 Tf 72 600 Td (" + VALUE[:3].encode() + b") Tj 9 0 Td (" + VALUE[3:].encode() + b") Tj ET\n"
    octal = "".join(f"\\{ord(char):03o}" for char in VALUE).encode()
    escaped = b"BT /F1 12 Tf 72 600 Td (" + octal + b") Tj ET\n"

    found = [asked(make._page_pdf(make.HEAD + content)) for content in (kerned, jumped, escaped)]
    nothing = asked(make._page_pdf(make.HEAD))

    assert [sorted(one.where) for one in found] == [["sentinel"]] * 3
    assert [one.refused for one in found] == [[]] * 3
    assert ["split_runs" in one.flags for one in found] == [False, True, False]
    assert (nothing.where, nothing.refused) == ({}, [])


def test_a_value_with_spaces_is_found_where_the_page_draws_a_jump_instead_of_a_space() -> None:
    numbers = numbered(SPACED)
    words = [codes(word, numbers, 2) for word in SPACED.split()]
    blob = drawn_pdf(shown(*words), 2, packed(cmap(numbers, 2)))
    fewer = drawn_pdf(shown(*words[:2]), 2, packed(cmap(numbers, 2)))

    assert sorted(asked(blob, SPACED).where) == ["sentinel"]
    assert (asked(fewer, SPACED).where, asked(fewer, SPACED).refused) == ({}, [])


def test_the_font_belongs_to_the_graphics_state_and_goes_over_the_parts_of_a_page() -> None:
    """q and Q carry the font (8.4), and an array of contents is one stream (7.8.2): both decide the letters."""
    numbers = numbered(LINE + OTHER)
    text = codes(LINE, numbers, 1)
    saved = b"/F2 12 Tf q /F1 12 Tf BT 72 500 Td (Amt) Tj ET Q BT 72 600 Td " + text + b" Tj ET\n"
    blob = drawn_pdf(saved, 1, packed(cmap(numbers, 1)))
    second = packed(b"BT 72 600 Td " + text + b" Tj ET\n")
    parts = drawn_pdf(b"/F2 12 Tf\n", 1, packed(cmap(numbers, 1)), extra=(second,))
    parts = parts.replace(b"/Contents 5 0 R", b"/Contents [5 0 R 10 0 R]")

    assert sorted(asked(blob).where) == ["sentinel"]
    assert sorted(asked(parts).where) == ["sentinel"]
    # Negative twin: without the restore the numbers belong to F1, which draws other characters.
    assert asked(blob.replace(packed(saved), packed(saved.replace(b" Q ", b"   ")))).where == {}


def test_drawn_text_of_an_old_state_and_of_a_stream_nobody_uses_is_read_as_well() -> None:
    """What a later save replaced and what a clean up forgot is still in the file (pitfall 10)."""
    old = subset_pdf(LINE, 2)
    numbers = numbered(LINE + OTHER)
    new_page = b"5 0 obj\n" + packed(shown(codes(OTHER, numbers, 2))) + b"\nendobj\nstartxref\n0\n%%EOF\n"
    forgotten = subset_pdf(OTHER, 2).replace(
        b"xref\n0 ", b"20 0 obj\n" + packed(shown(codes(LINE, numbers, 2))) + b"\nendobj\nxref\n0 ", 1
    )

    replaced = asked(old + new_page)
    loose = asked(forgotten)
    clean = asked(subset_pdf(OTHER, 2) + new_page)

    assert replaced.where == {"sentinel": "pdf_raw_stream:drawn text of object 3"}
    assert loose.where == {"sentinel": "pdf_raw_stream:drawn text of object 20"}
    assert (clean.where, clean.refused) == ({}, [])


def appended(old: bytes) -> bytes:
    """An incremental update behind the whole file: the old state ends at the first %%EOF."""
    return old + b"5 0 obj\n<< /Note (Endfassung) >>\nendobj\ntrailer\n<< /Prev 0 >>\nstartxref\n9\n%%EOF\n"


def asked_revision(blob: bytes, revision: str) -> Any:
    spec = {"kind": "pdf_revisions", "revision": revision, "slots": ["sentinel"]}
    return proof().pdf_revisions(spec, blob, {"sentinel": VALUE})


def test_a_value_drawn_in_the_first_revision_is_found_by_the_revision_channel() -> None:
    """The slip of quick 261223-kxs, measured first: a first revision written as Word and
    LibreOffice really write (glyph numbers of a subset, ToUnicode map, packed content)
    went through the revision channel without a hit and without a refusal, while the raw
    stream channel found the same value over the map. The channel reads the drawn text of
    the piece it was asked for now, with the same reader and the same refusals.
    """
    blob = appended(subset_pdf(LINE, 2))

    first = asked_revision(blob, "first")
    second = asked_revision(blob, "second")

    # The premise of the slip: no raw byte of the first revision carries the value.
    assert proof().raw_hit(proof().first_revision(blob), VALUE) == (False, False)
    assert first.where == {"sentinel": "pdf_revisions:first drawn text of object 3"}
    assert first.refused == []
    assert second.where == {}, "the appended part does not carry the value"
    assert second.refused == []


def test_a_drawn_value_of_the_appended_part_is_read_by_the_raw_channel_and_never_reported_as_first() -> None:
    """The appended part is deliberately no drawn reading of its own.

    An incremental update names objects of the old state by design (its fonts above all),
    so a drawn reading of that piece alone would refuse nearly every real update; what it
    draws is read by the raw stream channel over the whole file, where those fonts are.
    """
    numbers = numbered(LINE + OTHER)
    new_page = b"5 0 obj\n" + packed(shown(codes(LINE, numbers, 2))) + b"\nendobj\nstartxref\n0\n%%EOF\n"
    blob = subset_pdf(OTHER, 2) + new_page

    first = asked_revision(blob, "first")
    second = asked_revision(blob, "second")
    whole = asked(blob)

    assert proof().revisions(blob) == 2
    assert first.where == {}
    assert first.refused == []
    assert (second.where, second.refused) == ({}, [])
    assert whole.where == {"sentinel": "pdf_raw_stream:drawn text of object 3"}, "the page draws the new content"


def test_a_gap_the_value_fits_is_a_refusal_of_the_revision_as_well() -> None:
    """The same three words as in the raw stream channel: there, not there, nobody can say."""
    blob = appended(subset_pdf(LINE, 2, tounicode=packed(b"")))

    first = asked_revision(blob, "first")

    assert first.where == {}
    assert first.refused == [
        f"the first revision: drawn text of object 3: font 6 {NO_NAME}",
    ]


def test_the_objects_of_an_object_stream_are_objects() -> None:
    """Page, resources and font packed into one object stream (7.5.7), as Word and Acrobat write them."""
    plain = subset_pdf(LINE, 2)
    bodies = {3: b"", 6: b""}
    for number in bodies:
        head = f"\n{number} 0 obj\n".encode()
        start = plain.index(head)
        end = plain.index(b"endobj", start)
        bodies[number] = plain[start + len(head) : end].strip()
        plain = plain[:start] + b"\n" * (end + len(b"endobj") - start) + plain[end + len(b"endobj") :]
    first = b" ".join(f"{number} {offset}".encode() for number, offset in ((3, 0), (6, len(bodies[3]) + 1))) + b" "
    stream = packed(first + bodies[3] + b" " + bodies[6], entries=f"/Type /ObjStm /N 2 /First {len(first)} ".encode())
    blob = plain.replace(b"xref\n", b"90 0 obj\n" + stream + b"\nendobj\nxref\n", 1)

    gone = asked(plain)

    # Without the two objects the numbers are there and nobody says what they mean.
    assert b"/Type /Page " not in blob
    assert gone.where == {}
    assert gone.refused != []
    assert sorted(asked(blob).where) == ["sentinel"]


def test_an_encrypted_file_is_read_in_its_plain_form() -> None:
    from io import BytesIO

    from pypdf import PdfWriter

    out = {}
    for name, text in (("with", LINE), ("without", OTHER)):
        writer = PdfWriter(clone_from=BytesIO(subset_pdf(text, 2)))
        writer.encrypt("", algorithm="AES-256")
        buffer = BytesIO()
        writer.write(buffer)
        out[name] = asked(buffer.getvalue())

    assert sorted(out["with"].where) == ["sentinel"]
    assert "decrypted" in out["with"].flags
    assert (out["without"].where, out["without"].refused) == ({}, [])


@pytest.mark.parametrize("operator", [b"'", b'"'], ids=["quote", "double-quote"])
def test_the_two_operators_that_begin_a_line_show_text_as_well(operator: bytes) -> None:
    numbers = numbered(LINE + OTHER)
    before = b"0 0 " if operator == b'"' else b""
    content = b"BT /F2 12 Tf 72 600 Td " + before + codes(LINE, numbers, 1) + operator + b" ET\n"

    assert sorted(asked(drawn_pdf(content, 1, packed(cmap(numbers, 1)))).where) == ["sentinel"]


def test_a_font_may_come_out_of_a_graphics_state_and_out_of_the_node_above_the_page() -> None:
    """/Font of an ExtGState (8.4.5) and resources a page inherits (7.7.3.4)."""
    numbers = numbered(LINE + OTHER)
    text, mapped = codes(LINE, numbers, 1), packed(cmap(numbers, 1))
    by_state = drawn_pdf(b"BT /F1 9 Tf /G1 gs 72 600 Td " + text + b" Tj ET\n", 1, mapped)
    by_state = by_state.replace(b"/Resources << ", b"/Resources << /ExtGState << /G1 << /Font [6 0 R 12] >> >> ")
    assert sorted(asked(by_state).where) == ["sentinel"]

    # The page names no fonts; the node two levels above it does. A second set under the same
    # names stands in the file with a font nobody can read, so only the right node reads the page.
    fonts = b"/Resources << /Font << /F1 4 0 R /F2 6 0 R >> >>"
    between = b"<< /Type /Pages /Kids [3 0 R] /Count 1 /Parent 2 0 R >>"
    extra = (between, font_objects(1, None)[0], b"<< /Font << /F1 4 0 R /F2 11 0 R >> >>")
    for line, wanted in ((LINE, ["sentinel"]), (OTHER, [])):
        whole = drawn_pdf(shown(codes(line, numbers, 1)), 1, mapped, extra=extra)
        assert whole.count(fonts) == 1
        above = whole.replace(fonts, b"").replace(b"/Parent 2 0 R /MediaBox", b"/Parent 10 0 R /MediaBox")
        above = above.replace(b"/Pages /Kids [3 0 R]", b"/Pages " + fonts + b" /Kids [10 0 R]", 1)
        assert sorted(asked(above).where) == wanted
        assert asked(above).refused == []


def test_the_length_of_a_code_comes_from_the_font_and_not_from_a_map_that_errs() -> None:
    """9.4.3 and 9.7.5.2: one byte in a simple font, two under Identity-H, and what an own CMap says."""
    numbers = numbered(LINE + OTHER)
    simple = cmap(numbers, 1).replace(b"<00> <FF>", b"<0000> <FFFF>")
    identity = cmap(numbers, 2).replace(b"<0000> <FFFF>", b"<00> <FF>")
    own = b"begincmap 1 begincodespacerange <00> <FF> endcodespacerange endcmap"
    one_byte = drawn_pdf(shown(codes(LINE, numbers, 1)), 2, packed(cmap(numbers, 2)), extra=(packed(own),))

    assert sorted(asked(drawn_pdf(shown(codes(LINE, numbers, 1)), 1, packed(simple))).where) == ["sentinel"]
    assert sorted(asked(drawn_pdf(shown(codes(LINE, numbers, 2)), 2, packed(identity))).where) == ["sentinel"]
    assert sorted(asked(one_byte.replace(b"/Encoding /Identity-H", b"/Encoding 10 0 R")).where) == ["sentinel"]
    # Negative twin: the same strings under Identity-H are half as many codes, and none of them is known.
    assert asked(one_byte).where == {}
    assert asked(one_byte).refused != []


def test_an_ocr_layer_whose_map_names_every_code_after_itself_is_read() -> None:
    """The invisible text of a scan: <0000> <FFFF> <0000>, measured on the scans of ci/corpus."""
    themselves = {char: ord(char) for char in LINE}
    mapped = b"begincmap 1 begincodespacerange <0000> <FFFF> endcodespacerange 1 beginbfrange <0000> <FFFF> <0000>"
    blob = drawn_pdf(b"3 Tr " + shown(codes(LINE, themselves, 2)), 2, packed(mapped + b" endbfrange endcmap"))

    assert sorted(asked(blob).where) == ["sentinel"]


def test_a_ligature_and_an_invisible_character_do_not_hide_a_value() -> None:
    drawn = "Schi\ufb00\u00adahrts\u200bamt"
    numbers = numbered(drawn)
    blob = drawn_pdf(shown(codes(drawn, numbers, 2)), 2, packed(cmap(numbers, 2)))

    assert sorted(asked(blob, "Schiffahrtsamt").where) == ["sentinel"]
    assert (asked(blob, "Schiffahrtsbau").where, asked(blob, "Schiffahrtsbau").refused) == ({}, [])


def test_what_looks_like_an_object_inside_a_stream_is_none() -> None:
    """Packed bytes can spell "3 0 obj"; read as an object they would take the place of the page."""
    trap = builder()._stream(b"3 0 obj\n<< /Type /Page /Contents 11 0 R >>\nendobj", b"/Type /Metadata ")
    numbers = numbered(LINE + OTHER)
    blob = drawn_pdf(shown(codes(LINE, numbers, 2)), 2, packed(cmap(numbers, 2)), extra=(trap,))

    assert asked(blob).where == {"sentinel": "pdf_raw_stream:drawn text of object 3"}


# -- nobody can say ------------------------------------------------------------------------------


def broken_maps(width: int) -> dict[str, bytes | None]:
    """The ways a map can be of no use; None is a font that has none at all."""
    numbers = numbered(LINE + OTHER)
    whole = zlib.compress(cmap(numbers, width))
    foreign = {char: number + 100 for char, number in numbers.items()}
    text = cmap(numbers, width)
    return {
        "none": None,
        "empty": packed(b""),
        "cut": packed(b"", payload=whole[: len(whole) // 3]),
        "garbled": packed(b"", payload=b"\x00\x01\x02 this was never deflated \xff"),
        "no-block-end": packed(text.replace(b"endbfchar", b"")),
        "foreign": packed(cmap(foreign, width)),
        "to-null": packed(re.sub(rb"> <[0-9A-F]{4}>\n", b"> <0000>\n", text)),
    }


# A constant, because the collection of the container run has no ci/ to build a file with
# (tests/test_collection_reads_no_files.py). The case below holds it against broken_maps().
NO_NAME: Final = "has a ToUnicode map that names no character"
FAULTS: Final = {
    "cut": NO_NAME,
    # A declared empty stream unpacks to a complete empty map since quick 261223-kxs, so the
    # fault of this font is no longer "does not unpack": the map is there and names nothing.
    "empty": NO_NAME,
    "foreign": "shows a code its map does not name",
    "garbled": "has a ToUnicode map that does not unpack",
    "no-block-end": NO_NAME,
    "none": "carries no ToUnicode map and nothing else that names its characters",
    "to-null": NO_NAME,
}
# The two maps whose stream itself is damaged: since quick 261223-kxs the channel refuses the
# stream as well, by its number (the map is stream 1 of the file, behind the page content).
STREAM_FAULTS: Final = frozenset({"cut", "garbled"})


def test_every_broken_map_has_a_case() -> None:
    assert sorted(broken_maps(1)) == sorted(FAULTS)


@WIDTHS
@pytest.mark.parametrize("fault", FAULTS)
def test_a_font_without_a_usable_map_is_a_refusal_and_never_a_quiet_nothing(width: int, fault: str) -> None:
    numbers = numbered(LINE + OTHER)
    content = shown(codes(LINE, numbers, width))
    result = asked(drawn_pdf(content, width, broken_maps(width)[fault]))
    # Positive control: the same page with its own map is read, and nothing is refused.
    sound = asked(drawn_pdf(content, width, packed(cmap(numbers, width))))

    expected = [f"drawn text of object 3: font 6 {FAULTS[fault]}"]
    if fault in STREAM_FAULTS:
        expected.append("stream 1 says it is deflated and does not unpack to its end")
    assert result.where == {}
    assert result.refused == expected
    assert not any(VALUE in reason for reason in result.refused)
    assert sorted(sound.where) == ["sentinel"]
    assert sound.refused == []


@WIDTHS
def test_the_scan_of_the_eval_harness_calls_such_a_file_void_and_never_clean(width: int) -> None:
    numbers = numbered(LINE + OTHER)
    content = shown(codes(LINE, numbers, width))
    original = subset_pdf(LINE, width)

    blind = e2().scan(drawn_pdf(content, width, None), [VALUE], original=original)
    leak = e2().scan(original, [VALUE], original=original)
    clean = e2().scan(subset_pdf(OTHER, width), [VALUE], original=original)

    assert (blind.word, leak.word, clean.word) == ("void", "leaks", "clean")
    assert KIND in {finding.channel for finding in leak.findings}
    assert not any(VALUE in reason for reason in blind.refused)


@WIDTHS
def test_a_gap_in_the_map_refuses_where_the_value_could_stand_and_only_there(width: int) -> None:
    """One glyph without a character, as LibreOffice leaves a ligature out of its map.

    In the value it hides the value, and saying "not there" would be a guess. Beside other
    text it decides nothing about this value, and a rule that refused on it would never call a
    LibreOffice file with one ligature clean.
    """
    numbers = numbered(LINE + OTHER)
    known = {char: number for char, number in numbers.items() if char != "Q"}
    in_value = asked(drawn_pdf(shown(codes(LINE, numbers, width)), width, packed(cmap(known, width))))
    elsewhere = asked(drawn_pdf(shown(codes("QQ" + OTHER, numbers, width)), width, packed(cmap(known, width))))
    # Positive control: the map without the gap reads both pages.
    sound = asked(drawn_pdf(shown(codes("QQ" + LINE, numbers, width)), width, packed(cmap(numbers, width))))

    assert in_value.where == {}
    assert [reason for reason in in_value.refused if "a code its map does not name" in reason] != []
    assert (elsewhere.where, elsewhere.refused) == ({}, [])
    assert sorted(sound.where) == ["sentinel"]


def test_a_gap_stands_for_up_to_three_characters_and_for_no_more() -> None:
    look, drawn = reader().look, reader().Drawn
    gap = "\ufffd"

    def blind(*runs: str) -> bool:
        return bool(look([drawn(1, runs, ("reason",))], "Schiffahrt").blind)

    assert blind(f"Schi{gap}ahrt"), "ff"
    assert blind(f"Sch{gap}ahrt"), "iff"
    assert blind(f"{gap}iffahrt"), "the value begins inside a glyph"
    assert blind("Schiffa", f"{gap} Ende"), "it ends inside one, in another string"
    assert blind(gap * 4)
    assert not blind(f"Sc{gap}ahrt"), "four letters are no glyph"
    assert not blind(gap * 3), "nine characters do not hold ten"
    assert not blind(f"Schi{gap}ehrt")
    assert not blind("Schi ahrt")
    # A page the value stands on is found, whatever gaps it has beside it.
    found = look([drawn(1, (gap * 9, "Schiffahrt"), ("reason",))], "Schiffahrt")
    assert (found.number, found.torn, found.blind) == (1, False, ())


def test_an_embedded_font_that_names_its_own_glyphs_is_no_plain_text() -> None:
    """Letters as codes of a font whose glyph names say nothing: read as letters they would be a guess."""
    make = builder()
    odd = b" ".join(b"/g" + str(code).encode() for code in range(32, 127))
    fonts = {
        "named": b"/Encoding << /Differences [65 /Z /O /G /L /Y /P /H /S /E /N /T /I /Q /X] >>",
        "odd": b"/Encoding << /Differences [32 " + odd + b"] >>",
        "silent": b"",
    }
    order = "ZOGLYPHSENTIQX"
    content = (
        b"BT /F2 12 Tf 72 600 Td (" + "".join(chr(65 + order.index(char)) for char in VALUE).encode() + b") Tj ET\n"
    )
    answers = {}
    for name, encoding in fonts.items():
        font = b"<< /Type /Font /Subtype /Type1 /BaseFont /ABCDEF+Probe /FontDescriptor 7 0 R " + encoding + b" >>"
        descriptor = b"<< /Type /FontDescriptor /FontName /ABCDEF+Probe /Flags 4 /FontFile 8 0 R >>"
        program = make._stream(b"no program", b"/Length1 10 ")
        answers[name] = asked(make._page_pdf(content, fonts=b"/F2 6 0 R", extra=(font, descriptor, program)))

    assert sorted(answers["named"].where) == ["sentinel"]
    assert [answers[name].where for name in ("odd", "silent")] == [{}, {}]
    assert all(answers[name].refused != [] for name in ("odd", "silent"))


@pytest.mark.parametrize("fault", ["string", "array", "font", "resources"])
def test_a_content_stream_that_breaks_off_or_names_no_font_is_a_refusal(fault: str) -> None:
    numbers = numbered(LINE + OTHER)
    text = codes(LINE, numbers, 1)
    before = shown(codes(OTHER, numbers, 1))
    mapped = packed(cmap(numbers, 1))
    broken = {
        "string": before + b"BT /F2 12 Tf (open " + text + b" Tj ET\n",
        "array": before + b"BT /F2 12 Tf [" + text + b" TJ ET\n",
        "font": b"BT " + text + b" Tj ET\n",
        "resources": shown(text).replace(b"/F2", b"/F9"),
    }[fault]

    result = asked(drawn_pdf(broken, 1, mapped))
    sound = asked(drawn_pdf(before + shown(text), 1, mapped))

    assert result.where == {}
    assert result.refused != []
    assert sorted(sound.where) == ["sentinel"]


def test_no_refusal_about_drawn_text_when_every_value_was_found() -> None:
    """A refusal says that an answer is missing. Where every value was found none is."""
    numbers = numbered(LINE + OTHER)
    page = b"BT /F1 12 Tf 72 700 Td (" + VALUE.encode() + b") Tj ET\n" + shown(codes(LINE, numbers, 2))
    blob = drawn_pdf(page, 2, None)

    both = proof().CHANNELS[KIND]({"kind": KIND}, blob, {"here": VALUE, "gone": VALUE[::-1]})

    assert asked(blob).refused == []
    assert sorted(both.where) == ["here"]
    assert both.refused != []


def test_a_value_the_bytes_show_is_no_question_for_the_drawn_text() -> None:
    """Found in the properties, and a page nobody can read beside it: the answer is there, so nothing is refused."""
    numbers = numbered(LINE + OTHER)
    page = shown(codes(LINE, numbers, 2))
    blob = drawn_pdf(page, 2, None).replace(
        b"trailer\n<< ", b"trailer\n<< /Info << /Title (" + VALUE.encode() + b") >> "
    )

    assert asked(blob).where == {"sentinel": "pdf_raw_stream:raw"}
    assert asked(blob).refused == []


def test_one_reason_is_said_once_however_many_values_it_hides() -> None:
    numbers = numbered(LINE + OTHER)
    blob = drawn_pdf(shown(codes(LINE, numbers, 2)), 2, None)

    both = proof().CHANNELS[KIND]({"kind": KIND}, blob, {"one": VALUE, "two": VALUE[::-1]})

    assert both.where == {}
    assert len(both.refused) == 1


def test_a_stream_nobody_uses_is_refused_when_one_of_the_fonts_it_could_mean_is_unreadable() -> None:
    """Two sets of fonts carry the name. That one of them reads the text does not say that it is the right one."""
    numbers = numbered(LINE + OTHER)
    text = shown(codes(LINE, numbers, 2))
    foreign = {char: number for number, char in enumerate(reversed(numbers), start=1)}
    second = b"<< /Font << /F2 10 0 R >> >>"
    silent = font_objects(2, None)[0]
    blob = drawn_pdf(shown(codes(OTHER, foreign, 2)), 2, packed(cmap(foreign, 2)), extra=(silent, second))
    lost = blob.replace(b"xref\n0 ", b"20 0 obj\n" + packed(text) + b"\nendobj\nxref\n0 ", 1)
    alone = lost.replace(second, b"<< /Fonts << /F2 10 0 R >> >>"[: len(second)], 1).replace(
        b"/Fonts << /F2", b"/Other << /F2"
    )

    assert asked(lost).where == {}
    assert [reason for reason in asked(lost).refused if "object 20" in reason and "font 10" in reason] != []
    # The twin without the second set reads the stream to its end, with the letters of the only font there is.
    assert (asked(alone).where, asked(alone).refused) == ({}, [])


def test_ticks_and_pictures_are_no_text_nobody_can_read() -> None:
    """Forty ticks of an embedded picture font, and a picture whose bytes spell a text operator."""
    make = builder()
    numbers = numbered(LINE + OTHER)
    ticks = b"BT /F3 12 Tf 72 500 Td (" + b"4" * 40 + b") Tj ET\n"
    picture = make._stream(
        b"BT /F9 1 Tf " + codes(LINE, numbers, 2) + b" Tj ET", b"/Type /XObject /Subtype /Image /Width 9 /Height 9 "
    )
    descriptor = b"<< /Type /FontDescriptor /FontName /ABCDEF+ZapfDingbats /Flags 4 /FontFile3 9 0 R >>"

    def page(name: bytes) -> Any:
        font = b"<< /Type /Font /Subtype /Type1 /BaseFont /ABCDEF+" + name + b" /FontDescriptor 12 0 R >>"
        content = shown(codes(OTHER, numbers, 2)) + ticks
        blob = drawn_pdf(content, 2, packed(cmap(numbers, 2)), extra=(picture, font, descriptor))
        return asked(blob.replace(b"/F2 6 0 R", b"/F2 6 0 R /F3 11 0 R", 1))

    assert (page(b"ZapfDingbats").where, page(b"ZapfDingbats").refused) == ({}, [])
    # Positive control: forty codes of a font of letters that names none of them are a gap.
    assert page(b"Garamond").refused != []


def test_a_set_of_fonts_without_the_name_a_stream_uses_is_no_set_it_could_mean() -> None:
    numbers = numbered(LINE + OTHER)
    fewer = b"<< /Font << /F1 4 0 R >> >>"
    blob = drawn_pdf(shown(codes(OTHER, numbers, 2)), 2, packed(cmap(numbers, 2)), extra=(fewer,))
    lost = blob.replace(
        b"xref\n0 ", b"20 0 obj\n" + packed(shown(codes(OTHER * 2, numbers, 2))) + b"\nendobj\nxref\n0 ", 1
    )

    assert (asked(lost).where, asked(lost).refused) == ({}, [])


@pytest.mark.parametrize("code", [0x07, 0x81], ids=["control", "unused"])
def test_a_code_win_ansi_leaves_unused_is_no_letter_nobody_can_read(code: int) -> None:
    """Annex D.2, note 3: an unused code is a bullet; below the space the table has no character at all."""
    make = builder()
    content = b"BT /F1 12 Tf 72 600 Td (" + f"\\{code:03o}".encode() * 40 + b") Tj ET\n"

    assert (asked(make._page_pdf(content)).where, asked(make._page_pdf(content)).refused) == ({}, [])


# -- what stays as it was ------------------------------------------------------------------------


@pytest.mark.parametrize("damage", ["cut-at-once", "garbled"])
def test_a_damaged_content_stream_is_a_refusal_of_the_channel(damage: str) -> None:
    """The known point (d) of quick 261223-gzr, closed by quick 261223-kxs.

    A content stream that declares the deflate filter and does not unpack was passed over
    without a word until then; the channel refuses it with its number now, and still says
    nothing it cannot know about the value.
    """
    numbers = numbered(LINE + OTHER)
    content = shown(codes(LINE, numbers, 2))
    blob = drawn_pdf(content, 2, packed(cmap(numbers, 2)))
    payload = {"cut-at-once": zlib.compress(content)[:2], "garbled": b"\x00\x01 never deflated"}[damage]
    broken = blob.replace(packed(content), packed(b"", payload=payload), 1)

    assert broken != blob
    assert asked(broken).where == {}
    assert asked(broken).refused == ["stream 0 says it is deflated and does not unpack to its end"]
    assert sorted(asked(blob).where) == ["sentinel"]
    assert asked(blob).refused == []


def test_a_value_in_the_bytes_keeps_the_place_it_always_had() -> None:
    make = builder()
    blob = make._page_pdf(make.HEAD + make._text(72, 600, LINE))

    assert asked(blob).where == {"sentinel": "pdf_raw_stream:raw"}


@pytest.mark.parametrize(
    "blob",
    [
        b"",
        b"%PDF-1.7\n%%EOF",
        b"1 0 obj << /Type /Page /Parent 1 0 R /Contents 1 0 R >> endobj %%EOF",
        b"1 0 obj 1 0 R endobj 2 0 obj << /Contents 1 0 R /Type /Page /Resources 1 0 R >> endobj",
        b"1 0 obj " + b"[" * 5000 + b" endobj",
        b"1 0 obj " + b"<<" * 5000 + b"/A (" + b"(" * 5000 + b" endobj",
        b"1 0 obj << /Type /ObjStm /N 99999999 /First 9 >> stream\n1 0 1 0 1 0 endstream endobj",
        b"1 0 obj << /Type /Page /Contents [1 0 R 1 0 R 9 0 R null 5] >> stream\n(a) Tj /F Tf Q Q gs TJ endstream",
    ],
    ids=["nothing", "head", "self-parent", "ring", "arrays", "dictionaries", "greedy", "odd-operands"],
)
def test_a_prepared_file_ends_the_walk_and_not_the_run(blob: bytes) -> None:
    assert asked(blob).where == {}


def test_a_map_of_a_foreign_shape_cannot_grow_without_a_bound() -> None:
    spaces, known = reader().cmap(
        b"2 begincodespacerange <00> <FFFF> <0000000000> <FFFFFFFFFF> endcodespacerange "
        b"4 beginbfrange <00000000> <FFFFFFFF> <0041> <05> <01> <0041> <01> <03> [<0041> <0042>] <20> <22> <0061> "
        b"endbfrange 1 beginbfchar <30> <D800> endbfchar"
    )

    assert spaces == ()
    assert known == {1: "A", 2: "B", 0x20: "a", 0x21: "b", 0x22: "c"}


# -- the frozen file of Word, and the rules over this module --------------------------------------


def test_the_heading_of_the_word_file_is_read_out_of_the_page_and_not_only_out_of_the_bookmark() -> None:
    """Z01 at its frozen file: the heading stands in the outline as text and on the page as numbers."""
    module = proof()
    entry = classes()["pdf_structtree"]
    blob = (ZOO / "files" / "pdf_structtree.pdf").read_bytes()
    pieces = reader().read(blob, dict(module.unpacked_pieces(blob)[1:]), module.stream_spans(blob))

    heading = reader().look(pieces, entry["markers"]["heading"])
    alternative = reader().look(pieces, entry["markers"]["alt_text"])

    assert heading.number is not None
    assert heading.torn is False
    # The alternative text is no drawn text, and the page is read without a gap.
    assert (alternative.number, alternative.blind) == (None, ())


def test_two_revisions_of_nothing_but_bytes_are_no_drawn_text() -> None:
    assert asked(two_revisions(b"1 0 obj\n<< /A (b) >>\nendobj\n", b"")).refused == []


def test_the_assert_gate_of_the_zoo_passes_this_module_as_well() -> None:
    clean = leaky_zoo_asserts(THIS_FILE.read_text(encoding="utf-8"))

    assert clean == []
