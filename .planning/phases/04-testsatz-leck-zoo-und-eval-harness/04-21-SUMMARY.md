---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 21
subsystem: testing
status: complete
tags: [phasentor, check-manifest-strict, torbericht, risikoregister, owner-entscheid, release-tor, schnittstelle-phase-5]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Leck-Zoo mit 29 Einträgen (04-10, 04-11, 04-13, 04-14, 04-15), Grundlauf 04-BASELINE.json (04-22, 04-25), Holdout mit Gold der Form 2 und Pin f0e9f00b (04-26), Neuauswertung von Lauf 2 (04-27), Gate-Lauf 51753899970 (04-28)"
provides:
  - "04-GATE.md: Vollständigkeit und Nachweis je Erfolgskriterium mit Lauf, Datei und Test; Schnittstelle für den Mutationstest der Phase 5; benannte Folgepunkte FP-1 bis FP-4; Owner-Entscheide vom 25.12.2026"
  - "04-ACCEPTED-RISKS.md: AR-04-01 bis AR-04-08 mit Messwert, Belegen, Restwirkung, Bedingung für Neubewertung und wörtlichem Owner-Entscheid"
  - "test_zoo_manifest.py: der strenge Manifestlauf auf dem echten Zoo als Test, offen allein Z07 mit AR-04-08, Positivkontrolle mit entferntem Eintrag"
  - "ROADMAP.md Phase 15 Erfolgskriterium 6 und REQUIREMENTS.md REL-05: hartes Release-Tor mit echtem Material (AR-04-06)"
affects: [05, 12, 15]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 über den realisierten Diff
# 0a7c8e4..74e3c61 ohne dieses SUMMARY (63512 Zeichen).
actuals:
  tokens: 15878
  tasks: 2
  commits: 3
plan_head_before: 0a7c8e478bcf33441f9ad321e0c7947ce660775c
plan_head_after: 74e3c610ae9482cefbaf80de83d57fb4295e6c19

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Das Phasentor ist ein Test auf dem echten Zoo: erlaubt sind nur die offenen Klassen, die mit ihrem Register-Eintrag in einer Tabelle stehen; jede weitere Lücke und jeder Befund werden rot"
    - "Positivkontrolle eines Vollständigkeitstors an einer Kopie des echten Zustands: erst gleiche Antwort wie das Original, dann ein entfernter Eintrag, der beim Namen genannt wird"
    - "Restwirkungen als Sammelvorlage mit Vorschlag und Begründung je Eintrag; ein gemeinsames Owner-Ok wird als gemeinsames Ok festgehalten, nicht als acht Einzelentscheide"

key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-GATE.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-ACCEPTED-RISKS.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-21-SUMMARY.md
  modified:
    - backend/tests/test_zoo_manifest.py
    - .planning/ROADMAP.md
    - .planning/REQUIREMENTS.md

key-decisions:
  - "Owner 25.12.2026, wörtlich \"Ok\" auf die Sammelvorlage: AR-04-01 bis AR-04-07 angenommen, AR-04-08 (Z07) nicht angenommen, sondern ein kleiner Folgeplan vor Phase 5; Z09 ohne Gerätekauf, Ersatzprüfung gilt vorerst, vor Phase 12 ein Kanarienblatt einmal scannen"
  - "Owner 25.12.2026, wörtlich \"Ja\": AR-04-06 wird ein hartes Release-Tor, kein Store-Release ohne bestandene lokale Messung mit echtem Material, Leckrate 0, im Repo nur als Zählung (Phase 15 Kriterium 6, REL-05)"
  - "Der strenge Manifestlauf endet mit Exit 1, weil Z07 offen ist; das Tor als Test erlaubt genau diese eine offene Klasse mit AR-04-08"
  - "Die Acrobat-Befunde (Bearbeitername in Annotationen, keine Größenschwelle, Rohstrom nicht allein bei eingebetteten Schriften) sind Pflichtpunkte der Phase 5"

requirements-carried: [LEAK-04, REL-01]
requirements-completed: []

# Metrics
duration: "ca. 2 h 30 min (25.12.2026, Task 1 und Vorlage von Task 2, Haltepunkt für den Owner, Eintragen der Entscheide)"
completed: 2026-12-25
---

# Phase 4 Plan 21: Phasenabschluss, Torbericht und Risikoregister Summary

**Jedes der vier Erfolgskriterien der Phase 4 ist mit Lauf, Datei und Test belegt. Der strenge Manifestlauf meldet genau eine offene Klasse (Z07), und auch sie ist vom Owner entschieden. Die Schnittstelle für den Mutationstest der Phase 5 ist festgeschrieben. Alle acht Restwirkungen sind mit wörtlichem Owner-Entscheid vom 25.12.2026 eingetragen, und AR-04-06 ist ein hartes Release-Tor geworden.**

## Task 1: Vollständigkeit und Torbericht

- `check_manifest.py --strict` auf `0a7c8e4`: `entries=29 findings=0 open=1 strict=ja`, Exit 1. Offen allein `docx_cropped_image (Z07, stage B, plan 04-11) has no entry`. `open_findings.json` ist leer.
- Z07 gemessen statt übernommen:
  - Im Runner mit Leseengine (Python gates 51741747545) ist die volle Klassenzusicherung grün.
  - Lokal mit Tesseract 5.4.0 und deu/eng ist derselbe Test grün. Ein eigener `probe`-Aufruf außerhalb des Testmoduls fand 1 von 1 Slots, ohne Verweigerung. Die Gegenprobe ohne Engine fand 0 von 1, mit 1 Verweigerung.
  - Mit der gepinnten Engine 5.5.0 im Container ist Z07 nicht gemessen.
- `04-GATE.md` belegt die vier Erfolgskriterien:
  - Kriterium 1: eine Zeile je Leckklasse.
  - Kriterium 2: P1 und P2 urteilen leckt, P2 mit `pdf_revisions` in der ersten Revision.
  - Kriterium 3: CI-Korpus, Entwicklungsteil und Holdout am Gate. Positivkontrolle 203/203, 5216/5216 und 2235/2235. Basislinie k = n, Obergrenze k = 0. Dazu die Zellen je Achse mit n, die Schichtung, den Zustand des Holdouts und die Owner-Grundsätze A, B, C und D-04-06.
  - Kriterium 4: drei Größensummen, 881.809, 486.107 und 1.367.916 Byte, jede unter ihrer Grenze.
- Weiter in `04-GATE.md`:
  - Die Schnittstelle für Phase 5: Manifestschlüssel, `proof`, `mutation`, Gegenstücke und der Ansatzpunkt des Mutationstests. Offen für die Planung der Phase 5 bleiben drei Klassen mit Acrobat als Mutationswerkzeug.
  - Die Folgepunkte FP-1 bis FP-4.
- Neu in `test_zoo_manifest.py`:
  - `test_the_strict_run_of_the_real_zoo_names_only_what_the_owner_holds_open`
  - `test_every_entry_the_gate_holds_open_is_named_in_the_gate_report_with_its_register_entry`
  - `test_a_gap_torn_open_again_turns_the_phase_gate_red` (Positivkontrolle)

## Task 2: Restwirkungen entscheiden (Checkpoint, vom Owner entschieden)

- Die Vorlage AR-04-01 bis AR-04-08 hat je Eintrag einen Vorschlag mit Begründung. AR-04-01 nennt die fünf Grenzen der Ersatzprüfung wörtlich und dazu die zwei Grenzen aus dem Bau. Jeder Eintrag trägt eine Bedingung für Neubewertung.
- Erste Owner-Antwort am 25.12.2026. Die Hauptsitzung fragte: "Nimmst du die Vorschläge so an?" Der Owner antwortete wörtlich **"Ok"**. Das ist ein gemeinsames Ok auf die Sammelvorlage, kein Entscheid Eintrag für Eintrag, und so steht es auch im Register.
- Zweite Owner-Antwort am selben Tag:
  - Rückfrage des Owners: "Empfehlst du sie anzunehmen?" Die Hauptsitzung hat alle Vorschläge empfohlen und AR-04-06 nachgeschärft.
  - Ihre Frage: "Soll ich AR-04-06 so als hartes Release-Tor festschreiben lassen?" Antwort des Owners, wörtlich: **"Ja"**.
- Umgesetzt:
  - In `ROADMAP.md` steht das Tor als Erfolgskriterium 6 der Phase 15, in `REQUIREMENTS.md` als Bezug bei REL-05.
  - Kein echtes Material wurde dabei berührt.
- Z09 ist ausdrücklich als schwächster Nachweis vorgelegt worden. Entschieden ist: kein Gerätekauf, die Ersatzprüfung gilt vorerst, und vor Phase 12 wird ein Kanarienblatt einmal gescannt (auch im Copyshop möglich).

## Task 3: Zweiter Push und Phasenabschluss

Dieser Ausführer pusht nicht, so lautet der Auftrag. Die Hauptsitzung holt die Freigabe für genau einen SHA ein. Push, die Beobachtung von sandbox.yml und python.yml und die Laufnummern gehören dorthin. Hinweis nach der Owner-Regel vom 15.11.2026: Die Phase gilt erst nach einem `secure-phase`-Durchgang als abgeschlossen, und offene Threats blockieren den Abschluss.

## Quality Gates (auf 74e3c61, aus backend/, Ausgabe in Datei, echter Exit-Code)

| Gate | Ergebnis |
|---|---|
| `ruff check . ../ci ../scripts` | Exit 0 |
| `ruff format --check . ../ci ../scripts` | 275 files already formatted, Exit 0 |
| `pyright` (PYRIGHT_PYTHON_FORCE_VERSION=latest, basic) | 0 errors, 0 warnings, Exit 0 |
| `vulture` | Exit 0 |
| Vollsuite `pytest -q -rs -m "not container"`, PII_TESTSET_DIR auf leerem Ordner | 4863 passed, 84 skipped, 296 deselected, 3 Warnungen (bekannt, CrossFinding), Exit 0 (300 s) |
| Plan-Verify `pytest -q tests/test_zoo_manifest.py -x` | 42 passed, Exit 0 |
| Plan-Verify `check_manifest.py ../ci/zoo --strict` | `entries=29 findings=0 open=1`, Exit 1 (Z07, AR-04-08, Deviation 1) |

Auf 9dfc039 vorher gleich: 4863 passed, 84 skipped, Exit 0. Kein Holdout geöffnet, keine Schlüsseldatei und keine Env-Datei gelesen, kein `python -c`.

## Task Commits

| Task | Commit | Inhalt |
|---|---|---|
| 1 | 9dfc039 | test(04-21): Phasentor als Test und Torbericht je Erfolgskriterium |
| 2 | e088e25 | docs(04-21): Risikoregister als Vorlage, alle Entscheide offen |
| 2 | 74e3c61 | docs(04-21): Owner-Entscheide, Release-Tor aus AR-04-06 |

commits=3, gemessen mit `git rev-list --count 0a7c8e4..HEAD` vor dem Commit dieses SUMMARY. Alle Commits laufen als street1983nk <k.cherif@outlook.de>, ohne Trailer und ohne "closes".

## Deviations from Plan

1. **Der Verify-Befehl `check_manifest.py --strict` endet mit Exit 1 statt 0.**
   - Grund: Z07 ist offen. Die Truth des Plans erlaubt das ausdrücklich, wenn jede offene Klasse einen Owner-Entscheid hat, und das ist für Z07 erfüllt (AR-04-08).
   - Der neue Test hält genau diesen Zustand fest.
2. **ROADMAP.md und REQUIREMENTS.md sind geändert**, obwohl Task 3 "STATE.md und ROADMAP.md von diesem Plan unverändert" verlangt.
   - Grund: ausdrücklicher Auftrag der Hauptsitzung nach dem Owner-"Ja" zu AR-04-06.
   - Geändert ist nur das Release-Tor: eine Zeile in Phase 15 und der Bezug bei REL-05. Alles Übrige der Buchführung (FP-4) ist nur benannt, nicht bereinigt.
   - STATE.md ist unverändert. Die gsd-Helfer `state.*`, `roadmap.update-plan-progress` und `requirements mark-complete` sind nicht gelaufen, weil der Plan diese Pflege der Hauptsitzung zuweist.
3. **Eigener Fehler, ohne bleibenden Schaden:** Nach einer Mutationsprobe habe ich die Testdatei per `git checkout` zurückgestellt. Dabei ging auch meine damals noch nicht committete Ergänzung verloren. Ich habe sie sofort neu eingesetzt, danach jede Probe nur noch über eine Sicherungskopie zurückgestellt und den Stand per sha256 geprüft.
4. **Zusätzlich gemessen, im Plan nicht verlangt:** Z07 lokal mit Leseengine, mit und ohne Engine im Suchpfad, als unabhängige Gegenprobe zum Test.

## Mutationsproben (Task 1, jede Rückstellung über die Sicherungskopie, sha256 danach gleich)

| Mutation | rote Tests der drei neuen |
|---|---|
| M1 Erlaubnistabelle leer | 1 |
| M2 eine erlaubte Klasse, die gar nicht offen ist | 3 |
| M3 Positivkontrolle entfernt nichts | 1 |
| M4 falsche Register-Kennung | 1 |

## Benannte Folgepunkte (aus 04-GATE.md, Abschnitt 6)

- **FP-1:** Fallenzonen bekommen die Regeln F1 und F2 und eine Leseform. Betroffen sind 79 Amtsträger und 1 Falle der Rücklastschrift ohne eigene Zone. Die 3 unverorteten Einsetzungen bekommen ihre Leseform. Zeilen mit `coords source` werden bei Läufen mit echten Funden getrennt gezählt.
- **FP-2:** Z07 bekommt seinen Eintrag in einem kleinen Folgeplan vor Phase 5 (Owner, AR-04-08).
- **FP-3:** Die Zelle `ci/fr/pdf_scan` des CI-Korpus ist leer, aber inzwischen baubar.
- **FP-4, Buchführung für die Hauptsitzung:**
  - STATE.md: Zeilen 31 und 32 sowie die Blocker-Zeilen 261 bis 263 sind veraltet.
  - ROADMAP.md: Zeilen 237 und 458 zählen 26/28. Zeile 240 führt einen Doppeleintrag, die Zeilen 251 und 253 sind veraltet.
  - Meilenstein: STATE trägt "v1.0", im ROADMAP gibt es dazu keine Überschrift.
  - Frontmatter: 04-13 steht auf partial, 04-15 auf blocked, obwohl beide Runden geliefert sind.
  - WINDOWS.md: Die Einträge 2, 3, 5, 6, 7 und 8 sind erledigt. Eintrag 1 gehört zu AR-04-01, Eintrag 4 ist FP-3.

## Threat Model Coverage

| Threat | Disposition | Beleg |
|---|---|---|
| T-04-56 (Phase gilt als fertig, obwohl eine Leckklasse fehlt) | mitigate | strenger Lauf als Test auf dem echten Zoo, Torbericht je Erfolgskriterium, Z07 benannt und vom Owner entschieden |
| T-04-57 (Restwirkung nur dokumentiert, nicht entschieden) | mitigate | je Eintrag wörtlicher Owner-Entscheid mit Datum und Bedingung für Neubewertung; das gemeinsame Ok ist als gemeinsames Ok festgehalten |

## Known Stubs

Keine.

## Threat Flags

Keine neue Oberfläche. Die neuen Tests lesen nur den Zoo im Baum und `04-GATE.md`. Sie schreiben nur in tmp_path und nennen keinen Markerwert.

## Requirements

LEAK-04 und REL-01 bleiben offen in REQUIREMENTS.md. LEAK-04 verlangt den Mutationstest mit Prüfer-Recall 100 % als Release-Gate (Phase 5), und Z07 fehlt noch im Manifest. Ob die Hauptsitzung REL-01 nach dem Phasenabschluss abhakt, entscheidet sie.

## Self-Check: PASSED

- FOUND: 04-GATE.md, 04-ACCEPTED-RISKS.md, backend/tests/test_zoo_manifest.py
- FOUND: 9dfc039, e088e25, 74e3c61 als Vorfahren von HEAD
- Keine Gedankenstriche U+2013/U+2014 und kein Kanarienpräfix in GATE, Register und SUMMARY
