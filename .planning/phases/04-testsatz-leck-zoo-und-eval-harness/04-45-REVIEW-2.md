---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
reviewed: 2026-12-30T12:56:12Z
depth: deep
diff: 891ac12..76f7ed3 (gepusht als 6e3b4ab, Produktcode auf HEAD e99b269 unverändert)
files_reviewed: 27
files_reviewed_list:
  - backend/src/pii_redaction_backend/api/status.py
  - backend/src/pii_redaction_backend/companion.py
  - backend/src/pii_redaction_backend/main.py
  - backend/src/pii_redaction_backend/nc.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/tests/drip_server.py
  - backend/tests/test_api_routes.py
  - backend/tests/test_companion.py
  - backend/tests/test_main.py
  - backend/tests/test_nc.py
  - backend/tests/test_owner_name_guard.py
  - backend/tests/test_queue_silence.py
  - backend/tests/test_runner.py
  - backend/tests/test_store_metadata.py
  - backend/tests/test_zoo_acrobat.py
  - backend/tests/test_zoo_builder_com_paths.py
  - backend/tests/test_zoo_person_fields.py
  - backend/tests/test_zoo_stage_b.py
  - ci/owner_name_guard.py
  - ci/zoo/build_windows.ps1
  - php/lib/Controller/QueueController.php
  - php/lib/Db/JobMapper.php
  - php/lib/Service/ExAppService.php
  - php/lib/Service/JobService.php
  - php/tests/Unit/BackendStateTest.php
  - php/tests/Unit/QueueControllerTest.php
  - php/tests/Unit/QueueMapperTest.php
findings:
  critical: 0
  warning: 3
  info: 5
  total: 8
  necessity: 0
status: issues_found
---

# Phase 4 Plan 45: Zweites Code-Review, 891ac12 bis 76f7ed3

**Geprüft:** 2026-12-30, Code-Stand 76f7ed3
**Tiefe:** deep
**Stand:** issues_found, 0 kritisch, 3 Warnungen, 5 Hinweise

## Zusammenfassung

Kein kritischer Fund. Die fünf Befunde aus `04-45-REVIEW.md` sind im Code geschlossen. Alle drei Warnungen betreffen Aufrufe des Containers in Nextcloud:

- **WR-01**: Ein einziges Lebenszeichen ohne Antwort kostet die ganze Analyse. Frist, Takt und Zeitgrenze passen nicht zusammen.
- **WR-02**: Das ist der "gestörte Dateiabruf" aus N-09. Er wiegt schwerer als beschrieben: Jede Analyse endet beim ersten Versuch endgültig und mit falschem Grund, die Admin-Seite bleibt grün.
- **WR-03**: Eine erlaubte, sehr lange PDF-Seite scheitert immer an der Rückmeldung. Seit 76f7ed3 kann ein einzelner Nutzer damit neue Prüfungen für alle bis zu 15 Minuten sperren.

**Grundlage:** Python mit eigenen kleinen Skripten im Scratch ausgeführt (echter `Runner`, echter Client, Server auf der Loopback-Adresse, Wächter mit erfundenem Namen). PHP und PowerShell nur gelesen. pytest lief nicht: Es waren nur 4,1 bis 4,2 GB RAM frei, 4 GB sollten frei bleiben. "Belegt durch Ausführung" heißt selbst nachgestellt.

## Narrative Findings (AI reviewer)

## Warnings

### WR-01: Ein Lebenszeichen ohne Antwort kostet die ganze Analyse

**File:** `backend/src/pii_redaction_backend/runner/runner.py:97` und `:632-641`, `backend/src/pii_redaction_backend/nc.py:137-140`, `php/lib/Db/JobMapper.php:47`, `php/lib/Controller/QueueController.php:168-171`
**Klasse:** WARNING, belegt durch Ausführung. Bei 60 Sekunden ohne ein Byte vorbestehend. Die neue Grenze von 90 Sekunden für tröpfelnde Antworten (bd119e1) hilft dem Lebenszeichen deshalb nicht.

**Issue:** Das Lebenszeichen läuft streng nacheinander: 30 Sekunden Pause, Anfrage, wieder 30 Sekunden Pause. Die Reservierung einer Analyse gilt 120 Sekunden und lässt sich nach Ablauf nicht mehr verlängern. Eine unbeantwortete Anfrage endet erst nach 60 Sekunden (Lesegrenze) oder 90 Sekunden (`ANSWER_SECONDS`).

**Ablauf:**
1. Sekunde 0: Ein Lebenszeichen kommt an, die Reservierung gilt bis Sekunde 120.
2. Sekunde 30: Das nächste geht hinaus und bleibt unterwegs hängen, die PHP-App sieht es nie.
3. Sekunde 90: Die Lesegrenze greift, Ergebnis `UNREACHABLE`. Die Reservierung lebt noch 30 Sekunden.
4. Der Runner wartet trotzdem die volle Pause. Bei Sekunde 120 ist die Reservierung abgelaufen, die PHP-App antwortet 409.
5. Der Runner bricht die Analyse ab und löscht den Ordner. Der Auftrag beginnt von vorn, nach drei Ausgaben endet er als `repeatedly_stuck`.

**Beleg:** echtes `Runner._heartbeat` mit gestellter Uhr gegen die Regel aus `progress()`:

| Ein Lebenszeichen hängt | Folge |
|---|---|
| 5 Sekunden | Analyse läuft weiter |
| 60 Sekunden | 409 beim nächsten, Analyse abgebrochen |
| 90 Sekunden | 409 beim nächsten, Analyse abgebrochen |

**Einschränkung:** Verarbeitet die PHP-App die Anfrage nur verspätet, aber noch rechtzeitig, verlängert sie die Reservierung, und nichts geht verloren. Auch eine Stufenmeldung in dieser Zeit rettet den Auftrag. Betroffen sind lange Schritte ohne Stufenwechsel. Ein Auftrag `apply` hat 300 Sekunden und ist nicht betroffen.

**Fix:** Eine eigene, kurze Grenze für das Lebenszeichen und nach einem Fehlschlag eine kurze Pause. Im schlechtesten Fall sind das 30 + 20 + 5 Sekunden bis zum nächsten Versuch.
```python
HEARTBEAT_RETRY_SECONDS: Final = 5.0
HEARTBEAT_ANSWER_SECONDS: Final = 20.0

pause = HEARTBEAT_SECONDS
while not work.done():
    await self._sleep(pause)
    if work.done():
        return
    try:
        async with asyncio.timeout(HEARTBEAT_ANSWER_SECONDS):
            outcome = await self._progress(...)
    except TimeoutError:
        outcome = nc.Outcome.UNREACHABLE
    pause = HEARTBEAT_SECONDS if outcome.arrived else HEARTBEAT_RETRY_SECONDS
    ...
```
Test: ein hängendes Lebenszeichen, danach muss vor Ablauf von `LEASE_ANALYZE` ein weiteres ankommen. Heute hält kein Test die Werte beider Hälften gegeneinander.

### WR-02: Beim Dateiabruf gilt die Seite eines Vermittlers als Entscheidung der PHP-App (bekannt als N-09, schwerer als beschrieben)

**File:** `backend/src/pii_redaction_backend/runner/runner.py:736-744`, `backend/src/pii_redaction_backend/nc.py:778-787`, Vergleich mit `nc.py:517-531`
**Klasse:** WARNING, 403 und 404 belegt durch Ausführung, 200 ohne Etag nur gelesen

**Issue:** Seit dc81bb5 zählt eine Antwort ohne OCS-Hülle bei jeder Rückmeldung als "nicht angekommen". Der Dateiabruf hat diese Prüfung nicht bekommen. Dort gilt jedes 4xx außer 408, 409 und 429 als Entscheidung der PHP-App, auch wenn ein Vermittler es geschickt hat. Der Kommentar in Zeile 739 ("the same rule as for every report") stimmt seitdem nicht mehr. Für die Gegenrichtung sagt `ExAppService::output()` (`php/lib/Service/ExAppService.php:223-225`) ausdrücklich, dass ein 403 oder 404 von einem Vermittler stammen kann und nichts entscheidet.

**Ablauf:**
1. Ein Vermittler beantwortet nur `GET .../files/{id}` mit einer eigenen 403- oder 404-Seite. Handshake, Warteschlange und Rückmeldungen gehen durch.
2. Der Runner meldet `failed` mit `not_readable`, die PHP-App nimmt das an.
3. Der Auftrag ist beim ersten Versuch endgültig beendet, ohne die sonst üblichen drei Ausgaben. Der Nutzer liest, seine Datei sei nicht lesbar.
4. Die Admin-Seite zeigt weiter "verbunden", neue Prüfungen starten und enden genauso.

**Beleg:** echter `Runner` und Client, nur die Dateiroute gestört, drei Runden:

| Antwort der Dateiroute | Rückmeldung | `/status` |
|---|---|---|
| 403 mit HTML | dreimal `failed`, `not_readable`, angenommen | `ok`, `ok`, `ok` |
| 404 mit HTML | dreimal `failed`, `not_readable`, angenommen | `ok`, `ok`, `ok` |
| 503 | keine, der Auftrag wird neu ausgegeben | `ok`, `ok`, `ok` |

Eine Anmeldeseite mit 200 hat keinen Kopf `X-Pii-Etag` und nimmt denselben Weg.

**Warum schwerer als N-09:** `04-SECURITY.md` nennt den Fall niedrig und "kein Fehler des Rückwegs". Der Abruf ist aber ein Aufruf des Containers in Nextcloud, und die Folge ist die aus T-04-164: ein dauerhafter Fehler, den niemand gemeldet bekommt. Es gehen keine Daten verloren, deshalb nicht kritisch.

**Fix:**
- Ein 4xx beim Abruf nur mit OCS-Hülle als Entscheidung werten, den Körper dafür begrenzt lesen. Sonst `http_status=None`, dann greift die Regel "neu ausgeben, höchstens dreimal". Die eigenen Absagen des `GatewayController` tragen die Hülle.
- Ein 200 ohne den Kopf `X-Pii-Etag` ebenso behandeln, denn die PHP-App setzt ihn immer.
- Fehlgeschlagene Abrufe mit einer eigenen Art an `companion.note_report` geben, damit eine dauerhafte Störung sichtbar wird.

`test_a_source_refused_or_sent_broken_is_not_readable` (`backend/tests/test_runner.py:1728`) setzt eine Attrappe vor `fetch_source` und hält nur den Status fest. Es braucht je einen Fall mit und ohne Hülle über das echte `nc.fetch_source`.

### WR-03: Eine erlaubte lange PDF-Seite scheitert immer und kann neue Prüfungen für alle sperren

**File:** `backend/src/pii_redaction_backend/runner/runner.py:136` und `:664`, `backend/src/pii_redaction_backend/intake/limits.py:32`, `php/lib/Controller/QueueController.php:60` und `:256-262`, `backend/src/pii_redaction_backend/companion.py:200-232`
**Klasse:** WARNING, Container-Seite belegt durch Ausführung, PHP-Seite nur gelesen. Die verschiedenen Grenzen sind vorbestehend, die Sperre für alle ist neu (76f7ed3).

**Issue:** Beide Hälften haben verschiedene Obergrenzen für das Seitenbild. Der Container erlaubt Seiten bis 14400 pt, das sind bei 120 dpi 24000 Pixel, und prüft selbst nur gegen 100000. Die PHP-App nimmt höchstens 20000 Pixel an, also rund 12000 pt oder 4,2 Meter. Die Grenze von 50 Millionen Pixeln greift bei schmalen Seiten nicht. Seit 76f7ed3 zählt die Absage 400 als verlorene Rückmeldung.

**Ablauf:**
1. Ein Nutzer prüft ein PDF, dessen erste Seite 200 mal 14400 pt misst, etwa einen langen Ausdruck oder ein Banner.
2. Analyse und Rendern gelingen, `ack(review)` meldet die Höhe 24000. Die PHP-App antwortet 400 mit OCS-Hülle, der Client macht daraus `REJECTED`.
3. Der Auftrag wird noch zweimal ausgegeben, scheitert genauso und endet als `repeatedly_stuck`. Diese Datei lässt sich nie prüfen, und der Grund sagt nichts über die Seitengröße.
4. Liegen zwischen erster und letzter Absage 300 Sekunden, meldet `/status` `missing`. Das reicht bei einer Analyse ab etwa 30 Sekunden (120 Sekunden Reservierung plus Analyse, zweimal) oder wenn der Nutzer dieselbe Datei gleich noch einmal startet.
5. `startAllowed()` ist dann für alle Nutzer falsch. Das endet mit der nächsten angenommenen Rückmeldung einer Prüfung oder nach 15 Minuten. Neue Prüfungen sind gesperrt, also hilft nur ein schon wartender Auftrag.

**Beleg:** selbst erzeugte PDF, echtes `render.main`, echter Client und echtes `Runner._close` gegen einen Server, der nach der Regel aus `side()` antwortet:

| Seitenhöhe | Bild | Antwort | Zustand nach drei Versuchen |
|---|---|---|---|
| 11900 pt | 334 x 19834 | angenommen | in Ordnung |
| 12100 pt | 334 x 20167 | dreimal `rejected` | bei 125 s Abstand in Ordnung, bei 160 s `missing` |
| 14400 pt | 334 x 24000 | dreimal `rejected` | bei 125 s Abstand in Ordnung, bei 160 s `missing` |

**Fix:**
- In `render.page_dpi` auch die längste Seite begrenzen, die Seite steht dann wie bisher unter `reduced`. `MAX_SIDE` im Runner auf denselben Wert senken.
```python
MAX_RENDER_SIDE: Final = 20_000  # QueueController::MAX_IMAGE_SIDE

if width * height <= MAX_RENDER_PIXELS and max(width, height) <= MAX_RENDER_SIDE:
    return chosen
```
- Ein `REJECTED` zu einem einzelnen Auftrag sollte nicht allein alle sperren. Vorschlag: erst zählen, wenn Rückmeldungen zu mindestens zwei verschiedenen Aufträgen abgewiesen wurden.
- Ein Test, der `MAX_IMAGE_SIDE` aus der PHP-Datei liest und mit der Grenze des Containers vergleicht, dazu eine Seite mit 14400 pt.

## Info

### IN-01: Nach dem Einschalten fragt der Container manchmal erst nach 60 statt 15 Sekunden

**File:** `backend/src/pii_redaction_backend/companion.py:166-176` und `:341-342`
**Klasse:** Hinweis, belegt durch Ausführung
**Issue:** `enable_changed()` setzt den Zustand auf `unknown`, lässt aber `_reason` stehen. War die letzte Antwort 403 oder 404, wartet `_due()` weiter 60 Sekunden. Der Kommentar in Zeile 86 bis 90 verspricht höchstens `RETRY_SECONDS`. Nachgestellt: 404 bei Sekunde 0, Einschalten bei Sekunde 15, nächste Frage bei Sekunde 60. Wer die Admin-Seite öffnet, löst die Frage sofort aus.
**Fix:** In `enable_changed()` auch `_reason = ""` setzen.

### IN-02: Der Namenswächter übersieht zwei Fälle, die er nicht nennt

**File:** `ci/owner_name_guard.py:36-38`, `:126`, `:430-446`
**Klasse:** Hinweis, belegt durch Ausführung mit erfundenem Namen
**Issue:** Der Kopf der Datei zählt auf, was der Wächter nicht sieht. Zwei Fälle fehlen dort:
- **Kurzes Base64:** Läufe unter 64 Zeichen werden nicht gelesen. Ein Name allein ergibt 28 bis 40 Zeichen.
- **Auszeichnung in UTF-16:** `_markup` läuft nur über den UTF-8-Text. Ein Name, der in UTF-16 auf zwei Elemente verteilt ist oder als Zeichenverweis dasteht, bleibt unentdeckt, auch in einem Paket.

Dieselben Inhalte in UTF-8 findet er. Ein Hinweis auf eine tatsächliche Stelle im Baum ist das nicht.
**Fix:** `_markup` auch auf die UTF-16-Ansichten anwenden. Kurzes Base64 in die Liste der blinden Flecken aufnehmen oder `MIN_BASE64` senken und die Fehlalarme messen.

### IN-03: `test_queue_silence.py` gibt auch guten Antworten nur 100 Millisekunden

**File:** `backend/tests/test_queue_silence.py:39` und `:58-61`
**Klasse:** Hinweis, Gefahr sporadisch roter Läufe
**Issue:** `ANSWER_SECONDS` steht für den ganzen Test auf 0,1 Sekunden, auch wenn die Warteschlange wieder antwortet. Es folgen genau fünf Runden, fünf leere Antworten sind nötig. Dauert eine davon länger als 100 Millisekunden, ist der Test rot, obwohl der Code stimmt. Auf diesem Rechner dauerte eine Anfrage im Mittel 10 und höchstens 23 Millisekunden (200 Anfragen). Ein roter Lauf ist nicht beobachtet.
**Fix:** Nach dem Umschalten auf `EMPTY_QUEUE` die Grenze wieder auf einige Sekunden setzen.

### IN-04: Ein Löschauftrag, der immer wiederkommt, hält das Limit je Nutzer aufrecht

**File:** `php/lib/Db/JobMapper.php:533-542` und `:566-573`
**Klasse:** Hinweis, vorbestehend, nur gelesen, selten
**Issue:** `countRecentTimeouts` zählt Aufträge mit `render_timeout`, deren `updated_at` in der letzten Stunde liegt. `claimPurge` setzt `updated_at` bei jeder Ausgabe neu. Ablauf: Drei Umwandlungen eines Nutzers enden mit `render_timeout`, ihre Ordner lassen sich nicht löschen. `_purge` meldet dann nichts (`runner.py:1061-1068`), die Aufträge kommen etwa jede Minute wieder. Der Nutzer bekommt für DOCX und ODT dauerhaft `too_many_conversions`, und die Admin-Seite bleibt grün.
**Fix:** `updated_at` in `claimPurge` nicht ändern. Für die Reihenfolge reicht `lease_until`, und die Frist gilt für beendete Aufträge nicht.

### IN-05: `lastChild` ist nach jeder gelungenen Analyse leer

**File:** `php/lib/Service/ExAppService.php:95` und `:495-507`
**Klasse:** Hinweis, vorbestehend, nur gelesen
**Issue:** Der letzte Kindprozess einer Analyse ist `index` oder `index_ocr` (`runner.py:858` und `:898`). Beide Wörter fehlen in `CHILD_KINDS`, die PHP-App verwirft die Angabe. Für Nutzer nicht sichtbar, `ci/measure.sh:72-90` liest den Wert.
**Fix:** Beide Wörter in `CHILD_KINDS` aufnehmen.

## Die Schwerpunkte des Auftrags

| Frage | Ergebnis |
|---|---|
| Handshake ohne Ende | Passt. Die Grenze sitzt in der gemeinsamen Aufgabe, danach geht die nächste Frage hinaus. |
| Für immer grün | WR-02, dazu die angenommenen Reste N-08 bis N-10. |
| Für immer rot | Keinen dauerhaften Weg gefunden, aber einen falschen von bis zu 15 Minuten, den ein Nutzer wiederholen kann (WR-03). Die Warteschlange braucht höchstens fünf leere Antworten. |
| Uhren der Rückmeldungen | Passt. Getrennt je Art, ein 409 gilt als angekommen, eine Pause über 15 Minuten beginnt neu. |
| Token im UPDATE (`held`) | Passt für `review`, `confirm`, `verified`, `failed` und `progress`. Nach einer Sperre setzt `finish()` das Token vor jedem Versuch neu. |
| Doppelte oder verlorene Aufträge | Keinen neuen Weg gefunden. Eine zweite Rückmeldung nach verlorener Antwort bekommt 409, der Ordner bleibt bis zum Löschauftrag. |
| Löschen zu früh | Keinen neuen Weg gefunden. Aufgeräumt wird nach einer Runde ohne Auftrag oder einer Stunde ohne eine solche, dazu eine Stunde ohne Analyse. |
| Reihenfolge der Löschaufträge | Passt. `lease_until` ist nie NULL, also sortieren alle drei Datenbanken gleich. |
| Zeitgrenze des Abrufs | Passt. `reschedule` kann nach dem Auslösen nicht mehr laufen, der Abbruch kommt vorher an. |
| Antworten ohne OCS-Hülle | Warteschlange und Rückmeldungen richtig, Dateiabruf nicht (WR-02). |
| `build_windows.ps1` | Kein Fund. Die alte Identität wird auf jedem Fehlerweg nach dem Merken zurückgesetzt, ein offenes Word wird nie beendet. Ein abgeschossener Lauf bleibt wie dokumentiert Handarbeit. |

**N-06, N-08, N-10 und N-11:** Einschätzung geteilt, kein Grund für eine höhere Einstufung gefunden.

## Nicht geprüft

- **Tests nicht ausgeführt:** weder pytest noch PHPUnit. Die grünen Läufe sind Angaben aus dem SUMMARY. Eigene Mutanten habe ich nicht gebaut, die Aussagekraft der Tests ist nur gelesen.
- **Datenbanken:** sqlite, MariaDB und PostgreSQL nur am Code verglichen. PostgreSQL hat weiter keinen Lauf in `php.yml`.
- **PowerShell:** `build_windows.ps1` nur gelesen, kein Word gestartet.
- **Zoo-Dateien:** die neu gebauten DOCX und PDF nicht geöffnet, `manifest.stage_b.json` und die Rezepte nicht geprüft.
- **Digestdatei und Klarname:** `ci/owner_name_guard.json` nicht geöffnet, kein Vergleich mit dem echten Namen, kein Lauf über den Baum.
- **Umgebung:** AppAPI, HaRP und echte Vermittler. Die Störungen kommen von einem eigenen Server.
- **Texte:** READMEs, `PRODUCT.md`, `docs/install*` und beide `info.xml` gehören nicht zum Umfang.

---

_Geprüft: 2026-12-30T12:56:12Z_
_Prüfer: Claude (gsd-code-reviewer)_
_Tiefe: deep_
