---
phase: 04
slug: testsatz-leck-zoo-und-eval-harness
status: verified
threats_total: 166
threats_closed: 166
threats_open: 0
pending_push_gate: []
asvs_level: 1
block_on: high
register_authored_at_plan_time: true
created: 2026-12-25
audited_commit: 7e1c383
branch: main (dritter Durchgang f6dc4d1 mit 36 Commits vor 9a7f871; gepusht als a322839 am 26.12.2026; davor Prüfstand 27c9796 mit 45 Commits vor 0a7c8e4; gepusht als 9e7924f am 25.12.2026, Nachtrag lokal)
audited_by: gsd-security-auditor
---

# Phase 04: Security

> Sicherheitsvertrag der Phase: Threat-Register, akzeptierte Restrisiken, Audit-Trail.
> Quelle des Registers sind die `<threat_model>`-Blöcke der 36 Pläne 04-01 bis 04-36 (Planungszeit;
> 04-29 bis 04-36 kamen mit dem zweiten Durchgang dazu).
> Geprüft wurde jede deklarierte Gegenmaßnahme am Code (Datei plus Zeile), am Test, am Workflow,
> am Lauf (Nummer) oder am wörtlichen Owner-Entscheid. Es wurde nicht nach neuen Schwachstellen gesucht.

**Pfadkürzel in dieser Datei:** `tests/` = `backend/tests/`, `wf/` = `.github/workflows/`,
`eval/` = `ci/eval/`, `annotate/` = `ci/annotate/`, `corpus/` = `ci/corpus/`, `zoo/` = `ci/zoo/`,
`M:` = Abschnitt in `04-MEASUREMENTS.json`, `AR:` = Abschnitt in `04-ACCEPTED-RISKS.md`.
Codezeilen beziehen sich auf den Arbeitsbaum vom 25.12.2026, im zweiten Durchgang auf HEAD 27c9796 (45
Commits über origin/main 0a7c8e4, nicht gepusht); wo ein Abschnitt den Stand des ersten Durchgangs
(87d3585) festhält, steht das dabei.

**Stand nach dem dritten Durchgang (26.12.2026, f6dc4d1): 119 Threat-IDs, 116 CLOSED, 0 sperrend offen, 3 offen bis
zum Push; Einzelheiten im Abschnitt "Dritter Durchgang". Die folgende Zählung gilt für den zweiten Durchgang.**

**Zählung:** 102 eindeutige Threat-IDs: T-04-01 bis T-04-101 und T-04-SC, keine ID doppelt vergeben;
T-04-SC ist in 04-29 bis 04-36 erneut erklärt (Severity low) und einmal gezählt. 101 tragen die
Disposition **mitigate**, eine (**T-04-39**) **accept**, keine **transfer**. Die Pläne 04-01 bis 04-23
tragen keine Severity-Spalte; für die Sperrzählung gilt dort fail-closed: eine offene Bedrohung ohne
Severity zählt wie `critical`. Die Pläne 04-24 bis 04-36 tragen `high`, `medium` oder `low`.
Sperrschwelle `block_on: high` (Vorgabe des Workflows, `.planning/config.json` setzt keinen eigenen
Wert), ASVS-Stufe 1. Die acht Einträge in `04-ACCEPTED-RISKS.md` sind bis auf T-04-39 **Restwirkungen
geminderter** Bedrohungen, keine Dispositionen des Registers. Endstand des ersten Durchgangs (87d3585):
78 CLOSED, 2 OPEN, beide sperrend (T-04-14 ohne Severity, also fail-closed; T-04-77 `high`).
**Endstand des zweiten Durchgangs (27c9796): 100 CLOSED, 0 sperrend offen, dazu 2 OFFEN BIS ZUM PUSH**
(T-04-100 und T-04-101, Regel im Abschnitt "Owner-Entscheid Weg A").

**Ein Befund, einmal gezählt:** Der Klartext-Weg in den Holdout über `holdout-plain` (Abschnitt
Open Threats) berührt T-04-14, T-04-17, T-04-52 und T-04-70. Er ist **einmal**, bei T-04-14,
gezählt, weil dort das Pfad-Tor die deklarierte Gegenmaßnahme ist, die diesen Ort nicht abdeckt.
T-04-17, T-04-52 und T-04-70 sind für ihre deklarierten Mechanismen (Register in `open_sealed`
und `regold.py`, getrennte Ordner, Owner-OK vor den Öffnungen der Pläne 04-26 und 04-27) belegt.
Im zweiten Durchgang ist dieser Weg geschlossen (T-04-14 CLOSED): kein Test liest den Holdout, ein
eigenes Pfad-Tor bewacht den Klartext-Ordner, und der Ordner ist gelöscht.

**Lage der Phase im ersten Durchgang:** Auf f977376 sind alle sechs Workflows grün (04-28); der Gate-Lauf 51753899970
hat das Archiv vor dem Öffnen gewogen (`fetched.sealed: OK`, `GATE-ARCHIVE ... pinned=ok`) und mit
Positivkontrolle 2235 von 2235 gemessen. origin/main steht auf 0a7c8e4. Für diese Prüfung wurde
kein Holdout geöffnet, keine Schlüssel- und keine Env-Datei gelesen und keine Datei unter
`pii-testset/holdout-plain` oder `pii-merge-lauf2` gelesen; die Testsuite wurde nicht gestartet,
weil sie im Haupt-Checkout den Holdout-Klartext liest (T-04-14). Fremde Bytes wurden nur so
berührt: die öffentlichen Protokolle der Läufe 51753899970, 51590133236, 51512678632, 51741747554
und 51741747545 (lesend, mit eigenem Muster), die Metadaten der Umgebung `release-gate` und der
Releases über die GitHub-API, und je das erste KiB der beiden öffentlichen Release-Assets (Chiffrat).

**Lage der Phase im zweiten Durchgang (27c9796):** Die Folgepläne 04-29 bis 04-35 sind ausgeführt, je
mit SUMMARY und "Self-Check: PASSED"; 04-36 ist dieser Durchgang (Task 1), Freigabe und Push stehen
aus. origin/main steht weiter auf 0a7c8e4; die 45 lokalen Commits tragen alle street1983nk
<k.cherif@outlook.de> als Autor und Committer, ohne Trailer und ohne "closes". Der Klartext-Ordner des
Holdouts und `pii-merge-lauf2` sind seit 04-33 gelöscht, nachdem die Wiederherstellungsprobe 122 von
122 Dateien byte-gleich aus beiden Siegeln hergestellt hatte; das Register hat 17 Zeilen. Für diese
Prüfung wurde kein Siegel geöffnet, kein Schlüssel gelesen, kein Holdout- oder Goldinhalt gelesen und
kein Netz benutzt. Gelaufen sind zwei gezielte Testläufe mit der Python des venv und `PII_TESTSET_DIR`
auf einem leeren Ordner: 230 passed (Holdout-Sperre, Holdout-Siegel, lokales Manifest,
Schrittprotokolle, Workflows, Grundlauf) und 557 passed, 5 skipped (Testsatzbau einsprachig und
mehrsprachig, Gold-Fundstellen, Annotation, Korpusbudget, Sammlung ohne Dateizugriff, Remerge), je
Exit 0; sha256 von Register, `ci/corpus/local_manifest.json`, `ci/eval/holdout.sha256` und Split
vorher gleich nachher. Dazu `test -e` auf die gelöschten Orte (je 1), eine Namenssuche unter
`C:\Users\Student` bis Tiefe 7 samt AppData (0 Treffer, Positivkontrolle mindestens 20 Treffer) und
ein Blick auf die Dateinamen im Sicherungsordner des Owners (nur Schlüssel- und Siegeldateien, keine
Datei gelesen).

---

## Schwerpunkte dieser Prüfung

| Schwerpunkt | Urteil | Beleg |
|---|---|---|
| Schlüsselhaltung des Holdouts | trägt | Nur `PII_HOLDOUT_KEY_FILE` oder `PII_HOLDOUT_KEY`; beide zugleich und keiner sind Fehler, eine Schlüsseldatei im Baum wird vor dem Lesen abgewiesen (`eval/holdout.py:107-110,283-316`); kein Material in einer Meldung (`tests/test_holdout_seal.py:310`). Nie im Repo: `.gitignore:28` (`ci/eval/out/`), dazu `*.sealed`, `*.key`, `*.holdoutkey`, `.env*`; `git ls-files` und die ganze Historie (`git log --all --diff-filter=A`) ohne Schlüssel-, Siegel-, Gold- oder Env-Datei. Das Geheimnis liegt nur in der Umgebung `release-gate` (API am 25.12.2026: Umgebungsgeheimnisse `PII_ANNOTATE_GEMINI_KEY`, `PII_ANNOTATE_OPENAI_KEY`, `PII_HOLDOUT_KEY`; Repo-Geheimnisse nur `APPSTORE_TOKEN`, `APP_PRIVATE_KEY`, `BACKEND_PRIVATE_KEY`). Nie im Log: in den drei Läufen mit Schlüssel kein 64-Hex-Wert außer Pins, Prüfsummen, uv-Cache-Schlüssel und Artefakt-Digest, kein 32-Byte-base64 |
| Öffnungsregister | trägt für jeden Weg über Tresor, `regold.py` und die Wiederherstellung; seit dem zweiten Durchgang auch für den Klartext-Weg | 17 Zeilen, nur gewachsen: zehn Commits, jeder fügt nur Zeilen an (`git log -p`, 0 entfernte Zeilen), Stand 1, 3, 4, 8, 10, 11, 12, 14, 15, 17 Zeilen (730c800 fügt die Zeilen 16 und 17 der Wiederherstellungsprobe an, Plan 04-33). Je Öffnung genau eine Zeile in `open_sealed` (`eval/holdout.py:371-379`), Prüfung auf gemeinsamen Anfang (`:411-413`, angewandt in `eval/gate_run.py:184`, `annotate/remerge.py:381`, `annotate/holdout_run.py:393`, `eval/seal_holdout.py:431`), `regold.py` hängt vor dem ersten Lesen an (`corpus/regold.py:564-571`), seit 04-32 mit Pflicht `--commit` (`:547-548`). Tests `tests/test_holdout_seal.py:337,359,370,676`. Die Lücke des ersten Durchgangs (die Testsuite las den Klartext-Ordner ohne Zeile, T-04-14) ist geschlossen: kein Test liest den Holdout (T-04-80), der Ordner ist gelöscht. Die Wiederherstellung (`eval/seal_holdout.py:783-790`) prüft den gemeinsamen Anfang nicht selbst (Hinweis 12) |
| Ausgabe-Tor | trägt | `assert_only_aggregates` vor jeder Ausgabe (`eval/holdout.py:419-451`, angewandt in `eval/run_baseline.py:621`, `annotate/remerge.py:688`, `corpus/regold.py:578`); der Holdout-Bericht trägt keine Tabellen, nur Besetzung (`eval/run_baseline.py:106,745-746`). Eigene Prüfung des Gate-Protokolls (398 Zeilen): 0 der 120 Holdout-Kennungen (Positivkontrolle gegen `eval/holdout_split.json` 120 von 120). Grenzen in den Hinweisen 2 (seit 04-30 erledigt) und 4 |
| gate.yml | trägt | nur von Hand (`wf/gate.yml:19-29`), `contents: read` (`:31-32`), eine Gruppe ohne Abbruch (`:35-37`), Umgebung `release-gate` (`:43`), kein Token im Checkout (`:50`), Archiv mit `sha256sum -c` gegen den Pin VOR dem Öffnen (`:66-74`), Schlüssel nur im Messschritt (`:78-90`), Eingaben nur über `env`, nie in der Shell eingesetzt (`:68,83`). Umgebung laut API: Pflichtprüfer street1983nk, Zweigregel nur `main` |
| annotate.yml | trägt | wie gate.yml, dazu Pflichteingabe `max_usd` (`wf/annotate.yml:41-44`) bis in den Aufruf (`:104,111`), drei Geheimnisse nur im Messschritt (`:96-112`), Arbeits- und Ausgabeordner unter `RUNNER_TEMP` (`:89-92,108-110`); als Test gehalten (`tests/test_workflows.py:1957-2091`) |
| Kostenbremse | trägt | Deckel größer 0 und höchstens 17,50 $ (`annotate/ask_models.py:171,620-628`), vor jedem Aufruf "bisher plus Obergrenze über dem Deckel" (`:1085-1095`), nach jeder Antwort (`:1141-1142`), ein Deckel über dem Höchstwert wird vor dem Tresor abgewiesen (`tests/test_ci_annotate.py:2487`). Verbraucht 18,54 $ von 30 $ (AR-04-07) |
| remerge.py | trägt | kein Netz (Wiedergabe statt `ask_once`, `annotate/remerge.py:744`; Test mit scheiterndem Netz `tests/test_remerge.py:518`; Importtor `:554`), kein Modellschlüssel im Prozess (`annotate/remerge.py:335-337`), Wiegen vor dem Schlüssel (`:341-365,719-720`), Schlüssel einmal und danach aus der Umgebung entfernt (`:393-399`, Test `tests/test_remerge.py:425-426`), Klartext im Arbeitsordner auch nach Abbruch gelöscht (`annotate/remerge.py:770-772`, Test: Arbeitsordner leer) |
| seal_holdout.py | trägt, Klartext seit 04-33 gelöscht | kein Netzimport (Standardbibliothek und Tresor), Schlüssel bei `--reseal`, `--restore-probe` und `--restore` nur über `key_from_environment`, nie erzeugt, `--key-file` abgewiesen (`eval/seal_holdout.py:622-648,837-844,863-877`, Tests `tests/test_holdout_seal.py:1232,1835-1851`). **Klartext gelöscht: ja, seit 04-33.** Erster Durchgang: Schritt 6 verschob die Holdout-Dokumente und ihr Gold in den Klartext-Ordner und löschte nichts (damals 122 Dateien, T-04-14). Seit 04-31 kommt jeder Weg dorthin über `plain_folder` (`eval/seal_holdout.py:271,294,522`); seit 04-32 stellen `--restore-probe` und `--restore --into` den Ordner aus beiden Siegeln her (`:688-887`); nach COMPARE 122 von 122 hat der Owner den Ordner gelöscht (M: holdout_klartext_geloescht). Ohne Ordner bricht `--reseal` vor dem Schlüssel ab (`:642-647`) |
| Fremdmodell-Lauf | trägt | Hinaus ging der Lesertext der 120 Holdout-Dokumente in Stücken bis 24.000 Zeichen mit dem Prompt `holdout.v1.txt`, sonst nichts (`annotate/ask_models.py:136,472-495`, `"store": false`), an `generativelanguage.googleapis.com` und `api.openai.com` (Allowlist, https, Port 443, auch für Weiterleitungen, `:273,420-448`). Tor je Datei: Manifestzeile, `public` true, `personal_data` in {none, officials_only}, Regel nachgerechnet, sha256 (`:360-396`). Manifest nachgezählt: alle 120 Holdout-Zeilen `public true`, `personal_data none`, `verbatim_share 0.0` (80 mit, 40 ohne `derivative_may_be_published`). Protokolle der Läufe 1 und 2: nur Kennungen und Zahlen (`ANNOTATE-READABLE`, `-GATE`, `-CALL`). Die lokale Probe an drei Entwicklungsdokumenten sprach am 24.12.2026 auch einen dritten Anbieter an; seit 04-34 ist der Arm entfernt, die Bedingungen stehen in `04-TERMS.md` Abschnitt 7 (T-04-97, T-04-98) |
| Release-Assets holdout-seal-1 und -2 | trägt | je genau ein Asset `holdout.sealed`; API-Digest `ea207833...eea7` (seal-1, gleich `previous_archive`) und `f0e9f00b...6ab8` (seal-2, gleich `eval/holdout.sha256`); das erste KiB beider Assets trägt keinen tar-Kopf (`ustar` 0 Treffer, Positivkontrolle an einem frischen tar 1 Treffer), druckbarer Anteil 36 und 41 Prozent wie bei Zufallsbytes. Format Nonce plus AESGCM mit fester Zusatzangabe (`eval/holdout.py:87,328-331`) |
| Owner-Entscheide vom 25.12.2026 | trägt, mit Hinweis 7 | alle acht AR-Einträge entschieden, je mit Wortlaut und Datum; AR-04-08 nicht angenommen, Folgeplan FP-2 vor Phase 5; das Release-Tor aus AR-04-06 steht in `.planning/ROADMAP.md:452` (Phase 15, Kriterium 6) und `.planning/REQUIREMENTS.md:131` (REL-05) |
| Klartext-Ordner des Holdouts (zweiter Durchgang) | trägt | drei Linien: kein Modul unter ci/ und backend/tests außer dem Tresor nennt die Namen (`tests/test_holdout_seal.py:1561-1613`), nur die drei Leser bekommen den Pfad (`eval/holdout.py:229-253`), die Testsitzung sperrt den echten Ort auch für Kindprozesse (`tests/conftest.py:121,147-221`, `eval/holdout.py:222-227`). Seit 04-33 gelöscht, nachdem die Probe 122 von 122 Dateien aus beiden Siegeln hergestellt hatte (M: holdout_klartext_geloescht) |
| Schrittausgaben von sandbox.yml und python.yml | trägt im Code, Beleg am Runner offen bis zum Push | `ci/canary.sh:55-122` (Modus `--step-logs`, Positivkontrolle zuerst), Suchschritte `wf/sandbox.yml:763` und `wf/python.yml:156`, kein Upload nennt den Ordner (`tests/test_workflows.py:2243-2273`) |
| Push-Tor von 04-36 | offen bis zum Push (Owner-Entscheid Weg A) | T-04-100 und T-04-101; Bedingungen im Abschnitt Open Threats |

*Zeilenangaben dieser Tabelle auf 27c9796 nachgezogen (zweiter Durchgang).*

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
| Testsuite -> lokaler Testsatz | Tests dürfen den Entwicklungsteil lesen, den Holdout nie (04-29) | Dokumente, Gold |
| Kopie des Entwicklungsteils -> Platte | zweite Ablage nur für den Beweislauf von 04-29, danach gelöscht | Dokumente und Gold des Entwicklungsteils |
| Gate-Job -> öffentliches Lauf-Log, Fehlerpfad | nur Aggregate, auch wenn die Positivkontrolle scheitert (04-30) | Kennungen, Kategorien, Zahlen |
| Runner-Schritt -> Datei der Schrittausgaben | ungefilterte Ausgabe ohne Maskierung, bleibt im Runner (04-30) | Protokolltext |
| Leser unter ci/ -> Klartext-Ordner des Holdouts | nur die drei benannten Werkzeuge (04-31) | Dokumente, Gold |
| Testsitzung und ihre Unterprozesse -> echter Ort | gesperrt, auch für erlaubte Leser (04-31) | Dokumente, Gold |
| Siegel -> Platte | Klartext nur kurz, im Temporärordner oder in einem neuen Ordner außerhalb des Baums (04-32) | Dokumente, Gold |
| Owner-Fenster mit Schlüssel -> Siegel und Löschung | nur der Owner öffnet; gelöscht wird nur, was nachweislich zurückkommt (04-33) | AES-Schlüssel, Klartext |
| lokale Probe -> dritter Anbieter | Dokumenttext des Entwicklungsteils ging an den Hugging-Face-Router; der Arm ist seit 04-34 entfernt | Lesertext von 2 Entwicklungsdokumenten |

---

## Threat Register

*Status: CLOSED / OPEN / OFFEN BIS ZUM PUSH. Severity "ohne" heißt: im Plan nicht angegeben (Pläne 04-01 bis
04-23). OFFEN BIS ZUM PUSH heißt: die Gegenmaßnahme ist das Push-Tor von 04-36 selbst; nach dem Owner-Entscheid
Weg A zählt das nicht in `threats_open`. Zeilenangaben auf 27c9796 nachgezogen (zweiter Durchgang).*

### Pakete, Werkzeuge, Klassentabelle, Kennzahlen (04-01 bis 04-03)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-01 | Tampering | ohne | mitigate | Legitimitätstor vor dem ersten `uv add`, exakte Pins, Lock-Grenze, pip-audit | Belegtabelle mit Registry-Daten und OSV je Version und drei Owner-Entscheide (`04-01-SUMMARY.md:69-112`); Pins `backend/pyproject.toml:87,90,94,98`, Grenze `:135`; Tests `tests/test_dependencies.py:412,431`; pip-audit über beide Sätze `wf/security.yml:62,103,125` | CLOSED |
| T-04-02 | EoP | ohne | mitigate | qpdf und JRE nur in der Teststufe, docker.yml baut runtime | `backend/Dockerfile:170-191` (Stufe `test` nach `runtime`, zurück auf `USER 10001:10001`); Tests `tests/test_dockerfile.py:159,256,568,572`; `wf/docker.yml:86` `target: runtime` | CLOSED |
| T-04-SC | Tampering | ohne | mitigate | slopcheck plus Owner-Tor, kein Paket ohne Freigabe | Owner-Tor belegt (`04-01-SUMMARY.md:84,86,110`), die Abweichung von der Freigabetabelle ging an den Owner zurück. slopcheck selbst lief nicht (`RESEARCH.md:147`), ersetzt durch die Registry-Belegtabelle mit Alter, Releases, Abrufen, Quellrepo und OSV (Hinweis 11). Zweiter Durchgang: in 04-29 bis 04-36 erneut erklärt (low, kein neues Paket); `backend/pyproject.toml`, `backend/uv.lock` und `backend/Dockerfile` seit 87d3585 unverändert (`git diff --quiet` Exit 0) | CLOSED |
| T-04-03 | Tampering | ohne | mitigate | binary-Zeilen vor der ersten Datei, sha256 nach dem Auschecken | `.gitattributes:28-31` (`*.pdf`, `*.docx`, `*.odt`, `*.p12` binary); Tests `tests/test_zoo_manifest.py:866,889` | CLOSED |
| T-04-04 | Info Disclosure | ohne | mitigate | fingerprint() als einziger Weg in eine Meldung, canary.sh als zweite Linie | `tests/zoo_markers.py:28` (fingerprint aus `index_markers`), AST-Tor `tests/test_zoo_manifest.py:354`; eigene Suche: 0 Kanarienwerte im Sandbox-Lauf 51741747554 (10.213 Zeilen) und in Python gates 51741747545, Positivkontrolle 1. Grenze der zweiten Linie: Hinweis 5, seit 04-30 im Code geschlossen (`ci/canary.sh:55-122`, T-04-85), Beleg am Runner offen bis zum Push | CLOSED |
| T-04-05 | Repudiation | ohne | mitigate | geschlossene Klassentabelle, `--strict` nennt offene Klassen | `zoo/check_manifest.py:293-338` (`open: ... has no entry`); Tests `tests/test_zoo_manifest.py:182,199`; der strenge Lauf nennt genau Z07 (`04-GATE.md` Abschnitt 0), Restwirkung AR-04-08; seit 04-38 ist Z07 eingetragen, strenger Lauf `entries=30 findings=0 open=0`, Exit 0 | CLOSED |
| T-04-06 | Repudiation | ohne | mitigate | unscharfer Abgleich mit Joker, Positivkontrolle vor jeder Kennzahl | `eval/match.py:21-23,114-118`; `eval/metrics.py:269-275` (`_require_control` vor `leak_rate`, `recall_overlap`, `recall_exact`, `:282-356`); Tests `tests/test_eval_metrics.py:270`, `tests/test_eval_match.py:170` | CLOSED |
| T-04-07 | Repudiation | ohne | mitigate | Wilson, Zustand zu_wenig unter 30, Bootstrap über Dokumente | `eval/metrics.py:58-61,194-195,398,410`; Tests `tests/test_eval_metrics.py:175,358,474` | CLOSED |
| T-04-08 | Info Disclosure | ohne | mitigate | Fingerabdrücke in Meldungen | `eval/match.py:109-111`, `eval/run_baseline.py:294,312,709`; Tests `tests/test_eval_match.py:302`, `tests/test_eval_metrics.py:282`. Die Grenze im Fehlerpfad des Gates (Hinweis 2) ist seit 04-30 geschlossen: der Teil holdout zählt nur (`eval/run_baseline.py:704-706`, T-04-83) | CLOSED |

### Namen und öffentliche Quellen (04-04, 04-05)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-09 | Repudiation | ohne | mitigate | Quelle je Zeile, Mindestbesetzung je Gruppe, Schwierigkeitsmerkmale | `corpus/names.py:40,46-47,69-131` (geschlossene Listen, jede Abweichung ValueError); `corpus/name_origins.csv` 845 Zeilen mit Quelle und Lizenz je Zeile; Restwirkung AR-04-03 | CLOSED |
| T-04-10 | Tampering | ohne | mitigate | Lizenzbeleg mit Wortlaut vor der Nutzung, Rückfall CC0 | OSF CC BY 4.0, abgerufen 18.12.2026 (`04-04-SUMMARY.md`, AR-04-03); `corpus/names.py:115-116` nimmt nur `CC-BY-4.0` und `CC0-1.0` | CLOSED |
| T-04-11 | Tampering | ohne | mitigate | fester sha256 und Größe, tmp plus os.replace, Hash bei jedem Lauf | `corpus/fetch_public.py:165-166,244,255,265,277-279`; `corpus/sources.json` mit 29 sha256; Tests `tests/test_ci_corpus_sources.py:290,378,426,446,551` | CLOSED |
| T-04-12 | Info Disclosure | ohne | mitigate | Feld derivative_may_be_published, Tor in 04-09 und 04-16, Stufe C nie im Repo | `corpus/sources.json:5`; Regel nachgerechnet `annotate/ask_models.py:360-372`; Tests `tests/test_build_testset.py:704,750`, `tests/test_ci_corpus_budget.py:260`; Restwirkung AR-04-06 | CLOSED |
| T-04-13 | Info Disclosure | ohne | mitigate | Feld personal_data, Tor vor dem Fremdmodell-Lauf, Kunstpersonen | `corpus/sources.json:6`; Tor `annotate/ask_models.py:129,383-385`; alle 120 Holdout-Zeilen von `corpus/local_manifest.json` tragen `personal_data none` (nachgezählt); Restwirkung AR-04-06 | CLOSED |

### Tresor des Holdouts (04-06)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-14 | Info Disclosure | ohne | mitigate | Pfad-Tor per AST, Ausgabe-Tor, Öffnungsregister, Verschlüsselung | Weg über das Archiv wie im ersten Durchgang: AESGCM `eval/holdout.py:328-379`, Ausgabe-Tor `:419-451`, Register `:385-408`, Pfad-Tor `tests/test_holdout_seal.py:477,488,501`. **Der Klartext-Weg, im ersten Durchgang offen, ist mit allen drei Abhilfen geschlossen:** (1) Leser nur des Entwicklungsteils `tests/test_build_testset.py:862,892-912,1041`, `tests/test_build_testset_multilingual.py:117-131,921-922`, Laufzeitsperre `tests/conftest.py:121,147-221` (T-04-80, T-04-81); (2) Pfad-Tor für den Klartext-Ordner `eval/holdout.py:112-126,229-253`, statisches Tor `tests/test_holdout_seal.py:1561-1613` (T-04-87 bis T-04-89); (3) Klartext-Ordner nach der Wiederherstellungsprobe 122 von 122 gelöscht (M: holdout_klartext_geloescht; T-04-94 bis T-04-96). Eigene Nachprüfung 25.12.2026: `test -e` 1, Namenssuche 0 Treffer mit Positivkontrolle | CLOSED |
| T-04-15 | Tampering | ohne | mitigate | sha256 vor der Messung im Repo, AESGCM, nur wachsendes Register | Pin vor dem Öffnen `eval/holdout.py:187-202,354-360`; Festlegung in 2cb5e62 (ea207833) und 7a7e6f5 (f0e9f00b) vor den Läufen; Tests `tests/test_holdout_seal.py:125,142,156,189,218`. Die Neuversiegelung in 04-26 war nicht still: Owner-OK, neuer Pin, `previous_archive`, Dokumente 120 von 120 gleich | CLOSED |
| T-04-16 | Info Disclosure | ohne | mitigate | Schlüssel nie protokolliert, .gitignore, zwei Wege, Fehler bei beiden | `eval/holdout.py:296-316` (beide: `KeyAmbiguous`, keiner: `KeyNotAvailable`), `:286-290` (Datei im Baum); `.gitignore` mit `*.key`, `*.holdoutkey`, `*.sealed`, `ci/eval/out/`, `.env*`; Tests `tests/test_holdout_seal.py:230,253,269,280,310,517`; Historie ohne Schlüsseldatei | CLOSED |
| T-04-17 | Repudiation | ohne | mitigate | genau eine Registerzeile je Öffnung, Prüfung auf gemeinsamen Anfang | `eval/holdout.py:371-379,411-413`; Prüfung in allen vier Öffnern (siehe Schwerpunkte); Tests `tests/test_holdout_seal.py:101,337,359,370,676`; Register 17 Zeilen, nur gewachsen (zweiter Durchgang: `git diff 87d3585..HEAD` +2/-0). Der Klartext-Weg ist seit dem zweiten Durchgang geschlossen (T-04-14); der fünfte Öffner `restore_plain` prüft den gemeinsamen Anfang nicht selbst (Hinweis 12) | CLOSED |

### Nachweiskanäle und Bericht (04-07, 04-08)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-18 | DoS | ohne | mitigate | Tiefen- und Größengrenze, Zip-Slip, Tesseract mit Zeitgrenze und Prozessgruppe | `zoo/proof.py:107-115,303-310,332,368-380`, OCR `:127,1383-1387,1454` (`start_new_session`, `killpg`); Tests `tests/test_zoo_class_proof.py:484,504` | CLOSED |
| T-04-19 | Repudiation | ohne | mitigate | kein einziger libqpdf-Kanal, zweiter Kanal Pflicht, kein pikepdf | Tests `tests/test_zoo_class_proof.py:1502,1532`; Importsperre `tests/test_zoo_independence.py:49`; Restwirkung AR-04-04 | CLOSED |
| T-04-20 | Repudiation | ohne | mitigate | zweite Suche ohne XML-Marken, Meldung split_runs | `zoo/proof.py:41-43,298`; Tests `tests/test_zoo_class_proof.py:469,476` | CLOSED |
| T-04-21 | Info Disclosure | ohne | mitigate | Prüfung der Berichtsstruktur vor jeder Ausgabe, eingeschmuggelte Spanne | Tests `tests/test_eval_report.py:602,617,642`; Tor des Tresors im Grundlauf `eval/run_baseline.py:621-624`. Grenze: Hinweis 4 | CLOSED |
| T-04-22 | Repudiation | ohne | mitigate | Schwelle 30 als zu_wenig, Soll gegen Ist, Lücken ausgewiesen | Tests `tests/test_eval_report.py:310,369,437`; `eval/metrics.py:58,194-195` | CLOSED |

### Testsatz und Bau des Zoos (04-09 bis 04-13)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-23 | Info Disclosure | ohne | mitigate | Zeilenprüfung gegen die Namensliste der Quelle, Abbruch | strenger als geplant: das Wortschatz-Tor bricht bei jedem Wort ab, das weder Vorlage noch Kunstwert ist, `verbatim_share` gemessen 0,0; Tests `tests/test_build_testset.py:510,522,531` | CLOSED |
| T-04-24 | Info Disclosure | ohne | mitigate | Verzeichnisdurchgang, Ablage außerhalb, Manifest ohne Gold-Text | Tests `tests/test_build_testset.py:704,742,750,759` | CLOSED |
| T-04-25 | Repudiation | ohne | mitigate | Gold in Kopfzeile, Fußnote, Anlagenverzeichnis, zwei Fremdmodelle | Test `tests/test_build_testset.py:469`; Gegenprobe Lauf 2: 2231 von 2232 verorteten Gold-Stellen nennt mindestens ein Modell (`04-GATE.md` 3.4); Restwirkung AR-04-06 | CLOSED |
| T-04-26 | Info Disclosure | ohne | mitigate | Profil je Auftrag in tmp, Löschen, Prüfung | `corpus/build_testset.py:1227-1235,1250,1263-1264` (Löschen geprüft, sonst Abbruch); Test `tests/test_build_testset.py:569` | CLOSED |
| T-04-27 | Repudiation | ohne | mitigate | Rezept-Treue je Lauf, soffice-Version als Messzeile, soffice_gate | Messzeile `l_04_zoo_stage_a_tools` (M:, vier Fundstellen); `ci/soffice_gate.py`; Test `tests/test_container_zoo_build.py:635`; `wf/sandbox.yml` Schritt "Build the leak zoo, stage A" | CLOSED |
| T-04-28 | Tampering | ohne | mitigate | normalise false für Z05 und P2, Abbruch beim Versuch | `zoo/build_ci.py:848-858,1074`; Tests `tests/test_container_zoo_build.py:141,158`, `tests/test_zoo_acrobat.py:439` | CLOSED |
| T-04-29 | Info Disclosure | ohne | mitigate | nur Fingerabdrücke, canary.sh | Test `tests/test_container_zoo_build.py:214`; eigene Suche im Sandbox-Lauf 51741747554 (70 ZOO-Zeilen, 0 Kanarienwerte). Grenze: Hinweis 5, seit 04-30 im Code geschlossen (T-04-85), Beleg am Runner offen bis zum Push | CLOSED |
| T-04-30 | Repudiation | ohne | mitigate | Herstellungsprotokoll mit Build, System, Datum, Rezept | Tests `tests/test_zoo_acrobat.py:510,533`; Word-Build 16.0.20625.20232 je Eintrag; Restwirkung AR-04-04 | CLOSED |
| T-04-31 | Repudiation | ohne | mitigate | Kreuztest beider Dateien durch denselben Kanal, benannter Befund | Test `tests/test_zoo_cross_phase3.py:130` (zwei echte Befunde als CrossFinding); Restwirkung AR-04-04 | CLOSED |
| T-04-32 | Tampering | ohne | mitigate | binary-Zeilen, sha256 im Test | `.gitattributes:28-30`; Tests `tests/test_zoo_stage_b.py:176,355,446` | CLOSED |
| T-04-33 | Repudiation | ohne | mitigate | echte EN- und FR-Strukturen, sprachrichtige Kennziffern, Gegenkontrolle | Tests `tests/test_build_testset_multilingual.py:664,680,687` | CLOSED |
| T-04-34 | Repudiation | ohne | mitigate | Schwelle 30 je Zelle, Zellen darunter benannt | Tests `tests/test_build_testset_multilingual.py:575,959,979` | CLOSED |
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
| T-04-44 | Info Disclosure | ohne | mitigate | Tor auf public und personal_data, sha256, Hostbegrenzung, Kunstpersonen | `annotate/ask_models.py:273,360-396,420-448`; Tests `tests/test_ci_annotate.py:438,461,514,614,618,627,1281`; Manifest 120 von 120 `public true`, `personal_data none`. Der dritte Host der lokalen Probe ist seit 04-34 entfernt (T-04-98) | CLOSED |
| T-04-45 | Info Disclosure | ohne | mitigate | Schlüssel nur aus der Umgebung, nie protokolliert, nur im Job der Umgebung | `annotate/ask_models.py:891-892`; `wf/annotate.yml:100-101` (nur im Messschritt); Tests `tests/test_workflows.py:1961,2012`, `tests/test_ci_annotate.py:581,2077`; Protokolle der Läufe 1 und 2: je 6 maskierte Zeilen, Schlüsselprüfung nur mit Modellname und `result=ok` | CLOSED |
| T-04-46 | Repudiation | ohne | mitigate | Konstruktionsgold als Hauptquelle, Übereinstimmungsrate mit Warnung, Owner-Stichprobe | `04-ANNOTATION.md` Abschnitt 4 (60 Fälle, vom Owner am 25.12.2026 bestätigt, `:102`); Restwirkung AR-04-05 | CLOSED |
| T-04-47 | Repudiation | ohne | mitigate | finish_reason und truncated werten, Lauf gilt als fehlgeschlagen | `annotate/ask_models.py:546-566`; Tests `tests/test_ci_annotate.py:820,832,2406,2438,2458`; Lauf 1 als Fehlschlag gezählt (AR-04-07) | CLOSED |
| T-04-53 | Repudiation | ohne | mitigate | zwei Modelle, Owner-Stichprobe, Kanarienabgleich | `04-ANNOTATION.md:78-102` (Stichprobe; Präfix 0 Mal in 1136 Kandidaten und 423 Widersprüchen); G-1 bis G-5 in 04-24 bis 04-27 geschlossen | CLOSED |
| T-04-54 | Info Disclosure | ohne | mitigate | Aggregat im Log, Vorlage nur lokal, Ausgabe-Tor | eigene Prüfung der Protokolle 51590133236 und 51512678632: nur Zeilen `ANNOTATE-*` mit Kennung und Zahlen; die 120 Kennungen sind über `eval/holdout_split.json` ohnehin öffentlich; das Artefakt trägt den Lauf nur versiegelt (`annotate/holdout_run.py:342`) | CLOSED |
| T-04-55 | Tampering | ohne | mitigate | SHA256SUMS je Lauf, Hash des Laufordners im Repo | `annotate/runs.sha256` (db22d94a für run.sealed, 74a04031 für SHA256SUMS, Commit 1f11b10), gleich den Werten im Protokoll von 51590133236 (`ANNOTATE-SEALED`); Tests `tests/test_ci_annotate.py:1056,1075,1136`; Restwirkung AR-04-05 | CLOSED |

### CI-Beleg, Siegel, Gate, Trockenlauf (04-18, 04-19, 04-23)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-48 | Repudiation | ohne | mitigate | Container auf amd64 und arm64, Messzeilen je Architektur, Lauf-URL | M: `arch` amd64 und arm64, `run_url` auf Lauf 51358712064 (S1) | CLOSED |
| T-04-49 | Info Disclosure | ohne | mitigate | nur Fingerabdrücke, canary.sh | wie T-04-29; Grenze Hinweis 5, seit 04-30 im Code geschlossen (T-04-85) | CLOSED |
| T-04-50 | EoP | ohne | mitigate | Geheimnis nur in der Umgebung mit Pflichtfreigabe, Workflow-Test | API 25.12.2026: `release-gate` mit `required_reviewers` street1983nk und Zweigregel `main`; das Geheimnis liegt nur dort, nicht auf Repo-Ebene; Tests `tests/test_workflows.py:1786,1792,1812,1831`. Hinweis 6 | CLOSED |
| T-04-51 | Tampering | ohne | mitigate | sha256 vor jeder Messung, AESGCM, wachsendes Register | wie T-04-15; `eval/seal_holdout.py:385-405` (gekipptes Bit, fremder Hash, keine Zeile bei Abweisung) | CLOSED |
| T-04-52 | Info Disclosure | ohne | mitigate | getrennte Verzeichnisse, Disjunktheitstest, Pfad-Tor | `eval/seal_holdout.py:517-547`; Tests `tests/test_holdout_seal.py:595,645`, `tests/test_ci_corpus_budget.py:887`. Seit 04-31 deckt ein eigenes Pfad-Tor den Klartext-Ordner ab (T-04-87), seit 04-33 ist er gelöscht (T-04-14) | CLOSED |
| T-04-61 | Repudiation | ohne | mitigate | Push-Tor vor 04-20, grüne Läufe auf dem SHA | a13607f, alle sechs Workflows success (`04-23-SUMMARY.md:54`), vor Lauf 1 am 24.12.2026 | CLOSED |
| T-04-62 | Info Disclosure | ohne | mitigate | Lauf ohne Schlüssel, Protokollprüfung, Register vorher gleich nachher | Lauf 51487698960: `GATE-REFUSED reason=KeyNotAvailable`, 0 Artefakte, Register 1 gleich 1 (`04-23-SUMMARY.md:105-110`). Der Name der Variablen steht im Protokoll; er ist öffentlicher Inhalt von gate.yml (`04-23-SUMMARY.md:139-141`) | CLOSED |

### Phasentor und Grundlauf (04-21, 04-22)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-56 | Repudiation | ohne | mitigate | check_manifest --strict als Test, Torbericht, offener Entscheid sperrt | Tests `tests/test_zoo_manifest.py:799,809,818` (genau Z07 offen, jede weitere Lücke rot); `04-GATE.md`; Entscheid AR-04-08 gefallen; seit 04-38 keine Klasse mehr offen, strenger Lauf Exit 0 | CLOSED |
| T-04-57 | Repudiation | ohne | mitigate | je Eintrag wörtlicher Owner-Entscheid mit Datum, Bedingung | `04-ACCEPTED-RISKS.md` AR-04-01 bis AR-04-08 je mit Wortlaut, Datum 25.12.2026 und Bedingung für Neubewertung. Form des Entscheids: Hinweis 7 | CLOSED |
| T-04-58 | Repudiation | ohne | mitigate | Grundlauf mit zwei Basislinien und Obergrenze, Artefakt, Zahlen im Torbericht | `04-BASELINE.json`; `wf/python.yml:125-142`; `04-GATE.md` 3.1 | CLOSED |
| T-04-59 | Repudiation | ohne | mitigate | Obergrenze mit Recall 1,0, Positivkontrolle mit Exit 2 | `eval/run_baseline.py:710-711`; Tests `tests/test_eval_baseline.py:248,513,524` | CLOSED |
| T-04-60 | Info Disclosure | ohne | mitigate | Aggregatprüfung vor dem Schreiben, Test gegen Gold-Texte im Artefakt | `eval/run_baseline.py:607-625`; Tests `tests/test_eval_baseline.py:646,659,729` | CLOSED |

### Gold der Form 2 (04-24, 04-25)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-63 | Tampering | high | mitigate | Ausschluss A mit Gegenkontrolle, TRAP_KINDS per Test, Mutationsprobe A | `corpus/build_testset.py:1874-1965`; Tests `tests/test_gold_occurrences.py:477,489,499,510`; Mutation "A aus" mit 2 roten Tests (`04-24-SUMMARY.md:89-100`) | CLOSED |
| T-04-64 | Repudiation | high | mitigate | alte Form Byte für Byte, sha256 je Datei vor und nach, AST-Test ohne Schreibaufruf | `corpus/regold.py:574-577`; Tests `tests/test_gold_occurrences.py:228,855,1004,1317` | CLOSED |
| T-04-65 | Info Disclosure | medium | mitigate | Protokoll nur Kennung und Zahlen, Fingerabdrücke, Holdout nicht gelesen | `corpus/regold.py:578,606-611`; Test `tests/test_gold_occurrences.py:855`; Vollsuite mit leerem `PII_TESTSET_DIR` (`04-24-SUMMARY.md:145-149`) | CLOSED |
| T-04-66 | Tampering | medium | mitigate | F3 mit Schwelle 8, short_unmarked, Mutationsprobe F3 | `corpus/build_testset.py:176,1559-1560,1850-1851`; Tests `tests/test_gold_occurrences.py:453,552`; Mutation "F3 aufgehoben" mit 2 roten Tests | CLOSED |
| T-04-67 | Tampering | high | mitigate | E2 aus Originalwert und Leseform, Gegenkontrolle | `eval/run_baseline.py:464-467`; Tests `tests/test_eval_baseline.py:476,489`; Mutation M7 mit 2 roten Tests (`04-25-SUMMARY.md:119-130`) | CLOSED |
| T-04-68 | Repudiation | high | mitigate | sha256 je Datei vor und nach, git diff --quiet, Test | Tests `tests/test_ci_corpus_budget.py:386`, `tests/test_gold_occurrences.py:829`; `git diff --quiet -- ci/corpus/ci_corpus` Exit 0 (`04-25-SUMMARY.md:145`) | CLOSED |
| T-04-69 | Tampering | medium | mitigate | Toleranz nur an der erwarteten Stelle, zwei Kandidaten, read_deviations | `corpus/build_testset.py:1547,1754,2003`; Tests `tests/test_gold_occurrences.py:661,676,704,720`; Mutationen M2, M5, M6 | CLOSED |

### Neues Siegel, Neuauswertung, drittes Push-Tor (04-26 bis 04-28)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-70 | Info Disclosure | high | mitigate | blocking-human, regold hängt die Zeile vor dem Lesen an, Probeöffnung, Register nur wachsend, Zielstand 12 | Owner-OK wörtlich (`04-26-SUMMARY.md:65-74`); `corpus/regold.py:545-546,564-571`; Tests `tests/test_gold_occurrences.py:1259,1288`; Register nach dem Plan bei 12 Zeilen (Zeilen 11 und 12), heute 17. Seit 04-32 verlangt `--part holdout` ein `--commit` (`corpus/regold.py:547-548`) und bricht ohne Klartext-Ordner vor der Registerzeile ab (`:556-562`). Die Lesewege der Testsuite sind seit 04-29 geschlossen (T-04-80) | CLOSED |
| T-04-71 | EoP | high | mitigate | --reseal nur über key_from_environment, keine Erzeugung, Owner fährt den Befehl | `eval/seal_holdout.py:622-648` (`--key-file` zusammen mit `--reseal` bricht ab, `:637-638`); Tests `tests/test_holdout_seal.py:1199,1213,1232`; der Owner fuhr den Befehl, der Ausführer setzte die Variable nie (`04-26-SUMMARY.md:76`) | CLOSED |
| T-04-72 | Tampering | high | mitigate | sha256 120 von 120 vor dem Siegel, Abbruch, Test | `eval/seal_holdout.py:651-658` vor `:665`; Tests `tests/test_holdout_seal.py:1296`, `tests/test_build_testset.py` (`HOLDOUT_ROWS_WITHOUT_COUNTS`) | CLOSED |
| T-04-73 | Repudiation | medium | mitigate | altes Archiv mit sha256-Namen, previous_archive, holdout-seal-1 bleibt | `eval/holdout_split.json:272-276`; lokal `holdout.ea207833a430.sealed` (14.745.628 Byte, gitignoriert über `.gitignore:28`); Release holdout-seal-1 mit Digest `ea207833...eea7` (API 25.12.2026) | CLOSED |
| T-04-74 | Repudiation | high | mitigate | run.sealed und SHA256SUMS vor dem Schlüssel gewogen, Bindung 120 von 120 | `annotate/remerge.py:341-365,402-422,719-723`; Tests `tests/test_remerge.py:591,673,688,710,729`; Mutationen M1 bis M5 (`04-27-SUMMARY.md:149-160`) | CLOSED |
| T-04-75 | Info Disclosure | high | mitigate | Log nur Aggregat, Vorlage nur außerhalb des Baums mit sha256 | `annotate/remerge.py:321-324,686-696,699-714`; Test `tests/test_remerge.py:406` (Log ohne vorbereitete Werte mit Positivkontrolle, Vorlage nur im Ausgabeordner); die Restwirkung aus Hinweis 1 (Vorlagen in `pii-merge-lauf2` ohne technischen Schutz) ist entfallen, der Ordner ist seit 04-33 gelöscht (M: holdout_klartext_geloescht.geloescht) | CLOSED |
| T-04-76 | Tampering | medium | mitigate | replay statt ask_once, AST-Test ohne Netzimporte, scheiterndes ask_once, keine Modellschlüssel | `annotate/remerge.py:335-337,744`; Tests `tests/test_remerge.py:518,554,635` | CLOSED |
| T-04-77 | Repudiation | high | mitigate | blocking-human mit genau einem SHA, Commit-Liste und Autorzeilen | f977376 wörtlich freigegeben (`04-28-SUMMARY.md:72`). Der zweite Push (149bd7c bis 0a7c8e4) ist seit daafc73 belegt: Nachtrag `04-28-SUMMARY.md:157`, Frage wörtlich "Darf ich die 4 PII-Commits (149bd7c bis 0a7c8e4) auf den Hauptzweig auf GitHub pushen?", Antwort wörtlich "Ja", 25.12.2026, 08:39 UTC. `git rev-parse origin/main` ergibt 0a7c8e4, die Spitze der freigegebenen Spanne; Autorzeilen 4 von 4 street1983nk | CLOSED |
| T-04-78 | Tampering | high | mitigate | anonymer Download gegen den Pin, gate.yml wiegt vor dem Öffnen | `wf/gate.yml:66-74`; zweite Linie `eval/holdout.py:354-360`, Tests `tests/test_holdout_seal.py:156,931`; Asset-Digest gleich Pin (API), erstes KiB ohne tar-Kopf; Protokoll 51753899970 mit `fetched.sealed: OK`. Hinweis 3, seit 04-30 als Test gehalten (`tests/test_workflows.py:2126-2207`, T-04-84) | CLOSED |
| T-04-79 | Info Disclosure | high | mitigate | Aggregat-Ausgabe von gate_run.py, Protokollprüfung mit eigenem Muster | `eval/gate_run.py:168-218`; eigene Prüfung von 51753899970 (398 Zeilen): 0 Holdout-Kennungen, 3 verschiedene 64-Hex-Werte (Pin, uv-Cache-Schlüssel, Artefakt-Digest), 4 maskierte Zeilen, kein 32-Byte-base64. Hinweis 2, seit 04-30 erledigt (T-04-83) | CLOSED |

### Laufzeitsperre, drei Hinweise, Pfad-Tor (04-29 bis 04-31, zweiter Durchgang)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-80 | Info Disclosure | high | mitigate | Leser nur des Entwicklungsteils, Laufzeitsperre über den Holdout-Pfad am Standardort und unter PII_TESTSET_DIR | `tests/test_build_testset.py:862,892-912,1041`; `tests/test_build_testset_multilingual.py:117-131,921-922`; in beiden Modulen 0 Treffer auf die Namen des Klartext-Ordners und des Holdout-Golds; Sperre `tests/conftest.py:121,147-221` (Standardort `:209`, PII_TESTSET_DIR `:210`). Beweislauf an einer Kopie mit Köder: 181 und 4878 passed, 0 Mal HoldoutLocked (`04-29-SUMMARY.md:103-104`); eigener Lauf grün | CLOSED |
| T-04-81 | Repudiation | high | mitigate | Positivkontrolle, Gegenkontrolle unter tmp_path, Pflicht der aktiven Sperre außerhalb des Abbilds, Mutationsprobe mit altem Leser | `tests/test_holdout_lock.py:62-67` (Pflicht außerhalb des Abbilds), `:70-80` (Sperrfehler statt FileNotFoundError), `:84-99` (scandir, listdir, glob), `:102-113` (Pfad mit ".."), `:116-126` (Gegenkontrolle); Mutationen `04-29-SUMMARY.md:69` (Hook aus: 4 rot, je FileNotFoundError) und `:105` (alter Leser: 3 Mal HoldoutLocked); eigener Lauf grün | CLOSED |
| T-04-82 | Info Disclosure | medium | mitigate | nur Dateien des Entwicklungsteils nach Manifest, Zahl 280, nichts aus dem Holdout-Ordner, Kopie gelöscht, Owner-Freigabe | Owner-Wortlaut "Ja" (`04-29-SUMMARY.md:56`); 280 Dokumente nach Manifest, nichts aus dem Klartext-Ordner gelesen, gelistet oder kopiert (`:102`); Kopie gelöscht (`:106`); eigene Prüfung 25.12.2026: `test -e /c/Users/Student/pii-testset-dev-04-29` ergibt 1 | CLOSED |
| T-04-83 | Info Disclosure | medium | mitigate | beim Teil holdout nur Dokument, Kategorie und Zahl; Ende-zu-Ende-Test, Gegenkontrolle, Mutationsprobe | `eval/run_baseline.py:110,298-304,704-709`; `eval/gate_run.py:55,207`; Ende zu Ende `tests/test_holdout_seal.py:795-850` (weder Wert noch Fingerabdruck, kein `print=`); `tests/test_eval_baseline.py:316,332,346`; Mutation `04-30-SUMMARY.md:77` (3 von 4 rot) | CLOSED |
| T-04-84 | Tampering | medium | mitigate | gate_order_findings mit Selbstprüfungen, zweite Linie open_sealed | `tests/test_workflows.py:2126-2207` (Regel und Selbstprüfungen: vertauscht, ohne sha256sum oder Pin, andere Datei, kein Wiegeschritt, Sammelfall); `wf/gate.yml` seit 87d3585 unverändert (`git diff --quiet` Exit 0); zweite Linie `eval/holdout.py:354-360` | CLOSED |
| T-04-85 | Info Disclosure | medium | mitigate | canary.sh --step-logs mit Positivkontrolle, leerer Ordner ist ein Fehler | `ci/canary.sh:55-122` (vor dem Sourcen von `ci/lib.sh`, Positivkontrolle zuerst, auch Hex-Form, ein leerer oder fehlender Ordner ist ein Fehler); Suchschritte `wf/sandbox.yml:763` und `wf/python.yml:156`, je mit `if: always()`; `tests/test_ci_canary_step_logs.py`; Mutationen `04-30-SUMMARY.md:95`; eigener Lauf grün. **Beleg am echten Runner:** am Runner belegt auf 9e7924f: Lauf 51800647153 (amd64 Job 160142817893, arm64 Job 160142818274) und Lauf 51800647183, je Positivkontrolle und `hits=0` (Nachtrag 25.12.2026) | CLOSED |
| T-04-86 | Info Disclosure | high | mitigate | Ordner unter RUNNER_TEMP, kein Upload-Schritt nennt ihn, Regel mit Selbstprüfung | Regel `tests/test_workflows.py:2243-2273`, Upload-Verbot `:2270-2272`, Selbstprüfungen ab `:2289`; die einzigen Upload-Pfade `wf/sandbox.yml:729` (`${{ runner.temp }}/measurements/`) und `wf/python.yml:143` (`04-BASELINE-ci.*`) überlappen `step-logs` nicht, auch nicht über einen Elternordner; am Runner auf 9e7924f: Artefakte nur `sandbox-measurements-amd64`, `sandbox-measurements-arm64`, zwei `*.dockerbuild` (51800647153) und `eval-baseline-report` (51800647183), keine Schrittausgaben (Nachtrag 25.12.2026) | CLOSED |
| T-04-87 | Info Disclosure | high | mitigate | plain_folder mit Aufruferprüfung gegen PLAIN_READERS, statisches Tor mit Positivkontrolle, Mutationsproben M1, M2, M4, M5 | `eval/holdout.py:229-253` (erst Aufrufer, dann Sperre, erst dann ein Pfad); `tests/test_holdout_seal.py:1405-1432` (fremder Aufrufer, Hochstapler mit dem Namen eines Lesers), `:1561-1613` (kein anderes Modul nennt die Namen, unter ci/ fragen nur die drei Leser, Positivkontrolle); Mutationen `04-31-SUMMARY.md:71-78`. Restlicht: Hinweis 13 | CLOSED |
| T-04-88 | EoP | medium | mitigate | Test auf das genaue Tupel, Mutationsprobe M1, Erweiterung nur als sichtbarer Diff am Tresor | `eval/holdout.py:124`; `tests/test_holdout_seal.py:1363,1377-1378`; M1 (vierter Eintrag, 2 rot) | CLOSED |
| T-04-89 | Info Disclosure | medium | mitigate | PLAIN_LOCK_VAR aus conftest.py, zum Zeitpunkt des Aufrufs gelesen, Unterprozess-Fall mit Gegenkontrolle, Mutationen M3 und M6 | `tests/conftest.py:218`; `eval/holdout.py:222-227,245-252`; Kindprozess mit Gegenkontrolle `tests/test_holdout_lock.py:169-196`; nur drei Module nennen die Variable (`tests/test_holdout_seal.py:1498,1581-1588`); M3 (3 rot), M6 (1 rot) | CLOSED |

### Wiederherstellung, Löschung, dritter Anbieter, Buchführung (04-32 bis 04-35, zweiter Durchgang)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-90 | Info Disclosure | high | mitigate | Probe in TemporaryDirectory mit Löschen auch nach Abbruch, --into nur außerhalb des Baums und neu, bei Abweichung abgeräumt, Hinweis auf Löschen nach Gebrauch | `eval/seal_holdout.py:845-847,872-876,878-884,886`; Tests `tests/test_holdout_seal.py:1729,1805-1817,1915-1950`; Mutationen P1 und Q1 (`04-32-SUMMARY.md:75,79`); eigene Prüfung 25.12.2026: kein Ordner `holdout-*` im Temp | CLOSED |
| T-04-91 | Repudiation | high | mitigate | open_sealed je Archiv mit genau einer Zeile, Vergleich gegen Platte und festgehaltenen sha256, Exit 2 bei jeder Abweichung, Registertest kennt Plan 04-33 mit Positivkontrolle | `eval/seal_holdout.py:783-790`, `eval/holdout.py:371-379`; Abweichung endet in Exit 2 (`eval/seal_holdout.py:794-809,856-858,949-952`); `tests/test_holdout_seal.py:660,700-704` (Plan 04-33 mit Positivkontrolle), `:1710-1762`; Register 15 auf 17, `git diff 87d3585..HEAD` +2/-0 | CLOSED |
| T-04-92 | EoP | high | mitigate | nur reseal_key und key_from_environment, --key-file abgewiesen, nie erzeugt, Mutationsprobe | `eval/seal_holdout.py:622-632,837-838,844,863-864,877`; `tests/test_holdout_seal.py:1701-1704,1835-1851`; Mutation P4 (`04-32-SUMMARY.md:78`, 6 rot) | CLOSED |
| T-04-93 | Info Disclosure | medium | mitigate | assert_only_aggregates über den Bericht, Test ohne Wert und Text in stdout und stderr mit Positivkontrolle | `eval/seal_holdout.py:753-760,810-817`; `tests/test_holdout_seal.py:1820-1832`; Protokoll der echten Probe: 4 Zeilen, 0 fremde, 0 Hex-64 außer den Pins, 0 base64 (M: holdout_klartext_geloescht.probe.protokoll) | CLOSED |
| T-04-94 | Repudiation | high | mitigate | Löschung nur nach COMPARE 122 von 122 und Owner-Freigabe, Task 3 entfällt bei jeder Abweichung | M: holdout_klartext_geloescht.probe.zeilen (`COMPARE files=122 equal=122 differs=0 missing=0 extra=0`, `TOTAL result=ok`). Die Reihenfolge belegt das Werkzeug: `--restore-probe` bricht ohne Klartext-Ordner ab (`eval/seal_holdout.py:841-843`), equal=122 bei missing=0 heißt, der Ordner lag bei der Probe vollständig vor. Geöffnet und gelöscht hat der Owner selbst (M: geloescht.wer); sein Protokoll steht wörtlich im Nachtrag von `04-33-SUMMARY.md` (Abschnitt Task 1) | CLOSED |
| T-04-95 | Info Disclosure | medium | mitigate | Remove-Item ohne Papierkorb, Fehlen mit test -e belegt, pii-merge-lauf2 als eigene Owner-Frage, Sicherungen beim Owner nur Siegel | M: holdout_klartext_geloescht.geloescht und lauf2_artefakt_gesichert; Owner-Wortlaut "Ok" zu `pii-merge-lauf2` (`04-33-SUMMARY.md:52`); eigene Prüfung 25.12.2026: `test -e` 1 für `pii-testset/holdout-plain`, `pii-merge-lauf2`, `pii-testset-dev-04-29` und den Worktree-Standardort; Namenssuche unter `C:\Users\Student` bis Tiefe 7 samt AppData 0 Treffer (Positivkontrolle mindestens 20); der Sicherungsordner des Owners trägt nach Namen nur Schlüssel und Siegel (Hinweis 15) | CLOSED |
| T-04-96 | Repudiation | medium | mitigate | Register 15 auf 17, nur gewachsen, committet; Abbrüche danach ohne Zeile | `.planning/holdout-openings.jsonl` 17 Zeilen, Zeilen 16 und 17 mit "Plan 04-33" und den beiden Pins, committet in 730c800, `git diff 87d3585..HEAD` +2/-0; M: register_nach_jedem_abbruch 17, register_sha256_unveraendert true | CLOSED |
| T-04-97 | Repudiation | medium | mitigate | Bedingungen wörtlich mit Datum in 04-TERMS.md, Nachtrag der gelaufenen Arme in 04-20-SUMMARY.md | `04-TERMS.md:85-120` (Abschnitt 7, H1 bis H5 und M1 bis M4 mit Fassung und Abruf 25.12.2026, "Nicht gelesen" in `:120`); `04-20-SUMMARY.md:236-252` (3 Anfragen, 2 Entwicklungsdokumente, 0,121766 $, nur aus probe.json und failure.json) | CLOSED |
| T-04-98 | Info Disclosure | medium | mitigate | nach Owner-Entscheid A: Arm, Host und Fixture entfernt, Test auf die Hosts der Probe | Owner-Entscheid Weg A (`04-34-SUMMARY.md:48`); `annotate/ask_models.py:273` (Allowlist nur aus MODELS), MISTRAL und Antwortform chat entfernt (135b3a3); `annotate/probe_local.py:117-125` (drei Arme); Fixture fehlt (`test -e` 1); Tests `tests/test_ci_annotate.py:3348,3354`; Mutationen S1 bis S3 (`04-34-SUMMARY.md:67-71`) | CLOSED |
| T-04-99 | Repudiation | low | mitigate | FP-4-Zeilen nach Inhalt berichtigt, Zähler gegen die Platte, Ledger nur über die Werkzeuge, Blocker als GELÖST mit Beleg | `.planning/ROADMAP.md:9,239,468`, jede Plannummer 04-01 bis 04-36 genau einmal (eigene Zählung); `.planning/WINDOWS.md:3-6` (open 1, waived 1, fixed 6, total 8); `.planning/STATE.md:32,279-281`; 04-13 und 04-15 mit `status: complete` | CLOSED |

### Push-Tor des Abschlusses (04-36, zweiter Durchgang)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-100 | Repudiation | high | mitigate | Task 2 von 04-36: blocking-human mit genau einem SHA, Commit-Liste und Autorzeilen gezeigt, Wortlaut im SUMMARY | Steht: `04-36-PLAN.md:75-101,109`; origin/main auf 0a7c8e4, dem zuletzt freigegebenen SHA (`04-28-SUMMARY.md:157`); 45 lokale Commits, alle street1983nk <k.cherif@outlook.de> als Autor und Committer, 0 Trailer, 0 "closes". Bedingung zum Schließen: Abschnitt Open Threats | CLOSED (Nachtrag 25.12.2026: Freigabe wörtlich für 9e7924f, origin/main = 9e7924f, sechs Workflows grün) |
| T-04-101 | Repudiation | high | mitigate | Task 1 von 04-36: secure-phase vor dem Push, threats_open 0 als Bedingung, sonst kein Push | Steht: dieser Durchgang lief vor dem Push (origin/main unverändert 0a7c8e4); Stoppregel `04-36-PLAN.md:65,70-71`; Frontmatter `threats_open: 0` nach Weg A. Bedingung zum Schließen: Abschnitt Open Threats | CLOSED (Nachtrag 25.12.2026: Durchgang 9e7924f vor dem Push) |

### Lückenschluss Z07, Benachrichtigungen, zurückgenommene Kopie (04-37 bis 04-40, dritter Durchgang)

| Threat ID | Category | Severity | Disposition | Mitigation | Evidence | Status |
|-----------|----------|----------|-------------|------------|----------|--------|
| T-04-102 | Repudiation | high | mitigate | Z07-Datei bescheinigt eine Klasse, die sie nicht zeigt (Markerzeile im sichtbaren Ausschnitt): Task 2: Geometrietest ohne Leseengine aus Pixeln und srcRect, mit Positivkontrolle an einem Bild wie der alten Datei; Task 3: Zuschnitt-Dreiklang mit der gepinnten Engine | `tests/test_zoo_cropped_image.py:195-210`, Positivkontrolle `:228`; Dreiklang im Container `tests/test_container_zoo_cropped.py`, M:z07_container_lokal; am Stand c4c0a48 erneut 5 von 5 grün (amd64) | CLOSED |
| T-04-103 | Information Disclosure | high | mitigate | Kontoname des Erzeugerrechners in den Autorfeldern der neu gebauten Datei im öffentlichen Repo: Task 2: neutraler UserName vor dem Bau gesetzt und im finally zurückgesetzt, Test der Autorfelder gegen eine Erlaubnisliste mit Positivkontrolle; Messungen nennen nur Zählungen, der Name steht in keiner Datei, keinem Protokoll und keinem Commit; die übrigen Dateien entscheidet der Owner (Task 1, Befund B) | `build_windows.ps1` setzt die neutrale Identität und stellt sie im `finally` zurück; `tests/test_zoo_cropped_image.py:213-222`; eigene Suche des Prüfers in Z07, Diff und Commit-Texten 0 Treffer, Kontrolle schlägt an | CLOSED |
| T-04-104 | Repudiation | medium | mitigate | Messung an einem Abbild, das nicht dem committeten Stand entspricht, oder mit ungepinnter Engine: Task 3: Abbild aus dem committeten Stand mit Revisions-Label, Fassung vom Werkzeug erfragt (tesseract --version, dpkg-query) und gegen den Pin im Dockerfile gehalten; eine falsche Fassung ist ein Fehlschlag | `tests/test_container_zoo_cropped.py:292-294`, Pin gleich `backend/Dockerfile:93` | CLOSED |
| T-04-105 | Denial of Service | medium | mitigate | Docker-Strang eines anderen Projekts gestört: Docker-Tor mit Zuteilung durch die Hauptsitzung, ohne laufenden Container, mit RAM- und Plattengrenze; nur eigene Namen werden entfernt | Ablaufregel, nur im Protokoll belegt (04-37-SUMMARY), im Code nicht prüfbar | CLOSED |
| T-04-106 | Information Disclosure | medium | mitigate | Markerwert in Messzeile, Schrittzusammenfassung, Artefakt oder Fehlermeldung: nur Wahrheitswerte, Zählungen und Fingerabdrücke; Assert-Tor des Zoos über beide neuen Module; der Kanarienscan der Schrittausgaben in sandbox.yml läuft weiter | `zoo/reading_z07.py:47-62`, Assert-Tor `:579`, Kanarienscan `wf/sandbox.yml:771` | CLOSED |
| T-04-107 | Repudiation | high | mitigate | Containerfall läuft am Runner still nicht (abgewählt, nicht gesammelt): Task 3: Leseschritt verlangt l_04_zoo_z07 je Architektur, ein fehlender Schlüssel ist Exit 2; Regel über sandbox.yml mit Selbsttest | `wf/sandbox.yml:729`, fehlender Schlüssel ist Exit 2, Regel mit Selbsttest; Beleg am Runner folgt mit 04-39 Task 3 | CLOSED |
| T-04-108 | Repudiation | high | mitigate | benannte Verweigerung schläft in einer Umgebung, in der die Engine stehen muss: Task 1: PII_OCR_REQUIRED=1 im Testschritt von python.yml, PII_IN_CONTAINER=1 im Container; dort ist eine Verweigerung rot; Regel über python.yml mit Selbsttest; Task 2 Lauf (b) als Gegenprobe | `wf/python.yml:118`, Regel und Selbsttest `tests/test_zoo_engine_rule.py:341 ff.` | CLOSED |
| T-04-109 | Repudiation | high | mitigate | Eintrag mit übernommenen oder geschätzten statt gemessenen Angaben: Task 2: Vorbedingung z07_container_lokal mit allen Urteilen und gleichem Pin; sha256 und Byte-Zahl aus der Datei mit zwei Werkzeugen; Marker und proof gleich der Tabelle, sonst weist check_manifest ab | sha256 und 24924 Byte vom Prüfer nachgerechnet, gleich `zoo/manifest.stage_b.json:302-303` | CLOSED |
| T-04-110 | Repudiation | medium | mitigate | Z07 verlässt die Liste offener Klassen nicht im selben Commit, oder eine Lücke reißt später unbemerkt wieder auf: Task 2: ein Commit mit allen fünf Dateien; strenger Lauf Exit 0 als Test; test_a_gap_torn_open_again_turns_the_phase_gate_red bleibt Positivkontrolle; keine leere Parametrisierung | `tests/test_zoo_manifest.py:776`, Positivkontrolle `:818`; strenger Lauf `entries=30 findings=0 open=0`, Exit 0 | CLOSED |
| T-04-111 | Repudiation | high | mitigate | Push ohne Freigabe, eines anderen SHA oder mit einem roten Zwischenstand eines anderen Plans: Task 2 blocking-human mit genau einem SHA, Commit-Liste mit Autorzeilen gezeigt, jeder Plan der Liste mit Self-Check PASSED; Wortlaut im SUMMARY | Steht: Vorprüfung nach 04-39 Task 2; schließt mit dem Nachtrag nach dem Push | CLOSED (Nachtrag 26.12.2026) |
| T-04-112 | Repudiation | high | mitigate | Rot am Runner durch Neustart grün gemacht oder als fremd abgetan: Task 3: kein Neustart, jedes Rot mit Lauf, Job und Zeile; Regel für deploy-harp im Kontext; Zweitlesung der Artefakte mit reading_z07.py | Steht: Regel in 04-39 Task 3; schließt mit dem Nachtrag nach dem Push | CLOSED (Nachtrag 26.12.2026) |
| T-04-113 | Repudiation | high | mitigate | Phase 4 gilt als geschlossen ohne secure-phase-Durchgang oder ohne Re-Verifikation: Task 1 vor dem Push mit threats_open 0 als Bedingung; Übergabe an die Re-Verifikation nach Task 3; 04-VERIFICATION.md schreibt nur der Verifier | Steht: dieser Durchgang liegt vor dem Push; schließt erst mit der Re-Verifikation nach dem Push | CLOSED (Nachtrag 30.12.2026) |
| T-04-114 | Tampering | medium | mitigate | Benachrichtigungszustand widerspricht dem Auftragszustand (späte review_ready nach job_stale, zwei Einträge eines Auftrags): Task 1 belegt und reproduziert ohne Zufall; Task 3 setzt die Abhilfe nach Owner-Entscheid um, mit grünem PHPUnit-Fall je Wirkung | `JobMapper.php:98,121`, `NotificationSender.php` (`replace`), `JobService.php:567-588`; `NotificationRaceTest:92`, `NotificationSenderTest:86`, `JobServiceTest:735,766,839` | CLOSED |
| T-04-115 | Repudiation | medium | mitigate | Wettlauf durch Wiederholung oder gelockerte Zusicherung verdeckt: retries bleibt 0, kein Neustart; der Playwright-Fall prüft den Endzustand je Auftrag strenger als vorher | `retries: 0`; `ci/playwright/notification.spec.ts` verlangt genau eine Meldung je Auftrag mit dem Titel des Endzustands | CLOSED |
| T-04-116 | Information Disclosure | low | mitigate | heruntergeladene Protokolle oder Trace landen im Repo: nur im Scratchpad in eigenen leeren Ordnern, nichts davon in einem Commit | unter den neuen Dateien kein Protokoll und kein Trace | CLOSED |
| T-04-117 | Denial of Service | medium | mitigate | Sperre je Auftrag hängt und blockiert weitere Übergänge: Zeitgrenze und Freigabe im finally, Test mit werfender Attrappe; bei Option B keine Sperre | `RetriedTransaction.php:51-54`, höchstens 3 Versuche, `NotificationSenderTest:109` mit werfender Attrappe; Rest: PostgreSQL ohne eigene Zeitgrenze | CLOSED |
| T-04-129 | Tampering | medium | mitigate | Die App löscht beim Zurücknehmen einer Kopie eine Datei des Nutzers (neu durch 607f3f9, im dritten Durchgang gefunden, stand in keinem Plan): nur bei gleicher Datei-ID, gleichem Pfad, gleichem ETag und frisch gelesenem gleichem Inhalt, im Zweifel bleibt sie liegen | `PublishService.php:135-185`, `PublishWithdrawalTest`, Mutant ohne die Prüfung 7 Tests rot; zwei Restlücken der Schwere niedrig gehen an Plan 04-42 (Abschnitt Dritter Durchgang) | CLOSED |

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
| AR-04-09 | T-04-118, **T-04-124**, **T-04-125** | Klarname des Owners bleibt in der Historie, als Prüfsumme in der Digestdatei und mit dem Nachnamen in der Commit-Adresse; zwei gemeinsame rsid-Werte | Owner ("ja" zu B1, "Ja" zu den drei Restrisiken) | 25.12. und 26.12.2026 |
| AR-04-08 | T-04-05, T-04-56 | **kein Restrisiko, sondern Folgeplan FP-2 vor Phase 5:** Z07 bekommt seinen Manifest-Eintrag; bis dahin hält `OPEN_WITH_OWNER_DECISION` Z07 als einzige offene Klasse | Owner ("Ok", nicht angenommen) | 25.12.2026 |
| AR-04-10 | **T-04-145** | entzogene oder verlassene Freigabe, gelöschter Nutzer: Zwischendaten bleiben höchstens bis zur Frist | Owner ("Ja" auf "Setzen wir alle sieben Punkte wie empfohlen um?"); strengere Umsetzung am 26.12.2026 genannt | 26.12.2026 |
| AR-04-11 | **T-04-137**, **T-04-153**, **T-04-154**, **T-04-155** | Reste nach Absturz oder Fehlschlag: einzelne Wörter im Protokoll des Backends, eine halbe Kopie im Ordner des Nutzers, eine Lücke bei abgeschalteter Dateisperre, eine Kopie im Temp-Ordner | Owner ("Ok") | 27.12.2026 |
| AR-04-12 | **T-04-160** | andere vom Admin installierte ExApps können im Namen der Nutzer handeln (Bauart von AppAPI) | Owner ("Ok") | 27.12.2026 |
| AR-04-13 | **T-04-161** | bis zu etwa 8600 kleine Sitzungsdateien am Tag, zusammen höchstens rund 5 MB | Owner ("Ok") | 27.12.2026 |
| AR-04-14 | T-04-164 | niedrige Reste der Störungsanzeige, N-06 und N-08 bis N-11 | Owner ("Ja", zusammen mit der Push-Freigabe für 6e3b4ab) | 30.12.2026 |
| AR-04-15 | T-04-164, T-04-165 | weitere niedrige Reste der Störungsanzeige und des Dateiabrufs, N-13 bis N-18 | Owner ("Ja", zusammen mit der Push-Freigabe für 148d467) | 30.12.2026 |

*Die Bedingungen für Neubewertung stehen je Eintrag in `04-ACCEPTED-RISKS.md`. An Phase 5 gebunden
sind AR-04-02, AR-04-04 und AR-04-08, an Phase 12 AR-04-01 und AR-04-06, an Phase 15 AR-04-06, an
jeden neuen bezahlten Lauf AR-04-05 und AR-04-07.*

*Zweiter Durchgang: `04-ACCEPTED-RISKS.md` ist seit 87d3585 unverändert; kein neuer Eintrag, keine neue
Disposition accept.*

---

## Owner-Entscheid Weg A (Push-Tor von 04-36)

Anlass: Der zweite Durchgang fand T-04-100 und T-04-101 offen. Ihre Gegenmaßnahme sind Task 2 (Freigabe
genau eines SHA) und Task 3 (Push) von 04-36; 04-36 Task 1 verlangt aber `threats_open: 0`, bevor Task 2
läuft. Streng gezählt hätte der Plan an seiner eigenen Gegenmaßnahme angehalten.

Weg A laut Prüfbericht des zweiten Durchgangs: Die Bedingung von 04-36 Task 1 zählt alle Bedrohungen außer
T-04-100 und T-04-101, deren Gegenmaßnahme Task 2 und 3 selbst sind. 04-SECURITY.md führt beide als offen
bis zum Push mit der genauen Bedingung. Nach dem Push schließt ein Nachtrag sie mit Beleg.

| Frage der Hauptsitzung | Antwort des Owners | Datum |
|---|---|---|
| "Soll ich Weg A nehmen?" | wörtlich "Ok" | 25.12.2026 |

**Regel:**

1. `threats_open` im Frontmatter zählt T-04-100 und T-04-101 nicht, weil ihre Gegenmaßnahme Task 2 und 3
   von 04-36 sind. Beide stehen in `pending_push_gate` und im Register mit dem Status "OFFEN BIS ZUM PUSH".
2. Nach dem Push schließt ein Nachtrag in dieser Datei (Muster: Nachtrag vom 18.12.2026 in
   `03-SECURITY.md`) beide mit: Wortlaut der Freigabe mit SHA und Datum (in `04-36-SUMMARY.md`),
   freigegebener SHA gleich `git rev-parse origin/main`, alle Workflows des SHA grün (Lauf-Nummern),
   Suchschritte über die Schrittausgaben in sandbox.yml (amd64 und arm64) und python.yml mit
   Positivkontrolle und 0 Treffern. Damit ist auch der Beleg am Runner für Hinweis 5, T-04-85 und
   T-04-86 erbracht.

---

## Open Threats

**Zweiter Durchgang (27c9796): keine sperrende Bedrohung offen.** Offen bis zum Push sind T-04-100 und
T-04-101; nach dem Owner-Entscheid Weg A zählen sie nicht in `threats_open`.

**Nachtrag 25.12.2026:** beide nach dem Push geschlossen, siehe Abschnitt Nachtrag am Ende.

| Threat ID | Category | Severity | Status | Was schon steht | Was beim Push noch geschehen muss |
|---|---|---|---|---|---|
| **T-04-100** | Repudiation | high | OFFEN BIS ZUM PUSH | `04-36-PLAN.md:75-101` (Freigabe wörtlich mit SHA und Datum, kein Push vor der Freigabe) und `:109` (genau den freigegebenen SHA pushen). origin/main steht auf 0a7c8e4, dem zuletzt freigegebenen SHA. Die 45 lokalen Commits tragen alle street1983nk <k.cherif@outlook.de> als Autor und Committer, 0 Trailer, 0 "closes" | (1) Vorprüfung als Dateien mit echtem Exit-Code; (2) dem Owner die Commit-Liste mit Autorzeilen zeigen; (3) wörtliche Freigabe genau eines SHA, nämlich des Commits, der dieses 04-SECURITY.md trägt; (4) genau diesen SHA pushen; (5) danach `git rev-parse origin/main` gleich dem freigegebenen SHA; (6) Wortlaut, SHA und Datum in `04-36-SUMMARY.md` |
| **T-04-101** | Repudiation | high | OFFEN BIS ZUM PUSH | Dieser Durchgang lief vor dem Push (origin/main unverändert 0a7c8e4). Stoppregel `04-36-PLAN.md:65`, Prüfbedingungen `:70-71` | dieses 04-SECURITY.md committen; in Task 1 lesend prüfen, dass `threats_open: 0` und `status: verified` dastehen; kein Push vorher; nach dem Push der Nachtrag nach der Regel von Weg A |

### Stand des ersten Durchgangs (87d3585; Zeilenangaben auf diesem Stand, beide inzwischen CLOSED)

Beide offenen Punkte sperren den Phasenabschluss. T-04-14 ist eine Lücke am Mechanismus selbst
(ein ungeschützter zweiter Zugang zum Holdout); T-04-77 ist ein fehlender Nachweis und ohne
Code-Änderung zu schließen.

| Threat ID | Category | Was fehlt | Gesucht in | Abhilfe |
|-----------|----------|-----------|-----------|---------|
| **T-04-14** | Info Disclosure (Severity ohne, fail-closed kritisch) | Seit 04-19 liegt der Holdout ein zweites Mal vor, **unverschlüsselt**: `eval/seal_holdout.py:456-486` verschiebt die 120 Dokumente und ihr Gold nach `<testset>/holdout-plain/` und löscht nichts (heute 122 Dateien unter `C:\Users\Student\pii-testset\holdout-plain`, nur gezählt). Das Pfad-Tor schützt nur `PII_HOLDOUT_KEY_FILE`, `PII_HOLDOUT_KEY` und `holdout-sealed` (`eval/holdout.py:80,89`); `holdout-plain` steht ungeprüft in drei ci-Modulen und sieben Testmodulen. Vier Tests lesen Holdout-Klartext, sobald der lokale Testsatz am Standardort liegt (`REPO_ROOT.parent/pii-testset`, also im Haupt-Checkout auf dem Rechner des Owners): `tests/test_build_testset.py:842` (liest und hasht jedes Holdout-Dokument über `_located`, `:863-871`), `:884` (liest `holdout-gold.jsonl` samt Werten über `_gold_lines`, `:874-881`), `:987` im Fall `holdout` (liest `holdout-gold.jsonl`), `tests/test_build_testset_multilingual.py:824` (vergleicht das deutsche Gold samt Feld `text`, also auch die Werte der 72 deutschen Holdout-Dokumente; scheitert der Vergleich in `:863`, druckt pytest die Listen mit den Werten ins Terminal) und `:965`. Keiner dieser Lesewege fragt nach einem OK oder schreibt eine Registerzeile. Einziger Schutz ist eine Gewohnheit aus 04-24 (Abweichung 3: Vollsuite mit `PII_TESTSET_DIR` auf leerem Ordner), die in keiner conftest, keinem Workflow und keiner Projektregel steht. Öffnungen über die Testsuite erschienen im Register nie | `eval/holdout.py:80-89`; `tests/test_holdout_seal.py:458-506`; die vier Tests; `backend/tests/conftest.py` und `backend/pyproject.toml` (kein `PII_TESTSET_DIR`); `wf/python.yml`; `04-19-SUMMARY.md:173,197`; `04-24-SUMMARY.md:145-149` | (1) Die Lese-Helfer der vier Tests lesen nur den Entwicklungsteil (`documents/`, `gold.jsonl`); den Holdout prüfen schon `seal_holdout.py` beim Siegeln (sha256 120 von 120, Form 2) und der Gate-Lauf. Wer den Holdout-Teil dennoch prüfen will, braucht ein ausdrückliches Opt-in, das vor dem ersten Lesen eine Registerzeile anhängt wie `corpus/regold.py:542-548`. (2) Ein zweites Pfad-Tor für `holdout-plain` (und `holdout-gold`) mit benannter Erlaubnisliste (`seal_holdout.py`, `regold.py`, `local_manifest.py`) und Positivkontrolle, nach dem Muster `tests/test_holdout_seal.py:472-506`. (3) Vom Owner zu entscheiden: `holdout-plain` nach dem Siegel löschen und Nachzüge wie `annotate/remerge.py:726-772` aus dem geöffneten Archiv in einem Temporärordner fahren. Danach `/gsd-secure-phase 4` erneut |
| **T-04-77** | Repudiation (high) | Die Gegenmaßnahme lautet "Freigabe für genau einen SHA". Freigegeben ist wörtlich f977376 (`04-28-SUMMARY.md:72`). origin/main steht heute auf **0a7c8e4**, gepusht am 25.12.2026 um 08:39 UTC (Push-Läufe ab 51756715182), also vier Commits über dem freigegebenen SHA: 149bd7c (Registerzeile 15), 691d27f (Messdatei), 73a24e4 (SUMMARY, STATE, ROADMAP) und 0a7c8e4 (SUMMARY). `04-28-SUMMARY.md:157` sagt nur, dass die Hauptsitzung den Owner fragt; in keiner Phasendatei und nicht in `STATE.md` steht ein Wortlaut für diesen Push. Die Autorzeilen tragen: 4 von 4 street1983nk, keine Trailer, kein "closes" | `04-28-SUMMARY.md:59-72,157`; `04-21-SUMMARY.md:96-98`; `.planning/STATE.md:9,33,244`; `git rev-parse origin/main`; `git log f977376..0a7c8e4`; `gh run list --commit 0a7c8e4` | Der Owner bestätigt den Wortlaut der Freigabe für 0a7c8e4, und er wird mit Datum und dem gedeckten SHA in `04-28-SUMMARY.md` niedergeschrieben (Muster: Nachtrag in `03-SECURITY.md` und Abschnitt "Push-Freigaben dieses Plans" in `03-18-SUMMARY.md`). Gab es keine Freigabe, steht das dort ebenso. Der nächste Push (87d3585 und dieser Commit) braucht seine eigene Freigabe |

---

## Unregistered Flags

**Zweiter Durchgang:** keine neue Angriffsfläche ohne Zuordnung. `04-30-SUMMARY.md` meldet "unmasked-log"
(zugeordnet T-04-86), `04-31-SUMMARY.md` die neue Variable `PII_HOLDOUT_PLAIN_LOCK` (zugeordnet T-04-89; sie
kann nur sperren). Die beiden Einträge des ersten Durchgangs unten sind erledigt; Zeilenangaben dort auf 87d3585.

Die Abschnitte `## Threat Flags` bzw. `## Threat Model Coverage` melden durchgehend "keine neue
Angriffsfläche" und verweisen auf T-04-IDs; kein Flag zeigt auf keine ID. Beim Prüfen der
Gegenmaßnahmen gefunden:

| Flag | Quelle | Beschreibung | Einordnung |
|------|--------|--------------|------------|
| Dritter Fremdanbieter in der lokalen Probe | `annotate/probe_local.py:1-35`, `annotate/ask_models.py:276-297` | Die vierarmige Probe aus 04-20 kann drei öffentliche Entwicklungsdokumente an `router.huggingface.co` schicken (Mistral Large 4, Anbieter gepinnt) und prüft den Schlüssel dort bei `huggingface.co`. Das Register spricht von "zwei US-APIs" (T-04-44), `04-TERMS.md` kennt nur Google und OpenAI. Die Schlüssel kommen hier aus Dateien (`<VAR>_FILE`, außerhalb des Baums) statt aus der Umgebung eines Jobs. Ob der Mistral-Arm wirklich lief, steht in keiner Phasendatei | Gemindert durch dasselbe Tor je Datei, Deckel 1,20 $, Ausgabe außerhalb des Baums und Abbruch neben jedem Weg des Holdout-Schlüssels (`tests/test_ci_annotate.py:2974-3194`). Empfehlung: im SUMMARY von 04-20 festhalten, welche Arme liefen; lief Mistral, die Bedingungen von Hugging Face und Mistral in `04-TERMS.md` nachtragen, sonst den Arm entfernen. **Erledigt in 04-34:** Arme in `04-20-SUMMARY.md:236-252` nachgetragen, Bedingungen in `04-TERMS.md:85-120`, Arm entfernt (T-04-97, T-04-98) |
| Fehlende Bedrohungsabschnitte | `04-04-SUMMARY.md`, `04-14-SUMMARY.md`, `04-17-SUMMARY.md`, `04-18-SUMMARY.md` | Vier SUMMARYs tragen weder "Threat Flags" noch "Threat Model Coverage", darunter 04-17, der Plan, der zum ersten Mal Dokumenttext hinausschickt | Kein Produktbefund; die Bedrohungen sind oben einzeln belegt. Wie in Phase 3: künftige SUMMARYs tragen den Abschnitt auch dann, wenn die Antwort "keine" lautet. **Erledigt:** die SUMMARYs 04-29 bis 04-35 tragen alle "Threat Flags" |

---

## Hinweise ohne Blockerwirkung

*Hinweise 1 bis 11 aus dem ersten Durchgang; Zeilenangaben auf 87d3585, wo kein Stand 27c9796 vermerkt ist.*

1. **Klartext nach dem Siegel:** Der Gate-Lauf entpackt nur in einen Temporärordner
   (`eval/gate_run.py:193-209`), der Annotate-Läufer löscht seinen Arbeitsordner
   (`annotate/holdout_run.py:430-431,440`), `remerge.py` ebenso, auch nach einem Abbruch. Bestehen
   bleiben absichtlich `holdout-plain` (T-04-14) und die Owner-Vorlagen mit Wortlaut außerhalb des
   Baums (`pii-merge-lauf2`, T-04-75); beide liegen ohne technischen Schutz auf dem Rechner des Owners.
   **Stand 27c9796: erledigt**, beide Orte sind seit 04-33 gelöscht (M: holdout_klartext_geloescht).
2. **Fingerabdruck im Fehlerpfad des Gates:** Scheitert die Positivkontrolle, druckt der Gate-Lauf
   je fehlender Spanne `doc=<Kennung> print=<Fingerabdruck>` ins öffentliche Protokoll
   (`eval/run_baseline.py:688-689`). Der Fingerabdruck ist ein ungesalzener sha256-Präfix des
   Gold-Werts (`eval/match.py:109-111`); die Namen stammen aus der öffentlichen
   `corpus/name_origins.csv` (845 Zeilen), ein Wörterbuchabgleich verriete also Wert und Dokument.
   Im Lauf G nicht ausgelöst (`missing=0`). Vorschlag: beim Teil `holdout` nur Zählungen ausgeben,
   oder ein HMAC mit einem Schlüssel, der den Lauf nicht verlässt.
   **Stand 27c9796: erledigt** in 04-30: der Teil holdout zählt nur (`eval/run_baseline.py:704-706`, T-04-83).
3. **Reihenfolge in gate.yml ohne Test:** Für annotate.yml hält `tests/test_workflows.py:1898-1938`
   "erst wiegen, dann öffnen" fest, für gate.yml nicht. Die zweite Linie `open_sealed` wiegt ohnehin
   zuerst. Vorschlag: `_step_findings` auf gate.yml ausdehnen.
   **Stand 27c9796: erledigt** in 04-30 (`tests/test_workflows.py:2126-2207`, T-04-84).
4. **Form des Ausgabe-Tors:** `AGGREGATE_NAME` lässt jedes einzelne Wort bis 40 Zeichen durch
   (`eval/holdout.py:93`); ein einteiliger Gold-Wert als Zeichenkette käme durch. Dahinter stehen die
   Kategorieprüfung in `metrics.Span` und das Text-Tor in `eval/report.py`; in `04-08-SUMMARY.md`
   als Restlicht benannt.
   **Stand 27c9796:** unverändert; die Zeile steht jetzt bei `eval/holdout.py:130`.
5. **Zweite Linie canary.sh:** `ci/canary.sh` läuft nur in `wf/deploy-harp.yml:466` und durchsucht
   Datenbank, Container- und HaRP-Protokolle und das Volumen, nicht die öffentlichen Protokolle von
   `wf/sandbox.yml` und `wf/python.yml`, in denen der Zoo gebaut und geprüft wird; die Kommentare in
   `wf/sandbox.yml:347,370-371` sagen anderes. Tragend ist die erste Linie (Fingerabdruck plus
   AST-Tor); die eigene Suche fand 0 Kanarienwerte in S2 und P. Die Marker sind ohnehin öffentlicher
   Repo-Inhalt. Vorschlag: Kommentar richtigstellen oder die Schrittausgaben in eine Datei leiten und
   dort suchen.
   **Stand 27c9796: im Code erledigt** in 04-30 (`ci/canary.sh:55-122`, Suchschritte `wf/sandbox.yml:763`
   und `wf/python.yml:156`, T-04-85, T-04-86); der Beleg am Runner steht bis zum Push aus (Weg A).
   **Stand 9e7924f: am Runner belegt auf 9e7924f: Lauf 51800647153 (amd64 Job 160142817893, arm64 Job 160142818274) und Lauf 51800647183, je Positivkontrolle und `hits=0` (Nachtrag 25.12.2026); die Schrittausgaben wurden nicht hochgeladen.**
6. **Umgebung release-gate:** `can_admins_bypass: true` und `prevent_self_review: false`. Für ein
   Ein-Personen-Repository passend; ein Admin kann die Pflichtfreigabe überspringen.
7. **Form der Owner-Entscheide:** Das "Ok" vom 25.12.2026 ist eine gemeinsame Antwort auf die
   Sammelvorlage, nachdem die Hauptsitzung alle Vorschläge empfohlen hatte, kein Entscheid Eintrag für
   Eintrag; die Risikodatei sagt das offen (`04-ACCEPTED-RISKS.md:7,44`). Das Release-Tor aus
   AR-04-06 ist bisher Text (`.planning/ROADMAP.md:443`, `.planning/REQUIREMENTS.md:131`);
   `wf/release.yml` und `wf/store-submit.yml` sperren noch nichts. Vorschlag für Phase 15: ein
   Prüfschritt, der ohne die eingetragene Zählung der Stufe-C-Messung nicht weiterläuft.
   **Stand 27c9796:** unverändert; das Release-Tor steht jetzt bei `.planning/ROADMAP.md:452`.
8. **Registerzeile 11** trägt einen leeren `commit` (lokale Öffnung durch `regold.py`, das
   `append_opening_record` ohne Commit aufruft). Der Registertest lässt lokale Öffnungen der Pläne
   04-19 und 04-26 so zu (`tests/test_holdout_seal.py:653-687`). Vorschlag: `regold.py --part holdout`
   verlangt wie `remerge.py` ein `--commit`.
   **Stand 27c9796: erledigt** in 04-32 (`corpus/regold.py:547-548`, der Commit steht in der Registerzeile).
9. **Abgebrochener Lauf 1:** als Fehlschlag gezählt; seine Teilantworten liegen nur versiegelt vor,
   die Diagnose las nur Metadaten (Registerzeile 3).
10. **ND-Herkunft im Fremdmodell-Lauf:** 40 der 120 Holdout-Dokumente stammen aus Quellen ohne
    Bearbeitungsrecht; öffentlich sind sie allein über `verbatim_share 0.0`, und das Tor rechnet diese
    Regel nach, statt dem Flag zu glauben (`annotate/ask_models.py:384-417`). Steigt der Anteil bei
    einem Neubau, kippen genau diese Zeilen.
    **Stand 27c9796:** unverändert; die Regel steht jetzt bei `annotate/ask_models.py:360-393`.
11. **T-04-SC:** slopcheck lief nicht (`RESEARCH.md:147`, Annahme A8 später widerlegt); an seiner
    Stelle steht die Registry-Belegtabelle mit OSV und drei Owner-Entscheiden. Für die vier
    langjährigen Pakete gleichwertig, als Lauf aber nicht belegt.

### Zweiter Durchgang (27c9796)

Die Hinweise 1 bis 7 des Prüfberichts zum zweiten Durchgang, hier als 12 bis 18 geführt.

12. **Fünfter Öffner ohne Prüfung auf gemeinsamen Anfang:** `restore_plain` (`eval/seal_holdout.py:771-818`)
    ruft `has_only_grown` nicht auf; `probe_opening` tut es (`:431`). Für die Zeilen 16 und 17 ist das
    Wachstum von Hand belegt (M: holdout_klartext_geloescht.probe.register.nur_gewachsen, git +2/-0), und
    der Weg schreibt nur anhängend (`eval/holdout.py:406`). Vorschlag: vor dem nächsten `--restore --into`
    die Prüfung wie in `:431` nachrüsten.
13. **Indirekter Leser:** Die Aufruferprüfung sieht nur den direkten Rahmen. Ein viertes ci-Modul, das
    `seal_holdout.locate` oder `local_manifest.holdout_plain` aufruft, bekäme den Pfad, und das statische
    Tor sieht das nicht. Heute tut das kein Modul (`annotate/holdout_run.py` lädt seal_holdout.py nur für
    `archive_bytes`). In der Testsitzung halten Sperrvariable und Audit-Hook trotzdem.
14. **Form der Freigabe in 04-33:** Für die Fragen (1) und (2) stand kein Wortlaut in `04-33-SUMMARY.md`,
    nur "durch NEXT.md und das eigene Handeln"; inhaltlich trug das, weil der Owner selbst geöffnet und
    gelöscht hat. **Erledigt:** das vom Owner eingefügte PowerShell-Protokoll steht jetzt wörtlich im
    Nachtrag von `04-33-SUMMARY.md` (Abschnitt Task 1).
15. **Owner-Aufgabe, ungenutzter Schlüssel:** Die Datei des Hugging-Face-Tokens (`hf.key`) liegt im
    Sicherungsordner des Owners weiter vor, obwohl der Mistral-Arm seit 04-34 entfernt ist. Der Owner
    widerruft das Token bei Hugging Face und löscht danach die Datei.
16. **Beleg am Runner:** Für T-04-85 und T-04-86 stehen Positivkontrolle und 0 Treffer am echten Runner
    (sandbox.yml auf amd64 und arm64, python.yml) bis zu 04-36 Task 3 aus; der Nachtrag nach Weg A hält
    sie fest.
17. **Reichweite des Audit-Hooks:** Er sieht open, listdir, scandir und glob, aber nicht os.stat und keine
    fremden Kindprozesse wie cat. Seit der Löschung spielt das keine Rolle; die erlaubten Leser sperrt
    PLAIN_LOCK_VAR.
18. Die Hinweise 2, 3, 5 und 8 des ersten Durchgangs sind erledigt (04-30, 04-32), ebenso Hinweis 1, weil
    beide Klartext-Orte gelöscht sind; Hinweis 5 am Runner erst mit dem Push.

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-25 | 80 | 78 | 2 | gsd-security-auditor (secure-phase 4, Register aus der Planungszeit, HEAD 87d3585, origin/main 0a7c8e4) |
| 2026-12-25 | 102 | 100 | 0 (+2 offen bis zum Push) | gsd-security-auditor (secure-phase 4, zweiter Durchgang, HEAD 27c9796, origin/main 0a7c8e4; Owner-Entscheid Weg A) |
| 2026-12-25 | 102 | 102 | 0 | Nachtrag nach Weg A (04-36 Task 3): Push 9e7924f mit wörtlicher Freigabe, origin/main = 9e7924f, Läufe 51800647183, 51800647153, 51800647141, 51800647101, 51800647139, 51800647112 grün, Suchschritte am Runner hits=0 |
| 2026-12-26 | 119 | 116 | 0 (+3 offen bis zum Push) | gsd-security-auditor (secure-phase 4, dritter Durchgang, HEAD f6dc4d1, origin/main 9a7f871; Weg A) |
| 2026-12-26 | 119 | 118 | 0 (+1 bis zur Re-Verifikation) | Nachtrag nach Weg A (04-39 Task 3): Push a322839 mit wörtlicher Freigabe, sieben Workflows grün, Suchschritte hits=0 |
| 2026-12-26 | 130 | 128 | 0 (+2: T-04-113 bis zur Re-Verifikation, T-04-127 bis zum Runner-Beleg) | Nachtrag nach Weg A (04-41 Task 6, erster Teil): Push dad37b5 mit wörtlicher Freigabe, fünf von sieben Workflows grün, T-04-124 vom Owner angenommen |
| 2026-12-26 | 130 | 129 | 0 (+1: T-04-113 bis zur Re-Verifikation) | Nachtrag nach Weg A (04-41 Task 6, zweiter Teil): Sandbox und Deploy des SHA dad37b5 grün im ersten Versuch, T-04-127 geschlossen |
| 2026-12-27 | 165 | 155 | 0 (+2: T-04-113 bis zur Re-Verifikation, T-04-136 bis zum Tor; +8 nicht sperrend) | gsd-security-auditor, fünfter Durchgang (04-42 bis 04-45, 891ac12) |
| 2026-12-30 | 165 | 163 | 0 (+2: T-04-113 bis zur Re-Verifikation, T-04-136 bis zum Push) | gsd-security-auditor, Nachprüfungen auf 418084b, 8c0798c, dc81bb5 und 76f7ed3: T-04-162 und T-04-164 behoben; sechs Restrisiken vom Owner angenommen |
| 2026-12-30 | 166 | 164 | 0 (+2: T-04-113 und T-04-136 bis zum nächsten Push) | gsd-security-auditor, Nachprüfungen auf d12f9df und 7e1c383 nach dem zweiten Code-Review: WR-01 bis WR-03 behoben, N-12 als T-04-165 gefunden und behoben |
| 2026-12-30 | 166 | 166 | 0 | Nachtrag nach dem Push 148d467: wörtliche Freigabe, sieben Workflows grün im ersten Versuch, Re-Verifikation 4 von 4; T-04-113 und T-04-136 geschlossen |

---

## Sign-Off

- [x] Jede Bedrohung hat eine Disposition (101 mal mitigate, 1 accept, 0 transfer)
- [x] Restwirkungen in `04-ACCEPTED-RISKS.md` mit Messwert und wörtlichem Owner-Entscheid (8 Einträge, AR-04-08 als Folgeplan)
- [x] `threats_open: 0` bestätigt (zweiter Durchgang 27c9796; T-04-100 und T-04-101 offen bis zum Push nach dem
  Owner-Entscheid Weg A; die im ersten Durchgang offenen T-04-14 und T-04-77 sind geschlossen)
- [x] `status: verified` im Frontmatter (zweiter Durchgang, mit `pending_push_gate: [T-04-100, T-04-101]`)

**Approval, erster Durchgang (87d3585):** nicht erteilt. 78 von 80 Bedrohungen sind am Code, am Test, am Workflow, am Lauf oder
am wörtlichen Owner-Entscheid belegt. Tresor, Pin vor dem Öffnen, Ausgabe-Tor, Kostenbremse,
Hostbegrenzung und Tor je Datei des Fremdmodell-Laufs, die Neuauswertung ohne Netz und die
öffentlichen Siegel tragen nachweislich. Offen sind ein Zugang zum Holdout, der am Tresor
vorbeiführt (`holdout-plain`, standardmäßig von vier Tests gelesen, ohne Registerzeile, T-04-14),
und die niedergeschriebene Freigabe für den Push von 0a7c8e4 (T-04-77). Der erste braucht eine
kleine Änderung an den Tests und am Pfad-Tor, der zweite nur den Wortlaut.

**Approval, zweiter Durchgang (27c9796):** verified 2026-12-25, unter dem Vorbehalt des Push-Tors (Weg A).
100 von 102 Bedrohungen sind am Code, am Test, am Workflow, an der Messung oder am wörtlichen
Owner-Entscheid belegt. Der Klartext-Weg in den Holdout ist geschlossen: kein Test liest ihn, ein eigenes
Pfad-Tor bewacht ihn, und der Ordner ist nach der Wiederherstellungsprobe 122 von 122 gelöscht. Die
Freigabe des Pushs von 0a7c8e4 steht wörtlich da. Offen bis zum Push sind T-04-100 und T-04-101; der
Nachtrag nach der Regel von Weg A schließt sie.

## Security Audit 2026-12-25

| Metric | Count |
|---|---|
| Threats found | 102 |
| Closed | 100 |
| Open | 0 |
| Offen bis zum Push | 2 |
| Prüfer | gsd-security-auditor |
| Commit | 27c9796 |

---

## Nachtrag vom 25.12.2026: T-04-100 und T-04-101 sind geschlossen (Push-Tor von 04-36)

Dieser Abschnitt wurde nach dem Push nach der Regel von Weg A angefügt (Plan 04-36 Task 3), damit der
Prüftext des zweiten Durchgangs selbst unverändert bleibt. Nachgezogen sind nur das Frontmatter
(`threats_closed: 102`, `pending_push_gate: []`, Zeile `branch`), der Status von T-04-100 und T-04-101 im
Register, die Belegspalten von T-04-85 und T-04-86, Hinweis 5, ein Verweis unter Open Threats und der
Audit-Trail.

**T-04-101 (Phasenabschluss mit offener Bedrohung) GESCHLOSSEN.** Der secure-phase-Durchgang lief vor dem
Push und ist als Commit 9e7924f festgehalten, mit `threats_open: 0` und `status: verified`; origin/main
stand bis zum Push auf 0a7c8e4. Owner-Entscheid Weg A: Frage "Soll ich Weg A nehmen?", Antwort wörtlich
"Ok" (25.12.2026).

**T-04-100 (Push ohne Freigabe oder eines anderen SHA) GESCHLOSSEN.** Die sechs Bedingungen aus dem
Abschnitt Open Threats:

1. Vorprüfung auf 9e7924f, alle elf Prüfungen grün, je als `.log` und `.exit` im Belegordner der
   Hauptsitzung; Vollsuite 4948 passed, 78 skipped, Exit 0. Nebenbefund: `ci/lib.sh` steht im Arbeitsbaum
   mit CRLF (i/lf w/crlf), committet ist LF, shellcheck am HEAD-Stand Exit 0.
2. Commit-Liste `0a7c8e4..9e7924f`: 46 Commits, alle street1983nk <k.cherif@outlook.de>, 0 Trailer.
   Dem Owner gezeigt wurde vor der Freigabe die Zusammenfassung dieser Liste (Anzahl 46, Autor und
   Committer je street1983nk, 0 Trailer, 0 "closes") samt Inhalt des Pushs, nicht jede einzelne Zeile;
   die vollständige Liste liegt als `08_commits.log` im Belegordner der Vorprüfung.
3. Freigabe genau eines SHA, des Commits, der den Bericht des zweiten Durchgangs trägt. Frage wörtlich:
   "Darf ich genau den Commit `9e7924ff67ded85f993a70193493d8376a8ee07a` auf main von
   `street1983nk/nextcloud-pii-redaction` pushen?", Antwort wörtlich "Ok", 25.12.2026.
4. Push 2026-12-25T14:35:40Z, `0a7c8e4..9e7924f`, nur Vorspulen.
5. `git rev-parse origin/main` = 9e7924ff67ded85f993a70193493d8376a8ee07a direkt nach dem Push und nach
   `git fetch` gegen 16:20Z erneut selbst gemessen.
6. Wortlaut, SHA und Datum stehen in `04-36-SUMMARY.md`.

Alle Workflows des SHA (`gh run list --commit 9e7924ff67ded85f993a70193493d8376a8ee07a`), completed
success, Versuch 1: Python gates 51800647183, Sandbox and network proof 51800647153, Deploy through HaRP
51800647141, Multi-arch image 51800647101, Security scans 51800647139, OpenSSF Scorecard 51800647112.
Dazu Dependabot Updates 51800807935 (event dynamic, kein Workflow des Repos), ebenfalls success. php.yml
läuft nicht, der Diff ändert nichts unter `php/`.

**Beleg am Runner für Hinweis 5, T-04-85 und T-04-86.** Schritt "Scan the step logs for the canary"
(`bash ci/canary.sh --step-logs`), Joblog als Datei, eigene Suche nach den beiden Ausgabezeilen:

| Workflow | Lauf | Job | Schritt | Positivkontrolle | Ergebnis |
|---|---|---|---|---|---|
| sandbox.yml, Container suite amd64 | 51800647153 | 160142817893 | 35, success | `positive control: the canary stands in all 2 controls` | `step logs: controls=2 files=4 hits=0` |
| sandbox.yml, Container suite arm64 | 51800647153 | 160142818274 | 35, success | `positive control: the canary stands in all 2 controls` | `step logs: controls=2 files=4 hits=0` |
| python.yml | 51800647183 | 160142817875 | 17, success | `positive control: the canary stands in all 4 controls` | `step logs: controls=4 files=2 hits=0` |

Die Schrittausgaben wurden nicht hochgeladen. Artefakte von 51800647153: `sandbox-measurements-amd64`
(24170 Bytes) und `sandbox-measurements-arm64` (24094 Bytes), beide aus `/home/runner/work/_temp/measurements/`,
dazu zwei Build-Records `*.dockerbuild` der Docker-Build-Aktion. Artefakt von 51800647183:
`eval-baseline-report` (8067 Bytes, `/home/runner/work/_temp/04-BASELINE-ci.*`, 2 Dateien). Kein Pfad nennt
`step-logs` oder einen Elternordner davon. Damit sind auch die Verweise "Beleg am Runner offen bis zum
Push" bei T-04-04, T-04-29 und T-04-49 sowie die Hinweise 16 und 18 erledigt.

Zahlen und Kennungen: `04-MEASUREMENTS.json`, Abschnitt `abschluss_push`. Der Nachtrag und das SUMMARY von
04-36 sind lokal committet und gehen mit dem nächsten freigegebenen Push hinaus.

---

## Dritter Durchgang vom 26.12.2026 (f6dc4d1)

**Urteil: verified, unter dem Vorbehalt des Push-Tors.** Geprüft sind T-04-102 bis T-04-117 und zusätzlich, ohne
Vorgabe aus einem Plan, das Zurücknehmen der Kopie (607f3f9), der MariaDB-Auftrag (dfce72c), `bootstrap.php` und die
Protokollzeilen aus 04-40. Kein Fund der Schwere hoch.

**Offen bis zum Push (Regel von Weg A):** T-04-111 und T-04-112 schließt der Nachtrag nach dem Push. T-04-113
verlangt außerdem die Re-Verifikation nach dem Push; bis dahin gilt Phase 4 nicht als abgeschlossen.

**Noch nicht ausgeführt, nicht mitgezählt:** T-04-118 bis T-04-128 (Plan 04-41). T-04-118 (high) beschreibt einen
Zustand, der schon auf origin/main steht; dieser Push verschlechtert ihn nicht.

**Für Plan 04-42 (nach dem Push, vor Phase 5; vor einem Release Pflicht):**

| Fund | Fundstelle | Wirkung | Schwere |
|---|---|---|---|
| CR-01 | `runner.py:449-458` | Lebenszeichen löscht die Arbeitsdateien eines gerade beendeten Auftrags, Verfügbarkeit, kein Leck | hoch für den Betrieb |
| WR-02 | `QueueController.php:288-295` | Klartext-Index und Seitenbilder bleiben nach einem Absturz im Container | Datenschutz |
| WR-03 | `FileLifecycleListener.php:48-50` | wie WR-02 nach dem Löschen des übergeordneten Ordners, widerspricht FLOW-06 | Datenschutz |
| SR-01 | `PublishService.php:119-123` | Name geprüft, dann angelegt: eine in diesem Moment angelegte Datei gleichen Namens wird überschrieben (vorbestehend), beim Zurücknehmen kann sie jetzt im Papierkorb landen | niedrig |
| SR-02 | `JobService.php:502` | `hasPublished` sieht nur den eigenen Auftrag, nicht einen anderen mit derselben `output_file_id` | niedrig |
| SR-03 | `PublishService.php:177-181` | ein still gescheitertes Löschen wird als "deleted" protokolliert | Hinweis |

CR-01, WR-02 und WR-03 stehen unverändert auf origin/main, der Push legt dadurch nichts Neues offen. SR-01 bis SR-03
sind am Code gelesen, nicht ausgeführt.

**Restlücke von T-04-129:** Zwischen letzter Prüfung und Löschen bleibt ein sehr kurzes Fenster; der Server löscht nach
Pfad. Bei eingeschaltetem Papierkorb bleibt der Inhalt erhalten. Freigaben und Kommentare an der Kopie schützen sie nicht.

**Nicht geprüft:** PHP-Suite und Mutanten hat der Prüfer nicht selbst gefahren; externer Speicher, Team-Ordner und
geteilte Ordner; Serverquelltext nur in stable34; MariaDB-Auftrag und Z07 auf arm64 erst am Runner.

---

## Nachtrag vom 26.12.2026: T-04-111 und T-04-112 sind geschlossen (Push-Tor von 04-39)

**T-04-111 GESCHLOSSEN.** Frage wörtlich: "Darf ich genau den Commit `a3228393a50a9366ea9df264be1d2ea562bfe401` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen?", Antwort wörtlich "Ja", 26.12.2026. Gezeigt wurden
Anzahl, Identität und Inhalt der 37 Commits, nicht jede einzelne Zeile. Push 2026-12-26T10:50:32Z, `9a7f871..a322839`, nur
Vorspulen; `git rev-parse origin/main` danach gleich dem freigegebenen SHA. 04-37, 04-38 und 04-40 hatten je ein SUMMARY
mit Self-Check PASSED.

**T-04-112 GESCHLOSSEN.** Alle sieben Workflows des SHA success im ersten Versuch, kein Neustart (Läufe in
`04-MEASUREMENTS.json`, Abschnitt `z07_runner`). `reading_z07.py` lokal auf beiden Artefakten Exit 0, Gegenprobe Exit 1.

**T-04-113 bleibt offen** bis zur Re-Verifikation der Phase.

---

## Vierter Durchgang vom 26.12.2026 (04-41, e11ec7f, Nachprüfung auf 9eaa98e)

**Urteil: verified, unter dem Vorbehalt des Push-Tors.** Geprüft sind T-04-118 bis T-04-128 am Code, an den Dateien und
am Wächterlauf. 130 Threat-IDs, 126 CLOSED, 0 sperrend offen, 1 offen und nicht sperrend (T-04-124, low), 3 offen bis zum
Push oder zur Re-Verifikation (T-04-113, T-04-126, T-04-127). T-04-130 bis T-04-158 gehören zu den Plänen 04-42 bis 04-45
und sind hier nicht mitgezählt.

| Threat ID | Kategorie | Schwere | Disposition | Bedrohung | Beleg | Status |
|---|---|---|---|---|---|---|
| T-04-118 | Information Disclosure | high | mitigate | Klarname des Owners in den Autorfeldern von zehn eingefrorenen Dateien (DOCX core.xml, eingebettete Arbeitsmappe, PDF Info und XMP) und in zwei Prosazitaten des öffentlichen Stands, während die Einträge personal_data none sagen | Wächterlauf 0 Fundstellen auf 9eaa98e; `tests/test_zoo_person_fields.py:200`; `tests/test_owner_name_guard.py`; Platzhalter in `zoo/recipes/acrobat.md` und `04-15-SUMMARY.md`; öffentlich wirksam erst mit dem Push | CLOSED |
| T-04-119 | Information Disclosure | high | mitigate | Klarname gerät bei der Arbeit in Plan, Skriptausgabe, Messabschnitt, Testmeldung, Digestdatei, Commit-Nachricht oder Runner-Protokoll | Name nur aus der Namensdatei, Ausgabe nur Orte (`ci/owner_name_guard.py`); bei einem Pfadtreffer nur die Nummer der Datei; Tests in `tests/test_owner_name_guard.py`; Runner-Protokoll folgt mit T-04-127 | CLOSED |
| T-04-120 | Tampering | high | mitigate | Neubau mit einem neuen Word-Build verliert eine Klasse, einen Fundort oder die Gegenkontrolle, und Eintrag oder Rezept bescheinigen sie weiter | eigener Vergleich des Prüfers 22e9fcd gegen e11ec7f: Fundortkarte und Teileliste aller zehn Dateien gleich; `classes.json` unverändert; strenger Manifestlauf findings=0 open=0 | CLOSED |
| T-04-121 | Tampering | medium | mitigate | Office-Profil des Owners bleibt nach einem Lauf auf der neutralen Identität, oder seine Werte werden zum Zurückstellen in eine Datei geschrieben | `zoo/build_windows.ps1` setzt und stellt nur im Vaterlauf zurück; Registrierung nach dem Lauf nachgelesen | CLOSED |
| T-04-122 | Repudiation | high | mitigate | Namenswächter schläft oder ist umgehbar: fehlende oder veränderte Digestdatei, übersprungene Datei, andere Schreibweise, Kodierung oder Verpackung, CI ohne Namen meldet grün ohne zu prüfen | benannte Fehler statt Skip, bei REQUIRED=1 ohne Namensdatei rot; liest Pfade, gzip und tar; Rest: PDF als Anhang einer PDF und lz4 weder geöffnet noch gemeldet, heute ohne Wirkung (keine der 13 PDF hat einen Anhang), siehe deferred-items | CLOSED |
| T-04-123 | Information Disclosure | medium | mitigate | ein anderer echter Name als der des Owners in einem Personenfeld einer Zoo-Datei, den ein namensbasierter Wächter nicht kennt | Positivliste über alle Word-Dateien und seit 1c9b4fa über alle sechs Acrobat-Dateien (`tests/test_zoo_acrobat.py:167`); Gegenprobe des Prüfers 68 gepflanzt, 0 übersehen | CLOSED |
| T-04-124 | Information Disclosure | low | accept | Digests der Namensformen sind mit Wörterbuch und dem aus der Commit-Adresse bekannten Nachnamen rückrechenbar | AR:AR-04-09 Restwirkung 3; vom Owner am 26.12.2026 mit der Push-Freigabe angenommen, siehe Nachtrag | CLOSED |
| T-04-125 | Information Disclosure | medium | accept | Klarname bleibt in den alten Blobs der Git-Historie und als Nachname in der Commit-Adresse | Option B1 in 04-37-PLAN.md nennt die Historie ausdrücklich; AR:AR-04-09 | CLOSED |
| T-04-126 | Repudiation | high | mitigate | Push ohne Freigabe, eines anderen SHA oder mit rotem Zwischenstand eines anderen Plans | vor dem Push belegt: eine Identität, keine Trailer; Freigabe wörtlich und origin/main gleich dem SHA, siehe Nachtrag | CLOSED |
| T-04-127 | Repudiation | high | mitigate | Rot am Runner durch Neustart grün gemacht oder als fremd abgetan | vor dem Push belegt: kein `continue-on-error`; alle sieben Läufe des SHA success im ersten Versuch, kein Neustart | CLOSED (Nachtrag 26.12.2026) |
| T-04-128 | Denial of Service | medium | mitigate | zwei Word-COM-Läufe gleichzeitig (etwa mit 04-37) oder ein offenes Word oder Excel des Owners wird beendet | der Erzeuger bricht seit 42d3569 vor dem ersten COM-Aufruf ab, wenn Word oder Excel offen ist, und beendet nur eigene Instanzen | CLOSED |

**Scans auf 9eaa98e mit Namensdatei und REQUIRED=1:** 949 Dateien, 28 Behälter, 0 Fundstellen, 11 Ausnahmen (C1); Autor,
Committer, Text und Pfade der 15 Commits über origin/main je 0.

**Offen beim Owner:** die öffentliche Digestdatei (T-04-124), die Commit-Adresse in 58 verfolgten Dateien und zwei
gemeinsame rsid-Werte der Word-Dateien. Die beiden letzten haben keine eigene ID, sie stehen in AR-04-09. Alle drei
stehen schon auf dem öffentlichen Stand oder folgen aus ihm, nur die Digestdatei ist mit diesem Push neu.

**Nicht geprüft:** Containerfälle und arm64 (Runner), Word selbst, Text in Bildpunkten, Namen ohne Trenner.

---

## Nachtrag vom 26.12.2026: T-04-124 und T-04-126 sind geschlossen (Push-Tor von 04-41)

**T-04-126 GESCHLOSSEN.** Frage wörtlich: "Darf ich genau den Commit `dad37b5861e643e512d2b958dd0bcf737a164c91` auf `main` von `street1983nk/nextcloud-pii-redaction` pushen, und nimmst du die drei Restrisiken so an?", Antwort wörtlich "Ja", 26.12.2026. Gezeigt wurden Anzahl, Identität
und Inhalt der 16 Commits. Push 2026-12-26T14:47:53Z, `a322839..dad37b5`, nur Vorspulen; `git rev-parse origin/main`
danach gleich dem freigegebenen SHA.

**T-04-127 BLEIBT OFFEN.** Fünf der sieben Workflows des SHA sind success im ersten Versuch: Python gates 51963469032, PHP gates 51963468982, Multi-arch image 51963469069, Security scans 51963469018, OpenSSF Scorecard 51963469015. Im Protokoll von
Python gates findet der Wächter mit Namensdatei nichts. Ohne Ergebnis beim Schreiben: Sandbox and network proof
51963469072 und Deploy through HaRP 51963469017. Der Beleg für amd64 und arm64 fehlt damit noch.

**T-04-124 GESCHLOSSEN (accept).** Dieselbe Frage nannte die drei Restrisiken: die öffentlichen Prüfsummen des Namens, die Commit-Adresse mit Nachnamen in 58 Dateien und die zwei Word-Kennungen (rsid), an denen Dateien desselben Rechners erkennbar sein können.
Das "Ja" gilt für alle drei und ist eine gemeinsame Antwort mit der Push-Freigabe. Wortlaut in AR-04-09. Damit ist der Absatz
"Offen beim Owner" des vierten Durchgangs erledigt.

**Zählung:** 130 Threat-IDs, 128 CLOSED, 0 sperrend offen. Offen bleiben **T-04-127** bis zum Runner-Beleg und **T-04-113**
bis zur Re-Verifikation der Phase.

---

## Nachtrag vom 26.12.2026: T-04-127 ist geschlossen (Runner-Beleg von 04-41)

**T-04-127 GESCHLOSSEN.** Die beiden Läufe, die beim ersten Nachtrag kein Ergebnis hatten, sind success im ersten Versuch:
Sandbox and network proof 51963469072 und Deploy through HaRP 51963469017 (alle elf Jobs). Damit sind alle sieben Workflows
des SHA dad37b5 grün, kein Lauf wurde neu gestartet. Containersuite amd64 (Job 160661797171): 298 passed; arm64 (Job 160661797656): 297 passed, 1 skipped (`test_container_soffice_risk.py:121`, nur für amd64 bestimmt).
Auf beiden Architekturen `ZOO-MANIFEST entries=30 findings=0` und Suche in den Schrittausgaben `hits=0`. Der Wächter mit
Namensdatei und REQUIRED=1 findet in den Protokollen aller sieben Läufe nichts.

**Zählung:** 130 Threat-IDs, 129 CLOSED, 0 sperrend offen. Offen bleibt **T-04-113** bis zur Re-Verifikation der Phase.

---

## Fünfter Durchgang vom 27.12.2026 (04-42 bis 04-45, 891ac12), Nachprüfung bis 30.12.2026 auf 76f7ed3

**Ergebnis:** 165 Threat-IDs, 163 CLOSED, 0 sperrend offen. Offen bleiben **T-04-136** bis zum Push und **T-04-113** bis zur
Re-Verifikation der Phase. Dazugekommen sind T-04-130 bis T-04-158 aus den Plänen und T-04-159 bis T-04-164 aus der Prüfung.

Zusätzliche Kürzel: `be/` = `backend/src/pii_redaction_backend/`, `pl/` = `php/lib/`, `pt/` = `php/tests/Unit/`.
Codezeilen gelten auf 891ac12; wo sich etwas verschoben hat, stehen die Zeilen auf 76f7ed3 dabei.

| Threat ID | Kategorie | Schwere | Disposition | Bedrohung | Beleg | Status |
|---|---|---|---|---|---|---|
| T-04-130 | Denial of Service | high | mitigate | Lebenszeichen löscht den Prüfzustand während der Rückmeldung | `be/runner/runner.py:616-629` setzt `closing`, `:596` liest es beim Eintreffen der Antwort; `tests/test_runner.py:1412,1433,1506`. Zeilen auf 76f7ed3: `be/runner/runner.py:659-673` (geändert: Art der Meldung), `:638` (geändert: `stops`); `tests/test_runner.py:1552,1573,1664` | CLOSED |
| T-04-131 | Denial of Service | high | mitigate | Serverfehler gilt als Ablehnung, Arbeitsdateien gehen verloren | `be/nc.py:460-478` (nur 4xx ohne 408 und 429 ist Ablehnung); `be/runner/runner.py:640-643` löscht erst nach angenommener Rückmeldung; `tests/test_nc.py:468`, `tests/test_runner.py:1641,1667`. Zeilen auf 76f7ed3: `be/nc.py:509-531` (geändert: 409 ist `REFUSED`, andere 4xx `REJECTED`); `be/runner/runner.py:684-687`; `tests/test_nc.py:491`, `tests/test_runner.py:1799,1825` | CLOSED |
| T-04-132 | Repudiation | medium | mitigate | Löschung gemeldet, obwohl etwas liegen blieb | `be/runner/runner.py:1008-1027`: Ordner und Profil müssen fehlen; `tests/test_runner.py:2395,2414`. Zeilen auf 76f7ed3: `be/runner/runner.py:1052-1071`; `tests/test_runner.py:2617,2636` | CLOSED |
| T-04-133 | Information Disclosure | high | mitigate | LibreOffice-Profil bleibt nach hartem Prozessende liegen | Start `be/runner/runner.py:426-428`, Löschauftrag `:1008-1027`, `be/workers/soffice.py:172-200`; `tests/test_runner.py:531,2395`, `tests/test_render.py:252,268`. Zeilen auf 76f7ed3: Start `be/runner/runner.py:438-440` mit `_sweep_profiles` `:550-554`, Löschauftrag `:1052-1071`; `tests/test_runner.py:671,2617` | CLOSED |
| T-04-134 | Information Disclosure | medium | mitigate | Löschaufträge ruhen bei knappem Speicher | `be/runner/runner.py:468-470`, `be/nc.py:410-431`, `pl/Controller/QueueController.php:105-115`; `tests/test_runner.py:453,462`. Zeilen auf 76f7ed3: `be/runner/runner.py:491-493`; `be/nc.py:446-467`; `tests/test_runner.py:592,601` | CLOSED |
| T-04-135 | Tampering | medium | mitigate | Aufräumen trifft fremde Dateien oder den laufenden Auftrag | Namensregel `be/runner/runner.py:117`, keine Verweise `:1089-1098`, 45 Tage `:103`. Abweichung vom Plan: Den laufenden Auftrag schützt die eine Schleife mit gemeinsamem Slot (`:464,492-513`), nicht mehr ein Parameter; `tests/test_runner.py:2100,2173`. Zeilen auf 76f7ed3: `be/runner/runner.py:118`, `:1133-1142`, `:487,527-548`, Aufruf `:448-460` (geändert, siehe N-11); `tests/test_runner.py:2322,2395` | CLOSED |
| T-04-136 | Tampering | high | mitigate | Commits gehen ohne Durchsicht nach main und hinaus | Kein Commit der vier Pläne liegt auf origin/main. Die zwei Warnungen aus `04-45-REVIEW.md` sind behoben, siehe T-04-162 und T-04-164. Offen: Freigabe des Owners für genau einen SHA | CLOSED (Nachtrag 30.12.2026) |
| T-04-137 | Information Disclosure | low | accept | Rest der Fehlerausgabe gescheiterter Kinder im Protokoll | `be/workers/child.py:88-94,125-142` (Pfade, Adressen, Zitate ersetzt, höchstens 12 Zeilen zu 160 Zeichen); `tests/test_child.py:199,437`. Unzitierte Wörter sind nicht ausgeschlossen. | CLOSED (angenommen, AR-04-11) |
| T-04-138 | Information Disclosure | high | mitigate | Ordner gelöscht oder Ereignis ausgeblieben, Klartext bleibt | `pl/Listener/FileLifecycleListener.php:61-127`, `pl/BackgroundJob/CleanupJob.php:79-101,155-175`, `pl/Db/JobMapper.php:61,228-244`; `pt/OriginalGoneTest.php:135,294`, `pt/CleanupJobTest.php:80,102,589`. Ausnahme: Solange eine Übertragung ohne Ende läuft, greift die Frist nicht (04-45-REVIEW IN-02). Zeilen auf 76f7ed3: `pl/Db/JobMapper.php:61,236-252`; `be/nc.py:819` | CLOSED |
| T-04-139 | Denial of Service | medium | mitigate | Löschen vieler Ordner wird langsam | `pl/Listener/FileLifecycleListener.php:94-97`; `pt/FileLifecycleListenerTest.php:217,288` | CLOSED |
| T-04-140 | Tampering | high | mitigate | Ordnerzweig beendet Aufträge auf Dateien, die weiterleben | `pl/Service/FileAccess.php:98-110`; `pt/OriginalGoneTest.php:424,444,342` | CLOSED |
| T-04-141 | Tampering | high | mitigate | Frist überholt eine neue Ausgabe oder einen Klick | Zustand und Fälligkeit in einem UPDATE `pl/Db/JobMapper.php:125-143`; `pt/CleanupJobTest.php:134,155,189`. Zeilen auf 76f7ed3: `pl/Db/JobMapper.php:129-151` | CLOSED |
| T-04-142 | Denial of Service | medium | mitigate | Arbeitsplatz bleibt nach dem Ende belegt | `pl/Service/JobService.php:613-650`, `pl/Db/JobMapper.php:455-468`; `pt/JobServiceTest.php:987,1016,1044`. Zeilen auf 76f7ed3: `pl/Service/JobService.php:617-657`, `pl/Db/JobMapper.php:463-476` | CLOSED |
| T-04-143 | Denial of Service | medium | mitigate | fertige Kopie läuft nach Stillstand von cron ab | Schonfrist einmal `pl/BackgroundJob/CleanupJob.php:181-188`; `pt/CleanupJobTest.php:243,259,291` | CLOSED |
| T-04-144 | Elevation of Privilege | medium | mitigate | Route claim-purge für fremde Aufrufer oder mit anderer Aufgabe | `pl/Controller/QueueController.php:109`, `pl/Db/JobMapper.php:414-416,539-571`, `be/nc.py:428-430`; `pt/QueueControllerTest.php:248,279,305`, `tests/test_nc.py:347`. Zeilen auf 76f7ed3: `pl/Db/JobMapper.php:422-424,550-583`; `be/nc.py:464-466`; `tests/test_nc.py:357` | CLOSED |
| T-04-145 | Information Disclosure | low | accept | Entzogene oder verlassene Freigabe: Die Zwischendaten bleiben bis zur Frist von 14 Tagen nach der letzten Änderung. Dasselbe gilt für Aufträge eines gelöschten Nutzers auf Dateien anderer. Aufträge auf Dateien, die mit dem Konto oder einem Team-Ordner verschwinden, auch die Aufträge anderer Nutzer auf diese Dateien, enden mit dem nächsten stündlichen Lauf des CleanupJob, sofern cron läuft. Die Prüfseite prüft das Leserecht bei jedem Aufruf. Ohne Leserecht erfährt nur der Auftraggeber, wie sein Auftrag endete (T-04-159). | `pl/BackgroundJob/CleanupJob.php:79-101`, `pl/Service/FileAccess.php:123-130`; `pt/OriginalGoneTest.php:239,252,266,277`; AR-04-10 | CLOSED |
| T-04-146 | Information Disclosure | high | mitigate | Auftrag hängt nach Prozessende auf verified | Einreihen in der Transaktion `pl/Controller/QueueController.php:311-329`, `pl/Service/JobService.php:636-638`; Wiedereinreihen `pl/BackgroundJob/CleanupJob.php:103-153`; `pt/QueueControllerTest.php:780`, `pt/CleanupJobTest.php:332,366,555`. Das Ende kommt nach etwa acht statt der genannten vier Stunden. Zeilen auf 76f7ed3: `pl/Controller/QueueController.php:315-333`; `pl/Service/JobService.php:643-645` | CLOSED |
| T-04-147 | Denial of Service | medium | mitigate | kurzer Ausfall des Backends verwirft eine fertige Prüfung | `pl/Service/ExAppService.php:228-256`, `pl/Service/PublishService.php:79-83`; `pt/PublishServiceTest.php:241,253` | CLOSED |
| T-04-148 | Tampering | medium | mitigate | Wiedereinreihen überholt Veröffentlichung oder Ende | `pl/BackgroundJob/CleanupJob.php:147-153`, `pl/Db/JobMapper.php:204-212,254-261`; `pt/CleanupJobTest.php:355,430,494`. Zeilen auf 76f7ed3: `pl/Db/JobMapper.php:212-220,262-269` | CLOSED |
| T-04-149 | Tampering | high | mitigate | Veröffentlichen überschreibt eine Nutzerdatei | `pl/Service/OverwriteGuard.php:53-64,84-144`, ohne Beleg kein Schreiben `pl/Service/PublishService.php:196,220`; `pt/OverwriteGuardTest.php:53,87,105,214`; grün auf 33, 34, 35 | CLOSED |
| T-04-150 | Tampering | high | mitigate | Zurückziehen löscht eine fremde Datei | `pl/Service/PublishService.php:368-396,405-424`; `pt/PublishWithdrawalTest.php:115,169,196,342` | CLOSED |
| T-04-151 | Repudiation | medium | mitigate | Protokoll sagt gelöscht, die Kopie ist noch da | Nachsehen `pl/Service/PublishService.php:385-392,423`; `pt/PublishWithdrawalTest.php:226,371` | CLOSED |
| T-04-152 | Tampering | medium | mitigate | Übernahme einer fremden Datei als eigene Kopie | `pl/Service/PublishService.php:342-353`; `pt/PublishWithdrawalTest.php:290,304,314,325` | CLOSED |
| T-04-153 | Information Disclosure | low | accept | unvollständige Datei nach Absturz mitten im Schreiben | Die App löscht nichts ohne Herkunftsbeweis, `pl/Service/PublishService.php:376-379`. | CLOSED (angenommen, AR-04-11) |
| T-04-154 | Tampering | low | accept | Restlücke bei abgeschalteter Dateisperre des Servers | `pl/Service/OverwriteGuard.php:131-144` prüft weiter direkt vor dem Schreiben | CLOSED (angenommen, AR-04-11) |
| T-04-155 | Information Disclosure | low | accept | Rest der fertigen Kopie im Temp-Ordner des Webservers nach hartem Prozessende | nur Kopien über 8 MB, Inhalt ist die geschwärzte Kopie | CLOSED (angenommen, AR-04-11) |
| T-04-156 | Repudiation | medium | mitigate | README sagt eine Löschung zu, die so nicht stattfindet | `README.md:58-59`, `README.en.md:58-59`, `README.fr.md:58-59` gegen `pl/Db/JobMapper.php:61`, `be/runner/runner.py:103,108`, `php/appinfo/info.xml:65`. Zeilen auf 76f7ed3: `php/appinfo/info.xml:64` | CLOSED |
| T-04-157 | Tampering | high | mitigate | Schutz trägt nur auf stable34 mit SQLite | Ausgabedateien gelesen: 874 Tests, 0 rot auf 33, 34 (SQLite, MariaDB, PostgreSQL) und 35, Produktcode gleich 891ac12; Matrix `wf/php.yml:145-163`; `tests/test_workflows.py`. Runner erst nach dem Push, PostgreSQL ohne CI-Lauf | CLOSED |
| T-04-158 | Information Disclosure | medium | mitigate | PHP-App und Backend verstehen claim-purge verschieden | Ausgabedateien gelesen: je 122 Prüfungen, 0 rot auf 33, 34 und 35, mit Gegenprobe; `be/nc.py:425` protokolliert Ablehnungen. Zeilen auf 76f7ed3: `be/nc.py:461` | CLOSED |
| T-04-159 | Information Disclosure | medium | mitigate | Neu (04-44): Seite und Statusroute antworten auch ohne Leserecht. Ein Fremder könnte einen Auftrag erkennen, oder der Auftraggeber erfährt etwas über eine Datei, die er nicht mehr lesen darf | Nur Auftraggeber `pl/Service/JobService.php:282-303`, nur bei failed (not_readable). Statusroute nur Nummer, Stand, Grund, recheck (`pl/Controller/JobController.php:120-128`), Seite zusätzlich die Startzeit (`pl/Controller/ReviewController.php:340-352`). Alle anderen 404, Bild und Aktionen bleiben zu; `php/src/ReviewPlaceholder.vue:372,518`; `pt/ReviewControllerTest.php:232,253,268,285`, `pt/JobControllerTest.php:254,274` | CLOSED |
| T-04-160 | Elevation of Privilege | medium | accept | Neu (04-45, H2): Eine vom Admin installierte ExApp darf laut Bauart von AppAPI im Namen von Nutzern oder als Admin handeln und erreicht so auch Prüfbilder und fertige Kopien im Backend | Liegt außerhalb der App. Gemessen: Eine zweite registrierte Kennung liest per WebDAV Dateien eines Nutzers. Der Weg zum Backend ist nur gelesen | CLOSED (angenommen, AR-04-12) |
| T-04-161 | Denial of Service | low | accept | Neu (04-45, H3): Jede Anfrage des Backends legt eine Sitzungsdatei an, gerechnet höchstens 8640 am Tag im Leerlauf, je höchstens 580 Byte. Aufräumen muss die Bereinigung von PHP | Folge von `be/nc.py:204-217`; gemessen 20 Abrufe, 20 Dateien. Zeilen auf 76f7ed3: `be/nc.py:218-231` | CLOSED (angenommen, AR-04-13) |
| T-04-162 | Denial of Service | medium | mitigate | Neu (04-45): Hintergrund-Handshake überlastet eine Seite oder bleibt stehen | Gesamtgrenze 90 s in der gemeinsamen Aufgabe selbst `be/companion.py:82,275-278`, danach zählt sie wie keine Antwort `:259-263`. Nie zwei zugleich `:297-302`, `/status` wartet 1 s `:78,329`. Takt 300 s, ohne ok 15 s, nach 403 oder 404 60 s `:62-71,333-358`. Zustand 60 s gemerkt `pl/Service/ExAppService.php:65`. Claim, Löschauftrag und Rückmeldung je 90 s `be/nc.py:140,375-390`. Tests: `tests/test_companion.py:359,376,394,406,424,530,552`, `tests/test_runner.py:2221,2241`, `tests/test_nc.py:732` | CLOSED |
| T-04-163 | Information Disclosure | low | mitigate | Neu (04-45): Zustand companion_missing verrät Interna auf der Admin-Seite oder im Protokoll | Geschlossene Wortlisten `pl/Service/ExAppService.php:157`, `php/templates/admin.php:45-46,115`, `php/src/admin.ts:35`; `be/api/status.py:31-55` nur Zahlen und feste Wörter; Route nur für Admins mit Token `pl/Controller/SettingsController.php:51-77`; Protokoll nur Zustand, Grundwort, HTTP-Status `be/companion.py:279-294`. Vier feste Sätze ohne Zusatz `be/companion.py:187,197,218,224`, zur Rückmeldung nur Auftragsnummer und HTTP-Status `be/nc.py:523,528,530`, beim Ende des Runners nur der Klassenname `be/main.py:177-182` | CLOSED |
| T-04-164 | Repudiation | medium | mitigate | Neu (04-45): Ein dauerhafter Fehler des Rückwegs gilt als vorübergehend, die Admin-Seite zeigt Grün, Aufträge und Löschaufträge ruhen unbemerkt | Handshake: nach 5 Minuten ohne ok `missing` `be/companion.py:91,241-263,279-284`. Warteschlange: jede Frage zählt `be/runner/runner.py:494-515`, `be/nc.py:393-398,421-467`, eine leere Antwort nimmt nur einen Fehler zurück `be/companion.py:96,179-197`. Rückmeldungen: eigene Uhr je Art (Prüfung, Löschauftrag, Fortschritt) `be/companion.py:102,200-224`, gezählt bei jedem Abschluss `be/runner/runner.py:659-673`, jedem Lebenszeichen `:636-638` und jeder Stufe `:654-657`; angekommen sind nur 200 und 409 mit OCS-Hülle `be/nc.py:497-505,517-531`. Beides steht auch bei unknown in `/status` `be/companion.py:227-232`, `be/api/status.py:43`. Runner beendet: `ready` falsch `be/api/status.py:36`, `be/main.py:177-184`, ausgewertet `pl/Service/ExAppService.php:387-390`. Neuer Client nach jeder stillen Runde `be/runner/runner.py:467-471,512-515`. Der Runner überlebt jede Ausnahme `:428-462,550-554`. Zweite Linie nach einer leeren Runde, ohne eine solche nach einer Stunde `:448-460`. Löschaufträge reihum `pl/Db/JobMapper.php:544-558`. Anzeige `php/templates/admin.php:115`. Tests: `tests/test_companion.py:197,229,245,272,573,590,602,610,624,634,643,662,673,691,705,723,738,747,765,782`, `tests/test_queue_silence.py:35,67`, `tests/test_runner.py:459,473,481,493,503,530,548,563,646,1626,2268,2292`, `tests/test_nc.py:299,306,316,327,483,504`, `tests/test_main.py:73,83`, `tests/test_api_routes.py:145`, `pt/BackendStateTest.php:91-93,103,112,141`, `pt/QueueMapperTest.php:162`. **Rest, niedrig:** N-06 (Antwort mit Auftrag geht verloren, höchstens drei Löschaufträge), N-08, N-09, N-10b (nur Abschlüsse kurzer, seltener Prüfungen verloren), N-10c (nur Abschlüsse langer Prüfungen verloren), N-11 (Ordner über 45 Tagen hinter einer gestörten Rückmeldung) | CLOSED, Rest niedrig |

**Rest zu T-04-164, alles niedrig, nicht sperrend:** N-06 bleibt mit Absicht offen. Die vorgeschlagene Behebung brächte bei
unsicherem Netz Fehlalarme, und solange die Seite "missing" meldet, beginnt keine neue Prüfung. N-08 (der Runner lebt, hängt aber in einem Auftrag) und
N-09 (dauerhaft wenig Speicher, beschädigte `state.db`, gestörter Dateiabruf) sind keine Fehler des Rückwegs. Der Dateiabruf
wird seit 1e5ec19 mitgezählt, siehe den folgenden Abschnitt.

**Restrisiken:** Dem Owner am 27.12.2026 einzeln vorgelegt, Antwort wörtlich "Ok", siehe AR-04-11 bis AR-04-13 und AR-03 in `01-SECURITY.md`.

**T-04-SC** ist in allen vier Plänen erneut erklärt und wird nicht neu gezählt: keine Lockdatei und kein Dockerfile geändert.

**Unregistered Flags:** 04-42 und 04-45 haben keinen Abschnitt "Threat Flags". Aus 04-44: PublishJob setzt den Auftraggeber als
Nutzer der cron-Sitzung und nimmt ihn im `finally` wieder heraus (`pl/BackgroundJob/PublishJob.php:64,72`), ohne neue Rechte.

**Nicht geprüft:** HaRP und Reverse Proxy mit gestörtem Rückweg, Linux und ARM für die Zeitmessungen, PostgreSQL in der CI.

---

## Nachtrag vom 30.12.2026: zweites Code-Review, Nachprüfung auf d12f9df und 7e1c383

**Ergebnis:** 166 Threat-IDs, 164 CLOSED, 0 sperrend offen. **T-04-113** und **T-04-136** bleiben bis zum nächsten Push offen.

**Ablauf:**
- 6e3b4ab ging am 30.12.2026 mit wörtlicher Freigabe des Owners ("Ja") hinaus, alle sieben Workflows waren im ersten Versuch grün.
- Die Commits 891ac12 bis 76f7ed3 hatten vor diesem Push Tests und eine Sicherheitsprüfung, aber **kein eigenes Code-Review**. Der
  Owner erfuhr das erst danach. Das nachgeholte Review (`04-45-REVIEW-2.md`) fand WR-01 bis WR-03; sie stehen im gepushten Stand 6e3b4ab.
- Behoben in 2a9b7c7, 1e5ec19 und c176b87 (`04-45-REVIEW-FIX-2.md`). Die Nachprüfung auf d12f9df fand darin N-12, behoben in 7e1c383.
  1553a08 ändert danach nur einen Test: Eine Antwort ab 500 wird ab dem zweiten Nutzer rot, nicht ab der zweiten Datei.
- PHP-Tests und Zusammenspiel am echten Server liefen auf 97a6ada (Nextcloud 33, 34 und 35; 34 mit SQLite, MariaDB und PostgreSQL): je 888 Tests,
  0 rot. Seitdem hat sich unter `php/` nichts geändert.

| Threat ID | Kategorie | Schwere | Disposition | Bedrohung | Beleg | Status |
|---|---|---|---|---|---|---|
| T-04-165 | Denial of Service | medium | mitigate | Neu (04-45, N-12): Ein Nutzer sperrt mit zwei Dateien auf einem hängenden Speicher neue Prüfungen und Freigaben für alle (`pl/Service/JobService.php:104`, `pl/Controller/ReviewController.php:208`) | Abrufe ohne Antwort und fremde Antworten ab 500 zählen nach Nutzer `be/runner/runner.py:757-760`, rot erst ab zwei Nutzern `be/companion.py:225-232,251-256`. Fremde Seiten mit 2xx bis 4xx zählen weiter nach Datei. Test: `tests/test_runner.py:1788` (keine Antwort, 500, 502, 504; Gegenprobe mit zweitem Nutzer). Eigene Messung über 5 h: 0 abgelehnte Versuche statt bis zu 28 von 30. **Rest, niedrig:** N-18, zwei Nutzer mit Dateien auf demselben hängenden Speicher | CLOSED |

**T-04-164 (weiter CLOSED, Rest niedrig):** Neu zählt auch der Dateiabruf: fremde Seiten mit 2xx bis 4xx ab der zweiten Datei, keine Antwort
und fremde Antworten ab 500 ab dem zweiten Nutzer, von der PHP-App abgelehnte Meldungen ab dem zweiten Auftrag. Zeilen auf 7e1c383:
`be/runner/runner.py:502-523,684-698,653-654,679-682,757-760,660-666,475-479,520-523,436-470,558-562,456-468`,
`be/companion.py:69,111,225-258,261-266`, `be/nc.py:507-515,527-541,779-790,807-817`.

**Weitere Reste, alle niedrig, vom Owner am 30.12.2026 angenommen (AR-04-15):**
- **N-13:** Braucht Nextcloud je Lebenszeichen über 20 s, wird die Seite in Schritten über rund 6 min etwa 200 s lang falsch rot.
- **N-14:** 500 oder 503 der PHP-App selbst beim Dateiabruf bleibt grün, die Aufträge enden als `repeatedly_stuck`.
- **N-15:** Lehnt die PHP-App alles ab und gibt es nur einen Auftrag, bleibt die Seite grün; ab dem zweiten wird sie rot.
- **N-16:** Der Container prüft die Ausgabegröße nicht, die PHP-App nimmt höchstens 32 MiB. Wirkt erst mit der echten Schwärzung.
- **N-17:** Bei nur einem aktiven Nutzer bleibt die Seite grün, wenn jeder Dateiabruf ohne Antwort bleibt oder eine fremde Antwort ab 500 bekommt.
  Jeder Auftrag endet sichtbar als `repeatedly_stuck`.
- **N-18:** Prüfen zwei Nutzer Dateien vom selben hängenden Speicher, sind neue Prüfungen für alle gesperrt, bis 15 min nach dem letzten Verlust.
  Wo sich Fremde selbst ein Konto anlegen dürfen, wiegt das mittel.

**Vorschlag für später:** Solche Abrufe auf der Admin-Seite nur anzeigen und neue Prüfungen damit nicht sperren. Das löst N-17 und N-18 zusammen.

**Verschobene Zeilen auf 7e1c383:**

| Kennung | Zeilen |
|---|---|
| T-04-130 | `be/runner/runner.py:684-698,655`; `tests/test_runner.py:1563,1584,1675` |
| T-04-131 | `be/runner/runner.py:709-712`; `tests/test_runner.py:1896,1922` |
| T-04-132 | `be/runner/runner.py:1082-1101`; `tests/test_runner.py:2714,2733` |
| T-04-133 | `be/runner/runner.py:446-448,558-562,1082-1101`; `tests/test_runner.py:682,2714` |
| T-04-134 | `be/runner/runner.py:499-501`; `tests/test_runner.py:603,612` |
| T-04-135 | `be/runner/runner.py:124,1163-1172,495,535-556`, Aufruf `:456-468`; `tests/test_runner.py:2419,2492` |
| T-04-162 | `be/runner/runner.py:102,648-652`; `tests/test_runner.py:2318,2338` |

**Nicht am echten Server belegt:** 409 der Dateiroute, 412 bei abgeschaltetem Container, 503 in der Wartung, ein abgebrochenes
Lebenszeichen, ein wirklich hängender Speicher und das 504 eines echten Vermittlers.

### Drittes Code-Review (30.12.2026, 6e3b4ab bis 1553a08) und Behebung bis c0ea66e

Der Bericht steht in `04-45-REVIEW-3.md`: 0 kritisch, zwei Warnungen, zwei Hinweise, alle vier behoben und vom Reviewer gegengelesen.
Eine eigene Sicherheitsprüfung nach 7e1c383 gab es nicht, `audited_commit` bleibt deshalb auf 7e1c383.

- **T-04-165, weiter CLOSED:** Nach einem alten Verlust zweier Nutzer genügte ein einziger neuer, um alle zu sperren (WR-01). Seit ec13dcc
  beginnt die Zählung neu, wenn der letzte Verlust 15 Minuten her ist und zwei Ursachen hatte; Nutzer und Dateien zählen getrennt
  (`be/companion.py`, `note_report`; `tests/test_companion.py`,
  `test_an_old_loss_of_two_causes_does_not_judge_a_new_one_alone`, `test_one_user_and_one_file_are_not_two_causes`).
- **Prüfung ohne sichtbare Seite (WR-02, vorbestehend, auch in 6e3b4ab):** Ein Seitenbild über 16 MiB zeigte die PHP-App nie an, die Kopie ließ
  sich trotzdem anfordern. Seit 8ae0a75 rendert der Container die Seite mit weniger dpi, bis das Bild passt, sonst endet der Auftrag mit einem Fehler
  (`be/workers/render.py`, `be/intake/limits.py` `MAX_RENDER_BYTES`; ein Test hält den Wert gleich mit `ExAppService::MAX_PAGE_BYTES`).
- **Läufe auf c0ea66e:** Python 5625 bestanden, 82 übersprungen, 0 rot; ruff, format, pyright und vulture ohne Befund.

### Nachtrag nach dem Push 148d467 (30.12.2026)

- **T-04-136 CLOSED:** Der Push ging mit wörtlicher Freigabe für genau `148d467ae690dee7e816f66f0971ad60e2d435e8` hinaus, davor lagen Tests, Code-Review, Namens- und Geheimnisprüfung.
- **T-04-113 CLOSED:** Der secure-phase-Durchgang steht, die Re-Verifikation meldet 4 von 4 (`04-VERIFICATION.md`, passed).
- **Workflows, alle grün im ersten Versuch:** Python 52781525242, PHP 52781525163, Security 52781525064, Scorecard 52781525063, Abbild 52781525112, Sandbox 52781524995 (amd64 298 bestanden, arm64 297 bestanden und 1 übersprungen, je `ZOO-MANIFEST entries=30 findings=0`), HaRP 52781525151.
