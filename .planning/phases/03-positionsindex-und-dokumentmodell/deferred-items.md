# Phase 3: Zurückgestellte Befunde

- 2026-12-16 (bei 03-14, Messung am echten Korpus im Container, lokal Docker Desktop amd64): DOCX MIT TABELLE OHNE TABELLENSTIL SCHEITERT IM INDEX-KIND. `real/sh-1.docx` und `real/sh-2.docx` (2 von 7 echten DOCX des Korpus) enden im Index-Kind mit Exit 2, im Produkt also `index_failed`. Ursache in-process belegt (nur Ausnahmetyp und Stapel, kein Text): `AttributeError` in `index/office.py:252 _attribute`, aufgerufen aus `index/office_display.py:367 _run_props` über `resolve_visibility`. Die Zeile `_attribute(_child(_child(table, "w:tblPr"), "w:tblStyle"), "w:val")` übergibt `None`, sobald eine Tabelle kein `w:tblPr` oder kein `w:tblStyle` hat; `_child` prüft `None`, `_attribute` nicht. Vorbestehend seit afab323 (03-07), nicht durch 03-14 verursacht, daher nicht behoben (Scope-Regel). Vorschlag: `_attribute` gibt für `None` `None` zurück, Test mit Tabelle ohne `w:tblPr` und ohne `w:tblStyle`; danach den Korpuslauf (`l_03_index_profile`) wiederholen. Gehört vor den Push in 03-17, sonst bekommen echte Behörden-DOCX mit einfacher Tabelle `index_failed`.
  - BEHOBEN 2026-12-16 (Quick nach 03-15, vor dem Push in 03-17): RED db73653 (Tabelle ohne `w:tblPr`, mit leerem `w:tblPr`, mit `w:tblPr` ohne `w:tblStyle`; Tabelle ohne Stil übernimmt den Standard-Tabellenstil), GREEN d2c9f2a. `_run_props` reicht kein `None` mehr an `_attribute`; ohne `w:tblStyle` gilt wie in Word der Standard-Tabellenstil (`w:type="table"`, `w:default`, ECMA-376 17.7.4.17), ohne einen solchen nur Dokument- und Absatzebene. Kein Hinweis entfällt: vorher endete die Datei mit `index_failed`, ein versteckender Standard-Tabellenstil wird jetzt sogar zusätzlich erkannt. Gegenprobe im Testabbild (t0314 plus neuer Code, echter Runner, gefängnisgebundenes Index-Kind, echte Sonde): `sh-1.docx` review 9 Seiten, `sh-2.docx` review 13 Seiten; Positivkontrolle mit dem alten Abbild t0314: beide `index_failed`. `test_container_corpus.py::test_negative_soffice_over_a_small_cap...` im selben Abbild grün (1 passed, Kontrolle review).
- 2026-12-16 (bei 03-14, dieselbe Messung): `real/1800107.pdf` (Bundestag, 112 Seiten) endet im Index-Kind nach 60 s mit Exit 2. Ursache in-process belegt: `FzErrorFormat` aus `pymupdf xref_get_key` in `index/pdf_meta.py:123 _xmp_count` (über `pdf_hints`, `pdf_units`): ein Objekt der Datei lässt sich nicht laden, die XMP-Zählung fängt das nicht ab, der ganze Index scheitert. Vorbestehend seit 03-09. Fail-closed ist das Ergebnis (`index_failed`), aber eine einzige kaputte Objektnummer kostet die ganze Datei. Vorschlag: `_xmp_count` (und die übrigen xref-Schleifen in `pdf_meta.py`) überspringen ein nicht ladbares Objekt und zählen es als eigenen Hinweis oder als `xmp_metadata`; Owner-Entscheid, ob ein unlesbares Objekt einen Hinweis bekommt.
  - BEHOBEN 2026-12-16 (Quick nach 03-15, vor dem Push in 03-17): Auslöser von Hand belegt: keine kaputte XMP, sondern Objektnummern ohne Eintrag in irgendeinem xref-Abschnitt unterhalb von `/Size` (1800107.pdf: `/Size 1630`, kein Eintrag für 1602 und 1606 bis 1626); pymupdf wirft dort bei jedem Lesen `FzErrorFormat` ("cannot find object in xref"). Ein falscher Offset wirft nicht (MuPDF repariert), ein beschädigtes Objekt mit Eintrag wirft `FzErrorSyntax`. RED 23552df (plus 7faeaab, Import für pyright), GREEN 612d0b8: `_xmp_count` und `_info_count` überspringen nur `FzErrorFormat`, `FzErrorSyntax` beendet den Index weiter (fail closed). Wo ein Hinweis entfällt (XMP-Strom oder Info-Wörterbuch genau in der Lücke), zeigt der Test es und belegt den Grund: MuPDF lädt unter der Nummer nichts, und das Neuschreiben wie in `workers/placeholder.py` (garbage=4) behält die Bytes nicht; die Gegenkontrolle mit Eintrag meldet denselben Strom. Ladbare XMP neben der Lücke meldet weiter. Offen für den Owner: ob das Original selbst (es bleibt in Nextcloud und trägt die Bytes) dafür einen eigenen Hinweis bekommen soll. Gegenprobe im Testabbild: 1800107.pdf review 112 Seiten (656 s lokal mit OCR-Kindern, Zahl für die CI-Dauer in 03-17); in-process gemeldet: `xmp_metadata`, `document_properties`, `bookmarks`, `older_revision`, `covered_text`; Positivkontrolle t0314: `index_failed`.
- 2026-12-16 (bei 03-14): Die Blockschrift-PDF `pdf_ocr_bitmap` (03-01, 5x7-Rasterschrift ohne Pillow) liest MuPDFs Tesseract im Image nicht: bester Treffer 13 Abweichungen auf 26 Zeichen (`l_03_ocr_bitmap best_edits=13`), das Tor von 03-14 ist damit rot, wie der Plan es für diesen Fall verlangt. Gegenprobe mit eigenem Nachbau derselben Rastergröße: 13 Abweichungen; Lücke 2 statt 1 Rasterpunkt: 12; mit Weichzeichnen (reines Python, 3x3-Box, 6 Durchgänge): 4. Die Rasterschrift selbst ist das Problem, nicht Auflösung oder Abstand. Die Pillow-Fälle (XObject, Inline, DOCX, ODT) lesen fehlerfrei (0 Abweichungen). Entscheid für 03-15/03-17: anderer Bau der Blockschrift (Strichschrift mit Kantenglättung in reinem Python) oder Pillow-Bild im Runner; bis dahin fehlt der OCR-Beleg im echten Aufbau (03-17, Checker W9).
- 2026-12-16 (bei 03-14): Jailed Kinder lesen lokal (Docker Desktop, Windows-Bind-Mount, nur lesend) eine Datei direkt aus dem Mount nicht (Exit 2 ohne stderr), dieselbe Datei als Kopie im Arbeitsordner schon. Die Containertests von 03-14 kopieren jede Quelle deshalb als `src.<fmt>` in den Arbeitsordner, wie der Runner es tut. Ob das auf dem Linux-Runner (ext4-Bind-Mount) genauso ist, ist nicht gemessen und für das Produkt ohne Belang (der Runner liest nie aus einem Mount).
- 2026-12-16 (bei 03-14, zweiter Korpuslauf): Das soffice-Kind endete einmal nach 771 ms mit SIGKILL auf der kleinen Fixture `odt_hidden_text.odt` (Vorschau-Wort `signal:9`); im ersten Lauf und in den übrigen rund 100 soffice-Läufen beider Läufe nicht. Ursache nicht untersucht (die Wanduhr von 120 s war weit entfernt; ob der Kernel oder das RLIMIT_CPU das Kind beendete, ist nicht geprüft). Im Produkt wäre das `render_failed` für eine harmlose Datei. Nachgehen vor dem Store-Release (Owner-Regel "Risiko immer nachgehen"): Häufigkeit in CI messen, `stderr_tail` und Gruppenwächter prüfen.
- 2026-12-16 (bei 03-14, lokal Docker Desktop amd64, Zahlen nicht CI): Die Vorschau großer abgeleiteter DOCX (`1913500_pdf.docx` 3,9 MB, `BMBF_BuFI-2024_Hauptband_pdf.docx`, `1800107_pdf.docx`) endet an der soffice-Wanduhr von 120 s; die ODT-Fassungen derselben PDFs wandeln in 24 bis 69 s. Das Index-Kind braucht für `1913500_pdf.odt` (126 Seiten, 16 665 Absatz-Einheiten) 89 bis 129 s; hochgerechnet auf 300 Seiten liegt das an der Wanduhr des Profils index (300 s), `BMBF_BuFI-2024_Hauptband_pdf.odt` (451 Seiten, über MAX_PAGES) endete an ihr. Entscheid über die Wanduhr des Profils index in 03-17 mit den CI-Zahlen beider Architekturen.
- 2026-12-16 (bei 03-16, lokaler Playwright-Lauf gegen Nextcloud 33.0.8 im Container): Ab Nextcloud 33 ist `#content` fest am Fenster und schneidet Überlauf ab (`overflow: clip`), die Seite selbst scrollt nie. Für die Prüfseite in 03-16 behoben (eigener Scrollbereich in `review.css`, Bildhelfer vergrößert das Sichtfenster). Nicht geprüft sind die übrigen Flächen: Einstellungen (`admin.spec.ts`, Owner-Lehre: dort scrollt `#app-content-vue`) und Dateien. Ob deren Vollseitenbilder abgeschnitten sind, beim nächsten CI-Artefakt (03-17) an den Bildern nachsehen; ein abgeschnittenes Bild gehört vor die Abnahme in 03-18 gelöst.
  - GEKLÄRT 2026-12-18, Behauptung bestätigt sich NICHT: beide Flächen sind vollständig im Bild. Nachgesehen wurde am Artefakt des grünen Laufs 50150208009 (SHA 13a3e11, `playwright-stable33-...-sqlite` und `playwright-stable35-...-sqlite`), je mehrere Breiten, hell und dunkel, DE, EN und FR. Die Sonderbehandlung greift auf diesen Flächen gar nicht, weil `reviewOverflow()` nur `#pii-review` liest (`ci/playwright/helpers.ts:1099-1103`) und das Sichtfenster nur bei `extra > 0` wächst (`:1120-1124`): alle Admin- und Dateien-Bilder sind deshalb exakt 900 px hoch, während die Prüfseitenbilder auf 1263 bzw. 1582 px wachsen. Sie brauchen die Vergrößerung aber nicht, der Inhalt passt. Belege: `de-w375-light__admin__ok.png` (Knopf "Erneut prüfen" mit rund 580 px Luft darunter), `de-w375-light__admin__geminderter-schutz-landlock_scope.png` (längster Zustand mit zwei Streifen, endet bei rund 540 px), `en-w375-dark__admin__backend_missing.png` (beide Knöpfe im Bild), `de-w1280-dark__dateien__menue-pdf.png` (Kontextmenü endet rund 240 px über der Unterkante), `fr-w375-light__dateien__toast-wiederholungsgrenze.png` (längster Text, vierzeilig, endet bei rund 885 von 900 px).
  - RANDBEOBACHTUNG dabei, nicht unsere Fläche: auf den 1280er Admin-Bildern ist Nextclouds EIGENE linke Einstellungs-Navigation unten angeschnitten (NC 33: Eintrag "PII Redaction" bei y rund 881 halb im Bild; NC 35 endet die Liste bei "Benachrichtigungen"). Das ist Nextclouds selbst scrollender Navigationsbereich, von unserem Inhalt fehlt nichts. Soll der eigene Navigationseintrag im Belegbild vollständig zu sehen sein, müsste der Bildhelfer zusätzlich `#app-navigation` berücksichtigen. Eigene kleine Entscheidung, kein Abnahmehindernis, nicht gebaut.
- 2026-12-16 (bei 03-16): Die Bilder des Rasters vor 03-16 (Phase 2, Lauf 02-39) dürften auf Nextcloud 33 bis 35 dasselbe Abschneiden zeigen: alles unterhalb des ersten Bildschirms (Seitenbild, Fußzeile) fehlte. Mit dem neuen Bildhelfer zeigt der Lauf in 03-17 die Prüfseite erstmals vollständig; die Abnahme in 03-18 sollte die vorher abgenommenen Prüfseiten-Bilder deshalb neu ansehen.
- 2026-12-16 (bei 03-15, Indexkind im Testabbild an einer Variante der gemischten Fixture): Text mit Render-Modus 3 innerhalb einer abgeschalteten Ebene bekommt nur `invisible_text`, nicht zusätzlich `hidden_layer`. Gefunden, weil `3 Tr` ohne `q/Q` im Grafikzustand weiterlebt und die Ebenenzeile dahinter mit unsichtbar machte; die Fixture kapselt den Modus jetzt in `q/Q`. Der Prüfer wird gewarnt (ein Hinweis bleibt), aber die Art "in einer Ebene" fehlt. Owner-Frage für 03-17/Phase 5: sollen bei mehreren Sichtbarkeitsbits eines Zeichens alle Hinweisarten erscheinen? Nicht behoben (Scope).
- 2026-12-16 (bei 03-15, lokaler Ende-zu-Ende-Aufbau mit dem Abbild nextcloud:34.0.3-apache und groupfolders 22.0.8 aus dem Store): `ci/seed.sh` scheiterte einmal am MKCOL in `Akten/Gesperrt` mit 409, wenige Sekunden später sah alice den Teamordner (Rechte 31). Wettlauf zwischen `groupfolders:group` und dem Einhängen. In CI (Server-Checkout) nicht beobachtet; in 03-17 auf den Läufen beider Architekturen beobachten, sonst eine kurze Warteschleife auf den Ordner in seed.sh.
- 2026-12-16 (bei 03-15): Die Volumensuche greift mit `grep -P` über das ganze Arbeitsvolumen. Heute liegen dort nur state.db und work/; sobald die Modelle (rund 1,8 GB) im Volume liegen, Laufzeit und Verhalten von `grep -P` an den echten Modelldateien messen (Probe mit 300 MB Zufallsdaten: Treffer gefunden, unter 1 s).
- 2026-12-17 (bei 03-17, Owner-Entscheid zu (c)): FOLGEPLAN OCR-KOSTEN JE KIND. Gemessen in Lauf 49851687229: Startaufschlag je OCR-Kind 674 ms (amd64) und 757 ms (arm64), das sind 22 bis 26 Prozent einer Bildseite und 28 bis 29 Prozent einer Seite mit nur gefüllten Pfaden; aus Summen gerechnet kostet ein Kind bei 48 MB Index rund 6,4 s gegen 2,4 bis 3,0 s für dieselbe Seite einzeln. Owner: "OCR-Schnitt bleibt je Seite; Folgeplan anlegen, der zuerst _next_uid nur aus dem Kopf liest und die Kandidatenregel schaerft, mit Messung vorher und nachher". Inhalt des Folgeplans: `_next_uid` nur aus `header.json` statt aus dem ganzen Index; Kandidatenregel für Seiten mit nur gefüllten Pfaden schärfen (124 von 126 Seiten einer reinen Textdrucksache gelten heute als Kandidat); Messung vorher und nachher auf derselben Datei; Bündelung mehrerer Seiten in ein Kind erst, wenn das nicht reicht. Siehe AR-03-04.
- 2026-12-17 (bei 03-17, Owner-Entscheid zu (d)): FOLGEPLAN HINWEIS image_dropped. Signal ist gemessen (Bombe erkannt, 0 Fehlalarme auf 46 Fixtures und 9 echten Dateien, Positivkontrollen 1 von 1 und 263 von 263), aber nur als Testgröße. Owner: "image_dropped NICHT in Phase 3 bauen, Folgeplan mit Texten DE/EN/FR vormerken, Restwirkung als AR mit den gemessenen Zahlen". Inhalt: Hinweiswort in HintType, Texte in DE, EN und FR im Gleichstand, Anzeige auf der Prüfseite, breitere Stichprobe echter Dateien mit Bildern. Siehe AR-03-05.
- 2026-12-17 (bei 03-17, Owner-Entscheid zu (f)): FOLGEPLAN BINÄRTRÄGER NICHT ALS TEXT INDEXIEREN. `index/office.py` nimmt den Text jedes Elements auf, auch den von `office:binary-data` und `w:binData`. Lokal belegt (echter Indexweg, ohne Container): die EMF-Bombe liefert 8 289 672 base64-Zeichen in EINER XML-Einheit, `office_units` 15,9 s, `resolve_visibility` 36,3 s, danach `ValueError: index size over the cap`, Spitze 1454 MB nach 71,7 s; in CI 74,0 s (amd64) und 84,7 s (arm64). Owner: "Produktfix in index/office.py als Folgeplan". Inhalt: Text von Binärträgern überspringen (Liste der Träger belegen, nicht raten), RED/GREEN, Messung derselben Bombe vorher und nachher, dazu eine Gegenprobe des Indexdeckels, die auch auf arm64 beißt (AR-03-08). Siehe AR-03-12.
- 2026-12-17 (bei 03-17, Owner-Entscheid zu (e)): NACHMESSUNG RENDER-WANDUHR. `l_03_render_all` misst heute nur eine reine Textdrucksache (126 Seiten in 5,8 bzw. 6,6 s). Für bildreiche Seiten gibt es nur die schwache Schranke aus dem Korpuslauf (1800107.pdf, 112 Seiten mit 144 Bildern, unter 60 s). Owner: "Render-Wanduhr bleibt 60 s, Luecke fuer bildreiche Seiten als AR mit der billigen Nachmessung im naechsten Lauf". Inhalt: `l_03_render_all` zusätzlich auf `real/1800107.pdf` fahren; braucht der Lauf mehr als die Hälfte der Wanduhr, wird sie auf einen gemessenen Wert angehoben. Siehe AR-03-13.
- 2026-12-17 (bei 03-17, Lauf 49851687229): DER CONTAINERSCHRITT FINDET EINE VERALTETE TESTARBEIT ERST SPÄT. Die Renderarbeit von `test_container_soffice.py` übergab seit Plan 03-04 einen Dateinamen, wo `workers/render.py` den Ausgabeordner nimmt; aufgefallen ist das erst im ersten vollen Containerlauf nach 03-04, also 13 Pläne später, und es riss drei Tests mit (darunter zwei der Phase 2). Vorschlag als eigener kleiner Plan: ein lokales Tor, das jede Arbeit der `profile_works`-Liste gegen die Argumentprüfung ihres Kindes hält (render nimmt drei Argumente, das zweite ist ein Ordner), mit Positivkontrolle (eine absichtlich falsche Arbeit muss das Tor auslösen); Messung ist das Tor selbst, es läuft ohne Container. Gemeldet an die Hauptsession am 17.12.2026.
- 2026-12-17 (bei 03-17, Owner-Regel "jedem Befund nachgehen"): FOLGEPLAN GEGENPROBE DES INDEXDECKELS, DIE AUCH AUF ARM64 BEISST. Gemessen in Lauf 49851687229 (`l_03_index_capped`, `real/1800107.pdf`, Deckel 256 MiB): amd64 bricht ab (`end=exit:2`, kein Index, keine hints.json), arm64 läuft durch (`end=ok`, `exit=0`, `index_left=true`), weil der Allokator unter einem harten RLIMIT_AS weniger virtuellen Speicher belegt (freier Lauf 559316 kB gegen 261788 kB unter dem Deckel). Damit ist für arm64 nur die Positivkontrolle belegt, nicht das Beißen des Deckels. Vorschlag: die Sprosse der Gegenprobe senken (oder eine Datei mit höherem Bedarf wählen), bis das Kind auf beiden Architekturen abbricht, und den Wert als Messung festhalten; Positivkontrolle bleibt die Leiter. Siehe AR-03-08.
- 2026-12-17 (bei 03-17, neuer Befund beim Schreiben der Risikodatei): GESCHLOSSENE LISTE DES OOM-ECKENMODULS KENNT index_failed NICHT. `backend/tests/test_container_oom_corner.py:95` führt `CLOSED_REASONS` ohne `failed/index_failed`, obwohl das Modul den echten Produktweg fährt (`product_path.run_product`, Zeilen 431 und 536) und Phase 3 die Index-Stufe hinter die Vorschau gesetzt hat. Heute kein Fehler: alle vier Ecken (corner_sigkill, below_sigkill, below_exit, soffice_real_256) scheitern absichtlich schon in der Vorschau und enden `render_failed` oder `render_timeout` (Lauf 49851687229, OOM-CORNER-Zeilen), die Index-Stufe wird nie erreicht. Die Unerreichbarkeit ist aber eine Annahme, kein Tor. Vorschlag (nicht in diesem Plan, weil er einen weiteren Containerlauf kostet): im Modul ausdrücklich prüfen, dass die Stufenfolge nie `indexing` enthält, dann bleibt die kurze Liste belegt; alternativ `failed/index_failed` mit Begründung aufnehmen. Gemeldet an die Hauptsession am 17.12.2026.
- 2026-12-18 (bei Phase 4 gefunden, gehoert aber Phase 3): FOLGEPLAN PFAD JE ELEMENT STATT NEU
  BERECHNET. `walk()` in `index/office.py:409` ruft fuer **jedes** Element `self.tree.getpath(element)`,
  dazu ein zweites Mal `getpath(child)` fuer jeden Nachlauf. lxml muss dafuer bei gleichnamigen
  Geschwistern deren Zahl ermitteln, und das waechst ueberproportional. Gemessen am 18.12.2026 auf
  ruhiger Maschine, zweimal bestaetigt und ueber vier Groessen hochgezogen (Stilkette aus
  `test_a_very_deep_chain_resolves_fast`): 2500 Stile 0,10 s, 5000 0,28 s, 10000 2,15 s, 20000
  17,94 s, also **Faktor 7,7 bis 8,3 bei jeder Verdoppelung**. Die Stilaufloesung selbst, um die es
  dem Test geht, braucht dabei nur 0,48 bis 0,67 s und skaliert gut; der Testaufbau kostet 0,02 s.
  Das Profil nennt die Stelle eindeutig: `walk` traegt 2,26 s Eigenzeit von 2,8 s Gesamtzeit bei
  10000 Stilen.
  Folge fuer das Produkt: hochgerechnet kosten 40000 Stile rund zweieinhalb Minuten und 60000 naehern
  sich der Wanduhr des Index-Kindes von 510 s. Ein gewoehnliches Dokument traegt einige hundert
  Stile, der Fall ist also keiner des Alltags, sondern einer des Angriffs, und dort faengt ihn die
  Wanduhr ab, knapper als gedacht.
  Nebenbefund am Test: `test_a_very_deep_chain_resolves_fast` misst die Summe aus Lesen und
  Aufloesen gegen eine Grenze von 30 s. Da 18 der 19 s auf das Lesen entfallen, schuetzt die Grenze
  nicht die Aussage, die der Name verspricht, und unter Last (mehrere Ausfuehrer) reisst sie: dort
  wurden 32 bis 69 s gemessen.
  **Owner-Entscheid 18.12.2026, Auswahl "Ursache beheben, eigener Plan":** den Pfad beim Hinabsteigen
  mitfuehren statt ihn je Element neu zu berechnen. Auflage desselben Entscheids: RED/GREEN und eine
  Gegenprobe, die belegt, dass **jeder Anker Zeichen fuer Zeichen derselbe bleibt**, weil ein
  falscher Anker die Schwaerzung an die falsche Stelle setzen wuerde. Dazu den Test aufteilen, damit
  die Aufloesung eng und die Lesezeit mit ihrer gemessenen Zahl gehalten wird.
  - BEHOBEN 2026-12-18 (Quick 261218-q8v, lokal, nichts gepusht): RED dba547a (Ankerorakel mit
    Form, Zugehoerigkeit, Inhalt und Tail-Laufeigenschaft, Zeittest aufgeteilt), GREEN 6843c06 (der
    Pfad wird beim Hinabsteigen mitgefuehrt), davor 71e65a5 (die getpath-Regeln als Literale und die
    drei Haertefaelle). `_Walker.walk` nimmt den Pfad als Parameter; `_steps` baut je Elternknoten in
    einem Durchgang die Pfade aller Kinder, `_units` holt `getpath` nur noch einmal je TEIL fuer die
    Wurzel, der zweite Aufruf je Nachlauf entfaellt ganz, und der Rueckfall auf `self.tree.getpath(`
    bleibt die einzige Stelle in der Walk-Schleife (Quellgate ohne Kommentarzeilen).
    GEGENPROBE (`backend/tests/probes/anchor_parity.py`, laedt die Vorfassung ueber
    `git show dba547a:` und `spec_from_file_location`): 58 Dateien, 123 Einheiten, 20 959 Anker,
    0 Abweichungen, Rueckgabewert 0. Positivkontrolle im selben Lauf: ein um einen Geschwister
    verschobener Tail-Anker wird gesehen.
    MESSUNG (Prozessorzeit, ruhige Maschine, je zweimal, `office_walk_bench.py`; Wanduhr lag
    durchweg 0,00 bis 0,03 s darueber):

    | Stile | praefixiert alt | praefixiert neu | Standard-NS alt | Standard-NS neu |
    |---|---|---|---|---|
    | 2500 | 0,05 s | 0,03 s | 0,06 s | 0,03 s |
    | 5000 | 0,17 s | 0,06 s | 0,28 s | 0,06 s |
    | 10000 | 1,09 s | 0,13 s | 1,35 s | 0,14 s |
    | 20000 | 5,34 s | 0,30 s | 5,70 s | 0,28 s |

    Faktor je Verdoppelung von 3,7 bis 6,4 auf 2,0 bis 2,4; bei 20000 Stilen faellt die Lesezeit um
    das 17,8fache (praefixiert) und das 20,4fache (Standard-Namensraum), also um mehr als eine
    Groessenordnung. Die `*`-Kette ist damit NICHT schlechter als die praefixierte, der befuerchtete
    Rest von T-q8v-03 tritt nicht ein.
    GRENZEN: `test_a_very_deep_chain_is_read_in_bounded_time` steht auf 3,0 s Prozessorzeit
    (Zehnfaches der gemessenen 0,250 bis 0,281 s, aufgerundet, Mindestwert 3,0 s);
    `test_a_very_deep_chain_resolves_fast` steht auf 5,0 s Prozessorzeit (Fuenffaches der gemessenen
    0,156 bis 0,172 s waere 0,9 s, es entscheidet der Mindestwert 5,0 s). Beide Fenster umfassen je
    genau einen Aufruf, der Bau der Kette liegt ausserhalb.
    KORREKTUR AM BEFUND OBEN: die 17,94 s bei 20000 Stilen waren WANDUHR unter Last. Auf ruhiger
    Maschine misst dieselbe Lesung 5,27 bis 5,36 s Prozessorzeit; 17,94 / 5,34 ist 3,36, also genau
    der Lastfaktor, den der Befund selbst nennt. Der rote Schritt war deshalb mit 5,36 s gegen die
    Grenze von 5,0 s knapper als erwartet, aber in zwei Laeufen reproduzierbar rot.
    OFFENE LUECKEN:
    - AR-q8v-01 (vorbestehend, NICHT von diesem Quick verursacht): BEHOBEN am 19.12.2026 durch
      Quick 261219-4j6. Befund unveraendert: zwei Praefixe auf EINER URI machen den getpath-Pfad
      falsch aufloesbar. libxml2 zaehlt den Schritt je PRAEFIX, XPath waehlt je NAMENSRAUM-URI; bei
      `<a:root xmlns:a="U" xmlns:a2="U"><a:x n="1"/><a2:x n="2"/><a:x n="3"/>` schreibt lxml fuer
      das dritte Kind `/a:root/a:x[2]`, und dieser Pfad loest auf das ZWEITE auf. Die 46 Fixtures
      und die neun Zoo-DOCX tragen keinen solchen Alias (gemessen: 0 Faelle), der Haertefall 1
      sieben. Fall des Angriffs, nicht des Alltags.
      KORREKTUR AM BEFUND: der Satz "wuerde in einem solchen Teil die Schwaerzung am falschen
      Element schneiden" stand als Tatsache da, gemessen ist aber ein BEDINGTER Satz. Er gilt nur
      fuer einen Verbraucher, der einen Pfadstring gegen einen Baum aufloest, und am 19.12.2026
      gab es keinen: kein `.xpath(`, `iterfind(`, `findall(` oder `etree.XPath` im Produktcode, die
      `.find(`-Treffer in `index/candidates.py:140`, `index/normalize.py:120` und
      `workers/soffice.py:265` sind Zeichenkettensuchen, und `Index.anchor()` hatte im Produktcode
      keinen Aufrufer.
      BEHEBUNG (Owner-Entscheid 19.12.2026, "bestes Produkt fuer die Nutzer, unabhaengig vom
      Aufwand"): `Anchor.path: str` wurde ERSETZT durch `Anchor.element: int`, die Nummer des
      Elements in `element_table(root)`. Niemand muss je wieder eine Zeichenkette gegen einen Baum
      aufloesen; der lesbare Pfad bleibt als Etikett ueber `office.path_of()` aus dem offenen Baum
      ableitbar. Vier Ganzzahlen je Zeichen bleiben vier, der Index waechst um kein Byte (gemessen,
      Spalten byteweise gleich, nur der Kopf wird kleiner). Belegt durch den zweiten Teil von
      `test_two_prefixes_on_one_uri_make_a_getpath_path_point_elsewhere` (vorher rot), das
      Quellgate `test_no_product_code_resolves_an_anchor_path` und die Gegenprobe
      `tests/probes/anchor_parity.py` (58 Dateien, 123 Einheiten, 20959 Anker, 0 Abweichungen).
      Die ganze Messung steht in
      `.planning/quick/261219-4j6-praefix-alias-auf-einer-uri-laesst-anker/FINDINGS.md`.
      OFFEN GEBLIEBEN daraus: der mitgefuehrte `path` und `_Walker._steps` haben mit dem Ersatz
      ihren letzten Verbraucher verloren (nur noch die Rueckfallstelle fuer eine unbekannte
      Knotenart erzeugt ueberhaupt einen String, und auch den liest niemand). Beide stehen
      absichtlich noch da, weil ihr Entfernen eine eigene Aenderung mit eigener Messung ist
      (Laufzeit des Walks, Rueckfallstelle); vorgemerkt fuer die naechste Arbeit an `office.py`.
    - Die echten DOCX und ODT des Korpus liefen NICHT mit: `ci/fetch_corpus.py` und
      `ci/convert_corpus.py` legen nichts im Repo ab, und lokal liegt kein Korpusordner. Die Sonde
      nimmt ihn ueber `--corpus <dir>` entgegen und nennt das Fehlen als Luecke.
    - Die neun Zoo-DOCX tragen keinen einzigen Tail-Anker (Word schreibt keinen Leerraum zwischen
      Marken). Die Laufeigenschaft der Tail-Anker ruht deshalb auf den 46 Fixtures (95 Tail-Anker)
      und den drei Haertefaellen (2721, 1140 und 1292 Tail-Anker).
    - Der eine Parser (`huge_tree=False`) weist mehr als 256 geschachtelte Elemente als `damaged` ab
      (gemessen mit Positivkontrolle). Die "rund 500 Ebenen" des Plans sind durch `parse_part` gar
      nicht erreichbar; der Haertefall laeuft mit 250 Ebenen, und T-q8v-05 (Rekursionsgrenze) ist
      damit nicht nur angenommen, sondern vom Parser gedeckelt.
    - Der `*`-Schritt bekommt den Index NICHT immer, wie der Plankopf behauptete: er entfaellt, wenn
      das Element das einzige Element-Kind seines Elternknotens ist (die Wurzel `/*` ist nur der
      bekannteste Fall davon). Gemessen und als Literal festgehalten; `_steps` setzt die gemessene
      Regel um.
