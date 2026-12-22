---
phase: quick-261223-ocl
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - ci/zoo/proof.py
  - ci/zoo/build_mrc.py
  - backend/src/pii_redaction_backend/workers/index_ocr.py
  - backend/tests/test_zoo_ocr_languages.py
  - backend/tests/test_container_zoo_mrc.py
  - backend/tests/test_index_ocr_worker.py
  - backend/tests/test_container_ocr_languages.py
  - .planning/quick/261223-ocl-fehlende-ocr-sprache-ist-verweigerung/FINDINGS.md
autonomous: true
requirements: []
user_setup: []

must_haves:
  truths:
    - "Es steht mit Quelle da, was tesseract bei einer fehlenden Sprache tut: Exit-Code, Meldung auf stderr, -l a+b mit einer und mit beiden fehlenden Sprachen, --list-langs; gemessen an 5.4.0 dieses Rechners mit eigenen Datenordnern im Scratch, gelesen im Quelltext von 5.5.0, der Version im Abbild"
    - "Jede Stelle in ci/, backend/src und backend/tests, die der Leseengine eine Sprache übergibt, ist mit Namen erfasst, und ein Test wird rot, wenn eine neue dazukommt"
    - "Der Bildkanal von ci/zoo/proof.py verweigert mit dem Namen der Sprache, wenn eine Sprache von OCR_LANGUAGES nicht geladen werden kann, bevor er ein Urteil abgibt; die Prüfung sitzt an der einen Stelle, die die Engine zum Lesen startet, und kein Aufrufer bekommt an ihr vorbei einen Text"
    - "Der zweite Leser (tests/test_container_zoo_mrc.py, eigener Aufruf) verweigert ebenfalls, mit einem anderen Messweg als der Kanal"
    - "Das Produkt (workers/index_ocr.py, MuPDFs eingebautes Tesseract mit deu+eng+fra) hat dasselbe Loch; es ist mit Fundstelle gemeldet und geschlossen: eine Seite, die mit fehlender Sprache gelesen würde, bekommt verdict failed und image_text_unread, nie ok"
    - "Erst roter Test, dann Fix, je Seite (Harness, zweiter Leser, Produkt)"
    - "Mutationen: die Sprachprüfung fällt weg; sie prüft nur die erste Sprache; sie wertet eine fehlende Sprache als Warnung statt als Verweigerung. Jede einmal rot gesehen"
    - "Was erst der Containerlauf zeigt, steht mit dem Erkennungszeichen eines Fehlschlags da"
  artifacts:
    - path: "ci/zoo/proof.py"
      provides: "Sprachprüfung vor jeder Lesung der Bild-OCR, Verweigerung mit Grund"
    - path: "backend/src/pii_redaction_backend/workers/index_ocr.py"
      provides: "Sprachprüfung vor der OCR einer Seite, fail-closed"
---

<objective>
Den Befund 1 aus dem Nachtrag von Plan 04-14 (MRC-Schritt, "Befunde unterwegs") schließen:
eine fehlende Sprache der Bild-OCR ist still. `proof.ocr` ruft `tesseract -l deu+eng`; fehlt
`deu.traineddata`, endet tesseract mit Exit 0 und liest mit `eng` allein. Ein Prüfgerät, das
mit halber Sprache "gelesen, nichts gefunden" meldet, kann ein Leck übersehen.

Dazu die Frage des Auftrags, ob dasselbe Loch im Produkt besteht, und wenn ja, der Fix dort.

Nicht angefasst: ci/zoo/classes.json, ci/zoo/open_findings.json, pyproject.toml, uv.lock,
sandbox.yml, die Tesseract-Installation dieses Rechners.
</objective>

<tasks>

<task type="auto">
<name>Aufgabe 1: Belegen, was tesseract und MuPDF bei einer fehlenden Sprache tun</name>
<action>Eigene Datenordner im Scratch (TESSDATA_PREFIX): vollständig, ohne deu, ohne eng, leer,
deu als leere und als abgeschnittene Datei. tesseract 5.4.0 dieses Rechners je Fall messen
(Exit, stdout, stderr, --list-langs). Quelltext von 5.5.0 lesen und zitieren
(src/ccmain/tessedit.cpp, src/tesseract.cpp, src/api/baseapi.cpp). Dasselbe für
page.get_textpage_ocr von PyMuPDF 2.1. Alle Aufrufstellen suchen.</action>
<done>FINDINGS.md Abschnitt 1 bis 3.</done>
</task>

<task type="auto" tdd="true">
<name>Aufgabe 2: Der Bildkanal und sein zweiter Leser verweigern</name>
<action>Rote Tests an einer nachgestellten Engine an der Prozessgrenze (jeder Weg in die Engine:
probe, Kanal, ocr, Erzeuger der MRC-Klasse, Scanner des Eval-Harness, zweiter Leser), das
Inventar der Aufrufstellen, zwei Containerfälle an der echten Engine. Dann der Fix.</action>
<done>Rot vorher, grün nachher, Mutationen gefangen.</done>
</task>

<task type="auto" tdd="true">
<name>Aufgabe 3: Das Produkt verweigert</name>
<action>Roter Test am OCR-Kind (workers/index_ocr.py), dann der Fix; ein Containerfall an der
echten Engine und den echten Sprachdaten des Abbilds.</action>
<done>Rot vorher, grün nachher, Mutationen gefangen.</done>
</task>

<task type="auto">
<name>Aufgabe 4: Tore, Zusammenfassung, Zeile in STATE</name>
<action>ruff, ruff format, pyright (auch Plattform Linux), vulture, check_manifest, Vollsuite mit
und ohne Auswahl, echte Exit-Codes aus Dateien.</action>
<done>SUMMARY.md, eine Zeile in der Quick-Tabelle von STATE.md.</done>
</task>

</tasks>
