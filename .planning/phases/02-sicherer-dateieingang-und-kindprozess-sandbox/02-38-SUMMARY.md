---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 38
status: checkpoint
status_detail: "Task 1 und 2 committet (cbec277, 1763843), lokale Gates grün; Task 3 wartet auf das Freigabewort für den Push von HEAD 1763843dfba8e601aa8ec514207f61690be3bd33 auf phase-02. Messwert gap_l_02_17, raw/02-38-oom-corner.log und die Frage zur Zuordnung folgen erst nach dem CI-Lauf."
subsystem: ci-measurement, test-infrastructure
tags: [gap-closure, L-02-17, AR-02-17, T-02-05, T-02-99, T-02-105, oom, render_timeout, render_failed]
requires: [02-24, 02-34, 02-36]
provides:
  [
    Probe burn_cpu_oom.py (mehrere Kerne in der Wanduhr, Ende per Selbst-SIGKILL oder Rückgabe 1),
    Containermessung test_container_oom_corner.py mit Gegenkontrolle und Beweisgrenze je Fall,
    Messwert gap_l_02_17 (nach dem CI-Lauf),
  ]
affects:
  [
    backend/tests/probes/burn_cpu_oom.py,
    backend/tests/test_oom_corner_helpers.py,
    backend/tests/test_container_oom_corner.py,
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
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-38-SUMMARY.md
  modified: []
key-decisions:
  - "Fall 4 nimmt das schwerste Dokument, das die Vorprüfung noch durchlässt (296 Textseiten plus 4 Bilder je 10000 x 10000, zusammen genau MAX_PAGES 300 und MAX_PACKAGE_PIXELS 400 MP), weil der lokale Vorlauf mit 4 x 16 MP nach 5,5 s fertig war und mit 304 Seiten an too_many_pages scheiterte"
  - "Bei Erfolg meldet der Produktweg keine CPU-Sekunden; Fall 4 misst deshalb zusätzlich convert_cpu_s als RUSAGE_CHILDREN-Delta um den Konvertierungsschritt (TimedConvert)"
  - "Für die Probenfälle werden running_peak und processes_peak über die Prozessgruppe der Probe abgetastet, nicht über comm: die Probe heißt wie der Testprozess (python)"
requirements-completed: []
duration: ca. 75 min bis zum Checkpoint
completed: 2026-12-15
---

# Phase 2 Plan 38: Mehrkern-Ecke von L-02-17 (Checkpoint vor dem Push)

Probe und Containermessung für die OOM-Ecke von AR-02-17 stehen und sind committet. Die Zuordnung prüft eine Probe, die sich selbst mit SIGKILL beendet, am echten Runner, dazu eine Gegenkontrolle unter 124 CPU-s. Die Erreichbarkeit wird getrennt mit echtem LibreOffice am schwersten zulässigen Dokument gemessen. Der Messwert entsteht erst im CI-Lauf, und der braucht das Freigabewort für den Push.

## Status: checkpoint (Task 3, blocking)

- **Erledigt:** Task 1 (cbec277), Task 2 (1763843)
- **Offen:** Task 3: Push-Freigabe, danach Auswertung, `gap_l_02_17`, `raw/02-38-oom-corner.log`, Befund für AR-02-17 und die Frage zur Zuordnung
- **Frage an den Owner:** Darf HEAD `1763843dfba8e601aa8ec514207f61690be3bd33` auf phase-02 gepusht werden? Antwort: "push 1763843", "bundle" oder "warten"

### Angaben für die Freigabe

- Commits über origin/phase-02: 8, alle von `street1983nk <k.cherif@outlook.de>`; keine Session-Zeile, kein "closes"-Wort (grep: 0 Treffer)
  - 1763843 test(02-38): Containermessung der Mehrkern-Ecke am echten Runner mit Beweisgrenze
  - cbec277 test(02-38): Probe für die Mehrkern-Ecke mit Selbst-SIGKILL und Positivkontrolle
  - 5c7343f, bf719e6, 90a095c, f95fc54, ecb5a30 (02-36), 9aac1aa (02-39): schon vorher lokal
- Lokale Gates auf 1763843: ruff check und ruff format grün (116 Dateien), pyright basic 0 Fehler, vulture grün, Gesamtsuite ohne Container 2342 passed, 65 skipped, 100 deselected
- Probentests unter Linux (Testimage pii-sandbox:diag0241, Dateien eingehängt): 28 von 28 grün, darunter die Positivkontrolle (Delta größer als Wanduhr)
- Laufzeit der neuen Fälle je Architektur, geschätzt aus dem lokalen Vorlauf (4 CPUs): corner_sigkill ca. 33 s (auf 2 Kernen bis ca. 65 s, Budget der Probe 100 s), below_sigkill und below_exit je ca. 3 s, soffice_real je Deckel 2 bis 10 s plus ca. 5 s Bildbau; zusammen etwa 1 Minute, schlimmstenfalls 4 Minuten, wenn LibreOffice in der CI langsamer ist (Wanduhr 120 s je Deckel)

### Lokaler Vorlauf (kein Beleg, nur Vorprüfung vor dem Push)

Im Testimage `pii-sandbox:diag0241` (Stand von 02-41, nicht HEAD), `--cpus 4`, Docker Desktop. Diese Zeilen sind nicht der Messwert: das Image ist älter als HEAD, und der Rechner ist kein CI-Runner.

```
OOM-CORNER case=corner_sigkill state=render_timeout result=failed cpu_s=126.2 signal=9 exit=-9 running_peak=4 processes_peak=5 elapsed_s=33.1 target_reached=ja left=0 zombies=0 probe_cpu_s=125.9 probe_elapsed_s=32.2 workers=4
OOM-CORNER case=below_sigkill state=render_failed result=failed cpu_s=6.8 signal=9 exit=-9 running_peak=4 processes_peak=5 elapsed_s=3.1 target_reached=ja left=0 zombies=0
OOM-CORNER case=below_exit state=render_failed result=failed cpu_s=6.8 signal=- exit=1 running_peak=4 processes_peak=5 elapsed_s=3.1 target_reached=ja left=0 zombies=0
OOM-CORNER case=soffice_real_product state=- result=review threads_peak=4 running_peak=2 processes_peak=4 vmpeak_kb=739564 elapsed_s=8.9 convert_cpu_s=7.5 left=0 zombies=0
OOM-CORNER case=soffice_real_256 state=render_failed result=failed cpu_s=0.5 exit=1 threads_peak=3 running_peak=1 processes_peak=1 vmpeak_kb=262076 elapsed_s=1.3 left=0 zombies=0
```

(Zeilen gekürzt auf die Kernfelder; die volle Zeile hat alle Felder aus dem Docstring.) Was der Vorlauf andeutet und was nicht:

- Die Zuordnung trennt an den CPU-Sekunden: dasselbe Signal 9 ergibt bei 126,2 CPU-s `render_timeout` und bei 6,8 CPU-s `render_failed`. Ersatzsignal, kein Kernel-OOM.
- Echtes LibreOffice am schwersten zulässigen Dokument braucht 7,5 CPU-s in 8,9 s, mit höchstens 2 laufenden Threads und 4 gleichzeitigen soffice.bin-Prozessen. Das liegt weit unter 124 CPU-s. Ob das in der CI genauso aussieht, zeigt erst der Lauf.
- Unter 256 MiB endet LibreOffice beim Start, einmal mit exit 134 (zweiter Vorlauf) und einmal mit exit 1 (dritter Vorlauf), beide Male `render_failed`.

## Unabhängige Gegenprobe der Probe

Die CPU-Zeit der Probe wurde mit der Shell-Zeitmessung (`time` in bash) geprüft, nicht mit RUSAGE in Python: Ziel 124 mit 4 Kindern ergab real 31,7 s, user 70,2 s und sys 55,7 s, also 125,9 s; die Probe selbst meldete 125,6 s. Rückgabe 137 (SIGKILL) bei `sigkill`, 1 bei `exit`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fall 4 scheiterte an der Seitengrenze statt an LibreOffice**
- **Gefunden in:** Task 2, lokaler Vorlauf
- **Problem:** `docx_with_pages(PAGES=300)` plus 4 Bildseiten ergab 304 Seiten, das Produkt antwortete nach sauberer PDF mit `failed/too_many_pages`, das Gate auf die geschlossene Liste schlug an
- **Fix:** `TEXT_PAGES = MAX_PAGES - CORNER_IMAGES`, eigener Bauer `corner_docx`; Hilfstest prüft 300 Seiten und die Bildgrenzen mit `zipcheck.check_zip` und `imagecheck.check_images`
- **Commit:** 1763843

**2. [Rule 2 - fehlende Messung] Fall 4 hatte bei Erfolg keine CPU-Sekunden**
- **Problem:** `ChildFailed.cpu_s` gibt es nur beim Fehlschlag; das Plan-Muss "cpu_s abgetastet und ausgewiesen" wäre bei review leer geblieben
- **Fix:** `TimedConvert` misst `convert_cpu_s` um den Konvertierungsschritt; Gate, dass der Wert nicht leer ist
- **Commit:** 1763843

**3. [Rule 1] Dokument für Fall 4 an die Grenze der Vorprüfung gelegt**
- **Problem:** 4 x 16 MP Rauschen konvertierten lokal in 5,5 s, die Messung hätte nur ein leichtes Dokument gezeigt
- **Fix:** 4 x 10000 x 10000 als gedrehte Grauverläufe (100 MP Rauschen wäre über der 64-MiB-Grenze je Mitglied), zusammen genau 400 MP
- **Commit:** 1763843

### Abweichungen ohne Code-Folge

- `--collect-only -m container` sammelt die 5 Fälle auch lokal; sie werden beim Lauf durch den Haken in `conftest.py` als "container only" übersprungen (5 skipped), so wie bei allen Containermodulen. "Lokal wird nichts gesammelt" gilt also im Sinn von "lokal läuft nichts".
- Für die Probenfälle sind `threads_peak` und `vmpeak_kb` in der Zeile `-`: die Probe läuft unter dem comm `python` wie der Testprozess, ein comm-Abtaster würde pytest mitzählen. `running_peak` und `processes_peak` kommen dort aus der Prozessgruppe der Probe (GroupSampler).
- Ausführungspanne: ein versehentlicher leerer `python -`-Aufruf am Anfang eines Shell-Befehls hing und wurde per Prozessnummer beendet; keine Wirkung auf Dateien.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche: nur Testcode, `runner/runner.py`, `workers/child.py` und `sandbox/profiles.py` unverändert (`git diff --stat -- backend/src` leer).

## Self-Check: PASSED

- backend/tests/probes/burn_cpu_oom.py: FOUND
- backend/tests/test_oom_corner_helpers.py: FOUND
- backend/tests/test_container_oom_corner.py: FOUND
- cbec277: FOUND
- 1763843: FOUND
