---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 42
subsystem: backend
status: complete
tags: [runner, loeschregel, libreoffice-profil, JOB-04, T-04-130, T-04-135]
requires:
  - 04-40 (Code-Review mit CR-01)
provides:
  - Löschregel im Runner, der Prüfzustand eines noch gebrauchten Auftrags bleibt stehen
  - purged nur, wenn Arbeitsordner und LibreOffice-Profil wirklich fehlen
  - Abruf nur für Löschaufträge bei knappem Speicher (Route kommt mit 04-43)
  - zweite Linie im Container nach 45 Tagen
  - wörtliche Antworten des Owners zu E1 bis E5 für 04-43 bis 04-45
affects:
  - 04-43 (Route queue/claim-purge, Frist)
  - 04-44 (hängende Kopie)
  - 04-45 (README, Schlusslauf)
key-files:
  created: []
  modified:
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/src/pii_redaction_backend/nc.py
    - backend/src/pii_redaction_backend/workers/soffice.py
    - backend/src/pii_redaction_backend/logs.py
    - backend/src/pii_redaction_backend/store/repo.py
    - backend/tests/conftest.py
    - backend/tests/test_runner.py
    - backend/tests/test_nc.py
    - backend/tests/test_render.py
    - backend/tests/test_logs.py
    - backend/tests/test_log_calls.py
    - backend/tests/test_php_gates.py
    - backend/tests/probes/server_guard_probe.py
    - .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-SKELETON.md
decisions:
  - "Owner 26.12.2026: E1 bis E5 wie empfohlen, Antwort wörtlich 'Ja'"
  - "E5: 45 Tage, WORK_MAX_AGE_SECONDS"
  - "Zweite Linie erst nach 1 Stunde ohne Analyse oder Anwendung, ein Stillstand über 10 Minuten zählt wie ein Start (WR-02, WR-04, IN-12)"
  - "Neuer Protokollschlüssel count (nur eine Zahl) für das Aufräumen"
metrics:
  duration: 55 min
  completed: 2026-12-26
actuals:
  tokens: 19289
  tasks: 4
  commits: 8  # gemessen vor dem Abschluss-Commit
plan_head_before: c9399033d90a1f0db9346945513e86231542682b
plan_head_after: f419cf8d2a221ff4771506c98ee7bfdd2eb853fb
rework:
  reason: Code-Review 04-42-REVIEW.md
  commits: 6  # gemessen vor dem Abschluss-Commit
  head_before: 0e2ab5c
  head_after: 3b745ba
rework_2:
  reason: Code-Review 04-42-REVIEW.md, zweiter Durchgang
  commits: 4  # gemessen vor dem Abschluss-Commit
  head_before: b1ba3d2
  head_after: b97fbb3
rework_3:
  reason: Code-Review 04-42-REVIEW.md, dritter Durchgang
  commits: 2  # gemessen vor dem Abschluss-Commit
  head_before: 9d418d4
  head_after: bd333e6
---

# Phase 4 Plan 42: Arbeitsdateien im Backend Summary

Der Runner löscht den Prüfzustand eines Auftrags nur noch, wenn ihn niemand mehr braucht, und meldet eine Löschung nur, wenn sie stattgefunden hat.

**Nicht auf main:** Das Tor öffnet erst nach Code-Review, secure-phase und dem Schlusslauf aus 04-45. Kein Push, kein Merge.

## Vorher und nachher

| Fund | Vorher | Nachher |
|---|---|---|
| CR-01 | Ein 409 auf das Lebenszeichen während der Rückmeldung brach ab und löschte den Ordner eines gültigen Auftrags | Sobald die erste Rückmeldung abgeht (`closing`), zählt nur deren Antwort; das Kennzeichen wird beim Eintreffen der Antwort gelesen |
| CR-01a | 5xx, 408, 429 und Umleitungen galten als Ablehnung | Nur eine 4xx außer 408 und 429 lehnt ab, alles andere außer 200 wird wiederholt |
| CR-01b | Eine abgelaufene Reservierung in der Anwendung löschte den Index | Die Anwendung bricht ab, löscht nichts und läuft auf demselben Index noch einmal |
| CR-01c | failed in der Anwendung löschte vor der Rückmeldung | Gelöscht wird erst nach angenommener Rückmeldung |
| CR-01d | purged auch bei liegengebliebenem Ordner | Keine Meldung, die Zeile bleibt, eine Protokollzeile ohne Pfad; der nächste Löschauftrag holt es nach |
| B3 | `/tmp/lo-<job>` blieb nach SIGKILL liegen | Löschauftrag, Start und Leerlauf entfernen es; nur Ordner `lo-<Ziffern>`, keine Verweise |
| W5 | Bei knappem Speicher ruhten auch Löschaufträge | Der Runner fragt dann `POST queue/claim-purge`; ohne diese Route endet die Runde wie bisher, ohne CompanionGone |
| E5 | Ohne PHP-App oder cron blieben Ordner unbegrenzt | Nach 45 Tagen löscht der Container sie im Leerlauf, höchstens stündlich |

Ein wirklich verlorener Auftrag bricht weiter ab: in der Analyse ohne Rückmeldung und mit gelöschtem Ordner (`test_a_refused_heartbeat_stops_the_task_without_ack`, unverändert grün), in der Anwendung räumt der Löschauftrag der nächsten Runde auf.

## Task 3: Antworten des Owners

Die Hauptsitzung hat am 26.12.2026 sieben Punkte mit Empfehlung vorgelegt und gefragt: "Setzen wir alle sieben Punkte wie empfohlen um?" Antwort des Owners am 26.12.2026, wörtlich: **"Ja"**. Der Wortlaut kam über die Hauptsitzung zu diesem Plan. 04-43 bis 04-45 verweisen hierher.

| Punkt | Antwort | Es gilt | Umsetzung |
|---|---|---|---|
| E1 Frist | "Ja" (26.12.2026) | 14 Tage ohne Änderung, dann enden Prüfungen und die Zwischendaten werden gelöscht, auch bei wartenden und freigegebenen Aufträgen | 04-43 |
| E1b Hinweise bestätigen | "Ja" (26.12.2026) | zählt als Änderung | 04-43 |
| E2 Meldung beim Ablauf | "Ja" (26.12.2026) | keine Benachrichtigung | 04-43 |
| E3 README | "Ja" (26.12.2026) | Sätze in DE, EN und FR im Wortlaut des Plans 04-42; gezeigt wurde dem Owner der deutsche Wortlaut | 04-45 |
| E4 Hängende Kopie | "Ja" (26.12.2026) | hängendes `verified` stündlich neu, höchstens dreimal, dann die vorhandene Fehlermeldung; das Ende nach etwa vier Stunden Ausfall wurde genannt | 04-44 |
| E5 Zweite Linie im Container | "Ja" (26.12.2026) | 45 Tage; genannt wurde auch, dass ein ausgeschalteter Container erst nach dem nächsten Start löscht | 04-42 Task 4 |
| Entzogene oder verlassene Freigaben, gelöschte Nutzer | "Ja" (26.12.2026) | nur die Frist, angenommen | keine, Kandidat für Phase 10 |

## Belege

Die Läufe liegen als Dateien im Scratchpad der Sitzung, nicht im Repo.

| Lauf | Ergebnis | Exit |
|---|---|---|
| Task 1 rot | 35 rot, 392 grün, nur an den erwarteten Fällen | 1 |
| Task 2 rot | 34 rot, 448 grün | 1 |
| Task 4 rot | 10 rot, 312 grün | 1 |
| Ganze Suite, Teil 1 | 1694 bestanden, 41 übersprungen | 0 |
| Ganze Suite, Teil 2 | 1722 bestanden, 11 übersprungen | 0 |
| Ganze Suite, Teil 3 | 1704 bestanden, 30 übersprungen | 0 |
| ruff, ruff format, beide auch für scripts und ci | sauber | je 0 |
| pyright (`latest`) | 0 Fehler | 0 |
| vulture | sauber | 0 |

Summe der Suite: 1735 + 1733 + 1734 = 5202, gleich der Zahl gesammelter Fälle (5202 von 5503 ohne Containermarker). Gemessen auf f419cf8 mit `PII_TESTSET_DIR` auf einem leeren Ordner. Freier Speicher vor dem Start 4,5 GB, während des Laufs mindestens einmal 3,5 GB.

Einschränkungen zu den roten Läufen:

- In Task 2 ist ein Teil der Fälle nur rot, weil Funktion oder Nahtpunkt noch fehlten (`claim_purge`, `sweep_profiles`). Das gilt auch für `test_with_memory_the_purge_route_is_not_asked`, der gleichbleibendes Verhalten festhält. Ob diese Fälle die Regel wirklich prüfen, belegen die Mutanten.
- `test_the_sweep_takes_every_profile_and_nothing_else` hatte im roten Lauf einen eigenen Fehler (`LO-5` und `lo-5` sind unter Windows derselbe Ordner), vor dem Produkt-Commit berichtigt.
- `test_a_claimed_job_over_the_limit_keeps_its_folder` war schon vorher grün; er schützt die Reihenfolge und wird durch Mutant 6 rot.

### Mutanten

Alle 18 aus dem Plan sind am Ende rot, dazu 15 zusätzliche. Nach jedem Durchgang war `git diff --exit-code` 0.

| Task | Aus dem Plan | Zusätzlich |
|---|---|---|
| 1 | Kennzeichen nie gesetzt (5 rot); von Anfang an gesetzt (3); beim Absenden gelesen (1); Löschen nach Abbruch der Anwendung, durch Lebenszeichen (2) und durch eigene Meldung (2); `_fail` löscht vor der Rückmeldung (5); 5xx als Ablehnung (9); 409 als UNREACHABLE (2) | 408 und 429 als Ablehnung (4); Umleitung als Ablehnung (4); `_fail` löscht ohne Annahme (3); Abbruch der Analyse löscht nicht (1) |
| 2 | Prüfung des Ordners weg (1); Prüfung des Profils weg (1); Name ohne Anker am Ende (1) und am Anfang (1); Verweisen gefolgt (1); andere Aufgabe angenommen (4); Abruf bei knappem Speicher weg (4) | normaler Abruf bei knappem Speicher (4); Aufräumen beim Start weg (1); Profil nicht entfernt (3); Zeile trotz Resten gelöscht (2); fehlende Route als CompanionGone (4); erster Fehler beendet das Löschen (4) |
| 4 | Alter eine Sekunde früher (4) und später (7); laufender Auftrag nicht ausgenommen (1); Verweisen gefolgt (1, erst nach der Berichtigung); Stundengrenze weg (2); Zeile vor dem Ordner (1) | erst aufräumen, dann abholen (2); Alter immer aus dem Ordner (6); Name ohne Anker (1); Profile im Leerlauf nicht aufgeräumt (1); Fehler beendet die Schleife (1) |

**Ein Mutant überlebte zuerst:** "Verweisen gefolgt" in Task 4. Der Verweis im Test war frisch und fiel schon wegen seines Alters heraus, der Test prüfte die Regel also nicht. Eine alte Zustandszeile macht ihn jetzt zum Kandidaten (f419cf8), danach rot. Am Produkt war nichts zu ändern.

## Abweichungen vom Plan

1. **[Regel 2] Schutz des Rechners in `tests/conftest.py`.** Jeder Test, der die Anwendung startet, hätte sonst im echten `/tmp` und im echten Datenordner aufgeräumt. Ein Fixture lenkt beides für alle Tests ohne Containermarker in einen eigenen Ordner. Zwei Fälle in `test_render.py`, die den echten Pfad prüfen, setzen ihn dafür ausdrücklich zurück.
2. **[Regel 3] Neuer Protokollschlüssel `count`.** Der Plan verlangt die Anzahl im Protokoll, die erlaubten Schlüssel hatten kein passendes Feld. Geändert in `logs.py`, `test_logs.py`, `test_log_calls.py` und in der Liste in `01-SKELETON.md`.
3. **[Regel 2] Zusätzliche Zeile "old work folders not deleted"** mit Anzahl, damit eine gescheiterte Löschung nicht still bleibt.
4. **Namensregel in `work/`:** Ziffern ohne führende Null und höchstens 18 Stellen, genau die Namen, die `config.work_dir` erzeugt und SQLite aufnehmen kann.

Geänderte bestehende Fälle: `test_without_memory_no_claim_is_asked` heißt jetzt `test_without_memory_only_purge_tasks_are_asked` (die Regel hat sich geändert), `test_without_the_companion_no_claim_is_asked` läuft mit und ohne Speicher. Das alte Löschen in der Anwendung hielt kein bestehender Fall fest.

## Nachbesserung nach dem Code-Review (26.12.2026)

Grundlage: `04-42-REVIEW.md`, 0 kritisch, 3 Warnungen, 9 Hinweise. Jeder Fund wurde zuerst am Code geprüft, keiner war falsch. Der Zweig stand dabei auf 0e2ab5c und enthält 04-43.

| Fund | Ergebnis |
|---|---|
| WR-01 | Behoben. Der Abruf der Quelle nutzt `nc.is_refusal` wie jede Meldung. Ohne Entscheidung der PHP-App gibt es keine Rückmeldung, der Auftrag kommt nach Ablauf der Reservierung wieder. Die Begrenzung ist die vorhandene der PHP-App: drei Ausgaben, dann `repeatedly_stuck`, nie `not_readable`. Eine zweite Zählung im Container gibt es bewusst nicht. |
| WR-02 | Behoben, siehe unten |
| WR-03 | Fehlender Fall ergänzt, je für Analyse und Anwendung. Am Produkt war nichts zu ändern. |
| IN-01 | Behoben. `closing` gilt für Löschaufträge von Anfang an. |
| IN-02 | Alle vier Mutanten jetzt rot |
| IN-03 | Restrisiko, siehe unten |
| IN-04 | Behoben: eine Zeile je Auftrag und Grund, wieder neu nach einem Erfolg oder Neustart. Das Setzen von Rechten vor dem Löschen ist nicht gebaut, die Ursache ist im Review nur vermutet. |
| IN-05 | Behoben, kleine Änderung: Ohne Index endet die Anwendung mit `backend_state_lost` (die Oberfläche hat dafür schon den Text "Zwischendaten fehlen"), ohne ein Kind zu starten. Alte `output.pdf` und ihre Prüfsumme gehen vor jedem Lauf, die Ausgaberoute liefert dazwischen nichts. `_remove_document` nimmt `output.pdf` mit. |
| IN-06 | Parameter `running` und sein Test entfernt |
| IN-07 | "purge claim refused" mit `http_status` für alles außer 200, 404 und 405. Der Text ist anders als "claim refused", das `deploy-harp.yml` zählt. |
| IN-08 | Restrisiko, siehe unten |
| IN-09 | Kommentare berichtigt. Zeilen ohne Ordner: Restrisiko, siehe unten |
| 04-43 IN-02 | Gate-Regel 21 prüft jetzt `claimNext`, `claimPurge` samt Leseschritt, `claimPurgeOnly`, `claim`, `claimPurge` und `handOut`. Der Selbsttest baut in jede Stelle einen Schreibaufruf ein, zusätzlich an veränderten echten PHP-Dateien geprüft. `php/` ist unverändert. |

### WR-02: Wann die zweite Linie aufräumen darf

Die erste Lösung (aufräumen nach einer glaubhaft leeren Warteschlange) ist ersetzt. Es gilt die Zeitregel aus "Zweite Nachbesserung" unten.

### Belege

| Lauf | Ergebnis | Exit |
|---|---|---|
| Nachbesserung rot, vier Module | 35 rot, 555 grün, 3 übersprungen | 1 |
| Verlorener Abruf rot, `test_runner.py` | 4 rot, 344 grün, 3 übersprungen | 1 |
| Ganze Suite, Teil 1 | 1715 bestanden, 37 übersprungen | 0 |
| Ganze Suite, Teil 2 | 1735 bestanden, 17 übersprungen | 0 |
| Ganze Suite, Teil 3 | 1723 bestanden, 28 übersprungen | 0 |
| ruff, ruff format, pyright (`latest`), vulture | sauber | je 0 |

Summe: 1752 + 1752 + 1751 = 5255, gleich der Zahl gesammelter Fälle (5255 von 5556 ohne Containermarker). Gemessen auf 3b745ba, Teil 1 und 2 gleichzeitig, Teil 3 danach, freier Speicher vorher 5,7 GB. Ein Teil der 35 roten Fälle war nur rot, weil `nc.Queue` noch fehlte oder sich ein Aufruf geändert hat. Ob sie die Regel prüfen, belegen die Mutanten.

**Mutanten: 31, alle rot, danach `git diff --exit-code` 0.** WR-01 2, WR-02 9, WR-03 1, IN-01 1, IN-02 4, IN-04 2, IN-05 5, IN-07 2, Regel 21 5 (an echten PHP-Dateien). Zwei überlebten zuerst:

- "Leer" bleibt für spätere Runden stehen: Es fehlte ein Fall, ergänzt in ea437b4, danach rot.
- Der Abruf nur für Löschaufträge weckt denselben Zweifel: Die Bedingung dagegen war überflüssig, sie hätte das Aufräumen nur um 10 Minuten verschoben. Entfernt in 3b745ba, der Mutant entfällt damit.

Geänderte bestehende Fälle: Sieben Fälle zur Anwendung legen jetzt einen Index an. `test_an_idle_round_deletes_folders_over_the_limit` heißt jetzt `test_a_quiet_hour_deletes_folders_over_the_limit`, der Teil ohne PHP-App steht in `test_without_any_answer_the_limit_holds_after_an_hour`. `test_the_running_job_is_never_swept` ist mit dem Parameter entfallen, der zugehörige Mutant aus Task 4 ebenso.

## Zweite Nachbesserung: eine einzige Zeitregel (26.12.2026)

Grundlage: Abschnitt "Zweiter Durchgang" im Review (WR-04, IN-10, IN-11) und die Entscheidung der Hauptsitzung für die Zeitregel mit Ergänzung.

**Die Regel (Zeiten durch die Schlusskorrektur unten ersetzt, jetzt 1 Stunde und 10 Minuten):** Die zweite Linie räumt höchstens stündlich auf, sobald seit dem Start und seit dem Ende der letzten Analyse oder Anwendung 6 Stunden vergangen sind (monotone Uhr). Ob die PHP-App antwortet, spielt keine Rolle.

- **WR-04:** "Leer" beweist nichts, die PHP-App sagt es auch bei belegtem Platz. `Queue.EMPTY`, der Zweifel nach verlorenem Abruf und der Abgleich mit den PHP-Reservierungen sind samt Tests entfallen.
- **IN-10:** Löschaufträge zählen nicht mit und verschieben nichts.
- **Ergänzung, nicht im Review:** Schläft der Rechner oder wird der Container angehalten, liegen die 6 Stunden vor dem Stillstand, und ein wartender Auftrag würde nach dem Aufwachen getroffen. Liegt zwischen zwei Runden nach der Wanduhr mehr als 1 Stunde, zählt das deshalb wie ein Start. Die Dauer eines Auftrags gilt nicht als Stillstand.
- **IN-11:** Gate-Regel 21 prüft `claimNext` und `claimPurge` bis zum Ende des Leerzweigs, dazu `nextCandidate` ganz. Schreibaufrufe dahinter, etwa die Reservierung, meldet sie nicht.

Die 6 Stunden und die 1 Stunde sind Setzungen, keine Messungen.

| Lauf | Ergebnis | Exit |
|---|---|---|
| Regel 21 rot | 7 rot, 62 grün | 1 |
| Zeitregel rot, `test_runner.py` | 11 rot, 351 grün, 3 übersprungen; darunter WR-04, IN-10 und der angehaltene Container | 1 |
| Ganze Suite, Teil 1 | 1722 bestanden, 35 übersprungen | 0 |
| Ganze Suite, Teil 2 | 1740 bestanden, 17 übersprungen | 0 |
| Ganze Suite, Teil 3 | 1726 bestanden, 30 übersprungen | 0 |
| ruff, ruff format, pyright (`latest`), vulture | sauber | je 0 |

Summe: 1757 + 1757 + 1756 = 5270, gleich der Zahl gesammelter Fälle (5270 von 5571 ohne Containermarker). Gemessen auf b97fbb3, ein Teil nach dem anderen, vor jedem mindestens 4 GB frei. Der Ruhezustand war im roten Lauf schon grün, weil die erste Lösung ihn abdeckte. Auch der lange Löschauftrag und der Sprung der Wanduhr waren schon grün. Dass diese Fälle die neue Regel prüfen, belegen die Mutanten.

**Mutanten: 18, alle rot, danach `git diff --exit-code` 0.** 14 zur Zeitregel (Wartezeit, Grenze in beide Richtungen, Löschaufträge, Ende und Start, Stillstand, Wahl der Uhr, Rücksprung), 4 zu Regel 21, davon 3 an der echten `JobMapper.php`. Zwei Gegenproben mit erlaubten Schreibaufrufen bleiben ohne Fund. Mutanten der ersten Nachbesserung zur leeren Warteschlange sind mit dem Code entfallen.

Umfang seit b1ba3d2: Produkt 46 Zeilen dazu, 51 weg. Tests 220 dazu, 90 weg.

## Schlusskorrektur (26.12.2026)

Grundlage: Abschnitt "Dritter Durchgang" im Review, IN-12 und IN-13. Beide Wege verletzten die Zusage "45 Tage" (E5).

- **IN-12:** Wartezeit 1 Stunde statt 6, Stillstand ab 10 Minuten statt 1 Stunde. Die längste Reservierung der PHP-App dauert 300 Sekunden, WR-04, langsamer Start und Ruhezustand bleiben geschlossen (Fälle weiter grün). Neuer Fall: Rechner mit 10 Stunden am Tag und täglicher Analyse.
- **Runden ohne Arbeit:** httpx begrenzt nur jeden einzelnen Leseschritt (60 Sekunden), nicht die ganze Antwort. Eine tröpfelnde Antwort hätte jede Runde zum Stillstand gemacht. Abruf und Nachfrage nach der PHP-App dürfen deshalb zusammen höchstens 5 Minuten dauern, dazu kommen 10 Sekunden Pause. Das bleibt unter den 10 Minuten, ein Test hält es fest.
- **IN-13:** Ist `state.db` beschädigt (`SQLITE_CORRUPT`, `SQLITE_NOTADB`), zählt die Zeit des Ordners, wie bei einer fehlenden Zeile. Jeder andere Fehler, auch eine Sperre, wartet auf die nächste Stunde. Während des Aufräumens läuft kein Auftrag, und jede Arbeit ändert die Zeit des Ordners.

Setzungen, keine Messungen: 1 Stunde, 10 Minuten, 5 Minuten.

| Lauf | Ergebnis | Exit |
|---|---|---|
| Rot, `test_runner.py` | 19 rot, 350 grün, 3 übersprungen; ein Teil nur wegen der geänderten Zeiten | 1 |
| Betroffene Module (sieben) | 640 bestanden, 3 übersprungen | 0 |
| ruff, ruff format, pyright (`latest`), vulture | sauber | je 0 |

Mutanten: 10, alle rot, danach `git diff --exit-code` 0. Die ganze Suite lief danach nicht noch einmal, sie gehört in den Schlusslauf 04-45. `_idle_rounds` in den Tests zählt jetzt auch Runden, die mit einem Fehler enden. Umfang: Produkt 44 Zeilen dazu, 29 weg, Tests 123 dazu, 25 weg.

### Restrisiken

- **Rechner ohne eine ruhige Stunde am Stück:** Kommt zwischen Start oder Aufwachen, Analysen und Ausschalten nie 1 Stunde zusammen, räumt der Container nicht selbst auf. Es bleiben die Löschaufträge der PHP-App. Fehlt sie ebenfalls, bleiben die Ordner liegen.
- **Auftrag über 45 Tage, der nach dem Start länger als 1 Stunde nicht abholbar ist** (Speicher knapp, PHP-App nicht erreichbar): Sein Ordner geht. Er endet sichtbar mit `backend_state_lost`, nie als `verified`. Läuft cron, gibt es solche Aufträge nach der Frist aus 04-43 (14 Tage) nicht mehr.
- **`state.db` dauerhaft gesperrt oder nicht zu öffnen:** Es wird nicht aufgeräumt, stündlich steht "cleanup failed" im Protokoll.
- **Stillstand mitten in einem Löschauftrag** ist von einem langen Löschauftrag nicht zu unterscheiden und zählt nicht als Start.
- **Uhrsprünge (IN-03):** Ein Rücksprung der Wanduhr löscht nichts. Stand die Uhr beim Schreiben weit vorn, bleibt ein Ordner entsprechend länger. Stand sie weit zurück und wird gestellt, gilt ein frischer Prüfzustand als alt und geht frühestens 1 Stunde später. Kandidat für secure-phase.
- **Geduld der Rückmeldung (IN-08):** Drei Versuche in etwa 6 Sekunden. In einem längeren Wartungsmodus geht die Rückmeldung verloren, der Auftrag beginnt neu, nach drei Ausgaben endet er als `repeatedly_stuck`. Eine Gesamtgrenze je Versuch fehlt, der Fall einer tröpfelnden Antwort ist nicht nachgestellt.
- **Zustandszeile ohne Ordner (IN-09):** bleibt nach entferntem Ordner und entfernter PHP-App stehen, mit Prüfsumme der Quelle, ohne Dokumenttext.

## Nicht geprüft

- **Linux:** Alle Läufe hier unter Windows. Lokal übersprungen ist `test_purge_removes_a_link_itself_and_reports` (Verweise brauchen dort ein Recht); er läuft in CI unter Linux. Die übrigen Fälle mit Verweisen liefen mit Junctions statt symbolischer Verweise.
- **Container:** kein echter Lauf mit LibreOffice, kein echtes SIGKILL, kein Docker (gehört 04-43 und 04-45).
- **Gegenstelle:** `claim-purge` nur gegen eine nachgestellte Antwort. Die PHP-Route ist mit 04-43 im Zweig, das Zusammenspiel zeigt erst der Schlusslauf.

## Offen und zu beachten

- Ein ausgeschalteter Container löscht erst nach dem nächsten Start (dem Owner genannt). Das Alter hängt an der Uhr des Rechners.
- Wer in Phase 10 die Frist verlängert, muss die 45 Tage neu rechnen.
- T-04-130 bis T-04-135 sind im Backend umgesetzt, T-04-134 wirkt erst mit der Route aus 04-43; geprüft werden sie in secure-phase. JOB-04 wird hier nicht abgehakt. STATE und ROADMAP schreibt die Hauptsitzung.

## Self-Check: PASSED
