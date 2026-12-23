---
phase: quick-261223-ocl
plan: 01
subsystem: ocr
tags: [tesseract, mupdf, ocr, leak-zoo, index, pytest, container]
status: complete

requires:
  - phase: 04-14
    provides: "Befund 1 des MRC-Nachtrags: proof.ocr liest mit -l deu+eng, und eine fehlende Sprache ist still"
  - phase: 04-07
    provides: "ci/zoo/proof.py mit dem Kanal embedded_image_ocr und ocr()"
  - phase: 03-12
    provides: "workers/index_ocr.py, das OCR-Kind mit MuPDFs eingebauter Engine"
provides:
  - "ocr() in ci/zoo/proof.py fragt jede Sprache einzeln und gibt ohne alle Sprachen keinen Text; der Grund nennt die Sprache"
  - "Der zweite Leser der MRC-Containerfälle scheitert an einer Lesung ohne alle Sprachen, mit eigenem Messweg"
  - "Das OCR-Kind des Produkts meldet eine Seite als ungelesen, wenn eine der drei Sprachen nicht lädt"
  - "Ein Inventar jeder Stelle, die der Leseengine eine Sprache übergibt, als Test"
  - "Sieben Containerfälle an der echten Engine, noch nie gelaufen"
affects: [04-14, 04-18, 03-12, sandbox.yml]

actuals:
  tokens: 15372
  tasks: 4
  commits: 9
plan_head_before: 1915678552f42659eddadfe3ac33b3bd967b03c2
plan_head_after: a5acc923df3aad7d1112c7d355b70781219ea7b4

tech-stack:
  added: []
  patterns:
    - "Ein Werkzeug, das mit einem Teil seiner Eingabe weiterarbeitet und Exit 0 meldet, wird Teil für Teil einzeln gefragt; nur die Einzelfrage hat einen Exit-Code, der etwas sagt"
    - "Zwei Leser derselben Sache hängen an verschiedenen Antworten des Werkzeugs (Exit-Code der Einzelfrage, Zeile der Lesung), und ein Containerfall hält die Antwort, an der der zweite hängt"
    - "Eine nachgestellte Engine sitzt an der Prozess- oder Aufrufgrenze und nie an einem Namen der Umsetzung; ihr erster Test hält sie gegen die Messung"

key-files:
  created:
    - "backend/tests/test_zoo_ocr_languages.py"
    - ".planning/quick/261223-ocl-fehlende-ocr-sprache-ist-verweigerung/FINDINGS.md"
  modified:
    - "ci/zoo/proof.py"
    - "ci/zoo/build_mrc.py"
    - "backend/src/pii_redaction_backend/workers/index_ocr.py"
    - "backend/tests/test_container_zoo_mrc.py"
    - "backend/tests/test_index_ocr_worker.py"
    - "backend/tests/test_collection_reads_no_files.py"

key-decisions:
  - "Die Prüfung ist die Einzelfrage je Sprache und nicht --list-langs oder ein Blick in den Ordner: beide sind für eine leere und eine abgeschnittene Sprachdatei blind (gemessen)"
  - "Sie sitzt in ocr(), der einen Stelle in ci/, die tesseract zum Lesen startet; ocr() nimmt die Liste der Gründe als drittes Argument, der Rückgabewert bleibt"
  - "Der zweite Leser urteilt mit Absicht anders, an der Zeile Failed loading language der Lesung selbst"
  - "Das Produkt war betroffen und ist auf demselben Weg geschlossen: Einzelfrage durch MuPDFs Engine, fail-closed über den vorhandenen Zweig, der Vertrag der Antwort bleibt"
  - "Abgelegt als Quick-Task und nicht als Nachtrag an 04-07: die Änderung reicht über drei Pläne und ins Produkt"

requirements-completed: []
---

# Quick 261223-ocl: eine Sprache, die die Leseengine nicht laden kann, ist eine Verweigerung mit ihrem Namen

**tesseract liest mit `-l deu+eng` auch dann und endet mit Exit 0, wenn eine der Sprachen fehlt. Der
Bildkanal des Leck-Zoos, sein zweiter Leser und das OCR-Kind des Produkts haben das geglaubt; alle
drei fragen jetzt jede Sprache einzeln und geben ohne alle Sprachen kein Urteil. Der Beweis an der
Engine des Abbilds steht als sieben Containerfälle bereit und ist noch nicht gelaufen.**

## Accomplishments

- **Das Verhalten ist mit Quelle belegt** (FINDINGS.md 1 und 2): gemessen an 5.4.0 mit eigenen
  Datenordnern, gelesen im Quelltext von 5.5.0 mit Datei und Zeile. Der Exit-Code einer Lesung mit
  mehreren Sprachen sagt nur, dass eine geladen hat; `--list-langs` nennt auch eine leere Datei.
- **Der Bildkanal verweigert.** `ocr()` fragt vor jeder Lesung jede Sprache allein an einem leeren
  Bild. Bau der MRC-Klasse ohne `eng`, echte Werkzeuge: vorher Exit 0 mit `files=2 ok=2`, jetzt
  Exit 2 mit `cannot load the language eng`.
- **Kein Aufrufer kommt vorbei:** probe, Kanal, `ocr`, Erzeuger der MRC-Klasse und Scanner des
  Eval-Harness sind je einzeln gefragt, je mit erster und zweiter Sprache, fehlend und gelistet aber
  nicht ladbar. Der Scanner urteilte vorher mit halber Engine "clean".
- **Der zweite Leser** (`read_picture` der MRC-Containerfälle) scheitert ebenfalls, mit eigenem Messweg.
- **Das Produkt war betroffen und ist geschlossen** (FINDINGS.md 4): `workers/index_ocr.py` prüfte
  nur den Datenordner. Ohne `deu` kam `verdict: ok` mit Wörtern ohne Umlaute. Jetzt `failed` und
  `image_text_unread`, kein Wort im Index.
- **Ein Inventar als Test:** neun Stellen, die der Engine eine Sprache übergeben, mit Art und Lage;
  eine neue Stelle macht den Test rot.

## Task Commits

1. **Plan:** `6c27aa4` (docs)
2. **Aufgabe 2, Bildkanal und zweiter Leser**
   - `cc02b5d` (test) - RED: 24 failed, 8 passed, 4 skipped
   - `abe4e05` (fix) - `ocr()` mit der Einzelfrage, Erzeuger und Kanal reichen den Grund durch
   - `1c64095` (fix) - der zweite Leser; danach 33 passed, 4 skipped
3. **Aufgabe 3, Produkt**
   - `27282b5` (test) - RED: 12 failed, 20 passed
   - `ffc8126` (fix) - Einzelfrage im OCR-Kind, Containerfall an der echten Engine; 33 passed, 3 skipped
4. **Aufgabe 1 und 4**
   - `49f1d09` (test) - das neue Modul unter der Regel der Containerleser
   - `2e9d03c` (docs) - FINDINGS.md
   - `a5acc92` (test) - das Inventar liest keine fremden Paketordner

Ein weiterer docs-Commit trägt diese Zusammenfassung und die Zeile in STATE.md. Auf demselben
Zweig liegen fünf Commits des vierten Nachtrags von Plan 04-13 (`fe0aafe`, `e76627b`, `c9d34b1`,
`56cbf51`, `f6027ca`); sie gehören nicht zu diesem Quick-Task.

**Gemessen, nicht erzählt:** `git log --oneline --grep "quick-261223-ocl" 1915678..a5acc92` nennt 9 Commits;
`git rev-list --count 1915678..a5acc92` = 14 mit denen von 04-13.

## Die Tore, jedes einzeln

Alle aus `backend/`, Ausgabe in eine Datei, Exit-Code aus der Datei gelesen. Stand `a5acc92`.

| Tor | Ergebnis |
|---|---|
| `uv run --frozen ruff check . ../ci ../scripts` | All checks passed, Exit 0 |
| `uv run --frozen ruff format --check . ../ci ../scripts` | 265 files already formatted, Exit 0 |
| pyright (`PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, 0 warnings, Exit 0 |
| pyright mit `--pythonplatform Linux` | 0 errors, 0 warnings, Exit 0 |
| vulture | keine Ausgabe, Exit 0 |
| `check_manifest.py ../ci/zoo --strict` | `entries=23 findings=0 open=6 strict=ja`, Exit 1 (unverändert erwartet) |
| Vollsuite `pytest -q -rs -p no:cacheprovider` | 4431 passed, 377 skipped, 3 warnings, Exit 0 |
| Vollsuite mit `-m "not container"` | 4431 passed, 84 skipped, 293 deselected, 3 warnings, Exit 0 |

**Abweichung vom Vergleichswert `1915678`** (4374 passed, 369 skipped; mit Auswahl 4374 passed,
128 skipped, 241 deselected), für diesen Quick-Task und den vierten Nachtrag von 04-13 zusammen,
weil beide auf einem Zweig liegen:

- **57 bestanden mehr:** 33 in `test_zoo_ocr_languages.py`, 15 in `test_index_ocr_worker.py` (dieser
  Quick-Task, 48), 8 im Wächter `test_zoo_audit_runs.py` und 1 Zähltest in `test_zoo_class_proof.py`
  (04-13, 9).
- **7 Containerfälle dieses Quick-Tasks:** lokal "container only", mit Auswahl abgewählt.
- **Aus 04-13:** 44 Skips sind weg (41 mit dem Grund "stage A ... no PII_ZOO", 3 Übergaben an den
  Befundtest); dafür 45 Containerfälle, lokal "container only", mit Auswahl abgewählt.
- Ohne Auswahl also 369 + 7 + 45 - 44 = 377 übersprungen; mit Auswahl 128 - 44 = 84 übersprungen
  und 241 + 7 + 45 = 293 abgewählt.
- Summe der Fälle: 4743 vorher, 4808 nachher, die Differenz sind die 65 neuen (55 dieses
  Quick-Tasks, 10 aus 04-13). Kein Fall ist verschwunden.

Die 3 Warnungen sind die vorhandenen `CrossFinding` aus `test_zoo_cross_phase3.py`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Vier vorhandene Tests des OCR-Kinds stellten einen leeren Datenordner als lesende Engine nach**
- **Found during:** Aufgabe 3
- **Issue:** Sie setzten `TESSDATA` auf einen leeren Ordner, ersetzten das OCR-Ergebnis und erwarteten
  `ok`. Mit der Sprachprüfung ist ein leerer Ordner zu Recht `failed`; drei der vier wurden rot, der
  vierte (gescheitertes Anhängen) wäre aus dem falschen Grund grün geblieben.
- **Fix:** Die vier bekommen eine nachgestellte Engine mit allen drei Sprachen. Keine Assertion ist
  gelockert; der Test zum Anhängen hält zusätzlich, dass das Anhängen erreicht wurde.
- **Commit:** `ffc8126`

**2. [Rule 1 - Bug] Ein Satz im Docstring der Einzelfrage war eine Annahme**
- **Found during:** Aufgabe 3
- **Issue:** Geschrieben stand, mit `full=False` starte eine Seite ohne Bild die Engine nie. Gemessen:
  sie startet und scheitert auch dort.
- **Fix:** Der Satz nennt die Messung. Vor dem Commit berichtigt, in `ffc8126` steht nur die richtige Fassung.

### Lagewechsel während der Ausführung

- **Ein eigener Fehlgriff, vom Prüfer aufgehalten:** ein Mutationslauf hätte den noch nicht
  committeten Fix in `index_ocr.py` per `git checkout --` verworfen. Der Aufruf wurde abgelehnt, bevor
  etwas lief. Danach: erst committen, dann mutieren; das Mutationsskript läuft nur noch in einem
  sauberen Baum und nimmt durch die Gegenersetzung zurück, nicht durch `git checkout`.
- **Zwei hängende Prozesse, selbst gestartet und selbst beendet:** der erste lokale Bau der Stufe A
  hing in LibreOffice (FINDINGS.md 8, Befund 2). `soffice.com` und `soffice.bin` dieses Laufs habe ich
  an ihrer pid beendet; die drei `soffice.bin` eines anderen Strangs sind nicht angefasst.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche nach außen. Neu sind im OCR-Kind drei Aufrufe derselben Engine mit demselben
Datenordner je Seite, ohne Prozess und ohne neue Datei. Im Harness startet jede Lesung zwei Prozesse
mehr, je mit der vorhandenen Zeitgrenze und in eigener Prozessgruppe.

## Was offen bleibt

1. **Der Beweis an der Engine des Abbilds:** sieben Containerfälle, nie gelaufen. Was zu lesen ist,
   steht in FINDINGS.md 7.
2. **Die Kosten der Einzelfragen im Jail** (RLIMIT_AS 1536 MiB, 120 s je Seite): hier unter 15 ms je
   Sprache, im Container ungemessen.
3. **Fünf Befunde unterwegs,** FINDINGS.md 8.
4. **STATE.md:** nur die Tabellenzeile ist nachgetragen.

## Self-Check: PASSED

Alle genannten Dateien vorhanden, alle neun Commits Vorfahren von HEAD, Autor und Committer je street1983nk, kein Trailer, keine gelöschte Datei. Unverändert gegenüber 1915678: ci/zoo/classes.json, ci/zoo/open_findings.json, .github/, backend/pyproject.toml, backend/uv.lock, .planning/ROADMAP.md. Die Tore liefen am Stand a5acc92; danach kamen nur noch diese Zusammenfassung, der Abschnitt der Tore im vierten Nachtrag von 04-13 und die Zeile in STATE.md, und die Testmodule, die .planning lesen, sind dafür nachgefahren. Die Tesseract-Installation dieses Rechners ist nicht angefasst, kein Docker, kein WSL, nichts gepusht.
