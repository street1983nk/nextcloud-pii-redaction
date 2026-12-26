---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 39
subsystem: testing
tags: [leck-zoo, z07, runner, push-tor, secure-phase]
requires: [04-37, 04-38, 04-40]
provides: [z07_runner, Push a322839, Nachtrag T-04-111 und T-04-112]
requirements-completed: []
completed: 2026-12-26
status: complete
---

# Phase 4 Plan 39: Z07 am Runner Summary

**Z07 ist am echten Runner auf amd64 und arm64 mit Tesseract 5.5.0 belegt, alle sieben Workflows von a322839 sind im ersten Versuch grün.**

## Ergebnis

- **secure-phase (Task 1):** dritter Durchgang auf f6dc4d1, `threats_open: 0`, Commit a322839.
- **Vorprüfung (Task 2):** Vollsuite in drei Teilen 5031 passed, 377 skipped, zusammen 5408 gesammelt, je Exit 0; ruff, ruff format, pyright latest, vulture Exit 0; `check_manifest.py --strict` Exit 0; Text-Tor 0 Treffer mit Positivkontrolle; 37 Commits, alle street1983nk mit k.cherif@outlook.de, 0 Trailer. shellcheck fehlt lokal und lief am Runner.
- **Freigabe:** Frage "Darf ich genau den Commit `a3228393a50a9366ea9df264be1d2ea562bfe401` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen?", Antwort des Owners wörtlich "Ja", 26.12.2026.
- **Push (Task 3):** 2026-12-26T10:50:32Z, origin/main danach gleich dem SHA.

| Workflow | Lauf | Ergebnis |
|---|---|---|
| Python gates | 51937114191 | success |
| Sandbox and network proof | 51937114080 | success |
| Deploy through HaRP | 51937114049 | success |
| PHP gates (SQLite und erstmals MariaDB) | 51937114051 | success |
| Multi-arch image | 51937114044 | success |
| Security scans | 51937114043 | success |
| OpenSSF Scorecard | 51937114003 | success |

Kein Lauf wurde neu gestartet.

## Z07 je Architektur (Lauf 51937114080)

| Feld | amd64 (Job 160579082522) | arm64 (Job 160579082222) |
|---|---|---|
| Engine | 5.5.0 | 5.5.0 |
| gespeichertes Bild gefunden | ja | ja |
| nach Zuschnitt gefunden | nein | nein |
| obere Textzeile lesbar | ja | ja |
| Kontrolle ohne Zuschnitt | ja | ja |

Die Zeile `ZOO-Z07` steht in beiden Protokollen. `reading_z07.py` lokal auf beiden Artefakten: Exit 0; Gegenprobe mit falscher Architektur: Exit 1.

## Abweichungen

1. **python.yml:** pytest läuft dort leise, einzelne PASSED-Zeilen gibt es nicht. Beleg ist stattdessen: 5088 passed, kein Z07-Fall unter den 19 übersprungenen, keine Zeile EngineRefusal, `PII_OCR_REQUIRED: 1`, Tesseract vor dem Testschritt installiert.
2. **pending_push_gate** wird nicht leer: T-04-113 verlangt die Re-Verifikation und bleibt bis dahin stehen.
3. Die Commit-Liste wurde dem Owner zusammengefasst gezeigt, nicht Zeile für Zeile.

## Offen

- Re-Verifikation der Phase 4 nach 04-41 bis 04-45.
- Neuer kleiner Fund: der Vergleich `pdf_actualtext` schläft in python.yml (`deferred-items.md`).

## Self-Check: PASSED
