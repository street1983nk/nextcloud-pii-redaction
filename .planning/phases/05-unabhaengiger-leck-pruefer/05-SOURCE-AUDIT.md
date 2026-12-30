# Phase 5: Abdeckung der Quellen durch die Pläne

Stand: 30.12.2026, nach der dritten Planprüfung (34 Pläne, 13 Wellen). Quellen: ROADMAP (GOAL), REQUIREMENTS (REQ), RESEARCH, 05-CONTEXT (CONTEXT), dazu die Pflichten aus Phase 4 und der Planabgleich vom 30.12.2026. Kein Punkt ist ohne Plan; was in eine spätere Phase gehört, steht dort als Erfolgskriterium.

## GOAL: Erfolgskriterien

| ID | Inhalt | Plan | Status |
|----|--------|------|--------|
| K1 | getrennter Prüfer, Importgrenze per AST-Test | 05-01, 05-05, 05-06, 05-16 | COVERED |
| K2 | zwei Extraktoren, Rohsuche, Revisionen, OCR, LibreOffice, Positionen | 05-07 bis 05-11, 05-21 bis 05-23, 05-28, 05-31, 05-33, 05-34, 05-13 | COVERED |
| K3 | Mutationstest, Recall 100 % je Klasse, Tor in CI | 05-19, 05-20, 05-18 | COVERED |
| K4 | Fund stoppt die Ausgabe, kein Schalter, Ergebnis für das Protokoll | 05-12, 05-14, 05-24, 05-25, 05-30, 05-15 | COVERED |

## REQ: Anforderungen

| ID | Plan | Status |
|----|------|--------|
| LEAK-01 | 05-01, 05-02, 05-03, 05-05, 05-06, 05-14, 05-16, 05-17, 05-26, 05-29, 05-32 | COVERED |
| LEAK-02 | 05-02, 05-03, 05-05, 05-07 bis 05-11, 05-13, 05-16, 05-18 bis 05-23, 05-26, 05-28, 05-29, 05-31 bis 05-34 | COVERED |
| LEAK-03 | 05-04, 05-05, 05-11 bis 05-15, 05-17, 05-24 bis 05-27, 05-30 | COVERED |
| LEAK-04 | 05-18, 05-26 (Zoo selbst: Phase 4) | COVERED |

## RESEARCH: Muster, Fallgruben, Annahmen

| ID | Inhalt | Plan | Status |
|----|--------|------|--------|
| Muster 1 | Trennmatrix als Zusage in beide Richtungen | 05-06 | COVERED |
| Muster 2 | eigene Normalisierung mit Offsetkarte | 05-05, Unterschied gemessen in 05-18 | COVERED |
| Muster 3 | Importgrenze statisch und zur Laufzeit | 05-06, 05-13, 05-16 | COVERED |
| Muster 4 | Schichten, Oder-Verknüpfung; jetzt sieben mit eingebetteten Bildern | 05-07 bis 05-10, 05-21, 05-23, 05-11 | COVERED |
| Muster 5 | geschlossene Wörter, Bericht ohne Klartext | 05-05, 05-12 | COVERED |
| Muster 6 | Positivkontrolle; Rohschicht mit Strukturkontrolle statt Seitenwort | 05-05, 05-07, 05-11 | COVERED, angepasst |
| Muster 7 | Positionsregel, abgelehnte Vorkommen, kurze Werte | 05-11 | COVERED |
| Muster 4, Zusatz | "Revisionen: %%EOF und startxref zählen" | 05-22 geht über die Kette der Querverweise; das Zählen meldete saubere Dateien | COVERED, berichtigt |
| Fallgrube 1 | Sandbox zieht PyMuPDF nach | 05-01 | COVERED |
| Fallgrube 2 | ActualText trennt die Extraktoren | 05-03, 05-08, 05-21, 05-19 | COVERED |
| Fallgrube 3, 4 | Filter, Kodierungen, zerlegte Werte, Glyphen-Nummern | 05-03, 05-28, 05-33, 05-07 | COVERED |
| Fallgrube 5 | unscharf und kurz, Fehlalarme | 05-11, 05-18 | COVERED |
| Fallgrube 6 | LibreOffice nur für Office-Dateien | 05-10 | COVERED |
| Fallgrube 7 | PPM zu Tesseract, Auflösung | 05-09, 05-16 | COVERED |
| Fallgrube 8 | Tesseract auf beiden Seiten | 05-17 (Restwirkung) | COVERED |
| Fallgrube 9 | Laufzeit | 05-13 (Gesamtzeit), 05-16, 05-17 | COVERED |
| Fallgrube 10 | eigene Ausgabe ist eine fremde Datei, also Jail | 05-01, 05-13, 05-14 | COVERED |
| A1 bis A5 | Annahmen zu PPM, Auflösung, Laufzeit, Schwellen, Textexport | 05-09, 05-16, 05-18, 05-10 | COVERED |
| A6 | Auflösung von cryptography | erledigt, steht im Lock | COVERED |
| A7, A8 | Entkopplung neutral, Fund auf unberührter Seite | 05-01, 05-13 | COVERED |
| Paketprüfung | Legitimität, Pin, Hash | 05-02 | COVERED |

## CONTEXT: Entscheide

| ID | Plan | Status |
|----|------|--------|
| D-05-01 beide Wege, PDF und Office | 05-10, 05-13, 05-23 | COVERED |
| D-05-02 Vorkommen statt Werte | 05-05, 05-11; Daten ab Phase 6 und 9 (ROADMAP) | COVERED |
| D-05-03 erst messen, dann entscheiden | 05-16, 05-17 | COVERED |
| D-05-04 Sicherungen für pypdfium2 | 05-01, 05-02, 05-16, 05-21 | COVERED |
| D-05-05 rapidocr nur als Rückfallweg | 05-18 (Frage bei Lücke) | COVERED |
| D-05-06 Digest nur zur Laufzeit | 05-05, 05-12, 05-25 | COVERED |
| D-05-07 Ursache, Prüfweg, Seite, Weg zurück | 05-04, 05-12, 05-15, 05-25, 05-27, 05-30 | COVERED |
| D-05-08 pypdfium2 zugelassen | 05-02 | COVERED |
| D-05-09 keine Acrobat-Lizenz | 05-18, 05-19 | COVERED |
| D-05-10 scharf an der Platzhalterdatei | 05-14, 05-24; ROADMAP Phase 6, 7, 9 | COVERED |
| D-05-11 jede Anmerkung stoppt | 05-03, 05-08; ROADMAP Phase 6, 7 | COVERED |
| D-05-12 Text, Dateidaten, Bild | 05-04, 05-12, 05-15, 05-30 | COVERED |
| D-05-13 cryptography als mitgezogenes Paket | 05-02, 05-17 (Restwirkung) | COVERED |
| D-05-14 jeder Anhang stoppt | 05-03, 05-05, 05-07, 05-08, 05-10, 05-21, 05-23, 05-13, 05-24, 05-30; Entfernen und Anzeigen ROADMAP Phase 6 und 9 | COVERED |
| D-05-15 Hinweis auch bei fertiger Kopie | 05-05 und 05-12 (Hinweiswörter), 05-25 und 05-30 (Weg und Statusfeld), 05-15 (Anzeige), 05-24 (clean mit Hinweis), Wortlaut 05-04 | COVERED |

## PHASE 4: Pflichten

| ID | Inhalt | Plan | Status |
|----|--------|------|--------|
| AR-04-02 (1) | Anmerkungsfelder als eigene Quelle (Name, Inhalt, Betreff, Popups) | 05-08 | COVERED |
| AR-04-02 (2) | keine Größenschwelle für Altrevisionen | 05-03 (Kleindatei), 05-22 | COVERED |
| AR-04-02 (3) | Rohstrom nie allein bei gezeichnetem Text | 05-05, 05-07, 05-13 | COVERED |
| AR-04-04 | Z02 mit einem Wert im Eintrag /ActualText | 05-19, 05-18 | COVERED |
| 04-GATE 5, Punkt 4 und 5 | Gegenstücke, Mutation am Gegenstück, jede eingefrorene Datei ein Leck | 05-19, 05-20, 05-18 | COVERED |
| 04-GATE 5, Punkt 6 | Acrobat als Mutationswerkzeug | entschieden durch D-05-09, eingefrorene Dateien | COVERED |
| 04-GATE 8 | 30 Einträge, 27 Schlüssel, 23 Klassen, LEAK-04 offen | 05-18 | COVERED |
| 04-GATE 9, N-16 | Ausgabegröße zwischen Container und PHP-App | 05-24 (Grenze und Meldung), ROADMAP Phase 6 (Höhe) | COVERED |
| 04-15-SUMMARY | erste Revision rekonstruieren statt zählen | 05-22 | COVERED |
| deferred-items | schlafender Vergleich `pdf_actualtext` in python.yml | 05-20 | COVERED |
| AR-04-01, FP-1, FP-3 | echter MRC-Scan, Fallenzonen, zwölfte Korpuszelle | nicht Phase 5, bleiben an ihrer Stelle | OUT OF SCOPE |

## Blocker aus dem Planabgleich

| Nr | Inhalt | Plan |
|----|--------|------|
| B1 | Rohschicht wird bei gewöhnlichen PDFs blind | 05-05, 05-07 |
| B2 | saubere PDFs gelten wegen Altrevision als Fund | 05-22 |
| B3 | eingebettete Bilder werden nie einzeln gelesen | 05-23 |
| B4 | Rot- und Grün-Seite vertauscht, kein Mutationsbauer | 05-19, 05-20, 05-18 |
| B5 | Bedingung aus AR-04-04 fehlt | 05-19, 05-18 |
| B6 | Prüfauftrag fußt auf Daten, die es nicht gibt | 05-14 |
| B7 | Ergebnis erreicht die PHP-App nicht | 05-25 |
| B8 | neue Wörter nur in Python | 05-27, 05-15 |

## Blocker aus der Planprüfung

| Nr | Inhalt | Plan |
|----|--------|------|
| 1 | Text aus Teilschriften außerhalb des Seitenbaums bleibt unsichtbar | 05-28 und 05-33 (Glyphen über die Zeichentabelle, alle Ströme), 05-07 (Suche, orphan_stream), 05-03 (orphan_page) |
| 2 | Anhänge gelten nach der Rohsuche als sauber | 05-07, 05-08, 05-10, 05-21, 05-23 nach D-05-14 |
| 3 | stille Ausnahmen für kleine Bilder und SVG | 05-23 Task 2, Messung im Abbild 05-16 |
| 4 | Metadaten-Treffer werden gegen abgelehnte Vorkommen verrechnet | 05-11 Task 2 |
| 5 | Recall-Tor nicht erfüllbar, zwei Schichten ungemessen | 05-20 (expected_layers je Slot begründet), 05-03 (ONLY_LAYER), 05-18 (Probe je Schicht) |

## Punkte aus der zweiten Planprüfung

| Nr | Inhalt | Plan |
|----|--------|------|
| Blocker 1 | malender Inhalt außerhalb des Seitenbaums geht ohne erkannten Wert als sauber durch | 05-28 (gezeichnet oder nicht, Art aus dem verweisenden Schlüssel), 05-05 und 05-07 (`orphan_content`), 05-03 (`orphan_paths` und Verwandte), Ende zu Ende 05-13 und 05-18 |
| Blocker 2 | Treffer in Bildteilen ohne sichtbaren Ort werden mit abgelehnten Stellen verrechnet | 05-05 (`image_hidden`, `image_pixels` nur mit Seite und Rechteck), 05-11 (neun Fälle mit genau einem abgelehnten Vorkommen), 05-23, 05-32 (sechs Paare), 05-13, 05-18 |
| Warnung 1 | mehrere Teilströme einer Seite teilen den Grafikzustand | 05-28 |
| Warnung 2 | Hilfsströme am verweisenden Schlüssel erkennen, früh messen | 05-28 (Tabelle der Schlüssel, `ci/leak_stream_census.py`) |
| Warnung 3 | gescannte leere Rückseite macht die Prüfung blind | 05-05, 05-11, 05-14, 05-32 |
| Warnung 4 | `files_modified` unvollständig | 05-07, 05-10, 05-20, 05-22 |
| Warnung 5 | niemand zählt, welche strenge Regel an echten Unterlagen anschlägt | 05-05 und 05-12 (Grund je Meldung), 05-18 (Zählung je Wort), 05-17 (Tabelle für den Owner) |
| Warnung 6 | genau ein Zeichen je Kode ist falsch | 05-33 (0 bis 3 Zeichen) |
| Warnung 7 | 05-03 und 05-25 zu groß | 05-03 geteilt in 05-03, 05-29, 05-32; 05-25 geteilt in 05-25, 05-30; aus 05-28 dazu 05-33 |
| Hinweis 1 | nie gezeichnete Formulare | 05-28, 05-03 |
| Hinweis 2 | Zusage zu `acrobat_sanitized.pdf` ohne Zeichentabelle | 05-33 |
| Hinweis 3 | bash -n belegt keinen Lauf | 05-VALIDATION |
| Hinweis 4 | Zoo-Fälle ohne `PII_ZOO` schlafen | 05-14, 05-23 |
| Hinweis 5 | Push nur aus sauberem Baum | 05-17 |

## Punkte aus der dritten Planprüfung

| Nr | Inhalt | Plan |
|----|--------|------|
| Blocker 1 | Bildinhalt, den die Seite nicht zeigt, geht ohne lesbares Wort als sauber durch | 05-31 Task 3 (Bildteil unter einer Fläche, neben der Seite, weggeschnitten, durchsichtig, in der Maske), 05-23 (Farbe unter voller Durchsicht), 05-28 (Muster und Weichmaskengruppen), 05-34 Task 3 (Beschnitt in Office), Dateien in 05-32 Task 3, Ende zu Ende 05-13 und 05-18 |
| Warnung 1 | zwei Pläne erzeugen dieselbe Aussage über Bilder | 05-05 (ein Erzeuger je Aussage), 05-11 (Seiten), 05-34 (Bilder) |
| Warnung 2 | Vertrag des Bildsatzes ohne Lesedrehung, Vergrößerung und Rand | 05-05 (`ImageRecord`, `ImageReading`), 05-09, 05-23, 05-34 |
| Warnung 3 | failed ohne Schicht wird von der PHP-App abgelehnt | 05-05 (`FailureCause`), 05-12, 05-13, 05-25, 05-30 (Zeilen je Urteil, Task 2 gegen den echten Controller), 05-24, 05-15 |
| Warnung 4 | Schwärzungsfläche ohne erkannten Text | ROADMAP Phase 6, Kriterium 10; Grenze benannt in 05-05 und 05-17 |
| Warnung 5 | Sperrquote der Office-Regeln ungemessen | 05-18 (sieben Behörden-DOCX gezählt, Weg zur Messung mit Bild), 05-17 (E7 bis E9 mit Zahl der Dateien oder dem Wort ungemessen) |
| Hinweis 1 | sichtbare Handschrift neben lesbarem Text ohne Hinweis | 05-17 (Risikoliste), 05-34 |
| Hinweis 2 | Pfade in einer Weichmaskengruppe | 05-28 |
| Hinweis 3 | kurzer Name aus wenigen Rechtecken | 05-31 (`TOUCHING_BOX_LIMIT`) |
| Hinweis 4 | Plangröße | 05-14 und 05-26 verkleinert, 05-34 aus 05-11 und 05-23 herausgelöst; über 100000 bleiben 05-10, 05-11, 05-16, 05-18, 05-23, 05-24 und 05-28 (Schätzung, Vertrauen niedrig) |
| Hinweis 5 | bash -n belegt nur Syntax | 05-VALIDATION |
| Verhältnismäßigkeit | 05-14 Task 2, 05-26 Task 2 | 05-14 (Ausschluss aus einem Vergleichsbau statt gepflegter Liste, kein Korpuslauf), 05-26 (Belege aus 05-17 gelten weiter, solange ihre Dateien unverändert sind) |

## Gemessene Folgen aus 05-19

| Befund | Plan |
|----|------|
| Aufruf nur mit dem Python der App, Aufbau von `mutations.json`, Exit 2 ohne Datei, Z02 nur über einen Kanal, Gegenstücke von Z07 und Z09 ohne Bild | 05-20, 05-18 |
| Z02: PDFium liest den Marker, nicht das gemalte Wort; pypdf und pdfminer finden ihn nicht | 05-21 |
| Textexport zeigt den Marker nur bei Z13 | 05-10 |
| Z19 stoppt schon ohne Wert, das Tor verlangt den Slot | 05-18, 05-10 |
| Mutationen belegen den Leser für Glyphen-Nummern nicht | 05-07, 05-28 |

## Eigene Suche nach derselben Fehlerklasse

Frage: Wo ergibt ein Weg sauber, obwohl eine Schicht nichts lesen konnte oder der Ort unsichtbar ist? Gemessen am 30.12.2026, nur Zahlen.

| Weg | Messung | Plan |
|----|--------|------|
| Text mit falscher Zeichentabelle unter einer Fläche, Umrisse nur vom Beschneidungspfad verborgen | pypdf, pdfminer, PDFium und Seitenbild lesen nichts; Sichtbarkeitsprüfung findet alle gebauten Fälle, 0 von 163 öffentlichen Seiten betroffen | 05-31 |
| Text in gedrehter Seite oder gedrehtem Bild | 270 Grad nur in der zweiten Lesung lesbar, 180 Grad in keiner | 05-09, 05-23, Frage E10 |
| Farbwerte unter voller Durchsicht | Tesseract liest nichts, die Farbkanäle tragen das Wort | 05-23 |
| Schrift in der Weichmaske | in 2 von 23 öffentlichen PDFs sichtbar so gebaut; sichtbar gilt nur, was die Pixelschicht dort liest | 05-11, 05-23, 05-32 |
| eingebettete Vorschau eines JPEG, weitere Einzelbilder | Vorschau wird nicht gelesen; 0 von 31 öffentlichen JPEG tragen eine | 05-23 |
| Vorschaubild einer ODT | 1 Wort in Originalgröße, 11 Wörter dreifach vergrößert | 05-23 |
| verborgener Office-Text, unbekannte Teile im Paket | 15 Office-Dateien des Repos tragen als fremden Teil nur `mimetype` | 05-07, 05-10 |
| Seite ohne Wort, aber mit Bild als leer gemeldet | Prüfauftrag nennt nur Seiten ohne Bild leer | 05-14 |
| Bildteil ohne Wort unter einer Fläche, neben der Seite, weggeschnitten oder durchsichtig | alle gebauten Fälle gefunden; 49 gezeichnete Bilder in 23 öffentlichen PDFs, 2 mit verborgenem Teil, 0 Funde ab 3 Punkt Rand | 05-31 |
| Beschnitt über `a:srcRect`, VML und `fo:clip` | das Ausgabe-PDF behält alle Bildpunkte; `fo:clip` rechnet mit der Auflösung des Bildes, sonst 96 dpi | 05-34 |
| Bild, Text oder Umriss nur in einem Kachelmuster oder in einer Weichmaskengruppe | PDFium nennt sie nicht als Seitenobjekt; 0 in 31 Dateien, Positivkontrolle gefunden | 05-28, 05-23 |
| erkanntes, aber falsches Wort in Handschrift unterdrückt den Hinweis | 22 von 36 Namen in 12 Schreibschriften ergeben irgendein Wort, richtig nur 5 | 05-34 |

## Offene Entscheide des Owners

Gebaut wird je die strenge Fassung; keine Frage hält einen Plan vor 05-17 an, außer F2 und F3 in 05-04. F4 ist mit D-05-15 entschieden, die Texte dazu legt 05-04 noch vor.

| Kennung | Frage | Plan |
|----|--------|------|
| F2, F3 | Wortlaut bei blind, Satz zur Pseudonymisierung | 05-04 |
| E1 bis E4 | Grenzen, Abdeckung, Auflösung, Bildweg | 05-17 |
| E5 | Gesamtzeit einer Nachprüfung | 05-17, gebaut in 05-13 |
| E6 | Schriften ohne Zeichentabelle blockieren | 05-17, gebaut in 05-33 |
| E7 | eingebettete Office-Objekte gelten als Anhang | 05-17, gebaut in 05-07 |
| E8 | kleine mehrfarbige Bilder, SVG und EMF blockieren | 05-17, gebaut in 05-23 |
| E9 | Treffer in einem Bild einer Office-Datei stoppen immer, auch wenn der Name sichtbar abgelehnt ist | 05-17, gebaut in 05-11 und 05-23 |
| E10 | zweite, um 90 Grad gedrehte Lesung bleibt, entfällt oder bekommt eine dritte dazu | 05-17, gebaut in 05-09 und 05-23 |

## Threats

T-05-01 bis T-05-172 sind je genau einmal vergeben, dazu T-05-SC für die Paketinstallation (05-02). Die nächste freie Kennung ist T-05-173.
