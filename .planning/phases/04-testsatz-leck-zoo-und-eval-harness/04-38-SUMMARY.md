---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 38
subsystem: testing
status: complete
tags: [leck-zoo, Z07, manifest, tesseract, FP-2, AR-04-08]
requires:
  - 04-37
provides:
  - backend/tests/zoo_engine.py, eine Regel für Bildkanäle je Umgebung mit der Warnung EngineRefusal
  - Eintrag docx_cropped_image in ci/zoo/manifest.stage_b.json, strenger Lauf Exit 0
  - PII_OCR_REQUIRED im Testschritt von python.yml, mit Regel und Selbsttest
affects:
  - 04-39 (Beleg am Runner)
  - 04-41 (Autorfelder der übrigen Word-Dateien)
  - Phase 5 (liest Z07 aus dem Manifest)
key-files:
  created:
    - backend/tests/zoo_engine.py
    - backend/tests/test_zoo_engine_rule.py
  modified:
    - .github/workflows/python.yml
    - ci/zoo/manifest.stage_b.json
    - ci/zoo/recipes/stage_b.md
    - backend/tests/test_zoo_stage_b.py
    - backend/tests/test_zoo_class_proof.py
    - backend/tests/test_zoo_manifest.py
    - backend/tests/test_zoo_audit_runs.py
    - backend/tests/test_zoo_ocr_languages.py
    - backend/tests/test_zoo_independence.py
    - backend/tests/test_container_zoo_cropped.py
    - backend/tests/test_ci_corpus.py
key-decisions:
  - "Eine fehlende Engine ist ein grüner Fall mit benannter Warnung; wo die Engine liest oder verlangt ist, gilt der volle Klassenbeleg"
  - "Jeder Grund einer Verweigerung muss die Engine nennen, damit sich kein Dateifehler dahinter versteckt"
actuals:
  tokens: 21000
  tasks: 3
  commits: 5
plan_head_before: 9f9c6443c2fd84bbd18cbf50fcc668cbf62047c1
plan_head_after: 52fcf04943a969eb51407cb9922f219547549a82
metrics:
  completed: 2026-12-26
  tasks: 3
---

# Phase 4 Plan 38: Z07 steht im Manifest Summary

Z07 hat seinen Manifest-Eintrag, der strenge Lauf endet mit Exit 0, und eine fehlende Leseengine ist überall eine benannte Verweigerung statt eines Skips.

## Task 1: Regel und Wächter (808f46e, f1d9944)

- **Roter Lauf:** 23 rot, 2 grün, Exit 1; `check tdd-red-evidence` meldet RED_EVIDENCE_OK. 22 Fälle scheitern daran, dass es die Regel noch nicht gibt, einer an der fehlenden Forderung in python.yml.
- **Grüner Lauf:** 132 Fälle mit Workflows, Sammlung und Unabhängigkeitstor, Exit 0.

## Task 2: Eintrag (aab5461)

Vorbedingungen geprüft: alle Urteile aus `z07_container_lokal` wie verlangt, sha256 mit zwei Werkzeugen gleich dem Pin, 24924 Byte, Build und Datum gleich Erzeugerprotokoll und `dcterms:created`.

| Lauf | Umgebung | Ergebnis | Exit |
|------|----------|----------|------|
| a | keine Engine im Suchpfad | 389 grün, 1 übersprungen, EngineRefusal an 3 Z07-Fällen, kein Z07-Skip | 0 |
| b | wie a, dazu PII_OCR_REQUIRED=1 | genau die 3 Z07-Fälle rot, 386 grün | 1 (verlangt) |
| c | `check_manifest.py --strict` | `entries=30 findings=0 open=0 strict=ja` | 0 |
| d (zusätzlich) | Tesseract 5.4.0 mit deu und eng | 389 grün, 1 übersprungen, keine EngineRefusal | 0 |

## Task 3: Buchführung (52fcf04)

Rezept, AR-04-08 und Nachtrag in 04-GATE.md. LEAK-04 bleibt Partial. Prüflauf: 95 grün, Exit 0.

## Gesamtlauf

- ruff, ruff format, pyright (latest) und vulture: je Exit 0.
- Vollsuite ohne Container, mit Engine und `PII_OCR_REQUIRED=1`: 5020 grün, 1 rot, 76 übersprungen, **Exit 1**. Der rote Fall gehört nicht zu diesem Plan (siehe Offen).

## Deviations from Plan

**1. [Rule 3] Rotes Tor aus 04-37 repariert (04ab8a8)**
- `test_every_place_that_hands_the_engine_a_language_is_known_by_name` war rot, weil der Leser aus `test_container_zoo_cropped.py` im Inventar fehlte. Er erfüllt die Regel (Verweigerung bei verlorener Sprache) und ist jetzt eingetragen.

**2. [Rule 3] Zwei weitere Dateien im Eintragscommit**
- `test_container_zoo_cropped.py` hielt seinen Pin gegen `HELD_BACK_PINS`, jetzt gegen das Manifest. In `test_ci_corpus.py` ist nur der Docstring nachgezogen.

**3. [Rule 2] Unabhängigkeitstor sieht `zoo_engine.py`**
- Eine Zeile in `test_zoo_independence.py`.

**4. Verstoß gegen die Werkzeugregel**
- In einem Dokumentationskommando standen versehentlich zwei leere Aufrufe `python -`. Sie führten keinen Code aus und hingen; beendet wurden nur diese eigenen Prozesse. Der Baum war danach wie erwartet.

## Offen

- **Vollsuite lokal rot:** `test_a_missing_ocr_language_blocks_the_scan_cells_and_names_the_file` erbt `TESSDATA_PREFIX` aus der Benutzerumgebung. Ohne die Variable grün. Notiert in `deferred-items.md`, nicht behoben.
- **Runner:** python.yml mit der neuen Forderung ist nicht gelaufen, Z07 auf arm64 nicht gemessen; beides mit 04-39.
- Laufausgaben liegen unter `ci/out/z07-0438` (ignoriert).

## Self-Check: PASSED

- Alle fünf Commits sind Vorfahren von HEAD, beide neuen Dateien liegen im Baum
