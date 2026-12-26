---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 40
reviewed: 2026-12-26T07:07:12Z
depth: deep
diff: 1b36cc7..7820b16 (php, ci/playwright)
files_reviewed: 15
files_reviewed_list:
  - ci/playwright/notification.spec.ts
  - php/lib/Controller/QueueController.php
  - php/lib/Controller/ReviewController.php
  - php/lib/Db/JobMapper.php
  - php/lib/Service/JobService.php
  - php/lib/Service/NotificationSender.php
  - php/tests/Race/EntryTableApp.php
  - php/tests/Race/JobAction.php
  - php/tests/Race/rival.php
  - php/tests/Unit/JobServiceFactory.php
  - php/tests/Unit/JobServiceTest.php
  - php/tests/Unit/NotificationRaceTest.php
  - php/tests/Unit/NotificationSenderTest.php
  - php/tests/Unit/QueueControllerTest.php
  - php/tests/Unit/ReviewControllerTest.php
findings:
  critical: 1
  warning: 6
  info: 7
  total: 14
  necessity: 0
status: issues_found
---

# Plan 04-40: Code-Review

**Geprüft:** 26.12.2026
**Tiefe:** gründlich, über Dateigrenzen (dazu gelesen: `PublishService`, `PublishJob`, `FileLifecycleListener`, `GatewayController`, `RetriedTransaction`, `JobHintMapper`, `JobEventMapper`, `ReviewPlaceholder.vue`, `runner.py`, `nc.py`)
**Status:** Funde vorhanden

## Zusammenfassung

**Der Kern hält.** Kein Übergang in `JobService` kann einen beendeten Auftrag wieder öffnen oder ihm die Löschaufgabe nehmen. Die Bedingung im `WHERE` ist auf allen drei Datenbanken atomar, die Meldung läuft unter der Zeilensperre, und keine Schleife ist endlos.

**Ein Fund ist kritisch, stammt aber nicht aus 04-40.** Das Backend löscht die Arbeitsdateien eines gerade richtig abgeschlossenen Auftrags, wenn sein Lebenszeichen in die laufende Rückmeldung fällt (CR-01). Er blockiert 04-40 nicht, gehört aber vor ein Release behoben.

**Eine Verschlechterung kommt aus 04-40 selbst:** die Kopie ohne Meldung (WR-01). Vorher endete genau dieser Fall als `published` mit Meldung.

**Grenzen dieses Reviews:** Auf diesem Rechner gibt es weder PHP noch einen Checkout von nextcloud/server. Die PHP-Suite lief hier nicht. Die Zahlen im SUMMARY zu SQLite, MariaDB und PostgreSQL sind also nicht nachgemessen. Aussagen über das Innere des Servers stammen aus Kenntnis und sind als solche markiert. CR-01 ist mit dem echten `Runner` und nachgestellten Antworten der PHP-App ausgeführt worden.

## Narrative Findings (AI reviewer)

## Kritisch

### CR-01: Ein Lebenszeichen während der Rückmeldung löscht die Arbeitsdateien eines gültigen Auftrags

**Datei:** `backend/src/pii_redaction_backend/runner/runner.py:449-458` und `:425-432`, Gegenstück `php/lib/Controller/QueueController.php:138-142`
**Herkunft:** vorbestehend, nicht durch 04-40 verursacht. Belegt durch Ausführung.

**Ablauf:**
1. Eine Analyse dauert länger als 30 Sekunden. Der Runner schickt `ack(review)` und wartet auf die Antwort. Das Lebenszeichen läuft weiter, denn `_close` gehört zur selben Aufgabe.
2. PHP speichert `review` und gibt die Reservierung frei. Danach verschickt `finish()` noch die Meldung, wartet also unter Umständen auf die Sperre und den Push. Die Antwort ist noch nicht heraus.
3. In dieser Lücke kommt das Lebenszeichen an. Die Kennung passt nicht mehr, die Antwort ist 409.
4. Der Runner deutet 409 als "Auftrag verloren", bricht die Aufgabe ab und löscht `work/<job>`.

**Folge:**
- Bei `review` steht der Auftrag auf "bereit", aber Seitenbilder und Index sind weg. Ein neuer Start hilft nicht: `findOpenFor` liefert für dieselbe Dateifassung wieder diesen Auftrag.
- Bei `verified` fehlt die fertige Ausgabe. `PublishJob` bekommt nichts und beendet den Auftrag als `backend_unavailable`.

**Beleg:** Echter `Runner`, `apply`-Aufgabe, Attrappen für `ack` und `progress` mit der Regel der PHP-App. Ohne Lebenszeichen in der Lücke bleibt die Ausgabe liegen, mit Lebenszeichen ist sie gelöscht, obwohl `ack` mit OK antwortete.

**Häufigkeit (geschätzt, nicht gemessen):** Dauer zwischen Commit und Antwort geteilt durch 30 Sekunden, nur bei Aufgaben über 30 Sekunden. Bei 300 ms wäre das etwa ein Fall in hundert. Sperre und Wiederholungen aus 04-40 können die Lücke verlängern.

**Vorschlag:** Während der Rückmeldung zählt nur deren eigene Antwort. Das Lebenszeichen verlängert weiter, bricht aber nicht mehr ab.
```python
# _StageBox: closing: bool = False; _close(job, stage, ...) setzt stage.closing = True vor dem ersten ack
if outcome is nc.Outcome.REFUSED and not stage.closing:
    stage.aborted = True
    work.cancel()
    return
```
Dazu ein Testfall in `test_runner.py`: `ack` hält an, `progress` antwortet mit `REFUSED`, der Ordner muss bleiben. Der vorhandene Fall `test_a_refused_heartbeat_stops_the_task_without_ack` deckt nur die Ablehnung vor der Rückmeldung ab.

## Warnungen

### WR-01: Kopie liegt ohne Meldung neben einem beendeten Auftrag, neu durch 04-40

**Datei:** `php/lib/Service/PublishService.php:118` und `:135`, `php/lib/Service/JobService.php:494-503`

**Ablauf:** `newFile()` hat die Kopie geschrieben. Bevor `toPublished` speichert, ändert jemand das Original, der Listener setzt `stale`. `toPublished` liefert jetzt `false`, und `place()` wertet den Rückgabewert nicht aus. Ergebnis: Meldung "An analysis was stopped", keine `output_file_id`, die Kopie liegt im Ordner. Startet der Nutzer neu, entsteht eine zweite Kopie mit "(2)".

**War es vorher schon so? Nein.** Vor 04-40 schrieb `toPublished` ohne Bedingung: Der Auftrag endete als `published`, die Kopie war verknüpft, die Meldung lautete `copy_created`. SUMMARY und `deferred-items.md` nennen das Restrisiko, aber nicht, dass es durch die Änderung entstanden ist.

**Gewicht:** mittel. Es ist kein Leck, denn die Kopie ist geprüft und geschwärzt, und die Löschaufgabe läuft. Aber sie gehört zu einer überholten Fassung, kann in einem geteilten Ordner liegen, und niemand erfährt davon. Das Fenster ist kurz.

**Zweiter Weg zum selben Ergebnis:** Wirft `toPublished` nach drei Sperrversuchen, setzt `PublishJob::failQuietly` den Auftrag auf `check_error`. Dann heißt es "fehlgeschlagen", und die Kopie liegt trotzdem da.

**Vorschlag:** Die gerade selbst angelegte Datei wieder entfernen, in beiden Fällen:
```php
try {
	$done = $this->jobs->toPublished($job, $created->getId());
} catch (\Throwable $e) {
	$this->withdraw($job, $uid, $created);
	throw $e;
}
if (!$done) {
	$this->withdraw($job, $uid, $created); // actAs + delete(), Fehler nur mit Klasse protokollieren
}
```
Mit aktivem Papierkorb landet die Kopie dort, was unschädlich ist. Der Entscheid "entfernen oder melden" liegt beim Owner; Entfernen passt zur Meldung, die der Nutzer bekommt. Ein Test fehlt für beide Wege.

### WR-02: Ein Auftrag kann für immer auf `verified` stehen, die Arbeitsdateien bleiben

**Datei:** `php/lib/Controller/QueueController.php:288-292`, `php/lib/BackgroundJob/PublishJob.php:38-60`
**Herkunft:** vorbestehend.

**Ablauf A:** `toVerified` ist gespeichert, danach scheitert `jobList->add` oder der Prozess stirbt. Es gibt keinen `PublishJob`. Das Backend wiederholt nicht: Eine 500 gilt dort als Ablehnung (`nc.py:417`), und ein zweiter Versuch bekäme 409.
**Ablauf B:** cron stirbt mitten im Veröffentlichen. Ein `QueuedJob` wird vor dem Lauf aus der Liste genommen (Kenntnis der Server-API, hier nicht nachgemessen), er kommt also nicht wieder.

**Folge:** `verified` hat keine Aufgabe, weder `claimNext` noch ein anderer Weg fasst den Auftrag an. Index, Seitenbilder und Ausgabe bleiben im Container. Der Nutzer sieht "wird erstellt", und ein neuer Start liefert denselben hängenden Auftrag. Erst eine Änderung oder Löschung der Datei beendet ihn.

**Vorschlag:** Das Einreihen in die Transaktion des Übergangs ziehen (Ablauf A) und hängende `verified`-Aufträge nach einer Frist erneut einreihen (Ablauf B). `publish()` prüft den Zustand schon selbst. Bis dahin in `deferred-items.md` aufnehmen, die Frist aus FLOW-06 (Phase 10) wäre nur das letzte Netz.

### WR-03: Wird der Ordner gelöscht, endet der Auftrag darin nicht

**Datei:** `php/lib/Listener/FileLifecycleListener.php:48-50`, festgeschrieben in `FileLifecycleListenerTest::testAFolderEventIsIgnored`
**Herkunft:** vorbestehend. Dass der Server beim Löschen eines Ordners nur ein Ereignis für den Ordner auslöst und keins je Datei, ist Kenntnis der Server-API und hier nicht gemessen.

**Ablauf:** Ein Auftrag steht auf `review` oder `confirm`. Der Nutzer löscht den übergeordneten Ordner. Der Listener verwirft das Ereignis, weil der Knoten keine Datei ist. Beim Öffnen der Prüfseite meldet `recheck` `Missing`, die Seite antwortet 404, und `recheckJob` beendet nur bei `Changed`. Der Auftrag bleibt offen, Seitenbilder und Index bleiben liegen, und niemand kann ihn mehr erreichen. Dasselbe gilt, wenn eine Freigabe entzogen wird.

**Vorschlag:** Bei einem Ordner die offenen Aufträge suchen, deren Datei darunter liegt, und abbrechen. Mindestens ein periodischer Abgleich offener Aufträge gegen `recheck`. FLOW-06 verlangt die Löschung beim Löschen des Originals ausdrücklich. Zuerst mit einem echten Löschvorgang messen.

### WR-04: Nach dem neuen 409 beim Anfordern der Kopie bleibt die Oberfläche stehen

**Datei:** `php/lib/Controller/ReviewController.php:321-323`, `php/src/ReviewPlaceholder.vue:695-711`, `:299`

**Ablauf:** Die Datei ändert sich, während der Klick auf "Create placeholder copy" unterwegs ist. `movedOn()` antwortet 409 mit `{status: 'stale'}`, aber ohne `reason`. `requestCopy` kennt nur `hintsPending`, `download_blocked` und `original_changed`, also greift der letzte Zweig: "The copy could not be requested. Try again." `review` steht nicht in `OPEN`, die Seite fragt daher auch nicht von selbst nach. Der Nutzer sieht weiter eine prüfbare Seite zu einem beendeten Auftrag. Der zweite Klick löst es bei `stale` auf. Hat ein anderer Tab den Auftrag schon auf `approved` gesetzt, hilft auch der zweite Klick nicht: Er bekommt wieder 409 ohne `reason`.

`decide()` macht es richtig und lädt bei jeder 409 neu (`:752`). Der Test `testADecisionOnAJobThatEndedMeanwhileIs409` prüft nur die Antwort, nicht ihre Wirkung.

**Vorschlag:** In `requestCopy` nach `download_blocked` jede 409 wie `original_changed` behandeln, also `void poll()`. Keine neuen Texte nötig.

### WR-05: Verspätete Übergänge schreiben doch ins Protokoll

**Datei:** `php/lib/Service/JobService.php:401`, `php/lib/Controller/QueueController.php:257-258`, `php/lib/Service/JobService.php:387-389`

**Ablauf:** `confirmSignature` schreibt `signature_confirmed` vor dem bedingten Wechsel und außerhalb der Transaktion. Kommt der Wechsel zu spät, steht im Protokoll eines beendeten Auftrags eine Bestätigung, die nichts bewirkt hat. Nach der eigenen Beschreibung ist dieses Ereignis die einzige Quelle für die Zustimmung. Dasselbe gilt in `ackReview` für `macros_removed`, `external_links_removed`, `owner_protection_dropped` und die Hinweise. In `toConfirm` ist es umgekehrt: `signature_notice` kommt erst nach dem Commit und fehlt, wenn der Prozess dazwischen stirbt.

**Zum SUMMARY:** Der Satz "Wer zu spät kommt, ändert, protokolliert und meldet nichts" stimmt so nicht. `JobServiceTest::testAnEndedJobStaysEndedAndIsStillPurged` schreibt die Ausnahme für `signature_confirmed` sogar fest.

**Vorschlag:** `finish()` um eine Liste zusätzlicher Ereignisse erweitern und sie in derselben Transaktion nach erfolgreichem `updateFrom` schreiben. Damit ist `signature_confirmed` auch sichtbar, bevor der Container den Auftrag wieder holt. Danach die Ausnahme im Test streichen.

### WR-06: Die entscheidende Sperre ist in der CI ungeschützt, und zwei weitere Mutanten überleben

**Datei:** `.github/workflows/php.yml`, `php/tests/Unit/NotificationRaceTest.php`, `php/tests/Unit/JobServiceTest.php:749-812`

Die Mutanten sind aus dem Lesen der Tests abgeleitet, nicht ausgeführt. Nur der erste ist im SUMMARY gemessen.

| Mutant | Warum er überlebt |
|---|---|
| `hold()` nur noch `return $this->find($id)` | `php.yml` testet nur SQLite, dort 0 rot laut Positivkontrolle. Auf MariaDB und PostgreSQL ist der Fehler von Lauf 51801034504 dann zurück |
| `expect()` liefert `Status::openValues()` statt `[$from->value]` | Alle neuen Fälle prüfen nur "spät nach beendet". Kein Fall prüft offen nach offen, etwa ein zweites `toApproved`, das einen Auftrag in `applying` zurück auf `approved` setzt |
| `finish()` ohne `RetriedTransaction` | Kein Test lässt den Protokolleintrag oder die Freigabe nach dem Statuswechsel scheitern. Die Zusage "zusammen oder gar nicht" ist unbelegt |

**Vorschlag:**
- Einen Auftrag mit MariaDB und PostgreSQL in `php.yml`, mindestens für `NotificationRaceTest`. Als billige Zwischenlösung einen Test, der belegt, dass `hold()` zuerst ein UPDATE absetzt.
- Die Fälle offen nach offen ergänzen: `toApproved` nach `applying`, `toReview` nach `confirm`, `confirmSignature` nach `analyzing`.
- Einen Fall mit scheiterndem Protokolleintrag: Status und Reservierung müssen unverändert bleiben.

**Zur angepassten Erwartung auf PostgreSQL:** Sie verdeckt keinen Fehler. In den zwei Fällen trifft das bedingte UPDATE des Zweiten auf einen schon gespeicherten Endzustand, er hat danach nichts zu melden. Endzustand, Aufgabe, Meldungen und die Zahl der Ereignisse werden weiter streng geprüft.

## Hinweise

### IN-01: `progress()` schreibt als letzte Stelle ohne Bedingung in die Auftragszeile

**Datei:** `php/lib/Controller/QueueController.php:143-151`
Endet der Auftrag zwischen `extendLease` und `update`, setzt das UPDATE `lease_until` wieder in die Zukunft, denn `extendLease` hat das Feld am Objekt geändert. Status und Löschaufgabe bleiben, aber die Löschung wartet bis zu 120 oder 300 Sekunden. Nach `review` wartet entsprechend die nächste Aufgabe. **Vorschlag:** `updateFrom($job, ['analyzing', 'applying'])` nutzen und bei `false` 409 antworten.

### IN-02: Der bedingte Wechsel prüft den Zustand, nicht die Reservierung

**Datei:** `php/lib/Db/JobMapper.php:97-110`, `php/lib/Service/JobService.php:558-567`
Liest der Listener den Auftrag als `queued` und holt der Container ihn direkt danach, gibt `finish()` nichts frei, weil das Objekt keine Kennung trägt. Zeile und Arbeitsplatz bleiben bis zum Ablauf belegt, bis dahin wartet jeder andere Auftrag und die Löschung. Heilt sich selbst. **Vorschlag:** in der Transaktion die gespeicherte Kennung lesen und freigeben.

### IN-03: Verschachtelung mit einer äußeren Transaktion (Vermutung)

**Datei:** `php/lib/Db/RetriedTransaction.php:46-61`, `php/lib/Service/NotificationSender.php:93-110`
Läuft das Dateiereignis in einer fremden Transaktion, wird aus dem inneren Rollback ohne Savepoints ein erzwungener Rollback der äußeren. Eine gescheiterte Meldung könnte dann die Dateiaktion des Nutzers kippen, was der Listener ausschließen will. Auch hielte `hold()` die Zeile bis zum äußeren Commit. Ich habe keinen Aufrufer gefunden, der das tut; ohne Serverquelltext ist es nicht belegt. **Vorschlag:** einmal gegen den Server prüfen und die Annahme "nie verschachtelt" im Kommentar von `RetriedTransaction` festhalten.

### IN-04: Eine richtige Meldung kann verloren gehen, ohne dass sie nachgeholt wird

**Datei:** `php/lib/Service/JobService.php:572-579`, `php/lib/Service/NotificationSender.php:52-68`
Stirbt der Prozess zwischen Commit und Meldung, bleibt sie aus, und eine ältere bleibt stehen. Nach drei Sperrversuchen fällt sie ebenfalls weg. Auf MariaDB kann das mit der Voreinstellung von 50 Sekunden je Versuch im schlechtesten Fall rund fünf Minuten dauern (drei Versuche für das Senden, drei für das Entfernen), und das Speichern des Nutzers wartet so lange. Praktisch unwahrscheinlich, weil die Sperre nur kurz gehalten wird. Als "Höflichkeit" ist das vertretbar, sollte aber bei den Restrisiken stehen.

### IN-05: Zusicherungen in der Lücke werden verschluckt

**Datei:** `php/tests/Unit/NotificationRaceTest.php:99-104`
Die Zusicherung "the rival did not start" läuft innerhalb von `notify()`. Dessen `catch (\Throwable)` fängt auch Fehlschläge von PHPUnit. Im Fall "Datei gelöscht" ist die erwartete Liste ohnehin leer, dort fiele es nicht auf. **Vorschlag:** das Ergebnis in einer Variablen merken und nach dem Übergang prüfen.

### IN-06: Kommentare, die nicht stimmen

- `php/lib/Db/JobMapper.php:23-27`: "There is no row lock" gilt seit `hold()` nur noch für das Holen von Aufgaben.
- `php/tests/Unit/JobServiceTest.php`, `testAChangeEndsAJobThatReachedReviewMeanwhile`: Laut Kommentar las die Rückmeldung den Auftrag, tatsächlich ist es der Listener.
- `ci/playwright/notification.spec.ts:121-125`: "a second or an outdated entry stays for good and fails here" stimmt nur, wenn der zweite Eintrag vor der ersten passenden Abfrage da ist. `expect.poll` endet beim ersten Treffer, und die Schleife danach prüft denselben Stand. Für den Auftrag `stale` liegt ein ganzer Kopierschritt dazwischen, für den letzten nicht.

### IN-07: `declineSignature` ist weiter gefasst als sein Gegenstück

**Datei:** `php/lib/Service/JobService.php:413-417`
Bestätigen verlangt den gespeicherten Zustand `confirm`, Ablehnen läuft über `toCancelled` und akzeptiert jeden offenen. Zwei Tabs gleichzeitig: Die Bestätigung ist gespeichert, die verspätete Ablehnung bricht den laufenden Auftrag trotzdem ab. Unschädlich, aber ungleich. **Vorschlag:** `toCancelled` die erlaubten Zustände mitgeben.

## Antworten auf die Prüffragen

1. **Wieder öffnen oder Löschaufgabe verlieren:** nein. Alle Schreibstellen des Status sind bedingt: `finish()` über `updateFrom`, dazu `claimJob` und `giveUp` mit eigener Bedingung. Migrationen schreiben keinen Status. Ohne Bedingung schreiben nur `toPurged` (Aufgabe eines beendeten Auftrags, richtig) und `progress` (IN-01). **Arbeitsdateien liegen lassen:** ja, bei Aufträgen, die nie enden (WR-02, WR-03).
2. **Meldung verloren:** ja, in den Fällen aus IN-04. **Endlosschleife:** nein, `RetriedTransaction` endet nach drei Versuchen.
3. **Transaktion:** Das UPDATE steht vor dem Lesen. Damit ist der Stand auch unter REPEATABLE READ frisch, solange keine äußere Transaktion vorher gelesen hat. Beide Transaktionen sperren zuerst die Auftragszeile, und das Holen von Aufgaben läuft in Einzelanweisungen, also entsteht kein Kreis. Der Push läuft nach dem Commit. Offen bleibt die Verschachtelung (IN-03).
4. **409 im Backend:** Es hört sofort auf und wiederholt nicht, die Löschaufgabe räumt auf. Ausnahme ist CR-01. Auch eine 500 wegen einer Sperre gilt als Ablehnung, dann läuft die Reservierung ab und die Aufgabe beginnt von vorn, höchstens dreimal. **Oberfläche:** Signaturfrage richtig, Kopie anfordern nicht (WR-04).
5. **Restrisiko Kopie:** neu durch 04-40, mittel, mit wenigen Zeilen behebbar (WR-01).
6. **Tests:** Der Endzustand ist streng geprüft, die Anpassung für PostgreSQL ist richtig. Lücken in WR-06 und IN-05.
7. **Qualität:** Aufbau und Benennung sind klar, die Aufteilung in Statuswechsel und Meldung ist gerechtfertigt. Nichts Unnötiges gefunden. Kommentare in IN-06.

## Empfohlene Reihenfolge

1. In 04-40 oder direkt danach: WR-01, WR-04, WR-05 und die Tests aus WR-06.
2. Als eigener Schritt vor dem Release: CR-01, WR-02 und WR-03.

---

_Reviewer: Claude (gsd-code-reviewer)_
_Tiefe: deep_
