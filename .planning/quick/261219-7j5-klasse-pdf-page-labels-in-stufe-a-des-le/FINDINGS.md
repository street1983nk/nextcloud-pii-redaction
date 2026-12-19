# Befunde: Klasse Z03 `pdf_page_labels` in Stufe A des Leck-Zoos

Quick-Task 261219-7j5, ausgeführt am 19.12.2026 auf `main` (Ausgangsstand 3b6d4c9).
Anforderung LEAK-04. Die Klasse gehört laut Tabelle zu Plan 04-10.

Dieses Dokument trennt streng, was dieser Lauf gemessen hat, von dem, was er nicht messen
konnte. Die Lehre vom 18. und 19.12.2026 in diesem Repository ist, dass der Fehler im
Nachweis saß und nicht in der Umsetzungsidee; deshalb steht zu jedem neuen Tor auch, was es
nicht fängt.

## Messungen dieses Laufs

### 1. Der deklarierte Lesepfad des Strukturkanals war tot

`structure_texts()` setzte das Ziel `page_labels` aus `_strings(labels, ("/P",), set())`
zusammen, und `_strings()` übersprang die Schlüssel `/P` und `/Pg` als allererstes, damit
die Elternkette des Strukturbaums keinen Zyklus erzeugt. Für das Ziel `page_labels` ist `/P`
aber genau der gesuchte Schlüssel. Gemessen am 19.12.2026 an einer eigens gebauten PDF mit
`/PageLabels << /Nums [0 << /P (<Marker>) /S /D >>] >>`:

```
labels node present: True
direkter Lauf von _strings mit ('/P',) -> []
```

Die Liste war also **immer leer**, für jede Datei, auch für eine mit einem echten
Label-Präfix.

### 2. Gefunden wurde der Marker allein über die errechnete Ersatzform von pypdf

Dieselbe Messung an derselben Datei:

```
structure_texts()['page_labels'] -> ['PIIKANARIE...1']
reader.page_labels              -> ['PIIKANARIE...1']
ohne /PageLabels: structure_texts -> ['1']
ohne /PageLabels: reader.page_labels -> ['1']
```

Der Kanal fiel nicht auf ein falsches Urteil herein, denn ohne `/PageLabels` errechnet pypdf
nur `'1'` ohne Präfix, also keinen Treffer. Er belegte aber nicht, was die Tabelle behauptet,
nämlich dass der Präfix **in der Datei** steht: gefunden wurde ausschließlich der
rechnerische Ersatz der Bibliothek, also genau die Form, die den Owner-Entscheid vom
18.12.2026 ausgelöst hat.

**Die beiden Formen unterscheiden sich um genau ein Zeichen**, nämlich die von pypdf
angehängte Seitenzahl. Eine Teilzeichenketten-Prüfung ("der Marker steht in einem der
Präfixe") hätte deshalb die errechnete Form als Beleg für die deklarierte genommen und die
beiden Aussagen gerade nicht getrennt. Der Test der Aufgabe 1 vergleicht darum auf **genaue
Gleichheit** und prüft die Geschwistertrennung an zwei Dateien: mit `/PageLabels` liefert
`page_label_prefixes()` genau den deklarierten Präfix, ohne `/PageLabels` eine leere Liste,
während pypdf dort weiterhin `['1']` errechnet.

### 3. Kein qpdf auf dieser Maschine

```
command -v qpdf   ->   Exit 1
```

Gemessen am 19.12.2026. Der echte Bau der Klasse ist auf dieser Maschine also nicht
ausführbar.

## Werkzeugentscheidung: `--set-page-labels`

Die qpdf-Dokumentation gibt die Angabe als `first-page:[type][/start[/prefix]]` an und sagt
zum Präfix ausdrücklich: "prefix may be any string and is prepended to each page label".
Damit kommt der Kanarienwert als Präfix zweier Abschnitte über die reguläre Schnittstelle des
Werkzeugs in einen echten `/PageLabels`-Zahlenbaum. Der Erzeuger ruft
`qpdf --set-page-labels 1:r/1/<kanarie> 2:D/1/<kanarie> -- quelle.pdf ziel.pdf` über den
vorhandenen Helfer `qpdf_variant()` auf, also mit derselben Normalisierungssperre wie die
vier Strukturvarianten.

Verworfen wurden:

- `--json-input` / `--update-from-json`: trägt dasselbe Ergebnis, verlangt aber, dass wir die
  PDF-Struktur selbst als JSON schreiben. Das wäre ein eigener Strukturschreiber unter `ci/`
  und damit der Bruch der Hausregel, dass jedes Byte einer Zoo-Datei von einem fremden
  Werkzeug stammt.
- QDF-Rundlauf (`--qdf` plus Textbearbeitung plus `fix-qdf`): dasselbe Argument, nur
  unangenehmer, denn die Bearbeitung zwischen den beiden qpdf-Aufrufen wäre unser Code im
  PDF-Körper.
- `--pages`: kennt keine Seitenlabels, erhält sie nur.

**UNGEMESSEN.** Die Optionssyntax stammt in diesem Lauf **allein aus der Dokumentation**.
qpdf ist hier nicht installiert (Messung 3), es konnte also nichts geprüft werden: weder die
Schreibweise der Abschnittsangabe noch die Frage, ob qpdf 12.2.0 einen freien Textpräfix
wirklich in `/P` schreibt. Der Rückfall ist kein stilles Ausweichen: eine unbekannte Option
endet in `qpdf_variant()` als `exit <code>` in einer Verweigerung, die den Klassenschlüssel
nennt, und der Lauf endet mit Exit 2.

## Aufgeschobene Messung: Containerlauf von Plan 04-18

Dieser Lauf verspricht die folgenden Messwerte **nicht**. Sie entscheiden sich erst im
Container, wo qpdf 12.2.0 und LibreOffice 26.8.3.1 wirklich laufen. Zu prüfen sind dort:

- Die Protokollzeile `ZOO-BUILD key=pdf_page_labels` mit nicht leerem `found` und nicht
  leerem `where`.
- `notes.declared_prefix_hits >= 2` in `zoo-build.json`, also zwei markertragende
  **deklarierte** Präfixe, gelesen aus dem Zahlenbaum der Datei selbst.
- `ZOO-BUILD-TOTAL entries=14 ok=14`.
- Beide Kanäle der Klasse einzeln nicht leer in `zoo-build.json` (`channels`), also
  `pdf_structure` und `pdf_raw_stream` jeder für sich.
- `counter=clean` gegen `neutral_pdf` desselben Laufs.
- Der Fall `l_04_zoo_pdf_page_labels` der Parametrisierung in
  `backend/tests/test_container_zoo_build.py`, der dieselbe Datei ein zweites Mal prüft und
  zusätzlich `declared_prefix_hits >= 2` verlangt.
- Als Belege festzuhalten: je eine Zeile aus `qpdf --version` und aus
  `qpdf --help=page-labels`, damit die bis dahin ungemessene Optionssyntax einen Beleg
  bekommt und nicht nur ein grünes Ergebnis.

## Offener Befund, nicht behoben, wartet auf Owner-Entscheid: die Klasse hat zwei Erzeuger

Die Klasse `pdf_page_labels` ist am 18.12.2026 per Owner-Entscheid von Word (Stufe B,
eingefroren) zu qpdf (Stufe A, in jedem Lauf neu gebaut) gewandert. Umgesetzt wurde damals
nur die Tabellenzeile in `ci/zoo/classes.json`. Der Windows-Erzeuger kennt die Klasse
weiterhin:

- `ci/zoo/build_windows.ps1` Zeile 523: `'pdf_page_labels'` steht in `$order`.
- `ci/zoo/build_windows.ps1` Zeilen 216 bis 245: die Funktion `pdf_page_labels` baut sie mit
  Word und hält als `steps` selbst fest, dass der Export gar kein `/PageLabels` schreibt.
- `backend/tests/test_zoo_stage_b.py` Zeile 72: `pdf_page_labels` steht in `PLAN_KEYS`.
- `ci/zoo/recipes/stage_b.md` Abschnitt "Z03 `pdf_page_labels`" beschreibt die Word-Messung
  und sagt am Ende, die Klasse bleibe "in `manifest.stage_b.json` offen". Das stimmt heute
  nicht mehr: `manifest.stage_b.json` trägt neun Einträge und `pdf_page_labels` ist keiner
  davon.

**Wann die Gefahr zubeißt.** Erst beim ausstehenden Nachbau der sieben Word-Klassen
(Plan 04-11, nach dem Rechnerneustart). Ein Lauf von `build_windows.ps1` ohne `-Only` würde
eine eingefrorene `pdf_page_labels.pdf` nach `ci/zoo/files/` schreiben, und der Zoo-Schritt
in `.github/workflows/sandbox.yml` kopiert `ci/zoo/files/.` **nach** dem Stufe-A-Bau über
`${zoo}/files/`. Die frisch gebaute Datei würde also von der eingefrorenen überschrieben.

Gemessene Einordnung der Schwere, damit niemand sie überschätzt: still wäre das **nicht**.
Die Word-Datei trägt nachweislich keinen Kanarienwert in einem Label-Präfix, der Containerfall
`l_04_zoo_pdf_page_labels` würde also rot. Der Bauschritt selbst wäre vorher grün gewesen, der
Widerspruch zeigte sich erst im Test. Es bleibt trotzdem ein echter Befund, weil die Ursache
dann an der falschen Stelle gesucht wird.

**Die genau nötigen Änderungen**, damit ein Entscheid sie nur noch freigeben muss:

1. `ci/zoo/build_windows.ps1`: `'pdf_page_labels'` aus `$order` (Zeile 523) entfernen und die
   Funktion `pdf_page_labels` (Zeilen 216 bis 245) löschen.
2. `ci/zoo/recipes/stage_b.md`, Abschnitt "Z03 `pdf_page_labels`": den Verbleib ergänzen
   (Owner-Entscheid 18.12.2026, Klasse jetzt Stufe A mit qpdf, Verweis auf
   `ci/zoo/recipes/stage_a.md` und Plan 04-10) und den Satz "bleibt in `manifest.stage_b.json`
   offen" nachziehen. Die Word-Messung selbst bleibt wortgleich stehen: sie ist der Grund für
   den Entscheid und kein Irrtum.
3. `backend/tests/test_zoo_stage_b.py`: `pdf_page_labels` aus `PLAN_KEYS` (Zeile 72) nehmen.

**Zwei vorgeschlagene Tore gegen den nächsten stillen Planwechsel**, ebenfalls als Vorschlag
und nicht als getane Arbeit:

1. `PLAN_KEYS` in `test_zoo_stage_b.py` als Mengengleichheit gegen
   `sorted(key for key, entry in classes().items() if entry["plan"] == "04-11")` halten, mit
   Positivkontrolle über eine Kopie der Tabelle, in der ein Schlüssel den Plan wechselt. Genau
   dieses Tor hätte den jetzigen Befund am 18.12. sofort gezeigt: `PLAN_KEYS` hält heute
   nichts gegen die Tabelle.
2. Dieselbe Regel für den Workflow in `zoo_step_problems()`: die Dateinamenliste des
   Zoo-Schritts über `f"{key}.{classes()[key]['format']}"` je Schlüssel des Plans bilden statt
   sie von Hand zu pflegen, dazu den Selbsttest `test_self_the_zoo_rules_fire_on_each_part`
   um diesen Teil erweitern.

**Warum hier kein Issue steht.** In diesem Repository geschieht kein Issue, kein Kommentar,
kein Push und kein Merge ohne Owner-Freigabe. Dieser Lauf hat deshalb nichts geöffnet und
nichts gepusht; die Frage stellt der Orchestrator.

## Was die neuen Tore nicht fangen

- **Das Präfix-Tor** beweist, dass der Präfix als Zeichenkette im `/PageLabels`-Zahlenbaum
  steht. Es beweist **nicht**, dass ein echter Betrachter ihn in der Seitenleiste anzeigt,
  und auch nicht, dass die Abschnittsgrenze dort liegt, wo das Rezept sie beschreibt.
- **Eine falsche `--set-page-labels`-Angabe und eine falsche Markerlänge** fängt lokal
  überhaupt nichts, weil allein der Containerlauf qpdf ausführt. Lokal entscheidbar sind nur
  die Tabellen-, Text- und Manifestregeln.
- **Die Fragmentregel** (`test_the_committed_fragment_is_the_one_the_builder_writes`)
  vergleicht die eingecheckte Datei mit `fragment(table)`. Beide stammen aus derselben
  Tabelle, also geht ein in **beiden gleich falscher** Wert durch: ein falscher Rezeptpfad,
  ein falscher Herkunftstext, ein falsches Baudatum. Ebenso geht ein falsch neu erzeugtes
  Manifest durch, wenn Erzeuger und eingecheckte Datei auf dieselbe Weise geändert werden.
- **Die Rezeptregel** (`test_the_recipe_describes_every_class_of_this_plan`) prüft nur, ob der
  Schlüssel als Zeichenkette im Text steht. Ein Abschnitt, der die falsche Bauweise oder
  falsche qpdf-Optionen beschreibt, besteht sie ebenfalls.
- **Die Mengengleichheit der Schlüssel** sagt nichts über die Güte einer Klasse, nur über ihre
  Anwesenheit: ein Eintrag, der gebaut wird und nichts beweist, fällt ihr nicht auf.
- **Der Kanal-Test der Aufgabe 1** prüft `page_label_prefixes()` an einer von Hand gebauten
  PDF aus `ci/make_index_fixtures.py`, nicht an einer von qpdf gebauten. Dass qpdf den Präfix
  in derselben Gestalt schreibt (als Zeichenkette unter `/P`), ist Annahme bis zum
  Containerlauf.
- **Das Seitenzahl-Tor** verlangt zwei Seiten. Es prüft nicht, ob der zweite Abschnitt der
  Labels wirklich auf Seite zwei beginnt; es schließt nur aus, dass er gar nicht beginnen
  kann.
