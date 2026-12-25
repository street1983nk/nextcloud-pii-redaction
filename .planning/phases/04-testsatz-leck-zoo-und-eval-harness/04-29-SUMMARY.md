---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 29
subsystem: testing
status: complete
tags: [holdout, t-04-14, audit-hook, testsuite, entwicklungsteil]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Getrennter Holdout (04-19), Gold der Form 2 mit gold.v1.jsonl (04-25), T-04-14 und Abhilfe (1) in 04-SECURITY.md"
provides:
  - "Laufzeitsperre der Testsitzung über den Klartext-Ordner des Holdouts (conftest.py, HoldoutLocked, Audit-Hook)"
  - "test_holdout_lock.py mit Positivkontrolle, Gegenkontrolle und Pflicht der aktiven Sperre"
  - "Alle Leser von test_build_testset.py und test_build_testset_multilingual.py nur über den Entwicklungsteil"
  - "Beweislauf gegen eine Kopie des echten Entwicklungsteils mit Köder-Ordner: 0 Sperrfehler, Mutationsprobe rot mit Sperrfehler"
affects: [04-31, 04-32, 04-33, 04-36]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 über den realisierten Diff
# d4867ed..cc2f207 ohne dieses SUMMARY (25658 Zeichen).
actuals:
  tokens: 6400
  tasks: 3
  commits: 4
plan_head_before: d4867ed55508bbab1832873c4f3b46be21d4697e
plan_head_after: cc2f20706f052aa827a82da3de594b9d27935ddf

tech-stack:
  added: []
  patterns:
    - "Sperre über sys.addaudithook nur für die Sitzung, Ereignisname zuerst geprüft, Pfad mit normcase und realpath"
    - "Ordnername der Sperre aus seal_holdout.PLAIN, erst in pytest_sessionstart geladen, nie beim Import"
    - "Positivkontrolle ohne Berührung des echten Holdouts: Ziel ist ein nicht vorhandener Eintrag, ein Ausfall der Sperre endet in FileNotFoundError"

key-files:
  created:
    - backend/tests/test_holdout_lock.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-29-SUMMARY.md
  modified:
    - backend/tests/conftest.py
    - backend/tests/test_build_testset.py
    - backend/tests/test_build_testset_multilingual.py

key-decisions:
  - "Owner 25.12.2026, Sammelfrage der Hauptsitzung \"Gibst du die vier Punkte frei?\", Antwort wörtlich \"Ja\": Beweislauf der umgestellten Tests gegen eine KOPIE des Entwicklungsteils mit Köder-Ordner an der Stelle des Holdouts freigegeben"
  - "Die Sperre deckt open, os.listdir, os.scandir, glob.glob (beide Formen) und pathlib.Path.glob/rglob; ein Kindprozess eines Tests hat keinen Hook, dort bleiben die Leser die erste Linie"
  - "Fehlt ci/ (Abbild), bleibt die Sperre aus und nennt den Grund; außerhalb des Abbilds wird test_holdout_lock.py dann rot"
---

# Phase 4 Plan 29: Laufzeitsperre über den versiegelten Holdout und Leser nur des Entwicklungsteils Summary

**Kein Test liest mehr den Klartext oder das Gold des Holdouts: alle Leser der beiden Testsatz-Module nehmen nur den Entwicklungsteil, und ein Audit-Hook der Testsitzung weist jedes Öffnen, Auflisten und Globben unter dem Klartext-Ordner ab, bevor das Betriebssystem den Pfad sieht. Gegen eine Kopie des echten Entwicklungsteils mit Köder an der Stelle des Holdouts liefen die umgestellten Module (181 passed, 0 skipped) und die Vollsuite (4878 passed, 79 skipped) ohne einen Sperrfehler; der alte Leser löst ihn aus.**

## Owner-Freigabe (wörtlich)

25.12.2026, Sammelfrage der Hauptsitzung "Gibst du die vier Punkte frei?", Antwort wörtlich "Ja". Punkt 1 lautet: "04-29 T3: Beweislauf der umgestellten Tests gegen eine KOPIE des Entwicklungsteils (documents/, gold.jsonl, gold.v1.jsonl aus C:\Users\Student\pii-testset) mit einem Köder-Ordner an der Stelle des Holdouts; der echte Holdout (holdout-plain) wird nicht berührt, nicht kopiert, nicht gelesen. Freigegeben."

## Performance

- **Dauer:** etwa 10:30Z bis 11:20Z (Grundlauf der Vollsuite vorab 6 min 32 s)
- **Tasks:** 3 von 3
- **Geänderte Dateien:** 4 (conftest.py, test_holdout_lock.py neu, test_build_testset.py, test_build_testset_multilingual.py)

## Task 1: Laufzeitsperre mit Positivkontrolle, erster Leser umgestellt

- Rot (767c3ce): test_holdout_lock.py mit sechs Fällen (fünf Funktionen, eine parametrisiert) und der Lesertest `test_the_gold_reader_takes_only_the_gold_of_the_development_part`: 7 failed, Exit 1 (Datei 0429_t1_red.txt). Gründe: fehlende Attribute der Sperre in conftest (6) und der alte Leser nimmt die Holdout-Golddatei mit (1).
- Grün (9309e9f): `install_holdout_lock` in `pytest_sessionstart`, Ordnername aus `ci_module("eval/seal_holdout").PLAIN`, gesperrt sind `REPO_ROOT.parent / "pii-testset" / PLAIN` und `PII_TESTSET_DIR / PLAIN` zum Sitzungsstart. Fehler `HoldoutLocked(PermissionError)`, Meldung nennt nur den Ordner und T-04-14. `_gold_lines` liest nur gold.jsonl, der Test der Manifestnamen rechnet gegen `rows_of("development")`; der Docstring nennt Siegeln, Wiederherstellungsprobe (04-32, 04-33) und Gate-Lauf als die Stellen, die den Holdout prüfen.
- Plan-Verify (test_holdout_lock, test_build_testset, test_collection_reads_no_files, leerer PII_TESTSET_DIR): 71 passed, 5 skipped, Exit 0.
- Mutationsprobe der Sperre (Hook nicht installiert, Rückstellung über Sicherungskopie, sha256 gleich): 4 failed, 2 passed; die vier roten enden in FileNotFoundError, also ohne Lesen.
- `grep -c "addaudithook" backend/tests/conftest.py`: 1 vorher, 5 nachher.

## Task 2: alle übrigen Leser

- Rot (2315f73): vier Fälle (Ort nur in documents/ und nur Teil development, PART_GOLD nur development, gold_records nur Entwicklungsteil, Leser der alten Form): 4 failed, Exit 1.
- Grün (cc2f207): `_located` verlangt den Teil development; der Größen- und Hashtest iteriert über `rows_of("development")` und zählt genau deren Zahl; `PART_GOLD = {"development": ("gold.jsonl",)}`; `gold_records` nur gold.jsonl; neues `old_form_records` liest gold.v1.jsonl, sonst gold.jsonl; der deutsche Regressionsvergleich verlangt `checked == len(deutsche Entwicklungszeilen)` statt `>= 200`; der Sprachtest rechnet `wanted` nur über Entwicklungszeilen.
- Plan-Verify (beide Module und test_holdout_lock, leerer Ordner): 171 passed, 10 skipped, Exit 0.
- Abnahme-Greps: `holdout-plain` 0 und 0, `holdout-gold` 0 und 0, `checked >= 200` 0.

### Suche nach weiteren Lesern (backend/tests, Trefferzahl je Muster)

| Muster | Treffer | Befund |
|---|---|---|
| `_testset_dir` | 4 | nur test_build_testset.py, umgestellt |
| `set_folder` | 4 | nur test_build_testset_multilingual.py, umgestellt |
| `PII_TESTSET_DIR` | 12 | conftest (Sperre), test_holdout_lock, beide Module (Leser und tmp-Tests) |
| `pii-testset` | 5 | conftest, test_holdout_lock, beide Leser, `outside_repository` in test_build_testset.py:565 (nur Pfadprüfung) |
| `DEFAULT_OUTDIR` | 1 | test_ci_corpus_sources.py:311, Ordner der öffentlichen Quellen, nur Pfadvergleich |
| `\.locate\(` | 7 | nur `index.locate` des Positionsindex, nicht seal_holdout |
| `gold_lines\(` | 6 | test_gold_occurrences.py `module._gold_lines(made)` (Entwurf im Speicher) und die Leser oben |
| `\.separate\(` | 0 | kein Aufruf |
| `local_manifest` | 13 | Lesen des Repo-Manifests ci/corpus/local_manifest.json oder tmp-Kopien |
| `regold().main` und `.main(` | 261 | jeder regold-Aufruf mit `--part ci` oder `--testset` unter tmp_path (geprüft Zeilen 818 bis 1249); seal_holdout.main nur mit `--testset` unter tmp_path |
| `holdout-plain` | 19 | test_ci_annotate, test_ci_corpus_budget, test_gold_occurrences, test_remerge: Pfadtexte in Manifestzeilen oder tmp-Testsätze; test_holdout_seal über `tool.PLAIN` unter tmp |
| `holdout-gold` | 14 | test_gold_occurrences.py, alles unter `prepared_testset(tmp_path)` |
| `\.PLAIN\b` | 8 | tmp-Testsätze in test_holdout_seal, test_build_testset, test_build_testset_multilingual, conftest |

Ergebnis: kein weiterer Test liest den echten Holdout.

## Task 3: Beweislauf mit Köder, Mutationsprobe

- Vorbedingung: Owner-Freigabe oben (Punkt 1). Erfüllt.
- Kopie `C:\Users\Student\pii-testset-dev-04-29` über ein Skript im Scratchpad: Quellordner documents/ hat 281 Einträge, davon 280 Dokumente und eine Markerdatei `.claude-active` (2 Byte, Inhalt "1"); die 280 Namen sind genau die Entwicklungszeilen des Manifests. Kopiert: 280 Dokumente, gold.jsonl, gold.v1.jsonl. Aus holdout-plain/ des echten Testsatzes wurde nichts gelesen, gelistet oder kopiert. Köder-Ordner holdout-plain/ mit `holdout-gold.jsonl`, `holdout-gold.v1.jsonl` und `de-hol-docx-bescheid-01.docx`, Inhalt je "Koeder, kein Holdout".
- Umgestellte Module gegen die Kopie (mit `PII_CORPUS_PUBLIC_DIR` auf den öffentlichen Quellen, damit der deutsche Regressionsvergleich läuft): **181 passed, 0 skipped, Exit 0**, 30 s; `HoldoutLocked` in der Ausgabe: 0 Treffer.
- Vollsuite ohne Containermarker gegen die Kopie: **4878 passed, 79 skipped, 296 deselected, Exit 0**, 382 s; `HoldoutLocked`: 0 Treffer. Skips der umgestellten Module nur "the public sources are not fetched here" (1 und 5), die im Modullauf oben mitliefen.
- Mutationsprobe: alter Leser in `_gold_lines` (Entwicklungsteil plus Holdout-Golddatei), Modul gegen die Kopie: 2 failed, 65 passed, Exit 1; `HoldoutLocked` 3 Treffer, Meldung `c:\users\student\pii-testset-dev-04-29\holdout-plain is the sealed holdout and locked for the test session (T-04-14)`. Rückstellung aus der Sicherungskopie, sha256 vorher und nachher `23470d3b...0fcfd2`.
- Kopie gelöscht, `test -e` liefert 1.
- Vollsuite mit leerem PII_TESTSET_DIR: **4874 passed, 83 skipped, 296 deselected, Exit 0**, 411 s (Grundlauf auf d4867ed: 4863 passed, 84 skipped, Exit 0).
- Kein umgestellter Test fiel am echten Entwicklungsteil: es gab keine veraltete Erwartung zu berichtigen, auch nicht die Personen-Mindestzahl je Herkunft im Entwicklungsteil allein.

## Gates (auf cc2f207)

| Gate | Ergebnis |
|---|---|
| ruff check . | Exit 0 |
| ruff format --check . | Exit 0 |
| ruff check ../scripts ../ci | Exit 0 |
| ruff format --check ../scripts ../ci | Exit 0 |
| pyright (PYRIGHT_PYTHON_FORCE_VERSION=latest, basic) | 0 errors, Exit 0 |
| vulture | Exit 0 |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Zählprüfung des Quellordners**
- **Found during:** Task 3
- **Issue:** documents/ des echten Testsatzes hat 281 Einträge statt 280: zusätzlich die Markerdatei `.claude-active` (2 Byte, "1", 24.12.2026 08:11), kein Dokument.
- **Fix:** Das Kopierskript zählt Punkt-Einträge getrennt, verlangt, dass keiner eine Dokumentendung trägt, verlangt dann 280 Dokumente und Namensgleichheit mit den 280 Entwicklungszeilen. Die Markerdatei wurde nicht kopiert.
- **Files modified:** nur das Skript im Scratchpad, keine Repo-Datei.

### Hinweis ohne Änderung

- Im Worktree zeigt `REPO_ROOT.parent / "pii-testset"` auf `.claude\worktrees\pii-testset` und nicht auf `C:\Users\Student\pii-testset`. Leser und Sperre rechnen denselben Standardort, im Hauptcheckout ist es der echte. Die Positivkontrolle am Standardort lief hier also gegen den Worktree-Standardort; die Kopie mit Köder deckte den Fall eines vorhandenen Ordners über PII_TESTSET_DIR.

## Known Stubs

Keine.

## Threat Flags

Keine neue Oberfläche. T-04-80, T-04-81 und T-04-82 sind wie geplant gemindert.

## Self-Check: PASSED
