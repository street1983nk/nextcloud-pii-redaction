---
phase: 05-unabhaengiger-leck-pruefer
plan: 05
subsystem: leakcheck
status: complete
tags: [leakcheck, vertraege, urteilsregel, normalisierung, LEAK-01, LEAK-02, LEAK-03, D-05-02, D-05-06, D-05-14]
requires:
  - backend/src/pii_redaction_backend/intake/limits.py (MAX_PAGES)
provides:
  - leakcheck/model.py mit allen Wortlisten und Verträgen der Phase 5
  - verdict_of als einzige Stelle, an der ein Urteil entsteht
  - full_coverage und require_control für 05-13 und 05-14
  - empty_state, structure_met, refuted_points, require_head, require_judge für 05-11 und 05-13
  - to_answer und from_answer als einziger Weg zwischen Vertrag und JSON-Datei
  - leakcheck/normalize.py mit normalize, raw_slice und Offsetkarte
affects:
  - 05-06 bis 05-14, 05-16, 05-18, 05-21 bis 05-23, 05-28, 05-31, 05-34
tech-stack:
  added: []
  patterns:
    - "Eine Basisklasse prüft jeden Feldtyp auch im Speicher, danach die Regeln zwischen den Feldern"
    - "Kein Vertrag hat einen Vorgabewert; ein Test zählt alle Felder aller Klassen auf"
    - "Gegenprobe über alle Bedingungen: jede Regel wird einzeln ausgebaut"
key-files:
  created:
    - backend/src/pii_redaction_backend/leakcheck/__init__.py
    - backend/src/pii_redaction_backend/leakcheck/children/__init__.py
    - backend/src/pii_redaction_backend/leakcheck/model.py
    - backend/src/pii_redaction_backend/leakcheck/normalize.py
    - backend/tests/test_leakcheck_model.py
    - backend/tests/test_leakcheck_normalize.py
  modified: []
key-decisions:
  - "Ruft das Abgleich-Kind eine Kontrolle erfüllt, die ein Kopf widerlegt, ist der Lauf failed; das Kind fragt dafür refuted_points"
  - "Ein gezeichnetes Bild auf einer Leerseite, deren Seitenbild einfarbig ist, macht die Seite blind (strengere Lesart)"
  - "CheckResult trägt den Plan, damit clean nicht aus einem halben Lauf baubar ist"
actuals:
  tokens: 38888
  tasks: 2
  commits: 5
plan_head_before: ada2b3882b9be51f35209798ce7584ae115f5235
plan_head_after: 5d705f0ad24893f49b174aea4fedd0f4733d9270
metrics:
  completed: 2026-12-31
  tasks: 2 von 2
---

# Phase 5 Plan 05: Modell, Wortlisten, Urteile und Normalisierung Summary

Die Verträge des Leck-Prüfers stehen: geschlossene Wortlisten, ein Auftrag, der ohne vollständige Kontrolle nicht entsteht, und genau eine Funktion, die ein Urteil bildet. `clean` gibt es nur nach einem vollständigen Lauf, mit erfüllten Kontrollen und ohne Fund. Dazu die eigene Normalisierung mit Karte zurück auf die Rohzeichen.

## Commits

| Commit | Inhalt |
|---|---|
| c63ccab | test: Normalisierung, roter Stand (84 rot), Paketdateien |
| 548b34c | feat: Normalisierung mit Offsetkarte |
| d2df8b7 | test: Verträge, roter Stand (375 rot) |
| 5268f4f | feat: Verträge und Urteilsregel |
| 5d705f0 | test: Lücken der Gegenproben geschlossen, Fall encodings_break |

## Was belegt ist

- **Urteil:** Falltabelle mit 24 Zeilen, genau eine ist `clean`. Rangfolge failed, leak, blind, clean.
- **Abgleich-Kind:** Zwölf Fälle, in denen es weniger sagt, als die Köpfe erzwingen (fehlender Hinweis, übergangener Rohtreffer, Kontrolle zu Unrecht erfüllt). Alle enden `failed`.
- **Strukturfunde:** Jedes der sieben Wörter hält in jeder der sechs PDF-Schichten die Ausgabe an, auch wenn nur der Kopf es kennt.
- **Leerseiten:** Bestätigte Leerseite endet `clean`, gescannte leere Rückseite `clean` mit Hinweis, zwölf Widersprüche und Lücken enden blind.
- **Kein Klartext:** `Finding` hat kein Textfeld, der Kopf hat als freie Zeichenketten nur Fassung und Modulnamen, keine Meldung und kein `repr` zeigt einen Wert.
- **Dateiweg:** Zu viele oder fehlende Schlüssel, unbekannte Wörter, NaN, Unendlich und `true` an der Stelle einer Zahl sind Fehler.
- **Normalisierung:** Acht Zusagen, drei Invarianten über 25 feste Rohtexte, kein Import aus `index/` (AST, mit Positivkontrolle), lineare Zeit bei 200.000 bösen Zeichen.
- **Tempo:** 30 dichte Seiten mit 151.200 Zeichenboxen lesen und prüfen: 0,6 s, 5,2 MB Datei. Grob hochgerechnet 300 Seiten: 6 s und 52 MB.

### Messung an PDFium

pypdfium2 5.15.2 in einer Wegwerfumgebung, nichts davon im Projekt. Einen Trennstrich am Zeilenende liefert PDFium als U+FFFE ohne Umbruch (`Muster` U+FFFE `mann`), auch bei `Kai-` / `Uwe`. Zwischen Ziffern bleibt der Strich stehen. U+FFFE fällt deshalb ersatzlos weg.

Gegen die Kleindatei `encodings` aus 05-03 (Branch phase05-bau, 94678ea, nur gelesen) nachgemessen: Im Rohtext von PDFium 159.0.8149.0 fehlt das Kennwort `encodings_break`, nach `normalize` ist es da. Die Karte führt auf die Rohspanne 130 bis 156, die Boxen der Enden liegen auf den zwei richtigen Zeilen. PDFium meldet dort so viele Zeichen, wie der Rohtext lang ist. Der Rohtext um das Zeichen steht als fester Fall im Test. Für 05-21 bleibt nur: den Rohtext samt U+FFFE unverändert an `normalize` geben und je Rohzeichen eine Box schreiben.

## Test zuerst

Beide roten Läufe sind mit `gsd_run check tdd-red-evidence` als `RED_EVIDENCE_OK` geprüft. Normalisierung: 84 von 110 rot gegen einen Platzhalter. Modell: 375 von 455 rot.

Einschränkung beim Modell: Die Tests waren zuerst da, liefen aber nur in einen Importfehler. Danach entstand das Modell. Der rote Stand im Commit ist dieses Modell mit ausgebauten Regeln, damit der Lauf an Zusicherungen scheitert.

## Gegenproben

Ein Skript baut jede Bedingung einzeln aus (jede Regel, jeder Teil einer Und- oder Oder-Bedingung, jede Verzweigung) und lässt die Tests laufen. Es liegt nicht im Repo.

| Datei | erster Durchgang | nach Nachbesserung |
|---|---|---|
| normalize.py | 35 von 37 erkannt | 35 von 35 erkannt |
| model.py | 294 von 350 erkannt | 331 von 336 erkannt |

Die 58 Lücken des ersten Durchgangs sind geschlossen: 28 weitere Testfälle zum Modell, ein schärferer zur Normalisierung, und wirkungslose Doppelprüfungen sind entfernt. Darunter war ein echter blinder Fleck der Tests: kein Fall hielt fest, dass eine bestätigte Leerseite `clean` enden darf.

Die fünf übrigen im Modell ändern kein Verhalten: Vier Teilbedingungen engen nur den Typ für pyright ein, der jeweils andere Teil oder eine frühere Prüfung trägt die Regel. Die fünfte prüft eine Listenlänge, die der Vertrag danach selbst ablehnt.

Eigene Gegenprobe zu PDFium: ohne die Regel für U+FFFE werden drei Tests rot.

## Gates

| Gate | Ergebnis |
|---|---|
| Tests dieses Plans | 594 bestanden (483 Modell, 111 Normalisierung), Exit 0 |
| ganze Einheitsmenge, `-m "not container"` | 6529 bestanden, 73 übersprungen, 355 abgewählt, Exit 0, 16:30 Minuten, Stand 5d705f0; der bekannte Wackeltest war grün |
| ruff check und ruff format | Exit 0 |
| pyright, `PYRIGHT_PYTHON_FORCE_VERSION=latest` | 0 Fehler, 0 Warnungen |
| vulture | Exit 0 |

## Widersprüche und Lücken zwischen den Plänen

Überall ist die strengere Lesart gebaut.

1. **Mehrere Pseudonyme in DOCX und ODT:** 05-05 verlangt genau einen erwarteten Wert für `office_text`, 05-11 will jedes Pseudonym gefunden sehen. Mit einem Wert ist das nicht ausdrückbar. Offen für Phase 8.
2. **Fehlende Felder im Kopf:** Die Feldliste in 05-05 kennt nicht, was andere Pläne brauchen. Ergänzt: Sprachen (05-09), Kontrollbild (05-11), CropBox und Drehung (05-09), Art des Office-Teils (05-10), geschriebene Altrevisionen (05-22), Zahl der Wörter vor dem Aussortieren (05-14), Anzahl am Fund (05-12). Kein späterer Plan führt `leakcheck/model.py` als geänderte Datei.
3. **Gezeichnetes Bild bei einfarbigem Seitenbild:** Die Tabelle der Leerseiten sagt Hinweis, Regel 5 verlangt ein nicht einfarbiges Bild. Gebaut: blind. Preis: eine Leerseite mit rein weißem Untergrundbild hält die Ausgabe an. Häufigkeit in 05-18 zählen.
4. **Name:** 05-05 schreibt `plan_layers`, 05-13 `layer_plan`. Hier liegt nur `full_coverage(request)`.
5. **Weniger Bilder als genannt:** 05-13 sagt failed, 05-23 "Kontrolle nicht erfüllt". Gebaut: Zahl und Bildliste im Kopf müssen übereinstimmen, sonst entsteht der Kopf nicht (failed). Nicht zugeordnete Bilder sind blind.
6. **Seitenzahl bei Office:** nirgends geregelt, hier 0.
7. **Groß- und Kleinschreibung:** weder 05-05 noch 05-11 regeln sie. `normalize` lässt sie stehen.

## Folgen für spätere Pläne

- **05-11:** `refuted_points(heads, plan)` vor der Antwort fragen; jeder Punkt darin muss `met=False` tragen, sonst ist der Lauf failed statt blind. Ein ungelesenes Kontrollbild widerlegt die Pixelschicht auf allen Seiten.
- **05-11:** Suchwörter mit Bindestrich auch ohne ihn suchen, denn am Zeilenende geht er verloren ("KaiUwe"). Groß- und Kleinschreibung festlegen.
- **05-11:** Ein Treffer über zwei Zeilen braucht je Zeile ein Rechteck. Ein gemeinsames wird zu groß und macht die Positionsregel milder.
- **05-09, 05-23:** Der Server trägt `languages` und `control_image` mit `dataclasses.replace` nach und führt die Seitenköpfe der Pixelschicht zu einem zusammen.
- **05-13, 05-22:** Der zweite Lauf auf einer Altrevision gehört nicht in `Answers.heads`; seine Funde gehen über `findings` an `verdict_of`.
- **05-16, 05-21:** Boxen gerundet schreiben. 300 sehr dichte Seiten kommen sonst nahe an die Dateigrenze von 64 MiB.
- **05-34:** Ein weiteres Einzelbild und ein Vorschaubild brauchen eine eigene Nummer; Schlüssel ist Nummer und Ansicht.
- **05-06:** Modulnamen dürfen mit einer Ziffer beginnen (mypyc).

## Deviations from Plan

1. **[Rule 3] Reihenfolge getauscht:** Task 2 vor Task 1, weil `LayerText` den Typ `NormalizedText` trägt. Die Paketdateien kamen deshalb mit Task 2.
2. **[Rule 2] Zusätzliche Prüfungen:** `require_head`, `require_judge`, `refuted_points` und der strenge Dateiweg stehen nicht im Plan. Ohne sie hinge `clean` allein an der Aussage des Abgleich-Kindes.
3. **[Rule 2] Felder ergänzt:** siehe Widerspruch 2, dazu der Plan in `CheckResult`.
4. **[Rule 2] Mehr Zeichen entfallen** als im Plan genannt: Richtungszeichen, U+2060, Variantenselektoren, Steuerzeichen, U+FFFE. Der Prüfer sieht dadurch nur mehr.
5. **[Rule 1] Zu frühe Doppelprüfungen entfernt**, die laut Gegenprobe nichts bewirkten.
6. **STATE.md, ROADMAP.md, REQUIREMENTS.md und WINDOWS.md** sind auf Anweisung des Aufrufers unverändert.

## Threat Surface

Keine neue Fläche: kein Endpunkt, kein Dateizugriff, kein Netz. `to_answer` schreibt Werte und Digests in Dateien zwischen Server und Jail; der Docstring sagt, dass es kein Weg ins Log oder in den Bericht ist.

## Known Stubs

Keine. `Category` hat nach Plan nur `unclassified`; Phase 7 bringt die echte Liste.

## Self-Check: PASSED

Alle sechs Dateien vorhanden, alle fünf Commits im Branch, die fünf Klassen des Abnahmekriteriums gezählt (5).
