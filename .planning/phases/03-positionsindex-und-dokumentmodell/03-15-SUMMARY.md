---
phase: 03-positionsindex-und-dokumentmodell
plan: 15
subsystem: ci
tags: [e2e, hinweise, kanarie, ocr, blockschrift, volumen, DOC-01, DOC-03, DOC-04, T-03-39, T-03-40, T-03-41, T-03-48]
requires:
  - phase: 03-10
    provides: Sperre 409 hintsPending, POST hints/seen
  - phase: 03-13
    provides: Index- und OCR-Kind im Produktweg
  - phase: 03-14
    provides: Tor l_03_ocr_bitmap, make_index_fixtures in sandbox.yml
provides:
  - "ci/hints.sh: drei Aufträge bis review, Hinweiszeilen gegen HintType.php, Sperre 409/404/200/202, Volumensuche UTF-8 und UTF-32LE mit Positivkontrolle in review und ohne Treffer nach purge, Marker ci/out/hints-ok"
  - "ci/canary.sh: work/<job>/index als benannte Ausnahme solange der Auftrag gehalten ist, Volumensuche nach dem letzten purge (aus hints.sh geladen), oc_pii_job_hints im Dump geprüft, EXPECTED_COPIES 15"
  - "ci/make_index_fixtures.py: Blockschrift als kantengeglättete Strichschrift, die die OCR liest; --no-images; --mixed"
  - "deploy-harp.yml: Schritt Hints end to end nach Playwright, vor measure.sh und canary.sh"
affects: [03-17, 03-18]
tech-stack:
  added: []
  patterns:
    - "Volumensuche als sourcebare Shellfunktion (HINTS_SOURCE_ONLY=1), grep im Backend-Container, Ausgabe nur Zahlen und Pfade"
    - "gehaltene Aufträge (offener Status oder purge ausstehend) als einzige Ausnahme der Volumensuche"
key-files:
  created:
    - ci/hints.sh
    - backend/tests/test_ci_hints.py
  modified:
    - ci/make_index_fixtures.py
    - ci/canary.sh
    - .github/workflows/deploy-harp.yml
    - backend/tests/test_ci_index_fixtures.py
    - backend/tests/test_container_index.py
    - backend/tests/test_workflows.py
key-decisions:
  - "03-15: Blockschrift als Strichschrift (Linien und Ellipsenbögen, runder Stift, Kantenglättung) mit dem Wort MERKZEICHEN davor; ohne das Wort setzte die OCR stets ein Leerzeichen vor die erste Ziffer oder las 7 als / und 9 als Y"
  - "03-15: l_03_ocr_bitmap verlangt jetzt 0 Abweichungen statt höchstens 1, weil hints.sh den Kanarienwert exakt im Index sucht"
  - "03-15: Die Volumenprüfung nach purge erlaubt Treffer nur unter work/<id>/ gehaltener Aufträge (Status offen oder Aufgabe purge); jeder andere Treffer im ganzen Volume ist rot"
  - "03-15: Gemischte Fixtures (PDF mit vier, DOCX mit zwei Hinweisklassen) nur mit --mixed, damit die Einzelfälle, sandbox.yml und deren Tests unverändert bleiben"
  - "03-15: hints.sh läuft nach Playwright, damit dessen Abläufe von alice unberührt bleiben"
metrics:
  duration: "ca. 190 min"
  completed: 2026-12-16
---

# Phase 3 Plan 15: Ende-zu-Ende-Lauf der Hinweise und Kanarienregel für den Index Summary

ci/hints.sh belegt im echten Aufbau (Nextcloud 34.0.3, HaRP, Backend-Abbild dieses Stands) Hinweise ohne Klartext in der Datenbank, die serverseitige Sperre 409 bis zur Kenntnisnahme, die OCR im Produktweg an einer Blockschrift ohne Pillow und das Verschwinden des Index nach purge; die Volumensuche sucht in UTF-8 und UTF-32LE und ist an einem echten Index nachweislich treffsicher.

## Ergebnis

- **Blockschrift neu (Übergabe aus 03-14):** Die 5x7-Rasterschrift ist ersetzt durch eine Strichschrift aus Linien und Ellipsenbögen (14 Einheiten Versalhöhe, 4 px je Einheit, Stift 2,1 Einheiten, Kante aus dem Abstand zum nächsten Strich), nur Standardbibliothek. Gewählt nach drei Messreihen im Testabbild durch MuPDFs OCR wie `workers/index_ocr.py` (deu+eng+fra, 300 dpi, full=False): ohne vorangestelltes Wort nie fehlerfrei; mit `MERKZEICHEN ` fehlerfrei am gewählten Punkt und an allen Nachbarn Stift 1,9/2,3, Größe 3,5 px und Abstand 4,0.
- **03-14-Tor grün und verschärft:** `test_l_03_ocr_bitmap` im Testabbild: `found=true edits=0 best_edits=0 boxes=26 boxes_in_image=26 all_origin_ocr=true absent_before_ocr=true` (vorher 13 Abweichungen). Die Erwartung ist von "höchstens 1 Abweichung" auf "0" geschärft, weil hints.sh den Kanarienwert exakt im Index sucht. Die beiden Pillow-Fälle laufen unverändert grün (0 Abweichungen).
- **Bauer:** `--no-images` lässt die fünf Pillow-Fälle weg, ohne Pillow zu importieren (Test mit blockiertem PIL); ohne Option und ohne Pillow bricht er mit Exit 1 ab und schreibt nichts. `--mixed` schreibt `pdf_hints_mixed.pdf` (Text links der Seite, Render-Modus 3 in q/Q, Ebene aus, Info-Autor) und `docx_hints_mixed.docx` (w:vanish, Kommentar).
- **ci/hints.sh** nach dem Ablauf des Plans; Volumensuche `canary_hit_files`/`canary_hits`/`canary_outside` als sourcebare Funktionen.
- **ci/canary.sh** lädt dieselbe Suche, benennt `work/<job>/index` als Ausnahme, prüft nach dem letzten purge das ganze Volume, verlangt `ci/out/hints-ok` und prüft `oc_pii_job_hints` im Dump der oc_pii_*-Tabellen.
- **deploy-harp.yml:** Schritt "Hints end to end" nach Playwright, vor Measurements und Canary; Reihenfolgeregel mit Selbsttest in test_workflows.py.

## Ende-zu-Ende-Beleg (lokal, echter Aufbau, echter Exit-Code)

Aufbau wie deploy-harp.yml, lokal auf Docker Desktop amd64: Runner-Container aus `nextcloud:34.0.3-apache` (PHP 8.5, eingebauter Server mit 8 Workern, SQLite, loglevel 1, keine Rotation), HaRP mit dem gepinnten Digest `603fdf5c`, nginx davor auf 8090, eigene Registry auf 5005, Backend-Abbild `--target runtime` dieses Stands, PHP-App mit dem Bündel von 03-16. Schritte: make_fixtures, seed, flow.sh ×6, hints.sh, canary.sh.

| Schritt | Exit | Dauer |
|---|---|---|
| flow.sh pdf/docx/odt alice, pdf elke/fleur/greta | je 0 | 81, 35, 30, 32, 31, 24 s |
| hints.sh | 0 | 59 s |
| canary.sh | 0 | 4 s |
| canary.sh ohne ci/out/hints-ok (Negativprobe) | 1 | "ci/out/hints-ok is missing" |

hints.sh:
- Hinweiszeilen: hints-mixed.pdf 4 Zeilen (document_properties, hidden_layer, invisible_text, offpage_text), hints-bitmap.pdf 1 (image_text_ocr), hints-office.docx 2 (comments, hidden_text); je Zeile genau ein Wort aus den 26 von HintType.php, sonst Zahlen oder NULL.
- Sperre je Auftrag: 409 mit hintsPending true, hints/seen als bob 404, als alice 200, danach 202; alle drei bis published.
- Volumen in review (Positivkontrolle): UTF-32LE-Treffer im Index 1, 1 und 2 Dateien; UTF-8 in hints.json 0, im Indexordner 0. Beim Blockschrift-Auftrag steht der Kanarienwert nur als Pixel, der Treffer belegt die OCR im echten Aufbau.
- Nach purge: work/<job> der drei Aufträge weg, kein Treffer im Volume außerhalb gehaltener Aufträge (0 gehalten).

Gegenproben mit anderem Muster (Python im Backend-Container, `bytes.count` in beiden Kodierungen und Laden jedes Index mit `store.load`, nicht grep):
- nach purge: 1 Datei im Volume (state.db), 0 Treffer;
- ein weiterer Blockschrift-Auftrag in review: einziger Treffer `work/16/index/u1.chr` mit UTF-32LE 1, UTF-8 0; der Kanarienwert steht nur in der Einheit der Art `ocr`.
- `canary_outside` am echten Volume: ohne gehaltenen Auftrag 1 Treffer (u1.chr von Auftrag 16), mit Auftrag 16 als gehalten 0.
- canary.sh danach: 15 Kopien, 86 Dateien ohne Kanarienwert, 8 Zeilen oc_pii_job_hints im Dump, Volumen ohne Treffer außerhalb des einen gehaltenen Auftrags.

## Verifikation

- Plan-Verify: `tests/test_ci_hints.py`, `test_ci_scripts.py`, `test_shared_scripts_lint.py`, `test_ci_index_fixtures.py`, `test_workflows.py`, `test_workflow_pins.py`: 150 passed. Der Hilfstest läuft lokal mit Git-Bash (grep 3.0 kann -P mit NUL), in CI mit /bin/bash.
- Voller Lauf: `uv run pytest -q` in Datei, 3181 passed, 217 skipped, Exit 0.
- `ruff check` (backend, ../scripts, ../ci) Exit 0, `ruff format --check` 212 Dateien unverändert, `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` 0 Fehler, `vulture` Exit 0.
- `uvx --from shellcheck-py==0.9.0.6 shellcheck -x ci/*.sh` wie python.yml: Exit 0 (Positivkontrolle mit fehlerhaftem Skript: Exit 1).
- Plan-Greps: hintsPending 3, hints/seen 6, `grep -r -c -a -P` 1, `|| true` 0 in hints.sh; hints.sh 1 in deploy-harp.yml; `work/<job>/index` 1, HINTS_SOURCE_ONLY 2, utf32le 1 in canary.sh.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Blockschrift unlesbar (Übergabe 03-14)**
- **Found during:** Vorbereitung Task 1
- **Issue:** Die Rasterschrift ergab 13 Abweichungen; ohne lesbare Blockschrift ist die Positivkontrolle in hints.sh wertlos.
- **Fix:** Strichschrift mit Kantenglättung und vorangestelltem Wort, gemessen; 03-14-Tor auf 0 Abweichungen geschärft.
- **Commit:** 519349f

**2. [Rule 1 - Bug] Render-Modus 3 lebte im Grafikzustand weiter**
- **Found during:** Prüfung der gemischten PDF mit dem Indexkind im Testabbild
- **Issue:** `3 Tr` ohne q/Q machte die Ebenenzeile dahinter ebenfalls unsichtbar, hidden_layer fehlte.
- **Fix:** Modus in q/Q gekapselt, Test auf die Kapselung.
- **Commit:** 6d6f9ac

**3. [Rule 3 - Blocking] Gemischte Fixtures**
- **Issue:** Der Plan verlangt eine PDF mit mehreren Klassen und eine DOCX mit vanish und Kommentar; der Bauer hatte nur Einzelfälle.
- **Fix:** Option `--mixed` mit zwei Dateien aus denselben Bausteinen und Markern; Einzelfälle und sandbox.yml unverändert.
- **Commit:** 6d6f9ac

**4. [Rule 2 - Correctness] Volumenprüfung nach purge mit gehaltenen Aufträgen**
- **Issue:** Andere Skripte und Playwright lassen Aufträge in review; ihr Index trägt den Kanarienwert bis zum purge. Eine nackte Suche über das ganze Volume wäre dann rot, ohne dass etwas leckt.
- **Fix:** `canary_outside` erlaubt Treffer nur unter work/<id>/ von Aufträgen mit offenem Status oder ausstehendem purge (aus oc_pii_jobs), alles andere ist rot. Am echten Volume mit Positivkontrolle belegt.
- **Commit:** 2c139b2, 03f3b8b

**5. [Rule 1 - Bug] Variablenname kollidierte mit der Umleitungsregel**
- **Issue:** `local text` in hints.sh machte `text` in canary.sh für test_ci_scripts Regel 2 zu einer Variable außerhalb von ci/out.
- **Fix:** umbenannt.
- **Commit:** 03f3b8b

### Bewusste Auslegungen

- Die Fixtures baut hints.sh selbst (Plan-Ablauf Schritt 1), kein eigener Workflow-Schritt.
- hints.sh läuft nach Playwright (Plan: nach routes.sh, vor measure.sh/canary.sh), damit die Playwright-Abläufe von alice keine zusätzlichen Aufträge sehen.
- Die Positivkontrolle im Volume läuft vor der Sperrprüfung (vor jeder Kopie), im Kopf als Punkt 4 geführt.
- Lokaler Aufbau: seed.sh scheiterte einmal an einem Wettlauf beim Teamordner (MKCOL 409), der Rest von seed.sh lief danach unverändert durch (deferred-items.md). Abweichungen gegenüber CI: Nextcloud aus dem Docker-Abbild statt Server-Checkout, nur stable34, nur amd64, ohne refusals/rights/stale/queue/routes/Playwright/measure.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche. T-03-39 (zwei Kodierungen, Hilfstest am echten Index, Positivkontrolle, kein Treffer nach purge), T-03-40 (DB-Prüfung gegen HintType.php, oc_pii_job_hints im Kanarienscan), T-03-41 (409, 404, 202 im echten Aufbau), T-03-48 (Blockschrift ohne Pillow, Treffer im Index nur über OCR) umgesetzt und lokal belegt.

## Offene Punkte

- **03-17:** Push und echte deploy-harp-Läufe aller sieben Beine (MariaDB-Bein: `db_query` über den Dienstcontainer, lokal nicht gelaufen); arm64-OCR der Blockschrift (Tesseract-Gleitkomma kann abweichen, das Tor l_03_ocr_bitmap in sandbox.yml zeigt es zuerst); Laufzeit des neuen Schritts (lokal 59 s); Wettlauf in seed.sh beobachten; die Altfehler sh-1/sh-2.docx und 1800107.pdf bleiben offen (hier nicht als Fixtures genutzt).
- **Owner-Frage:** Text, der zugleich unsichtbar und in einer abgeschalteten Ebene steht, bekommt nur invisible_text (deferred-items.md).
- **Später:** Laufzeit der Volumensuche, sobald Modelle im Volume liegen.

## TDD Gate Compliance

Task 1: test(03-15) `6d6f9ac` (RED, 17 rot) vor feat(03-15) `2c139b2` (GREEN). Die Blockschrift (`519349f`) ist als fix vor dem RED-Commit gelandet, mit ihren Tests im selben Commit; ihr rotes Tor stammt aus 03-14.

## Self-Check: PASSED

- Dateien vorhanden: ci/hints.sh, backend/tests/test_ci_hints.py, ci/canary.sh, ci/make_index_fixtures.py
- Commits vorhanden: 519349f, 6d6f9ac, 2c139b2, 03f3b8b, 6c17208
