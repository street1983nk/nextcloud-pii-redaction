---
phase: 05-unabhaengiger-leck-pruefer
plan: 19
subsystem: testing
status: complete
tags: [leck-zoo, mutation, qpdf-json, ooxml, odf, LEAK-02, AR-04-04]
requires:
  - ci/zoo/classes.json
  - ci/zoo/proof.py
  - ci/zoo/files/stage_b_neutral.docx
provides:
  - ci/zoo/mutate.py, Mutationsbauer für 24 Schlüssel, drei Schlüssel als eingefroren benannt
  - Kommandozeile mit red/, green/ und mutations.json (Pfade relativ, Fingerabdruck statt Marker)
  - backend/tests/test_zoo_mutate.py, Nachweis jeder ZIP-, ODF- und qpdf-Klasse über ihren Kanal
affects:
  - 05-20 (Lauf im Container, Zugang der Schichttests)
  - 05-21 (Mutation Z02 mit PDFium)
  - 05-07, 05-08, 05-10, 05-18 (Soll je Slot an den Mutationen)
tech-stack:
  added: []
  patterns:
    - "Auftrag an ein fremdes Programm als reine Textfunktion, Ausführung dünn und einspeisbar"
    - "Teile der übrigen Datei bleiben Byte für Byte gleich, die Reichweite je Schlüssel steht im Test"
key-files:
  created:
    - ci/zoo/mutate.py
    - backend/tests/test_zoo_mutate.py
  modified: []
key-decisions:
  - "Das Bild von Z07 und die Layoutteile von Z11 kommen aus den eingefrorenen Word-Dateien, ein Teil mit Kanarie wird verweigert"
  - "Die Mutation von Z02 trägt den Wert nur im Eintrag /ActualText, gemalt steht das Wort Sonnenblume"
  - "mutations.json nennt Pfade relativ zum Ausgabeordner, die Gegenstücke liegen als Kopie daneben"
actuals:
  tokens: 26793
  tasks: 2
  commits: 5
plan_head_before: bc129d009bb54af3e1aaa1cfb92029d86886882c
plan_head_after: 66ecdf4eba718ff86c77bcde701d48f6258eb948
metrics:
  completed: 2026-12-30
  tasks: 2 von 2
---

# Phase 5 Plan 19: Mutationsbauer Summary

`ci/zoo/mutate.py` setzt den Marker einer Leckklasse in ein sauberes Gegenstück: ZIP-Teile als Bytes, PDF als qpdf-Auftrag über dessen JSON, Z09 über `build_mrc.py`. 24 Schlüssel haben einen Bauer, Z05, P2 und Z20 sind als eingefroren benannt (D-05-09).

## Commits

| Commit | Inhalt |
|---|---|
| d26811d | test: ZIP-Fälle, roter Stand (77 von 79 rot, der Bauer fehlte) |
| 27124b3 | feat: ZIP- und ODF-Arten |
| d0bac6e | test: PDF-Fälle, roter Stand (63 von 144 rot, die PDF-Arten fehlten) |
| c6494ea | feat: PDF-Arten, Kommandozeile, Vollständigkeit |
| 66ecdf4 | fix: Fälle sammeln sich auch im Image ohne `ci/` |

## Was belegt ist

**In der Testreihe (läuft ohne qpdf, LibreOffice und Docker):**

- 146 Fälle in `test_zoo_mutate.py`, kein Überspringen. Je Schlüssel weist der Kanal der Klasse aus `proof.py` den Slot in Rot nach und findet in Grün nichts.
- ZIP: außer den je Schlüssel festgelegten Teilen ist alles Byte für Byte das Gegenstück. Ein eigener Parser prüft, dass jeder Teil Inhaltstyp und Beziehung hat und im Text benutzt wird (mit Selbsttest).
- Z02 in zwei getrennten Fällen: der Wert steht im Eintrag `/ActualText`, und er fehlt in den gemalten Zeichen, bei pypdf und bei pdfminer.
- PDF: Die Aufträge gelten einem kleinen Dokument in der JSON-Form von qpdf. Ein Ersatz im Test wendet sie an, danach lesen die echten Kanäle die Datei.
- Neun absichtliche Fehler im Bauer (Marker neben der Spanne, fehlender Inhaltstyp, fehlender Verweis, zu kleiner Beschnitt, Marker im falschen Zweig, Balken unter dem Text, halbe Datei, vergessene Acrobat-Klasse, Marker gemalt): jeder einzelne macht die Testreihe rot.

**Zusätzlich gemessen, nur auf diesem Rechner, nicht Teil der Testreihe (30.12.2026):**

| Messung | Ergebnis |
|---|---|
| alle 13 qpdf-Klassen mit der echten libqpdf 12.4.2 (über `pikepdf.Job` in einem Wegwerfskript außerhalb des Repos) an `neutral_pdf`, `stage_b_neutral.pdf` und `acrobat_sanitized.pdf` | 39 von 39 gebaut und über ihren Kanal nachgewiesen, Gegenstücke ohne Fund, keine Syntaxmeldung |
| ganze Kommandozeile mit `neutral_pdf` und `neutral_odt` aus LibreOffice 26.2.4.2 und echtem `build_mrc.py` | 24 Mutationen, 3 eingefrorene, 33 Sekunden, davon rund 31 für Z09; alle 24 Slots nachgewiesen |
| PDFium 159.0.8149.0 (pypdfium2 5.15.2) an der Mutation Z02, drei Gegenstücke | findet den Marker, nicht das gemalte Wort |
| acht DOCX-Mutationen in Word geöffnet, nur lesend | alle ohne Fehler; Diagramm, SmartArt, gerade Kopfzeile und gebundenes Feld werden erkannt, das gebundene Feld zeigt 23 Zeichen, also den Marker statt des gespeicherten Wortes |
| dieselben Dateien in LibreOffice | Diagramm und SmartArt werden gezeichnet; der Textexport zeigt den Marker nur bei der Datenbindung |

## Gates

| Gate | Ergebnis |
|---|---|
| `test_zoo_mutate.py`, `test_zoo_independence.py`, `test_zoo_manifest.py` | 203 bestanden, Exit 0 |
| ganze Einheitsmenge, `-m "not container"` | 5781 bestanden, 73 übersprungen (Linux, Symlinks, fehlende Werkzeuge in anderen Dateien), 301 abgewählt, Exit 0, 8:34 Minuten, Stand 66ecdf4 |
| ruff check und ruff format (`.`, `../ci`, `../scripts`) | Exit 0 |
| pyright, `PYRIGHT_PYTHON_FORCE_VERSION=latest` | 0 Fehler, 0 Warnungen |
| vulture | Exit 0 |

`ci/zoo/mutate.py` ist über den Ordner in der Unabhängigkeitsprüfung erfasst (eigener Fall). Strenger als diese: Der Bauer importiert nur die Standardbibliothek, auch das hält ein Test.

## Was ungemessen blieb

- **Das Programm qpdf 12.2.0 des Containers.** Hier gibt es kein `qpdf`; gemessen ist die Bibliothek in Fassung 12.4.2. Die Aufrufe über die echte Kommandozeile laufen erst in 05-20.
- **arm64, Benutzer 10001, kein Netz, nur lesbares `ci/`.** Der Bauer schreibt nur in den Ausgabeordner, im Container geprüft ist das nicht.
- **Z09 im Container**, also `build_mrc.py` als Unterprozess mit LibreOffice 26.8 und Tesseract 5.5.0.
- **Beenden der Prozessgruppe unter Linux.** Der Zeitgrenzenfall lief nur unter Windows, unter Linux läuft er in CI.

Tesseract war vorhanden (5.4.0 mit deu und eng), Z07 ist also wirklich gelesen und nicht über eine Verweigerung grün.

## Folgen für spätere Pläne

**05-20**

- Aufruf mit dem Python der App (`/app/.venv/bin/python -I ci/zoo/mutate.py <zoo> <outdir>`), nicht mit dem `python3` des Systems: Z09 startet `build_mrc.py` mit demselben Interpreter, und das braucht pypdf, pdfminer.six und rapidfuzz.
- `mutations.json`: `mutations` mit `key`, `slot`, `red`, `green`, `fingerprint` (Pfade relativ zum Ordner der Datei), `frozen` mit `key`, `slots` (Slot zu Fingerabdruck) und `file`. Erwartet sind 24 und 3. Nach einem Fehlschlag gibt es keine `mutations.json`.
- Bei Z07 und Z09 meldet der Bildkanal am Gegenstück "no image to read in this file". Das ist kein Beleg für ein sauberes Bild. Für Z09 ist `mrc_neutral.pdf` das stärkere Gegenstück.
- Bei Z02 findet `pdf_text_two` nichts, obwohl die Klassentabelle ihn nennt. Das ist gewollt und als Zusage geprüft (`SILENT` im Test).
- Die Datei von Z09 trägt alle drei Kanarien der Klasse, weil der vorhandene Bauer sie gegeneinander prüft.

**05-07 und 05-28 (raw)**

- Der eingesetzte Text steht in Helvetica und Courier als lesbare Zeichen im Strom. Die Mutationen prüfen den Leser für Glyphen-Nummern also nicht, das tun nur die Zoo-Dateien der Stufe A.
- In `pdf_struct_objstm` steht der Marker im Seitenstrom und als Zielname im Objektstrom, wie in der Zoo-Datei. Wer das Lesen von Objektströmen belegen will, muss den Fundort prüfen.

**05-10 (office_text)**

- Gemessen mit LibreOffice 26.2.4.2: Der Textexport zeigt den Marker nur bei Z13. Diagramm und SmartArt stehen im PDF, nicht im Text.

**05-18**

- Die Mutation von Z19 trägt eine Anmerkung `/Redact`. Nach D-05-11 stoppt sie die Ausgabe schon ohne Wert, das Tor muss dort zusätzlich den Slot verlangen.

**05-21**

- Das gemalte Wort von Z02 steht als `PAINTED` in `ci/zoo/mutate.py`. Beide Richtungen sind gemessen: PDFium findet nur den Marker, pypdf und pdfminer nur das Wort.

## Deviations from Plan

**1. [Rule 2 - Wirksamkeit] Mehr Teile geändert als der Ort des Markers**
- **Grund:** Ein Teil, auf den nur eine Beziehung zeigt, wird nicht angezeigt. Deshalb kommen der Verweis in `word/document.xml` dazu und bei Z15 der Schalter für gerade Seiten in `word/settings.xml`.
- **Sicherung:** Die Liste der erlaubten Teile je Schlüssel steht fest im Test.

**2. [Rule 1 - Fehler] SmartArt blieb in LibreOffice leer**
- **Gefunden:** beim Öffnen der ersten Fassung, der Kanal allein war schon grün.
- **Behoben:** Darstellungspunkte ergänzt, danach zeichnet LibreOffice das Diagramm. Commit 27124b3.

**3. [Rule 1 - Fehler] Arbeitsordner von Z09 ließ sich unter Windows nicht sofort löschen**
- **Gefunden:** im ersten echten Lauf der Kommandozeile, Abbruch mit einem Betriebssystemfehler, beim nächsten Lauf nicht.
- **Vermutete Ursache:** LibreOffice hält sein Profil kurz nach dem Ende noch fest.
- **Behoben:** Löschen mit bis zu 20 Versuchen; bleibt der Ordner, ist das eine Verweigerung, weil darin alle Kanarien der Klasse stehen. Commit c6494ea.

**4. Übernommene Teile statt eigener Zeichnung**
- Das Bild von Z07 und drei Layoutteile von Z11 stammen aus den eingefrorenen Word-Dateien. Ändert sich der Marker von Z07 in der Tabelle, passt das Bild nicht mehr dazu, und der Bildkanal schlägt an.

**5. [Rule 1 - Fehler] Der eigene Test brach die Sammlung im Image**
- **Gefunden:** im Gesamtlauf, `test_collection_reads_no_files.py` rot. Die Klassentabelle wurde beim Import gelesen, im Image gibt es kein `ci/`. Jeder Containerlauf wäre daran gescheitert.
- **Behoben:** Lesen wie in `test_zoo_class_proof.py`, dazu ein Fall mit der festen Zahl der Fälle je Art, damit eine leere Liste nicht grün bleibt. Commit 66ecdf4.
- **Einordnung:** Die drei Dateien aus `<verify>` des Plans waren dabei grün, der Commit c6494ea allein ist also nicht in Ordnung.

**Beobachtung ohne Änderung:** Im selben Gesamtlauf war `test_ci_convert_corpus.py::test_positive_control_three_conversions_really_run_at_once` rot (2,09 s statt unter 0,9 s). Allein und im nächsten Gesamtlauf war er grün. Er misst Wanduhrzeit und hängt an der Last des Rechners, die Datei gehört nicht zu diesem Plan.

STATE.md und ROADMAP.md sind auf Weisung nicht geändert, das macht der Orchestrator.

## Known Stubs

Keine.

## Self-Check: PASSED

- `ci/zoo/mutate.py` und `backend/tests/test_zoo_mutate.py` sind vorhanden.
- d26811d, 27124b3, d0bac6e, c6494ea und 66ecdf4 liegen auf `phase05-p19`.
