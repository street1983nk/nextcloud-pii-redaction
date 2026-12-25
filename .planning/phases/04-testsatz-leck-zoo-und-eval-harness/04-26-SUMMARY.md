---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 26
subsystem: testing
status: complete
tags: [holdout, neuversiegelung, gold-form-2, pin, register, owner-ok]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Gold der Form 2 und regold.py mit --write-manifest fuer CI-Korpus und Entwicklungsteil (04-25); erstes Siegel, Pin ea207833 und Register (04-19, 04-23)"
provides:
  - "seal_holdout.py --reseal: Neuversiegelung nur mit dem vorhandenen Schluessel ueber key_from_environment, nie erzeugt, nur bei byte-gleichen Dokumenten und Gold der Form 2"
  - "regold.py --part holdout --write-manifest neben holdout-gold.v1.jsonl, Abweisung vor der Registerzeile"
  - "Holdout mit Gold der Form 2 (2235 Goldeintraege, 3195 Zeilen) versiegelt, neuer Pin f0e9f00b, previous_archive ea207833 im Split, Altbestand holdout.ea207833a430.sealed"
  - "Register 12 Zeilen; Registertest kennt die lokalen Oeffnungen der Plaene 04-19 und 04-26"
  - "04-MEASUREMENTS.json Abschnitt holdout_neues_siegel"
affects: [04-27, 04-28, 04-21]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 ueber den realisierten Diff
# 271bb90..855e921 ohne SUMMARY. 124512 Zeichen, davon gut die Haelfte Manifeste und Split.
actuals:
  tokens: 31128
  tasks: 3
  commits: 5
plan_head_before: 271bb9011ba59fadbbcbe386e8a2961274c223b1
plan_head_after: 855e921c4af638fae2ff4d497ad482cc2ed34e05

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Neuversiegelung als Einbahntuer mit Ruecklicht: alles pruefen, bevor etwas geschrieben wird; das alte Archiv bleibt mit seinem sha256 im Namen liegen, der alte Pin steht als previous_archive im Split"
    - "Ein Werkzeug, das einen Schluessel braucht, nimmt ihn nur ueber den Tresor und kennt keinen Variablennamen; der Test sperrt den Erzeugungsweg ueber eine Fixture"
    - "Ein falscher Aufruf eines Holdout-Werkzeugs wird vor der Registerzeile abgewiesen und ist keine Oeffnung"

key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-26-SUMMARY.md
  modified:
    - ci/eval/seal_holdout.py
    - ci/corpus/regold.py
    - ci/corpus/testset_manifest.json
    - ci/corpus/local_manifest.json
    - ci/eval/holdout.sha256
    - ci/eval/holdout_split.json
    - .planning/holdout-openings.jsonl
    - backend/tests/test_holdout_seal.py
    - backend/tests/test_gold_occurrences.py
    - backend/tests/test_build_testset.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json

key-decisions:
  - "Owner 25.12.2026 (wörtlich \"Ok\"): owner_siegelt, Öffnungen (1) bis (4) freigegeben; der Owner fuhr den Siegelbefehl selbst"
  - "--reseal verlangt --commit mit 40 Hexzeichen, damit die Registerzeile der Probeöffnung ihren Stand nennt"
  - "Liegen unter dem Namen des Altbestands dieselben Bytes, gilt er als aufgehoben; eine andere Datei dort ist ein Abbruch"
  - "HOLDOUT_ROWS_BEFORE_GOLD_V2 bewusst abgelöst durch HOLDOUT_ROWS_AFTER_GOLD_V2; der Fingerabdruck ohne Zählungen (17d7b41c) hält sha256 und Größe der 120 Holdout-Dateien vor und nach dem Plan fest"
  - "Lokale Öffnungen ohne Lauf sind nur für die Pläne 04-19 und 04-26 erlaubt, und jede nennt ein in diesem Baum versiegeltes Archiv"
---

# Phase 4 Plan 26: Neues Siegel des Holdouts mit Gold der Form 2 Summary

**Der Holdout trägt jetzt Gold der Form 2: dieselben 120 Dokumente (sha256 120 von 120), alte Form 3120 von 3120 Zeilen Byte für Byte gleich, derselbe Schlüssel. Versiegelt und neu gepinnt auf `f0e9f00b…`, der alte Pin `ea207833…` steht als previous_archive im Split, und jede der beiden Öffnungen steht als eine Zeile im Register (jetzt 12).**

## Owner-Antwort, wörtlich mit Datum, je Öffnung

Frage vom 25.12.2026: "Gibst du die Öffnungen 1 bis 4 frei, mit dir als dem, der den Siegelbefehl ausführt?" Antwort des Owners am 25.12.2026, wörtlich: **"Ok"**. Damit gilt `owner_siegelt`.

| Öffnung | Plan | Owner-Antwort | Stand |
|---|---|---|---|
| (1) regold.py --part holdout: liest Dokumente und alte Goldzeilen aus holdout-plain, schreibt Gold der Form 2 und Zählungen | 04-26 | 25.12.2026, wörtlich "Ok" | gefahren vom Ausführer, Registerzeile 11 |
| (2) Probeöffnung des neuen Archivs durch seal_holdout.py --reseal | 04-26 | 25.12.2026, wörtlich "Ok" | gefahren vom Owner selbst, Registerzeile 12 |
| (3) Öffnen von run.sealed aus Lauf 2 | 04-27 | 25.12.2026, wörtlich "Ok" | offen, gehört zu 04-27 |
| (4) Öffnen des neuen Archivs für die Neuauswertung | 04-27 | 25.12.2026, wörtlich "Ok" | offen, gehört zu 04-27 |

Weg des Schlüssels: Der Owner hat den Siegelbefehl in seinem PowerShell-Fenster gefahren, mit `PII_HOLDOUT_KEY_FILE` auf seiner Datei aus 04-19, und danach die Variable entfernt. Der Ausführer hat die Variable nie gesetzt und keine Schlüsseldatei gelesen.

## Performance

- **Duration:** rund 45 min Arbeit, Start 2026-12-25T04:22Z, Abschluss 2026-12-25 gegen 05:15Z, mit zwei Haltepunkten für die Owner-Antwort und den Siegelbefehl
- **Tasks:** 3 von 3
- **Files modified:** 11

## Accomplishments

- **Task 1:**
  - `seal_holdout.py --reseal` bekommt den Schlüssel nur über `key_from_environment()`. `--key-file` zusammen mit `--reseal` bricht ab. Ist kein Schlüsselweg gesetzt, endet der Lauf mit Exit 2 und der Meldung "es wurde nichts geschrieben".
  - Vor jedem Schreiben laufen diese Prüfungen: Ziehung, sha256 jeder Datei, Form 2 jeder Goldzeile, Pin des vorhandenen Archivs und `--commit`.
  - Danach: Altbestand mit sha256-Namen aufheben, neues Archiv, Pin, Gegenkontrollen, eine Probeöffnung und Split mit previous_archive. Die Trennung läuft nicht erneut.
  - `regold.py --part holdout --write-manifest` arbeitet nach dem Muster des Entwicklungsteils.
  - Alles ist an einem vorbereiteten Tresor in tmp_path belegt. Eine Fixture hält echten Pin, echtes Register und echten Split vor und nach jedem Test fest.
- **Task 2:** Owner-OK eingeholt, siehe oben.
- **Task 3:**
  - Öffnung (1) mit Exit 0, danach die Zählungen in beiden Manifesten.
  - Öffnung (2) vom Owner mit Exit 0. Pin, Split und Register danach vom Ausführer unabhängig nachgeprüft.
  - Registertest angepasst und Abschnitt `holdout_neues_siegel` geschrieben.

## Zahlen

| Größe | Wert |
|---|---|
| Dokumente / sha256 gleich vor und nach dem Lauf | 120 / 120 von 120 |
| Alte Form gleich | 120 von 120 Dokumenten, 3120 Zeilen (2160 Gold, 960 Fallen) |
| Goldeinträge alt gegen neu | 2160 gegen 2235 (75 Folgestellen F1: docx PERSON 30, pdf_scan PERSON 45) |
| Goldzeilen im Archiv alt gegen neu | 3120 gegen 3195 |
| Einsetzungen verortet / unverortet | 2157 / 3 (pdf_scan PERSON: fehlt 1, vergeben 1, zeichen 1) |
| Leseformen Gold (zeichen) | 23, alle pdf_scan: PERSON 11, SOCIAL_NUMBER 5, ID_CARD 3, IBAN 2, PLZ 2 |
| Leseformen Fallen | 10 |
| Umbruchform | pdf_scan PERSON 20, SOCIAL_NUMBER 12; pdf_text PERSON 19, SOCIAL_NUMBER 12 |
| Nur gezählt | 10 HOUSE_NUMBER (odt 3, pdf_scan 7) |
| Fallen verortet / unverortet | 957 / 3 |
| Pin alt / neu | ea207833a430b8ddc5d7c0e79cabe0691ffbc75b4fe6b6f8fd12e688bf67eea7 / f0e9f00b80f3215853c78124c88bc05402c552ac219968d83cede3a51a546ab8 |
| Archiv alt / neu | 14745628 / 15308828 Byte (tar 15308800) |
| holdout-gold.v1.jsonl | sha256 ca3547ac…6d43, 607856 Byte, gleich dem Wert in local_manifest.json vor dem Plan |
| holdout-gold.jsonl (Form 2) | sha256 2df8f908…f108, 1175144 Byte |
| Register | 10 vorher, 12 nachher, nur gewachsen (cmp gegen den Stand von 915995e) |

Registerzeile 11 (Öffnung 1):
`{"opened_at": "2026-12-25T04:44:04Z", "commit": "", "reason": "Plan 04-26: Gold der Form 2 aus holdout-plain, nur Zaehlungen, Owner-OK 2026-12-25", "run_url": "", "report_sha256": "", "archive_sha256": "ea207833a430b8ddc5d7c0e79cabe0691ffbc75b4fe6b6f8fd12e688bf67eea7"}`

Registerzeile 12 (Öffnung 2):
`{"opened_at": "2026-12-25T05:00:35Z", "commit": "915995ed122db047033fc6a6945caf4d512f98a5", "reason": "Probeoeffnung nach der Neuversiegelung (Plan 04-26): das Archiv mit Gold der Form 2 kommt vollstaendig zurueck", "run_url": "", "report_sha256": "", "archive_sha256": "f0e9f00b80f3215853c78124c88bc05402c552ac219968d83cede3a51a546ab8"}`

## Nachprüfung nach dem Siegelbefehl (vom Ausführer, nur lesend im Haupt-Checkout)

- **Protokoll** `C:\Users\Student\pii-reseal-04-26.log` (UTF-16, sha256 a8f83e0b…8229). Es enthält nur Kennungen und Zahlen:
  - `HOLDOUT-RESEAL-CHECK documents=120 gold_lines=3195 form=2 previous=ea207833…`
  - `HOLDOUT-KEPT name=holdout.ea207833a430.sealed result=written`
  - `HOLDOUT-SEAL sha256=f0e9f00b…`
  - `HOLDOUT-COUNTER-CONTROL result=ok findings=0`
  - `HOLDOUT-PROBE opened=equal register_grown=1`
  - `HOLDOUT-TOTAL result=ok`
- **sha256 im Haupt-Checkout:** `holdout.sealed` hat f0e9f00b, gleich dem Pin in ci/eval/holdout.sha256. `holdout.ea207833a430.sealed` hat ea207833, gleich dem alten Pin. Die Sicherungen beim Owner tragen dieselben sha256.
- **Split:** Gegenüber 915995e haben sich nur diese Felder geändert:
  - plan 04-26, sealed_on 2026-12-25, gold_lines 3195,
  - name_origin der Verteilung (Gold-Spannen je Herkunft, folgt Form 2),
  - archive (sha256, bytes),
  - neu previous_archive {ea207833…, 14745628, holdout.ea207833a430.sealed},
  - der Zusatz im Feld about.

  Kennungen und Zellen sind unverändert.
- **Register:** nur gewachsen, Zeile 12 nennt den neuen Pin und den Commit 915995e.

Das Gold-Protokoll `C:\Users\Student\pii-regold-holdout-04-26.log` (sha256 9941871c…dc36) hat 127 Zeilen: 120 REGOLD-DOC (alle result=ok), REGOLD-TOTAL, REGOLD-AGGREGATE und 5 TESTSET-SOURCE-Zeilen. Diese nennen Quellkennungen des öffentlichen Korpus mit Zahlen. Kein Wert steht darin.

## Mutationsproben (Task 1, je Rückstellung per git checkout der Datei, danach git status leer)

| Mutation | rote Tests |
|---|---|
| M1 --key-file mit --reseal erlaubt | 1 |
| M2 Schlüssel erzeugt statt aus der Umgebung | 9 |
| M3 Form-2-Prüfung aus | 1 |
| M4 Pin des vorhandenen Archivs ungeprüft | 1 |
| M5 andere Datei unter dem Altbestandsnamen erlaubt | 1 |
| M6 Altbestand nicht aufgehoben | 2 |
| M7 Trennung läuft erneut | 1 |
| M8 previous_archive fehlt | 1 |
| M9 --commit ungeprüft | 1 |
| M10 Probeöffnung mit Grund von 04-19 | 1 |
| M11 sha256 je Datei ungeprüft | 1 |
| M12 Pin nicht neu geschrieben | 3 |
| R1 alte Form des Holdouts nicht gegen v1 | 1 |
| R2 --out beim Holdout ungeprüft | 1 |
| R3 local_manifest misst gold_file statt holdout_gold_file | 1 |
| R4 v1 beim Holdout nicht verlangt | 1 |

Der Rot-Commit b67d830 hatte 13 rote Tests in test_holdout_seal.py und 1 roten in test_gold_occurrences.py.

## Qualitäts-Gates

Alle aus backend/, Ausgabe in Datei, echter Exit-Code, Stand 855e921 (Code und Tests gleich 7a7e6f5):

- ruff check . ../ci ../scripts: Exit 0
- ruff format --check . ../ci ../scripts: Exit 0 (273 Dateien)
- pyright basic (PYRIGHT_PYTHON_FORCE_VERSION=latest): Exit 0, 0 Fehler
- vulture: Exit 0
- Vollsuite mit PII_TESTSET_DIR auf leerem Ordner: Exit 0, 4821 passed, 380 skipped, 3 Warnungen (CrossFinding aus test_zoo_cross_phase3.py, bestehend)
- Plan-Verify: test_holdout_seal.py, test_build_testset.py und test_workflows.py grün, auch gegen den neuen Pin
- Akzeptanz: `key_from_environment` 3-mal und `reseal` 11-mal in Zeilen ohne Kommentar von seal_holdout.py. Neuer Pin ungleich ea207833. `previous_archive` einmal im Split. Register 12 Zeilen. `holdout_neues_siegel` einmal in 04-MEASUREMENTS.json.

## Task Commits

1. **Task 1 rot:** `b67d830` test(04-26)
2. **Task 1 grün:** `c4d37b2` feat(04-26)
3. **Task 3 Gold-Nachzug, Manifeste, Registerzeile 11, Tests:** `915995e` feat(04-26)
4. **Task 3 neuer Pin, Split, Registerzeile 12:** `7a7e6f5` chore(04-26), von der Hauptsitzung im Haupt-Checkout committet nach dem Siegelbefehl des Owners, als street1983nk. Der Worktree wurde per `git merge --ff-only` nachgespult.
5. **Task 3 Messabschnitt:** `855e921` docs(04-26)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] regold.py: --write-manifest für den Holdout freigegeben**
- **Found during:** Task 1, Auftrag aus dem offenen Punkt von 04-25
- **Issue:** Task 3 verlangt die Zählungen der Holdout-Zeilen in den Manifesten. regold.py wies `--write-manifest` beim Holdout aber ab.
- **Fix:** Die Freigabe folgt dem Muster des Entwicklungsteils, mit holdout-gold.v1.jsonl und der Messung von `holdout_gold_file`. Die Abweisung kommt vor der Registerzeile. Getestet ist das am vorbereiteten Holdout aus drei CI-Dateien.
- **Files modified:** ci/corpus/regold.py, backend/tests/test_gold_occurrences.py
- **Commit:** b67d830, c4d37b2

**2. [Rule 2 - Critical] Fingerabdruck der Holdout-Zeilen ohne Zählungen**
- **Found during:** Task 1
- **Issue:** Der Plan verlangt, dass sha256 und Größe der 120 Holdout-Zeilen vor und nach dem Plan gleich sind (Test). Ein Fingerabdruck des Stands vor dem Plan fehlte.
- **Fix:** `HOLDOUT_ROWS_WITHOUT_COUNTS` (17d7b41c…), gemessen auf 271bb90. Dieselbe Rechnung über die vollen Zeilen trifft den alten Fingerabdruck, das ist die Gegenkontrolle.
- **Files modified:** backend/tests/test_build_testset.py
- **Commit:** b67d830

**3. [Rule 1 - Bug] Registertest verlangte für jede spätere Öffnung einen CI-Lauf**
- **Found during:** Task 3
- **Issue:** Die lokalen Öffnungen aus (1) und (2) haben keinen run_url, und Zeile 0 trägt nach dem neuen Siegel den alten Pin.
- **Fix:** Ausnahme nur für die Pläne 04-19 und 04-26, mit Positivkontrolle. Jede lokale Zeile muss ein in diesem Baum versiegeltes Archiv nennen, also den Pin oder previous_archive.
- **Files modified:** backend/tests/test_holdout_seal.py
- **Commit:** 915995e

### Abweichungen im Ablauf

- **Ort von Öffnung (1):** Der Auftrag lautete, im Haupt-Checkout zu arbeiten. Ein Hook lehnt git-Aufrufe des isolierten Ausführers dort ab. Öffnung (1) lief deshalb im Worktree auf c4d37b2. Die Wirkung ist gleich: derselbe Pin, Testsatz und Quellkorpus außerhalb beider Bäume (mit `--testset` und `PII_CORPUS_PUBLIC_DIR` ausdrücklich gesetzt), Register und Manifeste im Commit 915995e. Die Hauptsitzung hat main vor dem Siegelbefehl auf 915995e vorgespult.
- **Lage des alten Archivs:** Meine Angabe am Haltepunkt war falsch. Das echte Archiv lag nicht im Haupt-Checkout unter ci/eval/out/holdout-sealed. Es lag nur im alten Worktree agent-a9d56fcb7f0e08d66 und als Sicherung in `C:\Users\Student\pii-holdout-key\holdout.sealed`. Die Hauptsitzung hat die Sicherung vor dem Lauf nach `ci/eval/out/holdout-sealed/holdout.sealed` im Haupt-Checkout kopiert; der Ordner ist gitignored. Die Kopie trägt sha256 ea207833, gleich dem Pin, und `--reseal` hat das vor dem Schreiben selbst geprüft. Das neue Archiv ist zusätzlich als `C:\Users\Student\pii-holdout-key\holdout-f0e9f00b.sealed` gesichert.
- **Commit von Pin, Split und Registerzeile 12:** Diesen Commit (7a7e6f5) hat die Hauptsitzung gemacht, nicht der Ausführer. Der Ausführer hat danach nachgespult und alles unabhängig geprüft.

## Issues Encountered

- In mehreren Bash-Aufrufen stand `< /dev/null` am letzten Glied einer Pipe. Dann las `head`, `tail` oder `grep -c` aus /dev/null statt aus der Pipe, und die Ausgabe war leer. Das betraf auch eine frühe Prüfung der Commit-Trailer. Sie ist mit richtiger Umleitung wiederholt worden: 0 Treffer für Co-Authored-By, Claude-Session und closes. Kein Ergebnis dieses SUMMARY stützt sich auf eine der leeren Ausgaben.

## Known Stubs

Keine.

## Threat Flags

Keine neue Oberfläche außerhalb des Bedrohungsmodells. T-04-70 bis T-04-73 sind umgesetzt:
- Owner-OK vor jeder Öffnung, Registerzeile vor dem Lesen,
- Schlüssel nur über den Tresor und vom Owner gefahren,
- sha256 120 von 120 und Fingerabdruck ohne Zählungen,
- Altbestand mit sha256-Namen und previous_archive.

## Next Phase Readiness

- **04-27:** Öffnungen (3) und (4) sind vom Owner am 25.12.2026 freigegeben (wörtlich "Ok"). Der Weg des Schlüssels ist owner_siegelt, also fährt der Owner den Befehl mit dem Schlüssel. Registerstand vor 04-27: 12 Zeilen.
- **Registerzeile 11 hat `commit` leer:** regold.py kennt kein `--commit`. Den Stand der Öffnung belegt der Commit 915995e, der die Zeile trägt.

## Self-Check: PASSED

- Dateien: ci/eval/seal_holdout.py, ci/corpus/regold.py, ci/eval/holdout.sha256, ci/eval/holdout_split.json, .planning/holdout-openings.jsonl, 04-MEASUREMENTS.json, alle FOUND
- Commits b67d830, c4d37b2, 915995e, 7a7e6f5, 855e921 sind Vorfahren von HEAD
