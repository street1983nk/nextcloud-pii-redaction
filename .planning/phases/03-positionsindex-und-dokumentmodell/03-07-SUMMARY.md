---
phase: 03-positionsindex-und-dokumentmodell
plan: 07
subsystem: index
tags: [docx, odt, display-rules, style-chain, candidates, tdd, DOC-01, DOC-03]
requires:
  - phase: 03-02
    provides: model.py (Visibility, HintType, Hint, TINY_PT, MAX_HINT_COUNT)
  - phase: 03-03
    provides: normalize.py (Stream, join_units, normalize, casefold_view, raw_span)
  - phase: 03-06
    provides: office.py (OfficeResult.trees, XmlUnit.elements, element_table, Absatzgrenzen)
provides:
  - "office_display.py: resolve_visibility(result) -> DisplayResult(bits: list[array 'H'], hints, style_cycles)"
  - "candidates.py: candidates(xml_units, preview_stream) -> CandidateSet; write_candidates(dir, cs) -> index/candidates.json"
affects: [03-11, 03-13, 07]
tech-stack:
  added: []
  patterns:
    - "Stilkette mit Memo je Stilschlüssel und Besuchsmenge (_Chain): jede Kette einmal, Zyklen gezählt, beliebige Tiefe linear"
    - "Sichtbarkeit je Element (Memo nach Position in element_table), Zeichen erben sie über XmlUnit.elements"
    - "Hinweiszählung je Träger (DOCX: Lauf, ODT: Span/Absatz/Feld), nur Zeichen mit Inhalt"
    - "Kandidatensuche in eigenen Sichten (Leerraum zusammengefasst, Zeilenend-Trennstrich verbunden) mit Karte zurück auf den Strom; der Index bleibt unverändert"
key-files:
  created:
    - backend/src/pii_redaction_backend/index/office_display.py
    - backend/src/pii_redaction_backend/index/candidates.py
    - backend/tests/test_index_office_display.py
    - backend/tests/test_index_candidates.py
  modified:
    - ci/make_index_fixtures.py
key-decisions:
  - "DOCX-Kette (höchste zuerst): Lauf-rPr, rStyle, pStyle bzw. Standard-Absatzstil, Tabellenstil, docDefaults; jede Stufe mit basedOn. Toggles (vanish, specVanish, webHidden) als Überschreibung gelesen statt XOR: kann nur mehr melden, nie weniger"
  - "Zyklus in basedOn: endet, wird in style_cycles gezählt, verbirgt selbst nichts; die Eigenschaften seiner Glieder zählen weiter (ein vanish im Zyklus bleibt verborgen, Leckrate 0)"
  - "Kopf/Fuß DOCX: Referenzen erben von der vorigen sectPr; first nur mit titlePg derselben Sektion, even nur mit evenAndOddHeaders (val off zählt als aus), Teil ohne Referenz nie angezeigt; Zählung = nicht angezeigte Teile"
  - "ODT: text:display none UND condition verbergen (condition zeigt nur unter Bedingung); hidden-text, hidden-paragraph und Abschnitte verbergen außer bei text:is-hidden false; bedingter Text: nur das Attribut des nicht gewählten Zweigs (text:current-value), ohne current-value beide Attribute"
  - "ODT-Master-Pages: benutzt sind Standard, die erste, jede per style:master-page-name genannte und ihre next-style-name-Folge; Kopf/Fuß einer unbenutzten Master-Page = unused_header_footer"
  - "Weiß = alle drei Kanäle >= 0xF0 auf hellem Hintergrund (Laufschattierung, Hervorhebung, Absatzschattierung, Zellschattierung, Seitenfarbe; ODT Text- und Absatzhintergrund); winzig = unter TINY_PT (F1, strikt)"
  - "Kandidaten: Güte 1.0 = gleicher normalisierter Text bis auf Leerraum (Zeilenumbruch der Vorschau ist Umbruch, kein Inhalt); 0.9 = nur in der Sicht mit verbundenem Zeilenend-Trennstrich (vor Kleinbuchstabe entfernt, sonst behalten); Überlappung mit 1.0 fällt weg"
  - "Grenzen der Liste: unter 4 normalisierten Zeichen too_short, über MAX_CANDIDATES (1200) Treffer ambiguous ohne Kandidaten; Datei nur Zahlen, O_EXCL, 0600, Deckel 64 MiB"
requirements-completed: []
duration: ca. 55 min
completed: 2026-12-16
---

# Phase 3 Plan 07: DOCX/ODT-Anzeigeregeln und Vorschau-Kandidaten Summary

**resolve_visibility setzt je Zeichen HIDDEN_STYLE, NOT_DISPLAYED_PART, WHITE und TINY aus der aufgelösten Stilkette (DOCX bis docDefaults, ODT automatische und benannte Stile) und den Kopf-/Fußregeln je Sektion bzw. Master-Page; candidates() legt je XML-Absatz 0 bis n Vorschau-Spannen mit Güte als reines Zahlenmaterial für Phase 7 ab.**

## Performance

- **Duration:** ca. 55 min
- **Completed:** 2026-12-16
- **Tasks:** 2 (je TDD: RED, GREEN)
- **Files:** 4 neu, 1 geändert

## Accomplishments

- `office_display.resolve_visibility(result)`: liest nur `result.trees` (kein zweites Parsen, Test prüft den Quelltext), Bitwort je Zeichen als `array('H')` wie die vis-Spalte des Speichers, Hinweise hidden_text, unused_header_footer, white_text, tiny_text mit Anzahl, ohne Seite, Rechteck oder Text.
- Jeder Vererbungsweg einzeln belegt: direkt, rStyle, pStyle mit basedOn, docDefaults, zusätzlich Tabellenstil, specVanish und webHidden; direktes `vanish val=0` schlägt einen verbergenden Zeichenstil.
- Zyklus A, B, C endet mit style_cycles 1 und ohne Hinweis; eine Kette mit 20.000 Stilen wird in Sekundenbruchteilen aufgelöst.
- Kopf/Fuß DOCX mit Erbfolge über Sektionen (first-Kopf aus Sektion 1 wird durch titlePg in Sektion 2 angezeigt), Gegenstücke titlePg, evenAndOddHeaders und default ohne Hinweis.
- ODT: hidden-text, hidden-paragraph, Abschnitt display none, Absatz- und Zeichenstil display none, benannter Elternstil, bedingter Text (beide Richtungen von current-value), header display false, unbenutzte Master-Page; header-first und footer-left bleiben ohne Hinweis.
- `candidates.candidates(xml_units, preview_stream)` und `write_candidates(dir, cs)`; Mehrfachtreffer bleiben alle erhalten, Spannen über eine Seitengrenze tragen erste und letzte Vorschau-Einheit.

## Task Commits

1. **Task 1 RED:** `e8f7cd4` test(03-07): failing tests for the office display rules
2. **Task 1 GREEN:** `afab323` feat(03-07): office display rules with style inheritance
3. **Task 2 RED:** `10d18c9` test(03-07): failing tests for the preview candidate list
4. **Task 2 GREEN:** `fd5474e` feat(03-07): candidate list from XML paragraphs to preview spans, prepared for phase 7

Kein REFACTOR-Commit nötig.

## Verification

- `pytest -q tests/test_index_office_display.py tests/test_index_candidates.py`: 52 passed.
- Voller Lauf `uv run pytest -q`: 2772 passed, 193 skipped, Exit 0 (Ausgabe in Datei, echter Exit-Code, Kanarienwert 0 Treffer in der Ausgabe).
- ruff check und ruff format --check (Vollsatz, --no-cache): grün; pyright latest auf `src/pii_redaction_backend/index` und beiden Testmodulen: 0 Fehler; vulture: grün.
- Gegenprobe ohne das Muster der Umsetzung: erwartete Klassen aus CLASS_HINTS und COUNTERPARTS (03-01), Markierungszeichen per einfacher Zeichenkettensuche im Einheitentext statt über die Stilauflösung; Kandidatenspannen gegen den rohen Vorschautext mit `re.sub` und `casefold` geprüft, nicht mit den Sichten von candidates.py.
- Mutationsproben: basedOn abgeschaltet (7 Tests fallen), titlePg ignoriert (4 fallen), nur erster Treffer je Absatz (3 fallen), Trennstrich auch vor Großbuchstaben entfernt (2 fallen). Nach Wiederherstellung alle grün.
- Akzeptanz-Greps: `basedOn` und `trees` in office_display.py vorhanden, `parse_part|XMLParser(|fromstring|zipfile|lxml` 0; `Phase 7` in candidates.py 2.
- Kanarienwert: Testmeldungen nennen Markierungen nur über `fingerprint()`, Wahrheitswert vor dem assert berechnet; die Kandidatentests nutzen erfundene Texte ohne Kanarienwert.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Fixture-Fehler] docx_tiny lag genau auf der Schwelle**
- **Found during:** Task 1
- **Issue:** Die Fixture setzte `w:sz=2` = 1 pt; die freigegebene Regel F1 zählt nur Größen **unter** 1 pt. Der Fall hätte nur mit `<=` gegriffen, also gegen die Owner-Antwort.
- **Fix:** Fixture auf `w:sz=1` (0,5 pt, wie pdf_tiny), Generator-Docstring angepasst; ein eigener Test belegt die Grenze (0,5 pt Hinweis, 1 pt keiner).
- **Files modified:** ci/make_index_fixtures.py
- **Commit:** `e8f7cd4`

**2. [Rule 1 - Bug] fo-Attribute ohne Kurzschlüssel**
- **Found during:** Task 1 GREEN
- **Issue:** `office.NAMESPACES` kennt `fo:` nicht, `short_name` lieferte `?:color`; ODT-Farbe, -Größe und -Hintergrund wären nie gelesen worden.
- **Fix:** fo-Attribute in office_display.py über den Clark-Namen gelesen (office.py bleibt unverändert, da außerhalb dieses Plans).
- **Commit:** `afab323`

**3. [Rule 2 - Leckrate 0] Über die Planliste hinaus**
- Tabellenstil als Kettenstufe, Hervorhebung und Zellschattierung als Hintergrund, Erbfolge der Kopf/Fuß-Referenzen über Sektionen, unbenutzte ODT-Master-Pages, `text:display="condition"` als verborgen, Grenze `ambiguous` gegen eine unbeschränkte Kandidatenliste.
- **Commit:** `afab323`, `fd5474e`

**4. [Rule 1 - Testfehler] Eigene Tests korrigiert**
- PDF-Klassen von CLASS_HINTS im Display-Test nicht ausgefiltert (StopIteration); Vorschau-Umbruch im Kandidatentest mitten im Wort statt an einer Wortgrenze; ein wörtliches geschütztes Leerzeichen im RED-Commit (RUF001) als Escape geschrieben. Alle im jeweiligen GREEN-Commit berichtigt.

## Known Stubs

Keine. Die Kandidatenliste ist bewusst nur Material (Deferred, Festlegung Phase 7); kein Nutzer sieht sie in Phase 3.

## Notes for later plans

- **Owner-Frage (Leckrate):** Word lässt in der Oberfläche als kleinste Schriftgröße 1 pt zu. Mit der strikten Regel F1 ("unter 1 pt") erzeugt 1-pt-Text in DOCX keinen tiny_text-Hinweis. Die Schwelle bleibt wie freigegeben; ob `<=` oder ein höherer Wert gewünscht ist, entscheidet der Owner.
- 03-11 (Index-Kind) führt `office_hints` und `resolve_visibility(...).hints` zusammen (Wörter überschneiden sich nicht) und schreibt die Bits in die vis-Spalte; `write_candidates` schreibt in den Indexordner, `xml_units` sind die Einheitentexte in der Reihenfolge von `OfficeResult.units` (Einheitennummer = Position in dieser Liste, nicht die Store-uid).
- Laufzeit der Kandidatensuche: je Absatz ein `str.find` über den ganzen Vorschau-Strom; bei 300 Seiten im Profil von 03-11 mitmessen.
- Annahmen A2 und A3 bleiben Annahmen: alle Fixtures sind von uns geschriebenes XML. Der Leck-Zoo aus Phase 4 mit Word- und LibreOffice-Dateien ist der spätere Beleg (Toggle-XOR, Seitenhintergrund im Druck, theme-Farben `w:themeColor` und ODT-Seitenhintergrund sind nicht ausgewertet).
- Bedingter Text ohne `text:current-value` meldet beide Attributzweige als verborgen (der angezeigte Wert steht zusätzlich als Elementtext im Strom).

## Threat Flags

Keine neue Angriffsfläche über das Threat-Register hinaus. T-03-14 (vier Ebenen je Fixture, A3 hier dokumentiert), T-03-15 (Memo plus Besuchsmenge, Zyklus- und Tiefentest), T-03-16 (nur Zahlen im Index, Mehrfachkandidaten, Verweis auf Phase 7) umgesetzt.

## Self-Check: PASSED

- Dateien vorhanden: office_display.py, candidates.py, test_index_office_display.py, test_index_candidates.py
- Commits vorhanden: e8f7cd4, afab323, 10d18c9, fd5474e
