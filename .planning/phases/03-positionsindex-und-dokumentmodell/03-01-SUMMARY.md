---
phase: 03-positionsindex-und-dokumentmodell
plan: 01
status: complete
subsystem: test-infrastructure, ci-fixtures
tags: [wave-0, DOC-01, DOC-02, DOC-03, DOC-04, T-03-01, T-03-02, gegenprobe, fixtures]
requires: []
provides:
  [
    ci/make_index_fixtures.py (79 Testdateien, 86 Fallklassen, ohne PyMuPDF),
    backend/tests/index_markers.py (MARKERS, CLASS_HINTS, COUNTERPARTS, PIXEL_ONLY, NORMALIZED_NAME, SYNTHETIC_TEXT, fingerprint, marker),
    OFFICE_PARTS im Bauer (Teil je Office-Markierung),
    Blockschrift-PDF pdf_ocr_bitmap ohne Pillow,
    AST-Tore gegen pymupdf/fitz, gegen Markierungen im Klartext in Asserts und für den Tabellengleichstand,
  ]
affects:
  [
    03-02, 03-06, 03-07, 03-09, 03-11, 03-14, 03-15,
  ]
tech-stack:
  added: []
  patterns:
    [
      Fixtures als rohe PDF-Objekte und rohes XML (Gegenprobe-Regel),
      Markierung = Kanarienwert plus Großbuchstaben-Suffix (P/D/O je Format), präfixfrei,
      Asserts tragen nur Wahrheitswerte, Markierungen nur als fingerprint (AST-Tor über die Testdatei),
      Tabellengleichstand über ast.literal_eval statt Import,
    ]
key-files:
  created:
    - ci/make_index_fixtures.py
    - backend/tests/index_markers.py
    - backend/tests/test_ci_index_fixtures.py
  modified: []
decisions:
  - "Markierungstabelle als volles Literal in beiden Dateien, damit der Test sie per ast.literal_eval vergleichen kann"
  - "pdf_tounicode: der Kanarienwert bleibt in den Rohbytes ganz, das Suffix ist durch U+00AD/U+200B/U+200D unterbrochen; Ligatur, NBSP, U+FEFF und kombinierender Akut stehen im Namen (NORMALIZED_NAME)"
  - "Zusätzliche Fallklasse pdf_offpage_cropbox: Text in der MediaBox, aber außerhalb einer versetzten CropBox, weil PyMuPDF ihn auch mit clip=INFINITE_RECT() nicht liefert (gemessen)"
  - "Gegenstücke für document_properties und xmp_metadata (pdf_info_neutral, pdf_xmp_neutral, docx_props_neutral, odt_meta_neutral), die 03-06 und 03-09 verlangen"
  - "CLASS_HINTS-Zuordnung sdt und ODF-Variable auf field_code, bedingter Text nur mit dem falschen Zweig auf hidden_text; 03-06/03-07 bestätigen oder ändern"
metrics:
  duration: "ca. 30 min"
  completed: 2026-12-16
  tasks: 2
  files: 3
---

# Phase 3 Plan 01: Testdateien für den Positionsindex Summary

Bauer `ci/make_index_fixtures.py` schreibt 79 Testdateien (33 PDF, 26 DOCX, 20 ODT) für 86 Fallklassen aus Pattern 4, Pitfall 1 bis 11 und dem OCR-Weg, nur mit Standardbibliothek und (für die gerenderten Bilder) Pillow; kein Import von PyMuPDF, per AST-Tor mit verfälschter Probe belegt.

## Was entstanden ist

- **PDF (rohe Objekte, Inhaltsströme ohne Filter):** Grundtext, Text bei x = -400, unterhalb der MediaBox und außerhalb einer versetzten CropBox, `3 Tr`, `7 Tr`, `/ca 0`, weiß auf weiß und Gegenstück weiß auf dunkler Fläche, verdeckt und Gegenstück Fläche davor, 0,5 pt, OCG aus, OCMD außerhalb `/Order` (A7), ActualText, Drehung 90/180/270, versetzte CropBox (Text ganz innen), ToUnicode-Schrift mit den sechs Sonderzeichen plus U+0301, FreeText, Formularfeld, Anhang, Info und XMP mit Person samt Gegenstücken, Lesezeichen, inkrementelle Aktualisierung (Markierung nur im alten Körper), Bild als XObject, Inline-Bild, Seite 2400 x 2400 pt (100 MP bei 300 dpi, über MAX_RENDER_PIXELS), Blockschrift-Bild ohne Pillow.
- **DOCX (rohes XML):** vanish direkt, über rStyle, über basedOn, über docDefaults (je eine Datei); weiß, 1 pt, weiß auf Schattierung; Kopfzeile first ohne titlePg, even ohne evenAndOddHeaders, ohne Referenz, Gegenstück mit titlePg; Kommentar, Löschung mit delText, fldSimple, instrText, Alternativtext descr/title, sdt alias/tag, Textfeld mit verschiedenen Markierungen in Choice und Fallback, Glossar, customXml, docVars, people.xml, core/app/custom und Gegenstück nur mit Application, OLE-Teil mit CFB-Signatur, Bild mit gerendertem Text.
- **ODT (rohes XML):** hidden-text, hidden-paragraph, conditional-text mit beiden Werten, Absatz-/Zeichenstil und Abschnitt mit display none, Kopf mit display false, header-first, footer-left, Gegenstück einfacher Kopf, Anmerkung, Löschung, Fußnote, Textrahmen, svg:title/desc, Variable mit string-value, meta.xml mit Autor und Gegenstück nur Generator, `text:s c="3"` und `text:tab` im Namen, Bild.
- **Tests (34):** Markierung in den Rohbytes bzw. im benannten Teil, OCR-Markierungen ausdrücklich NICHT in den Rohbytes, Blockschrift-Rundweg mit Selbsttest, Bau ohne Pillow (PIL per monkeypatch gesperrt), ToUnicode-Einträge `<81> <00AD>` usw. und Normalisierung nach Pattern 2 ergibt Markierung plus Name, Malreihenfolge der verdeckt/weiß-Fälle, Inhaltstypen, Beziehungsziele, ODF-Manifest, `check_zip` der Vorprüfung nimmt jedes Paket an, Skriptaufruf über subprocess schreibt alle 79 Dateien.

## Verifikation

- `uv run pytest -q tests/test_ci_index_fixtures.py`: 34 passed
- ruff check und ruff format (Vollsatz über backend und den Bauer): grün; pyright basic (latest): 0 Fehler; vulture: grün
- Volle Suite mit Exit-Code in `ci/out/pytest-03-01.txt`: 2486 passed, 192 skipped (Container- und Linux-Marker), Exit 0
- Positivkontrolle nur im Scratchpad (nicht im Repo): PyMuPDF öffnet alle 33 PDFs ohne Reparatur, Drehungen 90/180/270 werden erkannt, Markierungen erscheinen in Text bzw. Metadaten wie erwartet, OCG- und OCMD-Text fehlt im Standardlauf, `version_count` der Aktualisierung ist 2; Seitenbilder der OCR-Fälle per Augenschein lesbar.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - fehlende Fallklasse] pdf_offpage_cropbox ergänzt**
- **Found during:** Task 1 (Positivkontrolle im Scratchpad)
- **Issue:** Die erste CropBox-Datei hatte eine Zeile, die rechts über die CropBox hinausragte; PyMuPDF 2.1 lieferte auch mit `clip=INFINITE_RECT()` nur 66 von 68 Zeichen. Eine eigene Datei mit Text ganz außerhalb der CropBox (innerhalb der MediaBox) ergab 0 Zeichen. Pitfall 1 der Recherche deckt damit nur Text außerhalb der MediaBox ab, nicht außerhalb der CropBox.
- **Fix:** pdf_cropbox trägt jetzt eine kurze Zeile ganz innerhalb der CropBox (Rundweg-Fall, 33 von 33 Zeichen); neue Klasse pdf_offpage_cropbox (Hinweis offpage_text) macht die Lücke für 03-09 messbar.
- **Files modified:** ci/make_index_fixtures.py, backend/tests/index_markers.py
- **Commit:** a6a982a

**2. [Rule 2 - Gegenstücke] neutrale Metadaten-Dateien ergänzt**
- **Issue:** 03-06 und 03-09 verlangen Gegenstücke ohne Person für document_properties und xmp_metadata; die Kontextliste von 03-01 nannte sie nicht.
- **Fix:** pdf_info_neutral, pdf_xmp_neutral, docx_props_neutral, odt_meta_neutral.
- **Commit:** a6a982a, bc7f3cd

**3. [Rule 1 - T-03-02] Assert-Form gegen Klartext im Protokoll**
- **Issue:** pytest druckt bei einem roten Assert die Argumente von Aufrufen auf der Assert-Zeile (`set(MARKERS)`, `table_mismatches(..., MARKERS)`), also die Markierungen.
- **Fix:** Ergebnisse zuerst in Variablen, Asserts nur auf Wahrheitswerte bzw. Klassennamen; AST-Tor `leaky_asserts` über die Testdatei mit verfälschter Probe.
- **Commit:** a6a982a

**Abgrenzung zum Plantext:** Bei pdf_tounicode steht die Markierung bewusst nicht am Stück in den Rohbytes (das ist der Fall selbst); der Test prüft stattdessen, dass der Kanarienwert ganz bleibt, die Markierung unterbrochen ist und die Normalisierung nach Pattern 2 genau `Merkzeichen <Markierung> <NORMALIZED_NAME>` ergibt.

## Hinweise für Folgepläne

- **03-09:** Text außerhalb der CropBox (innerhalb der MediaBox) fehlt in rawdict trotz `clip=INFINITE_RECT()` (gemessen, pdf_offpage_cropbox); Lösung dort messen (zum Beispiel CropBox der Speicherkopie auf die MediaBox setzen).
- **03-06/03-07:** CLASS_HINTS-Wörter für sdt (field_code), ODF-Variable (field_code) und bedingten Text (nur der falsche Zweig hidden_text) sind Vorschläge; ODF header-first, footer-left, Textrahmen, Fußnote und die Choice/Fallback-Klassen sind reine Abdeckungsfälle ohne Hinweis.
- **03-15:** Ohne Pillow schreibt der Bauer heute alle übrigen Dateien, nennt die übersprungenen auf stderr und endet mit Exit 1; die Option `--no-images` bleibt Aufgabe von 03-15.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche; die Dateien entstehen nur im Test- bzw. CI-Lauf in einem temporären Ordner, nichts davon liegt im Repo.

## TDD Gate Compliance

RED/GREEN je Task: 0827534 (test) vor a6a982a (feat), 97933a6 (test) vor bc7f3cd (feat). Kein Refactor-Commit nötig.

## Self-Check: PASSED

- FOUND: ci/make_index_fixtures.py, backend/tests/index_markers.py, backend/tests/test_ci_index_fixtures.py
- FOUND: 0827534, a6a982a, 97933a6, bc7f3cd
- Keine Löschungen gegenüber f742d13; kein Push, kein Docker
