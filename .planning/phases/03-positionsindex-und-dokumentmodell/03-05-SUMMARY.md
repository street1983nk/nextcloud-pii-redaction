---
phase: 03-positionsindex-und-dokumentmodell
plan: 05
subsystem: index
tags: [geometry, index-store, rotation, tdd, DOC-01, D-03-03]
requires:
  - phase: 03-02
    provides: model.py (Origin, Visibility, PageInfo, Anchor, RECT_SCALE), normalize.py (join_units, Stream.unit_starts)
provides:
  - "geometry.py: areas_for_span (die eine Flächenfunktion), to_display, display_fraction, Area"
  - "store.py: IndexWriter, new_unit, Unit, UnitKind, Index (stream, locate, anchor), load, append_unit, MAX_INDEX_BYTES"
affects: [03-09, 03-11, 03-12, 03-13, 03-14, 03-15, 03-17]
tech-stack:
  added: []
  patterns:
    - "Spaltenablage mit array der Standardbibliothek, little-endian, Kopf zuletzt über tmp-Datei und os.replace"
    - "Spalten generisch über eine Spaltentabelle, damit nur areas_for_span das Attribut box liest (AST-Zählung)"
key-files:
  created:
    - backend/src/pii_redaction_backend/index/geometry.py
    - backend/src/pii_redaction_backend/index/store.py
    - backend/tests/test_index_geometry.py
    - backend/tests/test_index_store.py
  modified: []
key-decisions:
  - "PageInfo.width_pt/height_pt sind die ungedrehten CropBox-Maße; die angezeigte Seite ist das Seitenrechteck durch die Matrix (03-09 füllt sie aus page.cropbox, nicht page.rect)"
  - "Kopf hat zusätzlich den Schlüssel slots (Liste der Slot-Namen text, tail, @attr); der Slot-Code in .anc ist ein Index darauf"
  - "Breite-0-Ausweitung: nächstes Zeichen mit Breite derselben Zeile, links zuerst, dann rechts; sonst halbe Boxhöhe, mindestens MIN_WIDTH_PT 1,0"
  - "display_fraction liefert (rect, clamped), rundet nach außen (floor/ceil) und rechnet v*RECT_SCALE/Breite, damit exakte Anteile nicht um 1 kippen"
  - "Zeilengrenze = Zeichen mit NaN-Box; 03-09 muss angehängte Zeichen (Ebenen-Zweitlauf) mit eigener NaN-Grenze abtrennen, sonst verschmelzen sie mit der letzten Zeile"
requirements-completed: []
duration: ca. 45 min
completed: 2026-12-16
---

# Phase 3 Plan 05: Geometrie und Index-Ablage Summary

**Eine einzige Flächenfunktion areas_for_span für Anzeige und Schwärzung, Drehung nur in to_display (Box mal rotation_matrix mal dpi/72), und eine spaltenweise UTF-32LE/float32-Ablage in work/<job>/index mit append_unit über atomaren Kopf-Austausch.**

## Performance

- **Duration:** ca. 45 min
- **Completed:** 2026-12-16
- **Tasks:** 1 Feature (TDD: RED, GREEN)
- **Files:** 4 neu

## Accomplishments

- `areas_for_span(index, raw_range)`: eine Fläche je (Seite, Zeile), NaN-Zeichen überspringen ohne Verschiebung, Breite-0-Ausweitung, OCR-Wortbox-Erweiterung, XML-Einheiten ohne Fläche, Bereichsprüfung.
- `to_display` und `display_fraction` ohne PDF-Engine; die Matrix kommt aus `PageInfo.matrix`.
- `IndexWriter`/`load`/`append_unit`: Ordner 0700, Dateien 0600 mit O_EXCL (plus O_BINARY auf Windows, O_NOFOLLOW wo vorhanden), Größendeckel `MAX_INDEX_BYTES` (256 MiB) beim Schreiben und Lesen, über alle Einheiten; `load()` lehnt Übergröße, Spaltenlängen, unbekannte Schlüssel (Kopf, Einheit, Seite), Origin-/Visibility-/Anker-Werte, halbe Boxen, doppelte IDs, NaN im JSON ab, Meldungen ohne Inhalt.
- `Index.stream()` über `join_units`, `Index.locate(raw)` bildet Rohindex auf (Einheit, lokaler Index) ab, `Index.anchor()` liefert den `Anchor` einer XML-Stelle.
- Abbruch-Test: `os.replace` per monkeypatch gesprengt, alter Kopf bleibt, Index lädt unverändert, verwaiste Spalten werden ignoriert und beim nächsten `append_unit` entfernt (auch fremde Waisen und die tmp-Datei).
- UTF-32LE festgehalten: ASCII-Teilstring nicht in den .chr-Rohbytes, UTF-32LE-Folge schon (Grundlage 03-15).

## Task Commits

1. **RED:** `e262689` test(03-05): failing tests for the area function and the index store
2. **GREEN:** `92efa33` feat(03-05): one area function, rotation in one place and the column store

Kein REFACTOR-Commit nötig.

## Verification

- `pytest -q tests/test_index_geometry.py tests/test_index_store.py`: 90 passed, 1 skipped (Rechte-Test mit Marker linux, auf Windows übersprungen).
- Voller Lauf `uv run pytest -q`: 2678 passed, 193 skipped, Exit 0 (Ausgabe in Datei).
- ruff check und ruff format --check (Vollsatz): grün; pyright latest (gesamt): 0 Fehler; vulture: grün.
- Gegenprobe ohne das Muster der Umsetzung: Pixeltests rendern die gedrehte Seite mit PyMuPDF und suchen Tinte im Bild statt die Matrixrechnung zu wiederholen (Drehung 0, 90, 180, 270, versetzte CropBox auch mit 90 und 270); zusätzlich prüft jeder gedrehte Fall, dass die Fläche ohne Drehung NICHT über der Tinte liegt.
- Mutationsprobe: Matrix in to_display durch Identität ersetzt, 15 Tests der Drehfälle fallen, nach Wiederherstellung alle grün.
- Gemessene Probe der Recherche reproduziert: Drehung 90, Box [200, 278, 246, 306] deckt Tinte x 542 bis 556 bei 72 dpi.
- AST-Zählung: im Paket index liest genau eine Funktion `.box` (areas_for_span); Selbsttest der Zählung meldet zwei Funktionen in einer verfälschten Quelle.
- Akzeptanz-Greps: `^def areas_for_span` 1, `import pymupdf` 0, `0o600|0o700` 2, `def append_unit` 1, `os.replace` 3.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Fehlende Funktion] Kopfschlüssel slots ergänzt**
- **Found during:** GREEN
- **Issue:** Der Plan nennt einen Slot-Code in .anc, aber keine Liste der Slot-Namen; Attribut-Slots (`@{ns}name`) aus 03-06 brauchen eine Tabelle.
- **Fix:** Kopf trägt `slots` (wie parts und paths interniert über `IndexWriter.anchor_codes`); load prüft Slot-Codes gegen die Liste.
- **Files modified:** store.py
- **Commit:** 92efa33

**2. [Rule 1 - Fehler] O_BINARY beim Schreiben**
- **Found during:** GREEN (Entwurf)
- **Issue:** os.open ohne O_BINARY schreibt auf Windows im Textmodus und würde Bytes 0x0A zu 0x0D 0x0A machen.
- **Fix:** `getattr(os, "O_BINARY", 0)` in Schreib- und Leseflags.
- **Commit:** 92efa33

**3. Testkorrekturen im GREEN-Commit**
- NaN ist nicht gleich NaN: Einheiten werden im Test über die Bytes ihrer Spalten verglichen; ein Writer-Test rief close im with-Block doppelt; zwei ruff-Befunde (PT012) und pyright-Typen bei pymupdf.Matrix/rawdict im Test. Der RED-Commit enthielt diese Testmängel noch (Tests schlugen dort ohnehin am fehlenden Modul fehl).

## TDD Gate Compliance

RED `e262689` (Sammelfehler: Module fehlen) vor GREEN `92efa33`. Konform.

## Issues Encountered

- Ein versehentlicher Aufruf `python -` mit leerem Heredoc hing (Windows-App-Alias); der Abbruch per kill wurde vom Rechte-Klassifizierer abgelehnt, der Prozess blieb liegen. Keine Wirkung auf Repo oder Ergebnis; weitere Skripte liefen nur als Datei mit `python -I`.

## Known Stubs

Keine.

## Next Phase Readiness

- 03-09 füllt PageInfo aus page.cropbox (ungedreht) und page.rotation_matrix und trennt angehängte Zeichen mit einer NaN-Grenze ab.
- 03-11 nutzt IndexWriter, 03-12 nur append_unit, 03-15 sucht .chr in UTF-32LE.

## Self-Check: PASSED

- geometry.py, store.py, test_index_geometry.py, test_index_store.py vorhanden
- Commits e262689 und 92efa33 vorhanden
