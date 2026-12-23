"""Ob pdf_revisions einen Wert verliert, den die alte Revision nur als Glyphennummern zeichnet.

Aufruf: uv run python measure_revision_glyphs.py <proof.py> [zoo-datei ...]   (aus backend/)

Baut die Form, die LibreOffice und Word wirklich schreiben (Teilschrift, ToUnicode-Map,
entpackter Seiteninhalt als Glyphennummern), haengt eine zweite Revision an und fragt den
Revisionskanal nach dem Wert. Dazu je uebergebener Zoo-Datei: wo der Kanal seine Slots heute
findet (Fundorte sind Slot- und Kanalnamen, nie Werte). Der Wert ist ein Pruefwert dieses
Skripts und kein Marker der Tabelle.
"""

import importlib.util
import json
import sys
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
VALUE = "ZOOREVGLYPHSENTINEL"
LINE = f"Vermerk {VALUE} zur Akte"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def cmap(numbers: dict[str, int]) -> bytes:
    lines = [
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
        "/CMapName /Adobe-Identity-UCS def /CMapType 2 def",
        "1 begincodespacerange <0000> <FFFF> endcodespacerange",
        f"{len(numbers)} beginbfchar",
        *(f"<{number:04X}> <{char.encode('utf-16-be').hex().upper()}>" for char, number in numbers.items()),
        "endbfchar endcmap CMapName currentdict /CMap defineresource pop end end",
    ]
    return "\n".join(lines).encode()


def drawn_first_revision(make) -> bytes:
    """Eine Seite, deren Inhalt den Wert als Zwei-Byte-Glyphennummern zeichnet (Word-Form)."""
    numbers = {char: index for index, char in enumerate(dict.fromkeys(LINE), start=1)}
    shown = b"<" + "".join(f"{numbers[char]:04X}" for char in LINE).encode() + b">"
    content = b"BT /F2 12 Tf 72 600 Td " + shown + b" Tj ET\n"
    packed_map = make._stream(zlib.compress(cmap(numbers)), b"/Filter /FlateDecode ")
    font = (
        b"<< /Type /Font /Subtype /Type0 /BaseFont /BAAAAA+Probe /Encoding /Identity-H "
        b"/ToUnicode 7 0 R /DescendantFonts [<< /Type /Font /Subtype /CIDFontType2 "
        b"/BaseFont /BAAAAA+Probe /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) "
        b"/Supplement 0 >> >>] >>"
    )
    whole = make._page_pdf(b"@", fonts=b"/F1 4 0 R /F2 6 0 R", extra=(font, packed_map))
    return whole.replace(make._stream(b"@"), make._stream(zlib.compress(content), b"/Filter /FlateDecode "), 1)


def main(argv: list[str]) -> int:
    proof = load(Path(argv[0]).resolve(), "measured_proof")
    make = load(REPO / "ci" / "make_index_fixtures.py", "measured_fixtures")

    old = drawn_first_revision(make)
    blob = old + b"5 0 obj\n<< /Note (Endfassung) >>\nendobj\ntrailer\n<< /Prev 0 >>\nstartxref\n9\n%%EOF\n"
    spec = {"kind": "pdf_revisions", "revision": "first", "slots": ["sentinel"]}
    finding = proof.pdf_revisions(spec, blob, {"sentinel": VALUE})
    raw = proof.raw_hit(proof.first_revision(blob), VALUE)
    whole_file = proof.pdf_raw_stream({}, blob, {"sentinel": VALUE})
    print(f"revisionen: {proof.revisions(blob)}")
    print(f"roh in erster revision: {raw}")
    print(f"pdf_revisions:first where={finding.where} refused={finding.refused}")
    print(f"pdf_raw_stream (ganze datei, seit gzr ueber die map): where={whole_file.where}")

    for given in argv[1:]:
        path = Path(given).resolve()
        table = json.loads((REPO / "ci" / "zoo" / "classes.json").read_text(encoding="utf-8"))
        entry = next(one for one in table["entries"] if one["key"] == path.stem)
        blob = path.read_bytes()
        for channel in entry["proof"]:
            if channel["kind"] != "pdf_revisions":
                continue
            wanted = {slot: entry["markers"][slot] for slot in channel["slots"]}
            found = proof.pdf_revisions(channel, blob, wanted)
            print(f"{path.name} pdf_revisions:{channel.get('revision', 'first')}: "
                  f"where={found.where} refused={found.refused}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
