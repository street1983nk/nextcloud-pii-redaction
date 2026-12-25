---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 28
subsystem: testing
status: complete
tags: [holdout, push-tor, release-gate, gold-form-2, pin, register]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Neuer Pin f0e9f00b mit Gold der Form 2 (04-26), Neuauswertung von Lauf 2 und Register 14 Zeilen (04-27)"
provides:
  - "f977376 auf origin/main, alle sechs Workflows des SHA gruen"
  - "Release holdout-seal-2 (Vorabversion, Tag auf f977376) mit holdout.sealed, anonym gemessen gleich dem Pin"
  - "Gate-Lauf 51753899970 am echten Runner: Hash vor dem Oeffnen, Positivkontrolle 2235/2235, Basislinie k=n, Obergrenze k=0"
  - "Register 15 Zeilen, Zeile 15 byte-gleich aus dem Artefakt"
  - "04-MEASUREMENTS.json Abschnitt drittes_push_tor"
affects: [04-21]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 ueber den realisierten Diff
# f977376..691d27f ohne dieses SUMMARY (9201 Zeichen).
actuals:
  tokens: 2300
  tasks: 3
  commits: 2
plan_head_before: f9773764006b384d2d7aa0a8d9b4d7303187ce87
plan_head_after: 691d27f

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Push-Tor lesend belegt: Push, Ablage und Dispatch durch die Hauptsitzung, jede Zahl vom Ausfuehrer selbst nachgemessen"
    - "Registerzeile byte-gleich aus dem Artefakt, Wachstum ueber den Hash der alten Zeilen belegt"

key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-28-SUMMARY.md
  modified:
    - .planning/holdout-openings.jsonl
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json

key-decisions:
  - "Owner 25.12.2026, woertlich \"Ja\": genau f977376 pushen und das neue Siegel als holdout-seal-2 ablegen"
  - "Reihenfolge Push vor Asset: kein Push-Workflow holt das Archiv, nur gate.yml und annotate.yml per Dispatch; der Tag sitzt so wie bei holdout-seal-1 auf dem Commit mit dem Pin"
  - "report_sha256 bleibt in Zeile 15 leer wie in allen Zeilen: die Zeile entsteht vor dem Bericht; der Bericht-sha256 steht stattdessen in der Messdatei"
---

# Phase 4 Plan 28: Drittes Push-Tor, holdout-seal-2 und erster Gate-Lauf gegen den neuen Pin Summary

**Der neue Pin f0e9f00b ist am echten Runner belegt: f977376 ist gepusht, alle sechs Workflows sind grün, holdout-seal-2 trägt den Pin, und Gate-Lauf 51753899970 hat das Archiv vor dem Öffnen gewogen. Die Positivkontrolle des Golds der Form 2 bestand mit 2235 von 2235, die Basislinie leckt 24756 von 24756 Zeichen, die Obergrenze 0 von 24756.**

## Performance

- **Dauer:** Prüfungen von Task 1 ab etwa 06:15Z, Checkpoint gegen 06:35Z; Push, Ablage und Gate-Lauf durch die Hauptsitzung bis 08:21Z; Auswertung und Dokumentation 08:20Z bis 08:40Z.
- **Tasks:** 3 von 3
- **Geänderte Dateien:** 3 (Register, Messdatei, dieses SUMMARY)

## Task 1: Push-Freigabe (Checkpoint)

Vor der Freigabe in einem eigenen Worktree auf f977376 geprüft, alle Protokolle als Datei mit echtem Exit-Code:

- Vollsuite ohne Containermarker, PII_TESTSET_DIR auf leerem Ordner: 4860 passed, 84 skipped, 296 deselected, Exit 0 (384 s).
- ruff check Exit 0, ruff format --check Exit 0, ruff über scripts und ci Exit 0/0, pyright latest basic 0 Fehler Exit 0, vulture Exit 0.
- Geheimnis- und Text-Tor mit test_holdout_seal und test_workflows: 148 passed, Exit 0.
- Commit-Liste 271bb90..f977376: 13 Commits, Autor und Committer jeweils street1983nk <k.cherif@outlook.de>, keine Trailer, kein closes.
- Register 14 Zeilen; Dateinamen des Diffs gegen .env, *.pem, *.holdoutkey, *.sealed, holdout-plain, *gold*.jsonl: 0 Treffer, Positivkontrolle 6 von 6.
- Keine laufenden Workflows auf main.
- Lokales Archiv: 15308828 Bytes, sha256 f0e9f00b80f3215853c78124c88bc05402c552ac219968d83cede3a51a546ab8 gleich ci/eval/holdout.sha256.
- Befund zur Reihenfolge: Kein Push-Workflow holt das Archiv; nur gate.yml und annotate.yml tun das, beide nur per workflow_dispatch. Ein Release-Tag holdout-seal-2 startet keinen Workflow. Empfohlen und gefahren: erst Push, dann Asset, dann Dispatch.

**Freigabe (wörtlich, 25.12.2026).** Frage: "Darf ich genau den Commit f977376 auf den PII-Hauptzweig pushen und das neue Siegel als Release holdout-seal-2 auf GitHub ablegen?" Antwort des Owners: "Ja". Die Hauptsitzung hat die Freigabe eingeholt und weitergegeben.

## Task 2: Push, Asset, Workflows, Dispatch

Ausgeführt von der Hauptsitzung; von diesem Ausführer lesend nachgemessen:

- Push `f9773764006b384d2d7aa0a8d9b4d7303187ce87:refs/heads/main`, origin/main 271bb90..f977376 (nach git fetch selbst gesehen).
- Workflows des SHA (gh run list --commit), alle completed success: Python gates 51741747545, Sandbox and network proof 51741747554, Deploy through HaRP 51741747542, Multi-arch image 51741747740, Security scans 51741747553, OpenSSF Scorecard 51741747677. php.yml läuft nicht, der Diff ändert nichts unter php/.
- Release holdout-seal-2: Vorabversion, Tag auf f977376, Asset holdout.sealed 15308828 Bytes, veröffentlicht 08:16:52Z nach dem Ende aller Workflows.
- Anonymer Download, selbst gemessen: HTTP 200, 15308828 Bytes, sha256 f0e9f00b80f3215853c78124c88bc05402c552ac219968d83cede3a51a546ab8 gleich ci/eval/holdout.sha256. Die geladene Datei wurde danach gelöscht.
- holdout-seal-1 unverändert: Tag a13607f, 14745628 Bytes.
- Dispatch von gate.yml, Lauf 51753899970, archive_url auf holdout-seal-2, reason "Plan 04-28: erster Gate-Lauf gegen den neuen Pin und das Gold der Form 2".

## Task 3: Gate-Lauf, Auswertung, Registerzeile

Die Pflichtfreigabe der Umgebung release-gate erteilte der Owner (Antwort an die Hauptsitzung, wörtlich: "Done"). Lauf 51753899970: completed success, alle Schritte success.

- **Hash zuerst:** Schritt 5 meldet `ci/eval/out/gate/fetched.sealed: OK` um 08:21:11.1186Z, Schritt 6 beginnt um 08:21:11.1253Z. In Schritt 6 steht zuerst `GATE-ARCHIVE bytes=15308828 sha256=f0e9f00b... pinned=ok`, dann `GATE-REGISTER grown=1 lines=15`, erst danach die Messung.
- **Positivkontrolle des Golds der Form 2:** found=2235 wanted=2235, missing=0, 120 Dokumente.
- **Basislinie E1 als Anzahl:** Leckrate k=24756 n=24756 Zeichen, Dokumentanteil k=120 n=120.
- **Obergrenze E1 als Anzahl:** Leckrate k=0 n=24756, Dokumentanteil k=0 n=120, recall_exact k=2235 n=2235.
- **Prüfungen im Bericht:** positive_control, baseline_corpus_level, ceiling_corpus_level, thin_cells_carry_no_percentage, e2_every_document_leaks, levels_stay_apart, only_aggregates, text_gate alle ok.
- **Artefakt** gate-report (lesend per gh run download): gate-report.json sha256 85bfdc9b..., opening-line.jsonl sha256 89e7321b...; Feld commit = f977376, holdout_archive_sealed = neuer Pin.
- **Protokollprüfung** (398 Zeilen in Datei, eigenes Muster): 0 der 120 Holdout-Dokumentkennungen aus holdout_split.json (Positivkontrolle gegen die Split-Datei 120 von 120); 0 Zeilen auf aesgcm, nonce, plaintext, holdout-plain, gold.jsonl, gold.vN, -----BEGIN (Positivkontrolle 4 von 4); 0 IBAN-förmige Folgen (Positivkontrolle 1 von 1). Die einzigen 64-Hex-Folgen sind Pin, Artefakt-Digest und uv-Cache-Schlüssel. Der Schlüssel erscheint nur als `PII_HOLDOUT_KEY: ***`, vom Runner maskiert. Im Artefakt stehen keine Dokumentkennungen.
- **Registerzeile 15:** byte-gleich aus opening-line.jsonl angehängt (cmp ohne Unterschied); run_url = Lauf 51753899970, archive_sha256 = f0e9f00b...; Zeilen 1 bis 14 byte-gleich zu f977376, 0 entfernte Zeilen. Registertests grün (186 passed); die Mutationsprobe mit gepflanzter Zeile ohne archive_sha256 wird rot (2 failed), danach Datei zurückgesetzt.

## Task Commits

| Task | Commit | Inhalt |
| --- | --- | --- |
| 3 | 149bd7c | chore(04-28): Registerzeile 15 des Gate-Laufs 51753899970 aus dem Artefakt |
| 2 und 3 | 691d27f | docs(04-28): Abschnitt drittes_push_tor in 04-MEASUREMENTS.json |

Task 1 erzeugte keinen Repo-Stand. commits=2 gemessen über `git rev-list --count f977376..HEAD` vor dem Dokumentations-Commit.

## Files Created/Modified

- `.planning/holdout-openings.jsonl` (Zeile 15, nur Anfügung)
- `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json` (Abschnitt drittes_push_tor, 84 Zeilen, nur Anfügung)

## Decisions Made

- Push vor Asset, Begründung in Task 1: Kein Push-Workflow hängt am Asset, und der Tag gehört auf den Commit, der den Pin trägt.
- report_sha256 bleibt in der Registerzeile leer, so wie es das Werkzeug schreibt; der Bericht-sha256 steht in der Messdatei. Die Zeile wird nicht von Hand verändert.

## Deviations from Plan

1. **Task 2 lief außerhalb dieses Ausführers:** Push, Ablage und Dispatch hat die Hauptsitzung nach der Owner-Freigabe gefahren; dieser Ausführer hat jede Angabe lesend nachgemessen (Workflows, Release, anonymer Download, Lauf). Gleiche Form wie in 04-18 und 04-23.
2. **Zeitstempel des Releases (Berichtigung der Hauptsitzung):** holdout-seal-2 trägt createdAt 06:20:54Z und publishedAt 08:16:52Z. createdAt ist bei GitHub die Commit-Zeit des Tag-Ziels (f977376, committet 2026-12-25 07:20:54 +0100 = 06:20:54Z), nicht der Zeitpunkt der Anlage. Angelegt und veröffentlicht wurde das Release in einem Schritt um 08:16:52Z, nach dem Ende aller Workflows des SHA. Keine Abweichung.
3. **Zweig ist main, kein Phasenzweig:** wie seit 04-18 gefahren.

## Known Stubs

Keine. Keine Quelldatei geändert.

## Threat Model Coverage

| Threat | Disposition | Beleg |
| --- | --- | --- |
| T-04-77 (Push ohne Freigabe oder eines anderen SHA) | mitigate | Freigabe wörtlich für f977376; origin/main = f977376 nach fetch selbst gesehen; Commit-Liste mit Autorzeilen vorher gezeigt |
| T-04-78 (falsches Archiv am Asset) | mitigate | anonymer Download gegen den Pin gemessen; gate.yml wog mit sha256sum -c vor dem Öffnen, GATE-ARCHIVE pinned=ok |
| T-04-79 (Schlüssel oder Holdout-Inhalt im Protokoll) | mitigate | Protokoll in Datei mit eigenem Muster und anschlagenden Positivkontrollen geprüft, 0 Treffer; Schlüssel nur maskiert |

## Quality Gates

| Gate | Ergebnis |
| --- | --- |
| Vollsuite vorher (f977376) | 4860 passed, 84 skipped, Exit 0 |
| Vollsuite nachher (691d27f) | 4860 passed, 84 skipped, Exit 0 (271 s) |
| Plan-Verify (test_holdout_seal, test_workflows) und Registertests | 186 passed, Exit 0 (mit test_public_artifacts, test_public_texts, test_remerge) |
| ruff check / ruff format --check | Exit 0 / Exit 0 |
| pyright (latest, basic) | 0 Fehler, Exit 0 |
| vulture | Exit 0 |

## Verification gegen den Plan

- Freigabe mit SHA: ja (f977376, 25.12.2026, wörtlich "Ja").
- Workflows grün: ja, 6 von 6.
- Asset gegen den Pin gemessen: ja, 15308828 Bytes, f0e9f00b....
- Gate-Lauf mit Hash zuerst, Positivkontrolle und Kennzahlen: ja (51753899970).
- Register 15 Zeilen: ja. Abschnitt drittes_push_tor: ja (grep -c = 1).
- Erfolgskriterium: Der neue Pin und das korrigierte Gold sind am echten Runner belegt, bevor 04-21 die Phase abschließt: erfüllt.

## Offen

- **Nachtrag Hauptsitzung 25.12.2026 (zu T-04-77 aus 04-SECURITY.md):** Der zweite Push dieses Plans (149bd7c, 691d27f, 73a24e4 und die Berichtigung 0a7c8e4; origin/main f977376..0a7c8e4, 08:39 UTC) war vom Owner freigegeben. Frage der Hauptsitzung, wörtlich: "Darf ich die 4 PII-Commits (149bd7c bis 0a7c8e4) auf den Hauptzweig auf GitHub pushen?" Antwort des Owners, wörtlich: "Ja". Vor dem Push geprüft: kein Workflow aktiv, nur Vorspulen.
- Push der Commits 149bd7c, 691d27f und des Dokumentations-Commits: erledigt am 25.12.2026 mit Owner-Freigabe (siehe Nachtrag oben).
- 04-21 schließt die Phase ab.

## Self-Check: PASSED

- 04-28-SUMMARY.md, holdout-openings.jsonl (15 Zeilen), 04-MEASUREMENTS.json (drittes_push_tor 1 Treffer) vorhanden
- Commits 149bd7c und 691d27f in HEAD
