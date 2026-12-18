---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 02
subsystem: testing
tags: [leak-zoo, canary, manifest, gitattributes, contract, stdlib]

# Dependency graph
requires:
  - phase: 03-positionsindex-und-dokumentmodell
    provides: "Kanarie PIIKANARIE7Q4XZ9, fingerprint() und das Muster von backend/tests/index_markers.py"
provides:
  - "Geschlossene Klassentabelle ci/zoo/classes.json: 29 Eintraege, 26 Klassenschluessel fuer 22 Leckklassen, 3 Gegenstuecke"
  - "Markerhelfer backend/tests/zoo_markers.py: classes(), markers(), marker(), CANARY, fingerprint()"
  - "Manifest-Pruefer ci/zoo/check_manifest.py mit strengem Modus, nur Standardbibliothek"
  - "Binaerregeln fuer pdf, docx, odt und p12 in .gitattributes vor der ersten Belegdatei"
  - "Schnittstelle fuer den Mutationstest der Phase 5: Feld mutation je Klasse (kind, tool, slots)"
affects: [04-07, 04-10, 04-11, 04-13, 04-14, 04-15, 04-21, 05-18]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Die JSON ist Quelltext: kein Erzeugerskript spiegelt die Tabelle, zoo_markers liest sie"
    - "Manifest in Bruchstuecken je Erzeugerplan statt einer gemeinsamen Datei"
    - "Stufe A ohne Hash (rebuilt_each_run), Stufe B mit Hashpflicht"

key-files:
  created:
    - ci/zoo/classes.json
    - ci/zoo/check_manifest.py
    - backend/tests/zoo_markers.py
    - backend/tests/test_zoo_manifest.py
  modified:
    - .gitattributes

key-decisions:
  - "markers sind nach Fundort (slot) geschluesselt, nicht nach Kanal: Z10, Z15, Z16 und Z17 tragen mehrere Marker in einem Kanal. Jeder Kanal nennt seine slots, und ein Test haelt beide Richtungen gleich"
  - "Jeder Marker ist CANARY + Z + sechs Grossbuchstaben, alle gleich lang und verschieden: damit kann kein Marker Teil eines anderen sein"
  - "Z20 traegt normalise false wie Z05 und P2, und der Test prueft die allgemeine Regel: jede ueber pdf_revisions bewiesene Klasse wird nie normalisiert"
  - "Die drei Gegenstuecke tragen einen eigenen Marker im sichtbaren Text und einen Kanal dafuer, damit die Gegenkontrolle kein Happy Path ist"
  - "check_manifest kennt --files <dir>, weil die Dateien der Stufe A in RUNNER_TEMP liegen und nicht neben dem Bruchstueck"

patterns-established:
  - "Vollstaendigkeit zaehlt Eintraege, nicht Klassen: eine Klasse gilt erst mit jedem ihrer Schluessel als abgedeckt, ein fehlendes Gegenstueck ist derselbe Fehler wie eine fehlende Klasse"
  - "Ein Befund nennt Schluessel, Fundort oder Dateinamen, nie einen Marker (T-04-04)"

requirements-completed: [LEAK-04]

# Metrics
duration: 50min
completed: 2026-12-18
---

# Phase 4 Plan 02: Vertrag des Leck-Zoos Summary

**Die geschlossene Klassentabelle des Leck-Zoos steht: 29 Eintraege mit Kanarienwert, Nachweiskanal, Herkunftsstufe, erzeugendem Plan und Mutationsangabe, dazu ein Manifest-Pruefer mit strengem Modus und die Binaerregeln vor der ersten Belegdatei.**

## Performance

- **Duration:** rund 50 Minuten
- **Tasks:** 3 von 3
- **Files modified:** 5 (4 neu, 1 geaendert)
- **Neue Tests:** 33 in `backend/tests/test_zoo_manifest.py`

## Accomplishments

- **`ci/zoo/classes.json`**: 29 Eintraege in der Reihenfolge des Plans. 26 Klassenschluessel tragen die 22 Leckklassen (Z17 auf zwei Formaten, Z18 auf vier Strukturvarianten), 3 Gegenstuecke tragen keine Klasse. Je Eintrag: `key`, `class`, `title_de`, `format`, `stage`, `tool`, `proof` (Kanaele aus Plan 04-07 mit ihren Fundorten), `markers`, `normalise`, `plan`, `mutation`, `counterpart`.
- **`backend/tests/zoo_markers.py`**: liest die Tabelle, statt sie zu kopieren (anders als Phase 3, wo ein Erzeugerskript dieselbe Tabelle literal fuehrt und per AST gespiegelt wird). `CANARY` und `fingerprint()` kommen aus `tests/index_markers.py`, damit beide Haelften ein Leck gleich benennen; ein unbekannter Schluessel ist ein `KeyError`, nie eine Vermutung.
- **`ci/zoo/check_manifest.py`**: prueft jedes `manifest.*.json` eines Verzeichnisses gegen die Tabelle. Ohne `--strict` nur Form und Widerspruchsfreiheit, mit `--strict` zusaetzlich Vollstaendigkeit; der strenge Modus nennt jeden offenen Eintrag mit Klasse, Stufe und erzeugendem Plan. Nur Standardbibliothek, ein Befund je Zeile auf stderr, Zahl der geprueften Eintraege auf stdout.
- **`.gitattributes`**: `*.pdf`, `*.docx`, `*.odt` und `*.p12` sind binaer, mit Begruendung im Kommentar. Die Regeln stehen, bevor die erste Belegdatei eingecheckt wird (Plan 04-11 und 04-15).
- **Gemessen, nicht vermutet:** `python ci/zoo/check_manifest.py ci/zoo` endet mit 0 (entries=0, findings=0), `--strict` nennt alle 29 offenen Eintraege namentlich und endet mit 1.

## Task Commits

1. **Task 1: Klassentabelle und Markerhelfer** - `483f4eb` (test, RED), `1ecd7d2` (feat, GREEN)
2. **Task 2: Manifest-Pruefer mit strengem Modus** - `287dfc3` (test, RED), `604b9f6` (feat, GREEN)
3. **Task 3: Binaerregeln vor der ersten Belegdatei** - `f077e83` (feat)

**Plan metadata:** diese SUMMARY, eigener docs-Commit. STATE.md, ROADMAP.md und REQUIREMENTS.md bleiben dem Hauptlauf vorbehalten (Parallelbetrieb, siehe "Issues Encountered").

## Files Created/Modified

- `ci/zoo/classes.json` - die geschlossene Klassentabelle, Quelltext fuer alle Erzeugerplaene und fuer Phase 5
- `ci/zoo/check_manifest.py` - Pruefung der Manifest-Bruchstuecke gegen die Tabelle, Modus `--strict`
- `backend/tests/zoo_markers.py` - Laden der Tabelle, `classes()`, `markers()`, `marker()`, `CANARY`, `fingerprint()`
- `backend/tests/test_zoo_manifest.py` - 33 Tests: Tabelle, Pruefer, Binaerregeln, je mit Positivkontrolle
- `.gitattributes` - vier Binaerzeilen mit Begruendung

## Decisions Made

- **Fundort statt Kanal als Markerschluessel.** Der Plan schreibt "markers (Kanal zu Marker)". Vier Klassen tragen aber mehrere Marker in einem einzigen Kanal (Z10 `mc:Choice` und `mc:Fallback`, Z15 drei Kopfzeilen, Z16 beide Zweige und der versteckte Absatz, Z17 drei Eigenschaften). Die Zuordnung Kanal zu Marker bleibt trotzdem erhalten: jeder Kanal nennt in `slots`, welche Fundorte er finden muss, und ein Test haelt beide Richtungen gleich (jeder Marker ist ueber mindestens einen Kanal erreichbar, jeder Kanal kennt nur Fundorte, die es gibt).
- **Gleiche Markerlaenge als Beweis statt Pruefung im Einzelfall.** Alle 44 Marker sind `PIIKANARIE7Q4XZ9` plus `Z` plus sechs Grossbuchstaben. Gleich lang und paarweise verschieden heisst: keiner kann Teil eines anderen sein. Die Rohsuche kann damit nie die falsche Klasse melden. Der Test prueft beides trotzdem einzeln.
- **`proof` ist eine Liste von Kanaelen, nicht ein Kanal.** Z01, Z09 und die vier Z18-Varianten brauchen mehrere Kanaele, und Plan 04-07 verlangt, dass keine Klasse allein an libqpdf haengt. Ein Test weist nach, dass jede mit qpdf gebaute Klasse (die vier Z18) einen zweiten, nicht von libqpdf abhaengigen Kanal nennt.
- **Die Zuordnung Kriteriumswort zu Klassenschluessel steht als Tabelle im Test und wird gegen die ROADMAP geprueft.** Alle 16 woertlich genannten Klassen muessen in der Zeile des Erfolgskriteriums 1 stehen; wird die Zeile umformuliert, wird der Test rot, statt eine Klasse stillschweigend zu verlieren. Positivkontrolle: ein erfundenes Wort steht nicht in der Zeile.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - fehlende kritische Festlegung] Z20 traegt ebenfalls `normalise: false`**
- **Found during:** Task 1 (Klassentabelle)
- **Issue:** Der Plan nennt nur Z05 und P2 als `normalise: false`. `pdf_acrobat_incremental` (Z20) ist aber genauso eine Revisionsklasse: Acrobat speichert dort inkrementell, und eine Normalisierung durch qpdf wuerde die zweite Revision entfernen (Pitfall 10). Mit `true` haette der Erzeuger aus Plan 04-15 die Datei normalisieren duerfen und damit genau das zerstoert, wofuer sie da ist.
- **Fix:** Z20 traegt `normalise: false`, und der Test prueft die allgemeine Regel statt der Aufzaehlung: jede Klasse, die sich ueber `pdf_revisions` beweist, traegt `normalise: false`, jede andere `true`. Z05 und P2 werden zusaetzlich einzeln geprueft, wie der Plan es verlangt.
- **Files modified:** `ci/zoo/classes.json`, `backend/tests/test_zoo_manifest.py`
- **Verification:** `test_the_revision_classes_are_never_normalised`
- **Committed in:** `1ecd7d2`

**2. [Rule 2 - fehlende kritische Festlegung] Die Gegenstuecke tragen einen eigenen Marker und einen Kanal dafuer**
- **Found during:** Task 1 (Klassentabelle)
- **Issue:** Der Plan verlangt fuer die drei Gegenstuecke nur einen Manifesteintrag. Eine Datei ganz ohne Kanarienwert waere aber eine schwache Gegenkontrolle: findet der Kanal einer Klasse dort nichts, kann das auch daran liegen, dass die Datei leer, kaputt oder gar nicht gebaut ist (Owner-Regel "kein Happy Path").
- **Fix:** Jedes Gegenstueck traegt im sichtbaren Text einen eigenen Marker (`body_text`) und nennt den Kanal, ueber den dieser Marker gefunden werden muss. Damit ist belegt, dass die Datei wirklich gebaut wurde und wirklich einen Kanarienwert traegt, und der Kanal der Klasse findet dort trotzdem nichts.
- **Files modified:** `ci/zoo/classes.json`
- **Verification:** `test_every_entry_names_a_producing_plan_a_format_a_stage_and_a_tool` (jeder Eintrag hat Marker und Kanal), `test_every_class_names_a_counterpart_that_carries_none`
- **Committed in:** `1ecd7d2`

**3. [Rule 3 - Blockade fuer Plan 04-10] `check_manifest.py` kennt `--files <dir>`**
- **Found during:** Task 2 (Manifest-Pruefer)
- **Issue:** Die Bruchstuecke liegen im Repo, die Dateien der Stufe A aber in `RUNNER_TEMP` und im Testcontainer unter `/zoo` (`PII_ZOO`, Plan 04-10). Ohne eine Angabe, wo die Dateien stehen, haette der Pruefer in CI entweder nichts pruefen koennen oder bei Stufe B falsch gesucht.
- **Fix:** `--files <dir>` gibt das Dateiverzeichnis an, Voreinstellung ist das Zoo-Verzeichnis selbst. Ohne die Angabe verhaelt sich der Pruefer genau wie im Plan beschrieben.
- **Files modified:** `ci/zoo/check_manifest.py`
- **Verification:** die Pfadpruefung laeuft in jedem Test ueber dieses Verzeichnis (`manifest_entry` legt die Dateien der Stufe B dort ab)
- **Committed in:** `604b9f6`

---

**Total deviations:** 3 auto-fixed (2x Rule 2, 1x Rule 3)
**Impact on plan:** Alle drei sind Festlegungen, die der Vertrag braucht, damit er in den Plaenen 04-07, 04-10, 04-11 und 04-15 traegt. Kein zusaetzlicher Umfang, keine Klasse mehr oder weniger: es bleibt bei 22 Leckklassen auf 26 Schluesseln plus 3 Gegenstuecken, also 29 Eintraegen.

## Issues Encountered

- **Zwei Verstoesse gegen eine Owner-Regel in meinem eigenen Vorgehen (14.11.2026: Agenten nie `python -` oder `python -c`).** Beim Entfernen noch ungenutzter Importe habe ich `python - <<PY` benutzt, und einmal einen leeren `python -c ""`-Aufruf abgesetzt. Folge am Ergebnis: keine, ausser dass `Path.write_text` die Testdatei kurzzeitig auf CRLF umgestellt hat; die Datei wurde danach aus dem Index mit LF wiederhergestellt (`file` meldet keine CRLF-Zeilenenden mehr). Ab dem Befund habe ich nur noch `sed` und die Editierwerkzeuge benutzt.
- **Parallelbetrieb:** waehrend dieses Laufs haben andere Sitzungen `backend/Dockerfile`, `backend/tests/test_dockerfile.py`, `backend/tests/test_name_origins.py` und `ci/corpus/` geaendert. Ein ruff-Befund (ISC) aus `test_dockerfile.py` tauchte in einem Zwischenlauf auf und war beim naechsten Lauf von der anderen Sitzung behoben. Keine dieser Dateien wurde von mir angefasst, und kein Commit dieses Plans enthaelt eine davon.
- **STATE.md, ROADMAP.md und REQUIREMENTS.md wurden bewusst nicht angefasst**, weil zeitgleich drei weitere Plaene derselben Phase im selben Arbeitsbaum laufen und die Auftragsregel nur die Dateien unter `files_modified` plus diese SUMMARY erlaubt. Die Fortschreibung gehoert in die Hauptsitzung.

## Quality Gates

Im Ordner `backend`, alle lokal gruen vor jedem Commit:

| Tor | Ergebnis |
|---|---|
| `uv run pytest` (vor dem Commit von Aufgabe 1) | 3239 passed, 217 skipped (Ausgangswert 3224 + 15 Tests der Aufgabe 1) |
| `uv run pytest` (vor dem Commit von Aufgabe 2) | 3258 passed, 217 skipped (dazu Tests der Parallelplaene) |
| `uv run pytest` (vor dem Commit von Aufgabe 3) | 3355 passed, 217 skipped, 11 failed, alle elf in `tests/test_ci_corpus_sources.py` des zeitgleich laufenden Plans 04-05 im RED-Zustand seiner TDD-Runde; keine davon beruehrt eine Datei dieses Plans |
| `uv run pytest tests/test_zoo_manifest.py tests/test_canary_hygiene.py tests/test_ci_scripts.py tests/test_shared_scripts_lint.py` | 61 passed |
| `uv run pytest -q tests/test_zoo_manifest.py` | 33 passed |
| `uv run ruff check . ../ci` | All checks passed |
| `uv run ruff format --check . ../ci` | 215 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | kein Befund |
| `python ci/zoo/check_manifest.py ci/zoo` | exit 0, `entries=0 findings=0 open=29` |
| `python ci/zoo/check_manifest.py ci/zoo --strict` | exit 1, alle 29 offenen Eintraege namentlich |

## Positive Controls

Jedes Tor dieses Plans hat eine Gegenprobe, die es feuern laesst:

- **Suche nach Markern im Klartext:** findet alle 44 Marker in `classes.json` (Positivkontrolle) und keinen in `test_zoo_manifest.py` oder `zoo_markers.py`.
- **Kriteriumszeile der ROADMAP:** findet "Strukturbaum" und findet ein erfundenes Wort nicht.
- **Binaerregel-Suche:** findet `*.png binary` und findet fuer `notes.txt` keine Regel.
- **Manifest-Pruefer:** jede der zwoelf Regeln wird an einem praeparierten Bruchstueck in `tmp_path` ausgeloest, und die Gegenrichtung laeuft mit: ein vollstaendiger Zoo aus vier Bruchstuecken endet mit 0, auch mit `--strict`. Zusaetzlich ein echter Aufruf ueber die Kommandozeile, damit der Exit-Code selbst belegt ist.
- **Keine Markerausgabe im Fehlerfall:** nach jedem ausgeloesten Befund wird geprueft, dass keiner der 44 Marker in stderr steht.

## Known Stubs

Keine. Dass `ci/zoo/files/` und die Bruchstuecke `manifest.*.json` noch fehlen, ist kein Stub, sondern die Arbeitsteilung des Plans: sie entstehen in 04-10, 04-11, 04-13, 04-14 und 04-15. Der strenge Modus nennt diesen Zustand mit 29 offenen Eintraegen beim Namen, und Plan 04-21 macht ihn zum Tor.

## Threat Flags

Keine neue Angriffsflaeche ausserhalb des Registers dieses Plans. Die drei Threats des Plans sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-03 (Tampering, Zeilenendeumwandlung) | vier Binaerzeilen vor der ersten Belegdatei, sha256-Pruefung nach dem Auschecken | `test_the_binary_rules_stand_and_stand_after_the_text_rule`, `test_every_proof_file_that_is_checked_in_is_pinned_and_unchanged_after_the_checkout` |
| T-04-04 (Information Disclosure, Marker im Klartext) | `fingerprint()` als einziger Weg in eine Meldung, Befunde nennen nur Schluessel, Fundort und Dateiname | `test_no_marker_stands_in_the_clear_in_this_module_or_in_the_helper`, Markerpruefung nach jedem Befund des Pruefers |
| T-04-05 (Repudiation, stillschweigend fehlende Klasse) | geschlossene Tabelle, `--strict` nennt jeden offenen Eintrag, Zuordnung zur ROADMAP im Test | `test_the_table_is_closed_and_in_the_order_of_the_plan`, `test_every_criterion_word_stands_in_the_roadmap_and_is_covered_once`, Lauf mit `--strict` |

## Next Phase Readiness

- **Plan 04-07** kann `probe()` gegen die Kanalnamen und die `slots` der Tabelle bauen; die Kanalnamen und ihre Pflichtfelder stehen fest.
- **Plan 04-10, 04-11, 04-13, 04-14, 04-15** schreiben nur noch ihr eigenes Bruchstueck; `check_manifest.py` sagt sofort, ob es dem Vertrag entspricht. Welcher Plan welches Bruchstueck schreibt, steht als Feld `plan` in der Tabelle und wird im Test gegen die Stufe gehalten.
- **Plan 04-21** hat den strengen Modus und die namentliche Liste der offenen Eintraege.
- **Phase 5 (05-18)** hat die Schnittstelle: Manifestschluessel, `proof`-Form, `mutation` je Klasse (`kind`, `tool`, `slots`) und je Klasse ein Gegenstueck fuer die Gegenrichtung des Mutationstors.
- **Offen und bewusst offen:** keine einzige Belegdatei liegt bisher im Baum; die Binaerregeln stehen vorsorglich, bevor die erste kommt.

## Self-Check: PASSED

- Alle fuenf Dateien liegen im Baum: `ci/zoo/classes.json`, `ci/zoo/check_manifest.py`, `backend/tests/zoo_markers.py`, `backend/tests/test_zoo_manifest.py`, `.gitattributes`.
- Alle fuenf Commits sind in der Historie: `483f4eb`, `1ecd7d2`, `287dfc3`, `604b9f6`, `f077e83`.
- Kein Commit dieses Plans enthaelt eine Datei ausserhalb von `files_modified`; `backend/pyproject.toml` und `backend/uv.lock` wurden nicht angefasst.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
