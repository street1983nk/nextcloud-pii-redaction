---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
verified: 2026-12-16T00:00:00Z
status: passed
score: 4/4 Roadmap-Kriterien und 6/6 Anforderungen verifiziert (mit 3 Warnungen ohne Blockerwirkung)
overrides_applied: 0
gaps: []
warnings:
  - "02-SECURITY.md Frontmatter widerspricht dem Sign-Off: status open, threats_closed 102, Audit-Trail 1 offen; Sign-Off und Approval nennen 103/103 und threats_open 0"
  - "REQUIREMENTS.md (Zeilen 24, 29-32, 117 und Tabelle 183-187) und ROADMAP.md (Phase 2 Zeile 19) zeigen noch Pending bzw. [ ]"
  - "Flutwächtertest test_l_02_01_a_fork_flood_ends_at_the_watcher_in_under_two_seconds hat einen Abtast-Wettlauf (deferred-items.md Zeile 62), Produkt handelt richtig; Entscheid beim Owner"
human_verification: []
---

# Phase 2: Sicherer Dateieingang und Kindprozess-Sandbox, Verifikationsbericht

**Phase-Ziel:** Keine bösartige oder kaputte Datei kann die ExApp übernehmen oder ins Netz rufen: alle Parser laufen isoliert und begrenzt, gefährliche Eingaben werden vor dem Parsen mit konkretem Grund abgewiesen.
**Status:** passed (Re-Verifikation: nein, Erstverifikation)
**Hinweis zum Umfang:** Pytest ist lokal nicht installiert, die Suite wurde hier nicht gelaufen. Belegt ist per Code-Lesung und über die Messdatei `02-MEASUREMENTS.json` mit Lauf-Nummern (CI-Läufe auf amd64 und arm64), nicht durch eigenen Containerlauf.

## Roadmap-Kriterien

| # | Kriterium | Status | Beleg |
|---|-----------|--------|-------|
| 1 | Kein AppAPI-Geheimnis im Kind, Zeit-/Speichergrenzen, Kill der ganzen Gruppe, keine Zombies | VERIFIZIERT | `workers/child.py:46-65` SAFE_ENV (nur PATH, HOME, LANG, OMP_THREAD_LIMIT, MALLOC_ARENA_MAX), `child_env` Z.154, `env=child_env(...)` Z.267, `start_new_session=True` Z.271; `sandbox/reaper.py` reap_group; `sandbox/jail.py:157-165` rlimits (CPU, FSIZE, NOFILE, AS, CORE); Messwerte `a1_frpc_environ=denied`, `dumpable_server_environ=denied`, `jail_reads_*` (precheck: server_environ, frpc_environ, client_key alle denied, Kontrolle `read`) auf beiden Architekturen; Gabelwächter `sandbox/groupwatch.py` (L-02-01, Lauf 48994039492) |
| 2 | Bomben-/XXE-/Doppelnamen-/External-Rels-Korpus in CI abgewiesen; DOCX mit externem Bild und Makro ohne Netzaufruf | VERIFIZIERT | `corpus_jail`: 34 abgewiesen, Wörter z.B. `dup_*`/`traversal_*`/`zip_ratio_bomb` = unsafe_content, `pdf_flate_bomb`/`pdf_objects_500001` = too_large, beide Architekturen; Container überlebt (`total_s` 23,5). `lo_network_a` bis `d`: `ext_image/ext_altchunk/ext_includepicture/ext_template.docx` connections 0, Makro `absent`; Positivkontrolle `positive_control_connections` `odt_ext_image.odt: 3` zeigt, dass der Zähler Verbindungen sieht; `positive_control_macro=absent` |
| 3 | Konkreter Ablehnungsgrund für verschlüsselt, E2E, defekt, falsch benannt, zu groß (über 300 Seiten); Signatur-Hinweis vor der Analyse | VERIFIZIERT | `pdf_user_password` = encrypted_pdf, `odt_encrypted` = encrypted_document, `pdf_301_pages` = too_many_pages, `pdf_300_pages` = ok, `pdf_signed` = confirm (Messdatei); `intake/limits.py` MAX_PAGES=300; `runner/runner.py:478-484` signiert und nicht bestätigt endet mit ack(confirm), 508-511 Seitendeckel; PHP: `JobService.php:119-122` E2E-Ordner abgewiesen (Reason::E2eEncrypted), `:332-347` Signaturhinweis und Bestätigung; Owner-Abnahme der Karten 15.12.2026 (02-39) |
| 4 | Lauf mit `--network none`: Presidio, tldextract, GLiNER2 ohne versteckte Netzaufrufe | VERIFIZIERT | `sandbox.yml:186,205,236,275` `docker run --network none`; `offline.py` (255 Z.); Messwerte `offline_stack_jailed`/`unjailed`: email und person erkannt, `net_events: 0`, `exit 0`; Positivkontrolle `offline_positive_control`: `event_names ["socket.getaddrinfo"]`, `net_events 2`, Erkennung aus (Tripwire reagiert); gleich auf arm64 |

## Anforderungen

| ID | Status | Beleg |
|----|--------|-------|
| SAFE-01 | ERFÜLLT | siehe Kriterium 1; Profile je Kind in `sandbox/profiles.py`, seccomp (`sandbox/seccomp.py`), Landlock (`sandbox/landlock.py`), Messwerte `sandbox_seccomp=active`, `sandbox_landlock=active`, ABI 8 |
| SAFE-02 | ERFÜLLT | `intake/magic.py`, `zipcheck.py` (365 Z.), `xmlcheck.py`, `pdfcheck.py`, `imagecheck.py`, Grenzen zentral in `intake/limits.py`; Korpus-Messung |
| SAFE-03 | ERFÜLLT | `intake/sanitize.py` (446 Z.) und `workers/sanitize.py` vor `workers/soffice.py` (Runner `_sanitize` Z.581-596); Netz-Messung `lo_network_*` |
| SAFE-04 | ERFÜLLT | Korpus-Erzeuger `ci/make_corpus.py`, 34 Abweisungen in `corpus_jail`, `.github/workflows/sandbox.yml` |
| JOB-05 | ERFÜLLT | siehe Kriterium 3 |
| RES-02 | ERFÜLLT | siehe Kriterium 4; Wächter `tests/test_torch_threads_guard.py`; Vorgabe für Phase 8 (Erkennungskind muss `offline.configure()` aufrufen) in 02-SECURITY.md vermerkt |

Verwaiste Anforderungen: keine (REQUIREMENTS.md ordnet Phase 2 genau diese sechs zu).

## Fail-closed und Lückenrunde

- `runner/runner.py:425-457`: DOCX/ODT ohne seccomp oder Landlock endet vor dem Download mit `protection_missing` (L-02-02, AR-02-02 Owner-Entscheid "Nachbessern"; PDF bleibt bewusst offen, dokumentiert).
- Keine TBD/FIXME/XXX-Marker in `backend/src`, `php/lib`, `php/src`, `ci/`, `.github/workflows`.
- Sicherheit: 02-SECURITY.md, 103 Einträge, Sign-Off 16.12.2026 mit `threats_open: 0`; 14 akzeptierte Risiken sind in 02-ACCEPTED-RISKS.md je einzeln vom Owner entschieden (AR-02-10 am 16.12.2026).

## Bewusst Offenes (keine Lücke)

- OCR-Kind: Profil und Netz-/Lesewege-Messung vorhanden (`jail_reads_ocr`), die Strecke selbst ist Phase 12; Tesseract-Messung als Tor ist laut SECURITY in Lauf 49567409866 belegt.
- Echtes Erkennungskind mit `offline.configure()` und absoluten Modellpfaden: Phase 8 (ROADMAP Phase 8 Kriterium 6).
- EMF-Bilder über Deckel werden von LibreOffice still verworfen: mit AR-02-10 vom Owner angenommen, Hinweis erst mit der Prüfseiten-Phase.
- `JobController::REFUSAL_STATUS` ohne eigenen Code für `e2e_encrypted` (Rückfall 404, Grund im Körper): Beobachtung in deferred-items.md, kein Mangel am Ziel.

## Warnungen (ohne Blockerwirkung, vor Phasenabschluss nachziehen)

1. **Verwaltungsdateien uneinheitlich.** `02-SECURITY.md` Frontmatter: `status: open`, `threats_closed: 102`, Audit-Trail 102/1 offen, während Sign-Off und Approval 103/103 nennen und die Checkbox `status: verified` offen ist. Vorschlag: Frontmatter und Audit-Trail auf den Stand vom 16.12.2026 ziehen.
2. **Nachführung.** REQUIREMENTS.md (Haken und Statustabelle für JOB-05, SAFE-01 bis SAFE-04, RES-02) und ROADMAP.md (Phase-2-Zeile) stehen noch auf offen; die Hauptsitzung setzt sie beim Phasenabschluss (phase.complete).
3. **Instabiler Test.** Der Abtast-Wettlauf im Flutwächtertest (`tests/test_container_groupwatch.py:517`, Lauf 49637224913 amd64 Attempt 1 rot, Attempt 2 grün) kann CI zufällig rot färben; die Wächterlogik ist in beiden Versuchen richtig (`reason=over_limit`, 0 Reste). Vorschlag aus deferred-items.md: Gate auf die vom Wächter protokollierte Gruppengröße stützen. Für den Phasenabschluss kein Blocker, vor dem Release-Gate (Phase 15) erledigen.

## Lücken

Keine.

_Verifiziert: 2026-12-16 | Verifizierer: Claude (gsd-verifier)_
