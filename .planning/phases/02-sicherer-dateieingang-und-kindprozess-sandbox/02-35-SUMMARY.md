---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 35
subsystem: image, sandbox-profile, ci-gate, test-infrastructure
tags: [gap-closure, L-02-13, AR-02-13, tesseract, ocr-profile, proc-sampling, image-size]
requires: [02-16, 02-21, 02-24]
provides:
  [
    Tesseract exakt gepinnt in der Laufzeitstufe,
    TESSDATA_PREFIX im ENV-Block,
    OCR-GATE als zweite Haelfte des Produkttors,
    PROFILE-WORK ocr als Gate mit Merkwort und Speicher aus /proc,
    PeakSampler fuer die Containermessungen,
    IMAGE-LAYER je Schicht der Teststufe,
  ]
affects:
  [
    backend/Dockerfile,
    ci/soffice_gate.py,
    tests/test_container_soffice.py,
    tests/proc_sample.py,
    .github/workflows/sandbox.yml,
    Messwert gap_l_02_13,
  ]
tech-stack:
  added:
    - "tesseract-ocr 5.5.0-1+b1 (Debian trixie, exakt gepinnt)"
    - "tesseract-ocr-deu, -eng, -fra je 1:4.1.0-2 (exakt gepinnt)"
  patterns:
    [
      Spitzenspeicher aus /proc/<pid>/status des echten Kindes statt aus einer Differenz ueber beendete Kinder,
      Null einer Deskriptorzaehlung nur zusammen mit samples und fd_readable als Beleg,
      Netzaussage als net_statement statt als Netzbehauptung und Proxy ausdruecklich als Proxy benannt,
      Schichtgroesse und Gesamtgroesse im selben Lauf statt Vergleich ueber Laeufe mit Paketdrift,
    ]
key-files:
  created:
    - backend/tests/proc_sample.py
    - backend/tests/test_proc_sample.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-35-tesseract.log
  modified:
    - backend/Dockerfile
    - backend/tests/test_dockerfile.py
    - ci/soffice_gate.py
    - backend/tests/test_ci_soffice_gate.py
    - backend/tests/test_container_soffice.py
    - backend/tests/test_soffice_risks.py
    - .github/workflows/sandbox.yml
    - backend/tests/test_workflows.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-ACCEPTED-RISKS.md
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/deferred-items.md
decisions:
  - "Das Seitenbild des ocr-Works ist A4 mit 32 Zeilen bei 300 dpi statt des alten 150-dpi-Streifens, weil nicht die Erkennung, sondern die Abtastung die Groesse bestimmt: lokal gemessen gab das alte Bild 13 Abtastungen und damit weniger als die geforderten 20, das neue 227 (und im Jail 307 bzw. 357)"
  - "OCR_WORK_MS_MIN = 500 ist die begruendete Zielzeit, bewusst KEIN Tor: der Beleg haengt an der Zahl der Abtastungen, und ein Tor auf die Wanduhr wuerde einen schnellen Runner rot machen, ohne dass ein einziger Beleg verloren ginge"
  - "docker image history braucht --human=false, sonst meldet es die Zeichenkette 107MB und die vom Plan verlangte Zahlenpruefung des Schritts waere bei jedem Lauf rot geworden (am 13.12.2026 im Wegwerf-Container gemessen)"
  - "socket_connect_proxy wird in derselben Messung selbst erhoben (eigene Jail-Leseprobe, Zeile PROFILE-WORK-PROXY) statt aus einem anderen Test zitiert, damit in gap_l_02_13 kein Wert steht, den dieser Lauf nicht gemessen hat"
  - "Die Begruendung gegen die Differenz ueber beendete Kinder steht ohne das Token ru_maxrss, weil das Abnahmekriterium des Plans dafuer grep 0 verlangt; das Token selbst steht im Docstring von proc_sample.py"
requirements: [SAFE-01, RES-02]
metrics:
  duration: ca. 3 h 45 min (davon rund 1 h Wartezeit auf zwei CI-Laeufe)
  completed: 2026-12-13
---

# Phase 2 Plan 35: Tesseract im Image und das ocr-Profil mit echter Arbeit Summary

Tesseract liegt exakt gepinnt in der Laufzeitstufe und hat seine erste echte Arbeit unter dem ocr-Jail getan: ein Seitenbild mit Merkwort wird in 2082 bzw. 2202 ms erkannt, der Spitzenspeicher des echten Kindes liegt bei einem Siebtel des 1-GiB-Deckels, und über 307 bzw. 357 Abtastungen im Takt von 5 ms wurden keine offenen Sockets beobachtet.

## Was gebaut wurde

**Das Image (Task 1).** Die Laufzeitstufe von `backend/Dockerfile` hat eine eigene RUN-Zeile mit `--no-install-recommends` und vier exakten Pins (`tesseract-ocr=5.5.0-1+b1`, `tesseract-ocr-deu/-eng/-fra=1:4.1.0-2`), dazu `TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata` im ENV-Block. Der Kommentar nennt den Grund für den Pin (die Version entscheidet das Erkennungsergebnis), die drei Sprachpakete und ausdrücklich, dass diese Phase nur das Profil misst. `test_dockerfile.py` hält das mit `tesseract_findings` fest; die Regel feuert einzeln an einem fehlenden Pin, einem fehlenden Sprachpaket, fehlendem `--no-install-recommends`, fehlendem `TESSDATA_PREFIX` und an einer zweiten Installationszeile. Kommentarzeilen zählen dabei nicht als Installationszeile (`run_lines`), sonst hätte der Kommentar über der neuen RUN-Zeile die Regel selbst ausgelöst.

**Das Produkttor (Task 1).** `ci/soffice_gate.py` hat eine zweite Hälfte: `ocr_once` erzeugt mit PyMuPDF ein Seitenbild mit demselben Merkwort wie die Umwandlung, lässt Tesseract über `workers.child.run_child` im Profil `ocr` darauf laufen und liest die Textdatei. Die Zeile lautet `OCR-GATE text=<ja|nein> marker=<ja|nein> ms=<n> version=<wort> reason=<wort>`, die Version ist die erste Zeile von `tesseract --version` ohne Leerzeichen. `exit_code(facts, ocr)` ist eine eigene reine Funktion, damit ohne Container belegbar ist, dass ein nicht gelingender OCR-Teil den Status 1 ergibt, auch wenn soffice besteht. `docker.yml` bleibt unverändert: derselbe Aufruf, derselbe Ausgangsstatus, kein Tag ohne grünes Tor.

**Die Messung (Task 1 und 3).** `_run_tesseract` verlangt jetzt zusätzlich das Merkwort im erkannten Text, misst die Dauer und wird von `PeakSampler(comm="tesseract")` begleitet. Die Zeile `PROFILE-WORK profile=ocr` trägt version, marker, ms, vmpeak_kb, vmhwm_kb, samples, socket_fds_peak, fd_readable und text_bytes; `ocr_gate_findings` macht daraus sechs Tore. `test_the_test_stage_carries_the_pinned_tesseract` macht eine Teststufe ohne Tesseract rot statt still (der ehrliche `absent_line`-Zweig bleibt im Code, weil eine Messung sagen muss, was sie nicht gemessen hat).

**Die Schichtgröße (Task 1).** `sandbox.yml` schreibt nach dem IMAGE-SIZE-Schritt je Schicht der Teststufe eine Zeile `IMAGE-LAYER stage=test arch=<arch> bytes=<n> by=<Befehlsanfang>`; leere Ausgabe oder eine Größe, die keine Zahl ist, bricht den Schritt ab. `test_workflows.py` kennt den Schritt und feuert an einer Quelle, aus der er ganz entfernt wurde.

**Der Abtaster (freigegebene Abweichung, siehe unten).** `backend/tests/proc_sample.py` mit `PeakSampler` nach der Spezifikation von Plan 02-34: `comm` als Parameter, threads_peak, running_peak, processes_peak, vmpeak_kb, vmhwm_kb, socket_fds_peak, fd_readable, samples und die Adressraumgrenzen, Abtastintervall 5 ms als Konstante mit Begründung, Linux-only, eigene /proc-Hilfsfunktionen ohne Abhängigkeit von einem Testmodul. `socket_fds` antwortet `None` statt `0`, wenn `/proc/<pid>/fd` nicht lesbar ist, denn Null wäre dort die falsche Antwort.

## Messwerte (Lauf 49149333774 auf 0b39771, amd64 und arm64 beide success)

Alle Zahlen stammen wortgleich aus den Artefakten `sandbox-measurements-amd64` und `-arm64` (Schlüssel `gap_l_02_13`) und aus den Logzeilen desselben Laufs; Protokoll mit Befehl und Ergebnis in `raw/02-35-tesseract.log`.

| Wert | amd64 | arm64 | Tor |
| --- | --- | --- | --- |
| version | tesseract5.5.0 | tesseract5.5.0 | - |
| Merkwort im erkannten Text | true | true | true |
| ms | 2082 | 2202 | Zielzeit 500, kein Tor |
| vmpeak_kb | 149256 | 151764 | grösser 0, unter 1048576 |
| vmhwm_kb | 127084 | 126644 | - |
| samples | 307 | 357 | mindestens 20 |
| sample_interval_ms | 5 | 5 | - |
| fd_readable | true | true | true |
| socket_fds_peak | 0 | 0 | 0 |
| text_bytes | 2070 | 2070 | - |
| address_space_limit des Kindes | 1073741824 | 1073741824 | - |
| socket_connect_proxy | refused EACCES | refused EACCES | Proxy, kein Beweis des Laufs |
| image_size_bytes | 3985242999 | 3687106424 | Zustand |
| tesseract_layer_bytes | 30216058 | 30803818 | der Zuwachs |

Der Spitzenspeicher liegt bei einem Siebtel des Profildeckels. Dass wirklich im Jail gemessen wurde, zeigt `address_space_limit`: `/proc/<pid>/limits` des abgetasteten Kindes nennt genau 1073741824 Byte, während dieselbe Messung im Wegwerf-Container ohne Jail `unlimited` zeigte. `vmpeak_kb` ist auf amd64 in beiden Versuchen des Laufs exakt 149256, die Messung also wiederholbar.

**Zum Netz, ehrlich formuliert.** Über 307 bzw. 357 Abtastungen wurden am echten Kind keine offenen Sockets beobachtet. Das ist kein Beweis, dass kein Netz möglich wäre: ein connect-Versuch, der zwischen zwei Abtastungen beginnt und endet, bleibt für eine Deskriptorzählung unsichtbar, und genau das steht als Grenze im Messwert. Deshalb trägt `gap_l_02_13` das Feld `net_statement: "no open sockets observed, refusal proven by the jail probe"`. Die Verweigerung selbst belegt weiter die Jail-Probe (`SOCKET-CONNECT ocr=refused EACCES`), die im Messwert ausdrücklich `socket_connect_proxy` heisst und in derselben Messung noch einmal selbst erhoben wurde (`PROFILE-WORK-PROXY`).

**Zur Grösse, driftfrei.** Als Zuwachs gilt nur die Tesseract-Schicht: rund 29 MiB je Architektur. Die Gesamtgrösse steht als Zustand daneben. Ein Vergleich mit Lauf 46253756805 oder 46288391893 wird nicht als Zuwachs genannt, weil LibreOffice dazwischen ungepinnt von u8 auf u12 gewandert ist. Warum die Schicht so klein ist, zeigt die lokale Gegenprobe: dieselben vier Pakete kosten auf einer nackten Basis 106860544 Byte, nach LibreOffice nur noch rund 30 MB, weil libtiff, libpng, libwebp, Pango, Cairo und die Schriften schon da sind. Die LibreOffice-Schicht desselben Laufs wiegt zum Vergleich 369945327 Byte (amd64) und 378344033 Byte (arm64).

### Vormessungen, mit denen die Konstanten gewählt wurden

Wegwerf-Container aus dem gepinnten Basis-Digest, amd64, 13.12.2026, ohne Jail, Umgebung wie `SAFE_ENV`, derselbe `PeakSampler`:

| Seitenbild | ms | vmpeak_kb | samples | socket_fds_peak |
| --- | --- | --- | --- | --- |
| 400x120 pt, 150 dpi (das alte) | 71 | 54776 | 13 | 0 |
| A4, 16 Zeilen, 300 dpi | 845 | 146168 | 150 | 0 |
| A4, 32 Zeilen, 300 dpi (gewählt) | 1271 | 149240 | 227 | 0 |

Das alte Bild liefert 13 Abtastungen, also weniger als die geforderten 20: die Null bei `socket_fds_peak` wäre dort nicht belastbar gewesen. Die lokale Vorhersage 149240 kB trifft die spätere Messung im Jail (149256 kB) auf 0,01 Prozent.

**Die Pins wurden vor dem Push installiert, nicht angenommen.** Am gepinnten Basis-Digest melden amd64 und arm64 (arm64 per Emulation) je die Kandidaten 5.5.0-1+b1 und 1:4.1.0-2, installieren alle vier Pakete, `tesseract --version` meldet tesseract 5.5.0 und `tesseract --list-langs` meldet deu, eng, fra, osd. `tesseract-ocr-osd` kommt als Abhängigkeit mit, auch mit `--no-install-recommends`.

## Owner-Freigabe (Task 2)

Owner-Entscheid vom 13.12.2026, Option **push**, Freigabewort wörtlich **"push 0b39771"**. Vorgelegt wurden die drei Punkte des Plans: (a) der Push des SHA, (b) die Folge für die Image-Grösse mit der Zusage, die gemessene Schichtgrösse nachzumelden (hiermit erfüllt: 30216058 Byte auf amd64, 30803818 Byte auf arm64, Gesamtgrösse 3985242999 und 3687106424 Byte), und (c) die Annahme, dass die vier exakten Pins in trixie installierbar sind. Zu (c) wurde dem Owner ausdrücklich gesagt, dass sie vor der Vorlage auf beiden Architekturen wirklich installiert wurden und dass bei einem Fehlschlag des Baus NICHT auf eine andere Version ausgewichen, sondern die gemeldete verfügbare Version notiert und erneut gefragt würde. Der Bau scheiterte an keinem Pin.

## Abweichungen vom Plan

### 1. [Owner-Freigabe 13.12.2026] proc_sample.py und test_proc_sample.py selbst gebaut

- **Gefunden vor Task 1:** Der Plan setzt `PeakSampler` aus `backend/tests/proc_sample.py` voraus und nennt Plan 02-34 als Quelle. 02-34 ruht und wird nicht ausgeführt, die Datei fehlte.
- **Fix:** Beide Dateien exakt nach der Spezifikation in `02-34-PLAN.md` gebaut: `comm` als Parameter, threads_peak, running_peak, processes_peak, vmpeak_kb, vmhwm_kb, socket_fds_peak, fd_readable, samples, Adressraumgrenzen, Abtastintervall 5 ms mit Begründung, Linux-only (sonst ein Abtaster, der nichts findet), eigene /proc-Hilfsfunktionen ohne Abhängigkeit von einem Testmodul. Der Test hat die drei Positivkontrollen (Speicher, offener Socket, zwei Prozesse gleichen Namens) und die Gegenprobe mit einem nicht existierenden Prozessnamen, dazu zwei Randfälle.
- **Nicht gebaut und nicht gelesen:** `backend/tests/bomb_builders.py` und alles rund um Speicherbomben.
- **Folge für 02-34:** Der Plan überspringt bei seiner Wiederaufnahme genau diese zwei Dateien (`proc_sample.py`, `test_proc_sample.py`); Task 1 dort reduziert sich auf die Bombenbauer und ihren Test.
- **Belegt in:** 6 Tests, im Linux-Wegwerf-Container gefahren (auf dieser Maschine Linux-only, also übersprungen); im echten Containerlauf trägt derselbe Abtaster die Zahlen von `gap_l_02_13`.

### 2. [Regel 1 - Planvorgabe nicht lauffähig] docker image history braucht --human=false

- **Gefunden in:** Task 1, beim Bau des IMAGE-LAYER-Schritts.
- **Befund:** Der Plan nennt `docker image history --no-trunc --format '{{.Size}} {{.CreatedBy}}'`. Dieses Format liefert `107MB`, also nie eine Zahl (am 13.12.2026 im Wegwerf-Container gemessen). Die vom Plan verlangte Prüfung "eine Grösse, die keine Zahl ist, macht den Schritt rot" hätte den Schritt damit bei jedem Lauf rot gemacht.
- **Fix:** `--human=false` ergänzt, Begründung als Kommentar im Workflow, dauerhaft festgehalten durch `test_the_layer_step_asks_for_byte_counts`.
- **Belegt in:** 29 IMAGE-LAYER-Zeilen je Architektur im Lauf, alle mit Byte-Zahlen.

### 3. [Regel 1 - Widerspruch im Plan aufgelöst] Begründung ohne das Token ru_maxrss

- **Befund:** Die Aktion verlangt die Begründung als Kommentar, das Abnahmekriterium verlangt für dieselbe Datei `grep -c "ru_maxrss"` gleich 0.
- **Fix:** Der Kommentar steht ohne das Token ("a difference of the resident peak the kernel keeps for ended children (RUSAGE_CHILDREN)"); das Token selbst steht im Docstring von `proc_sample.py`, den das Kriterium nicht erfasst. grep ist 0.

### 4. [Regel 3 - blockierend] backend/tests/test_soffice_risks.py angefasst

- **Befund:** Die Datei prüft die reinen Helfer von `test_container_soffice.py` auf jeder Maschine und steht nicht in `files_modified`. `test_with_models_and_tesseract_detect_and_ocr_are_work` verglich die ocr-argv ohne `-l deu` und wurde rot.
- **Fix:** Erwartung angepasst und die neuen reinen Helfer dort belegt, weil sie die Torlogik tragen: `ocr_gate_findings` mit der echten Messung als Positivfall und je einem Negativfall pro Tor (ok, marker, samples 13 und 19, fd_readable, vmpeak 0 / genau am Deckel / über dem Deckel, socket_fds_peak 1 - jeweils genau ein Befund), `ocr_measurement` (net_statement wörtlich, Proxy als Proxy, Deckel aus dem Profil, "no network" kommt nicht vor), `product_work_line` mit Fakten und `_png` (A4 bei 300 dpi, Merkwort nicht im Fülltext).

### 5. [Erweiterung, Regel 2] Der Proxy wird in derselben Messung selbst erhoben

Statt den Wert der Leseprobe aus einem anderen Test zu zitieren, fragt die Messung dieselbe Probe im ocr-Jail noch einmal selbst ab (`PROFILE-WORK-PROXY`). Damit steht in `gap_l_02_13` kein Wert, den dieser Lauf nicht selbst gemessen hat.

### 6. [Erweiterung, Regel 2] Der Tesseract-Test prüft mehr als shutil.which

Zusätzlich, dass `TESSDATA_PREFIX` im Image wirklich auf den Pfad zeigt (damit belegt der Test, dass die neue ENV-Zeile angekommen ist) und dass deu, eng und fra als `.traineddata` liegen: ein Binary ohne Sprachdateien liefert leeren Text, und das Merkwort-Tor würde dann die falsche Ursache nennen.

### 7. [Erweiterung] exit_code als eigene reine Funktion in ci/soffice_gate.py

Nötig, um ohne Container zu belegen, dass ein nicht gelingender OCR-Teil den Status 1 ergibt, auch wenn soffice besteht (Plan, Teil 4).

### 8. [Vorgabe der Sitzung] Ein atomarer Commit je Task

Statt der im Plan vorgesehenen TDD-Trennung in test- und feat-Commits. Der RED-Lauf ist trotzdem belegt: gegen `git show 61e225d:backend/Dockerfile` meldet die neue Regel genau `['0 RUN lines install tesseract-ocr', 'TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata missing']`.

## Fremde Befunde in Versuch 1 des Laufs, nicht behoben

Versuch 1 war auf arm64 grün (83 passed, 1 skipped) und auf amd64 rot mit zwei Fehlschlägen; beide liegen in Dateien, die dieser Plan nicht anfasst.

1. `test_container_groupwatch.py::test_l_02_01_a_fork_flood_ends_at_the_watcher_in_under_two_seconds[detect]`: "no sample saw the group over the limit", mit `reason=over_limit`, `left=0`, `zombies=0` und `samples=5`. Der Wächter selbst hat gegriffen, der 250-ms-Takt des Testabtasters nicht. Das ist wortgleich die Grenze 1, die AR-02-01 im Nachtrag vom 12.12.2026 bereits nennt. Datei aus Plan 02-26.
2. `test_server_guard.py::test_the_guard_lets_the_nextcloud_address_through_and_nothing_else`: "the allowed canary counted 0 connections" im Modus control. Das ist der fremde Befund, den STATE.md und das SUMMARY von 02-27 als sprunghaft führen. Datei aus Plan 02-33.

Statt zu vermuten wurde gemessen: der Wiederholungslauf desselben Jobs auf identischem Code ist grün (84 passed), der Lauf steht damit auf conclusion success für beide Architekturen. Beide Befunde sind also sprunghaft und hängen nicht an diesem Commit. Nicht belegt ist, ob der längere Containerlauf (der Tesseract-Lauf kostet rund 2 s) die Wahrscheinlichkeit von (1) leicht erhöht hat; die Ursache von (1) ist ein Takt im Test, nicht der Produktcode. Die ocr-Zeile war auch in Versuch 1 auf amd64 grün.

## Gates und Läufe

| Gate | Ergebnis |
| --- | --- |
| `pytest -q -p no:xdist` (lokal, ganze Suite) | 2155 passed, 144 skipped (vorher 2131 / 137) |
| `pytest --collect-only -m container tests/test_container_soffice.py` | 10 Tests, ohne Marker alle übersprungen |
| `tests/test_proc_sample.py` im Linux-Wegwerf-Container | 6 passed |
| ruff check, ruff format --check, pyright (latest), vulture | je grün |
| Sandbox and network proof 49149333774 | success auf amd64 und arm64 (amd64 in Versuch 2) |

## Nacharbeit für den Phasenabschluss

Der Kommentar am ocr-Profil in `backend/src/pii_redaction_backend/sandbox/profiles.py` ("its first real run (phase 12) has to work under the refusal") ist seit diesem Lauf überholt. Dieser Plan fasst die Datei bewusst nicht an, damit parallele Lückenpläne sie nicht gleichzeitig ändern; `git diff --stat` nennt sie nicht.

## Threat Flags

Keine. Dieser Plan legt ein neues C-Programm ins Image (T-02-94, Disposition accept), öffnet aber keinen neuen Netz-, Auth- oder Dateipfad: Tesseract liegt unter `/usr` und damit im bestehenden Landlock-Lesepfad `SYSTEM_READ`, es wird nur aus dem Test und aus dem CI-Tor gestartet, und kein Produktweg dieser Phase ruft es auf.

## Known Stubs

Keine. Jede neue Zahl ist verdrahtet: der Abtaster füllt alle Felder von `gap_l_02_13` mit gemessenen Werten, die PROFILE-WORK-Zeile trägt sie, und sechs Tore entscheiden an ihnen.

## Was offen bleibt

- **Das Produkttor am gepushten Digest.** `OCR-GATE` läuft nur in `docker.yml` (main, Release-Tags, Monatslauf); dieser Lauf ist `sandbox.yml`. Der Beleg gehört zu L-02-14 und Plan 02-36.
- **Der Push des Buchführungs-Commits** braucht eine eigene Owner-Frage.
- **Nicht belegt:** dass die vier Pins über den 13.12.2026 hinaus installierbar bleiben; die Laufzeit eines Produktwegs mit OCR (es gibt in dieser Phase keinen); irgendein Verhalten der Scan-Erkennung, der Textebene oder der Leck-OCR, die alle Phase 12 bleiben (Owner 11.12.2026).
- **Randfund in `deferred-items.md`:** `docker image inspect --format '{{.Size}}'`, worauf der IMAGE-SIZE-Schritt steht, meldet nicht überall dieselbe Art von Zahl (lokal mit containerd-Imagespeicher die komprimierte Inhaltsgrösse, auf dem Runner die entpackte). Nur die Schichtgrösse darf als Zuwachs gelesen werden.

## Self-Check: PASSED

- Angelegte Dateien vorhanden: `backend/tests/proc_sample.py`, `backend/tests/test_proc_sample.py`, `raw/02-35-tesseract.log`, `02-35-SUMMARY.md`.
- Commit vorhanden: `0b39771` (Task 1), dazu dieser Buchführungs-Commit.
- `gap_l_02_13` steht in `02-MEASUREMENTS.json` mit amd64, arm64, run und sha; alle neun vorher vorhandenen Schlüssel stehen unverändert (Diff: 59 hinzugefügte, 0 entfernte Zeilen; zusätzlich Schlüssel für Schlüssel verglichen).
- Abnahmekriterien von Task 1 nachgezählt: `tesseract-ocr=5.5.0-1+b1` 1-mal, `TESSDATA_PREFIX` 2-mal, je Sprachpaket 1-mal ohne Kommentarzeilen, `OCR-GATE` 2-mal, `ru_maxrss` 0-mal, `PeakSampler` 3-mal, `fd_readable|net_statement` 5-mal, `IMAGE-LAYER` in sandbox.yml 1-mal, `profiles.py` nicht im Diff.
- Abnahmekriterien von Task 3 nachgezählt: Lauf 49149333774 auf beiden Architekturen success; `result=absent` kommt in den PROFILE-Zeilen des Laufs 0-mal vor; `socket_fds_peak=0` mit `fd_readable=true` je Architektur genau 1-mal; `raw/02-35-tesseract.log` zitiert PROFILE-WORK, IMAGE-SIZE, die IMAGE-LAYER-Zeile der Tesseract-Schicht und die Negativproben mit Befehl und Ergebnis.
