---
phase: quick-261222-owa
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - backend/src/pii_redaction_backend/sandbox/groupwatch.py
  - backend/src/pii_redaction_backend/logs.py
  - backend/tests/test_groupwatch.py
  - backend/tests/test_child.py
  - backend/tests/test_logs.py
  - backend/tests/test_log_calls.py
  - backend/tests/conftest.py
  - backend/tests/test_container_groupwatch.py
  - .planning/quick/261222-owa-gruppenwache-esrch-beim-lesen-ist-kein-s/FINDINGS.md
autonomous: true
requirements: []
user_setup: []

must_haves:
  truths:
    - "Die Ursache ist belegt, bevor etwas geändert wird: aus den drei roten Läufen (51004526138, 50609170253, 50503541045) steht da, welches Kind lief und wie es endete, und aus dem Kernquelltext steht da, welcher Fehler beim Lesen von /proc/<pid>/stat eines abgeräumten Prozesses kommt, getrennt nach open und read, mit Datei, Zeile und Wortlaut"
    - "Die Nachstellung ist auf dem unveränderten Produktcode ROT, Befehl und Ausgabe stehen in FINDINGS.md: group_size wertet den belegten Fehler als Sichtverlust, watch tötet die Gruppe, und run_child macht aus einem mit 0 beendeten Kind ein ChildFailed(-9)"
    - "Nach dem Fix ist nur der belegte Fall 'Prozess ist weg' die ehrliche Zählung 0; jeder andere OSError am Eintrag des Führers und jeder Fehler der Auflistung bleibt Sichtverlust, die Gruppe wird getötet. Eine Mutation, die einen echten Sichtverlust als 'weg' wertet, macht einen Test rot"
    - "Der Fall 'Führer weg, Nachkommen leben' ist entschieden und im Docstring begründet"
    - "Die Logzeile 'child group not observable' nennt, wo die Sicht verloren ging und an welchem Fehler (Klasse und errno), ohne Pfad; die drei Listen der erlaubten Schlüssel sind mitgezogen, und im CI-Protokoll eines roten Tests steht die Angabe lesbar"
    - "Ein containermarkierter Test stellt den Wettlauf unter echtem Linux nach (deterministisch am Kern und statistisch mit vielen kurzen Kindern), mit festem Zeit- und Mengenbudget, ohne Skip im Container, mit Messzeile AR-MEASURE und record_measurement"
    - "Die zwei betroffenen Containertests bleiben unverändert streng; keine Assertion gelockert, kein Fall gestrichen, keine Zeitgrenze angehoben"
    - "Was dieser Rechner nicht messen kann (kein Docker, kein Linux), steht als aufgeschobene Messung mit den genau zu lesenden Zeilen da; der Plan endet vor dem Push"
  artifacts:
    - path: "backend/src/pii_redaction_backend/sandbox/groupwatch.py"
      provides: "group_size wertet ESRCH am Führer als Zählung 0 und nennt bei Sichtverlust Ort und Fehler"
    - path: "backend/tests/test_container_groupwatch.py"
      provides: "Containerbeweis des Wettlaufs, drei Messzeilen l_02_01_exit_*"
---

<objective>
"Sandbox and network proof" ist auf main in drei Läufen in vier Tagen an derselben Logzeile rot
geworden: `ERROR pii_redaction_backend.sandbox.groupwatch:groupwatch.py:186 child group not
observable`, jedes Mal in einem anderen Test. Verdacht der Hauptsitzung (unbelegt, nur aus dem Code
gelesen): `group_size()` liest zuerst `/proc/<pgid>/stat` des Gruppenführers und wertet nur
FileNotFoundError als "Kind ist fertig"; endet der Führer zwischen open() und read(), kommt ESRCH
(ProcessLookupError), und ein normal beendetes Kind gilt als Sichtverlust. Folge für den Nutzer:
ein sporadisch gescheiterter Auftrag, obwohl das Kind fertig war.

Dieser Quick belegt erst die Ursache, stellt sie dann rot nach, behebt sie so klein und so streng
wie möglich, macht die Logzeile für einen vierten Fall lesbar und bereitet den Beweis unter echtem
Linux vor. Trägt der Beleg die Hypothese nicht, endet der Quick nach Aufgabe 1 mit einem Bericht.
</objective>

<context>
- Wache: backend/src/pii_redaction_backend/sandbox/groupwatch.py (Plan 02-26, L-02-01, T-02-05)
- Aufrufer: backend/src/pii_redaction_backend/workers/child.py, `_run_child`
- Tests: backend/tests/test_groupwatch.py, test_child.py (überall), test_container_groupwatch.py
  und test_container_ar_risks.py (nur im Abbild)
- Logregeln: logs.py (ALLOWED_EXTRA), tests/test_log_calls.py (Meldung ist ein Literal, kein
  exc_info), tests/test_logs.py
</context>

<tasks>

<task type="auto">
<name>Aufgabe 1: Ursache belegen</name>
<action>
Die drei Protokolle je einmal holen (`gh run view <id> --log-failed` in eine Datei) und lesen:
welches Kind lief, wie es endete, ob das Urteil der Wache ein fertiges Kind überschreibt.
Kernquelltext (fs/proc/base.c, kernel/exit.c, kernel/pid.c) und CPython (Objects/exceptions.c) als
Primärquelle lesen und mit Stelle und Wortlaut zitieren. Weitere Fehlerarten derselben Bedeutung
und echte Sichtverlust-Fehler benennen. Ergebnis nach FINDINGS.md.
</action>
<done>Die Hypothese ist bestätigt oder widerlegt; bei "widerlegt" endet der Quick hier.</done>
</task>

<task type="auto" tdd="true">
<name>Aufgabe 2: Nachstellung rot, dann der Fix</name>
<action>
Rote Tests über den einspeisbaren Leser: group_size und watch mit einem Führer, der beim Lesen mit
dem belegten Fehler verschwindet; run_child mit einem Kind, das mit 0 endet, während die Zählung
den Fehler trifft. Dazu Gegenkontrollen: jeder andere OSError bleibt Sichtverlust. Commit der
Tests, rote Ausgabe festhalten. Dann der Fix in group_size und die Docstrings, eigener Commit.
Mutationen: der neue Fall wieder Sichtverlust; ein echter Sichtverlust als "weg".
</action>
<done>Rot vorher, grün nachher, beide Mutationen gefangen.</done>
</task>

<task type="auto">
<name>Aufgabe 3: Diagnose in der Logzeile</name>
<action>
Die Zählung nennt bei Sichtverlust Ort (Führer oder Auflistung), Fehlerklasse und errno; watch
schreibt sie als erlaubte Schlüssel in die vorhandene Zeile, die Meldung bleibt ein Literal. Die
drei Schlüssellisten und die Tests der Logform mitziehen. Im CI-Protokoll zeigt pytest nur die
Meldung, also bekommt der Bericht eines roten Tests die JSON-Zeile des Produkts als eigenen
Abschnitt. Mutation: die Zeile verliert die Fehlerart.
</action>
<done>Ein vierter Fall ist aus dem Protokoll allein lesbar.</done>
</task>

<task type="auto">
<name>Aufgabe 4: Containerbeweis vorbereiten</name>
<action>
In tests/test_container_groupwatch.py drei Messungen mit festem Budget: (1) der Kern selbst, an
einem Kind, dessen Ende der Test steuert (open vor dem Abräumen, read danach; Zombie; open nach
dem Abräumen) und dieselbe Lage durch group_size und watch hindurch; (2) viele kurze Kinder, die
Zählung des Produkts in enger Schleife, nie Sichtverlust, Zählung der Fehlerarten; (3) dasselbe
durch run_child. Die Auswertelogik als Helfer, hier überall getestet. Läuft erst mit dem nächsten
Push.
</action>
<done>Die aufgeschobene Messung steht mit den zu lesenden Zeilen in FINDINGS.md.</done>
</task>

</tasks>

<verification>
ruff (Vollsatz, auch ../ci), ruff format --check, pyright (PYRIGHT_PYTHON_FORCE_VERSION=latest),
vulture, check_manifest ../ci/zoo --strict (entries=23 findings=0 open=6, Exit 1), Vollsuite mit
und ohne -m "not container"; Ausgaben in Dateien, echte Exit-Codes. Vergleichswert c984c21: 4321
passed, 364 skipped; mit Auswahl 4321 passed, 127 skipped, 237 deselected.
</verification>

<success_criteria>
Kein Push, kein Merge. Kein Docker lokal. Keine gelockerte Assertion. Jede neue Kontrolle einmal
rot gesehen. Der Rest, den nur Linux belegen kann, ist benannt.
</success_criteria>

<output>
261222-owa-SUMMARY.md und FINDINGS.md in diesem Ordner, eine Zeile in der Quick-Tabelle von STATE.md.
</output>
