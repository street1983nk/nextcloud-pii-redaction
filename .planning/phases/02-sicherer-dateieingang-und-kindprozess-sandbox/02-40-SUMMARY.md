---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 40
status: checkpoint
status_detail: "Task 1 und Task 2 fertig. Freigabe 1 erteilt ('push fe88d9b beleg'), Beleg-Lauf 49590870030 grün auf amd64 und arm64, Lücke belegt, l_02_19_measure.before eingetragen (c91cb2d). Fix 5c5b124, Nach-Fix-Messung 018b90a. Wartet auf Freigabe 2 (Fix-Lauf). Task 3 (checkpoint:decision, sendmsg-Rückfall, AR-02-19) offen."
subsystem: sandbox, ci-measurement, test-infrastructure
tags: [gap-closure, L-02-19, AR-02-19, T-02-67, T-02-68, T-02-69, seccomp, udp, raw-syscall]
requires: [02-27]
provides:
  [
    Probe raw_socket.py (socket je Familie mit und ohne obere Bits, sendto/sendmsg/sendmmsg an einen UDP-Kanarienserver, AF_UNIX-Sendewege),
    Messwert l_02_19_measure.before (Lauf 49590870030, SHA fe88d9b),
    maskierter Familienvergleich und Sperre der adressierten Sendewege im seccomp-Filter,
    Einordnungstest masked_or_fail_closed über alle Argumentvergleiche,
    Containermessung nach dem Fix mit Positivkontrolle, Produkttoren und Audit-Zeilen,
  ]
affects:
  [
    backend/src/pii_redaction_backend/sandbox/seccomp.py,
    backend/tests/test_seccomp.py,
    backend/tests/probes/raw_socket.py,
    backend/tests/test_container_raw_socket.py,
    backend/tests/test_container_raw_socket_helpers.py,
    02-MEASUREMENTS.json,
  ]
tech-stack:
  added: []
  patterns:
    [
      Roh-Syscall über ctypes mit c_long-Argumenten, damit die oberen Bits des Registers stehen bleiben,
      UDP-Kanarienserver im ungesperrten Testprozess zählt Datagramme und Bytes, nie Inhalt,
      Einordnung jedes Argumentvergleichs als berechnete Eigenschaft (obere Bits öffnen nie einen verweigerten Wert),
      Anhängen an 02-MEASUREMENTS.json als Text vor der letzten Klammer, Altbestand byteweise gleich,
    ]
key-files:
  created:
    - backend/tests/probes/raw_socket.py
    - backend/tests/test_container_raw_socket.py
    - backend/tests/test_container_raw_socket_helpers.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-40-SUMMARY.md
  modified:
    - backend/src/pii_redaction_backend/sandbox/seccomp.py
    - backend/tests/test_seccomp.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
decisions:
  - "Sendeziel der drei adressierten Wege in der Probe: der IPv4-Socket der reinen Familie, sonst der mit oberen Bits, sonst ein AF_UNIX-Datagrammsocket, sonst -1. Nach dem Fix gibt es keinen IPv4-Socket mehr, die Wege bleiben trotzdem einzeln messbar, weil seccomp vor der Prüfung des Deskriptors antwortet."
  - "Die Sendesperre hängt nicht am Signalfenster: sie gilt auch bei pgid < 1 und in jedem Profil (eigene Funktion _add_send_rules nach dem Fenster)."
  - "Belegung des maskierten Vergleichs datum_a = Maske, datum_b = Wert, gemessen: die vertauschte Belegung besteht die Familien 2, 10 und 16 ebenfalls, verweigert aber Familie 3 mit; der echte Filtertest prüft deshalb Familie 3."
  - "Task 3 (sendmsg raus oder Sperre halten) ist nicht entschieden, er liegt beim Owner."
metrics:
  duration: "ca. 2 h 20 min (mit Wartezeit auf den Beleg-Lauf)"
  completed: "2026-12-15 (Task 1 und 2)"
  tasks_done: 2
  tasks_total: 3
---

# Phase 2 Plan 40: Lücke L-02-19 (Rohsocket und UDP ohne connect) Summary

Stand: Checkpoint vor Freigabe 2. Die Lücke ist im CI auf beiden Architekturen belegt. Der Filter vergleicht die Familie jetzt maskiert und sperrt sendto mit Zieladresse, sendmsg und sendmmsg. Die Messung nach dem Fix samt Positivkontrolle und Produkttoren wartet auf den Fix-Lauf.

## Erledigte Tasks

| Task | Name | Commits | Dateien |
| ---- | ---- | ------- | ------- |
| 1 | Lücke messbar machen und vor dem Fix belegen | 0b04e79 (RED), 2d4ae90 (GREEN) | tests/probes/raw_socket.py, tests/test_container_raw_socket.py, tests/test_container_raw_socket_helpers.py |
| 3a | Beleg-Lauf auswerten (Teil von Task 3) | c91cb2d | 02-MEASUREMENTS.json (l_02_19_measure.before) |
| 2 | Fix im Filter, Messung nach dem Fix, Einordnung aller Argumentvergleiche | e166317 (RED), 5c5b124 (GREEN), 018b90a (Messmodul) | sandbox/seccomp.py, tests/test_seccomp.py, tests/test_container_raw_socket.py |

## Beleg-Lauf vor dem Fix (Freigabe 1)

Lauf 49590870030 auf fe88d9b, grün auf amd64 und arm64. In allen sechs Profilen und auf beiden Architekturen gleich:

- reine Familien: inet, inet6, packet, netlink je EACCES (der alte Filter greift)
- mit oberen Bits: inet ok, inet6 ok, netlink ok, packet EPERM (keine CAP_NET_RAW)
- send_target inet_upper; sendto, sendmsg, sendmmsg je ok mit 64 Bytes
- Kanarienserver: 3 Datagramme, 192 Bytes je Profil
- AF_UNIX: socket, socketpair, send, sendto ohne Adresse, sendmsg je ok, 192 Bytes beim Gegenüber

Eingetragen als `l_02_19_measure.before` (amd64, arm64, run, sha, note), nur angehängt: 1683 Zeilen dazu, 0 entfernt, die 14 Altschlüssel byteweise gleich (Präfixvergleich und Vergleich der geparsten Werte im Einfügeskript). Was der Wert nicht beweist: einen Weg aus dem Container hinaus; der Kanarienserver liegt auf dem Loopback desselben Netz-Namensraums, der Lauf hat `--network none`.

## Fix (Task 2)

- `socket`: `ScmpArgCmp(0, SCMP_CMP_MASKED_EQ, ARG_MASK_32, domain)`, `ARG_MASK_32 = 0xFFFFFFFF`, `CMD_MASK` ist jetzt ein Alias darauf.
- `sendto`: EACCES, wenn Argument 4 (Zieladresse) ungleich 0 ist (`SCMP_CMP_NE`).
- `sendmsg`, `sendmmsg` (`SEND_SYSCALLS`): EACCES ohne Bedingung.
- Alle Namen über `_resolve` (fail closed). Docstring: Befund als vorbestehend seit 02-04, Beleg-Lauf genannt, zwei neue Marker "RESIDUAL: write on an inherited socket" und "RESIDUAL: AF_UNIX sendmsg denied" (jetzt 6 RESIDUAL-Marker).
- `test_every_argument_comparison_is_masked_or_fail_closed`: Tabelle `MASKED_OR_FAIL_CLOSED` je Syscall und Argument; die Einstufung wird nicht nur behauptet, sondern berechnet: für jeden Stichprobenwert, den die Regeln verweigern, muss derselbe Wert mit gesetzten oberen Bits ebenfalls verweigert werden. Negativkontrolle: die alte EQ-Regel auf Familie 2 fällt durch, eine nicht eingeordnete Regel ebenfalls.

## Lokale Vorprüfungen (kein CI-Beleg)

Alle lokal in `pii-sandbox:diag0241` (Docker Desktop, amd64), neue Dateien hineingemountet:

- test_seccomp.py unter Linux: 75 bestanden. Der echte Filtertest belegt vor dem Filter `ok` für jeden Weg (Negativkontrolle) und danach EACCES für inet, inet mit oberen Bits, netlink mit oberen Bits, sendto mit Adresse, sendmsg (auch auf AF_UNIX) und sendmmsg; AF_UNIX-socket, socketpair und sendto ohne Adresse bleiben ok; sendto ohne Adresse auf dem unverbundenen IPv4-Socket bleibt EDESTADDRREQ.
- Gegenprobe vertauschte Belegung (Maske und Wert getauscht): ohne den Fall Familie 3 bestand sie den Test ebenfalls; mit Familie 3 fällt sie durch (family_3=EACCES), die Produktbelegung besteht.
- Messmodul ohne Produkttore: 9 von 9 grün. Alle Familien und Varianten EACCES, alle Sendewege EACCES, 0 Datagramme; AF_UNIX: send und sendto ohne Adresse ok, sendmsg EACCES, 128 Bytes beim Gegenüber; Positivkontrolle ohne seccomp: inet mit oberen Bits ok, 3 Datagramme und 192 Bytes; Audit: 11 Zeilen, alle holds=true.
- LibreOffice: `soffice.convert` eines kleinen DOCX unter dem neuen Filter ergibt ein PDF (12781 Bytes).
- Gesamte lokale Suite (Windows, ohne container): 2393 bestanden, 66 übersprungen, Exit 0.

Was die Vorprüfung nicht beweist: arm64, die echten CI-Runner, und die beiden Produkttore mit Korpusdatei und Modellen (lokal nicht vorhanden).

## Deviations from Plan

### Ablauf

**1. Task 2 erst nach dem Beleg-Lauf committet**
- Der Fix lag lokal fertig, committet wurde er erst, als Lauf 49590870030 grün war, weil der Docstring von seccomp.py diesen Lauf als Beleg nennt.

**2. Auswertung des Beleg-Laufs vorgezogen (Teil von Task 3)**
- `l_02_19_measure.before` steht schon in 02-MEASUREMENTS.json (c91cb2d); after und AR-02-19 folgen nach Freigabe 2.

### Auto-fixed Issues

**1. [Rule 3 - Blocking] ruff RUF001 auf Vollbreiten-Ziffern im Argumenttest**
- Fall steht als Escape `"６４"` im Test. Commit 2d4ae90.

**2. [Rule 1 - Bug im Test] der echte Filtertest unterschied die beiden Belegungen von Maske und Wert nicht**
- **Gefunden in:** Task 2, Gegenprobe mit vertauschter Belegung
- **Issue:** mit Maske 2 und Wert 0xFFFFFFFF verweigert der Filter 2, 10 und 16 trotzdem, der RED-Test wäre auch mit der falschen Belegung grün geworden.
- **Fix:** Fall Familie 3 (Bit 1 gesetzt, keine gesperrte Familie): nach dem Filter muss der Kernel dieselbe Antwort geben wie davor, nicht EACCES; dazu AF_UNIX mit oberen Bits als erlaubter Fall. Im GREEN-Commit, nicht im RED-Commit.
- **Commit:** 5c5b124

**3. [Rule 1] Erwartung an `test_unix_sockets_stay_open` und an den Regelzähltest ohne Fenster angepasst**
- Die Familie steht beim maskierten Vergleich in datum_b, und die drei Senderegeln gelten auch ohne Signalfenster. Commit e166317.

## TDD Gate Compliance

- Task 1: RED 0b04e79, GREEN 2d4ae90 (Typ `test`, reiner Testcode).
- Task 2: RED e166317 (Sammelfehler, ARG_MASK_32 fehlte), GREEN 5c5b124 (`fix`), danach 018b90a (Messmodul).

## Threat Flags

Keine neue Angriffsfläche. Der Filter wird nur enger.

## Known Stubs

Keine.

## Push-Frage (Freigabe 2, Fix-Lauf)

Code-Stand des Fix-Laufs: 018b90a (darauf nur Doku-Commits). Zu pushen ist HEAD nach dem Doku-Commit dieser SUMMARY und von STATE über `git push origin HEAD:phase-02`. Geprüft: alle ungepushten Commits von street1983nk <k.cherif@outlook.de>, keine Session- oder closes-Zeilen, ruff, ruff format, pyright (latest) und vulture lokal grün.

Erwartung im Lauf: sandbox.yml grün auf amd64 und arm64, EACCES für jede Familie und jeden Sendeweg, 0 Datagramme, Positivkontrolle ohne seccomp offen (3 Datagramme, 192 Bytes), beide Produkttore grün ohne Reste und Zombies, Audit holds=true; python.yml führt die echten Filtertests auf Linux aus.

## Offene Owner-Frage aus Task 3 (nicht entschieden)

Nur fällig, wenn ein Produkttor im Fix-Lauf an der sendmsg-Sperre scheitert. Vorlage mit Messwerten:

- Kosten der Sperre heute gemessen: auf AF_UNIX bleibt send und sendto ohne Adresse (je 64 Bytes, 128 Bytes beim Gegenüber), nur sendmsg wird EACCES; vor dem Fix kamen alle drei durch (192 Bytes).
- LibreOffice lokal: Umwandlung unter der Sperre ergibt ein PDF; detect lokal nicht gemessen.
- Option "sendmsg raus": LibreOffice und detect laufen sicher weiter, der maskierte Familienvergleich bleibt die tragende Sperre; Restwirkung: UDP über sendmsg bleibt möglich, sobald ein Socket anders entsteht (etwa geerbt), als RESIDUAL-Marker und Zeile in AR-02-19.
- Option "Sperre halten": LibreOffice müsste anders geführt werden; Umfang erst nach dem Befund bewertbar.

Antwortformat: "push <SHA> fix" oder "warten"; bei gescheitertem Tor danach "sendmsg raus" oder "Sperre halten".
