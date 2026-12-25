---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 31
subsystem: eval-holdout
status: complete
tags: [holdout, tresor, pfad-tor, T-04-14, mutationsprobe]
requires:
  - 04-29 (Audit-Hook der Testsitzung)
  - 04-30
provides:
  - plain_folder im Tresor mit Erlaubnisliste PLAIN_READERS und Sperrvariable PLAIN_LOCK_VAR
  - statisches Tor über ci/ und backend/tests für den Klartext-Ordner des Holdouts
affects:
  - 04-32 (Wiederherstellung baut auf plain_folder auf)
tech-stack:
  added: []
  patterns:
    - "Aufruferprüfung über den Rahmen über plain_folder (inspect.currentframe().f_back.f_code.co_filename), verglichen mit realpath und normcase"
    - "Sperrvariable im Prozess-Environment, zum Zeitpunkt des Aufrufs gelesen, damit Kindprozesse sie erben"
key-files:
  created: []
  modified:
    - ci/eval/holdout.py
    - ci/eval/seal_holdout.py
    - ci/corpus/regold.py
    - ci/corpus/local_manifest.py
    - backend/tests/conftest.py
    - backend/tests/test_holdout_seal.py
    - backend/tests/test_holdout_lock.py
    - backend/tests/test_gold_occurrences.py
    - backend/tests/test_ci_corpus_budget.py
    - backend/tests/test_ci_annotate.py
    - backend/tests/test_remerge.py
    - backend/tests/test_build_testset.py
    - backend/tests/test_build_testset_multilingual.py
decisions:
  - "PLAIN_GUARDED trägt den Ordnernamen und das Präfix holdout-gold ohne Punkt, damit beide Golddateien und jede künftige Variante getroffen werden"
  - "Die Aufruferprüfung kommt vor der Sperre: ein fremder Aufrufer erfährt nicht einmal, ob der Ordner gesperrt ist"
  - "local_manifest.py holt den Klartext-Ordner einmal je Lauf vor jedem Hashen, nicht je Datei"
metrics:
  duration: "rund 35 min"
  completed: 2026-12-25
actuals:
  tokens: 16844
  tasks: 3
  commits: 6
plan_head_before: 091867e5a92ca50275325f6bcee61567c116850f
plan_head_after: 264b988dcaad692aa6dd948e7ef95967cc185ef7
---

# Phase 4 Plan 31: Pfad-Tor für den Klartext-Ordner des Holdouts Summary

Der Klartext-Ordner des Holdouts und seine beiden Golddateien sind jetzt durch drei unabhängige Linien bewacht: nur der Tresor `ci/eval/holdout.py` nennt die Namen (statisches Tor mit Positivkontrolle), nur die drei Leser `seal_holdout.py`, `regold.py` und `local_manifest.py` bekommen den Pfad über `plain_folder()` (Aufruferprüfung), und die Testsitzung sperrt den echten Ort über `PII_HOLDOUT_PLAIN_LOCK` auch für jeden Kindprozess. Grundlage: T-04-14 aus 04-SECURITY.md, Abhilfe (2), Owner-Entscheid vom 25.12.2026, Punkt 2.

## Ergebnis je Task

| Task | Inhalt | Rot | Grün |
|------|--------|-----|------|
| 1 (tracer) | `plain_folder`, `PLAIN_*`, `PlainReaderRefused`, `PlainLocked` im Tresor; `seal_holdout.locate`, `gold_lines`, `separate` über den Tresor | 34e230f (6 rot) | f6ae61e |
| 2 | `regold.py` und `local_manifest.py` über `plain_folder`, Fehlerfang des Tresors mit Exit 2; `conftest.py` holt den Namen aus `PLAIN_DIRNAME` und setzt `PLAIN_LOCK_VAR` in `os.environ` | e1033df (3 rot) | 2995ed6 |
| 3 | statisches Tor (4 Fälle), Ableitungen `PLAIN`/`PLAIN_GOLD` aus `seal_holdout.py` entfernt, übrige Testmodule umgestellt | af9d9fd (3 rot) | 264b988 |

Tracer-Tor nach Task 1: `<verify>` erneut grün (70 Fälle), danach Ausbau.

Akzeptanzzählungen nach dem Plan, alle erfüllt: `def plain_folder` in holdout.py 1, `PLAIN_READERS` dort 7; `holdout-plain` in local_manifest.py, regold.py, test_gold_occurrences.py, test_ci_corpus_budget.py, test_remerge.py, test_ci_annotate.py, seal_holdout.py je 0; `holdout-gold` in regold.py 0; `plain_folder` in local_manifest.py 3. Eine Suche über alle `*.py` unter ci/ und backend/tests findet beide Wörter nur noch im Tresor.

## Mutationsproben

Jede an einer Sicherungskopie, Rückstellung mit sha256 vorher gleich nachher geprüft (`restored=yes` bei allen sechs), Lauf über test_holdout_seal.py, test_holdout_lock.py und test_gold_occurrences.py mit leerem `PII_TESTSET_DIR`.

| Mutation | Eingriff | Rote Tests |
|----------|----------|-----------|
| M1 | vierter Eintrag `ci/annotate/remerge.py` in PLAIN_READERS | 2 |
| M2 | Aufruferprüfung entfernt | 2 |
| M3 | Sperrvariable nicht mehr gelesen | 3 (darunter der Kindprozess-Fall) |
| M4 | regold.py nennt den Ordnernamen wieder als Zeichenkette | 2 |
| M5 | local_manifest.py baut den Ordner mit PLAIN_DIRNAME selbst | 3 (Tor, Selbsttest, Kindprozess-Fall) |
| M6 | test_remerge.py setzt PLAIN_LOCK_VAR | 1 |

M3 ist zugleich die Mutationsprobe aus Task 2 ("Unterprozess-Fall rot ohne die Sperre im Tresor").

## Gates (Datei mit echtem Exit-Code)

| Gate | Ergebnis |
|------|----------|
| Vollsuite `pytest -q -rs -m "not container" -x`, `PII_TESTSET_DIR` leer | 4915 passed, 83 skipped, Exit 0 |
| `ruff check . ../ci ../scripts` | Exit 0 |
| `ruff format --check . ../ci ../scripts` | 277 files already formatted, Exit 0 |
| pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, Exit 0 |
| vulture | Exit 0 |

Die Vollsuite lief vor dem letzten `ruff format` (nur Zeilenumbruch zweier Ausdrücke in test_holdout_seal.py); die berührten Module liefen danach erneut grün (325 passed). Kein Workflow und kein Shellskript berührt, daher kein actionlint und kein shellcheck. Das echte Register blieb bei 15 Zeilen.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2] Fehlerfang des Tresors in regold.py und local_manifest.py**
- **Gefunden in:** Task 2
- **Issue:** `PlainLocked` und `PlainReaderRefused` erben von `RuntimeError`; beide Werkzeuge fingen nur ihr eigenes `Refused` und `OSError`, ein gesperrter Ordner wäre als Traceback geendet.
- **Fix:** `except RuntimeError` mit Name und Meldung des Fehlers, Exit 2, nach dem Muster von seal_holdout.py. Der Kindprozess-Fall prüft genau diesen Namen in stderr.
- **Commit:** 2995ed6

**2. [Rule 3] test_build_testset.py und test_build_testset_multilingual.py mit umgestellt**
- **Gefunden in:** Task 3
- **Issue:** Beide nutzten seit 04-29 `seal_holdout.PLAIN` und `PLAIN_GOLD`, die der Plan in Task 3 entfernt; sie stehen nicht in files_modified.
- **Fix:** Namen über `seal().vault()` aus dem Tresor.
- **Commit:** 264b988

**3. [Rule 3] Pfadmuster in test_ci_corpus_budget.py zur Testzeit gebaut**
- **Issue:** `LOCAL_SHAPES["path"]` ist eine Modulkonstante; der Tresor darf nicht beim Import geladen werden (test_collection_reads_no_files.py).
- **Fix:** Platzhalter `{plain}` im Muster, `local_shape()` setzt `PLAIN_DIRNAME` erst im Test ein; die Ordnerregel nimmt `plain_dirname()`.
- **Commit:** 264b988

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche: kein Netzweg, kein neuer Schlüsselweg. `PII_HOLDOUT_PLAIN_LOCK` ist eine neue Umgebungsvariable, aber sie kann nur sperren, nie öffnen.

## Self-Check: PASSED

- ci/eval/holdout.py enthält `def plain_folder`: gefunden
- Commits 34e230f, f6ae61e, e1033df, 2995ed6, af9d9fd, 264b988: alle Vorfahren von HEAD
