---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 25
subsystem: testing
status: complete
tags: [konstruktionsgold, leseform, d-04-06, gold-nachzug, positivkontrolle, e2, grundlauf]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "reader_marks mit Folgestellen und Umbruchform, Form 2, regold.py (04-24); D-04-06 Weg a (Owner 25.12.2026)"
provides:
  - "build_testset._tolerant_spots: Leseform nach D-04-06 fuer Gold und Fallen ohne exakte Stelle, nur an der Stelle, die Nachbarn und Rahmen erwarten; ReaderMark und Form 2 tragen read_deviations"
  - "run_baseline.gold_entry und trap_entry als ein Lader (auch gate_run); Spanne ist die Lesart an ihrer Stelle; Positivkontrolle verlangt read exakt an start:end; E2-Werte sind Originalwerte und Leseformen"
  - "build_testset.manifest_entries; build_ci_corpus.py schreibt kuenftig Form 2"
  - "regold --write-manifest: Teil ci (Arrays in ci_corpus.json) und Entwicklungsteil (Zaehlungen in testset_manifest.json und local_manifest.json, alte Form gegen gold.v1.jsonl)"
  - "ci_corpus.json mit Gold der Form 2 (203 Goldzeilen, 88 Fallen); lokale gold.jsonl der Form 2 (5216 Goldzeilen) neben gold.v1.jsonl"
  - "04-BASELINE.json neu auf commit fd15946; 04-MEASUREMENTS.json Abschnitt gold_v2_nachzug"
affects: [04-26, 04-27, 04-28]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 ueber den realisierten Diff 1a1d529..d83af7a
# ohne SUMMARY. 396394 Zeichen insgesamt, davon 321687 in den neu geschriebenen JSON-Manifesten
# und Messdateien; Code und Tests allein 74707 Zeichen (18677 Token).
actuals:
  tokens: 99099
  tasks: 3
  commits: 9
plan_head_before: 1a1d52909ae2734ce05189753f6db4c6afdcf208
plan_head_after: d83af7a

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Toleranz nur beim Bau und nur an der erwarteten Stelle: Nachbarprinzip wie place_document, Rahmen je Seite mit der Toleranz von match.py, ohne Rahmen eine feste Reichweite, Gleichstand bleibt offen, gespeichert wird nur, was max_deviations=0 genau dort wiederfindet"
    - "Ein Lader fuer jede Messung: gold_entry nimmt read nur fuer Zeilen mit coords reader mit, damit Grundlauf und Gate-Lauf dieselbe Form lesen"
    - "Ein Nachzug, der ein Manifest schreibt, haelt die alte Form gegen die aufgehobene alte Datei (gold.v1.jsonl) oder rechnet sie aus der Erzeugerstelle der Form 2 zurueck; so bleibt der zweite Lauf ein Abgleich"

key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-25-SUMMARY.md
  modified:
    - ci/corpus/build_testset.py
    - ci/corpus/build_ci_corpus.py
    - ci/corpus/regold.py
    - ci/corpus/ci_corpus.json
    - ci/corpus/testset_manifest.json
    - ci/corpus/local_manifest.json
    - ci/eval/run_baseline.py
    - ci/eval/gate_run.py
    - backend/tests/test_gold_occurrences.py
    - backend/tests/test_eval_baseline.py
    - backend/tests/test_ci_corpus_budget.py
    - backend/tests/test_build_testset.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-BASELINE.json
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json

key-decisions:
  - "D-04-06 Weg a umgesetzt, Weg b entfaellt (Behaviour fuer Weg b nicht gebaut, weil der Owner a gewaehlt hat)"
  - "Leseform je Rahmenseite mit match.allowed_deviations (1 bis 12 Zeichen, sonst 2), ohne Rahmen hoechstens TOLERANT_REACH = 24 Zeichen neben der Erwartung (gemessen: hoechstens 4)"
  - "Die E1-Spanne einer Zeile mit Leseform ist die Lesart an ihrer Stelle (metrics.Span verlangt Laenge gleich end minus start); der Originalwert bleibt text"
  - "Ein schlichtes Leerzeichen in einem Wert bleibt kein Umbruch (Regel U), ist aber seit D-04-06 eine Leseform an der erwarteten Stelle"
  - "local_manifest.json zieht die Zaehlungen des Entwicklungsteils und den sha256 von gold.jsonl mit, holdout_gold_file bleibt; sonst bricht der Test, der beide Manifeste gegeneinander haelt"
---

# Phase 4 Plan 25: Leseform nach D-04-06 und Gold der Form 2 an CI-Korpus und Entwicklungsteil Summary

**Werte, die die Texterkennung anders liest, tragen jetzt ihre exakte Lesart an der vom Rahmen erwarteten Stelle (48 Gold-Einsetzungen und 34 Fallen am Entwicklungsteil). Positivkontrolle und E2 suchen Originalwert und Leseform. CI-Korpus und Entwicklungsteil tragen Gold der Form 2, ohne dass sich eine Datei bewegt hat, und der Grundlauf ist darauf neu belegt.**

## D-04-06, wörtlich aus 04-CONTEXT.md

> **D-04-06 (Owner 25.12.2026, wörtlich: "A"):** Weg a. Das Gold trägt bei einem Wert, den die Texterkennung anders liest, als er eingesetzt wurde, beides: `text` bleibt der eingesetzte Originalwert, `read` ist die exakte Lesart an der vom Rahmen erwarteten Stelle, beim Bau mit dem toleranten Abgleich gefunden und mit der Zahl der Abweichungen vermerkt. Der spätere Abgleich bleibt exakt (max_deviations=0), die Leck-Suche sucht beide Formen und sieht damit auch die Textebene der Scans; die Dokumente bleiben byte-gleich, kein bezahlter Lauf. Umsetzung in Plan 04-25.

## Performance

- **Duration:** rund 75 min Laufzeit dieses Ausführers, mit einer Unterbrechung durch einen Netzabbruch
- **Started:** 2026-12-25T02:50Z (Worktree nach Freigabe auf 1a1d529 neu angelegt)
- **Completed:** 2026-12-25
- **Tasks:** 3 von 3
- **Files modified:** 14

## Accomplishments

- **Task 1:** `_tolerant_spots` vergibt eine tolerante Stelle nur nach den Regeln von place_document. Sie muss frei sein, für sich stehen und mindestens eine Abweichung haben. Sie muss der Erwartung näher liegen als jeder andere Kandidat. Der Rahmen muss je Seite mit der Toleranz von match.py stehen; ohne Rahmen darf sie höchstens 24 Zeichen neben der Erwartung liegen. Und max_deviations=0 muss die Lesart genau dort wiederfinden. Gold und Fallen laufen denselben Weg, das war der offene Punkt der 42 Fallen aus 04-24. run_baseline und gate_run lesen read über einen Lader. Die Positivkontrolle verlangt read exakt an start:end, E2 sucht beide Formen.
- **Task 2:** Die Gold- und Fallen-Arrays in ci_corpus.json haben jetzt Form 2. Neu geschrieben wurden nur gold, traps, gold_spans, gold_counts, origin_counts und der Kopfwert. Ein zweiter Lauf hält die alte Form weiter (aus source_start und source_end zurückgerechnet). Die elf sha256 stehen im Test.
- **Task 3:** Die alte gold.jsonl liegt lokal als gold.v1.jsonl, die neue gold.jsonl hat Form 2. In testset_manifest.json und local_manifest.json haben sich nur die Zählungen der 280 Zeilen des Entwicklungsteils geändert. Die Holdout-Zeilen bleiben per Fingerabdruck fest bis 04-26. 04-BASELINE.json ist neu, der Abschnitt gold_v2_nachzug steht in 04-MEASUREMENTS.json.

## Zahlen

| Größe | CI-Korpus | Entwicklungsteil |
|---|---|---|
| Nachzug | Exit 0, alte Form 11/11 (198 Gold- plus 88 Fallenzeilen), sha256 11/11 | Exit 0, alte Form 280/280 (5040 Gold- plus 2240 Fallenzeilen), sha256 280/280 |
| Goldzeilen alt gegen neu | 198 gegen 203 (5 F1) | 5040 gegen 5216 (176 F1) |
| Einsetzungen verortet | 198 von 198 | 5033 von 5040 (04-24: 4985) |
| Leseformen Gold (Ursache zeichen) | 0 | 48, alle pdf_scan: PERSON 16, SOCIAL_NUMBER 11, IBAN 8, ID_CARD 6, DATE_OF_BIRTH 4, EMAIL 3 |
| Leseformen Fallen | 0 | 34 (04-24: 42 Fallen ohne exakte Stelle) |
| Umbruchform (Regel U, aus 04-24) | 6 | 145 |
| noch unverortet | 0 | 7: fehlt 6 (PERSON 3, IBAN 2, HOUSE_NUMBER 1), zeichen 1 (PERSON); 8 Fallen |
| nur gezählt (F3) | 0 | 29 HOUSE_NUMBER (04-24: 29 plus 3 PERSON) |

Die 3 F2-Folgestellen PERSON aus 04-24 und die 3 nur gezählten kurzen PERSON-Stellen liegen jetzt in Leseformen von Einsetzungen. Gemessen ist das mit dem Erzeuger von 1a1d529 gegen den von 04-25 auf denselben Texten. Daher stehen am Entwicklungsteil 5216 Goldzeilen statt 5219. Abgedeckt bleiben die Stellen trotzdem. Hausnummern bekommen nach Owner-Grundsatz B weiter nie eine Folgestelle.

**Grundlauf (04-BASELINE.json, commit fd15946), alt (22.12., 04-22) gegen neu:**

| | alt | neu |
|---|---|---|
| CI: Spannen / Kontrolle | 198 / 198 von 198 | 203 / 203 von 203 |
| CI: Basislinie Leckrate k = n | 2128 = 2128 | 2157 = 2157 |
| CI: Obergrenze Leckrate k | 0 von 2128 | 0 von 2157 |
| CI: Recall exakt Obergrenze | 198 von 198 | 203 von 203 |
| CI: E2 | 11 leaks, 0 clean, 0 void, 0 Absagen | 11 leaks, 0 clean, 0 void, 0 Absagen |
| Entwicklung: Dokumente / Spannen | 266 / 4788 | 280 / 5216 |
| Entwicklung: Kontrolle | 4788 von 4788 | 5216 von 5216 |
| Entwicklung: Basislinie k = n | 53364 = 53364 | 57399 = 57399 |
| Entwicklung: Obergrenze k | 0 von 53364 | 0 von 57399 |

Dass am Entwicklungsteil 266 statt 280 Dokumente standen, liegt am alten Lauf vom 22.12., der vor dem französischen Teil lief (7 leere Zellen, jetzt 0).

## Mutationsproben (Task 1, an der Arbeitskopie, je Rückstellung per git checkout der Datei)

| Mutation | rote Tests |
|---|---|
| M1 Rahmenprüfung aus | 2 |
| M2 fernster statt nächster Kandidat | 2 |
| M3 Reichweite ohne Rahmen aus | 1 |
| M4 exaktes Wiederfinden aus | 1 |
| M5 Abweichungen nicht vermerkt | 4 |
| M6 Gleichstand nicht offen | 1 |
| M7 E2 ohne Leseform | 2 |
| M8 Positivkontrolle ohne Stelle | 1 |
| M9 Lader ohne Leseform | 6 |
| M10 Spanne ist Wert statt Lesart | 1 |

Die Regeln aus Task 2 und Task 3 hängen an Rot-Commits gegen den vorigen Stand: 3 rote Tests in Task 2, 4 in Task 3.

## Qualitäts-Gates

Alle aus backend/, Ausgabe in Datei, echter Exit-Code:

- ruff check . ../ci ../scripts: Exit 0
- ruff format --check . ../ci ../scripts: Exit 0 (273 Dateien)
- pyright basic (PYRIGHT_PYTHON_FORCE_VERSION=latest): Exit 0, 0 Fehler
- vulture: Exit 0
- Vollsuite (PII_TESTSET_DIR auf leeren Ordner, damit kein Test den lokalen Klartext des Holdouts liest): Exit 0, 4803 passed, 380 skipped, 3 Warnungen (CrossFinding aus test_zoo_cross_phase3.py, bestehend, nicht aus diesem Plan)
- Plan-Verify aller drei Tasks grün. `git diff --quiet -- ci/corpus/ci_corpus`: Exit 0. `grep -c '"form": 2' ci/corpus/ci_corpus.json`: 291. Der Kopfwert gold_spans im CI-Korpus ist 203. `grep -v '^\s*#' ci/eval/run_baseline.py | grep -c '"read"'`: 6. test_the_run_does_no_arithmetic_of_its_own grün. synth.py und TRAP_KINDS sind unverändert.
- Der Dateitest des Entwicklungsteils lief am echten lokalen Gold, `test_the_gold_file_of_each_part_fits_its_rows_of_the_manifest[development]` als einzelne Knoten-ID, damit die Holdout-Ausprägung den Holdout nicht liest: 1 passed.

## Task Commits

1. **Task 1 rot:** `8fec47a` test(04-25)
2. **Task 1 grün:** `a5b203b` feat(04-25)
3. **Task 1 Gleichstand:** `1df0048` test(04-25)
4. **Task 2 rot:** `3e3b8bf` test(04-25)
5. **Task 2 grün und Nachzug:** `6def985` feat(04-25)
6. **Task 3 rot:** `b712c5f` test(04-25)
7. **Task 3 Nachzug:** `fc2947b` feat(04-25)
8. **Task 3 Typ:** `fd15946` fix(04-25)
9. **Task 3 Grundlauf und Messung:** `d83af7a` docs(04-25)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test der Regel U nahm ein Leerzeichen als unverortet an**
- **Found during:** Task 1
- **Issue:** test_u_a_space_at_the_same_place_is_no_line_break verlangte placed False für eine IBAN mit eingeschobenem Leerzeichen. Nach D-04-06 ist das eine Leseform an der erwarteten Stelle.
- **Fix:** Der Test verlangt jetzt wrapped False (Regel U nimmt die Stelle nicht), placed True und read_deviations 1.
- **Commit:** a5b203b

**2. [Rule 3 - Blocking] local_manifest.json musste mitziehen**
- **Found during:** Task 3
- **Issue:** test_the_rights_of_every_row_agree_with_the_manifest_of_the_generator hält gold_spans beider Manifeste je Zeile gleich. local_manifest.py würde zum Neuschreiben auch den Holdout hashen, das ist verboten.
- **Fix:** regold schreibt in local_manifest.json nur die Zählungen des Entwicklungsteils, den Kopfwert und den gemessenen sha256 und die Größe von gold.jsonl. holdout_gold_file bleibt unberührt.
- **Commit:** fc2947b

**3. [Rule 3 - Blocking] Kein Ersetzer in regold.py**
- **Found during:** Task 2
- **Issue:** test_regold_calls_no_writer_and_names_no_guarded_name verbietet einen replace-Aufruf.
- **Fix:** Das Manifest wird ohne Zwischendatei geschrieben. Der Text steht vollständig fest, bevor die Datei aufgeht; die Datei liegt unter git.
- **Commit:** 6def985

**4. [Rule 1 - Bug] pyright: Typ von --out**
- **Found during:** Task 3, Gate
- **Fix:** Die Bedingung beim Schreiben verlangt --out auch für den Typ.
- **Commit:** fd15946

### Auslegungen

- `--commit` des Grundlaufs ist fd15946, der Stand nach dem Nachzug des Entwicklungsteils, und nicht der Stand nach Task 2. Gemessen wird mit den Manifesten aus Task 3, und der Commit soll den gemessenen Stand nennen.
- Den Grundlauf habe ich mit Tesseract im PATH und TESSDATA_PREFIX auf den lokalen Ordner mit deu und eng gefahren. Ohne beides meldete E2 am CI-Korpus 6 Absagen (ocr_engine false beziehungsweise "tesseract cannot load the language deu"). Die Absagen waren mit und ohne Leseformen gleich, sie kommen aus der Umgebung und nicht aus dem Code.
- Weg b gebaut habe ich nicht. Die Behaviour-Punkte für Weg b gelten nur ohne den Owner-Entscheid für a.

## Issues Encountered

- Die Arbeit wurde durch einen Netzabbruch unterbrochen. Danach geprüft: Keine Mutation ist stehen geblieben, keine .orig-Datei liegt herum, alle Quelldateien entsprechen dem Commit.
- Drei versehentlich gestartete interaktive Python-Prozesse dieses Ausführers habe ich beendet. Fremde pytest-Prozesse einer anderen Sitzung habe ich nicht angefasst.

## Known Stubs

Keine.

## Threat Flags

Keine neue Oberfläche außerhalb des Bedrohungsmodells. regold.py schreibt jetzt mit --write-manifest drei Manifeste im Baum (ci_corpus.json, testset_manifest.json, local_manifest.json), nur Zählungen beziehungsweise das Kunstgold des CI-Korpus. Das passiert erst, nachdem alte Form und sha256 gehalten haben (T-04-68). Für den Holdout ist das Schreiben abgewiesen.

## Next Phase Readiness

- **04-26:** Für `regold --part holdout` ist `--write-manifest` heute abgewiesen. 04-26 muss es freigeben und testen, nach dem Muster des Entwicklungsteils mit holdout-gold.v1.jsonl. HOLDOUT_ROWS_BEFORE_GOLD_V2 in test_build_testset.py ist dann bewusst nachzuziehen.
- **Offen für den Messteil mit echten Funden:** Unverortete Zeilen der Form 2 (coords source) stehen in E1 mit Erzeugerkoordinaten neben Zeilen in Lesertext-Koordinaten. Basislinie und Obergrenze berührt das nicht. Ein Lauf mit echten Funden muss diese Zeilen getrennt zählen statt sie als Stelle zu werten: 7 Gold und 8 Fallen am Entwicklungsteil, 0 im CI-Korpus.

## Self-Check: PASSED
