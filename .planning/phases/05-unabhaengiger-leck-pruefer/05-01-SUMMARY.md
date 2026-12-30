---
phase: 05-unabhaengiger-leck-pruefer
plan: 01
subsystem: infra
status: complete
tags: [sandbox, jail-profile, importgrenze, LEAK-01, D-05-04]
requires:
  - backend/src/pii_redaction_backend/sandbox/profiles.py mit den acht gemessenen Profilen
  - backend/src/pii_redaction_backend/workers/child.py (python_child, run_child)
provides:
  - config.MAX_INDEX_BYTES und config.TESSDATA als einzige Quelle
  - sandbox/profiles.py ohne Import aus index/ und workers/
  - PYTHON_CHILDREN als Tabelle Kindname auf Modulpfad, mit den neun Kindern der Phase 5
  - neun Startprofile, leak_pypdf, leak_pdfminer, leak_pdfium, leak_raw, leak_render, leak_images, leak_export, leak_judge, check_request
  - pypdfium2 und pypdfium2_raw in der Sperrliste des Servers
affects:
  - 05-02, 05-06 bis 05-10, 05-11, 05-13, 05-14, 05-16, 05-17, 05-21, 05-23
tech-stack:
  added: []
  patterns:
    - "Importgrenze doppelt gehalten: geladene Module im frischen Prozess und AST-Hülle samt Importen in Funktionen, je mit Positivkontrolle"
    - "Ein Profil steht als Ganzes im Test, nicht nur einzelne Felder"
key-files:
  created: []
  modified:
    - backend/src/pii_redaction_backend/config.py
    - backend/src/pii_redaction_backend/sandbox/profiles.py
    - backend/src/pii_redaction_backend/index/store.py
    - backend/src/pii_redaction_backend/workers/index_ocr.py
    - backend/src/pii_redaction_backend/workers/child.py
    - backend/src/pii_redaction_backend/runner/runner.py
    - backend/tests/test_config.py
    - backend/tests/test_index_store.py
    - backend/tests/test_child.py
    - backend/tests/test_jail_profiles.py
    - backend/tests/test_server_boundary.py
    - backend/tests/test_jail.py
    - backend/tests/test_soffice_risks.py
    - backend/tests/test_runner.py
    - backend/tests/probes/server_imports.py
    - backend/tests/test_container_index.py
    - backend/tests/test_container_corpus_helpers.py
    - backend/tests/test_container_soffice.py
    - backend/tests/test_container_detect_memory.py
key-decisions:
  - "Die Zuordnung Kind zu Profil steht als Tabelle im Test (CHILD_PROFILE), run_child erzwingt sie nicht"
  - "pypdfium2_raw steht neben pypdfium2 in der Sperrliste, weil es ein eigenes Paket desselben Rades ist"
actuals:
  tokens: 12472
  tasks: 3
  commits: 6
plan_head_before: 32c1fac858b727bcdd2d65c79521114f7e8516c2
plan_head_after: 53892a2b35fdd204ce91c265d162b60f0662aa83
metrics:
  completed: 2026-12-30
  tasks: 3 von 3
---

# Phase 5 Plan 01: Sandbox entkoppeln, Kindtabelle und Startprofile Summary

`sandbox/profiles.py` importiert nur noch aus `config`. Ein Prüfer-Kind bekommt über die Sandbox damit weder Dokumentmodell noch PyMuPDF. Die neun Kinder der Phase 5 haben Namen, Modulpfad und je ein eigenes, geschlossenes Profil, bevor das erste gebaut wird.

## Commits

| Commit | Inhalt |
|---|---|
| bd3b98a | test: Konstanten und Importhülle, roter Stand (6 rot) |
| 7daba34 | feat: beide Konstanten in `config.py`, Profile ohne Fremdimporte |
| d95bde5 | test: Kindtabelle, roter Stand (12 rot) |
| 095f072 | feat: Kindtabelle mit vollem Modulpfad |
| 44606a3 | test: Profile und Servergrenze, roter Stand (24 rot) |
| 53892a2 | feat: neun Startprofile, Laufzeitprobe und Containertests nachgezogen |

## Was belegt ist

- **Laufzeit:** Ein frischer Prozess lädt mit `sandbox.profiles` genau das Paket selbst, `config`, `intake`, `intake.limits`, `sandbox` und `sandbox.profiles`.
- **Importzeilen:** Die Hülle über alle Importzeilen, auch die in Funktionen, nennt weder `index`, `workers`, `pymupdf` noch `fitz`. Positivkontrolle: Für `workers.index_ocr` meldet dieselbe Hülle `pymupdf`.
- **Werte:** Beide Konstanten sind unverändert. Alle acht vorhandenen Profile stehen Feld für Feld im Test; dieser Vergleich war schon vor der Änderung an der Profiltabelle grün.
- **Patchweg:** Alle fünf Größenprüfungen in `store.py` lesen den Namen, den die Tests ersetzen.
- **Server:** Er lädt aus `index/` nur noch `index` und `index.model`. `index.store` und `index.normalize` sind nicht mehr erlaubt.

### Startprofile

| Profil | Kind | Zeit | Adressraum | Datei |
|---|---|---|---|---|
| leak_pypdf | leak_extract_pypdf | 510 s | 1024 MiB | 64 MiB |
| leak_pdfminer | leak_extract_pdfminer | 510 s | 1024 MiB | 64 MiB |
| leak_pdfium | leak_extract_pdfium | 510 s | 1024 MiB | 64 MiB |
| leak_raw | leak_scan_raw | 300 s | 1024 MiB | 64 MiB |
| leak_render | leak_render | 60 s | 1024 MiB | 512 MiB |
| leak_images | leak_extract_images | 120 s | 1024 MiB | 512 MiB |
| leak_export | leak_read_export | 60 s | 512 MiB | 64 MiB |
| leak_judge | leak_judge | 510 s | 1024 MiB | 64 MiB |
| check_request | check_request | 60 s | 512 MiB | 16 MiB |

Alle neun: `connect()` gesperrt, nur die Lesepfade des Systems, kein fester Schreibpfad, kein Socket. Es sind die Werte des Plans, kein vorhandenes Profil ist weiter offen als vorher.

## Gegenproben

20 absichtliche Fehler, jeder einzeln eingesetzt und danach zurückgenommen. Jeder machte mindestens einen Test rot.

| Bereich | Eingesetzte Fehler |
|---|---|
| Importgrenze | `index.store` wieder in den Profilen; OCR-Kind nur in einer Funktion importiert (nur die AST-Hülle schlägt an) |
| Konstanten | `MAX_INDEX_BYTES` verdoppelt; `TESSDATA` geändert; eine Prüfung liest `config.MAX_INDEX_BYTES` |
| Kindtabelle | alter Name auf anderen Pfad; unbekannter Name geht durch; Prüfer-Kind unter `workers/` |
| Profile | `leak_pdfium` ohne Netzsperre; zusätzlicher Lesepfad; Socket erlaubt; doppelter Adressraum; Vermerk Startwert fehlt; gemessenes Profil `index` geändert; Kind ohne Profil |
| Server | `index.store` wieder geladen; `pypdfium2` fehlt im Tor; `pypdfium2` fehlt in der Laufzeitprobe; der echte Runner importiert `pypdfium2` in einer Funktion |
| Containerliste | `CONNECT_REFUSED` ohne die neuen Profile |

## Gates

| Gate | Ergebnis |
|---|---|
| ganze Einheitsmenge, `-m "not container"`, Stand 53892a2 | 5927 bestanden, 73 übersprungen, 355 abgewählt, Exit 0, 11:41 Minuten |
| Sammlung der Containertests | 355 Fälle, kein Fehler (vorher 301) |
| ruff check und ruff format | Exit 0 |
| pyright, `PYRIGHT_PYTHON_FORCE_VERSION=latest` | 0 Fehler, 0 Warnungen |
| vulture | Exit 0 |

`test_positive_control_three_conversions_really_run_at_once` war im Gesamtlauf grün.

## Was ungemessen blieb

- **Kein Containertest ist gelaufen.** Dass der Kernel die neuen Profile durchsetzt (rlimits, Landlock, seccomp), ist damit nicht belegt. Gehalten ist hier nur, was das Jail an den Kernel übergibt.
- 54 neue Containerfälle entstehen von selbst, weil sechs Tests über alle Profile laufen. Dazu kommt der Socket-Test in `test_container_soffice.py`, der jetzt alle 17 Profile prüft.
- **Kein Startwert ist an seinem Kind gemessen.** Das geschieht in 05-16.
- Tests, die Linux brauchen, sind hier übersprungen und laufen in CI.

Nachlauf in CI, nach einem Push mit Freigabe des Owners: `gh workflow run sandbox.yml --ref <Branch>` (amd64 und arm64).

Nachlauf lokal, wenn der Container `sbx` wie in `sandbox.yml` (Schritte bis "Run the container tests") gestartet ist und die `CANARY_*`-Werte gesetzt sind:

```bash
docker exec -e PII_IN_CONTAINER=1 -e PII_CANARY_SECRET="${CANARY_SECRET}" \
  -e PII_CANARY_HP="${CANARY_HP}" -e PII_CANARY_KEY="${CANARY_KEY}" \
  -e PII_MODELS=/models -e PII_CORPUS=/corpus -e PII_INDEX_FIXTURES=/index-fixtures \
  -e PII_ZOO=/zoo -e PII_CI=/ci -e PII_REAL_DIAG=/real-diag \
  -e PII_REAL_CORPUS=/real-corpus -e PII_REAL_DERIVED=/real-derived \
  sbx /app/.venv/bin/python -m pytest -q -rs -p no:cacheprovider -k "not memflood" -m container \
  /app/tests/test_jail_container.py /app/tests/test_container_ar_risks.py \
  /app/tests/test_container_signals.py /app/tests/test_container_raw_socket.py \
  /app/tests/test_container_groupwatch.py /app/tests/test_container_detect_memory.py \
  /app/tests/test_container_soffice.py /app/tests/test_container_index.py
```

## Folgen für spätere Pläne

- **05-02:** Beim Einbau prüfen, welche obersten Pakete das Rad von pypdfium2 wirklich mitbringt. Gesperrt sind `pypdfium2` und `pypdfium2_raw`; kommt ein weiteres dazu, gehört es in drei Listen: `test_server_boundary.py`, `probes/server_imports.py` und `_PARSERS` in `test_runner.py`. Danach geht auch eine echte Positivkontrolle der Laufzeitprobe mit pypdfium2.
- **05-06:** `import_closure` in `test_config.py` ist auf die Sandbox zugeschnitten und folgt keinen dynamischen Importen (`import_module`). Die Grenze von `leakcheck/` braucht beides.
- **05-06, 05-13:** `workers.child` bleibt als Nachbar von `leakcheck/` tragbar. Nachgemessen: Seine Importhülle nennt nur `config`, `intake.limits`, `resources.hardware`, `sandbox` und sich selbst, kein `pymupdf`, `fitz` oder `lxml`. Die Kindtabelle führt Pfade nur als Text und zieht nichts nach.
- **05-13, 05-14:** `run_child` nimmt das Profil als eigenes Argument, ein falsches Paar fiele im Produkt nicht auf. Der Runner sollte sich an `CHILD_PROFILE` in `test_jail_profiles.py` halten und das je Aufruf testen. `memory_guard.NEED` hat für die neuen Kinder noch keinen Eintrag.
- **05-16:** Sechs Containertests laufen je Profil, also 17 statt 8 Mal. Die Zeitgrenze des Auftrags liegt bei 150 Minuten, die Mehrzeit ist ungemessen. In `profile_works` stehen die neun Kinder als `ladder-05-16`; sobald ein Kind gebaut ist, gehört dort seine echte Arbeit hin.
- **05-17:** Beim Setzen der Owner-Werte wandert ein Profil im Test von `START_VALUES` nach `MEASURED`, der Vermerk Startwert entfällt.
- **Jobnummern:** `test_jail_container.py` belegt je Profil eine Nummer ab 990210, ab 990230 ist belegt. Platz ist für 20 Profile, 17 sind vergeben.

## Deviations from Plan

**1. [Rule 3 - Blockierend] Vier weitere Testdateien und eine Probe angefasst**
- **Grund:** `test_jail.py`, `test_soffice_risks.py` und `test_container_soffice.py` führen eigene Listen aller Profile und wären rot geworden, die letzte erst im Container. `probes/server_imports.py` hat eine eigene Parserliste, ohne die das Laufzeittor pypdfium2 nicht sähe.
- **Fix:** Listen ergänzt; ein neuer Test vergleicht beide Parserlisten. In `test_container_detect_memory.py` nur Kommentare berichtigt.
- **Commits:** 44606a3, 53892a2

**2. [Rule 2 - Sicherheit] `pypdfium2_raw` zusätzlich gesperrt, auch im Runner-Test**
- **Grund:** Die Bindung ist ein eigenes oberstes Paket. Wer sie direkt importiert, käme an einer Sperre nur für `pypdfium2` vorbei. `_PARSERS` in `test_runner.py` führt dieselbe Liste ein drittes Mal.
- **Commit:** 44606a3

**3. Mehr geprüft als verlangt**
- Die AST-Hülle bis `pymupdf` steht im Plan nur als Zusage, hier hat sie einen eigenen Test. Die Startprofile sind als ganze Profile festgehalten, sonst fiele ein zusätzlicher Lesepfad nicht auf.

**Kein eigener roter Lauf:** Die engere Liste `ALLOWED_LOADED` war beim Schreiben schon grün, weil Aufgabe 1 den Grund beseitigt hatte. Belegt ist sie durch die Gegenprobe "`index.store` wieder geladen".

## Threat Surface

T-05-01, T-05-02, T-05-03 und T-05-63 sind auf Testebene geschlossen, siehe Gegenproben. Für T-05-63 fehlt der Nachweis im Kernel (Containerlauf). Keine neue Oberfläche außerhalb des Bedrohungsmodells.

## Known Stubs

Die neun neuen Einträge in `PYTHON_CHILDREN` zeigen auf Module, die es noch nicht gibt. Das ist im Plan so vorgesehen, sie entstehen in den späteren Plänen der Phase. Niemand ruft sie heute auf.

## Self-Check: PASSED
