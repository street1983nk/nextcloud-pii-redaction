# Phase 3: Positionsindex und Dokumentmodell - Research

**Researched:** 2026-12-16
**Domain:** Textextraktion mit Positionen (PyMuPDF 2.1 / MuPDF 1.28.6), DOCX/ODT-XML mit lxml 6.1.3, Unicode-Normalisierung mit Rückabbildung, Erkennen nicht angezeigter Inhalte, eingebaute OCR
**Confidence:** HIGH für das PDF-Verhalten (in dieser Sitzung mit PyMuPDF 2.1 aus dem Spike-venv gemessen), MEDIUM für DOCX/ODT-Teile und Anzeigeregeln (Spezifikationswissen, nicht an Word-/LibreOffice-Dateien gemessen), LOW für OCR-Laufzeit und RAM (kein Tesseract lokal, Messung im Container nötig)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Hinweis-Darstellung (DOC-03)
- **D-03-01 (Owner 16.12.2026):** Eigener Sammelbereich "Nicht sichtbare Inhalte" auf der Prüfseite, je Hinweis mit Sprung zur Fundstelle. Die Platzhalter-Kopie lässt sich erst anlegen, wenn der Prüfer den Bereich zur Kenntnis genommen hat (Haken); die Pflicht gilt nur, wenn Hinweise existieren. Texte DE/EN/FR, Playwright-Bilder wie in Phase 2.

#### OCR-Einbindung (DOC-04)
- **D-03-02 (Owner 16.12.2026):** Eingebettete Bilder in Text-PDFs werden immer automatisch in den Index aufgenommen, ohne Größenschwelle und ohne Schalter. Ehrliche Fortschrittsanzeige; RAM-Wächter und Ein-Auftrag-Regel aus Phase 2 gelten unverändert. Begründung: Leckrate-0-Regel und "bestes Ergebnis vor Aufwand".

#### Index-Lebensdauer (DOC-01)
- **D-03-03 (Owner 16.12.2026):** Der Index lebt genau so lange wie der Auftrag, im Auftragsspeicher des Backends, und wird mit dem Auftrag gelöscht. Kein Zwischenspeicher über Aufträge hinweg, kein zweiter Aufbewahrungsort für Dokumenttext.

#### Metadaten-Umfang (DOC-03)
- **D-03-04 (Owner 16.12.2026):** Breiter Umfang: Dokumenteigenschaften (Autor, Firma, Zeiten), Kommentare, Änderungsverfolgung, XMP/Info, eingebettete Objekte und Anhänge erscheinen als Hinweis. Leitsatz: alles, was die Schwärzung später entfernt, wird vorher gezeigt.

### Feststehende Bezugspunkte (aus früheren Phasen, nicht neu entscheiden)
- Prüfseite arbeitet mit Backend-PNG je Seite plus Overlay in PDF-Punkten (Entscheid in STACK.md); der Index muss Rechtecke in diesem Koordinatensystem liefern.
- Stack: PyMuPDF für PDF-Positionen und eingebaute OCR, lxml für DOCX/ODT-XML, LibreOffice-Vorschau-PDF für DOCX/ODT; pypdfium2/Tesseract-CLI bleiben die unabhängigen Prüfer (Gegenprobe-Regel).
- Alle Parser laufen in den Phase-2-Jails (Profile, RLIMIT, oom_score_adj, seccomp inkl. L-02-19-Fix); neue Arbeitsschritte brauchen ein passendes Profil.
- Nutzersichtbare Texte dreisprachig, 02-TEXTS-Muster; Vertragstor und Playwright-Raster aus 02-39 erweitern statt umbauen.

### Claude's Discretion
Kein eigener Abschnitt im CONTEXT. Offen und damit Planer-Spielraum: Dateiformat des Index, Schnitt der Kind-Prozesse und Profilnamen, Liste der Hinweistypen (geschlossene Wortliste), Transportweg der Hinweise zur PHP-App, Darstellung der Fundstelle beim Sprung.

### Deferred Ideas (OUT OF SCOPE)
- Abbildung DOCX/ODT-Fund auf Vorschau-Kästchen im Detail: Verfahren über Nachher-Rendering nur VORBEREITEN, Festlegung laut Roadmap in Phase 7.
- Nutzerhinweis, wenn LibreOffice ein überzogen großes Bild verwirft (AR-02-10-Restwirkung): eigener Punkt, sobald diese Phase die Hinweis-Fläche baut; im Plan als möglicher Hinweistyp prüfen, aber kein eigenes Erkennen erzwingen.
- Erkennung selbst (DET-01..03) bleibt Phase 8; dort gilt die Vorgabe offline.configure() plus absolute Modellpfade (Auditor-Hinweis 15.12.).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| DOC-01 | Ein einziger Positionsindex je Dokument trägt Anzeige, Suche, Erkennung und Schwärzung (PDF Zeichen-Boxen, DOCX/ODT Textstrom mit Quellanker über alle Teile) | Datenmodell "Index" (Muster 1), rawdict mit `clip=INFINITE_RECT()` und Drehmatrix (Fallgruben 1, 2), Teile-Liste DOCX/ODT mit Anker `(Teil, getpath, text/tail/@attr, Offset)` (Muster 3), Rundweg-Test (Validation) |
| DOC-02 | Normalisierung (Ligaturen, weiche Trennstriche, geschützte Leerzeichen, Nullbreite) mit Rückführung auf Originalpositionen | Gemessenes Verhalten der Sonderzeichen in rawdict (Tabelle "Gemessen"), Offset-Karte normalisiert zu roh (Muster 2), Nullbreite-Boxen (Fallgrube 4) |
| DOC-03 | Unsichtbare Inhalte erkannt und als Hinweis gezeigt | Signaltabelle je Fall und Format (Muster 4), OCG-Befund (Fallgrube 3), ActualText (Fallgrube 5), Metadaten-Quellen (D-03-04), Hinweise als geschlossene Wortliste ohne Text (Muster 5) |
| DOC-04 | Bilder in Text-PDFs per OCR in die Erkennung | `get_textpage_ocr` partiell, `tessdata` immer explizit (Fallgrube 6), eigenes Profil mit gemessener Grenze (Muster 6), Herkunft "ocr" im Index |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- Kein Dokumentinhalt, kein Fund, keine Telemetrie verlässt den Server. `state.db` hat keine Spalte für Dokumenttext, Dateinamen oder Pfade (schema.sql, test_store_schema.py); das gilt auch für neue Hinweis-Daten.
- Bestes Ergebnis vor Aufwand; jede Qualitätsentscheidung mit Leckrate/Recall belegen.
- Tech-Stack fest: PyMuPDF 2.1, lxml 6.1.3 (Parser nur über `intake.xmlcheck.make_parser`), Tesseract 5.5.0 Debian gepinnt, LibreOffice headless; pypdfium2 und Tesseract-CLI sind dem Prüfer vorbehalten.
- Alles, was eine fremde Datei anfasst, läuft im Kind-Prozess mit Jail-Profil (D-02-05, D-02-07: feste Konstanten, Änderung nur als geprüfter Commit). Der Server-Prozess parst keine Nutzerdatei (T-02-15, T-02-49), er liest nur geschlossene Antworten der Kinder und prüft sie erneut.
- RAM-Wächter, nie zwei Aufträge parallel; Grenzen werden gemessen (1,5 x VmPeak, Muster AR-02-12), nicht geschätzt.
- Nutzersichtbare Texte DE/EN/FR im Gleichstand, echte Umlaute, keine Gedankenstriche, keine Emojis; 02-TEXTS-Muster, Vertragstor `test_playwright_contract.py`.
- Qualitäts-Gates: ruff-Vollsatz, pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`), vulture lokal grün; Commits nur als street1983nk, ohne "closes #N".
- Gegenprobe nie mit dem Muster der Umsetzung: Testdateien für versteckte Inhalte nicht mit derselben PyMuPDF-API bauen, mit der der Index sie findet.
- UI-Abnahme gemeinsam per Playwright (3 Breiten, hell/dunkel).
- Security hat höchste Priorität: secure-phase zum Phasenabschluss, offene Threats blockieren.

## Summary

Der Positionsindex ist kein neues Paket, sondern ein neuer Kind-Arbeitsschritt im bestehenden Phase-2-Gerüst: ein Kind liest die Quelle (PDF) bzw. Quelle plus LibreOffice-Vorschau-PDF (DOCX/ODT), schreibt den Index in `work/<job>/` und gibt dem Server nur eine geschlossene Antwort aus Wörtern und Zahlen (Hinweise, Seiten, Zeichenzahl). Damit erfüllt D-03-03 sich fast von selbst: `purge` löscht `work/<job>` bereits heute (runner.py `_purge`).

Die wichtigsten Befunde stammen aus Messungen in dieser Sitzung mit PyMuPDF 2.1 (MuPDF 1.28.6). Drei davon ändern den Spike-Ansatz `char_index()` grundlegend: (1) `page.get_text("rawdict")` schneidet ohne `clip` auf die CropBox zu, Text außerhalb der Seite fehlt dann **unabhängig** vom Flag `TEXT_MEDIABOX_CLIP`; nur `clip=pymupdf.INFINITE_RECT()` liefert ihn. (2) Text in einer ausgeschalteten Ebene (OCG) fehlt in rawdict, `get_texttrace()` und `get_bboxlog()` vollständig; `doc.set_layer(-1, on=...)` hilft nicht, `doc.set_layer_ui_config(n, action=0)` oder das Entfernen von `/OCProperties` in einer Speicherkopie macht ihn sichtbar. (3) Die rawdict-Boxen stehen im **ungedrehten**, CropBox-bezogenen Raum; auf einer um 90 Grad gedrehten Seite liegt das gerenderte Bild ganz woanders, die Anzeige braucht `Rect(bbox) * page.rotation_matrix`. Dazu: Ligaturen bleiben mit dem Standard-Flag als ein Zeichen U+FB01 mit einer Box; weicher Trennstrich, NBSP, ZWSP, ZWJ und BOM kommen als eigene Zeichen mit eigener Box an und brechen `search_for()` und `words`; ActualText ersetzt die sichtbaren Glyphen im Text, die überzähligen Zeichen bekommen Boxen der Breite 0.

Für DOCX/ODT trägt der Index einen Textstrom mit Anker `(Teil, lxml-getpath, text|tail|@Attribut, Offset)` über alle Text tragenden Teile, und zusätzlich den Zeichenindex des Vorschau-PDF im selben Format wie bei Text-PDF. Die Zuordnung zwischen beiden wird in Phase 3 nur als Kandidatenliste vorbereitet, nicht entschieden (Deferred). OCR läuft über `page.get_textpage_ocr(full=False, tessdata=<fest>)`, das seit PyMuPDF 1.27.2 alle Flächen außerhalb lesbaren Texts erfasst (also auch Vektortext) und die Ergebnisse in dieselbe TextPage hängt.

**Primary recommendation:** Ein Index-Kind je Auftrag (neues Profil, Grenzen per Leiter gemessen) baut aus rawdict mit `clip=INFINITE_RECT()` und `TEXTFLAGS_RAWDICT` eine spaltenweise Zeichentabelle (roh) plus eine Offset-Karte für den normalisierten Strom; Sichtbarkeit wird je Zeichen aus belegten Signalen (CropBox, alpha, char_flags, Farbe, Zeichenreihenfolge, OCG-Differenzlauf, ActualText-Differenzlauf) klassifiziert, nicht aus einer einzigen Heuristik.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Zeichen-Boxen PDF, Normalisierung, Sichtbarkeitsklassen | Backend-Kind (Jail, neues Profil) | nicht zutreffend | Fremde Datei, C-Parser: nur im Kind (T-02-15) |
| OCR eingebetteter Bilder | Backend-Kind (Jail, eigenes oder gleiches Profil) | nicht zutreffend | MuPDF-eingebaute Tesseract im Python-Prozess, braucht eigenes RAM-/Zeitbudget |
| DOCX/ODT-Textstrom mit Anker, Metadaten-Hinweise | Backend-Kind (Jail) | nicht zutreffend | lxml auf fremdem XML |
| Index-Ablage | Backend-Auftragsspeicher `work/<job>/` | nicht zutreffend | D-03-03; `purge` löscht den Ordner |
| Hinweisliste (Wörter, Seiten, Rechtecke) | Backend-Server prüft Kind-Antwort | PHP-App speichert nur Wörter und Zahlen | Kein Text in `state.db` oder Nextcloud-DB |
| Seitenbilder für den Sprung | Backend-Kind `render` | PHP-Controller (Rechteprüfung, no-store) | Bestehender Weg `GET /jobs/{id}/pages/{n}.png` |
| Sammelbereich, Haken, Sperre der Kopie | Browser (Vue) | PHP-Controller erzwingt die Sperre serverseitig | Haken nur im Browser wäre umgehbar |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| PyMuPDF | 2.1 (bereits gepinnt, MuPDF 1.28.6) | rawdict-Zeichenboxen, texttrace, bboxlog, OCG-Steuerung, Metadaten, eingebaute OCR | Gleiche Engine wie Anzeige (Backend-PNG) und spätere Schwärzung [VERIFIED: pyproject.toml, Probe in dieser Sitzung] |
| lxml | 6.1.3 (bereits gepinnt) | DOCX/ODT-Teile lesen, `getroottree().getpath()` als Anker | Einziger Parser über `intake.xmlcheck.make_parser()` [VERIFIED: Codebasis] |
| Tesseract-Daten | `tesseract-ocr-deu/eng/fra` 1:4.1.0-2, `TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata` (Dockerfile) | Sprachdaten für die MuPDF-OCR | Bereits im Image seit Plan 02-35 [VERIFIED: Dockerfile Zeilen 80 bis 157] |
| Python-Standardbibliothek | `unicodedata`, `array`, `json`, `zipfile` | Normalisierung, kompakte Spalten, Antworten | Keine neue Abhängigkeit nötig |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pikepdf | 10.17.0 (gepinnt) | optional: Revisionen, `/PieceInfo`, Struktur-Alt-Texte als Hinweisquelle | Nur wenn PyMuPDF ein Metadatum nicht liefert; nicht für Text |
| odfpy | 1.4.1 | **nicht** im Index | bleibt Prüfer (Gegenprobe-Regel) |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| rawdict | `page.get_texttrace()` | texttrace liefert Glyphen mit `seqno`, `type` (3 = unsichtbar), `opacity`, aber keine Zeilen-/Blockstruktur und keine Ligaturbehandlung; gut als **Zusatzsignal** für Reihenfolge, nicht als Index |
| `get_textpage_ocr(full=False)` | eigenes Rendern nur der Bildflächen (`get_image_info`) plus `Pixmap.pdfocr_tobytes` | schneller bei kleinen Bildern, aber eigene Koordinatenrückrechnung (Drehung, Clip), und Vektortext würde nicht erfasst |
| eigene Offset-Karte | spaCy `Alignment` / Paket `tokenizations` | neue Abhängigkeit für ein Problem von ca. 60 Zeilen; die Karte muss ohnehin Nullbreite und Mehrfachzuordnung kennen |

**Installation:** keine. Alle Bibliotheken sind gepinnt und im Image.

## Package Legitimacy Audit

Diese Phase installiert keine neuen Pakete. PyMuPDF 2.1, lxml 6.1.3 und pikepdf 10.17.0 sind seit Phase 1/2 gepinnt und durch das Release-Gate gegangen; Tesseract-Pakete sind Debian-gepinnt.

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| (keine neuen) | nicht zutreffend | nicht zutreffend | nicht zutreffend | nicht zutreffend | nicht ausgeführt, nicht nötig | nicht zutreffend |

**Packages removed due to slopcheck [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

## Architecture Patterns

### System Architecture Diagram

```
claim(analyze) ──> fetch ──> precheck-Kind ──> [DOCX/ODT: sanitize-Kind ──> soffice-Kind ──> Vorschau-PDF]
                                                              │
                     Quelle PDF ──────────────────────────────┤
                                                              v
                                   index-Kind (neues Profil, Jail, deny_connect)
                                   ├─ PDF-Weg: je Seite
                                   │    rawdict(clip=INFINITE, Flags) ──> Zeichen roh + Boxen (ungedreht)
                                   │    Zusatzläufe: OCG-alle-an, IGNORE_ACTUALTEXT, bboxlog/texttrace
                                   │    ──> Sichtbarkeitsklasse je Zeichen
                                   │    Bilder/Vektor/U+FFFD vorhanden? ──> get_textpage_ocr(partial) ──> Zeichen Herkunft "ocr"
                                   ├─ DOCX/ODT-Weg: alle Text tragenden Teile (lxml)
                                   │    ──> Textstrom mit Anker (Teil, getpath, text|tail|@attr, Offset)
                                   │    ──> Anzeigeregeln (vanish, titlePg, evenAndOdd, display=none ...)
                                   │    + Vorschau-PDF wie PDF-Weg ──> Kandidaten XML-Spanne -> Vorschau-Zeichen (nur vorbereitet)
                                   ├─ Normalisierung: roh -> normalisiert + Offset-Karte
                                   ├─ Metadaten-Hinweise (Info, XMP, Anhänge, Annotationen, Kommentare, Änderungen ...)
                                   v
                     work/<job>/index/*  (Dokumenttext, nur für spätere Kinder)
                     work/<job>/hints.json (geschlossene Antwort: Wörter + Zahlen)
                                   │
                     Server liest hints.json, prüft Wörter/Zahlen ──> ack(review, hints) ──> PHP-DB (ohne Text)
                                   │
                     render-Kind: Seiten-PNG ──> Prüfseite: Sammelbereich "Nicht sichtbare Inhalte", Haken, Sprung (Seite + Rechteck)
purge ──> rm -r work/<job>  (Index weg, D-03-03)
```

### Recommended Project Structure
```
backend/src/pii_redaction_backend/
├── index/                 # reine Logik, ohne Prozessstart, unit-testbar
│   ├── model.py           # Datenklassen, geschlossene Wortlisten (Herkunft, Sichtbarkeit, Hinweistyp)
│   ├── normalize.py       # roh -> normalisiert + Offset-Karte, Rückabbildung Spanne -> Zeichen -> Flächen
│   ├── pdf.py             # rawdict/texttrace/bboxlog-Läufe, Sichtbarkeit, OCR-Einbindung
│   ├── office.py          # DOCX/ODT-Teile, Anker, Anzeigeregeln, Metadaten
│   └── store.py           # Schreiben/Lesen der Index-Dateien (spaltenweise), Größenprüfung
├── workers/index.py       # Kind-Einstieg: python -I -m ...workers.index <src> <fmt> <preview_pdf|-> <outdir>
└── sandbox/profiles.py    # neues Profil "index" (und ggf. "index_ocr"), Werte nach Messung
```

### Pattern 1: Ein Index, vier Nutzer
**What:** Eine Zeichentabelle je Dokument; alles andere sind Sichten darauf.
- **Roh-Zeichen** (eine Zeile je extrahiertem Zeichen): `unit` (Seite bzw. XML-Textknoten), `c` (Codepunkt), `origin` (page, annotation, widget, ocr, actualtext, xml), `visibility` (geschlossene Wortliste), bei PDF `x0 y0 x1 y1` in ungedrehten, CropBox-bezogenen PDF-Punkten, bei XML `(part_id, node_id, slot, offset)`.
- **Seiten:** `n`, `width_pt`, `height_pt`, `rotation`, `rotation_matrix` (6 Zahlen). Anzeige = Box x `rotation_matrix` x `dpi/72`.
- **Normalisierter Strom** für Suche und Erkennung: ein `str` plus `norm_to_raw: array('i')` (und Zeilen-/Seitengrenzen als Trennzeichen mit Rohindex -1).
- **Flächen** (Anzeige und spätere Schwärzung): aus einer Rohzeichenmenge je Zeile die Vereinigung der Boxen. Die Funktion "Spanne -> Flächen" ist genau **eine** Funktion, die Anzeige und Schwärzung beide aufrufen (Kern von "die Oberfläche markiert nie etwas anderes, als die Schwärzung entfernt").
**Speicherform:** Spalten als `array('f')`/`array('i')` je Seite in Binärdateien plus kleine JSON-Kopfdatei. Grund: 300 Seiten x ca. 3000 Zeichen = ca. 0,9 Mio. Zeichen; als JSON mit Boxen ca. 60 bis 90 MB, als float32-Spalten ca. 15 MB [ASSUMED: Schätzung, nicht gemessen]. Das Profil braucht dafür eine passende `file_size`.

### Pattern 2: Normalisierung mit Offset-Karte
**What:** Rohzeichen in Gruppen (Basiszeichen plus folgende kombinierende Zeichen, `unicodedata.combining`) zerlegen, jede Gruppe einzeln normalisieren, jedes Ausgabezeichen auf alle Rohindizes der Gruppe zeigen lassen.
- Ligaturen U+FB00 bis U+FB06: NFKC, 1 roh -> 2 bis 3 normalisiert, alle zeigen auf dasselbe Rohzeichen (eine Glyphenbox).
- U+00AD (weicher Trennstrich), U+200B, U+200C, U+200D, U+2060, U+FEFF: entfallen im normalisierten Strom; sie bleiben Rohzeichen mit eigener Box.
- U+00A0, U+202F, U+2007: zu U+0020, 1:1.
- Zeilenende-Silbentrennung: ein harter `-` am Zeilenende vor Kleinbuchstaben wird **nicht** gelöscht, sondern die Erkennung bekommt ein Muster mit optionalem `-` plus Trennzeichen (wie Spike `pattern_for`). Begründung: "Müller-\nLüdenscheidt" darf nicht zu "MüllerLüdenscheidt" werden.
- Groß/Klein: getrennte Sicht `casefold`, wieder mit Karte (ß -> ss ändert die Länge); nie `re.IGNORECASE` als Ersatz verwenden.
**Rückabbildung:** normalisierte Spanne `[s, e)` -> Rohindizes = `min(map[s..e))` bis `max(map[s..e))` **einschließlich** aller dazwischenliegenden entfallenen Rohzeichen (sonst bleibt ein U+00AD mitten im Namen ungeschwärzt stehen).

```python
# Source: eigener Entwurf auf Basis der Messung in dieser Sitzung (kein Bibliothekscode)
import unicodedata

DROP = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")
SPACE = frozenset("\u00a0\u202f\u2007")


def normalize(raw: str) -> tuple[str, list[tuple[int, int]]]:
    """Normalisierter Text plus je Ausgabezeichen die Rohgruppe [start, end)."""
    out: list[str] = []
    groups: list[tuple[int, int]] = []
    i = 0
    while i < len(raw):
        j = i + 1
        while j < len(raw) and unicodedata.combining(raw[j]):
            j += 1
        group = raw[i:j]
        if group not in DROP:
            text = " " if group in SPACE else unicodedata.normalize("NFKC", group)
            for ch in text:
                out.append(ch)
                groups.append((i, j))
        i = j
    return "".join(out), groups


def raw_span(groups: list[tuple[int, int]], start: int, end: int) -> range:
    """Rohindizes einer normalisierten Spanne, entfallene Zeichen dazwischen eingeschlossen."""
    return range(groups[start][0], groups[end - 1][1])
```

### Pattern 3: DOCX/ODT-Textstrom mit Quellanker
**What:** Jedes Text tragende Stück bekommt den Anker `(part, path, slot, offset)`: `part` = Name im ZIP, `path` = `root.getroottree().getpath(el)` (gemessen: liefert z. B. `/w:document/w:body/w:p[1]/w:r/w:t` bzw. `/office:document-content/office:body/office:text/text:p[2]`), `slot` = `text`, `tail` oder `@{ns}name` (Attributwerte!), `offset` im Textknoten. ODF hält Text gemischt in `.text` und `.tail` (Spans, `text:s`, `text:tab`, `text:line-break`); `text:s c="3"` erzeugt drei Leerzeichen ohne eigenen Quelltext: synthetische Zeichen mit Anker auf das Element und `offset=None`.
**Text tragende Teile (DOCX):** `word/document.xml`, `header*.xml`, `footer*.xml`, `footnotes.xml`, `endnotes.xml`, `comments.xml`, `glossary/document.xml`, `charts/chart*.xml` (`c:v`, `c:tx`, Zwischenspeicher), `diagrams/data*.xml` und `diagrams/drawing*.xml` (SmartArt, `a:t`), `customXml/item*.xml` (Datenbindung), `docProps/core.xml`, `app.xml`, `custom.xml`, `word/people.xml`, `word/settings.xml` (`w:docVars`, `w:attachedTemplate`), Beziehungsziele in `*.rels` (mailto). Innerhalb `document.xml` zusätzlich: `w:delText`, `w:instrText` und `w:fldSimple/@w:instr` (Feldcodes), `wp:docPr/@descr` und `@title` (Alternativtext), `w:sdtPr` (`w:alias`, `w:tag`), Textfelder doppelt in `mc:Choice` (`wps:txbx`) **und** `mc:Fallback` (`v:textbox`).
**Text tragende Teile (ODT):** `content.xml` (Fließtext, `office:annotation`, `text:tracked-changes`/`text:deletion`, `text:note`, `draw:text-box`, `text:hidden-text/@text:string-value`, `text:hidden-paragraph`, `text:conditional-text/@text:string-value-if-true|false`, `office:string-value`-Attribute von Variablen/Feldern, `svg:title`/`svg:desc`), `styles.xml` (Kopf-/Fußzeilen in `style:master-page`: `style:header`, `style:header-left`, `style:header-first`, `style:footer*`), `meta.xml`, `settings.xml`, `Object */content.xml`, `Thumbnails/thumbnail.png` (Bild, OCR-Kandidat, siehe Open Questions).
[ASSUMED: Teileliste aus ECMA-376/ODF-1.3-Wissen; gegen den Leck-Zoo aus Phase 4 und Word-/LibreOffice-Dateien belegen]

### Pattern 4: Sichtbarkeit je Zeichen aus belegten Signalen
| Fall | Format | Signal | Beleg |
|------|--------|--------|-------|
| außerhalb der Seite | PDF | Box schneidet `page.rect` (ungedreht: CropBox) nicht; nur sichtbar mit `clip=INFINITE_RECT()` | VERIFIED Probe |
| Render-Modus 3/7 (unsichtbar) | PDF | rawdict `alpha == 0` und `char_flags & 16 (FILLED) == 0`; texttrace `type == 3`; bboxlog `ignore-text` | VERIFIED Probe |
| Deckkraft 0 | PDF | rawdict `alpha == 0`, `char_flags` hat FILLED; texttrace `opacity == 0.0` | VERIFIED Probe |
| weißer Text | PDF | rawdict `color == 0xFFFFFF`; echter Nachweis "Farbe = Hintergrund" nur über Pixelvergleich im Seitenbild unter der Box | Farbe VERIFIED, Hintergrundvergleich ASSUMED |
| verdeckt (Fläche später gezeichnet) | PDF | `page.get_bboxlog()` liefert Zeichenreihenfolge (`fill-text`, `fill-path`, `fill-image`); Text, dessen Box in einem **späteren** `fill-path`/`fill-image` liegt. `char_flags & 1024` (FZ_STEXT_HIGHLIGHT) erscheint nur mit `TEXT_COLLECT_STYLES` und sagt nichts über die Reihenfolge | VERIFIED Probe |
| winzig | PDF | `size` unter Schwelle (z. B. < 1 pt) [Schwelle ASSUMED] | VERIFIED: size 0,5 wird geliefert |
| ausgeschaltete Ebene | PDF | Text fehlt im Standardlauf; Zweitlauf mit allen OCGs an (`set_layer_ui_config(n, action=0)` je Eintrag, oder `/OCProperties` in einer Speicherkopie auf `null`); Zeichen nur im Zweitlauf = Hinweis | VERIFIED Probe |
| ActualText weicht ab | PDF | Lauf mit und ohne `TEXT_IGNORE_ACTUALTEXT`; Unterschied = Hinweis; beide Fassungen in den Index | VERIFIED Probe |
| Annotationen/Formularfelder | PDF | in MuPDF 1.28 erscheinen FreeText- und Widget-Texte im normalen `get_text`; Herkunft über `annot.rect`-Schnitt bestimmen; Inhalte (`info["content"]`, Popup-Notizen, Feldwerte) zusätzlich als Metadaten | VERIFIED Probe |
| verborgener Text | DOCX | `w:vanish`, `w:specVanish`, `w:webHidden` im `w:rPr` (auch über Formatvorlagen geerbt!) | ASSUMED |
| verborgener Text | ODT | `text:display="none"` in Absatz-/Zeichenstil, `text:hidden-text`, `text:hidden-paragraph`, Abschnitt mit `text:display="none"` oder `text:condition` | ASSUMED |
| nicht angezeigte Kopf-/Fußzeile | DOCX | `w:headerReference w:type="first"` ohne `w:titlePg` in derselben `w:sectPr`; `w:type="even"` ohne `w:evenAndOddHeaders` in settings.xml; Kopf-Teil ohne Referenz | ASSUMED |
| nicht angezeigte Kopf-/Fußzeile | ODT | `style:display="false"` an `style:header`/`style:footer`; Master-Page ohne Nutzung | ASSUMED |
| weißer/winziger Text | DOCX/ODT | `w:color w:val="FFFFFF"` (gegen Seiten-/Schattierungsfarbe), `w:sz` sehr klein; `fo:color`, `fo:font-size` | ASSUMED |
| Kommentare, Änderungen | DOCX/ODT | `comments.xml`, `w:ins/w:del/w:moveFrom/*PrChange` mit `w:author`; `office:annotation`, `text:tracked-changes` | VERIFIED im Spike (Teile), Attribute ASSUMED |
| Metadaten | PDF | `doc.metadata`, `doc.get_xml_metadata()`, `doc.embfile_names()`, `doc.get_toc()`, Seitenlabels, Annotationen, Widgets, JavaScript, Revisionen (`doc.version_count`) | ASSUMED außer metadata/annots/widgets |

Ableitung: Die Sichtbarkeit wird nie aus einem Signal allein geschlossen; ein Zeichen kann mehrere Klassen tragen (Bitmaske, geschlossene Liste).

### Pattern 5: Hinweise als geschlossene Antwort
**What:** `hints.json` des Kindes enthält nur Wörter der geschlossenen Liste plus Zahlen: `{"type": "invisible_text", "page": 3, "rect": [x0,y0,x1,y1], "count": 12}` bzw. ohne `page/rect` für Teile ohne Lage (Dokumenteigenschaften, Kommentare ohne Anzeige). Der Server prüft Liste und Zahlenbereiche wie `_read_verdict`; die PHP-App prüft sie wie `ackReview` die Flags. Kein Dokumenttext, kein Autorname, kein Teilename (der Teilename `word/header2.xml` ist kein PII, aber die Regel "nur Wörter und Zahlen" bleibt einfacher prüfbar). Wortliste in `model.py` (Python) und `php/lib/Model/` (PHP) im Gleichstand, wie `Reason`.
Vorschlag für die Liste [Planer entscheidet die Wörter]: `offpage_text`, `invisible_text`, `transparent_text`, `white_text`, `covered_text`, `tiny_text`, `hidden_layer`, `actualtext_differs`, `annotation_text`, `form_field`, `attachment`, `hidden_text` (DOCX/ODT), `unused_header_footer`, `comments`, `tracked_changes`, `document_properties`, `xmp_metadata`, `embedded_object`, `alt_text`, `field_code`, `image_text_ocr`, `image_dropped` (AR-02-10, Deferred-Punkt prüfen).

### Pattern 6: OCR im Index
**What:** Je Seite mit Bild (`page.get_image_info()` nicht leer, auch Inline-Bilder), Vektorzeichnungen oder U+FFFD im Text: `tp = page.get_textpage_ocr(flags=..., language="deu+eng+fra", dpi=300, full=False, tessdata=TESSDATA)`, dann `page.get_text("rawdict", textpage=tp)`. Partielle OCR entfernt in einer temporären Kopie die lesbaren Spans, rendert die Seite und hängt die OCR-Wörter an dieselbe TextPage (Quelle: `pymupdf/utils.py` `partial_ocr`, gelesen). OCR-Zeichen erkennt man an der Schrift `GlyphLessFont` [CITED: pymupdf.readthedocs.io/en/latest/classes/page/text.html] und bekommen `origin = ocr`.
**dpi-Deckel:** `MAX_RENDER_PIXELS` (50 MP, intake/limits.py) gilt auch hier; bei großen Seiten dpi senken statt abbrechen, Hinweis bei gesenkter dpi.
**Profil:** Der bestehende Name `ocr` ist für die Tesseract-CLI gemessen (`python_child=False`, 1 GiB, 120 s, L-02-13). Die MuPDF-OCR läuft im Python-Kind mit PyMuPDF; dafür ein eigenes Profil anlegen und per Leiter messen (1,25/1,5/2 x VmPeak, Muster AR-02-12), nicht `ocr` umdeuten.
**Fortschritt:** `_report(job, stage, Stage.X, current, total)` kann schon Zähler; ein neues Stufenwort (z. B. `indexing`) braucht Gleichstand Python/PHP und Texte DE/EN/FR.
**Abgrenzung:** Die Leck-Nachprüfung (Phase 5) rendert mit pypdfium2 und ruft die Tesseract-CLI; sie importiert nichts aus `index/`.

### Anti-Patterns to Avoid
- **Spike-`char_index()` übernehmen:** ohne `clip` fehlt Text außerhalb der CropBox, ohne OCG-Zweitlauf fehlt Ebenentext, ohne Drehmatrix liegen Kästchen auf gedrehten Seiten falsch.
- **`page.search_for()` oder `get_text("words")` als Suche:** beide finden "Mustermann" nicht, wenn U+00AD oder U+200B darin steht (gemessen: `search_for("Mustermann") == []`).
- **`TEXT_PRESERVE_LIGATURES` abschalten:** dann bekommt `f` die ganze Glyphenbox und `i` eine Box der Breite 0 am rechten Rand (gemessen); die Normalisierung gehört in die Offset-Karte, nicht in die Extraktion.
- **`TEXT_DEHYPHENATE` setzen:** verschmilzt Zeilen in der Extraktion und zerstört die 1:1-Zuordnung Zeichen zu Box.
- **Hinweistexte mit Dokumentinhalt an PHP schicken:** verletzt "kein Text in der DB"; die Vorschau des versteckten Inhalts, falls gewünscht, nur live aus dem Backend mit `no-store`.
- **Fixtures für versteckte Inhalte mit `insert_text(render_mode=3, oc=...)` bauen und mit PyMuPDF finden:** gleiche Engine auf beiden Seiten verletzt die Gegenprobe-Regel; Testdateien als rohe Content-Streams (Standardbibliothek, wie `ci/make_fixtures.py`) bzw. im Container mit LibreOffice erzeugen.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Zeichenboxen aus Content-Streams | eigenen Content-Stream-Interpreter | PyMuPDF rawdict / texttrace | Schriftmatrizen, Type3, CID, Clipping |
| Zeichenreihenfolge für "verdeckt" | eigenes Parsen der Operatoren | `page.get_bboxlog()` | liefert `fill-text`, `fill-path`, `fill-image`, `ignore-text` in Malreihenfolge (gemessen) |
| OCR-Koordinaten in PDF-Punkte | eigenes Rendern + Skalieren + Drehen | `get_textpage_ocr` | erledigt Entdrehen (`remove_rotation`) und Rückskalierung |
| Unicode-Kompatibilitätszerlegung | eigene Ligaturtabelle | `unicodedata.normalize("NFKC", gruppe)` | Standard, vollständig |
| XML-Parser-Konfiguration | zweiter `XMLParser` | `intake.xmlcheck.make_parser()` / `parse_part()` | einzige geprüfte Stelle (XXE, DTD) |
| ZIP-Lesen | eigenes Entpacken | `zipcheck`/`xmlcheck.check_parts` Lesemuster mit Zähler | Bomben-Grenzen bereits belegt |

**Key insight:** Selbst zu bauen ist hier nur die Offset-Karte und die Klassifikation; jede Positionsangabe kommt aus MuPDF, damit Anzeige, Index und Schwärzung dieselbe Engine sehen.

## Runtime State Inventory

Nicht zutreffend (keine Umbenennung/Migration). Neu entsteht Laufzeitzustand: Index-Dateien in `work/<job>/`. Prüfen: (1) `purge` und `_fail`/`_Abort` löschen den Ordner bereits (`_remove`), aber `_fail` ruft nur `_remove_sources` (löscht `src*` und `pdf/`, **nicht** einen neuen Index-Ordner): der Planer muss `_remove_sources` bzw. den Fehlerpfad um den Index erweitern. (2) `ci/canary.sh` nimmt bisher nur `work/<job>/src` und die PNG aus; der Index enthält den Kanarienwert, solange der Auftrag in Prüfung ist: Ausnahme ausdrücklich benennen **und** nach `purge` Positivkontrolle, dass der Kanarienwert im Volume nicht mehr steht.

## Common Pitfalls

### Pitfall 1: Text außerhalb der Seite fehlt still
**What goes wrong:** `get_text("rawdict")` ohne `clip` liefert nur Zeichen, deren Box in der CropBox liegt (`utils.py`: `cb = page.cropbox`). Das Flag `TEXT_MEDIABOX_CLIP` abzuschalten reicht **nicht** (gemessen: Flags 135 ohne Clip-Flag, Text fehlt weiter).
**How to avoid:** immer `clip=pymupdf.INFINITE_RECT()`; Klassifikation "außerhalb" über Schnitt mit `page.rect`.
**Warning signs:** Fixture mit Text bei x = -400 erscheint nicht im Index.

### Pitfall 2: Gedrehte Seiten und CropBox-Versatz
**What goes wrong:** rawdict-Boxen sind ungedreht und CropBox-bezogen; das PNG ist gedreht (gemessen: Drehung 90, Text bei [200,278,246,306], Tinte im 72-dpi-Bild bei x 542 bis 556).
**How to avoid:** Index speichert ungedrehte Punkte (Raum von `get_text` und der späteren Schwärzung); Anzeige rechnet `Rect(box) * page.rotation_matrix * Matrix(dpi/72)` an genau einer Stelle. Rundweg-Test mit Drehung 0, 90, 180, 270 und versetzter CropBox.
**Warning signs:** Kästchen auf Querformat-Seiten liegen neben dem Text.

### Pitfall 3: Ausgeschaltete Ebenen sind für alle Text-APIs unsichtbar
**What goes wrong:** OCG mit `on: False`: Text fehlt in rawdict, texttrace und bboxlog (gemessen). `doc.set_layer(-1, on=[xref])` ändert nichts (gemessen, auch nach Speichern und Neuöffnen).
**How to avoid:** Zweitlauf auf einer Speicherkopie mit `set_layer_ui_config(n, action=0)` für jeden Eintrag von `layer_ui_configs()` oder `/OCProperties` des Katalogs auf `null` (beides gemessen: Text erscheint). Der zweite Weg erfasst auch OCGs, die nicht in `/Order` stehen [ASSUMED für diesen Teil]. Zeichen nur im Zweitlauf = `hidden_layer`. Abgleich der Läufe über (Codepunkt, gerundete Box).

### Pitfall 4: Zeichen mit Box der Breite 0
**What goes wrong:** ActualText-Überhang und aufgelöste Ligaturen liefern Boxen mit `x0 == x1` (gemessen). Eine Schwärzungsfläche nur aus solchen Zeichen entfernt nichts.
**How to avoid:** Flächen immer je Zeile als Vereinigung; besteht eine Spanne nur aus Breite-0-Zeichen, auf die Box des Nachbarzeichens bzw. die Span-Box ausweiten.

### Pitfall 5: ActualText versteckt den sichtbaren Text
**What goes wrong:** Mit Standardflags liefert MuPDF den ActualText ("Geheim Name") statt der gemalten Glyphen ("Sichtbar"); `search_for("Sichtbar") == []` (gemessen). Ein Name, der nur gemalt ist, wird übersehen; ein Name nur im ActualText erscheint ohne sichtbare Lage.
**How to avoid:** zwei Läufe (mit/ohne `TEXT_IGNORE_ACTUALTEXT`), beide Ströme in den Index, Unterschied als Hinweis.

### Pitfall 6: `get_tessdata()` startet eine Shell
**What goes wrong:** Ohne `tessdata`-Argument und ohne `TESSDATA_PREFIX` ruft PyMuPDF `subprocess.run('tesseract --list-langs', shell=1)` (Quelle `pymupdf/__init__.py` `get_tessdata`, gelesen). Im Jail heißt das: verbotener Prozessstart bzw. stilles Scheitern.
**How to avoid:** `tessdata` immer explizit aus einer Konstante übergeben; `TESSDATA_PREFIX` steht zwar in `EXTRA_ALLOWED`, verlass dich nicht darauf.

### Pitfall 7: OCR-Zeichenboxen sind Schätzungen
**What goes wrong:** Tesseract liefert Wortboxen; die Zeichenboxen im OCR-PDF (GlyphLessFont) sind gleichmäßig verteilt [ASSUMED]. Ein Teilstring eines OCR-Worts bekommt eine ungenaue Fläche.
**How to avoid:** Für Herkunft `ocr` immer ganze Wortboxen als Fläche, Herkunft im Index behalten; Phase 6 schwärzt Bildpixel ohnehin über `images=PIXELS`.

### Pitfall 8: Partielle OCR überlappt versteckte Textebenen
**What goes wrong:** Ein PDF mit Bild plus unsichtbarer Textschicht (Scanner-OCR, Render-Modus 3) zählt als Text-PDF. Partielle OCR entfernt die Spans, rendert das Bild und erkennt denselben Text erneut: doppelte Einträge an fast derselben Stelle.
**How to avoid:** beide behalten (Leckrate 0), Herkunft trennen, Dubletten nur für die Anzeige zusammenfassen; die Scan-Behandlung selbst ist Phase 12.

### Pitfall 9: Vererbte Formatierung in DOCX/ODT
**What goes wrong:** `w:vanish` oder weiße Farbe stehen oft in einer Formatvorlage (`styles.xml`, `w:rStyle`, `w:pStyle`, Standard `w:docDefaults`), nicht im Lauf.
**How to avoid:** Stilkette auflösen (Lauf -> Zeichenstil -> Absatzstil -> basedOn -> docDefaults); in ODT `style:parent-style-name` und automatische Stile. Fixture mit verborgenem Stil.

### Pitfall 10: Index im falschen Paket
**What goes wrong:** Der Sanitizer ersetzt ladende Felder durch ihr Ergebnis und entfernt OLE-Teile; LibreOffice rendert die bereinigte Kopie. Ein Index auf der bereinigten Kopie hat andere Anker als das Original, das Phase 7 schwärzt.
**How to avoid:** siehe Open Question 1; der Anker muss sich auf die Datei beziehen, die später geschwärzt wird.

### Pitfall 11: Ein XML-Anker, viele Vorschau-Stellen
**What goes wrong:** Kopf-/Fußzeilen erscheinen auf jeder Seite, Felder (Seitenzahl, Datum) erzeugen Vorschau-Text ohne XML-Gegenstück, LibreOffice trennt Silben mit Bindestrichen, die im XML fehlen, Kommentare erscheinen gar nicht.
**How to avoid:** Kandidatenliste 0..n je Spanne, nie "erste Fundstelle"; Spannen ohne Kandidaten als Hinweis ohne Lage (Sprung auf Absatz/Seite, falls bekannt).

### Pitfall 12: Server parst Index
**What goes wrong:** Der Index enthält fremden Text; liest der Server ihn, bricht T-02-15.
**How to avoid:** Server liest nur `hints.json` (kleine geschlossene Antwort, Größe begrenzt, Wörter gegen Liste); der Index ist Eingabe späterer Kinder.

## Code Examples

### Index-Lauf je Seite (PDF)
```python
# Source: Verhalten gemessen mit PyMuPDF 2.1 in dieser Sitzung; API laut pymupdf.readthedocs.io (page/text)
import pymupdf

FLAGS = pymupdf.TEXTFLAGS_RAWDICT  # 199: Ligaturen und Leerraum bleiben, Bilder aus


def chars(page: pymupdf.Page, *, ignore_actualtext: bool = False, textpage=None):
    flags = FLAGS | (pymupdf.TEXT_IGNORE_ACTUALTEXT if ignore_actualtext else 0)
    raw = page.get_text("rawdict", flags=flags, clip=pymupdf.INFINITE_RECT(), textpage=textpage)
    for block in raw["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for ch in span["chars"]:
                    yield ch["c"], ch["bbox"], span["color"], span["alpha"], span["char_flags"], span["size"], span["font"]
            yield "\n", None, None, None, None, None, None  # Zeilengrenze, Rohindex ohne Box
```

### Alle Ebenen an (Speicherkopie)
```python
# Source: gemessen in dieser Sitzung (set_layer(-1, on=...) wirkte NICHT)
def all_layers_on(doc: pymupdf.Document) -> pymupdf.Document:
    copy = pymupdf.open("pdf", doc.tobytes())
    copy.xref_set_key(copy.pdf_catalog(), "OCProperties", "null")
    return pymupdf.open("pdf", copy.tobytes())
```

### Malreihenfolge für "verdeckt"
```python
# Source: gemessen; get_bboxlog liefert (art, rect) in Malreihenfolge
log = page.get_bboxlog()
for i, (art, rect) in enumerate(log):
    if art == "fill-text":
        r = pymupdf.Rect(rect)
        covered = any(
            later[0] in ("fill-path", "fill-image") and pymupdf.Rect(later[1]).contains(r)
            for later in log[i + 1 :]
        )
```
Hinweis: `covered` ist ein Kandidat; ob die Fläche die Hintergrundfarbe hat oder ein sichtbares Logo ist, entscheidet erst der Vergleich mit dem Seitenbild [ASSUMED].

### OCR in dieselbe TextPage
```python
# Source: pymupdf/utils.py get_textpage_ocr (gelesen), Doku page/text
TESSDATA = "/usr/share/tesseract-ocr/5/tessdata"
tp = page.get_textpage_ocr(flags=FLAGS, language="deu+eng+fra", dpi=300, full=False, tessdata=TESSDATA)
ocr_and_text = list(chars(page, textpage=tp))  # OCR-Zeichen: span["font"] == "GlyphLessFont"
```

## Gemessen in dieser Sitzung (PyMuPDF 2.1, MuPDF 1.28.6, Standardflags 199)

| Eingabe | rawdict | `search_for` | Box |
|---------|---------|--------------|-----|
| "Ofﬁce" (U+FB01) | ein Zeichen U+FB01 | "Office" nicht gefunden | eine Glyphenbox |
| dasselbe ohne `PRESERVE_LIGATURES` | `f`, `f`, `i` | nicht zutreffend | zweites `f` volle Box, `i` Breite 0 |
| "Mus\u00adter\u00admann" | U+00AD als eigene Zeichen | "Mustermann" nicht gefunden | eigene Box |
| "Herr\u00a0Max" | U+00A0 bleibt | nicht zutreffend | eigene Box |
| U+200B, U+200D, U+FEFF | bleiben als Zeichen | brechen Wörter | eigene Box |
| Render-Modus 3 | `alpha 0`, `char_flags 0` | gefunden | normal |
| `fill_opacity 0` | `alpha 0`, `char_flags 16` | gefunden | normal |
| weiß | `color 16777215` | gefunden | normal |
| Größe 0,5 pt | `size 0.5` | gefunden | winzig |
| x = -400, y = 891 (außerhalb) | fehlt ohne `clip=INFINITE_RECT()` | nicht zutreffend | negativ bzw. > Seitenhöhe |
| OCG aus | fehlt überall | nicht zutreffend | nicht zutreffend |
| ActualText um "Sichtbar" | liefert "Geheim Name" | "Sichtbar" nicht gefunden | Überhang Breite 0 |
| FreeText-Annotation, Formularfeld | im Seitentext enthalten | nicht zutreffend | Annotationsfläche |

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| partielle OCR nur auf Bildflächen | partielle OCR auf allen Flächen außerhalb lesbaren Texts (auch Vektortext) | PyMuPDF 1.27.2 [CITED: Doku page/text] | erfasst Text als Pfade, kostet mehr Zeit |
| Annotationstext nicht im Seitentext | FreeText-/Widget-Text erscheint in `get_text` | gemessen in 2.1 (Version des Wechsels nicht geprüft) | Herkunft per `annot.rect` trennen |
| char_flags nicht vorhanden | `char_flags` je Span (FILLED 16, STROKED 32, CLIPPED 64, HIGHLIGHT 1024) | MuPDF-Header `structured-text.h` im Wheel | zuverlässigeres Unsichtbar-Signal als nur `alpha` |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Teileliste DOCX/ODT vollständig (Glossar, SmartArt, Diagramm, customXml, docVars ...) | Pattern 3 | übersehene Teile = Leck; Phase-4-Leck-Zoo als Gegenprobe |
| A2 | Anzeigeregeln Kopf/Fuß (titlePg, evenAndOddHeaders, style:display) | Pattern 4 | falsche Hinweise oder fehlende |
| A3 | Vererbung von vanish/Farbe über Stile wie beschrieben | Pitfall 9 | verborgener Text unerkannt |
| A4 | OCR-Zeichenboxen gleichmäßig verteilt | Pitfall 7 | ungenaue Teilflächen |
| A5 | OCR-Laufzeit und RAM je Seite (nicht gemessen, kein Tesseract lokal) | Pattern 6 | Wanduhr/RLIMIT_AS falsch; Messung im Container Pflicht |
| A6 | Indexgröße ca. 15 MB binär für 300 Seiten | Pattern 1 | `file_size` des Profils zu klein |
| A7 | Entfernen von `/OCProperties` macht auch OCGs außerhalb `/Order` und OCMDs sichtbar | Pitfall 3 | Ebenentext übersehen; Fixture mit OCMD |
| A8 | Weißer Text braucht Pixelvergleich gegen Hintergrund | Pattern 4 | Fehlalarme bei weißer Schrift auf dunkler Fläche |
| A9 | Winzig-Schwelle 1 pt | Pattern 4 | Fehlalarme/Übersehen; mit Owner abstimmen |
| A10 | Lesezeichen-Marker vor der LibreOffice-Wandlung als Vorbereitung der Vorschau-Zuordnung (siehe Open Question 2) | Open Questions | nur Option, Festlegung Phase 7 |

## Open Questions

1. **Welche Datei trägt die DOCX/ODT-Anker: Original oder bereinigte Kopie?**
   - What we know: `intake/sanitize.py` ersetzt ladende Felder durch ihr Ergebnis, entfernt OLE/ActiveX/externe Ziele; LibreOffice sieht nur die Kopie; `_remove_sources` löscht nach der Analyse beide.
   - What's unclear: ob Phase 7 das Original oder die Kopie schwärzt.
   - Recommendation: Anker auf das Original (alles, was die Schwärzung später entfernt, wird gezeigt, D-03-04); Teile, die nur im Original stehen (OLE, externe Ziele), als Hinweis. Mit Owner bestätigen.
2. **Was liefert der Index heute für die spätere Vorschau-Zuordnung?**
   - What we know: Festlegung erst Phase 7.
   - Recommendation (nur vorbereiten): (a) Vorschau-PDF-Zeichenindex im selben Format wie Text-PDF; (b) normalisierter XML-Strom in Lesereihenfolge je Teil; (c) Kandidatenliste je XML-Absatz mit 0..n Vorschau-Spannen (normalisierter Abgleich) und Güte; (d) Anker, die eine Änderung des XML überstehen (getpath + Offset), damit ein späteres Nachher-Rendering verglichen werden kann. Option für Phase 7: Lesezeichen je Absatz vor der Wandlung einfügen, LibreOffice exportiert sie als benannte Ziele mit Lage [ASSUMED].
3. **Seitenbilder für den Sprung zur Fundstelle**
   - What we know: `render` erzeugt nur Seite 1, `pages.py` antwortet nur für n = 1.
   - Recommendation: in Phase 3 alle Seiten (bis `MAX_PAGES`) im Analyse-Schritt rendern, sonst springt der Sammelbereich ins Leere. Alternativ Sprung nur als "Seite n" ohne Bild bis Phase 9; Planer/Owner entscheiden.
4. **Erzwingen der Kenntnisnahme (D-03-01)**
   - Recommendation: Haken serverseitig als Ereignis speichern; der Platzhalter-Controller lehnt ab, solange Hinweise existieren und kein Haken gesetzt ist. Nur Browser-Sperre wäre umgehbar.
5. **OCR für Bilder in DOCX/ODT**
   - What we know: DOC-04 nennt Text-PDFs. Das Vorschau-PDF enthält die Bilder aber ebenfalls.
   - Recommendation: denselben OCR-Lauf auf das Vorschau-PDF anwenden und als Hinweis `image_text_ocr` führen (Leckrate 0), Schwärzung dieser Bilder bleibt Phase 7. Owner fragen.
6. **Profilschnitt**: ein Kind je Auftrag (einfach, ein Budget für 300 Seiten) oder ein OCR-Kind je Seite (natürlicher Fortschritt, kleine Wanduhr, aber 300 Starts). Beides mit Messung belegen; Wanduhr und RLIMIT_AS nicht schätzen.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| PyMuPDF | Index, OCR | ✓ (Spike-venv lokal, Image) | 2.1 / MuPDF 1.28.6 | nicht zutreffend |
| lxml | DOCX/ODT | ✓ | 6.1.3 | nicht zutreffend |
| Tesseract + tessdata | DOC-04 | ✗ lokal (Windows), ✓ im Image | 5.5.0 / 4.1.0 | OCR-Tests nur im Container (`container`-Marker, sandbox.yml) |
| LibreOffice | Vorschau-PDF, realistische Ligatur-/Trennstrich-Fixtures | ✗ lokal, ✓ im Image | trixie 26.8.3 | Fixtures im Container erzeugen |
| Docker | Containertests | ✓ (Docker Desktop im PATH) | nicht geprüft | CI sandbox.yml |

**Missing dependencies with no fallback:** keine.
**Missing dependencies with fallback:** Tesseract und LibreOffice lokal: Messungen und OCR-Tests im Container/CI.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (asyncio_mode auto), Marker `container`, `linux` |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]` |
| Quick run command | `cd backend && uv run pytest -q tests/test_index_*.py` |
| Full suite command | `cd backend && uv run pytest -q` (Ausgabe in Datei, echter Exit-Code) |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DOC-01 | Rundweg PDF: jede Spanne -> Flächen -> Pixel im gerenderten PNG (Tinte innerhalb der Fläche), Drehung 0/90/180/270, CropBox versetzt | unit (PyMuPDF lokal) | `pytest tests/test_index_roundtrip.py -x` | ❌ Wave 0 |
| DOC-01 | DOCX/ODT: jeder Textknoten aller Teile hat Anker; Anker -> Text identisch | unit | `pytest tests/test_index_office.py -x` | ❌ Wave 0 |
| DOC-01 | Vorschau-PDF-Index und Kandidatenliste (nur vorbereitet) | container | `pytest -m container tests/test_container_index.py` | ❌ Wave 0 |
| DOC-02 | Ligatur, U+00AD, NBSP, ZWSP/ZWJ/BOM, kombinierende Zeichen: normalisiert gefunden, Rückabbildung exakt inkl. entfallener Zeichen | unit (Eigenschaftstest über erzeugte Strings) | `pytest tests/test_index_normalize.py -x` | ❌ Wave 0 |
| DOC-03 | je Hinweistyp eine Fixture mit Positivkontrolle und eine ohne (kein Fehlalarm) | unit + container | `pytest tests/test_index_hints.py -x` | ❌ Wave 0 |
| DOC-03 | Sammelbereich, Haken, Sperre, Texte DE/EN/FR | Playwright + Vertragstor | `pytest tests/test_playwright_contract.py`, CI Playwright | ✅ erweitern |
| DOC-04 | Bild mit Kanarienname in Text-PDF -> Index enthält ihn mit Herkunft ocr und Wortbox im Bildbereich | container | `pytest -m container tests/test_container_index_ocr.py` | ❌ Wave 0 |
| D-03-03 | Index nach purge/fail weg; Kanarienwert im Volume nach purge nicht auffindbar | unit + ci/canary.sh | `pytest tests/test_runner.py -k index` | ✅ erweitern |

### Sampling Rate
- **Per task commit:** Quick run der berührten `test_index_*.py`.
- **Per wave merge:** Volle Suite lokal plus sandbox.yml (Container, amd64 und arm64) für OCR und Profile.
- **Phase gate:** Volle Suite grün, Profilmessung (Leiter) belegt, Playwright-Bilder abgenommen.

### Wave 0 Gaps
- [ ] Fixture-Bauer ohne PyMuPDF für versteckte PDF-Inhalte (rohe Content-Streams: `3 Tr`, `/OC`-BDC mit OCProperties, `/ActualText`, Text bei negativen Koordinaten, weiße Füllfarbe, spätere `re f`-Fläche, `/Rotate 90`, versetzte CropBox), Standardbibliothek wie `ci/make_fixtures.py`.
- [ ] DOCX/ODT-Fixtures als rohes XML: vanish direkt und über Stil, titlePg-lose first-Kopfzeile, Kommentare, Änderungen, Textfeld mit Choice/Fallback, docVars, hidden-text/conditional-text.
- [ ] Container-Fixtures mit LibreOffice: echte Ligaturen/weiche Trennstriche im Export (Spike 5.2 Glyphenbefund).
- [ ] Bild-Fixture mit Text für OCR (Pillow ist im Image über pikepdf vorhanden; oder vorab erzeugtes PNG im Repo, lizenzfrei).
- [ ] Profilmessung `index`-Kind (VmPeak-Leiter) als Container-Test nach Muster `test_container_detect_memory.py`.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | nein | nicht zutreffend |
| V3 Session Management | nein | nicht zutreffend |
| V4 Access Control | ja | Haken und Seitenbilder nur über bestehende Rechteprüfung des ReviewController; Sperre der Kopie serverseitig |
| V5 Input Validation | ja | Kind-Antwort `hints.json`: Größe begrenzt, Wörter gegen geschlossene Liste, Zahlen in Bereichen (Muster `_read_verdict`, `ackReview`) |
| V6 Cryptography | nein | nicht zutreffend |
| V8 Data Protection | ja | Index nur in `work/<job>/` (0700), Dateien 0600, nie geloggt, nie in `state.db`, gelöscht mit purge/fail |
| V12 Files and Resources | ja | lxml nur über `make_parser`; ZIP-Lesen mit Zählern; Render-dpi unter `MAX_RENDER_PIXELS` |
| V14 Configuration | ja | neues Jail-Profil als Konstante, `deny_connect=True`, gemessene Grenzen |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Bösartiges PDF übernimmt MuPDF/Tesseract im Index-Kind | Elevation | Jail (seccomp inkl. L-02-19, Landlock, RLIMIT, oom_score_adj 1000), deny_connect |
| Speicherbombe über OCR (riesige Seite x 300 dpi) | DoS | dpi-Deckel über `MAX_RENDER_PIXELS`, RLIMIT_AS gemessen, RAM-Wächter |
| Dokumenttext gelangt in Log/DB über Hinweise | Information Disclosure | Hinweise nur Wörter + Zahlen; Kanarienscan erweitert |
| Index überlebt Auftrag (Fehlerpfad) | Information Disclosure | `_remove_sources`/`_fail` erweitern, Test |
| Prüfer umgeht Kenntnisnahme per direktem POST | Tampering | Sperre im PHP-Controller, nicht nur im Vue |
| Shell-Start durch `get_tessdata()` | Elevation | `tessdata` explizit |

## Sources

### Primary (HIGH confidence)
- Messungen in dieser Sitzung mit `C:/Users/Student/pii-spike-2026-11-06/.venv` (PyMuPDF 2.1, MuPDF 1.28.6): Skripte im Scratchpad `probe_pdf.py`, `probe_pdf2.py`, `probe_ocg.py`, `probe_ocg2.py`, `probe_bbox.py`, `probe_rot.py`, `probe_annot.py`, `probe_xml.py`
- PyMuPDF-Quelltext im Wheel: `pymupdf/utils.py` (`get_text` Clip auf CropBox, `get_textpage_ocr`, `partial_ocr`), `pymupdf/__init__.py` (`get_tessdata` mit Shell-Aufruf), `mupdf-devel/include/mupdf/fitz/structured-text.h` (char flags)
- https://pymupdf.readthedocs.io/en/latest/classes/page/text.html (get_textpage_ocr: GlyphLessFont, partielle OCR seit 1.27.2 auf allen Flächen, keine Clip-Option, nicht in Lesereihenfolge)
- Codebasis: `runner/runner.py`, `sandbox/profiles.py`, `workers/child.py`, `workers/render.py`, `intake/xmlcheck.py`, `intake/sanitize.py`, `intake/limits.py`, `model.py`, `store/schema.sql`, `api/pages.py`, `php/src/ReviewPlaceholder.vue`, `php/lib/Controller/QueueController.php`, `ci/canary.sh`, `ci/make_fixtures.py`, `backend/Dockerfile`
- Spike-Bericht `C:/Users/Student/pii-spike-2026-11-06/SPIKE-REPORT.md` 5.1 bis 5.3 und `redaction_spike.py` `char_index`

### Secondary (MEDIUM confidence)
- `.planning/research/STACK.md` (OCR-Abschnitt, Backend-PNG-Entscheid, offene DOCX-Zuordnung)
- WebSearch-Ergebnis zur PyMuPDF-OCR-Rezeptseite (Laufzeit nur als Verhältnis angegeben, keine Sekundenwerte)

### Tertiary (LOW confidence)
- ECMA-376/ODF-1.3-Wissen zu Teilen, Anzeigeregeln und Stilvererbung (nicht in dieser Sitzung an Dateien belegt)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH, keine neuen Pakete, alles gepinnt und im Image
- Architecture: MEDIUM bis HIGH, folgt dem bestehenden Kind-/Profil-Muster; Profilschnitt und Index-Format offen
- Pitfalls PDF: HIGH (gemessen); DOCX/ODT: MEDIUM (Spezifikationswissen); OCR-Laufzeit: LOW

**Research date:** 2026-12-16
**Valid until:** 2027-01-15 (PyMuPDF-Version gepinnt; bei Upgrade Messungen wiederholen)
