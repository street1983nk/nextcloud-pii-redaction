---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
fixed_at: 2026-12-27T05:02:25Z
review_path: .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-45-REVIEW.md
iteration: 1
findings_in_scope: 5
fixed: 5
skipped: 0
status: all_fixed
---

# Phase 4: Code Review Fix Report

**Fixed at:** 2026-12-27T05:02:25Z
**Source review:** `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-45-REVIEW.md`
**Iteration:** 1

**Summary:**
- Findings in scope: 5
- Fixed: 5
- Skipped: 0

Alle fünf Befunde stimmen, jeder ist nachgestellt. Tests zuerst: 92bb39f (Python), 8a4fef7 (PHP). Nach IN-03 steht die volle PHP-Suite noch aus, siehe `04-45-SUMMARY.md`, "Offen in Docker".

## Fixed Issues

### WR-01: Ein Handshake ohne Ende blockiert jede weitere Frage bis zum Neustart

**Files modified:** `backend/src/pii_redaction_backend/companion.py`, `backend/tests/test_companion.py`, `backend/tests/test_runner.py`, `backend/tests/drip_server.py`
**Commit:** 3208902
**Applied fix:** `HANDSHAKE_SECONDS` (90) gilt für die ganze Antwort und sitzt in `_ask()`, also in der einen Aufgabe, an der alle hängen. Zeitüberschreitung zählt wie "nicht erreichbar". 90 Sekunden sind mehr als ein Leseschritt samt Verbindungsaufbau (60 und 10), ein Test hält das fest. Tests: echter Server auf der eigenen Maschine, der tröpfelt, und der Runner mit dem echten `check_once`.

### WR-02: Dauerhafte Fehler des Rückwegs bleiben `unknown`, die Admin-Seite zeigt Grün

**Files modified:** `backend/src/pii_redaction_backend/companion.py`, `backend/src/pii_redaction_backend/runner/runner.py`, `backend/src/pii_redaction_backend/main.py`, `backend/src/pii_redaction_backend/api/status.py`, `backend/tests/test_companion.py`, `backend/tests/test_runner.py`, `backend/tests/test_main.py`
**Commit:** 3208902, 0eb7e1c
**Applied fix:** Eine Uhr für jeden Zweifel: Sie startet mit der ersten Antwort ohne ok, nur ein ok oder der Aufruf `/enabled` setzt sie zurück. Nach fünf Minuten gilt `missing`. Eine Ausnahme beim Fragen geht durch dasselbe Urteil. Der Runner läuft nach jeder Ausnahme weiter und braucht keinen Neustart, `ready` sagt, ob seine Aufgabe noch lebt.

### IN-01: Nach einem Ausfall von gut 30 Sekunden steht die Warteschlange bis zu fünf Minuten

**Files modified:** `backend/src/pii_redaction_backend/companion.py`, `backend/tests/test_companion.py`
**Commit:** 3208902
**Applied fix:** Ohne ok fragt der Container alle 15 Sekunden, nach einem klaren Nein (403, 404) alle 60 Sekunden. Höchstens 240 oder 60 Fragen in der Stunde. Der Abruf der Warteschlange, sonst alle 10 Sekunden, ruht solange.

### IN-02: Der Abruf der Quelle hat keine Gesamtgrenze, so ein Auftrag läuft nie ab

**Files modified:** `backend/src/pii_redaction_backend/nc.py`, `backend/tests/test_nc.py`
**Commit:** bd119e1
**Applied fix:** 120 Sekunden plus eine Sekunde je 64 KiB, die angekommen sind. Die größte Datei (256 MiB) darf damit 70 Minuten dauern, ein Tröpfeln endet nach zwei. Dasselbe Muster hatten die Antworten der Warteschlange (`claim`, `claim-purge`, `progress`, `ack`), sie sind jetzt auf 90 Sekunden begrenzt. Die Ablage der Kopie war nicht betroffen: Der Client von Nextcloud nimmt immer curl, dessen Zeitgrenze für die ganze Antwort gilt, am Server auf 34 gemessen. Eine eigene Grenze dort (28ac8e0) ist mit f4bac17 zurückgenommen.

### IN-03: Eine sehr späte Rückmeldung kann eine neue Ausgabe desselben Auftrags treffen

**Files modified:** `php/lib/Db/JobMapper.php`, `php/lib/Service/JobService.php`, `php/lib/Controller/QueueController.php`, `php/tests/Unit/QueueControllerTest.php`
**Commit:** 5632700, e621c51
**Applied fix:** `updateFrom()` prüft für alles, was der Container meldet, das Token im selben WHERE: `review`, `confirm`, `verified`, `failed` und `progress`. Eine verspätete Meldung bekommt 409. Was die PHP-App selbst über die Datei feststellt (geändert, nicht lesbar, Download gesperrt), gilt für jede Ausgabe und bleibt ohne Token. Nach einer Sperre der Datenbank kennt der wiederholte Schritt sein Token noch.

---

_Fixed: 2026-12-27T05:02:25Z_
_Fixer: Claude (gsd-executor, Plan 04-45)_
_Iteration: 1_
