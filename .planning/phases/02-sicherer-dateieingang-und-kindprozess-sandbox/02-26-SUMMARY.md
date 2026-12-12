---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 26
subsystem: sandbox
tags: [safe-01, l-02-01, ar-02-01, t-02-05, t-02-54, t-02-55, t-02-56, t-02-61, t-02-62, groupwatch, killpg, fork-flood]
requires:
  - phase: 02-24
    provides: "02-MEASUREMENTS.json mit ar_measure_794f015 (Gabelflut 1001 Prozesse, 20149 ms) und das Push- und Auswertungsmuster je SHA"
  - phase: 02-08
    provides: "workers/child.py mit eigener Prozessgruppe, Zeitdeckel und ChildFailed/ChildTimeout"
  - phase: 02-14
    provides: "Logzeilen-Allowlist ALLOWED_EXTRA und die beiden Gleichheits-Gates dazu"
provides:
  - "sandbox/groupwatch.py: group_size() zaehlt die Prozessgruppe mit frueher Abbruchgrenze und unterscheidet Sichtverlust (None) von der echten Null"
  - "sandbox/groupwatch.py: watch() loest den Gruppen-Kill genau einmal aus, bei Ueberschreitung, bei Sichtverlust und bei einer Ausnahme der Zaehlung"
  - "workers/child.py: Waechteraufgabe neben der Wanduhr, Ergebnis im finally abgeholt, Eingriff endet nie als Erfolg (ChildFailed -9)"
  - "logs.py: group_size und group_limit als erlaubte Extras, in allen drei Listen gleich"
  - "tests/test_groupwatch.py: 19 lokale Belege mit Positivkontrolle je Befund"
  - "tests/test_container_groupwatch.py: 14 Containermessungen (Normalbedarf je Profil, Flut mit Waechter, Produktweg, Empfindlichkeitskontrolle, Gabel-und-Ende-Kette, Kreuzprobe, Zaehlkosten)"
  - "tests/probes/fork_flood.py: Betriebsart churn (Gabel-und-Ende-Kette) neben setsid"
  - "02-26-APPAPI-REQUEST.md: Entwurf der Anfrage an AppAPI/HaRP, nur der Owner verschickt sie"
affects: [02-25, phasenabschluss-02]
tech-stack:
  added: []
  patterns:
    - "Fail closed beim Beobachten: unlesbar ist nicht null, ein Waechter ohne Sicht beendet die Gruppe (Linie von resources/memory_guard.py)"
    - "Zaehlung mit frueher Abbruchgrenze: eine Flut von 1000 Prozessen kostet so viel wie eine Gruppe von 65"
    - "Beobachtungsnaht statt Produktschalter: WatchLog legt sich um den echten watch(), Messung ohne geaenderten Produktpfad"
    - "Gegenprobe mit fremdem Muster: gezaehlt wird im Test mit der vollen /proc-Aufzaehlung, nicht mit group_size"
    - "Empfindlichkeitskontrolle in derselben Messung: ein stiller Lauf zaehlt erst, wenn die gesenkte Schwelle im zweiten Lauf feuert"
    - "Jede Grenze im Docstring als Grenze markiert (LIMIT: Grenze 1 bis 3), damit sie zaehlbar und auffindbar bleibt"
key-files:
  created:
    - backend/src/pii_redaction_backend/sandbox/groupwatch.py
    - backend/tests/test_groupwatch.py
    - backend/tests/test_container_groupwatch.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-26-APPAPI-REQUEST.md
  modified:
    - backend/src/pii_redaction_backend/workers/child.py
    - backend/src/pii_redaction_backend/logs.py
    - backend/tests/test_child.py
    - backend/tests/test_logs.py
    - backend/tests/test_log_calls.py
    - backend/tests/probes/fork_flood.py
    - backend/tests/test_container_ar_risks.py
    - backend/tests/test_container_ar_risks_helpers.py
key-decisions:
  - "GROUP_LIMIT bleibt vorlaeufig 64 mit Begruendungskommentar; der gemessene Normalbedarf und die Lauf-URL werden in Task 3 nachgetragen, die Pruefung dazu steckt als Zusicherung peak * 8 <= GROUP_LIMIT im Containertest"
  - "Sichtverlust (None), Ueberschreitung und Ausnahme der Waechteraufgabe fuehren alle drei zum Gruppen-Kill und damit zu render_failed; eine stumm verschluckte Ausnahme kann es nicht geben"
  - "Ein Kind, das das Rennen gegen den Kill gewinnt und mit 0 endet, wird trotzdem als ChildFailed(-9) gemeldet: ein Eingriff darf nie als Erfolg durchgehen"
  - "Die alte Zahl 20149 ms bleibt als Vergleichswert gueltig, entsteht aber ab jetzt unter einer bewusst gelockerten Schwelle im alten Test (FLOOD_LIMIT + 2), sonst vergleicht spaeter jemand zwei verschiedene Aufbauten"
  - "RLIMIT_NPROC bleibt in keinem Profil gesetzt; die Wurzel loest nur AppAPI/HaRP (eigene uid je App oder pids.max der cgroup), dafuer liegt der Entwurf bereit"
patterns-established:
  - "WatchLog: Beobachtungsnaht um eine Produktaufgabe, die Antwort und die pgid je Kind mitschreibt"
  - "GroupPeak: Abtaster mit zwei Uhren (monotonic und Wanduhr), damit eine Logzeile und ein Abtastwert vergleichbar werden"
requirements-completed: []
duration: 35min
completed: 2026-12-12
---

# Phase 2 Plan 26: Waechter gegen Gabelflut im Elternprozess Summary

**Der Wächter der Prozessgruppe steht, ist fail closed und lokal mit 19 Tests samt Positivkontrollen belegt; die fünf Containermessungen sind geschrieben, aber noch nicht gemessen: Task 3 ist der Push-Checkpoint und wartet auf die Freigabe des Owners.**

## Performance

- **Duration:** 35 min (ohne CI-Lauf, der aussteht)
- **Started:** 2026-12-12T08:49:00Z
- **Completed:** 2026-12-12T09:28:00Z
- **Tasks:** 2 von 3 (Task 3 ist ein Checkpoint, siehe unten)
- **Files modified:** 12 (4 neu, 8 geändert)

## Was gebaut wurde

### Task 1: Wächter, Verdrahtung, Protokollschlüssel (Commits e557eff, e2c6aa4)

TDD-Reihenfolge eingehalten: erst der rote Lauf, dann der grüne.

- RED: `tests/test_groupwatch.py` neu (Import schlug fehl, Sammelfehler) und die beiden
  Allowlist-Gleichheits-Tests rot (`group_size`, `group_limit` fehlten in `logs.py`).
  Belegt im Lauf vor dem Commit: `2 failed, 20 passed` für test_logs und test_log_calls,
  `2 errors during collection` für test_groupwatch und test_child.
- GREEN: `sandbox/groupwatch.py` mit `group_size()` (frühe Abbruchgrenze, Sichtverlust als
  eigener Fall), `watch()` (Gruppen-Kill genau einmal, drei Grundwörter), Verdrahtung in
  `workers/child.py` und die zwei Protokollschlüssel in allen drei Listen.

Verhalten, das jetzt festgeschrieben ist:

| Lage | Antwort von group_size | Was watch tut | Ende des Auftrags |
|---|---|---|---|
| Gruppe über der Schwelle | limit + 1 | killpg, Warnzeile | render_failed |
| /proc oder Eintrag des Gruppenführers nicht lesbar | None | killpg, Fehlerzeile | render_failed |
| Ausnahme in der Zählung | (Ausnahme) | killpg, Fehlerzeile | render_failed |
| Gruppenführer ist weg (FileNotFoundError) | 0 | nichts | unverändert |
| Normalbetrieb | echte Zahl | nichts | unverändert |
| win32 | 0, nichts gelesen | nichts | unverändert |

### Task 2: Containermessungen, churn-Betriebsart, Anfrage-Entwurf (Commit ac14b87)

- `tests/test_container_groupwatch.py`: 14 Tests, alle nur mit Marker `container` (lokal
  gesammelt: 14, lokal ohne Marker: 14 skipped). Fünf Messungen plus Kreuzprobe und Zählkosten,
  jede mit greppbarer Zeile `AR-MEASURE ar=L-02-01 key=...` und eigenem Schlüssel in
  `tests/out/measurements.json`.
- `tests/probes/fork_flood.py`: Betriebsart `churn`. Jedes gegabelte Kind endet sofort und wird
  vom Elternteil eingesammelt, die Gruppe bleibt klein, der Zähler wird nach jeder Runde
  geschrieben (sonst wären die Zahlen beim Kill an der Wanduhr verloren). Die Betriebsart
  `setsid` ist unverändert (`grep -c setsid` 18 vorher und nachher).
- `02-26-APPAPI-REQUEST.md`: Entwurf, deutsch zuerst, danach englisch. Erster Absatz nennt
  ausdrücklich, dass nur der Owner ihn verschickt oder eröffnet.

## Belege, die wirklich gelaufen sind

Alle Angaben aus Läufen in diesem Worktree, mit dem Interpreter des Haupt-Checkouts
(`backend/.venv/Scripts/python.exe`) und `PYTHONPATH` auf `backend/src` dieses Worktrees. Dass
dabei der Code dieses Worktrees importiert wird und nicht der des Haupt-Checkouts, wurde vorher
mit einem Wegwerfskript geprüft (Ausgabe: beide Pfade zeigen in den Worktree).

| Gate | Befehl | Ergebnis |
|---|---|---|
| Testauswahl Task 1 | pytest test_groupwatch, test_child, test_logs, test_log_calls, test_jail, test_jail_profiles | 199 passed, 8 skipped |
| Gesamtlauf nach Task 1 | pytest -q (in Datei, echter Exit-Code) | 2090 passed, 99 skipped, EXIT=0 |
| Gesamtlauf nach Task 2 | pytest -q (in Datei, echter Exit-Code) | 2090 passed, 114 skipped, EXIT=0 |
| ruff check | ruff check --no-cache . | All checks passed |
| ruff format | ruff format --check --no-cache . | 149 files already formatted |
| pyright | PYRIGHT_PYTHON_FORCE_VERSION=latest pyright (sandbox, workers, die vier Testdateien) | 0 errors, 0 warnings |
| vulture | vulture | keine Ausgabe, Exit 0 |
| Sammellauf Container | pytest --collect-only -m container tests/test_container_groupwatch.py | 14 tests collected |
| Marker-Gate | pytest tests/test_collection_markers.py | 17 passed |

### Gegenprobe: taugen die neuen Tests überhaupt?

Zwei Mutationen in die Umsetzung gesetzt, Tests laufen lassen, Mutation zurückgenommen:

1. `group_size`: Sichtverlust (`except OSError: return None`) zu `return 0` geändert.
   Ergebnis: `1 failed` (`test_an_unreadable_group_leader_is_a_loss_of_sight`), 18 passed.
2. `child.py`: die Rennen-Prüfung (`if watched is not None: raise ChildFailed(KILLED_CODE)`)
   gelöscht. Ergebnis: `1 failed`
   (`test_a_child_that_won_the_race_against_the_kill_is_still_a_failure`), 65 passed.

Beide Mutationen wurden gefunden, beide Dateien stehen wieder im Ausgangszustand (geprüft mit
grep nach dem Zurückschreiben).

### Acceptance-Greps von Task 1 und Task 2

| Kriterium | Soll | Ist |
|---|---|---|
| `grep -c GROUP_LIMIT groupwatch.py` | >= 2 | 3 |
| `grep -c "not_observable\|watch_failed\|over_limit" groupwatch.py` | >= 6 | 7 |
| `grep -c "LIMIT: Grenze" groupwatch.py` | 3 | 3 |
| `grep -n groupwatch child.py` | Import, Start, Abfrage | Zeilen 22, 45, 276, 308 |
| `grep -v '^#' logs.py \| grep -c group_size` | 1 | 1 (ebenso in beiden Testlisten) |
| `grep -c RLIMIT_NPROC profiles.py` | 0 | 0, Test `test_no_profile_ever_sets_the_process_count` grün |
| `grep -c record_measurement test_container_groupwatch.py` | >= 8 | 9 |
| `grep -c "l_02_01_sensitivity\|l_02_01_product_watch\|l_02_01_count_cross\|l_02_01_churn"` | >= 4 | 21 |
| `grep -c "kill_ms_sampler\|kill_ms_log"` | >= 4 | 6 |
| `grep -c groupwatch.group_size` | genau 2 | 2 |
| `grep -c churn fork_flood.py` | >= 4 | 11 |
| `grep -c setsid fork_flood.py` | nicht kleiner | 18 vorher, 18 nachher |
| `grep -c pids 02-26-APPAPI-REQUEST.md` | >= 1 | 4 |
| Gedankenstriche im Entwurf | keine | grep findet keine (Exit 1) |

## Must-have-Wahrheiten: Stand

| Wahrheit | Stand |
|---|---|
| Flut endet am Wächter in unter 2 s, im Container für detect und soffice gemessen | **belegt**: Lauf 48994039492 (cfd34d90), `l_02_01_flood_watch_*`: Kill 133 bis 317 ms nach Überschreiten der Schwelle (statt 20149 ms), beide Architekturen, reason=over_limit |
| Sichtverlust beendet die Gruppe, Auftrag endet als render_failed, Zeile ohne Inhalt | belegt lokal: `test_a_count_that_cannot_be_read_ends_the_group_as_well`, `test_the_watcher_ends_a_child_and_its_group[_not_observable-not_observable]`, Logzeilen-Gate über `logs.ALLOWED_EXTRA` (`test_the_log_lines_of_the_watch_carry_nothing_but_the_three_allowed_keys`) |
| Ausnahme der Wächteraufgabe beendet die Gruppe, nie stumm verschluckt | belegt lokal: `test_an_exception_of_the_count_never_leaves_the_watch`, plus Mutationsprobe 2 |
| Wächter löst im Normalbetrieb nie aus (echte Korpusdatei, voller Produktweg) | **belegt**: Lauf 48994039492 (cfd34d90), `l_02_01_product_watch`: watch=-, result=review, Spitze 5, at_peak 4, sh-1.docx über den vollen Produktweg |
| Empfindlichkeitskontrolle feuert in derselben Messung | **belegt**: Lauf 48994039492 (cfd34d90), `l_02_01_sensitivity` mit Schwelle 0 nur für soffice: watch=over_limit, result=failed, reason=render_failed, beide Architekturen (Weg dorthin: drei Befunde in den Läufen 48959082601, 48971066288, 48983485693, Fixes 813d177, 888bfe4, cfd34d9) |
| Grenze gemessen: Gabel-und-Ende-Kette hält die Gruppe klein und endet an RLIMIT_CPU oder Wanduhr | **belegt**: Lauf 48994039492 (cfd34d90), `l_02_01_churn_*`: 68000 bis 100000 Gabeln in 60 s bei Gruppenspitze 2, end=timeout, 0 Reste, 0 Zombies, beide Architekturen |
| Herzschlag antwortet während der Flut, Tor 50 ms | **belegt**: Lauf 48994039492 (cfd34d90), 7 bis 11 ms in `l_02_01_flood_watch_*` und 7 bis 9 ms in `l_02_01_churn_*` |
| 0 Reste und 0 Zombies nach dem Gruppen-Kill, amd64 und arm64 | **belegt**: Lauf 48994039492 (cfd34d90), left=0 und zombies=0 in allen fünfzehn `l_02_01_*`-Zeilen beider Architekturen |
| RLIMIT_NPROC in keinem Profil, bestehender Test bleibt grün | belegt: grep 0, `test_no_profile_ever_sets_the_process_count` grün |
| Anfrage an AppAPI/HaRP liegt als Entwurf im Repo, nicht versendet | belegt: `02-26-APPAPI-REQUEST.md`, nichts verschickt, kein Issue eröffnet |

Nichts davon ist als gemessen behauptet, was nicht gemessen ist. `02-MEASUREMENTS.json`
(Abschnitt `l_02_01_measure`) und `02-ACCEPTED-RISKS.md` (Nachtrag AR-02-01) sind am
12.12.2026 in Task 3 mit den Werten des grünen Laufs 48994039492 nachgeführt; bis dahin
waren beide absichtlich unverändert, weil es die Messwerte erst nach dem freigegebenen
Lauf gab.

## Abweichungen vom Plan

1. **[Rule 1 - Bug] Der bestehende AR-02-01-Flutentest wäre rot geworden.**
   Gefunden während Task 2. `test_ar_02_01_a_fork_flood_in_the_jail_ends_at_the_group_kill`
   erwartet `ChildTimeout` an der Testwanduhr von 20 s. Mit dem Wächter endet dieselbe Flut
   schon bei 64 Prozessen als `ChildFailed(-9)`, der Test wäre im nächsten Containerlauf
   gescheitert. Behoben, ohne die alte Messung zu verlieren: der Test hebt die Schwelle für
   seinen Lauf ausdrücklich über die ganze Flut (`FLOOD_LIMIT + FLOOD_HEADROOM`, neu) und
   messt damit weiter den Gruppen-Kill an der Wanduhr. **Wichtig für später: der Vergleichswert
   20149 ms (Lauf 46288391893) entsteht ab jetzt unter einer bewusst gelockerten Schwelle. Wer
   die beiden Zahlen vergleicht, vergleicht zwei Aufbauten: einmal ohne wirksamen Wächter
   (before_ms), einmal mit (kill_ms_sampler).** Der Kommentar im Test sagt das ausdrücklich.
   Dateien: `tests/test_container_ar_risks.py`. Commit: ac14b87.

2. **[Rule 3 - Blocker] `parse()` der Probe gibt jetzt fünf Werte zurück.**
   Die churn-Betriebsart braucht ein zweites Modewort, also `(limit, hold, out, setsid, churn)`
   statt vier Werte. Der bestehende Test `test_the_flood_probe_takes_a_bounded_limit_and_the_setsid_word`
   prüfte das 4er-Tupel und wäre rot geworden. Nachgezogen und umbenannt
   (`..._and_its_two_mode_words`), dazu eine Positivkontrolle für churn auf Linux.
   Dateien: `tests/test_container_ar_risks_helpers.py`. Commit: ac14b87.

3. **[Rule 2 - Fehlende kritische Funktion] Gefälschte Prozesse dürfen nicht beobachtet werden.**
   Die bestehenden CPU-Tests in `test_child.py` fälschen Prozesse mit den pids 4000 und 4001. Mit
   der neuen Verdrahtung hätte der echte Wächter deren `/proc`-Einträge gelesen und im schlimmsten
   Fall `killpg` auf die Gruppe eines fremden Prozesses geschickt (auf Linux; auf Windows
   antwortet `group_size` 0). `_FakeStarts` ersetzt den Wächter deshalb durch eine Aufgabe, die
   nichts zählt und auf ihren Abbruch wartet. Dateien: `tests/test_child.py`. Commit: e557eff.

4. **[Rule 3 - Blocker] Kein venv im Worktree.**
   Der Plan ruft die Gates als `uv run ...`. Der frische Worktree hat kein `backend/.venv`, und
   ein `uv sync` würde den ganzen Torch-Stapel neu laden (mehrere GB). Gates daher mit den
   Werkzeugen des Haupt-Checkouts gefahren (`backend/.venv/Scripts/{python,ruff,pyright,vulture}.exe`)
   und `PYTHONPATH` auf `backend/src` dieses Worktrees, mit vorheriger Positivkontrolle, dass
   wirklich der Worktree-Code importiert wird. Kein Schreibzugriff auf das Haupt-Checkout.
   `pyright` lief mit `PYRIGHT_PYTHON_FORCE_VERSION=latest` wie in CI.

5. **Signatur von `group_size` eine Zeile kürzer als geplant.**
   `ruff format` zieht die Parameterliste auf eine Zeile (120 Zeichen). Kein inhaltlicher
   Unterschied, nur Formatierung.

6. **`sys` wird in den Tests als Namensraum ersetzt, nicht als Attribut.**
   Geplant war, `sys.platform` für die Zähltests zu setzen. Das patcht das echte `sys`-Modul und
   bringt pytests eigene Fixtures zu Fall (`tmp_path` ruft off-Windows `os.getuid`, Lauf zeigte
   10 errors). Stattdessen bekommt `groupwatch.sys` einen kleinen Namensraum mit nur
   `platform`. Begründung steht als Kommentar im Test.

7. **[CI-Befund, Fix 813d177] `WatchLog.install` las `groupwatch.watch` zur Laufzeit.**
   Der zweite Einbau im selben Test erbte den ersten Ersatz, TypeError auf beiden
   Architekturen, die Empfindlichkeitskontrolle lief nie (Lauf 48959082601). Fix: `_REAL_WATCH`
   wird beim Import festgehalten.

8. **[CI-Befund, Fix 888bfe4] Schwelle 0 statt `peak - 1`.**
   Die Kontrolle mit Schwelle `peak - 1` = 4 griff nur auf arm64: die Gruppe von soffice steht
   nur 150 bis 200 ms auf ihrer Spitze 5 (at_peak 3 auf amd64, 4 auf arm64), der Wächter zählt
   alle 250 ms. Eine Kontrolle auf diesem Fenster prüft zwei Uhren, nicht den Wächter (Lauf
   48971066288). Fix: Schwelle 0, und `GroupPeak` liefert `at_peak` als Messwert statt als
   Annahme; die früher geplante at_peak-Zahl war damit korrigiert.

9. **[CI-Befund, Fix cfd34d9] Profilfilter: die gesenkte Schwelle gilt nur dem Kind, dessen Gruppe wächst.**
   Schwelle 0 für JEDES Kind tötete das erste Kind, also die Vorprüfung, und der Auftrag endete
   als failed/damaged statt render_failed (Lauf 48983485693). Fix: Schwelle nur für
   `SENSITIVE_PROFILE` (soffice), die Messzeile trägt `on=<profil>`.

## Offene Punkte (Task 3, Checkpoint)

Task 3 ist ein `checkpoint:decision` mit `gate="blocking"`: ohne Push gibt es keinen Messwert,
und gepusht wird nur nach Freigabe des Owners (Projektregel, auch im Auto Mode). Dieser Plan
endet deshalb hier. Nach der Freigabe sind zu tun:

1. `git push origin HEAD:phase-02` für den freigegebenen SHA, dann sandbox.yml auf amd64 und
   arm64 beobachten (ein Lauf zur Zeit).
2. Artefakte `sandbox-measurements-amd64` und `-arm64` laden, die Schlüssel `l_02_01_*`
   unverändert als Abschnitt `l_02_01_measure` in `02-MEASUREMENTS.json` eintragen.
3. Schwelle und Takt gegen die Messung belegen: höchster Normalbedarf über beide Architekturen
   aus `l_02_01_group_peak_*`; bleibt GROUP_LIMIT mindestens achtfach darüber, bleibt 64 und der
   Begründungskommentar in `groupwatch.py` bekommt die gemessenen Werte, das Datum und die
   Lauf-URL. Der Containertest setzt diese Prüfung schon als Zusicherung
   (`peak * PEAK_FACTOR <= GROUP_LIMIT`), ein zu kleiner Abstand wird also rot und nicht
   übersehen. Takt mit `l_02_01_count_cost` begründen (Anteil an POLL_S steht als `share` in
   Prozent in der Messzeile).
4. AR-02-01 fortschreiben: neue Messwerte, der fail-closed-Fall, und die drei Restwirkungen
   (Fenster POLL_S plus Zählzeit; Gabel-und-Ende-Kette mit `l_02_01_churn_*`; ohne seccomp
   Verlassen der Gruppe nach AR-02-02). Der setsid-Teil bleibt geschlossen und gemessen.
5. Messwerte im Anfrage-Entwurf nachtragen (dort stehen zwei Zeilen "Messwerte: offen").

## Risiken, die der nächste Lauf zeigen wird

- Der Normalbedarf von `soffice` ist noch nicht gemessen. Liegt die Spitze über 8 Prozessen,
  wird `peak * 8 <= 64` rot, und GROUP_LIMIT muss auf das nächste Vielfache von 16 steigen
  (so im Plan vorgesehen). Das ist gewollt laut, nicht still.
- Die Zählkosten sind im Test nur grob begrenzt (`COUNT_COST_GATE_MS` 25 ms, also ein Zehntel
  von POLL_S). Das Urteil "unter einem Prozent" fällt in Task 3 mit der gemessenen Zahl, damit
  ein langsamer arm64-Lauf keinen Fehlalarm erzeugt, die Zahl aber trotzdem im Protokoll steht.
- `l_02_01_group_peak_ocr` misst mit `work=probe` (ein Prozess), weil Tesseract noch nicht im
  Image ist (L-02-13). Der echte ocr-Bedarf bleibt offen und muss mit L-02-13 nachgemessen
  werden.

## Threat Flags

Keine neue Angriffsfläche über das `<threat_model>` des Plans hinaus: kein neuer Endpunkt, kein
neuer Pfadzugriff, kein Schemawechsel. Der Wächter liest `/proc` im Serverprozess und schickt
Signale nur an die Gruppe des eigenen Kindes.

## Self-Check

| Behauptung | Prüfung |
|---|---|
| `backend/src/pii_redaction_backend/sandbox/groupwatch.py` | FOUND |
| `backend/tests/test_groupwatch.py` | FOUND |
| `backend/tests/test_container_groupwatch.py` | FOUND |
| `.planning/.../02-26-APPAPI-REQUEST.md` | FOUND |
| Commit e557eff (test) | FOUND |
| Commit e2c6aa4 (feat) | FOUND |
| Commit ac14b87 (test, Container) | FOUND |

## Self-Check: PASSED
