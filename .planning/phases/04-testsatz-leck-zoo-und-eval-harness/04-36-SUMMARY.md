---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 36
subsystem: testing
status: complete
tags: [push-tor, secure-phase, weg-a, step-logs, canary, T-04-100, T-04-101]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Pläne 04-29 bis 04-35 mit SUMMARY und Self-Check PASSED, Suchschritte über die Schrittausgaben aus 04-30"
provides:
  - "9e7924f auf origin/main, alle sechs Workflows des SHA grün"
  - "Suchschritte über die Schrittausgaben am echten Runner: sandbox.yml amd64 und arm64, python.yml, je Positivkontrolle und hits=0"
  - "04-SECURITY.md mit threats_closed 102, threats_open 0, pending_push_gate leer (Nachtrag nach Weg A)"
  - "04-MEASUREMENTS.json Abschnitt abschluss_push"
affects: [05]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 über den realisierten Diff
# 9e7924f..e958353 ohne dieses SUMMARY (19997 Zeichen).
actuals:
  tokens: 5000
  tasks: 3
  commits: 2
plan_head_before: 9e7924ff67ded85f993a70193493d8376a8ee07a
plan_head_after: e958353

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Push-Tor mit Weg A: Bedrohungen, deren Gegenmaßnahme der Push selbst ist, schließt ein Nachtrag nach dem Push"
    - "Suchschritt am Runner nur über die zwei Ausgabezeilen von canary.sh belegt, Joblog als Datei, keine anderen Zeilen zitiert"

key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-36-SUMMARY.md
  modified:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-SECURITY.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
    - .planning/STATE.md
    - .planning/ROADMAP.md
    - .planning/REQUIREMENTS.md

key-decisions:
  - "Owner 25.12.2026, wörtlich \"Ok\" auf \"Soll ich Weg A nehmen?\": T-04-100 und T-04-101 zählen bis zum Push nicht in threats_open, ein Nachtrag schließt sie danach"
  - "Owner 25.12.2026, wörtlich \"Ok\": genau 9e7924ff67ded85f993a70193493d8376a8ee07a auf main pushen"
  - "pending_push_gate bleibt als leere Liste im Frontmatter stehen, damit die Herkunft der zwei Schließungen sichtbar bleibt"
requirements-completed: [LEAK-04, REL-01]
---

# Phase 4 Plan 36: Erneuter secure-phase-Durchgang und Push des Abschluss-SHA Summary

**Phase 4 ist mit threats_open 0 abgeschlossen und am echten Runner belegt: 9e7924f ist mit wörtlicher Freigabe gepusht, alle sechs Workflows des SHA sind grün, und der Suchschritt über die Schrittausgaben meldet in sandbox.yml (amd64 und arm64) und python.yml seine Positivkontrolle und 0 Treffer.**

## Performance

- **Dauer:** Task 1 und 2 durch die Hauptsitzung bis zum Push um 14:35:40Z; Beobachtung der Workflows 14:35Z bis 16:15Z; Auswertung und Dokumentation bis etwa 16:35Z.
- **Tasks:** 3 von 3
- **Geänderte Dateien:** 6 (04-SECURITY.md, 04-MEASUREMENTS.json, dieses SUMMARY; STATE.md, ROADMAP.md und REQUIREMENTS.md über gsd-tools)

## Task 1: Erneuter secure-phase-Durchgang (Checkpoint)

secure-phase-Durchgang durch die Hauptsitzung, Commit 9e7924f. Ergebnis: threats_open 0 und status verified; T-04-14 und T-04-77 CLOSED; T-04-100 und T-04-101 offen bis zum Push.

**Owner-Entscheid Weg A (wörtlich, 25.12.2026).** Frage: "Soll ich Weg A nehmen?" Antwort des Owners: "Ok".

## Task 2: Vorprüfung und Push-Freigabe (Checkpoint)

Vorprüfung auf 9e7924f, alle elf Prüfungen grün; Belege unter `C:\Users\Student\AppData\Local\Temp\claude\s\473230209320\scratchpad\pii0436pre\`, je `.log` und `.exit`.

- Vollsuite 4948 passed, 78 skipped, Exit 0.
- Commit-Liste 0a7c8e4..9e7924f: 46 Commits, alle street1983nk <k.cherif@outlook.de>, 0 Trailer.
- Nebenbefund: `ci/lib.sh` im Arbeitsbaum CRLF (i/lf w/crlf), committet LF, shellcheck am HEAD-Stand Exit 0.

**Freigabe (wörtlich, 25.12.2026).** Frage: "Darf ich genau den Commit `9e7924ff67ded85f993a70193493d8376a8ee07a` auf main von `street1983nk/nextcloud-pii-redaction` pushen?" Antwort des Owners: "Ok".

## Task 3: Push, Workflows des SHA, Suchschritte am Runner

### abschluss_push

- **Push:** 2026-12-25T14:35:40Z, `0a7c8e4..9e7924f`; danach `git rev-parse origin/main` = 9e7924ff67ded85f993a70193493d8376a8ee07a. Nach `git fetch` gegen 16:20Z von diesem Ausführer erneut selbst gemessen: gleich.
- **Workflows des SHA** (`gh run list --commit 9e7924ff67ded85f993a70193493d8376a8ee07a`), alle completed success, Versuch 1:

| Workflow | Lauf | Ergebnis | fertig |
| --- | --- | --- | --- |
| Python gates | 51800647183 | success | 14:42:22Z |
| Sandbox and network proof | 51800647153 | success | 16:14:26Z |
| Deploy through HaRP | 51800647141 | success | 16:15:09Z |
| Multi-arch image | 51800647101 | success | 14:36:59Z |
| Security scans | 51800647139 | success | 14:37:35Z |
| OpenSSF Scorecard | 51800647112 | success | 14:36:09Z |

  Dazu Dependabot Updates 51800807935 (event dynamic, kein Workflow des Repos), success. php.yml läuft nicht, der Diff ändert nichts unter `php/`.

- **Suchschritte über die Schrittausgaben** (Schritt "Scan the step logs for the canary", `bash ci/canary.sh --step-logs`; Joblog als Datei, eigene Suche, nur diese Zeilen zitiert):

| Workflow | Lauf / Job | Schritt | Positivkontrolle | Ergebnis |
| --- | --- | --- | --- | --- |
| sandbox.yml amd64 | 51800647153 / 160142817893 | 35, success | `positive control: the canary stands in all 2 controls` | `step logs: controls=2 files=4 hits=0` |
| sandbox.yml arm64 | 51800647153 / 160142818274 | 35, success | `positive control: the canary stands in all 2 controls` | `step logs: controls=2 files=4 hits=0` |
| python.yml | 51800647183 / 160142817875 | 17, success | `positive control: the canary stands in all 4 controls` | `step logs: controls=4 files=2 hits=0` |

- **Artefakte, keine Schrittausgaben:** 51800647153 trägt `sandbox-measurements-amd64` (24170 Bytes) und `sandbox-measurements-arm64` (24094 Bytes), beide aus `/home/runner/work/_temp/measurements/`, dazu zwei Build-Records `*.dockerbuild` (114004 und 112387 Bytes) der Docker-Build-Aktion. 51800647183 trägt `eval-baseline-report` (8067 Bytes, Pfad `/home/runner/work/_temp/04-BASELINE-ci.*`, 2 Dateien). Die Schrittausgaben liegen unter `/home/runner/work/_temp/step-logs`; kein Upload-Pfad nennt diesen Ordner oder einen Elternordner.
- **Beobachtung:** "Run the container tests" lief auf amd64 rund 94 min (14:39:58Z bis etwa 16:13Z), beim Lauf 51741747554 rund 72 min; arm64 diesmal 14:39:13Z bis 15:46:53Z. Die Job-Grenze von 150 min wurde nicht erreicht. Kein Befund, nur festgehalten.

Kennungen und Zahlen in `04-MEASUREMENTS.json`, Abschnitt `abschluss_push`.

### Nachtrag in 04-SECURITY.md

Nach der Regel von Weg A: T-04-100 und T-04-101 CLOSED mit Beleg, Frontmatter `threats_closed: 102`, `threats_open: 0`, `pending_push_gate: []`, Audit-Trail-Zeile; T-04-85, T-04-86 und Hinweis 5 um den Runner-Beleg ergänzt. Der Prüftext des zweiten Durchgangs bleibt sonst unverändert.

## Task Commits

| Task | Commit | Inhalt |
| --- | --- | --- |
| 1 | 9e7924f | docs(phase-04): update security threat verification, Weg A fuer das Push-Tor (Hauptsitzung) |
| 3 | 7515565 | docs(04-36): Abschnitt abschluss_push in 04-MEASUREMENTS.json |
| 3 | e958353 | docs(04-36): Nachtrag nach Weg A, T-04-100 und T-04-101 mit Beleg geschlossen |

Task 2 erzeugte keinen Repo-Stand. commits=2 gemessen über `git rev-list --count 9e7924f..HEAD` vor dem Dokumentations-Commit.

## Files Created/Modified

- `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json` (Abschnitt abschluss_push, 103 Zeilen, nur Anfügung)
- `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-SECURITY.md` (Nachtrag, Frontmatter, sieben Ersetzungen)
- `.planning/STATE.md` (advance-plan meldet last_plan, Fortschritt 116 von 134, Metrik, Entscheid, Sitzung; Status-Zeilen von Hand)
- `.planning/ROADMAP.md` (Phase 4 36/36, 04-36 abgehakt; Status bleibt In Progress bis zur Phasenverifikation)
- `.planning/REQUIREMENTS.md` (LEAK-04 und REL-01 Complete, alle Pläne der Phase mit SUMMARY)

## Decisions Made

- `pending_push_gate` als leere Liste statt gelöscht: Die Herkunft der zwei Schließungen bleibt im Frontmatter lesbar.
- Die Zeile `branch` im Frontmatter von 04-SECURITY.md nennt jetzt Prüfstand und gepushten SHA; der alte Wortlaut "nicht gepusht" wäre nach dem Push falsch.

## Deviations from Plan

1. **Push lief außerhalb dieses Ausführers:** Push und Freigabe hat die Hauptsitzung gefahren; dieser Ausführer hat origin/main selbst nachgemessen und nur beobachtet. Gleiche Form wie in 04-28.
2. **Kein Neustart, kein Dispatch:** Alle Läufe waren beim ersten Versuch grün.
3. **Zweig ist main, kein Phasenzweig:** wie seit 04-18 gefahren.

## Known Stubs

Keine. Keine Quelldatei geändert.

## Threat Flags

Keine neuen Flächen. Keine Quelldatei und kein Workflow geändert.

## Threat Model Coverage

| Threat | Disposition | Beleg |
| --- | --- | --- |
| T-04-100 (Push ohne Freigabe oder eines anderen SHA) | mitigate | Freigabe wörtlich für 9e7924ff67ded85f993a70193493d8376a8ee07a; origin/main = 9e7924f nach fetch selbst gesehen; 46 Commits mit Autorzeilen in der Vorprüfung |
| T-04-101 (Phasenabschluss mit offener Bedrohung) | mitigate | secure-phase 9e7924f vor dem Push, threats_open 0, status verified; Weg A wörtlich "Ok" |
| T-04-SC (Paketinstallation) | mitigate | kein neues Paket |

## Quality Gates

| Gate | Ergebnis |
| --- | --- |
| Vollsuite vorher (9e7924f, Hauptsitzung) | 4948 passed, 78 skipped, Exit 0 |
| Plan-Verify (test_workflows, test_holdout_seal) mit test_public_artifacts und test_public_texts, nach 7515565 | 190 passed, Exit 0 |
| Text-Tor über den Diff 9e7924f..e958353 (U+2013, U+2014, Emojis) | 0 Treffer, Positivkontrolle angeschlagen |
| JSON-Prüfung 04-MEASUREMENTS.json | lädt, abschluss_push letzter Abschnitt, grep -c = 1 |

## Verification gegen den Plan

- secure-phase mit threats_open 0: ja (9e7924f).
- Freigabe für genau einen SHA: ja (9e7924f, 25.12.2026, wörtlich "Ok").
- Workflows grün: ja, 6 von 6, Versuch 1.
- Suchschritte am Runner mit Positivkontrolle und 0 Treffern: ja, amd64, arm64 und python.yml.
- Abschnitt abschluss_push: ja (grep -c = 1).
- Erfolgskriterium: Phase 4 ist entsperrt, kein offener Threat, Abschluss-SHA mit Owner-Freigabe gepusht, alle Workflows grün: erfüllt.

## Offen

- Die Commits 7515565, e958353 und der Dokumentations-Commit dieses Plans sind lokal und gehen mit dem nächsten freigegebenen Push hinaus.
- Phasenverifikation von Phase 4 (ROADMAP-Status bleibt In Progress, bis sie läuft).

## Self-Check: PASSED

- 04-36-SUMMARY.md, 04-SECURITY.md (threats_closed 102, pending_push_gate leer), 04-MEASUREMENTS.json (abschluss_push 1 Treffer) vorhanden
- Commits 7515565 und e958353 in HEAD
