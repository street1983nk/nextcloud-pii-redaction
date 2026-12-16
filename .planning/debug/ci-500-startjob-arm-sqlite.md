---
status: diagnosed
trigger: "Lauf 43667132427: deploy-harp stable35 ubuntu-24.04-arm sqlite rot. 1/251 Playwright-Tests: [en-w375-dark] fileaction.spec.ts:323 Platzhalter-Kopien; helpers.ts:487 jobInReview: startJob HTTP 500 statt [200,201]."
created: 2026-11-15T00:00:00Z
updated: 2026-11-15T00:00:00Z
---

## Current Focus

hypothesis: BESTÄTIGT und BEHOBEN (Option A, Owner-Entscheid 15.11.). Commits 8dd8d64 (Retry) und 3ceaed8 ('at'-Log), beide nur lokal.
test: abgeschlossen (Logbeleg + Trace + Quellcode stable35); lokale Gates grün, phpunit erst in CI (kein php lokal)
expecting: Nächster CI-Lauf: arm-sqlite-Bein grün; falls Sperre wieder auftritt, steht die Warnzeile "transaction hit a database lock" mit attempt im Log. TypeError-Stelle wird über 'at' sichtbar.
next_action: Hauptsitzung stellt die Push-Frage an den Owner; nach dem nächsten CI-Lauf TypeError-Stelle aus 'at' ablesen und gezielt fixen.

## Symptoms

expected: startJob (POST /index.php/apps/pii_redaction/api/v1/jobs) liefert 200/201; Test grün.
actual: HTTP 500 bei jobInReview (helpers.ts:487) im Test [en-w375-dark] fileaction.spec.ts:323 "Platzhalter-Kopien in der Liste...". 250/251 grün, 49 skipped. Nur arm-sqlite-Bein (Job 132668900234).
errors: "SQLSTATE[HY000]: General error: 5 database is locked" (Doctrine LockWaitTimeoutException)
reproduction: CI-Lauf 43667132427, einziges 500 im ganzen Lauf, 02:32:13 UTC.
started: Push 7 (ee99de1). Frühere Sperren (Läufe 43590559351, 43600377522) trafen den Login (Kern-Code); diesmal eigener App-Code.

## Eliminated

- hypothesis: ExApp-/Backend-Fehler (Handshake, Output) als Ursache des 500
  evidence: Stacktrace zeigt JobMapper::enqueue INSERT; exapp/queue-Endpunkte antworteten in derselben Sekunde mit 200.
  timestamp: 2026-11-15
- hypothesis: Platzhalter-Kollision / NFC-Namenslogik
  evidence: Fehler trat VOR jeder Kopie auf, beim Anlegen des Prüf-Jobs; Namenslogik nie erreicht.
  timestamp: 2026-11-15
- hypothesis: Wiederkehr der LOGIN-Sperre (PublicKeyTokenMapper::invalidate)
  evidence: Kein Login-500 im Lauf; Sperre diesmal in OCA\PiiRedaction\Db\JobMapper::enqueue (eigener Code).
  timestamp: 2026-11-15
- hypothesis: busy_timeout hätte geholfen
  evidence: stable35 setzt kein busy_timeout (SQLiteSessionInit nur case_sensitive_like, journal_mode=WAL, foreign_keys); zudem Read->Write-Upgrade in deferred Transaktion: SQLite gibt dort sofort SQLITE_BUSY zurück, busy-Handler wird nicht gefragt. 500 kam nach 387 ms.
  timestamp: 2026-11-15

## Evidence

- timestamp: 02:32:13+00:00 (nextcloud.log, reqId sBHbZkbdTfB3sbJ419if)
  checked: nextcloud.log des Artefakts deploy-harp-logs-stable35-ubuntu-24.04-arm-sqlite
  found: user alice, POST /index.php/apps/pii_redaction/api/v1/jobs, "An exception occurred while executing a query: SQLSTATE[HY000]: General error: 5 database is locked". Kette OC\DB\Exceptions\DbalException <- Doctrine LockWaitTimeoutException <- PDOException, Trace JobController::create -> JobService::start (Z.102) -> JobMapper::enqueue (Z.86) -> QBMapper::insert -> executeStatement.
  implication: Die Sperre trifft den INSERT des neuen Jobs, innerhalb der expliziten Transaktion von JobService::start (beginTransaction Z.98, davor SELECT findOpenFor Z.100).
- timestamp: 02:32:13 (php-server.log Z.35014)
  checked: php-server.log
  found: Einziges [500] im ganzen Lauf: POST /index.php/apps/pii_redaction/api/v1/jobs. In derselben Sekunde: POST queue/claim [200], POST queue/39/ack [200], GET jobs/39 [200]; cron.php loggt 02:32:13 "publishing failed" (PublishJob lief).
  implication: Drei parallele Schreiber auf derselben SQLite-Datei: Test-Request, Backend-Queue (claim/ack = UPDATEs), cron (PublishJob/toFailed = UPDATEs).
- timestamp: 02:32:13.556Z (Playwright trace 16-trace.network)
  checked: trace.zip des roten Tests
  found: POST .../api/v1/jobs -> 500, Dauer 387 ms. Früherer Start im selben Test (5-trace.network, 02:31:56) -> 201.
  implication: Der rote Test ist exakt der gesperrte Request; kein 60s-Warten, d. h. kein busy-Handler aktiv bzw. nicht anwendbar.
- timestamp: 2026-11-15
  checked: nextcloud/server stable35 (raw): lib/private/DB/ConnectionFactory.php, lib/private/DB/SQLiteSessionInit.php
  found: sqlite.journal_mode Default 'WAL' (ConnectionFactory Z.208); SQLiteSessionInit führt nur PRAGMA case_sensitive_like, journal_mode, foreign_keys aus. Kein busy_timeout, kein PDO::ATTR_TIMEOUT.
  implication: busy_timeout=0. Und selbst mit busy_timeout: JobService::start öffnet eine deferred Transaktion, liest (findOpenFor) und schreibt dann (INSERT). In WAL liefert das Upgrade Lese->Schreib-Transaktion sofort SQLITE_BUSY, wenn ein anderer Schreiber seit dem Snapshot committet hat; der busy-Handler wird dabei konstruktionsbedingt nicht aufgerufen. Nur Wiederholung der GANZEN Transaktion hilft.
- timestamp: 2026-11-15
  checked: Häufigkeit
  found: 1 Sperre bei >110 Job-Starts auf dem langsamsten Bein (arm, 8 PHP-Worker, cron im Takt, Backend pollt). 6 andere Beine grün. Kein weiterer "database is locked" im Lauf.
  implication: Seltenes Timing-Fenster, aber systematisch reproduzierbare Mechanik; trifft echte SQLite-Selfhoster als 500 ohne Wiederholung.
- timestamp: 2026-11-15 (NEBENBEFUND)
  checked: Alle level-3-Zeilen der nextcloud.log
  found: 59x "PII Redaction: publishing failed" mit class=TypeError (PublishJob.php:56), jobIds 1-196 verstreut, über den ganzen Lauf (02:23-03:20). 0x "copy not placed", 0x "publish skipped", 0x "notification not sent". flow.sh wartete erfolgreich auf Status published; Platzhalter- und Notification-Tests grün. NotificationSender fängt selbst alle Throwables.
  implication: Ein TypeError fliegt in der Publish-Kette, bei etlichen (nicht allen) Jobs, offenbar NACH dem Platzieren der Kopie (Kopien existieren, flow.sh sah published). Genaue Stelle unbekannt, weil PublishJob bewusst nur die Klasse loggt (Datenschutz). Separater Fehler, nicht Ursache des roten Tests.

## Resolution

root_cause: >
  JobService::start (php/lib/Service/JobService.php:98-110) führt findOpenFor (SELECT) und
  enqueue (INSERT, JobMapper.php:86) in einer deferred SQLite-Transaktion aus. Um 02:32:13
  schrieben gleichzeitig cron (PublishJob) und das Backend (queue/claim, queue/39/ack) auf die
  SQLite-Datei. Beim Upgrade der Lese- auf eine Schreib-Transaktion gibt SQLite (WAL) sofort
  SQLITE_BUSY zurück (busy_timeout hilft dort nicht und ist in Nextcloud ohnehin nicht gesetzt).
  Doctrine wirft LockWaitTimeoutException, der Controller kennt sie nicht -> HTTP 500.
fix: >
  Owner-Entscheid 15.11.: Option A umgesetzt. Commit 8dd8d64 "fix(01-20): Job-Start überlebt
  die SQLite-Sperre durch Wiederholen der Transaktion": neue Klasse
  php/lib/Db/RetriedTransaction.php (ganze Transaktion bis zu 3 Anläufe, Rollback je Fehlversuch,
  Backoff 50/150 ms plus Jitter 0-50 ms; wiederholt nur bei Doctrine RetryableException in der
  Kette oder OCP\DB\Exception mit REASON_DEADLOCK/REASON_LOCK_WAIT_TIMEOUT, alles andere wirft
  unverändert); JobService::start nutzt sie, findOpenFor prüft je Anlauf neu, $created wird je
  Anlauf zurückgesetzt. Tests php/tests/Unit/RetriedTransactionTest.php (Erfolg im 2. Anlauf,
  endgültiger Fehlschlag nach 3 Anläufen wirft dieselbe Instanz, kein Retry bei
  Nicht-RetryableException, gewickelte OCP\DB\Exception mit Lock-Grund zählt). Log-Gate
  (backend/tests/test_php_gates.py) kennt Kontextschlüssel "attempt".
  Nebenbefund-Commit 3ceaed8 "fix(01-20): Fehlschlag beim Veröffentlichen nennt zusätzlich die
  Codestelle": PublishJob.php loggt zusätzlich 'at' => getFile().':'.getLine() (nur Code-Pfade);
  Gate kennt Schlüssel "at". NICHT gepusht; Push-Frage stellt die Hauptsitzung.
verification: >
  Lokal: ruff check, ruff format --check, pyright (latest, 0 Fehler), vulture, pytest
  505 passed / 3 skipped (inkl. der 45 PHP-Gate-Tests). PHP lokal nicht lauffähig (kein php
  auf dem Rechner): php -l und phpunit (inkl. RetriedTransactionTest) laufen erst in CI
  (php.yml). Endgültige Verifikation = nächster Deploy-through-HaRP-Lauf, besonders das
  arm-sqlite-Bein; die TypeError-Stelle zeigt sich dort über den neuen 'at'-Kontext.
files_changed:
  - php/lib/Db/RetriedTransaction.php (neu)
  - php/lib/Service/JobService.php
  - php/tests/Unit/RetriedTransactionTest.php (neu)
  - php/lib/BackgroundJob/PublishJob.php
  - backend/tests/test_php_gates.py

## Optionen für den Owner

- A (EMPFEHLUNG, Produkt-Fix): In JobService::start die gesamte Transaktion (findOpenFor +
  enqueue + events->record) bei Doctrine\DBAL\Exception\RetryableException (LockWaitTimeout-
  und Deadlock-Fälle) bis zu 3x wiederholen, mit kurzem Schlaf (z. B. 50/150 ms + Jitter).
  Idempotent: findOpenFor prüft je Versuch neu, Rollback ist im catch schon da. Hilft auch
  MariaDB-Deadlocks. Klein, genau an der belegten Stelle, nimmt echten Nutzern den 500.
  Perspektivisch gleicher Helfer für weitere Schreib-Transaktionen in Request-Pfaden (ack u. a.),
  aber erst bei Beleg.
- B: busy_timeout (dbdriveroptions/PRAGMA) setzen: Instanz-Konfiguration, nicht per App
  ausrollbar, und hilft beim belegten Read->Write-Upgrade NICHT (SQLite fragt den busy-Handler
  dort nicht). Höchstens als Doku-Hinweis für SQLite-Admins.
- C: Transaktion in start() auflösen (INSERT autocommit): verliert die Atomik von Job + Event
  und bleibt bei busy_timeout=0 sperranfällig. Nicht besser.
- D: Nichts tun (Einzelfall, Lauf wiederholen): 1x in 251 Tests nur auf dem langsamsten Bein,
  aber dritter Sperren-Vorfall insgesamt und trifft echte SQLite-Nutzer als harter 500.
  Widerspricht "Bestes Ergebnis für User".
- NEBENBEFUND-Empfehlung: PublishJob.php:56 (und failQuietly) zusätzlich Code-Position loggen
  ($e->getFile() . ':' . $e->getLine(), nur Code-Pfade, keine Nutzerdaten), damit der nächste
  Lauf die TypeError-Stelle zeigt. Danach gezielt fixen.

## Hinweis CI-Anmerkungen

"Keine sqlite-lock-Anmerkungen" heißt nur: der (mit ee99de1 entfernte) Login-Neuversuch hat
keine Anmerkung geschrieben. Einen allgemeinen Log-Scan auf "database is locked" gibt es in CI
nicht; der Treffer in nextcloud.log blieb deshalb ohne Annotation. Optional: kleiner Scan-Schritt,
der Treffer als ::notice meldet (nur Sichtbarkeit, kein Gate).
