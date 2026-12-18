---
phase: 03-positionsindex-und-dokumentmodell
verified: 2026-12-18T00:00:00Z
status: human_needed
score: 4/4 must-haves verified (1 davon per Owner-Entscheid AR-03-06 nur fuer PDF belegt)
overrides_applied: 1
overrides:
  - must_have: "Fuer Text-PDF liefert der Index Zeichen-Boxen, fuer DOCX/ODT einen Textstrom mit Quellanker ueber alle Teile; ein Rundweg-Test bildet jede Textspanne auf dieselbe Stelle in Seitenbild bzw. Vorschau-PDF ab"
    reason: "Rundweg Spanne auf Vorschau-Stelle ist fuer DOCX und ODT laut 03-CONTEXT.md und ROADMAP (Research flag Phase 3, Festlegung Phase 7) ausdruecklich zurueckgestellt und liegt als Kandidatenliste in index/candidates.json vor; Restwirkung und Messwerte stehen in 03-ACCEPTED-RISKS.md AR-03-06"
    accepted_by: "Owner (Wortlaut 17.12.2026: alles wie empfohlen umsetzen und pushen)"
    accepted_at: "2026-12-17"
re_verification:
  previous_status: none
  previous_score: none
deferred:
  - truth: "Rundweg einer XML-Spanne auf die Stelle im Vorschau-PDF (DOCX, ODT)"
    addressed_in: "Phase 7"
    evidence: "ROADMAP Phase 3 Research flag 'Verfahren ueber Nachher-Rendering vorbereiten (Festlegung in Phase 7)' und Phase 7 Ziel 'Echte Schwaerzung DOCX/ODT und Ausgabe-PDF'; AR-03-06"
  - truth: "Teileliste und Vererbung von Sichtbarkeit gegen echte Word- und LibreOffice-Dateien belegt"
    addressed_in: "Phase 4"
    evidence: "AR-03-02 Bedingung fuer Neubewertung 'Leck-Zoo der Phase 4'; ROADMAP Phase 4 Success Criterion 1"
  - truth: "Pixelvergleich als zweite Linie fuer weissen Text"
    addressed_in: "Phase 4"
    evidence: "AR-03-03 Bedingung fuer Neubewertung 'Fehlalarm oder Fehlstelle aus dem Leck-Zoo der Phase 4'"
  - truth: "Suche ueber den Index im Produktweg (normalize.search als Verbraucher)"
    addressed_in: "Phase 9"
    evidence: "ROADMAP Phase 9 'Pruefseite ... Suchen und schwaerzen'; 03-CONTEXT.md Phase Boundary 'keine neue UI jenseits der Hinweis-Darstellung'"
human_verification:
  - test: "Im Playwright-Artefakt des Laufs 50150208009 die Vollseitenbilder der Flaeche admin (admin.spec.ts) und der Dateien-Flaeche ansehen: ist dort etwas unterhalb des ersten Bildschirms abgeschnitten?"
    expected: "Kein Bild endet am ersten Bildschirm; sonst fehlt der Abnahme aus 03-18 fuer diese Flaechen die Grundlage"
    why_human: "Visueller Befund an CI-Bildern. Der Bildhelfer vergroessert das Sichtfenster nur nach dem Ueberlauf von #pii-review (ci/playwright/helpers.ts:1100 bis 1104 und 1117 bis 1124); fuer admin scrollt laut Owner-Lehre #app-content-vue. deferred-items.md verlangte die Klaerung ausdruecklich vor der Abnahme in 03-18, 03-18-SUMMARY.md nennt nur Zustaende der Pruefseite."
  - test: "Owner-Entscheid einholen: sollen bei mehreren Sichtbarkeitsbits eines Zeichens alle Hinweisarten erscheinen (Render-Modus 3 innerhalb einer abgeschalteten Ebene meldet heute nur invisible_text, nicht zusaetzlich hidden_layer)?"
    expected: "Entscheidung im Wortlaut, danach entweder Fix oder ein Eintrag in 03-ACCEPTED-RISKS.md mit Messwert"
    why_human: "Owner-Entscheid. Offen in deferred-items.md Zeile 13 ('Owner-Frage fuer 03-17/Phase 5 ... Nicht behoben (Scope)'), nicht in 03-ACCEPTED-RISKS.md gefuehrt, obwohl deren Kopfzeile sagt: 'Offene Entscheide blockieren den Phasenabschluss'."
  - test: "Owner-Entscheid einholen: bleibt tiny_text strikt unter 1 pt, obwohl Word als kleinste Schriftgroesse genau 1 pt zulaesst und solcher Text damit keinen Hinweis bekommt?"
    expected: "Bestaetigung der strikten Regel mit Begruendung oder Wechsel auf <= bzw. einen hoeheren Wert"
    why_human: "Owner-Entscheid. Offen seit 03-07-SUMMARY.md:115; in 03-TEXTS.md ist mit F1 nur der Wert 1 pt bestaetigt, kein AR-Eintrag."
  - test: "Zustand fehlgeschlagen-index_failed in einem echten Aufbau von Hand ansehen"
    expected: "Karte und Wortlaut wie im Katalog"
    why_human: "In 03-18 lokal nicht gezielt ausloesbar, dort als offener Punkt der Handabnahme vermerkt (03-18-SUMMARY.md, Abschnitt 'Nicht herstellbar')."
warnings:
  - "backend/tests/test_container_oom_corner.py:95 fuehrt CLOSED_REASONS ohne failed/index_failed; die Unerreichbarkeit der Index-Stufe ist dort eine Annahme, kein Tor (Code unveraendert, in deferred-items.md selbst gemeldet)"
  - "Kein Tor, das jede Arbeit der profile_works-Liste gegen die Argumentpruefung ihres Kindes haelt (Vorschlag aus deferred-items.md, kein Test im Repo)"
  - "ci/seed.sh hat weiter keine Warteschleife auf den Teamordner; der in 03-15 gesehene MKCOL-409-Wettlauf wurde in 03-17 und 03-18 weder beobachtet noch vermerkt"
  - "test_workflows.py::test_no_workflow_or_script_writes_to_a_pull_request_or_the_certificate_request bricht lokal mit UnicodeDecodeError ab, sobald unter ci/out eine ignorierte Binaerdatei liegt (Filter nur .png, .svg, .pyc in test_workflows.py:212 bis 224); in CI gruen"
  - "03-MEASUREMENTS.json traegt Lauf 49851687229 (SHA 5879d13) plus l_03_capped_recheck aus 50062550025 (SHA 31025a4); die gesetzten Profilwerte sind erst danach entstanden und auf 13a3e11 nur durch den gruenen Lauf 50150208156 belegt"
  - "Buchfuehrung offen: ROADMAP Phase 3 ohne Haken, Planzeile 03-18 ohne Haken, REQUIREMENTS.md DOC-01 bis DOC-04 weiter Pending"
---

# Phase 3: Positionsindex und Dokumentmodell, Prüfbericht

**Phasenziel (ROADMAP.md:192):** Jedes Dokument hat genau einen Positionsindex, auf dem Anzeige, Suche, Erkennung und Schwärzung arbeiten, so dass die Oberfläche nie etwas anderes markiert, als die Schwärzung entfernt; verborgene Inhalte werden sichtbar gemacht statt übersehen.
**Geprüft:** 2026-12-18
**Stand:** Zweig phase-03, HEAD e0b2763, Arbeitsbaum sauber (`git status --porcelain` leer)
**Status:** human_needed
**Wiederholungsprüfung:** nein, Erstprüfung

## Zielerreichung

### Beobachtbare Wahrheiten (Success Criteria der ROADMAP)

| # | Wahrheit | Status | Beleg |
|---|----------|--------|-------|
| 1 | Zeichen-Boxen für Text-PDF, Textstrom mit Quellanker über alle Teile für DOCX/ODT, Rundweg jeder Textspanne auf dieselbe Stelle | TEILWEISE, per Owner-Entscheid angenommen (AR-03-06) | PDF: `backend/tests/test_index_roundtrip.py` führt jede Markierung über `search()`, `areas_for_span` und `to_display` bei 120 dpi auf echte Tinte im Seitenbild zurück, gelesen mit Pillow statt mit PyMuPDF (Modulkopf Zeile 1 bis 15), für `pdf_base`, `pdf_rotate_90/180/270` und `pdf_cropbox`, mit zwei Gegenproben (`:133` unrotierte Fläche auf der gedrehten Seite, `:145` Fläche neben dem Text). Anker: `index/model.py:166` `Anchor(part, path, slot, offset)`; Teileabdeckung `index/office.py:31` (Hauptteil, Kopf und Fuß in Bezugsreihenfolge, Fußnoten, Endnoten, Kommentare, Textfelder mit mc:Choice und mc:Fallback), Teilabbildung `office.py:201 bis 205`, Glossar `:617`, Kopf- und Fußbezüge `:511`. Für DOCX und ODT gibt es keine Zuordnung einer XML-Spanne auf eine Stelle im Vorschau-PDF, nur die Kandidatenliste (`index/candidates.py:181`, `:209`). |
| 2 | Ligaturen, weiche Trennstriche, geschützte Leerzeichen und Nullbreite-Zeichen normalisiert gefunden und exakt zurückgeführt | VERIFIZIERT | `index/normalize.py`: `DROP` mit U+00AD, U+200B, U+200C, U+200D, U+2060, U+FEFF (Zeile 31) und `SPACE` mit U+00A0, U+202F, U+2007 (Zeile 32); Gruppenbildung samt kombinierender Zeichen in `normalize():57 bis 74`; `raw_span():89` nimmt die ausgefallenen Zeichen innerhalb einer Spanne ausdrücklich mit (Begründung im Modulkopf Zeile 19 bis 21: sonst bliebe ein weicher Trennstrich mitten im Namen stehen); `casefold_view():99` trägt eine eigene Abbildung, weil das scharfe s die Länge ändert. Die Textsuche der Engine wird nirgends benutzt (Modulkopf Zeile 15 bis 17). Lokal grün; Ligaturen und U+00AD zusätzlich an echter LibreOffice-Ausgabe im Container (03-14-SUMMARY). |
| 3 | Unsichtbarer oder weißer Text, abgeschaltete Ebenen, Text außerhalb der Seite, verborgener Text, nicht angezeigte Kopf- und Fußzeilen und Metadaten erscheinen als Hinweise | VERIFIZIERT, zwei offene Owner-Fragen | Geschlossene Liste mit 26 Wörtern in `index/model.py:36 bis 62`, wortgleich in `php/lib/Model/HintType.php:17 bis 44` und `php/src/hintWords.ts:13 bis 40`; Gleichstand als Tor in `backend/tests/test_php_schema.py` (lokal grün). Bildung je Zeichen und Bit in `index/pdf.py:444 bis 453` (PAGE_HINTS) und `_page_hints:468`; Office-Seite in `index/office_display.py`, Metadaten in `index/pdf_meta.py`. Ende zu Ende im echten Aufbau: `.github/workflows/deploy-harp.yml:458` ruft `ci/hints.sh` unbedingt in jedem Bein, danach `:466` `ci/canary.sh`; Lauf 50150208009 auf 13a3e11 ist auf allen zehn geprüften Beinen success (NC 33, 34, 35, amd64 und arm64, sqlite und mariadb). Sperre fail-closed: `php/lib/Controller/ReviewController.php:204 bis 206` verweigert die Kopie mit 409 hintsPending, solange Hinweise bestehen und nicht quittiert sind; Quittung `:249`. |
| 4 | Personenbezogener Text in einem eingebetteten Bild einer Text-PDF wird per OCR in den Index aufgenommen und ist für die Erkennung sichtbar | VERIFIZIERT | `workers/index_ocr.py` mit einem Kind je Kandidatenseite, eingebunden in `runner/runner.py:696 bis 701` mit Profil `index_ocr`, Lesepfaden `(pdf, TESSDATA)` und der Stufe reading_images. Messwerte in `03-MEASUREMENTS.json`, auf beiden Architekturen gleich: `l_03_ocr_bitmap` (amd64 `:2879`, arm64 `:7064`) mit `edits=0`, `boxes_in_image=26`, `absent_before_ocr=true`, `all_origin_ocr=true`; `l_03_ocr_pdf_ocr_image` 24 von 24 Boxen im Bildbereich; DOCX und ODT über die Vorschau in `l_03_ocr_docx_image` (`:2913`) und `l_03_ocr_odt_image` je 22 von 22 Boxen mit `on_preview_page=true` und der Stufenfolge `fetching,checking,converting,rendering,rendering,indexing,reading_images,reading_images`, Ergebnis review. Damit ist auch die Owner-Erweiterung D-03-05 belegt. |

**Score:** 4 von 4, davon 1 mit Owner-Override (Wahrheit 1 für DOCX und ODT).

### Zurückgestellte Punkte

| # | Punkt | Adressiert in | Beleg |
|---|-------|---------------|-------|
| 1 | Rundweg XML-Spanne auf Vorschau-Stelle (DOCX, ODT) | Phase 7 | ROADMAP Phase 3 Research flag und Phase 7 Ziel; AR-03-06 mit Zahlen (40745 Absätze, 10127 mit genau einem Kandidaten, 3838 mit mehreren, 3895 ohne) |
| 2 | Teileliste und Vererbung gegen fremde Dateien | Phase 4 | AR-03-02; ROADMAP Phase 4 Success Criterion 1 |
| 3 | Pixelvergleich für weißen Text | Phase 4 | AR-03-03 |
| 4 | Suche über den Index im Produktweg | Phase 9 | `normalize.search:113` hat außerhalb der Tests keinen Aufrufer (Suche über backend/src); ROADMAP Phase 9 "Suchen und schwärzen" |

### Geforderte Artefakte

| Artefakt | Erwartet | Status | Einzelheiten |
|----------|----------|--------|--------------|
| `index/model.py` (172 Zeilen) | Verträge und geschlossene Listen | VERIFIZIERT | HintType mit 26 Wörtern, Visibility mit neun Bits, `Hint.__post_init__` prüft Seite, Rechteck und Anzahl |
| `index/normalize.py` (125) | Normalisierung und Rückabbildung | VERIFIZIERT | siehe Wahrheit 2 |
| `index/geometry.py` (157) | eine einzige Flächenfunktion | VERIFIZIERT | `areas_for_span:92` ist der einzige Erzeuger, einziger Produktaufrufer `index/pdf.py:474` |
| `index/pdf.py` (551), `index/pdf_meta.py` (189) | PDF-Einheiten, Sichtbarkeit, Metadaten, OCR-Kandidaten | VERIFIZIERT | Ebenen-Zweitlauf `pdf.py:513 bis 518`, ActualText über Origin GLYPHS und ACTUALTEXT `:443` |
| `index/office.py` (782), `index/office_display.py` (705) | Textstrom aller Teile, Stilkette, Anzeigeregeln | VERIFIZIERT | Buckets `office.py:176 bis 205`, Kommentarzählung `:648` |
| `index/candidates.py` (231) | Material für Phase 7, nur Zahlen | VERIFIZIERT, bewusst nicht angezeigt | `candidates:181`, `write_candidates:209` |
| `index/store.py` (669) | Ablage, Deckel, atomares Anhängen | VERIFIZIERT | MAX_INDEX_BYTES 256 MiB mit Messbegründung in den Zeilen 51 bis 57 |
| `workers/index.py` (176), `workers/index_ocr.py` (278) | Index-Kind, OCR-Kind | VERIFIZIERT und gewirkt | Aufruf in `runner/runner.py:658` und `:696` |
| `sandbox/profiles.py` | gemessene Grenzen beider Kinder | VERIFIZIERT | `:195` index mit 510 s, 1024 MiB, file_size MAX_INDEX_BYTES, deny_connect; `:211 bis 215` index_ocr mit 120 s, 1536 MiB, 64 MiB; die Kommentare nennen VmPeak, beide Architekturen, Faktor, Raster, Lauf 49851687229 und Datum, passend zu AR-03-09 und AR-03-10 |
| `php/lib/Model/HintType.php`, `php/lib/Db/JobHint*.php`, Migration Version000300 | Hinweise ohne Klartext in der Datenbank | VERIFIZIERT | Tabelle pii_job_hints mit Wort und Zahlen, `QueueController::checkedHints:359` mit Deckel MAX_HINTS |
| `php/src/ReviewPlaceholder.vue`, `php/css/review.css` | Sammelbereich, Sprung, Haken | VERIFIZIERT und gewirkt | `jumpTo:819`, `revealMark:815`, POST hints/seen `:773` |
| `ci/hints.sh` (295), `ci/canary.sh` | Ende-zu-Ende-Beleg und Kanarienregel | VERIFIZIERT, in CI gefahren | Volumensuche in UTF-8 und UTF-32LE, Marker hints-ok als Positivkontrolle von canary.sh (`ci/canary.sh:229 bis 253`) |
| `03-MEASUREMENTS.json` (8549) | 18 l_03-Schlüssel je Architektur | VERIFIZIERT mit Einschränkung | `l_03_measure` mit run 49851687229 und sha 5879d13 (`:8374`), `l_03_capped_recheck` aus 50062550025 (`:8546`); nicht auf 13a3e11 nachgezogen |

### Schlüsselverbindungen

| Von | Nach | Über | Status | Einzelheiten |
|-----|------|------|--------|--------------|
| Runner | Index-Kind | `python_child("index", ...)`, Profil index | GEWIRKT | runner.py:658 bis 661; jeder Fehler wird index_failed (`_child_failure_reason:282`) |
| Runner | OCR-Kind je Seite | `python_child("index_ocr", pdf, page, folder)` | GEWIRKT | runner.py:696 bis 701; ein Ausfall wird image_text_unread |
| Backend-Hinweise | PHP-Datenbank | review-ack mit geprüften Hinweisen | GEWIRKT | `QueueController::ackReview:218`, `checkedHints:359` |
| PHP-Hinweise | Prüfseite | initialState mit hints und hintsAcknowledged | GEWIRKT | ReviewController.php:117 bis 118 |
| Haken | Kopie | hasHints und hintsAcknowledged vor placeholder() | GEWIRKT, fail-closed | ReviewController.php:204 bis 206 |
| Server | Index-Dateien | Grenztor gegen Parser-Importe | GEWIRKT, Reichweite bekannt | tests/test_server_boundary.py mit AST- und Laufzeittor; AR-03-07: ein bloßes `open()` sähe das Tor nicht, zweite Linie im Code nachgezählt (INDEX_DIR im Runner nur zum Löschen, runner.py:943) |
| Index | Anzeige der Flächen | `areas_for_span` plus `display_fraction` | GEWIRKT | pdf.py:474, Rundweg auf Pixelebene belegt |
| `normalize.search` | Produktweg | kein Aufrufer | NICHT GEWIRKT, Phase 9 | bewusst, siehe Zurückgestellte Punkte |

### Datenflussprüfung (Stufe 4)

| Artefakt | Datenweg | Quelle | Echte Daten | Status |
|----------|----------|--------|-------------|--------|
| Prüfseite, Sammelbereich | hints aus initialState | pii_job_hints, gefüllt aus der geprüften Antwort des Index-Kindes | ja, im echten Aufbau belegt (ci/hints.sh, drei Aufträge bis review, Lauf 50150208009 alle Beine grün) | FLIESST |
| Prüfseite, Sprung und Markierung | rect des Hinweises | display_fraction über areas_for_span | ja, auf 13a3e11 mit Sprungtest über drei Hinweisarten je zweimal (ci/playwright/review.spec.ts) | FLIESST |
| OCR-Einheiten im Index | append_unit aus dem OCR-Kind | MuPDF-Tesseract je Kandidatenseite | ja, edits=0 und absent_before_ocr=true auf beiden Architekturen | FLIESST |
| Kandidatenliste DOCX/ODT | candidates.json | Vorschaustrom gegen XML-Strom | ja, Zahlen gemessen; in Phase 3 bewusst nirgends angezeigt | FLIESST, nicht angezeigt |

### Verhaltensproben

| Verhalten | Befehl | Ergebnis | Status |
|-----------|--------|----------|--------|
| Kerntests des Index | `uv run pytest -q tests/test_index_normalize.py tests/test_index_model.py tests/test_index_roundtrip.py tests/test_index_geometry.py` | 118 passed in 4,08 s | BESTANDEN |
| Übrige Indexmodule | `uv run pytest -q tests/test_index_pdf.py tests/test_index_office.py tests/test_index_office_display.py tests/test_index_candidates.py tests/test_index_store.py tests/test_index_worker.py tests/test_index_ocr_worker.py` | 240 passed, 1 skipped in 14,63 s | BESTANDEN |
| Tore und Verträge | `uv run pytest -q tests/test_jail_profiles.py tests/test_server_boundary.py tests/test_ci_hints.py tests/test_workflows.py tests/test_playwright_contract.py tests/test_trilingual.py tests/test_php_schema.py tests/test_php_gates.py tests/test_ci_index_fixtures.py` | 1 failed, 346 passed | TEILWEISE, Erklärung unten |
| Vollsuite backend | `uv run pytest -q -x --deselect tests/test_workflows.py::test_no_workflow_or_script_writes_to_a_pull_request_or_the_certificate_request` | 3216 passed, 217 skipped, 1 deselected in 187,37 s, Exit 0 | BESTANDEN |
| Zweig und Arbeitsbaum | `git status --porcelain`, `git log --oneline -5` | leer, HEAD e0b2763 | BESTANDEN |
| Abstand zum Messlauf | `git diff --stat 5879d13..e0b2763 -- backend/src php/lib php/src` | nur store.py (Kommentar), memory_guard.py, profiles.py (die gesetzten Grenzen), ReviewPlaceholder.vue | BESTANDEN, die Messwerte bleiben anwendbar |
| Container- und Playwright-Beweise | nicht lokal gefahren | der Docker-Aufbau wurde laut Auftrag nicht neu gebaut | ÜBERSPRUNGEN, aus CI belegt |

Der eine lokale Fehlschlag ist kein Produktbefund: `scanned_files()` in `backend/tests/test_workflows.py:212 bis 224` liest jede Datei unter `.github`, `scripts` und `ci` als UTF-8 und schließt nur `.png`, `.svg` und `.pyc` aus. Auf diesem Rechner liegt aus einem früheren Containerlauf die ignorierte Datei `ci/out/fixtures/Antrag.docx`, und `path.read_text(encoding="utf-8")` in Zeile 232 wirft dort `UnicodeDecodeError`. In CI läuft der Test auf einem frischen Checkout und ist grün (Python gates 50150207904 auf 13a3e11 und 50212413753 auf e0b2763). Die in 03-VALIDATION.md genannte Vollsuite ist damit auf einem Entwicklerrechner nach einem Containerlauf nicht reproduzierbar grün.

### Prüfläufe in CI

| Nachweis | Lauf | Ergebnis |
|----------|------|----------|
| Sandbox and network proof, enthält die Containertests, alle l_03-Messtests und die Gegenproben beider Deckel | 50150208156 auf 13a3e11 | completed success, amd64 und arm64 |
| Deploy through HaRP mit ci/hints.sh, ci/canary.sh und Playwright | 50150208009 auf 13a3e11 | completed success, alle zehn abgefragten Beine success (`gh run view 50150208009 --json jobs`) |
| Python gates, PHP gates, Security scans | 50150207904, 50150207946, 50150207981 auf 13a3e11 | je completed success |
| Dokumentations-Spitze | 50212413688 und 50212413753 auf e0b2763 | Security scans und Python gates success; Sandbox und Deploy liefen zur Prüfzeit noch und wurden laut Auftrag nicht abgewartet. Der Abstand zu 13a3e11 besteht nur aus STATE.md, 03-18-SUMMARY.md, CONTRIBUTING.md und dem neuen `ci/deploy-php.sh`; dieses Skript hebt die Version nur im Container, `php/appinfo/info.xml` bleibt unberührt (ci/deploy-php.sh:22 bis 32, 97 bis 110) |
| Gegenprobe beider Deckel auf beiden Architekturen | 50062550025 auf 31025a4 | success, `l_03_capped_recheck` mit je einer beißenden Sprosse (03-MEASUREMENTS.json:8407 bis 8500) |

### Anforderungsabdeckung

| Anforderung | Beschreibung | Status | Beleg |
|-------------|--------------|--------|-------|
| DOC-01 | Ein einziger Positionsindex trägt Anzeige, Suche, Erkennung und Schwärzung | BELEGT für Anzeige und Ablage, Verbraucher folgen | Eine Flächenfunktion, Pixel-Rundweg für PDF, Anker über alle Teile. Die Suche ist gebaut und getestet, hat aber keinen Produktverbraucher (Phase 9); Erkennung ist Phase 8, Schwärzung Phase 6 und 7. Für DOCX und ODT liegt die Stelle im Vorschau-PDF nur als Kandidatenliste vor (AR-03-06) |
| DOC-02 | Normalisierung und Rückführung auf Originalpositionen | BELEGT | index/normalize.py, tests/test_index_normalize.py, Ligatur- und U+00AD-Beleg an echter LibreOffice-Ausgabe im Container |
| DOC-03 | Unsichtbare Inhalte erkannt und in der Prüfung als Hinweis gezeigt | BELEGT, mit zwei offenen Owner-Fragen | 26 Hinweisworte im Gleichstand von Backend, PHP-App und Oberfläche, hints.sh Ende zu Ende auf NC 33 bis 35, Sperre 409 hintsPending. Offen: mehrere Sichtbarkeitsbits (deferred-items.md:13) und tiny_text gegenüber dem 1-pt-Minimum von Word (03-07-SUMMARY.md:115). image_dropped ist auf Owner-Entscheid bewusst nicht gebaut (AR-03-05) |
| DOC-04 | Bilder in Text-PDF per OCR, ebenso Bilder in DOCX/ODT über die Vorschau | BELEGT | l_03_ocr_* auf beiden Architekturen mit edits=0, Boxen im Bildbereich und dem Nachweis, dass der Text vor dem OCR-Lauf nicht im Index stand |

Verwaiste Anforderungen gibt es nicht: REQUIREMENTS.md ordnet Phase 3 genau DOC-01 bis DOC-04 zu, alle vier stehen in den Plänen und in der Test-Map von 03-VALIDATION.md.

### Gefundene Antimuster

| Datei | Zeile | Muster | Schwere | Wirkung |
|-------|-------|--------|---------|---------|
| index/*, workers/index*.py, HintType.php, ReviewPlaceholder.vue, ci/hints.sh | - | TBD, FIXME, XXX, TODO, HACK | keine Funde | keine |
| backend/tests/test_container_oom_corner.py | 95 | geschlossene Liste ohne failed/index_failed, Unerreichbarkeit nur angenommen | Warnung | eine künftige Stufenfolge mit indexing würde den Test unbemerkt falsch grün lassen; in deferred-items.md selbst gemeldet, Code unverändert |
| backend/tests/test_workflows.py | 212 bis 232 | liest jede Datei als UTF-8 | Warnung | Vollsuite lokal rot nach einem Containerlauf, in CI grün |
| ci/playwright/helpers.ts | 1100 bis 1124 | Sichtfenster wächst nur nach dem Überlauf von #pii-review | Warnung | admin- und Dateien-Bilder können weiter am ersten Bildschirm enden; deferred-items.md verlangte die Klärung vor 03-18 |
| ci/seed.sh | 69 | MKCOL ohne Warteschleife | Hinweis | der in 03-15 einmal gesehene 409-Wettlauf ist weder beobachtet noch entschärft |

Platzhalter oder leere Rückgaben gibt es in den Produktpfaden dieser Phase nicht; die Wörter "placeholder" und "Platzhalter" bezeichnen hier die Platzhalter-Kopie als Produktbegriff.

### Prüfung der akzeptierten Risiken

Jeder Eintrag aus 03-ACCEPTED-RISKS.md wurde gegen Messwert und Code gehalten:

- AR-03-01, AR-03-02, AR-03-03, AR-03-06, AR-03-07: Messwert vorhanden, Restwirkung benannt, Bedingung für eine Neubewertung an Phase 4 oder 7 gebunden; die genannten Fundstellen stehen so im Code (zum Beispiel `index_ocr.py:103` und `:127`, `pdf.py:297` mit WHITE_LEVEL in `:77`).
- AR-03-04, AR-03-05, AR-03-12, AR-03-13: der jeweilige Folgeplan steht in deferred-items.md, je mit der Vorher-Zahl für die spätere Messung.
- AR-03-08: nicht angenommen, sondern geschlossen. Die Ursache ist mit vier Zeilennummern aus 03-MEASUREMENTS.json belegt und durch den Rollentausch der Architekturen im Lauf 50062550025 bestätigt; der Fix `CAPPED_RUNGS = (256, 192, 128, 96)` steht in `backend/tests/test_container_index.py:445`. Die Zeile gilt zu Recht als geschlossen.
- AR-03-09, AR-03-10, AR-03-11: die gesetzten Zahlen stehen so im Code (`sandbox/profiles.py:195` und `:211`, `index/store.py:57`), die Tore in `test_jail_profiles.py` liefen lokal grün.
- AR-03-14: Schlüssel, Prüfmodus und der wöchentliche Volllauf sind in `ci/convert_corpus.py` und `sandbox.yml` vorhanden, der Treffer ist aus Lauf 50089651614 belegt.

Nichts gilt fälschlich als erledigt. Umgekehrt fehlen in der Datei zwei offene Punkte, die sie nach ihrer eigenen Kopfzeile ("Offene Entscheide blockieren den Phasenabschluss") führen müsste: die Owner-Frage zu mehreren Sichtbarkeitsbits und die Owner-Frage zur tiny_text-Schwelle gegenüber dem 1-pt-Minimum von Word.

### Nötige Handprüfung

Vier Punkte, im Kopf dieser Datei unter `human_verification` ausgeschrieben: zwei Owner-Entscheide (mehrere Sichtbarkeitsbits, tiny_text gegenüber 1 pt), ein visueller Befund an den CI-Bildern der Flächen admin und Dateien und der in 03-18 nicht herstellbare Zustand fehlgeschlagen-index_failed.

### Zusammenfassung

Das Phasenziel ist erreicht, soweit es in Phase 3 erreichbar war. Es gibt genau einen Positionsindex, eine einzige Flächenfunktion für Anzeige und spätere Schwärzung, einen auf Pixelebene belegten Rundweg für Text-PDF über alle vier Drehungen und eine versetzte CropBox, eine Normalisierung mit vollständiger Rückabbildung samt ausgefallener Zeichen, 26 Hinweisworte im Gleichstand von Backend, PHP-App und Oberfläche mit einer fail-closed-Sperre vor der Kopie, und OCR für Bilder in Text-PDF wie in DOCX und ODT mit null Abweichungen auf beiden Architekturen. Alle Grenzen der beiden neuen Kinder sind gemessen und mit Zahlen-, Rundungs- und Kommentartoren verankert; die Gegenprobe der Deckel beißt nach dem Umbau auf beiden Architekturen.

Nicht erreicht ist der wörtliche zweite Teil von Erfolgskriterium 1: für DOCX und ODT gibt es keine Zuordnung einer XML-Spanne zu einer Stelle im Vorschau-PDF, nur eine Kandidatenliste. Das war vor dem Bau zurückgestellt (03-CONTEXT.md, ROADMAP), ist in AR-03-06 mit Zahlen beziffert und vom Owner angenommen; die Festlegung gehört nach Phase 7.

Vor Phase 4 muss nichts geschlossen werden. Vor Phase 5 sollte der Owner-Entscheid zu mehreren Sichtbarkeitsbits vorliegen, weil die Frage dort ausdrücklich gestellt wurde und der unabhängige Leck-Prüfer auf den Hinweisarten aufsetzt. Die übrigen offenen Punkte sind Testinfrastruktur und Buchführung, kein Produktbefund.

---

_Geprüft: 2026-12-18_
_Prüfer: Claude (gsd-verifier)_
