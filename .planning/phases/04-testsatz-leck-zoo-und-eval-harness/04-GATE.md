# 04-GATE: Torbericht der Phase 4 (Plan 04-21, Task 1)

Stand: 25.12.2026, gemessen im Worktree auf `0a7c8e4` (gleich origin/main). Dieser Bericht trägt nur Kennungen, Zählungen, Prüfsummen und Laufnummern: keinen Markerwert, keinen Gold-Wert, keinen Wortlaut des Holdouts. Wo ein Erfolgskriterium nicht vollständig belegt ist, steht die Lücke mit Zahl und dem Register-Eintrag, in dem der Owner über sie entscheidet (`04-ACCEPTED-RISKS.md`).

Läufe, auf die sich dieser Bericht stützt:

| Kürzel | Lauf | Stand | Inhalt |
|---|---|---|---|
| S1 | Sandbox and network proof 51358712064 | 4ed74c4, 23.12.2026 | Containerbelege des Zoos auf amd64 (Job 158673193497) und arm64 (Job 158673193082), Messzeilen in `04-MEASUREMENTS.json` (Plan 04-18) |
| S2 | Sandbox and network proof 51741747554 | f977376, 25.12.2026 | dieselbe Containersuite auf dem letzten gepushten Stand, grün (Plan 04-28) |
| P | Python gates 51741747545 | f977376, 25.12.2026 | Vollsuite mit installierter Leseengine (deu, eng), Schritte "Install the OCR engine", "Tests" und "Baseline report of the eval harness" je success (am 25.12.2026 lesend über `gh run view` geprüft) |
| G | Release gate 51753899970 | f977376, 25.12.2026 | erster Gate-Lauf gegen den Holdout-Pin `f0e9f00b` (Plan 04-28) |
| L | lokal, 25.12.2026 | 0a7c8e4 | strenger Manifestlauf, Vollsuite, Gates und die Z07-Messung dieses Plans |

## 0. Vollständigkeit: der strenge Manifestlauf

Befehl (aus `backend/`): `uv run python ../ci/zoo/check_manifest.py ../ci/zoo --strict`

Ergebnis L: `ZOO-MANIFEST entries=29 findings=0 open=1 strict=ja`, Exit 1. Die einzige offene Zeile, wörtlich:

`open: docx_cropped_image (Z07, stage B, plan 04-11) has no entry`

- Offen ist genau eine Klasse: **Z07 `docx_cropped_image`** (beschnittenes Bild). Die Datei ist gebaut (Word 16.0.20625.20232, 18.12.2026), eingefroren und gepinnt (24920 Byte, sha256 `d6f4fff5f4779116a325d580b95d6ad4a763707045783b4d4b3a9cd3262e39df`, `HELD_BACK_PINS` in `backend/tests/test_zoo_stage_b.py`), hat aber keinen Eintrag in einem Manifest-Bruchstück. Owner-Entscheid: **AR-04-08**, am 25.12.2026 entschieden: nicht angenommen, sondern ein kleiner Folgeplan vor Phase 5 schreibt den Eintrag (FP-2).
- Was Z07 heute belegt, je Umgebung gemessen:
  - Runner P (Leseengine aus Ubuntu, ungepinnt): `test_every_held_back_file_still_has_the_reason_that_holds_it_back[docx_cropped_image.docx]` läuft dort im Zweig "Engine liest" und verlangt die volle Klassenzusicherung (jeder Slot gefunden, nichts fehlt, keine Verweigerung). Grün in P.
  - Lokal L, mit Tesseract 5.4.0 und `deu`/`eng` aus `C:\Users\Student\tessdata` im Suchpfad: derselbe Test grün; unabhängig davon ein eigener Aufruf von `proof.probe` außerhalb des Testmoduls: `found ['cropped_margin']`, `missing []`, 0 Verweigerungen. Gegenprobe ohne Engine im Suchpfad: `found []`, `missing ['cropped_margin']`, 1 Verweigerung.
  - Container mit gepinnter Engine (Tesseract 5.5.0 im Abbild): **nicht gemessen**. Genau daran hängt laut 04-11 und dem Kommentar zu `22f5357` in `python.yml` der Eintrag: die Zahlen eines Eintrags sollen auf der gepinnten Engine ruhen.
- Das Tor als Test: `backend/tests/test_zoo_manifest.py` trägt seit diesem Plan drei Fälle. `test_the_strict_run_of_the_real_zoo_names_only_what_the_owner_holds_open` lässt den strengen Lauf auf dem echten Zoo laufen und verlangt 0 Befunde und genau die offenen Schlüssel aus `OPEN_WITH_OWNER_DECISION` (heute nur `docx_cropped_image` mit AR-04-08). `test_every_entry_the_gate_holds_open_is_named_in_the_gate_report_with_its_register_entry` hält diese Tabelle gegen diesen Bericht. `test_a_gap_torn_open_again_turns_the_phase_gate_red` ist die Positivkontrolle: eine Kopie des echten Zoos antwortet wie das Original, und ein aus einem Bruchstück entfernter Eintrag wird beim Namen genannt und lässt das Tor rot werden.
- `ci/zoo/open_findings.json` ist seit dem 23.12.2026 leer: keine Klasse wird von einem stummen Kanal offen gehalten.

## 1. Erfolgskriterium 1: Leck-Zoo je Leckklasse aus fremden Werkzeugen

Wortlaut ROADMAP: "Der Leck-Zoo enthält je Leckklasse (...) Dateien mit Kanarienwerten, erzeugt mit Word, LibreOffice, Acrobat, qpdf oder Scannern, nicht mit dem eigenen Code."

Die geschlossene Klassentabelle `ci/zoo/classes.json` hat 30 Einträge: 27 Klassenschlüssel für 23 Leckklassen und 3 Gegenstücke. Stufe A wird in jedem Containerlauf aus LibreOffice oder qpdf neu gebaut und vom Erzeuger gegen jeden Kanal geprüft (`ci/zoo/build_ci.py`, `ci/zoo/build_mrc.py`); Stufe B ist einmal von Hand unter Windows gebaut und mit sha256 eingefroren. Unser Code steuert nur die fremden Werkzeuge und schreibt keinen Leckort selbst.

| Klasse | Schlüssel | Werkzeug (Fassung) | Stufe | Nachweiskanäle | Ergebnis | Lauf, Test |
|---|---|---|---|---|---|---|
| Z01 Strukturbaum | pdf_structtree | Word 16.0.20625.20232 | B | pdf_structure, pdf_raw_stream | eingefroren, jeder Kanal findet jeden Slot | P: test_zoo_stage_b, test_zoo_class_proof |
| Z02 ActualText | pdf_actualtext | LibreOffice 26.8.3.1 | A | pdf_text_two, pdf_raw_stream | gebaut und belegt, beide Architekturen | S1 (ZOO-BUILD 15/15), S2 |
| Z03 Seitenlabels | pdf_page_labels | qpdf 12.2.0 | A | pdf_structure, pdf_raw_stream | gebaut und belegt; von Word nach qpdf umgehängt (Owner 18.12.2026, Word schreibt kein /PageLabels) | S1, S2 |
| Z04 Ziele (Namensbaum) | pdf_named_dests | Acrobat 26.003.22210 | B | pdf_structure, pdf_raw_stream | eingefroren; von Word nach Acrobat (Entscheid 23.12.2026) | P: test_zoo_acrobat, test_zoo_class_proof |
| Z21 Ziele (Katalogverzeichnis) | pdf_catalog_dests | LibreOffice 26.8.3.1 | A | pdf_structure, pdf_raw_stream | gebaut und belegt (eigene Klasse seit quick 261223-kxs) | S1, S2 |
| Z05 Signatur | pdf_signature | Acrobat 26.003.22210 | B | pdf_revisions:second, pdf_raw_stream | eingefroren (D-04-02 statt JSignPdf) | P: test_zoo_acrobat |
| Z06 geteiltes Briefkopf-XObject | pdf_shared_header_xobject | LibreOffice 26.8.3.1 | A | pdf_raw_stream, pdf_text_two | gebaut und belegt (geteilt wird ein Bild-XObject) | S1, S2 |
| **Z07 beschnittene Bilder** | **docx_cropped_image** | Word 16.0.20625.20232 | B | embedded_image_ocr@300 | **gebaut, eingefroren, gepinnt, ohne Manifest-Eintrag**; Klassenbeleg im Runner und lokal grün, mit gepinnter Engine nicht gemessen (Abschnitt 0) | P und L: test_every_held_back_file_still_has_the_reason_that_holds_it_back; **AR-04-08** |
| Z08 seltene Glyphen | pdf_rare_glyphs | LibreOffice 26.8.3.1 | A | pdf_text_two | gebaut und belegt | S1, S2 |
| Z09 MRC (Ersatz) | pdf_mrc_substitute | LibreOffice 26.8.3.1 und Tesseract 5.5.0 | A | embedded_image_ocr@300, @600, pdf_raw_stream, pdf_text_two | Ersatzprüfung ohne Scanner (D-04-01): ZOO-MRC 2 Dateien, 8 Lesungen, ok auf beiden Architekturen; schwächster Nachweis der Phase | S1 (Job-Zeilen 3477 und 3489), S2; **AR-04-01** |
| Z10 Textfeld-Fallback | docx_textbox_fallback | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z11 SmartArt | docx_smartart | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z12 Diagramm-Cache | docx_chart_cache | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z13 Datenbindung | docx_data_binding | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z14 Glossar | docx_glossary | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z15 Kopf/Fuß-Varianten | docx_header_variants | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z16 ODT-Bedingungstext | odt_conditional_text | LibreOffice 26.8.3.1 | A | odf_content_raw | gebaut und belegt | S1, S2 |
| Z17 Eigenschaften (DOCX) | docx_properties | Word 16.0.20625.20232 | B | zip_member_raw | eingefroren und belegt | P |
| Z17 Eigenschaften und Vorschaubild (ODT) | odt_meta_thumbnail | LibreOffice 26.8.3.1 | A | odf_content_raw, embedded_image_ocr@300 | gebaut und belegt (meta_creator und thumbnail gefunden) | S1, S2 |
| Z18 Struktur, vier Varianten | pdf_struct_plain, _objstm, _linear, _encrypted | qpdf 12.2.0 | A | pdf_raw_stream, pdf_text_two | gebaut und belegt, je Variante | S1, S2 |
| Z19 Acrobat-Bereinigung | pdf_acrobat_sanitize | Acrobat 26.003.22210 | B | pdf_raw_stream, pdf_text_two | eingefroren; Gegenkontrolle `acrobat_sanitized.pdf` (bereinigt) ohne Fund | P: test_zoo_acrobat; **AR-04-02** |
| Z20 Acrobat inkrementell | pdf_acrobat_incremental | Acrobat 26.003.22210 | B | pdf_revisions:first, pdf_raw_stream | eingefroren (352259 Byte, benannte Ausnahme der Dateigrenze) | P: test_zoo_acrobat; **AR-04-02** |
| P1 Overlay | pdf_overlay | LibreOffice 26.8.3.1 | A | pdf_text_two, pdf_raw_stream | siehe Kriterium 2 | S1, S2 |
| P2 inkrementelles Speichern | pdf_incremental | Acrobat 26.003.22210 | B | pdf_revisions:first, pdf_raw_stream | siehe Kriterium 2 | P |

Gegenstücke ohne Klasse (Gegenrichtung jedes Kanals): `neutral_pdf`, `neutral_docx`, `neutral_odt` (LibreOffice, Stufe A, in S1 je `counter clean`), dazu die eingefrorenen Gegenkontrollen `stage_b_neutral.docx`, `stage_b_neutral.pdf` (Word) und `acrobat_sanitized.pdf` (Acrobat), gepinnt in `test_zoo_stage_b.py`.

Zählung: 29 von 30 Einträgen geliefert, 22 von 23 Leckklassen mit Manifest-Eintrag. Alle 16 Klassenwörter des Kriteriums sind genau einmal gedeckt (`test_every_criterion_word_stands_in_the_roadmap_and_is_covered_once`); offen bleibt davon "beschnittene Bilder" (Z07) als Manifest-Eintrag, und "MRC" ist nur ersatzweise geprüft.

**Urteil Kriterium 1:** belegt mit zwei benannten Lücken: Z07 ohne Eintrag (AR-04-08) und Z09 nur als Ersatzprüfung (AR-04-01). Werkzeuggrenzen der Acrobat-Runde: AR-04-02; Abweichungen von den Werkzeugannahmen der Recherche: AR-04-04.

## 2. Erfolgskriterium 2: die beiden Positivkontrollen des Spikes

Wortlaut: "Die Positivkontrollen aus dem Spike (Overlay, inkrementelles Speichern) werden vom Harness als Leck erkannt."

| Kontrolle | Datei, Herkunft | Urteil des Harness (`ci/eval/e2_scan.py`) | Beleg |
|---|---|---|---|
| P1 Overlay | `pdf_overlay.pdf` aus LibreOffice, Stufe A (17182 Byte amd64, 17189 Byte arm64) | Klassenbeleg am echten Bau: `covered_text` über `pdf_text_two` (pdfminer und pypdf) gefunden, Gegenstück sauber, auf beiden Architekturen (S1). Messseite: `leaks`, gültig, Kanal `pdf_text_two` | S1, S2; `test_zoo_positive_controls.py::test_the_overlay_file_is_judged_a_leak_and_names_the_text_channel` (P) |
| P2 inkrementelles Speichern | `pdf_incremental.pdf` aus Acrobat 26.003.22210, 122661 Byte, sha256 `4e776d7eacae9f39c5cfe78cd753bffbc8a2bdd21ae2ee53f73d3c278c6a42c8` | `leaks`, gültig, Kanal `pdf_revisions` mit Revision `first`, Fundort `first stream 3`; Kontrolle ist der signierte Stand davor | `test_zoo_acrobat.py::test_the_measuring_side_judges_the_saved_version_a_leak_and_names_the_first_revision`, `test_zoo_positive_controls.py::test_the_incrementally_saved_file_is_judged_a_leak_and_names_the_revision` (P) |

Gegenrichtung: das Neutralstück ist die einzige Datei, die sauber urteilt (`test_the_neutral_file_is_the_only_one_judged_clean`); eine ausgefallene Positivkontrolle macht das Urteil ungültig statt sauber (`test_a_failed_positive_control_voids_the_verdict_instead_of_calling_the_file_clean`); der unscharfe Abgleich ist an einem Glyphenfall als nötig gemessen (exakt `clean`, unscharf `leaks`). Ein reiner Pixelwert ist ohne Engine ungültig und mit Engine im Container ein Leck (`test_tesseract_reads_the_pixel_only_value_and_the_verdict_is_a_leak`, Containerfall, in S1 auf beiden Architekturen ohne Überspringen gelaufen).

Grenze, benannt: das E2-Urteil für P1 steht als Test an einem Abbild desselben Bauprinzips; an der echten LibreOffice-Datei von P1 ist der Kanalsatz belegt, den E2 benutzt (`proof.py`), nicht ein eigener E2-Aufruf.

**Urteil Kriterium 2:** belegt.

## 3. Erfolgskriterium 3: Kennzahlen, Schichtung, Holdout

Wortlaut: "Der Harness berichtet Leckrate (Zeichen), Anteil Dokumente mit Leck, Recall je Kategorie, Format und Dokumenttyp sowie Recall nach Namensherkunft; ein Holdout-Teil stammt von anderer Hand und wird nur zum Gate geöffnet."

### 3.1 Grundlauf (`04-BASELINE.json`, Plan 04-22, neu auf `fd15946` mit Gold der Form 2)

Zwei Basislinien und eine Obergrenze: Basislinie E1 (nichts geschwärzt, Messebene Text), Basislinie E2 (ungeschwärzte Dateien durch die Kanäle des Leck-Prüfers), Obergrenze E1 (alles Gold geschwärzt). Werte als k von n mit Wilson-Intervall und Zustand.

| Kennzahl | CI-Korpus (11 Dok., 203 Spannen) | Entwicklungsteil (280 Dok., 5216 Spannen) | Holdout am Gate G (120 Dok., 2235 Spannen) |
|---|---|---|---|
| Positivkontrolle E1 | 203 von 203 | 5216 von 5216 | 2235 von 2235 |
| Basislinie E1 Leckrate (Zeichen) | 2157 von 2157 | 57399 von 57399 | 24756 von 24756 |
| Basislinie E1 Dokumentanteil | 11 von 11 | 280 von 280 | 120 von 120 |
| Basislinie E1 Recall exakt | 0 von 203 | 0 von 5216 | nicht im Bericht von 04-28 |
| Basislinie E2 | 11 leckt, 0 sauber, 0 ungültig, 0 Verweigerungen (Engine im Suchpfad) | nicht gefahren (Hochrechnung 8 bis 10 min, 04-22) | Prüfung `e2_every_document_leaks` ok |
| Obergrenze E1 Leckrate | 0 von 2157 | 0 von 57399 | 0 von 24756 |
| Obergrenze E1 Dokumentanteil | 0 von 11 | 0 von 280 | 0 von 120 |
| Obergrenze E1 Recall exakt | 203 von 203 | 5216 von 5216 | 2235 von 2235 |
| Prüfungen des Berichts | alle 8 ok | alle 8 ok | alle 8 ok |

Die acht Prüfungen: positive_control, baseline_corpus_level, ceiling_corpus_level, thin_cells_carry_no_percentage, e2_every_document_leaks, levels_stay_apart, only_aggregates, text_gate.

### 3.2 Recall und Leckrate je Zelle, mit n (CI-Korpus, Basislinie E1)

Der Entwicklungsteil steht nach dem Ausgabe-Tor (Plan 04-06) nur als Aggregat im Bericht; je Achse sind alle Zellen besetzt und belastbar (unten). Das CI-Korpus steht vollständig darin. Zellen mit weniger als 30 Spannen tragen keinen Prozentwert (`zu_wenig`).

| Achse | Zelle | Dok. | Spannen n | Zustand | Leckrate k/n (Zeichen) | Recall exakt k/n |
|---|---|---:|---:|---|---|---|
| Kategorie | PERSON | 11 | 82 | belastbar | 586/586 | 0/82 |
| Kategorie | CITY, DATE_OF_BIRTH, EMAIL, HOUSE_NUMBER, IBAN, ID_CARD, PHONE, PLZ, SOCIAL_NUMBER, STREET, TAX_ID | je 11 | je 11 | zu_wenig | je k = n | je 0/11 |
| Format | pdf_text | 3 | 54 | belastbar | 578/578 | 0/54 |
| Format | pdf_scan | 2 | 38 | belastbar | 391/391 | 0/38 |
| Format | docx | 3 | 57 | belastbar | 606/606 | 0/57 |
| Format | odt | 3 | 54 | belastbar | 582/582 | 0/54 |
| Dokumenttyp | bescheid | 3 | 55 | belastbar | 588/588 | 0/55 |
| Dokumenttyp | ifg_antwort | 3 | 56 | belastbar | 573/573 | 0/56 |
| Dokumenttyp | urteil | 3 | 55 | belastbar | 622/622 | 0/55 |
| Dokumenttyp | buergerbrief | 2 | 37 | belastbar | 374/374 | 0/37 |
| Dokumenttyp | ratsvorlage, protokoll, vermerk | 0 | 0 | zu_wenig | | |
| Namensherkunft | de | 7 | 52 | belastbar | 574/574 | 0/52 |
| Namensherkunft | vi | 7 | 59 | belastbar | 607/607 | 0/59 |
| Namensherkunft | tr | 3 | 29 | zu_wenig | 323/323 | 0/29 |
| Namensherkunft | ru_latin | 4 | 22 | zu_wenig | 241/241 | 0/22 |
| Namensherkunft | fr | 2 | 17 | zu_wenig | 195/195 | 0/17 |
| Namensherkunft | ar_latin | 5 | 11 | zu_wenig | 93/93 | 0/11 |
| Namensherkunft | pl | 3 | 9 | zu_wenig | 83/83 | 0/9 |
| Namensherkunft | it | 2 | 4 | zu_wenig | 41/41 | 0/4 |
| Sprache | de / en / fr | 4 / 4 / 3 | 74 / 74 / 55 | belastbar | k = n | 0/n |

Entwicklungsteil, je Achse (Obergrenze E1): Kategorie 12 von 12 Zellen belastbar, Format 4 von 4, Dokumenttyp 7 von 7, Namensherkunft 8 von 8, Sprache 3 von 3, Raster Sprache mal Format mal Dokumenttyp 84 von 84; keine leere Zelle.

Die Zahlen der Basislinie sind keine Güte eines Erkenners, sondern der Nachweis, dass das Messgerät beide Enden richtig zeigt: ungeschwärzt leckt alles (k = n), voll geschwärzt nichts (k = 0), und die Positivkontrolle findet jede Gold-Spanne an ihrer Stelle. Echte Recall-Werte entstehen ab Phase 6 und 8 an diesem Maßstab.

### 3.3 Schichtung

- Testsatz 400 Dokumente (D-04-03), davon 280 Entwicklungsteil und 120 Holdout; 3 Sprachen, 4 Formate, 7 Dokumenttypen, 8 Namensherkunftsgruppen; `ci/corpus/local_manifest.json` 400 Zeilen, `blocked_cells` leer.
- Holdout-Zellen (`ci/eval/holdout_split.json`), Soll gleich Ist: de je Format 18 (docx, odt, pdf_scan, pdf_text), en je Format 6, fr je Format 6; 12 von 12 Zellen exakt.
- CI-Korpus: 11 von 12 Zellen; `ci/fr/pdf_scan` ist leer (benannter Grund im Manifest, `empty_cells 1`), siehe Folgepunkt FP-3.

### 3.4 Holdout: von anderer Hand, nur zum Gate geöffnet

- Gold von anderer Hand gegengeprüft: zwei Fremdmodelle (`gemini-3.1-pro-preview` mit Denkstufe LOW, `gpt-6.1-sol`), Lauf 2 (Run 51590133236), eingefroren in `ci/annotate/runs.sha256`; Widersprüche nach den Owner-Grundsätzen A, B, C vom 24.12.2026 entschieden, Stichprobe von 60 Fällen am 25.12.2026 bestätigt; Befunde G-1 bis G-5 in 04-24 bis 04-27 geschlossen (`04-ANNOTATION.md` Abschnitt 7.4), Neuauswertung gegen das Gold der Form 2: 2231 von 2232 verorteten Gold-Stellen nennt mindestens ein Modell, G-5 0 Treffer bei zählender Positivkontrolle.
- Owner-Grundsätze, die den Maßstab tragen: **A** Fallen (Amtsperson mit Titel, Fristdatum, PLZ ohne Anschrift, IBAN mit falscher Prüfsumme, Aktenzeichen, Behördenanschrift) sind keine personenbezogenen Daten; **B** das Gold zählt jedes Vorkommen eines Gold-Werts, auch Wiederholungen und Werte über einem Zeilenumbruch, Hausnummern nur an ihrer Stelle; **C** Initialen und Nachnamen allein zählen, wenn sie zu einer Person des Dokuments gehören; **D-04-06** (Owner 25.12.2026, "A") ein von der Texterkennung veränderter Wert trägt Originalwert und exakte Lesart, der Abgleich bleibt exakt.
- Siegel: Pin `f0e9f00b80f3215853c78124c88bc05402c552ac219968d83cede3a51a546ab8` (Gold der Form 2, 3195 Zeilen), Vorgänger `ea207833...eea7` als `previous_archive`; Release `holdout-seal-2` anonym gegen den Pin gemessen (Plan 04-28).
- Register `.planning/holdout-openings.jsonl`: 15 Zeilen, nur gewachsen. Jede Öffnung hat einen Owner-Grund: Probeöffnungen nach den Siegeln (Zeilen 1 und 12), Fremdmodell-Läufe und ihre Auswertung (2 bis 10), Gold-Nachzug (11), Neuauswertung (13, 14), Gate-Lauf G (15). Ein Gate-Lauf liest das Archiv erst nach dem Hashvergleich (`GATE-ARCHIVE ... pinned=ok` vor der Messung, G).
- Owner-Auflage aus 04-20 Task 1, mitgeführt: "Ich möchte dass der Test möglichst mit echten oder realistischen Daten gemacht wird damit es nachher aussagekräftig ist". Stand: Echtstruktur aus öffentlichen Dokumenten mit Kunstpersonen, echte Behördendokumente und echte Scans sind nicht Teil des Maßstabs (AR-04-06).

**Urteil Kriterium 3:** belegt. Restwirkungen: Namensherkunft mit zwei Stärken (AR-04-03), Vorschaumodell (AR-04-05), Stufe C fehlt (AR-04-06), Kosten (AR-04-07).

## 4. Erfolgskriterium 4: kleines Korpus im Repo, große nur lokal

Wortlaut: "Ein kleines lizenzfreies CI-Korpus liegt im Repo, große Korpora nur lokal mit sha256-Manifest."

Die drei Größensummen, am 25.12.2026 auf `0a7c8e4` nachgemessen (Bytes je Datei addiert) und als Test gehalten (`test_ci_corpus_budget.py::test_the_three_sums_stay_under_their_limits`):

| Summe | gemessen | Grenze | Dateien |
|---|---:|---:|---:|
| `ci/zoo/files/` | 881.809 Byte | 2.000.000 | 17 |
| `ci/corpus/ci_corpus/` | 486.107 Byte | 3.000.000 | 11 |
| beide zusammen | 1.367.916 Byte | 5.000.000 | 28 |

- Je Datei höchstens 200.000 Byte; eine benannte Ausnahme `pdf_acrobat_incremental.pdf` (352.259 Byte, eigene Decke 400.000, Owner 22.12.2026, die Größe ist die Bedingung von Z20).
- Lizenz: jede Datei des CI-Korpus ist selbst verfasst, `AGPL-3.0-or-later`, im Manifest und über REUSE.toml; keine Datei der Stufe C im Baum (`test_no_file_of_stage_c_is_checked_in`).
- Große Korpora nur lokal: `ci/corpus/local_manifest.json` mit 400 Zeilen, 46.113.000 Byte, sha256 und Größe je Datei selbst gemessen, Gold-Spannen nur als Zahl; der Holdout liegt versiegelt außerhalb des Baums, im Baum nur sein Pin.

**Urteil Kriterium 4:** belegt.

## 5. Schnittstelle für Phase 5 (festgeschrieben)

Phase 5 kalibriert den Leck-Prüfer `leakcheck/` am Zoo und verlangt Prüfer-Recall 100 % je Leckklasse (ROADMAP Phase 5, Kriterium 3). Was sie dafür aus diesem Maßstab liest, und nur darüber:

1. **Manifestschlüssel.** Die Menge der Klassen ist die Vereinigung der Bruchstücke `ci/zoo/manifest.*.json`, zusammengeführt und gegen `ci/zoo/classes.json` gehalten von `ci/zoo/check_manifest.py` (einzige Stelle, die die Bruchstücke zusammenlegt). Je Eintrag: `key`, `file` (unter `files/`), `sha256` und `bytes` (Stufe B; Stufe A trägt `null` und `rebuilt_each_run: true`), `markers` (Slot auf Wert), `proof`, `origin` (`stage`, `tool`, `version`, `os`, `built`, `recipe`), `licence`, `personal_data`, `normalise`. Heute 29 Schlüssel; eine Klasse ohne Eintrag (Z07) ist für Phase 5 unsichtbar, siehe AR-04-08.
2. **`proof`-Form.** Liste von Kanälen, je Kanal `kind` aus `zip_member_raw`, `odf_content_raw`, `pdf_raw_stream`, `pdf_structure`, `pdf_text_two`, `pdf_revisions`, `embedded_image_ocr`, dazu die Pflichtparameter des Kanals (`members`, `targets` aus `struct_alt`, `struct_text`, `page_labels`, `names_dests`, `outlines`, `revision` aus `first`/`second`, `dpi`) und `slots`. Regel seit 22.12.2026: eine Klasse gilt nur als belegt, wenn **jeder** Kanal **jeden** seiner Slots findet. Der Name eines Kanals wird überall gleich geschrieben (`kind`, dazu `:revision` oder `@dpi`, `channel_label` in check_manifest.py gleich `proof.py`, Test hält beides gleich).
3. **`mutation`-Feld** (nur in `classes.json`, je Klassenschlüssel): `kind` aus `zip_member_replace` und `odf_member_replace` (mit `members`), `pdf_stream_insert`, `pdf_structure_insert` (mit `target`), `pdf_revision_append`, `image_layer_insert`; `tool` immer ein fremdes Werkzeug (`ZIP-Ersetzung`, `qpdf`, `Adobe Acrobat`, `LibreOffice und Tesseract`), nie der Schwärzungscode; `slots` sind die Slots, die die Mutation zurücksetzt.
4. **Gegenkontrolldateien.** Je Klasse `counterpart` (`neutral_pdf`, `neutral_docx`, `neutral_odt`, Stufe A, in jedem Containerlauf neu gebaut) für die Gegenrichtung des Mutationstors; dazu die eingefrorenen Gegenkontrollen `stage_b_neutral.docx`, `stage_b_neutral.pdf` und `acrobat_sanitized.pdf`, gepinnt in `test_zoo_stage_b.py` (`NEUTRAL_PINS`, `HELD_BACK_PINS`, `COUNTER_PINS`).
5. **Wo der Mutationstest ansetzt.** Am Gegenstück einer Klasse: die Mutation setzt mit dem fremden Werkzeug aus `mutation.tool` den Marker an der Stelle aus `mutation` ein, und `leakcheck/` muss ihn finden (Recall je Klasse 100 %); das unveränderte Gegenstück muss sauber bleiben. Zusätzlich muss `leakcheck/` jede eingefrorene Zoo-Datei als Leck erkennen. Die Marker liest ein Test nur über `backend/tests/zoo_markers.py` und nennt sie nur als Fingerabdruck (T-04-04). Die Importsperre zwischen Messseite und Produkt gilt in beide Richtungen (`test_zoo_independence.py`); `leakcheck/` darf weder `ci/zoo/proof.py` noch `ci/eval/` importieren.
6. **Offen für die Planung der Phase 5, nicht hier entschieden:** drei Klassen nennen als Mutationswerkzeug `Adobe Acrobat` (`pdf_signature`, `pdf_incremental`, `pdf_acrobat_incremental`, `pdf_revision_append`). Acrobat läuft nicht im Runner und die Probelizenz endet am 29.12.2026; für diese drei kann der Mutationstest nur an den eingefrorenen Dateien ansetzen oder braucht einen Owner-Entscheid über ein anderes fremdes Werkzeug. `image_layer_insert` (Z09) hängt an LibreOffice und Tesseract im Container.

## 6. Benannte Folgepunkte (keine Restwirkung, aber offen)

- **FP-1 (aus 04-27, Verbesserungspunkt ohne Freigabehürde):** Fallenzonen bekommen dieselben Regeln F1 und F2 und dieselbe Leseform wie das Gold (79 Amtsträger mit Funktionsbezeichnung und 1 Rücklastschrift-Falle ohne eigene Zone), und die 3 unverorteten Einsetzungen im Holdout (pdf_scan PERSON, Ursachen fehlt, vergeben, zeichen) bekommen ihre Leseform. Dokumente bleiben byte-gleich, eine weitere Neuauswertung von Lauf 2 kostet 0 $. Zusätzlich offen aus 04-25: unverortete Zeilen der Form 2 (`coords source`) muss ein Lauf mit echten Funden getrennt zählen (7 Gold und 8 Fallen im Entwicklungsteil, 0 im CI-Korpus).
- **FP-2 (Owner 25.12.2026, AR-04-08):** kleiner Folgeplan vor Phase 5: Containerfall von Z07 mit der gepinnten Engine (Tesseract 5.5.0), Eintrag in `manifest.stage_b.json`, die Eintragstests behandeln eine fehlende Engine wie den heutigen Haltefall (benannte Verweigerung statt rot); im selben Commit verlässt `docx_cropped_image` die Tabelle `OPEN_WITH_OWNER_DECISION`, und der strenge Lauf endet mit Exit 0.
- **FP-3:** zwölfte Zelle des CI-Korpus `ci/fr/pdf_scan` ist seit dem 22.12.2026 baubar (`fra.traineddata` vorhanden), der Neubau ändert eingecheckte Dateien und gehört in einen eigenen Plan (Befund 4 in `deferred-items.md`, Eintrag 4 in `WINDOWS.md`).
- **FP-4, Buchführung für die Hauptsitzung** (dieser Plan pflegt STATE.md und ROADMAP.md nicht; in ROADMAP.md trägt er auf Auftrag der Hauptsitzung nur das Release-Tor aus AR-04-06 ein):
  - STATE.md Zeile 31 und 32 nennen noch "04-15 trägt status blocked" und "24 VON 28 PLÄNEN FERTIG, OFFEN 04-27, 04-28"; die Blocker-Zeilen 261 (04-13 Task 1 offen), 262 (04-15 angehalten, Acrobat fehlt) und 263 (D-04-05 ohne Beleg) sind erledigt: Z05, P2, Z19, Z20 und Z04 liegen eingefroren im Acrobat-Bruchstück, D-04-05 ist seit 9390f21 in 04-TERMS.md zitiert.
  - Frontmatter: 04-13-SUMMARY trägt `status: partial`, 04-15-SUMMARY `status: blocked`, obwohl beide Runden geliefert sind (Nachträge vom 22.12.2026); der Containerlauf, auf den 04-13 wartete, ist S1.
  - ROADMAP.md Zeile 237 und 458 zählen 26/28, auf der Platte liegen 27 SUMMARYs (offen nur 04-21); Zeile 240 führt `04-11-PLAN.md` doppelt, Zeile 251 nennt 04-11 noch "2 von 9 Klassen geliefert, 7 warten" (geliefert sind 9 von 11, Z03 umgehängt, Z07 offen), Zeile 253 nennt 04-13 noch "Task 1 und 2 warten auf Acrobat".
  - Meilenstein: STATE.md trägt `milestone: v1.0`, ROADMAP.md hat keine Überschrift "v1.0" (von 04-26 bis 04-28 gemeldet).
  - `WINDOWS.md` führt 8 offene Einträge der Phase 4; nach den Läufen S1, P und den Nachträgen sind 2, 3, 5, 6, 7 und 8 erledigt, 1 gehört zu AR-04-01, 4 ist FP-3.

## 7. Owner-Entscheide vom 25.12.2026

- Vorgelegt hat die Hauptsitzung die Sammelvorlage aus `04-ACCEPTED-RISKS.md`: AR-04-01 bis AR-04-07 annehmen, AR-04-08 (Z07) nicht annehmen, sondern ein Folgeplan vor Phase 5, für Z09 kein Gerätekauf, die Ersatzprüfung gilt vorerst, vor Phase 12 wird ein Kanarienblatt einmal gescannt (auch im Copyshop), Phase 4 schließt mit den benannten Folgepunkten. Frage: "Nimmst du die Vorschläge so an?" Antwort des Owners, wörtlich: **"Ok"**. Das ist ein gemeinsames Ok auf die ganze Vorlage, kein Entscheid Eintrag für Eintrag.
- Auf die Rückfrage des Owners "Empfehlst du sie anzunehmen?" hat die Hauptsitzung alle Vorschläge empfohlen und AR-04-06 nachgeschärft. Frage: "Soll ich AR-04-06 so als hartes Release-Tor festschreiben lassen?" Antwort des Owners, wörtlich: **"Ja"**.
- Umgesetzt in diesem Plan: der Entscheid je Eintrag in `04-ACCEPTED-RISKS.md`; das Release-Tor als Erfolgskriterium 6 von Phase 15 in `ROADMAP.md` ("Kein Store-Release ohne bestandene lokale Messung mit echtem Material", Leckrate 0, im Repo nur als Zählung) und als Bezug bei REL-05 in `REQUIREMENTS.md`. Kein echtes Material wurde dafür berührt.
- Damit ist kein Entscheid der Phase mehr offen. Offen bleiben die benannten Folgepunkte FP-1 bis FP-4 (Abschnitt 6).

## 8. Nachtrag: FP-2 geschlossen (26.12.2026)

Die Abschnitte 0 bis 7 bleiben als Stand vom 25.12.2026 stehen. Seitdem gilt für Z07 `docx_cropped_image` (AR-04-08):

- **Neubau (04-37):** `03eca0c`, weil der Zuschnitt der alten Datei die Markerzeile zu 28,4 von 35 Zeilen sichtbar ließ. Pin `ad4194ee6e2fbebe4dfea5a2dd34bb56dd005f66c482f3501d92b7e4cf2b4552`, 24924 Byte, Word 16.0.20625.20254.
- **Messung mit der gepinnten Engine (04-37):** Tesseract 5.5.0 im Testabbild, amd64, Abschnitt `z07_container_lokal` in `04-MEASUREMENTS.json`: 1 von 1 Slot gefunden, 0 fehlend, 0 Verweigerungen; nach dem Zuschnitt nicht mehr lesbar, in der Kontrolle wieder.
- **Regel für die Eintragstests (04-38):** `808f46e` (rot) und `f1d9944`. Eine fehlende Engine ist eine benannte Verweigerung mit Warnung und kein Skip; wo die Engine liest oder verlangt ist (`python.yml`, Container), gilt der volle Klassenbeleg.
- **Eintrag (04-38):** `aab5461`. Im selben Commit verlässt Z07 `OPEN_WITH_OWNER_DECISION` und `HELD_BACK_PINS`.
- **Strenger Lauf, lokal am 26.12.2026:** `ZOO-MANIFEST entries=30 findings=0 open=0 strict=ja`, Exit 0. Phase 5 liest damit 30 Schlüssel, und alle 23 Leckklassen haben einen Manifest-Eintrag.
- **Noch offen:** der Beleg am echten Runner auf amd64 und arm64, mit 04-39. Bis dahin ist die gepinnte Messung lokal und nur auf amd64 erbracht.
- **LEAK-04 bleibt Partial:** der Prüfer-Recall je Leckklasse wird in Phase 5 gemessen (Owner 25.12.2026).

## 9. Nachtrag: Stand vom 30.12.2026

Die Abschnitte 0 bis 8 bleiben als Stand ihres Datums stehen. Seitdem gilt:

- **Runner-Beleg für Z07 erbracht:** SHA a322839, Lauf 51937114080, amd64 und arm64 mit Tesseract 5.5.0 und gleichen Werten (AR-04-08). Der Satz "Noch offen" in Abschnitt 8 ist damit erledigt.
- **Word-Dateien:** Alle elf sind am 26.12.2026 mit Word 16.0.20625.20254 neu gebaut (04-37, 04-41). Abschnitt 1 nennt noch 16.0.20625.20232.
- **Größe von `ci/zoo/files/`:** 17 Dateien, 881.858 Byte (`04-VERIFICATION.md`). Abschnitt 4 nennt noch 881.809 Byte.
- **Herkunft bestätigt:** Frage der Hauptsitzung am 30.12.2026 "Bestätigst du, dass diese elf Dateien am 26.12. auf deinem Rechner mit dem echten Microsoft Word (Version 16.0.20625.20254) über unser Skript `ci/zoo/build_windows.ps1` gebaut wurden?", Antwort des Owners wörtlich "Ok".
- **Push 6e3b4ab (30.12.2026):** alle sieben Workflows grün im ersten Versuch, Sandbox 52744421446 (amd64 und arm64), HaRP 52744421359.
