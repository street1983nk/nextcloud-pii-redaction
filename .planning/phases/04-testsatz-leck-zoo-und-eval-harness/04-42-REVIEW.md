---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 42
reviewed: 2026-12-26T12:43:50Z
depth: deep
diff: c939903..9cf2988 (backend)
files_reviewed: 10
files_reviewed_list:
  - backend/src/pii_redaction_backend/logs.py
  - backend/src/pii_redaction_backend/nc.py
  - backend/src/pii_redaction_backend/runner/runner.py
  - backend/src/pii_redaction_backend/workers/soffice.py
  - backend/tests/conftest.py
  - backend/tests/test_log_calls.py
  - backend/tests/test_logs.py
  - backend/tests/test_nc.py
  - backend/tests/test_render.py
  - backend/tests/test_runner.py
findings:
  critical: 0
  warning: 3
  info: 9
  total: 12
  necessity: 1
status: issues_found
---

# Plan 04-42: Code-Review

**Geprüft:** 26.12.2026
**Tiefe:** gründlich, über Dateigrenzen (dazu gelesen: `main.py`, `companion.py`, `config.py`, `store/`, `workers/child.py`, `workers/placeholder.py`, `api/`, `QueueController.php`, `JobMapper.php`, `JobService.php`)
**Status:** Funde vorhanden, keiner kritisch

## Zusammenfassung

**CR-01 ist behoben.** Sobald die Rückmeldung abgeht, kann ein Lebenszeichen nichts mehr löschen. `purged` wird nur gemeldet, wenn Ordner und Profil fehlen. Die Löschregel aus dem Plan ist im Code so umgesetzt.

**Drei Warnungen:**

- Eine Drosselung (429, 408) oder Umleitung beendet eine Analyse jetzt endgültig als "nicht lesbar" (WR-01, neu durch diesen Plan).
- Die zweite Linie räumt beim Start auf, bevor der erste Abruf möglich war (WR-02).
- Ein Rückfall in CR-01 während der Wiederholungspause fiele keinem Test auf (WR-03).

**Belege:** Die drei Testmodule liefen an einer Kopie im Scratchpad: 493 bestanden, 3 übersprungen, Exit 0. Dazu eigene Gegenbeispiele und 20 eigene Mutanten.

**Nicht geprüft:** Linux, Docker, echtes LibreOffice und die ganze Suite. Aussagen zu Linux sind am Code gelesen.

## Antworten auf die sieben Prüffragen

| Frage | Ergebnis |
|---|---|
| 1. Lebenszeichen und Rückmeldung | Kein doppelter Lauf: ein Runner, eine Runde nach der anderen. Ein verlorener Auftrag bricht vor der Rückmeldung weiter ab. Rückmeldungen sind auf drei Versuche begrenzt, siehe aber IN-08. |
| 2. 5xx, 408, 429, Umleitungen | Wiederholung begrenzt (drei Versuche, drei Ausgaben durch PHP). 401, 403, 404 und 412 bleiben Ablehnung, richtig. Der Abruf der Quelle passt nicht dazu (WR-01). |
| 3. Löschen | Namensregel verankert, keinem Verweis gefolgt, Hardlinks verlieren nur ihren Namen. Ein laufender Auftrag kann nicht getroffen werden, ein wartender schon (WR-02). Rechtefehler: IN-04. |
| 4. 45 Tage | Es zählt `updated_at` der Zustandszeile. Jede Stufe schreibt sie, auch wenn sich nur Unterordner ändern. Die mtime des Ordners gilt nur ohne Zeile. Uhrsprung: IN-03. |
| 5. Speichertor und claim-purge | Nur `purge` kommt durch. 401, 403, 404, 405, 5xx und Unsinn enden ohne Aufgabe, aber auch ohne Spur (IN-07). |
| 6. `conftest.py` | Die Umlenkung verdeckt keinen Fehler, der echte Wert `/tmp` wird in zwei Fällen geprüft. Testlücken: WR-03 und IN-02. |
| 7. Protokoll | Keine Pfade, Namen oder Inhalte. `count` ist nur eine Zahl und unbedenklich. Kommentare: IN-09. |

## Narrative Findings (AI reviewer)

## Kritisch

Keine.

## Warnungen

### WR-01: Drosselung oder Umleitung beendet die Analyse als "nicht lesbar"

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:636-640`, Auslöser `backend/src/pii_redaction_backend/nc.py:441`
**Herkunft:** Die Zeile ist alt, die Wirkung ist neu durch 04-42. Belegt durch Ausführung.

**Ablauf:**
1. Ein Proxy oder der Server antwortet kurz mit 429, 408 oder einer Umleitung.
2. Die Meldung `fetching` gilt jetzt als nicht zugestellt, die Analyse läuft weiter. Vorher brach sie hier ab und wurde später neu ausgegeben (am alten Code gelesen).
3. Der Abruf der Quelle bekommt dieselbe Antwort. Dort gilt nur 5xx als "noch einmal", alles andere wird `NOT_READABLE`.
4. Die Rückmeldung `failed` kommt durch. Der Auftrag ist endgültig gescheitert, mit falschem Grund.

**Beleg:** echter Runner mit echtem `nc.py`, die ersten zwei Antworten 429, 408 oder 302, danach 200: jeweils `ack: failed, not_readable`. Gegenprobe mit 503: keine Rückmeldung, der Auftrag kommt wieder.

**Vorschlag:** dieselbe Regel für beide Wege, `_is_refusal` dafür öffentlich machen. Die 200 bleibt ausgenommen, weil sie auch für zu große oder unvollständige Dateien steht.
```python
status = fetched.http_status
if status is None or (status != 200 and not nc.is_refusal(status)):
```
Dazu ein Testfall je 302, 408 und 429.

### WR-02: Die zweite Linie räumt auf, bevor der erste Abruf möglich war

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:410-411` und `:448-464`
**Belegt durch Ausführung.**

**Ablauf:**
1. Der Server war lange aus, etwa über die Sommerferien. Ein freigegebener Auftrag ist älter als 45 Tage.
2. Nach dem Start ist die PHP-App noch nicht bestätigt (`companion` steht auf `unknown`). Die erste Runde fragt deshalb gar nicht und endet ohne Arbeit.
3. `_tidy` läuft sofort und löscht den Ordner.
4. Kurz danach holt der Runner den Auftrag ab. `_ensure_folder` legt einen leeren Ordner an, und die Anwendung meldet `verified`.

Dasselbe geschieht, wenn beim Start der Speicher knapp ist: Dann wird nur nach Löschaufträgen gefragt.

**Beleg:** In beiden Fällen lag bei der Rückmeldung nur noch `output.pdf` im Ordner, Index und Seitenbild waren weg.

**Folge:** Der Kommentar in `_tidy` ("claimed before anything is cleaned up") stimmt nicht. `test_a_claimed_job_over_the_limit_keeps_its_folder` prüft nur den Fall, dass die PHP-App vom ersten Moment an bestätigt ist. Heute ist der Schaden klein: Die Kopie ist ein Platzhalter, und mit 04-43 läuft so ein Auftrag ohnehin ab. Ab Phase 5 fehlt der Anwendung der Index.

**Vorschlag:** die erste Stunde nach dem Start nicht aufräumen, Profile sind beim Start schon weg:
```python
if self._swept_at is None:
    self._swept_at = now  # in run(), vor der ersten Runde
```
Den Kommentar anpassen und den Test um eine erste Runde ohne bestätigte PHP-App ergänzen.

### WR-03: Ein Rückfall in CR-01 während der Wiederholungspause fiele nicht auf

**Datei:** `backend/tests/test_runner.py:1469`, geschützte Stelle `backend/src/pii_redaction_backend/runner/runner.py:561`

**Ablauf, der ungeprüft ist:** Die PHP-App nimmt die Rückmeldung an, ihre Antwort geht verloren. In der Pause vor dem zweiten Versuch bekommt das Lebenszeichen 409.

**Beleg:** Der Mutant "Kennzeichen nach verlorener Rückmeldung zurücknehmen" (`stage.closing = False` vor "ack not delivered") überlebt alle drei Module. Er brächte den Schaden aus CR-01 für die Analyse zurück. Das Produkt selbst ist hier richtig, das Kennzeichen wird nie zurückgenommen.

**Vorschlag:** ein Fall je Analyse und Anwendung, in dem die Pause (`sleep`) wartet, das Lebenszeichen `REFUSED` bekommt und danach Ordner und Zeile noch da sind.

## Hinweise

### IN-01: Ein Löschauftrag über 30 Sekunden meldet in seiner Runde nie

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:528-542`, `:940`; Gegenstück `QueueController::progress`

Die PHP-App nimmt Lebenszeichen nur für laufende Analysen und Anwendungen an. Ein Löschauftrag bekommt also immer 409 und wird nach 30 Sekunden abgebrochen. Das Löschen läuft im Hintergrund zu Ende, der nächste Löschauftrag meldet es. Im Protokoll steht "task stopped by the PHP app", was in die Irre führt. Im SUMMARY genannt, nachgestellt.

**Vorschlag:** `stage.closing = True` am Anfang von `_purge`. Die Rückmeldung zählt allein nach dem Token, sie wird also auch später angenommen.

### IN-02: Weitere Mutanten, die überleben

**Datei:** `backend/tests/test_runner.py:1832`, `backend/tests/test_render.py:279`, `backend/tests/test_nc.py`

| Mutant | Was ungeprüft ist |
|---|---|
| `_is_gone` gibt bei einem Rechtefehler "weg" zurück | `purged` ohne Beweis |
| `_is_gone` mit `stat` statt `lstat` | ein Verweis ohne Ziel gilt als weg |
| `remove_profile` hört beim ersten Fehler auf | der Satz "must not keep the rest" |
| Ablehnung nur bis 419 | 4xx darüber, etwa 423 oder 451 |

**Vorschlag:** je ein kleiner Fall. Für die ersten beiden genügt ein direkter Test von `_is_gone` mit nachgestelltem `lstat`.

Weitere vier Überlebende sind harmlos: Aufräumen ohne Sperre (IN-06), Aufräumen auch nach Arbeit, Datenbankverbindung nicht geschlossen und `sweep_profiles` ohne eigene Verweisprüfung (`remove_profile` schützt das Ziel).

### IN-03: Uhrsprünge

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:480-481`

- **Uhr war zu weit vorn, als die Zeile entstand:** Der Zeitpunkt liegt in der Zukunft, der Ordner bleibt so lange plus 45 Tage. Nachgestellt.
- **Uhr war beim Schreiben weit zurück** (Rechner ohne Uhrenbatterie) und wird dann gestellt: Ein frischer Prüfzustand gilt als alt und wird gelöscht.

Der normale Löschauftrag hängt nicht an dieser Uhr, betroffen ist nur die zweite Linie.

**Vorschlag:** Zeitpunkte mehr als einen Tag in der Zukunft auf jetzt setzen. Den zweiten Fall als Restrisiko in secure-phase aufnehmen.

### IN-04: Ein nicht löschbarer Rest wird jede Minute gemeldet, ohne Ende

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:940-953`, `:1010`

Die PHP-App zählt Löschaufträge nicht mit und gibt sie nach 60 Sekunden wieder aus. Jeder Versuch schreibt "purge incomplete".

**Vermutung, nicht ausgeführt:** Unter Linux genügt dafür ein Unterordner ohne Schreibrecht, den ein Kindprozess hinterlassen hat. Der Runner ist Eigentümer und könnte die Rechte selbst setzen.

**Vorschlag:** `shutil.rmtree(..., onexc=...)`, das den Elternordner auf 0700 setzt und einmal wiederholt.

### IN-05: Für Phase 5: Anwendung ohne Index und alte Ausgabe

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:898-916`, `:1083`

- `_apply` legt einen fehlenden Ordner still neu an. Mit dem Platzhalter ist das egal, die echte Schwärzung muss ohne Index scheitern.
- Nach einem Abbruch bleiben jetzt `output.pdf` und `output_sha256` des vorigen Laufs stehen. Die Ausgabe sollte vor jedem Lauf gelöscht werden.
- `_remove_document` verspricht "everything of the document", lässt `output.pdf` aber liegen (nachgestellt). Der folgende Löschauftrag nimmt sie mit.

### IN-06: Schutz gegen einen unmöglichen Zustand, Parameter `running`

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:461`, `:466`
**Category:** necessity

Der einzige Aufrufer im Produkt übergibt immer `None`. `_tidy` läuft in derselben Schleife nach der Runde, es kann also kein Auftrag laufen (`run`, einziger Aufrufer von `run_once`). Der Plan wollte die Ausnahme ausdrücklich, deshalb nur ein Hinweis.

**Vorschlag:** Parameter und Test entfernen oder im Kommentar sagen, dass er nur als Vorsorge dient.

### IN-07: `claim_purge` verschluckt 401 und 403 ohne Spur

**Datei:** `backend/src/pii_redaction_backend/nc.py:394-409`

Sind die Zugangsdaten falsch und der Speicher knapp, ruhen die Löschaufträge, und nichts im Protokoll sagt es. Bei 404 ist Stille richtig.

**Vorschlag:** eine Zeile "purge claim refused" mit `http_status` für alles außer 200, 404 und 405. Der Text muss anders lauten als "claim refused", weil `deploy-harp.yml` diese Zeile zählt.

### IN-08: Rückmeldung: kurze Geduld, keine Gesamtgrenze

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:559-573`

- Drei Versuche mit 2 und 4 Sekunden Pause. Ein Wartungsmodus antwortet sofort mit 503, nach etwa 6 Sekunden ist eine lange Analyse verloren und beginnt neu, nach drei Ausgaben endet sie als `repeatedly_stuck`. Vorher war es nicht besser.
- **Vermutung:** Die Zeitgrenze von 60 Sekunden gilt je Lesevorgang. Eine Gegenstelle, die tröpfchenweise antwortet, hielte die Rückmeldung beliebig lange offen, und das Lebenszeichen bricht sie nicht mehr ab.

**Vorschlag:** länger und mit wachsender Pause wiederholen, das Token bleibt gültig. Jeden Versuch mit `asyncio.wait_for` begrenzen.

### IN-09: Kommentare und verwaiste Zeilen

- `backend/src/pii_redaction_backend/nc.py:473`: nennt nur 5xx, es gelten auch 408, 429 und Umleitungen.
- `backend/src/pii_redaction_backend/runner/runner.py:448`: siehe WR-02.
- `_sweep_work` geht nur über Ordner. Eine Zustandszeile ohne Ordner, etwa nach einem Abbruch und entfernter PHP-App, bleibt samt Prüfsumme der Quelle für immer. Sie enthält keinen Dokumenttext.

---

_Geprüft: 26.12.2026_
_Prüfer: Claude (gsd-code-reviewer)_
_Tiefe: deep_
