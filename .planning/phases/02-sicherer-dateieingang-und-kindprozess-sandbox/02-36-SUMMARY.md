---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 36
status: checkpoint
status_detail: "Checkpoint Task 2 wartet auf Owner (Push-Entscheid docker.yml-Lauf). Task 1 lokal grün und committet (ea804d7 RED, ee49a67 GREEN), nicht gepusht; Task 3 nicht begonnen"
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
affects: [.github/workflows/docker.yml, backend/tests/test_dockerfile.py]
tech-stack:
  added: []
  patterns:
    [
      Ausdruck für Veröffentlichungs-Refs einmal als PUBLISH_REFS im Gate und wörtlich im Workflow,
      bedingter Action-Eingang per cond && format(...) || '' (leerer cache-to heißt kein Export),
      Messwert statt Annahme bei LO-LAYER: fehlt der Bau-Eintrag, lautet der Wert unbekannt,
    ]
key-files:
  created: []
  modified:
    - .github/workflows/docker.yml
    - backend/tests/test_dockerfile.py
decisions:
  - "LO-LAYER liest den Bau-Eintrag des Push-Schritts über buildx.build.ref aus steps.push.outputs.metadata und docker buildx history logs; buildx schreibt dieses Log auf stderr, deshalb 2>&1 (lokal gemessen, mit 2>/dev/null war der Wert immer unbekannt)"
  - "Die Gate-Regel für cache-to verlangt den Ausdruck (PUBLISH_REFS) && an jeder cache-to-Zeile; fehlt cache-to ganz, ist das kein Befund (dann wird auch nichts geschrieben)"
  - "RUNNING-IMAGE und LO-LAYER sind Pflichtzeilen im Gate (GATE_NEEDS), aber im Workflow selbst keine Abbruchbedingung"
metrics:
  duration: "ca. 45 min (nur Task 1)"
  completed: "2026-12-15 (Task 1)"
  tasks_done: 1
  tasks_total: 3
  files_modified: 2
---

# Phase 2 Plan 36: docker.yml-Torlauf auf dem Phasenzweig vorbereitet (Checkpoint Task 2)

Ein Start von docker.yml per workflow_dispatch auf phase-02 baut, schiebt einen Digest je Architektur und läuft ci/soffice_gate.py darin, setzt aber kein Tag und schreibt den gemeinsamen Bau-Zwischenspeicher nicht mehr; der Smoke-Schritt nennt dazu den Bildbezug des laufenden Containers (RUNNING-IMAGE) und ob die LibreOffice-Schicht aus dem Zwischenspeicher kam (LO-LAYER).

## Status

**Checkpoint Task 2 wartet auf Owner (Push-Entscheid docker.yml-Lauf).** Task 1 ist lokal grün und committet, nichts ist gepusht. Task 2 (Freigabe) und Task 3 (Lauf, Auswertung, Messwert `gap_l_02_14`) sind nicht begonnen. ROADMAP bleibt ohne Haken, bis Task 3 belegt ist.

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

## Checkpoint Task 2: Vorlage für den Owner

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

Sonst wie geplant. Die Plan-Zeile `--ref phase-02` passt zum Remote-Zweig `origin/phase-02`; lokal heißt der Arbeitszweig `main`.

## Known Stubs

Keine.

## Threat Flags

Keine neue Fläche außerhalb des Bedrohungsmodells. T-02-96 und T-02-104 sind mit Task 1 umgesetzt (Bedingung plus Gate plus Selbsttest); T-02-51 und T-02-107 brauchen den Lauf aus Task 3.

## Self-Check: PASSED

- FOUND: .github/workflows/docker.yml, backend/tests/test_dockerfile.py
- FOUND: ea804d7, ee49a67
- Keine Datei von Plan 02-39 berührt (ci/playwright/*, backend/tests/test_playwright_contract.py unverändert)
