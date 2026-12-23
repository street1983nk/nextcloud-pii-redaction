# Quick 261223-gzr: was die Kanäle des Leck-Zoos nicht lesen konnten, gemessen

Stand 23.12.2026, Windows 11. Kein Docker. Dateien der Stufe A lokal mit LibreOffice 26.2.4.2 nach den
Rezepten von `ci/zoo/build_ci.py` gebaut, Stufe B eingefroren. Primärquelle ist PDF 32000-1:2008 von
opensource.adobe.com (sha256 `9de0ca9e8570d6209e8bd48a355be8eb6ec376acfc3fc3ae97cd8730351417ff`).
Werte des Zoos stehen hier nirgends im Klartext.

## 1. Glyphennummern im Seiteninhalt (Z02, Z06, P1, Überschrift von Z01)

- LibreOffice und Word betten Teilschriften ein; der Inhaltsstrom trägt Nummern dieser Teilschrift. Was
  eine Nummer heißt, steht nur in der ToUnicode-Zuordnung der Schrift (9.10.2, 9.10.3). Eine Suche in
  entpackten Bytes kann den Wert dort nie finden.
- P1: der Wert steht als zwei Zeichenketten mit Positionssprung in einem Strom. Er wird erst sichtbar,
  wenn die gezeichneten Stücke in Zeichenreihenfolge aneinandergelegt werden.
- 9.10.2 sagt auch, wo Schluss ist: ergibt keine der Methoden ein Zeichen, "there is no way to determine
  what the character code represents". Dann ist "nichts gefunden" keine Antwort, der Kanal verweigert.
- **Gegenprobe mit einer dritten Engine** (MuPDF, nur im Scratch, kein Import in `ci/zoo`): 276 PDFs,
  2.444.117 Zeichen, davon 123.433 in einer der beiden Lesungen nicht vorhanden und einzeln erklärt:
  dreimal dieselbe Marschbahn-Datei mit kaputter Zuordnung (je 36.678), Acrobat-Berichte mit geteiltem
  Kopfformular (einmal statt je Seite gelesen), eine doppelt komprimierte Datei (26), je 4 in einer
  Vorlage, 10 bis 15 Ligaturlücken in Dateien des Spikes. Langsamste Datei rund 4,7 s.

## 2. Wo Word eine Überschrift ablegt (Z01), und warum `outlines` ein eigenes Ziel ist

- An der Datei: `/Title` eines Lesezeichens und Glyphennummern im Seiteninhalt. Der Strukturbaum trägt
  `/Alt` für das Bild und für die Überschrift weder `/ActualText` noch `/T` noch `/E`.
- An der Norm: Tabelle 28 führt `/Outlines` und `/StructTreeRoot` als zwei Einträge des Katalogs. 12.3.3
  nennt die Lesezeichen ein "visual table of contents to display the document's structure to the user",
  `/Title` ist dort Pflicht (Tabelle 153). Im Strukturelement sind `/T`, `/Alt`, `/E`, `/ActualText`
  freiwillig (Tabelle 323). Eine Datei kann das eine ohne das andere haben.
- Folge: fünftes Ziel `outlines`, nicht ein Teil von `struct_text`. Ein Treffer nennt, welcher Baum den
  Wert trug, und Phase 5 kann den richtigen leeren.

## 3. Welches Werkzeug einen Namensbaum schreibt (Z04)

| Werkzeug | Wo das benannte Ziel in der erzeugten Datei steht |
|---|---|
| Microsoft Word 16.0 | nirgends, nur Lesezeichen mit direktem Ziel |
| LibreOffice 26.2.4.2, `ExportBookmarksToPDFDestination` | `/Dests` im Katalog (Form von PDF 1.1) |
| Chrome 159, Skia m159 | `/Dests` im Katalog |
| reportlab 4.5.1 | `/Dests` im Katalog |
| Adobe Acrobat 26.003.22210, Webseite in PDF | `/Names` mit `/Dests`, der Namensbaum von PDF 1.2 |

- 12.3.2.3 beschreibt beide Formen, 7.7.4 (Tabelle 31) den Baum.
- Der Schlüssel ist bei Acrobat 16 Byte plus Ankername; die 16 Byte sind die `/ID` der Seite.
- Mit einem Verweis auf den Anker steht der Name dreimal in der Datei, ohne genau einmal. Gebaut ist
  ohne. Damit belegt ein Treffer den Baum und nichts anderes.
- Acrobat schreibt den vollen Pfad der Quelle in Fußzeile, `/URLS` und Verweisadresse. Gebaut wird
  deshalb in einem neutralen Ordner; ein Test hält fest, dass kein anderer Pfad in der Datei steht.
- **Zwei Wege verworfen:** Distiller fragt nach der Vertrauenswürdigkeit der Quelle, das beantwortet kein
  Skript. Die PDFMaker-Schnittstelle in Word brach dreimal mit Absturz von Word ab (0xc0000374).

## 4. Neue Befunde, nicht gelöst

1. **Drei Ablagen für benannte Ziele.** Word schreibt Lesezeichen, LibreOffice und Chromium `/Dests` im
   Katalog, Acrobat den Baum unter `/Names`. Phase 5 muss alle drei leeren. Der Zoo hat für das
   Verzeichnis im Katalog keine Klasse.
2. **pypdf liest nur eine der beiden Formen.** Hat eine Datei `/Dests` im Katalog und einen Namensbaum,
   liest `named_destinations` nur das Verzeichnis (`_get_named_destinations`, `if` und `elif`). Das Ziel
   `names_dests` ist an so einer Datei blind für den Baum; der Rohkanal ist es nicht. Keine der
   gemessenen Dateien ist so gebaut, der Fall ist aus dem Quelltext gelesen.
3. **Ein Inhaltsstrom mit anderem Filter als einfachem Flate** (ASCII85, LZW, doppelt Flate) wird weiter
   still übergangen, wie vor dem Umbau. Das liegt neben dem bekannten Punkt (d).
4. **Eine falsche, aber gültige ToUnicode-Zuordnung ist nicht erkennbar.** Der Leser glaubt ihr, wie jeder
   Leser. Dagegen helfen nur der unscharfe Abgleich und die OCR. Dasselbe gilt für Zuordnungen in den
   privaten Bereich von Unicode: sie gelten als gelesen.
5. **`pdf_revisions` liest keine Glyphennummern.** Der alte Stand einer LibreOffice- oder Word-Datei ist
   für diesen Kanal unlesbar. `pdf_raw_stream` liest seit heute den gezeichneten Text jedes Standes.
