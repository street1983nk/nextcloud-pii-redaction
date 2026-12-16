# Phase 3: Positionsindex und Dokumentmodell - Context

**Gathered:** 2026-12-16
**Status:** Ready for planning

<domain>
## Phase Boundary

Jedes Dokument bekommt genau einen Positionsindex, auf dem Anzeige, Suche, Erkennung und Schwärzung arbeiten (DOC-01 bis DOC-04). Die Oberfläche markiert nie etwas anderes, als die Schwärzung später entfernt. Nicht angezeigte Inhalte werden dem Prüfer als Hinweis gezeigt statt übergangen. Keine Erkennung (Phase 8), keine Schwärzung (spätere Phasen), keine neue UI jenseits der Hinweis-Darstellung auf der bestehenden Prüfseite.

</domain>

<decisions>
## Implementation Decisions

### Hinweis-Darstellung (DOC-03)
- **D-03-01 (Owner 16.12.2026):** Eigener Sammelbereich "Nicht sichtbare Inhalte" auf der Prüfseite, je Hinweis mit Sprung zur Fundstelle. Die Platzhalter-Kopie lässt sich erst anlegen, wenn der Prüfer den Bereich zur Kenntnis genommen hat (Haken); die Pflicht gilt nur, wenn Hinweise existieren. Texte DE/EN/FR, Playwright-Bilder wie in Phase 2.

### OCR-Einbindung (DOC-04)
- **D-03-02 (Owner 16.12.2026):** Eingebettete Bilder in Text-PDFs werden immer automatisch in den Index aufgenommen, ohne Größenschwelle und ohne Schalter. Ehrliche Fortschrittsanzeige; RAM-Wächter und Ein-Auftrag-Regel aus Phase 2 gelten unverändert. Begründung: Leckrate-0-Regel und "bestes Ergebnis vor Aufwand".

- **D-03-05 (Owner 16.12.2026):** Die OCR gilt auch für Bilder in DOCX/ODT, über deren LibreOffice-Vorschau-PDF (gleiche Strecke wie Text-PDFs). DOC-04 ist damit um diesen Satz erweitert.

### Index-Lebensdauer (DOC-01)
- **D-03-03 (Owner 16.12.2026):** Der Index lebt genau so lange wie der Auftrag, im Auftragsspeicher des Backends, und wird mit dem Auftrag gelöscht. Kein Zwischenspeicher über Aufträge hinweg, kein zweiter Aufbewahrungsort für Dokumenttext.

### Metadaten-Umfang (DOC-03)
- **D-03-04 (Owner 16.12.2026):** Breiter Umfang: Dokumenteigenschaften (Autor, Firma, Zeiten), Kommentare, Änderungsverfolgung, XMP/Info, eingebettete Objekte und Anhänge erscheinen als Hinweis. Leitsatz: alles, was die Schwärzung später entfernt, wird vorher gezeigt.

</decisions>

<specifics>
## Feststehende Bezugspunkte (aus früheren Phasen, nicht neu entscheiden)

- Prüfseite arbeitet mit Backend-PNG je Seite plus Overlay in PDF-Punkten (Entscheid in STACK.md); der Index muss Rechtecke in diesem Koordinatensystem liefern.
- Stack: PyMuPDF für PDF-Positionen und eingebaute OCR, lxml für DOCX/ODT-XML, LibreOffice-Vorschau-PDF für DOCX/ODT; pypdfium2/Tesseract-CLI bleiben die unabhängigen Prüfer (Gegenprobe-Regel).
- Alle Parser laufen in den Phase-2-Jails (Profile, RLIMIT, oom_score_adj, seccomp inkl. L-02-19-Fix); neue Arbeitsschritte brauchen ein passendes Profil.
- Nutzersichtbare Texte dreisprachig, 02-TEXTS-Muster; Vertragstor und Playwright-Raster aus 02-39 erweitern statt umbauen.
</specifics>

<deferred>
## Deferred / außerhalb dieser Phase

- Abbildung DOCX/ODT-Fund auf Vorschau-Kästchen im Detail: Verfahren über Nachher-Rendering nur VORBEREITEN, Festlegung laut Roadmap in Phase 7.
- Nutzerhinweis, wenn LibreOffice ein überzogen großes Bild verwirft (AR-02-10-Restwirkung): eigener Punkt, sobald diese Phase die Hinweis-Fläche baut; im Plan als möglicher Hinweistyp prüfen, aber kein eigenes Erkennen erzwingen.
- Erkennung selbst (DET-01..03) bleibt Phase 8; dort gilt die Vorgabe offline.configure() plus absolute Modellpfade (Auditor-Hinweis 15.12.).
</deferred>
