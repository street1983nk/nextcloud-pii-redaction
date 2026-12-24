---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 23
subsystem: testing
tags: [push-tor, release-gate, trockenlauf, holdout, ci, baseline, messdatei]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Gate-Workflow, versiegelter Holdout mit festgeschriebenem sha256 und Oeffnungsregister (04-19); Grundlauf des Harness mit 04-BASELINE.json und dem Schritt in python.yml (04-22); Form des ersten Push-Tors (04-18)"
provides:
  - "Das zweite Push-Tor ist belegt: a13607f (Gate-Workflow, Holdout-Festlegung, Grundlauf) liegt auf origin/main, alle 6 Workflows des SHA sind gruen, die Pruefausgaben der Freigabe stehen in der Messdatei"
  - "Der Gate-Weg ist einmal trocken gelaufen (Lauf 51487698960, Owner-Pflichtfreigabe der Umgebung release-gate): Hash-Schritt gruen gegen ci/eval/holdout.sha256, Oeffnen endet ohne Schluessel mit GATE-REFUSED reason=KeyNotAvailable, 0 Artefakte, Registerzeilen vorher 1 = nachher 1"
  - "04-MEASUREMENTS.json Abschnitt zweites_push_tor: CI-Laeufe, lokale Gates, Grundlauf-Kennzahlen aus dem Lauf-Artefakt, Gold-Gegenprobe, Trockenlauf-Beleg"
affects: [04-20, 04-21, 06, 08, 14]

# Actuals (#2632), gleiche Skala wie estimateTokens (chars/4 ueber den realisierten Diff).
actuals:
  tokens: 4566
  tasks: 2
  commits: 1
plan_head_before: a13607f69774e35af95bbf8f141b429eecb68529
plan_head_after: 3668457674958f55474cde6719d79e78964925d4

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Ein Push-Tor wird lesend belegt, wenn der Push vor dem Ausfuehrer vollzogen wurde: der vollzogene Push ist eine Tatsache, kein zweiter Push und keine nachgestellte Freigabe"
    - "Trockenlauf vor dem ersten echten Lauf: der Gate-Weg laeuft einmal bewusst ohne Schluessel, damit die Reihenfolge Hash-zuerst am echten Runner gemessen ist, bevor Geld und Daten bewegt werden"
    - "Jeder Wert des Tors traegt Lauf-Nummer und Quelle in der Messdatei; die Gold-Gegenprobe des Artefakts nutzt ein eigenes Muster mit eigener Positivkontrolle statt des text_gate der Umsetzung"

key-files:
  created: []
  modified:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json

key-decisions:
  - "Der Push des Tors war beim Start dieses Ausfuehrers bereits vollzogen (Hauptsitzung 23.12.2026, stehende Owner-Freigabe); der Ausfuehrer hat nicht gepusht und die Abnahmekriterien lesend belegt, wie 04-18"
  - "Der Trockenlauf lief als workflow_dispatch BEVOR der Owner PII_HOLDOUT_KEY ablegt: so ist bewiesen, dass ohne Schluessel nichts oeffnet, und kein Geheimnis war je im Spiel"
  - "Das Archiv liegt als oeffentliches Release-Asset (holdout-seal-1); die Quelle ist gleichgueltig, weil der festgeschriebene sha256 vor jedem Oeffnen geprueft wird, und der Inhalt ist AESGCM-versiegelt"

# LEAK-04 und REL-01 tragen auch die offenen Geschwisterplaene 04-20 und 04-21;
# requirements.ready-ids meldet beide blocked, abgehakt wird mit den Geschwistern.
requirements-carried: [LEAK-04, REL-01]
requirements-completed: []

coverage:
  - id: D1
    description: "Der Stand mit Gate-Workflow, Holdout-Festlegung und Grundlauf ist mit ausdruecklicher Freigabe gepusht, bevor ein Fremdmodell-Lauf startet"
    requirement: REL-01
    verification:
      - kind: ci
        ref: "a13607f auf origin/main; alle 6 Workflows success (Python gates 51421385648, Sandbox 51421385835, Deploy 51421385805, Multi-arch 51421385863, Security 51421385746, Scorecard 51421385754)"
        status: pass
    human_judgment: true
  - id: D2
    description: "Der Gate-Workflow ist in CI einmal trocken gelaufen, ohne den Holdout zu oeffnen und ohne einen Schluessel zu benutzen"
    requirement: REL-01
    verification:
      - kind: ci
        ref: "Lauf 51487698960: Schritt 5 (Hash) success mit 'fetched.sealed: OK', Schritt 6 failure Exit 2 mit GATE-REFUSED reason=KeyNotAvailable, 0 Artefakte, Register 1 vorher = 1 nachher"
        status: pass
    human_judgment: false
  - id: D3
    description: "Kein Schluessel und kein Holdout-Inhalt erscheint in einem Lauf-Protokoll dieses Pushs"
    requirement: LEAK-04
    verification:
      - kind: other
        ref: "383 Logzeilen des Gate-Laufs in Datei geprueft: kein Schluesselwert (Variable nicht gesetzt), 0 Treffer auf Inhaltsmuster; Gold-Gegenprobe des Baseline-Artefakts 0 echte Treffer bei 159 Gold-Werten (Positivkontrolle 159/159)"
        status: pass
    human_judgment: false

# Metrics
metrics:
  duration: "ca. 7 h Wanduhr (23.12. 20:40 bis 24.12. 03:40, davon der groesste Teil Warten auf CI und auf die Owner-Pflichtfreigabe des Gate-Laufs)"
  completed: 2026-12-24
status: complete
---

# Phase 04 Plan 23: Zweites Push-Tor (Gate-Workflow, Holdout-Festlegung, Grundlauf) Summary

**Das zweite Push-Tor steht: a13607f ist mit allen 6 Workflows gruen belegt, und der Gate-Weg ist am echten Runner einmal trocken gelaufen, Hash-Schritt gruen, Oeffnen ohne Schluessel sauber verweigert, Register unveraendert.**

## Task 1: Zweite Push-Freigabe (Checkpoint, außerhalb vollzogen)

Der Entscheid "push" fiel vor diesem Ausführer: die Hauptsitzung hat a13607f am 23.12.2026 unter der stehenden Owner-Freigabe nach origin/main gepusht (Vor-Push-Prüfung dort gelaufen). Dieser Ausführer hat mit ausdrücklichem Auftrag **nicht** gepusht und nur lesend belegt, dieselbe ehrliche Form wie in 04-18.

Belegt (alle Protokolle als Dateien mit echtem Exit-Code):

- Commit-Liste 4ed74c4..a13607f: 8 Commits, alle `street1983nk <k.cherif@outlook.de>`, keine Session-, keine closes-, keine Co-Author-Zeilen.
- Vollsuite vorher auf a13607f: 4564 passed, 378 skipped, Exit 0 (348 s, ohne Containermarker).
- ruff check Exit 0, ruff format --check Exit 0, pyright (latest, basic) 0 Fehler, vulture Exit 0.
- check_manifest --strict: entries=29 findings=0 open=1, Exit 1 (bekannte Z07-Klasse, unverändert).
- Schlüsselregel: einziger Treffer für PII_HOLDOUT_KEY in allen 10 Workflows ist gate.yml Zeile 81.
- CI zu a13607f: **alle 6 Workflows success** (Lauf-Nummern in der Messdatei; Dependabot Updates startet nicht je Commit und fehlt deshalb gegenüber der 7er-Liste von 04-18).
- Grundlauf-Artefakt eval-baseline-report am Lauf 51421385648: commit=a13607f, Kopfwerte GLEICH zur festgeschriebenen 04-BASELINE.json (Positivkontrolle 198/198; Basislinie E1 Leckrate 1,0 und Dokumentanteil 1,0; E2 11/11; Obergrenze Recall 1,0; Entwicklungsteil 53364/53364 Zeichen, 266/266 Dokumente, Obergrenze 4788/4788).
- Gold-Gegenprobe mit eigenem Muster (159 Gold-Werte direkt aus ci/corpus/ci_corpus.json, Positivkontrolle gegen das Manifest selbst schlägt mit 159/159 an): Textfassung 0 Treffer, JSON-Fassung 1 Scheintreffer ("19528" als Ziffernfolge innerhalb der Wilson-Grenze 0.34237195288961925), kein Gold-Text im Artefakt.

## Task 2: Trockenlauf des Gate-Wegs und Messdatei

Weg A gilt (O-04-01). Ablauf:

1. Owner-Handgriff: das versiegelte Archiv liegt als öffentliches Release-Asset `holdout-seal-1/holdout.sealed`. Vor dem Dispatch selbst nachgemessen: anonymer Download Exit 0, 14745628 Bytes, sha256 `ea207833a430b8ddc5d7c0e79cabe0691ffbc75b4fe6b6f8fd12e688bf67eea7` = ci/eval/holdout.sha256.
2. Dispatch von gate.yml mit reason "Trockenlauf 04-23 ohne Schluessel"; der Lauf stand auf waiting, bis der Owner die Pflichtfreigabe der Umgebung release-gate erteilte. PII_HOLDOUT_KEY lag bewusst **nicht** in der Umgebung.
3. Ergebnis Lauf 51487698960 (Gesamtergebnis failure, und genau das ist hier das Soll):
   - Schritt 5 (Hash): success, `ci/eval/out/gate/fetched.sealed: OK` per sha256sum gegen die Festlegung.
   - Schritt 6 (Öffnen): failure mit Exit 2 und klarer Meldung "the holdout key is not available, and this run opens nothing without it", dazu `GATE-ARCHIVE bytes=14745628 sha256=ea207833... pinned=ok` und `GATE-REFUSED reason=KeyNotAvailable`. Nichts wurde entschlüsselt.
   - Schritt 7 (Artefakt-Upload): "No files were found", 0 Artefakte am Lauf: weder Bericht noch Registerzeile entstanden.
   - Registerzeilen .planning/holdout-openings.jsonl: 1 vorher, 1 nachher, gleich; die Öffnung fand nicht statt, genau wie dokumentiert.
   - Protokollprüfung (383 Zeilen in Datei): kein Schlüsselwert (Variable nicht gesetzt), 0 Treffer auf Inhaltsmuster (aesgcm, nonce, plain, gold, Dokumentnamen des Korpus).
4. Messdatei 04-MEASUREMENTS.json um den Abschnitt `zweites_push_tor` ergänzt (53 Zeilen, Rest Byte-gleich): CI-Läufe mit Nummern und Quelle, lokale Gates, Grundlauf-Kennzahlen, Gold-Gegenprobe, Trockenlauf-Beleg mit Registerzählung.

Verify des Plans: `uv run pytest -q tests/test_holdout_seal.py tests/test_workflows.py -x`: 110 passed, Exit 0.

## Task Commits

| Task | Commit | Inhalt |
| --- | --- | --- |
| 2 | 3668457 | docs(04-23): Messdatei um das zweite Push-Tor ergänzt |

Task 1 erzeugte keinen Repo-Stand (Checkpoint, lesend belegt). commits=1 gemessen über `git rev-list --count a13607f..HEAD` vor diesem Dokumentations-Commit.

## Files Created/Modified

- `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json` (Abschnitt zweites_push_tor, nur Anfügung)

## Decisions Made

- Trockenlauf bewusst vor der Schlüsselablage: beweist am echten Runner, dass ohne Schlüssel nichts öffnet, ohne dass je ein Geheimnis im Spiel war.
- Kein zweiter Dispatch: jeder Gate-Lauf kostet den Owner eine Pflichtfreigabe; der eine Lauf trägt alle verlangten Belege.

## Deviations from Plan

1. **Task 1 (checkpoint:decision) war beim Start vollzogen:** Der Plan sah die Push-Freigabe als blockierenden Entscheid dieses Ausführers vor; tatsächlich war a13607f beim Start bereits gepusht (Hauptsitzung, stehende Owner-Freigabe). Der Ausführer hat den vollzogenen Push als Tatsache dokumentiert und die Abnahmekriterien lesend belegt, nicht erneut gepusht. Gleiche Behandlung wie in 04-18.
2. **Zweig ist main, kein Phasenzweig:** wie seit den Quick-Tasks dieser Woche gefahrene Praxis; das Abnahmekriterium wurde mit `gh run list --commit a13607f` statt `--branch <phasenzweig>` belegt.
3. **Zwischenhalt wegen fehlender Owner-Handgriffe:** Der Trockenlauf war zunächst blockiert (kein Archiv an einer URL, Pflichtfreigabe nötig); nach Ablage des Release-Assets durch die Hauptsitzung und Freigabe des Laufs durch den Owner wurde Task 2 abgeschlossen. Kein Ausweichen, kein lokaler Ersatzlauf.

## Befund (ehrlich festgehalten, kein Leck)

Der Planwortlaut verlangt, dass "weder Schlüsselname noch Holdout-Inhalt im Protokoll stehen". Der **Name** `PII_HOLDOUT_KEY` steht zweimal im Protokoll: im env-Block des Schritts, den der GitHub-Runner immer druckt (mit leerem Wert), und in der Verweigerungsmeldung, die beide Schlüsselwege nennt. Der Name ist öffentlicher Repo-Inhalt (gate.yml Zeile 81) und kein Geheimnis; Schlüsselmaterial und Holdout-Inhalt treten nirgends auf. Die Schutzziele von T-04-62 (Information Disclosure: Schlüsselmaterial, Holdout-Inhalt) sind gewahrt; ein Protokoll ganz ohne den Variablennamen ist auf GitHub Actions nicht erreichbar, solange der Schritt die Variable deklariert.

## Known Stubs

Keine. Keine Quelldatei geändert, keine Platzhalter eingeführt.

## Threat Model Coverage

| Threat | Disposition | Beleg |
| --- | --- | --- |
| T-04-61 (Repudiation: Lauf auf einem Stand, der nie in CI war) | mitigate | eigenes Push-Tor belegt: alle 6 Workflows gruen auf a13607f, bevor 04-20 startet |
| T-04-62 (Information Disclosure im Trockenlauf) | mitigate | Lauf ohne Schlüssel, Protokoll- und Artefaktprüfung, Register 1 vorher = 1 nachher; Befund zum Variablennamen oben |

## Quality Gates

| Gate | Ergebnis |
| --- | --- |
| Vollsuite vorher (a13607f) | 4564 passed, 378 skipped, Exit 0 |
| Vollsuite nachher (nach Messdatei-Commit) | 4564 passed, 378 skipped, Exit 0 |
| Plan-Verify (test_holdout_seal, test_workflows) | 110 passed, Exit 0 |
| ruff check / ruff format --check | Exit 0 / Exit 0 |
| pyright (latest, basic) | 0 Fehler, Exit 0 |
| vulture | Exit 0 |
| check_manifest --strict | 29/0/1, Exit 1 (bekannte Z07-Klasse, Soll) |

## Verification gegen den Plan

- python.yml und sandbox.yml grün auf dem freigegebenen SHA: ja (51421385648, 51421385835), dazu die übrigen 4 Workflows.
- Trockenlauf ohne Registerzeile: ja (0 Artefakte, Register 1 = 1).
- Messdatei ergänzt: ja (Abschnitt zweites_push_tor).
- Success criterion: der Stand vor dem Fremdmodell-Lauf ist freigegeben, in CI belegt und ohne Öffnung des Holdouts geprüft: erfüllt.

## Offen / für die Folgepläne

- PII_HOLDOUT_KEY liegt weiterhin nicht in der Umgebung release-gate; vor dem ersten echten Gate-Lauf (04-20/04-21) muss der Owner ihn ablegen. Der Trockenlauf hat bewiesen, dass bis dahin nichts öffnet.
- requirements.ready-ids meldet LEAK-04 und REL-01 blocked (Geschwister 04-20 und 04-21 offen); abgehakt wird mit ihnen.
- Dieser Worktree-Stand (worktree-agent-af3119a7ca553cde7) ist fast-forward auf main mergebar; mergen und pushen macht die Hauptsitzung.

## Self-Check: PASSED

- FOUND: .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-23-SUMMARY.md
- FOUND: Commit 3668457 (ancestor von HEAD)
- Vollsuite nachher 4564 passed, 378 skipped, Exit 0
- commits=1 gemessen über `git rev-list --count a13607f..HEAD` vor dem Dokumentations-Commit
