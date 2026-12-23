# Messungen zu quick 261223-kxs: Kanäle lesen alles oder verweigern

Alle Messungen vom 23.12.2026, auf main e712b49, vor jeder Änderung. Die Skripte liegen
neben dieser Datei; Fundorte sind Slot- und Kanalnamen, nie Marker (T-04-04).

## Vorher-Stand (gefordert)

- `python ci/zoo/check_manifest.py ci/zoo --strict`: `entries=28 findings=0 open=1`, Exit 1
  (offen ist docx_cropped_image, Z07, wie auf main).
- Vollsuite `uv run pytest -q` aus backend/: **4516 passed, 373 skipped**, Exit 0 (343,9 s).

## Messung 1: Welche Ströme der Rohstrom-Leser heute übergeht (measure_streams.py)

Je Datei und je Strom: Filter aus dem Wörterbuch, Rolle (Subtype/Type), was geschieht.

ci/zoo/files (8 PDFs, Stufe B): **nichts übergangen.** 182 Ströme FlateDecode gelesen
(darunter 8 XRef mit Predictor 12: entpackt, aber die Prädiktor-Kodierung bleibt heute
in den Bytes), 144 roh gelesen.

pii-corpus-public (23 echte Behörden-PDFs): übergangen werden ausschließlich Bildfilter:

    31 Ströme in 14 Dateien | DCTDecode      | Image | übergangen
     5 Ströme in  2 Dateien | CCITTFaxDecode | Image | übergangen

Kein ASCIIHex, ASCII85, LZW oder RunLength im Korpus; keine beschädigten und keine zu
großen Ströme. Folgerung: Bildfilter dürfen NIE eine Verweigerung der Datei sein (14 von
23 echten Dateien wären sonst ungültig); die Textfilter werden gelesen, alles andere
(beschädigt, zu groß, unbekannter Filter) wird eine benannte Verweigerung statt eines
stummen Übergehens.

## Messung 2: Benannte Ziele, Katalog-Verzeichnis gegen Namensbaum (measure_dests.py)

Drei gebaute Dateien (Primitive der Phase 3): nur Katalog-/Dests-Verzeichnis (PDF 1.1,
die Form von LibreOffice/Chromium/reportlab), nur Namensbaum /Names /Dests (PDF 1.2,
die Form von Acrobat), beide zugleich mit verschiedenen Prüfwerten.

    katalog: pypdf named_destinations = [Katalogwert]          -> gelesen
    baum:    pypdf named_destinations = [Baumwert]             -> gelesen
    beide:   pypdf named_destinations = [NUR der Katalogwert]  -> der Baumwert ist STUMM

pypdf liest entweder/oder: steht das Katalog-Verzeichnis in der Datei, wird der ganze
Namensbaum nicht gelesen. Ein Wert im Baum einer Datei mit beiden Formen rutschte durch.
Folgerung (Entscheid im Auftrag): names_dests liest beide Formen getrennt und erklärt
(eigene Leser je Form), und das Katalog-Verzeichnis wird eigene Zoo-Klasse (Stufe A,
LibreOffice).

## Messung 3: Revisionskanal und Glyphennummern (measure_revision_glyphs.py)

Eine erste Revision, deren Seiteninhalt den Prüfwert als Zwei-Byte-Glyphennummern einer
Teilschrift mit ToUnicode-Map zeichnet (die Form, die Word und LibreOffice wirklich
schreiben, gemessen in quick 261223-gzr), dahinter eine angehängte zweite Revision:

    roh in erster revision: (False, False)
    pdf_revisions:first  where={}  refused=[]        <- der Wert rutscht STUMM durch
    pdf_raw_stream (ganze Datei): drawn text of object 3  <- die Map-Lesung findet ihn

Die drei eingefrorenen Revisions-Dateien des Zoos finden ihre Slots heute über Bytes
(pdf_incremental: first stream 3; pdf_signature: second; pdf_acrobat_incremental: first),
der Durchrutscher liegt also NICHT in den Zoo-Dateien, sondern in der gemessenen
Schreibform. Folgerung: pdf_revisions liest die gezeichnete Schrift des befragten Stücks
über ci/zoo/glyphs.py, mit denselben Verweigerungen für blinde Stellen.

## Nachher-Stand

Siehe SUMMARY.md nach Abschluss der Arbeit.
