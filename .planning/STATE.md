---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: executing
stopped_at: "02-35 KOMPLETT (13.12., Push 0b39771 mit Owner-Freigabe 'push 0b39771'; Lauf 49149333774 conclusion success auf amd64 UND arm64). Tesseract exakt gepinnt im Image, erster echter Lauf im ocr-Jail: Merkwort erkannt, ms 2082/2202, vmpeak_kb 149256/151764 gegen den Deckel 1048576, samples 307/357 im 5-ms-Takt, fd_readable true, socket_fds_peak 0, address_space_limit des Kindes 1073741824 (also wirklich im Jail); Tesseract-Schicht 30216058/30803818 Byte, Gesamtgroesse 3985242999/3687106424 Byte. OFFEN aus diesem Plan: OCR-GATE am gepushten Digest laeuft nur in docker.yml, Beleg gehoert zu L-02-14 (Plan 02-36); Push des Buchfuehrungs-Commits braucht eine eigene Owner-Frage. FREIGEGEBENE ABWEICHUNG: proc_sample.py und test_proc_sample.py wurden nach der Spezifikation von 02-34 hier gebaut, 02-34 ueberspringt beide bei seiner Wiederaufnahme und baut nur noch die Bombenbauer. 02-34 RUHT weiter hinter den Sicherheitsfiltern des Modells. 02-25 Task 3 wartet weiter auf die Bilder aus 02-39. FREMDE BEFUNDE, in Versuch 1 des Laufs beide rot und in Versuch 2 auf identischem Code gruen, also sprunghaft: Gabelflut detect in test_container_groupwatch (250-ms-Takt des Testabtasters sah die Spitze nicht, Waechter selbst griff) und der Kanarien-Zaehler in test_server_guard. Zum Phasenabschluss offen: AR-02-02 und AR-02-15 neu fassen, AR-02-04-Befund eintragen, der ueberholte Kommentar am ocr-Profil in sandbox/profiles.py"
last_updated: "2026-12-13T20:35:00.000Z"
last_activity: 2026-12-13 -- 02-35 vollstaendig: Tesseract 5.5.0-1+b1 mit deu/eng/fra 1:4.1.0-2 exakt gepinnt ins Image, OCR-GATE als zweite Haelfte des Produkttors, PROFILE-WORK ocr als Gate mit Merkwort, Zeit und Spitzenspeicher aus der /proc-Abtastung des echten Kindes, IMAGE-LAYER je Schicht der Teststufe; gepusht als 0b39771, Lauf 49149333774 success auf beiden Architekturen, Messwert gap_l_02_13 verbucht
progress:
  total_phases: 15
  completed_phases: 1
  total_plans: 61
  completed_plans: 53
  percent: 7
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-11-07)

**Core value:** Eine Datei aus Nextcloud wird mit einem Klick lokal auf personenbezogene Daten geprüft; nach menschlicher Prüfung entsteht neben dem Original eine geschwärzte oder pseudonymisierte Kopie, in der nachweislich nichts Geschwärztes mehr steckt. Kein Inhalt verlässt den Server.
**Current focus:** Phase 2: Sicherer Dateieingang und Kindprozess-Sandbox

## Current Position

Phase: 2 of 15 (Sicherer Dateieingang und Kindprozess-Sandbox)
Plan: 33 of 40 in current phase (02-01 bis 02-24, 02-26, 02-27, 02-29, 02-30, 02-31, 02-32, 02-33, 02-35 und 02-37 abgeschlossen; 02-25 Task 1 und 2 erledigt, Task 3 wartet auf 02-39)
Status: Executing, Welle 14 abgeschlossen: 02-35 KOMPLETT (13.12., Commit 0b39771 plus Buchfuehrung, gepusht nach Owner-Freigabe "push 0b39771"). L-02-13 geschlossen bis auf das Produkttor am gepushten Digest, das zu L-02-14 gehoert. OFFEN in Welle 12: 02-34 ruht weiter hinter den Sicherheitsfiltern des Modells, baut bei Wiederaufnahme nur noch die Bombenbauer
Last activity: 2026-12-13 -- 02-35 gepusht und verbucht (Lauf 49149333774, beide Architekturen success); die zwei roten Tests aus Versuch 1 sind fremd und auf identischem Code in Versuch 2 gruen, also sprunghaft, nicht behoben und in raw/02-35-tesseract.log belegt

Progress: [██████████] 96%

## Performance Metrics

**Velocity:**

- Total plans completed: 0
- Average duration: -
- Total execution time: 0.0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| - | - | - | - |

**Recent Trend:**

- Last 5 plans: -
- Trend: -

*Updated after each plan completion*
| Phase 01 P02 | 35 min | 2 tasks | 16 files |
| Phase 01 P03 | 45 min | 3 tasks | 15 files |
| Phase 01 P04 | 35 min | 3 tasks | 10 files |
| Phase 01 P05 | 40 min | 3 tasks | 18 files |
| Phase 01 P06 | 10 min | 3 tasks | 17 files |
| Phase 01 P07 | 25 min | 3 tasks | 3 files |
| Phase 01 P08 | 30 min | 2 tasks | 7 files |
| Phase 01 P09 | 55 min | 3 tasks | 15 files |
| Phase 01 P10 | 45 min | 2 tasks | 12 files |
| Phase 01 P11 | 25 min | 2 tasks | 10 files |
| Phase 01 P12 | 30 min | 2 tasks | 5 files |
| Phase 01 P13 | 30 min | 1 tasks | 8 files |
| Phase 01 P14 | 40 min | 3 tasks | 13 files |
| Phase 01 P15 | 45 min | 3 tasks | 14 files |
| Phase 02 P02 | 60 min | 2 tasks | 5 files |
| Phase 02 P08 | 50 min | 2 tasks | 10 files |
| Phase 02 P09 | 40 min | 2 tasks | 4 files |
| Phase 02 P10 | 25 min | 2 tasks | 2 files |
| Phase 02 P11 | 35 min | 2 tasks | 7 files |
| Phase 02 P12 | 35 min | 2 tasks | 4 files |
| Phase 02 P13 | 45 min | 2 tasks | 4 files |
| Phase 02 P14 | 30 min | 2 tasks | 9 files |
| Phase 02 P15 | 30 min | 2 tasks | 5 files |
| Phase 02 P16 | 1 Tag | 2 tasks | 12 files |
| Phase 02 P17 | 60 min | 2 tasks | 9 files |
| Phase 02 P19 | ca. 60 min | 2 tasks | 6 files |
| Phase 02 P20 | ca. 15 min | 3 tasks | 17 files |
| Phase 02 P21 | 15 min | 2 tasks | 8 files |
| Phase 02 P22 | 75 min | 2 tasks | 8 files |
| Phase 02 P23 | 15 min | 2 tasks | 6 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- [Roadmap]: Projektmodus standard, Schichten mit Sicherheit zuerst; Sandbox vor Formaten, Positionsindex vor Markieren, Leck-Zoo und unabhängiger Prüfer vor echter Schwärzung
- [Roadmap]: "Workflow, Ablage, Rechtsgrundlagen, Protokoll" aus der Recherche in Phase 10 (Freigabe und Ablage) und Phase 11 (Rechtsgrundlagen und Protokoll) geteilt
- [Roadmap]: Phase 4 (Testsatz, Leck-Zoo) läuft begleitend ab Phase 1, fertig vor Abschluss von Phase 6
- [01-01]: Owner-Paketfreigabe 07.11.: alles wie gelistet, aber vue 3.5.44 und @playwright/test 1.64.1 (Cool-down); pymupdf 2.1 samt Pflichtabhängigkeiten und @nextcloud/dialogs 8.0.0 freigegeben
- [01-01]: Backend ohne Browser-Routen (leeres routes-Element), deploy-harp prüft unsignierten Zugriff auf /status negativ
- [01-01]: Env-Präfix bleibt PII_REDACTION_ (config.ENV_PREFIX); httpx nur einmal als Laufzeit-Pin
- [01-02]: Ein Auftrag zur Zeit über Sperrzeile pii_slot (bedingte UPDATE, Token-Rücklesen); QueueMapperTest gegen echte CI-DB, php.yml aktiviert die App vorher
- [01-03]: Kataloge php/l10n stehen (94 Einträge); PHP-Gates 1 bis 20 und Log-AST-Gate gelten ab jetzt für alle Pläne
- [01-04]: Download-Sperre fail closed in FileAccess; backendState prüft unter dem ersten aktiven Admin, ohne Admin kein Start
- [01-05]: Kindprozesse mit SAFE_ENV, eigener Gruppe und killpg; LibreOffice ungepinnt über trixie-security im Image
- [01-06]: nc.py ist einziger HTTP-Ort (auch Handshake über httpx); Antworten feldweise geprüft, ohne X-Pii-Etag kein Erfolg
- [01-06]: RAM-Bedarf render 512 MiB, soffice 1 GiB, Reserve 256 MiB vorläufig bis zur Messung
- [01-07]: Ganzzahlspalten NOT NULL, die mit dem Entity-Default 0 geschrieben werden, brauchen einen DB-Default (Entity-Setter überspringt gleiche Werte); phase-01 CI grün auf a1ace24
- [01-08]: Alle Zustandswechsel über JobService (Ereignis, Lease-Freigabe, Benachrichtigung ohne Parameter, purge nach Endzustand); erster Leser holt job_failed für repeatedly_stuck nach
- [01-09]: Frontend nur mit Owner-freigegebenen npm-Pins (keine direkte typescript-Abhängigkeit), npm immer mit --ignore-scripts; Admin-Banner serverseitig, admin.ts schaltet nur hidden
- [01-10]: Runner unterscheidet abgelehnten Bericht (Auftrag endet) von fehlender Antwort (ack bis dreimal); Gateway ohne Antwort ergibt kein ack, der Lease regelt die Wiederholung
- [01-11]: Admin-Sektion serverseitig mit sieben Bannern; Apps-Link nach AVS-Form (Orchestrator-Entscheid 3) in Template und admin/state gleich
- [Phase 01-12]: ack nur über Claim-Token; ack review mit Etag-Abweichung wird stale und antwortet 409 {reason}; Gateway 503 bei nicht zu öffnender Datei ohne Zustandswechsel
- [Phase 01-13]: Status-Route meldet recheck, Prüfseite wechselt bei nachträglicher Download-Sperre in die Sperrkarte; cancelled(original_deleted) zeigt 200 ohne Namen trotz Recheck Missing
- [Phase 01-14]: Gate-Regel 17 erlaubt die INotifier-Deklaration getName(), Aufrufe bleiben verboten; Ablage: NotPermittedException ergibt target_not_writable, sonstige Ausnahme check_error über PublishJob
- [Phase 01-15]: ci/lib.sh ist der gemeinsame Skriptvertrag; deploy-harp auf sieben Beinen (MariaDB nur stable35/amd64); php-Build mit --configLoader runner gegen die tsconfig-Warnung
- [Phase 02-01]: Phase-2-Texte am 16.11. wie entworfen freigegeben; de_DE unpersönlich, e2e-Rat nur an der Karte, Ziffern 300
- [Phase 02-04]: Raten wie Findling streng über 100/1000; CFB-Verzeichnis über die FAT-Kette (4 MiB); verborgene Daten vor dem ersten Mitglied und Overlap = unsafe_content
- [Phase 02-05]: ack confirm antwortet bis 02-15 mit 400, expliziter purged-Arm statt default
- [Phase 02-06]: tests/ wieder im Build-Kontext nur für die Teststufe; runtime kopiert nie tests, Push nur target runtime
- [Phase 02-07]: zip_lying_size und XML/PDF-Strukturfälle bestehen Stufe A/B; 02-09 muss sie ablehnen (Querprobe)
- [Phase 02-02]: transformers 5.22.1, hub 2.4.0, tokenizers 0.23.3 statt 4.57.6 (Owner-Freigabe 1); Lock mit exclude-newer 2026-11-03 für alle Pakete inkl. torch aus dem CPU-Index (Owner-Freigabe 2, Option B); pip-audit mit +cpu-Strip
- [Phase 02-16]: detect-Kind ohne OMP_THREAD_LIMIT, OMP_NUM_THREADS aus hardware.worker_threads (Deckel 2); ocr behält die Grenze
- [Phase 02-17]: LibreOffice-Härtung wird in die registrymodifications.xcu der Vorlagenkopie eingefügt, nicht kopiert; conflict/malformed fail-closed
- [Phase 02-18]: Status-Route und Startzustand der Prüfseite tragen macrosRemoved/signatureConfirmed (nur bool); confirm gilt als offen, wird aber nicht gepollt
- [Phase 02-19]: expected null im analyze-Claim endet ohne Download als unsupported_format; fehlender Schlüssel oder fremdes Wort verwirft den Claim
- [Phase 02-19]: andere Abstürze von precheck/sanitize sind damaged; Exit 71 markiert den Jail an jeder Kindstelle (auch soffice, Platzhalter)
- [Phase 02-20]: sandboxDegraded nur aus festen Wörtern (seccomp, landlock, jail), bei jedem Recheck frisch; seccomp/Landlock teilen eine Abhilfe, Schutzschicht eigenes Fehlerbanner
- [Phase 02-21]: Korpus im Container kommt vom Runner (ci/make_corpus.py, Mount /corpus:ro, PII_CORPUS), das Test-Image hat kein ci/
- [Phase 02-21]: Grenzen im Jail-Kind per getrlimit; /proc/self/limits bleibt gesperrt, kein Recht geöffnet
- [Phase 02-22]: Netzbeweis LibreOffice mit Kanarienserver und Schichtläufen a bis d; Korpus per retarget auf den Kanarienport, auch im Bridge-Container
- [Phase 02-22]: Presidio lädt bei falschem spaCy-Pfad per spacy.cli.download aus dem Netz; Erkennungs-Kind muss Modellordner vorher prüfen
- [Phase 02-23]: E2E-Korpus des deploy-harp-Laufs liegt in ci/out/corpus (refusals.sh erzeugt, Playwright liest); Signaturbestätigung im CI über echte Sitzung mit Request-Token; A6 prüft refusals.sh selbst an der Datenbank des Laufs
- [Phase 02-27]: Das Signalfenster ist ein Zahlenfenster von der eigenen pgid bis zur pid-Obergrenze, weil seccomp nur Registerwerte sieht; prlimit64 trägt eine Regel (pid ungleich 0) statt zweier Bedingungen auf demselben Argument, die libseccomp mit EINVAL abweist, und ist damit strenger als geplant
- [Phase 02-27]: fcntl-Befehle werden maskiert verglichen (Maske 0xFFFFFFFF), weil der Kernel den Befehl als unsigned int liest und ein Roh-Syscall mit gesetzten oberen Bits eine EQ-Regel umgeht; dieselbe Falle gilt für jeden Argumentvergleich des Filters (Querprüfung in 02-40)
- [Phase 02-27]: Eine Landlock-ABI unter 6 ist eine eigene Schicht landlock_scope mit eigenem Banner; geprüft wird allein die ABI (MIN_SCOPE_ABI), nie eine Kernel-Nummer, und ein fehlendes Landlock meldet nie zusätzlich die alte Fassung
- [Phase 02-35]: Der Spitzenspeicher eines Kindes wird aus /proc/<pid>/status des laufenden Kindes abgetastet (PeakSampler, Takt 5 ms), nie aus einer Differenz des Maximums über alle beendeten Kinder: in dieser Suite enden vorher soffice-Kinder über einem Gibibyte, die Differenz wäre praktisch 0 und würde nichts entscheiden
- [Phase 02-35]: Eine Null bei socket_fds_peak gilt nur zusammen mit samples und fd_readable als Beleg, und sie heisst 'keine offenen Sockets beobachtet', nicht 'kein Netz'; die Netzverweigerung belegt weiter die Jail-Probe, die im Messwert ausdrücklich socket_connect_proxy heisst
- [Phase 02-35]: Die Grösse des Seitenbilds bestimmt die Abtastung, nicht die Erkennung: das alte 150-dpi-Bild gab 13 Abtastungen und damit weniger als die geforderten 20, deshalb A4 mit 32 Zeilen bei 300 dpi; die Zielzeit von 500 ms steht als begründete Konstante und bewusst nicht als Tor
- [Phase 02-35]: Image-Grössen werden nur innerhalb eines Laufs verglichen: als Zuwachs gilt allein die Schichtgrösse aus docker image history (mit --human=false, sonst sind es keine Zahlen), die Gesamtgrösse steht als Zustand daneben, weil LibreOffice zwischen den Läufen ungepinnt von u8 auf u12 gewandert ist

### Pending Todos

None yet.

### Blockers/Concerns

- Owner hat am 07.11. alle 14 Empfehlungen aus research/SUMMARY.md übernommen; offen bleibt nur die Messung für den OCR-Zweitkanal je Seite (bei Leckgewinn an)
- FAU/ALeKS-Goldstandard am 07.11. angefragt (Mail an Evert, CC Adrian); ABGELEHNT am 07.11. (Prof. Adrian: "können Ihrer Bitte nicht nachkommen", ohne Begründung). Owner 07.11.: eigener Goldstandard (öffentliche Urteile/Ratsvorlagen), Holdout durch Gemini 3.1 Pro + GPT-6.1-sol über API (nicht Claude), Widersprüche entscheidet der Owner; Nutzungsbedingungen (Training V2-01) vor Plan Phase 4 prüfen, Phase 4
- Container-Messwerte (RSS des Stapels, LibreOffice-Spitze, Image-Größe, Kaltstart) fehlen; RAM-Schwellen erst nach Messung in Phase 1/2 festschreiben
- Zertifikat `pii_redaction_backend` beantragt (#1419), noch nicht erteilt
- Scans und arm64-Tempo ungemessen (Phase 12, 15)
- Länder-Label-Sätze brauchen juristisches Gegenlesen vor Store (Phase 11)
- GELÖST 18.11. (Quick-Task 261118-hs4, a2a5d59, bb328c5): Owner-Entscheid A zu D-02-02. JobService::toFailed sendet für die acht Ablehnungsgründe der Vorprüfung (Reason::isPrecheckRefusal) keine Benachrichtigung mehr, echte Fehler benachrichtigen weiter; notification.spec.ts holt job_failed aus target_not_writable und belegt, dass die kaputte PDF (damaged) keine Meldung erzeugt. Beleg erst in CI (PHPUnit, deploy-harp). Zweifelsfälle für den Owner im SUMMARY des Quick-Tasks

## Deferred Items

| Category | Item | Status | Deferred At |
|----------|------|--------|-------------|
| *(none)* | | | |

## Session Continuity

Last session: 2026-11-18T11:27:45.415Z
Stopped at: Completed 02-23-PLAN.md
Resume file: None

## Quick Tasks Completed

| ID | Date | Task | Status |
|----|------|------|--------|
| 261118-gbl | 2026-11-18 | Fix two broken assertions in ExAppServiceTest (CI eb46ef4 PHP gates red) | done, CI proof pending |
| 261118-hs4 | 2026-11-18 | No notification for a refusal of the pre-check (D-02-02, owner decision A) | done, CI proof pending |
| 261118-io7 | 2026-11-18 | ci/refusals.sh: subject word from the database, every proof on its own (CI run 44300061301 red on all seven legs) | done, CI proof pending |
| 261118-k0t | 2026-11-18 | ci/refusals.sh: Origin header with the login form, CSRF refusal 412 by name, confirmation in the refused session (CI run 44310663659: 10 of 12 proofs green on all seven legs) | done, CI proof pending |
| 261118-lie | 2026-11-18 | Security scans (CodeQL, REUSE, pip-audit) also on phase branches | done, CI proof pending |
| 261118-ng9 | 2026-11-18 | Review 502 test measures the frame in the final state (harness race, run 44322550281) | done, CI proof pending |
| 261128-c7m | 2026-11-28 | Playwright login: one new attempt when the core answers with its error page (SQLite lock in the core login, run 44346938238) | done, CI proof pending |
| 261128-ene | 2026-11-28 | Sandbox: detect and ocr refuse connect() (detect measured in run 46123496042, ocr closed before tesseract) | done, CI proof pending |
| 261128-jxe | 2026-11-28 | fetch_corpus names the refused file and the reason (run 46141427114 amd64 refused a corpus file without naming it; arm64 and local check of all 10 files clean) | done, push pending |
| 261128-omr | 2026-11-28 | convert_corpus time limit 1800 s for the arm64 BuFI conversion (Befund A) | done, push pending |
| 261128-qaa | 2026-11-28 | soffice diagnosis: why 1800107_pdf.odt needs 4.4 GB and how long 1800107_pdf.docx needs (measurement only) | done, push pending |
| 261128-st4 | 2026-11-28 | pixel pre-check, render_timeout and soffice address space 2304 MiB | done, push pending |
| 261128-v47 | 2026-11-29 | st4 review fixes, narrow image check: raster members only, the rest left to the cap | done, push pending |
| 261129-74c | 2026-11-29 | v47 review fixes: TIFF duplicate tags, JPEG marker search, BMP headers, APNG default image, damaged for unreadable headers | done, push pending |
| 261129-82f | 2026-11-29 | 74c review 2: JPEG length 0, BMP over 124, bounded member read, GIF 0x0, APNG frames | done, push pending |
| 261129-7ze | 2026-11-29 | risk proof: LibreOffice image decoding against the image check, in the container | done, push pending |
| 261129-aq1 | 2026-11-29 | corpus expectation of the BuFI docx and compact BMP/TIFF risk cases | done, push pending |
| 261129-daj | 2026-11-29 | render_timeout card: owner text, docx fixture, French non-breaking hyphen | done, push pending |
| 261129-do6 | 2026-11-29 | French pronoun hyphens protected with U+2011 in the whole catalogue | done, push pending |
| 261129-fh2 | 2026-11-29 | French render_timeout check scoped to the paragraph with PDF, count before text (strict mode violation, HaRP run 46244508319) | done, push pending |
| 261129-j0a | 2026-11-29 | sandbox.yml logs the size of the test stage image pii-sandbox:test per architecture (IMAGE-SIZE line, plan 02-24; run 46253756805 had only manifest sizes) | done, push pending |
| 261129-j4u | 2026-11-29 | soffice cap test reads the committed 02-MEASUREMENTS.json (run 46253756805): exit 0, max VmPeak 1432600 kB arm64 BuFI odt, cap 2304 MiB equals PROFILES["soffice"]; stale no-corpus test replaced, negative kept on a tmp copy | done, push pending |
| 261129-ocx | 2026-11-29 | AR-02 measurements part A in the container (test_container_ar_risks.py, AR-MEASURE lines): signals from all six jails to server/frpc (signal 0) and an own decoy (EPERM from ABI 6), bounded fork flood 1000 in detect and soffice plus setsid variant, real exit 71 via a Landlock rule below a mode 000 folder, soffice OOM at 256/352 MiB with threads; seccomp/jail docstrings name deny_connect for every profile | done, push pending, values after CI |
| 261129-rgg | 2026-11-29 | AR-02-01 setsid escape closed: seccomp of every profile refuses setsid and setpgid with EPERM (run 46288391893: escaped=3 of 3 on amd64 and arm64); the session comes from start_new_session before the jail; probe records setsid_errno/setpgid_errno, container test asserts EPERM and escaped=0; AR-MEASURE values of 794f015 in 02-MEASUREMENTS.json (ar_measure_794f015), AR-02-01/03/09/17 texts updated | done, CI proof green 11.12. (run 48768717475: escaped=0, EPERM on both architectures) |
| 261211-bufi | 2026-12-11 | The BuFI corpus source moved to its apex host (run 48763978250 refused the redirect and the container suite never started); file byte identical, pin untouched, only table and allowlist name the apex host | done, CI proof green 11.12. (run 48768717475) |
| 261211-flk | 2026-12-11 | Second filelock advisory wave (30 CVEs against 4.2.7, run 48763978235): override floor to >=4.3.0 and the fixed cut-off moved to 2026-11-27, one package moved (4.2.7 to 4.3.1), pip-audit clean locally | done, CI proof green 11.12. (runs 48768717598 and 48768717475) |
