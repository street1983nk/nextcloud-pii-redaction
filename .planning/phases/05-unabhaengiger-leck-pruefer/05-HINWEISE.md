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
