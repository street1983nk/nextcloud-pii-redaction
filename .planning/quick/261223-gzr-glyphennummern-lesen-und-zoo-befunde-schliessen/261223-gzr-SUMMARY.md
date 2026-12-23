---
phase: quick-261223-gzr
plan: 01
subsystem: testing
tags: [leak-zoo, pdf, tounicode, outlines, name-tree, acrobat, pytest]
status: complete

requires:
  - phase: 04-07
    provides: "ci/zoo/proof.py mit den Kanälen pdf_raw_stream und pdf_structure und die Klassentabelle"
  - phase: 04-10
    provides: "Stufe A des Leck-Zoos und ihre Rezepte"
  - phase: 04-11
    provides: "Die Word-Dateien der Stufe B; Z04 war mit Word nicht herstellbar"
  - phase: 04-13
    provides: "ci/zoo/open_findings.json mit fünf benannten offenen Befunden"
provides:
  - "ci/zoo/glyphs.py: gezeichneter Text einer PDF aus den Bytes, Glyphennummern über ToUnicode, mit benannten Lücken"
  - "pdf_raw_stream findet Z02, Z06 und P1 allein gefragt und verweigert, wo der Wert unlesbar stehen könnte"
  - "pdf_structure liest die Lesezeichen als fünftes Ziel outlines"
  - "ci/zoo/build_acrobat_dests.ps1 und eine Datei Z04 mit echtem Namensbaum"
affects: [04-13, 04-18, 04-21, phase-5, sandbox.yml]

actuals:
  tokens: 43779
  tasks: 4
  commits: 11
plan_head_before: 496623dd405fe269babadc1bc2695294be8ac169
plan_head_after: 8d7f87c68802bb052b6a2384fb24897185bffb89

tech-stack:
  added: []
  patterns:
    - "Drei Antworten statt zwei: steht da, steht nicht da, passt in eine unlesbare Stelle; die dritte ist eine Verweigerung"
    - "Ein Fehler der Tabelle wird zuerst als Schwäche des Kanals oder der Datei geprüft, nicht als Anlass, die Tabelle zu kürzen"

key-files:
  created:
    - "ci/zoo/glyphs.py"
    - "ci/zoo/build_acrobat_dests.ps1"
    - "backend/tests/test_zoo_glyphs.py"
    - ".planning/quick/261223-gzr-glyphennummern-lesen-und-zoo-befunde-schliessen/FINDINGS.md"
  modified:
    - "ci/zoo/proof.py"
    - "ci/zoo/classes.json"
    - "ci/zoo/open_findings.json"
    - "ci/zoo/files/pdf_named_dests.pdf"
    - "ci/zoo/manifest.stage_a.json"
    - "ci/zoo/manifest.stage_b.json"
    - "ci/zoo/manifest.acrobat.json"
    - "ci/zoo/build_windows.ps1"
    - "backend/tests/test_zoo_class_proof.py"
    - "backend/tests/test_zoo_positive_controls.py"
    - "backend/tests/test_zoo_acrobat.py"

key-decisions:
  - "Der Leser arbeitet auf den Bytes, ohne pypdf und ohne den Textausleser von pdfminer: beide sind die Leser von pdf_text_two, und ein dritter Kanal auf einem von ihnen würde aus dem falschen Grund zustimmen"
  - "Eine unlesbare Stelle verweigert nur, wenn der gesuchte Wert hineinpasst; sonst wäre jede LibreOffice-Datei mit einer Ligaturlücke ungültig"
  - "outlines ist ein fünftes Ziel und kein Teil von struct_text: zwei verschiedene Bäume im Katalog (ISO 32000-1, Tabelle 28, 12.3.3, Tabelle 323)"
  - "Z04 behält Plan 04-11 und bekommt das Werkzeug Adobe Acrobat, wie Z05 und P2 bei D-04-02; der Eintrag steht in manifest.acrobat.json"
  - "Die Vorlage von Z04 hat keinen Verweis auf den Anker, damit der Wert genau einmal in der Datei steht, im Namensbaum"

requirements-completed: []
---

# Quick 261223-gzr: Glyphennummern lesen und die fünf offenen Befunde des Leck-Zoos schließen

**Alle fünf benannten offenen Befunde sind geschlossen (Z01, Z02, Z04, Z06, P1). Kein Kanal, kein Slot
und kein Ziel ist aus der Tabelle genommen; dazugekommen ist ein Ziel. Bei Z01, Z02, Z06 und P1 war der
Kanal zu schwach, bei Z04 war die Datei falsch.**

| check_manifest --strict | Einträge | findings | offen | Exit |
|---|---|---|---|---|
| vorher (496623d) | 23 | 0 | 6 | 1 |
| nach Punkt 1 | 26 | 0 | 3 | 1 |
| nach Punkt 2 | 27 | 0 | 2 | 1 |
| nachher | 28 | 0 | 1 | 1 |

Offen bleibt nur Z07 `docx_cropped_image` (Plan 04-18, wartet auf die Leseengine im Container); das war
kein Teil dieses Auftrags. Ohne `--strict` endet das Tor mit Exit 0.

## Was gebaut ist

1. **pdf_raw_stream (Z02, Z06, P1, dazu die Überschrift von Z01 im Seiteninhalt).** `ci/zoo/glyphs.py` geht
   den Inhaltsströmen entlang, führt die Schrift im Grafikzustand mit, übersetzt Codes über ToUnicode
   (sonst über eine benannte einfache Kodierung) und legt die gezeichneten Stücke aneinander, auch über
   Positionssprünge. Gelesen wird jeder Stand der Datei. Was kein Zeichen hat, bleibt als Lücke stehen.
2. **pdf_structure (Z01).** Ziel `outlines`: alle `/Title` des Lesezeichenbaums, ohne Rekursion, jeder
   Eintrag einmal. Die Word-Datei ist unverändert (sha256 wie vorher).
3. **Z04.** Neue Datei aus Adobe Acrobat, 70781 Byte, sha256
   `b646eeda54e2fadad3756d35a4e12536915002cfab65fc532f3708ef792a9816`. Gemessen in FINDINGS.md 3, Rezept in
   `ci/zoo/recipes/acrobat.md`. Zweiter Leser: pdfminer.six schlägt den Schlüssel nach und landet auf der
   Seite.

Jeder Kanal jeder PDF-Klasse ist danach einzeln gefragt worden, an den eingefrorenen Dateien und an den
lokalen Bauten der Stufe A: 20 Fragen, kein fehlender Slot, keine Verweigerung.

## Rot vor dem Fix, Mutationen

| Punkt | rot vorher | Commit rot, Commit grün | Mutationen |
|---|---|---|---|
| 1 | 42 rot, 11 grün | `8809ed9`, `d6ad093` und `9b94620` | Runde 1: 50, davon 20 überlebt. Runde 2 (Überlebende und neue): 35, davon 7 überlebt. Runde 3: 8, keine überlebt |
| 2 | 2 rot | `a45cc6e`, `9161dc4` | 11, davon 3 überlebt; danach 3, davon 1 gleichwertig |
| 3 | 8 rot | `3358e79`, `6840c0c` | 4 an Code und Tabelle, 5 an der Datei selbst, alle gefangen |

Auf jede überlebende Mutation folgte ein Test oder eine Vereinfachung des Codes. Zwei sind gleichwertig und
bleiben: der Schriftencache (nur Tempo) und die Frage nach `None` im Lesezeichenbaum (`_get` gibt für
`None` schon `None`). Runde 1 hat außerdem einen zu weichen Entwurf gezeigt: ein Strom ohne eigene Schriften
galt als gelesen, sobald **ein** Schriftsatz ihn las. Jetzt muss jeder mögliche ihn lesen (`67d61ad`).

## Urteilsänderungen an bestehenden Dateien

Keine ist weicher.

| Datei | vorher | nachher | Grund |
|---|---|---|---|
| `glyph_pdf()`, mit `fuzzy=False` | clean | leaks | der Wert steht in zwei Stücken mit Kerning-Sprung; der Rohkanal legt sie jetzt aneinander |
| `glyph_pdf()`, mit `fuzzy=True` | leaks | leaks, ein Kanal mehr | derselbe Grund |
| `overlay_pdf()` | leaks | leaks, ein Kanal mehr | der überdeckte Wert wird gezeichnet gelesen |
| Z02, Z06, P1 der Stufe A | Rohkanal stumm | Rohkanal findet | Punkt 1 |
| `pdf_structtree.pdf` | `heading` für pdf_structure stumm | gefunden unter `outlines` | Punkt 2 |

Weil der Kerning-Fall die unscharfe Gegenkontrolle nicht mehr trägt, gibt es dafür einen neuen
(`misread_pdf`: eine gültige, aber falsche Zuordnung), bei dem nur der unscharfe Abgleich hilft.

## Die Tore, jedes einzeln

Aus `backend/`, Stand `8d7f87c`.

| Tor | Ergebnis |
|---|---|
| `ruff check . ../ci ../scripts` | All checks passed, Exit 0 |
| `ruff format --check . ../ci ../scripts` | 267 files already formatted, Exit 0 |
| pyright (`PYRIGHT_PYTHON_FORCE_VERSION=latest`), auch mit `--pythonplatform Linux` | 0 errors, 0 warnings, Exit 0 |
| vulture | keine Ausgabe, Exit 0 |
| `check_manifest.py ../ci/zoo` | `entries=28 findings=0 open=1`, Exit 0 |
| Vollsuite `pytest -q -rs -p no:cacheprovider` | 4516 passed, 373 skipped, 3 warnings, Exit 0 |

**Gegen die Ausgangslage (4431 passed, 377 skipped):** 4808 Fälle vorher, 4889 nachher, 81 mehr; 69 davon
im neuen Modul `test_zoo_glyphs.py`, 12 in den vorhandenen Zoo-Modulen. Vier Fälle weniger übersprungen, jeder
benannt: die Übergaben von Z01 und Z04 an den Befundtest sind weg, und die drei Containerfälle der offenen
Befunde der Stufe A sind ein Fall, der die Liste im Lauf liest. Die 3 Warnungen sind die vorhandenen
`CrossFinding`.

## Unbelegt bis zum Containerlauf

- Z02, Z06 und P1 an Dateien von LibreOffice 26.8.3.1 auf Debian. Gemessen ist die lokale 26.2.4.2.
- Die Containerhälften der geänderten Tests (`test_container_zoo_build.py`, `test_zoo_class_proof.py`,
  `test_zoo_positive_controls.py`), auch der Fall, dass die Befundliste leer ist.
- Dass `ci/zoo/glyphs.py` im Container geladen wird: der ganze Ordner `ci/` wird eingehängt (gelesen in
  `sandbox.yml`, nicht gefahren).

## Deviations from Plan

**1. [Rule 1 - Bug] Der Word-Erzeuger hätte die neue Datei von Z04 überschrieben.** `build_windows.ps1` schreibt
seine Fassung jetzt unter `pdf_named_dests.word.pdf`. Commit `6840c0c`.

**2. [Rule 1 - Bug] Der Vergleich mit Phase 3 stellte Ungleiches gegenüber.** `pdf_named_dests` stand gegen ein
handgeschriebenes Lesezeichen. Das Gegenstück ist `pdf_structtree`, Slot `heading`. Commit `6840c0c`.

**3. [Rule 3] Typ und Zeilenlänge.** pyright und ruff waren nach `6840c0c` je einmal rot, behoben in `8d7f87c`;
die Tore oben liefen danach.

**Eigene Fehlgriffe:** zweimal `python -` mit leerer Eingabe gestartet, hing, eigener Prozess an seiner PID
beendet. Eine Vollsuite abgebrochen, weil sie vor dem Fix der zwei Tore gestartet war. Eine Mutation ohne
Obergrenze drohte den Speicher zu füllen und wurde beendet. Kein fremder Prozess angefasst.

## Punkt (d), was dieser Umbau dort berührt

Nicht gelöst und nicht verschlimmert: ein beschädigter Inhaltsstrom wird weiter still übersprungen, ein Test
hält das als heutigen Stand fest. Neu ist nur, dass eine beschädigte ToUnicode-Zuordnung eine Verweigerung ist,
wenn der Wert an die unlesbare Stelle passt.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche: nur Testwerkzeug, kein Produktcode, keine neue Abhängigkeit.

## Was offen bleibt

1. Fünf neue Befunde, FINDINGS.md 4. Die wichtigsten: benannte Ziele haben drei Ablagen, und pypdf liest von
   zwei vorhandenen nur eine.
2. Die Acrobat-Lizenz läuft am 29.12.2026 aus. Danach lässt sich die Datei von Z04 nicht neu bauen.
3. Z07 bei Plan 04-18.

## Self-Check: PASSED

Alle genannten Dateien vorhanden, alle elf Commits Vorfahren von HEAD, Autor und Committer je street1983nk, kein
Trailer, keine gelöschte Datei. Unverändert gegenüber 496623d: `.github/`, `backend/pyproject.toml`,
`backend/uv.lock`, `backend/src/`, `.planning/ROADMAP.md`. Kein Docker, nichts gepusht.
