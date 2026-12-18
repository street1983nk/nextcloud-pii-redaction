---
phase: quick-261218-smu
plan: 01
subsystem: ci/zoo
tags: [tests, gate, corpus, pins, positive-control]
requires: [backend/tests/test_zoo_stage_b.py, ci/zoo/manifest.stage_b.json, ci/zoo/files]
provides: ["pins_from_source", "excused_zoo_files", "unexplained", "backend/tests/test_ci_corpus.py"]
affects: [ci/zoo/recipes/stage_b.md]
requirements: [QUICK-261218-SMU]
key-files:
  created: []
  modified:
    - backend/tests/test_ci_corpus.py
    - backend/tests/test_zoo_stage_b.py
    - ci/zoo/recipes/stage_b.md
commits:
  - dc3570a fix(261218-smu) das Korpustor liest seine Ausnahmen aus den Pins
  - 218a3d5 fix(261218-smu) die Groessengrenze gilt fuer jede Ausnahme des Korpustors
  - 3f186ad docs(261218-smu) das Rezept nennt das Korpustor und zwei falsche Zitate
  - 6299dbd docs(261218-smu) die SUMMARY des Quick mit allen gemessenen Belegen
pushed: false
completed: 2026-12-18
---

# Quick 261218-smu: Zwei belegte Zoo-Ausnahmen im Korpustest Summary

Das Korpustor liest seine drei Ausnahmen jetzt mit `ast` aus den Pins von
`backend/tests/test_zoo_stage_b.py`, statt einen Namen von Hand zu tragen; das ganze Tor steckt in
EINER Funktion, die der echte Fall und vier Positivkontrollen gemeinsam nehmen, und vier
eingebaute Fehler (aufgeweitete Manifestmenge, abgeschaltete Pinform, Basisnamen-Vergleich,
gesenkte Groessengrenze) faerben sie gemessen rot.

## Was gebaut wurde

- `pins_from_source(source, where)` parst den Modultext des Pinmoduls und holt `NEUTRAL`,
  `NEUTRAL_PINS` und `HELD_BACK_PINS` per `ast.literal_eval`. Verlangt wird **genau eine**
  Zuweisung auf Modulebene je Name; `literal_eval` ist gefangen, also faellt auch ein
  `dict(...)`-Aufruf oder eine Comprehension mit einer Meldung aus, die Modul und Name nennt,
  statt mit einem rohen Traceback. `pinned_zoo_files()` ist der duenne Aufrufer fuer die echte
  Datei. Kein Import des Pinmoduls, also keine Produktimportkette ueber diese Datei.
- `excused_zoo_files(pins)` gibt die entschuldigten **vollen Pfade** zurueck und dazu jeden Pin,
  der nichts entschuldigt. Entschuldigt wird nur bei sha256 aus 64 Hex-Kleinbuchstaben
  (`^[0-9a-f]{64}$`) und einer Byte-Zahl groesser null (`bool` ausgeschlossen).
- `unexplained(checked_in, pins)` ist das ganze Tor in einer Funktion: es liest die Manifeste
  selbst, bildet die Ausnahmen aus den ihm **uebergebenen** Pin-Dicts und vergleicht auf dem
  vollen Repositoriumspfad. Damit messen die Kontrollen das Tor und nicht einen Einzeiler.
- `test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` prueft zusaetzlich:
  kein gefaelschter Pin (`forged == []`), `set(NEUTRAL.values()) == set(NEUTRAL_PINS)` (eine
  neutrale Ausnahme ist immer einer der beiden Namen, die die Gegenkontrolle wirklich probt), und
  kein totes Recht (jede Ausnahme liegt wirklich unter `ci/zoo/files/`).
- Drei neue Tests: `test_an_unexplained_file_of_the_zoo_still_fails_this_gate` (erfundene Datei
  und ein excusierter Basisname im Unterordner), `test_a_forged_pin_of_the_zoo_excuses_nothing`
  (zehn Faelschungen, jede einzeln geprueft) und
  `test_a_pin_module_this_gate_cannot_read_fails_loudly_and_excuses_nothing` (fehlender Name,
  doppelte Zuweisung, `dict(...)`, Comprehension, Liste statt dict).
- `test_every_frozen_file_stays_under_the_size_budget` nimmt jetzt **jede** Ausnahme des Tors mit,
  also auch `HELD_BACK_PINS`. Vorher war eine zurueckgehaltene Datei von der 200-kB-Grenze
  befreit, solange ihr Pin mitwuchs.
- `ci/zoo/recipes/stage_b.md`: der Abschnitt "Gegenkontrolle derselben Bauart" nennt das Korpustor,
  die Pinform, was das Tor nicht mehr faengt und was es stattdessen faengt, samt Beleg fuer den
  gemeinsamen CI-Auftrag. Z07 bekommt denselben Satz fuer seinen Pin und zwei Zitatkorrekturen.

## Die Entscheidung des Testkommentars

Gewaehlt wurde (c) aus dem Plan: die Zeile `named.add("stage_b_neutral.pdf")` ist ersatzlos weg,
entschuldigt ist nur noch, was gepinnt ist. `ci/zoo/classes.json`, `ci/zoo/check_manifest.py` und
`ci/zoo/manifest.stage_b.json` sind unberuehrt, die Klassentabelle bleibt geschlossen, der
`--strict`-Satz bleibt bei 29. Z07 bleibt aus dem Klassenbeweis heraus, keine Zusicherung wurde
gelockert.

## Die Belege, alle gemessen

### 1. RED auf HEAD 142d60a, vor der Aenderung

```
>       assert [name for name in checked_in if Path(name).name not in named] == []
E       AssertionError: assert ['ci/zoo/file...neutral.docx'] == []
E         Left contains 2 more items, first extra item: 'ci/zoo/files/docx_cropped_image.docx'
tests\test_ci_corpus.py:127: AssertionError
FAILED tests/test_ci_corpus.py::test_every_checked_in_document_of_the_zoo_stands_in_its_manifest
1 failed, 1 passed, 41 deselected in 0.67s
```

### 2. GREEN nach der Aenderung

```
$ .venv/Scripts/python -m pytest tests/test_ci_corpus.py -k "zoo or corpus_file or unexplained or forged or pin_module" -q
.....                                                                    [100%]
5 passed, 41 deselected in 0.66s
```

`grep -n "stage_b_neutral\|docx_cropped_image" backend/tests/test_ci_corpus.py` findet keine Zeile
(Rueckgabewert 1).

### 3. Gemessene Positivkontrolle am echten Baum

Ohne Eingriff in den echten Index: `GIT_INDEX_FILE` zeigt auf eine **Kopie** von `.git/index`, dort
wird die leere Sonde mit `git add -N` bekannt gemacht, und pytest laeuft gegen diese Kopie. Der
echte Index bleibt unberuehrt (`git status --porcelain` zeigt waehrenddessen nur `?? ` fuer die
Sonde, nichts Gestagetes), und ein Abbruch liesse nur eine Temporaerdatei zurueck. `git clean`,
`git stash` und ein pfadloses `git reset` kamen nicht vor.

Rot mit der Sonde:

```
$ GIT_INDEX_FILE=<kopie> git ls-files ci/zoo/files/
... ci/zoo/files/stage_b_neutral.pdf
ci/zoo/files/unexplained_probe.docx

$ GIT_INDEX_FILE=<kopie> pytest tests/test_ci_corpus.py::test_every_checked_in_document_of_the_zoo_stands_in_its_manifest -q
>       assert unexplained(checked_in, pins) == []
E       AssertionError: assert ['ci/zoo/file...d_probe.docx'] == []
E         Left contains one more item: 'ci/zoo/files/unexplained_probe.docx'
tests\test_ci_corpus.py:239: AssertionError
1 failed in 0.62s
```

Im selben Lauf wurden auch die beiden neuen Kontrollen rot (`test_an_unexplained_file...`,
`test_a_forged_pin...`), weil die Sonde in jeder echten Liste steckt: `3 failed, 43 deselected`.

Gruen ohne die Sonde, Baum danach sauber:

```
$ git status --porcelain
(leer)
$ git ls-files ci/zoo/files/ | wc -l
12
$ pytest tests/test_ci_corpus.py -k "zoo or unexplained or forged or pin_module" -q
....                                                                     [100%]
4 passed, 42 deselected in 0.55s
```

### 4. Vier eingebaute Fehler, jeder gemessen rot (danach `git checkout -- <pfad>`, pfadbegrenzt)

| Fehler | Eingriff | Was rot wurde |
|---|---|---|
| Manifestmenge aufgeweitet | `allowed = named \| excused \| set(checked_in)` | `test_an_unexplained_file...`: `assert [] == ['ci/zoo/files/unexplained_probe.docx']` |
| Pinform abgeschaltet | `frozen = True or (...)` | `test_a_forged_pin...`: `assert [] == ['HELD_BACK_PINS[docx_cropped_image.docx]']` bei `('', 0)` |
| Basisname statt vollem Pfad | `Path(name).name not in {Path(one).name for one in allowed}` | `test_an_unexplained_file...`: `assert [] == ['ci/zoo/files/sub/stage_b_neutral.docx']` |
| Groessengrenze auf 20 kB | `MAX_FILE_BYTES = 20 * 1024` | `test_every_frozen_file_stays_under_the_size_budget`: `first extra item: 'docx_cropped_image.docx'` (Beleg, dass die zurueckgehaltene Datei wirklich in der Summe steckt) |

### 5. Kein Byte am Zoo geaendert

```
$ sha256sum ci/zoo/files/stage_b_neutral.pdf
d512cd959986273b050914634f450d9d5706a6acadfd834fd2f5529ac5233389 *ci/zoo/files/stage_b_neutral.pdf
$ wc -c ci/zoo/files/stage_b_neutral.pdf
27425
```

`stage_b_neutral.docx` 2c8e781e...96af / 13488, `docx_cropped_image.docx` d6f4fff5...e39df / 24920:
alle drei genau wie gepinnt. `git diff --stat 142d60a HEAD` nennt nur
`backend/tests/test_ci_corpus.py`, `backend/tests/test_zoo_stage_b.py` und
`ci/zoo/recipes/stage_b.md`; kein Pinwert, kein Manifesteintrag, `classes.json` und
`check_manifest.py` unveraendert.

### 6. Die Tore

```
$ uv run --frozen ruff check .            -> All checks passed!
$ uv run --frozen ruff format --check .   -> 216 files already formatted
$ PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright -> 0 errors, 0 warnings
$ uv run --frozen vulture                 -> (keine Ausgabe)
$ pytest tests/test_ci_corpus.py tests/test_zoo_stage_b.py tests/test_zoo_class_proof.py -q
  140 passed, 48 skipped in 5.83s
$ pytest -q -rs -m "not container"
  5 failed, 3701 passed, 116 skipped, 169 deselected in 165 s
```

Pyright muss ueber `uv run` laufen: direkt aus `.venv/Scripts/python -m pyright` meldet es 246
Importfehler, weil es dort das Venv nicht findet. Keine Allowlist fuer vulture noetig, die drei
Hilfsfunktionen werden aus beiden Tests wirklich benutzt.

## Die fuenf roten Faelle, vorbestehend

Unveraendert rot und ausserhalb dieses Quicks, alle in `backend/tests/test_container_zoo_build.py`
(Stufe A, Plan 04-10, `manifest.stage_a.json` und `recipes/stage_a.md`, beide hier nicht angefasst):

- `test_every_class_the_table_gives_to_this_plan_has_a_recipe`
- `test_the_preflight_names_a_class_the_table_added_to_this_plan`
- `test_the_committed_fragment_is_the_one_the_builder_writes`
- `test_the_fragment_carries_every_entry_of_this_plan_without_a_hash`
- `test_the_recipe_describes_every_class_of_this_plan`

Vorher sechs rote Faelle (diese fuenf plus das Korpustor), jetzt fuenf. Dieser Quick hat keinen
neuen roten Fall erzeugt.

## Die Befunde des Pruefers, einzeln abgearbeitet

1. **Ganzes Tor in einer Funktion.** `unexplained(checked_in, pins)` liest die Manifeste, bildet
   `named | excused` aus den uebergebenen Pins und gibt das Unerklaerte zurueck. Echter Fall und
   Kontrollen nehmen dieselbe Funktion; die Kontrolle laeuft mit erfundener Datei **und** mit
   gefaelschten Pins (leerer Hash, Groesse 0, nicht hex). Die Pinform hat ihren eigenen Test mit
   zehn falschen Pins.
2. **`literal_eval` gefangen, genau eine Zuweisung je Name.** Beides umgesetzt und mit forgierten
   Modultexten getestet; die Meldung nennt Modul und Name.
3. **Voller Pfad statt Basisname.** `unexplained` vergleicht Repositoriumspfade; die Kontrolle
   fuehrt `ci/zoo/files/sub/<excusierter Name>` als eigene, unerklaerte Datei.
4. **Groessenbudget fuer die Ausnahmen.** `HELD_BACK_PINS` ist in
   `test_every_frozen_file_stays_under_the_size_budget` aufgenommen, mit Messung (Tabelle oben).
5. **Messung ohne Rueckstand.** Index-Kopie ueber `GIT_INDEX_FILE`, kein pfadloses `git reset`,
   kein `git clean`, kein `git stash`.
6. **Zwei Zitatkorrekturen.** Die Zusicherung steht in `test_zoo_stage_b.py` auf Zeile 223 (nach
   diesem Umbau; vor dem Umbau 218, zitiert war 209). Ein Eintrag fuer Z07 faerbt **drei** Faelle
   rot, weil `test_every_held_back_file_still_has_the_reason_that_holds_it_back` mit
   `assert key not in entries()` (Zeile 303) schliesst. Der dritte Fall ist aus der Zeile gelesen
   und ausdruecklich **nicht** gemessen: eine Messung haette einen Probeeintrag ins Manifest
   gebraucht, und das Manifest durfte nicht angefasst werden. Beleg fuer den gemeinsamen
   CI-Auftrag: `.github/workflows/python.yml` hat genau einen Auftrag `gates`, dessen Schritt
   "Tests" `uv run pytest -q -rs -m "not container" --cov=...` im Verzeichnis `backend` aufruft
   (Zeile 111, `defaults.run.working-directory: backend`), also den ganzen Satz in einem Lauf.

## Was dieses Tor nicht mehr faengt

Eine neue Datei unter `ci/zoo/files/`, die derselbe Commit in `NEUTRAL_PINS` oder `HELD_BACK_PINS`
eintraegt. Das steht so im Kommentar des Tests, im Rezept und hier. Dagegen stehen die Pin-Tests
(sha256 und Byte-Zahl bei jedem Lauf), die Groessengrenze fuer jede Ausnahme, der nachgemessene
Grund der Zurueckhaltung und die geforderte Grenze im Rezept. Ein Leser muss dafuer zwei Dateien
lesen statt einer: das ist der offen benannte Preis von (c).

## Abweichungen vom Plan

### Rule 2 - fehlende Absicherung ergaenzt

**1. Das ganze Tor in einer Funktion statt des geplanten Einzeilers.** Der Plan sah
`unnamed_zoo_files(checked_in, named)` vor, einen Filter. Eine Kontrolle darauf haette den Filter
bewiesen und nicht das Tor. Statt dessen `unexplained(checked_in, pins)` mit Manifestlesen und
Ausnahmebildung darin. Commit dc3570a.

**2. Vergleich auf dem vollen Pfad statt auf `Path(name).name`.** Der geplante Basisnamen-Vergleich
haette `ci/zoo/files/sub/stage_b_neutral.docx` mit beliebigem Inhalt durchgelassen. Commit dc3570a.

**3. Eigener Test fuer die Pinform und fuer das unlesbare Pinmodul.** Der Plan verlangte das
Verhalten, nannte aber keinen Test dafuer. Commit dc3570a.

**4. `HELD_BACK_PINS` in die Groessengrenze.** Nicht im Plan, aber eine entschuldigte Datei ohne
Groessengrenze widerspricht dem Zweck des Tors. Commit 218a3d5.

**5. Zitatkorrekturen im Rezept.** Zeile 209 zu 223, zwei rote Faelle zu drei. Commit 3f186ad.

### Abweichung in der Messweise

Der Plan wollte die Sonde mit `git add --intent-to-add` im echten Index und danach `git reset`.
Ein pfadloses `git reset` haette alles andere mit entstaget, und ein Abbruch mittendrin haette
einen Indexeintrag hinterlassen, den eine Parallelsitzung sieht. Gemessen wurde deshalb gegen eine
Kopie des Index ueber `GIT_INDEX_FILE`.

## TDD-Nachweis

Kein eigener `test(...)`-Commit. Der rote Fall existierte bereits auf HEAD 142d60a
(`test_every_checked_in_document_of_the_zoo_stands_in_its_manifest`, Ausgabe oben unter Beleg 1),
ein RED-Commit haette ihn nur verdoppelt. Die drei neuen Tests sind Kontrollen, keine Treiber; ihre
Schaerfe ist nicht behauptet, sondern mit vier eingebauten Fehlern gemessen (Beleg 4).

## Known Stubs

Keine.

## Threat Flags

Keine neue sicherheitsrelevante Flaeche: geaendert wurden zwei Testdateien und ein Rezept, kein
Produktcode, keine Route, kein Dateizugriff.

## Commits

- `dc3570a` fix(261218-smu): das Korpustor liest seine Ausnahmen aus den Pins
- `218a3d5` fix(261218-smu): die Groessengrenze gilt fuer jede Ausnahme des Korpustors
- `3f186ad` docs(261218-smu): das Rezept nennt das Korpustor und zwei falsche Zitate
- `6299dbd` docs(261218-smu): die SUMMARY des Quick mit allen gemessenen Belegen
- `(dieser)` docs(261218-smu): die Commit-Liste der SUMMARY nachgezogen

Nichts gepusht.

## Self-Check: PASSED

- `backend/tests/test_ci_corpus.py` vorhanden, enthaelt `NEUTRAL_PINS`
- `ci/zoo/recipes/stage_b.md` vorhanden, enthaelt `Korpustor` (fuenf Vorkommen)
- Commits `dc3570a`, `218a3d5`, `3f186ad` in `git log` vorhanden
- `git status --porcelain` sauber, `ci/zoo/files/` haelt genau 12 Dateien
