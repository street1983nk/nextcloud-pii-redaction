---
phase: 03-positionsindex-und-dokumentmodell
plan: 09
subsystem: index
tags: [pdf, positionsindex, sichtbarkeit, hinweise, ocr-kandidaten, rundweg, DOC-01, DOC-02, DOC-03, DOC-04, T-03-19, T-03-20, T-03-21]
requires:
  - phase: 03-01
    provides: PDF-Fixtures aus rohen Objekten, index_markers, leaky_asserts
  - phase: 03-02
    provides: model.py (Hint, HintType, Origin, Visibility, PageInfo, TINY_PT), normalize.search/raw_span
  - phase: 03-05
    provides: areas_for_span, to_display, display_fraction, store (new_unit, Index)
provides:
  - "index/pdf.py: pdf_units(doc) -> PdfResult (pages, units, hints, ocr_pages), aggregate(hints), page_info(n, page)"
  - "index/pdf_meta.py: pdf_hints(doc, pages), xmp_reports(data)"
  - "tests/test_index_pdf.py (78 Tests), tests/test_index_roundtrip.py (13 Tests, Pixel-Rundweg)"
affects: [03-11, 03-12, 03-13, 03-14, 03-15]
tech-stack:
  added: []
  patterns:
    - "Zweitläufe auf Speicherkopien (CropBox = MediaBox; zusätzlich /OCProperties null), Abgleich als Mehrfachmenge (Zeichen, Box innerhalb 0,5 pt)"
    - "Malreihenfolge aus get_bboxlog für WHITE und COVERED, ohne zusätzliches Rendern"
    - "Rundweg-Prüfung mit Render-Kind und Pillow statt PyMuPDF-Pixmap-Abfragen"
key-files:
  created:
    - backend/src/pii_redaction_backend/index/pdf.py
    - backend/src/pii_redaction_backend/index/pdf_meta.py
    - backend/tests/test_index_pdf.py
    - backend/tests/test_index_roundtrip.py
  modified:
    - ci/make_index_fixtures.py
key-decisions:
  - "pdf_offpage_cropbox GELÖST: Lauf auf einer Speicherkopie mit CropBox = MediaBox, Boxen um die Differenz der CropBox-Ecken zurückverschoben; Gegenprobe über das Malprotokoll der Originalseite (gleiche Lage)"
  - "Render-Modus 7 liefert gemessen alpha 0 mit FILLED|CLIPPED (80): INVISIBLE = alpha 0 und (nicht FILLED oder CLIPPED); TRANSPARENT nur mit FILLED ohne CLIPPED"
  - "Synthetisches Leerzeichen (FZ_STEXT_SYNTHETIC_LARGE) direkt nach einem kombinierenden Akzent wird in die Akzent-Box übernommen und fällt aus dem Strom (gemessen an pdf_tounicode), Grenze dokumentiert"
  - "Info: jeder Schlüssel außer Producer, Creator, CreationDate, ModDate, Trapped meldet (auch Title und eigene Schlüssel); XMP: jeder Metadaten-Strom der Datei, jede Eigenschaft außer Programm/Datum/Format/Kennungen, unlesbares XMP meldet"
  - "Fixture pdf_info_neutral ohne /Title (passend zu ihrem Docstring 'nur Producer'), weil Title laut Planfestlegung auslöst"
  - "Herkunft annotation/widget über Mittelpunkt der Zeichenbox im Annotationsrechteck; Markup-Annotationen (Highlight usw.), Link und Popup vergeben keine Herkunft, ihre Füllungen zählen nicht als Verdeckung"
requirements-completed: []
duration: ca. 2 h
completed: 2026-12-16
---

# Phase 3 Plan 09: PDF-Weg des Positionsindex Summary

**PDF-Index aus rawdict mit INFINITE_RECT, CropBox- und Ebenen-Zweitlauf auf Speicherkopien, ActualText-Doppellauf, Sichtbarkeitsklassen je Zeichen aus Alpha, char_flags, Größe und Malreihenfolge, Metadaten-/Annotations-/Revisionshinweisen, OCR-Kandidaten und einem pixelbasierten Rundweg für Drehung 0/90/180/270 und versetzte CropBox.**

## Accomplishments

- `pdf_units(doc)`: eine Einheit je Seite, Zeilen mit NaN-Grenze, angehängte Zeichen aus Zweitläufen als eigene Zeilen; Origin page, annotation, widget, actualtext, glyphs; Visibility OFFPAGE, INVISIBLE, TRANSPARENT, WHITE, COVERED, TINY, HIDDEN_LAYER.
- **pdf_offpage_cropbox gelöst** (Fallklasse aus 03-01): Text in der MediaBox außerhalb der versetzten CropBox fehlt in rawdict auch mit INFINITE_RECT; eine Speicherkopie mit `set_cropbox(mediabox)` liefert ihn, die Boxen werden um `copy.cropbox.tl - page.cropbox.tl` verschoben (Zeile liegt bei y < 0, Klasse OFFPAGE, Hinweis offpage_text mit geklemmtem Rechteck). Unabhängige Gegenprobe: das Malprotokoll der Originalseite (`get_bboxlog`, sieht den Text) liegt mit Mittelpunkt und x-Ausdehnung (< 1 pt) auf den Index-Boxen.
- Ebenen-Zweitlauf auf Kopie mit `/OCProperties null` findet OCG aus und OCMD außerhalb `/Order`; ActualText und gemalte Glyphen beide im Index, Hinweis actualtext_differs.
- `pdf_hints`: document_properties, xmp_metadata, attachment (eingebettete Datei und FileAttachment), bookmarks, older_revision (version_count, /Prev ohne Linearisierung), annotation_text mit Seite und Rechteck (auch Notiz ohne Darstellung), form_field bei Feld mit Wert.
- OCR-Kandidat je Seite bei Bild (auch Inline), gefülltem Pfad/Bild im Malprotokoll oder U+FFFD.
- `aggregate`: höchstens 20 Rechtecke je (Wort, Seite), darüber Vereinigungsrechteck mit Summe, Zählerdeckel MAX_HINT_COUNT; ortlose Hinweise gleichen Worts zusammengefasst.

## Task Commits

1. Task 1 RED `111dd35`, GREEN `c15c3e5`
2. Task 2 RED `8e85dbd`, GREEN `952975a`
3. Task 3 `3c4a8ad` (Rundweg-Test; die Funktionen bestanden schon, siehe TDD Gate Compliance; enthält auch einen Vulture-Fix im Test-Stub von Task 2)
4. Fix `de339f7` (Feld der Zeichenstruktur heißt bbox: das AST-Tor aus 03-05 zählt jeden `.box`-Zugriff im Paket index, der erste volle Lauf war daran rot)

## Verification

- `pytest tests/test_index_pdf.py tests/test_index_roundtrip.py`: 78 + 13 passed
- ruff check, ruff format --check (Vollsatz), pyright latest (gesamt) 0 Fehler, vulture grün
- Voller Lauf `uv run pytest -q` mit Exit-Code in `ci/out/pytest-03-09.txt`: 2867 passed, 193 skipped, Exit 0 (erster Lauf: 1 rot am AST-Tor aus 03-05, behoben in Fix-Commit)
- Mutationsprobe Rundweg: Drehmatrix in `page_info` durch Identität ersetzt, 4 Rundweg-Tests fallen; zurückgesetzt, grün
- Akzeptanz-Greps: INFINITE_RECT in pdf.py vorhanden; search_for/TEXT_DEHYPHENATE/set_layer( außerhalb von Kommentaren 0 (als Test festgehalten)
- Markierungen in Asserts nur über fingerprint (leaky_asserts über beide neuen Testdateien)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Render-Modus 7 wäre als transparent eingestuft worden**
- Plan/Recherche: INVISIBLE = alpha 0 ohne FILLED. Gemessen: Tr 7 liefert char_flags 80 (FILLED|CLIPPED). Regel um CLIPPED ergänzt, Test `test_the_tr7_case_is_invisible_not_transparent`. Commit c15c3e5.

**2. [Rule 1 - Bug] Synthetisches Leerzeichen nach U+0301 zerriss den Namen**
- MuPDF gibt dem Akzent Breite 0 und setzt ein synthetisches Leerzeichen (FZ_STEXT_SYNTHETIC_LARGE) über dessen Vorschub; "José phine" wurde nicht gefunden. Leerzeichen wird in die Akzent-Box übernommen. Grenze: eine Wortlücke direkt nach einem zerlegten Akzent ohne Leerzeichen-Zeichen verbindet zwei Wörter im Strom (kein Inhaltsverlust, die Box bleibt). Commit c15c3e5.

**3. [Rule 1 - Fixture] pdf_info_neutral trug /Title**
- Planfestlegung: Title löst aus; das Gegenstück hätte damit einen Fehlalarm erzeugt. Title entfernt (Docstring sagt "nur Producer"); test_ci_index_fixtures bleibt grün. Commit 952975a.

**4. [Rule 2] COVERED ignoriert Füllungen von Markup-Annotationen**
- get_bboxlog enthält Annotationserscheinungen (gemessen: Notiz-Symbol als fill-path); eine Hervorhebung über Text wäre sonst "verdeckt". Commit c15c3e5.

**5. Rundweg-Kriterium konkretisiert**
- "keine Tinte desselben Wortes außerhalb einer um 25 Prozent vergrößerten Fläche" umgesetzt als (a) Fläche quer zur Zeile um 125 Prozent der kurzen Seite verschoben enthält keine Tinte, (b) in Leserichtung hinter der Fläche (die Markierung beendet ihre Zeile) liegt keine Tinte. Plus Selbsttests (ungedrehte Fläche auf 90 Grad, verschobene Fläche).

**6. U+FFFD-Signal nur an den Eingaben geprüft**
- MuPDF 2.1 fiel bei allen versuchten Rohkonstruktionen (ToUnicode auf FFFD, Type3-Glyphe mit unbekanntem Namen) auf die Schriftkodierung zurück; der Test prüft `_ocr_candidate` mit und ohne U+FFFD bei Seite ohne Bild und ohne Zeichnung.

## Known Limits

- WHITE/COVERED beruhen auf der Malreihenfolge; halbtransparente spätere Flächen gelten als Verdeckung (Hinweis-Kandidat, Recherche-Hinweis), Alpha-Schwelle bleibt exakt 0 wie geplant.
- Formularfelder ohne Widget auf einer Seite (nur in /AcroForm) werden nicht gemeldet; Seitenlabels und JavaScript haben kein Hinweiswort.

## Issues Encountered

- Ein versehentlicher Aufruf `python -` mit Heredoc hing (Windows-App-Alias); der Prozess (PID 13328) wurde sofort beendet, danach nur Skriptdateien mit `python -I`. Die vier vorbestehenden Python-Prozesse der Vorgänger wurden nicht angefasst.
- Edit/Write schreiben `\uXXXX` in Python-Quellen als echte Zeichen; per Skript im Scratchpad wieder in Escapes umgesetzt (ruff RUF001).

## TDD Gate Compliance

Task 1 und 2: test vor feat (111dd35 vor c15c3e5, 8e85dbd vor 952975a). Task 3 ist ein reiner Prüf-Task über bestehende Funktionen (areas_for_span, to_display aus 03-05, pdf_units aus Task 1); ein roter Lauf war nicht möglich, ersatzweise Mutationsprobe (Identitätsmatrix: 4 Tests rot) und zwei Selbsttests.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche; pdf.py und pdf_meta.py laufen nur im Kind, XMP wird nur über parse_part (ohne Entitäten, DTD, Netz) gelesen.

## Self-Check: PASSED

- FOUND: pdf.py, pdf_meta.py, test_index_pdf.py, test_index_roundtrip.py
- FOUND: 111dd35, c15c3e5, 8e85dbd, 952975a, 3c4a8ad, de339f7
- Keine Löschungen gegenüber bb85d3b; kein Push, kein Docker; nur die vier vorbestehenden Python-Prozesse laufen
