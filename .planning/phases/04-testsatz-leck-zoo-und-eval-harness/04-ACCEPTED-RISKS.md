# Phase 4: Accepted Risks

Stand: 25.12.2026, Plan 04-21 Task 2. Format nach `03-ACCEPTED-RISKS.md`: je Restwirkung ein Abschnitt mit Messwert, Belegen, Gegenmaßnahmen, Restwirkung, Bedingung für Neubewertung und wörtlichem Owner-Entscheid. Threat-IDs nur aus den Registern der Phase 4 (T-04-*). Offene Entscheide blockieren den Phasenabschluss.

Messquellen, wenn nicht anders genannt: `04-MEASUREMENTS.json` (Containerbelege aus Lauf 51358712064 auf amd64 und arm64, Abschnitte `neuauswertung_lauf2` und `drittes_push_tor`), `04-BASELINE.json`, `04-ANNOTATION.md` und `04-GATE.md`. Kein Eintrag trägt einen Markerwert, einen Gold-Wert oder Wortlaut des Holdouts. Wo kein Messwert vorliegt, steht "Messwert: fehlt, Nachweis nötig".

**Stand der Entscheide: alle entschieden am 25.12.2026.** Der Owner hat die Sammelvorlage der Hauptsitzung (AR-04-01 bis AR-04-07 annehmen, AR-04-08 als Folgeplan vor Phase 5, Z09 ohne Gerätekauf) mit einem gemeinsamen "Ok" angenommen, nicht Eintrag für Eintrag; AR-04-06 hat er danach mit "Ja" zum harten Release-Tor nachgeschärft. Je Eintrag steht unten, was damit angenommen ist. Kein offener Entscheid blockiert den Phasenabschluss. **Nachtrag 26.12.2026:** Das gilt für AR-04-01 bis AR-04-08. Die drei zunächst offenen Punkte in AR-04-09 hat der Owner am selben Tag mit der Push-Freigabe angenommen.

Übersicht:

| AR | Titel | Threat-IDs | Vorschlag | Status |
|----|-------|------------|-----------|--------|
| AR-04-01 | Z09 MRC nur ersatzweise geprüft, schwächster Nachweis der Phase | T-04-38, T-04-39 | annehmen, echter Scan vor Phase 12 | entschieden 25.12. |
| AR-04-02 | Acrobat-Verhalten außerhalb der Runde vom 22.12.2026 | T-04-40, T-04-41 | annehmen, drei Befunde an Phase 5 | entschieden 25.12. |
| AR-04-03 | Namensherkunft mit zwei Stärken (Studie und Wikidata) | T-04-09, T-04-10 | annehmen | entschieden 25.12. |
| AR-04-04 | Werkzeugannahmen A1 bis A3 der Recherche nur teilweise bestätigt | T-04-19, T-04-30, T-04-31 | annehmen, Z02-Lücke an Phase 5 | entschieden 25.12. |
| AR-04-05 | Vorschaumodell `gemini-3.1-pro-preview` kann verschwinden | T-04-46, T-04-55 | annehmen | entschieden 25.12. |
| AR-04-06 | Stufe C fehlt: keine echten Scans, keine echten Behördendateien im Maßstab | T-04-12, T-04-13, T-04-25 | annehmen nur bis zum harten Release-Tor (Phase 15) | entschieden 25.12. |
| AR-04-07 | Kosten der Fremdmodell-Messung | T-04-47 | annehmen | entschieden 25.12. |
| AR-04-08 | Z07 beschnittenes Bild ohne Manifest-Eintrag | T-04-05, T-04-56 | nicht angenommen: Folgeplan vor Phase 5 | entschieden 25.12.; erledigt durch 04-37 und 04-38, Runner-Beleg 04-39 am 26.12. |
| AR-04-09 | Klarname des Owners in Autorfeldern eingefrorener Dateien und in der Git-Historie | T-04-118, T-04-124, T-04-125 | aktueller Stand bereinigt, Historie bleibt | B1 und C1 entschieden 25.12., Spendenlinks, Digestdatei, rsid und Adresse in Dateien 26.12.; umgesetzt durch 04-41, Runner-Beleg für amd64 und arm64 am 26.12. |
| AR-04-10 | Zwischendaten nach entzogener Freigabe oder gelöschtem Nutzer | T-04-145 | annehmen | entschieden 26.12. |
| AR-04-11 | Reste nach Absturz oder Fehlschlag | T-04-137, T-04-153, T-04-154, T-04-155 | annehmen | entschieden 27.12. |
| AR-04-12 | Andere ExApps handeln im Namen der Nutzer | T-04-160 | annehmen | entschieden 27.12. |
| AR-04-13 | Sitzungsdateien durch Anfragen des Backends | T-04-161 | annehmen | entschieden 27.12. |
| AR-04-14 | Niedrige Reste der Störungsanzeige | T-04-164 | annehmen | entschieden 30.12. |
| AR-04-15 | Weitere niedrige Reste der Störungsanzeige und des Dateiabrufs | T-04-164, T-04-165 | annehmen | entschieden 30.12. |

---

## AR-04-01

**Titel:** Die Leckklasse MRC ist ersatzweise geprüft, nicht an einem Scan (D-04-01)

- **Threat-ID(s):** T-04-38 (Repudiation, die Ersatzklasse wird später als vollwertiger MRC-Nachweis gelesen), T-04-39 (Information Disclosure, ein Leck, das nur in einer Segmentierungsebene steckt, bleibt ungeprüft; im Register der Phase schon als accept bis zur Beschaffung geführt)
- **Befund:** Es gibt kein Scangerät (Owner 17.12.2026, D-04-01). Z09 (`pdf_mrc_substitute`) wird deshalb aus dem Wirkprinzip gebaut: sichtbare Pixelebene und durchsuchbare Textebene einer Datei tragen verschiedene Kanarien, und ein Werkzeug, das nur eine der beiden liest, hält die Datei für sauber. Erzeuger `ci/zoo/build_mrc.py`, Rezept `ci/zoo/recipes/z09_mrc.md`, Entwurf dieses Eintrags in `04-14-SUMMARY.md`. Der Nachweis dieser einen Klasse ist schwächer als der aller anderen Klassen des Zoos; er ist der schwächste Nachweis der Phase.
- **Messwert:** Im Container auf beiden Architekturen gleich (Lauf 51358712064, LibreOffice 26.8.3.1, Tesseract 5.5.0): 2 Dateien, 8 Lesungen, alle ok; Seitenbild 364 x 512 Bildpunkte, Ausschnitt 484 x 484; die Bildkanarie der Seite wird bei 300 und 600 Punkten je Zoll exakt gelesen, die feine Randnotiz (2,4 Bildpunkte Zeilenhöhe) auf dem Seitenbild nicht und im Ausschnitt (37,4 Bildpunkte) exakt; die Rohsuche findet keine Bildkanarie; die Bild-OCR findet die Kanarie der Textebene weder exakt noch unscharf; die Textebene (pdfminer 65 Zeichen, pypdf 62) trägt das Aktenzeichen und nicht die Randnotiz; Gegenstücke `mrc_neutral` und `neutral_pdf` sauber. Lokal am 19.12.2026 dasselbe mit Tesseract 5.4.0 (Abstand der unscharfen Gegenkontrolle 87,0 gegen Schwelle 88). **An einem echten Scan: Messwert: fehlt, Gerät nötig.**
- **Belege (Tests):** `backend/tests/test_zoo_mrc.py` (27 Fälle, jedes Tor an einem vorbereiteten Fehler, beide gemessenen Grenzen als Test), `backend/tests/test_container_zoo_mrc.py` (Containerfälle mit eigenem Bildweg über pypdf statt `proof.images()`), `backend/tests/test_zoo_mrc_runs.py`; Bericht `zoo-build-mrc.json` je Lauf.
- **Wirksame Gegenmaßnahmen:** Die Grenzen stehen wörtlich im Rezept und hier; der Erzeuger verweigert mit Exit 2, sobald eine seiner neun Behauptungen nicht mehr stimmt; jede Abwesenheit hat eine Positivkontrolle im selben Durchgang; die Zuordnung kommt nur aus der exakten Lesung, nie aus dem Fundort eines unscharfen Kanals.
- **Restwirkung, fünf Grenzen wörtlich:**
  1. Es gibt keine echte MRC-Segmentierung: ein Scanner zerlegt die Seite in Hintergrund (JPEG oder JPX), Maske (JBIG2) und Vordergrund mit unterschiedlichen Auflösungen je Ebene. Diese Zerlegung wird hier **nicht** erzeugt.
  2. Es gibt keine Scannerstreuung, keinen Schräglauf, keine Kompressionsartefakte eines echten Geräts.
  3. Es gibt keine Gerätemetadaten (Scannermodell, Auflösung, Farbprofil), die in der Wirklichkeit zusätzlich Personenbezug tragen können.
  4. Folge: Ein Leck, das erst durch die Segmentierung entsteht (etwa ein Wert, der nur in der JBIG2-Maske steckt), kann die Phase nicht ausschließen. Der Nachweis von Z09 ist schwächer als der aller anderen Klassen.
  5. Bedingung für Neubewertung: sobald ein Gerät vorhanden ist, wird ein Kanarienblatt gedruckt, gescannt und als echte Stufe-C-Datei aufgenommen (im Repo bleibt sie nicht).
- **Restwirkung, zwei weitere Grenzen aus dem Bau (19.12.2026):**
  6. Das Ausschnittsbild ist keine feinere Abtastung derselben Glyphen, sondern derselbe Satz in größerer Schrift (28pt statt 2pt). Im Testabbild fehlt ein Bild-Exportfilter, und das Vorschaubild eines ODF-Pakets ist auf 96 Punkt je Zoll und 512 Bildpunkte begrenzt (zugleich Eintrag 1 in `WINDOWS.md`).
  7. Der Fundort eines Nachweiskanals ist bei dieser Klasse kein Beweis: die drei Kanarien liegen zwei und drei Editierschritte auseinander, und die Gegenkontrolle der Textebene hält mit einem Abstand von einem Punkt (87,0 gegen 88).
- **Bedingung für Neubewertung:** Ein Scangerät ist vorhanden (Grenze 5), **oder** im Testabbild findet sich ein Bild-Exportfilter (dann trägt der Ausschnitt dieselbe Zeile in derselben Schriftgröße mit mehr Bildpunkten; lokal gemessen: 2pt bei 300 Punkten je Zoll nicht gelesen, bei 1200 exakt). Spätestens vor Phase 12 (Scans und OCR), weil Büro-Multifunktionsgeräte, mit denen Behörden scannen, ihre kompakten PDF genau so zerlegen.
- **Vorschlag:** Annehmen für den Abschluss der Phase 4; die Ersatzprüfung gilt bis auf Weiteres. Der echte Nachweis wird vor Phase 12 nachgeholt. Dafür muss kein Gerät gekauft werden: ein Kanarienblatt, gescannt auf einem beliebigen Büro-Multifunktionsgerät mit der Einstellung "kompaktes" oder "hochkomprimiertes PDF" (Copyshop, Bibliothek, Büro), genügt; die Datei bleibt als Stufe C außerhalb des Repos. **Begründung:** Phase 5 bis 8 messen an Text-PDF und Office-Dateien, für die Z09 nicht der tragende Nachweis ist; erst Phase 12 schwärzt Scans, und dort ist ein echtes MRC-PDF Pflicht. Ein Kauf jetzt würde die Phase verzögern, ohne eine Messung der Phasen 5 bis 8 zu verbessern.
- **Owner-Entscheid 25.12.2026: annehmen.** Wortlaut des Owners: "Ok". Das ist eine gemeinsame Antwort auf die Sammelvorlage der Hauptsitzung zu allen acht Einträgen und zu Z09 (Frage: "Nimmst du die Vorschläge so an?"), kein Einzelentscheid je Eintrag; auf die Rückfrage des Owners "Empfehlst du sie anzunehmen?" hat die Hauptsitzung alle Vorschläge empfohlen. Angenommen wird: die Ersatzprüfung gilt vorerst, es wird kein Gerät gekauft; vor Phase 12 wird ein Kanarienblatt einmal gescannt (auch im Copyshop), die Datei bleibt als Stufe C außerhalb des Repos.

---

## AR-04-02

**Titel:** Acrobat-Verhalten, das die Handrunde vom 22.12.2026 nicht abdeckt

- **Threat-ID(s):** T-04-40 (Repudiation, Acrobat-Datei ohne nachvollziehbare Herstellung), T-04-41 (Repudiation, freie Nachbildung als Acrobat-Beleg)
- **Befund:** Fünf Klassen stammen aus einer einzigen Acrobat-Fassung (Acrobat Pro 26.003.22210, Windows, Runden vom 22. und 23.12.2026, `ci/zoo/recipes/acrobat.md`, `04-15-SUMMARY.md` Nachtrag): Z04, Z05, Z19, Z20 und P2. Drei Befunde der Runde kannte vorher niemand: (1) Acrobat schreibt den Bearbeiternamen aus dem angemeldeten Konto in jede Annotation (`/T`), unabhängig von der Voreinstellung; (2) Acrobat hängt beim einfachen Speichern erst ab einer Dateigröße an (inkrementell), darunter schreibt es neu; (3) die Warnung beim Überdecken mit einem Rechteck lässt sich abschalten. Die Ausgangsdatei von Z19 nutzt eine referenzierte Standardschrift statt einer eingebetteten, was für echte Behördenexporte untypisch ist.
- **Messwert:** 6136 Byte beim Speichern: neu geschrieben, 1 Revision; 347130 Byte: angehängt, 2 Revisionen, die erste ist das vollständige Original. Die Schwelle dazwischen: Messwert: fehlt, Nachweis nötig (je Versuch eine Handrunde). Z19 `pdf_acrobat_sanitize.pdf` 8099 Byte: `pdf_raw_stream` und `pdf_text_two` finden den Wert; die bereinigte Fassung `acrobat_sanitized.pdf` (4221 Byte): kein Kanal findet etwas. Z20 `pdf_acrobat_incremental.pdf` 352259 Byte: `pdf_revisions` findet den Wert in der ersten Revision (347808 Byte). Was die Bereinigung von Acrobat außer dem Wert entfernt oder stehen lässt: Messwert: fehlt, Nachweis nötig. Andere Acrobat-Fassungen, macOS, Acrobat Reader: Messwert: fehlt.
- **Belege (Tests):** `backend/tests/test_zoo_acrobat.py` (Herkunft, Pins, Klassenbeleg, E2-Urteil auf P2 mit Revision `first`), `backend/tests/test_zoo_acrobat_base.py` (Ausgangsdateien byteweise), Dateigrenze mit benannter Ausnahme in `test_ci_corpus_budget.py` und `test_zoo_stage_b.py`.
- **Wirksame Gegenmaßnahmen:** Herstellungsprotokoll je Handgriff mit Build-Nummer, sha256 und Byte-Zahl je Datei; Nachbauverbot mit freien Werkzeugen; beide eingefrorenen Dateien tragen nur noch `Sachbearbeitung Fachbereich 3` als Bearbeiter, über alle Revisionen geprüft; die Gegenkontrolle kommt aus derselben Sitzung.
- **Restwirkung:** Eine andere Acrobat-Fassung oder ein anderer Bedienweg kann anders schreiben, und der Zoo würde das nicht zeigen. Der Prüfer der Phase 5 darf sich bei gezeichnetem Text nicht auf den Rohstromkanal verlassen (eingebettete Schriften), muss Annotationsfelder als eigene Quelle personenbezogener Daten behandeln und darf keine Dateigröße als Grenze für Altrevisionen annehmen.
- **Bedingung für Neubewertung:** neue Hauptfassung von Acrobat bei einer Zielbehörde, ein Fund aus echtem Behördenmaterial, den der Zoo nicht kennt, oder eine weitere Handrunde (die Probelizenz läuft bis 29.12.2026; danach braucht jede Runde eine Lizenz).
- **Vorschlag:** Annehmen. Die drei Befunde gehen als Pflichtpunkte in die Planung der Phase 5 (Annotationsfelder, keine Größenschwelle, Rohstrom nicht allein bei eingebetteten Schriften). Keine weitere Runde vor dem 29.12.2026. **Begründung:** Die Klassen sind mit dem Werkzeug der Behörden gebaut und eingefroren; die offene Schwelle zu messen ändert keinen Nachweis, weil Phase 5 ohnehin jede Größe prüfen muss.
- **Owner-Entscheid 25.12.2026: annehmen.** Wortlaut des Owners: "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01). Angenommen wird die Restwirkung der Acrobat-Runde; die drei Befunde (Bearbeitername in Annotationen, keine Größenschwelle für Altrevisionen, Rohstrom nicht allein bei eingebetteten Schriften) sind Pflichtpunkte der Phase 5; keine weitere Acrobat-Runde vor dem 29.12.2026.

---

## AR-04-03

**Titel:** Die Namensherkunft trägt zwei verschiedene Stärken (Annahme A5, A-04-04-01)

- **Threat-ID(s):** T-04-09 (Repudiation, selbst zusammengestellte Namensliste misst die eigenen Vorannahmen), T-04-10 (Tampering, Namensdaten unter unklarer Lizenz)
- **Befund:** Die Lizenz der begutachteten Quelle trägt: der OSF-Hinterlegungsort der Perzeptionsstudie steht unter CC BY 4.0 (abgerufen 18.12.2026, `04-04-SUMMARY.md`); der Rückfall auf Wikidata war aus Lizenzgründen nicht nötig. Die Studie deckt aber nur vier der acht Gruppen ab (de, tr, ar_latin, fr). pl, ru_latin, vi und it und alle aufgefüllten Zeilen stehen auf Wikidata (CC0), und Wikidata trägt nur die Sprachzuordnung eines Namens (P407), keine gemessene Wahrnehmung.
- **Messwert:** `ci/corpus/name_origins.csv` 845 Zeilen: 198 aus der Studie (CC-BY-4.0, in neun Ländern an 8240 Befragten validiert), 647 aus Wikidata (CC0-1.0), davon 12 zusammengesetzt. Recall nach Namensherkunft im Entwicklungsteil: 8 von 8 Gruppen besetzt und belastbar (`04-BASELINE.json`).
- **Belege (Tests):** Lader `ci/corpus/names.py` mit Besetzungsregel und geschlossenen Listen für Quelle und Lizenz; Herkunft und Lizenz je Zeile.
- **Wirksame Gegenmaßnahmen:** Quelle und Lizenz je Zeile statt je Tabelle; Mindestbesetzung je Gruppe; Namensnennung der Studie im Kopf der Tabelle.
- **Restwirkung:** Ein Recall "nach Namensherkunft" sagt für pl, ru_latin, vi und it nur "Namen dieser Sprache", nicht "Namen, die als dieser Herkunft wahrgenommen werden". Ein späterer Fairness-Befund in diesen vier Gruppen ist schwächer begründet als in den anderen vier.
- **Bedingung für Neubewertung:** eine validierte Quelle für die vier Gruppen, oder ein Befund, bei dem die Unterscheidung über einen Release-Entscheid mitbestimmt.
- **Vorschlag:** Annehmen. **Begründung:** Die Messung bleibt möglich, die Herkunft ist je Zeile ehrlich ausgewiesen, und die Lizenzfrage ist belegt geklärt; eine bessere Quelle für die vier Gruppen ist nicht bekannt.
- **Owner-Entscheid 25.12.2026: annehmen.** Wortlaut des Owners: "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01). Angenommen werden die zwei Stärken der Herkunftsangabe, ausgewiesen je Zeile.

---

## AR-04-04

**Titel:** Die Werkzeugannahmen A1 bis A3 der Recherche sind nur teilweise bestätigt

- **Threat-ID(s):** T-04-19 (Repudiation, Klassennachweis nur über eine Bibliothek), T-04-30 (Repudiation, eingefrorene Datei ohne nachvollziehbare Herkunft), T-04-31 (Repudiation, Fixture bildet Word falsch ab)
- **Befund:** RESEARCH.md Zeilen 620 bis 622. **A1** (Word legt die Marker von Z10 bis Z15 in genau den genannten ZIP-Teil): bestätigt, jeder Kanal findet jeden Slot an der Datei. **A2** (LibreOffice schreibt `/ActualText` für Z02 und ein geteiltes Kopfzeilen-XObject für Z06): nur in veränderter Form. LibreOffice 26.8 schreibt ActualText ausschließlich für den weichen Trennstrich, der Marker von Z02 steht daneben und nicht darin; geteilt wird ein Bild-XObject, keine Form (`04-10-SUMMARY.md`). **A3** (JSignPdf hängt eine Revision an): gefallen, durch D-04-02 ersetzt, Z05 und P2 kommen aus Acrobat. Dazu drei Umhängungen aus Messung: Word schreibt die Überschrift von Z01 nicht in den Strukturbaum (Kanal liest das Lesezeichen als Ziel `outlines`), Word schreibt kein `/PageLabels` (Z03 nach qpdf, Owner 18.12.2026), Word schreibt keinen Namensbaum (Z04 nach Acrobat, 23.12.2026; Katalogverzeichnis als eigene Klasse Z21).
- **Messwert:** 29 von 30 Einträgen belegt, jeder Kanal jeden Slot (S1, P in `04-GATE.md`). Ein Marker **in** einem `/ActualText` eines echten Exports: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `test_zoo_class_proof.py::test_every_delivered_entry_proves_its_class_through_its_own_channels`, `test_zoo_stage_b.py::test_every_frozen_class_proves_itself_through_its_own_channels`, `test_zoo_cross_phase3.py::test_both_halves_of_a_double_class_answer_the_same_channel`, Notizen je Eintrag in `ci/zoo/classes.json`.
- **Wirksame Gegenmaßnahmen:** Jede Abweichung ist gemessen und in der Klassentabelle als Notiz mit Datum vermerkt; kein Kanal und kein Fundort wurde aus der Tabelle genommen, um eine Klasse grün zu bekommen.
- **Restwirkung:** Z02 prüft einen Wert neben einer ActualText-Spanne, nicht in ihr. Ein Prüfer, der den Inhalt von `/ActualText` nicht liest, käme durch Z02. Die Mutation von Z02 (`pdf_stream_insert` mit qpdf, Slot `actual_text`) kann diese Lücke in Phase 5 schließen.
- **Bedingung für Neubewertung:** eine LibreOffice- oder Word-Fassung, die ActualText für freien Text schreibt, oder der Mutationstest der Phase 5.
- **Vorschlag:** Annehmen; in Phase 5 verlangt der Mutationstest für Z02 ausdrücklich einen Wert **im** `/ActualText`. **Begründung:** Die Umhängungen sind gemessen und machen die Klassen echter, nicht schwächer; die eine Lücke ist mit vorhandenen Mitteln in Phase 5 zu schließen.
- **Owner-Entscheid 25.12.2026: annehmen.** Wortlaut des Owners: "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01). Angenommen werden die bestätigten und die nach Messung umgehängten Werkzeugannahmen; der Mutationstest der Phase 5 setzt für Z02 einen Wert in das `/ActualText`.

---

## AR-04-05

**Titel:** Das Vorschaumodell `gemini-3.1-pro-preview` kann zurückgezogen werden

- **Threat-ID(s):** T-04-46 (Repudiation, zwei Modelle einig und zugleich falsch), T-04-55 (Tampering, Modellantworten nachträglich verändert)
- **Befund:** Eines der beiden Fremdmodelle des Holdouts ist eine Vorschaufassung (`gemini-3.1-pro-preview`, Denkstufe LOW, Weg C vom 24.12.2026); das zweite ist `gpt-6.1-sol`. Ein Anbieter kann eine Vorschaufassung ohne Frist zurückziehen.
- **Messwert:** Lauf 2 (Run 51590133236) ist eingefroren: `run.sealed` `db22d94a...57d0`, `SHA256SUMS` `74a04031...afcd` (242 Zeilen) in `ci/annotate/runs.sha256`. Die Neuauswertung gegen das Gold der Form 2 (04-27) lief ohne einen Modellaufruf über die eingefrorenen Antworten, Dokumentbindung 120 von 120, Kosten 0 $. Widersprüche: 392 nur `gpt-6.1-sol`, 31 nur `gemini-3.1-pro-preview`.
- **Belege (Tests):** `backend/tests/test_remerge.py` (Wiedergabe ohne Netz, Bindung, Gewichte vor dem Schlüssel), `backend/tests/test_ci_annotate.py`, `backend/tests/test_holdout_seal.py`.
- **Wirksame Gegenmaßnahmen:** Modell, Fassung und Prompt (`holdout.v1.txt`, sha256 `d342eb06...`) sind festgeschrieben; der eingefrorene Lauf ist ohne das Modell wieder auswertbar; jeder neue bezahlte Lauf braucht einen Owner-Checkpoint, eine vorher gemessene Kostenprobe und die harte Kostenbremse.
- **Restwirkung:** Ein neuer Holdout oder ein geändertes Gold, das neue Antworten braucht, kann nicht mit demselben Modell gefahren werden, wenn die Vorschau weg ist; dann ist ein Modellwechsel ein eigener Entscheid, und die Übereinstimmungsraten sind nicht mehr direkt vergleichbar.
- **Bedingung für Neubewertung:** Ankündigung oder Rückzug des Modells beim Anbieter, oder ein neuer Fremdmodell-Lauf wird nötig.
- **Vorschlag:** Annehmen. **Begründung:** Der Maßstab ruht auf dem eingefrorenen Lauf, nicht auf der Verfügbarkeit des Modells; solange das Gold sich ändert, die Dokumente aber byte-gleich bleiben, genügt die kostenlose Neuauswertung.
- **Owner-Entscheid 25.12.2026: annehmen.** Wortlaut des Owners: "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01). Angenommen wird, dass der Maßstab auf dem eingefrorenen Lauf 2 ruht; ein Modellwechsel ist ein eigener Entscheid.

---

## AR-04-06

**Titel:** Stufe C fehlt: echte Scans und echtes Behördenmaterial sind nicht Teil des Maßstabs

- **Threat-ID(s):** T-04-12 (Information Disclosure, bearbeitete Fassung eines ND-Dokuments verbreitet), T-04-13 (Information Disclosure, echte Personendaten aus einer Ratsvorlage), T-04-25 (Repudiation, unvollständiges Konstruktionsgold)
- **Befund:** Der Testsatz trägt echte Struktur aus öffentlichen Dokumenten (Urteile, Bescheide, IFG-Antworten, Ratsvorlagen, Protokolle, Vermerke, Bürgerbriefe) mit Kunstpersonen; Scan-PDF entstehen durch Rendern und Texterkennung, nicht auf einem Gerät. Echte Behördenexporte mit echten Personen, echte Scans mit Schräglauf, Stempel, Unterschrift, Handschrift und Gerätemetadaten sind nicht darin (Herkunftsstufe C bleibt per Regel außerhalb des Repos und ist bisher gar nicht erhoben). Owner-Auflage aus 04-20 Task 1, wörtlich: "Ich möchte dass der Test möglichst mit echten oder realistischen Daten gemacht wird damit es nachher aussagekräftig ist". Owner-Regel vom 28.11.2026: Tests mit echten, öffentlich zugänglichen Behördenunterlagen, nie nur Happy Path.
- **Messwert:** 400 Dokumente (280 Entwicklung, 120 Holdout), 3 Sprachen, 4 Formate, 7 Dokumenttypen, 8 Herkunftsgruppen, alle Zellen besetzt; Gold von zwei Fremdmodellen gegengeprüft (2231 von 2232 verorteten Gold-Stellen nennt mindestens ein Modell). An echten Scans und echtem Behördenmaterial: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `test_ci_corpus_budget.py::test_no_file_of_stage_c_is_checked_in`, Herkunftsfelder `derivative_may_be_published`, `personal_data`, `public` je Zeile in `ci/corpus/local_manifest.json`.
- **Wirksame Gegenmaßnahmen:** Echtstruktur statt erfundener Vorlagen, Fallen (Grundsatz A) gegen Überschwärzung, Kunstpersonen mit belegter Namensherkunft, Fremdmodell-Gegenprobe und Owner-Stichprobe.
- **Restwirkung:** Eine Leckrate am Testsatz ist eine Aussage über diese Struktur mit Kunstpersonen. Fehler, die nur an echten Layouts, echten Scans oder echten Namen auftreten (Stempel über Text, Handschrift, Namen mit Adelsprädikat in echter Satzstellung), zeigt der Maßstab nicht.
- **Bedingung für Neubewertung:** Beginn von Phase 12 (Scans) und spätestens der große Volltest vor dem Store-Release (Phase 15); seit dem 25.12.2026 ist die bestandene Messung mit echtem Material ein hartes Tor des Store-Release.
- **Vorschlag:** Annehmen bis Phase 12; als Pflicht festschreiben, dass vor dem Store-Release eine Stufe-C-Messung läuft: echte öffentliche Behördendateien und echte Scans (zusammen mit dem Kanarienblatt aus AR-04-01), nur lokal, mit Leckrate und Recall je Kategorie, Ziel Leckrate 0. **Begründung:** Die Auflage des Owners verlangt Aussagekraft; für die Phasen 5 bis 8 trägt die Echtstruktur mit Kunstpersonen, für ein Release an Behörden nicht.
- **Owner-Entscheid 25.12.2026: annehmen, nur bis zum harten Release-Tor.** Zwei Antworten des Owners am 25.12.2026, wörtlich: (1) "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01); (2) "Ja" auf die Nachschärfung der Hauptsitzung "Soll ich AR-04-06 so als hartes Release-Tor festschreiben lassen?". Angenommen wird das Fehlen der Stufe C nur bis zu diesem Tor: **kein Store-Release ohne bestandene lokale Messung mit echtem Material** (echte Scans und echte, öffentlich zugängliche Behördendateien, Owner-Regel vom 28.11.2026), Leckrate 0, im Repo nur als Zählung. Das Tor steht als Erfolgskriterium in Phase 15 von `ROADMAP.md` und als Bezug bei REL-05 in `REQUIREMENTS.md` (Store-Release, misst am Maßstab aus REL-01). Die Messung läuft frühestens mit Phase 12 an; das Material wird in diesem Plan nicht berührt.

---

## AR-04-07

**Titel:** Kosten der Fremdmodell-Messung

- **Threat-ID(s):** T-04-47 (Repudiation, stilles Abschneiden als kurzes Ergebnis verwertet; der abgebrochene Lauf 1 war genau das und ist als Fehlschlag gezählt)
- **Befund:** Geschätzt waren am 07.11.2026 rund 8 bis 11 $ je Durchlauf, im Plan rund 7,20 $, in der Task-1-Vorlage 5,82 $. Gemessen kostete der vollständige Lauf 2 aus der usage 6,043882 $, mit Aufschlag 6,346076 $ (gerundet 6,35 $). Mit Probe und abgebrochenem Lauf 1 zusammen 18,54 $ von 30 $ Obergrenze des Owners (24.12.2026). Statt drei Läufen gab es genau einen vollständigen (Weg C).
- **Messwert:** 6,35 $ je vollständigem Durchlauf über 120 Dokumente und 240 Aufrufe; verbraucht 18,54 $, Rest 11,46 $; Neuauswertung 04-27: 0 $.
- **Belege (Tests):** Kostenbremse `max_usd` in `ci/annotate/ask_models.py` mit Tests in `test_ci_annotate.py`; Kosten aus der usage in `test_remerge.py`.
- **Wirksame Gegenmaßnahmen:** harte Kostenbremse im Lauf, Probe vor jedem bezahlten Lauf, Owner-Checkpoint, Obergrenze 30 $ für die ganze Messung.
- **Restwirkung:** Ein weiterer vollständiger Lauf passt in den Rest (rund 6,35 $ plus Probe), ein zweiter nicht ohne neue Freigabe; Denk-Token der Ausgabeseite schwanken und machen jede Schätzung ohne Probe unsicher.
- **Bedingung für Neubewertung:** jeder neue bezahlte Lauf, ein Preiswechsel eines Anbieters oder ein Modellwechsel (AR-04-05).
- **Vorschlag:** Annehmen. **Begründung:** Gemessen billiger als geschätzt, und jede weitere Ausgabe hängt ohnehin an einem eigenen Owner-Entscheid.
- **Owner-Entscheid 25.12.2026: annehmen.** Wortlaut des Owners: "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01). Angenommen werden 18,54 $ von 30 $ für die ganze Messung; jeder weitere bezahlte Lauf braucht einen eigenen Owner-Entscheid mit Probe und Kostenbremse.

---

## AR-04-08

**Titel:** Z07 (beschnittenes Bild) ist gebaut und belegbar, steht aber in keinem Manifest-Bruchstück

- **Threat-ID(s):** T-04-05 (Repudiation, stillschweigend fehlende Leckklasse), T-04-56 (Repudiation, Phase gilt als fertig, obwohl eine Leckklasse fehlt)
- **Befund:** Der strenge Manifestlauf am 25.12.2026 auf `0a7c8e4` meldet `entries=29 findings=0 open=1`, offen allein `docx_cropped_image (Z07, stage B, plan 04-11)`. Die Datei ist mit Word gebaut (18.12.2026), eingefroren und gepinnt (24920 Byte, sha256 `d6f4fff5...39df`, `HELD_BACK_PINS`). Der Eintrag wurde zurückgehalten, weil der Nachweiskanal `embedded_image_ocr` mit `deu+eng` eine Leseengine braucht und die Zahlen eines Eintrags auf der gepinnten Engine des Testabbilds ruhen sollen (04-11, Kommentar zu `22f5357` in `python.yml`); der Plan 04-18, dem der Eintrag zugeordnet war, hat ihn nicht geschrieben. Folge für Phase 5: der Mutationstest liest seine Klassen aus den Bruchstücken, Z07 wäre dort unsichtbar.
- **Messwert:** Im Runner mit Engine (Python gates 51741747545, Ubuntu-Tesseract mit deu und eng, ungepinnt): die volle Klassenzusicherung grün (jeder Slot gefunden, nichts fehlt, keine Verweigerung). Lokal am 25.12.2026 mit Tesseract 5.4.0 und deu/eng: derselbe Test grün, eigener `probe`-Aufruf `found 1 von 1`, `missing 0`, 0 Verweigerungen; ohne Engine im Suchpfad `found 0`, `missing 1`, 1 Verweigerung (Gegenprobe). Mit der gepinnten Engine (Tesseract 5.5.0 im Container): Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `test_zoo_stage_b.py::test_every_held_back_file_still_has_the_reason_that_holds_it_back` (verlangt je Umgebung entweder die benannte Verweigerung oder den vollen Beleg), `test_zoo_stage_b.py::test_every_held_back_file_is_pinned_here_too`, neu `test_zoo_manifest.py::test_the_strict_run_of_the_real_zoo_names_only_what_the_owner_holds_open` (rot bei jeder weiteren offenen Klasse) mit Positivkontrolle `test_a_gap_torn_open_again_turns_the_phase_gate_red`.
- **Wirksame Gegenmaßnahmen:** Die Lücke ist benannt, gepinnt, je Lauf nachgemessen und im Phasentor als einzige erlaubte offene Klasse festgeschrieben; eine zweite offene Klasse wird rot.
- **Restwirkung:** Solange der Eintrag fehlt, prüft ein Werkzeug, das aus dem Manifest liest (Phase 5), die Klasse "beschnittene Bilder" nicht. Der Klassenbeleg selbst ist vorhanden.
- **Bedingung für Neubewertung:** Der Eintrag wird geschrieben (dann verlässt Z07 `OPEN_WITH_OWNER_DECISION` im selben Commit), oder Phase 5 beginnt.
- **Vorschlag:** Kein dauerhaftes Annehmen, sondern ein kleiner Folgeplan vor Phase 5: Containerfall mit der gepinnten Engine messen, Eintrag in `manifest.stage_b.json` schreiben, die Eintragstests behandeln eine fehlende Engine wie den heutigen Haltefall (benannte Verweigerung statt rot), danach ist der strenge Lauf ohne offene Klasse (Exit 0). Phase 4 darf bis dahin mit diesem einen benannten Punkt schließen. **Begründung:** Der Beleg ist im Runner und lokal schon grün, es fehlt nur die Form; Phase 5 muss Recall 100 % je Leckklasse zeigen und braucht Z07 dafür im Manifest.
- **Owner-Entscheid 25.12.2026: nicht annehmen, Folgeplan vor Phase 5.** Wortlaut des Owners: "Ok", als gemeinsame Antwort auf die Sammelvorlage (siehe AR-04-01). Z07 bekommt seinen Eintrag in einem kleinen Folgeplan vor Phase 5 (Containerfall mit der gepinnten Engine, Eintrag in `manifest.stage_b.json`, Eintragstests mit benannter Verweigerung statt rot, wo keine Engine steht); Phase 4 schließt mit diesem benannten Punkt (FP-2 in `04-GATE.md`). Bis dahin hält `OPEN_WITH_OWNER_DECISION` in `test_zoo_manifest.py` Z07 als einzige erlaubte offene Klasse.
- **Nachtrag 26.12.2026: erledigt durch 04-37 und 04-38, der Runner-Beleg folgt mit 04-39.** Die Zeilen darüber bleiben als Stand vom 25.12.2026 stehen.
  - **Befund A (04-37):** Die Datei vom 18.12.2026 zeigte ihre Klasse nicht. Der Zuschnitt lag bei 19,433 statt 45 Prozent, die Schnittlinie bei Bildzeile 338,38, und die Markerzeile stand mit 28,4 ihrer 35 Zeilen im sichtbaren Teil. Neu gebaut mit Word 16.0.20625.20254: Zuschnitt 45 Prozent, Schnittlinie bei Zeile 231, 79 Zeilen Abstand zur Markerzeile.
  - **Befund B (04-37):** 23 fremde Autorfelder in 11 Dateien unter `ci/zoo/files/`, davon 2 in Z07. In der neuen Datei sind beide neutral; die übrigen Dateien gehören zu 04-41.
  - **Owner-Entscheid aus 04-37 Task 1 (25.12.2026):** Frage der Hauptsitzung "Nimmst du die Empfehlung so an: Fassung 3 freigeben, A1 und B1?", Antwort des Owners wörtlich "ja". A1 ist der Neubau von Z07, B1 der eigene Folgeplan 04-41 für die übrigen Dateien.
  - **Messwert mit der gepinnten Engine** (`z07_container_lokal` in `04-MEASUREMENTS.json`, Testabbild, amd64, Tesseract 5.5.0): stored_exact true, probe_found 1, probe_missing 0, probe_refused 0, cropped_exact false, cropped_fuzzy false, cropped_top_text true, control_found true. arm64 ist nicht gemessen, das leistet 04-39 am Runner.
  - **Eintrag:** Commit `aab5461`, sha256 `ad4194ee6e2fbebe4dfea5a2dd34bb56dd005f66c482f3501d92b7e4cf2b4552`, 24924 Byte. Im selben Commit ist `OPEN_WITH_OWNER_DECISION` leer geworden und der Haltepin entfallen.
  - **Strenger Lauf:** `ZOO-MANIFEST entries=30 findings=0 open=0 strict=ja`, Exit 0.
  - **Eintragstests:** `backend/tests/zoo_engine.py` (Commit `f1d9944`). Ohne Engine im Suchpfad 389 Fälle grün mit der Warnung `EngineRefusal` an den drei Z07-Fällen, keiner davon übersprungen; mit `PII_OCR_REQUIRED=1` ohne Engine genau diese drei rot; mit lokaler Engine (Tesseract 5.4.0, deu und eng) alle grün ohne Warnung.
  - **Runner-Beleg (04-39, SHA a322839, Lauf 51937114080):** amd64 (Job 160579082522) und arm64 (Job 160579082222) mit Tesseract 5.5.0 und gleichen Werten: stored_exact true, probe_found 1, probe_missing 0, probe_refused 0, cropped_exact false, cropped_fuzzy false, cropped_top_text true, control_found true. Damit ist auch arm64 gemessen.
  - **Restwirkung:** Auf einem Rechner ohne Engine ist Z07 nicht belegt, sondern benannt verweigert. Den Beleg tragen der Testschritt von `python.yml` und der Container, dort ist eine Verweigerung rot.

---

## AR-04-09

**Titel:** Klarname des Owners in Autorfeldern eingefrorener Dateien und in der Git-Historie

- **Threat-ID(s):** T-04-118 (Information Disclosure, Klarname im aktuellen öffentlichen Stand), T-04-124 (Information Disclosure, Digestdatei des Wächters), T-04-125 (Information Disclosure, alte Dateien in der Historie und Nachname in der Commit-Adresse)
- **Befund:** Word hatte beim Bau am 18.12.2026 den Namen des Office-Kontos in die Autorfelder geschrieben. Die Nachmessung am 26.12.2026 fand die volle Form in 10 Dateien unter `ci/zoo/files/` mit zusammen 21 Vorkommen (Paketeigenschaften, eine eingebettete Arbeitsmappe, Info und XMP zweier PDF), dazu die Kurzform in 2 Prosazitaten und in 11 Urheberzeilen unter `php/`. Der Kontoordner des Windows-Kontos stand in keiner Datei des Zoos.
- **Messwert nach dem Neubau (26.12.2026, Word 16.0.20625.20254):** 948 verfolgte Dateien, 28 Container geöffnet, 0 Fundstellen, 11 Ausnahmen. Jede der acht Klassen zeigt jeden Marker in denselben Teilen und gleich oft wie vorher, `missing` und `refused` leer. Werte je Datei in `04-MEASUREMENTS.json`, Abschnitt `autorname_0441`.
- **Belege (Tests):** `backend/tests/test_zoo_person_fields.py` (Positivliste der Personenfelder über alle elf Word-Dateien), `backend/tests/test_zoo_acrobat.py` (dieselbe Frage über alle sechs Dateien der Acrobat-Runden, jede Revision, je Datei vier Lockvögel), `backend/tests/test_owner_name_guard.py` (89 Fälle, darunter Lockvögel je Kodierung und Behälter), `backend/tests/test_zoo_stage_b.py`. Eine zweite Suche mit git grep, unzip, iconv und pikepdf findet ebenfalls 0 Stellen; 6 von 6 gepflanzten Kopien findet sie.
- **Wirksame Gegenmaßnahmen:** Der Erzeuger setzt die neutrale Identität für jede Klasse, verweigert den Bau, wenn sie nicht wirkt, und stellt das Office-Profil danach zurück. Der Wächter `ci/owner_name_guard.py` läuft als Test in jedem Lauf von `python.yml` und kennt den Namen nur als gesalzene Digests.
- **Restwirkung:**
  1. **Historie (T-04-125, B1):** Die alten Dateien, die zwei Prosazitate und die Spendenlinks stehen weiter in der Git-Historie und sind dort öffentlich abrufbar.
  2. **Adresse:** Der Nachname steht in der Adresse, mit der die Commits gemacht werden (T-04-125; das folgt aus der Commit-Regel in CLAUDE.md, B1 nennt nur die Historie). Dieselbe Adresse steht außerdem in 58 verfolgten Dateien (`CLAUDE.md` und Dateien unter `.planning/`). Vom Owner am 26.12.2026 angenommen.
  3. **Digestdatei (T-04-124):** Salz und Digests sind öffentlich; mit einem Wörterbuch lässt sich der Name daraus zurückrechnen. Sie verhindern den Klartext, sie sind kein Geheimnis. Vom Owner am 26.12.2026 angenommen.
  4. Die Kurzform steht nach Entscheid C1 weiter in den elf Urheberzeilen.
  5. **Spendenlinks, entfernt am 26.12.2026:** Beide `info.xml` trugen den Namen ohne Trenner als Kontonamen. Das Element ist weg, ein Test in `test_store_metadata.py` hält es draußen; die alte Fassung bleibt in der Historie (Punkt 1).
  6. **Grenzen des Wächters:** Er sieht keinen Namen, der ohne Trenner geschrieben ist, in Bildpunkten steht, in Glyphennummern oder durch Kerning zerlegt ist, in PDF-Filtern außer Flate oder in JSON- oder URL-Maskierung. Archive, die er nicht öffnet, und Reste außerhalb eines ZIP-Verzeichnisses meldet er als Fundstelle; Ausnahmen sind lz4 und eine PDF als Anhang einer PDF (`deferred-items.md`, heute ohne Wirkung). Am Runner fehlt die Namensdatei, dort steht die Warnung `OwnerNameRefusal` statt des Klarnamen-Abgleichs.
  7. **rsid:** Zwei Kennungen der Word-Bearbeitungssitzung (`w:rsid` in `word/settings.xml`) sind in allen acht ersetzten DOCX gleich, in der alten und in der neuen Fassung, und stehen auch in Z07. Vermutlich kommen sie aus der `Normal.dotm` des Erzeugerrechners (nicht geprüft). Sie nennen niemanden, machen aber Dateien desselben Rechners einander zuordenbar. Vom Owner am 26.12.2026 angenommen.
- **Bedingung für Neubewertung:** Der Owner will den Namen auch aus der Historie oder den Urheberzeilen nehmen, eine neue Datei kommt aus einem Office-Programm in den Baum, oder das Repo zieht um.
- **Owner-Entscheid B1, 25.12.2026:** Frage der Hauptsitzung "Nimmst du die Empfehlung so an: Fassung 3 freigeben, A1 und B1?", Antwort des Owners wörtlich "ja". B1 ist der Neubau der übrigen Dateien in einem eigenen Plan; die Historie wird nicht umgeschrieben.
- **Owner-Entscheid C1, 25.12.2026:** Frage der Hauptsitzung "Nimmst du C1 (Urheberzeilen bleiben, Prosazitate werden ersetzt, Wächter mit Ausnahme nur für SPDX)?", Antwort des Owners wörtlich "empfehlung übernehmen".
- **Owner-Entscheid Spendenlinks, 26.12.2026:** wörtlich "Spendelink können raus da kommt nichts dabei raus".
- **Owner-Entscheid zu den Punkten 2, 3 und 7, 26.12.2026: annehmen.** Frage der Hauptsitzung "Darf ich genau den Commit `dad37b5861e643e512d2b958dd0bcf737a164c91` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen, und nimmst du die drei Restrisiken so an?", Antwort des Owners wörtlich "Ja". Es ist eine gemeinsame Antwort auf Push und Restrisiken. Genannt waren in der Frage: die öffentlichen Prüfsummen des Namens, die Commit-Adresse mit Nachnamen in 58 Dateien und die zwei Word-Kennungen (rsid), an denen Dateien desselben Rechners erkennbar sein können.
- **Runner-Beleg, erster Teil (SHA dad37b5):** `python.yml` Lauf 51963469032: 5241 passed, 19 skipped, 301 deselected, Warnung `OwnerNameRefusal` steht im Bericht, der Wächter mit Namensdatei findet im Protokoll nichts.
- **Runner-Beleg, zweiter Teil (SHA dad37b5, `sandbox.yml` Lauf 51963469072, Versuch 1):** amd64 (Job 160661797171): 298 passed; arm64 (Job 160661797656): 297 passed, 1 skipped (`test_container_soffice_risk.py:121`, nur für amd64 bestimmt). Auf beiden `ZOO-MANIFEST entries=30 findings=0` und Schrittausgaben `hits=0`. Der Wächter mit Namensdatei findet in den Protokollen aller sieben Läufe nichts.

---

Die Einträge AR-04-10 bis AR-04-13 sind am 30.12.2026 aus `04-SECURITY.md` nachgetragen, die Belege stehen dort in der Zeile der Threat-ID.

## AR-04-10

**Titel:** Zwischendaten nach entzogener Freigabe oder gelöschtem Nutzer

- **Threat-ID(s):** T-04-145 (Information Disclosure, low)
- **Restwirkung:** Wird eine Freigabe entzogen oder verlassen, bleiben die Zwischendaten bis zur Frist von 14 Tagen nach der letzten Änderung liegen. Dasselbe gilt für Aufträge eines gelöschten Nutzers auf Dateien anderer.
- **Gegenmaßnahmen:** Die Prüfseite prüft das Leserecht bei jedem Aufruf. Verschwindet die Datei selbst, enden die Aufträge mit dem nächsten stündlichen Lauf des CleanupJob, sofern cron läuft.
- **Bedingung für Neubewertung:** Die Frist ändert sich, oder der Zugriff auf Zwischendaten bekommt einen weiteren Weg.
- **Owner-Entscheid, 26.12.2026:** wörtlich "Ja" auf "Setzen wir alle sieben Punkte wie empfohlen um?".

---

## AR-04-11

**Titel:** Reste nach Absturz oder Fehlschlag

- **Threat-ID(s):** T-04-137, T-04-153, T-04-155 (Information Disclosure, low), T-04-154 (Tampering, low)
- **Restwirkung:** Einzelne Wörter einer Fehlerausgabe können im Protokoll des Backends stehen, eine halbe Kopie im Ordner des Nutzers bleiben, eine fertige Kopie über 8 MB im Temp-Ordner des Webservers. Bei abgeschalteter Dateisperre des Servers bleibt beim Überschreiben eine kleine Lücke.
- **Gegenmaßnahmen:** Pfade, Adressen und Zitate werden im Protokoll ersetzt, höchstens 12 Zeilen zu 160 Zeichen. Die App löscht nichts ohne Herkunftsbeweis und prüft direkt vor dem Schreiben noch einmal.
- **Bedingung für Neubewertung:** Ein neues Kindprogramm schreibt Inhalte in seine Fehlerausgabe, oder der Schreibweg der Kopie ändert sich.
- **Owner-Entscheid, 27.12.2026:** einzeln vorgelegt, wörtlich "Ok".

---

## AR-04-12

**Titel:** Andere vom Admin installierte ExApps handeln im Namen der Nutzer

- **Threat-ID(s):** T-04-160 (Elevation of Privilege, medium)
- **Restwirkung:** Eine andere vom Admin installierte ExApp darf laut Bauart von AppAPI im Namen von Nutzern oder als Admin handeln und erreicht so auch Prüfbilder und fertige Kopien im Backend. Gemessen ist das Lesen über WebDAV, der Weg zum Backend ist nur gelesen.
- **Gegenmaßnahmen:** Keine in der App, die Ursache liegt außerhalb.
- **Bedingung für Neubewertung:** AppAPI trennt die Rechte der ExApps voneinander.
- **Owner-Entscheid, 27.12.2026:** einzeln vorgelegt, wörtlich "Ok".

---

## AR-04-13

**Titel:** Sitzungsdateien durch Anfragen des Backends

- **Threat-ID(s):** T-04-161 (Denial of Service, low)
- **Restwirkung:** Jede Anfrage des Backends legt eine Sitzungsdatei an, gerechnet höchstens 8640 am Tag im Leerlauf, je höchstens 580 Byte. Gemessen: 20 Abrufe, 20 Dateien.
- **Gegenmaßnahmen:** Das Aufräumen leistet die Bereinigung von PHP.
- **Bedingung für Neubewertung:** Das Backend fragt öfter, oder ein Server ohne Bereinigung wird gemeldet.
- **Owner-Entscheid, 27.12.2026:** einzeln vorgelegt, wörtlich "Ok".

---

## AR-04-14

**Titel:** Niedrige Reste der Störungsanzeige

- **Threat-ID(s):** T-04-164 (Repudiation, medium, behoben mit niedrigem Rest)
- **Restwirkung:** Die Admin-Seite kann grün bleiben, wenn dauerhaft nur einzelne Aufträge oder Meldungen verloren gehen (N-06, N-10), der Runner in einem Auftrag hängt (N-08) oder dauerhaft Speicher fehlt (N-09). Ist die Rückmeldung stundenlang gestört, kann ein über 45 Tage alter Arbeitsordner gelöscht werden, obwohl sein Auftrag noch wartet (N-11). Der Auftrag endet dann mit einem Fehler, das Original bleibt unberührt.
- **Nicht enthalten:** N-13 bis N-18 aus den Nachprüfungen vom 30.12.2026. Sie stehen in AR-04-15.
- **Bedingung für Neubewertung:** Die Anzeige sperrt neue Prüfungen nicht mehr, oder ein Admin meldet eine unbemerkte Störung.
- **Owner-Entscheid, 30.12.2026:** Frage der Hauptsitzung "Darf ich genau den Commit `6e3b4ab722ac1886cff0524edf67097195a514c5` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen, und nimmst du die niedrigen Reste N-06 und N-08 bis N-11 so an?", Antwort wörtlich "Ja". Es ist eine gemeinsame Antwort auf Push und Restrisiken.

---

## AR-04-15

**Titel:** Weitere niedrige Reste der Störungsanzeige und des Dateiabrufs

- **Threat-ID(s):** T-04-164 (Repudiation, medium) und T-04-165 (Denial of Service, medium), beide behoben mit niedrigem Rest
- **Restwirkung:**
  1. **Anzeige bleibt grün:** wenn nur ein Nutzer (N-17) oder nur ein Auftrag (N-15) betroffen ist oder Nextcloud selbst beim Dateiabruf 500 oder 503 meldet (N-14). Die Aufträge enden sichtbar mit einem Fehler.
  2. **Anzeige wird falsch rot:** etwa 200 s lang, wenn Nextcloud je Lebenszeichen über 20 s braucht (N-13).
  3. **Gemeinsamer hängender Speicher:** Prüfen zwei Nutzer Dateien von dort, sind neue Prüfungen für alle gesperrt, bis 15 Minuten nach dem letzten Verlust (N-18). Bei freier Selbstregistrierung wiegt das mittel.
  4. **Ausgabegröße:** Der Container prüft sie nicht, die PHP-App nimmt höchstens 32 MiB (N-16).
- **Bedingung für Neubewertung:** Vor der echten Schwärzung muss N-16 behoben sein. N-17 und N-18 entfallen, wenn die Anzeige neue Prüfungen nicht mehr sperrt (`deferred-items.md`).
- **Owner-Entscheid, 30.12.2026:** Frage der Hauptsitzung "Darf ich genau den Commit `148d467ae690dee7e816f66f0971ad60e2d435e8` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen, und nimmst du die niedrigen Reste N-13 bis N-18 so an?", Antwort wörtlich "Ja". Es ist eine gemeinsame Antwort auf Push und Restrisiken.
