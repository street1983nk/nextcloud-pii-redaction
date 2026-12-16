---
phase: 03-positionsindex-und-dokumentmodell
plan: 11
subsystem: index
tags: [index-kind, jail, profil, ram-waechter, hints, DOC-01, DOC-02, DOC-03, DOC-04, T-03-26, T-03-27, T-03-28]
requires:
  - phase: 03-05
    provides: store.IndexWriter, load, new_unit, MAX_INDEX_BYTES
  - phase: 03-06
    provides: office_units (Anker auf das Original)
  - phase: 03-07
    provides: resolve_visibility, candidates, write_candidates
  - phase: 03-09
    provides: pdf_units, aggregate
provides:
  - "workers/index.py: Kind python -I -m pii_redaction_backend.workers.index <src> <fmt> <preview|-> <outdir>, Index nach <outdir>/index, Antwort <outdir>/hints.json (verdict, hints, ocrPages, chars, units)"
  - "sandbox/profiles.py: Profil index (300 s, 2 GiB RLIMIT_AS, file_size MAX_INDEX_BYTES, deny_connect, python_child), Startwerte markiert"
  - "workers/child.py: index in PYTHON_CHILDREN; resources/memory_guard.py: NEED index 768 MiB, markiert"
  - "store.IndexWriter.part_code(name): Teilnummer für XML-Einheiten"
affects: [03-12, 03-13, 03-14, 03-17]
tech-stack:
  added: []
  patterns:
    - "Kind-Einstieg nach render.py: nur Exit-Code, keine Ausgabe, bei Fehler nichts dieses Laufs zurücklassen"
    - "Vorschau-Einheiten = pdf_units der Vorschau, per dataclasses.replace auf kind preview und uid hinter den XML-Einheiten"
key-files:
  created:
    - backend/src/pii_redaction_backend/workers/index.py
    - backend/tests/test_index_worker.py
  modified:
    - backend/src/pii_redaction_backend/index/store.py
    - backend/src/pii_redaction_backend/sandbox/profiles.py
    - backend/src/pii_redaction_backend/workers/child.py
    - backend/src/pii_redaction_backend/resources/memory_guard.py
    - backend/tests/test_jail_profiles.py
    - backend/tests/test_jail.py
    - backend/tests/test_child.py
    - backend/tests/test_memory_guard.py
    - backend/tests/test_container_soffice.py
    - backend/tests/profile_work.py
    - backend/tests/test_soffice_risks.py
    - backend/tests/test_runner.py
key-decisions:
  - "Index-Kind verweigert den Lauf (Exit 2), wenn <outdir>/index oder hints.json schon existiert: es löscht nie etwas, das es nicht selbst angelegt hat"
  - "chars = Länge des normalisierten Stroms des geschriebenen und mit store.load zurückgelesenen Index (Rundweg im Kind)"
  - "Hinweise DOCX/ODT: Vorschau-Hinweise (Seite, Rechteck) + office_hints + Anzeigehinweise, gemeinsam aggregiert, höchstens MAX_HINTS je Datei; ocrPages nur aus dem angezeigten PDF"
  - "Profil index startet mit deny_connect (connect() verweigert); der Sandbox-Beleg unter der Verweigerung kommt mit der Leiter in 03-14"
  - "Startwerte: Profil 300 s / 2 GiB, NEED 768 MiB, beide mit Kommentar Startwert/03-14/03-17; Tor-Test prüft den Kommentar"
requirements-completed: []
duration: ca. 45 min
completed: 2026-12-16
---

# Phase 3 Plan 11: Index-Kind und Profil Summary

**Das Index-Kind baut je Auftrag einen Positionsindex (PDF aus der Quelle, DOCX/ODT aus dem Original plus Vorschau-Einheiten und Kandidatenliste), schreibt ihn nur nach <outdir>/index und antwortet in hints.json ausschließlich mit Wörtern geschlossener Listen und Zahlen; es läuft im Jail-Profil index mit markierten Startwerten.**

## Accomplishments

- `workers/index.py`: Aufruf `<src> <fmt> <preview|-> <outdir>`; PDF: `pdf_units` und `IndexWriter`; DOCX/ODT: `office_units` (Original), `resolve_visibility`, XML-Einheiten mit Anker- und Sichtbarkeitsspalte, Vorschau-Einheiten (kind preview) hinter den XML-Einheiten, `candidates.json` im Index-Ordner.
- Antwort mit genau fünf Schlüsseln, über tmp-Datei und `os.replace`, Modus 0600; keine Logs, keine Ausgabe (grep auf `print(`/`logging` = 0, als Test).
- Jeder Fehler (kaputte Quelle, kaputte Vorschau, Größendeckel, MemoryError) löscht Index-Ordner, tmp-Datei und hints.json, Exit 2; falsche Argumente (unbekanntes Format, Vorschau bei PDF, fehlende Vorschau bei DOCX/ODT, falsche Anzahl) Exit 2.
- Profil `index` in `PROFILES`, `index` in `PYTHON_CHILDREN`, `NEED["index"] = 768 MiB`; `CONNECT_REFUSED` im Jail-Test um index ergänzt. oom_score_adj 1000 setzt das Jail für jedes Kind (Phase-2-Muster), im Recorder-Lauf für index sichtbar (`('oom', 1000)`).

## Task Commits

1. Task 1 RED `6c6d348` test(03-11): failing tests for the index child and its closed answer
2. Task 1 GREEN `fa1ce5a` feat(03-11): index child builds one index per job and answers with words and numbers only
3. Task 2 `01582e6` feat(03-11): jail profile index, child list and memory need with marked start values
4. Fix `4728e3b` test(03-11): index profile in the container work list, connect gate and parser import gate

## Verification

- `pytest tests/test_index_worker.py`: 12 passed (alle 03-01-Fixtures PDF/DOCX/ODT, Kanarien-Teilstrings ab 6 Zeichen fehlen in hints.json, nur erlaubte Strings, erwartete Wörter aus CLASS_HINTS).
- `pytest test_jail_profiles, test_memory_guard, test_child, test_seccomp, test_jail, test_index_worker`: 314 passed, 24 skipped.
- ruff check und ruff format --check (Vollsatz) grün, pyright latest gesamt 0 Fehler, vulture grün.
- Voller Lauf `uv run pytest -q` mit Exit-Code in `ci/out/pytest-03-11.txt`: 2892 passed, 199 skipped, Exit 0 (erster Lauf nach Task 2: 2 rot in test_soffice_risks, behoben in 4728e3b); Kanarienwert 0 Treffer in der Ausgabe.
- Gegenprobe ohne das Muster der Umsetzung: die Vorschau für DOCX/ODT baut der rohe PDF-Schreiber des Fixture-Bauers aus Text, den `xml.etree` liest (nicht PyMuPDF, nicht office.py); erwartete Wörter aus CLASS_HINTS; Index zurückgelesen mit `store.load`, Antwort mit `json`.
- Mutationsprobe Tor: "03-14" im Profilkommentar entfernt, `test_the_index_start_values_are_marked_for_the_ladder` fällt; zurückgesetzt, grün.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Fehlende Funktion] `IndexWriter.part_code` in store.py**
- **Found during:** Task 1
- **Issue:** XML-Einheiten brauchen die Teilnummer der Kopfliste; nur `anchor_codes` vergab sie intern.
- **Fix:** öffentliche Methode `part_code(name)`, dieselbe Nummer wie die Anker. store.py stand nicht in files_modified.
- **Commit:** `fa1ce5a`

**2. [Rule 1 - Test] OCR-Hinweiswörter gehören dem OCR-Kind**
- **Found during:** Task 1
- **Issue:** `image_text_ocr`/`ocr_low_resolution` (Fälle in PIXEL_ONLY) entstehen erst im OCR-Kind (03-12); das Index-Kind liefert für diese Fälle die Seite in ocrPages.
- **Fix:** Test prüft für PIXEL_ONLY-PDF-Fälle eine nicht leere ocrPages-Liste statt des Wortes (DOCX/ODT-Vorschau des Tests ist reiner Text, daher dort ohne ocrPages-Erwartung).
- **Commit:** `fa1ce5a`

**3. [Rule 3 - Blockierend] Jail-Test CONNECT_REFUSED**
- `tests/test_jail.py` verlangt, dass die Mengen jedes Profil abdecken; index ergänzt (nicht in files_modified). Commit `01582e6`.

**4. [Rule 3 - Blockierend] Profil-Arbeitsliste des Container-Tors**
- **Found during:** voller pytest nach Task 2 (2 rot in test_soffice_risks: die Arbeitsliste muss jedes Profil außer soffice nennen, CONNECT_REFUSED jedes Profil).
- **Fix:** `profile_works` führt im Container das Index-Kind auf dem Test-PDF aus (`module index <pdf> pdf - <out>`), `CHILD_MODULES` und `CONNECT_REFUSED` im Container-Test um index ergänzt. Im Container nicht gelaufen (kein Docker in diesem Plan), erster Lauf mit 03-14.
- **Commit:** `4728e3b`

**5. [Rule 2 - T-02-49] Importtor des Runners kennt die Index-Parser**
- `test_runner._CHILD_MODULES` um workers.index, index.pdf, index.pdf_meta, index.office, index.office_display ergänzt: der Server-Prozess importiert keinen von ihnen. profiles.py importiert nur index.store (ohne Parser, nur Standardbibliothek, model, normalize). Commit `4728e3b`.

## Known Limits

- Startwerte ungemessen (300 s, 2 GiB, 768 MiB); Speicher-Hinweis aus 03-06 (ein Anchor-Objekt je Zeichen, rund eine Million Objekte bei 300 Seiten) ist Grund für 2 GiB, Beleg erst mit der Leiter in 03-14, Festsetzung 03-17.
- Kein Container-Lauf in diesem Plan (kein Docker); deny_connect und Landlock des Profils index sind nur über den Recorder belegt.
- `MAX_HINTS` kürzt nach der Aggregation in Auftretensreihenfolge.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche über T-03-26 bis T-03-28 hinaus.

## Self-Check: PASSED

- FOUND: workers/index.py, test_index_worker.py, 03-11-SUMMARY.md
- FOUND: 6c6d348, fa1ce5a, 01582e6, 4728e3b
- Keine Löschungen gegenüber 21e9cb0; kein Push, kein Docker
