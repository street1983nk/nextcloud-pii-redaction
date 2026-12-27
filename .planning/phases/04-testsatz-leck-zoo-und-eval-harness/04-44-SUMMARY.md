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
    - php/tests/Unit/PublishTroubleTest.php
    - php/tests/Unit/RealFiles.php
    - php/tests/Unit/ShakyStorage.php
  modified:
    - backend/src/pii_redaction_backend/model.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - ci/playwright/helpers.ts
    - ci/playwright/review.spec.ts
    - php/l10n (de, de_DE, en, fr)
    - php/lib/Model/Reason.php
    - php/lib/Service/FileAccess.php
    - php/lib/Service/Suffix.php
    - php/src/ReviewPlaceholder.vue
    - php/lib/BackgroundJob/CleanupJob.php
    - php/lib/BackgroundJob/PublishJob.php
    - php/lib/Controller/JobController.php
    - php/lib/Controller/QueueController.php
    - php/lib/Controller/ReviewController.php
    - php/lib/Db/JobMapper.php
    - php/lib/Service/ExAppService.php
    - php/lib/Service/JobService.php
    - php/lib/Service/PublishService.php
    - php/tests/Unit/CleanupJobTest.php
    - php/tests/Unit/ExAppServiceTest.php
    - php/tests/Unit/JobControllerTest.php
    - php/tests/Unit/JobServiceFactory.php
    - php/tests/Unit/PublishServiceTest.php
    - php/tests/Unit/PublishWithdrawalTest.php
    - php/tests/Unit/QueueControllerTest.php
    - php/tests/Unit/QueueMapperTest.php
    - php/tests/Unit/ReviewControllerTest.php
decisions:
  - "Owner 26.12.2026 (E4, Ja): hängendes verified stündlich neu, höchstens dreimal, dann die vorhandene Fehlermeldung"
  - "Ohne Beleg, dass der Server seine Signale für diesen Ordner sendet, wird nicht geschrieben; der Auftrag bleibt verified"
  - "Eine wiedererkannte Kopie wird nie gelöscht, gleiche Bytes beweisen die Herkunft nicht"
metrics:
  completed: 2026-12-26
actuals:
  tokens: 51988  # Zeichen durch 4 über den Diff 19bcc6c..ba04182 ohne .planning (nach der ersten Nachbesserung: 46286)
  tasks: 2
  commits: 20  # gemessen bis ba04182, darin SUMMARY und Reviews
plan_head_before: 19bcc6c52b0d8799775aadaf26d6b8065651a0e6
plan_head_after: ba0418287239cec14f9c7a93d2af633aac8020cc
---

# Phase 4 Plan 44: Genau eine Kopie Summary

Eine fertige Kopie wird jetzt so lange versucht, bis sie liegt oder der Auftrag sichtbar endet, sie überschreibt keine Datei des Nutzers, und die App löscht nur, was genau dieser Aufruf selbst geschrieben hat.

**Nachgebessert nach dem Review.** Wo die Abschnitte zu Task 1 und 2 vom heutigen Stand abweichen, gelten die Abschnitte "Nachbesserung nach dem Review" und "Zweite Nachbesserung".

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
| Backend oder ein Vermittler antwortet mit 4xx | failed | seit der Nachbesserung (WR-05) wie ein Ausfall: bleibt verified, neuer Versuch |
| Fortschritt für einen gerade beendeten Auftrag | überschrieb den beendeten Auftrag | 409, nichts gespeichert |
| Frist oder Wiedereinreihen, während PublishJob läuft | konnte den laufenden Auftrag beenden | PublishJob beansprucht den Auftrag zuerst, beide laufen ins Leere |
| Nutzerdatei gleichen Namens entsteht vor dem Schreiben | überschrieben | bleibt, die Kopie bekommt die nächste freie Zahl hinter dem Zusatz, nach fünf Versuchen target_not_writable |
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
| SQLite, volle Suite nach frischer Installation, Stand 3a114eb (vor dem Review) | 767 Tests, 9524 Zusicherungen, keiner übersprungen | 0 |
| Python-Gates (php_gates, php_schema, workflows) | 192 bestanden | 0 |
| weitere Python-Tests, die php/ lesen | 292 bestanden | 0 |
| `php -l` über lib und tests | keine Fehler | |

Die drei Fehler in den roten Läufen kommen aus dem Produkt, nicht aus dem Aufbau: ein UPDATE ohne SET, eine nicht gefangene Ausnahme beim Abholen und eine nicht gefangene Dateisperre.

## Mutanten

Stand vor dem Review: 39 Mutanten, alle rot, darunter die 21 aus dem Plan (die Altersgrenze in beide Richtungen, deshalb 22 Zeilen). Jeder wurde danach zurückgesetzt und mit `git diff --exit-code` geprüft.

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
3. **Jede Antwort außer 200 gilt als Ausfall**, also auch 204 und 302. Der Plan nannte nur 5xx. 4xx beendete den Auftrag zuerst noch, seit der Nachbesserung nicht mehr.
4. **Eine Dateisperre beendet den Auftrag nicht mehr (Regel 2).** Arbeitet gerade jemand mit einer der Dateien, bleibt der Auftrag verified und wird wieder versucht.
5. **Nachsehen nach dem Löschen über den Namen im Ordner statt über die Datei-ID.** `FileAccess::resolve` macht aus jedem Fehler "nicht da", das Protokoll hätte dann wieder fälschlich deleted gesagt.
6. **Zweiter Name bei der Übernahme.** Außer dem ersten Ausgabenamen werden auch alle schon vergebenen Zahlen aufgelöst, damit der Server eine noch nicht erfasste Kopie neben einer Nutzerdatei findet.
7. **Gerüst im roten Commit von Task 2.** `OverwriteGuard` lag dort schon als leere Klasse vor, damit Rot an der Zusicherung liegt.
8. **Gemeinsame Testhelfer** aus `PublishWithdrawalTest` liegen jetzt in `RealFiles.php`. `JobServiceTest` blieb unverändert, die Fälle dazu stehen in den Tests mit echten Dateien.
9. **STATE, ROADMAP, REQUIREMENTS und WINDOWS.md** bleiben unverändert, sie schreibt die Hauptsitzung.

## Docker

- Tor offen um 19:13:49 mit 5687412 KiB, kein laufender Container, keine andere Testreihe; tiefster Wert danach 2981896 KiB
- Bind-Mount laut `docker inspect`: `C:\Users\Student\nextcloud-pii-redaction\.claude\worktrees\phase04-p44\php` nach `/work/server/apps/pii_redaction`
- sha256 der neu angelegten `OverwriteGuard.php` außen und im Container gleich: `b7352d6b2a803e2ebd51a827fcdaad7caab1aec8786fc0f8a1b12eb1826b2d43`
- `pii-0444-php` ist entfernt, `docker ps -a --filter name=pii-0444` ist leer, ebenso `php/vendor` und `php/.phpunit.cache`. Fremde Container nicht angefasst, `occ app:remove` lief nie.

## Restrisiken

- **Ende nach Dauerausfall später als genannt:** Dem Owner wurden etwa vier Stunden genannt. Mit gestellter Uhr belegt sind acht Stunden: `testACopyThatNeverArrivesEndsAfterEightHours`, stündlicher CleanupJob, PublishJob fünf Minuten danach, Versuche nach 0, 2, 4 und 6 Stunden, Ende nach 8. Jeder Start von PublishJob zählt als Änderung, deshalb greift erst jeder zweite Durchgang. Der Wert blieb unverändert (IN-05).
- **Absturz nach dem Schreiben (IN-03):** Verschiebt der Nutzer das Original vor dem nächsten Versuch in einen anderen Ordner, entsteht dort eine zweite Kopie, die erste kennt kein Auftrag. Stirbt auch der letzte Lauf erst nach dem Schreiben, endet der Auftrag als repeatedly_stuck, obwohl die Kopie daliegt. "Höchstens eine Kopie" gilt also nur, solange das Original im Ordner bleibt.
- **Fenster vor dem Beanspruchen:** Zwischen dem Entfernen der Zeile durch den Server und dem UPDATE von PublishJob kann ein zweiter Prozess die Kopie noch als verloren ansehen. Folge ist ein zusätzlicher Versuch oder das Ende des Auftrags, keine überschriebene Datei.
- **Nextcloud 33:** Dort gibt es `ISetupManager` nicht. Ist der Auftrag nicht der erste Nutzer des Prozesses, wird nicht geschrieben und später erneut versucht. cron räumt nach jeder Aufgabe selbst auf.
- **Zwei Aufträge mit gleichen Bytes:** Übernimmt ein zweiter Auftrag genau zwischen Schreiben und Veröffentlichen dieselbe Datei, führen beide sie als Ausgabe. Seit der Nachbesserung fragt das Zurückziehen direkt vor dem Löschen noch einmal. Zwischen dieser Frage und dem Löschen bleibt ein kurzes Fenster, die Kopie des zweiten Auftrags läge dann im Papierkorb. Die frühere Aussage "Gelöscht wird sie nicht" war falsch.
- **Ordner mit `.part` am Ende des Pfads:** Für solche Pfade sendet der Server keine Signale (gelesen). Dort wird nie geschrieben, der Auftrag endet als repeatedly_stuck.
- **Versionen:** Stoppt der Wächter ein Schreiben, kann die Versionen-App vorher schon eine zusätzliche Version der Nutzerdatei anlegen (gelesen, nicht gemessen).
- **Schreiben an Nextcloud vorbei** (SMB, externer Speicher) kennt die Sperre nicht. T-04-153, T-04-154 und T-04-155 bleiben wie im Plan akzeptiert.

## Nicht geprüft

- Nextcloud 33 und 35, CI-Lauf (kein Push); die Signatur von `connectHook` ist auf 33 und 35 nur gelesen
- Zusammenspiel mit dem echten Backend; die Antworten sind nachgestellt
- Team-Ordner: `groupfolders` liegt dem Server nicht bei, ein neues Paket war ausgeschlossen. **Für 04-45 vormerken.**
- echter externer Speicher (SMB, S3) und eine wirklich volle Platte; `ShakyStorage` stellt sie als eingehängter lokaler Speicher nach. Das Kontingent ist echt.
- die zwei neuen Karten der Prüfseite im Browser; Typprüfung und Bau sind grün, die Playwright-Fälle sind geschrieben und nicht gelaufen
- der 5xx bei gescheitertem Einreihen über HTTP; gemessen ist, dass die Ausnahme den Controller verlässt
- zwei echte gleichzeitige Prozesse und ein echter Prozessabbruch; die Tests verschränken die Schritte in einem Prozess und stellen den Datenbankstand nach dem Absturz her
- echter cron-Lauf über mehrere Stunden

## Nachbesserung nach dem Review

Grundlage: 04-44-REVIEW.md (d539c7f), 0 kritisch, 6 Warnungen, 6 Hinweise. WR-05 (4xx wiederholen) und WR-06 (Zähler hinter dem Zusatz) hat die Hauptsitzung entschieden, der Owner wird darüber informiert.

Kein Fund wurde widerlegt. WR-01 bis WR-06, IN-01 und IN-02 fielen am Server 34.0.7.2 rot an der Zusicherung.

| Fund | Was jetzt gilt | Commit |
|---|---|---|
| WR-04 | Neu aufgebaut wird nur, wenn der Beleg des Wächters fehlte. Nach einer Sperre bleibt der Auftrag verified, der nächste Lauf übernimmt dieselbe Datei-ID. | df42443 |
| WR-01 | "Gelöscht" gilt nur, wenn das Dateiverzeichnis es zweimal bestätigt, die zweite Frage in einer Transaktion. Die Regel steht einmal in `FileAccess::gone`, CleanupJob und PublishService nutzen sie. Nicht erreichbar oder Freigabe entzogen: keine Kopie, später erneut, beim letzten Versuch failed (not_readable) mit Meldung. Die Seite dahinter nennt den Grund erst seit der zweiten Nachbesserung (N-WR-01). | df42443 |
| WR-02 | Eine Ausnahme des Speichers oder der App steht mit Klasse im Protokoll und lässt den Auftrag auf verified, erst der letzte Versuch endet als check_error. Zwei Ausnahmen davon: Eine Dateisperre steht ohne Klasse im Protokoll. Eine `NotPermittedException` ohne erkennbare Ursache endet sofort als target_not_writable. Voller Temp-Ordner und verschobener Ordner: später erneut. | df42443 |
| WR-03 | Freier Platz wird vor dem Schreiben geprüft, wenn der Server ihn kennt. Danach wird die Größe geprüft. Ein Teil der Kopie geht in den Papierkorb, wenn der Wächter dieses Anlegen gehört hat, der Server aus unserem Strom gelesen hat und die Bytes der Anfang der Kopie sind; sonst bleibt er und steht im Protokoll. Neuer Grund `storage_full`. | df42443, 7c8e38a |
| WR-05 | 4xx ist ein Ausfall, die Obergrenze beendet den Auftrag. `testARefusalOfTheContainerFailsTheJob` entfällt, seine Fälle 400, 403, 404 und 410 stehen mit umgekehrter Erwartung in `testAContainerThatIsAwayKeepsTheJob`. | df42443 |
| WR-06 | "Akte (3)_geschwärzt (2).pdf", auch wenn der Wächter eingreift und bei der Übernahme. Vorher gesucht: Backend, Playwright, README und Tests erwarten nirgends die alte Form. | df42443 |
| IN-01 | zweite Abfrage direkt vor dem Löschen | df42443 |
| IN-02 | "copy of an ended job not touched, it is not as this app left it" | df42443 |
| IN-03 | Restrisiko, siehe oben | |
| IN-04 | Kommentare in `JobMapper.php` und `runner.py` berichtigt, kein Umbau | fedddc2 |
| IN-05 | Wert unverändert, acht Stunden mit gestellter Uhr belegt | 77ebeb7 |
| IN-06 | Kontingent, voller und nicht erreichbarer Speicher, Fehler nach dem Schließen, empfangene Freigabe, Freigabe ohne Löschrecht. Team-Ordner fehlt, siehe "Nicht geprüft". | 77ebeb7 |

### Zusätzliche Funde beim Umsetzen

1. **Löschen auf externem Speicher scheiterte unter cron (Regel 1, dad1d29, df42443).** Die Sitzung von cron hat keinen Nutzer, ein externer Speicher dann keinen Besitzer. Der Papierkorb wirft mitten im Löschen eine `NotFoundException` und bleibt bis zum Ende des Prozesses aus, spätere Löschungen gehen also am Papierkorb vorbei. Betroffen war auch das Zurückziehen aus Task 2. PublishJob läuft jetzt mit dem Initiator als Nutzer der Sitzung.
2. **Eine Datei eines Horchers zählte als eigene (Regel 1, 733f8ba, 7c8e38a).** Schrieb ein Horcher im selben Prozess vorher eine Datei unter dem Namen der Kopie, hielt der Wächter das für das eigene Schreiben. Jetzt zählt nur ein Schreiben, das aus unserem Strom gelesen hat.
3. **Eigene Karte für `not_readable`.** Bei entzogener Freigabe war sie bis zur zweiten Nachbesserung nicht zu sehen, die Seite antwortete mit 404. Bisher stand dort "Die Analyse ist fehlgeschlagen". Neu in DE, EN und FR, ebenso der Satz zu `storage_full`. Der Owner hat die Texte am 27.12.2026 im gebauten Wortlaut freigegeben, Frage "Soll ich alle vier Punkte so angehen?", Antwort wörtlich "Ok" (von der Hauptsitzung übermittelt).

### Gegenprobe zu WR-03

Nutzerdateien bleiben in allen gemessenen Fällen: Datei mit den ersten Bytes der Kopie in der Lücke bei knappem Kontingent und bei vollem Speicher, gesperrter Upload unter dem Namen der Kopie, fremde Bytes in der abgeschnittenen Datei, Schreiben ohne Wort des Wächters.

Rest, Stand nach der zweiten Nachbesserung: Teile bleiben liegen, wenn die App sie nicht löschen darf, wenn der Server beim Schreiben eine Ausnahme wirft (N-IN-01) oder wenn sie leer sind (N-IN-03). Je Versuch ist es höchstens einer, also bis zu vier. "Papierkorb" gilt nur, wo er eingeschaltet ist, sonst ist ein gelöschter Teil endgültig weg.

### Läufe

| Lauf | Ergebnis | Exit |
|---|---|---|
| Rot, 442 Tests (77ebeb7) | 38 Fehlschläge, keine Fehler | 1 |
| Rot, Python-Listen (77ebeb7) | 6 Fehlschläge | 1 |
| Rot, Papierkorb auf externem Speicher (dad1d29) | 7 Fehlschläge | 1 |
| Rot, fremder Upload (733f8ba) | 1 Fehlschlag | 1 |
| **SQLite, volle Suite nach frischer Installation, Stand 310a61c** | 808 Tests, 10117 Zusicherungen | 0 |
| **MariaDB, volle Suite, 310a61c** | 808 Tests, 10115 Zusicherungen, 1 übersprungen | 0 |
| **PostgreSQL, volle Suite, 310a61c** | 808 Tests, 10115 Zusicherungen, 1 übersprungen | 0 |
| Python-Tests, die php/ oder ci/ lesen, dazu model und runner | 3123 bestanden, 106 übersprungen | 0 |
| ruff; `npm run typecheck`; `npm run build` | ohne Befund | 0 |

Übersprungen auf MariaDB und PostgreSQL ist "Holding a job writes its row", der Fall gilt nur für SQLite. Im roten Commit dad1d29 stand der erwartete Pfad im Papierkorb noch mit führendem Schrägstrich; df42443 berichtigt ihn, der Mutant `r8-ohne-nutzer` ist mit dem richtigen Pfad rot.

### Mutanten

58 Mutanten, am Ende alle rot, jeder zurückgesetzt: 33 zur Nachbesserung und 25 aus Task 1, Task 2 und 04-43 an den geänderten Stellen. Ab dem siebten hielt der Lauf beim ersten Fehlschlag an, deshalb stehen hier keine Anzahlen. Zwei überlebten zuerst: die erste Abfrage nur auf den eigenen Auftrag (die zweite fängt sie jetzt ab, der Unterschied steht nur im Protokoll) und `n3-immer-zweimal`, das schon in 04-43 überlebt hatte. 310a61c schärft beide Tests, danach rot.

| Fund | Mutanten |
|---|---|
| WR-04 | Sperre wie fehlender Beleg |
| WR-01 | nicht erreichbar gilt als gelöscht; gelöscht gilt als nicht erreichbar; kein Ende; Ende sofort; ein Blick; zweiter Blick ohne Transaktion; immer zwei Blicke |
| WR-02 | Ende beim ersten Fehler; Ende einen Versuch zu spät; voller Puffer als falsche Kopie (Text, Strom); verschobener Ordner; Ausnahme verschluckt |
| WR-03 | ohne Vorabfrage; ohne Nachfrage; Grenze; unbekannt gilt als voll; kein Aufräumen; ohne Beleg des Wächters; Bytes ungeprüft; Teil gilt als Kopie; geänderte Kopie gilt als Teil; ganze Kopie nicht erkannt; fremde Datei angefasst; Teil gilt als fehlendes Recht; ohne Leseprobe; Beleg bleibt stehen |
| WR-05 | Ausfall beendet den Auftrag |
| WR-06 | Zählweise des Servers; Übernahme ohne die Namen; Zählung ab drei |
| IN-01, IN-02 | ohne zweite Abfrage; alter Text |
| Sitzung | ohne Nutzer; Nutzer bleibt gesetzt |

### Regelverstoß

Für die Typprüfung lief einmal `npx vue-tsc`. Das Paket fehlt im Projekt, npx hat es deshalb ungefragt aus dem Netz in seinen Zwischenspeicher geladen und ausgeführt. Neue Pakete waren ausgeschlossen. Projektdateien blieben unverändert, der Ordner im Zwischenspeicher ist entfernt, das Ergebnis zählt nicht. Danach lief `npm run typecheck` aus dem Projekt.

### Docker

Tor offen um 20:12:37 mit 6354720 KiB und ohne laufenden Container. Bind-Mount wie oben, sha256 der `PublishService.php` außen und im Container gleich: `032cbd81279958f6b17f9c95de4caee9ac717649ebd300ebc7b1cddc7e817772`. Am Ende entfernt: `pii-0444-php`, `php/vendor`, `php/.phpunit.cache`.

## Zweite Nachbesserung

Grundlage: Abschnitt "Prüfung der Nachbesserung" in 04-44-REVIEW.md (d40eabb), 0 kritisch, 2 Warnungen, 5 Hinweise. Zwei Hinweise sind durch Messung widerlegt: N-IN-04 ganz, N-IN-02 für die gemessenen Fälle.

| Fund | Ergebnis | Commit |
|---|---|---|
| N-WR-01 | Seite und Statusroute öffnen für failed (not_readable) auch ohne Leserecht, nur für den Initiator. Die Seite bekommt Nummer, Zustand, Grund und Startzeit des Auftrags, die Statusroute dasselbe ohne Startzeit. Kein Dateiname, keine Datei-ID, keine Seitenzahl, keine Hinweise. Der Link führt zu "Dateien" statt auf die Datei. Die Meldung verschwindet beim Öffnen. | 68f53be |
| N-WR-02 | Eine zu kurze Kopie, die sich nicht zurücklesen lässt, bleibt verified und wird nie veröffentlicht. Dasselbe gilt, wenn die eigenen Vergleichsbytes fehlen. | 1bcfec4 |
| N-IN-01 | **Restrisiko, kein Umbau.** Belegt sind zwei Fälle: Wirft der Speicher beim Schließen, kennt der Server die Datei noch nicht, und die App sieht den Teil gar nicht. Im Protokoll steht dann nur "publishing failed". Wirft ein Horcher, während der Server die Datei erfasst, steht dort "incomplete copy not deleted". Beide Male bleibt der Teil liegen, die nächste Kopie heißt "(2)". Die Sperre selbst zu lösen könnte die Sperre eines anderen treffen, und ein späterer Lauf kann die Herkunft nicht mehr beweisen. | a8ad818 |
| N-IN-02 | **In den gemessenen Fällen widerlegt.** Im `NodeCreatedEvent` hält der Server die Datei noch gesperrt, das Verschieben scheitert mit einer `LockedException`. Verschiebt ein Horcher sie danach (`postWrite`, `postCreate`), hat der Server ihre Daten schon gelesen: eine Kopie, veröffentlicht mit der richtigen Datei-ID. Nichts gebaut. | a8ad818 |
| N-IN-03 | Eine leere Datei löscht die App nie, sie steht im Protokoll. Preis: Auf einem ganz vollen Speicher bleibt eine leere Datei liegen, ohne erkennbare Ursache je Versuch eine. Die spätere Kopie heißt "(2)". | 1bcfec4 |
| N-IN-04 | **Widerlegt, nichts gebaut.** Kopie mit 9 MiB aus synthetischen Bytes: `php://temp` liegt in einer echten Datei. Die Lesestelle steht nach dem gescheiterten Schreiben auf 9437184, sowohl mit Kontingent 0 als auch gegen `/dev/full`. Am Server mit 0, 20 und 8388609 Bytes Platz bleibt der Auftrag jedes Mal verified. | a8ad818, ba04182 |
| N-IN-05 | Die drei Aussagen oben sind berichtigt, ebenso der Satz zum Papierkorb. | dieses SUMMARY |

**Negativfälle zu N-WR-01:** Ein anderer Nutzer und ein Aufruf ohne Sitzung bekommen auf der Seite weiter 404. Der Initiator ohne Leserecht bekommt bei jeder anderen Kombination aus Zustand und Grund 404, auf beiden Routen. Einzige Ausnahme ist wie bisher das gelöschte Original auf der Seite. Vorschau, Kopie, Hinweise, Bestätigen und Ablehnen antworten mit 404, das Bild wird nicht beim Container geholt. Mit echter entzogener Freigabe belegt ist die Entscheidung im Dienst, nicht der Aufruf über HTTP.

**Bleibt so:** Ist die Seite offen, während die Freigabe entzogen wird, zeigt die nächste Abfrage "Diese Prüfung ist nicht verfügbar", denn ohne Leserecht antwortet ein laufender Auftrag mit 404. Den Grund nennt erst die Seite hinter der Meldung.

**Zur Kenntnis für den Owner:** storage_full beendet den Auftrag beim ersten Versuch.

### Läufe der zweiten Nachbesserung

| Lauf | Ergebnis | Exit |
|---|---|---|
| Rot, Seite und Statusroute (a8ad818), 66 Tests | 2 Fehlschläge | 1 |
| Rot, Kopien (a8ad818), 49 Tests | 6 Fehlschläge | 1 |
| **SQLite, volle Suite nach frischer Installation, Stand ba04182** | 829 Tests, 12688 Zusicherungen | 0 |
| **MariaDB, volle Suite, ba04182** | 829 Tests, 12686 Zusicherungen, 1 übersprungen | 0 |
| **PostgreSQL, volle Suite, ba04182** | 829 Tests, 12686 Zusicherungen, 1 übersprungen | 0 |
| Python-Tests, die php/ lesen | 323 bestanden | 0 |
| `npm run typecheck`; `npm run build` in der Vue-Kopie | ohne Befund | 0 |

Python-Code hat sich in dieser Runde nicht geändert, deshalb liefen nur die Tests, die `php/` lesen. In 68f53be entfiel aus den erwarteten Antworten das Feld `backendReady`, für einen beendeten Auftrag sagt es nichts.

**Mutanten:** 25, am Ende alle rot, jeder zurückgesetzt. Neu sind 15: jeder Zustand; jeder Grund; jeder Nutzer; Seite bleibt zu; Seite mit Datei-ID; Meldung bleibt; Status bleibt zu; Status mit Seitenzahl; Status für Fremde; Unlesbares gilt als Kopie; Unlesbares gilt als fremd; Unlesbares wird gelöscht; fehlende Vergleichsbytes; leere Datei wird gelöscht; Lesestelle zählt nicht. Der letzte überlebte zuerst, `testAWriteThatBreaksWasOurs` (ba04182) fängt ihn. Dazu 10 aus WR-03.

**Nicht geprüft:** die Karte im Browser; echte SMB-, WebDAV- und S3-Speicher; Horcher, die sich vor denen des Servers eintragen (N-IN-02).

**Docker:** Tor offen um 21:32:50 mit 5495516 KiB und ohne laufenden Container. Bind-Mount wie oben, sha256 der `PublishService.php` außen und im Container gleich: `f2af80d27801f4bcc6e605d4fd8603f9dcbf6e630756354931e8114c5fa538e0`. Am Ende entfernt: `pii-0444-php`, `php/vendor`, `php/.phpunit.cache`.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Bedrohungsmodells. T-04-146 bis T-04-152 sind umgesetzt und mit Test und Mutant belegt. Zu T-04-147 gehört seit der Nachbesserung auch 4xx.

Seite und Statusroute antworten seit der zweiten Nachbesserung auch ohne Leserecht, aber nur dem Initiator eines Auftrags mit failed (not_readable) und ohne Angaben zur Datei. Das gehört in die Prüfung durch secure-phase.

PublishJob setzt jetzt den Initiator als Nutzer der Sitzung von cron und nimmt ihn danach wieder heraus. Mehr Rechte bekommt der Lauf dadurch nicht, `ReaderContext` handelte schon vorher als dieser Nutzer.

## Commits

| Commit | Inhalt |
|---|---|
| 1700c99 | Task 1, Tests rot |
| 669ee6a | Task 1, Wiedereinreihen, Beanspruchen, bedingter Fortschritt |
| f18133e | Task 2, Tests rot, leeres Gerüst des Wächters |
| 81ba755 | Task 2, OverwriteGuard, Übernahme, ehrliches Zurückziehen |
| 3a114eb | Task 2, Tests nennen die Dateien vor dem Zugriff |
| 518aa7a, d539c7f | SUMMARY, Review |
| 77ebeb7 | Nachbesserung, Tests rot |
| dad1d29 | Papierkorb auf externem Speicher, Tests rot |
| fedddc2 | IN-04, Kommentare |
| df42443 | WR-01 bis WR-06, IN-01, IN-02, Papierkorb |
| 733f8ba | fremder Upload, Test rot |
| 7c8e38a | nur eigenes Schreiben zählt |
| 310a61c | zwei Tests nach überlebenden Mutanten geschärft |
| 886efb2, d40eabb | SUMMARY, Prüfung der Nachbesserung |
| a8ad818 | zweite Nachbesserung, Tests rot |
| 68f53be | N-WR-01, Seite und Statusroute |
| 1bcfec4 | N-WR-02, N-IN-03 |
| ba04182 | Test nach überlebendem Mutanten |

## Self-Check: PASSED

Alle genannten Dateien und die Commits sind vorhanden, die vollen Läufe enden mit `EXIT 0`, die Zahlen stammen aus den Ausgabedateien.
