---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 06
subsystem: testing
tags: [holdout, aesgcm, cryptography, append-only-register, ast-gate, o-04-01]

# Dependency graph
requires:
  - phase: 04-testsatz-leck-zoo-und-eval-harness
    provides: "cryptography 50.0.2 in der dev-Gruppe (Plan 04-01), AESGCM statt age (Owner 18.12.2026)"
  - phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
    provides: "Muster des AST-Tors mit Positivkontrolle und die Klartextsuche aus tests/test_canary_hygiene.py"
provides:
  - "ci/eval/holdout.py: seal, open_sealed, pinned_digest, key_from_environment, append_opening_record, has_only_grown, assert_only_aggregates, aggregate_findings"
  - "Beide Wege der Schluesselhaltung gleichwertig umgesetzt, keiner gewaehlt: O-04-01 bleibt dem Owner"
  - "Oeffnungsregister .planning/holdout-openings.jsonl, nur wachsend, sechs feste Felder je Zeile"
  - "Pfad-Tor: nur ci/eval/holdout.py darf die zwei Schluesselvariablen und das Holdout-Verzeichnis nennen"
  - "Ausgabe-Tor assert_only_aggregates gegen Spannentexte, Dokumenttexte und Dateinamen im Gate-Log"
affects: [04-19, 04-13, 04-15, 04-16, 04-18, 04-21, 06]

# Tech tracking
tech-stack:
  added:
    - "cryptography 50.0.2 wird hier zum ersten Mal wirklich benutzt (AESGCM, Zusatzdatum pii-holdout-v1)"
  patterns:
    - "Verschluss statt Verabredung: der Massstab wird technisch zugesperrt, nicht nur im Text geschuetzt"
    - "Reihenfolge als Vertrag: erst der vorab festgeschriebene sha256, dann das Entschluesseln, dann das Register"
    - "Eine offene Owner-Frage wird gebaut, nicht entschieden: zwei gleichwertige Wege, kein Vorrang, keine Voreinstellung"
    - "Ein Tor nennt den Ort eines Befundes und nie seinen Wert, weil der Wert genau das ist, was nicht hinaus darf"

key-files:
  created:
    - ci/eval/holdout.py
    - backend/tests/test_holdout_seal.py
    - .planning/holdout-openings.jsonl
  modified:
    - .gitignore

key-decisions:
  - "Der Ort des Schluessels wird NICHT gewaehlt: key_from_environment kennt zwei Wege, keiner ist Vorrang und keiner ist Voreinstellung"
  - "Ein Schluesselort ausserhalb des Baums wird erzwungen, nicht nur empfohlen (KeyInsideTree), und zwar bevor die Datei gelesen wird"
  - "Eine Oeffnung ohne Grund wird abgewiesen, damit T-04-17 nicht an einem leeren Feld vorbeigeht"
  - "report_sha256 bleibt bei einer Oeffnung leer, die ihren Bericht erst erzeugt; das Register wird nie nachtraeglich umgeschrieben"
  - "Der Scan des Pfad-Tors liest mit errors=replace, damit ein Byte, das kein UTF-8 ist, das Tor nicht blind macht statt rot"

patterns-established:
  - "Pfad-Tor je Geheimnisnamen: AST-Lauf plus zweite Klartextsuche, beide mit Positivkontrolle an einem echten Quelltext"
  - "Versiegelung wird mit einem gekippten Bit belegt, nicht mit einer Behauptung"

requirements-completed: [REL-01]

# Metrics
duration: 35min
completed: 2026-12-18
---

# Phase 4 Plan 06: Der Tresor des Holdouts Summary

**Der Holdout ist jetzt technisch zugesperrt statt verabredet: AESGCM mit festem Zusatzdatum, ein vorab festgeschriebener sha256, der vor jedem Schluessel geprueft wird, ein nur wachsendes Oeffnungsregister und zwei Tore gegen das Durchsickern, und das alles ohne dass ein Schluessel irgendwo liegt oder der Ort des Schluessels entschieden waere.**

## Performance

- **Duration:** rund 35 Minuten (06:05 bis 06:40 Ortszeit)
- **Tasks:** RED und GREEN, beide committet, in dieser Reihenfolge in der Historie
- **Files modified:** 4 (3 neu, 1 geaendert)
- **Neue Tests:** 37 in `backend/tests/test_holdout_seal.py`

## Accomplishments

- **`ci/eval/holdout.py` (355 Zeilen)** mit `seal`, `open_sealed`, `pinned_digest`, `digest`, `decode_key`, `key_from_environment`, `append_opening_record`, `has_only_grown`, `aggregate_findings`, `assert_only_aggregates` und acht Fehlerarten unter `HoldoutError`. Keine Einfuhr aus `backend/src`, kein PDF-Werkzeug, nur `cryptography` und die Standardbibliothek. Belegt durch einen eigenen AST-Test ueber die eigene Importliste.
- **Versiegelung**: `nonce (12 Byte) || Chiffrat`, Zusatzdatum `b"pii-holdout-v1"`. Zwei Versiegelungen desselben Textes unterscheiden sich, der Klartext steckt nicht in den versiegelten Bytes (mit der Klartextsuche aus `test_canary_hygiene.py` gemessen, nicht behauptet).
- **Reihenfolge als Vertrag**: `open_sealed` prueft Grund, dann den festgeschriebenen sha256, dann erst den Schluessel, dann das Zusatzdatum, dann haengt es genau eine Zeile an. Der Beleg der Reihenfolge ist eine Oeffnung mit **absichtlich falschem Schluessel und falschem Hash**, die trotzdem im Hashfehler endet; die Gegenprobe mit richtigem Hash und demselben falschen Schluessel endet im Siegelfehler.
- **Festlegung vor der Messung**: `ci/eval/holdout.sha256` fehlt und muss fehlen. Solange sie fehlt, endet jede Oeffnung ohne ausdruecklich uebergebenen Hash in `ArchiveDigestMissing`, und die Meldung nennt die Datei und Plan 04-19.
- **Beide Schluesselwege, keiner gewaehlt**: `PII_HOLDOUT_KEY_FILE` (Datei ausserhalb des Baums) und `PII_HOLDOUT_KEY` (Geheimnis einer Umgebung) liefern denselben Schluessel durch denselben Code und dieselbe Pruefung. Beide gesetzt ist `KeyAmbiguous` und ausdruecklich keine Vorrangregel; keiner gesetzt ist `KeyNotAvailable` mit einer Meldung, die beide Wege, O-04-01 und Plan 04-19 nennt.
- **Oeffnungsregister** `.planning/holdout-openings.jsonl`, leer angelegt, sechs feste Felder je Zeile in fester Reihenfolge (`opened_at`, `commit`, `reason`, `run_url`, `report_sha256`, `archive_sha256`). `has_only_grown` vergleicht zeichenweise auf dem gemeinsamen Anfang und faellt bei einer geloeschten wie bei einer geaenderten frueheren Zeile.
- **Ausgabe-Tor** `assert_only_aggregates`: Zahlen, Wahrheitswerte, Zellenbesetzungen und kurze Kategorienamen gehen durch; ein Spannentext, ein Dokumentsatz, ein Dateiname, ein Pfad, ein roher Bytestrang und ein Schluessel, der kein Kategoriename ist, gehen nicht durch. Die Meldung nennt die Stelle (`report['by_category']['PERSON']['worst']`) und nie den Wert, mit Positivkontrolle der Suche auf genau dieser Meldung.
- **Pfad-Tor** ueber `backend/tests` (alle `*.py`) und `ci/` (alle `*.py`): kein Modul ausser `ci/eval/holdout.py` nennt `PII_HOLDOUT_KEY_FILE`, `PII_HOLDOUT_KEY` oder `holdout-sealed`, weder als Name noch als Attribut noch in einer Zeichenkette. Dazu eine zweite Suche in anderem Muster (Klartext statt AST), die auch einen Kommentar faende. Selbsttest: eine eingefuegte Nennung in `test_container_smoke.py` wird gefunden, eine eingefuegte Verzeichniszeile ebenso.
- **Nichts vom Tresor kommt in den Baum**: `.gitignore` sperrt `ci/eval/out/`, `*.sealed` und `*.holdoutkey`; der Test prueft die drei Zeilen und dass der Archivpfad wirklich darunter faellt.

## Task Commits

1. **RED: Tests zuerst** - `aca0889` (test) - 37 Tests, 35 davon rot mangels Tresor, 2 gruen (die beiden, die nur den Baum befragen: kein festgeschriebener Hash, Register wohlgeformt)
2. **GREEN: Tresor, Register, Sperrliste** - `56a4f63` (feat) - 37 von 37 gruen

Ein REFACTOR-Commit war nicht noetig; die einzige Nacharbeit am Testmodul (`source_of`, siehe Abweichung 1) steckt im GREEN-Commit, weil sie dort zuerst gebraucht wurde.

**Plan metadata:** eigener docs-Commit mit dieser SUMMARY. `STATE.md`, `ROADMAP.md` und `REQUIREMENTS.md` bleiben dem Hauptlauf vorbehalten (Parallelbetrieb mit 04-03 und 04-07, Owner-Vorgabe).

## Files Created/Modified

- `ci/eval/holdout.py` - der Tresor: Versiegeln, Oeffnen, Festlegen, Protokollieren, Ausgabe-Tor; der einzige Ort, der die beiden Schluesselvariablen und das Holdout-Verzeichnis kennt
- `backend/tests/test_holdout_seal.py` - 37 Tests, jedes Tor mit Positivkontrolle, dazu das AST-Pfad-Tor und seine Selbsttests
- `.planning/holdout-openings.jsonl` - leer angelegt, damit der erste Anhang kein Sonderfall ist; JSONL vertraegt keinen Kommentarkopf, der Zweck steht im Modulkopf von `holdout.py`
- `.gitignore` - `*.holdoutkey` neben `*.key`, dazu `ci/eval/out/` und `*.sealed` mit Begruendung

## Decisions Made

- **Der Ort des Schluessels ist nicht gewaehlt und sieht auch nicht so aus.** Es gibt keine Voreinstellung, keinen Vorrang und keinen angelegten Pfad. Wer beide Variablen setzt, bekommt einen Fehler statt einer stillen Entscheidung; wer keine setzt, bekommt eine Meldung, die beide Wege nennt und sagt, dass O-04-01 offen ist.
- **Ein Schluessel darf nicht im Baum liegen, und das wird erzwungen.** `KeyInsideTree` prueft die Lage des Pfades, bevor die Datei ueberhaupt geoeffnet wird; der Test belegt, dass dabei im Baum nichts entsteht und nichts gelesen wird.
- **Eine Oeffnung ohne Grund wird abgewiesen.** T-04-17 verlangt eine Spur; eine Spur mit leerem Grundfeld ist keine.
- **`report_sha256` bleibt bei einer frischen Oeffnung leer.** Der Bericht entsteht erst nach dem Oeffnen, und ein nur wachsendes Register darf nicht nachtraeglich ergaenzt werden. Ein Lauf, der einen bereits vorliegenden Bericht nachmisst, uebergibt dessen Fingerabdruck.
- **Fingerabdruecke nur vom Archiv und vom Bericht.** Vom Schluessel gibt es keinen, auch keinen gekuerzten; die Tests messen das an echten Fehlermeldungen beider Wege.
- **`holdout-sealed` als Verzeichnisname** unter `ci/eval/out/`, mit Bindestrich, damit der Name als Zeichenkette eindeutig ist und das Pfad-Tor nicht an jedem Vorkommen des Wortes "holdout" haengen bleibt.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blockade durch eine Fremddatei] Der Scan des Pfad-Tors endete im Dekodierfehler statt im Urteil**
- **Found during:** GREEN, erster gemeinsamer Lauf mit `test_canary_hygiene.py`
- **Issue:** `ci/eval/match.py` aus dem parallel laufenden Plan 04-03 war in diesem Augenblick kein gueltiges UTF-8 (Byte `0xc2` an Position 5298). Jeder Scan ueber `ci/**/*.py` endete deshalb in einem `UnicodeDecodeError`, bevor er den Rest des Baums ueberhaupt erreichte; dasselbe traf das bestehende Kanarien-Tor.
- **Fix:** `source_of()` liest den Quelltext mit `errors="replace"`. Ein ueberwachter Name ist reines ASCII, ein Ersatzzeichen kann also keinen verbergen: das Tor urteilt weiter, statt vorher abzubrechen. Die Fremddatei selbst wurde **nicht angefasst** und ist inzwischen aus dem Arbeitsbaum verschwunden.
- **Files modified:** `backend/tests/test_holdout_seal.py`
- **Verification:** 51 Tests (Tresor plus Kanarien-Tor) gruen, auch waehrend die Fremddatei noch da war
- **Committed in:** `56a4f63`

### Ergaenzungen gegenueber dem Planwortlaut (Rule 2, Korrektheit und Sicherheit)

**2. [Rule 2] Schluesseldatei ausserhalb des Baums wird erzwungen, nicht nur beschrieben**
- Der Plan sagt "Pfad auf eine Datei ausserhalb des Baums". Ohne Pruefung waere das eine Bitte. `KeyInsideTree` macht daraus ein Tor, mit Positivkontrolle.

**3. [Rule 2] Grund einer Oeffnung ist Pflicht**
- Ein leeres Grundfeld haette T-04-17 ausgehoehlt; `open_sealed` weist es ab und haengt nichts an.

**4. [Rule 2] Laenge und Kodierung des Schluessels werden geprueft, bevor AESGCM sie sieht**
- `_checked_key` liefert `KeyMalformed` mit einer Meldung ohne Material; `decode_key` nimmt hex und base64, mit und ohne Fuellzeichen.

Keine dieser Ergaenzungen nimmt O-04-01 vorweg.

### Owner Decisions (Rule 4)

Keine. Der eine Entscheid, der hier anstuende, ist bewusst nicht getroffen worden: siehe "Offen geblieben".

**Total deviations:** 1 auto-fixed (Rule 3), 3 Ergaenzungen (Rule 2), 0 Owner-Entscheide

## Offen geblieben: wo der Schluessel liegt (O-04-01)

Der Plan verlangt ausdruecklich, die Technik zu bauen und die Entscheidung nicht zu treffen. Genau das ist geschehen. Was Plan 04-19 nachholen muss, Stelle fuer Stelle:

| Stelle | Zustand heute | Was 04-19 braucht |
|---|---|---|
| Antwort des Owners auf O-04-01 | offen seit 17.12.2026 | GitHub-Umgebung mit Pflichtfreigabe **oder** nur lokal beim Owner |
| `PII_HOLDOUT_KEY_FILE` | nirgends gesetzt, kein Pfad vorbelegt | beim lokalen Weg: Pfad auf eine Datei ausserhalb des Baums (das Tor erzwingt das) |
| `PII_HOLDOUT_KEY` | nirgends gesetzt, in keinem Workflow genannt | beim CI-Weg: Geheimnis einer Umgebung mit Pflichtfreigabe, und der Gate-Job muss dieser Umgebung zugeordnet werden |
| der Schluessel selbst | existiert nicht, wurde nirgends erzeugt oder abgelegt | 32 Byte erzeugen und **nur** auf dem gewaehlten Weg hinterlegen |
| `ci/eval/holdout.sha256` | fehlt; jede Oeffnung ohne ausdruecklichen Hash ist deshalb ein Fehler | nach dem Versiegeln des echten Holdouts mit dem sha256 des Archivs fuellen, vor der ersten Messung |
| `ci/eval/out/holdout-sealed/holdout.sealed` | existiert nicht; der Holdout ist noch nicht versiegelt | die 120 Dokumente versiegeln (D-04-03), Archiv nie committen |
| Gate-Job | nicht gebaut | ruft `key_from_environment()`, `pinned_digest()`, `open_sealed()` und `assert_only_aggregates()` in dieser Reihenfolge |

Der Code braucht fuer keinen der beiden Wege eine Aenderung: beide laufen durch dieselbe Funktion, dieselbe Pruefung und dasselbe Register.

## Issues Encountered

- **Zwei Tore der Vollsuite sind rot, und zwar fremdverschuldet.** `tests/test_public_artifacts.py::test_no_tracked_file_carries_a_secret` und `tests/test_public_texts.py::test_no_tracked_text_carries_a_dash_or_an_emoji` enden beide im selben `UnicodeDecodeError` ueber `%PDF-1.7`. Ursache: sieben liegengebliebene, nicht ignorierte PDF-Dateien `backend/exp_actual.pdf`, `exp_enc.pdf`, `exp_form.pdf`, `exp_gly.pdf`, `exp_mixed.pdf`, `exp_struct.pdf`, `exp_tou.pdf` aus einem parallel laufenden Plan; `tracked_files()` nimmt auch Unverfolgtes auf, und `.pdf` steht nicht in `BINARY_SUFFIXES`. Keine davon gehoert zu diesem Plan, keine wurde angefasst. Als Ersatznachweis liefen beide Torfunktionen ueber genau die vier Dateien dieses Plans: **keine Befunde, und beide Positivkontrollen feuern** (`private key`, `em dash`, `emoji`). Fuer den Owner: entweder die Dateien aufraeumen, oder `.pdf` zu `BINARY_SUFFIXES` legen, oder `backend/exp_*.pdf` ignorieren. Das ist eine Entscheidung ueber fremde Dateien und gehoert nicht in diesen Plan.
- **`ruff check ../ci` und `ruff format --check ../ci` sind rot in `ci/eval/match.py`** (RUF007 und eine Formatzeile), ebenfalls Plan 04-03 und im Fluss. Die beiden eigenen Dateien wurden einzeln geprueft und sind sauber.
- **Vollsuite:** `3411 passed, 217 skipped, 2 failed in 497s`. Die Grundlinie lag bei 3373 passed; der Zuwachs sind die 37 Tests dieses Plans und die Tests der Parallelplaene, die zwei Fehlschlaege sind die oben genannten fremden PDFs.

## Threat Model Coverage

| Threat | Umsetzung | Beleg |
|---|---|---|
| T-04-14 Holdout sickert in die Entwicklung | Verschluesselung, Pfad-Tor (AST plus Klartextsuche), Ausgabe-Tor, Register | `test_only_the_vault_itself_names_...`, `test_self_the_gate_fires_at_a_name_put_into_another_source`, `test_a_report_with_a_span_text_or_a_file_name_is_refused` |
| T-04-15 Holdout wird nach schlechtem Ergebnis still angepasst | sha256 vorab im Repo, AESGCM-Authentifizierung, Register nur wachsend | `test_a_flipped_bit_fails_authenticated_even_with_the_digest_followed_up`, `test_a_rebuilt_archive_with_other_additional_data_fails`, `test_has_only_grown_sees_a_deleted_or_changed_earlier_line` |
| T-04-16 Schluessel im Lauf-Log oder im Baum | nie protokolliert, kein Fingerabdruck seiner selbst, `.gitignore`, zwei getrennte Wege, Fehler bei beiden zugleich, Fehler bei einer Datei im Baum | `test_the_key_material_never_stands_in_a_message`, `test_a_key_file_inside_the_tree_is_refused_before_it_is_read`, `test_the_sealed_archive_and_a_key_file_are_barred_from_the_tree` |
| T-04-17 Oeffnung ohne Spur | genau eine Zeile je Oeffnung, keine Zeile bei einem Fehlschlag, Grund ist Pflicht | `test_every_opening_appends_exactly_one_line_with_the_prescribed_fields`, `test_an_opening_without_a_reason_is_refused` |

Kein neuer Angriffsgrund ueber das Register der Phase hinaus gefunden.

## Quality Gates

Im Ordner `backend`, vor dem GREEN-Commit:

| Tor | Ergebnis |
|---|---|
| `uv run pytest -q tests/test_holdout_seal.py tests/test_canary_hygiene.py` | 51 passed |
| `uv run pytest -q` (Vollsuite) | 3411 passed, 217 skipped, 2 failed (beide fremdverschuldet, siehe oben) |
| `uv run ruff check --no-cache ../ci/eval/holdout.py tests/test_holdout_seal.py` | All checks passed |
| `uv run ruff format --check --no-cache ../ci/eval/holdout.py tests/test_holdout_seal.py` | 2 files already formatted |
| `uv run ruff check --no-cache . ../ci` | 1 error, in der Fremddatei `ci/eval/match.py` |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings |
| `uv run vulture` | keine Meldung |
| Geheimnis-Tor ueber die eigenen vier Dateien, mit Positivkontrolle | keine Befunde, Kontrollen feuern |

## Acceptance Criteria

- `grep -rl "PII_HOLDOUT_KEY" ci backend` ausser den zwei erlaubten Dateien: nur `ci/eval/__pycache__/holdout.cpython-313.pyc` (Bauabfall, von `.gitignore` gesperrt), kein Quelltext
- `test ! -f ci/eval/holdout.sha256`: trifft zu
- kein Schluessel und kein Klartext in einer Zusicherung oder Meldung: gemessen, mit Positivkontrolle
- RED-Commit `aca0889` steht vor GREEN-Commit `56a4f63`

## Self-Check: PASSED

- `ci/eval/holdout.py` FOUND
- `backend/tests/test_holdout_seal.py` FOUND
- `.planning/holdout-openings.jsonl` FOUND
- Commit `aca0889` FOUND
- Commit `56a4f63` FOUND
