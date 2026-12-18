---
phase: 03
slug: positionsindex-und-dokumentmodell
status: blocked
threats_total: 48
threats_closed: 46
threats_open: 2
asvs_level: 1
register_authored_at_plan_time: true
created: 2026-12-18
audited_commit: bcb23d3
branch: main (lokal, traegt origin/phase-03 plus zwei ungepushte Commits)
audited_by: gsd-security-auditor
---

# Phase 03: Security

> Sicherheitsvertrag der Phase: Threat-Register, akzeptierte Restrisiken, Audit-Trail.
> Quelle des Registers sind die `<threat_model>`-Bloecke der 18 Plaene 03-01 bis 03-18 (Planungszeit).
> Geprueft wurde jede deklarierte Gegenmassnahme am Code (Datei plus Zeile), am Messwert (Lauf-Nummer)
> oder am wörtlichen Owner-Entscheid. Es wurde nicht nach neuen Schwachstellen gesucht.

**Pfadkürzel in dieser Datei:** `src/` = `backend/src/pii_redaction_backend/`, `tests/` = `backend/tests/`,
`wf/` = `.github/workflows/`, `php/` = `php/`, `ci/` = `ci/`, `M:` = Zeile in `03-MEASUREMENTS.json`,
`AR:` = Abschnitt in `03-ACCEPTED-RISKS.md`. Codezeilen beziehen sich auf den Arbeitsbaum vom 18.12.2026
(HEAD bcb23d3; e0b2763 ist Vorfahr, die beiden Commits darüber fassen nur `.planning/` an).

**Zählung:** 48 eindeutige Threat-IDs, T-03-01 bis T-03-48, keine ID doppelt vergeben.
Alle 48 tragen die Disposition **mitigate**; es gibt in dieser Phase keine `accept`- und keine
`transfer`-Zeile. Die 14 Einträge in `03-ACCEPTED-RISKS.md` sind **Restwirkungen geminderter**
Bedrohungen (AR-03-08 ist kein Restrisiko, sondern ein behobener Prüfmusterfehler), nicht
Dispositionen des Registers. Endstand: 46 CLOSED, 2 OPEN.

**Lage der Phase:** Auf 13a3e11 sind alle fünf Workflows grün (Sandbox and network proof 50150208156
auf amd64 und arm64, Deploy through HaRP 50150208009 mit allen zehn Beinen, Python gates 50150207904,
PHP gates 50150207946, Security scans 50150207981). Der lokale Docker-Aufbau war abgeräumt; alle
Containeraussagen stammen aus Dateien, Tests und CI-Protokollen, nicht aus einem neuen Lauf.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Fremde PDF -> MuPDF im Index-Kind | Parser in C auf angreiferkontrollierten Bytes, nur vorgeprüft, nicht bereinigt | Dokumentinhalt, hoch |
| Fremdes ZIP/XML -> lxml im Index-Kind | DOCX/ODT werden als **Original** gelesen (Anker der späteren Schwärzung), nicht als bereinigte Kopie | Dokumentinhalt, hoch |
| Bilddaten der fremden PDF -> MuPDF-Tesseract im OCR-Kind | Bilddekoder und OCR in C, ein Kind je Kandidatenseite | Dokumentinhalt, hoch |
| Stilangaben des fremden Dokuments -> Sichtbarkeitsurteil | Stilketten können zyklisch oder beliebig tief sein | Verfügbarkeit, Hinweisrichtigkeit |
| Index-Dateien -> spätere Kinder | ein späteres Kind liest, was ein früheres (möglicherweise übernommenes) Kind geschrieben hat | Dokumenttext als Spalten, hoch |
| Index-Kind -> Server (hints.json, ocr-n.json) | Antwortdateien eines übernehmbaren Kindes | geschlossene Wörter, ganze Zahlen |
| Server -> PHP-App (ack mit Hinweisliste) | ein übernommenes Backend könnte beliebige Felder senden | Hinweiswörter, Zahlen |
| PHP-App -> Nextcloud-DB (`oc_pii_job_hints`) | Klartext darf die Datenbank nie erreichen | Wort plus Zahlen |
| Browser -> PHP-Routen (Seitenbild n, hints/seen, placeholder) | jeder POST kann ohne die Vue-Oberfläche gesendet werden; n und jobId stehen in der URL | Job-IDs, Seitenbilder, Kenntnisnahme |
| PHP-App -> Browser (Sammelbereich, Sprung) | Hinweiszeile und Markierung dürfen keinen Dokumenttext tragen | Art, Seite, Anzahl, Rechteck |
| Anzeigefläche -> spätere Schwärzungsfläche | zwei Rechenwege würden auseinanderlaufen, die Oberfläche markierte anderes als die Schwärzung entfernt | Flächen in PDF-Punkten |
| Normalisierte Suche -> spätere Schwärzung | eine zu kurze Rückabbildung lässt Zeichen im Namen stehen | Spannen, hoch |
| Backend-Volume -> nach purge | Dokumenttext darf nach dem Auftrag nicht im Volume bleiben | Index, Seitenbilder |
| Testdatei -> Prüfaussage | ein Fixture, das mit derselben Engine gebaut ist, die es liest, beweist nichts | Beweiskraft |
| Messausgabe, Assert-Meldung, Bildschirmfoto -> öffentliches CI-Protokoll und Artefakt | Markierungen und Messwerte verlassen den Lauf | Kanarienwert, Zahlen, Bilder |
| Messwert -> Produktkonstante | eine falsch übertragene Zahl wird zur Sicherheitsgrenze | Profilgrenzen |
| Repo -> öffentlicher Zweig | Push nur nach Freigabe, Autor street1983nk | Code, Planung |

---

## Threat Register

*Status: CLOSED / OPEN. Disposition in dieser Phase durchgehend mitigate.*

### Fixtures, Normalisierung, Texte (03-01 bis 03-03)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-01 | Repudiation | Index-Tests bestehen, weil Fixture und Index dieselbe PyMuPDF-API nutzen | mitigate | Bauer nur Standardbibliothek plus Pillow, AST-Regel gegen pymupdf/fitz mit verfälschter Probe | `tests/test_ci_index_fixtures.py:39` (FORBIDDEN_MODULES), `:130-136` Tor feuert auf fünf Importformen inklusive `importlib.import_module` und `__import__`, lässt `print('fitz')` durch und meldet für `ci/make_index_fixtures.py` 0 Treffer; Markertabellen des Bauers per `ast` gegen die Testtabelle, Positivkontrolle mit **gefälschter** Tabelle (`:137-147`, `forged`) | CLOSED |
| T-03-02 | Info Disclosure | Markierungen erscheinen im Klartext in CI-Ausgaben | mitigate | Meldungen nur mit Klasse und fingerprint(); jede Markierung trägt den Kanarienwert, also greift canary.sh bei jedem Leck | `tests/index_markers.py:21` (CANARY) und `:25ff` (jede Markierung beginnt mit dem Kanarienwert); AST-Tor `tests/test_ci_index_fixtures.py:111-123` (`leaky_asserts`) mit Positivkontrolle `:157-160` (gefälschte Quelle meldet Zeilen 2 und 3) und `:161` (diese Datei: 0); `ci/canary.sh:97-116,233` scannt Protokolle, Dumps und `oc_pii_*`-Zeilen | CLOSED |
| T-03-03 | Info Disclosure | raw_span lässt ein entfallenes Zeichen mitten im Namen aus, Teil des Namens bleibt nach der Schwärzung stehen | mitigate | raw_span von min bis max der Gruppen inklusive Zwischenraum, Eigenschaftstest über 500 Zeichenketten | `src/index/normalize.py:89-95` (`min`/`max` über die Gruppen der Spanne), Begründung im Modulkopf `:19-22`; `tests/test_index_normalize.py:202` (Erzeuger), `:206` und `:230` zwei Eigenschaftsläufe über je 500 Zeichenketten mit verschiedenen Startwerten | CLOSED |
| T-03-04 | Info Disclosure | Name mit Nullbreite-Zeichen wird nicht gefunden (Suche wie search_for) | mitigate | eine Suchfunktion über den normalisierten Strom, Gate gegen search_for und IGNORECASE per grep | `src/index/normalize.py:113` ist die **einzige** `search`-Funktion des Pakets (Gegenprobe: `grep "def search(" src/index/*.py` = 1 Treffer); `DROP`/`SPACE` `:31-32`; Quelltor `tests/test_index_pdf.py:486-493` verbietet `search_for`, `TEXT_DEHYPHENATE` und `set_layer(` in `index/pdf.py`. Einschränkung siehe Hinweis 1 | CLOSED |
| T-03-05 | Info Disclosure | Hinweiszeile zeigt Autor, Teilname oder versteckten Inhalt | mitigate | Texte nennen nur Art, Seite und Anzahl; einzige Platzhalter sind Zahlen; Regel im Kopf von 03-TEXTS.md und Prüfung im Entwurf | Regel `03-TEXTS.md:14` ("Inhaltsfrei (T-03-05)"); Katalog `php/l10n/{de,en,fr}.json:143-146,188-190` trägt nur `%s` und `%n`; Einsetzung ausschliesslich aus Zahlen in `php/src/ReviewPlaceholder.vue:536,587-588` (`String(hint.page)`) und `:143` (`hint.count`); Platzhalter-Gleichstand als Tor `tests/test_trilingual.py:268-271` mit Selbstproben `:303-312` | CLOSED |

### Seitenroute und Rendern (03-04)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-06 | Tampering | Pfadbildung aus n in pages.py | mitigate | n ist int (FastAPI), Bereich 1 bis MAX_PAGES, Name nur über page_file(n), Test mit 0 und 301 | `src/api/pages.py:28,33,35` (`1 <= n <= limits.MAX_PAGES`, Name nur über `page_file(n)`); `tests/test_api_routes.py:108-112` legt `page-0.png` und `page-301.png` wirklich ab und bekommt trotzdem 404, `:123-124` weist `..%2F`, `7a` und `1a` ab | CLOSED |
| T-03-07 | DoS | 300 Seiten mit grosser Fläche im Render-Kind | mitigate | dpi je Seite unter MAX_RENDER_PIXELS, Seitengrenze vor dem Rendern, Profil render unverändert, Dauer für 300 Seiten misst 03-14 | `src/workers/render.py:43-56` (`page_dpi` senkt bis MIN_DPI), `:74` Seitendeckel **vor** dem ersten Rendern, `:81-85` zweite Prüfung der echten Pixelzahl nach `get_pixmap`; Profil unverändert `src/sandbox/profiles.py:136` (60 s, 1 GiB, 512 MiB); gemessen `l_03_render_all` 126 Seiten in 5,8 s (amd64) und 6,6 s (arm64). Restwirkung für 300 bildreiche Seiten in AR-03-13 | CLOSED |

### Ablage, Flächen, Lebensdauer des Index (03-05)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-08 | Tampering | manipulierte Index-Dateien (übergross, falsche Längen) | mitigate | load() prüft Gesamtgrösse, Spaltenlängen gegen Kopf, Wertebereiche; Kopf zuletzt geschrieben; Dateien 0600 im Ordner 0700 | `src/index/store.py:461-468` (`_columns_size`: Summe gegen MAX_INDEX_BYTES, jede Spalte mit der Länge des Kopfes), `:281-287` (`_read_file` liest `size+1` und verweigert bei Abweichung, verweigert auch nicht-reguläre Dateien), `:418-448` Wertebereiche des Kopfes, `:452-458` Kopfgrösse, `:317-322` Kopf zuletzt über `os.replace`, `:68-69,274,581` Rechte 0600/0700; Negativtests je Regel `tests/test_index_store.py:293,301,317,329` | CLOSED |
| T-03-09 | Info Disclosure | Anzeige markiert andere Fläche als die spätere Schwärzung | mitigate | genau eine Funktion areas_for_span (AST-Zählung im Test), Drehung an einer Stelle, Breite-0 ausgeweitet | `src/index/geometry.py:92` (`areas_for_span`, einziger Produktaufrufer `src/index/pdf.py:474`), Drehung nur in `to_display` `:125-132`, Breite 0 in `:79-87` mit MIN_WIDTH_PT; AST-Tor `tests/test_index_geometry.py:185` ("genau eine Funktion liest Boxen") mit Positivkontrolle `:192` (ein zweiter Leser wird gefunden) und `:197` (geometry und store importieren keine PDF-Engine). Restwirkung OCR-Zeichenboxen in AR-03-01 | CLOSED |
| T-03-10 | Info Disclosure | Index überlebt den Auftrag an einem zweiten Ort | mitigate | store schreibt nur unter dem übergebenen Ordner, kein Cache, kein tmp ausserhalb; Löschung im Runner belegt 03-13 | `src/index/store.py:274,318,581` sind die **einzigen** Schreibstellen, alle unter dem übergebenen `directory`; Gegenprobe: `grep -E "tempfile|gettempdir|/tmp|TMPDIR|lru_cache" src/index/*.py` findet ausser der Zusage im Modulkopf (`:9`) keine Zeile; zweite Linie Landlock (`src/sandbox/profiles.py:195` ohne `write_paths`, `runner.py:659` `write=(str(folder),)`); empirischer Gegenbeleg `ci/hints.sh:269-292` (nach purge kein Treffer im Volumen) | CLOSED |

### Office-Strom, Sichtbarkeit, Kandidaten (03-06, 03-07)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-11 | EoP | XXE oder Netzlesen über das Original | mitigate | nur parse_part/make_parser (resolve_entities=False, no_network=True, DOCTYPE abgelehnt), grep-Gate gegen XMLParser(, Lauf nur im Jail (03-11) | `src/intake/xmlcheck.py:43-49` (resolve_entities False, no_network True, huge_tree False, load_dtd False), `:55-56` DOCTYPE beendet die Prüfung; `src/index/office.py:48,329` liest ausschliesslich darüber; drei Tore: `tests/test_intake_xml.py:84-91` (XMLParser nur in xmlcheck.py, über den ganzen Quellbaum), `tests/test_index_office.py:324-326` (`office.py` zählt 0 mal `XMLParser(`), `tests/test_index_office_display.py:552`; Lauf nur im Profil `index` (`runner.py:658-661`) | CLOSED |
| T-03-12 | DoS | Zip- oder XML-Bombe im Original | mitigate | Lesen mit Zähler und Deckel je Teil, ValueError statt Weiterlesen; Vorprüfung und Profil-Grenzen davor | `src/index/office.py:51-52` (Deckel aus `intake.limits`, keine neuen Zahlen), `:296-308` blockweises Lesen mit Zähler, `raise _error("part over the read cap")` und `"package over the read cap"`; Negativtest `tests/test_index_office.py:297`; Profilgrenzen davor `src/sandbox/profiles.py:195`. Restwirkung Binärträger (EMF-Bombe endet `index_failed`) in AR-03-12 mit Folgeplan | CLOSED |
| T-03-13 | Info Disclosure | übersehener textragender Teil, Name fehlt im Index | mitigate | unbekannte XML-Teile werden gelesen statt ignoriert, Fixture je Teilart, Phase-4-Leck-Zoo als spätere Gegenprobe | `src/index/office.py:14` (jedes Mitglied mit Markup-Anfang wird gelesen), `:106` (fremde Namensräume geben jeden Attributwert in den Strom); `tests/test_index_office.py:169` (jeder XML-Teil geparst, jedes Mitglied gelistet), `:266` (unbekannte Teile gelesen, Binärteile nur gelistet), `:149` (jeder Textknoten jedes Teils im Strom). Annahme A1 als Restwirkung in AR-03-02 | CLOSED |
| T-03-14 | Info Disclosure | geerbtes vanish übersehen, verborgener Name ohne Hinweis | mitigate | Stilkette über alle vier Ebenen, Fixture je Ebene, Annahme A3 im SUMMARY | `src/index/office_display.py:14-27` (direkt, Zeichenstil, Absatzstil, docDefaults; ODT mit `style:parent-style-name`), Auflösung `:179-211`; Fixtures je Ebene `tests/test_index_office_display.py:177` (vanish auf jeder Ebene), `:209` (direktes Aus schlägt den Zeichenstil), `:221`/`:251` (Tabellenstil, auch ohne `w:tblPr`), `:432` (docDefaults). Restwirkung A3 in AR-03-02 | CLOSED |
| T-03-15 | DoS | zyklische oder sehr tiefe basedOn-Kette | mitigate | Memo plus Besuchsmenge, Zyklustest | `src/index/office_display.py:187-211` (`_memo` je Stil-Id, `seen` bricht den Zyklus ab und zählt ihn); `tests/test_index_office_display.py:275` (Zyklus endet, verbirgt nichts, `style_cycles == 1`), `:289` (vanish im Zyklus verbirgt weiter), `:312` (ohne Zyklus 0) | CLOSED |
| T-03-16 | Info Disclosure | Kandidatenliste wird als Zuordnung missverstanden und markiert eine falsche Stelle | mitigate | Liste nur im Index, keine Anzeige in Phase 3, Mehrfachkandidaten statt erster Fundstelle, Docstring verweist auf Phase 7 | `src/index/candidates.py:1-12` (Docstring: "This list is material, not a mapping ... decided in Phase 7", "shows the list to nobody", jeder Mehrfachtreffer bleibt erhalten); Gegenprobe: `candidates` kommt in `php/src`, `php/lib`, `php/templates` und `src/api/` **nicht** vor, in `runner/` nur als Löschmuster `runner.py:929`. Restwirkung SC1 für DOCX/ODT in AR-03-06 (Owner-Override auch in `03-VERIFICATION.md`) | CLOSED |

### Hinweise in der PHP-App (03-08, 03-10)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-17 | Info Disclosure | Hinweise tragen Dokumenttext in die Nextcloud-DB | mitigate | nur HintType-Wörter und ganze Zahlen werden angenommen, Spaltennamen-Regel und Längenregel in test_php_schema.py, Kanarienscan der Tabellen in 03-15 | Migration `php/lib/Migration/Version000300Date20261216000000.php:50-65` (nur STRING(32) für `hint_type`, sonst INTEGER/BIGINT); Tore `tests/test_php_schema.py:145` (geschlossene Spaltenliste), `:160,200-201,216-217` (kein Spaltenname mit `name/path/mime/text/value/snippet/title/comment/content`), `:226-233` (jedes Wort passt in seine Spalte), `:280-294` HintType im Gleichstand mit **drei** Mutationsproben; Ende zu Ende `ci/hints.sh:187-205` plus `ci/canary.sh:97-116` | CLOSED |
| T-03-18 | Tampering | übergrosse oder verfälschte Hinweisliste im ack | mitigate | Deckel 200, exakte Schlüsselmenge, Bereichsprüfung je Zahl, 400 ohne Zustandswechsel, ein Test je Regel | `php/lib/Controller/QueueController.php:50` (MAX_HINTS 200), `:359-391` (`checkedHints`: Liste, Deckel, sortierte Schlüsselmenge, `HintType::tryFrom`, Seite 1..pagesTotal, Rechteck vier ganze Zahlen mit Eckenordnung nur zusammen mit einer Seite, count 1..MAX_HINT_COUNT), `:230-234` Prüfung **vor** jedem Zustandswechsel; Tests `php/tests/Unit/QueueControllerTest.php:439` (ausser Form 400 ohne jede Änderung), `:452,479,489` (drei Hinweise, leere Liste, genau 200) | CLOSED |
| T-03-22 | Tampering | Kenntnisnahme per direktem POST auf placeholder umgangen | mitigate | Sperre in ReviewController::placeholder über countForJob und hasAction, Test ohne Haken 409 ohne Zustandswechsel | `php/lib/Controller/ReviewController.php:204-206` (409 mit `hintsPending`), `php/lib/Service/JobService.php:232-233` (`hasHints` über `countForJob`) und `:446-453` (`hintsAcknowledged` vergleicht den Zeitpunkt des letzten `hints_acknowledged` mit `latestCreatedAt` der Hinweise, also strenger als ein blosses `hasAction`); Test `php/tests/Unit/ReviewControllerTest.php:465-476` prüft 409, `hintsPending true`, Status weiter `review` **und** dass kein `placeholder_requested` protokolliert wurde | CLOSED |
| T-03-23 | Info Disclosure | Seitenbild n eines fremden oder nicht mehr gültigen Auftrags | mitigate | dieselbe recheckMember/forMember-Kette wie Seite 1, Status review, 1 <= n <= pagesTotal, no-store | `php/lib/Controller/ReviewController.php:145-164` (uid, `recheckMember`, 404 bei Missing ohne Unterscheidung, 409 bei Changed, 403 bei DownloadBlocked, `forMember`, Status review, `1 <= n <= pagesTotal`), `:395-398` (`Cache-Control: private, no-store` und `nosniff` auf jeder Antwort, Ablehnungen eingeschlossen) | CLOSED |
| T-03-24 | Tampering | Hinweiswort mit Markup gelangt in die Seite | mitigate | nur Worttabelle aus dem Katalog, kein v-html, unbekannte Wörter verworfen; die DB nimmt ohnehin nur HintType (03-08) | `php/src/hintWords.ts:7-11` (geschlossene Liste, "A word the page does not know is dropped, never shown"), `:102-123` (`parseHints` verwirft jeden Eintrag mit unbekanntem Wort, falschem Zahlenbereich oder falscher Rechteckform), `hintLabel` als `Record<HintType, string>`, also kein Rückfalltext; Gegenprobe: `grep -rn "v-html|innerHTML" php/src php/templates` = **0 Treffer** | CLOSED |
| T-03-25 | Repudiation | Prüfer bestreitet, die Hinweise gesehen zu haben | mitigate | Ereignis hints_acknowledged mit uid und Zeit in pii_job_events | `php/lib/Service/JobService.php:242-249` (`acknowledgeHints` prüft Status und Initiator, schreibt genau einmal), `php/lib/Db/JobEventMapper.php:45,58` (Wort in der geschlossenen Aktionsliste), `:72-82` (`record` schreibt jobId, uid, action und `at` aus der Uhr, unbekannte Aktion wirft) | CLOSED |

### PDF-Einheiten, Sichtbarkeit, Rundweg (03-09)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-19 | Info Disclosure | Text ausserhalb der CropBox oder in ausgeschalteter Ebene fehlt im Index | mitigate | INFINITE_RECT, Ebenen-Zweitlauf auf Kopie ohne /OCProperties, Fixtures inklusive OCMD ausserhalb /Order | `src/index/pdf.py:158` (`clip=pymupdf.INFINITE_RECT()`), `:228-239` (`_copy` setzt CropBox auf MediaBox und `OCProperties` auf `null` auf einer **Speicherkopie**, nicht am Original), `:243` `_has_layers`; Fixture `ci/make_index_fixtures.py:343-351` (OCMD über eine Gruppe in `/OFF` und **nicht** in `/Order`), Erwartung `tests/test_index_pdf.py:47,247`, Quelltor `:486-493`. Restwirkungen: weisser Text über die Malreihenfolge in AR-03-03; **zwei Owner-Fragen ohne Entscheid**, siehe T-03-45 | CLOSED |
| T-03-20 | Info Disclosure | ActualText verdeckt den gemalten Namen | mitigate | zwei Läufe, beide Ströme im Index, Hinweis actualtext_differs | `src/index/pdf.py:70` (`GLYPH_FLAGS = FLAGS \| TEXT_IGNORE_ACTUALTEXT`), `:29-32` (zwei Läufe, Herkunft je Zeichen), `:381,394,400` (Origin ACTUALTEXT bzw. GLYPHS), `:442,452` (Hinweis `actualtext_differs` aus beiden Herkünften); Fixture `ci/make_index_fixtures.py:354-365` (ActualText weicht vom gemalten Text ab) | CLOSED |
| T-03-21 | Info Disclosure | Kästchen auf gedrehter Seite neben dem Text | mitigate | pixelbasierter Rundweg für vier Drehungen und CropBox-Versatz mit Selbsttest | `tests/test_index_roundtrip.py:1-15` (Spanne über `search()`, Fläche über `areas_for_span`, Anzeige über `to_display` bei 120 dpi, Pixel mit **Pillow** gelesen, nie mit einer PyMuPDF-Abfrage), geprüft für `pdf_base`, `pdf_rotate_90/180/270` und `pdf_cropbox`; zwei Gegenproben: `:133` unrotierte Fläche auf der gedrehten Seite fällt durch, `:145` Fläche neben dem Text fällt durch; dazu `:120-131` kein Tintenrest hinter der Fläche | CLOSED |

### Jail der neuen Kinder, OCR (03-11, 03-12)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-26 | EoP | übernommenes Index-Kind | mitigate | Jail-Profil index mit seccomp (L-02-19), Landlock nur outdir schreibbar, deny_connect, oom_score_adj 1000, RLIMIT_AS | `src/sandbox/profiles.py:195` (`deny_connect=True`, `address_space=1024*MIB`, `file_size=MAX_INDEX_BYTES`, `wall_s=510`), Profil ohne eigene `write_paths` (`tests/test_jail_profiles.py:238` `write_paths == ()`); der Runner gibt genau einen Schreibpfad: `src/runner/runner.py:658-661` `write=(str(folder),)`, Lesepfade nur Quelle und Vorschau `:657`; `src/sandbox/jail.py:76,174` (`OOM_SCORE_ADJ = 1000`, gesetzt **vor** Landlock, mit Rücklesen `:209-215`), `:179` Landlock-Schreibliste; seccomp und L-02-19-Fix aus Phase 2 gelten für jedes Profil | CLOSED |
| T-03-27 | Tampering | verfälschte hints.json | mitigate | Server prüft Schlüssel, Wörter und Bereiche (03-13); hier: Antwort nur aus Hint.to_answer() | `src/workers/index.py:128` und `src/workers/index_ocr.py:208-210` bauen die Hinweisliste ausschliesslich aus `hint.to_answer()`; `src/index/model.py:129-136` gibt genau `type`, `page`, `rect`, `count` aus; Schreiben mit `ensure_ascii=True, allow_nan=False` (`index.py:137`, `index_ocr.py:215`) | CLOSED |
| T-03-28 | DoS | Index übergross oder Lauf endlos | mitigate | file_size = MAX_INDEX_BYTES, Wanduhr, Werte per Leiter in 03-14/03-17 | `src/sandbox/profiles.py:195` (`file_size=MAX_INDEX_BYTES`, Wanduhr 510 s) und `:211-215` (OCR-Kind 120 s je Seite, 64 MiB); Deckel im Schreiber und im Leser `src/index/store.py:58,463`; Tor `tests/test_jail_profiles.py:230-238`; die Zahlen sind gemessen und entschieden: AR-03-09, AR-03-10, AR-03-11; Startaufschlag je OCR-Kind als Restwirkung in AR-03-04 | CLOSED |
| T-03-29 | EoP | get_tessdata startet eine Shell | mitigate | tessdata immer explizit, Test mit gesperrtem subprocess; seccomp/Landlock verhindern ohnehin execve fremder Programme | `src/workers/index_ocr.py:16-17` (Begründung), `:53-55` (fester Pfad), `:75` (`tessdata=TESSDATA` an jedem Aufruf), `:198-199` (fehlender Ordner endet sauber); Tests `tests/test_index_ocr_worker.py:82-92` (subprocess.run und Popen verweigern jeden Start), `:108` (fehlendes tessdata gibt `failed` mit `image_text_unread` **und startet keinen Prozess**), `:126` (leerer Ordner scheitert in MuPDF ohne Shell), `:153-166` (Aufruf trägt immer tessdata, `full=False`, drei Sprachen) | CLOSED |
| T-03-30 | DoS | Speicherbombe über OCR-Rendering | mitigate | dpi-Deckel nach MAX_RENDER_PIXELS, eigenes Profil mit RLIMIT_AS und Wanduhr je Seite, Leiter in 03-14 | `src/workers/index_ocr.py:191-196` (`page_dpi` aus `workers/render.py`, gesenkte dpi erzeugt `ocr_low_resolution`); Profil `src/sandbox/profiles.py:211-215` (1536 MiB, 120 s je Seite, TESSDATA ausdrücklich in der Leseliste, `deny_connect`); Leiter 1280/1536/1792 MiB auf beiden Architekturen durchgelaufen, Gegenprobe beisst (AR-03-10) | CLOSED |
| T-03-31 | Info Disclosure | OCR scheitert still, Bildtext fehlt ohne Hinweis | mitigate | verdict failed mit image_text_unread; harter Abbruch erzeugt den Hinweis im Runner (03-13) | `src/workers/index_ocr.py:207-208` (`verdict failed` mit `IMAGE_TEXT_UNREAD`), `:257` (jede Ausnahme endet als Exit 2); harter Abbruch im Runner `src/runner/runner.py:686-690` (`unread` als Vorbelegung, jeder `ChildTimeout`/`ChildFailed` gibt ihn zurück, der Auftrag läuft weiter) | CLOSED |

### Server-Grenze, Löschen, geprüfte Antworten (03-13)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-32 | EoP | Server parst Index oder Fremd-XML (T-02-15-Muster) | mitigate | Server liest nur hints.json und ocr-n.json mit Grössendeckel; AST-Tor test_server_boundary.py mit Selbsttest | `src/runner/runner.py:120-121` (HINTS_MAX_BYTES 256 KiB, OCR_MAX_BYTES 64 KiB), `:1073` (`_capped_object`), `:1149,1176` die einzigen beiden Leser; Tore `tests/test_server_boundary.py:125` (keine Serverdatei importiert einen Indexleser oder Parser), `:135` (der Scanner sieht die echten Importe), `:167,193` (Tor feuert auf verfälschten Quellen und auf einer verfälschten Kopie des echten Runners), `:219,227` (Laufzeitprobe plus Positivkontrolle). Reichweite (ein blosses `open()`) als Restwirkung in AR-03-07, dort mit Code-Gegenzählung: `INDEX_DIR` im Runner nur in `runner.py:943` zum Löschen | CLOSED |
| T-03-33 | Info Disclosure | Index überlebt den Auftrag im Fehlerpfad | mitigate | _remove_index in _fail, _remove bei Abbruch und purge, Tests je Pfad; Volumenprüfung nach purge in 03-15 | `src/runner/runner.py:489-495` (`_fail` ruft `_remove_sources` **und** `_remove_index`), `:925-947` (Index, Antworten mit tmp-Dateien, candidates.json, Seitenbilder, meta.json), `:431-433` (Abbruch durch die PHP-App löscht den ganzen Auftragsordner), `:846-847` (purge ebenso); Tests `tests/test_runner.py:1840-1872`, darunter eine Gegenprobe **durch Auflisten** statt durch dieselben Muster (nur `verdict.json` bleibt); empirisch `ci/hints.sh:269-292` | CLOSED |
| T-03-34 | Tampering | verfälschte Hinweisantwort erreicht die PHP-App | mitigate | _read_hints/_read_ocr mit geschlossenen Schlüsseln und Bereichen, Hint-Konstruktion als zweite Prüfung, PHP prüft ein drittes Mal (03-08) | `src/runner/runner.py:1112-1130` (`_hint`: exakte Schlüsselmenge, Wort aus der geschlossenen Liste, Seite 1..pages, Rechteck als Liste, dann **erneuter** `Hint`-Bau mit eigener Prüfung), `:1132-1137` Deckel MAX_HINTS, `:1140-1165` (`_read_hints`: verdict ok, ocrPages streng steigend, chars und units im Bereich), `:1167ff` (`_read_ocr`); dritte Prüfung in `php/lib/Controller/QueueController.php:359-391` | CLOSED |
| T-03-35 | Info Disclosure | OCR-Ausfall bleibt unsichtbar | mitigate | image_text_unread je gescheiterter Seite, Test | `src/runner/runner.py:686-690` (Hinweis je Seite, Auftrag läuft weiter), `src/workers/index_ocr.py:207-208`; Restwirkung `image_dropped` (still verworfenes Bild) bewusst nicht gebaut, Owner-Entscheid und Zahlen in AR-03-05 mit benanntem Folgeplan | CLOSED |

### Messung, Profilgrenzen, Beweislage (03-14, 03-17)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-36 | DoS | Profilgrenzen von index und index_ocr geschätzt statt gemessen | mitigate | VmPeak am echten Korpus, Leiter mit Positivkontrolle auf amd64 und arm64, Vorschlag zur Owner-Entscheidung in 03-17 | `tests/test_container_index.py:1203-1260` (Leiter 1,25/1,5/2 mit Gegenprobe), `:448` `CAPPED_RUNGS = (256, 192, 128, 96)`, `:1163` `capped_problems` (eine Sprosse zählt nur, wenn das Kind wirklich unter seinem Deckel lief und nichts übrig blieb), `:1181` (keine beissende Sprosse ist ein Fehler); AR-03-08 ist **geschlossen**, nicht angenommen: Ursache aus vier Messzeilen belegt, Prüfmuster behoben, Beleg Lauf 50062550025 auf beiden Architekturen, danach 50150208156 auf 13a3e11 grün | CLOSED |
| T-03-37 | Info Disclosure | Messwerte oder Assert-Meldungen tragen Dokumenttext | mitigate | nur Zahlen und Wörter in record_measurement, fingerprint in Meldungen, AST-Prüfung im Hilfstest | `tests/test_container_index.py:405-418` (`marker_leaks` über Assert-Meldungen **und** über die Senken, `record_measurement` eingeschlossen, mit Verfolgung abgeleiteter Namen `:380-402`); angewandt auf das echte Modul `tests/test_container_index_helpers.py:468`, neun Positivkontrollen `:471-487` (jede Form feuert), zwei Gegenproben `:498,508` (ein aus einer Markierung gerechneter Wert ist keine Markierung); Schreibweg `tests/conftest.py:224-232` | CLOSED |
| T-03-38 | Repudiation | OCR-Beleg nur behauptet | mitigate | Containertest mit Gegenprobe ohne OCR-Lauf und Lageprüfung der Wortboxen | `tests/test_container_index.py:852-857` (`absent_before_ocr`, `all_origin_ocr`), `:874,888` (die Gegenprobe ist ein Tor: war die Markierung schon vor dem OCR-Lauf im Index, ist der Test rot), `:345,805` (`box_inside`: jede Zeichenbox muss im Bildbereich liegen); Messwerte `l_03_ocr_bitmap` 26 von 26 Boxen, `edits=0` auf beiden Architekturen | CLOSED |
| T-03-44 | DoS | Profilgrenzen ohne Messung im Produkt | mitigate | Werte aus 03-MEASUREMENTS.json mit Kommentar und Test, zweiter Lauf belegt, dass die Arbeit unter dem Deckel durchläuft | `src/sandbox/profiles.py:185-195` und `:200-215` (die Kommentare nennen VmPeak beider Architekturen, Faktor, Raster, Lauf 49851687229 und Datum), `src/index/store.py:51-58`; Tore `tests/test_jail_profiles.py:252-260` und folgende prüfen Zahl, Rundung ("um weniger als eine Stufe aufgerundet") **und** dass der Kommentar die Messwerte nennt; Durchlauf unter dem Deckel belegt in 50062550025 und 50150208156. Restwirkung des Wandlungs-Zwischenspeichers in AR-03-14 | CLOSED |
| T-03-45 | Repudiation | Restwirkung ohne Entscheid | mitigate | AR-03-NN mit Messwert und wörtlichem Owner-Entscheid, secure-phase prüft beim Abschluss | **Siehe Abschnitt Open Threats.** AR-03-01 bis AR-03-14 tragen je Messwert und wörtlichen Entscheid; zwei Restwirkungen (O-03-01, O-03-02) haben **keinen** Owner-Entscheid | **OPEN** |
| T-03-46 | Tampering | Push ohne Freigabe oder mit falschem Autor | mitigate | Prüfausgaben je SHA, Freigabe je SHA, Autor street1983nk | **Teilweise. Siehe Abschnitt Open Threats.** Autor: `git log --format='%an <%ae>' -60` ergibt 60 von 60 `street1983nk <k.cherif@outlook.de>`, keine Fremdzeile. Freigaben wörtlich festgehalten für 5879d13, aae7e50, 31025a4 ("Ja") und 3d13f89 ("Ja, pushen") in `03-17-SUMMARY.md:74,137,139`. Für die sieben danach auf `origin/phase-03` liegenden SHAs ist keine Freigabe niedergeschrieben | **OPEN** |

### Ende-zu-Ende-Beleg, Bilder, Abnahme (03-15, 03-16, 03-18)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-03-39 | Info Disclosure | Index bleibt nach purge im Volume, und eine nur-ASCII-Suche würde das nie sehen | mitigate | Suche in UTF-8 und UTF-32LE, Hilfstest gegen einen echten Test-Index mit Gegenprobe, Positivkontrolle während review, kein Treffer nach purge | `ci/hints.sh:42-44` (`canary_utf32le` baut das Muster aus den Codeeinheiten), `:56-69,106` (beide Kodierungen), `:213-225` (**Positivkontrolle in review**: findet die Suche den Kanarienwert im Index nicht, scheitert das Skript), `:269-292` (nach purge ist `work/<job>` weg und der Kanarienwert steht in keiner Datei ausserhalb gehaltener Aufträge); gefahren in Lauf 50150208009, alle zehn Beine success | CLOSED |
| T-03-40 | Info Disclosure | Hinweiszeilen tragen Text in oc_pii_job_hints | mitigate | DB-Prüfung in hints.sh (Wörter aus HintType, sonst Zahlen) plus bestehender Kanarienscan aller oc_pii_*-Zeilen | `ci/hints.sh:187-205` (je Auftrag mindestens eine Zeile; jede Zeile hat genau ein Wort neben Zahlen; jedes Wort muss in `HintType.php` stehen, sonst `fail`), `ci/canary.sh:11-19,97-116,233` (Dump aller `oc_pii_*`-Tabellen mit Positivkontrolle über den Volldump) | CLOSED |
| T-03-41 | Tampering | Kenntnisnahme im echten Aufbau umgangen | mitigate | 409 ohne Haken, 404 für Fremde, 202 erst danach, im deploy-harp-Lauf | `ci/hints.sh:235-244` (placeholder vor der Quittung 409 mit `hintsPending true`, `hints/seen` als bob 404, als alice 200, placeholder danach 202); unbedingt gefahren in `wf/deploy-harp.yml:457-458` (kein `if:`), Lauf 50150208009 auf 13a3e11, alle zehn abgefragten Beine success | CLOSED |
| T-03-48 | Repudiation | OCR im Produktweg nur in Containertests belegt | mitigate | Blockschrift-PDF ohne Pillow im echten Aufbau, Treffer im Index nur über OCR möglich; Lesbarkeit vorher in 03-14 (l_03_ocr_bitmap) als Tor | `ci/hints.sh:7,20-23,149,154,227` (`pdf_ocr_bitmap.pdf`, Erwartung `image_text_ocr`, Satz "the OCR of the real setup read the block letters"); der Runner hat kein Pillow, ausdrücklich vermerkt in `wf/deploy-harp.yml:450-452`; Tor `l_03_ocr_bitmap` auf **beiden** Architekturen grün (`found=true`, `edits=0`, 26 von 26 Boxen, `absent_before_ocr=true`), `AR:28` | CLOSED |
| T-03-42 | Info Disclosure | Bild trägt Dokumentinhalt | mitigate | expectNoCanary vor jedem Bild, gefälschtes Seitenbild ohne Inhalt, Hinweise tragen nur Wörter | `ci/playwright/review.spec.ts:119-121` (`expectNoCanary`), aufgerufen vor jedem Bild mit echtem Dokumentbezug: `:384,500,586,1062,1125,1243,1276,1310`; das Bild der Kopie wird durch die Bytesprüfung `:1134` gedeckt (`not.toContain(CANARY)` auf der ganzen Datei, **bevor** gerendert und fotografiert wird). Einschränkung siehe Hinweis 2 | CLOSED |
| T-03-43 | Repudiation | Ausweichkarte oder fehlendes Wort wird abgenommen | mitigate | translated()-Zusicherung je Zustand und je Wort, Vertragstor mit Selbsttest | `tests/test_playwright_contract.py:39` (Wortliste direkt aus `index.model.HintType`), `:448-459` (Zustand `hinweise-alle-woerter` muss jedes Wort über `translated()` zusichern, `toHaveCount(HINT_TYPES.length)`), `:402-419` (Ablehnungstexte je Zustand), `:424-437` (`translated` genau einmal definiert, jede Spezifikation importiert es); jede Regel ist eine Funktion mit eigener Selbstprobe an einer kaputten Kopie (`:31-32`); Anwendung `ci/playwright/review.spec.ts:467-494` | CLOSED |
| T-03-47 | Repudiation | Fläche abgenommen, die niemand gesehen hat | mitigate | Vertragstor aus 03-16 sichert Vollständigkeit, Vermerk mit Lauf-Nummer | `03-18-SUMMARY.md:86-90` (Vermerk) mit Datum 17.12.2026 und den Lauf-Nummern 50150208009 und 50150208156 auf 13a3e11, Zustandsliste `:42-45`; Rasterabdeckung als Tor `tests/test_playwright_contract.py:116-142,448-459`. Ein Zustand (`fehlgeschlagen-index_failed`) war lokal nicht herstellbar und bleibt als Handprüfung vermerkt (`03-18-SUMMARY.md:74-78`, `03-VERIFICATION.md` human_verification 4) | CLOSED |

---

## Accepted Risks Log

Die Owner-Entscheide stehen vollständig und wörtlich in `03-ACCEPTED-RISKS.md` (14 Einträge).
Keine Zeile des Registers trägt die Disposition `accept`; die Einträge sind **Restwirkungen
geminderter** Bedrohungen. Sammelwortlaut des Owners vom 17.12.2026: "alles wie empfohlen
umsetzen und pushen", je Eintrag steht dort, was damit angenommen wurde.

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-03-01 | T-03-09 | OCR-Zeichenboxen innerhalb eines Wortes sind eine Schätzung; die Lage ganzer Wörter ist gemessen | Owner | 17.12.2026 |
| AR-03-02 | T-03-13, T-03-14 | Teileliste und Vererbung nur gegen selbst geschriebenes XML belegt, bis der Leck-Zoo der Phase 4 prüft | Owner | 17.12.2026 |
| AR-03-03 | T-03-19 | Weisser Text über die Malreihenfolge statt über einen Pixelvergleich | Owner | 17.12.2026 |
| AR-03-04 | T-03-30, T-03-28 | Startaufschlag und Indexladen je OCR-Kind; Schnitt bleibt eine Seite je Kind, Folgeplan benannt | Owner | 17.12.2026 |
| AR-03-05 | T-03-35 | Hinweis `image_dropped` gemessen, aber bewusst nicht gebaut; Folgeplan mit DE/EN/FR | Owner | 17.12.2026 |
| AR-03-06 | T-03-16 | Rundweg XML-Spanne auf Vorschau-Stelle für DOCX/ODT bleibt bis Phase 7 eine Kandidatenliste | Owner | 17.12.2026 |
| AR-03-07 | T-03-32 | Grenztor prüft Importe, nicht jedes `open()`; zweite Linie im Code nachgezählt | Owner | 17.12.2026 |
| AR-03-08 | T-03-36, T-03-28 | **kein Restrisiko**: Gegenprobe stand auf der Kante, Ursache belegt, Prüfmuster behoben, auf beiden Architekturen grün | Owner-Auftrag "Ursache belegen und beheben, nicht annehmen" | GESCHLOSSEN 17.12.2026 (Lauf 50062550025) |
| AR-03-09 | T-03-44, T-03-28, T-03-26 | Grenzen des Index-Kinds: 1024 MiB, 510 s, NEED 640 MiB, aus Messung gesetzt | Owner ("a1", "a2", "a4") | 17.12.2026 |
| AR-03-10 | T-03-44, T-03-30 | Grenzen des OCR-Kinds: 1536 MiB, 120 s je Seite, NEED 832 MiB | Owner ("a3", "a4") | 17.12.2026 |
| AR-03-11 | T-03-28, T-03-44 | MAX_INDEX_BYTES bleibt 256 MiB, Kommentar auf den Messwert umgestellt | Owner ("b") | 17.12.2026 |
| AR-03-12 | T-03-12, T-03-28 | Binärträger werden als Text indexiert, die EMF-Bombe endet fail-closed als `index_failed`; Produktfix als Folgeplan | Owner ("Variante C") | 17.12.2026 |
| AR-03-13 | T-03-07 | Render-Wanduhr bleibt 60 s, Lücke für 300 bildreiche Seiten angenommen, billige Nachmessung im nächsten Lauf | Owner ("e") | 17.12.2026 |
| AR-03-14 | T-03-44 | Zwischenspeicher der Korpus-Wandlung prüft einen Treffer am Fingerabdruck; wöchentlicher Volllauf ohne Speicher | Owner-Auftrag "so bauen" | 17.12.2026 |

*Akzeptierte Risiken tauchen in späteren Audits nicht wieder auf, solange ihre Bedingung für
Neubewertung nicht eintritt. Für AR-03-02, AR-03-03 und AR-03-06 ist diese Bedingung an Phase 4
bzw. Phase 7 gebunden, für AR-03-04, AR-03-05, AR-03-12 und AR-03-13 an die Messung des jeweils
benannten Folgeplans.*

---

## Open Threats

Beide offenen Punkte blockieren den Phasenabschluss. Keiner ist ein Produktbefund am
Minderungsmechanismus selbst; beide sind fehlende Nachweise, die das Register ausdrücklich
verlangt.

| Threat ID | Category | Was fehlt | Gesucht in | Abhilfe |
|-----------|----------|-----------|-----------|---------|
| **T-03-45** | Repudiation | Die zugesagte Gegenmassnahme lautet "AR-03-NN mit Messwert und wörtlichem Owner-Entscheid". Zwei Restwirkungen haben **keinen** Entscheid: **O-03-01** (Text mit Render-Modus 3 innerhalb einer abgeschalteten Ebene bekommt nur `invisible_text`, nicht zusätzlich `hidden_layer`; der Prüfer bekommt einen Grund genannt statt beider) und **O-03-02** (die Regel ist strikt `size < TINY_PT` mit `TINY_PT = 1.0`, Word lässt 1 pt als kleinste Schriftgrösse zu, genau diese Grösse erzeugt deshalb keinen `tiny_text`). Beide hängen an T-03-19. Die Kopfzeile der Risikodatei sagt selbst: "Offene Entscheide blockieren den Phasenabschluss" | `03-ACCEPTED-RISKS.md:271-299` (beide als "Owner-Entscheid: OFFEN" geführt), Ursprung `deferred-items.md:13` und `03-07-SUMMARY.md:115`; Code: `src/index/pdf.py:126` (`size < TINY_PT`) und `src/index/model.py:23` (`TINY_PT = 1.0`); `03-VERIFICATION.md` führt beide als `human_verification` | Owner entscheidet beide Fragen im Wortlaut. Danach entweder ein Fix (mehrere Sichtbarkeitsbits geben mehrere Hinweisarten; `<=` oder höherer Wert für `tiny_text`) oder je ein vollwertiger AR-Eintrag mit Messwert. Danach `/gsd:secure-phase 3` erneut. Entscheidungsbedarf laut Prüfbericht: O-03-01 vor Phase 5, O-03-02 vor Phase 8 |
| **T-03-46** | Tampering | Die zugesagte Gegenmassnahme lautet "Prüfausgaben je SHA, **Freigabe je SHA**, Autor street1983nk". Autor und Prüfausgaben tragen. Für die Pushes nach `3d13f89` ist in keiner Phasendatei eine Freigabe festgehalten: `81cd9ce, b64e5c7, 125634d, 005c43a, 75e2ae9, 80c6c4e, 6bb9532, 4f2570e, e38a817, 05ebe59, 021ba8c, 13a3e11, c6777d9, e0b2763` liegen auf `origin/phase-03`, darunter **Produktcode** (`e38a817` und `021ba8c` ändern `php/src/ReviewPlaceholder.vue` und `php/css/review.css`, `c6777d9` fügt `ci/deploy-php.sh` hinzu). `03-18-SUMMARY.md` nennt nur die Owner-Freigabe "Sofort beheben" für die zwei Mängel, keine Push-Freigabe, und enthält das Wort "Push" sonst nicht | `03-17-SUMMARY.md:74,137,139` (vier Freigaben, wörtlich), `03-18-SUMMARY.md` (grep nach "Push", "gepusht", "Freigabe": nur Zeile 55), `.planning/STATE.md:30-31`; `git log 3d13f89..e0b2763` = 14 Commits | Owner bestätigt die Freigabe für den 03-18-Push im Wortlaut, und der Wortlaut wird je SHA in `03-18-SUMMARY.md` niedergeschrieben (Muster `03-17-SUMMARY.md:137`). Eine Freigabe, die nur in einer Sitzung fiel und nirgends steht, ist nach der Hausregel kein Beleg |

---

## Unregistered Flags

Die `## Threat Flags`-Abschnitte der SUMMARYs melden durchgehend "keine neue Angriffsfläche über
das Register hinaus" und verweisen auf die jeweils umgesetzten T-03-IDs. Es gibt keinen Flag, der
auf keine Threat-ID zeigt. Zwei Buchführungsbefunde ohne Blockerwirkung:

| Flag | Quelle | Beschreibung | Einordnung |
|------|--------|--------------|------------|
| `03-05-SUMMARY.md` hat gar keinen Abschnitt `## Threat Flags` | `03-05-SUMMARY.md` (einzige der 18 SUMMARYs ohne diesen Abschnitt) | Ausgerechnet der Plan, der die Index-Ablage einführt (T-03-08 bis T-03-10, Dokumenttext als Spalten auf der Platte), macht keine Aussage über neue Angriffsfläche | Kein offener Punkt am Produkt: die drei Bedrohungen sind oben einzeln am Code belegt (Deckel, Längen, 0600/0700, keine Schreibstelle ausserhalb des Ordners). Künftige SUMMARYs sollten den Abschnitt auch dann tragen, wenn die Antwort "keine" lautet |
| Lokaler Zweig heisst `main` und trägt die Phasenarbeit | `git rev-parse --abbrev-ref HEAD` = `main`; `git rev-list --count origin/main..HEAD` = 499; `origin/phase-03` = e0b2763 ist Vorfahr von HEAD | Die Arbeit der Phase 3 liegt lokal auf einem Zweig namens `main`, der 499 Commits vor `origin/main` liegt. Ein schlichtes `git push` auf diesem Zweig zielt auf `origin/main` und würde 499 Commits ohne Freigabe veröffentlichen, also genau das, wogegen T-03-46 schützt | Keine Änderung am Produkt nötig, aber vor dem nächsten Push prüfen: `git push origin HEAD:phase-03` statt `git push`. Als Beobachtung vermerkt, nicht als Blocker gewertet |

---

## Hinweise ohne Blockerwirkung

1. **T-03-04, Teil "IGNORECASE per grep":** Das Quelltor `tests/test_index_pdf.py:486-493` verbietet
   `search_for`, `TEXT_DEHYPHENATE` und `set_layer(`, aber **nicht** `IGNORECASE`. Die geschützte
   Eigenschaft selbst ist belegt: `grep -rn "IGNORECASE" src/pii_redaction_backend/index/` findet
   0 Treffer, der Vergleich läuft über `casefold_view` (`src/index/normalize.py:99-107`), das eine
   eigene Abbildung trägt, weil Casefold die Länge ändern kann. Es fehlt nur die Regel, die eine
   künftige Zeile abfinge. Vorschlag: `IGNORECASE` in die verbotene Liste des Tors aufnehmen.
2. **T-03-42, Teil "vor jedem Bild":** `expectNoCanary` steht vor neun Bildern, nicht vor allen
   siebenundzwanzig `screenshot(...)`-Aufrufen. Nachgeprüft: die ungedeckten Aufnahmen zeigen
   gefälschte Zustände ohne Seitenbild und ohne Dokumentbezug (`ci/playwright/review.spec.ts:1030,
   1038,1103,1119,1152,1180,1199,1327`), das Bild der echten Kopie ist über die Bytesprüfung
   `:1134` gedeckt. Es gibt jedoch **kein Tor**, das die Zusage erzwingt; ein künftiges Bild eines
   echten Dokuments könnte ohne Prüfung hinzukommen. Vorschlag: Regel in
   `tests/test_playwright_contract.py`, die für jeden Zustand mit echtem Dokument den Aufruf
   verlangt (Muster: die vorhandenen `*_problems`-Funktionen mit Selbstprobe).
3. **`03-MEASUREMENTS.json` steht nicht auf der Zweigspitze:** Die Datei trägt Lauf 49851687229
   (SHA 5879d13) plus `l_03_capped_recheck` aus 50062550025 (SHA 31025a4). Die gesetzten
   Profilwerte sind erst danach entstanden; auf 13a3e11 sind sie nur durch den grünen Lauf
   50150208156 belegt, nicht durch eine nachgezogene Messdatei. Für die Belegkette der Grenzen
   reicht das (die Tore in `tests/test_jail_profiles.py` vergleichen Zahl, Rundung und Kommentar
   gegen dieselben Messwerte), die Datei sollte aber beim nächsten Lauf nachgezogen werden.
4. **`tests/test_container_oom_corner.py:95` führt `CLOSED_REASONS` ohne `failed/index_failed`,**
   obwohl das Modul den echten Produktweg fährt und Phase 3 die Index-Stufe hinter die Vorschau
   gesetzt hat. Heute kein Fehler, weil alle vier Ecken schon in der Vorschau enden; die
   Unerreichbarkeit ist aber eine Annahme und kein Tor. In `deferred-items.md` selbst gemeldet,
   Code unverändert. Kein Schutzthema dieser Phase, aber ein Weg zu einem falsch grünen Test.
5. **Kein Tor, das jede Arbeit der `profile_works`-Liste gegen die Argumentprüfung ihres Kindes
   hält** (`03-VERIFICATION.md` warnings): Die veraltete Renderarbeit aus 03-04 fiel erst dreizehn
   Pläne später auf und riss drei Tests mit. Vorschlag steht in `deferred-items.md`.
6. **`ci/seed.sh:69` hat weiter keine Warteschleife auf den Teamordner;** der in 03-15 einmal
   gesehene MKCOL-409-Wettlauf wurde in 03-17 und 03-18 weder beobachtet noch entschärft.
   Testaufbau, kein Produktweg.
7. **Handprüfung 1 aus `03-VERIFICATION.md` ist seit dem 18.12.2026 erledigt** (Commit bcb23d3):
   die Vollseitenbilder der Flächen admin und Dateien sind am Artefakt des Laufs 50150208009
   nachgesehen, nichts von unserem Inhalt fehlt; angeschnitten ist nur Nextclouds eigene
   Navigationsliste. Kein Schutzthema, hier nur der Vollständigkeit halber.
8. **Phase 8 bleibt vorgemerkt** (Auditor-Hinweis aus Phase 2, in `03-CONTEXT.md` übernommen): das
   echte Erkennungskind muss `offline.configure()` aufrufen und nur aus absoluten Pfaden laden;
   `SAFE_ENV` trägt HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE nicht.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-18 | 48 | 46 | 2 | gsd-security-auditor (secure-phase 3, Register aus der Planungszeit, HEAD bcb23d3) |

---

## Sign-Off

- [x] Jede Bedrohung hat eine Disposition (48 mal mitigate, 0 accept, 0 transfer)
- [x] Restwirkungen in `03-ACCEPTED-RISKS.md` mit Messwert und wörtlichem Owner-Entscheid (14 Einträge)
- [ ] `threats_open: 0` bestätigt (offen: T-03-45 und T-03-46)
- [ ] `status: verified` im Frontmatter (bleibt `blocked`, bis beide Punkte geschlossen sind)

**Approval:** nicht erteilt. 46 von 48 Bedrohungen sind am Code, am Messwert oder am wörtlichen
Owner-Entscheid belegt; die Schutzmechanismen der Phase selbst (Jail der beiden neuen Kinder,
geschlossene Hinweisliste in drei Stufen, eine einzige Flächenfunktion, Löschung im Fehlerpfad,
Volumensuche in zwei Kodierungen) sind vollständig vorhanden und wirken nachweislich. Offen sind
zwei zugesagte **Nachweise**: zwei Owner-Entscheide zu Restwirkungen von T-03-19 (T-03-45) und die
niedergeschriebene Push-Freigabe je SHA für die Commits der Runde 03-18 (T-03-46). Beide
blockieren den Phasenabschluss nach den Regeln dieses Projekts und sind ohne Code-Änderung zu
schliessen.


---

## Nachtrag vom 18.12.2026: die beiden offenen Bedrohungen sind geschlossen

Dieser Abschnitt wurde nach dem Bericht von der Hauptsitzung angefuegt, damit der Prueftext selbst
unveraendert bleibt.

**T-03-46 (Push ohne Freigabe) GESCHLOSSEN.** Die vermisste Freigabe der vierzehn Commits
`3d13f89..e0b2763` steht jetzt woertlich in `03-18-SUMMARY.md`, Abschnitt "Push-Freigaben dieses
Plans": Auswahl "Jetzt pushen" fuer 13a3e11 (17.12.2026) und Wortlaut "Go" fuer e0b2763
(18.12.2026), je mit dem SHA, den die Freigabe deckt, und dem Vermerk, dass sie keinen Merge nach
`main` einschliesst. Commit ba8a3d8.

**T-03-45 (Restwirkung ohne Entscheid) GESCHLOSSEN.** Der Owner hat beide Entscheide am 18.12.2026
erteilt, sie stehen woertlich in `03-ACCEPTED-RISKS.md` bei O-03-01 und O-03-02. Beide sind nicht
angenommen, sondern umgesetzt:
- O-03-02: die Grenze fuer winzigen Text schliesst genau 1 pt ein (`index/pdf.py:137`,
  `index/office_display.py:406` und `:574`); RED 0e211b2, GREEN 2893c92, mit Gegenprobe 1,01 pt.
- O-03-01: ein Zeichen traegt jetzt jedes zutreffende Sichtbarkeitsbit. Die Hinweisschicht war nicht
  die Ursache, sie laeuft schon je Bit; dem Zeichen fehlte `HIDDEN_LAYER` ganz, weil MuPDF Text mit
  Render-Modus 3 ueber `fz_ignore_text` malt und die Ebene dabei nicht fragt. RED e2bee3d,
  GREEN 71ea405, vier Faelle samt zweier Gegenproben. Kein neues Hinweiswort und kein neuer
  HintType-Wert; die Grenze dieser Umsetzung steht als AR-03-15.

Vollsuite nach beiden Fixes: 3224 passed, 217 skipped. ruff, ruff format, pyright und vulture gruen.
