# Phase 3: Accepted Risks

Stand: 17.12.2026, Plan 03-17 Task 3. Format nach `01-SECURITY.md` (Abschnitt "Accepted Risks Log") und nach `02-ACCEPTED-RISKS.md`, je Restwirkung ein Abschnitt mit Messwert und wörtlichem Owner-Entscheid. Threat-IDs nur aus dem Register der Phase 3 (T-03-*). Offene Entscheide blockieren den Phasenabschluss.

Messquelle, wenn nicht anders genannt: `03-MEASUREMENTS.json`, Abschnitt `l_03_measure`, aus dem Lauf "Sandbox and network proof" 49851687229 (https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/49851687229), SHA 5879d13a9a9bb6b98a23751c413a9d3fa010421a, Zweig phase-03, amd64 und arm64. Wo kein Messwert vorliegt, steht "Messwert: fehlt, Nachweis nötig".

Owner-Entscheid der Einträge dieser Datei vom 17.12.2026, Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen". Je Eintrag steht darunter, was damit angenommen wurde. **Ausnahme AR-03-08:** die Messung vom 17.12.2026 (Lauf 49964376278) zeigt dort einen roten Test statt einer Restwirkung; der Eintrag wurde deshalb nicht angenommen, sondern seine Ursache am 17.12.2026 aus den Messwerten belegt und das Prüfmuster behoben; der CI-Beleg steht bis zum nächsten arm64-Lauf aus. **AR-03-14** ist am 17.12.2026 dazugekommen (Zwischenspeicher der Korpus-Wandlung, eigener Owner-Auftrag desselben Tages).

Übersicht:

| AR | Titel | Threat-IDs | Status |
|----|-------|------------|--------|
| AR-03-01 | OCR-Zeichenboxen als Schätzung innerhalb des Wortes (A4) | T-03-09 | entschieden 17.12. |
| AR-03-02 | Teileliste und Vererbung nur gegen eigenes XML belegt (A1 bis A3) | T-03-13, T-03-14 | entschieden 17.12. |
| AR-03-03 | Weißer Text über Malreihenfolge statt Pixelvergleich (A8) | T-03-19 | entschieden 17.12. |
| AR-03-04 | Startaufschlag und Indexladen je OCR-Kind | T-03-30, T-03-28 | entschieden 17.12., Folgeplan |
| AR-03-05 | Hinweis image_dropped nicht gebaut | T-03-35 | entschieden 17.12., Folgeplan |
| AR-03-06 | Rundweg einer XML-Spanne auf die Vorschau-Stelle nur als Kandidatenliste (Erfolgskriterium 1 für DOCX und ODT) | T-03-16 | entschieden 17.12. |
| AR-03-07 | Grenztor prüft Importe, nicht jedes Öffnen einer Datei | T-03-32 | entschieden 17.12. |
| AR-03-08 | KEIN Restrisiko: Gegenprobe des Indexdeckels stand auf der Kante, Ausgang war ein Münzwurf; Ursache belegt, Prüfmuster behoben | T-03-36, T-03-28 | GESCHLOSSEN 17.12. (Lauf 50062550025, beide Architekturen) |
| AR-03-09 | Grenzen des Index-Kinds (1024 MiB, 510 s, NEED 640 MiB) | T-03-44, T-03-28, T-03-26 | entschieden 17.12. |
| AR-03-10 | Grenzen des OCR-Kinds (1536 MiB, 120 s je Seite, NEED 832 MiB) | T-03-44, T-03-30 | entschieden 17.12. |
| AR-03-11 | MAX_INDEX_BYTES 256 MiB | T-03-28, T-03-44 | entschieden 17.12. |
| AR-03-12 | Binärträger werden als Text indexiert, Bombe endet index_failed | T-03-12, T-03-28 | entschieden 17.12., Folgeplan |
| AR-03-13 | Render-Wanduhr für bildreiche Seiten nicht auf 300 Seiten gemessen | T-03-07 | entschieden 17.12., Nachmessung |
| AR-03-15 | Ebenen-Zuordnung ueber den Gruppennamen und nur auf der Originalseite | T-03-19 | neu 18.12., aus der Umsetzung von O-03-01 |
| AR-03-14 | Zwischenspeicher der Korpus-Wandlung: ein Treffer wird an einem Fingerabdruck geprüft, nicht an einer neuen Wandlung | T-03-44 | entschieden 17.12. (Owner-Auftrag) |

Nicht in dieser Datei, weil im Lauf 49851687229 belegt statt offen: die Lesbarkeit der Blockschrift im OCR-Kind (Checker W9, Tor `l_03_ocr_bitmap`). Sie war lokal in 03-14 rot (13 Abweichungen) und ist in CI auf **beiden** Architekturen grün: `found=true`, `edits=0`, 26 von 26 Zeichenboxen im Bild, vor dem OCR-Lauf nicht im Index. Damit trägt auch der Beleg im echten Aufbau aus 03-15 (T-03-48).

---

## AR-03-01

**Titel:** OCR-Zeichenboxen sind innerhalb eines Wortes eine Schätzung (Annahme A4, Pitfall 7)

- **Threat-ID(s):** T-03-09 (Information Disclosure, Anzeige markiert andere Fläche als die spätere Schwärzung)
- **Befund:** Für OCR-Text liefert MuPDF je Zeichen eine Box aus der OCR-Ausgabe (Fundstelle: `backend/src/pii_redaction_backend/workers/index_ocr.py:103` `box = _finite(char["bbox"])`, Zeile 127 setzt eine fehlende Box auf die Nullfläche und Zeile 128 das Bit OFFPAGE). Ob diese Boxen innerhalb eines erkannten Wortes genau auf den Glyphen sitzen oder gleichmäßig über die Wortbreite verteilt sind, ist nicht gemessen. Eine Teilschwärzung mitten im Wort (zum Beispiel nur der Nachname eines zusammengeschriebenen Ausdrucks) kann daher einige Punkte zu früh oder zu spät ansetzen.
- **Messwert:** Gemessen ist die Lage ganzer Wörter, nicht die Teilung innerhalb eines Wortes: `l_03_ocr_pdf_ocr_image` 24 von 24 Boxen im Bildbereich, `l_03_ocr_pdf_ocr_inline` und `l_03_ocr_bitmap` je 26 von 26, `l_03_ocr_docx_image` und `l_03_ocr_odt_image` je 22 von 22, alle mit `edits=0` und auf beiden Architekturen gleich. Genauigkeit innerhalb eines Wortes: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_container_index.py` (`test_l_03_ocr_finds_text_in_pdf_image`, `test_l_03_ocr_bitmap`, `test_l_03_ocr_through_preview_docx_odt`, je mit Lageprüfung `box_inside`), `backend/tests/test_index_ocr.py`.
- **Wirksame Gegenmaßnahmen:** Eine einzige Flächenfunktion `areas_for_span` für Anzeige und spätere Schwärzung (T-03-09, AST-Zählung im Test), Boxen der Breite 0 werden ausgeweitet, eine Box, die MuPDF nicht setzen konnte, gilt als außerhalb der Seite und wird nicht als Fläche angeboten.
- **Restwirkung:** Eine Teilfläche innerhalb eines OCR-Wortes kann bis zu einer Zeichenbreite neben der wahren Stelle liegen. Für die Schwärzung in Phase 7 bedeutet das im schlechtesten Fall einen stehen gebliebenen Zeichenrest oder eine etwas zu große Fläche; ein ganzes Wort bleibt immer vollständig abgedeckt.
- **Bedingung für Neubewertung:** Phase 7 schwärzt wirklich; dann eine Messung mit Pixelvergleich auf einem OCR-Wort, dessen Teil geschwärzt wird.
- **Owner-Entscheid 17.12.2026: annehmen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen". Angenommen wird die Ungenauigkeit innerhalb eines Wortes bis zur Schwärzung in Phase 7; die Lage ganzer Wörter ist gemessen.

---

## AR-03-02

**Titel:** Teileliste und Vererbung von Sichtbarkeit nur gegen selbst geschriebenes XML belegt (Annahmen A1 bis A3)

- **Threat-ID(s):** T-03-13 (übersehener textragender Teil, Name fehlt im Index), T-03-14 (geerbtes vanish übersehen, verborgener Name ohne Hinweis)
- **Befund:** Die Liste der textragenden Teile einer DOCX oder ODT (A1) und die Regeln für Kopf- und Fußzeilen (A2) sowie die Vererbung von `vanish` und Farbe über die Stilebenen (A3) sind aus der Spezifikation abgeleitet und gegen Fixtures geprüft, die wir selbst geschrieben haben. Nicht ausgewertet sind Toggle-XOR, Seitenhintergrund im Druck, `w:themeColor` und der ODT-Seitenhintergrund (03-07-SUMMARY).
- **Messwert:** Am echten Korpus liefen 90 von 95 Dateien durch das Index-Kind (`l_03_index_profile`, beide Architekturen), darunter alle sieben echten DOCX und beide abgeleiteten ODT; die übrigen fünf scheiterten an der Vorschau (3 x `preview_timeout`, 1 x Abbruch von soffice) oder an der Wanduhr (451 Seiten, siehe AR-03-09). Ein Beleg mit echten Word- und LibreOffice-Dateien, die Text absichtlich verstecken, fehlt: Messwert: fehlt, Nachweis nötig (Leck-Zoo der Phase 4).
- **Belege (Tests):** `backend/tests/test_office_units.py`, `backend/tests/test_office_display.py` (je Teilart und je Stilebene eine Fixture, Zyklustest der basedOn-Kette), `backend/tests/test_container_index.py::test_l_03_index_profile_ladder_and_size` (echter Korpus).
- **Wirksame Gegenmaßnahmen:** Unbekannte XML-Teile werden gelesen statt übersprungen (03-07), Stilkette über alle vier Ebenen mit Memo und Besuchsmenge, Hinweise für nicht angezeigte Teile, Vorschau-Einheiten als zweite Sicht auf dasselbe Dokument.
- **Restwirkung:** Ein Teil oder eine Vererbungsregel, die Word oder LibreOffice anders behandeln als unsere Fixtures, kann einen Namen aus dem Index halten; die Vorschau zeigt ihn dann zwar, der Index kennt ihn aber nicht, und eine Schwärzung in Phase 7 würde ihn stehen lassen.
- **Bedingung für Neubewertung:** Leck-Zoo der Phase 4 mit echten Word- und LibreOffice-Dateien; jede dort gefundene Lücke wird ein Fix in `index/office.py` oder `index/office_display.py`.
- **Owner-Entscheid 17.12.2026: annehmen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen". Angenommen wird, dass A1 bis A3 Annahmen bleiben, bis der Leck-Zoo der Phase 4 sie prüft.

---

## AR-03-03

**Titel:** Weißer Text wird über die Malreihenfolge erkannt, nicht über einen Pixelvergleich (Annahme A8)

- **Threat-ID(s):** T-03-19 (Information Disclosure, Text, der in der Anzeige nicht auffällt, fehlt im Hinweis)
- **Befund:** Fundstelle: `backend/src/pii_redaction_backend/index/pdf.py:297` `_white` mit `WHITE_LEVEL = 0xF0` (Zeile 77) und `page.get_bboxlog()` in Zeile 276; die Regel selbst steht als Zeilen 43 bis 45 im Modulkopf. Das Bit WHITE fällt, wenn alle Farbkanäle mindestens WHITE_LEVEL erreichen und vor dem Text unter der Mitte der Box keine Fläche gemalt wurde. Verglichen werden also Malbefehle, keine Pixel. Der umgekehrte Fall, weiße Schrift auf dunkler Fläche, gibt bewusst keinen Alarm.
- **Messwert:** Die Malreihenfolge trägt für die gebauten Fälle: die Hinweise `invisible_text`, `offpage_text`, `hidden_layer` und `document_properties` sind im echten Aufbau belegt (deploy-harp, `ci/hints.sh`, Datei hints-mixed.pdf, Lauf 49851687561, sechs sqlite-Beine grün). Ein Pixelvergleich als Gegenprobe auf echten Behördenunterlagen: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_pdf_units.py` (Fixtures je Sichtbarkeitsbit), `backend/tests/test_container_index.py::test_l_03_ocmd_layer_in_container`, `ci/hints.sh` mit der geschlossenen Wortliste aus `HintType.php`.
- **Wirksame Gegenmaßnahmen:** Fünf getrennte Bits statt einer Sammelaussage (OFFPAGE, INVISIBLE, TRANSPARENT, WHITE, COVERED), Fläche einer späteren Schwärzung unabhängig vom Bit, Hinweistexte nennen nur Art, Seite und Anzahl.
- **Restwirkung:** Weiße Schrift auf einer Fläche, die erst nach dem Text gemalt wird und die Box nicht vollständig enthält, kann ohne Hinweis bleiben; umgekehrt kann weiße Schrift auf dunklem Grund als Fund gezählt werden, wenn die dunkle Fläche vor dem Text liegt, die Mitte der Box aber nicht trifft. Beides betrifft nur den Hinweis, nicht den Index: der Text selbst steht im Index und ist schwärzbar.
- **Bedingung für Neubewertung:** Fehlalarm oder Fehlstelle aus dem Leck-Zoo der Phase 4; dann ein Pixelvergleich auf der gerenderten Seite als zweite Linie.
- **Owner-Entscheid 17.12.2026: annehmen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen". Angenommen wird die Erkennung über die Malreihenfolge ohne Pixelvergleich.

---

## AR-03-04

**Titel:** Jedes OCR-Kind zahlt Start und lädt den ganzen Index, der Schnitt bleibt vorerst eine Seite je Kind

- **Threat-ID(s):** T-03-30 (Denial of Service, Speicherbombe über OCR-Rendering), T-03-28 (Index übergroß oder Lauf endlos)
- **Befund:** Das OCR-Kind läuft je Kandidatenseite einmal. Jeder Start kostet den Python-Aufbau, und `_next_uid` liest dabei den ganzen bisherigen Index, damit die neue Einheit eine freie Nummer bekommt. Bei vielen Kandidatenseiten summiert sich beides.
- **Messwert:** Startaufschlag Median aus 10 Läufen 674 ms (amd64, Spanne 665 bis 688) und 757 ms (arm64, 730 bis 808), `l_03_ocr_start`. Anteil an einer Bildseite 22,1 Prozent (amd64) und 26,0 Prozent (arm64), an einer Seite mit nur gefüllten Pfaden 28,4 und 29,1 Prozent (`l_03_ocr_profile`: Median Bildseite 3048 bzw. 2916 ms, Median Pfadseite 2372 bzw. 2600 ms). Hochrechnung auf 300 Bildseiten (`l_03_ocr_projection`, als Hochrechnung gekennzeichnet): 914 s bzw. 875 s, davon 202 s bzw. 227 s reiner Start. Indexladen, aus Summen gerechnet und nicht je Kind gemessen: die abgeleitete 126-seitige ODT mit 48,3 MB Index und 124 Kandidatenseiten brauchte im Produktweg 890,1 s (amd64) und 846,6 s (arm64), davon 65,2 bzw. 86,8 s Index-Kind und 5,8 bzw. 6,6 s Rendern, also rund 6,4 s je OCR-Kind gegen 2,4 bis 3,0 s für dieselbe Seite einzeln. Kandidatenregel: 124 von 126 Seiten einer reinen Textdrucksache gelten nur wegen gefüllter Pfade als Kandidat.
- **Belege (Tests):** `backend/tests/test_container_index.py::test_l_03_ocr_start_profile_ladder_and_projection`, `backend/tests/test_container_corpus.py` (Produktweg je Korpusdatei).
- **Wirksame Gegenmaßnahmen:** Ein Kind je Seite hält die Angriffsfläche und den Speicher je Kind klein (gemessener Spitzenwert 872 MiB, AR-03-10), der Fortschritt wird je Seite gemeldet, ein gescheitertes Kind kostet nur eine Seite und erzeugt `image_text_unread` (T-03-31).
- **Restwirkung:** Eine Datei mit 300 Kandidatenseiten braucht nach der Hochrechnung rund 15 Minuten, davon gut dreieinhalb Minuten reiner Start; bei großem Index kommt das Laden je Kind dazu. Der Nutzer wartet entsprechend lange, Grenzen und Fortschritt bleiben gewahrt.
- **Fundstelle:** `backend/src/pii_redaction_backend/index/store.py` (`_next_uid` liest den ganzen Index, bevor eine OCR-Einheit angehängt wird), Kandidatenregel in `backend/src/pii_redaction_backend/index/pdf.py` (OCR-Kandidaten je Seite).
- **Benannter Folgeplan (Owner 17.12.2026):** "OCR-Kosten je Kind", angelegt am 17.12.2026 in `deferred-items.md`. Inhalt: `_next_uid` nur aus `header.json`, Kandidatenregel für Seiten mit nur gefüllten Pfaden schärfen, **Messung vorher und nachher** auf `derived/1913500_pdf.odt` (heute 890,1 s amd64 und 846,6 s arm64 im Produktweg bei 124 Kandidatenseiten) und auf `real/1800107.pdf` (110 Kandidatenseiten); Bündelung erst, wenn das nicht reicht.
- **Bedingung für Neubewertung:** die Messung des Folgeplans.
- **Owner-Entscheid 17.12.2026: annehmen, mit Folgeplan.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen zu (c): "OCR-Schnitt bleibt je Seite; Folgeplan anlegen, der zuerst _next_uid nur aus dem Kopf liest und die Kandidatenregel schaerft, mit Messung vorher und nachher". Der Schnitt je Seite bleibt, der Folgeplan ist in `deferred-items.md` vermerkt.

---

## AR-03-05

**Titel:** Der Hinweis image_dropped ist gemessen, aber nicht gebaut

- **Threat-ID(s):** T-03-35 (Information Disclosure, OCR-Ausfall oder fehlendes Bild bleibt unsichtbar); Fortschreibung von AR-02-10
- **Befund:** Lässt LibreOffice ein Bild beim Wandeln still fallen, steht sein Inhalt in keiner Vorschauseite und kann auch nicht per OCR gelesen werden. Ein Signal dafür (Bildbezüge im XML gegen Bilder im Vorschau-PDF) ist in 03-14 gebaut und gemessen, aber nur als Testgröße; es gibt kein Hinweiswort, keine Texte in DE, EN und FR und keine Anzeige.
- **Messwert:** `l_03_image_dropped`, auf beiden Architekturen gleich: bei der EMF-Bombe als DOCX ein Bildbezug im XML, Vorschau `ok`, 0 Bilder im PDF, Signal schlägt an; 0 Fehlalarme auf 46 Fixtures und auf 9 echten Dateien; Positivkontrollen `fixture/docx_image.docx` und `fixture/odt_image.odt` je 1 von 1 Bezug wiedergefunden, die BuFI-ODT 263 von 263. Schwäche der Stichprobe: von den 9 echten Dateien tragen nur 2 überhaupt Bilder.
- **Belege (Tests):** `backend/tests/test_container_index.py::test_l_03_image_dropped`, `backend/tests/test_container_index_helpers.py` (Rechenhilfen `image_ref_count`, `image_dropped`, `false_alarms` mit Gegenprobe gegen `xml.etree`).
- **Wirksame Gegenmaßnahmen:** Keine im Produkt. Der Nutzer sieht die Vorschau, die das Bild nicht enthält, und erhält für gelesene Bilder den Hinweis `image_text_ocr`; ein still gefallenes Bild bleibt unerwähnt.
- **Restwirkung:** Ein Dokument, dessen Bild LibreOffice fallen lässt, wird geprüft, ohne dass jemand erfährt, dass ein Bildinhalt fehlt. Enthielt das Bild personenbezogene Daten, bleibt es unentdeckt, die spätere Schwärzung beträfe es ohnehin nicht, weil das Bild auch in der Kopie fehlt.
- **Fundstelle:** nur im Test gebaut, `backend/tests/test_container_index.py` (`test_l_03_image_dropped`) mit den Rechenhilfen `image_ref_count`, `image_dropped` und `false_alarms`; im Produkt gibt es kein Hinweiswort (`index/model.py` HintType kennt kein image_dropped).
- **Benannter Folgeplan (Owner 17.12.2026):** "Hinweis image_dropped", angelegt am 17.12.2026 in `deferred-items.md`. Inhalt: Hinweiswort in HintType und HintType.php, Texte in DE, EN und FR im Gleichstand, Anzeige auf der Prüfseite, **Messung** der Fehlalarmquote an einer breiteren Stichprobe echter Dateien mit Bildern (heute 9 Dateien, davon 2 mit Bildern).
- **Bedingung für Neubewertung:** die Messung des Folgeplans.
- **Owner-Entscheid 17.12.2026: nicht in Phase 3 bauen, Restwirkung annehmen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen zu (d): "image_dropped NICHT in Phase 3 bauen, Folgeplan mit Texten DE/EN/FR vormerken, Restwirkung als AR mit den gemessenen Zahlen".

---

## AR-03-06

**Titel:** SC1 DOCX/ODT bis Phase 7: die Abbildung einer XML-Spanne auf die Vorschau-Stelle liegt nur als Kandidatenliste vor

- **Threat-ID(s):** T-03-16 (Information Disclosure, Kandidatenliste wird als Zuordnung missverstanden und markiert eine falsche Stelle)
- **Befund:** Erfolgskriterium 1 der Phase verlangt den Rundweg jeder Textspanne auf dieselbe Stelle im Vorschau-PDF. Für Text-PDF und für die Vorschau-Einheiten selbst ist dieser Rundweg belegt (gleiche Strecke). Für DOCX und ODT ist die Abbildung XML-Spanne auf Vorschau-Stelle laut `03-CONTEXT.md` ausdrücklich zurückgestellt und nur als Kandidatenliste in `index/candidates.json` vorbereitet; festgelegt wird sie in Phase 7. Die ROADMAP bleibt unverändert.
- **Messwert:** Kandidatenliste am echten Korpus und an den Fixtures, 54 Office-Dateien, auf beiden Architekturen identisch (`l_03_index_profile.files.*.candidates`): 40745 Absätze gesamt, davon 10127 mit genau einem Kandidaten, 3838 mit mehreren ("several"), 3895 ohne Kandidaten ("none"), 3284 zu kurz ("too_short"), 114 ohne Treffer im Vorschaustrom ("unmatched") und 2 mehrdeutig ("ambiguous"). Für die größte Einzeldatei (BuFI-ODT): 16413 Absätze, 9175 mit genau einem, 3838 mit mehreren, 3400 ohne Kandidaten.
- **Fundstelle:** `backend/src/pii_redaction_backend/index/candidates.py:181` (`candidates`) und `:209` (`write_candidates`, schreibt `index/candidates.json`).
- **Belege (Tests):** `backend/tests/test_candidates.py`, `backend/tests/test_container_index_helpers.py` (`candidate_shares`), `backend/tests/test_container_index.py::test_l_03_index_profile_ladder_and_size`.
- **Wirksame Gegenmaßnahmen:** Die Liste steht nur im Index und wird in Phase 3 nirgends angezeigt; mehrere Kandidaten werden als mehrere geführt statt als erster Treffer; der Docstring verweist auf Phase 7.
- **Restwirkung:** Für DOCX und ODT kann Phase 3 keine Stelle im Vorschau-PDF zu einer XML-Spanne garantieren. Ein Viertel der Absätze hat genau einen Kandidaten, knapp ein Zehntel mehrere, knapp ein Zehntel keinen; die Entscheidung je Absatz fällt erst in Phase 7.
- **Bedingung für Neubewertung:** Phase 7 legt die Abbildung fest, dann wird dieser Eintrag durch den dortigen Beleg ersetzt.
- **Owner-Entscheid 17.12.2026: annehmen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen". Angenommen wird, dass der Rundweg für DOCX und ODT bis Phase 7 offen bleibt.

---

## AR-03-07

**Titel:** Das Grenztor prüft Importe, nicht jedes Öffnen einer Datei

- **Threat-ID(s):** T-03-32 (Elevation of Privilege, Server parst Index oder Fremd-XML)
- **Befund:** `backend/tests/test_server_boundary.py` prüft mit einem Syntaxbaum-Tor und einem Laufzeit-Tor, dass keine Serverdatei einen Indexleser oder Dokumentparser importiert. Ein Lesen von Index-Dateien per `open()` ohne solchen Import sähe dieses Tor nicht.
- **Messwert:** Zweite Linie, im Code nachgezählt: Der Server hat keinen Code, der eine Index-Datei öffnet. Fundstelle: `INDEX_DIR` kommt in `runner/` genau zweimal vor, beim Import und in `backend/src/pii_redaction_backend/runner/runner.py:943` (`shutil.rmtree(folder / INDEX_DIR, ignore_errors=True)`, also nur Löschen); `api/` nennt den Ordner nicht. Gelesen werden nur `hints.json` und `ocr-<n>.json` mit Größendeckel. Die PHP-App nimmt ihrerseits nur die geprüfte Hinweisliste an (03-08: geschlossene Wortliste aus `HintType.php`, Zahlenbereiche, Deckel 200).
- **Belege (Tests):** `backend/tests/test_server_boundary.py` (Syntaxbaum-Tor über `runner/` und `api/`, Laufzeit-Tor `tests/probes/server_imports.py`, je mit Selbsttest), `backend/tests/test_runner.py` (Löschpfade), `php/tests/Unit/` (dritte Prüfung der Hinweisliste).
- **Wirksame Gegenmaßnahmen:** Index-Dateien liegen 0600 in einem Ordner 0700 des Auftragsordners, das Index-Kind schreibt nur dorthin, der Server löscht den Ordner im Fehlerpfad und bei purge; die Antwort des Kindes wird dreifach geprüft (Kind, Server, PHP).
- **Restwirkung:** Ein künftiger Serverpfad, der eine Index-Datei mit `open()` läse und selbst zerlegte, bliebe vom Tor unbemerkt; gefunden würde er nur im Review oder durch das Volumen- und Kanarienscan-Tor.
- **Bedingung für Neubewertung:** Erste Serverfunktion, die Dateien des Auftragsordners jenseits von `hints.json` und `ocr-<n>.json` liest; dann wird das Tor um eine Regel für `open()` auf `INDEX_DIR` erweitert.
- **Owner-Entscheid 17.12.2026: annehmen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen". Angenommen wird die Reichweite des Importtors mit dem Code-Beleg als zweiter Linie.

---

## AR-03-08

**Titel:** BEFUND MIT BELEGTER URSACHE, kein angenommenes Restrisiko: die Gegenprobe des Indexdeckels beißt auf arm64 nicht und macht den Test dort rot

- **Threat-ID(s):** T-03-36 (Profilgrenzen geschätzt statt gemessen), T-03-28 (Index übergroß oder Lauf endlos)
- **Befund:** Zur Leiter gehört eine Gegenprobe: unter einem viel zu kleinen Adressraum (256 MiB) soll das Index-Kind abbrechen und nichts hinterlassen. Auf amd64 tut es das (`exit 2`, kein Index, keine hints.json). Auf arm64 lief derselbe Fall unter demselben Deckel durch.
- **Messwert:** `l_03_index_capped`, Datei `real/1800107.pdf`, Deckel 256 MiB: amd64 `end=exit:2`, `exit=2`, `index_left=false`, `hints_left=false`, VmPeak 259352 kB nach 53,4 s; arm64 `end=ok`, `exit=0`, `index_left=true`, `hints_left=true`, VmPeak 261788 kB nach 100,3 s. Der freie Lauf derselben Datei brauchte 535044 kB (amd64) bzw. 559316 kB (arm64) VmPeak, der glibc-Allokator belegt unter einem harten RLIMIT_AS also deutlich weniger virtuellen Speicher.
- **Belege (Tests):** `backend/tests/test_container_index.py::test_l_03_index_profile_ladder_and_size` (Leiter mit Positivkontrolle und Gegenprobe), `backend/tests/test_container_index_helpers.py` (`ladder_caps`, `proposal`).
- **Wirksame Gegenmaßnahmen:** Die Positivkontrolle trägt auf beiden Architekturen (Sprossen 768, 1024 und 1280 MiB liefen durch); der gesetzte Deckel (AR-03-09) stützt sich auf den VmPeak beider Architekturen, nicht auf die Gegenprobe. Das Kind ist ohnehin fail-closed: jede Ausnahme endet als `exit 2` ohne Rückstand.
- **Folge, gemessen am 17.12.2026 (Lauf 49964376278, SHA aae7e50):** Das ist nicht nur eine Lücke im Beleg, sondern ein **roter Test**. `test_l_03_index_profile_ladder_and_size` prüft `assert capped_word != OK` ("the positive control: the apparatus can see an abort", `backend/tests/test_container_index.py:1244`) sowie `not capped["index_left"]` und `not capped["hints_left"]`. Auf arm64 meldet die Gegenprobe `word=ok`, `index_left=true`, `hints_left=true`, der Test schlägt dort also fehl (genau ein `F` im Fortschritt an dieser Stelle, 04:53:24; auf amd64 steht dort ein Punkt und der Lauf endet mit 146 passed). Damit ist **nicht** der Deckel falsch, sondern die Gegenprobe zu schwach: 256 MiB reichen dem Index-Kind auf arm64 (VmPeak unter dem Deckel 261788 kB gegen 559316 kB im freien Lauf).
- **Restwirkung, falls nicht behoben:** Für arm64 wäre nicht belegt, dass der Adressraum-Deckel einen Lauf wirklich abbricht; belegt wäre nur, dass er die echte Arbeit nicht behindert. Ein Angriff, der den Index-Speicher treiben will, trifft dort zuerst die Wanduhr (510 s) und den Indexdeckel (256 MiB, AR-03-11), nicht RLIMIT_AS.
- **Ursache, belegt am 17.12.2026 (nicht vermutet):** Die Gegenprobe stand auf der Kante des Bedarfs, und der Deckel wirkt auf arm64 sehr wohl. Vier Zahlen aus `03-MEASUREMENTS.json` tragen das, alle aus Lauf 49964376278 auf derselben Datei `real/1800107.pdf`:
  1. **Der Deckel lag am Bedarf, nicht weit darunter.** 256 MiB sind 262144 kB. Gemessen unter diesem Deckel: arm64 `vmpeak_kb` **261788** (`03-MEASUREMENTS.json:4272`), also **356 kB** darunter, Lauf geht durch; amd64 `vmpeak_kb` **259352** (`03-MEASUREMENTS.json:87`), dort passt die nächste Anforderung nicht mehr und das Kind endet `exit:2`. Ein Unterschied von 2436 kB zwischen zwei Architekturen entscheidet also über das Ergebnis: das ist keine Aussage über den Deckel, sondern eine Münze.
  2. **Der Bedarf selbst ist auf beiden Architekturen gleich.** `vmhwm_kb` unter dem Deckel: amd64 **220344** (`03-MEASUREMENTS.json:86`), arm64 **220052** (`03-MEASUREMENTS.json:4271`), Unterschied 0,13 Prozent. Die Arbeit braucht rund 215 MiB wirklich belegten Speicher; ein Deckel von 256 MiB liegt nur 19 Prozent darüber. Der Kommentar im Test ("far under any measured peak") war damit falsch.
  3. **Positivkontrolle, dass RLIMIT_AS auf arm64 greift:** im Kind steht die Grenze in /proc, `as_limit` **268435456** (`03-MEASUREMENTS.json:4260`), und derselbe Lauf ohne Deckel braucht auf arm64 `vmpeak_kb` **559316** (`03-MEASUREMENTS.json:7021`). Der Allokator hat sich unter dem Deckel also um 297 MB kleiner eingerichtet. Ein nicht gesetzter oder wirkungsloser Deckel sähe anders aus: dann stünden dort wieder 559316 kB.
  4. **Gegenprobe zur Deutung "arm64 ist einfach genügsamer":** Sie trägt nicht, denn ohne Deckel braucht arm64 **mehr** als amd64 (559316 gegen 535044 kB, `03-MEASUREMENTS.json:2836`). Der Unterschied entsteht erst unter Druck, in der Verwaltung des virtuellen Adressraums, nicht im Bedarf der Arbeit.
  **Schluss:** Es ist kein Produktbefund. Der Deckel ist gesetzt, sichtbar und wirksam; falsch war das Prüfmuster, das mit einem einzigen festen Wert dicht am Bedarf arbeitete und dessen Ausgang deshalb von der Architektur abhing.
- **Fix, gebaut am 17.12.2026:** Die Gegenprobe ist kein fester Wert mehr, sondern eine absteigende Leiter mit Abbruch beim ersten Treffer: `CAPPED_RUNGS = (256, 192, 128, 96)` MiB (`backend/tests/test_container_index.py:445`). Gefahren wird von oben, bis eine Sprosse das Kind wirklich stoppt; die erste beißende Sprosse ist der Messwert (`bit`, `rungs` und `tried` in `l_03_index_capped`). Dass irgendeine Sprosse beißen muss, ist kein Hoffen: belegter Speicher kann den Adressraum nie übersteigen, und der Bedarf liegt bei 220052 kB, also über jeder Sprosse ab 192 MiB. Dieselbe Leiter läuft jetzt auch für das OCR-Kind, dessen Gegenprobe mit `vmpeak_kb` 259972 (amd64, `03-MEASUREMENTS.json:2910`) und 260500 (arm64, `03-MEASUREMENTS.json:7095`) ebenso dicht an 262144 kB stand; dort beißt sie heute auf beiden Architekturen (`word=verdict_failed`), aber mit demselben Abstand von wenigen MB zur Kante. Neu geprüft wird außerdem, was die alte Fassung gar nicht ansah: `capped_problems` (`backend/tests/test_container_index.py:1163`) lässt eine Sprosse nur gelten, wenn das Kind wirklich unter seinem Deckel lief (`as_limit` gleich dem Deckel in Byte) und sein VmPeak den Deckel nicht übersteigt, und verlangt vom beißenden Lauf, dass weder Index noch hints.json noch eine Einheit übrig bleibt. Fünf lokale Gegenproben in `backend/tests/test_container_index_helpers.py` lassen jede dieser Regeln einzeln feuern, darunter der arm64-Fall von Lauf 49964376278 ("ein Durchlauf ist keine Entwarnung"). Kosten: auf amd64 keine (256 MiB beißt dort sofort), auf arm64 ein zusätzlicher Indexlauf von rund 100 s je Leiter.
- **Beleg, Lauf 50062550025 vom 17.12.2026 (SHA 31025a4, beide Architekturen grün), Abschnitt `l_03_capped_recheck` in `03-MEASUREMENTS.json`:** Die Gegenprobe beißt jetzt auf beiden Architekturen, und der Lauf hat die Ursache noch einmal bestätigt, ohne dass das beabsichtigt war: **die beiden Architekturen haben die Rollen getauscht.**

  | Sprosse | amd64 | arm64 |
  |---|---|---|
  | 256 MiB | `"vmpeak_kb": 261112,` (`:8407`), `"word": "ok"` (`:8408`), lief durch | `"vmpeak_kb": 261212,` (`:8499`), `"word": "exit:2"` (`:8500`), abgebrochen, nichts übrig |
  | 192 MiB | `"vmpeak_kb": 191680,` (`:8423`), `"word": "exit:2"` (`:8424`), abgebrochen, nichts übrig | nicht nötig, 256 hat schon gebissen |

  Im Lauf davor (49964376278) war es genau andersherum: dort brach amd64 bei 256 MiB ab und arm64 lief durch. Die beiden VmPeak-Werte unter dem Deckel liegen in diesem Lauf 100 kB auseinander (261112 gegen 261212 kB, beide unter 262144 kB) und haben trotzdem entgegengesetzte Ausgänge. Damit ist belegt, dass der alte Ausgang keine Eigenschaft der Architektur war, sondern ein Münzwurf an der Kante. **Mit der alten Fassung wäre dieser Lauf auf amd64 rot gewesen**; die absteigende Leiter hat ihn aufgefangen und bei 192 MiB einen Messwert geliefert (`as_limit` 201326592, VmHWM dort nur noch 146992 kB, Abbruch nach 2,6 s statt 62,9 s). `capped_problems` ist auf beiden Architekturen leer: jede Sprosse lief wirklich unter ihrem Deckel und keine überschritt ihn. Die Gegenprobe des OCR-Kindes beißt auf beiden bei 256 MiB (`word=verdict_failed`, `unit_left=false`).
- **Bedingung für Neubewertung: erfüllt.** `sandbox.yml` ist auf dem SHA 31025a4 auf amd64 (146 passed) und arm64 (145 passed, 1 übersprungen mit Grund) grün, die Gegenprobe beißt auf beiden. Diese Zeile ist damit **geschlossen**; eine neue Bewertung braucht es erst, wenn der Bedarf des Index-Kindes unter die unterste Sprosse (96 MiB) fällt, dann greift keine Sprosse mehr und der Test sagt es.
- **Owner-Auftrag 17.12.2026: Ursache belegen und beheben, nicht annehmen.** Wortlaut: "Finde die Ursache, statt sie zu vermuten, und behebe sie so, dass die Gegenprobe auf BEIDEN Architekturen wirklich beisst. Eine Gegenprobe, die stumm bleibt, ist ein Fehler des Pruefmusters und keine Entwarnung. Wenn sich herausstellt, dass der Deckel selbst auf arm64 anders wirkt, ist das ein Produktbefund und du meldest ihn mir, statt den Test anzupassen." Ergebnis der Prüfung: der Deckel wirkt auf arm64 (Punkt 3 oben), also kein Produktbefund, sondern ein Fehler des Prüfmusters, und der wurde behoben.

---

## AR-03-09

**Titel:** Grenzen des Index-Kinds: RLIMIT_AS 1024 MiB, Wanduhr 510 s, NEED 640 MiB

- **Threat-ID(s):** T-03-44 (Profilgrenzen ohne Messung im Produkt), T-03-28 (Index übergroß oder Lauf endlos), T-03-26 (übernommenes Index-Kind)
- **Befund:** Bis zu diesem Plan trug das Profil `index` Startwerte (2 GiB, 300 s) und der RAM-Wächter 768 MiB. Gemessen wird jetzt am echten Korpus auf beiden Architekturen.
- **Messwert:** Höchster VmPeak eines durchgelaufenen Index-Kindes 559316 kB (arm64) und 535044 kB (amd64), beide auf `real/1800107.pdf` mit 112 Seiten; x 1,5 = 819,3 MiB, aufgerundet auf 256 MiB = **1024 MiB**. Leiter 1,25/1,5/2 (768, 1024, 1280 MiB) lief auf beiden Architekturen durch. Höchster VmPeak überhaupt: 816 MiB (amd64) bzw. 792 MiB (arm64) für die 451-seitige BuFI-ODT, die das Produkt vorher als `too_many_pages` ablehnt. Wanduhr: schlimmste gemessene Dauer je Seite innerhalb des Seitendeckels 838,6 ms (arm64, 93923 ms für 112 Seiten; amd64 685,3 ms), auf 300 Seiten hochgerechnet 251,6 s, x 2 = 503,2 s, aufgerundet auf 30 s = **510 s**. NEED: höchster Spitzen-RSS VmHWM 503560 kB (amd64; arm64 494212 kB) x 1,25 = 614,7 MiB, aufgerundet auf 64 MiB = **640 MiB**.
- **Belege (Tests):** `backend/tests/test_jail_profiles.py` (`test_the_index_cap_is_the_measured_value_of_the_larger_architecture`, `test_the_index_wall_clock_covers_the_measured_page_cost_of_300_pages`, `test_the_index_need_is_the_measured_peak_rss`, je mit Rundungsprüfung und Kommentarprüfung), `backend/tests/test_container_index.py::test_l_03_index_profile_ladder_and_size`.
- **Wirksame Gegenmaßnahmen:** Deckel, Wanduhr und RLIMIT_CPU je Prozess, Gruppen-Kill, `oom_score_adj 1000`, fail-closed ohne Rückstand, RAM-Wächter vor dem Start, Seitendeckel MAX_PAGES 300 der Vorprüfung.
- **Restwirkung:** Die Werte gelten für den gemessenen Korpus. Eine Datei, die mehr Anker je Seite erzeugt als `1800107.pdf`, kann den Deckel erreichen und endet dann als `index_failed`; jenseits des Seitendeckels trifft sie ohnehin die Vorprüfung. Die alte Wanduhr von 300 s hat die 451-seitige ODT auf beiden Architekturen abgeschnitten (`word=timeout`), eine 300-seitige Datei desselben Zuschnitts hätte sie knapp verfehlt.
- **Bedingung für Neubewertung:** Neue Dokumentart mit deutlich mehr Einheiten je Seite; Änderung an `index/office.py` oder `index/store.py`, die den Speicher oder die Dauer verschiebt; jede Änderung von MAX_PAGES.
- **Owner-Entscheid 17.12.2026: setzen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen: "a1 RLIMIT_AS index = 1024 MiB (VmPeak 559316 kB arm64 x 1,5, Raster 256, Lauf 49851687229)", "a2 Wanduhr index = 510 s (838,6 ms/Seite arm64 x 300 x 2, aufgerundet auf 30 s)", "a4 NEED nach Rasterregel des Plans: index 640 MiB".

---

## AR-03-10

**Titel:** Grenzen des OCR-Kinds: RLIMIT_AS 1536 MiB, Wanduhr 120 s je Seite, NEED 832 MiB

- **Threat-ID(s):** T-03-44 (Profilgrenzen ohne Messung im Produkt), T-03-30 (Speicherbombe über OCR-Rendering)
- **Befund:** Das Profil `index_ocr` trug Startwerte (2 GiB, 120 s). Gemessen wird jetzt die teuerste Seite des Korpus und der Fixtures.
- **Messwert:** Höchster VmPeak eines OCR-Kindes 893068 kB (arm64) und 892192 kB (amd64), beide auf `fixture/pdf_ocr_large.pdf` Seite 1 (die Seite über dem Renderdeckel); x 1,5 = 1308,2 MiB, aufgerundet auf 256 MiB = **1536 MiB**. Leiter 1,25/1,5/2 (1280, 1536, 1792 MiB) lief auf beiden Architekturen durch; Gegenprobe mit 256 MiB endet als `verdict_failed` ohne übrig gebliebene Einheit (beide Architekturen). Wanduhr: längste gemessene Seite 21436 ms (arm64; amd64 21379 ms), also 18 Prozent der **120 s**, die bleiben. NEED: höchster Spitzen-RSS VmHWM 666052 kB (amd64; arm64 665508 kB) x 1,25 = 813,1 MiB, aufgerundet auf 64 MiB = **832 MiB**. 64 von 64 Kandidatenseiten liefen durch.
- **Belege (Tests):** `backend/tests/test_jail_profiles.py` (`test_the_index_ocr_cap_is_the_measured_value_of_the_larger_architecture`, `test_the_index_ocr_wall_clock_stays_at_the_measured_page_cost`, `test_the_index_ocr_need_is_the_measured_peak_rss`), `backend/tests/test_container_index.py::test_l_03_ocr_start_profile_ladder_and_projection`.
- **Wirksame Gegenmaßnahmen:** dpi-Deckel nach MAX_RENDER_PIXELS vor dem Rendern, ein Kind je Seite, tessdata explizit in der Leseliste, deny_connect, fail-closed mit `image_text_unread` statt stillem Verlust.
- **Restwirkung:** Der Wert stammt von einer Fixture, die absichtlich über dem Renderdeckel liegt; echte Seiten blieben darunter (Median 2,9 bis 3,0 s, Spitze 21,4 s). Eine künftige Engine-Version mit größerem Speicherbedarf könnte den Deckel erreichen, das Kind endet dann je Seite mit `image_text_unread`.
- **Bedingung für Neubewertung:** Neue MuPDF- oder Tesseract-Version im Abbild; Änderung von MAX_RENDER_PIXELS; Bündelung mehrerer Seiten in ein Kind (AR-03-04).
- **Owner-Entscheid 17.12.2026: setzen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen: "a3 RLIMIT_AS index_ocr = 1536 MiB (VmPeak 893068 kB arm64 x 1,5, Raster 256), Wanduhr 120 s je Seite bleibt", "a4 NEED nach Rasterregel des Plans: ... index_ocr 832 MiB (Raster 64, Faktor 1,25)".

---

## AR-03-11

**Titel:** MAX_INDEX_BYTES bleibt 256 MiB, jetzt gemessen statt geschätzt

- **Threat-ID(s):** T-03-28 (Index übergroß oder Lauf endlos), T-03-44 (Grenzen ohne Messung im Produkt)
- **Befund:** Der Deckel für die Gesamtgröße eines Index stand als Startwert bei 256 MiB (Annahme A6 der Recherche: etwa 15 MB für 300 Seiten). Gemessen wird jetzt die größte Indexgröße je Seite am echten Korpus.
- **Messwert:** `l_03_index_size`, auf beiden Architekturen identisch: größte Indexgröße je Seite 383696 B, x 300 Seiten (MAX_PAGES) x Faktor 2 = 219,6 MiB, aufgerundet auf 64 MiB = **256 MiB**, also genau der heutige Wert. Größter wirklich geschriebener Index: 48345733 B (amd64) bzw. 48345690 B (arm64) für die 126-seitige abgeleitete ODT, das ist knapp ein Fünftel des Deckels. Annahme A6 war damit um den Faktor drei zu niedrig je Seite, der Deckel trägt trotzdem.
- **Belege (Tests):** `backend/tests/test_index_store.py` (Deckel je Einheit und gesamt), `backend/tests/test_container_index.py::test_l_03_index_profile_ladder_and_size`, `backend/tests/test_jail_profiles.py::test_the_index_profile_is_closed_and_capped` (`file_size >= MAX_INDEX_BYTES`).
- **Wirksame Gegenmaßnahmen:** Der Schreiber prüft Einzel- und Gesamtgröße, `load()` prüft beim Lesen erneut, RLIMIT_FSIZE des Profils liegt auf demselben Wert, ein Überlauf endet fail-closed ohne Rückstand.
- **Restwirkung:** Ein Dokument mit mehr als 383696 B Index je Seite über viele Seiten erreicht den Deckel und endet als `index_failed`, ohne dass der Nutzer erfährt, woran es lag (die Begründung nennt bewusst keine Einzelheiten). Belegt ist dieser Weg an der EMF-Bombe (AR-03-12).
- **Bedingung für Neubewertung:** Eine echte Datei, die den Deckel erreicht; Änderung der Spalten des Index.
- **Owner-Entscheid 17.12.2026: unverändert lassen, Kommentar auf den Messwert umstellen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen: "b MAX_INDEX_BYTES bleibt 256 MiB, nur Kommentar vom Startwert auf den Messwert".

---

## AR-03-12

**Titel:** Binärträger werden als Text indexiert, die EMF-Bombe endet deshalb als index_failed

- **Threat-ID(s):** T-03-12 (Denial of Service, Zip- oder XML-Bombe im Original), T-03-28 (Index übergroß oder Lauf endlos)
- **Befund:** `index/office.py` nimmt den Text jedes Elements in den Strom auf, auch den eines Binärträgers wie `office:binary-data` oder `w:binData`. Eine ODT, die ihr EMF als base64 in `office:binary-data` trägt, liefert damit eine einzige XML-Einheit von Millionen Zeichen. Das Index-Kind arbeitet sie ab, bis der Größendeckel greift, und der Auftrag endet als `index_failed` statt wie sein harmloser Zwilling als `review`.
- **Messwert:** Containerlauf 49851687229, Fall `emf_odt_binary_data`: amd64 `state=index_failed`, 74,0 s, VmPeak 1417080 kB, VmHWM 1249692 kB; arm64 dasselbe Ergebnis, 84,7 s, VmPeak 1422016 kB; beide ohne Rückstand (`left=0`, `zombies=0`). Zwilling `emf_odt_binary_data_plain` mit kleinem EMF: `review` in 3,3 s, VmPeak 338176 kB. Ursache lokal ohne Container nachgestellt (echter Indexweg, 17.12.2026): base64-Nutzlast 8289672 Zeichen in einem Textknoten, `office_units` macht daraus eine XML-Einheit mit 8289680 Zeichen (15,9 s), `resolve_visibility` 36,3 s, dann `ValueError: index size over the cap` im Schreiber; Spitze 1454 MB nach 71,7 s, also derselbe Verlauf wie in CI.
- **Belege (Tests):** `backend/tests/test_container_bombs.py::test_bomb_run` (geschlossene Liste jetzt mit `('failed', 'index_failed')`, Begründung im Kommentar), `backend/tests/test_container_bombs_helpers.py` (Selbsttest der Liste), `backend/tests/test_index_store.py` (Größendeckel).
- **Wirksame Gegenmaßnahmen:** Fail-closed: der Schreiber bricht ab, das Kind räumt Index und hints.json weg und endet `exit 2`, der Server meldet `index_failed` ohne Einzelheiten; Vorprüfung begrenzt Mitgliedsgröße (64 MiB) und Paketgröße (256 MiB); mit dem neuen Deckel von 1024 MiB (AR-03-09) wird dieselbe Bombe künftig früher gestoppt, statt 74 bis 85 s zu laufen.
- **Restwirkung:** Ein Dokument, das Binärdaten als Text trägt, kostet das Index-Kind bis zu seiner Wanduhr Rechenzeit und bis zu seinem Deckel Speicher, bevor es abgelehnt wird; ein Auftrag zur Zeit, also keine Verstärkung über mehrere Aufträge. Dokumente, die solche Träger harmlos nutzen (ein kleines eingebettetes Bild), verlieren nichts, ihr base64 steht aber unnötig im Index und zählt gegen den Größendeckel.
- **Fundstelle:** `backend/src/pii_redaction_backend/index/office.py:420` (`draft.add(element.text or "", ...)` in `walk`, also der Text JEDES Elements, auch der eines Binärträgers).
- **Benannter Folgeplan (Owner 17.12.2026):** "Text von Binärträgern nicht indexieren", angelegt am 17.12.2026 in `deferred-items.md`. Inhalt: Trägerliste belegen statt raten (`office:binary-data`, `w:binData` und verwandte), RED/GREEN, **Messung derselben Bombe vorher und nachher** (heute 74,0 s und VmPeak 1417080 kB auf amd64, 84,7 s und 1422016 kB auf arm64), danach endet dieser Fall wie sein Zwilling als `review` und dieser Eintrag wird geschlossen.
- **Bedingung für Neubewertung:** die Messung des Folgeplans.
- **Owner-Entscheid 17.12.2026: geschlossene Liste erweitern, Produktfix als Folgeplan.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen zu (f): "Variante C: die geschlossene Liste in test_container_bombs.py nimmt ('failed', 'index_failed') jetzt auf, mit dem Messwert als Begruendung; Produktfix in index/office.py als Folgeplan".

---

## AR-03-13

**Titel:** Die Render-Wanduhr von 60 s ist für 300 bildreiche Seiten nicht gemessen

- **Threat-ID(s):** T-03-07 (Denial of Service, 300 Seiten mit großer Fläche im Render-Kind)
- **Befund:** Das Render-Kind rendert alle Seiten eines Dokuments in einem Lauf innerhalb von 60 s. Gemessen wurde das auf einer reinen Textdrucksache; für bildreiche Seiten gibt es nur eine schwächere Schranke aus dem Korpuslauf.
- **Messwert:** `l_03_render_all`, `real/1913500.pdf`, 126 Seiten: 5,8 s (amd64) bzw. 6,6 s (arm64), also 46,3 bzw. 52,0 ms je Seite, VmPeak 130628 bzw. 130932 kB von 1024 MiB (12,5 Prozent); hochgerechnet auf 300 Seiten 13,9 bzw. 15,6 s, das sind 23 bis 26 Prozent der Wanduhr. Schwächere Schranke für bildreiche Seiten: `real/1800107.pdf` (112 Seiten, 144 Bilder) endete im Korpuslauf als `review`, das Rendern blieb also unter 60 s für 112 Seiten (unter 536 ms je Seite); auf 300 Seiten hochgerechnet wären das bis zu 161 s. Messwert für 300 bildreiche Seiten: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_container_index.py::test_l_03_render_all`, `backend/tests/test_container_corpus.py` (Produktweg von 1800107.pdf), `backend/tests/test_render.py` (dpi je Seite unter MAX_RENDER_PIXELS).
- **Wirksame Gegenmaßnahmen:** dpi wird je Seite unter MAX_RENDER_PIXELS gedrückt, der Seitendeckel MAX_PAGES 300 greift vor dem Rendern, ein Abbruch endet als `render_timeout` oder `render_failed`, beides geschlossene Ergebnisse ohne Rückstand.
- **Restwirkung:** Eine Datei mit 300 bildreichen Seiten könnte die Wanduhr erreichen; der Nutzer sieht dann "fehlgeschlagen" statt einer Prüfseite, es bleibt nichts liegen und es fließt nichts ab.
- **Benannter Folgeplan (Owner 17.12.2026):** "Nachmessung der Render-Wanduhr", angelegt am 17.12.2026 in `deferred-items.md`. Inhalt: `l_03_render_all` zusätzlich auf `real/1800107.pdf` (112 Seiten, 144 Bilder) fahren und die **gemessene** Dauer je Seite auf 300 Seiten hochrechnen; liegt sie über der Hälfte der Wanduhr, wird die Wanduhr auf den gemessenen Wert angehoben.
- **Bedingung für Neubewertung:** die Messung des Folgeplans.
- **Owner-Entscheid 17.12.2026: bei 60 s bleiben, Lücke annehmen und nachmessen.** Wortlaut des Owners: "alles wie empfohlen umsetzen und pushen"; im Einzelnen zu (e): "Render-Wanduhr bleibt 60 s, Luecke fuer bildreiche Seiten als AR mit der billigen Nachmessung im naechsten Lauf".

---

## AR-03-14

**Titel:** Der Zwischenspeicher der Korpus-Wandlung prüft einen Treffer an einem Fingerabdruck, nicht an einer neuen Wandlung

- **Threat-ID(s):** T-03-44 (eine Messung läuft auf einer Grundlage, die nicht die ist, für die sie gilt)
- **Befund:** Die sechs Wandlungen des echten Korpus (drei PDF je als DOCX und ODT, `ci/convert_corpus.py`) liefen bisher in jedem Lauf neu. Seit 17.12.2026 wird ihr Ergebnis in den Runner-Zwischenspeicher gelegt und bei gleichem Schlüssel wiederverwendet. Ein Treffer ist damit eine Aussage über einen Fingerabdruck und nicht über eine frisch gewandelte Datei: was der Fingerabdruck nicht erfasst, kann sich ändern, ohne den Schlüssel zu bewegen.
- **Messwert:** Kosten der Wandlung vor dem Umbau, Lauf 49964376278 (Schrittzeiten des Protokolls): arm64 38,9 min, amd64 21,0 min, davon das BuFI-Paar 21,7 min (docx 582,5 s, odt 718,7 s). Der arm64-Auftrag lief im selben Lauf nach 2:00:48 in `timeout-minutes: 120`. Nach dem Umbau, Lauf 50062550025 (SHA 31025a4, beide Beine `result=miss save=true`, der Speicher wurde in diesem Lauf also erst gefüllt): Wandlungsschritt **arm64 17,1 min** (`CORPUS-CONVERT-TOTAL files=6 ok=6 workers=3 ms=1025269`, Schritt 13:24:31 bis 13:41:37) und **amd64 7,75 min** (`ms=464684`, 13:24:09 bis 13:31:54), jede der sechs Wandlungen `result=ok`. Die Summe der sechs Einzeldauern ist dabei größer als der Schritt, und genau das ist der Beleg für die Nebenläufigkeit: arm64 45,3 min Arbeit in 17,1 min Wanduhr, amd64 21,9 min Arbeit in 7,75 min. Das Gedränge kostet auf arm64 16 Prozent mehr Arbeit (45,3 gegen 38,9 min seriell) und spart trotzdem 21,8 min Wanduhr; auf amd64 kostet es fast nichts (21,9 gegen 21,0 min) und spart 13,25 min. Wirkung des Zwischenspeichers selbst, gemessen im Lauf 50089651614 (SHA 3d13f89, Treffer auf demselben Fingerabdruck): `CORPUS-CONVERT-CACHE arch=amd64 result=hit save=false key=a70068552645c4980635a0be8609e6be1aa0b81776321d9d933b03dea44f5bb5` und `arch=arm64 result=hit save=false key=f0a121696a57dfd4b1c0e83db76f092623f4e48e0cef41dc171397b60302cfc1`, davor je `CORPUS-CONVERT-CHECK result=ok files=6`. Der Wandlungsschritt dauerte **1 s auf amd64** (15:36:30 bis 15:36:31) und **unter 1 s auf arm64** (15:36:08 bis 15:36:08) statt 7,75 bzw. 17,1 min, der Schritt "Save the converted corpus" blieb auf beiden Beinen `skipped`. Der arm64-Auftrag brauchte 91,1 min (15:32:50 bis 17:03:57) statt 110,1 min im miss-Lauf und 120,8 min vor dem Umbau.
- **Belege (Tests):** `backend/tests/test_workflows.py` (`convert_cache_problems` mit sieben Regeln und je einer Selbstprobe, die sie feuern lässt), `backend/tests/test_ci_convert_corpus.py` (Prüfmodus `--check` mit Positivkontrolle und fünf Negativfällen: kein Manifest, anderer Korpus, nicht ok, Größe, sha256).
- **Wirksame Gegenmaßnahmen:**
  1. Der Schlüssel trägt **beide** Hälften: den sha256 der Quelldateien selbst (nicht den Namen des Holskripts) und den Fingerabdruck des Wandlers, nämlich die Paketliste des Testabbilds (dort steht die LibreOffice-Version), `backend/Dockerfile`, `backend/uv.lock` und `ci/convert_corpus.py`. Ein Treffer gilt nur, wenn alles davon passt.
  2. Ein wiederhergestellter Ordner wird nicht geglaubt, sondern geprüft: `convert_corpus.py --check` verlangt ein Manifest über genau diese Quellen, jede Wandlung `ok` und jede Datei mit der verzeichneten Größe **und** ihrem sha256. Fällt die Prüfung durch, wird der Ordner verworfen und neu gewandelt.
  3. Ein regelmäßiger Volllauf ohne Zwischenspeicher: der geplante Lauf jeden Sonntag (`schedule`, cron `41 3 * * 0`) wandelt immer frisch, dazu der Schalter `fresh_convert` in `workflow_dispatch`. Ein Treffer kann sich also höchstens sieben Tage hinter einem Schlüssel verstecken.
  4. Im Protokoll und in der Schrittzusammenfassung steht je Lauf, was geschah: `CORPUS-CONVERT-CACHE arch=<arch> result=<hit|miss|fresh> save=<bool> key=<sha256>` und davor `CORPUS-CONVERT-KEY` mit den drei Teilfingerabdrücken und der Image-Id.
  5. In den Speicher kommt nur ein Ordner, der seine eigene Prüfung besteht; eine gescheiterte Wandlung erreicht `test_container_corpus.py` und nicht den Zwischenspeicher.
- **Restwirkung:** Ändert sich am Ergebnis einer Wandlung etwas, das keiner der vier Teilfingerabdrücke sieht (denkbar wäre eine Verhaltensänderung des Abbilds ohne Paketversionswechsel, etwa eine neue Schriftdatei aus einem unveränderten Paket), dann misst die Suite bis zu sieben Tage lang auf den alten abgeleiteten Dateien. Die Image-Id selbst steht bewusst **nicht** im Schlüssel: sie entsteht bei jedem Neubau ohne Build-Cache neu und würde jeden Treffer verhindern; sie wird stattdessen protokolliert, damit ein Leser zwei Läufe vergleichen kann.
- **Bedingung für Neubewertung:** Ein geplanter Volllauf, der mit frischer Wandlung ein anderes Ergebnis liefert als der Lauf davor mit Treffer. Dann wandert der fehlende Teil in den Fingerabdruck.
- **Owner-Auftrag 17.12.2026: so bauen.** Wortlaut: "Bau einen Zwischenspeicher fuer das Ergebnis der Wandlung: Schluessel aus dem Hash der Quelldateien des Korpus UND dem Digest des Testabbilds (und allem anderen, was das Ergebnis beeinflusst, etwa der LibreOffice-Version). Ein Treffer darf nur dann gelten, wenn beides passt. Die Gefahr ist ein veralteter Treffer, der einen Wandlungsfehler verdeckt. Dagegen: einen regelmaessigen Volllauf OHNE Zwischenspeicher (geplanter Auslauf oder ein Schalter in workflow_dispatch), und im Protokoll eine Zeile, die sagt, ob gewandelt oder aus dem Speicher geholt wurde." Dazu der Rahmen desselben Tages: "Umfang nicht kuerzen, sondern wenn Aufgaben parallel gehen, machen". Kein Test und keine Korpusdatei wurde aus dem Lauf genommen.

---

## Offene Entscheide (Stand 18.12.2026, aus der Phasenprüfung 03-VERIFICATION.md)

Die Phasenprüfung hat zwei Owner-Fragen gefunden, die in den SUMMARYs standen, aber nicht hier.
Die Kopfzeile dieser Datei sagt, dass offene Entscheide den Phasenabschluss blockieren, deshalb
stehen sie jetzt als eigene Punkte. Keiner von beiden hat einen Owner-Entscheid.

### O-03-01: Text in einer abgeschalteten Ebene bekommt nur `invisible_text`, nicht `hidden_layer`

- **Threat-ID(s):** T-03-19 (unsichtbarer Inhalt bleibt unbemerkt)
- **Befund:** Steht Text mit Render-Modus 3 (unsichtbar) in einer Ebene, die ausgeschaltet ist, meldet
  der Index nur `invisible_text`. Der Hinweis `hidden_layer` kommt nicht zusätzlich dazu. Der Prüfer
  bekommt damit einen Grund genannt, nicht beide.
- **Fundstelle:** `.planning/phases/03-positionsindex-und-dokumentmodell/deferred-items.md:13`; die Frage
  war dort ausdrücklich für 03-17 und Phase 5 notiert und blieb unbeantwortet.
- **Warum es zählt:** Phase 5 prüft, ob nach der Schwärzung noch etwas im Dokument steckt. Deckt sich
  dort ein Fund auf eine Ebene, die der Hinweis nie genannt hat, fehlt dem Prüfer die Spur.
- **Entscheidungsbedarf:** vor dem Start von Phase 5.
- **Owner-Entscheid 18.12.2026: alle zutreffenden Arten melden.** Erteilt als Auswahl
  "Alle zutreffenden Arten", auf die Frage, was der Prüfer bei einem mehrfach unsichtbaren Zeichen
  sehen soll. Wortlaut der gewählten Fassung: "Jedes Sichtbarkeitsbit eines Zeichens erzeugt seinen
  eigenen Hinweis, hier also invisible_text UND hidden_layer. Der Prüfer sieht beide Gründe, und
  Phase 5 kann einen Fund später auf die Ebene zurückführen." Damit ist O-03-01 entschieden und
  wandert in die Umsetzung, nicht in die Annahme.

### O-03-02: Schriftgröße genau 1 pt löst keinen `tiny_text` aus

- **Threat-ID(s):** T-03-19
- **Befund:** Die Regel ist strikt (`size < TINY_PT`, `backend/src/pii_redaction_backend/index/pdf.py:126`,
  `TINY_PT = 1.0` in `index/model.py:23`). Word lässt 1 pt als kleinste Schriftgröße zu. Genau diese
  Größe erzeugt deshalb keinen Hinweis, obwohl sie am Bildschirm unlesbar ist.
- **Fundstelle:** `03-07-SUMMARY.md:115` (Owner-Frage aus 03-07, Antwort F1 betraf nur "unter 1 pt").
- **Entscheidungsbedarf:** vor Phase 8 (Erkennung) oder früher, wenn Phase 4 einen Leck-Zoo-Fall
  mit 1 pt baut.
- **Owner-Entscheid 18.12.2026: 1 pt mitzählen.** Erteilt als Auswahl "1 pt mitzählen", Wortlaut der
  gewählten Fassung: "Die Regel wird auf kleiner oder gleich 1 pt geändert. Schließt genau die Lücke,
  die Word erzeugt, ohne neue Fehlalarme: unter 1 pt gab es nie legitimen Text." Die Grenze bleibt
  also bei 1 pt und wird nur einschließend; 4 pt wurde ausdrücklich nicht gewählt.


---

## AR-03-15: Die Ebene wird über ihren Namen und nur auf der Originalseite zugeordnet

Entstanden am 18.12.2026 bei der Umsetzung von O-03-01 (Commits e2bee3d und 71ea405).

- **Threat-ID(s):** T-03-19 (unsichtbarer Inhalt bleibt unbemerkt)
- **Befund:** Die Ursache der Lücke lag tiefer als vermutet, und das ist gemessen, nicht hergeleitet:
  eine abgeschaltete Ebene fehlt in `rawdict` nur so lange, wie ihr Text gemalt wird. Text mit
  Render-Modus 3 läuft bei MuPDF über `fz_ignore_text`, das die Ebene gar nicht fragt, und steht
  deshalb trotz abgeschalteter Ebene im Seitentext. Die bisherige Regel "nur in der Kopie mit allen
  Ebenen gefunden" konnte dort nichts finden. Neu benennt `page.get_texttrace()` die Ebene jeder
  Spanne (`span["layer"]`), und die Zeichen werden über Codepunkt und Ursprung zugeordnet
  (`index/pdf.py:272 bis 292`).
- **Belege (Tests):** `backend/tests/test_index_pdf.py`, vier Fälle: der Befund selbst (fordert
  `INVISIBLE` **und** `HIDDEN_LAYER` samt beider Hinweisworte), Gegenprobe mit eingeschalteter Ebene,
  schärfere Gegenprobe mit zwei Ebenen (nur die abgeschaltete trägt die Klasse, eine Regel die jede
  benannte Ebene markiert fällt durch), und derselbe Weg über ein OCMD, dessen Gruppe aus ist und in
  `/Order` fehlt (Annahme A7, gemessen: Bits 66 = INVISIBLE|HIDDEN_LAYER). Alle vier waren vor dem
  Fix rot. Vollsuite danach 3224 passed, 217 skipped.
- **Restwirkung 1, Name statt Objekt:** Die Zuordnung läuft über den **Namen** der Gruppe. Zwei
  Gruppen mit demselben Namen, davon eine ausgeschaltet, markieren beide; das ist fail closed, also
  lieber ein Hinweis zu viel. Eine abgeschaltete Gruppe **ohne** `/Name` bekommt dagegen keinen Namen
  und damit kein Bit. Beide Fälle sind aus dem Code hergeleitet, nicht gebaut.
- **Restwirkung 2, nur die Originalseite:** Markiert wird der Seitentext der Originalseite. Für
  Zeichen, die erst aus der CropBox-Kopie stammen (Text außerhalb einer verschobenen CropBox), wird
  die Ebenenzuordnung nicht erneut berechnet. Ein unsichtbares Zeichen, das gleichzeitig außerhalb
  der CropBox **und** in einer abgeschalteten Ebene liegt, bekäme weiterhin nur `offpage_text` und
  `invisible_text`. Hergeleitet, nicht gemessen, und bewusst nicht mitgebaut (Umfang).
- **Bedingung für Neubewertung:** Ein Fall des Leck-Zoos (Phase 4) oder ein Fund des unabhängigen
  Prüfers (Phase 5), der eine abgeschaltete Ebene ohne Namen oder die Kombination aus CropBox und
  Ebene trifft. Dann wandert die Zuordnung vom Namen auf die Gruppennummer und wird auch auf der
  Kopie berechnet.
- **Owner-Entscheid:** der Entscheid vom 18.12.2026 zu O-03-01 ("alle zutreffenden Arten") ist
  umgesetzt; diese beiden Restwirkungen sind die Grenze dieser Umsetzung und stehen hier, damit
  Phase 4 und 5 sie treffen können.
