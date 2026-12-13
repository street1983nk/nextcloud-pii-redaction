---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 32
subsystem: job-service, db, review-ui, l10n
tags: [gap-closure, L-02-11, rate-limit, batch-start, trilingual]
requires: [02-29, 02-30, 02-31]
provides: [reason too_many_conversions, Summengrenze je Nutzer, Toast DE/EN/FR]
affects: [Reason-Liste PHP/Python, JobMapper, JobService::start, JobController, startToast, acht Kataloge]
tech-stack:
  added: []
  patterns: [Summenzaehlung ueber zwei countFrom-Abfragen, Tor vor dem Anlegen des Auftrags]
key-files:
  created:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-32-texts.log
  modified:
    - php/lib/Model/Reason.php
    - backend/src/pii_redaction_backend/model.py
    - ci/playwright/helpers.ts
    - php/lib/Db/JobMapper.php
    - php/lib/Service/JobService.php
    - php/lib/Controller/JobController.php
    - php/src/startToast.ts
    - php/l10n/{de,de_DE,en,fr}.{json,js}
    - php/tests/Unit/ModelTest.php
    - php/tests/Unit/JobServiceTest.php
    - php/tests/Unit/JobControllerTest.php
    - backend/tests/test_model.py
    - backend/tests/test_php_schema.py
    - backend/tests/test_trilingual.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
decisions:
  - "too_many_conversions ist kein isPrecheckRefusal und erreicht toFailed nie: die Ablehnung faellt in start() vor dem Anlegen eines Auftrags, es entsteht keine Karte und keine Benachrichtigung, nur der Start-Toast"
  - "Owner-Freigabe 2026-12-13: summe-drei (offene Analyse-Auftraege plus render_timeout-beendete der letzten 3600 s als eine Summe, Schwelle 3, nur DOCX und ODT); Restwirkung sechs Minuten je Nutzer und Stunde akzeptiert (accept T-02-80)"
  - "Das Tor sitzt hinter findOpenFor: ein Klick auf eine Datei mit laufender Analyse antwortet den laufenden Auftrag (der genauere Satz gewinnt), die Grenze trifft nur Starts, die einen neuen Auftrag anlegen wuerden"
  - "429 (STATUS_TOO_MANY_REQUESTS) als ehrliche Antwort der Grenze; ohne Eintrag in REFUSAL_STATUS waere es 404"
requirements: [SAFE-01, JOB-05]
metrics:
  duration: ca. 56 min
  completed: 2026-12-13
---

# Phase 2 Plan 32: Grenze je Nutzer für Umwandlungen (L-02-11) Summary

Ab drei eigenen Lasten (offene Analyse-Aufträge plus in den letzten 60 Minuten mit render_timeout beendete Aufträge, als eine Summe) lehnt der Start einer weiteren DOCX oder ODT mit 429 und dem Grund too_many_conversions ab, bevor ein Auftrag entsteht; der Nutzer liest einen freigegebenen Zwei-Wege-Satz als Fehler-Toast in DE, EN und FR. Der Stapelstart wird damit nachweislich bei drei gestoppt, PDF-Starts und andere Nutzer bleiben unberührt.

## Tasks

| Task | Name | Commit |
|---|---|---|
| 1 | Grund too_many_conversions, Toast-Entwurf und Begründung der Zählweise | abe04da |
| 2 | Owner gibt Text, Zählweise, Schwelle und Restwirkung frei (Checkpoint, "summe-drei (Empfohlen)" und "Freigeben (Empfohlen)" am 2026-12-13) | b2f2b32 |
| 3 | Zählabfragen, Tor im Start, 429, Toast und Tests | 44d985c |

## Was gebaut ist

- Reason.php und model.py: `too_many_conversions` als letzter Eintrag (20 Zeichen, Spalte 32). Nicht in `isPrecheckRefusal()`, die Begründung steht im Docblock: das Wort erreicht toFailed nie, die Ablehnung fällt in start() vor dem Anlegen eines Auftrags. Spiegellisten (test_php_schema, test_model, helpers.ts, ModelTest.php in der Fehlerliste) nachgezogen.
- JobMapper: `countOpenAnalyze(uid)` (initiator_uid, task analyze, status queued oder analyzing; confirm zählt nicht) und `countRecentTimeouts(uid, since)` (initiator_uid, status failed, reason render_timeout, updated_at >= since), beide über countFrom, keine nackte Zeitfunktion (Gate-Regel 20), kein Formatfilter und kein Knoten-Lookup (Gate-Regel 4).
- JobService: `MAX_OWN_LOAD = 3` und `TIMEOUT_WINDOW_SECONDS = 3600` mit Begründungskommentar aus der Messung (Lauf 46177278034, Commit 1dee877: exit 137 nach 125,2 CPU-s, Tor nach rund 120 000 ms, ohne Jail über 900 CPU-s). Tor in start() nach Mime-, E2E- und Etag-Prüfung, vor der Transaktion, nur wenn FORMATS[$mime] nicht pdf ist und findOpenFor nichts Offenes auf der Datei findet; die Summe beider Zählungen >= 3 ergibt `refused(Reason::TooManyConversions)`. Kein eigener Logeintrag (der Controller protokolliert jede Startablehnung mit Grund).
- JobController: `'too_many_conversions' => Http::STATUS_TOO_MANY_REQUESTS` in REFUSAL_STATUS.
- startToast.ts: case `too_many_conversions` mit dem freigegebenen Quelltext, ToastType.ERROR (bleibt stehen bis zum Schließen). Schlüssel in allen acht Katalogen, de und de_DE wortgleich; `npm run build` grün.
- 02-TEXTS.md: Gruppe 10 mit Toast-Zeile, Begründungs-Stichpunkten (Zählweise, Schwelle, Fenster), Freigabezeile vom 2026-12-13 und eigenem Freigabe-Abschnitt (Muster der Gruppen 7 bis 9).

## Tests

- test_trilingual: `test_the_too_many_conversions_toast_is_in_every_language` (Toast-Case mit ERROR, beide Katalogformen in vier Sprachcodes, de == de_DE, zwei Sätze unter 240 Zeichen, französische Prüfungen) plus Selbsttest auf weggelassenem, leerem, unübersetztem und umformuliertem Schlüssel. Tor vor der Umsetzung rot belegt (raw/02-32-texts.log Abschnitt 7.1).
- JobServiceTest, Tabelle a bis h (DataProvider): drei Ablehnungen (b drei beendete render_timeout; c Stapelstart: drei OFFENE Aufträge ohne einen einzigen beendeten; d Summe zwei offene plus ein beendeter) ohne neue Zeile in pii_jobs und ohne Benachrichtigung; fünf Positivkontrollen (a zwei beendete, e PDF-Start, f Zeitfenster bei 3601 s, g anderer Nutzer, h anderer Grund render_failed). Dazu Fall i `testARunningAnalysisOnTheSameFileWinsOverTheLimit`: drei offene Aufträge plus Klick auf die Datei mit laufender Analyse antwortet den laufenden Auftrag; dieselbe Datei mit neuem Etag trifft danach die Grenze.
- JobControllerTest: `testTooManyConversionsAnswers429WithTheReasonOnly` (429, Body nur `{reason}`, no-store).

## Verify (lokal, Exit-Codes in raw/02-32-texts.log)

- pytest -p no:xdist: test_trilingual + test_php_gates + test_php_schema 103 passed; test_ui_assets + test_public_texts 37 passed; test_model + test_playwright_contract 29 passed; alle Exit 0
- Voller Lauf auf dem Endstand: 2102 passed, 114 skipped, 0 Warnungen, Exit 0 (tests/out/pytest-02-32-task3.log)
- npm run build: Exit 0 (nur die zwei alten vite-Hinweise)
- ruff check, ruff format --check, pyright (latest, --pythonpath), vulture: alle Exit 0
- Abnahme-Greps des Plans: alle erfüllt (Werte im raw-Log Abschnitt 7.4)
- Textmessung Task 1: EN 164, DE 189, de_DE 189, FR 185 Zeichen, je zwei Sätze; Zeilenprüfung mit Positivkontrolle grün, Gegenprobe ohne die Zeile rot (raw-Log Abschnitte 1 bis 3)

## Deviations from Plan

1. **Zeichenzahlen berichtigt:** Der Plan schätzte DE 188, EN 162, FR 183; gemessen sind DE 189, EN 164, FR 185 (alle unter 240). Wortlaut unverändert, nur die Zahlen in 02-TEXTS.md tragen die Messung.
2. **findOpenFor vor dem Tor:** Der Plan verlangt das Tor "vor der Transaktion" UND (Fall i) "nach findOpenFor". Umgesetzt mit einem vorgezogenen findOpenFor-Aufruf vor dem Tor: findet er einen offenen Auftrag auf der Datei, greift die Grenze nicht und die Transaktion (die findOpenFor ohnehin erneut liest) antwortet den laufenden Auftrag. So gelten beide Plansätze zugleich.
3. **Fall i erweitert:** Nach der Reihenfolge-Prüfung wechselt der Test das Etag und belegt, dass dieselbe Datei als NEUER Start die Grenze trifft (Gegenprobe, dass nicht die Datei, sondern der offene Auftrag das Tor umgeht).
4. **Beleg-Log:** raw/02-32-texts.log nach dem Muster von 02-30 angelegt (Messskripte unter backend/tests/out sind gitignoriert, ihr Quelltext steht im Log). Nicht im Plan gefordert, folgt der Beleg-Regel.
5. **ruff format:** hat einen neuen assert in test_trilingual.py umgebrochen (nur Formatierung, Tor blieb grün).

Sonst wie geplant.

## CI-Zusicherung (erbracht, Push mit Owner-Freigabe 13.12.)

- Gepusht als origin/phase-02 = 94b635f.
- **PHPUnit-Job von php.yml, Lauf 49094244242: OK (360 tests, 3202 assertions), Ergebnis success.**
  Das sind genau zehn Tests und 111 Zusicherungen mehr als im Lauf davor auf 1822a2b
  (49063311036: OK 350 tests, 3091 assertions), also die neun Fälle JobServiceTest a bis i
  plus JobControllerTest 429. php -l meldet für JobServiceTest.php keinen Syntaxfehler.
- Python gates 49094244152, Security scans 49094244151: success.
- Das Bild des Toasts und die Textprüfung am Bild liefert Plan 02-39.

### Befund am selben Lauf, NICHT aus diesem Plan

Die Containersuite (sandbox.yml, Lauf 49094244223) ist auf amd64 rot, auf arm64 grün. Der
Fehlschlag liegt in `backend/tests/test_server_guard.py:687`, Modus socket: "the allowed canary
counted 0 connections". Dieser Plan fasst weder den Wächter noch diesen Test an, und die
Entscheidung des Wächters ist unverändert: `allowed=3 blocked=1` steht wortgleich im grünen
Vorlauf auf 1822a2b. Abweichend ist allein der Zähler der Kanarie, dort 1, jetzt 0.

Ursache gelesen, nicht vermutet: `Canary.connected()` zählt in
`backend/tests/probes/server_guard_probe.py` im `setup()` des Handlers, also erst im
Arbeitsfaden des `ThreadingHTTPServer`. Im Modus socket verbindet die Probe roh und wartet auf
keine Antwort, der `connect()` kehrt schon nach dem Handschlag im Kern zurück. Liest die Probe
`allowed_canary.connections`, bevor der Arbeitsfaden `setup()` erreicht hat, steht dort 0,
obwohl die Verbindung zugelassen und aufgebaut war. Im Modus httpx gibt es dieses Loch nicht,
weil der Client eine echte Antwort abwartet (`canary_allowed=2`, stabil in beiden Läufen).

Richtung: Die Lücke erzeugt nur falsche Rote, keine falschen Grünen, denn eine blockierte
Verbindung würde `allowed` senken und `blocked` heben. Das Produkt braucht hier keinen Fix, die
Messkette braucht ein begrenztes Warten auf den Zähler vor dem Lesen, die Schwelle >= 1 bleibt.
Eigene kleine Aufgabe, siehe Offen.

## Threat Flags

Keine neuen Flächen über das Threat-Modell des Plans hinaus. T-02-05 und T-02-76 mitigiert (Summengrenze vor dem Auftrag, eq initiator_uid in beiden Abfragen plus Test g zur Nutzertrennung, Antwort trägt nur das Grundwort); T-02-77 und T-02-80 accept wie vom Owner am 13.12. bestätigt.

## Known Stubs

Keine.

## Offen

- Keine offenen Punkte dieses Plans: CI-Zusicherung erbracht, ROADMAP-Haken gesetzt.
- Fremder Befund zur Nacharbeit (eigene Aufgabe, nicht Teil von 02-32): das Wettrennen im
  Kanarien-Zähler von `server_guard_probe.py` im Modus socket, siehe Abschnitt oben.

## Self-Check

- Commits abe04da, b2f2b32 und 44d985c sind vorhanden.
- Alle genannten Dateien sind geändert beziehungsweise angelegt und eingecheckt.
