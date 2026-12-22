---
schema_version: 1
open_count: 2
waived_count: 0
fixed_count: 0
total_count: 2
last_updated: 2026-12-22T00:47:03.315Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 4 | deviation | ci/zoo/build_mrc.py |  | MRC-Ersatz: Bildquelle ist das ODF-Vorschaubild statt des PNG-Exports (nogui hat keinen Bild-Exportfilter), der Ausschnitt ist groesserer Satz statt feinerer Abtastung (Grenze 6, AR-04-01) | open |  | 2026-12-19T12:09:28.585Z |  |
| 2 | 04 | unmet-truth | ci/corpus/ci_corpus.json |  | CI-Korpus traegt 11 von 12 Dokumenten: die Zelle ci/fr/pdf_scan bleibt leer, weil fra.traineddata in keinem durchsuchten Verzeichnis liegt (Owner-Entscheid offen) | open |  | 2026-12-22T00:47:03.315Z |  |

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
    "kind": "unmet-truth",
    "phase": "04",
    "file": "ci/corpus/ci_corpus.json",
    "line": null,
    "description": "CI-Korpus traegt 11 von 12 Dokumenten: die Zelle ci/fr/pdf_scan bleibt leer, weil fra.traineddata in keinem durchsuchten Verzeichnis liegt (Owner-Entscheid offen)",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-22T00:47:03.315Z",
    "resolved_at": null,
    "milestone": "v1.0"
  }
]
````
