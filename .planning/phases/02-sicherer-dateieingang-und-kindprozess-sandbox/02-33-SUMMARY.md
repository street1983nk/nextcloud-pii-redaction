---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 33
subsystem: infra
tags: [res-02, safe-01, l-02-04, ar-02-04, t-02-44, t-02-04, t-02-91, t-02-100, audit-hook, netzsperre]
requires:
  - phase: 02-10
    provides: "Netz-Stolperdraht fuer Kinder und Tests (offline.install_network_tripwire), AR-02-04 mit T-02-44 als akzeptiert"
  - phase: 02-14
    provides: "Logzeilen-Allowlist und das Gate test_log_calls.py"
  - phase: 02-22
    provides: "Containerbeweis mit --network none, Kanarienmuster aus test_lo_network.py"
provides:
  - "offline.decide(): reine Entscheidung je Auditereignis, erlaubt genau Wirt und Port der konfigurierten Nextcloud-Adresse"
  - "offline.install_server_network_guard(): Audithook im Serverprozess, nicht entfernbar, hoechstens einmal je Prozess"
  - "nc.nextcloud_target(): Wirt und Port aus NEXTCLOUD_URL, die einzige Ausnahme des Waechters"
  - "main.install_network_guard() als ersetzbare Funktion plus Logzeile ohne Adresse"
  - "autouse-Fixture no_server_network_guard: kein Testprozess erbt den Hook"
  - "Textgate und AST-Gate gegen einen vierten Aufrufer von main.main()"
  - "Probe mit vier Laeufen (Produktweg, Socket-Ebene, Positivkontrolle ohne Waechter, horchende Seite) und Mehrkostenmessung"
affects: [02-34, 02-35, 02-36, 02-40, phasenabschluss-02]
tech-stack:
  added: []
  patterns:
    - "Entscheidung und Installation getrennt: decide() ist rein und testbar, der Hook wird nur in main.py und in Unterprozessen installiert"
    - "Nicht entfernbare Prozesszustaende hinter einer ersetzbaren Funktion, zentral in conftest.py durch ein No-op ersetzt"
    - "Gate gegen den naechsten Aufrufer: AST-Liste der Dateien, die main.main() rufen, gegen eine festgeschriebene Liste"
    - "Veralteter Aufloesungsstand bricht nie die echte Verbindung: eine Neuauflösung ohne Zwischenspeicher vor dem Blockieren"
    - "Jede Gegenkontrolle mit eigener Positivkontrolle im gleichen Ablauf (mode=control ohne Waechter)"
key-files:
  created:
    - backend/tests/test_server_guard.py
    - backend/tests/probes/server_guard_probe.py
    - backend/tests/probes/audit_bench.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-33-server-guard.log
  modified:
    - backend/src/pii_redaction_backend/offline.py
    - backend/src/pii_redaction_backend/nc.py
    - backend/src/pii_redaction_backend/main.py
    - backend/tests/conftest.py
    - backend/tests/test_main.py
    - backend/tests/test_offline.py
    - backend/tests/test_probe.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
key-decisions:
  - "AF_UNIX bleibt immer erlaubt, auch ohne konfigurierte Adresse: eine Socketdatei verlaesst den Wirt nicht und HaRP wie uvicorn sprechen darueber"
  - "Der Wirt, auf dem der Server selbst horcht (APP_HOST), darf aufgeloest werden; ohne diese Ausnahme koennte der Server mit benanntem APP_HOST nicht starten (gemessen)"
  - "Fail closed: ohne lesbare NEXTCLOUD_URL ist jeder Netzschritt blockiert, AF_UNIX ausgenommen"
  - "Der Wert von where kommt aus einer geschlossenen Wortliste, ein unbekanntes Ereignis wird other"
patterns-established:
  - "Probe mit Modi statt mehreren Skripten: httpx, socket, control, bind in einer Datei, je Lauf ein Prozess"
  - "target_source im Antwortwort: belegt, dass die Ausnahme aus dem Produktcode kam und nicht aus einer Hilfsfunktion der Probe"
requirements-completed: [RES-02, SAFE-01]
duration: 100min
completed: 2026-12-11
---

# Phase 02 Plan 33: Netz-Stolperdraht im Serverprozess Summary

**Der Serverprozess hat jetzt einen Audithook, der genau Wirt und Port aus NEXTCLOUD_URL durchlaesst und jeden anderen Python-Netzschritt mit PermissionError und einer Logzeile ohne Adresse beendet; Handshake und claim laufen damit nachweislich unveraendert.**

## Performance

- **Duration:** rund 100 min
- **Started:** 2026-12-11T14:20Z
- **Completed:** 2026-12-11T15:00Z (lokale Arbeit), Task 3 am 11.12.2026 nach dem Push ausgewertet
- **Tasks:** 3 von 3 fertig
- **Files modified:** 12 (4 neu, 8 geaendert)

## Accomplishments

- **L-02-04 im Code geschlossen.** `offline.decide()` entscheidet je Auditereignis, `install_server_network_guard()` installiert den Hook, `main.main()` ruft die Installation direkt nach `harden_process()`. T-02-44 ist dabei beidseitig behandelt: die ausgehende Verbindung zu Nextcloud bleibt offen, und die horchende Seite kann weiter binden.
- **Kein Testprozess erbt den Hook.** Die autouse-Fixture `no_server_network_guard` ersetzt die Installation in jedem Test; ein Textgate (fuenf Dateien duerfen den Namen nennen), ein Aufrufgate (nur `main.py` und `tests/probes/`) und ein AST-Gate (genau `test_main.py` und `test_probe.py` rufen `main.main()`) halten das fest. Belegt ist es zusaetzlich direkt: `offline.guard_installed()` ist in der ganzen Suite `False`, und die 2040 Tests laufen durch.
- **Vier Belege auf Linux gemessen, jeder mit eigener Gegenprobe** (Protokoll in `raw/02-33-server-guard.log`, Messwert `gap_l_02_04`).
- **Ein echtes Risiko entdeckt und geschlossen:** ohne die Ausnahme fuer den horchenden Wirt haette der Waechter einen Server mit benanntem `APP_HOST` am Starten gehindert. Gemessen: `bind_named_without` ist `blocked`, `bind_named_with` ist `bound`.

## Task Commits

1. **Task 1 (RED): Tests fuer Waechter, Fixture und Gates** - `18e2817` (test)
2. **Task 1 + 2 (GREEN): Waechter, Ziel aus nc.py, Installation in main.py, beide Proben** - `ba01535` (feat)
3. **Task 2 Nachbesserung: Probe verliert ihre Messwerte nicht mehr bei einem Fehler** - `1073af5` (fix)
4. **Messwert und Protokoll** - `d7c13c0` (docs)

RED war echt: nach `18e2817` endeten alle 32 Tests der neuen Datei mit
`AttributeError: module 'pii_redaction_backend.main' has no attribute 'install_network_guard'`.

## Files Created/Modified

- `backend/src/pii_redaction_backend/offline.py` - `decide()`, `install_server_network_guard()`, `_resolve_host`/`_resolved` mit Zwischenspeicher (TTL 60 s, Schluessel inklusive roher NEXTCLOUD_URL) und Wiedereintrittsschutz ueber `threading.local`; `guard_installed()` und `forget_resolutions()` fuer die Tests. `install_network_tripwire()` fuer Kinder unveraendert.
- `backend/src/pii_redaction_backend/nc.py` - `nextcloud_target()` zerlegt die Adresse mit `urlsplit` (Standardport 80/443), `None` bei fehlendem Wirt, unlesbarem Port oder fremdem Schema. Im `__all__` und im Modul-Docstring.
- `backend/src/pii_redaction_backend/main.py` - `install_network_guard()` und `_blocked_network()`; `main()` installiert zwischen Haertung und Variablenpruefung.
- `backend/tests/conftest.py` - `no_guard()`, autouse-Fixture `no_server_network_guard`, `real_install_network_guard()` fuer den Spaehtest.
- `backend/tests/test_server_guard.py` - 35 Tests ohne Container: jeder Fall der Entscheidung, die Auflösungsfaelle, drei Gates mit Selbsttests, die Auswertungsfunktionen der vier Probenantworten und der Containerlauf.
- `backend/tests/probes/server_guard_probe.py` - vier Modi, je Lauf ein Prozess.
- `backend/tests/probes/audit_bench.py` - 100 000 Auditereignisse, Modi `plain` und `guard`.
- `backend/tests/test_offline.py` - der Unterschied der zwei Waende als Test.
- `backend/tests/test_main.py` - zwei Spaehtests zur Installation, zwei zur Logzeile.
- `backend/tests/test_probe.py` - Reihenfolge jetzt `harden, guard, check, run`.
- `.planning/.../02-MEASUREMENTS.json` - neuer Schluessel `gap_l_02_04`, alle fuenf alten Schluessel unveraendert (gepruefte Zusicherung im Schreibskript, Diff ist +100 Zeilen und nichts anderes).
- `.planning/.../raw/02-33-server-guard.log` - Befehl und Ausgabe je Lauf.

## Beweiskraft je Nachweis (Owner-Regel: beweist er das Verhalten oder nur seine Breite?)

| Nachweis | Beweist er das Verhalten? |
|---|---|
| `decide`-Tests (Wirt, Port, IP, AF_UNIX, leere URL, IP-Wechsel) | **Verhalten.** Reine Funktion, jeder Fall mit erwartetem Wort; der IP-Wechsel zaehlt die Aufrufe des Auflösers (genau zwei) und belegt damit die Neuauflösung, nicht nur das Ergebnis. |
| Textgate und Aufrufgate auf `install_server_network_guard` | **Breite plus Selbsttest.** Das Gate allein sagt nur, wo der Name steht; die Selbsttests (`guard_calls` feuert auf `offline.X(a, b)` und schweigt bei der Zeichenkette) belegen, dass es ueberhaupt etwas findet. |
| AST-Gate auf `main.main()` | **Verhalten des Gates.** Fuenf Probequellen zeigen, dass es beide Importformen findet und `runner.main()` nicht verwechselt. |
| `offline.guard_installed() is False` in der Suite | **Verhalten.** Direkte Messung am Prozesszustand, nicht eine Abwesenheit von Befunden. |
| Probe `httpx` | **Verhalten.** Produktpfad (nc.new_client, nc.app_api_headers, HANDSHAKE_PATH, CLAIM_PATH) mit installiertem Waechter: Handshake 200, claim gueltig geparst, Kanarie 2 Verbindungen; fremder Port genau einmal blockiert, zweite Kanarie 0. `target_source: nc` belegt, dass die Ausnahme aus `nc.nextcloud_target` kam. |
| Probe `socket` | **Verhalten.** Dieselbe Entscheidung eine Schicht tiefer plus AF_UNIX erlaubt. |
| Probe `control` (ohne Waechter) | **Das ist die Positivkontrolle.** Die fremde Kanarie zaehlt hier 1 und `foreign_outcome` ist `connected`. Damit ist die 0 der Gegenkontrolle eine Messung. Das ersetzt das testweise Ausschalten der Torbedingung: der Lauf ohne Waechter macht den Negativfall positiv. |
| Probe `bind` | **Verhalten.** Drei Woerter, davon eines das gemessene Risiko (`blocked` ohne `listen_host`) und eines die Wirkung der Abhilfe. |
| Mehrkosten (`audit_bench`) | **Verhalten plus Zahl.** `target_calls: 0` im guard-Lauf belegt den fruehen Ausstieg; lokal 2 ms gegen 14 ms auf 100 000 Ereignisse, in CI 2 gegen 15 ms (amd64) und 4 gegen 25 ms (arm64). |
| Logzeile | **Verhalten.** Die echte Zeile des `JsonFormatter` steht im raw-Protokoll; der dritte Aufruf uebergab absichtlich eine URL als Ereignisnamen, die Zeile sagt `server_guard:other`. |

## Decisions Made

1. **AF_UNIX immer erlaubt, auch bei fehlender Adresse.** Eine Socketdatei verlaesst den Wirt nicht, und HaRP und uvicorn sprechen darueber. Fail closed gilt fuer Netzschritte, nicht fuer Dateisockets. Im Docstring begruendet, mit eigenem Test.
2. **Der horchende Wirt darf aufgeloest werden** (siehe Abweichung 1).
3. **Der Zwischenspeicher-Schluessel enthaelt die rohe NEXTCLOUD_URL**, damit eine geaenderte Adresse nie aus dem Stand der alten antwortet (eigener Test).
4. **`where` aus geschlossener Wortliste.** Ein Ereignis ausserhalb `NETWORK_EVENTS` wird `other`, damit kein Name von aussen in das Log gelangt (T-02-91).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - fehlende kritische Funktion] Ausnahme fuer den Wirt, auf dem der Server horcht (`listen_host`)**
- **Found during:** Task 1
- **Issue:** Der Plan nennt nur die Nextcloud-Adresse als Ausnahme. uvicorn bindet `APP_HOST` aber **nach** der Installation des Waechters (`nc_py_api/ex_app/uvicorn_fastapi.py:36`, Standard `127.0.0.1`). asyncio loest einen benannten Wirt dabei ueber `socket.getaddrinfo` auf, und der Waechter haette das blockiert: der Server waere nicht gestartet. Das ist T-02-44 von der anderen Seite.
- **Fix:** `install_server_network_guard(..., listen_host=...)` und `decide(..., listen_host=...)`; `main.install_network_guard()` uebergibt `APP_HOST`. Nur die Auflösung dieses Wirts ist erlaubt, Verbindungen zu ihm bleiben der Portregel unterworfen.
- **Verification:** Modus `bind` der Probe, auf Linux gemessen: numerischer Wirt `bound` (kein Auditereignis), benannter Wirt ohne `listen_host` `blocked` (das Risiko), mit `listen_host` `bound`. Dazu zwei reine Tests.
- **Committed in:** `ba01535`

**2. [Rule 2 - fehlender Nachweis] Positivkontrolle zur Gegenkontrolle (Modus `control`)**
- **Found during:** Task 2
- **Issue:** Der Plan verlangt `canary_foreign == 0`. Eine 0 kann aber auch heissen, dass die Kanarie ueberhaupt nicht erreichbar war; dann belegt die Gegenkontrolle nichts.
- **Fix:** Modus `control` fuehrt denselben Ablauf ohne Waechter und muss `canary_foreign >= 1` und `foreign_outcome == "connected"` melden; eigene Auswertungsfunktion mit Selbsttests, eigenes Tor im Containertest.
- **Verification:** Linux gemessen: `blocked 0, canary_foreign 1, foreign_outcome connected`.
- **Committed in:** `ba01535`

**3. [Rule 2 - fehlender Nachweis] Modus `socket` und `target_calls` im Bench**
- **Found during:** Task 2
- **Issue:** Der Produktweg (httpx) beweist die Entscheidung nur dort, wo httpx verbindet; die Bedingung "Ereignis ausserhalb NETWORK_EVENTS ruft `target` nie" war nur rein getestet, nicht zur Laufzeit.
- **Fix:** Modus `socket` (Standardbibliothek, AF_UNIX eingeschlossen) und `target_calls` in `audit_bench.py`, beides mit Toren im Containertest.
- **Verification:** Linux: socket-Modus `blocked 1 / canary_foreign 0 / unix_allowed true`; Bench `target_calls 0` in beiden Modi.
- **Committed in:** `ba01535`

**4. [Rule 3 - blockierender Befund] `audit_bench.py` darf den Installer nennen**
- **Found during:** Task 2
- **Issue:** Das Abnahmekriterium des Plans listet vier Dateien fuer `grep -rl install_server_network_guard`; der Plan verlangt im selben Atemzug, dass `audit_bench.py` den Waechter installiert. Beides passt nicht zusammen, das Gate war rot.
- **Fix:** Die Liste nennt fuenf Dateien (`offline.py`, `main.py`, `server_guard_probe.py`, `audit_bench.py`, `test_server_guard.py`). Damit das Gate nicht nur eine Liste ist, prueft es zusaetzlich strukturell: jede Datei, die den Installer **aufruft**, ist `main.py` oder liegt in `tests/probes/`. `test_main.py` braucht den Namen fuer seinen Spaehtest und bezieht ihn als Konstante aus der Gate-Datei, taucht also im Textgate nicht auf.
- **Verification:** `test_only_five_files_name_the_installer_at_all`, `test_only_the_server_and_the_probes_call_the_installer`.
- **Committed in:** `ba01535`

**5. [Rule 1 - Fehler] Die Probe verlor ihre Messwerte, wenn ein Schritt eine Ausnahme warf**
- **Found during:** Task 2 (Windows-Lauf)
- **Issue:** `_run()` gab sein Woerterbuch erst am Ende zurueck; bei einer Ausnahme blieben `target_source`, `guard_installed` und beide Kanarienzaehler leer, und die Antwort nannte nur den Fehler.
- **Fix:** Das Woerterbuch gehoert jetzt `main()` und `_run()` fuellt es.
- **Verification:** Der Windows-Lauf meldet jetzt `guard_installed true, target_source nc, canary_allowed 0, canary_foreign 0` zusammen mit dem Fehler.
- **Committed in:** `1073af5`

**6. [klein] Zwei Tasks in einem Commit.**
Die Gates aus Task 1 pruefen Dateien, die Task 2 anlegt (`server_guard_probe.py`, `audit_bench.py`). Ein Commit nur mit Task 1 waere mit zwei roten Gates stehen geblieben, deshalb liegen Quellcode und beide Proben in `ba01535`. Die Trennung steckt in der Commit-Nachricht.

**7. [klein] Probe nimmt ein zweites Argument.**
Der Plan nennt `python -I server_guard_probe.py <out.json>`; vier Laeufe in einem Prozess waeren unmoeglich (ein Hook laesst sich nicht entfernen), also `<out.json> <mode>`, Rueckgabe 2 bei falschen Argumenten wie im Muster von `read_secrets.py`.

---

**Total deviations:** 7 (3x Rule 2, 1x Rule 3, 1x Rule 1, 2x klein)
**Impact on plan:** Kein Umfangszuwachs ausserhalb der Luecke. Vier der Abweichungen fuegen Nachweise hinzu, die der Plan verlangt, aber nicht abgesichert hatte; eine schliesst ein echtes Startrisiko, das ohne Messung unentdeckt geblieben waere.

## Befund fuer AR-02-04 (zum Nachtragen beim Phasenabschluss)

- **Messwert:** `gap_l_02_04` (lokal, 11.12.2026, SHA `1073af5`): Produktweg mit Waechter `handshake_status 200`, `claim_ok true`, `canary_allowed 2`, fremder Port `blocked 1` mit `canary_foreign 0`; Positivkontrolle ohne Waechter `canary_foreign 1`; Socket-Ebene `allowed_outcome connected`, `foreign_outcome blocked`, `unix_allowed true`; horchende Seite `bound / blocked / bound`; Mehrkosten 2 ms gegen 14 ms auf 100 000 Auditereignisse, `target_calls 0`. amd64 und arm64 aus CI (Lauf 48879865787, SHA `9afd29d`) stehen jetzt im Schluessel: beide Architekturen zeigen ohne Waechter `canary_foreign 1` und mit Waechter 0, `handshake_status 200` mit `claim_ok true`, `bind bound/blocked/bound`, Mehrkosten 2 gegen 15 ms (amd64) und 4 gegen 25 ms (arm64). In CI laeuft auch der httpx-Modus, der auf Windows nicht messbar war.
- **Restwirkung:** Der Waechter sieht weiterhin nur die Python-Ebene. Netzaufrufe aus C-Bibliotheken im Serverprozess (keine im heutigen Produktcode, siehe Quellenpruefung: ausser `offline.py` nutzt kein Modul `socket`) sieht er nicht; dort wirken seccomp im Kind und `--network none` im Beweislauf. Wer `NEXTCLOUD_URL` oder `APP_HOST` setzen kann, verschiebt die Ausnahme (T-02-90, akzeptiert, im Docstring begruendet). Ein fremder Wirt, der auf dieselbe IP und denselben Port auflöst, kommt durch.
- **Bedingung fuer Neubewertung:** neue Bibliothek im Serverprozess, die selbst ins Netz greift; Wechsel der Startart (anderer ASGI-Server, anderer Bindeweg); Ausfall von seccomp auf einem Zielhost.
- `02-ACCEPTED-RISKS.md` wurde bewusst nicht angefasst (mehrere Lueckenplaene laufen parallel, Plan 02-33 sagt das ausdruecklich).

## Issues Encountered

1. **Audithook nicht entfernbar, drei Aufrufer von `main.main()`.** Geloest wie geplant: zentrale autouse-Fixture plus Gates. Zusaetzlich gelernt: `pytest.fixture` liefert in pytest 9.2 ein `FixtureFunctionDefinition`, der autouse-Nachweis liest `_fixture_function_marker.autouse`.
2. **Der httpx-Modus laeuft auf Windows nicht.** asyncio verbindet dort seine Signalleitung ueber TCP-Loopback, der Waechter blockiert das. Auf Linux nutzt asyncio `socketpair(2)` mit AF_UNIX; dort laufen alle vier Modi. Gemessen und im raw-Protokoll festgehalten, kein Produktbefund (der Server laeuft nur auf Linux).
3. **Kein Image der App auf dieser Maschine.** Die Linux-Belege liefen in `python:3.13-slim-bookworm` mit den Pins aus `pyproject.toml`, nicht im Produktionsimage. `docker ps` war vor jedem Lauf leer, Containerarbeit seriell.
4. **`.venv` im Worktree fehlte.** `uv sync --frozen` im Worktree angelegt (gitignoriert).

## Offen (nicht behoben, nicht behauptet)

1. **Der Augenschein der Logzeile im Containerlog fehlt, die Aussage nicht.** Die Zeile "network blocked in the server" steht nicht im Log von 48879865787, weil die Probe kein Protokoll einrichtet und `logs.configure()` nur im echten Serverstart laeuft; `grep -c` ergibt dort 0. Belegt ist die Behauptung statt dessen durch zwei Tests, die in Python gates 48879865782 gruen liefen: `backend/tests/test_main.py:214` verlangt genau eine Zeile ohne `host`, `port`, `url` oder `address`, `:225` verlangt `server_guard:other` fuer einen fremden Ereignisnamen. Die formatierte JSON-Zeile selbst ist lokal gemessen. Wer den Augenschein im Container will, braucht einen Schritt in `sandbox.yml`; das ist eine Workflow-Aenderung und nicht Teil dieses Plans. Abschnitt 13 des raw-Protokolls sagt das so.
2. **Ein fremder Wirt mit derselben aufgeloesten Adresse** kommt durch (T-02-90, akzeptiert). Nicht gemessen, weil die Disposition `accept` ist.
3. **`02-ACCEPTED-RISKS.md`** traegt den Befund aus dem Abschnitt oben noch nicht; das gehoert laut Plan zum Phasenabschluss.

## Known Stubs

Keine. Jeder Pfad ist verdrahtet, es gibt keinen Schalter, der den Waechter abschaltet, und keinen leeren Rueckgabewert: der Modus `control` der Probe installiert bewusst keinen Waechter, das ist die Positivkontrolle und als solche benannt und getort.

## Next Phase Readiness

- Fuer den Phasenabschluss liegt der AR-02-04-Befund fertig formuliert vor (Abschnitt oben), die CI-Werte stehen jetzt in `gap_l_02_04`.
- Weitere Lueckenplaene koennen auf `offline.decide` aufsetzen; wer eine Datei anlegt, die `main.main()` ruft, wird vom AST-Gate angehalten und muss die Deckung durch die Fixture pruefen.
- **Blocker:** keiner. L-02-04 ist im Code geschlossen und in CI belegt (vier Laeufe auf `9afd29d` success, deploy-harp auf elf Beinen).

## Self-Check: PASSED

- Dateien vorhanden: `test_server_guard.py`, `probes/server_guard_probe.py`, `probes/audit_bench.py`, `raw/02-33-server-guard.log`, `02-33-SUMMARY.md`.
- Commits vorhanden: `18e2817`, `ba01535`, `1073af5`, `d7c13c0`, `243ba32`, alle als `street1983nk <k.cherif@outlook.de>` und ohne Session- oder Co-Author-Zeile (gezaehlt: 0).
- `02-MEASUREMENTS.json` traegt `amd64`, `arm64`, `run`, `sha`, `ar_measure_794f015` und neu `gap_l_02_04` mit den vier Probenantworten. Nach dem Nachtragen der CI-Werte gegengeprueft: ein einziger Diff-Hunk, 189 Zeilen dazu und 5 ersetzt, die Werte aller uebrigen Schluessel beim Parsen bitgleich, JSON gueltig.
- Gates vor dem SUMMARY: 2040 Tests gruen (41 uebersprungen, Containertests abgewaehlt), ruff check und ruff format gruen, pyright 0 Fehler, vulture ohne Ausgabe.
- Nach dem Merge in main (811fd96) unabhaengig nachgemessen: `uv run pytest -q -rs` ergibt 2040 bestanden, 97 uebersprungen, Exit 0. Die Differenz der Skips ist genau abgerechnet: 97 minus 56 mit dem Grund "container only" sind die 41 oben, die bestandenen 2040 stimmen auf den Test. ruff check "All checks passed", ruff format "144 files already formatted", pyright 0 Fehler 0 Warnungen, vulture ohne Ausgabe.
- `STATE.md` und `ROADMAP.md` wurden nicht angefasst (Worktree-Lauf, der Orchestrator fuehrt sie).

---
*Phase: 02-sicherer-dateieingang-und-kindprozess-sandbox*
*Completed: 2026-12-11 (alle drei Tasks)*
