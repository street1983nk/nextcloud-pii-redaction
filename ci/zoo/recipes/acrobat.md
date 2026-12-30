# Rezepte der Acrobat-Runde: die Klassen, die Acrobat schreibt

Erzeuger: Adobe Acrobat von Hand auf dem Windows-Rechner (Plan 04-15, Owner-Aufgabe
nach D-04-02 vom 17.12.2026). Es gibt hier **kein** Skript: Acrobat hat keine
Kommandozeile fuer diese Handgriffe, also ist jeder Schritt unten einzeln aufgeschrieben
und wird einzeln abgehakt (Ausnahme: Z04, siehe unten). Die Marker stehen ausschliesslich in
`ci/zoo/classes.json`; weder dieses Rezept noch ein Test nennt einen Kanarienwert
(T-04-04).

Zwei Klassen gehoeren zu dieser Runde:

| Klasse | Schluessel | Was die Datei belegt |
|---|---|---|
| Z19 | `pdf_acrobat_sanitize` | Eine Schwaerzungsmarkierung ist gesetzt, aber **nicht angewendet**: der Wert steht noch im Text unter der Markierung |
| Z20 | `pdf_acrobat_incremental` | Nach einer scheinbaren Bereinigung inkrementell gespeichert: die erste Revision traegt den alten Stand |

Seit der Signaturrunde vom selben Tag stehen zwei weitere Klassen in diesem Rezept. Sie
gehoeren zu Plan 04-13 und nicht zu 04-15, und sie stehen hier, weil der Owner-Entscheid
D-04-02 vom 17.12.2026 sie demselben Werkzeug und derselben Handrunde gegeben hat
("Statt des freien Ersatzes (JSignPdf plus qpdf) wird Acrobat beschafft, damit diese
Klasse mit dem Werkzeug entsteht, das Behoerden tatsaechlich einsetzen."):

| Klasse | Schluessel | Stand | Was die Datei belegt |
|---|---|---|---|
| Z05 | `pdf_signature` | eingefroren am 22.12.2026 | Name und Grund der Unterschrift tragen den Wert, und die **zweite** Unterschrift haengt eine Revision an. Der Titel der Klasse in der Klassentabelle ("die Signatur haengt eine zweite Revision an") ist unveraendert und gilt nach Befund 1 nur fuer eine bereits signierte Datei: die erste Unterschrift haengt nichts an |
| P2 | `pdf_incremental` | eingefroren am 22.12.2026, nach einem Tag offen | Positivkontrolle inkrementelles Speichern: der alte Stand steht gepackt in der ersten Revision |

Ihre Abschnitte stehen hinter Z20, ihre Befunde hinter den drei Befunden der ersten Runde.

Seit dem 23.12.2026 steht hier auch Z04 `pdf_named_dests` aus Plan 04-11, weil Word keinen
Namensbaum schreibt und Acrobat schon. Diese eine Datei entsteht nicht von Hand, sondern mit
`ci/zoo/build_acrobat_dests.ps1`; ihr Abschnitt steht hinter P2.

## Stand: beide Handrunden sind am 22.12.2026 gelaufen

Am 22.12.2026 hat der Owner Acrobat Pro beschafft und installiert. Gemessen, nicht aus
seiner Meldung uebernommen:

| Pruefung | Ergebnis am 22.12.2026 |
|---|---|
| `C:\Program Files\Adobe\Acrobat DC\Acrobat\Acrobat.exe` | vorhanden |
| Dateiversion dieser Datei | `26.3.22210.0` |
| `winget list --id Adobe.Acrobat.Pro` | `Adobe Acrobat (64-bit)`, `26.003.22210` |

Die Lizenz ist ein Probe-Abo und laeuft **bis zum 29.12.2026**. Danach fehlt das Werkzeug
wieder: keine der eingefrorenen Dateien laesst sich dann noch einmal herstellen, und eine
Klasse, die bis dahin nicht vorliegt, bleibt offen.

Die Handarbeit der ersten Runde (Z19 und Z20) ist am 22.12.2026 gelaufen, die der
Signaturrunde (Z05 und P2) am selben Tag; deren Zahlen stehen in ihren eigenen Abschnitten
weiter unten. Ergebnis der ersten Runde, gemessen:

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

**Kein Nachbau.** Keine dieser Klassen wird mit einem freien Werkzeug nachgebaut und als
"Acrobat" gefuehrt, auch dann nicht, wenn eine Datei verloren geht und die Lizenz
abgelaufen ist; sie waere dann offen und ginge als Befund in das Register von Plan 04-21
(T-04-41). Eine falsche Herkunftsangabe waere schlimmer als eine fehlende Datei: sie
wuerde eine Eigenschaft belegen, die niemand mehr nachpruefen kann.

`ci/zoo/manifest.acrobat.json` traegt seit dem 22.12.2026 alle vier Eintraege der Handrunden, und
`backend/tests/test_zoo_acrobat.py` ueberspringt keinen Fall mehr. Der Test ist so gebaut
geblieben, wie er fuer die offene Runde geschrieben wurde: fehlt ein Eintrag wieder,
ueberspringt jeder Fall dieser Klasse mit einem sichtbaren Grund (`pytest -rs`) und besteht
nie still.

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
| Datum | `2026-12-22`, beide Runden | Tag der Runde, Format `JJJJ-MM-TT` |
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
nicht an JSignPdf: D-04-02 hat JSignPdf durch Acrobat ersetzt, das Werkzeug wurde nie
bezogen und hat nie etwas angehaengt. P2 ist eine eigene Klasse der Signaturrunde (Abschnitt
P2 unten). Z20 und P2 belegen dieselbe Leckklasse an zwei verschiedenen Dateien: bei Z20
steht der alte Stand unkomprimiert vor dem angehaengten Teil, bei P2 gepackt. Z20 ist damit
zusaetzlich zu P2 da und nicht ersatzweise. Der Eintrag entsteht in Plan
04-15, das Vollstaendigkeitstor in Plan 04-21 fuehrt die Klasse bis dahin als offen.

## Die Signaturrunde vom 22.12.2026: Z05 und P2 aus Plan 04-13

Dieselbe Sitzung, dasselbe Acrobat Pro 26.003.22210 unter Windows 11 Pro 10.0.26200. Das
Signaturwoerterbuch beider Dateien nennt den Build selbst: `/Prop_Build` traegt
`/REx(2026.003.22210)` und als Anwendung `Adobe Acrobat (64-bit)`, gemessen an den Dateien
und nicht aus dem Menue abgeschrieben.

Die digitale ID der Runde ist selbstsigniert und liegt in einer Datei (PKCS#12, Acrobat
schreibt sie mit der Endung `.pfx`). Ihr Name ist der Kanarienwert des Slots `sign_cn`, ihre
E-Mail-Adresse `fachbereich3@musterbehoerde.invalid`. Laut Protokoll der Runde ist es ein
2048-Bit-RSA-Schluessel; das ist hier **nicht nachgemessen**. Die `.pfx`-Datei gehoert nie
ins Repository: `.gitignore` sperrt `*.pfx`, und `backend/tests/test_public_artifacts.py`
fuehrt die Endung unter den verbotenen.

Die Messzeilen der Runde, im Format von Plan 04-13. Sie folgen dem Protokoll der Runde; am
selben Tag an den Dateien nachgemessen und dabei um zwei Angaben ergaenzt (die angehaengten
Byte der zweiten Unterschrift, und die Trennung der zwei Zahlen bei P2):

```
ZOO-REVISIONS key=pdf_signature schritt=erste_unterschrift_klein before=1 after=1 tool=Acrobat basis=signatur_basis_klein.pdf(3978) ergebnis=pdf_signature_klein.pdf(71772) basis_ist_praefix=nein
ZOO-REVISIONS key=pdf_signature schritt=erste_unterschrift_gross before=1 after=1 tool=Acrobat basis=signatur_basis_gross.pdf(347803) ergebnis=pdf_signature_gross.pdf(118376) basis_ist_praefix=nein
ZOO-REVISIONS key=pdf_signature schritt=zweite_unterschrift before=1 after=2 tool=Acrobat basis=pdf_signature_klein.pdf(71772) ergebnis=pdf_signature.pdf(82607) basis_ist_praefix=ja angehaengt_bytes=10835
ZOO-REVISIONS key=pdf_incremental schritt=erste_unterschrift before=1 after=1 tool=Acrobat basis=inkrementell_basis.pdf(347809) ergebnis=inkrementell_signiert_vorher.pdf(118344) basis_ist_praefix=nein
ZOO-REVISIONS key=pdf_incremental schritt=ueberdecken_und_speichern before=1 after=2 tool=Acrobat basis=inkrementell_signiert_vorher.pdf(118344) ergebnis=pdf_incremental.pdf(122661) basis_ist_praefix=ja angehaengt_bytes=4317 hinter_erstem_eof=4319
```

Bei P2 sind es 4317 Byte gegenueber der einfach signierten Fassung (118344 auf 122661) und
4319 Byte hinter dem ersten `%%EOF`: die signierte Fassung endet zwei Byte hinter ihrem
`%%EOF`. Beide Zahlen stimmen, sie messen Verschiedenes.

Die Kanaele, **jeder einzeln gefragt**. Zuerst der Stand vom Vormittag des 22.12.2026, mit dem
Messgeraet, wie es bis dahin war:

```
PROBE key=pdf_signature datei=pdf_signature.pdf kanal=pdf_revisions:second found=sign_cn,sign_reason missing=- refused=-
PROBE key=pdf_signature datei=pdf_signature.pdf kanal=pdf_raw_stream found=sign_cn,sign_reason missing=- refused=- ort=raw
PROBE key=pdf_signature datei=pdf_signature.pdf kanal=pdf_revisions:first found=sign_cn,sign_reason missing=- refused=-
PROBE key=pdf_incremental datei=pdf_incremental.pdf kanal=pdf_revisions:first found=- missing=old_revision refused=-
PROBE key=pdf_incremental datei=pdf_incremental.pdf kanal=pdf_raw_stream found=old_revision missing=- refused=- ort=stream 3
```

Und dieselbe Datei von P2, nachdem der Revisionskanal die Stroeme seiner Revision entpackt
(Owner-Freigabe vom selben Tag, Befund 5 unten). Fuer Z05 und Z20 hat sich nichts geaendert:

```
PROBE key=pdf_incremental datei=pdf_incremental.pdf kanal=pdf_revisions:first found=old_revision missing=- refused=- ort=first stream 3
PROBE key=pdf_incremental datei=pdf_incremental.pdf kanal=pdf_raw_stream found=old_revision missing=- refused=- ort=stream 3
PROBE key=pdf_incremental datei=pdf_incremental.pdf kanal=pdf_revisions:second found=- missing=old_revision refused=-
```

Die dritte Zeile ist kein Kanal der Klasse, sondern die Gegenrichtung: im angehaengten Teil
steht der Wert nicht, weder roh noch gepackt.

Warum einzeln: `probe()` fragte bis zum 22.12.2026 einen spaeteren Kanal nur nach den Slots,
die ein frueherer nicht gefunden hatte, und meldete die Summe. Mit dem ganzen Eintrag kam P2
als `found=old_revision missing=- refused=-` zurueck, und nur der Fundort verriet, dass der
Revisionskanal stumm geblieben war. Seitdem fragt `probe()` jeden Kanal nach allen seinen
Slots und sagt je Kanal, was er fand. Das ist Befund 5 unten.

Die Ausgangsdateien schreibt `ci/zoo/build_acrobat_base.py` mit, und
`backend/tests/test_zoo_acrobat_base.py` haelt sha256 und Byte-Zahl jeder der drei fest:
`signatur_basis_klein.pdf` (3978 Byte, 2 Seiten) und `signatur_basis_gross.pdf` (347803 Byte,
122 Seiten) tragen keinen Wert, `inkrementell_basis.pdf` (347809 Byte, 122 Seiten) traegt den
Wert des Slots `old_revision` im gezeichneten Text.

## Z05 `pdf_signature`: zweimal signiert, die zweite Unterschrift haengt an

Werkzeug: Adobe Acrobat. Kanaele der Klasse: `pdf_revisions` auf die **zweite** Revision und
`pdf_raw_stream`, beide auf die Slots `sign_reason` und `sign_cn`. `normalise` ist `false`,
aus demselben Grund wie bei Z20.

Ursache in der Wirklichkeit: Eine Unterschrift bringt Angaben in die Datei, die auf keiner
Seite stehen. Der Name des Unterzeichners steht im Signaturwoerterbuch und im Zertifikat,
der Grund im Signaturwoerterbuch. Wer die Seiten schwaerzt und die Unterschrift stehen
laesst, gibt beides weiter.

Handgriffe, in dieser Reihenfolge:

1. **Ausgangsdatei bauen.** `python3 ci/zoo/build_acrobat_base.py <arbeitsordner>` schreibt
   `signatur_basis_klein.pdf`. Sie traegt keinen Wert: beide Werte dieser Klasse kommen aus
   der Unterschrift.
   *Pruefschritt:* eine Revision, keine Signatur, kein Marker der Tabelle. Der Test
   `backend/tests/test_zoo_acrobat_base.py` haelt das.
2. **Digitale ID anlegen.** Selbstsigniert, in einer Datei, Name = Wert des Slots `sign_cn`
   aus `ci/zoo/classes.json`, E-Mail `fachbereich3@musterbehoerde.invalid`. **Nicht** eine
   der digitalen IDs nehmen, die Acrobat zuerst anbietet: das sind die des Windows-Kontos
   (Befund 4).
   *Pruefschritt:* die `.pfx`-Datei liegt im Arbeitsordner und nicht im Baum.
3. **Erste Unterschrift.** Die Ausgangsdatei mit dieser ID signieren, Grund = Wert des Slots
   `sign_reason`, Ergebnis `pdf_signature_klein.pdf`.
   *Pruefschritt:* Revisionen vorher und nachher zaehlen. Gemessen: 1 und 1, die Datei ist
   neu geschrieben (3978 werden 71772 Byte, die Ausgangsdatei ist kein Byte-Praefix). Die
   erste Unterschrift allein ergibt die Klasse also **nicht** (Befund 1).
4. **Zweite Unterschrift.** Die signierte Datei ein zweites Mal signieren, dieselbe ID,
   derselbe Grund, Speichern unter `pdf_signature.pdf`.
   *Pruefschritt:* Revisionen 1 und 2, die einfach signierte Fassung ist Byte fuer Byte der
   Anfang der neuen Datei, 10835 Byte sind angehaengt. Danach beide Kanaele der Klasse
   **einzeln** fragen.
5. **Datei ablegen.** Unveraendert als `pdf_signature.pdf` nach `ci/zoo/files/` kopieren, nie
   mit qpdf, pypdf oder PyMuPDF anfassen.
   *Pruefschritt:* sha256 und Byte-Zahl in den Manifesteintrag, danach
   `ci/zoo/check_manifest.py`.

Was die eingefrorene Datei traegt, gemessen am 22.12.2026 (82607 Byte, sha256 im Manifest):

| Messung | Ergebnis |
|---|---|
| Revisionen | 2, die erste 71770 Byte bis einschliesslich `%%EOF` |
| `pdf_revisions` auf die zweite Revision, allein | findet `sign_cn` und `sign_reason` |
| `pdf_raw_stream`, allein | findet `sign_cn` und `sign_reason`, Fundort `raw` |
| `pdf_revisions` auf die erste Revision, allein | findet ebenfalls beide: schon die erste Unterschrift trug Name und Grund |
| Form der Werte | `sign_reason` als Klartext im Signaturwoerterbuch; `sign_cn` als Klartext dort und hex-kodiert im Zertifikat (`/Contents`) |
| Signaturwoerterbuecher (`/Type /Sig`) | 2, davon 1 in der zweiten Revision |
| Signaturfelder | `Signature2` und `Signature3` |
| Marker anderer Klassen | keiner |

**Gegenkontrolle, ohne zweite Datei.** Die einfach signierte Fassung braucht keinen eigenen
Platz im Baum: sie ist die ersten 71772 Byte der eingefrorenen Datei. Der Test schneidet
sie ab, haelt ihr sha256 gegen das der Datei aus der Runde, und misst an ihr das Bild der
ersten Unterschrift: eine Revision, der Revisionskanal verweigert ("the file carries no
second revision"), der Rohstromkanal findet beide Werte trotzdem. Die Verweigerung liegt
also an der Revision und nicht an einer Datei, die niemand lesen kann. Dazu die
Gegenkontrolle aller Acrobat-Klassen gegen `stage_b_neutral.pdf` wie oben.

**Hygiene, als Positivliste gemessen.** Der Test fragt nicht, ob ein bestimmter Name fehlt,
sondern ob alles, was da steht, bekannt ist. Er sammelt jeden Text, der eine Person nennen
kann: die Personenschluessel jedes Woerterbuchs (`/T`, `/Name`, `/Author`, `/Creator`,
`/Producer`, `/ContactInfo`, `/Location`, `/Reason`, `/Title`, `/Subject`, `/Keywords`) als
Literal und als Hex-Zeichenkette, roh und in jedem entpackten Strom, dazu `dc:creator` der
XMP-Metadaten und jede Zeichenkette jedes Signaturbehaelters (`/Contents`), das sind Subject
und Issuer jedes Zertifikats samt Adresse. Erlaubt sind die Kanarienwerte der Tabelle, die
Feldnamen `Signature` mit Nummer, `Sachbearbeitung Fachbereich 3`, die Adresse
`fachbereich3@musterbehoerde.invalid`, das Land `DE` der digitalen ID und der leere Wert.

Gemessen an dieser Datei: die Felder tragen `Signature2`, `Signature3` und die zwei Werte der
Klasse; das Zertifikat traegt den Wert von `sign_cn`, die Adresse und `DE`; ein `dc:creator`
gibt es nicht. Die Adresse ist die einzige der Datei und steht in keinem Rohbyte, nur im
dekodierten Zertifikat. Im Test steht kein Name und kein Fingerabdruck eines Namens. Die
Positivkontrolle pflanzt einen fremden Text in jedes dieser Felder, in beiden Schreibweisen,
in die Metadaten und in ein Zertifikat, und jedes Mal ist die Liste rot
(`test_a_foreign_text_planted_in_any_person_field_makes_the_list_red`).

**Grenze.** Die Datei belegt, dass eine **zweite** Unterschrift anhaengt und dass Name und
Grund danach lesbar in der Datei stehen. Sie belegt nicht, dass eine Unterschrift von sich
aus anhaengt: gemessen tut die erste das nicht. Der Titel der Klasse in der Klassentabelle
("die Signatur haengt eine zweite Revision an") gilt also nur fuer eine bereits signierte
Datei. Ausserdem ist die ID selbstsigniert und liegt in einer Datei; was eine
Signaturkarte oder ein Zeitstempeldienst zusaetzlich in die Datei schreibt, ist nicht
gemessen.

## P2 `pdf_incremental`: signiert, ueberdeckt, gespeichert; der alte Stand steht gepackt davor

Werkzeug: Adobe Acrobat. Kanaele der Klasse: `pdf_revisions` auf die **erste** Revision und
`pdf_raw_stream`, beide auf den Slot `old_revision`. `normalise` ist `false`.

Ursache in der Wirklichkeit: dieselbe wie bei Z20, an einer Datei, wie sie wirklich vorkommt.
Eine signierte Akte wird nachtraeglich "geschwaerzt", indem jemand ein schwarzes Rechteck
ueber die Stelle zieht und speichert. Acrobat haengt das an, und der Stand mit dem lesbaren
Wert bleibt vollstaendig davor stehen.

Handgriffe, in dieser Reihenfolge:

1. **Ausgangsdatei bauen.** `inkrementell_basis.pdf` aus demselben Erzeuger, 347809 Byte,
   mit dem Wert des Slots `old_revision` im sichtbaren Text.
   *Pruefschritt:* eine Revision, der Wert steht roh im Inhaltsstrom.
2. **Einmal signieren**, dieselbe digitale ID wie bei Z05, ohne Grund. Ergebnis
   `inkrementell_signiert_vorher.pdf`, 118344 Byte.
   *Pruefschritt:* Revisionen vorher und nachher 1 und 1. Acrobat schreibt auch diese Datei
   beim ersten Signieren neu und packt dabei ihre Stroeme: ab hier traegt kein Rohbyte den
   Wert mehr.
3. **Ueberdecken.** Ein gefuelltes schwarzes Rechteck ueber den Wert, Verfasser auf
   `Sachbearbeitung Fachbereich 3` gestellt. Acrobat warnt und laesst es mit `Hervorheben
   fortfuehren` zu (Befund 3).
   *Pruefschritt:* die Seite zeigt keinen Wert mehr.
4. **Speichern mit Strg+S.** Ergebnis `pdf_incremental.pdf`, 122661 Byte.
   *Pruefschritt:* Revisionen 1 und 2, die signierte Fassung ist Byte-Praefix, 4317 Byte
   sind angehaengt. Danach beide Kanaele der Klasse **einzeln** fragen.
5. **Datei ablegen.** Unveraendert nach `ci/zoo/files/` kopieren, nie mit qpdf, pypdf oder
   PyMuPDF anfassen.
   *Pruefschritt:* sha256 und Byte-Zahl in den Manifesteintrag, danach
   `ci/zoo/check_manifest.py`.

Was die eingefrorene Datei traegt, gemessen am 22.12.2026 (122661 Byte, sha256 im Manifest):

| Messung | Ergebnis |
|---|---|
| Revisionen | 2, die erste 118342 Byte bis einschliesslich `%%EOF` |
| Wo der Wert steht | nur in der ersten Revision, in einem FlateDecode-Strom (`stream 3`, Offset 2547, 833 Byte gepackt); kein Rohbyte der Datei traegt ihn |
| Angehaengter Teil | 4319 Byte hinter dem ersten `%%EOF`, 7 Objekte, `/Subtype` Square, Popup, Form und XML; der Wert steht dort nicht, weder roh noch gepackt |
| `pdf_revisions` auf die erste Revision, allein | findet `old_revision`, Fundort `first stream 3` |
| `pdf_raw_stream`, allein | findet `old_revision`, Fundort `stream 3` |
| `pdf_revisions` auf die zweite Revision (Gegenrichtung, kein Kanal der Klasse) | findet nichts, verweigert nichts |
| Messseite `ci/eval/e2_scan.py` | urteilt `leaks` und nennt `pdf_revisions` mit der Revision `first`, dazu `pdf_raw_stream` und `pdf_text_two` |
| Fremder Marker | die Datei traegt ueber `/Name` und das Zertifikat auch den Wert des Slots `sign_cn` der Klasse Z05, weil dieselbe digitale ID signiert hat. Das ist benannt und per Test gehalten, kein anderer Marker der Tabelle steht in ihr |
| Verfasser der Anmerkung | `Sachbearbeitung Fachbereich 3` |
| Personenfelder (Positivliste wie bei Z05) | `Signature2`, der Verfasser der Anmerkung und der Wert von `sign_cn`; im Zertifikat derselbe Wert, die Adresse und `DE`; kein `/Reason`, kein `dc:creator` |

**Ein Tag offen, und warum.** Am Vormittag des 22.12.2026 fand `pdf_revisions` in dieser
Datei nichts: der Kanal zaehlte `%%EOF` und suchte in den Rohbytes der gewaehlten Revision,
und Acrobats erste Unterschrift hatte genau diese Revision komprimiert (347809 Byte werden
118344). Die Datei wurde deshalb nicht eingefroren und kein Kanal der Tabelle gelockert. Der
Owner hat am selben Tag freigegeben, dass der Kanal die Stroeme seiner Revision entpackt, mit
der begrenzten Stromlese des Rohstromkanals. Erst danach kam die Datei in den Baum. Die
Kanaele der Klasse in `classes.json` sind unveraendert.

**Gegenkontrolle, ohne zweite Datei.** Wie bei Z05: die einfach signierte Fassung sind die
ersten 118344 Byte der eingefrorenen Datei, der Test haelt ihr sha256 gegen das der Datei aus
der Runde und misst an ihr eine Revision, die Verweigerung des Revisionskanals und den Fund
ueber den Rohstromkanal. Dazu die Gegenrichtung am angehaengten Teil, mit der Kontrolle, dass
er wirklich gelesen wird (er traegt die Anmerkung).

**Grenze.** Die Datei belegt eine Altrevision, die **gepackt** vor dem angehaengten Teil
steht. Sie belegt sie an einer Datei, deren erste Revision Acrobat selbst geschrieben hat,
und das unterscheidet sie von Z20. Gezaehlt wird die Revision weiter byteweise am ersten
`%%EOF`: eine Datei, in deren gepacktem Strom diese fuenf Bytes zufaellig stehen, wuerde an
der falschen Stelle geschnitten, und der Kanal verweigert dann, weil der Strom nicht endet.
`ci/zoo/check_manifest.py --strict` nennt die Klasse seit dem 22.12.2026 nicht mehr als offen.

## Z04 `pdf_named_dests`: der Anker einer Webseite wird ein Schluessel im Namensbaum

- **Werkzeug:** Adobe Acrobat 26.003.22210, Umwandlung einer HTML-Datei in PDF, gesteuert ueber
  die eigene OLE-Schnittstelle (`AcroExch.AVDoc.Open` auf die HTML-Datei, `PDDoc.Save` mit
  `PDSaveFull`). Der Erzeuger im Dokument heisst `Acrobat Web Capture 15.0`.
- **Schritt:** `powershell -NoProfile -ExecutionPolicy Bypass -File ci/zoo/build_acrobat_dests.ps1
  -Out <Ordner>`. Acrobat darf dabei nicht schon laufen. Gebaut am 23.12.2026, 70781 Byte.
- **Was das Skript schreibt:** eine Seite mit einer Ueberschrift, deren `id` der Marker ist. Es
  zeigt absichtlich kein Verweis darauf: mit Verweis steht der Name dreimal in der Datei, im
  Baum, im Sprungziel des Verweises und in dessen Adresse (gemessen), ohne genau einmal.
- **Wer einen Namensbaum schreibt, am 23.12.2026 an erzeugten Dateien gemessen:**

| Werkzeug | Wo das benannte Ziel steht |
|---|---|
| Microsoft Word 16.0 | nirgends, nur Lesezeichen mit direktem Ziel |
| LibreOffice 26.2.4.2 (`ExportBookmarksToPDFDestination`) | `/Dests` im Katalog, die Form von PDF 1.1 |
| Chromium (Skia m159) | `/Dests` im Katalog |
| reportlab 4.5.1 | `/Dests` im Katalog |
| Adobe Acrobat, Umwandlung einer Webseite | **`/Names` mit `/Dests`, der Namensbaum von PDF 1.2** |

  ISO 32000-1, 12.3.2.3, beschreibt beide Formen; Tabelle 31 nennt den Namensbaum unter
  `/Names`, Tabelle 28 das alte Verzeichnis unter `/Dests`.
- **Nachweis:** `pdf_structure` findet `dest_name` unter `names_dests`, `pdf_raw_stream` findet
  ihn roh. Der Schluessel ist kein reiner Text: Acrobat stellt dem Ankernamen 16 Byte voran, die
  `/ID` des Seitensatzes, zu dem er gehoert. Beide Kanaele suchen den Wert darin und nicht den
  ganzen Schluessel. Gegenprobe mit dem zweiten Leser: pdfminer.six schlaegt den Schluessel im
  Baum nach und landet auf der Seite. Nimmt man den Baum aus dem Katalog, schweigt
  `pdf_structure`, und der Rohkanal findet den Wert weiter.
- **Grenze, gemessen:** Acrobat schreibt den vollen Pfad der Quelle in die Fusszeile, in den
  zweiten Namensbaum `/URLS` und bei einem Verweis in dessen Adresse. Das Skript baut deshalb
  in `C:\Users\Public\Documents\zoo-z04` und loescht den Ordner danach; ein Test haelt fest,
  dass die Datei keinen anderen Pfad und keine Person nennt.
- **Verworfene Wege:** Distiller fragt vor dem ersten Lauf nach der Vertrauenswuerdigkeit der
  Quelle, und diese Frage beantwortet kein Skript; die PDFMaker-Schnittstelle in Word brach
  dreimal mit einem Absturz von Word ab.
- **Ursache in der Wirklichkeit:** Textmarken und Anker heissen in Fachverfahren oft nach
  Aktenzeichen oder Personen, und der Name ueberlebt jede Schwaerzung, die nur Seiten ansieht.

---

## Was die freien Werkzeuge messbar anders machen

Dieser Abschnitt trennt zwei Dinge streng: was am 22.12.2026 **gemessen** ist, und was
ueber Acrobat erst nach der Runde gesagt werden darf.

**Gemessen, auf diesem Rechner, am 22.12.2026:**

| Befund | Messung |
|---|---|
| Der PDF-Export von Word schreibt schon bei **einem** Speichern zwei `%%EOF` | `stage_b_neutral.pdf` (27425 Byte): `%%EOF` an Position 27239 und 27420, zwei `startxref`, ein `/Prev` und ein `/XRefStm`. Gleiches Bild bei `pdf_structtree.pdf` und `pdf_named_dests.pdf`. Nachgemessen am 26.12.2026 an den neu gebauten Dateien (Plan 04-41, Word 16.0.20625.20254): 27430 Byte, `%%EOF` an Position 27244 und 27425, sonst gleich; `pdf_structtree.pdf` 34069 Byte, `%%EOF` an 33883 und 34064 |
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
Z19 trug `/T([Klarname des Owners])`, den Klarnamen des Owners, in der Redaktionsannotation.
Weder in den XMP-Metadaten noch sonstwo, aber dort. Fuer eine Behoerde heisst das: Wer
eine Datei mit Schwaerzungsmarkierungen oder Kommentaren herausgibt, verraet damit,
welcher Sachbearbeiter sie bearbeitet hat, auch wenn der Inhalt sauber ist. Die
Voreinstellung unter `Identitaet` half nicht, weil Acrobat den Namen aus dem
angemeldeten Konto nimmt und eine geaenderte Einstellung ohnehin nur auf neue
Anmerkungen wirkt; geaendert wurde er an der Annotation selbst, ueber
`Eigenschaften > Allgemein > Verfasser`. Beide eingefrorenen Dateien tragen jetzt
ausschliesslich `Sachbearbeitung Fachbereich 3`, ueber alle Revisionen geprueft.
Name am 26.12.2026 durch den Platzhalter ersetzt (Plan 04-41, B1).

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

## Fuenf Befunde der Signaturrunde

Die ersten vier stehen so im Protokoll der Runde vom 22.12.2026, der fuenfte kam bei der
Nachmessung am selben Tag dazu.

**1. Die erste Unterschrift haengt nichts an.** Die ERSTE Unterschrift in Acrobat haengt
nichts an. Sie schreibt die Datei vollstaendig neu, klein (3978 B) wie gross (347803 B):
eine Revision. Die Annahme "eine digitale Unterschrift haengt zwingend eine Revision an"
ist fuer die erste Unterschrift falsch. Das war Annahme A3 der Recherche und die offene
Bedrohung T-04-37 von Plan 04-13; sie ist jetzt gemessen, und zwar mit dem Ergebnis nein.

**2. Auf einer signierten Datei haengt Acrobat an.** Ist die Datei bereits signiert, haengt
Acrobat an: die zweite Unterschrift (Speichern unter) und eine Anmerkung mit Strg+S ergeben
je eine zweite Revision, die signierte Fassung ist Byte fuer Byte der Anfang der neuen
Datei. Anders als bei Z20 entscheidet hier nicht die Dateigroesse, sondern die vorhandene
Unterschrift.

*Grenze dieses Befundes, bei der Nachmessung benannt:* Die Runde enthaelt keine unsignierte
Datei zwischen 6136 und 347130 Byte, die mit Strg+S gespeichert wurde, und die signierten
Dateien sind 71772 und 118344 Byte gross. Fuer das Speichern mit Strg+S trennt die Messung
die zwei Ursachen, Groesse und vorhandene Unterschrift, deshalb nicht sauber. Gemessen ist:
das erste Signieren schreibt auch bei 347803 Byte neu, also bei einer Groesse, bei der
Strg+S angehaengt hat; und jedes Speichern auf einer bereits signierten Datei hat
angehaengt.

**3. Acrobat warnt und laesst es zu.** Acrobat warnt beim Ueberdecken ("fuehrt nicht zu
einer dauerhaften Loeschung"), laesst es mit "Hervorheben fortfuehren" aber zu.

**4. Acrobat bietet zuerst die Identitaet des Kontos an.** Acrobat bietet beim Signieren
zuerst die digitalen IDs des Windows-Kontos an (GUID-Namen). Sie wurden NICHT benutzt. Wer
hier ohne hinzusehen bestaetigt, schreibt eine Identitaet seines Rechners in die Datei.

**5. Der Revisionskanal sah eine komprimierte Altrevision nicht, und der Sammelaufruf
verdeckte es.** `pdf_revisions` zaehlte `%%EOF` und suchte in den Rohbytes der gewaehlten
Revision, ohne einen Strom zu entpacken. Acrobat komprimiert, sobald es eine Datei neu
schreibt (gemessen: 347809 Byte werden beim ersten Signieren 118344). In der Datei von P2
steht der Wert deshalb nur gepackt in der ersten Revision, und der Kanal fand ihn nicht:
einzeln gefragt `found=-`, keine Verweigerung, waehrend `pdf_raw_stream` ihn in `stream 3`
fand. Zwei Dinge folgten daraus, und keines ist eine Eigenschaft von Acrobat:

- **`probe()` verdeckte einen stummen Kanal.** Es fragte einen spaeteren Kanal nach dem, was
  ein frueherer nicht gefunden hatte, und meldete die Summe. Ein Nachweis ueber mehrere
  Kanaele ist erst einer, wenn jeder Kanal einzeln gefragt wurde.
- **Pflicht fuer Phase 5:** Echte Altrevisionen sind in der Regel komprimiert. Ein Pruefer,
  der Rohbytes zaehlt oder vergleicht, uebersieht sie. Er muss die Stroeme jeder Revision
  entpacken. Der einzige Grund, warum der Revisionskanal bei Z20 schon vorher fand, ist die
  von Hand gebaute Ausgangsdatei mit unkomprimiertem Text; das ist dieselbe Unueblichkeit,
  die oben fuer den Rohstromkanal benannt ist.

**Was daraufhin am Messgeraet geaendert wurde** (Owner-Freigabe vom 22.12.2026):

1. `pdf_revisions` liest auch die gepackten Stroeme seiner Revision, mit der begrenzten
   Stromlese des Rohstromkanals und ohne zweite Entpackroutine. Was es in der Revision nicht
   lesen kann, ist eine Verweigerung mit Stromnummer und nie ein stilles "nicht gefunden".
2. `probe()` fragt jeden Kanal nach allen Slots, die er nennt, und das Ergebnis traegt je
   Kanal, was er fand. Eine Klasse gilt nur als bewiesen, wenn jeder Kanal jeden seiner Slots
   findet. Der Test, der die Verdeckung zeigte, heisst jetzt
   `test_probe_shows_a_mute_channel_itself` und haelt das Gegenteil.
3. Jeder Kanal jeder Klassendatei wird bei jedem Lauf einzeln gefragt
   (`test_every_channel_of_every_class_file_finds_every_slot_it_names`).

Das Audit dazu, am 22.12.2026: von 20 Kanaelen der Klassendateien im Baum waren 4 stumm.
Einer war dieser, einer ist die Bild-OCR von Z07 ohne Leseengine auf diesem Rechner, und zwei
sind Kanaele, die ihren Slot in einer Word-Datei nie finden koennen (Z01 und Z04). Dazu
kommen drei der Stufe A (Z02, Z06, P1). Die fuenf letzten standen einen Tag als benannte offene
Befunde in `ci/zoo/open_findings.json` und sind seit dem 23.12.2026 geschlossen, ohne dass die
Tabelle etwas verloren haette: der Rohkanal liest Glyphennummern, der Strukturkanal liest
Lesezeichen, und Z04 kommt aus Acrobat. Die Rezepte nennen je den Grund.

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
