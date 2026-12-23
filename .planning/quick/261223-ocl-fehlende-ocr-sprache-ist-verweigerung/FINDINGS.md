# Quick 261223-ocl: eine fehlende Sprache der Bild-OCR ist still

Stand 23.12.2026. Gemessen auf Windows 11 mit `tesseract v5.4.0.20240606` (C:/Program Files/Tesseract-OCR,
nicht angefasst) und PyMuPDF 2.1 (MuPDF 1.28.6) aus dem venv des Repos. Gelesen im Quelltext von Tesseract
5.5.0, der Version im Abbild (`tesseract-ocr=5.5.0-1+b1`). Kein Docker, kein WSL.

## 1. Was tesseract bei einer fehlenden Sprache tut

### Die Messung

Sprachdaten in eigenen Ordnern im Scratch, je über `TESSDATA_PREFIX` benannt; die Installation hat nur
`eng` und `osd`. Die Dateien `deu.traineddata` (1.525.436 Byte) und `eng.traineddata` (4.113.088 Byte)
stammen aus `C:/Users/Student/tessdata`, dem Ordner, aus dem auch der MRC-Schritt von Plan 04-14 gelesen
hat (04-09-SUMMARY.md nennt ihn, das Rezept `z09_mrc.md` führt ihn als `PII_TESSDATA_DIR`). Für das
Produkt kam `fra.traineddata` (1.130.365 Byte, `tessdata_fast` 4.1.0) dazu, ebenfalls nur im Scratch.
Das Bild trägt zwei Zeilen mit Umlauten ("Aktenzeichen Größe Müßiggänger", "Straße Überprüfung ..."),
jeder Aufruf mit Zeitgrenze.

| Aufruf | Datenordner | Exit | stdout | stderr |
|---|---|---|---|---|
| `-l deu+eng --dpi 300` | deu, eng | 0 | beide Zeilen mit Umlauten | leer |
| `-l deu+eng --dpi 300` | nur eng | **0** | `Aktenzeichen GroRe Mukigganger`, `StraRe Uberpriifung ...` | `Error opening data file .../deu.traineddata`, `Failed loading language 'deu'` |
| `-l deu+eng --dpi 300` | nur deu | **0** | beide Zeilen mit Umlauten | `Failed loading language 'eng'` |
| `-l eng+deu --dpi 300` | nur eng | **0** | wie Zeile 2, die Reihenfolge ändert nichts | `Failed loading language 'deu'` |
| `-l deu+eng --dpi 300` | keine Sprache | 1 | leer | beide Zeilen, dann `Tesseract couldn't load any languages!`, `Could not initialize tesseract.` |
| `-l deu --dpi 300` | nur eng | 1 | leer | `Failed loading language 'deu'`, `Tesseract couldn't load any languages!`, `Could not initialize tesseract.` |
| `-l deu+eng --dpi 300` | eng, deu als leere Datei (0 Byte) | **0** | wie Zeile 2 | `Failed loading language 'deu'` |
| `-l deu+eng --dpi 300` | eng, deu nach 700.000 Byte abgeschnitten | **0** | wie Zeile 2 | `Failed loading language 'deu'` |
| `-l deu --dpi 300` | eng, deu leer oder abgeschnitten | 1 | leer | wie Zeile 6 |
| `--list-langs` | deu, eng | 0 | Kopfzeile, `deu`, `eng` | leer |
| `--list-langs` | nur eng | 0 | Kopfzeile, `eng` | leer |
| `--list-langs` | keine Sprache | 0 | Kopfzeile mit `(0)` | leer |
| `--list-langs` | eng, deu leer oder abgeschnitten | 0 | Kopfzeile, **`deu`**, `eng` | leer |

Drei Dinge folgen daraus:

1. Der Exit-Code einer Lesung mit mehreren Sprachen sagt nur, dass **eine** geladen hat.
2. `--list-langs` sagt nur, welche Dateien im Ordner liegen. Eine leere und eine abgeschnittene Datei
   werden genannt; auch die Prüfung "liegt die Datei da" wäre für beide blind.
3. Der einzige Aufruf, dessen Exit-Code eine verlorene Sprache meldet, ist ein Aufruf mit dieser Sprache
   **allein**.

Was die halbe Lesung kostet, steht in Zeile 2: aus `Größe` wird `GroRe`, aus `Müßiggänger` wird
`Mukigganger`. Ein Wert mit Umlaut steht dann nicht mehr im gelesenen Text.

### Der Quelltext von 5.5.0

Abgerufen am 23.12.2026 von `raw.githubusercontent.com/tesseract-ocr/tesseract/5.5.0/`, sha256 der
Dateien: `tessedit.cpp` `944a2228eb3ea1376c901a3f8b1851a5f09d701dd2c7286fb680773684f0ea7e`, `tesseract.cpp` `61255eee52d865ae5bf9458b7b04acdf4c9043abaddb0d770f2d911b78bc5e24`,
`baseapi.cpp` `66821c21b5c6933f6ce640633dd39cfb6cbcd577df503780d9140aeb0d8f90e2`.

- `src/ccmain/tessedit.cpp`, `Tesseract::init_tesseract`, Zeilen 307 bis 353: die Schleife über
  `langs_to_load`. Scheitert eine Sprache, schreibt sie `Failed loading language '%s'` (Zeile 331 für die
  erste ladbare, Zeile 339 für jede weitere) und läuft weiter. Erst nach der Schleife, Zeilen 350 bis 353:
  `if (!loaded_primary && !langs_to_load.empty())` schreibt `Tesseract couldn't load any languages!` und
  gibt `-1` zurück. Hat eine Sprache geladen, ist die Rückgabe 0.
- Dieselbe Datei, Zeilen 90 bis 95: `Error opening data file %s` und der Hinweis auf `TESSDATA_PREFIX`,
  wenn `TessdataManager::Init` die Datei nicht annimmt. Das deckt die fehlende wie die unlesbare Datei.
- `src/tesseract.cpp`, `main`, Zeilen 735 bis 754: `init_failed = api.Init(...)`; bei `--list-langs` wird
  die Liste gedruckt und `EXIT_SUCCESS` zurückgegeben, **bevor** `init_failed` angesehen wird
  (Zeilen 746 bis 749); sonst `Could not initialize tesseract.` und `EXIT_FAILURE` (Zeilen 751 bis 754).
- `src/api/baseapi.cpp`, Zeilen 396 bis 402: `GetAvailableLanguagesAsVector` listet über
  `addAvailableLanguages(tesseract_->datadir, ...)` die Dateien des Ordners, es lädt nichts.
- `src/ccutil/tprintf.cpp`, Zeile 43: `tprintf` schreibt nach stderr, solange `debug_file` leer ist.

Das Verhalten von 5.5.0 ist damit **gelesen und nicht gemessen**; die Messung ist die von 5.4.0, und die
gelesenen Stellen beschreiben genau sie. Sieben Containerfälle messen es am Werkzeug des Abbilds nach
(Abschnitt 7).

## 2. Dasselbe in MuPDFs eingebauter Engine (das Produkt)

`page.get_textpage_ocr(language="deu+eng+fra", tessdata=<Ordner>)` auf einer Seite, die nur das Bild
trägt:

| Datenordner | Ergebnis |
|---|---|
| deu, eng (fra fehlt) | Textseite, beide Zeilen mit Umlauten, kein Fehler |
| nur eng | Textseite, `GroRe Mukigganger`, `StraRe Uberpriifung`, **kein Fehler** |
| nur deu | Textseite mit Umlauten, kein Fehler |
| keine Sprache | `FzErrorLibrary: code=3: Tesseract language initialisation failed` |
| eng, deu leer oder abgeschnitten | wie "nur eng", kein Fehler |

Die Bibliothek ist dieselbe Schleife. Auch hier gilt: nur der Aufruf mit **einer** Sprache scheitert, wenn
sie fehlt. Gemessen an einer leeren Seite von 16, 32 und 64 Punkt bei 72 dpi: eine ladbare Sprache
antwortet in 6 bis 13 ms, eine verlorene scheitert in 0 bis 3 ms, mit `full=True` wie mit `full=False`.

## 3. Alle Stellen, die der Leseengine eine Sprache übergeben

Gesucht in `ci/`, `backend/src` und `backend/tests` nach jedem `-l` in einer Liste oder einem Tupel und
nach jedem Aufruf der eingebauten OCR. Der Test
`test_every_place_that_hands_the_engine_a_language_is_known_by_name` hält die Liste und wird rot, wenn
eine Stelle dazukommt.

| Stelle | Sprache | Art | Lage |
|---|---|---|---|
| `ci/zoo/proof.py`, `ocr()` | `OCR_LANGUAGES` = `deu+eng` | Lesung, mehrere | **das Loch**, geschlossen |
| `backend/tests/test_container_zoo_mrc.py`, `read_picture()` | `LANGUAGES` = `deu+eng` | Lesung, mehrere, eigener Aufruf als Gegenprobe | **dasselbe Loch**, geschlossen |
| `backend/src/.../workers/index_ocr.py`, `ocr_textpage()` | `LANGUAGE` = `deu+eng+fra` | Lesung, mehrere, MuPDF | **dasselbe Loch im Produkt**, geschlossen |
| `ci/zoo/proof.py`, `unloadable_languages()` | eine | die neue Einzelfrage | |
| `ci/zoo/build_mrc.py`, `build_text_layer()` | `deu` | Schreiber der zweiten Datei | eine Sprache, tesseract endet selbst mit Exit 1 (gemessen in 04-14: Exit 2 des Erzeugers) |
| `ci/corpus/build_testset.py`, `tesseract_pdf()` | je Dokumentsprache `deu`, `eng` oder `fra` | Schreiber | eine Sprache; dazu prüft `missing_ocr_data()` vorab die Datei |
| `ci/soffice_gate.py`, `ocr_once()` | `deu` | Lesung im Jail | eine Sprache, `ChildFailed` wird `reason=exit1`, das Tor fällt |
| `backend/tests/test_container_soffice.py` | `deu` | Lesung im Jail | eine Sprache |
| `backend/tests/test_soffice_risks.py` | `diag.OCR_LANGUAGE` | Erwartung an den Aufruf darüber, kein eigener Aufruf | |

Über `ocr()` lesen: der Kanal `embedded_image_ocr` (und damit `probe()`, `build_ci.py`, `build_mrc.py`,
`ci/eval/e2_scan.py` und alle Tests über `probe`) und `build_mrc.read_image()`. `ocr()` ist die eine
Stelle in `ci/`, die tesseract zum Lesen startet.

## 4. War das Produkt betroffen?

**Ja.** `backend/src/pii_redaction_backend/workers/index_ocr.py` (Stand `1915678`): `ocr_textpage()` in
Zeile 71 bis 75 ruft `page.get_textpage_ocr(flags=FLAGS, language=LANGUAGE, dpi=dpi, full=False,
tessdata=TESSDATA)` mit `LANGUAGE = "deu+eng+fra"`; die einzige Prüfung davor war
`Path(TESSDATA).is_dir()` in `_ocr()` (Zeile 198). Fehlt eine der drei Sprachdateien oder lädt sie nicht,
kommt die Textseite zurück, die Wörter stehen ohne ihre Umlaute im Index, die Antwort ist
`verdict: ok`. Ein Name mit Umlaut auf einer gescannten Seite wäre dann falsch im Index und die Seite
gälte als gelesen.

Mit der echten Engine und echten Sprachdaten belegt (Mutation P1, Abschnitt 6): ohne die Prüfung
antwortet das OCR-Kind für jede der drei weggenommenen Sprachen mit `ok`.

Im ausgelieferten Abbild sind die drei Pakete exakt gepinnt und ein Strukturtest hält das Dockerfile;
das Loch war also kein gemessener Fehler im Betrieb, sondern ein Weg, auf dem ein kaputtes Abbild still
bliebe.

## 5. Der Fix, wörtlich

`ci/zoo/proof.py`:

```python
def unloadable_languages(folder: Path) -> list[str]:
    blank = folder / "blank.png"
    blank.write_bytes(png(OCR_BLANK_SIDE, OCR_BLANK_SIDE, b"\xff" * (OCR_BLANK_SIDE * OCR_BLANK_SIDE), 1))
    lost: list[str] = []
    for language in OCR_LANGUAGES.split("+"):
        word, _ = engine([TESSERACT, str(blank), "stdout", "-l", language])
        if word != "ok":
            lost.append(f"cannot load the language {language} ({word} when asked for it alone)")
    return lost


def ocr(image: Image, dpi: int, refused: list[str] | None = None) -> str | None:
    reasons: list[str] = []
    text: str | None = None
    if shutil.which(TESSERACT) is None:
        reasons.append(f"{TESSERACT} is not available, so this channel gives no verdict")
    else:
        with tempfile.TemporaryDirectory(prefix="zoo-ocr-") as folder:
            lost = unloadable_languages(Path(folder))
            if lost:
                reasons.append(f"{TESSERACT} {', '.join(lost)}, so this channel gives no verdict")
            else:
                path = Path(folder) / f"image.{image.kind}"
                path.write_bytes(image.data)
                word, out = engine([TESSERACT, str(path), "stdout", "-l", OCR_LANGUAGES, "--dpi", str(dpi)])
                if word == "ok":
                    text = out.decode(errors="replace")
                else:
                    reasons.append(f"{TESSERACT} read nothing from {image.name}")
    if refused is not None:
        refused.extend(reason for reason in reasons if reason not in refused)
    return text
```

`engine()` ist der bisherige Prozessaufruf (eigene Prozessgruppe, `OCR_TIMEOUT_S`, Gruppe wird beendet),
nur herausgezogen. Der Kanal ruft `ocr(image, dpi, finding.refused)`, der Erzeuger der MRC-Klasse reicht
eine Liste durch und nennt den Grund in seiner Verweigerung. Die Verweigerung lautet zum Beispiel
`tesseract cannot load the language deu (exit 1 when asked for it alone), so this channel gives no verdict`.

`backend/tests/test_container_zoo_mrc.py`, `read_picture()`, mit einem anderen Messweg (die Zeile der
Lesung selbst statt der Einzelfrage):

```python
    lost = [line.strip() for line in said if LANGUAGE_LOST in line]
    if lost:
        pytest.fail(f"{TESSERACT} read {picture.name} at {dpi} without every language of {LANGUAGES}: {lost[0]}")
```

`backend/src/pii_redaction_backend/workers/index_ocr.py`:

```python
def language_loads(language: str) -> bool:
    import pymupdf

    with pymupdf.open() as probe:
        page = probe.new_page(width=PROBE_SIDE, height=PROBE_SIDE)
        try:
            page.get_textpage_ocr(flags=0, language=language, dpi=PROBE_DPI, full=True, tessdata=TESSDATA)
        except Exception:  # MuPDF's own error for a failed init: this language is gone
            return False
    return True


def unloadable_languages() -> list[str]:
    return [language for language in LANGUAGE.split("+") if not language_loads(language)]
```

und in `_ocr()`, hinter der Prüfung des Datenordners und vor der Lesung:

```python
        lost = unloadable_languages()
        if lost:
            msg = f"language data not loadable: {'+'.join(lost)}"
            raise LookupError(msg)
```

Der Fehler fällt in den vorhandenen fail-closed-Zweig: `verdict: failed`, `image_text_unread` für die
Seite, kein Wort, keine Einheit im Index. Die Antwort behält ihre drei Schlüssel, das Kind startet keinen
Prozess und schreibt nichts.

**Warum die Einzelfrage und nicht `--list-langs` oder ein Blick in den Ordner:** beide sind für eine
leere und eine abgeschnittene Sprachdatei blind (Abschnitt 1). **Warum nicht stderr der Lesung im Kanal:**
der Kanal soll am Exit-Code hängen und nicht am Wortlaut einer Meldung; der zweite Leser hängt mit Absicht
am Wortlaut, und ein Containerfall hält den Wortlaut bei jedem Lauf am Werkzeug.

## 6. Rote Belege und Mutationen

### Rot vor dem Fix

| Commit | Lauf | Ergebnis |
|---|---|---|
| `cc02b5d` | `pytest tests/test_zoo_ocr_languages.py` | Exit 1, **24 rot**, 8 bestanden, 4 übersprungen (Containerfälle). Der Scanner des Eval-Harness urteilte mit halber Engine `Verdict(findings=(), refused=())`, also "clean" |
| `27282b5` | `pytest tests/test_index_ocr_worker.py` | Exit 1, **12 rot**, alle mit `assert 'ok' == 'failed'` |

### Die echte Engine, vorher und nachher

Bau der MRC-Klasse (`ci/zoo/build_mrc.py`, LibreOffice 26.2.4.2, tesseract 5.4.0, echte Sprachdaten):

| Datenordner | vorher (`cc02b5d`) | nachher |
|---|---|---|
| deu, eng | Exit 0, `ZOO-MRC-TOTAL files=2 ok=2` | Exit 0, `files=2 ok=2` |
| nur deu (eng fehlt) | **Exit 0, `files=2 ok=2`**, kein Wort im Protokoll | Exit 2, `tesseract cannot load the language eng (exit 1 when asked for it alone)` |
| nur eng (deu fehlt) | Exit 2, aber nur über den Schreiber: `pdf_mrc_substitute_ocr: tesseract ended with exit 1` | Exit 2, schon bei der ersten Lesung, `cannot load the language deu` |
| eng, deu leer | nicht gemessen | Exit 2, `cannot load the language deu` |
| eng, deu abgeschnitten | nicht gemessen | Exit 2, `cannot load the language deu` |

Die Containerfälle an der echten Engine, lokal mit der Umgebung des Containers gefahren
(`PII_IN_CONTAINER=1`, `TESSDATA_PREFIX` auf den Scratch-Ordner, tesseract im Suchpfad): 4 von 4 und
3 von 3 bestanden. **Das Werkzeug dort ist 5.4.0 unter Windows und nicht das des Abbilds.**

### Mutationen

Ablauf: eine exakte Textersetzung in einem sauberen Baum, pytest mit Ausgabe in eine Datei und echtem
Exit-Code, Rücknahme durch die Gegenersetzung, danach `git diff --quiet`. Bei allen sauber.

Bildkanal, Kontrolle `pytest tests/test_zoo_ocr_languages.py tests/test_zoo_class_proof.py
tests/test_zoo_mrc.py tests/test_zoo_mrc_runs.py tests/test_zoo_positive_controls.py
tests/test_zoo_stage_b.py` (ohne Mutation Exit 0):

| Mutation | Exit | Rot |
|---|---|---|
| A1 die Sprachprüfung fällt weg (`lost = []`) | 1 | 20: je vier Fälle von probe, Kanal, `ocr`, Erzeuger, Scanner |
| A2 sie prüft nur die erste Sprache (`split("+")[:1]`) | 1 | 10: dieselben fünf Tests, je die zwei Fälle der zweiten Sprache |
| A3 Warnung statt Verweigerung (Grund wird notiert, gelesen wird trotzdem) | 1 | 12: probe, `ocr`, Erzeuger |
| A4 der zweite Leser sieht nicht mehr auf stderr | 1 | 4 |
| A5 der zweite Leser druckt statt zu scheitern | 1 | 4 |
| A6 der Erzeuger reicht den Grund nicht durch | 1 | 4 |
| A7 der Kanal reicht den Grund nicht durch | 1 | 15, darunter drei vorhandene Tests zur fehlenden Engine |
| A1 an der echten Engine (Containerfälle, lokale Umgebung) | 1 | 2: ohne deu `assert ['cropped_margin'] == []` (die halbe Engine FINDET den Wert und beweist die Klasse), ohne eng keine Verweigerung und kein Fund ("gelesen, nichts gefunden") |
| A2 an der echten Engine | 1 | 1: der Fall der zweiten Sprache |
| A4 an der echten Engine | 1 | 2 |

Produkt, Kontrolle `pytest tests/test_index_ocr_worker.py tests/test_runner.py` (ohne Mutation Exit 0):

| Mutation | Exit | Rot |
|---|---|---|
| P1 die Sprachprüfung fällt weg | 1 | 12 |
| P2 sie prüft nur die erste Sprache | 1 | 8: die vier Fälle zu eng und fra, in beiden Tests |
| P3 Warnung statt Verweigerung (Hinweis wird angehängt, gelesen wird trotzdem) | 1 | 12 |
| P4 die Einzelfrage antwortet immer ja | 1 | 12 |
| P1 an der echten Engine mit deu, eng, fra | 1 | 3: jeder Fall `assert 'ok' == 'failed'` |
| P2 an der echten Engine | 1 | 2 |
| P3 an der echten Engine | 1 | 3 |

## 7. Was erst der Containerlauf zeigt

Sieben neue Containerfälle, alle im Schritt "Run the container tests" von `sandbox.yml`:

| Fall | misst |
|---|---|
| `test_zoo_ocr_languages.py::test_the_engine_of_this_run_refuses_when_one_language_is_taken_away[deu]`, `[eng]` | tesseract 5.5.0 des Abbilds verweigert über die Einzelfrage, die vollständige Kopie liest |
| `test_zoo_ocr_languages.py::test_the_second_reader_fails_at_the_engine_of_this_run_when_one_language_is_taken_away[deu]`, `[eng]` | die Zeile `Failed loading language` steht bei 5.5.0 auf stderr |
| `test_index_ocr_worker.py::test_the_engine_of_this_run_gives_failed_when_one_language_is_taken_away[deu]`, `[eng]`, `[fra]` | MuPDFs Engine im Abbild mit den Debian-Sprachdaten |

Erfolg: sieben Zeilen `PASSED`. Woran ein Fehlschlag zu erkennen wäre:

| Zeichen | Bedeutung |
|---|---|
| `... carries no language data for ...` oder `TESSDATA_PREFIX is not set` | die Umgebung des Laufs nennt die Sprachdaten nicht, kein Urteil über das Werkzeug |
| `assert ['cropped_margin'] == []` oder eine leere Liste hinter `AssertionError:` im ersten Fall | die Einzelfrage endet bei 5.5.0 nicht mit einem Fehler, die Prüfung wäre dort blind |
| `assert whole.refused == ()` rot, oder im Produktfall `assert 'failed' == 'ok'` an der vollständigen Kopie | die Einzelfrage verweigert eine Sprache, die da ist. Dann wären zugleich die OCR-Fälle `test_l_03_ocr_*` in `test_container_index.py` rot (`verdict_failed`) und die Klassen mit Bildkanal im Zoo-Schritt (`ZOO-BUILD`, `ZOO-MRC`) verweigert: laut, nicht still |
| `assert 'passed' == 'failed'` im Fall des zweiten Lesers | 5.5.0 schreibt die Zeile anders, der zweite Leser wäre blind |
| `test_l_03_ocr_start_profile_ladder_and_projection` rot, oder `l_03_ocr_profile` mit höherem `vmpeak_kb` und `ms` | die drei Einzelfragen je Seite kosten im Jail mehr als hier gemessen (RLIMIT_AS 1536 MiB, Wanduhr 120 s je Seite) |
| der Schritt "Build the leak zoo, the MRC substitute" läuft in seine 15 Minuten | jede Lesung startet jetzt drei Prozesse statt einem; lokal 17,9 s statt 15,3 s für den ganzen Bau |

Unbelegt bis dahin, ausdrücklich: das Verhalten von 5.5.0 (gelesen, nicht gemessen); ob das
Debian-Paket `TESSDATA_PREFIX` so auswertet wie der Windows-Bau; die Kosten der Einzelfragen im Jail auf
amd64 und arm64; ob die Kopie der Sprachdaten unter `tmp_path` im Container so gelesen wird wie hier.

## 8. Befunde unterwegs, benannt und nicht behoben

1. **`test_tesseract_reads_the_pixel_only_value_and_the_verdict_is_a_leak` ist mit tesseract 5.4.0 und den
   schnellen Sprachdaten dieses Rechners rot**, vor wie nach dieser Arbeit (gegen den Stand `cc02b5d`
   von `ci/` nachgemessen): der Scanner liest das Bild ohne Verweigerung und findet den Wert nicht.
   Im Container läuft 5.5.0; ob der Fall dort grün ist, zeigt nur der Lauf.
2. **Die Zeitgrenze von `run_group` in `ci/zoo/build_ci.py` und `build_mrc.py` endet unter Windows nicht.**
   `kill_group` tut dort nichts, das folgende `process.wait()` wartet für immer. Gemessen: der erste
   Aufruf von `build_ci.py` mit dem hiesigen `soffice.com` hing über zehn Minuten, weil die Profiladresse
   `file://C:\...` unter Windows nicht gilt (`build_mrc.py` schreibt `file:///C:/...`). Betrifft nur die
   Entwicklermaschine; im Abbild stimmen Adresse und Gruppenende. Die zwei Prozesse dieses Laufs
   (`soffice.com`, `soffice.bin`) habe ich selbst beendet.
3. **Das OCR-Kind hat keinen Weg, den Grund zu nennen.** Die Antwort trägt `verdict`, `hints`, `words`;
   ob eine Seite wegen fehlender Sprachdaten, wegen des Datenordners oder wegen eines Fehlers im Index
   ungelesen blieb, sieht der Betreiber nicht. Ein Vertragswechsel, deshalb nicht angefasst.
4. **`ci/soffice_gate.py` und `ci/corpus/build_testset.py` nennen bei einer fehlenden Sprache nur
   `exit1`** und nicht die Sprache. Verweigert wird, benannt nicht.
5. **Drei `soffice.bin`-Prozesse eines anderen Strangs** (PID 9852, 16460, 7296, gestartet am 22.12.)
   standen vor, während und nach meinen Läufen; nicht angefasst.
