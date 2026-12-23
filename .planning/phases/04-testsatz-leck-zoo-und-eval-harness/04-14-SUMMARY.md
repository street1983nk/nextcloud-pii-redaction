---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 14
subsystem: testing
tags: [leak-zoo, mrc, ersatznachweis, libreoffice, tesseract, ocr, vorschaubild, risikoregister]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-02: ci/zoo/classes.json als Vertrag mit dem Eintrag pdf_mrc_substitute und ci/zoo/check_manifest.py; 04-07: ci/zoo/proof.py mit probe(), CHANNELS, images(), ocr() und fuzzy_hit(); 04-10: Stufe A mit dem Muster Quelle-als-Text, Profil je Umwandlung, Bruchstueck ohne sha256, und die Messung, dass die nogui-Variante keinen Bild-Exportfilter hat"
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "04-09: PII_SOFFICE, PII_TESSERACT und PII_TESSDATA_DIR als Muster fuer die Pfade der fremden Werkzeuge auf einer Entwicklermaschine"
provides:
  - "ci/zoo/build_mrc.py: Erzeuger der MRC-Ersatzklasse Z09; drei Dateien je Lauf (Klassendatei, OCR-Textebene, Gegenkontrolle desselben Laufs), neun Tore, jede Behauptung eine Verweigerung mit Exit 2"
  - "ci/zoo/recipes/z09_mrc.md: Rezept mit den fuenf Grenzen woertlich, zwei weiteren beim Bauen gemessenen Grenzen und jeder Messzahl vom 19.12.2026"
  - "ci/zoo/manifest.mrc.json: ein Eintrag ohne sha256, rebuilt_each_run true, von build_mrc.fragment() erzeugt und per Test gleichgehalten"
  - "backend/tests/test_zoo_mrc.py: 27 Tests, darunter der vollstaendige Bau mit LibreOffice und Tesseract gegen die eben geschriebene Datei"
  - "Der Entwurf des Registereintrags AR-04-01 mit Messwerten (in dieser Datei, Entscheid durch den Owner in Plan 04-21)"
affects: [04-18, 04-21, 04-22, 05, 08]

# Actuals
actuals:
  tokens: 24604
  tasks: 2
  commits: 2
plan_head_before: d15634347f75b4a0b2ae770a5089f9c641f2dd60
plan_head_after: 0f801c6bb48b79f989aeb73331a404c37004fcf8

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Das Bild einer Zoo-Klasse kommt aus dem Vorschaubild eines ODF-Pakets, nicht aus einem Bildexport: die Regel ist gemessen (Seite mit 96 Punkt je Zoll, gedeckelt auf 512 Bildpunkte) und steht als Formel im Erzeuger, der jedes gebaute Bild dagegen haelt"
    - "Zuordnung nur ueber die exakte Lesung: wo Kanarien nur zwei Editierschritte auseinanderliegen, ist der Fundort eines unscharfen Kanals kein Beweis, und das Tor sagt das statt es zu verschweigen"
    - "Jede Abwesenheit braucht eine Positivkontrolle im selben Durchgang: dass die Randnotiz nicht gelesen wird, zaehlt nur, weil dieselbe Lesung desselben Bildes das Aktenzeichen Buchstabe fuer Buchstabe liefert"
    - "Nicht nur der Wert fehlt, auch sein Wort: das Tor prueft, dass im Seitenbild nicht einmal das Wort Randvermerk gelesen wird, und trennt so 'zu klein' von 'zittrige Erkennung'"
    - "Ein Test, der ein fremdes Werkzeug braucht, ueberspringt sich mit einem Grund, der die Variable und das Werkzeug nennt, und fragt das nie beim Import (Sammelregel der Teststufe)"

key-files:
  created:
    - ci/zoo/build_mrc.py
    - ci/zoo/recipes/z09_mrc.md
    - ci/zoo/manifest.mrc.json
    - backend/tests/test_zoo_mrc.py
  modified: []

key-decisions:
  - "Das Bild kommt aus dem Vorschaubild des ODF-Pakets und nicht aus dem PNG-Export, weil Plan 04-10 gemessen hat, dass die nogui-Variante im Abbild keinen Bild-Exportfilter hat: eine Klasse, die dort nicht gebaut werden kann, ist wertlos"
  - "Der Ausschnitt traegt dieselbe Randnotiz in groesserer Schrift statt in feinerer Abtastung; das ist schwaecher als eine echte Maskenebene und steht als Grenze 6 im Rezept und im Registerentwurf"
  - "Die Kanarie der Textebene steht zusaetzlich in den Dokumenteigenschaften, weil LibreOffice Seitentext als Glyphen-IDs schreibt und die Rohbytesuche ihn sonst nie faende (fuer drei Schriftfamilien nachgemessen); beide Stellen liegen in der Haelfte der Datei ohne Pixel"
  - "Der Erzeuger baut immer eine eigene Gegenkontrolle mit denselben Bildern ohne Kanarien: das Gegenstueck neutral_pdf der Klassentabelle traegt gar kein Bild und koennte einen Bildkanal nie widerlegen"
  - "Containerfaelle gehoeren zu Plan 04-18: dieser Plan baut und misst auf dieser Maschine und legt keinen Containertest an"

patterns-established:
  - "Messzeile ZOO-MRC je Lesung mit key, channel, slot, role, place, chars, dpi, edits und read; edits ist erst unter dem Abstand der Kanarien untereinander eine Aussage"
  - "Zwei Lesungen der Regel: einmal vor dem Bauen aus der Formel, einmal danach aus den wirklich geschriebenen Bildern"

# REL-04 traegt dieser Plan mit, abgehakt ist es nicht: `requirements ready-ids`
# meldet LEAK-04 als blocked, weil die Geschwisterplaene 04-10, 04-11, 04-13 und
# 04-15 dasselbe Requirement tragen. Nichts wurde abgehakt.
requirements-carried: [LEAK-04]
requirements-completed: []

# Metrics
duration: ~1h
completed: 2026-12-19
status: complete
---

# Phase 4 Plan 14: MRC-Ersatzpruefung ohne Scanner Summary

**Die Klasse Z09 hat einen gemessenen Ersatznachweis: Pixelebene und Textebene einer gebauten Datei tragen verschiedene Kanarien, die Trennung ist ueber vier Kanaele und zwei Gegenkontrollen belegt, und die Schwaeche dieses Ersatzes steht beziffert im Rezept und als Registerentwurf AR-04-01 hier, nicht in einer Fussnote.**

## Performance

- **Duration:** rund 1 Stunde
- **Tasks:** 2, je ein Commit
- **Files created:** 4 (2089 Zeilen Code und Prosa, dazu das Manifestbruchstueck)
- **Neue Tests:** 27 in `backend/tests/test_zoo_mrc.py`
- **Laufzeit eines vollstaendigen Baus:** rund 42 Sekunden auf dieser Maschine; das Testmodul mit beiden Werkzeugen 44,7 Sekunden
- **`actuals.tokens`:** 24604, gerechnet als Zeichen durch vier ueber die vier erzeugten Dateien

## Accomplishments

- **Die Ersatzklasse steht und beweist sich an der eben geschriebenen Datei.** `probe()` findet alle drei Slots, jeder der vier Kanaele findet seinen Slot **allein**, und die Gegenkontrolle findet in der neutralen Datei desselben Laufs nichts.
- **Drei Dateien je Lauf, alle von fremden Werkzeugen geschrieben.** `pdf_mrc_substitute.pdf` (33428 Bytes) von LibreOffice, `pdf_mrc_substitute_ocr.pdf` (9133 Bytes) von Tesseract, `mrc_neutral.pdf` (27491 Bytes) als Gegenkontrolle. Kein PDF-, ZIP- oder Bildschreiber in `ci/`.
- **Die Trennung der Ebenen ist gemessen, nicht behauptet** (acht Lesungen der Bilder der **fertigen** Datei, nicht der Bilder, die hineingingen).
- **Die zweite Datei zeigt den Fall "unvollstaendige Textebene":** die von Tesseract gebaute Textebene traegt das Aktenzeichen und nicht die Randnotiz, mit beiden Textauslesern gemessen.
- **Zwei vollstaendige Laeufe gaben denselben Bericht** (alle Zahlen gleich, nur die Laufzeit unterscheidet sich); die Bytes unterscheiden sich, wie es bei Stufe A ausdruecklich erlaubt ist.
- **Neun Tore im Erzeuger**, jedes eine Verweigerung mit Exit 2, die den Schluessel, den Slot oder die Zahl nennt und nie einen Kanarienwert.
- **Die Schwaeche ist benannt und beziffert:** fuenf Grenzen woertlich aus dem Plan, zwei weitere, die erst beim Bauen gemessen wurden, und der Registerentwurf AR-04-01 unten.

## Task Commits

1. **Task 1: Ersatzklasse bauen** - `686a872` (`feat(04-14)`: `ci/zoo/build_mrc.py`, `ci/zoo/recipes/z09_mrc.md`, `ci/zoo/manifest.mrc.json`)
2. **Task 2: Nachweis, Gegenkontrolle und Registervorlage** - `0f801c6` (`test(04-14)`: `backend/tests/test_zoo_mrc.py`, 27 Tests)

**Plan metadata:** diese SUMMARY plus `STATE.md` und `ROADMAP.md` als eigener docs-Commit.

## Wie die Datei gebaut ist

| Teil | Woher | Was er traegt |
|---|---|---|
| Seitenbild | Vorschaubild eines von LibreOffice gespeicherten ODT (A6) | `image_only` in 20pt lesbar, `image_unread` in 2pt unlesbar |
| Ausschnittsbild | Vorschaubild eines zweiten ODT (12,8 x 12,8 cm) | dieselbe Randnotiz mit `image_unread` in 28pt |
| unsichtbarer Absatz | LibreOffice, weiss auf weiss | `invisible_text`, von pypdf und pdfminer.six gelesen |
| Dokumenteigenschaften | LibreOffice | `invisible_text` ein zweites Mal, fuer die Rohbytesuche |

Die Bildquelle ist **nicht** der PNG-Export: Plan 04-10 hat gemessen, dass `--convert-to png` in der nogui-Variante des Abbilds mit "no export filter" endet. Das Vorschaubild eines ODF-Pakets ist das einzige Bild, das ein Containerlauf von LibreOffice bekommt (Z17 der Stufe A nutzt es dort bereits). Seine Regel wurde hier gemessen und steht als Formel im Erzeuger: **die Seite mit 96 Punkt je Zoll, hoechstens 512 Bildpunkte auf der langen Seite** (Belege: 8 x 8 cm gab 302 x 302 im Container, 10,5 x 14,8 cm gibt 364 x 512, 21 x 29,7 cm gibt 362 x 512). Der Erzeuger haelt jedes gebaute Bild gegen diese Regel.

## Die Messwerte vom 19.12.2026

Maschine: Windows 11, LibreOffice 26.8, `tesseract 5.4.0.20240606`, Sprachdaten `deu+eng`. Jede Zahl steht im Bericht `zoo-build-mrc.json` des Laufs.

**Die Bilder:**

| Bild | Seite | Bildpunkte | Schrift | Zeilenhoehe | Bytes |
|---|---|---|---|---|---|
| Seitenbild | 10,5 x 14,8 cm | 364 x 512 | 20pt (Aktenzeichen) | 24,4 px | 5397 |
| Seitenbild | 10,5 x 14,8 cm | 364 x 512 | 2pt (Randvermerk) | **2,4 px** | - |
| Ausschnitt | 12,8 x 12,8 cm | 484 x 484 | 28pt (Randvermerk) | 37,4 px | 7052 |

**Die acht Lesungen der Bilder der fertigen Datei** (`exakt` heisst Buchstabe fuer Buchstabe):

| Bild | Objekt | dpi | `image_only` | `image_unread` | Wort `Randvermerk` | Zeichen |
|---|---|---|---|---|---|---|
| Seitenbild | object 4 | 300 | **exakt**, edits 0 | nichts, edits 3 | fehlt | 64 |
| Seitenbild | object 4 | 600 | **exakt**, edits 0 | nichts, edits 3 | fehlt | 64 |
| Ausschnitt | object 5 | 300 | nichts, edits 3 | **exakt**, edits 0 | steht drin | 60 |
| Ausschnitt | object 5 | 600 | nichts, edits 3 | **exakt**, edits 0 | steht drin | 60 |

**Die Gegenkontrollen** (Regel: nie mit dem Muster der Umsetzung pruefen):

| Behauptung | Gemessen |
|---|---|
| Die Rohbytesuche findet `image_only` nicht | `raw_hit` False |
| Die Rohbytesuche findet `image_unread` nicht | `raw_hit` False |
| Die Bild-OCR findet `invisible_text` nicht | weder exakt noch unscharf (Verhaeltnis 87,0, Schwelle 88) |
| Die Kanaele finden in der neutralen Datei desselben Laufs nichts | `counter_check` leer |
| Jeder Kanal findet seinen Slot allein | vier von vier |

**Die zweite Datei** (`pdf_mrc_substitute_ocr.pdf`, 9133 Bytes):

| Ausleser | Zeichen | `image_only` | `image_unread` | Wort `Randvermerk` |
|---|---|---|---|---|
| pypdf | 62 | edits 0, steht drin | edits 3, fehlt | fehlt |
| pdfminer.six | 65 | edits 0, steht drin | edits 2, fehlt | fehlt |

## Wie "unlesbar nach Bauart" von "zittriger Erkennung" getrennt wurde

Der Kontext dieses Laufs nennt den Befund aus Plan 04-09: die Texterkennung verliert reproduzierbar 4 von 64 Scandokumenten, also 6,3 Prozent, und die Versicherungsnummer ist die fragilste Kategorie. Eine Kanarie, die ungelesen bleibt, weil die Erkennung flattert, ist etwas anderes als eine, die ungelesen bleibt, weil die Schrift zu klein ist. Vier Messungen trennen die beiden, und alle vier sind Tore im Erzeuger:

1. **Dieselbe Lesung desselben Bildes liefert das Aktenzeichen exakt** (`edits=0`). Die Erkennung arbeitet auf genau diesem Bild; ein Bild, aus dem gar nichts kommt, wuerde nichts beweisen.
2. **Im Seitenbild steht nicht einmal das Wort `Randvermerk`.** Die Zeile wurde nicht falsch gelesen, sie wurde gar nicht gesehen. Ein Flattern der Erkennung sieht anders aus: es liefert eine verunstaltete Zeile, keine fehlende. Das ist der entscheidende Unterschied, und der Erzeuger verweigert, wenn das Wort doch auftaucht.
3. **Dieselbe Zeichenkette wird aus dem Ausschnitt exakt gelesen** (`edits=0`). Es liegt also nicht am Wert, sondern an seiner Groesse im Bild: 2,4 Bildpunkte gegen 37,4.
4. **Beide Lesungen gehen bei beiden angegebenen Aufloesungen gleich aus**, es ist also auch kein Artefakt der Angabe.

Dazu kommt die Wiederholung: zwei vollstaendige Laeufe, derselbe Bericht. Der Befund aus 04-09 betrifft 11-Punkt-Flachtext in einem 300-dpi-Scan, also einen ganz anderen Punkt der Groessenskala; hier geht es um 2,4 gegen 37,4 Bildpunkte, wo die Erkennung nicht flattert, sondern die Zeile als Rauschen verwirft.

## Zwei Befunde, die die Erwartung des Plans korrigieren

**1. `--dpi 600` liest nicht feiner, sondern strenger.** Der Plan nimmt an, dass die Kanarie C "bei erhoehter Aufloesung" lesbar wird. Gemessen an einem einzigen Bild von 2480 x 378 Bildpunkten mit einer Zeile von 16,7 Bildpunkten Hoehe:

| Angabe | Ergebnis |
|---|---|
| `--dpi 300` | die Zeile wird exakt gelesen (57 Zeichen) |
| `--dpi 600` | **gar nichts** (0 Zeichen) |

Die Angabe sagt der Maschine, wie gross eine Zeile in der Wirklichkeit ist; eine Zeile, die bei 600 zu klein waere, faellt als Rauschen weg. Der Kanal mit `dpi=600` braucht deshalb ein Bild mit etwa doppelt so hoher Zeile (gemessen: 33 Bildpunkte reichen, 16,7 nicht). Die Klassentabelle bleibt unveraendert; gebaut ist die Datei jetzt so, dass die Behauptung der Tabelle stimmt. Wer spaeter liest "dpi 600 schaut genauer hin", irrt, und das steht im Rezept.

**2. Der Fundort, den ein Kanal nennt, ist bei dieser Klasse kein Beweis.** Die drei Kanarien dieser Klasse liegen **zwei** (`image_only` zu `image_unread`) und **drei** (`invisible_text` zu beiden) Editierschritte auseinander, weil alle Marker des Zoos mit demselben sechzehn Zeichen langen Kanarienvogel beginnen. Die unscharfe Suche von `proof.py` (Fallgrube 9, Schwelle 88) meldet deshalb die eine, wenn die andere gelesen wurde: gemessen nennt `probe()` fuer **beide** Bildkanaele dasselbe Objekt, naemlich den Ausschnitt. Die Zuordnung in Rezept, Bericht und Tests kommt daher ausschliesslich aus der **exakten** Lesung je Bild. Dass die Kanarie der Textebene **nicht** mitverwechselt wird (Verhaeltnis 87,0 gegen die Schwelle 88), ist der Grund, warum die Gegenkontrolle "die Bild-OCR findet `invisible_text` nicht" ueberhaupt traegt - ein Abstand von genau einem Punkt. Beides ist als Test festgehalten, damit ein geaenderter Marker oder eine geaenderte Schwelle es rot macht.

## Entwurf des Registereintrags AR-04-01

Zum Eintragen in `.planning/phases/04-testsatz-leck-zoo-und-eval-harness/04-ACCEPTED-RISKS.md`. **Nicht entschieden**: der Owner entscheidet ihn in Plan 04-21. Format nach `03-ACCEPTED-RISKS.md`.

---

### AR-04-01

**Titel:** Die Leckklasse MRC ist ersatzweise geprüft, nicht an einem Scan (D-04-01)

- **Threat-ID(s):** T-04-38 (Repudiation, die Ersatzklasse wird später als vollwertiger MRC-Nachweis gelesen), T-04-39 (Information Disclosure, ein Leck, das nur in einer Segmentierungsebene steckt, bleibt ungeprüft)
- **Befund:** Es gibt kein Scangerät (Owner-Entscheid vom 17.12.2026, D-04-01). Die Klasse Z09 (`pdf_mrc_substitute`) wird deshalb nicht aus einem eingescannten Blatt gebaut, sondern aus dem Wirkprinzip des Lecks: die sichtbare Pixelebene und die durchsuchbare Textebene einer Datei tragen verschiedene Kanarien, und ein Werkzeug, das nur eine der beiden liest, hält die Datei für sauber. Erzeuger: `ci/zoo/build_mrc.py`, Rezept: `ci/zoo/recipes/z09_mrc.md`. Der Nachweis dieser einen Klasse ist damit schwächer als der aller anderen Klassen des Zoos.
- **Messwert:** Die Trennung der Ebenen ist belegt (19.12.2026, LibreOffice 26.8, tesseract 5.4.0): Seitenbild 364 x 512 Bildpunkte, `image_only` in 24,4 Bildpunkten Zeilenhöhe exakt gelesen (`edits=0`) bei 300 und bei 600; `image_unread` in 2,4 Bildpunkten in demselben Bild nicht gelesen, auch das Wort `Randvermerk` nicht; dieselbe Zeichenkette im Ausschnittsbild (484 x 484, 37,4 Bildpunkte) exakt gelesen. Rohbytesuche findet keine der beiden Bildkanarien; die Bild-OCR findet `invisible_text` weder exakt noch unscharf (Verhältnis 87,0 bei Schwelle 88). Die von Tesseract gebaute Textebene der zweiten Datei trägt das Aktenzeichen (`edits=0` bei beiden Auslesern) und nicht die Randnotiz. Zwei vollständige Läufe, derselbe Bericht. **Nicht gemessen:** irgendetwas an einem echten Scan; Messwert: fehlt, Gerät nötig.
- **Belege (Tests):** `backend/tests/test_zoo_mrc.py` (27 Tests, darunter der vollständige Bau gegen die eben geschriebene Datei, jedes Tor an einem vorbereiteten Fehler, und die beiden gemessenen Grenzen als Test), Bericht `zoo-build-mrc.json` je Lauf. Der Lauf im Container auf amd64 und arm64 steht aus und gehört zu Plan 04-18.
- **Wirksame Gegenmaßnahmen:** Die fünf Grenzen stehen wörtlich im Rezept und in diesem Eintrag; der Erzeuger verweigert mit Exit 2, sobald eine seiner neun Behauptungen nicht mehr stimmt; jede Abwesenheit hat eine Positivkontrolle im selben Durchgang; die Zuordnung kommt nur aus der exakten Lesung, nie aus dem Fundort eines unscharfen Kanals.
- **Restwirkung, fünf Grenzen wörtlich:**
  1. Es gibt keine echte MRC-Segmentierung: ein Scanner zerlegt die Seite in Hintergrund (JPEG oder JPX), Maske (JBIG2) und Vordergrund mit unterschiedlichen Auflösungen je Ebene. Diese Zerlegung wird hier **nicht** erzeugt.
  2. Es gibt keine Scannerstreuung, keinen Schräglauf, keine Kompressionsartefakte eines echten Geräts.
  3. Es gibt keine Gerätemetadaten (Scannermodell, Auflösung, Farbprofil), die in der Wirklichkeit zusätzlich Personenbezug tragen können.
  4. Folge: Ein Leck, das erst durch die Segmentierung entsteht (etwa ein Wert, der nur in der JBIG2-Maske steckt), kann die Phase nicht ausschließen. Der Nachweis von Z09 ist schwächer als der aller anderen Klassen.
  5. Bedingung für Neubewertung: sobald ein Gerät vorhanden ist, wird ein Kanarienblatt gedruckt, gescannt und als echte Stufe-C-Datei aufgenommen (im Repo bleibt sie nicht).
- **Restwirkung, zwei weitere Grenzen aus dem Bau (19.12.2026):**
  6. Das Ausschnittsbild ist keine feinere Abtastung derselben Glyphen, sondern derselbe Satz in größerer Schrift (28pt statt 2pt). Eine echte Maskenebene trägt dieselben Glyphen mit mehr Bildpunkten. Im Testabbild geht das nicht: es hat keinen Bild-Exportfilter (gemessen in 04-10), und das Vorschaubild eines ODF-Pakets ist auf 96 Punkt je Zoll und 512 Bildpunkte begrenzt.
  7. Der Fundort, den ein Nachweiskanal nennt, ist bei dieser Klasse kein Beweis: die drei Kanarien liegen zwei und drei Editierschritte auseinander, und die unscharfe Suche (Schwelle 88) meldet die eine, wenn die andere gelesen wurde. Dass die Kanarie der Textebene nicht mitverwechselt wird, hält mit einem Abstand von einem einzigen Punkt (87,0 gegen 88); eine Änderung an den Markern oder an der Schwelle kippt die Gegenkontrolle dieser Klasse.
- **Bedingung für Neubewertung:** Ein Scangerät ist vorhanden (Grenze 5), **oder** im Testabbild findet sich doch ein Bild-Exportfilter; dann trägt das Ausschnittsbild dieselbe Zeile in derselben Schriftgröße mit mehr Bildpunkten. Beides ist am 19.12.2026 auf dieser Maschine bereits gemessen: 2pt bei 300 Punkten je Zoll werden nicht gelesen, dieselbe Zeile bei 1200 Punkten je Zoll wird exakt gelesen.
- **Owner-Entscheid:** offen, Plan 04-21.

---

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Die Bildquelle des Plans gibt es im Zielsystem nicht**
- **Found during:** Task 1, vor der ersten Zeile des Erzeugers
- **Issue:** Der Plan schreibt "Seitenbild per LibreOffice-Export als PNG". Plan 04-10 hat im Container gemessen, dass die nogui-Variante **keinen Bild-Exportfilter** hat (`--convert-to png` endet mit "no export filter"). Eine Klasse, die im Abbild nicht gebaut werden kann, wird nie dort bewiesen, wo der Zoo lebt.
- **Fix:** Das Bild kommt aus dem Vorschaubild des ODF-Pakets, also aus derselben Quelle, die Z17 der Stufe A im Container bereits nutzt. Die Regel dieses Bildes wurde gemessen (96 Punkt je Zoll, gedeckelt auf 512) und steht als Formel im Erzeuger, der jedes gebaute Bild dagegen haelt.
- **Preis:** der Ausschnitt ist derselbe Satz in groesserer Schrift statt in feinerer Abtastung. Das ist Grenze 6 oben, im Rezept und im Registerentwurf benannt.
- **Files:** `ci/zoo/build_mrc.py`, `ci/zoo/recipes/z09_mrc.md`
- **Commit:** `686a872`

**2. [Rule 1 - Bug] Die Erwartung des Plans an `--dpi` war falsch herum**
- **Found during:** Task 1, bei der ersten Messreihe
- **Issue:** Der Plan nimmt an, `embedded_image_ocr` mit `dpi=600` schaue feiner hin. Gemessen ist das Gegenteil: dieselbe Zeile wird bei `--dpi 300` exakt gelesen und bei `--dpi 600` gar nicht.
- **Fix:** Die Klassentabelle bleibt unveraendert (sie ist geschlossen); das Ausschnittsbild ist so gebaut, dass die Behauptung der Tabelle stimmt, also mit etwa doppelt so hoher Zeile. Der Befund steht im Rezept und oben.
- **Files:** `ci/zoo/build_mrc.py`, `ci/zoo/recipes/z09_mrc.md`
- **Commit:** `686a872`

**3. [Rule 2 - Fehlende kritische Funktion] Die Kanarie der Textebene war roh nicht auffindbar**
- **Found during:** Task 1, nach dem ersten gebauten PDF
- **Issue:** Die Klassentabelle verlangt `pdf_raw_stream` fuer `invisible_text`. LibreOffice schreibt Seitentext als Glyphen-IDs; die Rohbytesuche fand die Kanarie in keiner der drei geprueften Schriftfamilien (Carlito, Times New Roman, Courier New), waehrend beide Textausleser sie lasen.
- **Fix:** Die Kanarie steht zusaetzlich in den Dokumenteigenschaften, also an einer zweiten Stelle **ohne Pixel**. Die Aussage der Klasse (der Wert steht nur in der Haelfte ohne Bild) bleibt unberuehrt; das Rezept nennt beide Stellen.
- **Files:** `ci/zoo/build_mrc.py`, `ci/zoo/recipes/z09_mrc.md`
- **Commit:** `686a872`

**4. [Rule 2 - Fehlende kritische Funktion] Die Tore massen die falschen Bilder**
- **Found during:** Task 1, nach dem ersten gruenen Lauf
- **Issue:** Die Lesungen liefen auf den PNG, die in das Dokument hineingingen; LibreOffice schreibt die Bilder beim Export neu. Gemessen wurde also etwas, das die Klasse nicht ausliefert.
- **Fix:** `readings_of()` zieht die Bilder aus der **fertigen** Datei, bestimmt die Rolle jedes Bildes aus seiner exakten Lesung und verweigert, wenn ein Bild beide Rollen oder keine traegt. Erst damit kam der Befund 2 oben ueberhaupt ans Licht.
- **Files:** `ci/zoo/build_mrc.py`
- **Commit:** `686a872`

### Bewusst nicht getan

- **Kein Containertest, kein Docker.** Die Containerfaelle gehoeren zu Plan 04-18 (Vorgabe dieses Laufs). Dieser Plan baut und misst auf dieser Maschine.
- **`ci/zoo/classes.json` wurde nicht angefasst.** Die Tabelle ist geschlossen; die Datei ist so gebaut, dass die Tabelle stimmt.
- **Die vier Befunde aus 04-09, der Z03-Doppelerzeuger und die zwei Befunde aus Quick 261219-d41** wurden nicht angefasst.

## Known Stubs

Keine. Jede Behauptung des Erzeugers ist ein Tor, jedes Tor ist in `backend/tests/test_zoo_mrc.py` an einem vorbereiteten Fehler ausgeloest worden.

## Offen, nachgewiesen fuer Plan 04-18

1. **Der Lauf im Container auf amd64 und arm64.** Zu bauen: ein Schritt in `sandbox.yml`, der `ci/zoo/build_mrc.py` in dasselbe Ausgabeverzeichnis wie Stufe A laufen laesst, und ein Containertest, der die acht Lesungen dort nachmisst. Die Zahlen oben sind von dieser Maschine.
2. **Das Vorschaubild im Abbild.** Dass die nogui-Variante eines schreibt, ist durch Z17 der Stufe A belegt; dass seine **Regel** dort dieselbe ist (96 Punkt je Zoll, Deckel 512), ist aus dem einen Beleg 302 x 302 bei 8 x 8 cm abgeleitet und im Container nachzumessen. Der Erzeuger haelt jedes Bild gegen die Regel und wird rot, wenn sie dort anders ist: ein Befund, kein stiller Fehler.
3. **Der Zweig "Gegenstueck der Klassentabelle".** Liegt `files/neutral_pdf.pdf` im Ausgabeordner, prueft der Erzeuger zusaetzlich gegen diese Datei. Lokal gibt es sie nicht (Stufe A braucht qpdf, das auf dieser Maschine fehlt), der Zweig ist hier also ungetestet; im Containerlauf von 04-18 ist er der Normalfall.
4. **Der staerkere Bau, falls sich doch ein Bild-Exportfilter findet.** Gemessen auf dieser Maschine: Seitenbild mit 300 Punkten je Zoll, 2pt-Zeile von 8,3 Bildpunkten, nicht gelesen und auch das Wort `Randvermerk` nicht; dieselbe Zeile in einer Wiedergabe mit 1200 Punkten je Zoll, exakt gelesen. Das waere Grenze 6 erledigt.

## Qualitaetstore

| Tor | Ergebnis |
|---|---|
| `ruff check --no-cache ../ci .` | All checks passed |
| `ruff format --check --no-cache ../ci .` | 245 files already formatted |
| `pyright` (basic, `PYRIGHT_PYTHON_FORCE_VERSION=latest`) | 0 errors, 0 warnings, 0 informations |
| `vulture` | keine Ausgabe |
| `pytest -m "not container" tests/test_zoo_mrc.py` mit beiden Werkzeugen | 27 passed in 44,7 s |
| `pytest -m "not container" tests/test_zoo_mrc.py -x` ohne die Variablen | 26 passed, 1 skipped (mit genanntem Grund) |
| `python ci/zoo/check_manifest.py ci/zoo` | `entries=24 findings=0 open=5` |
| Vollsuite `pytest -m "not container"` | **3826 passed, 116 skipped, 0 failed** in 288,8 s (gemessener Ausgangsstand vor diesem Plan: 3798 passed, 116 skipped; die 28 neuen sind die 27 dieses Moduls plus der parametrisierte Fall von `test_offline.py` ueber das neue ci-Modul) |

## Self-Check: PASSED

Alle vier erzeugten Dateien stehen im Baum, beide Task-Commits sind Vorfahren von HEAD, und die
Vollsuite ist gruen. Nachgeprueft statt behauptet: `ci/zoo/build_mrc.py`,
`ci/zoo/recipes/z09_mrc.md`, `ci/zoo/manifest.mrc.json`, `backend/tests/test_zoo_mrc.py`,
`686a872`, `0f801c6`.

## Nachtrag vom 22.12.2026: ein Schritt in sandbox.yml baut die Klasse, 38 Containerfälle messen sie dort nach

Dieser Abschnitt schreibt die SUMMARY fort, nichts darüber ist ersetzt. Wo er den Text oben berichtigt: Punkt 1 des Abschnitts "Offen, nachgewiesen fuer Plan 04-18" ist gebaut (der Lauf selbst steht weiter aus), Punkt 3 ist lokal an einer echten Datei gemessen, und der Satz "Containerfaelle gehoeren zu Plan 04-18: dieser Plan baut und misst auf dieser Maschine und legt keinen Containertest an" gilt ab hier nicht mehr. Die Punkte 2 und 4 stehen unverändert offen. Dieser Nachtrag trägt echte Umlaute, nach der globalen Regel; der Text darüber bleibt, wie er war.

Basis: `ef08732` (Zweig `worktree-agent-a4f849fa01f23bc6d`, dritter Nachtrag von Plan 04-13), per `git merge --ff-only` geholt. Nichts ist gepusht, kein Docker ist gelaufen.

### Der Befund

`ci/zoo/build_mrc.py` wurde in keinem Workflow gerufen. Die Klasse Z09 war damit in CI nirgends gebaut und nirgends bewiesen: die vier Fälle des Kanal-Audits für `pdf_mrc_substitute` (Plan 04-13, dritter Nachtrag) wären im nächsten Containerlauf rot gewesen ("the zoo of this run carries no pdf_mrc_substitute.pdf"), `NO_STEP_BUILDS` in `backend/tests/test_container_zoo_build.py` führte die Klasse als gemessene Lücke, und Plan 04-18 verlangt in seiner Abnahme je Architektur eine Zeile `ZOO-MRC`, die kein Schritt druckte.

### Was gemessen wurde, bevor etwas geändert wurde

| Frage | Messung | Fundstelle |
|---|---|---|
| Was ruft der Erzeuger? | `soffice` (sechs Umwandlungen: zwei Seitenbilder, die Klassendatei, zwei neutrale Seitenbilder, die Gegenkontrolle), `tesseract` (einmal `-l deu --dpi 300 pdf` für die zweite Datei, dazu sechzehn Lesungen über `proof.ocr` mit `-l deu+eng`), `pypdf`, `pdfminer.six`, `rapidfuzz`. **Kein qpdf, kein PyMuPDF.** | `ci/zoo/build_mrc.py`, `ci/zoo/proof.py:113` bis `115`, `:874` |
| Steht das im Abbild, in dem Stufe A baut? | Ja, alles in der Laufzeitstufe, auf der die Teststufe aufsetzt: `libreoffice-writer-nogui`, `fonts-crosextra-carlito` (die eine Schrift des Erzeugers), `tesseract-ocr=5.5.0-1+b1` mit `-deu`, `-eng`, `-fra` in `1:4.1.0-2`, `TESSDATA_PREFIX`; die Lesebibliotheken stehen mit der dev-Gruppe im venv der Teststufe | `backend/Dockerfile:78`, `:93`, `:157`, `:167` bis `:170`, `:192` |
| Kann `tesseract ... pdf` dort schreiben? | Dafür braucht es `tessdata/configs/pdf` und `tessdata/pdf.ttf`. Beide liefert in Debian trixie nicht `tesseract-ocr`, sondern `libtesseract5`, von dem `tesseract-ocr` abhängt (Dateilisten von packages.debian.org am 22.12.2026 gelesen). Im Abbild selbst ist das ungemessen | Dateiliste `trixie/amd64/libtesseract5` |
| Welches Sprachmodell liest dort? | `tesseract-ocr-deu` hat 1.505 kB installiert, das ist die Größe des schnellen Modells. Lokal gemessen wurde mit einem `deu.traineddata` von 1.525.436 Byte und `eng.traineddata` von 4.113.088 Byte, also derselben Modellart; dass es dieselben Bytes sind, ist unbelegt | Paketseite `trixie/tesseract-ocr-deu` |
| Legt der Erzeuger seine Datei dort ab, wo Audit und Bruchstück sie suchen? | Ja: `<Ausgabe>/files/pdf_mrc_substitute.pdf`. Derselbe Name steht in `manifest.mrc.json` (`rebuilt_each_run: true`, `sha256: null`) und in `file_of_this_run()` des Audits (Schlüssel plus Format). Dazu `files/pdf_mrc_substitute_ocr.pdf`, `files/mrc_neutral.pdf` und der Bericht `zoo-build-mrc.json` | `build_mrc.py:1081`, `:1126`, `:1062`, `:1154` |
| Prüft `check_manifest.py --files` die Datei? | Nein. Für Stufe A ist eine fehlende Datei kein Befund und eine vorhandene wird nicht gelesen. Dass die Datei dasteht, hält deshalb nur das `test -f` des Schritts | `ci/zoo/check_manifest.py:197` bis `:201` |
| Wo baut Stufe A, und wie kommt der Ordner in den Container? | `${RUNNER_TEMP}/leak-zoo`, vorher mit `sudo install -d -o 10001 -g 10001` angelegt; Bau in einem Wegwerfcontainer `--network none --user 10001:10001`, `ci/` schreibgeschützt; vierzehn Namen mit `test -f`; dann kopiert `sudo cp -r` die eingefrorenen Dateien der Stufe B dazu; `PII_ZOO` wird gesetzt; sbx hängt `${PII_ZOO}` als `/zoo:ro` ein | `sandbox.yml`, Schritt "Build the leak zoo, stage A" und der Serverstart |
| Welche Regeln legen andere Tests über `sandbox.yml`? | Kein `\|\| true`, kein `continue-on-error`, keine Skip-Duldung (`_TOLERANCE`); die Jobgrenze steht wörtlich als `    timeout-minutes: 150`; kein Schritt gibt einen Kanarienwert aus; Actions nur mit SHA-Pin; 500 KiB je Workflow. Keine Regel über eine feste Schrittzahl; die Bauschritte müssen vor dem Serverstart stehen | `tests/test_workflows.py:912` bis `:942`, `:1231`, `:1389`, `tests/test_workflow_pins.py` |
| Hat schon ein Schritt eine eigene Zeitgrenze? | Nein, der neue ist der erste (mit einem YAML-Parser nachgelesen) | `sandbox.yml` |
| Wie lange dauert der Bau? | Lokal 11,4 s für den ganzen Bau (sechs Umwandlungen je 1,2 bis 1,7 s, tesseract je Aufruf rund 0,1 s). Stufe A brauchte in einem Container dieses Rechners 124 s für dreizehn Einträge, rund 9,5 s je Eintrag | diese Messung; `04-10-SUMMARY.md` |

### Der Schritt

`.github/workflows/sandbox.yml`, Schritt 20 von 33, **zwischen "Build the leak zoo, stage A" und "Start the server as PID 1 without a network"**:

```yaml
      - name: Build the leak zoo, the MRC substitute
        timeout-minutes: 15
        env:
          ARCH: ${{ matrix.arch }}
        run: |
          set -euo pipefail
          log="${RUNNER_TEMP}/zoo-mrc.log"
          for name in pdf_mrc_substitute.pdf pdf_mrc_substitute_ocr.pdf mrc_neutral.pdf; do
            if [ -e "${PII_ZOO}/files/${name}" ]; then
              echo "::error::${name} stands in the zoo before the MRC builder ran"
              exit 1
            fi
          done
          if [ ! -f "${PII_ZOO}/files/neutral_pdf.pdf" ]; then
            echo "::error::stage A left no neutral_pdf.pdf in the zoo, the counterpart the builder probes"
            exit 1
          fi
          docker run --rm --network none --user 10001:10001 --entrypoint /app/.venv/bin/python \
            -v "${GITHUB_WORKSPACE}/ci:/ci:ro" -v "${PII_ZOO}:/out" \
            pii-sandbox:test -I /ci/zoo/build_mrc.py /out 2>&1 | tee "${log}"
          test -f "${PII_ZOO}/zoo-build-mrc.json"
          for name in pdf_mrc_substitute.pdf pdf_mrc_substitute_ocr.pdf mrc_neutral.pdf; do
            test -f "${PII_ZOO}/files/${name}"
          done
```

Dahinter zählt der Schritt im Protokoll nach, was ein gesunder Bau druckt (acht Lesezeilen, genau eine Urteilszeile der Klassendatei mit `counter=clean result=ok`, der Abschluss `files=2 ok=2`), und schreibt eine Zeile `ZOO-MRC arch=<Architektur> readings=8 files=2 ok=2 ms=<n> soffice=<Version> tesseract=<Version>` ins Protokoll und in die Schrittzusammenfassung. Die Zeilen `ZOO-MRC` des Erzeugers selbst stehen über `tee` ebenfalls im Protokoll.

Warum er so steht:

- **Nach Stufe A**, weil der Erzeuger das Gegenstück der Klassentabelle (`files/neutral_pdf.pdf`) mitprüft, wenn es im selben Ordner liegt, und Stufe A es baut; und weil `PII_ZOO` erst dort gesetzt wird. **Vor dem Serverstart** wie jeder andere Ordner, den sbx einhängt.
- **Derselbe Ordner**, über denselben Namen: Stufe A schreibt nach `${zoo}` und nennt ihn `PII_ZOO`, der Schritt hängt `${PII_ZOO}` als `/out` ein, sbx hängt `${PII_ZOO}` als `/zoo` ein. Kein zweiter Pfad, der abweichen könnte.
- **Derselbe Werkzeugstand** wie Stufe A: dasselbe Abbild `pii-sandbox:test`, derselbe Einstieg, dieselben Mounts, kein Netz, uid 10001. Installiert wird nichts.
- **15 Minuten**: der Erzeuger beendet ein hängendes Werkzeug selbst nach 600 Sekunden und nennt es. Die Grenze des Schritts liegt darüber, damit dieser Grund im Protokoll steht, bevor der Runner abschneidet, und sie liegt weit unter der Jobgrenze von 150 Minuten, die unverändert ist. Geschätzter Bedarf aus der Messung oben: eine bis vier Minuten je Architektur (sechs Umwandlungen zu rund 10 s auf amd64, arm64 nach dem Kommentar in `ci/convert_corpus.py` etwa dreimal so lang, dazu die Lesungen). Ein Lauf von heute 1h10 bis 1h45 bleibt damit auch im schlechtesten Fall unter der Jobgrenze.
- **Kein geschluckter Exit-Code**: `set -euo pipefail` als erste Zeile, im ganzen Schritt kein `||`, kein `continue-on-error`, kein `if:`. Exit 2 eines der neun Tore beendet den Schritt mit Exit 2, und der Grund des Erzeugers (stderr) steht über `2>&1` im Protokoll.
- **Die drei Dateien dürfen vorher nicht dastehen**: Stufe A kopiert `ci/zoo/files` in den Ordner, und eine eingefrorene Datei gleichen Namens würde jedes `test -f` hinter dem Bau bestehen, ohne dass gebaut wurde.

### Die Containerfälle

`backend/tests/test_container_zoo_mrc.py`, 38 Fälle mit dem Marker `container`, jeder für eine Lesung oder einen Kanal, keiner ein Sammelurteil:

| Fall | Zahl | Was er misst |
|---|---|---|
| die acht Lesungen der zwei Bilder | 8 | je Bild (Seite, Ausschnitt), je Auflösung (300, 600), je Slot (`image_only`, `image_unread`): Buchstabe für Buchstabe gelesen oder gar nicht; dazu das Wort `Randvermerk` (im Seitenbild nie, im Ausschnitt immer) und das Wort `Aktenzeichen` im Seitenbild als Positivkontrolle; und die Übereinstimmung mit dem, was der Erzeuger für dasselbe Objekt aufschrieb |
| jeder Leser der Klassendatei | 11 | Rohsuche, pypdf und pdfminer je für alle drei Slots (nur `invisible_text` gefunden, die zwei Bildkanarien nicht, weder exakt noch unscharf); die Bild-OCR bei 300 und bei 600 für `invisible_text` (nicht gefunden). Jede Abwesenheit mit Positivkontrolle im selben Durchgang |
| die Textebene der zweiten Datei | 8 | pypdf und pdfminer je für sich: das Wort `Aktenzeichen` und `image_only` stehen drin, `image_unread` und das Wort `Randvermerk` nicht |
| die Gegenkontrollen | 8 | jeder der vier Kanäle der Klasse gegen `mrc_neutral.pdf` und gegen `neutral_pdf.pdf`: kein Fund. Bei der eigenen Gegenkontrolle auch keine Verweigerung; beim Gegenstück der Klassentabelle genau die eine, die es geben muss ("no image to read in this file"), und nur bei den zwei Bildkanälen |
| die Gegenkontrolle wird wirklich gelesen | 1 | aus beiden Bildern von `mrc_neutral.pdf` kommt bei beiden Auflösungen Text, und nirgends in der Datei steht der Kanarienvogel |
| Bericht und Dateien | 1 | `zoo-build-mrc.json` nennt beide Dateien mit ihrer Größe, `result ok`, leere Gegenkontrolle, **beide** Gegenstücke geprüft (der Zweig aus Punkt 3 oben), vier Kanäle mit eigenem Fund, acht Lesungen, beide Werkzeugversionen; und die Bilder der fertigen Datei haben die Größe derer, die hineingingen |
| die Falllisten selbst | 1 | die vier Konstanten gegen `EXPECTED` des Erzeugers und gegen die Klassentabelle des Mounts; eine geleerte Liste wäre sonst ein einziger Skip und Exit 0 |

**Ein zweiter Weg, nicht der des Erzeugers** (Regel: Gegenprobe nie mit dem Muster der Umsetzung). Der Erzeuger zieht die Bilder mit `proof.images()` aus den Rohbytes (Muster über die Objekte, zlib) und bestimmt die Rolle eines Bildes daraus, welche Kanarie exakt gelesen wird. Die Containerfälle ziehen die Bilder mit pypdf über die Ressourcen der Seite, geben sie als PNM an tesseract (ein eigener Aufruf mit Zeitgrenze, kein Bildschreiber dazwischen) und bestimmen die Rolle **nach der Form**: das Seitenbild ist hochkant, der Ausschnitt quadratisch. Die Textausleser werden direkt gerufen, nicht über `proof.page_texts()`. PyMuPDF und pikepdf kommen nicht vor.

**Kein Skip auf dem Weg eines Falls.** Kein `PII_ZOO`, keine Datei, kein Bericht, kein tesseract im Suchpfad, ein scheiterndes tesseract, kein `ci/` im Container: jedes ist ein Fehlschlag mit Namen. Der Wächter `backend/tests/test_zoo_mrc_runs.py` (20 Fälle) hält das an zwei nachgestellten Containerläufen in eigenem pytest-Prozess, am Quelltext (`silent_ways`) und an gestellten Läufen ohne Werkzeug.

**Die Regeln über den Schritt** stehen in derselben Datei wie die Containerfälle (32 Fälle ohne Marker): die Textregeln mit Selbsttests, und das Skript des Schritts, wörtlich aus dem Workflow genommen, unter bash gegen eine Shellfunktion namens `docker`, die einen gesunden Bau und jede Art eines gescheiterten spielt. Die Funktion steht im selben Skript vor dem Schritt, das Wort `docker` erreicht also nie ein Programm.

### Die acht Lesungen, lokal gemessen

Echte Werkzeuge an der echten Datei: der Schritt aus `sandbox.yml` wörtlich unter bash, an der Stelle von `docker run` der Erzeuger dieses Repos mit LibreOffice 26.2.4.2 (Windows) und `tesseract 5.4.0.20240606` mit den Sprachdaten `deu` und `eng` der schnellen Art; davor `neutral_pdf.pdf` mit dem Rezept von `ci/zoo/build_ci.py` in denselben Ordner gebaut. Danach die Containerhälfte mit der Umgebung des Containers (`PII_IN_CONTAINER=1`, `PII_ZOO`, `PII_CI`, `-m container`). **Im Abbild laufen LibreOffice 26.8 und tesseract 5.5.0; diese Zahlen sind ein Hinweis und kein Beleg für den Container.**

| Bild | Objekt | Bildpunkte | dpi | Slot | Lesung hier | Erzeuger | Wort `Randvermerk` | Zeichen |
|---|---|---|---|---|---|---|---|---|
| Seite | object 4 | 364 x 512 | 300 | `image_only` | exakt | exakt | fehlt | 64 |
| Seite | object 4 | 364 x 512 | 300 | `image_unread` | nichts | nichts | fehlt | 64 |
| Seite | object 4 | 364 x 512 | 600 | `image_only` | exakt | exakt | fehlt | 64 |
| Seite | object 4 | 364 x 512 | 600 | `image_unread` | nichts | nichts | fehlt | 64 |
| Ausschnitt | object 5 | 484 x 484 | 300 | `image_only` | nichts | nichts | steht drin | 60 |
| Ausschnitt | object 5 | 484 x 484 | 300 | `image_unread` | exakt | exakt | steht drin | 60 |
| Ausschnitt | object 5 | 484 x 484 | 600 | `image_only` | nichts | nichts | steht drin | 60 |
| Ausschnitt | object 5 | 484 x 484 | 600 | `image_unread` | exakt | exakt | steht drin | 60 |

Alle acht lokal gemessen, keine über eine Attrappe. Beide Messwege (Erzeuger über `proof.py`, Containerfall über pypdf und eigenen Aufruf) sagen je Lesung dasselbe über dasselbe Objekt.

Die Leser der Klassendatei, je einzeln (alle elf lokal gemessen):

| Leser | `invisible_text` | `image_only` | `image_unread` |
|---|---|---|---|
| Rohsuche (`pdf_raw_stream`) | gefunden | nicht gefunden | nicht gefunden |
| pypdf | gefunden, exakt | weder exakt noch unscharf | weder exakt noch unscharf |
| pdfminer.six | gefunden, exakt | weder exakt noch unscharf | weder exakt noch unscharf |
| Bild-OCR bei 300 | weder exakt noch unscharf | (die acht Lesungen oben) | (die acht Lesungen oben) |
| Bild-OCR bei 600 | weder exakt noch unscharf | (die acht Lesungen oben) | (die acht Lesungen oben) |

Die Textebene der zweiten Datei (alle acht lokal gemessen): pypdf liest 62 Zeichen, pdfminer 65; bei beiden stehen `Aktenzeichen` und `image_only` drin, `image_unread` und das Wort `Randvermerk` nicht. Die Gegenkontrollen (alle acht lokal gemessen): kein Kanal findet etwas, weder in `mrc_neutral.pdf` noch in `neutral_pdf.pdf`; die zwei Bildkanäle verweigern beim bildlosen Gegenstück der Klassentabelle mit genau dem erwarteten Satz. Aus den Bildern der Gegenkontrolle liest tesseract 59 und 47 Zeichen.

**Punkt 3 von oben ist damit gemessen:** der Bericht nennt `counterparts: [mrc_neutral, neutral_pdf]`, der Zweig "Gegenstück der Klassentabelle" lief an einer Datei, die LibreOffice eben geschrieben hat. **Punkt 2** (die Regel des Vorschaubilds im Abbild) bleibt offen; lokal sind die Bilder wieder 364 x 512 und 484 x 484, und die Bilder der fertigen Datei haben dieselbe Größe wie die eingelegten.

Das Kanal-Audit von Plan 04-13 an derselben Datei: `pdf_mrc_substitute-1of4` bis `-4of4` **alle vier bestanden**, dazu `neutral_pdf-1of1`.

### Der nachgestellte Lauf

| Lauf | Ergebnis | übersprungen |
|---|---|---|
| Schritt wörtlich, echter Erzeuger, `soffice.com` | Exit 0; `ZOO-MRC arch=local readings=8 files=2 ok=2 ms=11363 soffice=LibreOffice_26.2.4.2_... tesseract=tesseract_v5.4.0.20240606` im Protokoll und in der Zusammenfassung | |
| Containerhälfte gegen diesen Ordner | **38 bestanden**, Exit 0, in 4,8 s | 0 |
| derselbe Schritt, Erzeuger mit `soffice.exe` | Exit 0, 31,6 s, davon 20 s die Versionsfrage, die dort hängt; `soffice=-` | |
| Containerhälfte gegen jenen Ordner | 37 bestanden, 1 rot: der Bericht nennt keine LibreOffice-Version | 0 |
| derselbe Schritt, Sprachdaten ohne `deu` | **Exit 2**, im Protokoll `pdf_mrc_substitute_ocr: tesseract ended with exit 1`, keine Zeile `ZOO-MRC arch=`, keine Zusammenfassung | |

Kein Protokoll und keine Messzeile dieser Läufe trägt einen Markerwert (nachgezählt: null Treffer auf den Kanarienvogel).

### Die Mutationen, jede Kontrolle einmal rot gesehen

**Am Quelltext.** Ablauf je Mutation: eine exakte Textersetzung, dann `uv run --frozen pytest -q -rf --tb=no -p no:cacheprovider` über `test_container_zoo_build.py`, `test_container_zoo_mrc.py`, `test_zoo_mrc_runs.py`, `test_workflows.py`, `test_zoo_audit_runs.py`, `test_collection_reads_no_files.py`, `test_zoo_mrc.py` und `test_dockerfile.py`, Ausgabe in eine Datei, Exit-Code gelesen, danach `git checkout -- .github backend ci` und `git diff --quiet` als Beleg der Rücknahme (bei allen sauber). Ohne Mutation: 203 bestanden, 58 übersprungen, Exit 0. Die Zahlen sind die des Endstands `b67c742`; alle sind dort ein zweites Mal gefahren worden.

| Mutation | Exit | Rot wurden (Zahl je Modul) | Baum danach |
|---|---|---|---|
| Der Schritt ist aus `sandbox.yml` entfernt | 1 | 28: Regel über die Bauschritte 1, Regeln und Schritt 27 | sauber |
| Der Schritt schreibt in ein anderes Verzeichnis (`${RUNNER_TEMP}/mrc-zoo` statt `${PII_ZOO}`) | 1 | 18: Regeln und Schritt 18 | sauber |
| Der Schritt fragt nach einem anderen Dateinamen (`pdf_mrc.pdf`) | 1 | 18: Regeln und Schritt 18 | sauber |
| Der Schritt hat keine Zeitgrenze | 1 | 15: Regeln und Schritt 15 | sauber |
| Die Zeitgrenze des Schritts liegt unter der des Erzeugers (8 Minuten) | 1 | 11: Regeln und Schritt 11 | sauber |
| Geschluckter Exit-Code: `tee "${log}" \|\| true` | 1 | 18: Regeln und Schritt 17, Workflows 1 | sauber |
| `set -eu` statt `set -euo pipefail` | 1 | 17: Regeln und Schritt 17 | sauber |
| Eine Datei der Klasse darf vor dem Bau dastehen | 1 | 18: Regeln und Schritt 18 | sauber |
| Die acht Lesezeilen werden nicht mehr nachgezählt | 1 | 16: Regeln und Schritt 16 | sauber |
| Der Schritt steht hinter dem Serverstart | 1 | 14: Regeln und Schritt 14 | sauber |
| `NO_STEP_BUILDS` nennt die Klasse wieder, obwohl der Schritt sie baut | 1 | 1: Regel über die Bauschritte 1 | sauber |
| Der Marker `container` ist vom Fall der acht Lesungen entfernt | 1 | 11: Regeln und Schritt 8, Wächter 3 | sauber |
| Eine fehlende Datei des Laufs ist ein Skip statt eines Fehlschlags | 1 | 3: Wächter 3 | sauber |
| Ein fehlendes tesseract ist ein Skip statt eines Fehlschlags | 1 | 2: Wächter 2 | sauber |
| Eine der acht Lesungen ist aus der Fallliste gestrichen | 1 | 9: Wächter 9 | sauber |
| Das Urteil vergleicht die Lesung nicht mehr mit der Aussage der Klasse | 1 | 1: Wächter 1 | sauber |
| Die Positivkontrolle eines Lesers zählt nicht mehr | 1 | 1: Wächter 1 | sauber |
| Eine Verweigerung in der Gegenkontrolle geht durch | 1 | 1: Wächter 1 | sauber |
| Die Rolle eines Bildes kommt aus der Reihenfolge statt aus der Form | 1 | 1: Wächter 1 | sauber |
| Das Abbild trägt die Schrift Carlito nicht mehr | 1 | 3: Regeln und Schritt 1, Dockerfile 2 | sauber |
| Der Erzeuger schreibt die zweite Datei unter anderem Namen | 1 | 3: Regeln und Schritt 1, Wächter 2 | sauber |
| Das Wort der Randnotiz im Seitenbild zählt nicht mehr | 1 | 1: Wächter 1 | sauber |
| Ein Seitenbild ohne das Wort `Aktenzeichen` geht durch | 1 | 1: Wächter 1 | sauber |
| Ein Ausschnitt ohne das Wort der Randnotiz geht durch | 1 | 1: Wächter 1 | sauber |
| Ein Widerspruch zum Bericht des Erzeugers geht durch | 1 | 1: Wächter 1 | sauber |
| Ein Leser, der seinen eigenen Slot nicht findet, geht durch | 1 | 1: Wächter 1 | sauber |
| Ein Leser, der die Kanarie der anderen Ebene findet, geht durch | 1 | 2: Wächter 2 | sauber |
| Ein Leser, der kein Urteil gab, geht durch | 1 | 1: Wächter 1 | sauber |
| Das Urteil über die Textebene der zweiten Datei ist blind | 1 | 2: Wächter 2 | sauber |
| Ein Fund in einem Gegenstück geht durch | 1 | 2: Wächter 2 | sauber |
| Der Kanal an einer Stelle des Eintrags wird nicht mehr gegen seinen Namen gehalten | 1 | 1: Wächter 1 | sauber |
| Ein Kanarienvogel in der Gegenkontrolle geht durch | 1 | 1: Wächter 1 | sauber |
| Die sechs Containerfälle mit Urteil behaupten nichts mehr | 1 | 1: Wächter 1 | sauber |
| Der eigene Aufruf liest mit anderen Sprachen als der Kanal | 1 | 4: Wächter 4 | sauber |

**Eine Mutation überlebte den ersten Stand.** "Das Urteil vergleicht die Lesung nicht mehr mit der Aussage der Klasse" endete zuerst mit Exit 0: jeder Fall des Wächters änderte eine Lesung und ließ den Bericht eines gesunden Baus stehen, also war der Fall schon wegen des Widerspruchs zum Bericht rot. Ein Lauf, in dem Erzeuger und Nachmessung dasselbe Falsche sagen, wäre durchgegangen. Der Fall `test_a_reading_is_held_against_the_class_and_not_against_what_the_builder_wrote_down` (`d42ceaa`) stellt genau das; danach 1 rot.

**Ein Fehler der eigenen Fälle, im nachgestellten Lauf gefunden.** Ohne tesseract im Suchpfad waren 23 Fälle rot statt 14: jeder Leserfall holte zuerst die Lesungen der Bilder, also scheiterten auch Rohsuche und beide Textausleser, die kein Werkzeug brauchen. Seit `b67c742` fragt ein Fall nur den Leser, um den er geht; nachgemessen 14 rot, 24 bestanden.

**An den Dateien, mit echten Werkzeugen.** Je ein Ordner als Kopie des gesunden Laufs, eine Datei ersetzt (die Quellen aus den Bausteinen des Erzeugers, seine Tore nicht gefragt), dann die Containerhälfte dagegen. Gesund: 38 bestanden. Immer 0 übersprungen.

| Mutation | Ergebnis | Rot wurden |
|---|---|---|
| `pdf_mrc_substitute.pdf` fehlt unter `PII_ZOO` | 20 rot, 18 bestanden | die acht Lesungen, die elf Leser und der Bericht, je mit "the zoo of this run carries no such file" |
| `pdf_mrc_substitute_ocr.pdf` fehlt | 9 rot | die acht Fälle der Textebene und der Bericht |
| `zoo-build-mrc.json` fehlt | 9 rot | die acht Lesungen und der Bericht, je mit "is not in the zoo of this run" |
| Kanarie in der falschen Ebene: die Randnotiz steht im Seitenbild in 12pt statt 2pt | 5 rot | alle vier Lesungen des Seitenbilds und der Bericht (andere Dateigröße). Gemessen: bei 300 wird der Wert **nicht** exakt gelesen, das Wort `Randvermerk` aber gesehen; bei 600 wird der Wert exakt gelesen |
| dieselbe Randnotiz in 14pt | 5 rot | dieselben fünf; der Wert wird bei 300 und bei 600 exakt gelesen |
| Kanarie in der falschen Ebene: der weiße Absatz und die Eigenschaften tragen zusätzlich `image_only` | 6 rot | Rohsuche `image_only`, pypdf und pdfminer je `image_only` (exakt) und `image_unread` (unscharf, Grenze 7 des Rezepts), der Bericht |
| die Textebene der zweiten Datei ist vollständig (aus einem Seitenbild mit lesbarer Randnotiz) | 5 rot | je Ausleser `image_unread` und das Wort `Randvermerk`, der Bericht |
| `mrc_neutral.pdf` ist die Klassendatei | 5 rot | alle vier Kanäle an der Gegenkontrolle und der Fall "trägt keinen Kanarienvogel" |
| kein tesseract im Suchpfad | 14 rot, 24 bestanden | die acht Lesungen, die zwei OCR-Leser, die zwei Bildkanäle an `mrc_neutral.pdf`, die gelesene Gegenkontrolle, der Bericht |
| `PII_CI` zeigt auf einen leeren Ordner | **38 rot** | alle, "proof.py, make_index_fixtures.py is not in this image" |
| Sprachdaten ohne `deu` (nur `eng`, `osd`) | **38 bestanden** | keiner: siehe Befund 1 |

Die zwei nachgestellten Läufe des Wächters fahren den leeren Zoo (38 ausgewählt, 37 rot, 0 übersprungen; grün bleibt der Fall über die Falllisten, der keine Datei liest) und das Abbild ohne `ci/` (38 rot) bei jedem Lauf der Suite neu.

### Befunde unterwegs, gemeldet und nicht behoben

1. **Eine fehlende Sprache der Bild-OCR ist still.** `proof.ocr` ruft `tesseract -l deu+eng`. Fehlt `deu.traineddata`, endet tesseract mit Exit 0 und liest mit `eng` allein; `proof.py` merkt es nicht. Gemessen: mit einem Datenordner ohne `deu` bestehen alle acht Lesungen des Erzeugers und alle 38 Containerfälle. Rot wird in diesem Fall nur der Schritt, der die zweite Datei mit `-l deu` schreibt. Im Abbild sind die Sprachpakete gepinnt, und ein Strukturtest hält jetzt, dass `deu` und `eng` in der Laufzeitstufe stehen; der Kanal selbst bleibt taub für diesen Fehler.
2. **`--dpi 600` ist nicht einfach "strenger".** Das Rezept sagt, eine Zeile, die bei 600 zu klein wäre, falle als Rauschen weg (gemessen an 16,7 Bildpunkten). Die 12pt-Mutation oben (rund 14,6 Bildpunkte, zwischen zwei Zeilen von 24 Bildpunkten) zeigt das Gegenteil: bei 300 gesehen und falsch gelesen, bei 600 exakt gelesen. Ein Messpunkt an einer mutierten Datei auf diesem Rechner; das Rezept ist nicht angefasst.
3. **`soffice.com --version` antwortet unter Windows**, `soffice.exe --version` hängt. Das Rezept schreibt, der Aufruf antworte auf dieser Maschine nicht; mit `PII_SOFFICE` auf `soffice.com` steht die Version in `ZOO-MRC-TOOLS`. Nicht angefasst.
4. **`version_of()` beendet beim Zeitablauf nur den gestarteten Prozess**, nicht dessen Kinder (`subprocess.run` mit `timeout`). Ob das hängende `soffice.exe --version` ein `soffice.bin` zurücklässt, habe ich nicht gemessen, weil der lokale Läufer die Frage mit einem eigenen Aufruf beantwortet hat, der beendet, was er startete. Hypothese, kein Befund.
5. **Das Rezept `ci/zoo/recipes/z09_mrc.md` nennt den Containertest weiter als ausstehend** ("Offen fuer Plan 04-18"). Der Test steht jetzt; ausstehend ist der Lauf. Nicht angefasst, ein Test hält den Verweis auf 04-18 im Rezept.
6. **Plan 04-18 hat weiter keinen Task für den MRC-Schritt**, seine `key_links` nennen nur `build_ci.py`. Der Schritt steht jetzt; der Plantext ist unverändert.
7. **Befund 2 des dritten Nachtrags von 04-13** (drei Tests ohne Containermarker, die für Stufe A in jeder Umgebung schlafen) ist für `pdf_mrc_substitute` jetzt durch die Gegenkontrollen und das Audit im Container gedeckt, für die vierzehn Klassen von Plan 04-10 unverändert. Die drei Tests selbst sind nicht angefasst.
8. **Drei `soffice.bin`-Prozesse** eines anderen Strangs (PID 9852, 16460, 7296) standen vor, während und nach jedem meiner Läufe; nicht angefasst. Keiner meiner Läufe hat einen Prozess hinterlassen.

### Tore

Alle Tore lokal, die Ausgabe je in eine Datei geschrieben und der echte Exit-Code gelesen. Stand `b67c742`, der letzte Commit, der Code ändert.

| Tor | Exit | Ergebnis |
|---|---|---|
| `uv run --frozen ruff check --no-cache ../ci .` | 0 | All checks passed |
| `uv run --frozen ruff check --no-cache ../scripts` | 0 | All checks passed |
| `uv run --frozen ruff format --check --no-cache ../ci .` | 0 | 263 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run --frozen pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| `uv run --frozen vulture` | 0 | kein Befund |
| `uvx --from shellcheck-py==0.9.0.6 shellcheck -s bash` über das Skript des neuen Schritts | 0 | kein Befund |
| dieselbe Prüfung über die Skripte, die `python.yml` nennt (`docker/*.sh`, `scripts/`, `ci/*.sh`) | 0 | kein Befund, die Dateien sind unverändert |
| `uvx --from hadolint-py==2.15.1.3 hadolint Dockerfile` | 0 | kein Befund, die Datei ist unverändert |
| `sandbox.yml` mit einem YAML-Parser gelesen | 0 | 33 Schritte, der neue an Stelle 20 zwischen den beiden genannten, Schlüssel `name`, `timeout-minutes`, `env`, `run`; das Skript ist Zeichen für Zeichen der Text, den die Tests unter bash fahren |
| `uv run --frozen python ../ci/zoo/check_manifest.py ../ci/zoo --strict` | 1 | `ZOO-MANIFEST entries=23 findings=0 open=6 strict=ja`, unverändert |

Ein Prüfer für Workflow-Dateien (actionlint oder ähnliches) ist im Repo nicht vorgesehen und lokal nicht vorhanden; `python.yml` nennt shellcheck und hadolint, beide sind gefahren.

**Die Vollsuite:**

| Stand | Befehl | Exit | Ergebnis |
|---|---|---|---|
| `ef08732` (Basis, Vergleichswert des Auftrags) | `pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | 4269 passed, 127 skipped, 199 deselected |
| `ef08732` | `pytest -q -rs -p no:cacheprovider` | 0 | 4269 passed, 326 skipped |
| `b67c742` | `-m "not container"` | 0 | **4321 passed, 127 skipped, 237 deselected, 0 failed** |
| `b67c742` | ohne Auswahl | 0 | **4321 passed, 364 skipped, 0 failed** |

Der Lauf nach diesem Nachtrag steht im Abschnitt "Bestätigungslauf" ganz unten.

**Die Abweichung von der Basis, erklärt:**

- **52 bestanden mehr** (4269 auf 4321): die 32 Fälle ohne Marker in `test_container_zoo_mrc.py` (Regeln über den Schritt, der Schritt gegen die Attrappe, die Namen, das Abbild) und die 20 des Wächters.
- **38 abgewählt mehr** (199 auf 237): die 38 neuen Containerfälle. Ohne Auswahl sind es 38 Skips mehr (326 auf 364), alle mit "container only".
- **Übersprungen mit Auswahl unverändert 127.** Kein Fall ist verschwunden, keiner ist rot: 4269 + 127 + 199 = 4595, 4321 + 127 + 237 = 4685, die Differenz sind die 90 neuen Fälle (52 und 38).
- Keiner der zwei bekannten Flackerer (`test_soffice_risks.py`, `test_ci_convert_corpus.py`) ist in diesen zwei Läufen rot geworden.

**Der Wächter aus Plan 04-13** (`test_zoo_audit_runs.py`): 27 Container, 19 Baum, 1 zurückgehalten, **vorher und nachher gleich**. Die neuen Fälle stehen in eigenen Modulen und gehören nicht zum Kanal-Audit; `STAGE_A_AUDIT` ist nicht angefasst.

### Was erst der CI-Lauf zeigen kann

Der Schritt ist blind geschrieben, Docker lief hier nicht. Belegt ist sein Text (Regeln), sein Skript (bash gegen die Attrappe und gegen den echten Erzeuger), und der Erzeuger mit den Werkzeugen dieses Rechners. **Unbelegt, bis ein Lauf von `sandbox.yml` auf beiden Architekturen grün ist:**

- **Ob der Erzeuger im Wegwerfcontainer in den Ordner schreiben kann**, nachdem `sudo cp -r` die Dateien der Stufe B hineinkopiert hat (der Ordner `files/` gehört uid 10001, die kopierten Dateien root; der Erzeuger legt nur neue Dateien an), und ob er sich den Arbeitsordner `work/` mit Stufe A ohne Namensstoß teilt (lokal nur mit `neutral_pdf` gemessen, nicht mit allen vierzehn Klassen).
- **Die Regel des Vorschaubilds im Abbild** (Punkt 2 oben): 364 x 512 und 484 x 484 bei LibreOffice 26.8 nogui unter Debian. Weicht sie ab, verweigert der Erzeuger mit der Zahl.
- **Die Schrift.** Carlito steht im Abbild; ob die Zeile des Ausschnitts dort wie hier auf eine Zeile passt, ist ungemessen.
- **Die acht Lesungen mit tesseract 5.5.0** und den Debian-Sprachdaten. Lokal las 5.4.0.
- **Ob `tesseract ... pdf` dort schreibt** (`configs/pdf`, `pdf.ttf` aus `libtesseract5`).
- **Ob die Bilder der Datei dort flach, 8 Bit, RGB oder Grau sind.** Davon gehen der Erzeuger (`proof.images`) und die Containerfälle (pypdf) beide aus.
- **Die Laufzeit** des Schritts und der 38 Fälle auf amd64 und arm64; und was der Runner mit dem Container macht, wenn die Zeitgrenze des Schritts greift (der Client endet, der Container trägt `--rm` und keinen Namen).
- **Die Zeile in der Schrittzusammenfassung** und die `::error::`-Anmerkungen, wie GitHub sie zeigt.
- **Die zwei nachgestellten Läufe des Wächters und die bash-Fälle unter Linux** (`python.yml`): hier unter Windows mit Git Bash gemessen.

**Woran ein Fehlschlag dort zu erkennen wäre.** Im Schritt "Build the leak zoo, the MRC substitute":

| Im Protokoll | Bedeutung |
|---|---|
| eine Zeile, die mit `pdf_mrc_substitute:` oder `pdf_mrc_substitute_ocr:` beginnt, danach Exit 2 | eines der neun Tore des Erzeugers; die Zeile nennt Schlüssel, Slot, Bild oder Zahl (zum Beispiel "the Aktenzeichen is 12.2 pixels high", "does not give the slot image_only at 300 letter for letter", "tesseract ended with exit 1", "soffice ended with timeout") |
| `tesseract does not stand on the search path`, Exit 2 | das Abbild trägt kein tesseract |
| `::error::<Datei> stands in the zoo before the MRC builder ran` | eine Datei der Klasse lag schon im Ordner (eingefroren im Baum oder von Stufe A geschrieben) |
| `::error::stage A left no neutral_pdf.pdf in the zoo` | Stufe A hat das Gegenstück nicht hinterlassen |
| `PII_ZOO: unbound variable` | der Schritt davor hat den Ordner nicht benannt |
| Exit 1 ohne `::error::` direkt nach den Zeilen des Erzeugers | ein `test -f` hat eine Datei oder den Bericht nicht gefunden |
| `::error::the log carries <n> readings ...`, `... <n> lines that prove ...`, `::error::the builder closed with ...` | der Erzeuger endete mit 0, druckte aber nicht, was ein gesunder Bau druckt |
| "The operation was canceled" nach 15 Minuten | die Zeitgrenze des Schritts; der Erzeuger hätte ein hängendes Werkzeug nach 10 Minuten selbst benannt, es hing also etwas anderes |

Im Schritt "Run the container tests": `FAILED`-Zeilen mit `test_container_zoo_mrc.py::test_l_04_mrc_...[<Fall>]`, dahinter die Messzeile `AR-MEASURE ar=L-04 key=l_04_zoo_mrc_...` mit den gemessenen Feldern (`read=`, `builder=`, `note_word=`, `exact=`, `unsharp=`, `control=`, `refused=`, `found=`), oder einer der Sätze "the zoo of this run carries no such file", "is not in the zoo of this run", "is not on the search path of this run", "is not in this image". Eine `SKIPPED`-Zeile aus diesem Modul darf es dort nicht geben. Die vier Fälle `pdf_mrc_substitute-<n>of4-...` des Kanal-Audits aus Plan 04-13 sollten dort jetzt grün sein.

### Unbelegt, ausdrücklich

- Alles im Abschnitt darüber: es gibt keinen Containerlauf zu diesem Stand.
- Die Laufzeitschätzung von einer bis vier Minuten: aus zwei lokalen Zahlen hochgerechnet, nicht gemessen.
- Dass die Debian-Sprachdaten dieselben Bytes sind wie die lokalen.
- Die Hypothese in Befund 4.

### Was in den Baum kam

**Commits des Nachtrags** (alle `street1983nk`, kein Trailer, nichts gepusht, Basis `ef08732`):

1. `3e7a639` ci(04-14): der Sandbox-Lauf baut die MRC-Ersatzklasse in den Zoo des Laufs
2. `1ae0bdc` test(04-14): der MRC-Schritt unter Regeln, sein Skript gegen eine Attrappe, die Lesungen im Container
3. `1ae9dac` test(04-14): ein Wächter hält, dass kein MRC-Fall still ausfällt und jeder kippen kann
4. `d42ceaa` test(04-14): eine Lesung wird an der Klasse gemessen, nicht am Bericht des Erzeugers
5. `b67c742` test(04-14): jeder Leser der Klassendatei für sich, ein fehlendes Werkzeug entscheidet nur seine Fälle

Geändert: `.github/workflows/sandbox.yml` (ein Schritt mit seinem Kommentar, 66 Zeilen), `backend/tests/test_container_zoo_build.py` (`NO_STEP_BUILDS` leer, die Regel liest beide Bauschritte), `backend/tests/test_collection_reads_no_files.py` (das neue Modul in der Liste der Leser von `ci/`), dazu diese Datei. Neu: `backend/tests/test_container_zoo_mrc.py`, `backend/tests/test_zoo_mrc_runs.py`. Unverändert: `ci/zoo/classes.json`, `ci/zoo/open_findings.json`, alles unter `ci/`, alles unter `backend/src/`, `backend/Dockerfile`, `backend/pyproject.toml`, `backend/uv.lock`, `.planning/ROADMAP.md`, `.planning/STATE.md`. Keine Assertion ist gelockert, kein Fall gestrichen, keine vorhandene Zeitgrenze angehoben.

Eine Assertion in `test_the_zoo_step_builds_every_file_the_container_audit_asks_for_but_the_named_one` ist umgeschrieben und dabei enger geworden: statt "die auditierten Klassen ohne die benannte sind die vierzehn von Plan 04-10" und "eine verlorene Datei steht neben der benannten" steht dort jetzt "keine Klasse bleibt ungebaut", "die auditierten Klassen ohne die von Plan 04-14 sind die vierzehn", "ohne den Schritt fehlt genau die MRC-Klasse" und "ein Satz über eine Datei in einem Kommentar baut keine".

### Self-Check des Nachtrags

**PASSED**, gemessen:

- Die sechs Commits `3e7a639`, `1ae0bdc`, `1ae9dac`, `d42ceaa`, `b67c742` und `209a97f` sind Nachfahren von `ef08732` und Vorfahren von HEAD, Autor und Committer je `street1983nk <k.cherif@outlook.de>`, keiner trägt einen Trailer, keiner löscht eine Datei.
- Unverändert gegenüber `ef08732` (`git diff --stat` leer): alles unter `ci/`, alles unter `backend/src/`, `backend/Dockerfile`, `backend/pyproject.toml`, `backend/uv.lock`, `.planning/ROADMAP.md`, `.planning/STATE.md`.
- Nach jeder der 34 Mutationen am Quelltext war der Baum sauber (`git diff --quiet`); die mutierten Ordner lagen außerhalb des Baums.
- Die beiden neuen Dateien stehen im Baum: `backend/tests/test_container_zoo_mrc.py`, `backend/tests/test_zoo_mrc_runs.py`.
- Kein Docker-Aufruf: der Schritt lief nur unter bash mit einer Shellfunktion an der Stelle von `docker`. Jeder Aufruf von `soffice` und `tesseract` lief mit Zeitgrenze, keiner hat einen Prozess hinterlassen, und kein fremder Prozess ist beendet worden.
- **Nichts ist gepusht**, der Zweig hat keinen Upstream.

### Bestätigungslauf nach dem Nachtrag

Stand `209a97f`, der Commit mit diesem Nachtrag ohne die zwei letzten Abschnitte; einige Tests lesen `.planning/`, deshalb alle Tore noch einmal.

| Tor | Exit | Ergebnis |
|---|---|---|
| `ruff check --no-cache ../ci .` | 0 | All checks passed |
| `ruff format --check --no-cache ../ci .` | 0 | 263 files already formatted |
| `pyright` | 0 | 0 errors, 0 warnings, 0 informations |
| `vulture` | 0 | kein Befund |
| `check_manifest.py ../ci/zoo --strict` | 1 | `entries=23 findings=0 open=6`, unverändert |
| `pytest -q -rs -m "not container" -p no:cacheprovider` | 0 | **4321 passed, 127 skipped, 237 deselected, 0 failed** |
| `pytest -q -rs -p no:cacheprovider` | 0 | **4321 passed, 364 skipped, 0 failed** |

Vier Vollläufe in dieser Sitzung, alle vier grün; keiner der zwei bekannten Flackerer ist aufgetreten. Die zwei Abschnitte hier sind danach angehängt worden; nachgefahren sind für sie nur die acht Testmodule, die `.planning/` lesen.

### Nachtrag vom 23.12.2026: zwei der Befunde unterwegs sind geschlossen

- **Befund 1** ("Eine fehlende Sprache der Bild-OCR ist still") ist mit Quick 261223-ocl geschlossen: `proof.ocr` fragt jede Sprache einzeln und verweigert mit ihrem Namen, der zweite Leser der Containerfälle dieses Plans ebenfalls, und dasselbe Loch im Produkt (`workers/index_ocr.py`) ist mitgeschlossen. Siehe `.planning/quick/261223-ocl-fehlende-ocr-sprache-ist-verweigerung/`.
- **Befund 7** (die drei Tests ohne Containermarker) ist mit dem vierten Nachtrag von Plan 04-13 geschlossen; für `pdf_mrc_substitute` laufen jetzt auch der Eintragsfall und die Gegenprobe am Gegenstück der Klassentabelle im Container.
