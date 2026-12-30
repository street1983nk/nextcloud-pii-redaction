---
phase: 05-unabhaengiger-leck-pruefer
plan: 02
subsystem: infra
status: complete
tags: [dependencies, uv-lock, pypdfium2, pdfium, importgrenze, LEAK-01, LEAK-02, D-05-04, D-05-08, D-05-13]
requires:
  - Owner-Freigaben D-05-04, D-05-08, D-05-13 und 04-01
  - Sperrlisten der Servergrenze aus 05-01
provides:
  - pypdf 7.2.0, pdfminer.six 20260107, pypdfium2 5.15.2 und rapidfuzz 3.14.6 als Laufzeitpakete
  - uv.lock mit geprüftem sha256 je Rad von pypdfium2
  - Importregel, Prüferpakete nur unter leakcheck/, mitgezogene Pakete nirgends
  - 05-PACKAGES.md als Paket-Nachweis der Phase 5
affects:
  - 05-06, 05-12, 05-16, 05-17, 05-20, 05-21
tech-stack:
  added: [pypdfium2 5.15.2]
  patterns:
    - "Oberste Pakete eines Rades werden aus der Installation gelesen, nicht aus dem Namen geschlossen"
    - "sha256 der ausgelieferten Räder steht zusätzlich im Test, ein neu geschriebenes Lock mit anderem Hash wird rot"
key-files:
  created:
    - .planning/phases/05-unabhaengiger-leck-pruefer/05-PACKAGES.md
  modified:
    - backend/pyproject.toml
    - backend/uv.lock
    - backend/tests/test_dependencies.py
    - backend/tests/test_server_boundary.py
    - backend/tests/probes/server_imports.py
    - backend/tests/test_runner.py
    - backend/tests/test_container_bombs.py
    - .github/workflows/security.yml
    - ci/zoo/build_ci.py
    - ci/zoo/build_mrc.py
key-decisions:
  - "Die Prüferpakete sind nur im Ordner leakcheck/ direkt unter dem Produktpaket erlaubt, ein gleichnamiger Ordner tiefer zählt nicht"
  - "Die beiden geprüften Rad-Hashes stehen wörtlich im Test"
  - "_PARSERS in test_runner.py leitet sich aus der Liste der Servergrenze ab"
actuals:
  tokens: 13500
  tasks: 2
  commits: 3
plan_head_before: 7f8fea792f5c5ba3c155745f8f83240a691825d9
plan_head_after: 31f67743046354f17bf29cbde9c933389ad68bec
metrics:
  completed: 2026-12-31
  tasks: 2 von 2
---

# Phase 5 Plan 02: Prüferpakete Summary

pypdfium2 5.15.2 ist geprüft, gepinnt und je Rad mit sha256 gesperrt. pypdf, pdfminer.six und rapidfuzz sind aus der dev-Gruppe in die Laufzeit gezogen. Alle vier darf nur `leakcheck/` importieren, `cryptography` und seine Begleiter niemand.

## Commits

| Commit | Inhalt |
|---|---|
| a0244e7 | docs: 05-PACKAGES.md nach Prüfung an Registry, OSV und Rad |
| 73541e4 | test: neue Regeln, roter Stand (10 rot, 57 grün) |
| 31f6774 | feat: Pins, Lock, Sperrlisten, gemessene PDFIUM_INFO |

## Was geprüft ist

- **Fassung und Lizenz:** 5.15.2 vom 09.11.2026, BSD-3-Clause und Apache-2.0, nicht zurückgezogen. Keine Abweichung von D-05-08.
- **Räder:** x86_64 und aarch64 selbst heruntergeladen, Größe und sha256 stimmen mit der Registry überein.
- **OSV:** keine Meldung für die vier Pakete und die vier mitgezogenen. Positivkontrolle an zwei alten Fassungen: 4 und 20 Einträge.
- **PDFIUM_INFO, gemessen:** `159.0.8149.0@sourcebuild-toolchained`, dieselbe Fassung wie in D-05-04. Gemessen unter Windows; beide Linux-Räder nennen in `version.json` dasselbe.
- **Lock:** neu ist nur pypdfium2 (22 Räder, ein Quellpaket, alle 23 Hashes wie in der Registry). Sonst ändert sich nur der eigene Projekteintrag. 114 Pakete vorher, 115 nachher, `exclude-newer` unverändert.

## Gegenproben

30 Fälle an einer Kopie des Baums, alle wie erwartet: 28 eingesetzte Fehler wurden rot, zwei Kontrollen blieben grün (unveränderter Stand; alle vier Pakete unter `leakcheck/`).

| Bereich | Eingesetzte Fehler |
|---|---|
| pyproject | andere Fassung; pypdf zusätzlich in dev, gepinnt und als offener Bereich; cryptography in der Laufzeit; cryptography fehlt in dev |
| Lock | altes Lock; rapidfuzz nur in dev gesperrt; Rad ohne sha256; Rad mit anderem sha256; Rad fehlt |
| Zeitgrenze | in beiden Dateien verschoben; Ausnahme je Paket |
| Produktimporte | `pypdfium2_raw` in einer Funktion; rapidfuzz über `import_module`; cryptography und cffi im Prüfer; `pypdfium2_cfg` und `pypdfium2_cli` im Runner |
| Listen | `pypdfium2_cli` fehlt in der Tabelle; `pypdfium2_cfg` fehlt in Tor und Probe; `pypdfium2_cli` fehlt nur in der Probe |
| Regeln abgeschwächt | leakcheck irgendwo im Pfad; Prüfer darf cryptography; Aufrufe ungesehen; fehlender Hash geht durch; jeder sha256 genügt; musl-Rad zählt mit; Rest in dev ungesehen |

## Gates

Stand 31f6774.

| Gate | Ergebnis |
|---|---|
| Einheitsmenge, `-m "not container"` | 7014 gesammelt, 7014 gelaufen, je Datei gleich: 6941 bestanden, 73 übersprungen, 0 rot |
| Aufteilung | 16 Teile nach Testdateien, zwei gleichzeitig, jeder Teil Exit 0 |
| ruff check und format, Backend, ci, scripts | Exit 0 |
| pyright, `PYRIGHT_PYTHON_FORCE_VERSION=latest` | 0 Fehler, 0 Warnungen |
| vulture | Exit 0 |
| `uv lock --check` | Exit 0 |

## Was ungemessen blieb

- Kein Abbild ist gebaut, kein Containertest gelaufen. Dass die Linux-Räder im Abbild laden, ist damit nicht belegt, ebenso wenig die neue Größe des Abbilds.
- Der Herkunftsnachweis von PyPI ist gelesen, seine Signatur nicht nachgerechnet.

## Folgen für spätere Pläne

- **05-06, 05-20, 05-21, Erlaubnisliste je Kind:** Der Plan 05-06 erlaubt `pypdf`, `pdfminer`, `cryptography`, `cffi`, `charset_normalizer`, `pypdfium2` und `rapidfuzz`, und `PIL` ausdrücklich nicht. Gemessen laden die Pakete beim Import mehr (Windows, frischer Prozess). Mit der heutigen Liste gälten die Kinder für pypdf, pdfminer und PDFium als failed:

| Import | geladene Fremdnamen |
|---|---|
| `pypdf` | `pypdf`, `PIL`, `cryptography`, `_cffi_backend`, `_openssl` |
| `pdfminer.high_level` | `pdfminer`, `charset_normalizer`, `cryptography`, `_cffi_backend`, `_openssl`, `_cython_3_3_0`, `cython_runtime` |
| `pypdfium2` | `pypdfium2`, `pypdfium2_cfg`, `pypdfium2_raw` |
| `rapidfuzz.fuzz` | `rapidfuzz`, `_cython_3_3_0`, `cython_runtime` |

  `PIL` kommt über pypdf in das Kind, sobald Pillow installiert ist, und das ist es über pikepdf. 05-06 muss entscheiden, ob es dort erlaubt oder am Laden gehindert wird. Unter Linux nachmessen.
- **05-06, 05-09:** `import pypdfium2` lädt weder numpy noch PIL. Der Bildweg ohne beide ist damit möglich.
- **05-12, 05-21:** `PDFIUM_INFO` ist ein Objekt. In den Prüfsatz gehört `str(PDFIUM_INFO)`, darin steht auch die Herkunft.
- **05-16:** Der erste Abbildbau sollte `import pypdfium2` und die gelesene Fassung auf amd64 und arm64 zeigen. Das Abbild bringt jetzt auch den Befehl `pypdfium2` mit.
- **05-17:** Dem Owner die Berichtigung zur Herkunft nennen (unten, Punkt 1).
- **Offen, nicht Teil dieses Plans:** Das Rad von PyMuPDF bringt auch `pymupdf4llm` mit, das in den Sperrlisten des Servers fehlt. Es lädt `pymupdf` nach (gemessen), fällt also auf Modulebene im Laufzeittor auf, in einer Funktion nicht.

## Deviations from Plan

**1. Herkunft der PDFium-Binärdatei berichtigt**
- Recherche und Plan nennen `bblanchon/pdfium-binaries`. Das Rad selbst sagt `sourcebuild-toolchained`, also ein eigener Bau des Projekts pypdfium2 aus dem PDFium-Quellbaum. Fassung, Lizenz, Radliste und Hashes weichen nicht ab, deshalb kein Halt. Festgehalten in 05-PACKAGES.md.

**2. [Rule 2 - Sicherheit] Zwei weitere oberste Pakete gesperrt**
- Das Rad bringt neben `pypdfium2` und `pypdfium2_raw` auch `pypdfium2_cfg` und `pypdfium2_cli` mit. Beide stehen jetzt in der Servergrenze, der Laufzeitprobe und im Runner-Test. Ein Test liest die obersten Pakete der drei PDF-Leser aus der Installation und vergleicht. Dazu die in 05-01 offene Positivkontrolle der Laufzeitprobe mit echtem pypdfium2.

**3. [Rule 2 - Sicherheit] Regeln enger als verlangt**
- Der Import über `import_module` und `__import__` mit festem Namen zählt mit. Verboten sind neben cryptography auch cffi, pycparser und charset_normalizer. Das Lock muss die Pakete in dieselben Listen legen wie pyproject.toml, weil Abbild und CI nur das Lock lesen.

**4. `pycparser` kommt zusätzlich mit**
- Der Plan nennt cryptography, cffi und charset-normalizer. cffi verlangt pycparser. charset-normalizer lag schon vorher in der Laufzeit. Im Nachweis ergänzt.

**5. Überholte Kommentare berichtigt**
- `security.yml`, `test_container_bombs.py`, `build_ci.py` und `build_mrc.py` beschrieben die Pakete noch als dev-Gruppe oder als nicht vorhanden. Nur Kommentare und Docstrings geändert.

STATE.md und ROADMAP.md sind auf Weisung der Hauptsitzung nicht angefasst.

## Threat Surface

T-05-SC, T-05-05 und T-05-64 sind auf Testebene geschlossen. Für T-05-04 stehen Pin und Hash; Prüfsatz und Jail mit echtem Kind folgen in 05-12 und 05-21. Keine neue Oberfläche außerhalb des Bedrohungsmodells.

## Known Stubs

Keine.

## Self-Check: PASSED
