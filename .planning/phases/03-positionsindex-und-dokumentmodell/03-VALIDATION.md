---
phase: 3
slug: positionsindex-und-dokumentmodell
status: planned
nyquist_compliant: true
wave_0_complete: false
created: 2026-12-16
---

# Phase 3 , Validation Strategy

> Per-phase validation contract for feedback sampling during execution. Quelle: 03-RESEARCH.md "Validation Architecture" (Test-Map) und die Pläne 03-01 bis 03-18.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (backend, .venv, asyncio_mode auto, Marker container und linux), phpunit 11.5.x (php/, nur CI), TypeScript-Prüfung und Playwright (ci/playwright, CI), Workflow-Gates (test_workflows.py, test_workflow_pins.py), Container-Suite `pytest -m container` in sandbox.yml |
| **Config file** | backend/pyproject.toml `[tool.pytest.ini_options]`, backend/tests/conftest.py (Sammel-Hook: container nur mit PII_IN_CONTAINER=1, linux nur auf Linux), php/phpunit.xml, ci/playwright/playwright.config.ts |
| **Quick run command** | `cd backend && uv run pytest -q tests/test_index_*.py` |
| **Full suite command** | `cd backend && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright && uv run vulture && uv run pytest -q > ../ci/out/pytest-full.txt; echo $?` (Ausgabe in Datei, echter Exit-Code) |
| **Estimated runtime** | lokal einige Minuten; OCR, LibreOffice, Jail-Messungen, phpunit und Playwright nur in CI |
| **Besonderheit** | Tesseract und LibreOffice fehlen lokal (Windows): OCR-Belege, LibreOffice-Fixtures und Profil-Leitern laufen nur in sandbox.yml (03-14). Fixtures entstehen ohne PyMuPDF (03-01, Gegenprobe-Regel), Markierungen in Meldungen nur als Fingerabdruck. Keine Binärdateien im Repo. |

---

## Sampling Rate

- **After every task commit:** Quick run der berührten `test_index_*.py` bzw. des berührten Testmoduls
- **After every plan wave:** Full suite (backend) plus Workflow-Gates
- **Nach Welle 8 (03-17 Task 1):** Push nach Freigabe, sandbox.yml (amd64, arm64), deploy-harp.yml (inkl. hints.sh, canary.sh, Playwright) und php.yml grün
- **Before `/gsd:verify-work`:** Full suite grün, Profile gemessen und entschieden (03-17), UI abgenommen (03-18), danach `/gsd:secure-phase`
- **Max feedback latency:** 240 seconds (lokal)

---

## Requirement -> Test Map (aus 03-RESEARCH.md, auf Pläne abgebildet)

| Req ID | Behavior | Test Type | Automated Command | Plan |
|--------|----------|-----------|-------------------|------|
| DOC-01 | Rundweg PDF: Spanne -> Flächen -> Tinte im PNG, Drehung 0/90/180/270, CropBox versetzt | unit | `cd backend && uv run pytest -q tests/test_index_roundtrip.py` | 03-09 |
| DOC-01 | DOCX/ODT: jeder Textknoten aller Teile hat Anker, Anker -> Text identisch | unit | `cd backend && uv run pytest -q tests/test_index_office.py` | 03-06 |
| DOC-01 | Vorschau-PDF-Index und Kandidatenliste (nur vorbereitet) | unit + container | `cd backend && uv run pytest -q tests/test_index_candidates.py tests/test_index_worker.py` | 03-07, 03-11, 03-14 |
| DOC-02 | Ligatur, U+00AD, NBSP, ZWSP/ZWJ/BOM, kombinierende Zeichen: normalisiert gefunden, Rückabbildung inkl. entfallener Zeichen | unit (Eigenschaftstest) + container | `cd backend && uv run pytest -q tests/test_index_normalize.py tests/test_index_pdf.py` | 03-02, 03-09, 03-14 |
| DOC-03 | je Hinweistyp Positivfixture und Gegenstück ohne Fehlalarm | unit | `cd backend && uv run pytest -q tests/test_index_pdf.py tests/test_index_office.py tests/test_index_office_display.py` | 03-06, 03-07, 03-09 |
| DOC-03 | Hinweise klartextfrei bis in die DB, Sperre serverseitig | unit + CI | `cd backend && uv run pytest -q tests/test_php_schema.py tests/test_runner.py -k hints`, phpunit, ci/hints.sh | 03-08, 03-10, 03-13, 03-15 |
| DOC-03 | Sammelbereich, Haken, Sperre, Texte DE/EN/FR | Playwright + Vertragstor | `cd backend && uv run pytest -q tests/test_playwright_contract.py tests/test_trilingual.py`, CI Playwright | 03-10, 03-16, 03-18 |
| DOC-04 | Bild mit Markierung in Text-PDF -> Index mit Herkunft ocr, Wortbox im Bildbereich | container + CI | `pytest -m container tests/test_container_index.py` (sandbox.yml), ci/hints.sh (Blockschrift) | 03-12, 03-14, 03-15 |
| DOC-04 / D-03-05 | Bild in DOCX/ODT über Vorschau-PDF | container | sandbox.yml | 03-14 |
| D-03-03 | Index nach fail/abort/purge weg, Kanarienwert im Volume nach purge in UTF-8 und UTF-32LE nicht auffindbar | unit + CI | `cd backend && uv run pytest -q tests/test_runner.py tests/test_index_store.py tests/test_ci_hints.py` | 03-05, 03-13, 03-15 |

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 03-01-1 | 01 | 1 | DOC-01..04 | T-03-01, T-03-02 | PDF-Fixtures ohne PyMuPDF, Markierung nur als Fingerabdruck | unit | `cd backend && uv run pytest -q tests/test_ci_index_fixtures.py` | ❌ W0 | ⬜ pending |
| 03-01-2 | 01 | 1 | DOC-01, DOC-03 | T-03-01 | DOCX/ODT-Fixtures als rohes XML | unit | `cd backend && uv run pytest -q tests/test_ci_index_fixtures.py` | ❌ W0 | ⬜ pending |
| 03-02 | 02 | 1 | DOC-02 | T-03-03, T-03-04 | Rückabbildung inkl. entfallener Zeichen, kein search_for | tdd | `cd backend && uv run pytest -q tests/test_index_model.py tests/test_index_normalize.py` | ❌ W0 | ⬜ pending |
| 03-03-1 | 03 | 1 | DOC-03 | T-03-05 | Texte nur Art, Seite, Zahl | doc-check | `grep -c ... 03-TEXTS.md` (Plan) | ❌ W0 | ⬜ pending |
| 03-03-2 | 03 | 1 | DOC-03 | T-03-05 | Owner-Freigabe, F1 bis F3 | manual | Checkpoint | - | ⬜ pending |
| 03-04-1 | 04 | 1 | DOC-03 | T-03-07 | dpi-Deckel je Seite | unit | `cd backend && uv run pytest -q tests/test_render.py` | ✅ | ⬜ pending |
| 03-04-2 | 04 | 1 | DOC-03 | T-03-06 | Seite n nur über page_file(n) | unit | `cd backend && uv run pytest -q tests/test_api_routes.py tests/test_runner.py` | ✅ | ⬜ pending |
| 03-05 | 05 | 2 | DOC-01 | T-03-08, T-03-09, T-03-10 | eine Flächenfunktion, Ablage 0600, append_unit atomar | tdd | `cd backend && uv run pytest -q tests/test_index_geometry.py tests/test_index_store.py` | ❌ W0 | ⬜ pending |
| 03-06-1 | 06 | 2 | DOC-01 | T-03-11, T-03-12 | nur parse_part, Lesedeckel | unit | `cd backend && uv run pytest -q tests/test_index_office.py` | ❌ W0 | ⬜ pending |
| 03-06-2 | 06 | 2 | DOC-03 | T-03-13 | Metadaten-Hinweise ohne Text | unit | `cd backend && uv run pytest -q tests/test_index_office.py` | ❌ W0 | ⬜ pending |
| 03-08-1 | 08 | 2 | DOC-03 | T-03-17 | Listen im Gleichstand | unit | `cd backend && uv run pytest -q tests/test_model.py tests/test_php_schema.py` | ✅ | ⬜ pending |
| 03-08-2 | 08 | 2 | DOC-03 | T-03-17 | Tabelle ohne Klartextspalten | unit | `cd backend && uv run pytest -q tests/test_php_schema.py tests/test_php_gates.py` | ✅ | ⬜ pending |
| 03-08-3 | 08 | 2 | DOC-03 | T-03-18 | ackReview prüft Hinweise, Wiederanalyse ersetzt Liste | unit + CI | test_php_gates lokal, phpunit in php.yml | ✅ | ⬜ pending |
| 03-07-1 | 07 | 3 | DOC-03 | T-03-14, T-03-15 | Stilkette, Zyklusschutz | unit | `cd backend && uv run pytest -q tests/test_index_office_display.py` | ❌ W0 | ⬜ pending |
| 03-07-2 | 07 | 3 | DOC-01 | T-03-16 | Kandidaten nur Material | unit | `cd backend && uv run pytest -q tests/test_index_candidates.py` | ❌ W0 | ⬜ pending |
| 03-09-1 | 09 | 3 | DOC-01..03 | T-03-19, T-03-20 | INFINITE_RECT, OCG- und ActualText-Zweitlauf | unit | `cd backend && uv run pytest -q tests/test_index_pdf.py` | ❌ W0 | ⬜ pending |
| 03-09-2 | 09 | 3 | DOC-03, DOC-04 | T-03-19 | Metadaten, OCR-Kandidaten | unit | `cd backend && uv run pytest -q tests/test_index_pdf.py` | ❌ W0 | ⬜ pending |
| 03-09-3 | 09 | 3 | DOC-01 | T-03-21 | Rundweg auf Pixelebene mit Selbsttest | unit | `cd backend && uv run pytest -q tests/test_index_roundtrip.py` | ❌ W0 | ⬜ pending |
| 03-10-1 | 10 | 3 | DOC-03 | T-03-22, T-03-23, T-03-25 | Sperre serverseitig, Seitenbild n rechtegeprüft | unit + CI | test_php_gates lokal, phpunit in php.yml | ✅ | ⬜ pending |
| 03-10-2 | 10 | 3 | DOC-03 | T-03-24 | kein v-html, Worttabelle | build | `cd php && npm run typecheck && npm run build` | ✅ | ⬜ pending |
| 03-10-3 | 10 | 3 | DOC-03 | T-03-05 | Kataloge im Gleichstand | unit | `cd backend && uv run pytest -q tests/test_trilingual.py tests/test_public_texts.py tests/test_ui_assets.py` | ✅ | ⬜ pending |
| 03-11-1 | 11 | 4 | DOC-01..03 | T-03-27 | Antwort nur Wörter und Zahlen | unit | `cd backend && uv run pytest -q tests/test_index_worker.py` | ❌ W0 | ⬜ pending |
| 03-11-2 | 11 | 4 | DOC-01 | T-03-26, T-03-28 | Profil index, deny_connect | unit | `cd backend && uv run pytest -q tests/test_jail_profiles.py tests/test_memory_guard.py tests/test_child.py` | ✅ | ⬜ pending |
| 03-12-1 | 12 | 5 | DOC-04 | T-03-29, T-03-31 | tessdata explizit, Ausfall wird Hinweis | unit | `cd backend && uv run pytest -q tests/test_index_ocr_worker.py` | ❌ W0 | ⬜ pending |
| 03-12-2 | 12 | 5 | DOC-04 | T-03-30 | Profil index_ocr | unit | `cd backend && uv run pytest -q tests/test_jail_profiles.py` | ✅ | ⬜ pending |
| 03-13-1 | 13 | 6 | DOC-03 | T-03-34 | Antwortprüfung, höchstens 200 Hinweise | unit | `cd backend && uv run pytest -q tests/test_runner.py tests/test_nc.py -k "hints or ocr or merge"` | ✅ | ⬜ pending |
| 03-13-2 | 13 | 6 | DOC-01, DOC-04 | T-03-32, T-03-33, T-03-35 | Grenztor, Löschung im Fehlerpfad, index_failed | unit | `cd backend && uv run pytest -q tests/test_runner.py tests/test_server_boundary.py` | ❌ W0 | ⬜ pending |
| 03-14-1 | 14 | 7 | DOC-04 | T-03-36 | Fixtures im Container, Gate | unit | `cd backend && uv run pytest -q tests/test_container_index_helpers.py tests/test_workflows.py` | ❌ W0 | ⬜ pending |
| 03-14-2 | 14 | 7 | DOC-02, DOC-04 | T-03-37, T-03-38 | OCR-Beleg mit Gegenprobe, Leitern | container | sandbox.yml (03-17) | ❌ W0 | ⬜ pending |
| 03-16-1 | 16 | 7 | DOC-03 | T-03-42 | expectNoCanary vor jedem Bild | build | `cd ci/playwright && npx tsc --noEmit -p tsconfig.json` | ✅ | ⬜ pending |
| 03-16-2 | 16 | 7 | DOC-03 | T-03-43 | Raster und Wortliste im Tor | unit | `cd backend && uv run pytest -q tests/test_playwright_contract.py` | ✅ | ⬜ pending |
| 03-15-1 | 15 | 8 | DOC-03, DOC-04 | T-03-39, T-03-48 | Volumensuche UTF-8 und UTF-32LE nachweislich treffsicher | unit | `cd backend && uv run pytest -q tests/test_ci_hints.py` | ❌ W0 | ⬜ pending |
| 03-15-2 | 15 | 8 | DOC-03 | T-03-40, T-03-41 | hints.sh vor canary.sh | unit + CI | `cd backend && uv run pytest -q tests/test_ci_hints.py tests/test_workflows.py` | ✅ | ⬜ pending |
| 03-17-1 | 17 | 9 | alle | T-03-46 | Push nur nach Freigabe | manual | Checkpoint | - | ⬜ pending |
| 03-17-2 | 17 | 9 | alle | T-03-44 | Messwerte vollständig | doc-check | python-Prüfung von 03-MEASUREMENTS.json (Plan) | ❌ W0 | ⬜ pending |
| 03-17-3 | 17 | 9 | alle | T-03-44, T-03-45 | gemessene Konstanten, RESIDUAL | manual + unit | Checkpoint, test_jail_profiles | - | ⬜ pending |
| 03-18-1 | 18 | 10 | DOC-03 | T-03-47 | gemeinsame Abnahme | manual | Checkpoint | - | ⬜ pending |

---

## Wave 0 Requirements

- [ ] Fixture-Bauer ohne PyMuPDF für versteckte PDF-Inhalte und DOCX/ODT-Fälle, inkl. OCR-Bild mit Pillow und Blockschrift ohne Pillow (03-01, Welle 1)
- [ ] Markierungstabelle und fingerprint() für Testausgaben (03-01)
- [ ] Testmodule test_index_*.py entstehen mit ihren Plänen (03-02, 03-05, 03-06, 03-07, 03-09, 03-11, 03-12)
- [ ] Container-Fixtures mit LibreOffice und Profilmessung index/index_ocr als Containertest (03-14)
- [ ] Hilfstest der Volumensuche gegen einen echten Test-Index (03-15)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Owner-Freigabe der Texte und Antworten F1 bis F3 | DOC-03, D-03-01 | Textfreigabe vor dem Bau ist Owner-Entscheid | Plan 03-03 Task 2 |
| Push-Freigaben je SHA | alle | Owner-Regel | Plan 03-17 Task 1 und 3 |
| Profilwerte, OCR-Schnitt, image_dropped, RESIDUAL | DOC-04, D-03-02 | Grenzen und Restrisiken entscheidet der Owner nach Messung | Plan 03-17 Task 3 |
| Gemeinsame UI-Abnahme per Playwright | DOC-03, D-03-01 | Owner-Regel UI-Abnahme | Plan 03-18 |

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies (Checkpoints ausgenommen)
- [x] Sampling continuity: no 3 consecutive tasks without automated verify
- [x] Wave 0 covers all MISSING references
- [x] No watch-mode flags
- [x] Feedback latency < 240s (lokal; Container-Beweise in CI)
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** pending (Ausführung)
