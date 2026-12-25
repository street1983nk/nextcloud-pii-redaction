---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 32
subsystem: eval-holdout
status: complete
tags: [holdout, wiederherstellung, siegel, register, T-04-90, T-04-91, T-04-92, T-04-93]
requires:
  - 04-31 (plain_folder im Tresor)
provides:
  - restore_plain, seal_holdout.py --restore-probe und --restore --into
  - Abbruch mit Hinweis in --reseal, regold.py --part holdout und local_manifest.py ohne Klartext-Ordner
  - local_manifest.py --holdout-from
  - regold.py --part holdout --commit (Hinweis 8)
affects:
  - 04-33 (die Probe des Owners)
tech-stack:
  added: []
  patterns:
    - "Prüfen im Speicher vor dem Schreiben, danach Nachmessen auf der Platte"
    - "Temporärordner über tempfile.TemporaryDirectory mit Naht RESTORE_SCRATCH für Tests"
key-files:
  created:
    - backend/tests/test_local_manifest.py
  modified:
    - ci/eval/seal_holdout.py
    - ci/corpus/regold.py
    - ci/corpus/local_manifest.py
    - backend/tests/test_holdout_seal.py
    - backend/tests/test_gold_occurrences.py
decisions:
  - "Das alte Gold steht als OLD_GOLD_SHA256/OLD_GOLD_BYTES in seal_holdout.py, Quelle git show 271bb90:ci/corpus/local_manifest.json"
  - "restore_plain prüft manifest.json und jede Datei im Speicher, bevor geschrieben wird; eine Abweichung der Siegel vom Festgehaltenen ist ein Abbruch, kein Teilergebnis"
  - "Gold-Dateien heißen in der Ausgabe gold_form2 und gold_v1, Dokumente mit ihrer Kennung; nie ein Dateiname des Klartext-Ordners"
  - "Hinweis 8 umgesetzt: regold.py --part holdout verlangt --commit (40 Hex) und schreibt ihn in die Registerzeile"
metrics:
  duration: "rund 25 min"
  completed: 2026-12-25
actuals:
  tokens: 16880
  tasks: 3
  commits: 7
plan_head_before: 645ad22a75439830d22bbf7e55dfd51f163ffc2e
plan_head_after: 7c6cf3724146d1ab2104d84516fbd75de0cff5f9
---

# Phase 4 Plan 32: Wiederherstellung aus den Siegeln vor dem Löschen Summary

`seal_holdout.py` stellt den Klartext-Ordner des Holdouts jetzt aus beiden Siegeln her: die Dokumente und das Gold der Form 2 aus dem heutigen Archiv f0e9f00b, das alte Gold aus dem Vorgänger ea207833, jede Datei gegen ihren festgehaltenen sha256 vor und nach dem Schreiben, je Archiv genau eine Registerzeile. `--restore-probe` vergleicht das Ergebnis in einem Temporärordner mit dem heutigen Ordner und löscht ihn in jedem Fall; `--restore --into DIR` legt einen neuen Ordner außerhalb des Baums an und räumt ihn bei jeder Abweichung ab. Ohne Klartext-Ordner brechen `--reseal`, `regold.py --part holdout` und `local_manifest.py` vor Schlüssel und Registerzeile ab und nennen den Weg; `local_manifest.py --holdout-from DIR` nimmt den Holdout aus einem wiederhergestellten Ordner.

## Owner-Freigabe

Owner-Freigabe vom 25.12.2026, Sammelfrage der Hauptsitzung "Gibst du die vier Punkte frei?", Antwort wörtlich "Ja". Daraus für diesen Plan: Task 2 nimmt Hinweis 8 aus 04-SECURITY.md mit (`regold.py --part holdout` schreibt künftig den Commit in die Registerzeile, `--commit` mit 40 Hex).

## Ergebnis je Task

| Task | Inhalt | Rot | Grün |
|------|--------|-----|------|
| 1 (tracer) | `restore_plain`, `unpack_sealed`, `compare_plain`, `--restore-probe`; `LOCAL_OPENING_PLANS` mit "Plan 04-33" und Positivkontrolle | b64288c (8 rot) | 5fc54c2 |
| 2 | `--restore --into DIR --reason --commit`, Abbruch von `--reseal` ohne Ordner vor dem Schlüssel, Modulkopf "Nach dem Löschen des Klartext-Ordners"; Hinweis 8 in regold.py | babf7b3 (12 rot) | e458ff5 |
| 3 | regold.py und local_manifest.py ohne Ordner, `--holdout-from`, neue test_local_manifest.py | e5cafcf (7 rot) | 1491d72 |
| Nachzug | pyright reportRedeclaration im Testmodul (zweite Funktion `_no_commit`) | | 7c6cf37 |

Tracer-Tor nach Task 1: `<verify>` grün (85 Fälle), danach Ausbau.

Akzeptanz: `restore-probe` in seal_holdout.py 5 Treffer, `--into` 10, `holdout-from` in local_manifest.py 9, "Plan 04-33" in test_holdout_seal.py vorhanden; echtes Register vor und nach allen Läufen 15 Zeilen (auch nach jeder Mutationsprobe gezählt). Das vorbereitete Fixture wiegt zusätzlich ci/corpus/local_manifest.json vor und nach jedem Fall.

Ausgabezeilen der Probe: `HOLDOUT-RESTORE role=today|previous archive=<sha256> plain_bytes=<n>`, je Abweichung `HOLDOUT-RESTORE-DIFFERS|MISSING|EXTRA id=<Kennung>`, `HOLDOUT-RESTORE-COMPARE files=<n> equal=<n> differs=<n> missing=<n> extra=<n>`, `HOLDOUT-RESTORE-TOTAL result=ok|differs documents=<n>`.

## Mutationsproben

Jede an einer Sicherungskopie, Rückstellung mit sha256 geprüft (alle `restored=yes`).

| Mutation | Eingriff | Rote Tests |
|----------|----------|-----------|
| P1 | Temporärordner nicht gelöscht (mkdtemp statt TemporaryDirectory) | 6 |
| P2 | Vorgänger nicht geöffnet (altes Gold aus dem heutigen Archiv) | 4 |
| P3 | Vergleich übersprungen (wiederhergestellt gegen sich selbst) | 2 |
| P4 | Schlüssel erzeugt statt gelesen | 6 |
| Q1 | DIR bleibt nach einer Abweichung liegen | 1 |
| Q2 | `--reseal` prüft den Klartext-Ordner nicht | 1 |
| Q3 | regold.py schreibt den Commit nicht ins Register | 1 |
| R1 | regold.py ohne Ordnerprüfung vor der Registerzeile | 1 |
| R2 | local_manifest.py ohne Abbruch bei fehlendem Ordner | 1 |
| R3 | Klartext-Ordner und `--holdout-from` zugleich erlaubt | 1 |
| R4 | `--holdout-from` im Baum erlaubt | 1 |

## Gates (Datei mit echtem Exit-Code)

| Gate | Ergebnis |
|------|----------|
| Vollsuite `pytest -q -rs -m "not container" -x`, `PII_TESTSET_DIR` leer | 4942 passed, 83 skipped, Exit 0 |
| `ruff check . ../ci ../scripts` | Exit 0 |
| `ruff format --check . ../ci ../scripts` | Exit 0 |
| pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`) | erst 1 error (reportRedeclaration), nach 7c6cf37 0 errors, Exit 0 |
| vulture | Exit 0 |

Nach 7c6cf37 lief test_holdout_seal.py erneut grün (84 passed); die Umbenennung ändert kein Verhalten, weil das Wörterbuch der Neuversiegelung die erste Funktion schon beim Import gebunden hatte. Kein Workflow und kein Shellskript berührt.

## Deviations from Plan

### Auto-fixed Issues

**1. [Owner-Freigabe] Hinweis 8 in Task 2**
- regold.py gehört laut Plan zu Task 3; der Owner hat Hinweis 8 für Task 2 freigegeben. Umgesetzt in e458ff5 mit Tests in babf7b3. Alle bisherigen Holdout-Aufrufe in test_gold_occurrences.py tragen jetzt `--commit`.

**2. [Rule 2] Prüfung im Speicher vor dem Schreiben**
- Der Plan verlangt die Prüfung jeder geschriebenen Datei; zusätzlich prüft `restore_plain` jede Datei schon im Speicher, damit eine Abweichung der Siegel nie Klartext auf die Platte legt (T-04-90). Die Prüfung nach dem Schreiben bleibt (Test mit verdorbener Datei nach dem Schreiben, Mutation Q1).

**3. [Rule 3] Naht `main(target=...)` in local_manifest.py**
- Ohne sie schriebe ein Verhaltenstest das echte local_manifest.json; der Standard bleibt `TARGET`.

**4. [Rule 1] pyright reportRedeclaration**
- Zwei Funktionen `_no_commit` im Testmodul; die neue heißt `_restore_without_commit` (7c6cf37).

## Was 04-33 vom Owner braucht

Die Probe beider Siegel läuft mit dem Schlüssel des Owners in seinem eigenen PowerShell-Fenster; Befehle und erwartete Zeilen stehen in der Rückmeldung an die Hauptsitzung und in 04-33-PLAN.md. Erwartet werden zwei Registerzeilen (16 für f0e9f00b, 17 für ea207833), beide mit "Plan 04-33" im Grund, leerem run_url und dem Commit des Laufs.

## Offene Punkte

- Unbelegt bis zur Probe: ob gold.jsonl in f0e9f00b Byte für Byte der Datei holdout_gold_file auf der Platte gleicht (sha256 2df8f908) und ob gold.jsonl in ea207833 dem alten Gold (ca3547ac, 607856 Byte) gleicht. Weicht eines ab, bricht `restore_plain` vor dem Schreiben ab und nennt die Rolle (gold_form2 oder gold_v1); dann ist die Löschung nicht freizugeben.
- Ein frisch gebauter, noch ungetrennter Testsatz (Holdout noch in documents/) ist für local_manifest.py jetzt ein Abbruch, weil der Klartext-Ordner fehlt. Seit 04-19 entsteht kein solcher Satz mehr; ein Neubau müsste erst durch seal_holdout.py.

- Für 04-33 Task 3: Seit Hinweis 8 bricht `regold.py --part holdout` ohne `--commit` schon an dieser Pflicht ab (Exit 2, Meldung nennt `--commit`), noch vor der Prüfung des Ordners. Die Nachprüfung "Abbruch ohne Klartext-Ordner" braucht deshalb `--commit <HEAD>` im Befehl, sonst belegt sie den falschen Abbruch.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Threat-Registers: die beiden neuen Öffnungswege sind T-04-90 bis T-04-93 zugeordnet.

## Self-Check: PASSED

- ci/eval/seal_holdout.py enthält `restore-probe` und `--into`, backend/tests/test_local_manifest.py liegt vor
- Commits b64288c, 5fc54c2, babf7b3, e458ff5, e5cafcf, 1491d72, 7c6cf37: alle Vorfahren von HEAD
