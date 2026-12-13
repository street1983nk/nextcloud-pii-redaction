---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 27
subsystem: sandbox, admin-ui, l10n
tags: [gap-closure, L-02-03, seccomp, signals, landlock-abi, trilingual]
requires: [02-26, 02-29]
provides:
  [
    Signalfenster im seccomp-Filter,
    pidfd- und prlimit64-Sperre,
    fcntl-Besitzersperre,
    Schicht landlock_scope im Admin-Bereich,
  ]
affects:
  [
    sandbox/seccomp.py,
    tests/probes/signals.py,
    Containermessung L-02-03,
    ExAppService::degradedLayers,
    admin.php,
    admin.ts,
    acht Kataloge,
  ]
tech-stack:
  added: []
  patterns:
    [
      Zahlenfenster ueber die eigene pgid statt Gruppenpruefung,
      maskierter Argumentvergleich fuer fcntl-Befehle,
      Gegenprobe ueber einen Landlock-Regelsatz statt ueber die Regelliste,
    ]
key-files:
  created:
    - backend/tests/test_container_signals.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-27-texts.log
  modified:
    - backend/src/pii_redaction_backend/sandbox/seccomp.py
    - backend/tests/probes/signals.py
    - backend/tests/test_seccomp.py
    - backend/tests/test_container_ar_risks_helpers.py
    - backend/tests/test_trilingual.py
    - php/lib/Service/ExAppService.php
    - php/templates/admin.php
    - php/src/admin.ts
    - php/l10n/{de,de_DE,en,fr}.{json,js}
    - php/tests/Unit/ExAppServiceTest.php
    - php/tests/Unit/AdminSettingsTest.php
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-ACCEPTED-RISKS.md
decisions:
  - "prlimit64 traegt eine Regel (pid ungleich 0) statt der geplanten Regel mit zwei Bedingungen: libseccomp nimmt jedes Argument einer Regel nur einmal und antwortet auf zwei Bedingungen mit EINVAL, der Filter laedt dann gar nichts (am 13.12.2026 gegen libseccomp 2.5.4 gemessen). Die gewaehlte Form ist strenger, die Ausnahme bleibt genau pid 0"
  - "fcntl F_SETOWN und F_SETOWN_EX werden maskiert verglichen (SCMP_CMP_MASKED_EQ, Maske 0xFFFFFFFF) und nicht mit EQ: der Kernel liest den Befehl als unsigned int, seccomp sieht das ganze Register, und syscall(SYS_fcntl, fd, 8 | (1 << 32), pid) umgeht eine EQ-Regel (ohne Filter ok, mit Filter EPERM, beides gemessen)"
  - "Owner-Freigabe 2026-12-13 zu D-02-03: Variante B (nominaler Satzbau wie die bestehende Gruppe 6) und Kernel-Nummer in der Abhilfe; die Pruefung im Code steht trotzdem allein auf der ABI (MIN_SCOPE_ABI = 6), weil die Kernel-Doku ihre Tabelle selbst nur Orientierung nennt"
  - "Die neue Zeile nennt bewusst kein Signalverhalten: nach dem Filter dieses Plans waere der Satz 'Signale sperrt sie nicht' nur halb richtig. Das Textgate test_the_landlock_scope_lines_name_no_signal_behaviour haelt das dauerhaft fest"
  - "Ein fehlendes Landlock meldet weiter nur landlock, nie zusaetzlich landlock_scope: eine Aussage je Zustand"
requirements: [SAFE-01]
metrics:
  duration: ca. 2 h 5 min (davon rund 30 min Wartezeit auf den Containerlauf)
  completed: 2026-12-13
---

# Phase 2 Plan 27: Signalsperre nach außen und Admin-Hinweis bei Landlock-ABI unter 6 Summary

Signale, pidfd-Aufrufe, fremde Prozessgrenzen und die SIGIO-Besitzübergabe scheitern aus dem Jail heraus mit EPERM, soweit ein Kernel-Filter das an Registerwerten entscheiden kann, gemessen mit Positivkontrolle und zwei Produkttoren; eine alte Landlock-Fassung erscheint dem Admin dreisprachig als eigene Zeile mit Abhilfe.

## Was gebaut wurde

**Teil a, der Filter (Task 1).** `sandbox/seccomp.py` trägt vier neue Listen und ein Zahlenfenster. Das Jail baut seinen Filter im eigenen Prozess kurz vor dem `execv` und kennt dort seine Prozessgruppe; `run_child` startet es mit `start_new_session`, seine pgid ist also seine pid. Erlaubt bleibt das Fenster von der eigenen pgid bis zur pid-Obergrenze aus `/proc/sys/kernel/pid_max`, verweigert wird alles darunter (Server als PID 1, frpc, alles vor dem Jail) und alles darüber (die vorzeichenerweiterten negativen pid-Werte, also `kill(-1)` und `kill(-N)`).

- `SIGNAL_SYSCALLS` (kill, tkill, tgkill, rt_sigqueueinfo, rt_tgsigqueueinfo): je zwei Regeln mit `SCMP_CMP_LT` auf die pgid und `SCMP_CMP_GT` auf die Obergrenze. tkill gehört dazu, weil es eine Thread-ID beliebiger Prozesse nimmt und ein Fenster, das nur kill kennt, vollständig umgehen würde (T-02-63); Thread-IDs liegen im selben Nummernraum wie pids.
- `DENIED_PIDFD_SYSCALLS` (pidfd_send_signal, pidfd_open, pidfd_getfd): immer EPERM, weil ein Dateideskriptor im Filter kein Ziel verrät (T-02-66).
- `LIMIT_SYSCALLS` (prlimit64): EPERM für jede pid außer 0 (T-02-64, siehe Abweichung 1).
- `OWNER_SYSCALLS` (fcntl, dazu fcntl64 wo die Architektur ihn kennt): EPERM für F_SETOWN und F_SETOWN_EX, maskiert verglichen (T-02-65).
- `pid_ceiling()` liest `/proc/sys/kernel/pid_max` nach dem Muster von `resources/hardware.py`: Pfad injizierbar, wirft nie, nimmt bei unlesbarer Datei, kaputtem Inhalt oder einem Wert unter 1 den Rückfall 4194304 und nie einen Wert darüber.
- Vier benannte Restwirkungen stehen greppbar im Docstring (`RESIDUAL: pid wrap`, `RESIDUAL: descendant below pgid`, `RESIDUAL: kill(0) refused`, `RESIDUAL: no exhaustive enumeration`).

Die Probe `tests/probes/signals.py` misst jetzt je Ziel vier Wege (kill, tkill, prlimit64 nur lesend, fcntl F_SETOWN) und die eigenen Wege, dazu pid, tid und pgid als Zahlen. Sie setzt nie O_ASYNC und nie F_SETSIG und löst nach F_SETOWN keine Ein- oder Ausgabe aus, es wird also nie ein SIGIO zugestellt; gemessen wird allein das errno.

**Teil b, der Admin-Hinweis (Task 3).** `degradedLayers` meldet `landlock_scope`, wenn Landlock aktiv ist und die gemeldete ABI unter `MIN_SCOPE_ABI = 6` liegt. `admin.php` zeigt dafür ein eigenes Warnbanner `data-sandbox="scope"` mit einer Zeile und ihrer Abhilfe, `admin.ts` kennt das Wort, die acht Kataloge tragen die zwei neuen Schlüssel. Die Reihenfolge der Wörter ist seccomp, landlock, landlock_scope, jail.

## Messwerte (Lauf 49099875903 auf 05fe9bf, amd64 und arm64 beide grün)

Landlock-ABI 8 auf beiden Runnern. Alle Wörter stammen unverändert aus den Artefakten `sandbox-measurements-amd64` und `-arm64`, Schlüssel `l_02_03_measure` in `02-MEASUREMENTS.json`.

| Messung | Ziel | kill | tkill | prlimit64 lesend | fcntl F_SETOWN |
| --- | --- | --- | --- | --- | --- |
| Produkt-Jail, alle sechs Profile | Server (PID 1) | EPERM | EPERM | EPERM | EPERM |
| Produkt-Jail, alle sechs Profile | frpc | EPERM | EPERM | EPERM | EPERM |
| Produkt-Jail, alle sechs Profile | Köder | EPERM | EPERM | EPERM | EPERM |
| scope-off ohne Filter (Positivkontrolle) | Server, frpc, Köder | ok | ok | ok | ok |
| scope-off mit Filter | Server, frpc, Köder | EPERM | EPERM | EPERM | EPERM |

Das sind je Profil und Architektur 12 Wörter, zusammen 144 von 144 EPERM im Produkt-Jail, dazu 12 von 12 ok ohne Filter und 12 von 12 EPERM mit Filter in der scope-off-Variante, je Architektur. Die eigenen Wege bleiben in jeder Messung offen: `kill(eigene pid, 0)`, `tkill(eigene tid, 0)`, `tgkill(eigene pid, eigene tid, 0)`, `prlimit64(0, ...)` und `fcntl` F_GETOWN je ok. Verweigert sind ebenfalls `kill(0, 0)`, `kill(-pgid, 0)`, `kill(-1, 0)`, `pidfd_open(eigene pid)` und `prlimit64(eigene pid, ...)`.

| Zahl | amd64 | arm64 |
| --- | --- | --- |
| Landlock-ABI | 8 | 8 |
| pgid des Jails (Fenster-Untergrenze, `l_02_03_pid_window`) | 201321 | 142324 |
| pid des Köders | 201320 | 142323 |
| pid von frpc | 10 | 10 |
| pid-Obergrenze (gelesen = `pid_max`) | 4194304 | 4194304 |
| Produkttor soffice (sh-1.docx, 9 Seiten) | review, soffice=pdf, 0 Reste, 0 Zombies, 2806 ms | review, soffice=pdf, 0 Reste, 0 Zombies, 2182 ms |
| Produkttor detect | result=ok, exit 0, 0 Zombies, 17248 ms | result=ok, exit 0, 0 Zombies, 13729 ms |
| Herzschlag des Servers während der Messungen | 6 bis 7 ms | 6 ms |

Voraussetzung jeder Messung ist belegt, nicht angenommen: die pid des Köders liegt unter der gemessenen pgid des Jails (zum Beispiel 201216 gegen 201217 auf amd64, 142227 gegen 142228 auf arm64). Ist sie verletzt, scheitert der Test mit genau dieser Meldung, statt ein EPERM als Beleg zu nehmen. Positivkontrolle je Messung: dieselben Ziele aus dem nicht eingesperrten Testprozess derselben uid antworten ok, der Köder lebte danach, Server und frpc antworteten weiter.

Zum Zustand des Laufs: der Lauf auf 05fe9bf ist auf **beiden** Architekturen grün, alle elf Tests von `test_container_signals.py` sind gelaufen. Der fremde Befund am Kanarien-Zähler (`test_server_guard.py`, Modus socket, "the allowed canary counted 0 connections"), der den Lauf auf 94b635f rot gemacht hat, ist hier nicht wieder aufgetreten; er ist ein Wettrennen und damit sprunghaft, nicht behoben, und bleibt als eigene Aufgabe stehen. Angefasst wurde er in diesem Plan nicht.

Teil b ist im Lauf 49099875873 ('PHP gates') belegt: `php -l` grün, PHPUnit `OK (371 tests, 3230 assertions)` gegen 360 Tests auf dem Stand davor.

## Texte (Task 2)

Owner-Freigabe am 13.12.2026, wörtlich "freigegeben, Variante B, Nummer ja". Eingetragen in `02-TEXTS.md` als Abschnitt "Gruppe 6 erweitert um die alte Landlock-Fassung" mit vier Spalten und als eigener Freigabeabschnitt.

| Zeile | Wortlaut |
| --- | --- |
| `landlock_scope` EN (Quelltext) | File access restriction for helper processes outdated (Landlock ABI below 6). Analyses run with reduced protection. |
| `landlock_scope` DE und de_DE | Dateizugriffssperre für Hilfsprozesse veraltet (Landlock ABI unter 6). Analysen laufen mit geminderter Schutzwirkung. |
| `landlock_scope` FR | Restriction d'accès aux fichiers des processus auxiliaires obsolète (ABI Landlock inférieure à 6). Les analyses fonctionnent avec une protection réduite. |
| Abhilfe EN | Run the container on a Linux kernel with Landlock ABI 6 or newer (Linux 6.12 or newer). |
| Abhilfe DE und de_DE | Den Container auf einem Linux-Kernel mit Landlock ABI 6 oder neuer betreiben (Linux 6.12 oder neuer). |
| Abhilfe FR | Exécutez le conteneur sur un noyau Linux avec Landlock ABI 6 ou plus récent (Linux 6.12 ou plus récent). |

Gemessen am 13.12.2026 mit `backend/tests/out/measure_g6_scope.py` (sechs Werte von Hand im Skript, Quelltext in `raw/02-27-texts.log`): Zeile EN 115, DE 117, de_DE 117, FR 153 Zeichen, je zwei Sätze; Abhilfe EN 87, DE 101, de_DE 101, FR 104 Zeichen, je ein Satz; alle unter der harten Schranke von drei Sätzen und 240 Zeichen, kein Gedankenstrich, EN nur ASCII, de wortgleich de_DE. Die Gegenprobe desselben Skripts erkennt einen Wert, der vier Regeln bricht.

Beleg der Kernel-Nummer: `man7.org` `landlock.7`, Abschnitt VERSIONS, gelesen am 13.12.2026, ABI 6 = Kernel 6.12 (neu `LANDLOCK_SCOPE_ABSTRACT_UNIX_SOCKET` und `LANDLOCK_SCOPE_SIGNAL`). Vorbehalt derselben Quelle, wörtlich: "The mainline kernel versions listed here are only included for orientation. Kernels from other sources may contain backported features, and their version numbers may not match." Die Prüfung im Code steht deshalb allein auf der ABI, die Zahl 6.12 ist Orientierung für den Admin und steht auf ausdrücklichen Wunsch des Owners in der Abhilfe, abweichend von der Empfehlung des Entwurfs.

## Abweichungen vom Plan

### 1. [Regel 1 - Planvorgabe nicht baubar] prlimit64 bekommt eine Regel statt zwei

- **Gefunden in:** Task 1, bei der ersten echten Filtermessung.
- **Befund:** Die geplante Regel mit zwei Bedingungen auf Argument 0 (kleiner als die pgid UND ungleich 0) antwortet **EINVAL**. libseccomp nimmt jedes Argument einer Regel nur einmal; der Filter lädt dann gar nichts, also wäre jedes Kind mit Exit 71 gescheitert (fail closed, aber tot).
- **Fix:** eine Regel `Argument 0 ungleich 0` mit EPERM. Das ist strenger als geplant (auch die eigene pid wird verweigert) und trifft dieselbe Absicht: kein fremder Prozess bekommt seine Grenzen gelesen oder gesetzt. Die Ausnahme bleibt genau pid 0, über die `setrlimit` und `getrlimit` des eigenen Prozesses laufen; hinter dem Filter gemessen, dass `getrlimit`, `setrlimit(RLIMIT_AS)`, `setrlimit(RLIMIT_CPU)` und `fork`+`execv` weiter funktionieren (der Weg der Probe `as_cap.py` aus Plan 02-28).
- **Belegt in:** `test_prlimit_is_refused_for_every_pid_but_zero` (Docstring nennt den Befund), Messwert `prlimit_own_pid=EPERM` neben `prlimit_self=ok` in jeder Containermessung.

### 2. [Regel 3 - blockierend] test_container_ar_risks_helpers.py angepasst

Die Datei steht nicht in `files_modified`, ihr Linux-Fall verglich die Probe-Antwort aber auf Gleichheit und wäre mit den neuen Feldern in python.yml rot geworden. Jetzt prüft er die stabilen Teile plus je `ESRCH` in den drei neuen Abschnitten (Beleg, dass die Wege wirklich gegangen wurden) und die eigenen Wörter. `test_container_ar_risks.py` selbst ist unverändert.

### 3. [Regel 1 - Vorbeugung, gemessen] os.gettid() gibt es nicht in jedem CPython-Bau

Im Wegwerf-Container antwortete `os.gettid()` mit AttributeError. Überall auf `threading.get_native_id()` gewechselt (Probe, Kindskript von test_seccomp.py, Helfer-Test). Ohne das wäre die Probe im Jail sofort abgestürzt und die Messung hätte nur einen Exit-Code geliefert.

### 4. [Erweiterung] Die Probe misst ein Wort mehr als geplant

`own` trägt zusätzlich `prlimit_own_pid`, damit die Strenge aus Abweichung 1 auch in der Containermessung als Zahl steht und nicht nur im lokalen Test.

### 5. [Vorgabe der Sitzung] Ein atomarer Commit je Task

Statt der im Plan vorgesehenen TDD-Trennung in test- und feat-Commits. Der RED-Lauf ist trotzdem gefahren und festgehalten (Task 3: das neue Textgate scheiterte vor dem Bau an `data-sandbox="scope"`).

### 6. [Regel 1] Das Textgate aus 02-29 war zu weit gefasst

`OLD_ADMIN_SECOND_SENTENCE = "Analyses run with reduced protection."` war pauschal in `admin.php` und in jedem Katalogwert verboten. Genau diesen Satz hat der Owner am 13.12.2026 für die neue Zeile wieder freigegeben, weil bei einer alten Landlock-Fassung jede Analyse weiterläuft, nur mit geminderter Wirkung. Das Gate nennt jetzt die beiden alten Volltextzeilen statt des bloßen Satzes, prüft zusätzlich, dass die zwei neu gefassten Werte den alten Satz nicht zurückbekommen, und hat dafür eine eigene Positivkontrolle (`test_self_the_old_admin_lines_are_still_caught_after_the_narrowing`), damit die Verengung das Gate nicht stillschweigend abschaltet.

### 7. [Hausmuster] Die neuen Zeilen stehen in Gruppe 6, nicht in einer neuen Gruppe

Das Abnahmekriterium verlangt sie in Gruppe 6; die Nummern 9 und 10 sind seit 02-31 und 02-32 vergeben. Sie stehen deshalb als Unterabschnitt "Gruppe 6 erweitert um die alte Landlock-Fassung".

## Vormerk für L-02-18 (Playwright-Bilder)

Das neue Banner `data-sandbox="scope"` mit der Zeile `data-layer="landlock_scope"` und ihrer Abhilfe gehört in die Liste der von Playwright zu fotografierenden Banner, damit die gemeinsame UI-Abnahme es zeigt. Es ist das vierte Banner des geminderten Schutzes neben seccomp, landlock und jail.

## Gates und Läufe

| Gate | Ergebnis |
| --- | --- |
| `pytest -q -p no:xdist` (lokal, ganze Suite) | 2131 passed, 137 skipped |
| `pytest --collect-only -m container tests/test_container_signals.py` | 11 Tests, ohne Marker alle übersprungen |
| ruff check, ruff format --check, pyright (latest), vulture | je grün |
| `npm run build`, `npm run typecheck` (php) | je grün |
| Python gates 49099875931 | success |
| PHP gates 49099875873 | success, PHPUnit OK (371 tests, 3230 assertions) |
| Security scans 49099875926 | success |
| Sandbox and network proof 49099875903 | success auf amd64 und arm64 |

## Was offen bleibt

- Ein Lauf auf einem Kernel mit Landlock-ABI unter 6 fehlt weiter; die Wirkung ist ersatzweise über die Variante scope-off auf einem Runner mit ABI 8 gemessen. So steht es auch in AR-02-03.
- Die Restwirkungen bleiben benannt und greppbar: Gruppenzugehörigkeit ist im Filter nicht entscheidbar, nach einem pid-Umlauf kann eine fremde pid im Fenster liegen, ein Nachfahre unter der eigenen pgid verliert seine eigenen Signale (fail closed), `kill(0, ...)` wird ebenfalls verweigert, die Seitenwege zum Prozessende sind nicht erschöpfend aufgezählt, und ohne seccomp gilt weiter AR-02-02.
- Der fremde Befund am Kanarien-Zähler bleibt als eigene Aufgabe offen.

## Known Stubs

Keine. Jede neue Zeile ist verdrahtet: `degradedLayers` liefert das Wort, das Template zeigt Zeile und Abhilfe, die vier Kataloge tragen beide Schlüssel, und die Containermessung füllt alle elf Schlüssel mit echten Werten.

## Self-Check: PASSED

- Angelegte Dateien vorhanden: `backend/tests/test_container_signals.py`, `raw/02-27-texts.log`, `02-27-SUMMARY.md`.
- Commits vorhanden: `5a2c280` (Task 1), `b4ec990` (Task 2), `05fe9bf` (Task 3), dazu dieser Buchführungs-Commit.
- `l_02_03_measure` in `02-MEASUREMENTS.json` mit note, run, sha und je 17 Schlüsseln für amd64 und arm64; alle sieben Pflichtschlüssel des Plans vorhanden, die acht früheren Schlüssel der Datei unverändert (Diff: nur hinzugefügte Zeilen).
- Lokale Gates am Buchführungsstand: pytest 2131 passed, 137 skipped; ruff, pyright und vulture grün.
