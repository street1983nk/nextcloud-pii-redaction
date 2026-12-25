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

## 7. Neuauswertung mit dem Gold der Form 2 (Pläne 04-24 bis 04-27)

Stand: 25.12.2026. Nachtrag, Abschnitte 1 bis 6 bleiben wie sie sind. Wie oben nur Zählungen, Prüfsummen und Regeln; kein Wortlaut des Holdouts, keine Spanne, kein Dokumentname. Die Zahlen stehen vollständig in `04-MEASUREMENTS.json`, Abschnitt `neuauswertung_lauf2`.

### 7.1 Was neu ausgewertet wurde

| Feld | Wert |
|---|---|
| Zuordnung aus Abschnitt 5 | Der dort genannte "Folgeplan 04-24" wurde aufgeteilt: 04-24 Erzeuger mit Folgestellen und Umbruchform, 04-25 Leseform nach D-04-06 und Gold-Nachzug, 04-26 neues Siegel, 04-27 diese Neuauswertung, 04-28 Beleg des neuen Pins am Runner |
| Holdout-Archiv | neuer Pin `f0e9f00b...6ab8` (Plan 04-26), vorher `ea207833...eea7` |
| Goldzeilen alt und neu | 2160 Einträge der Form 1 (3120 Zeilen mit Fallen), jetzt 2235 Einträge der Form 2 (3195 Zeilen); 2232 verortet, 3 unverortet; 960 Fallenzonen |
| Antworten | dieselben eingefrorenen Antworten von Lauf 2: `run.sealed` `db22d94a...57d0` und `SHA256SUMS` `74a04031...afcd` gegen `ci/annotate/runs.sha256` gewogen, 243 Dateien gegen ihr SHA256SUMS geprüft |
| Dokumentbindung | 120 von 120: jedes Dokument des neuen Archivs trägt den sha256, den Lauf 2 vor dem Versand geprüft hat |
| Werkzeug | `ci/annotate/remerge.py` (Commit `e48b4ec`), Wiedergabe über `ask_models.replay` mit dem Leser des Erzeugers, kein Modellaufruf |
| Öffnungen | Registerzeilen 13 (Archiv) und 14 (Laufordner), vom Owner selbst gefahren, Exit 0 |
| Protokoll | sha256 `705e362f...0e64`, nur Zahlen, Kategorienamen und sha256 |
| Lokale Vorlagen | Bericht `b809ee4e...5fcb`, Vorlage mit Wortlaut `fbe57980...0166`, Prüfliste `05c8be6a...9b58`, lesbare Prüfliste `PRUEFUNG-04-27.md` `2fa56a25...dc78d`; alle nur beim Owner |
| Kosten | 0 $ in diesem Plan, Restbudget unverändert 11,46 $ von 30 $ |

### 7.2 Nachtrag zu zwei Bezeichnungen in Abschnitt 2 und 5

- **Abschnitt 2** überschreibt die Tabelle mit "Übereinstimmung heißt: Mindestens ein Modell nennt die Gold-Spanne an ihrer Stelle". Das trifft die Zahlen nicht. Die Tabelle kommt aus `merge.agreement_of` und misst die beiden Modelle gegeneinander: Gold-Nennungen sind die Stellen, die mindestens ein Modell nennt, übereinstimmend die, die beide in derselben Kategorie nennen. Das Gold geht in diese Zahl nicht ein. Deshalb ist sie in der Neuauswertung Zahl für Zahl gleich geblieben (PERSON 1359 und 1215, PLZ 350 und 234 und so fort), und gerade diese Gleichheit belegt, dass die Wiedergabe dieselben Spannen liefert wie Lauf 2.
- **Abschnitt 5, G-4** nennt die 197 Spannen "Gold ohne Modelltreffer". Nach `merge.py` heißt die Zahl gold_only: Gold-Stellen ohne Bestätigung durch beide Modelle. Eine Stelle, die nur ein Modell nennt, zählt dort mit und steht zugleich als Widerspruch in der Liste; die Weiche für Widersprüche steht vor dem Goldabgleich. In der Neuauswertung sind von 223 gold_only-Stellen 222 von genau einem Modell genannt und 1 von keinem.

### 7.3 Übereinstimmung gegen das Gold je Kategorie

Neu ausgewiesen, aus Bericht und Manifest abgeleitet: wie viele verortete Gold-Stellen beide Modelle bestätigen und wie viele mindestens eines nennt.

| Kategorie | Gold verortet | beide Modelle | mindestens eines | gold_only vorher | gold_only nachher |
|---|---:|---:|---:|---:|---:|
| PERSON | 912 | 791 | 911 | 102 | 121 |
| CITY | 120 | 107 | 120 | 13 | 13 |
| PLZ | 120 | 94 | 120 | 26 | 26 |
| STREET | 120 | 94 | 120 | 26 | 26 |
| HOUSE_NUMBER | 120 | 105 | 120 | 15 | 15 |
| IBAN | 120 | 117 | 120 | 3 | 3 |
| DATE_OF_BIRTH | 120 | 117 | 120 | 3 | 3 |
| EMAIL | 120 | 117 | 120 | 3 | 3 |
| PHONE | 120 | 117 | 120 | 3 | 3 |
| SOCIAL_NUMBER | 120 | 111 | 120 | 2 | 9 |
| TAX_ID | 120 | 119 | 120 | 1 | 1 |
| ID_CARD | 120 | 120 | 120 | 0 | 0 |
| **Summe** | **2232** | **2009** | **2231** | **197** | **223** |

Die Übereinstimmung der Modelle untereinander (Tabelle aus Abschnitt 2) ist unverändert; das Warnzeichen DATE_OF_BIRTH (97,5 %) bleibt.

Weitere Zählungen der Zusammenführung, vorher und nachher:
- bestätigt 1944 und 2012, Kandidaten 1136 und 1068. Die Summe bleibt 3080, das sind die Stellen, an denen beide Modelle dieselbe Kategorie nennen; 68 davon liegen jetzt auf einer Gold-Stelle.
- Widersprüche 423 und 423, alle von nur einem Modell (392 nur `gpt-6.1-sol`, 31 nur `gemini-3.1-pro-preview`). Davon liegen jetzt 227 auf einer Gold-Stelle (vorher nach B und C eingeordnet: 197 + 23 + 2 + 4 = 226), 193 auf einer Fallenzone und 3 auf keiner von beiden.
- Kandidaten nach Art: 985 auf einer Fallenzone, 1 mit einem Gold-Wert an anderer Stelle, 82 auf keiner verorteten Zone und keiner Gold-Stelle.

### 7.4 Stand der Befunde G-1 bis G-5

| Befund | Stand | Zahl |
|---|---|---|
| G-1 Wiederholungen, Namensteile, Initialen | geschlossen | 75 Folgestellen im Holdout-Gold (docx PERSON 30, pdf_scan PERSON 45) und Regel N; 227 Widersprüche liegen jetzt auf einer Gold-Stelle, 68 frühere Kandidaten sind bestätigt; 1 Kandidat trägt noch einen Gold-Wert an anderer Stelle |
| G-2 Werte über einem Zeilenumbruch | geschlossen | Umbruchform im Holdout-Gold: pdf_scan PERSON 20, SOCIAL_NUMBER 12; pdf_text PERSON 19, SOCIAL_NUMBER 12 |
| G-3 Texterkennung verändert Gold-Werte | geschlossen nach D-04-06 Weg a, mit Rest | 23 Leseformen im Holdout-Gold, alle pdf_scan; offen bleiben 3 unverortete Einsetzungen (pdf_scan PERSON, Ursachen fehlt, vergeben, zeichen), siehe 7.5 |
| G-4 Gold ohne Modelltreffer | geschlossen, vom Owner geprüft | 4 Spannen ohne jeden Treffer, alle PERSON: 3 unverortet, 1 ohne erkennbare Ursache; keine DATE_OF_BIRTH-Spanne ohne Treffer, 3 DATE_OF_BIRTH-Stellen nennt je nur ein Modell (2 `gemini-3.1-pro-preview`, 1 `gpt-6.1-sol`) |
| G-5 Kanarienabgleich über das ganze Gold | geschlossen | 0 Treffer von Präfix und Markern des Leck-Zoos in 406 Gold-Werten des CI-Korpus, 10425 des Entwicklungsteils, 4467 des Holdouts und in 6698 und 6968 Antwortwerten der beiden Modelle; Positivkontrolle 1 und 1 |

D-04-06 (Owner 25.12.2026, wörtlich "A") gilt wie in `04-CONTEXT.md`: Das Gold trägt bei einem von der Texterkennung veränderten Wert den eingesetzten Wert und die exakte Lesart; der Abgleich bleibt exakt.

### 7.5 Die 85 Zeilen ohne Gold-Stelle und ohne verortete Falle

82 Kandidaten und 3 Widersprüche berühren weder eine Gold-Stelle noch eine verortete Fallenzone. Eingeordnet aus der lokalen Vorlage, ohne neue Öffnung:
- 79 Amtsträger mit Funktionsbezeichnung (77 Kandidaten in 58 Dokumenten, 2 Widersprüche) und 1 Falle der Rücklastschrift in der Lesart der Texterkennung: Fallen nach Grundsatz A an einer Stelle, für die der Erzeuger keine Zone führt. `reader_marks` gibt nur Gold-Einträgen Folgestellen und eine Leseform; eine Falle bekommt je Einsetzung genau eine Zone, und der Lesertext trägt den Amtsträger öfter, etwa in der Kopfzeile jeder Seite.
- 5 Kandidaten in den 3 Dokumenten mit unverorteter Einsetzung: die Modelle nennen die Gold-Person dort in der Lesart der Texterkennung, das Gold führt für sie keine Stelle.
- Rest, der weder eine Falle noch das Gold berührt: 0. Eine Lücke im Gold ist damit nicht belegt.

Verbesserungspunkt für einen Folgeplan, ohne Freigabehürde: Fallenzonen bekommen dieselben Regeln F1 und F2 und dieselbe Leseform wie das Gold, und die 3 unverorteten Einsetzungen bekommen ihre Leseform. Die Dokumente bleiben dabei byte-gleich, eine weitere Neuauswertung von Lauf 2 kostet nichts.

### 7.6 Owner-Entscheidung zu Plan 04-27 Task 3

Vorgelegt am 25.12.2026: die Tabellen oben, G-4 mit den Fällen einzeln, die DATE_OF_BIRTH-Fälle, die Reste der früheren Regeln B und C, die drei Widersprüche aus 7.5, G-5 mit Positivkontrolle, die Dokumentbindung und die Kosten von Lauf 2 je Format. Die Prüfliste mit Wortlaut lag nur lokal beim Owner.

Antworten des Owners am 25.12.2026, wörtlich und in dieser Reihenfolge:
1. "Ok habe mir die Prüfung angeschaut"
2. auf die Frage, ob die Werte von G-4 echte personenbezogene Angaben sind: "Ja das scheinen echte Namen zu sein"
3. auf die Doppelfrage zu den drei Widersprüchen und den drei DATE_OF_BIRTH-Fällen: "ja"
4. auf die Einzelnachfrage zu den drei Widersprüchen: "ja namen"; die Klärung danach ergab, dass sich diese Antwort auf G-4 bezog
5. nach eigener Ansicht der drei Widersprüche: "da sind 2 naamen und eine iban"
6. auf die Frage, ob Grundsatz A bleibt: "ja"

Einordnung: G-4 ist bestätigt, die DATE_OF_BIRTH-Fälle nur über das Doppel-"ja" der dritten Antwort, Grundsatz A ist bestätigt, die drei Widersprüche sind Fallen. Zu den Resten der früheren Regeln B und C (1 Kandidat) liegt keine ausdrückliche Antwort vor. Das Wort "genügt" hat der Owner nicht benutzt; die Hauptsitzung liest die einzelnen Bestätigungen als Entscheidung "genügt": Die Neuauswertung ohne neuen Aufruf ist die Gegenprobe des neuen Golds, ein bezahlter Lauf entsteht nicht. Der Owner hat Wortlaut aus der lokalen Prüfliste in die Sitzung kopiert; das war keine Öffnung des Tresors und hat keine Registerzeile, die Werte sind erzeugte Kunstdaten ohne echten Personenbezug.
