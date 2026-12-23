---
phase: quick-261223-kxs
plan: 01
subsystem: testing
tags: [leak-zoo, pdf, filters, lzw, predictor, named-destinations, revisions, groupwatch]
status: complete

requires:
  - phase: 04-07
    provides: "ci/zoo/proof.py mit den Kanälen und der geteilte Leser unpacked_pieces"
  - phase: quick-261223-gzr
    provides: "ci/zoo/glyphs.py: gezeichneter Text aus den Bytes über die ToUnicode-Zuordnung"
  - phase: 02-26
    provides: "sandbox/groupwatch.py, die Gruppenwache der Kinder"
provides:
  - "Der Rohstromkanal liest jede Textfilterkette der Norm (ASCIIHex, ASCII85, LZW, RunLength, Ketten, Prädiktoren) oder verweigert benannt; Bildfilter sind benannt und nie eine Verweigerung"
  - "names_dests liest Namensbaum und Katalog-Verzeichnis getrennt (catalog_dests, name_tree_dests); neue Klasse Z21 pdf_catalog_dests (Stufe A, LibreOffice)"
  - "pdf_revisions liest die gezeichnete Schrift der ersten Revision über die Glyphen-Map"
  - "Gruppenwache: ein unlesbarer Eintrag ist Sichtverlust (AT_ENTRY); killpg-EPERM verlässt weder Wache noch child._kill_group noch reap_group"
affects: [04-18, 04-21, phase-5, sandbox.yml]

actuals:
  tokens: 30942
  tasks: 4
  commits: 5
plan_head_before: e712b49cbcfb27cf8ff6e1917398da838ee8db64
plan_head_after: de10e0c6f741a24ce8572746ef03eb679e1988ed

tech-stack:
  added: []
  patterns:
    - "Alles oder verweigern: ein Strom, den der Leser nicht öffnen kann, ist eine benannte Verweigerung des Kanals, nie ein stilles Übergehen; Pixel sind die benannte Ausnahme, weil sie dem Bildkanal gehören"
    - "Zwei Formen eines Fundorts werden getrennt und erklärt gelesen; eine Bibliothek, die entweder/oder liest, ist kein Leser für beide"

key-files:
  created:
    - ".planning/quick/261223-kxs-kanaele-lesen-alles-oder-verweigern/MESSUNGEN.md"
    - ".planning/quick/261223-kxs-kanaele-lesen-alles-oder-verweigern/measure_streams.py"
    - ".planning/quick/261223-kxs-kanaele-lesen-alles-oder-verweigern/measure_dests.py"
    - ".planning/quick/261223-kxs-kanaele-lesen-alles-oder-verweigern/measure_revision_glyphs.py"
  modified:
    - "ci/zoo/proof.py"
    - "ci/zoo/classes.json"
    - "ci/zoo/build_ci.py"
    - "ci/zoo/manifest.stage_a.json"
    - "ci/zoo/check_manifest.py"
    - "ci/zoo/recipes/stage_a.md"
    - ".github/workflows/sandbox.yml"
    - "backend/src/pii_redaction_backend/sandbox/groupwatch.py"
    - "backend/src/pii_redaction_backend/sandbox/reaper.py"
    - "backend/src/pii_redaction_backend/workers/child.py"
    - "backend/tests/test_zoo_class_proof.py"
    - "backend/tests/test_zoo_glyphs.py"
    - "backend/tests/test_zoo_manifest.py"
    - "backend/tests/test_zoo_audit_runs.py"
    - "backend/tests/test_container_zoo_build.py"
    - "backend/tests/test_groupwatch.py"
    - "backend/tests/test_reaper.py"
    - "backend/tests/test_child.py"

key-decisions:
  - "Bildfilter (DCT, JPX, CCITT, JBIG2) sind nie eine Verweigerung: 31 DCT- und 5 CCITT-Ströme in 14 von 23 echten Korpusdateien, eine Verweigerung hätte die meisten echten Scans ungültig gemacht; ihre Pixel liest der Bildkanal"
  - "DecodeParms hinter einer Referenz werden über die Bytes aufgelöst (wie glyphs.py Objekte findet): eine echte Korpusdatei schreibt sie so, eine Verweigerung hätte gesunde Dateien getroffen; ein /Filter hinter einer Referenz bleibt eine Verweigerung (kein Beleg im Korpus)"
  - "names_dests trägt drei Lesungen in fester Reihenfolge (Baum erklärt, Katalog erklärt, Bibliothekssicht), das Muster von page_labels; das Tor der neuen Klasse zählt die erklärte Katalog-Lesung allein"
  - "pdf_revisions liest gezeichnete Schrift nur für die ERSTE Revision (die per Bauart eine ganze Datei ist); der angehängte Teil nennt Objekte des Altbestands und würde allein gelesen fast jede echte inkrementelle Speicherung verweigern (an der Zoo-Fixture gemessen); seine gezeichnete Schrift liest der Rohstromkanal über die ganze Datei"
  - "Ein EPERM/EACCES am stat eines Gruppenmitglieds ist Sichtverlust, kein Skip: ein undumpbares Kind (prctl, ohne Privileg) wäre sonst unsichtbar und eine Flut sähe aus wie eine Gruppe von eins"

patterns-established:
  - "Gegenleser je Filterform: jede gepackte Fixture muss pypdf lesen können, sonst beweist sie nichts; zwei gemessene pypdf-Grenzen (EarlyChange 0, Prädiktor nach LZW) sind als solche im Test festgehalten, ihre lesbaren Zwillinge halten die jeweils andere Hälfte"

metrics:
  duration: "ein Arbeitstag (23.12.2026)"
  completed: "2026-12-23"
---

# Quick 261223-kxs: Kanäle lesen alles oder verweigern , Zusammenfassung

Vier stumme Stellen geschlossen, jede zuerst gemessen, jede mit rotem Test belegt, jede
Umsetzung mit Mutationen beschossen (16 Mutationen über drei Runden plus die 7 roten
Vorher-Läufe der Gruppenwache; 2 überlebten zunächst und wurden mit schärferen Tests
gefangen, 1 hängt beweisbar im Ring-Test). Messprotokoll: MESSUNGEN.md neben dieser Datei.

## Vorher gegen Nachher (nichts geschrumpft)

| Messgröße | Vorher | Nachher |
|---|---|---|
| check_manifest --strict | entries=28 findings=0 open=1, Exit 1 | entries=29 findings=0 open=1, Exit 1 (+Z21) |
| Vollsuite | 4516 passed, 373 skipped, Exit 0 | 4547 passed, 378 skipped, Exit 0 |
| Verweigerungen des Rohstromkanals auf 31 echten Dateien (Zoo 8 + Korpus 23) | 0 (aber 36 Ströme still übergangen) | 0 (nichts mehr still: Bildfilter benannt, Referenz-Parms aufgelöst) |

Die 5 neuen Skips sind die Containerfälle der neuen Klasse Z21 (Datei entsteht nur im Lauf).
Die 4 Tore (ruff-Vollsatz, ruff format, pyright basic, vulture) sind grün.

## Messwerte je Kanal (vorher → nachher)

1. **pdf_raw_stream, übergangene Ströme.** Zoo (8 Dateien, 326 Ströme): nichts übergangen,
   vorher wie nachher. Korpus (23 echte Dateien, 526 Ströme): vorher still übergangen
   ausschließlich Bildfilter (31× DCTDecode in 14 Dateien, 5× CCITTFaxDecode in 2);
   nachher sind sie benannt (IMAGE_FILTERS) und ausdrücklich keine Verweigerung. Kein
   ASCIIHex/ASCII85/LZW/RunLength im Korpus; die Filter sind trotzdem umgesetzt (Entscheid
   im Auftrag) und je Form einzeln gegen pypdf als Gegenleser gemessen. Zwei gemessene
   pypdf-7.0.0-Grenzen: EarlyChange 0 wird ignoriert (Tabellenindex 511 fest) und der
   Prädiktor nach LZW wird verwürfelt; beide im Test als Messwert festgehalten.
   Beschädigt/zu groß/unbekannter Filter: vorher still, nachher Verweigerung mit
   Stromnummer. de-vermerk-01.pdf trägt /DecodeParms als Referenz an zwei Flate-Bildern:
   wird über die Bytes aufgelöst (0 Verweigerungen auf echten Dateien).
2. **names_dests.** Datei mit beiden Zielformen: vorher las pypdf (und damit der Kanal) NUR
   das Katalog-Verzeichnis, der Baumwert war stumm. Nachher trägt das Ziel beide Werte
   (Baum-Lesung, Katalog-Lesung, Bibliothekssicht). Neue Klasse Z21 pdf_catalog_dests
   (Stufe A, LibreOffice, ExportBookmarksToPDFDestination); ihr Bau-Tor zählt die Treffer
   der erklärten Katalog-Lesung allein (1/1/0 an der Fixture). Tabelle 29 → 30 Einträge.
3. **pdf_revisions.** Eine erste Revision in der echten Schreibform von Word/LibreOffice
   (Glyphennummern, ToUnicode, gepackter Inhalt): vorher where={} ohne Verweigerung (der
   Durchrutscher), roh (False, False), während pdf_raw_stream denselben Wert über die Map
   fand. Nachher: `pdf_revisions:first drawn text of object 3`. Die drei eingefrorenen
   Revisions-Dateien finden ihre Slots unverändert über Bytes (first stream 3 / second /
   first).
4. **Gruppenwache (e).** Vorher: EPERM/EACCES am stat eines Mitglieds wurde still
   übersprungen (Zählung um eins zu klein je Eintrag); killpg-EPERM verließ
   groupwatch._kill_group, child._kill_group und reap_group als Ausnahme (die Wache vor
   reap_group, der Timeout-Weg statt ChildTimeout, der finally-Block vor dem Einsammeln).
   Nachher: SightLost am neuen Ort entry (ganze errno-Tafel am Mitglied gemessen: nur
   ENOENT/ESRCH bleiben ein Skip, EPERM/EACCES sind Sichtverlust, alles andere Skip wie
   vorher); die drei Kill-Stellen unterdrücken PermissionError und das Einsammeln läuft.
   7 rote Tests vorher, ESRCH-Zwilling als Positivkontrolle war schon grün.

## Abweichungen vom Auftrag

- Rule-1-Abweichung (gleiches Muster, beim Beleg von (e) gefunden): dieselbe
  killpg-EPERM-Lücke steckte auch in workers/child.py::_kill_group und
  sandbox/reaper.py::reap_group; beide mit rotem Test belegt und mit derselben
  Ein-Zeilen-Härtung geschlossen.
- Die geschmiedete Befund-Fixture der Audit-Tests (test_zoo_audit_runs) baute auf der
  ASCII85-Lücke auf, die Aufgabe (1) schließt; sie baut jetzt auf einem fehlenden
  /PageLabels (die eine ehrlich stumme Form, die die Primitiven noch hergeben).
- Zwei Urteiländerungen an bestehenden Tests, beide härter, keine weicher: ein
  beschädigter Inhaltsstrom ist jetzt eine Verweigerung des Rohstromkanals (der bekannte
  Punkt (d) aus quick 261223-gzr, dort ausdrücklich als „wenn rot, Fall umschreiben"
  vorgemerkt), und eine leere, vollständige Flate-Map heißt „names no character" statt
  „does not unpack" (sie entpackt jetzt wirklich).

## Offen

- Der CI-Beleg steht aus (nicht gepusht): der Containerlauf baut Z21 zum ersten Mal
  (ZOO-BUILD erwartet entries=16 ok=16) und misst das Bau-Tor an echter LibreOffice; die
  Messannahme (26.2.4.2 schreibt das Katalog-Verzeichnis) stammt aus der Messung vom
  23.12.2026 der Vorsitzung.
- recipes/stage_a.md folgt der ASCII-Schreibweise der Bestandsdatei (ae/oe/ue), abweichend
  von der Umlaut-Regel, um die Datei nicht zweisprachig zu machen.

## Selbstprüfung: BESTANDEN

- Alle vier Aufgaben umgesetzt, je roter Test zuerst (13 + 5 + 2 + 2 + 2 Fälle rot gesehen).
- Commits e712b49..de10e0c: 5, alle als street1983nk, kein "closes #N".
- check_manifest --strict und Vollsuite nachher grün bzw. Exit 1 mit dem bekannten offenen
  Z07-Eintrag; Läufe in Dateien mit echtem Exit-Code (pytest_vorher.txt, pytest_nachher.txt
  im Sitzungs-Scratch, Zahlen hier übernommen).
