---
phase: quick-261218-g3s
plan: 01
subsystem: ci/zoo stage B producer
tags: [powershell, word-com, timeout, zoo, stage-b]
requires: [ci/zoo/build_windows.ps1, ci/zoo/recipes/stage_b.md]
provides: ["wall-clock limit per class", "timeout record", "non-zero exit code", "self healing option snapshot"]
affects: [plan 04-11 rebuild of the Word classes]
key-files:
  created: []
  modified:
    - ci/zoo/build_windows.ps1
    - ci/zoo/recipes/stage_b.md
decisions:
  - "one child process per class instead of a watchdog in the parent, because a blocked COM call blocks its own STA thread"
  - "default 180 s, derived from three measurements and written into the recipe with its derivation"
  - "the three Word switches that read false were NOT reset: a hard kill provably never wrote them"
metrics:
  duration: "about 75 minutes including the probes"
  completed: 2026-12-18
---

# Quick 261218-g3s: Zeitgrenze je Klasse im Stufe-B-Erzeuger Summary

Der Erzeuger haelt jetzt eine harte Wanduhrgrenze je Klasse: ein Kindprozess je Klasse
mit eigener Word-Instanz, `-TimeoutSeconds` mit dem gemessenen Standard 180, eine
`timeout`-Zeile mit Dauer und Grund, eine `total`-Zeile, Rueckgabewert 1 und ein
Optionsschnappschuss, den der naechste Lauf auch nach einem harten Beenden repariert.

## Was gebaut wurde

| Task | Inhalt | Commit |
|---|---|---|
| 1 | `-TimeoutSeconds`, `-ChildClass`, Kindmodus, gebundene Schleife, `total`-Zeile, Exitcode, Schnappschuss | `41af632` |
| 2 | die Grenze absichtlich ausloesen, fuenf Messungen (keine Dateiaenderung noetig) | keiner |
| 3 | Abschnitt `## Die Zeitgrenze je Klasse` plus Markerhygiene im Rezept | `f73ed19` |

Die zwoelf Klassenfunktionen sind byte-gleich geblieben, belegt ueber den sha256 ihres
Bereichs zwischen den beiden Markern, gegen die Kopie von vor der Aenderung:

```
class region unchanged c632a1c65a8ef99f1efce9e09a1818eb484c6f6e3774e551126ad4ad5c3dde82
markers present
```

`parse ok` unter Windows PowerShell 5.1. Weder Halbgeviert- noch Geviertstrich in beiden
Dateien.

## Der Zustand der Word-Optionen auf diesem Rechner, gemessen

Auftrag des Orchestrators war: die vierzehn Schalter plus `AutoCorrect.ReplaceText` live
auslesen, melden, und bei `false` auf die Word-Standardwerte zuruecksetzen, weil der
abgebrochene Lauf von 09:42 keinen Schnappschuss hinterlassen hat. Gemessen um 11:44 mit
einer kurzlebigen, nur lesenden Word-Instanz:

| Schalter | gelesener Wert |
|---|---|
| CheckSpellingAsYouType | **False** |
| CheckGrammarAsYouType | True |
| SuggestSpellingCorrections | True |
| AutoFormatAsYouTypeReplaceQuotes | True |
| AutoFormatAsYouTypeReplaceSymbols | True |
| AutoFormatAsYouTypeReplaceOrdinals | True |
| AutoFormatAsYouTypeReplaceFractions | True |
| AutoFormatAsYouTypeReplacePlainTextEmphasis | True |
| AutoFormatAsYouTypeReplaceHyperlinks | True |
| AutoFormatAsYouTypeFormatListItemBeginning | True |
| AutoFormatAsYouTypeDefineStyles | **False** |
| AutoFormatAsYouTypeApplyHeadings | **False** |
| AutoFormatAsYouTypeApplyBulletedLists | True |
| AutoFormatAsYouTypeApplyNumberedLists | True |
| AutoCorrect.ReplaceText | True |

Die Datei `%TEMP%\zoo-word-options.json` existierte nicht, wie vom Orchestrator erwartet.

**Nichts davon wurde zurueckgesetzt, und zwar aus einem gemessenen Grund.** Die Annahme
des Auftrags war, die `false`-Werte stammten aus dem abgebrochenen Lauf. Elf von
vierzehn Schaltern stehen aber auf `true`, obwohl der Lauf alle vierzehn auf `false`
gesetzt hatte und sein `finally` nie lief. Das passt nur zu einer Erklaerung: ein hart
beendetes Word schreibt seine Optionen gar nicht erst ins Profil. Diese Erklaerung ist
nachgemessen und nicht geraten, mit einem Schalter, der gerade `true` stand, damit die
Probe nichts verschlimmern kann:

```
in instance 1 before: True
in instance 1 after setting false: False
hard killing WINWORD id 5124
in a fresh instance 2 after the hard kill: True
leftover WINWORD after the probe: 0
```

Folge: der Lauf von 09:42 hat das Profil des Owners nie veraendert, und die drei
`false`-Werte sind keine Beschaedigung. Zwei davon,
`AutoFormatAsYouTypeDefineStyles` und `AutoFormatAsYouTypeApplyHeadings`, sind in einem
Standard-Word ohnehin aus, anders als im Auftrag angenommen ("alle vierzehn sind in
einem Standard-Word true" stimmt fuer diese beiden nicht). Der dritte,
`CheckSpellingAsYouType`, weicht vom Word-Standard ab und ist damit sehr wahrscheinlich
eine eigene Einstellung des Owners. Ihn auf `true` zu setzen haette eine
Owner-Einstellung ueberschrieben, gestuetzt auf eine widerlegte Annahme. Deshalb steht er
unveraendert auf `False`.

**Ehrlich gesagt:** es gibt keine gemessenen Vorwerte des Owners von vor dem 09:42-Lauf,
die sind mit dem Abbruch verloren. Die Werte oben sind die heute gemessenen, keine
rekonstruierten. Wenn der Owner die Rechtschreibpruefung-waehrend-der-Eingabe doch
eingeschaltet haben will, ist das ein Handgriff: in Word unter Optionen, Dokumentpruefung,
oder ein Einzeiler, den ich auf Zuruf liefere.

## Die Messungen der Grenze, nicht die Behauptung

### Probe 1, die Grenze loest aus (11:47)

`-Only pdf_structtree -TimeoutSeconds 1 -Out <Wegwerfordner>`, Ausgabe woertlich:

```
{"key":"cleanup","status":"killed","process":"WINWORD","id":16180}
{"tool":"Microsoft Word","steps":[],"key":"pdf_structtree","version":"16.0.20625.20232","recipe":"recipes/stage_b.md","os":"Microsoft Windows 11 Pro 10.0.26200.0","elapsed":1,"status":"timeout","reason":"no return within 1 s","built":"2026-12-18","file":""}
{"key":"total","entries":1,"built":0,"timeout":1,"failed":0}
{"key":"options","status":"restored"}
--- exit code: 1
```

Beweist: **die Grenze greift.** Nicht: dass Word wieder speichert.

### Probe 2, kein Rest nach dem Ablauf (11:47)

WINWORD- und EXCEL-Prozesse vor dem Lauf: **0**. Nach dem Lauf plus vier Sekunden
Wartezeit: **0**. Die `cleanup`-Zeile oben zeigt, dass dazwischen tatsaechlich ein
WINWORD (id 16180) hart beendet werden musste, das Aufraeumen ist also nicht leer
gelaufen. Beweist: **die Grenze greift**, genauer ihr Aufraeumpfad.

### Probe 3, die Hygiene ueberlebt den Ablauf (11:46 und 11:48)

Dieselben drei Werte vor und nach Probe 1, mit einer nur lesenden Instanz:

```
=== before probe 1 ===            === after probe 1 ===
CheckSpellingAsYouType = False    CheckSpellingAsYouType = False
AutoFormatAsYouTypeReplaceQuotes = True   AutoFormatAsYouTypeReplaceQuotes = True
AutoCorrect.ReplaceText = True    AutoCorrect.ReplaceText = True
snapshot file present: False      snapshot file present: False
```

Drei gleiche Paare, Schnappschussdatei danach weg. Beweist: **die Grenze greift**, ohne
das Profil zu hinterlassen.

### Probe 4, die selbstheilende Wiederherstellung (11:48)

Schnappschussdatei von Hand mit drei absichtlich anderen Werten angelegt
(`{"CheckSpellingAsYouType":true,"AutoFormatAsYouTypeReplaceQuotes":false,"AutoCorrectReplaceText":false}`),
dann Probe 1 erneut:

```
{"key":"options","status":"restored"}        <- die Reparatur beim Start
{"key":"cleanup","status":"killed","process":"WINWORD","id":2900}
{"tool":"Microsoft Word",...,"elapsed":1,"status":"timeout","reason":"no return within 1 s",...}
{"key":"total","entries":1,"built":0,"timeout":1,"failed":0}
{"key":"options","status":"restored"}        <- die regulaere Wiederherstellung
--- exit code: 1
--- after:
CheckSpellingAsYouType = True
AutoFormatAsYouTypeReplaceQuotes = False
AutoCorrect.ReplaceText = False
snapshot file present: False
```

Die drei Schalter tragen exakt die Werte des untergeschobenen Schnappschusses, die Datei
ist weg. Beweist: **die Reparatur eines hinterlassenen Schnappschusses funktioniert**,
belegt statt behauptet. Danach habe ich die drei Schalter wieder auf die um 11:44
gemessenen Werte gesetzt und zurueckgelesen: `False`, `True`, `True`.

### Probe 5, die Trennung der Fragen (11:49 bis 11:52)

`-Only docx_properties -TimeoutSeconds 180`:

```
{"key":"cleanup","status":"killed","process":"WINWORD","id":8144}
{"tool":"Microsoft Word","steps":[],"key":"docx_properties","version":"16.0.20625.20232","recipe":"recipes/stage_b.md","os":"Microsoft Windows 11 Pro 10.0.26200.0","elapsed":180,"status":"timeout","reason":"no return within 180 s","built":"2026-12-18","file":""}
{"key":"total","entries":1,"built":0,"timeout":1,"failed":0}
{"key":"options","status":"restored"}
--- exit code: 1
WINWORD/EXCEL after: 0
```

Beweist: **die Grenze greift auch mit dem Standardwert** und **Word speichert auf diesem
Rechner weiterhin kein DOCX**, auch nach dem Neustart nicht. Das ist kein Mangel dieser
Aenderung, sondern genau der Haenger, auf den Plan 04-11 wartet. Kein Gate.

### Das Gate des Plans, so wie es im Plan steht

```
timeout fired, exit 1, processes 0 before and 0 after
```

## Abweichungen

1. **[Auftrag korrigiert] Die Word-Optionen wurden nicht zurueckgesetzt.** Begruendung,
   Messung und Restrisiko stehen oben im eigenen Abschnitt. Ein Standard-Word hat
   `AutoFormatAsYouTypeDefineStyles` und `AutoFormatAsYouTypeApplyHeadings` aus, nicht
   an, und ein hart beendetes Word schreibt seine Optionen nachweislich nicht ins
   Profil. Entscheidung liegt beim Owner, ein Handgriff genuegt.
2. **[Sprachregel] `recipes/stage_b.md` bleibt in ASCII-Umschrift.** Der neue Text nutzt
   `gehoeren`, `aendert`, `Pruefseite` wie der Rest der Datei, statt zwei Schreibweisen
   in einer Datei zu mischen. Das weicht von der Projektregel "echte Umlaute" ab. Der
   Owner kann die ganze Datei spaeter in einem eigenen Schritt umstellen, das ist eine
   reine Suchen-und-Ersetzen-Aenderung ohne Codeberuehrung. Entscheidung des
   Orchestrators, hier nur dokumentiert. Diese Zusammenfassung nutzt dieselbe Umschrift
   wie die uebrigen Dateien unter `.planning/phases/04-*`, aus demselben Grund.
3. **Nichts an Plan 04-11 angefasst.** `ci/zoo/manifest.stage_b.json`,
   `ci/zoo/files/` und `04-11-SUMMARY.md` sind unberuehrt; alle Proben schrieben in
   Wegwerfordner unter `%TEMP%`, die danach geloescht wurden. `git status` zeigt nur die
   beiden geplanten Dateien und dieses Quick-Verzeichnis.

## Entscheidungen

- **Kindprozess je Klasse statt Waechter im Vaterprozess.** Ein blockierter COM-Aufruf
  blockiert den STA-Faden seiner eigenen Laufumgebung; ein Waechter auf demselben Faden
  kann nicht laufen, und ein `__ComObject` laesst sich nicht in einen Job marshallen.
  Die Prozessgrenze ist die einzige Stelle, an der eine Grenze greifen kann.
- **Der Vater haelt waehrend eines Klassenbaus keine Word-Instanz.** Deshalb gehoert
  jeder WINWORD/EXCEL ausserhalb der Ausgangsliste dem toten Kind, und der vorhandene
  Abgleich bleibt der richtige Griff.
- **Die Kinder stellen keine Optionen zurueck.** Nur der Vater besitzt Schnappschuss und
  Wiederherstellung, sonst koennte ein hart beendetes Kind das Profil veraendert
  hinterlassen.
- **Preis benannt:** ein Word-Start je Klasse, rund eine Minute auf eine knappe
  Viertelstunde Lauf.

## Was offen bleibt

- Der Neubau der neun Word-Klassen gehoert zu Plan 04-11 und wartet weiter auf einen
  Rechner, dessen Word wieder DOCX speichert (Probe 5 oben).
- Die Grenze ist noch nie im Erfolgsfall gelaufen, also noch nie ueber einen Lauf, in dem
  eine Klasse wirklich fertig wird. Der `built`-Pfad des Kindmodus (ZOORECORD-Zeile
  lesen, `status built`, Exit 0, Durchreichen der `options`-Zeilen) ist auf diesem
  Rechner nicht messbar, solange Word nicht speichert; die PDF-Klassen scheitern hier
  schon am Word-Start innerhalb einer Sekunde. Das ist der erste Punkt, den der Lauf von
  04-11 mitbelegen muss.
- `STATE.md` und `ROADMAP.md` wurden nicht angefasst: Quick-Aenderung innerhalb von
  Phase 4, deren Zaehlung Plan 04-11 fuehrt.
- Nicht gepusht. Beide Commits liegen lokal auf `main`, Phase 4 bleibt bis 04-18
  bewusst ungepusht.

## Threat Flags

Keine. Die Aenderung installiert kein Paket, oeffnet keinen Netzpfad und fuehrt keinen
fremden Eingabewert aus: der Klassenschluessel wird vor dem Start gegen `$order`
geprueft, und der Host ist die laufende `powershell.exe` ueber
`(Get-Process -Id $PID).Path` statt eines ueber PATH aufgeloesten Namens (T-G3S-01).

## Self-Check: PASSED

- `ci/zoo/build_windows.ps1` vorhanden, geaendert, parst, Klassenbereich-Hash gleich
- `ci/zoo/recipes/stage_b.md` vorhanden, geaendert, Gate gruen
- Commit `41af632` vorhanden
- Commit `f73ed19` vorhanden
- `ci/zoo/manifest.stage_b.json` und `ci/zoo/files/` unberuehrt
