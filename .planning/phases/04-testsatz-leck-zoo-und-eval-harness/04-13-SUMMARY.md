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
