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
