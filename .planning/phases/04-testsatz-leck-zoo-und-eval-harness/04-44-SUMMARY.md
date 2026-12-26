---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 44
subsystem: php-app
status: complete
tags: [veroeffentlichen, wiederholung, ueberschreibschutz, JOB-04, WR-02, IN-01, SR-01, SR-02, SR-03, T-04-146, T-04-149, T-04-150]
requires: [04-40, 04-42, 04-43]
provides:
  - eine fertige Kopie ohne Hintergrundaufgabe wird stündlich geprüft und höchstens dreimal neu eingereiht, dann endet der Auftrag
  - ein kurzer Ausfall des Backends beim Abholen verwirft keine Prüfung mehr
  - OverwriteGuard verhindert unter der Sperre des Servers, dass die Kopie eine Nutzerdatei überschreibt
  - ein neuer Versuch übernimmt die schon geschriebene Kopie, statt eine zweite anzulegen
  - gelöscht wird nur, was genau dieser Aufruf geschrieben hat und keinem Auftrag gehört
affects:
  - 04-45 (Schlusslauf auf MariaDB, PostgreSQL, Nextcloud 33 und 35, README-Sätze)
key-files:
  created:
    - php/lib/Service/OverwriteGuard.php
    - php/tests/Unit/OverwriteGuardTest.php
    - php/tests/Unit/RealFiles.php
  modified:
    - php/lib/BackgroundJob/CleanupJob.php
    - php/lib/BackgroundJob/PublishJob.php
    - php/lib/Controller/QueueController.php
    - php/lib/Db/JobMapper.php
    - php/lib/Service/ExAppService.php
    - php/lib/Service/JobService.php
    - php/lib/Service/PublishService.php
    - php/tests/Unit/CleanupJobTest.php
    - php/tests/Unit/ExAppServiceTest.php
    - php/tests/Unit/JobServiceFactory.php
    - php/tests/Unit/PublishServiceTest.php
    - php/tests/Unit/PublishWithdrawalTest.php
    - php/tests/Unit/QueueControllerTest.php
    - php/tests/Unit/QueueMapperTest.php
decisions:
  - "Owner 26.12.2026 (E4, Ja): hängendes verified stündlich neu, höchstens dreimal, dann die vorhandene Fehlermeldung"
  - "Ohne Beleg, dass der Server seine Signale für diesen Ordner sendet, wird nicht geschrieben; der Auftrag bleibt verified"
  - "Eine wiedererkannte Kopie wird nie gelöscht, gleiche Bytes beweisen die Herkunft nicht"
metrics:
  completed: 2026-12-26
actuals:
  tokens: 27941  # Zeichen durch 4 über den Diff 19bcc6c..3a114eb
  tasks: 2
  commits: 5  # gemessen vor dem Abschluss-Commit
plan_head_before: 19bcc6c52b0d8799775aadaf26d6b8065651a0e6
plan_head_after: 3a114eb7bfe4e40261f1b1ed08476fe33386a3ae
---

# Phase 4 Plan 44: Genau eine Kopie Summary

Eine fertige Kopie wird jetzt so lange versucht, bis sie liegt oder der Auftrag sichtbar endet, sie überschreibt keine Datei des Nutzers, und die App löscht nur, was genau dieser Aufruf selbst geschrieben hat.

**Nicht auf main.** Der Stand liegt auf dem Zweig `phase04-p44`. Das Tor zum Zusammenführen aus 04-42 geht erst nach Code-Review, secure-phase und Schlusslauf (04-45) auf.

## Basis und Owner-Antwort

- Zweig ab 19bcc6c. Die letzten Commits von 04-42 (c97e402) und 04-43 (19bcc6c) sind Vorfahren, beide SUMMARYs tragen Self-Check PASSED.
- E4 laut 04-42-SUMMARY: **"Ja"** (26.12.2026), "hängendes `verified` stündlich neu, höchstens dreimal, dann die vorhandene Fehlermeldung; das Ende nach etwa vier Stunden Ausfall wurde genannt". Zur Dauer siehe Restrisiken, erster Punkt.

## Verhalten vorher und nachher

| Fall | Vorher | Nachher |
|---|---|---|
| Einreihen scheitert bei ack(verified) | Auftrag hängt auf verified | Zustand, Protokoll und Einreihen gemeinsam zurückgenommen, der Container meldet erneut |
| Prozess stirbt vor dem Ablegen | Auftrag hängt bis zur Frist | ab einer Stunde neu eingereiht, höchstens dreimal, dann failed (repeatedly_stuck), Löschauftrag, eine Meldung |
| Backend beim Abholen weg, 5xx oder Abbruch mitten in der Übertragung | failed, Prüfung verloren | bleibt verified, neuer Versuch |
| Backend lehnt ab (4xx) | failed | unverändert failed |
| Fortschritt für einen gerade beendeten Auftrag | überschrieb den beendeten Auftrag | 409, nichts gespeichert |
| Frist oder Wiedereinreihen, während PublishJob läuft | konnte den laufenden Auftrag beenden | PublishJob beansprucht den Auftrag zuerst, beide laufen ins Leere |
| Nutzerdatei gleichen Namens entsteht vor dem Schreiben | überschrieben | bleibt, die Kopie bekommt den nächsten freien Namen, nach fünf Versuchen target_not_writable |
| Prozess stirbt nach dem Schreiben | zweite Kopie | die vorhandene wird übernommen |
| Zurückziehen, aber ein anderer Auftrag führt die Datei | gelöscht | bleibt |
| Löschen von einem Horcher abgebrochen | Protokoll sagt deleted | Protokoll sagt not deleted |

## Messungen am Server

Nextcloud 34.0.7.2 (stable34, `3fee0da9c2c09443d93408c737d96457727204d9`), PHP 8.2.36, SQLite. Alle Werte stehen als Zusicherungen in den Tests.

- **QueuedJob und JobList (WR-02):** Während `run()` ist die Zeile schon aus der Liste entfernt. `add` auf eine vorhandene Zeile legt keine zweite an.
- **Signale:** Sie kommen nur für den Nutzer, den der Prozess zuerst einrichtet. Für den zweiten Nutzer bleibt `read` stumm, nach dem Abbau über `ISetupManager` kommt es an.
- **Der Weg des OverwriteGuard trägt:** `run = false` bei `write` ohne vorheriges `create` stoppt das Schreiben, die Nutzerdatei behält Bytes und Datei-ID.
- **Sperre:** Zwischen dem Signal `create` und dem Schreiben bekommt ein anderer Schreiber eine `LockedException`.
- **Abgebrochenes Löschen:** `File::delete()` kehrt ohne Fehler zurück, die Datei ist noch da.

## Läufe

| Lauf | Ergebnis | Exit |
|---|---|---|
| Ausgangsstand 19bcc6c, volle Suite | 671 Tests, 8279 Zusicherungen | 0 |
| Task 1 rot, 255 Tests | 35 Fehlschläge, 2 Fehler | 2 |
| Task 1 grün, 432 Tests | 6256 Zusicherungen | 0 |
| Task 2 rot, 169 Tests | 29 Fehlschläge, 1 Fehler | 2 |
| Task 2 grün, 169 Tests | 2272 Zusicherungen | 0 |
| **SQLite, volle Suite nach frischer Installation, Stand 3a114eb** | 767 Tests, 9524 Zusicherungen, keiner übersprungen | 0 |
| Python-Gates (php_gates, php_schema, workflows) | 192 bestanden | 0 |
| weitere Python-Tests, die php/ lesen | 292 bestanden | 0 |
| `php -l` über lib und tests | keine Fehler | |

Die drei Fehler in den roten Läufen kommen aus dem Produkt, nicht aus dem Aufbau: ein UPDATE ohne SET, eine nicht gefangene Ausnahme beim Abholen und eine nicht gefangene Dateisperre.

## Mutanten

39 Mutanten, alle rot, darunter die 21 aus dem Plan (die Altersgrenze in beide Richtungen, deshalb 22 Zeilen). Jeder wurde danach zurückgesetzt und mit `git diff --exit-code` geprüft.

| Task | Mutant | Rot |
|---|---|---|
| 1 | Einreihen nach der Transaktion | 1 |
| 1 | Altersgrenze eine Sekunde später | 13 |
| 1 | Altersgrenze eine Sekunde früher | 2 |
| 1 | Prüfung mit `has` weg | 14 |
| 1 | neue Prüfung nach `hold` weg | 4 |
| 1 | Obergrenze der Versuche weg | 1 |
| 1 | Frist vor dem Wiedereinreihen | 5 |
| 1 | 5xx beendet den Auftrag | 7 |
| 1 | Fortschritt unbedingt gespeichert | 2 |
| 1 | leerer Feldsatz immer Erfolg | 2 |
| 1 | PublishJob beansprucht nicht | 5 |
| 1 | PublishJob beansprucht aus jedem Zustand | 12 |
| 1, zusätzlich | abgebrochene Übertragung gilt als falsche Kopie | 1 |
| 1, zusätzlich | 4xx wird wiederholt | 5 |
| 1, zusätzlich | Ausnahme beim Abholen beendet den Auftrag | 1 |
| 1, zusätzlich | Ende nach drei Versuchen ohne neue Prüfung | 2 |
| 1, zusätzlich | Zusatztag bleibt beim Wiedereinreihen | 1 |
| 1, zusätzlich | Beanspruchen lässt `expires_at` stehen | 1 |
| 1, zusätzlich | ein Fehler bricht den Durchgang ab | 1 |
| 2 | Schalter nie gesetzt | 5 |
| 2 | Wächter dauerhaft aktiv | 1 |
| 2 | ohne Pfadvergleich | 2 |
| 2 | Beleg über read weg | 4 |
| 2 | stummer Beleg schreibt trotzdem | 5 |
| 2 | Übernahme nur nach Größe | 3 |
| 2 | Übernahme ohne Prüfung anderer Aufträge | 13 |
| 2 | übernommene Kopie wird zurückgezogen | 2, genau der Fall "Auftrag endet während der Übernahme, Datei bleibt" in beiden Wegen |
| 2 | Abfrage nur auf den eigenen Auftrag | 13 |
| 2 | Nachsehen nach dem Löschen weg | 1 |
| 2, zusätzlich | Übernahme schon beim ersten Versuch | 2 |
| 2, zusätzlich | keine Übernahme | 6 |
| 2, zusätzlich | Original gilt als eigene Kopie | 1 |
| 2, zusätzlich | nicht erfasste Datei, erster Name | 1 |
| 2, zusätzlich | nicht erfasste Datei, letzter Name | 1 |
| 2, zusätzlich | sechs statt fünf Namen | 1 |
| 2, zusätzlich | kein Neuaufbau des Dateisystems | 2 |
| 2, zusätzlich | Dateisperre beendet den Auftrag | 1 |
| 2, zusätzlich | stummes Schreiben gilt als geschützt | 1 |
| 2, zusätzlich | Zustand des Wächters bleibt nach dem Schreiben | 60 |

Drei Mutanten zu Task 2 fielen zuerst über eine fehlende Datei statt über eine Zusicherung. Die Tests nennen die Dateien jetzt vorher (3a114eb), die drei liefen danach erneut und sind rot.

## Abweichungen vom Plan

1. **PublishJob beansprucht mit einer eigenen Methode, nicht mit `updateFrom`.** `JobMapper::startCopy` schreibt beide Spalten immer. Ein Setter mit dem schon gelesenen Wert merkt keine Änderung, eine inzwischen gesetzte Schonfrist bliebe sonst stehen.
2. **Abbruch mitten in der Übertragung ist ein Ausfall (Regel 2).** Kommt weniger an als gemeldet, bleibt der Auftrag stehen. Mehr Bytes oder eine andere Prüfsumme enden wie bisher als check_error. `testAnotherSizeFailsTheJob` prüft deshalb jetzt den Fall "zu groß".
3. **Jede Antwort außer 200 und 4xx gilt als Ausfall**, also auch 204 und 302. Der Plan nannte nur 5xx.
4. **Eine Dateisperre beendet den Auftrag nicht mehr (Regel 2).** Arbeitet gerade jemand mit einer der Dateien, bleibt der Auftrag verified und wird wieder versucht.
5. **Nachsehen nach dem Löschen über den Namen im Ordner statt über die Datei-ID.** `FileAccess::resolve` macht aus jedem Fehler "nicht da", das Protokoll hätte dann wieder fälschlich deleted gesagt.
6. **Zweiter Name bei der Übernahme.** Außer dem ersten Ausgabenamen wird auch der letzte vergebene aufgelöst, damit der Server eine noch nicht erfasste Kopie neben einer Nutzerdatei findet.
7. **Gerüst im roten Commit von Task 2.** `OverwriteGuard` lag dort schon als leere Klasse vor, damit Rot an der Zusicherung liegt.
8. **Gemeinsame Testhelfer** aus `PublishWithdrawalTest` liegen jetzt in `RealFiles.php`. `JobServiceTest` blieb unverändert, die Fälle dazu stehen in den Tests mit echten Dateien.
9. **STATE, ROADMAP, REQUIREMENTS und WINDOWS.md** bleiben unverändert, sie schreibt die Hauptsitzung.

## Docker

- Tor offen um 19:13:49 mit 5687412 KiB, kein laufender Container, keine andere Testreihe; tiefster Wert danach 2981896 KiB
- Bind-Mount laut `docker inspect`: `C:\Users\Student\nextcloud-pii-redaction\.claude\worktrees\phase04-p44\php` nach `/work/server/apps/pii_redaction`
- sha256 der neu angelegten `OverwriteGuard.php` außen und im Container gleich: `b7352d6b2a803e2ebd51a827fcdaad7caab1aec8786fc0f8a1b12eb1826b2d43`
- `pii-0444-php` ist entfernt, `docker ps -a --filter name=pii-0444` ist leer, ebenso `php/vendor` und `php/.phpunit.cache`. Fremde Container nicht angefasst, `occ app:remove` lief nie.

## Restrisiken

- **Ende nach Dauerausfall später als genannt:** Dem Owner wurden etwa vier Stunden genannt. Gerechnet, nicht gemessen, sind es bei einem dauerhaft fehlenden Backend rund sieben bis acht Stunden. Jeder Start von PublishJob zählt als Änderung, und der CleanupJob läuft stündlich, deshalb liegen zwischen zwei Versuchen meist zwei Stunden.
- **Fenster vor dem Beanspruchen:** Zwischen dem Entfernen der Zeile durch den Server und dem UPDATE von PublishJob kann ein zweiter Prozess die Kopie noch als verloren ansehen. Folge ist ein zusätzlicher Versuch oder das Ende des Auftrags, keine überschriebene Datei.
- **Nextcloud 33:** Dort gibt es `ISetupManager` nicht. Ist der Auftrag nicht der erste Nutzer des Prozesses, wird nicht geschrieben und später erneut versucht. cron räumt nach jeder Aufgabe selbst auf.
- **Zwei Aufträge mit gleichen Bytes:** Übernimmt ein zweiter Auftrag genau zwischen Schreiben und Veröffentlichen dieselbe Datei, führen beide sie als Ausgabe. Gelöscht wird sie nicht.
- **Ordner mit `.part` am Ende des Pfads:** Für solche Pfade sendet der Server keine Signale (gelesen). Dort wird nie geschrieben, der Auftrag endet als repeatedly_stuck.
- **Versionen:** Stoppt der Wächter ein Schreiben, kann die Versionen-App vorher schon eine zusätzliche Version der Nutzerdatei anlegen (gelesen, nicht gemessen).
- **Schreiben an Nextcloud vorbei** (SMB, externer Speicher) kennt die Sperre nicht. T-04-153, T-04-154 und T-04-155 bleiben wie im Plan akzeptiert.

## Nicht geprüft

- MariaDB, PostgreSQL, Nextcloud 33 und 35, CI-Lauf (kein Push); die Signatur von `connectHook` ist auf 33 und 35 nur gelesen
- Zusammenspiel mit dem echten Backend; die Antworten sind nachgestellt
- der 5xx bei gescheitertem Einreihen über HTTP; gemessen ist, dass die Ausnahme den Controller verlässt
- zwei echte gleichzeitige Prozesse und ein echter Prozessabbruch; die Tests verschränken die Schritte in einem Prozess und stellen den Datenbankstand nach dem Absturz her
- echter cron-Lauf über mehrere Stunden

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Bedrohungsmodells. T-04-146 bis T-04-152 sind umgesetzt und mit Test und Mutant belegt.

## Commits

| Commit | Inhalt |
|---|---|
| 1700c99 | Task 1, Tests rot |
| 669ee6a | Task 1, Wiedereinreihen, Beanspruchen, bedingter Fortschritt |
| f18133e | Task 2, Tests rot, leeres Gerüst des Wächters |
| 81ba755 | Task 2, OverwriteGuard, Übernahme, ehrliches Zurückziehen |
| 3a114eb | Task 2, Tests nennen die Dateien vor dem Zugriff |

## Self-Check: PASSED

Alle genannten Dateien und die fünf Commits sind vorhanden, der volle Lauf endet mit `EXIT 0`, die Zahlen stammen aus den Ausgabedateien.
