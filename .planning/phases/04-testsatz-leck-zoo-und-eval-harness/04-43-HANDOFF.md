# 04-43: Übergabe der Nachbesserung nach dem Code-Review

Stand 26.12.2026, 17:13 angehalten, weil der Owner die Sitzung leert. Zweig `phase04-p43`, Ordner `C:\Users\Student\nextcloud-pii-redaction\.claude\worktrees\phase04-p43`, letzter Codestand 86bb349. Kein Push, kein Merge. Der Arbeitsbaum ist sauber, der Container `pii-0443-php` ist entfernt, kein eigener Prozess läuft.

Alle Tests und Fixes sind committet, es liegt nichts Ungesichertes im Scratchpad. **Noch nicht gelaufen** ist nach dem Fix: die volle Suite (auf keiner der drei Datenbanken), 15 von 35 Mutanten, `review.spec.ts` im Browser.

## Stand je Fund

| Fund | Stand | Commit | Belegt durch |
|---|---|---|---|
| WR-01 | behoben | rot dfe9e9d, Fix 56ef6f4 | Messung am Server, rot vor grün auf SQLite, 5 Mutanten `w1-*` rot |
| IN-01 | behoben (`IFileAccess::getByFileIds`) | 56ef6f4 | Abfragezahlen unten, 3 Mutanten `i1-*` rot |
| IN-03 | behoben | 86bb349 | 2 Mutanten `i3-*` rot |
| IN-04 | behoben | 86bb349 | Mutant `i4-*` rot |
| IN-05 | behoben | rot 5a15495, Fix 7292edb | Bundle im Browser mit gefälschten Antworten: vorher 5 von 8 rot, danach 8 von 8 grün, 5 von 5 UI-Mutanten rot |
| IN-08 | behoben (Kommentare, zwei fehlende Tests) | dfe9e9d, 56ef6f4, 86bb349 | 2 Mutanten `i8-*` rot |
| IN-06 | gemessen, SUMMARY noch nicht berichtigt | offen | Messung unten |
| IN-07 | Restrisiko, SUMMARY noch nicht ergänzt | offen | Text unten |
| IN-02, WR-02 | nicht angefasst (04-42 und 04-44) | | |

## Messwerte

**WR-01, Server 34.0.7.2, SQLite** (`out2/ereignisse.txt`): Für Ordner und Datei, mit und ohne Papierkorb, kommen immer beide Ereignisse. Beide Registrierungen bekommen dieselbe Listener-Instanz (Objekt 3398, 3398, danach 3398; `Server::get` zweimal: dieselbe). Der Knoten des zweiten Ereignisses ist immer ein `NonExistingFile`, auch bei Ordnern; verlässlich ist daran nur der Pfad. Die Annahme "dieselbe Instanz" trägt also, der Zustand im Listener bleibt.

**Team-Ordner, groupfolders 22.0.6** (`out2/team.txt`): Unterordner gelöscht: beide Ereignisse, die zwei Aufträge darin `cancelled`, der daneben `queued`. Ganzer Team-Ordner gelöscht (Team-Ordner vorher 1, danach 0): gleiches Ergebnis.

**Gescheitertes Löschen**: Fälle "A refused deletion ends no job" (Ordner im Browser, Ordner durch eine App, einzelne Datei; offener Lesestrom, `LockedException`) und "A deletion another app aborts ends no job": vor dem Fix rot, danach grün, die Aufträge bleiben offen.

**Rot vor grün** (Filter `OriginalGoneTest|FileLifecycleListenerTest|FileAccessTest|JobServiceTest|QueueMapperTest|CleanupJobTest`, SQLite): vor dem Fix 288 Tests, 21 Fehler, 7 Fehlschläge, Exit 2 (`out2/rot4.txt`). 20 der Fehler kommen vom neuen Konstruktor, einer von der fehlenden Methode `filesBelow`. Danach 288 grün, 4235 Zusicherungen, Exit 0 (`out2/gruen4.txt`).

**Statische Prüfungen nach dem Fix**: `test_php_gates`, `test_php_schema`, `test_workflows`: 172 grün, Exit 0 (`out2/tore5.txt`). `php -l` ohne Befund.

**Abfragen beim Löschen eines Ordners** (`out2/abfragen.txt`): ohne offenen Auftrag 1; 1 oder 100 offene Dateien außerhalb 2; 1100 außerhalb 3; 1 im Ordner 6; 100 im Ordner 402. Das Suchen kostet höchstens eine Abfrage je 1000 offene Dateien, der Rest ist das Beenden der Aufträge.

**IN-06** (`out2/in06.txt`): Alter Stand 0.1.0 installiert, danach die neuen Dateien: CleanupJob 0 mal eingetragen, nach `occ upgrade` ohne neue Version weiter 0, nach `occ app:disable` und `occ app:enable` 1 mal. Eine frische Installation ist nicht nötig, der Hinweis in der SUMMARY ist falsch.

**Mutanten**: 20 von 35 gelaufen, alle 20 rot, jeweils zurückgesetzt (`out2/mutanten.txt`). Der 21. (`3-ohne-faellig`) wurde beim Anhalten abgebrochen, er zählt nicht; `JobMapper.php` ist zurückgesetzt.

**Speicher**: Start 16:57:34 bei 5506568 KiB frei, kein Container und keine fremde Testreihe lief. Tiefster Wert während des Laufs: 4213156 KiB.

## Regel zum Speicher

Der Koordinator hat den Owner am 26.12.2026 gefragt: "Darf der PII-Agent die PHP-Testcontainer für 04-43 und 04-44 auf deinem Rechner schon ab 4 GB freiem Speicher starten, mit höchstens 2 GB für den Container?" Antwort laut Koordinator: "ja".

- Start ab 4194304 KiB frei, immer `--memory 2g --memory-swap 2g`, nur ein Container gleichzeitig, MariaDB und PostgreSQL darin.
- Beim Start läuft keine andere große Testreihe (pytest, `test/run.cjs`), sonst warten. Fremde Prozesse und Container nie beenden.
- Unter 1572864 KiB im Lauf den eigenen Container stoppen und melden.
- Für Läufe mit Texterkennung oder dem App-Abbild bleiben 6291456 KiB.

`start.sh` setzt das um, samt Wache.

## Nächste Schritte

Skripte und Ausgaben liegen in `C:\Users\Student\pii-0443-handoff` (Pfade darin sind schon umgestellt). In Git Bash:

```bash
H=/c/Users/Student/pii-0443-handoff; . $H/env.sh        # setzt P und W, wechselt in den Worktree
bash $H/start.sh 240                                    # im Hintergrund: Tor, Container, Einrichtung, Wache
tail -2 $H/out2/setup.txt                               # warten bis EXIT 0 (rund 4 Minuten)
```

1. Restliche 15 Mutanten, einer nach dem anderen (rund 20 Sekunden je Stück). Erwartet: jeder `EXIT 1` und `zurückgesetzt`.
   ```bash
   for m in $(python $P/mut.py x liste | tr -d '\r' | grep '^3' | grep -v info-xml); do
     mut $m 'CleanupJobTest|JobServiceTest|ReviewControllerTest|QueueMapperTest'; done | tee $P/out2/mutanten-rest.txt
   # 3-ohne-info-xml braucht eine eigene frische Instanz:
   f=$(python $P/mut.py $W 3-ohne-info-xml | tr -d '\r'); dx bash /ctx/instance.sh mut
   dx bash /ctx/t.sh mut --testdox --filter CleanupJobTest | tee $P/out2/mut-3-ohne-info-xml.txt; git checkout -- $f
   ```
   Danach `git diff --exit-code`.
2. Volle Suite, nacheinander, je mit Exit-Code in der Datei:
   ```bash
   dx bash /ctx/instance.sh voll;  t voll-sqlite voll
   dx bash /ctx/maria.sh;          t voll-mysql mysql_nc
   dx bash /ctx/pg.sh;             t voll-pgsql pgsql_nc      # beendet MariaDB vorher
   ```
   Vergleich erste Runde: 625 Tests je Datenbank, einer auf MariaDB und PostgreSQL übersprungen (nur SQLite). Jetzt müssen es mehr sein, kein Test darf entfallen sein.
3. Python-Prüfungen: `gates tore-ende`, dazu `test_playwright_contract`, `test_ui_assets`, `test_trilingual`, `test_api_routes`, `test_lockstep`, `test_public_texts`, `test_release_archives`, `test_store_metadata` (gleicher Aufruf wie in `gates`, siehe `env.sh`).
4. Aufräumen: `docker rm -f pii-0443-php`, dann `docker ps -a --filter name=pii-0443` leer. Selbst erzeugte, ignorierte Ordner löschen: `php/vendor`, `php/.phpunit.cache`, `php/node_modules`, `php/js`, `ci/playwright/node_modules`. Nie `occ app:remove` (würde den eingehängten Ordner `php/` löschen), kein `git clean`.
5. `04-43-SUMMARY.md` ergänzen, Abschnitt "Nachbesserung nach dem Code-Review": Tabelle, Messwerte, Speicherregel samt Owner-Wortlaut von oben, Testzahlen, Mutanten. Dabei berichtigen:
   - Zeile 190 (IN-06): `occ app:disable` und `occ app:enable` genügen.
   - Verhalten des Listeners und Abfragetabelle (alter Stand: Aufträge enden schon bei der Ankündigung).
   - IN-07 als Restrisiko: Springt die Uhr um mehr als 14 Tage vor, enden alle offenen Aufträge auf einmal. Lief die Uhr zeitweise vor, halten `updated_at` und `lease_until` aus der Zukunft einen Auftrag und unter Umständen den Platz bis zu diesem Zeitpunkt fest.
   - Dateien, Commits, `actuals`, Self-Check.
   Danach diese Datei entfernen oder als erledigt kennzeichnen.
6. Commit mit `bash $P/commit.sh "docs(04-43): ..." <Dateien>` (prüft den Zweig, ohne Trailer). Kein Push.

`review.spec.ts` (Block `hinweise-abgelaufen-409`) ist nur typgeprüft. Ein Lauf braucht den Browser-Stack mit App-Abbild, also 6291456 KiB.

## Inhalt von `C:\Users\Student\pii-0443-handoff`

| Pfad | Inhalt |
|---|---|
| `env.sh` | Helfer `dx`, `t`, `gates`, `mut` |
| `start.sh`, `commit.sh` | Tor mit Start und Wache; Commit ohne Trailer |
| `mut.py` | 35 Mutanten, `python mut.py x liste` |
| `prod4.py`, `tests4.py` | Umbau von Produkt und Tests, schon angewendet und committet |
| `ui.mjs` | Prüfung des Bundles im Browser mit gefälschten Antworten (IN-05) |
| `ctx/setup.sh`, `instance.sh`, `t.sh`, `maria.sh`, `pg.sh` | Einrichtung, frische Instanz, Testaufruf, Datenbanken |
| `ctx/ereignisse.php`, `team.sh`, `team.php`, `in06.sh`, `abfragen.php` | die Messungen oben |
| `out2/` | alle Ausgaben dieser Runde |

Keine echten Zugangsdaten: Das Admin-Passwort entsteht bei jedem Start zufällig, das Datenbankpasswort ist ein Platzhalter für die Datenbank im Container.
