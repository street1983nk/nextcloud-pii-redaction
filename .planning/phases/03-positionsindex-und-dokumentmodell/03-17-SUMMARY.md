---
phase: 03-positionsindex-und-dokumentmodell
plan: 17
subsystem: sandbox-profiles, ci, measurements
tags: [DOC-01, DOC-02, DOC-03, DOC-04, T-03-44, T-03-45, T-03-46, T-03-28, T-03-30, T-03-36, messung, owner-entscheid, accepted-risks]
requires:
  - phase: 03-14
    provides: Containertests mit den Schlüsseln l_03_*, Leiter, Hochrechnung, Indexdeckel-Vorschlag
  - phase: 03-15
    provides: ci/hints.sh, canary.sh mit Index-Ausnahme, Blockschrift als Strichschrift
  - phase: 03-16
    provides: Playwright-Raster der Phase 3 (acht neue Zustände)
provides:
  - "03-MEASUREMENTS.json: Abschnitt l_03_measure mit amd64, arm64, run, sha und den 18 Schlüsseln l_03_* aus Lauf 49851687229"
  - "Profil index: RLIMIT_AS 1024 MiB, Wanduhr 510 s; Profil index_ocr: RLIMIT_AS 1536 MiB, Wanduhr 120 s je Seite (gemessen, mit Begründungskommentar)"
  - "NEED des RAM-Wächters: index 640 MiB, index_ocr 832 MiB (Spitzen-RSS x 1,25, Raster 64 MiB)"
  - "MAX_INDEX_BYTES 256 MiB, jetzt mit Messwert statt Startwert begründet"
  - "test_jail_profiles.py: je Wert ein Tor für Zahl, Rundung und Kommentar (VmPeak, VmHWM, Lauf, Datum)"
  - "03-ACCEPTED-RISKS.md: AR-03-01 bis AR-03-14 mit Messwert und wörtlichem Owner-Entscheid"
  - "ci/lib.sh: db_query liefert auf dem MariaDB-Bein ein leeres Feld für NULL wie das SQLite-Bein"
  - "test_container_soffice.py: Renderarbeit übergibt den Ausgabeordner; test_container_bombs.py nimmt index_failed in die geschlossene Liste"
  - "Gegenprobe beider Leitern als absteigende Sprossen CAPPED_RUNGS (256, 192, 128, 96) MiB mit Abbruch beim ersten Treffer; capped_problems prüft as_limit, VmPeak unter dem Deckel und dass nichts liegen bleibt"
  - "03-MEASUREMENTS.json: Abschnitt l_03_capped_recheck mit den Sprossen beider Architekturen aus Lauf 50062550025"
  - "ci/convert_corpus.py: Wandlung nebenläufig (PII_CONVERT_WORKERS, größte Quelle zuerst), sha256 je Wandlung im Manifest, Prüfmodus --check"
  - "sandbox.yml: Zwischenspeicher der Korpus-Wandlung mit Fingerabdruck aus Quellen und Wandler, Volllauf ohne Speicher per schedule und fresh_convert, Zeilen CORPUS-CONVERT-KEY und CORPUS-CONVERT-CACHE, timeout-minutes 150"
affects: [03-18, 04, 07]
tech-stack:
  added: []
  patterns:
    - "Grenze setzen heißt: Messwert beider Architekturen, Faktor, Raster, Lauf-ID und Datum im Kommentar, dazu ein Test, der Zahl, Rundung und Kommentar prüft (Muster detect aus 02-28)"
    - "Eine Ursache wird belegt, nicht vermutet: die Bombe wurde ohne Container im echten Indexweg nachgestellt, bevor die geschlossene Liste erweitert wurde"
key-files:
  created:
    - .planning/phases/03-positionsindex-und-dokumentmodell/03-MEASUREMENTS.json
    - .planning/phases/03-positionsindex-und-dokumentmodell/03-ACCEPTED-RISKS.md
  modified:
    - backend/src/pii_redaction_backend/sandbox/profiles.py
    - backend/src/pii_redaction_backend/resources/memory_guard.py
    - backend/src/pii_redaction_backend/index/store.py
    - backend/tests/test_jail_profiles.py
    - backend/tests/test_memory_guard.py
    - backend/tests/test_container_bombs.py
    - backend/tests/test_container_soffice.py
    - ci/lib.sh
    - ci/convert_corpus.py
    - .github/workflows/sandbox.yml
    - backend/tests/test_container_index.py
    - backend/tests/test_container_index_helpers.py
    - backend/tests/test_ci_convert_corpus.py
    - backend/tests/test_workflows.py
    - .planning/ROADMAP.md
    - .planning/phases/03-positionsindex-und-dokumentmodell/deferred-items.md
key-decisions:
  - "03-17: Grenzen des Index-Kinds auf 1024 MiB und 510 s, des OCR-Kinds auf 1536 MiB; NEED 640 und 832 MiB; MAX_INDEX_BYTES bleibt 256 MiB (Owner 17.12., Werte aus Lauf 49851687229 beider Architekturen)"
  - "03-17: OCR-Schnitt bleibt ein Kind je Seite; _next_uid aus dem Kopf und eine schärfere Kandidatenregel werden ein eigener Plan mit Messung"
  - "03-17: image_dropped wird in Phase 3 nicht gebaut, die Restwirkung ist mit den gemessenen Zahlen angenommen"
  - "03-17: Render-Wanduhr bleibt 60 s, die Lücke für bildreiche Seiten wird im nächsten Lauf nachgemessen"
  - "03-17: index_failed ist ein geschlossenes Ergebnis eines Bombenlaufs; der Produktfix (Text von Binärträgern nicht indexieren) wird ein eigener Plan"
  - "03-17: die Gegenprobe eines Deckels ist kein fester Wert, sondern eine absteigende Leiter mit Abbruch beim ersten Treffer; ein fester Wert dicht am Bedarf macht den Ausgang zum Münzwurf (belegt in zwei Läufen mit vertauschten Rollen der Architekturen)"
  - "03-17: die Korpus-Wandlung wird zwischengespeichert und läuft nebenläufig, Umfang unverändert; ein Treffer gilt nur bei passendem Fingerabdruck aus Quellen und Wandler und nach bestandenem --check, dazu ein wöchentlicher Volllauf ohne Speicher (Owner-Auftrag 17.12.)"
requirements-completed: []
duration: ca. 600 min (drei CI-Runden)
completed: 2026-12-17
---

# Phase 3 Plan 17: Push, Messauswertung, Owner-Entscheide, RESIDUAL Summary

Die Messung der Phase 3 lief im CI auf beiden Architekturen, vier Fehlschläge wurden auf drei Ursachen zurückgeführt und zwei davon behoben; der Owner hat die gemessenen Grenzen gesetzt (Index 1024 MiB und 510 s, OCR 1536 MiB, NEED 640 und 832 MiB, Indexdeckel 256 MiB) und dreizehn Restwirkungen angenommen. Der dritte Lauf (50062550025 auf SHA 31025a4) ist auf **amd64 und arm64 grün**: der rote Test war eine Gegenprobe auf der Kante des Bedarfs, deren Ausgang in zwei Läufen zwischen den Architekturen hin und her sprang, und steckt jetzt in einer absteigenden Leiter mit Messwert; die Zeitgrenze fiel, weil die Korpus-Wandlung zwischengespeichert wird und nebenläufig läuft, ohne dass ein Test oder eine Datei aus dem Lauf genommen wurde (arm64 110,1 min statt 120,8 min Abbruch).

## Ergebnis

### Task 1: Push und Läufe (Checkpoint)

Freigabe des Owners für `5879d13a9a9bb6b98a23751c413a9d3fa010421a`; gepusht auf den Zweig `phase-03`. Ergebnis des ersten Laufs:

| Workflow | amd64 | arm64 |
|---|---|---|
| Python gates | success | - |
| Security scans | success | - |
| PHP gates | success | - |
| Deploy through HaRP | 4 von 5 Beinen grün, stable35 mariadb rot | 3 von 3 Beinen grün |
| Sandbox and network proof | failure (4 von 146 Tests) | cancelled durch den fail-fast der Matrix |

Alle l_03-Messtests liefen auf beiden Architekturen vollständig durch und schrieben ihre 18 Schlüssel; der arm64-Lauf wurde erst in den detect-Varianten abgebrochen, lange danach, und hatte bis dahin keinen eigenen Fehlschlag. Containerschritt amd64 5110 s von 7200 s Deckel (85 min von 120 min), Playwright 57,6 min von 90 min globalTimeout.

Die drei Ursachen der vier Fehlschläge:

1. **Renderarbeit mit Dateinamen statt Ordner** (`b379c18`): Seit Plan 03-04 nimmt `workers/render.py` den Ausgabeordner, die Testarbeit in `test_container_soffice.py` übergab weiter `page.png`. Betroffen waren `test_each_profile_does_its_work_with_connect_denied` (`result=fail:exit2`) und zwei Tests der Phase 2 (`l_02_01`-Gruppe und die Schlüsselprüfung ohne `l_02_01_group_peak_render`). Das Produkt ist richtig, die Testarbeit war veraltet.
2. **MariaDB-Bein von ci/hints.sh** (`d8f06dd`): `mariadb -N -B` druckt eine NULL-Spalte als die vier Buchstaben NULL, das SQLite-Bein leer. Die Hinweiszeile `document_properties` hat NULL in page, x0, y0, x1 und y1 (Migration Version000300), also zählte das awk-Muster sechs Wörter statt einem und meldete "a row of oc_pii_job_hints has not exactly one word beside numbers". `db_query` liefert jetzt auf beiden Beinen dasselbe leere Feld.
3. **Bombenfall `emf_odt_binary_data` endet index_failed** (Owner-Entscheid, `8ab898c`): siehe unten.

### Task 2: Messdatei und Entscheidungsvorlage

`03-MEASUREMENTS.json` trägt den Abschnitt `l_03_measure` mit `amd64`, `arm64`, `run`, `sha` und den 18 Schlüsseln `l_03_*`, unverändert aus den beiden Artefakten `sandbox-measurements-<arch>` des Laufs 49851687229. Die Vorlage für Task 3 nennt je Vorschlag Eingangswert, Faktor und Rundung.

| Schlüssel | amd64 | arm64 |
|---|---|---|
| index VmPeak (fertiger Lauf) | 535044 kB (1800107.pdf, 112 S.) | 559316 kB |
| index VmHWM | 503560 kB | 494212 kB |
| index Leiter 1,25/1,5/2 | 768/1024/1280 MiB, alle ok | gleich |
| index gedeckelt 256 MiB | Exit 2, nichts übrig | end=ok, Exit 0, Index bleibt |
| index schlimmste Dauer je Seite | 685,3 ms | 838,6 ms |
| index über dem Seitendeckel (451 S.) | timeout bei 300 s, VmPeak 816 MiB | timeout, 792 MiB |
| index_ocr VmPeak | 892192 kB | 893068 kB |
| index_ocr VmHWM | 666052 kB | 665508 kB |
| index_ocr Leiter | 1280/1536/1792 MiB, alle ok | gleich |
| index_ocr längste Seite | 21379 ms von 120 s | 21436 ms |
| OCR-Start (Median von 10) | 674 ms | 757 ms |
| OCR je Seite Median | Bild 3048 ms, Pfade 2372 ms | Bild 2916 ms, Pfade 2600 ms |
| Render alle Seiten | 126 S. in 5,8 s, VmPeak 130628 kB | 126 S. in 6,6 s, 130932 kB |
| Indexgröße je Seite | 383696 B | gleich |
| image_dropped | Bombe erkannt, 0 Fehlalarme (46 + 9) | gleich |
| Kandidatenliste (54 Dateien) | 40745 Absätze: 10127 genau einer, 3838 mehrere, 3895 keiner | gleich |

### Task 3: Owner-Entscheide, gesetzte Werte, RESIDUAL

Owner-Entscheid vom 17.12.2026 zu allen Punkten, Wortlaut: "alles wie empfohlen umsetzen und pushen". Gesetzt (`2524120`):

| Wert | vorher | jetzt | Rechenweg |
|---|---|---|---|
| RLIMIT_AS index | 2 GiB (Startwert) | 1024 MiB | 1,5 x VmPeak 559316 kB (arm64), Raster 256 MiB; Leiter 768/1024/1280 grün |
| Wanduhr index | 300 s (Startwert) | 510 s | 2 x 838,6 ms/Seite x 300 Seiten = 503,2 s, Raster 30 s |
| RLIMIT_AS index_ocr | 2 GiB (Startwert) | 1536 MiB | 1,5 x VmPeak 893068 kB (arm64), Raster 256 MiB; Leiter 1280/1536/1792 grün |
| Wanduhr index_ocr | 120 s je Seite | 120 s je Seite | längste gemessene Seite 21436 ms, 18 Prozent |
| NEED index | 768 MiB (Startwert) | 640 MiB | 1,25 x VmHWM 503560 kB (amd64), Raster 64 MiB |
| NEED index_ocr | 768 MiB (Startwert) | 832 MiB | 1,25 x VmHWM 666052 kB (amd64), Raster 64 MiB |
| MAX_INDEX_BYTES | 256 MiB (Startwert) | 256 MiB (gemessen) | 383696 B/Seite x 300 Seiten x 2 = 219,6 MiB, Raster 64 MiB |

Jeder Kommentar nennt VmPeak oder VmHWM, beide Architekturen, Lauf 49851687229 von 5879d13, Faktor, Rundung, Datum und Owner; kein "Startwert" steht mehr bei index oder index_ocr (`grep -c VmPeak` in `sandbox/profiles.py`: 5 vorher, 9 jetzt). `test_jail_profiles.py` prüft je Wert die Zahl, die Rundung (nicht mehr als eine Rasterstufe über dem Messwert) und den Kommentar; `test_memory_guard.py` hält render und soffice weiter als Gerüstwerte fest.

`03-ACCEPTED-RISKS.md` trägt AR-03-01 bis AR-03-13, je mit Befund, Messwert, Belegen, wirksamen Gegenmaßnahmen, Restwirkung, Bedingung für eine Neubewertung und dem wörtlichen Owner-Entscheid mit Datum: OCR-Zeichenboxen innerhalb eines Wortes (A4), Annahmen A1 bis A3 bis zum Leck-Zoo der Phase 4, weißer Text über die Malreihenfolge (A8), Startaufschlag und Indexladen je OCR-Kind, image_dropped nicht gebaut, der Rundweg einer XML-Spanne nur als Kandidatenliste (Erfolgskriterium 1 für DOCX und ODT, Checker W1, mit den Kandidatenzahlen), die Reichweite des Grenztors, die auf arm64 nicht beißende Gegenprobe des Indexdeckels, die drei gesetzten Grenzen und der Bombenfall, dazu die Render-Wanduhr für bildreiche Seiten. Die ROADMAP wurde nicht umformuliert (nur Haken und Zählstand).

Nicht als Restwirkung geführt, weil belegt: das Tor `l_03_ocr_bitmap` (Checker W9) ist in CI auf beiden Architekturen grün (0 Abweichungen, 26 von 26 Boxen im Bild), nachdem 03-15 die Blockschrift neu gebaut hat; lokal war es in 03-14 mit 13 Abweichungen rot.

### Task 3, zweite Runde (17.12.2026): Ursache von AR-03-08, Wandlungs-Zwischenspeicher, dritter Push

Die beiden offenen Punkte des zweiten Laufs wurden behoben, nicht angenommen. **Freigabe des Owners für `31025a4e129815520dde6f7ae18570b417486ce8`, Wortlaut: "Ja"** (17.12.2026, auf die Frage "darf 31025a4 auf phase-03 gepusht werden?"); gepusht auf den Zweig `phase-03` (`aae7e50..31025a4`). Die Freigabe gilt nur für diesen Push: kein Merge nach `main`, keine Wiederholung eines roten Auftrags.

**Zweite Freigabe desselben Tages, für die Dokumentation dieses Ergebnisses:** Der Owner hat sie als **Auswahl "Ja, pushen"** erteilt (nicht als freien Text), für `3d13f89878f9e198274067714c294868736a9079`; gepusht auf `phase-03` (`31025a4..3d13f89`). Auch sie deckt nur diesen einen Push: kein Merge nach `main`, keine Wiederholung eines roten Auftrags.

**(1) Der rote Test (AR-03-08): Ursache belegt, kein Produktbefund.** Die Gegenprobe stand auf der Kante des Bedarfs. 256 MiB sind 262144 kB; unter diesem Deckel erreichte das Index-Kind von `real/1800107.pdf` auf arm64 VmPeak 261788 kB (`03-MEASUREMENTS.json:4272`), also 356 kB darunter, und lief durch, auf amd64 259352 kB (`:87`) und brach ab. Der echte Bedarf ist auf beiden gleich (VmHWM 220052 kB, `:4271`, gegen 220344 kB, `:86`, Unterschied 0,13 Prozent), der Deckel lag also nur 19 Prozent über dem Bedarf und nicht "far under any measured peak", wie sein Kommentar behauptete. Dass RLIMIT_AS auf arm64 wirkt, ist im selben Lauf belegt: die Grenze steht im `/proc` des Kindes (`as_limit` 268435456, `:4260`) und derselbe Lauf ohne Deckel braucht dort 559316 kB (`:7021`), der Allokator hat sich unter dem Deckel um 297 MB kleiner eingerichtet. Die bequeme Deutung "arm64 ist genügsamer" trägt nicht: ohne Deckel braucht arm64 mehr als amd64 (559316 gegen 535044 kB, `:2836`). Behoben wurde deshalb das Prüfmuster: `CAPPED_RUNGS = (256, 192, 128, 96)` MiB, von oben gefahren bis eine Sprosse das Kind wirklich stoppt, die erste beißende Sprosse ist der Messwert; `capped_problems()` lässt eine Sprosse nur gelten, wenn das Kind unter seinem Deckel lief (`as_limit`) und sein VmPeak darunter blieb, und verlangt vom beißenden Lauf, dass weder Index noch `hints.json` noch eine Einheit übrig bleibt. Dieselbe Leiter läuft jetzt auch im OCR-Kind, dessen Gegenprobe mit 259972 kB (`:2910`) und 260500 kB (`:7095`) genauso dicht an der Kante stand. Sechs lokale Gegenproben lassen jede Regel einzeln feuern.

**(2) Die Zeit: dieselbe Arbeit seltener und nebenlaeufig, nichts gekürzt.** Owner-Rahmen vom 17.12.2026: "Umfang nicht kuerzen, sondern wenn Aufgaben parallel gehen, machen". Kein Test und keine Korpusdatei wurde aus dem Lauf genommen. `ci/convert_corpus.py` wandelt jetzt in einem Pool (größte Quelle zuerst, `PII_CONVERT_WORKERS`, Standard 3), schreibt den sha256 jeder Wandlung ins Manifest und kennt einen Prüfmodus `--check`; `sandbox.yml` legt den Ordner in den Runner-Zwischenspeicher unter einem Schlüssel aus Quell-sha256 **und** Wandler-Fingerabdruck (Paketliste des Testabbilds, `backend/Dockerfile`, `backend/uv.lock`, `ci/convert_corpus.py`), nimmt einen Treffer nur nach bestandenem `--check`, wandelt sonst neu, und wandelt sonntags per `schedule` sowie auf Wunsch per `fresh_convert` grundsätzlich frisch. Protokollzeilen `CORPUS-CONVERT-KEY` und `CORPUS-CONVERT-CACHE result=<hit|miss|fresh>`. `timeout-minutes` von 120 auf 150 als Netz (Entscheid des Ausführers, nimmt nichts weg). Restwirkung als **AR-03-14** aufgeschrieben, einschließlich der Abweichung, dass die Image-Id bewusst nicht im Schlüssel steht (sie entsteht bei jedem Neubau ohne Build-Cache neu und würde jeden Treffer verhindern); vom Owner angenommen.

**Ergebnis des dritten Laufs (50062550025, SHA 31025a4, 17.12.2026): alle vier Workflows grün, Sandbox auf amd64 UND arm64.** Damit ist die Wahrheit des Plans erfüllt.

| Workflow | Ergebnis |
|---|---|
| Python gates (50062549744) | success |
| Security scans (50062549750) | success |
| Deploy through HaRP (50062549847) | success |
| Sandbox and network proof (50062550025) | **success auf beiden Architekturen** |

PHP gates läuft auf diesem SHA nicht (Pfadfilter `php/**`); `git diff --stat aae7e50..31025a4 -- php/` ist leer, der grüne Beleg des ersten Laufs gilt weiter.

Containertests: amd64 **146 passed**, 3150 deselected in 4433,79 s (1:13:53); arm64 **145 passed, 1 skipped**, 3150 deselected in 5219,01 s (1:26:59). Das eine Übersprungene nennt seinen Grund: `SKIPPED [1] tests/test_container_soffice_risk.py:121: risk proof on amd64 only: job budget, quick 261129-7ze`. Dazu je Architektur Speicherflut 3 passed und Brückentest 1 passed. Auf arm64 lief diesmal auch das Jail-Modul des Angriffskorpus, das im Lauf davor ganz fehlte: `CORPUS-JAIL-SUM files=47 passed=47 refused=34 wrong=0 max_ms=666 total_s=28.9 heartbeat=ja pid1=ja zombies=0`. Die 3150 statt 3125 deselected sind die 25 neuen lokalen Tests dieser Runde.

**Gemessene Zeit, vorher und nachher (Schrittzeiten aus den Protokollen, keine Schätzung):**

| Posten | Lauf 49964376278 (vorher) | Lauf 50062550025 (jetzt) |
|---|---|---|
| Wandlung amd64 | 21,0 min | **7,75 min** (`CORPUS-CONVERT-TOTAL ms=464684`) |
| Wandlung arm64 | 38,9 min | **17,1 min** (`CORPUS-CONVERT-TOTAL ms=1025269`) |
| Testschritt amd64 | 89,6 min (fertig) | 73,9 min (fertig) |
| Testschritt arm64 | 77,5 min (abgebrochen) | **87,0 min (fertig)** |
| Auftrag amd64 | 117,2 min | **85,7 min** |
| Auftrag arm64 | 120,8 min (Zeitgrenze) | **110,1 min** |

Meine Erwartung vor dem Lauf war 13 bis 16 min für die arm64-Wandlung: **sie hat nicht ganz getragen**, gemessen sind 17,1 min, 1,1 min über der oberen Schranke. Der Grund steht in den Zahlen: die Summe der sechs Einzeldauern ist auf arm64 auf 45,3 min gestiegen (seriell 38,9 min), das Gedränge kostet dort 16 Prozent mehr Arbeit; auf amd64 fast nichts (21,9 gegen 21,0 min). Nebenläufigkeit ist damit belegt und nicht behauptet: 45,3 min Arbeit in 17,1 min Wanduhr. Beide Beine meldeten `result=miss save=true`, dieser Lauf hat den Speicher also erst gefüllt; die Wirkung des Speichers selbst ist noch nicht belegt und braucht einen zweiten Lauf auf demselben Fingerabdruck.

**Nicht erklärt, nur festgehalten:** der amd64-Testschritt war 15,7 min schneller als im Lauf davor (73,9 gegen 89,6 min), obwohl dieselben 146 Tests liefen und die neue Gegenprobe-Sprosse dort 65 s kostet. Das schreibe ich **nicht** dem Umbau zu; es sieht nach Schwankung der Runner aus. Belegt ist nur, dass dieselbe Auswahl lief (146 passed, 3150 deselected).

**Die Gegenprobe des Indexdeckels, und was der Lauf nebenbei bewiesen hat:** die Leiter beißt auf beiden Architekturen, und die beiden haben die Rollen getauscht. Auf amd64 lief die Sprosse 256 MiB diesmal **durch** (`"vmpeak_kb": 261112,` `03-MEASUREMENTS.json:8407`, `"word": "ok"` `:8408`) und erst 192 MiB brach ab (`:8423`, `:8424`, nichts liegen geblieben); auf arm64 brach schon 256 MiB ab (`"vmpeak_kb": 261212,` `:8499`, `"word": "exit:2"` `:8500`). Im Lauf davor war es umgekehrt. Zwei VmPeak-Werte, die 100 kB auseinanderliegen, mit entgegengesetztem Ausgang: der alte Ausgang war ein Münzwurf an der Kante und keine Eigenschaft der Architektur. **Mit der alten Fassung wäre dieser Lauf auf amd64 rot gewesen.** `capped_problems` ist auf beiden leer, die Gegenprobe des OCR-Kindes beißt auf beiden bei 256 MiB. Die Messwerte stehen unverändert aus den Artefakten in `03-MEASUREMENTS.json`, Abschnitt `l_03_capped_recheck` (ans Ende gehängt, damit die in AR-03-08 zitierten Zeilennummern des Abschnitts `l_03_measure` gültig bleiben).

## Gegenprobe zur Bombe (ohne Container, lokal)

Vor dem Entscheid (f) wurde die Ursache belegt statt vermutet, weil `workers/index.py` jede Ausnahme schluckt (fail closed, Exit 2) und das CI-Protokoll nur `index_failed` zeigt. Der echte Indexweg lief lokal im venv auf derselben Fixture: base64-Nutzlast 8289672 Zeichen in einem Textknoten von `content.xml` (EMF 5,9 MB), `office_units` macht daraus **eine** XML-Einheit mit 8289680 Zeichen (15,9 s), `resolve_visibility` 36,3 s, dann `ValueError: index size over the cap` im Indexschreiber; Spitze 1454 MB nach 71,7 s. CI: 74,0 s und VmPeak 1417080 kB (amd64), 84,7 s und 1422016 kB (arm64). Der Zwilling mit kleinem EMF endet in 3,3 s als review. Damit steht fest: der Größendeckel greift, nichts bleibt liegen, und der Produktfix (Text von Binärträgern nicht indexieren) ist ein eigener Plan, kein Teil dieses.

## Verifikation

- Lokal (Windows, nach allen Änderungen): `uv run pytest -q` in Datei, 3192 passed, 217 skipped, Exit-Code 0 (168,5 s). `ruff check --no-cache .` grün, `ruff format --check` 199 Dateien unverändert, `vulture` grün, `ruff check ../scripts ../ci` grün, `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` 0 Fehler. shellcheck ist lokal nicht installiert, die Änderung an `ci/lib.sh` deckt der CI-Lauf.
- Plan-Greps: `grep -c "VmPeak" backend/src/pii_redaction_backend/sandbox/profiles.py` 9 (vorher 5), kein "Startwert" bei index oder index_ocr, `grep -c "SC1 DOCX/ODT bis Phase 7" 03-ACCEPTED-RISKS.md` ergibt 1, 13 Abschnitte AR-03-NN, alle Threat-IDs T-03-*.
- Messdatei: der Pruefbefehl des Plans (`l_03_measure` mit amd64, arm64, run, sha) ergibt `ok`, beide Architekturen tragen dieselben 18 Schlüssel.
- Playwright-Artefakt des ersten Laufs: 96 neue Bilder nachgezählt, acht Zustände der Phase 3 je genau 12 Projekte (943 Bilder, 158 Zustände gesamt).
- **Zweiter Lauf (aae7e50, 17.12.2026, Lauf 49964376278):** Python gates, Security scans und Deploy through HaRP **grün**, auch das Bein stable35 mariadb (der db_query-Fix trägt). PHP gates läuft auf diesem SHA nicht, weil der Pfadfilter `php/**` nicht greift; `git diff --stat 5879d13..aae7e50 -- php/` ist leer, der grüne Beleg des ersten Laufs gilt also weiter. Sandbox and network proof: **amd64 grün** (Containerschritt 146 passed, 3125 deselected in 5374,8 s = 1:29:34; dazu Speicherflut 3 passed und Brücke 1 passed), **arm64 abgebrochen an der Zeitgrenze** `timeout-minutes: 120` nach 2:00:48.
- **arm64 offen (zwei Befunde, Entscheidungsvorlage an den Owner):** (1) Zeitgrenze: der arm64-Auftrag verbringt 38,9 min allein mit dem Wandeln des echten Korpus vor den Tests (amd64 21,0 min), danach bleiben 77,5 min für einen Testschritt, der auf amd64 89,6 min braucht. (2) Ein roter Test: die Gegenprobe des Indexdeckels beißt auf arm64 nicht (AR-03-08), `test_l_03_index_profile_ladder_and_size` schlägt dort fehl. Damit war die Wahrheit "sandbox.yml grün auf amd64 **und** arm64" nach dem zweiten Lauf noch nicht erfüllt; beide Punkte sind in der dritten Runde behoben, siehe unten.
- **Lokal vor dem dritten Push (Windows, nach dem Gegenprobe-Fix und dem Zwischenspeicher):** `uv run pytest -q` in Datei (`backend/tests/out/pytest-03-17-task3.log`), **3217 passed, 217 skipped, Exit-Code 0** (262,6 s), 25 Tests mehr als vorher. `ruff check` über `backend`, `ci` und `scripts` grün, `ruff format --check` 211 Dateien unverändert, `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright` 0 Fehler, `vulture` Exit 0. Workflow-YAML geparst: gültig, ein Auftrag, `timeout-minutes: 150`, 31 Schritte. shellcheck läuft in CI nur über `ci/*.sh` und `docker/*.sh`, nicht über `run:`-Blöcke; die neuen Blöcke tragen `set -euo pipefail`.
- **Dritter Lauf (31025a4, 17.12.2026, Lauf 50062550025): alle vier Workflows success, Sandbox auf amd64 (146 passed) und arm64 (145 passed, 1 übersprungen mit Grund) grün.** Schrittzeiten, Wandlungszeiten und die Sprossen der Gegenprobe stehen oben in "Task 3, zweite Runde"; die Messwerte der Gegenprobe unverändert aus den Artefakten in `03-MEASUREMENTS.json`, Abschnitt `l_03_capped_recheck`.

## Behobener Punkt: arm64 an der Zeitgrenze (Lauf 49964376278, behoben im Lauf 50062550025)

Der arm64-Auftrag wurde nach 2:00:48 an `timeout-minutes: 120` in `.github/workflows/sandbox.yml` abgebrochen, amd64 war im selben Lauf grün (1:57:10 Auftrag, davon 1:29:34 Testschritt). Schrittzeiten aus dem vorhandenen Protokoll, ohne neue Messung:

| Schritt | amd64 | arm64 |
|---|---|---|
| Testabbild bauen | 3,6 min | 2,6 min |
| Modelle und Korpus holen | 0,6 min | 0,9 min |
| PDFs des echten Korpus wandeln (vor den Tests) | **21,0 min** | **38,9 min** |
| Containertests | 89,6 min (fertig) | 77,5 min (abgebrochen) |
| Auftrag gesamt | 117,2 min | 120,8 min (Grenze) |

Zum Vergleich der Testschritt im Lauf 49851687229: amd64 85,2 min, arm64 81,5 min (dort vom fail-fast der Matrix beendet, nicht von der Zeitgrenze); das Wandeln brauchte dort 27,0 min (amd64) und 35,2 min (arm64). Zwei Beiträge sind gemessen: die neue Wanduhr des Index-Kinds kostet im Messtest +205 s auf arm64 und +247 s auf amd64, weil die 451-seitige BuFI-ODT jetzt bei 510 s statt bei 300 s in den Timeout läuft (`l_03_index_profile.files`); der Korpus selbst ist unverändert (`git diff --stat 5879d13..aae7e50 -- .github/ ci/` nennt nur `ci/lib.sh`, das im Sandbox-Lauf nicht benutzt wird). Der große Posten bleibt das Wandeln des Korpus, auf arm64 allein 38,9 min, davon 21,7 min für das BuFI-Paar (docx 582,5 s, odt 718,7 s). Entscheid über Zeitgrenze anheben oder Suite zuschneiden steht beim Owner; in diesem Plan wurde nichts umgebaut.

**Was auf arm64 in diesem Lauf nachweislich durchlief** (Markerzeilen im Protokoll): Reichweitentests je Profil (AR-02-03, 03:46:16), Bombenmodul inklusive der vier `_256`-Fälle (bis 03:48:56), soffice-Deckelprobe (04:17:29), Korpus-Produktweg über alle echten und abgeleiteten Dateien (ab 04:17:20), die OCR-Belege der Phase 3 (04:21:27, darunter `l_03_ocr_bitmap` mit 0 Abweichungen), Indexprofil, Leiter, Gegenprobe und Größenvorschlag (04:49:33), OCR-Start, OCR-Profil, OCR-Leiter und Hochrechnung (04:53:24), `l_03_render_all` (04:53:30), `l_03_image_dropped`, die OOM-Ecken (04:54:06 bis 04:54:40), die detect-Varianten (04:57:29) und torchbench (04:57:34, letzte Inhaltszeile). Alle 18 Schlüssel `l_03_*` stehen im Artefakt `sandbox-measurements-arm64`.

**Im dritten Lauf (50062550025) ist dieser Punkt zu:** der arm64-Auftrag braucht 110,1 min statt 120,8 min und wird fertig, der Wandlungsschritt 17,1 min statt 38,9 min, der Testschritt läuft zum ersten Mal auf arm64 durch (87,0 min, 145 passed, 1 übersprungen). Was hier als Grund genannt war, ist gemessen behoben, ohne dass etwas aus dem Lauf genommen wurde.

**Was auf arm64 im zweiten Lauf nicht erreicht wurde** (im dritten dann alles, siehe oben): das Jail-Modul des Angriffskorpus (`CORPUS-JAIL-SUM`, 47 Dateien) fehlte ganz; alles, was auf amd64 nach torchbench noch lief (dort 04:41:30 bis 04:58:28, rund 17 min Testzeit); die beiden Folgeschritte "Speicherflut im detect-Jail" und "Brückentest unter Host-Mitschnitt" (auf arm64 übersprungen, weil der Testschritt abgebrochen wurde); und eine Ergebniszeile des Moduls (keine `passed`-Zeile, gezählt 112 Fortschrittszeichen gegen 146 Tests auf amd64). Ein einziger Fehlschlag ist im Fortschritt sichtbar (ein `F` um 04:53:24, an der Stelle, an der amd64 einen Punkt setzt): `test_l_03_index_profile_ladder_and_size`, Ursache ist die Gegenprobe des Indexdeckels aus AR-03-08; der Fehlertext selbst fehlt, weil die Zusammenfassung vor dem Abbruch nicht mehr gedruckt wurde.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Renderarbeit der Containertests übergab einen Dateinamen**
- **Found during:** Task 1, Auswertung des ersten Laufs
- **Issue:** `workers/render.py` nimmt seit 03-04 den Ausgabeordner; die Testarbeit übergab `page.png`, jede Seitenspeicherung scheiterte (Exit 2), drei Tests fielen damit.
- **Fix:** Die Arbeit übergibt `OUT`, der Kommentar nennt Plan und Lauf.
- **Files modified:** backend/tests/test_container_soffice.py
- **Commit:** b379c18

**2. [Rule 1 - Bug] db_query unterschied sich zwischen den DB-Beinen**
- **Found during:** Task 1, rotes Bein stable35 mariadb
- **Issue:** NULL erscheint auf dem MariaDB-Bein als Text "NULL", auf dem SQLite-Bein leer; `ci/hints.sh` zählt Spalten, die keine Zahl sind, und meldete deshalb nur dort einen Fehler.
- **Fix:** `db_query` wandelt NULL-Felder auf dem MariaDB-Bein in leere Felder, mit Begründung im Kommentar.
- **Files modified:** ci/lib.sh
- **Commit:** d8f06dd

**3. [Rule 1 - Bug] Die Gegenprobe des Indexdeckels stand auf der Kante des Bedarfs**
- **Found during:** Task 3, zweite Runde (roter Test des Laufs 49964376278 auf arm64, AR-03-08)
- **Issue:** `CAPPED_MIB = 256` war als "far under any measured peak" kommentiert, lag aber nur 19 Prozent über dem gemessenen Bedarf (VmHWM 220052 bzw. 220344 kB). Der Ausgang war deshalb ein Münzwurf: im Lauf 49964376278 lief arm64 durch und amd64 brach ab, im Lauf 50062550025 genau umgekehrt. Der Deckel selbst wirkt auf beiden Architekturen (belegt über `as_limit` im `/proc` des Kindes und über den freien Lauf mit 559316 kB), es war also ein Fehler des Prüfmusters und kein Produktbefund.
- **Fix:** Absteigende Gegenprobe `CAPPED_RUNGS` (256, 192, 128, 96) MiB mit Abbruch beim ersten Treffer, die erste beißende Sprosse ist der Messwert; `capped_problems()` verlangt zusätzlich, dass jede Sprosse wirklich unter ihrem Deckel lief und dass der beißende Lauf nichts hinterlässt. Dieselbe Leiter auch im OCR-Kind.
- **Files modified:** backend/tests/test_container_index.py, backend/tests/test_container_index_helpers.py
- **Commit:** 025ed73

**4. [Rule 3 - Blocker] Der arm64-Auftrag lief in die Zeitgrenze, bevor seine Tests fertig waren**
- **Found during:** Task 3, zweite Runde (Lauf 49964376278, Abbruch nach 2:00:48)
- **Issue:** 38,9 min des Auftrags gingen für das Wandeln des echten Korpus drauf, das in jedem Lauf dieselbe Arbeit noch einmal machte; danach blieb zu wenig Zeit für den Testschritt.
- **Fix:** Wandlung in den Runner-Zwischenspeicher (Schlüssel aus Quell-sha256 und Wandler-Fingerabdruck, Treffer nur nach `--check`, Volllauf ohne Speicher sonntags und per `fresh_convert`, eine Protokollzeile je Lauf) und drei Wandlungen gleichzeitig; `timeout-minutes` 120 auf 150 als Netz. Kein Test und keine Korpusdatei wurde entfernt.
- **Files modified:** ci/convert_corpus.py, .github/workflows/sandbox.yml, backend/tests/test_ci_convert_corpus.py, backend/tests/test_workflows.py
- **Commit:** 11fc005

### Bewusste Auslegungen

- Der dritte Fehlschlag (Bombe endet `index_failed`) wurde **nicht** selbst entschieden: er betrifft das Produktverhalten und ging als Punkt (f) an den Owner; umgesetzt ist dessen Variante C (geschlossene Liste jetzt, Produktfix als Folgeplan).
- Der lokale Vorschlag aus 03-14 (index 768 MiB) wurde durch die CI-Zahlen überholt, weil `1800107.pdf` seit dem xref-Fix indexierbar ist und zum neuen Höchstwert wurde; vorgelegt und gesetzt wurden 1024 MiB.
- `php.yml` läuft nur bei Änderungen unter `php/`; die neuen Commits fassen keine PHP-Datei an (`git diff --stat 5879d13..HEAD -- php/` und `git diff --stat aae7e50..31025a4 -- php/` sind leer), der grüne Beleg des ersten Laufs gilt also weiter.
- Der Schlüssel des Wandlungs-Zwischenspeichers trägt die **Paketliste** des Testabbilds statt seiner Image-Id. Begründung: die Id entsteht bei jedem Neubau ohne Build-Cache neu und würde jeden Treffer verhindern, die Paketliste trägt genau die LibreOffice-Version, die das Ergebnis entscheidet. Die Abweichung von der Owner-Formulierung "Digest des Testabbilds" wurde vorgelegt und angenommen; die Image-Id steht zum Vergleich in der Zeile `CORPUS-CONVERT-KEY`. Als Restwirkung steht sie in AR-03-14.
- Die 15,7 min, um die der amd64-Testschritt schneller war als im Lauf davor, werden **nicht** dem Umbau zugeschrieben: am Testschritt ändert der Umbau nur die eine zusätzliche Gegenprobe-Sprosse (+65 s). Es ist als unerklärte Schwankung festgehalten, mit dem Beleg, dass dieselbe Auswahl lief.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche. T-03-44 (Werte aus der Messdatei mit Kommentar und Test, zweiter und dritter Lauf belegen die Arbeit unter dem Deckel; der Zwischenspeicher der Wandlung bekommt seine eigene Zeile AR-03-14, weil er die Grundlage einer Messung betrifft), T-03-45 (AR-03-01 bis AR-03-14 mit Messwert und wörtlichem Entscheid), T-03-46 (Prüfausgaben und Freigabe je SHA, Autor street1983nk, drei Freigaben: 5879d13, aae7e50, 31025a4) umgesetzt.

## Übergaben

- **03-18:** Abnahme auf den Bildern des zweiten Laufs (die Prüfseite ist erstmals vollständig im Bild); die vier Folgepläne aus `deferred-items.md` (OCR-Kosten je Kind, image_dropped, Binärträger im Index, Nachmessung der Render-Wanduhr) gehören in die Phasenplanung danach.
- **Wirkung des Zwischenspeichers, belegt im Lauf 50089651614 (SHA 3d13f89, 17.12.2026):** Der Push der Dokumentation fasste nur `.planning/` an, also keine Datei des Fingerabdrucks, und der ausgelöste Lauf fiel wie erwartet auf denselben Schlüssel: `CORPUS-CONVERT-CACHE arch=amd64 result=hit save=false key=a70068552645...` und `arch=arm64 result=hit save=false key=f0a121696a57...`, beide nach `CORPUS-CONVERT-CHECK result=ok files=6`, "Save the converted corpus" auf beiden Beinen `skipped`. Wandlungsschritt **1 s (amd64)** und **unter 1 s (arm64)** statt 7,75 bzw. 17,1 min; arm64-Auftrag 91,1 min. Alle vier Workflows auf 3d13f89 success, Containertests amd64 146 passed, arm64 145 passed und 1 begründet übersprungen. Meine Erwartung davor (Wandlung unter 1 min je Bein, arm64-Auftrag um 93 min) hat getragen. Damit ist AR-03-14 ohne offenen Messwert.
- **Phase 4:** Der Leck-Zoo prüft die Annahmen A1 bis A3 (AR-03-02) und soll die Fehlalarmquote von `image_dropped` (AR-03-05) und den weißen Text (AR-03-03) gegen echte Dateien halten.
- **Phase 7:** Erfolgskriterium 1 für DOCX und ODT (AR-03-06) und die Genauigkeit der OCR-Zeichenboxen (AR-03-01).

## Self-Check: PASSED

- Dateien vorhanden: 03-MEASUREMENTS.json (jetzt mit `l_03_measure` und `l_03_capped_recheck`), 03-ACCEPTED-RISKS.md (AR-03-01 bis AR-03-14), 03-17-SUMMARY.md
- Commits vorhanden und gepusht: b379c18, d8f06dd, 96946e2, 2524120, 8ab898c, aae7e50, 8259bcf, af56a3c, 025ed73, 11fc005, b84b626, 82ce7f5, 31025a4
- Alle Wahrheiten erfüllt: `sandbox.yml` auf dem freigegebenen SHA 31025a4 auf **amd64 und arm64 grün** (Lauf 50062550025), `deploy-harp.yml` grün, `php.yml` unberührt mit gültigem Beleg des ersten Laufs; die Grenzen tragen gemessene Werte mit Begründung und Test; die Render-Wanduhr ist gemessen und entschieden (AR-03-13); OCR-Schnitt und `image_dropped` sind entschieden (AR-03-04, AR-03-05); jede Restwirkung steht als AR-03-NN mit Messwert und wörtlichem Entscheid.
- Nichts mehr offen aus diesem Plan: die Wirkung des Wandlungs-Zwischenspeichers ist im Lauf 50089651614 mit `result=hit` auf beiden Beinen gemessen (AR-03-14, ohne offenen Messwert); die noch offenen Messwerte in AR-03-01 bis AR-03-03 gehören zu den Phasen 4 und 7 und sind dort als Bedingung genannt.
- Gepusht nach zwei Owner-Freigaben: `31025a4` (Wortlaut "Ja") und `3d13f89` (Auswahl "Ja, pushen"). Noch nicht gepusht: nur dieser Nachtrag des Treffer-Belegs; er wartet auf eine eigene Freigabe und kann beim nächsten Push mitfahren.
