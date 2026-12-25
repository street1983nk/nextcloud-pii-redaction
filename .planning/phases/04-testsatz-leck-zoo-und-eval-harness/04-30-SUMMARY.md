---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 30
subsystem: testing
status: complete
tags: [gate, positivkontrolle, fingerprint, gate-yml, canary, step-logs, t-04-83, t-04-84, t-04-85, t-04-86]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Gate-Lauf gate_run.py mit run_over(part=holdout) (04-19, 04-23), Hinweise 2, 3 und 5 in 04-SECURITY.md"
provides:
  - "Teil holdout druckt bei gescheiterter Positivkontrolle nur doc, category und missing=<n>, kein Fingerabdruck"
  - "gate_order_findings: gate.yml wiegt mit sha256sum gegen ci/eval/holdout.sha256, bevor der Messschritt genau die gewogene Datei öffnet"
  - "ci/canary.sh --step-logs mit Positivkontrolle, ohne den Vertrag von ci/lib.sh"
  - "sandbox.yml und python.yml: Zoo-Schritte mit set -euo pipefail und tee in RUNNER_TEMP/step-logs, Suchschritt mit if: always() am Ende"
affects: [04-31, 04-36]

# Actuals (#2632), gleiche Skala wie estimateTokens: chars/4 über den realisierten Diff
# 773e832..d9f46ee ohne dieses SUMMARY (46189 Zeichen).
actuals:
  tokens: 11500
  tasks: 3
  commits: 6
plan_head_before: 773e832a8a9f470693622a9716ba83bb942b1449
plan_head_after: d9f46eef8a7f27e9d32270d19c041b62c2d64e5c

tech-stack:
  added: []
  patterns:
    - "Fehlerpfad eines öffentlichen Protokolls nur als Aggregat: Dokument, Kategorie, Zahl"
    - "Reihenfolgeregel über Workflow-Schritte mit Selbstprüfung als Mutation der echten Datei, gewogene Datei aus dem Schritt gelesen statt eingetragen"
    - "Schrittausgaben per tee in einen Runner-Ordner, Suche am Jobende mit if: always(), Upload des Ordners per Regel verboten"

key-files:
  created:
    - backend/tests/test_ci_canary_step_logs.py
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-30-SUMMARY.md
  modified:
    - ci/eval/run_baseline.py
    - ci/canary.sh
    - .github/workflows/sandbox.yml
    - .github/workflows/python.yml
    - backend/tests/test_eval_baseline.py
    - backend/tests/test_holdout_seal.py
    - backend/tests/test_workflows.py
    - backend/tests/test_dependencies.py

key-decisions:
  - "Owner 25.12.2026, Sammelfrage der Hauptsitzung \"Gibst du die vier Punkte frei?\", Antwort wörtlich \"Ja\": Punkt 4, ein Push am Ende (04-36), keine Zwischen-Pushes; dieser Plan pusht nicht"
  - "Kein HMAC für den Teil holdout: eine Zählung braucht keinen Schlüssel, und ein Schlüssel im Lauf wäre eine neue Stelle, an der etwas verloren gehen kann"
  - "missing_of führt eine Zeile je fehlender Spanne statt eines Satzes je (Dokument, Fingerabdruck): die Zählung je Dokument und Kategorie ist die Zahl der Spannen; im grünen Pfad (missing leer) ändert sich nichts"
---

# Phase 4 Plan 30: Drei Hinweise aus 04-SECURITY.md geschlossen Summary

**Ein gescheiterter Gate-Lauf nennt beim Teil holdout nur Dokument, Kategorie und Zahl und nie einen Fingerabdruck; ein Test hält fest, dass gate.yml das Archiv vor dem Öffnen gegen den Pin wiegt und genau diese Datei misst; und ci/canary.sh durchsucht im neuen Modus die Schrittausgaben von sandbox.yml und python.yml, in denen der Zoo gebaut und geprüft wird, mit Positivkontrolle. Die Kommentare in sandbox.yml sagen jetzt, was der Code tut.**

## Owner-Freigabe (wörtlich)

25.12.2026, Sammelfrage der Hauptsitzung "Gibst du die vier Punkte frei?", Antwort wörtlich "Ja". Punkt 4: "Ein Push am Ende (04-36), keine Zwischen-Pushes." Dieser Plan hat nicht gepusht; die Wirkung am echten Runner belegt erst der Push von 04-36.

## Performance

- **Dauer:** etwa 11:15Z bis 12:05Z
- **Tasks:** 3 von 3
- **Geänderte Dateien:** 9 (davon 1 neu, ohne dieses SUMMARY)

## Task 1: Gate-Lauf ohne Fingerabdruck eines Gold-Werts (Hinweis 2, T-04-83)

- Rot (a40dec2): vier Fälle. Ergebnis 3 failed, 1 passed, Exit 1 (0430_t1_red.txt). Grün blieb nur die Gegenkontrolle (Teil development druckt den Fingerabdruck), die das bisherige Verhalten festhält und darum schon vor der Umsetzung grün sein muss.
  - Ende zu Ende (test_holdout_seal.py): vorbereitetes Archiv mit einem Gold-Wert, der im Dokument nicht steht; `gate_run.main` endet mit Exit 2, weder der Wert noch `match.fingerprint(wert)` stehen in stdout oder stderr, die Zeile `BASELINE-CONTROL-MISSING part=holdout doc=de-hol-pdf_text-bescheid-01 category=PERSON missing=1` steht da, kein Bericht geschrieben.
  - run_over mit part holdout: Zählzeile, kein `print=`.
  - Gegenkontrolle part development: `print=<Fingerabdruck>` wie bisher.
  - Zählung: zwei Stellen desselben fehlenden Werts, ein weiterer fehlender Name, eine fehlende IBAN, ein gefundener Wert ergeben PERSON missing=3 und IBAN missing=1.
- Grün (60af2a9): `missing_of` trägt je fehlender Spanne die Kategorie (Tripel, eine Zeile je Spanne), neu `missing_counts`, `control_from` nimmt den Fingerabdruck aus dem Tripel (Form von `Control` unverändert), `run_over` zählt beim Teil `HOLDOUT`. Modulkopf ergänzt. Verify (test_eval_baseline, test_holdout_seal): 91 passed, Exit 0.
- Mutationsprobe: Sonderfall holdout abgeschaltet, 3 von 4 Fällen rot (die Gegenkontrolle bleibt grün), Rückstellung aus Sicherungskopie, sha256 gleich `e96a0b78...07ec15c`.

## Task 2: gate.yml wiegt vor dem Öffnen (Hinweis 3, T-04-84)

- Rot (71133c8): 7 failed (ein Test der echten Datei, vier Selbstprüfungen, davon eine zweifach parametrisiert, und ein Sammeltest über alle fünf Mutationen).
- Grün (9636325): `gate_order_findings(source)` mit eigenen Konstanten für die beiden Schrittnamen; die gewogene Datei wird aus dem Wiegeschritt gelesen (Pfad hinter `curl -o`, derselbe Pfad vor `| sha256sum -c -`); der Messschritt muss `working-directory: backend` tragen und genau `--archive ../<pfad>` nennen. Befunde: "never weighed", "not weighed with sha256sum against the pin", "weighed file is not the fetched one", "no measurement step", "weighed after it was opened", "opens another file than the weighed one".
- gate.yml selbst: kein Befund, `git diff --quiet -- .github/workflows/gate.yml` Exit 0.
- `grep -c "def gate_order_findings" backend/tests/test_workflows.py`: 1. test_workflows.py gesamt: 81 passed, Exit 0.

## Task 3: canary.sh --step-logs (Hinweis 5, T-04-85, T-04-86)

- Rot (966d952): 14 failed, 3 passed, Exit 1. Grün blieben die drei Upload-Selbstprüfungen (die Regelfunktion steht im Rot-Commit schon im Test) und der Fall des leeren Ordners; dieser war nur zufällig grün (Exit 1 durch das fehlende NC_URL) und wurde vor dem Commit auf die Meldung "step log folder" verschärft.
- Grün (d9f46ee):
  - ci/canary.sh: Modus `--step-logs LOGDIR CONTROL...` vor dem Sourcen von ci/lib.sh; Kanarienwert aus der Zeile `CANARY='...'` von ci/lib.sh per sed, leer oder mehrdeutig ist ein Abbruch; Positivkontrolle zuerst (Datei mit `grep -aqF`, Ordner mit `grep -raqF`); dann jede Datei unter LOGDIR (globstar, auch Unterordner und Punktdateien) auf den Wert und die Hex-Form (ohne Rücksicht auf Groß- und Kleinschreibung); leerer oder fehlender Ordner ist ein Fehler; Ausgabe nur Zahlen und Dateinamen. Eigene Variablennamen (`step_canary`), damit Regel 3 von test_ci_scripts.py (Positivkontrolle vor der ersten Suche im Hauptmodus) unberührt bleibt.
  - sandbox.yml: "Make the index fixtures", "Build the leak zoo, stage A" (Builder und check_manifest.py), "Build the leak zoo, the MRC substitute" und "Run the container tests" beginnen mit `set -euo pipefail`, legen `${RUNNER_TEMP}/step-logs` an und schreiben ihre Ausgabe mit `tee -a` hinein. Beim MRC-Ersatz bleibt die Zeile `2>&1 | tee "${log}"` unverändert und steht in einer Gruppe, deren Ausgabe zusätzlich in die Schrittausgaben geht; bei den Containertests endet die Zeile mit `docker exec` weiter auf `/app/tests` (Regeln von test_workflows.py und test_container_zoo_build.py). Letzter Schritt "Scan the step logs for the canary" mit `if: always()`, Kontrollen: `${RUNNER_TEMP}/index-fixtures` und `${RUNNER_TEMP}/leak-zoo/files`. Die Kommentare bei Index-Fixtures und Stufe A nennen jetzt diesen Schritt.
  - python.yml: "Tests" und "Baseline report of the eval harness" ebenso; Suchschritt am Ende mit `../ci/zoo/manifest.*.json` als Kontrollen.
  - Workflow-Regeln in test_workflows.py (`step_log_findings`) mit Selbstprüfung je Regel: pipefail und tee je Schritt, mkdir vor tee, Suchschritt vorhanden, mit `if: always()`, nach allen Schritten, Modus genau einmal genannt, kein Upload-Schritt nennt den Ordner.
- Abnahme-Greps: `--step-logs` in ci/canary.sh 3 (mindestens 1 verlangt), in sandbox.yml 1, in python.yml 1; `tee -a "${RUNNER_TEMP}/step-logs` in python.yml 2.
- Mutationsproben am Skript (Rückstellung aus Sicherungskopie, sha256 gleich): Positivkontrolle der Datei abgeschaltet, 1 failed ("control without the canary"); Hex-Suche entfernt, 1 failed ("hex form").
- Vorbelege für die Kontrollen: die lokal gebauten Index-Fixtures tragen den Kanarienwert roh in 29 von 79 Dateien, die eingecheckten Dateien der Stufe B in 5 von 17, die vier Manifest-Bruchstücke in 6, 3, 18 und 17 Zeilen. Lokale Nachbildung des python.yml-Suchschritts (Vollsuite-Ausgabe und Grundlauf mit tee): Positivkontrolle über 4 Kontrollen, `files=2 hits=0`, Exit 0. Die Vollsuite-Ausgaben dieser Sitzung tragen den Kanarienwert 0 Mal, auch nicht in Hex-Form.
- shellcheck 0.9.0.6 (`shellcheck -x ci/*.sh`, wie python.yml): Exit 0. actionlint 1.7.12 über sandbox.yml und python.yml: Exit 0.
- **Offen bis 04-36:** die Wirkung am echten Runner (Positivkontrolle und 0 Treffer in beiden Workflows, auf beiden Architekturen von sandbox.yml) belegt erst der Push von Plan 04-36.

## Vollsuite und Gates (auf d9f46ee)

| Prüfung | Ergebnis |
|---|---|
| Vollsuite ohne Containermarker, PII_TESTSET_DIR auf leerem Ordner | 4902 passed, 83 skipped, 296 deselected, Exit 0 (346 s) |
| ruff check . | Exit 0 |
| ruff format --check . | Exit 0 |
| ruff check ../scripts ../ci | Exit 0 |
| ruff format --check ../scripts ../ci | Exit 0 |
| pyright (PYRIGHT_PYTHON_FORCE_VERSION=latest, basic) | 0 errors, Exit 0 |
| vulture | Exit 0 |
| shellcheck -x ci/*.sh | Exit 0 |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Regel des pytest-Schritts in test_dependencies.py**
- **Found during:** Task 3
- **Issue:** `container_filter_findings` suchte genau eine Zeile `run: uv run pytest`; der Schritt "Tests" ist jetzt ein `run: |`-Block, die Regel hätte "expected one pytest step, found 0" gemeldet.
- **Fix:** Muster `^\s*(?:run: )?uv run pytest\b`, die Absicht (genau ein pytest-Schritt, mit `-m "not container"`) bleibt, die Selbstprüfung der Regel ist unverändert grün.
- **Files modified:** backend/tests/test_dependencies.py
- **Commit:** d9f46ee

**2. [Rule 1 - Bug] Zählung je Spanne statt je Wert**
- **Found during:** Task 1
- **Issue:** `missing_of` sammelte in einer Menge je (Dokument, Fingerabdruck); ein Wert, der an zwei Stellen fehlt, zählte einmal. Die verlangte Zählung je Dokument und Kategorie meint die Spannen.
- **Fix:** eine Zeile je fehlender Spanne; `found` und `missing` der Kontrolle stimmen damit auch im Fehlerpfad mit der Zahl der Spannen. Im grünen Pfad ändert sich nichts.
- **Commit:** 60af2a9

### Hinweise

- Rot-Commits: in Task 1 blieb die Gegenkontrolle schon vor der Umsetzung grün (sie hält das alte Verhalten fest); in Task 3 die drei Upload-Selbstprüfungen. Alle übrigen Fälle waren rot.
- Ein Rot-Lauf von test_ci_canary_step_logs.py hat über das Sourcen von ci/lib.sh den gitignorierten Ordner ci/out angelegt; er war leer und wurde gelöscht. Der grüne Modus legt nichts an, der Test startet den Hauptmodus bewusst nicht.

## Known Stubs

Keine.

## Threat Flags

| Flag | File | Description |
|------|------|-------------|
| threat_flag: unmasked-log | .github/workflows/sandbox.yml, .github/workflows/python.yml | Neue Dateien unter RUNNER_TEMP/step-logs mit ungefilterter Ausgabe ohne Maskierung (auch maskierte Kanarien-Geheimnisse der Läufe); im Plan als T-04-86 geführt und durch die Upload-Regel gemindert, hier nur der Vollständigkeit halber genannt |

## Self-Check: PASSED
