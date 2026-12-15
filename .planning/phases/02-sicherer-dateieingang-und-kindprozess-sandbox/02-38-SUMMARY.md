---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 38
status: complete
status_detail: "Lauf 49574675230 auf 0444302 grün auf amd64 und arm64 (Push freigegeben vom Owner, 'push 0444302'). Zuordnung belegt (signal 9 mit 126,0 bis 126,4 CPU-s ergibt render_timeout, mit 6,7 bis 6,9 CPU-s render_failed), Erreichbarkeit getrennt gemessen (echtes LibreOffice am schwersten zulässigen DOCX: 6,2 bis 10,4 CPU-s, running_peak 1, Ecke nicht erreicht). Die Frage zur Zuordnung liegt mit Zahlen beim Owner; sie ist Folgeentscheid, kein Teil dieses Plans."
subsystem: ci-measurement, test-infrastructure
tags: [gap-closure, L-02-17, AR-02-17, T-02-05, T-02-99, T-02-105, oom, render_timeout, render_failed]
requires: [02-24, 02-34, 02-36]
provides:
  [
    Probe burn_cpu_oom.py (mehrere Kerne in der Wanduhr, Ende per Selbst-SIGKILL oder Rückgabe 1),
    Containermessung test_container_oom_corner.py mit Gegenkontrolle und Beweisgrenze je Fall,
    Messwert gap_l_02_17 (Lauf 49574675230, SHA 0444302),
    Owner-Frage zur Zuordnung mit beiden Wegen und Messwerten,
  ]
affects:
  [
    backend/tests/probes/burn_cpu_oom.py,
    backend/tests/test_oom_corner_helpers.py,
    backend/tests/test_container_oom_corner.py,
    02-MEASUREMENTS.json,
    AR-02-17,
  ]
tech-stack:
  added: []
  patterns:
    [
      Probe an Stelle des soffice-Aufrufs bei echtem Runner (Muster capped_command),
      geforkte Kinder statt Threads, damit die CPU-Zeit mehrerer Kerne im RUSAGE_CHILDREN-Delta landet,
      Gruppenabtaster über die pgid aus der Antwortdatei als zweite Sicht auf gleichzeitig laufende Prozesse,
      Felder substitute und does_not_prove je Messfall,
    ]
key-files:
  created:
    - backend/tests/probes/burn_cpu_oom.py
    - backend/tests/test_oom_corner_helpers.py
    - backend/tests/test_container_oom_corner.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-38-oom-corner.log
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-38-SUMMARY.md
  modified:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
key-decisions:
  - "Fall 4 nimmt das schwerste Dokument, das die Vorprüfung noch durchlässt (296 Textseiten plus 4 Bilder je 10000 x 10000, zusammen genau MAX_PAGES 300 und MAX_PACKAGE_PIXELS 400 MP), weil der lokale Vorlauf mit 4 x 16 MP nach 5,5 s fertig war und mit 304 Seiten an too_many_pages scheiterte"
  - "Bei Erfolg meldet der Produktweg keine CPU-Sekunden; Fall 4 misst deshalb zusätzlich convert_cpu_s als RUSAGE_CHILDREN-Delta um den Konvertierungsschritt (TimedConvert)"
  - "Für die Probenfälle werden running_peak und processes_peak über die Prozessgruppe der Probe abgetastet, nicht über comm: die Probe heißt wie der Testprozess (python)"
  - "Die Zuordnung im Runner bleibt unverändert; ob sie an den CPU-Sekunden bleibt oder an Signal und Speicherstand wechselt, entscheidet der Owner (Frage unten)"
requirements-completed: [SAFE-01, JOB-05]
duration: ca. 75 min bis zum Checkpoint, ca. 45 min Auswertung nach dem Push
completed: 2026-12-15
---

# Phase 2 Plan 38: Mehrkern-Ecke von L-02-17 (AR-02-17)

Die Zuordnung der OOM-Ecke ist am echten Runner auf beiden Architekturen belegt. Signal 9 mit mindestens 124 CPU-s ergibt `render_timeout`, dasselbe Signal mit 6,7 bis 6,9 CPU-s ergibt `render_failed`. Getrennt davon zeigt echtes LibreOffice am schwersten zulässigen Dokument, dass es die Ecke nicht erreicht: höchstens 10,4 CPU-s und nie mehr als ein laufender Thread je Abtastung. Ob die Trennung an den CPU-Sekunden bleiben soll, entscheidet jetzt der Owner.

## Freigabe und Lauf

- Freigabewort des Owners: **"push 0444302"** (15.12.2026), gepusht von der Hauptsitzung; origin/phase-02 = `0444302960662835c72c3291eb1be77d1e447065`
- Lauf 49574675230 'Sandbox and network proof' auf 0444302: **success**, Container suite amd64 success, Container suite arm64 success; Python gates und Security scans auf demselben SHA success
- Messwert `gap_l_02_17` in `02-MEASUREMENTS.json` (`amd64`, `arm64`, `run`, `sha`, `note`); die 13 vorher vorhandenen Schlüssel geprüft per Fingerabdruck je Schlüssel vor und nach dem Schreiben: 0 geändert, `git diff --numstat` 331 Zeilen hinzu, 0 entfernt
- Protokoll: `raw/02-38-oom-corner.log` (alle 10 OOM-CORNER-Zeilen, Negativ-greps mit Befehl, Ergebnis und Positivkontrolle, je Fall ein Satz zur Beweisgrenze)

## Messwerte (Lauf 49574675230)

| Fall | amd64 | arm64 | zeigt | zeigt nicht |
|------|-------|-------|-------|-------------|
| corner_sigkill | render_timeout, cpu_s 126,4, signal 9, 34,1 s, running_peak 4 | render_timeout, cpu_s 126,0, signal 9, 32,9 s, running_peak 4 | Zuordnung der Ecke; mehr als ein Kern (cpu_s über probe_elapsed_s 32,7 bzw. 32,1 s) | Erreichbarkeit mit LibreOffice; Ersatzsignal, kein Kernel-OOM |
| below_sigkill | render_failed, cpu_s 6,9, signal 9 | render_failed, cpu_s 6,7, signal 9 | Trennung an den CPU-Sekunden, nicht am Signal | Erreichbarkeit |
| below_exit | render_failed, cpu_s 6,9, exit 1 | render_failed, cpu_s 6,7, exit 1 | Fall ohne Signal | Erreichbarkeit |
| soffice_real_product | review, 12,2 s, convert_cpu_s 10,4, threads_peak 4, running_peak 1, processes_peak 4, VmPeak 764100 kB | review, 7,2 s, convert_cpu_s 6,2, threads_peak 4, running_peak 1, processes_peak 4, VmPeak 768820 kB | Erreichbarkeit: weit unter 124 CPU-s | Zuordnung |
| soffice_real_256 | render_failed, exit 1, 0,5 CPU-s, running_peak 1, processes_peak 1, VmPeak 250204 kB | render_failed, exit 1, 0,3 CPU-s, running_peak 1, processes_peak 1, VmPeak 255480 kB | Ende unter RLIMIT_AS beim Start, ohne Signal | Zuordnung; kein Kernel-OOM |

Jeder Fall: Reste 0, Zombies 0, bei den Probenfällen auch Gruppe 0 (Gates, alle grün). Kein Grund außerhalb der geschlossenen Liste (Negativ-grep 0, Positivkontrolle 10 von 10).

## Befund für AR-02-17 (Vorlage in der Form des AR-Abschnitts, `02-ACCEPTED-RISKS.md` bleibt unberührt)

- **Messwert:** gemessen in Lauf 49574675230 (SHA 0444302, Plan 02-38, `02-MEASUREMENTS.json` Schlüssel `gap_l_02_17`). Zuordnung: ein soffice-Kind, das mit 4 Kernen in 32,1 bis 32,7 s 125,7 bis 125,9 CPU-s verbraucht und mit SIGKILL endet, meldet der echte Runner als `failed/render_timeout` (cpu_s 126,0 und 126,4). Dasselbe Kind mit SIGKILL bei 6,7 bis 6,9 CPU-s meldet er als `failed/render_failed`, mit Rückgabe 1 ebenso. Ersatz: Selbst-SIGKILL der Probe, kein Kernel-OOM (Feld `substitute`). Erreichbarkeit: echtes LibreOffice am schwersten DOCX, das die Vorprüfung durchlässt (300 Seiten, 4 x 100 MP, 400 MP), endet als review nach 7,2 bis 12,2 s mit 6,2 bis 10,4 CPU-s, höchstens 4 Threads und 4 gleichzeitigen soffice.bin-Prozessen, aber nie mehr als 1 laufendem Thread je Abtastung, VmPeak 764100 bis 768820 kB. Unter 256 MiB endet es beim Start mit exit 1 und `render_failed`. Die Ecke (OOM-SIGKILL nach mindestens 124 CPU-s innerhalb von 120 s) wurde mit LibreOffice nicht erreicht. Ergebnis des Versuchs ist dieser Messwert.
- **Restwirkung:** unverändert. Nur wenn LibreOffice mit mehr als einem Kern 124 CPU-s in 120 s verbraucht und dann der OOM-Killer zuschlägt, liest der Nutzer den Text von `render_timeout` statt dem von `render_failed`, und der Auftrag zählt in das Fenster von L-02-11 (`too_many_conversions`). Kein Schutzverlust, keine Reste. Am schwersten zulässigen Dokument liegt LibreOffice um den Faktor 12 bis 20 unter der Grenze.
- **Bedingung für Neubewertung:** Meldung eines falschen Grunds; eine LibreOffice-Version, die beim Konvertieren mehrere Kerne gleichzeitig nutzt (running_peak über 1 in dieser Messung); Änderung der Zeitgrenzen, der Pixel- oder Seitengrenzen.

## Owner-Frage zur Zuordnung (angekündigt am 11.12.2026, NICHT entschieden)

**Bleibt die Trennung von `render_timeout` und `render_failed` bei SIGKILL an den CPU-Sekunden (heute `_soffice_out_of_time`), oder soll sie künftig an Signal und Speicherstand hängen?**

| | Weg A: bleibt an den CPU-Sekunden | Weg B: Signal und Speicherstand |
|---|---|---|
| Regel | SIGKILL mit cpu_s >= 124 ist `render_timeout`, sonst `render_failed`; cpu_s None (überlappende Kinder) ist `render_failed` | SIGKILL mit gezähltem OOM-Kill während des Laufs ist `render_failed` (oder ein eigener Speichergrund), SIGKILL ohne OOM-Kill an der CPU-Grenze `render_timeout` |
| Messwerte dieses Laufs | Zuordnung belegt auf beiden Architekturen (126,0 / 126,4 gegen 6,7 / 6,9 CPU-s); Ecke mit LibreOffice nicht erreicht (höchstens 10,4 CPU-s, running_peak 1) | Speicherstand ist hier nicht gemessen: kein Fall endete durch den Kernel-OOM (RLIMIT_AS ergibt exit 1 oder 134, kein Signal); die OOM-Zählung bräuchte einen eigenen Messaufbau wie 02-41 (Opfertabelle des Kernels, Speicherdeckel des Containers) |
| Nutzertext im Eckfall | "Das Dokument ist zu komplex für die Umwandlung" mit "Als PDF speichern, hochladen und erneut prüfen" (`render_timeout`); zählt in das L-02-11-Fenster | "Die Datei konnte nicht angezeigt werden" mit "Sie ist vielleicht beschädigt. Als PDF speichern und diese analysieren" (`render_failed`), oder ein neuer Satz für Speichermangel; zählt nicht in das L-02-11-Fenster |
| Quelle für den Speicherstand | entfällt | `memory.events` (oom_kill) der cgroup des Containers vorher und nachher, wie `resources/memory_guard.py` `memory_events` sie schon liest. Grenze: der Zähler gilt für den ganzen Container. Dem Kind wird er nur zugeordnet, weil das Kind über `oom_score_adj` 1000 zuerst stirbt (AR-02-12, Lücke direkt nach dem Tod eines Kindes). Auf einem cgroup-v1-Host gibt es den Zähler nicht. |
| berührte Dateien | keine | `backend/src/pii_redaction_backend/runner/runner.py` (`_soffice_out_of_time`, `_child_failure_reason`), `backend/src/pii_redaction_backend/workers/child.py` (`ChildFailed` trägt den OOM-Zähler, Lesen um `_run_child`), Tests `backend/tests/test_runner.py`, `backend/tests/test_child.py`, `backend/tests/test_jail_profiles.py` (`test_the_runner_names_the_multi_core_oom_corner_of_cpu_s`), dazu ein Containertest mit echtem Kernel-OOM; bei eigenem Grund zusätzlich `model.py`, `php/lib/Model/Reason.php`, `php/src/ReviewPlaceholder.vue` und die drei Sprachkataloge `php/l10n` (de, en, fr) |
| Aufwand und Risiko | kein Code; Restwirkung wie oben | neue Messquelle im Produktweg; ohne verlässlichen Zähler fällt Weg B auf Weg A zurück |

Die Umstellung macht dieser Plan nicht.

## Unabhängige Gegenprobe der Probe

Die CPU-Zeit der Probe wurde mit der Shell-Zeitmessung (`time` in bash) geprüft, nicht mit RUSAGE in Python. Ziel 124 mit 4 Kindern ergab real 31,7 s, user 70,2 s und sys 55,7 s, zusammen 125,9 s; die Probe selbst meldete 125,6 s. Rückgabe 137 (SIGKILL) bei `sigkill`, 1 bei `exit`. Im Lauf zählte zusätzlich der Gruppenabtaster unabhängig von RUSAGE bis zu 4 gleichzeitig laufende Prozesse (running_peak 4).

## Lokaler Vorlauf vor dem Push (kein Beleg)

Im Testimage `pii-sandbox:diag0241` (Stand von 02-41) mit 4 CPUs. Er zeigte dieselbe Richtung wie der Lauf: corner_sigkill `render_timeout` bei 126,2 CPU-s, below_* `render_failed` bei 6,8 CPU-s, soffice_real_product review mit 7,5 CPU-s und running_peak 2. Lokal sah der Abtaster einmal 2 laufende Threads, im CI-Lauf auf beiden Architekturen 1. Das bleibt ein lokaler Einzelwert und ist nicht Teil des Messwerts.

## Commits

- cbec277 test(02-38): Probe für die Mehrkern-Ecke mit Selbst-SIGKILL und Positivkontrolle
- 1763843 test(02-38): Containermessung der Mehrkern-Ecke am echten Runner mit Beweisgrenze
- 39a08c3, 0444302 docs(02-38): SUMMARY und STATE am Checkpoint (gepusht mit 0444302)
- danach lokal, nicht gepusht: Messwert, Protokoll, dieses SUMMARY, STATE und ROADMAP

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fall 4 scheiterte an der Seitengrenze statt an LibreOffice**
- **Gefunden in:** Task 2, lokaler Vorlauf
- **Problem:** `docx_with_pages(PAGES=300)` plus 4 Bildseiten ergab 304 Seiten. Das Produkt antwortete nach sauberer PDF mit `failed/too_many_pages`, und das Gate auf die geschlossene Liste schlug an.
- **Fix:** `TEXT_PAGES = MAX_PAGES - CORNER_IMAGES` und ein eigener Bauer `corner_docx`. Ein Hilfstest prüft die 300 Seiten und die Bildgrenzen mit `zipcheck.check_zip` und `imagecheck.check_images`.
- **Commit:** 1763843

**2. [Rule 2 - fehlende Messung] Fall 4 hatte bei Erfolg keine CPU-Sekunden**
- **Problem:** `ChildFailed.cpu_s` gibt es nur beim Fehlschlag. Das Plan-Muss "cpu_s abgetastet und ausgewiesen" wäre bei review leer geblieben.
- **Fix:** `TimedConvert` misst `convert_cpu_s` um den Konvertierungsschritt. Ein Gate prüft, dass der Wert nicht leer ist.
- **Commit:** 1763843

**3. [Rule 1] Dokument für Fall 4 an die Grenze der Vorprüfung gelegt**
- **Problem:** 4 x 16 MP Rauschen konvertierten lokal in 5,5 s. Die Messung hätte damit nur ein leichtes Dokument gezeigt.
- **Fix:** 4 x 10000 x 10000 als gedrehte Grauverläufe, zusammen genau 400 MP. 100 MP Rauschen läge über der 64-MiB-Grenze je Mitglied.
- **Commit:** 1763843

### Abweichungen ohne Code-Folge

- `--collect-only -m container` sammelt die 5 Fälle auch lokal. Beim Lauf überspringt der Haken in `conftest.py` sie als "container only" (5 skipped), so wie bei allen Containermodulen. "Lokal wird nichts gesammelt" gilt also im Sinn von "lokal läuft nichts".
- Bei den Probenfällen stehen `threads_peak` und `vmpeak_kb` in der Zeile auf `-`. Die Probe läuft unter dem comm `python` wie der Testprozess, ein comm-Abtaster würde pytest mitzählen. `running_peak` und `processes_peak` kommen dort aus der Prozessgruppe der Probe (GroupSampler).
- Ausführungspanne: Ein versehentlicher leerer `python -`-Aufruf am Anfang eines Shell-Befehls hing. Ich habe ihn per Prozessnummer beendet, Dateien hat er nicht berührt.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche. Es kam nur Testcode hinzu; `runner/runner.py`, `workers/child.py` und `sandbox/profiles.py` sind unverändert (`git diff --stat -- backend/src` leer).

## Self-Check: PASSED

- backend/tests/probes/burn_cpu_oom.py: FOUND
- backend/tests/test_oom_corner_helpers.py: FOUND
- backend/tests/test_container_oom_corner.py: FOUND
- raw/02-38-oom-corner.log: FOUND
- 02-MEASUREMENTS.json enthält gap_l_02_17 mit amd64 und arm64 je 5 Fällen, substitute und does_not_prove je Fall; 13 Altschlüssel unverändert
- cbec277, 1763843, 39a08c3, 0444302: FOUND
