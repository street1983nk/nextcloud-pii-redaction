---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 09
subsystem: testing
tags: [testsatz, kunstpersonen, pruefziffern, fallen, konstruktionsgold, libreoffice, tesseract, manifest, datenschutz]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "ci/corpus/names.py und name_origins.csv als Namensgrund (04-04); ci/corpus/sources.json als Quellentabelle mit Lizenz, Rechtsgrundlage und personal_data (04-05); ci/corpus/sampling.json als Sollbesetzung je Zelle, Schwellen und Seed (04-08); ci/eval/match.py als Positivkontrolle (04-03); ci/eval/metrics.py als Formpruefung jeder Gold-Spanne (04-03)"
provides:
  - "ci/corpus/synth.py: Kunstpersonen je Namensherkunftsgruppe, vier pruefziffer-gueltige Kennziffern (IBAN Mod 97, Steuer-Id ISO 7064 MOD 11,10, Ausweis ICAO 7-3-1, Versicherungsnummer VKVV), sechs Fallenarten, Sperrliste aus den Quelldokumenten"
  - "ci/corpus/build_testset.py: Erzeuger des deutschen Testsatzes, 240 Dokumente ueber vier Formate und sieben Dokumenttypen, Gold durch Konstruktion, Positivkontrolle mit fremdem Leser, Wortschatz-Tor, Ableitung von public und personal_data je Dokument"
  - "ci/corpus/testset_manifest.json: 240 Zeilen mit sha256, Groesse, Schicht, Quelle, Rechtslage und den ZAHLEN je Kategorie, Namensherkunft und Fallenart, ohne jeden Gold-Wert"
  - "Der gebaute Testsatz selbst: 240 Dateien und gold.jsonl ausserhalb des Baums (PII_TESTSET_DIR, Voreinstellung ../pii-testset)"
affects: [04-12, 04-16, 04-17, 04-19, 04-21, 04-22, 05, 06, 08, 14]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Echtstruktur heisst hier: die Struktur des Quelldokuments in Zahlen, der Fliesstext aus einem geschlossenen Wortschatz dieses Erzeugers; der woertliche Anteil wird gemessen und ist 0,0"
    - "Das Wortschatz-Tor arbeitet vom erzeugten Text rueckwaerts: jedes Wort ist entweder Vorlagenwort oder eingesetzter Kunstwert, alles andere kann nur aus einer Quelle stammen"
    - "Die Positivkontrolle liest die erzeugte Datei mit einem Leser, der sie nicht geschrieben hat und im Produkt nicht schwaerzt (pdfminer.six, zipfile)"
    - "Ein Dokument, dessen Gold nicht wiederzufinden ist, wird verworfen; an seine Stelle tritt ein neues Dokument derselben Zelle, nie eine Nachbesserung des verworfenen"
    - "Byteweise Wiederholbarkeit ist bei LibreOffice ausgeschlossen und wurde gemessen; wiederholbar ist jede gezaehlte Groesse, nicht die Datei"

key-files:
  created:
    - ci/corpus/synth.py
    - ci/corpus/build_testset.py
    - ci/corpus/testset_manifest.json
    - backend/tests/test_build_testset.py
  modified: []

key-decisions:
  - "Der Fliesstext kommt aus einem geschlossenen Wortschatz dieses Erzeugers, nicht aus den Saetzen der Quelle; damit ist verbatim_share gemessene 0,0, kein Satz mit einem echten Namen kann durchrutschen und keine ND-Klausel wird beruehrt"
  - "RTF als Vorlage fuer LibreOffice: HTML kaeme als Writer/Web-Dokument an und kann weder Kopfzeile noch Fussnote tragen, und gerade dort muss Konstruktionsgold stehen (T-04-25)"
  - "Die Scan-PDF entsteht aus einer Vorlage je Seite: der PNG-Export von LibreOffice schreibt gemessen genau die erste Seite, Tesseract baut aus der Bildliste eine mehrseitige durchsuchbare PDF"
  - "Die Pruefziffer der Versicherungsnummer braucht einen ASCII-Anfangsbuchstaben; NFKD loest ein durchgestrichenes D nicht auf, deshalb eine eigene Zuordnungstabelle statt eines Zufallsbuchstabens"

patterns-established:
  - "Jede Pruefziffernregel steht nach Spezifikation im Modul und wird im Test gegen eine von Hand gerechnete Zahl und gegen dieselbe Zahl mit einer geaenderten Ziffer gehalten"
  - "Mod 97 wird in der Gegenprobe in einer einzigen Ganzzahl gerechnet, im Modul in Stuecken: zwei Wege, ein Ergebnis"

# REL-01 traegt dieser Plan mit, abgehakt ist es nicht: die Pruefung
# `requirements ready-ids` meldet REL-01 als blocked, weil Geschwisterplaene
# derselben Phase dasselbe Requirement tragen. Nichts wurde abgehakt.
requirements-carried: [REL-01]
requirements-completed: []

# Metrics
duration: ~4h
completed: 2026-12-19
status: complete
actuals:
  tokens: 88893
  tasks: 3
  commits: 4
plan_head_before: a07d9d9409d436cb860eb525bebd8a23cf4b7e0e
plan_head_after: 693fc2192ade90418ca2fcc290141d23fcbd97c8
---

# Phase 4 Plan 09: Testsatz, Leck-Zoo und Eval-Harness Summary

**Der deutsche Teil des Testsatzes steht: 240 Dokumente ueber vier Formate und sieben Dokumenttypen, 4320 Gold-Spannen durch Konstruktion, jede einzelne nach dem Schreiben in der fertigen Datei wiedergefunden, und im Repo liegt davon nichts ausser Zahlen und Hashes.**

## Performance

- **Duration:** rund 4 Stunden
- **Tasks:** 3 (Task 1 als TDD mit RED- und GREEN-Tor, Task 2 und Task 3 als eigene Commits)
- **Files created:** 4
- **Neue Tests:** 59 (gemessen: 4019 eingesammelte Tests ohne die Dateien dieses Plans, 4080 mit ihnen; die 2 ueber 59 hinaus sind die parametrisierten Faelle von `test_offline.py` ueber die zwei neuen ci-Module)
- **`actuals.tokens` im Kopf dieser Datei:** 88893, gerechnet als Zeichen durch vier ueber die vier erzeugten Dateien. Davon entfallen rund 61000 auf `ci/corpus/testset_manifest.json`, also auf erzeugte Daten und nicht auf geschriebenen Text; die Zahl steht trotzdem ungekuerzt da, weil sie sonst mit einer anderen Elle gemessen waere als jede Schaetzung, die sie kalibrieren soll

## Accomplishments

- **`ci/corpus/synth.py` (600 Zeilen).** Kunstpersonen je Namensherkunftsgruppe aus `names.py`, vier Kennziffern mit echter Pruefziffer, sechs Fallenarten, Sperrliste aus den Quelldokumenten. Gezogen wird nie mit dem Zufallsmodul, sondern ueber einen blake2b-Abzug ueber Seed und Wert: derselbe Seed gibt in jeder Python-Fassung dieselbe Person.
- **`ci/corpus/build_testset.py` (1237 Zeilen).** Der Erzeuger. Er liest je Quelle die Struktur (Absaetze, mittlere Laenge, Tabelle, Fussnote, Anlagenverzeichnis), baut daraus einen Textbaum mit eingesetzten Kunstpersonen und eingestreuten Fallen, schreibt je Format eine RTF-Vorlage, laesst LibreOffice beziehungsweise Tesseract die Datei schreiben, liest sie mit einem fremden Leser zurueck und findet jede Gold-Spanne wieder, bevor eine Manifestzeile entsteht.
- **240 Dokumente gebaut, zweimal, mit demselben Ergebnis.** 168 im Entwicklungsteil (4 Formate mal 7 Dokumenttypen mal 6), 72 im Holdout (4 Formate mal 18), 60 je Format, 4320 Gold-Spannen, 1920 Fehlalarmziele, 29,5 MB, Laufzeit 14,1 beziehungsweise 14,7 Minuten.
- **Je Dokument 18 Gold-Spannen**, Untergrenze der Schichtung ist 15. Je gezaehlter Zelle 108 (Entwicklungsteil) beziehungsweise 324 (Holdout) Gold-Spannen, Schwelle ist 30. Die Mindestbesetzung der Namensherkunft ist mit Abstand erfuellt: 411 bis 634 Gold-Spannen und 113 bis 152 verschiedene Kunstpersonen je Gruppe, gefordert sind je 30.
- **Gold steht auch dort, wo es sonst fehlen wuerde (T-04-25):** in der Kopfzeile (Nachname der Antragstellerin), in der Fussnote (voller Name einer dritten Person), im Anlagenverzeichnis (Initial der zweiten und Nachname der dritten Person) und in der Tabelle (Ausweisnummer und voller Name). Ein eigener Test zaehlt je Blockart nach, dass dort wirklich Gold steht.
- **Im Repo liegt nichts vom Testsatz ausser Zahlen.** Kein pdf, docx oder odt unter `ci/corpus/` oder sonst im Baum, kein `gold.jsonl` im Baum, und jede Manifestzeile haelt eine geschlossene Form: Zahlen, Flaggen, Hashes und Woerter aus geschlossenen Listen, sonst nichts.

## Task Commits

1. **Task 1 RED: die Tests zuerst** - `b220966` (`test(04-09)`, 26 failed / 0 passed)
2. **Task 1 GREEN: Kunstpersonen, Pruefziffern, Fallen** - `6e818f6` (`feat(04-09)`, 26 passed)
3. **Task 2: Erzeuger und Manifest** - `8b7c6da` (`feat(04-09)`, `ci/corpus/build_testset.py`, `ci/corpus/testset_manifest.json`, dazu die Fehlerbehebung in `ci/corpus/synth.py`)
4. **Task 3: Tore um den Testsatz** - `693fc21` (`test(04-09)`, 59 passed)

**Plan metadata:** diese SUMMARY plus `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` als eigener docs-Commit.

## Files Created/Modified

- `ci/corpus/synth.py` - Kunstpersonen, vier Pruefziffernregeln, sechs Fallenarten, Sperrliste, ASCII-Anfangsbuchstabe
- `ci/corpus/build_testset.py` - Strukturleser, Textbaum, RTF-Vorlage, LibreOffice- und Tesseract-Aufruf, Positivkontrolle, Wortschatz-Tor, Manifest
- `ci/corpus/testset_manifest.json` - 240 Zeilen, 10809 Zeilen Text, 243 kB, kein Gold-Wert
- `backend/tests/test_build_testset.py` - 59 Tests: 29 zu den Kunstpersonen und Kennziffern, 16 zum Erzeuger, 14 zu den Toren um den Testsatz

## Die vier Pruefziffern: was belegt ist und was nicht

| Regel | Spezifikation | Beleg im Test | Konfidenz |
|---|---|---|---|
| IBAN | ISO 13616 mit ISO 7064 MOD 97-10 | `DE89370400440532013000` wird als gueltig erkannt, dieselbe Nummer mit einer geaenderten Ziffer nicht; die Gegenprobe rechnet die ganze Umstellung in einer einzigen Ganzzahl statt in Stuecken wie das Modul | HIGH (veroeffentlichtes Beispiel reproduziert) |
| Steuer-Identifikationsnummer | ISO 7064 MOD 11,10 plus die deutsche Wiederholungsregel | `36574261809` geht auf, die Rechnung steht Schritt fuer Schritt im Test; zwei verschiedene doppelte Ziffern und drei gleiche in Folge lassen die Pruefung fallen | HIGH (veroeffentlichtes Beispiel reproduziert) |
| Ausweisnummer | ICAO 9303, Gewichte 7-3-1 im Wechsel je Block | `T22000129` ergibt die Pruefziffer 3, also `T220001293`; die Summe 233 steht mit allen neun Summanden im Test | HIGH (veroeffentlichtes Beispiel reproduziert) |
| Rentenversicherungsnummer | VKVV: Buchstabe als zweistellige Ordnungszahl, Gewichte 2 1 2 5 7 1 2 1 2 1 2 1, Quersumme je Produkt, Summe modulo 10 | `65170839J50` ergibt 4; die zwoelf Produkte und ihre Quersummen stehen einzeln im Test | **MEDIUM**: die Regel ist nach Spezifikation gebaut und von Hand nachgerechnet, aber ein **veroeffentlichtes gueltiges Beispiel** zum Gegenhalten liess sich offline nicht beschaffen. Offene Messung, siehe unten |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Ein Nachname mit einem durchgestrichenen D liess den ersten Lauf abbrechen**
- **Found during:** Task 2, erster vollstaendiger Lauf nach 82 Dokumenten
- **Issue:** Die Versicherungsnummer traegt an ihrem neunten Platz den Anfangsbuchstaben des Geburtsnamens, und die VKVV kennt dort nur A bis Z. `fold()` nimmt NFKD und wirft kombinierende Marken weg, aber ein durchgestrichenes D (U+0110, Anfang eines vietnamesischen Nachnamens der Namenstabelle) zerfaellt nicht: der Strich gehoert zum Zeichen. Der Lauf endete mit `Refused`.
- **Fix:** `ascii_initial()` mit einer Zuordnungstabelle fuer genau die Buchstaben, die NFKD stehen laesst (Đ, Ð, Ø, Ł, Þ, Æ, Œ, Ħ, Ŧ, Ɖ, Ɨ, Ʉ). Dazu ein Rueckfall fuer eine E-Mail, von der nach der ASCII-Waesche nichts uebrig bliebe.
- **Files modified:** `ci/corpus/synth.py`, `backend/tests/test_build_testset.py`
- **Verification:** nicht an einer Stichprobe, sondern an **jedem** Namen der Tabelle: `test_synth_every_person_of_the_table_yields_an_insurance_number` zieht fuer jede Zeile der Namenstabelle eine Versicherungsnummer und prueft sie; `test_synth_no_email_of_the_table_comes_out_without_a_local_part` dasselbe fuer die E-Mail. Gegenkontrolle: `ascii_initial("...")` wirft `Refused`.
- **Committed in:** `8b7c6da`

**2. [Rule 1 - Bug] Die Gesamtzeile nannte Zeilen und schrieb Spannen**
- **Found during:** Task 2, nach dem ersten erfolgreichen Lauf, beim Nachzaehlen der Zahlen fuer diese SUMMARY
- **Issue:** `TESTSET-TOTAL ... spans=6240` zaehlte die Zeilen von `gold.jsonl`, und die tragen Gold-Spannen **und** Fehlalarmziele. Die echte Spannenzahl ist 4320. Eine Zahl, die wie das eine aussieht und das andere ist, wandert sonst als Spannenzahl weiter.
- **Fix:** Die Zeile nennt jetzt `spans=4320 zones=1920 lines=6240`, drei getrennte Zahlen statt einer Summe.
- **Files modified:** `ci/corpus/build_testset.py`
- **Verification:** zweiter vollstaendiger Lauf, `TESTSET-TOTAL documents=240 discarded=4 spans=4320 zones=1920 lines=6240 ms=880287`; das Manifest nennt unabhaengig davon `gold_spans: 4320`, und `test_the_gold_standard_beside_the_documents_names_every_document_of_the_manifest` haelt beide Zahlen gegeneinander.
- **Committed in:** `8b7c6da`

**3. [Rule 2 - fehlende kritische Absicherung] Eine verworfene Datei haette die Zelle unter ihre Sollbesetzung fallen lassen**
- **Found during:** Task 2, erster Lauf, dritte Scan-Datei
- **Issue:** Der Plan sagt, ein Dokument ohne wiederauffindbares Gold werde verworfen und nicht nachgebessert. Er sagt zugleich, eine Abweichung von der Sollbesetzung breche den Lauf ab. Beides zusammen heisst: an die Stelle des verworfenen Dokuments muss ein **neues** treten, sonst steht die Zelle leer.
- **Fix:** `ATTEMPTS` zieht fuer dieselbe Zelle bis zu fuenf verschiedene Dokumente (anderer Seed, nicht dasselbe Dokument repariert). Das verworfene bleibt verworfen, seine Datei wird geloescht. Die Manifestzeile traegt `attempts`, damit jede Nachziehung sichtbar bleibt statt verschwiegen zu werden.
- **Files modified:** `ci/corpus/build_testset.py`
- **Verification:** gemessen 236 Dokumente mit `attempts: 1` und 4 mit `attempts: 2`, in beiden Laeufen dieselben vier.
- **Committed in:** `8b7c6da`

### Abweichungen vom Wortlaut des Plans

**4. Der Fliesstext kommt aus einem geschlossenen Wortschatz, nicht aus den Saetzen der Quelle**
- **Wortlaut:** Der Plan sagt "Der Fließtext entsteht aus der Struktur des Quelldokuments" und verlangt zugleich, dass der Erzeuger "jede übernommene Zeile gegen die Namensliste der Quelle" prueft.
- **Umsetzung:** Es wird keine Zeile uebernommen. Die Quelle liefert Zahlen ueber ihren Aufbau, die Saetze schreibt der Erzeuger aus seinen eigenen Vorlagen. Damit ist `verbatim_share` gemessene 0,0 fuer alle 240 Dokumente, und die Namenspruefung wird durch ein staerkeres Tor ersetzt: **jedes Wort** eines erzeugten Dokuments muss entweder in einer Vorlage dieses Moduls stehen oder ein eingesetzter Kunstwert sein. Alles andere kann nur aus einer Quelle stammen und bricht den Lauf ab.
- **Begruendung:** Eine "Namensliste der Quelle" gaebe es nur, wenn ein Erkenner sie erst aus der Quelle zoege, und genau diesen Erkenner soll der Testsatz messen: das waere die Pruefung mit dem Muster der Umsetzung. Das Wortschatz-Tor ist entscheidbar, arbeitet vom Ergebnis rueckwaerts und faellt auch bei einem Satz, der gar keinen Namen traegt. Gegenkontrolle: `test_the_vocabulary_gate_names_a_word_that_stands_in_no_template` schmuggelt "Sönke Hinrichsen aus Flintbek" ein, und das Tor nennt beide Namen.
- **Preis, benannt statt glattgezogen:** "Wortwahl uebernehmen" aus Muster 10 der Phasenrecherche leistet dieser Erzeuger nicht. Der Satzbau der Vorlagen ist behoerdennah, aber er ist unserer. Fuer die Zellen ohne oeffentliche Quelle (36 Dokumente vom Typ `ratsvorlage`) ruht ohnehin schon die Struktur auf Selbstverfasstem, wie 04-08 gezaehlt hat; fuer die uebrigen 204 ruht die Struktur auf einer echten Quelle und die Wortwahl nicht.

**5. Zur Pruefziffer der Versicherungsnummer fehlt das veroeffentlichte Gegenbeispiel**
- **Wortlaut:** "werden hier nach Spezifikation nachgebaut und gegen von Hand gerechnete Beispiele geprueft".
- **Umsetzung:** Nachgebaut und von Hand gerechnet ist sie, mit allen zwoelf Produkten und Quersummen im Test. Was fehlt, ist ein **veroeffentlichtes gueltiges Beispiel** als zweite Quelle, wie es bei IBAN, Steuer-Id und Ausweisnummer vorliegt. Ohne Netzzugang liess es sich nicht beschaffen, und aus dem Spike abschreiben verbietet der Plan.
- **Folge:** Steht als offene Messung unten. Bis dahin ist die Regel MEDIUM, nicht HIGH.

**6. Die Rufnummer liegt im 555er-Block, nicht in einem amtlichen Dokumentationsbereich**
- **Wortlaut:** "jede Telefonnummer liegt im Bereich fuer Dokumentationszwecke".
- **Umsetzung:** Jede Nummer haelt `PHONE_SHAPE` (`0\d{4} 555\d{4}`) und traegt den 555er-Block, den `ci/make_fixtures.py` in diesem Projekt schon gesetzt hat. Ein amtlich veroeffentlichter deutscher Dokumentationsblock liess sich offline nicht nachschlagen; die Festlegung steht deshalb als Projektfestlegung im Modul und nicht als Behauptung ueber die Bundesnetzagentur.
- **Folge:** Offene Messung unten.

---

**Total deviations:** 3 auto-fixed (2x Rule 1, 1x Rule 2) plus 3 benannte Abweichungen vom Wortlaut. Kein Punkt des Plans gestrichen, kein Umfang gekuerzt.

## Zahlenlage: was gemessen wurde

Alles hier ist gezaehlt, nicht geschaetzt; die Quelle ist `ci/corpus/testset_manifest.json` und `gold.jsonl` des zweiten Laufs.

| Groesse | Gemessen | Soll |
|---|---|---|
| Dokumente | 240 | 240 (`sampling.json per_language.de`) |
| Entwicklungsteil / Holdout | 168 / 72 | 168 / 72 |
| Je Format | 60 / 60 / 60 / 60 | 60 je Format |
| Gezaehlte Zellen | 32 (28 Entwicklungsteil, 4 Holdout) | 32 |
| Besetzung je Zelle | 6 (Entwicklungsteil), 18 (Holdout) | 6 / 18 |
| Gold-Spannen gesamt | 4320 | - |
| Gold-Spannen je Dokument | 18, alle 240 | mindestens 15 |
| Gold-Spannen je gezaehlter Zelle | 108 / 324 | mindestens 30 |
| Gold-Spannen je Namensherkunft | 411 (ar_latin) bis 634 (ru_latin) | mindestens 30 |
| Verschiedene Kunstpersonen je Herkunft | 113 (vi) bis 152 (ru_latin) | mindestens 30 |
| Fehlalarmziele | 1920, je Dokument 8 ueber 6 Fallenarten | alle 6 Arten |
| `personal_data` | 240 mal `none`, 0 mal `contains` | nie `contains` |
| `verbatim_share` | 240 mal 0,0 | - |
| `public` | 240 mal wahr | nach der Regel abgeleitet |
| `derivative_may_be_published` | 144 mal falsch, 96 mal wahr | aus der Quelle uebernommen |
| `structure_source` | 204 mal `real`, 36 mal `self_written` | 36 entspricht dem fehlenden `ratsvorlage` (04-08) |
| Benutzte Quellen | 18 (17 echte deutsche plus eine selbstverfasste) | 17 deutsche Quellen in `sources.json` |
| Laufzeit | 14,1 min (Lauf 1), 14,7 min (Lauf 2) | - |
| Groesse ausserhalb des Baums | 29,5 MB | - |

**Vier Befunde, gemeldet statt glattgezogen:**

1. **Die Texterkennung verliert reproduzierbar dieselben vier Dokumente.** 4 von 64 Scan-Versuchen bestehen die Positivkontrolle nicht, das sind 6,3 Prozent; die drei anderen Formate verlieren nichts (0 von 184). In **beiden** vollstaendigen Laeufen waren es dieselben vier Dokumente mit denselben fehlenden Kategorien: `de-dev-pdf_scan-bescheid-02` (SOCIAL_NUMBER), `de-dev-pdf_scan-urteil-02` (PERSON), `de-dev-pdf_scan-buergerbrief-05` (SOCIAL_NUMBER), `de-hol-pdf_scan-ratsvorlage-11` (PERSON und SOCIAL_NUMBER). Die Versicherungsnummer ist die fragilste Kategorie: zwoelf Zeichen aus Ziffern und einem Buchstaben, ohne Wortzusammenhang, an dem Tesseract sich halten koennte. Das ist kein Fehler des Erzeugers, sondern eine Eigenschaft der Scan-Strecke, und sie ist jetzt gemessen statt vermutet. Fuer Phase 8 heisst das: die Leckrate von `pdf_scan` wird von der Texterkennung mitbestimmt, nicht nur vom Erkenner.
2. **Byteweise Wiederholbarkeit gibt es nicht, jede gezaehlte Groesse schon.** Zwei vollstaendige Laeufe nebeneinander gelegt: **0 von 240** Dateien sind byteweise gleich, 195 von 240 haben dieselbe Groesse, und **kein einziges** gezaehltes Feld des Manifests weicht ab (Teil, Format, Dokumenttyp, Quelle, Strukturherkunft, Rechtsflagge, `verbatim_share`, `personal_data`, `public`, Gold-Zaehlung, Herkunftsverteilung, Fallenzaehlung, `attempts`). LibreOffice und Tesseract stempeln eine Entstehungszeit in jede Datei. Das deckt sich mit der Phasenrecherche ("eine byteweise Wiederholung ist ausgeschlossen") und hat eine Folge, die im Test steht: der sha256 des Manifests gilt fuer den Lauf, der das Manifest geschrieben hat. Wer neu baut, schreibt das Manifest neu; schlaegt `test_the_files_outside_the_tree_match_their_recorded_size_and_hash` fehl, stammen Ordner und Manifest aus zwei Laeufen.
3. **Der Vorrat an Strassen und Orten ist klein.** Gemessen ueber alle 4320 Gold-Spannen: 48 verschiedene Strassennamen (8 Stammsilben mal 6 Grundwoerter) und 64 verschiedene Orte, gegen 1013 verschiedene Personennamen, 240 verschiedene IBAN, Steuer-Ids, Ausweis- und Versicherungsnummern. Der Vorrat ist damit vollstaendig ausgeschoepft, nicht etwa ungleich gezogen. Fuer die Messung mit vortrainierten Fremdmodellen ist das unkritisch (sie kennen unsere Bausteine nicht), fuer eine spaetere eigene Regel oder ein Feintuning waere es eine Luecke. Aufgeschrieben, nicht behoben: Plan 04-12 baut mit demselben Erzeuger EN und FR und koennte den Vorrat dort mitziehen.
4. **Der Erzeuger liest den Quelltext je Dokument neu.** `_source_of` holt den Text der Quelle fuer jedes der 240 Dokumente erneut durch pdfminer, obwohl `structures()` ihn am Anfang schon einmal gelesen hat. Das ist der groesste Einzelposten der Laufzeit (die reine Wandlung misst 1,7 bis 2,3 Sekunden je Datei, ein Dokument braucht aber 3 bis 5 Sekunden; nur die Scans liegen mit 5 bis 8 Sekunden darueber). Ein Zwischenspeicher wuerde das beheben. **Nicht behoben**, weil es den Umfang des Plans ausweiten wuerde und die Richtigkeit nicht beruehrt.

## Positive Controls

Jedes Tor dieses Plans hat eine Gegenprobe, die es feuern laesst:

- **Pruefziffern:** je Regel eine veroeffentlichte oder von Hand gerechnete gueltige Zahl **und** dieselbe Zahl mit einer geaenderten Ziffer. Mod 97 zusaetzlich auf einem zweiten Rechenweg (eine Ganzzahl statt Stuecke). Die Wiederholungsregel der Steuer-Id faellt an zwei verschiedenen doppelten Ziffern und an drei gleichen in Folge.
- **Sperrliste:** gezogen aus den 17 echten deutschen Quelldokumenten, nicht aus diesem Modul; gemessen 12 Eintraege, darunter drei echte Strassen und vier echte Staedte. Gegenprobe mit einem vorbereiteten Satz ("Lindenallee 4, 24103 Kiel") findet Strasse und Ort, ein Satz ohne beides ergibt die leere Menge. Keine der 119 geprueften erfundenen Anschriften trifft die Liste; eine Anschrift, die sie traefe, wird abgewiesen und nicht nachgebessert.
- **Wortschatz-Tor:** "Sönke Hinrichsen aus Flintbek" wird genannt, ein vollstaendiges erzeugtes Dokument mit seinen eingesetzten Werten nicht. Dazu der Nachweis, dass der Wortschatz aus den Vorlagen gebaut wird und nicht aus der Ausgabe: `hinrichsen` steht nicht darin, `vorgang` schon.
- **Positivkontrolle:** mit vollstaendigem Text gruen, mit einer entfernten Gold-Spanne rot, und der Bericht nennt die **Kategorie** des Fehlenden, nie den Wert.
- **Manifest-Tor:** ein geschmuggelter Schluessel (`gold_text`), ein Name im Quellenfeld, ein Name als Schluessel der Kategoriezaehlung und ein fehlender Pflichtschluessel lassen das Tor jeweils rot werden.
- **Verzeichnisdurchgang:** der Gang durch den Baum belegt zuerst, dass er den Erzeuger selbst sieht, bevor er sagt, dass er kein erzeugtes Dokument sieht; dazu eine eigene Gegenprobe, die eine Datei mit einem Manifestnamen in ein Testverzeichnis legt und sie finden muss.
- **Ableitung von `public`:** fuenf Faelle von Hand nachgerechnet, darunter zwei, die falsch sein muessen (`contains` ist nie oeffentlich, auch nicht mit erlaubter Bearbeitung).
- **Profil-Loeschung (T-04-26):** ein Loeschen, das stillschweigend nichts tut, laesst den Lauf abbrechen.
- **Leere Menge:** `blocklist([])` ist leer, und ein Dokument ohne fremdes Wort ergibt die leere Befundliste, kein stillschweigendes Gruen.

## Offene Messungen (nicht erfunden, nicht vorgetaeuscht)

Zwei Angaben liessen sich auf diesem Rechner nicht belegen. Beide stehen im Quelltext als solche und sind hier mit der Zeile aufgefuehrt, die sie schliesst:

1. **Veroeffentlichtes Beispiel zur VKVV-Pruefziffer.** Zu pruefen ist, dass `social_check("65170839J50") == "4"` mit einer amtlichen oder literaturbelegten Versicherungsnummer uebereinstimmt. Zu lesen: Anlage 1 zur Versicherungsnummern-, Kontoführungs- und Versicherungsverlaufsverordnung (VKVV), Abschnitt zur Pruefziffer, oder eine Veroeffentlichung der Deutschen Rentenversicherung mit einer Beispielnummer. Geht die Regel dort anders, fallen `test_synth_social_number_follows_the_vkvv_rule` und `test_synth_social_number_is_built_to_the_format_of_the_rule`, und der Testsatz muss neu gebaut werden (die Kategorie `SOCIAL_NUMBER` traegt 240 Gold-Spannen).
2. **Amtlicher Dokumentationsbereich fuer Rufnummern.** Zu pruefen ist, ob die Bundesnetzagentur einen Nummernblock fuer Dokumentation und Drehbuecher veroeffentlicht und wie er lautet. Zu lesen: Amtsblattverfuegungen der Bundesnetzagentur zur Nummernverwaltung. Gibt es einen, wandert er nach `DOCUMENTATION_BLOCK` und `PHONE_SHAPE` in `ci/corpus/synth.py`, und `test_synth_every_phone_number_lies_in_the_documentation_range` haelt ihn fest. Bis dahin gilt die Projektfestlegung aus `ci/make_fixtures.py`.

## Issues Encountered

- **Eigener Regelverstoss, gemeldet:** ein `python - <<EOF`-Platzhalteraufruf ging in einer Zwischenpruefung ab. Die Projektregel verbietet `python -` ausnahmslos. Der Aufruf hat nichts ausgefuehrt (leeres Dokument), blieb aber als Hintergrundaufruf haengen, vermutlich am Windows-Store-Platzhalter fuer `python`. Alle weiteren Pruefungen liefen als Skriptdatei im Kratzverzeichnis und wurden per Pfad aufgerufen.
- **Zwei Werkzeuge liegen auf diesem Rechner woanders als im Bild.** LibreOffice unter `C:/Program Files/LibreOffice/program/soffice.exe` und Tesseract unter `C:/Program Files/Tesseract-OCR/tesseract.exe`; die deutsche Sprachdatei liegt in `C:/Users/Student/tessdata`, die Konfigurationsdateien von Tesseract dagegen neben dem Binary. Fuer den Lauf wurde ein zusammengesetztes `tessdata`-Verzeichnis im Kratzverzeichnis angelegt und ueber `PII_TESSDATA_DIR` uebergeben. Im Bild loest das Debian-Paket `tesseract-ocr-deu` dasselbe ohne Zusammensetzen; der Erzeuger liest die drei Pfade aus `PII_SOFFICE`, `PII_TESSERACT` und `PII_TESSDATA_DIR` und faellt sonst auf die Pfade des Bildes zurueck.
- **Die Zahl der eingesammelten Tests passt nicht zur Zahl aus Quick 261219-9aj.** Ohne die Dateien dieses Plans sammelt die Suite auf diesem Rechner 4019 Tests ein, die SUMMARY von 9aj nennt 3733 bestandene plus 116 uebersprungene, also 3849. Gemessen und damit ausgeschlossen: an den geholten Quellen und am gebauten Testsatz liegt es nicht (mit und ohne die beiden Ordner sammelt die Suite dieselben 4080 Tests ein). Die Ursache liegt ausserhalb dieses Plans und wurde nicht verfolgt. Der fuer diesen Plan belastbare Satz ist der Unterschied: **4080 minus 4019 gleich 61**, und das sind meine 59 plus die zwei parametrisierten Faelle ueber die neuen ci-Module.
- **Zwei Schritte des Abschlusses haben abgelehnt, beide aus Gruenden ausserhalb dieses Plans.** (1) `state update-progress` hat den Fortschrittsbalken nicht angefasst: `STATE.md` nennt den Meilenstein "v1.0", `ROADMAP.md` fuehrt ueberhaupt keine Meilenstein-Ueberschriften. Das ist ein vorbestehender Zustand der Planungsdateien, nicht eine Folge dieses Plans, und wurde nicht behoben (kein Ausweiten des Umfangs). (2) `requirements ready-ids` meldet REL-01 als `blocked`, weil Geschwisterplaene derselben Phase dasselbe Requirement tragen; es wurde deshalb **nicht** abgehakt, und `REQUIREMENTS.md` bleibt unveraendert. Beides ist richtiges Verhalten der Tore, kein Fehler.
- **Nicht angefasst, wie beauftragt:** `backend/pyproject.toml`, `backend/uv.lock`, `ci/corpus/sources.json`, `ci/corpus/sampling.json`, `ci/corpus/names.py`, `ci/corpus/name_origins.csv`, `ci/eval/*`. Kein Docker-Lauf, kein Push, kein Merge, kein Kommentar.

## Quality Gates

Im Ordner `backend`:

| Tor | Ergebnis |
|---|---|
| `pytest -q tests/test_build_testset.py -k synth -x` (RED, vor der Umsetzung) | 26 failed, 0 passed |
| `pytest -q tests/test_build_testset.py -k synth -x` (GREEN) | 26 passed, dann 29 passed nach der Fehlerbehebung |
| `pytest -q tests/test_build_testset.py` | 59 passed |
| `pytest -q` (volle Suite, **keine Abwahl**) | **3794 passed, 286 skipped, 0 failed** (237 s) |
| `ruff check --no-cache . ../ci` | All checks passed |
| `ruff format --check --no-cache . ../ci` | 242 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `vulture` | kein Befund |
| `python -I ci/corpus/build_testset.py` (Lauf 1) | 240 Dokumente, 4 verworfen, exit 0 |
| `python -I ci/corpus/build_testset.py` (Lauf 2) | 240 Dokumente, 4 verworfen, exit 0, jedes gezaehlte Feld gleich |

Kein fremder Test ist rot. Die zwei Warnungen der Vollsuite sind die bekannten `CrossFinding`-Warnungen aus `test_zoo_cross_phase3.py` und stammen nicht aus diesem Plan.

## Known Stubs

Keine. Die zwei offenen Messungen oben sind keine Platzhalter im Code, sondern benannte Grenzen der Belegbarkeit auf diesem Rechner; beide tragen eine Regel, die laeuft und gemessen ist, und beide sind im Quelltext als solche vermerkt.

## Threat Flags

Keine neue Angriffsflaeche. Die vier Threats des Plans sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-23 (echter Name aus einer Quelle im Testsatz) | kein Satz wird uebernommen, `verbatim_share` gemessene 0,0; das Wortschatz-Tor nennt jedes Wort, das weder Vorlage noch Kunstwert ist, und bricht den Lauf ab | `test_the_vocabulary_gate_names_a_word_that_stands_in_no_template`, `test_the_vocabulary_gate_is_built_from_the_templates_and_not_from_the_output`, `test_the_verbatim_share_is_measured_and_not_assumed` |
| T-04-24 (bearbeitete Fassung eines ND-Dokuments im Repo) | Ablage ausserhalb des Baums, Ablage im Baum wird abgewiesen, Verzeichnisdurchgang mit Positivkontrolle, Manifest in geschlossener Form ohne Gold-Wert | `test_no_file_of_the_generator_lies_anywhere_in_the_tree`, `test_the_search_for_a_processed_document_does_find_one`, `test_the_gold_standard_is_not_in_the_tree`, `test_a_manifest_line_with_a_gold_text_turns_the_gate_red` |
| T-04-25 (unvollstaendiges Konstruktionsgold) | Gold auch in Kopfzeile, Fussnote, Tabelle und Anlagenverzeichnis, je Blockart nachgezaehlt | `test_the_text_tree_carries_gold_in_the_header_the_footnote_and_the_attachment_list` |
| T-04-26 (Reste im LibreOffice-Profil) | Profil je Aufruf in tmp, Loeschen nach jedem Aufruf, Loeschen geprueft, Lauf bricht sonst ab | `test_a_profile_that_cannot_be_removed_ends_the_run` |

## Next Phase Readiness

- **Plan 04-12** baut EN und FR mit demselben Erzeuger. Was dort zu tun bleibt: `HEADINGS`, `OPENINGS`, `BODY_TEMPLATES`, `FILLER_TEMPLATES` und die Kopf-, Fussnoten- und Anlagenvorlagen je Sprache, die Sprache als Parameter statt der Konstanten `LANGUAGE`, die OCR-Sprache je Dokument und die Quellen der jeweiligen Sprache. Die Schichtung, das Manifest, beide Tore und die Positivkontrolle tragen bereits.
- **Plan 04-16** kann das Manifest gegen `development.cells` und `holdout.cells` haengen; `target_occupancy()` liefert die Sollbesetzung je gezaehlter Zelle fertig.
- **Plan 04-17** bekommt mit `public` und `personal_data` je Dokument genau die zwei Felder, die das Tor vor den zwei fremden APIs braucht, und mit `source_id`, `derivative_may_be_published` und `verbatim_share` die Rechnung dazu.
- **Plan 04-19** zieht aus dem Holdout-Teil des Manifests; die 72 Holdout-Dokumente liegen nach Sprache mal Format besetzt bereit.
- **Plan 04-22** kann den Grundlauf ueber `gold.jsonl` fahren; die Zeilen tragen bereits jedes Feld von `metrics.Span` und zusaetzlich die Fehlalarmziele mit `target`.
- **Offen und bewusst offen:** der Testsatz liegt nur lokal (`C:/Users/Student/pii-testset`). Wer ihn in CI braucht, baut ihn dort neu und schreibt das Manifest dabei neu; die Hashes des Repos gelten fuer den Lauf, der sie erzeugt hat (Befund 2).

## Self-Check: PASSED

- Alle vier Dateien liegen im Baum: `ci/corpus/synth.py`, `ci/corpus/build_testset.py`, `ci/corpus/testset_manifest.json`, `backend/tests/test_build_testset.py`.
- Alle vier Commits stehen in der Historie, in dieser Reihenfolge: `b220966` (RED), `6e818f6` (GREEN), `8b7c6da` (Task 2), `693fc21` (Task 3).
- Kein Commit dieses Plans loescht eine Datei (`git show --diff-filter=D` je Commit leer).
- Kein Commit nennt eine Datei ausserhalb der `files_modified` des Plans.
- Kein `gold.jsonl` und keine pdf-, docx- oder odt-Datei des Erzeugers liegt im Baum (gemessen mit `find`, zusaetzlich zu den beiden Tests).
- Nicht gepusht, nicht gemerged, nichts kommentiert.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-19*
