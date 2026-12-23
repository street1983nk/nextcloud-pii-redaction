# Rezepte der Stufe A: die Klassen, die LibreOffice und qpdf in jedem Lauf neu bauen

Plan 04-10, Anforderung LEAK-04. Erzeuger: `ci/zoo/build_ci.py`. Vertrag: `ci/zoo/classes.json`.
Nachweis: `ci/zoo/proof.py`. Bruchstueck: `ci/zoo/manifest.stage_a.json` (ohne sha256,
`rebuilt_each_run: true`).

Stufe A friert nichts ein. Jeder CI-Lauf baut diese vierzehn Dateien auf amd64 und auf arm64 neu
und fuehrt an der **neu gebauten** Datei denselben Klassennachweis (Rezept-Treue, Muster 4 der
Phasenrecherche, T-04-27). Scheitert der Nachweis, hat sich LibreOffice oder qpdf geaendert; das
ist ein Befund und kein Grund, die Erwartung zu senken.

Dieses Dokument beschreibt die Rezepte in Prosa, damit ein Mensch jede Datei von Hand nachbauen
kann, und haelt fest, was im Container wirklich gemessen wurde. Kein Kanarienwert steht hier im
Klartext: die Werte stehen ausschliesslich in `ci/zoo/classes.json`, und der Erzeuger liest sie
von dort (T-04-04).

## Woher jede Datei kommt

Jede Datei entsteht mit einem fremden Werkzeug. Der Erzeuger schreibt nur die **Quelle** eines
Dokuments, und zwar als flaches ODF (`.fodt`), also als Text wie eine `.tex`-Datei; die Datei
selbst (PDF, ODT, DOCX) schreibt LibreOffice, die vier Strukturvarianten und die Seitenlabels schreibt qpdf. Es gibt
in `ci/` keinen PDF-Schreiber, keinen ZIP-Schreiber und keinen Bildschreiber, und weder `pymupdf`
noch `pikepdf` wird dort importiert (`backend/tests/test_zoo_independence.py` ist das Tor dafuer).
pikepdf waere die Python-Bindung von libqpdf: eine mit qpdf gebaute Klasse mit pikepdf zu lesen
wuerde nur beweisen, dass libqpdf sich selbst lesen kann (Fallgrube 1, T-04-19).

**Werkzeuge im Testabbild** (die Teststufe schreibt ihre Versionen beim Bau nach
`/app/tool-versions.txt`, der Erzeuger misst sie zusaetzlich zur Laufzeit und schreibt sie nach
`zoo-build.json`):

| Werkzeug | Gemessen am 18.12.2026 im Abbild der Teststufe |
|---|---|
| LibreOffice | `LibreOffice 26.8.3.1 680(Build:1)` (Debian trixie, ungepinnt) |
| qpdf | `qpdf version 12.2.0` (baut fuenf der vierzehn Dateien: die vier Strukturvarianten und die Seitenlabels) |
| Tesseract | `tesseract 5.5.0` (nur fuer das Vorschaubild von Z17 noetig) |

**Profil je Umwandlung.** Jede Umwandlung bekommt ein eigenes Profilverzeichnis, das vor dem
ersten Start mit `user/registrymodifications.xcu` gefuellt wird: Makros aus, kein aktiver Inhalt,
keine Aktualisierung externer Verknuepfungen, keine Update-Pruefung (die Schluessel und Werte sind
die des Produktprofils aus Plan 02-17, im Erzeuger ausgeschrieben, weil unter `ci/` nichts das
Produkt lesen darf), dazu zwei Schluessel, die nur der Zoo braucht: **automatische
Rechtschreibpruefung aus** (`IsSpellAuto false`) und **automatische Silbentrennung aus**
(`IsHyphAuto false`). Beides, damit keine Schreibhilfe einen Marker zerlegt (Fallgrube 3). Die
Silbentrennung, die Z02 braucht, steht deshalb als Absatzeigenschaft `fo:hyphenate="true"` im
Dokument und nicht im Profil. Jeder Prozess laeuft in einer eigenen Prozessgruppe mit Zeitgrenze
(600 s); eine Zeitueberschreitung beendet die ganze Gruppe (Muster von `ci/convert_corpus.py`).

**Reihenfolge.** Zuerst die drei Gegenstuecke, dann die Klassen, dann die Strukturvarianten, zuletzt die Seitenlabels:
jede Klasse wird unmittelbar nach dem Schreiben gegen ihren eigenen Kanal gehalten **und** gegen
das Gegenstueck desselben Laufs. Ein fehlender Fundort, eine Verweigerung oder ein Treffer im
Gegenstueck beendet den Lauf mit Exit 2 und nennt den Klassenschluessel.

## Drei Messungen, die die Rezepte erklaeren

Diese drei Befunde wurden am 18.12.2026 im Container gemessen, bevor die Rezepte geschrieben
wurden. Sie sind der Grund fuer mehrere Entscheidungen weiter unten.

1. **LibreOffice schreibt Seitentext als Glyphen-IDs.** Im Inhaltsstrom steht
   `[<01>-4<020304>...]TJ` mit einer ToUnicode-Tabelle, nicht der Text. Eine Rohbytesuche findet
   in einer LibreOffice-PDF **keinen Seitentext**, auch nicht bei `--compress-streams=n`. `pypdf`
   und `pdfminer.six` lesen ihn beide richtig. Folge: fuer Z02, Z06 und P1 traegt `pdf_text_two`
   den Nachweis, und die vier Strukturvarianten brauchen ein eigenes Fahrzeug fuer die Rohsuche
   (siehe Z18).
2. **ActualText schreibt LibreOffice nur fuer den weichen Trennstrich.** Gemessen an einem Export
   mit Ligaturen (`ffi`, auch die vorgefertigte Ligatur U+FB01), mit `UseTaggedPDF` und mit
   `PDFUACompliance`: kein einziges `/ActualText`. Erst ein weicher Trennstrich erzeugt im
   Strukturbaum eine `/Span`-Spanne mit `/ActualText<FEFF00AD>`, und zwar je weichem Trennstrich
   eine, auch wenn die Zeile dort gar nicht umbricht. Ein Marker, der durch diesen Trennstrich
   zerfaellt, wird danach von **keinem** der beiden Leser mehr exakt gelesen (gemessen:
   `AKTTEST-\nC1ENDE`). Folge: der Marker bleibt ganz und der weiche Trennstrich steht im Wort
   daneben.
3. **Ein Bild in der Kopfzeile ist ein geteiltes XObject, eine transparente Form nicht.** Das Bild
   wird einmal geschrieben (ein Objekt) und von allen drei Seiten mit je einem `Do` benutzt. Eine
   transparente Zeichenform in derselben Kopfzeile wird dagegen als **ein Form-XObject je Seite**
   geschrieben (gemessen: `/Tr5`, `/Tr15`, `/Tr22`), die zwar alle im gemeinsamen
   Ressourcenverzeichnis stehen, aber jede nur von einer Seite gezeichnet werden. Folge: das
   geteilte XObject von Z06 ist ein **Bild**-XObject, kein Form-XObject.

## Geschlossen am 23.12.2026: die offenen Befunde Z02, Z06 und P1

Die Klassentabelle nennt für `pdf_actualtext` (Z02), `pdf_shared_header_xobject` (Z06) und
`pdf_overlay` (P1) zwei Kanäle auf denselben Slot: `pdf_text_two` und `pdf_raw_stream`. Seit dem
22.12.2026 gilt eine Klasse erst als bewiesen, wenn **jeder** Kanal jeden Slot findet, den er
nennt, und der Rohstromkanal fand in einer LibreOffice-PDF nichts: der gezeichnete Text steht dort
nur als Glyphennummern (Messung 1). Die drei Klassen waren deshalb offen.

Geschlossen ist das am Kanal und nicht an der Tabelle (Quick 261223-gzr). `pdf_raw_stream` liest
seither auch, was eine Seite zeichnet: `ci/zoo/glyphs.py` geht die Inhaltsströme durch und macht
aus den Glyphennummern über die ToUnicode-Zuordnung der Schrift wieder Zeichen (ISO 32000-1,
9.10.2 und 9.10.3). Sagt eine Schrift nicht, was ihre Nummern bedeuten, und könnte der Wert dort
stehen, verweigert der Kanal; "nicht lesbar" ist nie "nicht da".

| Klasse | Kanal | Fundort an der Datei von LibreOffice 26.2.4.2 (Windows, Rezepte unten) |
|---|---|---|
| Z02 `pdf_actualtext` | `pdf_raw_stream` allein | gezeichneter Text der Seite, in einer Zeichenkette |
| Z06 `pdf_shared_header_xobject` | `pdf_raw_stream` allein | gezeichneter Text der Seite, in einer Zeichenkette |
| P1 `pdf_overlay` | `pdf_raw_stream` allein | gezeichneter Text der Seite, in einer Zeichenkette |

**Grenze dieser Messung.** Gemessen ist das an Dateien, die LibreOffice 26.2.4.2 unter Windows nach
genau diesen Rezepten geschrieben hat. Im Container (LibreOffice 26.8.3.1 von Debian) belegt es erst
der nächste CI-Lauf: der Erzeuger hält dort jede Datei Kanal für Kanal gegen ihren Eintrag und
bricht mit Exit 2 ab, wenn einer der beiden Kanäle den Wert nicht findet.

## Die Rezepte

### `pdf_actualtext` (Z02, LibreOffice)

**Was gebaut wird.** Ein einseitiger Vermerk, Carlito 12 pt. Der mittlere Absatz hat
`fo:hyphenate="true"` und Blocksatz; in ihm steht ein langes Behoerdenkompositum mit einem
**weichen Trennstrich** (U+00AD) und direkt dahinter, in derselben Textspanne, der Marker des
Fundorts `actual_text` **ungetrennt**.

**Beleg.** Der Export traegt mindestens eine `/Span`-Spanne, deren `/ActualText` etwas anderes
sagt als die gezeichneten Glyphen (gemessen: zwei Spannen, beide mit dem weichen Trennstrich als
ActualText), und beide Textleser lesen den Marker exakt
(`actual_text@pdf_text_two:pdfminer+pypdf`).

**Grenze.** Der Marker steht **nicht** selbst in einem ActualText. LibreOffice 26.8 schreibt
ActualText ausschliesslich fuer den weichen Trennstrich (Messung 2); ein Marker im ActualText
waere mit diesem Werkzeug nur zu haben, wenn er selbst zerrissen wuerde, und dann liest ihn kein
Extraktor mehr. Die Klasse belegt also: eine Spanne, deren Glyphen und deren ActualText
auseinandergehen, und der Kanarienwert in genau dieser Spanne. Wer den Marker **im** ActualText
braucht, braucht Word (Stufe B) oder einen eigenen Schreiber, und beides ist hier nicht erlaubt.

### `pdf_catalog_dests` (Z21, LibreOffice)

**Was gebaut wird.** Ein einseitiger Vermerk mit genau **einer Textmarke**, deren Name der
Marker des Fundorts `catalog_dest` ist, exportiert mit
`ExportBookmarksToPDFDestination=true` (derselbe Exportfilter wie bei den vier
Strukturvarianten). LibreOffice legt ein so exportiertes Ziel im **Verzeichnis `/Dests` des
Katalogs** ab (PDF 1.1), nicht im Namensbaum `/Names` `/Dests` (gemessen am 23.12.2026 mit
26.2.4.2, `note_de` von Z04 und Z21).

**Warum eine eigene Klasse neben Z04.** Z04 (Acrobat, Stufe B) traegt den Namensbaum, diese
Klasse das Katalog-Verzeichnis. pypdf liest bei einer Datei mit **beiden** Formen nur das
Verzeichnis, der Baumwert war stumm (Messung von quick 261223-kxs); seither liest das Ziel
`names_dests` beide Formen getrennt und erklaert, und jede Form hat ihre Klasse.

**Beleg.** Das Tor `measure_catalog_dests()` zaehlt die Treffer der **erklaerten**
Katalog-Lesung (`catalog_dests()` in `ci/zoo/proof.py`) und verweigert eine Datei, deren
Verzeichnis den Marker nicht traegt: ein Treffer des Sammelziels `names_dests` allein
koennte ebenso aus dem Baum oder aus der Bibliothekssicht stammen. Mitgezaehlt und im
Bericht: wie viele Namen Verzeichnis und Baum tragen (Zahlen, nie ein Name, T-04-04).

### `pdf_shared_header_xobject` (Z06, LibreOffice)

**Was gebaut wird.** Ein dreiseitiges Dokument (zwei harte Seitenumbrueche) mit einer Kopfzeile
auf der Musterseite. Die Kopfzeile enthaelt den Marker des Fundorts `header_xobject` als Text und
rechts daneben ein Logo als eingebettetes PNG.

**Woher das Logo kommt.** Auch das Bild darf nicht aus eigenem Code stammen, und die
`-nogui`-Variante hat keinen Bild-Exportfilter (`--convert-to png` endet mit "no export filter").
Der Erzeuger baut deshalb in einem ersten Schritt ein winziges Dokument ("AMT 04", 4 x 2 cm) als
ODT und nimmt das **Vorschaubild**, das LibreOffice selbst in jedes ODF-Paket legt
(`Thumbnails/thumbnail.png`), als Logo. Das Bild wird nur transportiert (base64 in die Quelle),
nie erzeugt.

**Beleg.** Die PDF hat drei Seiten, in den Ressourcen aller drei Seiten steht dasselbe
Bild-XObject (eine Objektnummer), jede Seite zeichnet es mit genau einem `Do`, und der Marker wird
dreimal gelesen.

**Grenze.** Geteilt ist ein Bild-XObject, kein Form-XObject (Messung 3). Der Erzeuger misst
zusaetzlich die Zahl der Form-XObjects, damit eine spaetere LibreOffice-Version, die hier etwas
aendert, an der Zahl sichtbar wird.

### `pdf_rare_glyphs` (Z08, LibreOffice)

**Was gebaut wird.** Ein Absatz mit Blocksatz und Silbentrennung, in dem der Marker des Fundorts
`glyph_run` in **DejaVu Sans** steht, waehrend der Absatz ringsum Carlito ist (Schriftwechsel
mitten im Satz). Links und rechts vom Marker steht je ein **geschuetztes Leerzeichen** (U+00A0),
davor ein Wort mit Ligatursequenz (`Pfiffige Schifffahrtsauf-sicht`) und einem weichen
Trennstrich. Keines dieser Zeichen steht **im** Marker.

**Beleg.** Die Klasse nennt als Kanal `pdf_text_two` mit `fuzzy: true`; gemessen wird, welcher
Leser den Marker exakt liest und welcher ihn nur ueber den unscharfen Abgleich bekommt. Gemessen
am 18.12.2026: beide Leser exakt, also kein `fuzzy`-Merker. Das ist die strengere Lage; wird sie
durch eine neue Schriftversion schwaecher, meldet der Lauf die Flagge `fuzzy` statt still zu
scheitern.

### `pdf_page_labels` (Z03, qpdf)

**Was gebaut wird.** Eine **zweiseitige** Quelle mit LibreOffice (Behoerdentext, zweiter Absatz
mit Seitenumbruch), und darauf ein qpdf-Aufruf, der dem Dokument einen echten
`/PageLabels`-Zahlenbaum mit **zwei Abschnitten** gibt: Abschnitt eins roemisch, Abschnitt zwei
arabisch, und beide tragen den Kanarienwert als **Label-Praefix**.

```bash
soffice --headless --convert-to pdf:writer_pdf_Export quelle.fodt   # zwei Seiten
qpdf --set-page-labels 1:r/1/<kanarie> 2:D/1/<kanarie> -- quelle.pdf pdf_page_labels.pdf
```

`<kanarie>` ist der Platzhalter fuer den Wert des Fundorts `page_label` aus
`ci/zoo/classes.json`; der Wert steht nirgends in diesem Dokument (T-04-04).

**Warum diese Klasse in Stufe A und nicht bei Word steht.** Am 18.12.2026 gemessen: Word schreibt
beim PDF-Export **gar kein** `/PageLabels`, und die von `pypdf` gemeldeten Labels sind der
rechnerische Ersatz der Bibliothek. Einen freien Textpraefix kennt Word nicht. Owner-Entscheid
desselben Tages: die Klasse wandert zu qpdf und wird in jedem Lauf neu gebaut
(`note_de` der Tabellenzeile).

**Warum `--set-page-labels`.** Die qpdf-Doku gibt die Angabe als
`first-page:[type][/start[/prefix]]` an und sagt zum Praefix ausdruecklich: "prefix may be any
string and is prepended to each page label". Damit kommt der Kanarienwert ueber die **regulaere
Schnittstelle des Werkzeugs** in den Zahlenbaum. Verworfen wurden: `--json-input` /
`--update-from-json` (wir muessten die PDF-Struktur selbst als JSON schreiben, also einen eigenen
Strukturschreiber unter `ci/` bauen, und damit faellt die Hausregel, dass jedes Byte einer
Zoo-Datei von einem fremden Werkzeug stammt), der QDF-Rundlauf `--qdf` plus Textbearbeitung plus
`fix-qdf` (dasselbe Argument, nur unangenehmer: die Bearbeitung zwischen den beiden Aufrufen waere
unser Code im PDF-Koerper) und `--pages` (kennt keine Seitenlabels, erhaelt sie nur).

**Warum die Quelle keinen Marker traegt.** Sie ist die einzige Quelle der Stufe A ohne jeden
Marker, und das ist der Punkt der Klasse: der Kanarienwert kommt erst durch qpdf in den
Label-Praefix. Stuende er zusaetzlich im Seitentext, faende ihn die Rohsuche dort, und das Urteil
sagte nicht mehr, wo der Praefix steht.

**Das Praefix-Tor.** Der Erzeuger liest mit `proof.page_label_prefixes()` genau die Praefixe, die
als Zeichenkette im `/PageLabels`-Baum **der Datei** stehen, und bricht mit Exit 2 ab, wenn
**weniger als zwei** davon den Marker tragen. Das faengt zwei verschiedene Fehlschlaege: "nur die
errechnete Ersatzform von `pypdf` traegt ihn" (dann steht im Zahlenbaum nichts, die Klasse waere
unbewiesen) und "die Option hat nur einen Abschnitt getroffen" (halb angewandte Klasse). Dazu zwei
weitere Tore: jeder Kanal muss den Marker fuer sich allein finden (Fallgrube 1, dieselbe Regel wie
bei den Strukturvarianten), und die Datei muss mindestens zwei Seiten haben, sonst kann ein
zweiter Abschnitt gar nicht beginnen. In `notes` stehen nur Zahlen und Optionen
(`pages`, `label_prefixes`, `declared_prefix_hits`), nie ein Praefixwert.

**Befund zur errechneten Ersatzform.** Am 19.12.2026 an einer von Hand gebauten PDF gemessen:
`structure_texts()["page_labels"]` meldete den Marker, aber ausschliesslich ueber
`reader.page_labels`, also ueber genau die rechnerische Ersatzform; der deklarierte Lesepfad war
tot, weil `_strings()` den Schluessel `/P` als Elternkette immer uebersprang. Beide Formen
unterscheiden sich um genau ein Zeichen (der Praefix gegen den Praefix mit angehaengter
Seitenzahl), eine Teilzeichenketten-Pruefung waere also wertlos gewesen. Der Lesepfad ist
repariert, und der Test vergleicht auf **genaue Gleichheit**.

**Grenze dieses Nachweises.** Die Optionssyntax `first-page:[type][/start[/prefix]]` ist in dem
Lauf, der dieses Rezept geschrieben hat, **UNGEMESSEN**: auf dieser Maschine ist qpdf nicht
installiert (`command -v qpdf` endet mit 1), die Angabe stammt allein aus der Dokumentation. Erst
der **Containerlauf** von Plan 04-18 entscheidet sie, und zwar gleich dreifach: eine unbekannte
Option endet in `qpdf_variant()` als `exit <code>` in einer Verweigerung mit Klassenschluessel
(kein stiller Ausweichweg), das Praefix-Tor verlangt dort zwei gemessene Treffer, und der Fall
`l_04_zoo_pdf_page_labels` der Parametrisierung prueft dieselbe Datei ein zweites Mal. Ebenso
ungemessen bleibt hier, ob ein echter Betrachter den Praefix anzeigt: bewiesen wird, dass er im
Zahlenbaum steht.

### `odt_conditional_text` (Z16, LibreOffice)

**Was gebaut wird.** Ein ODT (Filter `writer8`) mit zwei Besonderheiten:

* ein Bedingungsfeld `text:conditional-text` mit `text:condition="ooow:1==1"`, dessen Zweig
  "wahr" den Marker `condition_true` und dessen Zweig "falsch" den Marker `condition_false`
  traegt; sichtbar gedruckt wird nur der wahre Zweig,
* ein Absatz, der mit `text:hidden-paragraph` (`text:is-hidden="true"`) versteckt ist und den
  Marker `hidden_paragraph` traegt.

**Beleg.** Alle drei Marker stehen in `content.xml` und werden ueber `odf_content_raw` gefunden;
der versteckte Absatz wird nicht gedruckt (an einem Versuchsdokument desselben Aufbaus gemessen:
in der PDF-Ausgabe liest ihn keiner der beiden Textleser). Der Erzeuger zaehlt die Felder: ein
Bedingungsfeld, ein versteckter Absatz.

### `odt_meta_thumbnail` (Z17 odt, LibreOffice)

**Was gebaut wird.** Ein ODT mit **quadratischer** Seite (8 x 8 cm) und dem Marker `thumbnail` als
einzigem grossen Text (20 pt fett). In den Dokumenteigenschaften stehen `meta:initial-creator`,
`dc:creator`, ein Stichwort und ein benutzerdefiniertes Feld mit dem Marker `meta_creator`.

**Beleg.** `meta.xml` traegt den Marker `meta_creator` (`odf_content_raw:meta.xml`), und
`Thumbnails/thumbnail.png` traegt den Marker `thumbnail` als Pixel: Tesseract liest ihn aus dem
Vorschaubild (`embedded_image_ocr:Thumbnails/thumbnail.png`).

**Warum die Seite quadratisch ist.** LibreOffice skaliert das Vorschaubild auf hoechstens 302 px
Kantenlaenge (gemessen: 302 x 302 bei quadratischer Seite, 151 x 76 bei 4 x 2 cm). Erst eine
kleine Seite macht die Glyphen im Vorschaubild gross genug, dass OCR sie liest. Der Marker bricht
dabei auf zwei Zeilen um (gemessen: `PIIKANARIE7Q4XZ9` / `ZTHUMBN` als zwei Zeilen); der Kanal
normalisiert Zeilenumbrueche weg und findet ihn trotzdem. Gemessen wird die Pixelgroesse, damit
eine Aenderung an dieser Stelle sichtbar wird.

### `pdf_overlay` (P1, LibreOffice)

**Was gebaut wird.** Ein Absatz, ueber dem ein schwarzes Rechteck liegt: eine Zeichenform mit
`draw:fill-color="#000000"`, `style:wrap="run-through"` und `style:run-through="foreground"`, am
Absatz verankert. Der Marker `covered_text` steht in dem Absatz unter dem Balken.

**Beleg.** Im Inhaltsstrom der Seite steht der schwarz gefuellte Pfad **hinter** dem letzten
Textblock (gemessen: `ET` ... `0 0 0 rg` ... `f*`), der Balken liegt also ueber dem Text, und
beide Textleser lesen den Marker trotzdem. Genau das ist die Positivkontrolle: wer nur zudeckt,
schwaerzt nicht (Spike: 84 von 88).

### `pdf_struct_plain`, `pdf_struct_objstm`, `pdf_struct_linear`, `pdf_struct_encrypted` (Z18, qpdf)

**Eine Quelle, vier Strukturen.** Der Erzeuger baut **eine** Quell-PDF mit LibreOffice und ruft
darauf viermal qpdf auf; die Option ist der einzige Unterschied zwischen den vier Dateien.

```bash
qpdf --object-streams=disable  --compress-streams=n  quelle.pdf pdf_struct_plain.pdf
qpdf --object-streams=generate --compress-streams=y  quelle.pdf pdf_struct_objstm.pdf
qpdf --linearize                                     quelle.pdf pdf_struct_linear.pdf
qpdf --encrypt --user-password= --owner-password=zoo --bits=256 -- quelle.pdf pdf_struct_encrypted.pdf
```

**Warum die Quelle alle vier Marker traegt.** Die Klassentabelle gibt jeder Variante einen eigenen
Marker (04-02). "Dieselbe Quelldatei" und "vier verschiedene Marker" gehen nur zusammen, wenn die
Quelle alle vier traegt; dann unterscheidet die vier Dateien wirklich nur die qpdf-Option.

**Warum die Quelle Textmarken hat.** Jeder Marker steht zweimal: als sichtbarer Text (fuer
`pdf_text_two`) und als Name einer Textmarke. Die Quelle wird mit
`ExportBookmarksToPDFDestination=true` exportiert, die Textmarke wird also ein **benanntes Ziel**.
Ein benanntes Ziel ist ein gewoehnliches Objekt mit einer ASCII-Zeichenkette, und damit findet die
Rohsuche den Marker genau dort, wo die Klasse es verlangt: **im komprimierten Objektstrom** der
objstm-Variante. Ohne dieses Fahrzeug faende die Rohsuche gar nichts, weil LibreOffice den
Seitentext als Glyphen-IDs schreibt (Messung 1).

**Beleg je Variante.** Der Erzeuger haelt zwei Dinge fest und bricht ab, wenn eines fehlt:

* `--object-streams=generate`: der Fundort der Rohsuche ist ein **Strom** (`pdf_raw_stream:stream N`),
  nicht die Rohdatei; der Marker steht also wirklich im komprimierten Objektstrom.
* `--encrypt`: der Fund traegt die Flagge `decrypted`, der Marker wurde also erst nach der
  Entschluesselung mit leerem Benutzerkennwort gefunden; in den verschluesselten Rohbytes steht er
  nachweislich nicht.
* Jede Variante wird zusaetzlich **Kanal fuer Kanal** gemessen: die Rohsuche und `pdf_text_two`
  finden den Marker jeweils fuer sich allein. Das ist die Regel aus Fallgrube 1: keine mit qpdf
  gebaute Klasse haengt an libqpdf allein. Gemessen wird dabei ueber `CHANNELS`, nicht ueber
  `probe()`, denn ein auf die Rohsuche gekuerzter Eintrag ist genau der Fall, den `probe()` zu
  Recht nicht beurteilt.

**Normalisierungssperre.** `qpdf` wird nie auf eine Klasse mit `normalise: false` angewandt
(Z05 Signatur, P2 inkrementell, Z20 Acrobat inkrementell): qpdf schreibt die Datei vollstaendig neu
und entfernt damit genau die zweite Revision, die die Klasse ausmacht (Fallgrube 10, T-04-28). Die
Sperre steht im **Vorlauf** des Erzeugers, also bevor eine einzige Datei entsteht, und ein zweites
Mal unmittelbar vor jedem qpdf-Aufruf. Der Versuch endet mit Exit 2 und nennt den Schluessel.

### `neutral_pdf`, `neutral_docx`, `neutral_odt` (Gegenstuecke, LibreOffice)

**Was gebaut wird.** Dasselbe Grundgeruest, derselbe Behoerdentext, dieselben Schriften, keine
einzige Leckklasse. Jedes Gegenstueck traegt im sichtbaren Text einen eigenen Kanarienwert
(`body_text`), damit die Gegenkontrolle kein Happy Path ist: findet der Kanal einer Klasse hier
nichts, liegt das nicht daran, dass die Datei leer oder kaputt ist.

**Beleg.** Der eigene Marker wird ueber den eigenen Kanal gefunden (PDF: beide Textleser; DOCX:
`word/document.xml`; ODT: `content.xml`), und der Erzeuger prueft zusaetzlich, dass **kein Marker
eines anderen Eintrags** in der Datei steht (`foreign_markers=0`).

## Was der Lauf hinterlaesst

* `files/<key>.<pdf|odt|docx>` je Eintrag, vierzehn Dateien.
* `zoo-build.json`: Werkzeugversionen, je Eintrag Dateiname, Groesse, Dauer, gefundene Fundorte,
  Kanal und Stelle je Fundort, Flaggen, Ergebnis der Gegenkontrolle, Ergebnis je Kanal und die
  Messwerte des Rezepts. Keine Markerwerte, nur Fundorte und Stellen (T-04-04).
* Je Eintrag eine Zeile `ZOO-BUILD ...` im Lauf-Protokoll, dazu `ZOO-BUILD-TOOLS` und
  `ZOO-BUILD-TOTAL`.

Der Containertest `backend/tests/test_container_zoo_build.py` fuehrt den Klassennachweis im Lauf
ein zweites Mal, an denselben Dateien unter `PII_ZOO`, und schreibt die Messzeilen `L-04`, die
Plan 04-18 einsammelt.

## Von Hand nachbauen

1. Testabbild bauen: `docker build --target test -t pii-sandbox:test backend`.
2. Bauen und beweisen:
   `docker run --rm --network none --user 10001:10001 --entrypoint /app/.venv/bin/python -v "$PWD/ci:/ci:ro" -v "$PWD/zoo:/out" pii-sandbox:test -I /ci/zoo/build_ci.py /out`
3. Bruchstueck gegen die gebauten Dateien halten:
   `python3 ci/zoo/check_manifest.py ci/zoo --files "$PWD/zoo"`

Schritt 2 endet mit Exit 2, sobald eine Klasse sich nicht mehr beweist. Das ist der Befund, nicht
der Fehler des Zoos.
