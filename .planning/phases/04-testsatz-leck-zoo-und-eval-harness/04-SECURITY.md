---
phase: 04
slug: testsatz-leck-zoo-und-eval-harness
status: blocked
threats_total: 80
threats_closed: 78
threats_open: 2
asvs_level: 1
block_on: high
register_authored_at_plan_time: true
created: 2026-12-25
audited_commit: 87d3585
branch: main (lokal, vier Commits vor origin/main 0a7c8e4, nicht gepusht)
audited_by: gsd-security-auditor
---

# Phase 04: Security

> Sicherheitsvertrag der Phase: Threat-Register, akzeptierte Restrisiken, Audit-Trail.
> Quelle des Registers sind die `<threat_model>`-Blöcke der 28 Pläne 04-01 bis 04-28 (Planungszeit).
> Geprüft wurde jede deklarierte Gegenmaßnahme am Code (Datei plus Zeile), am Test, am Workflow,
> am Lauf (Nummer) oder am wörtlichen Owner-Entscheid. Es wurde nicht nach neuen Schwachstellen gesucht.

**Pfadkürzel in dieser Datei:** `tests/` = `backend/tests/`, `wf/` = `.github/workflows/`,
`eval/` = `ci/eval/`, `annotate/` = `ci/annotate/`, `corpus/` = `ci/corpus/`, `zoo/` = `ci/zoo/`,
`M:` = Abschnitt in `04-MEASUREMENTS.json`, `AR:` = Abschnitt in `04-ACCEPTED-RISKS.md`.
Codezeilen beziehen sich auf den Arbeitsbaum vom 25.12.2026 (HEAD 87d3585; die vier Commits über
origin/main 0a7c8e4 fassen nur `.planning/` an).

**Zählung:** 80 eindeutige Threat-IDs: T-04-01 bis T-04-79 und T-04-SC, keine ID doppelt vergeben.
79 tragen die Disposition **mitigate**, eine (**T-04-39**) **accept**, keine **transfer**. Die Pläne
04-01 bis 04-23 tragen keine Severity-Spalte; für die Sperrzählung gilt dort fail-closed: eine
offene Bedrohung ohne Severity zählt wie `critical`. Die Pläne 04-24 bis 04-28 tragen `high` oder
`medium`. Sperrschwelle `block_on: high` (Vorgabe des Workflows, `.planning/config.json` setzt
keinen eigenen Wert), ASVS-Stufe 1. Die acht Einträge in `04-ACCEPTED-RISKS.md` sind bis auf
T-04-39 **Restwirkungen geminderter** Bedrohungen, keine Dispositionen des Registers. Endstand:
**78 CLOSED, 2 OPEN, beide sperrend** (T-04-14 ohne Severity, also fail-closed; T-04-77 `high`).

**Ein Befund, einmal gezählt:** Der Klartext-Weg in den Holdout über `holdout-plain` (Abschnitt
Open Threats) berührt T-04-14, T-04-17, T-04-52 und T-04-70. Er ist **einmal**, bei T-04-14,
gezählt, weil dort das Pfad-Tor die deklarierte Gegenmaßnahme ist, die diesen Ort nicht abdeckt.
T-04-17, T-04-52 und T-04-70 sind für ihre deklarierten Mechanismen (Register in `open_sealed`
und `regold.py`, getrennte Ordner, Owner-OK vor den Öffnungen der Pläne 04-26 und 04-27) belegt.

**Lage der Phase:** Auf f977376 sind alle sechs Workflows grün (04-28); der Gate-Lauf 51753899970
hat das Archiv vor dem Öffnen gewogen (`fetched.sealed: OK`, `GATE-ARCHIVE ... pinned=ok`) und mit
Positivkontrolle 2235 von 2235 gemessen. origin/main steht auf 0a7c8e4. Für diese Prüfung wurde
kein Holdout geöffnet, keine Schlüssel- und keine Env-Datei gelesen und keine Datei unter
`pii-testset/holdout-plain` oder `pii-merge-lauf2` gelesen; die Testsuite wurde nicht gestartet,
weil sie im Haupt-Checkout den Holdout-Klartext liest (T-04-14). Fremde Bytes wurden nur so
berührt: die öffentlichen Protokolle der Läufe 51753899970, 51590133236, 51512678632, 51741747554
und 51741747545 (lesend, mit eigenem Muster), die Metadaten der Umgebung `release-gate` und der
Releases über die GitHub-API, und je das erste KiB der beiden öffentlichen Release-Assets (Chiffrat).

---

## Schwerpunkte dieser Prüfung

| Schwerpunkt | Urteil | Beleg |
|---|---|---|
| Schlüsselhaltung des Holdouts | trägt | Nur `PII_HOLDOUT_KEY_FILE` oder `PII_HOLDOUT_KEY`; beide zugleich und keiner sind Fehler, eine Schlüsseldatei im Baum wird vor dem Lesen abgewiesen (`eval/holdout.py:86-89,187-220`); kein Material in einer Meldung (`tests/test_holdout_seal.py:305`). Nie im Repo: `.gitignore:28` (`ci/eval/out/`), dazu `*.sealed`, `*.key`, `*.holdoutkey`, `.env*`; `git ls-files` und die ganze Historie (`git log --all --diff-filter=A`) ohne Schlüssel-, Siegel-, Gold- oder Env-Datei. Das Geheimnis liegt nur in der Umgebung `release-gate` (API am 25.12.2026: Umgebungsgeheimnisse `PII_ANNOTATE_GEMINI_KEY`, `PII_ANNOTATE_OPENAI_KEY`, `PII_HOLDOUT_KEY`; Repo-Geheimnisse nur `APPSTORE_TOKEN`, `APP_PRIVATE_KEY`, `BACKEND_PRIVATE_KEY`). Nie im Log: in den drei Läufen mit Schlüssel kein 64-Hex-Wert außer Pins, Prüfsummen, uv-Cache-Schlüssel und Artefakt-Digest, kein 32-Byte-base64 |
| Öffnungsregister | trägt für jeden Weg über Tresor und `regold.py`, **nicht** für den Klartext-Weg | 15 Zeilen, nur gewachsen: neun Commits, jeder fügt nur Zeilen an (`git log -p`, 0 entfernte Zeilen), Stand 1, 3, 4, 8, 10, 11, 12, 14, 15 Zeilen. Je Öffnung genau eine Zeile in `open_sealed` (`eval/holdout.py:275-283`), Prüfung auf gemeinsamen Anfang (`:315-317`, angewandt in `eval/gate_run.py:184`, `annotate/remerge.py:381`, `annotate/holdout_run.py:393`, `eval/seal_holdout.py:370`), `regold.py` hängt vor dem ersten Lesen an (`corpus/regold.py:542-548`). Tests `tests/test_holdout_seal.py:332,354,365,669`. Lücke: das Lesen von `holdout-plain` durch die Testsuite hinterlässt keine Zeile (T-04-14) |
| Ausgabe-Tor | trägt | `assert_only_aggregates` vor jeder Ausgabe (`eval/holdout.py:323-355`, angewandt in `eval/run_baseline.py:605`, `annotate/remerge.py:688`, `corpus/regold.py:555`); der Holdout-Bericht trägt keine Tabellen, nur Besetzung (`eval/run_baseline.py:101,725-726`). Eigene Prüfung des Gate-Protokolls (398 Zeilen): 0 der 120 Holdout-Kennungen (Positivkontrolle gegen `eval/holdout_split.json` 120 von 120). Grenzen in den Hinweisen 2 und 4 |
| gate.yml | trägt | nur von Hand (`wf/gate.yml:19-29`), `contents: read` (`:31-32`), eine Gruppe ohne Abbruch (`:35-37`), Umgebung `release-gate` (`:43`), kein Token im Checkout (`:50`), Archiv mit `sha256sum -c` gegen den Pin VOR dem Öffnen (`:66-74`), Schlüssel nur im Messschritt (`:78-90`), Eingaben nur über `env`, nie in der Shell eingesetzt (`:68,83`). Umgebung laut API: Pflichtprüfer street1983nk, Zweigregel nur `main` |
| annotate.yml | trägt | wie gate.yml, dazu Pflichteingabe `max_usd` (`wf/annotate.yml:41-44`) bis in den Aufruf (`:104,111`), drei Geheimnisse nur im Messschritt (`:96-112`), Arbeits- und Ausgabeordner unter `RUNNER_TEMP` (`:89-92,108-110`); als Test gehalten (`tests/test_workflows.py:1955-2089`) |
| Kostenbremse | trägt | Deckel größer 0 und höchstens 17,50 $ (`annotate/ask_models.py:171,671-679`), vor jedem Aufruf "bisher plus Obergrenze über dem Deckel" (`:1145-1155`), nach jeder Antwort (`:1201-1202`), ein Deckel über dem Höchstwert wird vor dem Tresor abgewiesen (`tests/test_ci_annotate.py:2490`). Verbraucht 18,54 $ von 30 $ (AR-04-07) |
| remerge.py | trägt | kein Netz (Wiedergabe statt `ask_once`, `annotate/remerge.py:744`; Test mit scheiterndem Netz `tests/test_remerge.py:518`; Importtor `:554`), kein Modellschlüssel im Prozess (`annotate/remerge.py:335-337`), Wiegen vor dem Schlüssel (`:341-365,719-720`), Schlüssel einmal und danach aus der Umgebung entfernt (`:393-399`, Test `tests/test_remerge.py:425-426`), Klartext im Arbeitsordner auch nach Abbruch gelöscht (`annotate/remerge.py:770-772`, Test: Arbeitsordner leer) |
| seal_holdout.py | trägt bis auf den Klartext | kein Netzimport (Standardbibliothek und Tresor), Schlüssel bei `--reseal` nur über `key_from_environment`, nie erzeugt, genau einmal gefragt (`eval/seal_holdout.py:549-568`, Test `tests/test_holdout_seal.py:1133`). **Klartext gelöscht: nein, absichtlich.** Schritt 6 verschiebt die Holdout-Dokumente und ihr Gold nach `<testset>/holdout-plain/` (`eval/seal_holdout.py:26-32,456-486`); dort liegen heute 122 Dateien (nur gezählt). Das ist der offene Punkt T-04-14 |
| Fremdmodell-Lauf | trägt | Hinaus ging der Lesertext der 120 Holdout-Dokumente in Stücken bis 24.000 Zeichen mit dem Prompt `holdout.v1.txt`, sonst nichts (`annotate/ask_models.py:136,496-519`, `"store": false`), an `generativelanguage.googleapis.com` und `api.openai.com` (Allowlist, https, Port 443, auch für Weiterleitungen, `:274,444-472`). Tor je Datei: Manifestzeile, `public` true, `personal_data` in {none, officials_only}, Regel nachgerechnet, sha256 (`:384-420`). Manifest nachgezählt: alle 120 Holdout-Zeilen `public true`, `personal_data none`, `verbatim_share 0.0` (80 mit, 40 ohne `derivative_may_be_published`). Protokolle der Läufe 1 und 2: nur Kennungen und Zahlen (`ANNOTATE-READABLE`, `-GATE`, `-CALL`). Dazu die lokale Probe an drei Entwicklungsdokumenten, siehe Unregistered Flags |
| Release-Assets holdout-seal-1 und -2 | trägt | je genau ein Asset `holdout.sealed`; API-Digest `ea207833...eea7` (seal-1, gleich `previous_archive`) und `f0e9f00b...6ab8` (seal-2, gleich `eval/holdout.sha256`); das erste KiB beider Assets trägt keinen tar-Kopf (`ustar` 0 Treffer, Positivkontrolle an einem frischen tar 1 Treffer), druckbarer Anteil 36 und 41 Prozent wie bei Zufallsbytes. Format Nonce plus AESGCM mit fester Zusatzangabe (`eval/holdout.py:66,232-235`) |
| Owner-Entscheide vom 25.12.2026 | trägt, mit Hinweis 7 | alle acht AR-Einträge entschieden, je mit Wortlaut und Datum; AR-04-08 nicht angenommen, Folgeplan FP-2 vor Phase 5; das Release-Tor aus AR-04-06 steht in `.planning/ROADMAP.md:443` (Phase 15, Kriterium 6) und `.planning/REQUIREMENTS.md:131` (REL-05) |

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| PyPI, Debian -> Messbaum und Testabbild | vier neue Messpakete, qpdf und JRE nur in der Teststufe | Code |
| öffentliches Portal -> Erzeugerrechner | fremde Dateien, Weiterleitungen, Lizenzen | Quelldokumente |
| Quelle -> Bearbeitung -> Testsatz | ND-Klauseln und Personenbezug gelten gerade hier | Struktur, Kunstpersonen |
| Erzeugerprofil (LibreOffice) -> Rechner | Reste eingesetzter Personen im Profil | Kunstpersonen |
| fremde Zoo-Datei -> Nachweiskanal | Zip-Bombe, tiefe Verschachtelung, Zip-Slip, OCR ohne Ende | Verfügbarkeit |
| Nachweis -> Aussage | ein Kanal mit derselben Bibliothek wie der spätere Prüfer beweist nichts | Beweiskraft |
| Entwicklung -> Holdout | jeder Blick in den Holdout macht den Maßstab stumpf | Gold, Dokumente |
| Schlüsseldatei oder Umgebungsgeheimnis -> Prozess | nur der Tresor liest den Schlüssel, nie ein Agent, nie ein Protokoll | AES-Schlüssel |
| Gate- und Annotate-Job -> öffentliches Lauf-Log und Artefakt | nur Aggregate, nur Chiffrat | Zahlen, Prüfsummen |
| Repo -> zwei US-APIs | die einzige Stelle, an der Dokumenttext den Rechner verlässt | Lesertext der 120 Holdout-Dokumente |
| Modellantwort -> Goldstandard | eine übernommene Modellaussage kann eine Lücke in den Maßstab tragen | Spannen |
| Release-Asset -> Runner | vertraut wird dem Pin, nicht der Quelle | Chiffrat |
| Repo -> öffentlicher Zweig | Push nur nach Freigabe genau eines SHA, Autor street1983nk | Code, Planung, Register |
| Phasenabschluss -> Phasen 5 bis 8 | eine verschwiegene Lücke wandert mit | Klassentabelle, Kennzahlen |

---

## Threat Register

*Status: CLOSED / OPEN. Severity "ohne" heißt: im Plan nicht angegeben (Pläne 04-01 bis 04-23).*

### Pakete, Werkzeuge, Klassentabelle, Kennzahlen (04-01 bis 04-03)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-01 | Tampering | ohne | mitigate | Legitimitätstor vor dem ersten `uv add`, exakte Pins, Lock-Grenze, pip-audit | Belegtabelle mit Registry-Daten und OSV je Version und drei Owner-Entscheide (`04-01-SUMMARY.md:69-112`); Pins `backend/pyproject.toml:87,90,94,98`, Grenze `:135`; Tests `tests/test_dependencies.py:412,431`; pip-audit über beide Sätze `wf/security.yml:62,103,125` | CLOSED |
| T-04-02 | EoP | ohne | mitigate | qpdf und JRE nur in der Teststufe, docker.yml baut runtime | `backend/Dockerfile:170-191` (Stufe `test` nach `runtime`, zurück auf `USER 10001:10001`); Tests `tests/test_dockerfile.py:159,256,568,572`; `wf/docker.yml:86` `target: runtime` | CLOSED |
| T-04-SC | Tampering | ohne | mitigate | slopcheck plus Owner-Tor, kein Paket ohne Freigabe | Owner-Tor belegt (`04-01-SUMMARY.md:84,86,110`), die Abweichung von der Freigabetabelle ging an den Owner zurück. slopcheck selbst lief nicht (`RESEARCH.md:147`), ersetzt durch die Registry-Belegtabelle mit Alter, Releases, Abrufen, Quellrepo und OSV (Hinweis 11) | CLOSED |
| T-04-03 | Tampering | ohne | mitigate | binary-Zeilen vor der ersten Datei, sha256 nach dem Auschecken | `.gitattributes:28-31` (`*.pdf`, `*.docx`, `*.odt`, `*.p12` binary); Tests `tests/test_zoo_manifest.py:866,889` | CLOSED |
| T-04-04 | Info Disclosure | ohne | mitigate | fingerprint() als einziger Weg in eine Meldung, canary.sh als zweite Linie | `tests/zoo_markers.py:28` (fingerprint aus `index_markers`), AST-Tor `tests/test_zoo_manifest.py:354`; eigene Suche: 0 Kanarienwerte im Sandbox-Lauf 51741747554 (10.213 Zeilen) und in Python gates 51741747545, Positivkontrolle 1. Grenze der zweiten Linie: Hinweis 5 | CLOSED |
| T-04-05 | Repudiation | ohne | mitigate | geschlossene Klassentabelle, `--strict` nennt offene Klassen | `zoo/check_manifest.py:293-338` (`open: ... has no entry`); Tests `tests/test_zoo_manifest.py:182,199`; der strenge Lauf nennt genau Z07 (`04-GATE.md` Abschnitt 0), Restwirkung AR-04-08 | CLOSED |
| T-04-06 | Repudiation | ohne | mitigate | unscharfer Abgleich mit Joker, Positivkontrolle vor jeder Kennzahl | `eval/match.py:21-23,114-118`; `eval/metrics.py:269-275` (`_require_control` vor `leak_rate`, `recall_overlap`, `recall_exact`, `:282-356`); Tests `tests/test_eval_metrics.py:270`, `tests/test_eval_match.py:170` | CLOSED |
| T-04-07 | Repudiation | ohne | mitigate | Wilson, Zustand zu_wenig unter 30, Bootstrap über Dokumente | `eval/metrics.py:58-61,194-195,398,410`; Tests `tests/test_eval_metrics.py:175,358,474` | CLOSED |
| T-04-08 | Info Disclosure | ohne | mitigate | Fingerabdrücke in Meldungen | `eval/match.py:109-111`, `eval/run_baseline.py:286,296`; Tests `tests/test_eval_match.py:302`, `tests/test_eval_metrics.py:282`. Grenze im Fehlerpfad des Gates: Hinweis 2 | CLOSED |

### Namen und öffentliche Quellen (04-04, 04-05)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-09 | Repudiation | ohne | mitigate | Quelle je Zeile, Mindestbesetzung je Gruppe, Schwierigkeitsmerkmale | `corpus/names.py:40,46-47,69-131` (geschlossene Listen, jede Abweichung ValueError); `corpus/name_origins.csv` 845 Zeilen mit Quelle und Lizenz je Zeile; Restwirkung AR-04-03 | CLOSED |
| T-04-10 | Tampering | ohne | mitigate | Lizenzbeleg mit Wortlaut vor der Nutzung, Rückfall CC0 | OSF CC BY 4.0, abgerufen 18.12.2026 (`04-04-SUMMARY.md`, AR-04-03); `corpus/names.py:115-116` nimmt nur `CC-BY-4.0` und `CC0-1.0` | CLOSED |
| T-04-11 | Tampering | ohne | mitigate | fester sha256 und Größe, tmp plus os.replace, Hash bei jedem Lauf | `corpus/fetch_public.py:165-166,244,255,265,277-279`; `corpus/sources.json` mit 29 sha256; Tests `tests/test_ci_corpus_sources.py:290,378,426,446,551` | CLOSED |
| T-04-12 | Info Disclosure | ohne | mitigate | Feld derivative_may_be_published, Tor in 04-09 und 04-16, Stufe C nie im Repo | `corpus/sources.json:5`; Regel nachgerechnet `annotate/ask_models.py:384-396`; Tests `tests/test_build_testset.py:698,744`, `tests/test_ci_corpus_budget.py:260`; Restwirkung AR-04-06 | CLOSED |
| T-04-13 | Info Disclosure | ohne | mitigate | Feld personal_data, Tor vor dem Fremdmodell-Lauf, Kunstpersonen | `corpus/sources.json:6`; Tor `annotate/ask_models.py:129,407-409`; alle 120 Holdout-Zeilen von `corpus/local_manifest.json` tragen `personal_data none` (nachgezählt); Restwirkung AR-04-06 | CLOSED |

### Tresor des Holdouts (04-06)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-14 | Info Disclosure | ohne | mitigate | Pfad-Tor per AST, Ausgabe-Tor, Öffnungsregister, Verschlüsselung | Für den Weg über das Archiv vollständig: AESGCM `eval/holdout.py:232-283`, Ausgabe-Tor `:323-355`, Register `:289-312`, Pfad-Tor `tests/test_holdout_seal.py:472,483,496`. **Das Pfad-Tor kennt nur `PII_HOLDOUT_KEY_FILE`, `PII_HOLDOUT_KEY` und `holdout-sealed` (`eval/holdout.py:80,89`), nicht den Klartext-Ort `holdout-plain`, den vier Tests standardmäßig lesen.** Siehe Open Threats | **OPEN** |
| T-04-15 | Tampering | ohne | mitigate | sha256 vor der Messung im Repo, AESGCM, nur wachsendes Register | Pin vor dem Öffnen `eval/holdout.py:142-157,258-264`; Festlegung in 2cb5e62 (ea207833) und 7a7e6f5 (f0e9f00b) vor den Läufen; Tests `tests/test_holdout_seal.py:120,137,151,184,213`. Die Neuversiegelung in 04-26 war nicht still: Owner-OK, neuer Pin, `previous_archive`, Dokumente 120 von 120 gleich | CLOSED |
| T-04-16 | Info Disclosure | ohne | mitigate | Schlüssel nie protokolliert, .gitignore, zwei Wege, Fehler bei beiden | `eval/holdout.py:200-220` (beide: `KeyAmbiguous`, keiner: `KeyNotAvailable`), `:190-194` (Datei im Baum); `.gitignore` mit `*.key`, `*.holdoutkey`, `*.sealed`, `ci/eval/out/`, `.env*`; Tests `tests/test_holdout_seal.py:225,248,264,275,305,512`; Historie ohne Schlüsseldatei | CLOSED |
| T-04-17 | Repudiation | ohne | mitigate | genau eine Registerzeile je Öffnung, Prüfung auf gemeinsamen Anfang | `eval/holdout.py:275-283,315-317`; Prüfung in allen vier Öffnern (siehe Schwerpunkte); Tests `tests/test_holdout_seal.py:96,332,354,365,669`; Register 15 Zeilen, nur gewachsen. Der Klartext-Weg ist bei T-04-14 gezählt | CLOSED |

### Nachweiskanäle und Bericht (04-07, 04-08)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-18 | DoS | ohne | mitigate | Tiefen- und Größengrenze, Zip-Slip, Tesseract mit Zeitgrenze und Prozessgruppe | `zoo/proof.py:107-115,303-310,332,368-380`, OCR `:127,1383-1387,1454` (`start_new_session`, `killpg`); Tests `tests/test_zoo_class_proof.py:484,504` | CLOSED |
| T-04-19 | Repudiation | ohne | mitigate | kein einziger libqpdf-Kanal, zweiter Kanal Pflicht, kein pikepdf | Tests `tests/test_zoo_class_proof.py:1502,1532`; Importsperre `tests/test_zoo_independence.py:49`; Restwirkung AR-04-04 | CLOSED |
| T-04-20 | Repudiation | ohne | mitigate | zweite Suche ohne XML-Marken, Meldung split_runs | `zoo/proof.py:41-43,298`; Tests `tests/test_zoo_class_proof.py:469,476` | CLOSED |
| T-04-21 | Info Disclosure | ohne | mitigate | Prüfung der Berichtsstruktur vor jeder Ausgabe, eingeschmuggelte Spanne | Tests `tests/test_eval_report.py:602,617,642`; Tor des Tresors im Grundlauf `eval/run_baseline.py:605-608`. Grenze: Hinweis 4 | CLOSED |
| T-04-22 | Repudiation | ohne | mitigate | Schwelle 30 als zu_wenig, Soll gegen Ist, Lücken ausgewiesen | Tests `tests/test_eval_report.py:310,369,437`; `eval/metrics.py:58,194-195` | CLOSED |

### Testsatz und Bau des Zoos (04-09 bis 04-13)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-23 | Info Disclosure | ohne | mitigate | Zeilenprüfung gegen die Namensliste der Quelle, Abbruch | strenger als geplant: das Wortschatz-Tor bricht bei jedem Wort ab, das weder Vorlage noch Kunstwert ist, `verbatim_share` gemessen 0,0; Tests `tests/test_build_testset.py:504,516,525` | CLOSED |
| T-04-24 | Info Disclosure | ohne | mitigate | Verzeichnisdurchgang, Ablage außerhalb, Manifest ohne Gold-Text | Tests `tests/test_build_testset.py:698,736,744,753` | CLOSED |
| T-04-25 | Repudiation | ohne | mitigate | Gold in Kopfzeile, Fußnote, Anlagenverzeichnis, zwei Fremdmodelle | Test `tests/test_build_testset.py:463`; Gegenprobe Lauf 2: 2231 von 2232 verorteten Gold-Stellen nennt mindestens ein Modell (`04-GATE.md` 3.4); Restwirkung AR-04-06 | CLOSED |
| T-04-26 | Info Disclosure | ohne | mitigate | Profil je Auftrag in tmp, Löschen, Prüfung | `corpus/build_testset.py:1227-1235,1250,1263-1264` (Löschen geprüft, sonst Abbruch); Test `tests/test_build_testset.py:563` | CLOSED |
| T-04-27 | Repudiation | ohne | mitigate | Rezept-Treue je Lauf, soffice-Version als Messzeile, soffice_gate | Messzeile `l_04_zoo_stage_a_tools` (M:, vier Fundstellen); `ci/soffice_gate.py`; Test `tests/test_container_zoo_build.py:635`; `wf/sandbox.yml` Schritt "Build the leak zoo, stage A" | CLOSED |
| T-04-28 | Tampering | ohne | mitigate | normalise false für Z05 und P2, Abbruch beim Versuch | `zoo/build_ci.py:848-858,1074`; Tests `tests/test_container_zoo_build.py:141,158`, `tests/test_zoo_acrobat.py:439` | CLOSED |
| T-04-29 | Info Disclosure | ohne | mitigate | nur Fingerabdrücke, canary.sh | Test `tests/test_container_zoo_build.py:214`; eigene Suche im Sandbox-Lauf 51741747554 (70 ZOO-Zeilen, 0 Kanarienwerte). Grenze: Hinweis 5 | CLOSED |
| T-04-30 | Repudiation | ohne | mitigate | Herstellungsprotokoll mit Build, System, Datum, Rezept | Tests `tests/test_zoo_acrobat.py:510,533`; Word-Build 16.0.20625.20232 je Eintrag; Restwirkung AR-04-04 | CLOSED |
| T-04-31 | Repudiation | ohne | mitigate | Kreuztest beider Dateien durch denselben Kanal, benannter Befund | Test `tests/test_zoo_cross_phase3.py:130` (zwei echte Befunde als CrossFinding); Restwirkung AR-04-04 | CLOSED |
| T-04-32 | Tampering | ohne | mitigate | binary-Zeilen, sha256 im Test | `.gitattributes:28-30`; Tests `tests/test_zoo_stage_b.py:176,355,446` | CLOSED |
| T-04-33 | Repudiation | ohne | mitigate | echte EN- und FR-Strukturen, sprachrichtige Kennziffern, Gegenkontrolle | Tests `tests/test_build_testset_multilingual.py:612,628,635` | CLOSED |
| T-04-34 | Repudiation | ohne | mitigate | Schwelle 30 je Zelle, Zellen darunter benannt | Tests `tests/test_build_testset_multilingual.py:523,902,922` | CLOSED |
| T-04-35 | Spoofing | ohne | mitigate | Release-Asset mit sha256 und Host, Owner-Tor | Werkzeug entfallen: D-04-02 ersetzte JSignPdf durch Acrobat, es wurde nie bezogen (`04-13-SUMMARY.md:185,362`); die geschlossene Werkzeugliste hält es draußen (`tests/test_zoo_manifest.py:134-138`); im Baum kein Binary und kein Abruf | CLOSED |
| T-04-36 | Repudiation | ohne | mitigate | beide Fälle als Pflichttest, Gegenkontrolle exakt, Positivkontrolle | Tests `tests/test_zoo_positive_controls.py:154,169,292,345` | CLOSED |
| T-04-37 | Repudiation | ohne | mitigate | Revisionszählung vor und nach dem Signieren | gemessen statt angenommen: die erste Acrobat-Signatur hängt nicht an, die zweite schon (`04-13-SUMMARY.md:289-290,363`); Tests `tests/test_zoo_acrobat.py:933,951` | CLOSED |

### Ersatzprüfung, Acrobat, Korpusgrenze (04-14 bis 04-16)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-38 | Repudiation | ohne | mitigate | Grenzen wörtlich im Rezept und als AR-04-01 | AR-04-01 mit sieben Grenzen und Bedingung (vor Phase 12); `zoo/recipes/z09_mrc.md`; Tests `tests/test_zoo_mrc.py`, `tests/test_container_zoo_mrc.py` | CLOSED |
| T-04-39 | Info Disclosure | ohne | **accept** | kein Gerät (D-04-01), angenommen bis zur Beschaffung | Accepted Risks Log unten, AR-04-01, Owner-Entscheid 25.12.2026 "Ok" | CLOSED |
| T-04-40 | Repudiation | ohne | mitigate | Protokoll je Handgriff, Version, Build, sha256 | `zoo/recipes/acrobat.md`; Tests `tests/test_zoo_acrobat.py:510,521`; Restwirkung AR-04-02 | CLOSED |
| T-04-41 | Repudiation | ohne | mitigate | Verbot des Nachbaus | Test `tests/test_zoo_acrobat.py:582` (Wörter "Kein Nachbau" und "T-04-41" im Rezept); Restwirkung AR-04-02 | CLOSED |
| T-04-42 | Tampering | ohne | mitigate | Budget als Konstante, Test über drei Summen | Test `tests/test_ci_corpus_budget.py:233`; gemessen 881.809, 486.107 und 1.367.916 Byte (`04-GATE.md` Abschnitt 4) | CLOSED |
| T-04-43 | Info Disclosure | ohne | mitigate | nur selbst verfasste Strukturen, Test gegen Stufe C, Lizenz je Datei | Tests `tests/test_ci_corpus_budget.py:253,260` | CLOSED |

### Fremdmodell-Lauf (04-17, 04-20)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-44 | Info Disclosure | ohne | mitigate | Tor auf public und personal_data, sha256, Hostbegrenzung, Kunstpersonen | `annotate/ask_models.py:274,384-420,444-472`; Tests `tests/test_ci_annotate.py:441,464,517,617,621,630,1284`; Manifest 120 von 120 `public true`, `personal_data none`. Dritter Host in der lokalen Probe: Unregistered Flags | CLOSED |
| T-04-45 | Info Disclosure | ohne | mitigate | Schlüssel nur aus der Umgebung, nie protokolliert, nur im Job der Umgebung | `annotate/ask_models.py:946-947`; `wf/annotate.yml:100-101` (nur im Messschritt); Tests `tests/test_workflows.py:1959,2010`, `tests/test_ci_annotate.py:584,2080`; Protokolle der Läufe 1 und 2: je 6 maskierte Zeilen, Schlüsselprüfung nur mit Modellname und `result=ok` | CLOSED |
| T-04-46 | Repudiation | ohne | mitigate | Konstruktionsgold als Hauptquelle, Übereinstimmungsrate mit Warnung, Owner-Stichprobe | `04-ANNOTATION.md` Abschnitt 4 (60 Fälle, vom Owner am 25.12.2026 bestätigt, `:102`); Restwirkung AR-04-05 | CLOSED |
| T-04-47 | Repudiation | ohne | mitigate | finish_reason und truncated werten, Lauf gilt als fehlgeschlagen | `annotate/ask_models.py:582-611`; Tests `tests/test_ci_annotate.py:823,835,2409,2441,2461`; Lauf 1 als Fehlschlag gezählt (AR-04-07) | CLOSED |
| T-04-53 | Repudiation | ohne | mitigate | zwei Modelle, Owner-Stichprobe, Kanarienabgleich | `04-ANNOTATION.md:78-102` (Stichprobe; Präfix 0 Mal in 1136 Kandidaten und 423 Widersprüchen); G-1 bis G-5 in 04-24 bis 04-27 geschlossen | CLOSED |
| T-04-54 | Info Disclosure | ohne | mitigate | Aggregat im Log, Vorlage nur lokal, Ausgabe-Tor | eigene Prüfung der Protokolle 51590133236 und 51512678632: nur Zeilen `ANNOTATE-*` mit Kennung und Zahlen; die 120 Kennungen sind über `eval/holdout_split.json` ohnehin öffentlich; das Artefakt trägt den Lauf nur versiegelt (`annotate/holdout_run.py:342`) | CLOSED |
| T-04-55 | Tampering | ohne | mitigate | SHA256SUMS je Lauf, Hash des Laufordners im Repo | `annotate/runs.sha256` (db22d94a für run.sealed, 74a04031 für SHA256SUMS, Commit 1f11b10), gleich den Werten im Protokoll von 51590133236 (`ANNOTATE-SEALED`); Tests `tests/test_ci_annotate.py:1059,1078,1139`; Restwirkung AR-04-05 | CLOSED |

### CI-Beleg, Siegel, Gate, Trockenlauf (04-18, 04-19, 04-23)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-48 | Repudiation | ohne | mitigate | Container auf amd64 und arm64, Messzeilen je Architektur, Lauf-URL | M: `arch` amd64 und arm64, `run_url` auf Lauf 51358712064 (S1) | CLOSED |
| T-04-49 | Info Disclosure | ohne | mitigate | nur Fingerabdrücke, canary.sh | wie T-04-29; Grenze Hinweis 5 | CLOSED |
| T-04-50 | EoP | ohne | mitigate | Geheimnis nur in der Umgebung mit Pflichtfreigabe, Workflow-Test | API 25.12.2026: `release-gate` mit `required_reviewers` street1983nk und Zweigregel `main`; das Geheimnis liegt nur dort, nicht auf Repo-Ebene; Tests `tests/test_workflows.py:1784,1790,1810,1829`. Hinweis 6 | CLOSED |
| T-04-51 | Tampering | ohne | mitigate | sha256 vor jeder Messung, AESGCM, wachsendes Register | wie T-04-15; `eval/seal_holdout.py:324-344` (gekipptes Bit, fremder Hash, keine Zeile bei Abweisung) | CLOSED |
| T-04-52 | Info Disclosure | ohne | mitigate | getrennte Verzeichnisse, Disjunktheitstest, Pfad-Tor | `eval/seal_holdout.py:456-486`; Tests `tests/test_holdout_seal.py:590,640`, `tests/test_ci_corpus_budget.py:874`. Das Pfad-Tor deckt `holdout-plain` nicht ab: bei T-04-14 gezählt | CLOSED |
| T-04-61 | Repudiation | ohne | mitigate | Push-Tor vor 04-20, grüne Läufe auf dem SHA | a13607f, alle sechs Workflows success (`04-23-SUMMARY.md:54`), vor Lauf 1 am 24.12.2026 | CLOSED |
| T-04-62 | Info Disclosure | ohne | mitigate | Lauf ohne Schlüssel, Protokollprüfung, Register vorher gleich nachher | Lauf 51487698960: `GATE-REFUSED reason=KeyNotAvailable`, 0 Artefakte, Register 1 gleich 1 (`04-23-SUMMARY.md:105-110`). Der Name der Variablen steht im Protokoll; er ist öffentlicher Inhalt von gate.yml (`04-23-SUMMARY.md:139-141`) | CLOSED |

### Phasentor und Grundlauf (04-21, 04-22)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-56 | Repudiation | ohne | mitigate | check_manifest --strict als Test, Torbericht, offener Entscheid sperrt | Tests `tests/test_zoo_manifest.py:799,809,818` (genau Z07 offen, jede weitere Lücke rot); `04-GATE.md`; Entscheid AR-04-08 gefallen | CLOSED |
| T-04-57 | Repudiation | ohne | mitigate | je Eintrag wörtlicher Owner-Entscheid mit Datum, Bedingung | `04-ACCEPTED-RISKS.md` AR-04-01 bis AR-04-08 je mit Wortlaut, Datum 25.12.2026 und Bedingung für Neubewertung. Form des Entscheids: Hinweis 7 | CLOSED |
| T-04-58 | Repudiation | ohne | mitigate | Grundlauf mit zwei Basislinien und Obergrenze, Artefakt, Zahlen im Torbericht | `04-BASELINE.json`; `wf/python.yml:120-135`; `04-GATE.md` 3.1 | CLOSED |
| T-04-59 | Repudiation | ohne | mitigate | Obergrenze mit Recall 1,0, Positivkontrolle mit Exit 2 | `eval/run_baseline.py:690-691`; Tests `tests/test_eval_baseline.py:248,417,428` | CLOSED |
| T-04-60 | Info Disclosure | ohne | mitigate | Aggregatprüfung vor dem Schreiben, Test gegen Gold-Texte im Artefakt | `eval/run_baseline.py:591-609`; Tests `tests/test_eval_baseline.py:550,563,633` | CLOSED |

### Gold der Form 2 (04-24, 04-25)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-63 | Tampering | high | mitigate | Ausschluss A mit Gegenkontrolle, TRAP_KINDS per Test, Mutationsprobe A | `corpus/build_testset.py:1874-1965`; Tests `tests/test_gold_occurrences.py:473,485,495,506`; Mutation "A aus" mit 2 roten Tests (`04-24-SUMMARY.md:89-100`) | CLOSED |
| T-04-64 | Repudiation | high | mitigate | alte Form Byte für Byte, sha256 je Datei vor und nach, AST-Test ohne Schreibaufruf | `corpus/regold.py:551-554`; Tests `tests/test_gold_occurrences.py:224,840,989,1261` | CLOSED |
| T-04-65 | Info Disclosure | medium | mitigate | Protokoll nur Kennung und Zahlen, Fingerabdrücke, Holdout nicht gelesen | `corpus/regold.py:555,578-583`; Test `tests/test_gold_occurrences.py:840`; Vollsuite mit leerem `PII_TESTSET_DIR` (`04-24-SUMMARY.md:145-149`) | CLOSED |
| T-04-66 | Tampering | medium | mitigate | F3 mit Schwelle 8, short_unmarked, Mutationsprobe F3 | `corpus/build_testset.py:176,1559-1560,1850-1851`; Tests `tests/test_gold_occurrences.py:449,548`; Mutation "F3 aufgehoben" mit 2 roten Tests | CLOSED |
| T-04-67 | Tampering | high | mitigate | E2 aus Originalwert und Leseform, Gegenkontrolle | `eval/run_baseline.py:448-451`; Tests `tests/test_eval_baseline.py:380,393`; Mutation M7 mit 2 roten Tests (`04-25-SUMMARY.md:119-130`) | CLOSED |
| T-04-68 | Repudiation | high | mitigate | sha256 je Datei vor und nach, git diff --quiet, Test | Tests `tests/test_ci_corpus_budget.py:386`, `tests/test_gold_occurrences.py:814`; `git diff --quiet -- ci/corpus/ci_corpus` Exit 0 (`04-25-SUMMARY.md:145`) | CLOSED |
| T-04-69 | Tampering | medium | mitigate | Toleranz nur an der erwarteten Stelle, zwei Kandidaten, read_deviations | `corpus/build_testset.py:1547,1754,2003`; Tests `tests/test_gold_occurrences.py:657,672,700,716`; Mutationen M2, M5, M6 | CLOSED |

### Neues Siegel, Neuauswertung, drittes Push-Tor (04-26 bis 04-28)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-70 | Info Disclosure | high | mitigate | blocking-human, regold hängt die Zeile vor dem Lesen an, Probeöffnung, Register nur wachsend, Zielstand 12 | Owner-OK wörtlich (`04-26-SUMMARY.md:65-74`); `corpus/regold.py:532-533,542-548`; Tests `tests/test_gold_occurrences.py:1214,1242`; Register nach dem Plan bei 12 Zeilen (Zeilen 11 und 12). Die Lesewege der Testsuite sind bei T-04-14 gezählt | CLOSED |
| T-04-71 | EoP | high | mitigate | --reseal nur über key_from_environment, keine Erzeugung, Owner fährt den Befehl | `eval/seal_holdout.py:549-568` (`--key-file` zusammen mit `--reseal` bricht ab, `:564-565`); Tests `tests/test_holdout_seal.py:1100,1114,1133`; der Owner fuhr den Befehl, der Ausführer setzte die Variable nie (`04-26-SUMMARY.md:76`) | CLOSED |
| T-04-72 | Tampering | high | mitigate | sha256 120 von 120 vor dem Siegel, Abbruch, Test | `eval/seal_holdout.py:571-578` vor `:585`; Tests `tests/test_holdout_seal.py:1197`, `tests/test_build_testset.py` (`HOLDOUT_ROWS_WITHOUT_COUNTS`) | CLOSED |
| T-04-73 | Repudiation | medium | mitigate | altes Archiv mit sha256-Namen, previous_archive, holdout-seal-1 bleibt | `eval/holdout_split.json:272-276`; lokal `holdout.ea207833a430.sealed` (14.745.628 Byte, gitignoriert über `.gitignore:28`); Release holdout-seal-1 mit Digest `ea207833...eea7` (API 25.12.2026) | CLOSED |
| T-04-74 | Repudiation | high | mitigate | run.sealed und SHA256SUMS vor dem Schlüssel gewogen, Bindung 120 von 120 | `annotate/remerge.py:341-365,402-422,719-723`; Tests `tests/test_remerge.py:591,673,688,710,729`; Mutationen M1 bis M5 (`04-27-SUMMARY.md:149-160`) | CLOSED |
| T-04-75 | Info Disclosure | high | mitigate | Log nur Aggregat, Vorlage nur außerhalb des Baums mit sha256 | `annotate/remerge.py:321-324,686-696,699-714`; Test `tests/test_remerge.py:406` (Log ohne vorbereitete Werte mit Positivkontrolle, Vorlage nur im Ausgabeordner) | CLOSED |
| T-04-76 | Tampering | medium | mitigate | replay statt ask_once, AST-Test ohne Netzimporte, scheiterndes ask_once, keine Modellschlüssel | `annotate/remerge.py:335-337,744`; Tests `tests/test_remerge.py:518,554,635` | CLOSED |
| T-04-77 | Repudiation | high | mitigate | blocking-human mit genau einem SHA, Commit-Liste und Autorzeilen | f977376 wörtlich freigegeben (`04-28-SUMMARY.md:72`). **origin/main steht aber auf 0a7c8e4, vier Commits über dem freigegebenen SHA, ohne niedergeschriebene Freigabe.** Siehe Open Threats | **OPEN** |
| T-04-78 | Tampering | high | mitigate | anonymer Download gegen den Pin, gate.yml wiegt vor dem Öffnen | `wf/gate.yml:66-74`; zweite Linie `eval/holdout.py:258-264`, Tests `tests/test_holdout_seal.py:151,842`; Asset-Digest gleich Pin (API), erstes KiB ohne tar-Kopf; Protokoll 51753899970 mit `fetched.sealed: OK`. Hinweis 3 | CLOSED |
| T-04-79 | Info Disclosure | high | mitigate | Aggregat-Ausgabe von gate_run.py, Protokollprüfung mit eigenem Muster | `eval/gate_run.py:168-218`; eigene Prüfung von 51753899970 (398 Zeilen): 0 Holdout-Kennungen, 3 verschiedene 64-Hex-Werte (Pin, uv-Cache-Schlüssel, Artefakt-Digest), 4 maskierte Zeilen, kein 32-Byte-base64. Hinweis 2 | CLOSED |

---

## Accepted Risks Log

Die Owner-Entscheide stehen vollständig und wörtlich in `04-ACCEPTED-RISKS.md` (acht Einträge).
Nur **T-04-39** trägt im Register die Disposition `accept`; die übrigen Einträge sind Restwirkungen
geminderter Bedrohungen. Wortlaut des Owners am 25.12.2026: "Ok" auf die Sammelvorlage, dazu "Ja"
auf die Nachschärfung von AR-04-06 zum harten Release-Tor.

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| AR-04-01 | T-04-38, **T-04-39** | MRC nur ersatzweise geprüft, kein Gerätekauf; vor Phase 12 wird ein Kanarienblatt einmal gescannt, die Datei bleibt außerhalb des Repos | Owner ("Ok") | 25.12.2026 |
| AR-04-02 | T-04-40, T-04-41 | Acrobat-Verhalten außerhalb der Runde vom 22.12.2026; drei Befunde sind Pflichtpunkte der Phase 5 | Owner ("Ok") | 25.12.2026 |
| AR-04-03 | T-04-09, T-04-10 | Namensherkunft mit zwei Stärken, je Zeile ausgewiesen | Owner ("Ok") | 25.12.2026 |
| AR-04-04 | T-04-19, T-04-30, T-04-31 | Werkzeugannahmen A1 bis A3 nur teilweise bestätigt; Z02 bekommt in Phase 5 einen Wert im `/ActualText` | Owner ("Ok") | 25.12.2026 |
| AR-04-05 | T-04-46, T-04-55 | das Vorschaumodell kann verschwinden; der Maßstab ruht auf dem eingefrorenen Lauf 2 | Owner ("Ok") | 25.12.2026 |
| AR-04-06 | T-04-12, T-04-13, T-04-25 | Stufe C fehlt, angenommen nur bis zum harten Release-Tor: kein Store-Release ohne bestandene lokale Messung mit echtem Material, Leckrate 0 | Owner ("Ok", dann "Ja") | 25.12.2026 |
| AR-04-07 | T-04-47 | Kosten 18,54 $ von 30 $; jeder weitere bezahlte Lauf braucht Probe, Bremse und eigenen Entscheid | Owner ("Ok") | 25.12.2026 |
| AR-04-08 | T-04-05, T-04-56 | **kein Restrisiko, sondern Folgeplan FP-2 vor Phase 5:** Z07 bekommt seinen Manifest-Eintrag; bis dahin hält `OPEN_WITH_OWNER_DECISION` Z07 als einzige offene Klasse | Owner ("Ok", nicht angenommen) | 25.12.2026 |

*Die Bedingungen für Neubewertung stehen je Eintrag in `04-ACCEPTED-RISKS.md`. An Phase 5 gebunden
sind AR-04-02, AR-04-04 und AR-04-08, an Phase 12 AR-04-01 und AR-04-06, an Phase 15 AR-04-06, an
jeden neuen bezahlten Lauf AR-04-05 und AR-04-07.*

---

## Open Threats

Beide offenen Punkte sperren den Phasenabschluss. T-04-14 ist eine Lücke am Mechanismus selbst
(ein ungeschützter zweiter Zugang zum Holdout); T-04-77 ist ein fehlender Nachweis und ohne
Code-Änderung zu schließen.

| Threat ID | Category | Was fehlt | Gesucht in | Abhilfe |
|-----------|----------|-----------|-----------|---------|
| **T-04-14** | Info Disclosure (Severity ohne, fail-closed kritisch) | Seit 04-19 liegt der Holdout ein zweites Mal vor, **unverschlüsselt**: `eval/seal_holdout.py:456-486` verschiebt die 120 Dokumente und ihr Gold nach `<testset>/holdout-plain/` und löscht nichts (heute 122 Dateien unter `C:\Users\Student\pii-testset\holdout-plain`, nur gezählt). Das Pfad-Tor schützt nur `PII_HOLDOUT_KEY_FILE`, `PII_HOLDOUT_KEY` und `holdout-sealed` (`eval/holdout.py:80,89`); `holdout-plain` steht ungeprüft in drei ci-Modulen und sieben Testmodulen. Vier Tests lesen Holdout-Klartext, sobald der lokale Testsatz am Standardort liegt (`REPO_ROOT.parent/pii-testset`, also im Haupt-Checkout auf dem Rechner des Owners): `tests/test_build_testset.py:842` (liest und hasht jedes Holdout-Dokument über `_located`, `:863-871`), `:884` (liest `holdout-gold.jsonl` samt Werten über `_gold_lines`, `:874-881`), `:987` im Fall `holdout` (liest `holdout-gold.jsonl`), `tests/test_build_testset_multilingual.py:824` (vergleicht das deutsche Gold samt Feld `text`, also auch die Werte der 72 deutschen Holdout-Dokumente; scheitert der Vergleich in `:863`, druckt pytest die Listen mit den Werten ins Terminal) und `:965`. Keiner dieser Lesewege fragt nach einem OK oder schreibt eine Registerzeile. Einziger Schutz ist eine Gewohnheit aus 04-24 (Abweichung 3: Vollsuite mit `PII_TESTSET_DIR` auf leerem Ordner), die in keiner conftest, keinem Workflow und keiner Projektregel steht. Öffnungen über die Testsuite erschienen im Register nie | `eval/holdout.py:80-89`; `tests/test_holdout_seal.py:458-506`; die vier Tests; `backend/tests/conftest.py` und `backend/pyproject.toml` (kein `PII_TESTSET_DIR`); `wf/python.yml`; `04-19-SUMMARY.md:173,197`; `04-24-SUMMARY.md:145-149` | (1) Die Lese-Helfer der vier Tests lesen nur den Entwicklungsteil (`documents/`, `gold.jsonl`); den Holdout prüfen schon `seal_holdout.py` beim Siegeln (sha256 120 von 120, Form 2) und der Gate-Lauf. Wer den Holdout-Teil dennoch prüfen will, braucht ein ausdrückliches Opt-in, das vor dem ersten Lesen eine Registerzeile anhängt wie `corpus/regold.py:542-548`. (2) Ein zweites Pfad-Tor für `holdout-plain` (und `holdout-gold`) mit benannter Erlaubnisliste (`seal_holdout.py`, `regold.py`, `local_manifest.py`) und Positivkontrolle, nach dem Muster `tests/test_holdout_seal.py:472-506`. (3) Vom Owner zu entscheiden: `holdout-plain` nach dem Siegel löschen und Nachzüge wie `annotate/remerge.py:726-772` aus dem geöffneten Archiv in einem Temporärordner fahren. Danach `/gsd-secure-phase 4` erneut |
| **T-04-77** | Repudiation (high) | Die Gegenmaßnahme lautet "Freigabe für genau einen SHA". Freigegeben ist wörtlich f977376 (`04-28-SUMMARY.md:72`). origin/main steht heute auf **0a7c8e4**, gepusht am 25.12.2026 um 08:39 UTC (Push-Läufe ab 51756715182), also vier Commits über dem freigegebenen SHA: 149bd7c (Registerzeile 15), 691d27f (Messdatei), 73a24e4 (SUMMARY, STATE, ROADMAP) und 0a7c8e4 (SUMMARY). `04-28-SUMMARY.md:157` sagt nur, dass die Hauptsitzung den Owner fragt; in keiner Phasendatei und nicht in `STATE.md` steht ein Wortlaut für diesen Push. Die Autorzeilen tragen: 4 von 4 street1983nk, keine Trailer, kein "closes" | `04-28-SUMMARY.md:59-72,157`; `04-21-SUMMARY.md:96-98`; `.planning/STATE.md:9,33,244`; `git rev-parse origin/main`; `git log f977376..0a7c8e4`; `gh run list --commit 0a7c8e4` | Der Owner bestätigt den Wortlaut der Freigabe für 0a7c8e4, und er wird mit Datum und dem gedeckten SHA in `04-28-SUMMARY.md` niedergeschrieben (Muster: Nachtrag in `03-SECURITY.md` und Abschnitt "Push-Freigaben dieses Plans" in `03-18-SUMMARY.md`). Gab es keine Freigabe, steht das dort ebenso. Der nächste Push (87d3585 und dieser Commit) braucht seine eigene Freigabe |

---

## Unregistered Flags

Die Abschnitte `## Threat Flags` bzw. `## Threat Model Coverage` melden durchgehend "keine neue
Angriffsfläche" und verweisen auf T-04-IDs; kein Flag zeigt auf keine ID. Beim Prüfen der
Gegenmaßnahmen gefunden:

| Flag | Quelle | Beschreibung | Einordnung |
|------|--------|--------------|------------|
| Dritter Fremdanbieter in der lokalen Probe | `annotate/probe_local.py:1-35`, `annotate/ask_models.py:276-297` | Die vierarmige Probe aus 04-20 kann drei öffentliche Entwicklungsdokumente an `router.huggingface.co` schicken (Mistral Large 4, Anbieter gepinnt) und prüft den Schlüssel dort bei `huggingface.co`. Das Register spricht von "zwei US-APIs" (T-04-44), `04-TERMS.md` kennt nur Google und OpenAI. Die Schlüssel kommen hier aus Dateien (`<VAR>_FILE`, außerhalb des Baums) statt aus der Umgebung eines Jobs. Ob der Mistral-Arm wirklich lief, steht in keiner Phasendatei | Gemindert durch dasselbe Tor je Datei, Deckel 1,20 $, Ausgabe außerhalb des Baums und Abbruch neben jedem Weg des Holdout-Schlüssels (`tests/test_ci_annotate.py:2974-3194`). Empfehlung: im SUMMARY von 04-20 festhalten, welche Arme liefen; lief Mistral, die Bedingungen von Hugging Face und Mistral in `04-TERMS.md` nachtragen, sonst den Arm entfernen |
| Fehlende Bedrohungsabschnitte | `04-04-SUMMARY.md`, `04-14-SUMMARY.md`, `04-17-SUMMARY.md`, `04-18-SUMMARY.md` | Vier SUMMARYs tragen weder "Threat Flags" noch "Threat Model Coverage", darunter 04-17, der Plan, der zum ersten Mal Dokumenttext hinausschickt | Kein Produktbefund; die Bedrohungen sind oben einzeln belegt. Wie in Phase 3: künftige SUMMARYs tragen den Abschnitt auch dann, wenn die Antwort "keine" lautet |

---

## Hinweise ohne Blockerwirkung

1. **Klartext nach dem Siegel:** Der Gate-Lauf entpackt nur in einen Temporärordner
   (`eval/gate_run.py:193-209`), der Annotate-Läufer löscht seinen Arbeitsordner
   (`annotate/holdout_run.py:430-431,440`), `remerge.py` ebenso, auch nach einem Abbruch. Bestehen
   bleiben absichtlich `holdout-plain` (T-04-14) und die Owner-Vorlagen mit Wortlaut außerhalb des
   Baums (`pii-merge-lauf2`, T-04-75); beide liegen ohne technischen Schutz auf dem Rechner des Owners.
2. **Fingerabdruck im Fehlerpfad des Gates:** Scheitert die Positivkontrolle, druckt der Gate-Lauf
   je fehlender Spanne `doc=<Kennung> print=<Fingerabdruck>` ins öffentliche Protokoll
   (`eval/run_baseline.py:688-689`). Der Fingerabdruck ist ein ungesalzener sha256-Präfix des
   Gold-Werts (`eval/match.py:109-111`); die Namen stammen aus der öffentlichen
   `corpus/name_origins.csv` (845 Zeilen), ein Wörterbuchabgleich verriete also Wert und Dokument.
   Im Lauf G nicht ausgelöst (`missing=0`). Vorschlag: beim Teil `holdout` nur Zählungen ausgeben,
   oder ein HMAC mit einem Schlüssel, der den Lauf nicht verlässt.
3. **Reihenfolge in gate.yml ohne Test:** Für annotate.yml hält `tests/test_workflows.py:1898-1938`
   "erst wiegen, dann öffnen" fest, für gate.yml nicht. Die zweite Linie `open_sealed` wiegt ohnehin
   zuerst. Vorschlag: `_step_findings` auf gate.yml ausdehnen.
4. **Form des Ausgabe-Tors:** `AGGREGATE_NAME` lässt jedes einzelne Wort bis 40 Zeichen durch
   (`eval/holdout.py:93`); ein einteiliger Gold-Wert als Zeichenkette käme durch. Dahinter stehen die
   Kategorieprüfung in `metrics.Span` und das Text-Tor in `eval/report.py`; in `04-08-SUMMARY.md`
   als Restlicht benannt.
5. **Zweite Linie canary.sh:** `ci/canary.sh` läuft nur in `wf/deploy-harp.yml:466` und durchsucht
   Datenbank, Container- und HaRP-Protokolle und das Volumen, nicht die öffentlichen Protokolle von
   `wf/sandbox.yml` und `wf/python.yml`, in denen der Zoo gebaut und geprüft wird; die Kommentare in
   `wf/sandbox.yml:347,370-371` sagen anderes. Tragend ist die erste Linie (Fingerabdruck plus
   AST-Tor); die eigene Suche fand 0 Kanarienwerte in S2 und P. Die Marker sind ohnehin öffentlicher
   Repo-Inhalt. Vorschlag: Kommentar richtigstellen oder die Schrittausgaben in eine Datei leiten und
   dort suchen.
6. **Umgebung release-gate:** `can_admins_bypass: true` und `prevent_self_review: false`. Für ein
   Ein-Personen-Repository passend; ein Admin kann die Pflichtfreigabe überspringen.
7. **Form der Owner-Entscheide:** Das "Ok" vom 25.12.2026 ist eine gemeinsame Antwort auf die
   Sammelvorlage, nachdem die Hauptsitzung alle Vorschläge empfohlen hatte, kein Entscheid Eintrag für
   Eintrag; die Risikodatei sagt das offen (`04-ACCEPTED-RISKS.md:7,44`). Das Release-Tor aus
   AR-04-06 ist bisher Text (`.planning/ROADMAP.md:443`, `.planning/REQUIREMENTS.md:131`);
   `wf/release.yml` und `wf/store-submit.yml` sperren noch nichts. Vorschlag für Phase 15: ein
   Prüfschritt, der ohne die eingetragene Zählung der Stufe-C-Messung nicht weiterläuft.
8. **Registerzeile 11** trägt einen leeren `commit` (lokale Öffnung durch `regold.py`, das
   `append_opening_record` ohne Commit aufruft). Der Registertest lässt lokale Öffnungen der Pläne
   04-19 und 04-26 so zu (`tests/test_holdout_seal.py:653-687`). Vorschlag: `regold.py --part holdout`
   verlangt wie `remerge.py` ein `--commit`.
9. **Abgebrochener Lauf 1:** als Fehlschlag gezählt; seine Teilantworten liegen nur versiegelt vor,
   die Diagnose las nur Metadaten (Registerzeile 3).
10. **ND-Herkunft im Fremdmodell-Lauf:** 40 der 120 Holdout-Dokumente stammen aus Quellen ohne
    Bearbeitungsrecht; öffentlich sind sie allein über `verbatim_share 0.0`, und das Tor rechnet diese
    Regel nach, statt dem Flag zu glauben (`annotate/ask_models.py:384-417`). Steigt der Anteil bei
    einem Neubau, kippen genau diese Zeilen.
11. **T-04-SC:** slopcheck lief nicht (`RESEARCH.md:147`, Annahme A8 später widerlegt); an seiner
    Stelle steht die Registry-Belegtabelle mit OSV und drei Owner-Entscheiden. Für die vier
    langjährigen Pakete gleichwertig, als Lauf aber nicht belegt.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-25 | 80 | 78 | 2 | gsd-security-auditor (secure-phase 4, Register aus der Planungszeit, HEAD 87d3585, origin/main 0a7c8e4) |

---

## Sign-Off

- [x] Jede Bedrohung hat eine Disposition (79 mal mitigate, 1 accept, 0 transfer)
- [x] Restwirkungen in `04-ACCEPTED-RISKS.md` mit Messwert und wörtlichem Owner-Entscheid (8 Einträge, AR-04-08 als Folgeplan)
- [ ] `threats_open: 0` bestätigt (offen: T-04-14 und T-04-77)
- [ ] `status: verified` im Frontmatter (bleibt `blocked`, bis beide Punkte geschlossen sind)

**Approval:** nicht erteilt. 78 von 80 Bedrohungen sind am Code, am Test, am Workflow, am Lauf oder
am wörtlichen Owner-Entscheid belegt. Tresor, Pin vor dem Öffnen, Ausgabe-Tor, Kostenbremse,
Hostbegrenzung und Tor je Datei des Fremdmodell-Laufs, die Neuauswertung ohne Netz und die
öffentlichen Siegel tragen nachweislich. Offen sind ein Zugang zum Holdout, der am Tresor
vorbeiführt (`holdout-plain`, standardmäßig von vier Tests gelesen, ohne Registerzeile, T-04-14),
und die niedergeschriebene Freigabe für den Push von 0a7c8e4 (T-04-77). Der erste braucht eine
kleine Änderung an den Tests und am Pfad-Tor, der zweite nur den Wortlaut.
