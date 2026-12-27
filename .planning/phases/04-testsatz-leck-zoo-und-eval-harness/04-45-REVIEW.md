---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
reviewed: 2026-12-27T02:19:22Z
depth: deep
diff: 7db03f8..891ac12 (gemeinsamer Vorfahr a322839), Schwerpunkt e050d4b..891ac12
files_reviewed: 47
files_reviewed_list:
  - .github/workflows/php.yml
  - README.en.md
  - README.fr.md
  - README.md
  - backend/src/pii_redaction_backend/api/status.py
  - backend/src/pii_redaction_backend/companion.py
  - backend/src/pii_redaction_backend/logs.py
  - backend/src/pii_redaction_backend/main.py
  - backend/src/pii_redaction_backend/model.py
  - backend/src/pii_redaction_backend/nc.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/src/pii_redaction_backend/store/repo.py
  - backend/src/pii_redaction_backend/workers/soffice.py
  - backend/tests/conftest.py
  - backend/tests/test_companion.py
  - backend/tests/test_main.py
  - backend/tests/test_nc.py
  - backend/tests/test_runner.py
  - php/appinfo/info.xml
  - php/composer.json
  - php/l10n/de.json
  - php/l10n/en.json
  - php/l10n/fr.json
  - php/lib/AppInfo/Application.php
  - php/lib/BackgroundJob/CleanupJob.php
  - php/lib/BackgroundJob/PublishJob.php
  - php/lib/Controller/BackendOnly.php
  - php/lib/Controller/GatewayController.php
  - php/lib/Controller/HandshakeController.php
  - php/lib/Controller/JobController.php
  - php/lib/Controller/QueueController.php
  - php/lib/Controller/ReviewController.php
  - php/lib/Controller/SettingsController.php
  - php/lib/Db/JobMapper.php
  - php/lib/Listener/FileLifecycleListener.php
  - php/lib/Model/Reason.php
  - php/lib/Service/ExAppService.php
  - php/lib/Service/FileAccess.php
  - php/lib/Service/JobService.php
  - php/lib/Service/OverwriteGuard.php
  - php/lib/Service/PublishService.php
  - php/lib/Service/Suffix.php
  - php/src/ReviewPlaceholder.vue
  - php/src/admin.ts
  - php/templates/admin.php
  - php/tests/Unit/BackendRoutesTest.php
  - php/tests/Unit/BackendStateTest.php
findings:
  critical: 0
  warning: 2
  info: 3
  total: 5
  necessity: 0
status: issues_found
---

# Phase 4 Plan 45: Code-Review über den zusammengeführten Stand 04-42 bis 04-45

**Geprüft:** 2026-12-27, HEAD 891ac12
**Tiefe:** deep
**Stand:** issues_found, 0 kritisch, 2 Warnungen, 3 Hinweise

## Zusammenfassung

Kein kritischer Fund. Die Sperre gegen fremde ExApps, die Fristen und die Löschwege passen zusammen. Beide Warnungen liegen in `companion.py`:

- **WR-01** ist ein Rückschritt durch 04-45 selbst: Ein Handshake ohne Ende legt alle späteren Fragen lahm, bis der Container neu startet. Die Gesamtgrenze aus 04-42 greift dort nicht mehr.
- **WR-02**: Einige dauerhafte Fehler des Rückwegs bleiben für immer `unknown`, und die Admin-Seite zeigt dafür Grün. Das ist dieselbe Klasse Fehler, die 04-45 für 403 und 412 geschlossen hat.

**Grundlage:** Python gegen einen eigenen Server auf der Loopback-Adresse ausgeführt, PHP nur gelesen. 10 Testmodule des Backends, darunter Companion, Runner, `nc.py` und die PHP-Gates: 884 bestanden, 3 übersprungen, Exit 0. "Belegt durch Ausführung" heißt selbst nachgestellt.

**Zum Umfang:** 7db03f8 ist kein Vorfahr von HEAD, der gemeinsame Stand ist a322839. Der Vergleich zeigt deshalb Plan 04-41 rückwärts: neue Spendenlinks in beiden `info.xml` und gelöschte Testdateien. Das sind keine Änderungen dieses Zweigs. In der probeweisen Zusammenführung (`git merge-tree`) sind die Links weg, die Tests da und der CleanupJob eingetragen. Der einzige Konflikt liegt in `.planning/ROADMAP.md`.

## Narrative Findings (AI reviewer)

## Warnings

### WR-01: Ein Handshake ohne Ende blockiert jede weitere Frage bis zum Neustart

**File:** `backend/src/pii_redaction_backend/companion.py:149-179`, dazu `backend/src/pii_redaction_backend/runner/runner.py:113` und `:473-480`
**Klasse:** WARNING, Rückschritt durch 69e7c1e, belegt durch Ausführung

**Issue:** Es gibt höchstens einen Handshake zur Zeit, alle warten auf denselben, und `asyncio.shield` schützt ihn vor dem Abbruch durch einen Wartenden. Eine Gesamtgrenze hat er nicht: httpx begrenzt nur jeden einzelnen Leseschritt (60 s), nicht die ganze Antwort. Der Kommentar an `ASK_SECONDS` sagt das selbst und rechnet den Handshake zu den 300 Sekunden des Runners. Durch den Schutz bricht diese Grenze aber nur noch das Warten ab, nicht die Frage.

**Ablauf:**
1. Ein Vermittler vor Nextcloud beginnt eine Antwort auf den Handshake und liefert sie tröpfelnd oder ohne Ende.
2. `_ask()` endet nie, `_handshake()` gibt immer denselben Task zurück.
3. Der Vermittler wird repariert. Regelmäßige Prüfung, Runner und `/status` hängen sich weiter an den alten Task, es geht keine neue Frage hinaus.
4. Der Stand friert ein:
   - Stand `ok`: Die Admin-Seite bleibt grün, auch wenn die PHP-App danach fehlt.
   - Stand `unknown` oder `missing`: `may_work()` bleibt falsch. Der Container holt keine Aufträge und keine Löschaufträge mehr, bis er neu startet. Beendete Aufträge behalten ihre Zwischendaten dann bis zur zweiten Linie nach 45 Tagen.

**Beleg:** eine endlose Antwort, danach antwortet derselbe Server sofort mit 404, Zeiten verkürzt:

| Stand | nach der endlosen Antwort | Anfragen beim Server |
|---|---|---|
| 909a8ff, vor der Änderung | nächste Runde `missing`, richtig | good, drip, 404, 404, 404 |
| 891ac12 | drei weitere Runden `TimeoutError`, Stand bleibt `ok` | good, drip |

**Warum kein Test anschlägt:** `test_an_answer_that_never_ends_does_not_put_the_cleanup_off` (`backend/tests/test_runner.py:2063`) setzt für den Handshake eine Attrappe ein, die sich abbrechen lässt. Das echte `check_once` lässt sich seit 69e7c1e nicht mehr abbrechen. Damit ist die Zusage aus 04-42 ("Abruf und Nachfrage zusammen höchstens 5 Minuten") für den Handshake wieder offen.

**Fix:** Die Grenze gehört in den Task selbst. Mit dieser Änderung nachgestellt: Die nächste Frage geht hinaus, der Stand wird `missing`.
```python
# Longer than one read of nc.py may take; the whole answer has to fit.
HANDSHAKE_SECONDS: Final = 90.0

async def _ask() -> None:
    global _current
    try:
        async with asyncio.timeout(HANDSHAKE_SECONDS):
            status, version = await nc.fetch_handshake()
    except TimeoutError:
        status, version = None, None  # counts like an instance that cannot be reached
    except Exception as exc:
        ...
```
Tests: ein `Hanging` ohne Freigabe mit kurzer Grenze, danach muss eine zweite Frage hinausgehen. Dazu ein Runner-Fall mit dem echten `companion.check_once` statt der Attrappe.

### WR-02: Dauerhafte Fehler des Rückwegs bleiben `unknown`, die Admin-Seite zeigt Grün

**File:** `backend/src/pii_redaction_backend/companion.py:122-156`, Wirkung in `php/lib/Service/ExAppService.php:383-391`
**Klasse:** WARNING, belegt durch Ausführung (Container) und am Code (PHP)

**Issue:** Die PHP-App hält `unknown` für einen Zustand, der von selbst endet, und zeigt dann "Beide Apps sind verbunden". Drei Wege enden nicht von selbst:

| Weg | Ursache | Ergebnis |
|---|---|---|
| 200 ohne gültige Version | `NEXTCLOUD_URL` führt zu einer Anmelde- oder Sammelseite, die alles mit 200 beantwortet | `no_version` setzt `_failures` auf 0. 40 Antworten über 10 Stunden: `unknown` |
| Ausnahme beim Fragen | `NPA_NC_CERT` nennt eine CA-Datei, die fehlt | `_ask()` kehrt ohne Urteil zurück und zählt nichts. 4 Fragen: `unknown`, `checked_at` leer |
| 412 mit einzelnen Aussetzern | Dauerndes 412, dazwischen ab und zu keine Antwort | Jeder Aussetzer beginnt die fünf Minuten neu, jedes 412 setzt `_failures` auf 0. 4 Stunden mit einem Aussetzer je 19 Fragen: `unknown` |

**Ablauf (erster Weg):**
1. Der Admin sieht Grün, `startAllowed()` ist wahr.
2. Ein Nutzer startet eine Analyse. Der Container holt nichts, weil `may_work()` nur bei `ok` wahr ist.
3. Der Auftrag steht auf "In der Warteschlange" und läuft nach 14 Tagen ab, ohne Benachrichtigung (E2 aus 04-43).

Beim zweiten Weg endet zusätzlich der Runner: `Runner.run()` ruft `new_client()` vor seinem `try` auf, der Task stirbt mit `FileNotFoundError`. `/status` meldet trotzdem `ready: true`, weil dort nur geprüft wird, ob es ein Runner-Objekt gibt (`api/status.py:28`).

**Fix:** Eine Uhr für jeden Zweifel statt nur für 412: Wird der Stand `REFUSED_UNTIL_MISSING_SECONDS` lang ohne Unterbrechung nicht `ok`, gilt er als `missing`, mit dem letzten Grund im Protokoll. Die Zählung "dreimal in Folge nicht erreichbar" bleibt daneben bestehen. `enable_changed()` setzt die Uhr weiter zurück. Eine Ausnahme in `_ask()` muss durch dasselbe Urteil gehen, statt vorher zurückzukehren.
```python
except Exception as exc:
    LOGGER.error("companion check failed", extra={"exc_type": type(exc).__name__})
    status, version = None, None
```
`test_any_other_answer_starts_the_412_anew` ist dann für 500 und "keine Antwort" anzupassen, für 200 mit Version und 404 bleibt er richtig. `ready` sollte zusätzlich fragen, ob der Runner-Task noch läuft.

## Info

### IN-01: Nach einem Ausfall von gut 30 Sekunden steht die Warteschlange bis zu fünf Minuten

**File:** `backend/src/pii_redaction_backend/companion.py:203-208`
**Klasse:** Hinweis, belegt durch Ausführung, vorbestehend
**Issue:** 69e7c1e lässt `missing` nach 412 alle 15 Sekunden neu fragen, damit die Aufträge nicht auf die lange Runde warten. Für `missing` nach dreimal "nicht erreichbar" gilt das nicht. Ablauf: Nextcloud ist für ein Update im Wartungsmodus, drei Fragen scheitern, Stand `missing`. Die nächste Frage kommt erst nach 300 Sekunden, auch wenn Nextcloud nach 10 Sekunden wieder da ist. Früher geht es nur weiter, wenn jemand die Admin-Seite oder eine Prüfung öffnet.
**Fix:** `_due()` auch bei `missing` aus "nicht erreichbar" alle `retry_s` wahr werden lassen. Mit der gemeinsamen Uhr aus WR-02 ergibt sich das von selbst.

### IN-02: Der Abruf der Quelle hat keine Gesamtgrenze, so ein Auftrag läuft nie ab

**File:** `backend/src/pii_redaction_backend/nc.py:712-747`, `backend/src/pii_redaction_backend/runner/runner.py:585-599`, `php/lib/Db/JobMapper.php:228-244`
**Klasse:** Hinweis, nur gelesen, nicht nachgestellt
**Issue:** Zusammenspiel von 04-42 und 04-43. Liefert ein Speicher oder Vermittler die Datei tröpfelnd, bleibt jeder Leseschritt unter 60 Sekunden, und der Abruf endet nicht. Das Lebenszeichen verlängert währenddessen alle 30 Sekunden die Reservierung. `due()` verlangt aber eine abgelaufene Reservierung, also greift die Frist von 14 Tagen nicht. Der einzige Arbeitsplatz bleibt belegt, alle anderen Analysen warten. 04-42 nennt die fehlende Grenze nur für Rückmeldungen.
**Fix:** `asyncio.timeout` um `fetch_source`, großzügig nach `MAX_SOURCE_BYTES` bemessen. Danach wie ein abgebrochener Abruf behandeln, die Obergrenze von drei Ausgaben gilt dann.

### IN-03: Eine sehr späte Rückmeldung kann eine neue Ausgabe desselben Auftrags treffen

**File:** `php/lib/Controller/QueueController.php:230-293`, `php/lib/Service/JobService.php:613-633`, `php/lib/Db/JobMapper.php:125-143`
**Klasse:** Hinweis, nur gelesen, sehr selten
**Issue:** `ack` prüft das Token beim Lesen des Auftrags. Das spätere UPDATE prüft nur noch den Zustand, nicht das Token. Ablauf: Die Dateiprüfung in `ackReview` hängt mehrere Minuten an einem externen Speicher. Das Backend gibt nach drei Versuchen auf, die Reservierung läuft ab, es holt denselben Auftrag neu und leert den Ordner. Jetzt endet die alte Anfrage und setzt den Auftrag auf `review`. Das Backend bekommt 409 und löscht seinen Ordner. Die Prüfseite zeigt keine Seitenbilder, die Freigabe endet als `backend_state_lost`. Es geht kein Original verloren, es entsteht kein Leck.
**Fix:** Übergänge, die vom Container kommen, zusätzlich an `claim_token` binden, in derselben WHERE-Bedingung.

## Zusammenspiel der vier Pläne

| Frage | Ergebnis |
|---|---|
| 14 Tage gegen 45 Tage | Passt. Prüfung, Hinweise bestätigt und freigegeben sind dreimal 14, also 42 Tage ohne Arbeit im Container. Die Ausnahme beim Ablegen fertiger Kopien ist in beiden Dateien benannt. |
| Zweite Linie gegen wartende Aufträge | Passt. Sie läuft erst nach einer Stunde ohne Arbeit, bis dahin ist ein freigegebener Auftrag abgeholt. Bei knappem Speicher wartet er höchstens bis zu seinem Ablauf nach 14 Tagen. |
| Frist gegen Reservierung und Klick | Passt. `toExpired` prüft Zustand und Alter in derselben Anweisung. |
| Wiedereinreihen, Start der Kopie, Frist | Passt. `startCopy` ändert `updated_at`, bevor die Kopie geholt wird, `holdLost` sieht unter der Zeilensperre noch einmal nach. |
| Löschung während der Kopie | Passt. Der Auftrag endet, `toPublished` kommt zu spät, die eigene Kopie wird zurückgezogen. |
| Beenden | Passt. Alle Wartenden enden vor `companion.stop()`, danach entsteht kein neuer Handshake. Keine verlorene Ausnahme in `_ask()`. |
| Einschalten während einer laufenden Frage | Passt. Ein 412 von vorher beginnt nur eine neue Zählung. |
| Sperre gegen fremde ExApps | Passt. Jede der sechs Routen beginnt mit derselben Prüfung, der Client behält keine Cookies. Kein Weg vorbei gefunden. |

## Frühere Befunde, Stichprobe im Endstand

| Befund | Stand |
|---|---|
| 04-42 WR-01, Drosselung gilt als "nicht lesbar" | geschlossen, `is_refusal` gilt auch für den Abruf |
| 04-42 WR-02 und WR-04, zweite Linie zu früh | geschlossen durch die Stunde ohne Arbeit |
| 04-42, Antwort ohne Ende (Runden ohne Arbeit) | **für den Handshake wieder offen, siehe WR-01** |
| 04-43 WR-01, gescheitertes Löschen eines Ordners | geschlossen, beendet wird erst nach `NodeDeletedEvent` |
| 04-43 WR-02, laufende Kopie läuft ab | geschlossen durch `startCopy` |
| 04-44 WR-01 bis WR-06 | geschlossen, am Code nachgelesen |
| 04-44 N-WR-01, Grund bei entzogener Freigabe | geschlossen durch `outOfReach`, nur für den Auftraggeber und ohne Angaben zur Datei |
| 04-44 N-WR-02, abgeschnittene Kopie gilt als fertig | geschlossen, `begins()` unterscheidet "nicht lesbar" |

## Nicht geprüft

- **PHP nur gelesen:** kein PHP und kein Docker. Die Läufe auf Nextcloud 33 bis 35 und auf drei Datenbanken sind Angaben aus dem SUMMARY. PostgreSQL hat in `php.yml` keinen Lauf, das ist dort als offene Frage vermerkt.
- **AppAPI:** kein Quelltext auf dem Rechner gefunden. Die Reihenfolge "erst aktiv, dann `/enabled`" und das Setzen des Merkmals der Anmeldung habe ich aus dem SUMMARY übernommen.
- **Wege durch HaRP und echte Vermittler:** Die Auslöser von WR-01 und WR-02 sind mit einem eigenen Server nachgestellt, nicht mit einem echten Proxy.
- **Nicht gelesen:** die übrigen geänderten Tests, die `.js`-Sprachdateien, `ci/playwright`. `test_php_gates.py` lief, die Regeln selbst habe ich nicht einzeln geprüft.
- **Klarnamen:** Der Wächter aus 04-41 meldet in den neuen Zeilen dieses Zweigs nichts, seine Gegenprobe schlägt an. Über den ganzen zusammengeführten Baum lief er nicht, weil dort gesperrte Testsätze liegen.

---

_Geprüft: 2026-12-27T02:19:22Z_
_Prüfer: Claude (gsd-code-reviewer)_
_Tiefe: deep_
