---
phase: quick-261222-q5o
plan: 01
subsystem: sandbox
tags: [groupwatch, procfs, hidepid, logging, pytest, container]
status: complete

requires:
  - phase: quick-261222-owa
    provides: "SightLost, ESRCH als 'weg', die Containermessungen l_02_01_exit_*, der Berichtsabschnitt der Wache"
provides:
  - "ENOENT am Eintrag des Gruppenführers gilt nur mit dem Beleg des Kerns (Signal 0 an die pid) als 'weg'; sonst Sichtverlust hidden oder probe"
  - "Die Zeile 'child group watch failed' trägt exc_type und errno"
  - "Kontrolle (d) verlangt genau over_limit am Kind soffice; die Messzeile trägt watch_on"
  - "Containermessung l_02_01_exit_hidden, noch nie gelaufen; ein Linux-Test des Kerns für python.yml"
  - "01-SKELETON.md mit der vollen Schlüsselliste (31)"
affects: [02-26, sandbox.yml, python.yml]

actuals:
  tokens: 18318
  tasks: 3
  commits: 9
plan_head_before: 4f02767e9d15012ecb7af49a4f23c8b84965de1c
plan_head_after: ceb1d0712db9a64532dbb6f57583e1023754e2ea

tech-stack:
  added: []
  patterns:
    - "Eine Auskunft, die mehr als eine Ursache haben kann, braucht einen zweiten Zeugen auf einem anderen Weg; der zweite Weg wird nur gegangen, wo der erste mehrdeutig ist"
    - "Was ein Test den Rechner nicht fragen darf, beantwortet eine Vorrichtung für alle Tests des Moduls; ohne Angabe lautet die Antwort so, dass alte Tests ihre Bedeutung behalten"
    - "Eine Kontrolle verlangt das erwartete Urteil am erwarteten Ort, und ihr Richter nennt in jeder Abweichung beides"

key-files:
  created:
    - ".planning/quick/261222-q5o-gruppenwache-enoent-braucht-kernbeleg/FINDINGS.md"
  modified:
    - "backend/src/pii_redaction_backend/sandbox/groupwatch.py"
    - "backend/tests/test_groupwatch.py"
    - "backend/tests/test_child.py"
    - "backend/tests/test_container_groupwatch.py"
    - ".planning/phases/01-zwei-app-ger-st-und-integrationsbeweis/01-SKELETON.md"

key-decisions:
  - "Der zweite Zeuge ist Signal 0 an die pid des Führers, nicht der eigene Eintrag /proc/self/stat: der eigene Eintrag ist immer sichtbar und sagt nichts über den des Führers; Signal 0 braucht kein /proc"
  - "ESRCH am Eintrag bleibt ohne zweite Auskunft 'weg': das sagt nur procfs über eine Aufgabe, die es kannte"
  - "Eine Frage an den Kern, die anders als mit ESRCH scheitert, ist ein eigener Sichtverlust (probe), nie 'weg'"
  - "Für hidepid ist der Fall enger als gedacht: Kinder derselben uid sind nur verborgen, solange sie nicht dumpable sind; der bedingungslose stille Fall ist das fehlende oder falsche /proc"
  - "Kontrolle (d): genau [(soffice, over_limit)], belegt aus dem Code und zwei grünen Läufen; das Kind des Urteils war bisher in keiner Zeile zu sehen"
  - "watch_failed braucht keine neuen Schlüssel; exc_type und errno stehen seit Quick 261222-owa in den drei Listen"

requirements-completed: []
---

# Quick 261222-q5o: ein fehlender /proc-Eintrag heißt nur "weg", wenn der Kern es auch sagt

**Die Gruppenwache zählt ohne /proc nicht mehr still 0, die Zeile "child group watch failed" nennt
ihren Fehler, und die Kontrolle (d) verlangt das Urteil, für das sie gebaut ist. Der Beweis am
echten Kern steht als Containermessung und als Linux-Test bereit und ist noch nicht gelaufen.**

## Accomplishments

- **Das Loch ist belegt und geschlossen.** ENOENT ist die Antwort einer Pfadsuche und kommt auch
  für einen lebenden Führer (FINDINGS.md 1). Die Zählung fragt bei ENOENT den Kern mit Signal 0:
  ESRCH ist 0, "vorhanden" ist Sichtverlust `hidden`, alles andere Sichtverlust `probe`.
- **Der Wettlauf aus Quick 261222-owa ist nicht zurück:** ein abgeräumtes Kind kennt der Kern unter
  seiner pid nicht mehr; zwei Mutationen, die ihn zurückbringen, sind rot.
- **Kosten:** der normale Weg ist unverändert (per Test gehalten), der Zusatz ist ein Systemaufruf
  im Weg des fehlenden Eintrags.
- **Die Zeile `child group watch failed`** trägt Klasse und Nummer ihres Fehlers, nie den Text.
- **Kontrolle (d)** verlangt genau `over_limit` am Kind `soffice`; die Urteile des roten Laufs
  50609170253 bestehen die alte Bedingung und scheitern an der neuen, hier überall getestet.
- **01-SKELETON.md** führt 31 Schlüssel wie `ALLOWED_EXTRA`.

## Task Commits

1. **Aufgabe 1 und 2: ENOENT braucht den Beleg des Kerns**
   - `3d48241` (test) - RED: 10 failed, 114 passed, 6 skipped
   - `a730b4c` (fix) - GREEN: 130 passed, 7 skipped
   - `6594d0e` (test) - Containermessung `l_02_01_exit_hidden`, erwartete Wörter hier gehalten
2. **Aufgabe 3: watch_failed, Kontrolle (d), SKELETON**
   - `3a58be5` (test) - RED: 3 failed, 129 passed, 7 skipped
   - `2986739` (feat) - `exc_type` und `errno` in der Zeile `child group watch failed`
   - `6925c1e` (test) - Kontrolle (d) mit `verdicts`, `sensitivity_problems`, `watch_on`
   - `e2155b0` (docs) - 01-SKELETON.md
   - `ceb1d07` (docs) - FINDINGS.md

Dazu `f0c9ba7` (docs), der Plan. Ein weiterer docs-Commit trägt diese Zusammenfassung und die Zeile
in STATE.md; er ist in der gemessenen Zahl noch nicht enthalten.

**Gemessen, nicht erzählt:** `git rev-list --count 4f02767..ceb1d07` = 9.

Für die Kontrolle (d) gibt es keinen eigenen RED-Commit: der Richter und seine Tests entstehen im
selben Zug. Rot gesehen ist sie über zwei Mutationen und über die Urteile des Laufs 50609170253,
die die alte Bedingung bestehen und an der neuen scheitern.

## Die Tore, jedes einzeln

Alle aus `backend/`, Ausgabe in eine Datei, Exit-Code angehängt.

| Tor | Ergebnis |
|---|---|
| `uv run --frozen ruff check .` | All checks passed, Exit 0 |
| `uv run --frozen ruff format --check .` | 228 files already formatted, Exit 0 |
| `ruff check ../scripts ../ci` und `ruff format --check ../scripts ../ci` | Exit 0 und Exit 0 (36 Dateien) |
| pyright (`PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, Exit 0 |
| pyright mit `--pythonplatform Linux` | 0 errors, Exit 0 |
| vulture | keine Ausgabe, Exit 0 |
| `check_manifest.py ../ci/zoo --strict` | `entries=23 findings=0 open=6 strict=ja`, Exit 1 (unverändert erwartet) |
| Vollsuite `pytest -q -rs -p no:cacheprovider` | 4374 passed, 369 skipped, 3 warnings, Exit 0 |
| Vollsuite mit `-m "not container"` | 4374 passed, 128 skipped, 241 deselected, 3 warnings, Exit 0 |

**Abweichung vom Vergleichswert 4f02767** (4344 passed, 367 skipped; mit Auswahl 4344 passed, 127
skipped, 240 deselected): plus 30 bestandene Fälle (28 in test_groupwatch.py, 2 in test_child.py), plus 1 Containerfall (übersprungen bzw. abgewählt) und plus 1 Linux-Fall (hier übersprungen, läuft in python.yml). Sonst nichts. Die 3 Warnungen sind die vorhandenen CrossFinding-Warnungen; keiner der beiden bekannten Flackerer trat auf.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical] Die Frage an den Kern durfte in keinem Test den Rechner erreichen**
- **Found during:** Aufgabe 2
- **Issue:** Die Tests ersetzen `sys` im Modul durch "linux". Auf Windows wäre `os.kill(pid, 0)`
  dann keine Frage, sondern CTRL_C_EVENT; auf dem Linux-Runner hätte ein nachgebauter Baum den
  echten Kern nach einer zufälligen pid gefragt.
- **Fix:** Der Schalter `_POSIX` liest `os.name`; die Vorrichtung `on_linux` beantwortet die Frage
  für jeden Test des Moduls mit "weg", solange der Test nichts anderes sagt; in test_child.py
  scheitert ein Test, der die Frage auslöst, ohne ihre Antwort zu nennen.
- **Commit:** 3d48241, a730b4c

### Lagewechsel während der Ausführung

- Der Lauf wurde einmal durch ein Nutzungslimit unterbrochen, nach dem roten Commit und mit dem
  uncommitteten Fix. Bei der Wiederaufnahme war der Stand in sich stimmig (130 passed, Lint grün),
  der Fix ist danach als erster Schritt committet worden.
- `LEADER_GONE` gibt es nicht mehr: die zwei Fehler werden jetzt verschieden behandelt, der
  Kommentar mit den Fundstellen steht an derselben Stelle.
- Ein eigener Fehlgriff (`git checkout HEAD -- .planning`) hat die gerade gemachte Änderung an
  01-SKELETON.md verworfen; neu angewendet und abgeglichen. Sonst war dort nichts uncommittet.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche nach außen. Neu ist ein Systemaufruf des Servers, `kill(pid, 0)` an die pid des
eigenen Kindes; Signal 0 wird niemandem zugestellt. Die Zeile `child group watch failed` trägt zwei
Schlüssel mehr, beide ohne Text des Fehlers (per Test gehalten).

## Was offen bleibt

1. **Der Beweis am echten Kern:** `l_02_01_exit_hidden`, die verschärfte Kontrolle (d) und der
   Linux-Test in python.yml sind nie gelaufen. Was zu lesen ist, steht in FINDINGS.md 6.
2. **Vier Befunde unterwegs,** FINDINGS.md 7, darunter: die Zählung überspringt Einträge, die sie
   nicht lesen darf (EPERM unter hidepid=noaccess), und `_kill_group` unterdrückt nur
   ProcessLookupError.
3. **STATE.md:** nur die Tabellenzeile ist nachgetragen.

## Self-Check: PASSED

Alle genannten Dateien vorhanden, alle neun Commits Vorfahren von HEAD; seit dem Lauf der Tore
(Stand 6594d0e) ist unter backend/, ci/, scripts/ und .github/ nichts mehr geändert worden.
