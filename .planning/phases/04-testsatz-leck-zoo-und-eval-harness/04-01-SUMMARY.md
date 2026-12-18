---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 01
subsystem: tooling
tags: [package-gate, dependencies, uv-lock, dockerfile, qpdf, jre, aesgcm]

# Dependency graph
requires:
  - phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
    provides: "Pakettor vom 17.11.2026 (Plan 02-02), exclude-newer als feste Lock-Grenze, Teststufe FROM runtime AS test"
provides:
  - "dev-Gruppe mit pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6, cryptography 50.0.2, exakt gepinnt und kommentiert"
  - "Importsperre: kein Modul unter backend/src/ darf eines der vier Messpakete importieren (AST-Tor mit Gegenkontrolle)"
  - "Teststufe des Images mit qpdf und default-jre-headless, beide Versionen in /app/tool-versions.txt"
  - "shipped_source() in tests/test_dockerfile.py: Regeln fuer das Auslieferimage urteilen ueber die Zeilenlage der FROM-Anweisungen"
affects: [04-07, 04-09, 04-11, 04-12, 04-13, 04-15, 04-16, 04-18, 04-21, 05-18]

# Tech tracking
tech-stack:
  added:
    - "pypdf 7.2.0 (dev, BSD-3): Pruefkanal A"
    - "pdfminer.six 20260107 (dev, MIT): Pruefkanal B"
    - "rapidfuzz 3.14.6 (dev, MIT): unscharfer Abgleich im Leck-Pruefer"
    - "cryptography 50.0.2 (dev, Apache-2.0 OR BSD-3-Clause): AESGCM-Versiegelung des Holdouts"
    - "qpdf und default-jre-headless (nur Teststufe des Images, ungepinnt)"
  patterns:
    - "Messwerkzeug steht in der dev-Gruppe und wird per AST-Tor aus dem Produktcode herausgehalten"
    - "Ein Werkzeug im Testimage schreibt seine Version in derselben Schicht in das Image, statt sie zu behaupten"
    - "Regeln ueber das Auslieferimage schneiden die Datei an der ersten Teststufe (shipped_source), weil Paketnamen einander als Teilzeichenkette enthalten"

key-files:
  created: []
  modified:
    - backend/pyproject.toml
    - backend/uv.lock
    - backend/Dockerfile
    - backend/tests/test_dependencies.py
    - backend/tests/test_dockerfile.py

key-decisions:
  - "Weg C des Owners: die Lock-Grenze 2026-11-27T00:00:00Z bleibt stehen, dafuer aeltere Pins. Die drei Dezemberversionen der ersten Freigabetabelle waren unter der Grenze nie aufloesbar"
  - "Die Versiegelung des Holdouts nimmt AESGCM aus cryptography, nicht age und nicht gpg (Owner 18.12.2026)"
  - "qpdf und die JRE nur in der Teststufe, mit USER 0:0 fuer eine Schicht und sofortiger Rueckkehr auf USER 10001:10001"
  - "USER 0:0 statt USER root, weil hadolint DL3066 auf nicht-numerische uid meldet"
  - "Die bestehende Java-Regel urteilt nur noch ueber shipped_source, weil default-jre Teilzeichenkette von default-jre-headless ist"

patterns-established:
  - "Vor jedem neuen Pin wird die Lock-Grenze gegen die Veroeffentlichungsdaten geprueft, nicht erst beim uv lock"
  - "Eine Paketfreigabe nennt Version UND Veroeffentlichungsdatum, damit Grenze und Zwei-Wochen-Regel nachrechenbar bleiben"

requirements-completed: [LEAK-04, REL-01]

# Metrics
duration: 3h05min (davon rund 2h Wartezeit am Lock-Haltepunkt)
completed: 2026-12-18
---

# Phase 4 Plan 01: Werkzeuge und Pakete des Massstabs Summary

**Die vier Messpakete stehen exakt gepinnt in der dev-Gruppe, durch ein AST-Tor vom Produktcode getrennt, und das Testimage bringt qpdf und eine Java-Laufzeit mit, deren Versionen es selbst niederschreibt; die Lock-Grenze musste dafuer nicht bewegt werden, weil die Messung rechtzeitig zeigte, dass drei der zuerst freigegebenen Versionen unter ihr gar nicht aufloesbar waren.**

## Performance

- **Duration:** rund 3 Stunden 5 Minuten, davon rund 2 Stunden Warten am Lock-Haltepunkt, bis 04-02, 04-04 und 04-05 ihre Testlaeufe im gemeinsamen venv beendet hatten
- **Tasks:** 3 von 3 (Aufgabe 1 war der blockierende Owner-Checkpoint, von der Hauptsitzung gefahren)
- **Files modified:** 5 (alle geaendert, keine neu)
- **Neue Tests:** 6 in `backend/tests/test_dependencies.py`, 3 in `backend/tests/test_dockerfile.py`, dazu 3 bestehende Regeln eingegrenzt

## Aufgabe 1: Pakettor, Belege und Owner-Entscheide

Alle Zahlen am 18.12.2026 von der Registry geholt, Advisories je Version einzeln ueber die OSV-API geprueft (POST `https://api.osv.dev/v1/query` mit `package` und `version`).

| Paket | Zweck | Lizenz | Quellrepo | erste Veroeffentlichung | Releases | Abrufe im letzten Monat (pypistats) | Advisories |
|---|---|---|---|---|---|---|---|
| pypdf | Pruefkanal A: Seitentext, Info, XMP, Lesezeichen, Anhaenge | BSD-3-Clause | github.com/py-pdf/pypdf | 2014-05-17 | 136 | 266.889.352 | 119 insgesamt (OSV, inkl. PyPDF2-Erbe), KEINE fuer 7.3.1 |
| pdfminer.six | Pruefkanal B: Seitentext, erste Revision | MIT | github.com/pdfminer/pdfminer.six | 2014-09-19 | 37 | 84.108.370 | 4 insgesamt, KEINE fuer 20260107 |
| rapidfuzz | unscharfer Abgleich im Leck-Pruefer | MIT | github.com/rapidfuzz/RapidFuzz | 2020-03-18 | 177 | 151.330.579 | 0, nie eine |
| cryptography | AESGCM-Versiegelung des Holdouts | Apache-2.0 OR BSD-3-Clause | pyca/cryptography | 2014-01-08 | 162 | 1.464.763.500 | 42 insgesamt, KEINE fuer 51.0.1 |

**Annahme A8 der Recherche ist widerlegt.** `backend/uv.lock` kannte weder cryptography noch pypdf, pdfminer.six oder rapidfuzz; die Versiegelung braucht deshalb ein Paket, und der Satz der Recherche "diese Phase empfiehlt kein neues PyPI-Paket" war ueberholt.

Befund zum Zeitpunkt: pypdf 7.4.1 und rapidfuzz 4.0.0 sind am 17.12.2026 erschienen, rapidfuzz davon als Hauptversionssprung. Der Owner hat sie bewusst NICHT genommen.

**OWNER-ENTSCHEID 18.12.2026, erteilt als Auswahl "Freigeben, abgehangene Pins".** Wortlaut der gewaehlten Fassung: "pypdf 7.3.1 (08.12.), pdfminer.six 20260107, rapidfuzz 3.14.7 (01.12., letzte 3.x), cryptography 51.0.1 (04.12.). Alle mindestens zwei Wochen draussen, keine Advisory, kein Hauptversionssprung mitten in der Phase."

**ZWEITER OWNER-ENTSCHEID 18.12.2026, erteilt als Auswahl "cryptography, AESGCM".** Wortlaut: "Ein Python-Paket in der dev-Gruppe, das ohnehin fuer nichts anderes gebraucht wird, mit dem meistgenutzten Krypto-Paket des Oekosystems. Kein zusaetzliches Systempaket im Image, funktioniert auf amd64 und arm64 gleich." Die Versiegelung wird also mit cryptography gebaut, `age` wurde ausdruecklich nicht gewaehlt.

### Der Befund, der diese Freigabe wieder aufmachen musste

Drei der vier freigegebenen Versionen sind **juenger als die Lock-Grenze** `exclude-newer = "2026-11-27T00:00:00Z"` und waren damit nie aufloesbar. Die Hauptsitzung hatte dem Owner die Tabelle vorgelegt, ohne die Grenze zu pruefen. Vor dem ersten `uv lock` gemessen, in einem Wegwerfprojekt ausserhalb des Repos, damit das gemeinsame venv unberuehrt blieb:

```
× No solution found when resolving dependencies:
  Because there is no version of cryptography==51.0.1 ...
  hint: `cryptography` was filtered by `exclude-newer` to only include packages
  uploaded before 2026-11-27T00:00:00Z. The requested version, v51.0.1, was
  published at 2026-12-04T04:08:48.094Z.
```

Veroeffentlichungszeiten der drei: cryptography 51.0.1 am `2026-12-04T04:10:42Z`, rapidfuzz 3.14.7 am `2026-12-01T20:15:26Z`, pypdf 7.3.1 am `2026-12-08T10:34:01Z`. Nur pdfminer.six 20260107 (`2026-01-07T13:29:12Z`) lag innerhalb der Grenze. Nebenbei widerlegt: der Satz "alle mindestens zwei Wochen draussen" trifft auf pypdf 7.3.1 nicht zu, das am 18.12. erst 10 Tage draussen war.

Drei Wege wurden dem Owner mit gemessener Folge vorgelegt:

| Weg | Grenze | Folge, gemessen |
|---|---|---|
| A | auf 2026-12-09 schieben (Minimum fuer pypdf 7.3.1) | loest auf (112 Pakete), bewegt aber **14 transitive Pakete** mit, darunter im Auslieferimage uvicorn 0.54.0 auf 0.56.0, uvloop 0.23.0 auf 0.24.0, httpx2 und httpcore2 2.16.2 auf 2.18.1, regex 2026.11.25 auf 2026.12.8, phonenumbers 9.0.44 auf 9.0.45, filelock 4.3.1 auf 4.3.3, idna 3.20 auf 3.21, dazu hf-xet, opentelemetry-api, smart-open, urllib3-future, xmltodict, coverage. Bricht die Zwei-Wochen-Regel trotzdem (pypdf 7.3.1 mit 10 Tagen, regex 2026.12.8 ebenso) |
| B | auf 2026-12-05 | cryptography 51.0.1 und rapidfuzz 3.14.7 passen, pypdf faellt ohnehin auf 7.2.0; Zwei-Wochen-Regel gewahrt, transitive Bewegung geringer, aber nicht null |
| C | unveraendert | hoechste aufloesbare Versionen: pypdf 7.2.0 (26.11.), pdfminer.six 20260107, rapidfuzz 3.14.6 (30.08.), cryptography 50.0.2 (30.09.); keine Bewegung im uebrigen Baum; OSV je Version: alle vier ohne Advisory |

**OWNER-ENTSCHEID 18.12.2026, erteilt als Auswahl "Grenze bleibt, aeltere Pins".** Wortlaut der gewaehlten Fassung: "Weg C: pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6, cryptography 50.0.2. Alle vier ohne Advisory, alle deutlich aelter als zwei Wochen, und kein Laufzeitpaket des Auslieferimages bewegt sich. Ich trage die Abweichung von deiner Freigabetabelle als Nachtrag ein."

Damit gilt: `exclude-newer` bleibt `2026-11-27T00:00:00Z`, `exclude-newer-package` bleibt verboten, und die vier Pins sind pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6, cryptography 50.0.2.

## Accomplishments

- **`backend/pyproject.toml`**: die vier exakt gepinnt in `[dependency-groups] dev`, je mit Zweck, Phase und dem Satz, dass sie nicht in `dependencies` gehoeren. Der Kommentarblock haelt auch fest, dass die erste Freigabetabelle Dezemberversionen nannte, dass diese unter der Grenze nie aufloesbar waren und dass pypdf, pdfminer.six und rapidfuzz in Phase 5 in die Laufzeit wandern, cryptography dagegen dauerhaft dev bleibt.
- **`backend/uv.lock`**: 137 eingefuegte und **null entfernte** Zeilen. Es kam genau das dazu, was die Probe vorhergesagt hatte: pypdf 7.2.0, pdfminer-six 20260107, rapidfuzz 3.14.6, cryptography 50.0.2 und die zwei Transitiven cffi 2.1.1 und pycparser 3.12. Kein einziges bestehendes Paket hat sich bewegt. Juengste Datei im Zuwachs: pypdf 7.2.0 mit `2026-11-26T15:38:53Z`, einen Tag vor der Grenze.
- **`backend/tests/test_dependencies.py`**: drei Regeln mit Gegenkontrolle. (1) Jede der vier steht genau einmal in der dev-Gruppe mit der freigegebenen Version und in keiner Laufzeitabhaengigkeit, Namensvergleich in PEP-503-Form, damit `pdfminer.six` und `pdfminer-six` ein Paket sind. (2) Kein Modul unter `backend/src/` importiert `pypdf`, `pdfminer`, `rapidfuzz` oder `cryptography`, geprueft ueber einen AST-Lauf statt einer Textsuche. (3) Die Grenze steht exakt auf `2026-11-27T00:00:00Z`, keine gelockte Datei ist juenger, und der Lock haelt genau die vier freigegebenen Versionen.
- **`backend/Dockerfile`**: in der Teststufe und nur dort `qpdf` und `default-jre-headless` mit `--no-install-recommends`, danach `rm -rf /var/lib/apt/lists/*`, in derselben Schicht `{ qpdf --version; java -version 2>&1; } > /app/tool-versions.txt`, `chmod 0444`, `test -s`, danach zurueck auf `USER 10001:10001`. Der Build bricht damit ab, wenn keines der beiden Werkzeuge antwortet.
- **`backend/tests/test_dockerfile.py`**: `shipped_source()` schneidet die Datei an der ersten Teststufe; die Java-Regel und die neue Werkzeugregel urteilen nur ueber diesen Teil, also ueber die Zeilenlage der FROM-Anweisungen. Dazu `stage_users()` je Stufe und sechs Gegenkontrollen.
- **Gemessen, nicht vermutet:** die vier Pakete wurden im echten venv importiert und benutzt, nicht nur installiert. `uv run python -I` auf einer Probe meldet `pypdf==7.2.0`, `pdfminer.six==20260107`, `rapidfuzz==3.14.6`, `cryptography==50.0.2`, einen erfolgreichen AESGCM-Rundlauf (`encrypt`/`decrypt` mit zusaetzlichen Daten, Ergebnis `True`) und `rapidfuzz.fuzz.ratio("Mueller", "Muller") = 92.3`.

## Task Commits

1. **Task 1: Paket-Legitimitaet der vier Messpakete** - Owner-Checkpoint, kein Commit (Belege und Entscheide oben)
2. **Task 3: qpdf und Java-Laufzeit in die Teststufe** - `fe2abfc` (feat), zuerst gefahren, weil die Aufgabe das venv nicht anfasst
3. **Task 2: dev-Gruppe erweitern und Importgrenze sichern** - `755a733` (feat)

**Plan metadata:** diese SUMMARY, eigener docs-Commit. STATE.md, ROADMAP.md und REQUIREMENTS.md bleiben dem Hauptlauf vorbehalten (Parallelbetrieb, siehe "Issues Encountered").

## Files Created/Modified

- `backend/pyproject.toml` - vier Pins in der dev-Gruppe, je mit Begruendung und Phasenhinweis
- `backend/uv.lock` - sechs neue Eintraege, nur Zuwachs, Grenze unveraendert
- `backend/tests/test_dependencies.py` - drei neue Regeln, sechs neue Tests, AST-Importsperre mit Gegenkontrolle
- `backend/Dockerfile` - Teststufe mit qpdf, JRE und `/app/tool-versions.txt`
- `backend/tests/test_dockerfile.py` - `shipped_source()`, `stage_users()`, Werkzeugregel, Java-Regel eingegrenzt

## Decisions Made

- **Reihenfolge umgedreht: erst Aufgabe 3, dann Aufgabe 2.** Die Dockerfile-Arbeit beruehrt das venv nicht. Zeitgleich liefen 04-02, 04-04 und 04-05 im selben Arbeitsbaum und testeten im selben Umfeld; `uv lock` und `uv sync` haetten ihnen mitten im Lauf ein anderes Umfeld untergeschoben. Aufgabe 2 wurde deshalb vorbereitet, als Patch ausserhalb des Repos gehalten und erst nach dem Freigabesignal angewendet.
- **Die vorbereitete Aufgabe 2 lag bewusst NICHT im Arbeitsbaum.** `uv run` ohne `--frozen` vergleicht `uv.lock` mit `pyproject.toml` und lockt und synct selbsttaetig neu, sobald die Anforderungen abweichen. Eine geaenderte `pyproject.toml` im Baum waere damit faktisch schon die Lock-Aenderung gewesen: der naechste gewoehnliche `uv run pytest` eines Parallelplans haette vier Pakete aufgeloest und installiert. Geprueft wurde die Vorbereitung mit `uv run --frozen`, zurueckgenommen mit `git checkout --`.
- **`USER 0:0` statt `USER root`.** hadolint meldet `DL3066` auf nicht-numerische uid; numerisch ist dieselbe Wirkung ohne Ausnahme-Kommentar.
- **Die Versionen der beiden Testwerkzeuge werden nicht gepinnt, sondern niedergeschrieben.** Keine von beiden entscheidet ein Schwaerzungsergebnis (anders als Tesseract, das exakt gepinnt ist), und ein Pin wuerde Sicherheitsfixes des Basisimages aufhalten. Statt einer Behauptung schreibt dieselbe Schicht `qpdf --version` und `java -version` nach `/app/tool-versions.txt`, also kann jeder Containerlauf nachlesen, womit er gemessen hat.
- **`default-jre-headless` statt `default-jre`.** Die `-headless`-Variante bringt kein X11 mit; der Plan nennt sie, und die Verbotsliste der Laufzeitstufe bleibt davon unberuehrt.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - stiller Fehler] Die Java-Verbotsregel haette die Teststufe fuer das Auslieferimage gehalten**
- **Found during:** Task 3
- **Issue:** `libreoffice_findings()` suchte `default-jre` in der kleingeschriebenen Fassung des **ganzen** Dockerfiles. `default-jre` ist Teilzeichenkette von `default-jre-headless`, also haette die Regel beim Einbau in die Teststufe gemeldet, Java stecke im Auslieferimage; umgekehrt haette man die Regel in Versuchung gefuehrt, sie ganz zu entschaerfen und damit das echte Verbot zu verlieren.
- **Fix:** Neuer Helfer `shipped_source()` schneidet die Datei an der ersten Teststufe (`FROM ... AS build-test` oder `AS test`), also wirklich ueber die Zeilenlage der FROM-Anweisungen, wie der Plan es fuer die Gegenkontrolle verlangt. Die Java-Regel urteilt nur noch ueber diesen Teil.
- **Files modified:** `backend/tests/test_dockerfile.py`
- **Verification:** `test_the_java_rule_fires_on_the_shipped_part_only` schiebt `default-jre-headless` in die apt-Zeile der Laufzeitstufe und erwartet `["default-jre in the image"]`; zusaetzlich wird belegt, dass die echte Teststufe das Paket wirklich nennt
- **Committed in:** `fe2abfc`

**2. [Rule 3 - Blockade] `test_the_runtime_runs_as_a_fixed_non_root_user` las auch die Teststufen**
- **Found during:** Task 3
- **Issue:** Der Test nahm alles ab `AS runtime` bis zum Dateiende und erwartete dort genau einen `USER`. Der root-Moment der Teststufe haette ihn rot gemacht, obwohl das Auslieferimage unveraendert bleibt.
- **Fix:** `stage_users()` liest die USER-Anweisungen je Stufe. Laufzeitstufe `["10001:10001"]`, Teststufe `["0:0", "10001:10001"]`, beides einzeln geprueft.
- **Files modified:** `backend/tests/test_dockerfile.py`
- **Verification:** `test_the_runtime_runs_as_a_fixed_non_root_user`, dazu die Werkzeugregel, die eine Teststufe ohne Rueckkehr auf 10001 meldet
- **Committed in:** `fe2abfc`

**3. [Rule 3 - Blockade] `USER 0:0` statt `USER root`**
- **Found during:** Task 3
- **Issue:** hadolint war mit `USER root` rot (`DL3066`, nicht-numerische uid nicht sicher aufloesbar), und das Tor des Plans ist hadolint.
- **Fix:** numerische Schreibweise, keine Ausnahme noetig.
- **Files modified:** `backend/Dockerfile`, `backend/tests/test_dockerfile.py`
- **Verification:** `uvx --from hadolint-py==2.15.1.3 hadolint Dockerfile` endet mit 0 und ohne Meldung
- **Committed in:** `fe2abfc`

### Owner Decisions (Rule 4)

**4. [Rule 4 - Widerspruch zweier Owner-Regeln] Die freigegebenen Versionen waren unter der Lock-Grenze nicht aufloesbar**
- **Found during:** Vorbereitung von Task 2, vor dem ersten `uv lock`
- **Issue:** Aufgabe 2 des Plans verlangt woertlich "die Lock-Grenze bleibt unveraendert", und `tests/test_dependencies.py` haelt das als Tor samt Verbot von `exclude-newer-package`. Die vom Owner freigegebenen Versionen stammen aus dem Dezember und liegen damit jenseits der Grenze. Beides zusammen war unmoeglich.
- **Action:** angehalten, nichts gelockt, stattdessen die drei Wege mit gemessener Folge vorgelegt (Tabelle oben). Owner hat Weg C gewaehlt.
- **Fix:** pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6, cryptography 50.0.2; Grenze unveraendert.
- **Verification:** `uv lock` fuegt genau sechs Eintraege hinzu und entfernt keinen; `test_the_lock_holds_the_cleared_versions_under_the_standing_cut_off`
- **Committed in:** `755a733`

---

**Total deviations:** 3 auto-fixed (1x Rule 1, 2x Rule 3), 1 Owner-Entscheid (Rule 4)
**Impact on plan:** Kein Umfang gekuerzt. Die vier Pakete, qpdf und die JRE stehen wie geplant bereit; nur die Versionsnummern der vier weichen von der ersten Freigabetabelle ab, mit Nachtrag des Owners.

## Issues Encountered

- **Der Docker-Build wurde nicht gefahren.** Der Plan verlangt fuer Aufgabe 3 ausdruecklich nur hadolint, und der lokale Docker-Aufbau ist abgeraeumt. Damit ist statisch belegt, dass qpdf und die JRE nur in der Teststufe stehen und `/app/tool-versions.txt` in derselben Schicht entsteht, aber **nicht** gemessen, welche Versionen Debian trixie dafuer liefert. Das faellt beim ersten Lauf von `sandbox.yml` an, der die Teststufe wirklich baut; die Datei ist genau dafuer da.
- **`pip-audit` deckt die dev-Gruppe in CI nicht ab.** `.github/workflows/security.yml` exportiert mit `--no-dev` und prueft damit nur den Laufzeitsatz. Die vier neuen Pakete stehen in der dev-Gruppe und laufen in CI also durch kein Advisory-Tor. Lokal habe ich beide Saetze geprueft (Ergebnisse unten), aber die dauerhafte Luecke bleibt: entweder ein zweiter Audit-Schritt mit dev-Gruppe oder die bewusste Entscheidung, Testwerkzeug nicht zu auditieren. Kein Teil dieses Plans, `security.yml` steht nicht in `files_modified`; als offener Punkt an den Owner gemeldet.
- **Parallelbetrieb:** waehrend dieses Laufs haben 04-02, 04-04 und 04-05 im selben Arbeitsbaum committet. Vier ruff-Befunde in `backend/tests/test_zoo_manifest.py` und `ci/zoo/check_manifest.py` standen in einem Zwischenlauf offen und gehoerten 04-02; sie wurden nicht angefasst und waren zum Abschlusslauf behoben. Kein Commit dieses Plans enthaelt eine fremde Datei.
- **Ein Commit musste nachgebessert werden:** der erste Versuch fuer Aufgabe 2 ging ohne die vorgeschriebene letzte Zeile `Claude-Session: ...` raus und wurde sofort per `--amend` korrigiert (`b140a43` wurde zu `755a733`). Kein Push dazwischen.

## Quality Gates

Im Ordner `backend`, alle lokal gruen vor dem jeweiligen Commit:

| Tor | Ergebnis |
|---|---|
| `uv run pytest` (vor dem Commit von Aufgabe 3) | 3258 passed, 217 skipped (Ausgangslage 3224, Rest aus den Parallelplaenen) |
| `uv run pytest` (vor dem Commit von Aufgabe 2) | **3373 passed, 217 skipped**, exit 0 (Grundlinie nach den drei fertigen Plaenen war 3367, Differenz sind genau meine sechs neuen Tests) |
| `uv run pytest -q tests/test_dockerfile.py` | 30 passed |
| `uv run pytest -q tests/test_dependencies.py` | 20 passed (vor dem Lock 18 passed, 2 failed, genau die beiden lockabhaengigen) |
| `uv run ruff check --no-cache . ../ci` | All checks passed |
| `uv run ruff format --check .` | 203 files already formatted |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | kein Befund |
| `uvx --from hadolint-py==2.15.1.3 hadolint Dockerfile` | exit 0, keine Meldung |
| `uvx pip-audit --strict --disable-pip` auf dem Laufzeitsatz (wie CI, `--no-dev`, 95 Zeilen) | No known vulnerabilities found |
| `uvx pip-audit --strict --disable-pip` auf dem **vollen** Satz inkl. dev (111 Zeilen) | No known vulnerabilities found |
| OSV je Version (pypdf 7.2.0, pdfminer.six 20260107, rapidfuzz 3.14.6, cryptography 50.0.2) | je eine leere Antwort, also keine Advisory |
| `uv run python -I` auf der Importprobe | alle vier importierbar und benutzbar, AESGCM-Rundlauf True |

## Positive Controls

- **Java im Auslieferimage:** `default-jre-headless` in die apt-Zeile der Laufzeitstufe geschoben, Regel meldet `default-jre in the image`; in der echten Teststufe meldet sie nichts.
- **Werkzeugregel:** Installzeile in die Laufzeitstufe verschoben (`default-jre-headless in the shipped image`), JRE aus der Zeile entfernt, Versionsdatei nach `/dev/null` umgelenkt, `test -s` entfernt, `--no-install-recommends` entfernt, Rueckkehr auf 10001 entfernt, Installschicht hinter den Benutzerwechsel gelegt: jede dieser sechs Faelschungen laesst die Regel feuern, die echte Datei nicht.
- **dev-Gruppen-Regel:** pypdf auf die nie aufloesbare 7.3.1 gedreht, cryptography entfernt, rapidfuzz zusaetzlich nach `dependencies` geschoben: jeder Fall wird namentlich gemeldet.
- **Importsperre:** eine echte Produktdatei als Abbild mit `import rapidfuzz` und `from cryptography.hazmat.primitives.ciphers.aead import AESGCM` davor wird erkannt (beide Namen, sortiert); dieselben Namen in Docstring, Kommentar und Zeichenkette werden nicht erkannt. Der Suchlauf selbst hat eine Positivkontrolle (`assert len(files) > 10`), damit ein leerer Lauf nicht als gruen durchgeht.
- **Lock-Leser:** `locked_versions(lock, "pdfminer-six")` und `locked_versions(lock, "pdfminer.six")` liefern beide `["20260107"]`, ein erfundener Paketname liefert `[]`.

## Known Stubs

Keine. Dass `/app/tool-versions.txt` bisher nur als Bauanweisung existiert und noch kein Lauf sie gelesen hat, ist kein Stub, sondern die Arbeitsteilung: die Teststufe wird erst in `sandbox.yml` gebaut.

## Threat Flags

Keine neue Angriffsflaeche ausserhalb des Registers dieses Plans. Beide Threats sind bedient:

| Threat | Gegenmassnahme | Beleg |
|---|---|---|
| T-04-01 (Tampering, pip-Installationen) | blockierendes Legitimitaetstor vor dem ersten `uv add`, exakte Pins, Lock-Grenze unveraendert, pip-audit auf beiden Saetzen, OSV je Version | Belegtabelle und drei Owner-Entscheide oben, `test_the_measuring_packages_stand_in_the_dev_group_only`, `test_the_lock_holds_the_cleared_versions_under_the_standing_cut_off`, zwei pip-audit-Laeufe |
| T-04-02 (Elevation of Privilege, qpdf und JRE im Auslieferimage) | Installation nur in der Teststufe, Pruefung ueber die Zeilenlage der FROM-Anweisungen, Rueckkehr auf uid 10001, `docker.yml` baut `target runtime` | `test_qpdf_and_a_java_runtime_are_in_the_test_stage_only`, `test_the_tool_rule_fires`, `test_the_java_rule_fires_on_the_shipped_part_only`, `test_the_pushed_target_is_runtime` |
| T-04-SC (Tampering, slopcheck und Owner-Tor) | kein Paket ohne Freigabe; die Abweichung von der Freigabetabelle ging zurueck an den Owner, statt sie selbst zu entscheiden | Abweichung 4 oben |

## Next Phase Readiness

- **Pruefkanaele (04-07, 04-09):** pypdf 7.2.0 und pdfminer.six 20260107 sind installiert und belegt benutzbar.
- **Leck-Pruefer (04-16, 04-18):** rapidfuzz 3.14.6 steht, `fuzz.ratio` gemessen.
- **Holdout-Versiegelung (04-12):** cryptography 50.0.2 steht, AESGCM-Rundlauf gemessen. Die Importsperre erlaubt den Gebrauch nur in Tests und `ci/`, nicht unter `backend/src/`.
- **Strukturvarianten und Signatur (04-11, 04-13, 04-15):** qpdf und die JRE stehen in der Teststufe; welche Versionen Debian liefert, steht ab dem ersten Build in `/app/tool-versions.txt`.
- **Phase 5:** pypdf, pdfminer.six und rapidfuzz wandern dort in die Laufzeit. Dann faellt fuer diese drei der zweite Teil der Importsperre weg, und `MEASURING_PACKAGES` in `tests/test_dependencies.py` ist die Stelle, an der das nachgezogen wird; cryptography bleibt dev.
- **Offen und an den Owner gemeldet:** `pip-audit` in CI prueft die dev-Gruppe nicht.

## Self-Check: PASSED

- Alle fuenf Dateien liegen geaendert im Baum: `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, `backend/tests/test_dependencies.py`, `backend/tests/test_dockerfile.py`.
- Beide Commits sind in der Historie und beide als `street1983nk <k.cherif@outlook.de>`: `fe2abfc`, `755a733`.
- Kein Commit dieses Plans enthaelt eine Datei ausserhalb von `files_modified`.
- Die aufgeloeste cryptography-Version im Lock ist **50.0.2** (`2026-09-30T15:30:04Z`), wie vom Owner freigegeben.

---
*Phase: 04-testsatz-leck-zoo-und-eval-harness*
*Completed: 2026-12-18*
