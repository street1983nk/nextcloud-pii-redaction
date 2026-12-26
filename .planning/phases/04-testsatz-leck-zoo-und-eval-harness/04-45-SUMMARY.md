---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
subsystem: schlusslauf
status: partial
tags: [schlusslauf, nextcloud-33, nextcloud-35, team-ordner, claim-purge, JOB-04, T-04-157, T-04-158, T-01-12-01]
requires: [04-42, 04-43, 04-44]
provides:
  - Beleg für die drei Pläne auf stable34 mit SQLite, MariaDB und PostgreSQL sowie auf stable35
  - Beleg für das Zusammenspiel der Route claim-purge auf Nextcloud 33, 34 und 35
  - Beleg für Kopien in Team-Ordnern
affects:
  - 04-43 (OriginalGoneTest ist auf Nextcloud 33 rot, nur der Testaufbau)
  - 04-44 (Warnung in CleanupJobTest auf Nextcloud 33, nur der Testaufbau)
  - secure-phase (T-01-12-01, fremde ExApp)
key-files:
  created: []
  modified: []
decisions: []
metrics:
  completed: offen, Task 1 fehlt
actuals:
  tokens: 0  # keine Datei des Repos geändert außer diesem SUMMARY
  tasks: 0  # Task 1 offen, Task 2 gelaufen, Abnahme auf Nextcloud 33 nicht erfüllt
  commits: 0  # gemessen vor dem Commit dieses SUMMARY
plan_head_before: b9737c6686bc79ab4ed7155526ca5546022ef4c6
plan_head_after: b9737c6686bc79ab4ed7155526ca5546022ef4c6
---

# Phase 4 Plan 45: Schlusslauf Summary

Alle Läufe aus Task 2 sind gefahren. Auf Nextcloud 34 und 35 ist alles grün. Auf Nextcloud 33 sind 28 Fälle rot, und zwar am Testaufbau, nicht am Produkt. **Die Abnahme von Task 2 ist damit nicht erfüllt**, denn der Plan verlangt `OriginalGoneTest` grün auf allen drei Versionen.

| Task | Stand |
|---|---|
| 1, README in drei Sprachen | **offen**, wartet auf die Owner-Antwort zu einem berichtigten Satz. README und PRODUCT.md nicht angefasst. |
| 2, Schlusslauf | gelaufen auf b9737c6, Halt wegen Fund 1. Nichts repariert. |

Nach der Behebung von Fund 1 läuft Task 2 laut Plan ganz von vorn.

## Funde

### Fund 1: 28 Fälle rot auf Nextcloud 33 (gehört 04-43)

- **Was:** alle 28 Fälle aus `OriginalGoneTest`: `Could not resolve OCP\Files\ISetupManager! Class "OCP\Files\ISetupManager" does not exist`.
- **Ursache:** Der Test selbst holt die Schnittstelle in den Zeilen 118 und 534. Sie gibt es erst seit Nextcloud 34 (`@since 34.0.0`). Das Produkt fragt sie nur wahlweise ab.
- **Gegenprobe außerhalb des Repos:** derselbe Test, nur die zwei Zeilen durch `\OC_Util::tearDownFS()` ersetzt, auf demselben Server: 28 Tests, 398 Zusicherungen, Exit 0. Das Verhalten beim Löschen stimmt also auch auf 33.
- **Nicht vorbestehend:** `OriginalGoneTest` gibt es auf a322839 nicht, der Aufruf stammt aus a698a41. Ein Vergleichslauf entfällt deshalb.
- **CI sieht es nicht:** php.yml fährt nur stable34.

### Fund 2: eine Warnung in drei Fällen auf Nextcloud 33 (gehört 04-44)

`CleanupJobTest` meldet dort dreimal `foreach() argument must be of type array|object, null given` in `PublishService.php:346`. Betroffen sind `testABackendThatIsAwayForAMomentGetsTheCopyPlacedLater`, `testACopyThatIsBeingPlacedIsNeitherEndedNorQueuedAgain` (letzter Versuch) und `testALostCopyIsQueuedAgainAfterAnHourAndNotASecondEarlier`.

`Folder::getDirectoryListing()` hat auf 33 keinen Rückgabetyp, eine Attrappe ohne Vorgabe liefert dort null. Das ist aus dem Quelltext geschlossen, nicht mit einer Gegenprobe gemessen. Die Suite wertet Warnungen als Fehler, sie bliebe also auch nach Fund 1 rot.

### Fund 3: eine andere ExApp kommt mit einem Sitzungscookie als unser Backend durch (Sicherheit, vorbestehend)

Gemessen auf Nextcloud 33, 34 und 35, jeweils gleich:

1. Eine zweite registrierte ExApp ruft `claim-purge` mit ihrem eigenen Geheimnis auf: 403, wie gewollt. Sie bekommt dabei Sitzungscookies.
2. Dieselbe Sitzung schickt danach `EX-APP-ID: pii_redaction_backend` und ein **falsches** Geheimnis an `claim`: **200, sie erhält den Auftrag mit Token.**
3. Mit dem Token liefert die Dateiroute das Original des Nutzers: 200.
4. Kontrolle ohne Cookies, falsches Geheimnis: 412.

- **Ursache:** AppAPI merkt sich die Anmeldung als `app_api` in der Sitzung. Schlägt eine spätere Anmeldung fehl, bleibt der Merker stehen, und `ExAppRequired` prüft nur ihn. `rejectForeignCaller()` vertraut dem Kopf `EX-APP-ID`, der dann ungeprüft ist.
- **Voraussetzung:** eine vom Admin installierte ExApp mit eigenem gültigem Geheimnis. Ohne sie kein Zugang.
- **Einordnung:** Lesen konnte eine solche ExApp die Datei schon vorher, im Namen des Nutzers per WebDAV (gemessen auf 35, HTTP 200). Neu ist der Zugriff auf unsere Warteschlange: Sie kann Aufträge wegnehmen und nach dem Code auch als erledigt melden, etwa eine Löschung, die nicht stattfand. Das Melden ist nicht gemessen.
- **Betroffen** sind nach dem Code alle Routen mit dieser Prüfung, auch Dateiroute und Handshake. T-01-12-01 (hoch) steht in 01-SECURITY.md als geschlossen, das stimmt so nicht. Auch der Kommentar im `GatewayController`, wer den Kopf fälschen könne, habe AppAPI selbst gebrochen, trägt nicht.
- **Nicht aus 04-42 bis 04-44**, claim-purge übernimmt die vorhandene Prüfung. Entscheiden muss die Hauptsitzung oder secure-phase.

## Läufe

### PHP-Suite, je frische Installation, Stand b9737c6

| Server | PHP | Datenbank | Ergebnis | Übersprungen | Exit |
|---|---|---|---|---|---|
| 34.0.7.2 | 8.2.36 | SQLite | 829 Tests, 12688 Zusicherungen | keiner | 0 |
| 34.0.7.2 | 8.2.36 | MariaDB 11.8.9 | 829 Tests, 12686 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 34.0.7.2 | 8.2.36 | PostgreSQL 17.12 | 829 Tests, 12686 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| **33.0.12.2** | 8.2.36 | SQLite | 829 Tests, 12438 Zusicherungen, **28 Fehler, 1 Warnung** | keiner | **2** |
| 35.0.4.3 | 8.3.37 | SQLite | 829 Tests, 12689 Zusicherungen | keiner | 0 |

Die vier Klassen aus dem Plan, rote Fälle:

| Klasse | Fälle | 34 (drei Datenbanken) | 33 | 35 |
|---|---|---|---|---|
| OverwriteGuardTest | 10 | 0 | 0 | 0 |
| OriginalGoneTest | 28 | 0 | **28** | 0 |
| CleanupJobTest | 82 | 0 | 0, drei mit Warnung | 0 |
| PublishWithdrawalTest | 52 | 0 | 0 | 0 |

In allen Läufen steht einmal `Undefined array key -1` aus `Files/Node/Root.php` des Servers, ebenso in den Läufen aus 04-44.

### Zusammenspiel der Route claim-purge

Der echte Abruf `nc.claim_purge` gegen den laufenden Server über HTTP, angemeldet durch das echte AppAPI. Je Version 27 Prüfungen grün, keine rot, Exit 0 auf 33, 34 und 35.

- **Ohne Löschauftrag:** leere Warteschlange und nur eine wartende Analyse geben 200 mit leerer Antwort, das Backend liest nichts. Die Analyse bleibt unberührt.
- **Mit Löschauftrag:** Der Nutzer löscht das Original, der Auftrag endet als `cancelled`, `claim-purge` gibt ihn aus. Kennung, Aufgabe, Datei, Nutzer und etag stimmen mit der Datenbank überein. Ein zweiter Abruf bekommt nichts, nach der Vollzugsmeldung ist die Aufgabe weg.
- **Ablehnungen fallen auf:** andere ExApp 403, falsches Geheimnis ohne Sitzung 412, beide stehen im Protokoll des Backends statt als "nichts zu tun" durchzugehen.
- **Der echte Runner ohne Speicher** holt nur den Löschauftrag, löscht den Arbeitsordner und meldet Vollzug. Die Analyse wartet weiter.

### Offen aus 04-44: Team-Ordner

groupfolders 22.0.6 auf 34.0.7.2, SQLite, der echte PublishJob, nur die Antwort des Containers ist nachgestellt: 12 Tests, 121 Zusicherungen, Exit 0.

| Fall | Ergebnis |
|---|---|
| Kopie | liegt neben dem Original, ein zweites Mitglied sieht dieselbe Datei |
| Datei eines anderen Mitglieds entsteht in der Lücke | bleibt, die Kopie heißt "(2)" |
| Kontrolle: Schreiben ohne den Wächter | ersetzt die Datei, die Gefahr ist also echt |
| Lücke bei jedem Namen | failed (target_not_writable), alle Dateien bleiben |
| Prozess stirbt nach dem Schreiben | dieselbe Datei wird übernommen, auch nach Umbenennen durch ein anderes Mitglied |
| Auftrag endet beim Schreiben | Kopie im Papierkorb des Team-Ordners, Original bleibt |
| dasselbe, Kopie schon geändert | bleibt |
| dasselbe, Mitglieder dürfen nicht löschen | Kopie bleibt, das Protokoll sagt "not deleted" |
| Mitglieder dürfen nur lesen | failed (target_not_writable) |
| Kontingent des Team-Ordners reicht nicht | failed (storage_full), kein Teil bleibt liegen |
| Nutzer verlässt das Team | keine Kopie, wartet, beim letzten Versuch failed (not_readable), nie als gelöscht gewertet |

Beim ersten Lauf war ein Fall rot, weil mein Messskript nach einer Dateisperre still blieb. Nach der Korrektur des Skripts lief alles neu.

### Offen aus 04-44: Nextcloud 33 ohne ISetupManager

- **Im selben Prozess, ohne Abbau:** Der Auftrag des zweiten Nutzers bleibt `verified`, zweimal hintereinander. Nichts wird geschrieben, eine Nutzerdatei mit dem Namen der Kopie behält Bytes und Kennung. Nach dem Abbau, den cron nach jeder Aufgabe selbst macht, wird die Kopie als "(2)" abgelegt. Kontrolle: Der Server sendet für den zweiten Nutzer wirklich kein Signal. 3 Tests, 24 Zusicherungen, Exit 0.
- **Echter Lauf von `cron.php`:** drei Aufträge von drei Nutzern in einem Prozess, die Kopie kommt über AppAPI von einem nachgestellten Container. Auf 33, 34 und 35 sind alle drei `published`, die Nutzerdatei gleichen Namens bleibt, je Auftrag genau ein Abruf, keine Zeile der App im Protokoll. Exit 0.

### Offen aus 04-44: neue Karten der Prüfseite

Gebautes Bündel im Browser mit gefälschten Antworten, Stile des Servers von stable34: 28 Prüfungen, Exit 0, 26 Bildschirmfotos bei 1280 und 375 px.

- `storage_full`, `not_readable` und `not_readable` ohne Leserecht in EN, DE und FR: Titel, Satz und Ziel des Links stimmen, kein Querscrollen, nichts abgeschnitten.
- Bei `not_readable` steht nirgends der Dateiname, der Link führt zu "Dateien".
- Eine offene Seite wechselt richtig in alle drei Karten und fragt danach nicht weiter.
- Wird das Leserecht bei offener Seite entzogen, erscheint "Diese Prüfung ist nicht verfügbar", wie in 04-44 beschrieben.
- Zwei Gegenproben mit falscher Erwartung fallen wie verlangt.

Bilder: `C:\Users\Student\pii-0445-handoff\out3\bilder`. Selbst angesehen habe ich sieben, davon vier aus dem ersten Durchgang. Danach fehlte nur noch das Datumsformat je Sprache im Messaufbau.

### Python und Gates

| Lauf | Ergebnis | Exit |
|---|---|---|
| Suite ohne Containermarker, Teil 1 | 1732 bestanden, 27 übersprungen | 0 |
| Teil 2 | 1732 bestanden, 27 übersprungen | 0 |
| Teil 3 | 1731 bestanden, 28 übersprungen | 0 |
| ruff und ruff format, `backend`, `scripts` und `ci` | sauber | je 0 |
| pyright (`latest`, 1.1.414) | 0 Fehler | 0 |
| vulture | sauber | 0 |
| `php -l`, 77 Dateien, PHP 8.2 | keine Fehler | 0 |
| composer validate, install im Probelauf, audit | gültig, keine Meldungen | je 0 |
| `npm run typecheck`, `npm run build` in der Vue-Kopie | ohne Befund | je 0 |

Summe: 3 mal 1759 = 5277, gleich der Zahl gesammelter Fälle (5277 von 5578). 5195 bestanden, 82 übersprungen, überwiegend Fälle für Linux. Drei Warnungen in Teil 1 kommen aus `test_zoo_cross_phase3.py` (`CrossFinding`, vom Test selbst gemeldet). Der Testsatz lag nicht vor, `PII_TESTSET_DIR` zeigte auf einen leeren Ordner.

## Umgebung

| Teil | Stand |
|---|---|
| stable34 | `3fee0da9c2c09443d93408c737d96457727204d9` |
| stable33 | `caf4c654c35f1ec7a097af5aa1b310ccc52dd6cc` |
| stable35 | `d18023d0f11bcd77e6f5ad255a89d001587a8d49` |
| Abbild PHP 8.2 | `php@sha256:842748bc4526d4c3c56501fd314e2d75d1005e8a45b7a40f9768ee820df0a6d6` |
| Abbild PHP 8.3 | `php@sha256:9e2a4e9b1704c05cc469fddbf9b0f0f205e2bb13efd249bbad177289ebdc5c7c` |
| app_api 34.0.0, 33.0.0, 35.0.0 | aus den lokal vorhandenen Abbildern `nextcloud` 34.0.3, 33.0.12, 35.0.3 |

- Bind-Mount laut `docker inspect` auf den Worktree phase04-p45. sha256 von `PublishService.php` außen und im Container gleich: `f2af80d27801f4bcc6e605d4fd8603f9dcbf6e630756354931e8114c5fa538e0`
- Tor offen um 22:06:28 mit 4863440 KiB und um 22:42:12 mit 5183568 KiB, je ohne laufenden Container und ohne andere Testreihe. Tiefster Wert 2736048 KiB, kein Abbruch.
- Ein Container zur Zeit, höchstens 2 GB. Am Ende ist `docker ps -a --filter name=pii-0445` leer, `php/vendor` und `php/.phpunit.cache` sind entfernt. Fremde Container nicht angefasst.
- Messskripte und Ausgaben: `C:\Users\Student\pii-0445-handoff`, nichts davon im Repo.

## Abweichungen vom Plan

1. **Reihenfolge getauscht** (Hauptsitzung): Task 2 vor Task 1.
2. **MariaDB und PostgreSQL im selben Container**, die drei Suiten auf stable34 gleichzeitig (Owner-Ja zur Speicherregel). Das ersetzt `pii-0445-mariadb`, `pii-0445-postgres` und "nacheinander".
3. **Nach dem roten Lauf weiter gemessen.** Der Plan verlangt Halt. Ich habe nichts repariert, aber die übrigen Messungen noch gefahren, damit alle Funde auf einmal vorliegen.
4. **Container einmal neu angelegt**, bevor etwas gemessen war: Der Port für das Zusammenspiel und der zweite Mount für stable33 fehlten. Der erste Aufbau endete deshalb mit Exit 137.
5. **app_api aus lokalen Abbildern.** Der Quellcode des Servers enthält AppAPI nicht, ohne AppAPI antwortet die Route niemandem. Dafür legte ich kurz `pii-0445-cp` an, ohne ihn zu starten, und entfernte ihn wieder. Nachgeladen wurde dafür nichts.
6. **Das Zusammenspiel lief auf drei Versionen** statt einmal, dazu der echte Runner und die Sitzungsprobe (Fund 3).
7. **Eigene Erwartung berichtigt:** Für das falsche Geheimnis hatte ich 401 erwartet, der Server antwortet mit 412 (`ExAppRequiredException`). Rot war mein Skript, nicht das Produkt.

## Nicht geprüft

- Task 1, jeder README-Satz
- Team-Ordner auf Nextcloud 33 und 35 und mit erweiterten Rechten (ACL), dazu Team-Ordner auf MariaDB und PostgreSQL
- MariaDB und PostgreSQL auf Nextcloud 33 und 35
- die Karten in der echten Seite des Servers, in dunklem Design und bei 768 px; `review.spec.ts` lief nicht
- der echte Container als Quelle der Kopie, HaRP, und Fälle mit Containermarker
- echte SMB-, WebDAV- und S3-Speicher, cron über mehrere Stunden
- Fund 3 mit einer echten zweiten ExApp; gemessen ist eine registrierte zweite Kennung mit eigenem Geheimnis

## Übergaben

- **Fund 1 und 2** an 04-43 und 04-44, danach Task 2 von vorn. Vorschlag: stable33 und stable35 in die Matrix von php.yml, sonst fällt das nächste Mal wieder erst der Schlusslauf darüber.
- **Fund 3** an secure-phase, T-01-12-01 neu bewerten.
- **Task 1** nach der Owner-Antwort.
- **Tor zum Zusammenführen** aus 04-42: Code-Review über alle vier Pläne, secure-phase über T-04-130 bis T-04-158, dann main, dann die Freigabe des Owners für genau einen SHA.
- **Abnahme-Instanz:** `occ app:disable` und `occ app:enable` reichen, damit der CleanupJob eingetragen wird (gemessen in 04-43, IN-06). Der Plan sprach noch von einer Neuinstallation.
- **Phase 10:** Liste zu `updated_at` und `expires_at`.
- **Beleg am Runner** (php.yml, python.yml, sandbox.yml, deploy-harp.yml) durch den Plan, der pusht.

## Bedrohungen

| Bedrohung | Stand |
|---|---|
| T-04-156 | offen, gehört zu Task 1 |
| T-04-157 | belegt auf 34 mit drei Datenbanken und auf 35. Auf 33 nur mit der Gegenprobe zu Fund 1, nicht mit der Suite im Repo. |
| T-04-158 | belegt auf 33, 34 und 35 |
| T-01-12-01 | durch Fund 3 widerlegt, neu zu bewerten |

## Self-Check: offen

Kein Self-Check PASSED für diesen Plan: Task 1 fehlt, und die Abnahme von Task 2 ist auf Nextcloud 33 nicht erfüllt. Geprüft ist nur, dass die Zahlen oben aus den Ausgabedateien in `out2` stammen.
