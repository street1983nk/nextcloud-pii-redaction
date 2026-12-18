---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 11
subsystem: testing
tags: [leak-zoo, stage-b, word-com, powershell, frozen-files, cross-check]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-02: ci/zoo/classes.json, check_manifest.py und die Binärregeln; 04-07: ci/zoo/proof.py mit probe() und den sieben Kanälen"
  - phase: 03-positionsindex-und-dokumentmodell
    provides: "ci/make_index_fixtures.py und backend/tests/index_markers.py: dieselben Fälle als selbst geschriebenes Roh-XML"
provides:
  - "ci/zoo/build_windows.ps1: Word-COM-Erzeuger der Stufe B, eine Funktion je Klassenschlüssel, ein Kindprozess mit Zeitgrenze und eigenem Bauordner je Klasse, Protokollzeile je Datei als JSON"
  - "ci/zoo/recipes/stage_b.md: Rezept je Klasse mit Werkzeug, Schritten, Nachweiskanal, gemessenen Grenzen und Wirklichkeitsbezug"
  - "ci/zoo/manifest.stage_b.json: neun eingefrorene Einträge mit sha256, Byte-Zahl und Herstellungsprotokoll"
  - "ci/zoo/files/: zwei PDF-Klassen, sieben DOCX-Klassen, die zurückgehaltene docx_cropped_image.docx und beide Gegenkontrollen"
  - "backend/tests/test_zoo_stage_b.py: Festnagelung, Protokoll, Klassennachweis, Gegenkontrolle und der nachgemessene Grund der Zurückhaltung"
  - "backend/tests/test_zoo_cross_phase3.py: derselbe Kanal für beide Hälften einer Doppelklasse, Abweichung als Befund"
affects: [04-15, 04-16, 04-18, 04-21, 05-18]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Der Erzeuger liest die Marker aus ci/zoo/classes.json, statt sie zu kopieren: kein Kanarienwert steht im Skript"
    - "Keine Byte-Gleichheit: Datei fest, Hash fest, Rezept fest, Eigenschaft bei jedem Lauf neu bewiesen"
    - "Eine Abweichung zwischen Roh-XML und echtem Erzeugnis ist eine Warnung mit beiden Fundlisten, kein Testfehler"
    - "Gegenkontrolle derselben Bauart mit einer eigenen Textmarke statt eines Kanarienwerts, damit kein Markerwert zweimal vergeben wird"
    - "Kein COM-Aufruf bekommt einen Pfadausdruck direkt: jeder Pfad geht durch eine Hülle mit [string] $Path (Quick 261218-ol6)"
    - "Eine eingefrorene Datei ohne Manifesteintrag wird im Testmodul festgenagelt, und ein Test misst den Grund ihrer Zurückhaltung bei jedem Lauf nach"

key-files:
  created:
    - ci/zoo/build_windows.ps1
    - ci/zoo/recipes/stage_b.md
    - ci/zoo/manifest.stage_b.json
    - ci/zoo/files/pdf_structtree.pdf
    - ci/zoo/files/pdf_named_dests.pdf
    - ci/zoo/files/docx_textbox_fallback.docx
    - ci/zoo/files/docx_smartart.docx
    - ci/zoo/files/docx_chart_cache.docx
    - ci/zoo/files/docx_data_binding.docx
    - ci/zoo/files/docx_glossary.docx
    - ci/zoo/files/docx_header_variants.docx
    - ci/zoo/files/docx_properties.docx
    - ci/zoo/files/docx_cropped_image.docx
    - ci/zoo/files/stage_b_neutral.pdf
    - ci/zoo/files/stage_b_neutral.docx
    - backend/tests/test_zoo_stage_b.py
    - backend/tests/test_zoo_cross_phase3.py
  modified: []

key-decisions:
  - "Z03 (Seitenlabels) wird nicht erfunden: Word schreibt überhaupt kein /PageLabels, gemessen am Katalog der erzeugten PDF. Den Marker als Fließtext einzusetzen, damit der Rohkanal ihn findet, wäre ein Scheinnachweis"
  - "Z01 braucht Überschriften-Lesezeichen: der Fließtext einer Word-PDF ist glyphenkodiert und für keinen Kanal dieser Klasse lesbar; als Lesezeichentitel steht die Überschrift im Klartext"
  - "Z04 beweist sich über den Rohkanal, nicht über den Namensbaum: Word schreibt /Outlines mit direkten Zielen und kein /Names"
  - "Die Gegenkontrolle der Stufe B trägt die Textmarke ZOONEUTRALSTAGEB als Überschrift, nicht im Fließtext, weil der Fließtext nicht auffindbar ist"
  - "Die neu gebaute stage_b_neutral.pdf wird behalten und ihr Pin gezogen (Owner 18.12.2026): die Gegenkontrolle soll aus einem Lauf mit einem Word stammen, und nur so stammen beide Hälften aus derselben Herstellung"
  - "Z07 (beschnittenes Bild) bleibt ohne Manifesteintrag, obwohl die Datei gebaut und eingefroren ist: der Nachweiskanal verweigert auf diesem Rechner und in der CI das Urteil. Nachgemessen statt übernommen, mit Eintrag und ohne"

patterns-established:
  - "Jede nicht ausgelieferte Klasse trägt im Rezept eine gemessene Grenze, und ein Test hält das: Schweigen über eine fehlende Klasse ist ein Testfehler"
  - "Der Erzeuger sichert die geänderten Word-Optionen des Benutzerprofils und stellt sie am Ende wieder her"
  - "Eine Klasse liefert ganz oder gar nicht: das Kind baut in einen eigenen Ordner, nur status built verschiebt dessen Inhalt nach ci/zoo/files"

requirements-completed: []

# Metrics
duration: 11h
completed: 2026-12-18
---

# Phase 4 Plan 11: Leckklassen der Stufe B (Word) Summary

**Neun der elf Klassen dieses Plans liegen eingefroren und bei jedem Lauf neu bewiesen im Baum: zwei PDF-Klassen, sieben Word-DOCX-Klassen und beide Gegenkontrollen; Z03 ist als mit Word unmöglich belegt, Z07 ist gebaut, eingefroren und festgenagelt, aber bewusst ohne Manifesteintrag, weil sein Nachweiskanal hier kein Urteil gibt.**

## Performance

- **Duration:** rund 11 Stunden über den Tag, davon etwa fünf Stunden Ursachensuche am Speicherhänger von Word, die in zwei Quick-Pläne gelaufen ist
- **Tasks:** 3 von 3, Aufgabe 2 nach den beiden Quicks vollständig ausgeliefert
- **Files created:** 17
- **Tests dieses Plans:** 50 in `test_zoo_stage_b.py` (50 laufen, 0 übersprungen), 16 in `test_zoo_cross_phase3.py` (14 laufen, 2 übersprungen, 2 Befunde als Warnung)

## Was ausgeliefert ist

Alle neun Einträge sind mit `probe` gegen die **eingefrorene** Datei belegt, nicht gegen
eine früher gebaute: `missing` leer, `refused` leer, alle Slots gefunden. Die Fundorte
sind gemessen und stehen je Klasse auch im Rezept.

| Klasse | Schlüssel | Bauzeit | Nachweis am eingefrorenen Stand |
|---|---|---|---|
| Z01 Strukturbaum | `pdf_structtree` | (08:20) | `alt_text` über `pdf_structure:struct_alt`, `heading` über `pdf_raw_stream` |
| Z04 Benannte Ziele | `pdf_named_dests` | (08:20) | `dest_name` über `pdf_raw_stream` (Lesezeichentitel) |
| Z10 Textfeld-Fallback | `docx_textbox_fallback` | 5,2 s | `choice` und `fallback` in `word/document.xml` |
| Z11 SmartArt | `docx_smartart` | 4,3 s | beide Marker in `word/diagrams/data1.xml` **und** in `drawing1.xml` (Mitglied für Mitglied nachgezählt; `probe` nennt den ersten Fundort) |
| Z12 Diagramm-Cache | `docx_chart_cache` | 9,8 s | `chart_xml` in `word/charts/chart1.xml`, `embedded_xlsx` in `word/embeddings/Microsoft_Excel_Worksheet.xlsx!xl/sharedStrings.xml` |
| Z13 Datenbindung | `docx_data_binding` | 5,2 s | `custom_xml` in `word/document.xml` **und** `customXml/item1.xml`, `bound_control` nur im Hauptteil |
| Z14 Glossar | `docx_glossary` | 3,9 s | `glossary` in `word/glossary/document.xml` (und zusätzlich im Hauptteil) |
| Z15 Kopfzeilenvarianten | `docx_header_variants` | 4,1 s | `header_first` in `header3.xml`, `header_even` in `header1.xml`, `header_odd` in `header2.xml`, je genau ein Teil |
| Z17 Dokumenteigenschaften | `docx_properties` | 4,1 s | alle drei Marker in `docProps/core.xml`; `app.xml` und `custom.xml` tragen keinen |
| Gegenkontrolle PDF | `stage_b_neutral.pdf` | 4,2 s | Textmarke gefunden, alle Klassenkanäle finden nichts |
| Gegenkontrolle DOCX | `stage_b_neutral.docx` | 4,2 s | Textmarke in `word/document.xml` gefunden, alle Klassenkanäle finden nichts |

Der Erzeugerlauf vom 18.12.2026 um 18:06 meldet `built=9 timeout=0 failed=0`.
`python ci/zoo/check_manifest.py ci/zoo` endet mit 0 und zählt jetzt
`entries=22 findings=0 open=7` (vorher `entries=15 ... open=14`).

**Die behaltene Gegenkontrolle.** Der Lauf hat `stage_b_neutral.pdf` neu geschrieben.
Owner-Entscheid vom 18.12.2026: die neue Datei wird behalten und ihr Pin gezogen, weil
die Gegenkontrolle aus **einem** Lauf mit **einem** Word stammen soll; nur so stammen
beide Hälften aus derselben Herstellung. Neuer Pin selbst nachgerechnet:
`d512cd959986273b050914634f450d9d5706a6acadfd834fd2f5529ac5233389`, 27425 Byte (vorher
`113f542832397f8159ed85b9fbe971b748dcf74589227ae51ab7feaf6d3e8824`). Die DOCX-Hälfte
ist neu: `2c8e781e8d3a36d1c9b50223c0c63988269aca9b61bae984ae618d743f0596af`, 13488 Byte.
Beide stehen in `NEUTRAL_PINS`, weil die Manifestschlüssel `neutral_pdf` und
`neutral_docx` zu Plan 04-10 gehören; `MISSING_NEUTRAL` ist ersatzlos weg, eine
fehlende Gegenkontrolle ist jetzt wieder ein glatter Testfehler.

## Was nicht ausgeliefert ist und warum

| Klasse | Schlüssel | Grund |
|---|---|---|
| Z03 Seitenlabels | `pdf_page_labels` | **Mit Word unmöglich.** Der PDF-Export schreibt überhaupt kein `/PageLabels`; der Katalog der erzeugten Datei trägt nur `/Lang`, `/MarkInfo`, `/Metadata`, `/Pages`, `/StructTreeRoot`, `/Type`, `/ViewerPreferences`. Die von pypdf gemeldeten Labels sind der rechnerische Ersatz der Bibliothek. Vorschlag: Acrobat (04-15) oder qpdf (Stufe A) |
| Z07 beschnittenes Bild | `docx_cropped_image` | **Gebaut, eingefroren, festgenagelt, aber ohne Eintrag**, siehe die eigene Messung unten |

### Z07: geprüfte Entscheidung, keine übernommene Annahme

Die Übergabe vom Morgen sagte, Z07 müsse draußen bleiben. Diese Begründung war
geschrieben, als Z07 gar nicht baubar war, und ist damit überholt: die Datei ist seit
18:06 da (24920 Byte, 5,3 s Bauzeit). Deshalb beide Wege gefahren und gemessen:

| Lauf | Ergebnis |
|---|---|
| Bruchstück **mit** `docx_cropped_image` (10 Einträge), `pytest tests/test_zoo_stage_b.py tests/test_zoo_class_proof.py` | **2 Fälle rot** (dazu der erwartete Pin-Fehler der neuen Gegenkontrolle, der ohnehin zu ziehen war) |
| Bruchstück **ohne** (9 Einträge), derselbe Satz | grün |

`probe` auf der fertigen Datei antwortet `missing = ['cropped_margin']` und
`refused = ['tesseract is not available, so this channel gives no verdict']`. Die beiden
Fälle und die genauen Zeilen:

- `tests/test_zoo_class_proof.py::test_every_delivered_entry_proves_its_class_through_its_own_channels[docx_cropped_image]`,
  Zeile 877: `assert sorted(result.missing) == []`. Danach stünde Zeile 878
  `assert result.refused == ()` an, die ebenso fiele.
- `tests/test_zoo_stage_b.py::test_every_frozen_class_proves_itself_through_its_own_channels[docx_cropped_image]`,
  Zeile 209: derselbe `assert sorted(result.missing) == []`.

**Ursache, nicht Symptom:** der Vertrag der Klasse nennt `embedded_image_ocr` mit
`deu+eng`. Auf diesem Rechner liegt Tesseract 5.4.0 unter
`C:\Program Files\Tesseract-OCR`, außerhalb des Suchpfads und ohne `deu`; das Abbild
`ubuntu-24.04` der GitHub-Runner bringt Tesseract gar nicht mit. Der Kanal verweigert
also hier **und** in der CI das Urteil, und ein Eintrag würde nicht etwa einen Fehler in
der Datei melden, sondern das Fehlen eines Werkzeugs.

**Festgehalten ist das an drei Stellen**, damit es niemand erneut herausfindet: im Rezept
unter Z07 mit beiden Testnamen und beiden Zeilennummern, hier, und als Test. Die Datei
liegt nicht ungeprüft im Baum: `HELD_BACK_PINS` nagelt sie mit sha256 und Byte-Zahl fest
(T-04-32 gilt für jede eingefrorene Datei, nicht nur für die mit Eintrag), und
`test_every_held_back_file_still_has_the_reason_that_holds_it_back` misst den Grund bei
jedem Lauf nach: gibt der Kanal eines Tages doch ein Urteil, fällt dieser Test mit der
Aufforderung, den Eintrag zu schreiben. Eine Annahme, die niemand mehr nachprüft, kann
so nicht entstehen.

## Der Speicherhänger: Ursache gefunden, zwei Quicks

Den ganzen Tag hing jedes DOCX-Speichern. Die Ursache ist gefunden und behoben, und sie
war weder Word noch das harte Beenden, das ich früher am Tag als wahrscheinlichste
Ursache notiert hatte:

**`Join-Path` gibt in Windows PowerShell 5.1 einen String in einer PSObject-Hülle
zurück. Diese Hülle ging direkt an COM, und Words `SaveAs2` drehte damit endlos.**

Behoben in Quick **261218-ol6** (`7566f43`, `b0576ff`, `b085168`, `f0b7c96`): jeder
Pfad geht jetzt durch eine Hüllfunktion mit `[string] $Path`-Parameter
(`Save-ZooDocx`, `Add-ZooPicture`, `Export-Pdf`), die Umwandlung passiert am Binder.
Das Tor dazu ist `backend/tests/test_zoo_builder_com_paths.py` (6 Tests, liest den
Erzeuger als Text, läuft also auch in CI auf Linux, mit Positiv- und Gegenkontrolle).
Derselbe Quick hat den Bauordner je Klasse eingeführt: eine Klasse liefert ganz oder
gar nicht, weil ein hängender Lauf vorher die eingefrorene `stage_b_neutral.pdf`
überschrieben hatte.

Quick **261218-g3s** davor (`41af632`, `f73ed19`, `57d2905`) hat die Zeitgrenze je
Klasse und den Kindprozess je Klasse gebaut: statt sechzehn Minuten Stille steht eine
hängende Klasse jetzt nach drei Minuten mit Namen in der Ausgabe.

Was der Fehlersuche vorher im Weg stand, gehört zur Lehre dazu: die Messungen vom
Vormittag ("mit Bild hängt es, ohne Bild nicht", "eine Stunde früher ging alles") waren
richtig gemessen und trotzdem falsch gedeutet, weil alle Klassen mit Bild, Textfeld oder
Steuerelement ihren Pfad über `Join-Path` bekamen und die reine Textprobe nicht.

## Gemessene Eigenheiten von Word, die im Rezept stehen

- **Fließtext einer Word-PDF ist nicht im Klartext auffindbar.** Word bettet Teilschriften
  mit eigener Kodierung ein, der Inhaltsstrom trägt Glyphennummern (`<0001000200020003>`).
  Deshalb braucht Z01 die Überschriften-Lesezeichen, und deshalb trägt die Gegenkontrolle
  ihre Textmarke als Überschrift.
- **Kein Namensbaum.** Z04 erzeugt `/Outlines` mit direktem `/Dest`, pypdf
  `named_destinations` bleibt leer. Befund für Phase 5: wer benannte Ziele nur im
  Namensbaum sucht, übersieht jede Word-Datei.
- **Textfeld-Fallback ist nicht zweigexklusiv.** Word spiegelt Text und Alternativtext in
  `mc:Choice` und `mc:Fallback`. Dazu steht im Fallback `o:gfxdata`, eine base64-Kopie der
  Form, in der eine Rohsuche nichts findet: eigener Befund für Phase 5.
- **SmartArt spiegelt den Knotentext** in `data1.xml` und `drawing1.xml`; am eingefrorenen
  Stand stehen beide Marker in beiden Teilen.
- **Diagramm-Cache:** Rubrikenname in `word/charts/chart1.xml`, zweiter Marker in
  `word/embeddings/Microsoft_Excel_Worksheet.xlsx!xl/sharedStrings.xml`. Mit 9,8 s die
  langsamste Klasse, weil Excel dafür startet.
- **Datenbindung:** der gebundene Wert steht in `customXml/item1.xml` **und** im
  Hauptteil; wer nur den Hauptteil schwärzt, lässt die gebundenen Daten stehen, und beim
  nächsten Öffnen trägt Word sie wieder ein.
- **Glossar:** der Platzhaltertext eines Inhaltssteuerelements landet als `w:docPart` in
  `word/glossary/document.xml`. Der Weg über eine Vorlage scheitert, weil `SaveAs2` von
  `.dotx` nach `.docx` den Glossarteil fallen lässt (gemessen).
- **Windows PowerShell 5.1 und ausgelassene COM-Parameter:** `SetPlaceholderText` nimmt
  nur eine einzige Form an, nämlich `InvokeMember` mit
  `DispatchWrapper($null)` als VBScript-"Nothing". Acht andere Formen wurden gemessen und
  stehen mit ihrer Fehlermeldung im Rezept, damit sie niemand erneut probiert.
- **Kopfzeilen:** `header1.xml` trägt die gerade, `header2.xml` die ungerade,
  `header3.xml` die erste Seite; die Nummerierung folgt der Schreibreihenfolge.
- **Dokumenteigenschaften:** Autor, Titel und Stichwörter landen alle drei in
  `docProps/core.xml`. `docProps/custom.xml` entsteht nur, weil der Erzeuger eine eigene
  Eigenschaft setzt, und trägt selbst keinen Kanarienwert.

## Kreuztest gegen Phase 3: zwei neue Befunde

`test_zoo_cross_phase3.py` führt beide Hälften einer Doppelklasse durch denselben Kanal
und vergleicht Kanal, Teil und Flaggen. Von elf Paaren laufen jetzt **neun** (vorher
eines), zwei überspringen mit genanntem Grund (die fehlenden Hälften aus 04-10 und
04-13). Sieben Paare sind **ohne Abweichung**. Zwei melden einen Befund, und beide sind
genau das, wofür dieser Test gebaut wurde: das selbst geschriebene Roh-XML der Phase 3
bildet Word an einer Stelle anders ab als Word selbst.

| Befund | Word schreibt | Roh-XML der Phase 3 schreibt | Was das für Phase 5 heißt |
|---|---|---|---|
| `docx_data_binding/custom_xml` gegen `docx_custom_xml` | Fund in `word/document.xml` (der gebundene Wert steht zusätzlich im Hauptteil) | Fund in `customXml/item1.xml` | Ein Schwärzer, der nur auf dem Fixture kalibriert wurde, sucht die gebundenen Daten an einer Stelle. Word legt sie an beide |
| `docx_header_variants/header_first` gegen `docx_header_first` | erste Seite in `word/header3.xml` | erste Seite in `word/header1.xml` | Die Nummer sagt nichts über die Bedeutung. Wer `header1.xml` für die erste Seite hält, schwärzt in echten Word-Dateien die falsche Kopfzeile |

Beide sind Warnungen mit beiden Fundlisten, keine Testfehler: genau die Form, die Phase 3
und Phase 5 auswerten können. Die zwei Befunde des Baus stehen weiter:

1. **Der Rohkanal nennt als Fundort immer `raw`.** Auf einer PDF-Klasse kann der Vergleich
   deshalb Kanal und Flaggen prüfen, aber nicht das Objekt in der Datei. Auf den
   ZIP-Klassen ist der Fundort der Mitgliedsname und der Vergleich scharf, was die beiden
   Befunde oben erst sichtbar gemacht hat. Die Positivkontrolle benutzt einen Fall, den
   kein Kanal lesen kann (`pdf_ocr_bitmap`, Marker nur als Pixel).
2. **Phase 3 hat für den Strukturbaum einer PDF gar keinen Fall.** `pdf_structtree`,
   `pdf_page_labels`, `docx_cropped_image`, `docx_smartart` und `docx_chart_cache` haben
   kein Gegenstück im Namensraum der Phase 3; das steht als Liste im Testmodul.

Die Markernamensräume sind nachweislich getrennt: kein Zoo-Marker ist Teilzeichenkette
eines Phase-3-Markers und umgekehrt, mit Positivkontrolle.

## Task Commits

1. **Task 1: Erzeugerskript und Rezepte** - `6784b15` (feat)
2. **Task 2: Erzeugerlauf, Einfrieren und Nachweis** - `1139aa2` (feat), vollendet durch
   `2683091` (feat) nach den beiden Quicks
3. **Task 3: Kreuztest gegen die Phase-3-Fixtures** - `75c8f78` (test)

Dazwischen, als eigene Quick-Pläne und nicht als stille Abweichung dieses Plans:
`41af632`, `f73ed19`, `57d2905` (261218-g3s) und `7566f43`, `b0576ff`, `b085168`,
`f0b7c96` (261218-ol6).

**Plan metadata:** diese SUMMARY, eigener docs-Commit. STATE.md, ROADMAP.md und
REQUIREMENTS.md bleiben dem Hauptlauf vorbehalten (Parallelbetrieb mit 04-08 und 04-10).
**Nicht gepusht:** Phase 4 bleibt bis Plan 04-18 bewusst ungepusht.

## Files Created/Modified

- `ci/zoo/build_windows.ps1` - elf Klassenfunktionen plus Gegenkontrolle, Kindprozess mit
  Zeitgrenze und eigenem Bauordner je Klasse, jeder COM-Pfad durch eine `[string]`-Hülle,
  Protokollzeile je Datei, Optionen des Benutzerprofils gesichert und wiederhergestellt
- `ci/zoo/recipes/stage_b.md` - Rezept je Klasse, die Tabelle der acht COM-Aufrufformen,
  die PSObject-Hülle als gemessene Ursache, die Auslieferung je Klasse mit Bauzeit und
  Fundort, die Z07-Messung mit beiden Testnamen
- `ci/zoo/manifest.stage_b.json` - neun Einträge mit sha256, Byte-Zahl, Build-Nummer
  16.0.20625.20232, Betriebssystem, Datum, Rezeptpfad. Aus `classes.json` und den echten
  Dateien erzeugt, nicht von Hand getippt
- `ci/zoo/files/` - zwei PDF-Klassen, sieben DOCX-Klassen, die zurückgehaltene
  `docx_cropped_image.docx` und beide Gegenkontrollen, binär nach den Regeln aus 04-02
- `backend/tests/test_zoo_stage_b.py` - beide Gegenkontrollen festgenagelt,
  `MISSING_NEUTRAL` entfernt, `HELD_BACK_PINS` samt zwei Tests ergänzt
- `backend/tests/test_zoo_cross_phase3.py` - unverändert seit `75c8f78`, läuft jetzt
  neun statt einem Paar

## Deviations from Plan

**1. [Rule 3 - Blockade] Z01 wird mit Überschriften-Lesezeichen exportiert**
- **Found during:** Aufgabe 2, erster Nachweislauf
- **Issue:** Mit `CreateBookmarks = 0` meldete `probe` `missing ['heading']`: der Marker steht im Inhaltsstrom nur als Glyphennummern und ist für `pdf_structure` und `pdf_raw_stream` unsichtbar.
- **Fix:** Export mit `wdExportCreateHeadingBookmarks`; die Überschrift wird zum Lesezeichentitel und steht im Klartext in der Datei.
- **Verification:** `probe` findet beide Fundorte, `missing` leer, `refused` leer.

**2. [Rule 2 - fehlende Gegenkontrolle] Eigene Gegenkontrolle der Stufe B**
- **Issue:** Die Manifestschlüssel `neutral_pdf` und `neutral_docx` gehören zu Plan 04-10 (LibreOffice, Stufe A) und liegen nicht im Baum. Ohne Gegenkontrolle derselben Bauart wäre "nichts gefunden" nicht von "Datei fehlt" zu unterscheiden.
- **Fix:** `neutral_stage_b` baut im selben Lauf eine neutrale Datei mit der Textmarke `ZOONEUTRALSTAGEB` (kein Kanarienwert, damit kein Marker doppelt vergeben wird), im Test mit sha256 festgenagelt, und ein Test belegt, dass diese Datei wirklich gelesen wird. Beide Hälften liegen jetzt vor.

**3. [Rule 1 - Fehler im eigenen Skript] `-Only` nahm eine Kommaliste nicht an**
- **Issue:** Auf einer POSIX-Shell kommt `-Only "a,b,c"` als eine Zeichenkette an; der Filter traf dann nichts und der Lauf endete lautlos mit 0.
- **Fix:** Der Filter zerlegt an Kommas, und ein unbekannter Schlüssel ist jetzt ein Abbruch statt eines leeren Laufs.

**4. [Festlegung] Die Reihenfolge in `neutral_stage_b`: erst die PDF, dann das DOCX**
- **Begründung:** Damit eine Gegenkontrolle für die PDF-Klassen auch dann entsteht, wenn der DOCX-Teil nicht geschrieben werden kann.

**5. [Rule 2 - eine eingefrorene Datei ohne Pin wäre ungeprüft] `HELD_BACK_PINS`**
- **Issue:** `docx_cropped_image.docx` liegt im Baum und steht in keinem Bruchstück. `test_every_proof_file_that_is_checked_in_is_pinned_and_unchanged_after_the_checkout` (04-02) überspringt eine Datei ohne Eintrag; niemand hätte gemerkt, wenn ein Auschecken sie verändert.
- **Fix:** Pin mit sha256 und Byte-Zahl im Testmodul, dazu ein zweiter Test, der den Grund der Zurückhaltung bei jedem Lauf nachmisst statt ihn zu glauben.

**6. [Umfang] Zwei von elf Klassen fehlen im Bruchstück**
- Z03 ist mit Word unmöglich (belegt), Z07 ist gebaut und hängt am fehlenden Werkzeug
  des Nachweiskanals (gemessen, beide Wege gefahren). Kein Ersatz, keine Erfindung, jede
  mit gemessener Grenze im Rezept; ein Test hält diese Pflicht.

## Issues Encountered

- **Zwei Verstöße gegen die Owner-Regel vom 14.11.2026 (Agenten nie `python -` oder `python -c`)** am Vormittag, und ein dritter beim Abschluss dieses Plans: ein `python -c` zum Lesen von `classes.json` lief ins Leere und hat nichts verändert. Danach nur noch Skriptdateien mit Pfad, auch für Einzeiler.
- **Mehrfaches hartes Beenden von Word** am Vormittag. Das war nicht die Ursache des
  Hängers (die PSObject-Hülle war es), aber es hat die Suche in die falsche Richtung
  gelenkt. Der Erzeuger meldet zurückgebliebene Instanzen jetzt als Protokollzeile.
- **Word-Optionen im Benutzerprofil.** `CheckSpellingAsYouType` und
  `AutoFormatAsYouTypeReplacePlainTextEmphasis` standen nach einem abgebrochenen Lauf auf
  falsch und wurden auf die Standardwerte zurückgesetzt. Der Erzeuger sichert und
  restauriert diese Schalter jetzt selbst.
- **Parallelbetrieb:** Plan 04-10 hat `ci/zoo/build_ci.py`, `ci/zoo/manifest.stage_a.json`,
  `ci/zoo/recipes/stage_a.md`, `backend/tests/test_container_zoo_build.py`,
  `backend/tests/test_zoo_class_proof.py` und `.github/workflows/sandbox.yml` geändert.
  Keine dieser Dateien wurde von mir angefasst.

## Quality Gates

Im Ordner `backend`, vor dem Commit:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_zoo_stage_b.py` | 50 passed |
| `uv run pytest -q tests/test_zoo_cross_phase3.py` | 14 passed, 2 skipped, 2 Befunde als Warnung |
| `uv run pytest -q tests/test_zoo_class_proof.py` | 44 passed, 48 skipped |
| `uv run pytest -q tests/test_zoo_manifest.py` | 33 passed |
| `uv run pytest -q tests/test_zoo_builder_com_paths.py` | 6 passed |
| `uv run pytest` (Volllauf) | 3668 passed, 285 skipped, 5 failed; alle fünf vorbestehend und außerhalb dieses Plans (siehe unten) |
| `uv run ruff check --no-cache . ../ci` | All checks passed |
| `uv run ruff format --check --no-cache . ../ci` | 236 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | kein Befund |
| `python ci/zoo/check_manifest.py ci/zoo` | exit 0, `entries=22 findings=0 open=7` |

**Die fünf roten Tests des Volllaufs, alle vorbestehend und alle in Stufe A (Plan 04-10):**
`test_every_class_the_table_gives_to_this_plan_has_a_recipe`,
`test_the_preflight_names_a_class_the_table_added_to_this_plan`,
`test_the_committed_fragment_is_the_one_the_builder_writes`,
`test_the_fragment_carries_every_entry_of_this_plan_without_a_hash` und
`test_the_recipe_describes_every_class_of_this_plan`, alle in
`tests/test_container_zoo_build.py`. Beschrieben in
`.planning/quick/261218-ol6-join-path-huelle-in-com-aufrufen-des-stu/deferred-items.md`.
Nachgeprüft und nicht geglaubt: die Fehlermeldungen nennen `pdf_page_labels`,
`pdf_rare_glyphs` und `pdf_struct_plain`, also die Klassentabelle gegen
`ci/zoo/build_ci.py` und `recipes/stage_a.md`. Keine dieser Dateien habe ich angefasst,
und keine der fünf liest `manifest.stage_b.json`. Nicht behoben, weil außerhalb des
Umfangs; gemeldet statt versteckt.

Die beiden roten Tests der früheren Fassung dieser SUMMARY
(`test_collection_reads_no_files.py` und `test_index_office_display.py`) sind im Volllauf
dieses Abends grün.

## Positive Controls

- **Gegenkontrolle:** alle Klassenkanäle finden in beiden neutralen Dateien nichts, und
  dieselben Dateien geben ihre eigene Textmarke her (also werden sie wirklich gelesen).
- **Z07-Entscheidung:** beide Wege gefahren statt einen zu glauben, mit Eintrag rot und
  ohne Eintrag grün, und der Grund wird jetzt bei jedem Lauf nachgemessen.
- **Fundorte je Mitglied:** die Aussage "der Marker steht in diesem Teil" ist nicht aus
  `probe` abgelesen (das beim ersten Treffer aufhört), sondern Mitglied für Mitglied
  nachgezählt. So kam heraus, dass SmartArt beide Marker in beide Teile schreibt und
  dass `docProps/app.xml` und `custom.xml` keinen tragen.
- **Befundmeldung des Kreuztests:** ein Paar, das abweichen muss (Marker nur als Pixel),
  liefert nachweislich eine andere Lesung; ohne diese Kontrolle wäre die Warnung tot.
  Zwei echte Befunde sind heute dazugekommen.
- **Markerhygiene:** die Suche nach allen 44 Markern findet keinen in den beiden
  Testmodulen und keinen im Erzeuger, aber alle in `classes.json`.
- **Assert-Tor:** das Tor aus 04-07 feuert an einer gefälschten Zeile und lässt beide
  neuen Module durch.
- **Rezeptpflicht:** der Test, der für jede nicht ausgelieferte Klasse eine gemessene
  Grenze im Rezept verlangt, war beim Umschreiben des Rezepts rot, weil mein neuer
  Absatz den Abschnittsfinder auf eine frühere Fundstelle gelenkt hat. Erst nach dem
  Umformulieren grün: der Test lebt.

## Known Stubs

Keine Attrappe. Was fehlt, fehlt sichtbar: `pdf_page_labels` und `docx_cropped_image`
stehen nicht in `manifest.stage_b.json` und werden von `check_manifest.py --strict`
namentlich als offen gemeldet (Plan 04-21).

## Threat Flags

Keine neue Angriffsfläche. Die drei Threats des Plans:

| Threat | Gegenmaßnahme | Beleg |
|---|---|---|
| T-04-30 (Repudiation, Herkunft) | Herstellungsprotokoll je Eintrag mit Build 16.0.20625.20232, Betriebssystem, Datum, Rezeptpfad | `test_every_entry_names_the_build_the_system_the_day_and_the_recipe`, `test_the_recipe_names_the_build_number_of_every_entry` |
| T-04-31 (Repudiation, falsches Fixture) | Kreuztest beider Hälften durch denselben Kanal, Abweichung als benannter Befund | `test_both_halves_of_a_double_class_answer_the_same_channel` mit Positivkontrolle, heute mit zwei echten Befunden |
| T-04-32 (Tampering, Auschecken) | Binärregeln aus 04-02, sha256 und Byte-Zahl je Datei im Test, auch für die Dateien ohne Manifesteintrag | `test_every_frozen_file_is_the_one_the_fragment_pins`, `test_every_neutral_file_is_pinned_here_because_it_carries_no_manifest_entry`, `test_every_held_back_file_is_pinned_here_too` |

## Next Phase Readiness

- **Offen, mit Werkzeugfrage:** Z07 braucht `tesseract-ocr` samt `tesseract-ocr-deu` in
  der Prüfstufe (Plan 04-18) oder eine Behandlung der Kanalverweigerung als
  Containerfall in `test_zoo_class_proof.py`. Die Datei liegt gebaut und gepinnt bereit;
  danach ist nur noch der Eintrag zu schreiben, kein Neubau nötig.
- **Z03 gehört umgehängt:** Word kann es nicht; Acrobat (04-15) oder qpdf (Stufe A)
  können es. Das ist eine Vertragsänderung an `classes.json` und damit Owner-Sache.
- **Stufe A (04-10) hat fünf rote Tests** an der Klassentabelle gegen `build_ci.py` und
  `recipes/stage_a.md`, siehe oben. Gehört vor dem Phasentor (04-21) geklärt.
- **Phase 5 (05-18)** bekommt fünf Befunde geschenkt: kein Namensbaum bei Word, kein
  Klartext im Fließtext einer Word-PDF, `o:gfxdata` als base64-Kopie im
  Textfeld-Fallback, der gebundene Wert zusätzlich im Hauptteil, und die Kopfzeilen-
  Nummerierung, die nichts über die Bedeutung sagt.

## Self-Check: PASSED

- Alle 17 Dateien liegen im Baum: Erzeuger, Rezept, Bruchstück, zwei PDF-Klassen, acht
  DOCX-Dateien, beide Gegenkontrollen, zwei Testmodule.
- Alle Commits stehen in der Historie: `6784b15`, `1139aa2`, `75c8f78`, `2683091` und die
  sieben Commits der beiden Quicks.
- `python ci/zoo/check_manifest.py ci/zoo` endet mit 0 (`entries=22 findings=0 open=7`).
- Jeder hier genannte sha256 ist selbst nachgerechnet, keiner übernommen.
- Kein Commit dieses Plans enthält eine Datei außerhalb von `files_modified`;
  `backend/pyproject.toml`, `backend/uv.lock`, `.planning/STATE.md`, `ROADMAP.md` und
  `REQUIREMENTS.md` wurden nicht angefasst. Nichts wurde gepusht.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
