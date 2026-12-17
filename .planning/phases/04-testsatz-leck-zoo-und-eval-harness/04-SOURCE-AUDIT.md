# Phase 4: Abdeckung der Quellen durch die Plaene

Stand: 17.12.2026, erstellt beim Planen, nach der Planpruefung ergaenzt (23 Plaene, 11 Wellen). Vier Quellarten: ROADMAP-Ziel und Erfolgskriterien (GOAL), Anforderungen (REQ), Recherche (RESEARCH), Owner-Entscheide und offene Fragen aus dem CONTEXT (CONTEXT). Jede Zeile ist einem Plan zugeordnet; keine Zeile ist offen.

## GOAL: Erfolgskriterien aus ROADMAP "### Phase 4"

| Nr | Inhalt | Plaene |
|----|--------|--------|
| 1 | Leck-Zoo je Leckklasse mit Kanarienwerten, erzeugt mit fremden Werkzeugen | 04-02 (Vertrag), 04-07 (Nachweis), 04-10 (LibreOffice, qpdf), 04-11 (Word), 04-13 (Signatur), 04-14 (MRC-Ersatz), 04-15 (Acrobat), 04-21 (Vollstaendigkeitstor) |
| 2 | Positivkontrollen Overlay und inkrementell werden als Leck erkannt | 04-13 (beide Pflichttests), 04-15 (Acrobat-Variante, falls JSignPdf nicht anhaengt) |
| 3 | Leckrate, Dokumentanteil, Recall je Kategorie, Format, Dokumenttyp und Namensherkunft; Holdout von anderer Hand, nur zum Gate geoeffnet | 04-03 (Kennzahlen), 04-04 (Namensherkunft), 04-08 (Schichtung, Bericht), **04-22 (Grundlauf ueber ein echtes Korpus mit Berichtsartefakt)**, 04-06 (Tresor), 04-19 (Versiegelung, Gate), 04-17 und 04-20 (Fremdmodelle) |
| 4 | Kleines lizenzfreies CI-Korpus im Repo, grosse Korpora nur lokal mit sha256-Manifest | 04-16 |

## REQ: Anforderungen aus REQUIREMENTS.md

| ID | Inhalt | Plaene |
|----|--------|--------|
| LEAK-04 | Leck-Zoo mit Kanarienwerten je Leckklasse aus fremden Werkzeugen; Mutationstest mit Pruefer-Recall 100 Prozent je Klasse als Release-Gate | 04-01, 04-02, 04-07, 04-10, 04-11, 04-13, 04-14, 04-15, 04-18, 04-21 (die Datengrundlage und die Schnittstelle; der Mutationstest selbst gehoert nach LEAK-01 bis LEAK-03 in Phase 5) |
| REL-01 | Eigener Testsatz mit Leckrate und Dokumentanteil als Hauptkennzahlen, je Kategorie, Format, Dokumenttyp; Recall nach Namensherkunft; Holdout von anderer Hand | 04-03, 04-04, 04-05, 04-06, 04-08, 04-09, 04-12, 04-13, 04-16, 04-17, 04-19, 04-20, 04-21, 04-22, 04-23 |

## RESEARCH: Muster, Pitfalls und Umgebungsbefunde

| Quelle | Inhalt | Plan |
|--------|--------|------|
| Muster 1 | Erzeugermatrix je Leckklasse | 04-02 (Klassentabelle) |
| Muster 2 | Drei Herkunftsstufen, drei Regeln | 04-02, 04-10, 04-11 |
| Muster 3 | Manifest und Herstellungsprotokoll | 04-02, 04-11, 04-15 |
| Muster 4 | Klassennachweis statt Byte-Gleichheit, Rezept-Treue | 04-07, 04-10, 04-11 |
| Muster 5 | Kennzahlen, Schichtung, Wilson, Bootstrap, Schwelle 30, Messebenen E1 und E2 | 04-03, 04-08, 04-13 |
| Muster 6 | Holdout-Tresor: Versiegelung, Schluessel, Hashfestlegung, Oeffnungsregister, Pfad- und Ausgabe-Tor | 04-06, 04-19 |
| Muster 7 | Namensherkunft nach Sprachraum, Quelle je Zeile, schwierige Formen | 04-04, 04-12 |
| Muster 8 | Mutationstest und seine Schnittstelle | 04-02 (mutation-Feld), 04-21 (Festschreibung fuer Phase 5) |
| Muster 9 | Fremdmodell-Lauf als eingefrorenes Artefakt, keine Offsets, Abschneiden als Fehler | 04-17, 04-20 |
| Muster 10 | Echtstruktur plus Kunstpersonen, Gold durch Konstruktion, Fallen | 04-05, 04-09, 04-12 |
| Pitfall 1 | qpdf und pikepdf sind dieselbe Bibliothek | 04-07 (Ablehnung eines einzigen libqpdf-Kanals), 04-10 |
| Pitfall 2 | .gitattributes verstuemmelt Belegdateien | 04-02 |
| Pitfall 3 | Kanarienwert zerfaellt beim Schreiben | 04-07 (split_runs), 04-10, 04-11 |
| Pitfall 4 | Zwei Modelle einig und falsch | 04-17 (Uebereinstimmungsrate mit Warnzeichen), 04-20 (Stichprobe) |
| Pitfall 5 | Oeffentlich heisst nicht personenbezugsfrei | 04-05, 04-09, 04-17 |
| Pitfall 6 | Aenderungsverbot nach Paragraf 62 UrhG und ND-Klauseln | 04-05, 04-09 |
| Pitfall 7 | Vorschaumodell verschwindet | 04-20, 04-21 (AR-04-05) |
| Pitfall 8 | Harness misst die Schwaerzung, nicht die Datei | 04-08 (Ebenenpflicht), 04-13 (Messseite E2) |
| Pitfall 9 | Exakter Abgleich meldet faelschlich sauber | 04-03 (unscharfer Abgleich, Positivkontrolle), 04-13 (Gegenkontrolle) |
| Pitfall 10 | qpdf zerstoert die Klasse, die es belegen soll | 04-02 (normalise false), 04-10 (Sperre im Erzeuger) |
| Pitfall 11 | Kanarienwerte im Lauf-Log | 04-02, 04-06, 04-08, 04-18 |
| Pitfall 12 | CI-Korpus waechst, bis das Repo schwer wird | 04-16 |
| Environment | qpdf und Java fehlen lokal, stehen in trixie bereit | 04-01 (Teststufe) |
| Environment | Annahme A8 (cryptography schon im Baum) widerlegt: Lock kennt es nicht | 04-01 (Pakettor), 04-06 |
| Open Question 1 | Scanner fuer Z09 | 04-14, 04-21 (AR-04-01) |
| Open Question 2 | Acrobat | 04-15 |
| Open Question 3 | Umfang und Teilung des Testsatzes | 04-08 (Festlegung A-04-01), 04-09, 04-12, 04-19 |
| Open Question 4 | Wer haelt den Tresorschluessel | 04-06 (beide Wege offen), 04-19 (Entscheid), 04-23 (Trockenlauf des Gate-Wegs) |
| Open Question 5 | API-Schluessel und Ort des Laufs | 04-19, 04-20 |
| Open Question 6 | Sprachen des Testsatzes | 04-12 (D-04-04, gleich dreisprachig) |
| Open Question 7 | NeuRIS-Nutzungsbedingungen | 04-05 (vor dem Abruf gelesen und zitiert) |
| Namensquelle | Datenlizenz des Perzeptionsdatensatzes offen (A5) | 04-04 (Lizenzbeleg, sonst Wikidata CC0) |

## CONTEXT: Owner-Entscheide, Annahme und offene Frage

| ID | Inhalt | Plan |
|----|--------|------|
| D-04-01 | Z09 ohne Geraet, Ersatzpruefung ueber kuenstlich gebaute Bildebenen, Restrisiko ins Register | 04-14, 04-21 |
| D-04-02 | Acrobat beschaffen, Windows-Runde von Hand mit Herstellungsprotokoll und sha256, vor Phasenabschluss, blockiert nichts | 04-15 |
| D-04-03 | 400 Dokumente, 120 im Holdout | 04-08, 04-09, 04-12, 04-19 |
| D-04-04 | Testsatz gleich dreisprachig fuellen | 04-12 |
| D-04-05 | Zwei Fremdmodelle, Schluessel als Geheimnisse, Lauf im Runner, Antworten eingefroren, nur zur Messung | 04-17, 04-19, 04-20 |
| A-04-01 | 400 gesamt, nach Sprache geschichtet | **bestaetigt** und als Festlegung in 04-08 (240 DE, 80 EN, 80 FR; Entwicklungsteil 168/56/56; Holdout 72/24/24, Achsen nur Sprache mal Format), mit Nachrechnung je Zelle |
| O-04-01 | Schluesselhaltung des Holdouts | **nicht entschieden**: 04-06 baut beide Wege, 04-19 holt den Entscheid; kein Schluessel vorher |

## Nicht abgedeckt, weil ausserhalb dieser Phase

- Eigenes feinjustiertes Modell (V2-01) und jede Nutzung der Modellauszeichnungen als Trainingsdaten (CONTEXT "Deferred").
- Erkennung (DET-01 bis DET-10, Phase 8) und Schwaerzung (Phasen 6 und 7).
- Der Mutationstest selbst und der unabhaengige Leck-Pruefer (Phase 5); Phase 4 liefert Datengrundlage, Klassenliste und Schnittstelle.
- Nachholen der MRC-Klasse mit echtem Geraet, falls eines beschafft wird.
- Glyphen-Normalisierung ohne Rastern (V2-06).
