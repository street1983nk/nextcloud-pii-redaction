---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 07
subsystem: testing
tags: [leak-zoo, proof-channels, pypdf, pdfminer, ocr, ast-gate, tdd]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-01: pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6 in der dev-Gruppe; 04-02: ci/zoo/classes.json und backend/tests/zoo_markers.py"
  - phase: 03-positionsindex-und-dokumentmodell
    provides: "ci/make_index_fixtures.py: Roh-PDF-Bausteine, ZIP-Packer, PNG-Schreiber und die im Container gemessene Strichschrift"
provides:
  - "ci/zoo/proof.py: probe(entry, blob) ueber alle sieben Nachweiskanaele, datengetrieben aus der Klassentabelle"
  - "CHANNELS: zip_member_raw, odf_content_raw, pdf_raw_stream, pdf_structure, pdf_text_two, pdf_revisions, embedded_image_ocr"
  - "Oeffentliche Helfer fuer die Erzeugerplaene: images(), revisions(), first_revision(), raw_hit(), normalise(), libqpdf_echo_only()"
  - "backend/tests/test_zoo_class_proof.py: Treffertest und Gegenkontrolle je Kanal, dazu ein Test je Manifesteintrag"
  - "backend/tests/test_zoo_independence.py: AST-Tor gegen pymupdf, pikepdf und jeden Produktimport in ci/zoo, ci/eval, ci/corpus, ci/annotate und der Zoo-Pruefstrecke"
affects: [04-10, 04-11, 04-13, 04-14, 04-15, 04-18, 04-21, 05-18]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Der Kanal kennt keine Klasse: probe() liest Kanaele, Fundorte, Marker und Erzeugerwerkzeug aus dem uebergebenen Eintrag"
    - "Ein Kanal, der nicht laufen kann, verweigert das Urteil (refused) statt 'kein Marker' zu melden"
    - "Fundorte und Flags statt Werte: found nennt Fundorte, where nennt Kanal und Stelle, nie einen Kanarienwert"
    - "Pruefgrenzen des intake im Zoo ausgeschrieben, weil kein Modul unter ci/ das Produkt importieren darf; der Test haelt beide Zahlen ueber den Quelltext gleich"
    - "Parametrisierung ueber die Tabelle faellt im Testimage auf eine leere Liste zurueck, weil pytest jedes Modul vor -m importiert"

key-files:
  created:
    - ci/zoo/proof.py
    - backend/tests/test_zoo_class_proof.py
    - backend/tests/test_zoo_independence.py
  modified: []

key-decisions:
  - "probe() bekommt den ganzen Manifesteintrag, nicht einen einzelnen Kanal: ein Kanal nennt nur seine slots, waehrend Markerwerte, Erzeugerwerkzeug und die Liste aller Kanaele im Eintrag stehen, und die Regel aus Fallgrube 1 laesst sich nur an der ganzen Liste beurteilen"
  - "Vierte Flagge fuzzy neben split_runs, decrypted und extractor_mismatch: ein Treffer, den nur der unscharfe Abgleich bringt, wird als solcher gemeldet statt als gewoehnlicher Treffer (Fallgrube 9)"
  - "Die Rohsuche kennt fuenf Bytegestalten je Marker (utf-8, utf-16-be, utf-16-le, Hex gross und klein), weil PDF-Textstrings und Hexstrings dieselbe Zeichenkette anders tragen"
  - "Tiefe 3 fuer eingebettete Container ist eine Zoo-Grenze, keine Produktgrenze: das intake oeffnet verschachtelte Archive gar nicht (ZIP_MAX_DEPTH 0), der Diagramm-Cache von Z12 versteckt seinen zweiten Marker aber genau dort"
  - "Die Bildextraktion schreibt FlateDecode-Raster mit zlib und struct selbst als PNG, ohne Bildbibliothek und ohne die Seite zu rendern"

patterns-established:
  - "Jeder Kanaltest hat eine Positivkontrolle und eine Gegenkontrolle am Gegenstueck derselben Bauart; die Gegenkontrolle belegt zusaetzlich, dass das Gegenstueck wirklich gebaut ist und wirklich einen eigenen Kanarienwert traegt"
  - "Eine Kanalpruefung nennt in where den Kanal und die Stelle, damit ein Leser nachsehen kann, ohne dass der Wert im Protokoll steht"

requirements-completed: [LEAK-04]

# Metrics
duration: 3h10min
completed: 2026-12-18
---

# Phase 4 Plan 07: Nachweiskanaele des Leck-Zoos Summary

**Die sieben Kanaele stehen, ueber die jede Zoo-Datei ihre Klasse beweist: gemessen gegen selbst gebaute Dateien, jeder mit Positivkontrolle und Gegenkontrolle, keiner auf die Bibliothek gestuetzt, die spaeter schwaerzt, und keiner mit einer Klassenliste im Code.**

## Performance

- **Duration:** rund 3 Stunden 10 Minuten
- **Tasks:** 1 Feature mit RED/GREEN-Runde (der Plan ist `type: tdd`)
- **Files created:** 3, keine geaendert
- **Neue Tests:** 42 laufende plus 55 uebersprungene Eintragstests plus 2 Containerfaelle

## Accomplishments

- **`ci/zoo/proof.py`** (797 Zeilen): `probe(entry, blob)` faehrt jeden Kanal eines Eintrags der Tabelle gegen eine Datei und antwortet mit `found` (Fundorte), `where` (Kanal und Stelle je Fundort), `flags`, `missing` und `refused`. Die sieben Kanaele:

| Kanal | Was er wirklich tut |
|---|---|
| `zip_member_raw` | Rohsuche in den genannten ZIP-Teilen, rekursiv in die genannten eingebetteten Container (Tiefe hoechstens 3, Mitgliedsgroesse und Gesamtumfang nach den Grenzen des intake, Zip-Slip-Pruefung je Name) |
| `odf_content_raw` | Rohsuche in content.xml, styles.xml und meta.xml, zusaetzlich in jedem Teil, den der Eintrag nennt |
| `pdf_raw_stream` | Bytedurchgang ueber die Rohdatei und ueber jeden mit zlib entpackten Strom, Objektstroeme eingeschlossen; bei `/Encrypt` zuerst Entschluesselung mit leerem Benutzerkennwort, gemeldet als Flagge `decrypted` |
| `pdf_structure` | pypdf: `/Alt` des Strukturbaums (`struct_alt`), `/ActualText`, `/T`, `/E` (`struct_text`), Seitenlabel-Praefixe (`page_labels`), Namensbaum und Ziele (`names_dests`) |
| `pdf_text_two` | pypdf und pdfminer.six je fuer sich; ein Treffer genuegt, eine Abweichung wird als `extractor_mismatch` gemeldet, `fuzzy: true` nimmt zusaetzlich den unscharfen Abgleich mit rapidfuzz |
| `pdf_revisions` | `%%EOF` zaehlen und den Stand bis zum ersten `%%EOF` rein byteweise wiederherstellen, ohne jeden Parser |
| `embedded_image_ocr` | Bildobjekt roh aus der Datei ziehen (ZIP-Mitglied, oder Bild-XObject aus den PDF-Bytes: DCTDecode als jpg weitergereicht, FlateDecode selbst als PNG geschrieben), dann Tesseract-CLI darauf; die Seite wird nie gerendert |

- **Fallgrube 1 als Code, nicht als Kommentar:** `libqpdf_echo_only()` erkennt einen Eintrag, dessen Erzeugerwerkzeug qpdf ist und dessen einziger Kanal die Rohstromsuche waere; `probe()` verweigert dann das Urteil. Ein Test haelt das fuer die ganze Tabelle (kein Eintrag faellt darunter) und hat als Positivkontrolle einen auf diesen einen Kanal gekuerzten Eintrag, der gemeldet wird.
- **Fallgrube 3 als Code:** jede Rohsuche sucht ein zweites Mal mit allen Marken `<...>` entfernt und meldet den Fund dann als `split_runs`, statt ihn stillschweigend fallen zu lassen. Positivkontrolle: dieselbe Suche an einem ungetrennten Marker setzt die Flagge nicht.
- **Grenzen gegen T-04-18:** Mitgliedsgroesse 64 MiB und Gesamtumfang 256 MiB wie im intake (der Test liest beide Zahlen aus dem Quelltext von `intake/limits.py`, ohne das Produkt zu importieren), hoechstens 10 000 Mitglieder, Tiefe 3, Zip-Slip-Pruefung, 64 MiB je entpacktem Strom, 100 Megapixel je Bild, Tesseract als Unterprozess in eigener Prozessgruppe mit Zeitgrenze und `killpg`.
- **`backend/tests/test_zoo_class_proof.py`** (853 Zeilen): die Pruefdateien entstehen aus den Bausteinen von `ci/make_index_fixtures.py` (Phase 3, absichtlich anderer Herkunft) in `tmp_path`, nie im Baum. Dazu ein Test je Manifesteintrag, der mit sichtbarem Grund ueberspringt, was der erzeugende Plan noch schuldet, und eine Datei nie erfindet.
- **`backend/tests/test_zoo_independence.py`** (140 Zeilen): AST-Tor in allen Importgestalten (`import x`, `import x as y`, `from x.y import z`, `importlib.import_module("x")`, `__import__("x")`) ueber `ci/zoo`, `ci/eval`, `ci/corpus`, `ci/annotate` und `backend/tests/zoo_markers.py` plus `test_zoo_*.py`. Selbsttest: ein in den echten Quelltext von `proof.py` eingefuegter Import macht das Tor rot, je einmal fuer pymupdf, pikepdf und das Produkt.

## Welcher Kanal welche Klasse belegt

Datengetrieben, nicht als Liste im Code: `test_every_channel_the_table_names_is_a_channel_of_the_module` haelt die Kanalnamen der Tabelle und die Schluessel von `CHANNELS` paarweise gleich.

| Kanal | Klassen der Tabelle | Treffertest gegen | Gegenkontrolle |
|---|---|---|---|
| `zip_member_raw` | Z10 bis Z15, Z17 docx, Gegenstueck docx | Diagrammteil plus eingebettete xlsx (Z12), getrennte Laeufe (Z10) | neutrales DOCX, zusaetzlich: ein Marker im nicht genannten Teil `word/footer9.xml` gilt nicht |
| `odf_content_raw` | Z16, Z17 odt, Gegenstueck odt | beide Zweige und versteckter Absatz (Z16), meta.xml (Z17) | neutrales ODT, das seinen eigenen Marker dort findet |
| `pdf_raw_stream` | Z01, Z02, Z03, Z04, Z05, Z06, Z09, Z18 (vier), Z19, Z20, P1, P2 | komprimierter Objektstrom und unkomprimierter Strom derselben Datei; verschluesselte Datei mit leerem Benutzerkennwort | neutrale PDF; Positivkontrolle: im verschluesselten Rohbytestand findet die Suche nichts |
| `pdf_structure` | Z01, Z03, Z04 | Alternativtext, Ueberschrift, Seitenlabel-Praefix, Zielname, je mit eigenem Fundort | PDF ohne Strukturbaum |
| `pdf_text_two` | Z02, Z06, Z08, Z09, Z18 (vier), Z19, P1, Gegenstueck pdf | Marker nur von pypdf gelesen (`extractor_mismatch`), Marker nur unscharf gelesen (`fuzzy`) | neutrale PDF; Positivkontrolle: auf gewoehnlichem Text lesen beide gleich |
| `pdf_revisions` | Z05, Z20, P2 | zwei Revisionen vor und eine nach vollstaendigem Neuschreiben; Marker nur im ersten Stand | dieselbe Datei nach dem Neuschreiben findet nichts mehr |
| `embedded_image_ocr` | Z07, Z09, Z17 odt | Bild aus ZIP-Mitglied und Bild-XObject aus der PDF gezogen, Marker nur als Pixel | fehlendes Tesseract ist eine Verweigerung; Datei ohne Bild sagt das; im Container: neutrales Bild liefert nichts |

## Gemessen, nicht vermutet

Vor dem Schreiben der Tests an pypdf 7.2.0 und pdfminer.six 20260107 gemessen:

- **`/ActualText` im Inhaltsstrom liest keiner von beiden.** Z02 belegt seinen Marker deshalb im Test ueber den Rohstrom; dass LibreOffice-Dateien aus Plan 04-10 ihn auch ueber `pdf_text_two` hergeben, muss dort gemessen werden und steht nicht als Annahme im Kanal.
- **Eine echte einseitige Abweichung:** zwei `Tj` mit einem `Td`-Sprung dazwischen liest pypdf als `PIIKANARIE...` zusammen, pdfminer setzt ein Leerzeichen hinein. Genau das traegt der Treffertest fuer `extractor_mismatch`, statt die Abweichung zu erfinden.
- **Ein Kerning-Sprung von -200 zerlegt den Marker fuer beide**, und nur der unscharfe Abgleich findet ihn wieder: das ist Fallgrube 9 mit Zahlen statt mit Behauptung, und der Test fuehrt denselben Eintrag mit `fuzzy: false` als Gegenprobe (meldet die Datei faelschlich als sauber).
- **Entschluesselung:** pypdf nimmt das leere Benutzerkennwort und schreibt die Datei entschluesselt neu; im verschluesselten Original findet die Rohsuche den Marker nachweislich nicht.
- **Glyphennamen** `/uni0050`-Form lesen beide gleich, `/0050`-Form und Type3 ohne ToUnicode keiner: verworfene Kandidaten fuer die Abweichungsmessung, hier festgehalten, damit sie niemand erneut probiert.

## Task Commits

1. **RED: beide Testmodule** - `bda4ffa` (test)
2. **GREEN: Kanalmodul und die Nachbesserungen der Tests** - `b3c8dae` (feat)

**Plan metadata:** diese SUMMARY, eigener docs-Commit. STATE.md, ROADMAP.md und REQUIREMENTS.md bleiben dem Hauptlauf vorbehalten (Parallelbetrieb, siehe "Issues Encountered").

## Files Created/Modified

- `ci/zoo/proof.py` - die sieben Kanaele, `probe`, `CHANNELS` und die oeffentlichen Helfer der Erzeugerplaene
- `backend/tests/test_zoo_class_proof.py` - Kanaltests mit Positiv- und Gegenkontrolle, Eintragstests ueber die Tabelle
- `backend/tests/test_zoo_independence.py` - das AST-Tor mit Selbsttest am echten Quelltext

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - stiller Fehler] Die Parametrisierung ueber die Klassentabelle haette den ganzen Containerlauf der Phase beendet**
- **Found during:** Volllauf vor dem GREEN-Commit
- **Issue:** `@pytest.mark.parametrize("key", sorted(classes()))` liest `ci/zoo/classes.json` beim Import des Moduls. Die Teststufe des Images traegt `tests/` und `pyproject.toml`, aber kein `ci/`, und pytest importiert jedes Modul, bevor `-m container` aussortiert. `tests/test_collection_reads_no_files.py` (Plan 02-12) wurde dadurch rot: die Sammlung des Containerlaufs waere mit Exit 2 abgebrochen, bevor ein einziger Containertest lief. Dasselbe war in Lauf 44015648807 schon einmal passiert.
- **Fix:** `table_keys()` faengt den fehlenden Tabellenpfad ab und ergibt im Image eine leere Parametrisierung; dass die Tabelle im Repo wirklich steht, halten die Tests, die sie zur Laufzeit lesen. Die Parametrisierung bleibt damit erhalten, weil der Plan je Eintrag einen mit `-rs` sichtbaren Grund verlangt und das einen eigenen Testnamen je Eintrag braucht; was das Tor verbietet, ist nicht das Lesen im Repo, sondern das Abhaengen davon.
- **Files modified:** `backend/tests/test_zoo_class_proof.py`
- **Verification:** `uv run pytest tests/test_collection_reads_no_files.py` ergibt 2 passed, einschliesslich der Positivkontrolle, die ein lesendes Modul rot macht
- **Auch gemeldet von:** dem Lauf des Plans 04-03, der die Datei nicht angefasst hat; der Befund war zu diesem Zeitpunkt bereits behoben und im GREEN-Commit enthalten
- **Committed in:** `b3c8dae`

**2. [Rule 2 - fehlende kritische Meldung] `images()` verschluckte die Verweigerungen des Containerdurchgangs**
- **Found during:** Durchsicht nach dem ersten gruenen Lauf
- **Issue:** Ein Mitglied, das wegen seiner Groesse oder seines Namens liegen blieb, haette in `embedded_image_ocr` wie "keine Datei mit Bild" ausgesehen. Genau diese Verwechslung ist die Sorte stiller Fehler, die der Nachweis nicht haben darf.
- **Fix:** `images(blob, members, finding=None)` nimmt die Befundliste des Aufrufers entgegen und traegt die Verweigerungen des Durchgangs dort ein; ein Mitglied, das kein bekanntes Bild ist, wird ebenfalls benannt.
- **Files modified:** `ci/zoo/proof.py`
- **Verification:** `test_an_entry_without_an_image_says_so_instead_of_reporting_a_clean_file`
- **Committed in:** `b3c8dae`

**3. [Rule 2 - fehlender Hinweis fuer 04-18] Die beiden Containerfaelle sagen jetzt, was im Image fehlt**
- **Found during:** Pruefung, wie `sandbox.yml` die Containertests auswaehlt
- **Issue:** Die Teststufe traegt kein `ci/`, die OCR-Faelle brauchen aber `ci/zoo/proof.py` und `ci/make_index_fixtures.py`. Ohne Hinweis waere in Plan 04-18 ein undurchsichtiger Dateifehler erschienen.
- **Fix:** `in_the_image()` nennt die fehlenden Dateien und den Plan, der `ci/` einhaengen muss; uebersprungen wird nichts (Regel aus `conftest.py`: laut scheitern, nie still ueberspringen).
- **Files modified:** `backend/tests/test_zoo_class_proof.py`
- **Verification:** die Faelle tragen `container` und werden lokal deselektiert; `sandbox.yml` sammelt `-m container /app/tests`, also ohne Registrierung
- **Committed in:** `b3c8dae`

### Festlegungen, die der Plan offen liess

**4. `probe` bekommt den Eintrag, nicht den einzelnen Kanal.** Der Plan schreibt `probe(proof: dict, blob: bytes)` und zugleich "probe mit dem proof-Feld des Manifesteintrags"; das `proof`-Feld ist aber eine Liste von Kanaelen, und ein Kanal nennt nur seine Fundorte, nicht die Markerwerte und nicht das Erzeugerwerkzeug. Die Regel aus Fallgrube 1 laesst sich ausserdem nur an der ganzen Liste beurteilen. `probe` nimmt deshalb den Eintrag, und `CHANNELS[name](spec, blob, markers)` ist der Einstieg fuer einen einzelnen Kanal; die Kanaltests benutzen beide Wege.

**5. Eine vierte Flagge `fuzzy`.** Der Plan nennt `split_runs`, `decrypted` und `extractor_mismatch`. Ein Treffer, den nur der unscharfe Abgleich bringt, ist aber ein schwaecherer Befund als ein exakter und wird als solcher gemeldet (Fallgrube 9).

---

**Total deviations:** 3 auto-fixed (1x Rule 1, 2x Rule 2), 2 Festlegungen
**Impact on plan:** Kein Umfang gekuerzt, kein Kanal weggelassen; Befund 1 hat einen Fehler aufgedeckt, der die ganze Phase im Container getroffen haette.

## Issues Encountered

- **Eigener Verstoss gegen eine Owner-Regel (14.11.2026: Agenten nie `python -` oder `python -c`).** Beim Aufraeumen von Lint-Befunden habe ich einmal `python - <<EOF` mit einem leeren Skript abgesetzt. Wirkung am Ergebnis: keine (das Skript tat nichts). Danach nur noch `sed` und die Editierwerkzeuge. Die Messungen an pypdf und pdfminer liefen als Skriptdateien im Scratchpad, nicht ueber `-c`.
- **Messdateien im Baum.** Die Messskripte liefen mit `backend` als Arbeitsverzeichnis und haben dort acht `exp_*.pdf` abgelegt. Sie wurden vor dem RED-Commit geloescht; kein Commit dieses Plans enthaelt eine davon.
- **Parallelbetrieb:** zeitgleich liefen 04-03, 04-05 und 04-06 im selben Arbeitsbaum. Ein Zwischenlauf der Vollsuite zeigte 110 Fehler, davon 37 die eigenen RED-Tests; der Rest gehoerte den RED-Runden der Parallelplaene und war im Abschlusslauf behoben. `backend/tests/test_eval_match.py`, `test_eval_metrics.py`, `ci/eval/*` und `ci/corpus/*` wurden nicht angefasst.
- **`ci/eval` entstand waehrend dieses Laufs** (Plan 04-06). Das AST-Tor urteilt ueber den Ordner, sobald er da ist, und war bei jedem Lauf gruen. `ci/annotate` fehlt noch; der Ordnertest nennt das beim Namen, statt es zu verschweigen.
- **Zwei Lint-Befunde und der pyright-Fehler wurden parallel gemeldet.** Der Lauf des Plans 04-03 hat 12 ruff-Befunde (3x RUF001 in `INVISIBLE`, 7x RUF100 fuer `noqa: BLE001`, SIM105, S110) und den Typfehler in Zeile 782 gemeldet. Beide waren Zwischenstaende meines eigenen Laufs und vor dem GREEN-Commit behoben: die unsichtbaren Zeichen bleiben Teil des Nachweises, stehen jetzt aber als Codepunkte (`chr(0xAD)` und so fort), also ohne `noqa` und ohne mehrdeutiges Zeichen im Quelltext; die `noqa: BLE001` sind ersatzlos weg, weil die Regel in diesem Projekt gar nicht aktiv ist, und die Begruendung steht als gewoehnlicher Kommentar in derselben Zeile.
- **Zwei pytest-Laeufe gleichzeitig.** Der Nachweis fuer Befund 1 lief, waehrend der Volllauf im Hintergrund lief. Beide endeten gruen und der Volllauf passt auf die Zahl der Grundlinie, der Lauf wurde also nicht gestoert; richtig war es trotzdem nicht.
- **Die beiden OCR-Faelle sind hier nicht gemessen.** Weder Tesseract noch qpdf stehen auf diesem Rechner. Belegt ist nur die Bildextraktion und dass die Rohsuche die Pixel nicht findet. Dass die Strichschrift aus Phase 3 lesbar ist, ist im Container gemessen (`test_l_03_ocr_bitmap`, 0 Abweichungen), allerdings ueber die in PyMuPDF eingebaute Tesseract-Version; der CLI-Lauf steht in Plan 04-18 aus.

## Quality Gates

Im Ordner `backend`, alle lokal gruen vor dem GREEN-Commit:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q -m "not container" tests/test_zoo_class_proof.py tests/test_zoo_independence.py` | 42 passed, 55 skipped, 2 deselected |
| `uv run pytest -q tests/test_collection_reads_no_files.py tests/test_zoo_*.py -m "not container"` | 44 passed, 55 skipped, 2 deselected |
| `uv run pytest` (Volllauf nach dem GREEN-Commit) | 3528 passed, 274 skipped, 0 failed |
| `uv run ruff check --no-cache . ../ci` | All checks passed |
| `uv run ruff format --check --no-cache . ../ci` | 227 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | kein Befund |
| `grep -v '^#' ci/zoo/proof.py \| grep -c "pikepdf\|pymupdf\|fitz"` | 0 |
| `python ci/zoo/check_manifest.py ci/zoo` | exit 0, `entries=0 findings=0 open=29` |

Gegen die Grundlinie der Welle (3527 passed, 274 skipped und der eine rote Sammlungstest): der Volllauf dieses Plans endet mit **3528 passed, 274 skipped, 0 failed**. Der eine Zuwachs ist genau der Test aus Befund 1, der durch die Behebung wieder gruen ist; nichts davon ist fremd, und kein Fehler bleibt offen.

Der RED-Lauf vor dem ersten Commit: 37 failed, 5 passed. Die fuenf gruenen sind die Regeln ueber den Quelltext selbst (Assert-Tor, Markersuche, Importgestalten, Ordnerliste), die ohne das Kanalmodul auskommen; jeder Test, der eine Aussage ueber einen Kanal macht, war rot.

## Positive Controls

Jedes Tor dieses Plans hat eine Gegenprobe, die es feuern laesst:

- **Assert-Tor ueber dieses Testmodul:** vier gefaelschte Assert-Zeilen werden gemeldet (Zeilen 2, 3, 5), die Zeile mit `fingerprint()` nicht, und die echte Datei ist sauber.
- **Markersuche:** findet alle 44 Marker in `classes.json` (Positivkontrolle) und keinen im Testmodul.
- **Kein Marker in einem Befund:** 29 Eintraege gegen fuenf praeparierte Dateien, also 145 Durchlaeufe, und keiner der 44 Werte steht in einem `repr` des Ergebnisses; die Suche selbst wird an einem Text mit eingesetztem Wert belegt.
- **Importtor:** acht Importgestalten feuern, ein Name in einem Kommentar und in einer Zeichenkette nicht; dazu drei Laeufe mit einem in `proof.py` eingefuegten Import.
- **Tiefengrenze:** fuenf Ebenen werden abgelehnt, eine Ebene wird gelesen, also ist die Ablehnung die Grenze und nicht die Rekursion.
- **Groessengrenze:** ein Mitglied von 65 MiB wird abgelehnt, und die Zahl stammt aus dem Quelltext von `intake/limits.py`.
- **Unscharfer Abgleich:** derselbe Eintrag mit `fuzzy: false` meldet die Datei faelschlich als sauber.
- **Verschluesselung:** im verschluesselten Rohbytestand findet die Rohsuche nichts, nach der Entschluesselung findet sie den Marker.
- **Revisionen:** nach vollstaendigem Neuschreiben findet derselbe Kanal in derselben Datei nichts mehr.
- **Gegenstuecke:** jede Gegenkontrolle laeuft zusammen mit dem Nachweis, dass das Gegenstueck wirklich gebaut ist und seinen eigenen Kanarienwert traegt.

## Known Stubs

Keine. Dass die 55 Eintragstests uebersprungen werden, ist kein Stub, sondern die Arbeitsteilung der Phase: `ci/zoo/files/` und die Bruchstuecke `manifest.*.json` entstehen in 04-10, 04-11, 04-13, 04-14 und 04-15. Jeder uebersprungene Test nennt den Schluessel und den Plan, der die Datei schuldet, und ist mit `-rs` sichtbar.

## Threat Flags

Keine neue Angriffsflaeche ausserhalb des Registers dieses Plans. Die drei Threats sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-18 (Denial of Service) | Tiefe 3, Mitglieds- und Gesamtgrenze des intake, Mitgliederzahl, Zip-Slip-Pruefung, Stromgrenze, Pixelgrenze, Tesseract mit Zeitgrenze und ganzer Prozessgruppe | `test_zip_member_raw_stops_at_the_depth_limit_instead_of_unpacking_a_bomb`, `test_zip_member_raw_refuses_a_member_over_the_size_limit_of_the_intake`, `test_zip_member_raw_refuses_a_member_name_that_leaves_the_package` |
| T-04-19 (Repudiation, nur libqpdf) | Ablehnung eines einzigen libqpdf-Kanals, zweiter Kanal je Klasse geprueft, AST-Tor gegen die Bindung von libqpdf und gegen die Schwaerzungs-Engine | `test_an_entry_whose_only_channel_is_the_raw_stream_of_a_qpdf_file_is_refused`, `test_no_class_of_the_table_rests_on_a_libqpdf_channel_alone`, `test_zoo_independence.py` |
| T-04-20 (Repudiation, zerlegter Marker) | zweite Suche ohne XML-Marken, Meldung `split_runs` statt stillem Fehlschlag | `test_zip_member_raw_reports_a_marker_that_only_the_removed_marks_reveal`, Positivkontrolle `test_a_whole_marker_is_no_split_run` |

## Next Phase Readiness

- **04-10, 04-11, 04-13, 04-14, 04-15** koennen ihre Dateien unmittelbar nach dem Bau gegen `probe()` halten und bekommen den Fundort je Marker genannt; `images()`, `revisions()` und `raw_hit()` stehen als Helfer bereit.
- **04-18** haengt `ci/` in die Teststufe ein und faehrt die zwei Containerfaelle auf beiden Architekturen; die Faelle sagen beim Namen, was fehlt, falls das Einhaengen vergessen wird.
- **04-21** hat mit `test_every_delivered_entry_proves_its_class_through_its_own_channels` genau das Tor, das aus 29 uebersprungenen Eintraegen 29 gruene macht.
- **Phase 5 (05-18)** bekommt in diesem Modul die Kalibrierung des Leck-Pruefers: welche Stelle welcher Kanal findet, steht je Klasse als Messwert fest, und `probe` ist bewusst nicht die spaetere Umsetzung.

## Self-Check: PASSED

- Alle drei Dateien liegen im Baum: `ci/zoo/proof.py`, `backend/tests/test_zoo_class_proof.py`, `backend/tests/test_zoo_independence.py`.
- Beide Commits stehen in der Historie: `bda4ffa` (RED), `b3c8dae` (GREEN).
- Kein Commit dieses Plans enthaelt eine Datei ausserhalb von `files_modified`; `backend/pyproject.toml` und `backend/uv.lock` wurden nicht angefasst, `.planning/STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` ebenso wenig.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
