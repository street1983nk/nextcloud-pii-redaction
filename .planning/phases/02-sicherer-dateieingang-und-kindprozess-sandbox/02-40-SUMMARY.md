---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 40
status: checkpoint
status_detail: "Task 1 fertig (RED 0b04e79, GREEN 2d4ae90). Wartet auf Freigabe 1 (Beleg-Lauf vor dem Fix). Task 2 (Fix im Filter) ist bewusst noch nicht gebaut: der Beleg-Lauf muss auf dem unveränderten Filter laufen, und Task 2 ersetzt die beiden Ist-Zustand-Tests. Task 3 (checkpoint:decision) ist nicht beantwortet."
subsystem: sandbox, ci-measurement, test-infrastructure
tags: [gap-closure, L-02-19, AR-02-19, T-02-67, T-02-68, T-02-69, seccomp, udp, raw-syscall]
requires: [02-27]
provides:
  [
    Probe raw_socket.py (socket je Familie mit und ohne obere Bits, sendto/sendmsg/sendmmsg an einen UDP-Kanarienserver, AF_UNIX-Sendewege),
    Containermessung test_container_raw_socket.py für den Zustand vor dem Fix (l_02_19_before_<profile>, l_02_19_unix_send_before),
    lokale Prüfungen test_container_raw_socket_helpers.py,
  ]
affects:
  [
    backend/tests/probes/raw_socket.py,
    backend/tests/test_container_raw_socket.py,
    backend/tests/test_container_raw_socket_helpers.py,
  ]
tech-stack:
  added: []
  patterns:
    [
      Roh-Syscall über ctypes mit c_long-Argumenten, damit die oberen Bits des Registers stehen bleiben,
      UDP-Kanarienserver im ungesperrten Testprozess zählt Datagramme und Bytes, nie Inhalt,
      eine Probenlaufzeit je Profil dient beiden Ist-Zustand-Tests (Zwischenspeicher im Modul),
    ]
key-files:
  created:
    - backend/tests/probes/raw_socket.py
    - backend/tests/test_container_raw_socket.py
    - backend/tests/test_container_raw_socket_helpers.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-40-SUMMARY.md
  modified: []
decisions:
  - "Sendeziel der drei adressierten Wege: der IPv4-Socket der reinen Familie, sonst der mit oberen Bits, sonst ein AF_UNIX-Datagrammsocket, sonst -1. So bleibt jeder Sendeweg nach dem Fix einzeln messbar, obwohl dann kein IPv4-Socket mehr entsteht (seccomp antwortet vor der Prüfung des Deskriptors)."
  - "Der Weg send im AF_UNIX-Abschnitt ist die glibc-Funktion send(), sendto_no_address der Roh-Syscall mit Adresse 0: beide sind auf amd64 und arm64 derselbe Syscall, gemessen werden sie trotzdem getrennt, damit der Unterschied zwischen Bibliothek und Kernel sichtbar bleibt."
  - "Task 2 wird erst nach dem Beleg-Lauf gebaut (Vorgabe der Hauptsitzung: an jedem Punkt, der einen Push braucht, stoppen)."
metrics:
  duration: "ca. 35 min"
  completed: "2026-12-15 (Task 1)"
  tasks_done: 1
  tasks_total: 3
---

# Phase 2 Plan 40: Lücke L-02-19 (Rohsocket und UDP ohne connect) Summary

Stand: Checkpoint vor Freigabe 1. Die Lücke ist messbar gemacht: eine Probe legt per Roh-Syscall je Familie einen Socket mit und ohne gesetzte obere Bits an, adressiert ein UDP-Datagramm an einen Kanarienserver auf 127.0.0.1 (sendto, sendmsg, sendmmsg) und misst die AF_UNIX-Sendewege; das Messmodul hält den Zustand vor dem Fix für alle sechs Profile fest.

## Erledigte Tasks

| Task | Name | Commits | Dateien |
| ---- | ---- | ------- | ------- |
| 1 | Lücke messbar machen und vor dem Fix belegen | 0b04e79 (RED), 2d4ae90 (GREEN) | tests/probes/raw_socket.py, tests/test_container_raw_socket.py, tests/test_container_raw_socket_helpers.py |

## Offen

| Task | Name | Status |
| ---- | ---- | ------ |
| 2 | Fix im Filter, Messung nach dem Fix, Einordnung aller Argumentvergleiche | nicht begonnen, wartet auf den Beleg-Lauf |
| 3 | Zwei Freigaben, Auswertung, AR-02-19 | checkpoint:decision, Owner |

## Lokaler Vorlauf (kein CI-Beleg)

Damit der Beleg-Lauf nicht an der Probe selbst scheitert, lief das Messmodul lokal im vorhandenen Diagnose-Image `pii-sandbox:diag0241` (Docker Desktop, amd64, `--network none`, uid 10001, neue Dateien hineingemountet): 13 von 13 Tests grün. Werte in jedem der sechs Profile:

- `inet_plain`, `inet6_plain`, `packet_plain`, `netlink_plain`: EACCES (der Filter ist geladen)
- `inet_upper` ok (fd 3), `inet6_upper` ok, `netlink_upper` ok, `packet_upper` EPERM (keine CAP_NET_RAW)
- `send_target=inet_upper`, sendto, sendmsg und sendmmsg je ok mit 64 Bytes
- Kanarienserver: 3 Datagramme, 192 Bytes
- AF_UNIX: socket, socketpair, send, sendto ohne Adresse und sendmsg ok, 192 Bytes beim Gegenüber angekommen

Was dieser Vorlauf nicht beweist: er lief auf dem Kernel von Docker Desktop und mit dem Paketstand des Diagnose-Images, nicht auf den beiden CI-Runnern; arm64 ist ungemessen. Beweiskraft hat erst der Beleg-Lauf aus sandbox.yml. Gegenprobe ohne Filter (gleiche Probe, ungesperrt, root): alle Familien ok, 3 Datagramme und 192 Bytes, die Probe selbst misst also richtig.

## Deviations from Plan

### Ablauf

**1. Task 2 nicht in diesem Durchgang gebaut**
- **Grund:** Vorgabe der Hauptsitzung, an jedem Punkt zu stoppen, der einen Push oder CI-Lauf braucht. Der Plan verlangt den Beleg-Lauf auf dem Stand nach Task 1 mit unverändertem Filter; Task 2 ersetzt die beiden Ist-Zustand-Tests.
- **Folge:** Fortsetzung nach Freigabe 1 und Auswertung des Laufs mit Task 2.

### Auto-fixed Issues

**1. [Rule 3 - Blocking] ruff RUF001 auf Vollbreiten-Ziffern im Argumenttest**
- **Gefunden in:** Task 1
- **Fix:** der Fall "６４" (der isdigit() besteht, aber nicht ASCII ist) steht jetzt als Escape `"６４"` im Test; der Fall bleibt erhalten.
- **Commit:** 2d4ae90

## TDD Gate Compliance

Task 1: RED 0b04e79 (Sammelfehler, Modul fehlte), GREEN 2d4ae90 (Typ `test`, weil Task 1 nur Testcode baut: Probe und Messmodul). Task 2 steht noch aus.

## Threat Flags

Keine neue Angriffsfläche: Probe und Kanarienserver sind Testcode, der Kanarienserver bindet nur 127.0.0.1 im Testprozess.

## Known Stubs

Keine.

## Push-Frage (Freigabe 1, Beleg-Lauf)

Code-Stand des Beleg-Laufs: 2d4ae90 (Filter unverändert). Zu pushen ist HEAD nach dem Doku-Commit dieses SUMMARY und von STATE, über `git push origin HEAD:phase-02`; mit dabei sind die beiden ungepushten Doku-Commits von 02-38 (ab62570, 868f3e6). Prüfausgaben: Autor aller ungepushten Commits street1983nk <k.cherif@outlook.de>, keine Session- oder closes-Zeilen, ruff, ruff format, pyright und vulture lokal grün.

Erwartung im Lauf: sandbox.yml grün auf amd64 und arm64, in jedem Profil mindestens eine Familie mit oberen Bits ok und der Kanarienserver zählt die angekündigten Datagramme (lokal 3 und 192 Bytes).

Antwortformat: "push <SHA> beleg" oder "warten".
