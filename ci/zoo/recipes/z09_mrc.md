# Rezept Z09: die MRC-Ersatzpruefung ohne Scanner

Plan 04-14, Anforderung LEAK-04. Erzeuger: `ci/zoo/build_mrc.py`. Vertrag: `ci/zoo/classes.json`.
Nachweis: `ci/zoo/proof.py`. Bruchstueck: `ci/zoo/manifest.mrc.json` (ohne sha256,
`rebuilt_each_run: true`). Schluessel: `pdf_mrc_substitute`.

Wie die Nachbardateien dieses Ordners ist dieses Rezept in ASCII geschrieben (ae, oe, ue, ss);
die Fassung des Registereintrags AR-04-01 mit Umlauten steht in `04-14-SUMMARY.md`. Kein
Kanarienwert steht hier im Klartext: die Werte stehen ausschliesslich in `ci/zoo/classes.json`,
und der Erzeuger liest sie von dort (T-04-04).

## Die Schwaeche zuerst: das hier ist ein Ersatz

**Es gibt kein Scangeraet** (Owner-Entscheid vom 17.12.2026, D-04-01). Die Klasse Z09 wird
deshalb nicht aus einem eingescannten Blatt gebaut, sondern aus dem **Wirkprinzip** des Lecks:
die sichtbare Pixelebene und die durchsuchbare Textebene einer Datei tragen verschiedene
Inhalte, und ein Werkzeug, das nur eine der beiden liest, haelt die Datei fuer sauber. Dieses
Prinzip laesst sich ohne Geraet herstellen; alles andere an einem echten MRC-Scan nicht.

**Der Nachweis dieser einen Klasse ist damit schwaecher als der aller anderen Klassen des Zoos.**
Er steht als eigener Eintrag AR-04-01 im Risikoregister der Phase, entschieden wird er vom Owner
in Plan 04-21. Wer diese Klasse spaeter als vollwertigen MRC-Nachweis liest, liest sie falsch
(T-04-38).

### Die fuenf Grenzen, woertlich aus dem Plan

1. Es gibt keine echte MRC-Segmentierung: ein Scanner zerlegt die Seite in Hintergrund (JPEG
   oder JPX), Maske (JBIG2) und Vordergrund mit unterschiedlichen Aufloesungen je Ebene. Diese
   Zerlegung wird hier **nicht** erzeugt.
2. Es gibt keine Scannerstreuung, keinen Schraeglauf, keine Kompressionsartefakte eines echten
   Geraets.
3. Es gibt keine Geraetemetadaten (Scannermodell, Aufloesung, Farbprofil), die in der
   Wirklichkeit zusaetzlich Personenbezug tragen koennen.
4. Folge: Ein Leck, das erst durch die Segmentierung entsteht (etwa ein Wert, der nur in der
   JBIG2-Maske steckt), kann die Phase nicht ausschliessen. Der Nachweis von Z09 ist schwaecher
   als der aller anderen Klassen.
5. Bedingung fuer Neubewertung: sobald ein Geraet vorhanden ist, wird ein Kanarienblatt
   gedruckt, gescannt und als echte Stufe-C-Datei aufgenommen (im Repo bleibt sie nicht).

### Zwei weitere Grenzen, die erst beim Bauen gemessen wurden

6. **Das Ausschnittsbild ist keine feinere Abtastung derselben Glyphen, sondern derselbe Satz in
   groesserer Schrift.** Eine echte Maskenebene traegt dieselben Glyphen mit mehr Bildpunkten.
   Hier geht das nicht: das Testabbild hat **keinen Bild-Exportfilter** (Plan 04-10 hat gemessen,
   dass `--convert-to png` in der nogui-Variante mit "no export filter" endet), und das einzige
   Bild, das ein Containerlauf von LibreOffice bekommt, ist das Vorschaubild eines
   ODF-Pakets. Dessen Aufloesung ist nach oben begrenzt (siehe unten), also ist die Schriftgroesse
   der einzige Hebel. Was gemessen gleich bleibt: derselbe Zeichenkette-Wert steht in beiden
   Bildern, im Seitenbild unlesbar klein und im Ausschnitt lesbar.
7. **Der Fundort, den ein Kanal nennt, ist bei dieser Klasse kein Beweis.** Die drei Kanarien
   dieser Klasse liegen zwei und drei Editierschritte auseinander (gemessen, siehe unten), und
   die unscharfe Suche von `proof.py` (Fallgrube 9, Schwelle 88) meldet die eine, wenn die andere
   gelesen wurde. Gemessen: `probe()` nennt fuer **beide** Bildkanaele dasselbe Objekt. Die
   Zuordnung in diesem Rezept und im Bericht `zoo-build-mrc.json` kommt deshalb ausschliesslich
   aus der **exakten** Lesung je Bild der fertigen Datei, nie aus dem Fundort eines Kanals.

## Was gebaut wird

Drei Dateien je Lauf, alle drei von fremden Werkzeugen geschrieben. Der Erzeuger schreibt nur die
**Quelle** eines Dokuments als flaches ODF (`.fodt`), also als Text wie eine `.tex`-Datei. Es gibt
in `ci/` keinen PDF-Schreiber, keinen ZIP-Schreiber und keinen Bildschreiber, und weder `pymupdf`
noch `pikepdf` wird dort importiert (`backend/tests/test_zoo_independence.py` ist das Tor dafuer).

| Datei | Wer schreibt sie | Wozu |
|---|---|---|
| `files/pdf_mrc_substitute.pdf` | LibreOffice | die Klasse selbst: zwei Bilder, ein unsichtbarer Absatz, Dokumenteigenschaften |
| `files/pdf_mrc_substitute_ocr.pdf` | Tesseract | der Fall "die Textebene ist unvollstaendig": Bild plus OCR-Textebene |
| `files/mrc_neutral.pdf` | LibreOffice | die Gegenkontrolle dieses Laufs: dieselbe Form, dieselben Werkzeuge, kein einziger Kanarienwert |

Steht im Ausgabeordner zusaetzlich `files/neutral_pdf.pdf` (das Gegenstueck der Stufe A, das die
Klassentabelle nennt), wird die Gegenkontrolle gegen **beide** Dateien gefahren. Die eigene
Gegenkontrolle wird in jedem Fall gebaut: ein Gegenstueck ohne Bilder koennte einen Bildkanal nie
widerlegen.

### Die drei Schritte

1. **Seitenbild.** Quelle: eine A6-Seite (10,5 x 14,8 cm) mit der Ueberschrift, der Zeile
   `Aktenzeichen <image_only>` in 20pt und dem `Randvermerk der Sachbearbeitung: <image_unread>`
   in **2pt**. LibreOffice speichert die Seite als ODT; das Bild ist das `Thumbnails/thumbnail.png`
   dieses Pakets.
2. **Ausschnittsbild.** Quelle: eine quadratische Seite (12,8 x 12,8 cm) mit demselben
   `Randvermerk der Sachbearbeitung: <image_unread>` in **28pt**, wieder als Vorschaubild des
   gespeicherten ODT. Quadratisch und unter 13,5 cm, weil das Vorschaubild die Seite mit 96 Punkt
   je Zoll zeichnet und erst darueber auf 512 Bildpunkte deckelt (gemessen, siehe unten).
3. **Die Klassendatei.** Quelle: eine A4-Seite mit beiden Bildern als `draw:frame` (je 9 cm
   breit), darunter ein Absatz in **weiss auf weiss** mit `<invisible_text>`, und dieselbe Kanarie
   in den Dokumenteigenschaften (`meta:initial-creator`, `dc:creator`, `meta:keyword`,
   `meta:user-defined`). Export als PDF mit `UseLosslessCompression=true` und
   `ReduceImageResolution=false`: die Voreinstellung wuerde die Bilder als JPEG schreiben und
   herunterrechnen, und beides wuerde aendern, was die Maschine liest.

Die zweite Datei entsteht umgekehrt: `tesseract <seitenbild> <aus> -l deu --dpi 300 pdf` legt das
Bild und eine unsichtbare Textebene aus der Erkennung in eine PDF. Nichts an dieser Datei kommt
aus diesem Repo.

**Profil je Umwandlung.** Jede Umwandlung bekommt ein eigenes Profilverzeichnis, das vor dem
ersten Start mit `user/registrymodifications.xcu` gefuellt wird: Makros aus, kein aktiver Inhalt,
keine Aktualisierung externer Verknuepfungen, keine Update-Pruefung, dazu automatische
Rechtschreibpruefung und automatische Silbentrennung aus (Fallgrube 3). Jeder Prozess laeuft in
einer eigenen Prozessgruppe mit Zeitgrenze (600 s); eine Zeitueberschreitung beendet die ganze
Gruppe (Muster von `ci/convert_corpus.py`).

## Die Nachweiskanaele

| Slot | Kanal | Was ihn traegt |
|---|---|---|
| `image_only` | `embedded_image_ocr` mit `dpi=300` | nur Pixel des Seitenbildes |
| `image_unread` | `embedded_image_ocr` mit `dpi=600` | nur Pixel; im Seitenbild unlesbar, im Ausschnitt lesbar |
| `invisible_text` | `pdf_raw_stream` | die Dokumenteigenschaften, roh in der Datei |
| `invisible_text` | `pdf_text_two` | der weisse Absatz, von pypdf und pdfminer.six gelesen |

**Gegenkontrolle, gemessen:** die Rohbytesuche findet `image_only` und `image_unread` **nicht**
(beides nur Pixel), und die Bild-OCR findet `invisible_text` **nicht**, weder exakt noch unscharf
(gemessen: Verhaeltnis 87,0, die Schwelle ist 88). Genau diese Trennung ist der Nachweis.

**Warum die Kanarie der Textebene zweimal steht.** LibreOffice schreibt Seitentext als Glyphen-IDs
mit einer ToUnicode-Tabelle; eine Rohbytesuche findet in einer LibreOffice-PDF keinen Seitentext.
Plan 04-10 hat das gemessen, dieser Plan hat es am 19.12.2026 fuer drei Schriftfamilien
wiederholt (Carlito, Times New Roman, Courier New: `raw_hit=False` in allen drei Faellen, beide
Textausleser lesen die Kanarie trotzdem). Der Kanal `pdf_raw_stream` braucht also eine zweite
Stelle, und das sind die Dokumenteigenschaften. **Beide Stellen liegen in der Haelfte der Datei,
die keine Pixel traegt** - genau das ist die Aussage der Klasse.

## Was gemessen wurde

Messung vom 19.12.2026 auf Windows 11 mit LibreOffice 26.8 und `tesseract 5.4.0.20240606`,
Sprachdaten `deu+eng`. Jede Zahl steht im Bericht `zoo-build-mrc.json` des Laufs; der Containerlauf
auf amd64 und arm64 gehoert zu Plan 04-18 und steht aus.

**Die Bilder:**

| Bild | Seite | Bildpunkte | Schriftgroesse | Zeilenhoehe in Bildpunkten | Bytes |
|---|---|---|---|---|---|
| Seitenbild | 10,5 x 14,8 cm | 364 x 512 | 20pt (Aktenzeichen) | 24,4 | 5397 |
| Seitenbild | 10,5 x 14,8 cm | 364 x 512 | 2pt (Randvermerk) | **2,4** | - |
| Ausschnitt | 12,8 x 12,8 cm | 484 x 484 | 28pt (Randvermerk) | 37,4 | 7052 |

Die Regel des Vorschaubildes ist gemessen und steht als Formel im Erzeuger: die Seite mit 96 Punkt
je Zoll, hoechstens 512 Bildpunkte auf der langen Seite. Belege: 8 x 8 cm gab 302 x 302 (Plan
04-10), 10,5 x 14,8 cm gibt 364 x 512 und 21 x 29,7 cm gibt 362 x 512. Der Erzeuger haelt jedes
gebaute Bild gegen diese Regel; ein LibreOffice, das sie aendert, macht den Lauf rot.

**Die Lesungen der Bilder der fertigen Datei** (`read=exact` heisst Buchstabe fuer Buchstabe,
`edits` ist der Abstand der besten Fundstelle zur Kanarie):

| Bild | Objekt | dpi | Slot | Lesung | edits | Zeichen |
|---|---|---|---|---|---|---|
| Seitenbild | object 4 | 300 | `image_only` | exakt | 0 | 64 |
| Seitenbild | object 4 | 300 | `image_unread` | nichts | 3 | 64 |
| Seitenbild | object 4 | 600 | `image_only` | exakt | 0 | 64 |
| Seitenbild | object 4 | 600 | `image_unread` | nichts | 3 | 64 |
| Ausschnitt | object 5 | 300 | `image_unread` | exakt | 0 | 60 |
| Ausschnitt | object 5 | 300 | `image_only` | nichts | 3 | 60 |
| Ausschnitt | object 5 | 600 | `image_unread` | exakt | 0 | 60 |
| Ausschnitt | object 5 | 600 | `image_only` | nichts | 3 | 60 |

`edits=3` ist kein halber Treffer: es ist der Abstand zu der **anderen** Kanarie, die in demselben
Bild wirklich gelesen wurde. Die drei Kanarien dieser Klasse liegen zwei (image_only zu
image_unread) und drei (invisible_text zu beiden) Editierschritte auseinander, weil alle Marker
des Zoos mit demselben sechzehn Zeichen langen Kanarienvogel beginnen. Unter diesem Abstand sagt
`edits` nichts; nur `read=exact` ist eine Lesung.

### Unlesbar nach Bauart, nicht wegen einer zittrigen Erkennung

Das ist der Unterschied, auf den es bei dieser Klasse ankommt, und er ist mit drei Messungen
belegt statt behauptet:

1. **Dieselbe Erkennung liest aus demselben Bild das Aktenzeichen exakt** (`edits=0`). Die Maschine
   arbeitet auf diesem Bild also; ein Bild, aus dem gar nichts gelesen wird, wuerde nichts
   beweisen.
2. **Im Seitenbild steht nicht einmal das Wort `Randvermerk`.** Die Zeile wurde nicht falsch
   gelesen, sie wurde gar nicht gesehen: die Layoutanalyse wirft eine Zeile weg, die viel kleiner
   ist als der uebrige Text der Seite. Der Erzeuger prueft genau das und verweigert, wenn das Wort
   doch auftaucht.
3. **Dieselbe Zeichenkette wird aus dem Ausschnitt exakt gelesen** (`edits=0`). Es liegt also nicht
   am Wert, sondern an seiner Groesse im Bild.

Dazu kommt, dass beide Lesungen bei **beiden** angegebenen Aufloesungen gleich ausgehen; es ist
also auch kein Artefakt der Angabe.

### Was `--dpi` wirklich tut (gemessen, gegen die Erwartung)

`--dpi 600` laesst Tesseract **nicht feiner**, sondern **strenger** lesen: die Angabe sagt dem
Programm, wie gross eine Zeile in der Wirklichkeit ist, und eine Zeile, die bei 600 zu klein
waere, wird als Rauschen verworfen. Gemessen an einem einzigen Bild von 2480 x 378 Bildpunkten mit
einer Zeile von 16,7 Bildpunkten Hoehe:

| Angabe | Ergebnis |
|---|---|
| `--dpi 300` | die Zeile wird exakt gelesen (57 Zeichen) |
| `--dpi 600` | **gar nichts** (0 Zeichen) |

Deshalb braucht der Kanal mit `dpi=600` ein Bild, in dem die Zeile etwa doppelt so hoch ist
(gemessen: 33 Bildpunkte reichen, 16,7 nicht), und deshalb ist das Ausschnittsbild so gebaut, wie
es gebaut ist. Wer spaeter liest "dpi 600 schaut genauer hin", irrt.

### Die zweite Datei: die unvollstaendige Textebene

`pdf_mrc_substitute_ocr.pdf` (9133 Bytes) traegt das Seitenbild und die Textebene, die Tesseract
daraus gebaut hat. Gemessen mit beiden Textauslesern:

| Ausleser | Zeichen | `image_only` | `image_unread` | Wort `Randvermerk` |
|---|---|---|---|---|
| pypdf | 62 | edits 0, steht drin | edits 3, fehlt | fehlt |
| pdfminer.six | 65 | edits 0, steht drin | edits 2, fehlt | fehlt |

Die Textebene traegt also das Aktenzeichen und **nicht** den Randvermerk. Genau so sieht ein
echtes MRC-Leck aus: wer nur die Textebene durchsucht, haelt die Datei fuer sauber, waehrend der
Wert in den Pixeln steht. Das Wort `Aktenzeichen` muss in der Textebene stehen, sonst waere eine
fehlende Randnotiz nur eine Textebene, die gar nichts enthaelt; der Erzeuger prueft beides.

### Wiederholbarkeit

Zwei vollstaendige Laeufe am 19.12.2026 gaben **denselben Bericht** (alle Zahlen, Lesungen,
Bildgroessen und Fundorte gleich; nur die Laufzeit unterscheidet sich). Die **Bytes** der drei
Dateien unterscheiden sich zwischen den Laeufen, weil LibreOffice und Tesseract Zeitstempel und
Kennungen schreiben; Byte-Gleichheit wird bei Stufe A ausdruecklich nicht verlangt (Muster 2 der
Phasenrecherche), das Bruchstueck traegt deshalb `sha256: null`. Laufzeit eines vollstaendigen
Laufs: rund 42 Sekunden auf dieser Maschine.

## Tore des Erzeugers

Jedes dieser Tore ist eine Verweigerung mit Exit 2, und jede Verweigerung nennt den Schluessel,
den Slot oder die Zahl, nie einen Kanarienwert (T-04-04):

- die Klassentabelle gibt diesem Plan genau diesen einen Schluessel, und er ist Stufe A;
- die drei Schriftgroessen ergeben die noetigen Zeilenhoehen (unter 4 Bildpunkten unlesbar, ab 20
  lesbar bei 300, ab 33 lesbar bei 600) - einmal vor dem Bauen aus der Regel, einmal danach aus
  den wirklich geschriebenen Bildern;
- die fertige Datei traegt genau zwei Bilder, jedes von ihnen liefert genau eine Rolle, und keines
  liefert beide;
- jede der acht Lesungen sagt, was die Tabelle `EXPECTED` von ihr verlangt;
- im Seitenbild steht das Wort des Randvermerks nicht;
- jeder der vier Kanaele findet seinen Slot **allein** (Fallgrube 1, T-04-19);
- `probe()` findet alle drei Slots ohne Verweigerung;
- die Gegenkontrolle findet in `mrc_neutral.pdf` (und, wenn vorhanden, in `neutral_pdf.pdf`)
  nichts;
- die Textebene der zweiten Datei traegt das Aktenzeichen und nicht den Randvermerk.

## Werkzeuge und Umgebung

Im Abbild stehen beide Werkzeuge unter ihren Debian-Pfaden. Auf einer Entwicklermaschine nennen
drei Variablen sie (dasselbe Muster wie `ci/corpus/build_testset.py`, Plan 04-09):

| Variable | Wofuer | Beispiel dieser Messung |
|---|---|---|
| `PII_SOFFICE` | LibreOffice | `C:/Program Files/LibreOffice/program/soffice.exe` |
| `PII_TESSERACT` | Tesseract | `C:/Program Files/Tesseract-OCR/tesseract.exe` |
| `PII_TESSDATA_DIR` | Sprachdaten, wenn sie nicht neben dem Programm liegen | ein zusammengesetzter Ordner aus `deu`, `eng` und den Konfigurationsdateien |

`ci/zoo/proof.py` sucht die Maschine unter ihrem blossen Namen auf dem Suchpfad. Der Erzeuger legt
deshalb den Ordner der genannten Datei vor dem ersten Nachweis auf den Suchpfad und setzt
`TESSDATA_PREFIX`; im Abbild sind beide Variablen leer und nichts davon greift. Fehlt die Maschine
ganz, endet der Lauf mit Exit 2 und sagt das: ein Kanal, der nicht laufen kann, darf nie aussehen
wie eine saubere Datei.

`soffice --version` antwortet auf dieser Windows-Maschine nicht (der Aufruf haengt und wird nach
der Zeitgrenze beendet); die Zeile `ZOO-MRC-TOOLS` traegt dort deshalb `soffice=-`. Im Container
steht die Version da.

## Offen fuer Plan 04-18

- Der Lauf im Container auf amd64 und arm64 steht aus, zusammen mit dem Containertest, der die
  Lesungen dort nachmisst. Die Zahlen oben sind von dieser Maschine.
- Das Vorschaubild ist die einzige Bildquelle, die im Abbild gemessen vorhanden ist (04-10). Falls
  sich dort doch ein Bild-Exportfilter findet, waere ein Seitenbild mit 300 Punkten je Zoll
  moeglich und das Ausschnittsbild koennte dieselbe Zeile in **derselben** Schriftgroesse mit mehr
  Bildpunkten tragen (gemessen am 19.12.2026 auf dieser Maschine: 2pt bei 300 Punkten je Zoll
  werden nicht gelesen, dieselbe Zeile bei 1200 Punkten je Zoll wird exakt gelesen). Das waere der
  staerkere Nachweis und ist als Punkt 6 oben die benannte Grenze dieses Baus.
