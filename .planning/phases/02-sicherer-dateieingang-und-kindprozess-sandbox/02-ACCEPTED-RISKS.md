# Phase 2: Accepted Risks (Vorlagen)

Stand: 11.12.2026, Plan 02-25 Task 2 (Entscheide des Owners eingetragen; Vorlagen aus Task 1 vom 29.11.2026). Format nach 01-SECURITY.md (Abschnitt "Accepted Risks Log"), je Restrisiko ein Abschnitt, vom Owner EINZELN zu entscheiden (D-02-05, D-02-11, T-02-26). Offene Entscheide blockieren den Phasenabschluss.

Messquelle, wenn nicht anders genannt: `02-MEASUREMENTS.json` aus dem Lauf "Sandbox and network proof" 46253756805 (https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/46253756805), SHA 201b483d26c7923cb5ffab7b2cdae8560a4a98c2, amd64 und arm64; Zusammenfassung in `02-24-SUMMARY.md`. Wo kein Messwert vorliegt, steht "Messwert: fehlt, Nachweis nötig".

Übersicht:

| AR | Titel | Threat-IDs | Status der Vorlage |
|----|-------|------------|--------------------|
| AR-02-01 | Kein RLIMIT_NPROC | T-02-05 | entschieden 11.12. |
| AR-02-02 | Host ohne seccomp oder Landlock | T-02-26, T-02-04 | entschieden 11.12. |
| AR-02-03 | Landlock-ABI unter 6 | T-02-04, T-02-05, T-02-26 | entschieden 11.12. |
| AR-02-04 | Audit-Hook nur auf Python-Ebene | T-02-44, T-02-04 | entschieden 11.12. |
| AR-02-05 | frpc-Umgebung nur durch Landlock geschützt | T-02-02 | entfällt, zur Kenntnis 11.12. |
| AR-02-06 | LibreOffice-Profil nicht getrennt belegbar | T-02-51 | entfällt, zur Kenntnis 11.12. |
| AR-02-07 | Besitzerschutz entfällt in der Ausgabe | T-02-27 | entschieden 11.12. |
| AR-02-08 | /frpc.toml für nicht eingesperrte Prozesse derselben uid lesbar | T-02-02 | entschieden 11.12. |
| AR-02-09 | Jail-Schicht verfügbar, aber nicht ladbar (Exit 71) | T-02-26, T-02-07 | entschieden 11.12. |
| AR-02-10 | Nicht-Raster-Bildträger nur durch RLIMIT_AS begrenzt | T-02-05 | entschieden 11.12., Bomben belegt und Restwirkungen angenommen 16.12. (02-34) |
| AR-02-11 | DOCX, die LibreOffice nicht in 125 CPU-Sekunden wandelt | T-02-05 | entschieden 11.12. |
| AR-02-12 | Erkennungskind ohne RLIMIT_AS, Wanduhr 1800 s | T-02-05 | entschieden 11.12., Deckel und Wanduhr 14.12., oom_score_adj geschlossen 15.12. (02-41) |
| AR-02-13 | OCR-Profil ohne echten Tesseract-Lauf | T-02-04, T-02-05 | entschieden 11.12. |
| AR-02-14 | LibreOffice ungepinnt, Produkttor in docker.yml unbelegt | T-02-51 | entschieden 11.12., Tor belegt 15.12. (02-36) |
| AR-02-15 | Kanarienwerte in CI-Logs | T-02-46 | entschieden 11.12. |
| AR-02-16 | Langsamere Tensorarbeit im Jail (cpuinfo ohne /sys) | keine im Register | entschieden 11.12. |
| AR-02-17 | render_timeout statt render_failed bei Speicherabbruch mit mehreren Kernen | T-02-05 | entschieden 11.12., Ecke belegt und Weg A 15.12. (02-38) |
| AR-02-19 | Familienvergleich auf dem vollen Register und UDP ohne connect (vorbestehend) | T-02-67, T-02-68, T-02-69 | entschieden 15.12., Fix belegt (02-40); AR-02-18 bleibt frei |

---

## AR-02-01

**Titel:** Kein RLIMIT_NPROC, Gabelflut nur über Gruppen-Kill und Zeitdeckel begrenzt

- **Threat-ID(s):** T-02-05 (Denial of Service, Gabelflut ohne RLIMIT_NPROC; Disposition accept in 02-25-PLAN.md)
- **Befund:** Kein Profil setzt RLIMIT_NPROC. Der Kernel zählt diese Grenze für die reale uid über den ganzen Host; Findling, Audio & Video Search und diese App laufen alle als uid 10001, eine Grenze für ein Kind ließe Kinder der anderen Apps zufällig scheitern (`backend/src/pii_redaction_backend/sandbox/jail.py:27-30`). Eine Gabelflut eines übernommenen Kinds endet erst am Gruppen-Kill nach der Wanduhr: 60 s (render, precheck, sanitize), 120 s (soffice, ocr), 1800 s (detect) laut `sandbox/profiles.py:133-165`.
- **Messwert:** Gruppen-Kill belegt: `JAIL-ZOMBIES n=0` auf amd64 und arm64, `lo_network_a` bis `d` je 0 Zombies, `soffice_cap_probe` 0 Zombies und keine Reste. Gabelflut gemessen in Lauf 46288391893 (SHA 794f015, Quick 261129-ocx, `02-MEASUREMENTS.json` Schlüssel `ar_measure_794f015`, `ar_02_01`): je 1000 Kinder in detect und soffice, alle gegabelt (`forked=1000`, kein fork-Fehler), Spitze der Gruppe 1001 Prozesse, nach dem Gruppen-Kill an der Testwanduhr von 20 s 0 Reste und 0 Zombies, Dauer bis zum Ende 20149 bis 20187 ms, Herzschlag des Servers während der Flut 5 bis 11 ms (amd64 detect 10, soffice 5; arm64 detect 11, soffice 7). Befund setsid: Kinder, die vor dem Schlafen `setsid()` riefen, überlebten den Gruppen-Kill, `escaped=3` von 3 in detect und soffice auf amd64 und arm64; beendet hat sie nur der Test (`ended_by_test=3`). Behoben durch Quick 261129-rgg: der seccomp-Filter jedes Profils verweigert `setsid()` und `setpgid()` mit EPERM; die eigene Sitzung des Kinds entsteht vorher (`start_new_session` in `workers/child.py`, `setsid()` im gegabelten Kind vor dem Start des Jail-Programms, das Jail selbst ruft keines von beiden). Nachweis im CI erbracht am 11.12.2026 (Lauf 48768717475 'Sandbox and network proof', SHA f34a52d, beide Architekturen): `AR-MEASURE ar=AR-02-01 variant=setsid profile=detect` und `profile=soffice` melden je `children=3 escaped=0 ended_by_test=0 left=0 zombies=0 setsid_errno=EPERM setpgid_errno=EPERM`; der Gruppen-Kill räumt weiterhin vollständig (`JAIL-ZOMBIES` n=0 nach corpus, gate, group-kill und soffice). Damit ist der setsid-Ausbruch geschlossen und gemessen.
- **Belege (Tests):** `backend/tests/test_jail.py:194` `test_no_profile_ever_sets_the_process_count`, `backend/tests/test_jail_profiles.py:153`, `backend/tests/test_jail_container.py:362` `test_a_hanging_soffice_child_and_its_grandchild_leave_nothing`, `backend/tests/test_container_ar_risks.py` `test_ar_02_01_a_fork_flood_in_the_jail_ends_at_the_group_kill` und `test_ar_02_01_children_cannot_leave_the_group_and_end_with_it` (Quick 261129-rgg, vorher `..._children_that_leave_the_group_are_measured_and_ended`), `backend/tests/test_seccomp.py` `test_the_filter_refuses_leaving_the_process_group_with_eperm` und `test_the_real_filter_keeps_a_child_in_its_group` (Positivkontrolle vor dem Filter), `backend/tests/test_jail.py` `test_the_filter_of_every_profile_keeps_the_child_in_its_group` und `test_the_jail_itself_never_changes_its_session_or_group`, `backend/tests/test_child.py` `test_the_session_of_a_child_is_made_before_the_jail_starts`.
- **Wirksame Gegenmaßnahmen:** eigene Prozessgruppe je Kind mit `killpg(SIGKILL)` und `waitpid(-pgid)` (`sandbox/reaper.py:33`), seccomp-Sperre von `setsid()` und `setpgid()` mit EPERM in jedem Profil, damit kein Nachfahre die Gruppe verlässt (`sandbox/seccomp.py` `DENIED_GROUP_SYSCALLS`, Quick 261129-rgg), Server als Subreaper (`main.py:89`), RLIMIT_CPU = Wanduhr + Rand je Prozess, RLIMIT_AS je Prozess (außer detect), ein Auftrag zur Zeit, RAM-Wächter vor dem Start.
- **Restwirkung:** Während der Wanduhr kann ein übernommenes Kind die PID- und Speicherressourcen der uid 10001 erschöpfen; auf einem gemeinsamen Host sind dann auch andere Apps derselben uid betroffen. Im detect-Kind bis zu 30 Minuten. Kein Datenabfluss. Auf einem Host ohne seccomp (AR-02-02) kann ein Kind die Gruppe weiterhin mit `setsid()` verlassen und den Gruppen-Kill überleben.
- **Bedingung für Neubewertung:** eigene uid je App oder ein pids-Limit der cgroup, das AppAPI/HaRP setzt; Messung einer Gabelflut im Container; Verlängerung einer Wanduhr.
- **Owner-Entscheid 11.12.2026: nachbessern.** Wortlaut des Owners: "Nachbessern". Lückenpunkt L-02-01, Richtung am 11.12.2026 entschieden (Owner: "Waechter im Elternprozess"): Wächter im Elternprozess, der die Größe der Prozessgruppe während der Wanduhr beobachtet und bei Überschreitung einer Schwelle sofort den Gruppen-Kill auslöst, statt die Wanduhr abzuwarten (verkürzt das Fenster im detect-Kind von 1800 s auf Sekunden); dazu eine Anfrage an AppAPI/HaRP nach einer eigenen uid je App oder einem pids-Limit der cgroup.

- **Nachtrag 2026-12-12 (Plan 02-26, Wächter im Elternprozess gebaut und gemessen):** Lauf 48994039492 ('Sandbox and network proof', SHA cfd34d90, amd64 und arm64, Schlüssel `l_02_01_measure` in `02-MEASUREMENTS.json`).
  - Flut endet jetzt am Wächter statt an der Wanduhr: Gruppen-Kill 133 bis 317 ms nach dem Überschreiten der Schwelle (amd64 detect 243/271 ms bei Spitze 910, soffice 133/239 ms bei 981; arm64 detect 212/306 ms bei 739, soffice 211/317 ms bei 718; je kill_ms_log/kill_ms_sampler), vorher 20149 ms; reason=over_limit, left=0, zombies=0; Herzschlag während der Flut 7 bis 11 ms (Tor 50 ms). Das Fenster im detect-Kind sinkt damit von bis zu 1800 s auf unter eine Sekunde, sobald die Gruppe die Schwelle überschreitet.
  - Normalbetrieb löst nie aus: `l_02_01_product_watch` (echte Korpusdatei sh-1.docx, 9 Seiten, voller Produktweg, soffice nach PDF) endet als review mit watch=-, Gruppenspitze 5, at_peak 4.
  - Empfindlichkeitskontrolle feuert in derselben Messung: `l_02_01_sensitivity` (Schwelle 0 nur für soffice): watch=over_limit, result=failed, reason=render_failed, left=0, zombies=0, beide Architekturen.
  - Fail-closed bleibt belegt: eine nicht lesbare Zählung beendet die Gruppe (`test_a_count_that_cannot_be_read_ends_the_group_as_well`), eine Ausnahme der Wächteraufgabe wird nie stumm verschluckt (`test_an_exception_of_the_count_never_leaves_the_watch`).
  - Schwelle und Takt: GROUP_LIMIT 64 liegt 12-fach über der höchsten gemessenen Normalspitze 5 (soffice, Anforderung 8-fach; übrige Profile Spitze 1, ocr als Ein-Prozess-Probe bis L-02-13); eine Zählung kostet bei Flutgruppe 1001 je 3.052/3.557 ms (amd64/arm64, worst 4.448/4.214 ms), also 1.221/1.423 Prozent des Viertelsekundentakts.
  - Restwirkungen, die bleiben: (1) das Fenster von POLL_S plus einer Zählzeit, in dem eine Gruppe wachsen und PID-, Speicher- und FD-Ressourcen der uid 10001 belasten kann; (2) die Gabel-und-Ende-Kette bleibt für den Wächter unsichtbar, gemessen `l_02_01_churn_*`: 100000/99000 (amd64) bzw. 68000/69000 (arm64) Gabeln in 60 s Testwanduhr bei Gruppenspitze 2, Ende an der Wanduhr (end=timeout), 0 Reste, 0 Zombies, Herzschlag 9/7 ms; begrenzt von RLIMIT_CPU und Wanduhr; (3) ohne seccomp kann ein Kind die Gruppe weiter per setsid() verlassen (AR-02-02); der setsid-Teil MIT seccomp bleibt geschlossen (Lauf 48768717475).
  - NEU, Grenze 1 der Abtastung (12.12. belegt): eine Gruppe, die nur 150 bis 200 ms auf ihrer Spitze steht, wird vom 250-ms-Takt nicht zuverlässig gesehen (at_peak 3 auf amd64 gegen 4 auf arm64, Lauf 48971066288). Folge für Kontrollen: keine Schwelle darf an einem kurzen Spitzenwert hängen (Fix 888bfe4: Schwelle 0 statt peak-1; Fix cfd34d9: Profilfilter, Schwelle nur für das Kind, dessen Gruppe wächst).

---

## AR-02-02

**Titel:** Host ohne seccomp oder Landlock: Weiterbetrieb mit weicher Isolation und Admin-Hinweis

- **Threat-ID(s):** T-02-26 (geminderte Isolation bleibt unbemerkt), T-02-04 (Netzaufruf aus dem Kind)
- **Befund:** Bietet der Kernel eine Schicht nicht an (keine Landlock-ABI, kein libseccomp), überspringt das Jail sie und das Kind startet trotzdem (D-02-11, `sandbox/jail.py:32-36`). DOCX und ODT laufen dann weiter über LibreOffice. Ohne seccomp fehlt die Sperre von `socket(AF_INET/AF_INET6/AF_PACKET/AF_NETLINK)` und von `connect()`; ohne Landlock fehlen die Leseliste und die Schreibsperren.
- **Messwert:** Auf beiden CI-Runnern sind beide Schichten aktiv (`sandbox_seccomp=active`, `sandbox_landlock=active`, `sandbox_jail=ok`), der Fall "Schicht fehlt" kommt dort nicht vor. Teilbeleg für die weiche Isolation: `lo_network_b` (gehärtetes LibreOffice-Profil allein) 0 Verbindungen bei 6 Dokumenten mit externen Verweisen und Makro, 0 Zombies, beide Architekturen. Ein Lauf auf einem echten Host ohne seccomp oder ohne Landlock: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_jail.py:265` `test_without_seccomp_the_child_still_starts`, `:272` `test_without_landlock_the_child_still_starts`, `backend/tests/test_lo_network.py:540` `test_layer_b_hardened_profile_alone_makes_no_connection`, `backend/tests/test_jail_container.py:342` `test_status_shows_seccomp_and_landlock_active`; Admin-Hinweis `php/templates/admin.php:142-148` (seccomp- und Landlock-Zeile), `php/tests/Unit/AdminSettingsTest.php`.
- **Wirksame Gegenmaßnahmen:** geleerte Umgebung ohne APP_SECRET, eigene Prozessgruppe mit Gruppen-Kill, rlimits, Zeitdeckel, Bereiniger vor LibreOffice (Makros und externe Verweise entfernt), gehärtetes LibreOffice-Profil, Server nicht dumpable (`dumpable_server_environ=denied`), Probe und `/status`-Feld, Hinweis "Analyses run with reduced protection" im Admin-Bereich.
- **Restwirkung:** Ein übernommenes Kind kann auf einem solchen Host Netzverbindungen aufbauen (Ausleitung, SSRF) und alles lesen, was uid 10001 lesen darf. Der Admin sieht es, der Nutzer nicht.
- **Bedingung für Neubewertung:** Meldung eines Hosts ohne diese Schichten; Wunsch, in diesem Fall DOCX/ODT abzulehnen statt weiterzuarbeiten (fail closed); Messung auf einem Host ohne seccomp.
- **Owner-Entscheid 11.12.2026: nachbessern, fail closed.** Wortlaut des Owners: "Nachbessern: fail closed". Lückenpunkt L-02-02: fehlt seccomp oder Landlock, wird DOCX und ODT nicht mehr analysiert, sondern mit eigenem Grund abgelehnt; Admin-Hinweis bleibt, über den PDF-Weg entscheidet der Plan, Text in DE, EN und FR, Test mit Positivkontrolle auf einem Aufbau ohne die Schicht. Damit wird D-02-11 (Weiterbetrieb mit weicher Isolation) ersetzt.

---

## AR-02-03

**Titel:** Landlock-ABI unter 6: abstrakte Unix-Sockets und Signale nicht gesperrt

- **Threat-ID(s):** T-02-04 (Netz und Sockets), T-02-05 (Signal an Server oder frpc als Dienstausfall), T-02-26 (geminderte Isolation unbemerkt)
- **Befund:** Erst ab Landlock-ABI 6 sperrt der Regelsatz abstrakte Unix-Sockets und Signale an Prozesse außerhalb der Domäne (`sandbox/landlock.py:10-11`, `handled_access` `:128` setzt `scoped` erst ab ABI 6). Ab ABI 4 deckt Landlock TCP bind/connect ab, darunter nur seccomp. Verhalten auf Hosts mit ABI 1 bis 5: (a) Abstrakte Unix-Sockets: Landlock regelt sie nicht; `connect()` ist aber für alle sechs Profile per seccomp für jede Adressfamilie mit EACCES gesperrt (`profiles.py:133-165` `deny_connect=True`), solange seccomp aktiv ist. `bind()`/`listen()` auf einen abstrakten Namen bleibt möglich. (b) Signale: seccomp sperrt `kill()` nicht (Liste `sandbox/seccomp.py:51-60`), ein übernommenes Kind kann dann Prozesse derselben uid 10001 außerhalb seiner Gruppe signalisieren, also den Server (PID 1) und frpc. (c) Der Admin-Hinweis erscheint nicht: die Probe meldet Landlock bei jeder ABI > 0 als `active` (`sandbox/probe.py:85`), `php/lib/Service/ExAppService.php:157-173` `degradedLayers` wertet `landlockAbi` nicht aus, `admin.php` zeigt nur bei fehlender Schicht einen Hinweis.
- **Messwert:** gemessen ABI 8 auf beiden Runnern (`sandbox_landlock_abi=8`, `a2_landlock.abi=8`, amd64 und arm64), dort ist `scoped` gesetzt. `socket_connect` aller sechs Profile `refused EACCES`. Signale gemessen in Lauf 46288391893 (SHA 794f015, Quick 261129-ocx, `02-MEASUREMENTS.json` Schlüssel `ar_measure_794f015`, `ar_02_03`): aus dem Jail aller sechs Profile EPERM für Signal 0 an den Server (PID 1), Signal 0 an frpc und SIGTERM an einen eigenen Köder-Prozess, bei ABI 8 auf amd64 und arm64 (36 von 36 Messungen EPERM). Das Restrisiko gilt damit nur noch für Hosts mit ABI unter 6; ein Lauf auf so einem Kernel: Messwert: fehlt, Nachweis nötig. Der Admin-Hinweis für ABI unter 6 fehlt weiterhin (Teil C).
- **Belege (Tests):** `backend/tests/test_landlock.py:122-126` (scoped 0 bis ABI 5, beide Bits ab 6), `backend/tests/jail_layers.py:78` Variante `scope-off` (nur Diagnose), `backend/tests/test_jail.py:236` `test_connect_is_refused_exactly_where_the_owner_decided`, `backend/tests/test_container_ar_risks.py` `test_ar_02_03_a_jailed_child_signals_neither_the_server_nor_frpc` (Positivkontrollen: dieselben Signale ohne Jail und `kill(eigene pid, 0)` antworten ok).
- **Wirksame Gegenmaßnahmen:** seccomp `deny_connect` für alle Profile, seccomp-Sperre von `socket()` für Netzfamilien, `ptrace`, `process_vm_readv/writev`; Server nicht dumpable; Gruppen-Kill.
- **Restwirkung:** Auf Kerneln mit ABI unter 6 kann ein übernommenes Kind den Server oder frpc beenden (Dienstausfall bis zum Neustart des Containers), kein Datenabfluss bekannt. Ohne seccomp zusätzlich Verbindungen zu abstrakten Sockets. Ohne Hinweis für den Admin.
- **Bedingung für Neubewertung:** Containertest "Kind signalisiert Server" mit Positivkontrolle; Entscheid, ob ABI unter 6 im Admin-Bereich als geminderter Schutz erscheinen soll; seccomp-Regel für `kill`/`tgkill` außerhalb der eigenen Gruppe.
- **Owner-Entscheid 11.12.2026: nachbessern, seccomp-Regel für kill.** Wortlaut des Owners: "Nachbessern: seccomp-Regel für kill". Lückenpunkt L-02-03: kill, tgkill und pidfd_send_signal aus dem Jail heraus sperren, soweit sie Prozesse außerhalb der eigenen Gruppe treffen; Containertest mit Positivkontrolle, Messwert in 02-MEASUREMENTS.json. Teil C des Befunds ist am 11.12.2026 nachentschieden (Owner: "Hinweis dazu"): eine Landlock-ABI unter 6 zählt als geminderter Schutz, die Probe meldet die ABI, degradedLayers wertet sie aus, der Admin-Bereich zeigt eine eigene Zeile mit Text in DE, EN und FR, Test mit gesetzter ABI. Beides gehört in L-02-03.

- **Nachtrag 2026-12-13 (Plan 02-27, Signalfenster gebaut und gemessen, Teil a und Teil C erledigt):** Lauf 49099875903 ('Sandbox and network proof', SHA 05fe9bf, amd64 und arm64 beide grün, Schlüssel `l_02_03_measure` in `02-MEASUREMENTS.json`), dazu Lauf 49099875873 ('PHP gates', OK 371 Tests, 3230 Zusicherungen) für Teil C.
  - Der Befund ist um zwei Wege ohne Signalaufruf ergänzt, die bis zu diesem Plan weder gesperrt noch genannt waren und die Landlock auch bei ABI 8 nicht abdeckt: `prlimit64(pid, RLIMIT_CPU, neu, alt)` setzt die CPU-Grenze eines fremden Prozesses derselben uid, der dann an SIGXCPU oder SIGKILL endet (T-02-64), und `fcntl(fd, F_SETOWN, pid)` beziehungsweise `F_SETOWN_EX` richtet die SIGIO-Zustellung eines eigenen Deskriptors auf einen fremden Prozess, dessen Standardaktion das Prozessende ist (T-02-65). Dazu der pidfd-Weg (T-02-66) und `tkill`, das eine Thread-ID beliebiger Prozesse nimmt und ein Fenster, das nur `kill` kennt, vollständig umginge (T-02-63).
  - Gegenmaßnahme, gebaut: der seccomp-Filter jedes Profils verweigert mit EPERM `kill`, `tkill`, `tgkill`, `rt_sigqueueinfo` und `rt_tgsigqueueinfo`, sobald das erste Argument unter der eigenen Prozessgruppe oder über der pid-Obergrenze liegt (`SIGNAL_SYSCALLS`, `sandbox/seccomp.py`); `pidfd_send_signal`, `pidfd_open` und `pidfd_getfd` immer ohne Argumentbedingung (`DENIED_PIDFD_SYSCALLS`); `prlimit64` für jede pid außer 0 (`LIMIT_SYSCALLS`); `fcntl` mit F_SETOWN (8) und F_SETOWN_EX (15) über einen maskierten Vergleich auf Argument 1 (`OWNER_SYSCALLS`, Maske 0xFFFFFFFF). Das Jail baut den Filter in seinem eigenen Prozess kurz vor dem execv und kennt dort seine Prozessgruppe; `run_child` startet es mit `start_new_session`, seine pgid ist also seine pid.
  - Messwerte im Produkt-Jail aller sechs Profile, beide Architekturen, Landlock-ABI 8: aus dem Jail antworten `kill`, `tkill`, `prlimit64` (nur lesend, new_limit NULL) und `fcntl` F_SETOWN gegen Server (PID 1), frpc und einen eigenen Köder je EPERM, das sind 12 Wörter je Profil und Architektur, zusammen 144 von 144 EPERM (`l_02_03_signals_<profil>` und `l_02_03_limits_<profil>`). Die eigenen Wege bleiben offen: `kill(eigene pid, 0)`, `tkill(eigene tid, 0)`, `tgkill(eigene pid, eigene tid, 0)`, `prlimit64(0, ...)` und `fcntl` F_GETOWN je ok. Verweigert werden ebenfalls `kill(0, 0)`, `kill(-pgid, 0)`, `kill(-1, 0)`, `pidfd_open(eigene pid)` und `prlimit64(eigene pid, ...)`. Positivkontrolle je Messung: dieselben Ziele aus dem nicht eingesperrten Testprozess derselben uid antworten ok; der Köder lebte nach jeder Messung, Server und frpc antworteten danach weiter, der Herzschlag des Servers lag bei 6 bis 7 ms.
  - Wirkung für Kernel mit ABI unter 6, ersatzweise gemessen (ein Lauf auf einem solchen Kernel steht weiter aus): auf einem Aufbau ohne den Signalbereich von Landlock (`jail_layers.py variant scope-off`, Landlock-Regelsatz des Produkts ohne `scoped`) erreichen ohne den Filter alle vier Wege alle drei Ziele (`l_02_03_scope_off_plain`: 12 von 12 ok, amd64 und arm64), mit dem Filter antworten alle zwölf EPERM (`l_02_03_scope_off_seccomp`). Die Gegenprobe läuft damit über einen anderen Weg als die Umsetzung: ein Regelsatz des Kernels statt der Regelliste des Filters.
  - Voraussetzung der Messung belegt, nicht angenommen: in jeder Messung liegt die pid des Köders unter der gemessenen pgid des Jails (amd64 zum Beispiel Köder 201216 gegen pgid 201217, arm64 142227 gegen 142228), und das Fenster steht als Zahlen in `l_02_03_pid_window` (amd64 pgid 201321, Köder 201320, frpc 10, Obergrenze 4194304 = gelesener Wert von `/proc/sys/kernel/pid_max`; arm64 pgid 142324, Köder 142323, frpc 10, dieselbe Obergrenze). Ist die Voraussetzung verletzt, scheitert der Test mit dieser Meldung, statt ein EPERM als Beleg zu nehmen.
  - Produkttore offen: die soffice-Umwandlung einer echten Korpusdatei über den vollen Produktweg (`l_02_03_product_soffice`: sh-1.docx, 9 Seiten, result review, soffice=pdf, 0 Reste, 0 Zombies, 2806 ms auf amd64 und 2182 ms auf arm64) und die detect-Arbeit im Produkt-Jail (`l_02_03_product_detect`: result=ok, exit 0, 0 Zombies, 17248 ms auf amd64 und 13729 ms auf arm64) laufen unter dem neuen Filter unverändert durch. Kein Parser dieser App hängt also an einem der gesperrten Aufrufe.
  - Abweichung vom Plan, gemessen statt vermutet: `prlimit64` trägt **eine** Regel (Argument 0 ungleich 0) statt der geplanten Regel mit zwei Bedingungen (unter der pgid UND ungleich 0). libseccomp nimmt jedes Argument einer Regel nur einmal; die geplante Form antwortet EINVAL, und der Filter lädt dann gar nichts (am 13.12.2026 in einem Wegwerf-Container gegen libseccomp 2.5.4 gemessen). Die gewählte Form ist strenger als die geplante, weil auch die eigene pid verweigert wird; die Ausnahme bleibt genau pid 0, über die `setrlimit` und `getrlimit` des eigenen Prozesses laufen (hinter dem Filter gemessen: `getrlimit`, `setrlimit(RLIMIT_AS)`, `setrlimit(RLIMIT_CPU)` und `fork`+`execv` funktionieren weiter, das ist der Weg der Probe `as_cap.py`).
  - Teil C ist geschlossen: `degradedLayers` meldet `landlock_scope`, wenn Landlock aktiv ist und die gemeldete ABI unter 6 liegt (`MIN_SCOPE_ABI = 6` in `php/lib/Service/ExAppService.php`), der Admin-Bereich zeigt dafür ein eigenes Warnbanner (`data-sandbox="scope"` in `php/templates/admin.php`) mit einer Zeile und ihrer Abhilfe in DE, EN und FR im Gleichstand (Wortlaut am 13.12.2026 freigegeben, `02-TEXTS.md` Gruppe 6). PHPUnit-Fälle für ABI 1, 4 und 5 (je `landlock_scope`), ABI 6 und ABI 8 (je leer, Positivkontrolle), für die Reihenfolge der Wörter, für den gespeicherten Zustand und für das Banner samt Abhilfe; belegt im Lauf 49099875873. Ein fehlendes Landlock meldet weiter nur `landlock`, nie beides.
  - Restwirkung, auf das Benannte eingegrenzt und im Modul greppbar (vier Marker `RESIDUAL:` in `sandbox/seccomp.py`): (1) die Gruppenzugehörigkeit eines Ziels ist im Filter nicht entscheidbar, nur ein Zahlenfenster; (2) nach einem pid-Umlauf kann eine fremde pid im erlaubten Fenster liegen (T-02-58); (3) ein eigener Nachfahre mit einer pid unter der eigenen pgid verliert seine eigenen Signale, das ist fail closed und gewollt (T-02-57); (4) der Sammelaufruf `kill(0, ...)` an die eigene Gruppe wird ebenfalls verweigert; (5) die Seitenwege zum Prozessende sind nicht erschöpfend aufgezählt, gesperrt ist, was gelesen und gemessen wurde, und der Referenzlisten-Test in `test_seccomp.py` ist ein Driftwächter und kein Vollständigkeitsbeweis; (6) ohne seccomp bleibt alles beim bisherigen Befund (AR-02-02). Was NICHT mehr gilt: der Satz, dass ein übernommenes Kind auf Kerneln mit ABI unter 6 den Server oder frpc beenden kann, solange seccomp läuft.
  - Weiter ohne Messwert und ausdrücklich benannt: ein Lauf auf einem Kernel mit Landlock-ABI unter 6. Messwert: fehlt, Nachweis nötig. Die Wirkung ist ersatzweise über die Variante scope-off auf einem Runner mit ABI 8 gemessen (siehe oben), nicht auf einem echten alten Kernel.
  - Belege (Tests), neu: `backend/tests/test_container_signals.py` (elf Messungen, alle mit Positivkontrolle und belegter Messvoraussetzung), `backend/tests/test_seccomp.py` (Referenzlisten als Driftwächter, Regelprüfungen, echter Filter im gegabelten Kind mit Negativkontrolle, maskierter Vergleich gegen `syscall(SYS_fcntl, fd, 8 | (1 << 32), pid)`, Fälle von `pid_ceiling`), `backend/tests/test_trilingual.py` `test_the_landlock_scope_lines_name_no_signal_behaviour`, `php/tests/Unit/ExAppServiceTest.php` und `php/tests/Unit/AdminSettingsTest.php`.

---

## AR-02-04

**Titel:** Audit-Hook erfasst nur die Python-Ebene, C-Ebene über seccomp und --network none

- **Threat-ID(s):** T-02-44 (Audit-Hook im Server würde die Nextcloud-Verbindung brechen; Disposition accept in 02-10-PLAN.md), T-02-04
- **Befund:** Der Netz-Stolperdraht (`sys.addaudithook`) läuft nur in Kindern und Tests, nicht im Server, und sieht nur Aufrufe über Python (`socket.*`). Netzaufrufe aus C-Bibliotheken (LibreOffice, Tesseract, torch-Erweiterungen) sieht er nicht; dort wirken seccomp im Kind und `--network none` im Beweislauf.
- **Messwert:** `offline_positive_control` 2 net_events (`socket.getaddrinfo`, 531 ms amd64, 603 ms arm64); `offline_stack_jailed`, `offline_stack_jailed_raise`, `offline_stack_unjailed` je 0 net_events, Person und E-Mail gefunden. C-Ebene: `socket_connect` aller sechs Profile `refused EACCES`, `lo_network_a` und `lo_network_c` (seccomp allein) 0 Verbindungen, Positivkontrolle `lo_network_d` 3 Verbindungen (`odt_ext_image.odt`), Bridge-Schritt 0 Pakete auf docker0; beide Architekturen.
- **Belege (Tests):** `backend/tests/test_offline.py:106` `test_the_tripwire_stops_a_connect_to_localhost`, `:136`, `backend/tests/test_offline_container.py:163`, `backend/tests/test_offline_stack_probe.py:75`, `backend/tests/test_lo_network.py:529-591`, `backend/tests/test_container_soffice.py:1350` `test_each_profile_does_its_work_with_connect_denied`.
- **Wirksame Gegenmaßnahmen:** seccomp im Kind, Offline-Variablen (`offline.configure`), `--network none`-Beweis am Produktions-Image, Host-Mitschnitt im Bridge-Schritt.
- **Restwirkung:** Im Server selbst gibt es keinen Stolperdraht; ein Netzaufruf einer Bibliothek im Serverprozess fiele nur über den CI-Beweis auf, nicht im Betrieb. Im Kind ist ein C-Aufruf ohne seccomp (siehe AR-02-02) nicht erkennbar.
- **Bedingung für Neubewertung:** neue Bibliothek im Serverprozess; Ausfall von seccomp auf einem Zielhost.
- **Owner-Entscheid 11.12.2026: nachbessern.** Wortlaut des Owners: "Nachbessern". Lückenpunkt L-02-04, Richtung am 11.12.2026 entschieden (Owner: "Hook mit Ausnahme fuer nc.py"): ein Stolperdraht auch im Serverprozess, der genau die Verbindung zur bekannten Nextcloud-Adresse aus nc.py zulässt und jeden anderen Netzaufruf meldet (löst T-02-44, ohne die Verbindung zu brechen); zweite Möglichkeit ist ein eigener --network-none-Beweis für den Serverpfad.

---

## AR-02-05

**Titel:** frpc-Umgebung nur durch Landlock geschützt (falls A1 nicht hält)

- **Threat-ID(s):** T-02-02 (frpc-Umgebung mit APP_SECRET und HP_SHARED_KEY über `/proc/<frpc>/environ`)
- **Status: entfällt.** A1 hält: frpc bleibt 0711 (D-02-14), kein Rückfall auf 0755.
- **Messwert:** `a1_frpc_environ=denied` auf amd64 und arm64; zusätzlich im Jail `jail_reads_*.frpc_environ=denied` für alle sechs Profile, Kontrolle `control=read`.
- **Belege (Tests):** `backend/tests/test_jail_container.py:247` `test_a1_frpc_environ_is_only_measured`, `:270` `test_no_jailed_child_reads_a_secret`; `backend/Dockerfile:54` `install -m 0711 ... frpc`.
- **Restwirkung:** keine über AR-02-08 hinaus; zwei unabhängige Schichten (Modus 0711, Landlock-Leseliste) schützen die frpc-Umgebung.
- **Bedingung für Neubewertung:** `a1_frpc_environ` nicht mehr `denied` in einem späteren Lauf, Änderung an frpc-Installation, start.sh oder Basis-Image; dann wird diese Vorlage aktiv.
- **Owner-Entscheid 11.12.2026: zur Kenntnis genommen, entfällt.** Wortlaut des Owners: "Zur Kenntnis, entfällt". Die Vorlage bleibt mit Messwert stehen und wird wieder aktiv, sobald a1_frpc_environ in einem späteren Lauf nicht mehr denied meldet.

---

## AR-02-06

**Titel:** Schicht (b) LibreOffice-Profil nicht getrennt belegbar (falls eine Positivkontrolle not_triggered)

- **Threat-ID(s):** T-02-51 (Test kann Leck nicht sehen, falsch grün)
- **Status: entfällt.** Keine Positivkontrolle steht auf `not_triggered`.
- **Messwert:** `positive_control=triggered` (3 Verbindungen aus `odt_ext_image.odt`), `offline_positive_control` 2 net_events, `soffice_starts_control n=2` (Tor n>=2), `soffice_cap_probe.capped` render_failed bei 256 MiB, `jail_reads_*.control=read`, `unlink_risk` ohne Jail `ok`; amd64 und arm64. Schicht (b) allein: `lo_network_b` 0 Verbindungen bei derselben Positivkontrolle.
- **Belege (Tests):** `backend/tests/test_lo_network.py:540` (Schicht b), `:562` `test_layer_d_positive_control_is_measured`.
- **Restwirkung:** keine; Schicht (b) ist getrennt belegt.
- **Bedingung für Neubewertung:** eine Positivkontrolle meldet in einem späteren Lauf `not_triggered`; dann wird diese Vorlage aktiv.
- **Owner-Entscheid 11.12.2026: zur Kenntnis genommen, entfällt.** Wortlaut des Owners: "Zur Kenntnis, entfällt". Die Vorlage bleibt mit Messwert stehen und wird wieder aktiv, sobald eine Positivkontrolle in einem späteren Lauf not_triggered meldet.

---

## AR-02-07

**Titel:** Besitzerschutz der Quell-PDF entfällt in der Ausgabe (D-02-10)

- **Threat-ID(s):** T-02-27 (Besitzerschutz still verloren)
- **Befund:** Eine PDF nur mit Besitzerpasswort (öffnet ohne Passwort) wird angenommen; Druck-, Kopier- oder Änderungssperren der Quelle werden nicht in die geschwärzte Ausgabe übernommen. Nutzerpasswort-PDFs bleiben abgelehnt (JOB-05).
- **Messwert:** `corpus_jail`: `pdf_owner_only.pdf` -> `ok`, `pdf_user_password.pdf` -> `encrypted_pdf`, 47/47, 0 falsch, beide Architekturen.
- **Belege (Tests):** `backend/tests/test_precheck_worker.py:69` `test_owner_protection_is_set_only_for_the_owner_only_pdf`, `backend/tests/test_runner.py:582` `test_an_owner_protected_pdf_is_reported_with_the_review`; Protokolleintrag über `ownerProtectionDropped` im Ack `php/lib/Controller/QueueController.php:175,191`, `php/lib/Service/JobService.php:334-342`.
- **Wirksame Gegenmaßnahmen:** Protokolleintrag je Auftrag; Ausgabe ist ohnehin eine neue Datei neben dem Original, das Original bleibt unverändert.
- **Restwirkung:** Wer die Ausgabe herausgibt, gibt sie ohne die Sperren der Quelle heraus. Besitzerpasswörter sind kein Zugriffsschutz (jedes Werkzeug kann sie ignorieren); der Verlust steht im Protokoll, nicht in einem Hinweis an der Dateikarte.
- **Bedingung für Neubewertung:** Wunsch nach Hinweis an der Dateikarte; spätere Ausgabe mit eigenen Sperren.
- **Owner-Entscheid 11.12.2026: nachbessern, Hinweis an der Karte.** Wortlaut des Owners: "Nachbessern: Hinweis an der Karte". Lückenpunkt L-02-07: an der Prüfseite anzeigen, dass die Ausgabe die Druck-, Kopier- und Änderungssperren der Quelle nicht übernimmt; Text in DE, EN und FR nach 02-TEXTS.md, Playwright-Beleg an der Karte, der Protokolleintrag bleibt.

---

## AR-02-08

**Titel:** /frpc.toml ist für nicht eingesperrte Prozesse derselben uid lesbar

- **Threat-ID(s):** T-02-02
- **Befund:** start.sh bleibt byteweise unverändert (D-02-14) und schreibt `/frpc.toml`; die Datei gehört uid 10001 mit Modus 0600 (`backend/Dockerfile:107-111`). Nur Kinder sind eingesperrt; der Server, frpc und start.sh laufen als uid 10001 ohne Jail und können sie lesen. Gleiches gilt für den Server-Socket: ein nicht eingesperrter Prozess der uid erreicht `/tmp/exapp.sock`.
- **Messwert:** im Jail `jail_reads_*.frpc_toml=denied` und `client_key=denied` für alle sechs Profile; `socket_connect test-process=ok` (nicht eingesperrter Prozess erreicht den Socket), alle sechs Profile `refused EACCES`; amd64 und arm64.
- **Belege (Tests):** `backend/tests/test_jail_container.py:270` `test_no_jailed_child_reads_a_secret`, `backend/tests/test_container_soffice.py:970` `test_soffice_reaches_no_socket`.
- **Wirksame Gegenmaßnahmen:** Landlock-Leseliste ohne `/frpc.toml`, `/certs/frp/client.key`, `state.db`; seccomp `deny_connect`; Server nicht dumpable; Kinder ohne APP_SECRET.
- **Restwirkung:** Ein Angreifer, der Code im Server oder in frpc ausführt (nicht in einem Kind), liest die frp-Zugangsdaten; dieser Angreifer hat aber ohnehin das APP_SECRET des Servers. Aus einem Kind heraus ist die Datei nicht lesbar.
- **Bedingung für Neubewertung:** Änderung an start.sh durch das Skeleton oder AppAPI; ein weiterer nicht eingesperrter Prozess im Container.
- **Owner-Entscheid 11.12.2026: akzeptiert.** Zuerst "Nachbessern"; nach Vorlage der vier Wege (frpc unter eigener uid, Jail um den Serverprozess, D-02-14 neu entscheiden, doch akzeptieren) hat der Owner am selben Tag "Doch akzeptieren" gewählt. Begründung: wer Code im Server oder in frpc ausführt, hat ohnehin das APP_SECRET, und der eigentliche Angriffspfad, die Kinder, ist dicht. D-02-14 (start.sh byteweise unverändert) bleibt in Kraft, kein Lückenpunkt. Neubewertung bei einer Änderung an start.sh durch Skeleton oder AppAPI oder bei einem weiteren nicht eingesperrten Prozess im Container.

---

## AR-02-09

**Titel:** Jail-Schicht verfügbar, aber nicht ladbar (Exit 71)

- **Threat-ID(s):** T-02-26 (geminderte Isolation unbemerkt, Schicht scheitert still), T-02-07 (Startweg des Jails)
- **Befund:** Meldet die Probe eine Schicht als verfügbar und scheitert das Laden später im Kind, endet das Jail mit Exit 71 und das Kommando startet nicht (fail closed, `sandbox/jail.py:33-35,51`). Abbildung: Kind-Exit 71 -> Auftrag `render_failed` (02-19, `runner/runner.py:161,566-568`) -> `probe.mark_jail_failed()` (`sandbox/probe.py:93-102`) -> `/status` zeigt `jail failed` dauerhaft -> Admin-Hinweis "The protection layer for helper processes could not be loaded. Analyses fail until this is fixed." (02-20, `php/templates/admin.php` Abschnitt `data-sandbox="jail"`) und Logzeile `jail layer failed` ohne Inhalt, Pfad oder Ausnahmetext (02-14).
- **Messwert:** im regulären CI-Lauf kein Exit 71 (`sandbox_jail=ok` auf amd64 und arm64). Echter Exit 71 gemessen in Lauf 46288391893 (SHA 794f015, Quick 261129-ocx, `02-MEASUREMENTS.json` Schlüssel `ar_measure_794f015`, `ar_02_09`) auf amd64 und arm64: Landlock angeboten, die Regel für einen Lesepfad unter einem Ordner mit Modus 000 nicht baubar, das Jail endet mit `exit=71`, die Kette danach vollständig: Auftrag `failed/render_failed`, `mark_jail_failed` genau einmal (`marks=1`), Probe und `/status` zeigen `jail failed` (`status=failed`), genau eine Logzeile `jail layer failed` ohne Pfad (`log=1`); der Server (PID 1) behält `server_jail=ok`.
- **Belege (Tests):** `backend/tests/test_container_ar_risks.py` `test_ar_02_09_an_offered_layer_that_cannot_load_is_a_real_exit_71` (Positivkontrolle: derselbe Aufruf mit lesbarem Ordner startet `/bin/true`), `backend/tests/test_jail.py:280` `test_a_layer_that_fails_to_load_stops_the_start` mit Positivkontrolle `:286`, `backend/tests/test_runner.py:708` `test_exit_71_is_render_failed_and_marks_the_jail_once`, `:720` (soffice), `:806` (Platzhalter), `backend/tests/test_probe.py:71` `test_mark_jail_failed_turns_the_jail_and_logs_once`, `:87`, `php/tests/Unit/AdminSettingsTest.php`, `php/tests/Unit/ExAppServiceTest.php`.
- **Wirksame Gegenmaßnahmen:** fail closed, Zustand bleibt bis zum Neustart, Hinweis mit Abhilfe "Restart the backend container and check its log."
- **Restwirkung:** Der Nutzer sieht nur `render_failed`; alle Aufträge scheitern bis zum Neustart des Containers (fail closed). Kein Schutzverlust.
- **Bedingung für Neubewertung:** Wunsch nach eigenem Nutzertext statt `render_failed`; automatischer Neustart.
- **Owner-Entscheid 11.12.2026: nachbessern, eigener Nutzertext.** Wortlaut des Owners: "Nachbessern: eigener Nutzertext". Lückenpunkt L-02-09: ein eigener Grund statt render_failed, wenn eine angebotene Schutzschicht nicht ladbar ist (Abbildung von Kind-Exit 71 auf den neuen Grund), Text in DE, EN und FR mit Verweis auf die Administration, Karte und Tests; Admin-Hinweis, Logzeile und fail closed bleiben unverändert.

---

## AR-02-10

**Titel:** Nicht-Raster-Bildträger in DOCX/ODT nur durch RLIMIT_AS 2304 MiB begrenzt

- **Threat-ID(s):** T-02-05 (Ressourcenflut, Dekodierbombe); Quick-Register T-261128-st4-05
- **Befund:** Die Pixel-Vorprüfung (`intake/imagecheck.py`) misst nach Owner-Entscheid 29.11.2026 ("schmal und sicher") nur Rasterbilder, die als ZIP-Eintrag liegen. Dem Deckel überlassen: SVG und SVGZ (data-URIs), `office:binary-data` und andere Textteile, gzip-Einträge, EMF, WMF, EMF+, SVM, EPS, PICT, MET, TGA, PCX, PDF-Einträge, OLE-Objekte, verschachtelte ZIPs, Rasterformate ohne Parser mit schwacher Signatur (JPEG-XL-Codestream, PNM, XBM), JPEG oder BMP mit unlesbarem Kopf (`.planning/quick/261128-v47-st4-review-befunde-bildpruefung-mit-lxml/SUMMARY.md`, "Left to the cap"). Eine Bombe in diesen Trägern endet als `render_failed` statt als klares `too_large`.
- **Messwert:** Der Deckel wirkt: `soffice_cap_probe` mit 256 MiB `sh-1.docx` -> `render_failed`, soffice exit 134, VmPeak 246.052 kB (amd64), 0 Zombies, keine Reste; Kontrolle mit 2304 MiB -> `review`. Höchster echter Bedarf BuFI-ODT VmPeak 1.432.600 kB (arm64), 1,5-fach 2.148.900 kB unter dem Deckel 2.359.296 kB. Rasterannahmen gegen das LibreOffice im Container gemessen und bestätigt (Quick 261129-7ze und 261129-aq1, Lauf 46238932211: implausible BMP-Köpfe und JPEG mit mehr als 1000 Fremdbytes dekodiert LibreOffice nicht). Eine Bombe in SVG, EMF, WMF oder `office:binary-data` gegen den 2304-MiB-Deckel: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_imagecheck.py` `test_members_left_to_the_cap_count_zero` (Fälle `office_binary_data`, `svg_data_uri`, `svgz`, `emf_rle8_dib`, `wmf_rle8_dib`, `emf_plus_bitmap`, `svm_with_a_png_bomb`, `gzip_member`), `backend/tests/test_container_soffice_risk.py` `test_libreoffice_decodes_the_crafted_images_as_the_image_check_assumes` (nur amd64), `backend/tests/test_jail_profiles.py` (Deckel 2304 MiB).
- **Wirksame Gegenmaßnahmen:** RLIMIT_AS 2304 MiB je soffice-Prozess, RLIMIT_CPU 125 s, Wanduhr 120 s, Gruppen-Kill, Bereiniger vor LibreOffice, ZIP-Grenzen (Eintragsgröße, Kompressionsrate, Eintragszahl).
- **Restwirkung:** Nutzer sieht `render_failed` ohne Hinweis "zu groß"; der Arbeitsprozess ist bis zum Abbruch belegt (höchstens 120 s); Speicher je Prozess bis 2304 MiB. Kein Datenabfluss.
- **Bedingung für Neubewertung:** Messung einer SVG- oder EMF-Bombe im Container; LibreOffice-Version mit anderem Importverhalten; Wunsch nach klarem `too_large` für diese Träger.
- **Owner-Entscheid 11.12.2026: nachbessern, Bombe messen.** Wortlaut des Owners: "Nachbessern: Bombe messen". Lückenpunkt L-02-10: Containertest mit je einer SVG- und einer EMF-Bombe (dazu office:binary-data, falls ohne Mehraufwand möglich) gegen RLIMIT_AS 2304 MiB, mit Positivkontrolle, Messwert in 02-MEASUREMENTS.json; die Vorprüfung bleibt nach dem Entscheid vom 29.11. schmal.
- **Nachtrag 16.12.2026 (Plan 02-34): Bomben gemessen, Restwirkungen ANGENOMMEN.** Lauf 49637224913 auf 93ace5b (Attempt 1 Messwerte, Attempt 2 beide Architekturen success), Schlüssel `gap_l_02_10`, Protokoll raw/02-34-bombs.log. Der Deckel wirkt: die SVG-Bombe (2^24 Formen) läuft bis exakt an 2304 MiB und endet nach rund 12 s als `render_failed`, ohne Reste und Zombies; die Empfindlichkeitskontrolle (Gegenstücke unter 256 MiB enden failed) hält. Owner-Entscheid 16.12.2026: **angenommen** (Wortlaut "Annehmen"), mit diesen Restwirkungen: (1) ein 50.000²-EMF-Bild verwirft LibreOffice still, es fehlt im Ergebnis-PDF ohne Hinweis; (2) ein 28.000²-EMF unter dem Deckel belegt rund 1,1 GB zusätzlich und rund 25 s und endet als normales `review`; (3) `render_failed` ohne "zu groß"-Hinweis bleibt wie am 11.12. akzeptiert. Neue Bedingung für Neubewertung: die Prüfseiten-Phase plant Nutzerhinweise (stilles Verwerfen dann als eigener Punkt) oder ein Nutzer meldet ein fehlendes Bild.

---

## AR-02-11

**Titel:** DOCX, die LibreOffice nicht innerhalb von 125 CPU-Sekunden wandelt

- **Threat-ID(s):** T-02-05
- **Befund:** Echte Dokumente können am Zeitdeckel scheitern, unabhängig von Bildern. `1800107_pdf.docx` und seine Kopie mit allen Bildern auf 1x1 verkleinert (`1800107_pdf_tiny.docx`) endeten im Jail mit exit 137 nach 125,2 CPU-Sekunden am RLIMIT_CPU von 125 s; ohne Jail lief die Wandlung nach 900 CPU-Sekunden noch. Mehr Zeit hilft nicht. Das Produkt meldet `render_timeout` mit dem Hinweis "Als PDF speichern, hochladen und erneut prüfen." (Owner-Abnahme 29.11.2026, Quick 261129-daj).
- **Messwert:** Lauf 46177278034 (Commit 1dee877, Quick 261128-qaa/261128-st4): exit 137 nach 125,2 CPU-s, ohne Jail über 900 CPU-s; `SOFFICE-GATE-RUN 1800107_pdf_tiny.docx result=failed reason=render_timeout` nach rund 120.000 ms (Quick 261128-st4 SUMMARY). Im Lauf 46253756805 wird `1800107_pdf.docx` bereits in der Vorprüfung abgelehnt (`check=image too_large limit=package`), die tiny-Kopie steht nicht in 02-MEASUREMENTS.json.
- **Belege (Tests):** Quick 261128-qaa `backend/tests/test_container_soffice_diag.py` (nur amd64), Zuordnung in `Runner._soffice` (`ChildFailed.cpu_s`), Playwright-Karte `fehlgeschlagen-render_timeout` (`ci/playwright/review.spec.ts`).
- **Wirksame Gegenmaßnahmen:** RLIMIT_CPU, Wanduhr 120 s, Gruppen-Kill, eigener Grund `render_timeout` mit Handlungshinweis.
- **Restwirkung:** Solche DOCX lassen sich nicht direkt prüfen (Nutzer muss als PDF speichern); jede solche Datei belegt den einzigen Arbeitsprozess rund 120 s, gezielt wiederholt ein Dienstausfall für andere Aufträge.
- **Bedingung für Neubewertung:** neue LibreOffice-Version, die die Datei schneller wandelt; Häufung von `render_timeout` bei Nutzern; Grenze je Nutzer für Wiederholungen.
- **Owner-Entscheid 11.12.2026: nachbessern, Wiederholungsgrenze.** Wortlaut des Owners: "Nachbessern: Wiederholungsgrenze". Lückenpunkt L-02-11: eine Grenze je Nutzer für wiederholte Aufträge, die mit render_timeout enden, mit eigenem Ablehnungsgrund und Text in drei Sprachen; Entwurf und Schwelle gehören in den Plan, Messwert aus dem bestehenden Lauf (rund 120 s je Datei).

---

## AR-02-12

**Titel:** Erkennungskind (detect) ohne RLIMIT_AS, Wanduhr 1800 s

- **Threat-ID(s):** T-02-05
- **Befund:** Das detect-Profil setzt keine Adressraumgrenze, weil torch viel virtuellen Speicher reserviert (STACK.md, AV-Begründung), und hat 1800 s Wanduhr (`sandbox/profiles.py:163-165`). Gegen Speicherflut wirkt nur der RAM-Wächter vor dem Start und der Kernel-OOM-Killer.
- **Messwert:** RSS ohne Jail (amd64, `detect_variants.unjailed`): höchstens 2.788.120 kB nach `gliner_extracted`, 1.306.592 kB nach `spacy_loaded`; im Jail ist `rss` nicht lesbar (`rss=-`). Lauf bis `done` 12,2 bis 12,3 s. Verhalten bei Speicherflut im detect-Kind: gemessen am 14.12.2026, siehe Nachtrag (Plan 02-28).
- **Belege (Tests):** `backend/src/pii_redaction_backend/resources/memory_guard.py` (Phase 1, `admit` vor dem Claim), `backend/tests/test_jail_profiles.py` (Profilwerte), `backend/tests/test_container_soffice.py` `test_detect_finds_the_name_in_time_on_every_architecture` (Tor 60 s, deferred-items 18.11.).
- **Wirksame Gegenmaßnahmen:** RAM-Wächter (cgroup `memory.max`), ein Auftrag zur Zeit, RLIMIT_CPU, RLIMIT_FSIZE 64 MiB, Gruppen-Kill nach der Wanduhr, keine Netzverbindung (`deny_connect`).
- **Restwirkung:** Ein Fehler im Erkennungsstapel kann den Container bis an seine Speichergrenze treiben und den Arbeitsprozess bis zu 30 Minuten belegen. Das echte Erkennungskind kommt erst in einer späteren Phase; heute läuft detect nur im Test (`profile_work.py`).
- **Bedingung für Neubewertung:** Bau des echten Erkennungskinds; Linux-RSS-Messung des vollen Stapels; Messung, ob ein RLIMIT_AS mit Abstand torch nicht stört.
- **Owner-Entscheid 11.12.2026: nachbessern, jetzt messen.** Wortlaut des Owners: "Nachbessern: jetzt messen". Lückenpunkt L-02-12: Speicherflut im detect-Kind im Container messen (RSS, Verhalten des RAM-Wächters, OOM-Killer, Reste und Zombies), danach prüfen, ob ein RLIMIT_AS mit Abstand torch nicht stört, und die Wanduhr neu bewerten.

- **Nachtrag 2026-12-14 (Plan 02-28, Speicherflut im detect-Kind gemessen, Deckel und Wanduhr entschieden): GESCHLOSSEN, bis auf das Produkttor im CI-Lauf nach dem Push.** Lauf 49241106942 ('Sandbox and network proof', SHA 6154e47, amd64 aus Versuch 1 und arm64 aus Versuch 2, beide success, Schlüssel `l_02_12_measure` in `02-MEASUREMENTS.json`).
  - Speicherflut im eigenen Container `sbx-mem` mit cgroup-Grenze 1024 MiB, aus dem Container gelesen (`l_02_12_cgroup`: `limit_mib=1024`, Spielraum vorher 929202176 Byte auf amd64 und 929726464 Byte auf arm64). Die Probe zielte auf 1536 MiB, also über die Grenze. Das Kind kam bis `total_mib=832`, höchster VmRSS 907140 kB (amd64) und 907284 kB (arm64), VmPeak 936220 und 936244 kB, und endete mit `end=signal:9` nach 641 und 667 ms. `memory.events`: `oom` und `oom_kill` je um genau 1 gestiegen, `max` auf 39 und 33. Spielraum am tiefsten 47865856 und 69939200 Byte, danach wieder 929099776 und 929615872 Byte. Wort `killed=child`, `left=0`, `zombies=0`, Herzschlag des Servers danach `ok` in 23 und 29 ms.
  - Außenblick (`l_02_12_outside`, von außerhalb des Containers geschrieben): auf beiden Architekturen `L-02-12 killed=child oom_killed=true running=true exit_code=0 flood_started=true`, `test_ended=true`. Das Wort stimmt mit dem Wort des Tests überein. `oom_killed=true` heißt hier nicht "Server beendet": Docker setzt das Feld, sobald irgendein Prozess des Containers vom OOM-Killer beendet wurde; der Container lief weiter und der Server antwortete.
  - RAM-Wächter (`l_02_12_guard`): ein weiterer render-Auftrag (Bedarf 805306368 Byte) wäre vor und nach der Flut zugelassen worden, am tiefsten Punkt der Flut nicht; soffice (1342177280 Byte) wäre im 1-GiB-Container nie zugelassen worden. `detect_in_need=false`: `memory_guard.NEED` kennt detect nicht. Das bleibt ein Befund für das echte Erkennungskind, kein Eingriff in diesem Plan.
  - Positivkontrolle (`l_02_12_flood_capped`): dieselbe Flut hinter einem RLIMIT_AS von 256 MiB endet mit `probe_error=MemoryError` bei `total_mib=192` (VmPeak 215280 und 215304 kB), `oom_kill`-Zuwachs genau 0, keine Reste, keine Zombies. Der Apparat unterscheidet also einen Deckel von einem OOM-Ereignis.
  - Adressraum der echten detect-Arbeit (`tests/profile_work.py`, Presidio, deutsches spaCy-Modell, GLiNER2 mit torch) im Produkt-Jail, aus dem Elternprozess abgetastet (`l_02_12_detect_vmpeak`): amd64 VmPeak 5676924 kB, VmHWM 3958572 kB, 14108 ms; arm64 VmPeak 6533904 kB, VmHWM 4068124 kB, 15803 ms; je `as_limit=unlimited`, `processes_peak=1`, Wort `done`. Damit ist der RSS des Stapels zum ersten Mal im Jail belegt (vorher `rss=-`).
  - Deckelleiter (`l_02_12_as_ladder`), je Stufe Wort `done` und `reached_done=true`: amd64 7168, 8448 und 11264 MiB (Faktor 1,25, 1,5 und 2), arm64 8192, 9728 und 12800 MiB. VmPeak und VmHWM bleiben unter jedem Deckel praktisch gleich, torch reserviert also unter dem Deckel nicht anders. Vorschlag (`l_02_12_proposal`, Faktor 1,5 auf 256-MiB-Raster): amd64 8448 MiB, arm64 9728 MiB.
  - Wanduhr (`l_02_12_walltime`): die Attrappe braucht 14108 ms (amd64) und 15803 ms (arm64) bis `done`. Für 300 Seiten steht nur eine **Hochrechnung**: 8 bis 11 s je Seite aus der Recherche (STACK.md, amd64) ergeben 2400 bis 3300 s, also mehr als die bisherigen 1800 s (`projection_over_wall=true`, `is_projection=true`). Die 8 bis 11 s je Seite sind keine Messung dieses Projekts und keine Messung des echten Erkennungskinds; auf arm64 ist das Tempo ganz ungemessen.
  - **Owner-Entscheid 14.12.2026, Deckel:** Wortlaut der gewählten Option: "Ja, 9728 MiB einheitlich". Grundlage: Leiter-Messung Faktor 1,5 auf 256-MiB-Raster (amd64-Vorschlag 8448 MiB, arm64 9728 MiB; der größere deckt beide). Umgesetzt in Commit 33586b8: `PROFILES["detect"].address_space = 9728 * MIB` (10200547328 Byte) mit Herkunftskommentar, Test in `test_jail_profiles.py`. Die Projektlinie "kein RLIMIT_AS für den torch-Worker" (CLAUDE.md, STACK.md) ist damit für detect überholt.
  - **Owner-Entscheid 14.12.2026, Wanduhr:** Wortlaut der gewählten Option: "3600 s". Grundlage: die Hochrechnung von 2400 bis 3300 s für 300 Seiten, ausdrücklich eine Projektion und keine Messung. Umgesetzt in Commit 33586b8 (`wall_s=3600`, CPU-Grenze damit 3605 s).
  - Eingegrenzte Restwirkung: Im gemessenen Fall beendet der OOM-Killer der cgroup das flutende Kind 641 ms (amd64) und 667 ms (arm64) nach Beginn der Flut, der Server antwortet weiter, nichts bleibt zurück. Mit dem neuen Deckel endet eine Flut über 9728 MiB Adressraum im Kind selbst mit MemoryError oder einem Fehlschlag, bevor der Kernel eingreifen muss; in einem Container mit weniger freiem Speicher als dem Deckel bleibt der OOM-Killer der cgroup die erste Grenze. Ein hängendes, nicht flutendes Kind belegt den Arbeitsprozess jetzt bis zu 60 statt 30 Minuten; die Gabelflut begrenzt unabhängig davon der Gruppenwächter aus Plan 02-26. Was der Nutzer sieht, ist heute nicht prüfbar: kein Produktweg startet detect, einen Ablehnungsgrund und Nutzertext für ein abgebrochenes Erkennungskind gibt es erst mit dem echten Kind.
  - **Nebenbefund, sprunghaft, nicht behoben (Muster wie der rote Versuch 1 in 02-35):** Der erste arm64-Versuch desselben Laufs endete rot mit `Process completed with exit code 137` im Schritt "Measure a memory flood in the detect jail", 0,6 s nach der Zeile `L-02-12 flood started`. Der Außenblick las `killed=other` (`running=true`, `oom_killed=true`, kein Testende im Mitschnitt): der OOM-Killer der cgroup hat den Prozess von `docker exec`, also pytest, beendet statt des flutenden Kindes; `l_02_12_flood`, `l_02_12_guard` und `l_02_12_flood_capped` wurden deshalb nicht geschrieben. Die Wiederholung auf identischem Code (6154e47) war grün mit `killed=child`. Das Messergebnis aus Versuch 1 steht unverändert als `arm64_attempt_1` im Messwert. Die GLiNER-Kontrollvariante `control-omp-limit-1` endete in beiden arm64-Versuchen mit `fail:timeout` (VmHWM etwa 4 GB) im Hauptschritt; sie ist eine Kontrolle ohne Tor und laut Protokoll nicht die Ursache des Exit 137.
  - **Neue Zeile aus dem Nebenbefund (offen, Owner-Entscheid nötig):** Welchen Prozess der cgroup der Kernel beendet, entscheidet allein seine Auswahl nach Speicherverbrauch; das Produkt setzt kein `oom_score_adj` für das Kind. Gemessen sind 2 von 3 Flutläufen mit `killed=child` und 1 mit `killed=other`, nie `killed=server`. Im Produkt teilt sich der Server (PID 1) die cgroup mit dem Kind; dass dort immer das Kind getroffen wird, ist also wahrscheinlich (das Kind trägt den Stapel von etwa 4 GB), aber durch nichts zugesichert. Vorschlag zur Entscheidung: das Kind setzt im Jail vor dem exec `oom_score_adj=1000` (ohne Rechte erlaubt, nur erhöhen), dazu ein Containertest mit Wiederholungen. Nicht in diesem Plan umgesetzt. **Owner-Entscheid 14.12.2026: umsetzen.** Wortlaut der Option: "Ja, umsetzen", als kleiner Folgeplan in Phase 02, zusammen mit einer torlosen Messstufe bei 1,0 x VmPeak (wo scheitert detect wirklich). **GESCHLOSSEN am 15.12.2026 mit Plan 02-41 (Lauf 49505624309), siehe Nachtrag 2026-12-15.**
  - Erst mit dem echten Erkennungskind messbar, namentlich: (1) der höchste RSS des ganzen Stapels über ein echtes Dokument statt eines Satzes; (2) Zahl und Größe der Stücke je Seite; (3) das Verhalten von 300 Seiten gegen die Wanduhr von 3600 s, heute nur hochgerechnet; (4) die Wirkung des Deckels von 9728 MiB auf die Stapelgröße von GLiNER2 bei echten Seiten; (5) der Bedarfswert für `memory_guard.NEED["detect"]`, den es heute nicht gibt; (6) die Seitenzeit auf arm64, die laut Recherche ein Vielfaches der 8 bis 11 s betragen kann; (7) der Grund und Nutzertext, wenn das Kind am Deckel, am OOM-Killer oder an der Wanduhr endet.
  - Bedingung für Neubewertung: ein echter 300-Seiten-Lauf mit dem echten Erkennungskind späterer Phasen (Seitenzeit je Architektur gemessen, nicht hochgerechnet), oder ein VmPeak des echten Kindes über 6485 MiB (9728 MiB geteilt durch 1,5), oder ein Flutlauf mit `killed=server`.
  - **Was offen bleibt:** das Produkttor. Lokal grün sind ruff, ruff format, pyright, vulture und die Profiltests; den Containerbeleg, dass die detect-Arbeit unter dem neuen Deckel bis `done` läuft und `/proc` des Kindes `10200547328` zeigt (Zusicherung in `test_container_detect_memory.py`), liefert erst der nächste Lauf von sandbox.yml nach dem Push auf beiden Architekturen.


- **Nachtrag 2026-12-15 (Plan 02-41, oom_score_adj=1000 für jedes Kind, torlose Leiterstufe 1,0): die oom_score_adj-Zeile ist GESCHLOSSEN.** Lauf 49505624309 ('Sandbox and network proof', SHA 49a727f, amd64 und arm64 success, Kernel 7.0.0-1020-azure auf beiden Beinen), Schlüssel `l_02_12_oom_adj_measure` in `02-MEASUREMENTS.json`. Diagnoseprotokoll `raw/02-41-diagnose.txt` (Messungen A bis F).
  - Umsetzung: `sandbox/jail.py` schreibt nach den rlimits und vor PR_SET_NO_NEW_PRIVS, Landlock und seccomp `1000` nach `/proc/self/oom_score_adj` und liest den Wert zurück; ein Fehlschlag oder eine Abweichung endet mit Exit 71, das Kommando startet nicht (fail closed). Alle sechs Profile, kein Schalter (Commit 1444def).
  - Profilprobe in allen sechs Profilen (`l_02_12_oom_adj_<profil>`): der Elternprozess liest in render, precheck, sanitize, soffice, ocr und detect genau `oom_score_adj=1000` (oom_score 1333), das Kind scheitert beim Schreiben von 0 mit `PermissionError:13`; auf beiden Architekturen gleich.
  - Ungejailte Gegenprobe der Kernelregel (`l_02_12_oom_adj_unjailed`): pytest steht auf 0; ein Prozess derselben uid hebt sich auf 500, senkt sich auf 0 (geht durch, der Elternprozess liest 0) und auf -1 (scheitert mit `PermissionError:13`, der Wert bleibt 500). Das ist die echte Regel aus `fs/proc/base.c` (`__set_oom_adj`) und `Documentation/filesystems/proc.rst` Zeile 1800: ohne CAP_SYS_RESOURCE darf ein Prozess bis auf `oom_score_adj_min` (im Container 0) senken, nicht darunter.
  - Flut im Container `sbx-mem` (eine Flut je Bein, gestartet vom Messprozess `probes/flood_meter.py` mit oom_score_adj 999): `end=signal:9`, `killed=child`, `oom_kill` um genau 1, Kind `oom_score_adj=1000`. oom_score, vom Messer im selben Abtastschritt gelesen: Kind 1364, Messer 1332, pytest 670, Server 668 (amd64 und arm64 gleich). `meter_end=survived`, `settle_ms=0`, `settled=true` (memory.current danach 147054592 bzw. 146591744 Byte), Reste 0, Zombies 0, Herzschlag des Servers in 29 bzw. 30 ms. Positivkontrolle 256 MiB: `MemoryError`, `oom_kill` +0.
  - Opfertabelle des Kernels (Schritt "Kernel OOM records of the memory flood", `ci/oom_records.py`, seit 15.12. Tor): je Bein `OOM-RECORDS sbx_mem=1 child=1 meter=0 no_child=0 other=0`, Opfer `python3.13` mit adj 1000, `memory.oom.group 0`, `oom_group_kill 0`. Über alle Läufe des Plans: jeder Kill, der ein lebendes Kind vorfand, traf das Kind (8 von 8 auf den Runner-Kerneln 7.0.0-1018-aws und 7.0.0-1020-azure, 10 von 10 lokal unter WSL2 6.6, dazu die zwei Kills dieses Laufs).
  - Außenblick (`l_02_12_outside`): auf beiden Beinen `killed=child`, `running=true`, `test_ended=true`. Seit 02-41 wertet er nur die letzte Flutzeile des Mitschnitts; vorher griff er `killed=child` irgendwo im Log und meldete in Lauf 49474961060 auf einem Bein child, obwohl pytest starb (Befund im Protokoll, behoben).
  - **Owner-Entscheide zu diesem Nachtrag, wörtlich:**
    - 14.12.2026, Deckel: "Ja, 9728 MiB einheitlich"; Wanduhr: "3600 s" (beide schon im Nachtrag vom 14.12. umgesetzt, Commit 33586b8).
    - 14.12.2026, oom_score_adj: "Ja, umsetzen".
    - 15.12.2026, Gegenprobe der Kernelregel: "Variante A: echte Kernelregel messen".
    - 15.12.2026, Messaufbau der Flut: "Eine Flut + Kernel-Tabelle".
    - 15.12.2026, Opferseite des Messaufbaus: "Variante B: Messprozess 999".
  - Produkttor des Deckels 9728 MiB (offener Punkt vom 14.12.): belegt. Schon Lauf 49437179002 auf 1eb8a68 war grün; in Lauf 49505624309 läuft die detect-Arbeit unter dem Deckel bis `done` und `/proc` des Kindes zeigt `10200547328` (amd64 VmPeak 5676764 kB, arm64 6532868 kB).
  - Torlose Leiterstufe 1,0 x VmPeak (ganze MiB, ohne Raster): in diesem Lauf amd64 5544 MiB (Luft 292 kB) und arm64 6380 MiB (Luft 252 kB) je `raised:RuntimeError`, letzter MARK nach `gliner_imported`; Stufen 1,25 und 1,5 je `done`, 2,0 `over_product_cap`. Über die fünf Läufe des Plans endet dieselbe Stufe in 6 von 10 Beinen mit `done` und in 4 von 10 mit `raised:RuntimeError` (Liste in `rung_1_0_over_runs`). Befund: die Grenze von detect liegt am VmPeak selbst, wenige hundert kB Luft entscheiden; der Deckel von 9728 MiB liegt mit Faktor 1,71 (amd64) und 1,49 (arm64) darüber. Kein Vorschlag für eine weitere Stufe.
  - **Restwirkung T-02-61 (bewusst, accept):** oom_score_adj 1000 macht jedes Kind zum bevorzugten Opfer, auch bei host-weitem Speicherdruck durch andere Apps; der Auftrag endet dann über ChildFailed mit Signal 9 im bekannten Fehlerweg, mit Gruppen-Kill ohne Reste, und ist wiederholbar. Der Schutz gilt nur, solange ein Kind lebt: in der Lücke zwischen dem Tod des Kindes und der nächsten Allokation eines anderen Prozesses der cgroup steht kein Prozess mit 1000 mehr, und der Kernel nimmt den größten übrigen. Belegt durch Lauf 49474961060 (fünf Kills des Kindes, dann pytest mit 88 MB in derselben Sekunde) und Lauf 49495181863 (auch bei einer einzelnen Flut). Warten schließt diese Lücke nicht, sie liegt vor der ersten Anweisung des Elternprozesses. Im Messaufbau trifft sie jetzt benannt den Messer (999, `meter_end=window_kill`); im Produkt gibt es dazu kein Gegenstück, weil der Server keine Fluten Rücken an Rücken startet. Neubewertung, wenn ein Produktweg für detect entsteht (Nutzertext bei Abbruch, Punkt 7 oben).
  - **Restwirkung T-02-62:** Senken des eigenen Werts verhindert im Jail Landlock (/proc liegt in keinem Schreibpfad eines Profils), belegt durch die Profilprobe. Der Kernel allein verhindert es nicht. Auf einem Host ohne Landlock, auf dem PDF-Aufträge weiterlaufen (L-02-02), könnte ein übernommenes Kind seinen Wert auf 0 senken, gleichauf mit dem Server, nicht darunter (unter 0 braucht es CAP_SYS_RESOURCE, das der Container nicht hat).
  - Bedingung für Neubewertung: ein `other` in den OOM-Records (der Kernel übergeht ein lebendes Kind), ein Flutlauf mit `killed=server`, oder ein Produktweg, der mehrere Kinder kurz hintereinander startet.
---

## AR-02-13

**Titel:** OCR-Profil ohne echten Tesseract-Lauf unter dem Jail

- **Threat-ID(s):** T-02-04, T-02-05
- **Befund:** Das Image enthält noch kein Tesseract (`result=absent`, deferred-items 17.11.); das ocr-Profil (1 GiB Adressraum, 120 s, `OMP_THREAD_LIMIT=1`, `deny_connect=True`) wurde nur mit den Probe-Programmen geprüft, nie mit seiner echten Arbeit (`profiles.py:117-126`: "its first real run (phase 12) has to work under the refusal").
- **Messwert:** `jail_reads_ocr` alle Geheimnisse `denied`, Kontrolle `read`; `socket_connect ocr=refused EACCES`; beide Architekturen. Tesseract-Lauf im ocr-Jail (Funktion, Zeit, Speicher, Netz): Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_jail_container.py:270` (Profil ocr), `backend/tests/test_container_soffice.py:1350`.
- **Wirksame Gegenmaßnahmen:** dieselben Schichten wie bei den übrigen Profilen.
- **Restwirkung:** Ob Tesseract unter den Grenzen arbeitet, ist offen; ein Fehler fiele als `render_failed` oder Zeitdeckel auf, nicht als Schutzverlust.
- **Bedingung für Neubewertung:** Tesseract im Image (Phase 12); dann Produkttor wie bei soffice.
- **Owner-Entscheid 11.12.2026: nachbessern, Tesseract vorziehen.** Wortlaut des Owners: "Nachbessern: Tesseract vorziehen". Lückenpunkt L-02-13: Tesseract ins Image, das ocr-Profil mit echter Arbeit unter dem Jail messen (Funktion, Zeit, Speicher, Netz) und ein Produkttor wie bei soffice setzen. Umfang am 11.12.2026 festgelegt (Owner: "Nur Profilmessung"): Tesseract ins Image, ein echter Lauf im ocr-Jail und das Produkttor, dazu die neue Größe der Teststufe belegen. Die eigentliche OCR-Strecke, also Scan-Erkennung, Textebene und Leck-OCR, bleibt Phase 12.

- **Nachtrag 2026-12-13 (Plan 02-35, Tesseract gepinnt im Image und das ocr-Profil mit echter Arbeit gemessen): GESCHLOSSEN, bis auf das Produkttor am gepushten Digest.** Lauf 49149333774 ('Sandbox and network proof', SHA 0b39771, amd64 und arm64 beide success, Schlüssel `gap_l_02_13` in `02-MEASUREMENTS.json`, Protokoll `raw/02-35-tesseract.log`).
  - Das Image enthält Tesseract exakt gepinnt: `tesseract-ocr=5.5.0-1+b1` und `tesseract-ocr-deu/-eng/-fra=1:4.1.0-2` in einer RUN-Zeile mit `--no-install-recommends`, dazu `TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata` im ENV-Block. Im Container belegt: `TESSERACT-IMAGE binary=/usr/bin/tesseract tessdata=/usr/share/tesseract-ocr/5/tessdata langs=deu,eng,fra` auf beiden Architekturen, Version `tesseract5.5.0`. Die vier Pins wurden vor dem Push auf amd64 und arm64 wirklich installiert, nicht angenommen.
  - Der echte Lauf im ocr-Jail ist ein Tor und es ist offen: `PROFILE-WORK profile=ocr work=tesseract product_ok=ja result=ok marker=true`, amd64 mit ms=2082, vmpeak_kb=149256, vmhwm_kb=127084, samples=307, arm64 mit ms=2202, vmpeak_kb=151764, vmhwm_kb=126644, samples=357; je `socket_fds_peak=0`, `fd_readable=true`, `text_bytes=2070`. Der Spitzenspeicher kommt aus der /proc-Abtastung des echten Kindes im Takt von 5 ms (`PeakSampler`), nicht aus einer Differenz des Maximums über alle beendeten Kinder, und liegt bei einem Siebtel des Profildeckels von 1048576 kB. Dass wirklich das Jail gemessen wurde, zeigt `address_space_limit` des Kindes: `1073741824`, also genau die Grenze des Profils (lokal ohne Jail steht dort `unlimited`). Die frühere Zeile `result=absent` kommt im ganzen Lauf kein einziges Mal mehr vor.
  - Zum Netz, ehrlich formuliert: über 307 bzw. 357 Abtastungen wurden am echten Kind **keine offenen Sockets beobachtet**; das ist kein Beweis, dass kein Netz möglich wäre, denn ein connect-Versuch zwischen zwei Abtastungen bleibt unsichtbar. Der Messwert trägt dafür das Feld `net_statement: "no open sockets observed, refusal proven by the jail probe"`. Die Verweigerung selbst belegt weiter die Jail-Probe desselben Laufs (`SOCKET-CONNECT ocr=refused EACCES`), im Messwert ausdrücklich als `socket_connect_proxy` gekennzeichnet.
  - Größe driftfrei: im selben Lauf `IMAGE-SIZE stage=test` mit 3985242999 Byte (amd64, 3800 MiB) und 3687106424 Byte (arm64, 3516 MiB) als Zustand, dazu je 29 `IMAGE-LAYER`-Zeilen; als Zuwachs gilt nur die Tesseract-Schicht mit 30216058 Byte (amd64) und 30803818 Byte (arm64), also rund 29 MiB. Ein Vergleich mit Lauf 46253756805 oder 46288391893 wird nicht als Zuwachs genannt, weil LibreOffice dazwischen ungepinnt von u8 auf u12 gewandert ist.
  - **Was offen bleibt:** das Produkttor. `ci/soffice_gate.py` prüft am gepushten Digest jetzt zusätzlich einen Tesseract-Lauf im ocr-Jail (Zeile `OCR-GATE text= marker= ms= version= reason=`) und liefert 0 nur, wenn beide Torhälften bestehen; ein Lauf von docker.yml, der das zeigt, fehlt weiter und gehört zu AR-02-14 und L-02-14 (Plan 02-36). Ebenso offen, aber bewusst: der Kommentar am ocr-Profil in `sandbox/profiles.py` ("its first real run (phase 12) has to work under the refusal") ist seit diesem Lauf überholt und gehört in den Phasenabschluss; 02-35 fasst die Datei nicht an, damit parallele Lückenpläne sie nicht gleichzeitig ändern.
  - Umfang unverändert: gemessen ist allein das Profil. Scan-Erkennung, Textebene und Leck-OCR bleiben Phase 12 (Owner 11.12.2026); kein Produktweg dieser Phase startet Tesseract.
- **Nachtrag 16.12.2026 zu AR-02-13:** Das in diesem Eintrag noch als offen genannte Produkttor ist belegt: OCR-GATE grün im docker.yml-Torlauf 49567409866 am gepushten Digest (Plan 02-36), auf amd64 und arm64.

---

## AR-02-14

**Titel:** LibreOffice ungepinnt, Produkttor in docker.yml noch nicht belegt

- **Threat-ID(s):** T-02-51 (falsch grün nach einem Paketwechsel); keine eigene ID im Register, Vorschlag für secure-phase
- **Befund:** LibreOffice kommt ungepinnt aus trixie-security (STACK.md), damit Sicherheitsupdates ankommen. sandbox.yml prüft einen eigenen Bau auf Push und PR; das Tor am gepushten Digest (`ci/soffice_gate.py`, Zeilen `LO-PACKAGE` und `SOFFICE-GATE`) läuft nur in docker.yml auf main, Release-Tags und im Monatslauf (deferred-items R3, 02-16-SUMMARY).
- **Messwert:** Die Version wandert bereits: STACK.md nennt 4:25.2.3-2+deb13u8, der Container der Quick 261129-aq1 meldet 4:25.2.3-2+deb13u12. Ein docker.yml-Lauf mit `SOFFICE-GATE` auf dem gepushten Digest: Messwert: fehlt, Nachweis nötig (die fünf grünen Läufe zu 201b483 enthalten docker.yml nicht).
- **Belege (Tests):** `.github/workflows/docker.yml` (Schritt mit `ci/soffice_gate.py`), `backend/tests/test_lo_network.py`, `backend/tests/test_container_soffice.py`.
- **Wirksame Gegenmaßnahmen:** volle Container-Suite in sandbox.yml bei jedem Push; Merge-Job mit den Tags hängt in docker.yml am Tor; `soffice --version` in Protokoll und Status.
- **Restwirkung:** Ein LibreOffice-Update zwischen zwei Pushes (Monatslauf, Rebuild) ist bis zum nächsten Torlauf ungeprüft.
- **Bedingung für Neubewertung:** erster grüner docker.yml-Lauf mit `SOFFICE-GATE` (spätestens beim Merge auf main).
- **Owner-Entscheid 11.12.2026: nachbessern, Tor jetzt belegen.** Wortlaut des Owners: "Nachbessern: Tor jetzt belegen". Lückenpunkt L-02-14: einen Lauf von docker.yml mit SOFFICE-GATE am gepushten Digest noch in Phase 2 erzwingen (den Weg legt der Plan fest, zum Beispiel workflow_dispatch auf dem Phasenzweig), Lauf-Nummer und LibreOffice-Version in 02-MEASUREMENTS.json.
- **Nachtrag 15.12.2026 (Plan 02-36): Tor belegt, Bedingung für Neubewertung erfüllt.** docker.yml-Lauf 49567409866 per workflow_dispatch auf phase-02 (SHA e48e92f, Owner-Go "dispatch e48e92f"): SOFFICE-GATE pdf=ja marker=ja rest=0 reason=ok auf amd64 und arm64, Digest-Abgleich am laufenden Container bestanden, kein Tag gesetzt, Zwischenspeicher nicht geschrieben, lo_layer_cached=nein. Messwert `gap_l_02_14` in 02-MEASUREMENTS.json. LO-PACKAGE: 4:26.8.3.1-0+deb13u1, die Hauptversion in trixie-security ist also von 25.2 auf 26.8 gewandert; der STACK.md-Satz "Backport 26.8.2 nicht nehmen" war damit überholt und ist am 15.12.2026 nachgezogen (Owner-Entscheid "Ja, nachziehen"). Restwirkung (Update zwischen zwei Torläufen ungeprüft) bleibt bestehen und ist akzeptiert.

---

## AR-02-15

**Titel:** Kanarienwerte in CI-Logs

- **Threat-ID(s):** T-02-46 (Information Disclosure, Disposition accept in 02-12-PLAN.md)
- **Befund:** Die Leseproben schreiben Kanarienwerte (Attrappen für APP_SECRET, Schlüssel, fremde Dateien) in Testdateien und können sie bei einem Fehlschlag im öffentlichen CI-Log zeigen.
- **Messwert:** in Lauf 46253756805 alle `jail_reads_*` `denied`, keine Kanarie gelesen. Die Werte werden je Lauf erzeugt und haben keine Rechte (Plan 02-12).
- **Belege (Tests):** `backend/tests/probes/read_secrets.py`, `backend/tests/test_jail_container.py:270`, `backend/tests/test_ci_fixtures.py`.
- **Wirksame Gegenmaßnahmen:** Werte zufällig je Lauf, keine echten Geheimnisse im Testcontainer, `permissions: contents: read`, keine Secrets in sandbox.yml.
- **Restwirkung:** keine verwertbare Information; ein Fehlschlag macht nur die Attrappe sichtbar.
- **Bedingung für Neubewertung:** ein echtes Geheimnis im Testaufbau.
- **Owner-Entscheid 11.12.2026: nachbessern.** Wortlaut des Owners: "Nachbessern". Lückenpunkt L-02-15: Kanarienwerte nie im Klartext in die CI-Ausgabe. Vorschlag von Claude: die Proben melden nur noch gelesen oder verweigert und, wo ein Vergleich nötig ist, einen Hash des Werts; die Positivkontrolle bleibt erkennbar.

---

## AR-02-16

**Titel:** Langsamere Tensorarbeit im Jail, weil cpuinfo /sys nicht lesen darf

- **Threat-ID(s):** keine im Register (Betriebsfolge der Landlock-Leseliste zu T-02-02); Vorschlag für secure-phase
- **Befund:** Im Jail meldet torch/cpuinfo `Error in cpuinfo: failed to parse processor information`, `/sys/devices/system/cpu` ist nicht lesbar (`online/possible/present=EACCES`); torch wählt auf amd64 dann den Kernpfad `DEFAULT` statt `AVX512` (deferred-items 17.11.: "gesondert prüfen").
- **Messwert:** amd64 `torch_facts`: matmul 26,9 ms im Jail gegen 14,1 ms ohne Jail, `score_queries` 57,1 gegen 48,2 ms; `offline_stack_jailed` 12.970 ms gegen `offline_stack_unjailed` 10.232 ms. arm64: matmul 61,9 gegen 61,3 ms (`DEFAULT` gegen `SVE128`), `offline_stack` 13.374 gegen 13.137 ms.
- **Belege (Tests):** `backend/tests/profile_work.py` (torchbench), `backend/tests/test_container_soffice.py` `test_detect_finds_the_name_in_time_on_every_architecture`.
- **Wirksame Gegenmaßnahmen:** Threadzahl rechnet der Elternprozess (`hardware.worker_threads`), Tor "Name in 60 s gefunden" auf beiden Architekturen.
- **Restwirkung:** Auf amd64 rechnet die Erkennung im Jail messbar langsamer (matmul rund 1,9-fach, Stapel rund 27 % länger); kein Schutzverlust. Abhilfe wäre eine Leseregel für `/sys/devices/system/cpu`, die mehr über den Host zeigt.
- **Bedingung für Neubewertung:** Messung der echten Erkennung je Seite; Entscheid über eine Leseregel nur für `/sys/devices/system/cpu`.
- **Owner-Entscheid 11.12.2026: nachbessern, Leseregel für /sys.** Wortlaut des Owners: "Nachbessern: Leseregel für /sys". Zuerst "Nachbessern: Leseregel fuer /sys"; nach dem Hinweis, dass dieser Weg Isolation gegen Tempo tauscht und der Nutzen heute nur an der Test-Attrappe messbar ist, hat der Owner am selben Tag "Erst beim echten Kind messen" gewählt. Damit ist L-02-16 ZURÜCKGESTELLT: keine Leseregel in Phase 2, die Isolation bleibt unverändert. Die Entscheidung fällt neu, wenn das echte Erkennungskind läuft und das Tempo je Seite gemessen ist.

---

## AR-02-17

**Titel:** Speicherabbruch mit mehreren Kernen kann als render_timeout statt render_failed erscheinen

- **Threat-ID(s):** T-02-05 (Zuordnung des Abbruchgrunds)
- **Befund:** `render_timeout` gilt für ChildTimeout, SIGXCPU und SIGKILL mit `cpu_s >= 124`. Der Wert ist das RUSAGE_CHILDREN-Delta und enthält oosplash und die Shell; ein OOM-SIGKILL zählt nur dann als `render_timeout`, wenn soffice innerhalb der 120 s Wanduhr mehr als einen Kern nutzt (Review L-3 in Quick 261128-v47, im Docstring dokumentiert in Quick 261129-74c). Laufen Kinder überlappend, ist `cpu_s` `None` und der Grund `render_failed`.
- **Messwert:** gemessen in Lauf 46288391893 (SHA 794f015, Quick 261129-ocx, `02-MEASUREMENTS.json` Schlüssel `ar_measure_794f015`, `ar_02_17`): soffice mit dem 300-Seiten-DOCX unter einer Adressraumgrenze von 256 MiB und 352 MiB endet auf amd64 und arm64 jedes Mal mit `render_failed` beim Start (Exit 134, kein Signal) nach 1,2 bis 1,7 s, 0,3 bis 0,5 CPU-s, höchstens 3 Threads, davon höchstens 1 laufend, VmPeak 246080 bis 308028 kB, 0 Reste, 0 Zombies. Die Ecke mit mehreren Kernen und einem OOM-Kill über 124 CPU-s wurde dabei nicht erreicht: Messwert: fehlt, Nachweis nötig.
- **Belege (Tests):** `backend/tests/test_container_ar_risks.py` `test_ar_02_17_soffice_over_a_small_cap_with_its_threads_running`, `backend/tests/test_jail_profiles.py` `test_the_runner_names_the_multi_core_oom_corner_of_cpu_s` (Quick 261129-74c), `backend/tests/test_child.py` `test_overlapping_children_report_no_cpu_seconds` und `test_children_one_after_the_other_carry_their_cpu_delta` (Quick 261128-v47).
- **Wirksame Gegenmaßnahmen:** `None` führt sicher auf `render_failed`; beide Gründe beenden den Auftrag ohne Reste.
- **Restwirkung:** im seltenen Fall falscher Hinweistext für den Nutzer ("Als PDF speichern"), kein Schutzverlust.
- **Bedingung für Neubewertung:** Meldung eines falschen Grunds; Änderung der Zeitgrenzen.
- **Owner-Entscheid 11.12.2026: nachbessern, Ecke messen.** Wortlaut des Owners: "Nachbessern: Ecke messen". Lückenpunkt L-02-17: die Ecke mit mehreren Kernen und einem OOM-Kill über 124 CPU-Sekunden im Container nachstellen und den gemeldeten Grund belegen; gelingt die Herstellung nicht, gilt das Ergebnis des Versuchs als Messwert und die Vorlage kommt mit diesem Befund zurück.
- **Nachtrag 15.12.2026 (Plan 02-38): Ecke nachgestellt, Owner-Entscheid Weg A.** Lauf 49574675230 (SHA 0444302, amd64 und arm64): die Probe (Selbst-SIGKILL nach mehr als einem Kern) bekommt bei 126 CPU-s `render_timeout`, unterhalb `render_failed`; die Trennung hängt belegt an den CPU-Sekunden, nicht am Signal. Echtes LibreOffice verfehlt die Ecke auch mit dem schwersten zulässigen Dokument (300 Seiten, 400 MP) um Faktor 12 bis 20 (10,4 CPU-s Produktdeckel amd64). Messwert `gap_l_02_17`, Protokoll raw/02-38-oom-corner.log. Owner-Entscheid 15.12.2026: **Weg A**, die Trennung bleibt an den CPU-Sekunden, keine Umstellung auf Signal und Speicherstand, kein Folgeplan (Wortlaut: "Weg A"). Restwirkung unverändert: im praktisch unerreichbaren Eckfall ein passender, aber anders begründeter Hinweistext, kein Schutzverlust.

## AR-02-19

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
- **Owner-Entscheid 15.12.2026: angenommen.** Wortlaut des Owners: "Annehmen" (nach Vorlage mit Messwerten vor und nach dem Fix). Die Lücke L-02-19 ist mit Plan 02-40 geschlossen; die Restwirkungen oben sind akzeptiert, die Bedingungen für Neubewertung gelten.

---

# Lückenpunkte aus der AR-Runde vom 11.12.2026

Grundlage für `/gsd:plan-phase 2 --gaps`. 15 der 17 Vorlagen hat der Owner auf nachbessern
entschieden, zwei (AR-02-05, AR-02-06) stehen als entfällt zur Kenntnis. Die Phase bleibt
damit offen; `/gsd:secure-phase 2` und der Abschluss kommen nach der Lückenrunde.

| Lücke | Aus AR | Inhalt | Art | Rückfrage offen |
|-------|--------|--------|-----|-----------------|
| L-02-01 | AR-02-01 | Gruppengrößen-Wächter im Elternprozess, der bei Überschreitung sofort den Gruppen-Kill auslöst; dazu Anfrage uid/cgroup an AppAPI | Code und Test | nein, entschieden 11.12. |
| L-02-02 | AR-02-02 | Ohne seccomp oder Landlock kein DOCX und ODT mehr, eigener Ablehnungsgrund, Texte DE/EN/FR, Test mit Positivkontrolle; ersetzt D-02-11 | Code, Texte, Test | PDF-Weg im Plan |
| L-02-03 | AR-02-03 | kill, tgkill, pidfd_send_signal aus dem Jail nach außen sperren, Containertest mit Positivkontrolle; dazu Teil C: ABI unter 6 als geminderter Schutz im Admin-Bereich sichtbar machen | Code, Texte, Test | nein, entschieden 11.12. |
| L-02-04 | AR-02-04 | Netz-Stolperdraht im Serverprozess mit Ausnahme nur für die konfigurierte Nextcloud-Adresse aus nc.py | Code und Test | nein, entschieden 11.12. |
| L-02-07 | AR-02-07 | Hinweis an der Prüfseite, dass die Ausgabe die Sperren der Quelle nicht übernimmt | Texte und UI | nein |
| ~~L-02-08~~ | AR-02-08 | entfällt: Owner hat am 11.12. nach Vorlage der vier Wege akzeptiert, D-02-14 bleibt | kein Plan | nein |
| L-02-09 | AR-02-09 | Eigener Grund und Nutzertext, wenn eine Schutzschicht nicht ladbar ist, statt render_failed | Code, Texte, Test | nein |
| L-02-10 | AR-02-10 | SVG- und EMF-Bombe gegen den 2304-MiB-Deckel messen, mit Positivkontrolle | Messung | nein |
| L-02-11 | AR-02-11 | Grenze je Nutzer für wiederholte render_timeout-Aufträge, eigener Grund, Texte | Code, Texte, Test | Schwelle im Plan |
| L-02-12 | AR-02-12 | Speicherflut im detect-Kind im Container messen, danach RLIMIT_AS und Wanduhr neu bewerten | Messung | nein |
| L-02-13 | AR-02-13 | Tesseract ins Image, ocr-Profil mit echter Arbeit messen, Produkttor, neue Image-Größe belegen; nur die Profilmessung, nicht die OCR-Strecke | Image, Messung, Tor | nein, entschieden 11.12. |
| L-02-14 | AR-02-14 | docker.yml-Lauf mit SOFFICE-GATE am gepushten Digest noch in Phase 2 belegen | CI | nein |
| L-02-15 | AR-02-15 | Kanarienwerte nie im Klartext in die CI-Ausgabe, Vergleich über Hash | Test-Infrastruktur | nein |
| ~~L-02-16~~ | AR-02-16 | zurückgestellt: keine Leseregel in Phase 2, Entscheidung erst mit dem echten Erkennungskind (Owner 11.12.) | kein Plan | nein |
| L-02-17 | AR-02-17 | Mehrkern-OOM-Ecke über 124 CPU-Sekunden nachstellen und den Grund belegen | Messung | nein |
| L-02-19 | Befund 11.12.2026 aus der Planprüfung | Vorbestehende Lücke im ausgelieferten Filter: `socket()` wird je Familie mit `SCMP_CMP_EQ` auf das volle Register verglichen, der Kernel liest die Familie als `int`, deshalb umgeht ein Roh-Syscall mit gesetzten oberen Bits die Sperre; `sendto`, `sendmsg` und `sendmmsg` stehen in keiner Liste, und ein UDP-Socket braucht kein `connect`. Landlock deckt UDP nicht ab, der Netzbeweis läuft mit --network none. Erst messen, dann maskierter Vergleich plus Sperre der drei Senderufe, dann erneut messen (Plan 02-40) | Code, Messung, Test | nein, Owner 11.12.: eigener Plan in dieser Runde |
| L-02-18 | Task 3 von 02-25 | Playwright fotografiert die fehlenden Karten: sieben Ablehnungen der Vorprüfung (encrypted_pdf, encrypted_document, damaged, too_large, too_many_pages, unsafe_content, unsupported_format), den Makro-Hinweis (`job.macrosRemoved`) und die drei Banner des geminderten Schutzes (seccomp, landlock, jail); danach die gemeinsame Abnahme einmal auf dem vollständigen Artefakt | Test und UI-Abnahme | nein, Befund 11.12. |

Stand nach den Richtungsfragen vom 11.12.2026: L-02-01 und L-02-04 haben ihre Richtung,
L-02-08 entfällt (akzeptiert), L-02-16 ist zurückgestellt. Damit bleiben 13 Lücken aus den
ARs zu planen: L-02-01, L-02-02, L-02-03, L-02-04, L-02-07, L-02-09, L-02-10, L-02-11,
L-02-12, L-02-13, L-02-14, L-02-15, L-02-17. (Berichtigt am 11.12.2026: eine frühere Zeile
nannte 11 und ließ L-02-01 und L-02-04 aus, obwohl beide eine Richtung haben.)

Nach den Nachfragen vom 11.12.2026 ist nichts mehr offen: Teil C von AR-02-03 kommt als
zweiter Teil in L-02-03, und L-02-13 bleibt auf die Profilmessung begrenzt.

L-02-18 kam am 11.12.2026 aus Task 3 dazu, nicht aus einer AR: das Playwright-Artefakt des
grünen Laufs 46288391832 zeigt nur `abgelehnt-wrong_type`, die Signaturkarten, die Toasts und
neun Admin-Banner. Die sieben übrigen Ablehnungen der Vorprüfung, der Makro-Hinweis und die
Banner des geminderten Schutzes werden von keinem Test fotografiert (`grep` über
`ci/playwright/*.spec.ts`: nur eine Zeile `abgelehnt-`, kein `macros`, kein `sandbox`), also
kann die gemeinsame Abnahme sie nicht zeigen. Task 3 von 02-25 bleibt deshalb offen, bis
L-02-18 die Bilder liefert.

Die 15 Lücken (13 aus den ARs, L-02-18 aus Task 3 von 02-25 und L-02-19 aus der Planprüfung) sind geplant: Pläne 02-26 bis 02-40.

L-02-19 kam am 11.12.2026 aus der Plan-Prüfung und betrifft ausgelieferten Code, nicht diese Runde. Entscheid des Owners: eigener Plan in dieser Runde (02-40, Welle 18, hinter 02-27), erst Messung der Umgehung, dann Fix, dann Gegenmessung. Dazu hat der Owner am 11.12.2026 bestätigt, dass `prlimit64` auf fremde pids und `fcntl F_SETOWN` mitgesperrt werden, also über seinen ursprünglichen Auftrag "seccomp-Regel für kill" hinaus (Wortlaut: "Beide mitsperren").
