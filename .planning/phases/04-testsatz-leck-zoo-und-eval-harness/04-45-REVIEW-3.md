---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
reviewed: 2026-12-30T15:05:00Z
depth: standard
diff: 6e3b4ab..1553a08 (Produktcode auf HEAD c8216e6 unverändert)
files_reviewed: 13
files_reviewed_list:
  - backend/src/pii_redaction_backend/companion.py
  - backend/src/pii_redaction_backend/intake/limits.py
  - backend/src/pii_redaction_backend/nc.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/src/pii_redaction_backend/workers/render.py
  - backend/tests/test_companion.py
  - backend/tests/test_heartbeat_lease.py
  - backend/tests/test_intake_limits.py
  - backend/tests/test_nc.py
  - backend/tests/test_queue_silence.py
  - backend/tests/test_render.py
  - backend/tests/test_runner.py
  - php/tests/Unit/GatewayControllerTest.php
findings:
  critical: 0
  warning: 2
  info: 2
  total: 4
  necessity: 0
status: issues_found
---

# Phase 4 Plan 45: Drittes Code-Review, 6e3b4ab bis 1553a08

**Geprüft:** 2026-12-30, Code-Stand 1553a08
**Tiefe:** standard, dazu die Aufrufer und die Gegenstelle unter `php/lib`
**Stand:** issues_found, 0 kritisch, 2 Warnungen, 2 Hinweise

## Zusammenfassung

Kein kritischer Fund. WR-01 bis WR-03, IN-01 und IN-03 aus `04-45-REVIEW-2.md` sind für die dort beschriebenen Abläufe behoben. Offen ist:

- **WR-01**: Der Schutz aus N-12 geht verloren, sobald einmal Abrufe zweier Nutzer verloren waren. Danach sperrt ein einziger verlorener Abruf eines Nutzers neue Prüfungen für alle, auch Wochen später.
- **WR-02**: Das Seitenbild passt jetzt zur Kantengrenze der PHP-App, aber nicht zu ihrer Grenze von 16 MiB. Eine große fotografische Seite kommt in die Prüfung und lässt sich dort nie anzeigen. Das ist vorbestehend.

**Grundlage:** "Gemessen" heißt mit eigenem Skript im Scratch ausgeführt. PHP und Vue sind nur gelesen. Die bekannten Reste N-13 bis N-18 sind nicht erneut gemeldet.

## Narrative Findings (AI reviewer)

## Warnings

### WR-01: Nach einem früheren Verlust bei zwei Nutzern sperrt ein einziger Abruf neue Prüfungen für alle

**File:** `backend/src/pii_redaction_backend/companion.py:250-256`, Aufruf `backend/src/pii_redaction_backend/runner/runner.py:759-760`, Wirkung `php/lib/Service/JobService.php:104` und `php/lib/Controller/ReviewController.php:208`
**Klasse:** WARNING, Container-Seite gemessen, PHP-Seite gelesen. Neu in 1e5ec19, durch 7e1c383 nicht behoben.

**Issue:** `_Lost.only` wird `None`, sobald zwei verschiedene Ursachen verloren gingen, und bleibt es bis zu einem gelungenen Abruf. `first` verfällt bei Verlusten mit `about` nie (Zeile 255). Nach `REPORT_MEMORY_SECONDS` wird der Zustand zwar wieder grün, der alte Verdacht bleibt aber stehen. Der nächste Verlust erfüllt dann alle drei Bedingungen aus `_reports_missing` sofort und allein.

**Ablauf:**
1. Ein Abruf von bob geht verloren (504 eines Vermittlers), 400 Sekunden später einer von alice. `/status` meldet `missing`, das ist gewollt.
2. 15 Minuten später ist der Zustand wieder grün. Dazwischen kommt keine Datei an, denn neue Prüfungen waren gesperrt.
3. Tage später prüft alice wieder eine Datei auf ihrem hängenden Speicher.
4. Schon der erste verlorene Versuch sperrt neue Prüfungen und Freigaben für alle, bis 15 Minuten nach dem letzten Verlust. Das wiederholt sich bei jeder weiteren Prüfung von alice.

**Beleg:** echter `Runner`, echter Client, echte Zählung, gestellte Uhr:

| Folge verlorener Abrufe | Zustand nach jedem Verlust |
|---|---|
| alice allein, sechsmal, zwei Dateien (Kontrolle) | sechsmal `ok` |
| bob, nach 400 s alice, danach dreimal alice im Abstand von 7 Tagen | `ok`, `missing`, `missing`, `missing`, `missing`, je 900 s |

**Abgrenzung zu N-18:** Dort prüfen zwei Nutzer Dateien vom selben hängenden Speicher. Hier reicht ein Nutzer, wenn der Verlust des anderen beliebig lange her ist und eine andere Ursache hatte.

**Einschränkung:** Ein einziger gelungener Abruf, der Aufruf `/enabled` oder ein Neustart des Containers räumt den alten Verdacht ab. Betroffen sind deshalb vor allem Instanzen mit wenigen Prüfungen. Für abgewiesene Rückmeldungen (`REJECTED`) gilt dieselbe Regel nach Auftrag, dort räumt jede angenommene Rückmeldung derselben Art ab.

**Fix:** Ist ein Verdacht mit zwei Ursachen abgelaufen, muss die Zählung neu beginnen. Der Schlüssel trennt zugleich Nutzer und Datei, das behebt IN-01 mit.
```python
key = (kind, type(about))
lost = _reports_lost.get(key)
if lost is None or (now - lost.last >= REPORT_MEMORY_SECONDS and (about is None or lost.only is None)):
    lost = _Lost(now, now, about)
_reports_lost[key] = _Lost(lost.first, now, about if lost.only == about else None)
```
Beim Abräumen müssen dann alle Schlüssel mit der passenden Art weg, nicht nur `False` und `True`. Der Kommentar in Zeile 253 stimmt für einen hängenden Speicher nicht: Mit 60 Sekunden Lesegrenze und 120 Sekunden Reservierung liegen drei Versuche rund 5 bis 6 Minuten auseinander.

Gemessen mit diesem Vorschlag: Die Folge oben ergibt nach dem Paar nur noch `ok`. Der gewollte Fall "zweite Datei Stunden später" bleibt `missing`. 157 ausgewählte Tests aus `test_companion.py`, `test_queue_silence.py` und `test_runner.py` bleiben grün. Kein vorhandener Test hält also das heutige Verhalten fest, es braucht einen neuen: Paar, Ablauf, dann ein einzelner Verlust.

### WR-02: Eine große fotografische Seite kommt in die Prüfung, ihr Bild lässt sich aber nie anzeigen

**File:** `backend/src/pii_redaction_backend/workers/render.py:87-99`, `backend/src/pii_redaction_backend/intake/limits.py:36-41`, `php/lib/Service/ExAppService.php:55` und `:213-217`, `php/lib/Controller/ReviewController.php:166-170`
**Klasse:** WARNING, Bildgröße gemessen, PHP und Oberfläche gelesen. Vorbestehend (Grenze der PHP-App seit 898f599), c176b87 hat nur die Kantenlänge angeglichen.

**Issue:** Die PHP-App nimmt ein Seitenbild bis 16 MiB an (`MAX_PAGE_BYTES`). Der Container begrenzt Bildpunkte und Kante, nicht die Bytes der PNG-Datei. Bei 50 Millionen Bildpunkten sind bis zu 150 MB möglich. Der neue Abgleichstest liest nur `MAX_IMAGE_SIDE` aus der PHP-App.

**Ablauf:**
1. Ein Nutzer prüft ein PDF mit einer Seite in A1, etwa ein Plakat oder einen farbigen Scan.
2. Rendern und `ack(review)` gelingen, denn 2807 mal 3974 Bildpunkte liegen unter beiden Grenzen.
3. Die Prüfseite fordert das Bild an. `boundedBody` liefert `null`, der Nutzer bekommt 502.
4. Er liest "Seite 1 ist gerade nicht abrufbar" und "Erneut laden". Das scheitert jedes Mal gleich.
5. Die Kopie kann er trotzdem anfordern, denn weder Knopf noch `placeholder()` fragen nach dem Bild.

**Beleg:** echtes `render.main` mit 120 dpi, selbst erzeugte PDF mit einem Farbverlauf plus Rauschen als JPEG:

| Seite | Rauschen (Sigma) | PDF | PNG | PHP-App (16,8 MB) |
|---|---|---|---|---|
| A2 | 6 | 1,7 MB | 13,7 MB | nimmt an |
| A1 | 0 | 0,5 MB | 1,7 MB | nimmt an |
| A1 | 2 | 1,1 MB | 11,8 MB | nimmt an |
| A1 | 3 | 1,6 MB | 17,9 MB | lehnt ab |
| A1 | 6 | 3,3 MB | 26,8 MB | lehnt ab |

**Einschränkung:** Bis A2 passt jedes Bild, denn drei Byte je Bildpunkt ergeben dort höchstens 16,7 MB. Das Rauschen ist künstlich, eine echte Datei ist nicht gemessen.

**Fix:** Die Bytegrenze in `intake/limits.py` aufnehmen. In `render.main` nach dem Speichern die Dateigröße prüfen und die Seite bei Überschreitung mit kleinerer dpi neu rendern, sie steht dann wie bisher unter `reduced`. Bei `MIN_DPI` endet der Versuch mit dem vorhandenen Fehlerweg.
```python
MAX_PAGE_BYTES: Final = 16 * MIB  # ExAppService::MAX_PAGE_BYTES

pixmap.save(target)
while target.stat().st_size > MAX_PAGE_BYTES and chosen > MIN_DPI:
    chosen = max(MIN_DPI, chosen * 3 // 4)
    pixmap = page.get_pixmap(dpi=chosen)
    pixmap.save(target)
if target.stat().st_size > MAX_PAGE_BYTES:
    raise ValueError("page image over the byte cap")
```
Der Eintrag in `reduced` muss danach stehen. Dazu ein Test, der `MAX_PAGE_BYTES` aus `ExAppService.php` liest, und einer mit einer verrauschten Seite in A1. Mehrfaches Rendern zählt in die 60 Sekunden des Kindprozesses.

## Info

### IN-01: Ein Nutzer mit einer einzigen Datei zählt als zwei Ursachen, wenn die Antworten wechseln

**File:** `backend/src/pii_redaction_backend/runner/runner.py:759-760`, `backend/src/pii_redaction_backend/companion.py:251-256`
**Klasse:** Hinweis, gemessen. Neu in 7e1c383.
**Issue:** Verluste ohne Antwort oder ab 500 zählen nach Nutzer, fremde Seiten darunter nach Datei. Beide landen im selben Eintrag, und der Vergleich `lost.only == about` hält "alice" und Datei 1 für zwei verschiedene Ursachen.
**Ablauf:** alice prüft eine Datei. Der erste Versuch endet mit 504 des Vermittlers, ein späterer mit dessen 429. Liegen mindestens 300 Sekunden dazwischen, meldet `/status` `missing` für 900 Sekunden. Zweimal 429 zur selben Datei bleibt dagegen `ok`. Das widerspricht dem Kopf der Datei ("only once two different ones are lost"). Selten, denn derselbe Vermittler muss verschieden antworten.
**Fix:** Nutzer und Datei getrennt zählen, siehe Vorschlag zu WR-01. Damit gemessen: `ok`.

### IN-02: Bei Löschaufträgen reicht die Reservierung nur für ein verlorenes Lebenszeichen, nicht für zwei

**File:** `backend/src/pii_redaction_backend/runner/runner.py:98-103`, `backend/tests/test_heartbeat_lease.py:161-166`, `php/lib/Db/JobMapper.php:49`
**Klasse:** Hinweis, gemessen
**Issue:** Der Kommentar sagt "two may get lost in a row". Der Test nimmt das Minimum aus `LEASE_ANALYZE` und `LEASE_APPLY` und lässt `LEASE_PURGE` mit 60 Sekunden aus.
**Ablauf:** Zwei Lebenszeichen hängen, bei Sekunde 30 und 55. Das dritte geht bei Sekunde 80 hinaus und bekommt 409, der Löschauftrag wird abgebrochen und neu ausgegeben. Mit nur einem verlorenen läuft er weiter. Es betrifft nur Löschungen über 60 Sekunden, und verloren geht nichts.
**Fix:** Im Kommentar die Löschaufträge ausnehmen und im Test festhalten, dass dort ein Verlust reicht: `HEARTBEAT_SECONDS + lost < LEASE_PURGE`.

## Die Schwerpunkte des Auftrags

| Frage | Ergebnis |
|---|---|
| Zeitgrenze des Lebenszeichens | Passt. Über echtes TCP mit auf ein Zehntel und weniger verkürzten Zeiten gemessen: Drei hängende Anfragen werden aufgegeben, die nächste kommt durch, nie mehr als eine Verbindung offen, der Auftrag läuft weiter. |
| Abbruch und Zeitgrenze zugleich | Passt. `asyncio.timeout` lässt den fremden Abbruch durch, der Test prüft auch den gleichen Zeitpunkt. |
| Zählung der Abrufe | WR-01 und IN-01. |
| OCS-Hülle und Statuscodes | Passt. Alle Absagen in `GatewayController` und `BackendOnly` sind `DataResponse`. Ohne Hülle entscheidet kein Status mehr über die Datei. |
| Weiterleitungen | Passt. Sie werden nicht verfolgt und gelten als nicht angekommen. |
| Streams | Passt. Gemessen über echtes TCP: 409 mit Hülle in gzip und Stücken ist `stale`, kaputtes gzip und ein abgeschnittener Körper gelten als nicht angekommen, keine Teildatei bleibt liegen. |
| Rücksetzen beim Einschalten | Passt. `enable_changed()` vergisst Grund, Zweifel und Verluste. |
| Seitenbild gegen die PHP-App | Kante passt, Bytes nicht (WR-02). |
| Aussagekraft der Tests | Die neuen Tests prüfen das Behauptete am echten Code, die PHP-Werte lesen sie aus den PHP-Dateien. Es fehlen die Fälle aus WR-01, WR-02, IN-01 und IN-02. |

## Prüfungen und Lücken

- **Gelaufen:** `test_companion.py`, `test_heartbeat_lease.py`, `test_queue_silence.py`, `test_render.py` und `test_intake_limits.py`: 168 bestanden, Exit 0 (Windows, ohne Docker).
- **Nicht gelaufen:** die übrige Python-Suite, PHPUnit und die Oberfläche. Der grüne PHP-Lauf auf 97a6ada ist eine Angabe aus `04-SECURITY.md`.
- **Keine eigenen Verfälschungen:** Die 37 aus dem Fix-Bericht habe ich nicht wiederholt.
- **Nicht am echten Server:** AppAPI, HaRP, echte Vermittler und ein wirklich hängender Speicher.
- **Umfang:** `ci`, `scripts` und `.github` haben in diesem Bereich keine Änderung, unter `php/` nur einen Test.

---

_Geprüft: 2026-12-30T15:05:00Z_
_Prüfer: Claude (gsd-code-reviewer)_
_Tiefe: standard_

## Nachprüfung der Behebung

**Stand:** c0ea66e (ec13dcc, 8ae0a75, c0ea66e) gegen 1553a08, nur `backend`. Die Zahlen im Kopf der Datei gelten weiter für das Review davor.

**Ergebnis:** WR-01, WR-02, IN-01 und IN-02 sind behoben, N-12 bleibt behoben. Dazu kommen zwei neue Hinweise, keine Warnung.

| Befund | Ergebnis | Beleg |
|---|---|---|
| WR-01 | behoben | Gemessen mit echtem `Runner`: Nach dem Paar bob und alice bleibt alice allein dreimal `ok`, vorher jedes Mal `missing`. |
| WR-02 | behoben | Gemessen mit echter Grenze: Verrauschte A1-Seiten kommen mit 105 dpi auf 13,5 MiB, vorher 18,7 MiB. A4 bleibt bei 120 dpi. |
| IN-01 | behoben | Gemessen: 504 und 429 im Wechsel, zwölfmal zur selben Datei, bleibt `ok`. |
| IN-02 | behoben | Kommentar und Test nennen den Löschauftrag. Die Zahlen passen zur Messung oben: 55 Sekunden reichen, 80 nicht. |
| N-12 | bleibt behoben | Gemessen: 30 Verluste nur von alice bleiben `ok`. |

**Gewollte Meldungen, gemessen, alt gegen neu:**
- Unverändert `missing`: zweite Datei Stunden später, zwei Dateien am Stück, abgewiesene Rückmeldungen (`REJECTED`) ab dem zweiten Auftrag, verlorene Rückmeldungen nach fünf Minuten.
- Unverändert `ok`: eine Rückmeldung, die zu nur einem Auftrag immer wieder abgewiesen wird.

**Endlosschleife:** ausgeschlossen. Jeder Schritt senkt die dpi um mindestens 5 Prozent, bei 36 endet er. In den Messungen reichte immer ein zweiter Versuch.

### IN-03: Ein Dokument mit vielen großen Seiten erreicht die Zeitgrenze des Renderns früher

**File:** `backend/src/pii_redaction_backend/workers/render.py:98-106`, `backend/src/pii_redaction_backend/sandbox/profiles.py:136`, `php/src/ReviewPlaceholder.vue:426-427`
**Klasse:** Hinweis, neu in 8ae0a75. Zeit je Seite gemessen, Seitenzahl hochgerechnet, der Abbruch selbst nur gelesen.
**Issue:** Jede zu große Seite wird zweimal gerendert und gespeichert. Die 60 Sekunden gelten für das ganze Dokument.

| Messung | vorher | nachher |
|---|---|---|
| 2 Seiten A1, echte Grenze | 4,7 s | 8,9 s |
| 12 Seiten A4, Grenze auf 2 MiB verkleinert | 2,4 s | 4,0 s |

**Ablauf:** Auf diesem Rechner passen damit rund 13 statt 25 solcher A1-Seiten in die Zeit, nebenher lief die Testsuite. Ein Scan dazwischen kam bisher in die Prüfung, wenn auch ohne sichtbare Bilder. Jetzt endet er als `render_failed`.
**Grundwort:** Der Nutzer liest "The file could not be displayed" und "It may be damaged. Save it as PDF and analyse that." (Quelltext der Meldung). Für ein heiles PDF hilft das nicht. Dasselbe Wort kommt, wenn eine Seite auch bei 36 dpi zu groß ist. Das ist nur mit verkleinerter Grenze gemessen (Exit 2) und braucht mindestens 5,6 Millionen Bildpunkte bei 36 dpi, also Seiten ab etwa 1,6 mal 1,6 Meter.
**Fix:** Für die nächste Seite gleicher Größe mit der zuletzt gefundenen dpi beginnen. Dann kostet nur die erste Seite doppelt.

### IN-04: Eine dauerhafte Störung ist bei seltenen Prüfungen nicht mehr jeden Tag rot

**File:** `backend/src/pii_redaction_backend/companion.py:252-257`
**Klasse:** Hinweis, gemessen, Folge des Vorschlags zu WR-01
**Issue:** Wird jeden Tag genau eine andere Datei geprüft und keine kommt an, war die Seite bisher ab dem zweiten Tag täglich rot. Jetzt ist sie es am zweiten, vierten und jedem weiteren zweiten Tag. Zwei Dateien am selben Tag mit je drei Versuchen melden weiter täglich. Der Neubeginn gilt auch für ein Paar, das nie `missing` ausgelöst hat, weil es keine fünf Minuten auseinander lag. Der Kommentar nennt nur den anderen Fall.
**Einschätzung:** vertretbar. Die Störung bleibt sichtbar, und ohne den Neubeginn kommt WR-01 zurück.
**Fix:** Nur den Kommentar ergänzen.

**Nicht geprüft:** pytest lief hier nicht, weil die ganze Suite nebenher lief. Die neuen Tests sind gelesen und decken WR-01, WR-02, IN-01 und IN-02. Verrauschte A1-Seiten knapp über der Grenze und eine echte Riesenseite sind mit dem neuen Stand nicht gemessen, ebenso wenig Linux und der Kindprozess mit seinen Grenzen. Der freie Speicher lag schon vor meinen Messungen zeitweise unter 4 GB (bis 2,2 GB). Meine Skripte starteten nur darüber.

_Nachgeprüft: 2026-12-30, Claude (gsd-code-reviewer)_
