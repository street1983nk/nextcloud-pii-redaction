---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 16
subsystem: testing
tags: [korpus, budget, lizenz, manifest, sha256, texterkennung, positivkontrolle, datenschutz]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "ci/corpus/build_testset.py als Erzeuger mit selbst verfassten Strukturen, LibreOffice- und Tesseract-Pfad und Positivkontrolle (04-09, 04-12); ci/corpus/testset_manifest.json mit Rechtslage und Gold-Zaehlung je Dokument (04-09, 04-12); ci/corpus/sampling.json als Sollbesetzung je Zelle und Seed (04-08); ci/eval/match.py als Abgleich mit Fingerabdruecken (04-03)"
provides:
  - "ci/corpus/ci_corpus/: 11 eingecheckte Dokumente in drei Sprachen und vier Formaten, jedes auf selbst verfasster Struktur, zusammen 486.107 Byte"
  - "ci/corpus/ci_corpus.json: Manifest mit Lizenz, Herkunft, Stufe, Werkzeugversionen, Gold-Spannen und Fallenzielen je Datei"
  - "ci/corpus/build_ci_corpus.py: der Erzeuger dieses Korpus ueber denselben Weg wie der Testsatz, mit halber Scan-Aufloesung und Positivkontrolle je Datei"
  - "ci/corpus/local_manifest.json: 380 Zeilen ueber den vollen Testsatz, sha256 und Groesse aus den Dateien gemessen, mit public und personal_data je Zeile"
  - "ci/corpus/local_manifest.py: der Erzeuger dieses Manifests, der jede Abweichung zum Erzeugermanifest zum Abbruch macht"
  - "backend/tests/test_ci_corpus_budget.py: 40 Tests, das Budget als benannte Konstante, Lizenz- und Herkunftstor, Positivkontrolle mit fremden Lesern und je Tor eine Gegenkontrolle"
affects: [04-17, 04-18, 04-19, 04-20, 04-21, 04-22, 05, 06, 08]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Ein Korpus darf nur dann in den Baum, wenn seine Lizenz aus dem Bau folgt: ausschliesslich selbst verfasste Strukturen, kein Byte einer fremden Quelle, Lizenz je Datei im Manifest und zusaetzlich ueber REUSE.toml"
    - "Die Grenze steht als benannte Konstante im Test, nie als Zahl im Vergleich, und jede Grenze hat eine Gegenkontrolle auf einem tmp-Abbild"
    - "Drei Summen statt einer: sonst isst ein Ordner den Platz des anderen auf, ohne dass eine Zahl es zeigt"
    - "Das Manifest der nur lokalen Korpora misst sha256 und Groesse selbst und schreibt sie nie aus einem anderen Manifest ab"
    - "Kein Gold-Text kommt ins Manifest, und zwar ueber eine geschlossene Feldgestalt statt ueber eine Wertsuche: es gibt kein Feld, in dem ein Name ankommen koennte"

key-files:
  created:
    - ci/corpus/build_ci_corpus.py
    - ci/corpus/ci_corpus.json
    - ci/corpus/local_manifest.py
    - ci/corpus/local_manifest.json
    - backend/tests/test_ci_corpus_budget.py
    - ci/corpus/ci_corpus/ (11 Dokumente)
  modified:
    - backend/tests/test_ci_corpus.py
    - backend/tests/test_build_testset.py

key-decisions:
  - "Die Scan-Seiten des CI-Korpus werden mit 150 statt 300 Punkten je Zoll gerendert, weil die Scan-PDF des Testsatzes gemessen 296.799 bis 447.913 Byte wiegt und die Grenze von 200 kB je Datei reisst; die Seitenzahl bleibt unangetastet, die Texterkennung findet trotzdem jede Gold-Spanne"
  - "Das Korpus wird von einem eigenen Skript gebaut (ci/corpus/build_ci_corpus.py), das die Bausteine von build_testset.py benutzt statt sie nachzubauen; ein Nachbau daneben wuerde altern"
  - "Die zwoelfte Zelle (fr/pdf_scan) bleibt leer und nennt ihren gemessenen Grund, statt mit dem englischen Sprachmodell gelesen zu werden: das waere die Messung unserer Aushilfe und nicht der Sprache"
  - "Die Positivkontrolle im Test liest mit pypdf und einem lxml-Baum, also weder mit dem Schreiber noch mit dem Leser des Erzeugers, und dazu kommt eine woertliche Suche ganz ohne Toleranz als zweite Meinung"
  - "Die Regel fuer public wurde aus dem Plantext von 04-09 nachgeschrieben und NICHT aus build_testset._public importiert; sonst pruefte der Test die Umsetzung gegen sich selbst"
  - "Die Werkzeugversionen im lokalen Manifest sind als auf diesem Rechner gemessen gekennzeichnet und behaupten nicht, die Dateien geschrieben zu haben: das Erzeugermanifest haelt keine fest"

patterns-established:
  - "Eine Ausnahme von einem Verbot nennt den Ordner, den Plan und den Grund, und sie traegt eine Gegenkontrolle, dass sie nicht leer ist: eine Ausnahme ohne Datei waere ein stiller Freibrief"
  - "Ein Grund entschuldigt eine LEERE Zelle, nie eine halb besetzte; eine halbe Zelle waere eine Zahl, die wie eine Messung aussieht"
  - "Nicht jeder Teilstringtreffer ist ein Leck: vor dem Befund wird die Zufallserwartung gerechnet"

# REL-01 traegt dieser Plan mit, abgehakt ist es nicht: die Geschwisterplaene
# derselben Phase tragen dasselbe Requirement (gsd-tools ready-ids: blocked).
requirements-carried: [REL-01]
requirements-completed: []

# Metrics
duration: ~2h
completed: 2026-12-22
status: complete
actuals:
  tokens: 126000
  tasks: 3
  commits: 4
  plan_head_before: ddebfc40e701ce52c9e7b2f5eaa66bacf28a6f23
  plan_head_after: 83f1715bd45455a1bd97945ed269c8613cf35032
---

# Phase 04 Plan 16: Lizenzklares CI-Korpus, Budget als Test, grosse Korpora nur lokal

**Elf eingecheckte Dokumente mit eindeutiger Lizenz und 198 belegten Gold-Spannen, ein Budget, das als benannte Konstante und als Test gilt, und 380 nur lokal liegende Dokumente, die ueber ein selbst gemessenes sha256-Manifest nachvollziehbar sind.**

## Performance

- **Duration:** rund 2 Stunden
- **Tasks:** 3 von 3
- **Commits:** 4 (drei Aufgaben und ein Fix eines Plankonflikts); der Dokumentations-Commit dieser Datei kommt danach

## Accomplishments

### Aufgabe 1: CI-Korpus erzeugt und eingecheckt (2a817a1)

`ci/corpus/build_ci_corpus.py` baut das kleine Korpus ueber dieselben Bausteine wie den Testsatz: dieselbe Textvorlage, dieselbe Kunstperson, derselbe LibreOffice- und Tesseract-Pfad, dieselbe Positivkontrolle. Was anders ist, steht im Quelltext und hier:

- **Nur selbst verfasste Strukturen.** Jedes Dokument steht auf `self_written_structure`, keine Echtstruktur einer fremden Quelle. Damit gehoert jede Zeile diesem Repository und die Lizenz ist eindeutig AGPL-3.0-or-later: einmal je Datei im Manifest, einmal ueber `REUSE.toml`, das `**` mit genau dieser Kennung annotiert.
- **Keine Quelle wird dabei auch nur gelesen**, auch nicht als Sperrliste. Die Sperrliste des Testsatzes zieht ihre Woerter aus den Quelldokumenten, und ein CI-Lauf hat diese Dokumente nicht.
- **11 von 12 Dokumenten**, je 18 Gold-Spannen und 8 Fallen, zusammen 198 Spannen. Verteilung als lateinisches Quadrat: jede Sprache traegt alle vier Formate und alle vier Dokumenttypen (Bescheid, Urteilsauszug, IFG-Antwort, Buergerbrief), und jedes Format traegt alle vier Typen.
- **Jede Datei hat ihre Positivkontrolle bestanden**, bevor sie liegen blieb: der Text wird mit einem fremden Leser gezogen (pdfminer.six beziehungsweise zipfile) und jede Gold-Spanne muss ueber `ci/eval/match.py` wiederzufinden sein. Ein Dokument, das durchfaellt, wird nicht nachgebessert und auch nicht stillschweigend durch ein anderes ersetzt, sondern bricht den Lauf ab.

### Aufgabe 2: Budget- und Lizenztest (1331d37)

`backend/tests/test_ci_corpus_budget.py`, die Grenzen als benannte Konstanten:

| Konstante | Wert | gemessen |
|---|---|---|
| `MAX_BYTES_PER_FILE` | 200.000 | groesste Datei 139.565 |
| `MAX_BYTES_CI_CORPUS` | 3.000.000 | 486.107 |
| `MAX_BYTES_ZOO` | 2.000.000 | 259.347 |
| `MAX_BYTES_TOGETHER` | 5.000.000 | 745.454 |

Dazu je Datei ein Manifesteintrag mit Lizenz, keine Datei ohne Eintrag, kein Eintrag ohne Datei, keine Stufe C, keine Datei ohne Stufe, jede auf selbst verfasster Struktur, jede Sprache und jedes Format besetzt, jede leere Zelle mit gemessenem Grund, und je Datei der sha256 ihres Eintrags.

### Aufgabe 3: Manifest der grossen lokalen Korpora (f5ffdbb)

`ci/corpus/local_manifest.py` misst und schreibt, `ci/corpus/local_manifest.json` steht im Baum, die 380 Dateien nicht. Je Zeile: Pfad relativ zum lokalen Verzeichnis, sha256, Groesse, Schicht, Quellen-Id, Strukturherkunft, `derivative_may_be_published`, `verbatim_share`, `personal_data`, `public` und die ZAHL der Gold-Spannen je Kategorie, Namensherkunft und Falle. Dazu Gesamtumfang, der aus den Dateien gelesene Entstehungszeitraum, die gemessenen Werkzeugversionen, der Seed und der sha256 von `gold.jsonl`.

## Messungen, nicht Behauptungen

1. **Die Aufloesung der Scan-Seiten ist eine Messung, kein Wunsch.** Mit den 300 Punkten je Zoll des Testsatzes wiegt eine Scan-PDF dieses Erzeugers gemessen 296.799 bis 447.913 Byte (aus `testset_manifest.json` ueber 80 Dateien) und reisst die Grenze von 200 kB um mehr als das Doppelte. Mit der halben Kante (1240 mal 1754) wiegen die beiden Scan-Dokumente 139.565 und 125.928 Byte, und die Texterkennung findet trotzdem 18 von 18 Spannen in beiden.

2. **Die Positivkontrolle wurde mit einem zweiten Augenpaar wiederholt und nicht nur vom Erzeuger geglaubt.** Mit pypdf (statt pdfminer) und einem lxml-Baum (statt der Auszeichnungswaesche) findet `ci/eval/match.py` **198 von 198** Spannen. Die woertliche Suche ganz ohne Toleranz findet **187 von 198**: docx und odt tragen alle 18 Spannen buchstabengetreu, die Luecken stehen im Textlayer der PDF und in der Texterkennung, am staerksten im englischen Scan mit 11 von 18. Darum steht der Boden im Test bei der Mehrheit je Dokument und nicht bei der gemessenen Zahl: 11 zu pinnen hiesse, die Tesseract-Version zu pinnen (dieselbe Lehre wie beim Baumhash und bei der Parser-Deckenhoehe).

3. **Kein Gold-Wert steht im lokalen Manifest, und das wurde nachgerechnet statt angenommen.** Gegen die 4.870 verschiedenen Gold-Werte aus `gold.jsonl` gehalten, finden sich 97 davon als Teilstring in `local_manifest.json`: **93 Hausnummern mit ein bis zwei Ziffern und 4 Postleitzahlen**, alle innerhalb von sha256-Zeichenketten. Kein einziger Wert der Kategorien PERSON, EMAIL, IBAN, ID_CARD, TAX_ID, SOCIAL_NUMBER, PHONE, DATE_OF_BIRTH, STREET oder CITY. Die Zufallserwartung dazu: in den 380 Hashes stehen gemessen **2.171 Fenster aus fuenf reinen Ziffern**, bei 378 verschiedenen Postleitzahlen sind also rund **8,1 Treffer** zu erwarten, gefunden wurden 4, also WENIGER als der Zufall hergibt. Ein Teilstringtreffer ist hier kein Leck, und keine Zeile sagt, welches Dokument welche Hausnummer traegt. Was den Text wirklich fernhaelt, ist die geschlossene Feldgestalt: es gibt kein Feld, in dem ein Name ankommen koennte.

4. **`public` steht in allen 380 Zeilen auf wahr, und der Grund ist nicht die Lizenz.** Nachgerechnet nach der Regel aus 04-09: `personal_data` ist 380 mal `none`, aber `derivative_may_be_published` ist bei 131 Zeilen falsch. Dass trotzdem jede Zeile oeffentlich ist, traegt allein der gemessene woertliche Anteil von **exakt 0,0 in allen 380 Zeilen**: kein Dokument uebernimmt einen Satz aus seiner Quelle. Faellt dieser Anteil in einem spaeteren Lauf ueber null, kippen genau diese 131 Zeilen auf nicht oeffentlich, und das Tor von Plan 04-17 muss sie dann zurueckhalten.

5. **Die Besetzung geht ohne Rest auf.** Sollbesetzung aus `sampling.json` 400, abzueglich der 8 gesperrten Zellen (7 Entwicklungszellen zu je 2 plus eine Holdoutzelle zu 6, zusammen 20) bleiben **380**, und genau 380 Zeilen liegen im Manifest. Die Rechnung steht im Test ausgeschrieben, damit eine falsche Gesamtzahl sich nicht hinter einer Summe von Summen verstecken kann.

6. **380 von 380 Dateien stimmen byteweise mit dem Erzeugermanifest ueberein** (sha256 und Groesse selbst gestreamt, 39.499.772 Byte, 6.840 Gold-Spannen, 0 Abweichungen). Damit stammen Ordner und Manifest nachweislich aus demselben Lauf.

## Deviations from Plan

### [Rule 3 - Blockierend] Zwei Tore anderer Plaene standen dem Einchecken im Weg

**1. `test_ci_corpus.py::test_no_corpus_file_is_checked_in`** verbot jede eingecheckte pdf, docx und odt ausserhalb von `ci/zoo/files/` (Owner-Entscheid 18.12., damals ausdruecklich "Ausnahme nur fuer ci/zoo/files/"). Dieser Plan checkt genau solche Dateien ein. Umsetzung: eine ZWEITE, benannte Ausnahme `ci/corpus/ci_corpus/` mit ihrer Begruendung im Quelltext, dazu die Gegenkontrolle, dass keine der beiden Ausnahmen leer ist. Das Verbot selbst bleibt fuer die grossen Korpora absolut. **Der Owner sollte wissen, dass sein Entscheid vom 18.12. hier um eine zweite Stelle erweitert wurde**, gefunden ist der Konflikt im Commit 2a817a1.

**2. `test_build_testset.py::test_no_file_of_the_generator_lies_anywhere_in_the_tree`** (Plan 04-09) verbot JEDES Dokument unterhalb von `ci/corpus/`. **Gefunden hat das die Vollsuite, nicht die Planung**, derselbe Fehlertyp wie der Konflikt 04-05 gegen 04-11 vom 18.12. Umsetzung in 83f1715: die Zusicherung fuer den Testsatz bleibt unangetastet (keines seiner 380 Dokumente darf unter irgendeinem Namen in irgendeinem Ordner liegen), geoeffnet wird genau ein Verzeichnisname, und zwei Gegenkontrollen halten das fest: der Durchgang muss das erlaubte Verzeichnis gefuellt sehen, und zwei untergeschobene Dokumente daneben und eine Ebene tiefer muessen namentlich auffallen.

### [Rule 2 - Fehlende Funktionalitaet] Zwei Erzeuger, die der Plan nicht als Datei nennt

Der Plan nennt in `files_modified` nur die Korpusdateien, die beiden Manifeste und den Test. Ein Korpus und ein Manifest ohne Rezept waeren aber nicht nachbaubar, und ein in der Sitzung weggeworfenes Skript ist kein Rezept. Deshalb liegen `ci/corpus/build_ci_corpus.py` und `ci/corpus/local_manifest.py` im Baum, beide mit Lauf-Log, Exit-Codes und Begruendung im Kopf. Muster dafuer: `ci/zoo/build_ci.py`.

### [Rule 1 - Fehler] Zwei eigene Fehler unterwegs, beide gemessen und behoben

- Die Protokollzeile des Erzeugers meldete `traps=0`, obwohl jedes Dokument 8 Fallen traegt: eine Zahl im Log, die nichts zaehlt. Behoben, bevor das Korpus entstand.
- Ein Probelauf in einen anderen Ordner ueberschrieb `ci/corpus/ci_corpus.json` mit Zeilen ueber Dateien, die im Baum gar nicht liegen. Das Manifest liegt jetzt immer NEBEN seinen Dateien.

## Befunde, die der naechste Plan kennen muss

1. **`soffice.exe --version` kehrt unter Windows nie zurueck** (zweimal in die 120-Sekunden-Grenze gelaufen, keine Ausgabe; die .exe startet nur und haengt sich ab). Die Begleitdatei `soffice.com` derselben Installation antwortet sofort. Der Erzeuger fragt deshalb die `.com`, wo sie neben der `.exe` liegt. Ohne diesen Befund kostet jeder Lauf zwei Minuten und liefert "nicht gemessen".

2. **Tesseract braucht fuer eine PDF-Ausgabe mehr als die Sprachdateien.** Ein `tessdata`-Verzeichnis mit `deu.traineddata` allein laesst den Lauf mit `no_output` enden: `pdf.ttf` und `configs/pdf` muessen danebenliegen. Vier Minuten Fehlersuche; die Zeile `PII_TESSDATA_DIR` reicht als Hinweis nicht, der Ordner muss vollstaendig sein.

3. **Byteweise Wiederholbarkeit gibt es auch hier nicht.** Zwei Laeufe desselben CI-Korpus lieferten fuer `ci-de-odt-buergerbrief.odt` 25.404 und 25.405 Byte: LibreOffice stempelt eine Entstehungszeit. Der sha256 im Manifest gilt fuer den Lauf, der das Manifest geschrieben hat; wer neu baut, schreibt das Manifest neu. Dieselbe Lehre wie in 04-09.

4. **Die lokal gemessene Tesseract-Version ist 5.4.0.20240606, das Bild pinnt 5.5.0-1+b1.** Das CI-Korpus ist also mit einer anderen Version der Texterkennung entstanden, als in CI liest. Fuer die Gold-Spannen hat das hier nichts geaendert (198 von 198), aber wer die Scan-Dokumente spaeter auf eine Zahl festnagelt, muss das wissen. LibreOffice lokal: 26.2.4.2, im Bild 26.8.3.1.

5. **Fuer Plan 04-17:** `public` und `personal_data` stehen in JEDER Zeile von `local_manifest.json`, und eine Zeile ohne eines der beiden laesst `test_every_row_carries_the_two_fields_the_api_gate_reads` rot werden. Die Regel steht im Test ausgeschrieben, nicht importiert. Siehe aber Messung 4 oben: `public` traegt derzeit der woertliche Anteil 0,0, nicht die Lizenz.

## Blocker der Phase, hier beruehrt

**Die zwoelfte Zelle des CI-Korpus (`ci/fr/pdf_scan`) ist leer geblieben**, mit dem gemessenen Grund im Manifest: `fra.traineddata` liegt in keinem der durchsuchten Verzeichnisse. Das ist derselbe offene Owner-Entscheid, der schon 20 franzoesische Scan-Dokumente des Testsatzes aufhaelt. Es wurde NICHT auf das englische Modell ausgewichen. Sobald die Sprachdatei liegt, genuegt ein Lauf von `ci/corpus/build_ci_corpus.py`; das Korpus waere dann 12 Dokumente stark und laege nach dieser Messung bei rund 620 kB, also weiterhin weit unter 3,0 MB.

Der Word-Blocker von Plan 04-11 wird von diesem Plan nicht beruehrt: hier schreibt ausschliesslich LibreOffice.

## Verification

```
cd backend && uv run pytest -q tests/test_ci_corpus_budget.py
40 passed

cd backend && uv run ruff check --no-cache ../ci tests   -> All checks passed
cd backend && uv run ruff format --check --no-cache ../ci tests -> 191 files already formatted
PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright       -> 0 errors, 0 warnings
cd backend && uv run vulture                             -> exit 0

Vollsuite ohne jede Abwahl: 3968 passed, 292 skipped, 0 failed (3:42, Exit 0)
```

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsflaeche. Die beiden Bedrohungen des Plans sind umgesetzt:

| Bedrohung | Umsetzung |
|---|---|
| T-04-42 (Korpus waechst unbemerkt ueber die Grenze) | Budget als benannte Konstante und Test ueber drei Summen, mit Gegenkontrollen auf einem tmp-Abbild |
| T-04-43 (fremdes Material gelangt ins Repo) | nur selbst verfasste Strukturen, Test gegen `origin.stage` C und gegen eine fehlende Stufe, Lizenz je Datei und ueber REUSE.toml |

## Self-Check: PASSED

- Die fuenf genannten Dateien liegen: `ci/corpus/build_ci_corpus.py`, `ci/corpus/ci_corpus.json`, `ci/corpus/local_manifest.py`, `ci/corpus/local_manifest.json`, `backend/tests/test_ci_corpus_budget.py`.
- `ci/corpus/ci_corpus/` traegt 11 Dateien, wie behauptet.
- Die vier Commits 2a817a1, 1331d37, f5ffdbb und 83f1715 sind Vorfahren von HEAD.
- Die drei Summen nachgemessen: Zoo 259.347, CI-Korpus 486.107, zusammen 745.454 Byte, alle drei unter ihrer Grenze.
