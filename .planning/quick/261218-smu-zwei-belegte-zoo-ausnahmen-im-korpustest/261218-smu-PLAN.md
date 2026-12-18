---
phase: quick-261218-smu
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - backend/tests/test_ci_corpus.py
  - ci/zoo/recipes/stage_b.md
autonomous: true
requirements: [QUICK-261218-SMU]
must_haves:
  truths:
    - "test_every_checked_in_document_of_the_zoo_stands_in_its_manifest is green again on HEAD, without any hand written file name in test_ci_corpus.py"
    - "A new, unexplained file under ci/zoo/files makes that test fail, proved by a positive control inside the test and once more by a measured run with a real intent-to-add file"
    - "The three excused names come from the pins in backend/tests/test_zoo_stage_b.py and from nowhere else; no name is copied into test_ci_corpus.py"
    - "An excused name only counts as excused when its pin carries a lowercase 64 hex sha256 and a positive byte count, so an empty or absent pin excuses nothing"
    - "Every neutral exception is one of the two names the counter check of stage B actually probes (NEUTRAL), so a third neutral pin cannot slip in unused"
    - "The recipe states, in its ASCII transliteration, that the corpus gate reads the pins, and names what the change no longer catches"
  artifacts:
    - path: "backend/tests/test_ci_corpus.py"
      provides: "excused set derived from the pin module by ast, positive control, and the written loss of this change"
      contains: "NEUTRAL_PINS"
    - path: "ci/zoo/recipes/stage_b.md"
      provides: "the contract sentence for the pin derived exception"
      contains: "Korpustor"
  key_links:
    - from: "backend/tests/test_ci_corpus.py"
      to: "backend/tests/test_zoo_stage_b.py"
      via: "ast parse of the module source, no import, no copy"
      pattern: "ast\\.(parse|literal_eval)"
    - from: "backend/tests/test_ci_corpus.py"
      to: "ci/zoo/files"
      via: "git ls-files, basename against the derived excused set"
      pattern: "tracked_documents"
---

<objective>
Der Korpustest `test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` ist seit Plan
04-11 rot, weil drei eingefrorene Zoo-Dateien ohne Manifesteintrag im Baum liegen. Dieser Plan
schliesst die Luecke, die der Test in seinem eigenen Kommentar benennt, und zwar so, dass das Tor
fuer alles andere geschlossen bleibt.

Purpose: Das Tor existiert, damit kein Korpus unbemerkt ins Repository waechst. Eine dritte von Hand
geschriebene Ausnahme waere genau der Zug, vor dem der Kommentar des Tests warnt.
Output: Ein Korpustest, der seine Ausnahmen aus den Pins ableitet, mit Positivkontrolle und mit der
schriftlichen Angabe, welchen echten Fehler er dadurch nicht mehr faengt.
</objective>

<decision>
## Die Frage des Kommentars, entschieden

Der Kommentar stellt drei Wege zur Wahl. Gemessen am Baum stehen heute **drei** Dateien ohne
Manifesteintrag: `stage_b_neutral.pdf`, `stage_b_neutral.docx` und `docx_cropped_image.docx`.

**(a) Die Klassentabelle traegt die Gegenkontrolle der Stufe B.** Kosten: `ci/zoo/classes.json` ist
die geschlossene Tabelle; zwei neue Gegenstuecke heben die Zahl von 29 auf 31 und ziehen den
`--strict`-Satz von `check_manifest.py` und das Phasentor 04-21 mit. Dazu kaeme der Hash jeder
Gegenkontrolle ein zweites Mal ins Fragment, waehrend er im Testmodul gepinnt bleibt: zwei Quellen
fuer denselben Wert. Vor allem aber loest (a) `docx_cropped_image.docx` **nicht**: Z07 steht bereits
in der Tabelle und wird bewusst zurueckgehalten.

**(b) Das Manifest nimmt einen Eintrag ohne Klasse.** Kosten: `check_manifest.py` weist heute jeden
Schluessel ab, der nicht in der Tabelle steht ("the key X is not in the class table"), und genau
diese Geschlossenheit ist sein Wert. Ein Vertragsbegriff "Eintrag ohne Klasse" oeffnet das Fragment
fuer alles, was sich keiner Klasse stellen will. Auch (b) loest Z07 nicht: ein Eintrag faerbt dort
zwei Faelle rot (gemessen, Rezept unter Z07), und `assert sorted(result.missing) == []` zu lockern
ist verboten.

**(c) GEWAEHLT: Der Test leitet seine Ausnahmen aus den Pins ab.** Entschuldigt ist eine Datei nur,
wenn sie in `backend/tests/test_zoo_stage_b.py` gepinnt ist, also in `NEUTRAL_PINS` oder in
`HELD_BACK_PINS`. Das ist der einzige Weg, der alle drei Dateien traegt, ohne eine einzige Datei
unbewacht zu lassen, und der einzige, der keinen zweiten Ort fuer dieselbe Wahrheit schafft: die
Namen werden gelesen, nicht kopiert.

Kosten von (c), offen benannt:
- Der Korpustest haengt an der Form des Pin-Moduls (zwei Zuweisungen auf Modulebene). Benennt ein
  spaeterer Plan sie um, faellt der Test laut aus, nicht leise: ein leeres Ergebnis entschuldigt
  nichts und faerbt alle drei Dateien rot. Die Fehlerrichtung ist also die sichere.
- `check_manifest.py` bleibt unberuehrt. Die Tabelle bleibt geschlossen, das Fragment bleibt
  klassengebunden, der `--strict`-Satz bleibt bei 29.
- Das Rezept bleibt der Vertrag und bekommt einen Satz dazu: wer eine Datei einfriert, pinnt sie,
  sonst laesst der Korpustest sie nicht durch.

## Was dieser Test danach nicht mehr faengt, und was es stattdessen faengt

Nicht mehr gefangen: eine neue Datei unter `ci/zoo/files`, die jemand **im selben Commit** in
`NEUTRAL_PINS` oder `HELD_BACK_PINS` eintraegt. Der Korpustest allein beweist seine Enge danach
nicht mehr aus sich heraus; ein Leser muss zwei Dateien lesen.

Was es stattdessen faengt, jedes Stueck gemessen bei jedem Lauf:
- Die Pin-Tests `test_every_neutral_file_is_pinned_here_because_it_carries_no_manifest_entry` und
  `test_every_held_back_file_is_pinned_here_too` messen sha256 und Byte-Zahl. Eine entschuldigte
  Datei ist damit eingefroren; ein wachsender Korpus unter diesem Namen faellt sofort auf.
- `test_every_held_back_file_still_has_the_reason_that_holds_it_back` schlaegt `classes()[key]`
  nach: ein zurueckgehaltener Name muss ein Klassenschluessel der geschlossenen Tabelle sein, und
  sein Kanal muss hier noch verweigern. Eine beliebige Datei kann so nicht zurueckgehalten werden.
- `test_the_recipe_names_a_limit_for_every_class_the_fragment_does_not_carry` verlangt fuer jede
  Klasse dieses Plans ohne Eintrag eine gemessene Grenze im Rezept.
- Neu in diesem Plan: die Pin-Form wird geprueft (64 Hexzeichen, Groesse > 0), die neutralen
  Ausnahmen muessen genau die beiden Namen sein, die die Gegenkontrolle wirklich prueft, und eine
  Positivkontrolle im Test selbst zeigt, dass ein unerklaerter Name durchfaellt.
</decision>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@CLAUDE.md
@backend/tests/test_ci_corpus.py
@backend/tests/test_zoo_stage_b.py
@ci/zoo/recipes/stage_b.md

<interfaces>
Aus backend/tests/test_zoo_stage_b.py, Modulebene, die eine Quelle der Ausnahmen:

    NEUTRAL: dict[str, str]                        # Format ("pdf"/"docx") -> Dateiname
    NEUTRAL_PINS: dict[str, tuple[str, int]]       # Dateiname -> (sha256, bytes)
    HELD_BACK_PINS: dict[str, tuple[str, int]]     # Dateiname -> (sha256, bytes)

Heutiger Inhalt (nur zur Orientierung, NICHT in den Test kopieren):
NEUTRAL_PINS: stage_b_neutral.docx, stage_b_neutral.pdf; HELD_BACK_PINS: docx_cropped_image.docx.

Aus backend/tests/test_ci_corpus.py, schon vorhanden:

    ZOO_FILES = "ci/zoo/files/"
    def tracked_documents() -> list[str]            # git ls-files auf *.docx *.odt *.pdf *.zip
    REPO_ROOT                                        # aus tests.conftest

Das Modul darf `pii_redaction_backend` und `pikepdf` nicht importieren
(test_the_self_test_does_not_use_the_implementation prueft den Syntaxbaum). Deshalb wird das
Pin-Modul als Text gelesen und mit `ast` ausgewertet, nicht importiert: kein Produktimport ueber
die Importkette, keine Sammelwirkung von pytest.
</interfaces>
</context>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Die Ausnahmen aus den Pins ableiten, mit Positivkontrolle</name>
  <files>backend/tests/test_ci_corpus.py</files>
  <behavior>
    - Der abgeleitete Ausnahmesatz enthaelt genau die drei heute gepinnten Namen, keiner davon steht
      als Zeichenkette im Testmodul.
    - Ein erfundener Name in der Liste der eingecheckten Dateien wird von derselben Hilfsfunktion
      als unerklaert zurueckgegeben (Positivkontrolle), waehrend die echte Liste leer zurueckkommt
      (Gegenkontrolle), im Muster von test_the_assert_gate_of_the_zoo_passes_this_file.
    - Ein Pin mit leerem Hash oder Groesse 0 entschuldigt nichts.
    - Fehlt eine der beiden Pin-Zuweisungen im Pin-Modul, faellt der Test mit einer Meldung aus, die
      das Modul und den fehlenden Namen nennt, und entschuldigt nichts.
  </behavior>
  <action>
    In backend/tests/test_ci_corpus.py:

    1. Neue Hilfsfunktion `pinned_zoo_files()`: liest `backend/tests/test_zoo_stage_b.py` als Text
       (Pfad ueber `Path(__file__).with_name(...)`), parst ihn mit `ast.parse` und holt aus den
       Zuweisungen auf Modulebene (`ast.AnnAssign` und `ast.Assign`) die Werte der Namen
       `NEUTRAL`, `NEUTRAL_PINS` und `HELD_BACK_PINS` per `ast.literal_eval`. Fehlt einer der drei
       Namen oder ist der Wert kein dict, dann `pytest.fail` mit dem Modulnamen und dem fehlenden
       Namen. Rueckgabe: die drei dicts (etwa als benanntes Tupel oder als dict der dicts). Kein
       Import des Pin-Moduls, `ast` ist bereits importiert, `pytest` auch.

    2. Neue Hilfsfunktion `unnamed_zoo_files(checked_in: list[str], named: set[str]) -> list[str]`:
       gibt `sorted(name for name in checked_in if Path(name).name not in named)` zurueck. Diese
       eine Funktion ist der Pfad, den sowohl der echte Fall als auch die Positivkontrolle nehmen.

    3. `test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` umbauen:
       - Die Zeile `named.add("stage_b_neutral.pdf")` ersatzlos streichen.
       - Die Manifestnamen weiter wie bisher aus `manifest.*.json` sammeln.
       - Die Ausnahmen aus `pinned_zoo_files()` bilden: `set(NEUTRAL_PINS) | set(HELD_BACK_PINS)`,
         aber nur fuer Eintraege, deren Pin aus einem 64 Zeichen langen Kleinbuchstaben-Hex-Hash und
         einer Byte-Zahl > 0 besteht (Regex `^[0-9a-f]{64}$`, `re` ist bereits importiert). Ein
         Eintrag, der das nicht erfuellt, kommt nicht in den Satz, und der Test nennt ihn in der
         Zusicherung.
       - `assert set(NEUTRAL.values()) == set(NEUTRAL_PINS)`: eine neutrale Ausnahme ist immer einer
         der beiden Namen, die die Gegenkontrolle der Stufe B wirklich prueft.
       - Jede Ausnahme muss unter `ci/zoo/files/` wirklich eingecheckt sein: kein totes Recht.
       - Schlussbefund weiter ueber `assert unnamed_zoo_files(checked_in, named | excused) == []`,
         der bisherige `assert checked_in, ...` bleibt.

    4. Neuer Test `test_an_unexplained_file_of_the_zoo_still_fails_this_gate`: baut eine erfundene
       Liste mit einem echten eingecheckten Namen und dem Namen
       `ci/zoo/files/unexplained_probe.docx`, ruft `unnamed_zoo_files` mit dem abgeleiteten
       Ausnahmesatz und erwartet genau den erfundenen Namen zurueck; zusaetzlich die Gegenprobe,
       dass dieselbe Funktion fuer die echte Liste nichts zurueckgibt.

    5. Den langen Kommentar ueber dem Test ersetzen. Er nennt kuenftig: die Entscheidung (c) vom
       18.12.2026 mit einem Satz Begruendung, dass die Ausnahmen aus den Pins gelesen und nicht
       kopiert werden, welchen Fehler dieser Test dadurch nicht mehr faengt (eine neue Datei, die im
       selben Commit mit gepinnt wird) und welche Tests ihn stattdessen fangen (die beiden
       Pin-Tests, der nachgemessene Grund der Zurueckhaltung, die Grenze im Rezept). Englisch wie
       der Rest der Datei, ASCII, kein Gedankenstrich, kein Marker.

    Keine Datei unter ci/zoo/files anfassen, keinen Pinwert aendern, check_manifest.py und
    classes.json nicht aendern.
  </action>
  <verify>
    <automated>cd backend && .venv/Scripts/python -m pytest tests/test_ci_corpus.py -k "zoo or corpus_file or unexplained" -x -q</automated>
  </verify>
  <done>
    Die beiden Tore `test_no_corpus_file_is_checked_in` und
    `test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` sind gruen, der neue
    Positivkontrolltest ist gruen, und `grep -n "stage_b_neutral\|docx_cropped_image"
    backend/tests/test_ci_corpus.py` findet keine Zeile.
  </done>
</task>

<task type="auto">
  <name>Task 2: Gemessene Positivkontrolle am echten Baum, Rezeptsatz und Gates</name>
  <files>ci/zoo/recipes/stage_b.md, backend/tests/test_ci_corpus.py</files>
  <action>
    1. Positivkontrolle am echten Baum, nicht nur im Test: eine leere Datei
       `ci/zoo/files/unexplained_probe.docx` anlegen, mit `git add --intent-to-add` bekannt machen
       (dann listet `git ls-files` sie), `pytest tests/test_ci_corpus.py -k zoo` laufen lassen und
       belegen, dass `test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` genau an
       diesem Namen rot wird. Danach vollstaendig zuruecknehmen: `git rm --cached` beziehungsweise
       `git reset`, Datei loeschen, `git status --porcelain` muss danach wieder sauber sein
       (ausser den gewollten Aenderungen dieses Plans). Die beiden Ausgaben (rot mit Datei, gruen
       ohne) kommen in die SUMMARY.

    2. In `ci/zoo/recipes/stage_b.md` im Abschnitt "Gegenkontrolle derselben Bauart" und im
       Abschnitt Z07 je einen kurzen Satz ergaenzen (ASCII-Transliteration beibehalten, keine
       Umlaute, keine Gedankenstriche): das Korpustor von `backend/tests/test_ci_corpus.py` liest
       seine Ausnahmen seit dem 18.12.2026 aus den Pins von `backend/tests/test_zoo_stage_b.py`;
       eine eingefrorene Datei ohne Manifesteintrag kommt also nur mit Pin an diesem Tor vorbei, und
       wer den Pin streicht, faerbt das Tor rot. Dazu der Satz, was das Tor nicht mehr faengt (eine
       Datei, die im selben Commit mitgepinnt wird) und was es stattdessen faengt.

    3. Gates lokal gruen: `ruff check` Vollsatz und `ruff format --check`, `pyright` (basic,
       `PYRIGHT_PYTHON_FORCE_VERSION=latest`), `vulture`. Neue Hilfsfunktionen, die vulture als
       ungenutzt meldet, werden nicht per Allowlist stillgelegt, sondern so verdrahtet, dass sie
       wirklich aus beiden Tests heraus benutzt werden.

    4. Den ganzen Zoo-Satz nachfahren, damit der Umbau nichts anderes bewegt hat:
       `pytest tests/test_ci_corpus.py tests/test_zoo_stage_b.py tests/test_zoo_class_proof.py -q`.
       Die fuenf vorbestehenden roten Faelle in `tests/test_container_zoo_build.py` (Stufe A, Plan
       04-10) bleiben ausserhalb und werden in der SUMMARY als vorbestehend benannt, nicht angefasst.

    5. Lokal committen, nicht pushen, Autor street1983nk, kein "closes", Praefix
       `fix(261218-smu): ...` fuer die Testaenderung und `docs(261218-smu): ...` fuer Rezept, Plan
       und SUMMARY.
  </action>
  <verify>
    <automated>cd backend && .venv/Scripts/python -m pytest tests/test_ci_corpus.py tests/test_zoo_stage_b.py tests/test_zoo_class_proof.py -q</automated>
  </verify>
  <done>
    Der gemessene Beleg steht in der SUMMARY (rot mit der Sondendatei, gruen ohne), das Rezept nennt
    das Korpustor und seine Grenze, ruff, ruff format, pyright und vulture sind lokal gruen, der
    Baum ist bis auf die gewollten Aenderungen sauber, und die Commits liegen lokal.
  </done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| Repository to CI | Was im Baum liegt, laeuft in jedem oeffentlichen Lauf und steht in jedem Klon |
| Testtor zu Dateibestand | Der Korpustest ist die einzige Schranke, die verhindert, dass ein Korpus als Zoo-Datei ins Repository waechst |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-SMU-01 | Tampering | test_ci_corpus.py, abgeleiteter Ausnahmesatz | mitigate | Ausnahme nur bei Pin mit 64-Hex-sha256 und Groesse > 0; neutrale Ausnahmen muessen genau die von der Gegenkontrolle geprueften Namen sein; zurueckgehaltene Namen muessen Klassenschluessel mit verweigerndem Kanal sein (Test in test_zoo_stage_b.py) |
| T-SMU-02 | Information disclosure | Korpus- oder Echtdaten als Zoo-Datei | mitigate | Positivkontrolle im Test und gemessen am echten Baum: ein unerklaerter Name faerbt das Tor rot |
| T-SMU-03 | Repudiation | stille Aufweichung des Tors | mitigate | Der Grund jeder Ausnahme steht gemessen im Rezept und wird von test_every_held_back_file_still_has_the_reason_that_holds_it_back bei jedem Lauf nachgemessen; der Kommentar des Tests nennt, was er nicht mehr faengt |
| T-SMU-SC | Tampering | Paketinstallationen | accept | Dieser Plan installiert kein Paket |
</threat_model>

<verification>
- `test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` gruen, ohne gelockerte
  Zusicherung und ohne einen einzigen von Hand geschriebenen Dateinamen.
- Gemessener Gegenbeweis: mit einer zusaetzlichen, nicht gepinnten Datei unter `ci/zoo/files` ist
  derselbe Test rot und nennt genau diese Datei.
- Kein Byte unter `ci/zoo/files` geaendert, kein Pinwert geaendert, `classes.json` und
  `check_manifest.py` unveraendert (per `git diff --stat` belegen).
- ruff, ruff format, pyright, vulture lokal gruen.
</verification>

<success_criteria>
- Der Korpustest ist gruen und beweist seine Enge aus einer Positivkontrolle, nicht aus einem
  Argument.
- Die Ausnahmen haben genau eine Quelle: die Pins in backend/tests/test_zoo_stage_b.py.
- Der Plan und der Testkommentar nennen beim Namen, welchen Fehler dieses Tor nicht mehr faengt und
  welcher Test ihn stattdessen faengt.
- Commits liegen lokal, nichts ist gepusht.
</success_criteria>

<output>
Create `.planning/quick/261218-smu-zwei-belegte-zoo-ausnahmen-im-korpustest/261218-smu-SUMMARY.md` when done
</output>
