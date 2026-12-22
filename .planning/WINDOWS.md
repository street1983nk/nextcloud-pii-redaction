---
schema_version: 1
open_count: 8
waived_count: 0
fixed_count: 0
total_count: 8
last_updated: 2026-12-22T01:54:18.061Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 4 | deviation | ci/zoo/build_mrc.py |  | MRC-Ersatz: Bildquelle ist das ODF-Vorschaubild statt des PNG-Exports (nogui hat keinen Bild-Exportfilter), der Ausschnitt ist groesserer Satz statt feinerer Abtastung (Grenze 6, AR-04-01) | open |  | 2026-12-19T12:09:28.585Z |  |
| 2 | 04 | unrun-verify | backend/tests/test_zoo_positive_controls.py |  | Containerfall test_tesseract_reads_the_pixel_only_value_and_the_verdict_is_a_leak ist geschrieben, aber nicht gemessen: tesseract fehlt auf dieser Maschine und es wurde nicht gepusht, Beleg in Plan 04-18 | open |  | 2026-12-22T00:35:26.523Z |  |
| 3 | 04 | unmet-truth | ci/zoo/manifest.stage_a.json |  | Zoo-Klassen pdf_signature (Z05) und pdf_incremental (P2) fehlen: Task 1 von Plan 04-13 ist ein offenes blocking-human-Tor zum Signierwerkzeug, Erfolgskriterium 2 ist nur auf der Messseite belegt | open |  | 2026-12-22T00:35:26.888Z |  |
| 4 | 04 | unmet-truth | ci/corpus/ci_corpus.json |  | CI-Korpus traegt 11 von 12 Dokumenten: die Zelle ci/fr/pdf_scan bleibt leer, weil fra.traineddata in keinem durchsuchten Verzeichnis lag (Owner-Entscheid 22.12.: Modell beschafft, Erzeuger muss noch einmal laufen) | open |  | 2026-12-22T00:54:18.775Z |  |
| 5 | 04 | unrun-verify | ci/zoo/manifest.acrobat.json |  | Z19 pdf_acrobat_sanitize: Acrobat-Runde nicht gelaufen, Acrobat war am 22.12.2026 nicht installiert (Owner beschafft es); Testfaelle ueberspringen mit Grund, check_manifest --strict nennt die Klasse offen | open |  | 2026-12-22T00:55:29.066Z |  |
| 6 | 04 | unrun-verify | ci/zoo/manifest.acrobat.json |  | Z20 pdf_acrobat_incremental: Acrobat-Runde nicht gelaufen; e2_scan.py aus Plan 04-13 liegt seit dem Zusammenfuehren vor, es fehlt also nur noch die Datei aus fremder Hand | open |  | 2026-12-22T00:55:29.450Z |  |
| 7 | 04 | deviation | ci/annotate/ask_models.py |  | Kein PDF-Leser in ask_models.document_text: docx und odt liest das Modul selbst, fuer pdf weist es das Format ab und nennt Plan 04-20, der ci/pdf_text.py als reader hereinreicht; der Holdout-Satz enthaelt pdf_text und pdf_scan, 04-20 braucht ihn also zwingend | open |  | 2026-12-22T01:43:28.857Z |  |
| 8 | 04 | unrun-verify | .github/workflows/python.yml |  | Schritt 'Baseline report of the eval harness' (Plan 04-22) ist nur lokal nachgestellt, nie auf einem GitHub-Laeufer gelaufen | open |  | 2026-12-22T01:54:18.061Z |  |

````json
[
  {
    "id": 1,
    "kind": "deviation",
    "phase": "4",
    "file": "ci/zoo/build_mrc.py",
    "line": null,
    "description": "MRC-Ersatz: Bildquelle ist das ODF-Vorschaubild statt des PNG-Exports (nogui hat keinen Bild-Exportfilter), der Ausschnitt ist groesserer Satz statt feinerer Abtastung (Grenze 6, AR-04-01)",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-19T12:09:28.585Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 2,
    "kind": "unrun-verify",
    "phase": "04",
    "file": "backend/tests/test_zoo_positive_controls.py",
    "line": null,
    "description": "Containerfall test_tesseract_reads_the_pixel_only_value_and_the_verdict_is_a_leak ist geschrieben, aber nicht gemessen: tesseract fehlt auf dieser Maschine und es wurde nicht gepusht, Beleg in Plan 04-18",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:35:26.523Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 3,
    "kind": "unmet-truth",
    "phase": "04",
    "file": "ci/zoo/manifest.stage_a.json",
    "line": null,
    "description": "Zoo-Klassen pdf_signature (Z05) und pdf_incremental (P2) fehlen: Task 1 von Plan 04-13 ist ein offenes blocking-human-Tor zum Signierwerkzeug, Erfolgskriterium 2 ist nur auf der Messseite belegt",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:35:26.888Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 4,
    "kind": "unmet-truth",
    "phase": "04",
    "file": "ci/corpus/ci_corpus.json",
    "line": null,
    "description": "CI-Korpus traegt 11 von 12 Dokumenten: die Zelle ci/fr/pdf_scan bleibt leer, weil fra.traineddata in keinem durchsuchten Verzeichnis lag (Owner-Entscheid 22.12.: Modell beschafft, Erzeuger muss noch einmal laufen)",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:54:18.775Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 5,
    "kind": "unrun-verify",
    "phase": "04",
    "file": "ci/zoo/manifest.acrobat.json",
    "line": null,
    "description": "Z19 pdf_acrobat_sanitize: Acrobat-Runde nicht gelaufen, Acrobat war am 22.12.2026 nicht installiert (Owner beschafft es); Testfaelle ueberspringen mit Grund, check_manifest --strict nennt die Klasse offen",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:55:29.066Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 6,
    "kind": "unrun-verify",
    "phase": "04",
    "file": "ci/zoo/manifest.acrobat.json",
    "line": null,
    "description": "Z20 pdf_acrobat_incremental: Acrobat-Runde nicht gelaufen; e2_scan.py aus Plan 04-13 liegt seit dem Zusammenfuehren vor, es fehlt also nur noch die Datei aus fremder Hand",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:55:29.450Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 7,
    "kind": "deviation",
    "phase": "04",
    "file": "ci/annotate/ask_models.py",
    "line": null,
    "description": "Kein PDF-Leser in ask_models.document_text: docx und odt liest das Modul selbst, fuer pdf weist es das Format ab und nennt Plan 04-20, der ci/pdf_text.py als reader hereinreicht; der Holdout-Satz enthaelt pdf_text und pdf_scan, 04-20 braucht ihn also zwingend",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T01:43:28.857Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 8,
    "kind": "unrun-verify",
    "phase": "04",
    "file": ".github/workflows/python.yml",
    "line": null,
    "description": "Schritt 'Baseline report of the eval harness' (Plan 04-22) ist nur lokal nachgestellt, nie auf einem GitHub-Laeufer gelaufen",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T01:54:18.061Z",
    "resolved_at": null,
    "milestone": "v1.0"
  }
]
````
