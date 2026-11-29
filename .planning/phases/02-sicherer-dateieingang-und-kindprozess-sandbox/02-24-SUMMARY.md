---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 24
subsystem: ci
tags: [safe-01, safe-02, safe-03, safe-04, job-05, res-02, d-02-13, d-02-14, rlimit-as, soffice, a1]
requires: [02-16, 02-20, 02-21, 02-22, 02-23]
provides: [02-MEASUREMENTS.json für 201b483, soffice RLIMIT_AS 2304 MiB aus Messung, A1 belegt]
affects: [02-25]
tech-stack:
  added: []
  patterns: [Grenzwert aus echtem Behördenkorpus statt synthetischer Datei, Vorprüfung vor der Speichergrenze, Positivkontrolle neben jedem Negativbefund]
key-files:
  created: []
  modified:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
    - backend/src/pii_redaction_backend/sandbox/profiles.py (Quick 261128-st4)
    - backend/tests/test_jail_profiles.py (Quick 261128-st4)
decisions:
  - "soffice RLIMIT_AS = 2304 MiB: 1,5 x VmPeak der BuFI-ODT (arm64), aufgerundet auf 256 MiB; die Pixelbombe 1800107 zählt nicht, weil imagecheck sie vor soffice ablehnt (Owner 28.11.2026)"
  - "A1 hält: frpc bleibt 0711, kein Rückfall nach D-02-14"
  - "Prüfkriterium 'bridge test absent' zählt die ausgegebene Notice (##[notice]), nicht die mitgeloggte Skriptzeile"
metrics:
  completed: 2026-11-29
  tasks: "3/3"
---

# Phase 2 Plan 24: Phasenbeweise in CI, Messwerte und Speichergrenze für LibreOffice Summary

Alle fünf Workflows sind für den freigegebenen SHA 201b483 grün; A1 hält auf beiden Architekturen, alle Positivkontrollen lösen aus, der LibreOffice-Deckel 2304 MiB ist aus dem echten Behördenkorpus gemessen und gesetzt. Die Image-Größe der Teststufe ist mit Quick 261129-j0a nachgetragen.

## Freigaben und Läufe

Der Phasenstand wurde in mehreren Owner-Freigaben je SHA gepusht (zuletzt 29.11.2026, "Ja", 225cc43..201b483). Läufe für 201b483d26c7923cb5ffab7b2cdae8560a4a98c2:

| Workflow | Lauf | Ergebnis |
|---|---|---|
| Python gates | 46253756884 | success |
| PHP gates | 46253756844 | success |
| Security scans | 46253756799 | success |
| Sandbox and network proof | https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/46253756805 | success (amd64 41 passed; arm64 40 passed, 1 skipped: Risikonachweis nur amd64, Quick 261129-7ze) |
| Deploy through HaRP | 46253756845 | success (alle Beine, refusals.sh und Playwright) |

Fehler unterwegs wurden in Quick-Tasks behoben (omr, qaa, st4, v47, 74c, 82f, 7ze, aq1, daj, do6, fh2; je SUMMARY unter .planning/quick/).

## Task 3: RLIMIT_AS soffice

`PROFILES["soffice"].address_space = 2304 * MIB` (2.415.919.104 Byte), Kommentar mit VmPeak-Werten, test_jail_profiles 34 passed (Quick 261128-st4). Nachmessung 201b483: höchster VmPeak BuFI-ODT 1.425.428 kB (amd64) und 1.432.600 kB (arm64); 1,5 x 1.432.600 kB = 2.148.900 kB, unter dem Deckel 2.359.296 kB. Die Abweichung zum Entscheidwert 1.432.624 kB (Lauf 46167327129) beträgt 24 kB. Negativtest soffice_cap_probe: mit 256 MiB endet sh-1.docx als render_failed (exit 134, VmPeak 246.052 bzw. 250.752 kB, 0 Zombies, keine Reste); Kontrolle mit 2304 MiB endet review/pdf.

## Messwerte (02-MEASUREMENTS.json, Werte unverändert aus den Artefakten)

| Wert | amd64 | arm64 |
|---|---|---|
| Landlock | active, ABI 8 | active, ABI 8 |
| seccomp | active | active |
| sandbox_jail | ok | ok |
| A1 a1_frpc_environ | denied | denied |
| dumpable_server_environ | denied | denied |
| JAIL-READ, 6 Profile | alle denied, keine Canary | gleich |
| socket_connect, 6 Profile | refused EACCES | gleich |
| positive_control (LibreOffice-Netz) | triggered, 3 Verbindungen | triggered, 3 |
| offline_positive_control | 2 net_events | 2 net_events |
| offline_stack jailed / raise / unjailed | 0 net_events; 12.970 / 13.120 / 10.232 ms | 0 net_events; 13.374 / 13.436 / 13.137 ms |
| lo_network a bis d | 0 Verbindungen, 0 Zombies (d: Kontrollschicht 3) | gleich |
| Bridge-Schritt | test_lo_network 1 passed, 0 Pakete auf docker0 | gleich |
| soffice VmPeak / VmHWM kB, harmlose DOCX | 368.924 / 220.680 | 373.608 / 223.548 |
| soffice VmPeak / VmHWM kB, 300 Seiten | 368.920 / 221.368 | 373.604 / 223.096 |
| 1913500_pdf.odt (126 S., review) | 782.072 / 609.080, 19,1 s | 787.576 / 616.012, 28,7 s |
| BMBF_BuFI-2024_Hauptband_pdf.odt (451 S., too_many_pages nach soffice) | 1.425.428 / 1.248.556, 61,0 s | 1.432.600 / 1.257.124, 84,7 s |
| sh-1 bis sh-7.docx (5 bis 17 S., review) | 368.920 bis 368.928 / 220.716 bis 221.468 | 373.604 bis 373.608 / 222.880 bis 223.528 |
| corpus_jail | 47/47, 34 abgelehnt, 0 falsch | gleich |
| JAIL-ZOMBIES | n=0 überall | n=0 überall |
| Image-Größe Teststufe (Lauf 46283565640, 7bcf78d) | 3.939.143.118 Byte (3756 MiB) | 3.640.511.980 Byte (3471 MiB) |

SOFFICE-CORPUS-REFUSAL (beide Architekturen gleich): BuFI- und 1913500-DOCX check=zip too_large limit=member; 1800107 DOCX und ODT check=image too_large limit=package. Keine Positivkontrolle steht auf not_triggered.

## Abweichungen

1. Task 3 lief vorab in Quick 261128-st4 nach Owner-Entscheid 28.11.2026 (Pixelbombe vor soffice abgelehnt, deshalb nicht im Höchstwert).
2. `grep -c "bridge test absent"` liefert 2: beide Treffer sind die mitgeloggte Skriptzeile `echo "::notice::..."`; die ausgegebene Notice `##[notice]bridge test absent` kommt 0-mal vor, der Schritt führte test_lo_network.py aus. Kriterium erfüllt, Wortlaut im Plan unscharf.
3. Die Image-Größe der Teststufe stand nicht im Log (nur Manifest-Größen 2455 und 3722 Byte). Nachgeholt mit Quick 261129-j0a: Lauf 46283565640 für 7bcf78d meldet IMAGE-SIZE amd64 3.939.143.118 Byte und arm64 3.640.511.980 Byte.
4. SUMMARY vom Orchestrator geschrieben (Werkzeugsperre des Ausführers).

## Commits

- 4e301eb docs(02-24): measurements of run 46253756805 for 201b483
- Task 3: Commits von Quick 261128-st4
