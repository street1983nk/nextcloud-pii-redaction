# Befunde Quick 261219-9aj: rote Ampel auf `main`, zwei Umgebungsunterschiede

Ausgangslage: Lauf 50449309977 des Workflows `Python gates`, Auftrag `gates`, auf `76adcfa`.
Zwei rote Faelle, beide lokal auf Windows gruen und auf dem Linux-Runner rot. Kein Produktfehler,
beide Fehler im Nachweis.

## 1. Die Messungen dieses Laufs

### Hier gemessen (19.12.2026, dieser Rechner, Windows)

Jede Zahl stammt aus einem Lauf dieses Tages, keine ist aus dem Plan uebernommen.

**Fall 1, die Decke des XML-Parsers.** Gemessen mit einem Wegwerfskript im Scratchpad, das
`parse_part` linear von 240 aufwaerts anfaehrt, also ausdruecklich NICHT mit dem Muster der
Umsetzung (die misst durch Verdopplung und Bisektion):

```
lxml 6.1.3  LIBXML_VERSION (2, 11, 9)  platform win32
first refusal at 257: refused:damaged
linear ceiling = 256
at 256: parsed
at 257: refused:damaged
```

Danach die Gegenprobe, ob beide Richtungen dasselbe sagen: die Bisektion des neuen Testhelfers
liefert ebenfalls 256, und an 256 parst ein Teil, an 257 verweigert `parse_part` mit dem Urteil
`damaged`. Das Zahlenpaar lautet also **256 parst, 257 verweigert damaged**, aus zwei
verschiedenen Suchverfahren uebereinstimmend.

**Fall 2, der Haltegrund der Klasse Z07.** Gemessen an der echten eingefrorenen Datei
`ci/zoo/files/docx_cropped_image.docx` mit dem echten Kanal:

```
TESSERACT='tesseract' OCR_LANGUAGES='deu+eng'
shutil.which('tesseract') = None
probe.found    = []
probe.missing  = ['cropped_margin']
probe.refused  = ('tesseract is not available, so this channel gives no verdict',)
class markers  = ['cropped_margin']
```

Die Messung von aussen (`shutil.which`) und das Urteil unseres Kanals sagen damit dasselbe: auf
diesem Rechner liegt keine Engine im Suchpfad, und die Verweigerung benennt die Engine. Der
Haltegrund steht hier also.

**Gegenprobe zum starken Zweig, aus einer anderen Richtung als die Umsetzung.** Die Suite beweist
den starken Zweig an geschmiedeten `ProbeResult`-Werten. Zusaetzlich wurde das ECHTE Ergebnis
dieses Rechners genommen und nur die Umgebung geschmiedet:

```
as measured here             -> []
with a forged reading engine -> ['refused_though_the_engine_reads', 'missing', 'found']
with a forged entry          -> ['entry']
```

Das ist der Beleg, dass der starke Zweig kein stiller Durchlass ist: genau die Antwort, die hier
sauber ist, waere in einer lesenden Umgebung dreifach rot.

**Die fuenf Tore, jedes einzeln gefahren:**

| Tor | Befehl | Ergebnis |
|---|---|---|
| Volle Suite, keine Abwahl | `uv run pytest -q -rs -m "not container"` | 3733 passed, 116 skipped, 170 deselected, 0 failed, 167,63 s |
| Ruff | `uv run ruff check .` | All checks passed, Exit 0 |
| Ruff-Format | `uv run ruff format --check .` | 216 files already formatted, Exit 0 |
| Pyright | `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| Vulture | `uv run vulture` | keine Ausgabe, Exit 0 |

Die 170 abgewaehlten Faelle sind die Traeger des Markers `container` und kommen aus dem Befehl des
Plans selbst, nicht aus einem `--deselect`. Eine Abwahl war nirgends noetig: die beiden frueheren
Abwahlen (Quick 261218-smu und 261219-4j6) sind geheilt und blieben es. Ausgangslage vor diesem
Lauf waren 3731 passed; die zwei neuen Faelle sind die Positivkontrolle des Urteils und die
Rezeptregel.

### Aus dem CI-Protokoll gelesen, nicht hier gemessen

- **Fall 1, Runner `ubuntu-24.04`:** die Decke betraegt dort **hoechstens 255**. Der Schluss ist
  aus dem Protokoll gelesen und nicht gemessen: in Lauf 50449309977 fiel nicht die Verweigerung,
  sondern die POSITIVKONTROLLE bei 256 Ebenen, also verweigerte der dortige Parser schon 256. Das
  Linux-Wheel traegt damit ein anderes libxml2 als das Windows-Wheel (hier 2.11.9). Die genaue Zahl
  der Linux-Decke ist unbekannt und wird es bleiben, solange sie niemand dort misst; genau deshalb
  wird sie gemessen und nicht gepinnt.
- **Fall 2, Auftrag `gates`:** seit `22f5357` (Owner-Entscheid 18.12.2026) installiert der Auftrag
  `tesseract-ocr`, `tesseract-ocr-deu`, `-eng` und `-osd`. In Lauf 50449309977 gab der Kanal
  `embedded_image_ocr` dort folglich ein Urteil, und genau deswegen wurde der Eintragstest rot: er
  ist die eine Stelle, die bemerkt, dass der Haltegrund in dieser Umgebung weg ist.

## 2. Die Wegentscheidung fuer Fall 2: Weg (b), aber verschaerft

Zur Wahl standen (a) den Fragmenteintrag fuer `docx_cropped_image` schreiben und (b) den
Eintragstest den Haltegrund je Umgebung beurteilen lassen. Gewaehlt wurde (b). Drei Belege
entscheiden das, jeder aus einer Datei und keiner aus dem Gedaechtnis.

1. **Weg (a) macht die lokale Vollsuite rot.** `ci/zoo/recipes/stage_b.md`, Abschnitt Z07, Absatz
   "Warum kein Eintrag, nachgemessen am 18.12.2026 nach dem Bau": mit einem Eintrag laufen drei
   Faelle rot, zwei davon an derselben Ursache
   (`test_every_delivered_entry_proves_its_class_through_its_own_channels[docx_cropped_image]` und
   `test_every_frozen_class_proves_itself_through_its_own_channels[docx_cropped_image]` je an
   `assert sorted(result.missing) == []`, dazu `assert key not in entries()`). Diese drei Faelle
   haengen an der fehlenden Engine und laufen deshalb auf JEDEM Rechner ohne sie, also auch hier.
   Weg (a) bricht damit das Owner-Tor "lokal gruen vor fertig".
2. **Die Engine des Runners ist ausdruecklich ungepinnt.** `.github/workflows/python.yml`, Kommentar
   ueber dem Schritt "Install the OCR engine" (Commit `22f5357`), zieht die Linie selbst: dieser
   Auftrag beweist, dass ein Kanal liest, waehrend die Zahlen, auf denen eine Messung ruht, aus dem
   Container kommen, wo Tesseract gepinnt ist. Ein Fragmenteintrag ist genau so eine Zahlenaussage.
   Weg (a) wuerde sie auf eine ungepinnte Engine stellen.
3. **Das Rezept sieht diese Loesung schon vor.** Derselbe Absatz nennt sie beim Namen: der Eintrag
   gehoert nachgezogen, "sobald `tesseract-ocr` samt `tesseract-ocr-deu` in der Pruefstufe steht
   (Plan 04-18) **oder der Eintragstest Verweigerungen als Containerfall behandelt**".

**Was an Weg (b) verschaerft wurde, damit er kein Stummschalten ist.** Der Test hat etwas Echtes
gefunden, also wird er dort, wo er bisher rot wurde, strenger statt leiser:

- Wo die Engine mit allen Sprachen des Kanals im Suchpfad liegt, ist ein Urteil **Pflicht**: eine
  Verweigerung ergibt dort die Beschwerde `refused_though_the_engine_reads`, nichts darf fehlen
  (`missing`), und die gefundenen Slots muessen **genau** die Slots der Klasse sein (`found`,
  Gleichheit, nicht Teilmenge). Das ist die volle Klassenzusicherung, die ein Eintrag traegt, nur
  ohne die Zahlenaussage, die hier niemand messen kann.
- Wo keine Engine liegt, genuegt nicht mehr irgendeine Verweigerung: sie muss die Engine benennen,
  und eine Verweigerung ohne Textinhalt gilt als `silent_refusal`, also als kein Grund. Diese
  Zusicherung gab es vorher gar nicht.
- Wo die Engine ohne eine ihrer Sprachen liegt, ist eine Verweigerung erlaubt, darf aber nicht
  behaupten, die Engine fehle (`engine_called_absent`).
- Welcher Zweig gilt, wird **von aussen** gemessen, aus der Gegenrichtung: `shutil.which` und
  `tesseract --list-langs`, also das Werkzeug selbst statt unseres Kanals. Damit kann der Fall in
  keiner Umgebung schlafen (Lehre vom 18.12.2026: ein `skipif`-Test auf ein fehlendes Werkzeug
  schlief zwei Monate in CI).
- Die Zeile `assert key not in entries()` ist nicht verschwunden, sondern als Beschwerde `entry` in
  das Urteil uebergegangen.
- Der Ort des faelligen Eintrags wird jetzt von einem eigenen Test gehalten
  (`test_the_recipe_of_every_held_back_class_names_its_limit_and_where_the_entry_is_due`): der
  Rezeptabschnitt jeder zurueckgehaltenen Klasse muss `Grenze` und `04-18` nennen. Damit bleibt der
  faellige Eintrag auch an dem Tag auffindbar, an dem kein Test mehr seinetwegen rot wird.

**Ehrlich dazugesagt, welche Zusicherung ihre Bedeutung gewechselt hat.** Vorher verlangte der Fall
in einer lesenden Umgebung "der Haltegrund ist weg, schreibe den Eintrag" und wurde dafuer rot.
Diese eine Forderung ist durch Weg (b) weg. An ihre Stelle treten die volle Klassenzusicherung des
starken Zweiges und die Rezeptregel. Die Forderung selbst war in CI nicht erfuellbar, weil der
Eintrag die gepinnte Engine der Pruefstufe braucht; das ist der Grund, aus dem sie faellt, und
nicht Bequemlichkeit.

## 3. Die aufgeschobene Messung: was erst im CI faellt

Auf dieser Maschine liegt keine Engine im Suchpfad, also ist die zweite Haelfte von Fall 2 hier
nicht messbar. Es wurde nichts installiert und nichts vorgetaeuscht. Beweisen muss sie der
**naechste Lauf von `Python gates` auf `main`** nach der Owner-Freigabe zum Push. Genau diese Zeilen
sind dort zu lesen:

1. Schritt "Install the OCR engine": die Ausgabe von `tesseract --version` und von
   `tesseract --list-langs`, und in der Sprachliste muss **`deu`** stehen. Ohne `deu` greift der
   starke Zweig nicht, und der Lauf beweist die zweite Haelfte nicht.
2. `tests/test_zoo_stage_b.py::test_every_held_back_file_still_has_the_reason_that_holds_it_back[docx_cropped_image.docx]`
   muss gruen sein. Das ist der Fall, der in Lauf 50449309977 rot war; gruen heisst hier, dass der
   Kanal dort ein Urteil gegeben UND die Klasse sich vollstaendig bewiesen hat.
3. `tests/test_index_office_paths.py::test_the_parser_caps_the_nesting_before_the_recursion_can`
   muss auf `ubuntu-24.04` gruen sein. Faellt er dort mit der Meldung "the hard case nests 250
   levels and the measured ceiling is N", dann liegt die Linux-Decke unter DEPTH, und das waere ein
   echter neuer Befund statt eines Pinfehlers.
4. Der Auftrag `gates` insgesamt ohne einen roten Fall.

Zusaetzlich faellt erst dort der Zahlenwert der Linux-Decke: er steht im Lauf nirgends im Klartext,
aber ein gruener Fall 1 belegt, dass sie ueber 250 liegt.

## 4. Befunde unterwegs, benannt und NICHT behoben

Nach der Owner-Regel "Hotfix-Umfang nicht ausweiten" stehen diese hier als Befunde und wurden nicht
angefasst.

1. **`ci/zoo/proof.py` prueft keine Sprache.** `embedded_image_ocr` und `ocr` pruefen nur
   `shutil.which(TESSERACT)`. Ein Rechner, auf dem die Engine im Suchpfad liegt, aber `deu` fehlt,
   bekommt deshalb nicht die Verweigerung "Sprache fehlt", sondern `"tesseract read nothing from
   <bild>"`, weil `tesseract -l deu+eng` dort mit einem Fehler endet. Der Grund ist aus der Sicht
   des Lesers irrefuehrend. Das neue Urteil faengt diesen Fall nur indirekt ab (es laesst eine
   Verweigerung zu, verbietet aber die Behauptung, die Engine fehle). Eine Sprachpruefung im Kanal
   selbst gehoert in die Phase, die den Kanal besitzt.
2. **Der Doppelerzeuger-Befund zu Z03 aus Quick 261219-7j5 bleibt offen.** `ci/zoo/build_windows.ps1`,
   Abschnitt Z03 des Rezepts und `PLAN_KEYS` sind in diesem Lauf nicht angefasst worden.
3. **Die Decke des Parsers wandert mit dem Wheel.** Jedes `lxml`-Update kann sie erneut verschieben.
   Das ist jetzt kein Fehler mehr, sondern ein Messwert, aber es bleibt eine Abhaengigkeit von einem
   Fremdpaket: faellt die Decke eines Tages unter `DEPTH = 250`, wird der harte Fall 2 unbaubar und
   der Test sagt das mit beiden Zahlen in der Meldung.
4. **Die Stufe-A-Datei zu Z07 ist weiter nicht gebaut**, der uebrige Umfang von Plan 04-18 ist
   unberuehrt, `ci/zoo/manifest.stage_b.json` und `ci/zoo/files/` sind unveraendert. Die sha256 der
   eingefrorenen Dateien bleiben die gepinnten.
5. **Zwei pytest-Warnungen** stehen in der Vollsuite. Sie stammen nicht aus den geaenderten Dateien
   (beide Module laufen unter `-W error` gruen) und sind damit ausserhalb des Umfangs dieses Hotfix.

## 5. Was die neuen Tore NICHT fangen

Jedes Tor mit der Luecke, die es offen laesst. Ohne diesen Abschnitt waere die Messung eine
Behauptung ueber sich selbst.

1. **Die Klammersuche beweist nicht, dass die Decke eine Decke von libxml2 ist.** Gemessen wird an
   der Produkttuer `parse_part`. Eine Verweigerung koennte ebenso gut aus einer kuenftigen eigenen
   Tiefenpruefung in `parse_part` stammen; der Test saehe denselben Wert. Er beweist nur, dass die
   Tuer bei dieser Zahl zumacht, nicht wer sie zumacht.
2. **Die Umgebungsmessung beweist nicht, dass die gelesene Sprachliste zu der Engine gehoert, die
   der Kanal spaeter startet.** `engine_state()` und `ci/zoo/proof.py` rufen zwar denselben Namen
   ueber `shutil.which` auf, aber es sind zwei getrennte Aufrufe zu zwei Zeitpunkten. Ein Wechsel
   des Suchpfades dazwischen bliebe unbemerkt.
3. **`--list-langs` kann schweigen, ohne dass es auffaellt.** Faellt der Aufruf durch (Exit ungleich
   0, Zeitgrenze, `OSError`), gilt die Sprachmenge als leer und der Fall nimmt den schwachen Zweig.
   In einer Umgebung, die eigentlich liest, waere das ein falsches Gruen des starken Zweiges, das
   nur als `silent_refusal` auffiele, wenn der Kanal gleichzeitig gar nichts sagt. Gegen das
   haeufigste Vorkommnis (Tesseract 3 schreibt nach stderr, Tesseract 5 nach stdout) liest der
   Helfer beide Stroeme; gegen einen Fehlschlag des Aufrufs selbst hilft nur der naechste CI-Lauf.
4. **Die Rezeptregel prueft nur Zeichenketten.** Ein Abschnitt Z07 mit dem Wort `Grenze` und der
   Zeichenfolge `04-18`, aber falschem Inhalt, besteht sie. Sie haelt den ORT des faelligen
   Eintrags, nicht seine Richtigkeit.
5. **Die volle Klassenzusicherung des starken Zweiges faellt hier ueberhaupt nicht.** Lokal laeuft
   immer der schwache Zweig. Beweisen kann den starken nur ein Lauf mit Engine, also der CI-Lauf aus
   Abschnitt 3; alles, was hier dazu gemessen wurde, laeuft auf geschmiedeten Werten.
6. **Die Positivkontrolle des Urteils laeuft auf geschmiedeten `ProbeResult`-Werten.** Sie beweist,
   dass jede Beschwerde einzeln feuert, nicht, dass `probe()` in einer lesenden Umgebung ueberhaupt
   solche Werte liefert.

## 6. Abweichung vom Plan, die der Owner kennen muss

Der Ausfuehrer von GSD 1.25.0 bricht vor jedem Commit ab, wenn `HEAD` auf dem Standardzweig steht,
solange nicht `git.allow_default_branch_commits: true` in `.planning/config.json` steht. Dieses
Projekt arbeitet mit `branching_strategy: "none"`, der Planauftrag dieses Quicks liegt selbst als
`7c19fa5` auf `main`, und die beiden vorangegangenen Quicks (261219-4j6, 261219-7j5) haben ihre
Commits ebenfalls auf `main` gelegt. Die fuenf Commits dieses Laufs liegen deshalb auf `main`.

Die Fahne wurde **nicht** gesetzt, weil der Plan ausdruecklich verlangt, dass nur die vier
benannten Dateien im Arbeitsbaum stehen; `.planning/config.json` zu aendern waere eine fuenfte.
Nichts wurde umgeschrieben, nichts zurueckgedreht, nichts gepusht. Der Owner moege entscheiden, ob
die Fahne nachgezogen wird oder kuenftige Quicks auf einem eigenen Zweig laufen.
