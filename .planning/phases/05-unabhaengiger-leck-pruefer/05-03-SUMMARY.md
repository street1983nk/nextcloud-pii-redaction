---
phase: 05-unabhaengiger-leck-pruefer
plan: 03
subsystem: testing
status: complete
tags: [kleindateien, pdf, positivkontrolle, LEAK-01, LEAK-02, D-05-14, AR-04-02]
requires:
  - ci/zoo/classes.json und ci/zoo/files (was der Zoo schon hat)
  - ci/zoo/glyphs.py und ci/zoo/proof.py als fremder Leser im Test
  - backend/src/pii_redaction_backend/intake/pdfcheck.py (Grenzen der Vorprüfung)
provides:
  - ci/make_leak_fixtures.py mit 52 PDF-Kleindateien in 25 Fällen, dem Objektschreiber (write_pdf, stream_object, Pdf, Sealed) und cases.json
  - backend/tests/leak_markers.py mit MARKERS, REASONS, EXPECTED, STRUCTURE, COUNTERPARTS, ONLY_LAYER
  - backend/tests/test_ci_leak_fixtures.py, das jede Datei mit fremden Lesern prüft
affects:
  - 05-05, 05-07, 05-09, 05-13, 05-18, 05-20, 05-21, 05-23, 05-28, 05-29, 05-32, 05-33
tech-stack:
  added: []
  patterns:
    - "Leck und Gegenstück werden je Datei in beide Richtungen gemessen, nie mit dem Code, der sie baut"
    - "Das Gegenstück zu malendem Inhalt ohne Seite hat dort nichts; harmloser Inhalt an derselben Stelle ist selbst ein Leck"
key-files:
  created:
    - ci/make_leak_fixtures.py
    - backend/tests/leak_markers.py
    - backend/tests/test_ci_leak_fixtures.py
  modified:
    - backend/tests/test_zoo_ocr_languages.py
key-decisions:
  - "Drei Tabellen über den Plan hinaus: STRUCTURE, COUNTERPARTS und beidseitige Prüfung von EXPECTED"
  - "pikepdf (qpdf) liest im Test, baut aber nie: ein strenger fremder Leser ist ein besserer Beleg als ein zweiter eigener"
  - "attachment_kinds und die verwaisten Seiten teilen sich je ein Gegenstück ohne den Inhalt"
actuals:
  tokens: 40192
  tasks: 3
  commits: 7
plan_head_before: 57e216274b1c57d9fe80f1e68ffc2eba5b5e65f6
plan_head_after: efe0bd115b927f67a3062bdd62bfa16d9c7ec5c9
metrics:
  completed: 2026-12-30
  tasks: 3 von 3
---

# Phase 5 Plan 03: PDF-Kleindateien mit je einem Leck Summary

`ci/make_leak_fixtures.py` schreibt 52 kleine PDF-Dateien in 25 Fällen, zusammen rund 320 kB, nur mit Standardbibliothek und Pillow. 54 Marker, jeder an einer bekannten Stelle. 33 Dateien sind Lecks und haben ein Gegenstück ohne dieses Leck, die übrigen sind selbst Gegenstücke. `backend/tests/leak_markers.py` sagt, was jede Schicht an jeder Datei finden muss.

## Commits

| Commit | Inhalt |
|---|---|
| 8df0ebc | test: Grundfälle, roter Stand (10 rot, 156 Fehler, der Bauer fehlte) |
| 6421ee1 | feat: Kodierungen, Filter, Anmerkungen, Altrevision, Anhang, Bilder |
| 8c6d38c | test: gelöschte Seite, Schriftwege, Lücken, Beweisdateien je Schicht, roter Stand (158 von 339 rot) |
| 84a55af | feat: dieselben Fälle |
| 5190854 | test: Inhalt ohne Seite und cases.json, roter Stand (57 von 400 rot) |
| 036c13f | feat: dieselben Fälle |
| efe0bd1 | test: Tesseract-Aufruf in die Liste aus Phase 4 eingetragen, zwei Meldungen nennen den Slot |

## Was belegt ist

**In der Testreihe, für jede der 52 Dateien:**
- zwei Läufe ergeben dieselben Bytes
- qpdf meldet keinen Fehler, und `check_pdf` nimmt die Datei an (T-05-08)
- pypdf und pdfminer finden jede Zusage aus `EXPECTED` und keinen Marker darüber hinaus
- die Rohsicht (Bytes, Ströme gepackt und entpackt, Zeichenketten, Archive, gezeichnete Glyphen über `ci/zoo/glyphs.py`) ebenso
- die Strukturwörter aus 05-05 stimmen genau mit `STRUCTURE` überein
- im Gegenstück steht kein Marker des Lecks, auch nach dem Entschlüsseln nicht

**Je Fall** prüft ein eigener Test die Lage, zum Beispiel: Schriftwahl im ersten und Text im zweiten Teilstrom, `/Pg` der gelöschten Seite nur im Strukturbaum, jedes Zeichen in `orphan_wrong_map` hat einen Umriss, und bei den mit `orphan_page` gemeinsamen Buchstaben ist er derselbe, Text und Pfad zwischen den Marken der abgeschalteten Ebene.

**Bilder und Umrisse** liest Tesseract 5.4.0 (Zeichenähnlichkeit ab 0,85, am Gegenstück darunter).

**Einmal von Hand (Wegwerf-Messung, nicht in der Testreihe):** PDFium 159.0.8149.0 und Tesseract bei 300 dpi über alle Dateien. Alle Zeilen für `text_pdfium` und `pixel` stimmen. Die unsichtbaren Inhalte wurden dafür in Kopien sichtbar gemacht: `orphan_page`, `orphan_paths`, `orphan_wrong_map`, `orphan_symbolic`, `undrawn_form` und `hidden_layer` zeigen dann genau ihren Marker (Ähnlichkeit 1,0). `undrawn_form_pattern` erreicht nur 0,74, weil die gefüllte Fläche das Wort abschneidet; dort ist der Beleg der Text im Muster.

### Eine Schicht allein (`ONLY_LAYER`)

| Schicht | Datei | Stand |
|---|---|---|
| raw | `orphan_page` | gemessen |
| text_pypdf | `only_pypdf` | gemessen |
| text_pdfminer | `only_pdfminer` | gemessen |
| text_pdfium | `only_pdfium` | gemessen |
| pixel | `only_pixel` | gemessen |
| embedded_images | `unused_image` | ungemessen, 05-23 |

"Gemessen" heißt: mit den Maschinen selbst, denn die Schichten des Produkts gibt es noch nicht.

## Gegenproben

53 absichtliche Fehler, 49 im Bauer und 4 in der Tabelle, einzeln gesetzt und zurückgenommen. Jeder macht mindestens einen Test rot. Auswahl:

| Fehler | rot |
|---|---|
| Marker bleibt im Gegenstück (Text, oder nur im Bild) | 5, 1 |
| `orphan_page_removed` behält einen harmlosen Rest | 7 |
| Altrevision bleibt im bereinigten Gegenstück | 1 |
| Filter LZW ist in Wahrheit Flate | 1 |
| Schriftwahl steht im selben Teilstrom | 2 |
| Zeichenkette in verschlüsselter Datei im Klartext | 6 |
| `orphan_wrong_map` mit richtiger Tabelle, oder mit anderem gemalten Wort | 3, 1 |
| `orphan_symbolic`: Umrisse um ein Zeichen verschoben | 1 |
| Pfad der Ebene steht außerhalb der Marken | 5 |
| cases.json mit Marker, falscher Seite oder falschem Kurznamen | je 1 |
| Zeile `pixel` fehlt in `ONLY_LAYER` | 1 |
| Bauer importiert pikepdf | 7 |

Die erste Fassung einer Probe (`orphan_wrong_map` malt andere Buchstaben) ließ den Bauer nur abstürzen und bewies nichts; berichtigt und wiederholt, 1 rot.

## Gates

| Gate | Ergebnis |
|---|---|
| `pytest tests/test_ci_leak_fixtures.py` | 400 grün, Exit 0 |
| `pytest -m "not container"` | 6328 passed, 73 skipped, 355 deselected, 4 warnings in 1097.51s (0:18:17), Exit 0; der erste Lauf hatte 1 rot, siehe Abweichung 6 |
| ruff check und format (`.`, `../ci`, `../scripts`) | sauber, 294 Dateien |
| pyright (latest) | 0 Fehler |
| vulture | 0 Befunde |
| `grep -c "def make_pdf_"` | 52 (verlangt 27) |

## Was ungemessen blieb

- **PDFium und die gerenderte Seite** laufen nicht in der Testreihe, sie kommen mit 05-02 und 05-32. Die Messung von heute war einmalig und von Hand.
- **Tesseract in CI:** Dort ist Tesseract Pflicht (`PII_OCR_REQUIRED=1`) und kommt aus dem Paket von Ubuntu, also in anderer Fassung als hier. Ob es alle Umrissbilder mit 0,85 liest, zeigt erst der erste CI-Lauf.
- **Ohne Tesseract** bleibt bei `orphan_paths`, `orphan_symbolic`, dem Pfad in `hidden_layer`, `only_pixel` und den Bildern ungeprüft, dass die Umrisse den Marker zeigen. Der Test meldet das dann als Warnung.
- **Kein Lauf im Image** (kein Docker in diesem Auftrag). `test_collection_reads_no_files.py` ist im Gesamtlauf enthalten.
- **`embedded_images` allein** an `unused_image`: 05-23.
- Nur RC4 mit 128 Bit ist gebaut. Dass die anderen Verschlüsselungen sich gleich verhalten, ist die Messung aus dem Plan, hier nicht wiederholt.

## Folgen für spätere Pläne

- **05-05 und 05-21 (Normalisierung):** PDFium liefert einen Trennstrich am Zeilenende als U+FFFE ohne Zeilenumbruch, nicht als `-` mit Umbruch. Ohne eine Regel dafür geht `encodings_break` in dieser Schicht verloren.
- **05-07:** An `orphan_paths`, `orphan_wrong_map` und `orphan_symbolic` ist `orphan_content` der einzige Fund. Der Leser des Zoos liest `orphan_wrong_map` ohne jeden Zweifel falsch.
- **05-07 und 05-11:** Alle drei Textmaschinen lesen den Text der abgeschalteten Ebene und melden ihn als `page_text`. `is_visible` ist dort wahr, gezeichnet wird er nicht. Aufhalten muss ihn das Strukturwort `orphan_content`.
- **05-28:** `undrawn_form_removed` hat weiter ein Formular und ein Muster, beide gezeichnet; `hidden_layer_removed` hat beide Ebenen, die abgeschaltete ist leer. Eine Regel, die nur auf das Vorhandensein schaut, wird daran rot.
- **05-28 und 05-07:** Alle fünf `attachment_kinds` tragen von Natur aus `/EF`. Ein Prüfer, der nur `/EF` sucht, besteht alle fünf; eine Regel allein für `/AF` oder `/Collection` ist damit nicht isoliert belegt. Das Portfolio braucht nach der Norm auch den Namensbaum.
- **Nicht gebaut:** ein angehängtes PDF ohne Filter, dessen Objekte (`n 0 obj`) eine Byte-Suche in der äußeren Datei sieht. 05-28 sucht genau so und sollte den Fall selbst haben.
- **Lückenregel (05-33):** Alle Marker teilen den Kanarienwert. "Hier passt kein gesuchter Wert" lässt sich deshalb nur mit einem anderen Wort prüfen, nicht mit einem zweiten Marker. `font_gap_plain` hat dieselben Lücken in harmlosen Wörtern.
- **05-32:** Objektschreiber, `areas`, `composite_font`, `drawn_font` und `Sealed` sind wiederverwendbar.
- **05-18:** Die Gegenstücke der drei verschlüsselten Dateien behalten `encrypted`, sonst wären sie nicht dieselbe Lage ohne Leck.

## Deviations from Plan

**1. [Rule 1 - Falsche Begründungen] Drei Gründe in `REASONS` waren falsch und sind berichtigt**
- Nachgezählt an den acht eingefrorenen Dateien: Der Zoo hat `bfrange` mit Array und Adobe-Namen, nur ohne eigenen Marker, und er hat malende Reste ohne Seite, nur nie eine ganze Seite. Die Gründe nennen jetzt, was gezählt ist, und das Datum.

**2. pikepdf statt eines nur eigenen Lesers**
- Der Plan verlangt an zwei Stellen einen kleinen eigenen Leser. Operatoren und Objekte liest der Test mit pikepdf, was dann gezeichnet ist, folgt ein eigener kleiner Gang durch die Aufrufe. Der Bauer importiert pikepdf nicht, ein Test hält das. Die Importregel nennt sieben Namen, `fitz` zusätzlich.

**3. `attachment_kinds_portfolio` hängt auf zwei Arten**
- Der Plan verlangt je Datei genau eine Art. Ein Portfolio ohne Namensbaum enthält keine Datei; es trägt deshalb `/Collection` und den Namensbaum, der Test nennt beide.

**4. Mehr gebaut als verlangt**
- `attachment_removed` und die `_removed`-Fassungen (jede Kette endet in einer sauberen Datei), eine fünfte Seite in `font_gap` (Zeichen ohne Buchstabe im Marker, für 05-33), `undrawn_form_pattern` als eigene Datei, die Tabellen `STRUCTURE` und `COUNTERPARTS`.

**5. [Rule 2 - T-05-07] Zwei Meldungen umbenannt**
- Das Tor aus 05-12 sperrt den Namen `value` in Meldungen. Beide nannten nur den Fingerabdruck, wären dort aber rot geworden.

**6. [Rule 3 - Blockierend] `test_zoo_ocr_languages.py` ergänzt**
- Ein Wächter aus Phase 4 verlangt, dass jeder Aufruf von Tesseract namentlich eingetragen ist, und wurde im ersten Gesamtlauf rot. Der neue Test liest eine einzige Sprache (`eng`), das ist dort die Klasse `ONE`. Danach die ganze Menge noch einmal.
- **Commit:** efe0bd1

## Threat Surface

T-05-06, T-05-07, T-05-08 und T-05-127 sind auf Testebene geschlossen, siehe Gegenproben. RC4 und MD5 stehen nur im Bauer, `usedforsecurity=False`, mit dem Vermerk, dass sie nichts schützen. Keine neue Oberfläche.

## Known Stubs

Keine.

## Self-Check: PASSED
