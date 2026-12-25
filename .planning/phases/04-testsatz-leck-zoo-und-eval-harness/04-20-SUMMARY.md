---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 20
subsystem: testing
tags: [fremdmodell-lauf, annotate, release-gate, holdout, gegenprobe, merge, owner-entscheid, kostenbremse]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Fremdmodell-Lauf gebaut und trocken belegt (04-17); versiegelter Holdout mit Pin ea207833 und Gate-Weg (04-19); zweites Push-Tor auf a13607f mit Trockenlauf des Gate-Wegs (04-23); Nutzungsbedingungen beider Anbieter zitiert (04-TERMS.md, 9390f21)"
provides:
  - "Eingefrorener Fremdmodell-Lauf 2 (Run 51590133236, Umgebung release-gate): 120 Dokumente, 240 Aufrufe, 0 Wiederholungen, alle Antworten lesbar; ci/annotate/runs.sha256 mit run.sealed db22d94a... und SHA256SUMS 74a04031... (242 Zeilen)"
  - "Startweg .github/workflows/annotate.yml mit ci/annotate/holdout_run.py: Archiv zuerst gegen den Pin gewogen, Leser des Erzeugers, Lesbarkeitstor vor dem ersten Aufruf, Laufordner nur versiegelt hinaus"
  - "Weg C im Laufskript: Gemini-Denkstufe LOW, harte Kostenbremse max_usd, eine Wiederholung bei truncated ohne Funde, lokale Probe mit Armen (ci/annotate/probe_local.py)"
  - "Auswertung mit ci/annotate/merge.py in der Fassung 3cf310c: je Gold-Eintrag hoechstens eine Stelle im Lesertext, weitere Stellen eines Gold-Werts gelten als bekannt"
  - "04-ANNOTATION.md: Uebereinstimmung je Kategorie, Owner-Grundsaetze A, B, C vom 24.12.2026, Einordnung aller 1559 Zeilen, Owner-Stichprobe mit 60 Faellen vom 25.12.2026, Befunde G-1 bis G-5"
affects: [04-21, 04-24, 04-25, 04-26, 04-27, 04-28]

# Actuals (#2632), gleiche Skala wie estimateTokens (chars/4 ueber den realisierten Diff 8e9bc43..a8430b7, 264119 Zeichen).
actuals:
  tokens: 66030
  tasks: 3
  commits: 19
plan_head_before: 8e9bc4362711369c6ed11b91ff4fb85e27d7fe08
plan_head_after: a8430b731c85235ca5bb96d74044359d9ab8ed1a

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Ein bezahlter Lauf faehrt hinter einer harten Kostenbremse, und vorher wird an einer Probe gemessen statt geschaetzt"
    - "Rohantworten verlassen den Runner nur versiegelt; im Repository stehen nur ihre Pruefsummen"
    - "Das Gold wird vor dem Vergleich in die Koordinaten des Lesertexts gelegt, je Eintrag hoechstens eine Stelle, nie geraten"
    - "Owner-Entscheid ueber Grundsaetze statt ueber 1559 Einzelzeilen; jede Zeile lokal genau einer Regel zugeordnet und ueber sha256 festgehalten"

key-files:
  created:
    - .github/workflows/annotate.yml
    - ci/annotate/holdout_run.py
    - ci/annotate/probe_local.py
    - ci/annotate/runs.sha256
    - backend/tests/fixtures/annotate/response.mistral-large-4-1t-a52b.json
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-20-TASK1-VORLAGE.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-ANNOTATION.md
  modified:
    - ci/annotate/ask_models.py
    - ci/annotate/merge.py
    - backend/tests/test_ci_annotate.py
    - backend/tests/test_holdout_seal.py
    - backend/tests/test_workflows.py
    - .planning/holdout-openings.jsonl

key-decisions:
  - "Task 1 am 24.12.2026 freigegeben (Owner woertlich: 'Und freigegeben'), Startweg eigener annotate.yml statt einer Erweiterung von gate.yml"
  - "Lauf 1 (Run 51512678632) ist abgebrochen und gilt nach der Regel des Plans als Fehlschlag, nicht als kurzes Ergebnis; er dient nur der Diagnose (Registerzeilen 2 und 3)"
  - "Owner 24.12.2026: Weg C (Denkstufe LOW, Kostenbremse, Probe vor dem Holdout-Lauf) und eine Obergrenze von 30 USD fuer die ganze Fremdmodell-Messung"
  - "Leser des Laufs ist der des Erzeugers (build_testset.extracted_text, pdfminer), Owner 24.12.2026; der Phase-1-Leser hatte in Lauf 1 alle 60 PDF des Holdouts unlesbar hinausgegeben"
  - "Gold-Abgleich exakt (max_deviations=0, Owner-Entscheid); je Gold-Eintrag hoechstens eine Stelle im Lesertext"
  - "Owner-Grundsaetze A, B, C vom 24.12.2026 (woertlich 'Ok') statt 1559 Einzelentscheide; Stichprobe am 25.12.2026 bestaetigt (woertlich 'Soweit stimmen alle eintraege')"
  - "Die Befunde G-1 bis G-5 gehen nicht als stille Nachbesserung in den Erzeuger, sondern als eigene Folgeplaene 04-24 bis 04-28 (der Vermerk nennt sie gesammelt 04-24)"

# REL-01 tragen auch 04-21 und die Folgeplaene 04-24 bis 04-28; abgehakt wird mit dem letzten von ihnen.
requirements-carried: [REL-01]
requirements-completed: []

coverage:
  - id: D1
    description: "Beide Fremdmodelle haben die oeffentlichen Holdout-Dokumente ausgezeichnet, und der Lauf ist mit sha256 eingefroren"
    requirement: REL-01
    verification:
      - kind: ci
        ref: "Run 51590133236 (annotate.yml, release-gate): 120 Dokumente, 240 Aufrufe, 0 Wiederholungen; ci/annotate/runs.sha256 aus 1f11b10"
        status: pass
    human_judgment: false
  - id: D2
    description: "Widersprueche liegen dem Owner vor und sind von ihm entschieden"
    requirement: REL-01
    verification:
      - kind: other
        ref: "04-ANNOTATION.md Abschnitte 3.1 und 3.2: Grundsaetze A, B, C vom 24.12.2026, 1136 Kandidaten und 423 Widersprueche je genau einer Regel zugeordnet, Zuordnung lokal mit sha256 5a7246b2..."
        status: pass
    human_judgment: true
  - id: D3
    description: "Owner-Stichprobe je Kategorie und Namensherkunft von Hand geprueft"
    requirement: REL-01
    verification:
      - kind: other
        ref: "04-ANNOTATION.md Abschnitt 4: 60 Faelle, je drei je Kategorie (12) und je Namensherkunft (8), Owner 25.12.2026"
        status: pass
    human_judgment: true
  - id: D4
    description: "Uebereinstimmungsrate je Kategorie berichtet, mit Warnzeichen in den schwierigen Kategorien"
    requirement: REL-01
    verification:
      - kind: other
        ref: "04-ANNOTATION.md Abschnitt 2: 12 Kategorien, alle belastbar, Warnzeichen DATE_OF_BIRTH bei 97,5 Prozent"
        status: pass
    human_judgment: false

# Metrics
duration: "ca. 22,5 h Wanduhr (24.12.2026 03:53 bis 25.12.2026 02:19 Ortszeit), groesstenteils Warten auf Owner-Freigaben, Laeufe und die Stichprobe"
completed: 2026-12-25
status: complete
---

# Phase 04 Plan 20: Fremdmodell-Lauf durchführen, einfrieren, auswerten Summary

**Der Holdout ist von anderer Hand ausgezeichnet: Lauf 2 (Run 51590133236) hat alle 120 öffentlichen Holdout-Dokumente durch beide Fremdmodelle geschickt, ist versiegelt und über ci/annotate/runs.sha256 eingefroren, die 1559 Zeilen der Zusammenführung sind über die Owner-Grundsätze A, B, C entschieden, die Stichprobe ist bestätigt, und fünf Befunde gegen das Konstruktionsgold stehen als eigene Punkte G-1 bis G-5 für die Folgepläne bereit.**

Diese Zusammenfassung schreibt die Planersitzung vom 25.12.2026 buchhalterisch nach. Alle Zählungen und Prüfsummen zum Holdout stammen aus 04-ANNOTATION.md (Commit a8430b7); für diese Zusammenfassung wurde nichts geöffnet, und sie trägt keinen Wortlaut des Holdouts.

## Task 1: Konten, Schlüssel und Start des Laufs (Checkpoint, vom Owner freigegeben)

- Vorlage `04-20-TASK1-VORLAGE.md` (f66387c), vor jedem Aufruf aus den 120 echten Holdout-Dokumenten und den Funktionen des Laufskripts gerechnet: 5,82 $ je Durchlauf (Gemini 3,15 $, GPT 2,67 $), drei Durchläufe 17,45 $ bei damals 21,60 $ Rahmen; 120 Dokumente, alle `public: true` und `personal_data: none`; die Prüfungen, die das Skript vor dem ersten Aufruf fährt, mit Zeilenangaben.
- Owner am 24.12.2026 wörtlich: **"Und freigegeben"**. Startweg damit: eigener Workflow `annotate.yml` nach dem Muster von gate.yml.
- Auflage des Owners aus derselben Unterhaltung, wörtlich: "Ich möchte dass der Test möglichst mit echten oder realistischen Daten gemacht wird damit es nachher aussagekräftig ist". Sie ist im Phasenabschluss 04-21 ausdrücklich mitzuführen.
- Akzeptanz: die Kostenanzeige stand vor dem Lauf (Abschnitt 1 der Vorlage). Kein Schlüssel steht in einem Commit oder Artefakt des Baums: die drei Schlüssel liegen nur als Geheimnisse der Umgebung release-gate, und das Geheimnis-Tor der Vollsuite ist auf a8430b7 grün (unten).

## Task 2: Lauf, Einfrieren und Auswertung

- **Startweg gebaut** (in der Vorlage vorab als Befund gezeigt, vom Owner mit freigegeben): annotate.yml und der Läufer `holdout_run.py` (rot 210514a, grün a940d52), danach Teilordner bei Abbruch versiegelt und Schlüsselabruf je Anbieter vor dem Öffnen (rot 826dab6, grün 1d26179).
- **Lauf 1 (Run 51512678632) ist abgebrochen.** Nach der Regel des Plans ist das ein Fehlschlag, kein kurzes Ergebnis. Er diente nur der Diagnose: eine lokale Öffnung mit Owner-OK, nur Metadaten (Registerzeile 3). Zwei Lehren daraus wurden Code: der Phase-1-Leser hatte alle 60 PDF des Holdouts unlesbar hinausgegeben, deshalb liest der Lauf jetzt mit dem Leser des Erzeugers und hält vor jedem bezahlten Aufruf an einem Lesbarkeitstor (rot a5ca179, grün 43410fc); und die Denk-Token der Ausgabeseite lagen weit über der Annahme der Vorlage.
- **Weg C (Owner 24.12.2026):** Gemini-Denkstufe LOW, harte Kostenbremse, genau eine Wiederholung bei `truncated` ohne Funde (rot a63f340, grün a4a1f29); lokale Probe mit Armen vor dem Holdout-Lauf, teuerster Arm zuletzt (43410fc, ee50b09); abgebrochene Übertragung als Fehlschlag und `--arms` (rot 9a304c3, grün a4a7b4f).
- **Lauf 2 (Run 51590133236):** 120 Dokumente, 240 Aufrufe, 0 Wiederholungen, alle Antworten lesbar. Modelle `gemini-3.1-pro-preview` mit Denkstufe LOW und `gpt-6.1-sol`, Prompt `holdout.v1.txt` mit sha256 `d342eb06...`. Kosten 6,35 $; mit Probe und abgebrochenem ersten Versuch zusammen 18,54 $ von 30 $ Obergrenze, Rest 11,46 $.
- **Eingefroren** (1f11b10): `ci/annotate/runs.sha256` trägt `run.sealed` `db22d94ab3cdc783993f9adc8926ac2cd8cfcad31c76ee88eb693af62cae57d0` und `SHA256SUMS` `74a04031be9eca33e7479d47f3674713d1d2849871f057121ebd72d4be7eafcd` (242 Zeilen). Der Inhalt bleibt im Tresor.
- **Auswertung, zwei Korrekturen an merge.py, rot zuerst** (3706155): eine wiederholte Nennung zählt an jeder passenden Stelle statt als Verlust (2745c0c); je Gold-Eintrag genau eine Stelle im Lesertext nach seinen Nachbarn, Gleichstand bleibt unverortet (3cf310c).
- **Register:** Dieser Plan hat die Zeilen 2 bis 10 von `.planning/holdout-openings.jsonl` angehängt, neun Öffnungen: Lauf 1 in CI, die Diagnose von Lauf 1, Lauf 2 in CI, zwei lokale Zusammenführungen mit je zwei Zeilen (Holdout und Laufordner) und die Einordnung nach A, B, C mit zwei Zeilen (Commits 1fbafd2, 1f11b10, 9f2334c, a8430b7).

## Task 3: Widersprüche und Stichprobe (Checkpoint, vom Owner entschieden und bestätigt)

- Statt 1559 Einzelzeilen hat die Hauptsitzung drei Grundsätze mit Empfehlung vorgelegt; Antwort des Owners am 24.12.2026 wörtlich: **"Ok"**. A: die sechs Fallenarten (TRAP_KINDS) bleiben keine personenbezogenen Daten, auch Amtspersonen mit Titel. B: das Gold soll jedes Vorkommen eines Gold-Werts zählen, auch Wiederholungen und Werte über einem Zeilenumbruch; kurze Zahlen wie Hausnummern nur an ihrer einen Stelle. C: Initialen und Nachnamen allein zählen, wenn sie zu einer Person im Dokument gehören.
- Jede der 1559 Zeilen (1136 Kandidaten, 423 Widersprüche) ist lokal genau einer Regel zugeordnet, festgehalten über sha256 `5a7246b2...` der lokalen Datei. Ergebnis: keine Zeile ist eine neue personenbezogene Angabe, die dem Gold als Wert fehlt; alle Zeilen der Regel A sind Fallen und bestätigen das Gold; die Zeilen der Regeln B und C sind Gold-Werte an Stellen, die das Gold nicht als eigene Stelle führt.
- Stichprobe: 60 Gold-Einträge, je drei je Kategorie (12) und je Namensherkunft (8), Zufallsstart 20261224; Owner am 25.12.2026 wörtlich: **"Soweit stimmen alle eintraege"**.
- Kanarienabgleich: der Präfix aus `backend/tests/index_markers.py` kommt in Stichprobe, Kandidaten und Widersprüchen 0 Mal vor; das ganze Gold ist dabei nicht abgedeckt (G-5).
- Befunde gegen das Konstruktionsgold als eigene Punkte: G-1 Wiederholungen, Namensteile und Initialen als eigene Stellen (197 plus 5 Zeilen), G-2 Werte über einem Zeilenumbruch (58), G-3 von der Texterkennung veränderte Diakritika (39), G-4 Gold ohne Modelltreffer (197 Spannen, darunter 3 DATE_OF_BIRTH), G-5 Kanarienabgleich über das ganze Gold.

## Übereinstimmung je Kategorie (aus 04-ANNOTATION.md, Abschnitt 2)

Übereinstimmung heißt: mindestens ein Modell nennt die Gold-Spanne an ihrer Stelle. Alle 12 Kategorien sind belastbar. Spanne der Raten: PLZ 66,9 % (234 von 350) bis ID_CARD 100,0 % (120 von 120); PERSON 89,4 % (1215 von 1359). Warnzeichen DATE_OF_BIRTH bei 97,5 % (117 von 120), weil der Spike diese Kategorie als schwierig gemessen hat und zwei Modelle derselben Generation dieselbe Lücke teilen können. Weitere Zählungen: bestätigt 1944, Gold ohne Modelltreffer 197, Kandidaten 1136 Stellen mit 509 verschiedenen Werten, Widersprüche 423 (392 nur `gpt-6.1-sol`, 31 nur `gemini-3.1-pro-preview`).

## Task Commits

| Task | Commit | Inhalt |
| --- | --- | --- |
| 1 | f66387c | docs: Task-1-Vorlage mit Owner-Freigabe |
| 2 | 210514a | test: Startweg annotate.yml und Läufer rot |
| 2 | a940d52 | feat: Startweg annotate.yml mit holdout_run.py |
| 2 | 826dab6 | test: Teilordner bei Abbruch, Schlüsselabruf vor dem Öffnen rot |
| 2 | 1d26179 | feat: Teilordner versiegelt, Schlüsselabruf vor dem Öffnen |
| 2 | a63f340 | test: Weg C rot |
| 2 | a4a1f29 | feat: Weg C Punkte 1 bis 3 |
| 2 | a5ca179 | test: Erzeuger-Leser, Lesbarkeitstor, Gold über match.py, Probe rot |
| 2 | 43410fc | feat: Erzeuger-Leser, Lesbarkeitstor, vierarmige lokale Probe |
| 2 | ee50b09 | fix: Probe fragt den teuersten Arm zuletzt |
| 2 | 9a304c3 | test: abgebrochene Übertragung und --arms rot |
| 2 | a4a7b4f | fix: abgebrochene Übertragung als Fehlschlag, --arms |
| 2 | 1fbafd2 | chore: Register um Lauf 1 und die Diagnoseöffnung |
| 2 | 1f11b10 | chore: Lauf 2 festgehalten (runs.sha256, Registerzeile) |
| 2 | 3706155 | test: wiederholte Nennungen und kurze Gold-Werte rot |
| 2 | 2745c0c | fix: wiederholte Nennung zählt an jeder passenden Stelle |
| 2 | 3cf310c | fix: je Gold-Eintrag genau eine Stelle im Lesertext |
| 2 | 9f2334c | chore: Register um die vier lokalen Öffnungen der Zusammenführung |
| 3 | a8430b7 | docs: Annotationsvermerk mit Raten, Grundsätzen, Stichprobe, Befunden |

commits=19, gemessen über `git log --oneline --grep='04-20' 8e9bc43..a8430b7`; alle 19 als `street1983nk <k.cherif@outlook.de>`, gepusht.

## Files Created/Modified

- `.github/workflows/annotate.yml`: der Startweg in der Umgebung release-gate, nur workflow_dispatch, contents: read
- `ci/annotate/holdout_run.py`: Vorlauf ohne Öffnung, eine Registerzeile, Leser des Erzeugers, Lesbarkeitstor, Siegel des Laufordners
- `ci/annotate/probe_local.py`: lokale Probe mit Armen und Deckel, ohne Tresor
- `ci/annotate/ask_models.py`: Weg C, Kostenbremse, Schlüsselabruf, Teilordner, Übertragungsabbruch
- `ci/annotate/merge.py`: Gold im Lesertext, eine Stelle je Eintrag, wiederholte Nennungen
- `ci/annotate/runs.sha256`: Festlegung des eingefrorenen Laufordners
- `.planning/holdout-openings.jsonl`: Zeilen 2 bis 10
- `backend/tests/test_ci_annotate.py`, `test_holdout_seal.py`, `test_workflows.py`, Fixture der Mistral-Antwort
- `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-20-TASK1-VORLAGE.md` und `04-ANNOTATION.md`

## Decisions Made

Siehe key-decisions oben; die wörtlichen Owner-Antworten stehen in Task 1 und Task 3 dieser Zusammenfassung und in 04-ANNOTATION.md.

## Deviations from Plan

1. **must_have-Artefakt verlangt `contains: "Uebereinstimmung"`, der Vermerk schreibt "Übereinstimmung".** Gemessen am 25.12.2026: `grep -c Uebereinstimmung 04-ANNOTATION.md` ergibt 0, `grep -c Übereinstimmung` ergibt 2. Der Vermerk folgt der Owner-Regel für echte Umlaute in Prosa; der Inhalt, den das Artefakt verlangt (Übereinstimmungsraten, Owner-Entscheide, Stichprobe), steht vollständig darin. Ein Prüfwerkzeug, das den Wortlaut des Frontmatters liest, meldet hier einen Scheinfehler.
2. **Startweg gebaut, obwohl files_modified keinen Workflow nannte** (annotate.yml, holdout_run.py, probe_local.py, Änderungen an ask_models.py und Tests). Regel 3 (Blockade), vorab in der Task-1-Vorlage gezeigt und vom Owner freigegeben.
3. **Ein vollständiger Lauf statt drei.** Lauf 1 ist abgebrochen; nach Owner-Entscheid Weg C folgte nach der Probe genau ein Holdout-Lauf. Der Kostenrahmen aus O-04-01 (21,60 $ für drei Läufe) ist durch die Owner-Obergrenze von 30 $ für die ganze Messung ersetzt.
4. **Konfliktliste über Grundsätze statt zeilenweise entschieden.** Der Plan verlangt eine wörtliche Entscheidung je Konfliktzeile; der Owner hat drei Grundsätze entschieden, und jede Zeile ist lokal einer davon zugeordnet (sha256 im Vermerk). Die Zuordnung hat die Hauptsitzung nach Mustern gemacht, nicht unabhängig; deshalb die Stichprobe des Owners.
5. **Kanarienabgleich nur über Stichprobe, Kandidaten und Widersprüche**, nicht über das ganze Gold; das ganze Gold folgt als G-5.
6. **Der Folgeplan "04-24" des Vermerks ist auf 04-24 bis 04-28 aufgeteilt**, weil Erzeugerregeln, Gold der drei Teile, neues Siegel, Neuauswertung und CI-Beleg nicht in einen Plan von zwei bis drei Aufgaben passen.
7. **Diese Zusammenfassung entstand nachträglich** in einer Planersitzung; die Prüfungen unten sind am 25.12.2026 auf a8430b7 neu gemessen, nicht übernommen.

## Known Stubs

Keine.

## Threat Model Coverage

| Threat | Disposition | Beleg |
| --- | --- | --- |
| T-04-53 (Repudiation: Lücke des Konstruktionsgolds bleibt unentdeckt) | mitigate | zwei Modelle als Gegenprobe, Owner-Stichprobe je Kategorie und Gruppe, Kanarienabgleich über Stichprobe, Kandidaten und Widersprüche; die gefundenen Lücken stehen als G-1 bis G-5 offen und sind 04-24 bis 04-28 zugeordnet |
| T-04-54 (Information Disclosure: Goldspannen im Lauf-Log) | mitigate | Log nur Aggregat (merge.log_lines), Rohantworten nur versiegelt (run.sealed), Owner-Vorlage nur lokal, Vermerk ohne Wortlaut |
| T-04-55 (Tampering: Modellantworten nachträglich verändert) | mitigate | SHA256SUMS je Lauf, sha256 des versiegelten Laufordners in ci/annotate/runs.sha256 |

## Quality Gates (gemessen am 25.12.2026 auf a8430b7)

| Gate | Ergebnis |
| --- | --- |
| Vollsuite (`uv run pytest -q`) | 4745 passed, 369 skipped, Exit 0 (445,75 s) |
| Plan-Verify (`tests/test_ci_annotate.py tests/test_holdout_seal.py -x`) | 281 passed, Exit 0 |
| `ruff check . ../ci ../scripts` | Exit 0 |
| `ruff format --check . ../ci ../scripts` | 271 files already formatted, Exit 0 |
| `pyright` (latest, basic) | 0 errors, 0 warnings, Exit 0 |
| `vulture` | keine Meldung, Exit 0 |

## Verification gegen den Plan

- Registerzeilen vorhanden: ja, Zeilen 2 bis 10 (10 Zeilen im Register).
- `04-ANNOTATION.md` mit Raten, Entscheiden und Stichprobe: ja.
- Laufhash festgehalten: ja, `ci/annotate/runs.sha256`; key_link `SHA256SUMS` steht in ask_models.py (8 Treffer) und in runs.sha256.
- Success criterion: der Holdout ist von anderer Hand ausgezeichnet, die Widersprüche sind entschieden, die Güte des Goldstandards ist beziffert: erfüllt.

## Offen / für die Folgepläne

- **G-1 bis G-5 gehen an 04-24 bis 04-28**: Erzeugerregeln und G-3-Entscheid (04-24), Gold für CI-Korpus und Entwicklungsteil (04-25), Gold, Siegel und Pin des Holdouts (04-26), Neuauswertung von Lauf 2 ohne neuen Aufruf mit G-4 und G-5 (04-27), CI-Beleg des neuen Pins (04-28). Danach 04-21.
- REL-01 bleibt offen, bis der letzte dieser Pläne und 04-21 fertig sind.
- Die Realismus-Auflage des Owners (Task 1) ist im Phasenabschluss 04-21 mitzuführen.
- Der STATE-Hinweis zu D-04-05 ist erledigt: die Nutzungsbedingungen beider Anbieter sind seit dem 22.12.2026 in 04-TERMS.md wörtlich zitiert (9390f21), vor dem ersten echten Aufruf.

## Self-Check: PASSED

- FOUND: .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-ANNOTATION.md, ci/annotate/runs.sha256, .github/workflows/annotate.yml, ci/annotate/holdout_run.py
- FOUND: alle 19 Commits von f66387c bis a8430b7 als Vorfahren von HEAD
- Vollsuite 4745 passed, 369 skipped, Exit 0

## Nachtrag 25.12.2026: welche Arme der lokalen Probe liefen

Anlass: Befund "Dritter Fremdanbieter in der lokalen Probe" aus 04-SECURITY.md, Plan 04-34. Gegengeprüft am 25.12.2026 nur an `probe.json` und den beiden `failure.json` (Kennungen und Zahlen); keine Antwort, kein Anfragekörper und keine Diagnosedatei gelesen.

| Probe | Ordner | Arm | Aufrufe | Dokument | Ende | Kosten |
|-------|--------|-----|---------|----------|------|--------|
| 1 | `C:\Users\Student\pii-probe-2026-12-24` | mistral | 1 | `de-dev-docx-bescheid-01`, Stück 1 | IncompleteRead, kein HTTP-Status | 0,0 $ |
| 2 | `C:\Users\Student\pii-probe-2026-12-24-b` | mistral | 1 | `de-dev-docx-bescheid-01` | finish stop (1125 Eingabe-, 21688 Ausgabe-Token, davon 20688 Denk-Token) | 0,048649 $ |
| 2 | ebenda | mistral | 1 | `de-dev-pdf_scan-bescheid-01` | finish length (32768 Ausgabe-Token, davon 32767 Denk-Token), Arm danach RunFailed | 0,073117 $ |
| 2 | ebenda | gpt | 3 | alle drei Probedokumente | completed | 0,08404 $ |
| 2 | ebenda | gemini-low | 3 | alle drei Probedokumente | STOP | 0,073099 $ |
| 2 | ebenda | gemini-high | 3 | alle drei Probedokumente | STOP | 0,691217 $ |

- Probe 1 hat nur den Arm mistral begonnen und kein `probe.json` geschrieben; `failure.json` nennt call 1, usd_spent 0.0, usd_cap 1.2.
- Probe 2: Gesamt 0,970122 $ bei Deckel 1,20 $; `de-dev-pdf_text-bescheid-01` ging nicht an Mistral, weil der Arm nach dem zweiten Aufruf scheiterte.
- Zusammen gingen an den Hugging-Face-Router 3 Anfragen mit 2 verschiedenen Dokumenten des Entwicklungsteils (öffentlich, Kunstpersonen, Tor je Datei), für zusammen 0,121766 $ aus dem Hugging-Face-Guthaben laut `probe.json`; die genaue Abrechnung sieht nur der Owner in seinem Konto. Dazu je Probe ein Schlüsselabruf bei `huggingface.co/api/whoami-v2`. Die frühere Angabe "lief einmal, 3 Dokumente" ist damit berichtigt.
- Die Bedingungen von Hugging Face und Mistral, unter denen diese Anfragen hinausgingen, stehen nachträglich gelesen in 04-TERMS.md Abschnitt 7. Der Arm ist seit Plan 04-34 aus `ci/annotate/probe_local.py` und `ci/annotate/ask_models.py` entfernt (Owner-Freigabe vom 25.12.2026, Weg A).
