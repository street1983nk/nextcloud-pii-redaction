# Phase 5: Unabhängiger Leck-Prüfer - Research

**Researched:** 2026-12-17
**Domain:** Unabhängige PDF-/Office-Textextraktion (pypdf 7, pdfminer.six, PDFium über pypdfium2), Rohsuche über Filter und Kodierungen, unscharfer Abgleich (rapidfuzz), unabhängige Rasterung plus Tesseract-CLI, LibreOffice-Textexport, Importgrenze per AST und Laufzeit, Dokument-Mutationstest als CI-Tor
**Confidence:** HIGH für die Werkzeugwahl, die Extraktor-Unterschiede und die Importgrenze (in dieser Sitzung an echten Paketen und an einer von Hand geschriebenen PDF gemessen), MEDIUM für LibreOffice-Textexport und Positionsregeln (Spezifikations- und Quellenwissen, nicht im Container gemessen), LOW für OCR-Laufzeit, RAM-Grenzen und Fehlalarmrate (Messung im Container und gegen den Leck-Zoo aus Phase 4 nötig)

<user_constraints>
## User Constraints (from CONTEXT.md)

**Es gibt (Stand 17.12.2026) kein CONTEXT.md für Phase 5.** `/gsd:discuss-phase` hat für diese Phase noch nicht stattgefunden. Die folgenden Punkte sind deshalb keine frisch getroffenen Owner-Entscheide, sondern **feste Bezugspunkte aus ROADMAP.md, PROJECT.md, CLAUDE.md und den Phasen 2 und 3**. Der Planer behandelt sie wie gesperrte Entscheidungen; alles darüber hinaus ist Spielraum und in "Open Questions" als Owner-Frage aufgeführt.

### Feststehende Bezugspunkte (nicht neu entscheiden)

- **Gegenprobe nie mit dem Muster der Umsetzung** (CLAUDE.md, Prozess). Der Prüfer teilt weder Code noch Bibliothek mit der Schwärzung. PyMuPDF ist für ihn gesperrt.
- **pypdfium2 und Tesseract-CLI sind dem Prüfer vorbehalten** (Entscheid aus Phase 3, `03-RESEARCH.md` Zeile 54 und 251: "Die Leck-Nachprüfung (Phase 5) rendert mit pypdfium2 und ruft die Tesseract-CLI; sie importiert nichts aus `index/`").
- **Fail-closed ohne Abschaltschalter** (LEAK-03, Roadmap Erfolgskriterium 4): findet der Prüfer etwas, entsteht keine Ausgabe. Kein Admin-Schalter, kein Env-Schalter, keine Ausnahme im PHP-Teil.
- **Phase 5 ist fertig, bevor die Schwärzung entsteht** (Roadmap Goal, Phase 6 "Depends on: Phase 5"). Der Prüfer wird gegen den Leck-Zoo kalibriert, nicht gegen eigene Schwärzungsergebnisse.
- **Kindprozess-Sandbox ist Pflicht für jeden Parser** (D-02-05, D-02-07). Jede neue Art von Kind braucht ein eigenes Profil mit **gemessener** Grenze (Muster AR-02-12 und AR-03-09: Leiter 1,25 / 1,5 / 2 x VmPeak auf amd64 und arm64, Wert auf 256-MiB-Schritte aufgerundet, ein Wert für beide Architekturen).
- **Kein Inhalt verlässt den Server**, Modelle und Binärpakete nur mit festem sha256 bzw. gepinnter Debian-Version; `--network none`-Nachweis im Container.
- **amd64 und arm64, nur CPU, Nextcloud 33 bis 35.**
- **Protokoll ohne Klartext-PII und ohne Hashes einzelner Werte** (PROJECT.md Requirements). Das Prüfergebnis, das ins Protokoll geht, darf den gefundenen Wert nicht im Klartext tragen.
- **Pins, Lock-Regeln und Paket-Tor:** jede Laufzeitabhängigkeit mit `==`, `exclude-newer`-Grenze in `[tool.uv]`, nichts jünger als zwei Wochen, Owner-Freigabe je neuem Paket (`tests/test_dependencies.py`).
- **Qualität vor Aufwand**, jede Qualitätsentscheidung mit Leckrate/Recall belegt.

### Claude's Discretion (Planer-Spielraum)

Schnitt und Namen der Prüfer-Kinder und ihrer Profile, Dateiformat des Prüfergebnisses, Reihenfolge der Prüfschichten, innere Struktur von `leakcheck/`, genaue Schwellen des unscharfen Abgleichs (müssen am Zoo kalibriert und belegt werden), Aufteilung in Pläne und Wellen.

### Deferred Ideas (OUT OF SCOPE)

- Der Leck-Zoo selbst und der Eval-Harness: **Phase 4** (LEAK-04, REL-01). Phase 5 **nutzt** den Zoo, baut ihn nicht.
- Die Schwärzung selbst: Phase 6 (PDF) und Phase 7 (DOCX/ODT). Phase 5 prüft Ausgaben, erzeugt keine.
- Erkennung (DET-01 bis DET-03): Phase 8.
- Zweite OCR-Maschine neben Tesseract: nur falls der Zoo-Recall mit Tesseract unter 100 Prozent bleibt (siehe Open Questions).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| LEAK-01 | Jede Ausgabe wird von einem eigenständigen Prüfer kontrolliert, der keinen Code mit Erkennung oder Schwärzung teilt und kein PyMuPDF nutzt (Importgrenze per Test) | Werkzeug-Trennmatrix (Muster 1), Paket `leakcheck/` mit eigener Normalisierung (Muster 2), zweistufige Importgrenze AST transitiv plus Laufzeit-Modulliste (Muster 3), Fallgrube 1 (`sandbox/profiles.py` zieht heute `index.store` und `workers.index_ocr` nach) |
| LEAK-02 | Prüfer kombiniert zwei Text-Extraktoren mit unscharfem Abgleich, Rohsuche in allen Kodierungen (rekursiv in eingebetteten Containern), Revisionszählung, OCR mit unabhängigem Renderer, LibreOffice-Textexport und Positionsprüfung für kurze Werte | Sechs Schichten (Muster 4), gemessener Extraktor-Unterschied bei ActualText (Code-Beispiel 1), gemessene Rohsuche über Flate plus Hex (Code-Beispiel 2), rapidfuzz `partial_ratio_alignment` mit Positionsrückgabe gemessen (Code-Beispiel 3), pypdfium2 `get_charbox` gemessen, LibreOffice-Filter (Fallgrube 6) |
| LEAK-03 | Bei einem Fund entsteht keine Ausgabe (fail-closed, kein Abschaltschalter); das Ergebnis steht im Protokoll | Vorhandener Anker `api/output.py` (`output_sha256` erst im Zustand verified), Muster 5 (Urteil und Protokollsatz ohne Klartext), Muster 6 (Positivkontrolle je Schicht: ein blinder Extraktor ist ein Fund, kein "sauber"), Gate-Test gegen jeden Schalter |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- Kein Dokumentinhalt, kein Fund, keine Telemetrie verlässt den Server; `state.db` hat keine Spalte für Dokumenttext (schema.sql, `test_store_schema.py`). Das Prüfergebnis folgt derselben Regel.
- Bestes Ergebnis vor Aufwand; jede Qualitätsentscheidung mit Leckrate/Recall belegen.
- Tech-Stack fest: PyMuPDF 2.1, pikepdf 10.17.0 und lxml 6.1.3 gehören der **Schwärzung**; pypdfium2 und Tesseract-CLI gehören dem **Prüfer**.
- Alles, was eine fremde Datei anfasst, läuft im Kind-Prozess mit Jail-Profil. Der Server-Prozess parst keine Nutzerdatei (T-02-15, T-02-49), er liest nur geschlossene Antworten der Kinder und prüft sie erneut.
- RAM-Wächter, nie zwei Aufträge parallel; Grenzen werden gemessen (1,5 x VmPeak), nicht geschätzt.
- Nutzersichtbare Texte DE/EN/FR im Gleichstand, echte Umlaute, keine Gedankenstriche, keine Emojis; 02-TEXTS-Muster, Vertragstor `test_playwright_contract.py`.
- Qualitäts-Gates: ruff-Vollsatz, pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`), vulture lokal grün; Commits nur als street1983nk, ohne "closes #N".
- Vor jedem Push, Merge oder Kommentar den Owner fragen.

---

## Summary

Phase 5 baut ein Paket `leakcheck/`, das eine fertige Ausgabedatei plus eine Liste verbotener Werte bekommt und genau eine Frage beantwortet: steckt einer dieser Werte noch irgendwo in der Datei? Die ganze Phase hängt an einer einzigen Eigenschaft, die sich nicht nachträglich herstellen lässt: **Unabhängigkeit**. Ein Prüfer, der dieselbe Bibliothek benutzt wie die Schwärzung, findet genau die Lecks nicht, die diese Bibliothek erzeugt. Der Spike hat das belegt (exakter Abgleich meldete bei LibreOffice-PDFs fälschlich "sauber", 7 von 88 Werten übersehen), und ich habe es in dieser Sitzung an einer von Hand geschriebenen PDF nachgestellt: pypdf und pdfminer.six liefern die **gemalten** Glyphen und ignorieren `ActualText`, PDFium liefert den **ActualText** und nicht die gemalten Glyphen. Ein Leck in `ActualText` sieht nur PDFium, ein nur gemaltes Leck sehen nur pypdf und pdfminer. Jeder einzelne Extraktor meldet im jeweils anderen Fall "sauber". Erst ihre Vereinigung ist ein Prüfer.

Daraus folgt der Entwurf: eine **Werkzeug-Trennmatrix**, die jedem Werkzeug genau eine Seite zuweist (Erzeuger oder Prüfer), und **sechs Prüfschichten**, deren Treffer sich zu einem Oder verbinden. Zwei Schichten sind unkonventionell. Erstens die **Rohschicht ohne Fremdbibliothek**: pikepdf bleibt bei der Schwärzung, also baut der Prüfer die Rohsuche aus Bordmitteln (zlib, binascii, base64) über alle Streams und alle Kodierungen, rekursiv in eingebettete Container. Gemessen: in meiner Probe-PDF findet eine reine Bytesuche den hex-kodierten Kanarienwert null Mal, nach Entpacken und Hex-Dekodieren genau einmal. Zweitens die **Positivkontrolle je Schicht und Seite**: jede Schicht muss in jedem Lauf beweisen, dass sie überhaupt etwas sieht, sonst zählt sie als blind und blockiert die Ausgabe. Ohne diese Kontrolle ist ein leerer Textextrakt nicht von einer sauberen Datei zu unterscheiden, und genau so entsteht der gefährlichste Fehler dieses Projekts: ein stilles "sauber".

Die Importgrenze (LEAK-01) braucht mehr als einen AST-Test über direkte Importe. `sandbox/profiles.py` importiert heute `pii_redaction_backend.index.store` (für `MAX_INDEX_BYTES`) und `pii_redaction_backend.workers.index_ocr` (für `TESSDATA`); `workers/index_ocr.py` importiert pymupdf. Jedes Prüfer-Kind, das die Sandbox benutzt (und das ist Pflicht), zieht damit über den Modulgraphen das Dokumentmodell und PyMuPDF nach. Phase 5 muss diese Kanten lösen, bevor der Test etwas beweist, und der Test muss die **transitive Hülle** der Erstanbieter-Importe prüfen, nicht nur die erste Ebene. Dazu kommt ein Laufzeittor: jedes Prüfer-Kind schreibt am Ende die sortierte Liste seiner geladenen Top-Level-Module in die Antwort, und der Server verwirft das Ergebnis, wenn `pymupdf` oder `fitz` darin steht. Das fängt auch dynamische Importe, die kein AST sieht.

**Primary recommendation:** `leakcheck/` als abgeschlossenes Paket mit eigener Normalisierung bauen; Werkzeuge strikt nach der Trennmatrix verteilen (Prüfer: pypdf 7.2.0, pdfminer.six 20260107, pypdfium2 5.15.2, rapidfuzz 3.14.6, Tesseract-CLI, LibreOffice-Textexport nur für Office-Dateien, Rohschicht aus Bordmitteln); sechs Schichten mit Oder-Verknüpfung und Positivkontrolle je Schicht; Urteil ist genau ein Wort (`clean` / `leak` / `blind` / `failed`), nur `clean` setzt `output_sha256`; Importgrenze zweistufig (AST transitiv plus Laufzeit-Modulliste) nach vorheriger Entkopplung von `sandbox/profiles.py`.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Textextraktion der Ausgabe (3 Maschinen) | Kindprozess (Jail-Profil) | - | Jeder Parser auf einer fremden Datei läuft im Kind (D-02-05); drei Maschinen, damit kein Engine-Fehler das Urteil bestimmt |
| Rohsuche über Filter und Kodierungen | Kindprozess | - | Liest dieselbe fremde Datei, also dasselbe Jail; braucht keine Fremdbibliothek |
| Rasterung der Seiten | Kindprozess (pypdfium2) | - | C-Code auf fremder Datei; eigenes Profil mit gemessener Grenze |
| OCR der gerasterten Seiten | Kindprozess (Tesseract-CLI) | - | Profil `ocr` existiert seit L-02-13, Grenzen gemessen |
| LibreOffice-Textexport | Kindprozess (Profil `soffice`) | - | Vorhandenes Profil, eigenes Wegwerf-Profilverzeichnis je Auftrag |
| Zusammenführung, unscharfer Abgleich, Urteil | Server-Prozess (`leakcheck/`) | - | Reine Logik auf geschlossenen Antworten der Kinder, kein Parser; Server parst nie eine Nutzerdatei (T-02-15) |
| Fail-closed-Tor (keine Ausgabe bei Fund) | Server-Prozess (`runner/runner.py`) | API-Route `api/output.py` | Der Runner setzt `output_sha256` erst nach `clean`; die Route liefert ohne diesen Wert 404 (bereits gebaut, T-01-10-06) |
| Prüfergebnis für das Protokoll | Server-Prozess, dann PHP-App | - | Übersetzte Texte und Protokoll-PDF liegen in PHP; das Backend liefert Wörter und Zahlen, keinen Klartext |
| Kalibrierung und Gate | CI (Container-Stufe des Images, amd64 und arm64) | - | Tesseract und LibreOffice gibt es nur im Image; das Tor muss auf beiden Architekturen laufen |

---

## Werkzeug-Trennmatrix (das Kernstück dieser Phase)

Die Regel "Gegenprobe nie mit dem Muster der Umsetzung" ist nur dann prüfbar, wenn jedes Werkzeug genau einer Seite gehört. Diese Tabelle ist die Festlegung; `tests/test_leakcheck_boundary.py` macht sie zur Zusage.

| Werkzeug | Erzeugt (Schwärzung / Index) | Prüft (leakcheck) | Begründung |
|---|---|---|---|
| PyMuPDF 2.1 (MuPDF 1.28.6) | ja: Schwärzung PDF, Index, Rendern der Prüfseite, eingebaute OCR | **nein, gesperrt** | LEAK-01 wörtlich |
| pikepdf 10.17.0 (QPDF) | ja: Struktur-Nachlauf nach `apply_redactions` (STACK.md) | **nein** | Wer die Struktur aufräumt, darf nicht bestätigen, dass sie aufgeräumt ist |
| lxml 6.1.3 | ja: DOCX/ODT-Schwärzung auf XML-Ebene | **nein** | Dieselbe Begründung; der Prüfer liest die XML-Teile als Bytes, nicht als Baum (Muster 4, Schicht R) |
| pypdf 7.2.0 | nein | **ja** (Extraktor A) | Reines Python, eigener Parser, eigene Textlogik; liefert zusätzlich Anhänge, XMP, Lesezeichen, Seitenlabels, Formularwerte, XObject-Text |
| pdfminer.six 20260107 | nein | **ja** (Extraktor B) | Zweiter reiner Python-Parser mit eigenem Layout-Algorithmus und Zeichenboxen (`LTChar`) |
| pypdfium2 5.15.2 (PDFium 159.0.8149.0) | nein | **ja** (Extraktor C und Renderer) | Dritte, von MuPDF völlig unabhängige C-Maschine (Chromium-PDFium); liefert `get_charbox` für die Positionsprüfung und rendert für die OCR |
| Tesseract-CLI 5.5.0 (Debian, gepinnt) | indirekt: MuPDF bringt eine eigene Tesseract-Fassung für die Index-OCR und die frische OCR im Modus "Höchste Sicherheit" | **ja** (Pixelschicht) | Die Rolle ist verschieden: der Erzeuger schreibt eine Textebene, der Prüfer liest Pixel, die ein **anderer** Renderer gemalt hat. Restrisiko in Fallgrube 8 |
| LibreOffice headless | ja: Ausgabe-PDF aus DOCX/ODT (Phase 7), Vorschau-PDF | **ja, aber nur für die Office-Datei** | LO prüft das Ergebnis von **lxml**, nicht sein eigenes. Die von LO erzeugte PDF wird von pypdf/pdfminer/PDFium/OCR geprüft, nie von LO. Fallgrube 6 |
| rapidfuzz 3.14.6 | nein | **ja** (Abgleich) | Nur Zeichenkettenvergleich, kein Dokumentzugriff |
| Bordmittel (zlib, binascii, base64, zipfile, re) | - | **ja** (Rohschicht) | Ersetzt pikepdf auf der Prüferseite; siehe "Don't Hand-Roll" für die bewusste Ausnahme |

**Keine Zelle teilt ein Werkzeug zwischen Erzeuger und Prüfer, außer Tesseract und LibreOffice, und dort nie auf derselben Datei.** Dieser Satz gehört als Zusage in den Test (`test_leakcheck_boundary.py`) und als Satz ins Prüfergebnis-Schema.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pypdf | **7.2.0** (26.11.2026, BSD-3-Clause) | Extraktor A: Seitentext, Metadaten, XMP, Lesezeichen, benannte Ziele, Seitenlabels, Annotationen, Anhänge, Formularwerte, XFA, Text in Form XObjects | Reines Python, kein gemeinsamer Code mit MuPDF. API in dieser Sitzung an 7.2.0 geprüft: `PdfReader.metadata`, `.xmp_metadata`, `.outline`, `.named_destinations`, `.page_labels`, `.get_fields()`, `.attachments`, `.attachment_list`, `.xfa`, `.root_object`, `PageObject.extract_text()`, `.extract_xform_text()`, `.annotations`, `.images`, `.inline_images` [VERIFIED: lokale Installation 17.12.2026] |
| pdfminer.six | **20260107** (MIT) | Extraktor B: Seitentext mit eigenem Layout-Algorithmus, Zeichenboxen über `LTChar` | Zweite unabhängige Python-Maschine; ihre Textreihenfolge weicht von pypdf ab, was Trennstellen und Zeilenumbrüche anders setzt. Zieht `cryptography` und `charset-normalizer` |
| pypdfium2 | **5.15.2** (09.11.2026, BSD-3-Clause / Apache-2.0) | Extraktor C **und** unabhängiger Renderer für die OCR; Zeichenboxen, Anhänge, Metadaten, Lesezeichen, Seitenlabels, Formulare, Dokument-ID, Tagged-Flag | Bündelt **PDFium 159.0.8149.0** [VERIFIED: `pypdfium2.version.PDFIUM_INFO`, lokal 17.12.2026]: die PDF-Maschine von Chromium, kein Code mit MuPDF gemeinsam. Räder sind `py3-none-manylinux_2_17_{x86_64,aarch64}` (ctypes, keine cp313-Bindung) [VERIFIED: PyPI-Dateiliste] |
| rapidfuzz | **3.14.6** (30.08.2026, MIT) | Unscharfer Abgleich mit **Positionsrückgabe** | `fuzz.partial_ratio_alignment(needle, haystack, score_cutoff=...)` liefert `ScoreAlignment(score, src_start, src_end, dest_start, dest_end)`; `dest_start/dest_end` sind die Stelle im Seitentext und damit die Brücke zur Positionsprüfung [VERIFIED: lokale Messung 17.12.2026]. cp313-Räder für `manylinux_2_28_x86_64` und `manylinux_2_26_aarch64` vorhanden |
| Tesseract-CLI | Debian `tesseract-ocr` **5.5.0-1+b1**, `-deu`/`-eng`/`-fra` **1:4.1.0-2** | Pixelschicht: OCR auf den von PDFium gerenderten Seiten | Bereits im Image und im Jail-Profil `ocr` gemessen (L-02-13, OCR-GATE in Lauf 49567409866). Keine neue Abhängigkeit |
| LibreOffice headless | Debian trixie `libreoffice-writer-nogui`, ungepinnt (Stand 15.12.2026: 4:26.8.3.1-0+deb13u1) | Semantische Schicht für DOCX und ODT: Textexport | Bereits im Image, Profil `soffice` mit gemessener Grenze (2304 MiB), gehärtetes Wegwerf-Profil je Auftrag |
| Bordmittel: `zlib`, `binascii`, `base64`, `zipfile`, `re`, `unicodedata` | Python 3.13 | Rohschicht: Streams entpacken, Kodierungen auflösen, Revisionen zählen, rekursiv in Container absteigen | Hält pikepdf auf der Erzeugerseite und braucht keine neue Abhängigkeit |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| numpy | **2.4.6** (bereits gepinnt) | `PdfBitmap.to_numpy()` liefert die Bitmap ohne Kopie; daraus schreibt das Kind ein PPM (P6) für Tesseract | Immer in der Pixelschicht. Vermeidet einen Bildcodec im Prüfer |
| Pillow (über pikepdf vorhanden) | 13.x | Alternative: `PdfBitmap.to_pil().save(png)` | Nur falls das PPM-Format im Container Probleme macht (Fallgrube 7) |
| python-docx 1.2.0, odfpy 1.4.1 | - | **nicht empfohlen** | Siehe "Alternatives Considered": beide lesen nur den Hauptteil und würden genau die Teile übersehen, in denen die Lecks sitzen |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Rohschicht aus Bordmitteln | pikepdf im Prüfer | Verstößt gegen die Trennmatrix: pikepdf macht in Phase 6 den Struktur-Nachlauf. Nur wählbar, wenn der Owner entscheidet, pikepdf aus der Schwärzung zu nehmen (dann müsste Phase 6 den Nachlauf mit PyMuPDF allein schaffen, was der Spike nicht belegt hat) |
| XML-Teile als Bytes lesen | lxml oder `xml.etree` im Prüfer | lxml ist das Werkzeug der Office-Schwärzung (gesperrt). `xml.etree` wäre formal erlaubt, bringt aber eine zweite XML-Angriffsfläche ohne Gewinn: für eine Suche nach Werten reicht die Bytesicht plus Entity-Dekodierung |
| Tesseract als einzige OCR | `rapidocr-onnxruntime` als zweite Maschine (onnxruntime ist über PyMuPDF ohnehin im Image) | Nur falls der Zoo-Recall mit Tesseract unter 100 Prozent bleibt. Kostet Modelldateien mit sha256-Pflicht und eine deutsche Qualitätsmessung. Owner-Frage Q4 |
| pdfminer.six als Extraktor B | `pdfplumber` (baut auf pdfminer auf) | Kein Gewinn an Unabhängigkeit, zusätzliche Abhängigkeit |
| pypdf 7.2.0 | pypdf 7.4.1 (17.12.2026) | Verstößt gegen die Zwei-Wochen-Regel und gegen `exclude-newer = 2026-11-27`. 7.2.0 ist die jüngste Fassung unter der aktuellen Grenze |
| rapidfuzz 3.14.6 | rapidfuzz 4.0.0 (17.12.2026, Hauptversionssprung) | Am Tag dieser Recherche erschienen. Zwei-Wochen-Regel und Hauptversionssprung: nicht in dieser Phase |

**Installation (Entwurf für `backend/pyproject.toml`, exakt gepinnt, Owner-Paket-Tor vorher):**

```toml
# Phase 5, Leck-Prüfer. Nur diese vier sind neu; sie gehören ausschliesslich
# leakcheck/ (tests/test_leakcheck_boundary.py haelt die Trennung).
"pypdf==7.2.0",
"pdfminer.six==20260107",
"pypdfium2==5.15.2",
"rapidfuzz==3.14.6",
```

**Version verification (in dieser Sitzung ausgeführt):**

```bash
# PyPI-JSON je Paket: Fassung, Lizenz, Abhaengigkeiten, Veroeffentlichungsdatum, Radliste
curl -s https://pypi.org/pypi/pypdf/json
# OSV-Abfrage je Paket und Fassung
curl -s -X POST https://api.osv.dev/v1/query -d '{"package":{"name":"pypdf","ecosystem":"PyPI"},"version":"7.2.0"}'
```

Ergebnis: pypdf 7.2.0 (26.11.2026 15:38 UTC, also **unter** der Grenze `exclude-newer = 2026-11-27T00:00:00Z`), pdfminer.six 20260107, pypdfium2 5.15.2, rapidfuzz 3.14.6 - **je 0 Advisories bei OSV** [VERIFIED: OSV-API 17.12.2026]. Auch die mitgezogenen `cryptography` 51.0.1 und `charset-normalizer` 3.4.4: 0 Advisories. Achtung: `cryptography` ist jung (51.0.1 vom 04.12.2026) und fällt unter die Zwei-Wochen-Regel; der Resolver wählt unter der aktuellen Grenze die passende ältere Fassung, der Lock-Test entscheidet.

---

## Package Legitimacy Audit

> `slopcheck` konnte in dieser Sitzung **nicht** installiert werden (die Installation wurde von der Umgebung abgelehnt). Ersatzweise habe ich für jedes Paket Alter, Release-Zahl, Quell-Repository, Radliste und Advisory-Lage direkt gegen PyPI und OSV geprüft. Die Pakete stammen zusätzlich aus der projekteigenen, am 07.11.2026 belegten `.planning/research/STACK.md` und sind dort schon als Prüfer-Werkzeuge vorgesehen; keines wurde in dieser Sitzung aus einer Suchmaschine oder aus dem Gedächtnis neu erfunden.

| Package | Registry | Erste Veröffentlichung | Releases | Source Repo | OSV | slopcheck | Disposition |
|---------|----------|------------------------|----------|-------------|-----|-----------|-------------|
| pypdf 7.2.0 | PyPI | 2014-05-17 | 132 | github.com/py-pdf/pypdf | 0 | nicht ausführbar | Empfohlen, Owner-Paket-Tor |
| pdfminer.six 20260107 | PyPI | 2014-09-19 | 37 | github.com/pdfminer/pdfminer.six | 0 | nicht ausführbar | Empfohlen, Owner-Paket-Tor |
| pypdfium2 5.15.2 | PyPI | 2021-12-03 | 134 | github.com/pypdfium2-team/pypdfium2 | 0 | nicht ausführbar | Empfohlen, Owner-Paket-Tor, siehe Hinweis unten |
| rapidfuzz 3.14.6 | PyPI | 2020-03-18 | 177 | github.com/rapidfuzz/RapidFuzz | 0 | nicht ausführbar | Empfohlen, Owner-Paket-Tor |
| python-docx 1.2.0 | PyPI | 2014-01-05 | 37 | github.com/python-openxml/python-docx | 0 | nicht ausführbar | **Nicht aufnehmen** (fachlich abgelehnt) |
| odfpy 1.4.1 | PyPI | 2014-05-13 | 10 | github.com/eea/odfpy | 0 | nicht ausführbar | **Nicht aufnehmen** (fachlich abgelehnt) |

**Packages removed due to slopcheck [SLOP] verdict:** keine (slopcheck nicht lauffähig).
**Packages flagged as suspicious:** keines nach den ersatzweise geprüften Merkmalen.

**Lieferketten-Hinweis zu pypdfium2 (MEDIUM, gehört in den Plan):** die Räder enthalten eine **vorgebaute PDFium-Binärdatei aus `github.com/bblanchon/pdfium-binaries`**, nicht aus dem PyPI-Quellbaum [CITED: pypdfium2-README auf PyPI]. Das ist Fremdbinärcode im Image. Absicherung: Pin plus Rad-Hash in `uv.lock` (uv schreibt sha256 je Rad), `PDFIUM_INFO` zur Laufzeit ins Protokoll schreiben (wie `soffice --version`), und das Kind läuft im Jail mit `deny_connect` und Landlock. Dem Owner vorlegen (Q5).

---

## Architecture Patterns

### System Architecture Diagram

```
Ausgabedatei (Phase 6/7) + Pruefauftrag (verbotene Werte, erwartete Werte, Flaechen)
        |
        v
  leakcheck/plan.py  -- entscheidet je Format, welche Schichten laufen
        |
   +----+----+----------------+----------------+----------------+----------------+
   |         |                |                |                |                |
   v         v                v                v                v                v
 Kind A    Kind B           Kind C           Kind R           Kind P           Kind L
 pypdf   pdfminer.six     pypdfium2        Rohschicht       pdfium render    soffice
                          (Text+Boxen)     (Bordmittel)     + tesseract      --convert-to txt
   |         |                |                |                |                |
   +---------+----------------+----------------+----------------+----------------+
                                      |
                       geschlossene Antwortdateien (JSON, je Kind)
                                      |
                                      v
                        leakcheck/match.py  (Server-Prozess)
                        - eigene Normalisierung + Offsetkarte
                        - rapidfuzz partial_ratio_alignment
                        - Positionsregel fuer kurze Werte
                        - Positivkontrolle je Schicht und Seite
                                      |
                                      v
                        Urteil: clean | leak | blind | failed
                           |                  |
                   clean   |                  | alles andere
                           v                  v
                 output_sha256 setzen    KEINE Ausgabe, Auftrag endet
                 (api/output.py liefert) mit Wort + Prueferbericht
                           |                  |
                           +--------+---------+
                                    v
                      Prueferbericht (ohne Klartext-PII) -> PHP -> Protokoll
```

### Recommended Project Structure

```
backend/src/pii_redaction_backend/
├── leakcheck/              # abgeschlossen: importiert nichts aus index/, redact/, detect/
│   ├── __init__.py
│   ├── model.py            # Pruefauftrag, Antwortschema je Schicht, Urteil (geschlossene Wortlisten)
│   ├── normalize.py        # EIGENE Normalisierung mit Offsetkarte (bewusste Dopplung, siehe Muster 2)
│   ├── match.py            # unscharfer Abgleich, Positionsregel, Positivkontrolle, Urteil
│   ├── plan.py             # welche Schichten je Format, Reihenfolge, Abbruchregel
│   ├── raw.py              # Rohschicht: Filter, Kodierungen, Container-Rekursion, Revisionszaehlung
│   └── children/           # je Schicht ein Kind-Einstiegspunkt (laeuft IM Jail)
│       ├── extract_pypdf.py
│       ├── extract_pdfminer.py
│       ├── extract_pdfium.py
│       ├── scan_raw.py
│       ├── render_ocr.py
│       └── export_text.py
└── sandbox/profiles.py     # neue Profile; vorher entkoppeln (Fallgrube 1)

backend/tests/
├── test_leakcheck_boundary.py   # LEAK-01: AST transitiv + Laufzeitliste + Trennmatrix
├── test_leakcheck_normalize.py
├── test_leakcheck_match.py      # Positionsregel, kurze Werte, abgelehnte Werte
├── test_leakcheck_raw.py        # Filter und Kodierungen, mit Positivkontrolle je Kodierung
├── test_leakcheck_failclosed.py # kein Schalter, jeder Fehlerweg endet ohne Ausgabe
└── test_container_leakcheck_zoo.py  # Mutationstor, Marker container, amd64 und arm64
```

### Muster 1: Trennmatrix als Zusage, nicht als Vorsatz

**What:** Die Tabelle oben wird als Datenstruktur in `tests/test_leakcheck_boundary.py` hinterlegt (Werkzeug, Seite, Begründung) und gegen drei Quellen geprüft: die Importe von `leakcheck/`, die Importe der Schwärzungs- und Indexmodule, und die Laufzeit-Modulliste der Kinder.
**When to use:** Immer; der Test ist das Tor für LEAK-01.
**Warum nicht nur ein Verbotstest:** Ein reiner Verbotstest ("leakcheck importiert kein pymupdf") bleibt grün, wenn jemand die Schwärzung auf pypdf umstellt. Die Matrix prüft beide Richtungen.

### Muster 2: Eigene Normalisierung mit Offsetkarte in `leakcheck/`

**What:** `leakcheck/normalize.py` baut aus dem Rohtext einer Schicht einen normalisierten Strom plus eine Karte "normalisierter Index -> Rohindex". Umfang: NFKC je Zeichengruppe, weiche Trennstriche und Nullbreite-Zeichen fallen weg, geschützte Leerzeichen werden U+0020, Zeilenumbruch plus Trennstrich am Zeilenende werden zusammengezogen, mehrfacher Leerraum wird zu einem.
**When to use:** Vor jedem Abgleich, für jede Schicht einzeln.
**Wichtig:** Das ist **bewusst** eine zweite Umsetzung neben `index/normalize.py`. Ein Import wäre ein Verstoß gegen LEAK-01 und würde genau den Fehler weitertragen, den der Prüfer finden soll (ein Normalisierungsfehler in `index/` ist ein Grund, warum die Schwärzung eine Stelle verfehlt). Die beiden Dateien dürfen auseinanderlaufen; der Zoo entscheidet, welche recht hat. Der Unterschied zur Index-Normalisierung ist zusätzlich ein Signal und gehört in den Zoo-Bericht.

### Muster 3: Importgrenze in zwei Stufen

**What:**
1. **Statisch, transitiv.** Ausgehend von `leakcheck/` die Hülle aller Erstanbieter-Importe bilden (AST, `ast.Import` und `ast.ImportFrom` mit `level == 0`, Modulnamen auf Dateien abbilden) und in dieser Hülle nach `pymupdf`, `fitz`, `pikepdf`, `lxml` und nach jedem Modul unter `index.`, `redact.`, `detect.` suchen. Erlaubte Erstanbieter-Nachbarn sind nur `config`, `logs`, `sandbox.*`, `workers.child`, `resources.hardware` - und auch die erst nach der Entkopplung aus Fallgrube 1.
2. **Zur Laufzeit.** Jedes Prüfer-Kind schreibt am Ende `sorted({m.split(".")[0] for m in sys.modules})` in seine Antwortdatei. Der Server vergleicht gegen eine geschlossene Erlaubnisliste und verwirft das Ergebnis (Urteil `failed`, keine Ausgabe), sobald ein verbotener Name darin steht.
**When to use:** Stufe 1 als Einheitstest, Stufe 2 in jedem echten Lauf.
**Beispiel-Selbsttest (Pflicht, Muster `test_boundary.py`):** Der Scan muss an einer verfälschten Quelle anschlagen (`importlib.import_module("pymupdf")` in einer Kopie) und an einer sauberen nicht. Eine Suche, die nichts findet, beweist ohne Positivkontrolle nichts.

### Muster 4: Sechs Schichten, Oder-Verknüpfung

| Schicht | Werkzeug | Was sie findet, was die anderen nicht finden | Formate |
|---|---|---|---|
| **A** Text pypdf | pypdf 7.2.0 | Gemalte Glyphen (ignoriert ActualText, gemessen); zusätzlich XMP, Info, Lesezeichen, Ziele, Seitenlabels, Annotationen, Anhänge, Formular- und XFA-Werte, Text in Form XObjects über `extract_xform_text` | PDF |
| **B** Text pdfminer | pdfminer.six | Gemalte Glyphen mit abweichender Leseordnung und Zeilenbildung; `LTChar`-Boxen als zweite Positionsquelle | PDF |
| **C** Text PDFium | pypdfium2 | **ActualText** (gemessen: liefert den ActualText statt der Glyphen), Dokument-ID, Tagged-Flag, Anhänge, Seitenlabels, Formularumgebung; `get_charbox` als Positionsquelle | PDF |
| **R** Rohsuche | Bordmittel | Werte, die in **keiner** Textschicht auftauchen: gelöschte, aber noch vorhandene Objekte, Altrevisionen, ObjStm-Inhalte, Metadatenreste, eingebettete Dateien, Bild-EXIF, Teile einer ZIP, die kein Programm mehr liest | PDF, DOCX, ODT |
| **P** Pixel | pypdfium2 Rendern + Tesseract-CLI | Werte, die nur als Pixel existieren: nicht entfernte Bildpixel unter einem Balken, gerasterte Seiten, Scans, Werte in einer Grafik | PDF |
| **L** LibreOffice | `soffice --convert-to txt` | Werte, die erst beim Öffnen sichtbar werden: Felder, bedingter Text, Benutzerfelder, Kopf-/Fuß-Varianten, Textfeld-Fallback | DOCX, ODT |

**Regel:** Ein Treffer in **einer** Schicht ist ein Leck. Es gibt keine Mehrheitsentscheidung, keinen Abgleich "nur wenn zwei Schichten es sehen". Die Vereinigung ist der Prüfer; der Durchschnitt wäre ein Loch.

**Revisionszählung** gehört in Schicht R und ist einfach und unabhängig: `%%EOF` und `startxref` zählen, die `/Prev`-Kette im Trailer verfolgen, und für DOCX/ODT die ZIP-Zentraleinträge gegen die tatsächlich erreichbaren lokalen Kopfsätze. Mehr als eine Revision in einer Ausgabedatei ist bereits ein Fund, unabhängig davon, ob ein Wert gefunden wurde (Spike-Positivkontrolle: inkrementelles Speichern ließ 81 von 88 Geheimnissen in der Altrevision stehen).

### Muster 5: Urteil als geschlossene Wortliste, Bericht ohne Klartext

**What:** Das Prüfergebnis ist genau ein Wort aus `{clean, leak, blind, failed}` plus eine Liste von Funden. Ein Fund trägt: Schicht, Seite, Rechteck (falls vorhanden), `value_id` (der Index des Fundes in der Auftragsliste, nicht der Wert), Abgleichsart (`exact` / `fuzzy`), Abstand bzw. Punktzahl, und `digest` (die ersten 16 Hex-Zeichen von sha256 des gefundenen Textstücks).
**When to use:** Immer. Der Klartext verlässt `leakcheck/match.py` nie, auch nicht in Log-Zeilen und nicht in Assert-Texten.
**Vorbild im Repo:** `tests/canaries.py` mit `digest()` und `tests/test_canary_hygiene.py` als AST-Tor. Dasselbe Tor sollte Phase 5 auf `leakcheck/` ausweiten: kein Modul in `leakcheck/` außer der Antwortverarbeitung darf einen gefundenen Wert in einen Log-Aufruf geben.
**Protokoll:** PROJECT.md verbietet "Hashes einzelner Werte" im Protokoll. Der `digest` ist deshalb ein **Laufzeit-Diagnosefeld** und gehört nicht in das Protokoll-PDF/JSON; dorthin geht nur Schicht, Seite, Kategorie und Anzahl. Dem Owner vorlegen (Q6).

### Muster 6: Positivkontrolle je Schicht und Seite (der wichtigste Einzelbaustein)

**What:** Zusammen mit den verbotenen Werten bekommt der Prüfer eine Liste **erwarteter** Werte: Textstücke, die in der Ausgabe nachweislich stehen müssen (abgelehnte Funde, der eingesetzte Pseudonym-Text, sonst ein von der Schwärzung unberührtes Wort je Seite). Jede Schicht muss je Seite mindestens einen erwarteten Wert finden. Tut sie das nicht, ist das Urteil `blind` und es entsteht **keine** Ausgabe.
**Why:** Ohne diese Kontrolle ist jedes "nicht gefunden" mehrdeutig. Ein leerer Textextrakt, eine fehlgeschlagene Entpackung, ein LibreOffice, das still eine leere Datei schreibt, ein OCR-Lauf auf einem schwarzen Bild: alle melden "sauber". Der Spike hat diesen Fehler real erlebt (exakter Abgleich auf LibreOffice-PDFs meldete fälschlich "sauber" wegen Glyphen-Fehlzuordnung). Die Owner-Regel "Gegenprobe mit Positivkontrolle" ist hier kein Testdetail, sondern Teil des Produkts.
**Besonderheit Pseudonymisierung:** Dort ist die Kontrolle geschenkt. Das eingesetzte Pseudonym muss gefunden werden, der Originalwert nicht.
**Besonderheit Modus "Höchste Sicherheit":** Die Seite ist gerastert, die Textschichten A, B und C finden nur die frische OCR-Ebene. Die Kontrolle muss dann auf OCR-Text ausgelegt sein (ein ausreichend großes Wort), sonst melden drei Schichten `blind`.

### Muster 7: Positionsregel und abgelehnte gleiche Werte (Roadmap-Rechercheflagge)

Das Problem: der Prüfer darf "Müller" nicht als Leck melden, wenn der Mensch genau dieses Vorkommen abgelehnt hat; und er darf einen kurzen Wert ("M.", "1984", "Hof") nicht überall melden, wo er zufällig steht.

**Vorgeschlagene Regel (E-05-07, Owner-Frage Q2):** Der Prüfauftrag führt Vorkommen, nicht Werte.

1. Je Wert `v` gibt es die angenommenen Vorkommen `A(v)` (Seite plus Rechteck, geschwärzt) und die abgelehnten `R(v)` (Seite plus Rechteck, bleiben stehen).
2. **Ist `R(v)` leer** (der Normalfall, weil die Prüf-UI "für alle gleichen Funde" anbietet): jeder Treffer von `v` in jeder Schicht ist ein Leck. Einfach und hart.
3. **Ist `R(v)` nicht leer**, gilt pro Schicht:
   - Schichten mit Positionen (A über pdfminer-Boxen, B, C, P über Tesseract-TSV): ein Treffer ist **erlaubt**, wenn sein Rechteck ein Rechteck aus `R(v)` auf derselben Seite überlappt (Toleranz: 2 pt oder 20 Prozent der Zeilenhöhe, am Zoo zu kalibrieren). Jeder andere Treffer ist ein Leck.
   - Schichten ohne Positionen (R, L): die Anzahl der Treffer von `v` darf `|R(v)|` nicht übersteigen. Jeder Überschuss ist ein Leck.
4. **Kurze Werte** (normalisierte Länge < 6 Zeichen, oder rein numerisch mit weniger als 8 Ziffern): in den Seitentext-Schichten zählt **nur** ein Treffer, dessen Rechteck ein Rechteck aus `A(v)` überlappt (dort darf nichts mehr lesbar sein). In den **nicht sichtbaren** Lagen (Metadaten, XMP, Anhänge, Altrevision, ObjStm ohne Seitenbezug, Annotation, Formularwert) zählt dagegen **jeder** Treffer, auch kurzer, weil legitimer Text dort nicht zu erwarten ist.
5. Für kurze Werte gilt zusätzlich: **kein unscharfer Abgleich**. Nur exakt, mit Wortgrenze. Unscharf auf drei Zeichen erzeugt nur Rauschen.

**Warum nicht nur über Anzahlen:** Die Textreihenfolge der drei Maschinen weicht ab (gemessen: pypdf, pdfminer und PDFium liefern unterschiedliche Trennzeichen und bei ActualText sogar unterschiedlichen Inhalt). Eine reine Anzahl ließe sich durch eine Verdopplung an anderer Stelle ausgleichen. Positionen sind die belastbare Grundlage, wo es sie gibt.

### Anti-Patterns to Avoid

- **Mehrheitsentscheidung über Schichten:** verwandelt den Prüfer in einen Durchschnitt und verliert genau die Lecks, die nur eine Maschine sieht (gemessen: ActualText).
- **Prüfer im Server-Prozess:** verletzt T-02-15; ein Parser auf einer fremden Datei gehört ins Jail, auch wenn die Datei "unsere eigene Ausgabe" ist (sie stammt aus fremdem Material).
- **Ein Kind für alle Schichten:** ein Absturz in einer Maschine nähme die anderen mit, und eine RAM-Grenze müsste nach der hungrigsten gesetzt werden. Ein Kind je Schicht erlaubt gemessene Einzelgrenzen.
- **Erfolgreiches "nicht gefunden" ohne Positivkontrolle:** siehe Muster 6.
- **Abschaltschalter "nur für große Dateien" oder "Zeitüberschreitung ignorieren":** LEAK-03 kennt keine Ausnahme. Zeitüberschreitung ist `failed`, also keine Ausgabe.
- **Prüfergebnis mit Klartextwert loggen:** `tests/test_canary_hygiene.py`-Muster auf `leakcheck/` ausweiten.
- **`index/normalize.py` importieren, weil es schon da ist:** der naheliegendste und schwerste Fehler dieser Phase.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Unscharfer Abgleich mit Position | eigene Levenshtein-Variante über Fenster | `rapidfuzz.fuzz.partial_ratio_alignment` | C-Code, liefert `dest_start/dest_end`, gemessen 151.145 Vergleiche/s bei Nadel 10 bis 22 Zeichen gegen 3000 Zeichen Heuhaufen |
| PDF-Textextraktion | eigenen Content-Stream-Interpreter | pypdf, pdfminer.six, pypdfium2 | Schriftkodierungen, CID-Fonts, ToUnicode, Leseordnung: Jahrzehnte Randfälle |
| PDF rendern | eigenes Rasterprogramm | pypdfium2 | Chromium-Maschine, geprüft, arm64-Räder vorhanden |
| OCR | eigenes | Tesseract-CLI, bereits gepinnt und im Jail gemessen | - |
| Jail, rlimits, Landlock, seccomp, Reaper, Gruppenwächter | neu bauen | `sandbox/` und `workers/child.py` aus Phase 2 | Fertig, gemessen, beides Architekturen; das ist **keine** Schwärzungs- oder Erkennungslogik und darf importiert werden |
| ZIP-Strukturprüfung gegen Bomben | neu bauen | Grenzen und Vorgehen aus `intake/limits.py` übernehmen (Werte, nicht zwingend Code) | Bereits aus Findling abgeleitet und gemessen |

**Bewusste Ausnahme (hand-rolled mit Begründung):** die **Rohschicht** (`leakcheck/raw.py`). Die Trennmatrix verbietet pikepdf im Prüfer, also entsteht hier eigener Code. Das ist vertretbar, weil die Rohschicht **kein korrekter PDF-Parser sein muss**: sie ist eine Suche, die im Zweifel zu viel sieht. Sie schneidet jeden `stream ... endstream`-Bereich heraus, versucht der Reihe nach Flate, ASCII85, ASCIIHex, RunLength und LZW, scannt bei Misserfolg die Rohbytes, und meldet einen Stream mit **unbekanntem oder nicht dekodierbarem Filter**, der kein Bildfilter ist, als `unverifiable` (das ist ein Fund, kein "sauber"). DCTDecode/JPXDecode/CCITTFaxDecode sind Bilddaten und werden an die Pixelschicht abgegeben, nicht als `unverifiable` gewertet. LZW braucht rund 40 Zeilen; alle anderen Filter sind Bordmittel.

**Key insight:** In diesem Projekt ist "Unabhängigkeit" eine härtere Anforderung als "nicht selbst bauen". Wo beide kollidieren, gewinnt die Unabhängigkeit, und der selbstgebaute Teil wird so einfach gehalten, dass er im Zweifel überempfindlich ist. Fehlalarm kostet einen Lauf, ein übersehenes Leck kostet eine Behörde.

---

## Common Pitfalls

### Fallgrube 1: Die Sandbox zieht heute das Dokumentmodell und PyMuPDF nach

**What goes wrong:** `leakcheck/children/*.py` muss `sandbox/profiles.py` kennen (jedes Kind braucht sein Profil). `sandbox/profiles.py` importiert heute `pii_redaction_backend.index.store` (`MAX_INDEX_BYTES`) und `pii_redaction_backend.workers.index_ocr` (`TESSDATA`); `index/store.py` importiert `index/model.py` und `index/normalize.py`, `workers/index_ocr.py` enthält `import pymupdf`. Ein AST-Test über direkte Importe wäre grün, obwohl der Modulgraph genau das nachzieht, was LEAK-01 verbietet.
**Why it happens:** Konstanten wurden dort abgelegt, wo sie entstanden sind.
**How to avoid:** Vor dem Bau des Prüfers entkoppeln: `MAX_INDEX_BYTES` und `TESSDATA` nach `config.py` (oder ein neues `constants.py`) ziehen, `index/store.py` und `workers/index_ocr.py` importieren sie von dort. Danach greift der transitive AST-Test. Das ist eine reine Umbenennung von Importwegen, keine Verhaltensänderung, aber sie berührt Profile und damit die Phase-2-Tests: eigener Plan in Welle 0.
**Warning signs:** Der transitive Test ist grün, obwohl er noch gar nicht transitiv rechnet. Deshalb braucht der Test einen Selbsttest auf einer künstlichen Kette A -> B -> pymupdf.

### Fallgrube 2: ActualText trennt die Extraktoren (gemessen)

**What goes wrong:** Ein Wert, der nur in `/Span <</ActualText (...)>>` steht, erscheint in keinem pypdf- und keinem pdfminer-Extrakt. Umgekehrt verdeckt ein ActualText die gemalten Glyphen vor PDFium (und vor MuPDF, siehe `03-RESEARCH.md` Fallgrube 5).
**Why it happens:** Die Spezifikation erlaubt beides, und die Maschinen haben sich verschieden entschieden.
**How to avoid:** Schichten A/B **und** C sind Pflicht, nicht wahlweise. Der Zoo braucht eine Leckklasse "ActualText" in beide Richtungen.
**Warning signs:** Die Summe der von A, B und C gefundenen Zeichen ist auf einer Seite stark unterschiedlich. Das gehört als Kennzahl in den Zoo-Bericht.

### Fallgrube 3: Die reine Bytesuche findet fast nichts (gemessen)

**What goes wrong:** Ein naives `raw.count(b"GeheimHex")` über die Datei findet 0 Treffer, obwohl der Wert sichtbar auf der Seite steht: der Content-Stream ist Flate-komprimiert und die Zeichenkette ist als `<4765...>` hex-kodiert.
**Why it happens:** PDF erlaubt literale Strings `()`, Hex-Strings `<>`, oktale Escapes, UTF-16BE mit BOM, PDFDocEncoding, und packt alles in Filterketten. DOCX/ODT escapen zusätzlich als `&#xDF;` oder `&#223;` im XML.
**How to avoid:** Die Rohschicht dekodiert erst die Filter, dann die Kodierungen, und sucht in **jeder** Darstellung: UTF-8, UTF-16LE, UTF-16BE, Latin-1, PDFDocEncoding, Hexform mit und ohne Leerzeichen, oktal-escapt, XML-Entity-dekodiert und mit entfernten Zeilenumbrüchen innerhalb von Stringliteralen. Je Kodierung ein eigener Positivkontroll-Test.
**Warning signs:** Die Rohschicht findet in Zoo-Dateien nie etwas, was die Textschichten nicht auch finden. Dann prüft sie faktisch nichts.

### Fallgrube 4: TJ-Arrays zerlegen Werte, Zeilenumbrüche trennen sie

**What goes wrong:** `[(Mül) -20 (ler)] TJ` steht roh als zwei Stücke; ein Name am Zeilenende steht als "Mül-\nler".
**How to avoid:** Die Rohschicht sucht zusätzlich in einer Fassung, in der alle Zwischenstücke eines TJ-Arrays zusammengezogen sind und alle Zeilenumbrüche plus Trennstriche entfernt wurden. Die Textschichten decken das über die Normalisierung aus Muster 2 ab.

### Fallgrube 5: Unscharf plus kurz ist Rauschen, fail-closed macht Rauschen teuer

**What goes wrong:** Ein unscharfer Abgleich mit Schwelle 85 auf einen vierstelligen Wert trifft überall. Weil es keinen Abschaltschalter gibt, blockiert jeder Fehlalarm eine echte Ausgabe und ärgert den Nutzer.
**How to avoid:** Schwellen nach Länge staffeln und am Zoo kalibrieren. Startvorschlag zur Kalibrierung, kein Entscheid: exakt für Länge < 6; `score_cutoff=90` für 6 bis 12; `score_cutoff=85` für länger (gemessen: "Müller-Lüdenscheidt" gegen einen Text mit "M ller-Ludenscheidt" ergibt 89,47, also zwei Glyphenfehler in 19 Zeichen). Die Fehlalarmrate auf dem sauberen Eval-Korpus wird gemessen und berichtet, der Recall bleibt bei 100 Prozent je Leckklasse das Tor.
**Warning signs:** Recall 100 Prozent bei gleichzeitig stillem Anstieg der Fehlalarme. Beide Zahlen gehören in denselben Bericht.

### Fallgrube 6: LibreOffice kann aus einer PDF keinen Text exportieren

**What goes wrong:** `soffice --convert-to txt` auf einer PDF liefert eine leere Datei. PDF landet in Draw, und Draw hat keinen txt-Ausgabefilter; auch über den Writer-PDF-Import entsteht nichts, weil der Text in Textrahmen landet, die der txt-Export nicht ausgibt [CITED: help.libreoffice.org "File Conversion Filter Names" und ask.libreoffice.org "convert-to txt:Text does nothing"]. Ohne Positivkontrolle sähe das wie "sauber" aus.
**How to avoid:** Schicht L läuft **nur** auf DOCX und ODT, mit `--convert-to "txt:Text (encoded):UTF8"`. Für die PDF-Ausgabe tragen A, B, C, R und P. Falls der Owner eine LO-Schicht auch auf der PDF will, ist `--convert-to html` aus Draw der einzige Kandidat und muss im Container gegen Zoo-Dateien gemessen werden, bevor er zählt. Unabhängig davon: Muster 6 fängt den leeren Export in jedem Fall als `blind`.
**Zusatzbefund (MEDIUM):** LibreOffice benutzt PDFium für das Rendern eingefügter PDF-Bilder und (je nach Pfad und Fassung) beim Draw-Import [CITED: collaboraonline.com "LibreOffice now uses pdfium to render inserted PDF images"]. Eine LO-Schicht auf PDF wäre also womöglich **nicht unabhängig von pypdfium2**. Ein weiterer Grund, Schicht L auf Office-Dateien zu beschränken.

### Fallgrube 7: Der Weg vom gerenderten Bild zu Tesseract

**What goes wrong:** Für die Pixelschicht braucht Tesseract eine Bilddatei. Ein Umweg über PNG bringt einen Bildcodec in den Prüfer; ein Umweg über PyMuPDF ist verboten.
**How to avoid:** `PdfBitmap.to_numpy()` liefert den Puffer ohne Kopie; daraus schreibt das Kind ein binäres PPM (P6, drei Byte je Pixel) mit zwei Zeilen Code. Leptonica (die Bildschicht von Tesseract) liest PNM. **Diese Annahme ist im Container zu belegen** (ein Aufruf `tesseract seite.ppm - -l deu` auf einer Zoo-Datei, mit Positivkontrolle), bevor sie im Plan steht; Rückfallweg ist `to_pil().save(...)` mit dem bereits vorhandenen Pillow.
**Dazu:** Auflösung. 300 dpi entspricht `scale = 300/72 = 4.167`. Eine A4-Seite ergibt dann rund 2480 x 3508 x 3 Byte, also etwa 26 MB je Seite im Speicher. Das bestimmt die RLIMIT_AS-Leiter des Renderkindes und die `file_size`-Grenze. 300 dpi ist der Startwert; die tatsächliche Auflösung wird am Zoo gemessen (kleine Schriften unter 6 pt).

### Fallgrube 8: Tesseract steht auf beiden Seiten

**What goes wrong:** Die Index-OCR und der Modus "Höchste Sicherheit" erzeugen ihre Textebene mit der in MuPDF eingebauten Tesseract-Fassung; die Pixelschicht prüft mit der Tesseract-CLI. Ein Glyph, den Tesseract systematisch falsch liest, würde beim Erzeugen und beim Prüfen gleich falsch gelesen.
**Why it is acceptable:** Die Rollen sind verschieden. Erzeugt wird aus Pixeln ein Text; geprüft wird, ob in den Pixeln noch etwas steht. Ein Leck in einer OCR-Textebene fangen ohnehin A, B und C ab. Zusätzlich rendert der Prüfer mit PDFium, nicht mit MuPDF, also sind die Eingangspixel anderer Herkunft.
**How to handle:** Im RESIDUAL-Abschnitt der Phase als Restrisiko führen, im Zoo eine Leckklasse "nur als Pixel vorhanden, schwierige Schrift" vorsehen, und bei Zoo-Recall unter 100 Prozent die zweite OCR-Maschine prüfen (Owner-Frage Q4).

### Fallgrube 9: Laufzeit

**What goes wrong:** Sechs Schichten über bis zu 300 Seiten, davon eine mit OCR je Seite. Der unscharfe Abgleich ist nicht das Problem (gemessen: 60.000 Vergleiche in rund 0,4 s). Die OCR ist es: bei 1 bis 3 s je Seite sind das 5 bis 15 Minuten allein für die Pixelschicht, auf arm64 vermutlich mehr.
**How to avoid:** Ehrliche Fortschrittsanzeige mit eigener Stufe (`verifying`, n von m) wie `reading_images` in Phase 3; ein OCR-Kind je Seite (Grenzen bleiben klein und messbar); keine Verkürzung über "nur Seiten mit Schwärzungsflächen", weil ein angenommener Wert an einer von der Erkennung übersehenen Stelle auf einer anderen Seite stehen kann. Falls die Messung die Wartezeit untragbar macht: Entscheid dem Owner vorlegen (Q3), nicht still kürzen.
**Zu messen:** Sekunden je Seite je Schicht, amd64 und arm64, auf dem echten Korpus.

### Fallgrube 10: Die eigene Ausgabe ist trotzdem eine fremde Datei

**What goes wrong:** Die Versuchung, den Prüfer "weil es ja unsere eigene Ausgabe ist" ohne Jail laufen zu lassen.
**Why it is wrong:** Die Ausgabe entsteht aus fremdem Material. Ein präpariertes Eingangsdokument kann in der Ausgabe eine Struktur hinterlassen, die einen Parser übernimmt. T-02-15 und T-02-49 gelten unverändert.

---

## Code Examples

### Beispiel 1 (gemessen): Drei Extraktoren sehen drei verschiedene Dinge

Die Probe-PDF wurde **von Hand** geschrieben (kein PyMuPDF, kein pikepdf: Gegenprobe-Regel) und enthält einen gemalten Text innerhalb eines `BDC`-Abschnitts mit abweichendem `ActualText`, einen hex-kodierten String und Text in einem Form XObject.

```python
# gemessen am 17.12.2026, pypdf 7.2.0, pdfminer.six 20260107, pypdfium2 5.15.2 (PDFium 159.0.8149.0)
import pypdf, pypdfium2 as pdfium
from pdfminer.high_level import extract_text

r = pypdf.PdfReader("probe.pdf"); p = r.pages[0]
p.extract_text()
# 'Kontrolle sichtbar\nSichtbar gemalt\nGeheimHex\nXObjGeheim'
p.extract_xform_text(p["/Resources"]["/XObject"]["/X1"])
# 'XObjGeheim'

extract_text("probe.pdf")
# 'Kontrolle sichtbar\n\nSichtbar gemalt\n\nGeheimHex\n\nXObjGeheim\x0c'

tp = pdfium.PdfDocument("probe.pdf")[0].get_textpage()
tp.get_text_range()
# 'Kontrolle sichtbar\r\nMueller ActualText\r\nGeheimHex\r\nXObjGeheim'
tp.count_chars(), tp.get_charbox(0)
# (61, (73.022, 700.0, 81.310, 710.024))
```

**Lesart:** "Sichtbar gemalt" fehlt bei PDFium, "Mueller ActualText" fehlt bei pypdf und pdfminer. Jeder einzelne Extraktor meldet für einen der beiden Werte "sauber".

### Beispiel 2 (gemessen): Rohsuche braucht Entpacken und Dekodieren

```python
# gemessen am 17.12.2026 auf derselben Probe-PDF
raw = open("probe.pdf", "rb").read()
raw.count(b"GeheimHex")                 # 0   <- reine Bytesuche findet nichts
raw.count(b"XObjGeheim")                # 1   <- unkomprimierter Stream
raw.count(b"%%EOF")                     # 1   <- Revisionszaehlung

# alle Streams herausschneiden und Flate versuchen
text = b"\n".join(try_inflate(blob) for blob in streams(raw))
text.count(b"GeheimHex")                # 0   <- auch entpackt nicht, der String ist hex
text.count(b"47656865696D486578")       # 1   <- erst in der Hexform
binascii.unhexlify("47656865696D486578")# b'GeheimHex'
```

### Beispiel 3 (gemessen): Unscharfer Abgleich mit Position

```python
# gemessen am 17.12.2026, rapidfuzz 3.14.6
from rapidfuzz import fuzz
fuzz.partial_ratio_alignment("Müller-Lüdenscheidt", "Text mit M ller-Ludenscheidt darin")
# ScoreAlignment(score=89.47368421052632, src_start=0, src_end=19, dest_start=9, dest_end=28)
```

`dest_start`/`dest_end` sind Indizes im **normalisierten** Seitentext. Über die Offsetkarte aus Muster 2 führen sie auf die Rohzeichen zurück und über die Zeichenboxen (pdfminer `LTChar` oder PDFium `get_charbox`) auf ein Rechteck. Das ist die Brücke zur Positionsregel in Muster 7.

**Laufzeit, gemessen (Windows, ein Kern):** 12.000 Vergleiche (Nadeln 10 bis 22 Zeichen, Heuhaufen 3.000 Zeichen, `score_cutoff=85`) in 0,08 s, also rund 151.000 Vergleiche je Sekunde. 40 Werte x 300 Seiten x 5 Schichten = 60.000 Vergleiche, rund 0,4 s. Der Abgleich ist nicht der Engpass.

### Beispiel 4 (Entwurf): Laufzeit-Importgrenze im Kind

```python
# am Ende jedes leakcheck-Kindes, vor dem Schreiben der Antwort
import sys
answer["loaded_modules"] = sorted({name.split(".")[0] for name in sys.modules})
```

```python
# im Server, beim Lesen der Antwort
FORBIDDEN = frozenset({"pymupdf", "fitz", "pikepdf", "lxml"})
blocked = FORBIDDEN & set(answer["loaded_modules"])
if blocked:
    return Verdict.FAILED  # keine Ausgabe, Wort im Bericht
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Spike: OCR-Gegenprobe mit PyMuPDF gerendert | Rendern mit pypdfium2 (PDFium), OCR mit Tesseract-CLI | Entscheid in STACK.md, bestätigt in `03-RESEARCH.md` | Die Gegenprobe ist erst damit eine Gegenprobe. Die Spike-Positivkontrollen (Overlay 84/88, inkrementell 84/88 bzw. 81) sind mit dem neuen Renderer zu **wiederholen** (Roadmap-Rechercheflagge) |
| Spike: exakter Abgleich | Unscharfer Abgleich mit rapidfuzz, Joker für unlesbare Glyphen | Spike 5.2 (exakter Abgleich übersah 7 von 88) | Ohne unscharf meldet der Prüfer auf LibreOffice-PDFs fälschlich "sauber" |
| `microsoft/presidio` | `data-privacy-stack/presidio` | 2026 | Betrifft Phase 8, hier nur als Hinweis auf bewegliche Quellen |
| pypdf 3.x/4.x API (`PdfFileReader`) | pypdf 7.x (`PdfReader`, `attachments`, `attachment_list`, `page_labels`) | - | Alte Beispiele im Netz sind unbrauchbar; die API wurde in dieser Sitzung an 7.2.0 gegengelesen |

**Deprecated/outdated:**
- `defusedxml.lxml`: seit Jahren als veraltet markiert (STACK.md). Für den Prüfer ohnehin gegenstandslos, weil er XML als Bytes liest.
- Spike-Annahme "pikepdf ist der Rohobjekt-Prüfer": durch die Trennmatrix überholt. pikepdf bleibt bei der Schwärzung.

---

## Environment Availability

| Dependency | Required By | Available (Entwicklungsrechner) | Version | Fallback |
|------------|------------|---------------------------------|---------|----------|
| Python 3.13 | alles | ja | 3.13 | - |
| pypdf | Schicht A | in Wegwerf-Umgebung geprüft | 7.2.0 | - |
| pdfminer.six | Schicht B | in Wegwerf-Umgebung geprüft | 20260107 | - |
| pypdfium2 (PDFium) | Schicht C, P | in Wegwerf-Umgebung geprüft | 5.15.2 / PDFium 159.0.8149.0 | - |
| rapidfuzz | Abgleich | in Wegwerf-Umgebung geprüft | 3.14.6 | - |
| Tesseract-CLI | Schicht P | **nein** (Windows-Entwicklungsrechner) | - | Messung ausschliesslich im Container (Marker `container`), wie Phase 2 und 3 |
| LibreOffice headless | Schicht L | **nein** | - | dito |
| Docker | Container-Messungen, RLIMIT-Leiter | **nein** lokal | - | GitHub-Actions-Lauf (`sandbox.yml` / Test-Stufe des Images), amd64 und arm64; Muster AR-03-09 |
| Leck-Zoo (Phase 4) | Kalibrierung, Mutationstor | **noch nicht vorhanden** | - | **Keiner.** Siehe unten |

**Missing dependencies with no fallback:**
- **Der Leck-Zoo aus Phase 4.** Erfolgskriterium 3 (Recall 100 Prozent je Leckklasse) ist ohne ihn nicht erreichbar. Der Planer muss Phase 5 so schneiden, dass Bau und Einheitstests des Prüfers nicht auf den Zoo warten (eigene kleine Kanarien-Dateien je Mechanismus, von Hand geschrieben wie die Probe-PDF dieser Recherche), die **Kalibrierung und das CI-Tor** aber als eigene, spätere Welle mit ausdrücklicher Abhängigkeit auf Phase 4 stehen.

**Missing dependencies with fallback:**
- Tesseract, LibreOffice, Docker: alle Messungen laufen in CI, wie in den Phasen 2 und 3 etabliert.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.2.0 mit pytest-asyncio 1.4.1.post1, pytest-cov 7.1.0 |
| Config file | `backend/pyproject.toml` (Marker `container`, `linux` registriert) |
| Quick run command | `cd backend && uv run pytest -q -m "not container"` |
| Full suite command | `cd backend && uv run pytest -q` (Container-Tests laufen in der Test-Stufe des Images, siehe `python.yml`) |

### Phase Requirements -> Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| LEAK-01 | `leakcheck/` importiert transitiv kein pymupdf/fitz/pikepdf/lxml und nichts aus `index.`, `redact.`, `detect.` | unit | `uv run pytest tests/test_leakcheck_boundary.py -x` | nein, Welle 0 |
| LEAK-01 | Der Scan erkennt eine verfälschte Importkette (Positivkontrolle) | unit | dito, eigener Testfall | nein, Welle 0 |
| LEAK-01 | Jedes Kind meldet seine geladenen Module, der Server verwirft verbotene | unit | `uv run pytest tests/test_leakcheck_boundary.py -k loaded_modules -x` | nein, Welle 0 |
| LEAK-01 | Die Trennmatrix stimmt in beide Richtungen (Schwärzung benutzt kein Prüfer-Werkzeug) | unit | dito | nein, Welle 0 |
| LEAK-02 | Normalisierung mit Offsetkarte (Ligatur, weicher Trennstrich, NBSP, Nullbreite, Zeilenumbruch mit Trennung) | unit | `uv run pytest tests/test_leakcheck_normalize.py -x` | nein, Welle 0 |
| LEAK-02 | Rohsuche findet je Kodierung (Flate, ASCII85, ASCIIHex, RunLength, LZW; UTF-8/16LE/16BE/Latin-1/PDFDoc/oktal/XML-Entity) und meldet unbekannte Filter als `unverifiable` | unit | `uv run pytest tests/test_leakcheck_raw.py -x` | nein, Welle 0 |
| LEAK-02 | Rekursion in eingebettete Container (ZIP in ZIP, EmbeddedFile in PDF) mit Tiefen- und Mengengrenze | unit | dito | nein, Welle 0 |
| LEAK-02 | Revisionszählung meldet eine zweite Revision | unit | dito | nein, Welle 0 |
| LEAK-02 | Drei Extraktoren auf einer von Hand gebauten Datei: A/B sehen die Glyphen, C sieht den ActualText | unit | `uv run pytest tests/test_leakcheck_extract.py -x` | nein, Welle 0 |
| LEAK-02 | Positionsregel: kurze Werte nur an Schwärzungsflächen, abgelehnte Vorkommen erlaubt, Überschuss ist Leck | unit | `uv run pytest tests/test_leakcheck_match.py -x` | nein, Welle 0 |
| LEAK-02 | OCR mit pypdfium2-Rendern und Tesseract-CLI findet einen nur als Pixel vorhandenen Wert | container | `uv run pytest -m container tests/test_container_leakcheck_ocr.py -x` | nein, Welle 0 |
| LEAK-02 | LibreOffice-Textexport findet einen Wert in einem Feld/Kopfzeilenvariante einer DOCX | container | `uv run pytest -m container tests/test_container_leakcheck_lo.py -x` | nein, Welle 0 |
| LEAK-03 | Jeder Fund, jedes `blind`, jedes `failed`, jede Zeitüberschreitung endet ohne Ausgabe (`output_sha256` bleibt leer, Route liefert 404) | unit | `uv run pytest tests/test_leakcheck_failclosed.py -x` | nein, Welle 0 |
| LEAK-03 | Es existiert kein Schalter: keine Einstellung, keine Umgebungsvariable, kein PHP-Pfad schaltet den Prüfer ab | unit | dito (Scan über `settings.py`, Admin-Schema, `php/`) | nein, Welle 0 |
| LEAK-03 | Der Bericht enthält keinen Klartextwert (AST-Tor wie `test_canary_hygiene.py`, mit Positivkontrolle) | unit | `uv run pytest tests/test_leakcheck_report.py -x` | nein, Welle 0 |
| LEAK-02/03 | Mutationstor: Recall 100 Prozent je Leckklasse über den Zoo, amd64 und arm64 | container | `uv run pytest -m container tests/test_container_leakcheck_zoo.py -x` | nein, Welle nach Phase 4 |

### Sampling Rate

- **Per task commit:** `uv run pytest -q -m "not container"` plus ruff, pyright basic, vulture.
- **Per wave merge:** volle Einheitsmenge; für Wellen mit Container-Anteil ein `sandbox.yml`- bzw. Image-Test-Lauf auf beiden Architekturen.
- **Phase gate:** volle Menge grün inklusive Mutationstor auf amd64 und arm64, dann `/gsd:verify-work`, dann `secure-phase`.

### Wave 0 Gaps

- [ ] Entkopplung `sandbox/profiles.py` von `index.store` und `workers.index_ocr` (Fallgrube 1), inklusive Anpassung der bestehenden Profiltests
- [ ] `tests/test_leakcheck_boundary.py` mit transitivem AST-Scan und Selbsttest
- [ ] Von Hand geschriebene Kanarien-Dateien je Mechanismus (ActualText, Hex-String, Form XObject, zweite Revision, Metadaten, Anhang, ZIP-Teil ohne Leser), damit der Bau nicht auf Phase 4 wartet
- [ ] `leakcheck/model.py` mit geschlossenen Wortlisten für Schicht, Urteil und Fundart
- [ ] Neue Jail-Profile plus Leitermessung (1,25 / 1,5 / 2 x VmPeak) für jedes neue Kind, amd64 und arm64

---

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V1 Encoding and Sanitization (Parser auf fremden Daten) | ja | Jeder Parser im Kind mit Jail-Profil, `deny_connect`, Landlock, seccomp, rlimits, Reaper, Gruppenwächter (Phase 2) |
| V2 Validation and Business Logic | ja | Der Server liest nur geschlossene Antwortschemata der Kinder und prüft sie erneut (T-02-15, T-02-49); Urteil ist eine geschlossene Wortliste |
| V3 Web Frontend Security | nein (kein neues UI in dieser Phase) | Die Darstellung des Prüfergebnisses folgt dem 02-TEXTS-Muster der PHP-App |
| V4 Access Control | ja | `GET /jobs/{id}/output` liefert nur bei gesetztem `output_sha256`; der Wert wird nur bei Urteil `clean` gesetzt |
| V5 File Handling | ja | Grenzen aus `intake/limits.py` gelten auch für die Rekursion der Rohschicht (Tiefe, Mengen, Bytes); Zip-Slip und Zip-Bombe gelten auch beim Prüfen |
| V6 Cryptography | teilweise | Nur sha256 für Dateihashes und Diagnose-Digests; nichts selbst gebaut |
| V7 Logging | ja | Kein Klartext-PII in Logs, Berichten, Assert-Texten oder Artefakten; AST-Tor nach Muster `test_canary_hygiene.py` |
| V8 Data Protection | ja | Verbotene Werte liegen nur im Auftragsspeicher des Containers und werden mit dem Auftrag gelöscht (D-03-03-Logik) |
| V10 Malicious Code / Supply Chain | ja | Vier neue Pakete mit `==`-Pin, Lock mit Rad-Hashes, Zwei-Wochen-Regel, OSV-Prüfung; PDFium ist Fremdbinärcode (siehe Audit) |

### Known Threat Patterns für diesen Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Präparierte PDF bringt einen Prüfer-Parser zum Absturz oder zur Übernahme | Elevation of Privilege | Jail-Profil je Kind, `deny_connect`, Landlock-Lesepfade, `core=0`, `oom_score_adj=1000`, Reaper |
| Dekompressionsbombe in einem Stream der Ausgabe | Denial of Service | RLIMIT_AS je Kind (gemessen), Wanduhr, Byte-Obergrenze je entpacktem Stream in der Rohschicht, Gesamtbudget je Datei |
| Rekursionsbombe (ZIP in ZIP in ZIP, EmbeddedFile-Ketten) | Denial of Service | Harte Tiefengrenze und Mengengrenze in `leakcheck/raw.py`, Werte aus `intake/limits.py` abgeleitet |
| "Stilles Sauber": Extraktor liefert leeren Text | Tampering / Repudiation | Positivkontrolle je Schicht und Seite, Urteil `blind` (Muster 6) |
| Umgehung des Prüfers über eine Einstellung | Tampering | Gate-Test: kein Schalter in `settings.py`, Admin-Schema oder PHP |
| Klartext-PII im Log eines öffentlichen CI-Laufs | Information Disclosure | Digest-Muster aus `tests/canaries.py`, AST-Tor über `leakcheck/`, `backend/tests` und `ci/` |
| Abhängigkeits-Übernahme (PDFium-Binärdatei) | Tampering | Pin plus Rad-Hash im Lock, Fassung im Protokoll, Jail ohne Netz |
| LibreOffice holt beim Prüfen eine externe Verknüpfung | Information Disclosure | Gehärtetes Wegwerf-Profil je Auftrag (SAFE-03) plus `deny_connect`; `test_lo_network.py` ausweiten |

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Tesseract/Leptonica liest ein von Hand geschriebenes PPM (P6) | Fallgrube 7 | Umweg über Pillow-PNG nötig; eine weitere Bibliothek im Prüfer, kein Unabhängigkeitsproblem |
| A2 | 300 dpi reichen für Kanarienwerte in kleinen Schriften | Fallgrube 7, 9 | Zoo-Recall unter 100 Prozent; höhere Auflösung, mehr RAM und Laufzeit |
| A3 | Ein OCR-Lauf dauert 1 bis 3 s je Seite auf amd64 | Fallgrube 9 | Wartezeit je Auftrag deutlich höher, Owner-Entscheid zur Abdeckung nötig |
| A4 | Die vorgeschlagenen Schwellen (exakt < 6, 90 für 6 bis 12, 85 darüber) sind ein brauchbarer Startpunkt | Fallgrube 5 | Reine Kalibrierungsgröße; der Zoo entscheidet, kein Risiko ausser Mehrarbeit |
| A5 | LibreOffice-Textexport trägt für DOCX/ODT alle Feld- und Kopfzeilenvarianten | Muster 4, Fallgrube 6 | Schicht L deckt weniger ab als gedacht; Rohschicht R muss die Lücke tragen, Zoo zeigt es |
| A6 | `cryptography` (über pdfminer.six) lässt sich unter der geltenden `exclude-newer`-Grenze auflösen | Standard Stack | Grenze muss verschoben werden (Owner-Entscheid, wie am 11.12. schon einmal geschehen) |
| A7 | Die Entkopplung von `sandbox/profiles.py` ist verhaltensneutral | Fallgrube 1 | Phase-2-Tests schlagen an; der Umbau wird grösser als eine Welle 0 |
| A8 | Ein Fund auf einer Seite ohne Schwärzungsfläche ist möglich und darf nicht ausgeschlossen werden | Fallgrube 9 | Falls der Owner die Abdeckung kürzt, sinkt die Aussagekraft des Prüfers |

---

## Open Questions (RESOLVED)

> **RESOLVED am 17.12.2026.** Alle sieben Fragen sind durch `05-CONTEXT.md` beantwortet:
> Q1 durch D-05-01 (beide Wege, PDF und DOCX/ODT, in Phase 5 fertig), Q2 durch D-05-02
> (Positionsregel wie vorgeschlagen, mit Sonderbehandlung kurzer Werte und nicht sichtbarer Lagen),
> Q3 durch D-05-03 (erst messen, eigene Messwelle amd64 und arm64, Kürzung nur durch den Owner),
> Q4 durch D-05-05 (rapidocr nur als Rückfallweg vormerken, nicht bauen), Q5 durch D-05-04
> (pypdfium2 freigegeben mit Pin, Rad-sha256, PDFIUM_INFO im Protokoll, Jail mit deny_connect und
> Landlock), Q6 durch D-05-06 (Digest nur zur Laufzeit, nie im Protokoll, nie im Log) und Q7 durch
> D-05-07 (eigene 05-TEXTS-Runde mit Owner-Freigabe vor dem Bau, DE/EN/FR). Die Abschnitte unten
> bleiben als Begründung stehen; die Empfehlungen sind keine offenen Punkte mehr.

1. **Q1: Gilt der Prüfer auch für die Office-Datei, oder nur für die Ausgabe-PDF?**
   - Was wir wissen: Phase 7 verlangt in Erfolgskriterium 1 ausdrücklich "in Office-Datei **und** Ausgabe-PDF 0 Funde".
   - Was unklar ist: Ob Phase 5 beide Wege schon fertig baut oder den Office-Weg nur vorbereitet.
   - Empfehlung: beide Wege in Phase 5 bauen (Schichten R und L decken Office ab), sonst entsteht in Phase 7 ein Prüfer, der nicht vorher kalibriert wurde, was der Phasenreihenfolge widerspricht.

2. **Q2: Ist die Positionsregel aus Muster 7 so richtig?** (Roadmap-Rechercheflagge "Regel für erlaubte Vorkommen abgelehnter gleicher Werte")
   - Was wir wissen: Die Prüf-UI bietet "für alle gleichen Funde", also ist `R(v)` nicht leer nur dann, wenn der Mensch bewusst einzelne Vorkommen stehen lässt.
   - Was unklar ist: ob der Owner die strengere Variante will (ein abgelehntes Vorkommen eines Wertes, der anderswo angenommen wurde, ist in der Prüf-UI gar nicht erlaubt, dann entfällt die ganze Regel), oder die hier vorgeschlagene Positions-Erlaubnisliste.
   - Empfehlung: Owner fragen. Die strengere Variante wäre einfacher und sicherer, nimmt dem Menschen aber eine Freiheit.

3. **Q3: Volle OCR-Abdeckung auch bei 300 Seiten?**
   - Was wir wissen: "Qualität vor Aufwand" spricht für alle Seiten; gemessen ist nichts.
   - Empfehlung: zuerst messen (eigene Messwelle, amd64 und arm64), dann entscheiden. Nicht still kürzen.

4. **Q4: Zweite OCR-Maschine, falls Tesseract den Zoo-Recall nicht erreicht?**
   - Was wir wissen: `rapidocr-onnxruntime` käme ohne neue C-Abhängigkeit aus (onnxruntime ist über PyMuPDF im Image), bräuchte aber gepinnte Modelldateien mit sha256 und eine deutsche Qualitätsmessung.
   - Empfehlung: erst messen, dann fragen. Als Rückfallweg im Plan vormerken, nicht vorab bauen.

5. **Q5: PDFium als vorgebaute Fremdbinärdatei im Image.**
   - Was wir wissen: pypdfium2 liefert PDFium 159.0.8149.0 aus `bblanchon/pdfium-binaries`.
   - Empfehlung: annehmen, mit Pin, Rad-Hash im Lock, Fassung im Protokoll und Jail ohne Netz. Owner soll es bewusst freigeben, wie bei jedem Paket-Tor.

6. **Q6: Darf der Diagnose-Digest eines Fundes in die Antwort des Kindes?**
   - Was wir wissen: PROJECT.md verbietet "Hashes einzelner Werte" **im Protokoll**.
   - Empfehlung: Digest nur zur Laufzeit und nur im Container-internen Prüfergebnis, nie im Protokoll-PDF/JSON und nie in einem Log. Owner bestätigen lassen.

7. **Q7: Was sieht der Nutzer bei einem Fund?**
   - Was wir wissen: keine Ausgabe, kein Schalter. Der Text muss DE/EN/FR vorliegen und darf den gefundenen Wert nicht nennen.
   - Empfehlung: ein Wort je Ursache (`leak`, `blind`, `failed`) plus Hinweis, welche Schicht und welche Seite, und der Weg zurück in die Prüf-UI. Gehört in die 05-TEXTS-Runde mit Owner-Freigabe.

---

## Sources

### Primary (HIGH confidence, in dieser Sitzung gemessen)

- Lokale Wegwerf-Umgebung 17.12.2026 mit pypdf 7.2.0, pdfminer.six 20260107, pypdfium2 5.15.2, rapidfuzz 3.14.6: API-Listen (`PdfReader`, `PageObject`, `PdfTextPage`, `PdfDocument`, `PdfBitmap`), `pypdfium2.version.PDFIUM_INFO = 159.0.8149.0@sourcebuild-toolchained`, `ScoreAlignment`-Felder, Laufzeitmessung des Abgleichs
- Von Hand geschriebene Probe-PDF (kein PyMuPDF, kein pikepdf): Extraktor-Unterschied bei ActualText, Rohsuche vor und nach Entpacken, Hexform, Form XObject, `%%EOF`-Zählung
- PyPI JSON-API 17.12.2026 für pypdf, pdfminer.six, pypdfium2, rapidfuzz, python-docx, odfpy, cryptography: Fassungen, Daten, Lizenzen, Abhängigkeiten, Radlisten (cp313 bzw. py3-none für x86_64 und aarch64), Ersterscheinung und Release-Zahl
- OSV-API 17.12.2026: 0 Advisories für alle genannten Fassungen
- Repo-Quellen: `backend/src/pii_redaction_backend/sandbox/profiles.py`, `workers/child.py`, `workers/soffice.py`, `index/normalize.py`, `api/output.py`, `runner/runner.py`, `tests/test_boundary.py`, `tests/canaries.py`, `tests/test_canary_hygiene.py`, `tests/test_dependencies.py`, `backend/pyproject.toml`
- Projektunterlagen: `.planning/PROJECT.md`, `.planning/REQUIREMENTS.md` (LEAK-01 bis LEAK-04), `.planning/ROADMAP.md` (Phasen 3 bis 7), `.planning/research/STACK.md` (über CLAUDE.md), `.planning/phases/03-.../03-RESEARCH.md`

### Secondary (MEDIUM confidence)

- pypdfium2-Dokumentation (readthedocs, `python_api.html`): `render(scale=...)`, `get_text_bounded`, `get_charbox(index, loose=False)`, `count_rects`, `get_rect`, `search`, `count_attachments`, `get_metadata_dict`, `get_toc`, `init_forms`
- help.libreoffice.org, "File Conversion Filter Names": `txt:"Text (encoded):UTF8"` als Writer-Textexport
- ask.libreoffice.org, "convert-to txt:Text does nothing": PDF landet in Draw, kein txt-Ausgabefilter, Writer-PDF-Import erzeugt leeren Text
- collaboraonline.com, "LibreOffice now uses pdfium to render inserted PDF images": PDFium in LibreOffice

### Tertiary (LOW confidence, zu prüfen)

- Annahme, dass Tesseract/Leptonica PPM liest (A1): im Container belegen
- Annahmen zu OCR-Laufzeit und Auflösung (A2, A3): im Container messen
- Vollständigkeit des LibreOffice-Textexports für Felder und Kopfzeilenvarianten (A5): gegen Zoo-Dateien messen

---

## Metadata

**Confidence breakdown:**
- Werkzeugwahl und Trennmatrix: **HIGH** - alle vier Pakete lokal installiert, API gegengelesen, Unabhängigkeit der Maschinen an einer eigenen Datei gemessen
- Importgrenze und Fallgrube 1: **HIGH** - die problematischen Importe stehen nachweisbar im Repo
- Sechs Schichten und Positivkontrolle: **HIGH** im Grundsatz (zwei gemessene Belege), **MEDIUM** im Zuschnitt der Schichten L und P
- Positionsregel und Schwellen: **MEDIUM** - durchdacht und begründet, aber nicht am Zoo kalibriert (Zoo existiert noch nicht)
- OCR-Weg, Laufzeit, RAM-Grenzen: **LOW** - keine Container-Messung möglich auf diesem Rechner
- Paketlage und Advisories: **HIGH** (PyPI und OSV abgefragt), **MEDIUM** bei der Auflösbarkeit unter der geltenden `exclude-newer`-Grenze

**Research date:** 2026-12-17
**Valid until:** 2027-01-16 (30 Tage). Früher neu prüfen, falls die `exclude-newer`-Grenze verschoben wird oder rapidfuzz 4.0.0 bzw. pypdf 7.4.x ins Paket-Tor sollen.
