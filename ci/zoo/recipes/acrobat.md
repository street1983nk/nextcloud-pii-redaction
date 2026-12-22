# Rezepte der Acrobat-Runde: die zwei Klassen, die Acrobat schreibt

Erzeuger: Adobe Acrobat von Hand auf dem Windows-Rechner (Plan 04-15, Owner-Aufgabe
nach D-04-02 vom 17.12.2026). Es gibt hier **kein** Skript: Acrobat hat keine
Kommandozeile fuer diese Handgriffe, also ist jeder Schritt unten einzeln
aufgeschrieben und wird einzeln abgehakt. Die Marker stehen ausschliesslich in
`ci/zoo/classes.json`; weder dieses Rezept noch ein Test nennt einen Kanarienwert
(T-04-04).

Zwei Klassen gehoeren zu dieser Runde:

| Klasse | Schluessel | Was die Datei belegt |
|---|---|---|
| Z19 | `pdf_acrobat_sanitize` | Eine Schwaerzungsmarkierung ist gesetzt, aber **nicht angewendet**: der Wert steht noch im Text unter der Markierung |
| Z20 | `pdf_acrobat_incremental` | Nach einer scheinbaren Bereinigung inkrementell gespeichert: die erste Revision traegt den alten Stand |

## Stand dieser Runde: Acrobat ist da, die Handarbeit fehlt

Am 22.12.2026 hat der Owner Acrobat Pro beschafft und installiert. Gemessen, nicht aus
seiner Meldung uebernommen:

| Pruefung | Ergebnis am 22.12.2026 |
|---|---|
| `C:\Program Files\Adobe\Acrobat DC\Acrobat\Acrobat.exe` | vorhanden |
| Dateiversion dieser Datei | `26.3.22210.0` |
| `winget list --id Adobe.Acrobat.Pro` | `Adobe Acrobat (64-bit)`, `26.003.22210` |

Die Lizenz ist ein Probe-Abo und laeuft **bis zum 29.12.2026**. Die Handarbeit muss
also in dieser Woche liegen; danach fehlt das Werkzeug wieder.

Die Handarbeit ist am 22.12.2026 gelaufen. Ergebnis beider Klassen, gemessen:

| Datei | Byte | Revisionen | Kanaele | Verfasser |
|---|---|---|---|---|
| `files/pdf_acrobat_sanitize.pdf` | 8099 | 2 | beide finden den Wert | Sachbearbeitung Fachbereich 3 |
| `files/acrobat_sanitized.pdf` | 4221 | 2 | **keiner findet etwas** | keiner |
| `files/pdf_acrobat_incremental.pdf` | 352259 | 2 | beide finden den Wert, `pdf_revisions` in der ERSTEN Revision (347808 Byte) | Sachbearbeitung Fachbereich 3 |

**Was Acrobats Bereinigung entfernt, jetzt gemessen statt vermutet.** Dieselbe Datei
vor und nach `Schwaerzungen anwenden` plus `Dokument bereinigen`: 8099 Byte werden
4221, 16 Objekte werden 13, die Redaktionsannotation verschwindet mitsamt `/Annots`,
und weder der Rohstromkanal noch die zwei Leseengines finden den Wert noch irgendwo.
Acrobat raeumt an dieser Stelle also vollstaendig auf. Die Luecke von Acrobat liegt
nicht im Bereinigen, sondern davor: im Speichern mit gesetzter, nicht angewendeter
Markierung, und im inkrementellen Speichern.

**Kein Nachbau.** Wird Acrobat nicht beschafft, werden
diese beiden Klassen nicht mit einem freien Werkzeug nachgebaut und als "Acrobat"
gefuehrt; sie bleiben dann offen und gehen als Befund in das Register von Plan 04-21
(T-04-41). Eine falsche Herkunftsangabe waere schlimmer als eine fehlende Datei: sie
wuerde eine Eigenschaft belegen, die niemand mehr nachpruefen kann.

Solange die Runde offen ist, traegt `ci/zoo/manifest.acrobat.json` keinen Eintrag und
`backend/tests/test_zoo_acrobat.py` ueberspringt jeden Fall dieser beiden Klassen mit
einem sichtbaren Grund (`pytest -rs`). Das Vollstaendigkeitstor in Plan 04-21 nennt
sie dann als offen; niemand wartet auf sie.

## Warum Version, Build, Betriebssystem und Datum zu jeder Datei gehoeren

Acrobat aktualisiert sich selbst, genauso wie Microsoft 365. "Mit Acrobat erzeugt"
ist ohne Build-Nummer in sechs Monaten eine wertlose Angabe: niemand kann dann noch
sagen, welche Fassung welche Struktur geschrieben hat, und ein veraendertes Verhalten
faellt nicht auf, sondern sieht aus wie ein Fehler im Pruefer. Jeder Eintrag in
`ci/zoo/manifest.acrobat.json` traegt deshalb `origin.version`, `origin.os`,
`origin.built` und `origin.recipe`, dazu `sha256` und `bytes`.

Diese Tabelle fuellt der Owner in derselben Sitzung aus, in der er die Dateien baut,
nicht danach aus dem Gedaechtnis:

| Angabe | Wert | Woher |
|---|---|---|
| Werkzeug | Adobe Acrobat Pro, Version `26.003.22210`, Dateiversion `26.3.22210.0` | am 22.12.2026 aus `Acrobat.exe` und `winget list` gelesen |
| Betriebssystem | Windows 11 Pro 10.0.26200 | Einstellungen > System > Info |
| Datum | _Tag der Handarbeit, noch offen_ | Tag der Runde, Format `JJJJ-MM-TT` |
| Erzeuger | Handgriffe nach diesem Rezept | dieses Rezept, Abschnitte Z19 und Z20 |

Die Version steht hier aus der Datei und nicht aus dem Menue, weil sie damit
nachpruefbar ist. Wenn `Hilfe > Info zu Adobe Acrobat` eine andere Zahl zeigt, gilt die
aus dem Menue und diese Tabelle wird berichtigt: dann hat sich Acrobat zwischen
Installation und Runde selbst aktualisiert, und genau dafuer steht das Feld hier.

`origin.version` ist die Angabe aus "Info zu Adobe Acrobat", vollstaendig
abgeschrieben, einschliesslich der Build-Nummer in Klammern. Eine gerundete Angabe
wie "Acrobat Pro 2026" ist keine Version.

## Keine Byte-Gleichheit, sondern Klassennachweis

Acrobat schreibt bei jedem Speichern neue Zeitstempel und eine neue Dokument-ID. Eine
byteweise Wiederholung ist ausgeschlossen und wird auch nicht verlangt. Versionierung
heisst hier dasselbe wie bei der Word-Runde der Stufe B: die Datei liegt fest, ihr
sha256 liegt fest, das Rezept liegt fest, und `backend/tests/test_zoo_acrobat.py`
belegt bei jedem Lauf erneut die Eigenschaft, fuer die die Datei da ist.

## Gegenkontrolle und ihre Grenze

Als Gegenstueck nennt die Klassentabelle fuer beide Klassen `neutral_pdf`. Diese Datei
gehoert zu Plan 04-10 (LibreOffice, Stufe A) und wird in jedem CI-Lauf neu gebaut, steht
also nicht im Baum. Im Baum steht `files/stage_b_neutral.pdf` aus der Word-Runde, und
`backend/tests/test_zoo_acrobat.py` fuehrt die Gegenkontrolle gegen diese Datei.

**Die Grenze dieser Gegenkontrolle, ausdruecklich benannt:** `stage_b_neutral.pdf` kommt
aus Word, nicht aus Acrobat. Sie belegt damit, dass die Kanaele der beiden Klassen in
einer Datei ohne die Klasse nichts finden, und sie belegt nicht, dass Acrobat eine
saubere Datei ohne diese Struktur schreibt. Die staerkere Gegenkontrolle entsteht erst
in der Runde selbst: die bereinigte Zweitfassung von Z19 (Schritt 5 unten) kommt aus
demselben Acrobat, aus derselben Sitzung und aus derselben Ausgangsdatei.

Dass die Gegenkontrolle wirklich gelesen wird und nicht nur stumm nichts meldet, haelt
ein eigener Test fest: `stage_b_neutral.pdf` traegt die Textmarke `ZOONEUTRALSTAGEB`
(kein Kanarienwert, darf deshalb hier stehen), und der Kanal findet sie. Ein leeres
Ergebnis aus einer leeren Datei waere keine Gegenkontrolle (Owner-Regel, kein Happy
Path).

## Die Ausgangsdatei kommt aus keinem Buero-Programm, und warum

Dieses Rezept nannte frueher Word oder LibreOffice fuer die Ausgangsdatei. Am 22.12.2026
gemessen, geht das nicht:

| Ausgangsdatei gebaut mit | `pdf_text_two` | `pdf_raw_stream` |
|---|---|---|
| LibreOffice 26.2.4.2, Schrift Carlito | findet den Wert | findet nichts |
| LibreOffice 26.2.4.2, Schrift auf Helvetica umgestellt | findet den Wert | findet nichts |
| `ci/zoo/build_acrobat_base.py` | findet den Wert | findet den Wert |

LibreOffice schreibt den Flaechentext als Glyphennummern einer Schriftteilmenge
(`<01020304...>Tj`), und eine Rohsuche kann einen Marker darin nicht erreichen, gleich
welche Schrift eingestellt ist. Die beiden Word-PDF im Baum bestehen `pdf_raw_stream`
nur deshalb, weil ihre Marker in einer Ueberschrift, einem Zielnamen und einem
Alternativtext stehen, also literal im Objektbereich; ihr gezeichneter Seitentext ist
genauso glyphenkodiert.

Beide Acrobat-Klassen verlangen `pdf_raw_stream` auf einen Wert im gezeichneten Text.
Die Ausgangsdatei muss den Text also lesbar tragen, und das verlangt eine der vierzehn
Standardschriften, referenziert statt eingebettet. Eine Ausgangsdatei aus PyMuPDF
koennte das in drei Zeilen, und genau das hat der Owner am 22.12.2026 verworfen ("der
sorgfaeltige Weg"): PyMuPDF ist die Bibliothek, die spaeter schwaerzt, und die
Gegenprobe traegt nie das Muster der Umsetzung. Deshalb rohe Bytes und gar keine
Bibliothek.

Der Erzeuger ist `ci/zoo/build_acrobat_base.py`, sein Test ist
`backend/tests/test_zoo_acrobat_base.py`, und dieser Test haelt mehr als die zwei
Kanaele: jede Datei traegt nur den Marker ihrer eigenen Klasse, die Suche antwortet
auch dann noch, wenn der Wert herausgenommen ist, zwei Laeufe geben dieselben Bytes,
kein Glyph steht ausserhalb des Satzspiegels, beide Leseengines geben jede Zeile samt
Umlauten zurueck, die Datei traegt eine Revision und keine Dokumentinformationen, und
jede Position der Querverweistabelle zeigt auf ihr Objekt.

**Die Grenze dieser Loesung, benannt statt verschwiegen:** Eine referenzierte
Standardschrift ist selbst untypisch. Echte Behoerdenexporte betten ihre Schriften ein,
und genau deshalb findet eine Rohsuche in ihnen keinen gezeichneten Text. Z19 in seiner
jetzigen Fassung ist damit nur an einer Datei belegbar, die in diesem einen Punkt
unueblich ist. Das ist ein Befund fuer Phase 5 und keine Eigenschaft von Acrobat: der
spaetere Pruefer darf sich auf den Rohstromkanal bei gezeichnetem Text nicht verlassen.

## Schritt 0 vor allem anderen: haelt Acrobat den Textstrom unveraendert?

Diese Frage entscheidet die ganze Runde und ist in dreissig Sekunden beantwortet. Wenn
Acrobat beim Speichern den vorhandenen Textstrom neu schreibt und dabei eine
Schriftteilmenge einbettet, ist `pdf_raw_stream` auch bei einer perfekten
Ausgangsdatei tot, und das faellt sonst erst nach der kompletten Handarbeit auf.

1. `acrobat_base_sanitize.pdf` in Acrobat oeffnen.
2. Nichts aendern. `Speichern unter` nach `acrobat_probe.pdf` im selben Arbeitsordner.
3. Messen lassen: findet `pdf_raw_stream` den Slot `marked_text` in `acrobat_probe.pdf`
   immer noch?

*Ergebnis, gemessen am 22.12.2026 an `acrobat_probe.pdf`:* **ja, der Text bleibt
lesbar.** Acrobat Pro 26.003.22210, nur geoeffnet und ohne jede Aenderung ueber
`Speichern unter` geschrieben:

| Messung | Ausgangsdatei | nach Acrobat |
|---|---|---|
| Groesse | 3987 Byte | 6215 Byte |
| `pdf_raw_stream` auf `marked_text` | gefunden, Fundort `raw` | gefunden, Fundort `stream 3` |
| `pdf_text_two` auf `marked_text` | gefunden, beide Engines | gefunden, beide Engines |
| eingebettete Schriftdatei (`/FontFile`) | keine | keine |
| Revisionen (`%%EOF`) | 1 | 2 |

Acrobat schreibt den Text also weiter lesbar, packt ihn aber in einen komprimierten
Strom; die Rohsuche erreicht ihn nach dem Entpacken. Die Standardschrift bleibt
referenziert und wird nicht eingebettet. Z19 ist damit mit Acrobat erfuellbar.

**Zweiter Befund derselben Messung, und er betrifft Z20:** Schon ein blosses
`Speichern unter` ohne jede Aenderung ergibt zwei `%%EOF`, weil Acrobat die Datei
linearisiert. Die Revisionszahl ist hier also noch weniger ein Beleg als bei Word. Die
erste Revision dieser Probe ist 436 Byte gross und traegt den Wert **nicht**
(`pdf_revisions` mit `revision: first` findet nichts und verweigert nichts): der
linearisierte Kopf ist keine Altfassung. Der Kanal laesst sich von einem gewoehnlichen
Speichern also nicht taeuschen, und genau das macht ihn als Beleg fuer Z20 brauchbar.

Faellt die Antwort bei einer spaeteren Acrobat-Version nein aus, wird die Runde
**nicht** trotzdem gelaufen. Dann ist Z19 in seiner jetzigen Fassung mit Acrobat nicht
erfuellbar, und das ist ein Befund fuer den Owner, keine Datei, die man trotzdem
einfriert.

## Markerhygiene

Der Owner tippt die Kanarienwerte beim Bauen aus `ci/zoo/classes.json` ab. Sie gehoeren
in den sichtbaren Text der Ausgangsdatei und **nie** in einen Dateinamen, nie in eine
Commit-Nachricht und nie in eine Testmeldung: ein Verzeichnislisting und ein Joblog
eines oeffentlichen Repositories sind fuer alle lesbar (T-04-04).

Die Ausgangsdateien (`*_base.pdf` unten) gehoeren **nicht** ins Repository. Sie bleiben
in einem Arbeitsordner ausserhalb des Baums. Eingecheckt wird nur, was in einem Manifest
steht oder in `backend/tests/test_zoo_stage_b.py` gepinnt ist; alles andere faengt das
Korpustor in `backend/tests/test_ci_corpus.py` ab.

## Z19 `pdf_acrobat_sanitize`: Markierung gesetzt, nicht angewendet

Werkzeug: Adobe Acrobat. Kanaele der Klasse: `pdf_raw_stream` und `pdf_text_two` auf den
Slot `marked_text`. `normalise` ist `true`.

Ursache in der Wirklichkeit: In Behoerdenakten liegt genau diese Datei haeufig vor. Ein
Sachbearbeiter markiert die Stellen mit dem Schwaerzungswerkzeug, speichert, und schickt
die Datei weg, ohne auf "Schwaerzungen anwenden" geklickt zu haben. Auf dem Bildschirm
sieht die Seite geschwaerzt aus; im Text steht der Wert unveraendert.

Handgriffe, in dieser Reihenfolge:

1. **Ausgangsdatei bauen.** `python3 ci/zoo/build_acrobat_base.py <arbeitsordner>`
   schreibt `acrobat_base_sanitize.pdf`, einen zweiseitigen Vermerk mit dem Kanarienwert
   des Slots `marked_text` im sichtbaren Flaechentext. Der Arbeitsordner liegt ausserhalb
   des Repositories; der Erzeuger verweigert einen Pfad im Baum.
   *Pruefschritt:* beide Kanaele der Klasse finden den Wert in der Ausgangsdatei. Findet
   ihn schon hier einer nicht, ist die Ausgangsdatei falsch und nicht Acrobat. Der Test
   `backend/tests/test_zoo_acrobat_base.py` haelt diesen Schritt bei jedem Lauf.
2. **Version notieren.** In Acrobat: Hilfe > Info zu Adobe Acrobat. Version und Build
   vollstaendig in die Tabelle oben schreiben, bevor die Datei angefasst wird.
   *Pruefschritt:* die Angabe traegt eine Build-Nummer, nicht nur einen Jahresnamen.
3. **Markierung setzen.** `acrobat_base_sanitize.pdf` in Acrobat oeffnen, Werkzeuge >
   Schwaerzen, "Zum Schwaerzen markieren", die Markierung ueber den Kanarienwert ziehen.
   **Nicht** auf "Anwenden" klicken.
   *Pruefschritt:* die Seite zeigt die Markierung; der Text darunter ist noch da
   (Acrobat zeigt ihn beim Verschieben der Markierung).
4. **Speichern unter.** Speichern unter > `pdf_acrobat_sanitize.pdf`.
   *Pruefschritt:* `ci/zoo/proof.py` findet den Slot `marked_text` ueber beide Kanaele
   der Klasse, und die Revisionszahl wird notiert (siehe Abschnitt zu den freien
   Werkzeugen: eine Zahl groesser eins allein belegt hier nichts).
5. **Bereinigte Zweitfassung als Gegenkontrolle.** Dieselbe Datei erneut oeffnen,
   Schwaerzungen anwenden, danach Werkzeuge > Schwaerzen > Dokument bereinigen, und als
   `acrobat_sanitized.pdf` speichern.
   *Pruefschritt:* **kein** Kanal findet den Slot `marked_text` mehr. Zusaetzlich
   notieren, was Acrobat dabei entfernt hat: Objektzahl, Stromzahl und Revisionszahl vor
   und nach dem Bereinigen. Das ist der Befund fuer Phase 5, nicht nur eine Pruefung.

**Grenze.** Solange Schritt 3 nicht gelaufen ist, gibt es diese Klasse nicht, und es
gibt auch keinen Ersatz: ein freies Werkzeug schreibt keine Acrobat-Schwaerzungsannotation,
und eine nachgebaute Annotation waere eine Behauptung ueber Acrobat, die niemand
nachpruefen kann. Der Eintrag entsteht in Plan 04-15 selbst, das Vollstaendigkeitstor in
Plan 04-21 fuehrt die Klasse bis dahin als offen.

**Nach der Runde nicht vergessen:** `acrobat_sanitized.pdf` ist eine eingefrorene Datei
**ohne** Manifestschluessel, denn die Klassentabelle ist geschlossen und waechst nicht.
Sie muss deshalb in `HELD_BACK_PINS` von `backend/tests/test_zoo_stage_b.py` mit sha256
und Byte-Zahl gepinnt werden. Ohne diesen Pin faerbt das Korpustor in
`backend/tests/test_ci_corpus.py` rot, und zwar zu Recht: es liest die Ausnahmen allein
aus diesen drei Zuweisungen dieses einen Moduls.

## Z20 `pdf_acrobat_incremental`: inkrementell gespeichert, erste Revision traegt den alten Stand

Werkzeug: Adobe Acrobat. Kanaele der Klasse: `pdf_revisions` auf die erste Revision und
`pdf_raw_stream`, beide auf den Slot `old_revision`. `normalise` ist `false`, und das ist
keine Geschmacksfrage: qpdf schreibt die Datei vollstaendig neu und entfernt dabei die
zweite Revision, also genau das, wofuer die Datei da ist (Pitfall 10, Sperre im Erzeuger
von Plan 04-10).

Ursache in der Wirklichkeit: Wer in Acrobat eine Seite veraendert und danach "Speichern"
statt "Speichern unter" drueckt, bekommt ein inkrementelles Update. Die neue Fassung
steht hinten dran, die alte bleibt vollstaendig davor stehen. Die Seite sieht bereinigt
aus, die Datei traegt den alten Stand weiter.

Handgriffe, in dieser Reihenfolge:

1. **Ausgangsdatei bauen.** Derselbe Lauf wie bei Z19 schreibt zugleich
   `acrobat_base_incremental.pdf`, mit dem Kanarienwert des Slots `old_revision` im
   sichtbaren Text.
   *Pruefschritt:* der Rohstromkanal findet den Wert, und die Revisionszahl der
   Ausgangsdatei ist **eins**, gemessen am 22.12.2026. Sie ist der Vergleichswert fuer
   alles Weitere: eine Zwei nach dem Speichern ist dann Acrobats Werk und nichts, was die
   Ausgangsdatei schon mitgebracht haette.
2. **Scheinbar bereinigen.** Die Datei in Acrobat oeffnen und den Wert verdecken, ohne das
   Schwaerzungswerkzeug anzuwenden: Werkzeuge > Kommentar > Zeichenwerkzeuge, ein gefuelltes
   Rechteck ueber den Wert, Fuellfarbe schwarz. Eine angewendete Schwaerzung waere hier
   falsch, weil sie den Wert wirklich entfernen wuerde.
   *Pruefschritt:* die Seite zeigt keinen Wert mehr.
3. **Speichern, nicht Speichern unter.** Strg+S beziehungsweise Datei > Speichern.
   *Pruefschritt:* die Revisionszahl ist um genau eins gestiegen, und `pdf_revisions` mit
   `revision: first` findet den Slot `old_revision`. Beide Zahlen, vorher und nachher,
   gehoeren ins Protokoll; eine Zahl allein belegt nichts.
4. **Datei ablegen.** Die Datei unveraendert als `pdf_acrobat_incremental.pdf` nach
   `ci/zoo/files/` kopieren. Nicht mit qpdf, nicht mit pypdf, nicht mit PyMuPDF anfassen:
   jeder vollstaendige Neuschrieb loescht die Eigenschaft.
   *Pruefschritt:* sha256 und Byte-Zahl rechnen und sofort in den Manifesteintrag
   schreiben, danach `ci/zoo/check_manifest.py` laufen lassen.

**Grenze.** Solange Schritt 3 nicht gelaufen ist, gibt es diese Klasse nicht. Die
Positivkontrolle P2 aus Plan 04-13 (inkrementelles Speichern wird als Leck erkannt) haengt
nur dann an dieser Datei, wenn JSignPdf dort nicht angehaengt hat; steht P2 schon auf
JSignPdf, ist diese Klasse zusaetzlich und nicht ersatzweise. Der Eintrag entsteht in Plan
04-15, das Vollstaendigkeitstor in Plan 04-21 fuehrt die Klasse bis dahin als offen.

## Was die freien Werkzeuge messbar anders machen

Dieser Abschnitt trennt zwei Dinge streng: was am 22.12.2026 **gemessen** ist, und was
ueber Acrobat erst nach der Runde gesagt werden darf.

**Gemessen, auf diesem Rechner, am 22.12.2026:**

| Befund | Messung |
|---|---|
| Der PDF-Export von Word schreibt schon bei **einem** Speichern zwei `%%EOF` | `stage_b_neutral.pdf` (27425 Byte): `%%EOF` an Position 27239 und 27420, zwei `startxref`, ein `/Prev` und ein `/XRefStm`. Gleiches Bild bei `pdf_structtree.pdf` und `pdf_named_dests.pdf` |
| Der PDF-Export von LibreOffice schreibt **eine** Revision | dieselbe `stage_b_neutral.docx`, mit LibreOffice 26.2.4.2 nach PDF ausgegeben (18138 Byte): ein `%%EOF` an Position 18132, ein `startxref`, kein `/Prev` |
| Ein vollstaendiger Neuschrieb entfernt die zweite Revision restlos | eine von Hand gebaute Datei mit zwei Revisionen (1063 Byte, Marke in der ersten Revision) nach `pypdf.PdfWriter(clone_from=...)`: 732 Byte, eine Revision, die Marke auch in der Rohsuche nicht mehr auffindbar |
| qpdf steht auf diesem Rechner nicht zur Verfuegung | `shutil.which("qpdf")` ist `None`; qpdf laeuft nur im Container (Debian trixie, siehe `recipes/stage_a.md`) |

**Was daraus folgt, und es widerspricht einer Annahme des Plans:** Die Revisionszahl
allein ist **kein** Beleg fuer ein inkrementelles Speichern mit altem Stand. Ein ganz
gewoehnlicher Word-Export traegt bereits zwei `%%EOF`, ein `/Prev` und ein `/XRefStm`,
weil Word eine Hybrid-Querverweistabelle schreibt. Der Beleg der Klasse Z20 ist deshalb
nicht "zwei Revisionen", sondern "der Wert steht in der ersten Revision", und genau so
urteilt `pdf_revisions` auch: in `stage_b_neutral.pdf` laeuft der Kanal durch, verweigert
nicht, und findet nichts. Der Plansatz "die zweite Revision traegt den alten Stand" ist
als Erklaerung richtig und als Pruefkriterium zu schwach; das Pruefkriterium steht oben
in Schritt 3 von Z20.

**Was ueber Acrobat noch nicht gesagt werden darf:** Was Acrobats Bereinigungslauf
entfernt und was er stehen laesst, ist auf diesem Rechner nicht gemessen und steht hier
deshalb nicht. Ein Satz dazu entsteht aus Schritt 5 von Z19, aus gezaehlten Objekten,
Stroemen und Revisionen vor und nach dem Bereinigen, und nicht aus der Dokumentation von
Adobe. Bis dahin ist diese Zeile leer, und sie bleibt lieber leer als falsch gefuellt.

## Drei Befunde der Runde, die keiner von uns vorher kannte

**1. Acrobat schreibt den Bearbeiternamen in jede Annotation.** Die erste Fassung von
Z19 trug `/T(Khaled Cherif)`, den Klarnamen des Owners, in der Redaktionsannotation.
Weder in den XMP-Metadaten noch sonstwo, aber dort. Fuer eine Behoerde heisst das: Wer
eine Datei mit Schwaerzungsmarkierungen oder Kommentaren herausgibt, verraet damit,
welcher Sachbearbeiter sie bearbeitet hat, auch wenn der Inhalt sauber ist. Die
Voreinstellung unter `Identitaet` half nicht, weil Acrobat den Namen aus dem
angemeldeten Konto nimmt und eine geaenderte Einstellung ohnehin nur auf neue
Anmerkungen wirkt; geaendert wurde er an der Annotation selbst, ueber
`Eigenschaften > Allgemein > Verfasser`. Beide eingefrorenen Dateien tragen jetzt
ausschliesslich `Sachbearbeitung Fachbereich 3`, ueber alle Revisionen geprueft.

**Pflicht fuer Phase 5:** Der Pruefer muss Annotationsfelder als eigene Quelle
personenbezogener Daten behandeln, nicht nur Seitentext, Metadaten und Altrevisionen.

**2. Die Klasse Z20 entsteht erst ab einer gewissen Dateigroesse.** Acrobat waehlt
zwischen vollstaendigem Neuschrieb und Anhaengen nach der Groesse der Datei:

| Datei beim Speichern mit Strg+S | Ergebnis |
|---|---|
| 6136 Byte | vollstaendig neu geschrieben, 1 Revision |
| 347130 Byte | angehaengt, 2 Revisionen, erste Revision ist das komplette Original |

Der Lauf mit 6 KB wurde mit abgeschalteter Option `"Speichern unter" optimiert fuer
schnelle Webanzeige` wiederholt und kam genauso heraus; die Einstellung entscheidet es
also nicht. Die Schwelle selbst ist nicht gemessen, sie liegt zwischen diesen beiden
Groessen, und sie einzugrenzen kostete je Versuch eine Handrunde. Deshalb traegt die
Ausgangsdatei von Z20 122 Seiten, die von Z19 zwei.

**Das ist der wichtigste Befund der Runde.** Ein Testkorpus aus kleinen Dateien haette
ein Acrobat gezeigt, das harmlos aussieht. Die bekannteste Behoerden-Leckklasse
ueberhaupt, die stehengebliebene Altrevision, waere nie aufgetreten. Echte Akten sind
nie so klein.

**3. Acrobat warnt, und die Warnung reicht nicht.** Beim Ueberdecken mit einem
schwarzen Rechteck zeigt Acrobat einen Hinweis, dass ein farbiger Balken den Inhalt
nicht loescht, und bietet `Jetzt schwaerzen` an. Der Hinweis laesst sich mit
`Nicht mehr anzeigen` dauerhaft abschalten. Ausserdem steht in den Voreinstellungen
unter `Ausgeblendete Informationen` die Option `Ueberlappende Inhalte beim Bereinigen
eines Dokuments nicht entfernen`, die ausgeblendete Informationen ausdruecklich stehen
laesst. Unsere App soll an dieser Stelle nicht warnen, sondern nachmessen: ein Hinweis,
den man wegklicken kann, ist keine Zusicherung.

## Was nach der Runde zu tun ist

1. sha256 und Byte-Zahl je Datei rechnen.
2. `ci/zoo/manifest.acrobat.json` mit beiden Eintraegen fuellen: `key`, `file`, `sha256`,
   `bytes`, `markers`, `proof`, `origin`, `licence`, `personal_data`, `normalise`, genau
   in der Form der Klassentabelle.
3. `acrobat_sanitized.pdf` in `HELD_BACK_PINS` von `backend/tests/test_zoo_stage_b.py`
   pinnen.
4. `python3 ci/zoo/check_manifest.py ci/zoo` laufen lassen: keine Befunde.
5. `cd backend && uv run pytest -q -rs tests/test_zoo_acrobat.py`: kein Ueberspringen mehr.
6. Die gezaehlten Werte aus Schritt 5 von Z19 und Schritt 3 von Z20 in das SUMMARY von
   Plan 04-15 schreiben, mit Kanal und Revisionszahl je Datei.
