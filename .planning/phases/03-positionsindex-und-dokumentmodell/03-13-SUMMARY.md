---
phase: 03-positionsindex-und-dokumentmodell
plan: 13
subsystem: runner
tags: [runner, index-kind, ocr-kind, hints, ack, grenztor, DOC-01, DOC-03, DOC-04, T-03-32, T-03-33, T-03-34, T-03-35]
requires:
  - phase: 03-04
    provides: Seitenbilder und meta.json aus dem render-Kind
  - phase: 03-08
    provides: PHP-Seite des review-acks mit Pflichtfeld hints, Stufen indexing/reading_images, Grund index_failed
  - phase: 03-11
    provides: workers/index.py mit Antwort hints.json, Profil index
  - phase: 03-12
    provides: workers/index_ocr.py mit Antwort ocr-<n>.json, Profil index_ocr, TESSDATA
provides:
  - "runner._analyze: nach der Seitengrenze Stufe indexing mit dem Index-Kind, dann reading_images n von m mit einem OCR-Kind je Kandidatenseite, dann ack(review) mit den zusammengefassten Hinweisen"
  - "runner._read_hints, _read_ocr, _merge_hints, _remove_index, IndexAnswer, OcrAnswer; _child_failure_reason kennt index (index_failed) und index_ocr (None, wird image_text_unread)"
  - "nc.ack/ack_outcome: Feld hints in der Form von Hint.to_answer, bei review immer (leere Liste eingeschlossen), bei jedem anderen Ergebnis ein Programmierfehler"
  - "tests/test_server_boundary.py: AST-Tor über runner/, api/, main.py, nc.py, companion.py plus Laufzeittor tests/probes/server_imports.py, beide mit Positivkontrolle"
affects: [03-14, 03-15, 03-17]
tech-stack:
  added: []
  patterns:
    - "Antwortdateien der Kinder: Größendeckel vor dem Lesen, O_NOFOLLOW|O_NONBLOCK, nur reguläre Datei, keine doppelten Schlüssel, kein NaN, jeder Hinweis neu als Hint gebaut"
    - "Zwei Tore mit zwei Mustern: Importzeilen per AST und tatsächlich geladene Module per eigenem Prozess"
key-files:
  created:
    - backend/tests/test_server_boundary.py
    - backend/tests/probes/server_imports.py
  modified:
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/src/pii_redaction_backend/nc.py
    - backend/tests/test_runner.py
    - backend/tests/test_nc.py
    - backend/tests/test_container_corpus_helpers.py
key-decisions:
  - "03-13: Eine OCR-Antwort außerhalb ihrer Form (fehlt, kein JSON, falsches Wort, fremde Seite) wird wie ein hart beendetes OCR-Kind zu image_text_unread für die Seite; der Auftrag geht weiter"
  - "03-13: _merge_hints fasst über MAX_HINTS zuerst je Wort und Seite zusammen, danach verliert jeweils das Wort mit den meisten Einträgen seine Seiten, bis die Liste passt; so bleiben Seiten erhalten, wo es geht"
  - "03-13: Der Runner nimmt TESSDATA und answer_name aus workers/index_ocr.py (oben nur Standardbibliothek und index.model); das Laufzeittor belegt, dass dabei kein Parser in den Serverprozess kommt"
  - "03-13: reading_images zählt Seiten mit Bildern; die Zustandszeile des Backends behält die Dokumentseiten als pages_total"
metrics:
  duration: "ca. 45 min"
  completed: 2026-12-16
---

# Phase 3 Plan 13: Runner-Einbindung, Antwortprüfung, Index-Lebensdauer, Server-Grenztor Summary

Index-Kind und OCR-Kind laufen jetzt im Produktweg jeder Analyse: Stufe `indexing`, dann `reading_images` n von m je Kandidatenseite; der Server liest nur `hints.json` und `ocr-<n>.json` mit Deckel und geschlossenen Schlüsseln, fasst die Hinweise auf höchstens 200 zusammen und schickt sie mit `ack(review)`; im Fehlerpfad verschwinden Index, Antworten, Seitenbilder und `meta.json`.

## Ergebnis

- **Task 1 (TDD):** RED `210779d`, GREEN `74a8b72`.
  - `_read_hints(path, pages)`: höchstens 256 KiB (fstat vor dem Lesen, Lesen bis cap + 1), genau verdict/hints/ocrPages/chars/units, verdict ok, höchstens MAX_HINTS Hinweise, jeder über `Hint(...)` neu gebaut, Seite 1 bis pages, ocrPages streng steigend in 1 bis pages, chars und units ganze Zahlen 0 bis 10^9.
  - `_read_ocr(path, page)`: höchstens 64 KiB, genau verdict/hints/words, nur image_text_ocr, image_text_unread, ocr_low_resolution mit der Seite des Laufs; failed trägt image_text_unread, ok nicht.
  - Gemeinsamer Leser `_capped_object`: kein Link, kein FIFO (öffnet nicht blockierend, nur reguläre Datei), doppelte Schlüssel, NaN und Infinity abgelehnt, Fehlermeldungen ohne Dateiinhalt (Test mit Kanarienwert an fünf Zahlenstellen).
  - `_merge_hints`: Reihenfolge HintType, dann Seite; Test mit 500 Eingaben (<= 200, Summe je Wort, jedes Wort mindestens einmal).
  - `nc.ack(..., hints=...)`: review sendet immer `hints` (leere Liste ohne Angabe, das schließt die 400-Lücke seit 03-08), andere Ergebnisse mit hints werfen vor dem Senden.
  - Gegenprobe mit anderem Muster: die Antworten der echten Kinder (`workers/index.py` auf einem PDF mit Bildseite, `workers/index_ocr.py` ohne tessdata) einmal per json, einmal über die Leser.
- **Task 2 (TDD):** RED `e97cca3`, GREEN `b7c8fe6`, Nachzug Testharness `383604a`.
  - `_analyze`: nach `too_many_pages` und rendering 1/pages: `indexing` ohne Zähler, Index-Kind (PDF: `src.pdf pdf - <folder>`, read nur die Quelle; DOCX/ODT: Original `src.<fmt>` plus Vorschau-PDF, nie die bereinigte Kopie), `_read_hints`, dann bei Kandidaten `reading_images` 0/m und je Seite ein OCR-Kind (read: PDF und TESSDATA) mit Zähler +1, `_merge_hints`, `_remove_sources`, `ack(review, hints=...)`.
  - `_child_failure_reason("index", ...)` ergibt index_failed für Wanduhr, SIGXCPU, SIGKILL (auch Exit 137), SIGABRT, Exit 1, Exit 2 und SIGXFSZ; `"index_ocr"` ergibt None; Exit 71 in beiden protection_broken. Regressionstabelle für render, soffice, precheck und sanitize unverändert grün.
  - OCR-Kind mit Wanduhr, SIGKILL, SIGXCPU, SIGABRT oder Exit 2 sowie jede kaputte OCR-Antwort: Hinweis image_text_unread mit Seite, Auftrag geht in review; Exit 71: protection_broken, kein weiteres OCR-Kind.
  - `_remove_index` in `_fail`: `index/`, `hints.json*`, `ocr-*.json*`, `candidates.json*`, `page-*.png*`, `meta.json*`. Test prüft per Verzeichnisliste (nicht mit den Mustern der Umsetzung), dass nur `verdict.json` bleibt. Erfolg: `index/`, Seitenbilder und `meta.json` bleiben, `src*` und `pdf/` gehen. Abbruch nach dem Index-Schritt und purge: Ordner weg.
  - Grenztor `test_server_boundary.py`: AST über runner/, api/, main.py, nc.py, companion.py (auch Importe in Funktionen, `importlib.import_module`/`__import__` mit festem Namen, relative Importe); 15 verfälschte Quelltexte und eine verfälschte Kopie des echten runner.py lassen es anschlagen, model, Strings und Kommentare nicht. Zweites Muster: `tests/probes/server_imports.py` importiert die Servermodule in eigenem Prozess und meldet geladene Parser und index-Module; Positivkontrolle mit `index.pdf` meldet pymupdf.

## Verifikation

- Voller pytest (Ausgabe in Datei im Scratchpad, echter Exit-Code): 3094 passed, 206 skipped, Exit-Code 0 (247 s); ein Zwischenlauf hatte 1 rot in test_soffice_risks.py::test_a_real_second_start_with_its_cmdline_still_counts (WinError 32, Dateisperre unter Windows auf tmp/proc/97/stat, ohne Bezug zu 03-13), allein und im Volllauf danach grün.
- Erster Volllauf nach Task 2: 2 rot in `test_container_corpus_helpers.py` (der In-Prozess-Kinderersatz der Korpus-Harness schickte das Index-Kind an render.main); behoben, siehe Abweichung 4.
- ruff check, ruff format --check: grün; pyright (latest, basic): 0 Fehler; vulture: grün.
- Plan-Greps: `_read_hints|_read_ocr|_merge_hints` 3, `_remove_index` 2, `Stage.INDEXING|Stage.READING_IMAGES` 4, `INDEX_FAILED` 2.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Härtung] Antwortdateien ohne Link, ohne FIFO, ohne doppelte Schlüssel**
- **Found during:** Task 1
- **Issue:** Ein übernommenes Kind kann statt seiner Antwort einen Link (etwa auf /proc/self/environ des Servers) oder ein FIFO ablegen; ein FIFO hielte das open im Server für immer fest, json.loads nimmt doppelte Schlüssel und NaN still.
- **Fix:** `_capped_object` mit O_NOFOLLOW|O_NONBLOCK, S_ISREG-Prüfung, Deckel vor und beim Lesen, object_pairs_hook und parse_constant. Linux-Test mit Symlink und FIFO (lokal Windows: übersprungen, läuft in python.yml).
- **Commit:** 74a8b72

**2. [Rule 2 - Fail-closed] Kaputte OCR-Antwort wird image_text_unread**
- **Found during:** Task 2
- **Issue:** Der Plan nennt nur das hart beendete OCR-Kind; eine fehlende oder verfälschte Antwort bliebe sonst ungeregelt.
- **Fix:** ValueError/OSError aus `_read_ocr` ergibt den Hinweis image_text_unread für die Seite (T-03-35).
- **Commit:** b7c8fe6

**3. [Rule 1 - Bug] reading_images überschrieb pages_total der Zustandszeile**
- **Found during:** Task 2
- **Issue:** `_report` schrieb jeden Zähler-Gesamtwert als pages_total in die SQLite-Zeile; bei reading_images ist das die Zahl der Bildseiten.
- **Fix:** Für READING_IMAGES wird pages_total nicht geschrieben (COALESCE behält die Dokumentseiten); Test.
- **Commit:** b7c8fe6

**4. [Rule 3 - Blocking] In-Prozess-Kinderersatz der Korpus-Harness**
- **Found during:** voller pytest nach Task 2
- **Issue:** `in_process_child` in `test_container_corpus_helpers.py` leitete jedes unbekannte Kind an render.main; das Index-Kind scheiterte dort, zwei Harness-Tests liefen auf index_failed.
- **Fix:** index und index_ocr werden an ihre echten main-Funktionen geleitet, TESSDATA als Lesepfad erlaubt; der DOCX-Harnesstest prüft zusätzlich, dass die Stufe indexing erreicht wurde.
- **Commit:** `383604a`

### Bewusste Auslegungen

- `_merge_hints` Schritt 2 ("dann je Wort ohne Seite") fasst nicht alle Wörter auf einmal zusammen, sondern immer das Wort mit den meisten Einträgen, bis die Liste passt. Ergebnis immer <= MAX_HINTS, Summen je Wort bleiben (gedeckelt bei MAX_HINT_COUNT), mehr Seitenbezug für die Prüfseite.
- verdict "failed" in hints.json ist ein ValueError und wird damit index_failed (der Plan schreibt "failed -> INDEX_FAILED").
- Die volle Suite schreibt in den Scratchpad statt nach `../ci/out/` (Vorgabe des Auftrags).

## Befund für den Owner (nicht geändert, Umfang nicht ausgeweitet)

Das Laufzeittor zeigt: im Serverprozess sind `index.store` und `index.normalize` geladen. Ursache ist nicht ein Server-Modul, sondern `sandbox/profiles.py` (03-11), das `MAX_INDEX_BYTES` aus `index.store` als RLIMIT_FSIZE des Profils index holt. Beide Module laden oben keinen Parser, der Server ruft keine ihrer Funktionen (das AST-Tor hält die Serverdateien davon fern). Das Tor führt sie als `ALLOWED_LOADED` mit Begründung. Angebot: `MAX_INDEX_BYTES` nach `index/model.py` verschieben, dann wird die Liste leer (vier Dateien betroffen).

## Übergaben

- **03-14:** In python.yml läuft `test_analyze_through_the_real_render_child` jetzt auch mit dem echten Index-Kind in der Jail (lokal Windows, nicht gelaufen); die Korpusläufe im Container starten je Auftrag zusätzlich Index- und OCR-Kinder: Zeit und Speicher fließen in die Leiter. Ein OCR-Kind, das nach `append_unit` hart endet, hinterlässt seine Einheit im Index, der Hinweis sagt trotzdem image_text_unread (vorsichtige Seite).
- **03-15:** Volumenprüfung nach purge und nach failed (nichts von `index/`, `page-*.png`, `meta.json`); Ende-zu-Ende der Hinweise bis zur Prüfseite. Der review-ack trägt jetzt immer `hints`, die 400-Lücke zwischen 03-08 und 03-13 ist zu.
- **03-17:** weiterhin kein Push vor 03-17; Owner-Angebot `MAX_INDEX_BYTES` (siehe Befund).

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche über das Register hinaus. T-03-32 (AST- und Laufzeittor), T-03-33 (`_remove_index` in `_fail`, `_remove` bei Abbruch und purge), T-03-34 (geschlossene Leser plus Hint-Bau, PHP prüft ein drittes Mal) und T-03-35 (image_text_unread je gescheiterter Seite) sind umgesetzt und getestet.

## TDD Gate Compliance

test(03-13) `210779d` vor feat(03-13) `74a8b72`; test(03-13) `e97cca3` vor feat(03-13) `b7c8fe6`. Das Grenztor selbst war im RED-Commit schon grün (ein Tor über den bestehenden Stand, seine Selbsttests mit verfälschter Probe schlagen an).

## Self-Check: PASSED

- Dateien vorhanden: backend/tests/test_server_boundary.py, backend/tests/probes/server_imports.py
- Commits vorhanden: 210779d, 74a8b72, e97cca3, b7c8fe6, 383604a
