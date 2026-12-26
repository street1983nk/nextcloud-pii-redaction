---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 43
subsystem: php-app
status: complete
tags: [auftragsende, frist, datenschutz, JOB-04, WR-03, IN-02, IN-03, T-04-138, T-04-141]
requires: [04-40]
provides:
  - gelöschter Ordner beendet die offenen Aufträge darin, und nur diese
  - Frist von 14 Tagen ohne Änderung für jeden nicht beendeten Zustand, stündlich durch CleanupJob
  - Route claim-purge, die nur Löschaufträge ausgibt
  - ein beendeter Auftrag gibt den Arbeitsplatz frei, auch nach einem Wechsel der Kennung
affects:
  - 04-42 (ruft claim-purge auf)
  - 04-44 (Neustart von verified, siehe Restrisiken)
  - 04-45 (Schlusslauf auf allen Datenbanken und auf Nextcloud 33 und 35)
key-files:
  created:
    - php/lib/BackgroundJob/CleanupJob.php
    - php/tests/Unit/CleanupJobTest.php
    - php/tests/Unit/OriginalGoneTest.php
  modified:
    - php/appinfo/info.xml
    - php/lib/Controller/QueueController.php
    - php/lib/Controller/ReviewController.php
    - php/lib/Db/JobMapper.php
    - php/lib/Listener/FileLifecycleListener.php
    - php/lib/Service/FileAccess.php
    - php/lib/Service/JobService.php
    - php/tests/Unit/FileLifecycleListenerTest.php
    - php/tests/Unit/JobServiceTest.php
    - php/tests/Unit/QueueControllerTest.php
    - php/tests/Unit/QueueMapperTest.php
    - php/tests/Unit/ReviewControllerTest.php
decisions:
  - "Owner 26.12.2026: 14 Tage ohne Änderung, Hinweise bestätigen zählt als Änderung, keine Benachrichtigung beim Ablauf"
  - "Zustand und Fälligkeit stehen im selben UPDATE, die Definition von fällig steht nur in JobMapper::due()"
  - "Eine Aufgabe mit laufender Reservierung ist nie fällig, auch wenn expires_at erreicht ist"
metrics:
  duration: rund 60 min ab dem ersten Skript (12:41), davon rund 20 min Warten auf das Speichertor
  completed: 2026-12-26
actuals:
  tokens: 21301  # Zeichen durch 4 über den Diff c939903..460071c
  tasks: 3
  commits: 7  # gemessen vor dem Abschluss-Commit
plan_head_before: c9399033d90a1f0db9346945513e86231542682b
plan_head_after: 460071c5578b2669787ee5da83fe50b0852c1eb3
---

# Phase 4 Plan 43: Jeder Auftrag endet Summary

Ein gelöschter Ordner beendet jetzt die Aufträge auf den Dateien darin, und jeder andere nicht beendete Auftrag endet spätestens nach 14 Tagen ohne Änderung, ohne dass eine Neuausgabe, ein Klick oder eine auf cron wartende Kopie verloren geht.

**Nicht auf main.** Der Stand liegt auf dem Zweig `phase04-p43`. Das Tor zum Zusammenführen aus 04-42 geht erst nach Code-Review, secure-phase und Schlusslauf (04-45) auf.

## Owner-Entscheide

Sieben Punkte mit Empfehlung, Frage "Setzen wir alle sieben Punkte wie empfohlen um?", Antwort vom 26.12.2026 im Wortlaut: **"Ja"**. Überbracht von der Hauptsitzung. Für diesen Plan gelten:

- E1: 14 Tage ohne Änderung, dann enden Prüfungen und die Zwischendaten werden gelöscht, auch bei wartenden und freigegebenen Aufträgen
- E1b: Hinweise bestätigen zählt als Änderung
- E2: keine Benachrichtigung beim Ablauf
- E4: hier nur die Schonfrist, die Wiederholung gehört zu 04-44
- entzogene oder verlassene Freigaben und gelöschte Nutzer: nur die Frist

## Verhalten vorher und nachher

| Fall | Vorher | Nachher |
|---|---|---|
| Ordner mit Originalen gelöscht | Aufträge bleiben offen, Zwischendaten bleiben liegen | Aufträge enden als cancelled (original_deleted) mit Löschauftrag, ohne neue Benachrichtigung |
| Auftrag, um den sich niemand kümmert | bleibt für immer stehen | expired nach 14 Tagen ohne Änderung, mit Löschauftrag, alter Eintrag entfernt |
| Hinweise zum ersten Mal bestätigt | nur Protokollzeile | Protokollzeile und neue Frist, in einer Transaktion |
| Hinweise bestätigt, Auftrag inzwischen beendet | 200 und eine Protokollzeile am beendeten Auftrag | 409 mit dem neuen Zustand, nichts gespeichert |
| Auftrag endet, Kennung hat seit dem Lesen gewechselt | Arbeitsplatz blieb bis zum Ablauf der Reservierung belegt | sofort frei |
| Container mit zu wenig Speicher für eine Analyse | keine Möglichkeit, nur Löschaufträge zu holen | `POST /api/v1/queue/claim-purge` |

## Messung: was der Server sendet

Nextcloud 34.0.7 (stable34, `3fee0da9c2c09443d93408c737d96457727204d9`), echte Nutzer, Dateien, Freigaben und Papierkörbe. Alle Werte stehen als Zusicherungen in `OriginalGoneTest`.

| Weg | Löschereignisse | Auftrag danach |
|---|---|---|
| Ordner gelöscht im Browser (WebDAV-Weg), mit Papierkorb | 1, für den Ordner | cancelled |
| ebenso, ohne Papierkorb | 1, für den Ordner | cancelled |
| Ordner gelöscht durch eine App, mit Papierkorb | 1, für den Ordner | cancelled |
| ebenso, ohne Papierkorb | 1, für den Ordner | cancelled |
| einzelne Datei gelöscht | 1, für die Datei | cancelled, Nachbardatei bleibt offen |
| Papierkorb geleert | 0 | war schon beendet, unverändert |
| Ordner umbenannt oder verschoben | 0, Datei-ID und etag bleiben | offen, Prüfung weiter möglich |
| Empfänger verlässt die Freigabe | 0 | offen, fällt unter die Frist |
| Eigentümer entzieht die Freigabe | 0 | offen, Leserecht ist weg, fällt unter die Frist |
| Nutzer gelöscht | 0 | offen, fällt unter die Frist |
| Empfänger löscht einen Unterordner in der Freigabe | 1, für den Ordner | Aufträge beider Nutzer cancelled |
| Ordner mit eingehängter Freigabe gelöscht | 1, für den Ordner | eigene Datei cancelled, Dateien der Freigabe bleiben offen |

Die Messung entspricht dem Plan, der Lösungsweg blieb unverändert.

**Abfragen des Listeners je gelöschtem Ordner** (SQLite, Skript im Container; Stand vor dem Review, neue Werte in der Nachbesserung unten):

| Offene Dateien | Abfragen | Dauer |
|---|---|---|
| 0 | 1 | 13 ms (erster Aufruf) |
| 1 außerhalb des Ordners | 4 | 2 ms |
| 100 außerhalb | 301 | 62 ms |
| 1 im Ordner | 8 | 30 ms |
| 100 im Ordner | 701 | 310 ms |

**IN-03: grün, kein Umbau.** Der Übergang innerhalb einer äußeren Transaktion steht nach deren Commit, und eine von der Datenbank abgelehnte Meldung kippt die äußere Transaktion nicht. Der zweite Fall war schon vor der Änderung grün, `RetriedTransaction` blieb unverändert.

## Schutz gegen falsches Beenden

- Zustand, Alter und laufende Reservierung stehen im selben UPDATE. `claimNext` und jeder Klick setzen `updated_at` neu, damit trifft das UPDATE danach keine Zeile mehr.
- Tests mit echtem `claimNext`: einmal zwischen Lesen und `toExpired`, einmal mitten im Durchgang des CleanupJob. Der Zustand bleibt analyzing, die neue Kennung verlängert die Reservierung weiter, der Arbeitsplatz gehört ihr.
- Erlaubt ist nur der Übergang aus genau dem gelesenen Zustand.
- Eine fertige Kopie, deren PublishJob noch auf cron wartet, bekommt einmalig einen Tag mehr. Beide Reihenfolgen sind mit der echten Jobliste getestet.

## Route claim-purge

`POST /ocs/v2.php/apps/pii_redaction/api/v1/queue/claim-purge`, Attribute und Aufruferprüfung wie `claim`, Antwort aus demselben Code. Ohne Löschauftrag kommt ein leeres Objekt. 403 bei fünf fremden Aufrufern: andere ExApp, keine App-ID, die PHP-App selbst, App-ID in anderer Schreibweise, App-ID mit Anhang. Analyse, Freigabe und abgelaufene Analyse werden nie ausgegeben, der Löschauftrag läuft auch neben einem belegten Arbeitsplatz.

## Läufe

| Lauf | Ergebnis | Exit |
|---|---|---|
| Task 1 rot, 187 Tests | 11 Fehlschläge | 1 |
| Task 1 grün, 187 Tests | 3000 Zusicherungen | 0 |
| Task 2 rot, 103 Tests | 13 Fehler | 2 |
| Task 2 grün, 103 Tests | 1443 Zusicherungen | 0 |
| Task 3 rot, 247 Tests | 76 Fehler, 5 Fehlschläge | 2 |
| Task 3 grün, 247 Tests | 4052 Zusicherungen | 0 |
| **SQLite, volle Suite nach frischer Installation** | 625 Tests, 7577 Zusicherungen, keiner übersprungen | 0 |
| **MariaDB 11.8.9, volle Suite** | 625 Tests, 7575 Zusicherungen, 1 übersprungen | 0 |
| **PostgreSQL 17.12, volle Suite** | 625 Tests, 7575 Zusicherungen, 1 übersprungen | 0 |
| Python-Gates (php_gates, php_schema, workflows) | 172 bestanden | 0 |
| weitere Python-Tests, die php/ lesen | 139 bestanden | 0 |
| `php -l` über lib und tests | keine Fehler | 0 |

Der übersprungene Test (`Holding a job writes its row`) stammt aus 04-40 und gilt nur für SQLite, dort läuft er. Die drei vollen Läufe liefen auf dem Endstand 460071c. Der erste Lauf auf PostgreSQL war rot (3 Fehler, 1 Fehlschlag, Exit 2), siehe Abweichung 4.

## Mutanten

24 Mutanten, alle rot, darunter die 16 aus dem Plan. Jeder wurde danach zurückgesetzt und mit `git diff --exit-code` geprüft.

| Task | Mutant | Rot |
|---|---|---|
| 1 | Ordnerzweig auch für Schreibereignisse | 2 |
| 1 | Vergleich des Einhängepunkts weg | 2 |
| 1 | Pfadvergleich ohne Schrägstrich | 1 |
| 1 | frühes Ende bei leerer Abfrage weg | 1 |
| 1 | Freigabe mit der gelesenen Kennung | 1 |
| 1, zusätzlich | verspätetes Ende gibt fremde Kennung frei | 1 |
| 1, zusätzlich | Statuswechsel schreibt die Reservierung mit | 1 |
| 2 | Route fällt auf den normalen Abruf zurück | 3 |
| 2 | Aufruferprüfung weg | 5 |
| 3 | "noch fällig" im UPDATE weg | 2, genau die beiden Fälle mit der Neuausgabe |
| 3 | Frist eine Sekunde später | 22 |
| 3 | Frist eine Sekunde früher | 8 |
| 3 | beendete Aufträge mitgenommen | 5 |
| 3 | submitted ausgenommen | 1 |
| 3 | Übergang aus jedem offenen Zustand | 2 |
| 3 | Schonfrist weg | 5 |
| 3 | Blättern bricht nach dem ersten Fehler ab | 1 |
| 3 | zweites Bestätigen setzt updated_at | 1 |
| 3 | Eintrag in info.xml weg (eigene frische Installation) | 1 |
| 3, zusätzlich | Aufgabe mit laufender Reservierung fällig | 1 |
| 3, zusätzlich | Schonfrist immer wieder | 1 |
| 3, zusätzlich | Schonfrist für jeden Zustand | 1 |
| 3, zusätzlich | Bestätigen ohne Prüfung des Zustands | 1 |
| 3, zusätzlich | Bestätigen setzt updated_at nie | 1 |

Den fehlenden Schrägstrich fängt nur der Test mit nachgebildeten Ordnern: Der echte Server filtert in `getById` selbst schon richtig.

## Abweichungen vom Plan

1. **GD mit FreeType im Testcontainer (Regel 3).** Ohne FreeType scheitert das Anlegen echter Nutzer am Avatar. GD im Container neu gebaut, kein Produktcode betroffen.
2. **Laufende Reservierung ist nie fällig (Regel 2).** Zusätzliche Bedingung in `due()`, damit auch ein erreichtes `expires_at` keine laufende Aufgabe beendet. Mit Test und Mutant.
3. **MariaDB und PostgreSQL schon hier, aber nicht mit den CI-Abbildern.** Der Plan sieht sie erst in 04-45 vor. Für einen zweiten Container blieb das Speichertor zu (4362128 KiB nach dem Leeren des Dateicaches), deshalb wurde keiner gestartet. Beide liefen nacheinander als Debian-Pakete im schon laufenden Container, innerhalb seiner Grenze von 2 GiB.
4. **Testhelfer mit leerer Kennung (Regel 1).** PostgreSQL lehnte sie ab, SQLite und MariaDB nicht. Der Test nimmt jetzt die echte Zeile der Jobliste (460071c), die drei betroffenen Mutanten liefen danach erneut und sind rot.
5. **STATE, ROADMAP, REQUIREMENTS und WINDOWS.md** bleiben unverändert, sie schreibt die Hauptsitzung.

## Docker

- Tor: um 12:43 zu (4638548 KiB, auch nach dem Leeren des Dateicaches), offen um 13:01:17 mit 6302756 KiB, kein laufender Container, 5125 MB verfügbar in der Docker-VM, 48 GB frei auf C:
- Bind-Mount laut `docker inspect`: `C:\Users\Student\nextcloud-pii-redaction\.claude\worktrees\phase04-p43\php` nach `/work/server/apps/pii_redaction`
- sha256 der gerade angelegten `OriginalGoneTest.php` außen und im Container gleich: `e66b5117c796c1c6ac0615220d83a151605276b3f9cee6efdec1b94e40ec617f`
- `pii-0443-php` ist entfernt, kein Container, Netz oder Abbild `pii-0443-*` übrig, fremde Container nicht angefasst. `occ app:remove` lief nie.

## Hinweis für Installationen

Der Server liest `background-jobs` nur bei Installation oder Versionswechsel. Eine vorhandene Testinstanz mit 0.1.0 kennt den CleanupJob nach `occ app:disable` und `occ app:enable`, eine frische Installation ist nicht nötig (gemessen, IN-06). Nie `occ app:remove` bei eingehängtem Ordner, es löscht den Ordner.

## Restrisiken

- **PublishJob, der gerade läuft:** Der Server entfernt seine Zeile vor dem Lauf, `has()` sieht sie dann nicht mehr. Startet nach langem Stillstand zugleich der CleanupJob in einem zweiten Prozess, bekommt die Kopie keine Schonfrist. Der bedingte Statuswechsel und das Zurücknehmen der Kopie aus 04-40 verhindern dann eine Kopie neben einem beendeten Auftrag, der Nutzer müsste aber neu starten. An 04-44 weitergegeben.
- **Weitere Nutzer in einem Prozess:** Der Server sendet Dateiereignisse nur für den ersten Nutzer, den ein Prozess einrichtet (im Quelltext gelesen, nicht als Test). Löscht ein Programm nacheinander bei mehreren Nutzern, greift nur die Frist.
- **Gate-Regel 21** (leerer Abruf liest nur) deckt `claim-purge` in `backend/tests/test_php_gates.py` noch nicht ab. Der PHPUnit-Fall dafür ist da, die Python-Datei gehört nicht zu diesem Plan.
- **Verstellte Uhr (IN-07):** Springt die Uhr des Servers um mehr als 14 Tage vor, enden alle offenen Aufträge auf einmal. Lief sie zeitweise vor, halten `updated_at` und `lease_until` aus der Zukunft einen Auftrag und unter Umständen den Arbeitsplatz bis zu diesem Zeitpunkt fest.
- T-04-145 bleibt nach entzogener Freigabe wie entschieden: Die Zwischendaten liegen bis zur Frist. Bei einem gelöschten Nutzer enden Aufträge auf Dateien, die mit dem Konto verschwinden, mit dem nächsten Lauf des CleanupJob, auch die Aufträge anderer Nutzer auf diese Dateien. Seine Aufträge auf fremde Dateien enden erst mit der Frist. **Abweichung vom Owner-Entscheid ("nur die Frist"):** strenger, die Zwischendaten gehen früher. Dem Owner am 26.12.2026 genannt.
- **Nur teilweise gelungenes Löschen (N-IN-01):** Meldet der Server das Löschen als gescheitert, sind aber einzelne Dateien schon weg, endet ihr Auftrag erst, wenn sie auch im Dateicache fehlen, spätestens mit der Frist.
- **Externer Speicher:** Verschwindet dort eine Datei außerhalb von Nextcloud, endet ihr Auftrag erst nach dem nächsten Scan. Hinterlässt ein ausgehängtes Laufwerk einen leeren Ordner und läuft dann ein Scan, enden die Aufträge ebenfalls als "Datei gelöscht", obwohl die Dateien wiederkommen können. Verloren wären sie ohnehin, die Dateien bekommen neue IDs.
- **Verteilter Dateicache:** Dauert das Verschieben zwischen zwei Shards länger als zwei Sekunden, kann der CleanupJob den Auftrag beenden (gelesen, nicht gemessen).

## Nicht geprüft

- Nextcloud 33 und 35, die CI-Abbilder von MariaDB und PostgreSQL, CI-Lauf (kein Push)
- Zusammenspiel mit dem Backend aus 04-42, das `claim-purge` aufruft
- echter cron-Lauf über mehrere Stunden; der Durchgang lief über `start()` mit der echten Jobliste
- zwei gleichzeitige Prozesse für Neuausgabe gegen Ablauf; der Test verschränkt beide Schritte in einem Prozess
- Löschen im Browser über HTTP; gemessen ist die WebDAV-Klasse des Servers, ohne HTTP-Aufruf

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Bedrohungsmodells. Die neue Route ist T-04-144, der CleanupJob T-04-141 und T-04-143.

## Commits

| Commit | Inhalt |
|---|---|
| a698a41 | Task 1, Tests rot |
| f877a00 | Task 1, Ordnerzweig und Freigabe des Arbeitsplatzes |
| e37be6d | Task 2, Tests rot |
| 23726b9 | Task 2, Route claim-purge |
| 14196dc | Task 3, Tests rot |
| 6ccd417 | Task 3, CleanupJob, Frist, Bestätigen der Hinweise |
| 460071c | Testhelfer mit echter Kennung des PublishJob |

## Self-Check: PASSED

Alle genannten Dateien und die sieben Commits sind vorhanden, die drei vollen Läufe enden mit `EXIT 0`.

## Nachbesserung nach dem Code-Review

Der Text oben beschreibt den Stand vor dem Review, außer wo er auf diesen Abschnitt verweist. Endstand des Codes: 86bb349.

| Fund | Ergebnis | Commit |
|---|---|---|
| WR-01 | behoben: Aufträge enden erst, wenn die Datei wirklich weg ist, nicht schon bei der Ankündigung. Ein gescheitertes oder abgebrochenes Löschen beendet keinen Auftrag. | rot dfe9e9d, 56ef6f4 |
| IN-01 | behoben: Suche in Blöcken über `IFileAccess::getByFileIds` | 56ef6f4 |
| IN-03 | behoben: Ein Auftrag, der während seines Abrufs endet, startet keinen anderen | 86bb349 |
| IN-04 | behoben: Ein abgelehnter Ablauf gibt keinen Platz frei | 86bb349 |
| IN-05 | behoben: Die Prüfseite wartet auf den Zustand, bevor sie einen zweiten Versuch empfiehlt | rot 5a15495, 7292edb |
| IN-06 | Hinweis für Installationen oben berichtigt | |
| IN-07 | als Restrisiko aufgenommen | |
| IN-08 | behoben: Kommentare und zwei fehlende Tests | dfe9e9d, 56ef6f4, 86bb349 |
| IN-02, WR-02 | nicht hier: 04-42 und 04-44 | |

### Messungen

- **Ereignisse** (Server 34.0.7.2, SQLite): Ankündigung und Vollzug kommen für Ordner und Datei immer beide, mit und ohne Papierkorb, und erreichen dieselbe Listener-Instanz. Der Knoten des zweiten Ereignisses ist immer ein `NonExistingFile`, verlässlich ist daran nur der Pfad.
- **Team-Ordner** (groupfolders 22.0.6): Ein gelöschter Unterordner beendet die Aufträge darin. Für den ganzen Team-Ordner stand hier dasselbe, das war falsch: `occ groupfolders:delete` sendet kein Ereignis, die Aufträge blieben offen. Berichtigt und behoben im Abschnitt "Zweite Nachbesserung".
- **IN-06:** Neue Dateien über 0.1.0 gelegt: CleanupJob nicht eingetragen, nach `occ upgrade` ohne neue Version auch nicht, nach `occ app:disable` und `occ app:enable` einmal.

| Offene Dateien | Abfragen |
|---|---|
| 0 | 1 |
| 1 oder 100 außerhalb des Ordners | 2 |
| 1100 außerhalb | 3 |
| 1 im Ordner | 6 |
| 100 im Ordner | 402 |

### Läufe

| Lauf | Ergebnis | Exit |
|---|---|---|
| betroffene Tests vor dem Fix | 288 Tests, 21 Fehler, 7 Fehlschläge (20 Fehler nur wegen des neuen Konstruktors) | 2 |
| betroffene Tests nach dem Fix | 288 Tests, 4235 Zusicherungen | 0 |
| SQLite, volle Suite | 643 Tests, 7851 Zusicherungen, 0 übersprungen | 0 |
| MariaDB, volle Suite | 643 Tests, 7849 Zusicherungen, 1 übersprungen | 0 |
| PostgreSQL, volle Suite | 643 Tests, 7849 Zusicherungen, 1 übersprungen | 0 |
| Python-Gates (php_gates, php_schema, workflows) | 172 bestanden | 0 |
| weitere Python-Tests, die php/ lesen | 170 bestanden | 0 |
| Bundle im Browser mit gefälschten Antworten (IN-05) | vorher 5 von 8 rot, danach 8 von 8 grün | |

- **Mutanten:** 35 von 35 rot, jeder zurückgesetzt, danach `git diff --exit-code` ohne Befund. Dazu 5 von 5 Mutanten der Oberfläche.
- **Tests:** 643 statt 625. Drei Testmethoden aus 460071c gibt es so nicht mehr: `testADeletedFileIsAnnouncedOnceAndEndsItsJob` läuft jetzt mit und ohne Papierkorb, `testAFileOfAMountBelowTheFolderStays` und `testAFileThatCannotBeLookedUpKeepsNothingElseOpen` sind durch `testAFileOfAnotherStorageStays` und `testAFileCacheThatFailsStopsNoDeletion` ersetzt, weil die Suche nicht mehr Datei für Datei läuft.
- **Speicher:** Frage des Koordinators vom 26.12.2026: "Darf der PII-Agent die PHP-Testcontainer für 04-43 und 04-44 auf deinem Rechner schon ab 4 GB freiem Speicher starten, mit höchstens 2 GB für den Container?", Antwort laut Koordinator: "ja". Der Schlusslauf startete bei 5031084 KiB frei, tiefster Wert danach 3670820 KiB. Abbruchgrenze 1572864 KiB nie erreicht.
- **Nicht geprüft:** `review.spec.ts` (Block `hinweise-abgelaufen-409`) ist nur typgeprüft, ein Lauf braucht den Browser-Stack mit App-Abbild. Das unabhängige Review dieser Nachbesserung steht im nächsten Abschnitt.

### Self-Check der Nachbesserung: PASSED

Commits 5a15495, 7292edb, dfe9e9d, 56ef6f4 und 86bb349 vorhanden, die drei vollen Läufe enden mit `EXIT 0`, Arbeitsbaum danach sauber.

## Zweite Nachbesserung nach dem zweiten Review

Das unabhängige Review von 77a6968..4f0c75e fand nichts Kritisches, eine Warnung und drei Hinweise. Die sechs Funde der ersten Runde hat es als behoben bestätigt. Endstand des Codes: 4ebdbfa.

| Fund | Ergebnis | Commit |
|---|---|---|
| N-WR-01 | behoben: Der stündliche CleanupJob beendet jeden offenen Auftrag, dessen Original nicht mehr im Dateicache steht, mit original_deleted und ohne Benachrichtigung. Zu gelöschten Nutzern siehe Restrisiken. | rot ea63f6f, f9d8cdf, 4ebdbfa |
| N-IN-01 | als Restrisiko aufgenommen | |
| N-IN-02 | behoben: Ein dem Dateicache unbekannter Ordner steht im Protokoll, der Fang je Datei hat wieder einen Test | ea63f6f, f9d8cdf |
| N-IN-03 | behoben: Auch in der Rückfrage zur Signatur wird ein gescheiterter Abruf wiederholt | rot ea63f6f, a67fd82 |

Ohne vollständige Antwort des Dateicaches endet nichts: Wirft eine der Abfragen, bleiben alle Aufträge offen, und die Frist läuft normal weiter. `getByFileIds` ist in stable33, stable34 und stable35 gleich gebaut (gelesen).

### Messung am echten Server (34.0.7.2, SQLite, groupfolders 22.0.6)

| Schritt | Aufträge im Team-Ordner | Auftrag auf eigene Datei |
|---|---|---|
| `occ groupfolders:delete` | beide queued | queued |
| nächster Lauf des CleanupJob | beide cancelled, original_deleted | queued |

Externer Speicher (files_external, lokal): berichtigt im Abschnitt "Dritte Nachbesserung", die erste Messung zeigte nicht, ob der Scan lief.

### Läufe

| Lauf | Ergebnis | Exit |
|---|---|---|
| betroffene Tests vor dem Fix | 92 Tests, 14 Fehlschläge, alle an der Zusicherung | 1 |
| SQLite, volle Suite | 665 Tests, 8185 Zusicherungen, 0 übersprungen | 0 |
| MariaDB, volle Suite | 665 Tests, 8183 Zusicherungen, 1 übersprungen | 0 |
| PostgreSQL, volle Suite | 665 Tests, 8183 Zusicherungen, 1 übersprungen | 0 |
| Python-Tests, die php/ oder ci/ lesen | 481 bestanden | 0 |
| Prüfseite im Browser, gefälschte Antworten, Rückfrage | vorher 2 von 3 rot, danach 3 von 3 grün | |
| Prüfseite im Browser, die acht Fälle der ersten Runde | 8 von 8 grün | |

- **Mutanten:** 15 von 15 rot, jeder zurückgesetzt. `n1-lesefehler-stoppt` überlebte zuerst, der Test dafür kam mit 4ebdbfa dazu.
- **Speicher:** Start bei 5436152 KiB frei, tiefster Wert 3963396 KiB.
- **Nicht geprüft:** Nextcloud 33 und 35 im Lauf, Objektspeicher, `review.spec.ts` im Browser-Stack (nur typgeprüft).

## Dritte Nachbesserung nach der Kurzprüfung

Geprüft wurde 4f0c75e..f86c743: nichts Kritisches, eine Warnung, drei Hinweise. Endstand des Codes: 881fcca.

| Fund | Ergebnis | Commit |
|---|---|---|
| N2-WR-01 | Aussage zu gelöschten Nutzern berichtigt, zwei Tests mit fremder Datei | dd5e636 |
| N2-IN-01 | behoben: Ein Auftrag endet erst, wenn die Datei zweimal fehlt, beim zweiten Mal nach zwei Sekunden und in einer Transaktion (dann fragt der Server die primäre Datenbank) | rot dd5e636, 8541997 |
| N2-IN-02 | neu gemessen, siehe unten, Restrisiken berichtigt | |
| N2-IN-03 | behoben: Eine Antwort, die vor einer Aktion des Nutzers angefragt wurde, ändert den Zustand nicht mehr | 881fcca |

**Externer Speicher**, mit sichtbarer Ausgabe von `occ files:scan`:

| Lage | Auftrag |
|---|---|
| Ordner des Speichers fehlt, Scan | bleibt offen |
| Datei fehlt, noch kein Scan | bleibt offen |
| Datei fehlt, nach dem Scan | cancelled, original_deleted |
| leerer Ordner statt des Speichers, nach dem Scan | cancelled, original_deleted |

| Lauf | Ergebnis | Exit |
|---|---|---|
| CleanupJobTest vor dem Fix | 51 Tests, 3 Fehlschläge an der Zusicherung | 1 |
| SQLite, volle Suite | 671 Tests, 8279 Zusicherungen, 0 übersprungen | 0 |
| MariaDB, volle Suite | 671 Tests, 8277 Zusicherungen, 1 übersprungen | 0 |
| PostgreSQL, volle Suite | 671 Tests, 8277 Zusicherungen, 1 übersprungen | 0 |
| Python-Tests, die php/ oder ci/ lesen | 481 bestanden | 0 |
| Prüfseite im Browser, gefälschte Antworten | vorher 1 von 4 rot, danach 4 von 4 grün, die acht älteren Fälle 8 von 8 grün | |

- **Mutanten:** 4 von 5 rot, jeder zurückgesetzt. `n3-immer-zweimal` überlebt: Ohne fehlende Datei wartet der Lauf dann zwei Sekunden unnötig, das Ergebnis bleibt gleich.
- Die drei vollen Läufe liefen gleichzeitig im selben Container, je mit eigener Datenbank und eigenem Datenordner. Tiefster freier Speicher 4184616 KiB.
- **Nicht geprüft:** verteilter Dateicache und Replikate im Betrieb, Nextcloud 33 und 35 im Lauf, `review.spec.ts` im Browser-Stack. Der Fall der späten Antwort steht noch nicht in `review.spec.ts`.
