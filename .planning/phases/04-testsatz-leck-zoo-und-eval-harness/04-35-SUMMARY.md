---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 35
subsystem: planning
status: complete
tags: [buchfuehrung, FP-4, state, roadmap, windows, T-04-99]
requires:
  - 04-30
  - 04-33
  - 04-34
provides:
  - STATE.md mit Stand 35 von 36, drei erledigte Blocker als GELÖST mit Beleg
  - ROADMAP.md ohne Doppeleintrag, 04-11 und 04-13 auf dem gelieferten Stand, Überschrift v1.0
  - 04-13-SUMMARY und 04-15-SUMMARY mit status complete
  - WINDOWS.md mit open_count 1 (Eintrag 4, FP-3)
affects:
  - 04-36 (Vorprüfung: SUMMARY je Plan 04-29 bis 04-35, Arbeitsbaum sauber)
  - Phasen 5 bis 8 (lesen STATE.md und ROADMAP.md als Ausgangslage)
tech-stack:
  added: []
  patterns:
    - "Ledger nur über gsd-tools windows fixed/waive, nie von Hand"
key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-35-SUMMARY.md
  modified:
    - .planning/STATE.md
    - .planning/ROADMAP.md
    - .planning/WINDOWS.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-13-SUMMARY.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-15-SUMMARY.md
key-decisions:
  - "Meilenstein über eine Überschrift '## v1.0 Erstes Release (Phasen 1 bis 15)' vor '## Phases' in ROADMAP.md, das Frontmatter von STATE.md nicht von Hand geändert"
  - "Der alte Status-Absatz in STATE.md bleibt als 'VERLAUF (überholt, nur zur Nachverfolgung)' stehen, der neue Stand steht davor"
requirements-completed: [LEAK-04, REL-01]
metrics:
  duration: "rund 10 min"
  completed: 2026-12-25
actuals:
  tokens: 8752
  tasks: 2
  commits: 2
plan_head_before: e97aa1c4a3ef36146ef476d9c11f5ad99942e77a
plan_head_after: 09e0fdfed632199116430ccbf67772f5ead184a0
---

# Phase 4 Plan 35: Buchführung FP-4 Summary

STATE.md, ROADMAP.md und WINDOWS.md beschreiben Phase 4 jetzt so, wie sie auf der Platte liegt: 35 von 36 Plänen mit SUMMARY, offen nur 04-36; die Blocker zu 04-13, 04-15 und D-04-05 stehen als GELÖST mit Beleg; ROADMAP.md führt jeden Plan genau einmal und trägt eine Meilenstein-Überschrift v1.0, die `roadmap.analyze` erkennt; das Ledger hat noch genau einen offenen Eintrag (FP-3).

## Task 1: STATE.md, ROADMAP.md und Meilenstein (7c797b0)

Vorher mit den Werkzeugen gemessen: `roadmap.analyze` meldete `"milestones": []`, `progress_scope: unscoped`, `progress_percent: null`; `state.update-progress` lehnte ab mit "STATE.md names milestone v1.0, but ROADMAP.md has no milestone headings at all". Nach der Überschrift `## v1.0 Erstes Release (Phasen 1 bis 15)` (Grammatik aus `listMilestoneHeadings`: Überschrift h1 bis h3, die mit der Version beginnt): `milestones` mit v1.0, `progress_scope: complete`, `progress_percent: 84`; die Phasendaten sonst unverändert (diff der beiden Ausgaben).

STATE.md (sechs Anker, je genau einmal ersetzt, Skript bricht sonst ab):

- Plan: "35 of 36 ... offen nur 04-36"; "04-15 trägt status blocked" gestrichen.
- Status: neuer Stand vorn, der alte Absatz ab "VERLAUF (überholt, nur zur Nachverfolgung)".
- Blocker 04-13 Task 1, 04-15 angehalten und D-04-05 je mit "GELÖST", Datum und Beleg vorangestellt (Acrobat-Bruchstück, Lauf 51358712064, 9390f21, 04-34), der ursprüngliche Wortlaut bleibt dahinter.
- Entscheidung "Holdout-Klartext getrennt in holdout-plain/": um den Stand nach 04-33 ergänzt.

ROADMAP.md: Zeile `- [x] 04-11-PLAN.md` ohne Beschreibung entfernt; 04-11 von `[~]` "2 von 9 Klassen" auf `[x]` "9 von 11 Klassen; Z03 nach qpdf umgehängt; Z07 offen mit AR-04-08 und FP-2"; 04-13 ohne "Task 1 und 2 warten auf Acrobat"; 04-21 war schon abgehakt; jeder Plan 04-01 bis 04-36 genau einmal (Schleife über alle 36 Nummern).

Akzeptanz:

| Prüfung | Ergebnis |
|---------|----------|
| `grep -c '^- \[x\] 04-11-PLAN.md$'` | 0 |
| `grep -c '^- \[[ x~]\] 04-11-PLAN.md$'` | 0 |
| `grep -c "v1.0" ROADMAP.md` | 2 (die Überschrift und die Planzeile von 04-35, die schon vor diesem Plan stand; der Zähler allein belegt also nichts, der Beleg ist `roadmap.analyze`) |
| `grep -c "Task 1 und 2 warten auf Acrobat"` | 0 |
| Gedankenstriche in STATE.md und ROADMAP.md | 0 (Positivkontrolle der Suche an einer Probezeile: 1) |
| SUMMARY-Dateien der Phase auf der Platte | 35 nach diesem Plan (34 vor dem SUMMARY) |
| Zähler Plans und Progress nach `roadmap.update-plan-progress` | 35/36, siehe unten |

## Task 2: Frontmatter und Ledger (09e0fdf)

- 04-13-SUMMARY.md und 04-15-SUMMARY.md: nur `status` im Frontmatter auf `complete`, je ein Absatz "Status nachgezogen (04-35, 25.12.2026)" am Ende unter dem letzten Nachtrag (04-13: Lauf S1 51358712064, Nachträge 22. und 23.12.2026; 04-15: Handrunde 22.12.2026, Z19 und Z20 im Acrobat-Bruchstück).
- Nebenwirkung, gemessen: `roadmap.analyze` zählte für Phase 4 vorher 33 SUMMARYs, obwohl 34 auf der Platte lagen; das Werkzeug wertet `status: blocked` als fehlendes SUMMARY (`state.advance-plan` nannte 04-15 ausdrücklich als offen). Nach dem Nachziehen 34, gleich der Platte.
- WINDOWS.md nur über `gsd-tools windows`, sieben Aufrufe, je Exit 0:

| Eintrag | Befehl | Beleg |
|---------|--------|-------|
| 1 | `windows waive 1 "AR-04-01, Owner 25.12.2026, Ersatzprüfung gilt bis zum Kanarienscan vor Phase 12"` | AR-04-01, Owner-Entscheid 04-GATE.md Abschnitt 7 |
| 2 | `windows fixed 2` | Lauf S1 Sandbox and network proof 51358712064 (Containerfall mit Tesseract) |
| 3 | `windows fixed 3` | Z05 `pdf_signature` und P2 `pdf_incremental` in `ci/zoo/manifest.acrobat.json` und `ci/zoo/files/` |
| 4 | bleibt offen | FP-3 (zwölfte Zelle `ci/fr/pdf_scan`) noch nicht gebaut |
| 5 | `windows fixed 5` | Z19 `pdf_acrobat_sanitize` eingefroren |
| 6 | `windows fixed 6` | Z20 `pdf_acrobat_incremental` eingefroren, `ci/eval/e2_scan.py` liegt vor |
| 7 | `windows fixed 7` | PDF-Leser über `pdf_text` in `ci/annotate/holdout_run.py` und `ask_models.py` seit 04-20 |
| 8 | `windows fixed 8` | Schritt "Baseline report of the eval harness" lief in Python gates 51741747545 |

`windows fixed` nimmt nur die Kennung, der Beleg steht deshalb hier und nicht im Ledger. Kopf danach: `open_count: 1`, `waived_count: 1`, `fixed_count: 6`, `total_count: 8`.

## Deviations from Plan

**1. Zähler vor dem SUMMARY**
- Der Plan verlangt den Zähler in Task 1 gleich der Platte. Er wird von `roadmap.update-plan-progress` geschrieben und zählt `status: blocked` nicht mit; gleich der Platte war er erst nach Task 2 (34) und ist es nach diesem SUMMARY mit 35/36. Deshalb ist der Zähler nicht in Task 1 von Hand gesetzt, sondern beim Abschluss über das Werkzeug.

**2. "v1.0" stand schon vor diesem Plan einmal in ROADMAP.md**
- Die Planzeile von 04-35 nennt "Meilenstein v1.0"; der Akzeptanzwert HEAD=0 traf also nicht mehr zu. Belegt ist die Überschrift deshalb über `roadmap.analyze` (milestones vorher leer, nachher v1.0) und `state.update-progress`.

**3. Folge der Meilenstein-Überschrift im Frontmatter von STATE.md**
- Nicht von Hand, sondern durch die Werkzeuge beim Abschluss (`state.update-progress`, `state.record-session`): `milestone_name` steht jetzt auf "Erstes Release (Phasen 1 bis 15)" statt "milestone", `progress.percent: 20` ist neu, und die Fortschrittszeile zeigt 20 % statt 96 %. Die 20 % sind der Anteil fertiger Phasen (3 von 15), die 96 % waren ein alter, nicht mehr berechneter Wert; die Ausgabe von `state.update-progress` selbst meldete `percent: 7` bei 115 von 134 Plänen, eine Unstimmigkeit des Werkzeugs, hier nur festgehalten. `Plan:` steht nach `state.advance-plan` auf 36 of 36 (Zeiger auf den nächsten Plan).

**Total deviations:** 3, zwei in der Messung, eine Nebenwirkung der Werkzeuge; keine im Ergebnis.

## Known Stubs

Keine.

## Threat Flags

Keine; nur Planungsdateien, kein Code. T-04-99 gemindert: jede FP-4-Zeile nach Inhalt berichtigt, Zähler über das Werkzeug gegen die Platte, Ledger nur über die Werkzeuge, Blocker als GELÖST statt gelöscht. T-04-SC: kein Paket.

## Self-Check: PASSED

- 04-13 und 04-15 je `status: complete` (1 Treffer), WINDOWS.md `open_count: 1` und `fixed_count: 6` (je 1 Treffer)
- Commits 7c797b0 und 09e0fdf: Vorfahren von HEAD
- Geändert nur Dateien unter `.planning/`
