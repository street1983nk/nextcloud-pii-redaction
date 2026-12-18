---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: executing
stopped_at: PHASE 4 WELLE 3 LAEUFT: 04-08 fertig, 04-10 (Docker exklusiv) und 04-11 (Word) laufen; Phase 3 am 18.12.2026 abgeschlossen
last_updated: "2026-12-18T12:30:00.000Z"
last_activity: "2026-12-17: 03-18 abgeschlossen (gemeinsame UI-Abnahme, zwei Darstellungsfehler sofort behoben und mit Tests verankert, alle fuenf Workflows gruen auf 13a3e11); davor 03-17 abgeschlossen, zwei gruene Laeufe auf beiden Architekturen (50062550025 miss, 50089651614 hit); AR-03-08 und AR-03-14 ohne offenen Punkt, Wandlung 17,1 statt 38,9 min (miss) und unter 1 s (hit)"
progress:
  total_phases: 15
  completed_phases: 3
  total_plans: 103
  completed_plans: 88
  percent: 20
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-11-07)

**Core value:** Eine Datei aus Nextcloud wird mit einem Klick lokal auf personenbezogene Daten geprüft; nach menschlicher Prüfung entsteht neben dem Original eine geschwärzte oder pseudonymisierte Kopie, in der nachweislich nichts Geschwärztes mehr steckt. Kein Inhalt verlässt den Server.
**Current focus:** Phase 4: Testsatz, Leck-Zoo und Eval-Harness

## Current Position

Phase: 4 of 15 (Testsatz, Leck-Zoo und Eval-Harness), Phase 3 abgeschlossen
Plan: 8 of 23 in current phase (04-01 bis 04-08; aus Welle 3 laufen 04-10 und 04-11)
Status: PHASE 4, WELLE 3 LAEUFT. 04-08 KOMPLETT (Schichtung in ci/corpus/sampling.json und Bericht in ci/eval/report.py; das Modul rechnet nichts selbst, ein AST-Waechter belegt dass kein Divisionsoperator darin steht; leere Eingabe ergibt ueberall gap und nirgends belastbar). VIER ZAHLENBEFUNDE, KEINER GLATTGEZOGEN: (1) die Korrektur 168/56/56 traegt, alle Summen gehen ohne Rest auf. (2) Eine EN- oder FR-Zelle liegt EXAKT auf der Schwelle, 2 Dokumente mal 15 Spannen sind genau 30; faellt ein Dokument unter 15 Spannen, kippt die Zelle auf zu_wenig, also muss Plan 04-09 15 Spannen je Dokument halten. (3) Der volle Vierfach-Kreuz der Schichtung ist nicht besetzbar (224 Zellen je Sprache gegen 168 DE-Dokumente), derselbe Fehlertyp wie die fruehere 24-auf-28-Aufteilung eine Ebene tiefer; aufgeloest, indem Namensherkunft als Eigenschaft der Gold-Spanne eine Mindestbesetzung traegt statt einer Dokumentzahl. (4) **FUER PLAN 04-09 WICHTIG: die oeffentliche Quelltabelle traegt nicht jeden Dokumenttyp in jeder Sprache** (DE 6 von 7, es fehlt ratsvorlage; EN 3 von 7; FR 2 von 7), die Schichtung verlangt aber alle sieben in allen drei Sprachen. Fuer diese Zellen ruht die Zusage "Echtstruktur" auf selbstverfasster Struktur und ist schwaecher; steht als structure_source_coverage in sampling.json. Dazu ein Begriffsstolperstein: format heisst in sources.json etwas anderes als in sampling.json. EIGENER FEHLER DES LAUFS, behoben und mit Mutationsprobe belegt: eine Rate ohne Teiler meldete belastbar (40 Gold-Spannen, null Funde, value none), jetzt gilt n gleich 0 ebenfalls als duenn. Davor WELLEN 1 UND 2 KOMPLETT, Vollsuite 3528 passed 274 skipped 0 failed. WELLE 2: 04-03 KOMPLETT (Kennzahlen und unscharfer Abgleich in ci/eval/; wichtigster Befund: leak_rate und doc_leak_share verlangen die Positivkontrolle jetzt EBENFALLS als Pflichtargument, weil ein kaputter Textauszug sonst nichts findet, alles als verschwunden gilt und die Hauptkennzahl 0 Leck meldet, obwohl nichts geschwaerzt wurde; Geschwindigkeit gemessen statt vermutet, 1,38 s auf 0,27 s durch Zwischenspeicher der Normalisierung, hochgerechnet auf 400 Dokumente der Unterschied zwischen tragfaehig und unbenutzbar; zwei Planwidersprueche nachgerechnet statt uebernommen; 62 Tests). 04-06 KOMPLETT (Tresor des Holdouts mit AESGCM; die Reihenfolge ist selbst ein Vertrag: Grund, dann vorab festgeschriebener sha256, dann Schluessel, dann Zusatzdatum, dann genau eine Registerzeile, belegt mit einer Oeffnung bei der Schluessel UND Hash falsch sind und die trotzdem am Hash scheitert; veraenderte Datei scheitert nachweislich auch mit nachgezogenem sha256; Ausgabe-Tor laesst nur Zahlen und Kategorienamen durch und nennt nie den Wert; Schluesselort NICHT vorbelegt, O-04-01 bleibt Plan 04-19 vorbehalten; 37 Tests). 04-07 KOMPLETT (sieben Nachweiskanaele datengetrieben gegen die Klassentabelle, je Kanal ein Treffernachweis UND eine Gegenkontrolle; gemessen statt vermutet: ActualText liest keiner der beiden Extraktoren, die einseitige Abweichung kommt aus zwei Tj mit Td-Sprung, ein Kerning-Sprung von -200 zerlegt den Marker fuer beide und nur der unscharfe Abgleich findet ihn; vierte Flagge fuzzy, weil ein nur unscharf gefundener Treffer ein schwaecherer Befund ist; AST-Tor in fuenf Importgestalten mit Selbsttest; die beiden OCR-Faelle sind hier NICHT gemessen, der CLI-Lauf auf beiden Architekturen steht in 04-18 aus). Dazu die Lizenzkorrektur aus 04-05 nach Owner-Entscheid: derivative_may_be_published steht jetzt bei 20 von 29 Quellen auf wahr, das Nein genau bei den neun unter CC BY-ND. Ausserdem gehaertet: die Tore gegen Gedankenstriche und Geheimnisse starben an liegengebliebenen Binaerdateien, statt zu urteilen (dritter Fall desselben Musters an einem Tag), sie ueberspringen Nicht-Text jetzt und schlagen fehl, wenn alles uebersprungen wurde. WELLE 1: Owner-Entscheid 18.12. ("Phase 4 ausfuehren"), vier Plaene parallel gefahren, drei fertig. 04-02 KOMPLETT (Vertrag des Leck-Zoos: ci/zoo/classes.json mit 29 Eintraegen fuer 22 Leckklassen, 44 Kanarienmarker gleicher Laenge und alle verschieden, check_manifest.py mit strengem Modus der jeden offenen Eintrag namentlich nennt und nie einen Marker preisgibt, Binaerregeln in .gitattributes, 33 Tests je mit Positivkontrolle; Abweichung mit Begruendung: die drei Gegenstuecke tragen selbst einen Kanarienwert, weil eine Datei ganz ohne Marker eine schwache Gegenkontrolle waere). 04-04 KOMPLETT (845 Namenszeilen statt der geforderten 480 in acht Sprachraumgruppen, kein Wert doppelt; die begutachtete Studie nennt selbst keine Lizenz, deshalb wurde der Hinterlegungsort abgefragt und CC-BY-4.0 woertlich belegt; Wikidata nur aus Abdeckungsgruenden, weil die Studie vier der acht Gruppen nicht fuehrt; zwei verschieden starke Herkunftsangaben je Zeile ausgewiesen, als A-04-04-01 vorgemerkt; 31 Tests). 04-05 KOMPLETT (29 oeffentliche Dokumente aus vier Quellen, alle sieben Dokumenttypen und alle drei Sprachen besetzt, Groesse und sha256 selbst gestreamt; Livelauf 29 von 29 Pruefsummen ok, verfaelschtes Byte erkannt und repariert, Ziel im Repository verweigert; FUENF Quellen wegen der Lizenz abgelehnt, darunter das neue Rechtsinformationsportal des Bundes ohne auffindbare Lizenzseite, womit die offene Frage 7 der Recherche mit NEIN beantwortet ist; Personenbezug je Datei gemessen statt geschaetzt, acht Quellen duerfen nie an die Fremdmodelle; 73 Tests). 04-01 KOMPLETT (755a733 und 0b04a18: die vier Messpakete in der dev-Gruppe, uv lock meldete 112 Pakete und fuegte genau sechs hinzu, der Lock-Diff ist 137 Zeilen eingefuegt und null entfernt, also hat sich kein bestehendes Paket bewegt; aufgeloeste cryptography-Version 50.0.2; Importprobe im echten venv belegt die vier als benutzt, nicht nur installiert, inklusive AESGCM-Rundlauf; pip-audit sauber auf dem Laufzeitsatz UND auf dem vollen Satz inklusive dev-Gruppe; die beiden lockabhaengigen Tests nach dem Lock gruen. Davor Aufgabe 3 in fe2abfc: qpdf und default-jre-headless NUR in der Teststufe, Versionen in /app/tool-versions.txt, Befund dabei: die alte Java-Regel suchte default-jre im ganzen Dockerfile und haette wegen der Teilzeichenkette default-jre-headless die Teststufe fuer das Auslieferimage gehalten, jetzt eingegrenzt mit Positivkontrolle). OWNER-ENTSCHEIDE 18.12. zu 04-01: vier Messpakete freigegeben, aber NICHT in den zuerst genannten Versionen, weil diese juenger als die Lock-Grenze exclude-newer 2026-11-27 und damit nie aufloesbar waren (gemessen in einem Wegwerfprojekt, bevor etwas gelockt wurde); gewaehlt wurde Weg C mit pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6 und cryptography 50.0.2, Grenze bleibt, kein Laufzeitpaket des Auslieferimages bewegt sich; Versiegelung des Holdouts mit cryptography AESGCM statt age. Vollsuite 3373 passed, 217 skipped (Ausgangslage heute frueh 3224). ZWEITER OFFENER PUNKT aus 04-01: pip-audit prueft in CI die dev-Gruppe NICHT (security.yml exportiert mit --no-dev), die vier neuen Pakete laufen dort also durch kein Advisory-Tor; nur der lokale Lauf hat sie geprueft, sauber. Entweder ein zweiter Audit-Schritt mit dev-Gruppe oder der bewusste Entscheid, Testwerkzeug nicht zu auditieren. OFFENE OWNER-FRAGE aus 04-05: das Feld derivative_may_be_published steht nach der Planregel nur bei 2 von 29 Quellen auf wahr, obwohl Paragraf 5 Absatz 1 UrhG, OGL v3.0 und Licence Ouverte 2.0 das Bearbeiten erlauben; Empfehlung ist korrigieren, weil das Feld eine Rechtsaussage ist. Davor: PHASE 3 ABGESCHLOSSEN am 18.12.2026. Phasenpruefung 03-VERIFICATION.md: 4 von 4 Erfolgskriterien, 0 Blocker (Kriterium 1 fuer DOCX und ODT nur per Owner-Override AR-03-06, die Stelle einer XML-Spanne im Vorschau-PDF kommt in Phase 7). Sicherheitspruefung 03-SECURITY.md: 48 Bedrohungen geprueft, 46 bestaetigt, die zwei offenen am 18.12. geschlossen (T-03-46 Push-Freigaben woertlich nachgetragen, ba8a3d8; T-03-45 beide Owner-Entscheide erteilt UND umgesetzt statt angenommen). Neu umgesetzt: O-03-02 die Grenze fuer winzigen Text schliesst genau 1 pt ein, weil Word genau diese Groesse zulaesst (RED 0e211b2, GREEN 2893c92, Gegenprobe 1,01 pt); O-03-01 ein Zeichen traegt jedes zutreffende Sichtbarkeitsbit, die Ursache lag tiefer als vermutet (MuPDF malt Render-Modus 3 ueber fz_ignore_text und fragt die Ebene dabei nicht, deshalb fehlte HIDDEN_LAYER ganz; jetzt ueber get_texttrace, RED e2bee3d, GREEN 71ea405, vier Faelle mit zwei Gegenproben). Grenze dieser Umsetzung als AR-03-15 (Zuordnung ueber den Gruppennamen, nur auf der Originalseite). Geklaert und abgehakt: die Bilder der Flaechen Einstellungen und Dateien sind NICHT abgeschnitten (am Artefakt 50150208009 nachgesehen). Vollsuite 3224 passed, 217 skipped. Offen als Warnungen der Phasenpruefung, kein Blocker: CLOSED_REASONS ohne failed/index_failed, kein Tor fuer die Argumentpruefung der profile_works-Liste, keine Warteschleife gegen den MKCOL-409 in ci/seed.sh, 03-MEASUREMENTS.json nicht auf der Zweigspitze, 03-05-SUMMARY.md ohne Abschnitt Threat Flags. Davor 03-18 FERTIG (gemeinsame UI-Abnahme 03-18 FERTIG (gemeinsame UI-Abnahme am 17.12.2026 am lokalen echten Aufbau, bestaetigt durch die gruenen Laeufe 50150208009 Deploy through HaRP und 50150208156 Sandbox and network proof auf 13a3e11, dazu Python gates, PHP gates und Security scans gruen; geprueft: alle acht neuen Zustaende in 375/768/1280 px, hell, dunkel und Hochkontrast, DE/EN/FR, Wortlaut gegen 03-TEXTS.md; ausdruecklich abgenommen: DOCX/ODT-Hinweise ohne Seitenlage haben keinen Sprungknopf). Zwei Maengel aus der Abnahme auf Owner-Freigabe sofort behoben: M-03-18-01 der Sprung holte die Markierung nicht ins Sichtfenster (e38a817), M-03-18-02 Hinweis ohne Breite war ein Strich von wenigen Pixeln und die Lesespalte nutzte ihre Breite nicht (021ba8c); beide mit Tests verankert (13a3e11: Sprungtest ueber drei Hinweise je zweimal, Breitentest ueber zwoelf Zustaende). Nicht herstellbar und offen vermerkt: fehlgeschlagen-index_failed, durch das Raster aus 03-16 abgedeckt, kein Blocker. Neu: ci/deploy-php.sh erhoeht die App-Version bei jedem lokalen Deploy, weil die Skript-URL sich beim Neubau nicht aendert. Naechster Schritt: Phasenpruefung und secure-phase fuer Phase 3. Davor 03-17 FERTIG (Lauf 50062550025 auf SHA 31025a4: alle vier Workflows success, Sandbox gruen auf amd64 mit 146 passed und auf arm64 mit 145 passed plus 1 begruendet uebersprungenem; arm64-Auftrag 110,1 min statt 120,8 min Abbruch). Naechster Plan: 03-18 (gemeinsame UI-Abnahme). Die Dokumentation ist nach der zweiten Owner-Freigabe (Auswahl "Ja, pushen") als 3d13f89 gepusht; der dadurch ausgeloeste Lauf 50089651614 fiel auf denselben Fingerabdruck und meldete CORPUS-CONVERT-CACHE result=hit save=false auf BEIDEN Beinen (Wandlungsschritt 1 s amd64, unter 1 s arm64; arm64-Auftrag 91,1 min; alle vier Workflows success, 146 bzw. 145 passed). Damit ist auch AR-03-14 ohne offenen Messwert. Nur der Nachtrag dieses Treffer-Belegs liegt noch lokal. Inhalt von 03-17 (Owner-Entscheide a1 bis f am 17.12. erteilt und umgesetzt, Commits auf origin/phase-03 bis 31025a4): Profil index 1024 MiB und 510 s, index_ocr 1536 MiB, NEED 640 und 832 MiB, MAX_INDEX_BYTES 256 MiB gemessen, test_jail_profiles mit Rundungs- und Kommentarpruefung, 03-MEASUREMENTS.json mit 18 l_03-Schluesseln je Architektur, 03-ACCEPTED-RISKS.md mit AR-03-01 bis AR-03-13. Lauf 49964376278: Python gates, Security scans, Deploy through HaRP (inkl. mariadb) und Sandbox amd64 gruen (146 passed), Sandbox arm64 nach 2:00:48 an timeout-minutes 120 abgebrochen; dort ausserdem ein roter Test (Gegenprobe des Indexdeckels beisst auf arm64 nicht, AR-03-08 OFFEN). Dritte Runde am 17.12. (Commits 025ed73, 11fc005, b84b626, 82ce7f5, 31025a4, gepusht nach Owner-Freigabe "Ja"): (1) Ursache von AR-03-08 aus den Messwerten belegt, kein Produktbefund (RLIMIT_AS wirkt auf arm64: as_limit 268435456 im Kind, freier Lauf 559316 kB gegen 261788 kB unter dem Deckel; die Gegenprobe stand 356 kB unter der Kante, VmHWM 220052/220344 kB auf beiden Architekturen), Prüfmuster behoben: absteigende Gegenprobe CAPPED_RUNGS 256/192/128/96 MiB mit Abbruch beim ersten Treffer, capped_problems prüft as_limit, VmPeak unter dem Deckel und dass nichts liegen bleibt, sechs lokale Gegenproben; dieselbe Leiter jetzt auch im OCR-Kind. (2) Zeit: Wandlung des echten Korpus kommt in den Runner-Zwischenspeicher (Schlüssel aus Quell-sha256 UND Paketliste des Testabbilds plus Dockerfile, uv.lock, convert_corpus.py; Treffer nur nach --check über Manifest, Größe und sha256; Volllauf ohne Speicher sonntags per schedule und per fresh_convert; Protokollzeilen CORPUS-CONVERT-KEY und CORPUS-CONVERT-CACHE) und läuft drei gleichzeitig (PII_CONVERT_WORKERS=3, größte Quelle zuerst), timeout-minutes 120 auf 150. Lokal grün: pytest 3217 passed 217 skipped (Exit 0), ruff, ruff format, pyright 0, vulture. Gemessen im Lauf 50062550025: Wandlung arm64 17,1 min statt 38,9 min und amd64 7,75 min statt 21,0 min (Summe der sechs Einzeldauern arm64 45,3 min, also echte Nebenlaeufigkeit), Testschritt arm64 erstmals fertig (87,0 min), beide Beine result=miss save=true. AR-03-08 GESCHLOSSEN, und der Lauf hat die Ursache nebenbei bestaetigt: die Architekturen tauschten die Rollen, auf amd64 lief die Sprosse 256 MiB diesmal durch (vmpeak 261112) und erst 192 MiB biss, auf arm64 biss 256 MiB (vmpeak 261212); mit der alten Fassung waere dieser Lauf auf amd64 rot gewesen. PII ist am 17.12. zugunsten des Connector-Releases geparkt. Vorher: 03-15 komplett: ci/hints.sh (drei Aufträge von alice bis review, Hinweiszeilen gegen HintType.php, Sperre 409 hintsPending/404 bob/200/202, Volumensuche UTF-8 und UTF-32LE mit Positivkontrolle in review und ohne Treffer nach purge, Marker hints-ok), canary.sh mit work/<job>/index als Ausnahme gehaltener Aufträge und Volumenprüfung nach dem letzten purge (EXPECTED_COPIES 15), deploy-harp-Schritt nach Playwright. Blockschrift neu als Strichschrift mit Wort MERKZEICHEN: 03-14-Tor l_03_ocr_bitmap grün mit 0 Abweichungen (vorher 13), Erwartung auf 0 geschärft. Lokal im echten Aufbau (NC 34.0.3, HaRP, Backend-Abbild, amd64): flow.sh x6, hints.sh, canary.sh je Exit 0, Gegenprobe mit Python/store.load. pytest 3181 passed, 217 skipped. Nächster Schritt: 03-17 (Push nur nach Owner-Freigabe). 03-16 komplett: Raster der Prüfseite um hinweise-liste, -sprung, -kenntnisnahme, -gesperrt-409, -alle-woerter, lauf-indexing, lauf-reading_images und fehlgeschlagen-index_failed erweitert (jeder Satz und jedes der 26 Wörter gegen den Katalog), Vertragstor mit HINT_TYPES gleich HintType, Etiketten gegen hintWords.ts und Kataloge, Selbsttests. Lokal gegen echtes Nextcloud 33.0.8 ohne Backend: 12/12 und 24/24 Playwright grün, 96 neue Bilder gezählt. Zwei Produktfehler behoben (e34ec94): die Prüfseite scrollte ab NC 33 nicht (#content fixed mit overflow clip), die Sprungmarkierung war mit --color-error fast unsichtbar (1,01:1); Bildhelfer vergrößert jetzt das Sichtfenster. pytest 3151 passed, 217 skipped. Nächster Schritt: 03-15. 03-14 komplett: Containertests tests/test_container_index.py (11, Marker container, Schlüssel l_03_*) und lokale Hilfstests; sandbox.yml baut die Index-Fixtures im Testabbild und hängt sie als /index-fixtures ein. Lokal im Testabbild gemessen (amd64, nicht CI): OCR über PDF-Bild, Inline-Bild und DOCX/ODT-Vorschau 0 Abweichungen mit Gegenprobe; Ligaturen (Carlito) und weiche Trennstriche an echter LibreOffice-Ausgabe grün; Blockschrift-Tor ROT (13 Abweichungen, Tor laut Plan). Leiter index 768/1024 MiB ok (VmPeak 460 MB, Vorschlag 768 MiB), index_ocr 1280/1536/1792 ok (VmPeak 893 MB, Vorschlag 1536 MiB), Positivkontrollen 256 MiB scheitern, MAX_INDEX_BYTES-Vorschlag 256 MiB, OCR-Start 907 ms. Befunde vor Push 03-17: DOCX mit Tabelle ohne Tabellenstil -> index_failed (sh-1/sh-2, AttributeError office.py:252, seit 03-07; macht test_container_corpus Kontrolle rot), 1800107.pdf -> index_failed (FzErrorFormat pdf_meta.py:123). Details deferred-items.md. pytest 3147 passed, 217 skipped. Nächster Schritt: 03-15. 03-13 komplett: Runner hängt Index-Kind (Stufe indexing, DOCX/ODT lesen Original und Vorschau) und je OCR-Kandidatenseite ein OCR-Kind (reading_images n von m) in jede Analyse; _read_hints/_read_ocr mit Deckel 256/64 KiB, ohne Link und FIFO, geschlossene Schlüssel, Hint-Neubau; _merge_hints höchstens 200; review-ack trägt immer hints (400-Lücke seit 03-08 zu); Index-Kind-Fehler jeder Art index_failed, OCR-Fehler image_text_unread, Exit 71 protection_broken; _remove_index in _fail löscht Index, Antworten, Seitenbilder, meta.json; Grenztor test_server_boundary.py (AST plus Laufzeitprobe, Positivkontrollen). Befund für Owner: index.store über sandbox/profiles.py (MAX_INDEX_BYTES) im Serverprozess geladen, erlaubt mit Begründung, Angebot Konstante nach index/model.py. pytest 3094 passed, 206 skipped. Nächster Schritt: 03-14. 03-12 komplett: OCR-Kind workers/index_ocr.py (ein Kind je Seite, get_textpage_ocr mit full=False, deu+eng+fra und festem tessdata, nie Shell), GlyphLessFont-Zeichen als Einheit ocr mit Wortnummern über store.append_unit, Antwort ocr-<n>.json nur mit verdict, hints, words; ocr_low_resolution bei gesenkter dpi, jeder Fehlschlag image_text_unread mit Exit 0; OCR_HINT = True (F2); Profil index_ocr (120 s, 2 GiB, 64 MiB, deny_connect, TESSDATA in read_paths) und NEED 768 MiB als Startwerte markiert, Profil ocr unverändert. Echter OCR-Weg nur im Container (03-14), lokal kein Tesseract. Nächster Schritt: 03-13. 03-11 komplett: Index-Kind workers/index.py (PDF aus der Quelle, DOCX/ODT aus dem Original plus Vorschau-Einheiten und candidates.json), Antwort hints.json nur mit verdict, hints, ocrPages, chars, units; Profil index (300 s, 2 GiB, file_size MAX_INDEX_BYTES, deny_connect) und NEED index 768 MiB als Startwerte markiert, Leiter 03-14, Festsetzung 03-17; IndexWriter.part_code neu. 03-10 komplett: Prüfseite mit Sammelbereich "Nicht sichtbare Inhalte" (Art, Lage, Anzahl, Sprung mit Markierung nur bei Seite plus Fläche), Haken über POST /review/{jobId}/hints/seen, Sperre 409 hintsPending in placeholder() über hintsAcknowledged, Seitenbild n für 1 <= n <= pagesTotal, Stufen indexing (ohne Zähler) und reading_images, Karte index_failed, 45 Sätze plus Plural wortgleich in 8 Katalogen; phpunit erst in php.yml (03-17). Owner-Befund: 03-TEXTS.md Gruppe 5 schreibt den Bestandssatz "The review page shows why." auf DE falsch ab (Katalog: "Den Grund nennt die Prüfseite."), Katalog unverändert. Nächster Schritt: 03-11. 03-09 komplett: index/pdf.py (pdf_units, aggregate) und index/pdf_meta.py (pdf_hints); pdf_offpage_cropbox gelöst über Speicherkopie mit CropBox = MediaBox; Ebenen-Zweitlauf, ActualText-Doppellauf, Sichtbarkeit je Zeichen, OCR-Kandidaten, Pixel-Rundweg 0/90/180/270 und CropBox grün. Nächster Schritt: 03-10. 03-08 komplett: HintType.php im Gleichstand mit index/model.py, Stage indexing/reading_images und Reason index_failed beidseitig, Tabelle pii_job_hints (Migration Version000300), JobHintMapper (insertForJob ersetzt), ackReview prüft die Pflicht-Hinweisliste (400 ohne Zustandswechsel), JobService::recordHints und hintsAcknowledged. phpunit, php -l und Migration erst in php.yml (03-17). Bis 03-13 antwortet die PHP-App auf review-acks ohne hints mit 400: kein Push dazwischen. DOC-03 bleibt offen bis zum Phasenabschluss. 03-07 komplett: office_display.resolve_visibility (Stilkette DOCX bis docDefaults mit Zyklusschutz, ODT-Stile, Kopf/Fuß je Sektion bzw. Master-Page, weiß/winzig) und candidates.candidates/write_candidates (Material für Phase 7, nur Zahlen). Owner-Frage aus 03-07: Word-Minimum 1 pt löst mit F1 (unter 1 pt) keinen tiny_text aus. Nächster Schritt: 03-09.
Last activity: 2026-12-18: Phase 4 Welle 3, 04-08 fertig (vier Zahlenbefunde), 04-10 und 04-11 laufen; Vollsuite 3580 passed 0 failed

Progress: [█████████░] 96%

## Performance Metrics

**Velocity:**

- Total plans completed: 0
- Average duration: -
- Total execution time: 0.0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| - | - | - | - |

**Recent Trend:**

- Last 5 plans: -
- Trend: -

*Updated after each plan completion*
| Phase 01 P02 | 35 min | 2 tasks | 16 files |
| Phase 01 P03 | 45 min | 3 tasks | 15 files |
| Phase 01 P04 | 35 min | 3 tasks | 10 files |
| Phase 01 P05 | 40 min | 3 tasks | 18 files |
| Phase 01 P06 | 10 min | 3 tasks | 17 files |
| Phase 01 P07 | 25 min | 3 tasks | 3 files |
| Phase 01 P08 | 30 min | 2 tasks | 7 files |
| Phase 01 P09 | 55 min | 3 tasks | 15 files |
| Phase 01 P10 | 45 min | 2 tasks | 12 files |
| Phase 01 P11 | 25 min | 2 tasks | 10 files |
| Phase 01 P12 | 30 min | 2 tasks | 5 files |
| Phase 01 P13 | 30 min | 1 tasks | 8 files |
| Phase 01 P14 | 40 min | 3 tasks | 13 files |
| Phase 01 P15 | 45 min | 3 tasks | 14 files |
| Phase 02 P02 | 60 min | 2 tasks | 5 files |
| Phase 02 P08 | 50 min | 2 tasks | 10 files |
| Phase 02 P09 | 40 min | 2 tasks | 4 files |
| Phase 02 P10 | 25 min | 2 tasks | 2 files |
| Phase 02 P11 | 35 min | 2 tasks | 7 files |
| Phase 02 P12 | 35 min | 2 tasks | 4 files |
| Phase 02 P13 | 45 min | 2 tasks | 4 files |
| Phase 02 P14 | 30 min | 2 tasks | 9 files |
| Phase 02 P15 | 30 min | 2 tasks | 5 files |
| Phase 02 P16 | 1 Tag | 2 tasks | 12 files |
| Phase 02 P17 | 60 min | 2 tasks | 9 files |
| Phase 02 P19 | ca. 60 min | 2 tasks | 6 files |
| Phase 02 P20 | ca. 15 min | 3 tasks | 17 files |
| Phase 02 P21 | 15 min | 2 tasks | 8 files |
| Phase 02 P22 | 75 min | 2 tasks | 8 files |
| Phase 02 P23 | 15 min | 2 tasks | 6 files |
| Phase 03 P01 | ca. 30 min | 2 tasks | 3 files |
| Phase 03 P02 | ca. 35 min | 1 tasks | 5 files |
| Phase 03 P03 | 30 min | 2 tasks | 1 files |
| Phase 03 P04 | 15 min | 2 tasks | 7 files |
| Phase 03 P05 | ca. 45 min | 1 tasks | 4 files |
| Phase 03 P06 | ca. 60 min | 2 tasks | 2 files |
| Phase 03 P10 | ca. 50 min | 3 tasks | 21 files |
| Phase 03 P08 | ca. 75 min | 3 tasks | 18 files |
| Phase 03 P07 | ca. 55 min | 2 tasks | 5 files |
| Phase 03 P14 | ca. 170 min | 2 tasks | 5 files |
| Phase 03 P16 | ca. 55 min | 2 tasks | 4 files |
| Phase 03 P17 | ca. 600 min | 3 tasks | 19 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Roadmap]: Projektmodus standard, Schichten mit Sicherheit zuerst; Sandbox vor Formaten, Positionsindex vor Markieren, Leck-Zoo und unabhängiger Prüfer vor echter Schwärzung
- [Roadmap]: "Workflow, Ablage, Rechtsgrundlagen, Protokoll" aus der Recherche in Phase 10 (Freigabe und Ablage) und Phase 11 (Rechtsgrundlagen und Protokoll) geteilt
- [Roadmap]: Phase 4 (Testsatz, Leck-Zoo) läuft begleitend ab Phase 1, fertig vor Abschluss von Phase 6
- [01-01]: Owner-Paketfreigabe 07.11.: alles wie gelistet, aber vue 3.5.44 und @playwright/test 1.64.1 (Cool-down); pymupdf 2.1 samt Pflichtabhängigkeiten und @nextcloud/dialogs 8.0.0 freigegeben
- [01-01]: Backend ohne Browser-Routen (leeres routes-Element), deploy-harp prüft unsignierten Zugriff auf /status negativ
- [01-01]: Env-Präfix bleibt PII_REDACTION_ (config.ENV_PREFIX); httpx nur einmal als Laufzeit-Pin
- [01-02]: Ein Auftrag zur Zeit über Sperrzeile pii_slot (bedingte UPDATE, Token-Rücklesen); QueueMapperTest gegen echte CI-DB, php.yml aktiviert die App vorher
- [01-03]: Kataloge php/l10n stehen (94 Einträge); PHP-Gates 1 bis 20 und Log-AST-Gate gelten ab jetzt für alle Pläne
- [01-04]: Download-Sperre fail closed in FileAccess; backendState prüft unter dem ersten aktiven Admin, ohne Admin kein Start
- [01-05]: Kindprozesse mit SAFE_ENV, eigener Gruppe und killpg; LibreOffice ungepinnt über trixie-security im Image
- [01-06]: nc.py ist einziger HTTP-Ort (auch Handshake über httpx); Antworten feldweise geprüft, ohne X-Pii-Etag kein Erfolg
- [01-06]: RAM-Bedarf render 512 MiB, soffice 1 GiB, Reserve 256 MiB vorläufig bis zur Messung
- [01-07]: Ganzzahlspalten NOT NULL, die mit dem Entity-Default 0 geschrieben werden, brauchen einen DB-Default (Entity-Setter überspringt gleiche Werte); phase-01 CI grün auf a1ace24
- [01-08]: Alle Zustandswechsel über JobService (Ereignis, Lease-Freigabe, Benachrichtigung ohne Parameter, purge nach Endzustand); erster Leser holt job_failed für repeatedly_stuck nach
- [01-09]: Frontend nur mit Owner-freigegebenen npm-Pins (keine direkte typescript-Abhängigkeit), npm immer mit --ignore-scripts; Admin-Banner serverseitig, admin.ts schaltet nur hidden
- [01-10]: Runner unterscheidet abgelehnten Bericht (Auftrag endet) von fehlender Antwort (ack bis dreimal); Gateway ohne Antwort ergibt kein ack, der Lease regelt die Wiederholung
- [01-11]: Admin-Sektion serverseitig mit sieben Bannern; Apps-Link nach AVS-Form (Orchestrator-Entscheid 3) in Template und admin/state gleich
- [Phase 01-12]: ack nur über Claim-Token; ack review mit Etag-Abweichung wird stale und antwortet 409 {reason}; Gateway 503 bei nicht zu öffnender Datei ohne Zustandswechsel
- [Phase 01-13]: Status-Route meldet recheck, Prüfseite wechselt bei nachträglicher Download-Sperre in die Sperrkarte; cancelled(original_deleted) zeigt 200 ohne Namen trotz Recheck Missing
- [Phase 01-14]: Gate-Regel 17 erlaubt die INotifier-Deklaration getName(), Aufrufe bleiben verboten; Ablage: NotPermittedException ergibt target_not_writable, sonstige Ausnahme check_error über PublishJob
- [Phase 01-15]: ci/lib.sh ist der gemeinsame Skriptvertrag; deploy-harp auf sieben Beinen (MariaDB nur stable35/amd64); php-Build mit --configLoader runner gegen die tsconfig-Warnung
- [Phase 02-01]: Phase-2-Texte am 16.11. wie entworfen freigegeben; de_DE unpersönlich, e2e-Rat nur an der Karte, Ziffern 300
- [Phase 02-04]: Raten wie Findling streng über 100/1000; CFB-Verzeichnis über die FAT-Kette (4 MiB); verborgene Daten vor dem ersten Mitglied und Overlap = unsafe_content
- [Phase 02-05]: ack confirm antwortet bis 02-15 mit 400, expliziter purged-Arm statt default
- [Phase 02-06]: tests/ wieder im Build-Kontext nur für die Teststufe; runtime kopiert nie tests, Push nur target runtime
- [Phase 02-07]: zip_lying_size und XML/PDF-Strukturfälle bestehen Stufe A/B; 02-09 muss sie ablehnen (Querprobe)
- [Phase 02-02]: transformers 5.22.1, hub 2.4.0, tokenizers 0.23.3 statt 4.57.6 (Owner-Freigabe 1); Lock mit exclude-newer 2026-11-03 für alle Pakete inkl. torch aus dem CPU-Index (Owner-Freigabe 2, Option B); pip-audit mit +cpu-Strip
- [Phase 02-16]: detect-Kind ohne OMP_THREAD_LIMIT, OMP_NUM_THREADS aus hardware.worker_threads (Deckel 2); ocr behält die Grenze
- [Phase 02-17]: LibreOffice-Härtung wird in die registrymodifications.xcu der Vorlagenkopie eingefügt, nicht kopiert; conflict/malformed fail-closed
- [Phase 02-18]: Status-Route und Startzustand der Prüfseite tragen macrosRemoved/signatureConfirmed (nur bool); confirm gilt als offen, wird aber nicht gepollt
- [Phase 02-19]: expected null im analyze-Claim endet ohne Download als unsupported_format; fehlender Schlüssel oder fremdes Wort verwirft den Claim
- [Phase 02-19]: andere Abstürze von precheck/sanitize sind damaged; Exit 71 markiert den Jail an jeder Kindstelle (auch soffice, Platzhalter)
- [Phase 02-20]: sandboxDegraded nur aus festen Wörtern (seccomp, landlock, jail), bei jedem Recheck frisch; seccomp/Landlock teilen eine Abhilfe, Schutzschicht eigenes Fehlerbanner
- [Phase 02-21]: Korpus im Container kommt vom Runner (ci/make_corpus.py, Mount /corpus:ro, PII_CORPUS), das Test-Image hat kein ci/
- [Phase 02-21]: Grenzen im Jail-Kind per getrlimit; /proc/self/limits bleibt gesperrt, kein Recht geöffnet
- [Phase 02-22]: Netzbeweis LibreOffice mit Kanarienserver und Schichtläufen a bis d; Korpus per retarget auf den Kanarienport, auch im Bridge-Container
- [Phase 02-22]: Presidio lädt bei falschem spaCy-Pfad per spacy.cli.download aus dem Netz; Erkennungs-Kind muss Modellordner vorher prüfen
- [Phase 02-23]: E2E-Korpus des deploy-harp-Laufs liegt in ci/out/corpus (refusals.sh erzeugt, Playwright liest); Signaturbestätigung im CI über echte Sitzung mit Request-Token; A6 prüft refusals.sh selbst an der Datenbank des Laufs
- [Phase 02-27]: Das Signalfenster ist ein Zahlenfenster von der eigenen pgid bis zur pid-Obergrenze, weil seccomp nur Registerwerte sieht; prlimit64 trägt eine Regel (pid ungleich 0) statt zweier Bedingungen auf demselben Argument, die libseccomp mit EINVAL abweist, und ist damit strenger als geplant
- [Phase 02-27]: fcntl-Befehle werden maskiert verglichen (Maske 0xFFFFFFFF), weil der Kernel den Befehl als unsigned int liest und ein Roh-Syscall mit gesetzten oberen Bits eine EQ-Regel umgeht; dieselbe Falle gilt für jeden Argumentvergleich des Filters (Querprüfung in 02-40)
- [Phase 02-27]: Eine Landlock-ABI unter 6 ist eine eigene Schicht landlock_scope mit eigenem Banner; geprüft wird allein die ABI (MIN_SCOPE_ABI), nie eine Kernel-Nummer, und ein fehlendes Landlock meldet nie zusätzlich die alte Fassung
- [Phase 02-40]: Die Socket-Familie wird maskiert verglichen (SCMP_CMP_MASKED_EQ, datum_a Maske 0xFFFFFFFF, datum_b Familie; Familie 3 trennt die Belegungen), sendto mit Zieladresse, sendmsg und sendmmsg antworten EACCES; vorbestehende Lücke L-02-19 gemessen vor (Lauf 49590870030) und nach dem Fix (Lauf 49612823819)
- [Phase 02-35]: Der Spitzenspeicher eines Kindes wird aus /proc/<pid>/status des laufenden Kindes abgetastet (PeakSampler, Takt 5 ms), nie aus einer Differenz des Maximums über alle beendeten Kinder: in dieser Suite enden vorher soffice-Kinder über einem Gibibyte, die Differenz wäre praktisch 0 und würde nichts entscheiden
- [Phase 02-35]: Eine Null bei socket_fds_peak gilt nur zusammen mit samples und fd_readable als Beleg, und sie heisst 'keine offenen Sockets beobachtet', nicht 'kein Netz'; die Netzverweigerung belegt weiter die Jail-Probe, die im Messwert ausdrücklich socket_connect_proxy heisst
- [Phase 02-35]: Die Grösse des Seitenbilds bestimmt die Abtastung, nicht die Erkennung: das alte 150-dpi-Bild gab 13 Abtastungen und damit weniger als die geforderten 20, deshalb A4 mit 32 Zeilen bei 300 dpi; die Zielzeit von 500 ms steht als begründete Konstante und bewusst nicht als Tor
- [Phase 02-35]: Image-Grössen werden nur innerhalb eines Laufs verglichen: als Zuwachs gilt allein die Schichtgrösse aus docker image history (mit --human=false, sonst sind es keine Zahlen), die Gesamtgrösse steht als Zustand daneben, weil LibreOffice zwischen den Läufen ungepinnt von u8 auf u12 gewandert ist
- [Phase 02-38]: Zuordnung render_timeout/render_failed bleibt bis zum Owner-Entscheid an den CPU-Sekunden; gap_l_02_17 (Lauf 49574675230) zeigt die Ecke mit LibreOffice nicht erreicht

- [Phase 03-01]: Text innerhalb der MediaBox, aber außerhalb einer versetzten CropBox fehlt in PyMuPDF-rawdict trotz clip=INFINITE_RECT() (gemessen: 0 von 33 Zeichen); Fixture pdf_offpage_cropbox, Lösung in 03-09
- [Phase 03-01]: Markierungen = Kanarienwert plus Suffix (P/D/O je Format), MARKERS in Bauer und Tests im Gleichstand per ast; Asserts tragen nur Wahrheitswerte, Markierungen nur als fingerprint (AST-Tor)
- [Phase 03-02]: Hint.page ist 1-basiert; Stream.unit_starts hält den Roh-Startindex je Einheit; DROP-Zeichen bilden immer eine eigene Gruppe, damit nie ein U+00AD den normalisierten Strom erreicht (Abweichung vom Recherche-Entwurf)
- [Phase 03]: 03-03: Texte der Phase 3 freigegeben (Owner 16.12.2026); F1 tiny_text unter 1 pt; F2 image_text_ocr ist Hinweis mit Kenntnisnahme-Pflicht; F3 Office-Hinweise ohne Seitenlage haben keinen Sprungknopf, D-03-01 damit erfüllt
- [Phase 03]: 03-15: Blockschrift als Strichschrift mit vorangestelltem Wort (OCR liest sie fehlerfrei), Tor l_03_ocr_bitmap verlangt 0 Abweichungen; Volumenprüfung nach purge erlaubt Treffer nur unter work/<id>/ gehaltener Aufträge (Status offen oder purge ausstehend)
- [Phase 03-04]: page_name liegt in workers/pagefiles.py (nur Standardbibliothek), weil der Runner kein Kindmodul importieren darf; render.py und runner.page_file nutzen diese eine Namensregel
- [Phase 03-04]: meta.json des Render-Kinds ist geschlossen {pages, width, height, reduced}; reduced Pflicht (Seiten 1 bis pages, je einmal), Verstoß wird render_failed; die gesenkte dpi ist nur Anzeige, kein Hinweis
- [Phase 03-04]: PNG im Fehlerpfad bleiben bis 03-13 liegen; 03-04 trifft darüber keine Aussage
- [Phase 03-05]: PageInfo.width_pt/height_pt sind die ungedrehten CropBox-Maße (03-09 füllt aus page.cropbox, nicht page.rect); die Anzeige rechnet nur to_display mit PageInfo.matrix
- [Phase 03-05]: Index-Kopf hat zusätzlich slots (Slot-Namen text, tail, @attr), der Slot-Code in .anc zeigt darauf; Zeilengrenze im Index ist ein Zeichen mit NaN-Box
- [Phase 03-05]: Breite-0-Fläche weitet auf das nächste breite Zeichen derselben Zeile (links zuerst), sonst halbe Boxhöhe, mindestens 1 pt; OCR-Zeichen weiten auf die ganze Wortbox
- [Phase 03-06]: DOCX/ODT-Anker auf das Original; XmlUnit.elements = Position in element_table(root) (list(root.iter())), für tail-Zeichen das Elternelement; synthetische Zeichen und Zeilengrenzen mit offset None
- [Phase 03-06]: Unbekannte XML-Teile (auch per Markup-Erkennung) werden gelesen, ein nicht parsbarer beendet den Lauf; in fremden Namensräumen geht jeder Attributwert in den Strom
- [Phase 03-06]: CLASS_HINTS bestätigt (sdt alias/tag und ODF-Feldwerte als field_code, bedingter Text nur falscher Zweig als hidden_text in 03-07); document_properties zählt auch Freitextfelder, hidden_part zählt Vorschaubilder und Teile ohne Beziehung
- [Phase 03-08]: hintsAcknowledged prüft wie im Plan 'nicht vor' (Haken-Zeit >= created_at der aktuellen Liste); true ohne Hinweise; insertForJob ersetzt immer, auch durch eine leere Liste
- [Phase 03-08]: Hinweise reisen im ack(review) als Pflichtfeld; Prüfung als Ganzes vor jedem Zustandswechsel; Löschen von pii_job_hints nur in ForJob-Methoden (Tor in test_php_gates.py)
- [Phase 03-08]: Kein Versionssprung in info.xml in diesem Plan; der Release muss die Version anheben, sonst läuft Version000300 auf Installationen aus Phase 1/2 nicht
- [Phase 03-07]: DOCX-Stilkette Lauf, rStyle, pStyle, Tabellenstil, docDefaults; Toggles als Überschreibung statt XOR (meldet nur mehr); basedOn-Zyklus endet, zählt in style_cycles, Eigenschaften der Glieder zählen weiter
- [Phase 03-07]: Kandidaten Güte 1.0 bis auf Leerraum, 0.9 mit verbundenem Zeilenend-Trennstrich; too_short unter 4 Zeichen, ambiguous über 1200 Treffer; Datei candidates.json nur Zahlen, Festlegung Phase 7
- [Phase 03-07]: docx_tiny-Fixture auf 0,5 pt (F1 strikt unter 1 pt); offene Owner-Frage: Word-Minimum 1 pt bleibt ohne tiny_text
- [Phase 03-09]: Text außerhalb einer versetzten CropBox aus einer Speicherkopie mit CropBox = MediaBox, Boxen um die CropBox-Differenz zurückverschoben; Render-Modus 7 (char_flags 80) gilt als invisible
- [Phase 03-09]: Info meldet jeden Schlüssel außer Producer, Creator, Datumsfeldern und Trapped; XMP jeden Metadaten-Strom, jede Eigenschaft außer Programm, Datum, Format, Kennungen; pdf_info_neutral ohne /Title
- [Phase 03-09]: Synthetisches Leerzeichen nach kombinierendem Akzent geht in die Akzent-Box (MuPDF-Artefakt an pdf_tounicode gemessen)
- [Phase 03-14]: LibreOffice 26.8 setzt Ligaturglyphen mit Carlito und DejaVu Serif, nicht mit Liberation Serif und Caladea; U+00AD nur an einem echten Zeilenumbruch; MuPDF gibt Ligaturschwänze mit Breite 0 aus
- [Phase 03-14]: Leiter- und Größenvorschläge (index 768 MiB, index_ocr 1536 MiB, MAX_INDEX_BYTES 256 MiB) nur berechnet, Festsetzung durch den Owner in 03-17 mit CI-Zahlen beider Architekturen
- [Phase 03-17]: Owner 17.12.2026 ("alles wie empfohlen umsetzen und pushen"): RLIMIT_AS index 1024 MiB und Wanduhr 510 s, RLIMIT_AS index_ocr 1536 MiB bei 120 s je Seite, NEED 640 und 832 MiB, MAX_INDEX_BYTES unverändert 256 MiB, alles mit Messwert, Faktor und Rundung aus Lauf 49851687229 im Kommentar
- [Phase 03-17]: Owner 17.12.2026: OCR-Schnitt bleibt je Seite, image_dropped nicht in Phase 3, Render-Wanduhr bleibt 60 s, index_failed wird geschlossenes Ergebnis eines Bombenlaufs; vier Folgepläne in deferred-items.md
- [Phase 03-17]: AR-03-08 ist nach der Messung vom 17.12. KEIN angenommenes Restrisiko, sondern ein offener Befund (roter Test auf arm64); Entscheid über den Fix steht aus

### Pending Todos

None yet.

### Blockers/Concerns

- OFFEN 17.12.2026 (03-17): Sandbox-Lauf auf arm64 nicht grün. Zwei Ursachen gemessen: Zeitgrenze timeout-minutes 120 (arm64 braucht allein 38,9 min für das Wandeln des Korpus vor den Tests, amd64 21,0 min; Testschritt auf amd64 89,6 min) und ein roter Test (Gegenprobe des Indexdeckels beisst auf arm64 nicht, AR-03-08). Entscheidungsvorlage und Messwerte in 03-17-SUMMARY.md; nichts umgebaut
- Owner hat am 07.11. alle 14 Empfehlungen aus research/SUMMARY.md übernommen; offen bleibt nur die Messung für den OCR-Zweitkanal je Seite (bei Leckgewinn an)
- FAU/ALeKS-Goldstandard am 07.11. angefragt (Mail an Evert, CC Adrian); ABGELEHNT am 07.11. (Prof. Adrian: "können Ihrer Bitte nicht nachkommen", ohne Begründung). Owner 07.11.: eigener Goldstandard (öffentliche Urteile/Ratsvorlagen), Holdout durch Gemini 3.1 Pro + GPT-6.1-sol über API (nicht Claude), Widersprüche entscheidet der Owner; Nutzungsbedingungen (Training V2-01) vor Plan Phase 4 prüfen, Phase 4
- Container-Messwerte (RSS des Stapels, LibreOffice-Spitze, Image-Größe, Kaltstart) fehlen; RAM-Schwellen erst nach Messung in Phase 1/2 festschreiben
- Zertifikat `pii_redaction_backend` beantragt (#1419), noch nicht erteilt
- Scans und arm64-Tempo ungemessen (Phase 12, 15)
- Länder-Label-Sätze brauchen juristisches Gegenlesen vor Store (Phase 11)
- GELÖST 18.11. (Quick-Task 261118-hs4, a2a5d59, bb328c5): Owner-Entscheid A zu D-02-02. JobService::toFailed sendet für die acht Ablehnungsgründe der Vorprüfung (Reason::isPrecheckRefusal) keine Benachrichtigung mehr, echte Fehler benachrichtigen weiter; notification.spec.ts holt job_failed aus target_not_writable und belegt, dass die kaputte PDF (damaged) keine Meldung erzeugt. Beleg erst in CI (PHPUnit, deploy-harp). Zweifelsfälle für den Owner im SUMMARY des Quick-Tasks

## Deferred Items

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-12-17T09:30:00.000Z
Stopped at: 03-17 Task 3 teilweise, arm64-Beleg offen (Zeitgrenze und AR-03-08)
Resume file: .planning/phases/03-positionsindex-und-dokumentmodell/03-17-SUMMARY.md

## Quick Tasks Completed

| ID | Date | Task | Status |
|----|------|------|--------|
| 261118-gbl | 2026-11-18 | Fix two broken assertions in ExAppServiceTest (CI eb46ef4 PHP gates red) | done, CI proof pending |
| 261118-hs4 | 2026-11-18 | No notification for a refusal of the pre-check (D-02-02, owner decision A) | done, CI proof pending |
| 261118-io7 | 2026-11-18 | ci/refusals.sh: subject word from the database, every proof on its own (CI run 44300061301 red on all seven legs) | done, CI proof pending |
| 261118-k0t | 2026-11-18 | ci/refusals.sh: Origin header with the login form, CSRF refusal 412 by name, confirmation in the refused session (CI run 44310663659: 10 of 12 proofs green on all seven legs) | done, CI proof pending |
| 261118-lie | 2026-11-18 | Security scans (CodeQL, REUSE, pip-audit) also on phase branches | done, CI proof pending |
| 261118-ng9 | 2026-11-18 | Review 502 test measures the frame in the final state (harness race, run 44322550281) | done, CI proof pending |
| 261128-c7m | 2026-11-28 | Playwright login: one new attempt when the core answers with its error page (SQLite lock in the core login, run 44346938238) | done, CI proof pending |
| 261128-ene | 2026-11-28 | Sandbox: detect and ocr refuse connect() (detect measured in run 46123496042, ocr closed before tesseract) | done, CI proof pending |
| 261128-jxe | 2026-11-28 | fetch_corpus names the refused file and the reason (run 46141427114 amd64 refused a corpus file without naming it; arm64 and local check of all 10 files clean) | done, push pending |
| 261128-omr | 2026-11-28 | convert_corpus time limit 1800 s for the arm64 BuFI conversion (Befund A) | done, push pending |
| 261128-qaa | 2026-11-28 | soffice diagnosis: why 1800107_pdf.odt needs 4.4 GB and how long 1800107_pdf.docx needs (measurement only) | done, push pending |
| 261128-st4 | 2026-11-28 | pixel pre-check, render_timeout and soffice address space 2304 MiB | done, push pending |
| 261128-v47 | 2026-11-29 | st4 review fixes, narrow image check: raster members only, the rest left to the cap | done, push pending |
| 261129-74c | 2026-11-29 | v47 review fixes: TIFF duplicate tags, JPEG marker search, BMP headers, APNG default image, damaged for unreadable headers | done, push pending |
| 261129-82f | 2026-11-29 | 74c review 2: JPEG length 0, BMP over 124, bounded member read, GIF 0x0, APNG frames | done, push pending |
| 261129-7ze | 2026-11-29 | risk proof: LibreOffice image decoding against the image check, in the container | done, push pending |
| 261129-aq1 | 2026-11-29 | corpus expectation of the BuFI docx and compact BMP/TIFF risk cases | done, push pending |
| 261129-daj | 2026-11-29 | render_timeout card: owner text, docx fixture, French non-breaking hyphen | done, push pending |
| 261129-do6 | 2026-11-29 | French pronoun hyphens protected with U+2011 in the whole catalogue | done, push pending |
| 261129-fh2 | 2026-11-29 | French render_timeout check scoped to the paragraph with PDF, count before text (strict mode violation, HaRP run 46244508319) | done, push pending |
| 261129-j0a | 2026-11-29 | sandbox.yml logs the size of the test stage image pii-sandbox:test per architecture (IMAGE-SIZE line, plan 02-24; run 46253756805 had only manifest sizes) | done, push pending |
| 261129-j4u | 2026-11-29 | soffice cap test reads the committed 02-MEASUREMENTS.json (run 46253756805): exit 0, max VmPeak 1432600 kB arm64 BuFI odt, cap 2304 MiB equals PROFILES["soffice"]; stale no-corpus test replaced, negative kept on a tmp copy | done, push pending |
| 261129-ocx | 2026-11-29 | AR-02 measurements part A in the container (test_container_ar_risks.py, AR-MEASURE lines): signals from all six jails to server/frpc (signal 0) and an own decoy (EPERM from ABI 6), bounded fork flood 1000 in detect and soffice plus setsid variant, real exit 71 via a Landlock rule below a mode 000 folder, soffice OOM at 256/352 MiB with threads; seccomp/jail docstrings name deny_connect for every profile | done, push pending, values after CI |
| 261129-rgg | 2026-11-29 | AR-02-01 setsid escape closed: seccomp of every profile refuses setsid and setpgid with EPERM (run 46288391893: escaped=3 of 3 on amd64 and arm64); the session comes from start_new_session before the jail; probe records setsid_errno/setpgid_errno, container test asserts EPERM and escaped=0; AR-MEASURE values of 794f015 in 02-MEASUREMENTS.json (ar_measure_794f015), AR-02-01/03/09/17 texts updated | done, CI proof green 11.12. (run 48768717475: escaped=0, EPERM on both architectures) |
| 261211-bufi | 2026-12-11 | The BuFI corpus source moved to its apex host (run 48763978250 refused the redirect and the container suite never started); file byte identical, pin untouched, only table and allowlist name the apex host | done, CI proof green 11.12. (run 48768717475) |
| 261211-flk | 2026-12-11 | Second filelock advisory wave (30 CVEs against 4.2.7, run 48763978235): override floor to >=4.3.0 and the fixed cut-off moved to 2026-11-27, one package moved (4.2.7 to 4.3.1), pip-audit clean locally | done, CI proof green 11.12. (runs 48768717598 and 48768717475) |
