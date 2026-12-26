---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 41
subsystem: testing
status: checkpoint
tags: [leck-zoo, autorfelder, namenswaechter, word-com, B1, C1, AR-04-09]
requires:
  - 04-37
  - 04-38
  - 04-39
provides:
  - zehn Word-Dateien des Zoos unter neutraler Identität, neue Pins und Herkunft
  - neutrale Identität an einer Stelle im Vaterlauf von ci/zoo/build_windows.ps1
  - backend/tests/test_zoo_person_fields.py, Positivliste der Personenfelder ohne Namen
  - ci/owner_name_guard.py mit ci/owner_name_guard.json, Namenswächter über den ganzen Baum
  - AR-04-09 und Messabschnitt autorname_0441
affects:
  - 04-41 Task 5 (secure-phase, Push-Freigabe) und Task 6 (Runner-Beleg)
  - Phase 5 (liest die Pins aus dem Manifest)
tech-stack:
  added: []
  patterns:
    - "Abgleich über gesalzene HMAC-Digests, der Klartext nur aus einer Datei außerhalb des Baums"
key-files:
  created:
    - ci/owner_name_guard.py
    - ci/owner_name_guard.json
    - backend/tests/test_owner_name_guard.py
    - backend/tests/test_zoo_person_fields.py
  modified:
    - ci/zoo/build_windows.ps1
    - ci/zoo/files (sieben DOCX, pdf_structtree.pdf, stage_b_neutral.docx und .pdf)
    - ci/zoo/manifest.stage_b.json
    - ci/zoo/recipes/stage_b.md
    - ci/zoo/recipes/acrobat.md
    - backend/tests/test_zoo_stage_b.py
    - backend/tests/test_zoo_acrobat.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-15-SUMMARY.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-ACCEPTED-RISKS.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
key-decisions:
  - "Owner C1: Urheberzeilen bleiben, Prosazitate werden ersetzt, Ausnahme nur für die SPDX-Zeile von elf festen Dateien"
  - "Owner B1: Neubau, die Git-Historie wird nicht umgeschrieben"
  - "Z12 liest den Diagramm-Cache vor dem Ende von Excel zurück und prüft den gespeicherten Teil"
actuals:
  tokens: 35000
  tasks: 4
  commits: 6
plan_head_before: 22e9fcd07e16d228cfd824d69f40c1c0e03c49c5
plan_head_after: c9fc682cac7a30bd3999aa5413edcd79928f8a98
metrics:
  completed: offen
  tasks: 4 von 6
---

# Phase 4 Plan 41: Autorfelder neutral, Namenswächter Summary (Zwischenstand)

Die zehn Word-Dateien mit fremdem Autorfeld sind unter neutraler Identität neu gebaut, ohne dass eine Klasse einen Fundort verloren hat, und ein Wächter hält den Klarnamen des Owners aus dem aktuellen Stand. Tasks 1 bis 4 sind fertig. Offen sind Task 5 (secure-phase und Push-Freigabe, Hauptsitzung) und Task 6 (Push und Runner-Beleg).

Ausgeführt direkt auf main, ohne Worktree, wie im Auftrag vermerkt. Nichts ist gepusht.

## Owner-Entscheide

- **C1, 25.12.2026:** Frage der Hauptsitzung "Nimmst du C1 (Urheberzeilen bleiben, Prosazitate werden ersetzt, Wächter mit Ausnahme nur für SPDX)?", Antwort wörtlich "empfehlung übernehmen" (Commit 118973a). Die Nachmessung deckt sich mit Befund C.
- **B1, 25.12.2026:** Frage "Nimmst du die Empfehlung so an: Fassung 3 freigeben, A1 und B1?", Antwort wörtlich "ja".

## Zählungen vorher und nachher

| Messung | Vorher | Nachher |
|---------|--------|---------|
| Dateien unter `ci/zoo/files/` mit der vollen Form | 10 (21 Vorkommen) | 0 |
| Prosazitate mit der Kurzform | 2 | 0 |
| Urheberzeilen mit der Kurzform (Ausnahme C1) | 11 | 11 |
| Kontoordner des Windows-Kontos unter `ci/zoo/files/` | 0 | 0 |

Außerhalb des Zoos steht der Kontoordner 252-mal in 81 Dateien; das ist nicht Teil dieses Plans.

## Je Datei

Alle mit Word 16.0.20625.20254 am 26.12.2026 gebaut. "Klasse gleich" heißt: jeder Marker gefunden, `missing` und `refused` leer, jeder Marker in denselben Teilen und gleich oft wie vorher.

| Datei | Klasse gleich | Vorkommen vorher | Byte vorher | Byte nachher |
|-------|---------------|------------------|-------------|--------------|
| docx_chart_cache.docx | ja | 4 | 27915 | 27923 |
| docx_data_binding.docx | ja | 2 | 21804 | 21808 |
| docx_glossary.docx | ja | 2 | 20484 | 20484 |
| docx_header_variants.docx | ja | 2 | 20299 | 20296 |
| docx_properties.docx | ja | 1 | 14042 | 14046 |
| docx_smartart.docx | ja | 2 | 20580 | 20593 |
| docx_textbox_fallback.docx | ja | 2 | 16166 | 16172 |
| pdf_structtree.pdf | ja | 2 | 34058 | 34069 |
| stage_b_neutral.docx | Gegenkontrolle, gleich | 2 | 13488 | 13485 |
| stage_b_neutral.pdf | Gegenkontrolle, gleich | 2 | 27425 | 27430 |

- **Gegenkontrolle:** Die Textmarke steht in beiden neutralen Dateien, keiner von 45 Markern steht darin. Beide PDF haben wie vorher zwei Revisionen.
- **CrossFinding-Warnungen:** drei vorher, dieselben drei nachher.
- **docx_properties:** `dc:creator` ist weiter die Kanarie, `cp:lastModifiedBy` ist neutral.
- **docx_cropped_image** (04-37) ist unverändert.

## Commits

| Task | Commit | Inhalt |
|------|--------|--------|
| 1 | keiner | nur Messung, Namensdatei außerhalb des Baums angelegt |
| 2 | 7bba1b4, 4406e8d | Personenfeldtest rot, dann Erzeuger und Z12 |
| 3 | 9823af7 | übrige neun Dateien, Pins, Rezepte |
| 4 | 04c3ff5, 0ad8fa8, c9fc682 | Wächtertest rot, Wächter und Prosazitate, Buchführung |

## Läufe

| Lauf | Ergebnis | Exit |
|------|----------|------|
| Personenfeldtest vor dem Bau (rot verlangt) | 11 rot, 15 grün | 1 |
| Wächtertest vor dem Modul (rot verlangt) | 69 rot | 1 |
| a: Wächter ohne Namensdatei | 69 grün, Warnung OwnerNameRefusal, scan 0 Fundstellen | 0 und 0 |
| b: mit Namensdatei und PII_OWNER_NAME_REQUIRED=1 | 69 grün, Digests passen, Klartextsuche gleich | 0 und 0 |
| c: REQUIRED=1 ohne Namensdatei (rot verlangt) | 1 rot, 68 grün | 1 und 2 |
| sieben Mutationen am Wächter | alle sieben machen Tests rot | je 1 |
| zweite Suche mit anderen Werkzeugen | 948 Dateien, 15 Pakete mit 215 Teilen, 13 PDF mit 369 Strömen: 0 Stellen | 0 |
| Positivkontrolle der zweiten Suche | 6 von 6 gepflanzten Kopien gefunden, die saubere nicht; danach gelöscht | 1 und 1 |
| ganze Suite ohne Container, zwei Teile | 5131 grün, 76 übersprungen, Summe 5207 gleich gesammelt | 0 und 0 |
| `check_manifest.py --strict` | `entries=30 findings=0 open=0 strict=ja` | 0 |
| ruff, ruff format, pyright (latest), vulture | ohne Befund | je 0 |
| Autor, Adresse und Nachricht der sechs Commits durch `scan-stdin` | 0 Fundstellen | 0 |

## Zustand von Word nach den Läufen

Nach jedem Lauf und noch einmal am Ende gelesen: Benutzername und Initialen sind nicht mehr neutral, der Benutzername hat dieselbe Länge wie vorher, der Schalter für die lokale Identität ist wieder weg. Kein Word und kein Excel offen.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Z12 speicherte manchmal einen veralteten Diagramm-Cache**
- **Found during:** Task 2
- **Issue:** Excel gibt die Zellwerte verzögert an Word weiter. In 2 von 6 Läufen des alten Ablaufs fehlte der Marker im Diagrammteil. `probe` blieb trotzdem grün, weil derselbe Marker auch in der Arbeitsmappe steht.
- **Fix:** Der Erzeuger liest die Werte vor dem Ende von Excel zurück und prüft den gespeicherten Teil; danach 8 von 8 Läufen richtig. Neuer Test, dass jeder Slot in dem Teil steht, um den es seiner Klasse geht.
- **Files modified:** ci/zoo/build_windows.ps1, backend/tests/test_zoo_stage_b.py
- **Commit:** 4406e8d

**2. [Rule 2 - Sicherheit] Aufräumen trifft nur noch eigene Office-Prozesse**
- **Found during:** Task 2
- **Fix:** Der Erzeuger beendet nur Prozesse, die per COM gestartet sind und nicht schon vorher liefen.
- **Files modified:** ci/zoo/build_windows.ps1
- **Commit:** 4406e8d

**3. [Rule 1 - Bug] Ein Lockvogel im Wächtertest war falsch gebaut**
- **Found during:** Task 4, nach dem roten Commit
- **Issue:** Im Fall "base64 wrapped" klebten Füllbuchstaben direkt am Namen, das ergibt ein anderes Wort. Der Wächter trennt nach Buchstabenfolgen und findet so etwas nie.
- **Fix:** Leerzeichen zwischen Füllung und Name; die Erwartung blieb. Die Grenze "ohne Trenner geschrieben" steht im Modul und in AR-04-09.
- **Files modified:** backend/tests/test_owner_name_guard.py
- **Commit:** 0ad8fa8

### Umgebung

- Docker Desktop war offen, ohne laufenden Container. Ich habe es weder gestartet noch beendet.
- Die Suite lief in zwei statt drei Teilen, weil nur 4,2 GB frei waren.
- Die Reihenfolge RED vor GREEN ist je Test eingehalten; der Lockvogel aus Punkt 3 kam mit dem grünen Commit.

## Nicht geprüft

- Kein Containerfall und kein arm64: `sandbox.yml` belegt die neuen Pins erst nach dem Push (Task 6).
- 76 übersprungene Fälle: auf diesem Rechner fehlen unter anderem Linux und LibreOffice.
- Der Wächter läuft am Runner ohne Namensdatei, dort steht die Warnung statt des Klarnamen-Abgleichs.

## Hinweise für die Hauptsitzung

- T-04-118 bis T-04-128 ins Register, `threats_total` plus elf.
- T-04-124 und T-04-125 accept über AR-04-09.
- T-04-126 und T-04-127 bis zum Push in `pending_push_gate`.
- STATE, ROADMAP und 04-SECURITY.md sind nicht angefasst.
- Die Namensdatei liegt unter `C:\Users\Student\pii-holdout-key\owner-name.txt` und bleibt für die Push-Tore dort.

## Self-Check: PASSED

Vier neue Dateien vorhanden, sechs Commits in HEAD. Gilt für Tasks 1 bis 4.
