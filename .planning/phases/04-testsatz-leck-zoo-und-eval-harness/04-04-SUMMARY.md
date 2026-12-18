---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 04
subsystem: testing
tags: [corpus, namen, wikidata, sparql, csv, recall, lizenz]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "RESEARCH.md Muster 7 (Namensherkunft ehrlich messen) und Annahme A5 (Datenlizenz)"
provides:
  - "ci/corpus/name_origins.csv: 845 Namensbestandteile in acht Sprachraumgruppen, je Zeile Quelle, Lizenz, Schwierigkeitsmerkmal und Herleitung"
  - "ci/corpus/names.py: Laden mit Pflichtfeldpruefung, groups(), draw() mit festem Seed"
  - "Belegte Lizenzlage des Perzeptionsdatensatzes (CC-BY-4.0 ueber den OSF-Hinterlegungsort)"
affects: [04-09, 04-10, 04-21, 06, 14]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Herkunft je Zeile statt je Tabelle: eine gemischte Tabelle aus zwei Quellen ist zulaessig, weil jede Zeile ihre eigene Quelle und Lizenz traegt"
    - "Schwierigkeitsmerkmal mechanisch aus dem Wert abgeleitet, Reihenfolge der Regeln im Kopf der CSV festgeschrieben"
    - "Zusammengesetzte Werte tragen die Spalte derivation mit den belegten Bestandteilen, nie eine erfundene Herkunft"
    - "draw() ordnet nach blake2b ueber Seed und Wert statt ueber random, also maschinen- und versionsunabhaengig gleich"

key-files:
  created:
    - ci/corpus/name_origins.csv
    - ci/corpus/names.py
    - backend/tests/test_name_origins.py
  modified: []

key-decisions:
  - "Entscheid: begutachtete Quelle. Der Abschnitt Data availability nennt selbst keine Lizenz, verweist aber auf den OSF-Hinterlegungsort, und der traegt CC-By Attribution 4.0 International; damit ist Weiterverwendung mit Namensnennung erlaubt"
  - "Die Studie deckt nur vier der acht Gruppen ab (de, tr, ar_latin, fr), pl, ru_latin, vi und it stehen deshalb auf Wikidata CC0; das ist eine Abdeckungs-, keine Lizenzfrage"
  - "Faker wurde nicht benutzt, weil ohne Faker keine Zeile leer geblieben waere"
  - "Die Laendergruppen der Studie werden ausdruecklich auf Sprachraeume abgebildet (Germany und CH-DE zu de, CH-FR zu fr, Turkey zu tr, Morocco zu ar_latin); diese Abbildung steht im Kopf der CSV"
  - "ru_latin traegt beide Umschriften (Iwanow und Ivanov), weil Behoerdenunterlagen beide Formen enthalten"

patterns-established:
  - "Jedes Tor des Laders hat eine Gegenkontrolle: die echte Tabelle laedt, eine Kopie mit genau einem verdorbenen Feld nicht"
  - "Der Lader weist die ganze Tabelle zurueck, nicht nur die kaputte Zeile; eine Tabelle unter Mindestbesetzung ist unbrauchbar, nicht halb brauchbar"

requirements-completed: [REL-01]

# Metrics
duration: ~55min
completed: 2026-12-18
---

# Phase 4 Plan 04: Namensgrundlage des Testsatzes Summary

**845 Namensbestandteile in acht Sprachraumgruppen, jede Zeile mit belegter Quelle und Lizenz, dazu ein Lader, der eine Tabelle unter der Besetzungsregel zurueckweist.**

## Performance

- **Duration:** ca. 55 min (erster Commit 05:45, zweiter Commit 05:52 Ortszeit; davor Lizenzpruefung und Datenerhebung)
- **Started:** 2026-12-18T04:00Z (ungefaehr, der Lauf hat keine Startmarke gesetzt)
- **Completed:** 2026-12-18T04:55Z
- **Tasks:** 2 von 2
- **Files modified:** 3 (alle neu)

## Accomplishments

- Die Lizenzlage der begutachteten Quelle ist mit Wortlaut und Abrufdatum belegt und entschieden, nicht vermutet.
- Die Namenstabelle steht: acht Gruppen, je mindestens 35 Vornamen und 42 Nachnamen, kein Wert zweimal, kein Wert ohne Quelle.
- Jede der sieben schwierigen Formen ist vertreten und in der Gruppe de sind es alle sieben; die Zuordnung ist mechanisch und im Kopf der Datei nachlesbar.
- Der Lader ist ein Tor mit Gegenkontrolle: 31 Tests, darunter eine kuenstlich auf 29 Nachnamen gekuerzte Gruppe, die die Tabelle scheitern laesst.

## Task Commits

1. **Task 1: Datenlizenz belegen und entscheiden** - kein Repo-Commit (der Beleg ist dieses SUMMARY, so im Plan vorgesehen)
2. **Task 2: Namenstabelle und Lader (TDD)** - `207529f` (test, RED) und `c4c4118` (feat, GREEN)

**Plan metadata:** siehe letzter Commit dieses Plans.

## Task 1: Lizenzbeleg

### Data availability

Woertlich aus der Veroeffentlichung "The Perception of Names in Experimental Studies on Ethnic Origin: A Cross-National Validation in Europe", Scientific Data 12:1883, doi 10.1038/s41597-025-06153-8, Abschnitt "Data availability" (Abrufweg: `https://doi.org/10.1038/s41597-025-06153-8` leitet auf `https://www.nature.com/articles/s41597-025-06153-8`, HTTP 200, Abschnitt mit der Kennung `data-availability-content`):

> The dataset 28 has been deposited to OSF and is available at https://doi.org/10.17605/OSF.IO/YD5QV. The data is available in multiple formats and is accompanied with a replication package.

Abgerufen am 18.12.2026.

Der Abschnitt nennt selbst **keine** Lizenz, er verweist nur auf den Hinterlegungsort. Also wurde der Hinterlegungsort selbst gelesen, ueber die OSF-API `https://api.osf.io/v2/nodes/yd5qv/?embed=license` (HTTP 200, abgerufen am 18.12.2026). Der Knoten traegt den Titel "The Perception of Names in Experimental Studies on Ethnic Origin: A Cross-National Validation in Europe - DATASET" und als Lizenz woertlich:

> "name":"CC-By Attribution 4.0 International"

mit dem vollen Lizenztext im Feld `text` ("Creative Commons Attribution 4.0 International Public License ...").

**Entscheid: begutachtete Quelle.** CC BY 4.0 erlaubt die Weiterverwendung mit Namensnennung, steht damit in der im Plan genannten Liste (CC0, CC BY oder ausdruecklich freie Nutzung), und die Namensnennung ist erfuellt: der Kopf von `ci/corpus/name_origins.csv` nennt Titel, Erstautor mit dem Hinweis auf 23 weitere Autoren, Fundstelle, beide DOI und die Lizenz, und jede betroffene Zeile traegt `CC-BY-4.0` plus das Quellzeichen `osf:yd5qv#<Gruppe>`.

Der Rueckfall auf Wikidata CC0 war damit aus Lizenzgruenden nicht noetig. Wikidata steht trotzdem in der Tabelle, aber aus einem anderen Grund: Abdeckung. Die Studie bewertet 1078 Namen aus neun Erhebungslaendern, ihre Gruppen sind aber Herkunftslaender der Wahrnehmung, und darunter sind keine polnischen, russischen, vietnamesischen und italienischen Namen. Vier der acht Gruppen stehen deshalb vollstaendig auf Wikidata, und auch die vier gedeckten Gruppen wurden auf die Mindestbesetzung aufgefuellt (die Studie gibt zum Beispiel nur 16 deutsche und 20 deutschschweizer Namen, also 16 verschiedene Nachnamen).

### Annahme fuer das Risikoregister (Plan 04-21)

- **A-04-04-01:** Die Herkunftsangabe hat in dieser Tabelle zwei verschiedene Staerken. Zeilen aus der Studie tragen eine in neun Laendern an 8240 Befragten validierte Wahrnehmung; Zeilen aus Wikidata tragen nur eine Sprachzuordnung des Namens (P407), also keine Aussage darueber, wie der Name wahrgenommen wird. Fuer die vier Gruppen pl, ru_latin, vi und it und fuer alle aufgefuellten Zeilen gilt deshalb dieselbe gesunkene Validitaet wie beim Rueckfall. Die Messung bleibt moeglich, die Aussage lautet dann "der Erkenner wird bei dieser Namensform schlechter", nicht "bei Personen dieser Herkunft". Jede Zeile sagt ueber ihre Spalte `source`, welche der beiden Staerken sie hat.

## Files Created/Modified

- `ci/corpus/name_origins.csv` - 845 Zeilen Namensbestandteile mit 48 Zeilen Kommentarblock im Kopf (Quellen, Lizenzen, Abrufdatum, Abbildung der Laendergruppen auf Sprachraeume, Regelreihenfolge des Schwierigkeitsmerkmals, Besetzungsregel)
- `ci/corpus/names.py` - `load()`, `groups()`, `draw()`, frozen dataclass `Name`, geschlossene Listen fuer Gruppe, Art, Schwierigkeit, Lizenz und Herleitung
- `backend/tests/test_name_origins.py` - 31 Tests, je Tor eine Gegenkontrolle

### Besetzung der Tabelle

| Gruppe | given | family | nicht plain |
|---|---|---|---|
| de | 72 | 86 | 49 (alle sieben Merkmale) |
| tr | 68 | 50 | 36 |
| ar_latin | 54 | 42 | 4 |
| pl | 46 | 50 | 23 |
| ru_latin | 45 | 54 | 4 |
| vi | 35 | 42 | 59 |
| it | 49 | 47 | 4 |
| fr | 56 | 49 | 18 |

Quellenanteile: 198 Zeilen aus der Perzeptionsstudie (CC-BY-4.0), 647 aus Wikidata (CC0-1.0), davon 12 zusammengesetzte Zeilen mit ausgewiesener Herleitung.

## Decisions Made

1. **Entscheid: begutachtete Quelle** (Begruendung oben).
2. **Gemischte Tabelle statt einer Quelle.** Der Plan laesst das ausdruecklich zu, weil jede Zeile ihre Quelle traegt. Reihenfolge: zuerst die Studie, dann Wikidata.
3. **Wikidata nicht ueber eine Rangliste, sondern ueber Pruefung benannter Kandidaten.** Die Abfrage "haeufigste Nachnamen je Sprache" lief zweimal in den Zeitablauf des Abfragedienstes (HTTP 500, `TimeoutException`), auch in der sparsamen Fassung ueber die Zahl der Sitelinks. Statt einer Rangliste wurde deshalb je Gruppe eine Kandidatenliste gegen Wikidata geprueft: aufgenommen wurde nur, was dort als Item mit P31 Familienname beziehungsweise Vorname und P407 der Gruppensprache zurueckkam, samt QID. Damit ist die Herkunftsangabe belegt, nicht behauptet, und die Namen bleiben zugleich gebraeuchlich genug, um einen Testsatz nicht zu verzerren.
4. **Lateinschrift fuer ar_latin und ru_latin ueber das Wikidata-Label in de, en oder mul.** Die Spalte `note` sagt je Zeile, welches Label den Wert gegeben hat. `ru_latin` traegt die deutsche Umschrift (Iwanow, 37 Nachnamen) und die englische (Ivanov, 15), weil beide in Behoerdenunterlagen vorkommen.
5. **Schwierigkeitsmerkmal mechanisch, mit fester Reihenfolge.** Leerzeichen vor Bindestrich vor Schlusspunkt vor Homonym vor diakritischem Zeichen vor plain. Nur `homonym` braucht eine Liste, sie steht in der Herleitung der Zeile nicht, sondern ergibt sich aus der Regel im Kopf; aufgenommen wurden nur Namen, die wirklich ein deutsches Wort sind (Koch, Bauer, Jaeger, Graf und 35 weitere; Schmidt, Becker, Roth und Otto wurden dabei ausgeschieden, weil sie keines sind).
6. **Zusammengesetzte Werte sind als solche gekennzeichnet.** Zwoelf Zeilen sind nicht woertlich aus ihrer Quelle, sondern aus belegten Bestandteilen gebaut: Bindestrichnamen, Doppelvornamen, Initialen und der Namenszusatz "von". Sie tragen in `derivation` die Bestandteile (zum Beispiel `hyphen:Schaefer+Koch`) und in `source` die QID jedes Bestandteils. Erfunden ist daran die Zusammensetzung, nicht die Herkunft, und genau das steht in der Zeile.
7. **Keine Personen aus dem echten Leben.** Adelsnamen lebender Personen wurden als mehrteilige Form ausdruecklich nicht genommen, obwohl Wikidata sie haette belegen koennen; der Namenszusatz wird stattdessen vor einen belegten, unverfaenglichen Nachnamen gesetzt.
8. **Der Lader weist die ganze Tabelle zurueck**, wenn eine Gruppe unter 30 Namen je Art faellt, weniger als drei nicht-plain-Zeilen traegt oder in de ein Merkmal fehlt. Begruendung: eine Tabelle, die die Zellenbesetzung nach Muster 5 nicht traegt, liefert keine auswertbare Zelle, also ist das ein Fehler und keine Warnung.

## Deviations from Plan

### Auto-fixed Issues

**1. [Regel 1 - Fehler] Das Testmodul lud den Lader bei jedem Aufruf neu**

- **Found during:** Task 2 (GREEN)
- **Issue:** Der Helfer `names()` baute je Aufruf eine neue Modulinstanz. Zwei Instanzen haben zwei verschiedene Klassen `Name`, und eine frozen dataclass vergleicht nur innerhalb ihrer Klasse gleich. `load(TABLE) == load()` und `draw(...) == draw(...)` schlugen deshalb fehl, obwohl Felder und Werte identisch waren.
- **Fix:** `functools.cache` auf den Helfer, wie es `tests/conftest.py` fuer `ci_module` auch macht. Eine Instanz je Lauf.
- **Files modified:** backend/tests/test_name_origins.py
- **Verification:** 31 Tests gruen; die beiden Vergleichstests schlagen ohne den Cache nachweislich fehl (so lief der erste GREEN-Versuch).
- **Committed in:** c4c4118

**2. [Regel 2 - fehlende Pflichtangabe] Namensnennung der CC-BY-Quelle im Kopf der Tabelle**

- **Found during:** Task 2
- **Issue:** CC BY 4.0 verlangt die Nennung der Urheber. Der erste Kopf nannte nur Titel und DOI.
- **Fix:** Zeile mit Erstautor, Hinweis auf 23 weitere Autoren, Fundstelle und Lizenz ergaenzt; die Autorenliste selbst steht unter dem DOI.
- **Files modified:** ci/corpus/name_origins.csv
- **Verification:** Test `test_the_comment_block_names_source_licence_and_retrieval_date`.
- **Committed in:** c4c4118

### Abweichungen in der Umsetzung, nicht am Ziel

**3. Die Spalten sind acht statt sechs.** Der Plan nennt group, kind, value, source, licence, difficulty. Dazu kamen `derivation` (woertlich oder aus welchen belegten Teilen gebaut) und `note` (welches Wikidata-Label beziehungsweise welche Studiengruppe die Zeile gab). Grund: ohne diese beiden Spalten waeren die zwoelf zusammengesetzten Zeilen von woertlichen nicht zu unterscheiden, und bei ar_latin und ru_latin bliebe offen, woher die Lateinschrift kommt. `note` ist das einzige Feld, das leer sein darf.

**4. Der Kommentarblock steht in der CSV, nicht in einer eigenen README.** Der Plan liess beides zu. Der Lader ueberspringt Zeilen, die mit `#` beginnen; so bleibt die Datei eine Datei.

**5. Der Umfang liegt bei 845 statt bei den geforderten 480 Zeilen.** Alles Geprueftes wurde aufgenommen, nichts gekuerzt (Owner-Auftrag Qualitaet und Umfang).

---

**Total deviations:** 2 auto-fixed (1x Regel 1, 1x Regel 2), 3 Umsetzungsabweichungen ohne Zielaenderung
**Impact on plan:** keine Ausweitung des Umfangs; beide Auto-Fixes waren fuer Richtigkeit beziehungsweise Lizenztreue noetig.

## Issues Encountered

1. **Der Wikidata-Abfragedienst bricht bei Ranglisten ab.** Zwei Fassungen (Zahl der Namenstraeger ueber P734/P735, Zahl der Sitelinks) liefen in den Zeitablauf (HTTP 500 mit `java.util.concurrent.TimeoutException`). Geloest ueber Pruefung benannter Kandidaten statt Rangliste (siehe Entscheidung 3). Nebenwirkung: 429 nach mehreren Abfragen in kurzer Folge, deshalb `curl --retry 5 --retry-delay 25 --retry-all-errors`.
2. **Gegenprobe mit einem anderen Muster als die Umsetzung.** Die Tabelle entstand ueber SPARQL. Zur Kontrolle wurden vier Zeilen aus vier verschiedenen Gruppen ueber einen anderen Weg geprueft, die Entity-API `Special:EntityData/<QID>.json`: Q41558505 (Haddad, P31 Q101352, P407 Q13955), Q15891793 (Malgorzata, P31 Q11879590, P407 Q809), Q21494402 (Nguyen, P31 Q101352, P407 Q9199), Q28886017 (De Luca, P31 Q101352, P407 unter anderem Q652). Alle vier bestaetigt.
3. **Zwei fremde Fehlschlaege in der Vollsuite, ausserhalb des Umfangs dieses Plans.** `tests/test_shared_scripts_lint.py::test_the_shared_scripts_pass_ruff_check` und `...pass_ruff_format` scheitern an `ci/corpus/fetch_public.py` Zeile 85 (E501, 121 Zeichen, und die zugehoerige Formatierung). Diese Datei gehoert einem der beiden parallel laufenden Plaene (04-02 oder 04-05) und wurde hier nicht angefasst. Eigene Dateien sind gruen. Die Datei muss der zustaendige Plan formatieren, sonst bleibt das Python-Tor in CI rot.

## Quality Gates

Alle im Ordner `backend`, Stand nach dem GREEN-Commit:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_name_origins.py` | 31 passed |
| `uv run pytest -q` (Vollsuite) | 3291 passed, 217 skipped, **2 failed** (fremd, siehe Issue 3) |
| `uv run ruff check --no-cache . ../ci` | All checks passed (eigene Dateien; `fetch_public.py` kam spaeter dazu) |
| `uv run ruff format --check --no-cache . ../ci` | 216 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | ohne Befund |

## User Setup Required

None - keine externe Einrichtung noetig.

## Next Phase Readiness

- Plan 04-09 kann die Gold-Personen bauen: `draw(group, n, seed)` liefert reproduzierbar und ohne Zuruecklegen, und ueber alle acht Gruppen hinweg keinen Wert doppelt.
- Plan 04-10 und der Harness koennen den Recall je Gruppe berichten; die Zellenbesetzung nach Muster 5 ist durch den Lader garantiert.
- Fuer Plan 04-21 liegt A-04-04-01 bereit (zwei verschiedene Staerken der Herkunftsangabe in einer Tabelle).
- Offen und nicht von diesem Plan zu loesen: `ci/corpus/fetch_public.py` muss von seinem Plan formatiert werden.

## Self-Check: PASSED

- `ci/corpus/name_origins.csv` FOUND
- `ci/corpus/names.py` FOUND
- `backend/tests/test_name_origins.py` FOUND
- Commit `207529f` FOUND
- Commit `c4c4118` FOUND

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
