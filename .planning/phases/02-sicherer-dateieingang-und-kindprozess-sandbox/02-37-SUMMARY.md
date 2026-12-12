---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 37
subsystem: infra
tags: [safe-01, safe-04, l-02-15, ar-02-15, t-02-46, t-02-97, t-02-98, t-02-103, kanarien, maskierung]
requires:
  - phase: 02-12
    provides: "Leseproben im Jail (probes/read_secrets.py) und die JAIL-READ-Zeile je Profil"
  - phase: 02-21
    provides: "Containerbeweis in sandbox.yml auf amd64 und arm64, Messartefakt je Architektur"
provides:
  - "backend/tests/canaries.py: der einzige Ort, der PII_CANARY_SECRET, PII_CANARY_HP und PII_CANARY_KEY liest"
  - "digest()/digests(): sha256[:16] als Antwortform, nie der Wert"
  - "matches_environment()/mismatch_message(): der Vergleich APP_SECRET gegen PII_CANARY_SECRET ohne Wertausgabe"
  - "plaintext_hits() samt Positivkontrolle: Suche in Ausgabe, Antwortdateien und Messdatei des Laufs"
  - "AST-Gate ueber backend/tests und ci: jeder Leseort muss canaries.py sein, auch bei nicht-literalem Schluessel"
  - "canary_problems() in test_workflows.py: ableitbare Werte, fehlende Maske, ausgegebene Werte, Reihenfolge vor dem ersten Containerstart"
  - "sandbox.yml: Kanarien je Lauf aus openssl rand -hex 16, drei ::add-mask::-Zeilen, Weitergabe nur ueber GITHUB_ENV"
affects: [02-38, 02-40, phasenabschluss-02]
tech-stack:
  added: []
  patterns:
    - "Ein Leseort je Geheimnis: alle anderen Dateien bekommen Woerter und Digests, nie Werte"
    - "Zusicherung nur auf einen Wahrheitswert; der Meldungstext wird vorher aus Digests gebaut, weil pytest jeden Ausdruck der assert-Zeile zeigt"
    - "Messen, wo die Werte bekannt sind: der Containertest sucht seine eigenen Werte in seinen eigenen Texten, statt ein fremdes Log zu scannen"
    - "Jede Nullmessung mit eigener Positivkontrolle im gleichen Lauf (plaintext_search_controls)"
key-files:
  created:
    - backend/tests/canaries.py
    - backend/tests/test_canary_hygiene.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-37-canary-hygiene.log
  modified:
    - backend/tests/probes/read_secrets.py
    - backend/tests/test_jail_container.py
    - backend/tests/test_jail_container_helpers.py
    - backend/tests/test_container_smoke.py
    - backend/tests/test_container_ar_risks.py
    - backend/tests/test_workflows.py
    - .github/workflows/sandbox.yml
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
key-decisions:
  - "DIGEST_CHARS = 16: ein Kanarienwert hat 32 Hexzeichen, ein Fingerabdruck 16, damit sind die zwei Formen nie zu verwechseln"
  - "Die lesbare Kanarie bleibt als Positivkontrolle im Containerlauf: canary_hits gleich [digest], sonst waere eine blinde Probe nicht von einer dichten zu unterscheiden"
  - "Die alten oeffentlichen Logs bleiben stehen: die Werte waren wertlose Attrappen, und ar_measure_794f015 verweist auf Lauf 46288391893"
  - "Der Scan des neuen Logs heisst im Messwert new_run_masked_only und belegt ausdruecklich nur die Maskierung"
patterns-established:
  - "Workflow-Tor auf eine Reihenfolge: canary_problems() prueft, dass der Erzeugungsschritt vor jedem docker run steht, und zaehlt nur Zeilen, die mit docker run beginnen, damit ein Kommentar nicht mitzaehlt"
requirements-completed: [SAFE-01, SAFE-04]
duration: 100min
completed: 2026-12-12
---

# Phase 02 Plan 37: Kanarien nie im Klartext Summary

**Die drei Kanarien entstehen jetzt je Lauf zufällig, werden maskiert und verlassen keinen Test mehr als Wert; dass sie in Ausgabe, Antwortdateien und Messdatei nicht vorkommen, ist im Container gemessen, wo die Werte bekannt sind, mit eingesetztem Wert als Positivkontrolle.**

## Performance

- **Duration:** rund 100 min lokale Arbeit, Task 3 am 12.12.2026 nach dem Push ausgewertet
- **Tasks:** 3 von 3 fertig
- **Files modified:** 11 (3 neu, 8 geändert)

## Accomplishments

- **Ein Leseort.** `backend/tests/canaries.py` ist die einzige Datei, die die drei Variablen liest. `test_jail_container.py`, `test_container_smoke.py` und `test_container_ar_risks.py` bekommen `secret()`, `values()`, `digests()` und `matches_environment()`. Das AST-Gate in `test_canary_hygiene.py` (14 Tests) hält das fest und erkennt auch `os.environ[name]` mit Schleifenvariable, also den Fall, der vorher im Repo stand.
- **Der Klartext-Vergleich ist beseitigt.** `test_container_smoke.py` verglich `APP_SECRET` und `PII_CANARY_SECRET` direkt; ein Fehlschlag hätte beide Werte in den pytest-Diff und damit in ein öffentliches Log geschrieben. Jetzt prüft die Zusicherung einen Wahrheitswert, und der Meldungstext kommt aus `mismatch_message()` mit zwei Digests.
- **Die Werte sind nicht mehr ableitbar.** `sandbox.yml` erzeugt sie mit `openssl rand -hex 16`, meldet jeden mit `::add-mask::` und gibt sie nur über `GITHUB_ENV` weiter; der Schritt steht vor der Zertifikatsablage und vor jedem `docker run`. Zwei neue Tests in `test_workflows.py` halten das fest.
- **Die Nullmessung ist eine Messung, keine Abwesenheit.** `plaintext_hits()` sucht die drei Werte in der erfassten Ausgabe, in den Antwortdateien der Proben und in der Messdatei des Laufs. Im selben Lauf wird dieselbe Suche an denselben drei Texten mit eingesetztem Wert kontrolliert: je genau ein Treffer. Lauf 48936382421: `JAIL-PLAINTEXT output=0 answers=0 measurements=0 searched_lines=27 profiles=6 control=ja` auf amd64 (Zeile 3275) und arm64 (Zeile 6846).

## Task Commits

1. **Task 1 (RED): Kanarien-Hygiene als Tor, Suche mit Positivkontrolle** - `7df2841` (test)
2. **Task 2 (GREEN): ein Leseort für die Kanarien, Antwort nur als Hash** - `4696993` (feat)
3. **Task 2: Kanarien je Lauf zufällig und maskiert, Nullmessung im Container** - `f0b1317` (feat)
4. **Befund außerhalb des Plans vermerkt** - `0667f69` (docs)
5. **Bestätigungslauf der Suite im Rohlog** - `7551db0` (docs)
6. **Merge** - `3d5c247`, **Lage nachgezogen** - `c8fa5e3`

## AR-02-15: was der Lauf belegt und was nicht

Ausgewertet auf Lauf **48936382421** (SHA `c8fa5e3f2eb19f2704f6b6cd1c59fbb630130b87`), Jobs 150510609870 (amd64) und 150510610093 (arm64), beide success. Protokoll je Zeile mit Lauf-Nummer in `raw/02-37-canary-hygiene.log`, Abschnitt 11; Messwert `gap_l_02_15`.

| Nachweis | Beweist er das Verhalten? |
|---|---|
| Die zwei neuen Containerfälle, beide Architekturen | **Verhalten, und das ist der Dichtheitsbeleg.** Der Testprozess kennt die Werte des Laufs und sucht sie in seinen eigenen Texten: 0 Treffer, und in der Kontrolle mit eingesetztem Wert je 1. `JAIL-CANARY-CONTROL profile=detect readable=read control=read canary_hits=1 as_expected=ja` zeigt zugleich, dass die Probe nicht blind ist. |
| Die zwölf JAIL-READ-Zeilen | **Verhalten.** Sechs Profile je Architektur, alle mit `control=read` und `canary_hits=0`. `control=read` ist die Positivkontrolle in derselben Zeile: die Probe lief und konnte ihren eigenen Arbeitsordner lesen, die Verweigerungen daneben sind also das Jail und kein fehlgeschlagener Start. |
| `***` im Log, 57 Zeilen je Architektur | **Nur die Maskierung, ausdrücklich nicht die Dichtheit.** GitHub ersetzt die Werte strukturbedingt; ein Schritt, der einen Wert absichtlich ausgibt, zeigt im Log genauso `***`. Deshalb heißt der Messwert `new_run_masked_only`. |
| Kein Wort aus 32 Hexzeichen im ganzen Log (7187 Zeilen) | **Schwacher Beleg, mit Positivkontrolle ehrlich gemacht.** Die Null allein sagt nichts: dieselbe Suche am alten Lauf 48879865787 gibt auch 0, obwohl dort 120 Werte im Klartext stehen, weil die alten Werte die Form `canary-app-{run}` hatten. Erst ein angehängtes Wort aus `openssl rand -hex 16` zeigt, dass die Suche greift (1 gegen 0). |
| Containerzahlen | 58 passed, 2002 deselected (amd64); 57 passed, 1 skipped (arm64). Die Übersprungene ist `test_container_soffice_risk.py:121`, der gewollte amd64-Fall aus Quick 261129-7ze. 58 statt 56 vor diesem Plan: genau die zwei neuen Fälle. |

## Befund: der Klartext stand in jedem grünen Lauf, nicht nur im Fehlerfall

Der Plan beschrieb L-02-15 als Risiko für einen roten Schritt: ein Fehlschlag könnte die Werte in den pytest-Diff schreiben. Die Nachmessung zeigt etwas anderes. Die alten Kanarien kamen aus der Lauf-Nummer (`canary-app-{run_id}`, `canary-hp-{run_id}`, `canary-key-{run_id}`), und `docker run` schrieb sie als `-e`-Argumente in das Log. Gezählt am 12.12.2026 in den Job-Logs:

| Lauf | Vorkommen je Wert | Summe | Was der Lauf belegt |
|---|---|---|---|
| 46288391893 | 40 | **120** | der historische Messwert, auf den `ar_measure_794f015` verweist |
| 48879865787 | 40 | **120** | Containerbeweis von 02-33 |
| 48801760397 | 40 | **120** | Containerbeweis der Welle 9, auf den `02-29-SUMMARY.md` für AR-02-02 verweist |

48801760397 stand nicht im Plan und ist bei der Nachmessung dazugekommen. Der Schaden ist null: es waren wertlose Attrappen, aus der Lauf-Nummer ableitbar, mit Rechten nirgends. Falsch war die Beschreibung der Lücke. Sie las sich wie ein Risiko für den Fehlerfall, war aber der Zustand jedes grünen Laufs, und das gehört so in `02-ACCEPTED-RISKS.md`, wenn AR-02-15 beim Phasenabschluss geschlossen wird.

Die alten Logs bleiben stehen (Entscheid im Plan, von mir bestätigt): die Werte sind wertlos, und `ar_measure_794f015` verweist auf 46288391893. Ein Löschen würde einen Beleg entfernen und nichts schützen. Im neuen Lauf kommt die alte Form nicht mehr vor (0 Vorkommen).

## Decisions Made

1. **`GITHUB_ENV` allein hätte das Leck nicht geschlossen.** Nachgeprüft statt übernommen: `CERTS` wird in `sandbox.yml:172` über `GITHUB_ENV` gesetzt und steht trotzdem 20 mal im Log. Tragend ist allein `::add-mask::`. Der Plan verlangt beides, und nur deshalb wirkt es.
2. **Fingerabdruck statt Wert, 16 Hexzeichen.** Ein Wert hat 32, also kann in derselben Messdatei ein Treffer stehen und `plaintext_hits_measurements=0` gelten, ohne Widerspruch.
3. **Die lesbare Kanarie bleibt.** Ohne sie wäre `canary_hits=0` in den JAIL-READ-Zeilen nicht von einer Probe zu unterscheiden, die nichts sucht.

## Deviations from Plan

1. **Der Arbeitsbaum des Ausführers stand 280 Commits hinter `main`**, die Plandatei existierte dort nicht. Vorgespult mit `git merge --ff-only main`; danach ein Commit über `main`, kein Merge-Commit. Die Falle ist in `deferred-items.md` vermerkt, der Vorschlag `.claude/worktrees/` in `.gitignore` liegt beim Owner.
2. **Drei Planangaben hat die Messung widerlegt**, Abschnitt 9 des Rohlogs: sie stehen dort mit Befehl und Ausgabe, nicht als Behauptung.

## Issues Encountered

- Die erste Fassung des Workflow-Tors fand den eigenen Kommentar statt des Schritts (`source.find("docker run")`); jetzt zählen nur Zeilen, deren Text mit `docker run` beginnt.
- Ein `grep -c "github.run_id"` schlug auf den eigenen erklärenden Kommentar an; der Kommentar ist umformuliert.

## Offen (nicht behoben, nicht behauptet)

- **AR-02-15 beim Phasenabschluss neu fassen**: der Restbefund ist nicht mehr "ein roter Schritt könnte Werte zeigen", sondern "drei alte Läufe tragen Attrappen im Klartext, künftige nicht mehr".
- **Owner-Entscheid**: die alten öffentlichen Logs löschen. Empfehlung von Ausführer und Hauptsitzung: nein, Begründung oben.

## Next Phase Readiness

SAFE-01 und SAFE-04 sind für diesen Plan erfüllt. Keine Abhängigkeit der Wellen 11 bis 18 hängt an 02-37.

## Self-Check: PASSED

- Jede Zahl in diesem SUMMARY steht mit Lauf-Nummer oder Zeilennummer im Rohlog oder im Messwert.
- Kein Kanarienwert in SUMMARY, Rohlog oder Messdatei: `grep -cE "\b[0-9a-f]{32}\b"` und `grep -cE "canary-(app|hp|key)-[0-9]+"` geben 0.
- `02-MEASUREMENTS.json`: genau ein neuer Schlüssel `gap_l_02_15`, die sechs vorhandenen bitgleich (geprüft durch Vergleich der geparsten Werte), Diff +87 Zeilen, 0 Löschungen.
