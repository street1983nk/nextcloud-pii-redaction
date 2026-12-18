---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 08
subsystem: testing
tags: [schichtung, sampling, eval-harness, bericht, wilson, messebenen, zellenbesetzung, ausgabetor]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "ci/eval/metrics.py mit den sechs Kennzahlen, Wilson, Bootstrap, Messebenen und dem Zustand zu_wenig (Plan 04-03); ci/eval/holdout.py mit assert_only_aggregates (Plan 04-06); ci/corpus/sources.json (04-05) und ci/corpus/name_origins.csv (04-04) als Mengen, gegen die die Schichtung passen muss"
provides:
  - "ci/corpus/sampling.json: Sollbesetzung je Zelle, 400 gesamt, 280 Entwicklungsteil (168/56/56), 120 Holdout (72/24/24), Schwelle 30, Seed, je Zahl ihre Begruendung"
  - "Getrennte Schichtungsachsen: Entwicklungsteil Sprache mal Format mal Dokumenttyp (28 Zellen je Sprache), Holdout nur Sprache mal Format (4 Zellen je Sprache)"
  - "ci/eval/report.py: build_report, render_text, level_findings/assert_levels, vocabulary/text_findings/assert_text_safe, Provenance"
  - "Jede Zahl des Berichts traegt Messebene, Zellenbesetzung, Zustand und Wilson-Intervall; eine fehlende Zelle erscheint als gap, nie als Leerstelle"
affects: [04-09, 04-12, 04-16, 04-19, 04-21, 04-22, 05, 06, 08, 14]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "report.py rechnet nichts selbst: kein einziger Divisionsoperator im Modul, jede Zahl kommt aus metrics.py, per AST-Waechter belegt"
    - "Der Wortschatz des Ausgabetors ist geschlossen und wird NIE aus dem Bericht selbst gebaut: ein eingeschmuggelter Zellenname darf sich nicht durch sein Dastehen selbst erlauben"
    - "Jede Zahl der Schichtung steht neben ihrer Begruendung in derselben Datei, damit die Zahl nicht ohne ihren Grund weiterwandert"

key-files:
  created:
    - ci/corpus/sampling.json
    - ci/eval/report.py
    - backend/tests/test_eval_report.py
  modified: []

key-decisions:
  - "Namensherkunft ist eine Eigenschaft der Gold-Spanne, nicht des Dokuments: die Achse traegt eine Mindestbesetzung (30 Gold-Spannen und 30 Kunstpersonen je Gruppe) statt einer Dokumentzahl, weil der volle Vierfach-Kreuz 224 Zellen je Sprache gegen 168 DE-Dokumente waere"
  - "Eine Zelle mit n gleich 0 traegt nie den Zustand belastbar, auch wenn ihre Gold-Spannenzahl ueber der Schwelle liegt: ein belastbar neben einem Wert, den es nicht gibt, liest sich als Messung und ist keine"
  - "Das Herkunftsfeld (Datum, Commit, sha256) steht in meta und wird nach Form geprueft, nicht nach dem Aggregat-Muster des Tresors; nur der Rumpf des Berichts geht durch assert_only_aggregates"
  - "Die Textfassung schreibt eine Zeile je Knoten statt eine Zeile je Feld; dadurch 543 statt 4541 Zeilen, ohne dass eine Zelle wegfaellt"

patterns-established:
  - "Soll gegen Ist je Zelle wird immer mit beiden Zahlen gezeigt, nie nur als Abweichungsmerker"
  - "Ein Befund des Ausgabetors nennt Zeile und Wortstelle, nie den Wert"

requirements-completed: [REL-01]

# Metrics
duration: ~2h
completed: 2026-12-18
---

# Phase 4 Plan 08: Schichtung und Bericht des Eval-Harness Summary

**Die Schichtung steht als nachgerechnete Zahl je Zelle fest, bevor das erste Dokument gebaut wird, und der Bericht kann keine Zahl mehr ohne ihre Messebene, ihre Zellenbesetzung und ihr Wilson-Intervall ausgeben.**

## Performance

- **Duration:** rund 2 Stunden
- **Tasks:** 2 (Task 1 als eigener Commit, Task 2 als TDD mit RED- und GREEN-Tor)
- **Files modified:** 3 (alle neu)
- **Neue Tests:** 51

## Accomplishments

- **`ci/corpus/sampling.json` (123 Zeilen).** 400 Dokumente gesamt (240 DE, 80 EN, 80 FR), davon 280 im Entwicklungsteil (168/56/56) und 120 im Holdout (72/24/24, Quote 0,30 je Sprache). Das gezaehlte Raster des Entwicklungsteils ist Sprache mal Format mal Dokumenttyp, 28 Zellen je Sprache, und es geht ohne Rest auf: 28 mal 6 gleich 168, 28 mal 2 gleich 56. Das Holdout-Raster ist nur Sprache mal Format, 4 Zellen je Sprache, 18/6/6 je Zelle, ebenfalls ohne Rest. Dazu Schwelle `min_spans_per_cell` gleich 30, Mindestbesetzung 30 Kunstpersonen je Namensgruppe, konservative Untergrenze 15 Gold-Spannen je Dokument, Ziehungsseed 20261218, und je Feld ein Begruendungstext im selben Objekt.
- **`ci/eval/report.py` (646 Zeilen).** `build_report` ordnet die Gold-Spannen entlang der fuenf Achsen (Kategorie, Format, Dokumenttyp, Namensherkunft, Sprache) und des gepruefte Rasters, besetzt jede Zelle gegen die Sollbesetzung und stellt sie dar. Jede Zahl traegt `level`, `unit`, `k`, `n`, `spans`, `state`, `value` und das Wilson-Intervall. `render_text` schreibt die Textfassung, `assert_levels` und `assert_text_safe` sind die zwei Tore davor.
- **Der Bericht rechnet nichts selbst, und das ist belegt statt behauptet.** Ein AST-Waechter prueft, dass in `report.py` kein einziger Divisionsoperator steht (auch die Pfade werden deshalb mit `Path.joinpath` gebaut, nicht mit dem Schraegstrich-Operator) und dass `wilson` nur genannt, nie definiert wird. Jede Rate, jedes Intervall und jeder Zustand kommt aus `metrics.py`.
- **Gegen T-04-22 (Scheinzahl aus einer duennen Zelle):** 29 Gold-Spannen ergeben `zu_wenig` und `value: null`, 30 ergeben eine Zahl. Das Intervall bleibt in beiden Faellen stehen, weil die obere Grenze die ehrliche Aussage ueber eine duenne Zelle ist. Fehlende Zellen gegenueber `sampling.json` erscheinen als `gap` mit Soll und Ist, nie als Leerstelle; eine Zelle, deren Ist vom Soll abweicht, zeigt beide Zahlen (`documents` und `target_documents`).
- **Gegen T-04-21 (Gold-Spanne im oeffentlichen Lauf-Log):** `text_findings` prueft jedes Wort der Textfassung gegen einen geschlossenen Wortschatz aus den geschlossenen Listen von `metrics.py`, den erzeugten Rasternamen und dem festen Satz Layoutwoerter. Das Herkunftsfeld (Datum, Commit, sha256) wird vorher aus dem Text geschnitten, also geht genau die Herkunft durch, die der Bericht selbst nennt, und kein zweiter 64-Zeichen-Block. Ein Befund nennt Zeile und Wortstelle, nie den Wert. Zusaetzlich geht der Rumpf des Berichts durch `assert_only_aggregates` aus Plan 04-06, also durch ein zweites und bewusst anderes Muster.
- **Der Holdout wird anders gemessen als der Entwicklungsteil.** Nur Sprache und Format werden gegen eine Sollbesetzung geprueft; Dokumenttyp und Namensherkunft erscheinen dort als `balance_only` mit Zustand `zu_wenig` und ohne Prozentzahl, auch wenn die Zelle 100 Gold-Spannen traegt, weil ihre Besetzung nie kontrolliert wurde. Als `gap` erscheinen sie dort nie.

## Task Commits

1. **Task 1: Sollbesetzung als Datei** - `a878157` (`feat(04-08)`, `ci/corpus/sampling.json`)
2. **Task 2 RED: die Tests zuerst** - `31433bc` (`test(04-08)`, 38 failed / 10 passed; die 10 Durchlaeufer sind die Tests der schon stehenden Schichtung)
3. **Task 2 GREEN: Berichtsmodul** - `6655eb2` (`feat(04-08)`, 51 passed)

**Plan metadata:** diese SUMMARY, eigener docs-Commit. `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` bleiben dem Hauptlauf vorbehalten (Parallelbetrieb mit Plan 04-11, Auftragsregel).

## Files Created/Modified

- `ci/corpus/sampling.json` - Sollbesetzung je Zelle, getrennte Achsen fuer Entwicklungsteil und Holdout, Schwellen, Seed, je Zahl ihre Begruendung
- `ci/eval/report.py` - Tabellen je Achse, Raster je Teil, Besetzung Soll gegen Ist, Ebenenpflicht, Ausgabetor, Herkunftsfeld
- `backend/tests/test_eval_report.py` - 51 Tests: 11 zur Schichtung (jede Summe nachgezaehlt), 40 zum Bericht

## Decisions Made

- **Namensherkunft ist eine Span-Eigenschaft, keine Dokumenteigenschaft.** Der Plan nennt `name_origin` als vierte Achse der Entwicklungs-Schichtung. Eine Sollbesetzung je Dokument waere dort falsche Rechnung: ein Dokument traegt Kunstpersonen mehrerer Gruppen zugleich, und der volle Kreuz Sprache mal Format mal Dokumenttyp mal Namensherkunft waere 224 Zellen je Sprache gegen 168 DE-Dokumente. Die Achse traegt deshalb eine Mindestbesetzung (30 Gold-Spannen und 30 Kunstpersonen je Gruppe), und `sampling.json` fuehrt sie unter `strata.development_minimum_only`. Hochrechnung: 2520 DE-Spannen auf 8 Gruppen sind rund 315, 840 EN- oder FR-Spannen rund 105, beide ueber der Schwelle. Eine Gruppe ohne eine einzige Spanne erscheint im Bericht trotzdem als `gap`.
- **Eine Zelle ohne Teiler ist nie belastbar.** Siehe Abweichung 1.
- **Das Herkunftsfeld geht nicht durch das Aggregat-Muster des Tresors.** `AGGREGATE_NAME` aus `holdout.py` laesst nur kurze Namenswoerter durch, also weder ein Datum noch einen Commit noch eine sha256. Der Plan verlangt beides: die Herkunft im Bericht und die Aggregatpruefung der Ausgabe. Geloest durch Trennung: `meta` traegt die Herkunft und wird nach Form geprueft (ISO-Moment in UTC mit echter Datumspruefung, Commit 40 Hexzeichen oder leer, je Eingabe ein Name nach `NAME` und eine sha256), der Rumpf des Berichts geht durch `assert_only_aggregates`. Das deckt sich mit `holdout.py` selbst, das in seinem Oeffnungsregister ebenfalls Commit und sha256 fuehrt.
- **Die Textfassung schreibt eine Zeile je Knoten.** Eine Zeile je Feld ergab 4541 Zeilen fuer einen Entwicklungsbericht, ein Lauf-Log, das niemand liest. Jetzt stehen die Skalare eines Knotens auf einer Zeile und die Kinder darunter: 543 Zeilen, ohne dass eine Zelle wegfaellt. Die Regel bleibt allgemein, also landet auch ein Schluessel, den dieses Modul nie gesetzt hat, auf der Zeile seines Knotens, und genau daran sieht das Tor einen eingeschmuggelten Wert.
- **Der Wortschatz des Tors wird nie aus dem Bericht gebaut.** Sonst erlaubte sich ein eingeschmuggelter Zellenname durch sein blosses Dastehen selbst. Die Mutationsprobe belegt es: mit einem Wortschatz aus den Tabellenschluesseln des Berichts wird der Schmuggel eines Dokumentnamens gruen.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Eine Rate ohne Teiler meldete den Zustand belastbar**
- **Found during:** Task 2, nach dem ersten gruenen Lauf, beim Ansehen eines echten Berichts statt eines Testfalls
- **Issue:** `metrics.Rate.state` urteilt ueber die Zahl der Gold-Spannen, nicht ueber `n`. Eine Praezision ueber 40 Gold-Spannen und null Funde hat `spans` gleich 40 und `n` gleich 0, also meldete der Bericht `state: belastbar` neben `value: none`. Das liest sich wie eine Messung und ist keine.
- **Fix:** `_number` behandelt `n == 0` ebenfalls als duenn, der Zustand ist dort `zu_wenig`.
- **Files modified:** `ci/eval/report.py`, `backend/tests/test_eval_report.py`
- **Verification:** `test_a_rate_with_nothing_to_divide_never_reads_belastbar`, mit Gegenkontrolle: ein einziger Fund auf demselben Gold laesst dieselbe Rate wieder eine Zahl tragen. Mutationsprobe: ohne die Duennregel fallen 5 Tests.
- **Committed in:** `6655eb2`

**2. [Rule 2 - fehlende kritische Absicherung] Die Luecken der Achsentabellen waren nur indirekt geprueft**
- **Found during:** Task 2, Mutationsprobe an der Luecken-Logik
- **Issue:** Die Mutation "zeige in einer Achsentabelle nur die gemessenen Zellen" liess 49 von 50 Tests gruen. Der Raster-Pfad (`_grid`) und der Tabellen-Pfad (`_table`) sind zwei verschiedene Code-Wege, und nur der erste war mit einer eigenen Pruefung gedeckt. Eine Achsentabelle, die ihre unbesetzten Zellen weglaesst, verschweigt genau das, was der Plan ausgewiesen haben will.
- **Fix:** Eigener Test, der je Achse die ganze geschlossene Liste in der Tabelle verlangt und die unbesetzten Zellen als `gap` zaehlt.
- **Files modified:** `backend/tests/test_eval_report.py`
- **Verification:** `test_every_axis_table_carries_its_whole_closed_list_and_marks_the_rest_a_gap`; mit der Mutation fallen jetzt 2 Tests statt 1.
- **Committed in:** `6655eb2`

**3. [Rule 3 - blockierender Umstand] `from __future__ import annotations` zusammen mit `slots=True`**
- **Found during:** Task 2, erster Ladeversuch des Moduls
- **Issue:** `report.py` wird im Test wie jedes ci-Modul ueber `spec_from_file_location` geladen und steht dabei nicht in `sys.modules`. `dataclasses` loest die als Zeichenkette vorliegenden Annotationen ueber `sys.modules[cls.__module__]` auf und stuerzt dort ab.
- **Fix:** `from __future__ import annotations` entfernt, wie in `metrics.py`, wo es nie stand.
- **Files modified:** `ci/eval/report.py`
- **Verification:** Modul laedt, 51 Tests gruen
- **Committed in:** `6655eb2`

### Abweichung vom Wortlaut des Plans

**4. Die Pruefzeile des Plans fuer Task 1 wurde als Skript gefahren, nicht als `python -c`**
- **Issue:** `<verify><automated>` von Task 1 ist ein `uv run python -c "..."`. Die Projektregel verbietet `python -c` und `python -` ausnahmslos.
- **Fix:** Dieselben Zusicherungen laufen als Skriptdatei im Kratzverzeichnis und zusaetzlich, dauerhaft, als Tests in `backend/tests/test_eval_report.py` (die Testfassung prueft mehr als die Plan-Zeile: zusaetzlich beide Raster ohne Rest, die Quote je Sprache, die Bindung an `metrics.py` und die Hochrechnungen).
- **Begruendung:** Projektregel vor Planwortlaut; der Pruefzweck bleibt vollstaendig gedeckt und wandert aus einer Einmalzeile in ein stehendes Tor.

---

**Total deviations:** 3 auto-fixed (1x Rule 1, 1x Rule 2, 1x Rule 3) plus 1 Abweichung vom Wortlaut der Pruefzeile. Kein Punkt des Plans gestrichen, kein Umfang gekuerzt.

## Zahlenlage: was nachgerechnet wurde und was dabei auffiel

Die Zellenzahl wurde gegen die Dokumentzahl geprueft, wie beauftragt. Ergebnis:

| Pruefung | Rechnung | Ergebnis |
|---|---|---|
| Gesamt gegen Sprachen | 240 plus 80 plus 80 | 400, geht auf |
| Entwicklungsteil gegen Holdout | 280 plus 120 | 400, geht auf |
| Quote je Sprache | 240 mal 0,3 gleich 72; 80 mal 0,3 gleich 24 | geht auf, auch je Sprache |
| Entwicklungsraster DE | 28 Zellen mal 6 | 168, ohne Rest |
| Entwicklungsraster EN und FR | 28 Zellen mal 2 | je 56, ohne Rest |
| Holdout-Raster | 4 Zellen mal 18 / 6 / 6 | 72 / 24 / 24, ohne Rest |
| Feines Holdout-Raster (die korrigierte Aufteilung) | 24 Dokumente auf 28 Zellen | **nicht besetzbar**, deshalb die groeberen Achsen |
| Hochrechnung Gold-Spannen | 15 je Dokument, konservativ | DE 2520, EN und FR je 840 im Entwicklungsteil |
| Kleinste Kreuzzelle Dokumenttyp mal Namensherkunft | 2520 durch 56 bzw. 840 durch 56 | rund 45 (DE) und rund 15 (EN, FR), letztere als `zu_wenig` ausgewiesen |

**Vier Befunde, gemeldet statt glattgezogen:**

1. **Eine EN- oder FR-Zelle des Entwicklungsteils liegt exakt auf der Schwelle, nicht darueber.** 2 Dokumente mal 15 Gold-Spannen sind genau 30, die Schwelle selbst. Faellt ein einziges Dokument einer solchen Zelle unter 15 Spannen, kippt die Zelle auf `zu_wenig`. Das ist kein Rechenfehler der Schichtung, sondern ihre Kante: der Erzeuger aus Plan 04-09 muss 15 Spannen je Dokument als Untergrenze halten. Festgehalten in `sampling.json` unter `reasons.development.cells.documents_per_cell` und im Test `test_a_development_cell_of_a_foreign_language_sits_exactly_on_the_threshold`.
2. **Der volle Vierfach-Kreuz der Entwicklungs-Schichtung ist nicht besetzbar.** 4 Formate mal 7 Dokumenttypen mal 8 Namensgruppen sind 224 Zellen je Sprache gegen 168 DE-Dokumente. Aufgeloest dadurch, dass die Namensherkunft eine Span-Eigenschaft ist und eine Mindestbesetzung statt einer Dokumentzahl traegt (siehe Decisions). Das ist derselbe Fehlertyp wie die schon korrigierte 24-auf-28-Aufteilung, nur eine Ebene tiefer.
3. **Die oeffentliche Quelltabelle traegt nicht jeden Dokumenttyp in jeder Sprache.** Gezaehlt am 18.12. aus `ci/corpus/sources.json`: DE 17 Dokumente ueber 6 der 7 Typen (es fehlt `ratsvorlage`), EN 6 Dokumente ueber 3 Typen (es fehlen `buergerbrief`, `ratsvorlage`, `urteil`, `vermerk`), FR 6 Dokumente ueber 2 Typen (es fehlen 5). Die Schichtung verlangt aber alle 7 Typen in allen 3 Sprachen. Plan 04-09 schreibt diese Strukturen selbst (die Phasenregel laesst ohnehin nur Selbstverfasstes oder DL-DE/Zero ins Repo), aber fuer diese Zellen ruht die Zusage "Echtstruktur" auf der selbstverfassten Struktur und ist schwaecher. Steht als `structure_source_coverage` in `sampling.json` und wird im Test gegen `sources.json` nachgezaehlt, damit die Aussage nicht veraltet.
4. **Das Wort `format` bedeutet in `sources.json` und in `sampling.json` zwei verschiedene Dinge.** Dort `pdf` oder `zip` (wie die Quelle geladen wurde), hier `pdf_text`, `pdf_scan`, `docx`, `odt` (das Format eines Testsatz-Dokuments). Vermerkt unter `structure_source_coverage.note_on_formats`, damit niemand die eine Achse gegen die andere prueft.

Der Widerspruch, den der Auftrag erwartet hat (eine Schichtung, deren Zellenzahl nicht zur Dokumentzahl passt), steckte also nicht mehr in den 168/56/56; die Korrektur der Planung traegt. Er steckte eine Ebene tiefer, im Vierfach-Kreuz, und in der Quellenabdeckung.

## Issues Encountered

- **Eigener Regelverstoss, gemeldet:** in einer Mutationsprobe stand versehentlich ein `python - </dev/null` in der Befehlskette. Die Regel verbietet `python -` ausnahmslos. Der Aufruf hat nichts ausgefuehrt, aber die Kette blieb haengen (vermutlich der Windows-Store-Platzhalter fuer `python`), und die dahinter wartende `sed`-Mutation haette spaeter den Quelltext verfaelschen koennen. Entschaerft, indem das Muster der wartenden `sed`-Zeile im Quelltext nicht mehr vorkommt (`beside` in `extra` umbenannt) und die Sicherungskopie auf den richtigen Stand gebracht wurde; der Quelltext wurde danach geprueft. Lehre: in einer Befehlskette, die eine Datei mutiert, keinen zweiten Interpreteraufruf unterbringen.
- **Zwei fremde Dateien im Baum, nicht angefasst:** `ci/zoo/build_windows.ps1` (Plan 04-11, laeuft zeitgleich) blieb unberuehrt; kein Commit dieses Plans nennt sie.
- **Gemeinsames venv:** der volle Testlauf dauert rund 6,5 Minuten, weil zwei Plaene zeitgleich im selben Baum messen.

## Quality Gates

Im Ordner `backend`:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_eval_report.py` (RED, vor der Umsetzung) | 38 failed, 10 passed |
| `uv run pytest -q tests/test_eval_report.py` (GREEN) | 51 passed |
| `uv run pytest` (volle Suite) | 3580 passed, 274 skipped, 0 failed (Grundlinie 3528 plus meine 51 plus ein parametrisierter Fall ueber die neue Datei, siehe unten) |
| `uv run ruff check --no-cache . ../ci` | All checks passed |
| `uv run ruff format --check --no-cache . ../ci` | 229 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | kein Befund |

Grundlinie des Auftrags war 3528 passed / 274 skipped / 0 failed, und genau das ergab der Lauf vor dem ersten Commit dieses Plans. Nichts Fremdes ist dabei rot.

**Die Differenz von 52 ist aufgeklaert, nicht geschaetzt.** 3528 plus die 51 Tests dieses Plans waeren 3579; gemessen wurden 3580. Der eine zusaetzliche Fall wurde durch einen Vergleich der eingesammelten Testkennungen mit und ohne `ci/eval/report.py` benannt: `tests/test_offline.py::test_no_source_uses_a_library_network_api[ci/eval/report.py]`. Dieser Test ist ueber jede Quelldatei parametrisiert und bekommt durch das neue Modul einen Fall dazu; er ist gruen. Damit stammt kein einziger der 3580 Durchlaeufe aus einer Vermutung, und 0 davon sind fremd und rot. Der Befund aus Plan 04-03 (`ruff` und `pyright` in `ci/zoo/proof.py`, ein roter `test_collection_reads_no_files`) ist inzwischen behoben: alle statischen Tore stehen auf null.

## Positive Controls

Jedes Tor dieses Plans hat eine Gegenprobe, die es feuern laesst:

- **Schichtung:** die Gegenkontrolle zur korrigierten Aufteilung rechnet nach, dass 24 Holdout-Dokumente die 28 feinen Zellen nicht besetzen koennen; die Aussage ueber die Quellenabdeckung wird gegen `sources.json` nachgezaehlt und faellt, sobald die Tabelle sich aendert.
- **Schwelle:** 29 Gold-Spannen ergeben `zu_wenig` ohne Prozentzahl, 30 ergeben eine Zahl. Mutationsprobe: ohne die Duennregel fallen 5 Tests.
- **Luecke:** Mutationsprobe "nur gemessene Zellen zeigen" laesst 2 Tests fallen (Raster und Achsentabelle getrennt gedeckt).
- **Ebenen:** ein geloeschtes `level` und eine auf E2 gesetzte Zelle lassen `assert_levels` fallen; eine E2-Spanne im E1-Satz wird schon beim Bauen abgewiesen.
- **Ausgabetor:** vier Schmuggelproben (Gold-Wert mit Umlauten, derselbe ASCII-transkribiert, ein Dokumentname, ein Dateipfad), jede einmal als Wert und einmal als Zellenname; dazu die Probe, dass ein nicht erklaerter 64-Zeichen-Block kein erlaubtes Wort ist, und der Nachweis, dass der Befund den Wert nicht nennt. Zweites Muster: derselbe Rumpf durch `aggregate_findings` des Tresors, mit Gegenprobe an derselben Stelle. Mutationsprobe: ein aus dem Bericht gebauter Wortschatz laesst den Schmuggel eines Dokumentnamens durch.
- **Nichts Schoenes aus nichts:** null Dokumente ergeben ueberall `gap`, `value: null`, Zustand `zu_wenig` und das Intervall (0, 1); kein `belastbar` steht dann irgendwo in der Textfassung. Null Funde ergeben Leckrate 1,0 und Recall 0,0, nie 0,0 Leckrate.
- **Positivkontrolle der Messung:** eine ausgefallene Kontrolle bricht den Bericht ab, auch wenn gar keine Spanne vorliegt.
- **Unabhaengigkeit:** AST-Waechter ueber `report.py` auf Produkt- und PDF-Importe, beide mit einem praeparierten Quelltext als Gegenprobe; dazu der Waechter, dass im Modul kein Divisionsoperator steht, ebenfalls mit Gegenprobe.

## Known Stubs

Keine. Dass noch keine echten Messdaten durch den Bericht laufen, ist die Arbeitsteilung der Phase: den Testsatz bauen 04-09 bis 04-14, den Grundlauf ueber das CI-Korpus fuehrt 04-22, das Tor 04-21.

## Threat Flags

Keine neue Angriffsflaeche. Die zwei Threats des Plans sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-21 (Gold-Spanne oder Dokumenttext im Bericht) | geschlossener Wortschatz vor jeder Ausgabe, Befund nennt nur die Stelle, zweites Muster durch `assert_only_aggregates` | `test_a_gold_value_smuggled_into_a_report_turns_the_gate_red`, `test_the_finding_names_the_place_and_never_the_value`, `test_the_body_of_the_report_passes_the_gate_of_the_vault_itself` |
| T-04-22 (Scheinzahl aus einer duennen Zelle) | Schwelle 30 als Zustand `zu_wenig` ohne Prozentzahl, Soll gegen Ist je Zelle, Luecken ausgewiesen, Holdout-Ausgleichsachsen nie als Zahl | `test_a_cell_of_twentynine_gold_spans_carries_no_percentage_and_thirty_does`, `test_a_cell_that_was_never_measured_is_shown_as_a_gap_and_never_left_out`, `test_a_balance_only_cell_stays_zu_wenig_even_when_it_is_full` |

**Zwei benannte Restlichter, nicht verschwiegen:** die Kategorieachse und die Namen der erklaerten Eingaben werden nach Form geprueft (Grossbuchstaben beziehungsweise ein kurzes Wortzeichen-Wort), weil fuer beide noch keine geschlossene Liste existiert. Ein Wert in Gestalt einer Kategorie kaeme auf der Kategorieachse durch. Deshalb prueft `metrics.Span` die Kategorie jeder Gold-Spanne, deshalb vergibt sie der Erzeuger aus 04-09, und deshalb nimmt `build_report` wahlweise eine geschlossene Kategorienliste entgegen, die 04-22 setzen kann. Beides steht mit eigenem Test im Modul, einmal als Nachweis und einmal als benannte Grenze.

## Next Phase Readiness

- **Plan 04-09 und 04-12** lesen Sollbesetzung, Schwellen und Seed aus `sampling.json`; die Achsen stehen getrennt nach Teil bereit, und der Befund zur Quellenabdeckung sagt vorab, welche Strukturen selbst geschrieben werden muessen.
- **Plan 04-16** kann das lokale Manifest gegen `development.cells` und `holdout.cells` haengen, ohne die Zahlen nachzubauen.
- **Plan 04-19** zieht nach `strata.holdout` (Sprache mal Format) mit `strata.holdout_balance_only` als Ausgleich und dem Seed aus derselben Datei.
- **Plan 04-22** bekommt `build_report` und `render_text` fertig, inklusive Messebenenpflicht, Ausgabetor und dem optionalen Argument fuer die geschlossene Kategorienliste.
- **Offen und bewusst offen:** die Deckungsmengen (`coverage`) erzeugt weiterhin niemand; sie kommen in Phase 5 aus dem Pruefer (E2) und in Phase 8 aus dem Erkenner (E1).

## Self-Check: PASSED

- Alle drei Dateien liegen im Baum: `ci/corpus/sampling.json`, `ci/eval/report.py`, `backend/tests/test_eval_report.py`.
- Alle drei Commits stehen in der Historie, in dieser Reihenfolge: `a878157` (Task 1), `31433bc` (RED), `6655eb2` (GREEN).
- Kein Commit dieses Plans enthaelt eine Datei ausserhalb von `files_modified`: `a878157` nur `ci/corpus/sampling.json`, `31433bc` nur `backend/tests/test_eval_report.py`, `6655eb2` nur `ci/eval/report.py` und `backend/tests/test_eval_report.py`.
- Kein Commit loescht eine Datei (`git diff --diff-filter=D` leer).
- Nicht angefasst, wie beauftragt: `backend/pyproject.toml`, `backend/uv.lock`, `.planning/STATE.md`, `ROADMAP.md`, `REQUIREMENTS.md`, und die Dateien des zeitgleichen Plans 04-11 (`ci/zoo/build_windows.ps1`, `ci/zoo/recipes/`). Kein Docker-Lauf, kein Push, kein Merge, kein Kommentar.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
