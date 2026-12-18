---
phase: quick-261218-q8v
plan: 01
subsystem: index/office
tags: [performance, dos, anchors, tdd, measurement]
requires: [index/office.py, index/model.py, intake/xmlcheck.py, ci/make_index_fixtures.py, ci/zoo/files]
provides: ["_Walker._steps", "backend/tests/test_index_office_paths.py", "backend/tests/probes/office_walk_bench.py", "backend/tests/probes/anchor_parity.py"]
affects: [index/store.py, index/office_display.py]
requirements: [DOC-01, DOC-03]
key-files:
  created:
    - backend/tests/test_index_office_paths.py
    - backend/tests/probes/office_walk_bench.py
    - backend/tests/probes/anchor_parity.py
  modified:
    - backend/src/pii_redaction_backend/index/office.py
    - backend/tests/test_index_office_display.py
    - .planning/phases/03-positionsindex-und-dokumentmodell/deferred-items.md
commits:
  - 71e65a5 test(261218-q8v) getpath-Regeln und Haertefaelle
  - dba547a test(261218-q8v) Ankerorakel und aufgeteilter Zeittest (RED)
  - 6843c06 fix(261218-q8v) Pfad beim Hinabsteigen mitfuehren (GREEN)
  - f763bc7 docs(261218-q8v) Gegenprobe, Messung, Nachtrag
pushed: false
completed: 2026-12-18
---

# Quick 261218-q8v: Pfad beim Hinabsteigen mitfuehren Summary

Der Elementpfad wird in `_Walker.walk` mitgefuehrt statt je Element und je Nachlauf neu von lxml
geholt; die Lesezeit bei 20000 Stilen faellt von 5,34 s auf 0,30 s Prozessorzeit, und alle 20 959
Anker ueber 58 Dateien sind Zeichen fuer Zeichen dieselben geblieben.

## Was gebaut wurde

- `_Walker.walk(self, element, draft, split, path)` bekommt den Pfad von oben. `_steps(children,
  path)` baut je Elternknoten in EINEM Durchgang die Pfade aller Kinder nach den gemessenen
  lxml-Regeln; der Elternteil benutzt genau diesen Kindpfad auch fuer den `tail`-Anker, der zweite
  getpath-Aufruf je Nachlauf entfaellt vollstaendig. `_units` holt `getpath` nur noch EINMAL JE TEIL
  fuer die Wurzel, damit deren Form lxmls eigene bleibt (`/*` im Standard-Namensraum eingeschlossen).
- Der Rueckfall `self.tree.getpath(child)` bleibt fuer unbekannte Knotenarten und ist die einzige
  getpath-Stelle in der Walk-Schleife; ein Quellgate zaehlt sie, Kommentarzeilen ausgenommen.
- `backend/tests/test_index_office_paths.py` (677 Zeilen): Teil 1 haelt jede Zeile der
  getpath-Tabelle als Literal, Teil 2 prueft vier Eigenschaften je Anker ueber 46 Fixtures, 9
  eingefrorene Zoo-DOCX und drei Haertefaelle.
- `tests/probes/office_walk_bench.py` misst vier Groessen in zwei Kettenvarianten,
  `tests/probes/anchor_parity.py` vergleicht die Ankerstroeme der alten und der neuen Fassung.

## Das Tor: die Ankergleichheit

Vier Eigenschaften je Anker, nicht nur eine:

| Eigenschaft | Was sie faengt | Woher sie kommt |
|---|---|---|
| Form | nicht kanonische Form UND ein Pfad, der auf ein anderes Element zeigt | `getpath(element)` mit dem Element aus `element_table`, nicht aus dem Pfad |
| Zugehoerigkeit | ein Pfad, der zwar aufloest, aber nicht auf dieses Element | XPath mit der Praefixkarte aus `path_namespaces` |
| Inhalt | ein Offset, der auf ein anderes Zeichen zeigt | `element.text` / `.tail` / `.get(clark)` direkt am Knoten |
| Tail-Laufeigenschaft | der um einen Geschwister verschobene Tail-Pfad, auch bei GLEICHEN Nachlauftexten | je Teil: Pfade der Tail-Gruppen gleich der Menge aller nichtleeren `.tail`, Offsets 0..n-1 lueckenlos, zusammengesetzt genau `.tail`, Reihenfolge der schliessenden Marken |

Die Elementtabelle traegt beim `tail` ausdruecklich WENIGER (walk legt den Nachlauf unter dem Index
des ELTERNTEILS ab), deshalb traegt dort erst die Laufeigenschaft die Trennung. Positivkontrollen im
Testmodul: ein verschobener Tail-Pfad und ein auf ein anderes Element gesetzter Text-Pfad muessen
das Orakel ausloesen (beide tun es).

Gemessene Zahlen des Orakels (18.12.2026):

| Eingabe | Anker | inhaltlich geprueft | synthetisch (uebersprungen) | Tail-Anker |
|---|---|---|---|---|
| 46 Fixtures | 7199 | 7046 | 153 | 95 |
| 9 Zoo-DOCX | 2969 | 2675 | 294 | 0 |
| hard_siblings | 5580 | 4358 | 1222 | 2721 |
| hard_deep | 2386 | 1883 | 503 | 1140 |
| hard_default_ns | 2825 | 2221 | 604 | 1292 |

Jede Zahl steht als untere Schranke im Test, damit ein stilles Wegfallen der Inhaltspruefung nicht
gruen aussieht.

## Gegenprobe alt gegen neu

`uv run python tests/probes/anchor_parity.py`:

```
control ok: a tail anchor moved by one sibling is seen in hard_siblings.docx
files=58 units=123 anchors=20959 differences=0
```

Rueckgabewert 0. Verglichen wird je Zeichen `(Einheitennummer, part, Zeichenindex, Zeichen,
elements, anchor.part, anchor.path, anchor.slot, anchor.offset)`, nicht eine Pruefsumme. Die
Vorfassung kommt ueber `git show dba547a:` und `spec_from_file_location` neben das neue Modul.

## Messung vorher und nachher

Prozessorzeit, ruhige Maschine, je zweimal gefahren (die zweiten Laeufe wichen um hoechstens 0,07 s
ab); die Wanduhr lag durchweg 0,00 bis 0,03 s darueber.

| Stile | praefixiert alt | praefixiert neu | Faktor | Standard-NS alt | Standard-NS neu | Faktor |
|---|---|---|---|---|---|---|
| 2500 | 0,05 s | 0,03 s | 1,7 | 0,06 s | 0,03 s | 2,0 |
| 5000 | 0,17 s | 0,06 s | 2,8 | 0,28 s | 0,06 s | 4,7 |
| 10000 | 1,09 s | 0,13 s | 8,4 | 1,35 s | 0,14 s | 9,6 |
| 20000 | 5,34 s | 0,30 s | 17,8 | 5,70 s | 0,28 s | 20,4 |

Faktor je Verdoppelung: alt 3,7 bis 6,4, neu 2,0 bis 2,4. Die Erwartung des Plans (rund 2) ist damit
belegt, fuer BEIDE Varianten. Die `*`-Kette ist nach der Umstellung sogar minimal schneller als die
praefixierte: der befuerchtete Rest von T-q8v-03 tritt nicht ein, es bleibt kein hoeherer Faktor
uebrig, der als AR zu nennen waere.

## Zeitgrenzen

| Test | misst | Grenze | Herkunft |
|---|---|---|---|
| `test_a_very_deep_chain_resolves_fast` | nur `resolve_visibility` | 5,0 s Prozessorzeit | gemessen 0,156 bis 0,172 s; Fuenffaches waere 0,9 s, es entscheidet der Mindestwert 5,0 s |
| `test_a_very_deep_chain_is_read_in_bounded_time` | nur `office_units` | 3,0 s Prozessorzeit | gemessen 0,250 bis 0,281 s; Zehnfaches 2,81 s, aufgerundet 3,0 s |

Die Kette wird modulweit EINMAL gebaut und EINMAL gelesen; der Bau liegt ausserhalb beider Fenster,
jedes Fenster umfasst genau einen Aufruf. Beide Grenzen laufen auf `time.process_time()`, die Wanduhr
wird mitgeschrieben und nur in der Meldung genannt; der Grund steht als Kommentar im Test.

## RED-Zustand (Beleg)

Auf dem Code von dba547a, nach dem Testcommit:

```
FAILED tests/test_index_office_display.py::test_a_very_deep_chain_is_read_in_bounded_time
E  AssertionError: reading took 5.36 s of processor time (5.36 s wall clock)
1 failed, 43 passed in 6.54s
```

Zweiter roter Test im selben Zustand: `test_the_walk_asks_lxml_for_a_path_in_one_place_only`
(`2 getpath calls in the walk, at most 1`). Das ist das Quellgate und damit ebenfalls Teil des roten
Schritts; der Plan nennt es unter Task 2, gruen wird es erst mit Task 3. Alles andere war gruen
(`tests/test_index_office_paths.py` 26 von 27).

Nach 6843c06: beide gruen, `test_index_office_paths.py` 27 von 27,
`tests/test_index_office_display.py` 44 von 44.

## Die zwei offenen Regelzeilen (gemessen, nicht geraten)

1. Ein EINZELNER Kommentar bekommt `comment()` OHNE Index, genau wie ein einzelnes
   Verarbeitungsanweisungsziel. Zwei Kommentare bekommen `comment()[1]` und `comment()[2]`.
2. Kommentare und Verarbeitungsanweisungen verschieben die Nummer eines `*`-Schritts NICHT: ein
   einzelnes `*`-Kind hinter einem Kommentar und einer Verarbeitungsanweisung bekommt weiter
   `/w:root/*`.

Dazu die dritte, vom Plankopf falsch behauptete Zeile: der Index eines `*`-Schritts steht NICHT
immer. Er entfaellt, wenn das Element das einzige Element-Kind seines Elternknotens ist; die Wurzel
`/*` ist nur der bekannteste Fall davon und keine Ausnahme. Steht er, ist er die Position unter ALLEN
Element-Geschwistern, gleich welchen Namens. `_steps` setzt die gemessene Regel um, nicht die
behauptete.

## Abweichungen vom Plan

### [Rule 1 - Befund] Die Haertefall-Tiefe von 500 Ebenen ist durch den Produktparser unerreichbar
- **Gefunden bei:** Task 1, beim ersten Lauf (`office part refused (damaged)`)
- **Befund:** `make_parser()` mit `huge_tree=False` weist mehr als 256 geschachtelte Elemente ab.
  Gemessen mit Positivkontrolle: 256 geht durch, 257 nicht.
- **Folge:** Haertefall 2 laeuft mit 250 Ebenen; die Decke selbst ist als eigener Test mit
  Positivkontrolle festgehalten. T-q8v-05 (Rekursionsgrenze) ist damit nicht nur angenommen,
  sondern vom Parser gedeckelt, und `walk` kann nie tiefer als 257 Rahmen rekursieren.
- **Dateien:** backend/tests/test_index_office_paths.py
- **Commit:** 71e65a5

### [Rule 1 - Befund] Die 17,94 s des Ausgangsbefunds waren Wanduhr unter Last
- **Gefunden bei:** Task 2, beim Setzen der Grenze
- **Befund:** Auf ruhiger Maschine braucht dieselbe Lesung bei 20000 Stilen 5,27 bis 5,36 s
  Prozessorzeit. 17,94 / 5,34 ist 3,36, also genau der Lastfaktor, den der Befund vom 18.12.2026
  selbst nennt. Der rote Schritt war deshalb knapper als der Plan erwartete (5,36 s gegen 5,0 s),
  aber in zwei Laeufen reproduzierbar rot.
- **Folge:** keine Planaenderung, nur die ehrliche Zahl im Test, in der SUMMARY und im Nachtrag.

### [Rule 2 - Haerte] Positivkontrolle in der Gegenprobe
- Der Plan verlangt die Gegenprobe, nicht ihre Kontrolle. Eine Gegenprobe, die nichts findet,
  beweist ohne Kontrolle nichts (Owner-Regel): die Sonde faehrt deshalb zuerst eine Fassung, in der
  EIN Tail-Anker einen Geschwister weiter zeigt, und endet mit 2, wenn der Vergleich das nicht sieht.
- **Dateien:** backend/tests/probes/anchor_parity.py
- **Commit:** f763bc7

## Befund des Tages: AR-q8v-01 (vorbestehend, nicht von diesem Quick verursacht)

Zwei Praefixe auf EINER URI machen den getpath-Pfad falsch aufloesbar. libxml2 zaehlt den Schritt je
PRAEFIX, XPath waehlt je NAMENSRAUM-URI. Minimalfall, gemessen:

```
<a:root xmlns:a="U" xmlns:a2="U"><a:x n="1"/><a2:x n="2"/><a:x n="3"/></a:root>
getpath(drittes Kind) == "/a:root/a:x[2]"
xpath("/a:root/a:x[2]")  -> genau EIN Treffer, aber n="2", nicht n="3"
```

Kanonische Form erfuellt, genau ein Treffer, und trotzdem das falsche Element: nur die Elementtabelle
haelt die beiden auseinander. Da `Anchor.path` ein Produktdatum ist (`store.py` interniert ihn in die
Pfadliste und gibt ihn beim Lesen unveraendert zurueck), wuerde in einem solchen Teil die Schwaerzung
am falschen Element schneiden. Die 46 Fixtures und die neun Zoo-DOCX tragen keinen solchen Alias
(gemessen: 0 Faelle), Haertefall 1 sieben. Fall des Angriffs, nicht des Alltags; durch den
Rueckgabewert 0 der Gegenprobe unveraendert gegenueber vorher, also kein Rueckschritt, aber auch
nicht behoben. Festgehalten in
`test_two_prefixes_on_one_uri_make_a_getpath_path_point_elsewhere`, damit er nicht verloren geht.

## Offene Luecken

- **Keine echten Korpusdateien mitgelaufen.** `ci/fetch_corpus.py` und `ci/convert_corpus.py` legen
  nichts im Repo ab, und lokal liegt kein Korpusordner (`ci/corpus/` enthaelt nur die Skripte).
  `anchor_parity.py` nimmt einen Ordner ueber `--corpus <dir>` entgegen und nennt das Fehlen als
  GAP-Zeile im Lauf. Die Gegenprobe deckt damit 58 Dateien, nicht die 7 echten DOCX des Korpus.
- **Die neun Zoo-DOCX tragen keinen einzigen Tail-Anker** (Word schreibt keinen Leerraum zwischen
  Marken). Die Laufeigenschaft ruht deshalb auf den 46 Fixtures (95 Tail-Anker) und den drei
  Haertefaellen (5153 Tail-Anker).
- **AR-q8v-01** oben, nicht behoben.
- **AR-03-12** (Binaertraeger nicht als Text indexieren) betrifft dieselbe Datei und bleibt
  ausdruecklich draussen, wie der Plan es vorgibt.

## Eingefrorenes unberuehrt

`ci/zoo/files/stage_b_neutral.pdf` traegt weiter sha256
`d512cd959986273b050914634f450d9d5706a6acadfd834fd2f5529ac5233389` bei 27 425 Byte (nachgerechnet
nach dem letzten Commit). `git diff --name-only d996cb3..HEAD` nennt nur vier Dateien unter
`backend/` plus den Nachtrag; unter `ci/` wurde nichts geschrieben.

## Vorbestehend rot, nicht von diesem Quick

Am Basis-Commit d996cb3 in einem eigenen `git worktree` nachgestellt: dieselben sechs Tests sind
dort rot, also alle vorbestehend.

- `tests/test_container_zoo_build.py` (5 Tests: `..._has_a_recipe`, `..._the_table_added_to_this_plan`,
  `..._the_one_the_builder_writes`, `..._without_a_hash`, `..._every_class_of_this_plan`) -- Stufe A,
  Plan 04-10.
- `tests/test_ci_corpus.py::test_every_checked_in_document_of_the_zoo_stands_in_its_manifest` --
  `docx_cropped_image.docx` und `stage_b_neutral.docx` liegen ohne Manifesteintrag im Zoo (Plan
  04-11). Ein Test mehr als die Auflage erwartete, deshalb hier eigens genannt.

Gesamtlauf nach der Aenderung: **3697 passed, 285 skipped, 6 failed** (die sechs oben).

## Gates

| Gate | Ergebnis |
|---|---|
| `uv run pytest -q` (ganzes Backend) | 3697 passed, 285 skipped, 6 failed (alle sechs vorbestehend) |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check .` | 215 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | ohne Befund |
| `tests/probes/anchor_parity.py` | Rueckgabewert 0, 0 Abweichungen |
| `tests/probes/office_walk_bench.py 2500 5000 10000 20000` | Rueckgabewert 0, beide Varianten gemessen |

## Entscheidungen

- **Kein eingefrorener Ankerstrom in der Suite.** Ein Golden File bewacht nur die Gleichheit zu einem
  Schnappschuss; jede spaetere, legitime Aenderung an `make_index_fixtures.py` macht ihn rot, er wird
  neu erzeugt und bewacht ab dann nichts mehr. Die vier Eigenschaften je Anker bewachen die
  Eigenschaft selbst und bleiben nach diesem Quick gueltig. Die Begruendung steht im Modulkopf.
- **Die `*`-Regel wird in `_steps` umgesetzt, nicht in den Rueckfall geschickt** (T-q8v-03), sonst
  bliebe der quadratische Weg ueber einen Teil mit Standard-Namensraum erreichbar.
- **Der Schrittschluessel ist Praefix plus Lokalname, nicht der Clark-Name**, weil libxml2 so zaehlt
  (gemessen). Der umgekehrte Fall, ein Praefix auf zwei URIs, wird von `path_namespaces` mit
  ValueError abgewiesen, bevor `walk` laeuft.

## Nicht gepusht

Fuenf Commits liegen lokal auf `main`: 71e65a5, dba547a, 6843c06, f763bc7 und 59a62ec (Plan und
diese SUMMARY). `git push` wurde nicht ausgefuehrt.

## Self-Check: PASSED
