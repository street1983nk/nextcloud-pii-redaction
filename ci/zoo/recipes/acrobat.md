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

## Stand dieser Runde: offen, und zwar gemessen

Am 22.12.2026 ist Acrobat auf diesem Rechner **nicht installiert**. Gemessen, nicht
vermutet:

| Pruefung | Ergebnis am 22.12.2026 |
|---|---|
| `C:\Program Files\Adobe` | nicht vorhanden |
| `C:\Program Files (x86)\Adobe` | nicht vorhanden |
| `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths` nach `Acrobat` | kein Eintrag |

Damit ist diese Runde offen, und sie bleibt offen, bis der Owner Acrobat beschafft
und Version und Build meldet. **Kein Nachbau.** Wird Acrobat nicht beschafft, werden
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
| Werkzeug | Adobe Acrobat, Version und Build: _offen_ | Acrobat: Hilfe > Info zu Adobe Acrobat |
| Betriebssystem | _offen_ | `cmd /c ver` oder Einstellungen > System > Info |
| Datum | _offen_ | Tag der Runde, Format `JJJJ-MM-TT` |
| Erzeuger | Handgriffe nach diesem Rezept | dieses Rezept, Abschnitte Z19 und Z20 |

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

1. **Ausgangsdatei bauen.** Ein einseitiges Dokument mit dem Kanarienwert des Slots
   `marked_text` im sichtbaren Flaechentext schreiben und als PDF ausgeben, Name
   `acrobat_base_sanitize.pdf`, Ablage im Arbeitsordner ausserhalb des Repositories.
   Werkzeug egal (Word oder LibreOffice), es wird unten notiert.
   *Pruefschritt:* beide Textkanaele finden den Wert in der Ausgangsdatei. Findet ihn
   schon hier keiner, ist die Ausgangsdatei falsch und nicht Acrobat.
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

1. **Ausgangsdatei bauen.** Wie bei Z19, mit dem Kanarienwert des Slots `old_revision` im
   sichtbaren Text, Name `acrobat_base_incremental.pdf`, Ablage ausserhalb des
   Repositories.
   *Pruefschritt:* der Rohstromkanal findet den Wert, und die Revisionszahl der
   Ausgangsdatei wird notiert. Sie ist der Vergleichswert fuer alles Weitere.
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
