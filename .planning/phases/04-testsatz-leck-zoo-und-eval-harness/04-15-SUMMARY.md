---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 15
subsystem: testing
tags: [leak-zoo, acrobat, redaktionsannotation, inkrementelles-speichern, revisionen, herstellungsprotokoll, offene-klasse]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-02: ci/zoo/classes.json als geschlossener Vertrag mit den Einträgen pdf_acrobat_sanitize (Z19) und pdf_acrobat_incremental (Z20), dazu ci/zoo/check_manifest.py mit dem strengen Modus"
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-07: ci/zoo/proof.py mit probe(), revisions(), first_revision() und den Kanälen pdf_raw_stream, pdf_text_two und pdf_revisions; dazu leaky_zoo_asserts() als AST-Tor"
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-11: die gemeinsame Ablage ci/zoo/files/ und die Gegenkontrolldatei stage_b_neutral.pdf samt dem Muster NEUTRAL_PINS und HELD_BACK_PINS für eingefrorene Dateien ohne Manifestschlüssel"
provides:
  - "ci/zoo/recipes/acrobat.md: Herstellungsprotokoll der Acrobat-Runde, jeder Handgriff für Z19 und Z20 einzeln mit eigenem Prüfschritt, Versionsfeld mit Build-Nummer als Pflicht, Nachbauverbot wörtlich, und ein Abschnitt mit dem gemessenen Vergleich zu den freien Werkzeugen"
  - "ci/zoo/manifest.acrobat.json: das vereinbarte Manifest-Bruchstück, bewusst leer, mit der Begründung warum leer die einzige wahrheitsgemäße Form ist"
  - "backend/tests/test_zoo_acrobat.py: 26 Fälle, 19 laufen heute und 7 überspringen mit genanntem Grund; darunter die Gegenkontrolle mit Positivkontrolle auf die Lesung und der Beleg, dass eine Revisionszahl von zwei nichts beweist"
  - "Der gemessene Befund, dass der PDF-Export von Word schon bei einem Speichern zwei %%EOF mit /Prev und /XRefStm trägt, womit das Prüfkriterium der Klasse Z20 geschärft ist"
  - "NACHTRAG 22.12.2026: ci/zoo/files/pdf_acrobat_sanitize.pdf (Z19, 8099 Byte), ci/zoo/files/acrobat_sanitized.pdf (Gegenkontrolle, 4221 Byte) und ci/zoo/files/pdf_acrobat_incremental.pdf (Z20, 352259 Byte), alle drei mit Acrobat Pro 26.003.22210 von Hand erzeugt und eingefroren"
  - "NACHTRAG: ci/zoo/manifest.acrobat.json mit beiden Eintraegen, sha256, Byte-Zahl und Herkunft; das Bruchstueck ist nicht mehr leer"
  - "NACHTRAG: ci/zoo/build_acrobat_base.py, Erzeuger der Ausgangsdateien aus rohen PDF-Bytes ohne jede Bibliothek, mit backend/tests/test_zoo_acrobat_base.py und 25 Faellen"
  - "NACHTRAG: drei Befunde fuer Phase 5, naemlich der Bearbeitername in jeder Annotation, die Groessenschwelle fuer das inkrementelle Speichern und die abschaltbare Warnung"
affects: [04-13, 04-18, 04-21, 04-22, 05]

# Actuals
actuals:
  tokens: 9012
  tasks: 1
  commits: 3
plan_head_before: ddebfc40e701ce52c9e7b2f5eaa66bacf28a6f23
plan_head_after: d8931113d7b3dfbc24cca67ce20a0bb3c12738d2

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Ein Plan, der auf eine Handaufgabe wartet, liefert trotzdem: Protokoll, leeres Bruchstück und Tests mit sichtbarem Grund stehen, bevor das Werkzeug da ist, und niemand wartet auf sie"
    - "Jeder übersprungene Fall trägt den Grund des Plans, auch eine leere Parametrisierung: pytest meldet sonst nur 'got empty parameter set' und das Tor von Plan 04-21 könnte nichts daraus lesen"
    - "Der Abschnitt eines Rezepts wird an seiner Überschrift verankert, nicht an der ersten Fundstelle des Schlüssels: eine Übersichtstabelle am Kopf liegt sonst vor dem Abschnitt und das Tor liest die falsche Stelle"
    - "Was über ein fehlendes Werkzeug nicht gemessen werden kann, bleibt als leere Zeile stehen; eine Zeile aus der Herstellerdokumentation wäre eine Behauptung ohne Beleg"

key-files:
  created:
    - ci/zoo/recipes/acrobat.md
    - ci/zoo/manifest.acrobat.json
    - backend/tests/test_zoo_acrobat.py
  modified: []

key-decisions:
  - "Das Manifest-Bruchstück wird angelegt und bleibt leer. Ein Eintrag der Stufe B braucht nach ci/zoo/check_manifest.py zwingend sha256, eine Byte-Zahl und die Datei im Baum; ein Platzhaltereintrag wäre also entweder ein Befund oder eine erfundene Prüfsumme. Gemessen: ohne --strict meldet der Prüfer 0 Befunde, mit --strict nennt er beide Klassen einzeln als offen"
  - "Die Gegenkontrolle läuft gegen stage_b_neutral.pdf aus der Word-Runde, und diese Grenze steht ausdrücklich im Rezept: die Datei belegt, dass die Kanäle in einer Datei ohne die Klasse nichts finden, und sie belegt nicht, dass Acrobat eine saubere Datei schreibt. Die stärkere Gegenkontrolle entsteht erst in der Runde selbst als bereinigte Zweitfassung"
  - "Das Rezept nennt den Pin, den die bereinigte Zweitfassung später braucht (HELD_BACK_PINS in backend/tests/test_zoo_stage_b.py), und ein Test hält diese drei Wörter fest. Ohne diesen Pin färbt das Korpustor rot, denn es liest seine Ausnahmen allein aus diesem einen Modul"
  - "Kein Nachbau mit einem freien Werkzeug, auch nicht als Platzhalter (T-04-41). Was Acrobats Bereinigung entfernt, steht nicht im Rezept, weil es nicht gemessen ist"

patterns-established:
  - "Messzeile des Vergleichs: je Werkzeug die Zahl der %%EOF, die Positionen, die Zahl der startxref und das Vorhandensein von /Prev, gemessen an der Datei und nicht aus der Dokumentation gelesen"
  - "Ein übersprungener Fall, der auf zwei Pläne wartet, nennt beide Gründe in einer Zeile statt nur den eigenen"

# Nichts abgehakt: LEAK-04 tragen die Geschwisterpläne 04-10, 04-11, 04-13 und
# 04-15 gemeinsam, und dieser Plan ist nicht fertig. Die Runde selbst ist offen.
requirements-completed: []

# Metrics
duration: ~20min
completed: 2026-12-22
status: complete
---

# Phase 4 Plan 15: Acrobat-Runde Summary

**Das Herstellungsprotokoll, das leere Manifest-Bruchstück und die Tests der beiden Acrobat-Klassen stehen und blockieren niemanden; die Runde selbst bleibt offen, weil Acrobat auf diesem Rechner nachweislich nicht installiert ist.**

## Performance

- **Duration:** ~20 min
- **Started:** 2026-12-22T00:06:16Z
- **Completed:** 2026-12-22T00:24:40Z
- **Tasks:** 1 von 3 fertig (Aufgabe 3), 2 an ihrem Kontrollpunkt angehalten
- **Files modified:** 3 neu, 0 geändert

## Stand des Plans: angehalten, nicht fertig

Dieser Plan ist **nicht abgeschlossen**. Aufgabe 1 und Aufgabe 2 sind Kontrollpunkte
mit `gate="blocking"`, die eine Handlung des Owners verlangen, und die Vorbedingung
beider ist gemessen nicht erfüllt:

| Prüfung am 22.12.2026 | Ergebnis |
|---|---|
| `C:\Program Files\Adobe` | nicht vorhanden |
| `C:\Program Files (x86)\Adobe` | nicht vorhanden |
| `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths` nach `Acrobat` | kein Eintrag |

Acrobat ist also nicht da, und Claude kann es weder kaufen noch lizenzieren. Was der
Plan für genau diesen Fall vorsieht, ist vollständig geliefert: das Protokoll steht,
das Bruchstück steht, die Tests stehen und überspringen mit sichtbarem Grund. Das
Erfolgskriterium des Plans ("die Acrobat-Klassen liegen mit Protokoll vor, oder ihr
Fehlen ist entschieden und als Befund festgehalten") ist in seinem zweiten Zweig
**noch nicht** erfüllt, weil der ausdrückliche Entscheid "wird nicht beschafft"
nicht vorliegt. Der Befund ist festgehalten, der Entscheid fehlt.

### Was der Owner entscheiden muss

1. **Acrobat beschaffen** und Version und Build melden (Hilfe, dann Info zu Adobe
   Acrobat, vollständig, mit Build-Nummer). Danach führt Claude durch die Runde nach
   dem Protokoll.
2. **Oder ausdrücklich "wird nicht beschafft"** mit Datum. Dann gehen beide Klassen als
   Befund in das Register von Plan 04-21, und es wird nichts nachgebaut.

## Die Frage aus der Übergabe, gemessen beantwortet

**Braucht dieser Plan die sieben fehlenden Stufe-B-Klassen aus 04-11? Nein.**

Der Frontmatter nennt 04-11 als Abhängigkeit, und der Plan sagt selbst warum: wegen
der gemeinsamen Ablage unter `ci/zoo/files/`. Nachgesehen statt angenommen: 04-15
erzeugt mit `pdf_acrobat_sanitize` und `pdf_acrobat_incremental` zwei reine
PDF-Klassen, beide mit `tool: "Adobe Acrobat"` in der Klassentabelle, und keine davon
baut auf einer der sieben nicht gespeicherten DOCX-Klassen auf. Gebraucht wird aus
04-11 nur das Verzeichnis `ci/zoo/files/` samt `stage_b_neutral.pdf`, und beides liegt
vor. Die sieben offenen Word-Klassen haben diesen Plan an keiner Stelle aufgehalten.

**Und fra.traineddata?** Betrifft diesen Plan nicht. Die 20 französischen
Scan-Dokumente gehören zu Plan 04-12 beziehungsweise dem Korpusbau; die Acrobat-Runde
kennt keine Scan-Dokumente und keine OCR, ihre Kanäle sind Rohstrom, zwei
Textextraktoren und die Revisionszählung. Nichts wurde hier umgangen.

## Accomplishments

- **Das Herstellungsprotokoll steht vollständig** (`ci/zoo/recipes/acrobat.md`, 235
  Zeilen): je Klasse jeder Handgriff in Reihenfolge, und je Handgriff ein eigener
  Prüfschritt, der sagt, was danach gemessen wird. Dazu die Pflichttabelle für
  Version, Build, Betriebssystem und Datum, das Nachbauverbot wörtlich mit T-04-41,
  die Markerhygiene und eine Liste dessen, was nach der Runde zu tun ist.
- **Das Manifest-Bruchstück steht und ist ehrlich leer.** Gemessen:
  `python ci/zoo/check_manifest.py ci/zoo` meldet `entries=24 findings=0 open=5`, Exit
  0; mit `--strict` nennt es `pdf_acrobat_sanitize (Z19, stage B, plan 04-15)` und
  `pdf_acrobat_incremental (Z20, stage B, plan 04-15)` einzeln als offen und endet mit
  Exit 1. Genau so soll das Phasentor in 04-21 sie finden.
- **26 Testfälle, 19 davon laufen heute.** Keiner der sieben übersprungenen Fälle
  schweigt: jeder nennt "Acrobat-Runde noch nicht gelaufen (Plan 04-15, Owner-Aufgabe)",
  und der Fall um die Messseite nennt zusätzlich den zweiten Blocker.
- **Eine Planannahme ist beim Messen gefallen und wurde zurückgezogen** (siehe unten:
  die Revisionszahl allein belegt nichts).

## Task Commits

1. **Aufgabe 1, Claude-Anteil: Protokollvorlage** `95f2fd1` (docs). Der Kontrollpunkt
   selbst (Beschaffung) bleibt offen.
2. **Aufgabe 2, Claude-Anteil: Manifest-Bruchstück** `69f9ef8` (feat). Der
   Kontrollpunkt selbst (Herstellungsrunde von Hand) bleibt offen.
3. **Aufgabe 3: Tests und Befund gegenüber den freien Werkzeugen** `d893111` (test).
   Vollständig fertig.

## Gemessen, nicht behauptet

### Die Tore dieses Laufs

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q -rs tests/test_zoo_acrobat.py` | 19 passed, 7 skipped, jeder Grund sichtbar |
| Vollsuite `uv run pytest -q -rs` ohne jede Abwahl | 3940 passed, 303 skipped, 0 failed, Exit 0, 272,89 s |
| `uv run ruff check --no-cache . ../ci` | All checks passed |
| `uv run ruff format --check --no-cache . ../ci` | 248 files already formatted |
| `pyright` (basic, `PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, 0 warnings, 0 informations |
| `uv run vulture` | keine Meldung, Exit 0 |
| `python ci/zoo/check_manifest.py ci/zoo` | `entries=24 findings=0 open=5 strict=nein`, Exit 0 |
| `python ci/zoo/check_manifest.py ci/zoo --strict` | beide Acrobat-Klassen namentlich offen, Exit 1 |

### Der Vergleich zu den freien Werkzeugen

Alles an der Datei gemessen, am 22.12.2026, auf diesem Rechner:

| Befund | Messung |
|---|---|
| Der PDF-Export von Word schreibt schon bei **einem** Speichern zwei `%%EOF` | `stage_b_neutral.pdf`, 27425 Byte: `%%EOF` an Position 27239 und 27420, zwei `startxref`, ein `/Prev`, ein `/XRefStm`. Dasselbe Bild bei `pdf_structtree.pdf` (33872 und 34053) und `pdf_named_dests.pdf` (17980 und 18161) |
| Der PDF-Export von LibreOffice schreibt **eine** Revision | dieselbe `stage_b_neutral.docx`, mit LibreOffice 26.2.4.2 nach PDF ausgegeben, 18138 Byte: ein `%%EOF` an Position 18132, ein `startxref`, kein `/Prev` |
| Ein vollständiger Neuschrieb entfernt die zweite Revision restlos | eine von Hand gebaute Datei mit zwei Revisionen, 1063 Byte, Marke in der ersten Revision, nach `pypdf.PdfWriter(clone_from=...)`: 732 Byte, eine Revision, die Marke auch in der Rohsuche nicht mehr auffindbar |
| qpdf steht auf diesem Rechner nicht zur Verfügung | `shutil.which("qpdf")` ist `None`; qpdf läuft nur im Container (Debian trixie 12.2.0) |
| Die Gegenkontrolle wird wirklich gelesen | `stage_b_neutral.pdf` liefert die Textmarke `ZOONEUTRALSTAGEB` über `pdf_raw_stream`, und die Kanäle beider Acrobat-Klassen finden in derselben Datei nichts, ohne zu verweigern |

### Was über Acrobat NICHT gemessen ist

Was Acrobats Bereinigungslauf entfernt und was er stehen lässt, ist nicht gemessen und
steht deshalb nirgends. Diese Zeile bleibt leer, bis Schritt 5 von Z19 gelaufen ist, und
sie bleibt lieber leer als aus der Herstellerdokumentation gefüllt. Gleiches gilt für
die Frage, ob Acrobats einfaches Speichern tatsächlich inkrementell schreibt: das ist
die Annahme, die Schritt 3 von Z20 prüfen soll, und sie ist bis dahin unbelegt.

## Eine Planannahme ist gefallen

**Der Plan sagt zu Z20: "die zweite Revision trägt den alten Stand".** Als Erklärung
ist das richtig, als Prüfkriterium ist es zu schwach, und die Messung zeigt warum: ein
ganz gewöhnlicher Word-Export trägt bereits zwei `%%EOF`, ein `/Prev` und ein
`/XRefStm`, weil Word eine Hybrid-Querverweistabelle schreibt. Jede der drei
eingefrorenen Word-PDF im Zoo sieht strukturell aus wie ein inkrementelles Update. Eine
Revisionszahl von zwei ist dort der Normalzustand einer einmal gespeicherten Datei und
kein Befund.

Der Beleg der Klasse ist deshalb nicht "zwei Revisionen", sondern "der Wert steht in der
**ersten** Revision". Genau so urteilt `pdf_revisions` auch, und beide Richtungen sind
belegt: in `stage_b_neutral.pdf` läuft der Kanal durch, verweigert nichts und findet
nichts; in einem Byte-Abbild mit zwei Revisionen findet er die Marke in der ersten und
nicht in der zweiten; in einem Abbild mit einer Revision tritt er mit genanntem Grund
zur Seite. Das Prüfkriterium steht jetzt als Schritt 3 im Rezept und als Test im Modul.

## Zweiter Blocker, der einem anderen Plan gehört

`ci/eval/e2_scan.py` gibt es nicht. Das Verzeichnis `ci/eval/` trägt heute `holdout.py`,
`match.py`, `metrics.py` und `report.py`, und die Messseite kommt aus Plan 04-13, der
noch kein SUMMARY hat.

**Das ist eine Lücke im Frontmatter dieses Plans.** `depends_on` nennt `[04-02, 04-07,
04-11]`, aber Aufgabe 3 verlangt wörtlich, dass die inkrementell gespeicherte Fassung
"von `e2_scan` als Leck beurteilt" wird. Dafür braucht 04-15 auch 04-13. Der Fall ist
geschrieben und überspringt mit beiden Gründen in einer Zeile, statt nur den eigenen zu
nennen; so fällt beim nächsten Lauf auf, welcher der beiden Blocker zuerst fällt.

## Files Created/Modified

- `ci/zoo/recipes/acrobat.md` (neu, 235 Zeilen) Herstellungsprotokoll: gemessener
  Stand, Pflichtangaben je Datei, Handgriffe und Prüfschritte für Z19 und Z20,
  Gegenkontrolle samt ihrer Grenze, Markerhygiene, der gemessene Vergleich zu den freien
  Werkzeugen und die Nacharbeiten nach der Runde.
- `ci/zoo/manifest.acrobat.json` (neu, 18 Zeilen) das vereinbarte Bruchstück, `entries`
  leer, mit einer Begründung im `note`, warum leer die einzige wahrheitsgemäße Form ist.
- `backend/tests/test_zoo_acrobat.py` (neu, 488 Zeilen) 26 Fälle: die Aussagen der
  Klassentabelle über diese Runde, die Form des Bruchstücks, die Worttore über das
  Rezept, die Gegenkontrolle mit Positivkontrolle, die drei Richtungen des
  Revisionskanals, die sechs offenen Fälle der Runde und die Hygiene des Moduls selbst
  (kein Marker im Klartext, AST-Tor von 04-07).

## Decisions Made

Siehe `key-decisions` im Frontmatter. Der tragende Entscheid: das Bruchstück wird
angelegt und bleibt leer, statt einen Platzhaltereintrag zu tragen. Der Prüfer verlangt
für die Stufe B zwingend sha256, Byte-Zahl und die Datei im Baum; ein Platzhalter wäre
also entweder ein Befund oder eine erfundene Prüfsumme, und eine erfundene Prüfsumme
wäre genau der Repudiation-Fall T-04-40.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - fehlende kritische Funktion] Eine leere Parametrisierung überspringt ohne Grund**

- **Found during:** Aufgabe 3
- **Issue:** Die beiden über `entry_keys()` parametrisierten Fälle hatten heute keine
  Einträge und wurden von pytest als "got empty parameter set for (key)" gemeldet. Der
  Plan verlangt aber, dass **jeder** Fall mit einem sichtbaren Grund überspringt, und
  das Tor von Plan 04-21 soll den Grund lesen können. Dieselbe Stelle in
  `test_zoo_stage_b.py` hat dieses Loch ebenfalls.
- **Fix:** `entry_params()` eingeführt: ohne Eintrag genau ein Fall mit
  `pytest.mark.skip(reason=OPEN_REASON)`. Gemessen vorher drei nichtssagende Zeilen,
  nachher sieben Zeilen, die alle den Plan und die Owner-Aufgabe nennen.
- **Files modified:** `backend/tests/test_zoo_acrobat.py`
- **Verification:** `uv run pytest -q -rs tests/test_zoo_acrobat.py`, jede der sieben
  SKIPPED-Zeilen trägt jetzt den Grund.
- **Committed in:** `d893111`

**2. [Rule 1 - Fehler] Das Worttor las den falschen Abschnitt des Rezepts**

- **Found during:** Aufgabe 3
- **Issue:** Der Abschnittshelfer war aus `test_zoo_stage_b.py` übernommen und verankert
  an der **ersten** Fundstelle des Klassenschlüssels. In `acrobat.md` steht der
  Schlüssel zuerst in der Übersichtstabelle am Kopf, also lieferte der Helfer die
  Tabellenzeilen statt des Abschnitts, und das Tor über "Grenze" und "04-21" meldete
  beide Klassen blind, obwohl beide Wörter an der richtigen Stelle stehen. Das Tor war
  damit rot und hätte, umgekehrt gebaut, auch stumm grün sein können.
- **Fix:** Der Helfer verankert jetzt an der Überschrift, die den Schlüssel trägt, und
  gibt deren Rumpf zurück. Der Grund steht als Kommentar am Helfer, damit die nächste
  Übernahme aus `stage_b.md` nicht in dieselbe Falle läuft.
- **Files modified:** `backend/tests/test_zoo_acrobat.py`
- **Verification:** Beide Abschnitte per Messung gegengelesen (Z19 3216 Zeichen Rumpf,
  Z20 2576 Zeichen, beide mit "Grenze"), danach das Tor grün; dazu eine Positivkontrolle
  im Test selbst, die mit einem erfundenen Wort gegenprüft, dass die Suche überhaupt
  unterscheidet.
- **Committed in:** `d893111`

---

**Total deviations:** 2 auto-fixed (1x Rule 2, 1x Rule 1)
**Impact on plan:** Beide betreffen nur die Tests dieses Plans und schärfen genau das,
was der Plan verlangt (sichtbarer Grund, nicht stummes Überspringen). Kein
Umfangszuwachs.

## Issues Encountered

- **Das AST-Tor von 04-07 hat den ersten Entwurf des Testmoduls zu Recht rot gefärbt.**
  Drei Asserts riefen `classes()` direkt in der Zusicherung auf, was das Tor verbietet,
  weil ein Fehlschlag damit Markerwerte in ein öffentliches Joblog schreiben könnte.
  Umgebaut auf das Hausmuster (Eintrag vorher in eine Variable, Assert nur auf diese).
  Das Tor hat also nicht theoretisch gewirkt, sondern an diesem Lauf.
- **Eine Positivkontrolle verglich sortiert gegen unsortiert** und war deshalb falsch rot.
  Behoben, bevor etwas eingecheckt wurde; aufgeführt, weil es zeigt, dass die
  Gegenkontrollen wirklich gelaufen sind und nicht nur dastehen.
- **`soffice --version` kehrt auf diesem Rechner nicht zurück** (nach 120 s mit
  Zeitgrenze beendet). Die Version wurde stattdessen aus der ProductVersion von
  `soffice.exe` gelesen: 26.2.4.2, was mit der Angabe der RESEARCH.md übereinstimmt. Die
  Umwandlung selbst lief mit eigenem Benutzerprofil und Zeitgrenze sauber durch.

## Known Stubs

Keine. Die beiden offenen Klassen sind keine Platzhalter im Code: es gibt keinen Eintrag,
keine Datei und keine Zusicherung, die so tut, als gäbe es sie. Jeder betroffene
Testfall überspringt mit genanntem Grund, und `check_manifest.py --strict` nennt beide
Klassen namentlich als offen.

## Threat Flags

Keine neuen. Die beiden Bedrohungen des Plans sind adressiert, soweit es ohne die Runde
geht:

| Bedrohung | Stand |
|---|---|
| T-04-40 (Acrobat-Datei ohne nachvollziehbare Herstellung) | Das Protokoll steht mit Pflichtangaben je Datei und einem Prüfschritt je Handgriff; ein Test hält fest, dass jeder künftige Eintrag Werkzeug, Version, System, Tag und Rezept nennt |
| T-04-41 (freie Nachbildung wird als Acrobat-Beleg geführt) | Das Verbot steht wörtlich im Rezept, und ein Test hält die Wörter "Kein Nachbau" und "T-04-41" dort fest |

## Next Phase Readiness

- **Für Plan 04-21 (Vollständigkeitstor):** Beide Klassen sind sauber als offen
  ausgewiesen, mit Namen, Klasse, Stufe und Plan, und die Begründung steht an drei
  Stellen (Rezept, Bruchstück, Testgründe). Das Tor kann sie unverändert übernehmen;
  es braucht nur noch den Owner-Entscheid dazu.
- **Für Plan 04-13:** Die Positivkontrolle P2 kann sich auf diese Klasse heute **nicht**
  stützen. Wenn JSignPdf dort anhängt, braucht 04-13 sie auch nicht; wenn nicht, bleibt
  P2 bis zur Acrobat-Runde offen, so wie 04-13 es selbst vorsieht.
- **Für Phase 5:** Der gemessene Befund zur Revisionszahl gehört in den Prüfer: wer
  über Altrevisionen urteilt, darf nicht die Zahl der `%%EOF` zählen, sondern muss die
  erste Revision rekonstruieren und darin suchen. Sonst meldet jede Word-PDF ein Leck.
- **Offen und wichtig:** NICHT GEPUSHT. Drei lokale Commits auf dem Arbeitszweig, die
  Push-Freigabe des Owners steht aus.

## Self-Check: PASSED

- `ci/zoo/recipes/acrobat.md`, `ci/zoo/manifest.acrobat.json`,
  `backend/tests/test_zoo_acrobat.py` und diese Datei liegen im Baum.
- `95f2fd1`, `69f9ef8` und `d893111` sind Vorfahren von HEAD
  (`git merge-base --is-ancestor`).
- Gemessene Commit-Zahl dieses Plans: `git rev-list --count ddebfc4..d893111` ergibt 3.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-22 (Plan angehalten an Aufgabe 1 und 2, Owner-Handlung nötig)*

## Nachtrag vom 22.12.2026: die Handrunde ist gelaufen

### Was entstanden ist

Die Handrunde ist am 22.12.2026 gelaufen, nachdem der Owner Acrobat Pro beschafft hat.
Beide Klassen liegen eingefroren im Baum, das Vollstaendigkeitstor ueberspringt keinen
Fall mehr, und `backend/tests/test_zoo_acrobat.py` geht mit 28 Faellen durch.

| Datei | Byte | Revisionen | Kanaele |
|---|---|---|---|
| `pdf_acrobat_sanitize.pdf` | 8099 | 2 | `pdf_raw_stream` und `pdf_text_two` finden den Wert |
| `acrobat_sanitized.pdf` | 4221 | 2 | keiner findet etwas |
| `pdf_acrobat_incremental.pdf` | 352259 | 2 | `pdf_revisions` findet den Wert in der ersten Revision (347808 Byte), `pdf_raw_stream` ebenfalls |

### Was anders lief als geplant

**Die Ausgangsdatei kommt aus keinem Buero-Programm.** Das Rezept nannte Word oder
LibreOffice. Gemessen geht beides nicht: LibreOffice schreibt den Flaechentext als
Glyphennummern einer Schriftteilmenge, mit Carlito wie mit auf Helvetica umgestellter
Schrift, und eine Rohsuche erreicht einen Marker darin nie. Die zwei vorhandenen
Word-PDF im Baum bestehen `pdf_raw_stream` nur, weil ihre Marker in einer Ueberschrift,
einem Zielnamen und einem Alternativtext stehen, also literal im Objektbereich. Beide
Acrobat-Klassen verlangen den Kanal aber auf gezeichneten Text.

Der Owner hat am 22.12.2026 den sorgfaeltigen Weg gewaehlt: rohe PDF-Bytes mit einer
der vierzehn Standardschriften, referenziert statt eingebettet, ohne jede Bibliothek.
Eine Ausgangsdatei aus PyMuPDF waere billiger gewesen, traegt aber das Muster der
Umsetzung in die Gegenprobe. Verworfen wurde auch, den Rohstromkanal aus der
geschlossenen Klassentabelle zu streichen.

**Die Grenze dieser Loesung, benannt statt verschwiegen:** Eine referenzierte
Standardschrift ist selbst untypisch. Echte Behoerdenexporte betten ein, und deshalb
findet eine Rohsuche in ihnen keinen gezeichneten Text. Z19 ist damit nur an einer
Datei belegbar, die in diesem einen Punkt unueblich ist. Der Pruefer der Phase 5 darf
sich auf den Rohstromkanal bei gezeichnetem Text nicht verlassen.

### Drei Befunde, die keiner vorher kannte

**1. Acrobat schreibt den Bearbeiternamen in jede Annotation.** Die erste Fassung von
Z19 trug `/T([Klarname des Owners])` in der Redaktionsannotation, den Klarnamen des Owners, in
einer Datei, die in ein oeffentliches Repository gehen sollte. Die Voreinstellung unter
Identitaet half nicht: Acrobat nimmt den Namen aus dem angemeldeten Konto, und eine
geaenderte Einstellung wirkt ohnehin nur auf neue Anmerkungen. Geaendert wurde er an
der Annotation selbst. Beide eingefrorenen Dateien tragen jetzt ausschliesslich
`Sachbearbeitung Fachbereich 3`, ueber alle Revisionen geprueft.
Name am 26.12.2026 durch den Platzhalter ersetzt (Plan 04-41, B1).

Fuer eine Behoerde heisst das: Wer eine Datei mit Markierungen oder Kommentaren
herausgibt, verraet, wer sie bearbeitet hat, auch wenn der Inhalt sauber ist. Der
Pruefer der Phase 5 muss Annotationsfelder als eigene Quelle personenbezogener Daten
behandeln, nicht nur Seitentext, Metadaten und Altrevisionen.

**2. Z20 entsteht erst ab einer gewissen Dateigroesse.** Acrobat waehlt zwischen
vollstaendigem Neuschrieb und Anhaengen nach der Groesse:

| Datei beim Speichern mit Strg+S | Ergebnis |
|---|---|
| 6136 Byte | vollstaendig neu geschrieben, 1 Revision |
| 347130 Byte | angehaengt, 2 Revisionen, erste ist das komplette Original |

Der Lauf mit 6 KB wurde mit abgeschalteter Option "Speichern unter optimiert fuer
schnelle Webanzeige" wiederholt und kam genauso heraus. Die Schwelle selbst ist nicht
gemessen; sie einzugrenzen kostete je Versuch eine Handrunde. Die Ausgangsdatei von Z20
traegt deshalb 122 Seiten.

Das ist der wichtigste Befund der Runde. Ein Testkorpus aus kleinen Dateien haette ein
Acrobat gezeigt, das harmlos aussieht, und die bekannteste Behoerden-Leckklasse
ueberhaupt waere nie aufgetreten.

**3. Acrobats Warnung ist abschaltbar.** Beim Ueberdecken mit einem schwarzen Rechteck
warnt Acrobat, dass ein Balken den Inhalt nicht loescht, mit einem Haken "Nicht mehr
anzeigen". In den Voreinstellungen steht zudem "Ueberlappende Inhalte beim Bereinigen
eines Dokuments nicht entfernen". Ein Hinweis, den man wegklicken kann, ist keine
Zusicherung; unsere App misst nach.

### Zwei Tore, die eine benannte Ausnahme bekommen haben

Die Z20-Datei ist 352259 Byte gross und damit ueber der Grenze von 200 kB je Datei. Die
Groesse ist die Bedingung der Klasse, nicht Nachlaessigkeit, und kleiner geht nicht ohne
eine weitere Handrunde gegen eine ungemessene Schwelle. Owner-Freigabe am 22.12.2026.
Beide Tore, `test_ci_corpus_budget.py` und `test_zoo_stage_b.py`, nennen genau diese
eine Datei mit einer eigenen Obergrenze, wiegen sie weiterhin, und je ein neuer Test
haelt fest, dass die Ausnahme benannt bleibt, wirklich gebraucht wird, fuer niemanden
sonst gilt und ueber ihrer eigenen Decke wieder rot wird. Der Gesamtbestand liegt mit
624 kB unveraendert unter 2 MB.

### Stand der Tore

Vollsuite 4160 passed, 286 skipped, 0 failed. ruff, ruff format, pyright und vulture
gruen. `check_manifest.py --strict` meldet 26 Eintraege, 0 Befunde, 3 offene Klassen:
`pdf_signature` (Z05), `pdf_incremental` (P2) und `docx_cropped_image` (Z07).

### Was als Naechstes moeglich waere

Z05 und P2 warten seit dem 17.12. auf ein Signierwerkzeug. Eine digitale Unterschrift
haengt laut PDF-Format zwingend eine Revision an, eine mit Acrobat signierte Datei waere
also beide Klassen auf einmal. Das Probe-Abo laeuft bis zum 29.12.2026. Entscheid beim
Owner.

**Status nachgezogen (04-35, 25.12.2026):** Die Acrobat-Runde ist geliefert: die Handrunde lief am 22.12.2026, Z19 und Z20 liegen eingefroren im Acrobat-Bruchstück (`ci/zoo/manifest.acrobat.json`, 04-GATE.md Abschnitt 1), Z05 und P2 kamen mit den Nachträgen von 04-13 am 22. und 23.12.2026 dazu; deshalb steht im Frontmatter seit 04-35 `status: complete` statt `blocked`.
