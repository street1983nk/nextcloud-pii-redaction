---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 45
fixed_at: 2026-12-30T13:37:49Z
review_path: .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-45-REVIEW-2.md
iteration: 2
findings_in_scope: 5
fixed: 5
skipped: 0
status: all_fixed
---

# Phase 4: Code Review Fix Report, zweiter Durchgang

**Source review:** `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-45-REVIEW-2.md`

**Summary:**
- Findings in scope: 5 (WR-01, WR-02, WR-03, IN-01, IN-03)
- Fixed: 5, davon WR-01 bis WR-03 und IN-01 als "fixed: requires human verification", weil es Logik ist
- Skipped: 0. IN-02, IN-04 und IN-05 waren nicht beauftragt und sind offen.

Jeder Befund ist nachgestellt: erst der rote Test, dann die Behebung. Alles auf dem Zweig `phase04-p45`, nicht gepusht. Keine neuen Texte für Nutzer oder Admins.

## Fixed Issues

### WR-01: Ein Lebenszeichen ohne Antwort kostet die ganze Analyse

**Files modified:** `backend/src/pii_redaction_backend/runner/runner.py`, `backend/tests/test_heartbeat_lease.py` (neu), `backend/tests/test_runner.py`
**Commit:** 2a9b7c7
**Applied fix:**
- Ein Lebenszeichen endet nach 20 Sekunden und kommt nach 5 Sekunden wieder. Auch zwei verlorene hintereinander kosten die Analyse nicht mehr.
- Die kurze Pause gilt nur nach einem Fehlschlag, sonst bleiben es 30 Sekunden.
- Das Ende des Auftrags beendet auch ein hängendes Lebenszeichen, geprüft während des Hängens, genau an der Zeitgrenze und in der Pause.
- Der Test nimmt das echte `_heartbeat` und den echten Client. Er liest `LEASE_ANALYZE` und `LEASE_APPLY` aus `JobMapper.php` und hält sie gegen die Werte des Containers.

### WR-02: Beim Dateiabruf gilt die Seite eines Vermittlers als Entscheidung der PHP-App

**Files modified:** `backend/src/pii_redaction_backend/nc.py`, `backend/src/pii_redaction_backend/runner/runner.py`, `backend/src/pii_redaction_backend/companion.py`, `backend/tests/test_nc.py`, `backend/tests/test_runner.py`, `backend/tests/test_companion.py`, `backend/tests/test_queue_silence.py`, `php/tests/Unit/GatewayControllerTest.php`
**Commit:** 1e5ec19
**Applied fix:**
- Eine Absage zählt nur mit OCS-Hülle. Der Körper wird bis 64 KiB und höchstens 10 Sekunden gelesen. Ohne Hülle wird der Auftrag neu ausgegeben, höchstens dreimal.
- Eine Antwort mit 200 ohne `X-Pii-Etag` gilt als nicht angekommen.
- **409:** Bisher galt jedes 409 als `stale`. Der Auftrag kam zwar trotzdem wieder, wenn ein Vermittler es geschickt hatte, die Störung wäre aber als gute Antwort gezählt worden. Jetzt braucht auch 409 die Hülle.
- Eigene Art `fetch` in `companion.note_report`. Sie zählt erst, wenn zwei verschiedene Dateien verloren sind, dazwischen keine ankam und mindestens fünf Minuten dazwischen liegen. Das gilt auch, wenn die zweite erst Stunden später kommt: Drei Versuche eines Auftrags enden vor den fünf Minuten, sonst bliebe die Störung bei wenigen Prüfungen am Tag unsichtbar.
- Eine angekommene Datei macht keine verlorene Rückmeldung gut und umgekehrt.

**Prüfung des GatewayController:** Alle Absagen (403, 404, 409, 503, auch die aus `BackendOnly`) sind `DataResponse` in einem `OCSController` und tragen die Hülle. Nextcloud schickt sie aber als XML, solange die Anfrage kein Format nennt, und der Container nannte keines. Der Fix aus dem Review allein hätte deshalb jede echte Absage verworfen. Der Abruf nennt jetzt `format=json`. Gelesen im Quelltext von Nextcloud, Zweige stable33 und stable34 (`OCSController`, `Dispatcher`, `Request::getFormat`), nicht an einem laufenden Server gemessen. Die Datei selbst ist ein `StreamResponse` und davon nicht betroffen.

**Geänderter Test:** `test_a_409_is_stale` schickte ein 409 ohne Körper und hielt damit den Fehler fest. Er antwortet jetzt wie die PHP-App.

### WR-03: Eine erlaubte lange PDF-Seite scheitert immer und kann neue Prüfungen für alle sperren

**Files modified:** `backend/src/pii_redaction_backend/intake/limits.py`, `backend/src/pii_redaction_backend/workers/render.py`, `backend/src/pii_redaction_backend/runner/runner.py`, `backend/src/pii_redaction_backend/companion.py`, `backend/tests/test_render.py`, `backend/tests/test_intake_limits.py`, `backend/tests/test_queue_silence.py`, `backend/tests/test_runner.py`
**Commit:** c176b87
**Applied fix:**
- `limits.MAX_RENDER_SIDE` (20000) begrenzt die längste Seite des Seitenbilds, die Seite steht unter `reduced`. `MAX_SIDE` im Runner ist derselbe Wert, ein Test liest ihn aus `QueueController.php`.
- **Abweichung vom Vorschlag:** Die Grenze gilt nur für die Bilder der Prüfseite. `page_dpi` benutzt auch die Texterkennung mit 300 dpi. Dort hätte die Grenze Seiten ab 4800 pt schlechter lesbar gemacht.
- Eine Rückmeldung mit `REJECTED` nennt ihren Auftrag und zählt erst ab zwei verschiedenen Aufträgen. Verlorene Rückmeldungen (`UNREACHABLE`) zählen wie bisher schon bei einem Auftrag.
- Die Testfälle zu T-04-164 sind grün, keine ihrer Erwartungen ist geändert. Angepasst sind die Attrappe in `test_runner.py` (neues Argument, 5-Sekunden-Pause) und bei IN-03 die Zeitgrenze für gute Antworten.

### IN-01: Nach dem Einschalten fragt der Container manchmal erst nach 60 statt 15 Sekunden

**Files modified:** `backend/src/pii_redaction_backend/companion.py`, `backend/tests/test_companion.py`
**Commit:** 89ec5f5
**Applied fix:** `enable_changed()` vergisst auch den Grund der letzten Absage.

### IN-03: `test_queue_silence.py` gibt auch guten Antworten nur 100 Millisekunden

**Files modified:** `backend/tests/test_queue_silence.py`
**Commit:** d12f9df
**Applied fix:** Nach dem Umschalten auf gute Antworten gilt wieder die Grenze des Produkts. Mit künstlich um 200 ms verzögerten guten Antworten war der Test vorher rot, jetzt ist er grün.

## Verfälschungen

37 Verfälschungen am Produktcode oder an den Werten der PHP-Dateien, alle von einem Test erkannt:

| Befund | Anzahl | Beispiele |
|---|---|---|
| WR-01 | 7 | Zeitgrenze verschluckt den Abbruch, keine kurze Pause, Reservierung der PHP-App auf 60 s |
| WR-02 | 17 | Absage ohne Hülle gilt, 409 ohne Hülle ist `stale`, Anfrage ohne `format=json`, keine Größen- oder Zeitgrenze, eine Datei zählt schon, zwei Dateien zählen nie |
| WR-03 | 12 | Grenze einer Hälfte geändert, Bild ohne Grenze, Grenze auch für die Texterkennung, `REJECTED` zählt sofort oder nie |
| IN-01 | 1 | Grund bleibt stehen |

Eine weitere Verfälschung bei WR-03 überlebte zuerst: Sie traf eine überflüssige Vorberechnung in `page_dpi`. Die Zeilen sind entfernt, zwei Verfälschungen der eigentlichen Bedingung werden erkannt (in den 12 enthalten).

## Prüfungen

Alle Läufe im Worktree `phase04-p45` auf d12f9df, Windows, ohne Docker. Eine eigene venv im Scratch lädt den Quelltext des Worktrees auch in Kindprozessen mit `python -I`. `PYTHONPATH` allein reicht dafür nicht, dort käme der Haupt-Checkout.

| Prüfung | Ergebnis |
|---|---|
| Python-Suite, `-m "not container"`, 10 Teile | 5606 bestanden, 82 übersprungen, 0 rot, zehnmal Exit 0 |
| Abdeckung über alle Teile | 95 Prozent, Grenze 90 |
| `ruff check`, `ruff format --check` (backend, scripts, ci) | Exit 0 |
| `pyright` basic, `vulture` | Exit 0 |

Übersprungen ist vor allem, was Linux, LibreOffice oder den Testsatz braucht. Zeitweise waren nur 4,19 GB RAM frei, die Untergrenze von 4 GB hielt.

## Offen und ungeprüft

- **PHPUnit nicht gelaufen:** Auf diesem Rechner gibt es kein PHP. Der neue Fall `testEveryRefusalCarriesTheOcsEnvelope` und die übrige PHP-Suite brauchen `php.yml` oder Docker, auch `php -l` steht aus.
- **Kein echter Server:** Absage in JSON, Vermittler, AppAPI und HaRP sind nur mit eigenen Servern auf der Loopback-Adresse und MockTransport nachgestellt.
- **Linux und Container:** Die Fälle mit der Markierung `container` und die reinen Linux-Fälle sind nicht gelaufen.
- **Restfall Abruf:** Hängt ein Speicher bei zwei verschiedenen Dateien und kommt dazwischen keine andere an, sperrt das neue Prüfungen für alle bis zu 15 Minuten nach dem letzten Verlust. Wird immer nur dieselbe eine Datei geprüft, bleibt eine echte Störung grün. Beides ist vom Container aus nicht zu unterscheiden.
- **Restfall `REJECTED`:** Startet ein Nutzer dieselbe Datei neu, sind das zwei Aufträge. Ein weiterer, heute unbekannter Grund für 400 könnte so noch alle sperren.
- **`04-SECURITY.md`:** N-09 beschreibt noch den alten Stand und ist hier nicht geändert.

---

_Fixer: Claude (gsd-code-fixer)_
_Iteration: 2_
