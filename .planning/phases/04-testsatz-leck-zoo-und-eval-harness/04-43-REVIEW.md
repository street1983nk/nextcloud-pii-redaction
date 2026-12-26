---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 43
reviewed: 2026-12-26T12:45:13Z
depth: deep
diff: c939903..133ac0a (php)
files_reviewed: 15
files_reviewed_list:
  - php/appinfo/info.xml
  - php/lib/BackgroundJob/CleanupJob.php
  - php/lib/Controller/QueueController.php
  - php/lib/Controller/ReviewController.php
  - php/lib/Db/JobMapper.php
  - php/lib/Listener/FileLifecycleListener.php
  - php/lib/Service/FileAccess.php
  - php/lib/Service/JobService.php
  - php/tests/Unit/CleanupJobTest.php
  - php/tests/Unit/FileLifecycleListenerTest.php
  - php/tests/Unit/JobServiceTest.php
  - php/tests/Unit/OriginalGoneTest.php
  - php/tests/Unit/QueueControllerTest.php
  - php/tests/Unit/QueueMapperTest.php
  - php/tests/Unit/ReviewControllerTest.php
findings:
  critical: 0
  warning: 2
  info: 8
  total: 10
  necessity: 0
status: issues_found
---

# Plan 04-43: Code-Review

**Urteil:** Der Kern trägt. Zustand, Alter und Reservierung stehen im selben UPDATE. Ein neu ausgegebener oder vom Nutzer bewegter Auftrag kann deshalb nicht ablaufen. Kein kritischer Fund, zwei Warnungen: Ein gescheitertes Löschen eines Ordners beendet die Aufträge trotzdem (WR-01), und eine gerade laufende Kopie ist gegen die Frist nicht geschützt, auch nach dem heutigen Plan 04-44 nicht ganz (WR-02).

**Grundlage:** Nur gelesen, keine Testläufe, kein Docker. Aussagen zum Server stammen aus dem öffentlichen Quelltext von stable34, einzelne Stellen auch aus stable33 und stable35. Was am laufenden Server nicht gemessen ist, steht als "gelesen" oder "Vermutung" da. Mitgelesen: Runner und `nc.py` aus 04-42, `PublishJob`, `PublishService`, `GatewayController`, `ReviewPlaceholder.vue`, Plan 04-44.

## Antworten auf die sieben Fragen

| Frage | Antwort |
|---|---|
| 1. CleanupJob | Bedingung, Blättern und Fehler je Zeile sind richtig. Gleichzeitige cron-Prozesse sind harmlos: Der Server startet den Job nicht doppelt, und selbst dann gewinnt nur ein UPDATE. Für immer liegen bleibt ein Auftrag nur ohne registrierten Job (IN-06) oder nach einer falsch gestellten Uhr (IN-07). |
| 2. Bekannter Rest | Kein Leck und keine verwaiste Kopie, aber eine verlorene Freigabe. 04-44 verkleinert die Lücke, schließt sie nicht (WR-02). |
| 3. Ordnerlöschung | Findet Aufträge aller Nutzer auf Dateien darin und schont eingehängte Freigaben (gemessen). Beendet zu viele, wenn das Löschen scheitert (WR-01). Team-Ordner sind nicht gemessen (IN-08). Kosten heute vertretbar, es geht mit 2 statt 301 Abfragen (IN-01). |
| 4. claim-purge | Aufruferprüfung und Attribute gleich wie bei `claim`, nur Löschaufträge, Antwortform passt zu `nc._parse_claim`. Ohne Auftrag kommt 200 mit leerem Objekt, der Runner macht daraus `None`. 403 und 404 ebenso, ohne CompanionGone. Regel 21 fehlt nur als Test, sieht aber seit diesem Plan auch bei `claim` weniger (IN-02). |
| 5. E1b | Frist und 409 sind richtig. Die Oberfläche zeigt kurz die falsche Meldung "Erneut versuchen", danach die Karte "abgelaufen" (IN-05). |
| 6. Upgrade | Keine Migration nötig, `expires_at` gibt es seit Version000100 mit Standard 0. Der Job wird bei Versionssprung oder erneutem Aktivieren registriert (IN-06). |
| 7. Tests, Protokoll | Protokollzeilen sauber, nur Kennungen und Klassen. Lücken und falsche Kommentare in IN-08. |

## Warnungen

### WR-01: Scheitert das Löschen eines Ordners, enden die Aufträge darin trotzdem

**Datei:** `php/lib/Listener/FileLifecycleListener.php:57`, `:67`

**Ablauf (Reihenfolge im Server gelesen, `View::basicOperation`, Zeilen 1218 bis 1234 in stable34, gleich in stable33 und stable35):**

1. Ein Nutzer löscht den Ordner "Akten". Darin wird gerade eine Datei heruntergeladen oder hochgeladen, oder der eigene Container holt über den `GatewayController` ein Original. Jeder offene Lesestrom hält eine geteilte Sperre auf der Datei und auf allen Ordnern darüber.
2. Der Server meldet zuerst `BeforeNodeDeletedEvent`. Der Listener beendet alle Aufträge im Ordner, auch die anderer Nutzer.
3. Erst danach verlangt der Server die exklusive Sperre auf den Ordner. Sie scheitert, der Nutzer bekommt "gesperrt" (423), der Ordner bleibt.
4. Alle Prüfungen darin sind weg, die Karte sagt "Die Datei wurde gelöscht", obwohl die Datei lebt. Das Backend löscht die Zwischendaten.

Dasselbe passiert, wenn der Speicher das Löschen ablehnt oder eine andere App das Ereignis abbricht (`AbortedEventException`).

Das verletzt die Zusage des Plans "kein Auftrag endet, dessen Datei weiterlebt" (T-04-140). Für einzelne Dateien gab es das Verhalten schon vorher. Neu ist die Reichweite: Ein gescheiterter Klick trifft alle Aufträge unter dem Ordner. Nicht kritisch, weil kein Original verloren geht und eine neue Analyse möglich ist.

**Vorschlag:** Im Ereignis davor nur die betroffenen Datei-IDs bestimmen und je Pfad merken. Beenden erst bei `NodeDeletedEvent` für denselben Pfad, der Server sendet es nur nach Erfolg. Das gilt dann auch für einzelne Dateien. Bleibt das zweite Ereignis aus, fängt die Frist den Auftrag.

Vorher messen: das zweite Ereignis mit und ohne Papierkorb, und ob der Listener für beide Ereignisse dieselbe Instanz ist. Test: einen Lesestrom auf eine Datei im Ordner offen halten, den Ordner löschen, `LockedException` erwarten, Aufträge bleiben offen.

### WR-02: Eine gerade laufende Kopie kann ablaufen, 04-44 schließt die Lücke nicht ganz

**Datei:** `php/lib/BackgroundJob/CleanupJob.php:77`, `php/lib/BackgroundJob/PublishJob.php` (`run`)

**Ablauf heute:**

1. Der Auftrag steht seit über 14 Tagen auf verified, weil cron stand. Im Modus AJAX reichen dafür Schulferien ohne Besucher.
2. Danach laufen mehrere cron-Prozesse zugleich. Im Modus AJAX startet jeder Seitenaufruf einen, der genau eine Aufgabe nimmt.
3. Prozess A startet `PublishJob`. Der Server entfernt dessen Zeile vor `run`.
4. Prozess B startet `CleanupJob`. `has()` ist falsch, `toExpired` trifft.
5. A schreibt die Kopie, `toPublished` kommt zu spät, die Kopie wird zurückgezogen.

**Schwere:** gering bis mittel. Das Fenster dauert so lange wie Abholen und Schreiben der Kopie und verlangt einen langen Stillstand. Folge: Die freigegebene Prüfung ist verloren, und nach E2 kommt keine Meldung. Es entsteht weder ein Leck noch eine Kopie ohne Auftrag.

**Was 04-44 bringt:** Das Wiedereinreihen vor der Frist setzt `updated_at` neu und löst damit den Hauptfall. Offen bleiben drei Fälle:

- Die Zeile ist beim Wiedereinreihen noch da (übersprungen). `PublishJob` startet, dann kommt der Schritt mit der Frist: `has()` ist falsch, der Auftrag endet.
- Der zusätzliche Tag ist um, und `PublishJob` läuft gerade. `has()` wird dann gar nicht mehr gefragt.
- Neu durch 04-44: Bei `attempts` gleich 3 und einer Kopie, die mehr als eine Stunde auf cron gewartet hat und jetzt läuft, endet der Auftrag als `repeatedly_stuck`.

Der Plan 04-44 nennt diese Fälle nicht, obwohl das SUMMARY den Rest dorthin weitergibt.

**Vorschlag für 04-44, eine Abfrage:** `PublishJob` meldet seinen Start als Änderung, direkt nach dem Lesen des Auftrags und vor dem Abholen:

```sql
UPDATE pii_jobs SET updated_at = :now, expires_at = 0
WHERE id = :id AND status = 'verified'
```

Damit scheitern Frist und Wiedereinreihen von selbst an ihrer Altersbedingung, in derselben Datenbankzeile. Es bleiben nur die Millisekunden zwischen dem Entfernen der Zeile und diesem UPDATE. Die Zahl der getroffenen Zeilen nicht auswerten: MySQL meldet 0, wenn sich in derselben Sekunde nichts ändert.

Test: `CleanupJob` läuft, während `PublishService` die Bytes holt, einmal mit `expires_at` 0, einmal mit erreichtem `expires_at`, einmal mit `attempts` 3. Der Auftrag wird jedes Mal published.

## Hinweise

### IN-01: Kosten der Ordnerlöschung, einfacher Weg mit wenigen Abfragen

**Datei:** `php/lib/Service/FileAccess.php:81`, `php/lib/Listener/FileLifecycleListener.php:67`

Teuer sind nicht die 701 Abfragen bei 100 Treffern, sie fallen einmal an und enden 100 Aufträge. Ungünstig sind die 3 Abfragen je offener Datei der ganzen Instanz, bei jedem gelöschten Ordner jedes Nutzers, auch ohne Treffer. Bei 1000 offenen Dateien sind das 3001 Abfragen, nach der Messung im SUMMARY grob hochgerechnet 0,6 Sekunden. Für die ersten Installationen ist das vertretbar.

**Vorschlag:** `OCP\Files\Cache\IFileAccess::getByFileIds()` gibt es seit Nextcloud 29, in stable33 bis stable35 gelesen. Einmal mit allen offenen Datei-IDs und der ID des Ordners fragen, in Blöcken zu 1000. Mitgelöscht wird, was denselben `getStorageId()` hat und dessen `getPath()` mit dem Pfad des Ordners samt Schrägstrich beginnt. Ohne Treffer sind das 2 Abfragen statt 301.

Der Vergleich der Einhängepunkte entfällt, weil eine eingehängte Freigabe auf einem anderen Speicher oder unter einem anderen Pfad liegt. Die vorhandenen Fälle in `OriginalGoneTest` prüfen genau das.

Nebenbei: `openFileIds()` und `findDue()` haben keinen passenden Index (`pii_jobs_queue` beginnt mit `task`), und Zeilen in `pii_jobs` werden nie gelöscht. Ein Index auf `status` gehört in die nächste Migration, nicht in diesen Plan.

### IN-02: Gate-Regel 21 sieht claim-purge nicht, und claim seit diesem Plan weniger

**Datei:** `backend/tests/test_php_gates.py:386`, `php/lib/Controller/QueueController.php:120`

Im Produkt fehlt nichts: `claimPurge` liest zuerst und kehrt ohne Kandidat zurück, PHPUnit vergleicht dazu alle Zeilen von `pii_jobs` und `pii_slot`. Die Regel prüft aber nur den Rumpf von `claim`. Der Bau der Antwort ist nach `handOut` gewandert und damit aus ihrem Blick.

Mit einem Leseskript an veränderten Kopien geprüft: Ein `ensureSlot()` in `claimPurge` oder in `handOut` meldet die Regel heute nicht. Mit der Ergänzung unten wird beides gemeldet, der heutige Stand bleibt ohne Fund.

**Kleinste Ergänzung** in `idle_claim_writes`:

- Im Controller über `claim`, `claimPurge` und `handOut` laufen, ein fehlender Rumpf ist ein Fund
- `JobMapper::claimPurgeOnly` enthält keinen Schreibaufruf
- In `claimPurge` steht vor `if ($candidates === []) {` kein Schreibaufruf
- Selbsttest: `QUIET_ROUTE` und die Mapper-Probe um diese Methoden ergänzen, dazu je ein Fall mit `ensureSlot(`

### IN-03: Ein Ende mitten in claimNext gibt den Arbeitsplatz frei, den claimNext noch benutzt

**Datei:** `php/lib/Service/JobService.php:608`, `php/lib/Db/JobMapper.php:337` bis `:343`, `:590`

**Ablauf:** `claimNext` nimmt den Arbeitsplatz mit Kennung T und schreibt T in Auftrag 1. Bevor `readBack` liest, löscht ein Nutzer die Datei. `finish` findet jetzt T in der Zeile und gibt Auftrag und Arbeitsplatz frei (vor diesem Plan nur den Auftragszustand, nicht den Arbeitsplatz). `readBack` liefert null, die Schleife nimmt Auftrag 2 mit derselben Kennung T. Auftrag 2 läuft nun ohne Arbeitsplatz, ein zweiter Abruf bekäme zugleich Auftrag 3.

Folge heute praktisch keine: Das Fenster dauert Millisekunden, und der Runner holt immer nur einen Auftrag. Die Zusage "einer zur Zeit" hängt dann aber allein am Runner.

**Vorschlag:** Nach einem verlorenen Kandidaten den Arbeitsplatz mit `freeSlot($token)` freigeben und null zurückgeben, statt weiterzusuchen. Der nächste Abruf kommt nach wenigen Sekunden.

### IN-04: Ein abgelehntes toExpired gibt eine laufende Reservierung zurück

**Datei:** `php/lib/Service/JobService.php:608`

Ist der Auftrag nicht fällig und trägt der Aufrufer die aktuelle Kennung, liefert `updateFrom` falsch, und `finish` gibt trotzdem mit dieser Kennung frei. Der laufende Auftrag verliert Reservierung und Arbeitsplatz, obwohl der Übergang abgelehnt wurde.

Heute nicht erreichbar, weil `findDue` nur Aufträge ohne laufende Reservierung liefert und eine abgelaufene nicht verlängert werden kann. Mit einem zweiten Aufrufer, etwa der Verlängerung in Phase 10, würde es scharf. Kein Test deckt es ab: Alle Fälle mit einem abgelehnten `toExpired` benutzen eine alte oder keine Kennung.

**Vorschlag:** `$held = $stored ? $this->jobs->storedToken($job->getId()) : ($due ? null : $token);` und ein Test: frisch ausgeben, `toExpired` ist falsch, `extendLease` gelingt weiter.

### IN-05: Bestätigen der Hinweise bei beendetem Auftrag zeigt zuerst die falsche Meldung

**Datei:** `php/src/ReviewPlaceholder.vue`, `acknowledge()`, Zweig für Status 409

Bei 409 setzt die Seite `ackFailed` und fragt danach den Zustand ab. Bis zur Antwort steht "Die Kenntnisnahme ließ sich nicht speichern. Erneut versuchen." als Alarm da, auch für Vorleseprogramme. Danach erscheint richtig "Diese Prüfung ist abgelaufen". Scheitert die Abfrage, bleibt der falsche Rat stehen. Außerdem verschwindet das angeklickte Feld, und der Fokus geht verloren.

`requestCopy()` behandelt denselben Fall schon richtig und begründet es im Kommentar. **Vorschlag:** Bei 409 nur `poll()` abwarten und `ackFailed` erst setzen, wenn der Auftrag danach noch auf review steht. Sonst den Fokus auf `stateRegion` setzen.

### IN-06: Registrierung des CleanupJob, Aussage im SUMMARY zu eng

**Datei:** `php/appinfo/info.xml:51`, `:64`

Die Version steht weiter auf 0.1.0. Eine Instanz, die 0.1.0 schon hat, bekommt den Job durch bloßen Austausch der Dateien nicht, und die Frist läuft dort nie. Ein Store-Release mit höherer Version registriert ihn (`AppManager::upgradeApp`, gelesen). Veröffentlicht ist bisher nichts, betroffen sind also nur Testinstanzen.

Das SUMMARY verlangt dafür eine frische Installation. Laut Quelltext reicht `occ app:disable` und danach `occ app:enable`: `Enable` ruft in stable33 bis stable35 `Installer::installApp` auf, und das trägt `background-jobs` immer ein. Einmal messen, dann den Hinweis für die Abnahme-Instanz berichtigen. `testTheServerKnowsTheJobOnce` ist dafür die fertige Prüfung.

### IN-07: Uhrsprung

**Datei:** `php/lib/Db/JobMapper.php:173`

- Springt die Uhr um mehr als 14 Tage vor und läuft dann cron, enden alle offenen Aufträge auf einmal, unwiderruflich. Originale sind nicht betroffen.
- Wird ein Auftrag bei falscher Zukunftszeit angefasst und die Uhr danach zurückgestellt, liegen `updated_at` und `lease_until` in der Zukunft. Er wird bis dahin weder fällig noch neu ausgegeben. War es eine Analyse, ist so lange auch der Arbeitsplatz belegt. Das galt schon vor diesem Plan.

Kein Umbau nötig, aber als Restrisiko ins SUMMARY. Die zweite Linie im Container hilft nur, wenn seine Uhr stimmt.

### IN-08: Kommentare, Testlücken, nicht gemessene Wege

**Falsche Kommentare:**

- `php/lib/Db/JobMapper.php:93`: "due() is the one place that reads it" stimmt nicht, `postpone` und `CleanupJob::end` lesen `expires_at` auch
- `php/lib/Db/JobMapper.php:107`: "Only release() takes it away" stimmt nicht, `giveUp` setzt Kennung und Reservierung ebenfalls zurück

**Vermutlich überlebende Mutanten (gelesen, nicht gelaufen):**

- `postpone` ohne die Bedingung `expires_at = 0`: `CleanupJob::end` prüft vorher dasselbe, ein zweiter Durchgang mit alt gelesenem Auftrag fehlt als Test
- `openFileIds` ohne `DISTINCT`: ändert nur die Kosten, kein Test zählt die Abfragen bei zwei Aufträgen auf einer Datei

**Nicht gemessen:**

- Team-Ordner: Löschen eines Unterordners darin sollte gehen (ein Einhängepunkt, eine Datei-ID für alle Nutzer), das ist eine Vermutung. Löscht ein Admin den ganzen Team-Ordner, kommt vermutlich kein Ereignis, dann greift nur die Frist. `ci/seed.sh` installiert groupfolders schon, ein Fall in 04-45 wäre billig.
- Gescheitertes Löschen (WR-01) und eine laufende Kopie während des Durchgangs (WR-02) haben keinen Test.

---

_Reviewer: Claude (gsd-code-reviewer)_
_Tiefe: deep_
