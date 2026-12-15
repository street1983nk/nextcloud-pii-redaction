---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 41
status: complete
status_detail: "Alle sechs must_haves in der Fassung nach den Korrekturblöcken vom 15.12. belegt, Lauf 49505624309 auf 49a727f grün auf amd64 und arm64; oom_score_adj-Zeile in AR-02-12 geschlossen"
subsystem: sandbox-jail, ci-measurement, test-infrastructure
tags: [gap-closure, L-02-12, AR-02-12, T-02-05, T-02-59, T-02-61, T-02-62, T-02-63, T-02-26, oom_score_adj, oom, memory-flood]
requires: [02-28]
provides:
  [
    oom_score_adj 1000 für jedes Jail-Kind mit Rücklesen und fail closed,
    Opfertabelle des Kernels als Tor im Workflow (ci/oom_records.py),
    Messprozess 999 für die Flut (nur Test),
    torlose Leiterstufe 1.0 x VmPeak,
    gemessene Kernelregel für das Senken von oom_score_adj,
  ]
affects:
  [
    backend/src/pii_redaction_backend/sandbox/jail.py,
    backend/tests/test_container_detect_memory.py,
    .github/workflows/sandbox.yml,
    ci/oom_records.py,
    Messwert l_02_12_oom_adj_measure,
    AR-02-12,
  ]
tech-stack:
  added: []
  patterns:
    [
      Schicht im Jail mit Rücklesen und Exit 71 wie bei den rlimits,
      Opferleiter Kind 1000 > Messprozess 999 > pytest und Server 0 im Messaufbau,
      Opfertabelle des Kernels (dmesg) als Tor statt Wiederholungen,
      Gegenprobe mit anderem Muster als die Umsetzung (ungejailte Kernelregel),
    ]
key-files:
  created:
    - backend/tests/probes/oom_adj.py
    - backend/tests/probes/flood_meter.py
    - backend/tests/test_ci_oom_records.py
    - ci/oom_records.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-41-diagnose.txt
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-41-SUMMARY.md
  modified:
    - backend/src/pii_redaction_backend/sandbox/jail.py
    - backend/tests/test_jail.py
    - backend/tests/test_jail_layers.py
    - backend/tests/test_soffice_risks.py
    - backend/tests/test_container_detect_memory.py
    - backend/tests/test_container_detect_memory_helpers.py
    - backend/tests/test_workflows.py
    - .github/workflows/sandbox.yml
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-41-PLAN.md
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-ACCEPTED-RISKS.md
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/deferred-items.md
    - CLAUDE.md
    - .planning/research/STACK.md
decisions:
  - "Owner 14.12.2026: 'Ja, umsetzen' (oom_score_adj=1000 im Jail, dazu torlose Stufe 1,0 x VmPeak)"
  - "Owner 15.12.2026: 'Variante A: echte Kernelregel messen' (ungejailt: 500 auf 0 geht durch, 500 auf -1 scheitert)"
  - "Owner 15.12.2026: 'Eine Flut + Kernel-Tabelle' (FLOOD_REPEATS 1, OOM-Records des Kernels als Tor)"
  - "Owner 15.12.2026: 'Variante B: Messprozess 999' (ein Messprozess mit 999 startet die Flut, pytest wartet von außen)"
  - "Gilt für alle sechs Profile ohne Schalter: das Jail ist immer ein Python-Prozess, der Wert überlebt execv und wird vererbt"
requirements: [SAFE-01]
metrics:
  duration: "ca. 1 Kalendertag (14.12. Plan, 15.12. 01:30 bis 10:30 Umsetzung, sechs CI-Läufe, Diagnose mit lokalem Docker)"
  completed: 2026-12-15
---

# Phase 2 Plan 41: oom_score_adj=1000 für jedes Jail-Kind, Opfertabelle als Tor, Leiterstufe 1,0 Summary

Jedes Kind, das durch das Jail startet, läuft jetzt mit oom_score_adj 1000 (nach den rlimits, vor Landlock, mit Rücklesen und Exit 71). Auf beiden Architekturen nimmt der Kernel in der Flut das Kind: die Kernel-Tabelle zeigt Kind 1000, Messprozess 999, pytest und Server 0, und genau ein Kill, das Kind. Die Lücke direkt nach dem Tod eines Kindes ist gemessen, im Messaufbau benannt und als Restwirkung in AR-02-12 eingetragen.

## Was gebaut wurde

- `1444def` feat: `jail.py` mit `OOM_SCORE_ADJ = 1000`, Ops-Feld `raise_oom_score`, Systemfunktion mit Rücklesen; Reihenfolge rlimits, oom, prctl, Landlock, seccomp, execv. Unit-Tests je Profil, Reihenfolge, fail closed.
- `879c8b8` test: Probe `oom_adj.py`, Profilprobe in allen sechs Profilen, torlose Stufe 1,0 (ganze MiB, `boundary_cap_mib`), erste Fassung der Flut mit fünf Wiederholungen.
- `cb56c51` test: ungejailte Gegenprobe misst die echte Kernelregel (Owner-Entscheid Variante A).
- `8557581`, `04ffcd7`: Diagnoseprotokoll und Lese-Schritt für die OOM-Records des Runners.
- `45e772e` fix: Warten nach dem Kindstod (`settle_ms`).
- `dd21af5` fix: eine Flut je Lauf, `ci/oom_records.py` als Tor, Außenblick wertet nur die letzte Flutzeile.
- `2624939` docs: Messung E, Reservepuffer geprüft und verworfen.
- `49a727f` fix: Messprozess `probes/flood_meter.py` mit 999 (Owner-Entscheid Variante B).
- `8bed6b3` docs: Messwerte und AR-02-12.

## Messwerte (Lauf 49505624309 auf 49a727f, amd64 und arm64 success, Kernel 7.0.0-1020-azure)

| Messgröße | amd64 | arm64 |
| --- | --- | --- |
| Flut: Ende, Wort | signal:9, killed=child | signal:9, killed=child |
| oom_score Kind / Messer / pytest / Server | 1364 / 1332 / 670 / 668 | 1364 / 1332 / 670 / 668 |
| adj Kind / Messer | 1000 / 999 | 1000 / 999 |
| meter_end, settle_ms | survived, 0 | survived, 0 |
| oom_kill-Zuwachs, Reste, Zombies | 1, 0, 0 | 1, 0, 0 |
| OOM-RECORDS | sbx_mem=1 child=1 meter=0 no_child=0 other=0 | sbx_mem=1 child=1 meter=0 no_child=0 other=0 |
| Profilprobe (6 Profile) | 1000, Senken PermissionError:13 | 1000, Senken PermissionError:13 |
| ungejailt 500 auf 0 / auf -1 | geht durch / PermissionError:13 | geht durch / PermissionError:13 |
| Stufe 1,0 (Deckel, Luft, Wort) | 5544 MiB, 292 kB, raised:RuntimeError | 6380 MiB, 252 kB, raised:RuntimeError |
| Stufen 1,25 / 1,5 / 2,0 | done / done / over_product_cap | done / done / over_product_cap |
| detect unter dem Produktdeckel | done, as_limit 10200547328 | done, as_limit 10200547328 |

Stufe 1,0 über alle fünf Läufe: 6 von 10 Beinen `done`, 4 von 10 `raised:RuntimeError` nach `gliner_imported`. Die Grenze von detect liegt am VmPeak selbst; der Deckel 9728 MiB liegt mit Faktor 1,71 (amd64) und 1,49 (arm64) darüber.

## Die Diagnose in Kurzform

1. Lauf 49454688309 (fünf Fluten): rot auf beiden Beinen, pytest starb mit 137 in Wiederholung 0. Lokal (WSL2 6.6) war derselbe Stand in zwei Messungen grün, jede Kill-Zeile das Kind.
2. Lauf 49468163245 mit dem Lese-Schritt für dmesg: drei Kills trafen das Kind (adj 1000), der vierte pytest (adj 0, 86976 kB), zwischen zwei Wiederholungen, ohne lebendes Kind. H2 (adj kommt nicht an) und H3 (Kill von außen) verworfen, H1-Variante bestätigt.
3. Lauf 49474961060 mit Warten nach dem Kindstod: das Warten griff (`settle_ms=0`), pytest wurde trotzdem im selben Augenblick wie der fünfte Kind-Kill genommen. Die Lücke liegt vor der ersten Anweisung von pytest, Warten schließt sie nicht. Nebenbefund: der Außenblick griff `killed=child` irgendwo im Log und meldete child, obwohl pytest starb (behoben).
4. Lauf 49495181863 mit einer Flut und der Opfertabelle als Tor: ein Bein grün, das andere `child=1 no_child=1`, also auch die Einzelflut. Ein Reservepuffer in pytest hätte die Lücke nicht geschlossen (Freigabe hinter run_child und den Abtastfäden).
5. Lauf 49505624309 mit dem Messprozess 999: grün auf beiden Beinen.

Einzelheiten mit Erwartung vor jeder Messung: `raw/02-41-diagnose.txt`.

## Owner-Freigaben und Entscheide

- 14.12.2026, oom_score_adj: "Ja, umsetzen" (in AR-02-12, Plan 02-41).
- 15.12.2026, Gegenprobe: "Variante A: echte Kernelregel messen".
- 15.12.2026, Messaufbau: "Eine Flut + Kernel-Tabelle".
- 15.12.2026, Opferseite: "Variante B: Messprozess 999".
- Push-Freigaben je SHA hat die Hauptsitzung eingeholt; gepusht wurden cb56c51, 04ffcd7, 45e772e, dd21af5 und 49a727f.

## Abweichungen vom Plan

- **[Regel 1] Reihenfolgetests in `test_jail_layers.py` und `test_soffice_risks.py`:** bauen `jail.Ops` bzw. die Reihenfolge selbst und brauchten den neuen Schritt; ohne Attrappe hätte die echte Systemfunktion auf Linux im pytest-Prozess selbst 1000 geschrieben. Commit 1444def.
- **[Korrektur, Owner 15.12.] Kernelregel:** der Plan erwartete, dass schon Senken von 500 auf 0 scheitert. Der Kernel erlaubt ohne Rechte das Senken bis `oom_score_adj_min` (0). Im Jail verhindert Landlock das Senken. Wahrheit 3 und T-02-62 korrigiert.
- **[Korrektur, Owner 15.12.] Wiederholungen:** FLOOD_REPEATS 5 brachte pytest in die Lücke nach dem Kindstod; jetzt eine Flut je Lauf, die Stabilität belegt die Opfertabelle des Kernels (Tor). Wahrheit 4 und T-02-05 korrigiert.
- **[Korrektur, Owner 15.12.] Messprozess:** pytest startet die Flut nicht mehr selbst; `probes/flood_meter.py` mit 999 übernimmt Start und Abtastung. HeadroomWatch entfällt.
- **sandbox.yml geändert**, entgegen der Grenze des Plans: Schritt "Kernel OOM records of the memory flood" (Diagnose, seit dd21af5 Tor) und Außenblick nur aus der letzten Flutzeile. Im Korrekturblock des Plans festgehalten.
- **TDD:** in Task 1 war der rote Lauf gezeigt (62 failed), aber nicht als eigener Commit, weil pyright das neue Ops-Feld ohne Umsetzung ablehnte; in Task 2 entstanden Hilfen und Tests zusammen.

## Gates und Läufe

- Lokal je Commit: ruff-Vollsatz (mit `../ci` und `../scripts`), ruff format, pyright latest über das Backend (0 Fehler), vulture grün. Voller pytest-Lauf bis dd21af5 (zuletzt 2264 passed, 157 skipped); danach bei RAM unter 4 GB die betroffenen Module (zuletzt 257 passed, 4 skipped).
- Lokale Containerläufe der Flut (Docker Desktop, WSL2 6.6): A, B, C, F grün, Kernel-Tabellen im Protokoll.
- CI: 49454688309, 49468163245, 49474961060, 49495181863 rot (Befunde, nicht weggestartet), 49505624309 grün auf beiden Architekturen.

## Must-haves

| Wahrheit (Fassung nach den Korrekturblöcken) | Beleg |
| --- | --- |
| Jedes Kind aller sechs Profile hat vor dem exec 1000, aus /proc vom Elternprozess gelesen | `l_02_12_oom_adj_<profil>` beider Architekturen: genau {1000} |
| Scheitert Setzen oder Rücklesen, startet das Kommando nicht (Exit 71) | `test_jail.py`: `fail="oom"`, ValueError beim Rücklesen, Reihenfolge |
| Senken im Jail scheitert; ungejailt misst die Kernelregel | Profilprobe `PermissionError:13`; ungejailt 500 auf 0 durch, auf -1 `PermissionError:13` |
| In der Flut trifft der Kernel das Kind und rechnet es höher als pytest und Server; Opfertabelle ist Tor | `killed=child`, 1364 > 670 und 668; `OOM-RECORDS ... child=1 other=0` je Bein |
| Leiterstufe 1,0 x VmPeak auf ganze MiB, Ergebnis sichtbar | 5544 und 6380 MiB, Wort und letzter MARK je Bein, Verlauf über fünf Läufe |
| Messwerte beider Architekturen, AR-02-12-Nachtrag, oom_score_adj-Zeile geschlossen | `l_02_12_oom_adj_measure`, Nachtrag 2026-12-15 |

## Threat Flags

| Flag | File | Description |
| --- | --- | --- |
| threat_flag: ci-sudo-read | .github/workflows/sandbox.yml | Neuer Schritt liest `sudo dmesg`, `journalctl` und cgroup-Dateien des Runners; nur lesend, keine Geheimnisse im Mitschnitt außer Prozessnamen und Pfaden |

## Known Stubs

Keine.

## Was offen bleibt

- `log_tail` im Außenblick trägt weiter rohe ESC-Zeichen (deferred-items 14.12., weiter offen).
- Die Restwirkungen T-02-61 (Lücke direkt nach dem Kindstod, im Produkt ohne Gegenstück) und T-02-62 (ohne Landlock Senken auf 0 möglich) stehen als accept in AR-02-12.

## Self-Check: PASSED
