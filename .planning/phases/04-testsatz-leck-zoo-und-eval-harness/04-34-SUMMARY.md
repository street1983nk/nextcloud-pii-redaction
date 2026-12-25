---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 34
subsystem: annotate-probe
status: complete
tags: [fremdmodelle, nutzungsbedingungen, lokale-probe, T-04-97, T-04-98]
requires:
  - 04-31
provides:
  - 04-TERMS.md Abschnitt 7 (Hugging Face und Mistral)
  - Nachtrag der gelaufenen Arme in 04-20-SUMMARY.md
  - lokale Probe nur mit den drei Armen der zwei Anbieter aus D-04-05
affects:
  - 04-SECURITY.md Befund "Dritter Fremdanbieter in der lokalen Probe"
tech-stack:
  added: []
  patterns: []
key-files:
  created: []
  modified:
    - ci/annotate/ask_models.py
    - ci/annotate/probe_local.py
    - backend/tests/test_ci_annotate.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-TERMS.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-20-SUMMARY.md
  deleted:
    - backend/tests/fixtures/annotate/response.mistral-large-4-1t-a52b.json
decisions:
  - "Weg A: Bedingungen nachgetragen und Arm entfernt (Owner 25.12.2026, 'Ja')"
  - "Die Antwortform chat und das Feld api_name nutzte nur der Router-Arm; beide sind mit ihm entfernt"
metrics:
  duration: "rund 30 min"
  completed: 2026-12-25
actuals:
  tokens: 9056
  tasks: 3
  commits: 3
plan_head_before: 7bfbe3a2526fc4f6c90fce0944776536de2cb049
plan_head_after: b9ea23315b4d68e638b0945d592ef6ae57d0c3e4
---

# Phase 4 Plan 34: Dritter Anbieter der lokalen Probe Summary

Der Befund "Dritter Fremdanbieter in der lokalen Probe" ist geschlossen: was am 24.12.2026 über den Hugging-Face-Router an Mistral ging, steht aus `probe.json` und `failure.json` gegengeprüft in 04-20-SUMMARY.md (3 Anfragen, 2 Dokumente des Entwicklungsteils, 0,121766 $), die Bedingungen beider Firmen stehen nachträglich gelesen, wörtlich und mit Fassungsdatum in 04-TERMS.md Abschnitt 7, und die Probe kennt nur noch gpt, gemini-low und gemini-high.

## Task 1: Owner-Entscheid

Owner-Freigabe vom 25.12.2026, Sammelfrage der Hauptsitzung "Gibst du die vier Punkte frei?", Antwort wörtlich "Ja". Daraus für diesen Plan: Weg A, also die Bedingungen des HF-Routers (Mistral) in 04-TERMS.md nachtragen, den Nachtrag in 04-20-SUMMARY.md schreiben und den Arm aus `ci/annotate/probe_local.py` entfernen (Task 3).

## Task 2: Nachtrag und Bedingungen (b9ea233)

- Gegenprüfung nur an Kennungen und Zahlen: ein eigenes Leseskript gab je JSON-Feld nur Schlüssel, Zahlen und kurze Kennungen aus und verdeckte jeden längeren Text. Die Zahlen der Hauptsitzung stimmen: Probe 1 Aufruf 1 `de-dev-docx-bescheid-01` IncompleteRead, 0,0 $; Probe 2 zwei Aufrufe, finish stop 0,048649 $ und finish length (32768 Ausgabe-Token, davon 32767 Denk-Token) 0,073117 $, zusammen 0,121766 $; gesamt 0,970122 $ bei Deckel 1,20 $.
- 04-TERMS.md Abschnitt 7 mit Tabelle H1 bis H5 und M1 bis M4, je Seite am 25.12.2026 abgerufen (nur öffentliche Rechtsseiten per GET, kein API-Aufruf, keine Anmeldung, keine Angabe zum Owner), Zitate englisch, Lesart gekennzeichnet; offen benannt, dass die Bedingungen erst nach beiden Proben gelesen wurden und dass keine Seite sagt, welche Bedingungen von Mistral für Anfragen über den Router gelten.
- Akzeptanz: `^## 7\.` in 04-TERMS.md 1, "Nachtrag 25.12.2026: welche Arme" in 04-20-SUMMARY.md 1, Gedankenstriche in beiden Dateien 0 (Positivkontrolle der Suche an einer eigenen Probezeile: 1 Treffer); test_public_artifacts.py 4 passed.

## Task 3: Arm entfernt (7f6fe09 rot, 135b3a3 grün)

| Commit | Inhalt |
|--------|--------|
| 7f6fe09 | Tests zuerst: arms() genau drei, `--arms mistral` abgewiesen, jeder Host und jeder Gültigkeitsabruf in ALLOWED_HOSTS, keine Quelle nennt den Router, Probefälle auf drei Arme (19 rot) |
| 135b3a3 | MISTRAL, Antwortform chat (Körper, Leser, usage, finish, Gültigkeitsabruf) und `api_name` aus ask_models.py, Arm aus probe_local.py, Fixture gelöscht |

Akzeptanz: `huggingface` in ask_models.py 0, in test_ci_annotate.py 0 (das Suchwort im neuen Test ist zusammengesetzt, damit der Zähler gilt), Fixture fehlt. Der Kommentar bei `TransferFailed` nennt den Befund weiter als Tatsache und den Arm als entfernt. Die Aussagen der Probefälle bleiben: Kostenbremse über alle Arme (jetzt reißt sie beim Arm gpt), Abbruch neben jedem Weg des Holdout-Schlüssels, Ausgabe außerhalb des Baums, Diagnose eines abgebrochenen Arms (jetzt am Arm gpt).

Mutationsproben (Sicherungskopie, sha256 der Rückstellung geprüft):

| Mutation | Eingriff | Rote Tests |
|----------|----------|-----------|
| S1 | Gültigkeitsabruf des Arms gpt an einen fremden Host | 10 |
| S2 | Kommentar mit dem Routernamen in probe_local.py | 1 |
| S3 | vierter Arm in arms() | 5 |

## Gates (Datei mit echtem Exit-Code)

| Gate | Ergebnis |
|------|----------|
| Vollsuite `pytest -q -rs -m "not container" -x`, `PII_TESTSET_DIR` leer | 4943 passed, 83 skipped, Exit 0 |
| `ruff check . ../ci ../scripts` | Exit 0 |
| `ruff format --check . ../ci ../scripts` | Exit 0 |
| pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, Exit 0 |
| vulture | Exit 0 |

Kein Workflow und kein Shellskript berührt.

## Deviations from Plan

**1. [Rule 1] Zahl der Gültigkeitsabrufe in einem bestehenden Fall**
- `test_the_probe_stops_before_any_paid_call_when_a_document_is_unreadable` erwartete drei Gültigkeitsabrufe; im Rot-Commit übersehen, im Grün-Commit auf zwei gesetzt (zwei Anbieter, zwei Abrufe).

**2. Antwortform chat mit entfernt**
- Der Plan erlaubt es ausdrücklich, wenn kein Modell sie mehr nutzt; das traf zu (nur der Router-Arm hatte `kind="chat"`). Mit ihr ging das Feld `api_name`.

## Threat Flags

Keine neue Fläche; T-04-98 ist durch das Entfernen gemindert, T-04-97 durch Abschnitt 7.

## Known Stubs

Keine.

## Self-Check: PASSED

- 04-TERMS.md trägt Abschnitt 7, 04-20-SUMMARY.md den Nachtrag, die Fixture fehlt
- Commits 7f6fe09, 135b3a3 und b9ea233: Vorfahren von HEAD
