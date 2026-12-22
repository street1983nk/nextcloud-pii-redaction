---
schema_version: 1
open_count: 3
waived_count: 0
fixed_count: 0
total_count: 3
last_updated: 2026-12-22T00:29:49.292Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 4 | deviation | ci/zoo/build_mrc.py |  | MRC-Ersatz: Bildquelle ist das ODF-Vorschaubild statt des PNG-Exports (nogui hat keinen Bild-Exportfilter), der Ausschnitt ist groesserer Satz statt feinerer Abtastung (Grenze 6, AR-04-01) | open |  | 2026-12-19T12:09:28.585Z |  |
| 2 | 04 | unrun-verify | ci/zoo/manifest.acrobat.json |  | Z19 pdf_acrobat_sanitize: Acrobat-Runde nicht gelaufen, Acrobat am 22.12.2026 nicht installiert; Testfaelle ueberspringen mit Grund, check_manifest --strict nennt die Klasse offen | open |  | 2026-12-22T00:29:48.846Z |  |
| 3 | 04 | unrun-verify | ci/zoo/manifest.acrobat.json |  | Z20 pdf_acrobat_incremental: Acrobat-Runde nicht gelaufen; zusaetzlich fehlt ci/eval/e2_scan.py aus Plan 04-13 fuer das Urteil der Messseite | open |  | 2026-12-22T00:29:49.292Z |  |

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
    "file": "ci/zoo/manifest.acrobat.json",
    "line": null,
    "description": "Z19 pdf_acrobat_sanitize: Acrobat-Runde nicht gelaufen, Acrobat am 22.12.2026 nicht installiert; Testfaelle ueberspringen mit Grund, check_manifest --strict nennt die Klasse offen",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:29:48.846Z",
    "resolved_at": null,
    "milestone": "v1.0"
  },
  {
    "id": 3,
    "kind": "unrun-verify",
    "phase": "04",
    "file": "ci/zoo/manifest.acrobat.json",
    "line": null,
    "description": "Z20 pdf_acrobat_incremental: Acrobat-Runde nicht gelaufen; zusaetzlich fehlt ci/eval/e2_scan.py aus Plan 04-13 fuer das Urteil der Messseite",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:29:49.292Z",
    "resolved_at": null,
    "milestone": "v1.0"
  }
]
````
