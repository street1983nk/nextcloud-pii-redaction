---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 34
status: checkpoint
status_detail: "Task 1 und Task 2 fertig und committet (25f77ec, c2dace9), alle lokalen Gates grün. Task 3 wartet auf die Owner-Freigabe für den Push von c2dace9 auf phase-02; die Messung gap_l_02_10 entsteht erst in sandbox.yml (kein Docker auf dieser Maschine). 02-MEASUREMENTS.json und raw/02-34-bombs.log sind noch NICHT angefasst."
subsystem: sandbox, ci-measurement, test-infrastructure
tags: [gap-closure, L-02-10, AR-02-10, T-02-05, T-02-93, T-02-101, T-02-106, rlimit-as, soffice, decode-bomb]
requires: [02-21, 02-24]
provides:
  [
    Bombenbauer je Trägerform mit harmlosem Gegenstück (EMF als ODT-Bild, EMF in office:binary-data, EMF als DOCX-Medium, SVG-use-Bombe und SVG-Riesenfläche als ODT-Bild),
    reine Prüfung der Träger auf zwei unabhängigen Wegen mit Positivkontrollen,
    Containermessung test_container_bombs.py mit 14 Läufen und Messwert gap_l_02_10 (Schlüssel noch nicht in 02-MEASUREMENTS.json),
  ]
affects:
  [
    backend/tests/bomb_builders.py,
    backend/tests/test_bomb_builders.py,
    backend/tests/test_container_bombs.py,
    backend/tests/test_container_bombs_helpers.py,
  ]
tech-stack:
  added: []
  patterns:
    [
      Bombe mit vollständigem RLE8-Strom und zufälligen Paletten-Indizes, damit die deflate-Kopie des Reinigers unter ZIP_MAX_RATIO bleibt und die Bombe soffice wirklich erreicht,
      Pillow auf Raster-Plugins beschränkt (formats=...), weil das WMF-Stub-Plugin ein EMF sonst als WMF erkennt,
      Bombenurteil cap_effective aus dem VmPeak-Vergleich mit dem Gegenstück derselben Trägerform statt aus Text,
      Messwert nach jedem Lauf geschrieben, damit ein spätes rotes Gate die früheren Zahlen nicht verliert,
    ]
key-files:
  created:
    - backend/tests/bomb_builders.py
    - backend/tests/test_bomb_builders.py
    - backend/tests/test_container_bombs.py
    - backend/tests/test_container_bombs_helpers.py
  modified: []
decisions:
  - "Bildweg im PDF mit pikepdf (qpdf) statt pypdf gelesen: pypdf ist keine Projektabhängigkeit, eine Paketinstallation macht der Ausführer nicht selbst; pikepdf ist gepinnt, im Image und weder LibreOffice noch MuPDF"
  - "Zwei EMF-Größen: 50 000 x 50 000 als ZIP-Mitglied (über dem Deckel schon bei 1 Byte je Pixel), 28 000 x 28 000 in office:binary-data (lxml ohne huge_tree lehnt Textknoten über 10.000.000 Byte ab; nur in der 32-Bit-Form über dem Deckel)"
metrics:
  duration: "rund 50 min (Wiederaufnahme 15.12.2026)"
  completed: "2026-12-15 (Task 1 und 2), Task 3 offen"
---

# Phase 2 Plan 34: Bomben gegen den Speicherdeckel (L-02-10) Summary

Synthetische EMF- und SVG-Bomben je Trägerform samt harmlosem Rastergegenstück, auf zwei unabhängigen Wegen als "von der Vorprüfung nicht gemessen" belegt, und eine Containermessung mit 14 Läufen, die das Bombenurteil aus dem VmPeak-Vergleich mit dem Gegenstück ableitet; die Messung selbst wartet auf die Push-Freigabe.

## Stand

| Task | Name | Commit | Status |
|------|------|--------|--------|
| 1 | Bomben, Gegenstücke, /proc-Abtaster, zwei Wege zur Vorprüfung | 25f77ec (Abtaster schon in 0b39771, Plan 02-35) | fertig |
| 2 | Containermessung gegen 2304 MiB mit Gegenstücken und Empfindlichkeitskontrolle | c2dace9 | fertig, lokal nur gesammelt |
| 3 | Owner-Freigabe für den Push, danach Auswertung und Messwert | - | **wartet auf Owner** |

Der Abtaster `backend/tests/proc_sample.py` und `test_proc_sample.py` (Speicher-, Socket- und Zwei-Prozess-Positivkontrolle, Gegenprobe mit fremdem Namen, `fd_readable`) lagen bereits seit 0b39771 vor und wurden nicht neu gebaut.

## Was gebaut ist

**bomb_builders.py** (nur im Testlauf, nichts im Repo, `git status backend/tests/fixtures` leer):
- `emf_dib_bomb(w, h)`: EMR_STRETCHDIBITS mit 8-Bit-BI_RLE8-DIB, der Strom kodiert jeden Pixel (Zeilen aus Läufen zu 255, zufällige Indizes aus festem Seed).
- `svg_use_bomb(levels)`: Ebene k sind zwei `use` auf Ebene k-1, also 2^levels Rechtecke ohne Zyklus.
- `svg_huge_canvas(side)`: Fläche side x side mit `feGaussianBlur` über alles.
- `emf_small(side)` (24-Bit-DIB unkomprimiert) und `svg_small(side)` (PNG als data-URI): die Gegenstücke mit echtem Raster.
- `odt_with_payload(..., carrier)` für `picture`, `binary_data`, `svg_picture`, `docx_with_payload`, `odt_text_only`; alle Mitglieder gespeichert, Manifest, Content-Types und Beziehungen vollständig.

**test_bomb_builders.py** (50 Tests, jede Maschine): je Träger gültiges ZIP mit den erwarteten Mitgliedern, Rate 1, alle ZIP-Grenzen; `precheck.judge` sagt `ok`; `check_images` zählt (0, 0); der Reiniger schreibt seine Kopie ohne Ablehnung und behält die Nutzlast byteweise; zweiter Weg (Pillow nur Rasterformate, zipfile plus ElementTree, eigene Signaturtabelle) findet nichts. Positivkontrollen: echtes PNG als Mitglied (imagecheck 1 Bild UND Pillow öffnet UND Signatur gefunden) und PNG in `office:binary-data` (zweiter Weg sieht es). Größen gegen 2304 MiB gepinnt, RLE-Strom zeilenweise nachgezählt, use-Expansion zu 2^24 nachgerechnet.

**test_container_bombs.py** (14 Läufe in fester Reihenfolge plus Abschlusstest): `odt_text_only`, vier Gegenstücke, fünf Bomben unter dem Produktdeckel, vier Gegenstücke unter 256 MiB über `capped_command`. Je Lauf `run_product`, `PeakSampler(comm="soffice.bin")`, `leftovers`, `settled_zombies`, PDF-Kopie für die Bildweg-Prüfung. Gates und Urteil wie im Plan, `MARGIN_FACTOR = 1.10`, `MARGIN_KB = 20480`, BOMB-Zeile je Lauf, `record_measurement("gap_l_02_10", ...)` nach jedem Lauf.

**test_container_bombs_helpers.py** (8 Tests, jede Maschine): `pdf_drawing` an PDFs aus PyMuPDF (Text allein, Bild-XObject, Bild in Form-XObject, Vektorzeichnung) und `cap_effective` an beiden Margen, beiden Wörtern und fehlendem Gegenstück; dazu die Lauftabelle (Gegenstück vor Bombe, kleiner Deckel nur am Gegenstück).

## Verifikation lokal

- `pytest -m "not container" tests/test_bomb_builders.py tests/test_proc_sample.py tests/test_imagecheck.py tests/test_intake_zip.py`: 229 bestanden, 6 übersprungen (Linux-only Abtaster).
- Ganze lokale Suite `-m "not container"`: 2451 bestanden, 66 übersprungen, Exit 0.
- `--collect-only -m container tests/test_container_bombs.py`: 15 Einträge (14 Läufe plus Abschlusstest); lokal werden sie über die container-Marke übersprungen.
- ruff check (Vollsatz), ruff format, pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`): 0 Fehler; vulture: grün.
- `git diff --stat` nennt weder `intake/imagecheck.py` noch `test_container_ar_risks.py` noch `sandbox/profiles.py`.

## Deviations from Plan

**1. [Rule 1 - Bug] EMF-Bombe mit vollständigem, schlecht komprimierbarem RLE8-Strom statt `emf_with_dib` mit RLE8_END**
- Gefunden in Task 1: Der Reiniger (`intake/sanitize.py`) schreibt seine Kopie mit deflate Stufe 9 und prüft sie erneut mit zipcheck. Ein gleichförmiger Strom wäre in der Kopie weit über ZIP_MAX_RATIO gelandet, die Bombe wäre vor soffice mit `too_large` abgelehnt worden und das Gate "Kind lief wirklich" wäre vorab rot gewesen. Zudem behauptet ein Strom aus RLE8_END nur die Größe; jetzt kodiert er jeden Pixel, damit ein Decoder, der die Stromlänge gegen die Maße prüft, eine ehrliche Länge sieht.
- Fix: eigener EMR_STRETCHDIBITS-Bau mit korrektem cbBitsSrc und 256er-Palette; zufällige Indizes aus festem Seed. `emf` und `write_zip` aus intake_builders werden weiter importiert, intake_builders ist unverändert.
- Belegt durch `test_the_sanitizer_keeps_the_payload` (alle 10 Träger) und `test_the_emf_bomb_declares_its_size_and_encodes_every_pixel`.

**2. [Rule 3 - Blockierend] pikepdf statt pypdf für den Bildweg im PDF**
- pypdf steht weder in `pyproject.toml` noch in `uv.lock`, pyright meldete den Import als unauflösbar. Eine Paketinstallation ist von Rule 3 ausgenommen. pikepdf 10.17.0 ist gepinnt und im Image; qpdf ist weder LibreOffice (schreibt das PDF) noch MuPDF, die Unabhängigkeit der Gegenprobe bleibt damit erhalten. Die Akzeptanzzeile `grep -c "pypdf" ... >= 1` ist nur noch über den Begründungskommentar erfüllt. Falls der Owner pypdf ausdrücklich will, wäre das ein eigener Abhängigkeitsschritt.

**3. [Rule 3] Zwei EMF-Größen statt einer**: 50 000 x 50 000 für die Mitglieder, 28 000 x 28 000 in `office:binary-data`, weil lxml ohne huge_tree (xmlcheck und Reiniger) einen Textknoten über 10.000.000 Byte ablehnt. Das Base64 der Textbombe ist 8,3 MB, gepinnt im Test.

**4. [Rule 2] Zusätzliche Prüfungen**: Reiniger-Lauf je Träger (oben), Gate `as_limit == Deckel des Laufs` und `jail_marks == 0` je Lauf, Stufe `converting` als Teil von "Kind lief wirklich", und die neue Datei `test_container_bombs_helpers.py`, weil `pdf_drawing` und `cap_effective` ein Gate und ein Urteil tragen und sonst nur im Container liefen.

**5. Pillow auf Raster-Plugins beschränkt**: ohne `formats=` öffnet Pillow ein EMF über das WMF-Stub-Plugin; das hätte "kein Rasterbild" falsch rot gemacht, ohne etwas über Raster zu sagen.

## Offene Punkte für Task 3 (nach Freigabe)

- Push von c2dace9 auf phase-02, sandbox.yml auf amd64 und arm64 beobachten, BOMB-Zeilen und Messdateien beider Artefakte auswerten.
- `02-MEASUREMENTS.json` um genau `gap_l_02_10` ergänzen (vorher frisch lesen, 15 bestehende Schlüssel byteweise unverändert), `raw/02-34-bombs.log` mit BOMB-Zeilen, Negativ-greps und je Bombe einem Satz zu `cap_effective`.
- AR-02-10-Befund in dieser SUMMARY; `nein_billig` und `unklar` werden so geschrieben, nicht als "Bombe wirkt nicht".
- Risiko für den Lauf: das Gate "VmPeak des Gegenstücks über Ruhewert" ist im Plan als Gate gesetzt, obwohl die Plan-Begründung selbst rund 25 Prozent Rauschen bei kleinen Werten nennt; fällt es rot, ist das ein Befund über das Gate und wird erst nach Ursachenanalyse angepasst.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche: nur Testcode, die Bomben entstehen in tmp_path und gelangen nicht ins Repo, ins Image oder in ein Artefakt (measurements.json hält nur Namen und Zahlen).

## Self-Check: PASSED

- FOUND: backend/tests/bomb_builders.py, backend/tests/test_bomb_builders.py, backend/tests/test_container_bombs.py, backend/tests/test_container_bombs_helpers.py
- FOUND: 25f77ec, c2dace9
