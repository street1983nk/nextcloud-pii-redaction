---
phase: 03-positionsindex-und-dokumentmodell
plan: 08
subsystem: php-app
tags: [php, hints, migration, ack, closed-lists, DOC-03, DOC-04]
requires:
  - phase: 03-02
    provides: index/model.py (HintType mit 26 Wörtern, MAX_HINTS 200, RECT_SCALE 10000, MAX_HINT_COUNT 10000000, Hint.to_answer())
provides:
  - "php/lib/Model/HintType.php: geschlossene Liste im Gleichstand mit index/model.py"
  - "Stage indexing, reading_images; Reason index_failed in Python, PHP und ci/playwright/helpers.ts"
  - "Migration Version000300Date20261216000000: Tabelle pii_job_hints (id, job_id, hint_type, page, x0, y0, x1, y1, hits, created_at), Index job_id"
  - "JobHint (fromChecked, toAnswer), JobHintMapper (insertForJob ersetzt, findForJob, countForJob, latestCreatedAt)"
  - "JobEventMapper::ACTION_HINTS_ACKNOWLEDGED, lastActionAt(jobId, action)"
  - "QueueController::ack(hints) mit Prüfung in ackReview, MAX_HINTS"
  - "JobService::recordHints(Job, array), JobService::hintsAcknowledged(Job)"
affects: [03-10, 03-13, 03-15, 03-17]
tech-stack:
  added: []
  patterns:
    - "Hinweise reisen im ack(review), untypisiert angenommen (mixed) wie die Bereinigungsflaggen aus 02-15, geprüft als Ganzes vor jedem Zustandswechsel"
    - "Schema-Tor liest alle Migrationen unter php/lib/Migration, nicht nur die erste"
    - "Löschen von Hinweisen nur in ForJob-Methoden von JobHintMapper (Tor wie für Ereignisse)"
key-files:
  created:
    - php/lib/Model/HintType.php
    - php/lib/Migration/Version000300Date20261216000000.php
    - php/lib/Db/JobHint.php
    - php/lib/Db/JobHintMapper.php
  modified:
    - backend/src/pii_redaction_backend/model.py
    - backend/tests/test_model.py
    - backend/tests/test_php_schema.py
    - backend/tests/test_php_gates.py
    - php/lib/Model/Stage.php
    - php/lib/Model/Reason.php
    - php/lib/Db/JobEventMapper.php
    - php/lib/Controller/QueueController.php
    - php/lib/Service/JobService.php
    - php/tests/Unit/ModelTest.php
    - php/tests/Unit/QueueControllerTest.php
    - php/tests/Unit/JobServiceTest.php
    - php/tests/Unit/JobServiceFactory.php
    - ci/playwright/helpers.ts
key-decisions:
  - "hintsAcknowledged prüft wie im Plan 'nicht vor' (Haken-Zeit >= created_at der aktuellen Liste), nicht strikt 'nach': der Plan legt 'nicht vor' fest, und 03-10 schreibt den Haken nur einmal; mit strikt 'nach' bliebe ein Haken in derselben Sekunde wie das ack für immer ungültig. Ein Gleichstand mit einem alten Haken bräuchte Verlassen von review, neuen Claim, Analyse und ack in derselben Sekunde (review und analyzing schließen sich aus)"
  - "hintsAcknowledged ist true, wenn der Auftrag keine Hinweise hat (nichts zur Kenntnis zu nehmen); 03-10 fragt ohnehin countForJob > 0 vorher"
  - "Ein leerer Hinweis-Array löscht die alte Liste (insertForJob ersetzt immer, auch durch nichts)"
  - "JobHint::fromChecked prüft das HintType-Wort ein zweites Mal, vor der Transaktion: ein fremdes Wort wirft, bevor die alte Liste gelöscht wird"
  - "Kein Versionssprung in info.xml: die neue Migration läuft auf frischen Installationen (CI) sofort; für Installationen aus Phase 1/2 braucht es den Versionssprung im Release-Plan"
requirements-completed: []
duration: ca. 75 min
completed: 2026-12-16
---

# Phase 3 Plan 08: PHP-Datenweg der Hinweise Summary

**Die PHP-App nimmt im ack(review) eine Pflicht-Hinweisliste an, lässt nur HintType-Wörter und ganze Zahlen in Bereichen durch (sonst 400 ohne Zustandswechsel), speichert sie in der klartextfreien Tabelle pii_job_hints als vollständigen Ersatz der alten Liste, und hintsAcknowledged lässt nur einen Haken gelten, der nicht vor der aktuellen Liste liegt; HintType, die neuen Stufen und index_failed stehen in Python und PHP im Gleichstand.**

## Performance

- **Duration:** ca. 75 min
- **Completed:** 2026-12-16
- **Tasks:** 3
- **Files:** 4 neu, 14 geändert

## Accomplishments

- HintType.php mit den 26 Wörtern in der Reihenfolge von index/model.py; test_php_schema.py vergleicht PHP gegen den Python-Import und beide gegen eine von Hand ausgeschriebene Liste (Gegenprobe unabhängig vom Erzeugungsweg); Selbsttest mit gestrichenem, umbenanntem und vertauschtem Wort.
- Stage `indexing`, `reading_images` (zwischen rendering und done), Reason `index_failed` (Fehler, benachrichtigt, nicht in isPrecheckRefusal) auf beiden Seiten.
- Neue Migration statt Änderung der alten; Schema-Tor liest jetzt alle Migrationen (vier Tabellen), Selbsttest mit einer klartextverdächtigen Spalte in einer zweiten Migration; hint_type-Länge 32 gegen alle HintType-Wörter.
- ackReview: Liste, höchstens 200, genau die Schlüssel type/page/rect/count, HintType::tryFrom, page 1 bis pagesTotal, rect vier ganze Zahlen 0 bis 10000 mit x0 <= x1, y0 <= y1 nur mit page, count 1 bis 10000000; fehlendes Feld ist 400. recordHints direkt nach recordAckFlags, vor toReview.
- Tests: 20 Ablehnungsfälle (Datenprovider), drei gültige Hinweise landen in der Form des ack im Mapper, Grenzwerte, leere Liste, genau 200; JobServiceTest für Ersatz, Löschen nur des eigenen Auftrags, Mapper-Ablehnung ohne Datenverlust, Haken vor neuer Liste zählt nicht, Haken in derselben Sekunde zählt, lastActionAt.

## Task Commits

1. **Task 1: Geschlossene Listen im Gleichstand und Schemaregeln** - `200739b` (feat)
2. **Task 2: Tabelle pii_job_hints, Entity, Mapper, Ereigniswort** - `b4293dc` (feat)
3. **Task 3: ackReview prüft und speichert die Hinweise** - `7981481` (feat)

## Verification

Lokal (echte Exit-Codes):
- `pytest tests/test_model.py tests/test_php_schema.py tests/test_php_gates.py tests/test_playwright_contract.py tests/test_lockstep_versions.py tests/test_trilingual.py`: 170 passed, Exit 0
- Voller Backend-pytest (Ausgabe in Datei, Exit-Code getrennt): 2716 passed, 193 skipped (Container-, Docker- und Jail-Tests ohne Linux-Umgebung), Exit 0, 210 s
- ruff check, ruff format --check, pyright (latest, basic): 0 Fehler; vulture: Exit 0
- Akzeptanz-greps: `case ` in HintType.php = 26; INDEXING/READING_IMAGES/INDEX_FAILED in model.py = 3; `pii_job_hints` in der Migration vorhanden; `hints_acknowledged` und genau ein `function lastActionAt` in JobEventMapper; genau ein `function latestCreatedAt` in JobHintMapper; `MAX_HINTS` in QueueController 4-mal; `HintType::tryFrom` in QueueController 1-mal.

## CI-Grenze (ehrlich)

Auf dem Entwicklungsrechner gibt es kein PHP und kein Docker. Folgendes ist NICHT lokal belegt und wird erst in php.yml nach dem Push belegt (Plan 03-17):
- `php -l` aller neuen und geänderten PHP-Dateien (Syntax nur durch Lesen geprüft)
- phpunit: ModelTest, QueueControllerTest (20 Ablehnungen, 5 gültige Fälle), JobServiceTest (7 neue Fälle)
- Ausführung der Migration auf SQLite/MariaDB/PostgreSQL, insbesondere SMALLINT für x0..y1 und `func()->max()` in latestCreatedAt und lastActionAt
- Verhalten des Nextcloud-Parameterbinders für `mixed $hints` mit JSON-Body (Muster wie die Flaggen aus 02-15, dort in CI belegt)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] ci/playwright/helpers.ts um die neuen Wörter ergänzt**
- **Found during:** Task 1
- **Issue:** test_playwright_contract.py hält STAGES und REASONS in helpers.ts gleich mit Stage.php und Reason.php; die neuen Wörter hätten das Tor rot gemacht.
- **Fix:** `indexing`, `reading_images` und `index_failed` in derselben Reihenfolge eingetragen (nur Prüflisten, keine neuen Zustände im Spec).
- **Commit:** 200739b

**2. [Rule 3 - Blocking] Löschtor in test_php_gates.py auf Hinweise erweitert**
- **Found during:** Task 2
- **Issue:** test_job_events_live_as_long_as_the_job schlug auf `delete(self::TABLE_NAME)` in JobHintMapper an (Regex galt jedem Mapper).
- **Fix:** JobHintMapper wird wie JobEventMapper behandelt (Löschen nur in ForJob-Methoden), Löschen von pii_job_hints außerhalb wird gemeldet; eigener Selbsttest mit Aufräummethode und vier fremden Löschwegen.
- **Commit:** b4293dc

**3. [Reihenfolge] Vier Tabellen erst in Task 2**
- Task 1 stellte die Schemaregel auf alle Migrationen um, die vierte Tabelle (und die hint_type-Längenregel) kam mit der Migration in Task 2, damit jeder Commit grün ist.

**4. [Ergänzung] Bestehende review-ack-Tests übergeben `hints: []`**
- Das Feld ist Pflicht; ohne Anpassung wären die Flaggen-Tests nur noch zufällig 400 gewesen (wertlos) bzw. rot.

## Hinweise für Folgepläne

- **03-13:** Bis das Backend `hints` im review-ack schickt, antwortet die PHP-App auf jedes review-ack mit 400. Kein Push vor 03-13/03-17 (Gleichstand, test_lockstep_versions).
- **03-10:** hints/seen soll "einmal schreiben" nicht über hasAction entscheiden, sondern über `hintsAcknowledged`: sonst blockiert ein Haken aus einer früheren Analyse den neuen Haken und die Sperre in placeholder() lässt sich nie lösen. Tests mit gemockter Uhr: Haken in derselben Sekunde wie recordHints zählt.
- **Release:** info.xml-Version anheben, sonst läuft die Migration auf Installationen aus Phase 1/2 nicht.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Threat-Registers (T-03-17, T-03-18 umgesetzt: Wortliste, ganze Zahlen, Deckel, exakte Schlüssel, 400 ohne Zustandswechsel, Spaltennamen- und Längenregel).

## Self-Check: PASSED

- Dateien vorhanden: HintType.php, Version000300Date20261216000000.php, JobHint.php, JobHintMapper.php
- Commits vorhanden: 200739b, b4293dc, 7981481
