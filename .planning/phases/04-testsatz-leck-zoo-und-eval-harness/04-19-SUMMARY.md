---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 19
subsystem: testing
tags: [holdout, aesgcm, release-gate, github-environment, o-04-01, sampling, sealing, workflow]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "ci/eval/holdout.py mit seal, open_sealed, pinned_digest, Register und beiden Schlüsselwegen (04-06); ci/corpus/sampling.json mit Holdout-Raster 72/24/24 und Seed (04-08); der gebaute Testsatz mit Teil-Zuordnung je Dokument (04-09, 04-12); die Kostenrechnung 7,20 $ je Durchlauf (04-08, nachgerechnet in 04-17); ci/eval/run_baseline.py mit Positivkontrolle und beiden E1-Läufen (04-22)"
provides:
  - "Owner-Entscheid O-04-01 dokumentiert: Weg A, GitHub-Umgebung release-gate mit Pflichtfreigabe; drei Fremdmodell-Läufe im Rahmen 21,60 $"
  - "Der versiegelte Holdout: 120 Dokumente (72/24/24, alle 12 Zellen exakt auf Soll), deterministisches tar, AESGCM-versiegelt, sha256 in ci/eval/holdout.sha256 festgeschrieben"
  - "ci/eval/holdout_split.json: Kennungen und Zellenbesetzung ohne Text und ohne Gold"
  - "Öffnungsregister mit genau der einen Probeöffnung; Gegenkontrollen gekipptes Bit und fremder Fingerabdruck gemessen"
  - "Entwicklungsteil getrennt abgelegt: documents/ trägt nur noch die 280 Entwicklungsdokumente, der Holdout-Klartext liegt in holdout-plain/ mit eigener Golddatei"
  - ".github/workflows/gate.yml: der eine Gate-Job in der Umgebung release-gate, nur workflow_dispatch, contents: read, Schlüssel nur auf einer Zeile des Messschritts"
  - "ci/eval/gate_run.py: Festlegung wiegen, öffnen, Messreihe mit Positivkontrolle, Aggregat-Bericht, Registerzeile als Artefakt"
affects: [04-20, 04-21, 04-23, 06, 08, 14]

# Actuals (#2632) , gleiche Skala wie estimateTokens (chars/4 über den realisierten Diff).
actuals:
  tokens: 53501
  tasks: 3
  commits: 5
plan_head_before: 8686d84ee51490fc5c7582f5cda43cb1558f1202
plan_head_after: 7d96827b784b0b72cf88a09fc14b73c246e1318b

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Festlegung vor der Messung: der sha256 des versiegelten Archivs steht im Repo, bevor irgendein Lauf es öffnet, und jede Öffnung wiegt zuerst"
    - "Die Ziehung wird nachgerechnet, nicht gewürfelt: der Teil jedes Dokuments steht seit dem Bau im Erzeugermanifest, seal_holdout.py prüft Besetzung, Disjunktheit und Datei-Hashes und legt dann fest"
    - "Ein Geheimnis hat genau einen Ort: der Name der Schlüsselvariable wird in Tests aus dem Tresor gelesen und nie ein zweites Mal buchstabiert"
    - "Trennung als gemessene Regel: Teil-zu-Ordner steht im local_manifest und wird mit Positivkontrolle erzwungen, nicht nur verabredet"

key-files:
  created:
    - ci/eval/seal_holdout.py
    - ci/eval/gate_run.py
    - ci/eval/holdout.sha256
    - ci/eval/holdout_split.json
    - .github/workflows/gate.yml
  modified:
    - backend/tests/test_holdout_seal.py
    - backend/tests/test_workflows.py
    - backend/tests/test_ci_corpus_budget.py
    - backend/tests/test_build_testset.py
    - backend/tests/test_build_testset_multilingual.py
    - ci/corpus/local_manifest.py
    - ci/corpus/local_manifest.json
    - ci/corpus/testset_manifest.json
    - .planning/holdout-openings.jsonl

key-decisions:
  - "O-04-01 nach Owner-Wort vom 23.12.2026 umgesetzt: Weg A (Umgebung release-gate), drei Läufe, Konten und Schlüssel legt der Owner selbst ab"
  - "Der Versiegelungs-Schlüssel entsteht lokal, liegt nur außerhalb des Baums und wird von niemandem außer dem Owner hochgeladen"
  - "Das Archiv erreicht den Runner über eine URL des Aufrufers: die Quelle ist gleichgültig, weil der festgeschriebene sha256 vor dem Öffnen geprüft wird"
  - "Die 20 fehlenden französischen Scan-Dokumente wurden nachgebaut statt ein unvollständiger Holdout versiegelt (Owner-Entscheid aus 04-12 war durch die beschaffte Sprachdatei gefallen)"

patterns-established:
  - "Gate-Schlüsselregel: nur gate.yml nennt die Variable, nur auf einer Zeile, nur aus den Secrets der Umgebung; die Regel liest den Namen aus dem Tresor und hat einen Selbsttest"
  - "holdout-plain/ als getrennter Klartext-Ort: ein Werkzeug, das auf documents/ und gold.jsonl zeigt, sieht kein Holdout-Dokument mehr"

requirements-completed: [REL-01]

coverage:
  - id: D1
    description: "Owner-Entscheid O-04-01 wörtlich mit Datum, je Frage einzeln, samt gerechneter Kosten dokumentiert"
    requirement: REL-01
    verification:
      - kind: other
        ref: "04-CONTEXT.md Nachtrag 23.12.2026 (Commit 758f818) und Abschnitt 'Task 1' dieser SUMMARY"
        status: pass
    human_judgment: false
  - id: D2
    description: "Holdout gezogen (120, 12 Zellen exakt auf Soll), versiegelt, sha256 festgeschrieben, Probeöffnung mit genau einer Registerzeile, Gegenkontrolle verändertes Archiv scheitert"
    requirement: REL-01
    verification:
      - kind: unit
        ref: "backend/tests/test_holdout_seal.py (44 Tests, u. a. test_the_split_occupies_every_holdout_cell_as_sampling_prescribes, test_an_archive_that_is_not_the_pinned_one_is_refused_against_the_real_pin)"
        status: pass
      - kind: other
        ref: "Messlauf seal_holdout.log: HOLDOUT-SEAL sha256=ea2078…, HOLDOUT-COUNTER-CONTROL ok, HOLDOUT-PROBE register_grown=1, Exit 0"
        status: pass
    human_judgment: false
  - id: D3
    description: "Gate-Weg steht: gate.yml (nur Dispatch, release-gate, contents: read) und gate_run.py; nur der eine Job kennt den Schlüssel"
    requirement: REL-01
    verification:
      - kind: unit
        ref: "backend/tests/test_workflows.py (Gate-Regeln mit Selbsttest) und test_holdout_seal.py::test_the_gate_run_opens_measures_and_registers_a_prepared_holdout"
        status: pass
    human_judgment: false

# Metrics
duration: ~1h 50m
completed: 2026-12-23
status: complete
---

# Phase 4 Plan 19: O-04-01 entscheiden, Holdout ziehen und versiegeln Summary

**Der Maßstab ist zu: 120 Holdout-Dokumente (nach dem Nachbau der französischen Scan-Zellen wirklich 120, nicht 114) liegen AESGCM-versiegelt hinter einem vorab festgeschriebenen sha256, die Probeöffnung steht als genau eine Registerzeile im Baum, der Entwicklungsteil liegt getrennt, und der Gate-Workflow der Umgebung release-gate ist der einzige Ort, der den Schlüssel je sehen wird.**

## Performance

- **Duration:** ~1h 50m
- **Started:** 2026-12-23T17:49:01Z
- **Completed:** 2026-12-23T19:45:00Z
- **Tasks:** 3 (Task 1 war vor dem Lauf entschieden und wird hier dokumentiert)
- **Files modified:** 14

## Task 1: O-04-01, Kostenrahmen, Konten und Umgebung (Owner-Entscheid, wörtlich)

Der Entscheid fiel am **23.12.2026, 07:35 UTC**, auf die Vorlage der Hauptsitzung (Empfehlungen: Weg A und drei Läufe). Owner wörtlich: **"Deine Empfehlungen übernehmen"**. Dokumentiert mit allen vier Antworten im Nachtrag von 04-CONTEXT.md (Commit 758f818) und in PROJECT.md. Je Frage einzeln:

1. **Schlüsselhaltung:** **WEG A** , das Geheimnis liegt in einer GitHub-Umgebung mit Pflichtfreigabe durch den Owner. Die Umgebung existiert im GitHub-Repo (Required Reviewer street1983nk, Branch-Policy nur main).
2. **Fremdmodell-Läufe:** **DREI**, Rahmen **21,60 $**. Die Rechnung aus 04-08/04-17: 120 Holdout-Dokumente zu je rund 16.000 Zeichen ergeben je Modell etwa 480.000 Eingabe- und 240.000 Ausgabe-Token; Gemini 3,84 $ plus GPT 3,36 $ sind **7,20 $ je Durchlauf**, drei Durchläufe **21,60 $**. Der Ausgabeteil ist eine Annahme: nach Lauf 1 werden die echten Kosten gegengerechnet, über dem Rahmen wird angehalten.
3. **Konten und Schlüssel:** der Owner legt beide Konten an und hinterlegt die API-Schlüssel selbst als Geheimnisse der Umgebung (PII_ANNOTATE_GEMINI_KEY, PII_ANNOTATE_OPENAI_KEY), nie im Chat. Beide Namen tragen bereits Werte in der Umgebung; das **Guthaben der Konten ist noch nicht geladen**, ein echter Fremdmodell-Aufruf gehört nicht zu diesem Plan (04-20). Vor dem ersten Aufruf sind die Nutzungsbedingungen beider Anbieter zu lesen und mit Abrufdatum zu zitieren (D-04-05, Beleg steht aus, siehe 04-17-SUMMARY).
4. **Name der Umgebung:** **release-gate** (Vorschlag der Vorlage, von der Empfehlungsübernahme umfasst).

Akzeptanzkriterien von Task 1: kein Schlüssel wurde vor dem Entscheid abgelegt (04-06 hat das erzwungen, nicht nur versprochen), die Umgebung wurde nicht von diesem Lauf angelegt (sie existierte durch den Owner), und die gerechneten Kosten stehen oben mit ihrer Rechnung.

## Task 2: Holdout gezogen, versiegelt, festgelegt

- **Ziehung nachgerechnet statt gewürfelt:** der Teil jedes Dokuments steht seit dem Bau (Seed 20261218 aus sampling.json) im Erzeugermanifest. `ci/eval/seal_holdout.py` prüft die Besetzung jeder Holdout-Zelle gegen sampling.json, die dokumentweise Disjunktheit zum Entwicklungsteil, die sha256 jeder Datei und die Goldzeilen gegen die Zählung, und legt erst dann fest.
- **Zellenbesetzung, gemessen:** alle 12 Zellen exakt auf Soll , DE 18/18 in docx, odt, pdf_scan, pdf_text; EN und FR je 6/6 in allen vier Formaten. 120 Dokumente, 2.160 Gold-Spannen, 960 Fehlalarmziele (3.120 Goldzeilen).
- **Versiegelung:** deterministisches tar (sortierte Namen, Zeit 0) aus manifest.json, gold.jsonl und den 120 Dateien; 14.745.600 Byte Klartext, 14.745.628 Byte versiegelt. **sha256 der Festlegung: `ea207833a430b8ddc5d7c0e79cabe0691ffbc75b4fe6b6f8fd12e688bf67eea7`** in `ci/eval/holdout.sha256`. Das Archiv selbst liegt gitignoriert unter ci/eval/out/ und kommt nie ins Repo.
- **Gegenkontrollen am echten Archiv:** ein gekipptes Bit scheitert am Siegel, obwohl sein Fingerabdruck nachgeführt wurde; dasselbe Archiv scheitert ohne Nachführung an der Festlegung, bevor ein Schlüssel gebraucht wird. Beides im Messlauf (HOLDOUT-COUNTER-CONTROL result=ok) und als dauerhafte Tests gegen den echten Pin.
- **Probeöffnung:** öffnet vollständig (Bytes gleich), Register wuchs um **genau eine Zeile** (opened_at 2026-12-23T19:20:59Z, commit c091f65…, reason "Probeoeffnung nach der Versiegelung (Plan 04-19)…", archive_sha256 = Festlegung). Registerstand: 1 Zeile.
- **holdout_split.json:** Kennungen je Zelle, Dokumenttyp und Namensherkunft nur als Verteilung ohne Sollprüfung (strata.holdout_balance_only), kein Text, kein Gold; ein Test läuft mit geschlossenem Wortmuster über jede Zeichenkette der Datei, mit Positivkontrolle.
- **Trennung (T-04-52):** die 120 Holdout-Dateien zogen nach `<testset>/holdout-plain/`, ihre 3.120 Goldzeilen nach `holdout-plain/holdout-gold.jsonl`; `gold.jsonl` behält die 7.280 Zeilen des Entwicklungsteils, `documents/` genau 280 Dateien. local_manifest.py kennt beide Orte, local_manifest.json ist neu gemessen (400 Zeilen, mismatched=0), und ein neuer Budget-Test erzwingt Teil-zu-Ordner mit Positivkontrolle.

## Task 3: Gate-Workflow (Weg A)

- **`.github/workflows/gate.yml`:** nur `workflow_dispatch` (Eingaben: archive_url, reason), `permissions: contents: read`, ein einziger Job `gate` in der Umgebung `release-gate`, timeout 30 min, Aktionen auf dieselben SHAs gepinnt wie die übrigen Workflows. Schritte: Archiv per URL holen und mit `sha256sum -c` gegen die Festlegung wiegen (vor jedem Öffnen), dann der eine Messschritt mit dem Schlüssel (genau eine Zeile `PII_HOLDOUT_KEY: … secrets …`), dann Artefakt-Upload (Aggregat-Bericht und Registerzeilen-Abschrift, `if: always()`, weil auch ein roter Lauf geöffnet hat).
- **`ci/eval/gate_run.py`:** Festlegung wiegen, `key_from_environment()`, `open_sealed()` (genau eine Registerzeile, Abschrift als Artefaktdatei, weil der Job mit contents: read nichts zurückschreiben kann), Klartext nur im Temporärverzeichnis, dann die Messreihe aus 04-22 (beide E1-Läufe mit Positivkontrolle, part=holdout, alle Tore des Grundlaufs einschließlich Ausgabe-Tor), Bericht nur in Aggregatform.
- **Schlüsselreichweite als Test:** `test_workflows.py` liest den Variablennamen aus dem Tresor (buchstabiert ihn nie), verlangt gate.yml als Pflichtworkflow, prüft Dispatch-only, contents: read, die Umgebung, genau einen Job und genau eine Secrets-Zeile; der Selbsttest lässt die Regel auf ein Leck in python.yml, einen Zweitjob und eine fehlende Secrets-Zeile feuern.
- **Ende-zu-Ende belegt ohne echten Schlüssel:** `test_the_gate_run_opens_measures_and_registers_a_prepared_holdout` fährt gate_run.py über einen präparierten Tresor (eigener Pin, eigenes Register, Wegwerfschlüssel über den Umgebungsweg): Pin zuerst, eine Registerzeile, Positivkontrolle besteht, baseline leckt alles, ceiling nichts, kein präparierter Wert erreicht Log oder Artefakt (Suche mit Positivkontrolle auf sich selbst), und ein gekipptes Bit wird vor jedem Schlüssel abgewiesen.
- **Der Workflow wurde NICHT gestartet:** das Geheimnis der Umgebung legt der Owner ab, das Guthaben ist nicht geladen, und ein Lauf gehört zu 04-20/04-23.

## Task Commits

1. **RED: rote Tests zuerst** - `63e058d` (test) - 11 Tests rot mangels Versiegelung und Workflow
2. **Abweichung: FR-Scan-Zellen nachgebaut** - `c091f65` (fix) - Testsatz vollständig (400), siehe Abweichung 1
3. **Task 2: Holdout versiegelt und festgelegt** - `2cb5e62` (feat)
4. **Task 3: Gate-Workflow und Gate-Lauf** - `3c0ba2c` (feat)
5. **pyright-Nacharbeit** - `7d96827` (style) - genaue Typen der Split-Leser, 0 Fehler

**Plan metadata:** eigener docs-Commit mit dieser SUMMARY, STATE, ROADMAP.

## Files Created/Modified

- `ci/eval/seal_holdout.py` - Ziehung prüfen, versiegeln, festlegen, Gegenkontrollen, Probeöffnung, Trennung; der Schlüssel entsteht lokal und verlässt den Rechner nicht
- `ci/eval/gate_run.py` - der Lauf des Gate-Jobs: wiegen, öffnen, messen, Aggregat-Bericht, Registerzeilen-Abschrift
- `ci/eval/holdout.sha256` - die Festlegung (ea207833…)
- `ci/eval/holdout_split.json` - Kennungen, Zellenbesetzung, Verteilungen; kein Text, kein Gold
- `.github/workflows/gate.yml` - der eine Job der Umgebung release-gate
- `.planning/holdout-openings.jsonl` - genau die eine Probeöffnung
- `ci/corpus/testset_manifest.json` - 400 Dokumente, blocked_cells leer (FR-Nachbau)
- `ci/corpus/local_manifest.py` / `local_manifest.json` - getrennte Orte je Teil, neu gemessen
- `backend/tests/test_holdout_seal.py` - +13 Tests (Split, Festlegung, Register, Gegenkontrolle am echten Pin, Gate-Lauf Ende-zu-Ende)
- `backend/tests/test_workflows.py` - Gate-Schlüsselregel mit Selbsttest
- `backend/tests/test_ci_corpus_budget.py`, `test_build_testset.py`, `test_build_testset_multilingual.py` - Layout der Trennung, Gold-Vereinigung, vollständiger Satz

## Decisions Made

- **Nachbauen statt unvollständig versiegeln:** Eine Versiegelung ist eine Einbahntür (der Pin im Repo macht jede spätere Änderung zum Manipulationsverdacht, T-04-51). Mit 114 von 120 Dokumenten zu versiegeln hätte den Owner-Entscheid "Sprachdatei bereitstellen" (gefallen am 22.12., fra.traineddata liegt unter C:\Users\Student\AppData\Local\Tesseract-OCR\tessdata) dauerhaft entwertet. Der dokumentierte Weg aus 04-12 wurde gefahren.
- **Archiv-Transport über URL mit Hash-Pin:** gate.yml nimmt eine beliebige URL an; nicht die Quelle trägt das Vertrauen, sondern die Festlegung im Baum. Damit braucht der Workflow weder Schreibrechte noch einen festen Speicherort.
- **Registerzeile als Artefakt statt Commit:** der Gate-Job hat contents: read und kann das Register nicht fortschreiben; die Abschrift geht als Artefakt hinaus und der Owner hängt sie an (das Register wächst nur, der Test hält das).
- **holdout-plain als Klartext-Quarantäne im Testsatzverzeichnis:** außerhalb des Baums, getrennt von documents/, mit eigener Golddatei; die Teil-zu-Ordner-Regel steht jetzt als Test mit Positivkontrolle.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blockade] Der Holdout hatte nur 114 von 120 Dokumenten: FR-Scan-Zellen nachgebaut**
- **Found during:** Task 2, Vorprüfung der Ziehung
- **Issue:** Das Erzeugermanifest trug 380 Dokumente; die Zelle holdout/fr/pdf_scan (6 Dokumente) und sieben Entwicklungszellen waren leer, weil fra.traineddata beim Bau (04-12) fehlte. Task 2 verlangt 120 Dokumente mit Zellbesetzung exakt nach sampling.json.
- **Fix:** Der Owner-Entscheid war inzwischen gefallen (Sprachdatei am 22.12. beschafft, siehe 04-22/deferred-items Befund 4). Der in 04-12 dokumentierte Lauf `build_testset.py <outdir> fr` wurde gefahren: 80 FR-Dokumente, 2 verworfen, 1.440 Gold-Spannen, Exit 0, keine leere Zelle; der Gold-Regress der 240 deutschen Dokumente und alle 165 Bindungstests grün. local_manifest.json neu gemessen (mismatched=0).
- **Files modified:** ci/corpus/testset_manifest.json, ci/corpus/local_manifest.json
- **Verification:** TESTSET-TOTAL documents=80 Exit 0; Manifest 400/0 blockiert; 165 passed
- **Committed in:** `c091f65`

**2. [Rule 1 - Bug] Ein Budget-Test kodierte den überholten Zustand "es gibt leere Zellen" als Pflicht**
- **Found during:** Abweichung 1, Budget-Testlauf
- **Issue:** `test_a_cell_of_the_test_set_that_is_empty_names_its_reason` verlangte `assert reasons` (mindestens eine leere Zelle). Nach dem Nachbau ist der Satz vollständig; der Test wäre für immer rot gewesen, obwohl der bessere Zustand eingetreten ist.
- **Fix:** Der Test verlangt jetzt die Vollständigkeit (eine leere Zelle wäre eine Regression) und hält die Regel "leere Zelle nennt ihren Grund und trägt nie Dokumente" mit einer Positivkontrolle am präparierten Zustand.
- **Files modified:** backend/tests/test_ci_corpus_budget.py
- **Committed in:** `c091f65`

**3. [Rule 2/3 - Folge der geplanten Trennung] Bindungstests und local_manifest kannten nur einen Ablageort**
- **Found during:** Task 2, Entwurf der Trennung
- **Issue:** Die Trennung (getrennte Verzeichnisse, verschiedene Namen) steht im Plan, aber vier Prüfstellen aus 04-09/04-12/04-16 banden Manifest, Dateien und Gold an den einen Ordner documents/ und die eine gold.jsonl; nach dem Umzug wären sie rot gewesen bzw. hätten den Umzug verhindert (local_manifest.py: Refused bei fehlender Datei).
- **Fix:** located()-Auflösung je Teil in local_manifest.py (doppelter Ort ist ein Fehler, kein Wahlrecht), Gold-Vereinigung in den Lese-Helfern der Testsatz-Tests, Pfadmuster des Budget-Tors um holdout-plain erweitert und dafür ein NEUER Test, der Teil-zu-Ordner erzwingt (mit Positivkontrolle). Nichts wurde weicher: vorher gab es die Regel gar nicht, jetzt ist sie ein Tor.
- **Files modified:** ci/corpus/local_manifest.py, backend/tests/test_build_testset.py, test_build_testset_multilingual.py, test_ci_corpus_budget.py
- **Committed in:** `2cb5e62`

**4. [Rule 1 - Bug] 16 pyright-Fehler durch dict[str, object] in den neuen Split-Lesern**
- **Fix:** dict[str, Any]; 0 Fehler, Verhalten unverändert.
- **Committed in:** `7d96827`

### Hinweis, keine Abweichung

- Eine lokale Probemessung des Gate-Laufs mit der echten Schlüsseldatei in einem Spiegelverzeichnis wurde vom Auto-Modus-Prüfer abgelehnt. Ersatz ist der dauerhaft laufende Ende-zu-Ende-Test über einen präparierten Tresor (gleicher Code-Pfad, Wegwerfschlüssel, eigener Pin); der erste Lauf über das ECHTE Archiv ist damit bewusst der erste CI-Lauf des Gates nach der Schlüsselablage durch den Owner.

## Was der Owner von Hand ablegen muss (nichts davon macht dieser Lauf)

1. **Drittes Geheimnis der Umgebung release-gate:** `PII_HOLDOUT_KEY` = der Inhalt der lokal erzeugten Schlüsseldatei `C:\Users\Student\pii-holdout-key\release-gate.holdoutkey` (eine Zeile, 64 Hex-Zeichen). Die Datei bleibt als lokaler Rückhalt liegen (Weg B bliebe damit jederzeit möglich); sie steht in keinem Commit, keinem Log und keinem Testartefakt (Geheimnis-Tor grün, Suche mit Positivkontrolle).
2. **Das versiegelte Archiv ablegen:** `ci/eval/out/holdout-sealed/holdout.sealed` (14.745.628 Byte) an einen per URL abrufbaren Ort, z. B. als Asset eines GitHub-Releases. Die Quelle ist gleichgültig: der Lauf wiegt gegen die Festlegung.
3. **Nach jedem Gate-Lauf:** die Artefakt-Datei opening-line.jsonl an `.planning/holdout-openings.jsonl` anhängen (das Register wächst nur; der Test "genau eine Zeile" wird dann vom Plan des Laufs fortgeschrieben).

## Known Stubs

Keine. Kein Platzhalter, kein übersprungener Test, kein nicht gelaufener Verify-Schritt; der nicht gestartete Workflow-Dispatch ist Planinhalt (kein Lauf, kein Push), nicht ein ausgelassener Beleg.

## Threat Flags

Keine neuen Oberflächen über das Register der Phase hinaus. gate.yml ist die in T-04-50 geplante Oberfläche; Umsetzung siehe unten.

## Threat Model Coverage

| Threat | Umsetzung | Beleg |
|---|---|---|
| T-04-50 Schlüssel in beliebigem Job | Geheimnis nur in der Umgebung release-gate, genau ein Job, genau eine Secrets-Zeile, kein anderer Workflow nennt den Namen | test_only_the_gate_job_of_the_gate_workflow_names_the_holdout_key samt Selbsttest |
| T-04-51 Holdout nach Ziehung verändert | sha256-Festlegung vor jeder Messung, AESGCM, Register nur wachsend; Gegenkontrollen am echten Pin | test_an_archive_that_is_not_the_pinned_one_is_refused_against_the_real_pin; HOLDOUT-COUNTER-CONTROL |
| T-04-52 Teile verwechselt | getrennte Verzeichnisse (documents/ gegen holdout-plain/), Disjunktheitstest, Teil-zu-Ordner-Tor, Pfad-Tor aus 04-06 unverändert grün | test_the_part_of_every_row_matches_its_folder; test_the_split_names_every_holdout_document_and_no_development_one |

## Quality Gates

Im Ordner backend, auf dem Endstand:

| Tor | Ergebnis |
|---|---|
| Vollsuite vorher (Basis 8686d84) | 4551 passed, 378 skipped (exakt die erwartete Basis) |
| Vollsuite nachher | 4564 passed, 378 skipped, Exit 0 (Basis 4551 plus die 13 neuen Tests dieses Plans) |
| `uv run pytest -q tests/test_holdout_seal.py tests/test_workflows.py` | 110 passed |
| `uv run ruff check . ../ci ../scripts` | All checks passed |
| `uv run ruff format --check . ../ci ../scripts` | 269 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | keine Meldung |
| `python -I ci/zoo/check_manifest.py ci/zoo --strict` | entries=29 findings=0 open=1 (Exit 1, bekannt offen Z07, unverändert vor und nach dem Lauf) |
| Geheimnis- und Text-Tor (test_public_artifacts, test_public_texts) | 17 passed |

## Verification gegen den Plan

- `cd backend && uv run pytest -q tests/test_holdout_seal.py tests/test_workflows.py` grün (110 passed)
- `test -s ci/eval/holdout.sha256` trifft zu
- Entscheid wörtlich im SUMMARY (oben), Zellbesetzung 18/6/6 je Zelle gemessen, Register genau eine Zeile

## Offen / für die Folgepläne

- **04-20** darf erst nach der Schlüssel- und Guthabenablage durch den Owner und nach dem zitierten Beleg der Nutzungsbedingungen (D-04-05) echte Aufrufe fahren.
- **Ein Neubau des Testsatzes** schriebe den Holdout wieder nach documents/ und erzeugte neue Datei-Hashes; die Versiegelung wäre damit veraltet und eine neue Festlegung ein sichtbarer, zu begründender Schritt (neuer Pin, neue Registerlage). Das ist Absicht, kein Versehen: der Pin soll jede stille Änderung sichtbar machen.
- Der STATE-Blocker "fra.traineddata fehlt" (04-12) ist durch diesen Plan erledigt und im STATE als gelöst markiert.

## Self-Check: PASSED

- ci/eval/seal_holdout.py, ci/eval/gate_run.py, ci/eval/holdout.sha256, ci/eval/holdout_split.json, .github/workflows/gate.yml, .planning/holdout-openings.jsonl: alle FOUND
- Commits 63e058d, c091f65, 2cb5e62, 3c0ba2c, 7d96827: alle FOUND (Vorfahren von HEAD)
- Vollsuite nachher 4564 passed, 378 skipped, Exit 0
