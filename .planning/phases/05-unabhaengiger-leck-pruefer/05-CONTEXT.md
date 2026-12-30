# Phase 5: Unabhängiger Leck-Prüfer - Context

**Gathered:** 2026-12-17
**Updated:** 2026-12-30 (acht Owner-Entscheide nach dem Planabgleich, D-05-08 bis D-05-15)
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
- **D-05-07 (Owner 17.12.2026):** Der Nutzer sieht die Ursache als eigenes Wort (Rest gefunden, Prüfung blind, Prüfung fehlgeschlagen), dazu welche Prüfschicht und welche Seite, und den Weg zurück in die Prüfseite. Der gefundene Wert wird nie genannt. Der genaue Wortlaut DE/EN/FR kommt als eigene Textrunde (05-TEXTS) mit Owner-Freigabe vor dem Bau, wie in Phase 2 und 3. Präzisiert am 30.12.2026 durch D-05-12 (drei Wörter für die Prüfwege).

### Entscheide vom 30.12.2026 (nach dem Planabgleich)

Frage der Hauptsitzung, wörtlich: "Nimmst du alle fünf Empfehlungen so an, oder möchtest du bei einer Nummer etwas anderes?" Antwort des Owners, wörtlich: "Ok". Damit sind alle fünf Empfehlungen angenommen.

- **D-05-08 (Owner 30.12.2026), neues Paket:** pypdfium2 ist als neues Paket zugelassen, vorgesehen in Fassung 5.15.2. Fassung und Lizenz werden beim Einbau geprüft, das Rad wird mit Hash gesperrt. Ergänzt D-05-04. Weicht beim Einbau Fassung oder Lizenz ab, hält der Plan an und fragt den Owner.
- **D-05-09 (Owner 30.12.2026), Acrobat:** Es wird keine Acrobat-Lizenz gekauft. Die vorhandenen, in `ci/zoo/files/` eingefrorenen Acrobat-Dateien werden weiter benutzt, neue Acrobat-Mutationen entstehen nicht.
- **D-05-10 (Owner 30.12.2026), Anschluss:** Der Prüfer hängt in Phase 5 scharf an der heutigen Platzhalterdatei. Der Anschluss an die echte Schwärzung ist in Phase 6 und Phase 9 fest vorgeschrieben (Erfolgskriterien in der ROADMAP).
- **D-05-11 (Owner 30.12.2026), Anmerkungen:** Jede übrig gebliebene Anmerkung im PDF stoppt die Ausgabe, auch wenn kein gesuchter Wert darin steht.
- **D-05-12 (Owner 30.12.2026), Namen der Prüfwege:** In der Meldung heißen die Prüfwege "Text", "Dateidaten" und "Bild". Einzelheiten (welche Schicht genau) stehen nur im Protokoll.
- **D-05-13 (Owner 30.12.2026), mitgezogenes Paket:** `cryptography` darf als Abhängigkeit von pdfminer.six in die Laufzeit. Kein Produktmodul importiert es, ein Test hält das fest; als direkter Eintrag bleibt es in der dev-Gruppe. Ersetzt für die Laufzeit den Vermerk vom 18.12.2026 ("cryptography stays dev for good" in `backend/pyproject.toml`, der Kommentar wird in 05-02 angepasst). Frage der Hauptsitzung: "Darf `cryptography` als mitgezogenes Paket von `pdfminer.six` in den ausgelieferten Container der PII-App?", Antwort wörtlich "Ja".
- **D-05-14 (Owner 30.12.2026), Anhänge:** Jeder Anhang, der in einer Ausgabe übrig bleibt, stoppt sie, auch ohne gesuchten Wert (Phase 5). Damit der Nutzer davon nicht überrascht wird: Die Schwärzung entfernt Anhänge immer selbst (Phase 6), die Prüfseite nennt sie vorher mit Namen und bietet an, sie als eigene Datei zu speichern und prüfen zu lassen (Phase 9). Der Owner wollte das Beste für den Nutzer unabhängig vom Aufwand; Antwort auf den Vorschlag "Soll ich das so in die Pläne aufnehmen?" wörtlich "Ja".
- **D-05-15 (Owner 30.12.2026), Hinweis auf nicht lesbare Seiten:** Der Hinweis, dass eine Seite etwas enthält, das die Texterkennung nicht lesen konnte (Foto, Zeichnung, Handschrift), erscheint auch bei fertiger Kopie, nicht nur im Protokoll. Er ist kein Fund und hält die Ausgabe nicht an. Frage der Hauptsitzung: "Soll der PII-Hinweis auch bei fertiger Kopie erscheinen?" Antwort des Owners, wörtlich: "Go für die Entscheidungen". Damit ist die Frage F4 aus Plan 05-04 beantwortet. Die genauen Texte sind damit nicht freigegeben, sie werden dem Owner in 05-04 vorgelegt.

</decisions>

<specifics>
## Feststehende Bezugspunkte (aus früheren Phasen und der Recherche, nicht neu entscheiden)

- Jede Schicht braucht je Seite eine eigene Positivkontrolle (erwartete Werte, die gefunden werden müssen). Findet eine Schicht ihre Kontrolle nicht, ist das Urteil "blind" und es entsteht keine Ausgabe. Ohne diese Kontrolle ist jedes "nicht gefunden" mehrdeutig.
- Welle 0 ist Pflicht vor allem anderen: `sandbox/profiles.py` importiert heute `index.store` (MAX_INDEX_BYTES) und `workers.index_ocr` (TESSDATA, enthält `import pymupdf`). Jedes Prüfer-Kind braucht die Sandbox und zöge damit Dokumentmodell und PyMuPDF nach. Konstanten entkoppeln, dann AST-Test über die transitive Importhülle plus Laufzeittor (jedes Kind meldet `sys.modules`, verbotener Name = Urteil failed).
- Werkzeug-Trennung: Schwärzung behält PyMuPDF, pikepdf und lxml. Der Prüfer nutzt pypdf, pdfminer.six, pypdfium2, rapidfuzz, Tesseract-CLI, LibreOffice-Textexport nur für DOCX/ODT und eine Rohschicht aus Bordmitteln.
- Fail-closed ohne Abschaltschalter (LEAK-03), Ergebnis im Protokoll. Phase 5 legt dafür den gespeicherten Prüfsatz an, das Protokoll-Dokument selbst baut Phase 11 (LEGAL-04).
- Jedes neue Kindprozess-Profil braucht eine Leitermessung (1,25 / 1,5 / 2 mal VmPeak) auf amd64 und arm64. Stand 30.12.2026: Docker, Tesseract und LibreOffice sind auf diesem Rechner vorhanden, die amd64-Messung geht also lokal; arm64 läuft in CI. Immer nur ein Docker-Strang zugleich, vorher mindestens 4 GB RAM frei.
- Index lebt nur so lange wie der Auftrag (D-03-03), breiter Metadaten-Umfang (D-03-04), OCR ohne Schwelle (D-03-02, D-03-05).
- Der Server liest nie Dokumenttext (`backend/tests/test_server_boundary.py`). Deshalb entstehen Prüfauftrag und Abgleich in Jail-Kindern (`check_request`, `leak_judge`), der Server sieht nur geschlossene Funde.
- Pflichten aus Phase 4: AR-04-02 (Anmerkungsfelder `/T`, `/Contents`, `/RC`, `/Subj` und Popups als eigene Quelle; Altrevisionen ohne Größenschwelle; Rohstrom bei gezeichnetem Text nie alleiniger Beleg), AR-04-04 (Mutation Z02 mit dem Wert im Eintrag `/ActualText`), 04-GATE.md Abschnitt 5 (Mutationsbauer und Gegenstücke).
- Gemessen am 30.12.2026 an `ci/zoo/files/`: Eine Altrevision erkennt man nicht an der Zahl von `%%EOF` oder `startxref`. Word-Hybriddateien und linearisierte Dateien haben zwei davon ohne jede Altrevision. Maßgeblich ist die `/Prev`-Kette (Plan 05-22).
- Die PHP-App nimmt höchstens 33554432 Byte je Ausgabe (N-16). Phase 5 prüft diese Grenze im Container und meldet sie als eigenen Grund (Plan 05-24), die Höhe der Grenze entscheidet der Owner in Phase 6.

</specifics>

<deferred>
## Deferred / außerhalb dieser Phase

- Zweite OCR-Maschine (rapidocr) bauen: nur falls der Zoo-Recall es verlangt, dann eigener Entscheid.
- Erledigt, nicht mehr aufgeschoben: Phase 4 ist abgeschlossen (517d57e), der Zoo liegt vor. Jede Schicht läuft sofort gegen die Zoo-Dateien ihrer Kanäle, eigene Kleindateien gibt es nur für Fälle, die der Zoo nicht hat. Kalibrierung und Schlusslauf stehen in Plan 05-18.
- Prüfauftrag aus den Entscheiden eines Menschen (A(v), R(v)), aus Pseudonymen und aus dem Modus Höchste Sicherheit: Die Regeln baut und testet Phase 5, die Daten liefern erst Phase 6, 8 und 9 (D-05-10).
- Neue Acrobat-Mutationen: keine (D-05-09).
- Zuordnung "Fund im Office-XML" zu "Rechteck im Vorschau-PDF": Phase 7.
- Kürzung der OCR-Abdeckung: erst nach der Messung, eigener Owner-Entscheid.

</deferred>

---

*Phase: 05-unabhaengiger-leck-pruefer*
*Context gathered: 2026-12-17 via /gsd:discuss-phase, ergänzt am 2026-12-30*
