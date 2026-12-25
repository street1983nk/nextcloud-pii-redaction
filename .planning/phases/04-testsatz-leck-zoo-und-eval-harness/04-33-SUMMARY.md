---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 33
subsystem: eval-holdout
status: complete
tags: [holdout, wiederherstellung, loeschung, register, T-04-14, T-04-75, T-04-94, T-04-95, T-04-96]
requires:
  - 04-32 (seal_holdout.py --restore-probe, Abbrüche ohne Klartext-Ordner)
provides:
  - Wiederherstellungsprobe beider Siegel am echten Holdout, 122 von 122 byte-gleich
  - Registerzeilen 16 (f0e9f00b) und 17 (ea207833)
  - Klartext-Ordner des Holdouts und pii-merge-lauf2 gelöscht, Fehlen belegt
  - Abschnitt holdout_klartext_geloescht in 04-MEASUREMENTS.json
affects:
  - 04-35 (Zeile zum Holdout-Klartext in STATE.md)
  - 04-36 (secure-phase: T-04-14 und T-04-75 mit Beleg, T-04-94 bis T-04-96 ins Register)
tech-stack:
  added: []
  patterns:
    - "Löschen nur, was nachweislich aus den Siegeln zurückkommt; Schlüssel und Löschbefehl bleiben beim Owner"
key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-33-SUMMARY.md
  modified:
    - .planning/holdout-openings.jsonl
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
key-decisions:
  - "pii-merge-lauf2 mitgelöscht (Owner 25.12.2026, wörtlich 'Ok'), vorher lauf2-artefakt als Siegel nach pii-holdout-key\\lauf2-artefakt gesichert"
  - "Geöffnet und gelöscht hat der Owner im eigenen Fenster; der Ausführer hat nur gehasht, gezählt und die Abbrüche gefahren"
requirements-completed: [REL-01]
metrics:
  duration: "rund 20 min (Nachprüfung und Festschreibung; Probe und Löschung beim Owner)"
  completed: 2026-12-25
actuals:
  tokens: 1938
  tasks: 3
  commits: 2
plan_head_before: f29aa66e572b5386591888bec5bbc6b4fcae2be9
plan_head_after: 6bb20c36b62511a929d6076c0f9e839c5d5f33bf
---

# Phase 4 Plan 33: Wiederherstellungsprobe und Löschung des Klartext-Ordners Summary

Der zweite, unverschlüsselte Zugang zum Holdout besteht nicht mehr: Der Owner hat beide Siegel mit seinem Schlüssel in seinem eigenen Fenster probeweise geöffnet, die Probe hat alle 122 Dateien des Klartext-Ordners byte-gleich aus f0e9f00b und ea207833 hergestellt, danach hat er den Klartext-Ordner und die Vorlagen von Lauf 2 (`pii-merge-lauf2`) ohne Papierkorb gelöscht. Das Register ist um genau zwei Zeilen auf 17 gewachsen; alle drei Werkzeuge, die den Klartext-Ordner kannten, brechen jetzt mit Exit 2, Hinweis auf das Siegel und ohne Registerzeile ab.

## Task 1: Freigaben (Owner, 25.12.2026)

| Frage | Wortlaut und Herkunft |
|-------|-----------------------|
| (1) zwei Öffnungen der Probe, Owner fährt den Befehl | erteilt durch die Anweisungen in NEXT.md vom 25.12.2026 und das Fahren der Probe durch den Owner selbst |
| (2) Löschung des Klartext-Ordners nach 122 von 122, wer löscht | ebenso; gelöscht hat der Owner im eigenen PowerShell-Fenster (Option `probe-und-owner-loescht`) |
| (3) `pii-merge-lauf2` mitlöschen | Empfehlung der Hauptsitzung: "Ja, mitlöschen, aber vorher lauf2-artefakt\ (run.sealed, run.sha256, SHA256SUMS, opening-line.jsonl) nach C:\Users\Student\pii-holdout-key\lauf2-artefakt\ verschieben"; Owner wörtlich: **"Ok"** |

Vor der Freigabe wurde nichts geöffnet und nichts gelöscht: die Registerzeilen 16 und 17 tragen 13:06:18Z, der Zustand davor (15 Zeilen, sha256 der ersten 15 Zeilen 8275877520273e11a3754147f8a626a91d21b2aaf756d6ed9efce58200d0a09f) ist unverändert erhalten.

### Nachtrag 25.12.2026: Protokoll des Owners (Hinweis 3 des Prüfberichts, Hinweis 14 in 04-SECURITY.md)

Der Owner hat sein PowerShell-Protokoll in die Hauptsitzung eingefügt; es belegt die Fragen (1) und (2)
durch sein eigenes Handeln. Ende der Probe: `$LASTEXITCODE` ergab `0`, danach
`Remove-Item Env:PII_HOLDOUT_KEY_FILE`. Löschung, wörtlich:

```
True
PS C:\Users\Student> Remove-Item -LiteralPath C:\Users\Student\pii-testset\holdout-plain -Recurse -Force
PS C:\Users\Student> Remove-Item -LiteralPath C:\Users\Student\pii-merge-lauf2 -Recurse -Force
PS C:\Users\Student> Test-Path C:\Users\Student\pii-testset\holdout-plain
False
PS C:\Users\Student> Test-Path C:\Users\Student\pii-merge-lauf2
False
```

Die erste Zeile `True` ist die Ausgabe von `Test-Path C:\Users\Student\pii-holdout-key\lauf2-artefakt\run.sealed`:
die Sicherung von Lauf 2 lag vor, bevor `pii-merge-lauf2` gelöscht wurde.

## Task 2: Probe (Owner) und Nachprüfung (730c800)

Befehl des Owners aus `backend/`: `uv run python -I ..\ci\eval\seal_holdout.py --restore-probe --commit f29aa66e572b5386591888bec5bbc6b4fcae2be9`, Ausgabe nach `C:\Users\Student\pii-restore-probe-04-33.log`, `$LASTEXITCODE` 0, Variable danach entfernt.

Protokoll (UTF-16LE mit BOM, 736 Byte, sha256 21e9fb493e3ffc48866ccc7125b044e5776e494080d8e26c2ca1bf8223a33865), vier Zeilen, keine fremde:

```
HOLDOUT-RESTORE role=today archive=f0e9f00b80f3215853c78124c88bc05402c552ac219968d83cede3a51a546ab8 plain_bytes=15308800
HOLDOUT-RESTORE role=previous archive=ea207833a430b8ddc5d7c0e79cabe0691ffbc75b4fe6b6f8fd12e688bf67eea7 plain_bytes=14745600
HOLDOUT-RESTORE-COMPARE files=122 equal=122 differs=0 missing=0 extra=0
HOLDOUT-RESTORE-TOTAL result=ok documents=120
```

Nachprüfung mit eigenem Leseskript (Exit 0):

- 64-Hex-Werte außer den beiden Pins: 0; base64-förmige Werte mit 43 oder 44 Zeichen: 0. Positivkontrolle an eigenen Probezeilen: 64 Hex 1 Treffer, base64 hinter `key=` 1 Treffer, Pin 0 Treffer.
- Register: 17 Zeilen, die ersten 15 byte-gleich mit `git show f29aa66:.planning/holdout-openings.jsonl`; Zeile 16 f0e9f00b, Zeile 17 ea207833, beide mit "Plan 04-33", Commit f29aa66 und leerem run_url.
- Siegel unverändert: `holdout.sealed` gleich `ci/eval/holdout.sha256` und Split, `holdout.ea207833a430.sealed` gleich previous_archive.
- Register- und Messdatei-Tests (`test_holdout_seal.py`, `test_public_artifacts.py` und jede Testdatei, die das Register oder 04-MEASUREMENTS.json liest) mit leerem `PII_TESTSET_DIR`: 219 passed, 13 skipped, Exit 0.

## Task 3: Löschung (Owner) und Nachprüfung (6bb20c3)

Vor der Löschung hat die Hauptsitzung `lauf2-artefakt` nach `C:\Users\Student\pii-holdout-key\lauf2-artefakt\` kopiert; an der Kopie nachgemessen: run.sealed db22d94ab3cdc783993f9adc8926ac2cd8cfcad31c76ee88eb693af62cae57d0 (gleich Inhalt von run.sha256, gleich Pin in `ci/annotate/runs.sha256` und Registerzeile 14), run.sha256 2992e1d1, opening-line.jsonl c2beb43c, SHA256SUMS 74a04031. Die Kopie ist nur Siegel und Kennungen.

Der Owner hat im eigenen Fenster `Remove-Item -LiteralPath <Ordner> -Recurse -Force` für den Klartext-Ordner und für `pii-merge-lauf2` gefahren; `Test-Path` danach für beide False.

| Nachprüfung | Ergebnis |
|-------------|----------|
| `test -e /c/Users/Student/pii-testset/holdout-plain; echo $?` | 1 |
| `test -e /c/Users/Student/pii-merge-lauf2; echo $?` | 1 |
| Inhalt von `pii-testset` (nur Namen) | documents/, gold.jsonl, gold.v1.jsonl, dazu Markerdatei `.claude-active` eines Hooks |
| Dateien in documents/ | 280 (140 pdf, 70 docx, 70 odt), dazu derselbe Marker |
| Reste nach Namen unter `C:\Users\Student`, Tiefe 4 (ohne AppData, .git, .venv, node_modules) | 0 Treffer für holdout-plain, holdout-gold*, pii-merge-lauf2; Positivkontrolle 2 von 2 |
| Schlüsselvariablen in der Umgebung des Ausführers | 0 |

Drei Abbrüche auf HEAD f29aa66, Register nach jedem gezählt:

| Befehl (aus backend/, `uv run python -I`) | Exit | Hinweis | Register |
|-------------------------------------------|------|---------|----------|
| `../ci/corpus/regold.py --part holdout --count-only --commit <HEAD> --reason "Plan 04-33: Abbruch ohne Klartext-Ordner"` | 2 | "abgewiesen (der Klartext-Ordner des Holdouts liegt in diesem Testsatz nicht vor; erst aus den Siegeln herstellen mit seal_holdout.py --restore --into DIR ...)" | 17 |
| `../ci/corpus/local_manifest.py C:/Users/Student/pii-testset` (ohne `--holdout-from`) | 2 | "abgewiesen (... erst aus den Siegeln herstellen mit seal_holdout.py --restore --into DIR ..., dann dieses Werkzeug mit --holdout-from DIR ...)"; `ci/corpus/local_manifest.json` sha256 unverändert | 17 |
| `../ci/eval/seal_holdout.py --reseal --commit <HEAD>`, ohne Schlüsselvariable | 2 | "HOLDOUT-REFUSED reason=Refused" und "... erst aus den Siegeln herstellen mit seal_holdout.py --restore --into DIR ..., dann seal_holdout.py --reseal --testset DIR ..." | 17 |

sha256 des Registers vor und nach allen Abbrüchen gleich.

## Gates (Datei mit echtem Exit-Code)

| Gate | Ergebnis |
|------|----------|
| Vollsuite `pytest -q -rs -m "not container" -x`, `PII_TESTSET_DIR` auf leerem Ordner | 4948 passed, 78 skipped, 296 deselected, Exit 0 |
| `ruff check . ../ci ../scripts` | Exit 0 |
| `ruff format --check . ../ci ../scripts` | Exit 0 (278 Dateien) |
| pyright basic (`PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, Exit 0 |
| vulture | Exit 0 |

Gegenüber 04-34 (4943 passed, 83 skipped) liefen fünf Fälle mehr statt übersprungen, Gesamtzahl gleich (5026). Kein Überspringen im Testcode hängt am Klartext-Ordner (gesucht nach jeder `pytest.skip` mit Ordnerprüfung); die fünf sind deshalb nicht der Löschung zuzuschreiben, die genaue Ursache ist ohne Vergleichsprotokoll von 04-34 nicht eingegrenzt.

## Stand der Bedrohungen

| Threat | Stand nach diesem Plan | Beleg |
|--------|------------------------|-------|
| T-04-14 | Abhilfe (3) umgesetzt: der unverschlüsselte zweite Zugang ist gelöscht, nachdem jede der 122 Dateien nachweislich aus den Siegeln zurückkam. Mit 04-29 (Abhilfe 1) und 04-31 (Abhilfe 2) sind alle drei Abhilfen aus 04-SECURITY.md geliefert; schließen muss der Durchgang in 04-36 | M: holdout_klartext_geloescht; Registerzeilen 16 und 17; `test -e` 1 |
| T-04-75 | Die Restwirkung aus 04-SECURITY.md (Owner-Vorlagen mit Wortlaut außerhalb des Baums ohne technischen Schutz) entfällt: `pii-merge-lauf2` ist gelöscht, vom Lauf 2 bleibt beim Owner nur das Siegel mit Pin | M: lauf2_artefakt_gesichert, geloescht.test_e_ausfuehrer |
| T-04-94 | gemindert: Löschung erst nach COMPARE 122 von 122 und Freigabe | Task 1, Task 2 |
| T-04-95 | gemindert: Remove-Item ohne Papierkorb, Fehlen beider Ordner mit `test -e` belegt, pii-merge-lauf2 als eigene Owner-Frage, Sicherung beim Owner nur Siegel, Namenssuche nach Resten 0 mit Positivkontrolle | Task 3 |
| T-04-96 | gemindert: Register 15 auf 17, nur gewachsen, committet (730c800); die drei Abbrüche schreiben keine Zeile | Task 2, Task 3 |
| T-04-SC | kein Paket | |

04-SECURITY.md ist nicht angefasst; es ist die Datei des secure-phase-Durchgangs in 04-36, der diese Belege übernimmt.

## Deviations from Plan

**1. [Rule 3] local_manifest.py braucht das Testsatzargument**
- Der Planbefehl "`local_manifest.py` ohne `--holdout-from`" bricht ohne Testsatzargument mit Exit 2 aus dem falschen Grund ab ("weder ein Argument noch PII_TESTSET_DIR"). Wiederholt mit `C:/Users/Student/pii-testset`; erst dieser Lauf belegt den Abbruch am fehlenden Klartext-Ordner. Beide Läufe ohne Registerzeile, local_manifest.json unverändert. Dieselbe Falle wie bei `regold.py` ohne `--commit` (04-32, Offene Punkte), dort im Befehl schon berücksichtigt.

**2. [Rule 1] Suche nach base64-Werten im eigenen Prüfskript**
- Die erste Fassung schloss `=` vor dem Wert aus und sah deshalb einen Wert hinter `key=` nicht; die Positivkontrolle meldete 0 statt 1, das Skript endete mit FAIL. Nach der Korrektur 1 Treffer an der Probezeile, 0 im Protokoll. Betrifft nur das Skript im Scratchpad, nicht den Baum.

**3. Probe und Löschung vom Owner vor diesem Ausführer**
- Task 1, Task 2 (Befehl) und der Löschschritt von Task 3 lagen schon vor; die Vorprüfung von Task 1 (Register 15, Siegel gleich Pin, 122 Dateien gezählt) ist durch den unveränderten Anfang des Registers, die unveränderten Siegel und COMPARE files=122 nachträglich belegt, aber nicht als eigene Datei vor der Freigabe festgehalten.

**Total deviations:** 3 (eine Rule 3, eine Rule 1 am Prüfskript, eine Reihenfolge). **Impact:** keiner auf das Ergebnis; jede Nachprüfung ist an der Sache gemessen.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche: es wurde nur gelöscht, gehasht und gezählt.

## Self-Check: PASSED

- 04-33-SUMMARY.md, 04-MEASUREMENTS.json mit `"holdout_klartext_geloescht"` (1 Treffer), Register 17 Zeilen mit 2 Treffern "Plan 04-33"
- Commits 730c800 und 6bb20c3: Vorfahren von HEAD
- `test -e` beider gelöschten Ordner: 1
