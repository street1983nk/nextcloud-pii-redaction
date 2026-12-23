# Quick 261223-kxs: Kanäle lesen alles oder verweigern

Auftrag der Hauptsitzung vom 23.12.2026, ausgeführt auf main e712b49. Der Plan wurde in der
Vorsitzung entworfen (measure_streams.py lag als Artefakt vor); dieser Text ist der Umfang,
wie er übergeben wurde.

## Umfang

1. **pdf_raw_stream** übergeht beschädigte oder zu große Ströme und Filter außer Flate still:
   erst MESSEN, dann die Textfilter lesen (ASCIIHex, ASCII85, LZW, RunLength, Ketten,
   Prädiktoren) oder sauber verweigern; Bildfilter benennen statt jede Datei ungültig zu
   machen.
2. **ENTSCHIEDEN:** /Dests im Katalog wird eigene Zoo-Klasse (Stufe A, LibreOffice); eine
   Datei mit beiden Formen messen, names_dests liest beide getrennt.
3. **pdf_revisions** liest Glyphennummern über glyphs.py, wenn die Messung zeigt, dass ein
   Wert durchrutscht.
4. **Gruppenwache (e):** Die Zählung überspringt Einträge, die sie nicht lesen darf
   (hidepid=noaccess); _kill_group unterdrückt nur ProcessLookupError, ein EPERM verließe
   die Wache vor reap_group. Beides mit rotem Test zuerst belegen, dann fixen.

## Regeln

Roter Test zuerst, Mutationstests, jeden Kanal einzeln messen, kein Urteil weicher machen.
Vorher-Stand belegen (check_manifest --strict 28/0/1, Vollsuite 4516 passed 373 skipped),
Nachher-Stand ebenso; Zahlen dürfen wachsen, nie schrumpfen ohne Begründung.
