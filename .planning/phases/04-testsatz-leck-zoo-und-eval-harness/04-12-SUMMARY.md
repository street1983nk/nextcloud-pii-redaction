---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 12
subsystem: testing
tags: [testsatz, mehrsprachig, pruefziffern, nir, nino, iban, siret, texterkennung, manifest, datenschutz]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "ci/corpus/synth.py und ci/corpus/build_testset.py als deutscher Teil und Bauart (04-09); ci/corpus/sampling.json als Sollbesetzung je Sprache und Zelle samt Schwellen und Seed (04-08); ci/corpus/sources.json als Quellentabelle mit Lizenz je Sprache (04-05); ci/corpus/name_origins.csv als Namensgrund (04-04); ci/eval/match.py als Positivkontrolle und ci/eval/metrics.py als Formpruefung jeder Spanne (04-03)"
provides:
  - "ci/corpus/synth.py: die Kennziffern der englischen und der franzoesischen Dokumente (NIR mit Schluesselzahl modulo 97, National Insurance Number mit Praefixregeln, IBAN GB/IE/FR nach ISO 13616, SIRET nach Luhn, dazu UTR, Passnummer, SPI und CNI nur nach Form), Anschriften, Rufnummern, Amtsbezeichnungen, Aktenzeichen und Sperrlistenmuster je Sprache"
  - "ci/corpus/build_testset.py: ein Erzeuger fuer drei Sprachen mit eigener Sprachtafel (SPEECH), Wortschatz je Sprache, Gegenkontrolle auf deutsche Merkmale, Umlaut- und Akzenttor, Strukturlesung in der Sprache der Quelle, Texterkennung je Sprache und benannten leeren Zellen (Exit 3)"
  - "ci/corpus/testset_manifest.json: 380 Zeilen ueber drei Sprachen (240/80/60) mit Sprachverteilung, Strukturherkunft je Sprache und den acht leeren Zellen samt gemessenem Grund, ohne jeden Gold-Wert"
  - "Der gebaute Testsatz selbst: 380 Dateien und gold.jsonl ausserhalb des Baums (PII_TESTSET_DIR)"
affects: [04-13, 04-16, 04-17, 04-19, 04-20, 04-21, 04-22, 05, 06, 08, 14]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Sprachrichtig heisst: eigene Kennziffern, eigene Anschriftenreihenfolge, eigene Amtsbezeichnungen, eigenes Datumsformat; kein Satz ist die Uebersetzung des deutschen Satzes darueber"
    - "Der Wortschatz des Tors ist je Sprache geschlossen und nie die Vereinigung aller drei: sonst ginge ein deutscher Satz in einem englischen Dokument durch"
    - "Drei Tore arbeiten vom erzeugten Text rueckwaerts: Wortschatz je Sprache, Suche nach deutschen Merkmalen, Suche nach verlorenen Umlauten und Akzenten"
    - "Eine Quelle ohne lesbare Textebene ist keine Struktur: weniger lesbare Bloecke als das Dokument, das sie formen soll, heisst self_written statt real"
    - "Es wird NIE auf das Sprachmodell einer anderen Sprache ausgewichen; die Zelle bleibt leer und nennt ihren Grund"

key-files:
  created:
    - backend/tests/test_build_testset_multilingual.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/deferred-items.md
  modified:
    - ci/corpus/synth.py
    - ci/corpus/build_testset.py
    - ci/corpus/testset_manifest.json
    - backend/tests/test_build_testset.py

key-decisions:
  - "Die Sprachteile der Kennziffern stehen in ci/corpus/synth.py und nicht in build_testset.py: synth.py ist das Modul fuer Kunstpersonen und pruefziffer-gueltige Kennziffern, und der Plan nennt es als Muster; die Sprachtafel mit den Vorlagen steht in build_testset.py"
  - "Wo keine Pruefziffer belegbar war (UTR, britische Passnummer, SPI, CNI), wird KEINE behauptet: dann gilt nur die Form, und das steht so im Quelltext und hier"
  - "Der deutsche Teil wurde nicht neu gebaut: der Plan verbietet eine Aenderung des deutschen Pfades, und die Regressionsprobe laeuft ueber den Gold-Vergleich aller 240 deutschen Dokumente gegen gold.jsonl des Laufs von 04-09, nicht ueber den Hash der Dateien"
  - "Ein Lauf kann einzelne Sprachen bauen; die Zeilen der uebrigen Sprachen werden aus dem vorigen Manifest und aus gold.jsonl uebernommen und bleiben durch den Hash-Test an die Dateien gebunden"

patterns-established:
  - "Jede Regel MIT Pruefziffer wird gegen eine von Hand gerechnete Zahl und gegen dieselbe Zahl mit einer geaenderten Ziffer gehalten; jede Regel OHNE Pruefziffer gegen jeden wirklich erzeugten Wert statt gegen eine Stichprobe"
  - "Eine leere Zelle ist entweder vollbesetzt oder mit einem Grund benannt; eine halb besetzte Zelle ist nie entschuldigt (cell_is_excused)"

# REL-01 traegt dieser Plan mit, abgehakt ist es nicht: Geschwisterplaene
# derselben Phase tragen dasselbe Requirement.
requirements-carried: [REL-01]
requirements-completed: []

# Metrics
duration: ~2h
completed: 2026-12-19
status: complete
actuals:
  tokens: 90578
  tasks: 2
  commits: 4
plan_head_before: 92f427efcb3ffb57fb79a42aa7fcbaf36acb931e
plan_head_after: 768ba45f650fcc94def7747869bbaf1c3d4afb6e
---

# Phase 4 Plan 12: Englischer und franzoesischer Teil des Testsatzes Summary

**Der Testsatz spricht jetzt drei Sprachen: 240 deutsche, 80 englische und 60 franzoesische Dokumente mit je 18 Gold-Spannen durch Konstruktion, sprachrichtigen Kennziffern mit nachgerechneter Pruefziffer und keiner einzigen uebersetzten Zeile; die 20 fehlenden franzoesischen Scan-Dokumente sind nicht vergessen, sondern mit der fehlenden Datei benannt, die sie moeglich machen wuerde.**

## Performance

- **Duration:** rund 2 Stunden
- **Tasks:** 2 (Task 1 als TDD mit RED- und GREEN-Tor, Task 2 als eigener Commit)
- **Files created:** 2, **modified:** 4
- **Neue Tests:** 105 (gemessen: Vollsuite 3825 vor diesem Plan, 3930 danach, Unterschied genau 105; `test_offline.py` bekommt keinen Fall dazu, weil keine neue Datei unter `ci/` entstanden ist)
- **Erzeugerlauf:** 140 Dokumente in 398 Sekunden, also 6,6 Minuten

## Accomplishments

- **Die Kennziffern der beiden Sprachen stehen nach Spezifikation und sind nachgerechnet.** NIR mit Schluesselzahl 97 minus Rest modulo 97, National Insurance Number mit den Praefixregeln, IBAN mit GB, IE und FR nach ISO 13616, SIRET nach Luhn. Alle vier gegen eine von Hand gerechnete Zahl UND gegen dieselbe Zahl mit einer geaenderten Ziffer; Mod 97 zusaetzlich auf einem zweiten Rechenweg.
- **Drei veroeffentlichte IBAN-Beispiele reproduziert.** `GB82WEST12345698765432`, `IE29AIBK93115212345678` und `FR1420041010050500013M02606` gehen alle drei auf, nachgerechnet einmal in Stuecken (Modul) und einmal als eine einzige Ganzzahl (Gegenprobe). Damit stehen die drei neuen Laendersaetze auf derselben Belegstufe wie die deutsche IBAN aus 04-09.
- **140 Dokumente gebaut, je 18 Gold-Spannen.** 80 englische (alle vier Formate) und 60 franzoesische (drei Formate). 2520 neue Gold-Spannen, 1120 neue Fehlalarmziele. Zusammen mit dem deutschen Teil: 380 Dokumente, 6840 Gold-Spannen, 3040 Fehlalarmziele, 37,7 MB ausserhalb des Baums.
- **Keine einzige gezaehlte Zelle liegt unter der Schwelle.** 88 Zellen, Schwelle 30 Gold-Spannen, kleinste Zelle 36. Die Kante aus Befund 1 von 04-08 (2 Dokumente mal 15 Spannen sind genau 30) ist damit genommen, aber knapp: der Abstand betraegt bei Englisch und Franzoesisch 6 Spannen, bei Deutsch 78.
- **Der deutsche Pfad ist unveraendert, und das ist gemessen.** Alle 240 deutschen Dokumente wurden mit dem neuen Code neu entworfen und ihre 4320 Gold-Spannen Zeichen fuer Zeichen gegen `gold.jsonl` des Laufs von 04-09 gehalten: gleiche Stelle, gleicher Wert, gleiche Kategorie, gleiche Namensherkunft. Vier Dokumente tragen `attempts: 2`, und der Vergleich baut genau diesen zweiten Versuch nach, statt zwei verschiedene Dokumente zu vergleichen.
- **Im Repo liegt weiterhin nichts vom Testsatz ausser Zahlen.** Keine der 380 Dateien liegt im Baum, kein `gold.jsonl`, und jede Manifestzeile haelt die geschlossene Form aus 04-09, jetzt fuer alle drei Sprachen geprueft.

## Task Commits

1. **Task 1 RED: die Tore zuerst** - `dca2c41` (`test(04-12)`, 95 failed / 9 passed)
2. **Task 1 GREEN: die Sprachteile des Erzeugers** - `65fa6e1` (`feat(04-12)`, 92 von 105 gruen; die 13 offenen brauchten den Erzeugerlauf)
3. **Task 2: Erzeugerlauf und Manifest** - `5cdc11c` (`feat(04-12)`, 164 Tests beider Dateien gruen)

**Plan metadata:** diese SUMMARY plus `deferred-items.md`, `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` als eigener docs-Commit.

## Files Created/Modified

- `ci/corpus/synth.py` (+518 Zeilen) - NIR, NINO, IBAN je Land, SIRET, UTR, Passnummer, SPI, CNI; Anschriftenbausteine, Postleitzahl- und Rufnummernformen, Amtsbezeichnungen, Gerichtszeichen und Sperrlistenmuster je Sprache; Anrede je Sprache
- `ci/corpus/build_testset.py` (+796/-130 Zeilen) - Sprachtafel `SPEECH`, Wortschatz je Sprache, `german_findings`, `mark_findings`, `usable_structure`, `cell_of`, `blocked_cells`, `missing_ocr_data`, `cell_is_excused`, `carried_rows`, Sprachwahl je Lauf, Exit 3
- `ci/corpus/testset_manifest.json` - 380 Zeilen, Sprachverteilung, Strukturherkunft je Sprache, acht leere Zellen mit Grund
- `backend/tests/test_build_testset_multilingual.py` (1153 Zeilen) - 105 Tests
- `backend/tests/test_build_testset.py` (+31/-11 Zeilen) - die vier Stellen, an denen der deutsche Testsatz sprachblind war (siehe Abweichung 4)
- `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/deferred-items.md` - drei Befunde ausserhalb des Umfangs, aufgeschrieben statt behoben

## Die Kennziffern der beiden Sprachen: was belegt ist und was nicht

| Regel | Spezifikation | Beleg im Test | Konfidenz |
|---|---|---|---|
| IBAN GB, IE, FR | ISO 13616 mit ISO 7064 MOD 97-10 | die drei veroeffentlichten Beispiele oben werden als gueltig erkannt, je mit einer geaenderten Ziffer als ungueltig; die Gegenprobe rechnet die ganze Umstellung in einer einzigen Ganzzahl statt in Stuecken wie das Modul | HIGH (veroeffentlichte Beispiele reproduziert) |
| NIR (numéro de sécurité sociale) | Schluesselzahl gleich 97 minus Rest der dreizehn Ziffern modulo 97 | `1851275116001` ergibt 74, die Rechnung steht Schritt fuer Schritt im Test (97 mal 19085310474 gleich 1851275115978, Rest 23, 97 minus 23 gleich 74); die Gegenprobe rechnet denselben Rest Ziffer fuer Ziffer nach Horner | **MEDIUM**: nach Spezifikation gebaut und von Hand nachgerechnet, aber ein veroeffentlichtes gueltiges Beispiel liess sich offline nicht beschaffen. Korsika (2A, 2B) ist ausgenommen und wird nie erzeugt, weil es eine eigene Rechnung braucht |
| SIRET | Luhn ueber vierzehn Ziffern, von rechts jede zweite verdoppelt | Koerper `1234567890123` ergibt die Pruefziffer 7, alle dreizehn Summanden stehen einzeln im Test, Summe 60; eine geaenderte Ziffer faellt, dreizehn Ziffern (ein SIREN) fallen ebenfalls | HIGH (Luhn selbst ist veroeffentlicht), **MEDIUM** fuer ein veroeffentlichtes SIRET-Beispiel, das sich offline nicht beschaffen liess |
| National Insurance Number | Format AA 00 00 00 A, verbotene Anfangsbuchstaben D F I Q U V, verbotene zweite Buchstaben D F I O Q U V, verbotene Praefixe BG GB KN NK NT TN ZZ, Endbuchstabe A bis D | 400 erzeugte Werte, jeder einzeln gegen alle drei Praefixregeln gehalten; dazu je ein Gegenfall je Regel | HIGH (die NINO traegt nach Spezifikation KEINE Pruefziffer; das ist keine Schwaeche der Regel, sondern die Wahrheit ueber sie) |
| UTR, britische Passnummer, SPI, CNI | nur die Form (zehn, neun, dreizehn und zwoelf Ziffern; SPI beginnt mit 0 bis 3) | je 40 erzeugte Werte gegen die Form, dazu zwei Gegenfaelle | **Keine Pruefziffer behauptet.** Zu UTR und SPI gibt es verbreitete Darstellungen einer Pruefregel, die sich offline nicht belegen liess; eine falsche Regel wuerde einen Erkenner, der sie prueft, unsere Werte verwerfen lassen und die Messung verzerren. Deshalb steht hier nur die Form, und das ist im Quelltext und hier benannt |

## Ein Nebenbefund zum veroeffentlichten NINO-Beispiel

Das weithin zitierte Beispiel `QQ123456C` traegt an erster Stelle ein Q, und Q wird dort nie vergeben. Das Beispiel ist also absichtlich keine Nummer, die es geben koennte. Die Regel nach Spezifikation weist es deshalb zurueck, und der Test haelt beides fest: sie nimmt ein vergebenes Praefix an und weist das beruehmte Beispiel ab. Der Erzeuger baut vergebene Praefixe, wie der Plan es verlangt ("Format und erlaubte Präfixe nach Spezifikation").

## Zahlenlage: was gemessen wurde

Alles hier ist gezaehlt, nicht geschaetzt; Quelle sind `ci/corpus/testset_manifest.json` und `gold.jsonl` nach dem Lauf.

### Dokumente, Spannen und Zellen je Sprache

| Groesse | de | en | fr | Soll |
|---|---|---|---|---|
| Dokumente | 240 | 80 | **60** | 240 / 80 / 80 |
| Entwicklungsteil / Holdout | 168 / 72 | 56 / 24 | 42 / 18 | 168/72, 56/24, 56/24 |
| Je Format (pdf_text / pdf_scan / docx / odt) | 60 / 60 / 60 / 60 | 20 / 20 / 20 / 20 | 20 / **0** / 20 / 20 | gleichverteilt |
| Gold-Spannen gesamt | 4320 | 1440 | 1080 | - |
| Gold-Spannen je Dokument | 18 (alle) | 18 (alle) | 18 (alle) | mindestens 15 |
| Gezaehlte Zellen | 32 | 32 | 24 | 32 je Sprache |
| Kleinste Zelle in Gold-Spannen | 108 | **36** | **36** | mindestens 30 |
| Abstand der kleinsten Zelle zur Schwelle | 78 | 6 | 6 | - |
| Nachgezogene Dokumente (`attempts: 2`) | 4 | 2 | 0 | - |
| `personal_data` | 240 mal `none` | 80 mal `none` | 60 mal `none` | nie `contains` |
| `public` | 240 mal wahr | 80 mal wahr | 60 mal wahr | nach der Regel abgeleitet |
| `verbatim_share` | 240 mal 0,0 | 80 mal 0,0 | 60 mal 0,0 | - |
| `derivative_may_be_published` | 96 wahr, 144 falsch | 80 mal wahr | 60 mal wahr | aus der Quelle |

Keine einzige der 88 gezaehlten Zellen liegt unter der Schwelle von 30 Gold-Spannen. Dass die englischen und franzoesischen Zellen bei 36 liegen und nicht bei 108, ist die Rechnung der Schichtung: zwei Dokumente je Entwicklungszelle statt sechs. Der Abstand von 6 Spannen haelt nur, solange jedes Dokument 18 Spannen traegt; faellt ein Dokument einer solchen Zelle auf 11 Spannen, kippt die Zelle. Gebaut werden 18, gemessen bei allen 380 Dokumenten.

### Gold-Spannen je Kategorie und Sprache

| Kategorie | de | en | fr | Gestalt in en | Gestalt in fr |
|---|---|---|---|---|---|
| PERSON | 1680 | 560 | 420 | gleiche acht Herkunftsgruppen | gleiche acht Herkunftsgruppen |
| STREET | 240 | 80 | 60 | Example Street | rue Exemple |
| HOUSE_NUMBER | 240 | 80 | 60 | vor der Strasse | vor der Strasse |
| PLZ | 240 | 80 | 60 | ZZ99 9AB | 99123 |
| CITY | 240 | 80 | 60 | Exampleford | Exempleville |
| IBAN | 240 | 80 | 60 | GB und IE gemischt | FR |
| TAX_ID | 240 | 80 | 60 | UTR, zehn Ziffern | numéro fiscal, dreizehn Ziffern |
| ID_CARD | 240 | 80 | 60 | Passnummer, neun Ziffern | CNI, zwoelf Ziffern |
| SOCIAL_NUMBER | 240 | 80 | 60 | National Insurance Number | NIR mit Schluesselzahl |
| EMAIL | 240 | 80 | 60 | .example (RFC 2606) | .example (RFC 2606) |
| PHONE | 240 | 80 | 60 | 01632 960xxx | 01 99 00 xx xx |
| DATE_OF_BIRTH | 240 | 80 | 60 | 14 March 1972 | 14 mars 1972 |

Die zwoelf Kategorien sind in allen drei Sprachen dieselben Schluessel, damit die Rueckruf-Achse des Berichts vergleichbar bleibt; der Wert dahinter ist je Sprache ein anderer. Die sechs Fallenarten stehen ebenfalls in jedem Dokument jeder Sprache (je 8 Fehlalarmziele, davon 3 Amtstraeger).

### Echtstruktur gegen Selbstverfasstes: die ehrliche Haelfte

| Sprache | `real` | `self_written` | Anteil echt | Quellen, die wirklich tragen |
|---|---|---|---|---|
| de | 204 | 36 | 85 % | 17 deutsche Quellen ueber 6 Dokumenttypen |
| en | 36 | 44 | **45 %** | 6 englische Quellen ueber 3 Dokumenttypen |
| fr | 9 | 51 | **15 %** | **eine einzige Quelle** (`fr-protokoll-01`) ueber 1 Dokumenttyp |

Das ist der Punkt, an dem die Zusage "Echtstruktur" fuer Englisch und erst recht fuer Franzoesisch duenner ist als fuer Deutsch, und er wird hier nicht in einen Durchschnitt gelegt. Gezaehlt am 19.12.2026:

1. **Die Quellentabelle traegt nicht jeden Dokumenttyp** (Befund 3 von 04-08, hier gegen `sources.json` nachgezaehlt): EN 3 von 7 Typen, FR 2 von 7. Fuer die fehlenden Typen schreibt der Erzeuger die Struktur selbst, und das steht je Zeile als `structure_source: self_written` im Manifest.
2. **Fuenf der sechs franzoesischen Quellen sind Scans ohne lesbare Textebene.** Gemessen: `fr-protokoll-02` 0 Bloecke, `fr-ratsvorlage-01` 0, `fr-ratsvorlage-02` 2, `fr-ratsvorlage-03` 1, `fr-ratsvorlage-04` 1; die drei letzten tragen nur den Stempel der Rechtmaessigkeitskontrolle. `sources.json` sagt das in seinen Nachweiszeilen bereits ("scan without a text layer (0 characters)"), aber der Erzeuger von 04-09 haette ihre Zahlen trotzdem als Echtstruktur gezaehlt. Jetzt faellt eine Quelle mit weniger lesbaren Bloecken als `MIN_SOURCE_BLOCKS` durch und wird im Lauf-Log mit ihrer Blockzahl genannt. Damit bleibt fuer Franzoesisch genau `fr-protokoll-01`, und 9 der 60 franzoesischen Dokumente ruhen auf einer echten Struktur.
3. **Die duennste deutsche Quelle liegt genau auf der Schwelle.** `de-protokoll-01` traegt 5 lesbare Bloecke, `MIN_SOURCE_BLOCKS` ist 5. Die Schwelle ist nicht an den Daten eingestellt, sondern aus dem Erzeuger abgeleitet (er schreibt mindestens so viele Rumpfabsaetze, wie `bodies` lang ist); dass die deutsche Quelle sie exakt trifft, ist gemessen und steht hier, statt in einem runden Satz zu verschwinden.

### Was die Texterkennung verloren hat

| Sprache | Scan-Versuche | davon verworfen | Quote | Fehlende Kategorie |
|---|---|---|---|---|
| de (04-09, zwei Laeufe) | 64 | 4 | 6,3 % | 2 mal SOCIAL_NUMBER, 2 mal PERSON (in beiden Laeufen dieselben vier Dokumente) |
| en (dieser Lauf) | 22 | 2 | **9,1 %** | 2 mal PERSON (`en-dev-pdf_scan-urteil-01`, `en-dev-pdf_scan-ratsvorlage-02`) |
| fr | **0** | - | **nicht messbar** | die Sprachdatei fehlt, siehe unten |

Die Groessenordnung traegt also fuer Englisch (9,1 gegen 6,3 Prozent, bei 22 gegen 64 Versuchen; der Unterschied ist bei dieser Zahl von Versuchen keine belastbare Aussage ueber eine Sprache). Anders als im Deutschen traf es hier nicht die Versicherungsnummer, sondern zweimal einen Personennamen: die National Insurance Number steht mit Leerzeichen gegliedert (`AB 12 34 56 C`) und wird deshalb anders gelesen als der zwoelfstellige deutsche Block. Die zwei verworfenen Dokumente wurden nicht nachgebessert, sondern durch neue derselben Zelle ersetzt (`attempts: 2`), wie die Regel aus 04-09 es verlangt. Je Format gemessen (Englisch, Mittel ueber je 20 Dokumente): pdf_text 1,9 s, docx 1,9 s, odt 2,0 s, pdf_scan 7,3 s.

### Der Vorrat an Strassen und Orten (Befund 3 von 04-09)

| Sprache | verschiedene Strassen | verschiedene Orte |
|---|---|---|
| de | 48 | 64 |
| en | 36 | 42 |
| fr | 39 | 41 |
| ueber alle drei | 123 | 147 |

Gegen 1477 verschiedene Kunstpersonen. **Englisch und Franzoesisch machen es nicht schlimmer** (jede Sprache hat ihren eigenen Vorrat in derselben Groessenordnung wie Deutsch, und jeder ist vollstaendig ausgeschoepft), aber sie beheben es auch nicht: die Bausteine sind 8 Stammsilben mal 6 Grundwoerter fuer Strassen und 8 mal 8 fuer Orte, je Sprache. Der Plan erlaubt nur eine Ergaenzung der NAMENSTABELLE, nicht des Anschriftenvorrats; der Befund bleibt deshalb aufgeschrieben.

### Die Namenstabelle wurde NICHT ergaenzt, und das ist gemessen

Der Plan erlaubt eine Ergaenzung dort, wo eine Gruppe fuer EN oder FR zu duenn besetzt ist. Gezaehlt: keine Gruppe ist zu duenn. Der kleinste Vorrat ist `vi` mit 35 Vornamen mal 42 Nachnamen, also 1470 moeglichen Personen, und `ci/corpus/names.py` erzwingt ohnehin mindestens 30 je Art und Gruppe. `ci/corpus/name_origins.csv` wurde deshalb nicht angefasst.

Gemessen wurden dafuer die verschiedenen Kunstpersonen je Gruppe und Sprache (Sollwert 30 aus `sampling.json`):

| Sprache | Spanne ueber die acht Gruppen | unter dem Sollwert |
|---|---|---|
| de | 113 bis 152 | keine |
| en | 39 bis 60 | keine |
| fr | 24 bis 53 | **vi mit 24** |

Die eine Gruppe unter dem Sollwert ist eine Folge der 20 fehlenden franzoesischen Dokumente: 60 statt 80 Dokumente sind 180 statt 240 Personenziehungen, und 180 auf acht Gruppen sind rund 22 je Gruppe. Eine Ergaenzung der Namenstabelle wuerde daran nichts aendern (der Vorrat ist nicht die Grenze, die Zahl der Ziehungen ist es). Steht in `deferred-items.md`.

## Die 20 leeren franzoesischen Zellen: eine Owner-Entscheidung

**Gemessen am 19.12.2026, dreimal und mit dem Werkzeug selbst:**

- `C:/Program Files/Tesseract-OCR/tessdata/` traegt `eng.traineddata` und `osd.traineddata`, sonst keine Sprachdatei.
- `C:/Users/Student/tessdata/` traegt `deu.traineddata`, `eng.traineddata` und `osd.traineddata`.
- `tesseract --list-langs` gegen das fuer diesen Lauf zusammengesetzte Verzeichnis meldet genau `deu`, `eng`, `osd`.
- Eine Suche ueber `C:/Users/Student`, `C:/Program Files` und `C:/Program Files (x86)` nach `fra.traineddata` findet nichts.

**Was fehlt, genau benannt:** die Datei `fra.traineddata`. Herkunft im Bild ist das Debian-Paket `tesseract-ocr-fra` (in `CLAUDE.md` exakt gepinnt auf `1:4.1.0-2`), das sie nach `/usr/share/tesseract-ocr/5/tessdata/` legt. Auf diesem Rechner gibt es dieses Paket nicht; die offizielle Quelle waere dieselbe Datei aus `tessdata` des Tesseract-Projekts (Apache-2.0) oder das Debian-Paket.

**Was deshalb NICHT getan wurde:** die Datei wurde nicht geholt (keine eigenmaechtigen Downloads), und es wurde **nicht** auf das englische Modell ausgewichen. Eine franzoesische Scan-Seite mit dem englischen Modell zu lesen haette 20 Dateien geliefert, die wie eine Messung der Sprache aussehen und eine Messung unserer Aushilfe waeren; genau davor steht T-04-34. Der Erzeuger prueft die Sprachdatei vor dem Bau und laesst die Zelle lieber leer.

**Was stattdessen dasteht:** acht Zellen (sieben im Entwicklungsteil, eine im Holdout) mit genau diesem Grund im Manifest unter `blocked_cells`, dazu je eine `TESTSET-BLOCKED`-Zeile im Lauf-Log und der Rueckgabewert 3 statt 0. 20 Dokumente fehlen, und `documents` plus die blockierten 20 ergibt die 400 der Schichtung; ein Test rechnet genau das nach.

**Zur Entscheidung des Owners:** `fra.traineddata` bereitstellen (dann baut `python -I ci/corpus/build_testset.py <outdir> fr` die 20 Dokumente nach, ohne etwas anderes anzufassen), oder den franzoesischen Scan-Teil bewusst offen lassen. Das zweite hat einen gemessenen Preis: die franzoesische Leckrate fuer `pdf_scan` waere in DET-10 nicht zu erheben, Phase 14 koennte Franzoesisch nicht auf das deutsche Niveau heben, und die Gruppe `vi` bliebe bei 24 statt 30 verschiedenen Kunstpersonen (siehe oben).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Ein polnischer Nachname schnitt ein Vorlagenwort entzwei und brach den ersten Lauf ab**
- **Found during:** Task 2, erster vollstaendiger Lauf, nach 9 Dokumenten
- **Issue:** `_without_inserted` entfernte jeden eingesetzten Wert mit `str.replace`, also auch mitten aus einem Wort. Der Nachname `Lis` machte aus "List of annexes" ein " t of annexes", worauf das Wortschatz-Tor das Bruchstueck `t` als fremdes Wort meldete und der Lauf mit `abgewiesen (en-dev-pdf_text-protokoll-02 traegt die fremden Woerter ['t'])` endete. Der deutsche Teil hat es nie getroffen, weil in 240 Ziehungen kein deutscher Name in einem deutschen Vorlagenwort steckte.
- **Fix:** Entfernt wird nur noch an Wortgrenzen (`(?<!\w)...(?!\w)`), weiterhin laengster Wert zuerst, damit ein Nachname nicht aus dem vollen Namen geschnitten wird.
- **Files modified:** `ci/corpus/build_testset.py`
- **Verification:** nicht an einer Stichprobe, sondern an **jedem geplanten Dokument aller drei Sprachen**: 240 deutsche, 80 englische und 80 franzoesische Entwuerfe durch alle drei Tore, Ergebnis 0 fremde Woerter, 0 deutsche Merkmale, 0 verlorene Zeichen, und je Dokument 18 Gold-Spannen. Danach lief der Erzeuger ohne Abbruch durch.
- **Committed in:** `5cdc11c`

**2. [Rule 1 - Bug] Das Akzenttor meldete das richtig geschriebene Wort als ASCII-Ersatz**
- **Found during:** Task 1, GREEN-Lauf der Gegenkontrolle
- **Issue:** `mark_findings` verglich mit `casefold()`, und `casefold()` loest das scharfe s in `ss` auf. Aus "maßgeblich" wurde "massgeblich", und genau das steht in der Liste der verbotenen ASCII-Schreibweisen: das Tor meldete die richtige Schreibweise als Fehler.
- **Fix:** `lower()` statt `casefold()` an dieser einen Stelle, mit der Begruendung im Quelltext.
- **Files modified:** `ci/corpus/build_testset.py`
- **Verification:** `test_a_document_of_a_language_with_marks_carries_them_really[de]` und die Gegenprobe, die denselben Text ASCII-gewaschen durchschickt und das Tor rot werden laesst.
- **Committed in:** `65fa6e1`

**3. [Rule 1 - Bug] Eine Zeitgrenze, die unter Windows nichts beendet** (Eingriff des Owners um 13:15 Uhr)
- **Found during:** Task 1, nach der Meldung des Owners ueber acht gleichzeitig offene `soffice.bin`-Prozesse
- **Issue:** `kill_group` sprang unter Windows sofort zurueck, ohne etwas zu beenden. Nach einer ueberschrittenen Zeitgrenze wartete `run_group` anschliessend mit `process.wait()` OHNE Grenze auf das Ende eines Prozesses, den niemand beendet hatte: der Lauf haette unbegrenzt geschwiegen. Genau dieses Bild (gestapelte Instanzen, 0,1 bis 0,3 Sekunden Rechenzeit, Warten auf die Profilsperre) hat der Owner gemessen.
- **Fix:** Unter Windows beendet `taskkill /T /F /PID` den ganzen Baum; danach wird nur noch begrenzt (`KILL_GRACE_S`, 20 s) gewartet, und laesst sich der Prozess nicht beenden, meldet der Lauf `timeout_unkilled` statt zu warten. Beendet wird nur, was noch laeuft, damit nicht je Dokument ein Fremdprozess startet.
- **Files modified:** `ci/corpus/build_testset.py`
- **Verification:** der Lauf ueber 140 Dokumente (342 LibreOffice-Aufrufe plus 20 Tesseract-Aufrufe) brauchte 1,9 bis 7,3 Sekunden je Dokument und hinterliess nichts; waehrend der vollen Testsuite und danach gemessen: **0** `soffice`-Prozesse, **0** liegengebliebene Profilordner. Was das Profil betrifft, erfuellte `ci/corpus/build_testset.py` die Projektregel schon vorher: eigenes Profilverzeichnis je Aufruf (`_profile()`), eigener Ausgabeordner je Aufruf, Zeitgrenze je Aufruf und geprueftes Loeschen danach (T-04-26).
- **Zur Ursache der acht Prozesse, ehrlich:** sie liessen sich diesem Plan nicht zuordnen. Zum gemessenen Zeitpunkt (12:46 bis 13:12) hatte dieser Plan noch keinen einzigen Erzeugerlauf gestartet, und im Zielordner lagen unveraendert die 240 deutschen Dateien von 09:03. Die vier anderen Module mit derselben Windows-Luecke stehen in `deferred-items.md`.
- **Committed in:** `65fa6e1`

### Abweichungen vom Wortlaut des Plans

**4. Zwei Dateien mehr angefasst, als `files_modified` nennt**
- **Wortlaut:** Der Plan nennt `ci/corpus/build_testset.py`, `ci/corpus/testset_manifest.json`, `ci/corpus/name_origins.csv` und `backend/tests/test_build_testset_multilingual.py`.
- **Umsetzung:** Dazu kamen `ci/corpus/synth.py` und `backend/tests/test_build_testset.py`; `ci/corpus/name_origins.csv` wurde dagegen nicht angefasst.
- **Begruendung:** (a) `synth.py` ist nach seinem eigenen Kopf das Modul fuer "Kunstpersonen, pruefziffer-gueltige Kennziffern und die Fallen des Testsatzes", und der Plan nennt es in `read_first` als Muster fuer die Pruefziffern. Die Sprachteile der Kennziffern dort hinzuschreiben haelt ein Thema in einem Modul; sie in `build_testset.py` zu legen haette dieses auf ueber 2000 Zeilen gebracht und die Kennziffern von ihren deutschen Geschwistern getrennt. (b) `backend/tests/test_build_testset.py` war an vier Stellen sprachblind (`DOC_ID` und `SOURCE_ID` nur mit `de`, die Manifestregel `language == "de"`, `jobs()` und `target_occupancy()` ohne Sprache) und waere sonst rot geblieben; der Plan verlangt in Task 2 ausdruecklich, dass diese Datei gruen laeuft. Die Pruefung der Zellenbesetzung wurde dabei nicht aufgeweicht, sondern verschaerft: sie prueft jetzt zusaetzlich, dass eine leere Zelle einen Grund nennt, und die Gegenkontrolle dazu (`cell_is_excused` mit leerem Grund, mit halber Besetzung, ohne Eintrag) steht in der neuen Datei. (c) `name_origins.csv` wurde nicht ergaenzt, weil der Plan das nur erlaubt, wo eine Gruppe zu duenn ist, und keine Gruppe zu duenn ist (gemessen, siehe oben).

**5. Das Manifest traegt 380 Zeilen und nicht 400**
- **Wortlaut:** `must_haves.artifacts`: "400 Zeilen, Sprachverteilung 240/80/80".
- **Umsetzung:** 380 Zeilen, Sprachverteilung 240/80/60, und die fehlenden 20 stehen als acht Zellen mit ihrem gemessenen Grund im selben Manifest.
- **Begruendung:** `fra.traineddata` liegt auf diesem Rechner nicht, und weder ein eigenmaechtiger Download noch ein Ausweichen auf ein fremdes Sprachmodell war erlaubt oder richtig. Siehe den eigenen Abschnitt oben; es ist eine Owner-Entscheidung, keine stillschweigende Kuerzung.

**6. Der deutsche Teil wurde nicht neu gebaut**
- **Wortlaut:** Task 1 verlangt eine Regressionsprobe, "dass die 240 deutschen Dokumente bei gleichem Seed byteweise gleich entstehen ... geprüft über den Gold-Vergleich statt über den Hash".
- **Umsetzung:** Genau der Gold-Vergleich, aber ohne die Dateien neu zu schreiben: alle 240 deutschen Entwuerfe entstehen mit dem neuen Code und werden Spanne fuer Spanne gegen `gold.jsonl` des Laufs von 04-09 gehalten. Die 240 Dateien und ihre Hashes bleiben die des Laufs von 04-09, und der bestehende Hash-Test haelt sie weiterhin gegen den Ordner.
- **Begruendung:** Der Plan verbietet im selben Satz, den deutschen Pfad zu aendern, und die byteweise Wiederholbarkeit ist nach Befund 2 von 04-09 ohnehin ausgeschlossen. Ein Neubau haette 14 Minuten gekostet, ohne eine Aussage hinzuzufuegen, die der Gold-Vergleich nicht schon traegt, und haette das gemessene Artefakt von 04-09 ueberschrieben. Dafuer kann ein Lauf jetzt einzelne Sprachen bauen, und die Zeilen der uebrigen werden ausdruecklich uebernommen (`carried_languages` im Manifest, mit Gegenkontrolle im Test).

---

**Total deviations:** 3 auto-fixed (3x Rule 1) plus 3 benannte Abweichungen vom Wortlaut. Kein Punkt des Plans gestrichen; gekuerzt wurde nur, was ohne eine fehlende Datei nicht zu bauen war, und das ist benannt.

## Positive Controls

Jedes Tor dieses Plans hat eine Gegenprobe, die es feuern laesst:

- **Pruefziffern:** je Regel eine veroeffentlichte oder von Hand gerechnete gueltige Zahl **und** dieselbe Zahl mit einer geaenderten Ziffer. Mod 97 zusaetzlich auf einem zweiten Rechenweg (eine Ganzzahl statt Stuecke); die NIR-Schluesselzahl zusaetzlich Ziffer fuer Ziffer nach Horner; die Luhn-Summe des SIRET ein zweites Mal von rechts aufaddiert.
- **NINO:** 400 erzeugte Werte einzeln gegen alle drei Praefixregeln, dazu je ein Gegenfall je Regel und das veroeffentlichte Beispiel, das die Regel abweist.
- **IBAN je Sprache:** ein englisches Dokument zieht gemessen beide Laenderkennungen (GB und IE), ein franzoesisches nur FR, ein deutsches nur DE; die gebrochene IBAN der Falle behaelt ihre Laenderkennung und faellt durch die Pruefung.
- **Wortschatz je Sprache:** ein deutscher Satz wird in einem englischen und in einem franzoesischen Dokument Wort fuer Wort genannt, derselbe Satz in einem deutschen Dokument nur bei seinen Namen; die drei Wortschaetze sind nachweislich verschiedene Mengen (`vorgang` steht nur im deutschen, `annex` nur im englischen, `annexe` nur im franzoesischen).
- **Gegenkontrolle auf deutsche Merkmale:** ein vorbereiteter Satz mit deutscher Steuer-Id, deutschem Aktenzeichen und einer Musterstrasse wird mit allen drei Merkmalen genannt; ein englischer Satz des Erzeugers nicht. Das Muster ist ein anderes als das der Umsetzung: es sucht nicht nach dem, was eingesetzt wurde, sondern nach dem, was ein deutsches Dokument ausmacht.
- **Akzente und Umlaute:** derselbe Text, NFKD-gewaschen und mit `ß` zu `ss`, laesst das Tor rot werden; dazu der Nachweis, dass in den franzoesischen Vorlagen wirklich eine Cedille und mehrere Akzentarten stehen.
- **Sperrliste je Sprache:** aus einem vorbereiteten englischen Satz wird "Lavender Hill Road" gezogen, aus einem franzoesischen "rue de la Paix"; ein Satz ohne Anschrift ergibt die leere Menge, und `blocklist([])` ebenfalls. Gegen die echten Quellen gemessen: keine der je 120 geprueften erfundenen Anschriften trifft die Liste (EN 10 Eintraege, FR 70).
- **Leere Zelle:** `cell_is_excused` nimmt eine leere Zelle mit Grund an und weist eine leere Zelle ohne Grund, eine leere Zelle mit leerem Grund und eine halb besetzte Zelle mit Grund ab.
- **Fehlende Sprachdatei:** mit einem Verzeichnis, das nur `eng.traineddata` traegt, meldet `missing_ocr_data("en")` nichts und `missing_ocr_data("fr")` die Datei mit ihrem Suchpfad, und genau 20 franzoesische Dokumente fallen in blockierte Zellen. Positivkontrolle dazu: mit allen drei Dateien ist keine Zelle blockiert.
- **Zu duenne Quelle:** ein Stempelsatz ergibt eine unbrauchbare Struktur, neun Absaetze eine brauchbare.
- **Uebernahme nicht gebauter Sprachen:** `carried_rows` uebernimmt die deutsche Zeile, wenn der Lauf nur EN und FR baut, und uebernimmt sie NICHT, wenn der Lauf auch Deutsch baut; eine fehlende Datei ergibt die leere Liste.
- **Positivkontrolle je Sprache:** mit vollstaendigem Text gruen, mit einer entfernten Gold-Spanne rot, und der Bericht nennt die Kategorie des Fehlenden, nie den Wert.
- **Der Gang durch den Baum** belegt zuerst, dass er den Erzeuger selbst sieht, bevor er sagt, dass er keines der 380 Dokumente sieht.

## Quality Gates

Im Ordner `backend`:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_build_testset_multilingual.py` (RED, vor der Umsetzung) | **95 failed, 9 passed** |
| `uv run pytest -q tests/test_build_testset_multilingual.py` (GREEN, vor dem Erzeugerlauf) | 92 passed, 13 failed (alle 13 brauchen das Manifest) |
| `uv run pytest -q tests/test_build_testset_multilingual.py tests/test_build_testset.py` | **164 passed** |
| `uv run pytest -q` (volle Suite, **keine Abwahl**) | **3930 passed, 287 skipped, 0 failed** (261 s) |
| `uv run ruff check --no-cache . ../ci` | All checks passed |
| `uv run ruff format --check --no-cache . ../ci` | 246 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | kein Befund |
| `python -I ci/corpus/build_testset.py <outdir> en,fr` | 140 Dokumente, 2 verworfen, 8 Zellen benannt leer, **Exit 3** |

Grundlinie dieses Rechners, selbst gemessen vor dem ersten Commit: **3825 passed, 287 skipped, 0 failed**. 3825 plus die 105 Tests dieses Plans sind genau die 3930. Kein fremder Test ist rot; die zwei Warnungen sind die bekannten `CrossFinding`-Warnungen aus `test_zoo_cross_phase3.py`.

**Zur Grundlinie des Auftrags:** der Auftrag nannte 3826 passed / 116 skipped. Gemessen wurden hier 3825 / 287. Die Zahl der uebersprungenen Tests haengt an der Umgebung (die Marken `container` und `linux` ueberspringen auf diesem Rechner mehr), und der eine Unterschied bei den bestandenen wurde nicht verfolgt: er liegt ausserhalb dieses Plans, und die fuer diesen Plan belastbare Zahl ist der Unterschied von genau 105. Derselbe Befund steht schon in 04-09.

## Known Stubs

Keine. Die vier benannten Grenzen der Belegbarkeit (NIR-Beispiel, SIRET-Beispiel, Postleitzahl- und Rufnummernbereiche) sind keine Platzhalter im Code: jede traegt eine Regel, die laeuft und gemessen ist, und jede steht im Quelltext als offene Messung.

## Offene Messungen (nicht erfunden, nicht vorgetaeuscht)

Vier Angaben liessen sich auf diesem Rechner nicht belegen; jede steht im Quelltext als solche:

1. **Veroeffentlichtes Beispiel zu einer gueltigen NIR.** Zu lesen: eine Veroeffentlichung der CNAV oder des Code de la sécurité sociale mit einer Beispielnummer samt clé. Geht die Regel dort anders, fallen `test_synth_nir_key_is_the_complement_of_the_remainder_modulo_97` und die 60 franzoesischen `SOCIAL_NUMBER`-Spannen muessen neu gebaut werden.
2. **Veroeffentlichtes Beispiel zu einem gueltigen SIRET.** Die Luhn-Regel selbst ist veroeffentlicht und zweifach nachgerechnet; was fehlt, ist eine amtliche Beispielnummer zum Gegenhalten.
3. **Dokumentationsbereich fuer Postleitzahlen.** Benutzt werden `ZZ99 9XX` (Vereinigtes Koenigreich) und `99xxx` (Frankreich), beide mit der Begruendung, dass ZZ kein Postleitbereich der Royal Mail und 99 bei der INSEE der Schluessel fuer das Ausland ist. Ein amtlich veroeffentlichter Dokumentationsbereich liess sich fuer keines der beiden Laender nachschlagen; die Festlegung steht als Projektfestlegung im Modul.
4. **Rufnummernbereiche fuer Dokumentationszwecke.** Benutzt werden `01632 960xxx` (Ofcom) und `01 99 00 xx xx` (ARCEP), wie der Plan sie nennt. Die Verfuegungen der beiden Behoerden liessen sich offline nicht aufrufen; dieselbe offene Messung wie beim deutschen 555er-Block aus 04-09.

## Issues Encountered

- **Eigener Regelverstoss, gemeldet:** eine Befehlskette enthielt versehentlich ein `python - <<'EOF'` als Platzhalter vor einem `sed`. Die Projektregel verbietet `python -` ausnahmslos, und genau wie in 04-08 und 04-09 blieb der Aufruf haengen (Windows-Store-Platzhalter fuer `python`). Der betroffene Hintergrundprozess wurde gezielt beendet (PID 9189, nachgezaehlt: danach lief nur noch der Prozess von 12:44, der nicht aus dieser Sitzung stammt), die `sed`-Zeile lief danach allein und richtig. Die Lehre aus 04-08 ("in einer Befehlskette, die eine Datei mutiert, keinen zweiten Interpreteraufruf unterbringen") ist damit zum zweiten Mal verletzt worden und gehoert in die Projektregeln, nicht nur in eine SUMMARY.
- **Eingriff von aussen, beruecksichtigt:** der Owner hat um 13:15 Uhr acht gestapelte `soffice.bin`-Prozesse beendet. Nachgemessen: zu diesem Zeitpunkt hatte dieser Plan noch keinen Erzeugerlauf gestartet, der Zielordner trug unveraendert die 240 deutschen Dateien von 09:03, und es ging nichts verloren. Die Windows-Luecke, die ein solches Stapeln nicht aufloesen kann, ist in `ci/corpus/build_testset.py` behoben (Abweichung 3); die vier anderen Module mit derselben Luecke stehen in `deferred-items.md`.
- **Die Ausgabe nach cp1252 bricht an vietnamesischen Namen.** Ein Messskript, das eine Kunstperson auf die Konsole schreiben wollte, endete mit `UnicodeEncodeError: 'charmap' codec can't encode character '\u0103'`. Alle weiteren Messungen schreiben ihre Ausgabe als UTF-8 in eine Datei im Kratzverzeichnis. Betrifft nur die Messskripte, nicht den Erzeuger (der schreibt alles mit `encoding="utf-8"`).
- **Nicht angefasst, wie beauftragt:** `backend/pyproject.toml`, `backend/uv.lock`, `ci/corpus/sources.json`, `ci/corpus/sampling.json`, `ci/corpus/names.py`, `ci/corpus/name_origins.csv`, `ci/eval/*`, `.planning/state.json` (untracked, von den gsd-Werkzeugen geschrieben). Kein Docker-Lauf, kein Push, kein Merge, kein Kommentar, kein Download.

## Threat Flags

Keine neue Angriffsflaeche. Die zwei Threats des Plans sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-33 (EN- und FR-Leckraten auf uebersetztem Deutsch gemessen) | eigene Kennziffern mit nachgerechneter Pruefziffer je Sprache, eigene Anschriftenreihenfolge, eigene Amtsbezeichnungen und Aktenzeichen, Struktur aus den Quellen der jeweiligen Sprache (soweit lesbar, sonst benannt selbstverfasst), Wortschatz je Sprache und eine Mustersuche nach deutschen Merkmalen als Gegenkontrolle | `test_no_document_of_another_language_carries_a_german_identifier`, `test_the_search_for_a_german_identifier_finds_one_when_it_is_there`, `test_the_vocabularies_of_two_languages_are_not_the_same_set`, `test_synth_the_address_of_a_language_is_not_the_address_of_another`, `test_synth_the_court_file_number_follows_the_court_system_of_its_language` |
| T-04-34 (zu duenne Zelle je Sprache liefert eine Scheinzahl) | Schwelle 30 je Zelle gemessen (kleinste Zelle 36), jede Zelle gegen ihr Soll gehalten, eine leere Zelle nur mit gemessenem Grund entschuldigt, nie mit einem fremden Sprachmodell gefuellt | `test_every_counted_cell_of_every_language_clears_the_threshold_of_gold_spans`, `test_every_counted_cell_of_the_manifest_is_named_against_the_threshold`, `test_a_blocked_cell_without_a_reason_turns_the_rule_red`, `test_a_missing_ocr_language_blocks_the_scan_cells_and_names_the_file` |

## Next Phase Readiness

- **Plan 04-16** kann das Manifest gegen `development.cells` und `holdout.cells` haengen; `target_occupancy()` liefert die Sollbesetzung aller drei Sprachen und `blocked_cells()` die Begruendung der leeren.
- **Plan 04-17** bekommt `public` und `personal_data` fuer alle 380 Zeilen; keine Zeile traegt `contains`.
- **Plan 04-19** zieht aus dem Holdout-Teil: 72 deutsche, 24 englische und 18 franzoesische Dokumente liegen nach Sprache mal Format besetzt bereit, die sechs fehlenden franzoesischen Holdout-Dokumente sind die Scan-Zelle.
- **Plan 04-22** kann den Grundlauf ueber `gold.jsonl` fahren: 9880 Zeilen, 6840 Gold-Spannen in drei Sprachen, 3040 Fehlalarmziele, jede Spanne mit ihrer Sprache.
- **Phase 14** (Englisch und Franzoesisch auf deutsches Niveau) hat fuer Englisch alle vier Formate und fuer Franzoesisch drei; die vierte haengt an der Owner-Entscheidung oben.
- **Offen und bewusst offen:** der Testsatz liegt nur lokal (`C:/Users/Student/pii-testset`). Wer ihn in CI braucht, baut ihn dort neu; die Hashes des Repos gelten fuer den Lauf, der sie erzeugt hat (Befund 2 von 04-09).

## Self-Check: PASSED

- Alle genannten Dateien liegen im Baum: `ci/corpus/synth.py`, `ci/corpus/build_testset.py`, `ci/corpus/testset_manifest.json`, `backend/tests/test_build_testset_multilingual.py`, `backend/tests/test_build_testset.py`, `deferred-items.md`.
- Alle drei Task-Commits stehen in der Historie, in dieser Reihenfolge: `dca2c41` (RED), `65fa6e1` (GREEN), `5cdc11c` (Erzeugerlauf und Manifest).
- Kein Commit dieses Plans loescht eine Datei (`git show --diff-filter=D` je Commit leer).
- Alle 380 Dateien des Manifests liegen auf der Platte und stimmen in Groesse und sha256 mit ihrer Zeile ueberein (eigener Test ueber jede Zeile, nicht ueber eine Stichprobe).
- Kein `gold.jsonl` und keine pdf-, docx- oder odt-Datei des Erzeugers liegt im Baum.
- Nicht gepusht, nicht gemerged, nichts kommentiert.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-19*
