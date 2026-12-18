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
  - "OWNER-ENTSCHEID 18.12.2026: derivative_may_be_published sagt, was die Lizenz wirklich erlaubt, je Lizenz am Wortlaut entschieden; die ursprueeng strengere Planregel (nur DL-DE/Zero-2.0, CC0, CC BY) ist damit abgeloest. 20 von 29 wahr statt 2 von 29"
  - "personal_data contains auch dann, wenn es ein Scan ohne Textebene ist und Personenbezug nicht ausgeschlossen werden kann"

patterns-established:
  - "Jeder Personenbezug wird am Volltext belegt (personal_data_evidence mit Datum), nicht aus der Herkunft geraten"
  - "Die Allowlist lebt im Skript, nicht in der Datentabelle: eine manipulierte sources.json kann keinen Host hinzufuegen"
  - "Eine Rechtsaussage im Manifest wird je Lizenz am Wortlaut entschieden und mit der Fundstelle belegt, nicht pauschal nach Quellenfamilie"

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
- **Commits:** fbd973d (Tabelle), 344d752 (roter Test), 3f589f0 (Skript, gruen), 381fa63 (SUMMARY), f7f92d8 (Korrektur der Bearbeitungs-Flagge nach Owner-Entscheid), 2ae13f1 (SUMMARY dazu)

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

Sprachen: 17 de, 6 en, 6 fr. Personenbezug: 15 `none`, 6 `officials_only`, 8 `contains`. Bearbeitung verbreitbar nach dem Owner-Entscheid vom 18.12.2026: **20 von 29** wahr, 9 falsch (alle neun wegen der ND-Klausel).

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

Die Lizenzverteilung des ganzen Portals wurde zur Einordnung mitgemessen (Facette `license_id`): 2520 cc-by-nd/4.0, 252 officialWork, 22 ccpdm/1.0, 17 cc-by/4.0, 2 cc-by-sa/4.0, 0 dl-zero-de/2.0. Das Portal ist also ganz ueberwiegend ND; von den 17 CC-BY-Datensaetzen passen zwei auf einen der sieben Dokumenttypen und sind deshalb drin.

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

### 2. [Owner-Entscheid 18.12.2026] derivative_may_be_published folgt dem Lizenzwortlaut, nicht mehr der Planregel

- **Gefunden bei:** Task 1. Die Planregel sagte: wahr nur bei DL-DE/Zero-2.0, CC0 und CC BY. Danach waeren nur 2 von 29 Quellen als bearbeitbar gefuehrt worden, obwohl bei drei Lizenzfamilien die Lizenz die Bearbeitung ausdruecklich erlaubt. Die Frage ging deshalb an den Owner, statt sie stillschweigend so stehen zu lassen.
- **Entscheid, im Wortlaut der gewaehlten Fassung:** "Das Feld sagt dann, was die Lizenz wirklich erlaubt, je Quelle mit dem Wortlaut daneben. Ein falsches Nein wuerde spaeter als 'das duerfen wir nicht' gelesen, obwohl es erlaubt ist. Kostet eine Korrekturrunde an Tabelle und Test."
- **Warum die Planregel zu streng war:** Ein falsches Nein ist keine vorsichtige Seite, sondern eine falsche Rechtsaussage. Es haette in 04-09 und 04-16 als Verbot gewirkt, sich von Plan zu Plan fortgeschrieben, und spaeter haette niemand mehr unterschieden, ob ein Nein aus der Lizenz oder aus einer Faustregel stammt. Dass ein zu strenger Wert "nichts kostet", stimmt nur, solange niemand danach handelt; genau das ist aber der Zweck des Feldes.
- **Umsetzung, je Lizenz einzeln am Wortlaut entschieden:**

| Lizenz | Dateien | Flagge | Fundstelle, am 18.12.2026 gelesen |
|---|---|---|---|
| `official-work-de` (Paragraf 5 Abs. 1 UrhG) | 6 | **wahr** | Absatz 1: "Gesetze, Verordnungen, amtliche Erlasse und Bekanntmachungen sowie Entscheidungen und amtlich verfasste Leitsaetze zu Entscheidungen geniessen keinen urheberrechtlichen Schutz." Entscheidend ist der Gegensatz zu Absatz 2, der fuer andere amtliche Werke anfuegt: "mit der Einschraenkung, dass die Bestimmungen ueber Aenderungsverbot und Quellenangabe in Paragraf 62 Abs. 1 bis 3 und Paragraf 63 Abs. 1 und 2 entsprechend anzuwenden sind". Absatz 1 hat diesen Satz nicht. (gesetze-im-internet.de/urhg/__5.html) |
| `CC-BY-4.0` | 2 | **wahr** | Lizenztext 2(a)(1)(B): Recht, "produce, reproduce, and Share Adapted Material". Kurzfassung: "Adapt - remix, transform, and build upon the material for any purpose, even commercially." |
| `OGL-UK-3.0` | 6 | **wahr** | Unter "You are free to": "adapt the Information" und "exploit the Information commercially and non-commercially for example, by combining it with other Information, or by including it in your own product or application." |
| `etalab-2.0` | 5 | **wahr** | "de l'adapter, la modifier, l'extraire et la transformer, notamment pour creer des Informations derivees" sowie "de la diffuser, la redistribuer, la publier et la transmettre". |
| `etalab-1.0` | 1 | **wahr** | Aus dem Lizenz-PDF selbst: "Adapter, modifier, extraire et transformer a partir de l'Information, notamment pour creer des Informations derivees". |
| `CC-BY-ND-4.0` | 9 | **falsch** | Lizenztext 2(a)(1)(B): Recht, "produce and reproduce, but **not Share**, Adapted Material". Kurzfassung: "If you remix, transform, or build upon the material, you may not distribute the modified material." Das ist ein echtes Nein. |

- **Wo ein Zweifel blieb, steht er in der Tabelle** (neues Feld `derivative_note` je Dokument, nur dort, wo es einen Zusatzpunkt gibt):
  - `de-ifg-02`: das Schreiben ist auch ein amtliches Werk nach Paragraf 5 Absatz 2 UrhG, das Aenderungsverbot des Paragrafen 62 koennte also neben der Lizenz stehen. Das Ministerium, das es verfasst hat, hat selbst CC BY 4.0 dafuer erteilt, und genau diese Einwilligung verlangt Paragraf 62. Deshalb wahr, und der Grund steht daneben; die Lizenzangabe des Dokuments nennt den Punkt ausdruecklich.
  - `de-vermerk-04`: verfasst von einer Kanzlei, nicht von einer Behoerde, also greift Paragraf 5 UrhG gar nicht und die CC BY 4.0 des Portals ist die einzige Grundlage. Was CC BY nicht decken kann, ist Fremdmaterial im Dokument (Logo und Briefkopf der Kanzlei); eine Bearbeitung, die beides behaelt, braucht eine eigene Klaerung. Fuer den Testsatz faellt das nicht ins Gewicht, weil nur die Struktur uebernommen und der Briefkopf durch einen erfundenen ersetzt wird.
- **Tests dazu** (die alte Planregel stand als Test fest und haette sonst die falsche Aussage festgeschrieben):
  - Positivkontrolle `test_positive_control_the_flag_of_every_licence_matches_the_wording_of_that_licence`: die Erwartung je Lizenz steht im Test ausgeschrieben, aus dem gelesenen Wortlaut, nicht aus der Tabelle; eine neue Lizenz ohne eigene Lesung macht den Test rot.
  - `test_every_licence_quotes_the_place_its_flag_rests_on`: je Lizenz muss `derivative_basis` die Fundstelle woertlich und mit Lesedatum nennen (sieben Faelle).
  - `test_an_nd_clause_is_never_publishable_as_a_derivative`: jede ND-Quelle bleibt falsch, und die Tabelle muss solche Quellen ueberhaupt enthalten.
  - `test_a_flag_that_is_true_in_spite_of_section_5_subsection_2_carries_the_reason_in_the_table`: wer trotz Paragraf 5 Absatz 2 wahr sagt, muss den Grund hinschreiben.
  - **Gegenkontrolle** `test_counter_check_a_source_with_cc_by_nd_turned_to_true_ends_red`: nimmt die echte Tabelle, dreht eine echte CC-BY-ND-Quelle auf wahr und belegt, dass der Lauf das vor dem ersten Netzaufruf mit exit 2 verweigert und dabei Feld und id nennt.
- **Der alte Test ist weg**, nicht nur umbenannt: `test_a_work_under_section_5_subsection_2_or_an_nd_clause_is_never_publishable_as_a_derivative` haette beim Urteil-Eintrag auf die Zeichenkette "subsection 2" im Satz "Section 62 UrhG is only ordered for subsection 2, not for subsection 1" angeschlagen, also genau beim Gegenteil seiner Aussage. Der Nachfolger prueft auf "section 5 subsection 2 UrhG" und damit auf die Behauptung statt auf ein Teilwort.

### 3. [Abweichung vom Umfang] Keine DOCX- oder ODT-Quelle in der Tabelle

- **Gefunden bei:** Task 1
- **Sachverhalt:** Das SH-Portal fuehrt genau sieben DOCX-Dateien (mit `res_format:DOCX` nachgezaehlt), alle sieben sind Antragsvordrucke oder Richtlinien. Keine davon passt auf einen der sieben im Plan festgelegten Dokumenttypen. Ein Dokumenttyp ausserhalb der Liste haette die Festlegung des Plans aufgeweicht.
- **Folge:** Die Tabelle besteht aus 23 PDF und 6 ZIP (XML). Die Formatvielfalt des Testsatzes entsteht in Plan 04-09, der aus einer Struktur PDF, DOCX und ODT baut; Word-Eigenheiten deckt ausserdem der Leck-Zoo Stufe B ab. Die sieben DOCX bleiben in `ci/fetch_corpus.py` erreichbar, falls 04-09 echte DOCX-Struktur braucht.

### 4. [Abweichung] Die Tabelle hat 29 statt der geforderten mindestens 25 Dokumente

Kein Mangel, nur ein Hinweis: vier zusaetzliche Eintraege kamen dazu, damit alle sieben Dokumenttypen und beide Werte von `derivative_may_be_published` wirklich besetzt sind.

## Nachweise (Tore und Livelauf)

Stand nach der Korrekturrunde vom 18.12.2026 (Owner-Entscheid zur Bearbeitungs-Flagge):

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_ci_corpus_sources.py` | **83 passed** (73 vor der Korrektur, 10 neue zur Flagge) |
| `uv run pytest` (Vollsuite) | **3519 passed, 274 skipped, 7 failed**. Kein einziger Fehlschlag gehoert zu diesem Plan: vier in `test_eval_metrics.py`, einer in `test_eval_match.py`, einer in `test_zoo_class_proof.py` und einer in `test_collection_reads_no_files.py`, dessen Ursache `tests/zoo_markers.py` ist (liest `ci/zoo/classes.json` beim Import). Das sind die zeitgleich laufenden Plaene 04-03, 04-06 und 04-07; `ci/eval/match.py`, `ci/eval/metrics.py` und `ci/zoo/proof.py` waren beim Lauf noch nicht einmal eingecheckt. Nach Abzug der fremden Tests entspricht das der genannten Grundlinie 3373/217 plus die 10 neuen dieses Plans. Nichts davon wurde von mir angefasst (Regel: keine fremden Dateien) |
| `uv run pytest -q tests/test_ci_corpus_sources.py` (vor der Korrektur) | 73 passed, Vollsuite damals 3367 passed, 217 skipped, Exit 0 |
| `uv run pytest -q tests/test_shared_scripts_lint.py` | 4 passed (die beiden von 04-04 gemeldeten Tests sind gruen) |
| `uv run ruff check --no-cache ../ci/corpus tests/test_ci_corpus_sources.py` | All checks passed |
| `uv run ruff format --check --no-cache ../ci/corpus tests/test_ci_corpus_sources.py` | 3 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | keine Ausgabe |
| `uv run ruff check --no-cache . ../ci` (ganzer Baum) | ein Befund RUF007 in `ci/eval/match.py:200`, fremde Datei aus Plan 04-06/04-07, nicht angefasst. Vor der Korrekturrunde war derselbe Lauf gruen (218 files already formatted, All checks passed) |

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

1. **derivative_may_be_published ist entschieden und umgesetzt** (Abweichung 2), kein offener Punkt mehr. Fuer Plan 04-09 und 04-16 heisst das: neun der 29 Quellen (alle CC BY-ND) duerfen in bearbeiteter Fassung nicht verbreitet werden, die uebrigen 20 duerften es mit Quellenangabe. Ins Repository kommt trotzdem keine davon, das regelt die Projektregel und nicht dieses Feld.
2. **NeuRIS** bleibt draussen. Falls das Portal spaeter Nutzungsbedingungen veroeffentlicht, ist es die bessere Dauerquelle fuer Bundesrecht als rechtsprechung-im-internet.de, das es ablosen soll.
3. **Franzoesische Quellen sind ueberwiegend Scans.** Fuer den franzoesischen Teil des Testsatzes (Plan 04-12) heisst das: entweder ueber OCR gehen oder die Struktur aus den beiden Dokumenten mit Textebene nehmen.

## Self-Check: PASSED

- `ci/corpus/sources.json` vorhanden, gueltiges JSON, 29 Dokumente, reines ASCII
- `ci/corpus/fetch_public.py` vorhanden, exportiert `main`, verweist auf `sources.json`
- `backend/tests/test_ci_corpus_sources.py` vorhanden, 83 Tests gruen
- Commits vorhanden: fbd973d, 344d752, 3f589f0, 381fa63, f7f92d8, 2ae13f1
- Livelauf nach der Korrektur wiederholt: Exit 0, Laufmanifest 20 wahr / 9 falsch, `sha256sum -c` 29 von 29 OK
