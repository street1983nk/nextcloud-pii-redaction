---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 05
subsystem: testing
tags: [corpus, licence, urhg, cc-by-nd, ogl, etalab, sha256, allowlist, personal-data]

requires:
  - phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
    provides: "ci/fetch_corpus.py als Muster fuer Allowlist, Groessengrenze, sha256, tmp plus os.replace und exit 2"
provides:
  - "ci/corpus/sources.json: 29 oeffentliche Dokumente mit belegter Lizenz, Rechtsgrund und Personenbezug je Datei"
  - "ci/corpus/fetch_public.py: reproduzierbarer Laufzeit-Abruf, der ohne vollstaendigen Manifesteintrag nichts holt"
  - "Laufmanifest mit licence, legal_basis, personal_data und derivative_may_be_published je Datei als Tor-Grundlage"
  - "Antwort auf die offene Frage 7 der Recherche (NeuRIS): abgelehnt, keine Nutzungsbedingungen auffindbar"
affects: [04-09, 04-12, 04-16, 04-17, 04-21]

tech-stack:
  added: []
  patterns:
    - "Lizenz vor Abruf: das Manifest entscheidet, nicht die Verfuegbarkeit"
    - "Maschinenlesbarer Lizenznachweis bevorzugt (CKAN license_id, data.gouv.fr license) vor Fliesstext"
    - "Zielordner neben dem Repository, ein Ziel im Repository wird verweigert"

key-files:
  created:
    - ci/corpus/sources.json
    - ci/corpus/fetch_public.py
    - backend/tests/test_ci_corpus_sources.py
  modified: []

key-decisions:
  - "NeuRIS (rechtsinformationen.bund.de) fliegt aus der Tabelle: das Portal hat am 18.12.2026 keine Nutzungsbedingungs- und keine Lizenzseite"
  - "Bundestag und BuFI bleiben draussen, weil ci/fetch_corpus.py ihre Lizenz selbst als ungeklaert fuehrt"
  - "EUR-Lex bleibt draussen: Lizenz waere in Ordnung, der PDF-Abruf antwortete aber wiederholt HTTP 202 mit 0 Byte"
  - "derivative_may_be_published folgt streng der Regel des Plans (nur DL-DE/Zero-2.0, CC0, CC BY); wo das Gesetz oder die Lizenz mehr erlauben wuerde, steht der Wortlaut in derivative_basis und die Frage geht an den Owner"
  - "personal_data contains auch dann, wenn es ein Scan ohne Textebene ist und Personenbezug nicht ausgeschlossen werden kann"

patterns-established:
  - "Jeder Personenbezug wird am Volltext belegt (personal_data_evidence mit Datum), nicht aus der Herkunft geraten"
  - "Die Allowlist lebt im Skript, nicht in der Datentabelle: eine manipulierte sources.json kann keinen Host hinzufuegen"

requirements-completed: [REL-01]

duration: 150min
completed: 2026-12-18
---

# Phase 4 Plan 05: Quellen des Testsatzes Summary

**29 oeffentliche Verwaltungs- und Gerichtsdokumente aus vier Quellen stehen mit belegter Lizenz, Rechtsgrund und Personenbezug fest, und das Abrufskript holt nichts, bevor diese dreizehn Felder vollstaendig sind.**

## Performance

- **Duration:** rund 150 min
- **Tasks:** 2 von 2
- **Files modified:** 3 (alle neu)
- **Commits:** fbd973d (Tabelle), 344d752 (roter Test), 3f589f0 (Skript, gruen)

## Accomplishments

### Task 1: Quellentabelle mit belegter Lizenz je Dokument

`ci/corpus/sources.json` haelt 29 Dokumente. Verteilung, mit jq nachgezaehlt:

| Dokumenttyp | Anzahl | Sprachen |
|---|---|---|
| urteil | 6 | de |
| bescheid | 4 | de 2, en 2 |
| ifg_antwort | 4 | de 2, en 2 |
| protokoll | 6 | de 2, en 2, fr 2 |
| vermerk | 4 | de |
| ratsvorlage | 4 | fr |
| buergerbrief | 1 | de |

Sprachen: 17 de, 6 en, 6 fr. Personenbezug: 15 `none`, 6 `officials_only`, 8 `contains`. Bearbeitung verbreitbar: 2 von 29 (beide CC BY 4.0).

Groesse und sha256 jeder Datei wurden am 18.12.2026 selbst gestreamt und gehasht, nicht aus einem Portalfeld uebernommen; alle 29 URLs antworteten HTTP 200 ohne eine einzige Weiterleitung.

### Task 2: Abrufskript und Tor

`ci/corpus/fetch_public.py` nach dem Muster von `ci/fetch_corpus.py`, Standardbibliothek. Neu gegenueber dem Muster:

- `load()` prueft vor dem ersten Netzaufruf: dreizehn Pflichtfelder vorhanden, jeder Wert innerhalb der Regeln (doctype, language, personal_data, sha256-Form, bytes > 0, Datum, https-Host), `host` gleich dem Host der URL, `licence` in der Lizenztabelle definiert, `derivative_may_be_published` gleich dem Wert der Lizenz, `id` eindeutig.
- `outside_repository()` verweigert jedes Ziel im Repository. Voreinstellung ist `../pii-corpus-public`, also ein Ordner **neben** dem Repository.
- Das Laufmanifest traegt je Datei licence, legal_basis, personal_data und derivative_may_be_published, damit die Tore in 04-09, 04-16 und 04-17 lesen statt raten.

Die Allowlist steht im Skript, nicht in `sources.json`: eine manipulierte Tabelle kann keinen Host hinzufuegen, sie wird gegen die Allowlist geprueft.

## Lizenznachweis je Quelle (Wortlaut, abgerufen 18.12.2026)

### 1. www.rechtsprechung-im-internet.de (6 Urteile, Format zip mit einer XML)

Rechtsgrund: Paragraf 5 Absatz 1 UrhG (Entscheidungen). Die Verweisung auf Paragraf 62 UrhG steht nur in Absatz 2, nicht in Absatz 1.

Das Portal hat keine Nutzungsbedingungen, die den Abruf einschraenken; die Seite "Hinweise" (`.../bsjrsprod.psml?cmsuri=%2Ftechnik%2Fde%2Fhilfe_1%2Fbsjrshinweise.jsp`) laedt automatisierte Nutzung ausdruecklich ein:

> "XML Das XML-Format (Extensible Markup Language) ist ein einfaches, text-basiertes Format zur strukturierten Darstellung von Informationen. Dieses Format ist insbesondere fuer die Nutzer geeignet, die die hier zur Verfuegung gestellten Entscheidungen ueber automatisierte Verfahren weiterverarbeiten moechten."

> "Ein tagesaktuelles Inhaltsverzeichnis der unter Rechtsprechung im Internet veroeffentlichten Entscheidungen wird unter www.rechtsprechung-im-internet.de/rii-toc.xml zum Abruf, ebenfalls im XML-Format, bereitgestellt."

Das Impressum nennt als Herausgeber die Bundesrepublik Deutschland (BMJV), Redaktion Bundesamt fuer Justiz, technische Bereitstellung juris GmbH, und enthaelt keinen Nutzungsvorbehalt:

> "Hinweis: Das Bundesministerium der Justiz und fuer Verbraucherschutz und das Bundesamt fuer Justiz nehmen keine Beratung zur Interpretation oder Verwendung der in diesem Dienst verfuegbaren Informationen vor."

Abgerufen wurden sechs **einzelne** Entscheidungen (BVerwG, BGH, BAG, BVerfG, BSG, BFH), kein Massendownload. Das Inhaltsverzeichnis wurde einmal gelesen, um die sechs Links zu finden.

### 2. transparenz.schleswig-holstein.de (11 Dokumente)

Lizenz je Datensatz maschinenlesbar aus der CKAN-Schnittstelle (`/api/3/action/package_show?id=<uuid>`), Feld `license_id` und `license_title`. Gemessen am 18.12.2026:

- `86b47021-...`, `f4b91eb8-...`, `cdd4dc90-...`, `b6c56604-...`, `9755f6f0-...`:
  `http://dcat-ap.de/def/licenses/cc-by-nd/4.0`, Titel **"Creative Commons Namensnennung - - Keine Bearbeitung 4.0 International (CC BY-ND 4.0)"**
- `9824b4c3-...` und `c2a74950-...`:
  `http://dcat-ap.de/def/licenses/cc-by/4.0`, Titel **"Creative Commons Namensnennung - 4.0 International (CC BY 4.0)"**

Die Lizenzverteilung des ganzen Portals wurde zur Einordnung mitgemessen (Facette `license_id`): 2520 cc-by-nd/4.0, 252 officialWork, 22 ccpdm/1.0, 17 cc-by/4.0, 2 cc-by-sa/4.0, 0 dl-zero-de/2.0. Die 17 CC-BY-Datensaetze sind die einzige Stelle im ganzen Satz, an der eine Bearbeitung verbreitet werden duerfte; zwei davon passen auf einen der sieben Dokumenttypen und sind deshalb drin.

ND heisst: eine bearbeitete Fassung darf **nicht** verbreitet werden. Fuer die Bescheide, Vermerke und Protokolle kaeme ausserdem Paragraf 5 Absatz 2 UrhG mit dem Aenderungsverbot des Paragrafen 62 UrhG in Betracht. Beides steht im Feld `legal_basis`.

### 3. assets.publishing.service.gov.uk (6 Dokumente, EN)

Lizenz steht auf der jeweiligen Veroeffentlichungsseite von www.gov.uk. Wortlaut, auf jeder der vier benutzten Seiten am 18.12.2026 geprueft:

> "All content is available under the Open Government Licence v3.0, except where otherwise stated"

dazu "© Crown copyright". Auf keiner der vier Seiten steht etwas anderes ("otherwise"); geprueft wurde jede Seite einzeln auf einen abweichenden Rechtehinweis. Die Lizenz verweist auf
`https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/`.

Benutzte Seiten:
`/government/publications/subject-access-requests`,
`/government/publications/response-to-an-foi-asking-for-emails-letters-and-minutes`,
`/government/publications/slc-board-meeting-minutes-2019`,
`/government/publications/teacher-misconduct-panel-outcome-mr-daniel-kedge`,
`/government/publications/local-government-reorganisation-minded-to-decision-letters-to-council-leaders-10-december-2026`.

### 4. static.data.gouv.fr (6 Dokumente, FR)

Lizenz je Datensatz maschinenlesbar aus `https://www.data.gouv.fr/api/1/datasets/<slug>/`, Feld `license`. Die Lizenzliste des Portals (`/api/1/datasets/licenses/`) loest die Kuerzel auf:

> `lov2` | "Licence Ouverte / Open Licence version 2.0" | https://www.etalab.gouv.fr/licence-ouverte-open-licence

> `fr-lo` | "Licence Ouverte / Open Licence" | https://www.etalab.gouv.fr/wp-content/uploads/2014/05/Licence_Ouverte.pdf

Fuenf Dateien stehen unter `lov2`, eine unter `fr-lo`. Datensaetze mit dem Wert `notspecified` wurden ausgesondert, obwohl sie inhaltlich gepasst haetten.

## Personenbezug: wie klassifiziert wurde

Nicht geraten, sondern am Volltext gemessen. Jede PDF wurde mit PyMuPDF ausgelesen, jede ZIP-XML entpackt und von Marken befreit; gezaehlt wurden E-Mail-Adressen, Anreden mit Namen, Telefonmuster und Schwaerzungsmarken. Das Ergebnis steht je Datei im Feld `personal_data_evidence`.

Regel, die dabei gilt:

- `none`: nichts Personenbezogenes lesbar (geschwaerzt, oder nur Institutionen und Funktionspostfaecher).
- `officials_only`: Name oder Durchwahl eines Amtstraegers in seiner Funktion.
- `contains`: eine weitere identifizierbare Person, **oder** ein Scan ohne Textebene, bei dem Personenbezug nicht ausgeschlossen werden kann.

Belegbeispiele:

- Die sechs Bundesgerichtsentscheidungen nennen die Beteiligten nur als "Klaeger", "Beklagte", "Schuldnerin"; im Volltext steht kein einziger Personenname, keine Anschrift, keine Kontaktangabe. `none`.
- `de-bescheid-01` hat Name und E-Mail des Sachbearbeiters geschwaerzt, die Durchwahl 0431-9884560 steht aber noch da. `officials_only`.
- `de-bescheid-02` hat auch die Durchwahl geschwaerzt (0431/988-XXX), uebrig bleiben nur Zentrale und Funktionspostfach. `none`.
- `de-vermerk-04` (Kurzgutachten, CC BY): trotz des Dateinamens "anonymisiert" ist nur die Auftraggeberseite anonym. Der Briefkopf nennt vier Partner der Kanzlei, dazu IBAN DE75 1007 0024 0758 0111 00, Steuernummer und Umsatzsteuer-ID. `contains`. Fuer den Testsatz ist genau das wertvoll (echte Struktur mit IBAN und Steuernummer), fuer den Fremdmodell-Lauf ist die Datei damit gesperrt.
- `en-bescheid-01` (Prohibition order) nennt den Lehrer und fuenf weitere natuerliche Personen und hat 28 Schwaerzungsmarken fuer Schueler. `contains`.
- `fr-protokoll-02`, `fr-ratsvorlage-01` bis `-04`: Scans. Zwei haben gar keine Textebene, drei nur den digitalen Stempel der Legalitaetskontrolle (188 bis 380 Zeichen), der Rumpf ist ein Bild. Personenbezug nicht ausschliessbar, deshalb `contains`.

Folge fuer Plan 04-17: acht der 29 Quellen duerfen nie an die beiden Fremdmodelle. Das Tor liest `personal_data` aus dem Laufmanifest.

## Abgelehnte Quellen (im Manifest als rejected_sources, nicht nur hier)

| Quelle | Grund |
|---|---|
| testphase.rechtsinformationen.bund.de (NeuRIS) | **Offene Frage 7 der Recherche ist damit beantwortet: nein.** Das Portal hat keine Nutzungsbedingungen und keine Lizenzseite. Die Fusszeile fuehrt nur ueber, impressum, datenschutzerklaerung, barrierefreiheit, open-source, kontakt, feedback, nutzungstests und suche; `/nutzungsbedingungen` antwortet 404. Ohne belastbaren Nachweis kommt die Quelle nicht in die Tabelle. |
| dserver.bundestag.de | `ci/fetch_corpus.py` fuehrt drei Bundestagsdrucksachen selbst mit dem Vermerk, dass die Lizenz ungeklaert ist. Ungeklaert heisst hier: raus. |
| bundesbericht-forschung-innovation.de | Gleicher Grund. |
| eur-lex.europa.eu | Die Lizenz waere in Ordnung (Beschluss 2011/833/EU, Wortlaut unten), der PDF-Abruf antwortete am 18.12.2026 aber wiederholt HTTP 202 mit 0 Byte. Eine Quelle, die sich nicht verlaesslich erneut holen laesst, ist nicht reproduzierbar. |
| open.canada.ca | Die CKAN-Schnittstelle antwortete "Request Rejected" (Schutzschicht). Weder Lizenz noch Datei lesbar. |
| www.data.gouv.fr mit license `notspecified` | Mehrere inhaltlich passende franzoesische Sitzungsberichte tragen `notspecified`. Nicht aufgenommen. |

EUR-Lex-Wortlaut, zur Dokumentation (`https://eur-lex.europa.eu/content/legal-notice/legal-notice.html`, 18.12.2026):

> "© European Union, 1998-2026. The Commission's document reuse policy is based on Decision 2011/833/EU. Unless otherwise specified, you can re-use the legal documents published in EUR-Lex for commercial or non-commercial purposes."

> "The copyright for the editorial content of this website, the summaries of EU legislation and the consolidated texts, which is owned by the EU, is licensed under the Creative Commons Attribution 4.0 International licence."

Wichtig daran: CC BY 4.0 gilt dort nur fuer redaktionelle Inhalte, Zusammenfassungen und konsolidierte Fassungen, **nicht** fuer die Rechtsakte und Urteile selbst.

## Deviations from Plan

### 1. [Rule 3 - Blocking] Die automatisierte Pruefung des Plans benutzt `python -c`

- **Gefunden bei:** Task 1, `<verify><automated>`
- **Problem:** Der Plan schreibt `uv run python -c "import json,..."`. Projektregel (Owner 14.11.2026): Agenten benutzen nie `python -` oder `python -c`.
- **Loesung:** Dieselben Zusicherungen stehen als echte Tests in `backend/tests/test_ci_corpus_sources.py` (mindestens 25 Dokumente, alle Pflichtfelder, alle sieben Dokumenttypen, alle drei Sprachen) und wurden zusaetzlich mit `jq` nachgezaehlt. Kein Einzeiler-Interpreteraufruf.

### 2. [Entscheid, Owner-Frage] derivative_may_be_published ist strenger als Gesetz und Lizenz

- **Gefunden bei:** Task 1
- **Sachverhalt:** Nach der Regel des Plans ist das Feld nur bei DL-DE/Zero-2.0, CC0 und CC BY wahr. Bei drei Quellenfamilien erlaubt das Recht aber mehr: Paragraf 5 Absatz 1 UrhG (Gerichtsentscheidungen) kennt die Verweisung auf Paragraf 62 UrhG gerade **nicht**, die Open Government Licence v3.0 erlaubt ausdruecklich "adapt the Information", und die Licence Ouverte 2.0 erlaubt "Modifier" samt Weitergabe der geaenderten Fassung.
- **Entscheidung:** Der Wahrheitswert folgt der Regel des Plans (also `false`), weil ein zu strenger Wert nichts kostet: Testkorpora gehen ohnehin nie ins Repository. Der Lizenzwortlaut steht je Lizenz im Feld `derivative_basis`, damit eine spaetere Owner-Entscheidung die Regel weiten kann, ohne dass noch einmal jede Quelle gelesen werden muss.
- **Owner-Frage:** Soll das Feld bei Paragraf 5 Absatz 1 UrhG, OGL v3.0 und Licence Ouverte 2.0 auf `true` gesetzt werden? Dann waeren 21 statt 2 der 29 Quellen als bearbeitbar gefuehrt.

### 3. [Abweichung vom Umfang] Keine DOCX- oder ODT-Quelle in der Tabelle

- **Gefunden bei:** Task 1
- **Sachverhalt:** Das SH-Portal fuehrt genau sieben DOCX-Dateien (mit `res_format:DOCX` nachgezaehlt), alle sieben sind Antragsvordrucke oder Richtlinien. Keine davon passt auf einen der sieben im Plan festgelegten Dokumenttypen. Ein Dokumenttyp ausserhalb der Liste haette die Festlegung des Plans aufgeweicht.
- **Folge:** Die Tabelle besteht aus 23 PDF und 6 ZIP (XML). Die Formatvielfalt des Testsatzes entsteht in Plan 04-09, der aus einer Struktur PDF, DOCX und ODT baut; Word-Eigenheiten deckt ausserdem der Leck-Zoo Stufe B ab. Die sieben DOCX bleiben in `ci/fetch_corpus.py` erreichbar, falls 04-09 echte DOCX-Struktur braucht.

### 4. [Abweichung] Die Tabelle hat 29 statt der geforderten mindestens 25 Dokumente

Kein Mangel, nur ein Hinweis: vier zusaetzliche Eintraege kamen dazu, damit alle sieben Dokumenttypen und beide Werte von `derivative_may_be_published` wirklich besetzt sind.

## Nachweise (Tore und Livelauf)

| Tor | Ergebnis |
|---|---|
| `uv run pytest` (Vollsuite) | **3367 passed, 217 skipped**, Exit 0 (vorher 3224/217; 73 davon sind die neuen Tests dieses Plans) |
| `uv run pytest -q tests/test_ci_corpus_sources.py` | 73 passed |
| `uv run pytest -q tests/test_shared_scripts_lint.py` | 4 passed (die beiden von 04-04 gemeldeten Tests sind gruen) |
| `uv run ruff check --no-cache ../ci .` | All checks passed |
| `uv run ruff format --check --no-cache ../ci .` | 218 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | keine Ausgabe |

Livelauf am 18.12.2026 (echtes Netz, Ziel ausserhalb des Repositorys):

- Erster Lauf: Exit 0, 29 Dateien plus `manifest.json`. Gegenprobe mit `sha256sum -c` gegen das geschriebene Manifest: **29 von 29 OK**.
- Zweiter Lauf: Exit 0 in 0,45 s, also reiner Zwischenspeichertreffer, kein Abruf.
- Manipulationsprobe: ein Byte in `de-urteil-04-bverfg.zip` ueberschrieben (gleiche Groesse). Der naechste Lauf holte die Datei neu und stellte den richtigen Hash wieder her.
- Ziel im Repository (`../ci/corpus/out`): Exit 2 mit "a target inside the repository is refused, test corpora never go into the repository"; das Verzeichnis wurde nicht angelegt.

## Beleg: nichts davon liegt im Repository

- Die 29 Dateien liegen ausschliesslich im Arbeitsordner ausserhalb des Repositorys (Livelauf oben). `ci/corpus/` enthaelt nach diesem Plan nur `sources.json` und `fetch_public.py` (dazu `names.py` und `name_origins.csv` aus Plan 04-04).
- Voreinstellung des Skripts ist `<repo>/../pii-corpus-public`, also eine Ebene **ueber** dem Repository.
- `outside_repository()` verweigert jedes Ziel im Baum, live belegt.
- Ein Test haelt beides fest: `DEFAULT_OUTDIR` liegt nicht unter `REPO_ROOT`, und in `ci/corpus/` liegt keine `*.pdf` und keine `*.zip`.

## Known Stubs

Keine.

## Threat Flags

Keine neue Angriffsflaeche ausserhalb des Bedrohungsregisters des Plans. T-04-11 (untergeschobene Quelldatei) ist durch feste Groesse, festen sha256, `tmp` plus `os.replace` und erneutes Hashen des Zwischenspeichers abgedeckt und live gegengeprobt; T-04-12 durch `derivative_may_be_published` plus die Verweigerung eines Ziels im Repository; T-04-13 durch `personal_data` im Laufmanifest.

## Offene Punkte fuer den Owner

1. **derivative_may_be_published** (Abweichung 2): soll die Regel auf Paragraf 5 Absatz 1 UrhG, OGL v3.0 und Licence Ouverte 2.0 geweitet werden?
2. **NeuRIS** bleibt draussen. Falls das Portal spaeter Nutzungsbedingungen veroeffentlicht, ist es die bessere Dauerquelle fuer Bundesrecht als rechtsprechung-im-internet.de, das es ablosen soll.
3. **Franzoesische Quellen sind ueberwiegend Scans.** Fuer den franzoesischen Teil des Testsatzes (Plan 04-12) heisst das: entweder ueber OCR gehen oder die Struktur aus den beiden Dokumenten mit Textebene nehmen.

## Self-Check: PASSED

- `ci/corpus/sources.json` vorhanden, gueltiges JSON, 29 Dokumente, reines ASCII
- `ci/corpus/fetch_public.py` vorhanden, exportiert `main`, verweist auf `sources.json`
- `backend/tests/test_ci_corpus_sources.py` vorhanden, 73 Tests gruen
- Commits vorhanden: fbd973d, 344d752, 3f589f0
