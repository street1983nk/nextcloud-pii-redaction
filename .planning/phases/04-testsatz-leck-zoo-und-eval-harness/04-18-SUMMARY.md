---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 18
subsystem: testing
tags: [leck-zoo, ci, containerbeleg, messdatei, amd64, arm64, mrc, revisionen, signatur, fingerprint]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "Stufe A des Zoos mit Klassennachweis hinter dem Build (04-10), eingefrorene Word- und Acrobat-Klassen mit sha256 (04-11, 04-13, 04-15), MRC-Ersatzpruefung (04-14); Form der Messdatei aus 03-MEASUREMENTS.json (03-17)"
provides:
  - ".planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json: Messzeilen des Zoo-Laufs je Architektur mit Lauf, Job, Zeile und SHA; alle 55 l_04-Schluessel je Architektur unveraendert aus den CI-Artefakten"
affects: [04-21, 04-23]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Jede Zahl in der Messdatei traegt Lauf, Job und Zeilennummer des Protokolls; ein Wert ohne Quelle kommt nicht in die Datei"
    - "Abweichungen zwischen amd64 und arm64 stehen nebeneinander (etwa MRC ms=7244 gegen ms=9728), nichts wird gemittelt"
    - "Ein Wert aus der Uebergabe wird nachgemessen statt abgeschrieben: alle Uebergabewerte wurden gegen die Job-Logs der Laeufe 51358712064, 51265456402 und 51309656625 geprueft, bevor sie in die Datei kamen"

key-files:
  created:
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
  modified: []

key-decisions:
  - "Die marker-Felder der Artefakte sind sha256-Fingerabdruecke (tests/index_markers.py fingerprint, erste 16 Hexzeichen) und keine Markerwerte; sie durften deshalb unveraendert uebernommen werden (T-04-49 gewahrt)"
  - "Die Revisionszahlen der Signaturklassen stehen mit Quelle ci/zoo/recipes/acrobat.md in der Messdatei, nicht als CI-Logzeile: nach D-04-02 sind diese Klassen eingefrorene Acrobat-Handarbeit, CI prueft je Lauf sha256 und Klassennachweis der eingefrorenen Dateien auf beiden Architekturen"
  - "Der rote Zwischenstand 9f48d4d (arm64, l_02_01_exit_race, 'no count saw a living leader') steht samt Fix f291405 im Abschnitt vorlauf der Messdatei, statt geglaettet zu werden"
  - "Die Zahl der Zoo-Containertests (140) ist per pytest --collect-only auf demselben Baum gezaehlt und so gekennzeichnet; das CI-Protokoll schreibt nur die Gesamtsummen der Containersuite"

# LEAK-04 tragen auch die offenen Geschwisterplaene 04-21 und 04-23 derselben
# Phase; abgehakt wird es erst mit ihnen.
requirements-carried: [LEAK-04]
requirements-completed: []

coverage:
  - id: D1
    description: "Der Zoo ist auf amd64 und arm64 in CI gebaut und nachgewiesen, nicht nur auf dem Entwicklungsrechner"
    requirement: "LEAK-04"
    verification:
      - kind: ci
        ref: "Lauf 51358712064 auf 4ed74c4, Jobs 158673193497 (amd64) und 158673193082 (arm64): ZOO-BUILD-TOTAL entries=15 ok=15 je Architektur, Containersuite 293 bzw. 292 passed"
        status: pass
    human_judgment: false
  - id: D2
    description: "Jede Zahl der Phase steht mit Lauf-Nummer, SHA und Architektur in der Messdatei"
    requirement: "LEAK-04"
    verification:
      - kind: automated
        ref: "Plan-Verify (architectures amd64+arm64, run_url, sha) gruen; Stichproben gegen die Logs (bytes 15884/15893 der Z21, MRC chars=57/61) stimmen"
        status: pass
    human_judgment: false
  - id: D3
    description: "Kein Push ohne ausdrueckliche Freigabe des Owners fuer genau einen SHA"
    requirement: "LEAK-04"
    verification: []
    human_judgment: true
    rationale: "Die Pushes bis 4ed74c4 liefen vor diesem Ausfuehrer in der Hauptsitzung unter der stehenden Owner-Praxis; dieser Ausfuehrer hat nicht gepusht (Auftrag: kein Push) und nur gelesen."

# Metrics
duration: ~1h
completed: 2026-12-23
status: complete
actuals:
  tokens: 11000
  tasks: 2
  commits: 1
  plan_head_before: 4ed74c4212bda2c08e9393cb7587631139afeaab
  plan_head_after: b5a2394a30aa6708fbf4c18813563868dd17ebd0
---

# Phase 04 Plan 18: Containerbelege des Leck-Zoos eingesammelt Summary

**Die Messdatei der Phase steht: alle 55 l_04-Schlüssel je Architektur unverändert aus den CI-Artefakten des grünen Laufs 51358712064 auf 4ed74c4, dazu je Architektur ZOO-BUILD (15/15), Manifest 29/0/1, MRC readings=8, Suitensummen, Korpus-Jail 47/47 wrong=0 und die gehärtete exit-race-Messung, jede Zahl mit Job und Zeilennummer, die Revisionszählung der Signaturklassen mit Quelle im eingefrorenen Acrobat-Protokoll.**

## Performance

- **Duration:** rund 1 Stunde
- **Tasks:** 2 von 2 (Task 1 als außerhalb entschiedener Checkpoint, siehe Abweichungen)
- **Commits:** 1 (b5a2394); der Dokumentations-Commit dieser Datei kommt danach
- **Dateien:** 1 neu (04-MEASUREMENTS.json, 1305 Zeilen)

## Accomplishments

### Aufgabe 1: Push-Freigabe und Läufe (Checkpoint, außerhalb vollzogen)

Der Entscheid "push" fiel vor diesem Ausführer: die Pushes bis zum Endstand 4ed74c4 liefen am 23.12.2026 in der Hauptsitzung, dieser Ausführer hat mit ausdrücklichem Auftrag **nicht** gepusht und nur lesend geprüft. Abnahme belegt:

- `gh run list --branch main --limit 8 --json workflowName,conclusion,headSha`: **alle 7 Workflows success auf 4ed74c4** (Sandbox and network proof 51358712064, Python gates 51358711842, Deploy through HaRP 51358712118, Multi-arch image 51358712077, Security scans 51358711931, OpenSSF Scorecard 51358711843, Dependabot Updates 51358821645).
- ZOO-BUILD: je 15 Zeilen beider Architekturen (amd64 Job 158673193497 Zeilen 3389 bis 3403; arm64 Job 158673193082 Zeilen 3401 bis 3415), ZOO-BUILD-TOTAL entries=15 ok=15 beidseitig.
- ZOO-MRC: amd64 `readings=8 files=2 ok=2 ms=7244` (Zeile 3477), arm64 `readings=8 files=2 ok=2 ms=9728` (Zeile 3489).
- ZOO-REVISIONS: **nicht** im CI-Protokoll, siehe Abweichungen.

### Aufgabe 2: Messdatei der Phase (`b5a2394`)

04-MEASUREMENTS.json nach dem Muster von 03-MEASUREMENTS.json, aber mit der von der Plan-Verify verlangten Form (top-level `architectures`, `run_url`, `sha`):

- **Je Architektur** die 55 `l_04_*`-Schlüssel unverändert aus den Artefakten `sandbox-measurements-amd64/-arm64` (je Klasse der Stufe A: gefundene Kanäle, flags, counter; MRC-Lesungen mit chars, dpi, edits; Werkzeuge), dazu kuratiert mit Quellenzeile: ZOO-BUILD-TOTAL, ZOO-MANIFEST (29/0/1, offen Z07 docx_cropped_image), ZOO-MRC-Summenzeile, Containersuite (amd64 293 passed; arm64 292 passed, 1 skipped: test_container_soffice_risk, amd64-only, kein Zoo-Test), CORPUS-JAIL-SUM (beidseitig 47/47 refused=34 wrong=0), exit-race und exit-product.
- **Werkzeuge je Architektur identisch, einzeln gemessen:** LibreOffice 26.8.3.1, qpdf 12.2.0, tesseract 5.5.0, openjdk 21.0.13.1.
- **Revisionszählung der Signaturklassen:** die fünf ZOO-REVISIONS-Zeilen aus ci/zoo/recipes/acrobat.md (before/after je Schritt, pdf_signature 1 auf 2 mit 10835 angehängten Byte, pdf_incremental 1 auf 2 mit 4317 Byte), sha256-Anker in manifest.acrobat.json, CI-Prüfung je Lauf über check_manifest --files und den Klassennachweis mit Revisionskanal.
- **Vorlauf ehrlich dokumentiert:** erster grüner Zoolauf 51265456402 auf e712b49 (entries=14, Manifest 28/0/1, esrch beidseitig belegt: exit_race amd64 0 / arm64 2, exit_product amd64 1 / arm64 0, lost=- überall); roter Zwischenstand 9f48d4d (Lauf 51309656625, arm64, tests/test_container_groupwatch.py:1256, l_02_01_exit_race live=0, "no count saw a living leader") samt Fix f291405 (Barriere am gehaltenen Leader, Quick 261223-erx).

## Task Commits

| Aufgabe | Commit | Inhalt |
| --- | --- | --- |
| 2 | b5a2394 | 04-MEASUREMENTS.json (1305 Zeilen) |

## Was gemessen wurde

- Plan-Verify (Form der Messdatei): grün, als Skriptdatei statt `python -c` ausgeführt (Hausregel der Agenten), gleiche Zusicherungen.
- Stichproben Artefakt gegen Log: Z21 pdf_catalog_dests bytes=15884 (amd64, Zeile 3395) und 15893 (arm64, Zeile 3407), MRC-Lesung detail@300 chars=57 (Zeile 3465): stimmen überein.
- `python ci/zoo/check_manifest.py ci/zoo --strict` vor und nach der Änderung: unverändert `entries=29 findings=0 open=1`, Exit 1, offen allein Z07 docx_cropped_image (bekannt, Plan 04-11); ci/zoo/open_findings.json ist seit 23.12.2026 leer.
- Volle lokale Suite ohne Containerumgebung, Ausgabe in Datei mit echtem Exit-Code (pytest_full_04-18.log): **4551 passed, 378 skipped, exit 0** in 355,43 s auf 4929 Fällen, exakt die Übergabe-Erwartung, nichts verschwunden (dieser Plan ändert keinen Code).
- Gates auf dem Baum: ruff Vollsatz grün, ruff format 230 Dateien unverändert, pyright (latest, basic) 0/0/0, vulture Exit 0.
- Zahl der Zoo-Containertests: 140 (pytest --collect-only -m container -k zoo auf 4ed74c4; die CI-Auswahl -k "not memflood" wählt keinen davon ab).

## Deviations from Plan

### Checkpoint Task 1 außerhalb dieser Session vollzogen

Der Plan sah die Push-Freigabe als blockierenden Entscheid dieses Ausführers vor. Tatsächlich waren die Pushes bis 4ed74c4 beim Start bereits gelaufen (Hauptsitzung, 23.12.2026), der Auftrag an diesen Ausführer lautete ausdrücklich "kein Push". Der Ausführer hat deshalb nur die Abnahmekriterien lesend belegt. Der Zweig ist `main`, nicht ein eigener Phasenzweig wie im Planwortlaut; das entspricht der seit den Quick-Tasks dieser Woche gefahrenen Praxis der Hauptsitzung.

### ZOO-REVISIONS steht nicht im CI-Protokoll

Das Abnahmekriterium verlangte je Architektur eine Zeile ZOO-REVISIONS im Lauf-Log. Diese Zeilen existieren nirgends im CI: der Plan wurde vor den Bauplänen 04-13/04-15 geschrieben, und D-04-02 (Owner 17.12.2026) hat die Signaturklassen zu eingefrorener Acrobat-Handarbeit gemacht. Die Revisionszählung steht im Herstellungsprotokoll ci/zoo/recipes/acrobat.md (22.12.2026); CI prüft die eingefrorenen Dateien je Lauf auf beiden Architekturen über sha256 und den Klassennachweis einschließlich des Revisionskanals. Die Messdatei nennt beides mit Quelle, nichts wurde als CI-Logzeile ausgegeben.

**Total deviations:** 2 dokumentierte Abweichungen, 0 Auto-Fixes (kein Code berührt).

## Was NICHT belegt ist (ausdrücklich, nicht versteckt)

- Z07 docx_cropped_image bleibt ohne Manifest-Eintrag (check_manifest --strict Exit 1); bekannter offener Punkt aus Plan 04-11, kein Teil dieses Plans.
- Die Zahl 140 Zoo-Containertests ist lokal auf demselben Baum gezählt, nicht aus dem CI-Protokoll: dort stehen nur die Gesamtsummen der Containersuite. In der Messdatei ist die Methode genau so gekennzeichnet.
- D3 (kein Push ohne Freigabe) ist für die Pushes vor dieser Session eine Aussage der Hauptsitzung, kein eigener Messwert dieses Ausführers.

## Known Stubs

Keine: dieser Plan erzeugt nur die Messdatei, keinen Code.

## Issues Encountered

Keine Blocker. Der einzige rote Lauf des Tages (9f48d4d) lag vor dieser Session und ist mit Ursache und Fix im Abschnitt `vorlauf` der Messdatei dokumentiert.

## Next Phase Readiness

- 04-21 und 04-23 können die Messdatei als Quelle der Phase-Zahlen verwenden (LEAK-04 bleibt bis dahin offen).
- Der offene Z07-Eintrag und die drei Fremdmodell-Läufe (O-04-01-Nachtrag, Plan 04-19/04-20) sind die verbleibenden Enden der Phase.

## Self-Check: PASSED

- 04-MEASUREMENTS.json vorhanden (40420 Byte, 1305 Zeilen), Plan-Verify grün.
- Commit b5a2394 ist Vorfahr von HEAD.
- commits=1 gemessen über `git rev-list --count 4ed74c4..HEAD` vor diesem Dokumentations-Commit.
