---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 24
subsystem: testing
status: complete
tags: [konstruktionsgold, reader-marks, folgestellen, zeilenumbruch, gold-nachzug, owner-entscheid, g-1, g-2, g-3]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Befunde G-1 bis G-5 gegen das Konstruktionsgold und Owner-Grundsaetze A, B, C (04-20, 04-ANNOTATION.md); Nachbarprinzip je Gold-Eintrag in ci/annotate/merge.py (3cf310c)"
provides:
  - "build_testset.reader_marks: Gold und Fallen in Lesertext-Koordinaten, jede Einsetzung mit place_document aus merge.py verortet, Folgestellen nach F1 (Rahmen), F2 (ab 8 Zeichen), F3 (kurz und Hausnummer nur gezaehlt), Ausschluss A, Namensformen N, Umbruchform U"
  - "Goldzeilen der Form 2 (_gold_lines_v2): form 2, coords reader oder source, placed, start/end im Lesertext, text, read, occurrence, source_start/source_end, rule; der Bau (_one) schreibt kuenftig Form 2"
  - "merge.gold_in_text uebernimmt coords reader ohne Neuverortung und prueft read exakt nach; Zeilen ohne coords gehen den Weg aus 04-20"
  - "ci/corpus/regold.py: Gold-Nachzug ohne Neubau mit Abgleich der alten Form, sha256 vor und nach dem Lauf, Register vor dem ersten Holdout-Lesen"
  - "04-MEASUREMENTS.json Abschnitt gold_v2_messung (Entwicklungsteil und CI-Korpus)"
  - "D-04-06 in 04-CONTEXT.md: Owner waehlt fuer G-3 Weg a (Originalwert und Leseform)"
affects: [04-21, 04-25, 04-26, 04-27, 04-28]

# Actuals (#2632), gleiche Skala wie estimateTokens (chars/4 ueber den realisierten Diff 1ab4437..9bd162a, 92569 Zeichen ohne SUMMARY).
actuals:
  tokens: 23142
  tasks: 3
  commits: 6
plan_head_before: 1ab44371e12e3a346064589c1076a3e6e52fd2a8
plan_head_after: 9bd162abd11b91fe2f78d285d776747c892b3be6

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Ein Regelsatz fuer das Gold, und der steht im Erzeuger; Nachzug und Zusammenfuehrung laden ihn ueber den Pfad statt ihn nachzubauen"
    - "Ein Rahmen wird nur auf Buchstaben und Ziffern verglichen, weil die Texterkennung Satzzeichen und Leerraum anders setzt"
    - "Ein Wert ueber einem Zeilenumbruch traegt seine Leseform; er gilt nur, wenn find_spans mit max_deviations=0 ihn genau dort wiederfindet"
    - "Ein Nachzug ohne Neubau haelt die alte Form Byte fuer Byte und den sha256 jeder Datei vor und nach dem Lauf"

key-files:
  created:
    - ci/corpus/regold.py
    - backend/tests/test_gold_occurrences.py
  modified:
    - ci/corpus/build_testset.py
    - ci/annotate/merge.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-CONTEXT.md

key-decisions:
  - "D-04-06 (Owner 25.12.2026, woertlich 'A'): G-3 Weg a, Gold traegt Originalwert und Leseform; Frage vor der Messung und in Kurzform gestellt, die Messung stellt die Wahl nicht in Frage (55 statt 54 betroffene Werte, alle pdf_scan)"
  - "Hausnummern bekommen nie eine Folgestelle, auch nicht im Rahmen (Owner-Grundsatz B und Behaviour F1); die Formulierung der must_haves, die Rahmen-Folgestellen fuer Hausnummern zuliesse, ist damit enger ausgelegt"
  - "Rahmenvergleich nur ueber Buchstaben und Ziffern nach match.normalise: die Texterkennung liest den Mittelpunkt der Kopfzeile als Bindestrich (gemessen an ci-de-pdf_scan-urteil)"
  - "Ausschluss A schliesst auch Stellen aus, die nur durch Leerraum von einer Falle getrennt sind, und fuer eine nicht exakt verortete Falle ihre tolerant gefundenen Stellen"
  - "merge.gold_in_text prueft read gegen den Lesertext mit Gleichheit Zeichen fuer Zeichen statt mit normalise; das ist strenger und haelt merge.py bei der Standardbibliothek"
---

# Phase 4 Plan 24: Folgestellen und Umbruchform im Konstruktionsgold Summary

**Der Erzeuger fuehrt jetzt jedes Vorkommen eines Gold-Werts als eigene Spanne in Lesertext-Koordinaten (Kopfzeile je Seite, Kopfteil-Varianten), verortet 145 Werte ueber einem Zeilenumbruch exakt und belegt mit regold.py am Entwicklungsteil und CI-Korpus, dass kein Entwurf und keine Datei sich bewegt hat; der Owner hat G-3 mit Weg a entschieden.**

## Performance

- **Duration:** rund 23 min Laufzeit dieses Ausfuehrers (Start nach dem Laden des Kontexts)
- **Started:** 2026-12-25T02:18:55Z
- **Completed:** 2026-12-25
- **Tasks:** 3 von 3
- **Files modified:** 6

## Accomplishments

- Task 1 (Tracer): Die Kopfzeile auf Seite 2 von ci-de-pdf_scan-urteil (gemessene Seitenzahl 2) ist eine eigene Gold-Stelle, entsteht im Erzeuger, steht in Lesertext-Koordinaten und wird von merge.py ohne Neuverortung uebernommen. Der Entwurf jeder CI-Datei gleicht ci_corpus.json Feld fuer Feld.
- Task 2: Alle Regeln (F1, F2, F3, A, N, U) fuer alle vier Formate, Bau in Form 2, ci/corpus/regold.py. Nachzug ueber Entwicklungsteil und CI-Korpus mit Exit 0: alte Form 280/280 Dokumente (5040 Gold- plus 2240 Fallenzeilen) und 11/11 (198 plus 88) gleich, sha256 280/280 und 11/11 vor und nach dem Lauf.
- Task 3: D-04-06 woertlich mit Datum in 04-CONTEXT.md.

## Messung (04-MEASUREMENTS.json, gold_v2_messung)

| Groesse | Entwicklungsteil | CI-Korpus | Planer |
|---|---|---|---|
| Zeilen der Form 2 (Gold) | 5219 | 203 | |
| weitere Stellen markiert | 179 PERSON (F1 docx 70, F1 pdf_scan 106, F2 pdf_scan 3) | 5 PERSON (F1) | 182 PERSON, 5 im CI |
| weitere Stellen nur gezaehlt (F3) | 29 HOUSE_NUMBER, 3 PERSON | 0 | 50 HOUSE_NUMBER |
| weitere CITY-Stellen | 0 (alle in Fallen, Ausschluss A) | 0 | 18 |
| Werte ueber Zeilenumbruch (U) | 145: PERSON 89, SOCIAL_NUMBER 56; pdf_text 70, pdf_scan 75 | 6 | 145 |
| unverortet, Ursache zeichen | 46: PERSON 14, SOCIAL_NUMBER 11, IBAN 8, ID_CARD 6, DATE_OF_BIRTH 4, EMAIL 3 | 0 | 54 nur tolerant |
| unverortet, Ursache fehlt | 9: PERSON 6, IBAN 2, HOUSE_NUMBER 1 | 0 | |
| Fallen verortet / offen | 2198 / 42 | 88 / 0 | |

Alle 55 unverorteten Einsetzungen liegen in pdf_scan. zeichen plus fehlt ohne die bekannte Hausnummer aus 04-20 ("40" als "AO") ergibt genau die 54 der Planer-Messung in denselben Kategorien. Die Leseform dieser Stellen ist Inhalt von 04-25 (D-04-06).

## Mutationsproben (an der Arbeitskopie, nicht committet)

| Mutation | rote Tests in test_gold_occurrences.py (40) |
|---|---|
| F1 aus | 7 |
| F2 aus | 3 |
| F3 aufgehoben (kurze Werte ueberall) | 2 |
| A aus (Fallen nicht ausgeschlossen) | 2 |
| vergebene Gold-Stelle frei | 13 |
| N aus | 2 |
| U aus | 3 |
| Hausnummer wiederholt | 1 |
| Abgleich der alten Form aus (regold.py) | 1 |

## Qualitaets-Gates

Alle aus backend/, Ausgabe in Datei, echter Exit-Code:

- ruff check . ../ci ../scripts: Exit 0
- ruff format --check . ../ci ../scripts: Exit 0 (273 Dateien)
- pyright basic (PYRIGHT_PYTHON_FORCE_VERSION=latest): Exit 0, 0 Fehler
- vulture: Exit 0
- Vollsuite (PII_TESTSET_DIR auf leeren Ordner, damit kein Test den Holdout liest): Exit 0, 4782 passed, 373 skipped, 3 Warnungen (CrossFinding aus test_zoo_cross_phase3.py, bestehend, nicht aus diesem Plan)
- Plan-Verify Task 1 und Task 2 gruen; test_synth_traps_carry_every_kind_of_the_plan gruen, git diff ci/corpus/synth.py leer, git status ci/corpus/ci_corpus leer

## Task Commits

1. **Task 1 rot:** `7d726a0` test(04-24)
2. **Task 1 gruen:** `3e7661d` feat(04-24)
3. **Task 2 rot:** `18395f8` test(04-24)
4. **Task 2 gruen:** `8b1da31` feat(04-24)
5. **Task 2 Messung:** `01274dc` docs(04-24)
6. **Task 3 D-04-06:** `9bd162a` docs(04-24)

## Decisions Made

Siehe key-decisions oben. Kern: D-04-06 Weg a, Hausnummer nie wiederholt, Rahmen nur ueber Buchstaben und Ziffern.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Testmeldung zeigte Werte des Entwurfs**
- **Found during:** Task 1
- **Issue:** Eine Zusicherung `len(placed) > len(ci_draft(...).gold)` liess pytest den ganzen Entwurf samt Werten ausgeben (T-04-21).
- **Fix:** Zaehlung vorher in eine Zahl; im Nachzug-Test ebenso `hits`-Variablen statt Ausdruecken mit Wertlisten. Die Hygienesuche prueft nur Werte ab sechs Zeichen, weil eine Hausnummer "33" in jeder Zaehlung stuende.
- **Files modified:** backend/tests/test_gold_occurrences.py
- **Commit:** 3e7661d, 8b1da31

**2. [Rule 3 - Blocking] Mehrfacher Leerraum vor einem Umbruch**
- **Found during:** Task 1 (Messung am CI-Korpus)
- **Issue:** pdfminer setzt vor einen Umbruch ein Leerzeichen ("Celine \nFavre"); der exakte Abgleich fand solche Namen, Saetze und Kennziffern nicht.
- **Fix:** Regel U deckt auch ein Leerzeichen des Werts ab, das im Lesertext ein Umbruch mit Leerraum davor und danach ist; ein schlichtes Leerzeichen an einer Fuge ohne Leerzeichen bleibt kein Umbruch (Gegenkontrolle).
- **Files modified:** ci/corpus/build_testset.py
- **Commit:** 8b1da31

**3. [Rule 2 - Kritisch] Vollsuite ohne Holdout**
- **Found during:** Gates
- **Issue:** Zwei bestehende Tests lesen, wenn der lokale Testsatz da ist, auch holdout-plain/holdout-gold.jsonl. Der Auftrag verbietet das Oeffnen von Holdout-Inhalten in diesem Plan.
- **Fix:** Vollsuite und Plan-Verify mit PII_TESTSET_DIR auf einen leeren Ordner; diese Tests ueberspringen dann, wie in CI.
- **Files modified:** keine
- **Commit:** keiner

### Auslegungen

- Hausnummern: siehe key-decisions; Owner-Grundsatz B geht vor der weiteren Formulierung der must_haves.
- Namensformen N, die nicht selbst eingesetzt sind (Nachname der zweiten Person, Initialen der ersten und dritten), haengen an der Einsetzung des vollen Namens derselben Person (source_start), rule N. Am Entwicklungsteil entstand keine solche Zeile.
- regold.py hat ueber die Befehlszeile hinaus vier Schluesselwort-Naehte fuer Tests (manifest, draft_of, register, archive_sha256); die Befehlszeile ist die des Plans.
- Der Teil ci schreibt in 04-24 nichts in ci_corpus.json; --out nur ausserhalb des Baums.

## Issues Encountered

Keine offenen; der Holdout wurde nicht gelesen, auch nicht zum Hashen.

## Known Stubs

Keine.

## Threat Flags

Keine neue Oberflaeche ausserhalb des Bedrohungsmodells: regold.py liest nur, schreibt hoechstens --out ausserhalb des Baums und haengt beim Teil holdout eine Registerzeile an (T-04-64, T-04-65 belegt).

## Next Phase Readiness

- 04-25: Leseform nach D-04-06 (tolerant an der vom Rahmen erwarteten Stelle, Abweichungen vermerkt), neue Gold-Arrays in ci_corpus.json, Gold des Entwicklungsteils mit regold.py --out schreiben.
- 04-26: Holdout-Nachzug mit --part holdout --reason, neues Siegel und Pin.

## Self-Check: PASSED

- Dateien vorhanden: ci/corpus/regold.py, backend/tests/test_gold_occurrences.py, 04-24-SUMMARY.md
- Commits vorhanden: 7d726a0, 3e7661d, 18395f8, 8b1da31, 01274dc, 9bd162a
