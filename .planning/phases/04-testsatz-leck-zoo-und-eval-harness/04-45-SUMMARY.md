---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
subsystem: schlusslauf
status: partial
tags: [schlusslauf, nextcloud-33, nextcloud-35, team-ordner, claim-purge, sicherheit, JOB-04, T-04-157, T-04-158, T-01-12-01]
requires: [04-42, 04-43, 04-44]
provides:
  - Beleg für die drei Pläne auf Nextcloud 33, 34 und 35, auf 34 mit SQLite, MariaDB und PostgreSQL
  - Eine gemeinsame Aufruferprüfung für alle sechs Container-Routen, die nur selbst angemeldete Anfragen durchlässt
  - php.yml fährt die PHP-Suite auch auf Nextcloud 33 und 35
  - Beleg für Kopien in Team-Ordnern
affects:
  - secure-phase (T-01-12-01 neu bewerten, T-01-18-05 verweist darauf)
key-files:
  created:
    - php/lib/Controller/BackendOnly.php
  modified:
    - php/lib/Controller/QueueController.php
    - php/lib/Controller/GatewayController.php
    - php/lib/Controller/HandshakeController.php
    - backend/src/pii_redaction_backend/nc.py
    - backend/tests/test_nc.py
    - backend/tests/test_php_gates.py
    - backend/tests/test_workflows.py
    - php/tests/Unit/QueueControllerTest.php
    - php/tests/Unit/GatewayControllerTest.php
    - php/tests/Unit/HandshakeControllerTest.php
    - php/tests/Unit/JobServiceFactory.php
    - php/tests/Unit/OriginalGoneTest.php
    - .github/workflows/php.yml
decisions:
  - Die Container-Routen lehnen jede Anfrage mit Cookie ab, das Backend behält keine Cookies mehr
metrics:
  completed: offen, Task 1 fehlt
actuals:
  tokens: 9961  # Zeichen durch 4 über den Diff ohne .planning
  tasks: 1  # Task 2; Task 1 offen
  commits: 6  # gemessen: git rev-list --count b9737c6..HEAD, vor dem Commit dieses Standes
plan_head_before: b9737c6686bc79ab4ed7155526ca5546022ef4c6
plan_head_after: 704b7adb032d1fb57f2c7330e0469b1903e95871
---

# Phase 4 Plan 45: Schlusslauf Summary

Der erste Schlusslauf brachte drei Funde. Alle drei sind behoben, danach lief Task 2 ganz von vorn auf 704b7ad: **grün auf Nextcloud 33, 34 und 35.**

| Task | Stand |
|---|---|
| 1, README in drei Sprachen | **offen**, wartet auf die Owner-Antwort zu einem berichtigten Satz. README und PRODUCT.md nicht angefasst. |
| 2, Schlusslauf | erfüllt auf 704b7ad. Die Karten im Browser stammen aus dem ersten Lauf, `php/src` ist seither unverändert. |

| Commit | Inhalt |
|---|---|
| 64f1887 | Stand nach dem ersten Lauf |
| 2114bf4 | Fund 3, Tests, absichtlich rot |
| d94e4a9 | Fund 3, Behebung |
| d060d22 | Fund 2, Attrappe |
| 251a88b | Fund 1, Testaufbau |
| 704b7ad | php.yml mit Nextcloud 33 und 35 |

## Fund 3: eine andere ExApp kam als unser Backend durch (Sicherheit, vorbestehend)

### Was war

Eine zweite registrierte ExApp meldet sich mit eigenem Geheimnis an und behält die Sitzung. Danach schickt sie die Kennung unseres Backends und irgendein Geheimnis. AppAPI lehnt diese zweite Anmeldung ab, der Merker `app_api` der ersten bleibt aber in der Sitzung, und `ExAppRequired` prüft nur ihn. `rejectForeignCaller()` verglich nur den Kopf `EX-APP-ID`, und den schreibt der Aufrufer selbst.

Voraussetzung ist eine vom Admin installierte ExApp mit gültigem Geheimnis. Dateien lesen kann eine solche ExApp auch so, im Namen des Nutzers per WebDAV (auf 33, 34 und 35 gemessen, HTTP 200, so ist AppAPI gebaut). Neu waren der Zugriff auf unsere Warteschlange und falsche Meldungen.

### Gemessen am echten Server

Jede Route einzeln, auf 33, 34 und 35 gleich, mit falschem Geheimnis und mit dem richtigen Geheimnis der fremden ExApp:

| Route | vorher, mit Sitzung | nachher, mit Sitzung | ohne Cookie |
|---|---|---|---|
| Handshake | 200 | 403 | 412 |
| claim, claim-purge | 200, Auftrag mit Token | 403, kein Token | 412 |
| Datei | 200, Original gelesen | 403 | 412 |
| progress | 200 | 403, Auftrag unverändert | 412 |
| **ack** (vorher ungemessen) | **200, Auftrag beendet** | 403, Auftrag unverändert | 412 |

Nachher bekam der Angreifer für Datei, progress und ack ein echtes Token gestellt, die Ablehnung kommt also nicht vom Token. Die Bremse gegen Rateversuche war für die Messung aus.

**Kontrolle:** Das echte Backend arbeitet drei Aufträge nacheinander mit demselben Client ab, je Runde Handshake, claim, Datei, progress, ack und Aufräumen: 21 Anfragen, alle 200, nie ein Cookie. Dazu der echte Runner wie im ersten Lauf.

### Gewählter Weg und Grund

**Jede Anfrage mit einem Cookie wird abgelehnt, das Backend behält keine Cookies mehr.**

- **Das Geheimnis selbst zu prüfen geht nicht über eine öffentliche Schnittstelle.** `OCA\AppAPI\PublicFunctions` ist auf 33, 34 und 35 inhaltsgleich, `getExApp()` liefert Kennung, Version, Name und Zustand, kein Geheimnis. Das Attribut `AppAPIAuth` prüft zwar jede Anfrage, seine Middleware ist aber nur für die Controller von AppAPI selbst angemeldet. Bliebe `AppAPIService`, eine private Klasse.
- **Ohne Cookie kann der Merker nicht von früher stammen.** Er wird in allen drei Versionen an genau einer Stelle gesetzt, nach dem Vergleich des Geheimnisses mit dem der App aus `EX-APP-ID`. Dann ist der Kopf ein Beweis.
- **Sitzung auf anderem Weg:** Die Sitzungsdaten sind mit einer Passphrase aus einem zweiten Cookie verschlüsselt, ohne Cookie sind sie leer. Gemessen auf 34 mit der unsicheren PHP-Einstellung `session.use_only_cookies=0` und der Sitzungskennung in der Adresse: ohne Cookie 412 vom Server, mit der Passphrase als Cookie lehnt unsere Prüfung mit 403 ab.
- **HaRP und Reverse Proxy, aus dem Quelltext und nicht gemessen:** AppAPI gibt dem Container `NEXTCLOUD_URL`, er ruft Nextcloud dort direkt auf. HaRP vermittelt den Weg von Nextcloud zum Container. Proxys mit fester Zuordnung setzen ihr Cookie in der Antwort, und das Backend behält keines. Hängt ein Proxy selbst ein Cookie an die Anfrage, lehnt die App ab und schreibt `reason: cookie` ins Protokoll. Die App arbeitet dann nicht, lässt aber auch niemanden durch.

### Umsetzung

- Eine Stelle: das Trait `php/lib/Controller/BackendOnly.php`, statt drei Kopien. Die zwei falschen Kommentare (Gateway, Handshake) und der in der Warteschlange sind weg, das Trait sagt, was `ExAppRequired` belegt und was nicht.
- `new_client()` nimmt keine Cookies an. Belegt gegen einen echten Server auf der eigenen Maschine, nicht mit einer Attrappe.
- Regel 1 in `test_php_gates.py`: Jede Route mit `ExAppRequired` beginnt mit der Prüfung **und gibt ihre Antwort zurück**, die Prüfung gibt es genau einmal, sie enthält Kennung und Cookie, es gibt nur einen Weg hindurch, und die sechs Routen sind namentlich genannt.

### Mutanten, jeder fällt auf

| Mutant | PHP, 124 Fälle | Python |
|---|---|---|
| Cookie-Prüfung weg | 12 rot | Regel 1 rot |
| Kennung-Prüfung weg | 17 rot | Regel 1 rot |
| Prüfung weg in claim, progress, ack | je 5 rot | Regel 1 rot |
| in claimPurge, handshake, file | 9, 6, 3 rot | Regel 1 rot |
| Backend behält Cookies wieder | nicht betroffen | `test_the_client_never_sends_a_cookie_back` rot |

Rot vor der Behebung: 11 von 123 Fällen in PHP, dazu der Fall in Python.

### Folgen

- **Beide Hälften müssen zusammen aktualisiert werden.** Ein altes Backend schickt seine Cookies mit, die neue PHP-App lehnt es ab der zweiten Anfrage ab. Beide Apps tragen ohnehin dieselbe Version, veröffentlicht ist noch keine.
- **Je Anfrage eine eigene Sitzung auf dem Server.** Gemessen: 20 leere Abrufe, 20 Sitzungsdateien von höchstens 580 Byte. Im Leerlauf fragt das Backend höchstens alle 10 Sekunden, das sind gerechnet 8640 am Tag. Nextcloud räumt sie selbst ab.

### Für secure-phase: T-01-12-01

01-SECURITY.md ist nicht geändert. Zeile 101 führt T-01-12-01 (hoch) als geschlossen, belegt mit `rejectForeignCaller()` in drei Controllern. Dieser Beleg trug nicht. Gebraucht wird:

1. Die Bedrohung neu fassen: Eine fremde ExApp nutzt eine früher angemeldete Sitzung unter unserer Kennung.
2. Neuer Beleg: `BackendOnly.php`, `new_client()` in `nc.py`, Regel 1 (`test_rule1_*`), `testOnlyTheBackendWithoutASessionReachesARoute`, `testTheIdOfTheBackendWithACookieGets403`, `testTheIdOfTheBackendWithACookieIsRefused`, `test_the_client_never_sends_a_cookie_back` und die Messung oben.
3. T-01-18-05 stützt sich auf T-01-12-01 und braucht denselben neuen Verweis.
4. Restrisiko festhalten: Eine ExApp kann mit ihrem eigenen Geheimnis im Namen jedes Nutzers handeln. Das ist die Bauart von AppAPI.

### Liegt der Fehler bei AppAPI?

Zum Teil. Unser Fehler war, einem Kopf zu vertrauen, den AppAPI nicht bestätigt hat. Die Ursache liegt aber dort und im Server: Der Merker überlebt eine gescheiterte Anmeldung, und keine öffentliche Schnittstelle sagt einer App, **welche** ExApp angemeldet ist. Die eigenen Routen von AppAPI mit `AppAPIAuth` sind nach dem Quelltext nicht betroffen, sie prüfen jede Anfrage neu.

| Stelle | 33 | 34 | 35 |
|---|---|---|---|
| `AppAPIService.php`, Vergleich des Geheimnisses | 302 | 305 | 305 |
| Fehlerpfad, `return false` ohne den Merker zu löschen | 328 | 331 | 331 |
| einzige Stelle, die den Merker setzt | 348 | 351 | 351 |
| Server, Aufruf (`lib/base.php`, auf 35 `lib/OC.php`) | 1283 | 1298 | 1362 |
| `SecurityMiddleware.php`, prüft nur den Merker | 121 bis 123 | 125 bis 127 | 124 bis 126 |

Quelle: app_api 33.0.0, 34.0.0, 35.0.0 und Server 33.0.12, 34.0.3, 35.0.3 aus den lokalen Abbildern. Außerhalb des Repos ist nichts gemeldet, das entscheidet der Owner.

## Fund 1: OriginalGoneTest rot auf Nextcloud 33

`OCP\Files\ISetupManager` gibt es erst seit 34. Der Test nimmt jetzt auf 33 `\OC_Util::tearDownFS()`, das dort denselben Schritt auslöst, auf 34 und 35 weiter die öffentliche Schnittstelle. Erwartungen unverändert. Auf 33: 28 Tests, 398 Zusicherungen, Exit 0.

**Weitere Klassen ab 34:** Von 92 Namen aus `OCP`, die App und Tests nennen, fehlt auf 33 nur `ISetupManager`. `OverwriteGuardTest` und das Produkt fragen sie schon wahlweise ab.

## Fund 2: Warnung in CleanupJobTest auf Nextcloud 33

**Gegenprobe:** Auf 33 hat `Folder::getDirectoryListing()` keinen Rückgabetyp, die Attrappe antwortet mit null, ein echter leerer Ordner mit einer leeren Liste. Auf 34 antworten beide mit einer Liste. Die Ursache liegt also in der Attrappe. Sie sagt jetzt ausdrücklich "leere Liste", das Produkt ist unverändert. Auf 33: 82 Tests, Exit 0, keine Warnung.

## CI

php.yml fährt zusätzlich stable33 mit PHP 8.2 und stable35 mit PHP 8.3, je SQLite. stable34 behält SQLite und MariaDB. `test_workflows.py` verlangt je Version aus `info.xml` einen Lauf, sechs neue Mutanten fallen auf.

- **Am Runner belegt das erst der nächste Push.**
- **PostgreSQL gab es in php.yml nie.** Der Auftrag sprach von drei Datenbanken auf stable34, dort laufen zwei. Ich habe keine dritte ergänzt: Dafür fehlt ein geprüfter Digest des Abbilds, und Nachladen war nicht erlaubt. PostgreSQL ist nur lokal belegt.

## Schlusslauf auf 704b7ad

### PHP-Suite, je frische Installation

| Server | PHP | Datenbank | Ergebnis | Übersprungen | Exit |
|---|---|---|---|---|---|
| 34.0.7.2 | 8.2.36 | SQLite | 849 Tests, 12990 Zusicherungen | keiner | 0 |
| 34.0.7.2 | 8.2.36 | MariaDB 11.8.9 | 849 Tests, 12988 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 34.0.7.2 | 8.2.36 | PostgreSQL 17.12 | 849 Tests, 12988 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 33.0.12.2 | 8.2.36 | SQLite | 849 Tests, 12970 Zusicherungen | keiner | 0 |
| 35.0.4.3 | 8.3.37 | SQLite | 849 Tests, 12991 Zusicherungen | keiner | 0 |

In allen fünf Läufen ohne roten Fall und ohne Warnung der Suite: OverwriteGuardTest 10, OriginalGoneTest 28, CleanupJobTest 82, PublishWithdrawalTest 52. Je Lauf steht einmal `Undefined array key -1` aus `Files/Node/Root.php` des Servers in der Ausgabe, wie schon in 04-44.

### Zusammenspiel mit dem echten Backend über HTTP und AppAPI

Je Version 122 Prüfungen grün, keine rot, Exit 0 auf 33, 34 und 35. Darin die 27 aus dem ersten Lauf, dazu die Kontrolle und der Angriff aus Fund 3.

- **Ohne Löschauftrag:** 200 mit leerer Antwort, eine wartende Analyse bleibt unberührt.
- **Mit Löschauftrag:** Kennung, Aufgabe, Datei, Nutzer und etag stimmen mit der Datenbank überein. Nach der Vollzugsmeldung ist die Aufgabe weg.
- **Ablehnungen fallen auf:** andere ExApp 403, falsches Geheimnis 412, beide im Protokoll des Backends.
- **Der echte Runner ohne Speicher** holt nur den Löschauftrag, löscht den Arbeitsordner und meldet Vollzug.

### Weitere PHP-Läufe

| Lauf | Ergebnis | Exit |
|---|---|---|
| Team-Ordner, groupfolders 22.0.6 auf 34, SQLite | 12 Tests, 121 Zusicherungen | 0 |
| zweiter Nutzer im selben Prozess auf 33, ohne ISetupManager | 3 Tests, 24 Zusicherungen | 0 |
| `cron.php`, drei Nutzer in einem Prozess, auf 33, 34 und 35 | alle drei `published`, die Nutzerdatei gleichen Namens bleibt | je 0 |
| `php -l`, 78 Dateien, PHP 8.2 | keine Fehler | 0 |
| composer validate, install im Probelauf, audit | gültig, keine Meldungen | je 0 |

Die Fälle zu Team-Ordnern sind dieselben wie im ersten Lauf: Kopie neben dem Original und für alle Mitglieder sichtbar, fremde Dateien bleiben, abgebrochene Aufträge räumen nur die eigene Kopie auf, fehlende Rechte und volles Kontingent enden mit dem richtigen Grund.

### Karten der Prüfseite, aus dem ersten Lauf

28 Prüfungen, 26 Bilder bei 1280 und 375 px, EN, DE und FR, Exit 0, gemessen auf b9737c6. `php/src`, `php/css` und `php/l10n` sind seither unverändert. Bilder: `C:\Users\Student\pii-0445-handoff\out3\bilder`

### Python und Gates

| Lauf | Ergebnis | Exit |
|---|---|---|
| Suite ohne Containermarker, Teil 1 | 1720 bestanden, 43 übersprungen | 0 |
| Teil 2 | 1739 bestanden, 23 übersprungen | 0 |
| Teil 3 | 1746 bestanden, 16 übersprungen | 0 |
| ruff und ruff format, `backend`, `scripts` und `ci` | sauber | je 0 |
| pyright (`latest`, 1.1.414) | 0 Fehler | 0 |
| vulture | sauber | 0 |

Summe: 5205 bestanden und 82 übersprungen, zusammen 5287, gleich der Zahl gesammelter Fälle (5287 von 5588). Der Testsatz lag nicht vor, `PII_TESTSET_DIR` zeigte auf einen leeren Ordner.

## Umgebung

| Teil | Stand |
|---|---|
| stable34 | `3fee0da9c2c09443d93408c737d96457727204d9` |
| stable33 | `caf4c654c35f1ec7a097af5aa1b310ccc52dd6cc` |
| stable35 | `d18023d0f11bcd77e6f5ad255a89d001587a8d49` |
| Abbild PHP 8.2 | `php@sha256:842748bc4526d4c3c56501fd314e2d75d1005e8a45b7a40f9768ee820df0a6d6` |
| Abbild PHP 8.3 | `php@sha256:9e2a4e9b1704c05cc469fddbf9b0f0f205e2bb13efd249bbad177289ebdc5c7c` |

- Bind-Mount auf den Worktree phase04-p45. sha256 von `BackendOnly.php` außen und im Container gleich: `0261f5b8ba60d8b9df4c0fa110fc90025d2210af9c24161ceadc67e31dfdaba6`
- Tor offen am 26.12. um 23:25:36 mit 5578096 KiB und um 23:46:01 mit 5152000 KiB, je ohne laufenden Container und ohne andere Testreihe. Tiefster Wert 3516092 KiB, kein Abbruch.
- Ein Container zur Zeit, höchstens 2 GB. Am Ende sind eigene Container, `php/vendor` und `php/.phpunit.cache` entfernt. Fremde Container nicht angefasst.
- Messskripte und Ausgaben: `C:\Users\Student\pii-0445-handoff`, der erste Lauf in `out2\lauf1`, die Behebung in `out2\behebung`. Nichts davon im Repo.

## Abweichungen vom Plan

1. **Produktcode in diesem Plan** (Hauptsitzung): Der Plan sah nur Messungen vor, die drei Funde sind auf demselben Zweig behoben.
2. **Reihenfolge getauscht** (Hauptsitzung): Task 2 vor Task 1.
3. **MariaDB und PostgreSQL im selben Container**, die drei Suiten auf stable34 gleichzeitig (Owner-Ja zur Speicherregel).
4. **app_api aus lokalen Abbildern**, der Quellcode des Servers enthält es nicht. Zum Lesen und Kopieren lagen kurz `pii-0445-cp` an, nie gestartet, wieder entfernt.
5. **Angriff vorher auf 35 zuletzt gemessen:** Dafür lagen die drei Controller aus 2114bf4 kurz im Worktree, danach mit `git checkout` zurückgeholt.
6. **Eigener Test berichtigt, bevor er committet wurde:** Zwei Fälle für ack waren aus dem falschen Grund rot, mein Meldegrund war ungültig.

## Nicht geprüft

- Task 1, jeder README-Satz
- Fund 3 mit HaRP, mit einem Reverse Proxy und mit einer echten zweiten ExApp; gemessen ist eine registrierte zweite Kennung mit eigenem Geheimnis
- die neue Matrix am Runner
- Team-Ordner auf 33 und 35, mit erweiterten Rechten (ACL), auf MariaDB und PostgreSQL
- MariaDB und PostgreSQL auf 33 und 35
- die Karten in der echten Seite des Servers, in dunklem Design und bei 768 px; `review.spec.ts` lief nicht
- der echte Container als Quelle der Kopie und Fälle mit Containermarker
- echte SMB-, WebDAV- und S3-Speicher, cron über mehrere Stunden

## Übergaben

- **secure-phase:** T-01-12-01 und T-01-18-05, siehe oben.
- **Owner:** ob und wie der Befund zu AppAPI gemeldet wird.
- **Hauptsitzung:** ob PostgreSQL in php.yml dazukommt.
- **Task 1** nach der Owner-Antwort.
- **Tor zum Zusammenführen** aus 04-42: Code-Review über alle vier Pläne samt d94e4a9, secure-phase über T-04-130 bis T-04-158, dann main, dann die Freigabe des Owners für genau einen SHA.
- **Abnahme-Instanz:** Beide Hälften auf denselben Stand bringen. `occ app:disable` und `occ app:enable` reichen, damit der CleanupJob eingetragen wird (04-43, IN-06).
- **Phase 10:** Liste zu `updated_at` und `expires_at`.
- **Beleg am Runner** (php.yml, python.yml, sandbox.yml, deploy-harp.yml) durch den Plan, der pusht. deploy-harp.yml belegt dann auch Fund 3 mit dem echten Container.

## Bedrohungen

| Bedrohung | Stand |
|---|---|
| T-04-156 | offen, gehört zu Task 1 |
| T-04-157 | belegt auf 33, 34 und 35, auf 34 mit drei Datenbanken |
| T-04-158 | belegt auf 33, 34 und 35 |
| T-01-12-01 | Angriff behoben und gemessen, Eintrag in 01-SECURITY.md durch secure-phase zu erneuern |

## Self-Check: Task 2 erfüllt, Plan offen

Kein Self-Check PASSED für den ganzen Plan, denn Task 1 fehlt. Geprüft: alle Commits oben liegen auf phase04-p45, alle genannten Dateien gibt es, die Zahlen stammen aus den Ausgabedateien in `out2`.
