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
