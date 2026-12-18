---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 10
subsystem: testing
tags: [leak-zoo, stage-a, libreoffice, qpdf, recipe-fidelity, container, flat-odf]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-02: ci/zoo/classes.json als Vertrag und ci/zoo/check_manifest.py; 04-07: ci/zoo/proof.py mit probe(), CHANNELS und den Helfern; 04-01: qpdf und eine kopflose Java-Laufzeit in der Teststufe, pypdf/pdfminer.six/rapidfuzz in der dev-Gruppe"
  - phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
    provides: "sandbox.yml mit dem Muster 'Make the index fixtures' (Erzeuger im Testabbild, ci/ lesend, ohne Netz, Benutzer 10001); ci/convert_corpus.py mit soffice-Aufruf, Profil je Auftrag, Zeitgrenze und Prozessgruppe"
provides:
  - "ci/zoo/build_ci.py: Erzeuger der dreizehn Stufe-A-Eintraege, ein Rezept je Klasse, Klassennachweis unmittelbar nach jeder geschriebenen Datei, Gegenkontrolle am Gegenstueck desselben Laufs"
  - "Normalisierungssperre als Code: eine Klasse mit normalise false erreicht qpdf nie, der Versuch endet im Vorlauf mit Exit 2"
  - "ci/zoo/manifest.stage_a.json: 13 Eintraege ohne sha256, mit rebuilt_each_run true; von build_ci.fragment() erzeugt und per Test gleichgehalten"
  - "ci/zoo/recipes/stage_a.md: Werkzeug, Schritte, Beleg und Grenze je Klasse in Prosa, mit den drei Messungen, die die Rezepte erklaeren"
  - "sandbox.yml-Schritt 'Build the leak zoo, stage A' und PII_ZOO in der Umgebung der Containertests"
  - "backend/tests/test_container_zoo_build.py: Regeln ueber Erzeuger und Workflow lokal, Klassennachweis an der neu gebauten Datei im Container, Messzeilen L-04"
affects: [04-13, 04-14, 04-18, 04-21, 04-22, 05-18]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Die Quelle eines Dokuments ist Text (flaches ODF), die Datei schreibt LibreOffice: kein eigener PDF-, ZIP- oder Bildschreiber unter ci/"
    - "Ein Logo entsteht als Vorschaubild eines von LibreOffice gespeicherten ODT, weil die nogui-Variante keinen Bild-Exportfilter hat"
    - "Nachweis je Kanal ueber CHANNELS statt ueber probe(): ein auf die Rohsuche gekuerzter qpdf-Eintrag ist genau der Fall, den probe() zu Recht nicht beurteilt"
    - "Ein containergebundener Test wird nie aus einer Repository-Datei parametrisiert, sondern aus einer Konstante, die ein lokaler Test gegen die Tabelle haelt"

key-files:
  created:
    - ci/zoo/build_ci.py
    - ci/zoo/recipes/stage_a.md
    - ci/zoo/manifest.stage_a.json
    - backend/tests/test_container_zoo_build.py
  modified:
    - .github/workflows/sandbox.yml
    - backend/tests/test_zoo_class_proof.py

key-decisions:
  - "Die vier Strukturvarianten kommen aus einer einzigen Quell-PDF, die alle vier Marker traegt: anders sind 'dieselbe Quelldatei' (Plan) und 'vier verschiedene Marker' (04-02) nicht zugleich zu haben, und so unterscheidet die vier Dateien wirklich nur die qpdf-Option"
  - "Der Marker steht in der Quelle der Strukturvarianten zusaetzlich als Name einer Textmarke, die als benanntes Ziel exportiert wird: nur dadurch findet die Rohsuche ihn im komprimierten Objektstrom, weil LibreOffice Seitentext als Glyphen-IDs schreibt"
  - "Z02 traegt den Marker ungetrennt neben einem weichen Trennstrich statt im ActualText: LibreOffice 26.8 schreibt ActualText ausschliesslich fuer den weichen Trennstrich, und ein zerrissener Marker wird von keinem Extraktor mehr exakt gelesen"
  - "Z06 belegt ein geteiltes Bild-XObject: eine transparente Form in der Kopfzeile wird je Seite als eigenes Form-XObject geschrieben, ein Bild dagegen einmal und von allen drei Seiten benutzt"
  - "Der Lauf-Zoo traegt beide Stufen: der Workflow kopiert die eingecheckten Stufe-B-Dateien neben die neu gebauten, damit ein --files die ganze Manifestmenge haelt und die Containertests jeden Eintrag unter PII_ZOO finden"

patterns-established:
  - "Der Nachweis gehoert hinter die Erzeugung: jede Datei wird vor der naechsten gebaut, bewiesen und gegen ihr Gegenstueck gehalten, und ein Befund nennt den Klassenschluessel, nie einen Marker"
  - "Was ein Rezept behauptet, misst der Erzeuger: ActualText-Spannen, geteilte Objektnummern, Pixelgroesse des Vorschaubildes, Fuellpfad hinter dem Text, Fundort je Kanal"

requirements-completed: [LEAK-04]

# Metrics
duration: 4h20min
completed: 2026-12-18
---

# Phase 4 Plan 10: Stufe A des Leck-Zoos Summary

**Dreizehn Zoo-Eintraege entstehen in jedem Lauf neu aus LibreOffice 26.8.3.1 und qpdf 12.2.0, beweisen sich unmittelbar nach dem Schreiben ueber ihren eigenen Kanal und bleiben am Gegenstueck desselben Laufs stumm: acht Leckklassen, die vier Strukturvarianten und die drei neutralen Gegenstuecke, dreimal im Container gemessen mit 13 von 13.**

## Performance

- **Duration:** rund 4 Stunden 20 Minuten
- **Tasks:** 3 von 3
- **Files created:** 4, modified 2
- **Neue Tests:** 12 lokal + 18 containergebunden in `backend/tests/test_container_zoo_build.py`

## Accomplishments

- **`ci/zoo/build_ci.py`**: schreibt je Klasse eine Quelle als flaches ODF (`.fodt`, also Text), laesst LibreOffice die Datei schreiben, prueft sie sofort mit `probe()`, haelt sie gegen das Gegenstueck und schreibt eine Manifestzeile plus `zoo-build.json`. Profil je Umwandlung, vorab gehaertet (Makros aus, kein aktiver Inhalt, keine Verknuepfungsaktualisierung, **Rechtschreibpruefung und automatische Silbentrennung aus**), eigene Prozessgruppe, 600 s Zeitgrenze, Gruppe wird beim Zeitablauf ganz beendet.
- **Gebaut und bewiesen (dreimal im Container, zuletzt 13/13 ok):**

| Schluessel | Klasse | Kanal, der ihn fand | Besonderheit, die gemessen wurde |
|---|---|---|---|
| `pdf_actualtext` | Z02 | `pdf_text_two:pdfminer+pypdf` | 2 ActualText-Spannen, beide mit dem weichen Trennstrich |
| `pdf_shared_header_xobject` | Z06 | `pdf_text_two:pdfminer+pypdf` | 3 Seiten, ein Bild-XObject in allen drei Ressourcen, je ein `Do` |
| `pdf_rare_glyphs` | Z08 | `pdf_text_two:pdfminer+pypdf` | beide Leser exakt, also keine Flagge `fuzzy` |
| `odt_conditional_text` | Z16 | `odf_content_raw:content.xml` (3 Fundorte) | ein Bedingungsfeld, ein versteckter Absatz |
| `odt_meta_thumbnail` | Z17 odt | `odf_content_raw:meta.xml` + `embedded_image_ocr:Thumbnails/thumbnail.png` | Vorschaubild 302x302, Tesseract liest den Marker ueber zwei Zeilen |
| `pdf_struct_plain` | Z18 | `pdf_raw_stream:raw` | `--object-streams=disable --compress-streams=n` |
| `pdf_struct_objstm` | Z18 | `pdf_raw_stream:stream 0` | der Marker steht **im komprimierten Objektstrom** |
| `pdf_struct_linear` | Z18 | `pdf_raw_stream:raw` | `--linearize` |
| `pdf_struct_encrypted` | Z18 | `pdf_raw_stream:raw`, Flagge `decrypted` | erst nach Entschluesselung mit leerem Benutzerkennwort |
| `pdf_overlay` | P1 | `pdf_text_two:pdfminer+pypdf` | schwarzer Fuellpfad **hinter** dem letzten Textblock |
| `neutral_pdf` | Gegenstueck | `pdf_text_two:pdfminer+pypdf` | kein Marker eines anderen Eintrags (`foreign_markers=0`) |
| `neutral_docx` | Gegenstueck | `zip_member_raw:word/document.xml` | dasselbe |
| `neutral_odt` | Gegenstueck | `odf_content_raw:content.xml` | dasselbe |

- **Normalisierungssperre (T-04-28):** `guard_normalise()` steht im Vorlauf des Erzeugers und ein zweites Mal unmittelbar vor jedem qpdf-Aufruf. Der Test weist nach, dass alle drei Revisionsklassen der Tabelle (`pdf_signature`, `pdf_incremental`, `pdf_acrobat_incremental`) abgelehnt werden, dass eine erlaubte Klasse dieselbe Sperre passiert und dass ein Lauf mit einer gesperrten Variante **mit Exit 2 endet, ohne ein einziges Werkzeug aufgerufen zu haben** (der Laeufer der Testfassung wirft, wenn er doch gerufen wird).
- **`ci/zoo/manifest.stage_a.json`**: 13 Eintraege, `sha256: null`, `bytes: null`, `rebuilt_each_run: true`, Herkunft mit Werkzeug, ungepinnter Version, Architekturen und Rezeptpfad, `licence: CC0-1.0`, `personal_data: none`. `check_manifest.py` meldet `entries=13 findings=0 open=16`.
- **Workflow:** der Schritt **"Build the leak zoo, stage A"** steht zwischen den Index-Fixtures und dem Serverstart, baut im Testabbild ohne Netz als Benutzer 10001, prueft alle dreizehn Dateinamen einzeln, kopiert die eingecheckten Stufe-B-Dateien daneben, haelt die ganze Manifestmenge mit `check_manifest.py --files` dagegen und setzt `PII_ZOO`; `sbx` haengt den Ordner lesend ein, der Containerlauf nennt `PII_ZOO=/zoo`.

## Drei Messungen, die die Rezepte entschieden haben

Alle am 18.12.2026 im Testabbild gemessen, bevor die Rezepte geschrieben wurden, und in
`ci/zoo/recipes/stage_a.md` festgehalten:

1. **LibreOffice schreibt Seitentext als Glyphen-IDs** (`[<01>-4<020304>...]TJ` plus ToUnicode). Eine Rohbytesuche findet in einer LibreOffice-PDF **keinen Seitentext**, auch nicht bei `--compress-streams=n`; `pypdf` und `pdfminer.six` lesen ihn beide. Darum tragen Z02, Z06 und P1 ihren Nachweis ueber `pdf_text_two`, und die Strukturvarianten brauchen ein eigenes Fahrzeug fuer die Rohsuche.
2. **ActualText nur fuer den weichen Trennstrich.** Ligaturen (auch die vorgefertigte U+FB01), `UseTaggedPDF` und `PDFUACompliance` erzeugten **kein** `/ActualText`; ein weicher Trennstrich erzeugt je Vorkommen eine `/Span`-Spanne mit `/ActualText<FEFF00AD>`, auch ohne Zeilenumbruch. Ein durch diesen Trennstrich zerrissener Marker wird von keinem der beiden Leser mehr exakt gelesen (gemessen: `AKTTEST-\nC1ENDE`).
3. **Geteilt wird ein Bild-XObject, keine Form.** Das Logo in der Kopfzeile steht als ein Objekt in den Ressourcen aller drei Seiten; eine transparente Zeichenform in derselben Kopfzeile wurde als drei Form-XObjects geschrieben (`/Tr5`, `/Tr15`, `/Tr22`), eines je Seite.

Verworfene Kandidaten, damit sie niemand erneut probiert: Listenbeschriftung mit Praefix (kein ActualText), `--convert-to png` in der nogui-Variante (kein Exportfilter), Marker in den Dokumenteigenschaften als Fahrzeug fuer die Rohsuche der objstm-Variante (steht unkomprimiert im XMP und damit in der Rohdatei, nicht im Objektstrom).

## Task Commits

1. **Task 1+2: Erzeuger, Rezepte, Strukturvarianten und Sperre** - `85483b5` (feat)
2. **Blockade fuer Task 2 behoben** - `854de28` (fix, `tests/test_zoo_class_proof.py`)
3. **Task 2: Manifest-Bruchstueck** - `4f93f70` (feat)
4. **Task 3: Containertest und Workflow-Schritt** - `20e7b03` (test)

**Plan metadata:** diese SUMMARY, eigener docs-Commit. `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` bleiben dem Hauptlauf vorbehalten (Parallelbetrieb mit Plan 04-11, Auftragsregel).

## Files Created/Modified

- `ci/zoo/build_ci.py` - Erzeuger der Stufe A: Quellen, Umwandlung, Nachweis, Gegenkontrolle, Messung, Bericht
- `ci/zoo/recipes/stage_a.md` - je Klasse Werkzeug, Schritte, Beleg, Grenze; die drei Messungen; Anleitung zum Nachbauen von Hand
- `ci/zoo/manifest.stage_a.json` - 13 Eintraege ohne Hash, mit `rebuilt_each_run`
- `backend/tests/test_container_zoo_build.py` - 12 lokale Regeln (Erzeuger, Sperre, Bruchstueck, Rezept, Marker-Hygiene, Workflow mit Selbsttests) und 18 Containerfaelle
- `.github/workflows/sandbox.yml` - Schritt "Build the leak zoo, stage A", Mount `/zoo` in `sbx`, `PII_ZOO` im Containerlauf
- `backend/tests/test_zoo_class_proof.py` - `file_of()`: ein Stufe-A-Eintrag ohne Datei ueberspringt mit sichtbarem Grund, statt zu scheitern

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blockade] Das erste Bruchstueck der Stufe A machte 39 Eintragstests rot**
- **Found during:** Task 2, unmittelbar nach dem Schreiben von `manifest.stage_a.json`
- **Issue:** `delivered()` in `tests/test_zoo_class_proof.py` (Plan 04-07) nimmt jeden Eintrag eines Bruchstuecks als "geliefert" und laesst `pytest.fail`, wenn die genannte Datei fehlt. Die Dateien der Stufe A stehen aber ausdruecklich nie im Baum, sondern in `PII_ZOO` eines CI-Laufs; genau deshalb duldet `ci/zoo/check_manifest.py` eine fehlende Stufe-A-Datei (Zeile 183 bis 186). Mit dem Bruchstueck fielen lokal **39 Tests** aus (13 Eintragstests und 26 Gegenkontrollen, letztere weil das Gegenstueck `neutral_pdf` als geliefert galt).
- **Fix:** `file_of(key, files)` ueberspringt einen Stufe-A-Eintrag mit sichtbarem Grund, wenn der Lauf kein `PII_ZOO` traegt, und scheitert wie bisher fuer Stufe B und fuer einen Lauf, der den Zoo wirklich baut. Beide Eintragstests gehen jetzt ueber diese eine Stelle.
- **Files modified:** `backend/tests/test_zoo_class_proof.py` (Datei des Plans 04-07, ausserhalb meiner `files_modified`: **bitte gegenlesen**)
- **Verification:** `uv run pytest -q -rs -m "not container" tests/test_zoo_class_proof.py tests/test_zoo_manifest.py` ergibt wieder 68 passed, 55 skipped, und jeder uebersprungene Eintrag nennt seinen Grund
- **Committed in:** `854de28`

**2. [Rule 1 - Fehler] Der Nachweis je Kanal lief gegen Fallgrube 1 und meldete "nichts gefunden"**
- **Found during:** erster Containerlauf, `pdf_struct_encrypted`
- **Issue:** `per_channel()` hat zuerst `probe()` mit einem auf einen Kanal gekuerzten Eintrag gerufen. Fuer die Rohsuche einer mit qpdf gebauten Klasse ist genau das der Fall, den `probe()` verweigert (`libqpdf_echo_only`, T-04-19); der Erzeuger las die Verweigerung als "der Kanal findet nichts" und brach ab.
- **Fix:** ein einzelner Kanal wird ueber `CHANNELS[kind](spec, blob, markers)` gemessen, der dafuer vorgesehene Einstieg aus 04-07. Das Urteil ueber die Datei bleibt bei `probe()` mit dem ganzen Eintrag.
- **Files modified:** `ci/zoo/build_ci.py`
- **Verification:** Containerlauf, Messzeile `l_04_zoo_struct_channels`: je Variante `pdf_raw_stream:1 pdf_text_two:1`
- **Committed in:** `85483b5`

**3. [Rule 1 - stiller Fehler] Ein containergebundener Test darf nicht aus der Klassentabelle parametrisiert werden**
- **Found during:** Volllauf der Suite
- **Issue:** `@pytest.mark.parametrize("key", plan_keys())` las `ci/zoo/classes.json` beim Import. `tests/test_collection_reads_no_files.py` (Plan 02-12) verlangt, dass die Sammlung des Containerlaufs **dieselbe Zahl** Containerfaelle auswaehlt wie im vollen Baum; im Abbild ohne `ci/` waeren es 13 Faelle weniger gewesen, und zwar stumm.
- **Fix:** die dreizehn Schluessel stehen als Konstante `STAGE_A_KEYS` im Testmodul, und ein lokaler Test haelt sie gegen die Tabelle und gegen die Rezepte des Erzeugers. Zusaetzlich sagt ein Containerfall laut, wenn die Parametrisierung leer waere.
- **Files modified:** `backend/tests/test_container_zoo_build.py`
- **Verification:** `uv run pytest -q tests/test_collection_reads_no_files.py` ergibt 2 passed
- **Committed in:** `20e7b03`

**4. [Rule 3 - Blockade] Ein `--files` muss beide Stufen finden**
- **Found during:** Containerlauf der neuen Tests, nachdem Plan 04-11 sein Bruchstueck der Stufe B abgelegt hatte
- **Issue:** `check_manifest.py --files <lauf>` gilt fuer **alle** Bruchstuecke. Die Dateien der Stufe B stehen aber im Repository (`ci/zoo/files/`), die der Stufe A im Lauf-Ordner; mit `--files` auf den Lauf-Ordner meldete der Pruefer die Stufe-B-Dateien als fehlend (Exit 2). Dasselbe haette auch `delivered()` im Container getroffen, das jeden Eintrag unter `PII_ZOO` sucht.
- **Fix:** der Workflow-Schritt kopiert `ci/zoo/files/.` neben die neu gebauten Dateien. Der Zoo des Laufs traegt damit beide Haelften, ein `--files` haelt die ganze Manifestmenge, und die Containertests der Stufe B finden ihre Dateien ebenfalls unter `PII_ZOO`.
- **Files modified:** `.github/workflows/sandbox.yml`
- **Verification:** Containerlauf mit beiden Haelften im Zoo: 18 passed, `check_manifest.py ... --files /zoo` endet mit 0
- **Committed in:** `20e7b03`

### Festlegungen, die der Plan offen liess

**5. Eine Quelle mit vier Markern.** Der Plan und die Recherche sagen "dieselbe Quelldatei", die Klassentabelle gibt jeder Variante einen eigenen Marker. Die Quelle traegt deshalb alle vier; dadurch unterscheidet die vier Dateien wirklich nur die qpdf-Option. Jede Variante belegt im Manifest nur ihren eigenen Marker.

**6. Textmarken als Fahrzeug der Rohsuche.** Ohne sie faende `pdf_raw_stream` in einer LibreOffice-PDF nichts (Messung 1). Der erste Versuch, den Marker ueber die Dokumenteigenschaften einzubringen, war messbar schwaecher: XMP bleibt auch bei `--compress-streams=y` unkomprimiert, der Fund stand also in der Rohdatei und nicht im Objektstrom. Mit der Textmarke als benanntem Ziel steht er dort, wo die Klasse ihn verlangt.

**7. Der Marker von Z02 steht neben dem ActualText, nicht darin.** Begruendung und Grenze stehen oben unter Messung 2 und ausfuehrlich im Rezept. Wer den Kanarienwert **im** ActualText braucht, braucht Word (Stufe B); mit LibreOffice ist er nicht zu haben, ohne den Marker zu zerreissen, und ein zerrissener Marker wird von keinem Extraktor mehr exakt gelesen.

---

**Total deviations:** 4 auto-fixed (2x Rule 1, 2x Rule 3), 3 Festlegungen
**Impact on plan:** kein Umfang gekuerzt, keine Klasse weggelassen. Befund 1 betrifft eine fremde Datei und ist der einzige Eingriff ausserhalb der `files_modified` dieses Plans.

## Issues Encountered

- **Das vorhandene Abbild `pii-sandbox:t0314` war aelter als Plan 04-01:** kein `qpdf`, keine Java-Laufzeit, kein `pypdf` im venv. Die Teststufe wurde deshalb neu gebaut (`pii-sandbox:zoo0410`, `docker build --target test`); dort stehen `/app/tool-versions.txt` mit `qpdf version 12.2.0` und `openjdk version 21...` sowie die dev-Gruppe. Alle Messungen dieses Plans stammen aus diesem Abbild.
- **Zwei eigene Verstoesse gegen die Owner-Regel vom 14.11.2026 (Agenten nie `python -` oder `python -c`):** einmal `uv run python -c` fuer eine Versionsabfrage, einmal ein leerer `python - <<EOF`-Aufruf in einer Befehlskette, der am Windows-Store-Stub von `python` haengen blieb und als Hintergrundprozess beendet werden musste (die Berechtigung dafuer wurde verweigert, der Prozess wartet folgenlos auf stdin). Danach nur noch Skriptdateien im Scratchpad und `sed`. Wirkung am Ergebnis: keine.
- **Parallelbetrieb mit Plan 04-11:** waehrend dieses Laufs entstanden `ci/zoo/files/`, `ci/zoo/manifest.stage_b.json`, `ci/zoo/recipes/stage_b.md`, `ci/zoo/build_windows.ps1`, `backend/tests/test_zoo_stage_b.py` und `backend/tests/test_zoo_cross_phase3.py`. Keine davon wurde von mir angefasst; der ruff-Befund `tests/test_zoo_stage_b.py:227 PT006` und die Tests dieses Plans gehoeren dorthin. `backend/pyproject.toml` und `backend/uv.lock` wurden nicht angefasst.
- **Zwei fremde Fehlschlaege, beide notiert und keiner behoben** (Regel: nur Befunde der eigenen Aenderung beheben): das Zeitlimit in `tests/test_index_office_display.py::test_a_very_deep_chain_resolves_fast` (Phase 3, 32 bis 69 s gegen 30 s, dreimal reproduziert, auch mit leerer Maschine) und der Widerspruch zwischen den eingecheckten Stufe-B-PDF des Plans 04-11 (`1139aa2`) und der Regel aus Plan 04-05, dass keine `*.pdf` eingecheckt sein darf (`tests/test_ci_corpus.py::test_no_corpus_file_is_checked_in`). Der zweite ist ein echter Planungskonflikt dieser Phase und braucht eine Entscheidung: entweder die Ausnahme fuer `ci/zoo/files/` in der Regel oder ein anderer Ort fuer die Stufe B.

## Quality Gates

Im Ordner `backend`, vor den Commits:

| Tor | Ergebnis |
|---|---|
| `uv run pytest` (Volllauf nach dem letzten Commit) | 3617 passed, 301 skipped, **2 failed, beide fremd** (siehe unten) |
| `uv run pytest -q -m "not container" tests/test_container_zoo_build.py` | 12 passed, 18 deselected |
| `uv run pytest -q -m "not container" tests/test_container_zoo_build.py tests/test_workflows.py tests/test_zoo_class_proof.py tests/test_zoo_manifest.py` | 145 passed, 53 skipped, 20 deselected |
| `uv run pytest -q tests/test_collection_reads_no_files.py` | 2 passed |
| `uv run ruff check --no-cache . ../ci` | nur `tests/test_zoo_stage_b.py:227 PT006` (Plan 04-11, fremd) |
| `uv run ruff format --check --no-cache . ../ci` | 234 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | kein Befund |
| `python ci/zoo/check_manifest.py ci/zoo` | exit 0, `entries=13 findings=0 open=16` |
| Erzeuger im Container (dreimal) | `ZOO-BUILD-TOTAL entries=13 ok=13`, zuletzt `ms=506976` unter Last, allein `ms=124097` |
| Containertests im Abbild (`-m container`, `ci/` und `/zoo` eingehaengt) | 18 passed, 12 deselected |

Gegen die Grundlinie der Welle (3580 passed, 274 skipped, 0 failed): **3617 passed, 301 skipped**, der Zuwachs stammt aus diesem Plan (12 lokale Tests) und aus Plan 04-11. Die zwei roten Tests gehoeren beide nicht zu diesem Plan:

| Fehlschlag | Woher | Belegt |
|---|---|---|
| `tests/test_ci_corpus.py::test_no_corpus_file_is_checked_in` | Plan 04-11 hat mit `1139aa2` drei PDF unter `ci/zoo/files/` eingecheckt; die Regel aus Plan 04-05 verbietet jede eingecheckte `*.pdf`, `*.docx`, `*.odt`, `*.zip`. Ein echter Widerspruch zwischen zwei Plaenen dieser Phase, den der Owner oder Plan 04-21 entscheiden muss | `git ls-files "*.pdf"` nennt genau die drei Dateien des Plans 04-11; Stufe A checkt keine einzige Datei ein |
| `tests/test_index_office_display.py::test_a_very_deep_chain_resolves_fast` | Phase 3, zuletzt heute 04:35 geaendert; braucht fuer 20 000 Stilglieder 32 bis 69 s und verlangt unter 30 s | dreimal reproduziert, auch mit leerer Maschine und ohne Container (60,2 s); liegt in keinem Importpfad dieses Plans |

## Positive Controls

- **Normalisierungssperre:** alle drei Revisionsklassen werden abgelehnt, eine erlaubte Klasse nicht; ein Lauf mit gesperrter Variante endet mit Exit 2, **ohne** ein Werkzeug aufgerufen zu haben (der Testlaeufer wirft, wenn er gerufen wird), und legt kein Verzeichnis an.
- **Rezeptvollstaendigkeit:** eine Tabelle, in der ein weiterer Eintrag diesem Plan zugeschlagen wird, laesst den Vorlauf mit dem Namen dieses Eintrags scheitern.
- **Gegenkontrolle:** jede Klasse wird gegen das Gegenstueck desselben Laufs gehalten (`counter=clean`), und jedes Gegenstueck belegt zugleich seinen **eigenen** Kanarienwert, ist also nachweislich gebaut und nicht leer. Zusaetzlich: in einem Gegenstueck steht kein Marker eines anderen Eintrags (`foreign_markers=0`).
- **Marker-Hygiene:** keiner der 44 Marker steht im Quelltext des Erzeugers oder in einer gedruckten Zeile; dieselbe Suche findet alle 44 in `classes.json` (Positivkontrolle). Die Messzeilen nennen Fundort, Kanal und Stelle, der Marker erscheint nur als `fingerprint()`.
- **Workflow-Regeln:** jede der acht Regeln ueber den Schritt wird an einer veraenderten Fassung von `sandbox.yml` ausgeloest (ohne Schritt, ci/ schreibbar, ohne Mount, ohne `PII_ZOO`, mit Netz, als root, ohne Manifestpruefung).
- **Nachweis im Container:** `embedded_image_ocr` liest den Marker aus dem Vorschaubild wirklich (Tesseract 5.5.0), und derselbe Kanal findet im neutralen ODT nichts.

## Known Stubs

Keine. Dass die Dateien der Stufe A nicht im Baum stehen, ist kein Stub, sondern die Festlegung des Dreistufenmodells: `rebuilt_each_run` sagt es im Bruchstueck, `check_manifest.py` duldet es, und der Lauf baut sie.

## Threat Flags

Keine neue Angriffsflaeche ausserhalb des Registers dieses Plans. Die drei Threats sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-27 (stille Verhaltensaenderung von LibreOffice) | Rezept-Treue in jedem Lauf, Versionen als Messzeile und in `zoo-build.json`, je Klasse eine gemessene Zahl statt einer Behauptung | `ZOO-BUILD`-Zeilen, `l_04_zoo_stage_a_tools`, `test_l_04_every_class_of_stage_a_proves_itself_at_the_file_of_this_run` |
| T-04-28 (Normalisierung zerstoert die Klasse) | Sperre im Vorlauf und vor jedem qpdf-Aufruf, Abbruch mit Exit 2 | `test_the_normalisation_lock_refuses_every_revision_class`, `test_the_builder_ends_with_two_and_builds_nothing_when_a_variant_is_locked` |
| T-04-29 (Markerwert im oeffentlichen Lauf-Log) | nur Fundorte, Kanaele und Stellen in jeder Zeile; `fingerprint()` in den Messzeilen; kein Marker im Quelltext des Erzeugers | `test_no_canary_value_stands_in_the_builder_or_in_a_line_it_prints` |

## Next Phase Readiness

- **04-13** (Signatur Z05, inkrementell P2) kann `build_ci.py` als Muster nehmen: Profil, Prozessgruppe, Nachweis hinter der Erzeugung und die Sperre stehen; beide Klassen tragen `normalise: false` und werden von der Sperre ausdruecklich geschuetzt.
- **04-14** (MRC Z09) findet in `source_meta_thumbnail` die gemessene Groesse, bei der Tesseract aus einem LibreOffice-Bild liest.
- **04-18** haengt `ci/` in die Teststufe ein; danach laufen die 18 Containerfaelle dieses Plans und die zwei von 04-07 im echten Lauf. Ohne den Mount sagen sie es beim Namen, statt still zu verschwinden.
- **04-21** hat mit `manifest.stage_a.json` 13 der 29 Eintraege; offen bleiben 16 (`--strict` nennt sie namentlich).
- **Phase 5 (05-18)** bekommt dreizehn Dateien, deren Fundort je Kanal gemessen ist, und drei Gegenstuecke fuer die Gegenrichtung des Mutationstors.

## Self-Check: PASSED

- Alle vier neuen Dateien liegen im Baum: `ci/zoo/build_ci.py`, `ci/zoo/recipes/stage_a.md`, `ci/zoo/manifest.stage_a.json`, `backend/tests/test_container_zoo_build.py`.
- Alle vier Commits stehen in der Historie: `85483b5`, `854de28`, `4f93f70`, `20e7b03`.
- Ausser `backend/tests/test_zoo_class_proof.py` (Befund 1, begruendet und eigener Commit) enthaelt kein Commit eine Datei ausserhalb der `files_modified` dieses Plans; `backend/pyproject.toml`, `backend/uv.lock`, `.planning/STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` wurden nicht angefasst.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
