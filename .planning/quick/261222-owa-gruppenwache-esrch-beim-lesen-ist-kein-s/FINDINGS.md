# Befunde: die Gruppenwache wertet ein fertiges Kind als Sichtverlust (Quick 261222-owa)

Stand 22.12.2026, Zweig `worktree-agent-a929adae4de552bb2` auf dem lokalen main `c984c21`.
Nichts gepusht. Docker lief hier nicht, WSL wurde nicht benutzt.

## 1. Die drei roten Läufe, aus den Protokollen gelesen

Je einmal geholt mit `gh run view <id> --log-failed` in eine Datei, dann darin gelesen.

| Lauf | Datum, Architektur | Kern | Roter Test | Was dort stand |
|---|---|---|---|---|
| 50503541045 | 19.12., arm64 | 7.0.0-1020-azure | `test_l_02_19_after_every_famil...` (Sonde `tests/probes/raw_socket.py`, Profil `precheck`) | Traceback endet in `workers/child.py:311`, `raise ChildFailed(KILLED_CODE)` |
| 50609170253 | 20.12., amd64 | 7.0.0-1020-azure | `test_container_groupwatch.py`, Kontrolle (d) `l_02_01_sensitivity` | `result=failed reason=damaged watch=not_observable`, erwartet `render_failed` |
| 51004526138 | 22.12., amd64 | 7.0.0-1018-aws | `test_ar_02_02_without_a_layer_a_docx_is_refused_and_a_pdf_still_runs` | `docx_with=failed/render_failed soffice_with=pdf` |

In allen dreien dieselbe Zeile:
`ERROR pii_redaction_backend.sandbox.groupwatch:groupwatch.py:186 child group not observable`.

Was die Protokolle über das Kind sagen, das getroffen wurde:

- **Lauf 50503541045 ist der Beweis im engen Sinn.** Der Traceback endet im Zweig
  `if watched is not None:` hinter `if code != 0:`. Dieser Zweig ist nur erreichbar, wenn das Kind
  mit Exit 0 geendet hat UND die Wache eine Antwort hatte. Ein Kind, das die Wache wirklich getötet
  hätte, endet mit -9 und fällt in den Zweig davor. Hier hat also das Urteil der Wache das Ergebnis
  eines schon mit Erfolg beendeten Kindes überschrieben.
- **Lauf 50609170253 traf nicht LibreOffice.** Die Kontrolle (d) senkt die Schwelle nur für das
  Kind `soffice` auf 0. Das Ergebnis `reason=damaged` und die Logfolge `task claimed`, `child group
  not observable`, EIN `child ended`, `check step failed` zeigen: getroffen wurde das erste Kind des
  Auftrags, die Vorprüfung (`precheck`), mit der Schwelle des Produkts. Bis `soffice` kam der
  Auftrag nicht.
- **Lauf 51004526138:** `soffice_with=pdf` heißt, LibreOffice hat sein PDF geschrieben. Welches Kind
  die Zeile auslöste (`soffice` selbst oder ein Kind danach), steht nicht im Protokoll, weil pytest
  dort nur ab WARNING mitschreibt.

**Korrektur der Übergabe:** "jedes Mal bei echtem LibreOffice" stimmt nicht. Zwei der drei Fälle
trafen ein kurzlebiges Python-Kind des Profils `precheck`, einer davon in einem Test ganz ohne
LibreOffice. Gemeinsam ist den Fällen nicht LibreOffice, sondern ein Kind, das von selbst endet.

## 2. Was der Kern antwortet, aus der Primärquelle

Gelesen aus `torvalds/linux` in den Ständen v6.8, v6.12 und v7.0 (die Läufe liefen auf 7.0.0), in
allen dreien derselbe Wortlaut.

**read() von `/proc/<pid>/stat`**, `fs/proc/base.c`, `proc_single_show` (v7.0 Zeilen 800 bis 816):

```c
	task = get_pid_task(pid, PIDTYPE_PID);
	if (!task)
		return -ESRCH;
```

`stat` ist über das Makro `ONE("stat", S_IRUGO, proc_tgid_stat)` an `proc_single_file_operations`
gebunden; `proc_single_open` ruft nur `single_open(filp, proc_single_show, inode)` und prüft keine
Aufgabe. Der Inhalt entsteht also erst beim Lesen. Ist die Aufgabe dann abgeräumt, kommt ESRCH.

**open() von `/proc/<pid>/stat`**, derselbe Baum:

- `proc_pid_lookup`: `struct dentry *result = ERR_PTR(-ENOENT);` und `if (!task) goto out;`
- `proc_pident_lookup`: `struct dentry *res = ERR_PTR(-ENOENT);` und `if (!task) goto out_no_task;`
- `proc_pid_permission` (Rechteprüfung beim Durchlaufen von `/proc/<pid>`):
  `task = get_proc_task(inode); if (!task) return -ESRCH;`

Ein open nach dem Abräumen endet also mit ENOENT; im schmalen Fenster zwischen Revalidierung und
Rechteprüfung kann auch ein open ESRCH liefern.

**Wann die Aufgabe "weg" ist**, `kernel/exit.c` und `kernel/pid.c`: `get_pid_task` liefert NULL,
sobald die Aufgabe von ihrer pid gelöst ist. Das geschieht in `__unhash_process`
(`detach_pid(p, PIDTYPE_PID)`, in v7.0 `detach_pid(post->pids, p, PIDTYPE_PID)`), aufgerufen aus
`release_task`, und `release_task` ruft `wait_task_zombie` erst, wenn der Elternprozess das Kind
abholt (`if (state == EXIT_DEAD) release_task(p);`). Ein **Zombie** (beendet, nicht abgeholt) hängt
noch an seiner pid: sein Eintrag ist lesbar, Zustand `Z (zombie)` (`fs/proc/array.c`).

**Was `man 5 proc` dazu sagt:** nichts. Gelesen wurde die ungeteilte Seite `proc.5` aus dem
Spiegel `mkerrisk/man-pages`; sie nennt für `stat` keinen Fehlercode, ENOENT und ESRCH kommen in
ihrem Text nicht vor. Die heutigen Einzelseiten (`proc_pid_stat.5`) waren nicht abrufbar (Spiegel
404, git.kernel.org 403) und sind NICHT gelesen. Die Aussage ruht auf dem Quelltext, nicht auf der
Seite.

**CPython:** `Objects/exceptions.c` (v3.13.0) bildet `ADD_ERRNO(FileNotFoundError, ENOENT);` und
`ADD_ERRNO(ProcessLookupError, ESRCH);` ab. ProcessLookupError ist ein OSError, aber kein
FileNotFoundError.

### Fehlerarten am Eintrag des Führers

| Fehler | Bedeutung | Urteil |
|---|---|---|
| ENOENT (FileNotFoundError) | open nach dem Abräumen | weg, Zählung 0 |
| ESRCH (ProcessLookupError) | read nach dem Abräumen eines vorher geöffneten Eintrags; open im Fenster der Rechteprüfung | weg, Zählung 0 (neu) |
| EACCES, EPERM (PermissionError) | `hidepid=1`: `proc_pid_permission` gibt `-EPERM` | Sichtverlust |
| EIO, ENOMEM | Kern oder Speicher | Sichtverlust |
| EMFILE, ENFILE | Deskriptoren des Servers erschöpft | Sichtverlust |
| jeder andere, auch ohne Nummer | unbekannt | Sichtverlust |

Eine Unschärfe bleibt bei ENOENT und ist NICHT neu: `hidepid=2` antwortet für fremde Prozesse
ebenfalls mit `-ENOENT` (Kommentar im Kern: "If a process may not stat() a file, it shouldn't be
seen in procfs at all"), und ein gar nicht eingehängtes `/proc` ebenso. Siehe Abschnitt 8.

## 3. Der Wettlauf, wie er im Produkt abläuft

1. `watch()` zählt in einem Arbeitsfaden (`asyncio.to_thread`). Die Zählung liest zuerst
   `/proc/<pgid>/stat` des Führers mit `Path.read_text`, also open und danach read.
2. Der Führer ist ein direktes Kind des Servers. Endet er, holt die Ereignisschleife ihn ab
   (`asyncio/unix_events.py`, `PidfdChildWatcher._do_wait`: `os.waitpid(pid, 0)`).
3. Fällt dieses Abholen zwischen open und read des Arbeitsfadens, antwortet der read mit ESRCH.
   Bis 3e1c1f5 war das Sichtverlust: `watch()` tötete die (leere) Gruppe, schrieb die Zeile und
   antwortete `not_observable`.
4. `_run_child` hebt in seinem finally die Antwort der Wache auf, "wo sie schon eine hat". Das
   Kind hatte Exit 0, die Wache eine Antwort, also `ChildFailed(-9)`. Der Runner macht daraus
   `render_failed` oder, bei der Vorprüfung, `damaged`.

Der Nutzer bekam einen gescheiterten Auftrag, obwohl das Kind fertig war.

Das Fenster ist schmal, weil die Zählung nur alle 250 ms läuft und open und read dicht beieinander
liegen. Dass es trotzdem getroffen wird, passt zum GIL: der Arbeitsfaden braucht nach dem open den
GIL zurück, den der Faden der Ereignisschleife gerade dann hält, wenn er das Ende des Kindes
verarbeitet. Das ist eine Erklärung, keine Messung.

## 4. Trägt die Hypothese der Hauptsitzung?

**Ja, mit einer Einschränkung.** Belegt ist:

- dass ein read von `/proc/<pid>/stat` nach dem Abräumen ESRCH liefert (Quelltext, drei Stände),
- dass `group_size` ESRCH als Sichtverlust wertete (Code und roter Test),
- dass ein Sichtverlust den Erfolg eines mit 0 beendeten Kindes überschreibt (Code, roter Test, und
  im Lauf 50503541045 als Traceback gesehen),
- dass die lokale Nachstellung denselben Traceback (`child.py:311`) und dieselbe Logzeile
  (`groupwatch.py:186`) ergibt wie der Lauf.

**Nicht belegt** ist, dass der Fehler in den drei Läufen wirklich ESRCH war. Die Zeile nannte
keinen Fehler, und hier lief kein Linux. Ein anderer OSError am Eintrag des Führers (etwa EMFILE)
hätte dieselbe Zeile ergeben. Für ESRCH spricht, dass alle drei Fälle ein Kind trafen, das von
selbst endete, und dass kein anderer Fehler diesen Zusammenhang erklärt. Den Rest liefern die
Messungen aus Abschnitt 7 und die neue Angabe in der Logzeile.

## 5. Nachstellung, Fix, Mutationen

Alle Läufe hier: `uv run --frozen pytest tests/test_groupwatch.py tests/test_child.py -p
no:cacheprovider -q`, Ausgabe in eine Datei, Exit-Code angehängt.

**Rot auf dem unveränderten Produktcode** (Commit c31332d, dreimal nacheinander gleich):

```
FAILED tests/test_groupwatch.py::test_a_group_leader_that_vanishes_between_open_and_read_counts_zero
FAILED tests/test_groupwatch.py::test_only_the_two_errors_of_a_leader_that_is_gone_count_zero
FAILED tests/test_groupwatch.py::test_a_leader_that_ended_while_its_entry_was_read_is_no_loss_of_sight_for_the_watch
FAILED tests/test_child.py::test_a_child_that_ended_while_its_group_was_counted_keeps_its_success
4 failed, 93 passed, 6 skipped in 2.11s
exit=1
```

Der Aufrufertest scheitert an derselben Stelle wie der Lauf 50503541045:

```
>           raise ChildFailed(KILLED_CODE)
E           pii_redaction_backend.workers.child.ChildFailed: child exited with code -9
src\pii_redaction_backend\workers\child.py:311: ChildFailed
------------------------------ Captured log call ------------------------------
ERROR    pii_redaction_backend.sandbox.groupwatch:groupwatch.py:186 child group not observable
```

**Grün nach dem Fix** (3e1c1f5): `97 passed, 6 skipped`, Exit 0.

**Mutationen**, jede einmal rot gesehen:

| Mutation | Ergebnis |
|---|---|
| M1: ESRCH wieder Sichtverlust (`LEADER_GONE = (FileNotFoundError,)`) | 4 failed, 93 passed; im Endstand 5 failed, 106 passed |
| M2: echter Sichtverlust als "weg" (`PermissionError` in `LEADER_GONE`) | 4 failed, 93 passed; im Endstand 6 failed, 105 passed |
| M3: jeder OSError als "weg" | 7 failed, 90 passed |
| M4: die Logzeile verliert `exc_type` und `errno` | 3 failed, 119 passed |
| M5: Ort verwechselt (Auflistung als Führer gemeldet) | 2 failed, 120 passed |
| M6: Fehlertext statt Klassenname in `exc_type` | 6 failed, 116 passed |
| M7: Empfänger des Berichtsabschnitts hört erst ab CRITICAL | 2 failed, 31 passed (nur test_groupwatch.py) |
| M8: der Richter der Containermessung übersieht einen Sichtverlust | 1 failed, 110 passed |
| M9: die Zählung der Führer-Antworten nimmt jedes Lesen | 2 failed, 109 passed |

Zwei Dinge hat erst die Mutation M2 gezeigt, beide behoben:

- Die erste Form der Gegenkontrolle am Aufrufer und zwei Tests der Logform HINGEN unter M2, statt
  zu scheitern: eine Wache, die den Fehler für "weg" hält, greift nie ein. Die Tests haben jetzt
  eine Zeitgrenze bzw. lassen das Kind beim zwanzigsten Lesen enden.
- Die erste Form der Gegenkontrolle war von der Reihenfolge zweier Ereignisse in der
  Ereignisschleife abhängig (von vier Fällen drei rot, einer grün, auf dem alten Code). Grund: eine
  Zählung, die noch läuft, wenn `_run_child` die Wache abbricht, wird verworfen. Die Tests legen
  die Reihenfolge jetzt selbst fest.

## 6. Entscheidung: Führer weg, Nachkommen leben

**Es bleibt bei der Zählung 0, ohne Weiterzählen**, für ENOENT wie bisher und für ESRCH ebenso.

- Der Führer ist ein direktes Kind des Servers. Sein Eintrag verschwindet erst, wenn der Server
  selbst ihn abgeholt hat. Ab diesem Augenblick hält `_run_child` den Ausgang, und sein nächster
  Schritt ist das finally: Wache abbrechen, dann `reap_group`, das die ganze Gruppe tötet und
  einsammelt, auf jedem Weg, Erfolg eingeschlossen.
- Die pgid bleibt für diesen Kill gültig, solange ein Mitglied lebt: `__change_pid` in
  `kernel/pid.c` gibt eine pid erst frei, wenn keine Aufgabe sie in irgendeiner Rolle nutzt
  (`if (pid_has_task(pid, tmp)) return;`).
- Weiterzählen brächte keine frühere Wirkung: der Kill der Wache läuft auf derselben
  Ereignisschleife wie jenes finally.
- 0 heißt hier also "das Kind ist fertig, der Reaper hat die Gruppe", nicht "die Gruppe ist leer".
  So steht es jetzt im Docstring von `group_size`.

Die Sicherheitsaussage der Wache ist nicht schwächer geworden: "weg" ist um genau einen Fehler
erweitert, den nur ein abgeräumter Prozess auslöst; jeder andere Fehler bleibt Sichtverlust, und
ein Test über die ganze errno-Tabelle hält das fest.

## 7. Die aufgeschobene Messung (läuft erst mit dem nächsten Push)

Hier nicht messbar: kein Docker, kein Linux. Im nächsten Lauf von "Sandbox and network proof",
Auftrag "Container suite", auf BEIDEN Architekturen zu lesen:

1. `AR-MEASURE ar=L-02-01 key=l_02_01_exit_kernel ...` muss tragen:
   `zombie=Z count_zombie=1 read_after_collect=ProcessLookupError/3
   open_after_collect=FileNotFoundError/2 count_after=0 race_read=ProcessLookupError/3 count_race=0`.
   Steht bei `read_after_collect` etwas anderes, ist die Lesart des Quelltexts falsch und der Fix
   ruht auf nichts; der Test ist dann rot und sagt es.
2. `key=l_02_01_exit_race ...` muss `lost=-` tragen. `esrch=<n>` ist die Messung, wie oft der
   Wettlauf auf dem Runner wirklich getroffen wurde. `esrch` größer 0 ist der fehlende Beleg aus
   Abschnitt 4: der Fehler tritt auf, und die Zählung nimmt ihn als 0. `esrch=0` hieße nur, dass
   dieser Lauf das Fenster nicht traf.
3. `key=l_02_01_exit_product ...` muss `failures=- watch=- log=0` tragen.
4. Die beiden vorher roten Tests grün, und in keinem Testbericht mehr "child group not
   observable". Erscheint die Zeile doch, steht jetzt darunter der Abschnitt `Captured group
   watcher call` mit `lost_at`, `exc_type` und `errno`.

Fehlschlag erkennt man an einem der drei neuen Tests in rot (der Name beginnt mit
`test_l_02_01_the_kernel_says_gone`, `test_l_02_01_a_child_that_ends_is_never` oder
`test_l_02_01_a_child_that_ends_under_a_watch`) oder am Schlüssel-Tor
`test_l_02_01_the_module_writes_every_key_the_plan_asks_for`, das ihre drei Schlüssel verlangt.

Risiko der neuen Tests selbst, weil sie hier nie liefen: sie brauchen `cat` und `true` im Abbild
(`true` wird von `_probe_work` schon benutzt, `cat` gehört zu coreutils), `os.waitid` mit
`WNOWAIT`, und `/bin/true` im Jail des Profils `index_ocr` (so gelaufen im Lauf 51004526138 als
`work=probe`). Budget: 2 s und 3 s für die beiden Schleifen, dazu Bruchteile einer Sekunde.

Der Berichtsabschnitt ist hier live belegt, an einem Wegwerftest, der absichtlich scheitert:

```
------------------------- Captured group watcher call -------------------------
{"ts": "2026-12-22T17:08:08.760+00:00", "level": "error", "logger": "pii_redaction_backend.sandbox.groupwatch", "msg": "child group not observable", "child": "soffice", "errno": 13, "exc_type": "PermissionError", "group_limit": 64, "lost_at": "leader"}
------------------------------ Captured log call ------------------------------
ERROR    pii_redaction_backend.sandbox.groupwatch:groupwatch.py:258 child group not observable
```

## 8. Befunde unterwegs, benannt und nicht behoben

1. **ENOENT ist nicht eindeutig "weg".** Fehlt `/proc` ganz oder verbirgt `hidepid=2` den Eintrag,
   antwortet der Eintrag des Führers ebenfalls mit ENOENT, und die Wache zählt still 0, bei jedem
   Durchgang. Das ist ein Loch in "ein Wächter, der nichts sieht, ist kein Wächter", es besteht
   seit Plan 02-26 und ist durch diesen Quick weder größer noch kleiner geworden (ESRCH kann aus
   keiner der beiden Lagen kommen). Im Abbild läuft alles als uid 10001 mit eingehängtem `/proc`,
   praktisch tritt es dort nicht auf. Abhilfe wäre klein: "weg" nur glauben, wenn `/proc` selbst
   antwortet.
2. **Die Zeile `child group watch failed` nennt ihren Fehler ebenfalls nicht.** Gleiche Lücke wie
   bei `not observable`, bisher nie aufgetreten.
3. **Die Kontrolle (d) `l_02_01_sensitivity` ist schwächer, als sie sich liest.** Sie verlangt
   `sensitive.reasons != []`. Im Lauf 50609170253 war diese Bedingung durch das `not_observable`
   der Vorprüfung erfüllt, nicht durch ein `over_limit` am Kind `soffice`. Rot wurde der Test erst
   an `reason == "render_failed"`. Strenger wäre `sensitive.reasons == [OVER_LIMIT]`. Nicht
   geändert, weil hier nicht messbar.
4. **Annahme, die erst durch den Fix wahr wird** (beide betroffenen Containertests): dass ein von
   selbst endendes Kind nie von der Wache beurteilt wird. `test_ar_02_02...` verlangt für die
   Positivkontrolle `("review", None)`, also dass jedes Kind des DOCX-Wegs durchläuft; die
   Kontrolle (d) setzt voraus, dass die Kinder VOR `soffice` unberührt bleiben ("the job has to
   end in the renderer, not in the pre-check"), und (c) verlangt `watch.reasons == []`. Vor dem
   Fix konnte jedes dieser Kinder den Wettlauf treffen. Die Tests sind unverändert.
5. **Ein Urteil, das beim Ende des Kindes noch unterwegs ist, wird verworfen.** `_run_child`
   bricht die Wache ab und nimmt nur eine Antwort, die schon da ist. So gewollt und im Kommentar
   benannt; es heißt aber auch, dass ein echter Sichtverlust in der allerletzten Zählung nicht
   gemeldet wird.
6. **Ein Führer, der mit 0 endet und eine Flut hinterlässt, ist ein Erfolg.** `reap_group` räumt
   sie ab, gemeldet wird nichts. Folgt aus der Entscheidung in Abschnitt 6 und gilt seit 02-26.
7. **`01-SKELETON.md` führt die Schlüsselliste nicht nach.** Dort fehlen schon `group_size` und
   `group_limit` aus 02-26, jetzt auch `lost_at` und `errno`. Die drei Listen im Code stimmen.
8. **Der Windows-Flackerer `test_a_fork_handed_to_another_parent_is_counted_and_its_detail_says_so`
   (WinError 32) ist derselbe Ablauf, anders herum.** Dort löscht `_gone()` die Dateien eines
   nachgebauten `/proc`, während der Zählfaden von `diag.StartCounter` (ein Messwerkzeug der Tests,
   nicht die Gruppenwache) im 1-ms-Takt liest. Unter Windows scheitert dann der LÖSCHER, weil der
   Leser die Datei offen hält; unter Linux scheitert in derselben Lage der LESER mit ESRCH. Kein
   Beweis für die Ursache, aber ein Hinweis, dass "Eintrag verschwindet, während ein Leser ihn
   offen hat" bei engem Takt regelmäßig vorkommt. Nicht angefasst.

## 9. Was die neuen Kontrollen nicht fangen

- Ob der Fehler der drei Läufe ESRCH war, bis `esrch` größer 0 in einem Containerlauf steht.
- Einen Sichtverlust, der nur unter Last auf dem Runner entsteht (EMFILE): der würde jetzt als
  solcher benannt, aber weiterhin den Auftrag scheitern lassen. Das ist gewollt.
