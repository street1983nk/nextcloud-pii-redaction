---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 31
subsystem: runner, sandbox, review-ui, l10n
tags: [gap-closure, L-02-09, fail-closed, jail, trilingual]
requires: [02-29, 02-30]
provides: [reason protection_broken, card protection_broken DE/EN/FR]
affects: [Reason-Liste PHP/Python, ReviewPlaceholder failure(), acht Kataloge, AR-02-09-Messung]
tech-stack:
  added: []
  patterns: [eine Entscheidungsstelle _layer_failed für Exit 71]
key-files:
  created: []
  modified:
    - php/lib/Model/Reason.php
    - backend/src/pii_redaction_backend/model.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/src/pii_redaction_backend/sandbox/probe.py
    - ci/playwright/helpers.ts
    - php/src/ReviewPlaceholder.vue
    - php/l10n/{de,de_DE,en,fr}.{json,js}
    - php/tests/Unit/ModelTest.php
    - backend/tests/test_model.py
    - backend/tests/test_php_schema.py
    - backend/tests/test_runner.py
    - backend/tests/test_container_ar_risks.py
    - backend/tests/test_trilingual.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
decisions:
  - "protection_broken ist kein isPrecheckRefusal: Fehler des Hosts, kein Urteil über die Datei, Benachrichtigung bleibt job_failed"
  - "Exit 71 wird vor jeder anderen Abbildung geprüft, ein Exit 71 von soffice wird nie render_timeout"
  - "Owner-Freigabe Gruppe 9 am 2026-12-12: Freigeben (Empfohlen), Wortlaut unverändert"
requirements: [SAFE-01, JOB-05]
completed: 2026-12-13
---

# Phase 2 Plan 31: Grund protection_broken für Exit 71 (L-02-09) Summary

Ein Kind, das mit Exit 71 endet (angebotene Schutzschicht nicht ladbar), beendet den Auftrag jetzt als failed/protection_broken statt render_failed. Der Nutzer sieht eine eigene Karte mit Verweis auf die Administration in DE, EN und FR. Die gemessene Kette aus Lauf 46288391893 gilt sonst unverändert.

## Tasks

| Task | Name | Commit |
|---|---|---|
| 1 | Grund protection_broken in die geschlossenen Listen, Textentwurf | 96641f5 |
| 2 | Owner gibt den Text frei (Checkpoint, "Freigeben (Empfohlen)" am 2026-12-12) | 914b583 |
| 3 | Exit 71 auf den neuen Grund abbilden, Karte und Tests | 3079999 |

## Was gebaut ist

- Reason.php und model.py: `protection_broken` als letzter Eintrag. Nicht in `isPrecheckRefusal()`, die Begründung steht im Docblock. Die Spiegellisten (test_php_schema, test_model, helpers.ts, ModelTest.php in der Fehlerliste) sind nachgezogen.
- runner.py: `_layer_failed(exc)` ist die einzige Entscheidungsstelle. Sie wird an vier Stellen benutzt: `_child_failure_reason` (gibt PROTECTION_BROKEN vor der soffice-Zeitabbildung zurück), `_note_jail`, der except-Block des Renderschritts der Analyse und der Platzhalter-Weg. `mark_jail_failed` wird weiter genau einmal aufgerufen; Logzeilen, ihre Schlüssel und fail closed bleiben gleich.
- probe.py: Der Modulkopf nennt protection_broken. Die Logzeile nennt weiter nur das Wort.
- ReviewPlaceholder.vue: `case 'protection_broken'` steht direkt nach render_timeout, mit den freigegebenen Quelltexten. Beide Schlüssel stehen in allen acht Katalogen, de und de_DE wortgleich.
- 02-TEXTS.md: Gruppe 9 mit Freigabezeile und eigenem Freigabe-Abschnitt.

## Tests

- test_runner, vier Wege mit je protection_broken und marks == 1: Prüfkind (precheck, sanitize), soffice, Renderschritt (PDF und DOCX), Platzhalterkind.
- test_runner, zwei Positivkontrollen: Exit 70 desselben Kindes bleibt damaged beziehungsweise render_failed, marks == 0; Exit 71 von soffice mit cpu_s 125.2 wird protection_broken und nicht render_timeout.
- test_the_child_failure_words: Exit 71 ergibt in allen vier Kindarten PROTECTION_BROKEN.
- Gegenprobe gegen die alte runner.py: 8 der neuen Tests fallen durch, die 4 Positivkontrollen bleiben grün.
- test_container_ar_risks AR-02-09: die Zusicherung ist jetzt ("failed", "protection_broken"). Die sechs übrigen Zusicherungen und die Positivkontrolle sind unverändert. Der Messschlüssel `ar_02_09_exit_71` bleibt und bekommt das Feld `expected_reason: "protection_broken"`.
- test_trilingual: Tor `test_the_protection_broken_card_is_in_every_language`. Es prüft die Position direkt nach render_timeout, beide Zeilen in vier Sprachcodes in .json und .js und de == de_DE. Es verbietet die Wörter seccomp, landlock, jail, 71, exit, kernel und host im Nutzertext (T-02-74). Dazu ein Selbsttest.

## Verify (lokal)

- pytest (runner, trilingual, ar_risks_helpers, logs, log_calls): 220 passed, 6 skipped, Exit 0
- ruff check und format: Exit 0
- pyright runner+sandbox: 0 errors
- npm run build: Exit 0
- test_ui_assets und test_public_texts: 37 passed
- test_model, test_php_schema, test_playwright_contract, test_container_ar_risks, test_jail: 107 passed, 16 skipped
- vulture: Exit 0

## Deviations from Plan

- Der Renderschritt-Test läuft für PDF und DOCX (parametrisiert), damit der except-Block auch ohne vorherige Prüfkinder belegt ist.
- Zusätzliches Messfeld `expected_reason` im Datensatz `ar_02_09_exit_71`. So unterscheidet sich ein Lauf nach 02-31 lesbar von älteren Läufen, die render_failed maßen.
- Sonst wie geplant.

## CI-Zusicherung (nach dem Push, 13.12.)

- Push mit Owner-Freigabe 13.12.: origin/phase-02 = 1822a2b. Alle fünf Workflows auf diesem Stand grün:
  Sandbox and network proof 49063311005, PHP gates 49063311036, Python gates 49063311018,
  Security scans 49063311033, Deploy through HaRP 49063310992.
- AR-MEASURE `ar_02_09_exit_71`, auf amd64 und arm64 wortgleich gemessen (measurements.json beider
  Artefakte von Lauf 49063311005): exit 71, status failed, result failed, reason protection_broken,
  expected_reason protection_broken, marks 1, log 1, server_jail ok.
- PHPUnit (php.yml, Lauf 49063311036): OK (350 tests, 3091 assertions), ModelTest mit
  protection_broken in der Fehlerliste enthalten.

## Offen

Keine.

## Known Stubs

Keine.

## Self-Check

- Commits 96641f5, 914b583 und 3079999 sind vorhanden.
- Alle genannten Dateien sind geändert und eingecheckt.
