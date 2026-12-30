---
phase: 05-unabhaengiger-leck-pruefer
plan: 29
subsystem: testing
status: complete
tags: [kleindateien, docx, odt, positivkontrolle, LEAK-01, LEAK-02, D-05-14]
requires:
  - ci/zoo/classes.json und ci/zoo/files (was der Zoo schon hat)
  - backend/tests/leak_markers.py und die Testhelfer aus 05-03
  - backend/src/pii_redaction_backend/intake (Grenzen der Vorprüfung)
provides:
  - ci/make_leak_office_fixtures.py mit 38 DOCX- und ODT-Kleindateien in 22 Fällen und cases.json
  - backend/tests/leak_office_markers.py mit MARKERS, REASONS, EXPECTED, STRUCTURE, UNREADABLE, COUNTERPARTS, TINY_HEIGHTS, ONLY_LAYER_OFFICE
  - backend/tests/test_ci_leak_office_fixtures.py, das jede Datei ohne den Code des Bauers prüft
affects:
  - 05-05, 05-07, 05-10, 05-11, 05-20, 05-23, 05-32, 05-34
tech-stack:
  added: []
  patterns:
    - "Ein gemaltes Wort gilt als gezeigt, wenn seine Tinte die dieses Wortes und keines anderen ist; dafür braucht der Test keine Texterkennung"
    - "Jede Ansicht eines Bildes wird einzeln geprüft: ganz, nur Farben, nur Durchsicht, Vorschau, angehängtes Bild, zweites Einzelbild, Inneres eines SVG, base64 in XML"
key-files:
  created:
    - ci/make_leak_office_fixtures.py
    - backend/tests/leak_office_markers.py
    - backend/tests/test_ci_leak_office_fixtures.py
  modified: []
key-decisions:
  - "Die Tabellen übernehmen CANARY und OnlyLayer aus 05-03, statt einen zweiten Typ anzulegen"
  - "Der Textexport von LibreOffice schreibt verborgenen Text mit aus; EXPECTED sagt für office_text, was gemessen ist"
  - "Kein Aufruf von Tesseract in der Testreihe; die Lesbarkeit ist einmal von Hand gemessen"
actuals:
  tokens: 32414
  tasks: 2
  commits: 6
plan_head_before: e77e3410989e70c2dd630b930e6fa90fed8caf0b
plan_head_after: 4b2ec688374f853e178f35700436175b919bd4ec
metrics:
  duration: rund 50 min
  completed: 2026-12-31
  tasks: 2 von 2
---

# Phase 5 Plan 29: Office-Kleindateien für den Leck-Prüfer Summary

`ci/make_leak_office_fixtures.py` schreibt 38 kleine DOCX- und ODT-Dateien in 22 Fällen, zusammen rund 212 kB, nur mit Standardbibliothek und Pillow. 30 Marker, jeder an einer bekannten Stelle. 22 Dateien haben ein Gegenstück; dazu kommt `docx_photo` als gesundes Bild ohne Wort. `backend/tests/leak_office_markers.py` sagt, was jede Schicht an jeder Datei finden soll. Keine Schicht des Produkts hat diese Dateien bisher gelesen.

## Commits

| Commit | Inhalt |
|---|---|
| 5bd49bc | test: Aufbau, verborgener Text, Anhänge, roter Stand (9 rot, 125 Fehler von 137, der Bauer fehlte) |
| d32a395 | feat: dieselben Fälle, 17 Dateien |
| ef66066 | test: Bilder, berechnete Anzeigen, cases.json, roter Stand (198 von 363 rot) |
| e81e60c | feat: dieselben Fälle, 21 weitere Dateien, zwei Testerwartungen berichtigt (Abweichung 6) |
| 6ed9280 | fix: Foto ohne falsche Wörter, ehrlicher Satz zum 14-Pixel-Bild |
| 4b2ec68 | test: die Bedingung des verborgenen Feldes muss immer gelten |

## Fälle

| Gruppe | Lecks | Gegenstück |
|---|---|---|
| Aufbau | `docx_xmlentity`, `docx_orphan_part`, `docx_unknown_part`, `docx_nested_deep` | `_plain`, `_linked`, `_known`, `docx_nested_shallow` |
| Verborgener Text | `docx_hidden_text`, `odt_hidden_text` (je drei Wege) | `_shown` |
| Anhänge ohne Marker | `docx_embedded_object`, `docx_altchunk`, `odt_embedded_object` | `docx_clean`, `odt_clean` |
| Bilder | `docx_image_exif`, `docx_tiny_images`, `docx_image_alpha`, `docx_image_preview`, `docx_image_frames`, `docx_inline_image`, `docx_svg` | `_plain`, `docx_svg_png` |
| Berechnete Anzeigen | `docx_list_label`, `odt_list_label`, `odt_date_field` | `_plain` |

## Was belegt ist

**In der Testreihe, für jede Datei:** zwei Läufe ergeben dieselben Bytes. Die Vorprüfung nimmt jede Datei an, nur `docx_nested_deep` darf ihre Tiefe verletzen. Rohsicht, sichtbarer Text und Strukturwörter stimmen genau mit den Tabellen überein. Kein Marker des Lecks steht im Gegenstück, weder in den Bytes noch in einer Ansicht eines Bildes.

**Bilder:** Der Test zerlegt jedes Bild in seine Ansichten und vergleicht die Tinte mit allen 30 Markern und den harmlosen Wörtern. Jeder gemalte Marker erscheint in genau der Ansicht, die der Bauer nennt, und in keiner anderen. Der übliche Blick zeigt nur die Marker der kleinen Bilder.

**Berechnete Anzeigen:** Der ganze Wert steht in keinem Teil, auch nicht nach dem Entfernen der Auszeichnungen und nicht in zusammengesetzten Attributen. Muster und Zahlen ergeben zusammen den Marker.

**Einmal von Hand, nicht in der Testreihe:**
- LibreOffice 26.2.4.2 öffnet alle 38 Dateien. Der Textexport stimmt bei allen mit `EXPECTED` überein. Alle drei berechneten Werte erscheinen im Textexport und im PDF, in den Gegenstücken nicht. Verborgener Text fehlt im PDF der Lecks und steht im PDF der Gegenstücke.
- Tesseract 5.4.0 liest jedes gemalte Wort in seiner Ansicht: `--psm 3` und `--psm 6`, einfach, dreifach und vierfach vergrößert, Ähnlichkeit ab 0,96. Ausnahme sind die kleinen Bilder, siehe unten.
- Kleine Bilder ohne Vergrößerung: mit `--psm 3` nur 0,00 bis 0,59 an allen fünf Markern, mit `--psm 6` 1,00. Vergrößert immer 1,00, auch bei 14 Pixeln.

Diese Messung lief vor Commit 6ed9280. Danach hat sich nur das Foto geändert; Tesseract hat es neu gelesen, LibreOffice nicht.

## Gegenproben

51 absichtliche Fehler, 48 im Bauer und 3 in der Tabelle, einzeln gesetzt und zurückgenommen. Bei jedem lief der Bauer durch, keiner zählt nur wegen eines Absturzes. 50 machten sofort mindestens einen Test rot. Auswahl:

| Fehler | rot |
|---|---|
| Marker bleibt in der verbundenen Fußzeile | 4 |
| Waisenteil bekommt eine Beziehung | 3 |
| Kette nur drei Archive tief | 3 |
| `w:vanish` fehlt, oder steht auch im Gegenstück | je 3 |
| unbekannter Teil im Klartext | 2 |
| Bild deckt statt durchzusehen | 4 |
| Vorschau und Hauptbild vertauscht | 3 |
| Wort im ersten statt im zweiten Einzelbild | 3 |
| Listenmuster enthält den Wert am Stück | 2 |
| Datum einen Tag später | 1 |
| Marker in cases.json | 1 |
| Bauer importiert lxml oder fitz | je 1 |

**Eine Probe blieb zuerst grün:** Mit der Bedingung `1 == 2` würde das Feld in `odt_hidden_text` seinen Text zeigen, und kein Test merkte es. Der Test rechnet die Bedingung jetzt nach (4b2ec68), die wiederholte Probe ist rot.

## Gates

| Gate | Ergebnis |
|---|---|
| `pytest tests/test_ci_leak_office_fixtures.py` | 363 grün, Exit 0 |
| `pytest -m "not container"`, zwei Teile zu je 71 Testdateien | 3457 + 3235 = 6692 bestanden, 39 + 34 = 73 übersprungen, 0 rot, beide Exit 0 |
| Summenabgleich | 6765 gelaufen, 6765 gesammelt |
| ruff check und format (`.`, `../ci`, `../scripts`) | sauber, 297 Dateien |
| pyright (latest) | 0 Fehler |
| vulture | 0 Befunde |
| `make_`-Funktionen | 38 (verlangt 21) |

**Übersprungen (73), keiner davon in der neuen Testdatei:** 70 brauchen Linux oder Rechte, die Windows nicht gibt. Die drei anderen: `test_zoo_mrc.py:569` (LibreOffice nicht im Suchpfad, `PII_SOFFICE` nicht gesetzt), `test_holdout_lock.py:87` (`PII_TESTSET_DIR` nicht gesetzt), `test_zoo_cross_phase3.py:136` (Zoo-Hälfte aus 04-10 fehlt).

## Was ungemessen blieb

- **`office_text` allein** steht für alle drei berechneten Dateien auf `unmeasured`. Die Handmessung oben lief mit LibreOffice 26.2 unter Windows, nicht mit der Fassung im Image; den Stand trägt 05-10 ein.
- **Microsoft Word** hat keine der Dateien geöffnet.
- **Kein Lauf im Image** und keiner unter Linux (kein Docker in diesem Auftrag).
- **Tesseract 5.5.0 aus dem Image** hat die Bilder nicht gelesen, das kommt mit 05-23.
- **Die ODT-Dateien des Zoos** entstehen erst in CI. Die Gründe in `REASONS` sind an den neun eingefrorenen DOCX nachgezählt, für ODT nur an den Klassenbeschreibungen.

## Folgen für spätere Pläne

- **05-10, wichtig:** Der Textexport enthält verborgenen Text, bei DOCX und ODT, auf allen sechs Wegen. Der Plan nimmt das Gegenteil an. Bekäme ein Fund aus dem Export immer die Lage `page_text`, gälte verborgener Text als sichtbar und könnte gegen eine abgelehnte Stelle aufgerechnet werden. Aufhalten kann das dann nur die Rohsicht mit `office_part`.
- **05-07 und 05-10:** Das Waisenteil heißt `word/footer1.xml`. Eine Regel nur nach dem Namen hielte es für sichtbar. Welche Lage ein Fund darin bekommt, ist zu entscheiden.
- **05-07:** Die Tiefengrenze 3 ist mit 5 und 2 Archiven geprüft, nicht mit 3 oder 4. Ob das äußere DOCX mitzählt, legt erst 05-07 fest.
- **05-07:** Das OLE-Teil könnte zusätzlich `part_unknown` auslösen. `docx_svg` enthält auch base64 in XML; `image_inline` neben `image_vector` ist dort kein Fehler.
- **05-23:** Tesseract liest auch das 14-Pixel-Bild. Die Lesegrenze von 17 ist eine Zusage und keine Tatsache: Das Bild muss `unverifiable` bleiben, ein Fund daneben ist erlaubt.
- **05-23:** Aus feinem Korn macht Tesseract in der Vergrößerung Wörter (`--psm 6` und `11`). Bei echten Fotos ist damit zu rechnen; `docx_photo` ist so gebaut, dass es in keiner Einstellung geschieht.
- **05-11:** LibreOffice zeichnet das weiße Wort aus `docx_image_alpha` mit einem schwachen Rand auf die Seite. Eine Pixelschicht könnte es im PDF erkennen.
- **05-20:** `cases.json` heißt wie bei 05-03. Beide Bauer brauchen getrennte Ordner.
- **Nicht gebaut:** gepackte Textblöcke in PNG (`zTXt`, `iTXt`). Eine Byte-Suche sieht sie nicht.
- **Außerhalb des Auftrags:** `ci/make_index_fixtures.py` benutzt eine Bedingung für verborgenen Text ohne den Namensraum `ooow`. Hier zeigte LibreOffice den Text dann im PDF. Nicht geändert.

## Deviations from Plan

**1. Tabellen laden aus 05-03**
- Der Plan sagt, `leak_office_markers.py` lade nichts von dort. 05-03 liegt aber schon in der Basis, und ein zweiter Typ `OnlyLayer` müsste in 05-20 wieder vereinigt werden. Auch der Test nutzt Helfer aus `test_ci_leak_fixtures.py`.

**2. [Rule 1 - Bug] Verborgenes Feld war im PDF sichtbar**
- Ohne `xmlns:ooow` wertet LibreOffice die Bedingung nicht aus. Namensraum ergänzt, ein Test hält ihn.

**3. [Rule 1 - Falsche Erwartung] `office_text` bei verborgenem Text**
- Die erste Tabelle versprach dort nichts. Die Messung zeigt alle sechs Marker, die Tabelle ist berichtigt.

**4. [Rule 1 - Bug] Foto ergab Wörter**
- Tesseract las im vergrößerten Rauschen bis zu 40 Wörter. Korn von 0,2 auf 0,03 gesenkt, danach 0 in neun Einstellungen.

**5. Mehr gebaut als verlangt**
- `STRUCTURE`, `UNREADABLE`, `COUNTERPARTS`, `TINY_HEIGHTS`, ein dritter Weg für verborgenen Text (Absatzvorlage mit Basis). Die Importregel nennt sieben statt sechs Namen, `fitz` zusätzlich.

**6. Test nach dem roten Stand berichtigt**
- Zwei Erwartungen in ef66066 waren falsch: Berechnete Werte stehen in keinem gelesenen Text, und UTF-16 LE liest sich um ein Byte verschoben auch als BE. Beides mit e81e60c geändert, dazu zwei Stellen nur für pyright.

## Threat Surface

T-05-128, T-05-129 und T-05-130 sind auf Testebene geschlossen, siehe Gegenproben. Keine neue Oberfläche, nichts davon läuft im Produkt.

## Known Stubs

Keine.

## Self-Check: PASSED
