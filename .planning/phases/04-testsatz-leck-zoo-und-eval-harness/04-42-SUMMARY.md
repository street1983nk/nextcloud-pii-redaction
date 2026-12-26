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
    - backend/tests/conftest.py
    - backend/tests/test_runner.py
    - backend/tests/test_nc.py
    - backend/tests/test_render.py
    - backend/tests/test_logs.py
    - backend/tests/test_log_calls.py
    - .planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-SKELETON.md
decisions:
  - "Owner 26.12.2026: E1 bis E5 wie empfohlen, Antwort wörtlich 'Ja'"
  - "E5: 45 Tage, WORK_MAX_AGE_SECONDS"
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

## Nicht geprüft

- **Linux:** Alle Läufe hier unter Windows. Lokal übersprungen ist `test_purge_removes_a_link_itself_and_reports` (Verweise brauchen dort ein Recht); er läuft in CI unter Linux. Die übrigen Fälle mit Verweisen liefen mit Junctions statt symbolischer Verweise.
- **Container:** kein echter Lauf mit LibreOffice, kein echtes SIGKILL, kein Docker (gehört 04-43 und 04-45).
- **Gegenstelle:** `claim-purge` nur gegen eine nachgestellte Antwort, die PHP-Route entsteht in 04-43. Das Zusammenspiel zeigt erst der Schlusslauf.

## Offen und zu beachten

- Ein Löschauftrag, dessen Löschen länger als 30 Sekunden dauert, bekommt von der PHP-App ein 409 auf das Lebenszeichen und meldet in dieser Runde nichts. Das Löschen läuft im Hintergrund zu Ende, der nächste Löschauftrag meldet es. Am Code gelesen, vorher schon so.
- Ein ausgeschalteter Container löscht erst nach dem nächsten Start (dem Owner genannt). Das Alter hängt an der Uhr des Rechners.
- Wer in Phase 10 die Frist verlängert, muss die 45 Tage neu rechnen.
- T-04-130 bis T-04-135 sind im Backend umgesetzt, T-04-134 wirkt erst mit der Route aus 04-43; geprüft werden sie in secure-phase. JOB-04 wird hier nicht abgehakt. STATE und ROADMAP schreibt die Hauptsitzung.

## Self-Check: PASSED
