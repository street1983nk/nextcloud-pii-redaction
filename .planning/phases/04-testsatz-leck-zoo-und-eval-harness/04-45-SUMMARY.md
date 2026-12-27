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
  - Ein Test, der jede Route mit ExAppRequired selbst findet und prüft
  - Eigener Zustand auf der Admin-Seite, wenn das Backend nicht zur App durchkommt
affects:
  - secure-phase (T-01-12-01 neu bewerten, T-01-18-05 verweist darauf)
key-files:
  created:
    - php/lib/Controller/BackendOnly.php
    - php/tests/Unit/BackendRoutesTest.php
  modified:
    - php/lib/Controller/QueueController.php
    - php/lib/Controller/GatewayController.php
    - php/lib/Controller/HandshakeController.php
    - php/lib/Controller/SettingsController.php
    - php/lib/Service/ExAppService.php
    - php/templates/admin.php
    - php/src/admin.ts
    - php/l10n/{de,de_DE,en,fr}.{js,json}
    - php/composer.json
    - backend/src/pii_redaction_backend/nc.py
    - backend/src/pii_redaction_backend/companion.py
    - backend/src/pii_redaction_backend/api/status.py
    - ci/playwright/admin.spec.ts
    - backend/tests/test_nc.py
    - backend/tests/test_php_gates.py
    - backend/tests/test_workflows.py
    - backend/tests/test_companion.py
    - backend/tests/test_ui_assets.py
    - backend/tests/test_trilingual.py
    - backend/tests/test_playwright_contract.py
    - php/tests/Unit/QueueControllerTest.php
    - php/tests/Unit/GatewayControllerTest.php
    - php/tests/Unit/HandshakeControllerTest.php
    - php/tests/Unit/JobServiceFactory.php
    - php/tests/Unit/OriginalGoneTest.php
    - php/tests/Unit/BackendStateTest.php
    - php/tests/Unit/AdminSettingsTest.php
    - php/tests/Unit/SettingsControllerTest.php
    - .github/workflows/php.yml
decisions:
  - Die Container-Routen lehnen jede Anfrage mit Cookie ab, das Backend behält keine Cookies mehr
  - companion missing ist ein eigener Zustand (companion_missing) und nicht mehr grün
metrics:
  completed: offen, Task 1 fehlt
actuals:
  tokens: 22502  # Zeichen durch 4 über den Diff ohne .planning
  tasks: 1  # Task 2; Task 1 offen
  commits: 15  # gemessen: git rev-list --count b9737c6..HEAD, vor dem Commit dieses Standes
plan_head_before: b9737c6686bc79ab4ed7155526ca5546022ef4c6
plan_head_after: c5cc8b92bd22feafd7f6817374b46d2b2338bb8d
---

# Phase 4 Plan 45: Schlusslauf Summary

Der erste Schlusslauf brachte drei Funde, die unabhängige Prüfung der Behebung sieben weitere. Fünf davon sind behoben, zwei stehen für secure-phase bereit. Danach lief Task 2 ganz von vorn, die PHP-Läufe auf 8467880, Python auf c5cc8b9: **grün auf Nextcloud 33, 34 und 35.**

| Task | Stand |
|---|---|
| 1, README in drei Sprachen | **offen**, wartet auf die Owner-Antwort zu einem berichtigten Satz. README und PRODUCT.md nicht angefasst. |
| 2, Schlusslauf | erfüllt auf c5cc8b9 (seit 8467880 ist nur eine Python-Testdatei geändert). Die Karten der Prüfseite stammen aus dem ersten Lauf, ihr Quelltext ist seither unverändert. |

| Commit | Inhalt |
|---|---|
| 64f1887 | Stand nach dem ersten Lauf |
| 2114bf4 | Fund 3, Tests, absichtlich rot |
| d94e4a9 | Fund 3, Behebung |
| d060d22 | Fund 2, Attrappe |
| 251a88b | Fund 1, Testaufbau |
| 704b7ad | php.yml mit Nextcloud 33 und 35 |
| 527a380 | Stand nach der Behebung der drei Funde |
| e2b006f, 17ac931 | W1, erst rot, dann die Gate-Regel |
| e6516ae, 173a8e6 | W1, H1 und H4: Test über alle Routen, dann die zweite Sicherung |
| fe3bd38 | H5, Beschreibung in composer.json |
| dc1f38d, 8467880 | W2, erst rot, dann der eigene Zustand |
| c5cc8b9 | eigener Testaufbau zu W1 berichtigt, siehe Abweichungen |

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
- **Je Anfrage eine eigene Sitzung auf dem Server.** Gemessen: 20 leere Abrufe, 20 Sitzungsdateien von höchstens 580 Byte. Im Leerlauf fragt das Backend höchstens alle 10 Sekunden, das sind gerechnet 8640 am Tag. Aufräumen muss sie PHP, siehe H3.

### Für secure-phase: T-01-12-01

01-SECURITY.md ist nicht geändert. Zeile 101 führt T-01-12-01 (hoch) als geschlossen, belegt mit `rejectForeignCaller()` in drei Controllern. Dieser Beleg trug nicht. Gebraucht wird:

1. Die Bedrohung neu fassen: Eine fremde ExApp nutzt eine früher angemeldete Sitzung unter unserer Kennung.
2. Neuer Beleg: `BackendOnly.php`, `new_client()` in `nc.py`, Regel 1 (`test_rule1_*`), `testOnlyTheBackendWithoutASessionReachesARoute`, `testTheIdOfTheBackendWithACookieGets403`, `testTheIdOfTheBackendWithACookieIsRefused`, `test_the_client_never_sends_a_cookie_back` und die Messung oben.
3. T-01-18-05 stützt sich auf T-01-12-01 und braucht denselben neuen Verweis.
4. Restrisiko festhalten: Eine ExApp kann mit ihrem eigenen Geheimnis im Namen jedes Nutzers handeln. Das ist die Bauart von AppAPI.
5. Weiterer Beleg seit 8467880: `BackendRoutesTest` (alle Routen, echte Anfrageklasse) und `test_self_rule1_fires_on_every_other_spelling`.
6. **H2, Umweg über AppAPI:** `OCSExAppController::requestToExApp` und das ältere `aeRequestToExApp` rufen auf 33, 34 und 35 jede ExApp mit gültiger Signatur auf und geben Status, Kopfzeilen und Inhalt zurück. Beide Methoden tragen nur `NoCSRFRequired`, sie verlangen also einen Administrator. Eine ExApp, die im Namen eines Administrators handelt, kann so die Routen unseres Backends aufrufen, etwa `/jobs/{id}/output`. Das betrifft das Backend, nicht die sechs Routen der PHP-App. Nur gelesen, nicht gemessen, die Routendatei nur für 34. Ob das Geheimnis über `options` abgreifbar ist (etwa über einen anderen Zielort), ist **ungeprüft**.
7. **H3, Sitzungsdateien:** Jede Anfrage des Backends legt eine Sitzung an. Im Quelltext von Nextcloud 34 steht nichts, das sie löscht, das macht nur die Bereinigung von PHP (`session.gc_probability`, im PHP-Abbild 1 von 100). Ist sie aus und räumt auch kein cron des Systems auf, wachsen die Dateien, gerechnet um höchstens 8640 am Tag mit je höchstens 580 Byte im Leerlauf.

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

## Funde der unabhängigen Prüfung

Die Prüfung fand keinen Weg an der Behebung von Fund 3 vorbei, aber Lücken in den Wächtern und auf der Admin-Seite. Alle Funde stimmen.

| Fund | Stand | Umsetzung |
|---|---|---|
| W1, neue Route rutscht durch | behoben | Test über alle Controller und schärfere Regel 1 |
| W2, Seite zeigt Grün trotz 403 | behoben | Zustand `companion_missing` |
| H1, zweite Sicherung | behoben | zusätzlich zwei Cookies abgefragt |
| H4, echte Anfrageklasse | behoben | derselbe Test wie W1 |
| H5, composer.json | berichtigt | nur Beschreibung |
| H2, H3 | für secure-phase festgehalten | siehe oben, Punkt 6 und 7 |

### W1: Wächter für neue Routen

- **Nachgestellt:** die zehn Schreibweisen der Prüfung und drei weitere (Annotation in anderer Schreibung, Attribut in anderer Schreibung, eine zweite Antwort über eine Variable). Vor der Behebung alle 13 übersehen, nachher alle 13 gemeldet, je mit passendem Grund.
- **Regel 1** zählt jetzt jede Nennung von `ExAppRequired` außerhalb von Kommentaren und vergleicht sie mit den Routen, die sie lesen kann. Eine Abweichung ist ein Fehler. `@ExAppRequired` ist verboten, die Schreibung zählt nicht, und die Prüfung darf nur genau zwei Antworten haben.
- **`BackendRoutesTest`** fragt PHP selbst: Er findet Attribut und Annotation an jeder Methode jedes Controllers, prüft die Herkunft der Prüfung aus dem Trait und ruft jede Route mit sieben Arten von Fremden auf, je 403. Der Controller hat dabei nur Anfrage und Protokoll, wer vor der Prüfung etwas anderes anfasst, fällt auf. Gegenprobe: Das eigene Backend kommt durch.
- **H4:** Alle Anfragen in diesem Test sind die echte `OC\AppFramework\Http\Request`, gebaut wie aus `$_SERVER` und `$_COOKIE`.

### H1: zweite Sicherung

Die Prüfung lehnt auch ab, wenn der Kopf `Cookie` fehlt, der Server aber `oc_sessionPassphrase` oder das Cookie der Sitzung gelesen hat. Beides über `IRequest::getCookie` und `session_name()`, also öffentlich. Der Name der Passphrase steht im Server nur in einer privaten Klasse, deshalb als eigene Konstante mit Hinweis.

| Mutant | BackendRoutesTest | Python-Gates |
|---|---|---|
| Passphrase nicht abgefragt | 6 von 14 rot | rot |
| Sitzungscookie nicht abgefragt | 6 rot | rot |
| Kopf nicht abgefragt | 6 rot | rot |
| Kennung nicht abgefragt | 6 rot | rot |
| neue Route mit `@ExAppRequired`, `final`, ohne Prüfung | 2 von 16 rot | rot |
| eigene Prüfung `rejectforeigncaller ()` im Controller | 1 von 14 rot | rot |

### W2: Admin-Seite zeigt den fehlenden Rückweg

- **Neuer Zustand `companion_missing`**, Fehlerkarte mit dem Knopf "Apps öffnen". Abweichende Hauptversionen gehen vor, ein reiner Patch-Unterschied nicht.
- **Kein Fehlalarm beim Start:** Nur das Wort `missing` zählt. Vor der Freigabe durch AppAPI meldet das Backend `unknown`, die Seite bleibt dann wie bisher.
- **Zwei Ursachen für falschen Alarm dabei gefunden und behoben, beide in `companion.py`:** Eine Antwort 412 unterbrach die Zählung "dreimal in Folge nicht erreichbar" nicht. Und `/status` gab ein altes `missing` bis zu 30 Sekunden weiter, jetzt fragt es neu, solange der Stand nicht `ok` ist.
- **Grenze:** Hängt der Rückweg, statt abzulehnen, kann `/status` länger als die 1,5 Sekunden der PHP-App brauchen. Dann steht dort "Das Backend antwortet nicht", also ebenfalls nicht Grün.

**Texte, vom Owner noch nicht freigegeben.** Keiner der vorhandenen passt: "antwortet nicht" wäre hier falsch.

| Sprache | Text |
|---|---|
| DE | Das Backend kann sich nicht mit dieser App verbinden. Es startet keine Analyse. Der Grund steht im Protokoll des Backends. |
| EN | The backend cannot connect to this app. No analysis starts. The backend log shows the reason. |
| FR | Le backend ne parvient pas à se connecter à cette application. Aucune analyse ne démarre. La raison figure dans le journal du backend. |

**Karte im Browser:** 9 Prüfungen, davon 2 Gegenproben, 6 Bilder bei 1280 und 375 px in EN, DE und FR, Exit 0. Vorlage von PHP auf Nextcloud 34 gerendert, gebautes Skript, Stile des Servers, Antwort gefälscht. Geprüft: Text, Knopf, Fokus, kein Querscrollen, nicht grün, nach der nächsten Prüfung wieder grün. Bilder: `C:\Users\Student\pii-0445-handoff\out4\bilder`

01-UI-SPEC.md nennt noch sieben Zustände, ich habe sie nicht geändert.

### H5: composer.json

Der Eintrag steht unter `_comment` und ist nur Beschreibung. Er nennt jetzt stable33, stable34 und stable35, alle drei tragen `phpunit/phpunit ^11.5` (nachgelesen). Der Satz "No composer.lock in the repository yet" war ebenfalls überholt und ist berichtigt. `composer validate --strict` Exit 0, `composer.lock` unverändert. Gegenprobe: Eine geänderte Paketversion meldet Exit 2.

## CI

php.yml fährt zusätzlich stable33 mit PHP 8.2 und stable35 mit PHP 8.3, je SQLite. stable34 behält SQLite und MariaDB. `test_workflows.py` verlangt je Version aus `info.xml` einen Lauf, sechs neue Mutanten fallen auf.

- **Am Runner belegt das erst der nächste Push.**
- **PostgreSQL gab es in php.yml nie.** Der Auftrag sprach von drei Datenbanken auf stable34, dort laufen zwei. Ich habe keine dritte ergänzt: Dafür fehlt ein geprüfter Digest des Abbilds, und Nachladen war nicht erlaubt. PostgreSQL ist nur lokal belegt.

## Schlusslauf auf 8467880 und c5cc8b9

### PHP-Suite, je frische Installation

| Server | PHP | Datenbank | Ergebnis | Übersprungen | Exit |
|---|---|---|---|---|---|
| 34.0.7.2 | 8.2.36 | SQLite | 873 Tests, 13196 Zusicherungen | keiner | 0 |
| 34.0.7.2 | 8.2.36 | MariaDB 11.8.9 | 873 Tests, 13194 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 34.0.7.2 | 8.2.36 | PostgreSQL 17.12 | 873 Tests, 13194 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 33.0.12.2 | 8.2.36 | SQLite | 873 Tests, 13176 Zusicherungen | keiner | 0 |
| 35.0.4.3 | 8.3.37 | SQLite | 873 Tests, 13197 Zusicherungen | keiner | 0 |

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
| `php -l`, 79 Dateien, PHP 8.2 | keine Fehler | 0 |
| composer validate, install im Probelauf, audit | gültig, keine Meldungen | je 0 |

Die Fälle zu Team-Ordnern sind dieselben wie im ersten Lauf: Kopie neben dem Original und für alle Mitglieder sichtbar, fremde Dateien bleiben, abgebrochene Aufträge räumen nur die eigene Kopie auf, fehlende Rechte und volles Kontingent enden mit dem richtigen Grund.

### Karten der Prüfseite, aus dem ersten Lauf

28 Prüfungen, 26 Bilder bei 1280 und 375 px, EN, DE und FR, Exit 0, gemessen auf b9737c6. Der Quelltext der Prüfseite und `php/css` sind seither unverändert, `php/l10n` hat nur den neuen Satz dazu. Bilder: `C:\Users\Student\pii-0445-handoff\out3\bilder`

### Python und Gates

| Lauf | Ergebnis | Exit |
|---|---|---|
| Suite ohne Containermarker, Teil 1 | 1739 bestanden, 29 übersprungen | 0 |
| Teil 2 | 1726 bestanden, 42 übersprungen | 0 |
| Teil 3 | 1757 bestanden, 11 übersprungen | 0 |
| ruff und ruff format, `backend`, `scripts` und `ci` | sauber | je 0 |
| pyright (`latest`, 1.1.414) | 0 Fehler | 0 |
| vulture | sauber | 0 |
| Vue: typecheck und build, Abhängigkeiten genau nach Lockdatei, ohne Netz | sauber, 3 Bündel | je 0 |
| `tsc` über `ci/playwright` | sauber | 0 |

Summe: 5222 bestanden und 82 übersprungen, zusammen 5304, gleich der Zahl gesammelter Fälle (5304 von 5605). Ein erster Durchgang auf 8467880 hatte zwei rote Fälle, siehe Abweichungen 7 und 8. Der Testsatz lag nicht vor, `PII_TESTSET_DIR` zeigte auf einen leeren Ordner.

## Umgebung

| Teil | Stand |
|---|---|
| stable34 | `3fee0da9c2c09443d93408c737d96457727204d9` |
| stable33 | `caf4c654c35f1ec7a097af5aa1b310ccc52dd6cc` |
| stable35 | `d18023d0f11bcd77e6f5ad255a89d001587a8d49` |
| Abbild PHP 8.2 | `php@sha256:842748bc4526d4c3c56501fd314e2d75d1005e8a45b7a40f9768ee820df0a6d6` |
| Abbild PHP 8.3 | `php@sha256:9e2a4e9b1704c05cc469fddbf9b0f0f205e2bb13efd249bbad177289ebdc5c7c` |

- Bind-Mount auf den Worktree phase04-p45. sha256 von `BackendOnly.php` außen und im Container gleich: `0c87a019f8420053f3f0e2c38eab5d8230f34c5df23b1416ad199c5f3c154e23`
- Tor offen am 27.12. um 00:14:17 mit 5728072 KiB und um 01:10:25 mit 4865924 KiB, je ohne laufenden Container und ohne andere Testreihe. Tiefster Wert 3248564 KiB, kein Abbruch.
- Ein Container zur Zeit, höchstens 2 GB. Am Ende sind eigene Container, `php/vendor` und `php/.phpunit.cache` entfernt. Fremde Container nicht angefasst.
- Messskripte und Ausgaben: `C:\Users\Student\pii-0445-handoff`, der erste Lauf in `out2\lauf1`, die Behebung in `out2\behebung`, der Lauf auf 704b7ad in `out2\lauf2`. Nichts davon im Repo.

## Abweichungen vom Plan

1. **Produktcode in diesem Plan** (Hauptsitzung): Der Plan sah nur Messungen vor, die drei Funde sind auf demselben Zweig behoben.
2. **Reihenfolge getauscht** (Hauptsitzung): Task 2 vor Task 1.
3. **MariaDB und PostgreSQL im selben Container**, die drei Suiten auf stable34 gleichzeitig (Owner-Ja zur Speicherregel).
4. **app_api aus lokalen Abbildern**, der Quellcode des Servers enthält es nicht. Zum Lesen und Kopieren lagen kurz `pii-0445-cp` an, nie gestartet, wieder entfernt.
5. **Angriff vorher auf 35 zuletzt gemessen** (im Lauf auf 704b7ad, danach nicht wiederholt): Dafür lagen die drei Controller aus 2114bf4 kurz im Worktree, danach mit `git checkout` zurückgeholt.
6. **Eigener Test berichtigt, bevor er committet wurde:** Zwei Fälle für ack waren aus dem falschen Grund rot, mein Meldegrund war ungültig.
7. **Eigener Fehler, vom Schlusslauf gefunden:** Die neuen Fälle zu W1 lasen eine Datei schon beim Einsammeln, `test_collection_reads_no_files.py` war rot. Behoben mit c5cc8b9, danach lief die ganze Python-Suite noch einmal.
8. **Einmal rot unter Last:** Ein Zeittest in `test_ci_convert_corpus.py` brauchte 1,88 statt höchstens 0,9 Sekunden, während drei Teile gleichzeitig liefen. Test und Skript sind hier nicht geändert, allein und im zweiten Durchgang grün.
9. **`companion.py` und `status.py` mitgeändert:** nötig, damit die neue Karte keinen falschen Alarm zeigt.

## Nicht geprüft

- Task 1, jeder README-Satz
- W2 in einem Stück: ein echtes Backend, das wirklich abgewiesen wird, mit offener Admin-Seite. Beide Hälften sind einzeln geprüft, `admin.spec.ts` hat einen neuen Fall, der erst am Runner läuft.
- H2 am laufenden Server, und ob das Geheimnis über `options` abgreifbar ist
- Fund 3 mit HaRP, mit einem Reverse Proxy und mit einer echten zweiten ExApp; gemessen ist eine registrierte zweite Kennung mit eigenem Geheimnis
- die neue Matrix am Runner
- Team-Ordner auf 33 und 35, mit erweiterten Rechten (ACL), auf MariaDB und PostgreSQL
- MariaDB und PostgreSQL auf 33 und 35
- die Karten in der echten Seite des Servers, in dunklem Design und bei 768 px; `review.spec.ts` lief nicht
- der echte Container als Quelle der Kopie und Fälle mit Containermarker
- echte SMB-, WebDAV- und S3-Speicher, cron über mehrere Stunden

## Übergaben

- **secure-phase:** T-01-12-01, T-01-18-05, H2 und H3, siehe oben.
- **Owner:** die Texte zu `companion_missing` in drei Sprachen freigeben oder ändern.
- **Owner:** ob und wie der Befund zu AppAPI gemeldet wird.
- **Hauptsitzung:** ob PostgreSQL in php.yml dazukommt.
- **Task 1** nach der Owner-Antwort.
- **Tor zum Zusammenführen** aus 04-42: Code-Review über alle vier Pläne samt d94e4a9, 173a8e6 und 8467880, secure-phase über T-04-130 bis T-04-158, dann main, dann die Freigabe des Owners für genau einen SHA.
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
