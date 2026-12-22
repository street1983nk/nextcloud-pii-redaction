---
phase: quick-261222-owa
plan: 01
subsystem: sandbox
tags: [groupwatch, procfs, race, logging, pytest, container]
status: complete

requires:
  - phase: 02-26
    provides: "sandbox/groupwatch.py (group_size, watch), die Einhängung in workers/child.py und die Containermessungen l_02_01_*"
provides:
  - "group_size wertet ESRCH am Eintrag des Gruppenführers als Zählung 0 (LEADER_GONE mit Fundstelle im Kern); jeder andere Fehler bleibt Sichtverlust"
  - "Ein Sichtverlust ist ein SightLost mit Ort, Fehlerklasse und errno; die Zeile 'child group not observable' trägt lost_at, exc_type und errno"
  - "Der Bericht eines roten Tests zeigt die Zeilen der Gruppenwache als JSON-Zeile des Produkts (Abschnitt 'group watcher')"
  - "Drei Containermessungen l_02_01_exit_kernel, l_02_01_exit_race und l_02_01_exit_product, noch nie gelaufen"
affects: [02-26, sandbox.yml, jeder Plan mit Kindprozessen]

actuals:
  tokens: 23359
  tasks: 4
  commits: 9
plan_head_before: c984c2180a28a73ee44b2d3bc64a10a7180a844c
plan_head_after: 92e6006d5fddc0e53e83bed6199df38e43c54d44

tech-stack:
  added: []
  patterns:
    - "Ein Fehler, der 'Prozess ist weg' heißt, wird als benannte Menge mit Fundstelle im Kern geführt (LEADER_GONE), und ein Test über die ganze errno-Tabelle hält fest, dass es genau diese sind"
    - "Ein Sichtverlust trägt Ort, Klasse und Nummer seines Fehlers, nie dessen Text: der Text nennt einen Pfad"
    - "Was pytest von einer Logzeile nicht druckt, geht als eigener Berichtsabschnitt in den roten Test"
    - "Eine Kontrolle, die unter ihrer Mutation hängt statt zu scheitern, ist keine: jede Gegenkontrolle mit echter Wache hat eine Zeitgrenze oder ein gesetztes Ende"
    - "Die Reihenfolge zweier Ereignisse der Ereignisschleife legt der Test selbst fest, sonst misst er die Schleife"

key-files:
  created:
    - ".planning/quick/261222-owa-gruppenwache-esrch-beim-lesen-ist-kein-s/FINDINGS.md"
  modified:
    - "backend/src/pii_redaction_backend/sandbox/groupwatch.py"
    - "backend/src/pii_redaction_backend/logs.py"
    - "backend/tests/test_groupwatch.py"
    - "backend/tests/test_child.py"
    - "backend/tests/test_container_groupwatch.py"
    - "backend/tests/conftest.py"
    - "backend/tests/test_logs.py"
    - "backend/tests/test_log_calls.py"

key-decisions:
  - "Die Hypothese der Hauptsitzung trägt: read von /proc/<pid>/stat nach dem Abräumen liefert ESRCH (fs/proc/base.c, proc_single_show, v6.8, v6.12 und v7.0 wörtlich gleich). Unbelegt bleibt bis zum Containerlauf, dass der Fehler der drei Läufe ESRCH war"
  - "Führer weg, Nachkommen leben: es bleibt bei der Zählung 0 ohne Weiterzählen, für ENOENT wie für ESRCH. Ab dem Abräumen hält run_child den Ausgang, sein finally ruft reap_group; der Kill der Wache liefe auf derselben Ereignisschleife und käme nicht früher"
  - "Die Fehlerart reist als Rückgabewert (SightLost statt None), nicht über einen Seitenkanal; die Meldung bleibt ein Literal, die Angabe steht in drei erlaubten Schlüsseln"
  - "Die drei Schlüssellisten bekommen lost_at und errno; die Klasse nutzt das vorhandene exc_type"
  - "Die zwei betroffenen Containertests bleiben unverändert; die schwächere Bedingung in der Kontrolle (d) ist als Befund gemeldet, nicht verschärft, weil hier nicht messbar"
  - "STATE.md bekommt nur die Zeile der Quick-Tabelle; Kopf und Sitzungsfelder gehören der Hauptsitzung"

patterns-established:
  - "Belegter Kernfehler statt Fehlerklasse nach Gefühl: Fundstelle im Kommentar, Gegenprobe über die ganze Tabelle"
  - "Der Containerbeweis eines Wettlaufs hat einen gewissen Teil (Reihenfolge von Hand hergestellt) und einen breiten Teil (viele Kinder, enge Schleife); nur der gewisse wird hart verlangt"

requirements-completed: []
---

# Quick 261222-owa: die Gruppenwache wertet ein fertiges Kind nicht mehr als Sichtverlust

**Ein Kind, das der Server zwischen open und read seines /proc-Eintrags abräumt, zählt jetzt als
"fertig" statt als Sichtverlust; die Logzeile eines echten Sichtverlusts nennt Ort, Fehlerklasse
und errno; der Beweis unter echtem Linux steht als drei Containermessungen bereit und ist noch
nicht gelaufen.**

## Performance

- **Tasks:** 4
- **Files modified:** 9 (8 geändert, 1 neu; dazu Plan und diese Zusammenfassung)
- **Nicht gepusht, nicht gemergt.** Kein Docker, kein WSL.

## Accomplishments

- **Ursache belegt, bevor etwas geändert wurde.** Aus den drei Protokollen: Lauf 50503541045 zeigt
  im Traceback (`child.py:311`) ein Kind mit Exit 0, dessen Erfolg die Antwort der Wache
  überschrieb. Aus dem Kernquelltext, drei Stände, wörtlich: `task = get_pid_task(pid,
  PIDTYPE_PID); if (!task) return -ESRCH;` in `proc_single_show`. Einzelheiten in FINDINGS.md 1
  bis 4.
- **Die Übergabe war in einem Punkt falsch, und das ist jetzt gemessen:** zwei der drei Fälle
  trafen ein kurzes Kind des Profils `precheck`, nicht LibreOffice.
- **Nachstellung rot, dann der Fix.** `4 failed, 93 passed, 6 skipped` auf dem unveränderten
  Produktcode, derselbe Traceback und dieselbe Logzeile wie im Lauf; nach dem Fix `97 passed`.
- **Der Fix ist eine Zeile und eine benannte Menge:** `except LEADER_GONE:` mit `LEADER_GONE =
  (FileNotFoundError, ProcessLookupError)`. Ein Test über die ganze errno-Tabelle hält fest, dass
  genau ENOENT und ESRCH "weg" heißen.
- **Die Logzeile ist lesbar geworden,** im Produkt (drei erlaubte Schlüssel) und im CI-Protokoll
  (Berichtsabschnitt, live belegt).
- **Neun Mutationen, jede rot gesehen** (FINDINGS.md 5, zwei im Endstand wiederholt). Die Mutation M2 hat Kontrollen entlarvt, die
  hingen statt zu scheitern; behoben.

## Task Commits

1. **Aufgabe 1: Ursache belegen**
   - `92e6006` (docs) - FINDINGS.md
2. **Aufgabe 2: Nachstellung rot, dann der Fix**
   - `c31332d` (test) - RED: 4 failed, 93 passed, 6 skipped
   - `3e1c1f5` (fix) - GREEN: 97 passed, 6 skipped
   - `edc8cad` (test) - die Gegenkontrolle scheitert sofort statt zu hängen
3. **Aufgabe 3: Diagnose in der Logzeile**
   - `bd95583` (feat) - SightLost, lost_at, exc_type, errno, drei Schlüssellisten
   - `004c15d` (test) - Berichtsabschnitt in conftest
4. **Aufgabe 4: Containerbeweis vorbereiten**
   - `fd215db` (docs) - Fundstellen gelten für Linux 7.0
   - `8793aa0` (test) - drei Messungen l_02_01_exit_*, Auswertung überall getestet

Dazu `d235575` (docs), der Plan. Ein weiterer docs-Commit trägt diese Zusammenfassung und die Zeile
in STATE.md; er ist in der gemessenen Zahl noch nicht enthalten.

**Gemessen, nicht erzählt:** `git rev-list --count c984c21..92e6006` = 9.

## Die Tore, jedes einzeln

Alle aus `backend/`, Ausgabe in eine Datei, Exit-Code angehängt.

| Tor | Befehl | Ergebnis |
|---|---|---|
| ruff | `uv run --frozen ruff check .` | All checks passed, Exit 0 |
| ruff format | `uv run --frozen ruff format --check .` | 228 files already formatted, Exit 0 |
| ruff, ci und scripts | `uv run --frozen ruff check ../scripts ../ci` | All checks passed, Exit 0 |
| ruff format, ci und scripts | `uv run --frozen ruff format --check ../scripts ../ci` | 36 files already formatted, Exit 0 |
| pyright | `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright` | 0 errors, Exit 0 |
| pyright, Plattform Linux | dasselbe mit `--pythonplatform Linux` | 0 errors, Exit 0 |
| vulture | `uv run --frozen vulture` | keine Ausgabe, Exit 0 |
| check_manifest | `uv run --frozen python ../ci/zoo/check_manifest.py ../ci/zoo --strict` | `entries=23 findings=0 open=6 strict=ja`, Exit 1 (unverändert erwartet) |
| Vollsuite | `uv run --frozen pytest -q -rs -p no:cacheprovider` | 4344 passed, 367 skipped, 3 warnings, Exit 0 |
| Vollsuite ohne Container | dasselbe mit `-m "not container"` | 4344 passed, 127 skipped, 240 deselected, 3 warnings, Exit 0 |

Der zweite pyright-Lauf ist nötig, weil pyright unter Windows den Code hinter einer
`sys.platform == "win32"`-Schranke als unerreichbar überspringt; die neuen Containermessungen
stehen hinter so einer Schranke.

**Abweichung vom Vergleichswert c984c21** (4321 passed, 364 skipped; mit Auswahl 4321 passed, 127
skipped, 237 deselected): plus 23 bestandene Fälle (18 in test_groupwatch.py, 5 in test_child.py)
und plus 3 Containerfälle, die hier übersprungen bzw. abgewählt sind. Sonst nichts.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Die Gegenkontrolle am Aufrufer war von der Ereignisschleife abhängig und hing unter ihrer Mutation**
- **Found during:** Aufgabe 2
- **Issue:** In der ersten Form endete das Kind im selben Augenblick, in dem der Fehler kam. Ob die
  Wache eingriff oder vorher abgebrochen wurde, entschied die Reihenfolge zweier Rückrufe (von vier
  Fällen drei rot, einer grün). Unter der Mutation "PermissionError als weg" hing der Test über die
  Wanduhr des Profils hinaus.
- **Fix:** Der Test legt fest, wann der Server vom Ende erfährt (`_LeaderEntry`, `ends_at`).
- **Files modified:** backend/tests/test_child.py
- **Commit:** c31332d, edc8cad

**2. [Rule 2 - Missing critical] Die Fehlerangabe wäre im CI-Protokoll unsichtbar geblieben**
- **Found during:** Aufgabe 3
- **Issue:** pytest druckt von einer Logzeile nur die Meldung, und die Meldung muss ein Literal
  bleiben (tests/test_log_calls.py). Die drei neuen Schlüssel hätten in einem roten Containerlauf
  nicht dagestanden, der Zweck der Aufgabe wäre verfehlt.
- **Fix:** conftest legt die Zeilen der Wache als JSON-Zeile des Produkts in den Bericht des Tests.
- **Files modified:** backend/tests/conftest.py, backend/tests/test_groupwatch.py
- **Commit:** 004c15d

**3. [Rule 1 - Bug] Zwei Tests der Logform hingen unter der Mutation M2**
- **Found during:** Aufgabe 4, beim Wiederholen der Mutationen im Endstand
- **Fix:** `asyncio.wait_for` mit `ANSWER_S`.
- **Commit:** 8793aa0

### Lagewechsel während der Ausführung

- Die Rückgabe von `group_size` ist jetzt `int | SightLost` statt `int | None`. Vier Tests, die
  `is None` festhielten, verlangen jetzt den benannten Sichtverlust; das ist strenger, nicht
  lockerer. `both_counts` im Containermodul nennt einen Sichtverlust als Wort.
- Der Test der erlaubten Schlüssel heißt jetzt `..._but_the_six_allowed_keys` (vorher three).

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche. Die Zeile eines Sichtverlusts trägt zwei neue Schlüssel; beide sind ein festes
Wort bzw. eine Zahl, und ein Test hält fest, dass der Text des Fehlers (der einen Pfad nennt) weder
den Datensatz noch die JSON-Zeile erreicht.

## Was offen bleibt

1. **Der Beweis unter Linux.** Die drei Containermessungen sind hier nie gelaufen. Was im nächsten
   Lauf zu lesen ist, steht in FINDINGS.md 7.
2. **Ob der Fehler der drei Läufe ESRCH war.** Erst `esrch` größer 0 in `l_02_01_exit_race` oder
   eine neue Zeile mit `errno` belegt es.
3. **Acht Befunde unterwegs,** FINDINGS.md 8, darunter: ENOENT ist nicht eindeutig "weg" (fehlendes
   `/proc`, `hidepid=2`), und die Kontrolle (d) ist schwächer, als sie sich liest.
4. **STATE.md:** nur die Tabellenzeile ist nachgetragen. Kopf, `last_activity` und `stopped_at`
   sind nicht angefasst.

Die drei Warnungen der Vollsuite sind die `CrossFinding`-Warnungen aus
`tests/test_zoo_cross_phase3.py` und gehören nicht zu diesem Quick. Keiner der beiden bekannten
Flackerer (`test_a_fork_handed_to_another_parent_is_counted_and_its_detail_says_so`,
`test_positive_control_three_conversions_really_run_at_once`) ist in den zwei Läufen aufgetreten.

## Self-Check: PASSED

Alle elf genannten Dateien vorhanden, alle neun Commits Vorfahren von HEAD; seit dem Lauf der Tore
(Stand 8793aa0) ist unter backend/, ci/, scripts/ und .github/ nichts mehr geändert worden.
