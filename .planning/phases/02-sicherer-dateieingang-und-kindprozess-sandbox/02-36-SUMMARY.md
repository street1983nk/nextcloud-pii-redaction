---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 36
status: complete
status_detail: "Alle drei Tasks erledigt. Owner-Entscheid dispatch e48e92f; Lauf 49567409866 auf phase-02 grün, SOFFICE-GATE und OCR-GATE am gepushten Digest beider Architekturen, merge-Job übersprungen, kein Cache-Export. Fix ecb5a30 und Doku-Commits lokal, nicht gepusht"
subsystem: ci-docker, test-infrastructure
tags: [gap-closure, L-02-14, AR-02-14, T-02-51, T-02-96, T-02-104, T-02-107, SAFE-03, SAFE-04]
requires: [02-16, 02-24, 02-35]
provides:
  [
    merge-Job von docker.yml nur auf main und Release-Tags (Zweiglauf setzt kein Tag),
    cache-to nur auf main und Release-Tags, cache-from für jeden Lauf,
    Smoke-Zeile RUNNING-IMAGE (Bildbezug des laufenden Containers plus RepoDigests),
    Smoke-Zeile LO-LAYER cached=ja|nein|unbekannt aus dem Bau-Eintrag (buildx history logs),
    smoke_gate_findings mit vier neuen Regeln und je einem Selbsttest,
  ]
affects: [.github/workflows/docker.yml, backend/tests/test_dockerfile.py, 02-MEASUREMENTS.json, raw/02-36-soffice-gate.log]
tech-stack:
  added: []
  patterns:
    [
      Ausdruck für Veröffentlichungs-Refs einmal als PUBLISH_REFS im Gate und wörtlich im Workflow,
      bedingter Action-Eingang per cond && format(...) || '' (leerer cache-to heißt kein Export),
      Messwert statt Annahme bei LO-LAYER: fehlt der Bau-Eintrag, lautet der Wert unbekannt,
    ]
key-files:
  created:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-36-soffice-gate.log
  modified:
    - .github/workflows/docker.yml
    - backend/tests/test_dockerfile.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-MEASUREMENTS.json
decisions:
  - "LO-LAYER liest den Bau-Eintrag des Push-Schritts über buildx.build.ref aus steps.push.outputs.metadata und docker buildx history logs; buildx schreibt dieses Log auf stderr, deshalb 2>&1 (lokal gemessen, mit 2>/dev/null war der Wert immer unbekannt)"
  - "Die Gate-Regel für cache-to verlangt den Ausdruck (PUBLISH_REFS) && an jeder cache-to-Zeile; fehlt cache-to ganz, ist das kein Befund (dann wird auch nichts geschrieben)"
  - "RUNNING-IMAGE und LO-LAYER sind Pflichtzeilen im Gate (GATE_NEEDS), aber im Workflow selbst keine Abbruchbedingung"
  - "Owner 15.12.2026: dispatch e48e92f; Push durch die Hauptsitzung, Zustimmung zu zwei ungetaggten Digests und zur Lesenutzung des Bau-Zwischenspeichers"
  - "lo_layer_cached für Lauf 49567409866 aus dem Bau-Log desselben Jobs (Schicht #22 DONE, 128 Paketabrufe), weil die Smoke-Zeile wegen aufgefüllter Schrittnummer unbekannt meldete; Muster in ecb5a30 korrigiert"
metrics:
  duration: "ca. 45 min Task 1, ca. 40 min Task 3 (Lauf 3,5 min)"
  completed: "2026-12-15"
  tasks_done: 3
  tasks_total: 3
  files_modified: 4
---

# Phase 2 Plan 36: docker.yml-Torlauf am gepushten Digest auf dem Phasenzweig belegt (L-02-14)

Ein Start von docker.yml per workflow_dispatch auf phase-02 baut, schiebt einen Digest je Architektur und läuft ci/soffice_gate.py darin, setzt aber kein Tag und schreibt den gemeinsamen Bau-Zwischenspeicher nicht mehr; der Smoke-Schritt nennt dazu den Bildbezug des laufenden Containers (RUNNING-IMAGE) und ob die LibreOffice-Schicht aus dem Zwischenspeicher kam (LO-LAYER).

## Status

**Complete.** Task 2: Owner-Entscheid "dispatch e48e92f" (15.12.2026), Push durch die Hauptsitzung. Task 3: Lauf 49567409866 grün, Messwert `gap_l_02_14` und Protokoll `raw/02-36-soffice-gate.log` geschrieben. Der Fix ecb5a30 und die Doku-Commits dieses Abschnitts liegen lokal und sind nicht gepusht.

## Task 3: Ergebnis des Torlaufs

Lauf [49567409866](https://github.com/street1983nk/nextcloud-pii-redaction/actions/runs/49567409866), `workflow_dispatch` auf `phase-02`, SHA e48e92f6. Vorab live geprüft: Standardzweig `main`, dort docker.yml mit `workflow_dispatch` (Zeile 22); auf phase-02 die beiden Bedingungen aus Task 1.

| | amd64 (Job 152623333821) | arm64 (Job 152623334156) |
|---|---|---|
| Bau-Job | success | success |
| geschobener Digest | sha256:530b79cb...a1bed | sha256:e0b72755...f2aca |
| RepoDigests des laufenden Containers | derselbe | derselbe |
| digest_match | ja | ja |
| LO-PACKAGE | 4:26.8.3.1-0+deb13u1 | 4:26.8.3.1-0+deb13u1 |
| LibreOffice-Schicht | neu gebaut (#22 DONE 19.9s, 128 Abrufe aus trixie-security) | neu gebaut (#22 DONE 19.5s) |
| SOFFICE-GATE | pdf=ja marker=ja rest=0 ms=482 reason=ok | pdf=ja marker=ja rest=0 ms=509 reason=ok |
| OCR-GATE (Nebengewinn aus 02-35) | text=ja marker=ja ms=275 tesseract5.5.0 | text=ja marker=ja ms=306 tesseract5.5.0 |
| Smoke | heartbeat ok, 401, uid 10001, healthy, root:444 | gleich |

merge-Job: skipped. Negativ-greps über das ganze Log (5661 Zeilen): `imagetools create` 0, `exporting cache` 0, `gate_status=[1-9]` 0, `SOFFICE-GATE pdf=` 2.

**Versionsvergleich:** STACK.md nennt 4:25.2.3-2+deb13u8, ein Container vom 29.11.2026 meldete u12, dieser Lauf 4:26.8.3.1-0+deb13u1, ebenfalls aus trixie-security. Das ist ein Wechsel der Hauptversion von 25.2 auf 26.8 im Sicherheitsarchiv, kein bloßer Sicherheitsstand. Das Produkttor (Wandlung im Jail mit Profilvorlage) besteht damit auf beiden Architekturen. Die STACK.md-Zeile ("Backport 26.8.2 nicht nehmen") ist dadurch überholt, weil 26.8 jetzt über trixie-security kommt. Dieser Plan fasst STACK.md nicht an; das ist eine Owner-Frage.

**lo_layer_cached = nein:** die Smoke-Zeile `LO-LAYER` meldete `unbekannt`. Ursache: BuildKit füllt die Schrittnummer bei 13 Schritten auf (`[runtime  3/13]`, zwei Leerzeichen). Der Wert für diesen Lauf stammt deshalb aus dem Bau-Log desselben Jobs: die Schicht lud die Pakete neu und endete mit DONE. Eine Wiederholung ohne Zwischenspeicher ist nicht nötig.

### Befund für AR-02-14 (in der Form des AR-Abschnitts, 02-ACCEPTED-RISKS.md nicht geändert)

- **Was jetzt belegt ist:** das Produkttor `ci/soffice_gate.py` lief am 15.12.2026 in Lauf 49567409866 an genau dem Digest, den der Lauf geschoben hat, je Architektur; der Abgleich hängt an den RepoDigests des Bildes, aus dem der laufende Container kommt. SOFFICE-GATE und OCR-GATE grün mit LibreOffice 4:26.8.3.1-0+deb13u1 aus einem Neubau der Schicht.
- **Was der Lauf nicht verändert hat:** kein Tag (merge-Job skipped, `imagetools create` 0), kein Export in `:buildcache-<arch>` (`exporting cache` 0). Zwei ungetaggte Digests bleiben in ghcr.io (vom Owner freigegeben).
- **Was offen bleibt:** LibreOffice bleibt ungepinnt und wandert weiter; die nächste Absicherung ist jeder Lauf auf main, bei Release-Tags und im Monatslauf. Der letzte main-Lauf (49232648388, 14.12.) scheiterte auf arm64 an einem vorübergehenden Registry-Fehler beim uv-Basisbild; main hat seitdem kein frisches `:dev`.

## Erledigte Aufgaben

| Task | Name | Commit | Dateien |
|------|------|--------|---------|
| 1 (RED) | Gate verlangt Tags und Zwischenspeicher nur auf main und Release-Tags, RUNNING-IMAGE und LO-LAYER | ea804d7 | backend/tests/test_dockerfile.py |
| 1 (GREEN) | docker.yml mit beiden Bedingungen und beiden Belegzeilen | ee49a67 | .github/workflows/docker.yml, backend/tests/test_dockerfile.py (ruff format) |

### Was Task 1 geändert hat

- `merge`-Job: `if: github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/v')`, `needs: build` bleibt.
- Bau-Schritt: `cache-to: ${{ (<gleiche Bedingung>) && format('type=registry,ref={0}:buildcache-{1},mode=max', env.IMAGE, matrix.arch) || '' }}`; `cache-from` unverändert.
- Smoke-Schritt: `METADATA: ${{ steps.push.outputs.metadata }}` als Umgebung, danach die Zeilen `RUNNING-IMAGE id=<docker inspect .Image smoke> digests=<RepoDigests des Bildes>` und `LO-LAYER cached=<ja|nein|unbekannt>`. Beide stehen vor `docker rm -f smoke`; die bestehenden Tests am Ende (inklusive `test "${gate_status}" = "0"`) sind unverändert.
- Kopfkommentar: ein Start per workflow_dispatch auf einem Zweig belegt das Tor ohne Tag und ohne Schreiben des Zwischenspeichers (L-02-14).
- `smoke_gate_findings`: neue Befunde "the merge job tags on any ref", "the build writes the shared build cache on any ref" sowie zwei neue Pflichtzeilen in `GATE_NEEDS`. `test_the_gate_rule_fires` hat je Regel einen Fall, darunter der alte, unbedingte `cache-to` als Rückfall.

## Verifikation (lokal)

| Prüfung | Ergebnis |
|---------|----------|
| RED: `pytest tests/test_dockerfile.py -k "gate or tagged"` vor der Umsetzung | 2 failed (beide Tor-Tests), wie erwartet |
| `uv run pytest -q -m "not container" tests/test_dockerfile.py tests/test_workflows.py tests/test_workflow_pins.py` | 95 passed |
| dazu `test_ci_soffice_gate.py`, `test_lockstep_versions.py` (lesen ebenfalls docker.yml) | 125 passed zusammen |
| `ruff check --no-cache .` und `ruff format --check .` in backend | grün, 158 Dateien formatiert |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest pyright tests/test_dockerfile.py` | 0 errors, 0 warnings |
| `vulture` (Konfiguration aus pyproject.toml) | Exit 0, keine Funde |
| `actionlint` (rhysd/actionlint, mit shellcheck) auf docker.yml | Exit 0 |
| `grep -c "refs/heads/main" docker.yml` | 2 |
| `grep -c "needs: build"` / `grep -c "cache-from"` | 1 / 1 |
| Gedankenstriche U+2013/U+2014 in beiden Dateien | keine |

**Gegenprobe der LO-LAYER-Auswertung an einem echten Bau, unabhängig vom Gate:** der Ausschnitt wurde per sed wörtlich aus docker.yml gezogen und mit `bash -eo pipefail` (wie GitHub Actions) gegen echte `docker buildx build --metadata-file`-Läufe eines kleinen Dockerfiles mit Stufe `runtime` und einer RUN-Zeile mit `libreoffice-writer-nogui` ausgeführt:

- Bau mit `--no-cache`: `LO-LAYER cached=nein`
- gleicher Bau erneut: `LO-LAYER cached=ja`
- leere Metadaten: `unbekannt`; unbekannter Bau-Eintrag: `unbekannt`; Bau ohne LibreOffice-Zeile: `unbekannt`

Der erste Versuch ergab in beiden Läufen `unbekannt`: `docker buildx history logs` schreibt das Log auf stderr. Ursache gemessen, Umleitung auf `2>&1` umgestellt, danach die fünf Fälle oben.

**Gegenprobe RUNNING-IMAGE** an einem lokalen Container aus `alpine@sha256:bc21...`: die Zeile nennt Bildbezug und RepoDigests, der geschobene Digest steht in RepoDigests. Hinweis für Task 3: auf Docker Desktop (containerd-Bildspeicher) ist `.Image` der Manifest-Digest; auf dem GitHub-Runner mit klassischem Bildspeicher ist `.Image` die Konfigurations-ID und weicht ab. Der Abgleich gegen den geschobenen Digest läuft dann über die RepoDigests in derselben Zeile.

## Checkpoint Task 2: Vorlage für den Owner (erledigt: "dispatch e48e92f", 15.12.2026)

**Entscheid:** Darf HEAD `ee49a67` (nach dem Doku-Commit dieses SUMMARY der dann aktuelle HEAD, SHA nennt die Hauptsitzung) nach `origin/phase-02` gepusht und `gh workflow run docker.yml --ref phase-02` gestartet werden?

Stand: lokales `main` steht 2 Code-Commits (plus Doku-Commit) vor `origin/phase-02` (0da126a), dahinter 0.

Folgen eines Laufs:
- je Architektur ein Digest in ghcr.io ohne Tag (merge-Job wird übersprungen); diese zwei Digests bleiben in der Registry
- der Lauf liest `:buildcache-amd64` und `:buildcache-arm64`, schreibt sie nicht (ohne Task 1 hätte der Zweiglauf den Zwischenspeicher von main überschrieben)
- das Tor läuft echt: Digest wird geschoben, per Digest zurückgeholt, Container daraus gestartet, `ci/soffice_gate.py` hineinkopiert, sein Ausgangsstatus beendet den Job; `RUNNING-IMAGE` erlaubt den Abgleich am laufenden Container statt am tautologischen pull
- `LO-PACKAGE` nennt die eingebaute LibreOffice-Version; ist `LO-LAYER cached=ja`, ist das der Stand aus dem Zwischenspeicher, und der Owner bekommt in Task 3 die Wiederholung ohne Zwischenspeicher vorgelegt (Zeitdeckel 20 Minuten je Bau-Job)
- ein Push auf phase-02 startet zusätzlich die Push-Workflows des Zweigs (unter anderem sandbox.yml und security.yml), wie bei jedem Push

Voraussetzung, lokal vorgeprüft: `docker.yml` mit `workflow_dispatch` liegt auf dem lokal bekannten `origin/main` (63cf90b, Stand 14.12.). Task 3 muss das vor dem Start live per `gh api` prüfen.

Rücksicht auf den laufenden 02-39-Lauf: ein Push auf phase-02 während des deploy-harp-Laufs von 02-39 ändert dessen Lauf nicht, startet aber neue Läufe derselben Workflows; der Zeitpunkt liegt beim Owner.

Optionen: `dispatch <SHA>` (Push und Start), `merge abwarten` (Beleg erst auf main), `warten`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] LO-LAYER las das Bau-Log nicht, weil buildx es auf stderr schreibt**
- **Found during:** Task 1, lokale Gegenprobe
- **Issue:** mit `2>/dev/null` war `build_log` leer, der Wert immer `unbekannt`, auch bei echtem Treffer
- **Fix:** `2>&1`; ein Fehlertext landet dann im Log, trifft aber das Muster der RUN-Zeile nicht und ergibt weiter `unbekannt` (Negativkontrolle mit unbekanntem Bau-Eintrag belegt)
- **Files modified:** .github/workflows/docker.yml
- **Commit:** ee49a67 (vor dem Commit behoben)

**2. [Rule 3 - Blocking] ruff format** formatierte eine neue Zusicherung in `test_dockerfile.py` auf eine Zeile; im GREEN-Commit enthalten.

**3. [Rule 1 - Bug] LO-LAYER verfehlte die LibreOffice-Schicht bei aufgefüllter Schrittnummer**
- **Found during:** Task 3, Auswertung von Lauf 49567409866
- **Issue:** das Muster `runtime [0-9]+/` verlangte ein Leerzeichen, BuildKit schreibt bei 13 Schritten `[runtime  3/13]`; beide Architekturen meldeten `unbekannt`. Die lokale Gegenprobe aus Task 1 hatte nur 4 Schritte und konnte das nicht zeigen
- **Fix:** `runtime +[0-9]+/`; Regressionstest `test_the_lo_layer_pattern_finds_padded_step_numbers` gegen die echte Zeile aus dem Lauf, mit Gegenprobe, dass das alte Muster sie verfehlt. Lokal an einem Bau mit 13 Schritten: altes Muster unbekannt/unbekannt, neues nein beim Neubau und ja beim Wiederholungsbau. Wirksam ab dem nächsten Push
- **Files modified:** .github/workflows/docker.yml, backend/tests/test_dockerfile.py
- **Commit:** ecb5a30

Sonst wie geplant. Die Plan-Zeile `--ref phase-02` passt zum Remote-Zweig `origin/phase-02`; lokal heißt der Arbeitszweig `main`.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Bedrohungsmodells. T-02-96 und T-02-104: Bedingung, Gate und Selbsttest, im Lauf durch merge-Job skipped und `exporting cache` 0 belegt. T-02-51: Lauf 49567409866 mit Digest-Abgleich am laufenden Container. T-02-107: gemessen, die Schicht war nicht aus dem Zwischenspeicher.

## Self-Check: PASSED

- FOUND: .github/workflows/docker.yml, backend/tests/test_dockerfile.py, raw/02-36-soffice-gate.log, 02-MEASUREMENTS.json (gap_l_02_14, 12 Altschlüssel unverändert)
- FOUND: ea804d7, ee49a67, ecb5a30, f95fc54
- Keine Datei von Plan 02-39 berührt (ci/playwright/*, backend/tests/test_playwright_contract.py unverändert)
