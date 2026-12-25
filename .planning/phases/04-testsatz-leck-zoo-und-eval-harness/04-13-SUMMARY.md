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
  - "Dritter Nachtrag 22.12.2026: die 27 Faelle der Stufe A des Audit-Tors tragen den Marker container und koennen im Container nicht still ausfallen; backend/tests/test_zoo_audit_runs.py haelt, dass jeder der 47 Faelle einen Ort hat, an dem er laeuft"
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
# Dritter Nachtrag 22.12.2026: die Stufe-A-Haelfte des Audit-Tors laeuft im Container. Der Plan
# bleibt partial: der Containerlauf steht weiter aus, und vier Faelle der MRC-Klasse sind dort
# rot, bis ein Schritt in sandbox.yml ihre Datei baut.
status: complete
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

## Dritter Nachtrag vom 22.12.2026: die Stufe-A-Hälfte des Audit-Tors läuft im Container, ein Wächter hält, dass kein Fall still ausfällt

Dieser Abschnitt schreibt die SUMMARY ein drittes Mal fort. Die beiden Nachträge darüber bleiben stehen, auch wo dieser sie berichtigt (der Satz "Das Audit-Tor je Kanal läuft im Container nicht" im zweiten Nachtrag gilt ab hier nicht mehr).

### Der Befund

Das Audit-Tor aus `c44a298` (`test_every_channel_of_every_class_file_finds_every_slot_it_names`, 47 Fälle) trug keinen Containermarker. Seine 27 Fälle für die Kanäle der Stufe A übersprangen sich außerhalb des Containers, weil die Dateien der Stufe A nur in einem Lauf unter `PII_ZOO` stehen, und liefen im Container nicht, weil `sandbox.yml` dort mit `-m container` auswählt. Sie schliefen in jeder Umgebung. Der zweite Nachtrag hat das als Grenze benannt; es war keine Grenze, sondern ein Tor, das nichts hält.

### Was gemessen wurde, bevor etwas geändert wurde

| Frage | Messung | Fundstelle |
|---|---|---|
| Was macht der Marker `container` außerhalb des Containers? | Der Sammelhaken hängt jedem Fall mit dem Marker einen Skip "container only" an, solange `PII_IN_CONTAINER` nicht `1` ist | `backend/tests/conftest.py:216` bis `229` |
| Was macht er innerhalb? | Kein Skip. Zusätzlich fragt der Sitzungsstart einmal die Sandbox (`probe.run()`), und ein Fall mit dem Marker behält die echte Umgebung statt der AppAPI-Testwerte | `conftest.py:100` bis `123`, `conftest.py:40` bis `61` |
| Was macht der Marker `linux`? | Skip "linux only", wenn `sys.platform` nicht `linux` ist; unabhängig von `container`. Das Audit braucht ihn nicht, das Kanalmodul ist reines Python | `conftest.py:220` |
| Liegt `test_zoo_class_proof.py` im Abbild? | Ja, die Teststufe kopiert `tests` nach `/app/tests` und `pyproject.toml` dazu, sonst nichts; `ci/` ist nicht im Abbild | `backend/Dockerfile:192` bis `194` |
| Woher kommt `ci/` im Container? | Als Mount `/ci`, schreibgeschützt, in `PII_CI` benannt; `CI_ROOT` liest die Variable, alle Leser des Audits gehen darüber (`classes()`, `proof()`, `open_findings()`, `delivered()`) | `.github/workflows/sandbox.yml:414`, `:435`, `conftest.py:33` bis `35` |
| Woher kommen die Dateien? | Der Schritt "Build the leak zoo, stage A" baut in `${RUNNER_TEMP}/leak-zoo`, prüft vierzehn Dateinamen mit `test -f`, kopiert die eingefrorenen Dateien der Stufe B dazu und setzt `PII_ZOO`; der Ordner ist als `/zoo` schreibgeschützt eingehängt | `sandbox.yml:372` bis `393`, `:413` |
| Was liefert `channel_cases()` ohne Tabelle? | Eine leere Liste (`except OSError: return []`). Im Abbild ohne Mount wäre die Parametrisierung leer, und pytest macht daraus einen einzigen übersprungenen Fall | Stand `9358018`, `test_zoo_class_proof.py`, `channel_cases()` |
| Was liefert `open_findings()` ohne Liste? | Ein leeres Wörterbuch ("an image without ci/ has none"). Ein urteilender Fall würde damit jeden Kanal an "findet alles" messen | `test_zoo_class_proof.py`, `open_findings()` |
| Was liefert `audited_file()` für die Schlüssel der offenen Befunde? | `finding_file()`: `$PII_ZOO/files/<Schlüssel>.<Format>`; ohne `PII_ZOO` ein Skip für Stufe A, mit `PII_ZOO` und ohne Datei ein Fehlschlag. Im Container stehen die drei Dateien (Z02, Z06, P1) unter `/zoo/files`, der Bauschritt prüft sie mit `test -f` | `test_zoo_class_proof.py`, `finding_file()`, `sandbox.yml:380` bis `385` |
| Prüft `sandbox.yml` eine feste Zahl von Tests oder Skips? | Nein. Die einzige Stelle, die eine pytest-Ausgabe liest, sucht im Protokoll der Speicherflut nach `passed|failed|error|no tests ran`. `python.yml` prüft ebenfalls keine Zahl | `sandbox.yml:496`, `python.yml:111` |
| Gibt es eine Regel über die Zahl der Containerfälle? | Ja, eine Gleichheit und keine Zahl: die Sammlung mit `-m container` muss im Aufbau des Abbilds ohne `ci/` dieselbe Zahl ergeben wie im Baum. Ein Containerfall darf deshalb nicht aus der Tabelle parametrisiert sein | `backend/tests/test_collection_reads_no_files.py:82` bis `94` |

Eine Aussage der Ausgangslage war zu eng: im Container hielt nicht nur `build_ci.prove()` die Regel, sondern auch der Containerfall je Klasse (`test_l_04_every_class_of_stage_a_proves_itself_at_the_file_of_this_run`, `assert mute == expected`), für die vierzehn Klassen von Plan 04-10. Für `pdf_mrc_substitute` hielt sie dort niemand (siehe Befunde unten).

### Die Änderung

1. **Zwei Hälften, ein Urteil** (`e66798f`). Die 27 Kanäle der Stufe A stehen als Konstante `STAGE_A_AUDIT` (Schlüssel, Nummer, Kanal) in einem eigenen Fall mit dem Marker `container`: `test_every_channel_of_every_stage_a_file_of_this_run_finds_every_slot_it_names`. Eine Konstante und keine Lesung der Tabelle, aus dem Grund der letzten Zeile oben. Die 20 Kanäle der Stufe B bleiben im bisherigen Fall, weiter aus der Tabelle gelesen. Das Urteil ist Zeile für Zeile das alte und steht einmal in `channel_verdict()`.
2. **Kein Skip auf dem Weg des Containerfalls.** Kein `PII_ZOO` (`zoo_of_this_run`), keine Datei der Klasse im Zoo des Laufs (`file_of_this_run`), keine oder eine leere Liste der offenen Befunde (`findings_of_this_run`), kein Kanalmodul (`in_the_image`) und keine Klassentabelle (`classes()` wirft `FileNotFoundError`) sind je ein Fehlschlag mit Namen. Der Fall hält außerdem die Konstante gegen die Tabelle des Laufs: Stufe `A` und der Kanalname an dieser Nummer.
3. **Der Zähltest** `test_the_audit_has_a_case_for_every_channel_of_the_table` hält die Konstante gegen die Tabelle, Schlüssel für Schlüssel, Nummer für Nummer und Kanal für Kanal: 27 und 20, zusammen 47, kein Kanal in beiden Hälften und keiner in keiner.
4. **Eine leere Fallliste ist im Container selbst ein Fehlschlag** (`b062dfb`). Nachgemessen: mit geleerter Liste endete der nachgestellte Containerlauf mit Exit 0 und einem einzigen übersprungenen Fall, weil pytest aus einer leeren Parametrisierung einen Skip macht ("got empty parameter set"). Der Containerfall `test_the_stage_a_half_of_the_audit_has_a_case_for_every_channel_in_this_run` hält die Liste jetzt im Container gegen die Tabelle des Mounts, nach dem Muster von `test_l_04_every_class_of_this_plan_has_a_case_in_this_run`. Mit geleerter Liste danach: Exit 1, 1 rot, 1 übersprungen.
5. **Der Wächter** `backend/tests/test_zoo_audit_runs.py` (`78c204f`, `c9e6951`, `9893e31`, `b062dfb`), zwölf Fälle, von drei Seiten: wo die Fälle laufen, der nachgestellte Lauf, der Weg eines Falls. Einzeln unten bei den Mutationen.
6. **Die Regel über den Zoo-Schritt** (`741acc8`) in `test_container_zoo_build.py`: jede Datei, nach der das Container-Audit fragt, steht im Bauschritt, bis auf die benannte (`NO_STEP_BUILDS`).

`ci/zoo/classes.json`, `ci/zoo/open_findings.json`, `sandbox.yml`, `backend/src/`, `pyproject.toml` und `uv.lock` sind unverändert. Keine Assertion ist gelockert, kein Fall gestrichen, keine Zeitgrenze angefasst.

### Wo die 47 Fälle laufen, vorher und nachher

| Umgebung | vorher (`9358018`) | nachher |
|---|---|---|
| lokal, ohne Auswahl | 47 gesammelt: 19 bestanden, 28 übersprungen (27 Stufe A "no PII_ZOO", 1 zurückgehalten) | 47 gesammelt: 19 bestanden, 28 übersprungen (27 Stufe A "container only", 1 zurückgehalten) |
| Python-Tore (`-m "not container"`, so auch `python.yml`) | 47 ausgewählt: 19 bestanden, 28 übersprungen | 20 ausgewählt: 19 bestanden, 1 übersprungen; 27 abgewählt |
| Container (`-m container`) | **0 ausgewählt** | **27 ausgewählt**, kein Skip möglich; dazu der eine Fall, der die Liste selbst hält |
| Fälle, die in keiner Umgebung ein Urteil bekommen | 28 | 1 mit Namen (`docx_cropped_image`), dazu 4 mit Namen, die im Container laufen und dort rot sind (`pdf_mrc_substitute`, siehe Befunde) |

Der eine zurückgehaltene Fall ist `docx_cropped_image-1of1-embedded_image_ocr@300` (Z07, Stufe B, eingefroren ohne Eintrag und ohne Befund, nach der Leseengine der Umgebung zurückgehalten und in `test_zoo_stage_b.py` beurteilt). Der Wächter führt ihn als `HELD_BACK` und misst bei jedem Lauf, dass genau dieser eine Fall der Stufe B übersprungen wird.

### Der nachgestellte Containerlauf, je Fall

Ohne Docker, so nah wie möglich: die neun LibreOffice-Klassen der Stufe A mit `build_one()` aus `ci/zoo/build_ci.py` gebaut (Rezept, Umwandlung, Nachweis und Urteil des Repos; nur der Läufer ist lokal, er setzt das hiesige `soffice.exe` ein und gibt jedem Aufruf 240 Sekunden), die eingefrorenen Dateien der Stufe B dazukopiert wie im Bauschritt, dann die Containerhälfte mit der Umgebung des Containers gefahren (`PII_IN_CONTAINER=1`, `PII_ZOO`, `PII_CI`, `-m container`). LibreOffice 26.2.4.2 unter Windows; im Abbild läuft eine andere Version, die Zahlen sind ein Hinweis und kein Beleg für den Container. `qpdf` und `tesseract` stehen auf diesem Rechner nicht.

Der Bau: acht Klassen mit Urteil `ok` (darunter Z02, Z06 und P1 mit `open=pdf_raw_stream`, wie die Liste sie nennt), `odt_meta_thumbnail` gebaut und vom Erzeuger verweigert, weil der Bildkanal ohne Leseengine kein Urteil gibt.

**27 gelaufen, 12 bestanden, 15 rot, 0 übersprungen** (Exit 1); mit dem Fall, der die Liste hält, 28 gelaufen und 13 bestanden:

| Fall | Ausgang | Grund, wenn rot |
|---|---|---|
| `neutral_docx-1of1-zip_member_raw` | bestanden | |
| `neutral_odt-1of1-odf_content_raw` | bestanden | |
| `neutral_pdf-1of1-pdf_text_two` | bestanden | |
| `odt_conditional_text-1of1-odf_content_raw` | bestanden | |
| `odt_meta_thumbnail-1of2-odf_content_raw` | bestanden | |
| `odt_meta_thumbnail-2of2-embedded_image_ocr@300` | rot | der Kanal verweigert, auf diesem Rechner steht kein tesseract |
| `pdf_actualtext-1of2-pdf_text_two` | bestanden | |
| `pdf_actualtext-2of2-pdf_raw_stream` | bestanden | verfehlt genau den Slot, den die Liste der offenen Befunde nennt |
| `pdf_mrc_substitute-1of4-embedded_image_ocr@300` | rot | keine Datei im Zoo des Laufs |
| `pdf_mrc_substitute-2of4-embedded_image_ocr@600` | rot | keine Datei im Zoo des Laufs |
| `pdf_mrc_substitute-3of4-pdf_raw_stream` | rot | keine Datei im Zoo des Laufs |
| `pdf_mrc_substitute-4of4-pdf_text_two` | rot | keine Datei im Zoo des Laufs |
| `pdf_overlay-1of2-pdf_text_two` | bestanden | |
| `pdf_overlay-2of2-pdf_raw_stream` | bestanden | wie Z02, benannter Befund |
| `pdf_page_labels-1of2-pdf_structure` | rot | keine Datei, lokal kein qpdf |
| `pdf_page_labels-2of2-pdf_raw_stream` | rot | keine Datei, lokal kein qpdf |
| `pdf_rare_glyphs-1of1-pdf_text_two` | bestanden | |
| `pdf_shared_header_xobject-1of2-pdf_raw_stream` | bestanden | wie Z02, benannter Befund |
| `pdf_shared_header_xobject-2of2-pdf_text_two` | bestanden | |
| `pdf_struct_encrypted-1of2-pdf_raw_stream` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_encrypted-2of2-pdf_text_two` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_linear-1of2-pdf_raw_stream` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_linear-2of2-pdf_text_two` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_objstm-1of2-pdf_raw_stream` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_objstm-2of2-pdf_text_two` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_plain-1of2-pdf_raw_stream` | rot | keine Datei, lokal kein qpdf |
| `pdf_struct_plain-2of2-pdf_text_two` | rot | keine Datei, lokal kein qpdf |

Elf der 27 Fälle (vier Strukturvarianten, Seitenlabels, der Bildkanal von `odt_meta_thumbnail`) und die vier der MRC-Klasse haben damit noch in keiner Umgebung ein Urteil dieses Tors bekommen. Rot heißt in dieser Tabelle nirgends "der Kanal ist stumm", sondern "hier gibt es nichts zu fragen"; genau das wäre vorher ein Skip gewesen.

### Die Mutationen, jede Kontrolle einmal rot gesehen

Ablauf je Mutation am Quelltext: eine exakte Textersetzung, dann `uv run --frozen pytest -q -rf --tb=no -p no:cacheprovider tests/test_zoo_audit_runs.py tests/test_zoo_class_proof.py tests/test_collection_reads_no_files.py tests/test_container_zoo_build.py`, Ausgabe in eine Datei, Exit-Code gelesen, danach `git checkout --` auf die berührten Dateien und `git diff --quiet` als Beleg der Rücknahme (bei allen dreizehn sauber). Ohne Mutation: 117 bestanden, 97 übersprungen, Exit 0. Die Zahlen sind die des Endstands `b062dfb`; alle dreizehn sind dort ein zweites Mal gefahren worden.

| Mutation | Exit | Rot wurden |
|---|---|---|
| (a) Der Marker `container` vom Stufe-A-Fall entfernt | 1 | 31: Wächter "jeder Fall hat einen Ort", Wächter "Markerhaken", beide nachgestellten Läufe, und die 27 Fälle selbst, die dann lokal laufen und mit "PII_ZOO is not set" scheitern |
| (a) Ein Fall aus `STAGE_A_AUDIT` gestrichen (`pdf_overlay`, Rohstrom) | 1 | 6: Zähltest, Wächter "Ort", beide nachgestellten Läufe (26 statt 27), Wächter "Tabelle und Kanalmodul", Wächter "leere oder kürzere Liste" |
| (a) Die Stufe-B-Hälfte nimmt die Stufe-A-Fälle wieder auf, ohne Marker (der alte Zustand) | 1 | 2: Zähltest, Wächter "Ort" |
| (c) Die Fallliste geleert (`STAGE_A_AUDIT = ()`) | 1 | 10, darunter Zähltest, Wächter "Ort", Wächter "leere oder kürzere Liste" und beide nachgestellten Läufe |
| (c) Die Fallliste wieder aus der Tabelle gelesen (leer ohne `ci/`) | 1 | 2: der nachgestellte Lauf im Aufbau des Abbilds und der Sammeltest aus Plan 02-12 |
| (d) Eine fehlende Datei des Laufs ist wieder ein Skip (`pytest.skip` statt `pytest.fail`) | 1 | 3: nachgestellter Lauf mit leerem Zoo, Wächter "fehlende Datei", Wächter "nichts auf dem Weg kann überspringen" |
| Eine fehlende Liste der offenen Befunde wird hingenommen | 1 | 1: Wächter "Befundliste" |
| Ohne `PII_ZOO` fällt der Fall auf den Baum zurück | zuerst **0**, dann 1 | **Die Mutation überlebte den ersten Stand des Wächters.** Der Fall scheiterte weiter, aber nur, weil im Baum zufällig keine Datei der Stufe A liegt. Der Test legt jetzt genau diese Datei in einen nachgestellten Baum (`c9e6951`); danach 1 rot |
| `in_the_image()` prüft nicht mehr, ob das Kanalmodul da ist | 1 | 3: nachgestellter Lauf ohne `ci/`, Wächter "Tabelle und Kanalmodul" (für diese Mutation geschärft, `9893e31`: ein Fall mit einer Datei, die in Ordnung ist), Wächter "leere oder kürzere Liste" |
| Ein Bruchstück nennt für eine Klasse der Stufe A eine andere Datei als ihren Schlüssel | 1 | 3: Wächter "Dateiname" und zwei Tests des Erzeugers |
| `NO_STEP_BUILDS` geleert, obwohl kein Schritt die MRC-Datei baut | 1 | 1: Regel über den Zoo-Schritt |
| Der Zoo-Schritt nennt `pdf_mrc_substitute.pdf` | 1 | 1: dieselbe Regel, in der Gegenrichtung (die Liste stimmt dann nicht mehr) |
| Das Urteil sieht nicht mehr auf `missing` und `found` | 1 | 1: Wächter "grün auf einer Datei mit Werten, rot auf einer ohne". Kein Fall der Stufe B bemerkt das, weil dort alle echten Dateien in Ordnung sind; diese Kontrolle gab es vorher nicht |

Mutationen an den Dateien des nachgestellten Laufs, je gegen die Basis von 12 bestanden und 15 rot, immer mit 0 übersprungen:

| Mutation | Ergebnis | Der eine Fall, der kippt |
|---|---|---|
| (b) `pdf_rare_glyphs.pdf` durch das Gegenstück ersetzt (der Kanal findet seinen Slot nicht) | 11 bestanden, 16 rot | `pdf_rare_glyphs-1of1-pdf_text_two`, `AssertionError` |
| (b) In `odt_conditional_text.odt` einen von drei Werten überschrieben | 11 bestanden, 16 rot | `odt_conditional_text-1of1-odf_content_raw`, `AssertionError` |
| (b) `pdf_actualtext.pdf` durch das Gegenstück ersetzt (Klasse mit benanntem Befund, der ANDERE Kanal wird stumm) | 11 bestanden, 16 rot | `pdf_actualtext-1of2-pdf_text_two`; der Rohstromfall der Klasse bleibt, was die Liste nennt |
| (d) `neutral_pdf.pdf` aus dem Zoo des Laufs gelöscht | 11 bestanden, 16 rot | `neutral_pdf-1of1-pdf_text_two`, "the zoo of this run carries no neutral_pdf.pdf" |
| (c) `PII_CI` zeigt auf einen leeren Ordner (kein Mount) | 0 bestanden, **27 rot** | alle, "proof.py, make_index_fixtures.py is not in this image" |
| (c) Die Fallliste geleert, vor `b062dfb` | **Exit 0**, 1 übersprungen | der stille Ausfall, im Container für sich unbemerkt |
| (c) Die Fallliste geleert, ab `b062dfb` | Exit 1, 1 rot, 1 übersprungen | der Fall, der die Liste hält |

Die zwei nachgestellten Läufe des Wächters fahren (d) mit leerem Zoo und (c) im Aufbau des Abbilds bei jedem Lauf der Suite neu, in einem eigenen pytest-Prozess.

### Befunde unterwegs, gemeldet und nicht behoben

1. **`pdf_mrc_substitute` wird in CI nirgends gebaut.** `ci/zoo/build_mrc.py` wird in keinem Workflow gerufen; das Bruchstück `manifest.mrc.json` nennt eine Datei, die kein Lauf schreibt. 04-14 nennt den Schritt als offen ("Zu bauen: ein Schritt in sandbox.yml"), 04-18 erwartet seine Zeile `ZOO-MRC` im Protokoll. Folge dieses Nachtrags: **die vier Fälle der Klasse sind im nächsten Containerlauf rot**, mit "the zoo of this run carries no pdf_mrc_substitute.pdf". Das ist gewollt und kein Fehler des Tors, die Klasse ist in CI unbewiesen. Vor dem Push zu entscheiden: den Bauschritt ergänzen (dann `NO_STEP_BUILDS` leeren, der Test verlangt es) oder mit dem Owner eine andere Regel für diese Klasse festlegen. Lokal läuft ihr Bau nur, wo LibreOffice und tesseract stehen (`test_the_whole_build_proves_the_class_against_the_file_it_just_wrote`), auf diesem Rechner also nicht.
2. **Dasselbe Schlafmuster in drei weiteren Tests, für die Stufe A.** `test_every_delivered_entry_proves_its_class_through_its_own_channels`, `test_the_channels_of_every_delivered_class_find_nothing_in_its_counterpart` und `test_every_open_finding_still_holds_at_its_file` tragen keinen Containermarker und überspringen die Klassen der Stufe A ohne `PII_ZOO`: 41 Skips je Lauf (38 und 3), die auch im Container nicht laufen. Für die vierzehn Klassen von Plan 04-10 prüft der Containerfall je Klasse denselben Inhalt; für `pdf_mrc_substitute` niemand. Nicht angefasst, der Auftrag war das Audit-Tor.
3. **`docx_cropped_image`** bekommt im Audit in keiner Umgebung ein Urteil (siehe oben). Im Container stünden Datei und Leseengine bereit; ob der Fall dort grün wäre, ist ungemessen, und sein Eintrag gehört zu Plan 04-18.
4. **`pdf_raw_stream` an einem benannten Befund besteht auch auf einer Datei ohne jeden Wert** (Mutation mit `pdf_actualtext.pdf` oben): der Fall je Kanal sieht nur seinen Kanal. Dass die Datei den Wert trägt, hält der andere Kanal der Klasse, im Container also der Fall `1of2`; die Regel "jeder andere Kanal findet alles" (`finding_problems`) läuft für die Stufe A nur über Punkt 2 und den Erzeuger.
5. **Drei `soffice.bin`-Prozesse** eines anderen Strangs (PID 9852, 16460, 7296) standen vor und nach meinem Bau; nicht angefasst. Mein Bau hat keinen Prozess hinterlassen.
6. **Zwei Tests flackern unter Last, ohne Bezug zu diesem Nachtrag.** Beide liegen alphabetisch vor den Dateien dieses Nachtrags, laufen also vor ihnen, und keine ihrer Dateien ist angefasst. (a) `tests/test_soffice_risks.py::test_a_fork_handed_to_another_parent_is_counted_and_its_detail_says_so`, einmal rot mit `PermissionError [WinError 32]`: `_gone()` löscht die nachgestellte `stat`-Datei, während der Zählfaden (`poll_s=0.001`) sie gerade offen hat; allein 60 von 60 Mal grün. (b) `tests/test_ci_convert_corpus.py::test_positive_control_three_conversions_really_run_at_once`, einmal rot mit "six conversions of 0,2 s took 1.99 s" gegen die Grenze von 0,9 s; allein 29 von 30 Mal grün, flackert also auch für sich. Auf diesem Rechner lief währenddessen ein anderer Strang. Nicht angefasst; die Läufe stehen einzeln in der Tabelle der Tore.
7. **Schreibweise der Commit-Texte:** die Commits dieses Plans schreiben Umlaute als ae, oe, ue; die Commits dieses Nachtrags tragen echte Umlaute, nach der globalen Regel.

### Tore des dritten Nachtrags

Alle Tore lokal, die Ausgabe je in eine Datei geschrieben und der echte Exit-Code gelesen. Stand `b062dfb`, der letzte Commit, der Code ändert.

| Tor | Exit | Ergebnis |
|---|---|---|
| `uv run --frozen ruff check .` | 0 | All checks passed |
| `uv run --frozen ruff format --check .` | 0 | 226 files already formatted (vorher 225, die eine neue Datei) |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| `uv run --frozen vulture` | 0 | kein Befund |
| `uv run --frozen python ../ci/zoo/check_manifest.py ../ci/zoo --strict` | 1 | `ZOO-MANIFEST entries=23 findings=0 open=6 strict=ja`, unverändert |

**Die Vollsuite, jeder Lauf dieser Sitzung, keiner ausgelassen:**

| Stand | Befehl | Exit | Ergebnis |
|---|---|---|---|
| `9358018` (Basis, in diesem Worktree nachgemessen) | `pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | 4256 passed, 154 skipped, 171 deselected |
| `c9e6951` | derselbe | 0 | 4268 passed, 127 skipped, 198 deselected |
| `9893e31` | derselbe | 1 | 1 failed, 4267 passed, 127 skipped, 198 deselected; rot ist der flackernde Test (a) aus Befund 6 |
| `9893e31` | `pytest -q -rs -p no:cacheprovider` (ohne Auswahl) | 0 | 4268 passed, 325 skipped |
| `b062dfb` | `-m "not container"` | 1 | 1 failed, 4268 passed, 127 skipped, 199 deselected; rot ist der flackernde Test (b) aus Befund 6 |
| `b062dfb` | ohne Auswahl | 0 | 4269 passed, 326 skipped |

Der Lauf nach diesem Nachtrag steht im Abschnitt "Bestätigungslauf" ganz unten.

**Die Abweichung von der Basis, erklärt:**

- **13 bestanden mehr** (4256 auf 4269): die zwölf Fälle des Wächters und die Regel über den Zoo-Schritt.
- **27 übersprungen weniger** (154 auf 127): die 27 Fälle der Stufe A trugen vorher den Grund "stage A is rebuilt in every run and this run has no PII_ZOO". Mit dem Marker `container` wählt `-m "not container"` sie ab. Der Vergleich beider Skip-Listen zeigt genau diese 27 als Unterschied und keinen anderen, je Klasse so viele, wie sie Kanäle hat.
- **28 abgewählt mehr** (171 auf 199): dieselben 27 und der eine Containerfall, der die Liste hält.
- Ohne Auswahl sind es 326 übersprungen: die 127 und die 199 Containerfälle, die lokal "container only" tragen.
- Kein Fall ist bestanden, der vorher rot war, und keiner ist verschwunden: 4256 + 154 + 171 = 4581, 4269 + 127 + 199 = 4595, die Differenz sind die 14 neuen Fälle.

Die Zahl aus dem Hauptarbeitsbaum (4265 passed, 145 skipped) habe ich nicht nachgemessen; der Hauptarbeitsbaum ist nicht angefasst. Warum dort neun Fälle laufen, die in einem frischen Worktree übersprungen sind, ist von hier aus unbelegt.

### Was erst der CI-Lauf zeigen kann

- **Ob die 23 Fälle der vierzehn Klassen von Plan 04-10 im Container grün sind.** Lokal gemessen sind 12 davon, an Dateien, die LibreOffice 26.2.4.2 unter Windows geschrieben hat; im Abbild schreibt eine andere Version. Elf Fälle (vier Strukturvarianten mit je zwei Kanälen, zwei der Seitenlabels, der Bildkanal von `odt_meta_thumbnail`) haben noch nirgends ein Urteil dieses Tors bekommen, weil hier weder qpdf noch tesseract steht.
- **Die vier Fälle von `pdf_mrc_substitute` sind dort rot**, solange kein Schritt die Datei baut (Befund 1). Das ist die erwartete Lage und kein neuer Fehler.
- **Der Fall, der die Liste hält**, sollte grün sein: er vergleicht die Konstante mit der Tabelle des Mounts.
- **Der Zeitbedarf.** Jeder Fall fragt `probe()` für die ganze Klasse und liest daraus seinen Kanal; bei `odt_meta_thumbnail` läuft tesseract also in zwei Fällen, bei der MRC-Klasse wären es vier Fälle mit je zwei Lesungen. Ungemessen.
- **Die zwei nachgestellten Läufe des Wächters unter Linux** (`python.yml`). Sie starten einen pytest-Prozess mit `PII_IN_CONTAINER=1`, und dessen Sitzungsstart fährt die echte Sandbox-Sonde (`conftest.py`, `pytest_sessionstart`). Unter Windows gemessen (der Lauf geht dort durch), auf dem Linux-Runner nicht.

**Woran ein Fehlschlag im Container zu erkennen wäre.** Im Protokoll des Schritts "Run the container tests" stehen `FAILED`-Zeilen mit `test_every_channel_of_every_stage_a_file_of_this_run_finds_every_slot_it_names[<Klasse>-<n>of<m>-<Kanal>]`, und die Zusammenfassung zählt 28 ausgewählte Fälle mehr als im letzten Lauf. Der Grund steht je Zeile dahinter:

| Grund in der Zeile | Bedeutung |
|---|---|
| `the zoo of this run carries no <Datei>` | kein Schritt hat die Datei gebaut; für `pdf_mrc_substitute.pdf` erwartet, für jede andere ein Fehler des Bauschritts |
| `is not in this image: sandbox.yml has to mount ci/ into sbx` | der Mount `/ci` oder `PII_CI` fehlt |
| `PII_ZOO is not set` | der Aufruf nennt den Zoo nicht |
| `open_findings.json is not readable ... or names no class` | die Liste der offenen Befunde fehlt im Mount oder ist leer |
| `AssertionError: <Klasse> <Kanal>` | der Kanal ist an der Datei dieses Laufs stumm oder verweigert, oder ein benannter Befund stimmt nicht mehr. Für die vierzehn Klassen von Plan 04-10 endet in dem Fall schon der Bauschritt davor mit Exit 2 |
| eine `SKIPPED`-Zeile aus `test_zoo_class_proof.py` mit "got empty parameter set" | die Fallliste ist leer; der Fall, der die Liste hält, ist dann zugleich rot |

Unter Linux in `python.yml`: rot wären `test_a_container_run_with_an_empty_zoo_...` oder `test_a_container_run_without_ci_in_the_image_...` aus `test_zoo_audit_runs.py`, mit dem Ende der Ausgabe des Unterprozesses in der Meldung oder mit der Zeitgrenze von 300 Sekunden.

### Unbelegt, ausdrücklich

- Alles im Abschnitt darüber: es gibt keinen Containerlauf zu diesem Stand. Docker gehörte heute einem anderen Strang.
- Die elf Fälle ohne lokales Werkzeug und die vier der MRC-Klasse: kein Urteil in irgendeiner Umgebung.
- Die Differenz von neun Fällen zum Hauptarbeitsbaum.
- Ob die zwei flackernden Tests aus Befund 6 auch ohne die Last dieses Tages flackern.

### Was in den Baum kam

**Commits des dritten Nachtrags** (alle `street1983nk`, kein Trailer, nichts gepusht, Basis `9358018`):

1. `e66798f` `test(04-13)`: die Stufe-A-Hälfte des Audits läuft im Container und kann dort nicht still ausfallen.
2. `78c204f` `test(04-13)`: ein Wächter hält, dass jeder Fall des Audits irgendwo läuft.
3. `741acc8` `test(04-13)`: der Zoo-Schritt baut jede Datei, nach der das Container-Audit fragt, bis auf die benannte.
4. `c9e6951` `test(04-13)`: ohne `PII_ZOO` ist eine Datei im Baum nie die Datei des Laufs (die überlebende Mutation).
5. `9893e31` `test(04-13)`: das fehlende Kanalmodul macht einen Fall rot, dessen Datei in Ordnung ist.
6. `b062dfb` `test(04-13)`: eine leere Fallliste ist im Container selbst ein Fehlschlag.

Geändert sind drei Dateien, alle unter `backend/tests/`: `test_zoo_class_proof.py`, `test_container_zoo_build.py` und neu `test_zoo_audit_runs.py`. In `backend/src/`, in `ci/` und in `.github/` ist keine Zeile geändert.

### Self-Check des dritten Nachtrags

**PASSED**, gemessen:

- Die sechs Commits sind Vorfahren von HEAD, Autor und Committer je `street1983nk <k.cherif@outlook.de>`, keiner trägt einen Trailer, keiner löscht eine Datei.
- Unverändert gegenüber `9358018`: `ci/zoo/classes.json`, `ci/zoo/open_findings.json`, `.github/workflows/sandbox.yml`, alles unter `backend/src/`, `backend/pyproject.toml`, `backend/uv.lock`. `.planning/ROADMAP.md` und `.planning/STATE.md` sind nicht angefasst.
- Nach jeder der dreizehn Mutationen war der Baum sauber (`git diff --quiet`).
- Kein Docker-Aufruf. Jeder Aufruf von `soffice` lief mit Zeitgrenze, keiner hat einen Prozess hinterlassen, und kein fremder Prozess ist beendet worden.
- **Nichts ist gepusht.**

### Bestätigungslauf nach dem Nachtrag

Stand `5d156b6`, der Commit mit diesem Nachtrag ohne diesen letzten Abschnitt; einige Tests lesen `.planning/`, deshalb alle Tore noch einmal.

| Tor | Exit | Ergebnis |
|---|---|---|
| `ruff check .` | 0 | All checks passed |
| `ruff format --check .` | 0 | 226 files already formatted |
| `pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| `vulture` | 0 | kein Befund |
| `check_manifest.py ../ci/zoo --strict` | 1 | `entries=23 findings=0 open=6`, unverändert |
| `pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | **4269 passed, 127 skipped, 199 deselected, 0 failed** |
| `pytest -q -rs -p no:cacheprovider` | 0 | **4269 passed, 326 skipped, 0 failed** |

Acht Vollläufe in dieser Sitzung, sechs davon grün, zwei mit je einem der flackernden Tests aus Befund 6 rot. Dieser Abschnitt selbst ist danach angehängt worden; nachgefahren sind für ihn nur die acht Testmodule, die `.planning/` lesen.

## Vierter Nachtrag vom 23.12.2026: die drei Eintragstests laufen für die Dateien der Stufe A im Container, der Wächter zählt sie mit

Dieser Abschnitt schreibt die SUMMARY ein viertes Mal fort. Er schließt Befund 2 des dritten Nachtrags ("Dasselbe Schlafmuster in drei weiteren Tests, für die Stufe A"). Die drei Nachträge darüber bleiben stehen.

### Der Befund, nachgezählt

Drei Tests in `backend/tests/test_zoo_class_proof.py` waren aus der Tabelle parametrisiert und trugen keinen Containermarker. Stand `1915678`, lokal gezählt, **60 Fälle, 13 bestanden, 47 übersprungen**:

| Test | Fälle | bestanden | übersprungen | davon "stage A ... no PII_ZOO" |
|---|---|---|---|---|
| `test_every_delivered_entry_proves_its_class_through_its_own_channels` | 29 | 11 | 18 | 12 |
| `test_the_channels_of_every_delivered_class_find_nothing_in_its_counterpart` | 26 | **0** | **26** | 26 |
| `test_every_open_finding_still_holds_at_its_file` | 5 | 2 | 3 | 3 |

Die 41 Skips des Befunds sind 38 (12 und 26) und 3. Die sechs übrigen Skips des ersten Tests haben einen anderen Grund: fünf Klassen mit benanntem Befund übergeben an den Befundtest, eine Klasse (`docx_cropped_image`) ist zurückgehalten.

Neu gegenüber dem dritten Nachtrag ist die mittlere Zeile: **die Gegenprobe "die Kanäle einer Klasse finden nichts im Gegenstück" lief in pytest für keine einzige Klasse, in keiner Umgebung**, auch nicht für die acht DOCX- und acht PDF-Klassen der Stufe B. Jedes Gegenstück der Tabelle (`neutral_docx`, `neutral_odt`, `neutral_pdf`) ist eine Datei der Stufe A; die Datei, die der Fall liest, steht also nie im Baum. Gehalten hat die Gegenprobe bisher nur der Erzeuger beim Bau (`build_ci.py`, `build_mrc.py`) und für die Stufe B niemand.

### Die Änderung

Das Muster des Audit-Tors vom 22.12. (`STAGE_A_AUDIT`, `zoo_of_this_run`, `file_of_this_run`, `findings_of_this_run`, `in_the_image`), auf jeden der drei Tests angewandt. `ci/zoo/classes.json`, `ci/zoo/open_findings.json`, `sandbox.yml`, `backend/src/`, `pyproject.toml` und `uv.lock` sind unverändert; keine Assertion ist gelockert, kein Fall gestrichen, keine Zeitgrenze angefasst.

1. **Drei Containerfälle gegen die Dateien des Laufs**, die Falllisten als Konstanten (die Sammlung im Abbild ohne `ci/` muss dieselben Fälle wählen, `test_collection_reads_no_files.py`):
   - `test_every_entry_of_stage_a_proves_its_class_at_the_file_of_this_run`, `STAGE_A_ENTRIES`, 15 Klassen.
   - `test_the_channels_of_every_class_find_nothing_in_its_counterpart_of_this_run`, `STAGE_A_COUNTERPARTS`, 26 Paare (Klasse, Gegenstück).
   - `test_every_open_finding_of_stage_a_still_holds_at_the_file_of_this_run`, `STAGE_A_FINDINGS`, 3 Klassen.
2. **Kein Skip auf ihrem Weg.** Kein `PII_ZOO`, keine Datei im Zoo des Laufs, kein Kanalmodul, keine Klassentabelle, keine oder eine leere Befundliste und ein Befund, den die Liste nicht mehr nennt, sind je ein Fehlschlag mit Namen.
3. **Die offenen Befunde werden gemessen und nie geglaubt.** Eine Klasse mit benanntem Befund trägt keinen Eintrag; im Baum übergibt ihr Eintragsfall mit einem Skip an den Befundfall. Im Container steht dort kein Skip: der benannte Kanal muss genau die benannten Slots verfehlen, und kein anderer Kanal darf etwas verfehlen (`ProbeResult.mute`). Der Befundfall urteilt mit `finding_problems()`, dem Urteil der eingefrorenen Dateien.
4. **Die Baumhälften (Stufe B) sind im Urteil unverändert** und nur noch aus den Klassen parametrisiert, deren Datei im Baum stehen kann (`tree_keys()`, `tree_findings()`).
5. **Der Gegenstück-Test hat keine Baumhälfte.** Der Zähltest hält, dass jedes Gegenstück eine Datei der Stufe A ist; bekommt eine Klasse ein Gegenstück außerhalb der Stufe A, wird er rot und verlangt den Fall.
6. **Zwei Zähler:** `test_the_entry_tests_have_a_case_for_every_class_of_the_table` im Baum (14 und 15, 26, 2 und 3, zusammen 60 wie vorher) und der Containerfall `test_the_stage_a_halves_of_the_entry_tests_have_a_case_for_every_class_in_this_run` gegen Tabelle und Liste des Mounts, weil eine leere Fallliste sonst ein einziger Skip und Exit 0 wäre.
7. **Der Wächter** `backend/tests/test_zoo_audit_runs.py` zählt die neuen Fälle mit, acht Tests nach dem Muster der vorhandenen: Ort je Fall, Markerhaken, zwei nachgestellte Containerläufe (leerer Zoo, Abbild ohne `ci/`), kein Skip auf dem Weg, grün auf gesunden und rot auf kranken Dateien, je fehlendes Stück eines Laufs ein Fehlschlag, leere oder kürzere Fallliste. Die Fälle liest er aus der Tabelle und der Befundliste, die Orte aus der Parametrisierung der Tests selbst, wie pytest sie liest.

### Wo die 60 Fälle laufen, vorher und nachher

| Umgebung | vorher (`1915678`) | nachher |
|---|---|---|
| lokal, ohne Auswahl | 60 gesammelt: 13 bestanden, 47 übersprungen | 60 gesammelt: 13 bestanden, 3 übersprungen mit Namen, 44 "container only"; dazu die zwei Zähler (1 bestanden, 1 "container only") |
| Python-Tore (`-m "not container"`) | 60 ausgewählt: 13 bestanden, 47 übersprungen | 16 ausgewählt: 13 bestanden, 3 übersprungen; 44 abgewählt |
| Container (`-m container`) | **0 ausgewählt** | **44 ausgewählt** (15, 26, 3), kein Skip möglich; dazu der Fall, der die drei Listen hält |
| Fälle, die in keiner Umgebung ein Urteil bekommen | 47 | 3, jeder mit Namen und mit dem Ort, an dem er beurteilt wird |

Die drei verbleibenden Skips, alle im Eintragstest der Baumhälfte:

| Fall | Grund | beurteilt in |
|---|---|---|
| `pdf_named_dests` | benannter offener Befund, kein Eintrag | `test_every_open_finding_still_holds_at_its_file[pdf_named_dests]`, läuft im Baum und besteht |
| `pdf_structtree` | benannter offener Befund, kein Eintrag | `test_every_open_finding_still_holds_at_its_file[pdf_structtree]`, läuft im Baum und besteht |
| `docx_cropped_image` | eingefroren ohne Eintrag und ohne Befund, nach der Leseengine der Umgebung zurückgehalten | `test_zoo_stage_b.py` (`ENGINE_HELD`), Eintrag gehört zu Plan 04-18 |

Der Wächter hält genau diese Verteilung (`{"container": 44, "tree": 13, "judged elsewhere": 3}`) und nennt die drei beim Namen.

### Der nachgestellte Containerlauf an echten Dateien

Ohne Docker, so nah wie möglich, wie im dritten Nachtrag: die neun LibreOffice-Klassen der Stufe A mit `build_one()` aus `ci/zoo/build_ci.py` gebaut (Rezept, Umwandlung, Nachweis und Urteil des Repos; nur der Läufer ist lokal), dazu die zwei Dateien der MRC-Klasse aus `build_mrc.py` und die eingefrorenen Dateien der Stufe B, dann die drei Containerhälften mit der Umgebung des Containers (`PII_IN_CONTAINER=1`, `PII_ZOO`, `-m container`). LibreOffice 26.2.4.2 und tesseract 5.4.0 unter Windows, anders als im dritten Nachtrag diesmal mit Leseengine; **im Abbild laufen andere Versionen, die Zahlen sind ein Hinweis und kein Beleg für den Container.** `qpdf` steht hier nicht.

Der Bau: neun Klassen mit Urteil `ok`, darunter `odt_meta_thumbnail` (im dritten Nachtrag noch verweigert, weil die Leseengine fehlte) und Z02, Z06, P1 mit `open=pdf_raw_stream`, wie die Liste sie nennt.

**45 gelaufen, 40 bestanden, 5 rot, 0 übersprungen** (Exit 1):

| Hälfte | Fälle | bestanden | rot |
|---|---|---|---|
| Eintrag (`STAGE_A_ENTRIES`) | 15 | 10 | 5: `pdf_page_labels` und die vier `pdf_struct_*`, je "the zoo of this run carries no ...": die Dateien brauchen qpdf, hier baut sie keiner |
| Gegenstück (`STAGE_A_COUNTERPARTS`) | 26 | 26 | |
| offener Befund (`STAGE_A_FINDINGS`) | 3 | 3 | |
| der Fall, der die Listen hält | 1 | 1 | |

Die 26 Gegenproben liefen damit zum ersten Mal überhaupt in pytest, alle an Dateien, die LibreOffice eben geschrieben hat.

Mutationen an den Dateien dieses Laufs, je gegen die Basis von 40 bestanden und 5 rot, immer 0 übersprungen:

| Mutation | Ergebnis | Die Fälle, die kippen |
|---|---|---|
| `neutral_pdf.pdf` durch `pdf_rare_glyphs.pdf` ersetzt (das Gegenstück trägt eine Klasse) | 38 bestanden, 7 rot | Gegenstück `pdf_rare_glyphs`, Eintrag `neutral_pdf` |
| `pdf_overlay.pdf` durch das Gegenstück ersetzt (die Befundklasse trägt keinen Wert), **erster Stand** | 39 bestanden, 6 rot | nur der Befundfall `pdf_overlay`. **Der Eintragsfall der Klasse blieb grün**, siehe unten |
| dieselbe Mutation, ab `56cbf51` | 38 bestanden, 7 rot | Befundfall und Eintragsfall `pdf_overlay` |
| `neutral_odt.odt` gelöscht | 37 bestanden, 8 rot | Eintrag `neutral_odt`, Gegenstück `odt_conditional_text` und `odt_meta_thumbnail`, je "the zoo of this run carries no neutral_odt.odt" |

**Die Schwäche, die diese Messung gezeigt hat** (`c9d34b1` rot, `56cbf51` geschlossen): der Eintragsfall einer Befundklasse verglich zuerst nur die über den ganzen Eintrag fehlenden Slots mit der Liste. Eine Datei ohne jeden Wert verfehlt genau denselben Slot, nur eben mit jedem Kanal. Es ist Befund 4 des dritten Nachtrags, diesmal an der Stelle, an der er zählt. Der Fall urteilt jetzt je Kanal.

### Die Mutationen am Quelltext, jede Kontrolle einmal rot gesehen

Ablauf je Mutation: eine exakte Textersetzung in einem sauberen Baum, dann `uv run --frozen pytest -q -rf --tb=no -p no:cacheprovider tests/test_zoo_audit_runs.py tests/test_zoo_class_proof.py tests/test_collection_reads_no_files.py tests/test_container_zoo_build.py`, Ausgabe in eine Datei, Exit-Code gelesen, Rücknahme durch die Gegenersetzung, danach `git diff --quiet` (bei allen sauber; eine Streichung habe ich einmal von Hand zurückgesetzt und den Baum danach mit `git diff --quiet` belegt). Ohne Mutation: 126 bestanden, 98 übersprungen, Exit 0.

| Mutation | Exit | Rot wurden |
|---|---|---|
| Marker `container` vom Eintragsfall entfernt | 1 | 19: Wächter "Ort", "Markerhaken", beide nachgestellten Läufe, und die 15 Fälle selbst, die dann lokal laufen und mit "PII_ZOO is not set" scheitern |
| Marker vom Gegenstück-Fall entfernt | 1 | 30: dieselben vier Wächter und die 26 Fälle |
| Marker vom Befundfall entfernt | 1 | 7: dieselben vier Wächter und die 3 Fälle |
| Marker vom Fall entfernt, der die Listen hält | 1 | 1: Wächter "Markerhaken" |
| Ein Fall aus `STAGE_A_ENTRIES` gestrichen (`pdf_rare_glyphs`) | 1 | 5: Zähltest, Wächter "Ort", beide nachgestellten Läufe (43 statt 44), Wächter "leere oder kürzere Liste" |
| Ein Paar aus `STAGE_A_COUNTERPARTS` gestrichen (`pdf_signature`) | 1 | 5: dieselben |
| Ein Befund aus `STAGE_A_FINDINGS` gestrichen | 1 | 5: dieselben |
| Eine fehlende Datei des Laufs ist wieder ein Skip | 1 | 7: beide nachgestellten Läufe mit leerem Zoo (alt und neu), Wächter "fehlende Datei", beide Wächter "nichts auf dem Weg kann überspringen", Wächter "gesund und krank", Wächter "je fehlendes Stück" |
| `STAGE_A_FINDINGS` geleert | 1 | 5, darunter Zähltest, Wächter "Ort" und beide nachgestellten Läufe |
| Die Eintragsliste wieder aus der Tabelle gelesen (leer ohne `ci/`) | 1 | 2: der nachgestellte Lauf im Aufbau des Abbilds und der Sammeltest aus Plan 02-12 |
| Die Baumhälfte des Eintragstests nimmt die Stufe A wieder auf (`table_keys()`) | 1 | 1: Wächter "Ort" |
| Die Baumhälfte des Befundtests nimmt die Stufe A wieder auf | 1 | 1: Wächter "Ort" |
| Die Befundliste wird geglaubt (eine Befundklasse besteht, was immer fehlt) | 1 | 1: Wächter "gesund und krank" |
| Das Urteil je Kanal fällt weg | 1 | 1: Wächter "gesund und krank", der Fall der Datei ohne jeden Wert |
| Ein Befund, den die Liste nicht nennt, ist ein Skip | 1 | 2: Wächter "nichts auf dem Weg kann überspringen", Wächter "gesund und krank" |
| Der Gegenstück-Fall sieht nicht mehr auf `found` | 1 | 1: Wächter "gesund und krank" |

Die zwei Mutationen, die nur der Wächter "Ort" fängt (die Baumhälfte nimmt Stufe A wieder auf), fängt kein Zähltest: der Zähltest fragt die Funktion `tree_keys()`, der Wächter fragt die Parametrisierung, die pytest wirklich benutzt.

### Befunde unterwegs, gemeldet und nicht behoben

1. **Die Gegenprobe der Stufe-B-Klassen hängt jetzt am Container.** Für die sechzehn Klassen der Stufe B liest der Gegenstück-Fall das Gegenstück des Laufs; im Baum gibt es dafür keine Datei. `ci/zoo/files/` führt eigene Gegendateien der Stufe B (`stage_b_neutral.docx`, `stage_b_neutral.pdf`), die die Tabelle nicht als Gegenstück nennt. Ob sie es sein sollten, ist eine Frage an den Vertrag und nicht angefasst.
2. **`file_of()` und `finding_file()` tragen weiter den Skip für eine Datei der Stufe A ohne `PII_ZOO`.** Kein Fall erreicht ihn mehr, weil die Baumhälften nur Klassen außerhalb der Stufe A führen; der Wächter "Ort" hält das. Der Zweig ist stehen geblieben, weil die Stufe-B-Hälfte unverändert bleiben sollte.
3. **`build_ci.py` läuft auf dieser Maschine nur mit einem eigenen Läufer.** Die Profiladresse `file://C:\...` gilt unter Windows nicht, und die Zeitgrenze von `run_group` endet dort nicht (siehe Quick 261223-ocl, Befund 2). Nicht angefasst.
4. **Die fünf Fälle der qpdf-Klassen** (`pdf_page_labels`, vier `pdf_struct_*`) haben in dieser Hälfte noch nirgends ein Urteil bekommen.

### Was erst der CI-Lauf zeigen kann

- **Ob die 44 Fälle im Container grün sind.** Lokal gemessen sind 39 davon, an Dateien von LibreOffice 26.2.4.2 und mit tesseract 5.4.0; im Abbild schreiben und lesen andere Versionen.
- **Die 26 Gegenproben an den Gegenstücken des Abbilds.** Sie sind dort noch nie gelaufen.
- **Der Zeitbedarf.** 44 Fälle rufen je einmal `probe()`; mit Bildkanal sind es `odt_meta_thumbnail`, `pdf_mrc_substitute` und die Gegenproben beider (am Gegenstück verweigert der Bildkanal ohne Lesung, weil es kein Bild trägt). Seit Quick 261223-ocl startet jede Lesung drei Prozesse statt einem.
- **Die zwei neuen nachgestellten Läufe des Wächters unter Linux** (`python.yml`), wie die zwei vorhandenen.

**Woran ein Fehlschlag im Container zu erkennen wäre.** Im Schritt "Run the container tests" stehen `FAILED`-Zeilen mit einem der drei Testnamen und der Klasse in eckigen Klammern; die Zusammenfassung zählt 45 ausgewählte Fälle mehr als im letzten Lauf (dazu sieben aus Quick 261223-ocl).

| Grund in der Zeile | Bedeutung |
|---|---|
| `the zoo of this run carries no <Datei>` | kein Schritt hat die Datei gebaut |
| `is not in this image: sandbox.yml has to mount ci/ into sbx` | der Mount `/ci` oder `PII_CI` fehlt |
| `PII_ZOO is not set` | der Aufruf nennt den Zoo nicht |
| `open_findings.json is not readable ... or names no class` | die Befundliste fehlt im Mount oder ist leer |
| `does not name this class, so the case list of this module is stale` | die Liste nennt eine Klasse von `STAGE_A_FINDINGS` nicht mehr; dann ist auch der Fall rot, der die Listen hält |
| `AssertionError: <Klasse>` im Eintragsfall | ein Kanal der Klasse ist an der Datei des Laufs stumm oder verweigert, oder ein benannter Befund stimmt nicht mehr |
| `AssertionError: <Klasse>` im Gegenstück-Fall | ein Kanal der Klasse findet etwas im Gegenstück des Laufs: das Gegenstück trägt einen Wert, oder der Kanal meldet auf alles |
| `AssertionError: <Klasse>: [...]` im Befundfall | die Liste der Probleme nennt den Kanal: "finds everything, the reason is gone and the entry is due", "misses ... as well" oder "refused" |
| eine `SKIPPED`-Zeile mit "got empty parameter set" | eine Fallliste ist leer; der Fall, der die Listen hält, ist dann zugleich rot |

### Unbelegt, ausdrücklich

- Alles im Abschnitt darüber: es gibt keinen Containerlauf zu diesem Stand.
- Die fünf Fälle der qpdf-Klassen im Eintragstest.
- Ob die Gegenproben der Stufe-B-Klassen am Gegenstück von LibreOffice 26.8 dasselbe sagen wie an dem von 26.2.4.2.

### Tore des vierten Nachtrags

Alle Tore lokal aus `backend/`, die Ausgabe je in eine Datei geschrieben und der echte Exit-Code aus der Datei gelesen. Stand `a5acc92`, der letzte Commit, der Code ändert. Auf dem Zweig liegt daneben Quick 261223-ocl (die Sprachprüfung der Bild-OCR); die Zahlen der Vollsuite gelten für beide zusammen.

| Tor | Exit | Ergebnis |
|---|---|---|
| `uv run --frozen ruff check . ../ci ../scripts` | 0 | All checks passed |
| `uv run --frozen ruff format --check . ../ci ../scripts` | 0 | 265 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| dasselbe mit `--pythonplatform Linux` | 0 | 0 errors, 0 warnings, 0 informations |
| `uv run --frozen vulture` | 0 | kein Befund |
| `uv run --frozen python ../ci/zoo/check_manifest.py ../ci/zoo --strict` | 1 | `ZOO-MANIFEST entries=23 findings=0 open=6 strict=ja`, unverändert |
| `pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | **4431 passed, 84 skipped, 293 deselected, 0 failed** |
| `pytest -q -rs -p no:cacheprovider` | 0 | **4431 passed, 377 skipped, 0 failed** |

Zwei frühere Vollläufe dieser Sitzung, keiner ausgelassen: Stand `56cbf51` ohne Auswahl Exit 0, 4431 passed, 377 skipped; Stand `f6027ca` mit Auswahl Exit 0, 4431 passed, 84 skipped, 293 deselected, und ohne Auswahl Exit 0, 4431 passed, 377 skipped. Keiner der zwei bekannten Flackerer (`test_soffice_risks.py`, `test_ci_convert_corpus.py`) war in einem dieser Läufe rot.

**Die Abweichung vom Vergleichswert `1915678`** (ohne Auswahl 4374 passed, 369 skipped; mit Auswahl 4374 passed, 128 skipped, 241 deselected), der Anteil dieses Nachtrags:

- **9 bestanden mehr:** die acht Tests des Wächters und der Zähltest im Baum.
- **44 übersprungen weniger mit Auswahl:** 41 Fälle mit dem Grund "stage A is rebuilt in every run and this run has no PII_ZOO" (12 des Eintragstests, 26 des Gegenstück-Tests, 3 des Befundtests) und die drei Klassen der Stufe A mit benanntem Befund, die im Eintragstest mit einer Übergabe an den Befundtest übersprungen waren. Übrig sind drei, jeder mit Namen (Tabelle oben).
- **45 abgewählt mehr:** die 44 Containerfälle und der Fall, der die Listen hält. Ohne Auswahl tragen sie lokal "container only", die Zahl der Skips steigt dort also um 1.
- Der Rest der Abweichung gehört zu Quick 261223-ocl: 48 bestanden mehr, 7 Containerfälle. Zusammen 57 bestanden mehr; mit Auswahl 128 - 44 = 84 übersprungen und 241 + 45 + 7 = 293 abgewählt; ohne Auswahl 369 - 44 + 45 + 7 = 377 übersprungen.
- Kein Fall ist verschwunden: 4743 Fälle vorher, 4808 nachher, die Differenz sind die 65 neuen (10 dieses Nachtrags, 55 des Quick-Tasks). Die drei Tests zählen vorher wie nachher 60 Fälle.

### Was in den Baum kam

**Commits des vierten Nachtrags** (alle `street1983nk`, kein Trailer, nichts gepusht, Basis `1915678`):

1. `fe0aafe` `test(04-13)`: der Wächter zählt die drei Eintragstests mit, 44 ihrer 60 Fälle laufen nirgends (rot: 8 Fälle).
2. `e76627b` `test(04-13)`: die drei Eintragstests laufen für die Dateien der Stufe A im Container und können dort nicht still ausfallen.
3. `c9d34b1` `test(04-13)`: der Eintragsfall einer Befundklasse muss auf einer Datei ohne jeden Wert rot sein (rot: 1 Fall).
4. `56cbf51` `test(04-13)`: der Eintragsfall einer Befundklasse urteilt je Kanal und nicht über die Summe.
5. `f6027ca` `docs(04-13)`: dieser Nachtrag ohne den Abschnitt der Tore.

Geändert sind zwei Dateien unter `backend/tests/`: `test_zoo_class_proof.py` und `test_zoo_audit_runs.py`. In `backend/src/`, in `ci/` und in `.github/` hat dieser Nachtrag keine Zeile geändert (der Quick-Task daneben ändert `ci/zoo/proof.py`, `ci/zoo/build_mrc.py` und `backend/src/.../workers/index_ocr.py`).

### Self-Check des vierten Nachtrags

**PASSED**, gemessen:

- Die fünf Commits sind Vorfahren von HEAD, Autor und Committer je `street1983nk <k.cherif@outlook.de>`, keiner trägt einen Trailer, keiner löscht eine Datei.
- Unverändert gegenüber `1915678`: `ci/zoo/classes.json`, `ci/zoo/open_findings.json`, `.github/workflows/sandbox.yml`, `backend/pyproject.toml`, `backend/uv.lock`. `.planning/ROADMAP.md` ist nicht angefasst; `.planning/STATE.md` trägt nur die Zeile des Quick-Tasks.
- Nach jeder Mutation war der Baum sauber (`git diff --quiet`).
- Kein Docker-Aufruf, kein WSL. Jeder Aufruf von `soffice` und `tesseract` lief mit Zeitgrenze; zwei eigene Prozesse eines hängenden Laufs habe ich selbst beendet, kein fremder Prozess ist beendet worden.
- **Nichts ist gepusht.**

### Bestätigungslauf nach dem Nachtrag

Die Tore oben liefen am Stand `a5acc92`. Danach kamen nur noch Dateien unter `.planning/` dazu (der Abschnitt der Tore, die Zusammenfassung von Quick 261223-ocl, eine Zeile in `STATE.md`). Acht Testmodule lesen `.planning/`; sie sind für diesen Stand nachgefahren, ohne diesen letzten Abschnitt: `test_canary_hygiene.py`, `test_public_texts.py`, `test_zoo_manifest.py`, `test_eval_baseline.py`, `test_holdout_seal.py`, `test_ci_fetch_corpus.py`, `test_ci_soffice_cap.py`, `test_index_office_paths.py`: **251 passed, Exit 0**.

**Status nachgezogen (04-35, 25.12.2026):** Die Runde ist geliefert: Task 1 und Task 2 sind mit den Nachträgen vom 22. und 23.12.2026 erledigt (Z05 und P2 im Acrobat-Bruchstück eingefroren), und der Containerlauf, auf den dieser Plan wartete, ist Sandbox and network proof 51358712064 (S1 in 04-GATE.md); deshalb steht im Frontmatter seit 04-35 `status: complete` statt `partial`.
