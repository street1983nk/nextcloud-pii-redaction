---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 22
subsystem: testing
tags: [eval-harness, leak-rate, recall, wilson, stratification, ci-corpus, positive-control]

requires:
  - phase: 04-08
    provides: "ci/eval/report.py mit Tabellen je Achse, Zellenbesetzung und Ebenenpflicht, sampling.json als Sollbesetzung"
  - phase: 04-16
    provides: "das eingecheckte CI-Korpus mit Gold und Fallen, das lokale Manifest des vollen Testsatzes"
  - phase: 04-03
    provides: "ci/eval/metrics.py (Leckrate, Dokumentanteil, Recall, Wilson) und ci/eval/match.py (unscharfer Abgleich, Positivkontrolle)"
  - phase: 04-13
    provides: "ci/eval/e2_scan.py als Messseite der Ebene E2"
provides:
  - "ci/eval/run_baseline.py: Grundlauf mit zwei Basislinien und einer Obergrenze ueber ein echtes Korpus, Bericht als JSON und Textfassung"
  - "04-BASELINE.json: Berichtsartefakt mit beiden Laeufen, je Zahl Messebene, n, Wilson-Intervall und Zustand"
  - "Schritt 'Baseline report of the eval harness' in python.yml, mit eigenem Upload-Schritt"
  - "die Zahlen des Erfolgskriteriums 3 in uebernehmbarer Form fuer 04-GATE.md (Plan 04-21)"
affects: [04-21, 04-18, 05-leak-checker, 08-messung]

actuals:
  tokens: 34657
  tasks: 2
  commits: 4
# Gemessen, nicht gezaehlt: git rev-list --count ${plan_head_before}..HEAD nach dem
# Dokumentations-Commit. plan_head_after nennt den letzten ARBEITS-Commit, weil ein
# Commit seinen eigenen Fingerabdruck nicht tragen kann; der Dokumentations-Commit
# liegt genau einen darueber und ist in commits mitgezaehlt.
plan_head_before: 4d293f31c204a606a8a14f1d6255077fca2a0d1b
plan_head_after: bdbf0d728e7bc15c4031c4b0817d7a147c7acc01

tech-stack:
  added: []
  patterns:
    - "Grundlauf gegen VORHER bekannte Zustaende: leere Fundliste, Gold gegen sich selbst, ungeschwaerzte Vorlage"
    - "Korpuszahlen werden als Anzahl geprueft (k gegen n), nie als Prozentwert, damit ein kleines Korpus die Pruefung nicht hinter einem None versteckt"
    - "ein dritter Teil der Schichtung bringt seine Sollbesetzung selbst mit, statt sie in sampling.json zu erfinden"

key-files:
  created:
    - ci/eval/run_baseline.py
    - backend/tests/test_eval_baseline.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-BASELINE.json
  modified:
    - ci/eval/report.py
    - .github/workflows/python.yml
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/deferred-items.md

key-decisions:
  - "Der Teil 'ci' kommt in ci/eval/report.py dazu, statt das CI-Korpus als Entwicklungsteil oder Holdout zu etikettieren; seine Sollbesetzung bringt der Aufrufer mit, sampling.json beschreibt weiter nur den Testsatz."
  - "Die drei Korpuszahlen werden als Anzahl geprueft, nicht als Rate: ein Korpus unter 30 Gold-Spannen traegt den Zustand zu_wenig, und eine Pruefung auf den Wert waere dort blind."
  - "Die Deckung der Obergrenze umfasst die ganze Spanne, nicht nur ihre Nichtleerzeichen; die Gegenprobe mit der schmalen Deckung misst recall_exact 0,6515 und belegt, dass die Wahl eine Messung ist."
  - "Der Entwicklungsteil steht nur als Aggregat im Artefakt (Zellenbesetzung je Achse), das CI-Korpus vollstaendig; 84 Gitterzellen mal vier Zahlen waeren eine Datei, die niemand liest."
  - "Das Feld commit bleibt bei einem lokalen Lauf leer, weil ein lokaler Lauf keinen hat; was gemessen wurde, steht als sha256 je Eingabe und je Modul in inputs und ist damit genauer als ein Commit."

patterns-established:
  - "Zwei Tore mit verschiedenen Mustern ueber denselben Bericht: das Struktur-Tor (nur Aggregatnamen) und die Volltextsuche nach jedem Gold-Wert; der buchstabenlose Wert gehoert messbar dem ersten, mit gepflanzter Gegenprobe"
  - "Keine Dokumentzahl je Achse, deren Zellen sich ueberschneiden: die Spannenzahl ist exakt, die Dokumentsumme nicht (gemessen 132 statt 11)"
  - "Pfade mit joinpath statt Schraegstrich, damit die Regel 'dieses Modul rechnet nicht selbst' im Syntaxbaum pruefbar bleibt"

requirements-completed: [REL-01]

coverage:
  - id: D1
    description: "Grundlauf ueber das CI-Korpus: Positivkontrolle, Basislinie E1, Basislinie E2 und Obergrenze E1, mit allen vier Schichtungsachsen, n und Wilson-Intervall je Zelle"
    requirement: REL-01
    verification:
      - kind: unit
        ref: "backend/tests/test_eval_baseline.py (24 Tests, davon 19 zu Aufgabe 1)"
        status: pass
      - kind: integration
        ref: "uv run python -I ../ci/eval/run_baseline.py (11 Dokumente, 198 Gold-Spannen, 2128 Zeichen, Exit 0)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Berichtsartefakt 04-BASELINE.json mit beiden Laeufen und der Zellenbesetzung je Achse"
    requirement: REL-01
    verification:
      - kind: unit
        ref: "backend/tests/test_eval_baseline.py#test_the_artifact_carries_both_runs_with_level_occupancy_and_interval"
        status: pass
      - kind: integration
        ref: "Lauf ueber CI-Korpus und Entwicklungsteil (277 Dokumente, 4986 Gold-Spannen, 35,7 s)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Schritt im CI-Tor, der den Grundlauf hinter den Tests faehrt und den Bericht als Artefakt hochlaedt"
    verification:
      - kind: unit
        ref: "backend/tests/test_eval_baseline.py#test_the_workflow_runs_the_baseline_behind_the_tests_and_uploads_the_report"
        status: pass
      - kind: other
        ref: "Nachstellung des CI-Aufrufs ohne Texterkennung im Suchpfad: Exit 0, 11 von 11 Urteilen leckt, 6 Verweigerungen benannt"
        status: pass
    human_judgment: true
    rationale: "Dass der Schritt im echten GitHub-Lauf gruen ist, kann nur ein Lauf auf dem Laeufer zeigen; hier ist er nachgestellt, nicht gelaufen (nicht gepusht, Owner-Freigabe steht aus)."

duration: 95min
completed: 2026-12-22
status: complete
---

# Phase 4 Plan 22: Grundlauf des Eval-Harness Summary

**Der Massstab ist jetzt selbst gemessen: zwei Basislinien und eine Obergrenze ueber 277 echte Dokumente mit 4986 Gold-Spannen, und die Obergrenze findet 4986 von 4986 Spannen in ihrem eigenen Dokument wieder.**

## Performance

- **Duration:** rund 95 min
- **Started:** 2026-12-22T00:55Z
- **Completed:** 2026-12-22T02:30Z
- **Tasks:** 2 von 2
- **Files modified:** 6 (3 neu, 3 geaendert)

## Accomplishments

- **Erfolgskriterium 3 ist belegt statt behauptet.** `ci/eval/run_baseline.py` faehrt die drei Zustaende der Plantabelle und schreibt einen Bericht, in dem jede Zahl ihre Messebene, ihre Besetzung n, ihr Wilson-Intervall und ihren Zustand traegt.
- **Die Positivkontrolle haelt ueber beide Korpora.** 198 von 198 Gold-Spannen des CI-Korpus und 4788 von 4788 des Entwicklungsteils wurden in ihrem eigenen Dokument wiedergefunden, mit dem unscharfen Abgleich aus Plan 04-03 und dem fremden Leser aus Plan 04-09 (pdfminer.six beziehungsweise zipfile plus XML).
- **Die Obergrenze ist keine Formalie.** Die Gegenprobe mit einer Deckung nur der Nichtleerzeichen misst auf demselben Korpus `recall_exact` 0,6515 statt 1,0, weil das innere Leerzeichen eines zweiteiligen Namens zum Kern seiner Spanne gehoert. Eine Obergrenze auf dieser Deckung waere gruen, ohne irgendetwas zu messen.
- **Die Basislinie E2 urteilt fuer jedes ungeschwaerzte Dokument "leckt"** (11 von 11), mit und ohne Texterkennung im Suchpfad; die Verweigerungen des Bildkanals werden gezaehlt und benannt statt verschluckt.
- **Zwei Annahmen des Plans sind beim Messen gefallen und wurden zurueckgezogen**, nicht glattgezogen (siehe "Deviations").
- **Der CI-Schritt steht hinter den Tests**, mit eigenem Upload-Schritt (`if: always()`), damit auch ein roter Lauf den Bericht herausgibt.

## Gemessene Zahlen (uebernehmbar fuer 04-GATE.md)

Quelle: `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-BASELINE.json`, Lauf vom 2026-12-22T01:37:13Z.

| Groesse | CI-Korpus | Entwicklungsteil |
|---|---|---|
| Dokumente | 11 (von 12 Zellen, eine leer) | 266 (von 280, sieben Zellen leer) |
| Gold-Spannen | 198 | 4788 |
| Nichtleerzeichen im Gold | 2128 | 53364 |
| Fallenzonen | 88 | 2128 |
| Positivkontrolle | 198 von 198 | 4788 von 4788 |
| Basislinie E1 Leckrate | 1,0 (2128 von 2128), Wilson [0,9982; 1,0] | 1,0 (53364 von 53364), Wilson [0,9999; 1,0] |
| Basislinie E1 Dokumentanteil | 1,0 (11 von 11), Wilson [0,7412; 1,0] | 1,0 (266 von 266), Wilson [0,9858; 1,0] |
| Basislinie E1 Recall (overlap, exact) | 0,0 und 0,0 | 0,0 und 0,0 |
| Obergrenze E1 Leckrate | 0,0 (0 von 2128) | 0,0 (0 von 53364) |
| Obergrenze E1 Recall (overlap, exact) | 1,0 und 1,0 (198 von 198) | 1,0 und 1,0 (4788 von 4788) |
| Basislinie E2 | 11 leckt, 0 sauber, 0 ungueltig | nicht gefahren (siehe unten) |

**Zellenbesetzung je Achse** (Zellen, davon mit Dokument, Zustand):

| Achse | CI-Korpus | Entwicklungsteil |
|---|---|---|
| Kategorie | 12 Zellen, 1 belastbar, 11 zu_wenig | 12 Zellen, 12 belastbar |
| Format | 4 Zellen, 4 belastbar (36 bis 54 Spannen) | 4 Zellen, 4 belastbar |
| Dokumenttyp | 7 Zellen, 4 besetzt, 4 belastbar, 3 zu_wenig | 7 Zellen, 7 belastbar, alle mit Abweichung |
| Namensherkunft | 8 Zellen, 2 belastbar, 6 zu_wenig | 8 Zellen, 8 belastbar, alle ok |
| Gitter | 12 Zellen, 11 ok, 1 Luecke, alle zu_wenig | 84 Zellen, 77 ok, 7 Luecken, 77 belastbar |

Die sieben Luecken des Entwicklungsteils und die eine des CI-Korpus sind dieselbe Ursache: `fra.traineddata` fehlte beim Bau, also blieb `fr/pdf_scan` leer (Plan 04-16). Der Bericht weist sie als `gap` aus und laesst sie nicht weg.

## Task Commits

1. **Task 1 (RED): Grundlauf als roter Test** - `efcae1e` (test)
2. **Task 1 (GREEN): Grundlauf ueber das CI-Korpus** - `ffd326d` (feat)
3. **Task 2: Berichtsartefakt und Schritt im CI-Tor** - `bdbf0d7` (feat)

RED-Beleg: `gsd-tools check tdd-red-evidence` meldete `RED_EVIDENCE_OK` (`target_test_failed`) fuer
`tests.test_eval_baseline#test_the_ceiling_finds_the_whole_gold_back_on_corpus_level`; 23 von 23 Tests
rot, kein Einsammel- oder Fixture-Fehler, der Zielfall scheitert im eigenen Rumpf.
`semanticAssessment`: Der Zielfall lief und scheiterte an der geplanten Erwartung, weil
`ci/eval/run_baseline.py` noch nicht existierte; kein unerwartetes Gruen, keine fremde Ursache.

**Plan metadata:** der vierte und letzte Commit dieses Plans, `docs(04-22): Grundlauf des Eval-Harness abschliessen`. Sein Fingerabdruck steht hier mit Absicht NICHT: er traegt diese Datei, kann also seinen eigenen Namen nicht enthalten. Er liegt genau einen Commit ueber `plan_head_after` im Kopf dieser Datei.

## Files Created/Modified

- `ci/eval/run_baseline.py` (neu, 827 Zeilen) - Grundlauf: Korpus laden, Positivkontrolle, die drei Zustaende, Bericht als JSON und Textfassung, Exit 2 bei ausgefallener Kontrolle, Exit 3 bei einer nicht haltenden Zahl, Exit 1 bei unlesbarer oder unschreibbarer Datei.
- `backend/tests/test_eval_baseline.py` (neu, 547 Zeilen) - 24 Tests: Positivkontrolle und ihre Gegenprobe ueber ein eigens gebautes Mini-Korpus, die drei Zustaende, die Gegenprobe der Obergrenze, die Schwellenregel, die leere Zelle, die Trennung der Ebenen, das Ausgabe-Tor mit gepflanzter Gegenprobe, die Wiederholbarkeit, das Artefakt und der Schritt im Tor mit mutierter Kopie.
- `.planning/phases/.../04-BASELINE.json` (neu, 69 kB) - Berichtsartefakt beider Laeufe.
- `ci/eval/report.py` (geaendert, 20 Zeilen) - der Teil `ci`, ein sauberer Fehler statt eines KeyError fuer einen Teil ohne Sollbesetzung, und `vocabulary()` ueberspringt einen Teil, den `sampling.json` nicht beschreibt.
- `.github/workflows/python.yml` (geaendert, 27 Zeilen) - Schritt "Baseline report of the eval harness" hinter "Tests" plus Upload-Schritt.
- `.planning/phases/.../deferred-items.md` (geaendert) - zwei neue Befunde (unten).

## Decisions Made

Siehe `key-decisions` im Kopf. Der schwerste war der erste: `build_report` kannte nur die Teile `development` und `holdout`, und das CI-Korpus ist keines von beiden (`build_ci_corpus.py` setzt `PART = "ci"`, "es steht daneben"). Es als Entwicklungsteil zu etikettieren haette im Artefakt `part: development` neben elf Dokumenten geschrieben, also genau die Art falscher Beschriftung, die diese Phase sonst ueberall bekaempft.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] `ci/eval/report.py` kennt jetzt einen dritten Teil**
- **Found during:** Task 1
- **Issue:** `build_report(part=...)` nimmt nur die Teile aus `PARTS`, und `vocabulary()` liest die Gitternamen beider Teile aus `sampling.json`. Das CI-Korpus gehoert weder zum Entwicklungsteil noch zum Holdout; ohne Aenderung gaebe es nur die Wahl zwischen einer falschen Beschriftung und keinem Bericht.
- **Fix:** `PARTS` traegt `ci`; `build_report` wirft einen `ReportError` statt eines `KeyError`, wenn die uebergebene Sollbesetzung den Teil nicht beschreibt; `vocabulary()` ueberspringt einen Teil, den `sampling.json` nicht kennt. `sampling.json` blieb unangetastet, die Sollbesetzung des CI-Korpus bringt `run_baseline.ci_target()` mit (zwoelf Zellen Sprache mal Format, ein Dokument je Zelle, kein Mindestmass je Namensherkunft).
- **Files modified:** `ci/eval/report.py` (nicht in `files_modified` des Plans)
- **Verification:** `tests/test_eval_report.py`, `test_eval_metrics.py`, `test_eval_match.py`, `test_zoo_independence.py`, `test_holdout_seal.py`, `test_ci_corpus_budget.py` zusammen 205 passed; die Gitternamen des neuen Teils sind die des Holdout-Teils (Sprache mal Format) und damit schon im Wortschatz, das Text-Tor laeuft also unveraendert gruen.
- **Committed in:** `ffd326d`

**2. [Rule 2 - Missing] Der Lauf faengt einen Schreibfehler ab**
- **Found during:** Task 2 (bei der Nachstellung des CI-Aufrufs)
- **Issue:** Gemessen, nicht vermutet: ein falsch expandierter Pfad erzeugte `PermissionError` als Rueckverfolgung aus `main` heraus, obwohl der Kopf der Datei drei saubere Rueckgabewerte verspricht.
- **Fix:** Das Schreiben steht jetzt im selben Schutz wie das Laden; ein unschreibbarer Bericht ist `BASELINE-REFUSED` mit Grund und Exit 1.
- **Files modified:** `ci/eval/run_baseline.py`
- **Verification:** Nachstellung mit demselben falschen Pfad, danach mit dem richtigen (Exit 0).
- **Committed in:** `bdbf0d7`

**3. [Rule 1 - Bug] Die Dokumentzahl je Achse war falsch**
- **Found during:** Task 2 (beim Lesen des ersten Artefakts)
- **Issue:** Das Aggregat summierte die Dokumentzahlen der Zellen je Achse. Auf Achsen, deren Zellen sich ueberschneiden (Kategorie, Namensherkunft), traegt ein Dokument Spannen mehrerer Zellen: die Summe meldete 132 Dokumente fuer ein Korpus aus 11. Eine Zahl, die wie eine Dokumentzahl aussieht und keine ist.
- **Fix:** Die Dokumentsumme ist raus, dafuer steht `cells_with_documents` da (exakt auf jeder Achse), und die Spannenzahl bleibt (eine Spanne liegt in genau einer Zelle je Achse). Der Grund steht im Docstring, nicht nur hier.
- **Files modified:** `ci/eval/run_baseline.py`
- **Verification:** `04-BASELINE.json` neu geschrieben; die Spannenzahl je Achse ist auf beiden Korpora 198 beziehungsweise 4788, also genau die Gesamtzahl.
- **Committed in:** `bdbf0d7`

**4. [Rule 2 - Missing] Der Bericht nennt, ob die Texterkennung da war**
- **Found during:** Task 2
- **Issue:** Die Zahl der Verweigerungen der Basislinie E2 haengt an der Erreichbarkeit des Binaries (gemessen: 0 mit Suchpfad, 6 ohne). Ohne diesen Zustand im Bericht sind die beiden Faelle nicht unterscheidbar.
- **Fix:** `ocr_engine` steht im Kopf des E2-Blocks; der Name des Binaries kommt aus dem Kanalmodul, damit hier keine zweite Konstante liegt.
- **Files modified:** `ci/eval/run_baseline.py`
- **Committed in:** `bdbf0d7`

**5. [Rule 2 - Scope] `--development` entstand in Aufgabe 1 statt in Aufgabe 2**
- **Found during:** Task 1
- **Issue:** Aufgabe 2 verlangt einen Lauf ueber den Entwicklungsteil, nennt aber `run_baseline.py` nicht unter ihren Dateien. Ein zweiter Weg zum selben Bericht waere ein Nachbau neben dem Erzeuger gewesen.
- **Fix:** Der Schalter gehoert zum Modul und entstand mit ihm; Aufgabe 2 faehrt ihn nur.
- **Committed in:** `ffd326d`

**6. [Rule 3 - Blocking] `.planning/state.json` steht jetzt in `.gitignore`**
- **Found during:** Abschluss (Zustandsschritte)
- **Issue:** `gsd-tools` schreibt bei jedem Zustandsschritt eine Ableitung aus `ROADMAP.md` und `STATE.md` nach `.planning/state.json`. Die Datei war weder verfolgt noch ignoriert; eine unverfolgte Datei kann das Zusammenfuehren des Arbeitsbaums verweigern lassen (`worktree_dirty`), und einchecken wuerde eine zweite, abgeleitete Wahrheit neben die beiden Markdown-Dateien stellen (sie meldet Phase 2 als in_progress, was STATE.md widerspricht).
- **Fix:** Eintrag in `.gitignore` mit Begruendung, die Quelle bleiben die Markdown-Dateien.
- **Files modified:** `.gitignore`
- **Verification:** `git check-ignore -q .planning/state.json` trifft, `git status --short` ist bis auf die Plandateien leer.

### Zurueckgezogene Planannahmen (gemessen, nicht geglaettet)

**A. "beim CI-Korpus mit seinen 12 Dokumenten".** Gemessen sind **11** Dokumente und 198 Gold-Spannen. Die zwoelfte Zelle (`ci/fr/pdf_scan`) blieb in Plan 04-16 leer, weil `fra.traineddata` damals in keinem durchsuchten Verzeichnis lag; das Manifest nennt den Grund, und der Grundlauf weist die Zelle als `gap` aus. Die Sprachdatei ist seit dem 22.12. beschafft, der Nachbau der Zelle gehoert zu 04-16 (Befund 4 in `deferred-items.md`).

**B. "erreicht keine Einzelzelle die Schwelle, das ist der erwartete Zustand".** Falsch, gemessen: die Achsen Sprache (54 bis 72 Spannen), Format (36 bis 54) und Dokumenttyp (36 bis 54) tragen **ausschliesslich belastbare** Zellen, denn elf Dokumente mal 18 Spannen sind 198 und nicht die paar, die die Annahme unterstellt. Zu duenn sind nur die Zellen der Achsen Kategorie (11 von 12) und Namensherkunft (6 von 8) sowie alle zwoelf Gitterzellen. Der Plansatz haette den Lauf nicht rot gemacht, aber er haette eine falsche Erwartung festgeschrieben. Geprueft wird deshalb die Regel selbst (keine Prozentzahl aus einer Zelle unter 30 Spannen), und ein eigener Test haelt fest, dass dieses Korpus Zellen auf **beiden** Seiten der Schwelle besetzt, weil die Regel sonst ueber nichts liefe.

**C. "Basislinie E2 ... jedes Dokument urteilt leckt, kein falsches leckt nicht" ist gehalten**, aber die Gueltigkeit haengt am Suchpfad: ohne erreichbares Binary verweigert der Bildkanal der drei odt-Dokumente, das Urteil bleibt "leckt" (ein Fund bleibt ein Fund), die Verdikte sind aber `valid=False`. Das steht als Zahl im Bericht und als Befund 5 in `deferred-items.md`.

### Zwei Messungen, die die Umsetzung geformt haben

- **Die Deckung der Obergrenze.** Mit `span.places` (nur Nichtleerzeichen) misst `recall_exact` 0,6515, mit `range(start, end)` genau 1,0. Der Unterschied ist das innere Leerzeichen zweiteiliger Namen. Die Gegenprobe steht als eigener Test im Baum, damit die Wahl belegt bleibt.
- **Die Suche nach Gold-Werten im Artefakt.** Das Korpus traegt Gold-Werte aus reinen Ziffern (eine Hausnummer "33"), und ein Bericht besteht aus Zahlen: die Volltextsuche nach so einem Wert sagt auf jedem Bericht ja und auf keinem nein, misst also sich selbst. Sie laeuft deshalb ueber die Werte mit wenigstens einem Buchstaben, und der buchstabenlose Fall gehoert dem Struktur-Tor, das nur Zeichenketten in Gestalt eines Zellennamens durchlaesst. Ein gepflanzter Ziffernwert zeigt im Test, dass dieses Tor dabei wirklich rot wird.

---

**Total deviations:** 6 auto-fixed (1x Rule 1, 3x Rule 2, 2x Rule 3), 3 zurueckgezogene Planannahmen.
**Impact on plan:** Kein Umfangszuwachs. Die eine Erweiterung ausserhalb der Plandateien (`report.py`) war die Voraussetzung dafuer, dass das Artefakt nicht falsch beschriftet ist.

## Issues Encountered

- **Das Binary der Texterkennung ist auf diesem Rechner nicht ueber seinen Namen erreichbar.** `TESSDATA_PREFIX` steht dauerhaft in der Benutzerumgebung und deu, eng, fra, osd liegen dort, aber `C:\Program Files\Tesseract-OCR` steht in keiner `Path`-Variable. Der Grundlauf ist deshalb zweimal gefahren worden: einmal mit ergaenztem Suchpfad (0 Verweigerungen, `ocr_engine: true`, das ist der Zustand des Artefakts) und einmal wie das CI es ruft, ohne Ergaenzung (6 Verweigerungen, Urteile unveraendert, Exit 0). Befund 5 in `deferred-items.md`.
- **Die Basislinie E2 ueber den Entwicklungsteil ist nicht gefahren.** Gemessen: 11 Dokumente brauchen 12 s, davon 4,5 s je Scan-PDF; 266 Dokumente mit 56 Scan-PDF waeren hochgerechnet rund 8 bis 10 Minuten (Hochrechnung, nicht gemessen). Der Plan verlangt die E2-Basislinie ueber das CI-Korpus, der Entwicklungsteil steht als Aggregat darin; die Hochrechnung ist als solche benannt.
- **Der Pin von `upload-artifact` war zuerst geraten.** Die erste Fassung trug eine erfundene SHA mit dem Kommentar `v5.0.0`. Ersetzt durch den Pin, den dieses Repository an sieben anderen Stellen schon traegt (`cf430e0...`, `v7.0.2`); `test_workflow_pins.py` ist gruen.

## Verification

- `tests/test_eval_baseline.py`: **24 passed** (mit erreichbarer Texterkennung) und ebenso gruen im Vollauf ohne sie.
- Vollsuite im Verzeichnis `backend`, ohne jede Abwahl ausser der in CI ueblichen (`-m "not container"`, Containertests brauchen das Bild): **4035 passed, 133 skipped, 0 failed, Exit 0** in 254,98 s.
- Zusaetzlich mit `PII_TESTSET_DIR` auf den lokalen Testsatz: `tests/test_build_testset.py` und `tests/test_build_testset_multilingual.py` **159 passed, 6 skipped** (ohne die Variable schlafen vier dieser Tests im Arbeitsbaum).
- Tore: `ruff check ../ci .` und `ruff format --check ../ci .` gruen (255 Dateien), `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` 0 errors, `vulture` ohne Befund.
- Artefakt gegengeprueft: die in `inputs` erklaerte sha256 von `run_baseline.py` wurde unabhaengig nachgerechnet und stimmt (`ecbe5712...`).

## Known Stubs

Keine. Jede Zahl des Berichts kommt aus einer Messung, jede Zelle traegt ihre Besetzung, und es gibt keinen Platzhalterwert.

## Threat Flags

Keine neue Angriffsflaeche. Die drei Threats des Plans sind behandelt:

| Threat | Behandlung | Beleg |
|---|---|---|
| T-04-58 (Kennzahlen nie ueber einem Korpus gelaufen) | Grundlauf mit zwei Basislinien und einer Obergrenze, Bericht als Artefakt und als CI-Schritt | `04-BASELINE.json`, Schritt in `python.yml` |
| T-04-59 (der Abgleich findet sein eigenes Gold nicht und meldet trotzdem) | Obergrenzenlauf mit Recall genau 1,0 als Pflicht, Positivkontrolle mit Exit 2, Gegenprobe der Deckung | `test_the_ceiling_finds_the_whole_gold_back_on_corpus_level`, `test_the_ceiling_is_not_free_the_non_space_places_alone_fall_through`, `test_a_failed_positive_control_ends_the_run_with_exit_two_and_prints_no_value` |
| T-04-60 (Gold-Text im hochgeladenen Artefakt) | Struktur-Tor und Text-Tor laufen VOR dem Schreiben, dazu eine Volltextsuche mit eigenem Muster und eine gepflanzte Gegenprobe | `test_the_run_carries_no_gold_text_and_no_document_name`, `test_the_structural_gate_goes_red_on_a_planted_value_of_digits_alone`, `test_the_artifact_carries_no_gold_text_and_no_document_name` |

## Offen fuer Plan 04-21

Die Zahlen der Tabelle oben sind fuer `04-GATE.md` uebernehmbar. Zwei Saetze gehoeren dort dazu: die eine leere Zelle des CI-Korpus und die sieben des Entwicklungsteils haben dieselbe benannte Ursache, und der Holdout ist in diesem Plan nicht geoeffnet worden (die Gold-Zeilen wurden streng nach Teil gefiltert, gepruefte Dokumentzahl 266 von 280).

## Self-Check: PASSED

Geprueft am 2026-12-22: `ci/eval/run_baseline.py`, `backend/tests/test_eval_baseline.py`,
`04-BASELINE.json` und diese Datei liegen im Baum; die Commits `efcae1e`, `ffd326d` und
`bdbf0d7` sind Vorfahren von HEAD.
