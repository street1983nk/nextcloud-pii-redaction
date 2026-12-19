# Befunde: Sandbox and network proof wieder grün (Quick 261219-d41)

Stand 19.12.2026. Jede Zahl unten ist gemessen, und bei jeder steht, woher sie kommt.
Nichts hier ist geschätzt. Was dieser Rechner nicht messen konnte, steht in Abschnitt 4.

## 1. Die Messungen, getrennt nach Herkunft

### 1a. Hier gemessen (dieser Rechner, Windows, außerhalb jedes Containers)

| Messung | Wert |
|---|---|
| Volle lokale Suite nach der Änderung, keine Abwahl | 3798 passed, 116 skipped, 0 failed, 170 deselected (`-m "not container"`), 183 s |
| Volle lokale Suite auf dem Ausgangsstand `c8f0bf2`, frischer Klon | 3791 passed, 119 skipped, 0 failed, 169 s |
| Gesammelte Fälle `-m "not container"`, Ausgangsstand gegen jetzt | 3910 gegen 3914 |
| Gesammelte Fälle `-m container`, Ausgangsstand gegen jetzt | 170 gegen 170, unverändert |
| Neue Fälle laut Diff | 4 (`git diff HEAD~4..HEAD` zählt 4 neue `def test_`) |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 217 files already formatted |
| `pyright` mit `PYRIGHT_PYTHON_FORCE_VERSION=latest` | 0 errors, 0 warnings, 0 informations |
| `vulture` | keine Ausgabe |

Die drei Fälle, die im Klon übersprungen werden und hier laufen, sind gemessen und nicht
vermutet: der Vergleich der `SKIPPED`-Zeilen beider Läufe nennt genau
`test_build_testset.py:99` (1 Fall, "the public sources are not fetched here") und
`test_build_testset.py:835` (2 Fälle, "the test set lies outside the tree and is not
here"). Beide hängen an Dateien, die außerhalb des Baums liegen und die ein frischer Klon
nicht sieht. Alle übrigen Unterschiede der beiden Listen sind reine Zeilennummern
(`test_zoo_class_proof.py:888/892` gegen `:892/896`), weil diese Änderung vier
Kommentarzeilen in die Datei gelegt hat; kein einziger Grundtext hat sich geändert.
Damit: Ausgangsstand im echten Baum 3794 passed, nach der Änderung 3798 passed, der Zuwachs
sind genau die vier neuen Fälle, und kein Fall ist von passed nach skipped gewandert.

**Die im Plan genannte Ausgangslage 3733 passed stimmt mit dem gemessenen Ausgangsstand
nicht überein** (3791 im Klon, 3794 im Baum). Die Zahl im Plan ist älter als die Tests der
Pläne 04-09 und 04-10; die Abweichung stammt nicht aus dieser Änderung. Siehe Abschnitt 5.

Häufigkeit des leeren Kanarienzählers vor der Änderung, 30 Läufe der Sonde im Modus
`control`:

| Messung | Ergebnis |
|---|---|
| `canary_allowed == 0` lokal, vor der Änderung | **1 von 30** (Lauf 14) |
| Lauf 14 im Wortlaut | `allowed_outcome=connected`, `foreign_outcome=connected`, `canary_allowed=0`, `canary_foreign=0`, `allowed=2`, `error=""` |
| `canary_allowed == 0` lokal, nach der Änderung | **0 von 30**, und `canary_foreign == 0` ebenfalls 0 von 30 |
| Gewartete Zeit nach der Änderung, lokal | 0 ms in 18 von 30, 10 ms in 8 von 30, 11 ms in 4 von 30 |

In Lauf 14 standen **beide** Zähler auf 0, obwohl beide Verbindungsversuche `connected`
meldeten. Das ist dieselbe Erscheinung wie im roten CI-Lauf, nur dass dort nur einer der
beiden Zähler verloren ging.

Was diese lokale Messung nicht beweist: auf Windows gibt `_unix_connect` sofort `None`
zurück, das Fenster zwischen dem letzten Verbindungsversuch und dem Lesen der Zähler ist
hier also kürzer als auf Linux. Dass sich der Fehler hier zeigt, macht ihn damit nicht zu
einer Windows-Eigenheit, und 30 Läufe auf einer unbelasteten Maschine sind keine Aussage
über einen belasteten CI-Läufer.

### 1b. Im Container gemessen (Abbild `pii-sandbox:zoo0410`, Owner-Freigabe 19.12.2026)

Die Umgebung zuerst, denn das Abbild entscheidet das Ergebnis:

| Messung | Wert |
|---|---|
| `docker ps` vor Beginn | leer, kein anderer Containerauftrag |
| `docker images`, Abbild mit dem Tag `pii-sandbox:test` | **nicht vorhanden** auf dieser Maschine |
| Benutztes Abbild | `pii-sandbox:zoo0410`, 5.91GB, 26 Stunden alt (Neubau aus Quick 261219-7j5) |
| `/app/tool-versions.txt` | `qpdf version 12.2.0`, `openjdk version "21.0.13.1" 2026-11-17` |
| `tesseract --version` | `tesseract 5.5.0`, leptonica 1.84.1 |
| `tesseract --list-langs` | `deu`, `eng`, `fra`, `osd` |
| `ls /ci` im Abbild | `No such file or directory`, das Abbild trägt kein `ci/` |

**Die Wiederholung der Ursache A, vor jeder Änderung an der Umgebung** (Tests aus dem
Abbild selbst, also der Stand von vor 26 Stunden, Auswahl `-k tesseract -m container`):

```
E       FileNotFoundError: [Errno 2] No such file or directory: '/ci/zoo/classes.json'
E           Failed: proof.py, make_index_fixtures.py is not in this image: sandbox.yml has to mount ci/ (plan 04-18)
2 failed, 1 passed, 3652 deselected in 1.71s
```

**Der Gegenbeweis danach**, derselbe Lauf mit `-v "<repo>/ci:/ci:ro"`:

```
TESSERACT-IMAGE binary=/usr/bin/tesseract tessdata=/usr/share/tesseract-ocr/5/tessdata langs=deu,eng,fra
3 passed, 3727 deselected in 3.27s
```

**Der genannte Ort, nicht der geratene Pfad.** Damit der Beweis nicht nur zeigt, dass `/ci`
zufällig passt, hängt der nächste Lauf `ci/` an einem Ort ein, den keine Pfadrechnung
treffen kann, und nennt ihn nur in der Variablen. Tests dieses Standes, also mit `CI_ROOT`:

| Lauf | Einhängung | `PII_CI` | Ergebnis |
|---|---|---|---|
| mit Namen | `/mnt/ci-of-this-run` | gesetzt | `3 passed, 3895 deselected in 6.73s` |
| ohne Namen | `/mnt/ci-of-this-run` | nicht gesetzt | `2 failed, 1 passed, 3842 deselected`, Meldung: `FileNotFoundError: /ci/zoo/classes.json is not there: the test stage of the image carries no ci/, so sandbox.yml has to mount the folder and name it in PII_CI` |

Der Lauf ohne Namen endete mit Exit 1 und nicht mit Exit 2: die Sammlung lief durch, die
Klasse des Fehlers ist also weiterhin ein `OSError`, und `table_keys()` hat die leere
Parametrisierung geliefert wie bisher (die Zahl der gesammelten Fälle sinkt entsprechend
von 3898 auf 3845).

**Der volle Schnitt mit Zoo** (Stufe A im Abbild in einen Ordner außerhalb des Baums
gebaut, danach `ci/zoo/files/` wie im Workflow hineinkopiert, 26 Dateien):

```
ZOO-BUILD-TOOLS soffice=LibreOffice_26.8.3.1_680(Build:1) qpdf=qpdf_version_12.2.0 tesseract=tesseract_5.5.0
ZOO-BUILD-TOTAL entries=14 ok=14 ms=29349
```

Danach `-m container` über `test_container_zoo_build.py` und `test_zoo_class_proof.py` mit
`PII_CI` und `PII_ZOO`: **21 passed, 105 deselected in 3.56s**, darunter die vierzehn
Klassen der Stufe A je mit eigener `AR-MEASURE ar=L-04`-Zeile, dazu
`l_04_zoo_stage_a_tools` mit `soffice`, `qpdf` und `tesseract` je ungleich `-` und
`l_04_zoo_stage_a_report entries=14 wrong=- ms=29349`. Kein Marker stand im Klartext in
einer Zeile, nur Fingerabdrücke.

**Die Sonde im Container**, Modus `control`, je 30 Läufe:

| Messung | Ergebnis |
|---|---|
| `canary_allowed == 0`, Sonde aus dem Abbild (alter Stand) | 0 von 30 |
| `canary_allowed == 0`, Sonde dieses Standes | 0 von 30, `canary_foreign == 0` ebenfalls 0 von 30 |
| Gewartete Zeit, Sonde dieses Standes | 0 ms in 29 von 30, 10 ms in 1 von 30 |
| Modus `socket` nach der Änderung, 3 Läufe | `canary_foreign=0`, `foreign_outcome=blocked`, `blocked=1` in allen dreien |

Der eine Lauf mit 10 ms Wartezeit ist der Beleg, dass es das Fenster auch im Container
gibt; dass es auf dieser unbelasteten Maschine in 30 Läufen keinen Zähler mehr gekostet
hat, ist keine Widerlegung des CI-Befundes, sondern nur eine andere Häufigkeit.

Die Zeilen des Nachweises im Container, mit dem Stand dieser Aufgabe gemessen:

```
SERVER-GUARD mode=socket allowed=3 blocked=1 canary_allowed=1 canary_foreign=0 outcome=connected/blocked wait=0 ...
SERVER-GUARD mode=control allowed=3 blocked=0 canary_allowed=1 canary_foreign=1 outcome=connected/connected wait=0 ...
SERVER-GUARD mode=bind allowed=1 blocked=1 canary_allowed=0 canary_foreign=0 outcome=-/- wait=- bind=bound,blocked,bound ...
1 passed, 38 deselected in 6.89s
```

### 1c. Aus dem CI-Protokoll oder dem Messartefakt gelesen

Quelle: `sandbox-measurements-amd64` und `-arm64`, Schlüssel `gap_l_02_04`, Modus
`control`. Roter Lauf **50454766629** (`79f7958`, 19.12.2026), letzter grüner Lauf
**50224274818** (`428b3bc`, 18.12.2026).

| Lauf, Architektur | `allowed_outcome` | `foreign_outcome` | `canary_allowed` | `canary_foreign` | `blocked` | `allowed` | `error` |
|---|---|---|---|---|---|---|---|
| 50454766629 amd64 | `connected` | `connected` | **0** | 1 | 0 | 3 | leer |
| 50454766629 arm64 | `connected` | `connected` | 1 | 1 | 0 | 3 | leer |
| 50224274818 amd64 | `connected` | `connected` | 1 | 1 | 0 | 3 | leer |
| 50224274818 arm64 | `connected` | `connected` | 1 | 1 | 0 | 3 | leer |

In allen vier Fällen gilt außerdem `guard_installed=False`, `unix_allowed=True`,
`target_source="nc"`, `exit=0`, `seen=["socket.connect"]`.

Aus demselben roten Lauf, amd64, die anderen Modi: `socket` hat `canary_allowed=1`, `httpx`
hat `canary_allowed=2`. **Derselbe Kanarienvogeltyp hat im selben Lauf anderswo gezählt**;
die horchende Seite war also nicht kaputt.

## 2. Die Wegentscheidung zu Ursache A und die Belege, die sie entscheiden

Gewählt: Weg (a), `ci/` auch in `sbx` schreibgeschützt einhängen, **zusammen mit** dem
genannten Ort aus Weg (c), also `PII_CI` und `CI_ROOT`.

1. **Weg (b) ist widerlegt, und zwar gemessen, nicht argumentiert.** Weg (b) hätte die
   Klassentabelle aus dem ohnehin eingehängten `/zoo` gelesen. Die Wiederholung in
   Abschnitt 1b zeigt beide Beschwerden in einem Lauf: neben
   `FileNotFoundError ... /ci/zoo/classes.json` steht
   `proof.py, make_index_fixtures.py is not in this image`. Die vierzehn Fälle hinter
   `in_the_image()` brauchen also das Kanalmodul und den Vorlagenbauer als Dateien, nicht
   nur die Tabelle. Die Datei sagt es in ihrem eigenen Docstring: "sandbox.yml has to mount
   the folder for the two OCR cases". Weg (b) hätte die Beschwerde nur verschoben und
   vierzehn Fälle rot gelassen.
2. **Weg (c) allein ist widerlegt.** `backend/Dockerfile` kopiert in die Teststufe nur
   `pyproject.toml` und `tests` (gemessen im Abbild: `ls /ci` sagt
   `No such file or directory`). Ein korrigiertes `REPO_ROOT` wäre `/app`, und `/app/ci`
   gibt es ebenso wenig wie `/ci` ohne Einhängung. Weg (c) allein hätte einen zufällig
   richtigen Pfad gegen einen verlässlich falschen getauscht.
3. **Das Haus-Muster.** Korpus (`PII_CORPUS`, Plan 02-21), Positionsindex-Vorlagen
   (`PII_INDEX_FIXTURES`, Plan 03-14) und Zoo (`PII_ZOO`, Plan 04-10) kommen alle drei als
   Einhängung plus Umgebungsvariable in den Container. `PII_CI` ist die vierte Zeile
   desselben Musters und keine Erfindung.

Was Weg (a) allein offen gelassen hätte: den Zufall. `/ci` stimmt im Abbild nur, weil
`parents[2]` dort `/` ist. Der Lauf "ohne Namen" in Abschnitt 1b ist der Beleg, dass der
Name trägt und nicht der Pfad: mit `ci/` unter `/mnt/ci-of-this-run` und ohne `PII_CI`
fällt der Lauf laut aus und nennt Ort und Variable.

## 3. Die Ursache von B, mit dem Wort, das den Zweig entschieden hat

Das entscheidende Wort ist **`allowed_outcome = "connected"`**, auf beiden Architekturen
des roten Laufs und in beiden Läufen des grünen Standes (Tabelle in 1c). Damit gilt der
erste Zweig des Plans: der Verbindungsversuch hat die Steckdose erreicht, die
Erreichbarkeit war nie das Problem, und das Problem ist der **Augenblick**, in dem der
Zählerstand gelesen wird. Drei Messungen stützen denselben Schluss aus drei Richtungen: das
Wort aus dem Artefakt, die Werte `canary_allowed=1` und `2` in den anderen Modi desselben
Laufs, und der lokale Lauf 14, in dem beide Zähler 0 waren, obwohl beide
Verbindungsversuche `connected` meldeten.

Die Ursache in einem Satz: `connect()` kehrt zurück, sobald der Kern den Handschlag in den
Rückstau der horchenden Steckdose gelegt hat, während `Canary.connected()` erst in dem
Faden läuft, den `ThreadingHTTPServer` nach `accept()` startet. Das sind zwei verschiedene
Augenblicke, und `_run` hat den zweiten nie abgewartet.

Der Fix sitzt an dieser Ursache: die Sonde wartet auf den Stand jedes Kanarienvogels, den
ihr eigener Verbindungsversuch mit `connected` erreicht hat, mit `CANARY_WAIT_S = 5.0` als
benannter Grenze, und schreibt die gewartete Zeit als `canary_wait_ms` in die Antwort und
als `wait=` in die Protokollzeile.

Was danach **gleich streng** ist: `control_problems` verlangt unverändert von beiden
Kanarienvögeln mindestens eine Verbindung, `probe_problems` behält `canary_foreign != 0`
als harte Grenze, kein Urteil wurde geändert, kein Fall abgewählt, kein `skip` eingeführt
und kein `container`-Marker verschoben. Gemessen dazu: im Modus `socket` bleibt
`canary_foreign=0` in allen drei Containerläufen, die Wartezeit kann den blockierten
Kanarienvogel also nicht herbeiwarten. Sie wartet auf ihn gar nicht erst, weil sein
Verbindungsversuch `blocked` sagt.

Was danach **strenger** ist: drei neue Fälle. Der erste wartet die volle Grenze auf einen
Kanarienvogel, zu dem niemand verbindet, und belegt, dass der Zähler danach 0 ist, eine
Wartezeit also keinen Stand herstellt. Der zweite kommt aus der Gegenrichtung und würde
eine Wartezeit entlarven, die immer bis zum Ende läuft, statt den Stand zu finden. Der
dritte hält fest, dass die Protokollzeile beide Ergebniswörter und die Wartezeit trägt,
samt der Unterscheidung zwischen einer gemessenen 0 und einem fehlenden Wert.

## 4. Die aufgeschobene Messung

Der endgültige Beleg fällt nicht auf diesem Rechner. Er fällt im nächsten Lauf von
`Sandbox and network proof` auf `main` nach der Owner-Freigabe; dieser Plan endet vor dem
Push. Zu lesen sind dort, im Auftrag **beider** Architekturen:

1. `ZOO-BUILD-TOTAL entries=14 ok=14` im Schritt "Build the leak zoo, stage A".
2. `L-04 key=l_04_zoo_stage_a_tools ...` mit `soffice`, `qpdf` und `tesseract` je ungleich
   `-`.
3. je eine Zeile `L-04 key=l_04_zoo_<key> ...` für die vierzehn Klassen der Stufe A, jede
   mit `missing=-` und `counter=clean` beziehungsweise `counter=-`.
4. die Zeile `SERVER-GUARD mode=control` mit `canary_allowed` mindestens 1, dazu das neue
   Paar `outcome=connected/connected` und `wait=<ms>`.
5. als Abschluss die Zusammenfassung von pytest ohne einen roten Fall, auf amd64 **und** auf
   arm64.

Was dieser Rechner **nicht** messen konnte und warum, gemessen und nicht behauptet:

- Das Abbild mit dem Tag `pii-sandbox:test`, den `sandbox.yml` baut und nennt, gibt es hier
  nicht (`docker images` listet nur `pii-sandbox:zoo0410`). Der Containerbeweis lief deshalb
  auf `pii-sandbox:zoo0410`, 26 Stunden alt. Dass der nächste CI-Lauf dieselben
  Werkzeugstände hat, ist damit nicht gezeigt, sondern nur, dass die gepinnten Stände dieses
  Abbilds (Tesseract 5.5.0 mit `deu`, qpdf 12.2.0, LibreOffice 26.8.3.1) für Stufe A
  reichen. Ein Neubau hätte über eine Stunde gedauert und ist Owner-Entscheid.
- Der ganze Containerlauf von `sandbox.yml` (Server als PID 1, HaRP-Steckdose, Korpus,
  Modelle, echter Korpus) ist hier nicht nachgestellt worden. Gemessen wurden die beiden
  Zoo-Module, `test_server_guard.py` und die zwei OCR-Fälle, also genau die Stellen der
  beiden Ursachen.
- `arm64` ist hier überhaupt nicht messbar; jede Aussage über diese Architektur in diesem
  Papier stammt aus dem Artefakt des CI-Laufs.

## 5. Befunde unterwegs, benannt und nicht behoben

1. **Die vierzehn Fälle der Stufe A messen zum ersten Mal überhaupt in einem Container.**
   Vor dieser Aufgabe sind sie nie gelaufen: ohne `ci/` im Abbild war die Parametrisierung
   leer. Ihr Ergebnis im nächsten CI-Lauf ist damit ein Erstbefund und kein Rückschritt,
   auch wenn einer davon rot wird.
2. **`ci/zoo/proof.py` prüft nur `shutil.which(TESSERACT)` und keine Sprache** (Zeilen 721
   und 762). Ein Abbild mit Tesseract, aber ohne `deu`, würde den Fall nicht verweigern,
   sondern eine leere Lesung liefern. Hier gemessen: das benutzte Abbild hat `deu`, `eng`,
   `fra`, `osd`. Der Befund bleibt offen.
3. **`backend/tests/test_zoo_independence.py:37` baut seinen ci-Pfad weiterhin aus dem
   Repositoriumswurzelpfad.** Das ist genau das fünfte Modul, das das neue Tor nicht
   erfasst. Gemessen dazu: die Datei hat 0 Fälle mit `container`-Marker, ihr Pfad wird also
   im Abbild nie gelesen, und sie liest ihn nicht beim Import. Deshalb heute kein Fehler,
   aber derselbe Zufall. Nicht behoben, weil außerhalb des Umfangs dieses Hotfix.
4. **Die im Plan genannte lokale Ausgangslage 3733 passed stimmt nicht.** Gemessen auf
   `c8f0bf2`: 3791 passed und 119 skipped im frischen Klon, 3794 passed und 116 skipped im
   Baum. Wer künftig eine Ausgangslage nennt, soll sie messen, nicht erinnern.
5. **Zwei Läufe des Auftrags liefen während dieser Arbeit auf `c8f0bf2`** (50465172127 und
   50465183277, begonnen 08:26 Uhr UTC), also auf dem Stand vor diesem Fix. Sie werden aus
   denselben zwei Ursachen rot sein; das ist kein neuer Befund.
6. **Der Z03-Doppelerzeuger aus Quick 261219-7j5 und die vier Befunde aus Plan 04-09 bleiben
   offen und unberührt.** Diese Aufgabe hat `ci/`, `backend/src/`, `backend/Dockerfile`,
   `pyproject.toml` und `uv.lock` nicht angefasst.
7. **Zwei Prosastellen nannten Plan 04-18 als denjenigen, der die Einhängung bringt**
   (`test_zoo_class_proof.py` und `test_container_zoo_build.py`). Da diese Aufgabe genau
   diese eine Einhängung vorgezogen hat, wäre der Satz ab jetzt falsch gewesen; er ist auf
   diese Aufgabe umgeschrieben worden. Nur Prosa, keine Zusicherung.
8. **Die Messung im Container brauchte einen schreibbaren Ablageort.** Ein Lauf mit
   `/app/tests` schreibgeschützt endete mit
   `OSError: [Errno 30] Read-only file system: '/app/tests/out/measurements.json.tmp'`.
   Das ist eine Eigenschaft des Messaufbaus und nicht des Standes: in `sandbox.yml` ist
   `/app/tests` Teil des Abbilds und schreibbar.

## 6. Was die neuen Tore nicht fangen

- **Das Tor über den Workflow prüft Zeichenketten.** Eine Einhängung mit richtigem Wortlaut
  an der falschen Stelle bestünde es, solange sie im Abschnitt des Serverschritts steht. Es
  prüft auch nicht, ob `${GITHUB_WORKSPACE}/ci` wirklich das `ci/` dieses Standes ist.
- **Das Tor aus der Gegenrichtung prüft nur die vier benannten Dateien** und nur eine
  Zeichenfolge. Ein fünftes Modul mit derselben Pfadbildung fällt nicht auf (es gibt eines,
  siehe Befund 3), und wer den Pfad als `REPO_ROOT / CI_FOLDER` oder
  `REPO_ROOT.joinpath("ci")` schreibt, kommt daran vorbei. Genau diese Umgehung nutzt
  `conftest.py` selbst für die eine erlaubte Stelle, an der der Rückfallpfad entsteht; das
  ist bewusst so und hier benannt.
- **`CI_ROOT` prüft nicht, ob unter dem genannten Ort wirklich das `ci/` dieses Standes
  liegt.** Eine falsch gesetzte Variable zeigt auf einen anderen Ordner, und der Lauf fällt
  dann laut aus (gemessen); ein Ordner mit einer alten Klassentabelle würde aber
  stillschweigend genommen.
- **Die Gegenkontrolle zur Wartezeit beweist nicht, dass fünf Sekunden lang genug sind.**
  Sie beweist nur, dass eine Wartezeit keinen Zählerstand herstellt. Ob die Grenze reicht,
  sagt allein die gemessene Wartezeit in der Protokollzeile: hier 0 bis 11 ms in 60
  gemessenen Läufen.
- **Keines dieser Tore läuft im Abbild.** Sie sind alle ohne `container`-Marker, also Teil
  der lokalen Suite und von `python.yml`. Dass die Einhängung im echten Auftrag wirkt, zeigt
  erst der nächste Lauf (Abschnitt 4).
