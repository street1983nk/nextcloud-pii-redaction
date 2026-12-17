# Phase 4: Testsatz, Leck-Zoo und Eval-Harness - Research

**Researched:** 2026-12-17
**Domain:** Erzeugung von Belegdateien mit fremden Werkzeugen (Word, LibreOffice, qpdf, Signierer, Scanner), Rechtslage öffentlicher deutscher Dokumente (Paragraf 5 UrhG, Datenlizenzen), Messaufbau für Leckrate und Recall, versiegelter Holdout, reproduzierbare Auszeichnung durch zwei fremde Modelle
**Confidence:** HIGH für Werkzeugverfügbarkeit und Rechtsgrundlage (auf diesem Rechner gemessen bzw. am Gesetzestext belegt), HIGH für den Messaufbau (Spike-Definitionen übernommen), MEDIUM für die Zuordnung einzelner Leckklassen zu einem Erzeugerwerkzeug (Spezifikationswissen, noch nicht an erzeugten Dateien gemessen), LOW für Scan/MRC (kein Gerät vorhanden) und für die Preisangaben der beiden Fremdmodelle (Aggregatoren, Preview-Modell)

<user_constraints>
## User Constraints (aus ROADMAP.md, Abschnitt "### Phase 4", Research flag; kein CONTEXT.md für Phase 4 vorhanden)

Es gibt für diese Phase noch kein `04-CONTEXT.md`. Die folgenden Entscheide stehen wörtlich im Research flag der ROADMAP und sind damit gesetzt, nicht neu zu verhandeln:

### Locked Decisions (Owner 07.11.2026)

- "Herkunft und Lizenz der Zoo-Dateien und des Holdouts (FAU/ALeKS-Goldstandard am 07.11. abgelehnt). OWNER 07.11.: EIGENER GOLDSTANDARD aus öffentlichen Dokumenten (Urteile, Ratsvorlagen; Lizenz je Quelle prüfen, amtliche Werke Paragraf 5 UrhG)."
- "Holdout 'von anderer Hand' = ZWEI fremde Modelle (Owner 07.11.: Gemini 3.1 Pro und GPT-6.1-sol über API, NICHT Claude, weil der Erkenner mit Claude gebaut wird), unabhängig, ohne Erkenner-Ergebnisse; Übereinstimmung gilt, Widersprüche entscheidet der Owner; nur zum Gate geöffnet."
- "Modell, Version und Prompt werden festgeschrieben (reproduzierbar)."
- "Zusätzlich Stichprobe je Kategorie und Namensherkunft und Abgleich gegen die Kanarienwerte des Leck-Zoos. Nur öffentliche Dokumente an die APIs. Kosten ca. 8 bis 11 $ je Durchlauf (Stand 07.11.)."
- "Nutzungsbedingungen GEPRUEFT 07.11.: Gemini API Terms ('You may not use the Services to develop models that compete with the Services') und OpenAI Services Agreement ('use Output to develop artificial intelligence models that compete with OpenAI's products and services' verboten; Output gehört uns; keine Nutzung der API-Daten zum Training). Im EWR gelten bei Gemini die Paid-Regeln auch für die kostenlose Quote (keine Produktverbesserung mit unseren Daten). Folge: Auszeichnungen NUR zur Messung (Holdout/Gate)."
- "Für V2-01 (eigenes Modell) keine Modell-Auszeichnungen als Trainingsdaten, sondern eigene/menschliche Auszeichnung oder vorher rechtliche Klärung."
- Erfolgskriterium 1 nennt die Erzeugerwerkzeuge abschließend: "erzeugt mit Word, LibreOffice, Acrobat, qpdf oder Scannern, nicht mit dem eigenen Code".
- Erfolgskriterium 4: "Ein kleines lizenzfreies CI-Korpus liegt im Repo, große Korpora nur lokal mit sha256-Manifest."
- Zeitliche Lage: "Läuft begleitend ab Phase 1, muss vor Abschluss von Phase 6 fertig sein." Phase 5 (Leck-Prüfer) hängt ausdrücklich von Phase 4 ab.

### Feststehende Bezugspunkte aus früheren Phasen (nicht neu entscheiden)

- Gegenprobe nie mit dem Muster der Umsetzung (Owner-Dauerregel): Belegdateien nicht mit der Bibliothek bauen, die sie später finden oder schwärzen soll. Phase 3 hat dafür bereits `ci/make_index_fixtures.py` (Rohobjekte statt PyMuPDF), Phase 4 verschärft das auf "fremdes Werkzeug statt eigener Code".
- Kanarienmuster und Hygiene liegen fest: ein Literal `PIIKANARIE7Q4XZ9` plus Klassensuffix (`ci/make_index_fixtures.py`, `backend/tests/index_markers.py`), nie im Dateinamen, Klartextverbot in Logs über `backend/tests/canaries.py` und den AST-Wächter `test_canary_hygiene.py`.
- Testkorpora kommen zur Laufzeit auf den Runner, mit Host-Allowlist, fester Größe und sha256, und werden nie hochgeladen (`ci/fetch_corpus.py`, `ci/convert_corpus.py`, `sandbox.yml`).
- Jede fremde Datei wird nur im Kindprozess mit Jail-Profil geöffnet (Phase 2); das gilt auch für Zoo-Dateien, die im Harness geparst werden.
- Der Leck-Prüfer (Phase 5) darf kein PyMuPDF und keinen Code aus Erkennung/Schwärzung importieren (LEAK-01); der Zoo ist seine Kalibrierung, nicht sein Bestandteil.

### Claude's Discretion
Offen und damit Planer-Spielraum: Ablageort und Dateiformat von Manifest und Messergebnissen, Schnitt der Erzeugerskripte, Reihenfolge der Wellen, Benennung der Leckklassen-Schlüssel, Wahl zwischen `cryptography`-AESGCM und `age` für die Versiegelung, Größenbudget des CI-Korpus im Detail.

### Deferred Ideas (OUT OF SCOPE)
- Eigenes feinjustiertes Modell (V2-01) und jede Nutzung der Modell-Auszeichnungen als Trainingsdaten.
- Die Erkennung selbst (DET-01 bis DET-10, Phase 8) und die Schwärzung (Phasen 6/7). Phase 4 baut nur den Maßstab.
- Glyphen-Normalisierung ohne Rastern (V2-06).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| LEAK-04 | Leck-Zoo mit Kanarienwerten je Leckklasse, erzeugt mit fremden Werkzeugen; Mutationstest mit Prüfer-Recall 100 % je Leckklasse ist Release-Gate | Erzeugermatrix je Leckklasse (Muster 1 und die Klassentabelle), Dreistufenmodell der Herkunft (Muster 2), Klassennachweis statt Byte-Gleichheit (Muster 4), Mutationstest-Definition (Muster 8), Positivkontrollen Overlay und inkrementell (Klassentabelle Z1/Z2) |
| REL-01 | Eigener Testsatz mit Leckrate (Zeichen) und Anteil Dokumente mit Leck als Hauptkennzahlen, je Kategorie, Format und Dokumenttyp; Recall nach Namensherkunft; Holdout von anderer Hand | Kennzahlendefinitionen aus dem Spike übernommen (Muster 5), Schichtung und Zellenbesetzung (Muster 5), Namensherkunft-Matrix (Muster 7), Holdout-Tresor mit Öffnungsregister (Muster 6), Fremdmodell-Lauf als eingefrorenes Artefakt (Muster 9) |
</phase_requirements>

## Project Constraints (aus CLAUDE.md)

- Kein Dokumentinhalt verlässt den Server. Einzige Ausnahme dieser Phase: die ausdrücklich öffentlichen Holdout-Dokumente an die zwei APIs, und zwar nur aus einem Verzeichnis, dessen Manifest je Datei Quelle, Lizenz und Personenbezug nennt (Muster 9, Gate G-04-3).
- Bestes Ergebnis vor Aufwand; jede Qualitätsentscheidung mit Leckrate oder Recall belegen. Für Phase 4 heißt das: der Maßstab selbst wird belegt (Positivkontrolle je Suchfunktion), nicht nur behauptet.
- Gegenprobe nie mit dem Muster der Umsetzung.
- Testkorpora nicht ins Repo; Ausnahme ist genau das kleine lizenzfreie CI-Korpus aus Erfolgskriterium 4.
- amd64 und arm64; alles, was in CI läuft, muss auf beiden laufen oder ausdrücklich als Einmalerzeugung auf dem Windows-Rechner gekennzeichnet sein.
- Qualitäts-Gates: ruff-Vollsatz, pyright basic, vulture lokal grün. Alle neuen Skripte unter `ci/` werden von `uv run ruff check ../ci` mitgeprüft (python.yml, Zeile 59).
- Nutzersichtbare Texte dreisprachig. Phase 4 erzeugt keine nutzersichtbaren Texte; die Zoo-Dokumente sind deutsch, englisch und französisch nur insoweit, wie DET-10 später gemessen wird (siehe Open Question 7).
- Commits nur als street1983nk, ohne "closes #N"; vor jedem Push den Owner fragen.

## Summary

Phase 4 baut keinen Produktcode, sondern den Maßstab, an dem die Phasen 5 bis 8 scheitern dürfen. Drei Dinge müssen entstehen und sie haben unterschiedliche Herkunftsregeln: ein **Leck-Zoo** (kleine Dateien mit Kanarienwerten, je eine Leckklasse, erzeugt mit Word, LibreOffice, qpdf, einem Signierer oder einem Scanner), ein **Testsatz** (realistische Verwaltungs- und Gerichtsdokumente mit bekanntem Goldstandard) und ein **Eval-Harness** (Kennzahlen, Schichtung, Gate). Die wichtigste Erkenntnis dieser Recherche ist, dass die drei nicht denselben Weg gehen können: der Zoo ist selbst verfasst und darf deshalb ins Repo, der Testsatz lehnt sich an echte öffentliche Dokumente an und darf in der veränderten Fassung gerade nicht verbreitet werden, und der Holdout muss technisch verschlossen sein, nicht nur organisatorisch.

Auf diesem Rechner ist gemessen: Word 16.0.20625.20232 (Microsoft 365 Apps) und LibreOffice 26.2.4.2 sind da, Acrobat ist **nicht** da, ein Scanner ist **nicht** da, qpdf, Ghostscript und Tesseract fehlen unter Windows (Tesseract liegt als eigenständige Installation unter `C:\Program Files\Tesseract-OCR`, siehe Environment Availability). qpdf steht in Debian trixie als 12.2.0-1 für amd64 und arm64 bereit, läuft also im Container und auf beiden Architekturen. Daraus folgt eine saubere Dreiteilung: Klassen, die LibreOffice oder qpdf erzeugen können, werden **in CI reproduzierbar gebaut**; Klassen, die nur Word kann (SmartArt, Diagramm-Cache, Datenbindung, Glossar, Textfeld-Fallback), werden **einmalig auf dem Windows-Rechner** gebaut, mit Herstellungsprotokoll eingefroren und per sha256 versioniert; Klassen, die ein Gerät oder Acrobat brauchen (MRC-Scan, Acrobat-Bereinigung), sind heute **nicht erzeugbar** und brauchen eine Owner-Entscheidung.

Beim Goldstandard löst ein einziger Kunstgriff gleich drei Probleme auf einmal. Veröffentlichte Bundesgerichtsentscheidungen sind bereits anonymisiert, enthalten also kaum noch das, was gemessen werden soll; Ratsvorlagen enthalten zwar echte Namen, deren Übermittlung an zwei US-APIs aber eine eigene datenschutzrechtliche Frage aufwirft; und das Änderungsverbot des Paragraf 62 UrhG (über Paragraf 5 Abs. 2 UrhG) sowie die ND-Klausel des Transparenzportals verbieten es, bearbeitete Fassungen zu verbreiten. Der Ausweg: **Echtstruktur plus eingesetzte Kunstpersonen**. Das echte öffentliche Dokument liefert Aufbau, Wortwahl und Formatvielfalt; an die Stellen, die die Behörde geschwärzt oder anonymisiert hat, treten erfundene Personen, Anschriften und Prüfziffer-gültige Kennziffern. Der Goldstandard steht dadurch **durch Konstruktion** fest, es gehen keine echten personenbezogenen Daten an die APIs, und die zwei fremden Modelle messen genau das, was sie messen sollen: was eine unabhängige Hand findet, das wir beim Einsetzen vergessen haben.

**Primary recommendation:** Zoo und Testsatz strikt trennen; den Zoo in drei Herkunftsstufen bauen (CI-reproduzierbar / einmalig unter Windows eingefroren / fremdes Material nur lokal), jede Zoo-Datei nicht über ihren Hash allein, sondern über einen **Klassennachweis** absichern; den Testsatz als Echtstruktur mit eingesetzten Kunstpersonen erzeugen und die zwei Fremdmodelle nur als Gegenprobe gegen vergessene Spannen einsetzen; den Holdout mit AESGCM aus `cryptography` (über pdfminer.six bereits im Baum) versiegeln, den Schlüssel in eine GitHub-Umgebung mit Pflichtfreigabe des Owners legen und jede Öffnung in ein fortschreibbares Register schreiben.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Zoo-Dateien erzeugen, die nur Word kann | Erzeugerrechner Windows (einmalig) | Repo als Ablage | Word gibt es weder im Container noch auf dem Runner; Reproduzierbarkeit entsteht aus Rezept plus eingefrorener Datei |
| Zoo-Dateien erzeugen, die LibreOffice oder qpdf können | CI-Runner / Testimage | Erzeugerrechner als Gegenprobe | LibreOffice und qpdf sind in trixie für amd64 und arm64 vorhanden; jeder Lauf kann sie neu bauen |
| Zoo-Manifest, Hashes, Klassennachweis | Repo (`ci/zoo/`) | CI-Gate | Ein Manifest ist Quelltext, keine Messung; es muss diffbar sein |
| Echte öffentliche Dokumente holen | CI-Runner zur Laufzeit | lokaler Entwicklerrechner | Muster aus `ci/fetch_corpus.py`: Allowlist, Größe, sha256, nie hochgeladen |
| Testsatz mit eingesetzten Kunstpersonen | lokaler Erzeugerlauf | versiegelte Ablage | Bearbeitete Fassungen dürfen nicht verbreitet werden (Paragraf 62 UrhG, CC BY-ND) |
| Auszeichnung durch zwei Fremdmodelle | eigenes Skript außerhalb des Produktcontainers | Owner als Schiedsrichter bei Widerspruch | Der Container hat keinen Netzzugang außer Modell-Download (PLAT-04); die Auszeichnung darf nie im Auslieferpfad stehen |
| Kennzahlen rechnen | Eval-Harness (`backend/tests` plus `ci/eval`) | CI-Gate | Die Kennzahl ist Teil des Produkts (Release-Gate), nicht nur eine Notiz |
| Holdout aufbewahren und öffnen | GitHub-Umgebung mit Pflichtfreigabe | Owner-Schlüssel außerhalb des Repos | "Nur zum Gate geöffnet" muss eine Zugriffskontrolle sein, keine Absprache |

## Standard Stack

### Core

| Werkzeug | Version | Zweck | Warum Standard | Konfidenz |
|---|---|---|---|---|
| Microsoft Word | **16.0.20625.20232**, Microsoft 365 Apps (O365ProPlusRetail), auf diesem Rechner gemessen 17.12.2026 | Erzeugung der DOCX-Leckklassen, die nur Word schreibt: SmartArt, Diagramm mit eingebetteter Arbeitsmappe, Datenbindung an customXml, Glossar/Schnellbausteine, Textfeld mit `mc:AlternateContent`, Kopf-/Fußzeilen-Varianten, getaggtes PDF | Diese Teile entstehen in der Praxis in Word; ein nachgebautes XML beweist nicht, was Word wirklich schreibt | HIGH (Vorhandensein), MEDIUM (dass jede Klasse so entsteht) |
| LibreOffice (Windows) | **26.2.4.2**, gemessen 17.12.2026 | ODT-Leckklassen (Bedingungstext, versteckte Absätze, Benutzerfelder), PDF-Export mit und ohne Tags, Overlay-Positivkontrolle | Zweites fremdes Werkzeug neben Word, auf beiden Seiten verfügbar | HIGH |
| LibreOffice (Container) | `libreoffice-writer-nogui`, trixie/trixie-security, Stand 15.12.2026 4:26.8.3.1-0+deb13u1 (STACK.md) | dieselben Klassen reproduzierbar in CI, amd64 und arm64 | schon im Testimage, schon über `soffice_gate.py` abgesichert | HIGH |
| qpdf | **12.2.0-1** in Debian trixie, amd64 und arm64 (Debian madison, geprüft 17.12.2026) | strukturelle Varianten einer vorhandenen PDF: Objektströme an/aus, Querverweistabelle gegen -stream, Streams komprimiert/unkomprimiert, Verschlüsselung, Linearisierung, `--deterministic-id` | einziges verbreitetes Werkzeug, das PDF-Struktur gezielt umschreibt, ohne Inhalt zu verändern | HIGH |
| Python 3.13 Standardbibliothek | wie Skeleton | Manifest, Hashes, Klassennachweis, Harness-Rechnung | Muster aller bestehenden `ci/`-Skripte: "Standard library only" | HIGH |
| `cryptography` | bereits im Baum über pdfminer.six (`cryptography>=36`, STACK.md) | AESGCM-Versiegelung des Holdouts | kein neues Paket nötig; Alternative `age` wäre ein zusätzliches Systempaket | MEDIUM (Version im Lock prüfen) |

### Supporting

| Werkzeug | Version | Zweck | Wann einsetzen | Konfidenz |
|---|---|---|---|---|
| JSignPdf | **3.2.0** (MPL-2.0 / LGPL-2.1, Java, CLI mit `-ksf/-ksp/-ha`) | Signatur-Leckklasse und inkrementelle Revision als Positivkontrolle | wenn LibreOffice-Signatur im Container nicht trägt; braucht eine JRE, die nur im Erzeugerlauf nötig ist, nie im Produktimage | MEDIUM (Version aus Flathub-Notiz, Append-Standard nicht in aktueller Doku bestätigt) |
| OpenSSL | vorhanden über Git für Windows und trixie | selbstsigniertes p12 für die Signatur-Klasse | einmalig; Schlüssel ist ein Testschlüssel ohne Wert, gehört aber trotzdem nicht ins Repo (`.gitignore` sperrt `*.p12` bereits) | HIGH |
| Ghostscript | trixie, nicht lokal vorhanden | optionale dritte PDF-Umschreibung | nur falls eine Klasse weder mit LibreOffice noch mit qpdf entsteht | LOW (nicht geprüft) |
| Tesseract (Windows) | Installation unter `C:\Program Files\Tesseract-OCR` vorhanden | Gegenprobe beim Bauen der Scan-ähnlichen Klassen | nur Erzeugerrechner; der Prüfer nutzt die gepinnte Debian-Version | MEDIUM (Version nicht ausgelesen) |
| Gemini API | Modell-ID **`gemini-3.1-pro-preview`** (AI Studio Modellliste, 17.12.2026); Preis laut Aggregatoren 2 $ / 12 $ je 1 Mio. Token bis 200k Kontext | Holdout-Auszeichnung, Modell 1 | Owner-Entscheid 07.11. | HIGH (ID), LOW (Preis, Aggregatorquelle) |
| OpenAI API | Modell-ID **`gpt-6.1-sol`**; Preis 2 $ / 10 $ je 1 Mio. Token, Langkontext ab 272k 4 $ / 15 $ (developers.openai.com/api/docs/pricing, abgerufen 17.12.2026) | Holdout-Auszeichnung, Modell 2 | Owner-Entscheid 07.11. | HIGH (ID und Preis) |

### Alternatives Considered

| Statt | Könnte | Abwägung |
|---|---|---|
| qpdf als Umschreiber | pikepdf (Python) | **Nicht nehmen.** pikepdf ist die Python-Bindung von libqpdf: derselbe Parser, der im Leck-Prüfer sitzt. Eine Zoo-Datei, die pikepdf gebaut hat, beweist über den pikepdf-Prüfer nichts. qpdf als eigenständiges Binary ist formal dasselbe Problem, aber nur für *strukturelle Varianten* eingesetzt und nie als einziger Erzeuger einer Klasse (Pitfall 1) |
| LibreOffice/Word als PDF-Erzeuger | mutool, PyMuPDF | **Nie.** mutool ist MuPDF, also die Engine der Schwärzung; damit verletzt jede so gebaute Datei die Gegenprobenregel direkt |
| `cryptography`-AESGCM für den Tresor | `age` (Debian trixie), `gpg --symmetric` | `age` ist sauberer im Umgang mit mehreren Empfängern und als Dateiformat stabiler; es ist aber ein zusätzliches Systempaket auf Runner und Entwicklerrechner. Entscheidung dem Planer überlassen, Verhalten ist gleichwertig |
| Fremdmodelle über die Hersteller-SDKs | reine HTTP-Aufrufe mit `urllib` | SDKs bringen Abhängigkeiten in einen Baum, der sie sonst nicht braucht; die Auszeichnung ist ein Einmalskript. Zwei kleine HTTP-Aufrufe mit festgeschriebenem Anfragekörper sind besser reproduzierbar als eine SDK-Version, die den Körper unbemerkt ändert |
| Perzeptionsdatensatz für Namensherkunft | Wikidata (CC0), eigene Liste | siehe Muster 7: die begutachtete Quelle ist belastbarer, die Lizenz ihrer Daten aber noch offen; Wikidata ist CC0 und damit sicher, aber ohne Validierung der Wahrnehmung |

**Installation:** Für den Normalfall ist **kein neues Python-Paket** nötig. Im Testimage bzw. im Erzeuger-Job kommen hinzu:

```bash
# Erzeuger-Job auf dem Runner (nicht im Auslieferimage)
apt-get install --no-install-recommends qpdf          # 12.2.0-1 in trixie, amd64 + arm64
# optional, nur für die Signatur-Klasse:
apt-get install --no-install-recommends default-jre-headless  # JSignPdf
```

**Versionsprüfung:** qpdf 12.2.0-1 für amd64 und arm64 in trixie ist am 17.12.2026 über Debian madison geprüft. Die Office-Versionen sind auf diesem Rechner ausgelesen. Microsoft 365 aktualisiert sich selbst: die Build-Nummer gehört deshalb in jedes Herstellungsprotokoll, sonst ist "mit Word erzeugt" in sechs Monaten eine wertlose Angabe.

## Package Legitimacy Audit

Diese Phase empfiehlt **kein neues PyPI-Paket**. Die Erzeuger- und Harness-Skripte laufen mit der Standardbibliothek plus `cryptography`, das über pdfminer.six bereits im Lock steht, und rufen externe Binaries auf.

| Paket | Registry | Alter | Downloads | Quellrepo | slopcheck | Disposition |
|---|---|---|---|---|---|---|
| (keines neu) | - | - | - | - | nicht erforderlich | - |

Externe Werkzeuge, die kein Registry-Paket sind und deshalb anders geprüft werden:

| Werkzeug | Bezugsweg | Prüfung |
|---|---|---|
| qpdf 12.2.0-1 | Debian trixie, signiertes Paketarchiv | Debian-Signatur; Version über madison geprüft |
| JSignPdf 3.2.0 | GitHub `intoolswetrust/jsignpdf` bzw. Flathub | **Vor Einsatz:** Release-Asset mit sha256 festschreiben, Host in die Allowlist, Lizenzdatei ablegen. Bis dahin `[ASSUMED]` |
| Microsoft Word, LibreOffice | lokal installiert | Build-Nummer im Herstellungsprotokoll |

**Packages removed due to slopcheck [SLOP] verdict:** keine.
**Packages flagged as suspicious [SUS]:** keine.
*slopcheck wurde nicht ausgeführt, weil keine neuen Registry-Pakete vorgeschlagen werden. Fügt der Planer eines hinzu, gilt die Package Legitimacy Gate unverändert.*

## Architecture Patterns

### System Architecture Diagram

```
EINMALIG, WINDOWS-ERZEUGERRECHNER                 LAUFEND, CI-RUNNER (amd64 + arm64)
+-----------------------------------+             +------------------------------------+
| Word 16.0.20625.20232 (COM)       |             | LibreOffice (Testimage)            |
| LibreOffice 26.2.4.2              |             | qpdf 12.2.0-1                      |
|   |                               |             | JSignPdf (optional)                |
|   v  Rezept je Klasse             |             |   |                                |
| Zoo-Datei + Herstellungsprotokoll |             |   v  dasselbe Rezept               |
+---------------+-------------------+             | Zoo-Datei neu gebaut               |
                |                                 +----------------+-------------------+
                v                                                  |
        +-------------------------------+                          |
        | ci/zoo/manifest.json          |<-------------------------+
        | Klasse, Marker, sha256,       |
        | Werkzeug + Version, Rezeptpfad|
        +---------------+---------------+
                        |
      +-----------------+------------------+
      |                                    |
      v                                    v
+-------------------+          +--------------------------------+
| KLASSENNACHWEIS   |          | MUTATIONSTEST (Phase 5 nutzt es)|
| Marker ist über  |          | sauberes Ergebnis + Marker über|
| genau den Kanal   |          | den Kanal der Klasse eingesetzt |
| der Klasse        |          |  -> Prüfer muss ihn finden     |
| auffindbar        |          |  -> Prüfer-Recall 100 % = Gate |
+-------------------+          +--------------------------------+

TESTSATZ (getrennter Weg)                        HOLDOUT-TRESOR
+-----------------------------+                  +-----------------------------+
| öffentliche Quelle         |                  | versiegeltes Archiv (AESGCM)|
| (Paragraf 5 UrhG / DL-DE)   |                  | sha256 im Repo festgehalten |
|   | Laufzeit-Download       |                  | Schlüssel: GitHub-Umgebung |
|   v  Struktur übernommen   |                  |   mit Pflichtfreigabe Owner |
| Kunstpersonen eingesetzt    |                  +--------------+--------------+
|   -> Gold durch Konstruktion|                                 |
+---------------+-------------+                                 | nur im Gate-Job
                |                                               v
                |  nur öffentliche Fassung        +-----------------------------+
                +--------------------------------->| EVAL-HARNESS                |
                                                   | Leckrate (Zeichen)          |
   +---------------------------+                   | Anteil Dok. mit Leck        |
   | gemini-3.1-pro-preview    |--Spannenliste---->| Recall je Kategorie/Format/ |
   | gpt-6.1-sol               |                   |   Dokumenttyp/Namensherkunft|
   | eingefrorene Antworten    |                   | Wilson-Intervall, n je Zelle|
   +---------------------------+                   +--------------+--------------+
        beide einig -> Gold                                       |
        Widerspruch -> Owner entscheidet                          v
                                                   Öffnungsregister (append-only)
```

### Recommended Project Structure

```
ci/
├── zoo/
│   ├── build_windows.ps1      # Word-COM und LibreOffice auf dem Erzeugerrechner
│   ├── build_ci.py            # LibreOffice, qpdf, Signierer auf dem Runner
│   ├── recipes/<klasse>.md    # je Klasse: Werkzeug, Schritte, Beleg, Grenzen
│   ├── manifest.json          # Klasse -> Marker, sha256, Werkzeug+Version, Rezept
│   └── files/                 # nur die kleinen, selbst verfassten Dateien
├── corpus/
│   ├── fetch_public.py        # Muster von ci/fetch_corpus.py, Allowlist + sha256
│   ├── build_testset.py       # Echtstruktur + Kunstpersonen, Gold durch Konstruktion
│   └── sources.json           # je Quelle: URL, Lizenz, Rechtsgrund, Personenbezug
├── eval/
│   ├── metrics.py             # Leckrate, Dokumentanteil, Recall, Wilson
│   ├── report.py              # Tabellen je Schicht, n je Zelle
│   └── holdout.py             # Versiegeln, Öffnen, Register schreiben
└── annotate/
    ├── ask_models.py          # zwei HTTP-Aufrufe, Anfrage und Antwort eingefroren
    └── prompts/<name>.v1.txt  # unveränderlich, Hash im Manifest
backend/tests/
├── zoo_markers.py             # Muster von index_markers.py
├── test_zoo_manifest.py       # Manifest vollständig, Hashes stimmen
├── test_zoo_class_proof.py    # jede Datei beweist ihre Klasse
├── test_zoo_independence.py   # AST: Erzeuger und Harness importieren keinen Produktcode
├── test_eval_metrics.py       # Kennzahlen gegen Hand gerechnete Fälle
└── test_holdout_seal.py       # kein Klartext im Baum, Register fortgeschrieben
```

### Muster 1: Erzeugermatrix je Leckklasse

Jede Leckklasse aus Erfolgskriterium 1 bekommt genau eine Zeile: Erzeugerwerkzeug, Kurzrezept, der Kanal, über den der Marker später auffindbar sein muss, und wo die Erzeugung laufen kann. "Beleg" sagt, woher die Zuordnung kommt.

| # | Leckklasse | Erzeuger (fremd) | Kurzrezept mit Kanarienwert | Nachweiskanal | Erzeugbar | Konfidenz |
|---|---|---|---|---|---|---|
| Z01 | Strukturbaum (`/StructTreeRoot`) | Word, PDF-Export mit Tags; LibreOffice "Getaggtes PDF" | Kanarie als Alternativtext eines Bildes und als Überschrift | Rohsuche in dekomprimierten Streams; pypdf-Strukturlesen | Windows + CI | MEDIUM |
| Z02 | `/ActualText` | LibreOffice-Export mit Silbentrennung und Ligaturen | Kanarie in einer Spanne, deren Glyphen anders lauten als der ActualText | Rohsuche; pdfminer | CI | MEDIUM |
| Z03 | Seitenlabels (`/PageLabels`) | Word mit zwei Abschnitten (römisch, dann arabisch) | Kanarie als Label-Präfix | pypdf Seitenlabels | Windows | MEDIUM |
| Z04 | Benannte Ziele (`/Dests`, `/Names`) | Word mit Textmarken und Querverweisen | Textmarkenname trägt die Kanarie | pypdf Namensbaum | Windows | MEDIUM |
| Z05 | Signatur | JSignPdf 3.2.0 mit selbstsigniertem p12; ersatzweise LibreOffice-Signatur | Signaturgrund und CN tragen die Kanarie; die Signatur erzeugt eine zweite Revision | Revisionszählung; Rohsuche | CI (mit JRE) | MEDIUM |
| Z06 | Geteiltes Briefkopf-XObject | Word oder LibreOffice: dreiseitiges Dokument mit Kopfzeile aus Logo und Kanarie | ein Form-XObject, von drei Seiten referenziert | Objektgraph; Rohsuche | beide | MEDIUM |
| Z07 | Beschnittene Bilder | Word "Zuschneiden"; LibreOffice "Zuschneiden" | Kanarie steht im abgeschnittenen Rand des eingebetteten Bildes | OCR auf dem vollständigen Bildobjekt | beide | HIGH (Wirkprinzip), MEDIUM (ob Word den Rest wirklich behält) |
| Z08 | Seltene Glyphen / Schriftersatz | LibreOffice mit Carlito/DejaVu, Ligaturen, weicher Trennstrich | Kanarie enthält "fi", weichen Trennstrich, geschütztes Leerzeichen | unscharfer Abgleich; OCR | CI | HIGH (Spike 5.2 gemessen) |
| Z09 | MRC / Scan | echter Scanner oder MFP | Kanarienblatt drucken und scannen | OCR des Prüfers | **nicht möglich, Gerät fehlt** | LOW |
| Z10 | Textfeld-Fallback | Word: Textfeld einfügen | `mc:Choice` und `mc:Fallback` tragen **verschiedene** Kanarien | ZIP-Rohsuche in beiden Zweigen | Windows | HIGH |
| Z11 | SmartArt | Word: SmartArt mit Kanarientext | `diagrams/data1.xml`, `drawing1.xml`, Layout-Teile | ZIP-Rohsuche | Windows | HIGH |
| Z12 | Diagramm-Cache | Word: Diagramm, Kanarie als Rubrikenname | `charts/chart1.xml` plus `embeddings/*.xlsx` (rekursiv!) | ZIP-Rohsuche rekursiv in eingebetteten Containern | Windows | HIGH |
| Z13 | Datenbindung | Word, Entwicklertools: Inhaltssteuerelement an customXml gebunden | `customXml/item1.xml` trägt die Kanarie, der Absatz zeigt sie | ZIP-Rohsuche | Windows | MEDIUM (Handgriff in der Oberfläche nötig) |
| Z14 | Glossar / Schnellbausteine | Word: Auswahl als Schnellbaustein speichern | `word/glossary/document.xml` | ZIP-Rohsuche | Windows | MEDIUM |
| Z15 | Kopf-/Fußzeilen-Varianten | Word: erste Seite anders, gerade/ungerade anders | drei `headerN.xml` mit drei Kanarien | ZIP-Rohsuche; LibreOffice-Textexport | Windows | HIGH |
| Z16 | ODT-Bedingungstext | LibreOffice: `text:conditional-text` und versteckter Absatz | beide Zweige mit eigener Kanarie | `content.xml`-Rohsuche | beide | HIGH |
| Z17 | Metadaten und Vorschaubild | Word und LibreOffice (Dokumenteigenschaften) | Autor, Titel, Stichwörter tragen die Kanarie; ODT legt `Thumbnails/thumbnail.png` an | ZIP-Rohsuche; XMP; OCR auf dem Vorschaubild | beide | HIGH (Spike 5.3) |
| Z18 | Struktur-Varianten derselben Datei | qpdf 12.2.0-1 | `--object-streams=generate\|disable`, `--compress-streams=y\|n`, `--encrypt`, `--linearize` | Rohsuche muss die Kanarie auch in einem komprimierten Objektstrom finden | CI | HIGH |
| **P1** | Positivkontrolle Overlay | Word oder LibreOffice: schwarzes Rechteck über den Text legen, als PDF exportieren | Text bleibt kopierbar unter dem Balken | zwei Textextraktoren | beide | HIGH (Spike: 84/88) |
| **P2** | Positivkontrolle inkrementelles Speichern | JSignPdf-Signatur auf eine bereits "geschwärzte" Datei; ersatzweise Acrobat-Speichern | zweite Revision enthält die alte Seite | Revisionszählung, Rekonstruktion bis zum ersten `%%EOF` | CI (mit JRE) | MEDIUM |

Zwei Klassen aus dem Kriterium brauchen einen Owner-Entscheid, weil die Mittel fehlen: Z09 (Scanner) und jede Acrobat-spezifische Variante (kein Adobe-Produkt installiert). Siehe Open Questions 1 und 2.

**Verhältnis zu Phase 3:** `ci/make_index_fixtures.py` deckt viele dieser Klassen bereits ab, aber als **selbst geschriebenes Roh-XML bzw. Rohobjekte**. Das war für Phase 3 richtig (Gegenprobe gegen PyMuPDF) und ist für Phase 4 nicht genug (Kriterium 1 verlangt fremde Werkzeuge). Richtige Konsequenz: beide behalten, Marker-Namensraum trennen (`PIIKANARIE7Q4XZ9Z…` für den Zoo), und einen Kreuztest schreiben, der für jede gemeinsame Klasse beide Dateien durch denselben Nachweiskanal schickt. Weicht das Ergebnis ab, hat das Roh-XML die Wirklichkeit falsch nachgebaut, und das ist ein Befund, kein Testfehler.

### Muster 2: Drei Herkunftsstufen, drei Regeln

| Stufe | Was | Reproduzierbarkeit | Ablage |
|---|---|---|---|
| **A: in CI gebaut** | LibreOffice- und qpdf-Klassen (Z02, Z05, Z06, Z08, Z16, Z18, P1, P2) | jeder Lauf baut neu; Byte-Gleichheit wird **nicht** verlangt, der Klassennachweis entscheidet | Rezept im Repo, Datei im Lauf |
| **B: einmalig unter Windows gebaut, eingefroren** | Word-Klassen (Z01, Z03, Z04, Z07, Z10 bis Z15, Z17) | nicht nachbaubar ohne Word; Rezept plus Herstellungsprotokoll plus sha256 | Datei im Repo (klein, selbst verfasst, lizenzfrei) |
| **C: fremdes Material** | echte öffentliche Dokumente, Scans | Laufzeit-Download mit Allowlist und sha256 | **nie im Repo**, nur Manifest |

Stufe B ist der Punkt, an dem "versioniert" und "reproduzierbar" auseinanderfallen, und das muss der Plan aussprechen: Word schreibt bei jedem Speichern andere `rsid`-Werte, eine andere `docId` und neue Zeitstempel, eine byteweise Wiederholung ist also ausgeschlossen. Versionierung heißt hier: die Datei liegt fest, ihr Hash liegt fest, das Rezept liegt fest, und ein Test beweist bei jedem Lauf, dass sie immer noch die Eigenschaft hat, für die sie da ist.

### Muster 3: Manifest und Herstellungsprotokoll

Ein Eintrag je Zoo-Datei, maschinenlesbar, diffbar, ohne Kanarienwert im Dateinamen:

```json
{
  "key": "docx_chart_cache",
  "class": "Z12",
  "format": "docx",
  "file": "files/docx_chart_cache.docx",
  "sha256": "…",
  "bytes": 28114,
  "markers": {"chart_xml": "PIIKANARIE7Q4XZ9ZCHART", "embedded_xlsx": "PIIKANARIE7Q4XZ9ZCHARTX"},
  "proof": {"kind": "zip_member_raw", "members": ["word/charts/chart1.xml"], "recursive_into": ["word/embeddings/*.xlsx"]},
  "origin": {"stage": "B", "tool": "Microsoft Word", "version": "16.0.20625.20232",
             "os": "Windows 11 Pro 10.0.26200", "built": "2026-12-…", "recipe": "recipes/Z12.md"},
  "licence": "selbst verfasst, AGPL-3.0-or-later wie das Repo",
  "personal_data": "none (erfundene Personen, .example-Domains)"
}
```

`proof` ist der Schlüssel: er sagt, **wie** der Klassennachweis zu führen ist, und macht den Test datengetrieben statt handgeschrieben je Datei.

### Muster 4: Klassennachweis statt Byte-Gleichheit

Drei Tests, jeder mit Positivkontrolle, nach dem Vorbild von `test_canary_hygiene.py`:

1. **Manifest vollständig und wahr:** jede Datei existiert, Größe und sha256 stimmen, jede der im Kriterium genannten Klassen kommt mindestens einmal vor, kein Marker doppelt, kein Marker im Dateinamen.
2. **Klasse bewiesen:** der Marker ist über den in `proof` genannten Kanal auffindbar, und zwar **vor** jeder Schwärzung. Gegenkontrolle: in einer Datei ohne diese Klasse findet derselbe Kanal nichts.
3. **Unabhängigkeit:** ein AST-Wächter stellt fest, dass weder Erzeuger noch Harness `pymupdf`, `pikepdf` oder ein Produktmodul importieren. Selbsttest: ein künstlich veränderter Quelltext wird erkannt.

Für Stufe A kommt ein vierter Test dazu: **Rezept-Treue.** Der CI-Lauf baut die Datei neu und führt an der neu gebauten denselben Klassennachweis. Scheitert er, hat sich LibreOffice geändert, und das ist derselbe Befund, gegen den `soffice_gate.py` schon heute schützt.

### Muster 5: Kennzahlen des Harness

Die Definitionen werden **wörtlich aus dem Spike übernommen**, damit die Zahlen vergleichbar bleiben (Spike 1.4; Leckrate des v1-Stapels 1,1 %):

- **Leckrate (Zeichen)** = Anteil der Nicht-Leerzeichen in Gold-PII-Spannen, die von keinem Fund bzw. keiner Schwärzung bedeckt sind. Hauptkennzahl.
- **Anteil Dokumente mit Leck** = Anteil der Dokumente mit mindestens einem ungedeckten Zeichen. Zweite Hauptkennzahl, und für den Nutzer die ehrlichere: eine Leckrate von 1 % kann heißen, dass jedes zweite Dokument einen Rest trägt.
- **Recall Überlappung** je Gold-Spanne (mindestens ein Zeichen bedeckt) und **Recall exakt** (Grenzen gleich, Rand-Leerzeichen und Satzzeichen ignoriert).
- **Präzision** mit Aufschlüsselung der Fehlalarme nach Ziel (Amtsträger, Fallen, kein Gold), wie im Spike.

Zwei Messebenen, die nie vermischt werden dürfen:

| Ebene | Gegenstand | Wer misst | Wann fällig |
|---|---|---|---|
| **E1 Erkennung** | Spannenliste des Erkenners gegen Gold | Harness auf Textebene | Phase 8 (DET-01, DET-10) |
| **E2 Ausgabe** | fertige Datei gegen die Gold-Werte und die Kanarien | Leck-Prüfer aus Phase 5 | Phasen 6 und 7 (RED-, REL-02) |

REL-01 nennt die Leckrate als Hauptkennzahl des Testsatzes; der Spike hat sie auf E1 gemessen. Der Harness muss **beide** können, und der Bericht muss dazuschreiben, welche Ebene eine Zahl meint. Sonst vergleicht später jemand 1,1 % aus E1 mit 0 % aus E2 und zieht den falschen Schluss.

Schichtung (jede Zelle mit n): Kategorie (PERSON, STREET, PLZ, CITY, IBAN, TAX_ID, …, wie im Spike) x Format (pdf_text, pdf_scan, docx, odt) x Dokumenttyp (Bescheid, IFG-Antwort, Urteil, Ratsvorlage, Protokoll, Vermerk, Bürgerbrief) x Namensherkunft.

Statistik, damit kleine Zellen nicht lauter sind als sie dürfen:

- je Rate ein **Wilson-Intervall** (95 %), nicht das Normalintervall: bei Raten nahe 0 ist das Normalintervall falsch und würde eine Leckrate 0 als "sicher 0" ausweisen.
- je Dokumentkennzahl ein **Bootstrap über Dokumente** (Cluster), weil Zeichen innerhalb eines Dokuments nicht unabhängig sind.
- Zellen mit n < 30 Gold-Spannen werden als "nicht aussagekräftig" ausgewiesen statt mit einer Prozentzahl. Besser eine Lücke als eine Scheinzahl.

### Muster 6: Holdout-Tresor, technisch verschlossen

Vier Bausteine, zusammen erfüllen sie "nur zum Gate geöffnet" als Zugriffskontrolle:

1. **Versiegelung.** Dev-Teil und Holdout sind dokumentweise disjunkt und geschichtet gezogen (Format, Dokumenttyp, Namensherkunft), Vorschlag 70/30. Der Holdout (Dokumente plus Gold) liegt als ein Archiv, mit AESGCM verschlüsselt; der Schlüssel steht nirgends im Baum.
2. **Schlüsselhaltung.** Schlüssel als Secret einer GitHub-Umgebung (z. B. `release-gate`) mit Pflichtfreigabe durch den Owner. Nur der Gate-Job läuft in dieser Umgebung; jeder andere Job hat den Schlüssel nicht, auch nicht versehentlich. Lokal: Datei außerhalb des Repos, Pfad über `PII_HOLDOUT_KEY_FILE`, nie im Baum.
3. **Festlegung vor der Messung.** Der sha256 des versiegelten Archivs steht im Repo. Jede Öffnung prüft ihn zuerst. Damit kann niemand den Holdout nach einem schlechten Ergebnis stillschweigend anpassen; das ist der ganze Zweck eines Holdouts.
4. **Öffnungsregister.** Append-only-Datei (`.planning/holdout-openings.jsonl`): Zeitpunkt, Commit, Grund, Lauf-URL, Hash des Ergebnisberichts. Ein Test prüft, dass das Register nur wächst und dass jeder Gate-Lauf genau eine Zeile angehängt hat.

Dazu zwei Wächter, die verhindern, dass der Holdout durch die Hintertür in die Entwicklung sickert: ein Pfad-Gate (kein Test außerhalb von `ci/eval/holdout.py` liest den Holdout-Pfad oder die Schlüsselvariable, AST-geprüft wie bei den Kanarien) und ein Ausgabe-Gate (der Gate-Job gibt nur Aggregate aus, nie Spannen, nie Dokumenttext; sonst stünde der Goldstandard im öffentlichen Lauf-Log).

### Muster 7: Namensherkunft ehrlich messen

Begrifflich zuerst: gemessen wird die **Herkunft des Namens** (Sprachraum, Schreibweise), nicht die Herkunft einer Person. Die Gruppen heißen deshalb nach Sprachraum, nicht nach Volk oder Religion, und das Ergebnis darf nur für einen Zweck benutzt werden: zu zeigen, ob der Erkenner bei bestimmten Namensformen schlechter wird. Genau das ist der Punkt, denn deutsche NER-Modelle sind auf Nachrichten- und Wikipediatext trainiert, und ein Recall, der nur über "Müller" und "Schmidt" gemessen wird, ist geschönt.

Quellenlage, nach Belastbarkeit:

| Quelle | Was sie gibt | Lizenz | Konfidenz |
|---|---|---|---|
| "The Perception of Names in Experimental Studies on Ethnic Origin: A Cross-National Validation in Europe", Scientific Data 12:1883 (28.11.2025), DOI 10.1038/s41597-025-06153-8 | 1.078 Namen, in neun europäischen Ländern (Deutschland darunter) von 8.240 Befragten bewertet, 82.400 Bewertungen; validierte Zuordnung "wird als Minderheits-/Mehrheitsname wahrgenommen" | Artikel offen zugänglich; **Datenlizenz nicht bestätigt**, der Abschnitt "Data availability" muss vor Nutzung gelesen werden | MEDIUM |
| Wikidata-Namensitems (P407 Sprache des Namens, P1705) | Vornamen und Nachnamen mit Sprachzuordnung, groß und frei | CC0 | MEDIUM (Abdeckung und Qualität je Sprache schwankend) |
| Faker-Lokalisierungen (`de_DE`, `tr_TR`, `fr_FR`, `pl_PL`, `ar_AA`, `ru_RU`, …), im Spike bereits für `gen_synth.py` benutzt | lauffähige Namenslisten je Sprachraum, ohne Wahrnehmungsvalidierung | MIT (Faker), nur Dev-Gruppe | HIGH (Verfügbarkeit), LOW (Validität der Herkunftsbehauptung) |

Empfehlung: die Gruppen nach Sprachraum bilden (deutsch, türkisch, arabisch, polnisch, russisch in lateinischer Umschrift, vietnamesisch, italienisch, französisch), je Gruppe mindestens 30 Gold-Personen, damit die Zelle nach Muster 5 überhaupt auswertbar ist; die Namen aus der begutachteten Quelle nehmen, sofern deren Datenlizenz das trägt, sonst aus Wikidata (CC0) mit Faker als Füllung; jede Namenszeile mit Herkunftsangabe und Quelle in einer kleinen Tabelle im Repo festhalten. Schwierige Formen bewusst einbauen, weil dort die Lecks sitzen: Bindestrichnamen, mehrteilige Nachnamen ("van der Dussen", im Spike als Fehlerquelle gemessen), Umschriften mit diakritischen Zeichen, Namen, die zugleich deutsche Wörter sind, Doppelvornamen und Initialen (Spike: Initialen 22/30).

### Muster 8: Mutationstest und sein Verhältnis zum Zoo

LEAK-04 verlangt "Mutationstest mit Prüfer-Recall 100 % je Leckklasse". Definition für den Plan, damit Phase 5 sie übernehmen kann: für jede Klasse wird ein **sauberes** Ergebnis genommen und der Kanarienwert über genau den Kanal dieser Klasse wieder eingesetzt; der Prüfer muss ihn in 100 % der Fälle finden. Die Mutation selbst ist ein fremder Eingriff (qpdf, ZIP-Ersetzung, Signatur), kein Aufruf des Schwärzungscodes. Der Zoo liefert dafür die Vorlagen; der Mutationstest selbst gehört in Phase 5, seine Datengrundlage und die Klassenliste in Phase 4. Der Plan sollte die Schnittstelle (Manifest-Schlüssel, `proof`-Form) deshalb jetzt festschreiben und nicht später.

### Muster 9: Fremdmodell-Lauf als eingefrorenes Artefakt

Reproduzierbarkeit heißt hier nicht "derselbe Aufruf gibt dieselbe Antwort". `seed` ist bei Gemini ausdrücklich "best effort" und garantiert keine Determinismus; `gemini-3.1-pro-preview` ist außerdem ein Preview-Modell und kann zurückgezogen werden. Reproduzierbar wird der Lauf deshalb über das Artefakt:

```
annotate/runs/2026-12-xx/
  request.json      # Modell-ID, alle Parameter, sha256 des Prompts, sha256 je Dokument
  prompt.v1.txt     # unveränderlich; eine Änderung ist v2, nie eine Korrektur an v1
  response.<modell>.<dok>.json   # Rohantwort, unverändert
  SHA256SUMS
```

Weitere Festlegungen:

- **Keine Offsets vom Modell verlangen.** Zeichenpositionen aus einem Sprachmodell sind unzuverlässig. Statt dessen: wörtliche Zeichenkette plus etwa 20 Zeichen linker Kontext je Vorkommen; die Position bestimmt das Skript lokal durch exakte Suche. Mehrdeutigkeit löst der Kontext.
- **Stilles Abschneiden ist ein Fehler**, nicht ein kurzes Ergebnis (gleiche Regel wie DET-09): Stückelung mit Überlappung, Längenprüfung, `finish_reason` auswerten, bei Abbruch den Lauf als fehlgeschlagen führen.
- **Strukturierte Antwort** per JSON-Schema (beide Anbieter können das), damit das Format nicht geraten werden muss.
- **Zusammenführung:** beide Modelle einig, dann Gold-Kandidat; nur eines, dann Konfliktliste für den Owner (Owner-Entscheid 07.11.). Die eigene Erkennung fließt **nie** ein. Zusätzlich die Übereinstimmungsrate je Kategorie berichten: sie ist das Gütemaß des Goldstandards selbst.
- **Kostenrahmen, gerechnet:** bei 60 Holdout-Dokumenten mit je rund 4.000 Eingabe- und 2.000 Ausgabe-Token ergeben sich 240k Eingabe- und 120k Ausgabe-Token je Modell. Gemini (2 $ / 12 $): 0,48 + 1,44 = 1,92 $. GPT-6.1-sol (2 $ / 10 $): 0,48 + 1,20 = 1,68 $. Ein vollständiger Durchlauf kostet rund 3,60 $; drei Läufe zur Stabilitätsprüfung rund 11 $. Das deckt sich mit der Owner-Schätzung von 8 bis 11 $.
- **Nur öffentliche Dokumente, technisch durchgesetzt:** das Skript liest ausschließlich aus `corpus/public/`, prüft je Datei den Manifest-Eintrag `public: true` und `personal_data: none|officials_only` und den sha256, und bricht sonst ab. Netzziele auf die zwei API-Hosts begrenzt. Ein AST-Gate verbietet, dass Produktcode dieses Paket importiert.

### Muster 10: Testsatz als Echtstruktur mit Kunstpersonen

```
öffentliches Dokument (Paragraf 5 UrhG / DL-DE/Zero)
   |  Struktur, Wortwahl, Satzbau, Formatvielfalt übernehmen
   v
Platzhalter der Behörde ("[...]", "A.", "XXX", geschwärzte Flächen)
   |  Kunstpersonen einsetzen: Namen nach Muster 7, Anschriften erfunden,
   |  Kennziffern mit gültiger Prüfziffer (IBAN Mod 97, Steuer-ID ISO 7064,
   |  Ausweis ICAO 7-3-1, RV-Nummer VKVV Paragraf 4), Domains .example
   v
Gold DURCH KONSTRUKTION (jede eingesetzte Spanne ist bekannt)
   +  Fallen aus dem Spike mitführen: Amtsträger, Fristdaten, PLZ ohne Anschrift,
      IBAN mit falscher Prüfsumme, Gerichtsaktenzeichen, Behördenanschrift
   v
zwei Fremdmodelle als GEGENPROBE: finden sie Spannen, die wir nicht eingesetzt haben?
```

Der Nutzen der Fremdmodelle liegt genau hier: das Konstruktionsgold kann unvollständig sein (eine Kopfzeile, eine Fußnote, ein Name im Briefkopf, den niemand bedacht hat). Eine unabhängige Hand, die das Dokument ohne unsere Spannenliste liest, findet solche Reste. Dass sie zugleich Dinge markiert, die wir bewusst nicht schwärzen (Amtsträger), ist kein Fehler, sondern die Konfliktliste für den Owner.

### Anti-Patterns to Avoid

- **Zoo-Dateien mit PyMuPDF, pikepdf oder python-docx schreiben.** Verletzt die Gegenprobenregel unmittelbar; der Spike hat gezeigt, dass gerade die Extraktoren uneins sind (5.2).
- **Byte-Gleichheit als Versionierung von Word-Dateien.** Nicht erreichbar; führt zu einem Test, der aus Verzweiflung aufgeweicht wird.
- **Den Holdout nur durch eine Verabredung schützen.** "Wir schauen nicht hin" ist keine Kontrolle und lässt sich nicht belegen.
- **Leckrate ohne Angabe der Messebene und der Zellenbesetzung berichten.** Erzeugt Vergleiche, die nicht gelten.
- **Modellantworten als Trainingsdaten aufheben.** Durch die geprüften Nutzungsbedingungen ausgeschlossen (Owner 07.11.); der Lauf-Ordner gehört in den Tresor, nicht in einen Datensatz.
- **Echte Personendaten aus Ratsvorlagen an die APIs schicken**, nur weil das Dokument öffentlich ist. Öffentlich heißt nicht personenbezugsfrei.
- **Den Zoo in dieselbe Datei packen wie die Phase-3-Fixtures.** Zwei Zwecke, zwei Namensräume; sonst kollidieren Marker und niemand weiß, welcher Test welche Aussage trägt.

## Don't Hand-Roll

| Problem | Nicht bauen | Statt dessen | Warum |
|---|---|---|---|
| PDF-Struktur variieren (Objektströme, Verschlüsselung, Linearisierung) | eigener PDF-Schreiber | qpdf 12.2.0-1 als Binary | Ein eigener Schreiber bildet genau die Annahmen ab, die der Prüfer auch hat |
| Office-Teile erzeugen, die nur Word schreibt | handgeschriebenes OOXML | Word, einmalig, eingefroren | Phase 3 zeigt, wie weit Roh-XML trägt; für SmartArt, Diagramm-Cache und Datenbindung trägt es nicht |
| Vertrauensbereiche für Raten | Normalapproximation von Hand | Wilson-Intervall, Bootstrap über Dokumente | Bei Raten nahe 0 ist die Normalapproximation nachweislich falsch |
| Symmetrische Verschlüsselung des Tresors | eigenes XOR/Passwortschema | AESGCM aus `cryptography` oder `age` | Authentifizierte Verschlüsselung; ein unbemerkt verändertes Archiv wäre ein stiller Holdout-Verlust |
| Namenslisten nach Herkunft | aus dem Bauch zusammengestellte Liste | begutachtete Quelle bzw. Wikidata (CC0), je Zeile mit Quelle | Eine selbst geraten zusammengestellte Liste misst die eigenen Vorannahmen |
| Prüfziffer-gültige Kennziffern | Zufallszahlen | Generatoren aus dem Spike (`gen_synth.py`, alle Prüfziffern nach Spezifikation) | Existiert bereits und ist gemessen |
| Herunterladen öffentlicher Dokumente | frisches `requests`-Skript | Muster `ci/fetch_corpus.py` (Allowlist, Größengrenze, sha256, `.tmp` + `os.replace`, generischer User-Agent) | Fertig, geprüft, mehrfach gegen echte Weiterleitungen nachgezogen |

**Key insight:** In dieser Phase ist die größte Gefahr nicht ein schwacher Erkenner, sondern ein Maßstab, der zu gut aussieht. Alles, was den Maßstab bequemer macht (eigener Erzeuger, eigener Extraktor, eigene Namensliste, offener Holdout), macht ihn zugleich blinder für genau die Fehler, die das Produkt später machen wird.

## Runtime State Inventory

Keine Umbenennung, kein Refactoring, keine Migration: Phase 4 legt neue Artefakte an und ändert keinen bestehenden Laufzeitzustand. Trotzdem drei Punkte, die außerhalb des Repos liegen und die der Plan benennen muss:

| Kategorie | Befund | Maßnahme |
|---|---|---|
| Gespeicherte Daten | keine. Der Zoo berührt keine Datenbank; `state.db` hat keine Spalte für Dokumenttext (Phase 2/3) | keine |
| Lebende Dienstkonfiguration | **GitHub-Umgebung `release-gate` mit Pflichtfreigabe** existiert noch nicht; sie lebt in den Repo-Einstellungen, nicht in git | Owner legt sie an (Open Question 4) |
| Geheimnisse und Umgebungsvariablen | **neu:** Holdout-Schlüssel, Gemini-API-Schlüssel, OpenAI-API-Schlüssel. Keiner darf in den Produktcontainer, keiner in einen Workflow außer dem Gate-Job | Secrets der Umgebung `release-gate`; `.gitignore` sperrt `.env` und `*.key` bereits |
| Vom Betriebssystem gehaltener Zustand | keine Aufgabenplanung, kein Dienst | keine |
| Bauartefakte | Erzeugerrechner: Word-Profil und LibreOffice-Profil erzeugen Temporärdateien mit Kanarien; der Erzeugerlauf muss sein Profilverzeichnis danach löschen (Muster aus `convert_corpus.py`) | im Rezept festhalten |

## Common Pitfalls

### Pitfall 1: qpdf und pikepdf sind dieselbe Bibliothek
**Was schiefgeht:** Eine Zoo-Datei wird mit qpdf gebaut, der Leck-Prüfer liest sie mit pikepdf, der Test ist grün, und bewiesen ist nur, dass libqpdf sich selbst lesen kann.
**Warum:** pikepdf ist die Python-Bindung von libqpdf; im Spike war pikepdf Prüfer C.
**Wie vermeiden:** qpdf nur für strukturelle Varianten (Z18) einsetzen, nie als einzigen Erzeuger einer Klasse; jede Klasse zusätzlich über mindestens einen Kanal nachweisen, der nicht libqpdf benutzt (pypdf, pdfminer.six, OCR, ZIP-Rohsuche).
**Warnzeichen:** eine Klasse, deren `proof` nur pikepdf nennt.

### Pitfall 2: `.gitattributes` verstümmelt eingecheckte Belegdateien
**Was schiefgeht:** `* text=auto eol=lf` steht an erster Stelle in `.gitattributes`; als binär markiert sind bisher nur `*.png` und `*.jpg`. Eine eingecheckte DOCX, ODT oder PDF kann bei Auschecken mit anderer Einstellung verändert werden, und dann stimmt der sha256 nicht mehr oder, schlimmer, die Datei stimmt nicht mehr.
**Warum:** Git erkennt Binärdateien bei `text=auto` zwar meist, aber "meist" ist für einen Maßstab zu wenig.
**Wie vermeiden:** vor dem ersten eingecheckten Zoo-Objekt `*.pdf binary`, `*.docx binary`, `*.odt binary`, `*.p12 binary` ergänzen; ein Test prüft nach dem Auschecken den sha256 jeder Zoo-Datei gegen das Manifest.
**Warnzeichen:** Hashabweichung nur auf einem Rechner.

### Pitfall 3: Der Kanarienwert zerfällt beim Schreiben
**Was schiefgeht:** Word oder LibreOffice zerlegen den Marker in mehrere Läufe (`w:r`) oder Textspannen, setzen eine Rechtschreibmarkierung oder eine Silbentrennung hinein; die ZIP-Rohsuche findet ihn nicht mehr und der Test meldet fälschlich "keine Klasse".
**Warum:** Textlaufgrenzen sind beim Schreiben nicht vorhersehbar (Spike 5.3: Ersetzen über Laufgrenzen hinweg war nötig).
**Wie vermeiden:** Marker ohne Leerzeichen und ohne Trennstellen, Rechtschreibprüfung im Erzeugerprofil aus; der Klassennachweis sucht zusätzlich die normalisierte Form über Laufgrenzen hinweg; und der Nachweis läuft direkt nach der Erzeugung, nicht erst Wochen später.
**Warnzeichen:** Marker im Text sichtbar, in der Rohsuche nicht auffindbar.

### Pitfall 4: Zwei Modelle, die sich einig und zugleich falsch sind
**Was schiefgeht:** Beide Fremdmodelle übersehen dieselbe Spanne (etwa eine Initiale oder ein Geburtsdatum ohne Kontextwort), die Übereinstimmung gilt als Gold, und die Lücke wandert in den Maßstab.
**Warum:** Modelle derselben Generation teilen Schwächen; der Spike hat genau diese Fälle als schwierig gemessen (Initialen 73 %, Geburtsdaten ohne Kontextwort 13/86).
**Wie vermeiden:** Das Konstruktionsgold (Muster 10) bleibt die Hauptquelle; die Modelle sind Gegenprobe, nicht Quelle. Zusätzlich die vom Owner verlangte Stichprobe je Kategorie und Namensherkunft von Hand prüfen.
**Warnzeichen:** Übereinstimmungsrate nahe 100 % in einer Kategorie, die der Spike als schwierig ausgewiesen hat.

### Pitfall 5: Öffentlich heißt nicht personenbezugsfrei
**Was schiefgeht:** Eine Ratsvorlage mit den Namen von Einwendern geht an zwei US-APIs. Das Dokument ist öffentlich, die Übermittlung ist trotzdem eine Verarbeitung personenbezogener Daten.
**Warum:** Paragraf 5 UrhG regelt das Urheberrecht, nicht den Datenschutz.
**Wie vermeiden:** Nur Dokumente mit `personal_data: none` (Kunstpersonen) oder `officials_only` an die APIs; das Manifest erzwingt es, das Skript prüft es (Muster 9).
**Warnzeichen:** ein Dokument im Upload-Verzeichnis ohne Manifest-Eintrag.

### Pitfall 6: Das Änderungsverbot gilt gerade für die Dokumente, die wir ändern wollen
**Was schiefgeht:** Eine bearbeitete Ratsvorlage (Kunstpersonen eingesetzt) landet im Repo. Paragraf 5 Abs. 2 UrhG nimmt sonstige amtliche Werke vom Schutz aus, ordnet aber Paragraf 62 Abs. 1 bis 3 (Änderungsverbot) und Paragraf 63 Abs. 1 und 2 (Quellenangabe) entsprechend an. CC BY-ND des Transparenzportals verbietet die Verbreitung von Bearbeitungen ohnehin.
**Warum:** Abs. 1 (Entscheidungen, Gesetze) kennt diese Verweisung nicht, Abs. 2 schon. Das ist ein echter Unterschied zwischen Urteil und Ratsvorlage.
**Wie vermeiden:** Bearbeitete Fassungen bleiben lokal bzw. im Tresor. Ins Repo kommt nur, was selbst verfasst oder unter DL-DE/Zero-2.0 steht. Quellenangabe je Datei im Manifest.
**Warnzeichen:** eine Datei im Repo, deren `origin.stage` "C" ist.

### Pitfall 7: Preview-Modell verschwindet
**Was schiefgeht:** `gemini-3.1-pro-preview` wird abgelöst, der Gate-Lauf schlägt fehl, und der Goldstandard lässt sich nicht wiederherstellen.
**Wie vermeiden:** Die Antworten sind das Artefakt (Muster 9), der erneute Aufruf ist eine Gegenprobe. Fehlt das Modell, wird das im Register vermerkt, der Goldstandard bleibt gültig, und ein Modellwechsel ist ein eigener Owner-Entscheid.

### Pitfall 8: Der Harness misst die Schwärzung, nicht die Datei
**Was schiefgeht:** Die Leckrate wird aus der Spannenliste gerechnet, die fertige PDF hat aber zusätzlich Metadaten, Lesezeichen und eine Altrevision. Der Spike hat genau das gemessen: "angewendet, ohne Bereinigung" war im Seitentext sauber und leckte 16/88 über Metadaten.
**Wie vermeiden:** Messebene E2 verpflichtend mitführen (Muster 5), und zwar mit dem Prüfer aus Phase 5, nicht mit einem Extraktor.

### Pitfall 9: Exakter Abgleich meldet fälschlich "sauber"
**Was schiefgeht:** In LibreOffice-PDFs liefern pypdf und pdfminer einzelne Glyphen falsch ("Schu\x12ler"); ein exakter Abgleich fand im **ungeschwärzten** Original nur 81/88 (Spike 5.2).
**Wie vermeiden:** Der Harness nutzt denselben unscharfen Abgleich wie der Prüfer (NFKD, Diakritika weg, Joker für unlesbare Zeichen, 1 bis 2 Abweichungen, rapidfuzz) und führt vor jeder Messreihe eine Positivkontrolle auf dem Original.
**Warnzeichen:** Recall 100 % auf einem LibreOffice-PDF ohne vorherige Positivkontrolle.

### Pitfall 10: qpdf zerstört die Klasse, die es belegen soll
**Was schiefgeht:** Eine Normalisierung mit `qpdf --deterministic-id` wird über alle Zoo-PDF gelegt, um Hash-Rauschen zu dämpfen. Bei Z05 (Signatur) und P2 (inkrementell) schreibt qpdf die Datei vollständig neu und entfernt damit genau die zweite Revision.
**Wie vermeiden:** Normalisierung nur für Klassen erlauben, deren `proof` nicht revisionsbasiert ist; Manifest-Feld `normalise: false` für Z05 und P2; ein Test prüft nach jeder Normalisierung erneut den Klassennachweis.

### Pitfall 11: Kanarienwerte im Lauf-Log
**Was schiefgeht:** Ein roter Test druckt den Marker samt Umgebung in ein öffentliches Lauf-Log.
**Wie vermeiden:** Zoo-Marker sind keine Geheimnisse (sie stehen im Repo), aber die Gold-Spannen des Holdouts sind es. Für den Gate-Job gilt die Regel aus `canaries.py` sinngemäß: Wahrheitswert auf der Assert-Zeile, Fingerabdruck in der Meldung.

### Pitfall 12: Das CI-Korpus wächst, bis das Repo schwer wird
**Was schiefgeht:** "Klein" ist ohne Zahl keine Grenze.
**Wie vermeiden:** Budget im Manifest festschreiben (Vorschlag: je Datei höchstens 200 kB, gesamt höchstens 5 MB) und als Test prüfen. Alles darüber ist Stufe C.

## Code Examples

### Word-Klassen auf dem Erzeugerrechner (Stufe B)

```powershell
# ci/zoo/build_windows.ps1 (Auszug). Läuft nur auf dem Erzeugerrechner, nie in CI.
# Protokolliert die Build-Nummer, weil Microsoft 365 sich selbst aktualisiert.
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$build = (Get-Item 'C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE').VersionInfo.ProductVersion

$doc = $word.Documents.Add()
# Z15: drei Kopfzeilenvarianten mit je eigener Kanarie
$sec = $doc.Sections.Item(1)
$doc.PageSetup.DifferentFirstPageHeaderFooter = $true
$doc.PageSetup.OddAndEvenPagesHeaderFooter = $true
$sec.Headers.Item(2).Range.Text = 'PIIKANARIE7Q4XZ9ZHDRFIRST'   # wdHeaderFooterFirstPage
$sec.Headers.Item(1).Range.Text = 'PIIKANARIE7Q4XZ9ZHDRPRIM'    # wdHeaderFooterPrimary
$sec.Headers.Item(3).Range.Text = 'PIIKANARIE7Q4XZ9ZHDREVEN'    # wdHeaderFooterEvenPages
$doc.SaveAs2([ref]"$out\docx_header_variants.docx", [ref]16)     # wdFormatXMLDocument
$doc.Close(0)
$word.Quit()
# Danach: sha256, Klassennachweis, Eintrag ins Manifest mit $build
```

### Strukturvarianten mit qpdf (Stufe A, Z18)

```bash
# Dieselbe Quelle, vier Strukturen: der Rohsucher des Prüfers muss den Marker in allen finden.
qpdf --object-streams=disable  --compress-streams=n in.pdf out_plain.pdf
qpdf --object-streams=generate --compress-streams=y in.pdf out_objstm.pdf
qpdf --linearize                                   in.pdf out_linear.pdf
qpdf --encrypt --user-password= --owner-password=zoo --bits=256 -- in.pdf out_enc.pdf
# Nie auf Z05 und P2 anwenden: qpdf schreibt vollständig neu und löscht die zweite Revision.
```

### Klassennachweis, datengetrieben aus dem Manifest

```python
# backend/tests/test_zoo_class_proof.py (Skizze)
@pytest.mark.parametrize("entry", load_manifest(), ids=lambda e: e["key"])
def test_class_is_provable(entry: dict, zoo_dir: Path) -> None:
    blob = (zoo_dir / entry["file"]).read_bytes()
    found = probe(entry["proof"], blob)          # genau der Kanal der Klasse
    assert set(entry["markers"].values()) <= found, entry["key"]
    # Gegenkontrolle: in der neutralen Datei findet derselbe Kanal nichts.
    neutral = (zoo_dir / "files/neutral.docx").read_bytes()
    assert not probe(entry["proof"], neutral)
```

### Leckrate und Wilson-Intervall

```python
def leak_rate(gold_spans, covered) -> tuple[int, int]:
    """(ungedeckte Nicht-Leerzeichen, alle Nicht-Leerzeichen in Gold-Spannen)."""
    total = sum(1 for s in gold_spans for i in range(s.start, s.end) if not s.text[i - s.start].isspace())
    leaked = sum(1 for s in gold_spans for i in range(s.start, s.end)
                 if i not in covered and not s.text[i - s.start].isspace())
    return leaked, total

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95-Prozent-Intervall, auch bei k = 0 brauchbar (Normalapproximation ist es nicht)."""
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))
```

### Tresor versiegeln und öffnen

```python
# ci/eval/holdout.py (Skizze). cryptography steckt bereits über pdfminer.six im Baum.
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def seal(plain: bytes, key: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, plain, b"pii-holdout-v1")

def open_sealed(blob: bytes, key: bytes, expected_sha256: str, reason: str) -> bytes:
    if hashlib.sha256(blob).hexdigest() != expected_sha256:
        raise SystemExit("Holdout-Archiv weicht vom festgeschriebenen Hash ab")
    plain = AESGCM(key).decrypt(blob[:12], blob[12:], b"pii-holdout-v1")
    append_opening_record(reason)      # append-only, wird im Test geprüft
    return plain
```

### Prompt-Gerüst für beide Modelle (festgeschrieben als v1)

```text
Du bekommst den Text eines öffentlichen deutschen Verwaltungs- oder Gerichtsdokuments.
Nenne jede Stelle, die eine natürliche Person identifiziert oder identifizierbar macht.
Antworte ausschließlich im vorgegebenen JSON-Schema.
Für jedes Vorkommen: die wörtliche Zeichenkette, die Kategorie aus der festen Liste,
und die 20 Zeichen, die unmittelbar davor stehen. Keine Positionen, keine Zusammenfassung,
keine Erklärung. Wenn der Text abgeschnitten erscheint, setze "truncated": true.
```

## State of the Art

| Früher | Heute | Seit | Bedeutung |
|---|---|---|---|
| Goldstandard von einem Forschungspartner beziehen (FAU/ALeKS) | eigener Goldstandard aus öffentlichen Dokumenten | Owner 07.11.2026 (Absage Prof. Adrian) | Die Herkunftsfrage wird Teil der Phase, nicht ihre Voraussetzung |
| "Von anderer Hand" = zweiter Mensch | "Von anderer Hand" = zwei fremde Modelle mit festgeschriebener Version | Owner 07.11.2026 | Unabhängigkeit wird bezahlbar, dafür braucht sie ein Artefakt statt eines Protokolls |
| Bundesrecht über rechtsprechung-im-internet.de und gesetze-im-internet.de | NeuRIS/rechtsinformationen.bund.de mit offener Schnittstelle löst beide ab, Testbetrieb seit 2025 | laufend | Für eine Quelle, die Jahre halten soll, die neue Schnittstelle prüfen; Nutzungsbedingungen noch nicht belegt |
| Belegdateien als handgeschriebenes Roh-XML (Phase 3) | zusätzlich Dateien aus fremden Werkzeugen (Phase 4) | diese Phase | Roh-XML beweist das Lesen, fremde Werkzeuge beweisen die Wirklichkeit |

**Veraltet oder nicht mehr tragfähig:**
- `ocrmypdf`/`pytesseract` als Erzeuger von Scan-Klassen: ocrmypdf benutzt pikepdf, also dieselbe Bibliothek wie der Prüfer.
- Die Annahme, ein fester `seed` mache einen Modelllauf wiederholbar: bei Gemini ausdrücklich nur "best effort".

## Assumptions Log

| # | Annahme | Abschnitt | Risiko, wenn falsch |
|---|---|---|---|
| A1 | Word 16.0.20625.20232 erzeugt die Klassen Z10 bis Z15 so, dass der Marker in genau dem genannten ZIP-Teil landet | Muster 1 | Rezept muss angepasst werden; Aufwand, kein Scheitern. Durch den Klassennachweis sofort sichtbar |
| A2 | LibreOffice-Export erzeugt `/ActualText` (Z02) und ein geteiltes Kopfzeilen-XObject (Z06) | Muster 1 | Klasse braucht ein anderes Werkzeug; Fallback Word |
| A3 | JSignPdf 3.2.0 schreibt die Signatur als inkrementelle Revision (Anhängemodus) | Z05, P2 | Positivkontrolle P2 müsste aus Acrobat kommen, das fehlt. Dann Open Question 2 |
| A4 | Gemini-Preis 2 $ / 12 $ je 1 Mio. Token | Kostenrechnung | Rahmen verschiebt sich; Owner-Entscheid über Budget |
| A5 | Die Datenlizenz des Perzeptionsdatensatzes erlaubt die Nutzung der Namen | Muster 7 | Rückfall auf Wikidata (CC0); Validität sinkt, Messung bleibt möglich |
| A6 | Die geplante GitHub-Umgebung mit Pflichtfreigabe steht im Tarif des Repos zur Verfügung | Muster 6 | Rückfall: Schlüssel nur lokal beim Owner, Gate-Lauf startet der Owner von Hand |
| A7 | 60 Holdout-Dokumente mit je 4.000 Eingabe-Token sind der richtige Umfang | Kostenrechnung | Umfang und Kosten skalieren linear; Owner entscheidet |
| A8 | `cryptography` ist in der Dev-Umgebung importierbar (über pdfminer.six) | Muster 6 | Sonst `age` als Systempaket |

## Open Questions (RESOLVED 17.12.2026, beim Planen)

Keine dieser Fragen ist mehr offen. Aufloesung je Frage, mit Fundstelle:

| Frage | Aufloesung | Fundstelle |
|---|---|---|
| 1 Scanner fuer Z09 | kein Geraet; Ersatzpruefung ueber kuenstlich gebaute Bildebenen, Restrisiko ins Register | 04-CONTEXT.md D-04-01; Plan 04-14; Register AR-04-01 in Plan 04-21 |
| 2 Acrobat | wird beschafft; Windows-Runde von Hand mit Herstellungsprotokoll und sha256, blockiert nichts | 04-CONTEXT.md D-04-02; Plan 04-15 |
| 3 Umfang und Teilung des Testsatzes | 400 gesamt (240 DE, 80 EN, 80 FR), 120 im Holdout (72/24/24), Entwicklungsteil 168/56/56 | 04-CONTEXT.md D-04-03 und A-04-01; Festlegung mit Nachrechnung in Plan 04-08 |
| 4 Tresorschluessel und Umgebung | noch nicht entschieden gewesen (O-04-01), beide Wege gebaut, Entscheid wird eingeholt | Plan 04-06 (Technik fuer beide Wege), Plan 04-19 (Entscheid) |
| 5 API-Schluessel und Ort des Laufs | Owner legt beide Konten an, Schluessel als Geheimnisse, Abruf im Runner; bei Weg B vom Owner-Rechner | 04-CONTEXT.md D-04-05; Plaene 04-19 und 04-20 |
| 6 Sprachen des Testsatzes | gleich dreisprachig fuellen, nicht nur strukturell vorbereiten | 04-CONTEXT.md D-04-04; Plan 04-12 |
| 7 NeuRIS-Nutzungsbedingungen | vor dem ersten Abruf lesen und woertlich zitieren; bis dahin nur einzelne Entscheidungen nach Paragraf 5 Abs. 1 UrhG, kein Massendownload | Plan 04-05, Task 1 |

Der urspruengliche Wortlaut der Fragen bleibt darunter stehen, damit die Begruendungen nachlesbar sind.

1. **Scanner für die MRC-/Scan-Klasse (Z09).**
   Was wir wissen: an diesem Rechner ist kein Scanner und kein Multifunktionsgerät angeschlossen; SCAN-01 bis SCAN-04 sind aber v1-Anforderungen.
   Was unklar ist: ob der Owner Zugriff auf ein Gerät hat (Büro-MFP, Behördengerät, Handy-Scan-App).
   Empfehlung: Owner fragen. Ersatzweise ein öffentlich verfügbares, echt gescanntes Behörden-PDF als Stufe C aufnehmen (kein Kanarienwert möglich, daher nur als Formprobe) und die Kanarien-Variante bis zum Gerät zurückstellen.

2. **Acrobat.**
   Was wir wissen: kein Adobe-Produkt installiert; Kriterium 1 nennt Acrobat als möglichen Erzeuger, nicht als Pflicht ("Word, LibreOffice, Acrobat, qpdf oder Scannern").
   Empfehlung: ohne Acrobat planen, die inkrementelle Positivkontrolle über JSignPdf führen, und im RESIDUAL festhalten, dass Acrobat-spezifisches Verhalten (Sanitize, Redaction-Annotation von Acrobat) nicht gemessen wurde.

3. **Umfang und Teilung des Testsatzes.** Wie viele Dokumente insgesamt, wie viele im Holdout? Vorschlag 200 Dokumente, davon 60 im Holdout, geschichtet nach Format, Dokumenttyp und Namensherkunft. Kosten und Laufzeit hängen daran.

4. **Wer hält den Tresorschlüssel, und wie heißt die Umgebung?** Vorschlag: GitHub-Umgebung `release-gate` mit Pflichtfreigabe durch den Owner, Schlüssel zusätzlich offline beim Owner.

5. **API-Schlüssel.** Wer legt die beiden Konten an, und sollen die Läufe über den Runner oder vom Owner-Rechner aus gehen? Der Runner ist reproduzierbarer, braucht aber die Schlüssel als Secret.

6. **Sprachen des Testsatzes.** DET-10 verlangt gemessene Leckraten für EN und FR. Soll Phase 4 die Schichtung gleich dreisprachig anlegen (mehr Arbeit jetzt, sauberes Gate in Phase 8) oder zunächst nur DE?
   Empfehlung: Struktur dreisprachig anlegen, Füllung DE zuerst, EN/FR als eigene Welle.

7. **Rechtsinformationsportal des Bundes (NeuRIS).** Nutzungsbedingungen und Lizenz sind nicht belegt. Empfehlung: vor dem Bau einmal die Nutzungsbedingungen prüfen; bis dahin auf Paragraf 5 Abs. 1 UrhG abstellen und nur einzelne Entscheidungen abrufen, keinen Massendownload (das Datenbankrecht des Portals bleibt vom Paragrafen 5 unberührt).

## Environment Availability

Auf diesem Rechner am 17.12.2026 gemessen:

| Abhängigkeit | Gebraucht von | Vorhanden | Version | Rückfall |
|---|---|---|---|---|
| Microsoft Word | Z01, Z03, Z04, Z07, Z10 bis Z15, Z17 | ja | 16.0.20625.20232 (O365ProPlusRetail) | keiner; ohne Word entfallen fünf Klassen |
| LibreOffice (Windows) | Z02, Z06, Z08, Z16, Z17, P1 | ja | 26.2.4.2 | LibreOffice im Testimage |
| LibreOffice (Container) | Stufe A | ja (Testimage, `soffice_gate.py`) | trixie, 4:26.8.3.1-0+deb13u1 (15.12.2026) | - |
| qpdf | Z18, Normalisierung | **nein, lokal** | trixie 12.2.0-1 (amd64 + arm64) | apt im Erzeuger-Job |
| Ghostscript | optional | nein | - | nicht nötig |
| Tesseract (Windows) | Gegenprobe beim Erzeugen | ja (`C:\Program Files\Tesseract-OCR`) | nicht ausgelesen | gepinnte Debian-Version im Container |
| Java-Laufzeit (JSignPdf) | Z05, P2 | nicht geprüft | - | `default-jre-headless` im Erzeuger-Job |
| Adobe Acrobat | Acrobat-spezifische Klassen | **nein** | - | JSignPdf für die inkrementelle Revision; Rest entfällt |
| Scanner / MFP | Z09 | **nein** | - | keiner, siehe Open Question 1 |
| Python | Harness, Manifest | ja | 3.13.17 | - |
| Docker | Containerläufe | installiert, aber Owner-Regel: Messungen laufen in CI | - | sandbox.yml |

**Fehlende Abhängigkeiten ohne Rückfall:** Scanner (Z09), Acrobat (Acrobat-spezifische Varianten).
**Fehlende Abhängigkeiten mit Rückfall:** qpdf und Java (beide per apt im Erzeuger-Job), Tesseract-Version (im Container gepinnt vorhanden).

## Validation Architecture

### Test Framework

| Eigenschaft | Wert |
|---|---|
| Framework | pytest, Konfiguration in `backend/pyproject.toml` (`testpaths = ["tests"]`, Marker `container`, `linux`) |
| Konfigurationsdatei | `backend/pyproject.toml`, Abschnitt `[tool.pytest.ini_options]` |
| Schneller Lauf | `cd backend && uv run pytest -q -m "not container" tests/test_zoo_manifest.py tests/test_eval_metrics.py` |
| Vollständiger Lauf | `cd backend && uv run pytest -q -rs -m "not container" --cov=src/pii_redaction_backend --cov-report=term` (wie python.yml, Zeile 93) |
| Containerlauf | über `sandbox.yml`, Marker `container` (LibreOffice- und qpdf-Erzeugung, OCR-Nachweise) |

### Phase Requirements -> Test Map

| Req | Verhalten | Testart | Befehl | Datei vorhanden? |
|---|---|---|---|---|
| LEAK-04 | Manifest nennt jede Leckklasse genau einmal, Hashes und Größen stimmen, kein Marker im Dateinamen | unit | `uv run pytest tests/test_zoo_manifest.py -x` | Wave 0 |
| LEAK-04 | Jede Zoo-Datei beweist ihre Klasse über den Kanal aus `proof`, mit Gegenkontrolle | unit | `uv run pytest tests/test_zoo_class_proof.py -x` | Wave 0 |
| LEAK-04 | Positivkontrollen Overlay und inkrementell werden als Leck erkannt | unit | `uv run pytest tests/test_zoo_positive_controls.py -x` | Wave 0 |
| LEAK-04 | Stufe-A-Dateien lassen sich im Testimage neu bauen und bestehen denselben Nachweis (amd64 und arm64) | container | `uv run pytest -m container tests/test_container_zoo_build.py -x` | Wave 0 |
| LEAK-04 | Erzeuger und Harness importieren keinen Produkt-, PyMuPDF- oder pikepdf-Code | unit (AST) | `uv run pytest tests/test_zoo_independence.py -x` | Wave 0 |
| REL-01 | Leckrate, Dokumentanteil, Recall und Wilson-Intervall stimmen auf handgerechneten Fällen, Randfälle n=0 und k=0 | unit | `uv run pytest tests/test_eval_metrics.py -x` | Wave 0 |
| REL-01 | Schichtung vollständig; Zellen mit n < 30 als nicht aussagekräftig ausgewiesen | unit | `uv run pytest tests/test_eval_report.py -x` | Wave 0 |
| REL-01 | Holdout: kein Klartext im Baum, Hashprüfung greift, Register wächst nur | unit | `uv run pytest tests/test_holdout_seal.py -x` | Wave 0 |
| REL-01 | Namensherkunft: jede Gruppe mit mindestens 30 Gold-Personen, jede Namenszeile mit Quelle | unit | `uv run pytest tests/test_name_origins.py -x` | Wave 0 |
| REL-01 | CI-Korpus hält das Größenbudget und trägt eine Lizenzangabe je Datei | unit | `uv run pytest tests/test_ci_corpus_budget.py -x` | Wave 0 |
| manuell | Stichprobe je Kategorie und Namensherkunft, Widersprüche der beiden Modelle | checkpoint | Owner-Vorlage, nicht automatisierbar | Wave n |

### Sampling Rate

- **Je Commit:** `uv run pytest -q -m "not container" tests/test_zoo_manifest.py tests/test_zoo_class_proof.py tests/test_eval_metrics.py`
- **Je Welle:** vollständiger Lauf ohne Containermarker plus `ruff`, `pyright`, `vulture`
- **Phasentor:** Containerlauf in `sandbox.yml` auf amd64 und arm64 grün, Manifest vollständig, Öffnungsregister konsistent

### Wave 0 Gaps

- [ ] `ci/zoo/manifest.json` und `backend/tests/zoo_markers.py` (Markernamen nach dem Muster von `index_markers.py`, mit AST-Lesen statt Import)
- [ ] `.gitattributes` um `*.pdf binary`, `*.docx binary`, `*.odt binary`, `*.p12 binary` ergänzen (Pitfall 2), bevor die erste Belegdatei eingecheckt wird
- [ ] `backend/tests/test_zoo_manifest.py`, `test_zoo_class_proof.py`, `test_zoo_independence.py`
- [ ] `ci/eval/metrics.py` mit Wilson und Bootstrap, dazu `test_eval_metrics.py`
- [ ] `ci/corpus/sources.json` mit Lizenz- und Personenbezugsfeld je Quelle
- [ ] Erzeuger-Job im Workflow (qpdf per apt, Marker `container`, beide Architekturen)
- [ ] Keine neue Testframework-Installation nötig

## Security Domain

### Applicable ASVS Categories

| ASVS-Kategorie | Trifft zu | Standardmaßnahme |
|---|---|---|
| V2 Authentifizierung | nein | Phase 4 hat keine Nutzerschnittstelle |
| V3 Sitzungen | nein | - |
| V4 Zugriffskontrolle | **ja** | Der Holdout-Schlüssel liegt in einer GitHub-Umgebung mit Pflichtfreigabe; kein anderer Job erhält ihn (Muster 6) |
| V5 Eingabeprüfung | **ja** | Zoo- und Korpusdateien sind fremde Dateien: jede Prüfung, die sie parst, läuft im Jail-Profil aus Phase 2 (SAFE-01); Zip-Bomben- und XXE-Schutz aus `intake` gilt unverändert |
| V6 Kryptographie | **ja** | AESGCM aus `cryptography` bzw. `age`; kein eigenes Schema; sha256-Festlegung vor der Messung |
| V7 Protokollierung | **ja** | Gate-Job gibt nur Aggregate aus; Goldspannen und Dokumenttext nie ins Lauf-Log (Regel aus `canaries.py`) |
| V9/V10 Kommunikation und Abhängigkeiten | **ja** | Downloads nur über https mit Host-Allowlist, fester Größe und sha256 (`fetch_corpus.py`-Muster); JSignPdf-Asset mit sha256 festschreiben |

### Known Threat Patterns

| Muster | STRIDE | Standardmaßnahme |
|---|---|---|
| Präparierte Zoo-/Korpusdatei bringt den Harness-Parser zu Fall | Denial of Service | Parsen nur im Kindprozess mit RLIMIT und Zeitgrenze (Phase 2) |
| Holdout sickert in die Entwicklung und der Maßstab wird stumpf | Information Disclosure | Pfad-Gate, Ausgabe-Gate, Öffnungsregister, Hashfestlegung |
| Nachträgliche Änderung des Holdouts nach einem schlechten Ergebnis | Tampering | sha256 im Repo, AESGCM-Authentifizierung, append-only Register |
| Personenbezogene Daten gehen versehentlich an die zwei APIs | Information Disclosure | Manifestfeld `personal_data`, Prüfung im Skript, Kunstpersonen statt echter Namen |
| Untergeschobenes Signierwerkzeug (JSignPdf aus unbekannter Quelle) | Spoofing/Tampering | Release-Asset mit sha256 und Host-Allowlist, Lizenzdatei ablegen |
| API-Schlüssel im Lauf-Log oder im Container | Information Disclosure | Secrets nur im Gate-Job, nie im Produktimage; `.gitignore` sperrt `.env`/`*.key` |

## Sources

### Primary (HIGH confidence)
- Eigene Messung auf diesem Rechner, 17.12.2026: Word `16.0.20625.20232` (O365ProPlusRetail), LibreOffice `26.2.4.2`, Python `3.13.17`, kein Adobe-Ordner unter `C:\Program Files`, Tesseract-Installation vorhanden, qpdf/Ghostscript/pdftk/mutool nicht vorhanden
- `C:/Users/Student/pii-spike-2026-11-06/SPIKE-REPORT.md`, Abschnitte 1.2 (Testdaten, Gold-Labels, Fallen), 1.4 (Metrikdefinitionen), 5.1 bis 5.4 (Schwärzungsvarianten, 0/88, Positivkontrollen 84/88, Glyphenbefund, Lizenzen), 6 (Pseudonymisierung, Initialen), 7 (gemessen gegen geschätzt)
- Repo-Quelltext: `ci/make_index_fixtures.py` (Fallklassen, Markerschema, Gegenprobenregel), `ci/make_fixtures.py`, `ci/fetch_corpus.py` (Allowlist, sha256, Lizenzlage der zehn Dokumente), `ci/convert_corpus.py` (fremdes Werkzeug statt eigener Code, Cache-Gate), `ci/soffice_gate.py` (Gate-Muster), `backend/tests/canaries.py` und `test_canary_hygiene.py` (Hygiene, AST-Wächter, Positivkontrolle), `ci/canary.sh`, `.gitattributes`, `.gitignore`, `backend/pyproject.toml`
- `.planning/ROADMAP.md`, Abschnitt "### Phase 4" (Erfolgskriterien, Owner-Entscheide 07.11.) sowie Phasen 3, 5, 6, 7; `.planning/REQUIREMENTS.md` (LEAK-01 bis LEAK-04, REL-01 bis REL-05, DET-, SCAN-); `.planning/PROJECT.md`; `CLAUDE.md` mit STACK-Auszug
- Paragraf 5 UrhG, gesetze-im-internet.de/urhg/__5.html, abgerufen 17.12.2026: Abs. 1 (Gesetze, Verordnungen, amtliche Erlasse und Bekanntmachungen sowie Entscheidungen) ohne Verweisung; Abs. 2 (sonstige amtliche Werke) mit entsprechender Anwendung von Paragraf 62 Abs. 1 bis 3 und Paragraf 63 Abs. 1 und 2
- Debian madison (qa.debian.org), abgerufen 17.12.2026: `qpdf | 12.2.0-1 | trixie | amd64, arm64`
- developers.openai.com/api/docs/pricing, abgerufen 17.12.2026: `gpt-6.1-sol` 2 $ / 10 $ je 1 Mio. Token, Langkontext ab 272k 4 $ / 15 $; `gpt-6.1-terra` 1 $ / 5 $; keine datierten Snapshot-IDs gelistet
- aistudio.google.com/docs/models, abgerufen 17.12.2026: eine Gemini-3.1-Pro-Kennung, `gemini-3.1-pro-preview`, kein stabiler Name, kein datierter Snapshot

### Secondary (MEDIUM confidence)
- Vertex-AI-Dokumentation "Content generation parameters": `seed` ist "best effort", Determinismus nicht garantiert; ohne `seed` wählt der Dienst zufällig
- ai.google.dev "Structured outputs" und Google-Blog zu erweiterter JSON-Schema-Unterstützung: Antwortform per Schema festlegbar
- Preisangaben für `gemini-3.1-pro-preview` (2 $ / 12 $ bis 200k Kontext) nur über Aggregatoren; die offizielle Preistabelle wurde nicht gelesen
- qpdf-Handbuch (readthedocs), Abschnitt Objektströme: `preserve`, `disable`, `generate`; `disable` schreibt zusätzlich eine Querverweistabelle statt eines -stroms
- "The Perception of Names in Experimental Studies on Ethnic Origin: A Cross-National Validation in Europe", Scientific Data 12:1883 (2025), DOI 10.1038/s41597-025-06153-8: 1.078 Namen, neun Länder, 8.240 Befragte, 82.400 Bewertungen; Datenlizenz nicht belegt
- JSignPdf: GitHub `intoolswetrust/jsignpdf` und Flathub-Eintrag 3.2.0, MPL-2.0 / LGPL-2.1, CLI mit `-ksf/-ksp/-ha`; Anhängemodus als Standard nur in einem alten Änderungsprotokoll belegt

### Tertiary (LOW confidence, vor Nutzung prüfen)
- NeuRIS/rechtsinformationen.bund.de: löst gesetze-im-internet.de und rechtsprechung-im-internet.de ab, Testbetrieb seit 2025, offene Schnittstelle angekündigt; **Nutzungsbedingungen und Lizenz nicht gefunden**
- Nutzungsbedingungen von rechtsprechung-im-internet.de: die gesuchte Seite antwortete mit 404; die Veröffentlichungspraxis (anonymisiert, ungekürzt, Bundesgerichte ab 2010) stammt aus dem Europäischen Justizportal
- FragDenStaat-Lizenzseite: 404; Lizenzlage der dort veröffentlichten Behördendokumente ist einzelfallabhängig und bleibt bis zur Klärung Stufe C

## Metadata

**Confidence breakdown:**
- Werkzeuge und Umgebung: HIGH, auf diesem Rechner und in Debian madison gemessen
- Rechtsgrundlage Paragraf 5 UrhG: HIGH am Gesetzestext; Lizenzlage einzelner Portale: LOW bis MEDIUM, offen in den Open Questions
- Zuordnung Leckklasse zu Werkzeug: MEDIUM, Spezifikationswissen; der Klassennachweis macht jeden Irrtum sofort sichtbar
- Kennzahlen und Schichtung: HIGH, Definitionen aus dem Spike übernommen
- Fremdmodelle: HIGH für die OpenAI-Kennung und -Preise, MEDIUM für die Gemini-Kennung (Preview), LOW für den Gemini-Preis
- Namensherkunft: MEDIUM, Quelle begutachtet, Datenlizenz offen
- Scan/MRC: LOW, kein Gerät

**Research date:** 2026-12-17
**Valid until:** 2027-01-16 für Werkzeuge und Rechtslage; **2026-12-31** für die Modellkennungen und Preise (Preview-Modell, Preisänderungen)
