---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 29
subsystem: runner
tags: [safe-01, safe-03, job-05, l-02-02, ar-02-02, t-02-04, t-02-26, t-02-70, t-02-71, fail-closed, protection-missing]
requires: [02-19, 02-20, 02-23]
provides:
  - "Grund protection_missing in beiden geschlossenen Listen, benachrichtigend (Owner 11.12.2026)"
  - "Fail-closed-Tor im Runner vor dem Download fuer docx und odt"
  - "Karte und zwei Admin-Saetze in DE/EN/FR, acht Kataloge"
  - "AR-02-02-Containertest mit zwei Positivkontrollen, in CI 48801760397 auf amd64 und arm64 bestanden"
affects: [02-30, 02-31, 02-40]
tech-stack:
  added: []
  patterns:
    - "Tor vor dem Download statt Abbruch im Kind: die Datei kommt gar nicht in den Container"
    - "Unbekannter Zustand zaehlt als fehlende Schicht (fail closed), nie als in Ordnung"
    - "Jede Negativprobe mit Gegenprobe: Tor ausgeschaltet, Test muss rot werden"
    - "Zustand der Schutzschichten als einspeisbare Naht (sandbox_state), kein Produktionsschalter"
key-files:
  created: []
  modified:
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/src/pii_redaction_backend/main.py
    - backend/src/pii_redaction_backend/sandbox/probe.py
    - backend/src/pii_redaction_backend/sandbox/jail.py
    - backend/tests/test_runner.py
    - backend/tests/test_jail.py
    - backend/tests/test_trilingual.py
    - backend/tests/test_container_ar_risks.py
    - backend/tests/conftest.py
    - backend/tests/product_path.py
    - backend/tests/test_container_corpus_helpers.py
    - backend/tests/test_collection_markers.py
    - php/lib/Model/Reason.php
    - php/src/ReviewPlaceholder.vue
    - php/templates/admin.php
    - php/l10n/de.json, de.js, de_DE.json, de_DE.js, en.json, en.js, fr.json, fr.js
    - php/tests/Unit/ModelTest.php
    - php/tests/Unit/JobServiceTest.php
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
decisions:
  - "Texte der Gruppe 7 und die zwei neuen Gruppe-6-Zeilen sind am 11.12.2026 unveraendert freigegeben, keine Nachtextung (Owner, Wortlaut in 02-TEXTS.md)"
  - "PDF-Weg bleibt offen (Owner 'pdf-offen'): das Tor greift nur fuer docx und odt, weil runner.py:478 den PDF-Weg an _sanitize und _soffice vorbeifuehrt; die Restwirkung der beiden lesenden Kinder bleibt AR-02-02/T-02-72"
  - "protection_missing benachrichtigt (Owner 'benachrichtigen'), abweichend von D-02-02 und vom Vorschlag des Plans: die Ursache liegt am Host, nur die Verwaltung kann sie beheben"
  - "Unbekannter Schutzzustand (None) zaehlt als fehlende Schicht; im Betrieb kann er nicht auftreten, weil main.py die Probe vor dem Runner laufen laesst"
  - "jail != ok loest dieses Tor NICHT aus: eine angebotene, nicht ladbare Schicht ist Exit 71 mit eigenem Grund (L-02-09)"
  - "Containertestprozesse probieren den echten Hostzustand selbst (pytest_sessionstart), statt einen gesunden Zustand zu faelschen"
metrics:
  completed: 2026-12-11
  tasks: "3/3"
---

# Phase 2 Plan 29: Fail closed ohne seccomp oder Landlock Summary

Fehlt dem Kernel seccomp oder Landlock, endet ein DOCX- oder ODT-Auftrag mit dem eigenen Grund `protection_missing`, bevor die Datei heruntergeladen wird, und der Nutzer liest an der Dateikarte einen Satz zur Lage und einen Abhilfe-Satz in DE, EN und FR; ein PDF-Auftrag läuft auf demselben Host weiter, weil sein Weg LibreOffice nie startet. Damit ist D-02-11 (Weiterbetrieb mit weicher Isolation) ersetzt.

## Fortschritt und Commits

| Task | Name | Typ | Commit |
|---|---|---|---|
| 1 | Grund protection_missing in die geschlossenen Listen, Texte entwerfen | auto | `33b8bf0` |
| 2 | Owner gibt Texte und PDF-Weg frei | checkpoint:decision | entschieden 11.12.2026, Übergabe `e642953`, Antworten in `02-TEXTS.md` |
| 3 | Fail-closed-Tor im Runner, Karte, Admin-Satz, Tests | auto | `656c8af` |

Dieser Plan lief in zwei Sitzungen: die erste hielt am blockierenden Checkpoint an und hinterließ `02-29-CHECKPOINT.md` (mit `e642953` committet), die zweite setzte mit den drei Owner-Antworten bei Task 3 fort und hat die Übergabedatei wieder gelöscht.

## Die drei Owner-Antworten vom 11.12.2026

Wortlaut in `02-TEXTS.md` unter "Freigabe der Gruppe 7 und der neuen Gruppe-6-Zeilen", damit später nachlesbar bleibt, was entschieden wurde.

1. **Texte freigegeben**, unverändert wie entworfen, alle drei Sprachen, keine Nachtextung.
2. **`pdf-offen`**: DOCX und ODT abgelehnt, PDF läuft weiter; die Torbedingung prüft deshalb zusätzlich das Format.
3. **`benachrichtigen`**: `protection_missing` verlässt `isPrecheckRefusal()` und sendet `job_failed`. Ein neuer Benachrichtigungstext entsteht nicht, weil `job_failed` seinen am 16.11.2026 freigegebenen Text behält ("An analysis failed" / "The review page shows why."); der Grund steht an der Karte.

## Was gebaut wurde

**Tor im Runner** (`runner/runner.py`): neue Konstruktornaht `sandbox_state: Callable[[], probe.SandboxState | None] = probe.current` und in `_analyze` direkt nach der `job.expected is None`-Prüfung, also vor `_fresh_folder` und vor dem Download, in Zeile 417:

```
if job.expected != "pdf" and not layers_complete(self._sandbox_state()):
    raise _Fail(Reason.PROTECTION_MISSING)
```

`layers_complete(state)` (Zeile 131) ist eine reine Funktion: beide Schichten `active`, und `None` ist falsch (fail closed). An der Torstelle stehen die drei Begründungen des PDF-Wegs, der Hinweis "ersetzt D-02-11" und der Hinweis, dass `jail != ok` hier absichtlich nicht geprüft wird (L-02-09, Exit 71, eigener Grund). Kein neuer Log-Schlüssel: `_fail` protokolliert job_id, task und reason bereits.

**PHP**: `protection_missing` ist aus `isPrecheckRefusal()` entfernt, der Kommentar nennt den Entscheid mit Datum und Begründung. `JobService::toFailed` sendet dadurch `Subject::JobFailed`; am Code ist nichts weiter zu ändern, die eine Weiche ist diese Liste.

**Texte**: Karte `protection_missing` (Titel und Abhilfe) in `ReviewPlaceholder.vue` nach den übrigen Vorprüfungs-Gründen, die zwei neuen Admin-Sätze in `templates/admin.php`, und alle vier Zeilen in den acht Katalogen (`de`, `de_DE`, `en`, `fr`, je `.json` und `.js`), `de` und `de_DE` wortgleich. Der alte zweite Satz "Analyses run with reduced protection." steht in keinem Katalog und nicht mehr in `admin.php`.

## Nachweise, und warum jeder davon ohne das Tor nicht grün wird

Die Plan-Prüfung dieser Runde fand achtmal einen Nachweis, der grün wird, ohne die Lücke zu schließen. Jeder Nachweis hier ist gegen genau diese Frage geprüft.

**1. Vier Negativfälle, `test_without_a_layer_a_docx_or_odt_fails_protection_missing_before_any_download`** (docx ohne seccomp, odt ohne Landlock, docx ohne beide, odt mit unbekanntem Zustand). Sie verlangen `("ack", "failed", {"reason": Reason.PROTECTION_MISSING})`, dazu `fetches == 0`, `children() == []`, `converted == []`, `progress_events() == []` und dass der Arbeitsordner nicht existiert.

*Gegenprobe, gemessen:* Die Torbedingung wurde zu `if False:` geändert (Datei vorher kopiert, danach per sha256 identisch zurückgestellt: `6eeb5680ea03648d3feb0a8ca745a7e4b1b43b252373f5c19fff5ca5d3eb9ef8` vor und nach dem Versuch). Ergebnis: **alle vier Fälle rot**, und zwar mit `reason=wrong_type` statt `protection_missing`, also hatte der Runner die Datei heruntergeladen und die echte Vorprüfung sie beurteilt. Der Test kann ohne das Tor nicht grün werden, und das Wort kann aus keiner anderen Stelle kommen: `PROTECTION_MISSING` steht genau einmal in `runner.py`. Die Zähler `fetches == 0` und `progress_events() == []` sind die eigentliche Lücke (T-02-70: die Datei darf gar nicht in den Container), nicht nur das Wort.

**2. Positivkontrolle PDF**, `test_positive_control_a_pdf_still_reaches_review_without_a_layer`: derselbe fehlende Zustand, `expected="pdf"`, Ergebnis `review` mit zwei Seiten. **Ehrlich dazu:** diese Probe ist mit und ohne Tor grün, sie beweist das Tor nicht. Sie beweist, dass das Tor nicht zu breit ist, also den Owner-Entscheid `pdf-offen`. Rot würde sie, wenn das Tor ohne Formatprüfung gebaut wäre (`alles-zu`).

**3. Positivkontrolle DOCX mit beiden Schichten**, `test_positive_control_a_docx_runs_as_before_with_both_layers_active`: `review`, drei Kinder, LibreOffice gerufen. Auch sie ist ohne Tor grün; rot wird sie, wenn das Tor unabhängig vom Zustand greift. Zusammen mit (1) trennt sie "fehlende Schicht" von "Format" als Ursache.

**4. Grenze zu L-02-09**, `test_a_failed_jail_alone_is_not_this_gate_and_a_docx_still_runs`: `jail=failed`, beide Schichten `active`, DOCX erreicht `review`. Rot, sobald jemand `jail != ok` in `layers_complete` aufnimmt. Das ist die Gegenrichtung zu (1) und hält die zwei Lücken auseinander.

**5. Reine Funktion**, `test_layers_complete_counts_an_unknown_state_as_a_missing_layer`: `None` und jede einzeln fehlende Schicht sind falsch, `jail=failed` allein ist wahr. Ohne die `None`-Zeile im Produkt wird diese Probe rot, das ist der fail-closed-Teil.

**6. Drei Sprachen**, `test_the_protection_missing_card_and_admin_lines_are_in_every_language`: die vier Zeilen stehen in `de`, `de_DE`, `en`, `fr`, in `.json` **und** `.js`, nicht leer, nicht gleich dem Quelltext (außer `en`), zeichengenau gleich dem freigegebenen Wortlaut; `de == de_DE`; der alte zweite Satz kommt in keinem Katalog und nicht in `admin.php` vor; der `case` steht in der Vue mit beiden Quelltexten. Dazu `test_self_the_protection_check_fires_on_a_dropped_and_on_an_untranslated_key`: der Prüfer schlägt bei fehlendem, leerem und unübersetztem Schlüssel wirklich an (Selbsttest, sonst wäre ein stiller Prüfer möglich).

**7. PHP-Semantik, unabhängig gelesen.** Der Entscheid "benachrichtigen" hängt an einer einzigen Weiche. Statt sie nur im Test nachzulesen, wurde die Aufzählung in einem `php:8.2-cli`-Container mit einem eigenen kleinen Skript ausgelesen (nur `lib/Model/Reason.php`, ohne Nextcloud). Ausgabe für alle 24 Gründe, hier der entscheidende Teil:

```
signature_declined=notifies
render_timeout=notifies
protection_missing=notifies
unsafe_content=silent
```

Dazu `php -l` ohne Befund für alle PHP-Dateien (dasselbe Tor wie der Job "php -l" in `php.yml`). In `ModelTest.php` ist das Wort aus der ersten in die zweite literale Liste gewandert; in `JobServiceTest.php` steht es jetzt im Datenlieferanten `errorReasons`, dessen Test prüft, dass wirklich eine Benachrichtigung an den Initiator geht. Beide Listen sind von Hand geschrieben und lesen die Produktliste absichtlich nicht (Gegenprobe nie mit dem Muster der Umsetzung).

**8. Containerbeweis AR-02-02** (`test_ar_02_02_without_a_layer_a_docx_is_refused_and_a_pdf_still_runs`, Marker `container`): Probe-Zustand des Testprozesses isoliert, dann dreimal gefragt, nämlich echt, mit `seccomp_available=lambda: False` und wieder echt. Auf dem Zustand ohne seccomp laufen eine DOCX und eine PDF über den Produktweg, mit beiden Schichten dieselbe DOCX. Verlangt: DOCX `failed/protection_missing` mit `stages == ()` und `WatchedConvert` nie gerufen, PDF `review` mit zwei Seiten, DOCX mit Schichten `review` durch echtes LibreOffice (`soffice=pdf`), nichts in `/tmp` übrig. Vor den Behauptungen steht die Vorbedingung `offered.seccomp == ACTIVE` mit der Fehlermeldung "the positive control is worthless", damit ein Image ohne die Schicht den Beweis nicht stillschweigend entwertet. **Lauf 48801760397 vom 11.12.2026 belegt ihn auf beiden Architekturen** (siehe "CI-Belege").

## Gates (lokal, 11.12.2026)

| Gate | Ergebnis |
|---|---|
| `uv run pytest -q` (ganze Suite) | 1996 bestanden, 96 übersprungen, Exit 0 (zweimal hintereinander) |
| Plan-Satz: test_runner, test_jail, test_trilingual, test_container_ar_risks_helpers, test_php_gates, test_model, test_php_schema, test_playwright_contract | 342 bestanden, 7 übersprungen |
| `uv run ruff check --no-cache .` | All checks passed |
| `uv run ruff format --check --no-cache .` | 141 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` (ganzes Paket, nicht nur runner) | 0 errors, 0 warnings |
| `uv run vulture` | ohne Befund |
| `npm run build` (php) | grün, 260 Module; der neue Kartentitel steht einmal in `js/pii_redaction-review.mjs` |
| `php -l` über alle PHP-Dateien (Container `php:8.2-cli`) | kein Syntaxfehler |

Für `npm run build` hat der Worktree keine `node_modules`; es wurde eine Junction auf die des Haupt-Checkouts gelegt (`php/node_modules` steht in `.gitignore`, ebenso `php/js`, also committet das nichts). Containerarbeit lief seriell, `docker ps` vorher leer, alle Läufe mit `--rm --network none`.

## Abweichungen vom Plan

Alles Folgende ist Rule 2 oder Rule 3 (fehlender Nachweis beziehungsweise blockierender Befund) und ohne Rückfrage erledigt. Keine der Dateien steht in `files_modified` des Plans.

**1. [Rule 2] `php/tests/Unit/JobServiceTest.php`: `protection_missing` in `errorReasons`.**
Ohne diese Zeile belegt nichts, dass der Grund wirklich benachrichtigt; `ModelTest` prüft nur die Liste, nicht die Wirkung. `JobServiceTest::testAnErrorFailsGoesToPurgeAndNotifiesOnce` prüft Status, Ereignisse und die gesendete Benachrichtigung. Commit `656c8af`.

**2. [Rule 3] `backend/tests/conftest.py` (plus reine Hilfsfunktion und ihr Test in `test_collection_markers.py`).**
Der Produktweg-Harness baut den echten Runner, dessen Tor `probe.current()` liest. Im Container läuft pytest per `docker exec` als eigener Prozess **neben** dem Server (PID 1), hat also einen leeren Zustand; jeder DOCX-Lauf von `test_container_corpus.py` und `test_container_soffice_diag.py` wäre als `protection_missing` geendet statt sein eigenes Thema zu messen. Neu: `pytest_sessionstart` probiert einmal je Prozess den **echten** Zustand, nur wenn `PII_IN_CONTAINER=1` und noch kein Zustand da ist (`needs_sandbox_probe`, mit vier Fällen getestet). Ein Image, dem eine Schicht wirklich fehlt, wird damit nicht übertüncht.
*Erster Versuch verworfen:* eine autouse-**async**-Fixture tat dasselbe, gab aber jedem Test einen Event Loop. Das brach `tests/test_reaper.py::test_a_member_still_dying_is_waited_for_a_bounded_time`, weil der Loop `time.monotonic` aufruft, das der Test durch einen endlichen Zähler ersetzt (StopIteration im Teardown). Mit dem Session-Hook läuft außerhalb des Containers kein Loop und kein Code.

**3. [Rule 3] `backend/tests/test_container_corpus_helpers.py` und `backend/tests/product_path.py`.**
Fünf Harness-Tests liefen durch das neue Tor rot (`reason='protection_missing'` statt `damaged`, `too_many_pages`, `review`), weil sie auf jeder Maschine ohne Probe laufen. Neu: eine autouse-Fixture setzt für dieses Modul einen Host mit beiden Schichten, mit Begründung im Docstring; `product_path.py` sagt im Modul-Docstring, dass `run_product` den echten Zustand liest und warum. Damit steht die Annahme im Code, statt unsichtbar zu sein.

**4. [Rule 2] `backend/src/pii_redaction_backend/sandbox/jail.py`.**
Dritte Stelle, die D-02-11 als geltend nannte ("A layer the kernel does not offer is skipped (D-02-05, D-02-11)"); die Übergabe nannte nur zwei. Jetzt mit dem Zusatz, dass der Runner den Auftrag trotzdem ablehnt und nur der PDF-Weg dieses Programm noch erreicht. Die übrigen D-02-11-Nennungen (`api/status.py:36`, `runner.py:88`, `php/templates/admin.php:12`, `php/src/admin.ts`, `php/lib/Settings/Admin.php`, `php/lib/Controller/SettingsController.php`) bleiben absichtlich stehen: sie betreffen den Teil von D-02-11, der weiterlebt, nämlich dass der Admin den Zustand sehen muss. Ersetzt ist nur der Weiterbetrieb mit weicher Isolation.

**5. [Nachtrag aus der Übergabe] `main.py` und `sandbox/probe.py`.**
Beide nannten D-02-11 als geltenden Entscheid. `main.py` sagt nun, was die fehlende Schicht wirklich stoppt (einen DOCX- oder ODT-Auftrag) und warum die Probe vor dem Runner läuft (Zeile 124); der Modul-Docstring der Probe sagt, dass ihre Antwort seit L-02-02 eine Produktentscheidung ist und nicht nur ein Statusfeld.

**6. [klein] Abnahmekriterium-Zähler.**
Der Plan verlangt `grep -c protection_missing backend/tests/test_runner.py` mindestens 3; mit Testname und Kommentar waren es 2. Statt eines Kommentars kam eine echte Behauptung dazu: `fake.acks()[0][2]["reason"].value == "protection_missing"`, also das Wort, das die PHP-App speichert (32 Zeichen, geschlossene Liste). Jetzt 4.

## CI-Belege (Stand 61709f9, 11.12.2026)

Alle fünf Läufe auf `phase-02`, SHA `61709f91aaf11bacbeeb97217c0dab37e485cb25`, jeder mit Schluss `success`:

| Lauf | Nummer |
|---|---|
| Sandbox and network proof | 48801760397 |
| Deploy through HaRP | 48801760335 |
| PHP gates | 48801760530 |
| Python gates | 48801760494 |
| Security scans | 48801760345 |

Die zwei Belege, die lokal nicht zu haben waren, sind damit erbracht. Weil beide Suiten mit `-q` laufen und keine Testnamen ausgeben, ist der Beleg über die Anzahl geführt, also unabhängig vom Muster der Umsetzung:

**AR-02-02-Containerbeweis.** Im Lauf davor (48782399548, SHA `aaefad9`, der Stand direkt vor 02-29) zählte die Containersuite auf amd64 `54 passed, 1923 deselected`, auf arm64 `53 passed, 1 skipped, 1923 deselected`. In 48801760397 sind es amd64 `55 passed, 1937 deselected` und arm64 `54 passed, 1 skipped, 1937 deselected`. Genau ein Containertest mehr auf beiden Architekturen, dazu 14 abgewählte mehr, also die neuen Nicht-Container-Tests dieses Plans. Die Vorbedingung `offered.seccomp == ACTIVE` hätte den Lauf rot gemacht, wenn dem Image die Schicht fehlte; sie tat es nicht. Nebenbefund aus demselben Lauf: `CORPUS-JAIL-SUM files=47 passed=47 refused=34 wrong=0 max_ms=723` (amd64) und `max_ms=633` (arm64), also kein stiller Durchfall der Korpusmessung durch das neue Tor.

**PHP-Benachrichtigung über `JobService`.** 48801760530 meldet `OK (346 tests, 3032 assertions)`, der letzte PHP-Lauf davor (46253756844, SHA `201b483`) `OK (345 tests, 3013 assertions)`. Dass die Differenz von einem Test und 19 Behauptungen allein diesem Plan gehört, ist belegt: `git log 201b483..61709f9 -- php/tests` nennt ausschließlich die beiden 02-29-Commits `b61a16b` und `c4b0c56`, und `git diff --stat` dazu zeigt nur `JobServiceTest.php` (+5) und `ModelTest.php` (+9/-3).

## Offen (nicht behoben, nicht behauptet)

1. **Der Session-Hook für Containerprozesse ist aus dem Code begründet, nicht in CI beobachtet.** Dafür spricht, dass `test_ar_02_09_...` im Testprozess schon heute `await probe.run()` ruft und `jail == ok` belegt, der Aufruf dort also funktioniert. Falls er doch scheitert, scheitert er laut: die DOCX-Läufe der Korpusmessung würden als `protection_missing` enden und die Suite rot machen, nicht still danebenliegen.
2. **Eine der drei Begründungen des PDF-Wegs ist eine Bewertung, keine Messung** (übernommen aus der Übergabe): dass die Angriffsfläche von PyMuPDF und pikepdf um Größenordnungen kleiner ist als die von LibreOffice, ist in diesem Plan nicht messbar und steht im Code-Kommentar ausdrücklich als Urteil mit Verweis auf dieses SUMMARY. Die zwei anderen sind am Code belegt (`runner.py:478` verzweigt `if job.expected == "pdf":` und überspringt `_sanitize` und `_soffice`; `main.py:124` probiert vor dem Start des Runners).
3. **Die Karte hat noch kein Owner-Bild.** `ci/playwright/review.spec.ts` führt mit `FAILURE_REASONS` ein Bild je Grund der UI-SPEC-Tabelle; `protection_missing` fehlt dort. Nicht ergänzt, weil die UI-Abnahme der Owner gemeinsam führt. In `deferred-items.md` eingetragen.
4. **AR-02-02 selbst ist noch nicht neu gefasst.** Der Plan nennt das ausdrücklich als nicht zu seinem Umfang gehörend (Phasenabschluss). Der Befund, der dort nachzutragen ist: die Restwirkung gilt jetzt nur noch für den PDF-Weg (precheck- und render-Kind ohne Netzsperre), nicht mehr für LibreOffice.

## Known Stubs

Keine. Das Tor, die Texte und die Benachrichtigung sind vollständig verdrahtet; es gibt keine leeren Rückgaben, keine Platzhaltertexte und keinen Schalter, der den Schutz abschaltet.

## Threat Flags

Keine neue Angriffsfläche. Der Plan nimmt Fläche weg (LibreOffice startet auf einem Host ohne Schicht nicht mehr) und führt keinen neuen Endpunkt, keinen neuen Rechtepfad und keine Schemaänderung ein. Der Nutzertext nennt kein Kürzel und keinen Hostzustand (T-02-71 bleibt gemindert); T-02-72 bleibt bewusst akzeptiert.

## Self-Check: PASSED

- `.planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-29-SUMMARY.md` vorhanden
- `02-29-CHECKPOINT.md` gelöscht (die Übergabe ist mit diesem SUMMARY erledigt)
- Commits vorhanden: `33b8bf0` (Task 1), `e642953` (Übergabe), `656c8af` (Task 3)
- `STATE.md` und `ROADMAP.md` unberührt (der Orchestrator schreibt sie)
