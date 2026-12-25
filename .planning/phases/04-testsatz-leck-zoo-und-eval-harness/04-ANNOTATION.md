# 04-ANNOTATION: Gegenprobe des Konstruktionsgolds durch zwei Fremdmodelle (Plan 04-20)

Stand: 25.12.2026. Dieser Vermerk trägt nur Zählungen, Prüfsummen und Regeln. Kein Wortlaut des Holdouts, keine Spanne, kein Wert, kein Dokumentname. Die Einzelentscheidungen je Zeile liegen nur lokal beim Owner und sind unten über ihre sha256 festgehalten.

## 1. Laufvermerk

| Feld | Wert |
|---|---|
| Lauf | GitHub Actions `annotate.yml`, Run 51590133236, Umgebung `release-gate` mit Owner-Freigabe |
| Modelle | `gemini-3.1-pro-preview` mit Denkstufe `LOW` (Weg C, Owner 24.12.2026) und `gpt-6.1-sol` (Owner-Entscheid 07.11.2026) |
| Prompt | `ci/annotate/prompts/holdout.v1.txt`, sha256 `d342eb06f9c14c9a469c28780f71d36e83a0ea004aa246d9cceea65082918a4a` |
| Holdout-Archiv | sha256 `ea207833...eea7` (Pin aus Plan 04-19) |
| Umfang | 120 Dokumente, 240 Aufrufe, 0 Wiederholungen, alle Antworten lesbar |
| Kosten | 6,35 $ für diesen Lauf; mit Probe und abgebrochenem ersten Versuch 18,54 $ von 30 $ Obergrenze |
| Eingefroren | `ci/annotate/runs.sha256`: `run.sealed` `db22d94ab3cdc783993f9adc8926ac2cd8cfcad31c76ee88eb693af62cae57d0`, `SHA256SUMS` `74a04031be9eca33e7479d47f3674713d1d2849871f057121ebd72d4be7eafcd` (242 Zeilen) |
| Öffnungen | `.planning/holdout-openings.jsonl`, Zeilen 4 bis 10 (CI-Öffnung des Laufs, zwei lokale Zusammenführungen mit je zwei Zeilen, die Einordnung nach den Grundsätzen A, B, C mit zwei Zeilen) |
| Auswertung | `ci/annotate/merge.py` in der Fassung `3cf310c` (eine Stelle je Gold-Eintrag, wiederholte Nennung an jeder passenden Stelle, Kopien eines Gold-Werts in beiden Modellen gelten als bestätigt); Abgleich exakt (`max_deviations=0`, Owner-Entscheid) |

## 2. Übereinstimmung je Kategorie

Übereinstimmung heißt: Mindestens ein Modell nennt die Gold-Spanne an ihrer Stelle.

| Kategorie | Gold-Nennungen | übereinstimmend | Rate | Stand |
|---|---:|---:|---:|---|
| PERSON | 1359 | 1215 | 89,4 % | belastbar |
| CITY | 356 | 300 | 84,3 % | belastbar |
| PLZ | 350 | 234 | 66,9 % | belastbar |
| IBAN | 240 | 214 | 89,2 % | belastbar |
| STREET | 240 | 206 | 85,8 % | belastbar |
| HOUSE_NUMBER | 238 | 210 | 88,2 % | belastbar |
| DATE_OF_BIRTH | 120 | 117 | 97,5 % | belastbar, Warnzeichen |
| EMAIL | 120 | 117 | 97,5 % | belastbar |
| ID_CARD | 120 | 120 | 100,0 % | belastbar |
| PHONE | 120 | 117 | 97,5 % | belastbar |
| SOCIAL_NUMBER | 120 | 111 | 92,5 % | belastbar |
| TAX_ID | 120 | 119 | 99,2 % | belastbar |

Warnzeichen DATE_OF_BIRTH: Der Spike hat diese Kategorie als schwierig gemessen (Geburtsdaten ohne Kontextwort 13 von 86). Eine Rate nahe 100 % ist hier kein Gütesiegel, weil zwei Modelle derselben Generation dieselbe Lücke teilen können. Die drei Gold-Spannen dieser Kategorie ohne Modelltreffer gehören in die Prüfung von Punkt G-4.

Weitere Zählungen der Zusammenführung:
- bestätigt (Gold und mindestens ein Modell): 1944
- Gold ohne Treffer eines Modells: 197 (PERSON 102, STREET 26, PLZ 26, HOUSE_NUMBER 15, CITY 13, IBAN 3, PHONE 3, DATE_OF_BIRTH 3, EMAIL 3, SOCIAL_NUMBER 2, TAX_ID 1)
- Kandidaten (beide Modelle, nicht im Gold): 1136 Stellen, 509 verschiedene Werte
- Widersprüche (nur ein Modell, nicht im Gold): 423, davon 392 nur `gpt-6.1-sol`, 31 nur `gemini-3.1-pro-preview`

## 3. Owner-Entscheidungen

### 3.1 Grundsätze, 24.12.2026

Vorgelegt hat die Hauptsitzung drei Grundsatzfragen statt 1559 Einzelstellen, mit Empfehlung. Die Antwort des Owners darauf lautete wörtlich: "Ok".

- **A.** Die sechs Fallenarten des Erzeugers (`ci/corpus/synth.py` TRAP_KINDS: Amtsperson mit Titel, Fristdatum, PLZ ohne Anschrift, IBAN mit falscher Prüfsumme, Aktenzeichen, Behördenanschrift) bleiben keine personenbezogenen Daten, auch Amtspersonen mit Titel. Sie gehören nicht ins Gold.
- **B.** Das Gold soll jedes Vorkommen eines Gold-Werts zählen, auch Wiederholungen in Kopfzeilen und Anreden und Werte über einem Zeilenumbruch. Kurze Zahlen wie Hausnummern sucht die Auswertung weiter nur an ihrer einen Stelle.
- **C.** Initialen und Nachnamen allein zählen als personenbezogene Daten, wenn sie zu einer Person im Dokument gehören.

Hinweis der Hauptsitzung, damals ausdrücklich mitgegeben: Die Einordnung ist nicht unabhängig. Die Hauptsitzung hat die Gegenprobe selbst gelesen, nach Mustern und Beispielen, nicht Stelle für Stelle. Deshalb die Stichprobe des Owners in Abschnitt 4.

### 3.2 Einordnung aller 1559 Zeilen nach A, B, C

Jede Kandidaten- und Widerspruchszeile ist genau einer Regel zugeordnet. Die Zuordnung je Zeile liegt nur lokal (`entscheidungen-lauf2.json`, sha256 `5a7246b20d743b9f51eaedcb99c7f6f04d6d3f6045fcdb12a28a29f978f0a34b`).

| Regel | Kandidaten | Widersprüche | Entscheidung |
|---|---:|---:|---|
| A Amtsperson | 418 | 20 | gehört nicht ins Gold |
| A Behördenanschrift | 452 | 67 | gehört nicht ins Gold |
| A IBAN mit falscher Prüfsumme | 97 | 22 | gehört nicht ins Gold |
| A IBAN der Rücklastschrift | 1 | 2 | gehört nicht ins Gold |
| A PLZ ohne Anschrift | 30 | 81 | gehört nicht ins Gold |
| A einzeln geprüft (Behördenanschrift in EN- und FR-Texten) | 65 | 5 | gehört nicht ins Gold |
| B Wiederholung eines Gold-Werts | 0 | 197 | Befund gegen das Konstruktionsgold (G-1) |
| B Wert über einem Zeilenumbruch | 35 | 23 | Befund gegen das Konstruktionsgold (G-2) |
| B Gold-Wert durch die Texterkennung verstümmelt | 37 | 2 | Befund gegen Gold und Lesertext (G-3) |
| C Namensteil oder Initiale | 1 | 4 | Befund gegen das Konstruktionsgold (G-1) |
| **Summe** | **1136** | **423** | |

Ergebnis: Keine der 1559 Zeilen ist eine neue personenbezogene Angabe, die dem Gold als Wert fehlt. Alle Zeilen der Regel A sind Fallen und bestätigen das Gold. Die Zeilen der Regeln B und C sind Gold-Werte an Stellen, die das Gold nicht als eigene Stelle führt. Das ist eine Lücke im Konstruktionsgold, kein falsches Modell.

## 4. Stichprobe des Owners

- Umfang: 60 Gold-Einträge, je drei Fälle je Kategorie (12 Kategorien) und je Namensherkunft (8 Gruppen: de, tr, fr, it, pl, ru_latin, ar_latin, vi), Zufallsstart 20261224.
- Datei nur lokal: `STICHPROBE-LAUF2.md`, sha256 `e42fb2d133dcd0cc923593b0ffc49946a177e2ce37b2abe53ba73326db297774`; Rohdaten `stichprobe-lauf2.json`, sha256 `ad4531dff6f036d4f897b99dc6865f3c282a97bdff5e7c616c19c4330633701d`.
- Modellsicht der 60: beide Modelle 56, nur `gpt-6.1-sol` 3, keines verortet 1.
- Prüffrage je Zeile: Ist der Wert eine echte personenbezogene Angabe der richtigen Kategorie?
- Antwort des Owners am 25.12.2026, wörtlich: "Soweit stimmen alle eintraege".
- Abgleich gegen die Kanarienwerte des Leck-Zoos (Präfix aus `backend/tests/index_markers.py`): In der Stichprobe, in allen 1136 Kandidaten und in allen 423 Widersprüchen kommt der Präfix 0 Mal vor (Zählung über die lokalen Dateien, ohne neue Öffnung). Die vollständige Gold-Liste ist dabei nicht abgedeckt; sie gehört in G-5.

## 5. Befunde gegen das Konstruktionsgold

Jeder Befund ist ein eigener Punkt und keine stille Nachbesserung. Zugeordnet sind alle dem Folgeplan **04-24** (Korrektur des Erzeugers, neues Gold, neues Siegel des Holdouts, neuer Pin), der noch anzulegen ist.

- **G-1 Wiederholungen, Namensteile und Initialen fehlen als eigene Stellen** (Grundsätze B und C; 197 plus 5 Zeilen). Der Erzeuger schreibt eine Person in Kopfzeile, Anrede oder Betreffzeile, das Gold führt aber nur die erste Stelle. Jede weitere Stelle muss geschwärzt werden; eine stehen gebliebene Kopfzeile ist ein Leck. Korrektur: `ci/corpus/synth.py` führt jedes Vorkommen als Gold-Spanne, auch Nachname allein und Initiale, wenn sie zu einer Person des Dokuments gehören.
- **G-2 Werte über einem Zeilenumbruch** (Grundsatz B; 58 Zeilen). Ein Gold-Wert, den der Satz über einen Zeilenumbruch legt, ist im Lesertext nicht als eine Spanne wiederzufinden. Korrektur: Das Gold beschreibt solche Werte so, dass der exakte Abgleich sie findet (mehrteilige Spanne oder Umbruchregel), mit Test.
- **G-3 Texterkennung verstümmelt Sonderzeichen in Gold-Werten** (Grundsatz B; 39 Zeilen). Diakritika in Namen kommen im Lesertext verändert an. Das ist zugleich ein Befund gegen die Eval: Eine Schwärzung nach dem Lesertext trifft den Originalwert nicht. Korrektur in 04-24 zu klären: ob das Gold den Lesertext oder den Originaltext misst, und ein Test je betroffener Schrift.
- **G-4 Gold ohne Modelltreffer** (197 Spannen, davon 102 PERSON). Nach der Korrektur der Auswertung sind die Scheinlücken weg. Der Rest ist nicht einzeln geprüft und gehört in die Prüfung des neuen Golds, ausdrücklich mit den drei DATE_OF_BIRTH-Fällen.
- **G-5 Kanarienabgleich über das ganze Gold**. Mit der Öffnung für das neue Gold einmal zählen, dass kein Gold-Wert und keine Modellantwort einen Kanarienwert des Leck-Zoos trägt.

Beobachtungen ohne eigenen Punkt: `gemini-3.1-pro-preview` übersieht Wiederholungen weitgehend (392 der 423 Widersprüche kommen nur von `gpt-6.1-sol`). Beide Modelle laufen in die Fallen der Regel A; das bestätigt, dass die Fallen tragen.

## 6. Abnahme nach Plan 04-20 Task 3

- Jede Konfliktzeile hat eine Entscheidung mit Datum: über die Grundsätze A, B, C vom 24.12.2026 und die lokale Zuordnung je Zeile (Abschnitt 3.2).
- Stichprobe mit mindestens drei Fällen je Kategorie und je Namensherkunft: 60 Fälle, vom Owner am 25.12.2026 bestätigt.
- Befunde gegen das Konstruktionsgold als eigene Punkte G-1 bis G-5, zugeordnet dem Folgeplan 04-24.
