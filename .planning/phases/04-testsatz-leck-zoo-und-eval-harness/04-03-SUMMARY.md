---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 03
subsystem: testing
tags: [eval-harness, leckrate, recall, wilson, bootstrap, rapidfuzz, positivkontrolle]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "rapidfuzz 3.14.6 in der dev-Gruppe (Plan 04-01), Namensgruppen aus ci/corpus/names.py (04-04), Dokumenttypen und Sprachen aus ci/corpus/fetch_public.py (04-05)"
provides:
  - "ci/eval/match.py: normalise mit Positionsabbildung, is_joker, allowed_deviations, find_spans, positive_control, fingerprint"
  - "ci/eval/metrics.py: Span, Found, Zone, Rate, Precision, Interval, leak_rate, doc_leak_share, recall_overlap, recall_exact, precision, wilson, bootstrap_docs"
  - "Messebenen E1 und E2 als Pflichtangabe jeder Zahl; eine Rechnung ueber gemischte Ebenen ist ein ValueError"
  - "Zustand zu_wenig unter 30 Gold-Spannen statt einer Prozentzahl"
affects: [04-08, 04-09, 04-16, 04-18, 04-21, 05, 06, 07, 08, 14]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Die zwei Messmodule sind reine Rechenmodule: Standardbibliothek plus rapidfuzz, kein Datei-, Prozess- oder Netzzugriff, per AST-Wächter belegt"
    - "Jede Kennzahl traegt ihre Messebene mit sich, nie als Beschriftung von aussen"
    - "Jeder Hand-Fall nennt die Rechnung im Kommentar, damit eine spaetere Aenderung der Definition auffaellt statt sich anzupassen"

key-files:
  created:
    - ci/eval/match.py
    - ci/eval/metrics.py
    - backend/tests/test_eval_match.py
    - backend/tests/test_eval_metrics.py
  modified: []

key-decisions:
  - "Leerzeichen sind kein Joker: der Plan nennt als Joker jedes Zeichen ausserhalb der Kategorien L, N und P, darunter fiele auch das Leerzeichen (Kategorie Zs). Dann waere jedes Leerzeichen eines Gold-Werts ein Platzhalter auf jedes Zeichen, und der Vorfilter des Suchlaufs fiele auf einen Volldurchlauf zurueck. Leerzeichen haben deshalb ihre eigene Regel (alles wird ein einfaches Leerzeichen) und sind nie Joker"
  - "recall_exact misst die Grenzen am Kern der Gold-Spanne: Rand-Leerzeichen und Rand-Satzzeichen abgeschnitten, Kern vollstaendig gedeckt. Eine Deckung, die ueber den Kern hinausgeht, bleibt exakt (Uebererfassung ist keine Luecke), ein nicht gedecktes Zeichen im Kern, auch ein Bindestrich mitten im Namen, ist es nicht"
  - "leak_rate und doc_leak_share verlangen die Positivkontrolle genauso wie der Recall (Abweichung, Begruendung unten)"
  - "Rate traegt die Zellenbesetzung (Feld spans) getrennt von der Stichprobe n, weil die Leckrate in Zeichen rechnet, der Zustand zu_wenig aber ueber Gold-Spannen urteilt"
  - "Die geschlossenen Listen (Format, Dokumenttyp, Sprache, Namensherkunft) stehen im Modul und werden im Test gegen ci/corpus/names.py und ci/corpus/fetch_public.py gehalten, statt sie zur Laufzeit zu importieren"

patterns-established:
  - "Eine Zahl ohne vorangegangene Positivkontrolle gibt es nicht: die Kontrolle ist ein Pflichtargument, kein Vorschlag"
  - "Meldungen nennen Fingerabdruecke und Zaehlstaende, nie einen Gold-Wert"

requirements-completed: [REL-01]

# Metrics
duration: ~2h15min
completed: 2026-12-18
---

# Phase 4 Plan 03: Kennzahlen und unscharfer Abgleich des Eval-Harness Summary

**Die sechs Kennzahlen des Harness rechnen an nachgerechneten Faellen und an ihren Raendern nachweislich richtig, und der unscharfe Abgleich liest ueber genau den Glyphenfehler hinweg, an dem der exakte Vergleich des Spikes 7 von 88 Werten verlor.**

## Performance

- **Duration:** rund 2 Stunden 15 Minuten
- **Tasks:** 1 Merkmal in zwei Toren (RED, GREEN), wie der Plan es als `type: tdd` vorsieht
- **Files modified:** 4 (alle neu)
- **Neue Tests:** 62 (26 in `test_eval_match.py`, 36 in `test_eval_metrics.py`)

## Accomplishments

- **`ci/eval/match.py` (249 Zeilen).** `normalise` zerlegt nach NFKD, wirft Diakritika und die unsichtbaren Zeichen (weicher Trennstrich, Nullbreite, BOM) weg und macht jedes Leerzeichen zu einem einfachen; dabei behaelt es fuer jedes Zeichen den Index im Original, also wird jeder Treffer in den Koordinaten des Originals gemeldet, nicht in denen des normalisierten Stroms. Eine Ligatur (U+FB00) wird zu `ff`, und beide `f` zeigen auf dasselbe Zeichen des Originals. `find_spans` vergleicht mit rapidfuzz (Levenshtein mit `score_cutoff`), Toleranz 1 bis zwoelf Zeichen und 2 darueber, wahlweise mit `max_deviations`. Ein Joker (kein Buchstabe, keine Ziffer, kein Satzzeichen, kein Leerzeichen) passt auf jedes Zeichen und kostet keine Abweichung. `positive_control` prueft jede Gold-Spanne im ungeschwaerzten Original und meldet Fehlende nur als Fingerabdruck.
- **`ci/eval/metrics.py` (441 Zeilen).** `leak_rate` (ungedeckte Nicht-Leerzeichen in Gold-Spannen), `doc_leak_share` (Dokumente mit mindestens einem ungedeckten Nicht-Leerzeichen), `recall_overlap`, `recall_exact`, `precision` mit Aufschluesselung nach `officials`, `traps`, `no_gold`, dazu `wilson` (95 Prozent, auch bei k gleich 0 brauchbar) und `bootstrap_docs` (Ziehen ueber Dokumente mit festem Seed, 2000 Ziehungen, nur Standardbibliothek). Jede Zahl traegt ihre Messebene; `Rate` kennt `value`, `state` und `interval`.
- **Gemessen, nicht vermutet.** `wilson(0, 100)` liefert `(0.0, 0.036994807)`, von Hand nachgerechnet im Test; die Normalapproximation haette hier `(0, 0)` gesagt, also "sicher kein Leck". `wilson(50, 100)` liegt symmetrisch um 0,5 (`low + high == 1.0`). Der Bootstrap ueber 19 saubere und ein leckendes Dokument liefert `(0.0, 0.15)`, und beide Grenzen sind Vielfache von 0,05, wie die Binomialrechnung im Testkommentar es verlangt.
- **Der Joker ist belegt, nicht behauptet.** Zwei als Steuerzeichen gelesene Glyphen in "Müller" waeren zwei Abweichungen und damit eine ueber der Toleranz; mit dem Joker sind es null Abweichungen und zwei Joker. Gegenkontrolle: zwei falsche *Buchstaben* an denselben Stellen werden nicht gefunden, und mit `max_deviations=2` dann doch, womit belegt ist, dass die Toleranz und nicht die Schreibweise entschieden hat.
- **Geschwindigkeit gemessen, weil die Harness 400 Dokumente tragen muss.** Auf einem Text von 37728 Zeichen mit 62 Werten brauchte der Suchlauf zuerst 1,38 s. Die Ursache war die zeichenweise NFKD-Zerlegung des immer gleichen Textes, nicht der Abgleich: `normalise` wird jetzt fuer die letzten acht Texte behalten (`functools.lru_cache`, das Ergebnis ist eingefroren) und hat einen Schnellweg fuer reinen ASCII-Text. Danach 0,27 s, also der fuenffache Durchsatz bei gleichem Ergebnis (dieselben 62 Tests gruen).

## Task Commits

1. **RED: die Tests zuerst** - `ce46656` (`test(04-03)`, 60 failed, 1 passed, der eine Durchlaeufer ist die Gegenkontrolle des AST-Waechters und braucht die Module nicht)
2. **GREEN: die beiden Module** - `6a2d41f` (`feat(04-03)`, 62 passed)

**Plan metadata:** diese SUMMARY, eigener docs-Commit. `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` bleiben dem Hauptlauf vorbehalten (Parallelbetrieb mit 04-06 und 04-07, Auftragsregel).

## Files Created/Modified

- `ci/eval/match.py` - Normalisierung mit Positionsabbildung, Joker, unscharfer Abgleich, Positivkontrolle, Fingerabdruck
- `ci/eval/metrics.py` - die sechs Kennzahlen, Wilson, Bootstrap, Messebenen, Zustand der Zelle
- `backend/tests/test_eval_match.py` - 26 Tests: Normalisierung, Joker, Toleranzgrenze, Positivkontrolle, Unabhaengigkeit
- `backend/tests/test_eval_metrics.py` - 36 Tests: jede Kennzahl mit Hand-Fall und Randfall, Vertragsbindung an die erste Welle

## Decisions Made

- **Leerzeichen sind kein Joker.** Der Plan definiert den Joker als "ein Zeichen, das nicht in der Unicode-Kategorie L, N oder P liegt". Woertlich genommen waere das Leerzeichen (Zs) ein Joker, und damit passte jedes Leerzeichen eines Gold-Werts auf jedes beliebige Zeichen, zum Beispiel "Max Mustermann" auf "MaxXMustermann". Zusaetzlich verliert der Vorfilter des Suchlaufs (Pigeonhole ueber Bloecke des Suchworts) seine Grundlage, sobald das Suchwort einen Joker traegt, und faellt auf einen Volldurchlauf ueber jede Startposition zurueck: fast jeder Gold-Wert traegt ein Leerzeichen. Entschieden: Leerzeichen haben ihre eigene Regel (geschuetztes, schmales, Zeilenumbruch, Tabulator werden ein einfaches Leerzeichen) und sind nie Joker. Ein Test haelt beides fest.
- **recall_exact vergleicht am Kern, nicht an der Rohgrenze.** "Grenzen gleich nach dem Abschneiden von Rand-Leerzeichen und Satzzeichen" ist umgesetzt als: Kern gleich Spanne ohne Rand-Leerzeichen und Rand-Satzzeichen, exakt gleich Kern vollstaendig gedeckt. Eine Deckung, die darueber hinausreicht (die ueblichen Schwaerzungen decken ganze Woerter), bleibt exakt; ein ungedecktes Zeichen im Kern, auch der Bindestrich mitten in "Müller-Lüdenscheidt", ist nicht exakt. Beides im Test, mit Gegenkontrolle in beide Richtungen.
- **`Rate` traegt die Zellenbesetzung getrennt.** Die Leckrate rechnet in Zeichen, der Zustand `zu_wenig` urteilt aber laut Plan ueber die Zahl der Gold-Spannen. Haette `state` an `n` gehangen, haette eine Zelle mit 40 Zeichen aus zwei Gold-Spannen faelschlich "belastbar" gemeldet. `Rate` hat deshalb das Feld `spans`, und `unit` sagt, was `n` zaehlt (`chars`, `spans`, `docs`, `finds`).
- **Die geschlossenen Listen stehen im Modul, die Bindung im Test.** `ORIGINS` ist dieselbe Achtergruppe wie `names.groups()`, `DOCTYPES` und `LANGUAGES` sind die der Quelltabelle aus 04-05. Ein Test vergleicht sie gegen die echten Module; ein Laufzeitimport haette die reine Rechnung an einen Dateizugriff gebunden.
- **Fehlalarm-Zuordnung mit fester Reihenfolge.** Ein Fehlalarm, der zugleich in einer `officials`- und einer `traps`-Zone liegt, zaehlt genau einmal und in der ersten Zone der Reihenfolge `TARGETS`. Ohne diese Festlegung haette dieselbe Messung je nach Zonenreihenfolge zwei verschiedene Tabellen ergeben.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - fehlende kritische Absicherung] `leak_rate` und `doc_leak_share` verlangen die Positivkontrolle ebenfalls**
- **Found during:** Umsetzung der beiden Hauptkennzahlen
- **Issue:** Der Plan verlangt die Positivkontrolle nur vor einer Recall-Zahl. Auf der Messebene E2 heisst "gedeckt" aber "der Wert steht nicht mehr in der Datei", und diese Deckung entsteht genau durch denselben Abgleich. Ein kaputter Textauszug findet dann gar nichts, jeder Gold-Wert gilt als verschwunden, und die Leckrate meldet 0, obwohl nichts geschwaerzt wurde. Das ist derselbe stille Fehler wie T-04-06, nur an der Hauptkennzahl statt am Recall.
- **Fix:** `control` ist auch bei `leak_rate` und `doc_leak_share` ein Pflichtargument; die Ebenenpruefung laeuft davor, damit eine falsche Ebene weiterhin als Ebenenfehler gemeldet wird.
- **Files modified:** `ci/eval/metrics.py`, `backend/tests/test_eval_metrics.py`
- **Verification:** `test_no_number_of_this_module_exists_without_a_passed_positive_control` prueft alle vier Zahlen, mit Positivkontrolle in der Gegenrichtung
- **Committed in:** `6a2d41f`

**2. [Rule 1 - Messung statt Annahme] Toleranzgrenze im Test neu gerechnet**
- **Found during:** Schreiben des Tests zur Toleranz
- **Issue:** Der Plan nennt als Gegenfall "ein Wort, das erst durch das Entfernen eines Buchstabens entstuende". Bei "Müller-Lüdenscheidt" (19 Zeichen) erlaubt derselbe Plan zwei Abweichungen, ein entfernter Buchstabe ist also eine Abweichung und wird gefunden; der Gegenfall widersprach der Toleranz desselben Plans.
- **Fix:** Der Test belegt stattdessen die Grenze selbst: zwei entfernte Buchstaben (Abstand 2) werden gefunden, drei (Abstand 3) nicht. Die Rechnung steht im Kommentar. Der eigentliche Zweck des Plan-Satzes, dass die Normalisierung nie einen Buchstaben wegwirft, ist durch `test_normalise_drops_the_diacritic_but_never_the_letter_under_it` und die Offset-Pruefungen gedeckt.
- **Files modified:** `backend/tests/test_eval_match.py`
- **Verification:** `test_find_spans_stops_right_at_the_tolerance`
- **Committed in:** `6a2d41f` (Testfassung des RED-Commits entsprechend angepasst)

**3. [Rule 1 - Messung statt Annahme] Der Joker-Fall des Plans wurde nachgerechnet und geschaerft**
- **Found during:** GREEN-Lauf
- **Issue:** Der Plan setzt "Schu\u0012ler" gegen "Schüler". Normalisiert sind das acht gegen sieben Zeichen, also eine Abweichung plus ein Joker, nicht null Abweichungen: das Steuerzeichen steht dort *neben* dem u, nicht an seiner Stelle. Der Test haette entweder eine falsche Zahl behauptet oder den Joker gar nicht belegt, weil ein einzelner Fehler ohnehin in der Toleranz liegt.
- **Fix:** Der Textvergleich des Plans bleibt woertlich stehen (der exakte Vergleich scheitert dort, Pitfall 9). Der Treffer wird am Fall "Sch\u0012ler" gemessen, wo der Glyphenfehler an der Stelle des Umlauts steht (null Abweichungen, ein Joker), und ein zweiter Test belegt den Nutzen des Jokers an zwei Fehlern in einem kurzen Wert, wo die Toleranz allein nicht reicht.
- **Files modified:** `backend/tests/test_eval_match.py`
- **Verification:** `test_normalise_meets_the_garbled_glyph_only_over_the_joker`, `test_two_garbled_glyphs_only_pass_because_a_joker_costs_nothing`
- **Committed in:** `6a2d41f`

**4. [Rule 2 - Tragfaehigkeit] Normalisierung wird behalten statt 400-fach neu gerechnet**
- **Found during:** Geschwindigkeitsmessung nach GREEN
- **Issue:** Der Harness fragt denselben Dokumenttext fuer jeden Gold-Wert dieses Dokuments erneut. Zeichenweises NFKD ueber 37728 Zeichen mal 62 Werte waren 1,38 s je Dokument, hochgerechnet auf 400 Dokumente eine Wartezeit, die das Tor unbenutzbar macht.
- **Fix:** `normalise` behaelt die letzten acht Ergebnisse (`functools.lru_cache`, eingefrorenes Ergebnis) und hat einen Schnellweg fuer reinen ASCII-Text; `is_joker` fragt die Unicode-Kategorie je Zeichen nur einmal. Gemessen: 1,38 s auf 0,27 s, gleiche 62 Tests gruen.
- **Files modified:** `ci/eval/match.py`
- **Verification:** Messung vor und nach der Aenderung mit demselben Pruefskript, dazu der volle Testlauf
- **Committed in:** `6a2d41f`

---

**Total deviations:** 4 auto-fixed (2x Rule 2, 2x Rule 1). Kein Punkt des Plans gestrichen, kein Umfang gekuerzt.

## Issues Encountered

- **Zwei Befunde ausserhalb meines Umfangs, beide im zeitgleich laufenden Plan 04-07** (`ci/zoo/proof.py`, `backend/tests/test_zoo_class_proof.py`), nicht angefasst, dem Owner gemeldet:
  1. `uv run ruff check . ../ci` meldet 12 Befunde in `ci/zoo/proof.py` (3x RUF001 unsichtbare Leerzeichen, 7x RUF100 nicht aktives `noqa: BLE001`, SIM105, S110); `pyright` meldet dort einen Typfehler (Zeile 782).
  2. `tests/test_collection_reads_no_files.py::test_the_container_collection_needs_no_file_outside_the_image` ist rot, weil `tests/test_zoo_class_proof.py` die Klassentabelle schon beim Einsammeln liest (`@pytest.mark.parametrize("key", sorted(classes()))`). Meine beiden Testmodule lesen beim Einsammeln nichts, der Befund stammt nicht aus diesem Plan.
- **Werkzeugfalle beim Schreiben der Dateien:** das Schreibwerkzeug hat `\\uXXXX`-Folgen einmal in echte Zeichen aufgeloest, was `ruff` als RUF001 und `iconv` als kaputte Kodierung meldete. Die Dateien wurden danach mit ausgeschriebenen Escapes neu geschrieben und die Kodierung je Datei mit `iconv -f UTF-8 -t UTF-8` geprueft.
- **Gemeinsames venv:** der volle Testlauf dauerte 5:28 min, weil drei Plaene zeitgleich im selben Baum messen.

## Quality Gates

Im Ordner `backend`:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_eval_match.py tests/test_eval_metrics.py` (RED, vor der Umsetzung) | 60 failed, 1 passed |
| `uv run pytest -q tests/test_eval_match.py tests/test_eval_metrics.py` (GREEN) | 62 passed |
| `uv run pytest` (volle Suite) | 3527 passed, 274 skipped, 1 failed; der eine Fehler ist `test_collection_reads_no_files.py` und stammt aus Plan 04-07 (siehe oben). Grundlinie des Auftrags war 3373 passed / 217 skipped; die Differenz sind die 62 Tests dieses Plans plus die Tests der drei Parallelplaene |
| `uv run ruff check --no-cache ../ci/eval tests/test_eval_match.py tests/test_eval_metrics.py` | All checks passed |
| `uv run ruff check --no-cache . ../ci` | 12 Befunde, alle in `ci/zoo/proof.py` (Plan 04-07), keiner in einer Datei dieses Plans |
| `uv run ruff format --check --no-cache . ../ci` | alle Dateien formatiert |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 1 error, und zwar in `ci/zoo/proof.py:782` (Plan 04-07); 0 in den Dateien dieses Plans |
| `uv run vulture` | kein Befund |
| `grep -v '^#' ci/eval/metrics.py \| grep -c "import pymupdf\|import pikepdf\|from pii_redaction_backend"` | 0 (ebenso fuer `match.py`) |

## Positive Controls

Jedes Tor dieses Plans hat eine Gegenprobe, die es feuern laesst:

- **Unabhaengigkeit:** der AST-Waechter laeuft ueber beide Module und zusaetzlich ueber einen praeparierten Quelltext mit `import pikepdf`, der erkannt wird.
- **Exakter Vergleich:** im selben Test, der den Joker belegt, steht die Gegenkontrolle, dass der exakte Vergleich an genau diesem Wert scheitert.
- **Toleranz:** zwei Abweichungen werden gefunden, drei nicht; zwei Joker kosten nichts, zwei falsche Buchstaben schon, und mit erhoehter Toleranz werden auch sie gefunden.
- **Deckung:** zu jedem Hand-Fall der Kennzahlen die Gegenrichtung (ein Zeichen mehr gedeckt, ein Zeichen weniger gedeckt, Leerzeichen statt Buchstabe).
- **Ebenen:** die Mischung E1/E2 wird in beide Richtungen geprueft, und derselbe Satz Spannen auf einer Ebene rechnet fehlerfrei.
- **Zellenbesetzung:** 29 Gold-Spannen ergeben `zu_wenig`, 30 ergeben `belastbar`; ein Dokument ergibt ein Intervall der Breite 0 und `zu_wenig`, 30 Dokumente ergeben `belastbar`.
- **Positivkontrolle:** der ungeschwaerzte Originaltext besteht sie, auch ein von einem schlechten Extraktor verdorbener; ein fehlender Wert laesst sie fallen und erscheint nur als Fingerabdruck.

## Known Stubs

Keine. Dass noch keine echten Messdaten durch diese Module laufen, ist die Arbeitsteilung der Phase: die Darstellung baut 04-08, den Testsatz 04-09 bis 04-14, den Tresor 04-16, das Tor 04-21.

## Threat Flags

Keine neue Angriffsflaeche. Die drei Threats des Plans sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-06 (Recall faelschlich 100 Prozent) | unscharfer Abgleich mit Joker, Positivkontrolle als Pflichtargument vor Recall **und** vor beiden Hauptkennzahlen | `test_no_number_of_this_module_exists_without_a_passed_positive_control`, `test_two_garbled_glyphs_only_pass_because_a_joker_costs_nothing` |
| T-04-07 (Leckrate 0 aus kleiner Stichprobe) | Wilson statt Normalapproximation, Zustand `zu_wenig` unter 30 Gold-Spannen, Bootstrap ueber Dokumente | `test_wilson_over_zero_of_a_hundred_has_a_lower_bound_of_zero_and_a_real_upper_bound`, `test_leak_rate_over_a_fully_covered_span_is_zero_but_never_a_certain_zero`, `test_a_cell_under_thirty_gold_spans_carries_no_percentage_but_the_state_zu_wenig` |
| T-04-08 (Gold-Spanne im Klartext in einer Meldung) | `fingerprint()` als einziger Weg in eine Meldung, Wahrheitswert auf der Assert-Zeile | `test_positive_control_fails_and_names_the_missing_span_only_as_a_fingerprint`, `test_the_broken_control_reports_fingerprints_only_and_no_gold_value` |

## Next Phase Readiness

- **Plan 04-08** (Darstellung) hat `Rate.state`, `Rate.interval`, `Interval` und `Precision` samt Aufschluesselung; die Entscheidung "Prozentzahl oder `zu_wenig`" ist bereits gefallen und muss nicht nachgebaut werden.
- **Plan 04-09** (Testsatz) hat mit `Span` die Pflichtfelder und die geschlossenen Listen; eine Spanne mit unbekanntem Format, Dokumenttyp, Sprache oder Namensherkunft laesst sich gar nicht erst bauen.
- **Phase 5 (Leck-Pruefer)** hat in `find_spans` und `positive_control` denselben Abgleich, den der Pruefer braucht (Pitfall 9), und kann ihn uebernehmen statt einen zweiten zu schreiben.
- **Offen und bewusst offen:** die Deckungsmengen (`coverage`) erzeugt noch niemand; sie kommen in Phase 5 aus dem Pruefer (E2) und in Phase 8 aus dem Erkenner (E1).

## Self-Check: PASSED

- Alle vier Dateien liegen im Baum: `ci/eval/match.py`, `ci/eval/metrics.py`, `backend/tests/test_eval_match.py`, `backend/tests/test_eval_metrics.py`.
- Beide Commits sind in der Historie: `ce46656` (RED), `6a2d41f` (GREEN), in dieser Reihenfolge.
- Kein Commit dieses Plans enthaelt eine Datei ausserhalb von `files_modified`; `backend/pyproject.toml`, `backend/uv.lock`, `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` wurden nicht angefasst.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
