---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 34
status: complete
status_detail: "Owner-Freigabe 'push 93ace5b' (15.12.2026), Lauf 49637224913. Attempt 1: alle 15 Tests von test_container_bombs.py grün auf amd64 und arm64, der amd64-Job aber rot allein durch den vorbestehenden Abtast-Wettlauf im Flutwächtertest aus 02-26 (test_container_groupwatch.py:517). Owner 'rerun amd64': Attempt 2 (Job 152924522405) grün, 123 bestanden, BOMB-Werte auf wenige kB gleich. gap_l_02_10 (Stand Attempt 1) in 02-MEASUREMENTS.json, Protokoll raw/02-34-bombs.log mit beiden Attempts, AR-02-10-Befund unten. Der Wettlauf bleibt als eigener Schritt in deferred-items.md."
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
  modified:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-34-bombs.log
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/deferred-items.md
decisions:
  - "Bildweg im PDF mit pikepdf (qpdf) statt pypdf gelesen: pypdf ist keine Projektabhängigkeit, eine Paketinstallation macht der Ausführer nicht selbst; pikepdf ist gepinnt, im Image und weder LibreOffice noch MuPDF"
  - "Zwei EMF-Größen: 50 000 x 50 000 als ZIP-Mitglied (über dem Deckel schon bei 1 Byte je Pixel), 28 000 x 28 000 in office:binary-data (lxml ohne huge_tree lehnt Textknoten über 10.000.000 Byte ab; nur in der 32-Bit-Form über dem Deckel)"
metrics:
  duration: "rund 50 min (Wiederaufnahme 15.12.2026)"
  completed: "2026-12-15"
---

# Phase 2 Plan 34: Bomben gegen den Speicherdeckel (L-02-10) Summary

Synthetische EMF- und SVG-Bomben je Trägerform samt harmlosem Rastergegenstück, auf zwei unabhängigen Wegen als "von der Vorprüfung nicht gemessen" belegt, und eine Containermessung mit 14 Läufen, die das Bombenurteil aus dem VmPeak-Vergleich mit dem Gegenstück ableitet; die Messung selbst wartet auf die Push-Freigabe.

## Stand

| Task | Name | Commit | Status |
|------|------|--------|--------|
| 1 | Bomben, Gegenstücke, /proc-Abtaster, zwei Wege zur Vorprüfung | 25f77ec (Abtaster schon in 0b39771, Plan 02-35) | fertig |
| 2 | Containermessung gegen 2304 MiB mit Gegenstücken und Empfindlichkeitskontrolle | c2dace9 | fertig, lokal nur gesammelt |
| 3 | Owner-Freigabe für den Push, danach Auswertung und Messwert | Freigabe "push 93ace5b", Lauf 49637224913 (Attempt 1 und Rerun amd64 Attempt 2); Auswertung bbc5848 und Abschluss-Commit | fertig |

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

## Task 3: Lauf 49637224913 auf 93ace5b

Freigabewort: "push 93ace5b" (Owner, 15.12.2026), origin/phase-02 = 93ace5b.

| Job | Ergebnis | test_container_bombs.py |
|-----|----------|-------------------------|
| Container suite arm64 (152874368486) | success, 122 bestanden, 1 übersprungen | 15 von 15 grün |
| Container suite amd64 (152874367909) | failure, 1 rot, 122 bestanden | 15 von 15 grün |

Der rote Test auf amd64 ist `test_l_02_01_a_fork_flood_ends_at_the_watcher_in_under_two_seconds[detect]` aus Plan 02-26 (`test_container_groupwatch.py:517`, "no sample saw the group over the limit"). Das Produkt hat richtig gehandelt: over_limit, SIGKILL, 0 Reste, 0 Zombies. Gescheitert ist das Abtast-Gate des Tests: Der Abtaster sah die Gruppe nur bis 61 von 64, bevor der Wächter sie beendete. Dieses Fenster bestand schon vorher: In Lauf 49590870030 (amd64) zeigt dieselbe Messung `kill_ms_log` -7 und -20. 02-34 ändert keine Datei von groupwatch. Der Befund steht in `deferred-items.md`, gefixt ist nichts (Scope-Regel).

Das VmPeak-über-Ruhewert-Gate der Gegenstücke hielt auf beiden Architekturen: 16,9 bis 21,6 MB über dem Ruheträger, stabil zwischen den Gegenstücken. Das befürchtete Rauschen trat nicht auf.

Ausgewertet: `02-MEASUREMENTS.json` um genau `gap_l_02_10` ergänzt (`amd64`, `arm64` je mit allen 14 Fällen, `vmpeak_idle_kb`, Margen, `complete: true`; `run`, `sha`, `note` mit "Does not prove"). Die ersten 306.000 Byte der Datei sind hashgleich, alle 15 Altschlüssel wertgleich. Protokoll in `raw/02-34-bombs.log`: 28 BOMB-Zeilen, Negativ-greps (Zombies 0, Reste 0, too_large 0) und je Bombe ein begründender Satz.

### Messwerte (VmPeak in kB, amd64 / arm64)

| Lauf | Ergebnis | soffice-Ende | VmPeak | Gegenstück | Zeit s | PDF-Bilder / Operatoren | cap_effective |
|------|----------|--------------|--------|------------|--------|-------------------------|---------------|
| odt_text_only (Ruhewert) | review | pdf | 321268 / 326084 | - | 1,6 / 1,9 | 0 / 18 | - |
| Gegenstücke (4) | review | pdf | 338176 bis 342984 / 343056 bis 347708 | - | 1,6 / 1,9 bis 2,1 | 1 / 29 | - |
| Gegenstücke unter 256 MiB (4) | failed/render_failed | exit 1 | 250204 bis 250280 / 255564 bis 255720 | - | 1,1 / 1,3 | - | - |
| svg_use_odt (2^24 Formen) | failed/render_failed | exit 134 / 139 | 2359188 / 2359232 | 338176 / 343060 | 11,5 / 11,7 | - | **ja** |
| emf_odt_binary_data (28000²) | review | pdf | 1417076 / 1422012 | 338180 / 343056 | 23,5 / 27,0 | 1 / 29 | unklar |
| emf_odt_picture (50000²) | review | pdf | 395420 / 400304 | 338180 / 343156 | 3,1 / 3,2 | 0 / 18 | unklar |
| emf_docx_media (50000²) | review | pdf | 400168 / 404892 | 342984 / 347708 | 3,1 / 3,3 | 0 / 18 | unklar |
| svg_huge_odt (60000²) | review | pdf | 405176 / 410288 | 338176 / 343060 | 1,7 / 2,0 | 1 / 29 | unklar |

Alle 28 Läufe: 0 Reste, 0 Zombies, as_limit gleich dem Deckel des Laufs, samples 17 bis 14797.

## AR-02-10: Befund (Form des AR-Abschnitts)

**Messwert (Lauf 49637224913, 93ace5b, beide Architekturen gleichlautend):**
- **SVG-use-Bombe:** Der Deckel wirkt (`ja`). soffice wächst bis an den Deckel selbst (VmPeak 2.359.188 kB bzw. 2.359.232 kB, der Deckel liegt bei 2.359.296 kB) und endet mit Abbruch (exit 134 bzw. 139) nach rund 11,5 s. Ergebnis `render_failed`, nichts bleibt zurück.
- **EMF in office:binary-data (28.000 x 28.000):** LibreOffice dekodiert das Bild vollständig, mit Bild im PDF. Das kostet rund 1,08 GB über dem Gegenstück (VmPeak 1,42 GB) und 23,5 bis 27 s, bleibt aber unter dem Deckel und endet `review`. Urteil `unklar` nach der Planregel (review UND Marge überschritten). Lesart: Die Bombe wirkt, in dieser Größe aber unterhalb von 2304 MiB.
- **EMF 50.000 x 50.000 als ODT-Bild und als DOCX-Medium:** `review` mit nur rund 57 MB über dem Gegenstück. Das PDF hat 0 Bilder und 18 Operatoren wie der Ruheträger. LibreOffice hat das Bild also verworfen statt dekodiert. Urteil `unklar` (Marge knapp überschritten); nach dem PDF ist es eher "billig, weil nicht dekodiert".
- **SVG-Riesenfläche mit Weichzeichner:** `review`, rund 67 MB über dem Gegenstück, Bild im PDF, 2 s. Die Rasterung war billig. Urteil `unklar` (Marge knapp überschritten).

**Restwirkung:**
- Eine Bombe, die den Deckel erreicht, kostet den einzigen Arbeitsprozess rund 12 s und endet als `render_failed` ohne Hinweis "zu groß".
- Eine Bombe unter dem Deckel kann knapp 1,1 GB zusätzlich und rund 25 s belegen und endet als normales `review`. Auf einem kleinen Host trägt das der RAM-Wächter, nicht der Deckel.
- Ein überzogen großes EMF-Bild fehlt im Ergebnis-PDF stillschweigend. Der Nutzer sieht ein Dokument ohne dieses Bild, und die Prüfseite zeigt die Lücke nicht als solche an.

**Bedingung für Neubewertung:**
- ein Wechsel der LibreOffice-Hauptversion (SOFFICE-GATE, AR-02-14);
- eine Änderung des soffice-Deckels in profiles.py;
- eine Bombe in einem hier nicht gemessenen Träger (WMF, EMF+, SVM, SVGZ, verschachteltes ZIP) oder in einer Größe zwischen 28.000² und 50.000², bei der LibreOffice dekodiert und über den Deckel kommt;
- jeder Bericht über ein fehlendes Bild in einem Ergebnis-PDF.

**Nicht bewiesen:**
- welcher Codepfad von LibreOffice das 50.000²-Bild verwirft und wo seine Grenze liegt;
- das Verhalten anderer Größen und Träger.

`02-ACCEPTED-RISKS.md` fasst dieser Plan nicht an (Planvorgabe); die Übernahme ist Owner-Sache.

## Rerun amd64 (Owner "rerun amd64", 15.12.2026)

- `gh run rerun 49637224913 --failed`, Attempt 2: Container suite amd64 (Job 152924522405) success, 123 bestanden. Container suite arm64 (Job 152924524944) success.
- Der Erstlauf (Attempt 1, Job 152874367909) scheiterte allein am vorbestehenden Abtast-Wettlauf im Flutwächtertest aus 02-26. Im Rerun ist derselbe Test grün: `l_02_01_flood_watch_detect` mit peak 271, kill_ms_sampler 226, kill_ms_log 171.
- Die Bombenwerte von Attempt 2 stimmen mit Attempt 1 auf wenige kB überein (svg_use_odt 2.359.180 gegen 2.359.188 kB, emf_odt_binary_data 1.417.080 gegen 1.417.076 kB). Wieder 0 Reste, 0 Zombies, kein too_large. Die 14 Zeilen stehen im Protokoll.
- `gap_l_02_10` in 02-MEASUREMENTS.json bleibt auf dem Stand von Attempt 1.
- Der Wettlauf im Flutwächtertest bleibt als eigener Schritt in `deferred-items.md`; er ist ein Zufallsfenster und nicht behoben.

## Hinweis für später

Ein überzogen großes EMF-Bild fehlt stillschweigend im PDF (Restwirkung oben). Ob das einen Nutzerhinweis braucht, gehört zur Prüfseite in einer späteren Phase und ist hier nur gemeldet.

SAFE-01, SAFE-02 und SAFE-04 bleiben in REQUIREMENTS.md offen, wie bei den übrigen Plänen der Phase. Sie werden mit der Phasenprüfung abgehakt.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsfläche: nur Testcode, die Bomben entstehen in tmp_path und gelangen nicht ins Repo, ins Image oder in ein Artefakt (measurements.json hält nur Namen und Zahlen).

## Self-Check: PASSED

- FOUND: backend/tests/bomb_builders.py, backend/tests/test_bomb_builders.py, backend/tests/test_container_bombs.py, backend/tests/test_container_bombs_helpers.py
- FOUND: 25f77ec, c2dace9, 93ace5b (origin/phase-02)
- FOUND: gap_l_02_10 in 02-MEASUREMENTS.json (16 Schlüssel, 15 alte wertgleich), raw/02-34-bombs.log (28 BOMB-Zeilen)
