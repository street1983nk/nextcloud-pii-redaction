---
phase: 03-positionsindex-und-dokumentmodell
plan: 06
subsystem: index
tags: [docx, odt, lxml, anchors, hints, tdd, DOC-01, DOC-03]
requires:
  - phase: 03-01
    provides: ci/make_index_fixtures.py (DOCX/ODT als rohes XML, OFFICE_PARTS), tests/index_markers.py (MARKERS, CLASS_HINTS, COUNTERPARTS)
  - phase: 03-02
    provides: model.py (Anchor, Hint, HintType)
provides:
  - "office.py: office_units(path, fmt) -> OfficeResult (fmt, units, parts, hints, trees), XmlUnit (part, chars, anchors, elements)"
  - "office.py: office_hints(result), element_table(root), path_namespaces(root), short_name(name), PART_READ_LIMIT, TOTAL_READ_LIMIT"
affects: [03-07, 03-11, 03-13]
tech-stack:
  added: []
  patterns:
    - "Tiefendurchlauf in Dokumentreihenfolge: Attribute der Textattributliste, .text, Kinder, .tail des Kindes; Anker (Teil, getpath, Slot, Offset)"
    - "Namensraum-Kurzschlüssel (w, text, a, ...) gemeinsam für transitional und strict OOXML"
    - "Fremde Namensräume (customXml-Daten, unbekannte Teile): jeder Attributwert in den Strom"
key-files:
  created:
    - backend/src/pii_redaction_backend/index/office.py
    - backend/tests/test_index_office.py
  modified: []
key-decisions:
  - "Anker auf das ORIGINAL (Plan-Festlegung); jede XML-Lesung über parse_part, Deckel je Teil = XML_MAX_PART_BYTES, gesamt = ZIP_MAX_TOTAL_BYTES; Verstoß, DOCTYPE, Namenskollision, kaputtes Paket = ValueError ohne Inhalt"
  - "XmlUnit.elements = Position in element_table(root) = list(root.iter()); für tail-Zeichen das ELTERNelement (es entscheidet über die Sichtbarkeit), Anker bleibt auf dem Kind"
  - "Synthetische Zeichen und Zeilengrenzen mit offset None (gespeichert -1); Absätze (w:p, text:p, text:h, a:p) enden immer in \\n, Blockelemente fremder Namensräume sowie w:del, w:moveFrom, w:instrText bekommen Grenzen nur bei Bedarf"
  - "Als XML gelesen werden .xml, .rels, .vml, .rdf und jeder Teil, dessen erste Bytes Markup sind; ein solcher Teil, der nicht parst, beendet den Lauf (fail closed)"
  - "Eigene Einheiten: mc:Choice, mc:Fallback, w:txbxContent, draw:text-box (Textfelder), office:annotation (Kommentare), text:note (Fuß-/Endnoten), style:header*/footer* (Kopf/Fuß); keine zweite Teilung innerhalb einer Teilung"
  - "document_properties zählt Person- und Freitextfelder: über die Planliste hinaus auch title, subject, description, keywords, category (core und meta.xml) und HyperlinkBase; nur Application/generator löst nichts aus"
  - "hidden_part zählt Teile als Menge (Glossar, customXml/item*.xml, Diagramme mit Cache, SmartArt-drawing, Vorschaubilder, Teile ohne Beziehung außer Kopf/Fuß, ODT-Teile außerhalb des Manifests) plus docVar und attachedTemplate; Vorschaubilder immer, weil sie nie angezeigt werden und die Schwärzung sie entfernen muss"
  - "CLASS_HINTS bestätigt: sdt alias/tag und ODF-Feldwerte (office:*-value an text:-Elementen) als field_code; bedingter Text: nur der falsche Zweig als hidden_text, umgesetzt in 03-07 (hier kein field_code für text:string-value*)"
requirements-completed: []
duration: ca. 60 min
completed: 2026-12-16
---

# Phase 3 Plan 06: DOCX/ODT-Textstrom mit Anker auf das Original Summary

**office_units liest jedes Teil des Originalpakets über parse_part mit Zähler, baut einen Textstrom mit Anker (Teil, getpath, text|tail|@Attribut, Offset) je Zeichen in der Lesereihenfolge Hauptteil, Kopf/Fuß, Noten, Kommentare, Textfelder, Rest, und meldet Kommentare, Änderungen, Eigenschaften, eingebettete Objekte, Alternativtext, Feldcodes und nie angezeigte Teile als inhaltsfreie Hinweise.**

## Performance

- **Duration:** ca. 60 min
- **Completed:** 2026-12-16
- **Tasks:** 2 (je TDD: RED, GREEN)
- **Files:** 2 neu

## Accomplishments

- `office_units(path, fmt)`: jedes ZIP-Mitglied in `parts`, jedes XML-Teil (Endung oder erkanntes Markup) mit Zähler gelesen und in `trees`; Binärteile nur gelistet. Normalisierte Namen (`zipcheck.normalized_name`) verhindern Kollisionen.
- Anker je Zeichen, Rundweg über alle 46 Office-Fixtures belegt (über 5000 aufgelöste Anker), Elementbezug je Zeichen für 03-07.
- Attribut-Slots für Feldcodes (`w:instr`), Alternativtext (`descr`, `title`, `alt`), Steuerelemente (`w:alias`/`w:tag`), Dokumentvariablen, Autoren (`w:author`, `w15:author`), ODF-Werte (`text:string-value*`, `office:string-value`, Datum/Zeit), Hyperlinkziele und externe Beziehungsziele.
- `office_hints`: ein Hinweis je Wort, `count` = Zahl der Fundstellen, `page`/`rect` immer None.

## Task Commits

1. **Task 1 RED:** `cce53e1` test(03-06): failing tests for the office text stream with anchors on the original
2. **Task 1 GREEN:** `4b7b780` feat(03-06): office text stream with anchors on the original over every part
3. **Task 2 RED:** `5bd9353` test(03-06): failing tests for the office metadata and part hints
4. **Task 2 GREEN:** `b0d07da` feat(03-06): office hints for comments, changes, properties, objects, alt text, fields, hidden parts

Kein REFACTOR-Commit nötig.

## Verification

- `pytest -q tests/test_index_office.py`: 30 passed.
- Voller Lauf `uv run pytest -q`: 2710 passed, 193 skipped, Exit 0 (Ausgabe in Datei, Kanarienwert 0 Treffer in der Ausgabe).
- ruff check und ruff format --check (Vollsatz): grün; pyright latest (gesamt): 0 Fehler; vulture: grün.
- Gegenprobe ohne das Muster der Umsetzung: der Rundweg löst jeden Anker per XPath auf einem neu geparsten Baum mit einer Präfixtabelle aus den start-ns-Ereignissen von `xml.etree` auf (nicht über den Durchlauf); die Abdeckung zählt alle `.text`/`.tail` je Teil mit `xml.etree.ElementTree` und vergleicht mit den verankerten Textzeichen; die erwarteten Hinweiswörter kommen aus CLASS_HINTS (03-01), nicht aus office.py.
- Mutationsproben: tail-Offset um 1 verschoben, Rundweg-Test fällt; `ep:Application` als personenbezogen geführt, drei Hinweistests fallen (Gegenstück docx_props_neutral). Nach Wiederherstellung alle grün.
- Akzeptanz-Greps: `XMLParser(` in office.py 0, `parse_part|make_parser` vorhanden (Test prüft beides).
- Kanarienwert: Testmeldungen nennen Markierungen nur über `fingerprint()`, Wahrheitswert vor dem assert berechnet.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Fehlende Funktion] Feld `fmt` in OfficeResult und öffentliche Hilfen**
- **Found during:** Task 2
- **Issue:** `office_hints(result)` braucht das Format (Kommentar- und Änderungsregeln unterscheiden sich), 03-07 braucht die Elementtabelle.
- **Fix:** `OfficeResult.fmt`; `element_table(root)` statt eigener Tabelle im Ergebnis (Reihenfolge = `root.iter()`); `path_namespaces(root)` prüft, dass kein Präfix an zwei Namensräume gebunden ist (sonst wären getpath-Pfade mehrdeutig, ValueError).
- **Commit:** `4b7b780`, `b0d07da`

**2. [Rule 2 - Leckrate 0] Attributliste über Pattern 3 hinaus**
- **Found during:** Task 1
- **Issue:** Die Markierungen von docx_people (`w15:author`, `w15:userId`), docx_doc_var (`w:val`) und docx_sdt stehen nur in Attributen, die Pattern 3 nicht nennt; Daten in customXml können in beliebigen Attributen stehen.
- **Fix:** Liste erweitert (siehe Accomplishments), und in fremden Namensräumen geht jeder Attributwert in den Strom.
- **Commit:** `4b7b780`

**3. [Rule 2 - Leckrate 0] Weitere Eigenschaftsfelder in document_properties**
- **Found during:** Task 2
- **Issue:** title, subject, description, keywords, category sind Freitext einer Person und tragen oft Namen oder Aktenzeichen.
- **Fix:** mitgezählt; Gegenstück (nur Application/generator) bleibt ohne Hinweis.
- **Commit:** `b0d07da`

**4. [Rule 1 - Testfehler] Zwei eigene Tests korrigiert**
- Schwelle "mindestens 70 Markierungen" war falsch gezählt (50 Office-Markierungen stehen in XML-Teilen, drei in Bild/OLE); die ODT-Reihenfolgeprüfung zählte die zweite Kopfzeile fälschlich als Restteil. Beide vor dem GREEN-Commit berichtigt; zwei PT018-Asserts des RED-Commits im GREEN-Commit aufgeteilt.

## Known Stubs

Keine. `hints=[]` im Zwischenschritt wird in `office_units` immer durch `office_hints` ersetzt.

## Notes for later plans

- Annahme A1 (Teileliste vollständig) bleibt Annahme; Gegenprobe ist der Leck-Zoo aus Phase 4 mit echten Word- und LibreOffice-Dateien.
- Speicher: je Zeichen ein `Anchor`-Objekt (Planvorgabe `list[Anchor]`); bei 300 Seiten sind das grob eine Million Objekte. Die Profilmessung des Index-Kindes (03-11) muss das tragen oder auf Spalten umstellen.
- Phase 7 löst Pfade mit `path_namespaces(root)` als Präfixtabelle auf.
- Kopf-/Fußteile ohne Referenz meldet 03-07 (unused_header_footer); hidden_part nimmt sie bewusst aus.

## Threat Flags

Keine neue Angriffsfläche über das Threat-Register hinaus (T-03-11 bis T-03-13 umgesetzt: nur parse_part, Deckel je Teil und gesamt, unbekannte XML-Teile gelesen statt übersprungen).

## Self-Check: PASSED

- Dateien vorhanden: office.py, test_index_office.py
- Commits vorhanden: cce53e1, 4b7b780, 5bd9353, b0d07da
