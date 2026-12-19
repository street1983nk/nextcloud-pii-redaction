# AR-q8v-01: der Anker nennt die Elementnummer statt des Pfades

Quick 261219-4j6, gemessen und gebaut am 19.12.2026. Diese Datei haelt den ganzen Vorgang fest:
die Messung, die den Ersatz traegt, die Entscheidung, die Begruendung des Versionsfeldes und die
Zahlen vorher und nachher. Alle Zahlen hier sind gemessen, keine ist geschaetzt.

## 1. Der Befund, unveraendert

libxml2 zaehlt einen Pfadschritt je PRAEFIX, XPath waehlt je NAMENSRAUM-URI. Bei

    <a:root xmlns:a="U" xmlns:a2="U"><a:x n="1"/><a2:x n="2"/><a:x n="3"/></a:root>

schreibt lxml fuer das dritte Kind `/a:root/a:x[2]`. Dieser Pfad loest auf GENAU EINEN Treffer auf,
naemlich das zweite Kind. Kanonische Form erfuellt, ein Treffer, trotzdem das falsche Element.
Nichts davon ist unser Fehler und nichts davon aendert sich; festgehalten als Literal in
`test_two_prefixes_on_one_uri_make_a_getpath_path_point_elsewhere` (erster Teil).

Der tragende Gedanke der Behebung: der Pfad war zweierlei in einem, Identitaet des Elements UND
lesbares Etikett. Als Identitaet taugt er nicht, weil der Schreiber je Praefix zaehlt und jeder
Leser je URI waehlt. Als Etikett ist er gut. Also wird die Identitaet vom Etikett getrennt.

## 2. Korrektur am Befund: die Schwere war bedingt, nicht gemessen

Der Docstring und der deferred-items-Eintrag vom 18.12.2026 sagten als Tatsache: "in einem solchen
Teil wuerde die Schwaerzung am falschen Element schneiden". Gemessen ist ein BEDINGTER Satz. Er
gilt nur fuer einen Verbraucher, der einen Pfadstring gegen einen Baum aufloest. Am 19.12.2026 gab
es im Produktcode keinen einzigen:

- kein `.xpath(`, kein `.iterfind(`, kein `.findall(`, kein `etree.XPath` in irgendeiner Datei
  unter `backend/src/pii_redaction_backend` (57 Dateien gelesen, Kommentarzeilen ausgenommen).
- die `.find(`-Treffer in `index/candidates.py:140`, `index/normalize.py:120` und
  `workers/soffice.py:265` sind Zeichenkettensuchen auf einem Text, sie loesen nichts auf; deshalb
  steht `.find(` auch nicht in der Musterliste des Quellgates.
- `Index.anchor()` hatte im Produktcode keinen Aufrufer, nur drei Zusicherungen in
  `test_index_store.py`.

Beide Stellen nennen jetzt die gemessene Lage. Das Quellgate
`test_no_product_code_resolves_an_anchor_path` haelt die Bedingung ab jetzt offen: es liest die
`.py`-Dateien des Produkts, wirft Kommentarzeilen heraus (sonst machte die eigene Dokumentation des
Gates es rot) und faellt bei einer aufloesenden Stelle. Beide Kontrollen laufen im selben Test mit:
ein gebauter Quelltext mit `root.xpath(label)` wird gefunden, eine Kommentarzeile, die `xpath`
nennt, laesst das Gate gruen. Die Ausnahmeliste ist eine benannte Abbildung, keine Zahlentoleranz,
und sie ist leer.

## 3. Die Verbrauchermessung, die ERSATZ statt fuenftem Feld traegt

Gefragt war, ob der Pfad irgendwo als TEXT gebraucht wird, ohne dass der Baum offen ist. Gemessen
am 19.12.2026 im Bestand (Datei und Zeile je Aussage, Zeilennummern des Standes vor dem Umbau):

- Die Kopfliste `paths` wurde AUSSCHLIESSLICH innerhalb von `index/store.py` benutzt: Internieren
  (`_intern`, Z. 578/610), Bereichspruefung (`_check_anchors`, Z. 226), Wiederaufbau des Strings in
  `Index.anchor()` (Z. 519), Zaehlung in `_lists()` (Z. 359/618). Keine Stelle ausserhalb, ausser
  der Schluesselmengen-Zusicherung in `test_index_store.py:116`.
- `index/candidates.py:209-231` schreibt `candidates.json` nur mit Zahlen, kein Pfad.
- Die Auftragsdatenbank hat keine Pfadspalte, und zwar nach Vorsatz: `store/schema.sql` sagt es im
  Kopf ("There is no column for document text, a file name or a path", Erfolgskriterium 5 der
  Phase 1).
- `Hint` (`index/model.py:103-109`) traegt Typ, Seite, Rechteck und Anzahl, keinen Pfad. Die API
  liefert PNG (`api/pages.py`), Status (`api/status.py`) und die Ausgabedatei (`api/output.py`).
  Kein Anker und kein Pfad verlaesst den Container.
- Der einzige In-Prozess-Verbraucher eines Ankers, `index/office_display.py:658`, nimmt das Element
  ohnehin ueber `unit.elements[place]` aus der Elementtabelle und vom Anker nur den `slot`. Nach
  dem Umbau ist das unveraendert wahr: `_unit_bits` liest weiterhin nur `anchor.slot`.
- Pruefseite (Phase 9) und Protokoll (Phase 11) existieren nicht. Sie werden den Baum oder das
  gerenderte Bild vor sich haben, und das Etikett ist dann aus dem offenen Baum zu haben. Ein
  Mensch liest einen Pfad einzeln, nie millionenfach je Zeichen.

Ergebnis: es gibt keine Stelle, die den Pfad als Text ohne offenen Baum braucht. Damit entfaellt
das fuenfte Feld. Der Anker bleibt vier Ganzzahlen je Zeichen, und das Hauptargument gegen den
Ersatz (Naehe zum 256-MiB-Deckel aus AR-03-08) ist gegenstandslos.

Das Etikett liefert `office.path_of(root, number)` aus dem offenen Baum
(`root.getroottree().getpath(element_table(root)[number])`). Sein Docstring sagt ausdruecklich:
Etikett fuer Menschen, niemals Identitaet, Begruendung ist der Alias-Fall.

## 4. Erreichbarkeit: wie oft der Alias wirklich vorkommt

Gemessen mit dem Ankerorakel (Zaehler `aliased_miss`: das Etikett des benannten Elements, per XPath
aufgeloest, trifft dieses Element nicht):

| Eingabe | Dateien | geprueft | Tail-Anker | aliased_miss |
|---|---|---|---|---|
| 46 Fixtures | 46 | 7046 | 95 | 0 |
| neun Zoo-DOCX (nur lesend) | 9 | 2675 | 0 | 0 |
| Haertefall 1 (hard_siblings) | 1 | 4358 | 2721 | 7 |
| Haertefall 2 (hard_deep) | 1 | 1883 | 1140 | 0 |
| Haertefall 3 (hard_default_ns) | 1 | 2221 | 1292 | 0 |
| Alias-Fall (alias_prefixes) | 1 | 102 | 0 | 2 |

Praefix-Alias ist legales XML, und die Eingabe ist ein fremdes Dokument: Fall des Angriffs, nicht
des Alltags. Die Zahlen stehen als exakte Werte im Test (`HARD_ALIAS`), nicht als Obergrenze: eine
Aenderung in beide Richtungen ist eine Aenderung der gemessenen Lage.

BENANNTE LUECKE: was Word selbst schreibt, ist hier NICHT messbar. Die neun Zoo-DOCX stammen von
Word und tragen keinen Alias, aber neun Dateien sind kein Beleg dafuer, dass Word nie zwei
Praefixe auf eine URI bindet. Ebenso wenig ist gemessen, was LibreOffice oder ein Behoerden-Export
schreibt. Genau deshalb ist die Behebung eine Datenstruktur und keine Pruefung auf Alias-Teile.

BENANNTE LUECKE: die echten DOCX und ODT des Korpus liefen nicht mit. `ci/fetch_corpus.py` und
`ci/convert_corpus.py` legen nichts im Repo ab, und lokal liegt kein Korpusordner. Die Gegenprobe
nimmt ihn ueber `--corpus <dir>` entgegen und nennt das Fehlen als Luecke in ihrer Ausgabe.

## 5. Das Versionsfeld: warum jetzt und an welcher Stelle es greift

JA, jetzt. Vorher wies `_keys` einen fremden Kopf ueber einen unbekannten Schluessel ab und
`_check_lengths` ueber eine Spaltenlaenge; beides nennt das Symptom, nicht die Ursache. Weil die
Spaltenbreite bei vier Ganzzahlen bleibt, trennt ohnehin nur der Kopf die beiden Fassungen
voneinander. Kosten: ein Schluessel, eine Pruefung, ein Test. Der Zeitpunkt ist der billigste, weil
kein Index eines echten Auftrags existiert und also nichts wandern muss; eine Migration gibt es
nicht und braucht es nicht (D-03-03: der Index lebt genau so lange wie sein Auftrag).

DIE STELLE IST DER PUNKT. `_parse_header` rief `_keys` als ERSTE Pruefung, und `_keys` verlangt
Mengengleichheit. Ein Kopf der Fassung 1 hat `paths` und weder `elements` noch `version` und
scheiterte dort an "header key outside the list", also VOR jeder Versionspruefung: ein Versionsfeld
hinter `_keys` waere reine Dekoration gewesen. Deshalb steht `_check_version(raw)` jetzt direkt
hinter dem `json.loads` und VOR `_keys`, auf dem noch ungeprueften Rohwert; ist der Rohwert kein
Objekt, bleibt die bisherige Meldung von `_keys`.

Belegt mit einem ECHTEN alten Kopf: `_old_format_header()` nimmt den geschriebenen Kopf, entfernt
`version` und `elements` und setzt `paths` mit den Pfadstrings, die die alten Anker interniert
haetten. `load()` weist ihn mit "index format version" ab, und der Test prueft zusaetzlich, dass
die Meldung weder "key" noch "column" enthaelt. Positivkontrolle: derselbe Kopf mit gueltiger
Version und neuen Schluesseln geht durch. Eine Version, die ein `bool`, ein `float`, eine
Zeichenkette, `None`, 1, 3, 0 oder -1 ist, wird abgewiesen (`_is_int` schliesst `bool` aus).

## 6. Zahlen vorher und nachher

INDEXGROESSE, gemessen ueber dieselben 55 Eingaben (46 Fixtures und neun Zoo-DOCX), je Datei ein
vollstaendig geschriebener Index aus XML-Einheiten:

| | vorher (Fassung 1) | nachher (Fassung 2) |
|---|---|---|
| Spaltenbytes gesamt | 437224 | 437224 |
| Spaltenbytes je Datei | 55 Werte | byteweise dieselben 55 Werte |
| header.json gesamt | 36452 | 16974 |
| gesamt | 473676 | 454198 |

Die Spalten sind byteweise gleich, Datei fuer Datei: der Index waechst um kein Byte. Der Kopf wird
kleiner, weil die Liste `paths` mit ihren Pfadstrings durch `elements` mit einer Zahl je Teil
ersetzt ist (-19478 Bytes, -53 Prozent des Kopfes, -4,1 Prozent im Ganzen). Die Breite der Spalte
`anc` ist zusaetzlich auf den Bytes auf der Platte zugesichert
(`test_the_anchor_column_stays_four_numbers_per_character`): vier Ganzzahlen je Zeichen.

GEGENPROBE (`tests/probes/anchor_parity.py`), Vergleich gegen 6843c06, Exit 0:

    control ok: a tail anchor moved by one sibling is seen in hard_siblings.docx
    commit=6843c06 files=58 units=123 anchors=20959 confirmed=18183 differences=0

58 Dateien, 123 Einheiten und 20959 Anker sind gefordert, nicht nur ausgegeben: weniger ist Exit 1.
18183 Zeichen sind zusaetzlich unabhaengig bestaetigt worden (der benannte Knoten traegt das
Zeichen wirklich; beim Tail nennt der Anker ein KIND der Elementspalte).

MESSAUFBAU (`tests/probes/office_walk_bench.py`), ruhige Maschine, Prozessorzeit:

| Variante | Groesse | read_cpu vorher | read_cpu nachher |
|---|---|---|---|
| prefixed | 2500 | 0,02 s | 0,03 s |
| prefixed | 5000 | 0,06 s | 0,06 s |
| default-ns | 2500 | 0,03 s | 0,03 s |
| default-ns | 5000 | 0,05 s | 0,06 s |

Gleich im Rahmen der Messaufloesung; der Umbau kostet keine Laufzeit. Die Zaehlung der
`*`-Schritte laeuft nachher ueber `path_of` und liefert dieselbe Zahl wie vorher ueber den
Pfadstring: 85560 Anker in den Standard-Namensraum-Ketten, beide Laeufe. Die Wanduhr steht nur im
Bericht, nicht in einer Grenze: sie wuchs am 18.12.2026 unter Last um das 3,6fache.

## 7. Abweichungen vom Plan, gemessen statt angenommen

Der Plan erwartete in der Gegenprobe 7 absichtliche Abweichungen im Haertefall 1 und 0 sonst.
GEMESSEN sind 0 Abweichungen ueberall, auch im Alias-Teil, und das ist richtig so: die
Referenzseite loest den alten Pfad ueber das Woerterbuch `{getpath(node): Position}` per
Stringgleichheit auf. `getpath`-Strings sind je Knoten eindeutig (die Sonde prueft das je Teil),
nur XPath laesst sie zusammenfallen. Die alte Seite trifft damit genau den Knoten, den der alte
Schreiber gemeint hat, und das ist derselbe, den die neue Nummer nennt. Die 7 des Plans stammen aus
dem ORAKEL, wo sie weiterhin stehen: dort loest XPath das Etikett auf, und genau 7 Etiketten des
Haertefalls 1 verfehlen ihr Element. Der Zaehler `aliased_miss` ist deshalb beim Umbau stehen
geblieben, aber als Messung DES ETIKETTS beschrieben und nicht mehr als Eigenschaft des Ankers;
`ambiguity_allowed` ist unangetastet geblieben, damit sichtbar bleibt, dass sie nur noch das
Etikett deckt.

Dass die Sonde im Alias-Teil wirklich hinsieht und nicht blind ist, belegt ihre Positivkontrolle:
sie verschiebt einen alten Tail-Anker um einen gleichnamigen Nachbarn, und zwar in
`hard_siblings.docx`, also genau in der Datei mit dem Alias-Teil, und der Vergleich sieht es.

Zweite Abweichung: der Plan verlangte `aliased_miss == 0` auch ueber die drei Haertefaelle. Mit der
gemessenen Bedeutung des Zaehlers (Etikett, nicht Anker) waere das nur durch eine Lockerung zu
haben gewesen. Stattdessen steht jetzt der exakte gemessene Wert je Haertefall im Test (7, 0, 0)
und zusaetzlich 0 ueber Fixtures und Zoo. Das ist strenger als eine Obergrenze und sagt die
Wahrheit.

## 8. Was offen geblieben ist

- Der mitgefuehrte `path` und `_Walker._steps` haben ihren letzten Verbraucher verloren. Sie stehen
  absichtlich noch da; ihr Entfernen ist eine eigene Aenderung mit eigener Messung und ist in den
  deferred items der Phase 03 vorgemerkt.
- Die Form-Zusicherung des Orakels (das Etikett ist lxmls eigener kanonischer Pfad) ist nach dem
  Umbau konstruktionsbedingt wahr, weil `path_of` selbst `getpath` fragt. Sie steht als Bindung
  zwischen `path_of` und dem einen Durchlauf von `_labels` noch da, deckt aber nichts mehr ab, was
  schiefgehen koennte. Das ist ein Gewinn, kein Verlust: es gibt keine zweite Schreibweise des
  Pfades mehr, die abweichen koennte.
- Die fuenf roten Tests in `backend/tests/test_container_zoo_build.py` sind vorbestehend (Stufe A,
  Plan 04-10) und nicht im Umfang dieses Quicks.
