---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 37
subsystem: testing
status: complete
tags: [leck-zoo, Z07, word, tesseract, FP-2, AR-04-08]
requires:
  - 04-36
provides:
  - ci/zoo/files/docx_cropped_image.docx neu gebaut, Markerzeile ganz im abgeschnittenen Rand, neutraler Autor
  - Geometrie- und Autorentest ohne Leseengine
  - Containerfall Z07 mit gepinnter Engine und Messschlüssel l_04_zoo_z07
  - Leseschritt ZOO-Z07 je Architektur in sandbox.yml
affects:
  - 04-38 (Eintrag docx_cropped_image)
  - 04-39 (Beleg am Runner auf amd64 und arm64)
  - 04-41 (Befund B, übrige Word-Dateien)
key-files:
  created:
    - backend/tests/test_zoo_cropped_image.py
    - backend/tests/test_container_zoo_cropped.py
    - ci/zoo/reading_z07.py
  modified:
    - ci/zoo/build_windows.ps1
    - ci/zoo/files/docx_cropped_image.docx
    - ci/zoo/recipes/stage_b.md
    - backend/tests/test_zoo_stage_b.py
    - backend/tests/test_collection_reads_no_files.py
    - .github/workflows/sandbox.yml
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
key-decisions:
  - "Owner 25.12.2026, wörtlich \"ja\": Fassung A1 (Z07 neu bauen) und B1 (eigener Folgeplan 04-41, Historie bleibt)"
metrics:
  completed: 2026-12-26
  tasks: 3
plan_head_before: 118973a39e7de4fbf4a8f53b927f223a75b7e1aa
---

# Phase 4 Plan 37: Z07 neu gebaut und mit der gepinnten Engine belegt Summary

Die Z07-Datei zeigt jetzt ihre Klasse: Die Kanarie steht ganz im abgeschnittenen Rand, Tesseract 5.5.0 liest sie aus dem gespeicherten Bild, nach wirklich angewendetem Zuschnitt nicht mehr und in der Kontrolle über denselben Weg wieder.

## Task 1: Nachmessung und Owner-Entscheid

- **Entscheid:** Owner am 25.12.2026 auf die Frage "Nimmst du die Empfehlung so an: Fassung 3 freigeben, A1 und B1?" wörtlich "ja". Die Nachmessung bestätigt Befund A, deshalb folgte Task 2 ohne neue Frage.
- **Befund A bestätigt** (`befund_a.txt`, Exit 0): srcRect b=19433, Schnittlinie bei Zeile 338,38; Markerband 310 bis 344 zu 28,4 von 35 Zeilen sichtbar (81,1 Prozent). Seitenverhältnis der Anzeige und des beschnittenen Bildes weichen um 0,022 Prozent ab.
- **Befund B** (`befund_b.txt`, Exit 0): 23 fremde Autorfelder in 11 Dateien unter `ci/zoo/files/`, davon 2 in Z07. Dieser Plan behebt nur Z07, der Rest liegt bei 04-41.

## Task 2: Neubau mit Word (439f639, 03eca0c)

- **Roter Lauf** (`red_run.txt`, Exit 1): 2 Fälle rot, 10 grün; Markerband mit 28,4 sichtbaren Zeilen, beide Autorfelder fremd.
- **Ursache:** `CropBottom` war auf die angezeigte statt auf die Originalhöhe bezogen.
- **Erzeugerprotokoll** (`build2_log.txt`, Exit 0): Word 16.0.20625.20254, Originalhöhe 315,04 pt, CropBottom 141,77 pt, also 45 Prozent; Benutzeroptionen zurückgesetzt.
- **Ergebnis:** srcRect b=45000, Schnittlinie bei Zeile 231, 79 Zeilen Abstand zur Markerzeile; beide Autorfelder neutral.
- **Pin:** `ad4194ee6e2fbebe4dfea5a2dd34bb56dd005f66c482f3501d92b7e4cf2b4552`, 24924 Byte. Unter `ci/zoo/files/` ist nur diese Datei verändert.
- **Gates** (`task2_green.txt`, `task2_zoo_all.txt`): 144 Fälle grün, breiter Lauf 1276 grün und 88 übersprungen (ohne Container). `check_manifest.py` Exit 0, mit `--strict` Exit 1 mit genau `docx_cropped_image` offen; das schließt 04-38.
- **Suche nach dem alten Namen im neuen Paket:** kein Treffer für den ganzen Namen. 28 Treffer eines vier Zeichen langen Namensteils in `word/styles.xml` sind Teil der Standard-Formatnamen von Word, am maskierten Kontext geprüft.

## Task 3: Containerfall und Leseschritt (988c907, fc44d71)

Docker-Tor, von der Hauptsitzung zugeteilt:

| Bedingung | Vor dem Bau | Vor dem Lauf |
|-----------|-------------|--------------|
| Zuteilung | Hauptsitzung, 26.12.2026 | dieselbe |
| laufende Container | 0 | 0 |
| freier Arbeitsspeicher (mindestens 6291456 KiB) | 7340280 | 7328632 |
| Speicher der Docker-VM | 6213021696 Byte | 6213021696 Byte |
| freier Platz auf C: | 63729904 KiB | 51001852 KiB |

- **Abbild:** Ziel `test` aus fc44d71 (Label geprüft), `sha256:e55fe918ab77...`, amd64.
- **Lauf:** 5 bestanden, 0 übersprungen, Exit 0.

| Feld | Wert |
|------|------|
| engine_version, engine_package | 5.5.0, 5.5.0-1+b1 |
| stored_exact | true |
| probe_found, probe_missing, probe_refused | 1, 0, 0 |
| cropped_exact, cropped_fuzzy | false, false |
| cropped_top_text | true |
| control_found | true |

- **Leseschritt:** `reading_z07.py --arch amd64` Exit 0; Gegenprobe mit `--arch arm64` auf derselben Datei Exit 1 mit `deviates: arch`.
- **Gates auf fc44d71:** 185 Fälle grün (Z07, Workflows, Sammlung, Stufe B), ruff, format, pyright und vulture Exit 0.
- **Aufgeräumt:** eigener Container und eigenes Abbild entfernt, je 0 übrig.

## Deviations from Plan

**1. Unterbrechung am Docker-Tor**
- Der erste Anlauf am 26.12.2026 hielt bei 4504568 KiB freiem Speicher an. Fortsetzung am selben Tag in einer neuen Sitzung.

**2. Dateicache der Docker-VM freigegeben**
- Nach dem Start von Docker und nach dem Bau lag der freie Speicher unter der Grenze, weil die VM Dateicache hielt. Vor Bau und Lauf wurde der Cache geleert (`drop_caches`) und danach neu gemessen; die Grenze selbst blieb unverändert.

## Offen

- arm64 ist nicht gemessen; das leistet der Leseschritt am Runner in 04-39.
- Die Messausgaben zu Task 1 und 2 liegen nur im Scratchpad der Sitzung, die zu Task 3 unter `ci/out/z07-0437` (ignoriert); die Zahlen stehen hier und in `04-MEASUREMENTS.json`.

## Self-Check: PASSED

- 439f639, 03eca0c, 988c907 und fc44d71 sind Vorfahren von HEAD
- `git diff --name-only 8752e36 HEAD -- ci/zoo/files` nennt genau eine Datei
