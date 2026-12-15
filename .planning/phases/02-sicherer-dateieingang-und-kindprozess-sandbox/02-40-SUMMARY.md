---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 40
status: complete
status_detail: "Beleg-Lauf 49590870030 auf fe88d9b ('push fe88d9b beleg') und Fix-Lauf 49612823819 auf f3a5ff4 ('push f3a5ff4 fix') grün auf amd64 und arm64. Lücke vor dem Fix belegt, nach dem Fix geschlossen, Positivkontrolle offen, beide Produkttore grün. Die sendmsg-Frage stellte sich nicht. AR-02-19 liegt als Vorlage in dieser SUMMARY; der Eintrag in 02-ACCEPTED-RISKS.md und die Annahme sind Owner-Sache."
subsystem: sandbox, ci-measurement, test-infrastructure
tags: [gap-closure, L-02-19, AR-02-19, T-02-67, T-02-68, T-02-69, seccomp, udp, raw-syscall]
requires: [02-27]
provides:
  [
    Probe raw_socket.py (socket je Familie mit und ohne obere Bits, sendto/sendmsg/sendmmsg an einen UDP-Kanarienserver, AF_UNIX-Sendewege),
    maskierter Familienvergleich und Sperre der adressierten Sendewege im seccomp-Filter,
    Einordnungstest masked_or_fail_closed über alle Argumentvergleiche,
    Messwert l_02_19_measure mit before (Lauf 49590870030) und after (Lauf 49612823819),
    Vorlage AR-02-19,
  ]
affects:
  [
    backend/src/pii_redaction_backend/sandbox/seccomp.py,
    backend/tests/test_seccomp.py,
    backend/tests/probes/raw_socket.py,
    backend/tests/test_container_raw_socket.py,
    backend/tests/test_container_raw_socket_helpers.py,
    02-MEASUREMENTS.json,
    AR-02-19,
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
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-40-raw-socket.log
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-40-SUMMARY.md
  modified:
    - backend/src/pii_redaction_backend/sandbox/seccomp.py
    - backend/tests/test_seccomp.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
decisions:
  - "seccomp vergleicht die Socket-Familie maskiert (SCMP_CMP_MASKED_EQ, Maske 0xFFFFFFFF), weil der Kernel sie als int liest; sendto mit Zieladresse ungleich 0, sendmsg und sendmmsg antworten EACCES (L-02-19, Läufe 49590870030 und 49612823819)."
  - "Belegung des maskierten Vergleichs datum_a = Maske, datum_b = Wert, gemessen: die vertauschte Belegung besteht die Familien 2, 10 und 16 ebenfalls, verweigert aber Familie 3 mit; der echte Filtertest prüft deshalb Familie 3."
  - "Die Sendesperre hängt nicht am Signalfenster: sie gilt in jedem Profil und auch bei pgid < 1 (_add_send_rules nach dem Fenster)."
  - "Die sendmsg-Sperre bleibt: beide Produkttore liefen im Fix-Lauf grün, der Rückfall aus Task 2 war nicht nötig."
metrics:
  duration: "ca. 3 h 10 min (mit Wartezeit auf zwei CI-Läufe)"
  completed: "2026-12-15"
  tasks_done: 3
  tasks_total: 3
---

# Phase 2 Plan 40: Lücke L-02-19 (Rohsocket und UDP ohne connect) Summary

Der seccomp-Filter ließ zwei vorbestehende Wege offen, gemessen vor dem Fix auf beiden Architekturen in allen sechs Profilen. Erstens lieferte `socket()` mit gesetzten oberen Bits im Familienregister IPv4-, IPv6- und Netlink-Sockets. Zweitens erreichten sendto, sendmsg und sendmmsg den Kanarienserver mit 3 Datagrammen und 192 Bytes je Profil. Nach dem Fix vergleicht der Filter die Familie maskiert und sperrt die drei adressierten Sendewege. Gemessen: EACCES für alles, 0 Datagramme, die Positivkontrolle ohne seccomp offen, beide Produkttore grün.

## Tasks

| Task | Name | Commits | Dateien |
| ---- | ---- | ------- | ------- |
| 1 | Lücke messbar machen und vor dem Fix belegen | 0b04e79 (RED), 2d4ae90 (GREEN) | tests/probes/raw_socket.py, tests/test_container_raw_socket.py, tests/test_container_raw_socket_helpers.py |
| 2 | Fix im Filter, Messung nach dem Fix, Einordnung aller Argumentvergleiche | e166317 (RED), 5c5b124 (GREEN), 018b90a (Messmodul) | sandbox/seccomp.py, tests/test_seccomp.py, tests/test_container_raw_socket.py |
| 3 | Zwei Freigaben, beide Läufe auswerten, AR-02-19 | c91cb2d (before), 758c630 (after und Protokoll) | 02-MEASUREMENTS.json, raw/02-40-raw-socket.log; AR-02-19 als Vorlage unten |

Doku-Commits am Rand: 7b1a86f, fe88d9b, c7250f3, f3a5ff4 (Checkpoints).

## Freigaben

| Freigabe | Owner-Wortlaut | SHA | Lauf | Ergebnis |
| -------- | -------------- | --- | ---- | -------- |
| 1, Beleg-Lauf | "push fe88d9b beleg" | fe88d9b (Code 2d4ae90) | 49590870030 | success amd64 und arm64 |
| 2, Fix-Lauf | "push f3a5ff4 fix" | f3a5ff4 (Code 018b90a) | 49612823819 | success amd64 und arm64; dazu Python gates 49612823735 und Security scans 49612823826 success |

Python gates auf f3a5ff4: 2453 bestanden, 6 übersprungen. Übersprungen ist in test_seccomp.py nur der Fall "this is the probe off Linux". Der echte Filtertest mit Familie 3 lief also auf Linux. "Deploy through HaRP" (49612823703) lief beim Abschluss noch und gehört nicht zu diesem Plan.

## Messwerte (l_02_19_measure in 02-MEASUREMENTS.json)

Vor dem Fix (fe88d9b), amd64 und arm64 gleich, in allen sechs Profilen:

| Messgröße | Wert |
| --- | --- |
| reine Familien inet, inet6, packet, netlink | EACCES |
| mit oberen Bits: inet, inet6, netlink | ok (Deskriptor) |
| mit oberen Bits: packet | EPERM (keine CAP_NET_RAW) |
| sendto, sendmsg, sendmmsg über den IPv4-Socket mit oberen Bits | ok, je 64 Bytes |
| Kanarienserver | 3 Datagramme, 192 Bytes |
| AF_UNIX send, sendto ohne Adresse, sendmsg | ok, 192 Bytes beim Gegenüber |

Nach dem Fix (f3a5ff4), amd64 und arm64 gleich:

| Messgröße | Wert |
| --- | --- |
| alle 8 Familienvarianten | EACCES, in allen sechs Profilen |
| sendto, sendmsg, sendmmsg (Ziel: AF_UNIX-Ersatzsocket, kein IPv4-Socket mehr) | EACCES |
| Kanarienserver | 0 Datagramme, 0 Bytes (vorher und nachher je [0, 0]) |
| AF_UNIX | socket, socketpair, send und sendto ohne Adresse ok; sendmsg EACCES; 128 Bytes beim Gegenüber |
| Positivkontrolle ohne seccomp (layers landlock, soffice) | Exit 0, inet und inet mit oberen Bits ok, alle drei Wege ok, 3 Datagramme, 192 Bytes |
| Produkttor soffice | sh-1.docx, result review, soffice pdf, 9 Seiten, 0 Reste, 0 Zombies, Herzschlag 7 bzw. 6 ms |
| Produkttor detect | ok, Exit 0, 0 Zombies, 16,5 s (amd64) und 14,5 s (arm64); events=socket.__new__ wie in jedem früheren detect-Lauf (Zeilen 81, 102, 410 der Messdatei) |
| masked_audit | 10 Vergleiche, alle holds=true: socket/0, fcntl/1 und fcntl64/1 maskiert; kill, tkill, tgkill, rt_sigqueueinfo, rt_tgsigqueueinfo, prlimit64 je Argument 0 und sendto/4 fail closed |

02-MEASUREMENTS.json ist nur angehängt worden: before mit 1683 Zeilen, after mit 1971 Zeilen, 0 entfernt. Die 14 Altschlüssel sind byteweise gleich; geprüft per Präfixvergleich gegen die Kopie vor dem Eintrag und per Vergleich der geparsten Werte. Das Protokoll raw/02-40-raw-socket.log enthält 75 AR-MEASURE-Zeilen beider Läufe. Negativ-grep auf den Kanarientext: 0 Treffer in beiden Laufprotokollen.

Was die Messwerte nicht beweisen: einen Weg aus dem Container hinaus. Der Kanarienserver liegt auf dem Loopback desselben Netz-Namensraums, und beide Läufe haben `--network none`. Ebenso wenig decken sie Sendeschnittstellen ab, die ein späterer Kernel hinzufügt.

## Die sendmsg-Frage (Task 3)

Sie stellte sich nicht. Beide Produkttore liefen unter der sendmsg-Sperre grün auf beiden Architekturen. Der Rückfall "sendmsg aus SEND_SYSCALLS" war nicht nötig, die Sperre bleibt.

## Vorlage AR-02-19 (für 02-ACCEPTED-RISKS.md, Annahme durch den Owner)

**Titel:** Familienvergleich auf dem vollen Register und UDP ohne connect (vorbestehender Befund)

- **Threat-ID(s):** T-02-67, T-02-68, T-02-69
- **Herkunft:** vorbestehend. Der Befund steckt im ausgelieferten Filter seit Plan 02-04 und ist nicht in dieser Lückenrunde entstanden. Gefunden beim Lesen des Filters am 11.12.2026, als eigener Plan dieser Runde freigegeben (Owner 11.12.2026: "Eigener Plan in dieser Runde").
- **Befund:** `socket()` wurde je Familie mit einem Gleichheitsvergleich auf das volle 64-Bit-Register verweigert, der Kernel liest die Familie aber als `int`; ein Roh-Syscall mit gesetzten oberen Bits bekam deshalb trotzdem einen Socket. `sendto`, `sendmsg` und `sendmmsg` standen in keiner Liste, und ein UDP-Socket braucht kein `connect()`, eine Zieladresse im Aufruf genügt.
- **Messwert vor dem Fix:** Lauf 49590870030, SHA fe88d9b, amd64 und arm64, alle sechs Profile: inet, inet6 und netlink mit oberen Bits ok, packet EPERM; sendto, sendmsg und sendmmsg je 64 Bytes, Kanarienserver 3 Datagramme und 192 Bytes je Profil.
- **Messwert nach dem Fix:** Lauf 49612823819, SHA f3a5ff4, amd64 und arm64, alle sechs Profile: EACCES für alle acht Familienvarianten und alle drei Sendewege, Kanarienserver 0 Datagramme und 0 Bytes. Positivkontrolle ohne seccomp offen (3 Datagramme, 192 Bytes). Produkttore soffice (review, 9 Seiten) und detect (ok) grün, 0 Reste, 0 Zombies. Einordnung: 10 von 10 Argumentvergleichen halten.
- **Belege (Tests):** `backend/tests/test_container_raw_socket.py` (alle Tests), `backend/tests/test_seccomp.py` `test_the_real_filter_refuses_the_families_with_upper_bits_and_the_addressed_sends`, `test_every_argument_comparison_is_masked_or_fail_closed`, `test_negative_the_audit_catches_an_eq_on_the_family_and_an_unclassified_rule`, `test_sendto_is_refused_only_with_a_destination`, `test_sendmsg_and_sendmmsg_are_refused_without_any_condition`.
- **Wirksame Gegenmaßnahmen:**
  - maskierter Familienvergleich (Maske 0xFFFFFFFF)
  - Sperre von sendto mit Adresse, sendmsg und sendmmsg (EACCES)
  - connect() in jedem Profil gesperrt
  - Landlock ab ABI 4 für TCP
  - Audit-Hook auf Python-Ebene (`offline.py`, `socket.sendto` in `NETWORK_EVENTS`)
  - `--network none` im Netzbeweis
- **Restwirkung:**
  1. write oder sendto ohne Adresse auf einem geerbten Socket-Deskriptor bliebe nutzbar. Heute erbt kein Kind einen Socket: `workers/child.py` `_run_child` gibt stdin und stdout als DEVNULL und stderr als DEVNULL oder PIPE weiter, subprocess schließt alles Weitere.
  2. AF_UNIX-sendmsg ist für Kinder gesperrt: kein Kind kann Deskriptoren senden. Gemessen ist das in `l_02_19_unix_send_after`; send und sendto ohne Adresse bleiben offen.
  3. Die Einordnung der Argumentvergleiche gilt nur für die heute vorhandenen Regeln; der Test hält sie fest und scheitert an jeder neuen, nicht eingeordneten Bedingung.
- **Bedingung für Neubewertung:** ein Kind, das Deskriptoren über AF_UNIX senden muss; eine neue Regel mit Argumentbedingung; ein Kernel, der eine weitere Sendeschnittstelle anbietet; jedes Kind, das einen Socket-Deskriptor erbt.
- **Zur Nummer:** AR-02-19 passt zur Lücke L-02-19. AR-02-18 bleibt frei, weil L-02-18 ohne eigene AR aus Task 3 von 02-25 entstand.

Die Einträge in der Übersichtstabelle am Anfang und in der Lückentabelle am Ende von 02-ACCEPTED-RISKS.md folgen mit dem Owner-Entscheid. Die Hauptsitzung hat diesen Plan mit der Vorgabe "AR-02-19 als Vorlage ins SUMMARY" fortgesetzt; der Plan selbst sah den direkten Eintrag vor (siehe Deviations).

## Deviations from Plan

### Ablauf

**1. Task 2 erst nach Freigabe 1 und dem grünen Beleg-Lauf committet**
- Vorgabe der Hauptsitzung: an jedem Punkt stoppen, der einen Push braucht. Der Docstring von seccomp.py nennt den Beleg-Lauf, deshalb wurde committet, als dieser Lauf grün war.

**2. AR-02-19 als Vorlage in dieser SUMMARY statt direkt in 02-ACCEPTED-RISKS.md**
- Vorgabe der Hauptsitzung nach Freigabe 2. Die Annahme ist Owner-Sache; das `grep "vorbestehend"`-Kriterium des Plans für 02-ACCEPTED-RISKS.md ist damit noch offen, bis der Eintrag kommt.

### Auto-fixed Issues

**1. [Rule 3 - Blocking] ruff RUF001 auf Vollbreiten-Ziffern im Argumenttest**
- Der Fall steht als Escape `"６４"` im Test. Commit 2d4ae90.

**2. [Rule 1 - Bug im Test] der echte Filtertest unterschied die Belegung von Maske und Wert nicht**
- **Gefunden in:** Task 2, Gegenprobe mit vertauschter Belegung im lokalen Container.
- **Issue:** Mit Maske 2 und Wert 0xFFFFFFFF verweigert der Filter 2, 10 und 16 trotzdem. Der RED-Test wäre auch mit der falschen Belegung grün geworden.
- **Fix:** zwei neue Fälle. Familie 3 (Bit 1 gesetzt, nicht gesperrt): nach dem Filter muss der Kernel dieselbe Antwort geben wie davor. AF_UNIX mit oberen Bits: muss erlaubt bleiben. Danach fällt die vertauschte Belegung durch.
- **Commit:** 5c5b124

**3. [Rule 1] zwei bestehende Erwartungen in test_seccomp.py angepasst**
- Beim maskierten Vergleich steht die Familie in datum_b, und die drei Senderegeln gelten auch ohne Signalfenster. Commit e166317.

### Berichtigung

Im Checkpoint-Bericht vor Freigabe 2 stand für den lokalen Audit "11 Zeilen". Richtig sind 10 Vergleiche, lokal wie in CI.

## TDD Gate Compliance

- Task 1: RED 0b04e79, GREEN 2d4ae90 (Typ `test`, weil Task 1 nur Testcode ist).
- Task 2: RED e166317 (Sammelfehler, ARG_MASK_32 fehlte), GREEN 5c5b124 (`fix`), danach 018b90a (Messmodul).

## Threat Flags

Keine neue Angriffsfläche. Der Filter wird nur enger, und der Kanarienserver ist Testcode, der nur 127.0.0.1 bindet.

## Known Stubs

Keine.

## Self-Check: PASSED

Dateien vorhanden: raw_socket.py, test_container_raw_socket.py, test_container_raw_socket_helpers.py, raw/02-40-raw-socket.log. Commits vorhanden: 0b04e79, 2d4ae90, e166317, 5c5b124, 018b90a, c91cb2d, 758c630, 7ba7e0f. Autor aller ungepushten Commits street1983nk <k.cherif@outlook.de>, keine Session- oder closes-Zeilen.
