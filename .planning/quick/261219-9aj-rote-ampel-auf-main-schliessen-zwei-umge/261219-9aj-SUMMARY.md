---
phase: quick-261219-9aj
plan: 01
subsystem: testing
tags: [pytest, lxml, libxml2, tesseract, leak-zoo, ci]

requires:
  - phase: quick-261219-7j5
    provides: "Stufe A des Leck-Zoos vollstaendig (14 von 14 Klassen), gruene Vollsuite als Ausgangslage"
  - phase: 04-11
    provides: "die eingefrorene Stufe-B-Datei docx_cropped_image.docx samt Pin in HELD_BACK_PINS"
provides:
  - "Die Deckenhoehe des XML-Parsers wird in jedem Lauf gemessen (Verdopplung plus Bisektion gegen parse_part) statt als Zahl gepinnt"
  - "Der Haltegrund einer zurueckgehaltenen Zoo-Klasse gilt je Umgebung und wird von aussen gemessen (shutil.which plus tesseract --list-langs)"
  - "Die Rezeptregel, die Grenze und den Plan des faelligen Fragmenteintrags festhaelt, mit Positivkontrolle"
affects: [04-18, 04-13, 04-14, 04-15]

actuals:
  tokens: 28691
  tasks: 3
  commits: 5
plan_head_before: 7c19fa5b6b6e3999121aa47547f1523582560e20
plan_head_after: 08bfab3f23c7280a85a184d0327e6a21cf2dba06

tech-stack:
  added: []
  patterns:
    - "Eine Umgebungseigenschaft wird gemessen, nicht gepinnt: der Messwert steht nur noch mit Datum und Umgebung im Kommentar und wird von nichts gelesen"
    - "Das Urteil eines Tests haengt an einer Umgebungsmessung aus der Gegenrichtung (das Werkzeug selbst statt unseres Kanals), damit kein Zweig schlafen kann"
    - "Beschwerdemuster: ein Helfer gibt eine Liste fester Woerter zurueck, leere Liste gleich sauber, und eine Positivkontrolle feuert jede Beschwerde einzeln ueber geschmiedete Werte"

key-files:
  created:
    - ".planning/quick/261219-9aj-rote-ampel-auf-main-schliessen-zwei-umge/FINDINGS.md"
  modified:
    - "backend/tests/test_index_office_paths.py"
    - "backend/tests/test_zoo_stage_b.py"
    - "ci/zoo/recipes/stage_b.md"

key-decisions:
  - "Fall 2 ueber Weg (b) geloest (Haltegrund je Umgebung) statt ueber Weg (a) (Fragmenteintrag), weil ein Eintrag drei Faelle auf jedem Rechner ohne Engine rot macht und seine Zahlenaussage auf der ungepinnten Engine des Runners ruhen wuerde"
  - "Weg (b) wurde verschaerft statt stummgeschaltet: wo die Engine liest, ist ein Urteil Pflicht und die Klasse muss sich vollstaendig beweisen (Gleichheit, nicht Teilmenge)"
  - "Die Decke des XML-Parsers ist grundsaetzlich nicht pinnbar, weil sie mit dem libxml2 des lxml-Wheels wandert; sie wird deshalb in jedem Lauf an der Produkttuer parse_part gemessen"
  - "Die zweite Haelfte von Fall 2 ist auf diesem Rechner nicht messbar und steht als aufgeschobene CI-Messung mit den genau zu lesenden Zeilen da, statt als Versprechen"

patterns-established:
  - "Messwert statt Pin: eine Zahl, die mit der Plattform wandert, steht als datierter Messwert im Kommentar und wird zur Laufzeit neu gemessen"
  - "Umgebungsmessung aus der Gegenrichtung: shutil.which und tesseract --list-langs statt des Urteils des eigenen Kanals"

# Bewusst leer: dieser Quick hat zwei Nachweise repariert und keine Anforderung erfuellt.
# DOC-01 steht als "Teilweise" (AR-03-06), LEAK-04 als "Pending" (Release-Tor Mutationstest nicht
# gelaufen). Siehe Abweichung 2. Eingezahlt wurde auf: DOC-01, DOC-03, LEAK-04.
requirements-completed: []
requirements-contributed: [DOC-01, DOC-03, LEAK-04]

coverage:
  - id: D1
    description: "Die Deckenhoehe des XML-Parsers wird gemessen statt gepinnt, und beide Haelften werden an der gemessenen Zahl behauptet"
    requirement: "DOC-01"
    verification:
      - kind: unit
        ref: "backend/tests/test_index_office_paths.py#test_the_parser_caps_the_nesting_before_the_recursion_can"
        status: pass
      - kind: unit
        ref: 'cd backend && uv run pytest -q -rs -m "not container" tests/test_index_office_paths.py (29 passed)'
        status: pass
    human_judgment: false
  - id: D2
    description: "Der Haltegrund der Klasse Z07 gilt je Umgebung, von aussen gemessen, und verlangt dort, wo ein Urteil moeglich ist, die volle Klassenzusicherung"
    requirement: "LEAK-04"
    verification:
      - kind: unit
        ref: "backend/tests/test_zoo_stage_b.py#test_every_held_back_file_still_has_the_reason_that_holds_it_back[docx_cropped_image.docx]"
        status: pass
      - kind: unit
        ref: "backend/tests/test_zoo_stage_b.py#test_the_held_back_rule_names_every_way_it_can_be_broken"
        status: pass
    human_judgment: false
  - id: D3
    description: "Der Rezeptabschnitt jeder zurueckgehaltenen Klasse nennt Grenze und Plan 04-18, gehalten von einem Test mit Positivkontrolle"
    requirement: "DOC-03"
    verification:
      - kind: unit
        ref: "backend/tests/test_zoo_stage_b.py#test_the_recipe_of_every_held_back_class_names_its_limit_and_where_the_entry_is_due[docx_cropped_image.docx]"
        status: pass
    human_judgment: false
  - id: D4
    description: "Beide vorbestehend roten Faelle sind auf dem Linux-Runner gruen, weil ihre Ursache behoben ist"
    verification:
      - kind: integration
        ref: "Workflow Python gates, Auftrag gates, naechster Lauf auf main nach der Owner-Freigabe (roter Lauf war 50449309977)"
        status: unknown
    human_judgment: true
    rationale: "Auf dieser Maschine liegt keine OCR-Engine im Suchpfad und das lxml-Wheel ist das Windows-Wheel; beide Haelften entscheiden sich erst auf ubuntu-24.04. FINDINGS.md Abschnitt 3 nennt die genau zu lesenden Zeilen."

duration: 18min
completed: 2026-12-19
status: complete
---

# Quick 261219-9aj: rote Ampel auf main schliessen, zwei Umgebungsunterschiede

**Die Deckenhoehe des XML-Parsers wird jetzt in jedem Lauf gemessen statt als 256 gepinnt, und der Haltegrund der Zoo-Klasse Z07 gilt je Umgebung statt je Rechner, von aussen gemessen und dort, wo ein Urteil moeglich ist, strenger als vorher.**

## Performance

- **Duration:** 18 min
- **Started:** 2026-12-19T05:58:10Z
- **Completed:** 2026-12-19T06:15:40Z
- **Tasks:** 3
- **Files modified:** 4 (3 geaendert, 1 neu)

## Accomplishments

- **Fall 1 an der Ursache geschlossen.** `PARSER_DEPTH = 256` ist ersatzlos weg. Die Decke gehoert
  dem libxml2, das DAS WHEEL mitbringt, wandert also mit der Plattform und ist grundsaetzlich nicht
  pinnbar. `_measured_ceiling()` misst sie in jedem Lauf (Startweite 8, Verdopplung bis zur ersten
  Verweigerung, dann Bisektion), jede Probe laeuft durch die Produkttuer `parse_part`, und nur das
  Urteil `damaged` gilt als Decke. Der Test behauptet beide Haelften an der gemessenen Zahl und
  zusaetzlich, dass sie ueber `DEPTH = 250` liegt.
- **Fall 2 an der Ursache geschlossen, ohne eine Zusicherung zu lockern.** Der Eintragstest fragt
  jetzt zuerst die Umgebung (`engine_state()`: `shutil.which` plus `tesseract --list-langs`) und
  urteilt dann je Zweig. Wo die Engine mit `deu` und `eng` liegt, ist ein Urteil Pflicht, nichts darf
  fehlen und die gefundenen Slots muessen genau die Slots der Klasse sein. Wo sie fehlt, muss die
  Verweigerung die Engine benennen; eine stille Verweigerung ist kein Grund mehr.
- **Der Ort des faelligen Eintrags ist jetzt selbst gehalten.** Ein neuer Test verlangt, dass der
  Rezeptabschnitt jeder zurueckgehaltenen Klasse `Grenze` und `04-18` nennt, mit Positivkontrolle auf
  einem Text ohne diesen Abschnitt.
- **Alle fuenf Tore lokal gruen, jedes einzeln gefahren**, die volle Suite ohne eine einzige Abwahl.

## Task Commits

1. **Aufgabe 1: Die Decke des Parsers messen statt pinnen**
   - RED `2f2cc50` (test) - der Fall verlangt `_measured_ceiling()`, NameError im Testkoerper
   - GREEN `4b79ffa` (fix) - die drei Messhelfer, Pin weg, Kommentar als datierter Messwert
2. **Aufgabe 2: Der Haltegrund der Klasse Z07 gilt je Umgebung**
   - RED `9bf5cb1` (test) - drei Faelle verlangen `engine_state`, `held_back_problems`, `recipe_problems`
   - GREEN `9064070` (fix) - die drei Helfer, Kommentar und Rezeptabschnitt Z07 nachgezogen
3. **Aufgabe 3: Tore, FINDINGS.md**
   - `08bfab3` (docs) - FINDINGS.md mit Messungen, Wegentscheidung und aufgeschobener Messung

Kein REFACTOR-Commit: an beiden GREEN-Staenden gab es nichts aufzuraeumen, und ein leerer Commit
waere eine Behauptung ueber Arbeit, die nicht stattgefunden hat.

**Gemessen, nicht erzaehlt:** `git rev-list --count 7c19fa5..08bfab3` = 5.

## Files Created/Modified

- `backend/tests/test_index_office_paths.py` - `_nested_part()`, `_takes()`, `_measured_ceiling()`
  und die Klammerkonstanten `CEILING_SEARCH_START`/`CEILING_SEARCH_MAX`; `PARSER_DEPTH` entfernt, der
  Kommentar ueber `DEPTH` nennt beide Umgebungen mit Datum und sagt ausdruecklich, dass es Messwerte
  und keine Pins sind.
- `backend/tests/test_zoo_stage_b.py` - `engine_state()`, `held_back_problems()`, `recipe_problems()`
  samt `HELD_BACK_RECIPE_WORDS`, `LIST_LANGS_TIMEOUT_S`, `ENGINE_ABSENT_CLAIM`; der Eintragstest auf
  das Urteil umgestellt, zwei neue Faelle (Positivkontrolle des Urteils, Rezeptregel), der Kommentar
  ueber `HELD_BACK_PINS` auf den gemessenen Stand gebracht.
- `ci/zoo/recipes/stage_b.md` - Abschnitt Z07: "Grenze dieses Rechners und der CI" zu "Grenze dieses
  Rechners", die Messung zum Auftrag `gates` seit `22f5357` ergaenzt, und ein Nachtrag, warum der
  Eintrag bei Plan 04-18 bleibt. Die drei gemessenen roten Faelle stehen wortgleich weiter drin.
- `.planning/quick/261219-9aj-rote-ampel-auf-main-schliessen-zwei-umge/FINDINGS.md` - 228 Zeilen:
  Messungen getrennt nach Herkunft, Wegentscheidung mit drei Belegen, aufgeschobene CI-Messung,
  fuenf Befunde unterwegs, sechs Luecken der neuen Tore.

## Die Messungen

### Hier gemessen (19.12.2026, Windows)

| Was | Wie | Ergebnis |
|---|---|---|
| Decke, Richtung A (Gegenprobe) | Wegwerfskript, lineare Suche ab 240 durch `parse_part` | **256 parst, 257 verweigert `damaged`**; lxml 6.1.3, `LIBXML_VERSION (2, 11, 9)` |
| Decke, Richtung B (Umsetzung) | `_measured_ceiling()`, Verdopplung plus Bisektion | **256**, an 256 parst ein Teil, an 257 Urteil `damaged` |
| Engine dieses Rechners | `shutil.which('tesseract')` | `None` |
| Probe der Klasse Z07 | echter Kanal auf der echten Datei | `found=[]`, `missing=['cropped_margin']`, `refused=('tesseract is not available, so this channel gives no verdict',)` |
| Starker Zweig, Gegenprobe | echtes Ergebnis, nur die Umgebung geschmiedet | `['refused_though_the_engine_reads', 'missing', 'found']` |

Das Zahlenpaar der Decke aus der geforderten Gegenprobe lautet also **(256 parst, 257 verweigert)**,
und beide Suchverfahren sagen dasselbe.

### Die fuenf Tore, jedes einzeln

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q -rs -m "not container"` | **3733 passed, 116 skipped, 170 deselected, 0 failed**, 167,63 s |
| `uv run ruff check .` | All checks passed, Exit 0 |
| `uv run ruff format --check .` | 216 files already formatted, Exit 0 |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | keine Ausgabe, Exit 0 |

Keine Abwahl war noetig. Die 170 abgewaehlten Faelle tragen den Marker `container` und kommen aus dem
Befehl des Plans selbst. Ausgangslage vor dem Lauf: 3731 passed; die zwei neuen Faelle erklaeren die
Differenz.

## Strenge je Aenderung

Der Plan verlangt, jede Aenderung der beiden Testdateien einzeln zu beurteilen. Drei Zeilen sind
verschwunden, hier jede mit ihrem Ersatz:

| Entfernt | Ersatz | Urteil |
|---|---|---|
| `assert parse_part(allowed.encode()) is not None` | `assert parse_part(_nested_part(ceiling)) is not None`, dazu neu `assert ceiling > DEPTH` | **strenger** (eine Zusicherung mehr, und die Zahl ist gemessen statt gepinnt) |
| `assert key not in entries()` | Beschwerde `entry` im Urteil | **gleich streng** (dieselbe Aussage, nur im Helfer) |
| `pytest.fail("... write its entry ... (plan 04-18)")` | im lesenden Zweig: `refused == ()`, `missing == []`, `found` gleich den Slots der Klasse; im nicht lesenden Zweig: die Verweigerung muss die Engine benennen (`silent_refusal`) | **Bedeutung gewechselt**, siehe unten |

Alles Uebrige ist Zuwachs: `silent_refusal`, `engine_called_absent`,
`refused_though_the_engine_reads`, die Umgebungsmessung, die Positivkontrolle des Urteils und die
Rezeptregel gab es vorher nicht.

**Die eine Zusicherung, die ihre Bedeutung gewechselt hat, ehrlich benannt:** vorher verlangte der
Fall in einer lesenden Umgebung "der Haltegrund ist weg, also schreibe den Eintrag" und wurde dafuer
rot. Diese Forderung ist weg. Sie war in CI nicht erfuellbar, weil die Zahlenaussage eines Eintrags
auf der gepinnten Engine der Pruefstufe ruhen muss und nicht auf der ungepinnten des Runners. An
ihre Stelle treten die volle Klassenzusicherung des starken Zweiges (`found` als Gleichheit, nicht
als Teilmenge) und die neue Rezeptregel, die den Ort des faelligen Eintrags festhaelt. Keine
Zusicherung wurde entfernt, keine von Gleichheit auf Teilmenge gelockert, und **kein Test hat einen
`container`-Marker bekommen** (im Diff nachgesehen).

## Umfang

`git diff --stat 7c19fa5 HEAD` nennt genau drei Quelldateien plus FINDINGS.md, 276 Einfuegungen und
27 Loeschungen. Nachgesehen und unberuehrt: `ci/zoo/manifest.stage_b.json`, `ci/zoo/files/`,
`ci/zoo/classes.json`, `ci/zoo/build_windows.ps1`, `.github/workflows/`. Die sha256 der eingefrorenen
Dateien bleiben die gepinnten, `docx_cropped_image.docx` steht unveraendert in `HELD_BACK_PINS` und
nicht im Fragment. Die Stufe-A-Datei zu Z07 wurde nicht gebaut, der uebrige Umfang von Plan 04-18
nicht angefasst, der Doppelerzeuger-Befund zu Z03 nicht beruehrt.

Umlaut-Durchsicht: `.planning/`-Prosa mit echten Umlauten, `ci/zoo/recipes/stage_b.md` in der dort
gueltigen ASCII-Umschrift, `backend/tests/` auf Englisch. Kein Gedankenstrich, kein
Halbgeviertstrich, kein Emoji in den geaenderten Zeilen (geprueft).

## Decisions Made

Siehe `key-decisions` im Kopf und FINDINGS.md Abschnitt 2 mit den drei Belegen, die Weg (b)
entscheiden.

## Deviations from Plan

### 1. [Rule 3 - Blockierend] Commits liegen auf `main`, weil der Ausfuehrer sonst abgebrochen haette

- **Gefunden bei:** Aufgabe 1, vor dem ersten Commit
- **Befund:** Der Ausfuehrer von GSD 1.25.0 bricht vor jedem Commit ab, wenn `HEAD` auf dem
  Standardzweig steht, solange nicht `git.allow_default_branch_commits: true` in
  `.planning/config.json` steht. Dieses Projekt arbeitet mit `branching_strategy: "none"`, der
  Planauftrag dieses Quicks liegt selbst als `7c19fa5` auf `main`, und die beiden vorangegangenen
  Quicks (261219-4j6, 261219-7j5) haben ihre Commits ebenfalls dort abgelegt.
- **Behandlung:** Die fuenf Commits liegen auf `main`. Die Fahne wurde **nicht** gesetzt, weil der
  Plan ausdruecklich verlangt, dass nur die vier benannten Dateien im Arbeitsbaum stehen;
  `.planning/config.json` waere eine fuenfte gewesen. Nichts wurde zurueckgedreht, kein Ref
  umgeschrieben, nichts gepusht.
- **Offen fuer den Owner:** entweder die Fahne nachziehen oder kuenftige Quicks auf einem eigenen
  Zweig fahren. Die Frage stellt der Orchestrator.

### 2. [Abweichung mit Begruendung] `REQUIREMENTS.md` wurde NICHT abgehakt

- **Gefunden bei:** Abschluss, beim Tor `requirements ready-ids`
- **Befund:** Das Tor meldet alle drei Kennungen des Plans als `ready`
  (`{"ready": ["DOC-01", "DOC-03", "LEAK-04"], "blocked": []}`), weil es nur Geschwisterplaene
  desselben Verzeichnisses prueft und ein Quick keine hat. Abgehakt waere das aber falsch: `DOC-01`
  steht in der Nachweisliste als "Teilweise" (AR-03-06, Zuordnung erst Phase 7) und `LEAK-04` als
  "Pending", sein Release-Tor (Mutationstest, Pruefer-Recall 100 Prozent je Leckklasse) ist nicht
  gelaufen. Dieser Quick hat zwei Nachweise repariert, keine Anforderung erfuellt.
- **Behandlung:** Nichts abgehakt, `.planning/REQUIREMENTS.md` ist unveraendert. Das entspricht auch
  dem Vorgehen der beiden vorangegangenen Quicks, die die Datei ebenfalls nicht angefasst haben. Das
  Feld `requirements:` des Plans nennt, worauf der Quick EINZAHLT, nicht was er abschliesst.

### 3. [Abweichung mit Begruendung] Die Positivkontrolle laeuft auf geschmiedeten Werten

- **Gefunden bei:** Aufgabe 2
- **Befund:** Die echte Datei erreicht je Rechner genau einen der beiden Zweige, der andere waere nie
  gelaufen. Der Plan sieht das vor; hier steht es als Abweichung, weil ein Leser sonst glauben
  koennte, der starke Zweig sei lokal belegt.
- **Behandlung:** `test_the_held_back_rule_names_every_way_it_can_be_broken` feuert jede der sechs
  Beschwerden einzeln ueber geschmiedete `ProbeResult`-Werte, und zusaetzlich wurde das echte
  Ergebnis dieses Rechners gegen eine geschmiedete lesende Umgebung gehalten (drei Beschwerden).
  Der Beleg am echten Kanal faellt erst im CI.

---

**Total deviations:** 1 blockierender Befund behandelt, 2 Abweichungen mit Begruendung.
**Impact on plan:** Kein Umfangszuwachs. Die Ursache beider roten Faelle ist behoben, keine
Zusicherung gelockert, nichts installiert.

## Issues Encountered

- **`ruff` E501 an zwei Zeilen der Positivkontrolle** (135 und 137 Zeichen). Umgebrochen und erneut
  gefahren, beide Tore gruen.
- **Keine OCR-Engine auf dieser Maschine.** Nichts installiert, nichts vorgetaeuscht: die zweite
  Haelfte von Fall 2 steht als aufgeschobene CI-Messung da (FINDINGS.md Abschnitt 3).

## TDD-Belege

Beide Aufgaben trugen `tdd="true"`. Die RED-Belege liegen unter
`.gsd/tdd-evidence/261219-9aj/` (gitignoriert, verschwindet mit dem Arbeitsbaum), beide vom
Klassifizierer mit `RED_EVIDENCE_OK` bestaetigt:

- **Aufgabe 1, RED:** Ziel
  `tests.test_index_office_paths#test_the_parser_caps_the_nesting_before_the_recursion_can`, 1 Fall
  gesammelt, 1 rot, Exit 1. `NameError: name '_measured_ceiling' is not defined` IM TESTKOERPER
  (Zeile 826), nicht beim Import und nicht in einer Fixture. Semantische Pruefung: der benannte Fall
  lief und fiel an dem Helfer, den die Aufgabe bauen muss; nichts Fremdes fiel, nichts wurde
  uebersprungen.
- **Aufgabe 1, GREEN:** 29 Faelle der Datei gruen.
- **Aufgabe 2, RED:** Ziel
  `tests.test_zoo_stage_b#test_the_held_back_rule_names_every_way_it_can_be_broken`, 52 Faelle
  gesammelt, 3 rot, 49 gruen, Exit 1. `NameError: name 'held_back_problems' is not defined` im
  Testkoerper (Zeile 334). Semantische Pruefung: die beiden weiteren roten Faelle sind namentlich
  dieselbe geplante Aenderung (`engine_state`/`held_back_problems` im Eintragstest,
  `recipe_problems` in der Rezeptregel); die uebrigen 49 Faelle des Moduls blieben gruen, es ist
  also nichts Fremdes zerbrochen.
- **Aufgabe 2, GREEN:** 52 Faelle der Datei gruen.
- **REFACTOR:** in beiden Zyklen nichts, also kein Commit.

## Known Stubs

Keine. Es wurde kein Platzhalter, kein leerer Rueckgabewert und kein uebersprungener Test
hinterlassen.

## Next Phase Readiness

- **Offen und entscheidend:** der naechste Lauf von `Python gates` auf `main` nach der
  Owner-Freigabe zum Push ist der Beleg fuer die zweite Haelfte von Fall 2 und fuer Fall 1 auf
  `ubuntu-24.04`. Die genau zu lesenden Zeilen stehen in FINDINGS.md Abschnitt 3.
- **Nicht gepusht.** Dieser Plan endet vor dem Push, so wie er es verlangt. Die Push-Frage stellt der
  Orchestrator dem Owner.
- **Plan 04-18** bekommt den Fragmenteintrag zu Z07 und die Stufe-A-Datei; der Ort ist jetzt von
  einem Test gehalten.

## Self-Check: PASSED

Alle vier Artefakte liegen auf der Platte (`backend/tests/test_index_office_paths.py`,
`backend/tests/test_zoo_stage_b.py`, `ci/zoo/recipes/stage_b.md`, `FINDINGS.md`), alle fuenf Commits
sind Vorfahren von `HEAD` (`2f2cc50`, `4b79ffa`, `9bf5cb1`, `9064070`, `08bfab3`), und jedes vom Plan
geforderte Muster steht in seiner Datei: `def _measured_ceiling`, `def _takes`,
`def held_back_problems`, `proof().OCR_LANGUAGES`, `--list-langs`, `recipe_problems` und `04-18`.

---
*Quick: 261219-9aj*
*Completed: 2026-12-19*
