---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 40
subsystem: php-app
status: checkpoint
status_detail: "Task 1 fertig: Ursache belegt, zwei Fälle rot (edb0b63). Wartet auf den Owner-Entscheid in Task 2. Task 3 offen. Nicht pushen, bevor die Abhilfe grün ist."
tags: [benachrichtigungen, wettlauf, JOB-02, T-04-114, T-04-115, T-04-117]
requires: []
provides:
  - belegte Ursache der zwei Benachrichtigungen zu Auftrag 147 (Lauf 51801034504)
  - PHPUnit-Fälle für Folge und Verschränkung, ohne Zufall
affects:
  - 04-39 (ein roter Zwischenstand dieses Plans darf nicht mitgepusht werden)
key-files:
  created:
    - php/tests/Unit/NotificationSenderTest.php
  modified:
    - php/tests/Unit/JobServiceTest.php
    - php/tests/Unit/JobServiceFactory.php
plan_head_before: 1b36cc70d04c8ce3aab1cd66610dd470c13f397c
---

# Phase 4 Plan 40: Zwei Benachrichtigungen zu einem Auftrag, Stand am Checkpoint

Der Fehlschlag ist ein Produktfehler: Zwei Serverprozesse ersetzen die Benachrichtigung desselben Auftrags gleichzeitig, und die ältere Meldung kommt zuletzt an.

## Was ein Nutzer merkt

Wer eine Datei genau dann ändert, wenn ihre Prüfung fertig wird, bekommt zwei Meldungen zu demselben Auftrag: "An analysis was stopped" und darüber "A review is ready". Die obere ist falsch, der Auftrag ist beendet. Beide bleiben stehen, bis er die Prüfseite öffnet oder sie selbst wegklickt. Am Dokument, an der Kopie und an den Rechten ändert sich nichts.

## Task 1: Ursache

### Zeitfolge für Auftrag 147

Quellen im Scratchpad, nichts davon im Repo: `art-harp/logs/php-server.log`, `art-harp/logs/exapp.log`, `art-harp/logs/nextcloud.log`, `log-51801034504/failed.log` und die aus dem Trace gezogene Liste `w/trace_times.txt`. Alle Zeiten 25.12.2026, UTC.

| Zeit | Ereignis | Beleg |
|---|---|---|
| 15:16:45.232 bis .591 | Der Test fragt den Stand ab und liest `review` | `trace_times.txt:44`, Antwort in `20-trace.network`; `php-server.log:196050` |
| während dieser Abfrage | Prozess 3766 nimmt das Ergebnis des Backends an (`queue/147/ack`) | `php-server.log:196045` |
| 15:16:45.598 bis .642 | Prozess 3767 schreibt die geänderte Datei (WebDAV PUT, 204) und beendet den Auftrag als `stale` | `trace_times.txt:45`; `php-server.log:196052` und `196053` |
| nach dem PUT | Erst jetzt endet die Anfrage in Prozess 3766 (200) | `php-server.log:196056` |
| 15:16:45.675 | Das Backend meldet das Ende der Aufgabe | `exapp.log:1268` |
| 15:16:45.645 bis .952 | Der Auftrag steht auf `stale` mit `original_changed` | `trace_times.txt:46`, Antwort in `21-trace.network` |
| 15:16:46.747 | Das Backend holt die Löschaufgabe für 147 ab, die Datenbank blieb also bei `stale` | `exapp.log:1269` |
| 15:16:55.047 | Die Abfrage der Benachrichtigungen liefert 217 (job_stale) und 218 (review_ready), beide mit 15:16:45 | `failed.log:684`, `30-trace.network` |

Der Test sah `review`, also war der Status schon geschrieben, während die Anfrage in 3766 noch lief. Ihre Meldung kam erst danach.

### Codepfade

- `JobService::finish()` schreibt erst den Status, dann das Protokoll, dann ruft es `NotificationSender::notify()` auf (`JobService.php:534` ff.).
- `notify()` löscht mit `dismiss()` und schreibt danach neu (`NotificationSender.php:39` ff.). Zwischen beiden Schritten gibt es weder Sperre noch Transaktion.
- Folge im Lauf: 3766 löscht (nichts da), 3767 löscht (nichts da) und schreibt 217, 3766 schreibt 218. 217 blieb stehen, also lag das Löschen von 3766 vor 217; 218 blieb stehen, also lag es nach dem Löschen von 3767.
- Die Benachrichtigungen-App (stable34) öffnet eine Transaktion nur innerhalb von `delete()`, und nur, wenn es etwas zu löschen gibt (`Handler.php:61` bis `111`). `notify` und `markProcessed` umschließt sie nicht gemeinsam. `defer` und `flush` halten nur Push-Nachrichten zurück, keine Einträge; unsere App ruft beides nicht auf.

Diese Wege erreichen `finish()` mit einem Betreff und können in verschiedenen Prozessen gleichzeitig laufen:

| Weg | Betreff |
|---|---|
| `QueueController::ackReview` und `ackFailed` (Backend) | review_ready, job_stale, job_failed |
| `FileLifecycleListener` (Schreiben der Datei) | job_stale |
| `GatewayController::file` (Backend holt die Datei) | job_stale, job_failed |
| `PublishService` und `PublishJob` (cron) | copy_created, job_stale, job_failed |
| `JobService::recheckJob` (Nutzer sieht den Auftrag an) | job_stale |
| `JobService::catchUpGiveUp` (Nutzer sieht den Auftrag an) | job_failed, ohne `finish()` |

Dazu löschen `toCancelled` (Datei gelöscht) und `ReviewController` (Seite geöffnet) Meldungen. Auch danach kann eine verspätete Meldung noch ankommen.

### Hypothesen

| Hypothese | Urteil | Beleg |
|---|---|---|
| H1: zwei Prozesse ersetzen ohne gegenseitigen Ausschluss | bestätigt | Prozesse 3766 und 3767 überlappen; zwei Einträge 217 und 218; keine Sperre im Code |
| H2: eine ältere Meldung kommt nach der neueren | bestätigt für die Meldung | 218 gehört zu `review`, der Auftrag war `stale`. Die Reihenfolge der Status in der Datenbank war im Lauf richtig |
| H3: der Test liest zu früh | widerlegt | Die Abfrage lief gut neun Sekunden nach dem Doppel, und kein Schritt räumt es später auf |
| Zusätzlich: `dismiss` scheiterte still | widerlegt | 0 Treffer für "notification not removed", "notification not sent" und "database is locked" in `nextcloud.log`; Positivkontrolle: 53 Zeilen der App im selben Protokoll, Warnungen inbegriffen |

### Zweiter Befund: auch der Status kann zurückfallen

Nicht aus dem Lauf, sondern aus dem Code und dem roten Fall "Folge" gegen die echte Testdatenbank (SQLite): Jeder Übergang prüft den Stand im Speicher (`expect`, `expectOpen`), und `JobMapper::update` schreibt ohne Bedingung auf den Status. Ändert sich die Datei zwischen der Prüfung in `ackReview` und dem Schreiben in `toReview`, setzt `toReview` den beendeten Auftrag wieder auf `review` und nimmt ihm die Löschaufgabe. Öffnet der Nutzer die Seite, fällt der Auftrag über `recheckJob` wieder auf `stale`. Öffnet er sie nicht, bleibt er offen, und die Arbeitsdateien im Container werden nicht gelöscht.

### Tests

| Fall | Datei | Erwartung heute |
|---|---|---|
| Folge: spätes `toReview` nach `toStale` | `JobServiceTest::testALateReviewDoesNotReviveAJobThatWentStale` | rot |
| Verschränkung wie im Lauf | `NotificationSenderTest::testAWriteBetweenDismissAndNotifyLeavesOneNotificationOfTheEndState` | rot |
| Gegenprobe: ein Übergang, ein Eintrag | `NotificationSenderTest::testASingleTransitionLeavesOneNotification` | grün |
| Gegenprobe: nacheinander ersetzt der zweite den ersten | `NotificationSenderTest::testALaterTransitionReplacesTheNotification` | grün |
| Die Attrappe zählt wie die Benachrichtigungen-App | `NotificationSenderTest::testTheDoubleCountsLikeTheNotificationsApp` | grün |

**Roter Lauf (edb0b63):** `vendor/bin/phpunit --no-progress --filter "NotificationSenderTest|JobServiceTest"`, Exit 1, 77 Fälle, 2 rot, Ausgabe in `out/red-run.txt` im Scratchpad.

- Folge, `JobServiceTest.php:744`: erwartet `stale` und `['job_stale']`, bekommen `review` und `['review_ready']`.
- Verschränkung, `NotificationSenderTest.php:97`: erwartet `['job_stale']`, bekommen `['job_stale', 'review_ready']`. Das ist der Zustand aus Lauf 51801034504 in derselben Reihenfolge.

Die drei Gegenproben sind grün. Beide Fälle scheitern an der geplanten Zusicherung, nicht an Aufbau oder Laden.

**Ganze Suite:** Exit 1, 426 Fälle, dieselben 2 rot, Ausgabe in `out/full-run.txt`. Ohne die fünf neuen Fälle sind es 421; daran misst Task 3 "größer als vor dem Plan".

`check tdd-red-evidence` lief nicht, weil kein JUnit-Bericht geschrieben wurde. Task 3 muss den roten Lauf vor der Abhilfe mit `--log-junit` wiederholen und prüfen lassen.

## Task 2: offen, Owner-Entscheid

Noch kein Entscheid. Keine Produktänderung bis dahin.

**Empfehlung: Option A, ergänzt um den bedingten Statuswechsel aus Option B.** A allein genügt nicht: Beim zweiten Befund steht in der Datenbank selbst der falsche Status, das Neulesen unter der Sperre würde ihn also bestätigen, und der Fall "Folge" bliebe rot. B allein genügt nicht: Im Lauf waren beide Statuswechsel gültig, nur die Meldungen haben sich überholt.

**Verspätete Meldung eines älteren Zustands: verwerfen (empfohlen).** Sonst liest der Nutzer etwas, das nicht mehr stimmt.

Hinweise für Task 3:

- `ILockingProvider` eignet sich nicht: Ist `filelocking.enabled` aus, liefert der Server `NoopLockingProvider`, der nichts sperrt (`lib/private/Server.php:971` bis `990`, stable34). Vorschlag: eine kurze Transaktion über den vorhandenen Baustein `RetriedTransaction`, deren erster Schritt ein UPDATE auf die Zeile des Auftrags ist. Das soll auf SQLite, MariaDB und PostgreSQL gleich wirken; gemessen ist es nicht. Die Freigabe übernimmt die Datenbank, auch beim Absturz (T-04-117).
- Push-Nachrichten mit `defer` und `flush` erst nach dem Commit senden, damit kein Netzaufruf in der Transaktion hängt.
- Der Fall "Verschränkung" ruft den zweiten Sender im selben Prozess auf. Eine Datenbanksperre hält ihn dort nicht auf, weil beide dieselbe Verbindung nutzen. Task 3 muss den Fall dann mit einer zweiten Verbindung oder einem zweiten Prozess stellen, ohne die Zusicherung zu lockern.

## Abweichungen vom Plan

- `php/tests/Unit/JobServiceFactory.php` steht nicht in `files_modified`. Die Attrappe von `IManager` lebt dort; sie führt jetzt zusätzlich die sichtbaren Einträge und kann einen Gegenspieler einschieben. Eine zweite Attrappe daneben wäre doppelt.
- Der Fall "Folge" prüft auch den Status in der Datenbank, nicht nur die Meldung, wegen des zweiten Befunds.

## Docker

Tor: mindestens 6291456 KiB frei, kein laufender Container, mindestens 4 GiB in der VM, mindestens 20 GB auf C:.

| Messung (26.12.2026, Ortszeit) | Frei |
|---|---|
| Beginn | 4751912 KiB, zu |
| 06:46 bis 06:54, alle 30 s | 5178376 bis 5574128 KiB, zu |
| 06:54 bis 07:14, alle 30 s | 1743132 bis 6172688 KiB, zu |
| 07:15:05 | 6307416 KiB, offen, beim Nachmessen um 07:15:16 mit 6055748 KiB wieder zu |
| 07:16:26 | 6449948 KiB, offen, Start direkt danach |

- VM beim Tor: 5293496 KiB verfügbar. C: 49 GB frei. Kein Container lief.
- Dateicache der VM dreimal geleert, jeweils ohne laufenden Container. Beim ersten Mal waren rund 330 MB Cache in der VM, beim zweiten Mal 85 MB.
- Die Werte schwanken um mehrere hundert MB. Das Tor war beim Start erfüllt, aber knapp.
- Abbild: `php@sha256:842748bc4526d4c3c56501fd314e2d75d1005e8a45b7a40f9768ee820df0a6d6` (php:8.2-cli, PHP 8.2.36, lag lokal). Server stable34 auf `3fee0da9c2c09443d93408c737d96457727204d9` (34.0.7.2), PHPUnit 11.5.57.
- Composer kam aus dem lokalen Abbild `composer@sha256:50ea4d33fdcde1adb0f045547295faa1548b33872e5f789dae5b02ce2fb5de93` über den kurzlebigen Container `pii-0440-composer`, der nie lief.
- Um 07:18 sind `pii-0440-php` samt anonymem Volume und `pii-0440-composer` entfernt, `docker ps -a --filter name=pii-0440 -q` liefert 0 Zeilen. Es wurde kein Abbild gebaut. Der Plan hält den Container bis Task 3 vor; er wurde auf Anweisung der Hauptsitzung früher entfernt, damit der nächste Strang Docker bekommt. Task 3 baut ihn neu auf, das dauerte hier rund zwei Minuten.

## Nicht belegt

- Den Zeitpunkt der einzelnen Datenbankschritte zeigt kein Protokoll. Die Reihenfolge von Löschen und Schreiben folgt aus den beiden Einträgen, ihren Kennungen und dem Code.
- Den zweiten Befund (Status fällt zurück) zeigt der PHPUnit-Fall, kein echter Lauf mit zwei Prozessen. Dass die Arbeitsdateien dann liegen bleiben, folgt aus dem Code.
- Wie oft der Wettlauf bei Nutzern vorkommt, ist nicht gemessen; im Lauf war es eine von zwölf Varianten.
- MariaDB und PostgreSQL sind für diesen Fehler nicht geprüft.

## Self-Check: PASSED

Dateien vorhanden, Commit edb0b63 liegt in HEAD, kein Produktcode geändert (`git diff 1b36cc7 -- php/lib` ist leer), nichts gepusht. Der Plan ist nicht abgeschlossen: Task 2 und Task 3 sind offen.
