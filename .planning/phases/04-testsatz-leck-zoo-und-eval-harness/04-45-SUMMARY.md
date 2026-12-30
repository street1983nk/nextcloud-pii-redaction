---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
subsystem: schlusslauf
status: complete
tags: [schlusslauf, nextcloud-33, nextcloud-35, team-ordner, claim-purge, sicherheit, JOB-04, readme, T-04-156, T-04-157, T-04-158, T-01-12-01]
requires: [04-42, 04-43, 04-44]
provides:
  - Beleg für die drei Pläne auf Nextcloud 33, 34 und 35, auf 34 mit SQLite, MariaDB und PostgreSQL
  - Eine gemeinsame Aufruferprüfung für alle sechs Container-Routen, die nur selbst angemeldete Anfragen durchlässt
  - php.yml fährt die PHP-Suite auch auf Nextcloud 33 und 35
  - Beleg für Kopien in Team-Ordnern
  - Ein Test, der jede Route mit ExAppRequired selbst findet und prüft
  - Eigener Zustand auf der Admin-Seite, wenn das Backend nicht zur App durchkommt
  - README in drei Sprachen nennt die Löschfristen, jeder Halbsatz am Code belegt
affects:
  - secure-phase (T-01-12-01 neu bewerten, T-01-18-05 verweist darauf)
key-files:
  created:
    - php/lib/Controller/BackendOnly.php
    - php/tests/Unit/BackendRoutesTest.php
    - backend/tests/drip_server.py
  modified:
    - README.md
    - README.en.md
    - README.fr.md
    - PRODUCT.md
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
    - backend/src/pii_redaction_backend/main.py
    - ci/playwright/admin.spec.ts
    - backend/src/pii_redaction_backend/runner/runner.py
    - php/lib/Db/JobMapper.php
    - php/lib/Service/JobService.php
    - docs/install.md
    - docs/install.en.md
    - docs/install.fr.md
    - backend/tests/test_nc.py
    - backend/tests/test_runner.py
    - backend/tests/test_php_gates.py
    - backend/tests/test_workflows.py
    - backend/tests/test_companion.py
    - backend/tests/test_main.py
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
  - Fünf Minuten ohne eine gute Antwort gelten als missing, gleich aus welchem Grund, /status wartet höchstens eine Sekunde auf den Handshake
  - "Owner 27.12.2026: alle offenen Texte freigegeben, Antwort wörtlich 'Ok'"
  - "Owner 27.12.2026: die drei Textvorschläge aus Task 1 eingesetzt, Antwort wörtlich 'Ok'"
  - Was der Container meldet, gilt nur, solange seine Ausgabe die aktuelle ist, geprüft im selben UPDATE
metrics:
  completed: 2026-12-27
actuals:
  tokens: 42822  # Zeichen durch 4 über den Diff ohne .planning
  tasks: 2
  commits: 41  # gemessen: git rev-list --count b9737c6..HEAD, vor dem Commit dieses Standes
plan_head_before: b9737c6686bc79ab4ed7155526ca5546022ef4c6
plan_head_after: e621c5196974235a5d8b27cec8296cc75a7e2a10
---

# Phase 4 Plan 45: Schlusslauf Summary

Der erste Schlusslauf brachte drei Funde, die unabhängige Prüfung der Behebung sieben weitere, die Gegenprüfung fünf Hinweise, das Code-Review über alle vier Pläne fünf Befunde. Alles davon ist behoben, bis auf zwei Punkte für secure-phase. **Der volle Schlusslauf nach dem Code-Review ist am 30.12.2026 auf c370927 gelaufen,** grün auf Nextcloud 33, 34 und 35, Zahlen unter "Schlusslauf nach dem Code-Review".

| Task | Stand |
|---|---|
| 1, README in drei Sprachen | erfüllt, 69b4a7d und dea7195 |
| 2, Schlusslauf | erfüllt auf ed028c0, nach dem Code-Review auf c370927 wiederholt. Die Karten der Prüfseite stammen aus dem ersten Lauf, ihr Quelltext ist seither unverändert. |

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
| e050d4b | Stand nach der unabhängigen Prüfung |
| 618936d | N1 bis N3 und N5, Tests, absichtlich rot |
| 6faf30a | N1 und N5, Regel 1 und Regel 22, Pflichtklasse in php.yml |
| 69e7c1e | N2 und N3, Behebung in `companion.py` |
| d2cf00e, b46aca1, 0e13c75 | N4, neuer Kartentext, danach nur Zeilenlänge |
| 69b4a7d | Task 1, README und PRODUCT.md |
| ed028c0 | zwei Tests für überlebende Mutanten |
| 92bb39f, 8a4fef7 | Code-Review, Tests, absichtlich rot |
| bd119e1 | IN-02, Grenze für Quelle und Warteschlange |
| 0eb7e1c, 3208902 | WR-01, WR-02 und IN-01 |
| 5632700, e621c51 | IN-03 |
| 28ac8e0, f4bac17 | Grenze für die Kopie, wieder zurückgenommen, siehe Abweichung 13 |
| dea7195 | drei Texte, vom Owner freigegeben |
| dfedc34, 2ec4630, 288e27a | Tests nachgeschärft |

## Task 1: README, jeder Halbsatz am Code belegt

**Freigabe des Owners vom 27.12.2026,** von der Hauptsitzung übermittelt: Vorgelegt mit der Frage "Soll ich alle vier Punkte so angehen?", Antwort wörtlich "Ok". Sie umfasst den zweiten README-Satz in neuer Fassung, die Texte zu `storage_full` und `not_readable` (04-44) und die Karte `companion_missing` in der Fassung aus N4. Der erste README-Satz gilt wie in E3 am 26.12.2026 freigegeben.

| Halbsatz | Stimmt | Fundstelle |
|---|---|---|
| Offene Prüfungen enden 14 Tage nach der letzten Änderung am Auftrag | ja, geprüft wird stündlich | `JobMapper::RETENTION` (14 mal 86400), `due()` vergleicht mit `updated_at`; `CleanupJob::endDue`, `JobService::toExpired` |
| danach löscht das Backend die Zwischendaten | ja, auch bei knappem Speicher | beendete Aufträge tragen `task=purge`, `JobMapper::claimPurge`; `runner.py run_once` holt ohne Speicher nur Löschaufträge (`_claim_purge`) |
| Dafür müssen die Hintergrundaufgaben und das Backend laufen | ja | `CleanupJob` steht in `info.xml` als Hintergrundaufgabe, abgeholt wird der Löschauftrag vom Runner |
| Andernfalls löscht das Backend die Zwischendaten selbst | ja, ohne Antwort der PHP-App | `runner.py _tidy` und `_sweep_work`; `test_without_any_answer_the_limit_holds_after_an_hour` |
| frühestens 45 Tage nachdem es zuletzt daran gearbeitet hat | ja | `WORK_MAX_AGE_SECONDS` (45 Tage), gemessen an `updated_at` in `state.db`, das nur das Backend schreibt; ohne Zeile zählt die Zeit des Ordners |
| und erst, wenn es eine Stunde ohne Analyse gelaufen ist | ja, das Erstellen einer Kopie schiebt es ebenfalls hinaus | `SWEEP_AFTER_SECONDS` (eine Stunde), gezählt ab Start, letzter Aufgabe oder Stillstand; `test_the_quiet_hour_starts_after_the_last_task`, `test_a_standstill_counts_as_a_start` |

- "Frühestens" und "erst, wenn" sind nötige Bedingungen. Kann der Ordner nicht gelöscht werden, versucht es das Backend stündlich wieder.
- Eine fertige Kopie, die nur auf cron wartet, bekommt nach 14 Tagen einmal einen Tag Aufschub. Sie ist keine offene Prüfung mehr, der Satz bleibt richtig.
- Im französischen Satz steht vor dem Doppelpunkt ein geschütztes Leerzeichen, wie es `test_public_texts.py` für alle französischen Texte verlangt. Der Wortlaut ist der freigegebene.
- Die Zeile zur fehlenden Frist ist in drei Sprachen weg, in PRODUCT.md der letzte Punkt der Liste "Geplant, nicht gebaut". Zählungen aus dem Plan: 0, 3 und 0 wie verlangt. `test_public_texts.py` und `test_trilingual.py`: 52 bestanden, Exit 0.

### README gegen die Regel "beide Hälften zusammen aktualisieren"

- **Was dort steht, stimmt:** gleiche Version nötig, Unterschied in der letzten Stelle erlaubt. Der Bruch aus Fund 3 liegt innerhalb von 0.1.0, veröffentlicht ist keine Fassung davor.
- **Hinweis zum Aktualisieren eingesetzt** (dea7195), in der README hinter dem Satz zu derselben Version.

### Drei Texte nachgetragen, dea7195

**Freigabe des Owners vom 27.12.2026,** von der Hauptsitzung übermittelt: Frage "Soll ich diese drei Textänderungen in PII einsetzen?", Antwort wörtlich "Ok".

1. **README in drei Sprachen:** "Beide Apps immer zusammen aktualisieren.", "Always update both apps together.", "Mettez toujours à jour les deux applications ensemble."
2. **`docs/install*.md`:** die Zeile zur Karte `companion_missing`, im freigegebenen Wortlaut, hinter "Das Backend antwortet nicht."
3. **PRODUCT.md:** "acht Zuständen der Gegen-App".

Text-Gates (`test_public_texts.py`, `test_trilingual.py`, `test_release_archives.py`): 69 bestanden, Exit 0.

**Stimmt die Zeile in `docs/install*.md` nach WR-02 noch?** Ja, sie wird nicht falsch: "es erreicht Nextcloud nicht" deckt auch das fehlende Zertifikat und die Anmeldeseite, und der Verweis auf die Protokolle führt zum Grund (`reason: no_version` oder `failed`). Als Beispiel nennt sie aber nur den Proxy. Ein Satz dahinter ist ergänzt, **vom Owner am 27.12.2026 freigegeben** (Frage "Soll ich diesen Satz in die drei PII-Installationsanleitungen aufnehmen?", Antwort wörtlich "Ok"):

- DE "Oder die Nextcloud-Adresse in den AppAPI-Einstellungen führt zu einer anderen Seite, oder dem Container fehlt das Zertifikat."
- EN "Or the Nextcloud address in the AppAPI settings leads to another page, or the container lacks the certificate."
- FR "Ou l'adresse de Nextcloud dans les paramètres d'AppAPI mène à une autre page, ou le certificat manque dans le conteneur."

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
| N1, N5 | behoben | Regel 1 auf Text ohne Kommentare, neue Regel 22 |
| N2, N3 | behoben | `companion.py`, am echten Server gemessen |
| N4 | behoben | Karte nennt beide Protokolle |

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
- **Hängt der Rückweg,** gilt seit N3 der Abschnitt unten.

**Texte, vom Owner am 27.12.2026 freigegeben** (Antwort wörtlich "Ok"), Fassung aus N4:

| Sprache | Text |
|---|---|
| DE | Das Backend kann sich nicht mit dieser App verbinden. Es startet keine Analyse. Den Grund nennen die Protokolle von Nextcloud und des Backends. |
| EN | The backend cannot connect to this app. No analysis starts. The Nextcloud log and the backend log show the reason. |
| FR | Le backend ne parvient pas à se connecter à cette application. Aucune analyse ne démarre. Les journaux de Nextcloud et du backend en indiquent la raison. |

**Karte im Browser:** 9 Prüfungen, davon 2 Gegenproben, 6 Bilder bei 1280 und 375 px in EN, DE und FR, Exit 0. Vorlage von PHP auf Nextcloud 34 gerendert, gebautes Skript, Stile des Servers, Antwort gefälscht. Geprüft: Text, Knopf, Fokus, kein Querscrollen, nicht grün, nach der nächsten Prüfung wieder grün. Bilder: `C:\Users\Student\pii-0445-handoff\out4\bilder2`

01-UI-SPEC.md nennt noch sieben Zustände, ich habe sie nicht geändert.

### N1 und N5: letzte Lücken der Gates

Alle Teile stimmen, je mit eigenem Negativfall, vorher übersehen, jetzt gemeldet:

- **Code hinter einem Kommentar am Zeilenanfang,** ein- und mehrzeilig: Regel 1 liest nur noch den Text ohne Kommentare.
- **Code in der Zeile der öffnenden Klammer:** Er zählt jetzt als erste Anweisung. Eine Anweisung mit eigenem `return` in dieser Zeile fiel schon vorher auf, eine Bedingung um die ganze Prüfung nicht.
- **`AppApiAdminAccessWithoutUser`** lässt eine ExApp auf 33, 34 und 35 ohne `ExAppRequired` ein (`SecurityMiddleware`). In `php/lib` verboten, `BackendRoutesTest` zählt das Attribut ebenfalls als Route.
- **`php/appinfo/routes.php`** lädt der Server zusätzlich zu den Attributen. Verboten als Regel 22.
- **`BackendRoutesTest` ist Pflichtklasse** in php.yml, `test_workflows.py` verlangt es.

### N2: dauerndes 412

- **Nach fünf Minuten meldet das Backend `missing`.** Seit WR-02 gilt das für jeden Zweifel, nicht nur für ununterbrochenes 412.
- **Warum fünf Minuten:** AppAPI setzt das Merkmal "aktiv" in der Datenbank, bevor es den Container startet und `/enabled` aufruft (gelesen auf 33, 34 und 35). Ein guter Container kommt also spätestens bei der nächsten Frage durch, das sind höchstens 15 Sekunden. Fünf Minuten sind rund zwanzig Fragen und für den Admin noch kurz genug.
- **Aus- und Einschalten:** Der Aufruf `/enabled` setzt die Zeit zurück, ein lange deaktiviertes Backend wird beim Einschalten nicht rot. Im ausgeschalteten Zustand fragt die Seite das Backend gar nicht.

### N3: hängender Rückweg

- **`/status` wartet höchstens eine Sekunde,** dann kommt der letzte bekannte Stand. Der Handshake läuft im Hintergrund weiter, nie zwei zugleich, auch nicht mit dem Runner und der regelmäßigen Prüfung.
- **Mitgeändert:** Die regelmäßige Prüfung sieht alle 15 Sekunden nach, ob der Stand unklar ist. Sonst bliebe ein durch `/status` entstandenes `unknown` bis zu fünf Minuten ungefragt und die Seite so lange grün.

### Gemessen am echten Server, W2, N2 und N3 in einem Stück

Der echte Backend-Prozess gegen Nextcloud 34 mit AppAPI, dazwischen ein eigener Vermittler, der den Rückweg stört. 17 Prüfungen grün, Exit 0. Bei hängendem Rückweg kam die Antwort immer in unter 1,13 Sekunden. Zwei Abfragen in der Lage "dauernd 412" brauchten 1,7 und 1,8 Sekunden, dabei lief nebenher eine Testreihe auf demselben Rechner; der angezeigte Stand war auch dort richtig.

| Lage | Admin-Seite |
|---|---|
| Start, AppAPI lehnt noch mit 412 ab | grün, `unknown` |
| Freigabe da | sofort `ok` |
| Cookie auf dem Rückweg, 403 | `companion_missing`, im Protokoll von Nextcloud `reason: cookie` |
| Köpfe von AppAPI entfernt, dauernd 412 | erst grün, nach fünf Minuten `companion_missing` |
| Köpfe wieder da | sofort `ok` |
| Backend 330 Sekunden aus | `backend_disabled`, die ganze Zeit |
| wieder ein | sofort `ok`, kein Rot dazwischen |
| Rückweg hängt | letzter Stand in rund 1,1 Sekunden, nach gut dreieinhalb Minuten `companion_missing` |
| Rückweg wieder frei | sofort `ok` |

**Rest:** Hängt der Rückweg, bleibt die Seite bis zu dreieinhalb Minuten grün, bei dauerndem 412 fünf Minuten. Der Prozess lief unter Windows ohne den Netzwächter des Backends, der dort schon das interne Socketpaar von Python sperrt. Im Container läuft er mit.

**Mutanten:** 16 an `companion.py`, `main.py` und den Gates, am Ende alle rot. Zwei überlebten zuerst, ed028c0 schließt sie.

### H5: composer.json

Der Eintrag steht unter `_comment` und ist nur Beschreibung. Er nennt jetzt stable33, stable34 und stable35, alle drei tragen `phpunit/phpunit ^11.5` (nachgelesen). Der Satz "No composer.lock in the repository yet" war ebenfalls überholt und ist berichtigt. `composer validate --strict` Exit 0, `composer.lock` unverändert. Gegenprobe: Eine geänderte Paketversion meldet Exit 2.

## Befunde des Code-Reviews

Alle fünf stimmen, keiner ist widerlegt. Einzelheiten je Befund und Commit: `04-45-REVIEW-FIX.md`.

**Vorher und nachher, derselbe Ablauf** gegen einen Server auf der eigenen Maschine, der alle 10 Millisekunden ein Byte schickt und nie endet, Grenze je Leseschritt 0,2 Sekunden:

| Ablauf | vorher | nachher |
|---|---|---|
| Handshake, claim, progress, Abruf der Quelle | läuft nach je 5 Sekunden noch | endet an der Gesamtgrenze |
| ganzer Auftrag im Runner | hängt, 48 Lebenszeichen verlängern ihn | endet, die Reservierung kann ablaufen |
| 200 ohne Version, 40 Fragen in gestellten 10 Stunden | immer `unknown` | `missing` |
| CA-Datei fehlt | `unknown`, Runner tot | `missing`, Runner lebt |

| Wert | Größe | Warum |
|---|---|---|
| ganzer Handshake | 90 s | länger als ein Leseschritt samt Verbindung (60 und 10 s) |
| Antwort der Warteschlange | 90 s | derselbe Grund, die Antworten haben wenige hundert Byte |
| Abruf der Quelle | 120 s und 1 s je 64 KiB | ein halbes Megabit in der Sekunde, 256 MiB dürfen 70 Minuten dauern |
| ohne ok wieder fragen | 15 s | der Abruf der Warteschlange, sonst alle 10 s, ruht solange |
| nach 403 oder 404 | 60 s | die PHP-App schreibt je 403 eine Warnung ins Protokoll |

- **Runner:** Er läuft nach jeder Ausnahme weiter, ein Neustart ist nicht nötig. Sterben konnte er beim Anlegen des Clients vor der Schleife und beim Aufräumen der LibreOffice-Profile, beides ist abgefangen. Kommt die CA-Datei später, arbeitet er ohne Neustart los.
- **`ready` wertet die PHP-App nicht aus.** Sie liest den Wert, zeigt ihn aber nirgends. Mit dem weiterlaufenden Runner ist das ohne Folge.
- **Andere Aufrufe im selben Muster:** Im Backend gibt es drei httpx-Aufrufe, alle drei haben jetzt eine Gesamtgrenze. **Die Ablage der Kopie war nicht betroffen:** Der Client von Nextcloud nimmt auf 33, 34 und 35 immer curl, auch mit `stream`, und dessen Zeitgrenze gilt für die ganze Antwort. Gemessen auf 34: Bei 2 Sekunden Grenze bricht ein tröpfelnder Abruf nach 2001 ms ab. Damit ist die Kopie nach höchstens 120 Sekunden da oder wird später neu geholt. Das Aufräumen beim Ausschalten (`settings.unregister`) hängt höchstens die eigene Anfrage.
- **IN-03, mitgefunden:** Nach einer Sperre der Datenbank läuft der Schritt noch einmal. Meine erste Fassung hatte das Token dann vergessen und den Schritt verworfen, zwei vorhandene Tests fingen das, e621c51 behebt es.

**Mutanten:** 33 in Python und 8 in PHP, am Ende alle rot. Einer überlebte zuerst (Schonfrist je Block neu), 2ec4630 schließt ihn.

### Gemessen am echten Server

Derselbe Aufbau wie bei N2 und N3 oben, Stand e621c51, 29 Prüfungen grün, Exit 0. Die längste Antwort dauerte 1,08 Sekunden. Vier Lagen sind neu oder anders:

| Lage | Admin-Seite |
|---|---|
| Rückweg hängt | nach gut dreieinhalb Minuten rot (187 s nach der ersten halben Minute) |
| Antwort tröpfelt ohne Ende | nach gut fünf Minuten rot (272 s) |
| Anmeldeseite antwortet mit 200 | nach gut fünfeinhalb Minuten rot (303 s) |
| dauernd 412, jede sechste Anfrage ohne Antwort | nach gut fünfeinhalb Minuten rot (302 s) |

Start, Freigabe, 403, 330 Sekunden aus und das Einschalten verhalten sich wie zuvor, ohne falsches Rot. Nach jeder Lage kam die Verbindung ohne Zutun zurück. Bei Rot kamen in 60 Sekunden 4 Anfragen an, beim Tröpfeln keine, weil die laufende noch offen war. Ausgabe: `out2\live34.txt`

### Schlusslauf nach dem Code-Review, 30.12.2026 auf c370927

| Server | PHP | Datenbank | Ergebnis | Übersprungen | Exit |
|---|---|---|---|---|---|
| 34.0.7.2 | 8.2.36 | SQLite | 879 Tests, 13294 Zusicherungen | keiner | 0 |
| 34.0.7.2 | 8.2.36 | MariaDB | 879 Tests, 13292 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 34.0.7.2 | 8.2.36 | PostgreSQL | 879 Tests, 13292 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 33.0.12.2 | 8.2.36 | SQLite | 879 Tests, 13274 Zusicherungen | keiner | 0 |
| 35 | 8.3.37 | SQLite | 879 Tests, 13295 Zusicherungen | keiner | 0 |

Kein roter Fall, auch nicht in JobServiceTest (178), aus dessen Umfeld die zwei roten Fälle auf f4bac17 stammten. Der übersprungene Fall ist nur für SQLite geschrieben, auf MariaDB und PostgreSQL deckt `testAHeldJobMakesAnotherProcessWait` ihn ab.

| Lauf | Ergebnis | Exit |
|---|---|---|
| Angriff samt Kontrolle, je auf 33, 34 und 35 | 122 Prüfungen grün, keine rot | je 0 |
| `cron.php` auf 33, 34 und 35 | grün | je 0 |
| Team-Ordner auf 34 | 12 Tests, 121 Zusicherungen | 0 |
| zweiter Nutzer auf 33 | 3 Tests, 24 Zusicherungen | 0 |
| `php -l`, 79 Dateien, composer validate, install im Probelauf, audit | ohne Befund | je 0 |
| Python ohne Containermarker, drei Teile | 5277 bestanden, 82 übersprungen, zusammen 5359 | je 0 |
| ruff, ruff format, pyright, vulture | sauber | je 0 |

stable33 stand dabei auf `8530d4b1ad4ee10591ba8c2ba7dd106477bd2cfa`. Der Arbeitsbaum war vor und nach dem Lauf sauber. Die Speicherwache hat nichts gestoppt.

## Rückweg, Nachprüfungen und Schlusslauf auf 76f7ed3, 30.12.2026

secure-phase ließ T-04-162 und T-04-164 offen, der Owner wollte beide behoben. Drei Commits, jeweils mit roten Tests davor und unabhängiger Nachprüfung danach:

| Commit | Behebt | Wirkung |
|---|---|---|
| 8c0798c | N-01 bis N-03 | Schweigt die Warteschlange fünf Minuten, meldet die Admin-Seite den fehlenden Rückweg. Ein beendeter Runner zählt ebenso, ein getauschtes Zertifikat wird ohne Neustart gelesen |
| dc81bb5 | N-05, N-07, N-06 zum Teil | Rückmeldungen haben eine eigene Uhr, ein wechselnder Handshake verdeckt nichts mehr. Löschaufträge kommen reihum an die Reihe |
| 76f7ed3 | N-10, N-11 im Hauptfall | Getrennte Uhren je Art der Meldung. Aufgeräumt wird erst nach einer leeren Runde oder nach einer Stunde ohne eine |

T-04-162 und T-04-164 sind geschlossen. Der niedrige Rest (N-06, N-08 bis N-11) steht in `04-SECURITY.md`. Kein neuer sichtbarer Text.

| Lauf auf 76f7ed3 | Ergebnis | Exit |
|---|---|---|
| PHP-Suite auf 34 mit SQLite, MariaDB und PostgreSQL | je 884 Tests, auf MariaDB und PostgreSQL je 1 übersprungen (`testHoldingAJobWritesItsRow`) | je 0 |
| PHP-Suite auf 33 und 35, SQLite | je 884 Tests, keiner übersprungen | je 0 |
| Angriff und Zusammenspiel mit dem echten Backend auf 33, 34 und 35 | je 122 grün, 0 rot | je 0 |
| Python ohne Containermarker, drei Teile | 5502 bestanden, 82 übersprungen | je 0 |
| ruff, ruff format, pyright, vulture | sauber | je 0 |
| `php -l`, composer validate, Probelauf, audit | sauber | je 0 |

**Gegenproben:** Neun Mutanten zu dc81bb5 und 76f7ed3 fallen auf, einer erst nach einem ergänzten Test. Ohne die neue Reihenfolge der Löschaufträge wird genau `testAPurgeThatComesBackLetsTheOthersGoFirst` rot.

**Grenzen:** Die langen Störfälle sind mit gestellter Uhr und nachgebauter Warteschlange gemessen, nicht an einem echten Server.

## CI

php.yml fährt zusätzlich stable33 mit PHP 8.2 und stable35 mit PHP 8.3, je SQLite. stable34 behält SQLite und MariaDB. `test_workflows.py` verlangt je Version aus `info.xml` einen Lauf, sechs neue Mutanten fallen auf.

- **Am Runner belegt das erst der nächste Push.**
- **PostgreSQL gab es in php.yml nie.** Der Auftrag sprach von drei Datenbanken auf stable34, dort laufen zwei. Ich habe keine dritte ergänzt: Dafür fehlt ein geprüfter Digest des Abbilds, und Nachladen war nicht erlaubt. PostgreSQL ist nur lokal belegt.

## Letzter voller Schlusslauf, auf ed028c0, vor dem Code-Review

### PHP-Suite, je frische Installation

| Server | PHP | Datenbank | Ergebnis | Übersprungen | Exit |
|---|---|---|---|---|---|
| 34.0.7.2 | 8.2.36 | SQLite | 874 Tests, 13198 Zusicherungen | keiner | 0 |
| 34.0.7.2 | 8.2.36 | MariaDB 11.8.9 | 874 Tests, 13196 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 34.0.7.2 | 8.2.36 | PostgreSQL 17.12 | 874 Tests, 13196 Zusicherungen | `testHoldingAJobWritesItsRow` | 0 |
| 33.0.12.2 | 8.2.36 | SQLite | 874 Tests, 13178 Zusicherungen | keiner | 0 |
| 35.0.4.3 | 8.3.37 | SQLite | 874 Tests, 13199 Zusicherungen | keiner | 0 |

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

28 Prüfungen, 26 Bilder bei 1280 und 375 px, EN, DE und FR, Exit 0, gemessen auf b9737c6. Der Quelltext der Prüfseite und `php/css` sind seither unverändert, `php/l10n` hat nur den Satz zur Admin-Karte dazu. Bilder: `C:\Users\Student\pii-0445-handoff\out3\bilder`

### Python und Gates

| Lauf | Ergebnis | Exit |
|---|---|---|
| Suite ohne Containermarker, Teil 1 | 1749 bestanden, 27 übersprungen | 0 |
| Teil 2 | 1743 bestanden, 33 übersprungen | 0 |
| Teil 3 | 1754 bestanden, 22 übersprungen | 0 |
| ruff und ruff format, `backend`, `scripts` und `ci` | sauber | je 0 |
| pyright (`latest`, 1.1.414) | 0 Fehler | 0 |
| vulture | sauber | 0 |
| Vue: typecheck und build, Abhängigkeiten genau nach Lockdatei, ohne Netz | sauber, 3 Bündel | je 0 |
| `tsc` über `ci/playwright` | sauber | 0 |

**Auf e621c51 wiederholt, ohne Docker:** 5277 bestanden und 82 übersprungen in drei Teilen (1747 und 40, 1756 und 30, 1774 und 12), zusammen 5359, gleich der Zahl gesammelter Fälle, je Exit 0. ruff, ruff format, pyright und vulture je Exit 0.

Summe: 5246 bestanden und 82 übersprungen, zusammen 5328, gleich der Zahl gesammelter Fälle (5328 von 5629). Der Testsatz lag nicht vor, `PII_TESTSET_DIR` zeigte auf einen leeren Ordner. `tsc` über `ci/playwright` stammt aus dem Lauf davor, dort ist seither nichts geändert.

## Umgebung

| Teil | Stand |
|---|---|
| stable34 | `3fee0da9c2c09443d93408c737d96457727204d9` |
| stable33 | `caf4c654c35f1ec7a097af5aa1b310ccc52dd6cc` |
| stable35 | `d18023d0f11bcd77e6f5ad255a89d001587a8d49` |
| Abbild PHP 8.2 | `php@sha256:842748bc4526d4c3c56501fd314e2d75d1005e8a45b7a40f9768ee820df0a6d6` |
| Abbild PHP 8.3 | `php@sha256:9e2a4e9b1704c05cc469fddbf9b0f0f205e2bb13efd249bbad177289ebdc5c7c` |

- Bind-Mount auf den Worktree phase04-p45. sha256 von `BackendOnly.php` außen und im Container gleich: `0c87a019f8420053f3f0e2c38eab5d8230f34c5df23b1416ad199c5f3c154e23`
- Tor offen am 27.12. um 01:59 mit 4606352 KiB und um 02:54 mit 4364092 KiB, je ohne laufenden Container und ohne andere Testreihe. Tiefster Wert 2482504 KiB, kein Abbruch.
- Frühere Läufe: Tor offen am 27.12. um 00:14:17 mit 5728072 KiB und um 01:10:25 mit 4865924 KiB, je ohne laufenden Container und ohne andere Testreihe. Tiefster Wert 3248564 KiB, kein Abbruch.
- Ein Container zur Zeit, höchstens 2 GB. Am Ende sind eigene Container, `php/vendor` und `php/.phpunit.cache` entfernt. Fremde Container nicht angefasst.
- Messskripte und Ausgaben: `C:\Users\Student\pii-0445-handoff`, der erste Lauf in `out2\lauf1`, die Behebung in `out2\behebung`, der Lauf auf 704b7ad in `out2\lauf2`, der auf 8467880 in `out2\lauf3`, die Messung zu N2 und N3 in `out2\live34.txt`. Nichts davon im Repo.

## Abweichungen vom Plan

1. **Produktcode in diesem Plan** (Hauptsitzung): Der Plan sah nur Messungen vor, die drei Funde sind auf demselben Zweig behoben.
2. **Reihenfolge getauscht** (Hauptsitzung): Task 2 vor Task 1. Der letzte Schlusslauf enthält beide.
3. **MariaDB und PostgreSQL im selben Container**, die drei Suiten auf stable34 gleichzeitig (Owner-Ja zur Speicherregel).
4. **app_api aus lokalen Abbildern**, der Quellcode des Servers enthält es nicht. Zum Lesen und Kopieren lagen kurz `pii-0445-cp` an, nie gestartet, wieder entfernt.
5. **Angriff vorher auf 35 zuletzt gemessen** (im Lauf auf 704b7ad, danach nicht wiederholt): Dafür lagen die drei Controller aus 2114bf4 kurz im Worktree, danach mit `git checkout` zurückgeholt.
6. **Eigener Test berichtigt, bevor er committet wurde:** Zwei Fälle für ack waren aus dem falschen Grund rot, mein Meldegrund war ungültig.
7. **Eigener Fehler, vom Schlusslauf gefunden:** Die neuen Fälle zu W1 lasen eine Datei schon beim Einsammeln, `test_collection_reads_no_files.py` war rot. Behoben mit c5cc8b9, danach lief die ganze Python-Suite noch einmal.
8. **Einmal rot unter Last:** Ein Zeittest in `test_ci_convert_corpus.py` brauchte 1,88 statt höchstens 0,9 Sekunden, während drei Teile gleichzeitig liefen. Test und Skript sind hier nicht geändert, allein und im zweiten Durchgang grün.
9. **`companion.py` und `status.py` mitgeändert:** nötig, damit die neue Karte keinen falschen Alarm zeigt.
10. **Abnahmezeile zu den Übersetzungen überholt:** Der Plan verlangt `php/l10n` und `backend/l10n` gleich wie auf a322839. Mit den vom Owner freigegebenen neuen Texten (`storage_full`, `not_readable`, `companion_missing`) geht das nicht mehr, der Vergleich endet mit 1.
11. **Eigene Zeile über der Länge,** vom Gate gefunden: d2cf00e war bei `ruff` rot, b46aca1 ebenso, 0e13c75 behebt es. Der ganze Python-Lauf danach ist sauber.
12. **Neue Commits an `companion.py`** ändern Produktcode, von der Hauptsitzung beauftragt. Dasselbe gilt für die Behebung der fünf Befunde aus dem Code-Review.
13. **Eigener Irrtum, zurückgenommen:** 28ac8e0 gab der Ablage der Kopie eine eigene Grenze. Die Messung am echten Server zeigte, dass curl sie schon begrenzt, f4bac17 nimmt sie zurück.
14. **Container einmal von der Speicherwache gestoppt:** am 27.12. um 04:58 bei 1484480 KiB. Die Messung davor zählt nicht, sie lief nach neuem Öffnen des Tors ganz von vorn.

## Nicht geprüft

- die Admin-Seite im Browser am echten Server mit abgewiesenem Backend: gemessen ist die Antwort, die "Erneut prüfen" bekommt, die Karte selbst mit gefälschter Antwort. `admin.spec.ts` hat einen neuen Fall, der erst am Runner läuft.
- WR-01, WR-02, N2 und N3 auf 33 und 35 und mit HaRP; verworfene Pakete einer Firewall. Gemessen ist ein Rückweg, der verbindet und nicht antwortet.
- der Ablauf der 14 und 45 Tage in echter Zeit, belegt ist er mit gestellter Uhr
- H2 am laufenden Server, und ob das Geheimnis über `options` abgreifbar ist
- Fund 3 mit HaRP, mit einem Reverse Proxy und mit einer echten zweiten ExApp; gemessen ist eine registrierte zweite Kennung mit eigenem Geheimnis
- die neue Matrix am Runner
- Team-Ordner auf 33 und 35, mit erweiterten Rechten (ACL), auf MariaDB und PostgreSQL
- MariaDB und PostgreSQL auf 33 und 35
- die Karten in der echten Seite des Servers, in dunklem Design und bei 768 px; `review.spec.ts` lief nicht
- der echte Container als Quelle der Kopie und Fälle mit Containermarker
- echte SMB-, WebDAV- und S3-Speicher, cron über mehrere Stunden

## Übergaben

- **Push:** war zurückgehalten, weil das Repo öffentlich ist. Seit dem 30.12.2026 frei zur Vorlage, freigeben muss der Owner genau einen SHA.
- **secure-phase:** T-01-12-01, T-01-18-05, H2 und H3, siehe oben.
- **Erledigt:** ein Satz mehr in `docs/install*.md`, vom Owner freigegeben, siehe Task 1.
- **Owner:** ob und wie der Befund zu AppAPI gemeldet wird.
- **Hauptsitzung:** ob PostgreSQL in php.yml dazukommt.
- **Tor zum Zusammenführen** aus 04-42: Code-Review über alle vier Pläne samt d94e4a9, 173a8e6, 8467880, 6faf30a und 69e7c1e, secure-phase über T-04-130 bis T-04-158, dann main, dann die Freigabe des Owners für genau einen SHA.
- **Abnahme-Instanz:** Beide Hälften auf denselben Stand bringen. `occ app:disable` und `occ app:enable` reichen, damit der CleanupJob eingetragen wird (04-43, IN-06).
- **Phase 10:** Liste zu `updated_at` und `expires_at`.
- **Beleg am Runner** (php.yml, python.yml, sandbox.yml, deploy-harp.yml) durch den Plan, der pusht. deploy-harp.yml belegt dann auch Fund 3 mit dem echten Container.

## Bedrohungen

| Bedrohung | Stand |
|---|---|
| T-04-156 | belegt, Tabelle in Task 1 |
| T-04-157 | belegt auf 33, 34 und 35, auf 34 mit drei Datenbanken |
| T-04-158 | belegt auf 33, 34 und 35 |
| T-04-162, T-04-164 | behoben und nachgeprüft, Rest niedrig |
| T-01-12-01 | Angriff behoben und gemessen, Eintrag in 01-SECURITY.md erneuert |

## Self-Check: bestanden

Commits und Dateien geprüft, die Zahlen stammen aus den Ausgabedateien in `out2`, kein eigener Container läuft, kein Push. Keine Platzhalter und keine Stubs in den geänderten Dateien.
