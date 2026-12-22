---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 13
subsystem: testing
tags: [eval-harness, positivkontrolle, leckmessung, e2, unabhaengigkeitstor, owner-tor, signatur]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-07: ci/zoo/proof.py mit CHANNELS, probe(), revisions(), first_revision(), images() und ocr(); 04-03: ci/eval/match.py mit fingerprint(), Control und dem unscharfen Abgleich; 04-02: ci/zoo/classes.json als geschlossene Klassentabelle mit den Einträgen pdf_overlay, pdf_incremental, pdf_signature"
  - phase: 03-position-und-fundstellen
    provides: "ci/make_index_fixtures.py mit den rohen PDF- und ZIP-Grundbausteinen (_page_pdf, _text, _ansi, _stream, _image_object, _image_page, block_pixels, _zip)"
provides:
  - "ci/eval/e2_scan.py: Messseite der Ebene E2; scan() urteilt je Datei leckt, sauber oder ungültig, Verdict und Finding nennen Kanal, Fundort und Fingerabdruck und nie einen Wert"
  - "backend/tests/test_zoo_positive_controls.py: 19 Fälle, darunter die beiden Pflicht-Positivkontrollen P1 (Overlay) und P2 (inkrementelles Speichern), die Gegenkontrolle mit exaktem Vergleich und die Regel ungültig statt sauber"
  - "backend/tests/test_zoo_independence.py: die Importsperre läuft jetzt in beide Richtungen, mit dem Vermerk der Pflicht von LEAK-01 am Ort der Sperre"
  - "Nachtrag 22.12.2026: ci/zoo/files/pdf_signature.pdf (Z05) eingefroren, Eintrag in ci/zoo/manifest.acrobat.json; ci/zoo/build_acrobat_base.py schreibt die drei Ausgangsdateien der Signaturrunde byteweise nach; pdf_incremental (P2) bleibt offen"
  - "Zweiter Nachtrag 22.12.2026: ci/zoo/files/pdf_incremental.pdf (P2) eingefroren; pdf_revisions liest gepackte Stroeme; probe() fragt jeden Kanal nach allen seinen Slots und traegt ProbeResult.channels; ci/zoo/open_findings.json fuehrt fuenf Klassen als benannte offene Befunde"
affects: [04-15, 04-16, 04-17, 04-18, 05]

# Actuals
actuals:
  tokens: 8130
  tasks: 1
  commits: 3
plan_head_before: ddebfc40e701ce52c9e7b2f5eaa66bacf28a6f23
plan_head_after: 0f26d6f41585b5f5bb682e8f53cf419b0c6fa039

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Die Messseite nennt nie einen Wert: die Kanäle von proof.py bekommen den Fingerabdruck als Slotnamen und den Wert als Suchwert, damit jeder Fundort schon in der Antwort des Kanals einen Fingerabdruck trägt statt eines Wertes"
    - "Ein Kanal, der auf eine Datei nicht anwendbar ist, wird gar nicht erst gefragt (eine einzige Revision ist kein Fehler der Datei); was im Plan steht, muss laufen, und darum macht jede Verweigerung, die dann noch kommt, das Urteil ungültig"
    - "Die Positivkontrolle läuft mit demselben Kanalsatz über die ungeschwärzte Vorlage: fällt sie aus, ist nicht die Datei sauber, sondern das Messgerät blind"
    - "Die Pflichtangabe als Sprachmittel: original ist ein Schlüsselwortargument ohne Vorgabewert, also kann keine Aufrufstelle die Positivkontrolle vergessen"
    - "Die Importsperre als Tor in beide Richtungen, inklusive Laden über einen Pfad: der AST-Lauf prüft nicht nur Importanweisungen, sondern auch Zeichenketten, die auf eine Datei der Messseite zeigen"

key-files:
  created:
    - ci/eval/e2_scan.py
    - backend/tests/test_zoo_positive_controls.py
  modified:
    - backend/tests/test_zoo_independence.py

key-decisions:
  - "Task 1 wurde NICHT ausgeführt: das Tor ist blocking-human, und der Entscheid D-04-02 vom 17.12.2026 hat JSignPdf bereits durch Acrobat ersetzt. Kein Download, kein sha256, keine ci/zoo/jsignpdf.json mit einem Wert, den niemand gemessen hat; stattdessen steht die Entscheidungsvorlage unten"
  - "Task 2 (Signaturklasse Z05 und inkrementelle Datei P2) ist damit blockiert und bleibt es: ohne freigegebenes Signierwerkzeug entsteht keine zweite Revision aus fremder Hand, und ein Rezept, das nicht laufen kann, wäre toter Code"
  - "Die Messseite nutzt die Kanäle von proof.py und keinen eigenen Textausleser; match.py liefert den Fingerabdruck und die Form der Positivkontrolle, damit beide Hälften des Repos ein Leck gleich benennen"
  - "odf_content_raw wird nicht aufgerufen: die Rohsuche über ALLE ZIP-Teile deckt content.xml, styles.xml und meta.xml mit ab, ein zweiter Kanal auf dieselben Teile wäre nur Rauschen im Urteil"
  - "Der Pixelfall steht lokal als Verweigerungsfall (fehlendes tesseract ist ungültig, nie sauber) und zusätzlich als Containerfall; der Containerfall ist hier NICHT gemessen worden"

patterns-established:
  - "Gegenprobe mit einem anderen Muster als die Umsetzung: die Wirksamkeit der Kanäle und der Positivkontrolle wurde mit einer Laufzeit-Mutation gemessen (Kanal aus dem Plan genommen, Kontrolle auf immer-grün gesetzt), nicht mit einer zweiten Behauptung im Testmodul"
  - "Messzeile fehlt hier bewusst: ZOO-REVISIONS gehört zu Task 2 und wird erst geschrieben, wenn wirklich signiert wird"

requirements-carried: [LEAK-04, REL-01]
requirements-completed: []

# Metrics
duration: ~1h15m
completed: 2026-12-22
# NICHT complete: Task 1 ist ein offenes blocking-human-Tor und Task 2 haengt daran.
# Dieser Plan bleibt damit fuer den Pruefer offen, und das ist die richtige Lage,
# nicht ein Haken, den niemand belegt hat (Lage wie 04-11 mit dem Word-Blocker).
# Nachtrag 22.12.2026: Task 1 ist erledigt, Task 2 ist fuer Z05 geliefert und fuer P2
# offen (Owner-Frage zum Kanal pdf_revisions, siehe Nachtrag am Ende). Der Plan bleibt
# partial, jetzt aus diesem Grund und nicht mehr wegen des Tors.
# Zweiter Nachtrag 22.12.2026: P2 ist geliefert, Task 2 damit fuer beide Klassen erledigt.
# Der Plan bleibt partial, weil die geaenderte Regel (jeder Kanal findet jeden Slot) fuenf
# andere Klassen als benannte offene Befunde ausweist und der Containerlauf aussteht.
status: partial
---

# Phase 4 Plan 13: Positivkontrollen und Messseite E2 Summary

**Die Messseite E2 steht und erkennt beide Positivkontrollen des Spikes als Leck, eine saubere Datei als sauber und ein blindes Messgerät als ungültig; die Signaturklasse und die inkrementelle Zoo-Datei fehlen weiterhin, weil das blockierende Owner-Tor zum Signierwerkzeug offen ist und der Entscheid D-04-02 inzwischen auf Acrobat zeigt.**

## Stand der drei Aufgaben

| Aufgabe | Stand | Grund |
|---|---|---|
| Task 1: Herkunft des Signierwerkzeugs | **angehalten** (blocking-human) | Ein Tor mit `gate="blocking-human"` über ein fremdes Signierwerkzeug wird in keinem Modus selbst freigegeben. Kein Download, kein gerechneter Hash. Entscheidungsvorlage unten |
| Task 2: Signaturklasse und inkrementelle Revision | **blockiert** | Hängt an Task 1. Zusätzlich gemessen: auf dieser Maschine gibt es keine Java-Laufzeit, und `ci/zoo/build_ci.py` ruft `soffice` fest unter `/usr/bin/soffice` auf, Stufe A entsteht also ohnehin nur im Abbild |
| Task 3: Messseite E2 und die beiden Positivkontrollen | **fertig**, TDD-Zyklus vollständig | RED, GREEN und das erweiterte Unabhängigkeitstor, alle Tore lokal grün |

## Performance

- **Duration:** rund 1 Stunde 15 Minuten
- **Tasks:** 1 von 3 ausgeführt, 3 Commits
- **Files created:** 2 (`ci/eval/e2_scan.py` 266 Zeilen, `backend/tests/test_zoo_positive_controls.py` 371 Zeilen)
- **Files modified:** 1 (`backend/tests/test_zoo_independence.py`, +141 Zeilen)
- **Neue Tests:** 19 gesammelte Fälle in `test_zoo_positive_controls.py` (18 lokal, 1 Containerfall) plus 8 gesammelte Fälle aus 4 Prüfungen im Unabhängigkeitstor (vorher 7, nachher 15)
- **`actuals.tokens`:** 8130, gerechnet als Zeichen durch vier über die beiden neuen Dateien und die eingefügten Zeilen des Tors (32522 Zeichen)

## Task Commits

1. **RED: die roten Positivkontrollen** - `c523c91` (`test(04-13)`: `backend/tests/test_zoo_positive_controls.py`)
2. **GREEN: die Messseite** - `c4e6063` (`feat(04-13)`: `ci/eval/e2_scan.py`)
3. **Das Tor in beide Richtungen** - `0f26d6f` (`test(04-13)`: `backend/tests/test_zoo_independence.py`)

**Plan metadata:** diese SUMMARY plus `STATE.md` und `ROADMAP.md` als eigener docs-Commit. **Nichts ist gepusht.**

## TDD: RED, GREEN, Gegenprobe

**RED (gemessen, nicht behauptet).** Lauf:
`cd backend && uv run pytest -q -m "not container" tests/test_zoo_positive_controls.py --junitxml=...`
Ergebnis: **17 von 18 Fällen rot, 1 grün, Exit 1.** Jeder rote Fall scheitert im Testkörper beim ersten Aufruf der Messseite (`FileNotFoundError` auf `ci/eval/e2_scan.py`), nicht an einem Import am Modulkopf: das Testmodul lädt sauber, und der eine grüne Fall ist das AST-Tor über das Modul selbst, das keine Messseite braucht. `gsd-tools check tdd-red-evidence` hat den Nachweis geprüft: **`RED_EVIDENCE_OK`, Grund `target_test_failed`**, Zielfall `test_the_overlay_file_is_judged_a_leak_and_names_the_text_channel`.

**GREEN.** 18 von 18 lokalen Fällen grün. Zwei Annahmen des Plans fielen dabei und wurden korrigiert statt geglättet: die Slotnamen der Klassen heißen `image_only` und `core_creator`, nicht wie geraten; sie stehen jetzt aus `classes.json` gelesen im Test.

**Gegenprobe mit einem anderen Muster als die Umsetzung** (Laufzeit-Mutation, nicht committet, Messung vom 22.12.2026):

| Mutation | P1 Overlay | Glyphenfall | ausgefallene Kontrolle |
|---|---|---|---|
| keine (wie gebaut) | `leaks`, Kanal `pdf_text_two` | `leaks`, Kanal `pdf_text_two` | `void` |
| die zwei Textausleser aus dem Kanalsatz genommen | **`clean`** (falsch) | **`clean`** (falsch) | - |
| Positivkontrolle auf immer-grün gesetzt | - | - | **`clean`** (falsch) |

Beide Mutationen machen aus einem Leck ein falsches "sauber". Damit ist belegt, dass die Urteile wirklich an diesen beiden Stellen hängen und die Tests nicht an etwas anderem vorbeigrünen.

## Was gemessen wurde

**Befund, der die Annahme des Plans schärft:** die Overlay-Datei (P1) wird **nur** von den zwei Textauslesern gefunden. Die Rohbytesuche findet in ihr **nichts**, weil der Wert im Inhaltsstrom als zwei getrennte Zeichenketten mit einem Positionssprung dazwischen steht. Eine Messseite ohne die zwei Ausleser würde P1 also nicht etwa ungenauer, sondern **sauber** nennen, und genau das zeigt Mutation A oben. Der Plan nannte `pdf_text_two` als Fundort; gemessen ist er der einzige.

**Die fünf Urteile:**

| Fall | Datei | Urteil | Kanal, Fundort |
|---|---|---|---|
| P1 Overlay | schwarzer Balken über kopierbarem Text | `leaks` | `pdf_text_two` (`pypdf+pdfminer`) |
| P2 inkrementelles Speichern | Wert nur in der ersten Revision | `leaks` | `pdf_revisions` Revision `first`, zusätzlich `pdf_raw_stream` |
| Dokumenteigenschaften | Seitentext sauber, Wert im `/Info` | `leaks` | nur `pdf_raw_stream`, Fundort `raw` |
| ZIP-Teil | `word/document.xml` sauber, Wert in `docProps/core.xml` | `leaks` | `zip_member_raw`, Fundort `docProps/core.xml` |
| Pixel ohne tesseract | Wert nur als Bildpunkte | **`void`** | Verweigerung des Kanals `embedded_image_ocr` |
| neutrale Datei | kein Wert | `clean` | - |

**Die Gegenkontrolle des unscharfen Abgleichs** (Erfolgskriterium des Plans): derselbe Glyphenfall des Spikes (Kerning-Sprung im Wert, beide Ausleser setzen ein Leerzeichen hinein) wird mit unscharfem Abgleich als `leaks` erkannt und mit exaktem Vergleich als **`clean`**. Der unscharfe Abgleich ist damit als gemessener Bedarf belegt, nicht als Vorliebe.

**Die Pflicht vor jeder Messreihe:** eine Vorlage, in der ein Wert nicht gefunden wird, führt zu `void` mit `control.ok == False`, `wanted == 1`, `found == 0` und dem Fingerabdruck des fehlenden Wertes. Eine Vorlage, die alle Werte trägt, führt zu `found == wanted == 2`.

**Das Unabhängigkeitstor in beide Richtungen:**

- Richtung 1 (bestand schon): kein Modul unter `ci/zoo`, `ci/eval`, `ci/corpus`, `ci/annotate` und kein Zoo-Testmodul importiert `pymupdf`, `fitz`, `pikepdf` oder das Produkt. `ci/eval/e2_scan.py` steht jetzt mit im Satz der bewachten Dateien.
- Richtung 2 (neu): **57 Produktmodule** unter `backend/src/pii_redaction_backend` werden geprüft, gegen die aus den Ordnern **gelesenen** Modulnamen der Messseite (`e2_scan`, `proof`, `match`, `metrics`, `report`, `holdout`, `build_ci`, ...). Geprüft werden Importanweisungen in allen fünf Formen **und** Zeichenketten, die auf eine Datei der Messseite zeigen, denn `ci/eval/report.py` und `ci/zoo/build_ci.py` laden ihre Nachbarn über einen Pfad, und ein Produktmodul könnte dasselbe tun. Befund: **keine Verletzung**. Selbsttests: fünf eingefügte Importformen und eine eingefügte Pfadzeichenkette werden im Text eines echten Produktmoduls erkannt, eine bloße Erwähnung ohne Pfad nicht.
- Der Vermerk steht am Ort der Sperre, nicht nur im Plan: der Kopf des Tors und der Kopf von `e2_scan.py` nennen beide **LEAK-01** und die Pflicht der Phase 5, denselben AST-Lauf über den eigenen Prüfer zu setzen. Ein Test hält das.

**Werkzeuge auf dieser Maschine (gemessen, 22.12.2026):** `openssl`, `uv`, `python` und `pdftotext` vorhanden; **`java`, `qpdf`, `tesseract` und `soffice` auf dem Pfad nicht vorhanden** (LibreOffice existiert nur als Windows-Installation). `ci/zoo/build_ci.py` ruft `SOFFICE = "/usr/bin/soffice"` auf.

**Tore (lokal, ohne Abwahl):** `ruff check` und `ruff format --check` über `ci/` grün, `pyright` 0 errors / 0 warnings, `vulture` ohne Befund, **Vollsuite zweimal ohne jede Abwahl gelaufen: nach GREEN 3940 passed, 297 skipped, 0 failed (327 s); nach der Torerweiterung 3948 passed, 297 skipped, 0 failed (265 s)**. Die acht zusätzlichen Fälle sind die des Tors.

## Entscheidungsvorlage für den Owner (Task 1, offen)

Das Tor ist bewusst nicht selbst freigegeben worden. Zum Entscheiden gehören drei Dinge:

**1. Der Widerspruch, der zuerst geklärt gehört.** `04-CONTEXT.md` trägt **D-04-02 (Owner, 17.12.2026)** wörtlich: *"Statt des freien Ersatzes (JSignPdf plus qpdf) wird Acrobat beschafft, damit diese Klasse mit dem Werkzeug entsteht, das Behörden tatsächlich einsetzen."* Plan 04-13 fragt trotzdem nach JSignPdf, Plan 04-15 (Acrobat-Runde) nennt die Acrobat-Datei ausdrücklich als Lösung der hier offenen Lücke P2. Gelesen als Kette heißt das: der JSignPdf-Weg ist bereits geschlossen, und P2 kommt aus der Acrobat-Runde. Dieser Lauf hat das **nicht** eigenmächtig als Entscheid gewertet.

**2. Die Zeile über JSignPdf, so weit sie belegt ist** (aus `RESEARCH.md`, Konfidenz MEDIUM, **nichts davon selbst gemessen**):

| Feld | Stand | Beleg |
|---|---|---|
| Quelle | GitHub `intoolswetrust/jsignpdf`, ersatzweise Flathub | RESEARCH.md, Package Legitimacy Audit |
| Version | 3.2.0 | aus einer Flathub-Notiz, nicht aus der Projektdoku |
| Lizenz | MPL-2.0 / LGPL-2.1 | RESEARCH.md |
| sha256, Größe, Datum | **unbekannt** | kein Download, Tor offen |
| Anhängemodus | **unbelegt** (Annahme A3) | nur ein altes Änderungsprotokoll |
| Laufzeit | braucht eine JRE, nur im Erzeugerlauf, nie im Produktabbild | RESEARCH.md, `apt-get install default-jre-headless` |

**3. Die drei Wege und ihre gemessene Folge:**

- **a) JSignPdf festschreiben.** Dann wird das Asset bezogen, der sha256 selbst gerechnet, Host, Größe, Datum und Lizenzdatei abgelegt, und erst danach gebaut. Widerspricht D-04-02.
- **b) Nur LibreOffice-Signatur.** Kein fremdes Binary, LibreOffice ist ohnehin gepinnt. Ob die LibreOffice-Signatur eine zweite Revision anhängt, ist **nicht gemessen**; sie braucht außerdem ein Zertifikat in einem NSS-Profil im Abbild.
- **c) Nichts bauen und P2 der Acrobat-Runde überlassen** (Plan 04-15), wie D-04-02 und `04-SOURCE-AUDIT.md` es bereits vorsehen. Folge: Erfolgskriterium 2 gilt bis dahin nur für die Messseite als belegt, nicht für eine Datei aus fremder Hand.

**Resume-Signal laut Plan:** "freigegeben" oder "nur LibreOffice". Nach dem Stand der Akten fehlt ein drittes: "Acrobat, wie am 17.12. entschieden".

## Deviations from Plan

**1. [Tor] Task 1 nicht ausgeführt, Task 2 nicht begonnen.**
- **Gefunden bei:** Task 1, vor jeder Dateiänderung.
- **Sachverhalt:** `gate="blocking-human"` über ein fremdes Signierwerkzeug. Eine Freigabe durch die Ausführung selbst ist in keinem Modus zulässig, und der Auftrag dieses Laufs nennt kein Resume-Signal.
- **Getan:** kein Netzabruf, kein Download, kein `ci/zoo/jsignpdf.json`. Die Entscheidungsvorlage steht oben. Eine Datei mit `sha256: null` wäre eine Festschreibung ohne Messung gewesen und damit genau die Behauptung, gegen die T-04-35 schützt.
- **Folge:** Task 2 bleibt unberührt; `ci/zoo/build_ci.py` und `ci/zoo/manifest.stage_a.json` sind **nicht** geändert.

**2. [Rule 1 - Bug] Zwei geratene Slotnamen im Testentwurf.**
- **Gefunden bei:** Task 3, GREEN.
- **Sachverhalt:** die Fälle "Dokumenteigenschaften" und "Pixel" griffen auf `docx_properties/doc_property` und `pdf_mrc_substitute/image_text` zu; die Tabelle kennt `core_creator` und `image_only`.
- **Fix:** aus `classes.json` gelesen statt geraten, Commit `c4e6063`.

**3. [Abgrenzung] `odf_content_raw` wird von der Messseite nicht aufgerufen.**
- Der Plankontext nennt "Rohsuche in allen Strömen und ZIP-Teilen". Die Rohsuche über **alle** Mitglieder eines Pakets schließt `content.xml`, `styles.xml` und `meta.xml` ein, ein zweiter Kanal auf dieselben Teile hätte nur dieselben Fundorte doppelt gemeldet. Sechs der sieben Kanäle von `proof.py` sind im Einsatz.

## Known Stubs

| Stub | Datei, Stelle | Grund, und wer ihn auflöst |
|---|---|---|
| Containerfall ungemessen | `backend/tests/test_zoo_positive_controls.py`, `test_tesseract_reads_the_pixel_only_value_and_the_verdict_is_a_leak` | Braucht tesseract im Abbild; auf dieser Maschine ist tesseract nicht vorhanden und es wurde nicht gepusht, also lief kein CI. Der Fall ist geschrieben und abgewählt, **nicht** gemessen. Belegt wird er in Plan 04-18 (CI-Beleg) |
| Zoo-Klassen Z05 und P2 fehlen | `ci/zoo/classes.json` kennt `pdf_signature` und `pdf_incremental`, `ci/zoo/manifest.stage_a.json` hat keinen Eintrag dafür | Task 1 und Task 2 dieses Plans, siehe oben. Auflösung: Owner-Entscheid, dann dieser Plan oder Plan 04-15 (Acrobat) |

## Lücke zu Erfolgskriterium 2, mit Messwerten benannt

Erfolgskriterium 2 lautet: die beiden Positivkontrollen werden vom Harness als Leck erkannt. Dieser Lauf belegt davon:

- **belegt:** das Harness erkennt eine Overlay-Datei und eine inkrementell gespeicherte Datei als Leck, benennt bei P2 die Revision, hält eine saubere Datei für sauber, und ein blindes Messgerät für ungültig statt für sauber. Gegenprobe oben.
- **offen:** beide Dateien stammen aus den rohen PDF-Grundbausteinen der Phase 3, nicht aus einem fremden Werkzeug. Für P1 ist das gering: die Overlay-Datei der Stufe A existiert seit Plan 04-10 (LibreOffice, Eintrag `pdf_overlay`) und wird in `test_zoo_class_proof.py` gegen ihre Kanäle geprüft; die Messseite über sie laufen zu lassen ist eine Zeile in Plan 04-18. Für **P2 ist es die volle Lücke**: es gibt keine inkrementell gespeicherte Datei aus fremder Hand, weil kein Signierwerkzeug freigegeben ist.
- **Annahme A3 bleibt unberührt:** dass JSignPdf 3.2.0 die Signatur als inkrementelle Revision anhängt, ist weiterhin **unbelegt**. Dieser Lauf hat weder eine Revisionszählung vor und nach einem Signieren gemessen noch eine Messzeile `ZOO-REVISIONS` geschrieben, und keine Zahl wurde geschätzt. Die Rückfallkette des Plans wurde nicht abgearbeitet, weil ihr erster Schritt am Owner-Tor hängt.

**Zuweisung:** P2 geht an die Acrobat-Runde (Plan 04-15), wie D-04-02 und `04-SOURCE-AUDIT.md` es bereits vorsehen, oder zurück in diesen Plan, falls der Owner JSignPdf oder die LibreOffice-Signatur freigibt.

## Threat Flags

Keine neue sicherheitsrelevante Oberfläche. Zum Register des Plans:

| Threat | Stand |
|---|---|
| T-04-35 (untergeschobenes Signierwerkzeug) | **wirksam, weil nichts geschah**: kein Download vor der Freigabe, kein gerechneter oder abgeschriebener Hash |
| T-04-36 (Positivkontrolle gilt fälschlich als sauber) | gemindert: beide Fälle sind Pflichttests, die Gegenkontrolle mit exaktem Vergleich ist gemessen, und die Positivkontrolle vor jeder Messreihe hat keinen Vorgabewert |
| T-04-37 (Annahme "Signatur hängt an" bleibt unbelegt) | **offen und benannt**, siehe oben. Keine Messzeile, keine Zahl |
| T-04-04 / T-04-08 (Wert im Klartext) | gemindert: ein Test liest den `repr` von vier Urteilen gegen alle Marker der Tabelle, mit Positivkontrolle der Suche selbst |

## Self-Check: PASSED

- `ci/eval/e2_scan.py`, `backend/tests/test_zoo_positive_controls.py`, `backend/tests/test_zoo_independence.py` und diese SUMMARY liegen auf der Platte.
- Die drei Commits `c523c91`, `c4e6063` und `0f26d6f` sind Vorfahren von HEAD.
- Gegenprobe in die andere Richtung: `ci/zoo/jsignpdf.json` existiert **nicht**, und `ci/zoo/build_ci.py` sowie `ci/zoo/manifest.stage_a.json` sind gegenüber `ddebfc4` **unverändert**. Das Tor von Task 1 ist also wirklich nicht angetastet worden.
- Gemessene Commit-Zahl: `git rev-list --count ddebfc4..0f26d6f` ergibt **3**.
- **Nichts ist gepusht.**

## Nachtrag vom 22.12.2026: Task 1 erledigt, Task 2 für Z05 geliefert, P2 offen

Dieser Abschnitt schreibt die SUMMARY fort. Alles darüber ist der Stand des ersten Laufs und bleibt stehen, auch wo es inzwischen überholt ist (die Entscheidungsvorlage zu JSignPdf, die Zeile "Task 2 blockiert").

### Task 1

Das blocking-human-Tor von Task 1 ist durch den Owner-Entscheid D-04-02 und die vom Owner selbst geführte Handrunde vom 22.12.2026 erledigt.

### Task 2: Stand je Klasse

| Klasse | Stand | Beleg |
|---|---|---|
| Z05 `pdf_signature` | **eingefroren** | `ci/zoo/files/pdf_signature.pdf`, 82607 Byte, sha256 `661e8ce46f4ad04700e929e0f938068e5f7c3e90d461d0ea836b165c5acbb890`, Eintrag in `ci/zoo/manifest.acrobat.json` |
| P2 `pdf_incremental` | **offen** | Die Datei der Runde existiert außerhalb des Baums (122661 Byte, sha256 `4e776d7eacae9f39c5cfe78cd753bffbc8a2bdd21ae2ee53f73d3c278c6a42c8`) und erfüllt ihren ersten Kanal nicht. Kein Eintrag, keine Datei im Baum, offene Owner-Frage |

Die Form folgt D-04-02 (17.12.2026), wörtlich: *"Statt des freien Ersatzes (JSignPdf plus qpdf) wird Acrobat beschafft, damit diese Klasse mit dem Werkzeug entsteht, das Behörden tatsächlich einsetzen."* Der Plantext von Task 2 (Rezepte in `ci/zoo/build_ci.py`, Eintrag in `manifest.stage_a.json`, selbstsigniertes p12 über OpenSSL im Lauf) ist damit nicht ausgeführt worden und wird es auch nicht: eine Handrunde unter Windows lässt sich nicht in CI nachbauen. `ci/zoo/build_ci.py` und `ci/zoo/manifest.stage_a.json` sind unverändert.

Werkzeug der Runde: Adobe Acrobat Pro 26.003.22210 unter Windows 11 Pro 10.0.26200. Das Signaturwörterbuch beider Dateien nennt den Build selbst (`/REx(2026.003.22210)`), an den Dateien gemessen.

### Was gemessen wurde

Alle Zahlen sind am 22.12.2026 mit `ci/zoo/proof.py` (Stand `eb38586`) an den Dateien der Runde nachgemessen, nicht aus dem Protokoll der Runde übernommen.

**Die Messzeilen ZOO-REVISIONS**, die dieser SUMMARY bisher fehlten:

```
ZOO-REVISIONS key=pdf_signature schritt=erste_unterschrift_klein before=1 after=1 tool=Acrobat basis=signatur_basis_klein.pdf(3978) ergebnis=pdf_signature_klein.pdf(71772) basis_ist_praefix=nein
ZOO-REVISIONS key=pdf_signature schritt=erste_unterschrift_gross before=1 after=1 tool=Acrobat basis=signatur_basis_gross.pdf(347803) ergebnis=pdf_signature_gross.pdf(118376) basis_ist_praefix=nein
ZOO-REVISIONS key=pdf_signature schritt=zweite_unterschrift before=1 after=2 tool=Acrobat basis=pdf_signature_klein.pdf(71772) ergebnis=pdf_signature.pdf(82607) basis_ist_praefix=ja angehaengt_bytes=10835
ZOO-REVISIONS key=pdf_incremental schritt=erste_unterschrift before=1 after=1 tool=Acrobat basis=inkrementell_basis.pdf(347809) ergebnis=inkrementell_signiert_vorher.pdf(118344) basis_ist_praefix=nein
ZOO-REVISIONS key=pdf_incremental schritt=ueberdecken_und_speichern before=1 after=2 tool=Acrobat basis=inkrementell_signiert_vorher.pdf(118344) ergebnis=pdf_incremental.pdf(122661) basis_ist_praefix=ja angehaengt_bytes=4317 hinter_erstem_eof=4319
```

Bei P2 sind es 4317 Byte gegenüber der einfach signierten Fassung (118344 auf 122661) und 4319 Byte hinter dem ersten `%%EOF`. Bei Z05 sind 10835 Byte angehängt.

**Die Kanäle, jeder einzeln gefragt:**

| Datei | Kanal allein | Ergebnis |
|---|---|---|
| `pdf_signature.pdf` | `pdf_revisions`, zweite Revision | findet `sign_cn` und `sign_reason`, keine Verweigerung |
| `pdf_signature.pdf` | `pdf_raw_stream` | findet `sign_cn` und `sign_reason`, Fundort `raw`, keine Verweigerung |
| `pdf_signature.pdf` | `pdf_revisions`, erste Revision (kein Kanal der Klasse, nur Messung) | findet ebenfalls beide: schon die erste Unterschrift trug Name und Grund |
| `pdf_incremental.pdf` | `pdf_revisions`, erste Revision | **findet nichts**, keine Verweigerung |
| `pdf_incremental.pdf` | `pdf_raw_stream` | findet `old_revision`, Fundort `stream 3` |

`probe()` mit dem ganzen Eintrag meldet für beide Dateien `missing=-` und `refused=-`. Bei Z05 stimmt das für jeden Kanal. Bei P2 verdeckt es den stummen Revisionskanal: `probe()` fragt einen späteren Kanal nur nach den Slots, die ein früherer nicht gefunden hat, und meldet die Summe; allein der Fundort `pdf_raw_stream:stream 3` verrät es.

**Warum P2 seinen ersten Kanal nicht erfüllt.** Der Wert steht ausschließlich in der ersten Revision (118342 Byte bis einschließlich `%%EOF`), dort aber in einem FlateDecode-Strom (`stream 3`, Offset 2547, 833 Byte gepackt). Im angehängten Teil (4319 Byte, 7 Objekte, `/Subtype` Square, Popup, Form, XML) steht er nicht. Acrobats erste Unterschrift hat die Datei neu geschrieben und dabei komprimiert (347809 Byte werden 118344), und `pdf_revisions` sucht die Rohbytes der gewählten Revision, ohne einen Strom zu entpacken. Der Sache nach ist die Datei ein echtes P2. Ein Versuch außerhalb des Repos (kein Kanal der Tabelle): der Rohstromkanal nur auf die erste Revision angesetzt findet den Wert, nur auf den Rest angesetzt findet er nichts.

**Die Messseite dieses Plans auf der Datei von P2:** `ci/eval/e2_scan.py` urteilt `leaks`, gültig, mit den Fundorten `pdf_raw_stream` (`stream 3`) und `pdf_text_two`. **`pdf_revisions` nennt sie nicht.** Auf der Z20-Datei aus Plan 04-15 nennt sie `pdf_revisions`, Revision `first`. Die Forderung von Task 3 ("nennt pdf_revisions samt der Revision") trägt die Datei von P2 also nicht; für die synthetische P2-Datei des ersten Laufs gilt sie weiter.

**Hygiene von `pdf_signature.pdf`,** über Rohbytes, jeden entpackten Strom, jede dekodierte Hex-Zeichenkette (dort steht das Zertifikat) und UTF-16: kein Klarname, kein Name des Windows-Kontos, kein Handle; einzige Adresse `fachbereich3@musterbehoerde.invalid`, und sie steht nur im Zertifikat; Felder, die eine Person nennen können, tragen nur die Feldnamen `Signature2` und `Signature3` und die zwei Werte der Klasse; kein Marker einer anderen Klasse. Für `pdf_incremental.pdf` ist dasselbe außerhalb des Repos gemessen, mit einem Zusatz, der benannt gehört: die Datei trägt über `/Name` und das Zertifikat auch den Wert des Slots `sign_cn` der Klasse Z05, weil dieselbe digitale ID signiert hat.

### Fünf Befunde

Die ersten vier stehen im Protokoll der Runde, der fünfte kam bei der Nachmessung dazu. Ausführlich in `ci/zoo/recipes/acrobat.md`.

1. **Die erste Unterschrift in Acrobat hängt nichts an.** Sie schreibt die Datei vollständig neu, bei 3978 Byte wie bei 347803 Byte: eine Revision. Damit ist Annahme A3 der Recherche und die Bedrohung T-04-37 dieses Plans gemessen, mit dem Ergebnis nein.
2. **Auf einer bereits signierten Datei hängt Acrobat an.** Die zweite Unterschrift und eine Anmerkung mit Strg+S ergeben je eine zweite Revision, die signierte Fassung ist Byte-Präfix. Grenze, bei der Nachmessung benannt: die Runde enthält keine unsignierte Datei zwischen 6136 und 347130 Byte, die mit Strg+S gespeichert wurde, also trennt sie für Strg+S die Ursachen Größe und vorhandene Unterschrift nicht sauber.
3. **Acrobat warnt beim Überdecken** und lässt es mit "Hervorheben fortführen" zu.
4. **Acrobat bietet beim Signieren zuerst die digitalen IDs des Windows-Kontos an.** Sie wurden nicht benutzt.
5. **Der Revisionskanal sieht eine komprimierte Altrevision nicht, und `probe()` verdeckt das.** Pflicht für Phase 5: der Prüfer muss die Ströme jeder Revision entpacken. Bei Z20 findet der Kanal nur, weil dort die erste Revision die von Hand gebaute Ausgangsdatei mit unkomprimiertem Text ist.

### Offene Owner-Frage, an der P2 hängt

Soll der Kanal `pdf_revisions` in `ci/zoo/proof.py` die Ströme der gewählten Revision entpacken? In diesem Lauf ist `ci/zoo/proof.py` **nicht** geändert und kein proof-Eintrag der Klassentabelle gelockert worden; ein Test hält die Kanäle beider Klassen als unverändert fest. Bis zur Antwort nennt `check_manifest.py --strict` die Klasse als offen, und der Kreuztest `tests/test_zoo_cross_phase3.py` überspringt sie weiter mit sichtbarem Grund.

### Was in den Baum kam

**Task Commits des Nachtrags** (alle `street1983nk`, nichts gepusht):

1. `fedd07a` `test(04-13)`: `.gitignore` sperrt `*.pfx`, das Tor über versionierte Schlüsseldateien kennt die Endung, beide Muster sind festgehalten. Gemessen: `git ls-files '*.pfx' '*.p12'` ist leer.
2. `52b0215` `feat(04-13)`: `ci/zoo/build_acrobat_base.py` schreibt auch die drei Ausgangsdateien der Signaturrunde. Nachgebaut und mit `cmp` byteweise gegen die Dateien der Runde verglichen, alle drei gleich; der Test hält sha256 und Byte-Zahl fest (`signatur_basis_klein.pdf` 3978, `signatur_basis_gross.pdf` 347803, `inkrementell_basis.pdf` 347809).
3. `1474629` `feat(04-13)`: die Datei von Z05, die Klassentabelle, das Bruchstück, die Tests und das Rezept.

**Klassentabelle, für beide Klassen** (D-04-02 gilt für beide, auch für die offene): `tool` und `mutation.tool` sind `Adobe Acrobat` statt `JSignPdf`, `stage` ist `B` statt `A`, das Bruchstück ist `manifest.acrobat.json`. `plan` bleibt `04-13`. `proof`, `markers` und `normalise` sind unverändert, per Vergleich vor und nach dem Schreiben belegt. Nach der Änderung nennt kein Eintrag der Tabelle JSignPdf mehr (gemessen), und es ist aus `TOOLS` und `MUTATION_TOOLS` in `backend/tests/test_zoo_manifest.py` entfernt; ein neuer Test hält beide Mengen in beide Richtungen gegen die Tabelle.

**Was die Tabelle spiegelt und nachgezogen ist:** Stufe B gilt für die Pläne 04-11 und 04-15 und für die zwei Klassen aus 04-13; Plan 04-13 schreibt ins Acrobat-Bruchstück; die Acrobat-Klassen der Tabelle sind vier; der Modulkopf von `ci/zoo/check_manifest.py` nennt die neue Zuordnung.

**Neue Tests zu Z05** in `backend/tests/test_zoo_acrobat.py`: der Nachweis über den ganzen Eintrag; jeder Kanal allein; die Verdeckung durch `probe()` an einer Handvoll Bytes mit einem Wächterwert; beide Slots in jeder der zwei Revisionen; die Gegenkontrolle; kein Marker einer anderen Klasse; die Hygiene mit ihrer eigenen Positivkontrolle; und die Regel, dass eine Klasse der zwei Runden entweder ganz eingefroren oder ganz offen ist.

**Gegenkontrolle ohne zweite Datei.** Die einfach signierte Fassung ist nicht als eigene Datei aufgenommen worden wie `acrobat_sanitized.pdf` bei Z19. Sie ist ein Byte-Präfix der eingefrorenen Datei: der Test schneidet die ersten 71772 Byte ab, hält ihr sha256 gegen das der Datei aus der Runde (`504019f3...`) und misst daran eine Revision, die Verweigerung des Revisionskanals und den Fund beider Werte über den Rohstromkanal. Das kostet kein Byte Budget und braucht keinen Pin, und es ist dieselbe Datei, nicht eine Abschrift.

**Größentore:** keine neue Ausnahme. `ci/zoo/files/` trägt 706533 Byte statt 623926, Grenze 2 MB.

**`ci/zoo/check_manifest.py ci/zoo --strict`:** `ZOO-MANIFEST entries=27 findings=0 open=2 strict=ja`, offen sind `pdf_incremental` (P2) und `docx_cropped_image` (Z07). Vorher: `entries=26 findings=0 open=3`.

### Tore des Nachtrags

Alle Tore lokal, die Ausgabe je in eine Datei geschrieben und der echte Exit-Code gelesen, nichts durch `tail` geleitet. Stand: die drei Commits oben plus dieser Nachtrag.

| Tor | Exit | Ergebnis |
|---|---|---|
| `uv run --frozen ruff check .` | 0 | All checks passed |
| `uv run --frozen ruff format --check .` | 0 | 225 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| `uv run --frozen vulture` | 0 | kein Befund |
| `uv run --frozen pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | **4188 passed, 123 skipped, 0 failed**, 171 deselected, 226 s |

**Ausgangswert, im selben Umfeld gemessen:** `eb38586` in einem Wegwerf-Worktree (danach entfernt) ergibt hier 4154 passed, 124 skipped, 0 failed. Der Auftrag nennt für die Hauptkopie 4163 passed und 115 skipped; die Summe ist dieselbe (4278). Die neun Fälle Unterschied sind in einem Worktree übersprungen, weil Testsatz und öffentliche Quellen außerhalb des Baums liegen: "the test set lies outside the tree and is not here" (2 und 2) und "the public sources are not fetched here" (1 und 4). Diese Zuordnung ist aus den Skip-Gründen gelesen und in der Hauptkopie **nicht nachgemessen**.

**Differenz:** 34 Fälle mehr bestanden, 1 weniger übersprungen, 33 Fälle neu (4278 auf 4311): 15 in `test_zoo_acrobat.py`, 17 in `test_zoo_acrobat_base.py`, 1 in `test_zoo_manifest.py`.

**Was vorher schlief und jetzt läuft**, aus dem Vergleich beider Skip-Listen: genau eine Zeile ist verschwunden, `tests/test_zoo_class_proof.py:892: pdf_signature: plan 04-13 has not built it yet`. Der Fall `test_every_delivered_entry_proves_its_class_through_its_own_channels[pdf_signature]` läuft und besteht. Keine Zeile ist dazugekommen. **Weiter übersprungen**, und zu Recht: `pdf_incremental` an derselben Stelle und in `tests/test_zoo_cross_phase3.py:128`.

### Abweichungen vom Vorbild (Commit `3570846`, Plan 04-15)

- **Keine Gegenkontrolldatei**, Grund oben.
- **Nur eine der zwei Klassen eingefroren.** P2 hat den eigenen Kanal nicht erfüllt; der Lauf hat angehalten, statt den Vertrag zu lockern, und nach der Festlegung der Hauptsitzung nur Z05 geliefert.
- **Die verbotenen Zeichenfolgen des Hygienetests stehen als Fingerabdruck im Test** (Länge und die ersten 16 Stellen des sha256), nicht im Klartext, nach dem Muster von `tests/test_public_artifacts.py`.
- **Das Assert-Tor des Zoos läuft jetzt auch über `backend/tests/test_zoo_acrobat_base.py`;** bisher hielt es dort niemand.

### Unbelegt, ausdrücklich

- **2048-Bit-RSA** der digitalen ID steht im Protokoll der Runde und ist hier nicht nachgemessen.
- **Die Handgriffe** in Acrobat (Reihenfolge, "Speichern unter", die Warnung, die angebotenen IDs) stammen aus dem Protokoll der Runde. Gemessen ist nur, was die Dateien zeigen.
- **Der Containerlauf:** kein Push, also kein CI. Dass `pdf_signature.pdf` unter `PII_ZOO` gefunden wird, folgt aus `sandbox.yml` (der Schritt kopiert `ci/zoo/files/` vollständig) und ist nicht gemessen.
- **Was eine Signaturkarte oder ein Zeitstempeldienst** zusätzlich in die Datei schreibt, ist nicht gemessen; die ID der Runde ist selbstsigniert.
- **Der Titel der Klasse Z05** in `classes.json` ("die Signatur haengt eine zweite Revision an") ist unverändert und gilt nach Befund 1 nur für eine bereits signierte Datei. Eine Änderung des Titels war nicht beauftragt.
- **Überholtes im Rezept**, nicht angefasst: der Abschnitt "Stand dieser Runde: Acrobat ist da, die Handarbeit fehlt" und die Tabellenzeile "Datum, noch offen" in `ci/zoo/recipes/acrobat.md` sowie der Kopf von `backend/tests/test_zoo_acrobat.py` ("the hand round itself has not been done") stammen aus Plan 04-15 und stimmen seit `3570846` nicht mehr.

### Lücke zu Erfolgskriterium 2, Stand nach dem Nachtrag

- **belegt, neu:** eine Signaturdatei aus Acrobat liegt eingefroren vor und beweist sich über beide Kanäle ihrer Klasse einzeln.
- **weiter offen:** eine inkrementell gespeicherte Datei aus fremder Hand, an der der Revisionskanal die Altrevision selbst benennt, gibt es für P2 nicht. Die Datei der Runde wird als Leck erkannt, aber über den Rohstrom und die zwei Textausleser. Aus Plan 04-15 liegt mit Z20 eine Acrobat-Datei vor, an der der Revisionskanal findet.

### Bedrohungen, Stand nach dem Nachtrag

| Threat | Stand |
|---|---|
| T-04-35 (untergeschobenes Signierwerkzeug) | entfallen: JSignPdf wurde nie bezogen, D-04-02 hat es ersetzt |
| T-04-37 (Annahme "Signatur hängt an" bleibt unbelegt) | **geschlossen durch Messung**, mit dem Ergebnis, dass die erste Unterschrift nicht anhängt; Messzeilen oben |
| T-04-04 (Wert im Klartext) | gemindert: kein Marker im Rezept, in keinem Test und in keiner Commit-Nachricht; das Bruchstück trägt die Marker seiner eingefrorenen Klassen, weil `check_manifest.py` sie Wert für Wert vergleicht, und keinen der offenen Klasse |

### Self-Check des Nachtrags

**PASSED**, gemessen und nicht behauptet:

- `ci/zoo/files/pdf_signature.pdf` liegt im Baum, sha256 aus dem Commit gelesen (`git cat-file`) gleich dem der Datei aus der Runde. `ci/zoo/files/pdf_incremental.pdf` existiert **nicht**.
- Die drei Commits `fedd07a`, `52b0215` und `1474629` sind Vorfahren von HEAD; `git rev-list --count eb38586..HEAD` ergab vor diesem Nachtrag **3**, der Nachtrag ist der vierte. Kein Commit löscht eine Datei, keiner trägt einen Trailer.
- Unverändert gegenüber `eb38586`: `ci/zoo/proof.py`, `ci/zoo/build_ci.py`, `ci/zoo/manifest.stage_a.json`, `ci/eval/e2_scan.py`, `.planning/ROADMAP.md` und `.planning/STATE.md`.
- `git ls-files '*.pfx' '*.p12'` ist leer.
- **Nichts ist gepusht.**

## Zweiter Nachtrag vom 22.12.2026: P2 geliefert, das Messgerät geändert, fünf Klassen als benannte offene Befunde

Dieser Abschnitt schreibt die SUMMARY ein zweites Mal fort. Der erste Nachtrag darüber bleibt stehen, auch wo er überholt ist (P2 offen, die Owner-Frage, der Hygienetest mit Fingerabdrücken).

### Task 2, Rest: P2 ist geliefert

| Klasse | Stand | Beleg |
|---|---|---|
| Z05 `pdf_signature` | eingefroren (erster Nachtrag) | unverändert |
| P2 `pdf_incremental` | **eingefroren** | `ci/zoo/files/pdf_incremental.pdf`, 122661 Byte, sha256 `4e776d7eacae9f39c5cfe78cd753bffbc8a2bdd21ae2ee53f73d3c278c6a42c8`, Eintrag in `ci/zoo/manifest.acrobat.json` |

Die Datei ist dieselbe wie am Vormittag. Geändert hat sich das Messgerät, mit Owner-Freigabe vom 22.12.2026 ("Aufwand egal, Hauptsache beste Ergebnisse"), nicht die Klassentabelle: `proof`, `markers` und `normalise` beider Klassen sind unverändert.

**P2 je Kanal, jeder einzeln gefragt:**

| Kanal | Ergebnis |
|---|---|
| `pdf_revisions`, erste Revision | findet `old_revision`, Fundort `first stream 3`, keine Verweigerung |
| `pdf_raw_stream` | findet `old_revision`, Fundort `stream 3`, keine Verweigerung |
| `pdf_revisions`, zweite Revision (Gegenrichtung, kein Kanal der Klasse) | findet nichts, keine Verweigerung |
| Rohstromkanal nur auf den angehängten Teil (4319 Byte) | findet nichts; der Teil wird gelesen, er trägt die Anmerkung |

Kein Rohbyte der Datei trägt den Wert. Die signierte Fassung (118344 Byte, sha256 `f5229168...`) ist Byte-Präfix, 4317 Byte sind angehängt. Die Messseite `ci/eval/e2_scan.py` urteilt `leaks` und nennt jetzt `pdf_revisions` mit der Revision `first`; am Vormittag nannte sie nur den Rohstrom und die zwei Textausleser. Benannt und per Test gehalten: die Datei trägt über `/Name` und das Zertifikat auch den Wert des Slots `sign_cn` der Klasse Z05, weil dieselbe digitale ID signiert hat; kein anderer Marker der Tabelle steht in ihr.

### Schritt 0: was der Vertrag sagt

Die Frage war, ob die Klassentabelle "jeder Kanal findet jeden Slot, den er nennt" meint oder "irgendein Kanal genügt je Slot". Nachgelesen, mit Fundstelle:

**Für "jeder Kanal":**
- `ci/zoo/classes.json`, Notiz der Tabelle: *"proof names the channels of plan 04-07 and the slots each of them has to find"*.
- `04-02-SUMMARY.md`, Decisions Made: *"jeder Kanal nennt in `slots`, welche Fundorte er finden muss"*. Der Nebensatz dort, jeder Marker sei "über mindestens einen Kanal erreichbar", beschreibt die Tabelle (kein Marker ohne Kanal), nicht den Nachweis.
- `04-07-PLAN.md`, must_haves: *"Fuer jede Leckklasse ist der Marker ueber genau den Kanal dieser Klasse auffindbar"*.
- `RESEARCH.md`, Pitfall 1: *"jede Klasse zusätzlich über mindestens einen Kanal nachweisen, der nicht libqpdf benutzt"*. Ein zweiter Kanal, der nur die Lücken des ersten füllt, erfüllt das nicht.
- `ci/zoo/recipes/stage_a.md` (Plan 04-10): *"jeder Kanal muss den Marker fuer sich allein finden (Fallgrube 1, dieselbe Regel wie bei den Strukturvarianten)"*.
- `ci/zoo/build_mrc.py` (Plan 04-14): *"This class rests on four channels and each of them has to carry its own slot"*.

**Für "irgendein Kanal", als Praxis und nirgends als begründeter Vertragssatz:**
- `ci/zoo/build_ci.py`, `per_channel()` (Plan 04-10): *"probe() stops asking once a slot is found, which is right for a verdict and wrong for a measurement."* Ohne Begründung, und in der Funktion, die es gibt, weil das Urteil für Fallgrube 1 nicht reichte.
- `04-11-SUMMARY.md`, key-decisions: *"Z04 beweist sich über den Rohkanal, nicht über den Namensbaum"*; `ci/zoo/recipes/stage_b.md`: *"der Nachweis laeuft ueber den zweiten Kanal der Klasse"*.
- `ci/zoo/recipes/stage_a.md`, Messung 1: *"Folge: fuer Z02, Z06 und P1 traegt `pdf_text_two` den Nachweis"*.
- `ci/zoo/proof.py`, `probe()`: fragte einen späteren Kanal nur nach dem, was ein früherer nicht fand.

**Ergebnis:** Der Vertrag selbst (Tabelle und Plan 04-02) sagt "jeder Kanal". Eine Stelle, die "irgendein Kanal genügt" als Vertrag begründet, gibt es nicht; es gibt drei Pläne, die den Nachweis über nur einen von zwei Kanälen als gemessene Grenze hingenommen haben. Die Freigabe (2) ist deshalb umgesetzt. Die hingenommenen Grenzen sind genau die fünf Klassen, die jetzt als offene Befunde geführt werden. Das ist eine Lesart; wer die drei Praxisstellen als ausdrückliche Vertragsaussage wertet, hätte bei (2) eine Owner-Frage gesehen.

### Die Änderung am Messgerät, mit Begründung

**Die Lehre:** ein Sammelaufruf verdeckte einen stummen Kanal. `probe()` meldete für P2 `found=old_revision missing=- refused=-`, und nur der Fundort verriet, dass der Kanal, um den es bei der Klasse geht, nichts gefunden hatte. Ein Nachweis über mehrere Kanäle ist erst einer, wenn jeder Kanal einzeln geantwortet hat.

1. **`pdf_revisions` liest auch gepackte Ströme der gewählten Revision** (`71e0bea`). Ein Leser für beide Kanäle: `unpacked_pieces()` ist die Stromlese des Rohstromkanals mit derselben Grenze je Strom; ein AST-Test hält, dass weder `pdf_raw_stream` noch `pdf_revisions` selbst entpackt. Der Fundort nennt die Revision immer als erstes Wort: `first` und `second` allein sind ein Rohtreffer wie bisher, `first stream 3` ist ein Treffer im entpackten Strom 3 (über die ganze Datei gezählt). `e2_scan` liest die Revision aus dem ersten Wort; das war der einzige Leser, der den Ort als Revision nahm. Was der Kanal in seiner Revision nicht lesen kann, ist eine Verweigerung mit Stromnummer: ein Strom, der FlateDecode nennt und sich nicht bis zum Ende entpacken lässt, einer über der Grenze, einer, der nicht endet.
2. **`probe()` fragt jeden Kanal nach allen Slots, die er nennt** (`5a31773`). `ProbeResult.channels` trägt je Kanal `label`, `kind`, `slots`, `found`, `missing`, `where`, `flags`, `refused`, dazu `proved` und `mute`. Die fünf bisherigen Felder bleiben in Form und Reihenfolge. `found` heißt jetzt "mindestens ein Kanal fand den Slot" (das brauchen die Gegenkontrollen), `missing` heißt "mindestens ein Kanal, der ihn nennt, fand ihn nicht"; ein Slot kann in beidem stehen. Jeder Leser, der `missing` leer als bewiesen liest, verlangt damit von selbst die neue Regel.
3. **Alle Einträge Kanal für Kanal** (`c44a298`): ein parametrisierter Fall je Klasse und je Kanal, 47 Kanäle auf 29 Einträgen.

**Gegenkontrollen zu (1), jede einmal rot gesehen:** acht Fälle waren vor der Änderung rot. Die übrigen wurden unter fünf Mutationen des Kanals rot gesehen (kein Schnitt am ersten `%%EOF`; keine Verweigerung bei einer Revision; Probleme verschwiegen; Fundort immer mit Strom; nur Rohbytes). Zu (2): unter der zurückgebauten alten Fragefolge sind acht Fälle rot, und der Test `test_probe_hides_a_mute_channel_and_asking_it_alone_shows_it` aus dem ersten Nachtrag ist zu seiner Umkehrung geworden, `test_probe_shows_a_mute_channel_itself`.

### Das Audit, mit Zahlen

Jeder Kanal jeder Klassendatei im Baum, einzeln gefragt, auf diesem Rechner:

| Zeitpunkt | Dateien | Kanäle | ok | stumm | verweigert |
|---|---|---|---|---|---|
| vor der Änderung (mit der Datei von P2 von außerhalb des Baums) | 14 | 20 | 16 | 3 | 1 |
| nach der Änderung | 14 | 20 | 17 | 2 | 1 |

Vorher stumm: `pdf_incremental` `pdf_revisions:first`, `pdf_named_dests` `pdf_structure`, `pdf_structtree` `pdf_structure` (für `heading`). Verweigert, vorher wie nachher: `docx_cropped_image` `embedded_image_ocr`, weil auf diesem Rechner keine Leseengine steht (Z07, nach Umgebung zurückgehalten). Nachher stumm sind genau die zwei benannten offenen Befunde der Stufe B. Dazu drei der Stufe A, an lokal gebauten Dateien gemessen (unten).

### Fünf benannte offene Befunde

Ein Kanal, der seinen Slot in keiner echten Datei dieser Art finden kann, ist ein falscher Tabelleneintrag. Die Tabelle zu ändern ist eine Vertragsänderung und nicht geschehen. Die Klassen stehen in `ci/zoo/open_findings.json`, tragen keinen Eintrag in einem Bruchstück, und `check_manifest.py --strict` nennt sie mit ihrem Kanal. Der Grund wird bei jedem Lauf an der Datei nachgemessen: der genannte Kanal verfehlt genau die genannten Slots, jeder andere Kanal findet alles. Findet der Kanal plötzlich, ist der Lauf rot, bis der Eintrag geschrieben ist.

| Klasse | Kanal, Slot | Ursache, gemessen | Vorschlag für die Tabelle (nicht umgesetzt) |
|---|---|---|---|
| Z01 `pdf_structtree` (B, Word) | `pdf_structure`, `heading` | Der Strukturbaum trägt `/Alt` für das Bild und für die Überschrift weder `/ActualText` noch `/T` noch `/E`; die Überschrift steht nur als `/Title` eines Lesezeichens und als Glyphennummern im Seiteninhalt | `heading` nur noch bei `pdf_raw_stream` führen, oder ein Strukturziel `outlines` |
| Z04 `pdf_named_dests` (B, Word) | `pdf_structure`, `dest_name` | Kein Namensbaum: der Katalog trägt `/Outlines` mit direktem `/Dest`, weder `/Names` noch `/Dests`, pypdf liest null benannte Ziele | Strukturziel `outlines` statt `names_dests`, oder nur `pdf_raw_stream`, oder die Klasse mit einem Werkzeug bauen, das einen Namensbaum schreibt |
| Z02 `pdf_actualtext` (A, LibreOffice) | `pdf_raw_stream`, `actual_text` | Gezeichneter Text steht als Glyphennummern; die `/ActualText`-Spanne trägt nur den weichen Trennstrich | `pdf_raw_stream` aus dem Eintrag nehmen |
| Z06 `pdf_shared_header_xobject` (A, LibreOffice) | `pdf_raw_stream`, `header_xobject` | wie Z02 | `pdf_raw_stream` aus dem Eintrag nehmen |
| P1 `pdf_overlay` (A, LibreOffice) | `pdf_raw_stream`, `covered_text` | wie Z02 | `pdf_raw_stream` aus dem Eintrag nehmen |

Kein Fehler eines Kanals: Lesezeichen sind keins der vier Ziele von `pdf_structure`, und der Rohstromkanal kann Glyphennummern nicht lesen. Für die drei Klassen der Stufe A ist die Ursache im Container am 18.12.2026 gemessen (`stage_a.md`, Messung 1) und der Befund je Kanal am 22.12.2026 an Dateien, die LibreOffice 26.2.4.2 unter Windows nach den Rezepten des Erzeugers geschrieben hat.

Der Erzeuger der Stufe A (`ci/zoo/build_ci.py`) hält dieselbe Regel: `prove()` verlangt, dass jeder Kanal jeden seiner Slots findet, außer ein benannter Befund nennt genau diesen Kanal und diese Slots; eine Klasse der Liste wird weiter in jedem Lauf gebaut und gemessen und steht mit `open=<Kanal:Slots>` in der Bauzeile. `manifest.stage_a.json` ist aus `fragment()` neu geschrieben, elf Einträge statt vierzehn.

### Befund für Phase 5, ausdrücklich

**Echte Altrevisionen sind in der Regel komprimiert. Ein Prüfer, der Rohbytes zählt oder vergleicht, übersieht sie.** Acrobat komprimiert, sobald es eine Datei neu schreibt (gemessen: 347809 Byte werden beim ersten Signieren 118344), und der alte Stand steht danach vollständig, aber gepackt vor dem angehängten Teil. Der Prüfer muss die Ströme jeder Revision entpacken. Der Revisionskanal fand bei Z20 nur deshalb schon vorher, weil dort die erste Revision die von Hand gebaute Ausgangsdatei mit unkomprimiertem Text ist.

Zwei weitere, aus den offenen Befunden: wer benannte Ziele nur im Namensbaum sucht, übersieht jede Word-Datei (Lesezeichentitel); und wer in einer LibreOffice-PDF nach Rohbytes sucht, findet keinen Seitentext.

### Hygiene als Positivliste

Der Hygienetest des ersten Nachtrags suchte vier verbotene Zeichenfolgen und trug sie als Fingerabdruck. Er ist ersetzt (`ee50b9d`): gesammelt wird jeder Text, der eine Person nennen kann (die Personenschlüssel jedes Wörterbuchs als Literal und als Hex-Zeichenkette, `dc:creator`, jede Zeichenkette jedes Signaturbehälters), und jeder muss aus der erlaubten Menge stammen: Kanarienwerte der Tabelle, Feldnamen `Signature` mit Nummer, `Sachbearbeitung Fachbereich 3`, die `.invalid`-Adresse, der leere Wert und, gemessen und deshalb ergänzt, das Land `DE` im Zertifikat. Im Test steht kein Name und kein Fingerabdruck eines Namens. Positivkontrolle: ein fremder Text in jedem der elf Schlüssel, als Hex-Zeichenkette, in den Metadaten und in einem Zertifikat macht die Liste rot, 16 Fälle.

### Was in den Baum kam

**Commits des zweiten Nachtrags** (alle `street1983nk`, kein Trailer, nichts gepusht):

1. `71e0bea` `feat(04-13)`: der Revisionskanal liest gepackte Ströme, ein Leser für zwei Kanäle.
2. `bb077d8` `feat(04-13)`: die Liste der offenen Befunde, `check_manifest.py` liest sie, Z04 als erster.
3. `d1818ad` `feat(04-13)`: Z01 als offener Befund.
4. `9f5457a` `feat(04-13)`: Z02, Z06 und P1 als offene Befunde, der Erzeuger der Stufe A urteilt je Kanal.
5. `5a31773` `feat(04-13)`: `probe()` fragt jeden Kanal nach allen seinen Slots.
6. `c44a298` `test(04-13)`: das Audit als Tor, ein Fall je Klasse und je Kanal.
7. `dcb4d3b` `feat(04-13)`: P2 eingefroren.
8. `ee50b9d` `test(04-13)`: Hygiene als Positivliste.
9. `15b1596` `docs(04-13)`: überholte Texte der Acrobat-Runde berichtigt.

In `backend/src/` ist keine Zeile geändert. `ci/zoo/classes.json` ist seit dem ersten Nachtrag unverändert.

**Größentore:** keine neue Ausnahme. `ci/zoo/files/` trägt 829194 Byte statt 706533, Grenze 2 MB.

**`ci/zoo/check_manifest.py ci/zoo --strict`:** `ZOO-MANIFEST entries=23 findings=0 open=6 strict=ja`. Offen: fünf benannte offene Befunde (Z01, Z02, Z04, Z06, P1) und `docx_cropped_image` (Z07). Nach dem ersten Nachtrag waren es 27 Einträge und 2 offene Klassen; P2 kam dazu, fünf Einträge sind unter der neuen Regel herausgenommen. `check_manifest.py` beweist selbst nichts und bleibt bei der Standardbibliothek: dass jeder Kanal eines Eintrags findet, halten die Erzeuger und die Tests, das Tor ergänzt den Widerspruch "Eintrag und Befund zugleich".

### Tore des zweiten Nachtrags

Alle Tore lokal, die Ausgabe je in eine Datei geschrieben und der echte Exit-Code gelesen. Stand: die neun Commits oben.

| Tor | Exit | Ergebnis |
|---|---|---|
| `uv run --frozen ruff check .` | 0 | All checks passed |
| `uv run --frozen ruff format --check .` | 0 | 225 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| `uv run --frozen vulture` | 0 | kein Befund |
| `uv run --frozen pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | **4256 passed, 154 skipped, 0 failed**, 171 deselected, 265 s |

**Gegen den Stand des ersten Nachtrags in diesem Worktree** (4188 passed, 123 skipped): 68 Fälle mehr bestanden, 31 mehr übersprungen, 99 Fälle neu (4311 auf 4410).

**Was schlief und jetzt läuft:** `pdf_incremental` im Klassenbeweis je Eintrag (`tests/test_zoo_class_proof.py`) und im Kreuztest gegen Phase 3 (`tests/test_zoo_cross_phase3.py`). Der Kreuztest meldet dabei eine CrossFinding-Warnung, und die ist richtig: die Datei aus Acrobat antwortet mit `first stream 3`, die Rohdatei der Phase 3 mit `first`.

**Was neu übersprungen wird, je mit sichtbarem Grund** (aus dem Vergleich beider Skip-Listen):
- 27 Fälle des Audit-Tors für die Kanäle der Stufe A, deren Dateien nur in einem Lauf mit `PII_ZOO` stehen, und 1 Fall für `docx_cropped_image` (nach Umgebung zurückgehalten, in `test_zoo_stage_b.py` beurteilt);
- 3 Fälle der Nachmessung offener Befunde für die drei Klassen der Stufe A, aus demselben Grund;
- 2 Fälle des Klassenbeweises je Eintrag für `pdf_named_dests` und `pdf_structtree`, die keinen Eintrag mehr tragen; an ihre Stelle tritt die Nachmessung des Befundes, die läuft.
- Die drei Klassen der Stufe A waren im Klassenbeweis je Eintrag schon vorher übersprungen und sind es weiter, jetzt mit dem Grund "open finding".

Kein Fall ist rot, und keiner ist grün gemacht worden, indem etwas gelockert wurde: fünf Klassen sind offen statt bewiesen.

### Was erst der CI-Lauf zeigen kann

- **Die Stufe A im Container.** Lokal belegt ist der Code des Erzeugers (an Byteabbildern mit einem Wächterwert und am echten `build_one()` mit lokal gebauten LibreOffice-Dateien) und die Ursache der drei Befunde. Ob LibreOffice im Abbild (Debian trixie) genauso schreibt wie 26.2.4.2 unter Windows, misst erst der Lauf. Schreibt es anders und der Rohstromkanal findet dort doch, endet der Bauschritt mit Exit 2 und der Meldung, der Befund stimme nicht mehr; das wäre richtig und sagt, was zu tun ist.
- **Die vier Strukturvarianten, die Seitenlabels und die MRC-Klasse** (qpdf, tesseract) sind lokal nicht baubar. Für sie galt "jeder Kanal findet für sich" schon vorher im Erzeuger; unter dem strengeren `probe()` ist das nicht neu gemessen.
- **Die angepassten Containerfälle** in `tests/test_container_zoo_build.py` sind lokal nicht gelaufen (sie tragen den Marker `container`).
- **Das Audit-Tor je Kanal läuft im Container nicht:** der Containerlauf wählt nur containermarkierte Fälle. Die Stufe A hält die Regel dort über den Erzeuger und über den Containerfall je Klasse.
- **Z07** `docx_cropped_image`: der Kanal verweigert hier mangels Leseengine; im Runner gibt er ein Urteil.

### Unbelegt, ausdrücklich

- Alles im Abschnitt darüber.
- **Echte Korpora außerhalb des Baums:** der Revisionskanal verweigert jetzt bei einem Strom, den er nicht lesen kann. Kein PDF im Baum hat einen solchen Strom (7 Zoo-Dateien, 5 Korpusdateien, gemessen); an Testsatz und öffentlichen Quellen, die in diesem Worktree fehlen, ist das nicht gemessen. Dort kann ein Urteil der Messseite von `leaks` oder `clean` zu `void` wechseln.
- **`pdf_raw_stream` überspringt einen beschädigten oder zu großen Strom weiter still.** Die Freigabe nannte den Revisionskanal; den Rohstromkanal habe ich nicht geändert, weil das jede Messung der Ebene E2 berührt.
- **Die Fingerabdrücke des ersten Nachtrags** stehen nicht mehr im Baum, aber weiter im Commit `1474629` dieses Zweigs.
- **Ein vierter überholter Text** im Rezept, nicht angefasst: der Absatz "Was ueber Acrobat noch nicht gesagt werden darf" widerspricht dem gemessenen Absatz weiter oben.
- **Drei hängende `soffice.bin`-Prozesse** eines anderen Worktrees (seit 01:09 Uhr) habe ich gesehen und nicht beendet; den einen, den mein eigener Aufruf hinterlassen hatte, habe ich beendet.

### Self-Check des zweiten Nachtrags

**PASSED**, gemessen:

- `ci/zoo/files/pdf_incremental.pdf` liegt im Baum, sha256 aus dem Commit gelesen (`git cat-file`) gleich dem der Datei aus der Runde; die zwei Eingangsdateien außerhalb des Baums sind unverändert.
- Die neun Commits sind Vorfahren von HEAD; `git rev-list --count 22ec626..HEAD` ergab vor diesem Nachtrag **9**, der Nachtrag ist der zehnte. Kein Commit löscht eine Datei, keiner trägt einen Trailer.
- Unverändert gegenüber `22ec626`: `ci/zoo/classes.json` und alles unter `backend/src/`. `.planning/ROADMAP.md` und `.planning/STATE.md` sind nicht angefasst.
- Im Baum steht kein Fingerabdruck eines Namens mehr (Suche über alle versionierten Dateien: kein Treffer).
- **Nichts ist gepusht.**
