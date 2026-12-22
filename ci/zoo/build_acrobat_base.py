#!/usr/bin/env python3
"""The base files of both Acrobat rounds (plans 04-15 and 04-13), written as raw PDF bytes.

Why this exists, and why it uses no library at all. Both Acrobat classes name
pdf_raw_stream as a proof channel on a value that stands in the drawn page text:
Z19 on the text under an unapplied redaction mark, Z20 on the text of the first
revision. Measured on 2026-12-22 on this machine, the recipe's own step 1 cannot
be met with the tools it names:

| base built with                            | pdf_text_two | pdf_raw_stream |
|--------------------------------------------|--------------|----------------|
| LibreOffice 26.2.4.2, Carlito               | finds it     | finds nothing  |
| LibreOffice 26.2.4.2, font set to Helvetica | finds it     | finds nothing  |
| this file                                   | finds it     | finds it       |

LibreOffice writes the body text as subset glyph numbers (<01020304...>Tj), so a
raw search cannot find a marker in it whatever font is asked for. The two Word
PDFs already in the zoo pass pdf_raw_stream only because their markers sit in a
heading, a destination name and an alt text, which are literal in the object
area; their drawn text is glyph-coded just the same.

A base from PyMuPDF would carry the marker literally, but PyMuPDF is the library
that redacts later, and the owner rule of 2026-12-22 keeps the counter-check off
the pattern of the implementation. Hence raw bytes and a base-14 font, which is
referenced and not embedded: the text stands in the content stream as readable
characters, and no code of the product touched the file.

The owner decision of 2026-12-22 ("der sorgfaeltige Weg") chose this over the
two cheaper options: building with PyMuPDF, or dropping the raw channel from the
closed class table.

Since the signature round of plan 04-13 (22.12.2026, owner decision D-04-02) this
file writes five bases and not two. The three new ones are the documents that
round started from, and they are written here so that the input of a frozen file
can be rebuilt byte for byte instead of being remembered: two bases without any
value for the signature class Z05, one small and one large, and one large base
with the value of the class P2 in its drawn text. Why they look the way they do
stands at SIGNATURE_ROUND below.

The marker values are read from classes.json and never stand here (T-04-04). The
files are written outside the repository: they are inputs of the hand round, not
corpus files, and the corpus gate refuses what no manifest names.

Usage:
    python3 ci/zoo/build_acrobat_base.py <output-directory>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final

HERE: Final = Path(__file__).resolve().parent
CLASSES: Final = HERE / "classes.json"

# The slot each class puts into the drawn text, the name of the base file, and how many
# annex pages it carries behind the two pages of the file note.
#
# Why the two bases differ in length, measured on 22.12.2026 and not assumed. Acrobat
# writes a save in one of two ways, and it chooses by file size:
#
#   6136 bytes    Ctrl+S rewrites the whole file   1 revision, nothing in front of it
#   347130 bytes  Ctrl+S appends the change        2 revisions, the first one is the
#                                                  complete original document
#
# Z20 is made of exactly that append, so its base has to be large enough for Acrobat to
# choose it. The run with 6 KB was repeated with the web optimisation of the save
# settings turned off and came out the same, so the setting is not what decides it.
#
# This is a finding beyond this plan: the leak class every authority knows, the stale
# revision still sitting in the file, does not appear at all below some file size. A
# test corpus of small files would have shown an Acrobat that looks harmless. Real case
# files are never that small.
#
# Z19 needs no append, so its base stays short and readable.
ROUND: Final = (
    ("pdf_acrobat_sanitize", "marked_text", "acrobat_base_sanitize.pdf", 0),
    ("pdf_acrobat_incremental", "old_revision", "acrobat_base_incremental.pdf", 120),
)
# The signature round of plan 04-13, run by hand on 22.12.2026 with the same Acrobat
# (owner decision D-04-02: Acrobat instead of JSignPdf). Same shape as ROUND, and an
# empty key means the base carries no value at all, only the neutral text below.
#
# Z05 pdf_signature keeps its two values in the name of the signer and in the reason
# of the signature, never in the page text, so its base carries none. It was built
# twice, small and large, because the round had to measure whether the size decides
# here as it does for Z20. It does not: the FIRST signature rewrote both files whole
# and left one revision, at 3978 bytes as at 347803 bytes; Acrobat appends only once
# a file is signed already. The frozen file of Z05 comes from the small base.
#
# P2 pdf_incremental starts from the third base, large and with its value in the
# drawn text. That class is still open (see the recipe), and its base stands here all
# the same, because it is the measured input of the file the open question is about.
SIGNATURE_ROUND: Final = (
    ("", "", "signatur_basis_klein.pdf", 0),
    ("", "", "signatur_basis_gross.pdf", 120),
    ("pdf_incremental", "old_revision", "inkrementell_basis.pdf", 120),
)
# What a base without a value carries in the sentence that names the value elsewhere.
# It is no marker and says so, which is why it may stand here in the clear.
NEUTRAL: Final = "OHNE KANARIENWERT"
# Lines per annex page, and the page count the large base reaches with them. Both stand
# here so the test can hold the size that was measured to work.
ANNEX_LINES: Final = 28
LARGE_ENOUGH: Final = 300_000

# The base-14 fonts, referenced and never embedded. Their names are the reason the drawn text
# stays readable in the content stream, and that is the whole point of the raw channel.
FONTS: Final = (("F1", "Helvetica"), ("F2", "Helvetica-Bold"), ("F3", "Times-Roman"))
# WinAnsiEncoding is cp1252, so German umlauts are single bytes and the marker stays ASCII.
ENCODING: Final = "cp1252"

# One line of the document: font key, size in points, and the text. An empty font key is a
# blank line, which is why the leading is set per line instead of once for the page.
type Line = tuple[tuple[str, int, str], ...]

AUTHORITY: Final = "Musterbehörde der Freien und Hansestadt"
UNIT: Final = "Amt für Bürgerangelegenheiten, Fachbereich 3, Sachgebiet Akteneinsicht"
STREET: Final = "Rathausmarkt 1, 20095 Hamburg"


def vermerk(value: str) -> tuple[Line, ...]:
    """The two pages of the base document: a file note of the kind an IFG request produces."""
    first = (
        ("F2", 16, AUTHORITY),
        ("F1", 9, UNIT),
        ("F1", 9, STREET),
        ("", 0, ""),
        ("F1", 9, "Musterbehörde, Rathausmarkt 1, 20095 Hamburg"),
        ("F1", 11, "Herrn"),
        ("F1", 11, "Antragsteller nach dem Informationsfreiheitsgesetz"),
        ("F1", 11, "Postfach 10 20 30"),
        ("F1", 11, "20001 Hamburg"),
        ("", 0, ""),
        (
            "F1",
            9,
            "Aktenzeichen 04-15-ZOO           Bearbeitung Fachbereich 3           Blatt 1 von 2",
        ),
        ("", 0, ""),
        (
            "F2",
            12,
            "Betreff: Akteneinsicht, Herausgabe in Kopie, Prüfung auf personenbezogene Daten",
        ),
        ("", 0, ""),
        ("F1", 11, "Sehr geehrte Damen und Herren,"),
        ("", 0, ""),
        (
            "F1",
            11,
            "zu Ihrem Antrag auf Akteneinsicht teilen wir Ihnen mit, dass die Unterlagen des",
        ),
        (
            "F1",
            11,
            "Vorgangs geprüft und in Kopie herausgegeben werden. Die Prüfung auf",
        ),
        (
            "F1",
            11,
            "personenbezogene Daten ist abgeschlossen; die betroffenen Stellen sind in der",
        ),
        ("F1", 11, "Herausgabefassung unkenntlich gemacht."),
        ("", 0, ""),
        (
            "F1",
            11,
            f"Die betroffene Angabe lautet {value} und steht in diesem Absatz im",
        ),
        (
            "F1",
            11,
            "sichtbaren Flächentext der Seite, nicht in einer Anmerkung und nicht in den",
        ),
        (
            "F1",
            11,
            "Metadaten. Sie ist der einzige Wert dieses Dokuments, der geschützt gehört.",
        ),
        ("", 0, ""),
        (
            "F1",
            11,
            "Die Rechtsgrundlage der Unkenntlichmachung ergibt sich aus Paragraph 5 des",
        ),
        ("F1", 11, "Informationsfreiheitsgesetzes in Verbindung mit Artikel 6 der"),
        (
            "F1",
            11,
            "Datenschutz-Grundverordnung. Gegen diesen Bescheid kann innerhalb eines Monats",
        ),
        ("F1", 11, "nach Bekanntgabe Widerspruch erhoben werden."),
        ("", 0, ""),
        ("F1", 11, "Mit freundlichen Grüßen"),
        ("", 0, ""),
        ("", 0, ""),
        ("F1", 11, "Im Auftrag"),
        ("F3", 11, "Sachbearbeitung Fachbereich 3"),
    )
    second = (
        ("F2", 12, "Anlage 1: Übersicht der geprüften Unterlagen"),
        ("", 0, ""),
        (
            "F1",
            10,
            "Lfd. Nr.     Unterlage                                   Blätter      Ergebnis",
        ),
        (
            "F1",
            10,
            "1            Antrag vom 3. November                      2            herausgegeben",
        ),
        (
            "F1",
            10,
            "2            Stellungnahme des Fachbereichs              4            teilweise",
        ),
        (
            "F1",
            10,
            "3            Interner Vermerk zur Rechtslage             1            teilweise",
        ),
        (
            "F1",
            10,
            "4            Schriftwechsel mit der Fachbehörde          7            herausgegeben",
        ),
        ("", 0, ""),
        (
            "F1",
            11,
            "Die Spalte Ergebnis nennt nur den Umfang der Herausgabe. Welche Stellen",
        ),
        (
            "F1",
            11,
            "unkenntlich gemacht wurden, ergibt sich aus der Herausgabefassung selbst.",
        ),
        ("", 0, ""),
        ("F1", 9, "Aktenzeichen 04-15-ZOO           Blatt 2 von 2"),
    )
    return first, second


def annex(start: int) -> Line:
    """One annex page: the running list a real file note carries behind it.

    The numbering runs on across the pages instead of repeating, so the pages differ
    from one another and the document reads like a list, not like a copy.
    """
    head = (
        ("F2", 11, f"Anlage 2, Fortsetzung ab laufender Nummer {start}"),
        ("", 0, ""),
    )
    rows = tuple(
        (
            "F1",
            10,
            f"{number:5d}    Vorgang {number:05d}    geprüft    ohne personenbezogene Angabe",
        )
        for number in range(start, start + ANNEX_LINES)
    )
    return head + rows


def escape(text: str) -> str:
    """A PDF string literal: the three characters that end or nest it get a backslash."""
    for char, replacement in (("\\", r"\\"), ("(", r"\("), (")", r"\)")):
        text = text.replace(char, replacement)
    return text


def content(lines: Line) -> bytes:
    """One uncompressed content stream: the text stands in it as readable characters.

    An empty font name is a blank line, which is why the leading is set per line and not once.
    """
    body = [b"BT", b"56 786 Td"]
    for font, size, text in lines:
        if not font:
            body.append(b"0 -14 Td")
            continue
        body.append(f"/{font} {size} Tf".encode("ascii"))
        body.append(b"(" + escape(text).encode(ENCODING, errors="replace") + b") Tj")
        body.append(f"0 -{size + 5} Td".encode("ascii"))
    body.append(b"ET")
    return b"\n".join(body) + b"\n"


def document(pages: tuple[Line, ...]) -> bytes:
    """A PDF written object by object with a real xref table, no library in the way."""
    fonts = " ".join(f"/{name} {index} 0 R" for index, (name, _) in enumerate(FONTS, start=3))
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",  # filled in below, once the page object numbers are known
    ]
    for _, base in FONTS:
        objects.append(
            f"<< /Type /Font /Subtype /Type1 /BaseFont /{base} /Encoding /WinAnsiEncoding >>".encode("ascii")
        )
    first_page = len(objects) + 1
    kids = []
    for offset, lines in enumerate(pages):
        page_number = first_page + offset * 2
        stream = content(lines)
        kids.append(f"{page_number} 0 R")
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << {fonts} >> >> /Contents {page_number + 1} 0 R >>"
            ).encode("ascii")
        )
        objects.append(b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream")
    objects[1] = (f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>").encode("ascii")

    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for number, payload in enumerate(objects, start=1):
        offsets.append(len(out))
        out += str(number).encode("ascii") + b" 0 obj\n" + payload + b"\nendobj\n"
    start = len(out)
    out += b"xref\n0 " + str(len(objects) + 1).encode("ascii") + b"\n"
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("ascii")
    out += b"trailer\n<< /Size " + str(len(objects) + 1).encode("ascii") + b" /Root 1 0 R >>\n"
    out += b"startxref\n" + str(start).encode("ascii") + b"\n%%EOF\n"
    return bytes(out)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: build_acrobat_base.py <output-directory>", file=sys.stderr)
        return 2
    target = Path(argv[1])
    if not target.is_dir():
        print(f"not a directory: {target}", file=sys.stderr)
        return 2
    if target.resolve() == HERE or HERE in target.resolve().parents:
        print(
            "the base files stay outside the repository (recipe acrobat.md)",
            file=sys.stderr,
        )
        return 2
    table = json.loads(CLASSES.read_text(encoding="utf-8"))
    entries = {entry["key"]: entry for entry in table["entries"]}
    for key, slot, name, annex_pages in ROUND + SIGNATURE_ROUND:
        value = entries[key]["markers"][slot] if key else NEUTRAL
        pages = vermerk(value) + tuple(annex(1 + number * ANNEX_LINES) for number in range(annex_pages))
        blob = document(pages)
        if annex_pages and len(blob) < LARGE_ENOUGH:
            print(
                f"{name}: only {len(blob)} bytes, too small for Acrobat to append",
                file=sys.stderr,
            )
            return 1
        (target / name).write_bytes(blob)
        carried = f"slot {slot} of {key}" if key else "no value, the neutral text"
        print(f"{name}: {len(blob)} bytes, {len(pages)} pages, {carried}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
