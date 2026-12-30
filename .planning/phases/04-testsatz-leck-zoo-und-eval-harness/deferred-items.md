# Aufgeschrieben, nicht behoben (Phase 4)

Befunde, die ausserhalb des Umfangs des gerade laufenden Plans lagen. Jeder ist
gemessen und mit der Stelle benannt; keiner wurde behoben, damit kein Plan seinen
Umfang ausweitet.

## Aus Plan 04-12 (19.12.2026)

**1. Vier weitere Module beenden unter Windows keine Prozessgruppe.**
`ci/convert_corpus.py:164`, `ci/zoo/build_ci.py`, `ci/zoo/build_mrc.py` und
`ci/zoo/proof.py` tragen dieselbe Fassung von `kill_group`, die unter Windows
frueh zurueckspringt und damit nichts beendet. Eine ueberschrittene Zeitgrenze
beendet dort also keinen Prozess, und der Lauf wartet anschliessend unbegrenzt
auf sein Ende. In `ci/corpus/build_testset.py` ist das in Plan 04-12 behoben
(taskkill /T /F plus begrenztes Nachwarten, Rueckgabe `timeout_unkilled`); die
vier anderen Module gehoeren zu den Plaenen 04-01, 04-10, 04-11 und 04-14 und
wurden deshalb nicht angefasst. Im Bild (Linux) greift `killpg` und der Fehler
tritt dort nicht auf, er betrifft nur Laeufe auf diesem Rechner.

**2. `_source_of` liest den Quelltext je Dokument neu.**
Befund 4 aus Plan 04-09, weiterhin offen. In Plan 04-12 ist er fuer Franzoesisch
kaum spuerbar (51 von 60 Dokumenten ruhen auf einer selbstverfassten Struktur,
fuer die `_source_of` sofort eine leere Zeichenkette liefert), fuer Englisch
dagegen voll wirksam: 36 von 80 Dokumenten lesen je eine englische Quell-PDF von
111 bis 368 kB erneut durch pdfminer. Ein Zwischenspeicher wuerde das beheben,
weitet aber den Umfang aus.

**3. Die Mindestbesetzung an verschiedenen Kunstpersonen je Herkunftsgruppe ist
je Sprache knapp.** `ci/corpus/sampling.json` verlangt 30 verschiedene
Kunstpersonen je Gruppe UND Sprache. Gemessen am 19.12.2026 ueber `gold.jsonl`:
Deutsch 113 bis 152, Englisch 39 bis 60, Franzoesisch 24 bis 53, also eine Gruppe
unter der Zahl (vi mit 24). Ursache ist die Rechnung der Schichtung selbst: 80
Dokumente mal 3 Personenstellen sind 240 Ziehungen auf 8 Gruppen, also rund 30 je
Gruppe, und Ziehungen ohne Ausschluss treffen sich. Die Namenstabelle ist NICHT
zu duenn (kleinster Vorrat vi mit 35 Vornamen mal 42 Nachnamen gleich 1470
Paaren), eine Ergaenzung der Tabelle wuerde also nichts aendern. Zu entscheiden
waere entweder eine andere Zahl in `sampling.json` oder mehr Personenstellen je
Dokument; beides gehoert nicht in diesen Plan.

## Aus Plan 04-17 (22.12.2026)

**4. `.planning/state.json` liegt unversioniert und ungeignoriert im Baum.** Die
Datei entsteht als Zwischenspeicher der GSD-Werkzeuge (`state.advance-plan` und
Geschwister) und ist weder verfolgt (`git ls-files` leer) noch in `.gitignore`.
Sie taucht damit in jedem `git status` als unbekannte Datei auf und kann
versehentlich in einen Commit geraten. Zu entscheiden ist, ob sie in `.gitignore`
gehoert oder mitverfolgt werden soll; beides ist eine Aenderung an der
Repositoriumsordnung und gehoert nicht in diesen Plan.

**5. `roadmap.update-plan-progress` hat 04-15 auf erledigt gesetzt.** Beim
Fortschreiben des Phasenblocks hat das Werkzeug neben 04-17 auch die Zeile von
04-15 auf `[x]` gesetzt, weil eine Zusammenfassungsdatei dazu existiert. Deren
Frontmatter sagt aber `status: blocked` (Acrobat war nicht installiert, Z19 und
Z20 stehen als offene Eintraege 5 und 6 in `WINDOWS.md`). Die Zeile ist damit zu
optimistisch. Nicht von Hand zurueckgesetzt, weil der naechste Werkzeuglauf
dasselbe wieder taete; zu klaeren ist, ob das Werkzeug `status: blocked` und
`status: partial` lesen soll.
**4. Die zwoelfte Zelle des CI-Korpus (`ci/fr/pdf_scan`) ist jetzt baubar.**
Befund aus Plan 04-22, gemessen am 22.12.2026. Das eingecheckte Korpus traegt
elf Dokumente statt zwoelf, weil `fra.traineddata` beim Bau in Plan 04-16 in
keinem durchsuchten Verzeichnis lag; der Grund steht als `blocked_cells` im
Manifest und der Grundlauf weist die Zelle sauber als `gap` aus. Die Sprachdatei
ist seit dem 22.12. beschafft (deu, eng, fra, osd unter
`C:\Users\Student\AppData\Local\Tesseract-OCR\tessdata`, Fassung 4.1.0 wie im
Bild), ein erneuter Lauf von `ci/corpus/build_ci_corpus.py` wuerde die Zelle also
fuellen. Er aendert aber eingecheckte Dateien, ihre sha256 und das Groessenbudget
(`backend/tests/test_ci_corpus_budget.py`) und gehoert damit zu Plan 04-16, nicht
hierher. Wirkung auf die Zahlen dieses Plans: keine, der Grundlauf misst, was da
ist, und nennt die leere Zelle.

**5. Das Texterkennungs-Binary ist auf diesem Rechner nicht ueber seinen Namen
erreichbar.** Befund aus Plan 04-22, gemessen am 22.12.2026. `TESSDATA_PREFIX`
steht dauerhaft in der Benutzerumgebung und die vier Sprachdateien liegen dort,
aber `C:\Program Files\Tesseract-OCR` steht weder in der Benutzer- noch in der
Maschinen-`Path`; `shutil.which("tesseract")` scheitert damit in jeder
gewoehnlichen Sitzung, und jeder Kanal, der das Binary aufruft, verweigert
weiterhin. Gemessen am E2-Grundlauf ueber das CI-Korpus: mit der Ergaenzung des
Suchpfads 0 Verweigerungen, ohne sie 6 (die drei odt-Dokumente tragen ein Bild,
der Bildkanal verweigert zweimal je Dokument). Das Urteil "leckt" steht in beiden
Faellen fuer alle elf Dokumente, der Lauf wird also nicht rot, und der Bericht
nennt den Zustand als `ocr_engine` neben der Zahl der Verweigerungen. Zu tun
waere eine Pfad-Ergaenzung auf dem Rechner, keine Aenderung im Baum.

## Fortschritt wird aus der Dateiexistenz abgeleitet, nicht aus dem Status (22.12.2026)

`gsd-tools roadmap update-plan-progress` entscheidet laut eigener Beschreibung "from disk
(PLAN vs SUMMARY counts)". Ein Plan gilt damit als fertig, sobald eine SUMMARY existiert; das
Feld `status` in deren Frontmatter liest der Helfer nicht. Dadurch standen 04-13 (`status:
partial`) und 04-15 (`status: blocked`) auf `[x]`, obwohl beide auf Acrobat warten. Am 22.12.
von Hand auf `[ ]` zurueckgesetzt und mit dem Grund in der Zeile versehen.

Der Code gehoert zu @opengsd/gsd-core, wird also nicht gepatcht. Gegenmassnahme bis auf
Weiteres: bei einem angehaltenen oder nur teilweise erledigten Plan den Fortschritts-Helfer gar
nicht erst aufrufen, und nach jedem Lauf die Plan-Zeilen gegen das Frontmatter der SUMMARY
pruefen. Das ist dasselbe Muster wie bei den Waechtern der Blindflecken-Analyse: geprueft wird,
ob etwas da ist, nicht ob es stimmt.

## Aus Plan 04-38 (26.12.2026)

**Ein Fall der Vollsuite ist auf diesem Rechner rot, weil er eine Umgebungsvariable erbt.**
`test_build_testset_multilingual.py::test_a_missing_ocr_language_blocks_the_scan_cells_and_names_the_file`
setzt nur `PII_TESSDATA_DIR` auf einen leeren Ordner. `missing_ocr_data` sucht aber auch in
`TESSDATA_PREFIX`, und das zeigt hier dauerhaft auf einen Ordner, in dem `fra.traineddata`
liegt. Gemessen: mit der Variablen rot, mit und ohne Engine im Suchpfad; ohne die Variable ist
das ganze Modul grün (105 bestanden, Exit 0). Plan 04-38 hat weder den Test noch
`ci/corpus/build_testset.py` geändert. Zu tun: der Test räumt `TESSDATA_PREFIX` selbst weg.

Erledigt am 26.12.2026: Der Test räumt `TESSDATA_PREFIX` weg und lenkt den Standardordner um. Vorher rot, danach
das ganze Modul grün (105 bestanden, 2 übersprungen, Exit 0) mit gesetzter Variable; `build_testset.py` unverändert.

## Aus Plan 04-40 (26.12.2026)

- **PII hat weder Psalm noch PHP-CS-Fixer.** `php.yml` prüft nur Syntax, Composer und PHPUnit. Gehört zu E-10 der gsd-capabilities, hier nicht nachgerüstet.
- **`php.yml` testet nur auf SQLite.** Erledigt am 26.12.2026 (dfce72c): die ganze Suite läuft dort auch auf MariaDB, der erste Lauf auf GitHub steht aus. PostgreSQL läuft weiter nur lokal.
- **Kopie neben einem beendeten Auftrag (Review WR-01).** Erledigt am 26.12.2026 (607f3f9, Owner "Ok"): Die App löscht die Kopie wieder, solange sie nachweislich unverändert ist. Der Fund war: Ändert sich das Original, nachdem `PublishService` die Kopie geschrieben hat und bevor der Auftrag auf `published` steht, bleibt der Auftrag `stale` und die Kopie liegt ohne Meldung daneben. Neu durch 04-40, vorher endete der Fall als `published`.
- **PostgreSQL mit gesetztem `lock_timeout`.** Doctrine ordnet den Fehler 55P03 nicht zu, `RetriedTransaction` wiederholt dann nicht. Voreinstellung ist 0, also keine Zeitgrenze.

### Vorbestehende Funde aus 04-40-REVIEW.md

CR-01, WR-02 und WR-03 gehen an Plan 04-42, nach dem Push und vor Phase 5 (Owner 26.12.2026, "Ok"). Dazu kommen SR-01 bis SR-03 aus dem dritten Durchgang in 04-SECURITY.md. Der Plan ist noch nicht geschrieben. IN-01 bis IN-04 sind keinem Plan zugeordnet.

Alle standen schon vor 04-40 im Code. "Gemessen" heißt ausgeführt, "gelesen" heißt aus dem Quelltext gefolgert, "vermutet" heißt ohne Beleg.

| Fund | Fundstelle | Folge | Belegstand |
|---|---|---|---|
| CR-01 | `backend/src/pii_redaction_backend/runner/runner.py:449-458` und `:425-432`, `php/lib/Controller/QueueController.php:138-142` | Trifft ein Lebenszeichen in die laufende Rückmeldung, bekommt es 409, und das Backend löscht die Arbeitsdateien eines gültigen Auftrags. `review` zeigt dann keine Seiten mehr, `verified` endet als `backend_unavailable` | Gemessen im Review mit dem echten `Runner` und nachgestellten Antworten. Die Häufigkeit (rund ein Fall in hundert bei 300 ms, nur Aufgaben über 30 s) ist geschätzt |
| WR-02 | `php/lib/Controller/QueueController.php:288-292` (jetzt `:289-295`), `php/lib/BackgroundJob/PublishJob.php:38-60` | Scheitert das Einreihen nach `toVerified`, oder stirbt cron beim Veröffentlichen, steht der Auftrag für immer auf `verified`, die Arbeitsdateien bleiben liegen | Gelesen, auch am Server stable34: `QueuedJob::start()` nimmt den Auftrag vor dem Lauf aus der Liste. Kein Lauf mit abgebrochenem cron |
| WR-03 | `php/lib/Listener/FileLifecycleListener.php:48-50` | Wird der Ordner statt der Datei gelöscht oder eine Freigabe entzogen, bleibt der Auftrag offen, Seitenbilder und Index bleiben liegen (FLOW-06) | Dass der Listener Ordner verwirft, ist gelesen und durch `testAFolderEventIsIgnored` festgeschrieben. Dass der Server nur ein Ereignis für den Ordner auslöst, ist vermutet: zuerst messen |
| IN-01 | `php/lib/Controller/QueueController.php:143-151` | `progress()` schreibt ohne Bedingung. Endet der Auftrag genau dann, wartet seine Löschung bis zu 120 oder 300 s | Gelesen |
| IN-02 | `php/lib/Db/JobMapper.php` (`updateFrom`), `php/lib/Service/JobService.php` (`finish`) | Der Wechsel prüft den Zustand, nicht die Reservierung. Der Arbeitsplatz kann bis zum Ablauf belegt bleiben, heilt sich selbst | Gelesen |
| IN-03 | `php/lib/Db/RetriedTransaction.php:46-61` | In einer fremden äußeren Transaktion könnte eine gescheiterte Meldung die Dateiaktion des Nutzers kippen | Vermutet, kein Aufrufer gefunden. Gelesen in 04-40: stable34 verschachtelt mit Savepoints (`Connection.php:191`), das spricht dagegen |
| IN-04 | `php/lib/Service/JobService.php` (`finish`), `php/lib/Service/NotificationSender.php:52-68` | Stirbt der Prozess zwischen Speichern und Meldung, bleibt sie aus. Auf MariaDB kann ein Speichern des Nutzers im schlechtesten Fall rund fünf Minuten warten | Gelesen, die fünf Minuten sind gerechnet, nicht gemessen |

## Aus 04-39 (26.12.2026)

- **Vergleich pdf_actualtext schläft in python.yml.** `tests/test_zoo_cross_phase3.py:136` überspringt den Fall mit "plan 04-10 has not delivered the zoo half yet", obwohl 04-10 fertig ist: Die Datei der Stufe A wird nur in sandbox.yml gebaut und steht über `PII_ZOO`, der Test trägt aber keinen Containermarker. In den gelesenen Protokollen von python.yml und sandbox.yml läuft er damit nicht. Die Klasse Z02 selbst ist im Container belegt (04-GATE.md), es fehlt nur der Vergleich mit dem Fall aus Phase 3. Zu klären in der Re-Verifikation.

- **Namenswächter, PDF als Anhang einer PDF (26.12.2026, Nachprüfung 04-41, niedrig):** `ci/owner_name_guard.py` öffnet sie nicht und meldet sie auch nicht, obwohl der Kopfkommentar das verspricht; lz4 ebenso. Heute hat keine der 13 verfolgten PDF einen Anhang. Beheben, bevor eine solche Datei in den Baum kommt.

## Aus dem Abschluss von Phase 4 (30.12.2026)

- **Absturz einer Vergleichsmessung im geplanten Sandbox-Lauf:** Lauf 52096564591 vom 27.12.2026 auf dad37b5, amd64, `test_container_soffice.py:1872`. Die Kontrollvariante `control-omp-limit-1` endete mit `exit=-11`, also durch Signal 11 und nicht durch eine Zeitgrenze. Beide Varianten mit den Produkteinstellungen waren im selben Lauf grün, die Läufe davor und danach auch. Ursache offen. Kommt es wieder vor, Protokoll sichern und nicht einfach neu starten.
- **Störungsanzeige und Sperre trennen (N-17, N-18):** Dateiabrufe ohne Antwort auf der Admin-Seite nur anzeigen und neue Prüfungen damit nicht sperren. Dann genügt ein Nutzer für den Hinweis, und ein gemeinsamer hängender Speicher sperrt niemanden mehr.
- **Ausgabegröße im Container begrenzen (N-16):** Die PHP-App nimmt höchstens 32 MiB, der Container prüft das nicht. Vor der echten Schwärzung beheben, sonst endet jede größere Kopie als `repeatedly_stuck`.
- **Große Scans rendern länger (REVIEW-3 IN-03):** Jede Seite, deren Bild über 16 MiB liegt, wird zweimal gerendert. Hochgerechnet passen rund 13 statt 25 verrauschte A1-Seiten in die 60 s, danach endet der Auftrag als `render_failed`. Vorher kam ein solcher Scan ohne sichtbare Bilder in die Prüfung. Vorschlag: die nächste Seite gleicher Größe mit der zuletzt gefundenen dpi beginnen. Dazu den Text prüfen: "vielleicht beschädigt" und "Als PDF speichern" helfen bei einem heilen, nur zu großen PDF nicht.
- **Seltene Verluste (REVIEW-3 IN-04):** Kommt jeden Tag genau eine andere Datei nicht an, ist die Admin-Seite nur jeden zweiten Tag rot. Angenommen als Folge der Behebung von WR-01, der Kommentar in `note_report` sollte es nennen.
- **Hinweise aus 04-45-REVIEW-2.md:** IN-02, IN-04 und IN-05 sind nicht behoben.
