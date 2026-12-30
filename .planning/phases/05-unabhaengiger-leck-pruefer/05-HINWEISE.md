# Hinweise an die Ausführer der Phase 5

Aus der vierten Planprüfung (30.12.2026, Stand 74b542b: 0 Blocker, 0 Warnungen). Vor dem jeweiligen Plan lesen und beim Bauen lösen.

- **05-26, 05-17:** Änderungen ab dem SHA des jeweiligen Belegs vergleichen, nicht ab dem letzten `reviewed-head`. Nach einem roten Lauf ist der neuer als die Sicherheitsprüfung.
- **05-23, 05-05:** Ein Bild im Kachelmuster als `to_read` führen und `pattern_content` als eigenen Fund schreiben, sonst wird sein Text nicht gelesen.
- **05-31, Zeit:** `leak_render` hat 60 s je Seite, ein Bild braucht bis 6,6 s. `limit_reached` muss vor der Wanduhr greifen.
- **05-31, Deckung:** Einen Fall mit etwa 80 Prozent Deckung ergänzen. Rechnerisch gilt ein Bild bis etwa 81 Prozent als gezeigt.
- **05-31, 05-17:** Balken mit 6 und 8 Punkt Höhe als Fälle festhalten (im Modell bleibt ein Balken bis 6 Punkt ohne Fund), ein Raster aus schmalen Streifen in der Risikoliste nennen.
- **05-10, 05-34 (beide Welle 6):** `orphan_content` für `docx_cropped_image` erst nach 05-34 werten.
- **05-34:** Schreibschrift als gezeichnete Umrisse bauen, falls keine freie Schrift im Repo liegt.
- **05-02:** Beim Einbau prüfen, welche obersten Pakete das Rad von pypdfium2 mitbringt. Weitere gehören in `test_server_boundary.py`, `probes/server_imports.py` und `test_runner.py` (Folge aus 05-01).

## Befunde aus dem Bau von 05-03 (30.12.2026, Beleg: 05-03-SUMMARY.md)

- **05-05 und 05-21:** PDFium gibt einen Trennstrich am Zeilenende als U+FFFE ohne Umbruch aus. Ohne Regel dafür geht `encodings_break` in dieser Schicht verloren.
- **05-07:** An `orphan_paths`, `orphan_wrong_map` und `orphan_symbolic` ist `orphan_content` der einzige Fund.
- **05-07 und 05-11:** Alle drei Textmaschinen lesen Text einer abgeschalteten Ebene und melden ihn als Seitentext. `is_visible` wäre dort wahr, obwohl nichts gezeichnet wird; aufhalten muss ihn `orphan_content`.
- **05-07 und 05-28:** Alle fünf `attachment_kinds` tragen `/EF`. Regeln nur für `/AF` oder `/Collection` sind damit nicht einzeln belegt und brauchen eigene Fälle.
- **05-28:** `undrawn_form_removed` hat weiter ein gezeichnetes Formular und Muster, `hidden_layer_removed` eine leere abgeschaltete Ebene. Eine Regel, die nur auf das Vorhandensein schaut, meldet dort falsch.
- **05-28:** Nicht gebaut ist ein angehängtes PDF ohne Filter, dessen Objekte eine Byte-Suche in der äußeren Datei sieht. Diesen Fall selbst bauen.
- **05-33:** Alle Marker teilen den Kanarienwert. Die Prüfung "hier passt kein gesuchter Wert" braucht ein anderes Wort als einen zweiten Marker.
- **05-18:** Die Gegenstücke der drei verschlüsselten Dateien melden weiterhin `encrypted`.
- **05-23:** `embedded_images` allein an `unused_image` steht in `ONLY_LAYER` als ungemessen.
- **Allgemein:** Jeder neue Tesseract-Aufruf in Tests muss in `backend/tests/test_zoo_ocr_languages.py` eingetragen sein, sonst wird die Gesamtreihe rot.

## Befunde aus dem Bau von 05-05 (31.12.2026, Beleg: 05-05-SUMMARY.md)

- **05-11, Groß- und Kleinschreibung:** Weder 05-05 noch 05-11 regelt sie, `normalize` lässt sie stehen. Ein Leck in anderer Schreibweise darf nicht als sauber gelten: ohne Unterscheidung suchen, Fehlalarme messen und in 05-17 nennen.
- **05-11:** `refuted_points(heads, plan)` vor der Antwort abfragen; jeder Punkt darin braucht `met=False`, sonst ist der Lauf failed statt blind. Ein ungelesenes Kontrollbild widerlegt die Pixelschicht auf allen Seiten.
- **05-11:** Werte mit Bindestrich auch ohne ihn suchen ("Kai-" und "Uwe" am Zeilenende werden "KaiUwe"). Bei Treffern über zwei Zeilen je Zeile ein Rechteck.
- **05-11, Phase 8:** 05-05 lässt genau einen erwarteten Wert für `office_text` zu, 05-11 will jedes Pseudonym gefunden sehen. Mehrere Pseudonyme in DOCX und ODT sind so nicht ausdrückbar; in Phase 8 entscheiden.
- **05-09, 05-23:** Der Server trägt `languages` und `control_image` per `dataclasses.replace` nach und führt die Seitenköpfe der Pixelschicht zu einem zusammen.
- **05-13:** `plan_layers` aus 05-05 heißt dort `layer_plan`; in 05-05 liegt nur `full_coverage(request)`.
- **05-13, 05-22:** Der Kopf aus dem zweiten Lauf auf einer Altrevision gehört nicht in `Answers.heads`, seine Funde gehen über `findings`.
- **05-13, 05-23:** Weniger Bilder als genannt ist failed (05-13), nicht "Kontrolle nicht erfüllt" (05-23).
- **05-16, 05-21:** Boxen gerundet schreiben. Hochgerechnet ergeben 300 sehr dichte Seiten rund 52 MB bei einer Grenze von 64 MiB.
- **05-18:** Eine Leerseite mit weißem Untergrundbild gilt als blind und hält die Ausgabe an. Häufigkeit zählen und dem Owner in 05-17 nennen.
- **05-21:** Rohtext samt U+FFFE unverändert an `normalize` geben und je Rohzeichen eine Box schreiben.
- **05-34:** Vorschaubilder und weitere Einzelbilder brauchen eine eigene Nummer.
- **05-06:** Modulnamen dürfen mit einer Ziffer beginnen (mypyc).

## Befunde aus dem Bau von 05-29 (31.12.2026, Beleg: 05-29-SUMMARY.md)

- **05-10, 05-11 (Pläne berichtigt):** Der Textexport von LibreOffice enthält verborgenen Text. Exporttreffer zählen nur so weit als sichtbar, wie die Rohschicht sie sichtbar findet.
- **05-07, 05-10:** Das Waisenteil heißt `word/footer1.xml`. Eine reine Namensregel hielte es für sichtbar. Ein Teil ohne Beziehung ist nie sichtbar und trägt `office_part`.
- **05-07:** Die Tiefengrenze 3 ist nur mit 5 und 2 Archiven geprüft; Fälle mit genau 3 und 4 ergänzen. Das OLE-Teil könnte zusätzlich `part_unknown` auslösen. Bei `docx_svg` ist `image_inline` neben `image_vector` kein Fehler.
- **05-07:** Gepackte PNG-Textblöcke (`zTXt`, `iTXt`) hat keine Kleindatei. Den Fall selbst bauen.
- **05-23:** Tesseract las auch das 14-Pixel-Bild, es bleibt trotzdem `unverifiable`. Aus Fotokorn entstehen in der Vergrößerung falsche Wörter (`--psm 6` und `11`).
- **05-11:** Das weiße Wort in `docx_image_alpha` hat im PDF von LibreOffice einen schwachen Rand; eine Pixelschicht könnte es erkennen.
- **05-20:** `cases.json` heißt in 05-03 und 05-29 gleich, getrennte Ordner verwenden.
- **Eigener kleiner Auftrag, noch offen:** `ci/make_index_fixtures.py` nutzt die Bedingung `ooow:1 == 1`, ohne den Namensraum `ooow` zu erklären. Der verborgene Text ist dort vermutlich sichtbar (ungemessen). Messen, dann berichtigen, weil diese Dateien den Lese-Teil der App belegen.

## Befunde aus dem Bau von 05-02 (31.12.2026, Beleg: 05-02-SUMMARY.md und 05-PACKAGES.md)

- **05-06, 05-20, 05-21, Erlaubnisliste zur Laufzeit:** Gemessen unter Windows, unter Linux nachmessen. Erlaubt je Kind nur, was sein Werkzeug wirklich lädt:
  - `pypdf`: dazu `cryptography`, `_cffi_backend`, `_openssl`.
  - `pdfminer.high_level`: dazu `cryptography`, `charset_normalizer`, `_cffi_backend`, `_openssl`, `_cython_3_3_0`, `cython_runtime`.
  - `pypdfium2`: dazu `pypdfium2_cfg`, `pypdfium2_raw`.
  - `rapidfuzz.fuzz`: dazu `_cython_3_3_0`, `cython_runtime`.
  - Der Name `_cython_3_3_0` trägt die Fassung von Cython. Ein Test muss anschlagen, wenn er sich mit einem neuen Rad ändert.
- **05-06, 05-21, Entscheid zu `PIL`:** `pypdf` lädt `PIL`, wenn es da ist, braucht es für Text aber nicht (gemessen: mit `sys.modules["PIL"] = None` vor dem Import lädt `pypdf` ohne Fehler und ohne `PIL`). Das pypdf-Kind sperrt `PIL` so vor dem ersten Import, `PIL` bleibt außerhalb der Erlaubnisliste. Ein Eintrag mit dem Wert `None` in `sys.modules` ist nicht geladen und zählt nicht in `loaded_modules`. Je ein Fall: mit Sperre angenommen, ohne Sperre failed. An den Kleindateien belegen, dass der Text mit und ohne `PIL` gleich ist.
- **05-06, 05-09:** `import pypdfium2` lädt weder numpy noch `PIL`.
- **05-12, 05-21:** `PDFIUM_INFO` ist ein Objekt, in den Prüfsatz gehört `str(PDFIUM_INFO)`.
- **05-16:** Beim ersten Bau des Abbilds `import pypdfium2` und die Fassung auf amd64 und arm64 zeigen.
- **05-17:** Dem Owner nennen: Die PDFium-Datei im Rad ist ein eigener Bau des pypdfium2-Projekts, nicht `bblanchon/pdfium-binaries`, wie die Recherche annahm.
- **Offen, kein Plan:** `pymupdf4llm` kommt mit PyMuPDF und fehlt in den Sperrlisten des Servers; ein Import in einer Funktion fiele nicht auf.
