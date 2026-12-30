---
phase: "5"
slug: "unabhaengiger-leck-pruefer"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-30"
---

# Phase 5, Prüfstrategie

> Vertrag für die Rückmeldung während der Ausführung. Quelle: RESEARCH.md "Validation Architecture" und die
> Pläne 05-01 bis 05-28 (Stand 30.12.2026, nach der Planprüfung). Den Stand der Spalten pflegt der Phasenlauf,
> `nyquist_compliant` setzt `/gsd-validate-phase 5`.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.2.0 (backend), phpunit 11.5.x (php, nur im Container), TypeScript-Prüfung und Playwright (ci/playwright) |
| **Config file** | `backend/pyproject.toml` (Marker `container`, `linux`, ab 05-20 `zoo`), `php/phpunit.xml`, `ci/playwright/playwright.config.ts` |
| **Quick run command** | `cd backend && uv run pytest -q tests/test_leakcheck_*.py` |
| **Full suite command** | `cd backend && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && uv run pyright && uv run vulture` |
| **Zoo-Lauf** | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q -m zoo` (Vorrat aus `ci/zoo/local_stock.sh`, 05-20) |
| **Container-Lauf** | `bash ci/zoo/container_tests.sh tests/<Modul>.py` (05-20), lokal nur amd64 und nur mit freiem Docker-Strang; derselbe Aufruf mit Marker `container` in `sandbox.yml` auf amd64 und arm64. Übersprungene oder null gelaufene Fälle sind ein Fehler |
| **Vermerk je Befehl** | jeder `<automated>`-Befehl trägt im Plan `<fails_when>` und `[VALIDATED: bash -n exit 0]` oder `[UNVALIDATABLE: Grund]`; bash -n belegt nur, dass die Zeile lesbar ist, nicht dass ihr Ziel schon steht |
| **Estimated runtime** | ungemessen, auch die volle Einheitsmenge; sie steht deshalb je Plan nur in der letzten Task (05-17 zweimal, weil dazwischen Werte gesetzt werden). Der erste Lauf trägt den Wert nach |

---

## Sampling Rate

- **Nach jedem Commit:** Schnelllauf plus die Testmodule der Task
- **Nach jeder Welle:** volle Einheitsmenge und, ab Welle 3, der Zoo-Lauf; Ausgabe in eine Datei, Exit-Code lesen
- **Nach Welle 10:** lokaler Containerlauf mit dem Recall-Tor, danach Push-Frage in 05-17
- **Vor `/gsd-verify-work`:** alle Workflows eines freigegebenen SHA grün, amd64 und arm64
- **Höchste Wartezeit auf Rückmeldung:** 60 Sekunden für den Schnelllauf

---

## Requirement -> Test Map

| Req ID | Verhalten | Test | Plan |
|--------|-----------|------|------|
| LEAK-01 | `leakcheck/` zieht transitiv kein pymupdf, fitz, pikepdf, lxml und nichts aus index, redact, detect, ci/zoo, ci/eval; mit Positivkontrolle | `tests/test_leakcheck_boundary.py` | 05-06 |
| LEAK-01 | jedes Kind meldet geladene Module, verbotene führen zu failed | `tests/test_leakcheck_boundary.py`, `tests/test_container_leakcheck.py` | 05-06, 05-13, 05-16 |
| LEAK-02 | je Schicht ein Fund, den nur sie macht, mit Gegenstück (`ONLY_LAYER` in `tests/leak_markers.py`) | `tests/test_leakcheck_*_zoo.py`, Tor in `tests/test_container_leakcheck_zoo.py` | 05-03, 05-07 bis 05-10, 05-21 bis 05-23, 05-18 |
| LEAK-02 | Text in jedem Strom wird gelesen, auch als Glyphen-Nummern einer gelöschten Seite, oder der Strom ist ein Strukturfund | `tests/test_leakcheck_glyphs.py`, `tests/test_leakcheck_objects.py`, `tests/test_leakcheck_raw.py` | 05-28, 05-07 |
| LEAK-02 | jeder Anhang stoppt die Ausgabe (D-05-14), auch ohne gesuchten Wert | `tests/test_leakcheck_raw.py`, `tests/test_leakcheck_pypdf.py`, `tests/test_leakcheck_office.py`, `tests/test_leakcheck_run.py` | 05-07, 05-08, 05-10, 05-13 |
| LEAK-02 | jedes Bild wird gelesen oder ist unverifiable, eine fehlende Sprache macht die Schicht ungültig | `tests/test_leakcheck_images.py`, `tests/test_leakcheck_pixel.py` | 05-23, 05-09 |
| LEAK-03 | Seiten ohne lesbares Wort stehen als Hinweis in Bericht, Tabelle und Status | `tests/test_leakcheck_report.py`, phpunit | 05-05, 05-12, 05-25, 05-15 |
| LEAK-02 | Altrevision unabhängig von der Dateigröße, saubere Hybrid- und linearisierte Dateien ohne Fund | `tests/test_leakcheck_revisions*.py` | 05-22 |
| LEAK-02 | Positionsregel, kurze Werte, abgelehnte Vorkommen | `tests/test_leakcheck_match.py` | 05-11 |
| LEAK-03 | dreizehn Fehlerwege ohne Ausgabe, eine setzende Stelle, kein Schalter | `tests/test_leakcheck_failclosed.py` | 05-24 |
| LEAK-03 | Ergebnis dauerhaft in der PHP-App, ohne Klartext | phpunit, `tests/test_php_schema.py` | 05-12, 05-25 |
| LEAK-04 | Recall 100 Prozent je Leckklasse und Kanal, Gegenstücke sauber, als Tor in CI | `tests/test_container_leakcheck_zoo.py`, `tests/test_workflows.py` | 05-18 |

---

## Per-Task Verification Map

Zeile "Datei vorhanden": "ja" heißt, die genannten Testmodule stehen heute im Baum; "nein" heißt, die Task legt sie als ersten Schritt an (Test zuerst).

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | Datei vorhanden | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-----------------|--------|
| 05-01-01 | 01 | 1 | LEAK-01 | T-05-01 bis 03, T-05-63 | Die Sandbox lädt beim Import kein Dokumentmodell mehr, und die Werte sind unverändert. | unit | `cd backend && uv run pytest -q tests/test_config.py tests/test_index_store.py tests/test_jail_profiles.py tests/test_index_worker.py tests/test_index_ocr_worker.py && uv run ruff check --no-cache . && uv run ruff format --check --no-cache .` | ja | offen |
| 05-01-02 | 01 | 1 | LEAK-01 | T-05-01 bis 03, T-05-63 | Ein Kind außerhalb von workers/ ist startbar, und keine bestehende Zusage ist gelockert. | unit | `cd backend && uv run pytest -q tests/test_child.py tests/test_runner.py && uv run pytest -q --collect-only -m container && uv run ruff check --no-cache . && uv run pyright` | ja | offen |
| 05-01-03 | 01 | 1 | LEAK-01 | T-05-01 bis 03, T-05-63 | Jedes Prüfer-Kind hat vor seinem Bau ein Profil mit ehrlich gekennzeichnetem Startwert, und der Server lädt kein Dokumentmodell außer den Wortlisten. | unit | `cd backend && uv run pytest -q tests/test_jail_profiles.py tests/test_server_boundary.py && uv run pytest -q -m "not container" && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && uv run pyright && uv run vulture` | ja | offen |
| 05-02-01 | 02 | 1 | LEAK-01, LEAK-02 | T-05-04 bis 05, T-05-64, T-05-SC | Die Angaben aus D-05-08 sind an der Registry bestätigt. | unit | `f=.planning/phases/05-unabhaengiger-leck-pruefer/05-PACKAGES.md; grep -q "5.15.2" "$f" && grep -q "D-05-13" "$f" && test "$(grep -cE '[0-9a-f]{64}' "$f")" -ge 2` | nein | offen |
| 05-02-02 | 02 | 1 | LEAK-01, LEAK-02 | T-05-04 bis 05, T-05-64, T-05-SC | Die vier Pakete sind in der Laufzeit gepinnt, gesperrt und nur dem Prüfer erlaubt. | unit | `cd backend && uv run pytest -q tests/test_dependencies.py && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && uv run pyright` | ja | offen |
| 05-03-01 | 03 | 1 | LEAK-01, LEAK-02 | T-05-06 bis 08 | Die Grundfälle für PDF stehen mit bekannter Lage und Positivkontrolle. | unit | `cd backend && uv run pytest -q tests/test_ci_leak_fixtures.py && uv run ruff check --no-cache . ../ci/make_leak_fixtures.py && uv run ruff format --check --no-cache . ../ci/make_leak_fixtures.py` | nein | offen |
| 05-03-02 | 03 | 1 | LEAK-01, LEAK-02 | T-05-06 bis 08 | Jede Schicht hat eine Datei, an der sie allein beweisen muss, dass sie sieht. | unit | `cd backend && uv run pytest -q tests/test_ci_leak_fixtures.py && uv run ruff check --no-cache . ../ci/make_leak_fixtures.py && uv run ruff format --check --no-cache . ../ci/make_leak_fixtures.py && uv run pyright` | nein | offen |
| 05-03-03 | 03 | 1 | LEAK-01, LEAK-02 | T-05-06 bis 08 | Beide Dateiarten haben ihre Kleindateien, und der Bauer ist selbst geprüft. | unit | `cd backend && uv run pytest -q tests/test_ci_leak_fixtures.py && uv run ruff check --no-cache . ../ci/make_leak_fixtures.py && uv run pyright && uv run vulture` | nein | offen |
| 05-04-01 | 04 | 1 | LEAK-03 | T-05-09 bis 10 | Der Entwurf ist vollständig und regelgeprüft. | unit | `for w in leak_detected check_blind check_failed output_too_large verifying page_without_words; do grep -q "$w" .planning/phases/05-unabhaengiger-leck-pruefer/05-TEXTS.md \|\| exit 1; done` | nein | offen |
| 05-04-02 | 04 | 1 | LEAK-03 | T-05-09 bis 10 | Die Texte sind mit Datum und Wortlaut des Owners freigegeben, F2, F3 und F4 sind beantwortet. | Checkpoint | `sed -n '/^## Freigabe/,$p' .planning/phases/05-unabhaengiger-leck-pruefer/05-TEXTS.md \| grep -E "20[0-9]{2}"` | nein | offen |
| 05-05-01 | 05 | 1 | LEAK-01, LEAK-02, LEAK-03 | T-05-11 bis 13, T-05-65 bis 66, T-05-105 bis 106 | Die Verträge stehen, und CLEAN lässt sich nicht aus einem unvollständigen Lauf bilden. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_model.py && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && uv run pyright` | nein | offen |
| 05-05-02 | 05 | 1 | LEAK-01, LEAK-02, LEAK-03 | T-05-11 bis 13, T-05-65 bis 66, T-05-105 bis 106 | Der Prüfer hat seine eigene Normalisierung samt verlustfreier Rückführung. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_normalize.py && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-19-01 | 19 | 1 | LEAK-02 | T-05-68 bis 70 | Jede Office-Klasse lässt sich aus einem sauberen Gegenstück erzeugen und mit dem Kanal der Klasse nachweisen. | unit | `cd backend && uv run pytest -q tests/test_zoo_mutate.py -k "zip or odf" && uv run ruff check --no-cache . ../ci/zoo/mutate.py` | nein | offen |
| 05-19-02 | 19 | 1 | LEAK-02 | T-05-68 bis 70 | Jeder Schlüssel der Tabelle hat einen Bauer oder ist als eingefroren benannt. | unit | `cd backend && uv run pytest -q tests/test_zoo_mutate.py tests/test_zoo_independence.py tests/test_zoo_manifest.py && uv run ruff check --no-cache . ../ci/zoo/mutate.py && uv run pyright && uv run vulture` | nein | offen |
| 05-27-01 | 27 | 1 | LEAK-03 | T-05-99 bis 100 | Alle Seiten kennen dieselben Wörter. | unit | `cd backend && uv run pytest -q tests/test_model.py tests/test_playwright_contract.py tests/test_php_schema.py tests/test_php_gates.py && uv run ruff check --no-cache . && uv run pyright && npm --prefix ../ci/playwright run typecheck` | ja | offen |
| 05-27-02 | 27 | 1 | LEAK-03 | T-05-99 bis 100 | Ein Auftrag, der an der Nachprüfung endet, räumt auf und sagt Bescheid. | Container | `MSYS_NO_PATHCONV=1 docker exec -w /work/server/apps/pii_redaction pii-0527-php vendor/bin/phpunit --no-progress && cd backend && uv run pytest -q -m "not container"` | ja | offen |
| 05-06-01 | 06 | 2 | LEAK-01 | T-05-14 bis 16, T-05-67 | Das Laufzeittor steht und lässt sich nicht durch Weglassen umgehen. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_boundary_helpers.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-06-02 | 06 | 2 | LEAK-01 | T-05-14 bis 16, T-05-67 | Erfolgskriterium 1 ist als Test belegt, mit Positivkontrolle und in beide Richtungen. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_boundary.py -x && uv run pytest -q -m "not container" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-20-01 | 20 | 2 | LEAK-02 | T-05-71 bis 73, T-05-113 bis 114 | Ein Zoo-Test läuft dort, wo der Zoo ist, und kann dort nicht mehr still ausfallen. | unit | `cd backend && uv run pytest -q tests/test_leak_zoo.py tests/test_collection_markers.py tests/test_collection_reads_no_files.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-20-02 | 20 | 2 | LEAK-02 | T-05-71 bis 73, T-05-113 bis 114 | Jede Mutation ist nachweislich das Leck, das sie sein soll, und jeder spätere Containertest hat einen Befehl, der an ihm scheitern kann. | Container | `bash ci/zoo/container_tests.sh --self-test && bash ci/zoo/container_tests.sh tests/test_container_zoo_mrc.py` und `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q -m zoo tests/test_leak_zoo.py tests/test_zoo_mutate_run.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-20-03 | 20 | 2 | LEAK-02 | T-05-71 bis 73, T-05-113 bis 114 | Der Zoo läuft in CI auf beiden Architekturen, und kein Fall kann dort still ausfallen. | zoo | `cd backend && uv run pytest -q tests/test_workflows.py && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_zoo_cross_phase3.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | ja | offen |
| 05-28-01 | 28 | 2 | LEAK-02 | T-05-101 bis 104 | Der Rest einer gelöschten Seite wird als Text gelesen, obwohl keine Seite mehr auf ihn zeigt. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_glyphs.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-28-02 | 28 | 2 | LEAK-02 | T-05-101 bis 104 | Kein Strom bleibt ungesehen, und jedes Entpacken ist mit einer fremden Kontrolle belegt. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_filters.py tests/test_leakcheck_objects.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-28-03 | 28 | 2 | LEAK-02 | T-05-101 bis 104 | Gezeichneter Text ist gelesen oder als nicht lesbar gemeldet, in jedem Strom der Datei. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_glyphs.py tests/test_leakcheck_filters.py tests/test_leakcheck_objects.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-07-01 | 07 | 3 | LEAK-02 | T-05-17 bis 20, T-05-74 bis 75, T-05-107 bis 108 | Die Rohschicht läuft als Kind, findet einen echten Zoo-Slot und den Rest einer gelöschten Seite und ist an gesunden Dateien nicht blind. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_raw.py tests/test_leakcheck_raw_zoo.py tests/test_leakcheck_boundary.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-07-02 | 07 | 3 | LEAK-02 | T-05-17 bis 20, T-05-74 bis 75, T-05-107 bis 108 | Die Suche sieht jede Darstellung, auch gezeichneten Text ohne lesbare Bytes. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_raw.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-07-03 | 07 | 3 | LEAK-02 | T-05-17 bis 20, T-05-74 bis 75, T-05-107 bis 108 | Die Rohschicht deckt jeden ihr zugeschriebenen Kanal des Zoos, einzeln belegt, und kein Anhang bleibt ungemeldet. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_raw.py tests/test_leakcheck_raw_zoo.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-08-01 | 08 | 3 | LEAK-02 | T-05-21, T-05-23, T-05-76 bis 77, T-05-110 | Schicht A liest Seiten und jede nicht sichtbare Lage, einzeln am Zoo belegt. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_pypdf.py tests/test_leakcheck_pypdf_zoo.py tests/test_leakcheck_boundary.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-08-02 | 08 | 3 | LEAK-02 | T-05-21, T-05-23, T-05-76 bis 77, T-05-110 | Keine Anmerkung und kein Anhang bleibt unbemerkt, und jedes Feld ist als Quelle belegt. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_pypdf.py tests/test_leakcheck_pypdf_zoo.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-09-01 | 09 | 3 | LEAK-02 | T-05-24 bis 27, T-05-111 | Ein von PDFium gerendertes Bild wird ohne Bildcodec geschrieben und von Tesseract gelesen. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_pixel.py -k "ppm or control or missing or language" -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-09-02 | 09 | 3 | LEAK-02 | T-05-24 bis 27, T-05-111 | Die Positionsregel kann auf den Wörtern der Pixelschicht arbeiten. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_pixel.py -k "tsv or points or rect" -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-09-03 | 09 | 3 | LEAK-02 | T-05-24 bis 27, T-05-111 | Jede Seite wird unabhängig gerendert und gelesen, und kein Seitenbild bleibt liegen. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_pixel.py tests/test_leakcheck_pixel_zoo.py tests/test_leakcheck_boundary.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-21-01 | 21 | 3 | LEAK-02 | T-05-22, T-05-78 bis 79 | Die dritte Maschine liest, was die anderen beiden nicht sehen. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_boxes.py tests/test_leakcheck_boxes_zoo.py -k pdfium -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-21-02 | 21 | 3 | LEAK-02 | T-05-22, T-05-78 bis 79 | Drei Maschinen liefern Text und Positionen, ihr Unterschied ist eine geprüfte Zusage. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_boxes.py tests/test_leakcheck_boxes_zoo.py tests/test_leakcheck_boundary.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-11-01 | 11 | 4 | LEAK-02, LEAK-03 | T-05-32 bis 35, T-05-112 | Ein echter Zoo-Fund läuft vom Text dreier Maschinen bis in eine Antwort ohne Klartext. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_match.py tests/test_leakcheck_judge.py tests/test_leakcheck_boundary.py tests/test_server_boundary.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-11-02 | 11 | 4 | LEAK-02, LEAK-03 | T-05-32 bis 35, T-05-112 | Die Positionsregel steht im Code, wie der Owner sie entschieden hat. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_match.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-11-03 | 11 | 4 | LEAK-02, LEAK-03 | T-05-32 bis 35, T-05-112 | Blind, failed und Leck sind getrennt, und kein Modus lockert die Kontrolle. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_control.py tests/test_leakcheck_match.py tests/test_leakcheck_judge.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-22-01 | 22 | 4 | LEAK-02 | T-05-80 bis 82 | Echte und scheinbare Altrevisionen sind an echten Dateien getrennt. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_revisions.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-22-02 | 22 | 4 | LEAK-02 | T-05-80 bis 82 | Keine frühere Fassung verlässt den Container unbemerkt, und keine Word-PDF wird deshalb blockiert. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_revisions.py tests/test_leakcheck_raw.py tests/test_leakcheck_raw_zoo.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-23-01 | 23 | 4 | LEAK-02 | T-05-83 bis 86, T-05-109 | Ein Wort im abgeschnittenen Rand eines Word-Bildes wird gefunden. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_images.py tests/test_leakcheck_images_zoo.py -k "office or docx or odt or header" -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-23-02 | 23 | 4 | LEAK-02 | T-05-83 bis 86, T-05-109 | Kein Bild fällt wegen Größe oder Format still heraus. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_images.py -k "tiny or uniform or png or svg" && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-23-03 | 23 | 4 | LEAK-02 | T-05-83 bis 86, T-05-109 | Kein Bild einer PDF bleibt ungelesen, ohne dass der Prüfer es sagt. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_images.py tests/test_leakcheck_images_zoo.py tests/test_leakcheck_boundary.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-10-01 | 10 | 5 | LEAK-02 | T-05-28 bis 31, T-05-115 | Die Rohschicht weiß bei Office-Dateien, wo ein Fund steht und was nicht hineingehört. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_office.py tests/test_leakcheck_raw.py tests/test_leakcheck_raw_zoo.py tests/test_leakcheck_boundary.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-10-02 | 10 | 5 | LEAK-02 | T-05-28 bis 31, T-05-115 | Schicht L läuft gehärtet auf Office-Dateien, und für jeden Slot ist belegt, welche Schicht ihn trägt. | Container | `bash ci/zoo/container_tests.sh tests/test_container_leak_office.py` und `cd backend && uv run pytest -q tests/test_leakcheck_office.py tests/test_leakcheck_boundary.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-12-01 | 12 | 5 | LEAK-03 | T-05-36 bis 38 | Der Bericht trägt nur Wörter und Zahlen. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_report.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-12-02 | 12 | 5 | LEAK-03 | T-05-36 bis 38 | Kein Modul des Prüfers gibt einen gefundenen Wert in ein Protokoll. | unit | `cd backend && uv run pytest -q tests/test_canary_hygiene.py tests/test_leakcheck_report.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-13-01 | 13 | 6 | LEAK-02, LEAK-03 | T-05-39 bis 42, T-05-87, T-05-117 bis 118 | Der Prüfer fällt an echten Dateien ein Urteil, in beide Richtungen. | zoo | `cd backend && PII_ZOO=../ci/out/leak-zoo uv run pytest -q tests/test_leakcheck_plan.py tests/test_leakcheck_run.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-13-02 | 13 | 6 | LEAK-02, LEAK-03 | T-05-39 bis 42, T-05-87, T-05-117 bis 118 | Es gibt keinen Weg an einer Schicht vorbei zu clean. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_run.py tests/test_leakcheck_boundary.py tests/test_server_boundary.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-25-01 | 25 | 6 | LEAK-03 | T-05-88 bis 90 | Der Bericht liegt dauerhaft in der PHP-App. | Container | `MSYS_NO_PATHCONV=1 docker exec -w /work/server/apps/pii_redaction pii-0525-php vendor/bin/phpunit --no-progress && cd backend && uv run pytest -q tests/test_php_schema.py tests/test_php_gates.py` | ja | offen |
| 05-25-02 | 25 | 6 | LEAK-03 | T-05-88 bis 90 | Kein freies Wort und keine Zahl außerhalb ihres Bereichs kommt in die Tabelle. | Container | `MSYS_NO_PATHCONV=1 docker exec -w /work/server/apps/pii_redaction pii-0525-php vendor/bin/phpunit --no-progress && cd backend && uv run pytest -q tests/test_nc.py tests/test_php_schema.py && uv run ruff check --no-cache . && uv run pyright` | ja | offen |
| 05-25-03 | 25 | 6 | LEAK-03 | T-05-88 bis 90 | Die Oberfläche kann den Prüfweg und die Seite zeigen, und nichts darüber hinaus. | Container | `MSYS_NO_PATHCONV=1 docker exec -w /work/server/apps/pii_redaction pii-0525-php vendor/bin/phpunit --no-progress && cd backend && uv run pytest -q -m "not container and not zoo" && uv run vulture` | ja | offen |
| 05-14-01 | 14 | 7 | LEAK-01, LEAK-03 | T-05-60 bis 61, T-05-91 bis 92, T-05-119 | Ein echter Platzhalter besteht die Nachprüfung, ein verunreinigter nicht. | unit | `cd backend && uv run pytest -q tests/test_check_request.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-14-02 | 14 | 7 | LEAK-01, LEAK-03 | T-05-60 bis 61, T-05-91 bis 92, T-05-119 | Kein gewöhnliches Dokument blockiert sich am Platzhalter selbst, und kein Auftrag entsteht ohne Kontrolle. | unit | `cd backend && uv run pytest -q tests/test_check_request.py tests/test_leakcheck_boundary.py tests/test_server_boundary.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-15-01 | 15 | 7 | LEAK-03 | T-05-47 bis 48 | Ein Nutzer sieht bei einem Fund, welcher Prüfweg und welche Seite betroffen ist, in seiner Sprache. | Container | `npm --prefix php run typecheck && npm --prefix php run build && MSYS_NO_PATHCONV=1 docker exec -w /work/server/apps/pii_redaction pii-0515-php vendor/bin/phpunit --no-progress && cd backend && uv run pytest -q tests/test_trilingual.py tests/test_public_texts.py` | ja | offen |
| 05-15-02 | 15 | 7 | LEAK-03 | T-05-47 bis 48 | Jeder Ausgang der Nachprüfung hat seine Karte, und die Stufe ist sichtbar. | unit | `npm --prefix php run typecheck && npm --prefix php run build && npm --prefix ci/playwright run typecheck && cd backend && uv run pytest -q tests/test_playwright_contract.py && uv run pytest -q -m "not container and not zoo"` | ja | offen |
| 05-24-01 | 24 | 8 | LEAK-03 | T-05-43 bis 46, T-05-93, T-05-122 | Kein Auftrag gibt etwas frei, das der Prüfer nicht gesehen hat. | unit | `cd backend && uv run pytest -q tests/test_runner.py tests/test_output_limit.py tests/test_server_boundary.py -x && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-24-02 | 24 | 8 | LEAK-03 | T-05-43 bis 46, T-05-93, T-05-122 | Erfolgskriterium 4 ist belegt: ohne clean keine Ausgabe, und kein Schalter. | Container | `cd backend && uv run pytest -q tests/test_leakcheck_failclosed.py -x && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright && uv run vulture && MSYS_NO_PATHCONV=1 docker exec -w /work/server/apps/pii_redaction pii-0524-php vendor/bin/phpunit --no-progress` | nein | offen |
| 05-24-03 | 24 | 8 | LEAK-03 | T-05-43 bis 46, T-05-93, T-05-122 | Der Nutzer bekommt eine geprüfte Kopie oder eine verständliche Absage, im echten Aufbau belegt. | Container | `bash ci/flow.sh pdf && bash ci/flow.sh pdf alice leak` und `grep -q "leak_detected" ci/flow.sh && bash -n ci/flow.sh && cd backend && uv run pytest -q tests/test_shared_scripts_lint.py tests/test_workflows.py` | ja | offen |
| 05-16-01 | 16 | 9 | LEAK-01, LEAK-02 | T-05-49 bis 52 | Der Prüfer läuft im Jail so, wie er ausgeliefert wird. | Container | `bash ci/zoo/container_tests.sh tests/test_container_leakcheck.py` und `cd backend && uv run pytest -q tests/test_container_leakcheck_helpers.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-16-02 | 16 | 9 | LEAK-01, LEAK-02 | T-05-49 bis 52 | Der Owner kann in 05-17 auf Zahlen entscheiden. | Container | `bash ci/zoo/container_tests.sh tests/test_container_leakcheck.py` und `cd backend && uv run pytest -q tests/test_container_leakcheck_helpers.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-16-03 | 16 | 9 | LEAK-01, LEAK-02 | T-05-49 bis 52 | Ein leerer Messlauf kann nicht grün sein. | unit | `cd backend && uv run pytest -q tests/test_workflows.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run vulture` | ja | offen |
| 05-18-01 | 18 | 10 | LEAK-02, LEAK-04 | T-05-56 bis 59, T-05-94, T-05-116 | Jede Leckklasse wird gefunden, jedes saubere Gegenstück geht durch. | Container | `bash ci/zoo/container_tests.sh tests/test_container_leakcheck_zoo.py` und `cd backend && uv run pytest -q tests/test_container_leakcheck_zoo_helpers.py && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-18-02 | 18 | 10 | LEAK-02, LEAK-04 | T-05-56 bis 59, T-05-94, T-05-116 | Kein Schwellenwert im Prüfer ist geraten. | Container | `bash ci/zoo/container_tests.sh tests/test_container_leakcheck_zoo.py` und `cd backend && uv run pytest -q tests/test_leakcheck_match.py tests/test_leakcheck_control.py && PII_ZOO=../ci/out/leak-zoo uv run pytest -q -m zoo && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-18-03 | 18 | 10 | LEAK-02, LEAK-04 | T-05-56 bis 59, T-05-94, T-05-116 | Ein übersehenes Leck hält künftig jeden Lauf an. | unit | `cd backend && uv run pytest -q tests/test_workflows.py && uv run pytest -q -m "not container and not zoo" && uv run vulture` | ja | offen |
| 05-17-01 | 17 | 11 | LEAK-01, LEAK-03 | T-05-53 bis 55, T-05-62, T-05-95, T-05-120 bis 121 | Der freigegebene SHA ist reviewt, sicherheitsgeprüft und gepusht, alle seine Workflows sind grün, die Zahl der l_05-Fälle ist auf beiden Architekturen gleich der Zahl im Testmodul. | Checkpoint | `r=$(sed -n 's/^reviewed-head: //p' .planning/phases/05-unabhaengiger-leck-pruefer/05-17-REVIEW.md \| tail -n 1); test -n "$r" && git merge-base --is-ancestor "$r" HEAD && test -z "$(git log --format=%h "$r"..HEAD -- backend php ci .github)"` und `test -s .planning/phases/05-unabhaengiger-leck-pruefer/05-SECURITY.md && cd backend && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && uv run pyright && uv run vulture` | nein | offen |
| 05-17-02 | 17 | 11 | LEAK-01, LEAK-03 | T-05-53 bis 55, T-05-62, T-05-95, T-05-120 bis 121 | Kein Prüfer-Profil trägt noch einen Startwert, die Entscheide stehen mit Wortlaut in der SUMMARY. | Checkpoint | `cd backend && uv run pytest -q tests/test_jail_profiles.py tests/test_memory_guard.py tests/test_leakcheck_pixel.py tests/test_leakcheck_plan.py && uv run pytest -q -m "not container and not zoo" && uv run ruff check --no-cache . && uv run pyright` | nein | offen |
| 05-17-03 | 17 | 11 | LEAK-01, LEAK-03 | T-05-53 bis 55, T-05-62, T-05-95, T-05-120 bis 121 | Jede Restwirkung trägt einen Entscheid, die Oberfläche ist abgenommen. | Checkpoint | `cd backend && uv run pytest -q tests/test_trilingual.py tests/test_public_texts.py tests/test_playwright_contract.py` | ja | offen |
| 05-26-01 | 26 | 12 | LEAK-01, LEAK-02, LEAK-03, LEAK-04 | T-05-96 bis 98, T-05-123 | Der Stand, über den gefragt wird, ist geprüft. | zoo | `cd backend && uv run pytest -q -m "not container and not zoo" && PII_ZOO=../ci/out/leak-zoo uv run pytest -q -m zoo && uv run ruff check --no-cache . && uv run ruff format --check --no-cache . && uv run pyright && uv run vulture` | ja | offen |
| 05-26-02 | 26 | 12 | LEAK-01, LEAK-02, LEAK-03, LEAK-04 | T-05-96 bis 98, T-05-123 | Sicherheit und Ziel der Phase sind belegt, bevor gefragt wird. | unit | `cd backend && uv run pytest -q tests/test_leakcheck_boundary.py tests/test_leakcheck_failclosed.py tests/test_output_limit.py tests/test_workflows.py` | nein | offen |
| 05-26-03 | 26 | 12 | LEAK-01, LEAK-02, LEAK-03, LEAK-04 | T-05-96 bis 98, T-05-123 | Der freigegebene SHA ist auf main, alle Workflows sind grün, die Belege stehen in 05-VERIFICATION.md. | Checkpoint | `r=$(sed -n 's/^reviewed-head: //p' .planning/phases/05-unabhaengiger-leck-pruefer/05-REVIEW.md \| tail -n 1); test -n "$r" && git merge-base --is-ancestor "$r" HEAD && test -z "$(git log --format=%h "$r"..HEAD -- backend php ci .github)" && test -z "$(git status --porcelain -- backend php ci .github)"` und `b=$(sed -n 's/^reviewed-head: //p' .planning/phases/05-unabhaengiger-leck-pruefer/05-17-REVIEW.md \| tail -n 1); test -n "$b" && l=$(git log "$b"..HEAD --format="%an %cn %B") && test -n "$l" && ! grep -nE "Co-Authored-By\|Claude-Session\|claude\.ai/code" <<<"$l" && a=$(git log "$b"..HEAD --format=%an) && test "$(sort -u <<<"$a")" = street1983nk` | nein | offen |

---

## Wave 0 Requirements

Keine eigene Welle 0. Die Grundlagen liegen in Welle 1 und 2 und werden vor ihrem ersten Nutzer fertig:

- [ ] 05-01: `sandbox/profiles.py` ohne Dokumentmodell und PyMuPDF, Kindtabelle, Profile mit Startwerten
- [ ] 05-03: Kleindateien je Mechanismus, die der Zoo nicht hat, und je Schicht ein eigener Fund
- [ ] 05-05: `leakcheck/model.py` mit geschlossenen Wortlisten
- [ ] 05-28: `leakcheck/glyphs.py`, `objects.py` und `filters.py`, vor der Rohschicht
- [ ] 05-06: `tests/test_leakcheck_boundary.py` mit Selbsttest, vor allen Schichtplänen
- [ ] 05-19 und 05-20: Mutationen und Zoo-Zugang, vor allen Schichtplänen

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Wortlaut der Meldungen, Hinweis auf nicht lesbare Seiten (F4) | LEAK-03 | Freigabe des Owners (D-05-07) | 05-04, Vorlage 05-TEXTS.md |
| Aussehen der Karten | LEAK-03 | gemeinsame Abnahme per Playwright | 05-17 Task 3, drei Breiten, hell und dunkel |
| Grenzen, Abdeckung, Auflösung, Gesamtzeit, strenge Regeln (E1 bis E8) | LEAK-02 | Entscheid nach Messung (D-05-03) | 05-17 Task 2 |
| Push je SHA | alle | Owner-Regel | 05-17 Task 1, 05-26 Task 3 |

---

## Validation Sign-Off

- [x] Jede Task hat einen `<automated>`-Befehl
- [x] Keine drei Tasks in Folge ohne automatische Prüfung
- [x] Kein Beobachtungsmodus in den Befehlen
- [x] Jeder Befehl trägt `<fails_when>` und einen Prüfvermerk
- [ ] Laufzeit des Schnelllaufs gemessen
- [ ] `nyquist_compliant: true` nach `/gsd-validate-phase 5`

**Approval:** pending
