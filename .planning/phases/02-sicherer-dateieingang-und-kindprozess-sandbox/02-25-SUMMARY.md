---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 25
status: complete
status_detail: "Complete. Task 1 und 2 am 11.12.2026 erledigt (17 ARs einzeln entschieden), Task 3 durch die Abnahme in Plan 02-39 am 15.12.2026 abgelöst"
subsystem: planning, ui-acceptance
tags: [accepted-risks, ui-acceptance, JOB-05, SAFE-01, D-02-05, D-02-11, D-02-14]
requires: [02-24]
provides:
  [
    02-ACCEPTED-RISKS.md mit 17 einzeln vom Owner entschiedenen Restrisiken,
    Lückenliste der Runde (darunter L-02-18),
    gemeinsame UI-Abnahme der Phase (über Plan 02-39),
  ]
affects:
  [.planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-ACCEPTED-RISKS.md]
tech-stack:
  added: []
  patterns: [ARs einzeln zum Owner, UI-Abnahme gemeinsam per Playwright auf dem CI-Artefakt]
key-files:
  created: []
  modified:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-ACCEPTED-RISKS.md
---

# Plan 02-25: AR-Vorlagen einzeln zum Owner, gemeinsame UI-Abnahme

## Was gebaut wurde

- **Task 1 und Task 2 (erledigt 11.12.2026):** Die Restrisiken der Phase wurden nach bestehender AR-Praxis einzeln vorgelegt; alle 17 Accepted Risks sind vom Owner entschieden und in 02-ACCEPTED-RISKS.md verbucht (Commits 8744416, bb4d5eb, 4c0116d, 2ac7d18). Dabei entstand die Lückenliste der Runde, darunter L-02-18 (fehlende Playwright-Bilder, Commit 5ac803b), aus der die Pläne 02-26 bis 02-40 hervorgingen.
- **Task 3 (abgelöst):** Die gemeinsame UI-Abnahme war an die vollständigen Bilder gebunden und wurde planmäßig von Plan 02-39 übernommen. Sie fand am 15.12.2026 auf dem Artefakt des grünen deploy-harp-Laufs 49537749693 statt; der Abnahmevermerk steht im 02-39-SUMMARY. Keine Mängel.

## Verifikation

- 02-ACCEPTED-RISKS.md hält jeden Entscheid mit Datum und Wortlaut fest; spätere Pläne (02-28, 02-41) haben einzelne ARs mit Messungen nachgezogen und geschlossen.
- Abnahme: siehe Abnahmevermerk in 02-39-SUMMARY.md (Lauf-Nummer, Zählung, Stichproben).

## Known Stubs

Keine.

## Threat Flags

Keine: reiner Planungs- und Abnahmeplan, keine Produktänderung.
