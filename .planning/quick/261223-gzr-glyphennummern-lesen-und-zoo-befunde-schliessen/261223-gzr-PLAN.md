---
phase: quick-261223-gzr
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - ci/zoo/glyphs.py
  - ci/zoo/proof.py
  - ci/zoo/classes.json
  - ci/zoo/open_findings.json
  - ci/zoo/manifest.stage_a.json
  - ci/zoo/manifest.stage_b.json
  - ci/zoo/recipes/stage_a.md
  - ci/zoo/recipes/stage_b.md
  - backend/tests/test_zoo_glyphs.py
  - backend/tests/test_zoo_class_proof.py
  - backend/tests/test_zoo_positive_controls.py
autonomous: true
requirements: []
user_setup: []

must_haves:
  truths:
    - "pdf_raw_stream findet einen Wert, der nur als Glyphennummern im Seiteninhalt steht, über die ToUnicode-Zuordnung der Schrift, in den Dateien von Z02, Z06 und P1, und zwar allein gefragt"
    - "Ein Wert, der als zwei Zeichenketten mit Positionssprung gezeichnet ist, wird gefunden"
    - "Eine Schrift, die der Kanal nicht entschlüsseln kann, führt zur Verweigerung mit Grund, sobald der Wert an der unlesbaren Stelle stehen könnte, und nie zu einem stillen sauber"
    - "pdf_structure liest den Titel eines Lesezeichens als eigenes Ziel; Begründung an ISO 32000-1 und an der Datei"
    - "Z04 ist mit einem Werkzeug gebaut, das nachweislich einen Namensbaum nach 7.7.4 und 7.9.6 schreibt, oder der Punkt ist mit Beleg angehalten"
    - "Kein Kanal ist aus einem Tabelleneintrag genommen"
    - "Jede Urteilsänderung an einer bestehenden Datei steht einzeln im SUMMARY; keine ist weicher"
    - "check_manifest --strict vorher (entries=23 findings=0 open=6) und nachher mit Zahlen"
  artifacts:
    - path: "ci/zoo/glyphs.py"
      provides: "Leser des gezeichneten Textes aus den Bytes, ohne pypdf und ohne den Textausleser von pdfminer"
    - path: "ci/zoo/proof.py"
      provides: "pdf_raw_stream fragt den gezeichneten Text, pdf_structure liest /Outlines"
---

<objective>
Die fünf benannten offenen Befunde des Leck-Zoos schließen, indem die Kanäle stärker werden und
nicht die Tabelle schwächer (Entscheid der Hauptsitzung vom 23.12.2026 in Vertretung des Owners).

Nicht angefasst: der bekannte Punkt (d), dass pdf_raw_stream beschädigte Ströme still überspringt;
pyproject.toml, uv.lock, .github/. Kein Docker, kein Push.
</objective>

<tasks>

<task type="auto" tdd="true">
<name>Aufgabe 1: pdf_raw_stream liest Glyphennummern</name>
<action>Ursache an den Dateien messen (Stufe A lokal mit LibreOffice nach den Rezepten von build_ci.py
gebaut, Stufe B eingefroren). Rote Tests: Type0 mit zwei Byte, einfache Schrift mit einem Byte, Wert
über zwei Zeichenketten, ohne Wert, ohne ToUnicode, kaputte, fremde und lückenhafte CMap,
beschädigter Strom, alter Stand, herrenloser Strom; je Negativprobe eine Positivkontrolle. Dann der
Leser, dann die Mutationen, dann eine Gegenprobe an fremden Dateien mit einer dritten Engine.</action>
<done>Z02, Z06 und P1 vom Kanal allein gefunden, Einträge geschrieben, Befunde entfernt.</done>
</task>

<task type="auto" tdd="true">
<name>Aufgabe 2: pdf_structure liest die Überschrift, wo Word sie ablegt</name>
<action>An der Spezifikation und an der Datei entscheiden, ob outlines ein fünftes Ziel ist. Roter
Test, Fix, Mutationen.</action>
<done>Z01 bewiesen, Eintrag geschrieben, Befund entfernt.</done>
</task>

<task type="auto" tdd="true">
<name>Aufgabe 3: Z04 mit echtem Namensbaum</name>
<action>Messen, welches verfügbare Werkzeug einen Namensbaum schreibt; mit ihm bauen, Rezept
festhalten, einfrieren.</action>
<done>pypdf liest das benannte Ziel aus /Names /Dests, Eintrag geschrieben, oder Halt mit Beleg.</done>
</task>

<task type="auto">
<name>Aufgabe 4: Tore, Zusammenfassung, Zeile in STATE</name>
<action>ruff, ruff format, pyright, vulture, check_manifest, Vollsuite mit echtem Exit-Code aus der
Datei.</action>
<done>SUMMARY.md und eine Zeile in der Quick-Tabelle von STATE.md.</done>
</task>

</tasks>
