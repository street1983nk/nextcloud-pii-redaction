---
phase: 02
slug: sicherer-dateieingang-und-kindprozess-sandbox
status: verified
threats_total: 103
threats_closed: 103
threats_open: 0
asvs_level: 1
register_authored_at_plan_time: true
created: 2026-12-15
audited_by: gsd-security-auditor
---

# Phase 02: Security

> Sicherheitsvertrag der Phase: Threat-Register, akzeptierte Restrisiken, Audit-Trail.
> Quelle des Registers sind die `<threat_model>`-Blöcke der 41 Pläne 02-01 bis 02-41 (Planungszeit).
> Geprüft wurde jede deklarierte Gegenmaßnahme am Code (Datei plus Zeile) oder am Messwert (Lauf-Nummer).
> Es wurde nicht nach neuen Schwachstellen gesucht.

**Pfadkürzel in dieser Datei:** `src/` = `backend/src/pii_redaction_backend/`, `tests/` = `backend/tests/`,
`wf/` = `.github/workflows/`, `php/` = `php/`, `ci/` = `ci/`, `M:` = Zeile in `02-MEASUREMENTS.json`,
`AR:` = Zeile in `02-ACCEPTED-RISKS.md`. Codezeilen beziehen sich auf den Arbeitsbaum vom 15.12.2026 (HEAD 87504c8).

**Zählung:** 100 eindeutige Threat-IDs. Drei IDs sind in zwei Plänen mit verschiedener Bedeutung vergeben
(T-02-61, T-02-62, T-02-63 je in 02-26/02-27 und 02-41) und stehen deshalb als zwei Zeilen: 103 Einträge.
Bei mehrfach genannten IDs gleicher Bedeutung gilt die jüngste Disposition; drei frühe accept-Zeilen
(T-02-05 in 02-25, T-02-44 in 02-10, T-02-46 in 02-12) sind durch spätere mitigate-Pläne ersetzt.
Endstand: 89 mitigate, 14 accept, 0 transfer.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Nutzerdatei -> Vorprüfung (precheck-Kind) | beliebige, angreiferkontrollierte Bytes | Dokumentinhalt, hoch |
| Server (asyncio, mehrere Fäden) -> Jail -> Parser-Kind | Übergang in fremden Code; Kind gilt als übernehmbar | Dokumentinhalt, hoch |
| Kind (uid 10001) -> Server (PID 1) und frpc (gleiche uid) | /proc-Leseweg, Signale, prlimit, fcntl-Owner | APP_SECRET, HP_SHARED_KEY, frp-Schlüssel, Verfügbarkeit |
| Kind -> Netz des Containers | Socket-Anlage, connect, adressierte Sendewege | Dokumentinhalt (Ausleitung, SSRF) |
| Kind -> Server (verdict.json, sanitize.json, meta.json, Exit-Code) | Antworten eines übernehmbaren Kindes | geschlossene Wortlisten, Zahlen |
| Jail-Kind -> OOM-Killer der cgroup / Host-Speicherdruck | Opferwahl nach oom_score, Server teilt die cgroup | Verfügbarkeit |
| Serverprozess -> Netz / Nextcloud | einzige erlaubte Gegenstelle ist NEXTCLOUD_URL | Dateien, Status |
| Container -> PHP-App (ack, /status) | nur Wörter und Zahlen aus geschlossenen Listen | Status, Flags, Schutzzustand |
| Browser -> PHP-Routen (Start, confirm, decline, Status) | Nutzerentscheidung, Grenze je Nutzer | Job-IDs, Bestätigungen |
| PHP-App -> Browser (Initiator, Admin) | feste Texte, Bool-Felder | Gründe, Hinweise |
| PyPI / PyTorch-Index / Debian -> Image; Internet -> CI | Lieferkette, Modell-Downloads, Paketwanderung | Code, Modelle |
| Build -> Registry; Registry-Tag -> Betreiber; Bau-Zwischenspeicher -> main | nur runtime, nur geprüfte Bauten | Image |
| CI-Lauf -> öffentliches Log und Artefakt | Kanarienwerte, Messdateien, Bildschirmfotos | Attrappen, Messwerte |
| Messaufbau -> laufende Suite / Runner | Flut nur im gedeckelten Container | Verfügbarkeit der CI |

---

## Threat Register

*Status: open / closed. Disposition: mitigate (Umsetzung nötig), accept (dokumentiertes Restrisiko), transfer (Dritter).*

### Vorprüfung, Bereiniger, Parser (intake, workers)

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-02-08 | DoS | ZIP-Bombe, Eintragsflut; Korpus legt Container lahm | mitigate | Zentralverzeichnis vor ZipFile zählen, Summe/Rate/Mitglied deckeln; Herzschlag nach dem Korpus | `src/intake/zipcheck.py:117-145,268,342-343`; `tests/test_corpus.py:126` | closed |
| T-02-09 | Tampering | Doppelnamen, Traversal, Vorspann, Overlap | mitigate | Normalisierung mit Kollisionsprüfung, _is_traversal, Offset-0- und Overlap-Prüfung | `src/intake/zipcheck.py:99-114,276,285` | closed |
| T-02-10 | Info Disclosure | XXE, Parameter-Entität | mitigate | resolve_entities=False, no_network, load_dtd=False, DOCTYPE -> unsafe_content | `src/intake/xmlcheck.py:32,46-49,60` | closed |
| T-02-11 | DoS | PDF-Bomben (Seiten, Objekte, Pixel, Flate) | mitigate | Deckel aus limits.py vor jedem Dekodieren | `src/intake/pdfcheck.py:67-73,87,99,105` | closed |
| T-02-12 | Spoofing | Polyglot, falsch benannt | mitigate | Magic an Offset 0, Vorspann = damaged, Abweichung = wrong_type | `src/intake/magic.py:58-81` | closed |
| T-02-13 | Info Disclosure | externe Bezüge (Rels, Template, Felder, altChunk, xlink), Nachladen durch LibreOffice | mitigate | Entfernen vor LibreOffice; LO-Profil Link=2/Field=false/BlockUntrustedRefererLinks/DisableActiveContent; soffice nur auf bereinigter Kopie; Netzbeweis | `src/intake/sanitize.py:9-19,272-314,409`; `src/workers/lo_profile/registrymodifications.xcu:18-19,25-26`; `src/runner/runner.py:500-501`; `tests/test_lo_network.py:529-562` | closed |
| T-02-14 | EoP | Makros, Basic, ActiveX, OLE, Ereignisse | mitigate | Teile entfernt, Content-Type zurückgesetzt, macros_removed; DisableMacrosExecution, MacroSecurityLevel 3, DisablePythonRuntime; Markierungsdatei darf nicht entstehen | `src/intake/sanitize.py:61-70,97-99,281,325-335`; `registrymodifications.xcu:16-17,20`; `tests/test_lo_network.py:27-28,80` | closed |
| T-02-35 | Info Disclosure | verschlüsseltes DOCX/ODT als defekt missdeutet | mitigate | CFB EncryptedPackage und ODF encryption-data -> encrypted_document | `src/intake/magic.py:51,97-106`; `src/intake/zipcheck.py:77,304-314,350-353` | closed |
| T-02-42 | DoS | Billion Laughs, huge_tree | mitigate | huge_tree=False, DOCTYPE-Ablehnung, Teilgrößen-Deckel | `src/intake/xmlcheck.py:48,75` | closed |
| T-02-43 | Info Disclosure | PDF-Strom mit /F | mitigate | -> damaged | `src/intake/pdfcheck.py:96-97` | closed |
| T-02-47 | Tampering | Bereiniger erzeugt neue Gefahr | mitigate | Ausgabe erneut durch zipcheck, xmlcheck, imagecheck | `src/intake/sanitize.py:162-164` | closed |
| T-02-28 | Info Disclosure | gemeinsames LO-Profil mit Dokumentresten | mitigate | Profil je job_id, danach gelöscht | `src/workers/soffice.py:154-165,325` | closed |
| T-02-15 | Tampering | manipulierte Kind-Antwort | mitigate | genaue Schlüsselmenge, Wortliste, Bereiche, strenge bools, sonst damaged | `src/runner/runner.py:759-803` | closed |
| T-02-49 | EoP | Parser im Serverprozess | mitigate | sniff entfernt, AST-Test: runner importiert keinen Parser | `tests/test_runner.py:1119-1131` | closed |
| T-02-19 | Repudiation | Signatur fällt still weg | mitigate | signed-Flag; confirm vor jeder Analyse; Events signature_notice/signature_confirmed | `src/intake/pdfcheck.py:79,140-146`; `src/runner/runner.py:481-484`; `php/lib/Db/JobEventMapper.php:31,33`; `php/lib/Service/JobService.php:343,354` | closed |
| T-02-27 | Repudiation | Besitzerschutz still verloren | mitigate | ownerProtectionDropped im Ack -> Protokoll; Hinweis an der Karte | `src/runner/runner.py:492`; `php/lib/Service/JobService.php:216,385`; `php/src/ReviewPlaceholder.vue:124` | closed |

### Sandbox: Jail, seccomp, Landlock, Profile, Wächter

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-02-01 | Info Disclosure | /proc/1/environ (APP_SECRET) über ptrace oder /proc | mitigate | seccomp sperrt ptrace/process_vm_*; PR_SET_DUMPABLE=0 als erste Handlung von main(); Landlock ohne /proc; Containertest mit Kanarie | `src/sandbox/seccomp.py:143-146`; `src/main.py:99,195`; `src/sandbox/profiles.py:43-52`; `tests/test_jail_container.py:269,284` | closed |
| T-02-02 | Info Disclosure | /frpc.toml, client.key, frpc-Umgebung | mitigate | Landlock-Leseliste ohne diese Pfade; frpc 0711 (D-02-14); A1 gemessen | `src/sandbox/profiles.py:9-12,43-52`; `backend/Dockerfile:37-38`; `M:3,1019` a1_frpc_environ=denied (Lauf 46253756805); Restwirkung unjailed in AR-02-08 (`AR:166-168`) | closed |
| T-02-03 | Info Disclosure | state.db, fremde Auftragsordner | mitigate | Schreiben nur unter work/, Lesen nur Profilpfade; Test je Profil | `src/sandbox/jail.py:122-127,146-147`; `tests/test_jail_container.py:10-11,284` | closed |
| T-02-04 | Info Disclosure | Netzaufruf aus Kind oder Server (SSRF, Ausleitung) | mitigate | seccomp EACCES auf INET/INET6/PACKET/NETLINK (maskiert), connect in jedem Profil, adressierte Sendewege; Landlock ab ABI 4 TCP; fail closed für DOCX/ODT ohne Schicht; Server-Stolperdraht; Netzbeweis --network none plus Mitschnitt | `src/sandbox/seccomp.py:127,393-400,360-365`; `src/sandbox/profiles.py:134-175` (deny_connect=True alle sechs); `src/sandbox/landlock.py:127`; `src/runner/runner.py:429-457`; `src/main.py:129,196`; `wf/sandbox.yml:186,205,236,275,440`; Läufe 49612823819 (L-02-19), 48879865787 (L-02-04), 49149333774 (ocr) | closed |
| T-02-05 | DoS | Ressourcenflut: Endlosschleife, Speicher, Gabelflut, Signale, Dekodierbombe, Wiederholung, OOM-Opfer | mitigate | rlimits je Profil ohne NPROC; Wanduhr + killpg; Gruppenwächter; Signalfenster; RLIMIT_AS soffice 2304/detect 9728 MiB; Summengrenze je Nutzer; oom_score_adj=1000 | `src/sandbox/jail.py:156-166,174,201-215`; `src/workers/child.py:271-283,329`; `src/sandbox/groupwatch.py:73,86,176`; `src/sandbox/seccomp.py:331-336`; `src/sandbox/profiles.py:149-175`; `php/lib/Service/JobService.php:139-145`; Läufe 48994039492, 49099875903, 49241106942, 49505624309, 49574675230, 49637224913; Restwirkungen AR-02-01/10/11/12/17 | closed |
| T-02-06 | DoS | Zombies (PID 1, Tests) | mitigate | reap_group nach jedem Kind, Subreaper, nie waitpid(-1) | `src/sandbox/reaper.py:28-53`; `src/main.py:101`; `tests/test_spawn_gate.py:1,152-153`; `tests/test_jail_container.py:387,493` | closed |
| T-02-07 | DoS / Tampering | preexec_fn-Deadlock; Jail-Startweg, Schicht nicht ladbar | mitigate | Jail als eigenes Programm mit execv, kein preexec_fn; Exit 71 an einer Stelle abgebildet | `src/sandbox/jail.py:111-119,184-190`; `src/workers/child.py:264-271`; `tests/test_jail.py:398-403`; `src/runner/runner.py:173-179,535` | closed |
| T-02-41 | EoP | Prozessstart im Server umgeht die Sandbox | mitigate | Spawn-Gate: Start nur in child.py, exec nur im Jail | `tests/test_spawn_gate.py:1` | closed |
| T-02-53 | DoS | LibreOffice ohne Adressraumdeckel | mitigate | RLIMIT_AS aus Messung (2304 MiB) | `src/sandbox/profiles.py:141-152` | closed |
| T-02-54 | DoS | Gabelflut im Fenster zwischen zwei Zählungen | accept | Fenster POLL_S plus Zählzeit, gemessen | AR-02-01 Nachtrag `AR:51` Punkt (1); Lauf 48994039492 | closed |
| T-02-55 | DoS | Abfragekosten des Wächters im Server | mitigate | Zählung mit früher Abbruchgrenze in asyncio.to_thread, Takt 0,25 s, Herzschlag gemessen | `src/sandbox/groupwatch.py:86,106,176`; `AR:46,50` (Herzschlag 7 bis 11 ms, Lauf 48994039492) | closed |
| T-02-56 | DoS | Fehlauslösung im Normalbetrieb | mitigate | GROUP_LIMIT 64, zwölffach über Normalspitze 5; Produktweg- und Empfindlichkeitskontrolle | `src/sandbox/groupwatch.py:73`; `AR:47-50` (l_02_01_product_watch, l_02_01_sensitivity) | closed |
| T-02-61 (02-26) | DoS | Wächter verliert Sicht oder endet mit Ausnahme | mitigate | None statt 0 bei Sichtverlust; Sichtverlust, Ausnahme, Überschreitung -> Gruppen-Kill; nie Erfolg nach Eingriff | `src/sandbox/groupwatch.py:106-132,176-186`; `src/workers/child.py:288-295,307-311` | closed |
| T-02-62 (02-26) | DoS | Gabel-und-Ende-Kette unter der Schwelle | accept | RLIMIT_CPU und Wanduhr mit Gruppen-Kill bleiben wirksam | AR-02-01 Nachtrag `AR:51` Punkt (2), l_02_01_churn_* (Lauf 48994039492) | closed |
| T-02-63 (02-27) | DoS | tkill als Umweg um das Fenster | mitigate | tkill in SIGNAL_SYSCALLS, Referenzlisten-Test | `src/sandbox/seccomp.py:173`; `tests/test_seccomp.py:414` | closed |
| T-02-64 | DoS | prlimit64 auf Server oder frpc | mitigate | jede pid außer 0 -> EPERM | `src/sandbox/seccomp.py:186,339-350`; `l_02_03_limits_*` (Lauf 49099875903, `M:3253`) | closed |
| T-02-65 | DoS | fcntl F_SETOWN/F_SETOWN_EX auf fremden Prozess | mitigate | beide Befehle maskiert verweigert | `src/sandbox/seccomp.py:193-204,351-357` | closed |
| T-02-66 | DoS | pidfd-Weg | mitigate | pidfd_send_signal/open/getfd ohne Bedingung verweigert | `src/sandbox/seccomp.py:178,337-338` | closed |
| T-02-57 | DoS | Filter zu scharf (eigene Nachfahren, kill(0)) | accept | fail closed gewollt; Produkttore soffice/detect grün | `src/sandbox/seccomp.py:62-65` (RESIDUAL); AR-02-03 `AR:93`; Lauf 49099875903 | closed |
| T-02-58 | Tampering | fremde pid nach Umlauf im Fenster | accept | nur nach Umlauf; Landlock ab ABI 6 schließt es | `src/sandbox/seccomp.py:61`; AR-02-03 `AR:93`; l_02_03_pid_window | closed |
| T-02-67 | Info Disclosure | socket() mit oberen Bits im Familienargument | mitigate | maskierter Vergleich 0xFFFFFFFF | `src/sandbox/seccomp.py:130,393-396`; vorher Lauf 49590870030 (fe88d9b), nachher Lauf 49612823819 (f3a5ff4) | closed |
| T-02-68 | Info Disclosure | sendto mit Adresse, sendmsg, sendmmsg (UDP ohne connect) | mitigate | verweigert mit EACCES | `src/sandbox/seccomp.py:135-140,360-365,405`; Kanarienserver 0 Datagramme (Lauf 49612823819) | closed |
| T-02-69 | Info Disclosure | write/send auf geerbtem Socket | accept | kein Kind erbt einen Socket | `src/sandbox/seccomp.py:88-92`; `src/workers/child.py:268-270`; AR-02-19 Owner "Annehmen" `AR:374` | closed |
| T-02-59 | DoS | OOM-Killer trifft Server oder pytest statt Kind | mitigate | oom_score des Kindes über Server und pytest je Lauf gelesen; Außenblick mit if: always(); Kernel-Opfertabelle als Tor | `wf/sandbox.yml:310-331,381-400`; `ci/oom_records.py`; `tests/test_container_detect_memory.py:956`; Lauf 49505624309 (killed=child, OOM-RECORDS child=1 other=0) | closed |
| T-02-60 | DoS | Messaufbau reißt Suite oder Runner mit | mitigate | eigener Container sbx-mem mit --memory/--memory-swap, -k memflood, Ausschluss im Hauptlauf, Gate | `wf/sandbox.yml:265,275,299`; `tests/test_workflows.py:1287-1288` | closed |
| T-02-61 (02-41) | DoS | oom_score_adj macht das Kind auch bei Host-Druck zum Opfer; Reclaim-Fenster nach Kindstod | accept | bewusste Priorität, Auftrag endet im bekannten Fehlerweg, wiederholbar | AR-02-12 Nachtrag `AR:263` (Läufe 49468163245, 49474961060, 49495181863); Owner-Entscheide `AR:255-260` | closed |
| T-02-62 (02-41) | EoP | übernommenes Kind senkt seinen oom_score_adj | mitigate | Setzen vor Landlock, Landlock sperrt /proc danach; Profilprobe in sechs Profilen, ungejailte Gegenprobe | `src/sandbox/jail.py:14-24,174-183`; `src/sandbox/profiles.py:43-52` (kein /proc); `tests/test_container_detect_memory.py:956,1019`; Lauf 49505624309; Restwirkung ohne Landlock `AR:264` | closed |
| T-02-63 (02-41) | Tampering | Setzen scheitert still | mitigate | Rücklesen, Abweichung oder OSError -> Exit 71 vor exec | `src/sandbox/jail.py:184-185,201-215`; `tests/test_jail.py:215,223` | closed |
| T-02-26 | Repudiation | geminderte Isolation oder Restrisiko bleibt unbemerkt bzw. ohne Owner-Entscheid | mitigate | (02-03) available()/abi_version() melden unavailable, Fehler nach Probe wirft; (02-08) Exit 71; (02-14/02-20) Probe, /status, mark_jail_failed, Admin-Banner; (02-27) landlock_scope unter ABI 6; (02-29) DOCX/ODT fail closed; (02-31) protection_broken; (02-26/28/40/41) Messwerte im Lauf; **(02-25) jede AR einzeln vom Owner entschieden, offene ARs blockieren** | Code-Facetten belegt: `src/sandbox/seccomp.py:275-294`; `src/sandbox/landlock.py:155-165`; `src/sandbox/jail.py:184-190`; `src/sandbox/probe.py:72,101`; `src/runner/runner.py:429,535,624-626`; `php/lib/Service/ExAppService.php:112,168-185`; `php/templates/admin.php:142-155`; `php/tests/Unit/ExAppServiceTest.php:150-157`; Läufe 48994039492, 49241106942, 49505624309 (`M:6376` rung_1_0_over_runs), 49590870030/49612823819. **Facette 02-25 erfüllt am 16.12.2026:** Owner-Entscheid "Annehmen" zu den 02-34-Restwirkungen, als Nachtrag 16.12.2026 in `02-ACCEPTED-RISKS.md` AR-02-10 eingetragen (Deckel belegt, stilles Verwerfen und Unter-Deckel-Last akzeptiert, neue Neubewertungsbedingung Prüfseiten-Phase) | CLOSED |

### Server, Offline-Betrieb, Logs

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-02-20 | Info Disclosure | Log-Pfade, Parser-Meldungen | mitigate | nur Literal-Meldungen und erlaubte Schlüssel; Kinder schreiben auf DEVNULL | `tests/test_log_calls.py:27-40,154`; `src/logs.py:43-44`; `src/workers/child.py:268-270` | closed |
| T-02-21 | Info Disclosure | tldextract-PSL, HF-Telemetrie | mitigate | suffix_list_urls=(), Offline-ENV im Image und im Prozess, Positivkontrolle | `src/offline.py:41-45,61`; `backend/Dockerfile:153-155`; `tests/test_offline.py:168` | closed |
| T-02-22 | Info Disclosure / EoP | GLiNER2API, from_pretrained mit Repo-ID | mitigate | AST-Gate, HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE, Tripwire; Laden aus absolutem Pfad laut Plan erst Phase 8 | `tests/test_offline.py:253,274,278`; `src/offline.py:41-42,65-73`; `backend/Dockerfile:154-155`; `tests/profile_work.py:326-328` | closed |
| T-02-44 | DoS | Audit-Hook im Server bricht die Nextcloud-Verbindung | mitigate (ersetzt accept aus 02-10) | Ausnahme genau für Wirt und Port aus nc.nextcloud_target, Neuauflösung ohne Zwischenspeicher | `src/offline.py:162-254`; `src/main.py:119-129,196`; `tests/test_server_guard.py:113-242`; Lauf 48879865787 (gap_l_02_04) | closed |
| T-02-90 | Spoofing | fremder Wirt auf erlaubter IP, veränderte NEXTCLOUD_URL | accept | wer die Umgebung setzt, kontrolliert den Container | `src/offline.py:244`; `02-33-SUMMARY.md:191`; Richtung Owner AR-02-04 `AR:110` | closed |
| T-02-91 | Info Disclosure | Wächtermeldung nennt Host, Port, URL | mitigate | nur Schlüssel where mit festen Wörtern | `src/main.py:107-116`; `tests/test_log_calls.py:40`; Negativ-grep `raw/02-33-server-guard.log`: 8 Zeilen "network blocked", 0 mit Adresse | closed |
| T-02-100 | DoS | Testprozess erbt den Hook | mitigate | Installation nur in main.py, autouse-Fixture, AST-Gate mit Aufruferliste | `src/main.py:119-129`; `tests/conftest.py:27,61,83`; `tests/test_server_guard.py:341,369-375` | closed |

### PHP-App, Routen, Oberfläche

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-02-16 | Info Disclosure | E2E-Datei würde verarbeitet | mitigate | inE2eFolder vor dem Start, fail closed bei Ausnahme; Test an echter Instanz | `php/lib/Service/FileAccess.php:104-122`; `php/lib/Service/JobService.php:121-123`; `ci/refusals.sh:13` | closed |
| T-02-17 | DoS | SSE-Instanz lehnt alles ab | mitigate | nur Ordner-Flag zählt | `php/lib/Service/FileAccess.php:113`; `php/tests/Unit/FileAccessTest.php:177` | closed |
| T-02-18 | EoP / Spoofing | confirm/decline (IDOR, CSRF) | mitigate | recheckMember/forMember, 404 ohne Unterscheidung, CSRF aktiv (kein NoCSRFRequired auf POST), axios mit requesttoken | `php/lib/Controller/ReviewController.php:206-260`; `php/src/ReviewPlaceholder.vue:190,556-568`; `ci/rights.sh` | closed |
| T-02-32 | Tampering | Ack-Flags außerhalb des Bereichs | mitigate | Typ- und Bereichsprüfung, 400 | `php/lib/Controller/QueueController.php:47,204-240,332-341` | closed |
| T-02-48 | Tampering | confirm aus falschem Status | mitigate | nur aus Status Confirm, sonst 409 | `php/lib/Controller/ReviewController.php:254-256`; `php/lib/Service/JobService.php:352,485-488` | closed |
| T-02-45 | Tampering | SQL-Injektion in hasAction | mitigate | Named Parameters, Aktion gegen geschlossene Liste | `php/lib/Db/JobEventMapper.php:77,88-96` | closed |
| T-02-36 | Tampering | Reason/Status-Drift Python vs PHP | mitigate | Lockstep-Tests | `tests/test_php_schema.py`; `tests/test_model.py`; `php/tests/Unit/ModelTest.php` | closed |
| T-02-37 | Info Disclosure | Protokoll-Aktionen | mitigate | feste Wörter, Gate mit Selbsttest | `tests/test_php_schema.py:222,238`; `php/lib/Db/JobEventMapper.php:47-51,77` | closed |
| T-02-30 | Tampering / XSS | Anzeige des Grundes | mitigate | switch auf feste Übersetzungen, kein v-html, default-Text | `php/src/ReviewPlaceholder.vue:335-379`; grep `v-html` über `php/src` und `php/templates`: 0 Treffer | closed |
| T-02-33 | Info Disclosure | Ablehnungstexte mit Dateiinhalt | mitigate | nur freigegebene feste Sätze ohne Name, Pfad, Wert | `php/src/ReviewPlaceholder.vue:335-379`; `02-TEXTS.md` | closed |
| T-02-50 | Tampering / XSS | Container-Antwort im Admin-Bereich | mitigate | nur feste Wörter, Texte serverseitig mit p(), JS setzt nur hidden und textContent | `php/templates/admin.php:58,124-155`; `php/src/admin.ts:57,93-98,114`; `php/tests/Unit/AdminSettingsTest.php:190` | closed |
| T-02-52 | Info Disclosure | Benachrichtigung je Ablehnung | mitigate | Vorprüfungs-Ablehnungen benachrichtigen nicht (Quick 261118-hs4) | `php/lib/Model/Reason.php:75-88`; `php/lib/Service/JobService.php:303-309`; `ci/refusals.sh:20` | closed |
| T-02-70 | EoP | LibreOffice-Importfilter auf Host ohne Schicht | mitigate | fail closed vor dem Download, Test mit Positivkontrolle | `src/runner/runner.py:131-138,429-457`; `tests/test_runner.py:565,585`; `tests/test_container_ar_risks.py:798` | closed |
| T-02-71 | Info Disclosure | Ablehnungstext verrät Host-Details | mitigate | Text ohne Kürzel und Hostzustand | `php/src/ReviewPlaceholder.vue:376-377` | closed |
| T-02-72 | DoS | PDF-Weg bleibt auf Host ohne Schicht offen | accept | Hauptweg ohne LibreOffice, Admin-Banner | Owner "pdf-offen" `02-29-SUMMARY.md:44,73`; `src/runner/runner.py:431-453`; AR-02-02 Restwirkung `AR:65` | closed |
| T-02-73 | Info Disclosure | Statusfeld verrät fremde Datei | mitigate | view() nur für den Initiator, nur Bool | `php/lib/Service/JobService.php:185-187,216` | closed |
| T-02-74 | Info Disclosure | Nutzertext verrät fehlende Schicht | mitigate | Text ohne Schicht, Exit-Code, Host | `php/src/ReviewPlaceholder.vue:343-344` | closed |
| T-02-75 | DoS | jeder Auftrag scheitert bis zum Neustart | accept | fail closed gewollt | AR-02-09 Restwirkung `AR:181`, Owner `AR:183` | closed |
| T-02-76 | Info Disclosure | Zählung über fremde Aufträge | mitigate | eq initiator_uid in beiden Abfragen | `php/lib/Db/JobMapper.php:294,314` | closed |
| T-02-77 | DoS | Grenze sperrt ehrlichen Nutzer aus | accept | nur DOCX/ODT, Fenster endet von selbst | Owner 13.12. `02-32-SUMMARY.md:33,51,121` | closed |
| T-02-80 | DoS | Restbelegung bis drei Dateien je Stunde | accept | bewusst gewählt | Owner "summe-drei" 13.12. `02-32-SUMMARY.md:33`; `php/lib/Service/JobService.php:69-70` | closed |

### Lieferkette, Image, CI, Tests

| Threat ID | Category | Component | Disposition | Mitigation | Evidence | Status |
|-----------|----------|-----------|-------------|------------|----------|--------|
| T-02-SC | Tampering | uv lock / pyproject | mitigate | exakte Pins, Hashes im Lock, torch nur aus CPU-Index, pip-audit | `backend/pyproject.toml:100-108`; `backend/uv.lock` (651 sha256-Zeilen); `tests/test_dependencies.py:158`; `wf/security.yml:61-62` | closed |
| T-02-34 | Info Disclosure | gliner2[local], torch von PyPI | mitigate | Extra-Gate und Index-Gate | `tests/test_dependencies.py:149,158` | closed |
| T-02-23 | Tampering | Teststufe in der Registry | mitigate | target: runtime in Push-Actions, push: false/load: true im Sandbox-Lauf, Gate mit Selbsttest | `wf/docker.yml:86`; `wf/sandbox.yml:89-90`; `tests/test_dockerfile.py:147,154` | closed |
| T-02-24 | Tampering | Actions-Lieferkette | mitigate | SHA-Pins, permissions contents: read, keine Secrets im Sandbox-Lauf | `tests/test_workflow_pins.py:283-295`; `wf/sandbox.yml:28-29` (grep `secrets.`: 0) | closed |
| T-02-25 | Tampering | Modell-Downloads | mitigate | feste URLs mit Commit, Host-Allowlist auch bei Weiterleitung, sha256, .tmp + os.replace | `ci/fetch_models.py:35,47-58,73-87,127` | closed |
| T-02-38 | Tampering | start.sh-Drift | mitigate | sha256-Gate | `tests/test_dockerfile.py:124-129` | closed |
| T-02-29 | Tampering | Korpus-Binärdateien im Repo | mitigate | nur Erzeuger, Selbsttest | `tests/test_ci_corpus.py:74` | closed |
| T-02-39 | DoS | Erzeuger sprengt Runner-Speicher | mitigate | blockweises Schreiben | `ci/make_corpus.py:13,52,179` | closed |
| T-02-40 | Repudiation | Korpus prüft sich mit der Umsetzung | mitigate | Selbsttest ohne intake | `tests/test_ci_corpus.py:85` | closed |
| T-02-31 | Repudiation / Info Disclosure | Push falscher Commits | mitigate | Owner-Freigabe je SHA, test_public_artifacts.py | `tests/test_public_artifacts.py`; Freigaben z. B. `02-34-SUMMARY.md:104` | closed |
| T-02-46 | Info Disclosure | Kanarienwerte in CI-Logs | mitigate (ersetzt accept aus 02-12) | Antwort nur Wörter und Hashes, ::add-mask::, ein Leseort, Fälschungen nur mit Wörtern | `wf/sandbox.yml:60-75`; `tests/canaries.py:75-81`; `tests/test_jail_container.py:584`; Lauf 48936382421 (gap_l_02_15) | closed |
| T-02-97 | Info Disclosure | Werte aus github.run_id ableitbar | mitigate | openssl rand -hex 16, Gate gegen Herleitung | `wf/sandbox.yml:69-71`; `tests/test_workflows.py:1192,1252` | closed |
| T-02-98 | Repudiation | Hash-Antwort macht Test blind | mitigate | Positivkontrolle control=read, canary_hits | `tests/test_jail_container.py:15,28,544` | closed |
| T-02-103 | Info Disclosure | Klartextvergleich im Pytest-Diff | mitigate | matches_environment mit Digests, mismatch_message | `tests/canaries.py:75-81`; `tests/test_container_smoke.py` (2 Aufrufe) | closed |
| T-02-51 | Repudiation | Test sieht Leck nicht; LO-Tor nie gelaufen | mitigate | Positivkontrollen; docker.yml-Lauf am gepushten Digest | `tests/test_lo_network.py:562`; Lauf 49567409866 (e48e92f, gap_l_02_14, `M:6394`), AR-02-14 `AR:303` | closed |
| T-02-96 | Tampering | Zweiglauf verschiebt :dev | mitigate | merge-Job nur auf main und Tags, Gate | `wf/docker.yml:178-182`; `tests/test_dockerfile.py:416` | closed |
| T-02-104 | Tampering | Zweiglauf überschreibt Bau-Zwischenspeicher | mitigate | cache-to nur auf main und Tags | `wf/docker.yml:92`; `tests/test_dockerfile.py:416-451` | closed |
| T-02-107 | Repudiation | LO-Version aus Zwischenspeicher | accept | lo_layer_cached gemessen | AR-02-14 Nachtrag `AR:303` (lo_layer_cached=nein, Lauf 49567409866) | closed |
| T-02-94 | EoP | Tesseract vergrößert Angriffsfläche | accept | drei Sprachpakete, kein OCR-Produktweg | Owner 11.12. AR-02-13 `AR:279,281`; `backend/Dockerfile:86-93`; `02-35-SUMMARY.md:194` | closed |
| T-02-95 | Repudiation | falsch grün nach Tesseract-Paketwechsel | mitigate | exakte Pins, OCR-GATE am gepushten Digest | `backend/Dockerfile:93`; `tests/test_dockerfile.py:290-294`; `ci/soffice_gate.py:165`; `M:6414,6428` (Lauf 49567409866) | closed |
| T-02-102 | Repudiation | Messwert ohne Aussage (OCR) | mitigate | /proc-Abtastung 5 ms, fd_readable, net_statement | `tests/proc_sample.py`; `M:4748,4775` (Lauf 49149333774) | closed |
| T-02-92 | DoS | Bombe belegt den einzigen Arbeitsprozess | accept | höchstens 120 s je Datei, keine Reste | AR-02-10 Restwirkung `AR:196`, Owner `AR:198` | closed |
| T-02-93 | Repudiation | falsch grün bei der Bombenmessung | mitigate | Gate "Kind lief wirklich", Gegenstück je Trägerform, cap_effective aus VmPeak | `tests/test_container_bombs.py:13-40`; Lauf 49637224913 (gap_l_02_10, `M:10431`) | closed |
| T-02-101 | Repudiation | Gegenprobe mit dem Werkzeug der Umsetzung | mitigate | zweiter Weg mit Positivkontrolle | `tests/test_container_bombs.py:29`; `02-34-SUMMARY.md:94` | closed |
| T-02-106 | Repudiation | Gegenstück-Gate falsch rot, Messrauschen | mitigate | Gegenstücke mit Raster, Marge 10 % und 20 MiB | `tests/test_container_bombs.py:13-17` | closed |
| T-02-99 | Repudiation | falscher Grund im Mehrkern-Fall | mitigate | Klassifikation am Runner, Gegenkontrolle, Owner-Entscheid | `tests/test_container_oom_corner.py`; Lauf 49574675230 (gap_l_02_17, `M:6446`); AR-02-17 Weg A `AR:349` | closed |
| T-02-105 | Repudiation | Messwert als Erreichbarkeitsbeweis gelesen | mitigate | Felder substitute und does_not_prove, Fall 4 mit echtem LibreOffice | `tests/test_container_oom_corner.py:18,35,44-55`; `M:6446ff` (does_not_prove) | closed |
| T-02-78 | Info Disclosure | Bildschirmfoto trägt Inhalt oder Kanarie | mitigate | expectNoCanary vor jedem Bild | `ci/playwright/review.spec.ts:111,337,383` | closed |
| T-02-79 | Repudiation | Karte abgenommen, die niemand sah | mitigate | Raster-Tor, fehlendes Bild bricht CI | `tests/test_playwright_contract.py:493,576` | closed |
| T-02-81 | Repudiation | Ausweichkarte als neue Karte abgenommen | mitigate | Zusicherung auf Titel und Abhilfe, Vollständigkeitstor REFUSAL_TEXTS | `tests/test_playwright_contract.py:17-18,347-390` | closed |

---

## Accepted Risks Log

Die Owner-Entscheide stehen vollständig in `02-ACCEPTED-RISKS.md` (17 ARs, AR-02-18 frei). Hier nur die Zuordnung der accept-Dispositionen des Registers.

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-02-01 (Nachtrag) | T-02-54, T-02-62 (02-26) | Abtastfenster des Wächters und Gabel-und-Ende-Kette bleiben, begrenzt durch RLIMIT_CPU und Wanduhr | Owner | 11.12.2026, Nachtrag 12.12.2026 |
| AR-02-02 | T-02-72 | PDF-Weg ohne LibreOffice bleibt auf Host ohne Schicht offen (Owner "pdf-offen" in 02-29) | Owner | 11.12.2026 |
| AR-02-03 (Nachtrag) | T-02-57, T-02-58 | Fail closed bei eigenen Nachfahren; pid-Umlauf | Owner | 11.12.2026, Nachtrag 13.12.2026 |
| AR-02-04 | T-02-90 | fremder Wirt auf erlaubter IP; Umgebung gehört dem Betreiber | Owner (Richtung "Hook mit Ausnahme") | 11.12.2026 |
| AR-02-09 | T-02-75 | jeder Auftrag scheitert bis zum Neustart (fail closed) | Owner | 11.12.2026 |
| AR-02-10 | T-02-92 | Bombe belegt den Arbeitsprozess höchstens 120 s | Owner | 11.12.2026; Messbefund 02-34 angenommen 16.12.2026 (Nachtrag in AR-02-10) |
| AR-02-11 / 02-32 | T-02-77, T-02-80 | Summengrenze 3 je Stunde, Restbelegung bis sechs Minuten | Owner ("summe-drei", "Freigeben") | 13.12.2026 |
| AR-02-12 (Nachtrag) | T-02-61 (02-41) | oom_score_adj 1000 macht das Kind zum bevorzugten Opfer; Reclaim-Fenster | Owner | 14.12. und 15.12.2026 |
| AR-02-13 | T-02-94 | Tesseract im Image ohne OCR-Produktweg | Owner ("Tesseract vorziehen") | 11.12.2026 |
| AR-02-14 (Nachtrag) | T-02-107 | LO-Version aus Zwischenspeicher, gemessen nein; Update zwischen zwei Torläufen ungeprüft | Owner | 15.12.2026 |
| AR-02-19 | T-02-69 | write/send auf geerbtem Socket; kein Kind erbt heute einen | Owner ("Annehmen") | 15.12.2026 |

*Akzeptierte Risiken tauchen in späteren Audits nicht wieder auf, solange ihre Bedingung für Neubewertung nicht eintritt.*

---

## Open Threats

| Threat ID | Category | Was fehlt | Gesucht in | Abhilfe |
|-----------|----------|-----------|-----------|---------|
| ~~T-02-26 (Facette Plan 02-25)~~ erledigt 16.12.2026, siehe Register | Repudiation | Owner-Entscheid zu den Restwirkungen, die Plan 02-34 für AR-02-10 gemessen hat (Lauf 49637224913, 93ace5b): SVG-use-Bombe endet am Deckel nach rund 12 s als render_failed; EMF 28.000² belegt unter dem Deckel rund 1,1 GB zusätzlich und rund 25 s und endet als review; EMF 50.000² wird von LibreOffice **still verworfen**, das Ergebnis-PDF hat das Bild nicht und die Prüfseite zeigt die Lücke nicht. `02-34-SUMMARY.md:155`: "die Übernahme ist Owner-Sache". | `02-ACCEPTED-RISKS.md` AR-02-10 (`AR:187-200`, kein Nachtrag), Übersicht `AR:20` ("entschieden 11.12."), `02-34-SUMMARY.md:132-155`, `.planning/STATE.md:30` | Owner entscheidet den Befund aus 02-34 einzeln (annehmen oder nachbessern) und trägt ihn als Nachtrag 15.12. in AR-02-10 ein; danach `/gsd:secure-phase 2` erneut |

---

## Unregistered Flags

| Flag | Quelle | Beschreibung | Einordnung |
|------|--------|--------------|------------|
| threat_flag: ci-sudo-read | `02-41-SUMMARY.md` Threat Flags; `wf/sandbox.yml:380-400` | Neuer Schritt liest `sudo dmesg`, `journalctl` und cgroup-Dateien des Runners und schreibt Prozessnamen und Pfade ins öffentliche Log | Owner-Entscheid 16.12.2026: bewusst akzeptiert (Diagnoseschritt bleibt, Entscheid vom 15.12. bestätigt): nur Runner-Diagnose, keine Produktdaten im Log; Neubewertung, falls der Schritt je Produktdaten loggen könnte |
| Stilles Verwerfen großer EMF-Bilder | `02-34-SUMMARY.md:136-141` | Ergebnis-PDF kann ein Bild der Quelle ohne Hinweis verlieren (Integrität der Ausgabe) | mit dem AR-02-10-Nachtrag vom 16.12.2026 als Restwirkung angenommen; eigener Punkt, sobald die Prüfseiten-Phase Nutzerhinweise plant |

---

## Hinweise ohne Blockerwirkung

- **ID-Kollision im Register:** T-02-61, T-02-62 und T-02-63 tragen in 02-26/02-27 und 02-41 verschiedene Bedrohungen. Hier getrennt geführt; künftige Pläne sollten neue IDs vergeben.
- **ARs ohne Nachtrag nach der Lückenrunde:** AR-02-02 (02-29), AR-02-04 (02-33), AR-02-07 (02-30), AR-02-09 (02-31), AR-02-11 (02-32) und AR-02-15 (02-37) nennen den umgesetzten Stand nicht; die Belege stehen in den SUMMARYs und im Code (siehe Register). AR-02-13 sagt "GESCHLOSSEN, bis auf das Produkttor"; das OCR-GATE ist in Lauf 49567409866 belegt (`M:6414,6428`).
- **Flutwächtertest mit Abtast-Wettlauf** (`deferred-items.md`, `tests/test_container_groupwatch.py:517`, Lauf 49637224913 amd64 Attempt 1): das Produkt hat richtig gehandelt (reason=over_limit, 0 Reste), das Tor des Tests hängt am Abtasttakt. Ursachenanalyse beim Owner offen.
- **`log_tail` mit rohen Steuerzeichen** in `l_02_12_outside.json` (`deferred-items.md`): Messdatei, kein Schutzthema.
- **T-02-22 für Phase 8:** das echte Erkennungskind muss `offline.configure()` aufrufen und nur aus absoluten Pfaden laden; `SAFE_ENV` (`src/workers/child.py:50-64`) trägt HF_HUB_OFFLINE/TRANSFORMERS_OFFLINE nicht.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-15 | 103 | 102 | 1 | gsd-security-auditor (secure-phase 2, Zustand B, Register aus der Planungszeit) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log (Verweis auf `02-ACCEPTED-RISKS.md`)
- [x] `threats_open: 0` confirmed (16.12.2026, nach Owner-Entscheid AR-02-10)
- [x] `status: verified` set in frontmatter (16.12.2026)

**Approval:** erteilt 16.12.2026. Audit 15.12.2026 (gsd-security-auditor, 103 Threats, 102 CLOSED); letzter offener Punkt T-02-26/AR-02-10 am 16.12.2026 per Owner-Entscheid "Annehmen" geschlossen, ci-sudo-read als akzeptiert verbucht. threats_total 103, threats_closed 103, threats_open 0.
