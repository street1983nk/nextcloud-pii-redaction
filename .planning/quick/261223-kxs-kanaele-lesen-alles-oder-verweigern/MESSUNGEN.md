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

## Nachher-Stand (23.12.2026, nach allen vier Aufgaben)

- `check_manifest --strict`: `entries=29 findings=0 open=1`, Exit 1 (gewachsen um die neue
  Klasse Z21; offen bleibt docx_cropped_image wie vorher).
- Messung 1 wiederholt: Zoo-Dateien und Korpus unverändert lesbar; der Kanal pdf_raw_stream
  verweigert auf **keiner** der 31 echten Dateien (Zoo 8, Korpus 23). Eine Korpusdatei
  (de-vermerk-01.pdf) trägt /DecodeParms hinter einer Referenz an zwei Flate-Bildern; der
  Leser löst die Referenz über die Bytes auf, statt zu verweigern.
- Messung 2 wiederholt: die Datei mit beiden Formen trägt in names_dests jetzt BEIDE Werte
  (Baum-Lesung, Katalog-Lesung, Bibliothekssicht); der Baumwert ist nicht mehr stumm.
- Messung 3 wiederholt: der nur gezeichnete Wert der ersten Revision wird gefunden
  (`pdf_revisions:first drawn text of object 3`); die drei eingefrorenen Revisions-Dateien
  finden ihre Slots unverändert über Bytes.
- Vollsuite: siehe SUMMARY.md (Zahlen gewachsen, nichts geschrumpft).

## Mutationsrunden (jede Mutation macht Tests rot)

- Aufgabe 1 (8): LZW-Breitenwechsel, Paeth→Up, unbekannter Filter still, Bild als Problem,
  Kette rückwärts, Probleme nicht verweigert, Hex ohne Leerraum, RunLength-Zählung 256
  statt 257 (überlebte zuerst; gefangen nach dem Byte-genauen Stückvergleich im Test).
- Aufgabe 2 (5): Katalog-Lesung aus dem Sammelziel (überlebte zuerst, weil die
  Bibliothekssicht sie auf der Messdatei verdeckt; gefangen nach dem Pin der drei Lesungen),
  Baum-Lesung weg, Baum liest Werte statt Namen, Katalog über die Bibliothek, Ringschutz weg
  (hängt im Ring-Test in einer Endlosschleife; Lauf abgebrochen, Schutz wiederhergestellt).
- Aufgabe 3 (3): Glyphenlesung aus, ganze Datei statt Stück, Ort ohne Revisionswort.
- Aufgabe e: die fünf roten Läufe vor dem Fix sind die Mutationsbelege (Zählung überspringt
  EPERM; killpg-EPERM verlässt _kill_group in Wache, child und reap_group); ESRCH-Zwilling
  als Positivkontrolle war schon vorher grün.
