# Rezepte der Stufe B: die Klassen, die nur Word schreibt

Erzeuger: `ci/zoo/build_windows.ps1` (Plan 04-11). Jede Klasse hat unten Werkzeug,
Schritte, Nachweiskanal, Grenzen und die Ursache in der Wirklichkeit. Die Marker
stehen ausschliesslich in `ci/zoo/classes.json`; weder dieses Rezept noch der
Erzeuger nennt einen Kanarienwert (T-04-04).

## Warum Build-Nummer, Betriebssystem und Datum zu jeder Datei gehoeren

Microsoft 365 aktualisiert sich selbst. "Mit Word erzeugt" ist ohne Build-Nummer in
sechs Monaten eine wertlose Angabe: niemand kann dann noch sagen, welche Fassung
welches XML geschrieben hat, und ein veraendertes Verhalten faellt nicht auf, sondern
sieht aus wie ein Fehler im Pruefer. Jeder Eintrag in `manifest.stage_b.json` traegt
deshalb `origin.version` (ProductVersion von `WINWORD.EXE`), `origin.os`,
`origin.built` und `origin.recipe`, dazu `sha256` und `bytes`.

Dieser Satz Dateien wurde einmalig erzeugt:

| Angabe | Wert |
|---|---|
| Werkzeug | Microsoft Word, Build **16.0.20625.20254** |
| Betriebssystem | Microsoft Windows 11 Pro 10.0.26200.0 |
| Datum | 2026-12-26 (Plan 04-41; Z07 am selben Tag mit Plan 04-37) |
| Erzeuger | `ci/zoo/build_windows.ps1` (Windows PowerShell 5.1, COM) |
| Identität | `Sachbearbeitung Fachbereich 3` in jedem Autorfeld |
| Laufzeit je Klasse | Z01 6,4 s, Z10 5,0 s, Z11 7,3 s, Z12 6,6 s, Z13 4,3 s, Z14 4,9 s, Z15 5,5 s, Z17 4,4 s, Gegenkontrolle 5,1 s |

**Geschichte:** Der erste Satz stammt vom 2026-12-18 mit Build **16.0.20625.20232** auf
demselben Betriebssystem. Er ist am 26.12.2026 ersetzt worden, weil Word den Namen des
Erzeugerkontos in die Autorfelder geschrieben hatte (Owner-Entscheid B1 vom 25.12.2026).
Vor und nach dem Neubau wurde je Klasse gemessen, welcher Marker wie oft in welchem Teil
steht: Die Karten sind gleich. Die alten Dateien stehen weiter in der Versionsgeschichte
(AR-04-09). Messungen mit dem Datum 18.12.2026 weiter unten gehören zum ersten Satz.

## Keine Byte-Gleichheit, sondern Klassennachweis

Word schreibt bei jedem Speichern andere `rsid`-Werte, eine andere `docId` und neue
Zeitstempel. Eine byteweise Wiederholung ist ausgeschlossen und wird auch nicht
verlangt. Versionierung heisst hier: die Datei liegt fest, ihr Hash liegt fest, das
Rezept liegt fest, und `backend/tests/test_zoo_stage_b.py` beweist bei jedem Lauf
erneut die Eigenschaft, fuer die die Datei da ist.

## Gegenkontrolle derselben Bauart

`files/stage_b_neutral.docx` und `files/stage_b_neutral.pdf` entstehen im selben Lauf,
mit demselben Word, ohne jede Leckklasse und ohne jeden Kanarienwert. Sie tragen
stattdessen die Textmarke `ZOONEUTRALSTAGEB` im sichtbaren Text: damit belegt die
Gegenkontrolle zugleich, dass die Datei wirklich gebaut ist und wirklich gelesen
wird, statt nur "nichts gefunden" zu melden (Owner-Regel, kein Happy Path). Die
Manifestschluessel `neutral_pdf`, `neutral_docx` und `neutral_odt` gehoeren zu Plan
04-10 (LibreOffice, Stufe A) und werden hier bewusst **nicht** belegt; die beiden
Dateien dieser Stufe stehen nur im Test dieses Plans und sind dort mit sha256
festgenagelt.

**Das Korpustor liest diesen Pin (seit 18.12.2026).** `backend/tests/test_ci_corpus.py`
verbietet jedes eingecheckte Dokument ausser unter `ci/zoo/files/`, und dort muss jede
Datei in einem Manifest stehen. Die drei eingefrorenen Dateien ohne Manifesteintrag
(`stage_b_neutral.docx`, `stage_b_neutral.pdf`, `docx_cropped_image.docx`) kommen nur
deshalb an diesem Tor vorbei, weil das Tor `NEUTRAL`, `NEUTRAL_PINS` und
`HELD_BACK_PINS` aus `backend/tests/test_zoo_stage_b.py` mit `ast` aus dem Modultext
liest, ohne es zu importieren. Entschuldigt ist nur ein Pin mit einem sha256 aus 64
Hex-Kleinbuchstaben und einer Byte-Zahl groesser null, und nur unter genau diesem
Pfad. Wer eine dieser Dateien einfriert, muss sie also pinnen; wer einen Pin streicht
oder eine der drei Zuweisungen umbenennt, faerbt das Korpustor rot, statt die Datei
still durchzulassen. Was das Tor dadurch **nicht** mehr faengt: eine neue Datei unter
`ci/zoo/files/`, die derselbe Commit mitpinnt. Was es stattdessen faengt, bei jedem
Lauf gemessen: `test_every_neutral_file_is_pinned_here_because_it_carries_no_manifest_entry`
und `test_every_held_back_file_is_pinned_here_too` halten sha256 und Byte-Zahl fest,
`test_every_frozen_file_stays_under_the_size_budget` haelt seit demselben Tag auch die
zurueckgehaltenen Dateien unter 200 kB, und
`test_every_held_back_file_still_has_the_reason_that_holds_it_back` misst den Grund der
Zurueckhaltung nach, statt ihn zu erinnern. Beide Testdateien laufen im selben
CI-Auftrag: der Schritt "Tests" des Auftrags `gates` in `.github/workflows/python.yml`
ruft `uv run pytest -q -rs -m "not container"` ueber den ganzen Satz auf, also in einem
Lauf.

**Nachtrag 26.12.2026 (Plan 04-38):** `docx_cropped_image.docx` steht seitdem in
`manifest.stage_b.json`, ihr Pin in `HELD_BACK_PINS` ist entfallen. Ohne Manifesteintrag
liegen noch drei Dateien im Baum: die beiden neutralen Dateien dieser Stufe und
`acrobat_sanitized.pdf`, die Gegenkontrolle von Z19. Den Test
`test_every_held_back_file_still_has_the_reason_that_holds_it_back` gibt es nicht mehr; an
seiner Stelle verlangt
`test_no_frozen_file_lies_in_the_tree_without_an_entry_a_finding_or_a_counter_pin`, dass
keine eingefrorene Datei ohne Eintrag, ohne offenen Befund und ohne Gegenstück-Pin im
Baum liegt. Der Absatz darüber ist der Stand vom 18.12.2026.

**Nachtrag 26.12.2026 (Plan 04-41):** Beide neutralen Dateien sind in einem gemeinsamen Lauf
neu gebaut, ihre Pins in `NEUTRAL_PINS` nachgezogen. Die Textmarke steht in beiden, kein
Marker der Klassentabelle steht in einer Sicht der beiden Dateien, und die PDF trägt wie
vorher zwei Revisionen (27430 Byte, `%%EOF` an 27244 und 27425).

## Der Abbruch dieses Laufs: die PSObject-Huelle von Join-Path

Mitten in der Herstellung hat `SaveAs2` auf diesem Rechner aufgehoert zurueckzukehren.
Die Ursache steht nicht am Dokument und nicht an Office, sondern an der Uebergabe des
Pfades: Windows PowerShell 5.1 gibt das Ergebnis von `Join-Path` als PSObject um die
Zeichenkette weiter, und ein COM-Aufruf, der diese Huelle als Pfad bekommt, kehrt nie
zurueck. Gemessen am 2026-12-18 zwischen 16:49 und 17:59 auf Word-Build
16.0.20625.20232, Windows 11 Pro 10.0.26200.

**Die Typmessung.** `(Join-Path $dir 'x.docx').GetType().FullName` ist `System.String`,
und genau dasselbe Objekt antwortet auf `-is [psobject]` mit `True`. Die Huelle ist an
`GetType()` nicht zu sehen; nur `-is [psobject]` zeigt sie.

**Die Uebergabeformen.** Fuenf Formen, jede einzeln gemessen, die Word-Faelle in einem
eigenen Prozess mit 30 s Grenze und einem Dokument, das ein Textfeld traegt:

| Uebergabeform | `-is [psobject]` | `SaveAs2` |
|---|---|---|
| `$doc.SaveAs2((Join-Path $Out $file), 16)` | True | kehrt nicht zurueck, Abbruch nach 30 s, keine Datei |
| `$p = Join-Path $Out $file; $doc.SaveAs2($p, 16)` | True | kehrt nicht zurueck, Abbruch nach 30 s, keine Datei |
| `$doc.SaveAs2([string] (Join-Path $Out $file), 16)` | False | gespeichert, 16163 Byte in 3,9 s |
| `$p = $Out + '\datei.docx'; $doc.SaveAs2($p, 16)` | False | gespeichert, 16168 Byte in 5,1 s |
| Pfad durch eine Funktion mit `[string] $Path` | False | gespeichert, 23083 Byte in 5,3 s |

Daraus die Regel, die man leicht falsch merkt: **eine Zuweisung an eine Variable reicht
nicht.** Zeile 2 der Tabelle ist der Beleg, sie haengt genauso wie Zeile 1. Nur eine
Umwandlung (`[string]`, auch die am Parameterbinder) oder eine Verkettung entfernt die
Huelle.

**Warum die PDF-Haelfte durchlief.** `Export-Pdf` deklariert seit der ersten Fassung
`[string] $Path`, also wandelt sein Parameterbinder um und Word bekommt eine blanke
Zeichenkette. `SaveAs2` dagegen stand inline in jeder Klassenfunktion, mit dem rohen
`Join-Path`-Ausdruck als Argument. Nicht das Dateiformat hat entschieden und nicht der
Reichtum des Dokuments, sondern welcher der beiden Wege den Pfad trug.

**Warum die fruehere Tabelle ein Artefakt war.** Dieses Rezept hat hier bis zum
2026-12-18 eine Rangfolge behauptet, "reiner Text speichert, alles Reichere haengt", und
als Ursache einen Office-Zustand nach harten Abbruechen vermutet. Beides ist widerlegt.
Die Proben von damals unterschieden sich nicht nur im Dokument, sondern auch im Pfad:
die Probe mit reinem Text uebergab einen zusammengesetzten Pfad, die Proben mit Bild,
Textfeld und SmartArt einen rohen `Join-Path`-Ausdruck. Gemessen wurde also die
Uebergabe und nicht der Inhalt. Der angebliche Office-Zustand erklaert ausserdem nicht,
warum derselbe Rechner Minuten spaeter dasselbe reiche Dokument speichert, sobald nur
der Pfad umgewandelt wird.

Durch Einzelmessung ausgeschlossen und nie die Ursache gewesen: Neustart, Plattenplatz,
Office-Schnellreparatur, Add-Ins, Wiederherstellungsautomatik, ein verstecktes
Dialogfenster, haengende Zweitinstanzen, der aktive Drucker, eine Sperre auf
`Normal.dotm`, der Hilfsprozess `ai.exe` und der Zielordner. Diese Liste gehoert ins
Rezept, damit niemand sie noch einmal abarbeitet, nicht als Kandidatenliste.

**Die Fallgrube fuer jedes kuenftige COM-Skript dieses Projekts.** Kein COM-Aufruf
bekommt einen Pfadausdruck direkt. Jeder Pfad geht durch eine Funktion, deren Parameter
`[string] $Path` deklariert ist; der Aufrufer darf `(Join-Path $Out $file)` ruhig
weiterreichen, die Umwandlung passiert am Binder. Der Erzeuger hat dafuer die drei
Huellen `Save-ZooDocx`, `Add-ZooPicture` und `Export-Pdf`, und sie stehen bewusst
nebeneinander, damit ein Leser sie als Satz liest. Das Tor dazu ist
`backend/tests/test_zoo_builder_com_paths.py`: es liest den Erzeuger als Text, laeuft
also auch in CI auf Linux, und es traegt eine Positivkontrolle und eine Gegenkontrolle,
statt dem eigenen Muster zu glauben. Was es **nicht** faengt, steht in seinem
Kopfkommentar und muss gelesen haben, wer sich darauf verlaesst: nur die drei heute
bekannten Methoden in dieser einen Datei, nur Text und keine Laufzeit, nichts ueber
andere Skripte, nichts ueber Pfade, die als Eigenschaft gesetzt werden. Es ersetzt die
Zeitgrenze je Klasse nicht: die faengt das Symptom jeder Ursache, dieses Tor faengt eine
Ursache. Beide bleiben.

**Bauordner je Klasse.** Eine Klasse liefert ab jetzt ganz oder gar nicht. Der Grund ist
gemessen: der Lauf dieses Tages hat die eingefrorene `ci/zoo/files/stage_b_neutral.pdf`
ueberschrieben, weil `neutral_stage_b` die PDF vor dem haengenden DOCX-Speichern
exportiert, und die Datei musste mit `git checkout` zurueckgeholt werden. Das Kind baut
jetzt in einen eigenen Ordner unter `%TEMP%`, und nur eine Klasse mit `status built`
bekommt den Inhalt dieses Ordners nach `$Out` verschoben. Der Vater legt den Ordner an
und raeumt ihn weg, nie das Kind: ein hart beendetes Kind kann nichts mehr aufraeumen,
und nur der Vater kennt das Ergebnis.

Folge fuer diesen Satz: der Lauf nach der Korrektur hat am 18.12.2026 um 18:06 alle
neun Klassen gebaut, die der Erzeuger kennt (`built=9 timeout=0 failed=0`), je Klasse
zwischen 3,9 s und 9,8 s. `manifest.stage_b.json` traegt seitdem neun Eintraege: Z01,
Z04 und die sieben DOCX-Klassen Z10, Z11, Z12, Z13, Z14, Z15 und Z17 docx. Beide
Gegenkontrollen `stage_b_neutral.pdf` und `stage_b_neutral.docx` liegen eingefroren im
Baum und sind in `backend/tests/test_zoo_stage_b.py` mit sha256 festgenagelt, weil sie
keinen Manifesteintrag tragen. Offen bleiben zwei Schluessel dieses Plans: Z03
(Seitenlabels, dieser Word-Build schreibt kein `/PageLabels`) und Z07 (beschnittenes
Bild, gebaut und eingefroren, aber der Nachweiskanal verweigert hier das Urteil). Was
beide zurueckhaelt, steht gemessen in ihrem eigenen Abschnitt weiter unten.
Nachtrag 26.12.2026: Z07 ist nicht mehr offen, der Eintrag steht seit Plan 04-38.

Die neu gebaute `stage_b_neutral.pdf` ist die behaltene: ihr Pin wurde auf den neuen
Stand gezogen, statt die alte Datei zurueckzuholen. Der Grund ist der Zweck dieser
Datei: die Gegenkontrolle soll aus **einem** Lauf mit **einem** Word stammen, und nur
so stammen beide Haelften, die PDF und das DOCX, aus derselben Herstellung.

## Die Zeitgrenze je Klasse

Der Abbruch oben ist der Grund fuer diese Grenze: `SaveAs2` kehrte nicht zurueck, und
weil der Erzeuger seine JSON-Zeile erst nach der Rueckkehr der Klassenfunktion schreibt,
stand der Lauf 16 Minuten lang ohne eine einzige Zeile und ohne Datei. Welche Klasse
haengt und wie lange, war aus der Ausgabe nicht zu lesen. Das meldet der Erzeuger jetzt
selbst.

- **Parameter:** `-TimeoutSeconds`, Standard **180**.
- **Herleitung der 180** aus den Messungen dieses Rezepts, nicht geschaetzt: reiner Text
  plus `SaveAs2` kehrte in unter einer Sekunde zurueck (08:17); der erfolgreiche Lauf
  ueber elf Klassen dauerte von 07:14 bis 07:28, also rund 75 s je Klasse samt
  Word-Start; der Haenger war nach 90 s immer noch ein Haenger. 180 s sind das 2,4-fache
  des gemessenen Mittels je Klasse und das Doppelte der gemessenen Abbruchschwelle. Eine
  gesunde Klasse hat damit auch auf einem langsamen Rechner Luft, und ein Haenger hat
  nach drei Minuten einen Namen statt nach sechzehn. Wer die Zahl aendern will, legt
  eine Gegenmessung daneben, kein Gefuehl.
- **Mechanismus:** Der Erzeuger ruft sich je Klasse selbst als eigener Prozess auf
  (`-ChildClass <key>`), das Kind haelt seine eigene Word-Instanz, und der Vater wartet
  mit `WaitForExit(ms)`. Laeuft die Grenze ab, beendet der Vater das Kind hart und dazu
  jeden WINWORD- oder EXCEL-Prozess, der nicht in der Ausgangsliste des Laufs stand.
  Eine COM-gestartete WINWORD.EXE haengt am DCOM-Starter und nicht am Kind, deshalb ist
  dieser Abgleich der einzige verlaessliche Griff. Ein blockierter COM-Aufruf blockiert
  genau den STA-Faden seiner eigenen Laufumgebung und ist von diesem Faden aus nicht
  abbrechbar; eine Prozessgrenze ist also die einzige Stelle, an der eine Zeitgrenze
  ueberhaupt greifen kann.
- **Ehrlicher Preis:** ein Word-Start je Klasse statt einer je Lauf. Gemessene
  Referenz ist der Lauf von 07:14 bis 07:28; ein kalter Word-Start dauert wenige
  Sekunden, zwoelf Starts kosten also rund eine Minute auf eine knappe Viertelstunde.
  Der Erzeuger laeuft auf dem Rechner des Owners und nie in CI, das ist diese Minute
  wert. Nebenwirkung in die richtige Richtung: eine frische Instanz je Klasse kann
  keinen Zustand der vorigen Klasse mitschleppen.
- **Die Zeile beim Ablauf** traegt `key`, `elapsed` (Sekunden mit einer Nachkommastelle),
  `status` auf `timeout` und `reason`; je hart beendetem Prozess kommt eine Zeile
  `{"key":"cleanup","status":"killed","process":...,"id":...}` dazu, damit das Beenden
  sichtbar ist und nicht still. Der Lauf macht mit der naechsten Klasse weiter.
- **Am Ende** steht immer eine Zeile
  `{"key":"total","entries":N,"built":B,"timeout":T,"failed":F}`, und der Erzeuger endet
  mit Rueckgabewert 1, sobald `T + F` groesser null ist, sonst mit 0.
- **An der Herstellung aendert die Grenze nichts.** Die zwoelf Klassenfunktionen sind
  unveraendert, belegt ueber den sha256 ihres Bereichs in der Datei
  (`c632a1c65a8ef99f1efce9e09a1818eb484c6f6e3774e551126ad4ad5c3dde82`, vor und nach der
  Aenderung gleich).

Eine Grenze, die noch nie ausgeloest hat, ist keine Grenze, deshalb die Messung vom
2026-12-18 um 11:47 mit `-Only pdf_structtree -TimeoutSeconds 1 -Out <Wegwerfordner>`
(eine Sekunde ist kuerzer als jeder Word-Start, die Klasse kann also nicht fertig
werden):

```
{"key":"cleanup","status":"killed","process":"WINWORD","id":16180}
{"tool":"Microsoft Word","steps":[],"key":"pdf_structtree","version":"16.0.20625.20232","recipe":"recipes/stage_b.md","os":"Microsoft Windows 11 Pro 10.0.26200.0","elapsed":1,"status":"timeout","reason":"no return within 1 s","built":"2026-12-18","file":""}
{"key":"total","entries":1,"built":0,"timeout":1,"failed":0}
{"key":"options","status":"restored"}
```

Rueckgabewert 1. WINWORD- und EXCEL-Prozesse davor 0, danach 0. Die Schalter
`CheckSpellingAsYouType`, `AutoFormatAsYouTypeReplaceQuotes` und
`AutoCorrect.ReplaceText` lasen davor und danach dieselben Werte (falsch, wahr, wahr),
die Schnappschussdatei war danach weg. Diese Messung belegt, dass die Grenze greift;
sie belegt nicht, dass Word wieder speichert. Das sind zwei verschiedene Fragen.

Die zweite Frage, am selben Tag um 11:49 mit der Standardgrenze gemessen
(`-Only docx_properties -TimeoutSeconds 180`): `elapsed` 180, `status` `timeout`,
Rueckgabewert 1, danach null WINWORD- und EXCEL-Prozesse. Word speichert auf diesem
Rechner also weiterhin kein DOCX, auch nach dem Neustart nicht. Genau dafuer ist die
Grenze da: statt sechzehn Minuten Stille steht die Klasse nach drei Minuten mit Namen
und Dauer im Protokoll, und der Lauf laeuft weiter.

## Markerhygiene

Vor dem ersten Dokument schaltet der Erzeuger Rechtschreibpruefung, Grammatikpruefung
und AutoFormat-waehrend-der-Eingabe aus und setzt `AutoCorrect.ReplaceText` auf
falsch. Diese Schalter liegen im Benutzerprofil, deshalb liest der Erzeuger die alten
Werte vorher aus und stellt sie am Ende wieder her. Die alten Werte stehen dabei nicht
nur im Arbeitsspeicher, sondern vor der ersten Aenderung als JSON in
`%TEMP%\zoo-word-options.json`, und der Vaterprozess stellt sie am Ende daraus wieder
her und loescht die Datei; die Kindprozesse schalten nur in ihrer eigenen Instanz und
stellen nichts zurueck, damit ein hart beendetes Kind das Profil nicht veraendert
hinterlassen kann. Findet ein Lauf die Datei beim Start schon vor, gehoert sie zu einem
Lauf, der vor seiner Wiederherstellung beendet wurde: der neue Lauf stellt zuerst daraus
wieder her, loescht sie und nimmt dann seinen eigenen Schnappschuss, meldet beides als
`{"key":"options","status":"restored"}`. Die Marker enthalten weder
Leerzeichen noch Trennstellen; zerlegt Word sie dennoch ueber Laufgrenzen, meldet
`probe` das als `split_runs`, und die Datei bleibt gueltig (Fallgrube 3).

## Die neutrale Identität, an einer Stelle im Vaterlauf (seit 26.12.2026, Plan 04-41)

Word und Excel schreiben in `dc:creator` und `cp:lastModifiedBy` den Namen der Anmeldung bei
Office, auch in die eingebettete Arbeitsmappe eines Diagramms. Das Repo ist öffentlich,
deshalb trägt jede Datei dieses Erzeugers `Sachbearbeitung Fachbereich 3`, denselben Namen
wie die Acrobat-Runden (AR-04-02). Der Owner hat das am 25.12.2026 entschieden (B1).

- **Setzen:** `Set-ZooIdentity` läuft im Vaterlauf nach dem Schnappschuss der Schalter und vor
  der ersten Klasse. Es liest `UserName`, `UserInitials` und `Options.UseLocalUserInfo`, setzt
  den Schalter auf wahr (Mechanismus aus Plan 04-37) und beide Namensfelder auf den neutralen
  Wert und liest alle drei in einer frischen Instanz zurück. Gilt für Word und Excel zugleich,
  weil beide dieselben Benutzerangaben von Office lesen (gemessen an Z12).
- **Zurückstellen:** `Restore-ZooIdentity` im `finally`, wieder mit Rücklesung in einer frischen
  Instanz. Ausgegeben wird nur `{"key":"identity","status":"restored"}` oder `"not_restored"`,
  und dann endet der Lauf mit 1.
- **Die alten Werte** stehen nur im Speicher des Vaterlaufs. Anders als die Schalter kommen sie
  nicht in die Schnappschussdatei, denn sie nennen eine Person.
- **Preis:** Wird der Vaterlauf hart beendet, bleibt das Profil neutral. Der nächste Lauf
  erkennt das, baut nichts und meldet `"status":"refused"`; der alte Wert ist dann weg, und nur
  der Owner kann ihn eintragen (Word, Optionen, Allgemein). Geraten wird nichts.
- **Das Kind** vergleicht die Identität seiner Instanz mit dem neutralen Namen und baut sonst
  nichts. Ein hart beendetes Kind ändert am Profil nichts mehr.
- **Beide Verweigerungen gemessen am 26.12.2026:** mit neutralem Profil beim Start
  `built=0 failed=1`, Rückgabewert 1, kein Bau, Profil unberührt; ein Kind ohne neutrale
  Identität meldet `failed` und schreibt keine Datei.
- **Startprüfung:** Ist schon ein Word oder Excel offen, bricht der Erzeuger vor dem ersten
  COM-Aufruf ab und ändert nichts.
- **Aufräumen:** Beendet werden nur Word- und Excel-Prozesse, die nicht in der Ausgangsliste
  stehen und über COM gestartet sind (`-Embedding` in der Befehlszeile). Ein Word, das der
  Owner während des Laufs öffnet, bleibt offen.

Ob es stimmt, prüft `backend/tests/test_zoo_person_fields.py` in jedem Lauf an den Dateien
selbst: Jedes Personenfeld ist leer, neutral oder ein Markerwert. Bis zum 26.12.2026 stand
der Identitätscode nur in der Klasse Z07.

## Eine Eigenart von Windows PowerShell 5.1, die dieses Rezept erklaeren muss

`ContentControl.SetPlaceholderText(BuildingBlock, Range, Text)` hat drei optionale
Parameter vom Typ Objekt. Windows PowerShell 5.1 kann einen ausgelassenen Parameter
dieser Art nicht uebergeben. Gemessen am Build 16.0.20625.20232 wurden acht Formen:

| Form | Antwort |
|---|---|
| `$cc.SetPlaceholderText($null, $null, $text)` | Nullverweis aus Word |
| `$cc.SetPlaceholderText([Reflection.Missing]::Value, ...)` | PowerShell lehnt die Umwandlung ab |
| `$cc.SetPlaceholderText([DBNull]::Value, ...)` | PowerShell lehnt die Umwandlung ab |
| `InvokeMember` mit `Missing`, mit `$null`, mit Namen `Text`, mit `OptionalParamBinding` | jeweils `DISP_E_TYPEMISMATCH` |
| `$cc.SetPlaceholderText($bausteinObjekt)` | PowerShell kann `__ComObject` nicht als Objekt uebergeben |
| VBScript `cc.SetPlaceholderText , , text` | `Typenkonflikt` |
| VBScript `cc.SetPlaceholderText Nothing, Nothing, text` | **funktioniert** |
| PowerShell `InvokeMember` mit `DispatchWrapper($null)` als Nothing | **funktioniert** |

Der Erzeuger benutzt deshalb `[System.Runtime.InteropServices.DispatchWrapper]::new([object]$null)`
als Nothing. Kein Handgriff in der Oberflaeche und kein nachgebautes XML.

---

## Z01 `pdf_structtree`: Strukturbaum

- **Werkzeug:** Word, `ExportAsFixedFormat` mit `DocStructureTags`.
- **Schritte:** Absatz 1 traegt den Marker `heading` und bekommt `Styles(wdStyleHeading1)`;
  ein selbst gezeichnetes PNG wird als `InlineShape` eingefuegt, sein
  `AlternativeText` traegt den Marker `alt_text`; Export als PDF mit
  `CreateBookmarks = wdExportCreateHeadingBookmarks` und `DocStructureTags = true`.
- **Nachweis:** `pdf_structure` findet `alt_text` unter `struct_alt` (Word schreibt
  Titel und Beschreibung des Bildes zusammen in `/Alt`) und `heading` unter `outlines`;
  `pdf_raw_stream` findet `heading` im Rohbestand, weil Word die Ueberschrift als `/Title` des Lesezeichens
  schreibt.
- **Grenze, gemessen:** der Fliesstext einer Word-PDF ist **nicht** im Klartext
  auffindbar. Word bettet Teilschriften mit eigener Kodierung ein, der Inhaltsstrom
  traegt Glyphennummern (`<0001000200020003>` statt Buchstaben). Ohne die
  Ueberschriften-Lesezeichen war der Marker `heading` in beiden Kanaelen dieser
  Klasse unauffindbar (erster Lauf mit `CreateBookmarks = 0`: `missing ['heading']`; damals
  las noch kein Kanal Glyphennummern).
  `/ActualText`, `/T` und `/E` schreibt dieser Build fuer Ueberschriften nicht.
- **Ursache in der Wirklichkeit:** Alternativtexte und die Lesezeichenstruktur einer
  getaggten PDF ueberleben jede Schwaerzung, die nur den sichtbaren Text anfasst.
- **Befund vom 22.12.2026, geschlossen am 23.12.2026.** Seit dem 22.12.2026 gilt eine Klasse
  erst als bewiesen, wenn **jeder** ihrer Kanaele jeden Slot findet, den er nennt
  (Owner-Freigabe). `pdf_structure` fand `alt_text`, aber `heading` nie: der Kanal kannte nur
  den Strukturbaum, und Word legt die Ueberschrift nicht dort ab. Gestaerkt wurde der Kanal,
  nicht die Tabelle geschwaecht: er liest jetzt auch die Titel der Lesezeichen, als eigenes
  Ziel `outlines`. Eigenes Ziel und kein Teil von `struct_text`, weil es zwei verschiedene
  Baeume sind: ISO 32000-1 fuehrt `/Outlines` und `/StructTreeRoot` in Tabelle 28 als zwei
  Eintraege des Katalogs, 12.3.3 nennt die Lesezeichen ein sichtbares Inhaltsverzeichnis,
  das die Struktur des Dokuments zeigt, mit `/Title` als Pflichtfeld (Tabelle 153), und
  `/T`, `/ActualText` und `/E` eines Strukturelements sind freiwillig (Tabelle 323). Ein
  Treffer nennt damit, welcher der beiden Baeume den Wert trug. Der Rohkanal liest die
  Ueberschrift seit demselben Tag zusaetzlich aus dem Seiteninhalt, ueber die
  ToUnicode-Zuordnung (`ci/zoo/glyphs.py`). Die Datei ist unveraendert, der Eintrag steht
  wieder in `manifest.stage_b.json`.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 6,4 s, 34069 Byte. `/Author` und `dc:creator` im XMP tragen den neutralen
  Namen, denn der Export übernimmt den Autor des Dokuments. `alt_text` steht unter
  `struct_alt`, `heading` unter `outlines` und im Seiteninhalt, `missing` und `refused` leer,
  zwei Revisionen wie vorher.

## Z03 `pdf_page_labels`: Seitenlabels

- **Werkzeug:** Word, zwei Abschnitte mit roemischer und arabischer Nummerierung.
- **Schritte:** Abschnittswechsel, `Footers(wdHeaderFooterPrimary).PageNumbers.Add`,
  `NumberStyle = wdPageNumberStyleLowercaseRoman` im ersten und
  `wdPageNumberStyleArabic` im zweiten Abschnitt, Export als getaggte PDF.
- **Grenze, gemessen und entscheidend:** dieser Word-Build schreibt **ueberhaupt kein**
  `/PageLabels` in die PDF. Der Katalog der erzeugten Datei traegt nur `/Lang`,
  `/MarkInfo`, `/Metadata`, `/Pages`, `/StructTreeRoot`, `/Type` und
  `/ViewerPreferences`. Die von pypdf gemeldeten Labels `['1', '2']` sind der
  rechnerische Ersatz der Bibliothek, kein Inhalt der Datei. Ein Label-Praefix mit
  freiem Text kennt die Oberflaeche von Word ohnehin nicht: waehlbar sind nur
  Zahlenformate und eine Kapitelnummer.
- **Folge:** die Klasse wird **nicht** erfunden. Sie bleibt in
  `manifest.stage_b.json` offen und geht als Befund in das Risikoregister
  (Plan 04-21). Den Marker als Fliesstext einzufuegen, damit der Rohkanal ihn findet,
  waere ein Scheinnachweis und ist unterlassen. Geeignete Werkzeuge waeren Adobe
  Acrobat (Plan 04-15) oder qpdf (Stufe A).

## Z04 `pdf_named_dests`: benannte Ziele, seit dem 23.12.2026 nicht mehr aus Word

- **Gebaut war:** Word, `Bookmarks.Add` mit dem Marker als Textmarkenname, `Hyperlinks.Add` als
  Querverweis darauf, Export mit `CreateBookmarks = wdExportCreateWordBookmarks`.
- **Grenze, gemessen:** Word schreibt **keinen Namensbaum**. Es entsteht `/Outlines` mit
  direkten Zielen (`<</Title(...)/Parent 16 0 R/Dest[ 3 0 R/XYZ ...]>>`), weder `/Names` noch
  `/Dests`. pypdf nennt fuer die Datei kein benanntes Ziel, der Kanal `pdf_structure` mit dem
  Ziel `names_dests` konnte also nie etwas finden, und die Datei belegte die Klasse nicht,
  deren Namen sie trug. Der Textmarkenname als Titel eines Lesezeichens ist das Leck von Z01,
  und dort liest ihn der Kanal jetzt (Ziel `outlines`).
- **Befund vom 22.12.2026, geschlossen am 23.12.2026.** Die Klasse kommt jetzt aus Adobe
  Acrobat, das nachweislich einen Namensbaum schreibt: Rezept und Messung in `acrobat.md`,
  Abschnitt Z04, Eintrag in `manifest.acrobat.json`. An Kanaelen, Zielen und Fundorten der
  Tabelle ist nichts geaendert, nur am Werkzeug. Die Word-Datei (18166 Byte, sha256
  `ec71583aea938109983f9400dc6b1fc41ed7b54879426d35afd35116d8640fe4`) steht noch in der
  Versionsgeschichte.
- **Der Erzeuger** `build_windows.ps1` kann die Word-Fassung fuer eine Messung weiter bauen
  und schreibt sie unter `pdf_named_dests.word.pdf`, damit ein voller Lauf die eingefrorene
  Datei nicht ueberschreibt.
- **Fuer Phase 5:** wer benannte Ziele nur im Namensbaum sucht, uebersieht die Lesezeichen
  von Word und das Verzeichnis `/Dests` von LibreOffice und Chromium.

## Z07 `docx_cropped_image`: beschnittenes Bild

- **Werkzeug:** Word, `InlineShapes.AddPicture` und `PictureFormat.CropBottom`.
- **Neu gebaut am 2026-12-26 (Plan 04-37):** Word Build **16.0.20625.20254**, Microsoft
  Windows 11 Pro 10.0.26200.0, Erzeuger `ci/zoo/build_windows.ps1 -Only docx_cropped_image`
  in einen eigenen leeren Bauordner, mit der Zeitgrenze des Erzeugers (180 s je Klasse,
  gebraucht 5,9 s). Die übrigen Dateien dieser Stufe behielten dabei ihren Bau vom
  18.12.2026 mit 16.0.20625.20232, bis Plan 04-41 sie am selben Tag ersetzte; nur diese
  eine Datei war in jenem Lauf ersetzt, sha256 aller anderen Dateien unter `ci/zoo/files/`
  war davor und danach gleich. Neuer Pin
  `ad4194ee6e2fbebe4dfea5a2dd34bb56dd005f66c482f3501d92b7e4cf2b4552`, 24924 Byte.
- **Ersetzt:** der Bau vom 18.12.2026 mit dem Pin
  `d6f4fff5f4779116a325d580b95d6ad4a763707045783b4d4b3a9cd3262e39df` (24920 Byte).
  Grund (Befund A aus 04-37, vom Ausführer am 26.12.2026 unabhängig nachgemessen): die
  Datei hatte `a:srcRect b="19433"`, nicht 45 Prozent. Die Schnittlinie lag bei Bildzeile
  338,4 von 420; die Markerzeile (Zeilen 310 bis 344) stand mit 28,4 ihrer 35 Zeilen im
  **sichtbaren** Teil. Wer die alte Datei in Word öffnete, las die Kanarie, die Klasse
  "Kanarie im abgeschnittenen Rand" war mit ihr nicht gezeigt. Dazu Befund B: beide
  Autorfelder trugen den Kontonamen des Erzeugerrechners.
- **Ursache der falschen 45-Prozent-Angabe:** der alte Erzeuger setzte
  `CropBottom = $shape.Height * 0.45`. `Height` ist die angezeigte Höhe, schon auf die
  Seitenbreite verkleinert (43,19 Prozent der Originalgröße); Word rechnet `CropBottom`
  aber in Punkten der **Originalgröße**. 45 Prozent der verkleinerten Höhe sind 19,433
  Prozent der Originalhöhe. Der neue Erzeuger nimmt die Originalhöhe aus Pixelhöhe und
  Auflösung des PNG (420 Pixel bei 96 dpi, 315,04 pt) und schneidet davon 45 Prozent ab.
  Nicht aus `ScaleHeight`: Word meldet `ScaleHeight` auf ganze Prozent gerundet (43,00
  statt 43,19), und diese Rundung allein schob den Schnitt im ersten Bau dieses Plans auf
  `b="45193"` (gemessen, Bau verworfen).
- **Schritte:** ein PNG von 1400 x 420 Pixeln wird mit `System.Drawing` gezeichnet, oben
  eine Textzeile ohne Marker, im unteren Streifen der Marker; Word fügt es ein und
  schneidet 45 Prozent der Originalhöhe unten ab. `word/media/image1.png` enthält danach
  jedes Pixel, auch das abgeschnittene.
- **Gemessener Zuschnitt der neuen Datei:** `a:srcRect b="45000"`, Schnittlinie bei
  Bildzeile 231; obere Textzeile (Zeilen 50 bis 90) ganz sichtbar, Markerzeile (Zeilen
  310 bis 344) ganz abgeschnitten, 79 Bildzeilen Abstand zwischen Schnittlinie und
  Markerzeile. Das Seitenverhältnis von `wp:extent` (5760720 zu 950310) weicht vom
  Verhältnis des beschnittenen Bildes um 0,022 Prozent ab: Word zeigt wirklich diesen
  Ausschnitt. `backend/tests/test_zoo_cropped_image.py` hält das in jedem Lauf fest, ohne
  Leseengine und ohne `ci/zoo/proof.py`, aus den Pixeln und `srcRect`, mit
  Positivkontrollen an gefälschten Bildern (eines wie die alte Datei).
- **Neutraler Autor:** `dc:creator` und `cp:lastModifiedBy` tragen
  `Sachbearbeitung Fachbereich 3`, denselben Namen wie die Acrobat-Runden (AR-04-02);
  `Company` in `docProps/app.xml` ist leer. Word nimmt den Autor aus der Anmeldung bei
  Office und nicht aus den lokalen Benutzerangaben, solange `Options.UseLocalUserInfo`
  nicht gesetzt ist. Der Erzeuger liest deshalb `UserName`, `UserInitials` und
  `Options.UseLocalUserInfo`, hält die Werte nur im Speicher, setzt
  `UseLocalUserInfo = true` und den neutralen Namen vor `Documents.Add` und stellt alle
  drei im `finally` zurück; ausgegeben oder in eine Datei geschrieben wird der alte Wert
  nie. Nachgemessen in der gebauten Datei (core.xml und app.xml), nicht aus der
  Einstellung geschlossen; danach ist `UserName` im Profil wieder der alte Wert (gemessen
  an der Länge, nicht am Wert). Restwirkung: wird der Kindprozess hart beendet, bleibt der
  neutrale Name im Word-Profil stehen, bis jemand ihn zurücksetzt; das ändert keine Datei.
  Nachtrag 26.12.2026 (Plan 04-41): Der Code steht nicht mehr in dieser Klasse, der Vaterlauf
  setzt die Identität für alle Klassen und stellt sie zurück (Abschnitt "Die neutrale
  Identität"); die Restwirkung eines hart beendeten Kindes entfällt damit.
- **Erzeugerprotokoll vom 2026-12-26, ohne Autorwert:**

```text
{"tool":"Microsoft Word","steps":["a PNG of 1400x420 pixels, the canary drawn into the lower strip, no Word help","InlineShapes.AddPicture: shown height 136.05 pt at ScaleHeight 43.00 percent (rounded by Word)","original height 315.04 pt from 420 pixels at the resolution of the PNG","PictureFormat.CropBottom = 141.77 pt, 45 percent of the ORIGINAL height","Options.UseLocalUserInfo, UserName and UserInitials set to the neutral name, put back afterwards","SaveAs2(wdFormatXMLDocument): word/media/image1.png keeps every pixel"],"key":"docx_cropped_image","version":"16.0.20625.20254","recipe":"recipes/stage_b.md","os":"Microsoft Windows 11 Pro 10.0.26200.0","status":"built","elapsed":5.9,"built":"2026-12-26","file":"docx_cropped_image.docx"}
{"key":"total","entries":1,"built":1,"timeout":0,"failed":0}
{"key":"options","status":"restored"}
```

- **Owner-Entscheid:** AR-04-08 (25.12.2026) hat die Lücke FP-2 nicht angenommen und
  einen Folgeplan vor Phase 5 verlangt. Zum Neubau fragte die Hauptsitzung am 25.12.2026
  "Nimmst du die Empfehlung so an: Fassung 3 freigeben, A1 und B1?", der Owner antwortete
  wörtlich "ja". A1 ist dieser Neubau; B1 (die übrigen Dateien der Stufe B mit neutralem
  Namen) setzt Plan 04-41 um.
- **Nachweis:** `embedded_image_ocr` auf `word/media/image1.png`.
- **Eintrag seit 26.12.2026 (Plan 04-38):** `docx_cropped_image` steht in
  `manifest.stage_b.json`, mit dem Pin oben, dem Build und dem Datum aus dem Protokoll
  oben und Markern und Nachweis gleich der Klassentabelle. Der Eintrag ruht auf der
  Messung mit der gepinnten Engine des Testabbilds (Tesseract 5.5.0, amd64, Abschnitt
  `z07_container_lokal` in `04-MEASUREMENTS.json`): Kanarie im gespeicherten Bild gelesen,
  nach wirklich angewendetem Zuschnitt nicht mehr, in der Kontrolle über denselben Weg
  wieder. Der strenge Manifestlauf endet mit Exit 0 (`entries=30 findings=0 open=0`).
- **Was die Eintragstests ohne Engine tun:** `backend/tests/zoo_engine.py` urteilt je
  Umgebung. Liest die Engine `deu` und `eng`, oder verlangt die Umgebung sie
  (`PII_OCR_REQUIRED=1` im Testschritt von `python.yml`, `PII_IN_CONTAINER=1` im
  Container), dann ist der volle Klassenbeleg verlangt und jede Verweigerung rot. Sonst
  muss der Kanal mit dem Namen der Engine verweigern; der Fall ist dann grün und steht als
  Warnung `EngineRefusal` im Bericht von pytest. Übersprungen wird nichts. Wer Z07 auf dem
  eigenen Rechner wirklich lesen will, braucht Tesseract mit `deu` und `eng` im Suchpfad.
- **Geschichte: warum die Datei vom 18.12. bis 26.12.2026 zurückgehalten war.** Die
  folgenden Punkte bis "Am Korpustor" beschreiben diesen früheren Stand. Sie bleiben
  stehen, damit niemand den Weg neu herausfinden muss.
- **Grenze dieses Rechners (Stand 18.12.2026):** Tesseract liegt hier unter
  `C:\Program Files\Tesseract-OCR` (5.4.0), steht nicht im Suchpfad und hat nur
  `eng` und `osd`, nicht `deu`. Der Kanal verlangt `deu+eng` und verweigert deshalb
  das Urteil. Das Abbild von `ubuntu-24.04` auf GitHub bringt Tesseract gar nicht mit
  (am 18.12.2026 im Readme des Runner-Abbilds geprueft), der Auftrag `gates` installiert
  die Engine dort aber seit `22f5357` samt `tesseract-ocr-deu` und `tesseract-ocr-eng`,
  und in dieser Umgebung gibt der Kanal ein Urteil (gemessen im Lauf 50449309977, in dem
  genau der Eintragstest dieser Klasse deswegen rot wurde). Der Haltegrund gilt damit je
  UMGEBUNG und nicht je Rechner. Die Datei liegt gebaut und
  mit sha256 festgenagelt im Baum, ist aber **nicht** in `manifest.stage_b.json`
  eingetragen.
- **Wo der Eintrag fällig war:** bei Plan **04-38** (seit dem 26.12.2026, vorher 04-18).
  Die Zahlen, auf denen ein Eintrag ruht, misst der Containerfall
  `backend/tests/test_container_zoo_cropped.py` mit der gepinnten Engine des Testabbilds
  (Tesseract 5.5.0, Plan 04-37 Task 3, Messschlüssel `l_04_zoo_z07`); 04-38 schreibt den
  Eintrag samt Eintragstests, 04-39 belegt ihn am echten Runner. Bis dahin hält der Pin in
  `HELD_BACK_PINS` die Datei am Korpustor.
- **Warum damals kein Eintrag, nachgemessen am 18.12.2026 nach dem Bau (nicht vermutet):** mit
  einem Eintrag laufen drei Faelle rot, zwei davon an derselben Ursache. `probe` gibt
  auf der fertigen Datei `missing = ['cropped_margin']` und
  `refused = ['tesseract is not available, so this channel gives no verdict']` zurueck.
  Rot werden dadurch
  `tests/test_zoo_class_proof.py::test_every_delivered_entry_proves_its_class_through_its_own_channels[docx_cropped_image]`
  an `assert sorted(result.missing) == []` und
  `tests/test_zoo_stage_b.py::test_every_frozen_class_proves_itself_through_its_own_channels[docx_cropped_image]`
  an `assert sorted(result.missing) == []`. Dritter Fall, aus der Zeile gelesen und nicht
  gemessen, weil ein Probeeintrag das Manifest aendern wuerde:
  `test_every_held_back_file_still_has_the_reason_that_holds_it_back` beanstandet
  `entry`, sobald der Schluessel im Fragment steht. Ohne den Eintrag ist der ganze Satz
  gruen. Nachtrag 19.12.2026: die Zahlenaussage des Eintrags braucht die gepinnte Engine
  der Pruefstufe und nicht die ungepinnte des Runners (die Linie zieht der Kommentar von
  `22f5357` in `.github/workflows/python.yml` selbst). Der Eintragstest behandelt
  Verweigerungen je Umgebung und verlangt dort, wo ein Urteil faellt, die volle
  Klassenzusicherung statt eines Fehlschlags; stumm geschaltet ist damit nichts.
- **Am Korpustor:** Seit 04-38 nennt das Manifest diese Datei, und der Haltepin in
  `HELD_BACK_PINS` ist entfallen; das Tor `backend/tests/test_ci_corpus.py` lässt sie über
  ihren Eintrag durch wie jede andere Klassendatei.
- **Am Korpustor, Stand bis 26.12.2026:** Diese Datei liegt eingecheckt im Baum und hat keinen
  Manifesteintrag, kommt an `backend/tests/test_ci_corpus.py` also nur ueber ihren Pin
  in `HELD_BACK_PINS` vorbei (Abschnitt "Gegenkontrolle derselben Bauart", Entscheid vom
  18.12.2026). Wer den Pin streicht, bevor der Eintrag nachgezogen ist, faerbt das
  Korpustor rot; wer den Eintrag nachzieht, darf den Pin streichen, weil dann das
  Manifest selbst die Datei nennt. Ihre Groesse haelt
  `test_every_frozen_file_stays_under_the_size_budget` seit demselben Tag mit unter der
  Grenze von 200 kB, damit eine entschuldigte Datei nicht unbemerkt wachsen kann.
- **Ursache in der Wirklichkeit:** Zuschneiden in Word loescht keine Pixel. Wer eine
  Adresse aus einem Scan "wegschneidet", liefert sie im Paket vollstaendig mit.

## Z10 `docx_textbox_fallback`: Textfeld-Fallback

- **Werkzeug:** Word, `Shapes.AddTextbox`.
- **Schritte:** der Text des Feldes traegt den Marker `fallback`, der
  `AlternativeText` der Form traegt den Marker `choice`.
- **Nachweis:** `zip_member_raw` auf `word/document.xml`.
- **Grenze, gemessen:** Word spiegelt beides in **beide** Zweige von
  `mc:AlternateContent`: der `mc:Choice`-Zweig (wps) und der `mc:Fallback`-Zweig
  (VML, `v:shape ... alt="..."`) tragen jeweils Text und Alternativtext. Zwei
  zweigexklusive Kanarien sind ueber COM nicht erreichbar; der Plan verlangt
  "verschiedene Kanarien", und verschieden sind sie, nur nicht trennbar nach Zweig.
  Im Fallback steht zusaetzlich `o:gfxdata`, eine base64-kodierte Kopie der Form:
  dort findet eine Rohsuche nichts, was ein eigener Befund fuer Phase 5 ist.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 5,0 s, unter der neutralen Identität. `missing` und `refused` leer, jeder
  Marker in denselben Teilen und gleich oft wie in der Datei vom 18.12.2026.
- **Geschichte, Datei vom 18.12.2026:** nach der Korrektur der
  PSObject-Huelle am 18.12.2026 um 18:06 in 5,2 s gebaut. `probe` findet `choice` und
  `fallback` in `word/document.xml`, `missing` und `refused` leer.
- **Ursache in der Wirklichkeit:** ein Schwaerzer, der nur den modernen Zweig
  bearbeitet, laesst die Kopie im Fallback stehen, und alte Leser zeigen genau die.

## Z11 `docx_smartart`: SmartArt

- **Werkzeug:** Word, `Shapes.AddSmartArt`.
- **Schritte:** `SmartArtLayouts(1)`, Knoten 1 traegt den Marker `diagram_data`,
  Knoten 2 den Marker `diagram_drawing`.
- **Nachweis:** `zip_member_raw` auf `word/diagrams/data1.xml` und
  `word/diagrams/drawing1.xml`.
- **Gemessen:** beide Teile tragen beide Marker, weil Word den Knotentext in den
  Zeichnungszwischenspeicher spiegelt. Die Datei bringt ausserdem `layout1.xml`,
  `quickStyle1.xml` und `colors1.xml` mit.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 7,3 s, unter der neutralen Identität. `missing` und `refused` leer, jeder
  Marker in denselben Teilen und gleich oft wie in der Datei vom 18.12.2026.
- **Geschichte, Datei vom 18.12.2026:** damals um 18:06 in 4,3 s
  gebaut. `probe` findet beide Marker und nennt als Fundort `data1.xml`, weil der Kanal
  beim ersten Treffer aufhoert; eine Suche Mitglied fuer Mitglied belegt, dass **beide**
  Marker in `data1.xml` **und** in `drawing1.xml` stehen. `missing` und `refused` leer.
- **Ursache in der Wirklichkeit:** Organigramme tragen Namen, und der Text steckt
  zweimal im Paket, nie im Hauptteil.

## Z12 `docx_chart_cache`: Diagramm-Cache

- **Werkzeug:** Word und Excel, `Shapes.AddChart2`.
- **Schritte:** `AddChart2(-1, xlColumnClustered, ...)`, `ChartData.Activate` oeffnet
  die Arbeitsmappe in Excel; Zelle A2 traegt den Marker `chart_xml` und wird zum
  Rubrikennamen im Zwischenspeicher des Diagramms, Zelle F20 traegt den Marker
  `embedded_xlsx` und liegt ausserhalb des Diagrammbereichs; `Chart.Refresh`, Excel
  beendet sich, `SaveAs2`.
- **Nachweis:** `zip_member_raw` auf `word/charts/chart1.xml`, rekursiv in
  `word/embeddings/*.xlsx`. Gemessen: `chart_xml` steht in `chart1.xml`,
  `embedded_xlsx` in `word/embeddings/Microsoft_Excel_Worksheet.xlsx!xl/sharedStrings.xml`.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 6,6 s, unter der neutralen Identität. Beide Autorfelder des Dokuments und
  beide der eingebetteten Arbeitsmappe tragen den neutralen Namen. `missing` und `refused`
  leer, jeder Marker in denselben Teilen wie vorher: `chart_xml` dreimal in `chart1.xml` und
  einmal in der Arbeitsmappe, `embedded_xlsx` nur in der Arbeitsmappe.
- **Fallgrube, gemessen am 26.12.2026: der veraltete Cache.** Excel gibt eine geänderte Zelle
  verzögert an das Diagramm von Word weiter. Beendet der Erzeuger Excel vorher, speichert Word
  den alten Rubrikennamen: Das geschah in zwei von sechs Läufen des alten Ablaufs. `probe`
  merkt davon nichts, weil derselbe Marker in der Arbeitsmappe steht und der Kanal mit dem
  ersten Fund zufrieden ist. Der Erzeuger liest den Rubrikennamen deshalb aus dem Diagramm
  zurück, bevor Excel endet (übernommen nach 91 bis 141 ms), und nach dem Speichern noch
  einmal aus `chart1.xml`; fehlt er, ist die Klasse nicht gebaut. Danach waren acht von acht
  Läufen richtig. `test_every_slot_stands_in_each_part_its_class_is_about` hält die Teile je
  Klasse in jedem Lauf fest.
- **Geschichte:** am 18.12.2026 um 18:06 in 9,8 s mit Build 16.0.20625.20232 gebaut, unter dem
  Namen des Erzeugerkontos (sha256
  `f9e31ab83776038d4be246f1dd619a04557c024ce737068dc7ca9b1a7d7a37f2`, 27915 Byte).
- **Ursache in der Wirklichkeit:** das Diagramm zeigt nur die Rubriken, die
  eingebettete Arbeitsmappe traegt die ganze Tabelle, oft mit Rohdaten.

## Z13 `docx_data_binding`: Datenbindung

- **Werkzeug:** Word, `CustomXMLParts.Add` und `ContentControl.XMLMapping`.
- **Schritte:** ein eigener XML-Teil mit dem Marker `custom_xml`, ein
  Inhaltssteuerelement (`wdContentControlText`), dessen `Title` den Marker
  `bound_control` traegt, `XMLMapping.SetMapping` auf `/zoo/leak`; `IsMapped` wird
  zurueckgelesen und ein nicht gebundenes Element ist ein Abbruch.
- **Nachweis:** `zip_member_raw` auf `customXml/item1.xml` und `word/document.xml`.
  Gemessen am eingefrorenen Stand: der gebundene Wert steht in `word/document.xml`
  **und** in `customXml/item1.xml`, der Titel nur im Hauptteil.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 4,3 s, unter der neutralen Identität. `missing` und `refused` leer, jeder
  Marker in denselben Teilen und gleich oft wie in der Datei vom 18.12.2026.
- **Geschichte, Datei vom 18.12.2026:** damals um 18:06 in 5,2 s
  gebaut. `missing` und `refused` leer.
- **Ursache in der Wirklichkeit:** wer nur den Hauptteil schwaerzt, laesst die
  gebundenen Daten stehen; beim naechsten Oeffnen traegt Word sie wieder ein.

## Z14 `docx_glossary`: Glossar

- **Werkzeug:** Word, `ContentControl.SetPlaceholderText`.
- **Schritte:** Inhaltssteuerelement anlegen, Platzhaltertext auf den Marker setzen
  (siehe die Tabelle der Aufrufformen oben).
- **Nachweis:** `zip_member_raw` auf `word/glossary/document.xml`. Gemessen: der
  Platzhalter steht dort als `w:docPart` mit `w:docPartBody`; am eingefrorenen Stand
  steht er zusaetzlich im Hauptteil, weil das Steuerelement im Dokument stehen bleibt.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 4,9 s, unter der neutralen Identität. `missing` und `refused` leer, jeder
  Marker in denselben Teilen und gleich oft wie in der Datei vom 18.12.2026.
- **Geschichte, Datei vom 18.12.2026:** damals um 18:06 in 3,9 s
  gebaut, die schnellste Klasse des Satzes. `missing` und `refused` leer.
- **Verworfener Weg:** ein Baustein ueber eine Vorlage (`Template.BuildingBlockEntries.Add`)
  landet zwar in der `.dotx`, aber `SaveAs2` nach `.docx` laesst den Glossarteil
  fallen (gemessen). `BuildingBlock.Value` auf dem Standardplatzhalter weist Word mit
  "PlaceholderText ist eine schreibgeschuetzte Eigenschaft" ab.
- **Ursache in der Wirklichkeit:** Schnellbausteine und Platzhalter wandern mit
  Behoerdenvorlagen von Dokument zu Dokument und stehen in keiner Ansicht.

## Z15 `docx_header_variants`: Kopfzeilen-Varianten

- **Werkzeug:** Word, `PageSetup` und `Section.Headers`.
- **Schritte:** drei Seiten ueber zwei Seitenumbrueche (die Seitenzahl wird mit
  `ComputeStatistics(wdStatisticPages)` zurueckgelesen),
  `DifferentFirstPageHeaderFooter` und `OddAndEvenPagesHeaderFooter` beide wahr, die
  drei Kopfzeilen tragen je einen eigenen Marker.
- **Nachweis:** `zip_member_raw` auf `word/header1.xml` bis `header3.xml`. Gemessen:
  `header1.xml` traegt die gerade Seite, `header2.xml` die ungerade,
  `header3.xml` die erste; die Nummerierung folgt der Reihenfolge des Schreibens, nicht
  der Bedeutung, deshalb nennt der Vertrag alle drei Teile und keiner einzeln. Am
  eingefrorenen Stand nachgemessen: `header_first` in `header3.xml`, `header_even` in
  `header1.xml`, `header_odd` in `header2.xml`, jeder Marker in genau einem Teil.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 5,5 s, unter der neutralen Identität. `missing` und `refused` leer, jeder
  Marker in denselben Teilen und gleich oft wie in der Datei vom 18.12.2026.
- **Geschichte, Datei vom 18.12.2026:** damals um 18:06 in 4,1 s
  gebaut. `missing` und `refused` leer.
- **Ursache in der Wirklichkeit:** nur eine der drei Kopfzeilen ist auf Seite 1
  sichtbar; die beiden anderen stehen trotzdem im Paket.

## Z17 `docx_properties`: Dokumenteigenschaften

- **Werkzeug:** Word, `BuiltInDocumentProperties` und `CustomDocumentProperties`.
- **Schritte:** Autor, Titel und Stichwoerter tragen je einen Marker (ueber
  `InvokeMember`, weil PowerShell die indizierte Eigenschaft `Item` sonst nicht
  setzen kann); eine eigene Eigenschaft `ZooClass` mit dem Wert `Z17` erzwingt
  `docProps/custom.xml`, traegt aber selbst keinen Kanarienwert.
- **Nachweis:** `zip_member_raw` auf `docProps/core.xml`, `app.xml` und `custom.xml`.
  Gemessen am eingefrorenen Stand: alle drei Marker stehen in `core.xml`, und weder
  `app.xml` noch `custom.xml` traegt einen davon. Der Vertrag nennt die drei Teile
  trotzdem, weil Word die Verteilung je Eigenschaft selbst waehlt.
- **Neu gebaut am 26.12.2026 (Plan 04-41, B1), am eingefrorenen Stand gemessen:** Word Build
  16.0.20625.20254, 4,4 s, unter der neutralen Identität. `missing` und `refused` leer, jeder
  Marker in denselben Teilen und gleich oft wie in der Datei vom 18.12.2026.
  `dc:creator` ist die Kanarie `core_creator`, denn das Rezept setzt den Autor ausdrücklich;
  `cp:lastModifiedBy` schreibt Word beim Speichern selbst, dort steht der neutrale Name.
- **Geschichte, Datei vom 18.12.2026:** damals um 18:06 in 4,1 s
  gebaut. `missing` und `refused` leer.
- **Ursache in der Wirklichkeit:** der Autor eines Vermerks ist die haeufigste
  Nebenwirkung einer Herausgabe, und keine Druckansicht zeigt ihn.
