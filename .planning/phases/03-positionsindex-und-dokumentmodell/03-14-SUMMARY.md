---
phase: 03-positionsindex-und-dokumentmodell
plan: 14
subsystem: tests
tags: [container, messung, leiter, ocr, libreoffice, ligaturen, index-profil, DOC-01, DOC-02, DOC-03, DOC-04, T-03-36, T-03-37, T-03-38]
requires:
  - phase: 03-11
    provides: workers/index.py, Profil index
  - phase: 03-12
    provides: workers/index_ocr.py, Profil index_ocr
  - phase: 03-13
    provides: Index- und OCR-Kind im Produktweg (product_path.run_product)
provides:
  - "tests/test_container_index.py: 11 Containertests (Marker container), Schlüssel l_03_* ins Artefakt sandbox-measurements-<arch>"
  - "tests/test_container_index_helpers.py: 50 lokale Tests der Rechenhilfen, Gegenproben mit anderem Muster, AST-Tor marker_leaks"
  - "sandbox.yml: Schritt Make the index fixtures (Testabbild, ohne Netz, ci/ nur lesend), /index-fixtures nur lesend in sbx, PII_INDEX_FIXTURES in der pytest-Zeile"
  - "test_workflows.py: index_fixture_problems mit Selbsttests (ohne Schritt, ci/ beschreibbar, ohne Einhängung, ohne Variable, mit Netz, nach dem Serverstart)"
affects: [03-15, 03-16, 03-17]
tech-stack:
  added: []
  patterns:
    - "Quellen werden wie im Runner als src.<fmt> in den Arbeitsordner kopiert, bevor ein Kind im Jail sie liest"
    - "Kinder starten unter dem Zweitnamen des Interpreters (python3.13), PeakSampler liest /proc vom Elternprozess"
    - "Markierungen nur als fingerprint; AST-Tor mit Datenflussregel (Name aus marker()/MARKERS[...] ist belastet, Rückgaben anderer Funktionen nicht)"
key-files:
  created:
    - backend/tests/test_container_index.py
    - backend/tests/test_container_index_helpers.py
    - .planning/phases/03-positionsindex-und-dokumentmodell/deferred-items.md
  modified:
    - .github/workflows/sandbox.yml
    - backend/tests/test_workflows.py
key-decisions:
  - "03-14: LibreOffice 26.8 setzt mit Liberation Serif und Caladea keine Ligaturglyphen, mit Carlito und DejaVu Serif schon (ToUnicode mit 2 und 3 Codepunkten, mit pikepdf gezählt); der Ligatur-Test nutzt Carlito"
  - "03-14: LibreOffice schreibt U+00AD nur, wenn der weiche Trennstrich die Zeile bricht; der Test erzwingt das mit einer schmalen Spalte und sucht die Silben mit dem Zeilentrenner"
  - "03-14: MuPDF gibt eine Ligaturglyphe als ihre Buchstaben aus, den ersten mit der Glyphenbox, die übrigen mit Breite 0; geprüft wird, dass jede Box der Breite 0 in der Vereinigung ihrer Zeile liegt"
  - "03-14: OCR-Stichprobe des echten Korpus: Kandidatenseiten mit Bild (40) plus Kandidatenseiten nur mit gefüllten Pfaden (10), auch aus Dateien über MAX_PAGES, weil die Kosten je OCR-Kind nicht vom Seitendeckel abhängen"
  - "03-14: Leiter, Vorschläge und Indexdeckel werden nur berechnet (set_here=false), festgesetzt wird in 03-17"
metrics:
  duration: "ca. 170 min"
  completed: 2026-12-16
---

# Phase 3 Plan 14: Containerbelege und Profilmessung (Leiter) Summary

Containertests für OCR, Ligaturen und weiche Trennstriche an echter Engine-Ausgabe, dazu Profil, Leiter mit Positivkontrolle, Startaufschlag und Hochrechnung für Index- und OCR-Kind; lokal im Testabbild gegen den echten Korpus gemessen (amd64, Docker Desktop), 10 von 11 Containertests grün, das Blockschrift-Tor ist rot wie vom Plan für diesen Fall verlangt.

## Ergebnis

- **Task 1 (TDD):** RED `beba697`, GREEN `e7e215d`.
  - Rechenhilfen im Kopf von `test_container_index.py`: `ladder_caps` (aus 02-28), `proposal` (1,5 x Maximum, 256-MiB-Raster), `index_size_cap` (2 x größte Indexgröße je Seite x 300 Seiten, 64-MiB-Raster), `image_ref_count` (a:blip r:embed, v:imagedata, draw:image in den angezeigten Teilen; Glossar und customXml zählen nicht), `image_dropped`/`false_alarms`, `ocr_candidates` (nach Dateiname und Seite, höchstens 40), `median_ms`, `ocr_projection` (als Hochrechnung gekennzeichnet), `fuzzy_hit` (Sellers-Suche, höchstens 1 Abweichung, Groß-/Kleinschreibung egal), `box_inside`, `special_chars` (nur Codepunkte und Zahlen), `candidate_shares` (03-07-Kandidatenliste als Zählung für 03-17), `marker_leaks` (AST-Tor).
  - Gegenproben mit anderem Muster: Bildzählung gegen `xml.etree` mit Namensvergleich, Unschärfesuche gegen Brute Force über alle Fenster mit eigener Levenshtein-Distanz.
  - sandbox.yml: Schritt "Make the index fixtures" vor dem Serverstart, Einhängung `/index-fixtures:ro`, `PII_INDEX_FIXTURES` in der pytest-Zeile; test_workflows.py mit `index_fixture_problems` und Selbsttests (Schritt fehlt, ci/ beschreibbar, Einhängung fehlt, Variable fehlt, Netz an, Schritt nach dem Serverstart).
- **Task 2:** `cf10a97`, 11 Containertests:
  - Belege: `test_l_03_ocr_finds_text_in_pdf_image` (XObject, Inline), `test_l_03_ocr_bitmap`, `test_l_03_ocr_through_preview_docx_odt` (DOCX, ODT über den echten Produktweg), `test_l_03_libreoffice_ligatures_and_soft_hyphens`, `test_l_03_ocmd_layer_in_container`.
  - Messungen: `test_l_03_index_profile_ladder_and_size`, `test_l_03_ocr_start_profile_ladder_and_projection`, `test_l_03_render_all`, `test_l_03_image_dropped`.
  - 21 Schlüssel `l_03_*` (62 Fundstellen), `AS_CAP` (as_cap.py) 4 Fundstellen.

## Messwerte (lokal, Testabbild von 9e32a97 plus Testdateien, amd64 x86_64, Docker Desktop, 12 CPU, 5,8 GiB; nicht CI, arm64 fehlt bis 03-17)

| Schlüssel | Wert |
|---|---|
| l_03_ocr_pdf_ocr_image / _inline | gefunden, 0 Abweichungen, 24/24 und 26/26 Boxen im Bild, vor OCR nicht im Index |
| l_03_ocr_docx_image / _odt_image | review über den Produktweg, gefunden, 0 Abweichungen, 22/22 Boxen im Bild der Vorschauseite, außerhalb der OCR-Einheit nicht vorhanden |
| l_03_ocr_bitmap | **nicht gefunden**, bester Treffer 13 Abweichungen auf 26 Zeichen (Tor rot) |
| l_03_ligatures | 3 Ligatur-Einträge in ToUnicode (pikepdf), Vorschau-Sonderzeichen nur U+00AD x 4, breite Zeile gefunden mit 5 Ligaturschwänzen der Breite 0, Vorname 1 und Nachname 3 U+00AD im Rohbereich, kleinste Zeilenfläche 608,95 pt², alle Nullbreiten in ihrer Zeile |
| l_03_ocmd | gefunden, 21 Zeichen HIDDEN_LAYER, Hinweis hidden_layer (Annahme A7 bestätigt) |
| l_03_index_profile max | VmPeak 460368 kB (derived/1913500_pdf.odt, 126 Seiten, 16665 Einheiten), VmHWM 415480 kB, Dauer 89 s (erster Lauf 129 s), Index bis 48,3 MB, je Seite bis 383696 B; 86 von 95 Dateien ok, 263 OCR-Kandidatenseiten |
| l_03_index_ladder | 768 MiB ok (1,25 und 1,5 fallen auf dieselbe Rasterstufe), 1024 MiB ok (Tor 2-fach grün); Vorschlag 768 MiB (Profil heute 2048 MiB) |
| l_03_index_capped | 256 MiB: Exit 2, kein Index und keine hints.json übrig |
| l_03_index_size | Vorschlag 256 MiB = heutiger MAX_INDEX_BYTES |
| l_03_ocr_start | Median 907 ms (875 bis 1062), VmPeak 247756 kB, 10 Läufe |
| l_03_ocr_profile max | VmPeak 892520 kB (pdf_ocr_large, Seite über dem Renderdeckel), Bildseiten BuFI Median 3484 ms (bis 8127 ms), Seiten nur mit Pfaden (1913500.pdf) Median 1653 ms, 22 Wörter Median je Bildseite, 64 von 64 ok; Vorschlag 1536 MiB (Profil 2048 MiB) |
| l_03_ocr_ladder | 1280, 1536, 1792 MiB alle ok (Tor 2-fach grün) |
| l_03_ocr_capped | 256 MiB: verdict failed (Exit 0, image_text_unread), keine Einheit übrig geblieben |
| l_03_ocr_projection | 300 Bildseiten x 3484 ms = 1045 s, davon Start 272 s (26 %); Hochrechnung |
| l_03_render_all | 1913500.pdf, 126 Seiten, 6,8 s von 60 s (11 %), VmPeak 130612 kB von 1 GiB (12,5 %), 126 PNG mit 28,8 MB |
| l_03_image_dropped | EMF-50000-Bombe als DOCX: 1 Bezug, Vorschau ok, 0 Bilder im PDF, Signal schlägt an; echter Korpus 9 Dateien, 0 Fehlalarme (7 davon ohne Bild, BuFI-ODT 263/263); Fixtures 45 Dateien, 0 Fehlalarme |

Weitere Belege im Container: `test_runner.py::test_analyze_through_the_real_render_child` grün (Übergabe aus 03-13; das echte Index-Kind läuft dort mit). `test_container_corpus.py` mit Index- und OCR-Kindern: 24 min lokal, 1913500.pdf 322 s, 1913500_pdf.odt 867 s im Produktweg (124 OCR-Kinder, jedes lädt den ganzen 48-MB-Index in `_next_uid`).

## Empfehlung OCR-Kind je Seite oder Bündelung (für 03-17)

Startaufschlag 907 ms je Kind. Auf Bildseiten sind das 26 % der Kinddauer, auf Seiten nur mit Pfaden 55 %. Bei großem Index steigt der Aufschlag, weil jedes Kind den ganzen Index lädt (1913500_pdf.odt im Produktweg: 867 s für Vorschau, Index und 124 OCR-Kinder, rechnerisch über 5 s je OCR-Kind, nicht einzeln gemessen). Empfehlung: Bündelung (ein Kind für mehrere Seiten, Fortschritt weiter je Seite gemeldet) oder `_next_uid` nur aus dem Header lesen; dazu die Kandidatenregel prüfen, denn gefüllte Pfade machen 124 von 126 Seiten einer reinen Textdrucksache zu OCR-Kandidaten. Entscheidung beim Owner.

## Verifikation

- Lokal (Windows): `uv run pytest -q` mit Ausgabe in Datei im Scratchpad: 3147 passed, 217 skipped, Exit-Code 0 (286 s). `ruff check --no-cache .` grün, `ruff format --check --no-cache .` 198 Dateien unverändert, `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` 0 Fehler, `vulture` grün, `ruff check ../scripts ../ci` grün.
- Plan-Greps: `make_index_fixtures` und `PII_INDEX_FIXTURES` in sandbox.yml je mindestens 1, `l_03_` 62, `as_cap`/`AS_CAP` 4, keine Markierung in einer Meldung (AST-Tor grün mit sieben Positivkontrollen).
- Container: 10 passed, 1 failed (bitmap) in 30 min 20 s; davor ein Lauf mit Messfehler (Leiterordner doppelt), behoben.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Quellen in den Arbeitsordner kopiert**
- **Found during:** Task 2, erster Containerlauf
- **Issue:** Index-Kind im Jail las die Fixture direkt aus dem nur lesenden Bind-Mount nicht (Exit 2 ohne stderr), dieselbe Datei als Kopie im Arbeitsordner schon (Gegenprobe in einem Debug-Test, nicht committet).
- **Fix:** `staged()` kopiert jede Quelle als `src.<fmt>` in den Arbeitsordner, wie der Runner es tut.
- **Commit:** cf10a97

**2. [Rule 1 - Bug] AST-Tor zu weit**
- **Found during:** Task 2
- **Issue:** Die erste Fassung von `marker_leaks` ließ Belastung durch jeden Funktionsaufruf laufen; ein Treffer aus `fuzzy_hit(text, needle)` galt als Markierung, 84 Falschmeldungen.
- **Fix:** Nur Textfunktionen (str, join, format usw.) und die Senken reichen die Belastung weiter; zwei neue Selbsttests (str(needle) schlägt an, ein berechneter Treffer nicht).
- **Commit:** cf10a97

**3. [Rule 1 - Bug] Leiterordner bei gleicher Rasterstufe**
- **Found during:** Task 2, Containerlauf
- **Issue:** 1,25 und 1,5 x 460 MB fallen beide auf 768 MiB, der Ordner `rung-768` existierte schon.
- **Fix:** Ordnername mit Faktor.
- **Commit:** cf10a97

### Bewusste Auslegungen

- Projektionstest: `ocr_projection(child_ms, start_ms)` nimmt die Mediandauer eines ganzen OCR-Kinds (Start eingeschlossen), damit der Start nicht doppelt zählt; der Startanteil steht daneben. Der RED-Test wurde vor GREEN entsprechend angepasst.
- Ligatur-Test mit Carlito statt Liberation Serif (gemessen: Liberation Serif bekommt keine Ligaturglyphen). raw_span enthält alle U+00AD, die LibreOffice schreibt; ein nicht brechender weicher Trennstrich wird von LibreOffice nicht geschrieben (gemessen).
- OCR-Stichprobe: Bildseiten aus Dateien mit Wort ok, auch über MAX_PAGES (nur BuFI hat Bildseiten, 1800107.pdf scheitert im Index); dazu 10 Seiten nur mit Pfaden, getrennt ausgewiesen.
- Ein Lauf auf arm64 und in CI fehlt; der Plan sieht die echten Läufe nach dem Push in 03-17 vor. Die Zahlen hier sind lokal und nicht mit CI vergleichbar.

## Befunde für den Owner (nicht behoben, Umfang nicht ausgeweitet; Einzelheiten in deferred-items.md)

1. **DOCX mit Tabelle ohne Tabellenstil scheitert im Index-Kind** (`sh-1.docx`, `sh-2.docx`, 2 von 7 echten DOCX): `AttributeError` in `office.py:252 _attribute` aus `office_display.py:367`, seit 03-07. Folge seit 03-13: `test_container_corpus.py::test_negative_soffice_over_a_small_cap...` ist im Container rot, weil seine Kontrolle mit sh-1.docx jetzt `index_failed` statt review ergibt. Vor dem Push in 03-17 nötig.
2. **1800107.pdf scheitert im Index-Kind** (`FzErrorFormat` in `pdf_meta.py:123 _xmp_count`), seit 03-09.
3. **Blockschrift-PDF nicht lesbar** (13 Abweichungen); das Tor ist rot, der OCR-Beleg in 03-15 fehlt bis zu einem anderen Bau der Blockschrift.
4. Einmaliger SIGKILL des soffice-Kinds auf einer kleinen Fixture nach 771 ms.
5. Große abgeleitete DOCX erreichen die soffice-Wanduhr von 120 s; das Index-Kind braucht für die 126-seitige ODT bis 129 s, 300 Seiten lägen an der Wanduhr 300 s.
6. CI-Dauer: Modul 03-14 lokal 30 min, Korpusmodul mit Index und OCR lokal 24 min; der letzte grüne Sandbox-Lauf dauerte 35 min, Deckel 120 min. Reserve prüfen, sobald die CI-Zahlen da sind.

## Übergaben

- **03-15:** Blockschrift neu bauen oder den OCR-Beleg im echten Aufbau anders führen (Befund 3); `make_index_fixtures.py --no-images` muss weiter alle übrigen Fixtures schreiben, die sandbox.yml jetzt im Testabbild baut.
- **03-16:** keine.
- **03-17:** Push und CI-Läufe beider Architekturen; Leiter- und Größenvorschläge (index 768 MiB, index_ocr 1536 MiB, MAX_INDEX_BYTES 256 MiB) zur Owner-Entscheidung; Wanduhr index (Befund 5); Bündelung OCR (Empfehlung oben); Befunde 1 und 2 vorher beheben, sonst ist sandbox.yml rot; Eintrag W9 mit l_03_ocr_bitmap und Ersatzbeleg (Pillow-Fälle und DOCX/ODT über den Produktweg, alle 0 Abweichungen); Kandidatenliste je DOCX/ODT steht in `l_03_index_profile.files.*.candidates` (Checker W1).

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche. T-03-36 (Leiter mit Positivkontrolle, Vorschlag statt Festsetzung), T-03-37 (nur Zahlen, Wörter, Codepunkte und fingerprint; AST-Tor), T-03-38 (Gegenprobe ohne OCR und Lageprüfung der Wortboxen) umgesetzt.

## TDD Gate Compliance

test(03-14) `beba697` vor feat(03-14) `e7e215d`. Task 2 ist reiner Testcode (test(03-14) `cf10a97`).

## Self-Check: PASSED

- Dateien vorhanden: backend/tests/test_container_index.py, backend/tests/test_container_index_helpers.py, .planning/phases/03-positionsindex-und-dokumentmodell/deferred-items.md
- Commits vorhanden: beba697, e7e215d, cf10a97
