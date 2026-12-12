---
phase: 02-sicherer-dateieingang-und-kindprozess-sandbox
plan: 30
subsystem: php-app
tags: [job-05, l-02-07, ar-02-07, t-02-27, t-02-33, t-02-73, owner-protection, review-page, gap-closure]
requires: [02-15, 02-18, 02-29]
provides:
  - "Feld ownerProtectionDropped in view(), im Anfangszustand der Prüfseite und in der Statusantwort"
  - "Zweite Info-Karte an der Prüfseite, dreisprachig, mit Abhilfe-Satz"
  - "Freigegebener Wortlaut der Gruppe 8 in allen acht Katalogdateien, de wortgleich de_DE"
  - "Tor in test_trilingual.py für die neue Zeile in vier Sprachcodes, mit Selbsttest"
affects: [02-39]
tech-stack:
  added: []
  patterns:
    - "Ereignis des Auftrags als einzige Quelle eines Hinweises, kein neues Datenbankfeld"
    - "Hinweis-Feld reist durch Anfangszustand UND Statusantwort, damit die Karte ohne Neuladen erscheint"
    - "Tor zuerst, Umsetzung danach: der rote Lauf ist der Beleg, nicht der grüne"
    - "Erwartete Zeichenketten im Tor von Hand getippt, nie aus dem Katalog gelesen"
key-files:
  created:
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/raw/02-30-texts.log
  modified:
    - php/lib/Service/JobService.php
    - php/lib/Controller/ReviewController.php
    - php/lib/Controller/JobController.php
    - php/src/ReviewPlaceholder.vue
    - php/l10n/de.json, de.js, de_DE.json, de_DE.js, en.json, en.js, fr.json, fr.js
    - php/tests/Unit/JobServiceTest.php
    - php/tests/Unit/ReviewControllerTest.php
    - php/tests/Unit/JobControllerTest.php
    - backend/tests/test_trilingual.py
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/02-TEXTS.md
    - .planning/phases/02-sicherer-dateieingang-und-kindprozess-sandbox/deferred-items.md
decisions:
  - "Wortlaut der Gruppe 8 am 12.12.2026 unverändert freigegeben, Owner wörtlich: 'Drei Sätze, so freigeben'; der dritte Satz 'Das Original bleibt unverändert.' bleibt stehen"
  - "Drei Sätze statt des Richtwerts von zwei: die harte Schranke von test_trilingual.py (drei Sätze, 240 Zeichen) ist eingehalten, der dritte Satz ist seit 16.11.2026 freigegeben, und die beiden Info-Karten können nie zusammen erscheinen"
  - "Keine Benachrichtigung (D-02-02): anders als bei protection_missing liegt kein Fehler vor, der Auftrag läuft normal bis zur Prüfung und der Nutzer sieht die Prüfseite ohnehin"
  - "Der Protokolleintrag bleibt unverändert, die Karte kommt dazu (JOB-05)"
  - "Das Feld reist auch in STATUS_FIELDS, damit die offene Prüfseite die Karte ohne Neuladen zeigt; es bleibt ein Bool ohne Dateiname, Pfad oder Wert (T-02-33, T-02-73)"
metrics:
  completed: 2026-12-12
  tasks: "3/3"
---

# Phase 2 Plan 30: Hinweis Besitzerschutz an der Prüfseite Summary

Nach der Analyse einer PDF, die allein ein Besitzerpasswort trug, liest der Nutzer an der Prüfseite in DE, EN oder FR, dass die geschwärzte Kopie die Druck-, Kopier- und Änderungssperren des Originals nicht übernimmt, und was er dagegen tun kann: die Sperren vor der Herausgabe in der Kopie neu setzen. Bis hierher stand dieser Verlust nur im Protokoll (D-02-10), wo ihn niemand liest, bevor er die Kopie herausgibt (T-02-27).

## Fortschritt und Commits

| Task | Name | Typ | Commit |
|---|---|---|---|
| 1 | Text entwerfen | auto | `efff444` |
| 2 | Owner gibt den Text frei | checkpoint:decision | entschieden 12.12.2026, Antwort wörtlich in `02-TEXTS.md`, Eintrag `87d5728` |
| 3 | Feld, Karte, Kataloge und Tests | auto | Tor `836cd22`, Umsetzung `fc25a15`, Belege und dieses SUMMARY im letzten Commit des Plans |

Task 3 ist absichtlich in zwei Commits geteilt: `836cd22` trägt nur das Tor und ist an dieser Stelle rot, `fc25a15` macht es grün. Das ist der Beleg, den ein einzelner grüner Lauf nicht liefern kann.

Der Plan hielt am blockierenden Checkpoint an und wurde nach der Owner-Antwort fortgesetzt. Alle Commits liegen auf dem Ausführer-Zweig `worktree-agent-a742297ebf7d3f5c9`; nichts ist gepusht oder gemergt.

## Die Owner-Antwort vom 12.12.2026

Wortlaut in `02-TEXTS.md` unter "Freigabe der Gruppe 8".

1. **Gewählte Option, wörtlich: "Drei Sätze, so freigeben".** Kein Wort in einer der drei Sprachen geändert.
2. **Der dritte Satz bleibt drin.** Entscheidungsgrundlage, die mitgeschrieben ist: die harte Schranke ist eingehalten, der Satz ist seit 16.11.2026 als Teil des Makro-Hinweises freigegeben, und die beiden Karten schliessen sich aus, es gibt also keine Wiederholung.

## Der freigegebene Text (Gruppe 8, eine Zeile, Typ Info)

| Sprache | Wortlaut | Zeichen |
|---|---|---|
| EN (Quelltext, zugleich Katalogschlüssel) | The copy does not carry the print, copy and change restrictions of the original. Set them again in the copy before handing it out. The original stays unchanged. | 160 |
| DE und de_DE | Die Kopie übernimmt die Druck-, Kopier- und Änderungssperren des Originals nicht. Diese Sperren vor der Herausgabe in der Kopie neu setzen. Das Original bleibt unverändert. | 172 |
| FR | La copie ne reprend pas les restrictions d'impression, de copie et de modification de l'original. Redéfinissez ces restrictions dans la copie avant de la transmettre. L'original reste inchangé. | 193 |

Die Zahlen sind gemessen, nicht geschätzt: Befehl und Ausgabe in `raw/02-30-texts.log` Abschnitt 1 und 2.

## Was gebaut wurde

**`JobService::view()`** liefert `ownerProtectionDropped` aus dem Ereignis des Auftrags, genau wie `macrosRemoved` und `signatureConfirmed` daneben, und der Rückgabe-Typ im Docblock trägt es mit. Kein neues Datenbankfeld: die Flagge lebt allein als `JobEventMapper::ACTION_OWNER_PROTECTION_DROPPED`, das `recordAckFlags` beim Ack der Review schreibt (02-15). Am Protokoll ist nichts geändert.

**`ReviewController`** nimmt das Feld in den Anfangszustand der Seite, **`JobController`** hängt es an `STATUS_FIELDS`. Das zweite ist nötig, damit die bereits offene Prüfseite die Karte zeigt, sobald der Auftrag `review` erreicht, ohne dass der Nutzer neu lädt. Beide Wege führen nur einen Bool, keinen Dateinamen, keinen Pfad, keinen Wert aus der Datei (T-02-73, T-02-33), und `view()` antwortet ohnehin nur dem Initiator (`forMember`).

**`ReviewPlaceholder.vue`**: zweite `NcNoteCard` vom Typ `info` im `isReady`-Block (Zeile 124), direkt hinter dem Makro-Hinweis (Zeile 114) und vor dem Aktionsblock (Zeile 130), Bedingung `v-if="job.ownerProtectionDropped"`. Das Feld steht im Typ `Job` (211), in der `reactive`-Initialisierung (263) und in `apply()` (456). Fehlte einer dieser drei Wege, bliebe die Karte dunkel; das Tor prüft alle drei.

**Kataloge**: der freigegebene Satz in allen acht Dateien, `de` und `de_DE` byteweise gleich (`md5` je Paar identisch, Beleg Abschnitt 7.5).

## Nachweise, und warum jeder ohne die Umsetzung rot wird

**1. Das Tor war rot, bevor es Code gab.** `836cd22` trägt nur `test_trilingual.py`. Lauf an dieser Stelle: `2 failed, 1 passed`, Exit 1, mit acht Befunden (genau die acht Katalogdateien) und `ValueError: substring not found` für die fehlende Karte. Rohlog Abschnitt 7.1.

**2. Gegenprobe der endgültigen Fassung, zweistufig.** Nach der Umsetzung wurden die betroffenen Dateien beiseitegelegt und aus `git show HEAD:` zurückgeschrieben:
- Vue-Karte und `en.json` zurück: `2 failed`, Exit 1.
- Nur eine einzige Datei zurück, `fr.js`, alles andere eingebaut: **genau ein Befund**, `'fr.js fr: the owner protection note is missing or empty'`, Exit 1. Damit ist belegt, dass das Tor beide Dateien eines Sprachpaares prüft und nicht nur die `.json` (Owner-Regel: Kataloge immer paarweise).

Danach zurück aus der Sicherung und `md5sum -c` über alle neun Dateien: `OK`, Exit 0. Rohlog Abschnitt 7.3.

**3. Die erwarteten Zeichenketten im Tor sind von Hand getippt**, nicht aus dem Katalog gelesen. Sonst prüfte der Katalog sich selbst. Dieselbe Trennung gilt für die Messung der Zeichen- und Satzzahlen in Abschnitt 1 des Rohlogs (von Hand) gegen Abschnitt 2 (aus `02-TEXTS.md` gelesen); beide kommen auf dieselben Werte.

**4. Selbsttest des Prüfers**, `test_self_the_owner_protection_check_fires_on_a_dropped_and_on_an_untranslated_note`: fehlender, leerer, unübersetzter und umformulierter Wert schlagen an, und das Weglassen des dritten Satzes ebenfalls. Ohne diesen Selbsttest wäre ein stiller Prüfer möglich, der nichts findet, weil er nichts prüft.

**5. Positivkontrollen in der Messung selbst.** Das Prüfskript des Textentwurfs führt drei Kontrollwerte mit, die gegen die Regeln verstossen (241 Zeichen, vier Sätze, ein Em-Dash); alle drei werden gemeldet. **Ehrlich dazu:** die erste Fassung dieser Kontrolle war falsch (240 statt 241 Zeichen) und hat nicht angeschlagen; das Skript hat das selbst als `ERGEBNIS: ROT ['Positivkontrolle hat nicht angeschlagen']` mit Exit 1 gemeldet. Beides steht im Rohlog Abschnitt 2, nicht stillschweigend bereinigt.

**6. Gegenprobe des Textentwurfs gegen die Datei.** Eine Kopie von `02-TEXTS.md` ohne genau die eine neue Zeile (189 gegen 188 Zeilen) lässt die Prüfung von GRUEN/Exit 0 auf ROT/Exit 2 kippen. Rohlog Abschnitt 3.

**7. Der Code-Kommentar geht nicht in den Browser.** Die Vue trägt einen HTML-Kommentar mit dem Verweis `runner.py:478-486`. Im gebauten Bündel: `grep -c "runner.py" php/js/pii_redaction-review.mjs` -> `0`, während der neue Text einmal drinsteht. Der Produktionsbau wirft Kommentare weg, der interne Dateiverweis erreicht den Nutzer also nicht.

**8. Die beiden Info-Karten schliessen sich aus.** Dieser Beleg fehlte dem Plan und ist am Code nachgetragen: `backend/src/pii_redaction_backend/runner/runner.py:478` verzweigt `if job.expected == "pdf":` und setzt dort allein `owner_protection_dropped` (480); erst der `else`-Zweig für DOCX und ODT setzt `macros_removed` und `external_links_removed` (481 bis 486). `owner_protection_dropped` gibt es also nur für PDF, `macros_removed` nur für DOCX und ODT. Der neue PHPUnit-Test `testTheOwnerProtectionNoticeFollowsItsEvent` hält das auf der PHP-Seite fest (gesetzte Besitzerflagge, `macrosRemoved` bleibt falsch); er spricht das Muster des Runners nicht nach, sondern prüft den Zustand, den die PHP-App daraus macht.

## Gates (lokal, 12.12.2026)

| Tor | Ergebnis | Exit |
|---|---|---|
| `uv run pytest -q -rs` (ganze Suite, zweiter Lauf) | **2043 bestanden, 97 übersprungen**, davon 56 "container only", 109,48 s | **0** |
| dieselbe Suite noch einmal auf dem ausgelieferten Stand (nach `fe4b078`) | **2043 bestanden, 97 übersprungen**, 107,17 s, 0 Warnungen | **0** |
| Warnungen im Testlog (`grep -ci warning`) | **0**, keine neue Warnung | - |
| Plan-Satz: test_trilingual, test_php_gates, test_php_schema, test_ui_assets, test_public_texts | **136 bestanden** in 3,43 s (133 vorher plus die drei neuen) | **0** |
| `uv run ruff check --no-cache .` | All checks passed | **0** |
| `uv run ruff format --check --no-cache .` | 144 files already formatted | **0** |
| `PYRIGHT_PYTHON_FORCE_VERSION=latest uv run pyright` | 0 errors, 0 warnings, 0 informations | **0** |
| `uv run vulture` | keine Ausgabe | **0** |
| `cd php && npm run build` | vite 7.3.7, built in 3,19 s | **0** |

2043 ist 2040 vor diesem Plan plus die drei neuen Tests; die Skip-Zahl ist unverändert.

**Der erste Gesamtlauf nach Task 3 war Exit 1**, mit genau einem Fehlschlag: `tests/test_soffice_risks.py::test_the_trace_marks_steps_and_dumps_stacks`. Dieser Plan fasst keine Python-Quelldatei des Produkts an, nur `backend/tests/test_trilingual.py`, und der Test hängt an keiner davon. Derselbe Test ist in `deferred-items.md` schon von 02-29 mit genau dieser Meldung als flatternd vermerkt; einzeln lief er sofort grün, der zweite Gesamtlauf ebenso. Der Befund ist als Wiederauftreten in `deferred-items.md` nachgetragen, mit dem Vorschlag für den Plan, der die Datei ohnehin anfasst, **nicht hier behoben** (ausserhalb des Plans).

**Ein Fehler, den ich selbst eingebaut und behoben habe:** das Einfügeskript für die Kataloge nutzte zuerst `Path.write_text`, das auf Windows "\n" nach "\r\n" übersetzt und damit alle acht Dateien von LF auf CRLF umschrieb. Belegt durch den Fehlschlag von `test_the_french_catalogue_protects_sixteen_hyphens_in_sync` (`assert "\r" not in text`). Behoben mit `read_bytes`/`write_bytes`, die acht Dateien zurückgesetzt und neu eingefügt; `git diff` meldet seither je Datei genau eine Zeile mehr. Rohlog Abschnitt 7.4.

## Abweichungen vom Plan

**1. Der Worktree stand nicht auf `defe1cb`.** Er stand auf `fda318d`, 44 Commits hinter `main`, mit nur Phase 01 unter `.planning/phases/`; die Plandatei existierte dort nicht. `fda318d` war Vorfahre von `defe1cb` und der Arbeitsbaum sauber, deshalb `git merge --ff-only main`: reines Vorspulen, kein Merge-Commit, kein fremder Commit verändert.

**2. Zwei Dateien ausserhalb von `files_modified`.**
- `raw/02-30-texts.log` (neu): die Regel "eine Belegzeile, die nur in der Shell lief, ist kein Beleg" verlangt eine committete Datei mit Befehl und Ausgabe. Der Plan nennt keinen Ort; `raw/` ist der Ort, den 02-33 dafür benutzt.
- `deferred-items.md`: Pflichtort für Befunde ausserhalb des Plans (der flatternde Test).

Keine der von Plan 02-37 deklarierten Dateien ist angefasst.

**3. Zwei Zahlen im Plan sind berichtigt.**
- Zeichenzahlen: der Plan nennt DE 176, EN 158, FR 194. Gemessen sind DE 172, EN 160, FR 193. Die harte Grenze von 240 reisst keine davon.
- Zeilennummer: der Plan nennt für die Zuweisung in `apply()` "Zeile 437", sie liegt auf 442 (`apply()` beginnt auf 432). Alle übrigen Zeilennummern des Plans stimmen; gegengeprüft im Rohlog Abschnitt 6.

**4. Eine Korrektur an meiner eigenen Zwischenmeldung.** Der dritte Satz ist wortgleich der **zweite** Satz des Makro-Hinweises der Gruppe 4, die aus zwei Sätzen besteht, nicht dessen dritter. In `02-TEXTS.md` richtiggestellt.

**5. Der Reihenfolge-Test des Tors war in erster Fassung falsch** (er verglich mit dem ersten von zwei `pii-review__actions`-Blöcken der Datei, dem des Fehlerzustands auf Zeile 52) und schlug nach der Umsetzung noch fehl. Berichtigt, der Aktionsblock wird ab der Makro-Karte gesucht. Rohlog Abschnitt 7.2.

## Was lokal nicht belegbar ist

- **`php -l`**: auf dieser Maschine ist kein PHP installiert (`php --version` -> `command not found`). Die fünf geänderten PHP-Dateien sind **nicht** von einem Parser gelesen worden. Ersatz, der kein Ersatz ist: die Diffs sind von Hand gegen Tabulatoren und Klammern geprüft (67 neue Zeilen beginnen mit Tabulator, 0 mit Leerzeichen), und `test_php_gates` liest dieselben Dateien und ist grün.
- **`vendor/bin/phpunit`**: nicht lauffähig, `php/vendor` existiert nicht und PHP fehlt ohnehin. Lokal wurde hier keine PHPUnit-Zahl behauptet; die zehn neuen beziehungsweise erweiterten Testmethoden (Liste im Rohlog Abschnitt 7.9) sind lokal nicht gelaufen. **Nachgetragen am 12.12.2026 aus Lauf 48936382047** (`php.yml` auf `c8fa5e3`, success): `php -l` meldet "No syntax errors detected" für alle PHP-Dateien, und `PHPUnit over the PHP app` endet mit `OK (350 tests, 3089 assertions)`.

  Die Zuordnung auf diesen Plan geht über die Zählung, weil der Job keine Methodennamen ausgibt: der Lauf davor (48801760530 auf `61709f9`, derselbe Workflow) zeigt `OK (346 tests, 3032 assertions)`. Also plus 4 Tests und plus 57 Zusicherungen. Vier ist genau die Zahl der neuen Methoden (`git diff` über `php/tests` zählt vier neue `public function test`-Zeilen), die 57 zusätzlichen Zusicherungen tragen die sechs erweiterten Methoden. Zwischen den beiden Läufen ändert nur dieser Plan PHP-Dateien, 02-37 fasst keine an, die Differenz ist also zuordenbar. Methodennamen belegt der Lauf nicht; das wäre erst mit `--testdox` zu haben.
- **Die Karte im Browser**, in allen Breiten und Farbschemata: Plan 02-39 (so im Plan vorgesehen).
- **Das Erscheinen ohne Neuladen an einer echten Instanz**: braucht `nextcloud/server`, also CI oder eine laufende Instanz.

## Abnahmekriterien des Plans

| Kriterium | Stand |
|---|---|
| `grep -c "Gruppe 8"` in 02-TEXTS.md mindestens 1, Zeile mit vier Sprachspalten | erfüllt, 1 Treffer, vier Spalten belegt |
| kein Gedankenstrich in 02-TEXTS.md | erfüllt, 0; ebenso 0 unter `php/src`, `php/lib`, `php/l10n`, `php/tests` und im Rohlog |
| jeder Wert höchstens 240 Zeichen und höchstens drei Sätze | erfüllt, gemessen |
| Freigabezeile mit Datum unter Gruppe 8 | erfüllt, 2026-12-12, Wortlaut eingetragen |
| `grep -c "ownerProtectionDropped"` je Quelldatei mindestens 1, JobService mindestens 2 | erfüllt: JobService 4, ReviewController 1, JobController 2, Vue 4 |
| `grep -c "Set them again in the copy before handing it out"` je Katalogdatei genau 1 | erfüllt, acht Dateien je 1 |
| Karte zwischen Makro-Karte und Aktionsblock | erfüllt: 114 Makro, 124 neue Karte, 130 Aktionen, alle im isReady-Block |
| `npm run build` ohne Fehler, test_ui_assets grün | erfüllt, Exit 0 |
| PHPUnit-Job von php.yml grün, Lauf-Nummer ins SUMMARY | erfüllt: Lauf **48936382047** auf `c8fa5e3`, success. `php -l` ohne Syntaxfehler über alle PHP-Dateien, `PHPUnit over the PHP app` `OK (350 tests, 3089 assertions)` |

## Erfolgskriterium des Plans

"Eine Review einer nur besitzergeschützten PDF zeigt den freigegebenen Hinweis in der Sprache des Nutzers; ohne das Ereignis erscheint keine Karte; der Protokolleintrag bleibt."

Der dritte Teil ist lokal belegt (das Ereignis ist unverändert, und der neue PHPUnit-Test prüft, dass es genau einmal im Protokoll steht). Die ersten zwei Teile sind in PHP und in der Vue gebaut und durch die PHPUnit-Tests und das Katalogtor abgedeckt, Der CI-Lauf von `php.yml` ist nachgetragen (48936382047, `OK (350 tests, 3089 assertions)`, `php -l` sauber), die zwei Teile sind damit auf der Code- und Testebene belegt. Offen bleibt allein das Bild aus Plan 02-39: dass die Karte im Browser so aussieht und in allen Breiten und Farbschemata steht, zeigt kein PHPUnit-Lauf.

## Self-Check: PASSED

Am 12.12.2026 gegengeprüft, nicht vermutet.

- **Dateien:** alle 20 im SUMMARY genannten Dateien existieren (`[ -f ]` je Datei): SUMMARY, Rohlog, 02-TEXTS.md, deferred-items.md, die drei PHP-Klassen, die Vue, die drei PHPUnit-Dateien, test_trilingual.py und die acht Katalogdateien.
- **Commits:** `efff444`, `87d5728`, `836cd22`, `fc25a15` liegen alle auf `worktree-agent-a742297ebf7d3f5c9`, Autor jeweils `street1983nk <k.cherif@outlook.de>`.
- **Verbotene Zeilen:** `git log defe1cb..HEAD --format=%B | grep -ciE "claude-session|co-authored-by|closes|fixes #|resolves"` -> **0**.
- **Zitierte Testnamen:** die drei neuen Tests in `test_trilingual.py`, die zwei in `JobServiceTest`, der eine in `ReviewControllerTest` und der eine in `JobControllerTest` sind mit `grep -c` je gefunden.
- **Zitierte Zeilennummern:** 114 (Makro-Karte), 124 (neue Karte), 130 (Aktionsblock), 211, 263, 456 mit `grep -n` bestätigt; `runner.py:478-486` ebenso.
- **Gedankenstriche:** 0 in diesem SUMMARY, 0 im Rohlog, 0 in 02-TEXTS.md, 0 unter `php/src`, `php/lib`, `php/l10n`, `php/tests`.
- **Keine Löschung in einem Commit:** `git diff --diff-filter=D` je Commit leer.
- **Keine Datei aus Plan 02-37 angefasst:** die 18 geänderten Dateien sind einzeln vorgemerkt und benannt, keine davon steht in der Liste von 02-37.
