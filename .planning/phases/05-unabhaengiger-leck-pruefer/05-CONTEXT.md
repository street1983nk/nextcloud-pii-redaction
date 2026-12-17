# Phase 5: Unabhängiger Leck-Prüfer - Context

**Gathered:** 2026-12-17
**Status:** Ready for planning
**Source:** /gsd:discuss-phase 5 (Owner-Entscheide zu den sieben offenen Fragen der RESEARCH.md)

<domain>
## Phase Boundary

Phase 5 liefert den eigenständigen Leck-Prüfer: ein Paket `leakcheck/`, das keinen Code und keine Bibliothek mit Erkennung, Dokumentmodell oder Schwärzung teilt (PyMuPDF gesperrt), jede Ausgabe über mehrere unabhängige Wege gegen die verbotenen Werte prüft und bei jedem Fund die Ausgabe verhindert. Kalibrierung gegen den Leck-Zoo aus Phase 4 und das Mutationstor in CI gehören dazu. Die Schwärzung selbst entsteht erst in Phase 6 und 7.

</domain>

<decisions>
## Implementation Decisions

### Prüfumfang: PDF und Office (Q1)
- **D-05-01 (Owner 17.12.2026):** Phase 5 baut beide Wege fertig, PDF und DOCX/ODT, einschließlich Rohsuche im ZIP und LibreOffice-Textexport. Begründung: Phase 7 verlangt in Erfolgskriterium 1 null Funde in Office-Datei UND Ausgabe-PDF; ein erst dort gebauter Office-Prüfer wäre nie am Leck-Zoo kalibriert worden und widerspräche der Regel "Prüfer vor Schwärzung".

### Abgelehnte gleiche Werte: Positions-Erlaubnis (Q2, Roadmap-Rechercheflagge)
- **D-05-02 (Owner 17.12.2026):** Der Prüfauftrag führt Vorkommen, nicht Werte. Ein Mensch darf einzelne Vorkommen eines Wertes stehen lassen, während dasselbe Wort anderswo geschwärzt wird. Regel: ist die Ablehnungsliste eines Wertes leer, ist jeder Treffer ein Leck. Sonst gilt je Schicht: in Schichten mit Positionen ist ein Treffer nur erlaubt, wenn sein Rechteck ein abgelehntes Rechteck auf derselben Seite überlappt (Toleranz am Zoo kalibrieren); in Schichten ohne Positionen darf die Trefferzahl die Zahl der abgelehnten Vorkommen nicht übersteigen. Kurze Werte (normalisiert unter 6 Zeichen oder rein numerisch unter 8 Ziffern) zählen im Seitentext nur an Schwärzungsflächen und nur exakt, ohne unscharfen Abgleich. In nicht sichtbaren Lagen (Metadaten, XMP, Anhänge, Altrevision, ObjStm ohne Seitenbezug, Annotation, Formularwert) zählt jeder Treffer, auch kurzer.

### OCR-Abdeckung der Prüfung (Q3)
- **D-05-03 (Owner 17.12.2026):** Erst messen, dann entscheiden. Eigene Messwelle auf amd64 und arm64 im Plan; die Abdeckung wird nicht still gekürzt. Ergibt die Messung eine untragbare Wartezeit, legt der Owner die Kürzung ausdrücklich fest. Bis dahin gilt volle Abdeckung als Arbeitsannahme.

### PDFium als Fremdbinärdatei (Q5)
- **D-05-04 (Owner 17.12.2026):** pypdfium2 ist freigegeben, mit Sicherungen: Version exakt gepinnt, sha256 des Rades in uv.lock, Fassung (PDFIUM_INFO, gemessen 159.0.8149.0) zur Laufzeit ins Protokoll wie die LibreOffice-Version, und das Prüfer-Kind läuft im Jail mit deny_connect und Landlock. Ohne PDFium gäbe es keine dritte, von MuPDF unabhängige Engine.

### Zweite OCR-Maschine (Q4)
- **D-05-05 (Owner 17.12.2026):** rapidocr nur als Rückfallweg im Plan vormerken, nicht vorab bauen. Erst zeigt der Zoo-Recall, ob Tesseract jede Leckklasse zu 100 Prozent findet; bleibt er darunter, kommt die Frage mit Messwerten erneut zum Owner.

### Diagnose-Hash eines Fundes (Q6)
- **D-05-06 (Owner 17.12.2026):** Der Digest steht nur zur Laufzeit im container-internen Prüfergebnis, nie im Protokoll-PDF, nie im JSON, nie in einem Log. Ins Protokoll gehen nur Schicht, Seite, Kategorie und Anzahl. Damit bleibt die Projektregel "keine Hashes einzelner Werte im Protokoll" gewahrt und die Fehlersuche bei einem echten Fund bleibt möglich.

### Nutzertext bei einem Fund (Q7)
- **D-05-07 (Owner 17.12.2026):** Der Nutzer sieht die Ursache als eigenes Wort (Rest gefunden, Prüfung blind, Prüfung fehlgeschlagen), dazu welche Prüfschicht und welche Seite, und den Weg zurück in die Prüfseite. Der gefundene Wert wird nie genannt. Der genaue Wortlaut DE/EN/FR kommt als eigene Textrunde (05-TEXTS) mit Owner-Freigabe vor dem Bau, wie in Phase 2 und 3.

</decisions>

<specifics>
## Feststehende Bezugspunkte (aus früheren Phasen und der Recherche, nicht neu entscheiden)

- Jede Schicht braucht je Seite eine eigene Positivkontrolle (erwartete Werte, die gefunden werden müssen). Findet eine Schicht ihre Kontrolle nicht, ist das Urteil "blind" und es entsteht keine Ausgabe. Ohne diese Kontrolle ist jedes "nicht gefunden" mehrdeutig.
- Welle 0 ist Pflicht vor allem anderen: `sandbox/profiles.py` importiert heute `index.store` (MAX_INDEX_BYTES) und `workers.index_ocr` (TESSDATA, enthält `import pymupdf`). Jedes Prüfer-Kind braucht die Sandbox und zöge damit Dokumentmodell und PyMuPDF nach. Konstanten entkoppeln, dann AST-Test über die transitive Importhülle plus Laufzeittor (jedes Kind meldet `sys.modules`, verbotener Name = Urteil failed).
- Werkzeug-Trennung: Schwärzung behält PyMuPDF, pikepdf und lxml. Der Prüfer nutzt pypdf, pdfminer.six, pypdfium2, rapidfuzz, Tesseract-CLI, LibreOffice-Textexport nur für DOCX/ODT und eine Rohschicht aus Bordmitteln.
- Fail-closed ohne Abschaltschalter (LEAK-03), Ergebnis im Protokoll.
- Jedes neue Kindprozess-Profil braucht eine Leitermessung (1,25 / 1,5 / 2 mal VmPeak) auf amd64 und arm64; Tesseract, LibreOffice und Docker fehlen auf diesem Rechner, diese Messungen laufen in CI.
- Index lebt nur so lange wie der Auftrag (D-03-03), breiter Metadaten-Umfang (D-03-04), OCR ohne Schwelle (D-03-02, D-03-05).

</specifics>

<deferred>
## Deferred / außerhalb dieser Phase

- Zweite OCR-Maschine (rapidocr) bauen: nur falls der Zoo-Recall es verlangt, dann eigener Entscheid.
- Kalibrierung und CI-Tor über den Leck-Zoo: hängt hart an Phase 4; Bau und Einheitstests dieser Phase kommen mit eigenen, von Hand geschriebenen Kanarien-Dateien aus, die Kalibrierung gehört in eine spätere Welle mit ausdrücklicher Abhängigkeit.
- Zuordnung "Fund im Office-XML" zu "Rechteck im Vorschau-PDF": Phase 7.
- Kürzung der OCR-Abdeckung: erst nach der Messung, eigener Owner-Entscheid.

</deferred>

---

*Phase: 05-unabhaengiger-leck-pruefer*
*Context gathered: 2026-12-17 via /gsd:discuss-phase*
