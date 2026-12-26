---
phase: 04-testsatz-leck-zoo-und-eval-harness
plan: 44
reviewed: 2026-12-26T19:15:00Z
depth: deep
diff: 19bcc6c..518aa7a (php)
files_reviewed: 17
files_reviewed_list:
  - php/lib/BackgroundJob/CleanupJob.php
  - php/lib/BackgroundJob/PublishJob.php
  - php/lib/Controller/QueueController.php
  - php/lib/Db/JobMapper.php
  - php/lib/Service/ExAppService.php
  - php/lib/Service/JobService.php
  - php/lib/Service/OverwriteGuard.php
  - php/lib/Service/PublishService.php
  - php/tests/Unit/CleanupJobTest.php
  - php/tests/Unit/ExAppServiceTest.php
  - php/tests/Unit/JobServiceFactory.php
  - php/tests/Unit/OverwriteGuardTest.php
  - php/tests/Unit/PublishServiceTest.php
  - php/tests/Unit/PublishWithdrawalTest.php
  - php/tests/Unit/QueueControllerTest.php
  - php/tests/Unit/QueueMapperTest.php
  - php/tests/Unit/RealFiles.php
findings:
  critical: 0
  warning: 6
  info: 6
  total: 12
  necessity: 0
status: issues_found
---

# Plan 04-44: Code-Review

**Urteil:** Der Kern trägt. Der `OverwriteGuard` schützt eine vorhandene Datei unter der Sperre des Servers, das Einreihen steht in der Transaktion, und `PublishJob`, Wiedereinreihen und Frist schließen sich über die Datenbankzeile aus. Kein kritischer Fund: Ich habe keinen Ablauf gefunden, der eine Nutzerdatei überschreibt oder löscht. Sechs Warnungen: Fünf brechen "kommt genau einmal an oder endet sichtbar" bei Störungen, die der Plan nur für das Backend und für Dateisperren behandelt, eine betrifft den Namen der Kopie.

**Grundlage:** Nur gelesen, keine Testläufe, kein Docker, kein PHP auf diesem Rechner. Serververhalten aus `nextcloud/server`, Zweige stable33, stable34 und stable35. Für WR-05 zusätzlich die öffentlichen Quellen von `nextcloud/HaRP` und `nextcloud/app_api` (Zweig main). "Belegt" heißt: im Quelltext Schritt für Schritt nachgelesen, nicht gemessen.

**Schweregrad:** wie in 04-43-REVIEW.md. Kritisch wäre ein Verlust oder Leck von Nutzerdaten. Eine verlorene Freigabe mit möglicher neuer Analyse ist eine Warnung.

## Übersicht

| Fund | Kurz | Neu durch 04-44? |
|---|---|---|
| WR-01 | Original kurz nicht erreichbar: Auftrag endet still als "Datei gelöscht" | nein, aber vom Ziel des Plans erfasst |
| WR-02 | Kurzer Speicherfehler beendet den Auftrag endgültig | nein, Dateisperren werden seit 04-44 anders behandelt |
| WR-03 | Kontingent oder Platte voll: abgeschnittene PDF bleibt liegen, Meldung falsch | nein |
| WR-04 | Sperrfehler nach dem Schreiben: Kopie liegt da, Auftrag gescheitert (34, 35) | **ja** |
| WR-05 | 4xx eines Vermittlers gilt als Absage des Backends | Rest von T-04-147 |
| WR-06 | Zweite Kopie von "Akte (3).pdf" heißt "Akte (4)_geschwärzt.pdf" | nein |
| IN-01 bis IN-06 | Wettlauf beim Zurückziehen, Protokolltext, Verschieben nach Absturz, 45 Tage, Dauer, Tests | teils |

## Warnungen

### WR-01: Ist das Original kurz nicht erreichbar, endet der Auftrag still als "Die Datei wurde gelöscht"

**Datei:** `php/lib/Service/PublishService.php:166` bis `:169` und `:132` bis `:135`, `php/lib/Service/FileAccess.php:216`

**Status:** belegt

**Ablauf:**

1. Das Original liegt auf externem Speicher. Die Freigabe ist erteilt, der Auftrag steht auf verified.
2. Das NAS ist kurz weg, wenn cron den `PublishJob` startet. Der Server setzt dann `FailedStorage` ein (`ConfigAdapter::getAvailableStorages`, in allen drei Zweigen). Deren `FailedCache` kennt keine Datei-ID.
3. `Root::getByIdInPath` liefert deshalb eine leere Liste. Ist der Pfad im Zwischenspeicher, wirft der Server `StorageNotAvailableException`. `FileAccess::resolve` macht aus beidem `null`.
4. `attempt` gibt `OriginalDeleted` zurück, `place` ruft `toCancelled` auf.

Dasselbe passiert bei einem Datenbankfehler in der Suche und wenn eine Freigabe oder ein Recht im Team-Ordner entzogen wurde.

**Folge:** Die freigegebene Prüfung ist weg, der Löschauftrag folgt. Der Nutzer bekommt keine Meldung, weil Abbrüche bewusst still sind. Karte und Protokoll behaupten, die Datei sei gelöscht, obwohl sie lebt. Das ist weder "kommt an" noch "endet sichtbar". `CleanupJob::endWithoutOriginal` macht es im selben Plan richtig: Dort endet ohne vollständige Antwort des Dateiverzeichnisses nichts.

**Vorschlag:** `null` nicht als Beweis nehmen, sondern das Dateiverzeichnis fragen:

```php
if ($original === null) {
	// Out of reach is not deleted.
	return $this->files->gone([$job->getFileId()]) !== [] ? [Reason::OriginalDeleted, null, false] : null;
}
```

`gone()` darf dabei werfen, der Fehler gehört in den Weg "später erneut" (WR-02). Bleibt das Original unerreichbar, endet der Auftrag nach drei weiteren Versuchen mit Meldung.

**Testfall:** Mit echten Dateien einen Speicher einhängen, der `StorageNotAvailableException` wirft, dann `publish`: Auftrag bleibt verified, keine Kopie, nichts als erledigt markiert. Danach Speicher wieder da: published. Gegenprobe: Zeile im Dateiverzeichnis fehlt, dann cancelled. `testADeletedOriginalCancelsTheJob` muss dafür das Verzeichnis mit leeren.

### WR-02: Ein kurzer Speicherfehler beendet den Auftrag endgültig

**Datei:** `php/lib/Service/PublishService.php:192`, `:89` bis `:91`, `php/lib/BackgroundJob/PublishJob.php:56` bis `:60`

**Status:** belegt

**Ablauf:** Nur `LockedException` und `NotPermittedException` werden gefangen. Alles andere landet in `failQuietly` und endet als `check_error`:

- Der externe Speicher fällt zwischen dem Finden des Originals und dem Schreiben aus: `StorageNotAvailableException`.
- Der Objektspeicher nimmt den Upload kurz nicht an: `ObjectStoreStorage::writeStream` wirft beim Schließen `GenericFileException`.
- Der Temp-Ordner des Webservers ist voll und die Kopie größer als 8 MB: `fwrite` schreibt zu wenig, `copyHashed` liefert `null`, Ergebnis `check_error`.
- Der Ordner wird zwischen Auflösen und Schreiben umbenannt: Der Server öffnet das Ziel nicht, Ergebnis `target_not_writable`.

**Folge:** Eine Störung von Sekunden kostet die Freigabe, während ein Ausfall des Backends seit diesem Plan Stunden überlebt. Die Karte sagt "Die Analyse ist fehlgeschlagen", das stimmt nicht.

**Vorschlag:** In `attempt` auch `StorageNotAvailableException` und `GenericFileException` als "später erneut" werten und beim vollen Temp-Ordner ebenso zurückkehren. Einfacher und vollständiger: `PublishJob` lässt den Auftrag bei jeder unerwarteten Ausnahme auf verified stehen, solange `attempts` unter `MAX_ATTEMPTS` liegt. Die Obergrenze beendet ihn dann sichtbar. Nach dem Ordnerwechsel genügt ein Vergleich des Pfads: Hat das Original einen anderen Pfad als vorher, später erneut.

Wichtig dabei: Wirft `toPublished`, zieht `withdraw` die Kopie weiter zurück. Der nächste Versuch schreibt dann neu, das bleibt richtig.

**Testfall:** `newFile` wirft `StorageNotAvailableException` und `GenericFileException`, je einmal mit `attempts` 0 und 3: verified beziehungsweise failed. Ein Datenstrom, der beim Schreiben in den Puffer zu wenig annimmt: verified.

### WR-03: Bei vollem Kontingent oder voller Platte bleibt eine abgeschnittene PDF liegen, die Meldung nennt den falschen Grund

**Datei:** `php/lib/Service/PublishService.php:217` bis `:219`

**Status:** belegt für stable33. Für stable34 und stable35 im Server belegt, die Rückgabe von `stream_copy_to_stream` bei zu kurzem Schreiben kenne ich, habe sie hier aber nicht gemessen.

**Ablauf:**

1. Der Nutzer hat noch 1 MB frei, die Kopie braucht 5 MB. Der Kontingent-Wrapper lässt das Öffnen zu (er lehnt nur bei genau 0 ab) und schneidet das Schreiben ab.
2. `View::file_put_contents` nimmt die Datei trotzdem ins Verzeichnis auf (`writeUpdate`) und liefert `false`. Es löscht nichts.
3. `Folder::newFile` wirft `NotPermittedException`. Der Wächter hat nicht gegriffen, also `target_not_writable`.

Auf einer vollen Platte ist der Ablauf gleich.

**Folge:** Im Ordner liegt "Bescheid_geschwärzt.pdf" mit richtigem Namen und unvollständigem Inhalt. Die Karte sagt "Im Ordner des Originals fehlt das Schreibrecht", das ist falsch. T-04-153 deckt das nicht ab: Dort geht es um einen Absturz. Hier läuft der Prozess weiter und weiß, dass er die Datei selbst angelegt hat. Jede neue Analyse kann eine weitere kaputte Datei hinterlassen. Es ist kein Leck, die Bytes stammen aus der geschwärzten Kopie.

**Vorschlag:**

1. Vor dem Schreiben `$folder->getFreeSpace()` prüfen, wenn der Wert bekannt (nicht negativ) ist. Das fängt den Normalfall ohne Rest ab.
2. Scheitert das Schreiben, nachdem der Wächter `create` und `write` für genau diesen Pfad gehört hat, stammt die Datei aus diesem Aufruf. Dann die Datei unter diesem Namen löschen, wenn ihr Inhalt ein echter Anfang des Puffers ist. Sonst liegen lassen und ins Protokoll schreiben.
3. Nach einem erfolgreichen Schreiben die Größe der neuen Datei mit `$size` vergleichen, bevor der Auftrag published wird.

**Testfall:** Echter Nutzer mit Kontingent knapp unter der Größe der Kopie: failed, im Ordner nur das Original. Gegenprobe: Ein Horcher legt in der Lücke eine Nutzerdatei an und das Kontingent ist knapp, die Nutzerdatei bleibt.

### WR-04: Ein Sperrfehler nach dem Schreiben macht aus einer fertigen Kopie einen gescheiterten Auftrag

**Datei:** `php/lib/Service/PublishService.php:122` bis `:124`, `:192`, `:205`

**Status:** belegt

**Ablauf (stable34 und stable35, erster Versuch, `attempts` 0):**

1. `View::file_put_contents` schreibt die Kopie vollständig, schließt Ziel und Puffer und nimmt die Datei ins Verzeichnis auf.
2. Danach stuft der Server die Sperre von exklusiv auf geteilt zurück. Fehlt der Schlüssel inzwischen (Redis neu gestartet oder Eintrag verdrängt), wirft `MemcacheLockingProvider::changeLock` eine `LockedException`. Bei Sperren in der Datenbank passiert das ebenso, wenn die Zeile fehlt. Auch ein fremder Horcher auf `postWrite` oder `postCreate` kann sie werfen, `newFile` reicht sie durch.
3. `attempt` fängt sie und gibt `null` zurück. Laut Kommentar heißt das "nichts wurde geschrieben", hier stimmt das nicht.
4. `place` ruft `startOver()` auf und versucht es sofort noch einmal. Weil `attempts` 0 ist, wird die fertige Kopie nicht gesucht. `rewind($temp)` trifft auf den geschlossenen Puffer: `TypeError`.
5. `PublishJob` beendet den Auftrag als `check_error`.

**Folge:** Die vollständige Kopie liegt da, der Auftrag sagt gescheitert, die Meldung "Eine Analyse ist fehlgeschlagen" geht raus. Auf Nextcloud 33 fehlt `ISetupManager`, dort bleibt der Auftrag verified und der nächste Versuch übernimmt die Kopie richtig. Der Neuaufbau macht den Fall auf 34 und 35 also schlechter.

**Vorschlag:** `startOver` nur, wenn der Beleg gefehlt hat (`hears` war falsch), nicht nach einer Sperre. Kleinste Fassung:

```php
if ($outcome === null && is_resource($temp) && $this->guard->startOver()) {
```

Dann übernimmt der nächste Lauf die Kopie, weil `CleanupJob` `attempts` vorher erhöht.

**Testfall:** Mit echten Dateien wirft ein Horcher über `IRootFolder::listen('\OC\Files', 'postCreate')` eine `LockedException`: verified, eine Kopie. Danach `crashed` und `publish`: published mit derselben Datei-ID, weiter genau eine Kopie. `testALockedFileKeepsTheJob` deckt nur die Sperre vor dem Schreiben ab.

### WR-05: Ein 4xx vom Vermittler vor dem Backend gilt als Absage des Backends

**Datei:** `php/lib/Service/ExAppService.php:249` bis `:253`, `php/lib/Service/PublishService.php:77` bis `:80`

**Status:** Antwort 404 im Quelltext von HaRP belegt. Wie verbreitet die betroffene Einrichtung ist, habe ich nicht geprüft.

**Ablauf:**

1. Der Admin startet den Backend-Container neu, etwa für ein Update. Die Verbindung läuft über HaRP, und der Container ist dort mit seinem Namen statt mit einer IP eingetragen.
2. Der Name lässt sich nicht auflösen, solange der Container steht. HaRP antwortet dann mit `404 Not Found` (`haproxy_agent.py`, Zweig "Cannot resolve"), nicht mit 503. Bei einer eingetragenen IP kommt 503, dort ist alles richtig.
3. `output` wertet jedes 4xx als "Backend lehnt ab": `false`, `failed`, `backend_unavailable`.

Auch 408 und 429 eines Vermittlers sind vorübergehend und beenden den Auftrag heute.

**Folge:** Das Ziel "Ein kurzer Ausfall des Backends beendet den Auftrag nicht mehr" (T-04-147) gilt in dieser Einrichtung nicht. Der Auftrag endet immerhin sichtbar.

**Vorschlag:** Auch 4xx wiederholen. Die Obergrenze von drei weiteren Versuchen beendet den Auftrag ohnehin, der Preis sind einige Stunden bis zur Meldung bei einem wirklich verlorenen Ergebnis. Wer das Ende bei echtem 404 sofort will, muss die Antwort des Backends erkennen: Es liefert JSON, HaRP `text/plain`. Ein eigener Kopf in der Antwort des Backends wäre eindeutiger.

**Testfall:** 404 mit `text/plain`, 408 und 429: verified. 404 des Backends in seiner echten Form: Ende wie entschieden.

### WR-06: Die zweite Kopie von "Akte (3).pdf" heißt "Akte (4)_geschwärzt.pdf"

**Datei:** `php/lib/Service/PublishService.php:204`

**Status:** belegt, `Folder::getNonExistingName` ist in stable33 bis stable35 gleich

**Ablauf:**

1. Im Ordner liegen "Akte (3).pdf" und "Akte (4).pdf", zwei verschiedene Dokumente. Solche Namen vergibt jeder Browser beim Herunterladen.
2. Der Nutzer schwärzt "Akte (3).pdf", danach mit anderen Entscheidungen noch einmal.
3. Der Name "Akte (3)_geschwärzt.pdf" ist vergeben. Der Server erhöht die letzte Zahl in Klammern, egal wo sie im Namen steht: "Akte (4)_geschwärzt.pdf".

Dasselbe passiert, wenn der Wächter eingreift und einen neuen Namen verlangt.

**Folge:** Die geschwärzte Fassung von Dokument 3 sieht aus wie die von Dokument 4. Wer sie herausgibt, gibt den falschen Inhalt heraus. Bei einer App für Behörden ist das ein echtes Risiko. Es bestand schon vor diesem Plan.

**Vorschlag:** Den Zähler selbst bilden, immer hinter dem Zusatz: "Akte (3)_geschwärzt (2).pdf". Dafür in `write` bei vergebenem Namen `nodeExists` mit steigender Zahl fragen. `findAgain` muss dieselbe Regel benutzen, sonst findet es eine nicht erfasste Kopie nicht mehr.

**Testfall:** Original "Akte (3).pdf", dazu eine vorhandene "Akte (3)_redacted.pdf": Die Kopie heißt "Akte (3)_redacted (2).pdf". Dazu der Fall "nicht erfasste Kopie" mit diesem Namen.

## Hinweise

### IN-01: Zurückziehen und Übernahme können sich überholen

**Datei:** `php/lib/Service/PublishService.php:263` bis `:283`, `:236` bis `:241`

**Ablauf (Reihenfolge belegt, Eintreten vermutet):** Auftrag 1 schreibt Datei F und endet danach. `withdraw` fragt `isOutput`, die Antwort ist nein, und hasht F. In dieser Zeit übernimmt Auftrag 2 (ab dem zweiten Versuch, gleiche Bytes, gleicher Ordner) F und wird published. Auftrag 1 löscht F.

**Folge:** Auftrag 2 meldet "Kopie erstellt", die Kopie liegt im Papierkorb. Der Satz im SUMMARY "Gelöscht wird sie nicht" gilt für diese Reihenfolge nicht. Ob zwei Aufträge überhaupt gleiche Bytes liefern, habe ich nicht geprüft.

**Vorschlag:** `isOutput` direkt vor `delete()` noch einmal fragen, das verkleinert das Fenster von der Dauer des Hashens auf Millisekunden. **Testfall:** Beim Lesen der Kopie in `withdraw` trägt ein Horcher die Datei bei einem anderen Auftrag ein: Sie bleibt.

### IN-02: Das Protokoll sagt "kept, it was changed", auch wenn die Kopie weg ist

**Datei:** `php/lib/Service/PublishService.php:273` bis `:275`, `:292`

Löscht der Nutzer die Kopie selbst, bevor die App sie zurückzieht, liefert `resolve` `null`. Dasselbe gilt für jeden Fehler in der Suche. Das Protokoll behauptet dann, die Kopie sei geblieben und geändert worden. Umbenannt oder verschoben heißt ebenfalls "changed". Das widerspricht dem Ziel "das Protokoll behauptet nur, was stimmt". Den Text gab es schon vorher.

**Vorschlag:** neutral formulieren, etwa "copy of an ended job not touched, it is not as this app left it". **Testfall:** Der Nutzer löscht die Kopie in `afterwards`, die Zeile enthält weder "kept" noch "deleted".

### IN-03: Nach einem Absturz sind zwei Kopien oder ein Ende trotz Kopie noch möglich

**Datei:** `php/lib/Service/PublishService.php:179` bis `:189`, `php/lib/BackgroundJob/CleanupJob.php:137` bis `:140`

- Der Prozess stirbt nach dem Schreiben. In der Stunde bis zum neuen Versuch verschiebt der Nutzer das Original in einen anderen Ordner. Gesucht wird nur neben dem Original, also entsteht dort eine zweite Kopie, die erste kennt kein Auftrag. Das Ziel "höchstens eine vollständige Kopie, auch wenn der Prozess nach dem Schreiben stirbt" gilt dann nicht.
- Stirbt auch der letzte Lauf erst nach dem Schreiben, endet der Auftrag als `repeatedly_stuck`, obwohl die Kopie daliegt.

Beides braucht einen Absturz in einem kleinen Fenster. **Vorschlag:** als Restrisiko ins SUMMARY oder vor dem Schreiben den vorgesehenen Ordner und Namen im Auftrag merken. **Testfall:** `crashed`, Original verschieben, `publish`, Zahl der Kopien in beiden Ordnern festhalten.

### IN-04: Die Aussage zur Aufbewahrung im Container stimmt nicht mehr

**Datei:** `php/lib/Db/JobMapper.php:52` bis `:57`, `backend/src/pii_redaction_backend/runner/runner.py:98`

Der Kommentar sagt, der Container behalte seine Dateien länger als die längste Kette von Änderungen. Der Container rechnet mit 45 Tagen und drei Abschnitten zu 14 Tagen. Seit diesem Plan kommen auf verified bis zu drei neue Abschnitte und der Start der Kopie dazu, alle ohne Kontakt zum Container. Rechnerisch sind das über 56 Tage.

Das braucht einen cron, der nur alle zwei Wochen läuft. Die Folge wäre ein sichtbares Ende (404 beim Abholen). **Vorschlag:** Kommentar auf beiden Seiten berichtigen, kein Umbau.

### IN-05: Sieben bis acht statt vier Stunden, der Owner weiß es noch nicht

**Datei:** `php/lib/BackgroundJob/CleanupJob.php:53`, `04-44-SUMMARY.md` (Restrisiken, erster Punkt)

Die Rechnung im SUMMARY stimmt: Der Start der Kopie erneuert `updated_at`, deshalb greift erst jeder zweite stündliche Durchgang. Dem Owner wurden bei E4 etwa vier Stunden genannt. Er sollte die neue Zahl bestätigen. Wer näher an vier Stunden will, setzt `IDLE_COPY_SECONDS` auf 1800.

Dazu passt der Text nicht genau: Die Karte sagt "Die Analyse kam nicht voran", gescheitert ist aber das Ablegen der Kopie. Das ist laut E4 so entschieden.

### IN-06: Lücken in den Tests

- Kein Fall mit Kontingent, vollem Speicher oder nicht erreichbarem Speicher. `testARefusedWriteFailsTheJobAsNotWritable` läuft gegen eine Attrappe, die keine Datei zurücklässt, und verdeckt so WR-03.
- Kein Fall mit einem Fehler nach dem Schließen des Puffers (WR-04).
- `testARefusalOfTheContainerFailsTheJob` schreibt 404 als endgültig fest (WR-05).
- `RealFiles` prüft nur lokalen Speicher und den eigenen Ordner. Eine empfangene Freigabe und ein Team-Ordner fehlen. Gelesen sollte der Wächter dort tragen, weil Original und Kopie unter derselben Wurzel des Nutzers liegen. Je ein Fall in 04-45 wäre billig.
- Kein Fall mit Freigabe ohne Löschrecht: Die Kopie lässt sich dann nicht zurückziehen. Gelesen steht im Protokoll richtig "not deleted".

## Bewertung der neun Abweichungen

| Nr. | Abweichung | Urteil |
|---|---|---|
| 1 | `startCopy` statt `updateFrom` | Berechtigt. Ein Setter mit altem Wert merkt keine Änderung, `expires_at` bliebe stehen. |
| 2 | Abbruch der Übertragung ist ein Ausfall | Berechtigt. Nur zu kurze Antworten fallen darunter, und die Obergrenze beendet auch ein dauerhaft kurzes Backend. |
| 3 | Alles außer 200 und 4xx gilt als Ausfall | Berechtigt, geht aber nicht weit genug (WR-05). |
| 4 | Dateisperre beendet den Auftrag nicht | In der Sache berechtigt. Die Umsetzung vermischt "gesperrt" mit "kein Beleg" (WR-04). |
| 5 | Nachsehen über den Namen statt über die ID | Berechtigt. Ein abgebrochenes Löschen lässt den Eintrag stehen. Liegt unter dem Namen schon eine andere Datei, sagt das Protokoll vorsichtig "not deleted". |
| 6 | Zweiter Name bei der Übernahme | Berechtigt, hängt aber an der Namensregel des Servers (WR-06). |
| 7 | Leeres Gerüst im roten Commit | Berechtigt, so liegt Rot an der Zusicherung. |
| 8 | Gemeinsame Testhelfer, `JobServiceTest` unverändert | Berechtigt. Die Fälle stehen in den Tests mit echten Dateien. |
| 9 | STATE, ROADMAP und andere unverändert | Berechtigt, entspricht der Arbeitsteilung. |

## Geprüft und in Ordnung

| Frage | Ergebnis (gelesen) |
|---|---|
| Überschreiben | Existenz, Signale und Schreiben stehen in allen drei Zweigen unter einer Sperre. `read`, `create` und `write` hängen an derselben Bedingung `shouldEmitHooks`. Ein Upload über WebDAV hält eine geteilte Sperre, dann scheitert unser Wechsel auf exklusiv und der Auftrag wartet. |
| Fremde Signale auf dem Zielpfad | Legt ein Horcher vorher die Datei an, ist `created` schon verbraucht, das eigene Schreiben wird gestoppt. |
| Nextcloud 33 ohne `ISetupManager` | Der Server setzt beim Bau der Klasse den Vorgabewert `null` ein, die Klasse lässt sich also bauen. |
| `startCopy` auf MariaDB | Nextcloud setzt `FOUND_ROWS` in allen drei Zweigen. Das UPDATE zählt den Treffer auch ohne geänderten Wert. Der Rat aus 04-43-REVIEW, die Zahl nicht auszuwerten, war damit unnötig. |
| Isolation | READ COMMITTED für alle Verbindungen. `hold` ist die erste Anweisung, danach wird frisch gelesen. Sperrreihenfolge überall erst `pii_jobs`, dann `jobs`, kein Kreis gefunden. |
| Zwei `PublishJob` für denselben Auftrag | Möglich im Fenster vor `startCopy`. Nur einer wird published, der andere zieht nur seine eigene Datei zurück oder lässt die übernommene liegen. |
| Absturz vor `startCopy`, während des Abholens, vor dem Schreiben | Wird nach einer Stunde neu eingereiht. |
| Ende des Commits unklar | Schlägt die Verbindung beim Commit fehl, scheitert auch `isOutput`, die Kopie bleibt liegen. |
| Einreihen bei `ack(verified)` | Zustand, Protokoll und Zeile stehen in einer Transaktion derselben Verbindung. |
| Fortschritt | Bedingt gespeichert, ohne Änderung nur die Frage nach dem Zustand. |

## Nicht geprüft

- Kein Fund ist am laufenden Server gemessen, auch nicht die Läufe und 39 Mutanten aus dem SUMMARY. Diese Zahlen sind Angaben des Ausführers.
- Serverseitige Verschlüsselung: Größe und Übernahme sollten im Normalfall stimmen, der Server rechnet mit der Klartextgröße. **Vermutung:** Stirbt der Prozess, bevor der Server die Datei erfasst, trägt ein späteres Erfassen die verschlüsselte Größe ein, und die Kopie wird nicht wiedererkannt. Dann entsteht eine zweite.
- Team-Ordner mit Rechtelisten, Virenscanner und Workflow-Apps, die eine neue Datei sofort verschieben oder löschen
- Verhalten von AppAPI ohne HaRP
- Ob zwei Aufträge auf demselben Original gleiche Bytes ergeben (IN-01)
- Oberfläche nur so weit, wie sie Meldungen zu den Endzuständen zeigt

## Reihenfolge für die Nacharbeit

1. WR-04 (eine Zeile, Rückschritt durch diesen Plan)
2. WR-01 und WR-02 zusammen, sie brauchen denselben Weg "später erneut"
3. WR-03
4. WR-05 und WR-06 nach kurzer Entscheidung des Owners: 4xx wiederholen? Zähler hinter den Zusatz?

---

_Reviewer: Claude (gsd-code-reviewer)_
_Tiefe: deep_
