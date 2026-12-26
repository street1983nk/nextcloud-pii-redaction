---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 41
subsystem: testing
status: checkpoint
tags: [leck-zoo, autorfelder, namenswaechter, word-com, B1, C1, AR-04-09]
requires:
  - 04-37
  - 04-38
  - 04-39
provides:
  - zehn Word-Dateien des Zoos unter neutraler Identität, neue Pins und Herkunft
  - neutrale Identität an einer Stelle im Vaterlauf von ci/zoo/build_windows.ps1
  - backend/tests/test_zoo_person_fields.py, Positivliste der Personenfelder ohne Namen
  - ci/owner_name_guard.py mit ci/owner_name_guard.json, Namenswächter über den ganzen Baum
  - AR-04-09 und Messabschnitt autorname_0441
affects:
  - 04-41 Task 5 (secure-phase, Push-Freigabe) und Task 6 (Runner-Beleg)
  - Phase 5 (liest die Pins aus dem Manifest)
tech-stack:
  added: []
  patterns:
    - "Abgleich über gesalzene HMAC-Digests, der Klartext nur aus einer Datei außerhalb des Baums"
key-files:
  created:
    - ci/owner_name_guard.py
    - ci/owner_name_guard.json
    - backend/tests/test_owner_name_guard.py
    - backend/tests/test_zoo_person_fields.py
  modified:
    - ci/zoo/build_windows.ps1
    - ci/zoo/files (sieben DOCX, pdf_structtree.pdf, stage_b_neutral.docx und .pdf)
    - ci/zoo/manifest.stage_b.json
    - ci/zoo/recipes/stage_b.md
    - ci/zoo/recipes/acrobat.md
    - backend/tests/test_zoo_stage_b.py
    - backend/tests/test_zoo_acrobat.py
    - backend/tests/test_zoo_builder_com_paths.py
    - backend/tests/test_store_metadata.py
    - php/appinfo/info.xml
    - backend/appinfo/info.xml
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-15-SUMMARY.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-ACCEPTED-RISKS.md
    - .planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-MEASUREMENTS.json
key-decisions:
  - "Owner C1: Urheberzeilen bleiben, Prosazitate werden ersetzt, Ausnahme nur für die SPDX-Zeile von elf festen Dateien"
  - "Owner B1: Neubau, die Git-Historie wird nicht umgeschrieben"
  - "Owner 26.12.2026: Die Spendenlinks kommen aus beiden info.xml"
  - "Z12 liest den Diagramm-Cache vor dem Ende von Excel zurück und prüft den gespeicherten Teil"
actuals:
  tokens: 45460
  tasks: 5
  commits: 15
plan_head_before: 22e9fcd07e16d228cfd824d69f40c1c0e03c49c5
plan_head_after: dad37b5861e643e512d2b958dd0bcf737a164c91
metrics:
  completed: offen
  tasks: 5 von 6
---

# Phase 4 Plan 41: Autorfelder neutral, Namenswächter Summary (Zwischenstand)

Die zehn Word-Dateien mit fremdem Autorfeld sind unter neutraler Identität neu gebaut, ohne dass eine Klasse einen Fundort verloren hat, und ein Wächter hält den Klarnamen des Owners aus dem aktuellen Stand. Tasks 1 bis 5 sind fertig, der Stand ist als dad37b5 gepusht. Aus Task 6 fehlt der Beleg am Runner für amd64 und arm64.

Ausgeführt direkt auf main, ohne Worktree, wie im Auftrag vermerkt.

## Owner-Entscheide

- **C1, 25.12.2026:** Frage der Hauptsitzung "Nimmst du C1 (Urheberzeilen bleiben, Prosazitate werden ersetzt, Wächter mit Ausnahme nur für SPDX)?", Antwort wörtlich "empfehlung übernehmen" (Commit 118973a). Die Nachmessung deckt sich mit Befund C.
- **B1, 25.12.2026:** Frage "Nimmst du die Empfehlung so an: Fassung 3 freigeben, A1 und B1?", Antwort wörtlich "ja".
- **Spendenlinks, 26.12.2026:** wörtlich "Spendelink können raus da kommt nichts dabei raus".
- **Push und drei Restrisiken, 26.12.2026:** Frage der Hauptsitzung "Darf ich genau den Commit `dad37b5861e643e512d2b958dd0bcf737a164c91` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen, und nimmst du die drei Restrisiken so an?", Antwort wörtlich "Ja". Die Restrisiken in der Frage: die öffentlichen Prüfsummen des Namens, die Commit-Adresse mit Nachnamen in 58 Dateien und die zwei Word-Kennungen (rsid), an denen Dateien desselben Rechners erkennbar sein können.

## Zählungen vorher und nachher

| Messung | Vorher | Nachher |
|---------|--------|---------|
| Dateien unter `ci/zoo/files/` mit der vollen Form | 10 (21 Vorkommen) | 0 |
| Prosazitate mit der Kurzform | 2 | 0 |
| Urheberzeilen mit der Kurzform (Ausnahme C1) | 11 | 11 |
| Kontoordner des Windows-Kontos unter `ci/zoo/files/` | 0 | 0 |

Außerhalb des Zoos steht der Kontoordner 252-mal in 81 Dateien; das ist nicht Teil dieses Plans.

## Je Datei

Alle mit Word 16.0.20625.20254 am 26.12.2026 gebaut. "Klasse gleich" heißt: jeder Marker gefunden, `missing` und `refused` leer, jeder Marker in denselben Teilen und gleich oft wie vorher.

| Datei | Klasse gleich | Vorkommen vorher | Byte vorher | Byte nachher |
|-------|---------------|------------------|-------------|--------------|
| docx_chart_cache.docx | ja | 4 | 27915 | 27923 |
| docx_data_binding.docx | ja | 2 | 21804 | 21808 |
| docx_glossary.docx | ja | 2 | 20484 | 20484 |
| docx_header_variants.docx | ja | 2 | 20299 | 20296 |
| docx_properties.docx | ja | 1 | 14042 | 14046 |
| docx_smartart.docx | ja | 2 | 20580 | 20593 |
| docx_textbox_fallback.docx | ja | 2 | 16166 | 16172 |
| pdf_structtree.pdf | ja | 2 | 34058 | 34069 |
| stage_b_neutral.docx | Gegenkontrolle, gleich | 2 | 13488 | 13485 |
| stage_b_neutral.pdf | Gegenkontrolle, gleich | 2 | 27425 | 27430 |

- **Gegenkontrolle:** Die Textmarke steht in beiden neutralen Dateien, keiner von 45 Markern steht darin. Beide PDF haben wie vorher zwei Revisionen.
- **CrossFinding-Warnungen:** drei vorher, dieselben drei nachher.
- **docx_properties:** `dc:creator` ist weiter die Kanarie, `cp:lastModifiedBy` ist neutral.
- **docx_cropped_image** (04-37) ist unverändert.

## Commits

| Task | Commit | Inhalt |
|------|--------|--------|
| 1 | keiner | nur Messung, Namensdatei außerhalb des Baums angelegt |
| 2 | 7bba1b4, 4406e8d | Personenfeldtest rot, dann Erzeuger und Z12 |
| 3 | 9823af7 | übrige neun Dateien, Pins, Rezepte |
| 4 | 04c3ff5, 0ad8fa8, c9fc682 | Wächtertest rot, Wächter und Prosazitate, Buchführung |
| Nachbesserung | 4d3a34f | Spendenlinks entfernt |
| Nachbesserung | bb7e532, 4ec6490 | Wächter rot, dann Pfade, gzip, tar, ZIP-Reste, Form aus erstem und letztem Wort |
| Nachbesserung | 42d3569 | Erzeuger verweigert bei offenem Word oder Excel |
| Nachbesserung | 1c9b4fa | Positivliste über alle Acrobat-Dateien |
| Nachbesserung | 3b1c1af | AR-04-09 und Messnachtrag |

## Läufe

| Lauf | Ergebnis | Exit |
|------|----------|------|
| Personenfeldtest vor dem Bau (rot verlangt) | 11 rot, 15 grün | 1 |
| Wächtertest vor dem Modul (rot verlangt) | 69 rot | 1 |
| a: Wächter ohne Namensdatei | 69 grün, Warnung OwnerNameRefusal, scan 0 Fundstellen | 0 und 0 |
| b: mit Namensdatei und PII_OWNER_NAME_REQUIRED=1 | 69 grün, Digests passen, Klartextsuche gleich | 0 und 0 |
| c: REQUIRED=1 ohne Namensdatei (rot verlangt) | 1 rot, 68 grün | 1 und 2 |
| sieben Mutationen am Wächter | alle sieben machen Tests rot | je 1 |
| zweite Suche mit anderen Werkzeugen | 948 Dateien, 15 Pakete mit 215 Teilen, 13 PDF mit 369 Strömen: 0 Stellen | 0 |
| Positivkontrolle der zweiten Suche | 6 von 6 gepflanzten Kopien gefunden, die saubere nicht; danach gelöscht | 1 und 1 |
| ganze Suite ohne Container, zwei Teile | 5131 grün, 76 übersprungen, Summe 5207 gleich gesammelt | 0 und 0 |
| `check_manifest.py --strict` | `entries=30 findings=0 open=0 strict=ja` | 0 |
| ruff, ruff format, pyright (latest), vulture | ohne Befund | je 0 |
| Autor, Adresse und Nachricht der sechs Commits durch `scan-stdin` | 0 Fundstellen | 0 |

## Nachbesserung nach der Sicherheitsprüfung (26.12.2026)

Kein Zoo-File ist neu gebaut, kein Word, Excel oder Container gestartet. Die Tabelle oben bleibt als Stand nach Task 4 stehen.

| Lauf | Ergebnis | Exit |
|------|----------|------|
| neue Wächterfälle vor dem Code (rot verlangt) | 21 rot, 68 grün | 1 |
| Wächter ohne Namensdatei | 89 grün, Warnung OwnerNameRefusal | 0 |
| Wächter mit Namensdatei und PII_OWNER_NAME_REQUIRED=1 | 89 grün | 0 |
| acht Mutationen am erweiterten Wächter | alle acht machen Tests rot | je 1 |
| Spendenlink-Test vorher und nachher | rot, dann grün | 1 und 0 |
| beide `info.xml` gegen das gepinnte Store-Schema | vorher und nachher gültig, Gegenprobe ohne Pflichtfeld ungültig | 0 |
| Startprüfung des Erzeugers | Test rot, dann grün; mit vorgetäuschtem offenem Word Abbruch vor COM, ohne geht er weiter | 1 und 0 |
| ganze Suite ohne Container, ein Teil, auf 3b1c1af | 5184 grün, 76 übersprungen, Summe 5260 gleich gesammelt | 0 |
| `check_manifest.py --strict`, ruff, ruff format, pyright (latest), vulture | ohne Befund | je 0 |

- **Acrobat-Dateien (T-04-123):** Alle sechs Dateien tragen nur erlaubte Texte. Der Leser stand schon, deshalb gab es keinen roten Lauf vor dem Code; je Datei machen vier Lockvögel vor dem ersten `%%EOF` die Liste rot. Ein zweiter Leser (pikepdf, je Revision, nur als Messung) findet keinen Text, den der Test nicht sieht. `pdf_named_dests.pdf` hat eine eigene kurze Liste für die Texte von Web Capture.
- **Wächter:** Trägt ein Pfad eine Form, nennt die Fundstelle nur die Nummer der Datei. Die Digestdatei hat ein frisches Salz.

## Push und Runner-Beleg (Tasks 5 und 6)

Der vierte Sicherheitsdurchgang (dad37b5) lief in der Hauptsitzung. Push 2026-12-26T14:47:53Z, `a322839..dad37b5`, 16 Commits, origin/main danach gleich dem SHA. Kein Lauf wurde neu gestartet. Fünf sind im ersten Versuch grün, zwei hatten beim Schreiben noch kein Ergebnis.

| Workflow | Lauf | Ergebnis |
|----------|------|----------|
| Python gates | 51963469032 | success |
| PHP gates | 51963468982 | success |
| Multi-arch image | 51963469069 | success |
| Security scans | 51963469018 | success |
| OpenSSF Scorecard | 51963469015 | success |
| Sandbox and network proof | 51963469072 | offen |
| Deploy through HaRP | 51963469017 | offen |

- **python.yml:** 5241 passed, 19 skipped, 301 deselected, zusammen 5260 wie gesammelt. Die Warnung `OwnerNameRefusal` steht im Bericht, wie ohne Namensdatei verlangt.
- **Wächter- und Personenfeldtests am Runner:** Der Workflow läuft mit `-q` und nennt grüne Fälle nicht einzeln. Der Beleg ist indirekt: kein Fehlschlag, die Summe stimmt, und keiner der 89, 26 und 108 Fälle aus `test_owner_name_guard.py`, `test_zoo_person_fields.py` und `test_zoo_acrobat.py` steht unter den übersprungenen.
- **Protokolle:** Der Wächter mit Namensdatei findet im Protokoll von Python gates nichts.

## Zustand von Word nach den Läufen

Nach jedem Lauf und noch einmal am Ende gelesen: Benutzername und Initialen sind nicht mehr neutral, der Benutzername hat dieselbe Länge wie vorher. Der Schalter für die lokale Identität (`UseLocal`) ist vorhanden und steht auf 0. Kein Word und kein Excel offen.

**Berichtigt am 26.12.2026:** Hier stand, der Schalter sei weg. Das war falsch, die Abfrage hatte nach dem falschen Wertnamen gesucht.

## Threat Flags

| Flag | File | Description |
|------|------|-------------|
| threat_flag: information-disclosure | ci/owner_name_guard.json | Salz und Digests sind öffentlich und mit einem Wörterbuch zurückrechenbar (T-04-124, vom Owner angenommen) |
| threat_flag: information-disclosure | ci/zoo/files (alle neun DOCX der Stufe B) | zwei gemeinsame rsid-Werte machen Dateien desselben Rechners zuordenbar (vom Owner angenommen, nicht im Register des Plans) |
| threat_flag: information-disclosure | CLAUDE.md und 57 Dateien unter .planning/ | die Commit-Adresse mit dem Nachnamen (vom Owner angenommen, nicht im Register des Plans) |
| threat_flag: denial-of-service | ci/owner_name_guard.py | der Wächter entpackt jetzt auch gzip und tar; Tiefe, Mitgliedszahl und Bytes sind begrenzt |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Z12 speicherte manchmal einen veralteten Diagramm-Cache**
- **Found during:** Task 2
- **Issue:** Excel gibt die Zellwerte verzögert an Word weiter. In 2 von 6 Läufen des alten Ablaufs fehlte der Marker im Diagrammteil. `probe` blieb trotzdem grün, weil derselbe Marker auch in der Arbeitsmappe steht.
- **Fix:** Der Erzeuger liest die Werte vor dem Ende von Excel zurück und prüft den gespeicherten Teil; danach 8 von 8 Läufen richtig. Neuer Test, dass jeder Slot in dem Teil steht, um den es seiner Klasse geht.
- **Files modified:** ci/zoo/build_windows.ps1, backend/tests/test_zoo_stage_b.py
- **Commit:** 4406e8d

**2. [Rule 2 - Sicherheit] Aufräumen trifft nur noch eigene Office-Prozesse**
- **Found during:** Task 2
- **Fix:** Der Erzeuger beendet nur Prozesse, die per COM gestartet sind und nicht schon vorher liefen.
- **Files modified:** ci/zoo/build_windows.ps1
- **Commit:** 4406e8d

**3. [Rule 1 - Bug] Ein Lockvogel im Wächtertest war falsch gebaut**
- **Found during:** Task 4, nach dem roten Commit
- **Issue:** Im Fall "base64 wrapped" klebten Füllbuchstaben direkt am Namen, das ergibt ein anderes Wort. Der Wächter trennt nach Buchstabenfolgen und findet so etwas nie.
- **Fix:** Leerzeichen zwischen Füllung und Name; die Erwartung blieb. Die Grenze "ohne Trenner geschrieben" steht im Modul und in AR-04-09.
- **Files modified:** backend/tests/test_owner_name_guard.py
- **Commit:** 0ad8fa8

### Umgebung

- Docker Desktop war offen, ohne laufenden Container. Ich habe es weder gestartet noch beendet.
- Die Suite lief in zwei statt drei Teilen, weil nur 4,2 GB frei waren.
- Die Reihenfolge RED vor GREEN ist je Test eingehalten; der Lockvogel aus Punkt 3 kam mit dem grünen Commit.

## Nicht geprüft

- Containerfälle und arm64: Lauf 51963469072 hatte beim Schreiben noch kein Ergebnis.
- Die Protokolle von Security scans, Multi-arch image, PHP gates und Scorecard sind nicht mit dem Wächter durchsucht.
- 76 übersprungene Fälle: auf diesem Rechner fehlen unter anderem Linux und LibreOffice.
- Der Wächter läuft am Runner ohne Namensdatei, dort steht die Warnung statt des Klarnamen-Abgleichs.

## Fortsetzung

Angehalten am 26.12.2026 auf Wunsch der Hauptsitzung. Kein Neustart eines Laufs, kein Push. Alles in Git Bash, ein Block.

```bash
cd /c/Users/Student/nextcloud-pii-redaction
SHA=dad37b5861e643e512d2b958dd0bcf737a164c91
# 1. Ergebnis der Läufe: alle sieben müssen completed, success, 1 zeigen
gh run list --commit $SHA --json databaseId,name,status,conclusion,attempt --jq '.[]|[.databaseId,.name,.status,.conclusion,.attempt]|@tsv'
# 2. Protokoll der Sandbox in einen neuen leeren Ordner außerhalb des Baums
D=$(mktemp -d); gh run view 51963469072 --log > "$D/sandbox.txt"
# 3. Belege je Architektur (Jobs: amd64 160661797171, arm64 160661797656)
grep -nE "ZOO-MANIFEST |[0-9]+ passed|FAILED|step logs: controls=" "$D/sandbox.txt" | cut -c1-260
# 4. Wächter mit Namensdatei über das Protokoll, erwartet findings=0 und Exit 0
cd backend
PII_OWNER_NAME_FILE=C:/Users/Student/pii-holdout-key/owner-name.txt PII_OWNER_NAME_REQUIRED=1 \
  uv run python -I ../ci/owner_name_guard.py scan-stdin < "$D/sandbox.txt"; echo "rc=$?"
```

Erwartet je Architektur: eine Zeile `ZOO-MANIFEST` mit `findings=0`, die Containersumme ohne FAILED und `step logs` mit `hits=0`. Ist ein Lauf rot: Lauf, Job und Zeile melden und nichts schließen.

Tragen die Belege, dann ergänzen:

1. `04-MEASUREMENTS.json`, Abschnitt `autorname_0441_runner`: `workflows` (beide Läufe aus `noch_ohne_ergebnis` übernehmen), `sandbox` je Architektur (Job, `check_manifest`, Containersumme, Schrittausgaben), `waechter_ueber_protokolle.sandbox`.
2. `04-ACCEPTED-RISKS.md`, AR-04-09: die Zeile "Offen: Der Runner-Beleg" und das Ende der Übersichtszeile.
3. `04-SECURITY.md`: T-04-127 auf CLOSED (Tabelle und Nachtrag am Ende), `threats_closed: 129`, `pending_push_gate: [T-04-113]`, Zeile im Audit Trail.
4. Diese Datei: `status: complete`, `completed`, `tasks: 6`, Tabelle der Läufe, Einleitung, "Nicht geprüft", Self-Check; dieser Abschnitt entfällt.
5. `ROADMAP.md`: Haken bei 04-41 und "41/41 plans executed". `STATE.md`: `stopped_at` und "Stopped at".
6. Danach `test_workflows.py`, `test_zoo_manifest.py`, `test_owner_name_guard.py`, `test_public_texts.py`, `test_public_artifacts.py`, `check_manifest.py ../ci/zoo --strict` und `owner_name_guard.py scan ..` mit Namensdatei; ein Commit ohne Trailer, kein Push.

## Offen

- Die Re-Verifikation der Phase (T-04-113) kennt die neuen Pins noch nicht; das entscheidet die Hauptsitzung.
- Der Nachtrags-Commit liegt nur lokal.
- Die Namensdatei liegt unter `C:\Users\Student\pii-holdout-key\owner-name.txt` und bleibt für künftige Push-Tore dort.

## Self-Check: PASSED

Vier neue Dateien vorhanden, 15 Commits seit der Basis in HEAD, HEAD gleich origin/main. Gilt für Tasks 1 bis 5 und den gesicherten Teil von Task 6.
