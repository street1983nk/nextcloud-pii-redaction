---
phase: 03-positionsindex-und-dokumentmodell
plan: 12
subsystem: index
tags: [ocr, index-kind, jail, profil, ram-waechter, DOC-04, T-03-29, T-03-30, T-03-31]
requires:
  - phase: 03-04
    provides: dpi-Deckel nach MAX_RENDER_PIXELS (workers/render.py)
  - phase: 03-05
    provides: store.append_unit, new_unit, load
  - phase: 03-11
    provides: Index-Kind mit ocrPages, Profil index
provides:
  - "workers/index_ocr.py: Kind python -I -m pii_redaction_backend.workers.index_ocr <pdf> <page> <outdir>, Antwort <outdir>/ocr-<page>.json mit verdict, hints, words"
  - "index/model.py: OCR_HINT (F2 = ja, Owner 16.12.2026)"
  - "sandbox/profiles.py: Profil index_ocr (120 s, 2 GiB, 64 MiB, deny_connect, python_child, TESSDATA in read_paths), Startwerte markiert"
  - "workers/child.py: index_ocr in PYTHON_CHILDREN; resources/memory_guard.py: NEED index_ocr 768 MiB, markiert"
  - "workers/render.py: page_dpi öffentlich (vorher _page_dpi), gemeinsamer dpi-Deckel"
affects: [03-13, 03-14, 03-17]
tech-stack:
  added: []
  patterns:
    - "Ein Kind je OCR-Seite; jeder Fehler der Seite wird Hinweis image_text_unread mit Exit 0, nur Argument- und Indexfehler ergeben Exit 2"
    - "Prüfbare Nahtstellen ocr_textpage und read_ocr, damit Logiktests ohne Tesseract laufen, ohne den echten OCR-Weg vorzutäuschen"
key-files:
  created:
    - backend/src/pii_redaction_backend/workers/index_ocr.py
    - backend/tests/test_index_ocr_worker.py
  modified:
    - backend/src/pii_redaction_backend/index/model.py
    - backend/src/pii_redaction_backend/workers/render.py
    - backend/src/pii_redaction_backend/sandbox/profiles.py
    - backend/src/pii_redaction_backend/workers/child.py
    - backend/src/pii_redaction_backend/resources/memory_guard.py
    - backend/tests/test_jail_profiles.py
    - backend/tests/test_jail.py
    - backend/tests/test_child.py
    - backend/tests/test_memory_guard.py
    - backend/tests/test_container_soffice.py
    - backend/tests/test_soffice_risks.py
key-decisions:
  - "03-12: Ein OCR-Kind je Kandidatenseite; Startkosten misst 03-14, Bündeln legt 03-17 dem Owner nur bei erheblichem Aufschlag vor"
  - "03-12: Fehlt der tessdata-Ordner, gilt die Seite als nicht gelesen (image_text_unread), bevor PyMuPDF überhaupt aufgerufen wird"
  - "03-12: Eine Seite, die selbst bei 36 dpi über MAX_RENDER_PIXELS liegt, wird nicht gelesen und ehrlich als image_text_unread gemeldet"
  - "03-12: image_text_ocr je Bildfläche aus get_image_info; Wörter außerhalb jeder Bildfläche (Vektorflächen) teilen sich ein Vereinigungsrechteck"
metrics:
  duration: "ca. 55 min"
  completed: 2026-12-16
---

# Phase 3 Plan 12: OCR-Kind je Seite Summary

OCR-Kind `workers/index_ocr.py` liest eine Kandidatenseite mit der in MuPDF eingebauten Tesseract-OCR (`get_textpage_ocr(full=False, language="deu+eng+fra", tessdata=TESSDATA)`), schreibt die GlyphLessFont-Zeichen als Einheit der Art `ocr` mit Wortnummern über `store.append_unit` in den Index und meldet gesenkte Auflösung oder Fehlschlag als Hinweis; dazu das eigene Profil `index_ocr`.

## Ergebnis

- **Task 1 (TDD):** RED `20319e0`, GREEN `6ca25d6`.
  - Vertrag: `python -I -m pii_redaction_backend.workers.index_ocr <pdf> <page> <outdir>`; Antwort `ocr-<page>.json` mit genau `verdict`, `hints`, `words` (nur Wörter der geschlossenen Liste und Zahlen), 0600, über temp und `os.replace`.
  - tessdata immer explizit (Pitfall 6); fehlt der Ordner, ist die Seite nicht gelesen, ohne Prozessstart.
  - dpi 300, gesenkt über `render.page_dpi` (gleiche Formel wie 03-04), dann `ocr_low_resolution` mit Seite.
  - Nur Spans in `GlyphLessFont` (die übrige Textschicht steht schon aus 03-11 im Index; Dubletten einer unsichtbaren Schicht bleiben getrennt, Pitfall 8). Wortnummer je Zeichen, 0 für Leerraum und Zeilentrenner; `geometry.areas_for_span` weitet damit auf das ganze OCR-Wort.
  - uid = höchste vorhandene uid plus 1, Seite muss im Index stehen; Schreiben nur über `store.append_unit` (keine eigene Schreiblogik).
  - Jede Ausnahme in OCR oder Anhängen: `verdict failed`, `image_text_unread` mit Seite, Exit 0 (W8, T-03-31). Exit 2 nur bei falschen Argumenten, Seite außerhalb Dokument oder Index, fehlendem Index oder bereits vorhandener Antwort.
  - `OCR_HINT = True` in `index/model.py` aus F2 (Owner-Freigabe 16.12.2026).
- **Task 2:** `841f229`. Profil `index_ocr` (Startwerte 120 s, 2 GiB RLIMIT_AS, 64 MiB, deny_connect, python_child, TESSDATA in read_paths) mit Kommentar "Startwert, Leiter in 03-14, festgesetzt in 03-17; nicht das Profil ocr der Tesseract-CLI (L-02-13)"; `PYTHON_CHILDREN` und `NEED["index_ocr"] = 768 MiB`. Test vergleicht das Profil `ocr` Feld für Feld mit dem Stand vor dem Plan (738f0d1).

## Lokale Grenzen (ehrlich)

- Lokal gibt es kein Tesseract. Geprüft sind Logik und Verträge: Aufrufargumente (Attrappe zeichnet auf), dpi-Deckel, Einheit und Hinweise aus einem synthetischen rawdict, Fehlerwege.
- Der echte OCR-Weg (Wörter erkannt, Herkunft `ocr`, Wortbox im Bildbereich, Koordinaten nach `partial_ocr`, das auf einer Kopie ohne Drehung arbeitet) ist **nicht** belegt; das ist der Container-Test in 03-14. Offen dort besonders: gedrehte Seiten (Koordinatenraum der OCR-Boxen gegen `page_info`-Matrix) und ob `get_image_info` und rawdict im selben Raum liegen.
- Belegt ohne Tesseract: der echte `get_textpage_ocr` auf einer Seite mit Bild und leerem tessdata-Ordner scheitert innerhalb von MuPDF, ohne `subprocess.run`/`Popen` (Test mit gesperrtem subprocess).
- Die Jail-Arbeit des Profils `index_ocr` läuft im Container noch nicht: die Arbeitsliste nennt sie als benannte Lücke `result=ladder-03-14`.
- `_next_uid` lädt den ganzen Index (bis MAX_INDEX_BYTES) nur für die höchste uid; der Speicher dafür zählt in die Leiter von 03-14.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] `render._page_dpi` öffentlich als `page_dpi`**
- **Found during:** Task 1
- **Issue:** Der dpi-Deckel aus 03-04 war privat; eine zweite Formel hätte zwei Schreibweisen des Deckels ergeben.
- **Fix:** Umbenannt, drei Stellen in render.py; Verhalten unverändert (render-Tests grün).
- **Commit:** 6ca25d6

**2. [Rule 3 - Blocking] Profillisten in weiteren Tests**
- **Found during:** Task 2 (voller pytest)
- **Issue:** `test_jail.py` (CONNECT_REFUSED), `test_container_soffice.py` (CONNECT_REFUSED, Arbeitsliste muss jedes Profil außer soffice nennen) und `test_soffice_risks.py` zählen die Profile auf.
- **Fix:** `index_ocr` eingetragen; in der Container-Arbeitsliste als Lückenzeile `ladder-03-14`, weil das Kind einen Index im selben outdir braucht und die echte Arbeit 03-14 ist.
- **Commit:** 841f229

**3. [Rule 2 - Fail-closed] Seite über dem Deckel auch bei 36 dpi**
- **Found during:** Task 1
- **Issue:** `page_dpi` wirft unter MIN_DPI; ohne Behandlung wäre das ein stiller Abbruch.
- **Fix:** Fällt in den Fehlerweg: `image_text_unread`, keine OCR; eigener Test (14400 pt).
- **Commit:** 6ca25d6

## Threat Flags

Keine neue Fläche über das Register hinaus. T-03-29 (tessdata explizit, gesperrtes subprocess), T-03-30 (dpi-Deckel, eigenes Profil mit RLIMIT_AS und Wanduhr, Leiter 03-14) und T-03-31 (failed mit image_text_unread; harter Abbruch im Runner 03-13) sind umgesetzt bzw. an 03-13/03-14 übergeben.

## Gates

- ruff check und ruff format --check grün, pyright (latest, basic) 0 Fehler, vulture grün.
- Voller pytest (Ausgabe in Datei, echter Exit-Code 0): 2924 passed, 205 skipped; erster Lauf vor Task-2-Nachzug zeigte 2 rote Tests in test_soffice_risks.py (Profilliste), behoben in 841f229.

## Self-Check: PASSED

- Dateien vorhanden: workers/index_ocr.py, tests/test_index_ocr_worker.py
- Commits vorhanden: 20319e0, 6ca25d6, 841f229
- TDD-Tore: test(03-12) 20319e0 vor feat(03-12) 6ca25d6
