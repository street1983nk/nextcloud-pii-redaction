---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 28
status: offen
status_detail: "Messung, Owner-Entscheid und Umsetzung erledigt; zwei Punkte nicht belegt: (1) Produkttor des neuen Deckels im CI-Lauf nach dem Push, (2) die Leiter zeigt keine Stufe, an der die detect-Arbeit scheitert"
subsystem: sandbox-profile, ci-measurement, test-infrastructure
tags: [gap-closure, L-02-12, AR-02-12, T-02-05, T-02-59, rlimit-as, oom, memory-flood, wall-clock]
requires: [02-24, 02-26, 02-27, 02-35]
provides:
  [
    Speicherflut im detect-Jail gemessen bis zum OOM-Ereignis,
    speicherbegrenzter Messcontainer sbx-mem mit Aussenblick,
    VmPeak der echten detect-Arbeit je Architektur,
    RLIMIT_AS fuer detect 9728 MiB (Owner 14.12.2026),
    Wanduhr detect 3600 s (Owner 14.12.2026),
  ]
affects:
  [
    backend/src/pii_redaction_backend/sandbox/profiles.py,
    backend/tests/test_container_detect_memory.py,
    .github/workflows/sandbox.yml,
    Messwert l_02_12_measure,
    AR-02-12,
  ]
tech-stack:
  added: []
  patterns:
    [
      Flut bewusst ueber die cgroup-Grenze im eigenen Messcontainer statt kleiner Flut im Suite-Container,
      Aussenblick per docker inspect mit if always() als Beleg, der den Tod des Containers ueberlebt,
      Positivkontrolle mit kleinem RLIMIT_AS gegen Verwechslung von Deckel und OOM,
      Deckel aus 1.5 x VmPeak auf 256-MiB-Raster wie bei soffice (D-02-13),
    ]
key-files:
  created:
    - backend/tests/probes/mem_flood.py
    - backend/tests/test_container_detect_memory.py
    - backend/tests/test_container_detect_memory_helpers.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-28-SUMMARY.md
  modified:
    - .github/workflows/sandbox.yml
    - backend/tests/test_workflows.py
    - backend/src/pii_redaction_backend/sandbox/profiles.py
    - backend/src/pii_redaction_backend/sandbox/groupwatch.py
    - backend/tests/test_jail_profiles.py
    - backend/tests/test_container_groupwatch.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-ACCEPTED-RISKS.md
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/deferred-items.md
decisions:
  - "Owner 14.12.2026, Deckel: 'Ja, 9728 MiB einheitlich' (arm64-Vorschlag deckt amd64 mit)"
  - "Owner 14.12.2026, Wanduhr: '3600 s' (Grundlage ist eine Hochrechnung von 2400 bis 3300 s fuer 300 Seiten, keine Messung)"
  - "Leiterstufen ueber dem Profildeckel laufen nicht mehr (die Probe darf die harte Grenze des Jails nur senken) und stehen als over_product_cap; das Tor ist seither der detect-Lauf selbst unter dem Profildeckel"
requirements: [SAFE-01]
metrics:
  duration: "ca. 13 h Kalenderzeit (05:38 bis 18:50, davon mehrere Stunden CI und ein Wiederholungslauf); Abschlussrunde ca. 1 h"
  completed: 2026-12-14
---

# Phase 2 Plan 28: Speicherflut im detect-Kind, RLIMIT_AS und Wanduhr Summary

Die Speicherflut im detect-Jail ist auf beiden Architekturen bis zum OOM-Ereignis gemessen: der OOM-Killer der 1-GiB-cgroup beendet das Kind nach 641 bzw. 667 ms mit SIGKILL, der Server antwortet weiter, nichts bleibt zurück; die echte detect-Arbeit hat VmPeak 5676924 kB (amd64) und 6533904 kB (arm64) und läuft unter jedem Deckel der Leiter durch, deshalb hat detect jetzt RLIMIT_AS 9728 MiB und 3600 s Wanduhr.

## Was gebaut wurde

- `ff8f36c` test: Probe `probes/mem_flood.py` (HARD_LIMIT 8192 MiB, 64-MiB-Schritte, jede Seite berührt) und Messmodul `test_container_detect_memory.py` mit den Schlüsseln `l_02_12_cgroup`, `l_02_12_flood`, `l_02_12_guard`, `l_02_12_flood_capped`, `l_02_12_detect_vmpeak`, `l_02_12_as_ladder`, `l_02_12_proposal`, `l_02_12_walltime`; reine Hilfen lokal geprüft.
- `4304256` chore: Container `sbx-mem` mit `--memory` in sandbox.yml, Flutschritt mit `set -o pipefail` und `tee` auf den Runner, Außenblick mit `if: always()` (docker inspect, docker logs, docker cp), Tore in `test_workflows.py`.
- `6154e47` fix: der Außenblick entscheidet nach `Running`, nicht nach `OOMKilled` (Docker setzt OOMKilled, sobald irgendein Prozess des Containers vom OOM-Killer beendet wurde).
- `33586b8` feat: Owner-Entscheide umgesetzt, siehe unten.
- `8a1dceb` docs: Messwerte und AR-02-12.

## Messwerte (Lauf 49241106942 auf 6154e47, amd64 Versuch 1, arm64 Versuch 2, beide success)

| Messgröße | amd64 | arm64 |
| --- | --- | --- |
| cgroup-Grenze (gelesen) | 1024 MiB | 1024 MiB |
| Spielraum vor der Flut | 929202176 Byte | 929726464 Byte |
| Flut: Ziel / erreicht | 1536 / 832 MiB | 1536 / 832 MiB |
| Flut: höchster VmRSS / VmPeak | 907140 / 936220 kB | 907284 / 936244 kB |
| Ende des Kindes | signal:9 nach 641 ms | signal:9 nach 667 ms |
| Zuwachs oom / oom_kill | 1 / 1 | 1 / 1 |
| Spielraum am tiefsten / danach | 47865856 / 929099776 Byte | 69939200 / 929615872 Byte |
| RAM-Wächter render (vor / tiefster Punkt / nach) | ja / nein / ja | ja / nein / ja |
| RAM-Wächter soffice | nie (Bedarf 1280 MiB über dem Spielraum) | nie |
| detect in NEED | nein | nein |
| Wort killed (Test) | child | child |
| Außenblick | killed=child oom_killed=true running=true exit_code=0 flood_started=true | gleich |
| Reste / Zombies | 0 / 0 | 0 / 0 |
| Herzschlag danach | ok, 23 ms | ok, 29 ms |
| Positivkontrolle 256 MiB | MemoryError bei 192 MiB, oom_kill +0, 0 Reste | gleich (VmPeak 215304 kB) |
| detect-Arbeit VmPeak / VmHWM | 5676924 / 3958572 kB, 14108 ms, as_limit unlimited | 6533904 / 4068124 kB, 15803 ms, as_limit unlimited |
| Leiter 1,25 / 1,5 / 2 | 7168 / 8448 / 11264 MiB, je done | 8192 / 9728 / 12800 MiB, je done |
| Vorschlag (1,5 x VmPeak, 256-MiB-Raster) | 8448 MiB | 9728 MiB |
| Wanduhr | Attrappe 14,1 s; 300 Seiten **hochgerechnet** 2400 bis 3300 s | Attrappe 15,8 s; Seitenzeit ungemessen |

Wort des Tests und Wort des Außenblicks stimmen auf beiden Architekturen überein. Der Herzschlag antwortet nach der Flut. Ein Ausgang `killed=server` kam in keinem Lauf vor.

## Owner-Freigaben und Entscheide (Task 3)

- **Push:** 6154e47 liegt auf `origin/phase-02`, der Lauf 49241106942 ist ein Push-Lauf auf genau diesen SHA. Der Wortlaut der Push-Freigabe liegt diesem Abschluss nicht vor; er steht in der Sitzung, die gepusht hat.
- **Deckel, 14.12.2026:** "Ja, 9728 MiB einheitlich". Umgesetzt in `33586b8`: `PROFILES["detect"].address_space = 9728 * MIB` (10200547328 Byte), Kommentar mit VmPeak beider Architekturen, Faktor, Raster, Datum und Lauf; Test `test_the_detect_cap_is_the_measured_value_of_the_larger_architecture`.
- **Wanduhr, 14.12.2026:** "3600 s". Umgesetzt in `33586b8`: `wall_s=3600`, CPU-Grenze damit 3605 s; Test `test_the_detect_wall_clock_covers_the_projection_of_300_pages`. Die Grundlage ist eine Hochrechnung aus der Recherche, keine Messung; so steht es auch im Kommentar und in AR-02-12.

## Abweichungen vom Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Containermessung hätte mit dem gesetzten Deckel nicht mehr bestanden**
- **Gefunden bei:** Umsetzung des Deckels
- **Problem:** `test_container_detect_memory.py` sicherte `DETECT.address_space is None` und `as_limit == "unlimited"` zu, und die Stufe 2 x VmPeak (11264 bzw. 12800 MiB) liegt über dem neuen Profildeckel; `probes/as_cap.py` darf die harte Grenze des Jails nur senken und wäre mit EPERM gescheitert. Der nächste CI-Lauf wäre also rot geworden, ohne dass torch gestört wäre.
- **Fix:** Der detect-Lauf ist jetzt das Produkttor: er läuft unter dem Profildeckel, muss `done` erreichen, und `/proc` des Kindes muss genau den Profilwert zeigen. Stufen über dem Profildeckel laufen nicht und stehen als `over_product_cap` im Messwert; die Torstufe akzeptiert `done` oder `over_product_cap`. Neue reine Hilfe `rung_runs` mit lokalem Test (gleich groß läuft, größer nicht, ohne Profildeckel läuft jede Stufe). `l_02_12_proposal` trägt zusätzlich `profile_mib`.
- **Dateien:** `backend/tests/test_container_detect_memory.py`, `backend/tests/test_container_detect_memory_helpers.py`
- **Commit:** `33586b8`

**2. [Rule 1 - Doku] Veraltete Zahl 1800 s in Docstrings**
- `sandbox/groupwatch.py` und `tests/test_container_groupwatch.py` nannten 1800 s für detect; auf 3600 s gezogen. Commit `33586b8`.

### Korrektur gegenüber der Auftragsbeschreibung

Der Auftrag beschrieb den roten ersten arm64-Versuch als Folge der GLiNER-Kontrollvariante `control-omp-limit-1` (`fail:timeout`). Das Protokoll des Versuchs sagt etwas anderes: der Exit 137 kam im Schritt "Measure a memory flood in the detect jail", 0,6 s nach `L-02-12 flood started` (09:39:28.530Z zu 09:39:29.151Z), und der Außenblick las `killed=other`. Die Kontrollvariante endete in beiden arm64-Versuchen mit `fail:timeout` im Hauptschritt, auch im grünen, und ist eine Kontrolle ohne Tor. So steht es in AR-02-12 und im Messwert `arm64_attempt_1`.

## Nebenbefunde, nicht behoben

- **Sprunghafter Exit 137 im ersten arm64-Versuch (Muster wie Versuch 1 in 02-35):** der OOM-Killer hat den Prozess von `docker exec` (pytest) beendet statt des flutenden Kindes. Wiederholung auf identischem Code grün mit `killed=child`. Damit 2 von 3 Flutläufen `killed=child`, 1 `killed=other`, keiner `killed=server`. Das Produkt setzt kein `oom_score_adj`; welcher Prozess der cgroup stirbt, ist durch nichts zugesichert. Als offene Zeile mit Vorschlag (`oom_score_adj=1000` im Kind, Containertest mit Wiederholungen) in AR-02-12 und `deferred-items.md`; braucht einen Owner-Entscheid.
- **`l_02_12_outside.json` ist kein strenges JSON:** `log_tail` trägt rohe ESC-Zeichen aus den farbigen frpc-Zeilen. Für die Buchführung mit `strict=False` gelesen und mit Escapes eingetragen, Werte unverändert. Vorschlag in `deferred-items.md`.
- **CLAUDE.md und STACK.md** sagen weiter "Kein RLIMIT_AS für den torch-Worker". Für detect ist das durch den Owner-Entscheid vom 14.12.2026 überholt; die Projektregeln wurden hier bewusst nicht geändert, das gehört in eine eigene Owner-Änderung.

## Gates und Läufe

| Gate | Ergebnis |
| --- | --- |
| ruff check | All checks passed (Exit 0) |
| ruff format --check | 155 files already formatted (Exit 0, nach einmaligem Formatieren von profiles.py) |
| pyright (PYRIGHT_PYTHON_FORCE_VERSION=latest) | 0 errors, 0 warnings (Exit 0) |
| vulture | ohne Befund (Exit 0) |
| pytest betroffene Module (test_jail_profiles, test_container_detect_memory_helpers, test_container_detect_memory, test_jail, test_container_groupwatch, test_groupwatch) | 163 passed, 22 skipped, Exit 0 |
| pytest ganze Suite lokal (Windows) | 2209 passed, 150 skipped, Exit 0 |
| Sandbox and network proof 49241106942 (6154e47) | success auf amd64 und arm64 (arm64 in Versuch 2) |
| Sandbox-Lauf für 33586b8 (neuer Deckel) | **fehlt**, kein Push in diesem Abschluss |

Kein Docker lokal; die Containertests sind auf Windows übersprungen.

## Must-haves

| Wahrheit | Stand |
| --- | --- |
| Flut im detect-Kind bis zum OOM-Ereignis gemessen (RSS, Spielraum, memory.events, wer beendet, Reste, Zombies, Herzschlag) | belegt, beide Architekturen |
| OOM-Weg belegt: oom_kill +1 im Flutlauf, 0 im gedeckelten Lauf | belegt |
| Grenze aus dem Container gelesen, Herzschlag danach | belegt (1024 MiB, 23/29 ms) |
| Außenblick mit if: always(), Zeile L-02-12 killed=, Messdatei auf dem Runner | belegt (`l_02_12_outside` je Architektur, zusätzlich Versuch 1 mit `killed=other`) |
| Fehlen von "flood started" als Beleg | belegt als Mechanismus; in allen drei Flutläufen vorhanden (`flood_started=true`) |
| VmPeak je Architektur und Leiter: wo die Arbeit durchläuft **und wo sie scheitert** | **teilweise**: VmPeak und Durchlauf auf allen drei Stufen belegt; eine scheiternde Stufe zeigt die Leiter nicht, die Grenze liegt unter 1,25 x VmPeak und ist ungemessen |
| Positivkontrolle mit kleinem RLIMIT_AS | belegt (MemoryError, oom_kill +0) |
| Owner-Entscheid zu Deckel und Wanduhr wörtlich mit Datum in AR-02-12 | belegt |
| Was erst mit dem echten Erkennungskind messbar ist, namentlich in AR-02-12 und SUMMARY | belegt (sieben Punkte, siehe unten) |

## Erst mit dem echten Erkennungskind messbar

1. höchster RSS des ganzen Stapels über ein echtes Dokument statt eines Satzes;
2. Zahl und Größe der Stücke je Seite;
3. Verhalten von 300 Seiten gegen die Wanduhr von 3600 s (heute nur hochgerechnet);
4. Wirkung des Deckels von 9728 MiB auf die Stapelgröße von GLiNER2 bei echten Seiten;
5. Bedarfswert für `memory_guard.NEED["detect"]`, den es heute nicht gibt;
6. Seitenzeit auf arm64;
7. Grund und Nutzertext, wenn das Kind am Deckel, am OOM-Killer oder an der Wanduhr endet.

## Threat Flags

Keine neue Angriffsfläche. Die Änderung verschärft nur eine Grenze (RLIMIT_AS neu) und verlängert eine andere (Wanduhr 1800 auf 3600 s). Die Verlängerung ist eine bewusste Owner-Entscheidung zu T-02-05 und steht als Restwirkung in AR-02-12: ein hängendes Kind belegt den Arbeitsprozess bis zu 60 statt 30 Minuten.

## Known Stubs

Keine.

## Was offen bleibt

- **Produkttor des neuen Deckels:** erst der nächste Lauf von sandbox.yml nach dem Push von `33586b8` belegt, dass die detect-Arbeit unter 9728 MiB auf beiden Architekturen bis `done` läuft und `/proc` des Kindes `10200547328` zeigt. Push braucht eine Owner-Freigabe.
- **Scheiternde Stufe der Leiter:** nicht gemessen. Vorschlag, falls gewünscht: eine Stufe bei 1,0 x VmPeak oder knapp darunter als reine Messung ohne Tor.
- **oom_score_adj:** Owner-Entscheid über die neue Zeile in AR-02-12.
- **ROADMAP.md:** Haken bei 02-28 und Zähler 33/40 nicht angefasst (Hauptsitzung).

## Self-Check: PASSED

- Dateien vorhanden: `02-28-SUMMARY.md`, `backend/tests/probes/mem_flood.py`, `backend/tests/test_container_detect_memory.py`, `backend/tests/test_container_detect_memory_helpers.py`.
- Commits vorhanden: `ff8f36c`, `4304256`, `6154e47`, `33586b8`, `8a1dceb`.
- `l_02_12_measure` in `02-MEASUREMENTS.json` mit amd64 und arm64 und je allen acht Schlüsseln plus `l_02_12_outside`; Diff nur Zusätze (572 Zeilen, 0 entfernt).
- AR-02-12 enthält den Satz "Messwert: fehlt, Nachweis nötig" nicht mehr (Abschnitt gezählt: 0).
- `grep -c VmPeak profiles.py` = 4 (Kriterium mindestens 2); `test_jail_profiles.py` prüft 9728 MiB und 3600 s.
