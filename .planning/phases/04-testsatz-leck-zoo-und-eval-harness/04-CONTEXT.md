# Phase 4: Testsatz, Leck-Zoo und Eval-Harness - Context

**Gathered:** 2026-12-17
**Status:** Ready for planning (eine offene Frage, siehe unten)
**Source:** /gsd:discuss-phase 4 nach der RESEARCH.md vom 17.12.2026

<domain>
## Phase Boundary

Phase 4 liefert den Maßstab, an dem alles Spätere gemessen wird: einen Leck-Zoo mit je einer Datei pro Leckklasse, erzeugt mit fremden Werkzeugen und mit Kanarienwerten versehen, einen eigenen Goldstandard-Testsatz mit verschlossenem Holdout, und einen Harness, der Leckrate und Recall berichtet. Kein Erkennungs-, Schwärzungs- oder Prüfercode entsteht hier.

</domain>

<decisions>
## Implementation Decisions

### MRC-Klasse ohne Scanner (Z09)
- **D-04-01 (Owner 17.12.2026):** Es gibt kein Scangerät. Die Klasse "MRC, getrennte Bild- und Textebenen aus einem Scanner" wird deshalb nicht mit echtem Gerät erzeugt, sondern über künstlich gebaute Bildebenen ersatzgeprüft, und geht ausdrücklich als Restrisiko ins Register der Phase. Der Nachweis dieser einen Klasse ist damit schwächer als bei allen anderen, und das steht so im Risikoregister, nicht nur im Plan.

### Signatur- und Altrevisions-Klasse mit Acrobat
- **D-04-02 (Owner 17.12.2026):** Statt des freien Ersatzes (JSignPdf plus qpdf) wird Acrobat beschafft, damit diese Klasse mit dem Werkzeug entsteht, das Behörden tatsächlich einsetzen. Folge für den Plan: die Erzeugung ist eine Windows-Runde von Hand mit Herstellungsprotokoll und sha256, Owner-Aufgabe, fällig vor Abschluss der Phase; der Rest der Phase läuft davon unabhängig weiter und wird dadurch nicht blockiert.

### Umfang und Teilung des Testsatzes
- **D-04-03 (Owner 17.12.2026):** 400 Dokumente, davon 120 im verschlossenen Holdout (statt der vorgeschlagenen 200/60). Begründung: belastbarere Zahlen je Kategorie, vor allem bei seltenen Kategorien.

### Dreisprachigkeit des Testsatzes
- **D-04-04 (Owner 17.12.2026):** Der Testsatz wird gleich in allen drei Sprachen gefüllt, nicht nur strukturell vorbereitet. Phase 14 (EN/FR auf DE-Niveau) ist damit weitgehend vorbereitet.
- **Annahme A-04-01, vom Planer zu bestätigen oder dem Owner vorzulegen:** Die 400 Dokumente sind die Gesamtzahl und werden nach Sprache geschichtet (Vorschlag 240 DE, 80 EN, 80 FR, Holdout anteilig), nicht 400 je Sprache. 400 je Sprache wären 1200 Dokumente und würden Phase 4 so weit dehnen, dass sie Phase 6 blockiert.

### Fremdmodell-Gegenprobe
- **D-04-05 (Owner 17.12.2026):** Der Owner legt beide API-Konten an und hinterlegt die Schlüssel als Secrets; der Abruf läuft im CI-Runner, damit Anfrage, Prompt und Rohantworten mit sha256 eingefroren und damit reproduzierbar sind. Nur die ausdrücklich öffentlichen Holdout-Dokumente gehen hinaus. Die Auszeichnungen der Fremdmodelle sind Gegenprobe gegen vergessene Spannen, nicht Quelle des Goldstandards, und dienen ausschließlich der Messung (geprüfte Nutzungsbedingungen beider Anbieter).

### Gold bei einer abweichenden Lesart der Texterkennung (G-3)
- **D-04-06 (Owner 25.12.2026, wörtlich: "A"):** Weg a. Das Gold trägt bei einem Wert, den die Texterkennung anders liest, als er eingesetzt wurde, beides: `text` bleibt der eingesetzte Originalwert, `read` ist die exakte Lesart an der vom Rahmen erwarteten Stelle, beim Bau mit dem toleranten Abgleich gefunden und mit der Zahl der Abweichungen vermerkt. Der spätere Abgleich bleibt exakt (max_deviations=0), die Leck-Suche sucht beide Formen und sieht damit auch die Textebene der Scans; die Dokumente bleiben byte-gleich, kein bezahlter Lauf. Umsetzung in Plan 04-25. Ehrlicher Hinweis zur Entstehung: Die Hauptsitzung hat die Frage am 25.12.2026 vor der Messung aus Task 1 und 2 von Plan 04-24 und in Kurzform gestellt (genannt waren die drei Wege, das Beispiel "Büi" statt "Bùi" und die Kosten von Weg c, etwa 1,60 bis 1,90 $ mit Neuplanung von 04-25 bis 04-28; die Zahlen je Kategorie lagen noch nicht vor). Die Messung danach (04-MEASUREMENTS.json, gold_v2_messung) stellt die Wahl nicht in Frage: am Entwicklungsteil 46 Einsetzungen nur tolerant lesbar (PERSON 14, SOCIAL_NUMBER 11, IBAN 8, ID_CARD 6, DATE_OF_BIRTH 4, EMAIL 3) und 9 auch tolerant nicht frei auffindbar (PERSON 6, IBAN 2, HOUSE_NUMBER 1), zusammen 55 gegen 54 der Planer-Messung, alle in pdf_scan; am CI-Korpus 0. Am Holdout zählt 04-ANNOTATION.md 39 Zeilen; dort wurde in 04-24 nicht gemessen.

</decisions>

<open_questions>
## Offen, vor dem Bau des Tresors zu klären

- **O-04-01 (Owner hat die Frage am 17.12.2026 übersprungen, also NICHT entschieden):** Wer hält den Schlüssel des Holdout-Tresors, und wird eine GitHub-Umgebung mit Pflichtfreigabe angelegt, oder bleibt der Schlüssel ausschließlich lokal beim Owner? Davon hängt ab, ob das Release-Gate automatisch mitlaufen kann oder von Hand belegt wird. Der Planer baut die Verschlusstechnik (AESGCM, sha256 des Archivs vorab im Repo, append-only Öffnungsregister, Pfad- und Ausgabe-Gate) so, dass beide Wege offenstehen, und legt die Entscheidung dem Owner vor, bevor ein Schlüssel irgendwo hinterlegt wird.

- **NACHTRAG 23.12.2026, O-04-01 IST ENTSCHIEDEN (Owner 07:35 UTC, wörtlich: "Deine Empfehlungen übernehmen", auf die Vorlage der Hauptsitzung mit den Empfehlungen Weg A und drei Läufe):** (1) Schlüsselhaltung: WEG A, das Geheimnis liegt in einer GitHub-Umgebung mit Pflichtfreigabe durch den Owner. (2) Fremdmodell-Läufe: DREI, Rahmen 21,60 $ (Rechnung aus 04-08: Gemini 3,84 $ plus GPT 3,36 $ je Durchlauf; der Ausgabeteil ist eine Annahme, nach Lauf 1 werden die echten Kosten gegengerechnet, über dem Rahmen wird angehalten). (3) Konten: der Owner legt beide Konten an und hinterlegt die Schlüssel selbst als Geheimnisse der Umgebung (PII_ANNOTATE_GEMINI_KEY, PII_ANNOTATE_OPENAI_KEY), nie im Chat; vor dem ersten Aufruf sind die Nutzungsbedingungen beider Anbieter zu lesen und zu zitieren (D-04-05, Beleg fehlt noch, siehe 04-17-SUMMARY). (4) Name der Umgebung: release-gate (Vorschlag der Vorlage, von der Empfehlungsübernahme umfasst). Task 1 von Plan 04-19 ist damit beantwortet; der Ausführer trägt den Entscheid wörtlich ins 04-19-SUMMARY ein und beginnt direkt mit Task 2.

</open_questions>

<specifics>
## Feststehende Bezugspunkte (aus der Recherche und früheren Entscheiden)

- **Drei Herkunftsstufen des Zoos:** Stufe A (LibreOffice, qpdf) wird in CI auf beiden Architekturen neu gebaut; Stufe B (Word-Klassen wie SmartArt, Diagramm-Cache, Datenbindung, Glossar, Textfeld-Fallback, Kopfzeilen-Varianten) entsteht einmalig unter Windows und wird mit Herstellungsprotokoll und sha256 eingefroren; Stufe C (fremdes Material) kommt nie ins Repo.
- **Kein Byte-Vergleich bei Word-Dateien:** Word schreibt bei jedem Speichern andere rsid, docId und Zeitstempel. Abgesichert wird über einen Klassennachweis (der Marker ist über genau den Kanal der Klasse auffindbar, mit Gegenkontrolle), nicht über den Hash allein.
- **Goldstandard als Echtstruktur mit eingesetzten Kunstpersonen:** veröffentlichte Bundesgerichtsentscheidungen sind bereits anonymisiert, Ratsvorlagen enthalten echte Namen, und Paragraf 5 Absatz 2 UrhG ordnet für sonstige amtliche Werke das Änderungsverbot nach Paragraf 62 an (CC BY-ND des Transparenzportals ebenso). Ins Repo kommt nur Selbstverfasstes oder DL-DE/Zero.
- **Owner-Entscheide vom 07.11.2026 gelten weiter:** eigener Goldstandard statt FAU/ALeKS, zwei fremde Modelle statt Claude, Modell und Version und Prompt festschreiben, nur öffentliche Dokumente an die APIs.
- **Reproduzierbar ist der eingefrorene Lauf**, nicht der erneute Aufruf: seed ist bei Gemini nur best effort.
- **Kleines lizenzfreies CI-Korpus im Repo, große Korpora nur lokal mit sha256-Manifest** (Erfolgskriterium 4).
- **Namensherkunft:** Datenlizenz des Perzeptionsdatensatzes vor Nutzung prüfen, sonst Rückfall auf Wikidata CC0. Das entscheidet der Planer anhand der Lizenz, keine Owner-Frage.

</specifics>

<deferred>
## Deferred / außerhalb dieser Phase

- Eigenes Modell aus den Auszeichnungen trainieren: ausgeschlossen, solange die Nutzungsbedingungen der beiden Anbieter das verbieten (V2-01, eigene rechtliche Klärung oder eigene Auszeichnung nötig).
- Zweite OCR-Maschine, Prüferbau, Schwärzung: Phasen 5 bis 7.
- Nachholen der MRC-Klasse mit echtem Gerät, falls doch eines beschafft wird.

</deferred>

---

*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Context gathered: 2026-12-17 via /gsd:discuss-phase*
